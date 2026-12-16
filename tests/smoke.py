"""Read-only smoke checks against a running deployment; no demo records created."""
import json, sys, urllib.request, urllib.error
base=sys.argv[1].rstrip('/') if len(sys.argv)>1 else 'http://localhost:5173'
def get(path):
    with urllib.request.urlopen(base+path,timeout=10) as r: return r.status,r.headers,r.read()
for path in ['/api/health/live','/api/health/ready']:
    status,headers,body=get(path); assert status==200 and json.loads(body)['ok'] is True, path
    assert 'no-store' in headers.get('Cache-Control',''),path
status,_,body=get('/api/me'); assert json.loads(body)['user'] is None
for path in ['/manifest.webmanifest','/sw.js','/offline.html','/icon-192.png','/icon-512.png']:
    status,_,body=get(path); assert status==200 and body,path
assert json.loads(get('/manifest.webmanifest')[2])['display']=='standalone'
print('Read-only smoke checks passed')
