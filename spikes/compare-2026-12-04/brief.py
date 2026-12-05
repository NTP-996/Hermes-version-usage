import json, sys
text = open(sys.argv[1]).read()
try:
    rep = json.loads(text[text.find("{\n"):text.rfind("}") + 1])
except Exception as exc:
    print("no report:", exc, text[-1500:]); sys.exit()
ev = [(e["at"], e["what"], e.get("code")) for e in rep["events"] if e["what"] in ("client exited", "gateway gone", "gateway STILL ALIVE", "client killed at the hard limit")]
posts = [r for r in rep["requests"] if r.get("method") == "POST" and r.get("kind")]
h = rep["harvest"]
print("events:", ev)
print("stdout:", repr(rep["stdout"][:300]))
print("stderr:", repr(rep["stderr"][-700:]))
print("model calls:", len(posts), "| lock_dir:", rep["lock_dir"], "| exit_reason:", rep["gateway_state"].get("exit_reason"))
for s in h.get("sessions", []):
    print("session:", {k: s.get(k) for k in ("model", "end_reason", "api_call_count", "input_tokens", "output_tokens", "billing_provider", "cost_status")})
print("usage rows:", [(u["model"], u["task"], u["api_call_count"]) for u in h.get("model_usage", [])])
