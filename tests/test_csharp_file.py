import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from ghostbug.csharp_file import analyze, parse_file

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/'examples'/'csharp'
def source(name): return (EX/name).read_text()
def single(body,signature='public static int F(int x)'):
    return 'public static class Demo { '+signature+' '+body+' }'

class CSharpFileTests(unittest.TestCase):
    def test_examples(self):
        r=analyze(source('Target.cs'),source('Oracle.cs'),json.loads(source('bounds.json')),200,7)
        self.assertEqual(r['methods_with_counterexamples'],2)
        self.assertEqual(r['method_count'],3)
        m={x['name']:x for x in r['methods']}
        self.assertEqual(m['Discount']['counterexample']['inputs'],{'amount':250})
        self.assertEqual(m['Shipping']['counterexample']['inputs'],{'weight':731,'orders':417})
        self.assertIsNone(m['Eligible']['counterexample'])
        self.assertGreater(m['Shipping']['target_line'],1)
    def test_namespace_and_comments(self):
        r=parse_file('namespace X.Y { internal static class A { /* comment */ static bool F(int x) => x > 0; } }')
        self.assertEqual(r['F'].return_type,'bool')
    def test_early_return(self):
        a=single('{ if (x==0) return 1; return 2; }')
        self.assertIn('if',parse_file(a)['F'].expression)
    def test_fail_closed(self):
        for body in ('{ int y=x; return y; }','{ while(x>0) return 1; return 2; }','=> x / 2;','=> true;','=> F(x);','=> x; } class Other {'):
            with self.subTest(body=body),self.assertRaises(ValueError):parse_file(single(body))
    def test_duplicate_and_overload(self):
        with self.assertRaises(ValueError):parse_file('static class X { static int F(int x)=>x; static int F(int x,int y)=>x+y; }')
    def test_signature_bounds_and_untested_methods(self):
        a=single('=> x;')
        with self.assertRaises(ValueError): analyze(a,single('=> y;',signature='static int F(int y)'),{'F':{'x':[0,1]}})
        with self.assertRaises(ValueError): analyze(a,a,{'F':{'y':[0,1]}})
        r=analyze(source('Target.cs'),source('Oracle.cs'),{'Eligible':{'age':[0,120]}})
        self.assertEqual(r['untested_target_methods'],['Discount','Shipping'])
    def test_cli_and_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'report.json'
            cmd=[sys.executable,'-m','ghostbug.csharp_file',str(EX/'Target.cs'),str(EX/'Oracle.cs'),str(EX/'bounds.json'),'--output',str(path)]
            r=subprocess.run(cmd,capture_output=True,text=True,cwd=ROOT)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(path.read_text())['methods_with_counterexamples'],2)
            r=subprocess.run(cmd+['--fail-on-bug'],capture_output=True,text=True,cwd=ROOT)
            self.assertEqual(r.returncode,1,r.stderr)
