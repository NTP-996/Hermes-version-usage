import json, os, pickle, sys, re
from pathlib import Path
RUNS = Path('/home/user/.hermes-lab-spike/runs')
CACHE = Path('<scratchpad>/design-review/all.pkl')
def load():
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    R = {}
    for d in sorted(RUNS.iterdir()):
        p = d / 'report.json'
        if p.exists():
            try: R[d.name] = json.loads(p.read_text())
            except Exception as e: R[d.name] = {'_error': str(e)}
        else:
            R[d.name] = {'_error': 'no report.json', '_files': sorted(x.name for x in d.iterdir())}
    CACHE.write_bytes(pickle.dumps(R))
    return R
def layout(rid):
    if '-or-v' in rid or '-ownroot-' in rid: return 'own-root'
    return 'profile'
def ev(run):
    return [(e['at'], e['what'], {k:v for k,v in e.items() if k not in ('at','what')}) for e in run.get('events',[])]

def runs_of(r):
    """list of run dicts whatever the report shape"""
    if 'runs' in r: return r['runs']
    return [r]
def ver(run):
    return (run.get('gateway_state') or {}).get('code_version')
def exitcode(run):
    c=[e.get('code') for e in run.get('events',[]) if e['what']=='client exited']
    return c[0] if c else None
def R_():
    return load()
