import json, sys, pathlib
R = pathlib.Path('/home/user/.hermes-lab-spike/runs')
for rid in sys.argv[1:]:
    p = R / rid / 'report.json'
    if not p.exists():
        print(rid, 'MISSING'); continue
    d = json.loads(p.read_text())
    reqs = d.get('requests') or []
    print('==', rid, 'top keys', sorted(d.keys()), 'n requests', len(reqs))
    if reqs:
        r0 = reqs[0]
        print('   request keys', sorted(r0.keys()) if isinstance(r0, dict) else type(r0))
        seen = []
        for r in reqs:
            t = r.get('tools') or r.get('tool_names')
            if t is not None:
                names = [x if isinstance(x, str) else (x.get('function', {}).get('name') or x.get('name')) for x in t]
                if names not in seen:
                    seen.append(names)
        for s in seen:
            print('   tools:', s)
