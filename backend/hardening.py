"""Shared MySQL-backed limits and HTTP security for all workers."""
import hashlib, os, time, uuid
from flask import request, jsonify, g, session
from werkzeug.exceptions import HTTPException

def install(app, db, Database):
    @app.before_request
    def protect():
        g.request_id=uuid.uuid4().hex
        if not request.path.startswith('/api/') or request.path in ('/api/health/live','/api/health/ready'): return
        if request.method not in ('GET','HEAD','OPTIONS'):
            if request.headers.get('Sec-Fetch-Site')=='cross-site':
                app.logger.warning('Request denied: cross-site path=%s id=%s',request.path,g.request_id)
                return jsonify(error='Cross-site request denied',request_id=g.request_id),403
            origin=request.headers.get('Origin')
            allowed={os.getenv('APP_ORIGIN','http://localhost:5173').strip().rstrip('/')}
            if os.getenv('APP_ENV')!='production' and not app.config['SESSION_COOKIE_SECURE']:
                allowed.update(('http://localhost:5173','http://127.0.0.1:5173'))
            if origin and origin not in allowed:
                app.logger.warning('Request denied: origin=%r path=%s id=%s',origin,request.path,g.request_id)
                return jsonify(error='Origin denied. Check backend APP_ORIGIN configuration.',request_id=g.request_id),403
            if request.is_json and not isinstance(request.get_json(silent=True),dict): return jsonify(error='JSON object required'),400
        # Logout only clears the signed session cookie. Keep CSRF checks above,
        # but do not make signing out depend on database availability or write quota.
        if request.path == '/api/logout' and request.method == 'POST': return
        if (request.path.startswith('/api/social/media/') or (request.path.startswith('/api/diaries/') and request.path.endswith('/media'))): limit=600; group='media'
        elif request.path in ('/api/login','/api/register'): limit=8; group=request.path
        elif request.method not in ('GET','HEAD','OPTIONS'): limit=60; group='write'
        else: limit=180; group='read'
        window=int(time.time())//60
        identity=request.remote_addr or 'unknown'
        key=hashlib.sha256(f'{group}:{identity}:{window}'.encode()).hexdigest()
        # Atomic increment on a separate transaction, shared across workers.
        counter=Database()
        try:
            counter.execute('INSERT INTO rate_windows(k,n,expires) VALUES(?,1,?) ON DUPLICATE KEY UPDATE n=n+1',(key,(window+2)*60))
            n=counter.execute('SELECT n FROM rate_windows WHERE k=?',(key,)).fetchone()['n']; counter.commit()
        finally: counter.close()
        if n>limit:
            from admin_security import event
            event(db,'rate_limited'); db().commit()
            return jsonify(error='Too many requests'),429,{'Retry-After':str(60-int(time.time())%60)}
    @app.after_request
    def headers(r):
        r.headers['X-Request-ID']=getattr(g,'request_id',uuid.uuid4().hex)
        r.headers['X-Content-Type-Options']='nosniff'; r.headers['X-Frame-Options']='DENY'
        r.headers['Referrer-Policy']='no-referrer'; r.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
        r.headers['Content-Security-Policy']="default-src 'none'; frame-ancestors 'none'; sandbox"
        if request.path.startswith('/api/'): r.headers['Cache-Control']='private, no-store'
        if (request.path.startswith('/api/social/media/') or (request.path.startswith('/api/diaries/') and request.path.endswith('/media'))): r.headers['Cross-Origin-Resource-Policy']='same-origin'
        if app.config['SESSION_COOKIE_SECURE']: r.headers['Strict-Transport-Security']='max-age=31536000'
        return r
    @app.errorhandler(Exception)
    def errors(e):
        if isinstance(e,HTTPException): return jsonify(error=e.name),e.code
        app.logger.exception('Request failed id=%s',getattr(g,'request_id','unknown'))
        return jsonify(error='Internal server error',request_id=getattr(g,'request_id',None)),500
    @app.get('/api/health/live')
    def live(): return jsonify(ok=True)
    @app.get('/api/health/ready')
    def ready():
        try: db().execute('SELECT 1').fetchone(); return jsonify(ok=True)
        except Exception: return jsonify(ok=False),503
    @app.cli.command('prune-limits')
    def prune():
        db().execute('DELETE FROM rate_windows WHERE expires<?',(int(time.time()),)); db().commit()
