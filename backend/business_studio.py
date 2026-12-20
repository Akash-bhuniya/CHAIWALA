from flask import jsonify, request

def install_studio(app, db, current, fail):
    @app.get('/api/business/studio')
    def studio():
        u=current()
        if not u or u['role']!='Chaiwala': return fail('Forbidden',403)
        uid=u['id']; conn=db()
        verification=conn.execute('SELECT verification FROM users WHERE id=?',(uid,)).fetchone()['verification']
        def count(sql): return conn.execute(sql,(uid,)).fetchone()['n']
        stats={'cheers':count("SELECT COUNT(*) n FROM social_reactions r JOIN social_posts p ON p.id=r.post_id WHERE p.author_id=? AND r.kind='cheer'"),'followers':count('SELECT COUNT(*) n FROM social_follows f JOIN users u ON u.id=f.user_id WHERE f.target_id=? AND u.status=\'Active\''),'posts':count('SELECT COUNT(*) n FROM social_posts WHERE author_id=?')}
        people={}
        for key,source,target in [('followers','user_id','target_id'),('following','target_id','user_id')]:
            people[key]=conn.execute(f"SELECT u.id,CONCAT('@',COALESCE(pp.username,'member')) AS name FROM social_follows f JOIN users u ON u.id=f.{source} LEFT JOIN public_profiles pp ON pp.user_id=u.id WHERE f.{target}=? AND u.status='Active' AND NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=u.id AND b.target_id=f.{target}) OR (b.target_id=u.id AND b.user_id=f.{target})) ORDER BY u.id DESC LIMIT 100",(uid,)).fetchall()
        return jsonify(id=uid,verification=verification,stats=stats,people=people,name=u['name'],email=u['email'])
