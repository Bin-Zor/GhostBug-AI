"""Strict source adapter for small, pure static C# methods. Never compiles user code."""
import argparse
import json
import keyword
import re
from dataclasses import dataclass
from pathlib import Path
from .csharp import translate
from .engine import Spec, search
from .shrink import minimize

LEX = re.compile(r'\s+|//[^\n]*|/\*[\s\S]*?\*/|=>|&&|\|\||==|!=|<=|>=|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|[{}();,?.:+*!<>-]')
IDENT = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
RESERVED = set('class namespace public private internal static int bool return if else true false void new using checked unchecked var this base null ref out in params'.split())

@dataclass(frozen=True)
class Method:
    name: str
    parameters: tuple
    return_type: str
    expression: str
    line: int

def parse_file(source):
    if not isinstance(source,str) or len(source)>100000:
        raise ValueError('Source exceeds 100000 characters')
    tokens=[]; pos=0
    while pos<len(source):
        m=LEX.match(source,pos)
        if not m: raise ValueError(f'Unsupported source token at line {source.count(chr(10),0,pos)+1}')
        value=m.group()
        if not (value.isspace() or value.startswith(('//','/*'))):
            tokens.append((value,source.count(chr(10),0,pos)+1))
        pos=m.end()
    if len(tokens)>10000: raise ValueError('Too many tokens')
    i=0
    def peek(): return tokens[i][0] if i<len(tokens) else None
    def take():
        nonlocal i
        if i>=len(tokens): raise ValueError('Unexpected end of C# source')
        t=tokens[i][0]; i+=1; return t
    def need(t):
        if take()!=t: raise ValueError(f'Expected {t!r} near token {i}')
    def ident():
        t=take()
        if not IDENT.fullmatch(t) or t in RESERVED or keyword.iskeyword(t):
            raise ValueError(f'Unsupported identifier: {t}')
        return t
    def expression_until(stop):
        parts=[]; depth=0
        while peek() is not None:
            t=peek()
            if t==stop and depth==0: break
            if t in {'{','}',';'}: raise ValueError('Unsupported expression or statement')
            t=take(); parts.append(t)
            if t=='(': depth+=1
            if t==')': depth-=1
            if depth<0: raise ValueError('Unbalanced expression')
        if not parts or depth!=0: raise ValueError('Missing or unbalanced expression')
        need(stop)
        return ' '.join(parts)
    def returned():
        braces=peek()=='{'
        if braces: need('{')
        need('return'); e=expression_until(';')
        if braces: need('}')
        return e
    namespace_braces=False
    if peek()=='namespace':
        take(); ident()
        while peek()=='.': take(); ident()
        if peek()=='{': take();namespace_braces=True
        else: need(';')
    if peek() in ('public','internal'): take()
    need('static');need('class');ident();need('{')
    methods={}
    while peek()!='}':
        if peek() is None: raise ValueError('Missing class closing brace')
        line=tokens[i][1]
        if peek() in ('public','private','internal'): take()
        need('static')
        kind=take()
        if kind not in ('int','bool'): raise ValueError('Only int/bool return types supported')
        name=ident()
        if name in methods: raise ValueError(f'Overload or duplicate method: {name}')
        need('(');params=[]
        if peek()!=')':
            while True:
                need('int');param=ident()
                if param in params: raise ValueError('Duplicate parameter')
                params.append(param)
                if peek()!=',': break
                take()
        need(')')
        if not 1<=len(params)<=8: raise ValueError('Methods must have 1–8 integer parameters')
        if peek()=='=>':
            take(); raw=expression_until(';')
        else:
            need('{')
            if peek()=='if':
                take();need('(');cond=expression_until(')')
                yes=returned()
                if peek()=='else':take()
                no=returned()
                raw=f'({cond}) ? ({yes}) : ({no})'
            else: raw=returned()
            need('}')
        try: expr=translate(raw,params,expected_type=kind)
        except ValueError as exc: raise ValueError(f'{name} (line {line}): {exc}') from exc
        methods[name]=Method(name,tuple(params),kind,expr,line)
    need('}')
    if namespace_braces: need('}')
    if peek() is not None: raise ValueError('Unexpected trailing source; only one static class supported per file')
    if not methods: raise ValueError('No supported methods found')
    return methods

def analyze(target_source, oracle_source, manifest, budget=200, seed=7, strategy='guided'):
    if not isinstance(manifest,dict) or not manifest or len(manifest)>100:
        raise ValueError('Manifest must contain 1–100 method specifications')
    if type(budget) is not int or not 1<=budget<=5000: raise ValueError('File budget per method: 1–5000')
    if budget*len(manifest)>100000: raise ValueError('Total search budget exceeds 100000')
    targets=parse_file(target_source); refs=parse_file(oracle_source)
    results=[]
    for name,bounds in manifest.items():
        if name not in targets or name not in refs: raise ValueError(f'Method not present in both files: {name}')
        a,b=targets[name],refs[name]
        if a.parameters!=b.parameters or a.return_type!=b.return_type:
            raise ValueError(f'Method signature mismatch: {name}')
        if not isinstance(bounds,dict) or set(bounds)!=set(a.parameters):
            raise ValueError(f'Bounds must match parameters: {name}')
        ordered={p:bounds[p] for p in a.parameters}
        spec=Spec.from_dict({'name':name,'inputs':ordered,'target':a.expression,'oracle':b.expression})
        report=search(spec,budget,seed,strategy)
        report.update(target_line=a.line,oracle_line=b.line)
        if report['counterexample']:
            report['minimized_counterexample']=minimize(spec,report['counterexample'])
        results.append(report)
    return {'method_count':len(results),'methods_with_counterexamples':sum(r['counterexample'] is not None for r in results),
            'untested_target_methods':sorted(set(targets)-set(manifest)),
            'untested_oracle_methods':sorted(set(refs)-set(manifest)),
            'search_cases':sum(r['executed'] for r in results),
            'methods':results,'semantics':'restricted mathematical integers, not CLR overflow semantics'}

def read(path,limit):
    if path.stat().st_size>limit: raise ValueError(f'File too large: {path.name}')
    return path.read_text(encoding='utf-8-sig')

def main():
    p=argparse.ArgumentParser(description='GhostBug C# source-pair analysis')
    p.add_argument('target',type=Path);p.add_argument('oracle',type=Path);p.add_argument('manifest',type=Path)
    p.add_argument('--budget',type=int,default=200);p.add_argument('--seed',type=int,default=7)
    p.add_argument('--strategy',choices=['guided','random','learned'],default='guided')
    p.add_argument('--output',type=Path);p.add_argument('--fail-on-bug',action='store_true')
    a=p.parse_args()
    try:
        if a.output and a.output.resolve() in {a.target.resolve(),a.oracle.resolve(),a.manifest.resolve()}:
            raise ValueError('Output must not overwrite an input file')
        report=analyze(read(a.target,100000),read(a.oracle,100000),json.loads(read(a.manifest,100000)),a.budget,a.seed,a.strategy)
        report['target_file']=str(a.target);report['oracle_file']=str(a.oracle)
        output=json.dumps(report,indent=2)+'\n'
        if a.output:a.output.write_text(output,encoding='utf-8')
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as e:
        p.error(str(e))
    print(output,end='')
    if a.fail_on_bug and report['methods_with_counterexamples']: raise SystemExit(1)

if __name__=='__main__': main()
