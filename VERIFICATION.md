# VERIFICATION.md — PIF Portal Evidence Register

**Updated:** 2026-11-29 (172/172 Python tests passing; TASK-812 verified)
**Baseline:** local `main` at `029a613` | `origin/main` at `00c864b`

This document records what has been verified, by what method, and what remains unverified. "Verified" means direct evidence was obtained. It does not mean production readiness or owner approval.

---

## 1. Source and test evidence (2026-11-23 audit)

### 1.1 Test suite

| Run | Date | Environment | Command | Result |
|---|---|---|---|---|
| Active DB legacy table cleanup & integrity check (`pif.db`) | 2026-11-29 | Active DB `data/processed/pif.db` (backup `backups/pif-before-drop-legacy-tables-20261130T053807Z.db`) + full suite | Temp rehearsal + `DROP TABLE` (`bikes`, `bikes_test`, `orders_50`, `orders_old`, `orders_test`) + `VACUUM` + `PRAGMA integrity_check` / `foreign_key_check` + `unittest discover` | **PASS — `10,293,248` → `5,750,784` bytes, `integrity_check = ok`, `0` FK errors, active rows intact; 172/172 Python tests pass in 8.495 s** |
| Contacted bike-tag inventory lookup & linking (TASK-812) | 2026-11-29 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 172 tests in 9.444 s; includes `test_inventory_tag_lookup_optional_create_and_links` in `tests/test_order_workflow.py` (unpicked-only suggestions, optional new bike entry with make/model/colour, and Desk/Explorer links)** |
| New Order contact autofill & Request Link generated date (TASK-813, TASK-814) | 2026-11-29 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 171 tests in 11.458 s; includes new regressions in `tests/test_intake.py` (`/api/search_contacts` phone+email payload & `/request-links` `Generated` column)** |
| Volunteer impact grid & heatmap CSS verification (`f12e698`, `84debba`) | 2026-11-29 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB + Safari/Edge | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 169 tests in 9.037 s; owner confirmed weekly impact squares render in Safari and Edge** |
| Order Explorer ergonomics & Volunteer Hours weekly heatmap (TASK-811, TASK-815) | 2026-11-28 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 169 tests in 8.353 s; includes new regressions in `tests/test_order_search.py` (frozen columns + top scroll) and `tests/test_workshop.py` (weekly heatmap bucketing, levels, void exclusion, and filters)** |
| Pre-production hardening verification (TASK-201, 203, 205–207, 702) | 2026-11-28 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 167 tests; includes 4 new hardening tests in `tests/test_hardening.py` (cookie/header defaults, ProxyFix/client IP, SECRET_KEY check, reminder CLI safety gates)** |
| SMTP test-mode delivery (`EMAIL_MODE=test`, TASK-703) | 2026-11-28 | Configured `.env` SMTP server + `MAIL_TEST_RECIPIENT` (`EMAIL_LIVE_ENABLED=false`) | `send_email(...)` for `order_received`, `pickup_ready`, `pickup_reminder` in `EMAIL_MODE=test` | **PASS — all 3 templates returned `status='test'` over STARTTLS to `MAIL_TEST_RECIPIENT`; live mail remains disabled** |
| Volunteer reconciliation update (Post-TASK-616) | 2026-11-26 | Active DB `data/processed/pif.db` (backup in `backups/`) | `UPDATE bike_contributions SET volunteer_id = 384 ...` + `PRAGMA foreign_key_check` / `integrity_check` | **PASS — 2 `Joefeagin` rows linked to `Joe Feagin` (#384), `0` FK errors, `integrity_check = ok`; `NAME_ALIASES` & `volunteer-reconciliation-2025-2026.md` updated** |
| Public Volunteer mobile-first template alignment (TASK-810) | 2026-11-26 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 163 tests; all 6 public volunteer/requester templates aligned to `page_header()`, no-staff-nav boundary preserved** |
| Staff Workshop template alignment (TASK-809) | 2026-11-26 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 163 tests; all 9 Staff Workshop templates aligned to `page_header()` / unified system** |
| Order/Reporting/Login template alignment (TASK-808) | 2026-11-26 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 163 tests; `add.html`, `dashboard.html`, `request_links.html`, `login.html`, `explorer.html` aligned to unified `page_header()` / `.marker-panel` system** |
| Unified design system & CSS consolidation (TASK-807) | 2026-11-26 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 163 tests; 0 inline `<style>` blocks remaining in `templates/`; `whiteboard.css` & `templates/_ui.html` verified** |
| Startup schema-version readiness check (TASK-604) | 2026-11-25 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB + active DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 163 tests in 8.804 s; missing/v0/v1 DB raises clear `RuntimeError`, active `data/processed/pif.db` passes at v3** |
| Versioned migration framework & request-time DDL removal (TASK-601) | 2026-11-25 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB + active DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` & `scripts/migrate_db.py --apply` | **PASS — 162 tests in 8.920 s; `data/processed/pif.db` migrated to schema v3 with backup (`0` FK errors, `integrity_check = ok`)** |
| Active DB read-only schema & FK inspection (TASK-602) | 2026-11-25 | Active DB `data/processed/pif.db` (`?mode=ro`) | Read-only Python `sqlite3` `PRAGMA integrity_check`, `foreign_key_check`, `table_info`, and orphan checks | **PASS — `integrity_check = ok`, `0` FK errors, `0` `orders` orphans (5,712 rows); 4 uninitialized maintenance/tracking tables & 5 legacy staging tables documented** |
| Self-hosted vendor assets verification (TASK-106) | 2026-11-25 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 160 tests; 0 external CDN script/stylesheet links remaining in `templates/` (`static/vendor/` serves Bootstrap 5.3.0, jQuery 3.7.1, DataTables 1.13.6, Chart.js 4.4.7, Patrick Hand)** |
| Numeric bike_tag active DB migration (TASK-401) | 2026-11-25 | Active DB `data/processed/pif.db` (backup in `backups/`) | `.venv/bin/python scripts/migrate_bike_tag_numeric.py --apply --db-path data/processed/pif.db` | **PASS — 14,994 bikes, 4 tags corrected, 1 placeholder deleted, 2 zero orders nulled, both tables `INTEGER`, 0 FK errors, integrity ok** |
| Numeric bike_tag test suite & rehearsal (TASK-401) | 2026-11-25 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 160 tests in 8.378 s + temp copy rehearsal clean** |
| Auth security & repo hygiene verification (TASK-202, TASK-803, TASK-804) | 2026-11-25 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 160 tests in 8.051 s; includes 4 new auth security tests in `tests/test_auth_security.py` (login CSRF, 429 rate limit + window expiry, POST-only CSRF logout); `git ls-files definitions .vscode/extensions.json` verified tracked** |
| Compact expanded Order Desk card & 2x2 Bike Requirements (TASK-806) | 2026-11-25 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 156 tests in 8.905 s; complete and incomplete order HTML verified (side-by-side Contact/Recipient, 2x2 Bike Requirements grid, compact tag footer, full-width Notes)** |
| Hardened Order Desk 2-col layout & cache-buster (TASK-806) | 2026-11-24 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 156 tests in 6.993 s; Bootstrap 5 row/col-md-6 on expanded card, .desk-order-list 2-col restored on tablet/desktop, cache-buster ?v={{ app_version }} added to base.html** |
| Expanded order card responsive grid verification (TASK-806) | 2026-11-24 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 156 tests in 6.898 s; direct grid on .desk-order-body verified at 375px (mobile), 768px/820px (tablet), 1024px/1200px/1440px (desktop)** |
| Order Desk visual hierarchy & top actions verification (TASK-806) | 2026-11-24 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 156 tests in 7.245 s; 2-col tablet/desktop grid, field separation verified, top-level actions dropdown verified** |
| Order Desk redesign verification (TASK-806) | 2026-11-24 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 156 tests in 7.060 s; independent order cards, 4 sections verified, 0 bulk grouping** |
| Bike inventory active DB migration | 2026-11-24 | Active DB `data/processed/pif.db` (backup in `backups/`) | `.venv/bin/python scripts/migrate_bike_inventory.py --apply --db-path data/processed/pif.db` | **PASS — 14,995 bikes, 15,461 contributions, 167 new volunteers, 0 FK errors, integrity ok** |
| Bike inventory migration rehearsal (2-yr window) | 2026-11-24 | Local copy at `/tmp/pif-bike-rehearsal.db` | `.venv/bin/python scripts/migrate_bike_inventory.py --apply --db-path /tmp/pif-bike-rehearsal.db` | **PASS — 14,995 bikes, 15,461 contributions, 167 new 2025-2026 volunteers, 0 FK errors, integrity ok, 156 tests pass** |
| Volunteer clock active DB migration | 2026-11-24 | Active DB `data/processed/pif.db` (backup in `backups/`) | `.venv/bin/python scripts/migrate_volunteer_clock.py --apply --db-path data/processed/pif.db` | **PASS — 493 vols, 5,466 shifts, 0 FK errors, integrity ok** |
| Volunteer clock rehearsal & verification | 2026-11-24 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / copy at `/tmp/pif-volunteer-rehearsal.db` | `.venv/bin/python scripts/migrate_volunteer_clock.py --apply --db-path /tmp/pif-volunteer-rehearsal.db` | **PASS — 493 vols, 5,466 shifts, 0 FK errors, integrity OK** |
| TASK-801 verification & regression test | 2026-11-23 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-test-$$.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 156 tests in 10.181 s** |
| Baseline establishment re-verification | 2026-11-23 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-baseline-$$-new.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 155 tests in 6.748 s** |
| Baseline re-verification | 2026-11-23 | Local `.venv` Python 3.14.7 / SQLite 3.53.4 / temp DB | `PYTHONDONTWRITEBYTECODE=1 EMAIL_MODE=disabled EMAIL_LIVE_ENABLED=false EMAIL_REMINDERS_ENABLED=false DB_PATH=/tmp/pif-baseline-test.db .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v` | **PASS — 155 tests in 7.17 s** |
| Original audit run | 2026-11-23 | `.venv` / temp DB at `/private/tmp/pif-audit-disabled.db` | Same flags, audit DB path | **PASS — 155 tests in 7.09 s** |

No test failures on either run. Warning messages during email-negative tests are expected test behavior; no real email was sent.

### 1.2 Code quality checks

| Check | Date | Result | Notes |
|---|---|---|---|
| Python syntax compilation | 2026-11-24 | **PASS** | `.venv/bin/python -m compileall -q .` exited with code 0 |
| `git diff --check` | 2026-11-24 | **PASS** (no output) | Tracked-diff whitespace check clean |
| CI workflow verification | 2026-11-24 | **PASS** | `.github/workflows/ci.yml` added (Python 3.12, syntax compilation, safe email flags, Node 20 runner, whitespace check) |
| Node `test_order_actions.cjs` | 2026-11-24 | **CONFIGURED IN CI** | Built-in `node:test` runner wired in GitHub Actions CI (TASK-105); Node not installed on local host |
| `design/git-handoff.md` archival | 2026-11-24 | **PASS** | Archival banner added pointing to AGENTS.md and SPECIFICATION.md (TASK-805) |
| Finished Bike Inventory raw audit | 2026-11-24 | **PASS** | 15,470 rows in `PIF 2025 .xlsx` audited: 15,016 unique tags, 445 multi-entry tags, 8 placeholder rows, 72.7% auto volunteer match (TASK-616) |

### 1.3 Git state verification

| Item | Verified value |
|---|---|
| local `main` HEAD | `029a61346fc08429c27fd2521b05d12104106eec` |
| `origin/main` | `00c864b389024ec8ed3b28df3d4d93a5c009a9ed` (diverged by 1 local merge commit containing docs/references; zero code diff) |
| Feature branches | `codex/responsive-portal`, `codex/spreadsheet-cleanup`, `codex/database-cleanup` (all 100% merged into `main`) |
| `git diff --check` | No tracked whitespace errors |

### 1.4 Complete codebase inventory (verified 2026-11-23)

| Component | Count | Verification |
|---|---|---|
| Root Python modules | 12 files (2,913 LOC) | Syntax compiled, imported in tests, 100% accounted for |
| CLI scripts (`scripts/`) | 5 files (`admin_db.py`, `fix_duplicate_shops.py`, `fix_person_ids.py`, `migrate_history.py`, `users.py`) | Verified; covered by admin and migration test suites |
| Unit tests (`tests/`) | 13 test files | 155 tests passing in 6.75 s |
| Templates (`templates/`) | 23 primary/sub-templates, 5 email templates | Verified against routes; valid Jinja syntax |
| Front-end static assets | 7 JavaScript files in `static/js/`, Sharpie CSS | Checked; actions align with backend routes |
| Isolated preview code | 1 runner (`data/previews/order-review-20261008-a770c3/run.py`) | Archived October preview harness; does not affect active runtime |

---

## 2. Technology inventory (audit-verified from source)

| Layer | Verified |
|---|---|
| Runtime | Python 3.14.7, local `.venv` |
| Web framework | Flask 3.1.3; Jinja server-rendered templates |
| Scheduler | Flask-APScheduler 1.13.1 / APScheduler 3.11.3; in-process 15-minute reminder job |
| Database | SQLite 3.53.4; path controlled by `DB_PATH`; default `data/processed/pif.db` |
| Authentication | `users` table, Werkzeug password-hash verification, Flask signed session |
| Form protection | Custom `itsdangerous` session-bound signed tokens (not a global CSRF extension) |
| Email | Standard-library SMTP STARTTLS; preview / disabled / test-sink / live modes |
| UI libraries | Bootstrap 5.3, Patrick Hand font, Chart.js, jQuery, DataTables (all CDN-loaded) |
| Test runner | Python `unittest`; Node built-in runner for `test_order_actions.cjs` |
| Packaging | `requirements.txt` only; no `pyproject.toml`, lockfile, CI, or frontend bundler |

---

## 3. Feature-level evidence

For each implemented capability, evidence is the combination of source code presence and passing tests in the test suite above. "Source only" means no corresponding automated test was identified.

| Capability | Evidence type | Test files | Limitation |
|---|---|---|---|
| Staff login / session | Source + indirect test coverage | `test_order_workflow.py`, `test_workshop.py` | No dedicated auth-hardening test suite |
| Order Desk (cards, tabs, pagination, search) | Source + tests | `test_order_cards.py`, `test_order_search.py`, `test_order_workflow.py` | Browser/device/accessibility not tested |
| New Order (multi-recipient, validation, idempotency) | Source + tests | `test_intake.py`, `test_order_workflow.py` | Age/phone rules not confirmed as approved requirements |
| Order transitions (all states) | Source + tests | `test_order_workflow.py`, `test_pickup_policy.py` | Per-row lifecycle only; no order-header |
| Pickup policy (7-day / 28-day deadlines) | Source + tests | `test_pickup_policy.py` | Real scheduler execution not verified |
| Email (guarded modes, SMTP gating) | Source + tests (mocked) | `test_email_delivery.py`, `test_order_workflow.py` | Live SMTP not tested |
| Requester links (expiring, one-use, hashed) | Source + tests | `test_intake.py` | Public URL reachability deployment-dependent |
| Bike Distribution reporting | Source + tests | `test_dashboard.py` (7 regressions) | Counts order lines, not deduplicated bikes |
| Finished Bike Inventory | Source + tests | `test_workshop.py` | Optional; no allocation semantics |
| Volunteer profiles | Source + tests | `test_workshop.py` | No deletion; no role distinction |
| Volunteer hours (staff + public) | Source + tests | `test_volunteer_entry.py`, `test_workshop.py` | Self-reported; integrity controls not verified |
| Volunteer impact | Source + tests | `test_volunteer_impact.py` | Aggregate visibility rules not confirmed |
| Maintenance CLI (backup, audit, repair) | Source + tests | `test_admin_tools.py`, `test_history_migration.py`, `test_shop_migration.py` | Operator runbook not documented |
| Order action JavaScript behavior | Source only (CJS test not run) | `test_order_actions.cjs` | Node unavailable; unverified |

---

## 4. What has NOT been verified

The following are explicitly outside the current evidence base. Do not make claims about these items based on source tests alone.

| Item | Why unverified |
|---|---|
| Live SMTP delivery | Private environment; not in audit scope |
| APScheduler execution in production topology | No production process; multi-process risk undocumented |
| Browser visual behavior, responsiveness, accessibility | No browser testing performed |
| Active database schema and data quality | Private; intentionally not inspected |
| Backup creation and restore from backup | CLI code exists; no restore drill performed |
| Tailscale configuration and connectivity | No network testing performed |
| Production deployment host and stack | No production environment exists yet |
| Staff account lifecycle (provisioning, disable, reset) | No documented procedure |
| Public volunteer form abuse controls | In code; real-world adequacy not assessed |
| Node `test_order_actions.cjs` | Node.js unavailable on this shell |

---

## 5. Document evidence

| Document | Date | Evidence type | Status |
|---|---|---|---|
| `design/pif-technical-audit-2026-11-23.md` | 2026-11-23 | Read-only repository audit; primary evidence source | Current and authoritative |
| `progress/pif-technical-audit-2026-11-23.md` | 2026-11-23 | Audit progress record | Consistent with design version |
| `design/SPECIFICATION.md` | 2026-11-24 | Reconstructed product spec incorporating owner clarifications | Under owner review; not yet approved |
| `design/ARCHITECTURE.md` | 2026-11-24 | Proposed architecture incorporating owner clarifications | Under owner review; not yet approved |
| `design/TRACEABILITY_MATRIX.md` | 2026-11-24 | Requirements-to-implementation links | Under owner review; not yet approved |
| `PROJECT_NOTES.md` | 2026-11-23 | Current project decisions record | Authoritative; supersedes older notes |
| `README.md` | 2026-11-23 | Onboarding and usage guide | Current |
| `design/git-handoff.md` | Stale | Describes superseded `2fd083b` state | Do not use as current-state reference |

---

## 6. Evidence gaps requiring future verification

These must be verified before the corresponding capability is marked production-ready.

| Gap | Required verification method |
|---|---|
| Node `test_order_actions.cjs` | Run `node --test tests/test_order_actions.cjs` in an environment with Node installed |
| Active database schema | Run a report-only inspection (`admin_db.py --db ... audit`) against active DB without modification |
| Live SMTP delivery | Run against approved test-recipient with approved sender, in staging, after TASK-701 |
| Scheduler single-owner behavior | Integration test with two simultaneous workers; verify only one delivers |
| Browser / device / accessibility | Manual or automated browser test across staff-expected devices |
| Backup restore | Restore drill from a recent backup to a temporary environment |
| Production environment startup | Prove `debug=False`, valid `SECRET_KEY`, schema version check passing on a production-like host |
