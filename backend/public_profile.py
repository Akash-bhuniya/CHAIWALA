from flask import request,jsonify,Response
from PIL import Image,ImageOps
from io import BytesIO
from uuid import uuid4
import warnings
from werkzeug.security import check_password_hash,generate_password_hash
import re

def install_profile(app,db,current,fail):
    # Discovery is opt-in through the existing public-profile setting.
    people_where = "u.role='Public' AND u.status='Active' AND u.id!=? AND NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=u.id) OR (b.target_id=? AND b.user_id=u.id))"
    @app.get('/api/profile/people')
    def people():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        uid=u['id']; q=request.args.get('q','').strip().lstrip('@')[:100]
        following_only=request.args.get("filter")=="following"
        rows=db().execute("SELECT u.id,u.name,p.username,p.private,CASE WHEN p.private=0 THEN p.bio ELSE '' END AS bio,a.version, EXISTS(SELECT 1 FROM follow_requests fr WHERE fr.user_id=? AND fr.target_id=u.id) AS pending, EXISTS(SELECT 1 FROM social_follows f WHERE f.user_id=? AND f.target_id=u.id) AS following, (SELECT COUNT(*) FROM social_follows f WHERE f.target_id=u.id) AS followers FROM users u JOIN public_profiles p ON p.user_id=u.id LEFT JOIN profile_avatars a ON a.user_id=u.id WHERE "+people_where+" AND NOT EXISTS (SELECT 1 FROM profile_setup_pending sp WHERE sp.user_id=u.id) "+(" AND EXISTS (SELECT 1 FROM social_follows sf WHERE sf.user_id=? AND sf.target_id=u.id) " if following_only else "")+" AND (LOCATE(LOWER(?),LOWER(p.username))>0 OR LOCATE(LOWER(?),LOWER(u.name))>0 OR ?='') ORDER BY "+("u.id DESC" if request.args.get("filter")=="new" else "following ASC,u.id DESC")+" LIMIT 50",(uid,uid,uid,uid,uid)+((uid,) if following_only else ())+(q,q,q)).fetchall()
        for row in rows:
            version=row.pop("version",None)
            row["avatar"]=f"/api/profile/people/{row['id']}/avatar?v={version}" if version else None
        return jsonify(people=rows)
    @app.get('/api/profile/people/<int:target>/avatar')
    def people_avatar(target):
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        uid=u['id']
        row=db().execute("SELECT a.photo FROM users u JOIN public_profiles p ON p.user_id=u.id JOIN profile_avatars a ON a.user_id=u.id WHERE "+people_where+" AND u.id=?",(uid,uid,uid,target)).fetchone()
        if not row: return fail('Not found',404)
        return Response(bytes(row['photo']),mimetype='image/jpeg',headers={'Cache-Control':'private, no-store'})

    @app.get('/api/profile/member/<username>')
    def member(username):
        u=current()
        if not u or u['role']!='Public' or u.get('setup_pending'): return fail('Forbidden',403)
        uid=u['id']; c=db()
        row=c.execute("SELECT u.id,u.name,p.username,p.bio,p.private,a.version, EXISTS(SELECT 1 FROM social_follows f WHERE f.user_id=? AND f.target_id=u.id) AS following, EXISTS(SELECT 1 FROM follow_requests f WHERE f.user_id=? AND f.target_id=u.id) AS pending, EXISTS(SELECT 1 FROM muted_accounts m WHERE m.user_id=? AND m.target_id=u.id) AS muted FROM users u JOIN public_profiles p ON p.user_id=u.id LEFT JOIN profile_avatars a ON a.user_id=u.id WHERE "+people_where+" AND p.username=? AND NOT EXISTS (SELECT 1 FROM profile_setup_pending sp WHERE sp.user_id=u.id)",(uid,uid,uid,uid,uid,uid,username.lower())).fetchone()
        if not row: return fail('Account unavailable',404)
        target=row['id']; allowed=not row['private'] or bool(row['following']); version=row.pop('version',None)
        row['avatar']=f'/api/profile/people/{target}/avatar?v={version}' if version else None
        row['allowed']=allowed
        if not allowed: row['bio']=''
        posts=c.execute("SELECT id,kind,caption,CONCAT('/api/social/media/',id) AS media FROM social_posts WHERE author_id=? AND status='Visible' ORDER BY id DESC LIMIT 100",(target,)).fetchall() if allowed else []
        counts={}
        for key,col in [('followers','target_id'),('following','user_id')]:
            counts[key]=c.execute('SELECT COUNT(*) AS n FROM social_follows WHERE '+col+'=?',(target,)).fetchone()['n']
        counts['posts']=c.execute("SELECT COUNT(*) AS n FROM social_posts WHERE author_id=? AND status='Visible'",(target,)).fetchone()['n']
        members=[]
        direction=request.args.get('list')
        if allowed and direction in ('followers','following'):
            join_col,where_col=('user_id','target_id') if direction=='followers' else ('target_id','user_id')
            members=c.execute("SELECT u.id,u.name,p.username FROM social_follows f JOIN users u ON u.id=f."+join_col+" JOIN public_profiles p ON p.user_id=u.id WHERE f."+where_col+"=? AND u.status='Active' AND u.role='Public' AND NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=u.id) OR (b.target_id=? AND b.user_id=u.id)) ORDER BY u.id DESC LIMIT 100",(target,uid,uid)).fetchall()
        return jsonify(profile=row,counts=counts,posts=posts,members=members)

    @app.get('/api/profile/username-availability')
    def username_availability():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        username=request.args.get('username','').lower()
        if not re.fullmatch(r'[a-z0-9._]{3,30}',username): return fail('Invalid username')
        taken=db().execute('SELECT user_id FROM public_profiles WHERE LOWER(username)=? AND user_id!=?',(username,u['id'])).fetchone()
        return jsonify(username=username,available=not bool(taken))

    @app.route('/api/profile',methods=['GET','POST'])
    def profile():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        uid=u['id']
        if request.method=='POST':
            d=request.get_json(silent=True) or {}
            name=d.get('name'); bio=d.get('bio',''); username=d.get('username',''); private=d.get('private',True)
            if not isinstance(name,str) or not 1<=len(name.strip())<=100 or not isinstance(bio,str) or len(bio)>160 or not isinstance(username,str) or not re.fullmatch(r'[a-z0-9._]{3,30}',username.lower()) or type(private)!=bool: return fail('Invalid profile details')
            username=username.lower()
            if db().execute('SELECT user_id FROM public_profiles WHERE LOWER(username)=? AND user_id!=?',(username,uid)).fetchone(): return fail('Username already taken',409)
            from mysql.connector import IntegrityError
            try:
                db().execute('UPDATE public_profiles SET username=?,bio=?,private=? WHERE user_id=?',(username,bio,private,uid))
            except IntegrityError: return fail('Username already taken',409)
            db().execute('UPDATE users SET name=? WHERE id=?',(name.strip(),uid)); db().execute('DELETE FROM profile_setup_pending WHERE user_id=?',(uid,)); db().commit()
        row=db().execute('SELECT u.name,u.email,p.username,p.bio,COALESCE(p.private,1) AS private FROM users u LEFT JOIN public_profiles p ON p.user_id=u.id WHERE u.id=?',(uid,)).fetchone()
        avatar=db().execute("SELECT version FROM profile_avatars WHERE user_id=?",(uid,)).fetchone()
        row["avatar"]= "/api/profile/avatar?v="+avatar["version"] if avatar else None
        counts={k:db().execute(q,(uid,)).fetchone()['n'] for k,q in {'moments':"SELECT COUNT(*) n FROM social_posts WHERE author_id=? AND kind='Moment'",'sips':"SELECT COUNT(*) n FROM social_posts WHERE author_id=? AND kind='Sip'",'followers':'SELECT COUNT(*) n FROM social_follows WHERE target_id=?','following':'SELECT COUNT(*) n FROM social_follows WHERE user_id=?','cheers':"SELECT COUNT(*) n FROM social_reactions r JOIN social_posts p ON p.id=r.post_id WHERE p.author_id=? AND r.kind='cheer'"}.items()}
        return jsonify(profile=row,counts=counts)
    @app.post('/api/profile/password')
    def password():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        d=request.get_json(silent=True) or {}; old=d.get('old'); new=d.get('new')
        if not isinstance(old,str) or len(old)>128 or not isinstance(new,str) or not 12<=len(new)<=128: return fail('Invalid password')
        row=db().execute('SELECT password FROM users WHERE id=?',(u['id'],)).fetchone()
        if not check_password_hash(row['password'],old): return fail('Incorrect current password',403)
        db().execute('UPDATE users SET password=? WHERE id=?',(generate_password_hash(new),u['id'])); db().commit(); return jsonify(ok=True)

    @app.route('/api/profile/avatar',methods=['GET','POST','DELETE'])
    def avatar():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        uid=u['id']
        if request.method=='GET':
            row=db().execute('SELECT photo FROM profile_avatars WHERE user_id=?',(uid,)).fetchone()
            if not row: return fail('Not found',404)
            return Response(bytes(row['photo']),mimetype='image/jpeg',headers={'Cache-Control':'private, no-store','Cross-Origin-Resource-Policy':'same-origin'})
        if request.method=='DELETE':
            db().execute('DELETE FROM profile_avatars WHERE user_id=?',(uid,)); db().commit(); return jsonify(avatar=None)
        f=request.files.get('photo')
        if not f: return fail('Select a photo')
        raw=f.stream.read(15*1024*1024+1)
        if len(raw)>15*1024*1024: return fail('Photo must be under 15 MB',413)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error',Image.DecompressionBombWarning)
                with Image.open(BytesIO(raw)) as im:
                    if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>16000000: return fail('Invalid or oversized photo')
                    im=ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(512,512))
                    out=BytesIO(); im.save(out,format='JPEG',quality=88)
        except (OSError,ValueError,Image.DecompressionBombError,Image.DecompressionBombWarning): return fail('Invalid photo')
        version=uuid4().hex
        db().execute('INSERT INTO profile_avatars(user_id,photo,version) VALUES(?,?,?) ON DUPLICATE KEY UPDATE photo=VALUES(photo),version=VALUES(version)',(uid,out.getvalue(),version)); db().commit()
        return jsonify(avatar='/api/profile/avatar?v='+version)

    @app.route('/api/profile/preferences',methods=['GET','POST'])
    def preferences():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        if request.method=='POST':
            d=request.get_json(silent=True)
            if not isinstance(d,dict) or any(type(d.get(k)) is not bool for k in ('announcements','following_only')): return fail('Invalid preferences')
            db().execute('INSERT INTO public_preferences VALUES(?,?,?) ON DUPLICATE KEY UPDATE announcements=VALUES(announcements),following_only=VALUES(following_only)',(u['id'],d['announcements'],d['following_only'])); db().commit()
        return jsonify(db().execute('SELECT announcements,following_only FROM public_preferences WHERE user_id=?',(u['id'],)).fetchone() or dict(announcements=True,following_only=False))
    @app.route('/api/profile/blocks',methods=['GET','POST'])
    def blocks():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        uid=u['id']
        if request.method=='POST':
            d=request.get_json(silent=True)
            if not isinstance(d,dict) or type(d.get('enabled')) is not bool or not isinstance(d.get('username'),str): return fail('Invalid account')
            row=db().execute("SELECT u.id FROM users u JOIN public_profiles p ON p.user_id=u.id WHERE p.username=? AND u.id!=? AND u.role='Public'",(d['username'].strip().lstrip('@'),uid)).fetchone()
            if not row: return fail('Account not found',404)
            target=row['id']
            if d['enabled']:
                db().execute('INSERT IGNORE INTO public_blocks VALUES(?,?)',(uid,target))
                db().execute('DELETE FROM social_follows WHERE (user_id=? AND target_id=?) OR (user_id=? AND target_id=?)',(uid,target,target,uid))
                db().execute('DELETE FROM follow_requests WHERE (user_id=? AND target_id=?) OR (user_id=? AND target_id=?)',(uid,target,target,uid))
            else: db().execute('DELETE FROM public_blocks WHERE user_id=? AND target_id=?',(uid,target))
            db().commit()
        return jsonify(records=db().execute('SELECT p.username FROM public_blocks b JOIN public_profiles p ON p.user_id=b.target_id WHERE b.user_id=?',(uid,)).fetchall())
    @app.post('/api/profile/privacy')
    def privacy():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        d=request.get_json(silent=True)
        if not isinstance(d,dict) or type(d.get('private')) is not bool: return fail('Invalid preference')
        if not db().execute('SELECT user_id FROM public_profiles WHERE user_id=?',(u['id'],)).fetchone(): return fail('Set a username in Edit Profile first')
        db().execute('UPDATE public_profiles SET private=? WHERE user_id=?',(d['private'],u['id'])); db().commit(); return jsonify(ok=True)

    @app.route('/api/profile/settings',methods=['GET','POST'])
    def essential_settings():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        uid=u['id']; keys=('cheer','comment','reply','follow','follow_request','follow_accepted')
        if request.method=='POST':
            d=request.get_json(silent=True) or {}
            if any(k not in (*keys,'comments') for k in d) or any(type(d[k]) is not bool for k in keys if k in d) or ('comments' in d and d['comments'] not in ('everyone','followers','nobody')): return fail('Invalid preference')
            db().execute('INSERT IGNORE INTO settings_preferences(user_id) VALUES(?)',(uid,))
            for k,v in d.items(): db().execute('UPDATE settings_preferences SET '+k+'=? WHERE user_id=?',(v,uid))
            db().commit()
        return jsonify(db().execute('SELECT * FROM settings_preferences WHERE user_id=?',(uid,)).fetchone() or dict(comments='everyone',**{k:True for k in keys}))
    @app.route('/api/profile/hidden',methods=['GET','POST'])
    def hidden_posts():
        u=current()
        if not u: return fail('Forbidden',403)
        if request.method=='POST':
            pid=(request.get_json(silent=True) or {}).get('id')
            if type(pid) is not int: return fail('Invalid post')
            db().execute('DELETE FROM social_hidden WHERE user_id=? AND post_id=?',(u['id'],pid)); db().commit()
        return jsonify(records=db().execute('SELECT h.post_id AS id FROM social_hidden h WHERE h.user_id=?',(u['id'],)).fetchall())
    @app.route('/api/profile/mutes',methods=['GET','POST'])
    def mutes():
        u=current()
        if not u: return fail('Forbidden',403)
        uid=u['id']
        if request.method=='POST':
            d=request.get_json(silent=True) or {}; name=d.get('username'); enabled=d.get('enabled')
            if not isinstance(name,str) or type(enabled) is not bool: return fail('Invalid input')
            row=db().execute('SELECT user_id FROM public_profiles WHERE username=?',(name.strip().lstrip('@'),)).fetchone()
            if not row or row['user_id']==uid: return fail('Invalid account')
            db().execute('INSERT IGNORE INTO muted_accounts VALUES(?,?)' if enabled else 'DELETE FROM muted_accounts WHERE user_id=? AND target_id=?',(uid,row['user_id'])); db().commit()
        return jsonify(records=db().execute('SELECT p.username FROM muted_accounts m JOIN public_profiles p ON p.user_id=m.target_id WHERE m.user_id=?',(uid,)).fetchall())
