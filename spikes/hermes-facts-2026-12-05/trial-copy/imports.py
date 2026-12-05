"""Static scan: module-level imports reachable from a start module, flag non-stdlib ones."""
import ast, sys
from pathlib import Path

root = Path(sys.argv[1]); starts = sys.argv[2:]
std = set(sys.stdlib_module_names)

def mod_path(name):
    p = root / (name.replace(".", "/") + ".py")
    if p.is_file(): return p
    p = root / name.replace(".", "/") / "__init__.py"
    return p if p.is_file() else None

def top_imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    def walk(nodes):
        for n in nodes:
            if isinstance(n, ast.Import):
                out.extend((a.name, n.lineno) for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                out.append((n.module, n.lineno))
                for a in n.names:
                    out.append((n.module + "." + a.name, n.lineno))
            elif isinstance(n, (ast.If, ast.Try, ast.With)):
                for field in ("body", "orelse", "finalbody"):
                    walk(getattr(n, field, []) or [])
                for h in getattr(n, "handlers", []) or []:
                    walk(h.body)
    walk(tree.body)
    return out

seen, queue, third = set(), list(starts), {}
while queue:
    name = queue.pop()
    if name in seen: continue
    seen.add(name)
    path = mod_path(name)
    if path is None: continue
    # parent packages execute too
    if "." in name: queue.append(name.rsplit(".", 1)[0])
    for imp, line in top_imports(path):
        top = imp.split(".")[0]
        if top in std: continue
        if mod_path(imp) or mod_path(top):
            if mod_path(imp): queue.append(imp)
            else: queue.append(top)
        else:
            # could be attr of a local module (from x import name)
            parent = imp.rsplit(".", 1)[0] if "." in imp else None
            if parent and mod_path(parent): continue
            third.setdefault(top, []).append(f"{path.relative_to(root)}:{line}")
print("local modules reached:", len(seen))
print(sorted(m for m in seen if mod_path(m)))
print("THIRD-PARTY at module level:", third or "none")
