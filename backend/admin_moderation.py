from flask import request, jsonify, send_from_directory

# Fixed identifiers only; user input is always bound as a parameter.
KINDS={'Sip':('social_posts','author_id','caption','status'), 'Moment':('social_posts','author_id','caption','status'), 'Diary':('diaries','author_id','caption','moderation_status'), 'Comment':('social_comments','user_id','body','moderation_status')}

def install_moderation(app,db,current,fail,root):
    def admin():
        u=current(); return u if u and u['role']=='Admin' else None
    @app.cli.command('batch02-migrate')
    def migrate():
        c=db()
        for table in ('diaries','social_comments'):
            if not c.execute('SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=? AND COLUMN_NAME=?',(table,'moderation_status')).fetchone():
                c.execute(f"ALTER TABLE {table} ADD COLUMN moderation_status VARCHAR(20) NOT NULL DEFAULT 'Visible'")
        c.execute('CREATE TABLE IF NOT EXISTS verification_review(request_id BIGINT NOT NULL, document VARCHAR(20) NOT NULL, admin_id BIGINT NOT NULL, PRIMARY KEY(request_id,document,admin_id))')
        c.commit(); print('Batch 02 schema ready')
    @app.get('/api/admin/moderation')
    def admin_moderation_queue():
        if not admin(): return fail('Forbidden',403)
        kind=request.args.get('kind','Sip'); status=request.args.get('status','All'); q=request.args.get('q','')[:150]; page=request.args.get('page',1,type=int)
        if kind not in KINDS or status not in ('All','Visible','Hidden','Rejected','Pending') or not 1<=page<=100000: return fail('Invalid filter')
        table,author,body,col=KINDS[kind]; args=[]
        where=' WHERE 1=1'
        if kind in ('Sip','Moment'): where+=' AND t.kind=?'; args.append(kind)
        if status!='All': where+=f' AND t.{col}=?'; args.append(status)
        if q: where+=f' AND (t.{body} LIKE ? OR u.name LIKE ? OR p.username LIKE ?)'; args.extend(['%'+q+'%']*3)
        base=f' FROM {table} t JOIN users u ON u.id=t.{author} LEFT JOIN public_profiles p ON p.user_id=u.id'+where
        c=db(); total=c.execute('SELECT COUNT(*) AS n'+base,tuple(args)).fetchone()['n']
        media="t.kind AS media_kind" if kind!='Comment' else "NULL AS media_kind"
        rows=c.execute(f'SELECT t.id,t.{body} AS body,t.{col} AS status,u.name,p.username,{media}'+base+' ORDER BY t.id DESC LIMIT 15 OFFSET ?',tuple(args)+((page-1)*15,)).fetchall()
        return jsonify(records=rows,total=total,page=page)
    @app.get('/api/admin/moderation/diary/<int:rid>/media')
    def admin_moderation_diary_media(rid):
        if not admin(): return fail('Forbidden',403)
        r=db().execute('SELECT media FROM diaries WHERE id=?',(rid,)).fetchone()
        if not r: return fail('Not found',404)
        response=send_from_directory(root/'uploads'/'diaries',r['media'],conditional=True); response.headers['Cache-Control']='private, no-store'; return response
    @app.post('/api/admin/moderation/<kind>/<int:rid>')
    def action(kind,rid):
        u=admin()
        if not u: return fail('Forbidden',403)
        d=request.get_json(silent=True) or {}; status=d.get('status'); reason=d.get('reason')
        if kind not in KINDS or status not in ('Visible','Hidden','Rejected') or not isinstance(reason,str) or not 5<=len(reason.strip())<=150: return fail('Valid decision and reason required')
        table,author,body,col=KINDS[kind]; c=db(); extra=' AND kind=?' if kind in ('Sip','Moment') else ''; args=(rid,kind) if extra else (rid,)
        r=c.execute(f'SELECT id,{col} AS status FROM {table} WHERE id=?'+extra+' FOR UPDATE',args).fetchone()
        if not r: return fail('Not found',404)
        if r['status']==status: return fail('Status already applied',409)
        c.execute(f'UPDATE {table} SET {col}=? WHERE id=?',(status,rid)); c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'{kind} {rid}: {r["status"]} -> {status}; {reason.strip()}')); c.commit(); return jsonify(ok=True)
