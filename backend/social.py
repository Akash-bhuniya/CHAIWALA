from flask import request, jsonify, send_from_directory
from uuid import uuid4
from functools import wraps
from PIL import Image, UnidentifiedImageError
import warnings
Image.MAX_IMAGE_PIXELS=16000000

def install_social(app, db, current, fail, root):
    uploads=root/'uploads'; uploads.mkdir(exist_ok=True)
    def auth(fn):
        @wraps(fn)
        def wrapped(*a,**kw):
            u=current()
            if not u: return fail('Login required',401)
            return fn(u,*a,**kw)
        return wrapped
    def visible(pid,u):
        return db().execute("SELECT p.* FROM social_posts p JOIN users a ON a.id=p.author_id WHERE p.id=? AND (p.author_id=? OR (p.status='Visible' AND a.status='Active' AND (a.role!='Chaiwala' OR a.verification='Approved') AND (a.role!='Public' OR EXISTS (SELECT 1 FROM public_profiles pp WHERE pp.user_id=a.id AND pp.private=0))) OR ?='Admin') AND (?='Admin' OR NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=p.author_id) OR (b.target_id=? AND b.user_id=p.author_id)))",(pid,u['id'],u['role'],u['role'],u['id'],u['id'])).fetchone()
    @app.get('/api/social/posts')
    @auth
    def feed(u):
        rows=db().execute("SELECT p.id,p.author_id,p.kind,p.caption,p.status,p.created_at,CONCAT('@',COALESCE(ap.username,'member')) AS author, CASE WHEN a.role='Chaiwala' THEN CONCAT('/api/business/images/',a.id,'/logo') ELSE NULL END AS avatar, CONCAT('/api/social/media/',p.id) AS media,(SELECT COUNT(*) FROM social_reactions r WHERE r.post_id=p.id AND r.kind='cheer') AS cheers FROM social_posts p JOIN users a ON a.id=p.author_id LEFT JOIN public_profiles ap ON ap.user_id=a.id WHERE (p.author_id=? OR (p.status='Visible' AND a.status='Active' AND (a.role!='Chaiwala' OR a.verification='Approved') AND (a.role!='Public' OR EXISTS (SELECT 1 FROM public_profiles pp WHERE pp.user_id=a.id AND pp.private=0))) OR ?='Admin') AND (?='Admin' OR NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=p.author_id) OR (b.target_id=? AND b.user_id=p.author_id))) ORDER BY (p.author_id=?) DESC,p.id DESC LIMIT 100",(u['id'],u['role'],u['role'],u['id'],u['id'],u['id'])).fetchall()
        ids=[r['id'] for r in rows]; comments={}
        for pid in ids:
            comments[pid]=db().execute("SELECT c.id,c.body,CONCAT('@',COALESCE(cp.username,'member')) AS name FROM social_comments c JOIN users u ON u.id=c.user_id LEFT JOIN public_profiles cp ON cp.user_id=u.id WHERE c.post_id=? AND u.status='Active' AND (?='Admin' OR NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=c.user_id) OR (b.target_id=? AND b.user_id=c.user_id))) ORDER BY c.id DESC LIMIT 50",(pid,u['role'],u['id'],u['id'])).fetchall()
        reactions=db().execute('SELECT post_id,kind FROM social_reactions WHERE user_id=?',(u['id'],)).fetchall()
        follows=db().execute('SELECT target_id FROM social_follows WHERE user_id=?',(u['id'],)).fetchall()
        return jsonify(posts=rows,comments=comments,liked=[r['post_id'] for r in reactions if r['kind']=='cheer'],saved=[r['post_id'] for r in reactions if r['kind']=='save'],following=[r['target_id'] for r in follows],me=u['id'],name="@"+(u.get("username") or "member"))
    @app.post('/api/social/posts')
    @auth
    def publish(u):
        if u['role'] not in ('Public','Chaiwala'): return fail('Posting requires a Public or verified Chaiwala account. Admin accounts cannot publish posts.',403)
        kind=request.form.get('kind'); caption=request.form.get('caption','').strip(); f=request.files.get('media')
        if kind not in ('Sip','Moment') or not f or len(caption)>2000: return fail('Invalid post')
        limit_mb = 250 if kind == "Sip" else 25
        f.stream.seek(0, 2); size = f.stream.tell(); f.stream.seek(0)
        if size > limit_mb * 1024 * 1024:
            app.logger.warning("Media rejected: kind=%s bytes=%s limit_mib=%s", kind, size, limit_mb)
            return fail(f"{kind} exceeds {limit_mb} MB", 413)
        head=f.stream.read(32); f.stream.seek(0)
        ext=('.jpg' if head.startswith(b'\xff\xd8\xff') else '.png' if head.startswith(b'\x89PNG\r\n\x1a\n') else '.mp4' if head[4:8]==b'ftyp' else None)
        if not ext or (kind=='Sip')!=(ext=='.mp4'): return fail('Use MP4 for Sips or JPEG/PNG for Moments')
        filename=uuid4().hex+ext
        if kind=='Moment':
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter('error',Image.DecompressionBombWarning)
                    with Image.open(f.stream) as im:
                        if im.format not in ('JPEG','PNG'): return fail('Invalid image')
                        im.load(); im.convert('RGB').save(uploads/filename,format='JPEG' if ext=='.jpg' else 'PNG')
            except (OSError,ValueError,Image.DecompressionBombError,Image.DecompressionBombWarning): return fail('Invalid or oversized image')
        else: f.save(uploads/filename)
        try:
            db().execute('INSERT INTO social_posts(author_id,kind,caption,media) VALUES(?,?,?,?)',(u['id'],kind,caption,filename)); db().commit()
        except Exception:
            (uploads/filename).unlink(missing_ok=True); raise
        return jsonify(ok=True,status="Pending"),201
    @app.get('/api/social/media/<int:pid>')
    @auth
    def media(u,pid):
        p=visible(pid,u)
        if not p: return fail('Not found',404)
        if p['kind']=='Sip' and p['status']=='Visible' and p['author_id']!=u['id'] and request.method=='GET':
            db().execute('INSERT IGNORE INTO business_views VALUES(?,?,CURDATE())',(pid,u['id'])); db().commit()
        r=send_from_directory(uploads,p['media'],conditional=True); r.headers['Cache-Control']='private, no-store'; r.headers['X-Content-Type-Options']='nosniff'; return r
    @app.post('/api/social/posts/<int:pid>/<action>')
    @auth
    def interact(u,pid,action):
        p=visible(pid,u); d=request.get_json(silent=True) or {}
        if not isinstance(d,dict): return fail('Invalid input')
        if not p: return fail('Not found',404)
        if action=='moderate':
            if u['role']!='Admin': return fail('Forbidden',403)
            status=d.get('status')
            if status not in ('Visible','Hidden','Rejected'): return fail('Invalid status')
            db().execute('UPDATE social_posts SET status=? WHERE id=?',(status,pid)); db().execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'Post {pid}: {status}'))
        elif action=='delete':
            if p['author_id']!=u['id']: return fail('Forbidden',403)
            db().execute('DELETE FROM social_posts WHERE id=?',(pid,)); db().commit(); 
            try: (uploads/p['media']).unlink(missing_ok=True)
            except OSError: app.logger.exception('Media cleanup failed for post %s',pid)
            return jsonify(ok=True)
        elif p['status']!='Visible': return fail('Post awaiting moderation',403)
        elif action in ('cheer','save'):
            if not isinstance(d.get('enabled'),bool): return fail('Invalid enabled value')
            if d.get('enabled') is True: db().execute('INSERT IGNORE INTO social_reactions VALUES(?,?,?)',(u['id'],pid,action))
            else: db().execute('DELETE FROM social_reactions WHERE user_id=? AND post_id=? AND kind=?',(u['id'],pid,action))
        elif action=='comment':
            body=d.get('body');
            if not isinstance(body,str) or not 1<=len(body.strip())<=500: return fail('Invalid comment')
            db().execute('INSERT INTO social_comments(user_id,post_id,body) VALUES(?,?,?)',(u['id'],pid,body.strip()))
        elif action=='report':
            reason=d.get('reason');
            if not isinstance(reason,str) or not 1<=len(reason.strip())<=500: return fail('Invalid reason')
            db().execute('INSERT IGNORE INTO social_reports(user_id,post_id,reason) VALUES(?,?,?)',(u['id'],pid,reason.strip()))
        else: return fail('Unknown action',404)
        db().commit(); return jsonify(ok=True)
    @app.post('/api/social/follow/<int:target>')
    @auth
    def follow(u,target):
        if target==u['id'] or not db().execute("SELECT id FROM users WHERE id=? AND status='Active' AND role!='Admin' AND (role!='Chaiwala' OR verification='Approved')",(target,)).fetchone(): return fail('Invalid account')
        enabled=(request.get_json(silent=True) or {}).get('enabled')
        if type(enabled) is not bool: return fail('Invalid enabled value')
        if enabled and db().execute('SELECT user_id FROM public_blocks WHERE (user_id=? AND target_id=?) OR (user_id=? AND target_id=?)',(u['id'],target,target,u['id'])).fetchone(): return fail('Account unavailable',403)
        if enabled:
            if db().execute("SELECT u.id FROM users u WHERE u.id=? AND u.role='Public' AND NOT EXISTS (SELECT 1 FROM public_profiles p WHERE p.user_id=u.id AND p.private=0)",(target,)).fetchone(): return fail('Account unavailable',403)
            db().execute('INSERT IGNORE INTO social_follows VALUES(?,?)',(u['id'],target))
        else: db().execute('DELETE FROM social_follows WHERE user_id=? AND target_id=?',(u['id'],target))
        db().commit(); return jsonify(ok=True)
    @app.get('/api/social/reports')
    @auth
    def reports(u):
        if u['role']!='Admin': return fail('Forbidden',403)
        return jsonify(reports=db().execute('SELECT id,post_id,reason,status FROM social_reports ORDER BY id DESC LIMIT 100').fetchall())
    @app.post('/api/social/reports/<int:rid>')
    @auth
    def resolve(u,rid):
        if u['role']!='Admin': return fail('Forbidden',403)
        status=(request.get_json(silent=True) or {}).get('status')
        if status not in ('Resolved','Dismissed'): return fail('Invalid status')
        if not db().execute('SELECT id FROM social_reports WHERE id=? FOR UPDATE',(rid,)).fetchone(): return fail('Report not found',404)
        db().execute('UPDATE social_reports SET status=? WHERE id=?',(status,rid)); db().execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'Report {rid}: {status}')); db().commit(); return jsonify(ok=True)
