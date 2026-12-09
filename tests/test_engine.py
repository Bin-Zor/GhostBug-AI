import ast
import json
import unittest
from pathlib import Path
from ghostbug.engine import Expression, Spec, distances, search, CMP

ROOT=Path(__file__).resolve().parents[1]

def spec(name):
    return Spec.from_dict(json.loads((ROOT/'examples'/f'{name}.json').read_text()))

class EngineTests(unittest.TestCase):
    def test_distance_truth_consistency(self):
        for op,compare in CMP.items():
            for a in range(-4,5):
                for b in range(-4,5):
                    dt,df=distances(op,a,b)
                    self.assertGreaterEqual(dt,0); self.assertGreaterEqual(df,0)
                    self.assertEqual(dt==0,compare(a,b)); self.assertEqual(df==0,not compare(a,b))
    def test_short_circuit(self):
        v,trace=Expression('x == 0 or 10 // x > 2',{'x'}).run({'x':0})
        self.assertEqual(v,('value','bool',True)); self.assertEqual(len(trace),1)
    def test_reject_unsafe_syntax(self):
        for s in ['__import__("os")','x.real','[x for x in (1,)]','x ** 100','x < 2 < 3','unknown','1.5']:
            with self.subTest(s=s),self.assertRaises(ValueError): Expression(s,{'x'})
    def test_determinism(self):
        self.assertEqual(search(spec('shipping'),200,7),search(spec('shipping'),200,7))
    def test_rare_bug(self):
        r=search(spec('shipping'),200,7)
        self.assertEqual(r['counterexample']['inputs'],{'weight':731,'orders':417})
    def test_off_by_one(self):
        self.assertEqual(search(spec('discount'),100,7)['counterexample']['inputs']['amount'],250)
    def test_exception(self):
        r=search(spec('division'),100,7)
        self.assertEqual(r['counterexample']['actual'],('error','ZeroDivisionError'))
    def test_equal_implementations(self):
        s=Spec.from_dict({'inputs':{'x':[0,9]},'target':'x+1','oracle':'x+1'})
        for strategy in ['guided','random']:
            r=search(s,100,2,strategy); self.assertIsNone(r['counterexample']); self.assertEqual(r['executed'],10)
    def test_oracle_errors_not_claimed_as_bugs(self):
        s=Spec.from_dict({'inputs':{'x':[0,0]},'target':'1','oracle':'1//x'})
        r=search(s,10); self.assertIsNone(r['counterexample']); self.assertEqual(r['invalid_oracle_cases'],1)
    def test_invalid_budget(self):
        with self.assertRaises(ValueError): search(spec('discount'),0)
    def test_invalid_bounds(self):
        with self.assertRaises(ValueError): Spec.from_dict({'inputs':{'x':[1,0]},'target':'x','oracle':'x'})
    def test_type_mismatch(self):
        s=Spec.from_dict({'inputs':{'x':[0,0]},'target':'True','oracle':'1'})
        self.assertIsNotNone(search(s)['counterexample'])
if __name__=='__main__': unittest.main()
