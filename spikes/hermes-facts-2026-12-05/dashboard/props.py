import re, sys, pathlib, collections
root = pathlib.Path(sys.argv[1])
comps = ["Card","CardHeader","CardTitle","CardContent","Badge","Button","Checkbox","ConfirmDialog","Dialog","DialogClose","DialogContent","DialogDescription","DialogFooter","DialogHeader","DialogTitle","Input","Label","Select","SelectOption","Separator","Tabs","TabsList","TabsTrigger","Toast"]
props = {c: collections.defaultdict(collections.Counter) for c in comps}
for p in root.rglob("*.tsx"):
    if "node_modules" in p.parts or p.name.endswith(".test.tsx"): continue
    s = p.read_text(encoding="utf-8", errors="replace")
    for c in comps:
        for m in re.finditer(r"<%s(\s[^<]*?)?/?>" % c, s, re.S):
            body = m.group(1) or ""
            # crude: stop at first '>' not inside braces
            depth = 0; out = []
            for ch in s[m.start()+1+len(c):m.start()+1500]:
                if ch == "{": depth += 1
                elif ch == "}": depth -= 1
                elif ch == ">" and depth == 0: break
                out.append(ch)
            body = "".join(out)
            # strip nested braces content for name detection
            flat = []; depth = 0
            for ch in body:
                if ch == "{":
                    depth += 1
                    if depth == 1: flat.append("{")
                    continue
                if ch == "}":
                    depth -= 1
                    if depth == 0: flat.append("}")
                    continue
                if depth == 0: flat.append(ch)
            flat = "".join(flat)
            for pm in re.finditer(r'([A-Za-z][\w-]*)(?:=("[^"]*"|\{\}))?', flat):
                name, val = pm.group(1), pm.group(2)
                props[c][name][val if val and val.startswith('"') else ("{…}" if val else "(bare)")] += 1
for c in comps:
    print("==", c)
    for name, vals in sorted(props[c].items(), key=lambda kv: -sum(kv[1].values())):
        if name.startswith(("aria-","data-")) or name in ("key","className","id","title","role","style","ref"): continue
        print("   ", name, dict(vals.most_common(8)))
