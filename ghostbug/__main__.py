import argparse
import json
from pathlib import Path
from statistics import median
from .engine import Spec, search
from . import __version__
from .shrink import minimize
from .policy import load, save


def main():
    p=argparse.ArgumentParser(description='GhostBug AI — guided differential testing')
    p.add_argument('--version',action='version',version=__version__)
    p.add_argument('spec',type=Path); p.add_argument('--budget',type=int,default=200)
    p.add_argument('--seed',type=int,default=7); p.add_argument('--strategy',choices=['guided','random','learned'],default='guided')
    p.add_argument('--benchmark',type=int,metavar='TRIALS'); p.add_argument('--output',type=Path)
    p.add_argument('--shrink',action='store_true',help='Simplify counterexample with a separate 200-test budget')
    p.add_argument('--policy-file',type=Path,help='Opt-in local policy state for learned strategy')
    p.add_argument('--fail-on-bug',action='store_true',help='Exit 1 when a counterexample is found')
    args=p.parse_args()
    try:
        if args.output and args.output.resolve()==args.spec.resolve(): raise ValueError('Output must not overwrite input spec')
        if args.benchmark is not None and (args.fail_on_bug or args.shrink): raise ValueError('Benchmark mode does not support CI gate or shrinking')
        if args.benchmark is not None and args.budget*args.benchmark*2>2_000_000: raise ValueError('Combined benchmark budget exceeds 2 million')
        if args.spec.stat().st_size>100_000: raise ValueError('Spec too large')
        spec=Spec.from_dict(json.loads(args.spec.read_text(encoding='utf-8')))
        if args.policy_file and (args.strategy!='learned' or args.benchmark is not None):
            raise ValueError('Policy file requires learned strategy and no benchmark')
        if args.benchmark is not None:
            if not 1<=args.benchmark<=1000: raise ValueError('Trials must be 1–1000')
            result={}
            for strategy in ('guided','random'):
                runs=[search(spec,args.budget,args.seed+i,strategy) for i in range(args.benchmark)]
                hits=[r['counterexample']['test_number'] for r in runs if r['counterexample']]
                result[strategy]={'trials':len(runs),'hits':len(hits),'median_tests_to_first_hit_successful_runs_only':median(hits) if hits else None,'mean_branch_outcomes':sum(r['covered_outcomes'] for r in runs)/len(runs)}
            result={'spec':spec.name,'budget_per_trial':args.budget,'first_seed':args.seed,'strategies':result}
        else:
            if args.policy_file and args.policy_file.resolve() in {args.spec.resolve(), args.output.resolve() if args.output else None}:
                raise ValueError('Policy file must differ from spec and output')
            prior=load(args.policy_file) if args.policy_file else None
            result=search(spec,args.budget,args.seed,args.strategy,prior_policy=prior)
            if args.policy_file: save(args.policy_file,result['policy'])
            if args.shrink and result['counterexample']:
                result['minimized_counterexample']=minimize(spec,result['counterexample'])
    except (OSError,ValueError,KeyError,TypeError) as e: p.error(str(e))
    output=json.dumps(result,indent=2,ensure_ascii=False)+'\n'
    if args.output: args.output.write_text(output,encoding='utf-8')
    print(output,end='')
    if args.fail_on_bug:
        if result.get('invalid_oracle_cases'): raise SystemExit(2)
        if result.get('counterexample'): raise SystemExit(1)

if __name__=='__main__': main()
