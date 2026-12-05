import sys; sys.path.insert(0, "<scratchpad>/design-review/h")
from sig import sig, N, strip
import json
def show(k, skip=("memory",), width=420, keys=("exit","dec","loaded","canary","decoy","offered","sessions","end","api","helper","stdout")):
    s=sig(k)
    print("=====",k,{kk:s[kk] for kk in keys})
    run=N[k]; top=run["_top"]
    seen=set()
    names=[m["tool_name"] for m in run["harvest"]["messages"] if m["role"]=="tool"]
    i=0
    for q in top["requests"]:
        for tr in q.get("tool_results") or []:
            if tr["id"] in seen: continue
            seen.add(tr["id"])
            nm = names[i] if i < len(names) else "?"; i+=1
            if nm in skip: continue
            print("   ", tr["id"], nm, "::", strip(tr["content"])[:width].replace("\n"," "))
    if top.get("mcp_started"): print("   mcp_started:", json.dumps(top["mcp_started"])[:600])
    print("   stderr:", repr(run.get("stderr"))[:300])
if __name__ == "__main__":
    for k in sys.argv[1:]: show(k)
