from flask import request, jsonify, Response
from PIL import Image
from io import BytesIO
import re, warnings

def install_extra(app,db,current,fail):
    def owner():
        u=current(); return u if u and u['role']=='Chaiwala' else None
    @app.post('/api/business/images/<slot>')
    def upload(slot):
        u=owner()
        if not u: return fail('Forbidden',403)
        if not re.fullmatch(r'cover|logo|menu-[0-9]{1,16}',slot): return fail('Invalid image slot')
        f=request.files.get('photo')
        if not f: return fail('Select a photo')
        c=db(); c.execute('SELECT id FROM users WHERE id=? FOR UPDATE',(u['id'],))
        if slot=='cover' and c.execute("SELECT id FROM business_requests WHERE user_id=? AND kind='verification' AND status='Pending'",(u['id'],)).fetchone(): return fail('Verification under review',409)
        limit_mb = 25 if slot == "cover" else 15 if slot == "logo" else 20
        raw=f.read(limit_mb*1024*1024+1)
        if len(raw)>limit_mb*1024*1024: return fail(f"Photo exceeds {limit_mb} MB",413)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error',Image.DecompressionBombWarning)
                with Image.open(BytesIO(raw)) as im:
                    if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>16000000: return fail('Invalid image')
                    im.thumbnail((1600,1200)); out=BytesIO(); im.convert('RGB').save(out,'JPEG',quality=85)
        except (OSError,ValueError,Image.DecompressionBombWarning,Image.DecompressionBombError): return fail('Invalid image')
        db().execute('INSERT INTO business_images VALUES(?,?,?) ON DUPLICATE KEY UPDATE photo=VALUES(photo)',(u['id'],slot,out.getvalue())); db().commit(); return jsonify(ok=True)
    @app.get('/api/business/images/<int:uid>/<slot>')
    def photo(uid,slot):
        if not re.fullmatch(r'cover|logo|menu-[0-9]{1,16}',slot): return fail('Not found',404)
        u=current()
        if not u: return fail('Login required',401)
        row=db().execute("SELECT i.photo FROM business_images i JOIN users a ON a.id=i.user_id WHERE i.user_id=? AND (i.slot=? OR (?='logo' AND i.slot='cover')) AND (a.id=? OR ?='Admin' OR (a.status='Active' AND a.verification='Approved')) ORDER BY (i.slot=?) DESC LIMIT 1",(uid,slot,slot,u['id'],u['role'],slot)).fetchone()
        if not row: return fail('Not found',404)
        return Response(row['photo'],mimetype='image/jpeg',headers={'Cache-Control':'private, no-store'})
    @app.get('/api/business/extra')
    def extra():
        u=owner()
        if not u: return fail('Forbidden',403)
        uid=u['id']; c=db(); days=request.args.get('days',7,type=int)
        if days not in (7,30,90): return fail('Invalid period')
        rows=c.execute('SELECT v.day,COUNT(*) n FROM business_views v JOIN social_posts p ON p.id=v.post_id WHERE p.author_id=? AND v.day>=DATE_SUB(CURDATE(), INTERVAL ? DAY) GROUP BY v.day ORDER BY v.day',(uid,days-1)).fetchall()
        return jsonify(id=uid,images=[r['slot'] for r in c.execute('SELECT slot FROM business_images WHERE user_id=?',(uid,)).fetchall()],views=rows,requests=c.execute('SELECT id,kind,details,status,created_at FROM business_requests WHERE user_id=? ORDER BY id DESC LIMIT 100',(uid,)).fetchall())
    @app.post('/api/business/requests')
    def submit():
        u=owner()
        if not u: return fail('Forbidden',403)
        d=request.get_json(); kind=d.get('kind'); details=d.get('details','')
        if kind not in ('verification','boost','featured') or not isinstance(details,str) or not 1<=len(details.strip())<=1000: return fail('Invalid request')
        c=db(); c.execute('SELECT id FROM users WHERE id=? FOR UPDATE',(u['id'],))
        if c.execute("SELECT id FROM business_requests WHERE user_id=? AND kind=? AND status='Pending'",(u['id'],kind)).fetchone(): return fail('Request already pending',409)
        if kind=='verification':
            return fail('Use onboarding verification flow',409)
        c.execute('INSERT INTO business_requests(user_id,kind,details) VALUES(?,?,?)',(u['id'],kind,details.strip())); c.commit(); return jsonify(ok=True),201
    @app.get('/api/admin/business-requests')
    def queue():
        u=current()
        if not u or u['role']!='Admin': return fail('Forbidden',403)
        return jsonify(records=db().execute('SELECT r.*,u.name FROM business_requests r JOIN users u ON u.id=r.user_id ORDER BY r.id DESC LIMIT 100').fetchall())
    @app.post('/api/admin/business-requests/<int:rid>')
    def decide(rid):
        u=current()
        if not u or u['role']!='Admin': return fail('Forbidden',403)
        d=request.get_json(); status=d.get('status'); reason=d.get('reason','')
        if status not in ('Approved','Rejected'): return fail('Invalid decision')
        c=db(); r=c.execute("SELECT * FROM business_requests WHERE id=? AND status='Pending' FOR UPDATE",(rid,)).fetchone()
        if not r: return fail('Pending request not found',404)
        c.execute('UPDATE business_requests SET status=? WHERE id=?',(status,rid))
        if r['kind']=='verification':
            if status=='Approved' and not c.execute("SELECT slot FROM business_images WHERE user_id=? AND slot='private-id'",(r['user_id'],)).fetchone(): return fail('Identity proof missing; request resubmission')
            if status=='Approved' and d.get('identity_checked') is not True: return fail('Confirm manual identity and business review first')
            if status=='Rejected' and (not isinstance(reason,str) or not 1<=len(reason.strip())<=1000): return fail('Rejection reason required')
            c.execute('INSERT INTO verification_decisions VALUES(?,?,?)',(rid,u['id'],reason.strip() if status=='Rejected' else 'Manual review confirmed'))
            c.execute('UPDATE users SET verification=? WHERE id=?',(status,r['user_id']))
        c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'Business request {rid}: {status}')); c.commit(); return jsonify(ok=True)
