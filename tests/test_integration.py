import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from ghostbug.integration import execute,junit,sarif,main

ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/'examples'/'ci'/'config.json'

class IntegrationTests(unittest.TestCase):
    def test_demo_reports(self):
        r,_=execute(DEMO)
        self.assertEqual(r['status'],'discrepancy')
        self.assertEqual(r['summary']['discrepancies'],2)
        self.assertEqual(r['summary']['methods'],3)
        x=ET.fromstring(junit(r))
        self.assertEqual(x.attrib['failures'],'2')
        s=sarif(r)
        self.assertEqual(s['version'],'2.1.0')
        results=s['runs'][0]['results']
        self.assertEqual(len(results),2)
        self.assertTrue(any('region' in a['locations'][0]['physicalLocation'] for a in results))
    def test_exit_and_artifacts(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            status=main([str(DEMO),'--json',str(p/'out.json'),'--junit',str(p/'out.xml'),'--sarif',str(p/'out.sarif')])
            self.assertEqual(status,1)
            self.assertEqual(json.loads((p/'out.json').read_text())['summary']['discrepancies'],2)
            self.assertTrue((p/'out.xml').exists() and (p/'out.sarif').exists())
    def test_clean_invalid_oracle_and_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); config=p/'config.json';spec=p/'spec.json'
            case={'id':'one','kind':'expression','spec':'spec.json'}
            config.write_text(json.dumps({'schema_version':1,'cases':[case]}))
            value={'name':'test','inputs':{'x':[0,0]},'target':'1','oracle':'1'}
            spec.write_text(json.dumps(value))
            self.assertEqual(main([str(config)]),0)
            spec.write_text(json.dumps({**value,'oracle':'1//x'}))
            self.assertEqual(main([str(config)]),2)
            config.write_text(json.dumps({'schema_version':1,'cases':[{**case,'spec':'../bad.json'}]}))
            with self.assertRaises(ValueError):execute(config)
    def test_input_protection(self):
        with self.assertRaises(SystemExit) as cm:main([str(DEMO),'--json',str(DEMO)])
        self.assertEqual(cm.exception.code,2)
    def test_unselected_methods_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            code='static class X { static int A(int x)=>x; static int B(int x)=>x; }'
            (p/'t.cs').write_text(code);(p/'r.cs').write_text(code)
            (p/'b.json').write_text('{"A":{"x":[0,1]}}')
            (p/'c.json').write_text(json.dumps({'schema_version':1,'cases':[{'id':'test','kind':'csharp','target':'t.cs','oracle':'r.cs','bounds':'b.json'}]}))
            r,_=execute(p/'c.json')
            self.assertEqual(r['status'],'incomplete')
            self.assertEqual(r['summary']['untested_methods'],1)
            self.assertEqual(ET.fromstring(junit(r)).attrib['errors'],'1')
