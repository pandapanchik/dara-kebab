"""Authentication helpers: login state, role guards, password checks."""
from functools import wraps
from flask import session, redirect, url_for, request, g
from werkzeug.security import check_password_hash

import db


def current_account():
    """Return the logged-in account row (or None), cached on g per request."""
    if "account" in g:
        return g.account
    acc = None
    aid = session.get("account_id")
    if aid is not None:
        acc = db.query("SELECT * FROM accounts WHERE id=? AND active=1", (aid,), one=True)
    g.account = acc
    return acc


def verify_login(username, password):
    """Return the account row if credentials are valid and active, else None."""
    acc = db.query("SELECT * FROM accounts WHERE username=? AND active=1", (username,), one=True)
    if acc and check_password_hash(acc["password_hash"], password):
        return acc
    return None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_account() is None:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def big_only(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        acc = current_account()
        if acc is None:
            return redirect(url_for("login", next=request.path))
        if acc["role"] != "big":
            return redirect(url_for("shift"))
        return view(*args, **kwargs)
    return wrapped
