import mysql.connector
from mysql.connector import IntegrityError
from dotenv import load_dotenv
import json
import os, secrets, time, re, hashlib, getpass
from datetime import timedelta
from mysql.connector.pooling import MySQLConnectionPool
from threading import Lock
from pathlib import Path
from flask import Flask, request, jsonify, g, session
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
from session_scope import install_scope, admin_scope
install_scope(app)
DUMMY_HASH=generate_password_hash(secrets.token_hex(32))
root=Path(__file__).parent
load_dotenv(root/'.env')
key=root/'.secret'
production=os.getenv('APP_ENV')=='production'
if production and (len(os.getenv('SECRET_KEY',''))<32 or not os.getenv('APP_ORIGIN','').startswith('https://')): raise RuntimeError('Production requires SECRET_KEY and HTTPS APP_ORIGIN')
if not production and not os.getenv('SECRET_KEY') and not key.exists():
    try:
        with key.open('x') as f: f.write(secrets.token_hex(32))
    except FileExistsError: pass
app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY') or key.read_text(), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=production or os.environ.get('COOKIE_SECURE')=='1', PERMANENT_SESSION_LIFETIME=timedelta(hours=8), SESSION_REFRESH_EACH_REQUEST=False, MAX_FORM_MEMORY_SIZE=1024*1024, MAX_FORM_PARTS=10, MAX_CONTENT_LENGTH=300*1024*1024)
@app.errorhandler(413)
def upload_too_large(error):
    app.logger.warning("Upload rejected: path=%s content_length=%s max_content=%s max_form_memory=%s max_parts=%s", request.path, request.content_length, request.max_content_length, request.max_form_memory_size, request.max_form_parts)
    return jsonify(error="Request exceeds upload or multipart limits. Maximum request size is 300 MiB; Sips 250 MiB, Moments 25 MiB."), 413
_pool=None
_pool_lock=Lock()
class Database:
    def __init__(self):
        global _pool
        with _pool_lock:
            if _pool is None: _pool=MySQLConnectionPool(pool_name="chaiwala",pool_size=int(os.getenv("DB_POOL_SIZE","8")),connection_timeout=5,host=os.getenv('MYSQL_HOST','127.0.0.1'),port=int(os.getenv('MYSQL_PORT','3306')),user=os.getenv('MYSQL_USER','chaiwala'),password=os.getenv('MYSQL_PASSWORD',''),database=os.getenv('MYSQL_DATABASE','chaiwala'),charset='utf8mb4')
        self.conn=_pool.get_connection()
        self.cursors=[]
    def execute(self,sql,args=()):
        cur=self.conn.cursor(dictionary=True,buffered=True); self.cursors.append(cur); cur.execute(sql.replace('?', '%s'),args); return cur
    def commit(self): self.conn.commit()
    def close(self):
        try:
            for cur in self.cursors: cur.close()
            self.conn.rollback()
        finally: self.conn.close()
def db():
    if 'db' not in g: g.db=Database()
    return g.db
@app.teardown_appcontext
def close(e):
    if 'db' in g: g.pop('db').close()
def init():
    for sql in (root/'schema.sql').read_text().split(';'):
        if sql.strip(): db().execute(sql)
    db().commit()
def fail(msg,status=400):
    if status in (401,403):
        app.logger.warning('Request denied: %s %s status=%s reason=%s',request.method,request.path,status,msg)
    return jsonify(error=msg),status
from business_username import assign, install_business_username
def ensure_profile(uid, shop_name=None):
    if db().execute("SELECT user_id FROM public_profiles WHERE user_id=?",(uid,)).fetchone(): return
    if shop_name:
        assign(db(),uid,shop_name,create=True); return
    from uuid import uuid4
    db().execute("INSERT INTO public_profiles(user_id,username,private) VALUES(?,?,TRUE) ON DUPLICATE KEY UPDATE user_id=user_id",(uid,"chai_"+uuid4().hex[:24]))

@app.cli.command("backfill-profiles")
def backfill_profiles():
    for row in db().execute("SELECT id FROM users WHERE role IN ('Public','Chaiwala')").fetchall(): ensure_profile(row["id"])
    db().commit(); print("Missing profiles initialized; privacy preserved.")

from maintenance import raw_policy, status as maintenance_status, install_maintenance
from admin_security import issue, valid_session, revoke_current, event, policies, install_security
from platform_settings import registration_status, install_platform_settings
def current():
    if not valid_session(db): return None
    user = db().execute('SELECT u.id,u.name,u.email,u.role,u.status,p.username, EXISTS(SELECT 1 FROM profile_setup_pending sp WHERE sp.user_id=u.id) AS setup_pending FROM users u LEFT JOIN public_profiles p ON p.user_id=u.id WHERE u.id=? AND u.status="Active"',(session.get('uid'),)).fetchone()
    return user if user and (user['role']=='Admin') == admin_scope() else None
@app.before_request
def guard():
    if request.path not in ('/api/logout','/api/health/live','/api/health/ready') and session.get('uid') and not valid_session(db): session.clear()
    if admin_scope() and not (request.path in ('/api/me','/api/login','/api/logout') or request.path.startswith(('/api/admin/','/api/social/','/api/operations/','/api/business/images/','/api/business/verification-docs/'))): return fail('Forbidden',403)
    if request.path.startswith('/api/') and not admin_scope() and request.path not in ('/api/logout','/api/health/live','/api/health/ready','/api/maintenance/status'):
        u=current(); role=u['role'] if u else None
        if request.path in ('/api/login','/api/register'):
            body=request.get_json(silent=True); role=body.get('role') if isinstance(body,dict) else None
            if role not in ('Public','Chaiwala'): role=None
        # Anonymous shared APIs cannot establish a role; restrict conservatively.
        if request.path in ('/api/me','/api/platform-info') and not u: role=request.args.get('role') if request.args.get('role') in ('Public','Chaiwala') else None
        state=maintenance_status(raw_policy(db),role)
        if state['active']: return jsonify(error='Platform maintenance in progress',code='MAINTENANCE',maintenance=state),503
    if request.path.startswith('/api/admin/') and not admin_scope(): return fail('Admin session required',403)
    if request.method in ('POST','PUT','PATCH','DELETE'):
        if not request.is_json and not ((request.path in ('/api/social/posts','/api/profile/avatar','/api/diaries') or request.path.startswith(('/api/business/images/','/api/business/verification-docs/'))) and request.mimetype=='multipart/form-data'): return fail('JSON required',415)
        if request.headers.get('X-Chaiwala')!='1': return fail('Missing request header',403)
@app.get('/api/me')
def me():
    u=current(); return jsonify(user=dict(u) if u else None)
@app.post('/api/register')
def register():
    d=request.get_json(silent=True); d=d if isinstance(d,dict) else {}
    name,email,pw,role=[d.get(k,'') for k in ('name','email','password','role')]
    if not all(isinstance(v,str) for v in (name,email,pw,role)): return fail('Invalid input')
    email=email.strip().lower(); name=name.strip()
    if role not in ('Public','Chaiwala') or not 1<=len(name)<=100 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254 or not 12<=len(pw)<=128: return fail('Enter valid details and a password of 12–128 characters')
    registration=registration_status(raw_policy(db, True), role)
    if not registration['enabled']: return jsonify(error=registration['notice'], code='REGISTRATION_CLOSED'),403
    shop=d.get('shop')
    if role=='Chaiwala':
        keys=('name','owner','phone','type')
        if not isinstance(shop,dict) or any(not isinstance(shop.get(k),str) or not 1<=len(shop[k].strip())<=150 for k in keys): return fail('Complete all business details')
        if not re.fullmatch(r'\+?[0-9]{10,15}',shop['phone']): return fail('Invalid mobile number')
        if shop['type'] not in ('Traditional Tea Stall','Chai Café','Roadside Chai Shop','Tea Kiosk','Mobile Tea Cart','Other'): return fail('Invalid business type')
        shop={k:shop[k].strip() for k in keys}
        if len(shop['owner'])>100 or name!=shop['owner']: return fail('Invalid owner name')
        shop.update(description='',hours='',open=False)
    try:
        cur=db().execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)',(name,email,generate_password_hash(pw),role))
        uid=cur.lastrowid
        ensure_profile(uid,shop["name"] if role=="Chaiwala" else None)
        if role=='Public': db().execute('INSERT INTO profile_setup_pending(user_id) VALUES(?)',(uid,))
        if role=='Chaiwala' and shop is not None: db().execute("INSERT INTO business_data VALUES(?,'shop',?)",(uid,json.dumps(shop)))
        db().commit()
    except IntegrityError: return fail('Account already exists',409)
    issue(db,uid); return jsonify(user=dict(current())),201
@app.post('/api/login')
def login():
    d=request.get_json(silent=True); d=d if isinstance(d,dict) else {}
    email,pw,role=[d.get(k,'') for k in ('email','password','role')]
    if not all(isinstance(v,str) for v in (email,pw,role)) or len(pw)>128 or len(email)>254: return fail('Invalid credentials',401)
    if (role=='Admin') != admin_scope(): return fail('Wrong authentication interface',403)
    email=email.strip().lower(); now=int(time.time()); k=hashlib.sha256((request.remote_addr or '').encode()).hexdigest()
    a=db().execute('SELECT * FROM attempts WHERE k=?',(k,)).fetchone()
    if a and a['until']>now and a['n']>=15:
        event(db,'rate_limited'); db().commit(); return fail('Try again in 10 minutes',429)
    u=db().execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    valid=check_password_hash(u['password'] if u else DUMMY_HASH,pw)
    if not u or not valid or u['role']!=role or u['status']!='Active':
        n=a['n']+1 if a and a['until']>now else 1; until=a['until'] if a and a['until']>now else now+600
        db().execute('INSERT INTO attempts VALUES(?,?,?) ON DUPLICATE KEY UPDATE n=VALUES(n), until=VALUES(until)',(k,n,until)); event(db,'login_failed'); db().commit(); return fail('Invalid credentials',401)
    db().execute('DELETE FROM attempts WHERE k=?',(k,));
    if u['role'] in ('Public','Chaiwala'): ensure_profile(u['id'])
    event(db,'login_success',u['id']); db().commit(); issue(db,u['id']); return jsonify(user=dict(current()))
@app.post('/api/logout')
def logout():
    revoke_current(db); session.clear(); return jsonify(ok=True)
@app.get('/api/admin/users')
def users():
    u=current()
    if not u: return fail('Login required',401)
    if u['role']!='Admin': return fail('Forbidden',403)
    return jsonify(users=[dict(r) for r in db().execute('SELECT id,name,email,role,status FROM users ORDER BY id DESC')])
@app.cli.command('create-admin')
def create_admin():
    email=input('Admin email: ').strip().lower(); pw=getpass.getpass('Password (12+ characters): ')
    if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not 12<=len(pw)<=128: raise SystemExit('Invalid input')
    try: db().execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)',('Administrator',email,generate_password_hash(pw),'Admin')); db().commit()
    except IntegrityError: raise SystemExit('Email already exists; no changes made')
    print('Admin created')
@app.cli.command("phase1-migrate")
def phase1_migrate():
    for table,column,definition in [('social_comments','parent_id','BIGINT NULL'),('social_comments','created_at','TIMESTAMP NULL DEFAULT NULL'),('social_comments','pinned','BOOLEAN NOT NULL DEFAULT FALSE'),('social_activity','comment_id','BIGINT NULL')]:
        if not db().execute('SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=? AND COLUMN_NAME=?',(table,column)).fetchone():
            db().execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
    db().execute('ALTER TABLE social_comments MODIFY created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP')
    db().execute('CREATE TABLE IF NOT EXISTS comment_cheers(comment_id BIGINT NOT NULL,user_id BIGINT NOT NULL,PRIMARY KEY(comment_id,user_id),FOREIGN KEY(comment_id) REFERENCES social_comments(id) ON DELETE CASCADE,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE)')
    if not db().execute("SELECT 1 FROM information_schema.REFERENTIAL_CONSTRAINTS WHERE CONSTRAINT_SCHEMA=DATABASE() AND CONSTRAINT_NAME='cw_comment_parent'").fetchone():
        db().execute('ALTER TABLE social_comments ADD CONSTRAINT cw_comment_parent FOREIGN KEY(parent_id) REFERENCES social_comments(id) ON DELETE SET NULL')
    db().commit(); print('Phase 1 schema ready')
@app.cli.command("init-db")
def init_db():
    init(); print("Schema initialized")
@app.get('/api/business/data')
def business_data():
    u=current()
    if not u or u['role']!='Chaiwala': return fail('Forbidden',403)
    import json
    rows=db().execute('SELECT section,payload FROM business_data WHERE user_id=?',(u['id'],))
    return jsonify(data={r['section']:json.loads(r['payload']) for r in rows})
@app.post('/api/business/data/<section>')
def business_save(section):
    u=current()
    if not u or u['role']!='Chaiwala': return fail('Forbidden',403)
    import json
    if section not in ('shop','menu','posts','offers','tickets','alerts','highlights'): return fail('Unknown section',404)
    v=request.get_json().get('value') if isinstance(request.get_json(),dict) else None
    if section=='shop' and (not isinstance(v,dict) or not all(isinstance(v.get(k),str) for k in ('name','description','location','hours')) or not isinstance(v.get('open'),bool)): return fail('Invalid shop')
    if section in ('menu','posts','offers','tickets') and (not isinstance(v,list) or len(v)>500 or not all(isinstance(x,dict) for x in v)): return fail('Invalid records')
    if section=='shop' and (any(len(v[k])>500 for k in ('name','description','location','hours')) or any(not isinstance(v.get(k,''),str) or len(v.get(k,''))>150 for k in ('owner','phone','type'))): return fail('Invalid shop details')
    if section=='menu':
        for item in v:
            if type(item.get('id')) is not int or not isinstance(item.get('name'),str) or not 1<=len(item['name'].strip())<=150 or type(item.get('price')) not in (int,float) or not 0<=item['price']<=1000000 or item.get('category') not in ('Chai','Snacks','Combos','Other') or type(item.get('available')) is not bool: return fail('Invalid menu item')
    if section=='offers':
        for item in v:
            if type(item.get('id')) is not int or not isinstance(item.get('title'),str) or not 1<=len(item['title'].strip())<=150 or not isinstance(item.get('details'),str) or not 1<=len(item['details'].strip())<=1000 or type(item.get('active')) is not bool: return fail('Invalid offer')
    if section=='highlights':
        if not db().execute("SELECT id FROM users WHERE id=? AND verification='Approved'",(u['id'],)).fetchone(): return fail('Verified business required',403)
        if not isinstance(v,list) or len(v)>12: return fail('Invalid highlights')
        for item in v:
            if not isinstance(item,dict) or type(item.get('id')) is not int or not isinstance(item.get('title'),str) or not 1<=len(item['title'].strip())<=40 or not isinstance(item.get('body'),str) or len(item['body'])>500: return fail('Invalid highlight')
    if section=='alerts' and not isinstance(v,bool): return fail('Invalid preference')
    if len(json.dumps(v).encode())>262144: return fail('Business data too large',413)
    db().execute('INSERT INTO business_data(user_id,section,payload) VALUES(?,?,?) ON DUPLICATE KEY UPDATE payload=VALUES(payload)',(u['id'],section,json.dumps(v))); db().commit(); return jsonify(ok=True)
@app.get('/api/admin/accounts')
def accounts():
    u=current()
    if not u or u['role']!='Admin': return fail('Forbidden',403)
    rows=list(db().execute("SELECT id,name,email,role,status,verification FROM users WHERE role!='Admin'"))
    return jsonify(accounts=rows)
@app.post('/api/admin/accounts/<int:uid>')
def account_action(uid):
    u=current()
    if not u or u['role']!='Admin': return fail('Forbidden',403)
    target=db().execute("SELECT role FROM users WHERE id=? AND role!='Admin'",(uid,)).fetchone()
    if not target: return fail('Account not found',404)
    d=request.get_json(); action=d.get('action') if isinstance(d,dict) else None
    return fail('Use account management with administrator re-authentication',409)
@app.get('/api/shops')
def shops():
    import json
    rows=db().execute("SELECT u.id,b.section,b.payload FROM users u JOIN business_data b ON b.user_id=u.id WHERE u.role='Chaiwala' AND u.status='Active' AND u.verification='Approved' AND b.section IN ('shop','menu')")
    result={}
    for r in rows: result.setdefault(r['id'],{'id':r['id']})[r['section']]=json.loads(r['payload'])
    for v in result.values():
        if isinstance(v.get('shop'),dict):
            v['shop']={k:x for k,x in v['shop'].items() if k in ('name','description','location','hours','open','type')}
    return jsonify(shops=[v for v in result.values() if 'shop' in v and v['shop'].get('name','').strip()])
@app.get('/api/shops/<int:uid>')
def public_shop(uid):
    import json
    u=current()
    if not u: return fail('Login required',401)
    c=db()
    account=c.execute("SELECT a.id,p.username, EXISTS(SELECT 1 FROM profile_setup_pending sp WHERE sp.user_id=a.id) AS setup_pending FROM users a LEFT JOIN public_profiles p ON p.user_id=a.id WHERE a.id=? AND a.role='Chaiwala' AND a.status='Active' AND a.verification='Approved' AND NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=a.id) OR (b.target_id=? AND b.user_id=a.id))",(uid,u['id'],u['id'])).fetchone()
    if not account: return fail('Shop unavailable',404)
    data={r['section']:json.loads(r['payload']) for r in c.execute("SELECT section,payload FROM business_data WHERE user_id=? AND section IN ('shop','menu','offers','highlights')",(uid,)).fetchall()}
    shop={k:v for k,v in data.get('shop',{}).items() if k in ('name','description','location','hours','open','type','phone')}
    posts=c.execute("SELECT id,kind,caption,CONCAT('/api/social/media/',id) AS media FROM social_posts WHERE author_id=? AND status='Visible' ORDER BY id DESC LIMIT 100",(uid,)).fetchall()
    return jsonify(shop=shop,username=account['username'],menu=data.get('menu',[]),highlights=data.get('highlights',[]),offers=[x for x in data.get('offers',[]) if x.get('active')],posts=posts,followers=c.execute('SELECT COUNT(*) AS n FROM social_follows WHERE target_id=?',(uid,)).fetchone()['n'],following=bool(c.execute('SELECT user_id FROM social_follows WHERE user_id=? AND target_id=?',(u['id'],uid)).fetchone()),reviews=c.execute("SELECT COUNT(*) AS n FROM operations WHERE kind='reviews' AND target_id=? AND status='Visible'",(uid,)).fetchone()['n'])
@app.get('/api/admin/summary')
def admin_summary():
    u=current()
    if not u or u['role']!='Admin': return fail('Forbidden',403)
    reports=db().execute("SELECT COUNT(*) AS n FROM social_reports WHERE status='Open'").fetchone()['n']
    posts=db().execute('SELECT COUNT(*) AS n FROM social_posts').fetchone()['n']
    logs=db().execute('SELECT id,event,created_at FROM audit_logs ORDER BY id DESC LIMIT 100').fetchall()
    return jsonify(open_reports=reports,posts=posts,logs=logs)
from hardening import install
install(app, db, Database)
from social import install_social
install_social(app, db, current, fail, root)
from diaries import install_diaries
install_diaries(app, db, current, fail, root)
from admin_overview import install_admin_overview
install_admin_overview(app, db, current, fail)
from operations import install_operations
install_operations(app, db, current, fail)
from public_profile import install_profile
install_profile(app,db,current,fail)
from business_studio import install_studio
install_studio(app,db,current,fail)
from business_extra import install_extra
install_extra(app,db,current,fail)
from onboarding import install_onboarding
install_onboarding(app,db,current,fail)
from admin_verification import install_verification
install_verification(app,db,current,fail)
from admin_accounts import install_accounts
install_accounts(app,db,current,fail)
from admin_moderation import install_moderation
install_moderation(app,db,current,fail,root)
from admin_cases import install_cases
install_cases(app,db,current,fail)
from admin_catalog import install_catalog
install_catalog(app,db,current,fail)
from admin_insights import install_insights
install_insights(app,db,current,fail)
install_business_username(app,db,current,fail)
from admin_support import install_support
install_support(app,db,current,fail)
install_security(app,db,current,fail,root)
install_platform_settings(app,db,current,fail,root)
install_maintenance(app,db,current,fail)
if __name__=='__main__':
    if production: raise RuntimeError('Use a production WSGI server')
    app.run(port=5000)
