import json
from flask import jsonify, request

OPEN = ('Pending', 'Under review')
REQUIRED = ('cover', 'identity', 'address')

def install_verification(app, db, current, fail):
    def admin():
        u = current()
        return u if u and u['role'] == 'Admin' else None

    def shop(c, uid):
        row = c.execute("SELECT payload FROM business_data WHERE user_id=? AND section='shop'", (uid,)).fetchone()
        raw = row['payload'] if row else {}
        return raw if isinstance(raw, dict) else json.loads(raw or '{}')

    def checks(c, uid, details):
        slots = {r['slot'] for r in c.execute('SELECT slot FROM business_images WHERE user_id=?', (uid,)).fetchall()}
        return dict(cover='cover' in slots, identity='private-id' in slots, address=bool(str(details.get('location') or '').strip()), registration='private-registration' in slots)

    @app.get('/api/admin/verification')
    def verification_queue():
        if not admin(): return fail('Forbidden', 403)
        c = db()
        rows = c.execute("SELECT r.id,r.user_id,r.status,r.created_at,u.name,u.status AS account_status,d.reason,b.payload FROM business_requests r JOIN users u ON u.id=r.user_id LEFT JOIN verification_decisions d ON d.request_id=r.id LEFT JOIN business_data b ON b.user_id=u.id AND b.section='shop' WHERE r.kind='verification' AND u.role='Chaiwala' ORDER BY r.id DESC").fetchall()
        for r in rows:
            raw = r.pop('payload') or '{}'
            s = raw if isinstance(raw, dict) else json.loads(raw)
            r['shop'] = {k:s.get(k,'') for k in ('name','owner','location','type')}
        return jsonify(records=rows)

    @app.get('/api/admin/verification/<int:rid>')
    def verification_detail(rid):
        if not admin(): return fail('Forbidden',403)
        c=db(); r=c.execute("SELECT r.*,u.name,u.status AS account_status FROM business_requests r JOIN users u ON u.id=r.user_id WHERE r.id=? AND r.kind='verification' AND u.role='Chaiwala'",(rid,)).fetchone()
        if not r: return fail('Application not found',404)
        s=shop(c,r['user_id']); r['shop']={k:s.get(k,'') for k in ('name','owner','location','type','phone')}
        r['checks']=checks(c,r['user_id'],s)
        r['history']=c.execute("SELECT r.id,r.status,r.created_at,d.reason FROM business_requests r LEFT JOIN verification_decisions d ON d.request_id=r.id WHERE r.user_id=? AND r.kind='verification' ORDER BY r.id DESC",(r['user_id'],)).fetchall()
        r['reviewed']=[x['document'] for x in c.execute('SELECT document FROM verification_review WHERE request_id=? AND admin_id=?',(rid,admin()['id'])).fetchall()]
        r['latest']=bool(r['history'] and r['history'][0]['id']==rid)
        return jsonify(record=r)

    @app.post('/api/admin/verification/<int:rid>')
    def verification_action(rid):
        u=admin()
        if not u: return fail('Forbidden',403)
        d=request.get_json(); action=d.get('action'); reason=d.get('reason','')
        if action not in ('Save review','Under review','Approved','Rejected','Changes requested'): return fail('Invalid action')
        if not isinstance(reason,str) or len(reason)>1000: return fail('Invalid review notes')
        if action in ('Rejected','Changes requested') and not reason.strip(): return fail('Reason required')
        c=db(); ref=c.execute("SELECT user_id FROM business_requests WHERE id=? AND kind='verification'",(rid,)).fetchone()
        if not ref: return fail('Application not found',404)
        uid=ref['user_id']; account=c.execute('SELECT role,status,verification FROM users WHERE id=? FOR UPDATE',(uid,)).fetchone()
        r=c.execute("SELECT id,status FROM business_requests WHERE user_id=? AND kind='verification' ORDER BY id DESC LIMIT 1 FOR UPDATE",(uid,)).fetchone()
        if not account or account['role']!='Chaiwala' or account['status']!='Active' or account['verification']=='Approved' or not r or r['id']!=rid or r['status'] not in OPEN: return fail('Application no longer reviewable',409)
        if action=='Save review':
            reviewed=d.get('reviewed'); available=checks(c,uid,shop(c,uid))
            if not isinstance(reviewed,list) or any(not isinstance(k,str) or not available.get(k) for k in reviewed): return fail('Invalid document review')
            c.execute('DELETE FROM verification_review WHERE request_id=? AND admin_id=?',(rid,u['id']))
            for k in set(reviewed): c.execute('INSERT INTO verification_review VALUES(?,?,?)',(rid,k,u['id']))
            c.commit(); return jsonify(ok=True)
        if action=='Under review' and r['status']!='Pending': return fail('Already under review',409)
        if action=='Approved':
            s=shop(c,uid); available=checks(c,uid,s); reviewed=[x['document'] for x in c.execute('SELECT document FROM verification_review WHERE request_id=? AND admin_id=?',(rid,u['id'])).fetchall()]
            if not all(str(s.get(k) or '').strip() for k in ('name','owner','phone','type','location')) or not all(available[k] for k in REQUIRED): return fail('Required business details or documents missing',409)
            if not isinstance(reviewed,list) or not all(k in reviewed for k in REQUIRED): return fail('Confirm review of all required documents')
        c.execute('UPDATE business_requests SET status=? WHERE id=?',(action,rid))
        if action!='Under review':
            c.execute('INSERT INTO verification_decisions VALUES(?,?,?)',(rid,u['id'],reason.strip() or 'Manual review confirmed'))
            c.execute('UPDATE users SET verification=? WHERE id=?',(action,uid))
        c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'Verification {rid}: {action}'))
        c.commit(); return jsonify(ok=True)
