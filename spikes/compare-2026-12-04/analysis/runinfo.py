import json, sys
from pathlib import Path
RUNS = Path('/home/user/.hermes-lab-spike/runs')
def load(rid):
    return json.loads((RUNS / rid / 'report.json').read_text())
if __name__ == '__main__':
    for rid in sys.argv[1:]:
        p = RUNS / rid / 'report.json'
        if not p.exists():
            print(rid, 'NO REPORT'); continue
        rep = load(rid); run = rep['runs'][0]
        print('=====', rid, 'ver', run['gateway_state'].get('code_version'))
        print(' events:', [(e['at'], e['what'], e.get('code')) for e in run['events']])
        print(' requests:', [(r.get('method'), r.get('path'), r.get('kind'), r.get('model'), r.get('step'), r.get('event'), round(r.get('t', 0) - run['t0'], 1) if r.get('t') else None) for r in rep['requests']])
        for a in run['activity']:
            ev = a.get('event')
            if ev == 'model_error':
                print('  model_error', round(a['t'] - run['t0'], 1), a.get('status_code'), a.get('retry_count'), a.get('max_retries'), a.get('retryable'), a.get('reason'), str(a.get('error'))[:100])
            elif ev == 'model_call':
                print('  model_call', a.get('model'), a.get('response_model'), round(a['started_at'] - run['t0'], 1), round(a['ended_at'] - run['t0'], 1), a.get('api_call_count'), a.get('finish_reason'))
        print(' stdout:', repr(run['stdout'][:300]))
        print(' stderr:', repr(run['stderr'][-400:]))
        print(' sessions:', [(s.get('id', '')[-6:], s.get('model'), s.get('end_reason'), s.get('api_call_count'), s.get('message_count')) for s in run['harvest'].get('sessions', [])])
