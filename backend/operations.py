from flask import request, jsonify

def install_operations(app, db, current, fail):
    @app.get('/api/operations/<kind>')
    def listing(kind):
        u=current()
        if not u: return fail('Login required',401)
        if kind not in ('support','reviews','notifications','featured','settings'): return fail('Unknown section',404)
        sql='SELECT id,owner_id,target_id,title,body,status,audience,created_at FROM operations WHERE kind=?'; args=[kind]
        if u['role']!='Admin':
            if kind=='support': sql+=' AND owner_id=?'; args.append(u['id'])
            elif kind=='reviews': sql+=' AND (owner_id=? OR (target_id=? AND status="Visible") OR (status="Visible" AND target_id=?))'; args.extend([u['id'],u['id'],request.args.get('shop',0,type=int)])
            elif kind=='notifications':
                if u['role']=='Chaiwala':
                    pref=db().execute("SELECT payload FROM business_data WHERE user_id=? AND section='alerts'",(u['id'],)).fetchone()
                    if pref:
                        import json
                        if json.loads(pref['payload']) is False: return jsonify(records=[])
                sql+=' AND status="Published" AND audience IN ("All",?) AND (target_id IS NULL OR target_id=?) AND NOT EXISTS (SELECT 1 FROM announcement_schedule s WHERE s.operation_id=operations.id AND s.starts>UTC_TIMESTAMP())'; args.extend([u['role'],u['id']])
            elif kind=='featured': sql+=' AND status="Published"'
            else: return fail('Forbidden',403)
        return jsonify(records=db().execute(sql+' ORDER BY id DESC LIMIT 100',tuple(args)).fetchall())
    @app.post('/api/operations/<kind>')
    def create(kind):
        u=current()
        if not u: return fail('Login required',401)
        d=request.get_json(); title=d.get('title',''); body=d.get('body',''); audience=d.get('audience','All'); target=d.get('target_id')
        if not isinstance(title,str) or not isinstance(body,str) or not 1<=len(title.strip())<=150 or not 1<=len(body.strip())<=2000: return fail('Invalid title or text')
        if kind=='support' and u['role'] in ('Public','Chaiwala'): status='Open'; target=None; audience='All'
        elif kind=='reviews' and u['role']=='Public':
            if type(target)!=int or not db().execute("SELECT id FROM users WHERE id=? AND role='Chaiwala' AND verification='Approved' AND status='Active'",(target,)).fetchone(): return fail('Shop not found',404)
            status='Pending'; audience='All'
        elif kind in ('notifications','featured') and u['role']=='Admin':
            if audience not in ('All','Public','Chaiwala'): return fail('Invalid audience')
            status='Published'; target=None
        else: return fail('Forbidden',403)
        db().execute('INSERT INTO operations(kind,owner_id,target_id,title,body,status,audience) VALUES(?,?,?,?,?,?,?)',(kind,u['id'],target,title.strip(),body.strip(),status,audience)); db().commit(); return jsonify(ok=True),201
    @app.post('/api/operations/<kind>/<int:rid>')
    def update(kind,rid):
        u=current()
        if not u or u['role']!='Admin': return fail('Forbidden',403)
        allowed={'support':('Open','Resolved'),'reviews':('Visible','Hidden'),'notifications':('Published','Archived'),'featured':('Published','Archived')}
        status=request.get_json().get('status')
        if status not in allowed.get(kind,()): return fail('Invalid status')
        row=db().execute('SELECT id FROM operations WHERE id=? AND kind=? FOR UPDATE',(rid,kind)).fetchone()
        if not row: return fail('Not found',404)
        db().execute('UPDATE operations SET status=? WHERE id=?',(status,rid)); db().execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'{kind} {rid}: {status}')); db().commit(); return jsonify(ok=True)
