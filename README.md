# PIF Portal

PIF Portal is a Flask and SQLite application for Pedal It Forward. It supports
order intake and pickup tracking, staff-managed volunteer/workshop records, and
public volunteer entry forms. The interface uses the Sharpie-on-whiteboard style
throughout.

The active database and private configuration are intentionally outside Git (`.env`, `data/`, `backups/`). Planning, audit, and UAT documentation (`design/`, `TASKS.md`, etc.) are also kept local-only via `.gitignore` so the repository stays lean for server deployment.

## What the application currently does

| Area | Implemented capabilities |
| --- | --- |
| **Orders** | Order Desk, Order Explorer (frozen `Order ID` + `Contact Name`, sticky header, synced top scroll), New Order (with database contact autofill), full-text search, type filters, requester links (with generated date), and line-by-line status actions. |
| **Order workflow** | New submissions create Open lines. Open lines can be Contacted or Cancelled; Contacted lines can be Completed (with unpicked-only `bike_inventory` tag lookup, optional missing-tag creation, and `/inventory/<id>` links) or Cancelled; Cancelled lines restore to Open. |
| **Pickup policy** | Public orders have a 7-day window and Pedal Partner orders a 28-day window after Contacted. Speciality has no fixed deadline. Completion requires a pickup date and a positive whole-number tag; inventory matching is not required. |
| **Reporting** | Bike Distribution counts completed order lines by pickup date, shop, month, and year. Each completed recipient bike counts separately. |
| **Workshop** | Staff can manage volunteers, record finished bikes and contributions, and record/correct/void volunteer hours with a weekly activity heatmap. |
| **Volunteer entry** | Volunteers can use a shop-specific URL to self-report hours or a finished-bike contribution, select an active profile, view their yearly weekly impact grid, and optionally remember that profile on their device. |
| **Email** | Order confirmation, pickup-ready, and pickup-reminder templates support preview, disabled, test-sink, and explicitly enabled live SMTP modes. |

Orders and inventory remain independent by design. A completed order can use a
new numeric tag even when the Finished Bike Inventory and volunteer tables are
empty.

## Local setup & production entry points

The project expects a local virtual environment at `.venv`.

```sh
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Running `app.py` starts Flask’s development server (configured on `http://127.0.0.1:5001` for local dev). For production, serve [wsgi.py](wsgi.py) (`application`) behind a WSGI server and HTTPS reverse proxy with `PIF_ENV=production` and a strong `SECRET_KEY` (≥ 16 characters), and schedule [scripts/send_reminders.py](scripts/send_reminders.py) via cron or systemd timer.

If activation is unavailable, use the project executable directly:

```sh
.venv/bin/python app.py
```

## Configuration and email safety

Configuration is loaded from `.env`, which is ignored by Git. Never commit
credentials, databases, spreadsheet exports, or email previews.

Safe development defaults are:

```dotenv
EMAIL_MODE=preview
EMAIL_PREVIEW_DIR=data/email_previews
EMAIL_LIVE_ENABLED=false
EMAIL_REMINDERS_ENABLED=false
```

- `preview` writes a local HTML preview and does not connect to SMTP.
- `disabled` suppresses all email work.
- `test` sends only to the one configured test recipient.
- `live` requires both `EMAIL_MODE=live` and `EMAIL_LIVE_ENABLED=true`.
- Pickup reminders require their separate `EMAIL_REMINDERS_ENABLED=true` switch.

Email delivery happens after a successful order/status transaction. A missing
email address or mail failure does not undo the saved order action. The code uses
generic SMTP with STARTTLS; it does not contain a Gmail API or OAuth integration.

## Workshop schema setup

Workshop pages require an explicit additive setup on a backed-up database. Stop
the app first and rehearse against a disposable copy before any `--apply` use.

```sh
python scripts/admin_db.py --db /path/to/pif.db init
python scripts/admin_db.py --db /path/to/pif.db init --apply \
  --actor USER --reason 'Enable workshop entry'
```

This setup creates or upgrades workshop/audit tables without importing staged
spreadsheets or changing order history. It backs up the database before writes.
The staff-maintained workshop flows use volunteer IDs to link contributions and
time logs; public forms accept only active volunteers.

## Data maintenance boundaries

- `scripts/admin_db.py` previews and applies controlled order-line corrections,
  inventory inserts, backups, and audits.
- `scripts/migrate_history.py` rehearses migration of the older normalized July
  CSV set only. It is **not** the importer for the pending Excel workbook.
- `scripts/fix_duplicate_shops.py` and `scripts/fix_person_ids.py` are legacy
  repair tools. Use them only with a known database path and a backup.
- `data/` is ignored because it contains private database, workbook, staging,
  backup, and preview material.
- Run `.venv/bin/python scripts/migrate_db.py --apply` for versioned schema migrations (`migrations.py`).

## Tests

Run Python checks with safe email overrides and temporary test databases:

```sh
PYTHONDONTWRITEBYTECODE=1 \
EMAIL_MODE=disabled \
EMAIL_LIVE_ENABLED=false \
EMAIL_REMINDERS_ENABLED=false \
.venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
```

The current suite passes **172 Python tests**. The repository also contains a Node built-in test (run in GitHub Actions CI):

```sh
node --test tests/test_order_actions.cjs
```

No test should send real email or use the active database.

## Current operational notes

- Production serving uses [wsgi.py](wsgi.py) (`debug=False`) with `PIF_ENV=production` and a mandatory `SECRET_KEY` (≥ 16 chars); `app.py` is for local development only.
- Staff accounts have no role model; authenticated staff have the same portal capabilities.
- Public volunteer selection is self-attribution, not volunteer authentication.
- Historical Google Sheets final cutover remains separate from UAT and is gated on switch-over sign-off.
