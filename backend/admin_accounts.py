import json
from flask import request, jsonify, Response
from werkzeug.security import check_password_hash


def install_accounts(app, db, current, fail):
    def admin():
        u=current()
        return u if u and u['role']=='Admin' else None
    base=" FROM users u LEFT JOIN public_profiles p ON p.user_id=u.id LEFT JOIN business_data b ON b.user_id=u.id AND b.section='shop' "
    fields="u.id,u.name,u.email,u.role,u.status,u.verification,p.username,b.payload"
    def clean(row):
        raw=row.pop('payload',None)
        shop=json.loads(raw) if isinstance(raw,str) else (raw or {})
        row['shop']={k:shop.get(k,'') for k in ('name','owner','location','type','phone')}
        return row
    @app.get('/api/admin/manage/accounts')
    def admin_accounts_listing():
        if not admin(): return fail('Forbidden',403)
        role=request.args.get('role','Public'); status=request.args.get('status','All'); verification=request.args.get('verification','All')
        if role not in ('Public','Chaiwala') or status not in ('All','Active','Suspended') or verification not in ('All','Approved','Pending','Rejected','Changes requested'): return fail('Invalid filter')
        where=['u.role=?']; args=[role]
        if status!='All': where.append('u.status=?'); args.append(status)
        if verification!='All' and role=='Chaiwala': where.append('u.verification=?'); args.append(verification)
        q=request.args.get('q','').strip()[:100]
        if q:
            where.append("(u.name LIKE ? OR u.email LIKE ? OR p.username LIKE ? OR CAST(u.id AS CHAR) LIKE ? OR JSON_UNQUOTE(JSON_EXTRACT(b.payload,'$.name')) LIKE ?)")
            args.extend(['%'+q+'%']*5)
        clause=' WHERE '+' AND '.join(where)
        order={'new':'u.id DESC','old':'u.id ASC','name':'u.name ASC,u.id ASC'}.get(request.args.get('sort'),'u.id DESC')
        page=max(1,min(100000,request.args.get('page',1,type=int))); c=db()
        total=c.execute('SELECT COUNT(*) n'+base+clause,tuple(args)).fetchone()['n']
        page=min(page,max(1,(total+14)//15))
        rows=c.execute('SELECT '+fields+base+clause+' ORDER BY '+order+' LIMIT 15 OFFSET ?',tuple(args+[(page-1)*15])).fetchall()
        return jsonify(accounts=[clean(r) for r in rows],total=total,page=page)
    @app.get('/api/admin/manage/accounts/<int:uid>')
    def detail(uid):
        if not admin(): return fail('Forbidden',403)
        c=db(); row=c.execute('SELECT '+fields+base+" WHERE u.id=? AND u.role IN ('Public','Chaiwala')",(uid,)).fetchone()
        if not row: return fail('Account not found',404)
        counts={k:c.execute(sql,(uid,)).fetchone()['n'] for k,sql in {'posts':'SELECT COUNT(*) n FROM social_posts WHERE author_id=?','followers':'SELECT COUNT(*) n FROM social_follows WHERE target_id=?','following':'SELECT COUNT(*) n FROM social_follows WHERE user_id=?','reports':'SELECT COUNT(*) n FROM social_reports r JOIN social_posts p ON p.id=r.post_id WHERE p.author_id=?'}.items()}
        history=c.execute('SELECT event,created_at FROM audit_logs WHERE event LIKE ? ORDER BY id DESC LIMIT 50',(f'Account {uid}:%',)).fetchall()
        verification=c.execute("SELECT r.id,r.status,r.created_at,d.reason FROM business_requests r LEFT JOIN verification_decisions d ON d.request_id=r.id WHERE r.user_id=? AND r.kind='verification' ORDER BY r.id DESC LIMIT 50",(uid,)).fetchall()
        posts=c.execute('SELECT id,kind,caption,status,created_at FROM social_posts WHERE author_id=? ORDER BY id DESC LIMIT 30',(uid,)).fetchall()
        reports=c.execute('SELECT r.id,r.post_id,r.reason,r.status FROM social_reports r JOIN social_posts p ON p.id=r.post_id WHERE p.author_id=? ORDER BY r.id DESC LIMIT 30',(uid,)).fetchall()
        reviews=c.execute("SELECT id,title,body,status,created_at FROM operations WHERE kind='reviews' AND target_id=? ORDER BY id DESC LIMIT 30",(uid,)).fetchall() if row['role']=='Chaiwala' else []
        return jsonify(account=clean(row),counts=counts,history=history,verification=verification,posts=posts,reports=reports,reviews=reviews)
    @app.get('/api/admin/manage/accounts/<int:uid>/photo')
    def admin_accounts_photo(uid):
        if not admin(): return fail('Forbidden',403)
        c=db(); row=c.execute("SELECT role FROM users WHERE id=? AND role IN ('Public','Chaiwala')",(uid,)).fetchone()
        if not row: return fail('Not found',404)
        sql="SELECT photo FROM business_images WHERE user_id=? AND slot='cover'" if row['role']=='Chaiwala' else 'SELECT photo FROM profile_avatars WHERE user_id=?'
        p=c.execute(sql,(uid,)).fetchone()
        if not p: return fail('No photo',404)
        data=bytes(p['photo']); mime='image/png' if data.startswith(b'\x89PNG') else 'image/jpeg' if data.startswith(b'\xff\xd8') else 'image/webp' if data[:4]==b'RIFF' and data[8:12]==b'WEBP' else None
        if not mime: return fail('Unsupported image',415)
        return Response(data,mimetype=mime,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    @app.post('/api/admin/manage/accounts/<int:uid>')
    def change(uid):
        u=admin()
        if not u: return fail('Forbidden',403)
        d=request.get_json();
        if not isinstance(d,dict): return fail('Invalid request')
        action=d.get('action'); reason=d.get('reason'); password=d.get('password')
        if action not in ('suspend','restore','revoke','warn','notify','delete') or not isinstance(reason,str) or not 5<=len(reason.strip())<=150: return fail('Provide a valid action and reason (5–150 characters)')
        c=db(); auth=c.execute('SELECT password FROM users WHERE id=?',(u['id'],)).fetchone()
        if not isinstance(password,str) or len(password)>1024 or not check_password_hash(auth['password'],password): return fail('Administrator password incorrect',403)
        row=c.execute("SELECT role,status,verification FROM users WHERE id=? AND role IN ('Public','Chaiwala') FOR UPDATE",(uid,)).fetchone()
        if not row: return fail('Account not found',404)
        if action in ('warn','notify'):
            title='Account warning: '+str(d.get('category','Other'))[:60] if action=='warn' else str(d.get('subject','')).strip()[:150]
            if not title: return fail('Notification title required')
            c.execute("INSERT INTO operations(kind,owner_id,target_id,title,body,status,audience) VALUES('notifications',?,?,?,?, 'Published',?)",(u['id'],uid,title,reason.strip(),row['role']))
        elif action=='delete':
            if d.get('confirm')!='DELETE': return fail('Type DELETE to confirm')
            c.execute('DELETE FROM operations WHERE target_id=? AND kind IN (\'notifications\',\'reviews\')',(uid,))
            c.execute('DELETE FROM users WHERE id=?',(uid,))
        elif action=='revoke':
            if row['role']!='Chaiwala' or row['verification']!='Approved': return fail('Business is not verified',409)
            c.execute("UPDATE users SET verification='Rejected' WHERE id=?",(uid,))
        else:
            status='Suspended' if action=='suspend' else 'Active'
            if row['status']==status: return fail('Account already in requested state',409)
            c.execute('UPDATE users SET status=? WHERE id=?',(status,uid))
            if status=='Suspended': c.execute('UPDATE account_sessions SET revoked=TRUE WHERE user_id=?',(uid,))
        c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'Account {uid}: {action}; {reason.strip()}'))
        c.commit(); return jsonify(ok=True)
