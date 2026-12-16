"""Non-mutating HTTP checks. Run against local/staging only."""
import sys, urllib.request, urllib.error, json
base=(sys.argv[1] if len(sys.argv)>1 else 'http://localhost:5173').rstrip('/')
def check(path, expected, data=None, headers=None):
    req=urllib.request.Request(base+path,data=data,headers=headers or {})
    try: r=urllib.request.urlopen(req,timeout=10)
    except urllib.error.HTTPError as e: r=e
    with r:
        assert r.status==expected,(path,r.status,expected)
        assert 'no-store' in r.headers.get('Cache-Control',''),path
        assert r.headers.get('X-Content-Type-Options')=='nosniff',path
        assert r.headers.get('X-Request-ID'),path
        json.loads(r.read())
    print('PASS',path,expected)
check('/api/admin/users',401)
check('/api/admin/accounts',403)
check('/api/business/data',403)
check('/api/social/posts',401)
check('/api/operations/support',401)
check('/api/logout',403,b'{}',{'Content-Type':'application/json'})
check('/api/logout',403,b'{}',{'Content-Type':'application/json','X-Chaiwala':'1','Origin':'https://invalid.example'})
check('/api/logout',400,b'[]',{'Content-Type':'application/json','X-Chaiwala':'1'})
