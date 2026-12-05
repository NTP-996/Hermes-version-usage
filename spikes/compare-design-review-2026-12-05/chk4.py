import json, os, sys
base='/home/user/.hermes-lab-spike/runs'
for d in ['s3-a-or-v0236','s3-g-or-v0234']:
    r=json.load(open(os.path.join(base,d,'report.json'))); run=r['runs'][0]
    for k in ['run_id','run_home','gateway_home','lock_dir','new_environment_generations','processes_left','run_home_entries']:
        print(d,k,json.dumps(run.get(k))[:900])
    print(d,'gateway_state',json.dumps(run.get('gateway_state'))[:700])
    print(d,'gateway_env',json.dumps(run.get('gateway_env'))[:900])
    print(d,'root_entries',json.dumps(r.get('root_entries'))[:600])
    print(d,'root_settings',json.dumps(r.get('root_settings'))[:1500])
    print(d,'mcp_started',json.dumps(r.get('mcp_started'))[:600])
