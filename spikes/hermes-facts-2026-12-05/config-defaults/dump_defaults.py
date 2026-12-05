import ast, sys
path = sys.argv[1]
only = set(sys.argv[2].split(',')) if len(sys.argv) > 2 and sys.argv[2] else None
skip = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else set()
src = open(path, encoding='utf-8').read()
lines = src.splitlines()
tree = ast.parse(src)
def short(v, n=70):
    s = ast.unparse(v)
    return s if len(s) <= n else s[:n] + '…'
def comment_before(lineno, maxl=3):
    out = []
    i = lineno - 2
    while i >= 0 and lines[i].strip().startswith('#'):
        out.append(lines[i].strip()[2:])
        i -= 1
    out.reverse()
    return ' '.join(out)[:330]
for node in tree.body:
    tgt = node.targets[0] if isinstance(node, ast.Assign) else getattr(node, 'target', None)
    if getattr(tgt, 'id', None) != 'DEFAULT_CONFIG':
        continue
    for k, v in zip(node.value.keys, node.value.values):
        name = k.value
        if only and name not in only: continue
        if name in skip: continue
        print(f"\n## {name}  (L{k.lineno}-{v.end_lineno})  # {comment_before(k.lineno)}")
        if isinstance(v, ast.Dict):
            for kk, vv in zip(v.keys, v.values):
                kn = kk.value if isinstance(kk, ast.Constant) else '**' + ast.unparse(vv)
                if isinstance(vv, ast.Dict):
                    subs = ', '.join(f"{(a.value if isinstance(a, ast.Constant) else '**')}={short(b, 28)}" for a, b in zip(vv.keys, vv.values))
                    print(f"  {kn}: {{{subs[:300]}}}")
                else:
                    print(f"  {kn} = {short(vv)}")
        else:
            print(f"  = {short(v, 120)}")
