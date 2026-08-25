# Dara Kebab — Work Hours & Pay Tracker

A small web app for the **Dara Kebab** restaurant chain to track how many hours each worker
worked, at which branch, on which shift — and calculate their pay in **Polish złoty (PLN)**.

Interface available in **Polski · English · O'zbek · Türkçe** (switch any time from the top bar).

## Roles

- **Big manager (owner)** — the admin panel: registers workers (each gets a unique ID like `#001`),
  sets hourly wages, manages branches, creates small-manager logins, sees reports, exports payroll,
  and marks salaries as **paid** when the money is handed over.
- **Small manager** — works the floor. Each shift has its own small manager. After the shift he opens
  **Enter Hours**, picks the branch, and types each worker's hours (his own included). Pay is auto-calculated.
- **Workers** — registered records only; they do not log in.

Two shifts (**Shift 1 / Shift 2**) are always kept separate in every report.

## Setup & Run

```bash
cd dara_kebab
pip install -r requirements.txt
python app.py
```

On the **first run** you'll be asked for a big-manager username and password (saved to `config.json`).
Then open **http://localhost:5000** and log in.

> To run on the restaurant's own computer/tablet for everyone on the local network, the app already
> listens on `0.0.0.0:5000` — other devices can reach it at `http://<that-PC's-IP>:5000`.

## First steps as the big manager

1. **Branches** → add your locations.
2. **Workers** → add each worker; set their **hourly wage** (PLN). The system assigns the ID.
3. **Managers** → create a login for each shift's small manager. To pay a small manager for his own
   hours, link his account to his worker record ("Paid as worker").
4. Small managers log in and use **Enter Hours** after each shift.
5. **Reports** → filter and **Export to Excel**. **Payroll** → mark salaries paid.

## Files

| File | Purpose |
|------|---------|
| `app.py` | Flask app + all routes |
| `db.py` | SQLite connection, schema init, seed admin, query helpers |
| `auth.py` | login/role decorators, password checks |
| `i18n.py` + `translations/*.json` | 4-language interface |
| `schema.sql` | database tables |
| `templates/`, `static/` | Jinja templates + the "Ember & Brass" CSS/JS |
| `config.json` | secret key + admin seed (git-ignored) |
| `dara.db` | SQLite database, created on first run (git-ignored) |

## Notes

- Pay = `hours × hourly_wage`, rounded to 2 decimals. The wage is **snapshotted** onto each entry, so
  changing a worker's wage later never rewrites past payroll.
- All money is PLN (`zł`).
