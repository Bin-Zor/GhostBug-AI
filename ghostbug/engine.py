"""Restricted expression interpreter and adaptive test generation (no eval/exec)."""
import ast
import operator
import random
from dataclasses import dataclass

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
CMP = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
       ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
LIMIT = 10**12


def distances(op, a, b):
    """Integer distance to satisfying / falsifying a comparison."""
    if op is ast.Eq: return abs(a-b), int(a == b)
    if op is ast.NotEq: return int(a == b), abs(a-b)
    if op is ast.Lt: return max(0,a-b+1), max(0,b-a)
    if op is ast.LtE: return max(0,a-b), max(0,b-a+1)
    if op is ast.Gt: return distances(ast.Lt,b,a)
    return distances(ast.LtE,b,a)


class Expression:
    def __init__(self, source, names):
        if not isinstance(source,str) or len(source)>2000: raise ValueError('Expression length exceeds limit')
        try: self.root = ast.parse(source, mode='eval').body
        except (SyntaxError, RecursionError) as e: raise ValueError('Invalid expression') from e
        nodes = list(ast.walk(self.root))
        if len(nodes)>150: raise ValueError('Expression too complex')
        allowed = (ast.Constant,ast.Name,ast.Load,ast.BinOp,ast.UnaryOp,ast.USub,ast.UAdd,ast.Not,
                   ast.BoolOp,ast.And,ast.Or,ast.Compare,ast.IfExp,*OPS,*CMP)
        for n in nodes:
            if not isinstance(n,allowed): raise ValueError(f'Unsupported syntax: {type(n).__name__}')
            if isinstance(n,ast.Name) and n.id not in names: raise ValueError(f'Unknown variable {n.id}')
            if isinstance(n,ast.Constant) and (type(n.value) not in (int,bool) or abs(n.value)>LIMIT):
                raise ValueError('Only bounded integer and Boolean constants allowed')
            if isinstance(n,ast.Compare) and len(n.ops)!=1: raise ValueError('Use separate comparisons with and')
        self.ids = {id(n):f'B{i+1}:{ast.unparse(n)}' for i,n in enumerate(n for n in nodes if isinstance(n,ast.Compare))}
        self.constants = {n.value for n in nodes if isinstance(n,ast.Constant) and type(n.value) is int}

    def run(self, values):
        trace = {}
        def visit(n):
            if isinstance(n,ast.Constant): return n.value
            if isinstance(n,ast.Name): return values[n.id]
            if isinstance(n,ast.IfExp): return visit(n.body if visit(n.test) else n.orelse)
            if isinstance(n,ast.UnaryOp):
                v=visit(n.operand)
                return not v if isinstance(n.op,ast.Not) else -v if isinstance(n.op,ast.USub) else +v
            if isinstance(n,ast.BoolOp):
                v=visit(n.values[0])
                for child in n.values[1:]:
                    if (isinstance(n.op,ast.And) and not v) or (isinstance(n.op,ast.Or) and v): break
                    v=visit(child)
                return v
            if isinstance(n,ast.Compare):
                a,b=visit(n.left),visit(n.comparators[0]); op=type(n.ops[0]); dt,df=distances(op,a,b)
                trace[self.ids[id(n)]]=(dt,df)
                return CMP[op](a,b)
            if isinstance(n,ast.BinOp):
                v=OPS[type(n.op)](visit(n.left),visit(n.right))
                if abs(v)>LIMIT: raise OverflowError('Interpreter arithmetic limit')
                return v
            raise ValueError('Unsupported node')
        try:
            v=visit(self.root)
            return ('value',type(v).__name__,v),trace
        except (ZeroDivisionError,OverflowError) as e:
            return ('error',type(e).__name__),trace


@dataclass
class Spec:
    name: str
    bounds: dict
    target: Expression
    oracle: Expression

    @classmethod
    def from_dict(cls, data):
        bounds=data['inputs']
        if not isinstance(bounds,dict) or not 1<=len(bounds)<=8: raise ValueError('Use 1–8 inputs')
        for k,r in bounds.items():
            if not isinstance(k,str) or not k.isidentifier() or not isinstance(r,list) or len(r)!=2 or any(type(v) is not int or abs(v)>10**6 for v in r) or r[0]>r[1]:
                raise ValueError('Invalid integer bounds')
        return cls(str(data.get('name','unnamed')),bounds,Expression(data['target'],bounds),Expression(data['oracle'],bounds))


def search(spec, budget=200, seed=7, strategy='guided', on_progress=None, prior_policy=None):
    if type(budget) is not int or not 1<=budget<=100000: raise ValueError('Budget must be 1–100000')
    if strategy not in ('guided','random','learned'): raise ValueError('Unknown strategy')
    rng=random.Random(seed); names=list(spec.bounds); ranges=list(spec.bounds.values())
    archive={}; covered=set(); seen=set(); first=None; executed=0; invalid_oracle=0
    arms = ('random', 'boundary', 'local')
    policy = {arm: {'uses': 0, 'reward': 0.0} for arm in arms}
    if prior_policy is not None:
        if strategy != 'learned': raise ValueError('Prior policy requires learned strategy')
        from .policy import validate
        policy = validate(prior_policy)
    prior_uses = sum(a['uses'] for a in policy.values())
    chosen = None
    def random_case(): return tuple(rng.randint(lo,hi) for lo,hi in ranges)
    interesting=[]
    for lo,hi in ranges:
        vals={lo,hi,0,1,-1,(lo+hi)//2}
        for c in spec.target.constants: vals.update((c-1,c,c+1))
        interesting.append(sorted(v for v in vals if lo<=v<=hi))
    def candidate():
        nonlocal chosen
        chosen = None
        if strategy == 'learned':
            unused = [a for a in arms if not policy[a]['uses']]
            if unused:
                chosen = rng.choice(unused)
            elif rng.random() < .2:
                chosen = rng.choice(arms)
            else:
                chosen = max(arms, key=lambda a: policy[a]['reward']/policy[a]['uses'])
            if chosen == 'random': return random_case()
            frontier = [k for k in archive if k not in covered]
            if not archive: return tuple(rng.choice(v) for v in interesting)
            key = rng.choice(sorted(frontier or list(archive)))
            child = list(archive[key][1])
            i = rng.randrange(len(names)); lo,hi = ranges[i]
            child[i] = (rng.choice(interesting[i]) if chosen == 'boundary'
                        else max(lo,min(hi,child[i]+rng.choice([-100,-10,-2,-1,1,2,10,100]))))
            return tuple(child)
        if strategy=='random' or rng.random()<.25: return random_case()
        if not archive: return tuple(rng.choice(v) for v in interesting)
        frontier=[k for k in archive if k not in covered]
        if frontier:
            key=rng.choice(sorted(frontier)); parent=archive[key][1]
        else: parent=rng.choice(list(archive.values()))[1]
        child=list(parent); i=rng.randrange(len(names)); lo,hi=ranges[i]
        if rng.random()<.6: child[i]=rng.choice(interesting[i])
        else: child[i]=max(lo,min(hi,child[i]+rng.choice([-100,-10,-2,-1,1,2,10,100])))
        return tuple(child)
    total=1
    for lo,hi in ranges: total*=hi-lo+1
    fallback_index=0
    def decode(index):
        values=[]
        for lo,hi in reversed(ranges):
            index,offset=divmod(index,hi-lo+1)
            values.append(lo+offset)
        return tuple(reversed(values))
    while executed<min(budget,total):
        case=candidate()
        if case in seen:
            if chosen is not None: chosen = 'random'
            for _ in range(24):
                case=random_case()
                if case not in seen: break
            else:
                while fallback_index<total and decode(fallback_index) in seen: fallback_index+=1
                if fallback_index==total: break
                case=decode(fallback_index)
                fallback_index+=1
        seen.add(case); executed+=1; inputs=dict(zip(names,case))
        actual,trace=spec.target.run(inputs); expected,_=spec.oracle.run(inputs)
        prior_covered = len(covered); improved = 0; new_bug = False
        for key,(dt,df) in trace.items():
            for outcome,dist in ((True,dt),(False,df)):
                k=(key,outcome)
                if dist==0: covered.add(k)
                if k not in archive or dist<archive[k][0]:
                    archive[k]=(dist,case); improved += 1
        if expected[0]=='error': invalid_oracle+=1
        elif actual!=expected and first is None:
            new_bug = True
            first={'inputs':inputs,'actual':actual,'expected':expected,'test_number':executed,
                   'trace':{k:{'true_distance':v[0],'false_distance':v[1]} for k,v in trace.items()}}
        if chosen is not None:
            policy[chosen]['uses'] += 1
            policy[chosen]['reward'] += 2*(len(covered)-prior_covered) + .1*improved + 5*int(new_bug)
        if on_progress and (executed == 1 or executed % 10 == 0 or new_bug or executed == min(budget,total)):
            on_progress({'executed':executed,'budget':budget,'covered_outcomes':len(covered),
                         'total_outcomes':2*len(spec.target.ids),'counterexample':first,
                         'invalid_oracle_cases':invalid_oracle})
    return {'name':spec.name,'strategy':strategy,'seed':seed,'budget':budget,'executed':executed,
            'covered_outcomes':len(covered),'total_outcomes':2*len(spec.target.ids),
            'invalid_oracle_cases':invalid_oracle,'counterexample':first,
            'policy':policy if strategy == 'learned' else None, 'prior_policy_uses':prior_uses}
