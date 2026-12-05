import json, os, sys, collections
base='/home/user/.hermes-lab-spike/runs'
names=sorted(os.listdir(base))
start=collections.defaultdict(list); idle=collections.defaultdict(list); busy=[]; total=collections.defaultdict(list)
for d in names:
    try: r=json.load(open(os.path.join(base,d,'report.json')))
    except Exception as e: print('bad',d,e); continue
    fam='or' if '-or-' in d else ('prof' if '-v02' in d else 'first')
    ver=d[-5:] if '-v02' in d else 'v0234?'
    for run in r.get('runs') or []:
        if 'events' not in run: continue
        ev=run['events']; act=run.get('activity') or []
        t0=run.get('t0')
        mc=[a for a in act if a.get('event') in('model_call','model_error')]
        first=None
        if mc and t0:
            a=mc[0]; st=a.get('started_at') or (a['t']-a.get('api_duration',0))
            first=round(st-t0,2); start[(fam,ver)].append((first,d))
        sig=[e for e in ev if e['what'].startswith('gateway SIGTERM')]
        gone=[e for e in ev if e['what']=='gateway gone']
        rec=[e for e in ev if e['what']=='gateway record']
        ex=[e for e in ev if e['what']=='client exited']
        if ex: total[(fam,ver)].append((ex[0]['at'],d))
        if sig and gone:
            dt=round(gone[-1]['at']-sig[0]['at'],2)
            before=[e for e in rec if e['at']<=sig[0]['at']]
            aa=before[-1].get('active_agents') if before else None
            (idle[(fam,ver)] if not aa else busy).append((dt,d,aa))
        if d.startswith('k4') or d.startswith('k2'):
            print(d,'requests',len(r.get('requests') or []),'errors',[(a.get('retry_count'),a.get('max_retries')) for a in act if a.get('event')=='model_error'],'exit',ex and ex[0], )
for k,v in sorted(start.items()):
    v2=[x for x in v]
    print('startup',k,'n',len(v),'min',min(v2),'max',max(v2))
for k,v in sorted(idle.items()):
    print('idle stop',k,'n',len(v),'min',min(v)[:2],'max',max(v)[:2])
print('busy',sorted(busy))
for k,v in sorted(total.items()):
    print('client exit',k,'s3-a',[x for x in v if x[1].startswith('s3-a')])
