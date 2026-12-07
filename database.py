"""
Database Connection Functionality (database.py)
-------------------------------------
Handles Database connection when app routes database related operations. 
"""

import sqlite3
from flask import current_app

def get_db_connection():
    """
    Creates a fresh database connection for a request.
    We use a Row factory so we can access columns by their name (e.g., row['status']) 
    instead of their numerical index.
    """
    conn = sqlite3.connect(current_app.config['DB_PATH'], timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA busy_timeout = 15000')
    try:
        conn.execute('PRAGMA journal_mode = WAL')
        conn.execute('PRAGMA synchronous = NORMAL')
    except sqlite3.OperationalError:
        pass
    return conn
