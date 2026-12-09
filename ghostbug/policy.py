"""Explicit, local opt-in persistence of aggregate search-policy statistics."""
import json
import math
import os
import tempfile
from pathlib import Path

ARMS=('random','boundary','local')

def validate(data):
    if not isinstance(data,dict) or set(data)!=set(ARMS):
        raise ValueError('Invalid policy arms')
    result={}
    for arm in ARMS:
        a=data[arm]
        if not isinstance(a,dict) or set(a)!={'uses','reward'}:
            raise ValueError('Invalid policy counters')
        u,r=a['uses'],a['reward']
        if type(u) is not int or not 0<=u<=10**12 or type(r) not in (int,float) or not math.isfinite(r) or not 0<=r<=1e15 or (u==0 and r!=0):
            raise ValueError('Invalid policy statistics')
        result[arm]={'uses':u,'reward':float(r)}
    return result

def load(path):
    path=Path(path)
    if not path.exists(): return None
    if path.stat().st_size>10000: raise ValueError('Policy file too large')
    data=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or data.get('version')!=1: raise ValueError('Unsupported policy file version')
    return validate(data['policy'])

def save(path, policy):
    path=Path(path)
    payload=json.dumps({'version':1,'policy':validate(policy)},indent=2)+'\n'
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        temp=f.name; f.write(payload)
    try: os.replace(temp,path)
    finally:
        if os.path.exists(temp): os.unlink(temp)
