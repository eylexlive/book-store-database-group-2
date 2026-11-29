"""Authentication (who are you?) and authorization (what may you do?)."""
import secrets
from functools import wraps

import psycopg
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute, query_one

bp = Blueprint("auth", __name__)


# ---------------------------------------------------------------- every request

@bp.before_app_request
def load_user():
    """Read the logged-in user from the database on every request.

    The session cookie only stores user_id. The role is read from the database
    each time, so a role change or a deleted account takes effect immediately.
    """
    g.user = None
    if "user_id" in session:
        g.user = query_one(
            "SELECT user_id, username, full_name, address, role"
            " FROM user_account WHERE user_id = %s",
            (session["user_id"],),
            part="account",
        )


@bp.before_app_request
def csrf_protect():
    """Reject every POST that does not carry the secret token of this session.

    Another web site cannot read the token, so it cannot submit our forms
    in the name of a logged-in user (Cross-Site Request Forgery).
    """
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        # compare_digest takes bytes, so a token with letters such as "ç" is refused too (not a crash).
        if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
            abort(400, "Invalid or missing CSRF token. Go back, reload the page and try again.")


def csrf_token():
    """Called from the templates: creates the token once per session."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


# ------------------------------------------------------------------- decorators

def login_required(view):
    """Only logged-in users may open this page; others are sent to /login."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in first.", "error")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    """Only admins may open this page; a logged-in customer gets 403 Forbidden."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in first.", "error")
            return redirect(url_for("auth.login"))
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


# ----------------------------------------------------------------------- routes

@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        user = query_one(
            "SELECT user_id, password_hash FROM user_account WHERE username = %s",
            (username,),
        )
        # check_password_hash hashes the typed password and compares the hashes.
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["user_id"]
            flash(f"Welcome back, {username}.", "ok")
            return redirect(url_for("shop.books"))
        flash("Wrong username or password.", "error")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You are logged out. See you soon.", "ok")
    return redirect(url_for("shop.books"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = request.form
        username = f.get("username", "").strip()
        password = f.get("password", "")
        full_name = f.get("full_name", "").strip()
        email = f.get("email", "").strip()
        if not username or not full_name or not email or len(password) < 6:
            flash("Username, full name and e-mail are required; password needs at least 6 characters.", "error")
            return render_template("register.html")
        try:
            # The role is fixed here: registration always creates a customer.
            # Only the hash of the password is stored (same method as the seed data).
            execute(
                """
                INSERT INTO user_account
                    (username, password_hash, full_name, email, phone, address, role)
                VALUES (%s, %s, %s, %s, %s, %s, 'customer')
                """,
                (username, generate_password_hash(password, method="pbkdf2:sha256"),
                 full_name, email,
                 f.get("phone", "").strip() or None, f.get("address", "").strip() or None),
            )
        except psycopg.errors.UniqueViolation:
            flash("This username or e-mail is already registered.", "error")
            return render_template("register.html")
        flash("Your account is ready. Log in to start.", "ok")
        return redirect(url_for("auth.login"))
    return render_template("register.html")
