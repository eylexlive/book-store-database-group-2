"""Admin pages: manage the catalog, orders and users, and see the reports.

Every route here has @admin_required, so the role is checked on the server
for each request (hiding the menu links would not be enough).
"""
from pathlib import Path

import psycopg
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from auth import admin_required
from db import execute, query, query_one, restore_stock, transaction

bp = Blueprint("admin", __name__, url_prefix="/admin")

QUERIES_FILE = Path(__file__).parent.parent / "db" / "03_queries.sql"
STATIC_FOLDER = Path(__file__).parent / "static"
COVER_TYPES = [".jpg", ".jpeg", ".png", ".webp"]
ORDER_STATUSES = ["pending", "shipped", "delivered", "cancelled"]


def field(name):
    """Form value as text, or None when the field was left empty (-> SQL NULL)."""
    return request.form.get(name, "").strip() or None


# --------------------------------------------------------------------- overview

LOW_STOCK = 12      # a book with this many copies or fewer is shown as "low stock"


@bp.route("/")
@admin_required
def overview():
    """The first admin page: a few totals, the latest orders, low stock, best sellers."""
    books = query_one("SELECT COUNT(*) AS titles, SUM(stock_quantity) AS copies FROM book", part="numbers-books")
    sales = query_one(
        "SELECT COUNT(*) AS orders, SUM(total_amount) AS revenue FROM orders WHERE status != 'cancelled'",
        part="numbers-sales",
    )
    pending = query_one("SELECT COUNT(*) AS orders FROM orders WHERE status = 'pending'", part="numbers-pending")
    customers = query_one("SELECT COUNT(*) AS people FROM user_account WHERE role = 'customer'", part="numbers-customers")
    recent_orders = query(
        """
        SELECT o.order_id, o.order_date, o.status, o.total_amount, u.full_name
        FROM orders o
        JOIN user_account u ON u.user_id = o.user_id
        ORDER BY o.order_date DESC
        LIMIT 5
        """,
        part="recent-orders",
    )
    low_stock = query(
        """
        SELECT book_id, title, stock_quantity, cover_image, category_id
        FROM book
        WHERE stock_quantity <= %s
        ORDER BY stock_quantity, title
        """,
        (LOW_STOCK,),
        part="low-stock",
    )
    best_sellers = query(
        """
        SELECT b.book_id, b.title, b.cover_image, b.category_id,
               SUM(oi.quantity) AS copies_sold
        FROM order_item oi
        JOIN book b   ON b.book_id  = oi.book_id
        JOIN orders o ON o.order_id = oi.order_id
        WHERE o.status != 'cancelled'
        GROUP BY b.book_id, b.title, b.cover_image, b.category_id
        ORDER BY copies_sold DESC, b.title
        LIMIT 5
        """,
        part="top-books",
    )
    return render_template("admin/overview.html", books=books, sales=sales, pending=pending,
                           customers=customers, recent_orders=recent_orders,
                           low_stock=low_stock, best_sellers=best_sellers, low_stock_limit=LOW_STOCK)


# ------------------------------------------------------------------------ books

@bp.route("/books")
@admin_required
def books():
    rows = query(
        """
        SELECT b.book_id, b.isbn, b.title, b.price, b.stock_quantity, b.cover_image, b.category_id,
               c.name AS category, p.name AS publisher
        FROM book b
        JOIN category c  ON c.category_id  = b.category_id
        JOIN publisher p ON p.publisher_id = b.publisher_id
        ORDER BY b.title
        """,
        part="list",
    )
    return render_template("admin/books.html", books=rows, low_stock_limit=LOW_STOCK)


def book_form(book, chosen_author_ids):
    """Show the add/edit form with the lists for the three drop-downs."""
    return render_template(
        "admin/book_form.html",
        book=book,
        chosen_author_ids=chosen_author_ids,
        authors=query("SELECT author_id, first_name, last_name FROM author ORDER BY last_name", part="form-authors"),
        publishers=query("SELECT publisher_id, name FROM publisher ORDER BY name", part="form-publishers"),
        categories=query("SELECT category_id, name FROM category ORDER BY name", part="form-categories"),
    )


def book_values():
    """The book columns from the submitted form, in the order used by the SQL below."""
    return (field("isbn"), field("title"), field("publication_year"), field("price"),
            field("stock_quantity"), field("page_count"), field("language"),
            field("publisher_id"), field("category_id"))


def save_cover(book_id):
    """Save the cover picture chosen in the book form. The picture is optional.

    The picture itself is stored as a file (static/uploads/book-<id>.<type>);
    the database only keeps the file name, in book.cover_image.
    """
    file = request.files.get("cover")
    if file is None or file.filename == "":
        return                                   # no picture chosen: nothing to do
    file_type = Path(file.filename).suffix.lower()
    if file_type not in COVER_TYPES:
        flash("The cover was not saved: choose a JPG, PNG or WEBP picture.", "error")
        return
    name = f"uploads/book-{book_id}{file_type}"   # our own file name, not the user's
    file.save(STATIC_FOLDER / name)
    execute("UPDATE book SET cover_image = %s WHERE book_id = %s", (name, book_id))


@bp.route("/books/new", methods=["GET", "POST"])
@admin_required
def book_new():
    if request.method == "POST":
        author_ids = request.form.getlist("author_ids", type=int)
        if not author_ids:
            # Rule of the model: every book has at least one author. The tables alone
            # cannot say this (an M:N link table has no "at least one"), so we check it here.
            flash("Not saved: choose at least one author for the book.", "error")
            return redirect(url_for("admin.book_new"))
        # Transaction: the book and its author links are saved together.
        with transaction():
            book = execute(
                """
                INSERT INTO book (isbn, title, publication_year, price, stock_quantity,
                                  page_count, language, publisher_id, category_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING book_id
                """,
                book_values(),
            ).fetchone()
            for author_id in author_ids:
                execute("INSERT INTO book_author (book_id, author_id) VALUES (%s, %s)",
                        (book["book_id"], author_id))
            save_cover(book["book_id"])
        flash("Book added.", "ok")
        return redirect(url_for("admin.books"))
    return book_form(None, [])


@bp.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@admin_required
def book_edit(book_id):
    if request.method == "POST":
        author_ids = request.form.getlist("author_ids", type=int)
        if not author_ids:
            flash("Not saved: choose at least one author for the book.", "error")
            return redirect(url_for("admin.book_edit", book_id=book_id))
        with transaction():
            execute(
                """
                UPDATE book
                SET isbn = %s, title = %s, publication_year = %s, price = %s,
                    stock_quantity = %s, page_count = %s, language = %s,
                    publisher_id = %s, category_id = %s
                WHERE book_id = %s
                """,
                book_values() + (book_id,),
            )
            # Simplest way to update the M:N links: remove all, insert the chosen ones.
            execute("DELETE FROM book_author WHERE book_id = %s", (book_id,))
            for author_id in author_ids:
                execute("INSERT INTO book_author (book_id, author_id) VALUES (%s, %s)",
                        (book_id, author_id))
            save_cover(book_id)
        flash("Book updated.", "ok")
        return redirect(url_for("admin.books"))

    book = query_one("SELECT * FROM book WHERE book_id = %s", (book_id,), part="form-book")
    if book is None:
        abort(404)
    chosen = query("SELECT author_id FROM book_author WHERE book_id = %s", (book_id,), part="form-book-authors")
    return book_form(book, [row["author_id"] for row in chosen])


@bp.route("/books/<int:book_id>/delete", methods=["POST"])
@admin_required
def book_delete(book_id):
    try:
        # book_author and review rows of this book are removed by ON DELETE CASCADE.
        execute("DELETE FROM book WHERE book_id = %s", (book_id,))
        flash("Book deleted.", "ok")
    except psycopg.errors.ForeignKeyViolation:
        # order_item.book_id is ON DELETE RESTRICT.
        flash("This book cannot be deleted because it appears in customer orders. "
              "Set its stock to 0 instead.", "error")
    return redirect(url_for("admin.books"))


# ---------------------------------------------------------------------- authors

@bp.route("/authors")
@admin_required
def authors():
    rows = query(
        """
        SELECT a.author_id, a.first_name, a.last_name, a.nationality, a.birth_year,
               COUNT(ba.book_id) AS book_count
        FROM author a
        LEFT JOIN book_author ba ON ba.author_id = a.author_id
        GROUP BY a.author_id, a.first_name, a.last_name, a.nationality, a.birth_year
        ORDER BY a.last_name, a.first_name
        """,
        part="list",
    )
    return render_template("admin/authors.html", authors=rows, item=None)


@bp.route("/authors/new", methods=["POST"])
@admin_required
def author_new():
    execute(
        "INSERT INTO author (first_name, last_name, nationality, birth_year) VALUES (%s, %s, %s, %s)",
        (field("first_name"), field("last_name"), field("nationality"), field("birth_year")),
    )
    flash("Author added.", "ok")
    return redirect(url_for("admin.authors"))


@bp.route("/authors/<int:author_id>/edit", methods=["GET", "POST"])
@admin_required
def author_edit(author_id):
    if request.method == "POST":
        execute(
            """
            UPDATE author
            SET first_name = %s, last_name = %s, nationality = %s, birth_year = %s
            WHERE author_id = %s
            """,
            (field("first_name"), field("last_name"), field("nationality"),
             field("birth_year"), author_id),
        )
        flash("Author updated.", "ok")
        return redirect(url_for("admin.authors"))
    item = query_one("SELECT * FROM author WHERE author_id = %s", (author_id,), part="form-row")
    if item is None:
        abort(404)
    return render_template("admin/authors.html", authors=[], item=item)


@bp.route("/authors/<int:author_id>/delete", methods=["POST"])
@admin_required
def author_delete(author_id):
    # The author's book_author links would be removed by ON DELETE CASCADE (the books
    # stay). A book whose only author this is would then have no author at all, so we
    # first look for such books: the books of this author that have just one author link.
    alone = query(
        """
        SELECT b.title
        FROM book b
        JOIN book_author ba ON ba.book_id = b.book_id
        WHERE b.book_id IN (SELECT book_id FROM book_author WHERE author_id = %s)
        GROUP BY b.book_id, b.title
        HAVING COUNT(*) = 1
        ORDER BY b.title
        """,
        (author_id,),
    )
    if alone:
        flash("This author cannot be deleted because he/she is the only author of: "
              + ", ".join(row["title"] for row in alone)
              + ". Give those books another author or delete them first.", "error")
    else:
        execute("DELETE FROM author WHERE author_id = %s", (author_id,))
        flash("Author deleted.", "ok")
    return redirect(url_for("admin.authors"))


# ------------------------------------------------------------------- publishers

@bp.route("/publishers")
@admin_required
def publishers():
    rows = query("SELECT * FROM publisher ORDER BY name", part="list")
    return render_template("admin/publishers.html", publishers=rows, item=None)


@bp.route("/publishers/new", methods=["POST"])
@admin_required
def publisher_new():
    execute(
        "INSERT INTO publisher (name, city, country, email) VALUES (%s, %s, %s, %s)",
        (field("name"), field("city"), field("country"), field("email")),
    )
    flash("Publisher added.", "ok")
    return redirect(url_for("admin.publishers"))


@bp.route("/publishers/<int:publisher_id>/edit", methods=["GET", "POST"])
@admin_required
def publisher_edit(publisher_id):
    if request.method == "POST":
        execute(
            "UPDATE publisher SET name = %s, city = %s, country = %s, email = %s WHERE publisher_id = %s",
            (field("name"), field("city"), field("country"), field("email"), publisher_id),
        )
        flash("Publisher updated.", "ok")
        return redirect(url_for("admin.publishers"))
    item = query_one("SELECT * FROM publisher WHERE publisher_id = %s", (publisher_id,), part="form-row")
    if item is None:
        abort(404)
    return render_template("admin/publishers.html", publishers=[], item=item)


@bp.route("/publishers/<int:publisher_id>/delete", methods=["POST"])
@admin_required
def publisher_delete(publisher_id):
    try:
        execute("DELETE FROM publisher WHERE publisher_id = %s", (publisher_id,))
        flash("Publisher deleted.", "ok")
    except psycopg.errors.ForeignKeyViolation:
        # book.publisher_id is ON DELETE RESTRICT.
        flash("This publisher cannot be deleted because it still has books. "
              "Delete or move those books first.", "error")
    return redirect(url_for("admin.publishers"))


# ------------------------------------------------------------------- categories

@bp.route("/categories")
@admin_required
def categories():
    rows = query("SELECT * FROM category ORDER BY name", part="list")
    return render_template("admin/categories.html", categories=rows, item=None)


@bp.route("/categories/new", methods=["POST"])
@admin_required
def category_new():
    execute("INSERT INTO category (name, description) VALUES (%s, %s)",
            (field("name"), field("description")))
    flash("Category added.", "ok")
    return redirect(url_for("admin.categories"))


@bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@admin_required
def category_edit(category_id):
    if request.method == "POST":
        execute("UPDATE category SET name = %s, description = %s WHERE category_id = %s",
                (field("name"), field("description"), category_id))
        flash("Category updated.", "ok")
        return redirect(url_for("admin.categories"))
    item = query_one("SELECT * FROM category WHERE category_id = %s", (category_id,), part="form-row")
    if item is None:
        abort(404)
    return render_template("admin/categories.html", categories=[], item=item)


@bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@admin_required
def category_delete(category_id):
    try:
        execute("DELETE FROM category WHERE category_id = %s", (category_id,))
        flash("Category deleted.", "ok")
    except psycopg.errors.ForeignKeyViolation:
        # book.category_id is ON DELETE RESTRICT.
        flash("This category cannot be deleted because it still has books. "
              "Delete or move those books first.", "error")
    return redirect(url_for("admin.categories"))


# ----------------------------------------------------------------------- orders

@bp.route("/orders")
@admin_required
def orders():
    rows = query(
        """
        SELECT o.order_id, o.order_date, o.status, o.shipping_address, o.total_amount,
               u.username, u.full_name,
               STRING_AGG(oi.quantity || ' x ' || b.title, ', ') AS item_list
        FROM orders o
        JOIN user_account u     ON u.user_id   = o.user_id
        LEFT JOIN order_item oi ON oi.order_id = o.order_id
        LEFT JOIN book b        ON b.book_id   = oi.book_id
        GROUP BY o.order_id, o.order_date, o.status, o.shipping_address, o.total_amount,
                 u.username, u.full_name
        ORDER BY o.order_date DESC
        """,
        part="list",
    )
    return render_template("admin/orders.html", orders=rows, statuses=ORDER_STATUSES)


@bp.route("/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def order_status(order_id):
    new_status = request.form.get("status")
    if new_status not in ORDER_STATUSES:
        abort(400)
    # Transaction: the new status and the stock change are saved together.
    with transaction():
        # A cancelled order is never changed again: its books already went back to stock,
        # and re-opening or cancelling it again would count them twice. The check is part
        # of the UPDATE itself, so two cancels at the same moment (admin and customer)
        # cannot both pass it: the second one finds the order cancelled and changes nothing.
        changed = execute(
            """
            UPDATE orders
            SET status = %s
            WHERE order_id = %s AND status != 'cancelled'
            RETURNING order_id
            """,
            (new_status, order_id),
        ).fetchone()
        if changed is not None and new_status == "cancelled":
            restore_stock(order_id)
    if changed is not None:
        flash(f"Order #{order_id} is now {new_status}.", "ok")
    elif query_one("SELECT order_id FROM orders WHERE order_id = %s", (order_id,)) is None:
        abort(404)
    else:
        flash("A cancelled order cannot be changed any more.", "error")
    return redirect(url_for("admin.orders"))


# ------------------------------------------------------------------------ users

@bp.route("/users")
@admin_required
def users():
    rows = query(
        """
        SELECT u.user_id, u.username, u.full_name, u.email, u.phone, u.role, u.created_at,
               COUNT(o.order_id) AS order_count
        FROM user_account u
        LEFT JOIN orders o ON o.user_id = u.user_id
        GROUP BY u.user_id, u.username, u.full_name, u.email, u.phone, u.role, u.created_at
        ORDER BY u.user_id
        """,
        part="list",
    )
    return render_template("admin/users.html", users=rows)


@bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def user_role(user_id):
    new_role = request.form.get("role")
    if new_role not in ("admin", "customer"):
        abort(400)
    if user_id == g.user["user_id"]:
        # Otherwise the last admin could lock everybody out of the admin pages.
        flash("You cannot change your own role.", "error")
    else:
        execute("UPDATE user_account SET role = %s WHERE user_id = %s", (new_role, user_id))
        flash("Role updated.", "ok")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def user_delete(user_id):
    if user_id == g.user["user_id"]:
        flash("You cannot delete your own account.", "error")
        return redirect(url_for("admin.users"))
    try:
        # The user's reviews are removed by ON DELETE CASCADE.
        execute("DELETE FROM user_account WHERE user_id = %s", (user_id,))
        flash("User deleted.", "ok")
    except psycopg.errors.ForeignKeyViolation:
        # orders.user_id is ON DELETE RESTRICT.
        flash("This user cannot be deleted because he/she has orders "
              "(the order history must be kept).", "error")
    return redirect(url_for("admin.users"))


# ---------------------------------------------------------------------- reports

@bp.route("/reports")
@admin_required
def reports():
    """Run the three queries of db/03_queries.sql and show their results."""
    results = []
    # In the file every query starts with a comment line "-- QUERY ...".
    # part="report-1" ... "report-3": the result table of that query on the page.
    for number, piece in enumerate(QUERIES_FILE.read_text().split("-- QUERY ")[1:], start=1):
        title, sql = piece.split("\n", 1)
        cursor = execute(sql, part="report-" + str(number))
        results.append({
            "title": title,
            "sql": sql.strip(),
            "columns": [column.name for column in cursor.description],
            "rows": cursor.fetchall(),
        })
    return render_template("admin/reports.html", results=results)
