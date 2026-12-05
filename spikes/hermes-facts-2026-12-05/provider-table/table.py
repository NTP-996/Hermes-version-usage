import ast, sys, json, os
root = sys.argv[1]
src = open(os.path.join(root,"hermes_cli/auth.py"),encoding="utf-8").read()
tree = ast.parse(src)
consts = {}
csrc = open(os.path.join(root,"hermes_cli/auth_constants.py"),encoding="utf-8").read()
for node in ast.parse(csrc).body:
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
        try: consts[node.targets[0].id] = ast.literal_eval(node.value)
        except Exception: pass
def ev(n):
    try: return ast.literal_eval(n)
    except Exception:
        s = ast.unparse(n); return consts.get(s, "EXPR:"+s)
rows = {}
for node in tree.body:
    if isinstance(node, ast.AnnAssign) and getattr(node.target,'id','')=="_REGISTRY_ROWS":
        for el in node.value.elts:
            if isinstance(el, ast.Tuple):
                v=[ev(x) for x in el.elts]
                rows[v[0]] = dict(id=v[0], name=v[1], base=v[2], env=list(v[3]), base_env=v[4] if len(v)>4 else "", auth=v[5] if len(v)>5 else "api_key", line=el.lineno)
            else:
                a=[ev(x) for x in el.args]; kw={k.arg: ev(k.value) for k in el.keywords}
                rows[a[0]] = dict(id=a[0], name=a[1], auth=a[2], base=kw.get("inference_base_url",""), env=[], base_env="", line=el.lineno)
# overlays
psrc = open(os.path.join(root,"hermes_cli/providers.py"),encoding="utf-8").read()
ov = {}
for node in ast.parse(psrc).body:
    if isinstance(node, ast.AnnAssign) and getattr(node.target,'id','')=="HERMES_OVERLAYS":
        for k,v in zip(node.value.keys,node.value.values):
            ov[ev(k)] = {kw.arg: ev(kw.value) for kw in v.keywords}
profs = {}
for line in open(sys.argv[2]):
    r = json.loads(line)
    if isinstance(r.get("name"),str) and not r["name"].startswith("EXPR"):
        profs[r["name"]] = r
T = {"openai_chat":"chat_completions","anthropic_messages":"anthropic_messages","codex_responses":"codex_responses","bedrock_converse":"bedrock_converse","chat_completions":"chat_completions"}
ids = list(rows) + [n for n in profs if n not in rows]
print("| id | auth (`auth_type`) | key variables, in order | default base URL | base-URL variable | API mode | defined at |")
print("|---|---|---|---|---|---|---|")
for i in ids:
    r = rows.get(i); p = profs.get(i); o = ov.get(i, {})
    auth = (r or {}).get("auth") or (p or {}).get("auth_type") or "api_key"
    env = (r or {}).get("env") or [e for e in (p or {}).get("env_vars",[]) if not e.endswith("_BASE_URL")]
    base = (r or {}).get("base") or (p or {}).get("base_url","") or o.get("base_url_override","")
    benv = (r or {}).get("base_env") or o.get("base_url_env_var","") or ", ".join(e for e in (p or {}).get("env_vars",[]) if e.endswith("_BASE_URL"))
    mode = (p or {}).get("api_mode") or (T.get(o.get("transport","")) if o.get("transport") else None) or ("chat_completions" if p else "chat_completions (default)")
    where = []
    if r: where.append(f"`hermes_cli/auth.py:{r['line']}`")
    if p: where.append(f"`{p['file']}:{p['line']}`")
    print(f"| `{i}` | {auth} | {', '.join('`'+e+'`' for e in env) or '-'} | {('`'+str(base)+'`') if base else '(none)'} | {('`'+benv+'`') if benv else '-'} | {mode} | {'; '.join(where)} |")
