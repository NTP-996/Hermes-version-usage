import sys; sys.path.insert(0, "<scratchpad>")
from lib import *
A = load_all()
import re
for k in sys.argv[1:]:
    d = A[k]; run, rep = d["run"], d["rep"]
    print("=" * 100); print(k, ver(run), layout(run))
    seen = set()
    for r in rep["requests"]:
        for tr in r.get("tool_results") or []:
            c = tr["content"]
            if "web_extract" in c and tr["id"] not in seen:
                seen.add(tr["id"])
                print("  id", tr["id"], "len", len(c)); print("    ", repr(c))
