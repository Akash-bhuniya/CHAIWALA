import re, unicodedata, json
from mysql.connector import IntegrityError
from flask import request, jsonify

LEGACY = re.compile(r'chai_[0-9a-f]{24}')
def slug(name):
    value=unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()
    value=re.sub(r'[^a-z0-9]+','_',value).strip('_')[:30].rstrip('_')
    return value if len(value)>=3 else 'chai_shop'

def available(c, name, uid):
    return not c.execute('SELECT user_id FROM public_profiles WHERE LOWER(username)=? AND user_id!=?',(name,uid)).fetchone()

def assign(c, uid, name, create=False):
    base=slug(name)
    for i in range(1,10001):
        suffix='' if i==1 else f'_{i:02d}'
        candidate=base[:30-len(suffix)].rstrip('_')+suffix
        if not available(c,candidate,uid): continue
        try:
            if create: c.execute('INSERT INTO public_profiles(user_id,username,private) VALUES(?,?,TRUE)',(uid,candidate))
            else: c.execute('UPDATE public_profiles SET username=? WHERE user_id=?',(candidate,uid))
            return candidate
        except IntegrityError: continue
    raise RuntimeError('Unable to allocate username')

def install_business_username(app,db,current,fail):
    @app.cli.command('business-usernames-migrate')
    def business_usernames_migrate():
        c=db(); count=0
        rows=c.execute("SELECT u.id,p.username,b.payload FROM users u JOIN public_profiles p ON p.user_id=u.id JOIN business_data b ON b.user_id=u.id AND b.section='shop' WHERE u.role='Chaiwala' ORDER BY u.id").fetchall()
        for row in rows:
            if not LEGACY.fullmatch(row['username']): continue
            shop=json.loads(row['payload']) if isinstance(row['payload'],str) else row['payload']
            if not isinstance(shop,dict) or not isinstance(shop.get('name'),str) or not shop['name'].strip(): continue
            assign(c,row['id'],shop['name']); count+=1
        c.commit(); print(f'Updated {count} generated business usernames.')

    @app.route('/api/business/username',methods=['GET','POST'])
    def business_username_settings():
        u=current()
        if not u or u['role']!='Chaiwala': return fail('Forbidden',403)
        c=db(); uid=u['id']
        if request.method=='GET':
            name=request.args.get('username')
            if name is None: return jsonify(username=u['username'])
        else:
            data=request.get_json(silent=True) or {}; name=data.get('username')
        if not isinstance(name,str): return fail('Invalid username')
        name=name.strip().lower()
        if not re.fullmatch(r'[a-z0-9._]{3,30}',name) or not re.search(r'[a-z0-9]',name) or name in ('edit','admin','support') or LEGACY.fullmatch(name): return fail('Choose a valid username of 3–30 characters')
        free=available(c,name,uid)
        if request.method=='GET': return jsonify(username=name,available=free)
        if not free: return fail('Username already taken',409)
        try: c.execute('UPDATE public_profiles SET username=? WHERE user_id=?',(name,uid)); c.commit()
        except IntegrityError: return fail('Username already taken',409)
        return jsonify(username=name)
