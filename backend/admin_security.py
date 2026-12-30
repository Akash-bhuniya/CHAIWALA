"""Batch 07: database-backed session registry and operational controls."""
import secrets, time, shutil, json, hashlib
from flask import request, session, jsonify
from werkzeug.security import check_password_hash, generate_password_hash

DEFAULTS={'public_registration':True,'business_registration':True,'maintenance':False}
def policies(db):
    row=db().execute('SELECT payload FROM platform_policy WHERE id=1').fetchone()
    p={**DEFAULTS,**(json.loads(row['payload']) if row and isinstance(row['payload'],str) else row['payload'] if row else {})}
    from maintenance import status
    return {**{k:p[k] for k in DEFAULTS},'maintenance':status(p,None)['active']}
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def issue(db,uid):
    token=secrets.token_urlsafe(32)
    db().execute('INSERT INTO account_sessions(token_hash,user_id,expires) VALUES(?,?,?)',(digest(token),uid,int(time.time())+28800)); db().commit()
    session.clear(); session.permanent=True; session['uid']=uid; session['sid']=token

def valid_session(db):
    token=session.get('sid'); uid=session.get('uid')
    return bool(isinstance(token,str) and uid and db().execute('SELECT user_id FROM account_sessions WHERE token_hash=? AND user_id=? AND expires>? AND revoked=FALSE',(digest(token),uid,int(time.time()))).fetchone())
def revoke_current(db):
    if isinstance(session.get('sid'),str):
        db().execute('UPDATE account_sessions SET revoked=TRUE WHERE token_hash=?',(digest(session['sid']),)); db().commit()
def event(db,kind,uid=None):
    db().execute('INSERT INTO security_events(kind,user_id) VALUES(?,?)',(kind,uid))

def install_security(app,db,current,fail,root):
    @app.cli.command('batch07-migrate')
    def migrate():
        for sql in [
            'CREATE TABLE IF NOT EXISTS account_sessions(token_hash CHAR(64) PRIMARY KEY,user_id BIGINT NOT NULL,expires BIGINT NOT NULL,revoked BOOLEAN NOT NULL DEFAULT FALSE,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,INDEX(user_id,expires),FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE)',
            'CREATE TABLE IF NOT EXISTS security_events(id BIGINT AUTO_INCREMENT PRIMARY KEY,kind VARCHAR(40) NOT NULL,user_id BIGINT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,INDEX(created_at))',
            'CREATE TABLE IF NOT EXISTS platform_policy(id INT PRIMARY KEY,payload JSON NOT NULL)']:
            db().execute(sql)
        db().execute('INSERT IGNORE INTO platform_policy VALUES(1,?)',(json.dumps(DEFAULTS),)); db().commit(); print('Batch 07 migration complete. Existing sessions must sign in again.')
    def admin():
        u=current(); return u if u and u['role']=='Admin' else None
    def audit(u,msg): db().execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],msg))
    def password(u,d):
        p=d.get('password'); row=db().execute('SELECT password FROM users WHERE id=? FOR UPDATE',(u['id'],)).fetchone()
        return isinstance(p,str) and len(p)<=128 and row and check_password_hash(row['password'],p)
    @app.get('/api/admin/security/overview')
    def security_overview():
        if not admin(): return fail('Forbidden',403)
        c=db(); now=int(time.time()); disk=shutil.disk_usage(root)
        counts=c.execute('SELECT kind,COUNT(*) AS n FROM security_events WHERE created_at>=NOW()-INTERVAL 1 DAY GROUP BY kind').fetchall()
        sessions=c.execute('SELECT u.id,u.name,u.role,COUNT(*) AS n FROM account_sessions s JOIN users u ON u.id=s.user_id WHERE s.revoked=FALSE AND s.expires>? AND u.status=\'Active\' GROUP BY u.id,u.name,u.role ORDER BY u.id LIMIT 100',(now,)).fetchall()
        events=c.execute('SELECT e.id,e.kind,e.created_at,u.name FROM security_events e LEFT JOIN users u ON u.id=e.user_id ORDER BY e.id DESC LIMIT 100').fetchall()
        suspended=c.execute("SELECT id,name,role FROM users WHERE status='Suspended' ORDER BY id LIMIT 100").fetchall()
        return jsonify(counts=counts,sessions=sessions,events=events,suspended=suspended,health={'database':'Connected','backend':'Responding','storage_free_bytes':disk.free,'storage_total_bytes':disk.total},active=c.execute("SELECT COUNT(*) AS n FROM account_sessions s JOIN users u ON u.id=s.user_id WHERE s.revoked=FALSE AND s.expires>? AND u.status='Active'",(now,)).fetchone()['n'])
    @app.get('/api/admin/security/diagnostics')
    def security_diagnostics():
        if not admin(): return fail('Forbidden',403)
        from datetime import datetime, timezone
        import os
        started=time.perf_counter()
        selected=request.args.get("service","all")
        if selected not in ("all","api","database","storage","services"): return fail("Invalid service",400)
        services=[]
        def check(label,fn):
            try:
                value=fn()
                return {'label':label,'ok':bool(value),'detail':str(value) if value else 'Check failed'}
            except Exception:
                app.logger.exception('Diagnostic check failed: %s',label)
                return {'label':label,'ok':False,'detail':'Check failed; inspect server logs'}
        def service(key,checks,metrics=None):
            services.append({'key':key,'status':'Operational' if all(x['ok'] for x in checks) else 'Degraded','checks':checks,'metrics':metrics or []})
        if selected in ("all","api"):service('api',[check('Authenticated diagnostic endpoint',lambda:'Responding')])
        def query():
            t=time.perf_counter(); db().execute('SELECT 1 AS ok').fetchone(); return f'{(time.perf_counter()-t)*1000:.2f} ms'
        required=('users','account_sessions','security_events','platform_policy','support_details','support_messages')
        def tables():
            rows=db().execute('SELECT TABLE_NAME AS name FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()').fetchall()
            missing=set(required)-{r['name'] for r in rows}
            if missing: return False
            return f'{len(required)} required tables present'
        if selected in ("all","database"):service('database',[check('Read query latency',query),check('Required security and support tables',tables)])
        if selected in ("all","storage"):
            metrics=[]
            try:
                disk=shutil.disk_usage(root); metrics=[{'label':'Disk capacity','value':f'{disk.total/1073741824:.2f} GiB'},{'label':'Disk used','value':f'{disk.used/1073741824:.2f} GiB'},{'label':'Disk free','value':f'{disk.free/1073741824:.2f} GiB'}]
            except OSError: pass
            service('storage',[check('Disk capacity available',lambda:bool(metrics)),check('Media directory exists',lambda:(root/'uploads').is_dir()),check('Media directory access (OS permission check)',lambda:os.access(root/'uploads',os.R_OK|os.W_OK))],metrics)
        if selected in ("all","services"):service('services',[check('Current admin session',lambda:valid_session(db)),check('Platform policy readable',lambda:isinstance(policies(db),dict)),check('Support schema readable',lambda:bool(db().execute('SELECT COUNT(*) AS n FROM support_details').fetchone()))])
        return jsonify(services=services,checked_at=datetime.now(timezone.utc).isoformat(),duration_ms=round((time.perf_counter()-started)*1000,2))
    @app.post('/api/admin/security/revoke/<int:uid>')
    def security_revoke(uid):
        u=admin(); d=request.get_json()
        if not u: return fail('Forbidden',403)
        if not password(u,d): return fail('Incorrect administrator password',403)
        target=db().execute('SELECT id FROM users WHERE id=?',(uid,)).fetchone()
        if not target: return fail('Account not found',404)
        db().execute('UPDATE account_sessions SET revoked=TRUE WHERE user_id=?',(uid,)); audit(u,f'Revoked sessions for account #{uid}'); db().commit()
        if uid==u['id']: session.clear()
        return jsonify(ok=True)
    @app.post('/api/admin/security/password')
    def security_password():
        u=admin(); d=request.get_json()
        if not u: return fail('Forbidden',403)
        if not password(u,d): return fail('Incorrect administrator password',403)
        new=d.get('new_password')
        if not isinstance(new,str) or not 12<=len(new)<=128 or new==d['password']: return fail('Use a different password of 12–128 characters')
        db().execute('UPDATE users SET password=? WHERE id=?',(generate_password_hash(new),u['id'])); db().execute('UPDATE account_sessions SET revoked=TRUE WHERE user_id=?',(u['id'],)); audit(u,'Administrator password changed; sessions revoked'); db().commit(); session.clear(); return jsonify(ok=True)
    @app.route('/api/admin/platform-policy',methods=['GET','POST'])
    def platform_policy():
        u=admin()
        if not u: return fail('Forbidden',403)
        if request.method=='GET': return jsonify(settings=policies(db))
        d=request.get_json(); values=d.get('settings')
        if not password(u,d): return fail('Incorrect administrator password',403)
        if not isinstance(values,dict) or set(values)!=set(DEFAULTS) or any(type(v) is not bool for v in values.values()): return fail('Invalid settings')
        from maintenance import raw_policy
        p=raw_policy(db,True); p.update({k:values[k] for k in ('public_registration','business_registration')}); db().execute('UPDATE platform_policy SET payload=? WHERE id=1',(json.dumps(p),)); audit(u,'Platform policy updated: '+json.dumps(values)); db().commit(); return jsonify(settings=policies(db))
