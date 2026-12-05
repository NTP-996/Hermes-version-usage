import json, os, glob, pickle, sys
R = "/home/user/.hermes-lab-spike/runs"
def load():
    out = {}
    for d in sorted(os.listdir(R)):
        p = os.path.join(R, d, "report.json")
        if os.path.exists(p):
            try:
                out[d] = json.load(open(p))
            except Exception as e:
                out[d] = {"_error": str(e)}
        else:
            out[d] = None
    return out
if __name__ == "__main__":
    A = load()
    print(len(A), "dirs;", sum(1 for v in A.values() if v is None), "without report;", sum(1 for v in A.values() if v and "_error" in v), "bad json")
    print([k for k,v in A.items() if v is None])
    k = "s3-a-or-v0236"
    r = A[k]
    def shape(x, depth=0, maxd=4):
        if isinstance(x, dict):
            for kk, vv in x.items():
                t = type(vv).__name__
                extra = f" len={len(vv)}" if isinstance(vv,(list,dict,str)) else f" = {vv!r}"
                print("  "*depth + f"{kk}: {t}{extra}")
                if depth < maxd: shape(vv, depth+1, maxd)
        elif isinstance(x, list) and x:
            print("  "*depth + f"[0]: {type(x[0]).__name__}")
            if depth < maxd: shape(x[0], depth+1, maxd)
    shape(r, 0, 3)
