import argparse
import json
from pathlib import Path
from statistics import median
from .engine import Spec, search


def main():
    p=argparse.ArgumentParser(description='GhostBug AI — guided differential testing')
    p.add_argument('spec',type=Path); p.add_argument('--budget',type=int,default=200)
    p.add_argument('--seed',type=int,default=7); p.add_argument('--strategy',choices=['guided','random','learned'],default='guided')
    p.add_argument('--benchmark',type=int,metavar='TRIALS'); p.add_argument('--output',type=Path)
    args=p.parse_args()
    try:
        if args.spec.stat().st_size>100_000: raise ValueError('Spec too large')
        spec=Spec.from_dict(json.loads(args.spec.read_text(encoding='utf-8')))
        if args.benchmark is not None:
            if not 1<=args.benchmark<=1000: raise ValueError('Trials must be 1–1000')
            result={}
            for strategy in ('guided','random'):
                runs=[search(spec,args.budget,args.seed+i,strategy) for i in range(args.benchmark)]
                hits=[r['counterexample']['test_number'] for r in runs if r['counterexample']]
                result[strategy]={'trials':len(runs),'hits':len(hits),'median_tests_to_first_hit_successful_runs_only':median(hits) if hits else None,'mean_branch_outcomes':sum(r['covered_outcomes'] for r in runs)/len(runs)}
            result={'spec':spec.name,'budget_per_trial':args.budget,'first_seed':args.seed,'strategies':result}
        else: result=search(spec,args.budget,args.seed,args.strategy)
    except (OSError,ValueError,KeyError,TypeError) as e: p.error(str(e))
    output=json.dumps(result,indent=2,ensure_ascii=False)+'\n'
    if args.output: args.output.write_text(output,encoding='utf-8')
    print(output,end='')

if __name__=='__main__': main()
