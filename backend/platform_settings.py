"""General and registration settings, using the existing policy row and audit log."""
import json
import re
from flask import request, jsonify
from werkzeug.security import check_password_hash
from maintenance import raw_policy, status

GENERAL = {
    'support_email': '', 'support_phone': '', 'support_hours': '',
    'privacy_policy': '', 'terms_conditions': '', 'community_guidelines': '',
}
REGISTRATION = {
    'public_registration': True, 'business_registration': True,
    'public_notice': 'Public registration is temporarily closed. Please check back later.',
    'business_notice': 'Business registration is temporarily closed. Please check back later.',
}
LABELS = {
    'support_email': 'Support email', 'support_phone': 'Support phone',
    'support_hours': 'Support hours', 'privacy_policy': 'Privacy Policy',
    'terms_conditions': 'Terms & Conditions', 'community_guidelines': 'Community Guidelines',
    'public_registration': 'Public registration', 'business_registration': 'Business registration',
    'public_notice': 'Public registration notice', 'business_notice': 'Business registration notice',
}

def general_values(policy):
    data = policy.get('general_settings')
    data = data if isinstance(data, dict) else {}
    return {k: data[k] if isinstance(data.get(k), str) else v for k, v in GENERAL.items()}

def registration_values(policy):
    data = policy.get('registration_notices')
    data = data if isinstance(data, dict) else {}
    return {k: (policy[k] if type(policy.get(k)) is bool else v) if type(v) is bool
            else (data[k] if isinstance(data.get(k), str) and data[k].strip() else v)
            for k, v in REGISTRATION.items()}

def registration_status(policy, role):
    values = registration_values(policy)
    kind = 'public' if role == 'Public' else 'business'
    return {'enabled': values[kind + '_registration'], 'notice': values[kind + '_notice']}

def normalize(section, values):
    defaults = GENERAL if section == 'general' else REGISTRATION if section == 'registration' else None
    if defaults is None or not isinstance(values, dict) or set(values) != set(defaults):
        raise ValueError('Invalid settings fields')
    result = {}
    for key, default in defaults.items():
        value = values[key]
        if type(default) is bool:
            if type(value) is not bool:
                raise ValueError('Invalid registration control')
        else:
            if not isinstance(value, str):
                raise ValueError('Invalid field: ' + LABELS[key])
            value = value.strip()
            limit = 12000 if key in ('privacy_policy', 'terms_conditions', 'community_guidelines') else 500 if key.endswith('_notice') else 254 if key == 'support_email' else 40 if key == 'support_phone' else 120
            if len(value) > limit or (key.endswith('_notice') and not value):
                raise ValueError(LABELS[key] + ' must contain ' + ('1–' if key.endswith('_notice') else 'at most ') + str(limit) + ' characters')
        result[key] = value
    if section == 'general':
        if result['support_email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', result['support_email']):
            raise ValueError('Enter a valid support email')
        if result['support_phone'] and (not re.fullmatch(r'\+?[0-9 ()-]{7,40}', result['support_phone']) or not 7 <= len(re.sub(r'\D', '', result['support_phone'])) <= 15):
            raise ValueError('Enter a valid contact phone number')
    return result

def changed_fields(before, after):
    return [key for key in before if before[key] != after[key]]

def apply_settings(policy, section, values):
    if section == 'general':
        policy['general_settings'] = dict(values)
    else:
        policy.update({k: values[k] for k in ('public_registration', 'business_registration')})
        policy['registration_notices'] = {k: values[k] for k in ('public_notice', 'business_notice')}
    return policy

def install_platform_settings(app, db, current, fail, root):
    try:
        version = str(json.loads((root.parent / 'package.json').read_text(encoding='utf-8'))['version'])
    except (OSError, ValueError, KeyError, TypeError):
        version = None
    def history(registration_only=False):
        prefix = 'Settings: Registration%' if registration_only else 'Settings:%'
        return db().execute(
            "SELECT a.id,a.event,a.created_at,u.name AS actor FROM audit_logs a LEFT JOIN users u ON u.id=a.admin_id "
            "WHERE a.event LIKE ? OR a.event LIKE ? ORDER BY a.id DESC LIMIT 50",
            (prefix, 'Platform policy updated:%')
        ).fetchall()
    def snapshot(policy):
        return {'general': general_values(policy), 'registration': registration_values(policy),
                'availability': {role: status(policy, role) for role in ('Public', 'Chaiwala')},
                'version': version, 'history': history(), 'registration_history': history(True)}

    @app.get('/api/platform-info')
    def platform_info():
        role = request.args.get('role', 'Public')
        if role not in ('Public', 'Chaiwala'):
            return fail('Invalid interface', 400)
        policy = raw_policy(db)
        # Only public contact, legal and registration data. Never expose admin logs.
        response = jsonify(general=general_values(policy), registration=registration_status(policy, role))
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.route('/api/admin/platform-settings', methods=['GET', 'POST'])
    def platform_settings():
        user = current()
        if not user or user['role'] != 'Admin':
            return fail('Forbidden', 403)
        if request.method == 'GET':
            response = jsonify(snapshot(raw_policy(db)))
            response.headers['Cache-Control'] = 'no-store'
            return response
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or set(data) != {'section', 'values', 'expected', 'password'}:
            return fail('Invalid settings request', 400)
        section = data['section']
        try:
            values = normalize(section, data['values'])
            expected = normalize(section, data['expected'])
        except ValueError as exc:
            return fail(str(exc), 400)
        password = data['password']
        if not isinstance(password, str) or not 1 <= len(password) <= 128:
            return fail('Incorrect administrator password', 403)
        row = db().execute('SELECT password FROM users WHERE id=? FOR UPDATE', (user['id'],)).fetchone()
        if not row or not check_password_hash(row['password'], password):
            return fail('Incorrect administrator password', 403)
        # Same row lock used by the maintenance lifecycle; preserve its keys.
        policy = raw_policy(db, True)
        before = general_values(policy) if section == 'general' else registration_values(policy)
        if before != expected:
            return fail('Settings changed in another session. Refresh and try again.', 409)
        changed = changed_fields(before, values)
        if changed:
            apply_settings(policy, section, values)
            db().execute('UPDATE platform_policy SET payload=? WHERE id=1', (json.dumps(policy),))
            # Audit only field names and registration transitions, not passwords or document bodies.
            for key in changed:
                detail = LABELS[key]
                if type(values[key]) is bool:
                    detail += ': ' + ('Open' if before[key] else 'Closed') + ' → ' + ('Open' if values[key] else 'Closed')
                else:
                    detail += ' updated'
                db().execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)', (user['id'], 'Settings: ' + section.capitalize() + ' · ' + detail))
        db().commit()
        response = jsonify(snapshot(policy))
        response.headers['Cache-Control'] = 'no-store'
        return response
