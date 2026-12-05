"""Load DEFAULT_CONFIG of each clone WITHOUT importing the hermes package: exec the pure-data
module text up to the OPTIONAL_ENV_VARS import, with the two small data helpers exec'd first."""
import sys, json
from pathlib import Path
BASE = Path('/home/user/.hermes-lab-spike')
def load(ver):
    root = BASE / ver / 'hermes-agent' / 'hermes_cli'
    ns = {}
    aux = {}
    exec(compile((root / 'config_defaults_auxiliary.py').read_text(), 'aux', 'exec'), aux)
    voice = {}
    exec(compile((root / 'config_defaults_voice.py').read_text(), 'voice', 'exec'), voice)
    text = (root / 'config_defaults.py').read_text()
    cut = text.index('from hermes_cli.config_defaults_env import')
    text = text[:cut]
    text = text.replace('from hermes_cli.config_defaults_auxiliary import _aux', '').replace(
        'from hermes_cli.config_defaults_voice import VOICE_DEFAULTS', '')
    ns.update(_aux=aux['_aux'], VOICE_DEFAULTS=voice['VOICE_DEFAULTS'])
    exec(compile(text, 'defaults', 'exec'), ns)
    return ns['DEFAULT_CONFIG']
MISSING = '<<absent>>'
def get(cfg, dotted):
    cur = cfg
    for part in dotted.split('.'):
        if not isinstance(cur, dict) or part not in cur:
            return MISSING
        cur = cur[part]
    return cur
if __name__ == '__main__':
    paths = sys.argv[1:]
    cfgs = {v: load(v) for v in ('v0.23.4', 'v0.23.5', 'v0.23.6')}
    for p in paths:
        vals = [get(cfgs[v], p) for v in cfgs]
        def short(x):
            s = json.dumps(x, default=str) if x is not MISSING else MISSING
            return s if len(s) < 300 else s[:300] + '…'
        same = all(json.dumps(v, default=str, sort_keys=True) == json.dumps(vals[0], default=str, sort_keys=True) for v in vals)
        print(f"{p:50} {'SAME' if same else 'DIFF'}  " + ' | '.join(short(v) for v in (vals[:1] if same else vals)))
