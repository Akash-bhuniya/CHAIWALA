"""Isolated decision checks using a fake DB; no real MySQL required."""
import sys, unittest, types, importlib.util
from pathlib import Path
fake=types.ModuleType('flask'); fake.jsonify=lambda **kw:kw; fake.request=types.SimpleNamespace(get_json=lambda:{})
sys.modules['flask']=fake
spec=importlib.util.spec_from_file_location('verification',Path(__file__).parents[1]/'backend/admin_verification.py'); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class App:
    def get(self,p):return lambda f:f
    def post(self,p):return lambda f:setattr(self,'action',f) or f
class Result:
    def __init__(self,r):self.r=r
    def fetchone(self):return self.r
    def fetchall(self):return self.r
class DB:
    def __init__(self):self.writes=[];self.status='Pending';self.slots=['cover','private-id'];self.account='Active';self.latest=7
    def execute(self,q,args=()):
        if q.startswith('SELECT user_id'):return Result({'user_id':3})
        if q.startswith('SELECT role'):return Result({'role':'Chaiwala','status':self.account,'verification':'Pending'})
        if q.startswith('SELECT id,status'):return Result({'id':self.latest,'status':self.status})
        if q.startswith('SELECT payload'):return Result({'payload':dict(name='Shop',owner='Owner',phone='1234567890',type='Tea',location='Address')})
        if q.startswith('SELECT slot'):return Result([{'slot':s} for s in self.slots])
        self.writes.append((q,args));return Result(None)
    def commit(self):self.writes.append(('commit',()))
class Tests(unittest.TestCase):
    def setUp(self):
        self.db=DB();self.role='Admin';self.app=App();m.install_verification(self.app,lambda:self.db,lambda:{'id':1,'role':self.role},lambda msg,status=400:(msg,status))
    def run_action(self,**d):fake.request.get_json=lambda:d;return self.app.action(7)
    def test_unauthorized(self):self.role='Public';self.assertEqual(self.run_action(action='Approved')[1],403);self.assertFalse(self.db.writes)
    def test_missing_document(self):self.db.slots=['cover'];self.assertEqual(self.run_action(action='Approved',reviewed=list(m.REQUIRED))[1],409);self.assertFalse(self.db.writes)
    def test_missing_review(self):self.assertEqual(self.run_action(action='Approved',reviewed=['cover'])[1],400);self.assertFalse(self.db.writes)
    def test_stale(self):self.db.latest=8;self.assertEqual(self.run_action(action='Approved')[1],409);self.assertFalse(self.db.writes)
    def test_suspended(self):self.db.account='Suspended';self.assertEqual(self.run_action(action='Approved')[1],409)
    def test_approve(self):self.assertEqual(self.run_action(action='Approved',reviewed=list(m.REQUIRED)),{'ok':True});self.assertEqual(len(self.db.writes),5)
    def test_correction_reason(self):self.assertEqual(self.run_action(action='Changes requested')[1],400);self.assertFalse(self.db.writes)
    def test_correction(self):self.assertEqual(self.run_action(action='Changes requested',reason='Replace unreadable photo'),{'ok':True})
    def test_start(self):self.assertEqual(self.run_action(action='Under review'),{'ok':True});self.assertEqual(len(self.db.writes),3)
if __name__=='__main__':unittest.main()
