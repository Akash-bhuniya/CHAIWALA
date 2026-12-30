from flask import jsonify, request

def install_admin_overview(app, db, current, fail):
    @app.get('/api/admin/overview')
    def overview():
        u=current()
        if not u or u['role']!='Admin': return fail('Forbidden',403)
        c=db()
        queries={
            'users':"SELECT COUNT(*) n FROM users WHERE role='Public'",
            'businesses':"SELECT COUNT(*) n FROM users WHERE role='Chaiwala'",
            'verified':"SELECT COUNT(*) n FROM users WHERE role='Chaiwala' AND verification='Approved' AND status='Active'",
            'pending':"SELECT COUNT(*) n FROM business_requests WHERE kind='verification' AND status IN ('Pending','Under review')",
            'reports':"SELECT COUNT(*) n FROM social_reports WHERE status='Open'",
            'tickets':"SELECT COUNT(*) n FROM operations WHERE kind='support' AND status='Open'",
            'sips':"SELECT COUNT(*) n FROM social_posts WHERE kind='Sip' AND status='Visible'",
            'moments':"SELECT COUNT(*) n FROM social_posts WHERE kind='Moment' AND status='Visible'"}
        days=request.args.get('days',30,type=int)
        if days not in (7,30,90): return fail('Invalid period')
        metrics={k:c.execute(q).fetchone()['n'] for k,q in queries.items()}
        activity=c.execute('SELECT DATE(created_at) day, COUNT(*) n FROM social_posts WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL ? DAY) GROUP BY DATE(created_at) ORDER BY day',(days-1,)).fetchall()
        return jsonify(metrics=metrics,activity=activity,admin=u['name'])
