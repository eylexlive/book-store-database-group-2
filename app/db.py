"""Database helpers. No ORM: every query in this project is hand-written SQL."""
import inspect
import os
from contextlib import contextmanager

import psycopg
from flask import g
from psycopg.rows import dict_row

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://bookstore:bookstore@localhost:5432/bookstore"
)


def get_db():
    """Return the connection of the current request (opened on first use).

    autocommit=True: a single statement is saved immediately.
    When several statements must succeed or fail together we write
    `with transaction():` (see below: BEGIN ... COMMIT, or ROLLBACK on error).
    dict_row: rows come back as dictionaries, e.g. row["title"].
    """
    if "db" not in g:
        g.db = psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=True)
    return g.db


def close_db(error=None):
    """Close the connection at the end of every request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def show_value(value):
    """How a value is printed under its statement: text in quotes, numbers as they are."""
    if value is None:
        return "NULL"
    if isinstance(value, str):
        if value.startswith(("pbkdf2:", "scrypt:")):
            return "(password hash, hidden)"
        if len(value) > 40:
            value = value[:40] + "..."
        return "'" + value + "'"
    return str(value)


def remember(sql, params=(), part=None):
    """Note an SQL statement that ran during this request, with its values.

    base.html prints these notes at the bottom of the page ("SQL behind this
    page"): the text with its %s placeholders and, under it, the values that
    were sent for the placeholders, in the same order.
    part: the name of the part of the page this statement builds (see PARTS in
    explain.py), or None for a statement that builds nothing on the page.
    """
    if "sql_log" not in g:
        g.sql_log = []
    g.sql_log.append({
        "sql": inspect.cleandoc(sql),            # cleandoc removes the indentation
        "values": [show_value(value) for value in params],
        "part": part,
    })


def query(sql, params=(), part=None):
    """Run a SELECT and return all rows.

    Values are always passed separately as params (%s placeholders), never
    pasted into the SQL string. This prevents SQL injection.
    part: which part of the page the rows build (only noted for the SQL list).
    """
    remember(sql, params, part)
    return get_db().execute(sql, params).fetchall()


def query_one(sql, params=(), part=None):
    """Run a SELECT and return the first row, or None."""
    remember(sql, params, part)
    return get_db().execute(sql, params).fetchone()


def execute(sql, params=(), part=None):
    """Run an INSERT / UPDATE / DELETE. Returns the cursor (rowcount, fetchone)."""
    remember(sql, params, part)
    return get_db().execute(sql, params)


@contextmanager
def transaction():
    """Several statements that are saved together, or not at all.

        with transaction():        BEGIN
            ...statements...       one of them fails -> ROLLBACK, nothing is saved
                                   all of them work  -> COMMIT, everything is saved
    """
    execute("BEGIN")
    try:
        yield                      # the statements inside the with block run here
    except Exception:
        execute("ROLLBACK")
        raise                      # the caller still sees the error
    execute("COMMIT")


def restore_stock(order_id):
    """Put the books of an order back on the shelf (used when it is cancelled)."""
    items = query("SELECT book_id, quantity FROM order_item WHERE order_id = %s", (order_id,))
    for item in items:
        execute("UPDATE book SET stock_quantity = stock_quantity + %s WHERE book_id = %s",
                (item["quantity"], item["book_id"]))
