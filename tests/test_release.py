import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
from ghostbug.integration import execute,junit,sarif
from ghostbug import __version__

class ReleaseTests(unittest.TestCase):
    def test_version(self):
        r=subprocess.run([sys.executable,'-m','ghostbug','--version'],capture_output=True,text=True)
        self.assertEqual(r.returncode,0)
        self.assertEqual(r.stdout.strip(),__version__)
    def test_reports_xml_and_uri(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); f=p/'a #.json'
            f.write_text(json.dumps({'name':'test\u0001','inputs':{'x':[0,1]},'target':'0','oracle':'1'}))
            c=p/'config.json'
            c.write_text(json.dumps({'schema_version':1,'cases':[{'id':'case\u0002','kind':'expression','spec':f.name}]}))
            r,_=execute(c)
            self.assertEqual(ET.fromstring(junit(r)).attrib['failures'],'1')
            self.assertEqual(sarif(r)['runs'][0]['results'][0]['locations'][0]['physicalLocation']['artifactLocation']['uri'],'a%20%23.json')
    def test_incomplete_precedence_and_no_double_count(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);f=p/'s.json'
            f.write_text(json.dumps({'name':'mixed','inputs':{'x':[0,1]},'target':'0','oracle':'1//x'}))
            c=p/'c.json'
            c.write_text(json.dumps({'schema_version':1,'cases':[{'id':'case','kind':'expression','spec':f.name}]}))
            r,_=execute(c)
            self.assertEqual(r['status'],'incomplete')
            self.assertEqual(r['summary']['discrepancies'],1)
            xml=ET.fromstring(junit(r))
            self.assertEqual(xml.attrib['errors'],'1')
            self.assertEqual(xml.attrib['failures'],'0')
            self.assertEqual(len(sarif(r)['runs'][0]['results']),1)
            cmd=[sys.executable,'-m','ghostbug',str(f),'--fail-on-bug']
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
    def test_cli_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'spec.json'
            data=json.dumps({'inputs':{'x':[0,0]},'target':'0','oracle':'1'})
            p.write_text(data)
            r=subprocess.run([sys.executable,'-m','ghostbug',str(p),'--output',str(p)],capture_output=True)
            self.assertEqual(r.returncode,2)
            self.assertEqual(p.read_text(),data)
