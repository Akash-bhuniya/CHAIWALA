from flask import request, jsonify
import re
from collections import Counter

ELIGIBLE=""" FROM social_posts p JOIN users a ON a.id=p.author_id WHERE p.status='Visible' AND a.status='Active' AND p.kind IN ('Sip','Moment') AND ((a.role='Chaiwala' AND a.verification='Approved') OR (a.role='Public' AND EXISTS (SELECT 1 FROM public_profiles pp WHERE pp.user_id=a.id AND pp.private=0)))"""

def install_catalog(app, db, current, fail):
    def admin():
        u=current(); return u if u and u['role']=='Admin' else None
    @app.cli.command('batch04-migrate')
    def catalog_migrate():
        c=db()
        c.execute('CREATE TABLE IF NOT EXISTS catalog_categories(id BIGINT AUTO_INCREMENT PRIMARY KEY,name VARCHAR(80) NOT NULL UNIQUE,icon VARCHAR(24) NOT NULL,active BOOLEAN NOT NULL DEFAULT TRUE)')
        c.execute('CREATE TABLE IF NOT EXISTS catalog_features(id BIGINT AUTO_INCREMENT PRIMARY KEY,post_id BIGINT NOT NULL,starts DATETIME NOT NULL,ends DATETIME NOT NULL,archived BOOLEAN NOT NULL DEFAULT FALSE,INDEX(starts,ends))')
        c.commit()
    @app.get('/api/admin/catalog')
    def catalog_admin_list():
        if not admin(): return fail('Forbidden',403)
        c=db(); posts=c.execute('SELECT p.id,p.kind,p.caption,a.name AS author'+ELIGIBLE+' ORDER BY p.id DESC LIMIT 100').fetchall()
        tags=Counter(t.casefold() for p in posts for t in set(re.findall(r'#\w+',p['caption'])))
        return jsonify(categories=c.execute('SELECT * FROM catalog_categories ORDER BY name').fetchall(),posts=posts,tags=tags.most_common(50),features=c.execute('SELECT * FROM catalog_features ORDER BY id DESC LIMIT 100').fetchall())
    @app.post('/api/admin/catalog/category')
    def catalog_category_save():
        u=admin()
        if not u: return fail('Forbidden',403)
        d=request.get_json(silent=True) or {}; name=d.get('name'); icon=d.get('icon','☕'); active=d.get('active',True); rid=d.get('id')
        if not isinstance(name,str) or not 1<=len(name.strip())<=80 or not isinstance(icon,str) or len(icon)>24 or type(active)!=bool or (rid is not None and type(rid)!=int): return fail('Invalid category')
        c=db()
        if c.execute('SELECT id FROM catalog_categories WHERE name=? AND id<>?',(name.strip(),rid or 0)).fetchone(): return fail('Category already exists',409)
        if rid:
            if not c.execute('SELECT id FROM catalog_categories WHERE id=?',(rid,)).fetchone(): return fail('Not found',404)
            c.execute('UPDATE catalog_categories SET name=?,icon=?,active=? WHERE id=?',(name.strip(),icon,active,rid))
        else: c.execute('INSERT INTO catalog_categories(name,icon,active) VALUES(?,?,?)',(name.strip(),icon,active))
        c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],'Category saved: '+name.strip())); c.commit(); return jsonify(ok=True)
    @app.post('/api/admin/catalog/feature')
    def catalog_feature_save():
        from datetime import datetime, timezone
        u=admin()
        if not u: return fail('Forbidden',403)
        d=request.get_json(silent=True) or {}; c=db(); rid=d.get('archive')
        if type(rid)==int:
            c.execute('UPDATE catalog_features SET archived=1 WHERE id=?',(rid,)); event=f'Feature archived #{rid}'
        else:
            pid=d.get('post_id')
            try:
                start=datetime.fromisoformat(d['starts'].replace('Z','+00:00')); end=datetime.fromisoformat(d['ends'].replace('Z','+00:00'))
                if start.tzinfo is None or end.tzinfo is None: raise ValueError()
                start=start.astimezone(timezone.utc).replace(tzinfo=None); end=end.astimezone(timezone.utc).replace(tzinfo=None)
                if end<=start or end<=datetime.now(timezone.utc).replace(tzinfo=None): raise ValueError()
            except (ValueError,TypeError,KeyError,AttributeError): return fail('Invalid schedule')
            if type(pid)!=int or not c.execute('SELECT p.id'+ELIGIBLE+' AND p.id=?',(pid,)).fetchone(): return fail('Post unavailable',404)
            c.execute('INSERT INTO catalog_features(post_id,starts,ends) VALUES(?,?,?)',(pid,start,end)); event=f'Feature scheduled: post #{pid}'
        c.execute('INSERT INTO audit_logs(admin_id,event) VALUES(?,?)',(u['id'],event)); c.commit(); return jsonify(ok=True)
    @app.get('/api/catalog')
    def catalog_public_list():
        u=current()
        if not u: return fail('Login required',401)
        c=db(); feature=c.execute('SELECT p.id,p.kind,p.caption,a.name AS author'+ELIGIBLE+''' AND NOT EXISTS (SELECT 1 FROM public_blocks b WHERE (b.user_id=? AND b.target_id=a.id) OR (b.target_id=? AND b.user_id=a.id)) AND NOT EXISTS (SELECT 1 FROM social_hidden h WHERE h.user_id=? AND h.post_id=p.id) AND EXISTS (SELECT 1 FROM catalog_features f WHERE f.post_id=p.id AND f.archived=0 AND f.starts<=UTC_TIMESTAMP() AND f.ends>UTC_TIMESTAMP()) ORDER BY (SELECT MAX(f.id) FROM catalog_features f WHERE f.post_id=p.id AND f.archived=0 AND f.starts<=UTC_TIMESTAMP() AND f.ends>UTC_TIMESTAMP()) DESC LIMIT 1''',(u['id'],u['id'],u['id'])).fetchone()
        return jsonify(categories=c.execute('SELECT id,name,icon FROM catalog_categories WHERE active=1 ORDER BY name').fetchall(),feature=feature)
