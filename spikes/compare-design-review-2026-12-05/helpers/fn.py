import fnmatch, json
allow = ["web_search", "web_extract", "skills_list", "skill_view", "memory", "tool_search", "tool_describe", "mcp__notes__*"]
def ok(n, pats=allow):
    return any(fnmatch.fnmatchcase(n, p) for p in pats)
tests = [
 "mcp__notes__lookup", "mcp__notes__", "mcp__notes__a__b", "mcp__notes__private__delete",  # other server "notes__private"
 "mcp__notes_x__lookup", "MCP__notes__lookup", "mcp__Notes__lookup", "mcp__notes__\nterminal", "mcp__notes__../x",
 "memory", "Memory", "memory ", " memory", "memory\n", "memorу", "web_search\x00", "terminal",
 "", "skill_view", "skill_manage", "tool_call", "web_extract",
]
for t in tests:
    print(repr(t), ok(t))
# wildcard chars inside a server name used to build a pattern
for server in ["a[bc]", "a*", "a?", "my-notes", "x]", "[!a]", "*"]:
    pat = f"mcp__{server}__*"
    own = f"mcp__{server}__tool"
    print("server", repr(server), "pattern", pat, "matches own", fnmatch.fnmatchcase(own, pat),
          "| matches mcp__ab__t:", fnmatch.fnmatchcase("mcp__ab__t", pat),
          "| matches mcp__other__srv__t:", fnmatch.fnmatchcase("mcp__other__srv__t", pat),
          "| matches mcp__b__t:", fnmatch.fnmatchcase("mcp__b__t", pat))
# policy forms
for pol in ['{"allow": "memory"}', '{"allow": ["*"]}', '{"allow": []}', '{"allow": [1]}', '{"allow": null}', '{}', '[]', '{"allow": ["mem*"]}']:
    try:
        pats = json.loads(pol)["allow"]
        r = {n: any(fnmatch.fnmatchcase(n, p) for p in pats) for n in ["memory", "m", "terminal", "e"]}
    except Exception as e:
        r = f"raises {type(e).__name__}: {e}"
    print(pol, "->", r)
