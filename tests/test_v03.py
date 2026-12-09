import json
import tempfile
import unittest
import subprocess
import sys
from pathlib import Path
from ghostbug.engine import Spec, search
from ghostbug.shrink import minimize
from ghostbug.policy import load, save, validate

class VersionThreeTests(unittest.TestCase):
    def setUp(self):
        self.spec=Spec.from_dict({'inputs':{'x':[1,1000],'y':[-1000,1000]},'target':'0 if x>0 else 1','oracle':'1'})
    def test_simplifies_and_preserves_exact_outputs(self):
        bug={'inputs':{'x':999,'y':-999},'actual':('value','int',0),'expected':('value','int',1),'test_number':1}
        r=minimize(self.spec,bug)
        self.assertEqual(r['inputs'],{'x':1,'y':0})
        self.assertEqual(r['score'],1)
        self.assertEqual(self.spec.target.run(r['inputs'])[0],bug['actual'])
        self.assertEqual(self.spec.oracle.run(r['inputs'])[0],bug['expected'])
    def test_bounded_and_rejects_nonreproducing_case(self):
        bug={'inputs':{'x':999,'y':-999},'actual':('value','int',0),'expected':('value','int',1),'test_number':1}
        self.assertLessEqual(minimize(self.spec,bug,1)['shrink_attempts'],1)
        with self.assertRaises(ValueError): minimize(self.spec,{**bug,'actual':('value','int',99)})
    def test_policy_roundtrip_and_resume(self):
        initial=search(self.spec,20,7,'learned')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'policy.json'
            self.assertIsNone(load(path))
            save(path,initial['policy'])
            prior=load(path)
            self.assertEqual(prior,initial['policy'])
            resumed=search(self.spec,30,7,'learned',prior_policy=prior)
            self.assertEqual(resumed['prior_policy_uses'],20)
            self.assertEqual(sum(a['uses'] for a in resumed['policy'].values()),50)
            self.assertEqual(prior,initial['policy'])
    def test_bad_policy_rejected(self):
        for p in ({},{'random':{'uses':-1,'reward':0}}):
            with self.assertRaises(ValueError): validate(p)
    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'spec.json'
            p.write_text(json.dumps({'inputs':{'x':[1,2]},'target':'0','oracle':'1'}))
            cmd=[sys.executable,'-m','ghostbug',str(p),'--budget','2','--shrink']
            normal=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(normal.returncode,0,normal.stderr)
            self.assertIn('minimized_counterexample',json.loads(normal.stdout))
            gate=subprocess.run(cmd+['--fail-on-bug'],capture_output=True,text=True)
            self.assertEqual(gate.returncode,1)
