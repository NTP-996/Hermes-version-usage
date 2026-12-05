import json, sys
from urllib.parse import urlparse
for v in ("v0.23.4", "v0.23.5", "v0.23.6"):
    d = json.load(open(f"/home/user/.hermes-lab-spike/{v}/hermes-agent/pm/lock.json"))
    print("==", v, "top keys:", list(d.keys()))
    for name, p in d["packages"].items():
        a = p.get("artifacts", {}).get("linux-x64")
        if a is None:
            print(f"  {name} {p.get('version')}: no linux-x64 artifact; keys={list(p.keys())}")
            continue
        arts = a if isinstance(a, list) else [a]
        for art in arts:
            print(f"  {name} {p.get('version')}: host={urlparse(art['url']).netloc} size={art.get('size')} keys={sorted(art.keys())} url={art['url'][:110]}")
