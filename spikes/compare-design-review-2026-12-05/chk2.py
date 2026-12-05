import json, os, sys
base='/home/user/.hermes-lab-spike/runs'
def load(d):
    return json.load(open(os.path.join(base,d,'report.json')))
mode=sys.argv[1]
names=sorted(os.listdir(base))
if mode=='keys':
    for d in ['s3-a-or-v0236','k4-rate-limit-1-or-v0234','stop-polite-or-v0235']:
        r=load(d); run=r['runs'][0]
        print(d, list(r.keys())); print(' run keys', list(run.keys()))
        print(' events', run.get('events'))
        act=run.get('activity') or []
        print(' activity n', len(act), [a.get('event') for a in act][:8])
        print(' first activity', act[:2])
if mode=='startup':
    for d in names:
        r=load(d)
        runs=r.get('runs') or []
        for run in runs:
            act=run.get('activity') or []
            mc=[a for a in act if a.get('event')=='model_call']
            ev=run.get('events') or []
            print(d, 'first_req', run.get('seconds_to_first_model_request'), 'n_mc', len(mc), 'ev0', ev[:2])
