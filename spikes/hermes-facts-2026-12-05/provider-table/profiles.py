import ast, sys, os, json
root = sys.argv[1]
d = os.path.join(root, "plugins/model-providers")
FIELDS = ("name","aliases","env_vars","base_url","api_mode","auth_type","hidden","display_name","default_aux_model","models_url")
out = []
for sub in sorted(os.listdir(d)):
    p = os.path.join(d, sub)
    if not os.path.isdir(p): continue
    for fn in sorted(os.listdir(p)):
        if not fn.endswith(".py"): continue
        src = open(os.path.join(p, fn), encoding="utf-8").read()
        tree = ast.parse(src)
        consts = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0], ast.Name):
                try: consts[node.targets[0].id] = ast.literal_eval(node.value)
                except Exception: pass
        # class-level defaults for subclasses
        classes = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                cd = {}
                for st in node.body:
                    if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name) and st.value is not None:
                        try: cd[st.target.id] = ast.literal_eval(st.value)
                        except Exception: cd[st.target.id] = ast.unparse(st.value)
                    if isinstance(st, ast.Assign) and isinstance(st.targets[0], ast.Name):
                        try: cd[st.targets[0].id] = ast.literal_eval(st.value)
                        except Exception: cd[st.targets[0].id] = ast.unparse(st.value)
                classes[node.name] = cd
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func,(ast.Name,ast.Attribute)):
                fname = node.func.id if isinstance(node.func, ast.Name) else node.func.attr
                kws = {k.arg: k.value for k in node.keywords if k.arg}
                if "name" not in kws or not (fname.endswith("Profile") or fname in classes): continue
                row = {"file": f"plugins/model-providers/{sub}/{fn}", "line": node.lineno, "ctor": fname}
                for f in FIELDS:
                    if f in kws:
                        v = kws[f]
                        try: row[f] = ast.literal_eval(v)
                        except Exception:
                            s = ast.unparse(v); row[f] = consts.get(s, "EXPR:"+s)
                    elif fname in classes and f in classes[fname]:
                        row[f] = classes[fname][f]
                out.append(row)
for r in out:
    print(json.dumps(r, ensure_ascii=False))
