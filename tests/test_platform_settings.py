"""Isolated route/state tests. The fake DB exercises the real handler logic
without requiring MySQL, Flask startup, or a developer's password."""
import ast
import copy
import importlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
# The standalone patch must be merged into a Batch 07.8.2 project for imports.
# Local checks can also set PYTHONPATH to the original maintenance module.
try:
    import flask  # noqa: F401
    import werkzeug.security
except ImportError:
    flask = types.ModuleType('flask')
    flask.request = None
    flask.jsonify = lambda *a, **kw: None
    sys.modules['flask'] = flask
    werkzeug = types.ModuleType('werkzeug')
    security = types.ModuleType('werkzeug.security')
    security.check_password_hash = lambda h, p: False
    werkzeug.security = security
    sys.modules['werkzeug'] = werkzeug
    sys.modules['werkzeug.security'] = security

import platform_settings as settings

class Response:
    def __init__(self, data, status=200):
        self.data = data
        self.status = status
        self.headers = {}

def jsonify(*args, **data):
    return Response(args[0] if args else data)

class Cursor:
    def __init__(self, rows):
        self.rows = rows
    def fetchone(self):
        return self.rows[0] if self.rows else None
    def fetchall(self):
        return self.rows

class DB:
    def __init__(self, policy):
        self.policy = copy.deepcopy(policy)
        self.logs = []
        self.commits = 0
        self.locked = False
    def execute(self, query, args=()):
        if query.startswith('SELECT payload'):
            self.locked |= 'FOR UPDATE' in query
            return Cursor([{'payload': json.dumps(self.policy)}])
        if query.startswith('SELECT password'):
            return Cursor([{'password': 'test-hash'}])
        if query.startswith('UPDATE platform_policy'):
            assert self.locked
            self.policy = json.loads(args[0])
            return Cursor([])
        if query.startswith('INSERT INTO audit_logs'):
            self.logs.append({'id': len(self.logs)+1, 'event':args[1], 'actor':'Test admin', 'created_at':'2026-12-30T00:00:00Z'})
            return Cursor([])
        if query.startswith('SELECT a.id'):
            return Cursor([r for r in reversed(self.logs) if r['event'].startswith(args[0].rstrip('%')) or r['event'].startswith(args[1].rstrip('%'))][:50])
        raise AssertionError(query)
    def commit(self):
        self.commits += 1
class App:
    def __init__(self):
        self.routes = {}
    def route(self, path, methods=None):
        def add(fn):
            self.routes[path] = fn
            return fn
        return add
    get = route

class Request:
    method = 'GET'
    args = {}
    def get_json(self, silent=False):
        return self.body

class PlatformSettingsTests(unittest.TestCase):
    def setUp(self):
        self.policy = {'public_registration':True, 'business_registration':True, 'maintenance': True,
                       'maintenance_config':{'enabled':True,'scope':'Public','start':0,'end':None,
                                             'revision':7,'message':'Original maintenance','reason':'System Upgrade'},
                       'other_feature':{'preserve':1}}
        self.db = DB(self.policy)
        self.request = Request()
        self.request.args = {}
        self.request.body = {}
        self.user = {'id':9,'role':'Admin'}
        self.app = App()
        self.patches = [
            patch.object(settings, 'request', self.request),
            patch.object(settings, 'jsonify', jsonify),
            patch.object(settings, 'check_password_hash', lambda h,p:h=='test-hash' and p=='valid-test-password')]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        settings.install_platform_settings(self.app, lambda:self.db, lambda:self.user,
                                           lambda msg,status=400:Response({'error':msg},status), ROOT/'backend')
        self.admin = self.app.routes['/api/admin/platform-settings']
        self.public = self.app.routes['/api/platform-info']

    def post(self,section,values,expected=None,password='valid-test-password'):
        self.request.method='POST'
        if expected is None:
            expected = settings.general_values(self.db.policy) if section=='general' else settings.registration_values(self.db.policy)
        self.request.body={'section':section,'values':values,'expected':expected,'password':password}
        return self.admin()

    def test_defaults_and_interface_status(self):
        result=self.admin().data
        self.assertEqual(result['general'],settings.GENERAL)
        self.assertEqual(result['registration'],settings.REGISTRATION)
        self.assertTrue(result['availability']['Public']['active'])
        self.assertFalse(result['availability']['Chaiwala']['active'])
        self.assertEqual(result['history'],[])

    def test_general_save_and_public_read(self):
        g={**settings.GENERAL,'support_email':'support@example.test','support_phone':'+91 1234567890','support_hours':'Monday–Friday','privacy_policy':'Approved privacy content'}
        self.assertEqual(self.post('general',g).status,200)
        self.assertEqual(self.db.policy['maintenance_config'], self.policy['maintenance_config'])
        self.request.method='GET';self.request.args={'role':'Public'}
        response=self.public()
        self.assertEqual(response.data['general'],g)
        self.assertEqual(set(response.data),{'general','registration'})
        self.assertEqual(response.headers['Cache-Control'],'no-store')
        self.assertTrue(self.db.logs)
        self.assertFalse(any('example.test' in row['event'] or 'Approved privacy content' in row['event'] for row in self.db.logs))

    def test_independent_registration_and_notices(self):
        r={**settings.REGISTRATION,'public_registration':False,'public_notice':'Community registration is closed.'}
        result=self.post('registration',r)
        self.assertEqual(result.status,200)
        for role,enabled in [('Public',False),('Chaiwala',True)]:
            self.request.args={'role':role}
            info=self.public().data
            self.assertEqual(info['registration']['enabled'],enabled)
            if role=='Public':self.assertEqual(info['registration']['notice'],r['public_notice'])
        self.assertEqual(self.db.policy['maintenance_config'],self.policy['maintenance_config'])
        self.assertEqual(self.db.policy['other_feature'],self.policy['other_feature'])
        self.assertEqual(len(result.data['registration_history']),2)

    def test_business_closed_public_open(self):
        r={**settings.REGISTRATION,'business_registration':False,'business_notice':'Business intake closed.'}
        self.assertEqual(self.post('registration',r).status,200)
        self.assertEqual(settings.registration_status(self.db.policy,'Chaiwala'),{'enabled':False,'notice':'Business intake closed.'})
        self.assertTrue(settings.registration_status(self.db.policy,'Public')['enabled'])

    def test_auth_and_password(self):
        self.user={'role':'Public','id':9}
        self.assertEqual(self.admin().status,403)
        self.assertEqual(self.post('general',settings.GENERAL).status,403)
        self.user={'role':'Admin','id':9}
        self.assertEqual(self.post('general',settings.GENERAL,password='wrong').status,403)
        self.assertEqual(self.db.commits,0)
        self.assertEqual(self.db.policy,self.policy)

    def test_stale_snapshot_rejected(self):
        r={**settings.REGISTRATION,'public_registration':False}
        self.assertEqual(self.post('registration',r).status,200)
        stale={**settings.REGISTRATION,'business_registration':False}
        self.assertEqual(self.post('registration',stale,expected=settings.REGISTRATION).status,409)
        self.assertFalse(self.db.policy['public_registration'])
        self.assertTrue(self.db.policy['business_registration'])

    def test_noop_no_audit(self):
        self.assertEqual(self.post('registration',settings.REGISTRATION).status,200)
        self.assertEqual(self.db.logs,[])

    def test_bad_fields(self):
        for section,values in [('general',{**settings.GENERAL,'support_email':'invalid'}),
                               ('general',{**settings.GENERAL,'support_phone':'abc'}),
                               ('general',{**settings.GENERAL,'privacy_policy':'x'*12001}),
                               ('registration',{**settings.REGISTRATION,'public_notice':' '}),
                               ('registration',{**settings.REGISTRATION,'business_registration':1}),
                               ('registration',{**settings.REGISTRATION,'maintenance':False})]:
            self.assertEqual(self.post(section,values).status,400)
        self.assertEqual(self.db.policy,self.policy)

    def test_no_private_values_public(self):
        self.request.args={'role':'Admin'}
        self.assertEqual(self.public().status,400)
        self.request.args={'role':'Public'}
        self.assertEqual(set(self.public().data),{'general','registration'})

    def test_registration_rejection_before_insert(self):
        # Execute the actual register handler from app.py in isolation.
        tree=ast.parse((ROOT/'backend'/'app.py').read_text())
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='register')
        node.decorator_list=[]
        code=compile(ast.Module(body=[node],type_ignores=[]),'app_register','exec')
        import re
        env={'request':self.request,'re':re,'raw_policy':settings.raw_policy,'registration_status':settings.registration_status,
             'db':lambda:self.db,'jsonify':jsonify,'fail':lambda msg,status=400:Response({'error':msg},status)}
        exec(code,env)
        for role,key in [('Public','public'),('Chaiwala','business')]:
            self.db.policy[key+'_registration']=False
            self.db.policy['registration_notices']={key+'_notice':'Custom closed notice'}
            self.request.body={'name':'Sample','email':'sample@example.test','password':'valid-test-password','role':role}
            response,status=env['register']()
            self.assertEqual(status,403)
            self.assertEqual(response.data,{'error':'Custom closed notice','code':'REGISTRATION_CLOSED'})
        self.assertEqual(self.db.commits,0)
if __name__=='__main__':
    unittest.main()
