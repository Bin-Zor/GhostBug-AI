import unittest
import json
import threading
import urllib.request
import urllib.error
from http.server import HTTPServer
from ghostbug.csharp import translate
from ghostbug.dashboard import prepare, regression, Handler
from ghostbug.engine import Expression, search

SPEC={'inputs':{'x':[0,10]},'target':'x > 5 ? 1 : 0','oracle':'x >= 5 ? 1 : 0'}
DATA={'language':'csharp','spec':SPEC,'budget':11,'strategy':'learned'}

class UpgradeTests(unittest.TestCase):
    def test_csharp_conditional(self):
        _,s,*_=prepare(DATA)
        self.assertEqual(s.target.run({'x':5})[0],('value','int',0))
        self.assertEqual(s.oracle.run({'x':5})[0],('value','int',1))
    def test_csharp_precedence(self):
        expr=Expression(translate('x + 2 * 3 == 7 && !false ? 9 : 1',{'x'}),{'x'})
        self.assertEqual(expr.run({'x':1})[0],('value','int',9))
    def test_csharp_nested(self):
        expr=Expression(translate('x < 0 ? 1 : x == 0 ? 2 : 3',{'x'}),{'x'})
        self.assertEqual([expr.run({'x':i})[0][-1] for i in [-1,0,1]],[1,2,3])
    def test_csharp_rejects_unsupported_and_invalid_types(self):
        for code in ('System.IO.File','x / 2','x % 3','x;','x && true','x ? 1 : 0','true + 1'):
            with self.subTest(code=code),self.assertRaises(ValueError): translate(code,{'x'})
    def test_policy_progress_and_regression(self):
        src,s,budget,seed,strategy=prepare(DATA); events=[]
        r=search(s,budget,seed,strategy,events.append)
        self.assertEqual(r['counterexample']['inputs'],{'x':5})
        self.assertEqual(sum(a['uses'] for a in r['policy'].values()),r['executed'])
        self.assertEqual(events[-1]['executed'],11)
        test=regression(src,r)
        compile(test,'test_regression.py','exec')
        self.assertIn("EXPECTED = ('value', 'int', 1)",test)
        self.assertEqual(r,search(s,budget,seed,strategy))
    def test_budget_limit(self):
        with self.assertRaises(ValueError): prepare({**DATA,'budget':5001})

class HttpTests(unittest.TestCase):
    def setUp(self):
        self.server=HTTPServer(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.base=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
    def test_dashboard(self):
        with urllib.request.urlopen(self.base,timeout=5) as r:
            self.assertIn(b'GhostBug AI',r.read());self.assertEqual(r.status,200)
    def test_stream(self):
        req=urllib.request.Request(self.base+'/api/search',data=json.dumps(DATA).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=5) as r:
            events=[json.loads(line) for line in r]
        self.assertEqual(events[0]['event'],'progress')
        self.assertEqual(events[-1]['event'],'result')
        self.assertEqual(events[-1]['data']['counterexample']['inputs'],{'x':5})
        self.assertIn('test_counterexample',events[-1]['regression'])
    def test_origin_guard(self):
        req=urllib.request.Request(self.base+'/api/search',data=b'{}',headers={'Content-Type':'application/json','Origin':'https://example.test'})
        with self.assertRaises(urllib.error.HTTPError) as cm: urllib.request.urlopen(req,timeout=5)
        self.assertEqual(cm.exception.code,403)
    def test_bad_request(self):
        req=urllib.request.Request(self.base+'/api/search',data=b'{}',headers={'Content-Type':'application/json'})
        with self.assertRaises(urllib.error.HTTPError) as cm: urllib.request.urlopen(req,timeout=5)
        self.assertEqual(cm.exception.code,400)
