import re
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
            if u.get('setup_pending'): return fail('Complete your profile first',403)
            return fn(u,*a,**kw)
        return wrapped
    def visible(pid,u):
        return db().execute("SELECT p.* FROM social_posts p JOIN users a ON a.id=p.author_id WHERE p.id=? AND (p.author_id=? OR (p.status='Visible' AND a.status='Active' AND (a.role!='Chaiwala' OR a.verification='Approved') AND (a.role!='Public' OR EXISTS (SELECT 1 FROM public_profiles pp WHERE pp.user_id=a.id AND (pp.private=0 OR EXISTS (SELECT 1 FROM social_follows f WHERE f.user_id=? AND f.target_id=a.id))))) OR ?='Admin') AND (?='Admin' OR NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=p.author_id) OR (b.target_id=? AND b.user_id=p.author_id)))",(pid,u['id'],u['id'],u['role'],u['role'],u['id'],u['id'])).fetchone()
    def notify(recipient,actor,kind,pid=None,body='',comment_id=None):
        if recipient==actor: return
        if db().execute('SELECT 1 FROM public_blocks WHERE (user_id=? AND target_id=?) OR (user_id=? AND target_id=?)',(recipient,actor,actor,recipient)).fetchone(): return
        prefs=db().execute('SELECT * FROM settings_preferences WHERE user_id=?',(recipient,)).fetchone() or {}
        if not prefs.get({'mention':'reply','comment_cheer':'cheer'}.get(kind,kind),True): return
        if recipient!=actor:
            db().execute('INSERT INTO social_activity(recipient,actor,kind,post_id,body,comment_id) VALUES(?,?,?,?,?,?)',(recipient,actor,kind,pid,body,comment_id))
    def can_comment(p,u):
        if p['author_id']==u['id']: return True
        pref=db().execute('SELECT comments FROM settings_preferences WHERE user_id=?',(p['author_id'],)).fetchone() or {'comments':'everyone'}
        return pref['comments']=='everyone' or (pref['comments']=='followers' and bool(db().execute('SELECT 1 FROM social_follows WHERE user_id=? AND target_id=?',(u['id'],p['author_id'])).fetchone()))
    @app.route('/api/social/activity',methods=['GET','POST'])
    @auth
    def activity(u):
        if request.method=='POST':
            data=request.get_json(silent=True) or {}
            nid=data.get('id')
            if nid is not None:
                if type(nid) is not int or nid<1: return fail('Invalid activity')
                db().execute('UPDATE social_activity SET seen=1 WHERE recipient=? AND id=?',(u['id'],nid))
            else: db().execute('UPDATE social_activity SET seen=1 WHERE recipient=?',(u['id'],))
            db().commit()
        rows=db().execute("SELECT n.*,COALESCE(p.username,'member') AS username,s.kind AS post_kind,a.role,av.version, EXISTS(SELECT 1 FROM social_follows f WHERE f.user_id=n.recipient AND f.target_id=n.actor) AS following, EXISTS(SELECT 1 FROM follow_requests f WHERE f.user_id=n.recipient AND f.target_id=n.actor) AS pending, EXISTS(SELECT 1 FROM follow_requests f WHERE f.user_id=n.actor AND f.target_id=n.recipient) AS incoming FROM social_activity n JOIN users a ON a.id=n.actor LEFT JOIN public_profiles p ON p.user_id=n.actor LEFT JOIN profile_avatars av ON av.user_id=n.actor LEFT JOIN social_posts s ON s.id=n.post_id WHERE n.recipient=? AND a.status='Active' AND NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=n.recipient AND b.target_id=n.actor) OR (b.target_id=n.recipient AND b.user_id=n.actor)) ORDER BY n.id DESC LIMIT 100",(u['id'],)).fetchall()
        for r in rows:
            r['avatar']=('/api/business/images/'+str(r['actor'])+'/logo' if r['role']=='Chaiwala' else ('/api/profile/avatar' if r['actor']==u['id'] else '/api/profile/people/'+str(r['actor'])+'/avatar') if r['version'] else None)
            r['post_available']=bool(r['post_id'] and visible(r['post_id'],u))
        return jsonify(records=rows,unread=sum(not r['seen'] for r in rows))
    @app.get('/api/social/posts/<int:pid>/cheers')
    @auth
    def cheers(u,pid):
        if not visible(pid,u): return fail('Not found',404)
        rows=db().execute("SELECT a.id,a.role,COALESCE(p.username,'member') AS username, CASE WHEN a.role='Chaiwala' THEN CONCAT('/api/business/images/',a.id,'/logo') ELSE CONCAT('/api/profile/people/',a.id,'/avatar') END AS avatar,EXISTS(SELECT 1 FROM social_follows f WHERE f.user_id=? AND f.target_id=a.id) AS following FROM social_reactions r JOIN users a ON a.id=r.user_id LEFT JOIN public_profiles p ON p.user_id=a.id WHERE r.post_id=? AND r.kind='cheer' AND a.status='Active' AND NOT EXISTS(SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=a.id) OR (b.target_id=? AND b.user_id=a.id)) LIMIT 200",(u['id'],pid,u['id'],u['id'])).fetchall()
        return jsonify(records=rows,me=u['id'])
    @app.get('/api/social/posts')
    @auth
    def feed(u):
        saved_only=request.args.get("saved")=="1"
        exact=request.args.get("id",type=int)
        rows=db().execute("SELECT p.id,p.author_id,a.role AS author_role,p.kind,p.caption,p.status,p.created_at,CONCAT('@',COALESCE(ap.username,'member')) AS author, CASE WHEN a.role='Chaiwala' THEN CONCAT('/api/business/images/',a.id,'/logo') WHEN av.version IS NOT NULL THEN CONCAT('/api/social/avatar/',p.id,CHAR(63),'v=',av.version) ELSE NULL END AS avatar, CONCAT('/api/social/media/',p.id) AS media,(SELECT COUNT(*) FROM social_reactions r WHERE r.post_id=p.id AND r.kind='cheer') AS cheers FROM social_posts p JOIN users a ON a.id=p.author_id LEFT JOIN public_profiles ap ON ap.user_id=a.id LEFT JOIN profile_avatars av ON av.user_id=a.id WHERE (p.author_id=? OR (p.status='Visible' AND a.status='Active' AND (a.role!='Chaiwala' OR a.verification='Approved') AND (a.role!='Public' OR EXISTS (SELECT 1 FROM public_profiles pp WHERE pp.user_id=a.id AND (pp.private=0 OR EXISTS (SELECT 1 FROM social_follows f WHERE f.user_id=? AND f.target_id=a.id))))) OR ?='Admin') AND (?='Admin' OR NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=p.author_id) OR (b.target_id=? AND b.user_id=p.author_id))) " + (" AND EXISTS (SELECT 1 FROM social_reactions sr WHERE sr.user_id=? AND sr.post_id=p.id AND sr.kind='save')" if saved_only else "") + (" AND p.id=?" if exact else "") + " ORDER BY p.id DESC" + ("" if saved_only else " LIMIT 100"),(u['id'],u['id'],u['role'],u['role'],u['id'],u['id'])+((u['id'],) if saved_only else ())+((exact,) if exact else ())).fetchall()
        hidden={r['post_id'] for r in db().execute('SELECT post_id FROM social_hidden WHERE user_id=?',(u['id'],)).fetchall()}
        if not exact and not saved_only and u['role']!='Admin':
            muted={r['target_id'] for r in db().execute('SELECT target_id FROM muted_accounts WHERE user_id=?',(u['id'],)).fetchall()}
            rows=[r for r in rows if r['id'] not in hidden and r['author_id'] not in muted]
        ids=[r['id'] for r in rows]; comments={}
        for pid in ids:
            comments[pid]=db().execute("SELECT c.id,c.body,CONCAT('@',COALESCE(cp.username,'member')) AS name FROM social_comments c JOIN users u ON u.id=c.user_id LEFT JOIN public_profiles cp ON cp.user_id=u.id WHERE c.post_id=? AND c.moderation_status='Visible' AND u.status='Active' AND (?='Admin' OR NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=c.user_id) OR (b.target_id=? AND b.user_id=c.user_id))) ORDER BY c.id DESC LIMIT 50",(pid,u['role'],u['id'],u['id'])).fetchall()
        reactions=db().execute('SELECT post_id,kind FROM social_reactions WHERE user_id=?',(u['id'],)).fetchall()
        follows=db().execute('SELECT target_id FROM social_follows WHERE user_id=?',(u['id'],)).fetchall()
        return jsonify(posts=rows,comments=comments,liked=[r['post_id'] for r in reactions if r['kind']=='cheer'],saved=[r['post_id'] for r in reactions if r['kind']=='save'],following=[r['target_id'] for r in follows],me=u['id'],name="@"+(u.get("username") or "member"))
    @app.get('/api/social/collections')
    @auth
    def collections_list(u):
        folders=db().execute('SELECT id,name,cover_post_id FROM collections WHERE user_id=? ORDER BY id DESC',(u['id'],)).fetchall()
        for folder in folders:
            folder['items']=[r['post_id'] for r in db().execute("SELECT i.post_id FROM collection_items i JOIN social_reactions r ON r.post_id=i.post_id AND r.user_id=? AND r.kind='save' WHERE i.collection_id=? ORDER BY i.added_at DESC",(u['id'],folder['id'])).fetchall() if visible(r['post_id'],u)]
        return jsonify(collections=folders)
    @app.post('/api/social/collections')
    @auth
    def collections_write(u):
        d=request.get_json(silent=True) or {}; action=d.get('action'); cid=d.get('id')
        if action=='create':
            name=d.get('name')
            if not isinstance(name,str) or not 1<=len(name.strip())<=80: return fail('Invalid collection name')
            db().execute('INSERT IGNORE INTO collections(user_id,name) VALUES(?,?)',(u['id'],name.strip()))
        else:
            if not isinstance(cid,int) or not db().execute('SELECT id FROM collections WHERE id=? AND user_id=?',(cid,u['id'])).fetchone(): return fail('Collection not found',404)
            if action=='delete': db().execute('DELETE FROM collections WHERE id=? AND user_id=?',(cid,u['id']))
            elif action=='rename':
                name=d.get('name')
                if not isinstance(name,str) or not 1<=len(name.strip())<=80: return fail('Invalid collection name')
                db().execute('UPDATE IGNORE collections SET name=? WHERE id=? AND user_id=?',(name.strip(),cid,u['id']))
            elif action in ('add','remove','cover'):
                ids=d.get('posts',[])
                if not isinstance(ids,list) or not 1<=len(ids)<=100 or any(type(pid)!=int for pid in ids): return fail('Invalid posts')
                for pid in ids:
                    if action=='remove':
                        db().execute('DELETE FROM collection_items WHERE collection_id=? AND post_id=?',(cid,pid))
                        db().execute('UPDATE collections SET cover_post_id=NULL WHERE id=? AND cover_post_id=?',(cid,pid))
                    else:
                        p=visible(pid,u)
                        if not p or p['status']!='Visible' or not db().execute("SELECT post_id FROM social_reactions WHERE user_id=? AND post_id=? AND kind='save'",(u['id'],pid)).fetchone(): return fail('Save the post first',403)
                        db().execute('INSERT IGNORE INTO collection_items(collection_id,post_id) VALUES(?,?)',(cid,pid))
                        if action=='cover': db().execute('UPDATE collections SET cover_post_id=? WHERE id=?',(pid,cid))
            else: return fail('Invalid action')
        db().commit(); return jsonify(ok=True)
    @app.post('/api/social/posts')
    @auth
    def publish(u):
        if u['role'] not in ('Public','Chaiwala') or (u['role']=='Chaiwala' and not db().execute("SELECT id FROM users WHERE id=? AND verification='Approved'",(u['id'],)).fetchone()): return fail('Posting requires a Public or verified Chaiwala account. Admin accounts cannot publish posts.',403)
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
            pid=db().execute('INSERT INTO social_posts(author_id,kind,caption,media,status) VALUES(?,?,?,?,?)',(u['id'],kind,caption,filename,'Visible')).lastrowid
            db().commit()
            # A notification failure must not roll back an already published post.
            try:
                db().execute('INSERT INTO social_activity(recipient,actor,kind,post_id,body) VALUES(?,?,?,?,?)',(u['id'],u['id'],'published',pid,kind+' published successfully')); db().commit()
            except Exception:
                app.logger.exception('Publish notification failed for post %s',pid)
        except Exception:
            (uploads/filename).unlink(missing_ok=True); raise
        return jsonify(ok=True,status="Visible",id=pid),201
    @app.get('/api/social/avatar/<int:pid>')
    @auth
    def post_avatar(u,pid):
        p=visible(pid,u)
        if not p: return fail('Not found',404)
        row=db().execute('SELECT photo FROM profile_avatars WHERE user_id=?',(p['author_id'],)).fetchone()
        if not row: return fail('Not found',404)
        return app.response_class(bytes(row['photo']),mimetype='image/jpeg',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
    @app.get('/api/social/media/<int:pid>')
    @auth
    def media(u,pid):
        p=visible(pid,u)
        if not p: return fail('Not found',404)
        if p['kind']=='Sip' and p['status']=='Visible' and p['author_id']!=u['id'] and request.method=='GET':
            db().execute('INSERT IGNORE INTO business_views VALUES(?,?,CURDATE())',(pid,u['id'])); db().commit()
        r=send_from_directory(uploads,p['media'],conditional=True); r.headers['Cache-Control']='private, no-store'; r.headers['X-Content-Type-Options']='nosniff'; return r
    @app.get('/api/social/comments/avatar/<int:cid>')
    @auth
    def comment_avatar(u,cid):
        c=db().execute('SELECT post_id,user_id FROM social_comments WHERE id=?',(cid,)).fetchone()
        if not c or not visible(c['post_id'],u): return fail('Not found',404)
        if db().execute('SELECT user_id FROM public_blocks WHERE (user_id=? AND target_id=?) OR (user_id=? AND target_id=?)',(u['id'],c['user_id'],c['user_id'],u['id'])).fetchone(): return fail('Not found',404)
        row=db().execute("SELECT av.photo FROM profile_avatars av JOIN users a ON a.id=av.user_id WHERE av.user_id=? AND a.status='Active'",(c['user_id'],)).fetchone()
        if not row: return fail('Not found',404)
        from flask import Response
        return Response(row['photo'],mimetype='image/jpeg',headers={'Cache-Control':'private, no-store'})
    @app.route('/api/social/posts/<int:pid>/comments',methods=['GET','POST'])
    @auth
    def comment_thread(u,pid):
        p=visible(pid,u)
        if not p or p['status']!='Visible': return fail('Not found',404)
        uid=u['id']
        if request.method=='GET':
            rows=db().execute("SELECT c.*, a.role, CONCAT('@',COALESCE(cp.username,'member')) AS name,c.user_id=? AS mine,c.user_id=? AS author, (SELECT COUNT(*) FROM comment_cheers k WHERE k.comment_id=c.id) AS cheers, EXISTS(SELECT 1 FROM comment_cheers k WHERE k.comment_id=c.id AND k.user_id=?) AS liked, CASE WHEN a.role='Chaiwala' THEN CONCAT('/api/business/images/',a.id,'/logo') WHEN av.user_id IS NOT NULL THEN CONCAT('/api/social/comments/avatar/',c.id) ELSE NULL END AS avatar FROM social_comments c JOIN users a ON a.id=c.user_id LEFT JOIN public_profiles cp ON cp.user_id=a.id LEFT JOIN profile_avatars av ON av.user_id=a.id WHERE c.post_id=? AND c.moderation_status='Visible' AND a.status='Active' AND NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=c.user_id) OR (b.target_id=? AND b.user_id=c.user_id)) ORDER BY c.pinned DESC,c.id ASC LIMIT 500",(uid,p['author_id'],uid,pid,uid,uid)).fetchall()
            return jsonify(comments=rows,can_pin=uid==p['author_id'])
        d=request.get_json(silent=True) or {}; action=d.get('action'); body=d.get('body'); cid=d.get('id')
        if action in ('create','edit') and (not isinstance(body,str) or not 1<=len(body.strip())<=500): return fail('Invalid comment')
        def target(cid):
            if type(cid) is not int: return None
            return db().execute("SELECT c.* FROM social_comments c JOIN users a ON a.id=c.user_id WHERE c.id=? AND c.post_id=? AND c.moderation_status='Visible' AND a.status='Active' AND NOT EXISTS(SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=c.user_id) OR (b.target_id=? AND b.user_id=c.user_id))",(cid,pid,uid,uid)).fetchone()
        if action=='create':
            if not can_comment(p,u): return fail('Comments restricted',403)
            parent=d.get('parent_id'); parent_row=target(parent) if parent is not None else None
            if parent is not None and not parent_row: return fail('Reply unavailable',404)
            cur=db().execute('INSERT INTO social_comments(user_id,post_id,body,parent_id) VALUES(?,?,?,?)',(uid,pid,body.strip(),parent))
            cid=cur.lastrowid; recipients={p['author_id']:'comment'}
            if parent_row: recipients[parent_row['user_id']]='reply'
            for name in set(re.findall(r'(?<![\w@])@([a-zA-Z0-9._]{3,30})',body)):
                person=db().execute("SELECT a.id,a.role FROM users a JOIN public_profiles pp ON pp.user_id=a.id WHERE LOWER(pp.username)=? AND a.status='Active'",(name.lower(),)).fetchone()
                if person and visible(pid,person): recipients.setdefault(person['id'],'mention')
            for recipient,kind in recipients.items(): notify(recipient,uid,kind,pid,body.strip(),cid)
        else:
            c=target(cid)
            if not c: return fail('Not found',404)
            if action in ('edit','delete'):
                if c['user_id']!=uid: return fail('Forbidden',403)
                if action=='edit': db().execute('UPDATE social_comments SET body=? WHERE id=?',(body.strip(),cid))
                else: db().execute('DELETE FROM social_comments WHERE id=?',(cid,))
            elif action=='cheer':
                enabled=d.get('enabled')
                if type(enabled) is not bool: return fail('Invalid reaction')
                if enabled:
                    cur=db().execute('INSERT IGNORE INTO comment_cheers(comment_id,user_id) VALUES(?,?)',(cid,uid))
                    if cur.rowcount: notify(c['user_id'],uid,'comment_cheer',pid,'',cid)
                else: db().execute('DELETE FROM comment_cheers WHERE comment_id=? AND user_id=?',(cid,uid))
            elif action=='pin':
                if uid!=p['author_id']: return fail('Forbidden',403)
                if type(d.get('enabled')) is not bool or c['parent_id'] is not None: return fail('Invalid pin')
                db().execute('UPDATE social_comments SET pinned=? WHERE id=?',(d['enabled'],cid))
            else: return fail('Invalid action')
        db().commit(); return jsonify(ok=True)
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
        elif action=='edit':
            if p['author_id']!=u['id']: return fail('Forbidden',403)
            caption=d.get('caption')
            if not isinstance(caption,str) or len(caption)>2000: return fail('Invalid caption')
            db().execute('UPDATE social_posts SET caption=? WHERE id=?',(caption.strip(),pid))
        elif action=='hide':
            db().execute('INSERT IGNORE INTO social_hidden VALUES(?,?)',(u['id'],pid))
        elif action=='delete':
            if p['author_id']!=u['id']: return fail('Forbidden',403)
            db().execute('DELETE FROM social_posts WHERE id=?',(pid,)); db().commit(); 
            try: (uploads/p['media']).unlink(missing_ok=True)
            except OSError: app.logger.exception('Media cleanup failed for post %s',pid)
            return jsonify(ok=True)
        elif p['status']!='Visible': return fail('Post awaiting moderation',403)
        elif action in ('cheer','save'):
            if not isinstance(d.get('enabled'),bool): return fail('Invalid enabled value')
            if d.get('enabled') is True:
                exists=db().execute('SELECT post_id FROM social_reactions WHERE user_id=? AND post_id=? AND kind=?',(u['id'],pid,action)).fetchone()
                db().execute('INSERT IGNORE INTO social_reactions VALUES(?,?,?)',(u['id'],pid,action))
                if action=='cheer' and not exists: notify(p['author_id'],u['id'],'cheer',pid)
            else:
                db().execute('DELETE FROM social_reactions WHERE user_id=? AND post_id=? AND kind=?',(u['id'],pid,action))
                if action=='save':
                    db().execute('DELETE i FROM collection_items i JOIN collections c ON c.id=i.collection_id WHERE c.user_id=? AND i.post_id=?',(u['id'],pid))
                    db().execute('UPDATE collections SET cover_post_id=NULL WHERE user_id=? AND cover_post_id=?',(u['id'],pid))
        elif action=='comment':
            if not can_comment(p,u): return fail('Comments restricted',403)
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
            if db().execute("SELECT u.id FROM users u WHERE u.id=? AND u.role='Public' AND NOT EXISTS (SELECT 1 FROM public_profiles p WHERE p.user_id=u.id AND p.private=0)",(target,)).fetchone() and not db().execute('SELECT 1 FROM social_follows WHERE user_id=? AND target_id=?',(u['id'],target)).fetchone():
                inserted=db().execute('INSERT IGNORE INTO follow_requests VALUES(?,?)',(u['id'],target)).rowcount
                if inserted: notify(target,u['id'],'follow_request')
                db().commit(); return jsonify(ok=True,pending=True)
            exists=db().execute('SELECT target_id FROM social_follows WHERE user_id=? AND target_id=?',(u['id'],target)).fetchone()
            db().execute('INSERT IGNORE INTO social_follows VALUES(?,?)',(u['id'],target))
            if not exists: notify(target,u['id'],'follow')
        else:
            db().execute('DELETE FROM follow_requests WHERE user_id=? AND target_id=?',(u['id'],target))
            db().execute('DELETE FROM social_follows WHERE user_id=? AND target_id=?',(u['id'],target))
        db().commit(); return jsonify(ok=True)
    @app.post('/api/social/requests/<int:actor>')
    @auth
    def decide_request(u,actor):
        action=(request.get_json(silent=True) or {}).get('action')
        if action not in ('accept','reject'): return fail('Invalid action')
        if not db().execute('SELECT 1 FROM follow_requests WHERE user_id=? AND target_id=? FOR UPDATE',(actor,u['id'])).fetchone(): return fail('Request unavailable',404)
        if action=='accept':
            if db().execute('SELECT 1 FROM public_blocks WHERE (user_id=? AND target_id=?) OR (user_id=? AND target_id=?)',(actor,u['id'],u['id'],actor)).fetchone(): return fail('Account unavailable',403)
            db().execute('INSERT IGNORE INTO social_follows VALUES(?,?)',(actor,u['id']))
            notify(actor,u['id'],'follow_accepted')
        db().execute('DELETE FROM follow_requests WHERE user_id=? AND target_id=?',(actor,u['id']))
        db().execute("DELETE FROM social_activity WHERE recipient=? AND actor=? AND kind='follow_request'",(u['id'],actor))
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
