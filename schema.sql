-- Dara Kebab — Work Hours & Pay Tracker
-- SQLite schema. All money is in Polish złoty (PLN).

PRAGMA foreign_keys = ON;

-- Branches / locations of Dara Kebab (managed by the big manager).
CREATE TABLE IF NOT EXISTS branches (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT    NOT NULL,
    address   TEXT    NOT NULL DEFAULT '',
    active    INTEGER NOT NULL DEFAULT 1
);

-- Everyone who gets paid. The `id` is the unique worker ID shown like #001.
-- Small managers who also earn hours have a row here too.
CREATE TABLE IF NOT EXISTS workers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT    NOT NULL,
    hourly_wage REAL    NOT NULL DEFAULT 0,   -- PLN per hour
    active      INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Manager logins. role: 'big' (owner/admin) or 'small' (shift lead).
-- shift is 1 or 2 for small managers, NULL for the big manager.
-- worker_id links a small manager to their worker row so their own hours/pay are tracked.
CREATE TABLE IF NOT EXISTS accounts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    full_name     TEXT    NOT NULL DEFAULT '',
    role          TEXT    NOT NULL CHECK (role IN ('big','small')),
    shift         INTEGER CHECK (shift IN (1,2)),
    worker_id     INTEGER REFERENCES workers(id) ON DELETE SET NULL,
    active        INTEGER NOT NULL DEFAULT 1
);

-- One row per worker per shift-day.
-- wage_snapshot freezes the wage at entry time so changing a wage never rewrites old payroll.
-- pay = round(hours * wage_snapshot, 2). paid/paid_date track the boss handing over money.
CREATE TABLE IF NOT EXISTS time_entries (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id     INTEGER NOT NULL REFERENCES workers(id) ON DELETE CASCADE,
    branch_id     INTEGER NOT NULL REFERENCES branches(id) ON DELETE RESTRICT,
    shift         INTEGER NOT NULL CHECK (shift IN (1,2)),
    work_date     TEXT    NOT NULL,            -- YYYY-MM-DD
    hours         REAL    NOT NULL CHECK (hours >= 0),
    wage_snapshot REAL    NOT NULL,
    pay           REAL    NOT NULL,
    paid          INTEGER NOT NULL DEFAULT 0,
    paid_date     TEXT,
    entered_by    INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_entries_worker ON time_entries(worker_id);
CREATE INDEX IF NOT EXISTS idx_entries_date   ON time_entries(work_date);
CREATE INDEX IF NOT EXISTS idx_entries_paid   ON time_entries(paid);
