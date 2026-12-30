from flask import request, jsonify

def install_support(app, db, current, fail):
    @app.cli.command('batch06-migrate')
    def batch06_migrate():
        db().execute('CREATE TABLE IF NOT EXISTS support_details (ticket_id BIGINT PRIMARY KEY, priority VARCHAR(12) NOT NULL DEFAULT "Medium", assignee BIGINT NULL, FOREIGN KEY(ticket_id) REFERENCES operations(id) ON DELETE CASCADE)')
        db().execute('CREATE TABLE IF NOT EXISTS support_messages (id BIGINT AUTO_INCREMENT PRIMARY KEY, ticket_id BIGINT NOT NULL, sender_id BIGINT NOT NULL, sender_role VARCHAR(20) NOT NULL, body VARCHAR(2000) NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, INDEX(ticket_id,id), FOREIGN KEY(ticket_id) REFERENCES operations(id) ON DELETE CASCADE)')
        db().commit()
        print('Batch 06 migration complete')

    @app.get('/api/operations/support/inbox')
    def support6_inbox():
        u=current()
        if not u: return fail('Login required',401)
        sql=" FROM operations o LEFT JOIN support_details d ON d.ticket_id=o.id LEFT JOIN users a ON a.id=o.owner_id WHERE o.kind='support'"
        args=[]
        if u['role']!='Admin': sql+=' AND o.owner_id=?'; args.append(u['id'])
        q=request.args.get('q','')[:150]; status=request.args.get('status','All')
        if q: sql+=' AND (o.title LIKE ? OR o.body LIKE ? OR a.name LIKE ?)'; args.extend(['%'+q+'%']*3)
        if status in ('Open','In Progress','Resolved','Closed'): sql+=' AND o.status=?'; args.append(status)
        page=max(1,min(100000,request.args.get('page',1,type=int)))
        total=db().execute('SELECT COUNT(*) AS n'+sql,tuple(args)).fetchone()['n']
        rows=db().execute("SELECT o.id,o.title,o.body,o.status,o.created_at,a.name AS owner,COALESCE(d.priority,'Medium') AS priority,d.assignee"+sql+' ORDER BY o.id DESC LIMIT 20 OFFSET ?',tuple(args+[20*(page-1)])).fetchall()
        return jsonify(records=rows,total=total)

    @app.route('/api/operations/support/thread/<int:tid>',methods=['GET','POST'])
    def support6_thread(tid):
        u=current()
        if not u: return fail('Login required',401)
        row=db().execute("SELECT id,owner_id,status FROM operations WHERE kind='support' AND id=?"+(' FOR UPDATE' if request.method=='POST' else ''),(tid,)).fetchone()
        if not row or (u['role']!='Admin' and row['owner_id']!=u['id']): return fail('Ticket not found',404)
        if request.method=='GET':
            ticket=db().execute("SELECT o.id,o.title,o.body,o.status,o.created_at,a.name AS owner,COALESCE(d.priority,'Medium') AS priority,d.assignee FROM operations o LEFT JOIN support_details d ON d.ticket_id=o.id LEFT JOIN users a ON a.id=o.owner_id WHERE o.id=?",(tid,)).fetchone()
            return jsonify(ticket=ticket,messages=db().execute('SELECT m.id,m.sender_role,m.body,m.created_at,COALESCE(u.name,m.sender_role) AS sender FROM support_messages m LEFT JOIN users u ON u.id=m.sender_id WHERE m.ticket_id=? ORDER BY m.id LIMIT 500',(tid,)).fetchall())
        d=request.get_json(); action=d.get('action'); admin=u['role']=='Admin'
        if action=='reply':
            body=d.get('body','')
            if not isinstance(body,str) or not 1<=len(body.strip())<=2000: return fail('Invalid message')
            if row['status'] in ('Closed','Resolved'): return fail('Reopen ticket before replying')
            db().execute('INSERT INTO support_messages(ticket_id,sender_id,sender_role,body) VALUES(?,?,?,?)',(tid,u['id'],u['role'],body.strip()))
            if admin:
                db().execute("INSERT INTO operations(kind,owner_id,target_id,title,body,status,audience) VALUES('notifications',?,?,?,?,'Published','All')",(u['id'],row['owner_id'],f'Support reply #{tid}','Your support ticket has a new reply. Open Help & Support to read it.'))
        elif action=='update' and admin:
            status=d.get('status'); priority=d.get('priority')
            if status not in ('Open','In Progress','Resolved','Closed') or priority not in ('Low','Medium','High','Urgent'): return fail('Invalid status or priority')
            db().execute('UPDATE operations SET status=? WHERE id=?',(status,tid))
            db().execute('INSERT INTO support_details(ticket_id,priority) VALUES(?,?) ON DUPLICATE KEY UPDATE priority=?',(tid,priority,priority))
        elif action=='status':
            status=d.get('status')
            if status not in ('Open','In Progress','Resolved','Closed') or (not admin and (status!='Open' or row['status'] not in ('Resolved','Closed'))): return fail('Invalid status',403)
            db().execute('UPDATE operations SET status=? WHERE id=?',(status,tid))
        elif action=='priority' and admin:
            priority=d.get('priority')
            if priority not in ('Low','Medium','High','Urgent'): return fail('Invalid priority')
            db().execute('INSERT INTO support_details(ticket_id,priority) VALUES(?,?) ON DUPLICATE KEY UPDATE priority=?',(tid,priority,priority))
        elif action=='assign' and admin:
            db().execute('INSERT INTO support_details(ticket_id,assignee) VALUES(?,?) ON DUPLICATE KEY UPDATE assignee=?',(tid,u['id'],u['id']))
        else: return fail('Invalid action',403)
        if admin and action in ('status','update') and row['status']!=d.get('status'):
            db().execute("INSERT INTO operations(kind,owner_id,target_id,title,body,status,audience) VALUES('notifications',?,?,?,?,'Published','All')",(u['id'],row['owner_id'],f'Support status #{tid}',f"Your ticket status changed to {d['status']}."))
        if admin: db().execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],f'Support #{tid}: {action} '+str(d.get('status',d.get('priority','')))[:40]))
        db().commit(); return jsonify(ok=True)

    @app.get('/api/admin/audit/activity')
    def support6_audit():
        u=current()
        if not u or u['role']!='Admin': return fail('Forbidden',403)
        sql=' FROM audit_logs l LEFT JOIN users u ON u.id=l.admin_id WHERE 1=1'; args=[]
        q=request.args.get('q','')[:150]
        if q: sql+=' AND (l.event LIKE ? OR u.name LIKE ?)'; args.extend(['%'+q+'%']*2)
        from datetime import date
        for key,op in [('start','>='),('end','<=')]:
            value=request.args.get(key)
            if value:
                try: date.fromisoformat(value)
                except ValueError: return fail('Invalid date')
                sql+=' AND DATE(l.created_at) '+op+' ?'; args.append(value)
        page=max(1,min(100000,request.args.get('page',1,type=int)))
        total=db().execute('SELECT COUNT(*) AS n'+sql,tuple(args)).fetchone()['n']
        rows=db().execute('SELECT l.id,l.event,l.created_at,l.admin_id,u.name AS actor'+sql+' ORDER BY l.id DESC LIMIT 50 OFFSET ?',tuple(args+[50*(page-1)])).fetchall()
        return jsonify(records=rows,total=total)
