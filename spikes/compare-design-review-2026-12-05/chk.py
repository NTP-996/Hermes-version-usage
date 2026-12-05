import json, glob, os, re, sys
base='/home/user/.hermes-lab-spike/runs'
rows=[]
for d in sorted(os.listdir(base)):
    p=os.path.join(base,d,'report.json')
    if not os.path.exists(p): continue
    try: r=json.load(open(p))
    except Exception as e:
        print('bad',d,e); continue
    run=r['runs'][0] if r.get('runs') else {}
    ev=run.get('events') or []
    act=run.get('activity') or []
    rows.append((d,r,run,ev,act))
mode=sys.argv[1]
if mode=='keys':
    d,r,run,ev,act=rows[0]
    print(d, list(r.keys()), list(run.keys()))
    print(ev[:12]); print(act[:4])
if mode=='startup':
    for d,r,run,ev,act in rows:
        mc=[a for a in act if a.get('event')=='model_call']
        if not mc: continue
        # client start wall time?
        print(d, {k:run.get(k) for k in run.keys() if 'start' in k or 'time' in k or 'elapsed' in k}, mc[0].get('started_at'), mc[-1].get('ended_at'))
if mode=='stop':
    for d,r,run,ev,act in rows:
        if '-or-' not in d: continue
        t={}
        for e in ev:
            t.setdefault(e[1] if isinstance(e,list) else e.get('what'),[]).append(e[0] if isinstance(e,list) else e.get('t'))
        print(d, ev)
