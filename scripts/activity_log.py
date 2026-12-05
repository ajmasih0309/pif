"""CLI-only viewer for user login/logout sessions and database-write activity logs (TASK-818).

Usage examples:
    .venv/bin/python scripts/activity_log.py --limit 30
    .venv/bin/python scripts/activity_log.py --user admin --since 2026-12-01
    .venv/bin/python scripts/activity_log.py --entity orders --limit 25
"""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import Config  # noqa: E402


def fetch_activity(db_path, user=None, entity=None, session_id=None, since=None, limit=50):
    """Return chronological auth events and DB-write audit rows from db_path (read-only)."""
    uri = f'file:{Path(db_path).resolve()}?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        events = []

        if not entity and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='login_logs'").fetchone():
            cols = {r[1] for r in conn.execute('PRAGMA table_info(login_logs)')}
            event_col = 'event_type' if 'event_type' in cols else "'login' AS event_type"
            sid_col = 'session_log_id' if 'session_log_id' in cols else 'NULL AS session_log_id'
            sql = f"SELECT login_time AS ts, username AS actor, {event_col}, {sid_col}, ip_address, device_info FROM login_logs WHERE 1=1"
            params = []
            if user:
                sql += ' AND username = ?'
                params.append(user)
            if session_id and 'session_log_id' in cols:
                sql += ' AND session_log_id = ?'
                params.append(session_id)
            if since:
                sql += ' AND login_time >= ?'
                params.append(since)
            for row in conn.execute(sql, params).fetchall():
                events.append({
                    'ts': row['ts'] or '',
                    'kind': row['event_type'] or 'login',
                    'actor': row['actor'],
                    'session_log_id': row['session_log_id'] or '',
                    'entity': 'auth',
                    'entity_id': row['ip_address'] or '',
                    'reason': row['device_info'] or '',
                    'before_json': '',
                    'after_json': '',
                })

        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='admin_changes'").fetchone():
            cols = {r[1] for r in conn.execute('PRAGMA table_info(admin_changes)')}
            sid_col = 'session_log_id' if 'session_log_id' in cols else 'NULL AS session_log_id'
            sql = f"SELECT changed_at AS ts, actor, reason, entity, entity_id, before_json, after_json, {sid_col} FROM admin_changes WHERE 1=1"
            params = []
            if user:
                sql += ' AND actor = ?'
                params.append(user)
            if entity:
                sql += ' AND entity = ?'
                params.append(entity)
            if session_id and 'session_log_id' in cols:
                sql += ' AND session_log_id = ?'
                params.append(session_id)
            if since:
                sql += ' AND changed_at >= ?'
                params.append(since)
            for row in conn.execute(sql, params).fetchall():
                events.append({
                    'ts': row['ts'] or '',
                    'kind': 'db_write',
                    'actor': row['actor'],
                    'session_log_id': row['session_log_id'] or '',
                    'entity': row['entity'],
                    'entity_id': row['entity_id'],
                    'reason': row['reason'],
                    'before_json': row['before_json'],
                    'after_json': row['after_json'],
                })

    events.sort(key=lambda item: item['ts'], reverse=True)
    return events[:limit]


def main(argv=None):
    parser = argparse.ArgumentParser(description='Inspect user login/logout and DB-write activity logs.')
    parser.add_argument('--db-path', default=Config.DB_PATH, help='SQLite database path (default: Config.DB_PATH)')
    parser.add_argument('--user', help='Filter by username / actor')
    parser.add_argument('--entity', help='Filter by entity (e.g. orders, request_invites, bike_inventory, volunteer_hours)')
    parser.add_argument('--session', help='Filter by session_log_id')
    parser.add_argument('--since', help='Filter events >= ISO date/timestamp (e.g. 2026-12-01)')
    parser.add_argument('--limit', type=int, default=50, help='Maximum rows to display (default: 50)')
    args = parser.parse_args(argv)

    rows = fetch_activity(args.db_path, user=args.user, entity=args.entity,
                          session_id=args.session, since=args.since, limit=args.limit)
    if not rows:
        print('No matching activity records found.')
        return 0
    for r in rows:
        sid = f" [session={r['session_log_id']}]" if r['session_log_id'] else ''
        print(f"{r['ts']} | {r['kind']} | {r['actor']}{sid} | {r['entity']}#{r['entity_id']} | {r['reason']}")
        if r['kind'] == 'db_write':
            print(f"    before: {r['before_json']}")
            print(f"    after:  {r['after_json']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
