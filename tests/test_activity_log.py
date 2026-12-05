"""Tests for user login/logout and DB-write activity audit logging (TASK-818)."""
import json
import os
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

from unittest.mock import patch
from werkzeug.security import generate_password_hash

import app as portal_app
from migrations import migrate_database
from scripts.activity_log import fetch_activity
from test_order_workflow import DatabaseTestCase


class ActivityLogTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.db_path = self.path
        self.conn.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                userid INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                password_hash TEXT
            );
            CREATE TABLE IF NOT EXISTS login_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                ip_address TEXT,
                device_info TEXT,
                login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        self.conn.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)',
                          ('staff1', generate_password_hash('SecretPass!123')))
        self.conn.commit()
        migrate_database(self.db_path, backup=False, dry_run=False)
        portal_app.login_limiter.clear()
        cfg = patch.dict(portal_app.app.config, TESTING=True, SECRET_KEY='activity-log-test', DB_PATH=str(self.path))
        cfg.start()
        self.addCleanup(cfg.stop)
        self.addCleanup(portal_app.login_limiter.clear)
        self.client = portal_app.app.test_client()

    def _token(self, html_bytes, name='form_token', form_action=None):
        text = html_bytes.decode('utf-8')
        if form_action:
            m = re.search(rf'action="{re.escape(form_action)}".*?name="{name}" value="([^"]+)"', text, re.S)
            return m.group(1)
        m = re.search(rf'name="{name}" value="([^"]+)"', text)
        return m.group(1)

    def test_login_db_writes_logout_and_cli_viewer(self):
        # 1. Login creates a login_logs row with session_log_id.
        login_page = self.client.get('/login')
        csrf = self._token(login_page.data, name='csrf_token')
        resp = self.client.post('/login', data={'csrf_token': csrf, 'username': 'staff1', 'password': 'SecretPass!123'})
        self.assertEqual(resp.status_code, 302)

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        login_rows = conn.execute("SELECT * FROM login_logs WHERE username='staff1'").fetchall()
        self.assertEqual(len(login_rows), 1)
        self.assertEqual(login_rows[0]['event_type'], 'login')
        sid = login_rows[0]['session_log_id']
        self.assertTrue(sid)

        # 2. Read-only GET requests do not write admin_changes.
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get('/explorer').status_code, 200)
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM admin_changes').fetchone()[0], 0)

        # 3. Order creation, status change, and pickup completion record admin_changes linked to sid.
        add_token = self._token(self.client.get('/add').data, name='form_token')
        self.assertEqual(
            self.client.post('/add', data={
                'form_token': add_token,
                'shop_name': 'B',
                'order_type': 'Public',
                'order_date': '2026-12-01',
                'contact_name': 'Jane Doe',
                'contact_phone_number': '4795550199',
                'contact_email': 'jane@example.invalid',
                'recipient_name[]': ['Kid One'],
                'age[]': ['8'],
                'height[]': ["4'0\""],
                'bike_style_preference[]': ['No Preference'],
                'bike_type_first_choice[]': ['B'],
                'bike_type_second_choice[]': ['C'],
                'notes[]': [''],
            }).status_code,
            302,
        )
        oid = conn.execute('SELECT order_id FROM orders ORDER BY order_id DESC LIMIT 1').fetchone()[0]
        self.assertEqual(self.client.post(f'/update_status/{oid}', data={'new_status': 'Contacted'}).status_code, 302)
        self.assertEqual(self.client.post(f'/fulfill/{oid}', data={'date_picked_up': '2026-12-05', 'bike_tag': '7788'}).status_code, 302)

        # 4. Requester link creation and revocation also record admin_changes.
        links_html = self.client.get('/request-links').data
        link_token = self._token(links_html, name='form_token')
        created_html = self.client.post('/request-links', data={
            'form_token': link_token,
            'label': 'Audit Test',
            'shop_name': 'B',
            'order_type': 'Public',
            'pedal_partner_name': '',
            'days': '7',
        }).data
        invite_id = conn.execute('SELECT invite_id FROM request_invites ORDER BY invite_id DESC LIMIT 1').fetchone()[0]
        revoke_token = self._token(created_html, name='form_token', form_action=f'/request-links/{invite_id}/revoke')
        self.assertEqual(self.client.post(f'/request-links/{invite_id}/revoke', data={'form_token': revoke_token}).status_code, 302)

        # 5. Logout records logout event with the same session_log_id.
        desk_html = self.client.get('/').data
        logout_token = self._token(desk_html, name='csrf_token', form_action='/logout')
        self.assertEqual(self.client.post('/logout', data={'csrf_token': logout_token}).status_code, 302)

        auth_events = conn.execute("SELECT event_type, session_log_id FROM login_logs WHERE username='staff1' ORDER BY id").fetchall()
        self.assertEqual([(r[0], r[1]) for r in auth_events], [('login', sid), ('logout', sid)])

        changes = conn.execute("SELECT entity, reason, session_log_id, before_json, after_json FROM admin_changes WHERE actor='staff1' ORDER BY change_id").fetchall()
        self.assertEqual(len(changes), 5)
        self.assertTrue(all(c['session_log_id'] == sid for c in changes))
        self.assertEqual([c['entity'] for c in changes], ['orders', 'orders', 'orders', 'request_invites', 'request_invites'])
        self.assertEqual(json.loads(changes[1]['before_json'])['order_status'], 'Open')
        self.assertEqual(json.loads(changes[1]['after_json'])['order_status'], 'Contacted')
        self.assertEqual(json.loads(changes[2]['after_json'])['bike_tag'], 7788)

        # 6. CLI viewer returns both auth and db_write events filtered by session/user/entity.
        session_events = fetch_activity(self.db_path, session_id=sid, limit=20)
        self.assertEqual(len(session_events), 7)
        order_events = fetch_activity(self.db_path, user='staff1', entity='orders', limit=20)
        self.assertEqual(len(order_events), 3)
        conn.close()


if __name__ == '__main__':
    unittest.main()
