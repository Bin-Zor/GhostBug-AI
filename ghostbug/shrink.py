"""Bounded greedy simplification of a counterexample; not a global minimizer."""
def minimize(spec, bug, budget=200):
    if type(budget) is not int or not 1<=budget<=2000:
        raise ValueError('Shrink budget must be 1–2000')
    case=dict(bug['inputs'])
    # Preserve the exact observed result pair, not just any discrepancy.
    expected=tuple(bug['expected']); actual=tuple(bug['actual'])
    if spec.target.run(case)[0]!=actual or spec.oracle.run(case)[0]!=expected or actual==expected or expected[0]=='error':
        raise ValueError('Counterexample does not reproduce')
    original=dict(case); attempts=0
    score=lambda v:sum(abs(x) for x in v.values())
    while attempts<budget:
        changed=False
        for key,(lo,hi) in spec.bounds.items():
            value=case[key]
            zero=max(lo,min(hi,0))
            middle=zero+(value-zero)//2
            step=value-1 if value>zero else value+1
            choices=sorted({zero,middle,step,lo,hi},key=lambda x:(abs(x),x))
            for v in choices:
                if attempts>=budget: break
                if not lo<=v<=hi or abs(v)>=abs(value): continue
                candidate={**case,key:v}
                attempts+=1
                if spec.target.run(candidate)[0]==actual and spec.oracle.run(candidate)[0]==expected:
                    case=candidate; changed=True; break
        if not changed: break
    _,trace=spec.target.run(case)
    return {'inputs':case,'actual':actual,'expected':expected,'test_number':bug['test_number'],
            'trace':{k:{'true_distance':v[0],'false_distance':v[1]} for k,v in trace.items()},
            'original_inputs':original,'original_score':score(original),'score':score(case),
            'shrink_attempts':attempts,'shrink_budget':budget}
