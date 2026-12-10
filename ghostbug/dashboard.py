"""Local-only HTTP dashboard; expressions are never executed as arbitrary code."""
import argparse
import json
import socket
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from .engine import Spec, search
from .csharp import translate
from .shrink import minimize

ROOT=Path(__file__).with_name('web')
ASSETS={'/':('index.html','text/html'),'/app.js':('app.js','application/javascript'),'/style.css':('style.css','text/css')}

def prepare(data):
    if not isinstance(data,dict): raise ValueError('Expected JSON object')
    spec=data['spec']
    if not isinstance(spec,dict): raise ValueError('Expected specification object')
    spec=dict(spec)
    lang=data.get('language','python')
    if lang=='csharp':
        bounds=spec['inputs']
        if not isinstance(bounds,dict): raise ValueError('Expected input bounds')
        for key in ('target','oracle'): spec[key]=translate(spec[key],bounds)
    elif lang!='python': raise ValueError('Unknown language')
    budget=data.get('budget',200); seed=data.get('seed',7); strategy=data.get('strategy','guided')
    if type(budget) is not int or not 1<=budget<=5000: raise ValueError('Dashboard budget: 1–5000')
    if type(seed) is not int or abs(seed)>2**31: raise ValueError('Invalid seed')
    if strategy not in ('guided','random','learned'): raise ValueError('Unknown strategy')
    return spec,Spec.from_dict(spec),budget,seed,strategy

def regression(spec,result):
    bug=result.get('minimized_counterexample') or result['counterexample']
    if not bug: return None
    # Export an executable unittest; the expected tuple is fixed at discovery time.
    return ("import unittest\nfrom ghostbug.engine import Spec\n\n"
            "SPEC = "+repr(spec)+"\nCASE = "+repr(bug['inputs'])+"\n"
            "EXPECTED = "+repr(bug['expected'])+"\n\n"
            "class RegressionTest(unittest.TestCase):\n"
            "    def test_counterexample(self):\n"
            "        actual, _ = Spec.from_dict(SPEC).target.run(CASE)\n"
            "        self.assertEqual(actual, EXPECTED)\n\n"
            "if __name__ == '__main__':\n    unittest.main()\n")

class Handler(BaseHTTPRequestHandler):
    timeout = 5
    server_version = 'GhostBug'
    sys_version = ''

    def authorized(self):
        port=self.server.server_port
        hosts={f'127.0.0.1:{port}',f'localhost:{port}'}
        return self.headers.get('Host') in hosts and self.headers.get('Origin') in {None,*('http://'+h for h in hosts)}

    def headers_for(self,status,kind,size=None):
        self.send_response(status); self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        if size is not None: self.send_header('Content-Length',str(size))
        self.end_headers()

    def reply(self,status,data,kind='application/json'):
        payload=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.headers_for(status,kind,len(payload)); self.wfile.write(payload)

    def do_GET(self):
        if not self.authorized(): return self.reply(403,{'error':'Local requests only'})
        if self.path not in ASSETS: return self.reply(404,{'error':'Not found'})
        name,kind=ASSETS[self.path]
        self.reply(200,(ROOT/name).read_bytes(),kind)

    def do_POST(self):
        if not self.authorized(): return self.reply(403,{'error':'Local requests only'})
        if self.path!='/api/search': return self.reply(404,{'error':'Not found'})
        if self.headers.get_content_type()!='application/json': return self.reply(415,{'error':'JSON required'})
        try:
            if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1:
                return self.reply(400,{'error':'One Content-Length required; transfer encoding not supported'})
            n=int(self.headers.get('Content-Length','0'))
            if not 1<=n<=20000: return self.reply(413,{'error':'Body too large or empty'})
            body=self.rfile.read(n)
            if len(body)!=n: return self.reply(400,{'error':'Incomplete body'})
            source,spec,budget,seed,strategy=prepare(json.loads(body))
        except socket.timeout:
            self.close_connection=True
            return
        except (ValueError,TypeError,KeyError,UnicodeError,RecursionError) as exc:
            return self.reply(400,{'error':str(exc)})
        self.headers_for(200,'application/x-ndjson')
        def send(obj):
            self.wfile.write((json.dumps(obj)+'\n').encode()); self.wfile.flush()
        try:
            result=search(spec,budget,seed,strategy,lambda p:send({'event':'progress','data':p}))
            if result['counterexample']:
                result['minimized_counterexample']=minimize(spec,result['counterexample'])
            send({'event':'result','data':result,'regression':regression(source,result)})
        except (BrokenPipeError,ConnectionResetError):
            pass

def main():
    parser=argparse.ArgumentParser(description='GhostBug local dashboard')
    parser.add_argument('--port',type=int,default=8090); args=parser.parse_args()
    with HTTPServer(('127.0.0.1',args.port),Handler) as server:
        print(f'GhostBug dashboard: http://127.0.0.1:{server.server_port}',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass

if __name__=='__main__': main()
