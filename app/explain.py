"""Step-by-step explanation of an SQL statement, for the "Step by step" boxes.

split_clauses() cuts the text of a statement into pieces; every piece starts with
a keyword such as SELECT, FROM or WHERE. sql_steps() turns the pieces into the
steps that the template _steps.html shows one after the other.
Nothing here runs SQL: we only read the text of the statement.
"""

import re
from markupsafe import Markup, escape

# The keywords that start a new piece. Two-word keywords come first, so that
# "LEFT JOIN" is found as one keyword and not as "JOIN" alone.
# AND, OR and ON do not start a piece: they stay inside WHERE or JOIN.
KEYWORDS = [
    "INSERT INTO", "DELETE FROM", "LEFT JOIN", "GROUP BY", "ORDER BY", "FOR UPDATE",
    "RETURNING", "ROLLBACK", "SELECT", "VALUES", "UPDATE", "HAVING", "COMMIT",
    "WHERE", "LIMIT", "BEGIN", "FROM", "JOIN", "SET",
]

# One plain sentence per keyword.
NOTES = {
    "SELECT": "Chooses the columns (or computed values) that the result shows.",
    "FROM": "The table the rows come from.",
    "JOIN": "Adds the matching row of another table; the ON part says which columns must be equal.",
    "LEFT JOIN": "Like JOIN, but a row is kept even when the other table has no match (then its columns are empty).",
    "WHERE": "Keeps only the rows for which the condition is true; AND and OR combine several conditions.",
    "GROUP BY": "Puts the rows with the same values into one group, so COUNT, SUM or AVG give one result per group.",
    "HAVING": "Like WHERE, but for groups: keeps only the groups for which the condition is true.",
    "ORDER BY": "Sorts the result by these columns, from the smallest to the largest (A to Z) unless DESC is written.",
    "LIMIT": "Keeps only the first rows of the result, at most this many.",
    "INSERT INTO": "Adds a new row to this table; the brackets list the columns that get a value.",
    "VALUES": "The values for those columns, in the same order.",
    "UPDATE": "Changes rows that already exist in this table.",
    "SET": "Says which columns get which new value.",
    "DELETE FROM": "Removes rows from this table (only the rows that the WHERE part chooses).",
    "FOR UPDATE": "Locks the rows found until the transaction ends (COMMIT or ROLLBACK); another "
                  "transaction that wants to lock the same row waits here until then.",
    "RETURNING": "Gives back columns of the row that was just inserted, changed or deleted, so the program can use them without another SELECT.",
    "BEGIN": "Starts a transaction: the statements after it are saved together, or not at all.",
    "COMMIT": "Ends the transaction and saves all of its changes at once.",
    "ROLLBACK": "Cancels the transaction: none of its changes are saved.",
    "Comment": "A line that starts with -- is a note for people; the database skips it.",
    "SQL": "A statement without any of the keywords explained here.",
}

# Short sentences added to a step when its piece contains these words.
FUNCTIONS = {
    "STRING_AGG(": "STRING_AGG joins the texts of several rows into one text",
    "COUNT(": "COUNT counts rows",
    "SUM(": "SUM adds the values up",
    "AVG(": "AVG gives the average value",
    "MAX(": "MAX gives the largest value",
    "COALESCE(": "COALESCE gives its first value that is not NULL (MAX of no rows is NULL)",
}
SUBQUERY = "It holds a subquery in brackets: the subquery runs first and gives its result to the outer query."
PLACEHOLDER = ("Each %s stands for a value (for example one typed in a form) that is sent separately "
               "from the SQL text, which is why text typed in a form cannot change the query.")

# Sentences about the three report queries of db/03_queries.sql (Reports page),
# used instead of the general note. Key: (query number, how the piece begins).
REPORT_NOTES = {
    (1, "SELECT"): "One row per order line and author: the order, the customer, the book, the author's full name "
                   "(first and last name joined with ||), the publisher and the line total (quantity x unit price).",
    (1, "FROM"): "Starts from the orders table; o is its short name in the rest of the query.",
    (1, "JOIN user_account"): "Adds the customer who placed the order (the same user_id).",
    (1, "JOIN order_item"): "Adds the lines of each order (the same order_id); an order with two different books gives two rows.",
    (1, "JOIN book b"): "Adds the book of each order line (the same book_id).",
    (1, "JOIN book_author"): "Adds the links between the book and its authors, so a book with two authors (Good Omens) now gives two rows.",
    (1, "JOIN author"): "Adds the author of each link (the same author_id), for the first and last name.",
    (1, "JOIN publisher"): "Adds the publisher of the book (the same publisher_id).",
    (1, "ORDER BY"): "Sorts by order number, then by book title, then by the author's last name.",
    (2, "SELECT"): "For each category: the number of different orders (COUNT DISTINCT), the copies sold (SUM of quantity), "
                   "the revenue (SUM of quantity x unit price) and the average unit price of the order lines "
                   "(AVG: each line counts once, whatever its quantity), rounded to 2 decimals.",
    (2, "FROM"): "Starts from the category table.",
    (2, "JOIN book"): "Adds the books of each category.",
    (2, "JOIN order_item"): "Adds the order lines in which those books were sold.",
    (2, "JOIN orders"): "Adds the order of each line, so that its status can be checked.",
    (2, "WHERE"): "Leaves out the lines of cancelled orders: they are not sales.",
    (2, "GROUP BY"): "Makes one group per category, so COUNT, SUM and AVG give one result per category.",
    (2, "HAVING"): "Keeps only the categories that sold at least 2 copies in total.",
    (2, "ORDER BY"): "The category with the highest revenue comes first; equal revenues are sorted by name.",
    (3, "SELECT"): "Shows the title, the category name and the price of each book that is kept.",
    (3, "FROM"): "Starts from the book table.",
    (3, "JOIN category"): "Adds the category of each book, for its name.",
    (3, "WHERE"): "The subquery in brackets runs first and gives one number: the average price of all books. "
                  "Only the books whose price is above that number are kept.",
    (3, "ORDER BY"): "The most expensive book comes first.",
}


def is_word_char(ch):
    """Letters, digits and _ belong to a name (book_id); a keyword must not touch them."""
    return ch.isalnum() or ch == "_"


def keyword_at(sql, i):
    """Return (keyword, end position) if a keyword starts at position i of sql, else None."""
    if i > 0 and (is_word_char(sql[i - 1]) or sql[i - 1] == "."):
        return None                     # inside a name like "b.title" or "order_id"
    for keyword in KEYWORDS:
        j = i
        found = True
        for n, word in enumerate(keyword.split()):
            if n > 0:                   # between two words: at least one space or new line
                if j >= len(sql) or not sql[j].isspace():
                    found = False
                    break
                while j < len(sql) and sql[j].isspace():
                    j += 1
            if not sql.startswith(word, j):
                found = False
                break
            j += len(word)
        if found and (j == len(sql) or not is_word_char(sql[j])):
            return keyword, j
    return None


def split_clauses(sql):
    """Cut the statement into pieces: [(keyword, text), ...].

    A new piece starts at every keyword that stands at the top level: not inside
    brackets (a subquery stays in its clause), not inside quotes and not inside a
    -- comment. The space before a keyword stays at the end of the piece before it,
    so the texts of the pieces put together give back exactly the statement.
    Text in front of the first keyword (the comment of a report query) is a piece
    of its own, with the keyword "Comment".
    """
    starts = []                         # (position, keyword) where a piece begins
    depth = 0                           # how many brackets are open
    quote = None                        # the quote character we are inside, or None
    i = 0
    while i < len(sql):
        ch = sql[i]
        if quote:
            if ch == quote:             # 'it''s' works too: the quote closes and opens again
                quote = None
            i += 1
        elif ch in "'\"":
            quote = ch
            i += 1
        elif sql.startswith("--", i):   # a comment runs to the end of the line
            end = sql.find("\n", i)
            i = len(sql) if end == -1 else end
        elif ch == "(":
            depth += 1
            i += 1
        elif ch == ")":
            depth -= 1
            i += 1
        else:
            found = keyword_at(sql, i) if depth == 0 else None
            if found:
                starts.append((i, found[0]))
                i = found[1]
            else:
                i += 1

    front = "Comment" if sql.lstrip().startswith("--") else "SQL"
    if not starts:                      # no keyword at all: one piece
        starts = [(0, front)]
    elif sql[:starts[0][0]].strip():    # text (a comment) in front of the first keyword
        starts.insert(0, (0, front))
    else:                               # only spaces in front: they join the first piece
        starts[0] = (0, starts[0][1])
    pieces = []
    for n, (start, keyword) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(sql)
        pieces.append((keyword, sql[start:end]))
    return pieces


def note_for(keyword, text, report=None):
    """The explanation of one piece: the note of its keyword plus at most two extra sentences."""
    if report:
        for (number, beginning), sentence in REPORT_NOTES.items():
            if number == report and text.startswith(beginning):
                return sentence
    sentences = [NOTES[keyword]]
    if "(SELECT" in text:
        sentences.append(SUBQUERY)
    used = [what for word, what in FUNCTIONS.items() if word in text]
    if used:
        sentences.append("Here " + ", ".join(used) + ".")
    if "%s" in text:
        sentences.append(PLACEHOLDER)
    return " ".join(sentences[:3])      # never more than three sentences


def sql_steps(sql, report=None):
    """The steps for the stepper macro: one step per piece, in the order the statement is written.

    report: the number of a query of db/03_queries.sql (Reports page), for its own sentences.
    Each step: {"title": keyword, "note": explanation, "parts": [{"text", "on"}, ...]};
    the parts are the whole statement, and "on" is true for the piece of this step.
    """
    pieces = split_clauses(sql)
    steps = []
    for n, (keyword, text) in enumerate(pieces):
        before = "".join(piece for _, piece in pieces[:n])
        after = "".join(piece for _, piece in pieces[n + 1:])
        parts = [{"text": before, "on": False}, {"text": text, "on": True}, {"text": after, "on": False}]
        steps.append({
            "title": keyword,
            "note": note_for(keyword, text, report),
            "parts": [part for part in parts if part["text"]],
        })
    return steps


# ---------------------------------------------------------------- page parts
# Which part of the page a statement builds. The code that runs a SELECT gives its
# part name, e.g. query(sql, params, part="reviews"). Every statement of a page has a
# part of its own. In the templates the part has one empty anchor
# <a id="part-NAME" class="part-anchor"></a> (the "Show on the page" link jumps there)
# and every element it builds carries data-part="NAME", so the page can frame exactly them.
# Name -> the sentence after "Builds:".
PARTS = {
    # every page
    "account": "your user name at the top right, with your role when the name does not already say it.",
    "menu": "the category links: in the menu row and the footer, and on a book list the category band or the side list with the number of books.",
    # book list (home page, a category, a search)
    "book-list": "the book cards of the list (title, authors, publisher, price, stock) and the number of books listed.",
    "ratings": "the stars and review counts on the cards.",
    "best-sellers": "the podium at the top and the Best sellers shelf: which books, in which order, and how many copies were ordered.",
    "new-arrivals": "the four books standing in the banner and the New arrivals shelf.",
    # book page
    "book": "the book itself: cover, title, publisher, price, stock, the highlights and the details grid.",
    "book-authors": "the author names: the Author line under the title and the Author row of the details.",
    "reviews": "the reviews with their rating summary, the stars and count under the title, and the number on the Reviews tab.",
    "review-form": "the card right of the reviews: the review form for a reader who ordered this book, a short note for anybody else.",
    "order-form": "the order form: its hidden field holds the number of your last order, so the same form cannot place a second order.",
    "related": "the cards under \"More in ...\": other books of the same category.",
    "related-ratings": "the stars and review counts on the cards under \"More in ...\".",
    # my orders
    "orders": "the rows of the orders table: number, date, address, total, status and the Cancel button.",
    "order-items": "the Items column: the books of each order.",
    # back office overview
    "numbers-books": "the two cards Titles and Copies in stock.",
    "numbers-sales": "the two cards Revenue and Orders.",
    "numbers-pending": "the Pending card.",
    "numbers-customers": "the Customers card.",
    "recent-orders": "the Latest orders table.",
    "low-stock": "the Low stock list: the books that have only a few copies left.",
    "top-books": "the Best sellers list with its bars.",
    # back office lists and forms
    "list": "the table of this page: one row for each record.",
    "form-authors": "the author check boxes of the form.",
    "form-publishers": "the choices of the Publisher list.",
    "form-categories": "the choices of the Category list.",
    "form-book": "the form fields filled with the saved values of this book, and its current cover.",
    "form-book-authors": "which author boxes are ticked: the authors this book has now.",
    "form-row": "the form, filled with the saved values of this record.",
    # Reports page
    "report-1": "the result table of Query 1: every order line with its customer, book, author and publisher.",
    "report-2": "the result table of Query 2: the sales of each category.",
    "report-3": "the result table of Query 3: the books that cost more than the average.",
}
# Database page: one statement per table counts its rows; each builds the number in its row.
for table in ["user_account", "author", "publisher", "category", "book",
              "book_author", "orders", "order_item", "review"]:     # the same list as TABLES in shop.py
    PARTS["rows-" + table] = "the number of rows of " + table + " in the table list."


def page_part(name):
    """The sentence after "Builds:" for a part name, or None (no part, or an unknown name)."""
    return PARTS.get(name) if isinstance(name, str) else None

# ------------------------------------------------------------------ colours
# The SQL shown on the pages is coloured like in an editor: keywords, function
# names, quoted text, numbers, comments and the %s placeholders. Every piece is
# escaped first, so text typed by a user can never become HTML.

COLOR_WORDS = set("""SELECT FROM WHERE JOIN LEFT RIGHT INNER OUTER ON AS AND OR NOT IN IS NULL LIKE ILIKE BETWEEN
GROUP ORDER BY HAVING LIMIT OFFSET DISTINCT ASC DESC INSERT INTO VALUES UPDATE SET DELETE RETURNING
BEGIN COMMIT ROLLBACK CREATE TABLE PRIMARY KEY FOREIGN REFERENCES UNIQUE CHECK DEFAULT CASCADE RESTRICT
GENERATED ALWAYS IDENTITY INTEGER VARCHAR NUMERIC TEXT TIMESTAMP DATE CURRENT_TIMESTAMP EXISTS UNION ALL
CASE WHEN THEN ELSE END TRUE FALSE FOR""".split())
COLOR_FUNCTIONS = set("COUNT SUM AVG MIN MAX ROUND STRING_AGG COALESCE".split())
COLOR_PIECE = re.compile(r"(--[^\n]*)|('(?:[^']|'')*')|(%s)|(\b\d+(?:\.\d+)?\b)|(\b[A-Z_]+\b)")


def sql_color(sql):
    """Return the SQL text as HTML with a <span> around every coloured piece."""
    out, pos = [], 0
    for m in COLOR_PIECE.finditer(sql or ""):
        out.append(str(escape(sql[pos:m.start()])))
        text = str(escape(m.group(0)))
        if m.group(1):
            kind = "c"
        elif m.group(2):
            kind = "s"
        elif m.group(3):
            kind = "p"
        elif m.group(4):
            kind = "n"
        elif m.group(5) in COLOR_WORDS:
            kind = "k"
        elif m.group(5) in COLOR_FUNCTIONS:
            kind = "f"
        else:
            kind = None
        out.append(f'<span class="q{kind}">{text}</span>' if kind else text)
        pos = m.end()
    out.append(str(escape((sql or "")[pos:])))
    return Markup("".join(out))
