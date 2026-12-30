"""Maintenance lifecycle stored atomically in the existing platform_policy row."""
import hashlib
import json
import time

DEFAULT_MESSAGE = "We're brewing a better Chaiwala experience. We'll be back shortly."
REASONS = ('System Upgrade', 'Bug Fixes', 'Security Update', 'Database Maintenance', 'Emergency Maintenance', 'Other')
SCOPES = ('all', 'Public', 'Chaiwala')
ACTIONS = ('start', 'schedule', 'update', 'extend', 'end', 'cancel')


class MaintenanceError(ValueError):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code


def raw_policy(db, lock=False):
    row = db().execute('SELECT payload FROM platform_policy WHERE id=1' + (' FOR UPDATE' if lock else '')).fetchone()
    if not row:
        raise RuntimeError('Platform policy not initialized; run batch07-migrate')
    return json.loads(row['payload']) if isinstance(row['payload'], str) else dict(row['payload'])


def config(p):
    # Old Batch07.7 schedules retain their original automatic-expiry behaviour.
    c = {'enabled': bool(p.get('maintenance')), 'scope': 'all', 'reason': REASONS[0],
         'message': DEFAULT_MESSAGE, 'start': 0, 'end': None, 'auto_end': True,
         'revision': 0, 'ended_at': None}
    c.update(p.get('maintenance_config') or {})
    return c


def status(p, role, now=None):
    now = int(time.time()) if now is None else now
    c = config(p)
    applies = role is None or c['scope'] == 'all' or c['scope'] == role
    scheduled = c['enabled'] and now < c['start']
    expired = c['end'] is not None and now >= c['end']
    active = c['enabled'] and not scheduled and not (expired and c['auto_end'])
    return {'active': bool(active and applies), 'scheduled': bool(scheduled and applies),
            'overdue': bool(active and expired and applies), 'message': c['message'],
            'reason': c['reason'], 'start': c['start'], 'end': c['end'], 'server_time': now}


def _message(d):
    reason, message = d.get('reason'), d.get('message')
    if not isinstance(reason, str) or reason not in REASONS:
        raise MaintenanceError('Select a valid maintenance reason')
    if not isinstance(message, str) or not 1 <= len(message.strip()) <= 500:
        raise MaintenanceError('Enter a message of 1–500 characters')
    return reason, message.strip()


def transition(p, d, now):
    """Pure transition: validate against authoritative state, not client timers."""
    if not isinstance(d, dict):
        raise MaintenanceError('JSON object required')
    c = config(p)
    action = d.get('action')
    if action not in ACTIONS:
        raise MaintenanceError('Invalid maintenance action')
    if type(d.get('revision')) is not int or d['revision'] != c['revision']:
        raise MaintenanceError('Maintenance changed in another session. Refresh and try again.', 409)
    state = status(p, None, now)
    active, scheduled = state['active'], state['scheduled']
    if action in ('start', 'schedule'):
        if active or scheduled:
            raise MaintenanceError('End or cancel the current maintenance first.', 409)
        scope = d.get('scope')
        if scope not in SCOPES:
            raise MaintenanceError('Select at least one interface')
        reason, message = _message(d)
        start = now if action == 'start' else d.get('start')
        if type(start) is not int or (action == 'schedule' and not now < start <= now + 366 * 86400):
            raise MaintenanceError('Choose a future start date within one year')
        duration = d.get('duration')
        if duration is not None and (type(duration) is not int or not 1 <= duration <= 10080):
            raise MaintenanceError('Duration must be 1–10080 minutes or indefinite')
        c.update(enabled=True, scope=scope, reason=reason, message=message, start=start,
                 end=None if duration is None else start + duration * 60,
                 auto_end=False, ended_at=None)
        label = 'Scheduled' if action == 'schedule' else 'Activated'
    elif action == 'update':
        if not (active or scheduled):
            raise MaintenanceError('No current maintenance to update', 409)
        c['reason'], c['message'] = _message(d)
        label = 'Message updated'
    elif action == 'extend':
        if not active:
            raise MaintenanceError('No active maintenance to extend', 409)
        duration = d.get('duration')
        if type(duration) is not int or not 1 <= duration <= 10080:
            raise MaintenanceError('Enter a valid extension')
        if c['end'] is None:
            raise MaintenanceError('An indefinite session has no duration to extend')
        end = max(now, c['end']) + duration * 60
        if end > now + 7 * 86400:
            raise MaintenanceError('Extension must end within seven days')
        c.update(end=end, auto_end=False)
        label = f'Extended +{duration}m'
    elif action == 'end':
        if not active:
            raise MaintenanceError('No active maintenance to end', 409)
        early = c['end'] is not None and now < c['end']
        c.update(enabled=False, ended_at=now)
        label = f'{"Ended Early" if early else "Ended"}; actual downtime {max(0, now-c["start"])}s'
    else:
        if not scheduled:
            raise MaintenanceError('No upcoming maintenance to cancel', 409)
        c.update(enabled=False, ended_at=now)
        label = 'Schedule cancelled'
    c['revision'] += 1
    return c, label


def readiness(db):
    """Real read probes; not a synthetic all-services health guarantee."""
    checks = []
    for label, sql in (
        ('Database connectivity', 'SELECT 1 AS ok'),
        ('Platform configuration', 'SELECT id FROM platform_policy WHERE id=1'),
        ('User and business data access', 'SELECT id FROM users LIMIT 1'),
        ('Business storage access', 'SELECT user_id FROM business_data LIMIT 1'),
        ('Audit storage access', 'SELECT id FROM audit_logs LIMIT 1'),
        ('Session storage access', 'SELECT user_id FROM account_sessions LIMIT 1'),
    ):
        try:
            row = db().execute(sql).fetchone()
            ok = bool(row) if label in ('Database connectivity', 'Platform configuration') else True
            detail = 'Read query succeeded' if ok else 'Required data is missing'
        except Exception:
            ok, detail = False, 'Read query failed; inspect server logs'
        checks.append({'label': label, 'ok': ok, 'detail': detail})
    checks.append({'label': 'Admin recovery endpoint', 'ok': True, 'detail': 'Authenticated request reached backend'})
    return checks


def install_maintenance(app, db, current, fail):
    from flask import request, jsonify
    from werkzeug.security import check_password_hash

    def admin():
        u = current()
        return u if u and u['role'] == 'Admin' else None

    def no_cache(payload):
        r = jsonify(payload)
        r.headers['Cache-Control'] = 'private, no-store'
        return r

    def response(p):
        history = db().execute("SELECT a.id,a.event,a.created_at,u.name FROM audit_logs a LEFT JOIN users u ON u.id=a.admin_id WHERE a.event LIKE 'Maintenance:%' ORDER BY a.id DESC LIMIT 50").fetchall()
        return no_cache({'config': config(p), 'status': status(p, None), 'history': history})

    @app.get('/api/maintenance/status')
    def maintenance_status():
        u = current()
        role = u['role'] if u else request.args.get('role', 'Public')
        if role not in ('Public', 'Chaiwala'):
            role = 'Public'
        return no_cache(status(raw_policy(db), role))

    @app.get('/api/admin/maintenance/checks')
    def maintenance_checks():
        if not admin():
            return fail('Forbidden', 403)
        checks = readiness(db)
        return no_cache({'checks': checks, 'ready': all(x['ok'] for x in checks),
                         'checked_at': int(time.time())})

    @app.route('/api/admin/maintenance', methods=['GET', 'POST'])
    def admin_maintenance():
        u = admin()
        if not u:
            return fail('Forbidden', 403)
        if request.method == 'GET':
            return response(raw_policy(db))
        d = request.get_json(silent=True)
        if not isinstance(d, dict):
            return fail('JSON object required')
        if request.headers.get('X-Chaiwala') != '1':
            return fail('Missing request header', 403)
        # Serialize every change, preserve registration and unrelated policy keys.
        p = raw_policy(db, True)
        now = int(time.time())
        try:
            c, event = transition(p, d, now)
        except MaintenanceError as e:
            return fail(str(e), e.code)
        pw = d.get('password')
        key = hashlib.sha256(f"maintenance-reauth:{u['id']}".encode()).hexdigest()
        attempt = db().execute('SELECT n,until FROM attempts WHERE k=? FOR UPDATE', (key,)).fetchone()
        if attempt and attempt['until'] > now and attempt['n'] >= 5:
            return fail('Too many confirmation attempts. Try again in 10 minutes.', 429)
        row = db().execute('SELECT password FROM users WHERE id=?', (u['id'],)).fetchone()
        if not isinstance(pw, str) or not 1 <= len(pw) <= 128 or not row or not check_password_hash(row['password'], pw):
            count = attempt['n'] + 1 if attempt and attempt['until'] > now else 1
            until = attempt['until'] if attempt and attempt['until'] > now else now + 600
            db().execute('INSERT INTO attempts VALUES(?,?,?) ON DUPLICATE KEY UPDATE n=VALUES(n),until=VALUES(until)', (key, count, until))
            db().commit()
            return fail('Incorrect administrator password', 403)
        # No automatic reopening on estimated deadlines for newly created sessions.
        # Explicit release verifies database, policy and admin recovery access first.
        if d['action'] == 'end':
            checks = readiness(db)
            if not all(x['ok'] for x in checks):
                return jsonify(error='Recovery checks failed. Maintenance remains active.', checks=checks), 503
        db().execute('DELETE FROM attempts WHERE k=?', (key,))
        p['maintenance_config'] = c
        p['maintenance'] = False
        db().execute('UPDATE platform_policy SET payload=? WHERE id=1', (json.dumps(p),))
        db().execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',
                     (u['id'], f"Maintenance: {event} | {c['reason']} | scope={c['scope']} | start={c['start']} end={c['end']}"))
        db().commit()
        return response(p)
