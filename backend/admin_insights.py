from flask import jsonify, request
from datetime import datetime, timezone


def install_insights(app, db, current, fail):
    def admin():
        u=current()
        return u if u and u['role']=='Admin' else None

    @app.cli.command('batch05-migrate')
    def insights_migrate():
        c=db()
        c.execute('CREATE TABLE IF NOT EXISTS announcement_schedule(operation_id BIGINT PRIMARY KEY, starts DATETIME NOT NULL, FOREIGN KEY(operation_id) REFERENCES operations(id) ON DELETE CASCADE)')
        c.execute('CREATE TABLE IF NOT EXISTS announcement_reads(operation_id BIGINT NOT NULL,user_id BIGINT NOT NULL,PRIMARY KEY(operation_id,user_id),FOREIGN KEY(operation_id) REFERENCES operations(id) ON DELETE CASCADE,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE)')
        c.commit()

    @app.get('/api/admin/insights')
    def insights_metrics():
        if not admin(): return fail('Forbidden',403)
        days=request.args.get('days',30,type=int)
        if days not in (7,30,90): return fail('Invalid period')
        c=db()
        queries={'accounts':"SELECT COUNT(*) n FROM users WHERE role IN ('Public','Chaiwala')",'active_accounts':"SELECT COUNT(*) n FROM users WHERE role IN ('Public','Chaiwala') AND status='Active'",'cheers':"SELECT COUNT(*) n FROM social_reactions WHERE kind='cheer'",'comments':"SELECT COUNT(*) n FROM social_comments",'follows':"SELECT COUNT(*) n FROM social_follows"}
        totals={k:c.execute(q).fetchone()['n'] for k,q in queries.items()}
        daily=c.execute('SELECT DATE(created_at) day,COUNT(*) posts,COUNT(DISTINCT author_id) authors FROM social_posts WHERE created_at>=DATE_SUB(CURDATE(),INTERVAL ? DAY) GROUP BY DATE(created_at) ORDER BY day',(days-1,)).fetchall()
        for r in daily: r['day']=str(r['day'])
        from datetime import timedelta
        today=c.execute('SELECT CURDATE() AS today').fetchone()['today']
        start=today-timedelta(days=days-1)
        def grouped(sql,args=()):
            return c.execute(sql,args).fetchall()
        snapshots={}
        for key,sql in {
            'roles':'SELECT role AS label,COUNT(*) AS n FROM users GROUP BY role',
            'account_status':"SELECT status AS label,COUNT(*) AS n FROM users WHERE role IN ('Public','Chaiwala') GROUP BY status",
            'verification':"SELECT verification AS label,COUNT(*) AS n FROM users WHERE role='Chaiwala' GROUP BY verification",
            'moderation':'SELECT status AS label,COUNT(*) AS n FROM social_posts GROUP BY status',
            'reports':'SELECT status AS label,COUNT(*) AS n FROM social_reports GROUP BY status',
            'reviews':"SELECT status AS label,COUNT(*) AS n FROM operations WHERE kind='reviews' GROUP BY status",
            'support':"SELECT status AS label,COUNT(*) AS n FROM operations WHERE kind='support' GROUP BY status",
            'announcements':"SELECT status AS label,COUNT(*) AS n FROM operations WHERE kind='notifications' GROUP BY status",
        }.items(): snapshots[key]=grouped(sql)
        snapshots['engagement']=[{'label':k.title(),'n':totals[k]} for k in ('cheers','comments','follows')]
        snapshots['announcement_reads']=grouped('SELECT COUNT(*) AS n FROM announcement_reads')
        content=grouped("SELECT DATE(created_at) AS day, SUM(kind='Sip') AS sips,SUM(kind='Moment') AS moments FROM social_posts WHERE created_at>=? AND created_at<DATE_ADD(?,INTERVAL 1 DAY) GROUP BY DATE(created_at)",(start,today))
        diaries=grouped('SELECT DATE(created_at) AS day,COUNT(*) AS diaries FROM diaries WHERE created_at>=? AND created_at<DATE_ADD(?,INTERVAL 1 DAY) GROUP BY DATE(created_at)',(start,today))
        byday={str(start+timedelta(days=i)):{'day':str(start+timedelta(days=i)),'posts':0,'authors':0,'sips':0,'moments':0,'diaries':0} for i in range(days)}
        for rows in (daily,content,diaries):
            for row in rows:
                if str(row['day']) in byday: byday[str(row['day'])].update({k:int(v or 0) for k,v in row.items() if k!='day'})
        return jsonify(totals=totals,daily=list(byday.values()),days=days,snapshots=snapshots)

    @app.get('/api/admin/announcements')
    def insights_announcements():
        if not admin(): return fail('Forbidden',403)
        return jsonify(records=db().execute("SELECT o.id,o.title,o.body,o.status,o.audience,o.created_at,s.starts,(SELECT COUNT(*) FROM announcement_reads r WHERE r.operation_id=o.id) AS `reads` FROM operations o LEFT JOIN announcement_schedule s ON s.operation_id=o.id WHERE o.kind='notifications' ORDER BY o.id DESC LIMIT 100").fetchall())

    @app.post('/api/admin/announcements')
    def insights_announcement_create():
        u=admin()
        if not u: return fail('Forbidden',403)
        d=request.get_json(); title=d.get('title'); body=d.get('body'); audience=d.get('audience'); status=d.get('status'); starts=None
        if not isinstance(title,str) or not 1<=len(title.strip())<=150 or not isinstance(body,str) or not 1<=len(body.strip())<=2000 or audience not in ('All','Public','Chaiwala') or status not in ('Draft','Published'): return fail('Invalid announcement')
        if d.get('starts'):
            try:
                starts=datetime.fromisoformat(d['starts'].replace('Z','+00:00'))
                if starts.tzinfo is None: raise ValueError()
                starts=starts.astimezone(timezone.utc).replace(tzinfo=None)
            except (ValueError,TypeError,AttributeError): return fail('Invalid schedule')
        c=db(); c.execute("INSERT INTO operations(kind,owner_id,title,body,status,audience) VALUES('notifications',?,?,?,?,?)",(u['id'],title.strip(),body.strip(),status,audience))
        rid=c.execute('SELECT LAST_INSERT_ID() AS id').fetchone()['id']
        if starts: c.execute('INSERT INTO announcement_schedule VALUES(?,?)',(rid,starts))
        c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'Announcement {rid}: {status}')); c.commit(); return jsonify(ok=True),201

    @app.post('/api/admin/announcements/<int:rid>')
    def insights_announcement_update(rid):
        u=admin()
        if not u: return fail('Forbidden',403)
        status=request.get_json().get('status')
        if status not in ('Published','Archived'): return fail('Invalid status')
        c=db(); row=c.execute("SELECT id FROM operations WHERE id=? AND kind='notifications' FOR UPDATE",(rid,)).fetchone()
        if not row: return fail('Not found',404)
        c.execute('UPDATE operations SET status=? WHERE id=?',(status,rid)); c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'Announcement {rid}: {status}')); c.commit(); return jsonify(ok=True)

    def eligible(u):
        c=db()
        if u['role']=='Public':
            p=c.execute('SELECT announcements FROM public_preferences WHERE user_id=?',(u['id'],)).fetchone()
            if p and not p['announcements']: return False
        if u['role']=='Chaiwala':
            import json
            p=c.execute("SELECT payload FROM business_data WHERE user_id=? AND section='alerts'",(u['id'],)).fetchone()
            if p and json.loads(p['payload']) is False: return False
        return u['role'] in ('Public','Chaiwala')

    @app.get('/api/announcements')
    def insights_inbox():
        u=current()
        if not u: return fail('Login required',401)
        if not eligible(u): return jsonify(records=[])
        return jsonify(records=db().execute("SELECT o.id,o.title,o.body,o.created_at,EXISTS(SELECT 1 FROM announcement_reads r WHERE r.operation_id=o.id AND r.user_id=?) AS seen FROM operations o LEFT JOIN announcement_schedule s ON s.operation_id=o.id WHERE o.kind='notifications' AND o.status='Published' AND o.audience IN ('All',?) AND (o.target_id IS NULL OR o.target_id=?) AND (s.starts IS NULL OR s.starts<=UTC_TIMESTAMP()) ORDER BY o.id DESC LIMIT 100",(u['id'],u['role'],u['id'])).fetchall())

    @app.post('/api/announcements/<int:rid>/read')
    def insights_inbox_read(rid):
        u=current()
        if not u or not eligible(u): return fail('Forbidden',403)
        c=db(); row=c.execute("SELECT o.id FROM operations o LEFT JOIN announcement_schedule s ON s.operation_id=o.id WHERE o.id=? AND o.kind='notifications' AND o.status='Published' AND o.audience IN ('All',?) AND (o.target_id IS NULL OR o.target_id=?) AND (s.starts IS NULL OR s.starts<=UTC_TIMESTAMP())",(rid,u['role'],u['id'])).fetchone()
        if not row: return fail('Not found',404)
        c.execute('INSERT IGNORE INTO announcement_reads VALUES(?,?)',(rid,u['id'])); c.commit(); return jsonify(ok=True)
