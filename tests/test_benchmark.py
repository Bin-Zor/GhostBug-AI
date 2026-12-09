import unittest
from ghostbug.engine import Spec
from ghostbug.benchmark import boundary_cases, run_suite, trial

CASE={'name':'Threshold','has_bug':True,'inputs':{'x':[0,9]},'target':'0 if x==5 else 1','oracle':'1'}
CONTROL={**CASE,'name':'Control','has_bug':False,'target':'1'}

class BenchmarkTests(unittest.TestCase):
    def test_boundary_full_domain_no_duplicates(self):
        spec=Spec.from_dict(CASE)
        cases=list(boundary_cases(spec,20,7))
        self.assertEqual(len(cases),10)
        self.assertEqual(set(cases),{(i,) for i in range(10)})
    def test_large_cartesian_product(self):
        s=Spec.from_dict({'inputs':{f'x{i}':[-1000000,1000000] for i in range(8)},'target':'x0==42','oracle':'False'})
        cases=list(boundary_cases(s,30,7))
        self.assertEqual(len(set(cases)),30)
    def test_baselines_and_controls(self):
        result=run_suite([CASE,CONTROL],10,2,7,('random','boundary','guided','learned'))
        for m in result['summary'].values():
            self.assertEqual(m['bug_discoveries'],2)
            self.assertEqual(m['control_discrepancies'],0)
    def test_budget_and_determinism(self):
        s=Spec.from_dict(CASE)
        a=trial(s,'boundary',3,9);b=trial(s,'boundary',3,9)
        self.assertLessEqual(a['executed'],3)
        self.assertEqual({k:v for k,v in a.items() if k!='seconds'},{k:v for k,v in b.items() if k!='seconds'})
        with self.assertRaises(ValueError):run_suite([CASE],0)
    def test_hypothesis_real_library(self):
        try:import hypothesis
        except ImportError:self.skipTest('Optional benchmark dependency not installed')
        s=Spec.from_dict(CASE)
        r=trial(s,'hypothesis',10,7)
        self.assertGreater(r['executed'],0)
        self.assertLessEqual(r['executed'],10)
        self.assertLessEqual(r['unique_inputs'],r['executed'])
