"""Controlled discovery benchmark; the real Hypothesis library is an optional dependency."""
import argparse
import itertools
import json
import math
import platform
import random
import time
from pathlib import Path
from statistics import median

from .engine import Spec, search
from . import __version__

METHODS=('random','boundary','guided','learned','hypothesis')

def scan(spec, cases, budget):
    seen=set(); covered=set(); first=None; count=0; invalid=0
    for case in itertools.islice(cases,budget):
        case=tuple(case); seen.add(case); count+=1
        data=dict(zip(spec.bounds,case))
        actual,trace=spec.target.run(data); expected,_=spec.oracle.run(data)
        for key,(dt,df) in trace.items():
            if dt==0: covered.add((key,True))
            if df==0: covered.add((key,False))
        if expected[0]=='error': invalid+=1
        elif actual!=expected and first is None: first=count
    return {'executed':count,'unique_inputs':len(seen),'first_hit':first,
            'covered_outcomes':len(covered),'invalid_oracle_cases':invalid}

def boundary_cases(spec,budget,seed):
    """Same target constants and boundary values as Ghost Search, without feedback."""
    rng=random.Random(seed)
    ranges=list(spec.bounds.values()); values=[]
    for lo,hi in ranges:
        candidates={lo,hi,0,1,-1,(lo+hi)//2}
        for c in spec.target.constants: candidates.update((c-1,c,c+1))
        values.append(sorted(v for v in candidates if lo<=v<=hi))
    size=math.prod(map(len,values))
    def decode(index,dimensions):
        result=[]
        for dim in reversed(dimensions):
            index,offset=divmod(index,len(dim));result.append(dim[offset])
        return tuple(reversed(result))
    # Sample without replacement without materializing the Cartesian product.
    def indices(n,k):
        swaps={}
        for i in range(k):
            j=rng.randrange(i,n)
            yield swaps.get(j,j)
            swaps[j]=swaps.get(i,i)
    seen=set(); target=min(budget,math.prod(hi-lo+1 for lo,hi in ranges))
    for ix in indices(size,min(target,size)):
        case=decode(ix,values);seen.add(case);yield case
    # Fill remaining budget uniformly from the full domain.
    full=[range(lo,hi+1) for lo,hi in ranges]; full_size=math.prod(map(len,full))
    for ix in indices(full_size,min(full_size,target+len(seen))):
        if len(seen)>=target:break
        case=decode(ix,full)
        if case not in seen:seen.add(case);yield case

def hypothesis_cases(spec,budget,seed):
    from hypothesis import given, settings, seed as set_seed, Phase, strategies as st
    generated=[]
    @set_seed(seed)
    @settings(max_examples=budget,database=None,deadline=None,phases=[Phase.generate])
    @given(st.tuples(*(st.integers(min_value=lo,max_value=hi) for lo,hi in spec.bounds.values())))
    def collect(case):
        # Record rather than assert: compare all generators under the same discovery-only budget.
        # This disables failure replay/shrinking and does not benchmark normal full Hypothesis testing.
        if len(generated)<budget: generated.append(case)
    collect()
    return generated

def trial(spec,method,budget,seed):
    start=time.perf_counter()
    if method in ('random','guided','learned'):
        r=search(spec,budget,seed,method)
        result={'executed':r['executed'],'unique_inputs':r['executed'],
                'first_hit':r['counterexample']['test_number'] if r['counterexample'] else None,
                'covered_outcomes':r['covered_outcomes'],'invalid_oracle_cases':r['invalid_oracle_cases']}
    elif method=='boundary':
        result=scan(spec,boundary_cases(spec,budget,seed),budget)
    elif method=='hypothesis':
        result=scan(spec,hypothesis_cases(spec,budget,seed),budget)
    else: raise ValueError('Unknown benchmark method')
    result['seconds']=round(time.perf_counter()-start,6)
    return result

def run_suite(suite,budget=150,trials=10,seed=7,methods=METHODS):
    if type(budget) is not int or not 1<=budget<=5000 or type(trials) is not int or not 1<=trials<=100:
        raise ValueError('Budget 1–5000, trials 1–100')
    if not isinstance(suite,list) or not 1<=len(suite)<=50: raise ValueError('Suite requires 1–50 cases')
    if not methods or len(set(methods))!=len(methods) or any(m not in METHODS for m in methods):
        raise ValueError('Invalid methods')
    if budget*trials*len(suite)*len(methods)>2_000_000: raise ValueError('Total budget exceeds 2 million')
    import importlib.metadata
    cases=[]; names=set()
    for entry in suite:
        spec=Spec.from_dict(entry)
        if spec.name in names: raise ValueError('Duplicate case name')
        names.add(spec.name)
        if type(entry.get('has_bug')) is not bool: raise ValueError('has_bug must be Boolean')
        case={'name':spec.name,'has_bug':entry['has_bug'],'methods':{}}
        for method in methods:
            runs=[dict(seed=seed+i,**trial(spec,method,budget,seed+i)) for i in range(trials)]
            hits=[r['first_hit'] for r in runs if r['first_hit'] is not None]
            case['methods'][method]={'hits':len(hits),'trials':trials,
                'median_first_hit_successful_only':median(hits) if hits else None,
                'mean_executed':sum(r['executed'] for r in runs)/trials,
                'mean_unique_inputs':sum(r['unique_inputs'] for r in runs)/trials,
                'mean_covered_outcomes':sum(r['covered_outcomes'] for r in runs)/trials,
                'median_seconds':median(r['seconds'] for r in runs),'runs':runs}
        cases.append(case)
    summary={}
    for method in methods:
        positive=[c['methods'][method] for c in cases if c['has_bug']]
        negative=[c['methods'][method] for c in cases if not c['has_bug']]
        summary[method]={'bug_discoveries':sum(c['hits'] for c in positive),
            'bug_trials':len(positive)*trials,'control_discrepancies':sum(c['hits'] for c in negative),
            'control_trials':len(negative)*trials}
    return {'ghostbug_version':__version__,'python':platform.python_version(),
            'hypothesis_version':importlib.metadata.version('hypothesis') if 'hypothesis' in methods else None,
            'budget_per_trial':budget,'trials_per_case':trials,'first_seed':seed,
            'methods':list(methods),'summary':summary,'cases':cases}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('suite',type=Path);p.add_argument('--budget',type=int,default=150)
    p.add_argument('--trials',type=int,default=10);p.add_argument('--seed',type=int,default=7)
    p.add_argument('--output',type=Path);a=p.parse_args()
    try:
        if a.suite.stat().st_size>100000: raise ValueError('Suite too large')
        if a.output and a.output.resolve()==a.suite.resolve(): raise ValueError('Output must differ from suite')
        result=run_suite(json.loads(a.suite.read_text(encoding='utf-8')),a.budget,a.trials,a.seed)
        output=json.dumps(result,indent=2)+'\n'
        if a.output:a.output.write_text(output,encoding='utf-8')
        print(json.dumps(result['summary'],indent=2))
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:p.error(str(e))

if __name__=='__main__':main()
