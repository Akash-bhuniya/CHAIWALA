from flask import request, jsonify, send_from_directory
from functools import wraps
from uuid import uuid4
from PIL import Image

DDL = ["CREATE TABLE IF NOT EXISTS diaries(id BIGINT AUTO_INCREMENT PRIMARY KEY, author_id BIGINT NOT NULL, media VARCHAR(80) NOT NULL, kind VARCHAR(10) NOT NULL, caption VARCHAR(500) NOT NULL DEFAULT '', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, INDEX(author_id,created_at), FOREIGN KEY(author_id) REFERENCES users(id) ON DELETE CASCADE)", "CREATE TABLE IF NOT EXISTS diary_views(diary_id BIGINT NOT NULL, viewer_id BIGINT NOT NULL, viewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(diary_id,viewer_id), FOREIGN KEY(diary_id) REFERENCES diaries(id) ON DELETE CASCADE, FOREIGN KEY(viewer_id) REFERENCES users(id) ON DELETE CASCADE)"]

def install_diaries(app, db, current, fail, root):
    folder=root/'uploads'/'diaries'; folder.mkdir(parents=True,exist_ok=True)
    @app.cli.command('phase2-migrate')
    def migrate():
        for sql in DDL: db().execute(sql)
        db().commit(); print('Phase 2 diary schema ready')
    def auth(fn):
        @wraps(fn)
        def wrapped(*args,**kwargs):
            u=current()
            if not u: return fail('Login required',401)
            if u['role']!='Public' or u.get('setup_pending'): return fail('Public profile required',403)
            return fn(u,*args,**kwargs)
        return wrapped
    visibility="d.moderation_status='Visible' AND d.created_at > CURRENT_TIMESTAMP - INTERVAL 24 HOUR AND a.status='Active' AND a.role='Public' AND (d.author_id=? OR ((p.private=0 OR EXISTS(SELECT 1 FROM social_follows f WHERE f.user_id=? AND f.target_id=d.author_id)) AND NOT EXISTS(SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=d.author_id) OR (b.target_id=? AND b.user_id=d.author_id))))"
    base=' FROM diaries d JOIN users a ON a.id=d.author_id JOIN public_profiles p ON p.user_id=a.id WHERE '+visibility
    def allowed(u,did): return db().execute('SELECT d.*'+base+' AND d.id=?',(u['id'],)*4+(did,)).fetchone()
    @app.route('/api/diaries',methods=['GET','POST'])
    @auth
    def diaries(u):
        uid=u['id']
        if request.method=='GET':
            rows=db().execute('SELECT d.id,d.author_id,d.kind,d.caption,d.created_at,p.username, (SELECT version FROM profile_avatars av WHERE av.user_id=d.author_id) AS avatar_version, EXISTS(SELECT 1 FROM diary_views dv WHERE dv.diary_id=d.id AND dv.viewer_id=?) AS seen'+base+' ORDER BY d.created_at DESC,d.id DESC LIMIT 100',(uid,)*5).fetchall()
            for r in rows:
                r['own']=r['author_id']==uid; r['url']='/api/diaries/'+str(r['id'])+'/media'
                version=r.pop('avatar_version')
                r['avatar']=(('/api/profile/avatar' if r['own'] else '/api/profile/people/'+str(r['author_id'])+'/avatar')+'?v='+str(version)) if version else None
            return jsonify(diaries=rows)
        f=request.files.get('media'); caption=request.form.get('caption','').strip()
        if not f or len(caption)>500: return fail('Invalid media or caption')
        head=f.stream.read(16); f.stream.seek(0,2); size=f.stream.tell(); f.stream.seek(0)
        if head.startswith(b'\xff\xd8\xff'): ext='jpg'
        elif head.startswith(b'\x89PNG\r\n\x1a\n'): ext='png'
        elif head[4:8]==b'ftyp': ext='mp4'
        else: return fail('Use JPEG, PNG or MP4')
        if not 0<size<=(100 if ext=='mp4' else 25)*1024*1024: return fail('Media too large',413)
        if ext!='mp4':
            try:
                with Image.open(f.stream) as im:
                    if im.width*im.height>16000000: return fail('Image too large')
                    im.verify()
                f.stream.seek(0)
            except Exception: return fail('Invalid image')
        name=uuid4().hex+'.'+ext; path=folder/name
        try:
            f.save(path)
            cur=db().execute('INSERT INTO diaries(author_id,media,kind,caption) VALUES(?,?,?,?)',(uid,name,'video' if ext=='mp4' else 'photo',caption)); did=cur.lastrowid; db().commit()
        except Exception:
            path.unlink(missing_ok=True); raise
        return jsonify(id=did),201
    @app.get('/api/diaries/<int:did>/media')
    @auth
    def diary_media(u,did):
        row=allowed(u,did)
        if not row: return fail('Diary unavailable',404)
        return send_from_directory(folder,row['media'],conditional=True)
    @app.route('/api/diaries/<int:did>/<action>',methods=['GET','POST'])
    @auth
    def diary_action(u,did,action):
        row=allowed(u,did)
        if not row: return fail('Diary unavailable',404)
        uid=u['id']; own=row['author_id']==uid
        if action=='view' and request.method=='POST':
            if not own: db().execute('INSERT IGNORE INTO diary_views(diary_id,viewer_id) VALUES(?,?)',(did,uid)); db().commit()
            return jsonify(ok=True)
        if not own: return fail('Forbidden',403)
        if action=='viewers' and request.method=='GET':
            return jsonify(viewers=db().execute('SELECT p.username,v.viewed_at FROM diary_views v JOIN public_profiles p ON p.user_id=v.viewer_id WHERE v.diary_id=? ORDER BY v.viewed_at DESC',(did,)).fetchall())
        if action=='edit' and request.method=='POST':
            data=request.get_json(silent=True)
            caption=data.get('caption') if isinstance(data,dict) else None
            if not isinstance(caption,str) or len(caption)>500: return fail('Invalid caption')
            db().execute('UPDATE diaries SET caption=? WHERE id=? AND author_id=?',(caption.strip(),did,uid)); db().commit(); return jsonify(ok=True)
        if action=='delete' and request.method=='POST':
            db().execute('DELETE FROM diaries WHERE id=? AND author_id=?',(did,uid)); db().commit(); (folder/row['media']).unlink(missing_ok=True); return jsonify(ok=True)
        return fail('Invalid action',405)
