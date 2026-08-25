"""SQLite data layer for the Dara Kebab hours tracker.

One file, plain stdlib sqlite3 — no ORM. The DB lives next to this file as dara.db
and is created from schema.sql on first run, then seeded with one big-manager account.
"""
import os
import sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "dara.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")


def get_db():
    """Open a connection with row access by column name and FKs enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(admin_user, admin_pass, admin_name="Big Manager"):
    """Create tables if missing and ensure a big-manager account exists."""
    conn = get_db()
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())

    existing = conn.execute("SELECT COUNT(*) AS n FROM accounts WHERE role='big'").fetchone()
    if existing["n"] == 0:
        conn.execute(
            "INSERT INTO accounts (username, password_hash, full_name, role, shift, worker_id, active) "
            "VALUES (?, ?, ?, 'big', NULL, NULL, 1)",
            (admin_user, generate_password_hash(admin_pass), admin_name),
        )
    conn.commit()
    conn.close()


# ---- small query helpers -------------------------------------------------

def query(sql, args=(), one=False):
    conn = get_db()
    cur = conn.execute(sql, args)
    rows = cur.fetchall()
    conn.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    """Run a write and return lastrowid."""
    conn = get_db()
    cur = conn.execute(sql, args)
    conn.commit()
    rowid = cur.lastrowid
    conn.close()
    return rowid
