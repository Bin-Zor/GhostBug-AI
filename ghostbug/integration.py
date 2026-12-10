"""Batch regression analysis with deterministic CI exit codes and portable reports."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from urllib.parse import quote
from .reports import xml_safe
from . import __version__
from .engine import Spec, search
from .csharp_file import analyze
from .shrink import minimize

MAX_FILE=100000
MAX_CASES=100
MAX_TOTAL=100000

def read(path):
    if path.stat().st_size>MAX_FILE: raise ValueError(f'File too large: {path.name}')
    return path.read_text(encoding='utf-8-sig')

def relative_file(root, value):
    if not isinstance(value,str) or not value or Path(value).is_absolute():
        raise ValueError('Input paths must be relative to the config directory')
    path=(root/value).resolve()
    if not path.is_relative_to(root): raise ValueError('Input path escapes config directory')
    if not path.is_file(): raise ValueError(f'Input file missing: {value}')
    return path

def integer(value,lo,hi,label):
    if type(value) is not int or not lo<=value<=hi: raise ValueError(f'{label} must be {lo}–{hi}')
    return value

def execute(config_path):
    root=config_path.resolve().parent
    raw=read(config_path)
    config=json.loads(raw)
    if not isinstance(config,dict) or type(config.get('schema_version')) is not int or config.get('schema_version')!=1:
        raise ValueError('Expected config schema_version 1')
    cases=config.get('cases')
    if not isinstance(cases,list) or not 1<=len(cases)<=MAX_CASES:
        raise ValueError('Config must contain 1–100 cases')
    defaults=config.get('defaults',{})
    if not isinstance(defaults,dict): raise ValueError('defaults must be an object')
    jobs=[]; ids=set(); inputs={config_path.resolve()}; total=0
    for case in cases:
        if not isinstance(case,dict): raise ValueError('Case must be an object')
        name=case.get('id')
        if not isinstance(name,str) or not name.strip() or len(name)>100 or name in ids:
            raise ValueError('Case IDs must be unique nonempty strings, maximum 100 characters')
        ids.add(name)
        budget=integer(case.get('budget',defaults.get('budget',200)),1,5000,'budget')
        seed=integer(case.get('seed',defaults.get('seed',7)),-2**31,2**31,'seed')
        strategy=case.get('strategy',defaults.get('strategy','guided'))
        if strategy not in ('guided','random','learned'): raise ValueError('Unknown strategy')
        kind=case.get('kind')
        paths={}
        keys=('spec',) if kind=='expression' else ('target','oracle','bounds') if kind=='csharp' else ()
        if not keys: raise ValueError('Unknown case kind')
        for key in keys:
            path=relative_file(root,case[key]);inputs.add(path)
            paths[key]=(path,read(path))
        if kind=='expression':
            spec=Spec.from_dict(json.loads(paths['spec'][1])); count=1
        else:
            spec=json.loads(paths['bounds'][1])
            if not isinstance(spec,dict) or not 1<=len(spec)<=100: raise ValueError('Invalid method bounds')
            count=len(spec)
        # Includes 200 extra attempts and initial/final reproduction per method.
        total+=(budget+205)*count
        if total>MAX_TOTAL: raise ValueError('Combined search and simplification budget exceeds 100000')
        jobs.append((name,kind,budget,seed,strategy,paths,spec))
    reports=[]
    for name,kind,budget,seed,strategy,paths,spec in jobs:
        hashes={key:hashlib.sha256(text.encode()).hexdigest() for key,(_,text) in paths.items()}
        if kind=='expression':
            report=search(spec,budget,seed,strategy)
            if report['counterexample']: report['minimized_counterexample']=minimize(spec,report['counterexample'])
            methods=[report];untested=[]
            location=paths['spec'][0].relative_to(root).as_posix()
        else:
            report=analyze(paths['target'][1],paths['oracle'][1],spec,budget,seed,strategy)
            methods=report['methods'];untested=report['untested_target_methods']
            location=paths['target'][0].relative_to(root).as_posix()
        for item in methods:
            item['case_id']=name
            item['location']=location
            item['source_hashes']=hashes
        reports.append({'id':name,'kind':kind,'methods':methods,'untested_target_methods':untested})
    methods=[m for case in reports for m in case['methods']]
    summary={'cases':len(reports),'methods':len(methods),
             'discrepancies':sum(m['counterexample'] is not None for m in methods),
             'invalid_oracle_cases':sum(m['invalid_oracle_cases'] for m in methods),
             'untested_methods':sum(len(c['untested_target_methods']) for c in reports),
             'executed':sum(m['executed'] for m in methods)}
    # Invalid reference evaluations or unselected target methods mean incomplete analysis.
    status='incomplete' if summary['invalid_oracle_cases'] or summary['untested_methods'] else 'discrepancy' if summary['discrepancies'] else 'no_discrepancy_found'
    return {'schema_version':1,'ghostbug_version':__version__,'status':status,
            'config_hash':hashlib.sha256(raw.encode()).hexdigest(),'summary':summary,'cases':reports},inputs

def junit(report):
    suite=ET.Element('testsuite',name='GhostBug',tests=str(report['summary']['methods']+report['summary']['untested_methods']))
    failures=errors=0
    for case in report['cases']:
        for m in case['methods']:
            test=ET.SubElement(suite,'testcase',classname=xml_safe(case['id']),name=xml_safe(m['name']))
            if m['counterexample'] and not m['invalid_oracle_cases']:
                failures+=1
                ET.SubElement(test,'failure',message='Reference discrepancy').text=json.dumps(m.get('minimized_counterexample') or m['counterexample'])
            if m['invalid_oracle_cases']:
                errors+=1
                ET.SubElement(test,'error',message='Invalid oracle evaluations').text=json.dumps({'invalid_oracle_cases':m['invalid_oracle_cases'],'counterexample':m['counterexample']})
        for name in case['untested_target_methods']:
            errors+=1
            test=ET.SubElement(suite,'testcase',classname=xml_safe(case['id']),name=xml_safe(name))
            ET.SubElement(test,'error',message='Method not selected in manifest')
    suite.set('failures',str(failures));suite.set('errors',str(errors))
    return ET.tostring(suite,encoding='unicode',xml_declaration=True)

def sarif(report):
    results=[]
    for case in report['cases']:
        for m in case['methods']:
            if not m['counterexample']:continue
            bug=m.get('minimized_counterexample') or m['counterexample']
            physical={'artifactLocation':{'uri':quote(Path(m['location']).as_posix(),safe='/')}}
            if 'target_line' in m:physical['region']={'startLine':m['target_line']}
            results.append({'ruleId':'GHOSTBUG001','level':'error',
                            'message':{'text':f"{m['name']}: expected {bug['expected']!r}; actual {bug['actual']!r}; inputs {bug['inputs']!r}"},
                            'locations':[{'physicalLocation':physical}],
                            'properties':{'case_id':m['case_id'],'seed':m['seed'],'test_number':bug['test_number']}})
    return {'$schema':'https://json.schemastore.org/sarif-2.1.0.json','version':'2.1.0',
            'runs':[{'tool':{'driver':{'name':'GhostBug AI','version':__version__,
            'rules':[{'id':'GHOSTBUG001','shortDescription':{'text':'Reference discrepancy'}}]}},'results':results}]}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('config',type=Path);p.add_argument('--json',dest='json_path',type=Path)
    p.add_argument('--junit',type=Path);p.add_argument('--sarif',type=Path)
    a=p.parse_args(argv)
    try:
        report,inputs=execute(a.config)
        outputs=[x.resolve() for x in (a.json_path,a.junit,a.sarif) if x is not None]
        if len(set(outputs))!=len(outputs) or any(x in inputs for x in outputs):
            raise ValueError('Report paths must be distinct and must not overwrite inputs')
        for path,render in ((a.json_path,lambda:json.dumps(report,indent=2)),(a.junit,lambda:junit(report)),(a.sarif,lambda:json.dumps(sarif(report),indent=2))):
            if path:
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(render()+'\n',encoding='utf-8')
        print(json.dumps({'status':report['status'],**report['summary']},indent=2))
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as e:
        p.error(str(e))
    return 2 if report['status']=='incomplete' else 1 if report['status']=='discrepancy' else 0

if __name__=='__main__':raise SystemExit(main())
