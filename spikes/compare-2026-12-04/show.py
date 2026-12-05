import json, sys
text = open(sys.argv[1]).read()
keys = sys.argv[2].split(",") if len(sys.argv) > 2 else None
start = text.find("{\n")
try:
    rep = json.loads(text[start:text.rfind("}") + 1])
except Exception as exc:
    print("no report:", exc); print(text[-3000:]); sys.exit()
for key, value in rep.items():
    if keys and key not in keys:
        continue
    if key == "requests":
        print("## requests:")
        for r in value:
            print("  ", json.dumps(r)[:int(sys.argv[3]) if len(sys.argv) > 3 else 330])
    else:
        print(f"## {key}: {json.dumps(value, default=str)[:1800]}")
print(text[text.rfind("}") + 1:].strip()[-200:])
