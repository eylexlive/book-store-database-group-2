"""Book Store web app (CMPE341 Group 2). Entry point: creates the Flask app."""
import os

import psycopg
from flask import Flask, flash, g, redirect, render_template, request, session, url_for

import admin
import auth
import db
import shop
from explain import page_part, sql_color, sql_steps

app = Flask(__name__)
# Signs the session cookie. Comes from the environment; same value for all workers.
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024    # cover pictures: at most 2 MB

app.register_blueprint(auth.bp)     # /login, /logout, /register
app.register_blueprint(shop.bp)     # customer pages
app.register_blueprint(admin.bp)    # /admin/...

app.teardown_appcontext(db.close_db)                 # close the connection after each request
app.jinja_env.globals["csrf_token"] = auth.csrf_token  # {{ csrf_token() }} in the forms
app.jinja_env.globals["sql_steps"] = sql_steps     # {{ sql_steps(statement) }}: the "Step by step" boxes
app.jinja_env.filters["sql_color"] = sql_color      # {{ statement.sql|sql_color }}: coloured SQL text
app.jinja_env.globals["page_part"] = page_part     # {{ page_part(name) }}: "Builds: ..." under a statement


# ---- "SQL behind this page" (the list itself is collected in db.remember) ----
# A form (POST) does its work and then redirects to another page, so the SQL
# of the form would never be shown. We keep it in the session for one page.

@app.after_request
def keep_sql_of_form(response):
    if request.method == "POST" and response.status_code == 302:
        session["last_sql"] = g.get("sql_log", [])[-12:]
    # Our pages may be shown in a frame of our own site only (the small page
    # pictures of the SQL list), never inside another site.
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    return response


@app.before_request
def take_sql_of_last_form():
    # A page picture (?preview=1) has no SQL list, so it must leave the SQL of
    # the last form for the real page.
    if "preview" in request.args:
        g.last_sql = []
    else:
        g.last_sql = session.pop("last_sql", [])


@app.context_processor
def shop_menu():
    """Give every page the category menu: each category with its number of books."""
    menu = db.query(
        """
        SELECT c.category_id, c.name, COUNT(b.book_id) AS book_count
        FROM category c
        LEFT JOIN book b ON b.category_id = c.category_id
        GROUP BY c.category_id, c.name
        ORDER BY c.name
        """,
        part="menu",
    )
    return {"menu_categories": menu}


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
def error_page(error):
    # The error page shows none of the parts that the statements of this request
    # were going to build, so their "Show on the page" links are left out
    # (only the account at the top right is still on the page).
    for statement in g.get("sql_log", []):
        if statement["part"] != "account":
            statement["part"] = None
    return render_template("error.html", error=error), error.code


@app.errorhandler(psycopg.errors.IntegrityError)
@app.errorhandler(psycopg.errors.DataError)
def database_rejected(error):
    """The database refused the data (a constraint did its job).

    Show a friendly message instead of a crash page and go back to the form.
    """
    if isinstance(error, psycopg.errors.UniqueViolation):
        message = "Not saved: this value already exists (it must be unique)."
    elif isinstance(error, psycopg.errors.ForeignKeyViolation):
        message = "Not possible: other records still refer to this record."
    elif isinstance(error, psycopg.errors.NotNullViolation):
        message = "Not saved: a required field is empty."
    elif isinstance(error, psycopg.errors.CheckViolation):
        message = "Not saved: a value is outside the allowed range."
    else:
        message = "Not saved: a value has the wrong format or is too long."
    flash(message, "error")
    return redirect(request.referrer or url_for("shop.books"))


if __name__ == "__main__":
    # Only for running without Docker. In the container gunicorn imports "app".
    app.run(debug=True, port=8000)
