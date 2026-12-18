import json
from flask import request,jsonify,session

def install_onboarding(app,db,current,fail):
    def state(uid):
        c=db(); u=c.execute('SELECT status,verification FROM users WHERE id=?',(uid,)).fetchone()
        shop=c.execute("SELECT payload FROM business_data WHERE user_id=? AND section='shop'",(uid,)).fetchone()
        details=json.loads(shop['payload']) if shop else {}
        r=c.execute("SELECT r.id,r.status,r.details,d.reason FROM business_requests r LEFT JOIN verification_decisions d ON d.request_id=r.id WHERE r.user_id=? AND r.kind='verification' ORDER BY r.id DESC LIMIT 1",(uid,)).fetchone()
        welcome=c.execute('SELECT user_id FROM business_welcome WHERE user_id=?',(uid,)).fetchone()
        s='SUSPENDED' if u['status']!='Active' else 'VERIFIED' if u['verification']=='Approved' else 'REJECTED' if u['verification'] in ('Rejected','Changes requested') else 'PENDING' if r and r['status']=='Pending' else 'INCOMPLETE' if details.get('name') else 'NOT_REGISTERED'
        return dict(state=s,shop=details,application=r,welcome=bool(welcome),id=uid)
    @app.before_request
    def gate():
        if not request.path.startswith('/api/') or not session.get('uid'): return
        p=request.path
        u=db().execute('SELECT id,role,status,verification FROM users WHERE id=?',(session['uid'],)).fetchone()
        if not u or u['role']!='Chaiwala': return
        if u['status']=='Active' and u['verification']=='Approved': return
        if p in ('/api/logout','/api/me','/api/business/onboarding','/api/operations/support'): return
        if u['status']=='Active' and p=='/api/business/images/cover' and request.method=='POST' and state(u['id'])['state'] in ('INCOMPLETE','REJECTED'): return
        if u['status']=='Active' and p==f"/api/business/images/{u['id']}/cover" and request.method=='GET': return
        if p.startswith('/api/business/') or p.startswith('/api/social/') or p.startswith('/api/profile/') or p.startswith('/api/operations/'):
            return fail('Business verification required',403)
    @app.route('/api/business/onboarding',methods=['GET','POST'])
    def onboarding():
        u=db().execute("SELECT id FROM users WHERE id=? AND role='Chaiwala'",(session.get('uid'),)).fetchone()
        if not u: return fail('Forbidden',403)
        uid=u['id']; c=db()
        if request.method=='GET': return jsonify(state(uid))
        c.execute('SELECT id FROM users WHERE id=? FOR UPDATE',(uid,)); s=state(uid); d=request.get_json(); action=d.get('action')
        if action=='welcome' and s['state']=='VERIFIED':
            c.execute('INSERT IGNORE INTO business_welcome VALUES(?)',(uid,))
        elif action=='save' and s['state'] in ('NOT_REGISTERED','INCOMPLETE','REJECTED'):
            shop=d.get('shop'); keys=('name','owner','phone','type','location')
            if not isinstance(shop,dict) or any(not isinstance(shop.get(k),str) or not 1<=len(shop[k].strip())<=150 for k in keys): return fail('Complete all business details')
            import re
            if not re.fullmatch(r'\+?[0-9 ]{10,16}',shop['phone']): return fail('Invalid mobile number')
            clean={k:shop[k].strip() for k in keys}; clean.update(description='',hours='',open=False)
            c.execute("INSERT INTO business_data VALUES(?,'shop',?) ON DUPLICATE KEY UPDATE payload=VALUES(payload)",(uid,json.dumps(clean)))
        elif action=='submit' and s['state'] in ('INCOMPLETE','REJECTED'):
            if not all(s['shop'].get(k) for k in ('name','owner','phone','type','location')): return fail('Complete business details')
            if not c.execute("SELECT slot FROM business_images WHERE user_id=? AND slot='cover'",(uid,)).fetchone(): return fail('Upload shop front photo')
            c.execute("INSERT INTO business_requests(user_id,kind,details) VALUES(?,'verification',?)",(uid,'Manual business review requested; identity check required before approval.'))
            c.execute("UPDATE users SET verification='Pending' WHERE id=?",(uid,))
        else: return fail('Action unavailable in current state',409)
        c.commit(); return jsonify(state(uid))
