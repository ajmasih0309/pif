"""
Main Application Entry Point (app.py)
-------------------------------------
Handles route definitions and background scheduling. 
Database logic, utilities, and configurations are imported from external modules.
"""

import os
import secrets
from contextlib import closing
from datetime import datetime, timezone
from functools import wraps
import subprocess

from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash
from flask_apscheduler import APScheduler
from dotenv import load_dotenv

from utils import format_phone
from admin_tools import _audit, audit_activity

# for search api
from flask import jsonify

# Load environment variables
load_dotenv()

# --- Local Module Imports ---
from config import Config
from database import get_db_connection
from order_search import search_orders
from order_intake import (form_token, check_token, form_values, validate,
                          save_order, existing_submission, shops, HEIGHTS, TYPES)
from utils import send_email, email_feedback, fetch_all_orders, LoginRateLimiter
from pickup_policy import now_utc, record_contact, pickup_window, send_due_reminders
from migrations import verify_schema_ready


# =============================================================================
# APP CONFIGURATION & SCHEDULER
# =============================================================================
app = Flask(__name__)
_DEV_FALLBACK_SECRET = 'loremipsum'
app.secret_key = os.getenv('SECRET_KEY') or _DEV_FALLBACK_SECRET
app.config['DB_PATH'] = os.getenv('DB_PATH', 'data/processed/pif.db')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.getenv('SESSION_COOKIE_SECURE', '').strip().lower() == 'true'
app.config['TRUSTED_PROXY_HOPS'] = max(0, int(os.getenv('TRUSTED_PROXY_HOPS', '0') or '0'))
if app.config['TRUSTED_PROXY_HOPS'] > 0:
    hops = app.config['TRUSTED_PROXY_HOPS']
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops, x_host=hops, x_prefix=hops)

for setting in ('MAIL_USERNAME', 'MAIL_PASSWORD', 'MAIL_SERVER', 'MAIL_PORT',
                'MAIL_DEFAULT_SENDER', 'MAIL_TEST_RECIPIENT', 'EMAIL_MODE',
                'EMAIL_PREVIEW_DIR', 'EMAIL_LIVE_ENABLED', 'EMAIL_REMINDERS_ENABLED'):
    app.config[setting] = getattr(Config, setting)

from requester_links import requester_links
app.register_blueprint(requester_links)
from workshop import workshop
app.register_blueprint(workshop)
from volunteer_entry import volunteer_entry
app.register_blueprint(volunteer_entry)

scheduler = APScheduler()
scheduler.init_app(app)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
    response.headers.setdefault('Referrer-Policy', 'same-origin')
    response.headers.setdefault('Permissions-Policy', 'geolocation=(), microphone=(), camera=()')
    return response

# =============================================================================
# AUTHENTICATION
# =============================================================================
def login_required(f):
    """Decorator to protect routes requiring authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# =============================================================================
# APP ROUTES
# =============================================================================
login_limiter = LoginRateLimiter()


def _client_ip():
    return request.remote_addr or 'unknown'


def _log_auth_event(username, event_type, session_log_id):
    log_conn = None
    try:
        ip_address = _client_ip()
        log_conn = get_db_connection()
        cols = {r[1] for r in log_conn.execute('PRAGMA table_info(login_logs)')}
        if 'event_type' in cols and 'session_log_id' in cols:
            log_conn.execute(
                "INSERT INTO login_logs (username, ip_address, device_info, event_type, session_log_id) VALUES (?, ?, ?, ?, ?)",
                (username, ip_address if ip_address != 'unknown' else None, request.user_agent.string, event_type, session_log_id),
            )
        elif event_type == 'login':
            log_conn.execute(
                "INSERT INTO login_logs (username, ip_address, device_info) VALUES (?, ?, ?)",
                (username, ip_address if ip_address != 'unknown' else None, request.user_agent.string),
            )
        log_conn.commit()
    except Exception as e:
        print(f"Failed to log {event_type}: {e}")
    finally:
        if log_conn:
            log_conn.close()


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        check_token(request.form.get('csrf_token', ''), 'login')
        ip_address = _client_ip()
        limited, retry_after = login_limiter.is_limited(ip_address)
        if limited:
            flash(f"Too many failed login attempts. Please try again in {retry_after} seconds.", "danger")
            return render_template('login.html'), 429

        username = request.form.get('username')
        password = request.form.get('password')
        
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()

        if user and check_password_hash(user['password_hash'], password):
            login_limiter.reset(ip_address)
            session['username'] = user['username']
            session['session_log_id'] = secrets.token_hex(12)
            _log_auth_event(user['username'], 'login', session['session_log_id'])

            return redirect(url_for('index'))
        else:
            login_limiter.record_failure(ip_address)
            flash("Invalid credentials. Please try again.")
            
    return render_template('login.html')


@app.route('/')
@login_required
def index():
    # 1. Fetch pre-cleaned data
    items = fetch_all_orders()
    items, filters = search_orders(items, request.args.get('q', ''), request.args.get('order_type', 'all'))
    active_tab = request.args.get('status', 'all' if filters['filters_active'] else 'open')
    if active_tab not in {'open', 'contacted', 'completed', 'cancelled', 'all'}:
        active_tab = 'all' if filters['filters_active'] else 'open'

    open_items = [i for i in items if i['order_status'] == 'Open']
    contacted_items = [i for i in items if i['order_status'] == 'Contacted']
    completed_items = [i for i in items if i['order_status'] == 'Completed']
    cancelled_items = [i for i in items if i['order_status'] == 'Cancelled']

    # Open and Contacted orders oldest first with deterministic secondary ordering by order_id
    open_orders = sorted(open_items, key=lambda x: (x.get('order_date_iso') or '', x.get('order_id') or 0))
    contacted_orders = sorted(contacted_items, key=lambda x: (x.get('order_date_iso') or '', x.get('order_id') or 0))
    # Completed orders newest pickup first, deterministic secondary ordering
    completed_orders = sorted(completed_items, key=lambda x: (x.get('pickup_date_iso') or '', x.get('order_id') or 0), reverse=True)
    # Cancelled and All orders newest first, deterministic secondary ordering
    cancelled_orders = sorted(cancelled_items, key=lambda x: (x.get('order_date_iso') or '', x.get('order_id') or 0), reverse=True)
    all_orders = sorted(items, key=lambda x: (x.get('order_date_iso') or '', x.get('order_id') or 0), reverse=True)

    status_groups = {
        'open': open_orders, 'contacted': contacted_orders, 'completed': completed_orders,
        'cancelled': cancelled_orders, 'all': all_orders,
    }
    status_counts = {status: len(orders) for status, orders in status_groups.items()}
    active_orders = status_groups[active_tab]
    page_size = 25
    page_count = max(1, (len(active_orders) + page_size - 1) // page_size)
    page = min(max(1, request.args.get('page', 1, type=int)), page_count)
    start = (page - 1) * page_size
    pagination = {'page': page, 'pages': page_count, 'total': len(active_orders),
                  'first': start + 1 if active_orders else 0, 'last': min(start + page_size, len(active_orders))}
    # Send only the current page of the selected tab.
    visible_groups = {status + '_orders': (active_orders[start:start + page_size] if status == active_tab else [])
                      for status in status_groups}

    return render_template(
        'index.html', 
        **visible_groups,
        status_counts=status_counts,
        pagination=pagination,
        today=datetime.now().strftime('%Y-%m-%d'),
        active_tab=active_tab,
        **filters,
    )

@app.route('/add', methods=('GET', 'POST'))
@login_required
def add():
    token = request.form.get('form_token', '') if request.method == 'POST' else form_token('staff-order')
    values, recipients = form_values(request.form if request.method == 'POST' else None)
    errors = {}
    with closing(get_db_connection()) as conn, conn:
        available_shops = shops(conn)
        if request.method == 'POST':
            key = check_token(token, 'staff-order')
            conn.execute('BEGIN IMMEDIATE')
            if existing_submission(conn, key):
                flash('This order was already saved. No duplicate was created.', 'info')
                return redirect(url_for('index'))
            values, recipients, phone, errors = validate(request.form, {s['shop_name'] for s in available_shops})
            if not errors:
                ids, _ = save_order(conn, values, recipients, phone, session['username'], key)
    if request.method == 'POST' and not errors:
        # Confirmation email is sent only after the entire submission commits.
        notifications = []
        for recipient in (recipients if values['contact_email'] else []):
            sent = send_email(to_email=values['contact_email'], subject="We received your bike request!",
                              template_name='order_received', recipient_name=recipient['recipient_name'],
                              shop_name=values['shop_name'])
            notifications.append(sent)
        flash(f'Order saved for {len(ids)} recipient(s).', 'success')
        email_feedback(notifications, 'Order saved. Confirmation email could not be sent.')
        return redirect(url_for('index'))
    return render_template('add.html', values=values, recipients=recipients, errors=errors,
                           form_token=token, shops=available_shops, heights=HEIGHTS,
                           order_types=TYPES, requester_mode=False), (400 if errors else 200)

def redirect_to_desk():
    """Keep the user's search and tab after an order action, using local URLs only."""
    params = {key: request.form['return_' + key] for key in ('q', 'order_type', 'status', 'page')
              if request.form.get('return_' + key)}
    return redirect(url_for('index', **params))


@app.route('/update_status/<int:order_id>', methods=['POST'])
@login_required
def update_status(order_id):
    new_status = request.form.get('new_status')
    if new_status not in {'Open', 'Contacted', 'Cancelled'}:
        abort(400, 'Invalid status. Use the pickup form to complete an order.')
    current_user = session.get('username', 'Unknown')
    contact_time = now_utc()
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    with closing(get_db_connection()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        order = conn.execute('''
        SELECT o.order_status, o.order_type, c.contact_email, r.recipient_name
        FROM orders o
        LEFT JOIN contacts c ON o.contact_id = c.contact_id
        LEFT JOIN recipients r ON o.recipient_id = r.recipient_id
        WHERE o.order_id = ?
        ''', (order_id,)).fetchone()
        if order is None:
            abort(404)
        if order['order_status'] == new_status:
            return redirect_to_desk()
        allowed_transitions = {
            'Open': {'Contacted', 'Cancelled'},
            'Contacted': {'Cancelled'},
            'Cancelled': {'Open'},
        }
        if new_status not in allowed_transitions.get(order['order_status'], set()):
            abort(409, 'This order has changed. Reload Order Desk before taking another action.')
        conn.execute('''
        UPDATE orders 
        SET order_status = ?, last_status = order_status, last_updated_by = ?, last_updated_date = ?
        WHERE order_id = ?
        ''', (new_status, current_user, current_time, order_id))
        if new_status == 'Contacted':
            record_contact(conn, order_id, contact_time.isoformat())
        audit_activity(
            conn,
            current_user,
            f"Order status changed ({order['order_status']} -> {new_status})",
            'orders',
            order_id,
            {'order_status': order['order_status']},
            {'order_status': new_status, 'last_updated_date': current_time},
        )

    if new_status == 'Contacted' and order['order_status'] != 'Contacted':
        pickup_deadline = pickup_window(order['order_type'], contact_time.isoformat(), contact_time)['deadline']
        sent = send_email(
            to_email=order['contact_email'],
            subject="Your bike is ready for pickup!",
            template_name="pickup_ready",
            recipient_name=order['recipient_name'],
            deadline=pickup_deadline.strftime('%m/%d/%Y at %I:%M %p %Z') if pickup_deadline else None
        )
        email_feedback([sent], 'Status saved. Pickup email could not be sent.')

    flash(f'Order #{order_id} moved to {new_status}.', 'success')
    return redirect_to_desk()

@app.route('/fulfill/<int:order_id>', methods=['POST'])
@login_required
def fulfill(order_id):
    date_picked_up = request.form.get('date_picked_up')
    bike_tag = request.form.get('bike_tag')
    create_inventory = request.form.get('create_inventory') == '1'
    current_user = session.get('username', 'Unknown') 
    try:
        datetime.strptime(date_picked_up or '', '%Y-%m-%d')
        bike_tag = int(bike_tag)
        if bike_tag <= 0:
            raise ValueError
    except (TypeError, ValueError):
        abort(400, 'A pickup date and positive whole-number bike tag are required.')
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    created_inv = False

    # Note: Using pickup_date to align with index SQL schema
    with closing(get_db_connection()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        order = conn.execute('''SELECT order_status, pickup_date, bike_tag, shop_name, bike_type_first_choice
            FROM orders WHERE order_id = ?''', (order_id,)).fetchone()
        if order is None:
            abort(404)
        if order['order_status'] == 'Completed' and order['pickup_date'] == date_picked_up and order['bike_tag'] == bike_tag:
            # A double click or retry must not overwrite the original audit trail.
            return redirect_to_desk()
        if order['order_status'] != 'Contacted':
            abort(409, 'Only Contacted orders can be picked up. Reload Order Desk to see this order’s current status.')
        conn.execute('''
        UPDATE orders 
        SET pickup_date = ?, bike_tag = ?, last_status = order_status,
            order_status = 'Completed', last_updated_by = ?, last_updated_date = ?
        WHERE order_id = ?
        ''', (date_picked_up, bike_tag, current_user, current_time, order_id))
        audit_activity(
            conn,
            current_user,
            'Order pickup completed',
            'orders',
            order_id,
            {'order_status': 'Contacted', 'pickup_date': order['pickup_date'], 'bike_tag': order['bike_tag']},
            {'order_status': 'Completed', 'pickup_date': date_picked_up, 'bike_tag': bike_tag},
        )
        if create_inventory and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bike_inventory'").fetchone():
            existing = conn.execute('SELECT inventory_id FROM bike_inventory WHERE bike_tag = ?', (bike_tag,)).fetchone()
            if existing is None:
                shop_name = order['shop_name'] or ''
                recorded_at = f"{date_picked_up}T12:00"
                created_at = datetime.now(timezone.utc).isoformat()
                make = (request.form.get('inv_make') or '').strip()[:80]
                model = (request.form.get('inv_model') or '').strip()[:80]
                colour = (request.form.get('inv_colour') or '').strip()[:60]
                bike_type = (order['bike_type_first_choice'] or '').strip()
                cursor = conn.execute(
                    '''INSERT INTO bike_inventory
                       (bike_tag, shop_name, recorded_at, make, model, colour, wheel_size, bike_type, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, '', ?, ?)''',
                    (bike_tag, shop_name, recorded_at, make, model, colour, bike_type, created_at),
                )
                _audit(
                    conn,
                    current_user,
                    'Finished bike created from order pickup',
                    'bike_inventory',
                    cursor.lastrowid,
                    {},
                    {
                        'bike_tag': str(bike_tag),
                        'shop_name': shop_name,
                        'recorded_at': recorded_at,
                        'make': make,
                        'model': model,
                        'colour': colour,
                        'bike_type': bike_type,
                        'order_id': order_id,
                    },
                )
                created_inv = True
    
    if created_inv:
        flash(f'Order #{order_id} completed and bike #{bike_tag} added to Finished Bike Inventory.', 'success')
    else:
        flash(f'Order #{order_id} completed. Pickup date and bike tag saved.', 'success')
    return redirect_to_desk()

@app.route('/logout', methods=['POST'])
def logout():
    check_token(request.form.get('csrf_token', ''), 'logout')
    username = session.pop('username', None)
    sid = session.pop('session_log_id', None)
    if username:
        _log_auth_event(username, 'logout', sid)
    return redirect(url_for('login'))

@app.route('/api/search_contacts')
@login_required
def search_contacts():
    query = request.args.get('q', '').strip()
    if len(query) < 2:
        return jsonify([]) # Don't search until at least 2 characters are typed
    
    conn = get_db_connection()
    # Using LIKE with a wildcard at the end to match prefixes
    results = conn.execute(
        """
        SELECT contact_name,
               COALESCE(contact_email, '') AS contact_email,
               COALESCE(contact_phone_number, '') AS contact_phone_number
        FROM contacts
        WHERE contact_name LIKE ?
        GROUP BY contact_name, COALESCE(contact_email, ''), COALESCE(contact_phone_number, '')
        ORDER BY contact_name, MAX(contact_id) DESC
        LIMIT 10
        """,
        (f"{query}%",),
    ).fetchall()
    conn.close()
    
    return jsonify([
        {
            'contact_name': row['contact_name'],
            'contact_email': row['contact_email'],
            'contact_phone_number': format_phone(row['contact_phone_number']),
        }
        for row in results
    ])

@app.route('/api/search_partners')
@login_required
def search_partners():
    query = request.args.get('q', '').strip()
    if len(query) < 2:
        return jsonify([])
    
    conn = get_db_connection()
    results = conn.execute(
        "SELECT DISTINCT pedal_partner_name FROM pedal_partners WHERE pedal_partner_name LIKE ? ORDER BY pedal_partner_name LIMIT 10", 
        (f"{query}%",)
    ).fetchall()
    conn.close()
    
    return jsonify([row['pedal_partner_name'] for row in results])


@app.route('/api/search_inventory_tags')
@login_required
def search_inventory_tags():
    query = request.args.get('q', '').strip()
    digits = ''.join(ch for ch in query if ch.isdigit()).lstrip('0')
    if not digits:
        return jsonify({'results': [], 'exact_picked_up': False})
    with closing(get_db_connection()) as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bike_inventory'").fetchone():
            return jsonify({'results': [], 'exact_picked_up': False})
        rows = conn.execute(
            '''SELECT b.inventory_id, b.bike_tag, b.shop_name, COALESCE(s.shop_location, b.shop_name) AS shop_location,
                      COALESCE(b.make, '') AS make, COALESCE(b.model, '') AS model,
                      COALESCE(b.colour, '') AS colour, COALESCE(b.wheel_size, '') AS wheel_size,
                      COALESCE(b.bike_type, '') AS bike_type
               FROM bike_inventory b
               LEFT JOIN shops s ON s.shop_name = b.shop_name
               WHERE CAST(b.bike_tag AS TEXT) LIKE ?
                 AND NOT EXISTS (
                     SELECT 1 FROM orders o
                     WHERE o.order_status = 'Completed'
                       AND o.bike_tag = b.bike_tag
                 )
               ORDER BY CASE WHEN CAST(b.bike_tag AS TEXT) = ? THEN 0 ELSE 1 END,
                        b.recorded_at DESC, b.inventory_id DESC
               LIMIT 8''',
            (f'{digits}%', digits),
        ).fetchall()
        exact_picked_up = bool(conn.execute(
            '''SELECT 1 FROM bike_inventory b
               JOIN orders o ON o.bike_tag = b.bike_tag AND o.order_status = 'Completed'
               WHERE b.bike_tag = ? LIMIT 1''',
            (int(digits),),
        ).fetchone())
    return jsonify({'results': [dict(r) for r in rows], 'exact_picked_up': exact_picked_up})


@app.route('/dashboard')
@login_required
def dashboard():
    current_year = datetime.now().year
    selected_year = request.args.get('year', str(current_year))
    if (len(selected_year) != 4 or not selected_year.isascii()
            or not selected_year.isdigit() or int(selected_year) < 1):
        selected_year = str(current_year)
        flash('Invalid year. Showing the current year instead.', 'warning')

    if not request.args:
        selected_shops = ['B', 'R', 'S']
        selected_months = list(range(1, 13))
    else:
        selected_shops = sorted(set(request.args.getlist('shop')) & {'B', 'R', 'S'})
        month_values = request.args.getlist('month')
        valid_months = {str(m): m for m in range(1, 13)}
        valid_months.update({f'{m:02d}': m for m in range(1, 13)})
        selected_months = sorted({valid_months[m] for m in month_values if m in valid_months})
        if any(m not in valid_months for m in month_values):
            flash('Invalid month filters were ignored.', 'warning')

    monthly_counts = [0] * 12
    last_year_total = 0
    last_year = f'{int(selected_year) - 1:04d}'
    with closing(get_db_connection()) as conn:
        year_rows = conn.execute('''
            SELECT DISTINCT strftime('%Y', pickup_date) AS year
            FROM orders WHERE order_status = 'Completed'
        ''').fetchall()
        available_years = sorted(
            {str(current_year - offset) for offset in range(3)} | {selected_year}
            | {row['year'] for row in year_rows if row['year'] and row['year'] != '0000'},
            reverse=True,
        )
        if selected_shops and selected_months:
            shop_placeholders = ','.join('?' for _ in selected_shops)
            month_placeholders = ','.join('?' for _ in selected_months)
            # One order line represents one bike. Joining recipients can multiply
            # legacy rows or hide completed orders whose recipient link is missing.
            rows = conn.execute(f'''
                SELECT strftime('%Y', pickup_date) AS year,
                       strftime('%m', pickup_date) AS month, COUNT(*) AS total
                FROM orders
                WHERE order_status = 'Completed'
                  AND strftime('%Y', pickup_date) IN (?, ?)
                  AND shop_name IN ({shop_placeholders})
                  AND strftime('%m', pickup_date) IN ({month_placeholders})
                GROUP BY year, month
            ''', [selected_year, last_year] + selected_shops
                + [f'{m:02d}' for m in selected_months]).fetchall()
            for row in rows:
                if row['year'] == selected_year:
                    monthly_counts[int(row['month']) - 1] = row['total']
                else:
                    last_year_total += row['total']

    return render_template(
        'dashboard.html',
        monthly_counts=monthly_counts,
        this_year_total=sum(monthly_counts),
        last_year_total=last_year_total,
        selected_year=selected_year,
        selected_shops=selected_shops,
        selected_months=selected_months,
        available_years=available_years,
    )

@app.route('/explorer')
@login_required
def explorer():
    items = fetch_all_orders()
    items, filters = search_orders(items, request.args.get('q', ''), request.args.get('order_type', 'all'))
    return render_template('explorer.html', items=items, **filters)

# =============================================================================
# BACKGROUND TASKS
# =============================================================================
@scheduler.task('interval', id='pickup_reminder', minutes=15, max_instances=1, coalesce=True)
def check_pickup_deadlines():
    with app.app_context():
        mode = app.config.get('EMAIL_MODE', 'preview')
        if (not app.config.get('EMAIL_REMINDERS_ENABLED', False)
                or mode not in {'live', 'test'}
                or (mode == 'live' and app.config.get('EMAIL_LIVE_ENABLED') is not True)):
            return
        try:
            with closing(get_db_connection()) as conn:
                send_due_reminders(conn, send_email, mode)
        except Exception:
            app.logger.exception('Pickup reminder check failed; order processing is unaffected.')

# =============================================================================
# VERSION DETAILS
# =============================================================================

def get_git_revision_short_hash():
    try:
        return subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD']).decode('ascii').strip()
    except Exception:
        return "dev"

@app.context_processor
def inject_global_vars():
    return dict(
        app_version=f"v1.0.1 ({get_git_revision_short_hash()})",
        csrf_token=form_token,
    )


def check_startup_readiness(require_secret=None):
    """Verify SECRET_KEY (in production) and database schema version before serving traffic."""
    if require_secret is None:
        require_secret = os.getenv('PIF_ENV', '').strip().lower() == 'production'
    if require_secret:
        key = app.secret_key
        if not key or key == _DEV_FALLBACK_SECRET or len(str(key)) < 16:
            raise RuntimeError(
                'Production startup blocked: set a strong SECRET_KEY (>= 16 chars) in environment/.env.'
            )
    return verify_schema_ready(app.config['DB_PATH'])


# =============================================================================
# EXECUTION (development server only; production uses wsgi.py)
# =============================================================================
if __name__ == '__main__':
    check_startup_readiness()
    scheduler.start()
    app.run(debug=True, port=5001)
