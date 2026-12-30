"""Run with: python -m unittest discover -s tests -v (no DB dependencies)."""
import json
import pathlib
import sys
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'backend'))
from maintenance import config, status, transition, MaintenanceError, readiness

NOW = 1_800_000_000
BASE = {'public_registration': False, 'business_registration': True, 'maintenance': False}
def start(scope='all', duration=30, action='start', start=None):
    return {'action':action,'revision':0,'scope':scope,'duration':duration,
            'reason':'System Upgrade','message':'Better chai is brewing.', 'start':start}
def policy(c):
    return {**BASE, 'maintenance_config': c}
def created(scope='all',duration=30):
    return policy(transition(BASE,start(scope,duration),NOW)[0])
def action(p,key,now=NOW,**kwargs):
    return transition(p,{'action':key,'revision':config(p)['revision'],**kwargs},now)

class MaintenanceTests(unittest.TestCase):
    def test_operational_default(self):
        self.assertFalse(status(BASE,'Public',NOW)['active'])
    def test_start_all(self):
        p=created()
        self.assertTrue(status(p,'Public',NOW)['active'])
        self.assertTrue(status(p,'Chaiwala',NOW)['active'])
        self.assertEqual(config(p)['end'],NOW+1800)
    def test_selective_scope(self):
        p=created('Chaiwala')
        self.assertFalse(status(p,'Public',NOW)['active'])
        self.assertTrue(status(p,'Chaiwala',NOW)['active'])
        self.assertTrue(status(p,None,NOW)['active'])
    def test_schedule_activates_at_start(self):
        c,_=transition(BASE,start(action='schedule',start=NOW+100),NOW)
        p=policy(c)
        self.assertTrue(status(p,'Public',NOW)['scheduled'])
        self.assertFalse(status(p,'Public',NOW)['active'])
        self.assertTrue(status(p,'Public',NOW+100)['active'])
    def test_schedule_cancel(self):
        c,_=transition(BASE,start(action='schedule',start=NOW+100),NOW)
        c,label=action(policy(c),'cancel')
        self.assertIn('cancelled',label)
        self.assertFalse(status(policy(c),'Public',NOW+100)['active'])
    def test_early_end(self):
        c,label=action(created(),'end',NOW+90)
        self.assertIn('Ended Early',label)
        self.assertIn('90s',label)
        self.assertFalse(status(policy(c),'Chaiwala',NOW+91)['active'])
        self.assertEqual(c['ended_at'],NOW+90)
    def test_estimate_overdue_does_not_reopen(self):
        s=status(created(),'Public',NOW+1801)
        self.assertTrue(s['active'])
        self.assertTrue(s['overdue'])
    def test_legacy_expiry_unchanged(self):
        c={'enabled':True,'start':NOW,'end':NOW+5,'scope':'all','message':'Old maintenance'}
        self.assertFalse(status(policy(c),'Public',NOW+6)['active'])
    def test_extend(self):
        c,_=action(created(),'extend',NOW+90,duration=15)
        self.assertEqual(c['end'],NOW+2700)
        self.assertEqual(c['start'],NOW)
    def test_extend_overdue(self):
        c,_=action(created(),'extend',NOW+2000,duration=15)
        self.assertEqual(c['end'],NOW+2900)
    def test_indefinite(self):
        p=created(duration=None)
        self.assertTrue(status(p,'Public',NOW+100000)['active'])
        with self.assertRaises(MaintenanceError): action(p,'extend',duration=15)
    def test_message_update_preserves_session(self):
        p=created()
        c,_=action(p,'update',NOW+5,reason='Bug Fixes',message='Updated')
        self.assertEqual(c['message'],'Updated')
        self.assertEqual(c['start'],NOW)
        self.assertEqual(c['end'],NOW+1800)
        self.assertEqual(c['revision'],2)
    def test_conflicting_revision(self):
        with self.assertRaises(MaintenanceError) as cm: transition(created(),start(),NOW)
        self.assertEqual(cm.exception.code,409)
    def test_invalid_input(self):
        for data in [None,[],start(scope='Admin'),start(duration=-1),start(duration=True),start(action='schedule',start=NOW-1),{**start(),'message':' '},{**start(),'revision':True}]:
            with self.subTest(data=data), self.assertRaises(MaintenanceError): transition(BASE,data,NOW)
    def test_end_requires_active(self):
        with self.assertRaises(MaintenanceError): action(BASE,'end')
    def test_existing_policy_preserved_and_json_roundtrip(self):
        p=created()
        serial=json.loads(json.dumps(p))
        self.assertEqual(serial['public_registration'],False)
        self.assertEqual(status(serial,'Chaiwala',NOW),status(p,'Chaiwala',NOW))
    def test_readiness_failed_query(self):
        class Result:
            def fetchone(self): return {'ok':1}
        class DB:
            def execute(self,sql):
                if 'business_data' in sql: raise RuntimeError('query failed')
                return Result()
        checks=readiness(lambda:DB())
        self.assertFalse(all(x['ok'] for x in checks))
        self.assertEqual(len(checks),7)
    def test_readiness_success(self):
        class Result:
            def fetchone(self): return {'ok':1}
        class DB:
            def execute(self,sql): return Result()
        self.assertTrue(all(x['ok'] for x in readiness(lambda:DB())))

if __name__=='__main__': unittest.main()
