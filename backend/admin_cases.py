from flask import request, jsonify


def install_cases(app, db, current, fail):
    def admin():
        u = current()
        return u if u and u['role'] == 'Admin' else None

    @app.get('/api/admin/cases/<kind>')
    def admin_cases_listing(kind):
        if not admin(): return fail('Forbidden',403)
        if kind not in ('reports','reviews'): return fail('Unknown section',404)
        statuses = ('Open','Resolved','Dismissed') if kind=='reports' else ('Pending','Visible','Hidden')
        status=request.args.get('status','All'); q=request.args.get('q','')[:150]; page=request.args.get('page',1,type=int)
        if status not in ('All',*statuses) or not 1<=page<=100000: return fail('Invalid filter')
        if kind=='reports':
            base=' FROM social_reports r JOIN users u ON u.id=r.user_id JOIN social_posts p ON p.id=r.post_id JOIN users a ON a.id=p.author_id WHERE 1=1'
            fields='r.id,r.status,r.reason AS body,u.name AS reporter,a.name AS target,p.id AS post_id,p.kind AS media_kind,p.caption,p.status AS content_status'
            search='r.reason LIKE ? OR u.name LIKE ? OR a.name LIKE ? OR p.caption LIKE ?'
        else:
            base=" FROM operations r JOIN users u ON u.id=r.owner_id LEFT JOIN users a ON a.id=r.target_id WHERE r.kind='reviews'"
            fields='r.id,r.status,r.title,r.body,u.name AS reporter,a.name AS target,r.created_at,r.target_id'
            search='r.body LIKE ? OR u.name LIKE ? OR a.name LIKE ? OR r.title LIKE ?'
        args=[]
        if status!='All': base+=' AND r.status=?'; args.append(status)
        if q: base+=' AND ('+search+')'; args.extend(['%'+q+'%']*4)
        c=db(); total=c.execute('SELECT COUNT(*) AS n'+base,tuple(args)).fetchone()['n']
        rows=c.execute('SELECT '+fields+base+' ORDER BY r.id DESC LIMIT 15 OFFSET ?',tuple(args)+((page-1)*15,)).fetchall()
        return jsonify(records=rows,total=total,page=page)

    @app.post('/api/admin/cases/<kind>/<int:rid>')
    def admin_cases_decision(kind,rid):
        u=admin()
        if not u: return fail('Forbidden',403)
        if kind not in ('reports','reviews'): return fail('Unknown section',404)
        d=request.get_json(silent=True) or {}; status=d.get('status'); reason=d.get('reason')
        allowed=('Resolved','Dismissed') if kind=='reports' else ('Visible','Hidden')
        if status not in allowed or not isinstance(reason,str) or not 5<=len(reason.strip())<=150: return fail('Decision and reason required')
        table='social_reports' if kind=='reports' else 'operations'; extra='' if kind=='reports' else " AND kind='reviews'"
        c=db(); row=c.execute(f'SELECT status FROM {table} WHERE id=?'+extra+' FOR UPDATE',(rid,)).fetchone()
        if not row: return fail('Not found',404)
        if row['status']==status: return fail('Already applied',409)
        c.execute(f'UPDATE {table} SET status=? WHERE id=?'+extra,(status,rid))
        c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'{kind} #{rid}: {row["status"]} -> {status}; {reason.strip()}'))
        c.commit(); return jsonify(ok=True)
