from flask import request,jsonify,Response
from PIL import Image,ImageOps
from io import BytesIO
from uuid import uuid4
import warnings
from werkzeug.security import check_password_hash,generate_password_hash
import re

def install_profile(app,db,current,fail):
    # Discovery is opt-in through the existing public-profile setting.
    people_where = "u.role='Public' AND u.status='Active' AND p.private=0 AND u.id!=? AND NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=u.id) OR (b.target_id=? AND b.user_id=u.id))"
    @app.get('/api/profile/people')
    def people():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        uid=u['id']; q=request.args.get('q','').strip().lstrip('@')[:100]
        rows=db().execute("SELECT u.id,p.username,p.bio,a.version, EXISTS(SELECT 1 FROM social_follows f WHERE f.user_id=? AND f.target_id=u.id) AS following, (SELECT COUNT(*) FROM social_follows f WHERE f.target_id=u.id) AS followers FROM users u JOIN public_profiles p ON p.user_id=u.id LEFT JOIN profile_avatars a ON a.user_id=u.id WHERE "+people_where+" AND (LOCATE(LOWER(?),LOWER(p.username))>0 OR ?='') ORDER BY following ASC,u.id DESC LIMIT 50",(uid,uid,uid,uid,q,q)).fetchall()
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

    @app.route('/api/profile',methods=['GET','POST'])
    def profile():
        u=current()
        if not u or u['role']!='Public': return fail('Forbidden',403)
        uid=u['id']
        if request.method=='POST':
            d=request.get_json(silent=True) or {}
            name=d.get('name'); bio=d.get('bio',''); username=d.get('username',''); private=d.get('private',True)
            if not isinstance(name,str) or not 1<=len(name.strip())<=100 or not isinstance(bio,str) or len(bio)>160 or not isinstance(username,str) or not re.fullmatch(r'[a-zA-Z0-9_]{3,30}',username) or type(private)!=bool: return fail('Invalid profile details')
            username=username.lower()
            if db().execute('SELECT user_id FROM public_profiles WHERE LOWER(username)=? AND user_id!=?',(username,uid)).fetchone(): return fail('Username already taken',409)
            from mysql.connector import IntegrityError
            try:
                db().execute('UPDATE public_profiles SET username=?,bio=?,private=? WHERE user_id=?',(username,bio,private,uid))
            except IntegrityError: return fail('Username already taken',409)
            db().execute('UPDATE users SET name=? WHERE id=?',(name.strip(),uid)); db().commit()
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
