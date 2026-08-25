"""Dara Kebab — Work Hours & Pay Tracker (Flask app).

Run:  python app.py   ->  http://localhost:5000
On first run you'll be asked for the big-manager username/password (saved to config.json).
"""
import os
import json
import io
from datetime import date, datetime

from flask import (
    Flask, render_template, request, redirect, url_for, session,
    flash, make_response, send_file, g,
)

import db
import i18n
from auth import current_account, verify_login, login_required, big_only

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")


# ---- config (mirrors the other bots' config_yukla / config_saqlash) ------

def config_yukla():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def config_saqlash(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def ensure_config():
    cfg = config_yukla()
    changed = False
    if not cfg.get("secret_key"):
        cfg["secret_key"] = os.urandom(24).hex()
        changed = True
    if not cfg.get("admin_username"):
        print("=== Dara Kebab — first-run setup ===")
        cfg["admin_username"] = input("Big-manager username: ").strip() or "admin"
        cfg["admin_password"] = input("Big-manager password: ").strip() or "kebab123"
        changed = True
    if changed:
        config_saqlash(cfg)
    return cfg


# ---- app factory ---------------------------------------------------------

cfg = ensure_config()
db.init_db(cfg["admin_username"], cfg.get("admin_password", "kebab123"))

app = Flask(__name__)
app.secret_key = cfg["secret_key"]


def money(value):
    try:
        return f"{float(value):,.2f} zł"
    except (TypeError, ValueError):
        return "0.00 zł"


app.jinja_env.filters["money"] = money


@app.context_processor
def inject_globals():
    return {
        "t": i18n.t,
        "current_lang": i18n.current_lang(),
        "languages": i18n.LANGUAGES,
        "account": current_account(),
        "today": date.today().isoformat(),
    }


# ---- auth ----------------------------------------------------------------

@app.route("/")
def index():
    acc = current_account()
    if acc is None:
        return redirect(url_for("login"))
    return redirect(url_for("dashboard") if acc["role"] == "big" else url_for("shift"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        acc = verify_login(request.form.get("username", ""), request.form.get("password", ""))
        if acc:
            session.clear()
            session["account_id"] = acc["id"]
            nxt = request.args.get("next")
            return redirect(nxt or url_for("index"))
        flash(i18n.t("login_error"), "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/lang/<code>")
def set_lang(code):
    resp = make_response(redirect(request.referrer or url_for("index")))
    if code in i18n.LANGUAGES:
        resp.set_cookie("lang", code, max_age=60 * 60 * 24 * 365)
    return resp


# ---- big manager: dashboard ---------------------------------------------

@app.route("/admin")
@big_only
def dashboard():
    today = date.today().isoformat()
    workers_count = db.query("SELECT COUNT(*) n FROM workers WHERE active=1", one=True)["n"]
    branches_count = db.query("SELECT COUNT(*) n FROM branches WHERE active=1", one=True)["n"]
    outstanding = db.query("SELECT COALESCE(SUM(pay),0) s FROM time_entries WHERE paid=0", one=True)["s"]

    today_rows = db.query(
        "SELECT te.shift, w.full_name, te.hours, te.pay, b.name AS branch "
        "FROM time_entries te JOIN workers w ON w.id=te.worker_id "
        "JOIN branches b ON b.id=te.branch_id WHERE te.work_date=? "
        "ORDER BY te.shift, w.full_name",
        (today,),
    )
    shift_summary = db.query(
        "SELECT shift, COALESCE(SUM(hours),0) hours, COALESCE(SUM(pay),0) pay "
        "FROM time_entries WHERE work_date=? GROUP BY shift ORDER BY shift",
        (today,),
    )
    return render_template(
        "admin/dashboard.html",
        workers_count=workers_count, branches_count=branches_count,
        outstanding=outstanding, today_rows=today_rows, shift_summary=shift_summary,
    )


# ---- big manager: branches ----------------------------------------------

@app.route("/admin/branches", methods=["GET", "POST"])
@big_only
def branches():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        address = request.form.get("address", "").strip()
        bid = request.form.get("id")
        if not name:
            flash(i18n.t("required_field"), "error")
        elif bid:
            db.execute("UPDATE branches SET name=?, address=? WHERE id=?", (name, address, bid))
            flash(i18n.t("updated"), "ok")
        else:
            db.execute("INSERT INTO branches (name, address) VALUES (?, ?)", (name, address))
            flash(i18n.t("saved"), "ok")
        return redirect(url_for("branches"))
    rows = db.query("SELECT * FROM branches ORDER BY active DESC, name")
    return render_template("admin/branches.html", branches=rows)


@app.route("/admin/branches/<int:bid>/toggle", methods=["POST"])
@big_only
def toggle_branch(bid):
    db.execute("UPDATE branches SET active = 1 - active WHERE id=?", (bid,))
    return redirect(url_for("branches"))


# ---- big manager: workers -----------------------------------------------

@app.route("/admin/workers", methods=["GET", "POST"])
@big_only
def workers():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        wage = request.form.get("hourly_wage", "0").strip()
        wid = request.form.get("id")
        try:
            wage = max(0.0, float(wage))
        except ValueError:
            wage = 0.0
        if not name:
            flash(i18n.t("required_field"), "error")
        elif wid:
            db.execute("UPDATE workers SET full_name=?, hourly_wage=? WHERE id=?", (name, wage, wid))
            flash(i18n.t("updated"), "ok")
        else:
            db.execute("INSERT INTO workers (full_name, hourly_wage) VALUES (?, ?)", (name, wage))
            flash(i18n.t("saved"), "ok")
        return redirect(url_for("workers"))
    rows = db.query("SELECT * FROM workers ORDER BY active DESC, id")
    return render_template("admin/workers.html", workers=rows)


@app.route("/admin/workers/<int:wid>/toggle", methods=["POST"])
@big_only
def toggle_worker(wid):
    db.execute("UPDATE workers SET active = 1 - active WHERE id=?", (wid,))
    return redirect(url_for("workers"))


# ---- big manager: small-manager accounts --------------------------------

@app.route("/admin/managers", methods=["GET", "POST"])
@big_only
def managers():
    from werkzeug.security import generate_password_hash
    if request.method == "POST":
        mid = request.form.get("id")
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        shift = request.form.get("shift") or None
        worker_id = request.form.get("worker_id") or None

        if not username or not full_name:
            flash(i18n.t("required_field"), "error")
            return redirect(url_for("managers"))

        dupe = db.query(
            "SELECT id FROM accounts WHERE username=? AND id != ?",
            (username, mid or 0), one=True,
        )
        if dupe:
            flash(i18n.t("duplicate_username"), "error")
            return redirect(url_for("managers"))

        if mid:
            if password:
                db.execute(
                    "UPDATE accounts SET full_name=?, username=?, password_hash=?, shift=?, worker_id=? "
                    "WHERE id=? AND role='small'",
                    (full_name, username, generate_password_hash(password), shift, worker_id, mid),
                )
            else:
                db.execute(
                    "UPDATE accounts SET full_name=?, username=?, shift=?, worker_id=? "
                    "WHERE id=? AND role='small'",
                    (full_name, username, shift, worker_id, mid),
                )
            flash(i18n.t("updated"), "ok")
        else:
            db.execute(
                "INSERT INTO accounts (username, password_hash, full_name, role, shift, worker_id) "
                "VALUES (?, ?, ?, 'small', ?, ?)",
                (username, generate_password_hash(password or "1234"), full_name, shift, worker_id),
            )
            flash(i18n.t("saved"), "ok")
        return redirect(url_for("managers"))

    rows = db.query(
        "SELECT a.*, w.full_name AS worker_name FROM accounts a "
        "LEFT JOIN workers w ON w.id=a.worker_id WHERE a.role='small' ORDER BY a.active DESC, a.shift, a.username"
    )
    worker_opts = db.query("SELECT id, full_name FROM workers WHERE active=1 ORDER BY full_name")
    return render_template("admin/managers.html", managers=rows, workers=worker_opts)


@app.route("/admin/managers/<int:mid>/toggle", methods=["POST"])
@big_only
def toggle_manager(mid):
    db.execute("UPDATE accounts SET active = 1 - active WHERE id=? AND role='small'", (mid,))
    return redirect(url_for("managers"))


# ---- small manager: shift hours entry -----------------------------------

@app.route("/shift", methods=["GET", "POST"])
@login_required
def shift():
    acc = current_account()
    if acc["role"] != "small":
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        work_date = request.form.get("work_date") or date.today().isoformat()
        branch_id = request.form.get("branch_id")
        worker_ids = request.form.getlist("worker_id")
        hours_list = request.form.getlist("hours")
        saved = 0
        if branch_id:
            for w_id, hrs in zip(worker_ids, hours_list):
                if not w_id or not hrs:
                    continue
                try:
                    hrs = float(hrs)
                except ValueError:
                    continue
                if hrs <= 0:
                    continue
                worker = db.query("SELECT hourly_wage FROM workers WHERE id=? AND active=1", (w_id,), one=True)
                if not worker:
                    continue
                wage = worker["hourly_wage"]
                pay = round(hrs * wage, 2)
                db.execute(
                    "INSERT INTO time_entries "
                    "(worker_id, branch_id, shift, work_date, hours, wage_snapshot, pay, entered_by) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (w_id, branch_id, acc["shift"], work_date, hrs, wage, pay, acc["id"]),
                )
                saved += 1
        if saved:
            flash(i18n.t("saved_ok"), "ok")
        return redirect(url_for("shift", d=work_date))

    view_date = request.args.get("d") or date.today().isoformat()
    branches_list = db.query("SELECT id, name FROM branches WHERE active=1 ORDER BY name")
    workers_list = db.query("SELECT id, full_name, hourly_wage FROM workers WHERE active=1 ORDER BY full_name")
    entries = db.query(
        "SELECT te.*, w.full_name AS worker_name, b.name AS branch_name "
        "FROM time_entries te JOIN workers w ON w.id=te.worker_id JOIN branches b ON b.id=te.branch_id "
        "WHERE te.entered_by=? AND te.work_date=? ORDER BY te.id DESC",
        (acc["id"], view_date),
    )
    return render_template(
        "shift/entry.html",
        branches=branches_list, workers=workers_list, entries=entries, view_date=view_date,
    )


@app.route("/shift/<int:eid>/delete", methods=["POST"])
@login_required
def shift_delete(eid):
    acc = current_account()
    # small managers may only delete their own unpaid entries
    db.execute("DELETE FROM time_entries WHERE id=? AND entered_by=? AND paid=0", (eid, acc["id"]))
    return redirect(request.referrer or url_for("shift"))


# ---- big manager: all entries (view / edit / delete) --------------------

@app.route("/admin/entries", methods=["GET"])
@big_only
def entries():
    f_worker = request.args.get("worker_id") or ""
    f_branch = request.args.get("branch_id") or ""
    f_shift = request.args.get("shift") or ""
    f_from = request.args.get("from") or ""
    f_to = request.args.get("to") or ""

    sql = (
        "SELECT te.*, w.full_name AS worker_name, b.name AS branch_name, a.full_name AS by_name "
        "FROM time_entries te JOIN workers w ON w.id=te.worker_id "
        "JOIN branches b ON b.id=te.branch_id LEFT JOIN accounts a ON a.id=te.entered_by WHERE 1=1"
    )
    args = []
    if f_worker:
        sql += " AND te.worker_id=?"; args.append(f_worker)
    if f_branch:
        sql += " AND te.branch_id=?"; args.append(f_branch)
    if f_shift:
        sql += " AND te.shift=?"; args.append(f_shift)
    if f_from:
        sql += " AND te.work_date>=?"; args.append(f_from)
    if f_to:
        sql += " AND te.work_date<=?"; args.append(f_to)
    sql += " ORDER BY te.work_date DESC, te.shift, te.id DESC"
    rows = db.query(sql, args)

    return render_template(
        "admin/entries.html",
        entries=rows,
        workers=db.query("SELECT id, full_name FROM workers ORDER BY full_name"),
        branches=db.query("SELECT id, name FROM branches ORDER BY name"),
        f={"worker_id": f_worker, "branch_id": f_branch, "shift": f_shift, "from": f_from, "to": f_to},
    )


@app.route("/admin/entries/<int:eid>/edit", methods=["POST"])
@big_only
def entry_edit(eid):
    row = db.query("SELECT * FROM time_entries WHERE id=?", (eid,), one=True)
    if row:
        try:
            hours = max(0.0, float(request.form.get("hours", row["hours"])))
        except ValueError:
            hours = row["hours"]
        branch_id = request.form.get("branch_id") or row["branch_id"]
        shift = request.form.get("shift") or row["shift"]
        work_date = request.form.get("work_date") or row["work_date"]
        pay = round(hours * row["wage_snapshot"], 2)
        db.execute(
            "UPDATE time_entries SET hours=?, pay=?, branch_id=?, shift=?, work_date=? WHERE id=?",
            (hours, pay, branch_id, shift, work_date, eid),
        )
        flash(i18n.t("updated"), "ok")
    return redirect(request.referrer or url_for("entries"))


@app.route("/admin/entries/<int:eid>/delete", methods=["POST"])
@big_only
def entry_delete(eid):
    db.execute("DELETE FROM time_entries WHERE id=?", (eid,))
    flash(i18n.t("deleted"), "ok")
    return redirect(request.referrer or url_for("entries"))


# ---- big manager: reports + Excel export --------------------------------

def _report_rows(args):
    sql = (
        "SELECT w.id AS worker_id, w.full_name AS worker_name, te.shift, "
        "COALESCE(SUM(te.hours),0) hours, COALESCE(SUM(te.pay),0) pay "
        "FROM time_entries te JOIN workers w ON w.id=te.worker_id WHERE 1=1"
    )
    params = []
    if args.get("worker_id"):
        sql += " AND te.worker_id=?"; params.append(args["worker_id"])
    if args.get("branch_id"):
        sql += " AND te.branch_id=?"; params.append(args["branch_id"])
    if args.get("shift"):
        sql += " AND te.shift=?"; params.append(args["shift"])
    if args.get("from"):
        sql += " AND te.work_date>=?"; params.append(args["from"])
    if args.get("to"):
        sql += " AND te.work_date<=?"; params.append(args["to"])
    sql += " GROUP BY w.id, te.shift ORDER BY w.full_name, te.shift"
    return db.query(sql, params)


@app.route("/admin/reports")
@big_only
def reports():
    f = {k: request.args.get(k, "") for k in ("worker_id", "branch_id", "shift", "from", "to")}
    rows = _report_rows(f) if any(f.values()) or request.args.get("generate") else _report_rows({})
    total_hours = sum(r["hours"] for r in rows)
    total_pay = sum(r["pay"] for r in rows)
    return render_template(
        "admin/reports.html",
        rows=rows, total_hours=total_hours, total_pay=total_pay, f=f,
        workers=db.query("SELECT id, full_name FROM workers ORDER BY full_name"),
        branches=db.query("SELECT id, name FROM branches ORDER BY name"),
    )


@app.route("/admin/reports/export")
@big_only
def reports_export():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    f = {k: request.args.get(k, "") for k in ("worker_id", "branch_id", "shift", "from", "to")}
    rows = _report_rows(f)

    wb = Workbook()
    ws = wb.active
    ws.title = "Dara Kebab"
    headers = ["Worker", "Shift", "Hours", "Pay (PLN)"]
    ws.append(headers)
    head_fill = PatternFill("solid", fgColor="2A1B12")
    for c in ws[1]:
        c.font = Font(bold=True, color="FFB877")
        c.fill = head_fill
    for r in rows:
        ws.append([r["worker_name"], f"Shift {r['shift']}", r["hours"], round(r["pay"], 2)])
    ws.append([])
    ws.append(["TOTAL", "", sum(r["hours"] for r in rows), round(sum(r["pay"] for r in rows), 2)])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for col, width in zip("ABCD", (28, 12, 10, 14)):
        ws.column_dimensions[col].width = width

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    fname = f"dara_kebab_report_{date.today().isoformat()}.xlsx"
    return send_file(
        buf, as_attachment=True, download_name=fname,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ---- big manager: payroll (paid / unpaid) -------------------------------

@app.route("/admin/payroll", methods=["GET", "POST"])
@big_only
def payroll():
    if request.method == "POST":
        worker_id = request.form.get("worker_id")
        if worker_id:
            db.execute(
                "UPDATE time_entries SET paid=1, paid_date=? WHERE worker_id=? AND paid=0",
                (date.today().isoformat(), worker_id),
            )
            flash(i18n.t("mark_paid_done"), "ok")
        return redirect(url_for("payroll"))

    rows = db.query(
        "SELECT w.id, w.full_name, "
        "COALESCE(SUM(CASE WHEN te.paid=0 THEN te.pay ELSE 0 END),0) AS owed, "
        "COALESCE(SUM(CASE WHEN te.paid=0 THEN te.hours ELSE 0 END),0) AS owed_hours, "
        "COALESCE(SUM(CASE WHEN te.paid=1 THEN te.pay ELSE 0 END),0) AS paid_total "
        "FROM workers w LEFT JOIN time_entries te ON te.worker_id=w.id "
        "WHERE w.active=1 GROUP BY w.id ORDER BY owed DESC, w.full_name"
    )
    total_owed = sum(r["owed"] for r in rows)
    return render_template("admin/payroll.html", rows=rows, total_owed=total_owed)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
