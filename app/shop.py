"""Customer pages: browse books, reviews, orders."""
import psycopg
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from auth import login_required
from db import execute, query, query_one, restore_stock, transaction

bp = Blueprint("shop", __name__)

# Sort choices of the book list: value in the address -> ORDER BY text.
# ORDER BY cannot be a %s placeholder, so the text is taken from this fixed
# list and never from what the user typed.
SORT_OPTIONS = {
    "title": "b.title",
    "price_low": "b.price, b.title",
    "price_high": "b.price DESC, b.title",
    "newest": "b.book_id DESC",          # the book added last has the highest id
}


# ------------------------------------------------------------------------ books

def add_ratings(rows, part):
    """Give every book row its star rating for the cards: one query over the review
    table, then each row gets its average rating and its number of reviews.
    part: where these cards stand ("ratings" on a book list, "related-ratings" on a book page)."""
    ratings = query(
        """
        SELECT book_id, ROUND(AVG(rating), 1) AS avg_rating, COUNT(*) AS review_count
        FROM review
        GROUP BY book_id
        """,
        part=part,
    )
    rating_of = {row["book_id"]: row for row in ratings}
    for row in rows:
        rating = rating_of.get(row["book_id"])
        row["avg_rating"] = rating["avg_rating"] if rating else None
        row["review_count"] = rating["review_count"] if rating else 0


@bp.route("/")
def books():
    """Book list with optional search text and category filter."""
    q = request.args.get("q", "").strip()
    category_id = request.args.get("category", type=int)   # None when not chosen
    sort = request.args.get("sort", "title")
    if sort not in SORT_OPTIONS:
        sort = "title"
    # A book can have several authors (book_author). GROUP BY makes one row per
    # book again and STRING_AGG joins the author names into one text.
    sql = """
        SELECT b.book_id, b.title, b.price, b.stock_quantity, b.publication_year,
               b.category_id, b.cover_image, c.name AS category, p.name AS publisher,
               STRING_AGG(a.first_name || ' ' || a.last_name, ', ') AS authors
        FROM book b
        JOIN category c          ON c.category_id  = b.category_id
        JOIN publisher p         ON p.publisher_id = b.publisher_id
        LEFT JOIN book_author ba ON ba.book_id     = b.book_id
        LEFT JOIN author a       ON a.author_id    = ba.author_id
        WHERE (b.title ILIKE %s
               OR b.isbn = %s
               OR b.book_id IN (SELECT ba2.book_id
                                FROM book_author ba2
                                JOIN author a2 ON a2.author_id = ba2.author_id
                                WHERE a2.first_name || ' ' || a2.last_name ILIKE %s))"""
    params = [f"%{q}%", q, f"%{q}%"]
    if category_id is not None:            # the category filter is optional
        sql += """
          AND b.category_id = %s"""
        params.append(category_id)
    sql += """
        GROUP BY b.book_id, b.title, b.price, b.stock_quantity, b.publication_year,
                 b.category_id, b.cover_image, c.name, p.name
        ORDER BY """ + SORT_OPTIONS[sort]
    rows = query(sql, params, part="book-list")

    add_ratings(rows, part="ratings")

    # The home page (no search, no category, default order) also shows two
    # shelves: the best sellers and the books added last. Each shelf is one small
    # query that returns book ids; the cards reuse the rows we already have.
    home = not q and category_id is None and sort == "title"
    best_sellers, new_arrivals = [], []
    if home:
        by_id = {row["book_id"]: row for row in rows}
        sold = query(
            """
            SELECT oi.book_id, SUM(oi.quantity) AS copies_sold
            FROM order_item oi
            JOIN orders o ON o.order_id = oi.order_id
            WHERE o.status != 'cancelled'
            GROUP BY oi.book_id
            ORDER BY copies_sold DESC, oi.book_id
            LIMIT 5
            """,
            part="best-sellers",
        )
        best_sellers = [by_id[row["book_id"]] for row in sold]
        for row in sold:                 # the number of copies, for the "Best seller" card
            by_id[row["book_id"]]["copies_sold"] = row["copies_sold"]
        newest = query("SELECT book_id FROM book ORDER BY book_id DESC LIMIT 5", part="new-arrivals")
        new_arrivals = [by_id[row["book_id"]] for row in newest]
    return render_template("books.html", books=rows, q=q, category_id=category_id, sort=sort,
                           home=home, best_sellers=best_sellers, new_arrivals=new_arrivals)


def has_ordered(user_id, book_id, part=None):
    """True when this user has an order (not cancelled) that contains this book.
    Only such a user may write a review of the book.
    part: "review-form" when the answer decides what the book page shows."""
    row = query_one(
        """
        SELECT o.order_id
        FROM orders o
        JOIN order_item oi ON oi.order_id = o.order_id
        WHERE o.user_id = %s AND oi.book_id = %s AND o.status != 'cancelled'
        LIMIT 1
        """,
        (user_id, book_id),
        part=part,
    )
    return row is not None


@bp.route("/books/<int:book_id>")
def book_detail(book_id):
    book = query_one(
        """
        SELECT b.*, c.name AS category, p.name AS publisher
        FROM book b
        JOIN category c  ON c.category_id  = b.category_id
        JOIN publisher p ON p.publisher_id = b.publisher_id
        WHERE b.book_id = %s
        """,
        (book_id,),
        part="book",
    )
    if book is None:
        abort(404)
    authors = query(
        """
        SELECT a.first_name, a.last_name, a.nationality
        FROM author a
        JOIN book_author ba ON ba.author_id = a.author_id
        WHERE ba.book_id = %s
        ORDER BY a.last_name
        """,
        (book_id,),
        part="book-authors",
    )
    reviews = query(
        """
        SELECT r.review_id, r.user_id, r.rating, r.comment, r.review_date, u.full_name
        FROM review r
        JOIN user_account u ON u.user_id = r.user_id
        WHERE r.book_id = %s
        ORDER BY r.review_date DESC
        """,
        (book_id,),
        part="reviews",
    )
    # "More in this category": up to five other books of the same category,
    # with the same columns as the cards of the book list.
    related = query(
        """
        SELECT b.book_id, b.title, b.price, b.stock_quantity, b.category_id, b.cover_image,
               p.name AS publisher,
               STRING_AGG(a.first_name || ' ' || a.last_name, ', ') AS authors
        FROM book b
        JOIN publisher p         ON p.publisher_id = b.publisher_id
        LEFT JOIN book_author ba ON ba.book_id     = b.book_id
        LEFT JOIN author a       ON a.author_id    = ba.author_id
        WHERE b.category_id = %s AND b.book_id != %s
        GROUP BY b.book_id, b.title, b.price, b.stock_quantity, b.category_id, b.cover_image, p.name
        ORDER BY b.title
        LIMIT 5
        """,
        (book["category_id"], book_id),
        part="related",
    )
    add_ratings(related, part="related-ratings")
    # The review of the logged-in user (if any), to pre-fill the review form.
    my_review = None
    if g.user:
        for r in reviews:
            if r["user_id"] == g.user["user_id"]:
                my_review = r
    # The review form is shown only to a user who ordered this book.
    can_review = g.user is not None and has_ordered(g.user["user_id"], book_id, part="review-form")
    # The order form carries, in a hidden field, the number of this user's last order
    # (0 = no order yet). place_order uses it to refuse the same form sent twice.
    last_order_id = None
    if g.user and book["stock_quantity"] > 0:
        last_order_id = last_order_of(g.user["user_id"], part="order-form")
    return render_template("book_detail.html", book=book, authors=authors,
                           reviews=reviews, my_review=my_review, related=related,
                           can_review=can_review, last_order_id=last_order_id)


# --------------------------------------------------------------------- database

TABLES = ["user_account", "author", "publisher", "category", "book",
          "book_author", "orders", "order_item", "review"]


@bp.route("/database")
def database():
    """The design of the database: the diagrams and the number of rows in each table now."""
    tables = []
    for name in TABLES:          # fixed list of our own table names, nothing typed by a user
        row = query_one("SELECT COUNT(*) AS row_count FROM " + name, part="rows-" + name)
        tables.append({"name": name, "row_count": row["row_count"]})
    return render_template("database.html", tables=tables)


# ---------------------------------------------------------------------- reviews

@bp.route("/books/<int:book_id>/review", methods=["POST"])
@login_required
def save_review(book_id):
    """Add a review, or change it if this user already reviewed this book."""
    rating = request.form.get("rating", type=int)
    if rating is None or not 1 <= rating <= 5:
        flash("Rating must be a number from 1 to 5.", "error")
        return redirect(url_for("shop.book_detail", book_id=book_id))
    if query_one("SELECT book_id FROM book WHERE book_id = %s", (book_id,)) is None:
        abort(404)
    if not has_ordered(g.user["user_id"], book_id):
        flash("You can review a book after you have ordered it.", "error")
        return redirect(url_for("shop.book_detail", book_id=book_id))
    comment = request.form.get("comment", "").strip() or None
    # UNIQUE (user_id, book_id) allows one review per user per book, so we
    # first look whether this user already reviewed this book.
    existing = query_one(
        "SELECT review_id FROM review WHERE user_id = %s AND book_id = %s",
        (g.user["user_id"], book_id),
    )
    if existing is None:
        execute(
            "INSERT INTO review (user_id, book_id, rating, comment) VALUES (%s, %s, %s, %s)",
            (g.user["user_id"], book_id, rating, comment),
        )
    else:
        execute(
            """
            UPDATE review
            SET rating = %s, comment = %s, review_date = CURRENT_TIMESTAMP
            WHERE review_id = %s
            """,
            (rating, comment, existing["review_id"]),
        )
    flash("Your review was saved.", "ok")
    return redirect(url_for("shop.book_detail", book_id=book_id))


@bp.route("/reviews/<int:review_id>/delete", methods=["POST"])
@login_required
def delete_review(review_id):
    # "AND user_id = ..." : a user can only delete his/her own review.
    deleted = execute(
        "DELETE FROM review WHERE review_id = %s AND user_id = %s RETURNING book_id",
        (review_id, g.user["user_id"]),
    ).fetchone()
    if deleted is None:
        abort(403)
    flash("Your review was deleted.", "ok")
    return redirect(url_for("shop.book_detail", book_id=deleted["book_id"]))


# ----------------------------------------------------------------------- orders

def last_order_of(user_id, part=None):
    """The number (order_id) of this user's newest order, or 0 when there is none."""
    row = query_one(
        "SELECT COALESCE(MAX(order_id), 0) AS last_order_id FROM orders WHERE user_id = %s",
        (user_id,),
        part=part,
    )
    return row["last_order_id"]


@bp.route("/books/<int:book_id>/order", methods=["POST"])
@login_required
def place_order(book_id):
    """Buy one book title: creates the order and its order item."""
    # The user's last order number when the book page was shown (hidden field of the form).
    form_last_order = request.form.get("last_order_id", type=int)
    quantity = request.form.get("quantity", type=int)
    address = request.form.get("shipping_address", "").strip()
    if quantity is None or quantity < 1 or not address:
        flash("Enter a quantity of at least 1 and a shipping address.", "error")
        return redirect(url_for("shop.book_detail", book_id=book_id))

    book = query_one("SELECT price FROM book WHERE book_id = %s", (book_id,))
    if book is None:
        abort(404)

    # One transaction: the order, its order item and the stock update are saved
    # together, or (if one of them fails) none of them is saved.
    already_sent = False
    try:
        with transaction():
            # Double click: the browser sends the same form twice, the second time often
            # before the first answer is back, so both requests run at the same moment.
            # FOR UPDATE locks this user's own row until the end of the transaction, so a
            # second order of the same user waits here until the first one is finished.
            execute("SELECT user_id FROM user_account WHERE user_id = %s FOR UPDATE",
                    (g.user["user_id"],))
            # If an order was saved after the form was shown, the user's last order number
            # is no longer the one in the form: this form was already sent.
            if last_order_of(g.user["user_id"]) != form_last_order:
                already_sent = True      # nothing is saved; COMMIT only ends the transaction
            else:
                order = execute(
                    """
                    INSERT INTO orders (user_id, shipping_address, total_amount)
                    VALUES (%s, %s, %s)
                    RETURNING order_id
                    """,
                    (g.user["user_id"], address, book["price"] * quantity),
                ).fetchone()
                execute(
                    """
                    INSERT INTO order_item (order_id, book_id, quantity, unit_price)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (order["order_id"], book_id, quantity, book["price"]),
                )
                # The book table has CHECK (stock_quantity >= 0). When there are not
                # enough copies the database refuses this UPDATE with an error; the
                # transaction then ends with ROLLBACK, which also removes the order
                # and the order item inserted just above.
                execute(
                    """
                    UPDATE book
                    SET stock_quantity = stock_quantity - %s
                    WHERE book_id = %s
                    """,
                    (quantity, book_id),
                )
    except psycopg.errors.CheckViolation:
        flash("Order rejected: not enough copies in stock.", "error")
        return redirect(url_for("shop.book_detail", book_id=book_id))
    if already_sent:
        flash("This order form was already sent, so no second order was placed. "
              "To order again, open the book page again.", "error")
        return redirect(url_for("shop.my_orders"))
    flash("Order placed. Thank you!", "ok")
    return redirect(url_for("shop.my_orders"))


@bp.route("/orders")
@login_required
def my_orders():
    orders = query(
        "SELECT * FROM orders WHERE user_id = %s ORDER BY order_date DESC",
        (g.user["user_id"],),
        part="orders",
    )
    items = query(
        """
        SELECT oi.order_id, b.book_id, b.title, oi.quantity, oi.unit_price
        FROM order_item oi
        JOIN orders o ON o.order_id = oi.order_id
        JOIN book b   ON b.book_id  = oi.book_id
        WHERE o.user_id = %s
        ORDER BY b.title
        """,
        (g.user["user_id"],),
        part="order-items",
    )
    return render_template("orders.html", orders=orders, items=items)


@bp.route("/orders/<int:order_id>/cancel", methods=["POST"])
@login_required
def cancel_order(order_id):
    cancelled = False
    with transaction():
        # Only the owner's own order, and only while it is still pending. The check is part
        # of the UPDATE, so a second cancel (or the admin at the same moment) changes nothing
        # and the stock is restored only once (the same way as admin.order_status).
        row = execute(
            """
            UPDATE orders
            SET status = 'cancelled'
            WHERE order_id = %s AND user_id = %s AND status = 'pending'
            RETURNING order_id
            """,
            (order_id, g.user["user_id"]),
        ).fetchone()
        if row is not None:
            restore_stock(order_id)
            cancelled = True
    if cancelled:
        flash("Order cancelled. The books are back in stock.", "ok")
    else:
        flash("This order cannot be cancelled (not yours, or not pending any more).", "error")
    return redirect(url_for("shop.my_orders"))
