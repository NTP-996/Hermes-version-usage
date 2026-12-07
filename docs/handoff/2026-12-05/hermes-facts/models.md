# Compare C1 facts: models, keys, prices and notices

> **Hand-off record: partial and unverified.** The extraction was cut off by a usage limit on 2026-12-05 before
> this sheet was finished, and no checker read it. The Hermes clones it cites were not carried into the
> repository. Check a fact against Hermes' source before relying on it (EPIC-03, feature 03.2).

Source: three Hermes Agent clones (`spikes/compare-2026-12-04/<version>/hermes-agent`), read-only, nothing run.
Paths are relative to a clone. Line numbers are for **v0.23.6** unless a version is named.
"(inference)" marks what I conclude; everything else is quoted from source.

---

## 1. `GET /api/model/options`

**Where**

- Dashboard route: `hermes_cli/web_routers/models.py:161` (`@router.get("/api/model/options")`, `async def get_model_options(profile: Optional[str] = None, refresh: bool = False, include_unconfigured: bool = False, explicit_only: bool = False)`). File is byte-identical in v0.23.4, v0.23.5, v0.23.6.
- The gateway's API server has a twin: `gateway/platforms/api_server.py:1553` (`("GET", "/api/model/options", self._handle_model_options)`), handler at `:2332`; its `include_unconfigured` default is **True** (`:2337-2338`, `request.query.get("include_unconfigured"), default=True`), the dashboard's default is **False**.
- Builder (both routes): `hermes_cli.inventory.build_model_options_payload(ctx, *, explicit_only=False, include_unconfigured=False, refresh=False) -> dict` (`hermes_cli/inventory.py:211`), called with `load_picker_context()` (`hermes_cli/inventory.py:41`). (`web_routers/models.py:179`, "from hermes_cli.inventory import build_model_options_payload, load_picker_context")
- The dashboard runs it in a thread pool under the requested profile: `with _config_profile_scope(profile): return build_model_options_payload(load_picker_context(), explicit_only=..., include_unconfigured=..., refresh=...)` (`web_routers/models.py:186-189`).
- It refuses with **503** `"Restart required: <msg>"` when the dashboard process runs older code than the checkout on disk (`web_routers/models.py:174-177`, `_dashboard_code_skew_guard()`), and 500 `"Failed to list model options"` on any other error (`:173`).

**Can a plugin backend call it in-process?** Yes (inference from the code, no doc sentence promises it): it is a plain module-level function with lazy imports; the dashboard route itself does exactly `from hermes_cli.inventory import build_model_options_payload, load_picker_context`. It is synchronous and can block (see below), so call it off the event loop (the route uses `run_in_threadpool`, `:191`). The route's own comment: "the build can block 15s on a models.dev cache miss" (`web_routers/models.py:183-184`). It is not listed anywhere as "public plugin API" (see "Not found").

**JSON shape**

Top level (`hermes_cli/inventory.py:154`): `{"providers": [row, ...], "model": <model.default>, "provider": <model.provider>}`.

`load_picker_context()` reads `model.default` (fallback `model.name`), `model.provider`, `model.base_url`, `providers`, `custom_providers` (via `get_compatible_custom_providers(cfg)`) and `model_catalog.excluded_providers` from the settings (`hermes_cli/inventory.py:46-62`).

Row fields (all rows are dicts; optional fields are absent, not null, unless said):

| Field | Type | Meaning | Evidence |
|---|---|---|---|
| `slug` | str | the `--provider` / `model.provider` value | `hermes_cli/model_switch_providers.py:763`, docstring `:1241` "``slug`` (the --provider value)" |
| `name` | str | display name | same |
| `is_current` | bool | row is the configured provider | same |
| `is_user_defined` | bool | `True` for rows from `providers:`, `custom_providers:` and the bare `model.provider: custom` endpoint; `False` for built-ins | `model_switch_providers.py:763` (False), `:780` (True) |
| `models` | list[str] | model ids (capped by `max_models`; not capped here: no cap is passed) | `:764` |
| `total_models` | int | | `:765` |
| `source` | str | `"built-in"`, `"hermes"`, `"canonical"`, `"user-config"`, `"model-config"` (bare custom endpoint), plus `"local-runtime"`, `"virtual"` (MoA), `"configured-current"` (current provider without credentials) | docstring `model_switch_providers.py:1241-1243`; `inventory.py:1079`, `:1148`, `:729` |
| `api_url` | str | only on user-defined rows: the endpoint base URL | `model_switch_providers.py:782` |
| `native_catalog_empty` | bool | only on user-defined rows | `:782` |
| `aliases` | list[str] | only on user-defined rows: every accepted spelling (`custom:<key>` etc.) | `inventory.py:657` |
| `authenticated` | bool | `False` only for skeleton rows (`source == "canonical"` and no models) and the credential-less current row | `inventory.py:838`, `:729` |
| `auth_type`, `key_env`, `warning` | str | only on skeleton / unauthenticated rows (and `local-runtime`: `auth_type: "local"`, `warning: None`; MoA: `auth_type: "virtual"`) | `inventory.py:842-846`, `:1079`, `:1148` |
| `pricing` | dict | `{model_id: {"input": str, "output": str, "cache": str or None, "free": bool}}`; strings are **display strings in $ per million tokens**: `"$3.00"`, `"free"`, `"?"`, or `""` when unknown. Present only when the price cache has an entry (see network note). Nous rows may add `discount_percent`, `was_input`, `was_output` | `inventory.py:897-899` ("Set ``row["pricing"] = {model_id: {input, output, cache \| None, free}}``"), `:960-977`; formatter `hermes_cli/models_pricing.py:125-142` |
| `capabilities` | dict | `{model_id: {"fast": bool, "reasoning": bool, optional "ultrafast": True, "daybreak": True, "can_disable_reasoning": bool}}` | `inventory.py:526-581` |
| `featured_models` | list[str] | shortlist for aggregator rows, `[]` otherwise | `inventory.py:589-640` |
| `limit` | dict | rate-limited credential pool: `{"scope": "account", "resets_at": iso}` or `{"scope": "models", "models": {id: iso}}` | `inventory.py:271-273` |
| `usage` | dict | subscription windows: `{"windows": [{"label", "used_percent", "resets_at", "scope"}]}` or `{"accounts": [{"id","label","windows","state","resets_at"}]}` | `inventory.py:296-340`, `:416-419` |
| Nous only | | `free_tier`, `free_tier_pending`, `pricing_pending`, `unavailable_models`, `plan_usage`, and (v0.23.6) `usage_multipliers`, `usage_basis`, `usage_basis_name`, `usage_free_models` / (v0.23.4, v0.23.5) `usage_levels` | `inventory.py:938-1003` |

**What it reads; network**

The design sentence "Listing models (`GET /api/model/options`) only reads cached catalogs" is only partly true. With `refresh=False` (the default) the builder calls `build_models_payload(..., pricing=True, pricing_cache_only=not refresh, ..., for_picker=True, fast_custom_probe=False, refresh=refresh, probe_custom_providers=refresh, probe_current_custom_provider=not refresh, non_blocking_catalogs=not refresh)` (`inventory.py:228-234`). Consequences:

- Provider catalogs (built-in providers): disk cache only, `$HERMES_HOME/provider_models_cache.json`, TTL 1 h (`hermes_cli/models.py:1757`, `:1763`, `:1844`); a stale or missing entry **starts a background refresh thread** that calls the provider (`hermes_cli/models.py:2016-2018`, "_spawn_swr_refresh(normalized)"). Docstring: "provider catalogs come from the disk cache only and stale/missing ones warm in the background" (`inventory.py:218-220`).
- models.dev registry: `fetch_models_dev()` is called with the network **allowed** (`model_switch_providers.py:1277`, `data = fetch_models_dev()`). It serves memory, then disk (`$HERMES_HOME/models_dev_cache.json`, TTL 4 h), and a stale copy starts a background refresh; with **no cache at all it fetches `https://models.dev/api.json` in the foreground**, deadline 15 s (`agent/models_dev.py:27-30`, `:492-547`, "singleflight foreground fetch").
- **The current custom endpoint is probed live** (`probe_current_custom_provider=not refresh`): `GET <base_url>/models` (native Ollama `/api/tags` for Ollama endpoints) with the endpoint's key, 5 s budget (`inventory.py:224-225` "``fast_custom_probe=False`` keeps the live probe of the current custom endpoint on its full 5s discovery budget"; `model_switch_providers.py:608-636`). Other saved custom endpoints are read from cache only (`:637-648`).
- **LM Studio is probed live** when `LM_API_KEY` or `LM_BASE_URL` is set or `model.provider` is `lmstudio`: `fetch_lmstudio_models(..., base_url=lm_base, timeout=1.5)`, default `http://127.0.0.1:1234/v1` (`model_switch_providers.py:1215-1228`, "Left live even on the non-blocking path").
- Prices: cache only in the answer (`pricing_cache_only=not refresh`), then `_prewarm_pricing_async(...)` **starts a background thread that fetches prices** for every row (`inventory.py:237-239`, `:1084-1125`).
- Subscription usage: read from cache, then `refresh_account_usage_async(wanted)` asks for a **background refresh with the user's sign-in** (`inventory.py:341-342`).
- **It reads the sign-in store.** `_apply_limits` and `_apply_usage` call `hermes_cli.auth.read_credential_pool()` and `agent.credential_pool.load_pool(slug)` (`inventory.py:250-262`, `:320`, `:377`); row detection reads `auth.json` and, for Anthropic, the Claude Code credential files (`model_switch_providers.py:887-906`, "read_claude_code_credentials"). No secret is put in the answer ("No secrets, raw payloads or base URLs ride the wire", `inventory.py:364`).
- **It can write the settings file.** A successful live probe of a `custom_providers` endpoint is saved back: `_save_discovered_models_to_config(...)` sets `entry["models"]` and `entry["models_discovered"] = True` and calls `save_config(cfg)` (`model_switch_providers.py:29-66`, call at `:1178-1184`). The dashboard's own comment: "this GET lazily PERSISTS discovered custom-provider models" (`web_routers/models.py:226-227`). With `refresh=False` this happens only for the **current** `custom_providers` endpoint.
- `refresh=True`: clears the provider-model cache, probes every custom endpoint and blocks on live provider fetches (`model_switch_providers.py:1263-1269`; `inventory.py:233`).

**Local models and named custom providers: are they in the answer?**

| Kind | In the answer? | Row | Evidence |
|---|---|---|---|
| Named `custom_providers:` entries | Yes, one row per (endpoint, credential, api_mode, headers, name prefix); several "Ollama — X" entries on one host become one row | `slug` = `custom_provider_slug(display_name, provider_key)` (i.e. `custom:<name>`), `is_user_defined: True`, `source: "user-config"`, `api_url` | `model_switch_providers.py:1108-1186` |
| `providers:` dict entries | Yes; `slug` = the key in `providers:` | `is_user_defined: True`, `source: "user-config"` | `model_switch_providers.py:991-1048` |
| Bare custom endpoint (`model.provider: custom` + `model.base_url`, no named entry) | Yes | `slug: "custom"`, `name: "Custom endpoint"`, `source: "model-config"` | `model_switch_providers.py:1051-1105` |
| Ollama (local) | Only as a custom endpoint (named entry, `providers.ollama`, or bare custom); there is no credential-less built-in Ollama row. Models come from the native catalog when the entry/slug is named `ollama` | | `model_switch_providers.py:1035`, `:1172` (`"ollama" if "ollama" in {slug, name} else "custom"`) |
| LM Studio | Yes when it is the current provider or `providers.lmstudio` exists (or `LM_API_KEY`/`LM_BASE_URL` set); live-probed | `slug: "lmstudio"`, `source: "hermes"` | `model_switch_providers.py:821-841`, `:1215-1228` |
| Hermes-managed local runtime (llama.cpp, staged GGUF files) | Yes when models are staged | `slug` = `LLAMACPP_PROVIDER_ID`, `name: "Local"`, `source: "local-runtime"`, `auth_type: "local"` | `inventory.py:1053-1081` |
| Providers without credentials | Only with `include_unconfigured=true` (skeleton rows, `models: []`, `authenticated: False`) | | `inventory.py:686-734` |
| Hidden providers | `model_catalog.excluded_providers` removes rows | | `inventory.py:59`, `:697-701` |

**Versions:** `web_routers/models.py` identical in all three. `inventory.py` and `model_switch_providers.py` identical in v0.23.4 and v0.23.5; v0.23.6 changes only the Nous plan fields (`usage_levels` → `usage_multipliers`/`usage_basis`/`usage_basis_name`/`usage_free_models`, `inventory.py:992-1002`) and no longer re-offers a retired saved model (`model_switch_providers.py:1343-1348`, `model_retirement`).

---

## 2. Provider registry and model settings

**Where the registry lives** (two sources, merged at run time):

- Built-in rows: `_REGISTRY_ROWS` in `hermes_cli/auth.py:175-243`, exposed as `PROVIDER_REGISTRY: dict[str, ProviderConfig]` (`hermes_cli/auth.py:244`). `ProviderConfig` fields: `id, name, auth_type, portal_base_url, inference_base_url, client_id, scope, extra, api_key_env_vars, base_url_env_var` (`hermes_cli/auth.py:149-160`, "api_key_env_vars: tuple = ()  # API-key providers: env vars to check, in priority order").
- Provider profiles: one folder per provider under `plugins/model-providers/<name>/` (bundled) and `$HERMES_HOME/plugins/model-providers/<name>/` (user, overrides a bundled one of the same name), each registering a `providers.base.ProviderProfile` (`plugins/model-providers/README.md:17-26`; fields `name, api_mode = "chat_completions", aliases, env_vars, base_url, auth_type = "api_key"`, `providers/base.py:176-199`). Profiles are mirrored into `PROVIDER_REGISTRY` (`hermes_cli/auth_plugin_providers.py:261`, "Mirror provider-plugin profiles into ``PROVIDER_REGISTRY``"), except `kimi-coding`, `kimi-coding-cn`, `zai`, `openrouter`, `custom` (`hermes_cli/auth_plugin_providers.py:30`). **`openrouter` and `custom` are never in `PROVIDER_REGISTRY`** ("runtime_provider relies on ``openrouter not in PROVIDER_REGISTRY``", `:28-29`).
- Transport, aggregator flag and extra variables: `HERMES_OVERLAYS` in `hermes_cli/providers.py:28-94`; transport → API mode map `TRANSPORT_TO_API_MODE` (`hermes_cli/providers.py:159-162`: `openai_chat → chat_completions`, `anthropic_messages`, `codex_responses`, `bedrock_converse`).
- Public for plugins: `providers` and `providers.base` (whole modules: `list_providers()`, `get_provider_profile(name)`), not `hermes_cli.auth.PROVIDER_REGISTRY` (`website/docs/developer-guide/plugins/public-api.md`, rows "`providers` | whole module").

**Full table** (v0.23.6; generated by parsing the two sources, not by running Hermes). "auth" values: `api_key` = an API key from the listed variables; `oauth_device_code` / `oauth_external` / `oauth_minimax` = a sign-in kept in `auth.json`; `aws_sdk` = AWS SDK credentials; `vertex` = Google service account / ADC. "API mode" is the profile's `api_mode` or the overlay's transport; see the caveats under the table.

| id | auth (`auth_type`) | key variables, in order | default base URL | base-URL variable | API mode | defined at |
|---|---|---|---|---|---|---|
| `nous` | oauth_device_code | `NOUS_API_KEY` | `https://inference-api.nousresearch.com/v1` | - | chat_completions | `hermes_cli/auth.py:176`; `plugins/model-providers/nous/__init__.py:71` |
| `openai-codex` | oauth_external | - | `https://chatgpt.com/backend-api/codex` | - | codex_responses | `hermes_cli/auth.py:180`; `plugins/model-providers/openai-codex/__init__.py:6` |
| `openai-api` | api_key | `OPENAI_API_KEY` | `https://api.openai.com/v1` | `OPENAI_BASE_URL` | codex_responses | `hermes_cli/auth.py:181` |
| `xai-oauth` | oauth_external | - | `https://api.x.ai/v1` | `XAI_BASE_URL` | codex_responses | `hermes_cli/auth.py:182` |
| `qwen-oauth` | oauth_external | `QWEN_API_KEY` | `https://portal.qwen.ai/v1` | `HERMES_QWEN_BASE_URL` | chat_completions | `hermes_cli/auth.py:185`; `plugins/model-providers/qwen-oauth/__init__.py:67` |
| `lmstudio` | api_key | `LM_API_KEY` | `http://127.0.0.1:1234/v1` | `LM_BASE_URL` | chat_completions | `hermes_cli/auth.py:186`; `plugins/model-providers/lmstudio/__init__.py:40` |
| `zai` | api_key | `GLM_API_KEY`, `ZAI_API_KEY`, `Z_AI_API_KEY` | `https://api.z.ai/api/paas/v4` | `GLM_BASE_URL` | chat_completions | `hermes_cli/auth.py:187`; `plugins/model-providers/zai/__init__.py:73` |
| `kimi-coding` | api_key | `KIMI_API_KEY`, `KIMI_CODING_API_KEY` | `https://api.moonshot.ai/v1` | `KIMI_BASE_URL` | chat_completions | `hermes_cli/auth.py:191`; `plugins/model-providers/kimi-coding/__init__.py:76` |
| `kimi-coding-cn` | api_key | `KIMI_CN_API_KEY` | `https://api.moonshot.cn/v1` | - | chat_completions | `hermes_cli/auth.py:193`; `plugins/model-providers/kimi-coding/__init__.py:78` |
| `stepfun` | api_key | `STEPFUN_API_KEY` | `https://api.stepfun.ai/step_plan/v1` | `STEPFUN_BASE_URL` | chat_completions | `hermes_cli/auth.py:194`; `plugins/model-providers/stepfun/__init__.py:6` |
| `arcee` | api_key | `ARCEEAI_API_KEY` | `https://api.arcee.ai/api/v1` | `ARCEE_BASE_URL` | chat_completions | `hermes_cli/auth.py:195`; `plugins/model-providers/arcee/__init__.py:6` |
| `gmi` | api_key | `GMI_API_KEY` | `https://api.gmi-serving.com/v1` | `GMI_BASE_URL` | chat_completions | `hermes_cli/auth.py:196`; `plugins/model-providers/gmi/__init__.py:7` |
| `actual` | api_key | `ACTUAL_API_KEY` | `https://api.actual.inc/v1` | `ACTUAL_BASE_URL` | chat_completions | `hermes_cli/auth.py:197`; `plugins/model-providers/actual/__init__.py:82` |
| `minimax` | api_key | `MINIMAX_API_KEY` | `https://api.minimax.io/anthropic` | `MINIMAX_BASE_URL` | anthropic_messages | `hermes_cli/auth.py:198`; `plugins/model-providers/minimax/__init__.py:40` |
| `minimax-oauth` | oauth_minimax | - | `https://api.minimax.io/anthropic` | - | anthropic_messages | `hermes_cli/auth.py:199`; `plugins/model-providers/minimax/__init__.py:51` |
| `anthropic` | api_key | `ANTHROPIC_API_KEY`, `ANTHROPIC_TOKEN`, `CLAUDE_CODE_OAUTH_TOKEN` | `https://api.anthropic.com` | `ANTHROPIC_BASE_URL` | anthropic_messages | `hermes_cli/auth.py:210`; `plugins/model-providers/anthropic/__init__.py:53` |
| `alibaba` | api_key | `DASHSCOPE_API_KEY` | `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` | `DASHSCOPE_BASE_URL` | chat_completions | `hermes_cli/auth.py:212`; `plugins/model-providers/alibaba/__init__.py:22` |
| `alibaba-coding-plan` | api_key | `ALIBABA_CODING_PLAN_API_KEY`, `DASHSCOPE_API_KEY` | `https://coding-intl.dashscope.aliyuncs.com/v1` | `ALIBABA_CODING_PLAN_BASE_URL` | chat_completions | `hermes_cli/auth.py:214`; `plugins/model-providers/alibaba-coding-plan/__init__.py:22` |
| `minimax-cn` | api_key | `MINIMAX_CN_API_KEY` | `https://api.minimaxi.com/anthropic` | `MINIMAX_CN_BASE_URL` | anthropic_messages | `hermes_cli/auth.py:216`; `plugins/model-providers/minimax/__init__.py:45` |
| `deepseek` | api_key | `DEEPSEEK_API_KEY` | `https://api.deepseek.com/v1` | `DEEPSEEK_BASE_URL` | chat_completions | `hermes_cli/auth.py:218`; `plugins/model-providers/deepseek/__init__.py:54` |
| `xai` | api_key | `XAI_API_KEY` | `https://api.x.ai/v1` | `XAI_BASE_URL` | codex_responses | `hermes_cli/auth.py:219`; `plugins/model-providers/xai/__init__.py:7` |
| `nvidia` | api_key | `NVIDIA_API_KEY` | `https://integrate.api.nvidia.com/v1` | `NVIDIA_BASE_URL` | chat_completions | `hermes_cli/auth.py:220`; `plugins/model-providers/nvidia/__init__.py:27` |
| `ai-gateway` | api_key | `AI_GATEWAY_API_KEY` | `https://ai-gateway.vercel.sh/v1` | `AI_GATEWAY_BASE_URL` | chat_completions | `hermes_cli/auth.py:221`; `plugins/model-providers/ai-gateway/__init__.py:21` |
| `opencode-zen` | api_key | `OPENCODE_ZEN_API_KEY` | `https://opencode.ai/zen/v1` | `OPENCODE_ZEN_BASE_URL` | chat_completions | `hermes_cli/auth.py:223`; `plugins/model-providers/opencode-zen/__init__.py:130` |
| `opencode-go` | api_key | `OPENCODE_GO_API_KEY` | `https://opencode.ai/zen/go/v1` | `OPENCODE_GO_BASE_URL` | chat_completions | `hermes_cli/auth.py:227`; `plugins/model-providers/opencode-zen/__init__.py:136` |
| `kilocode` | api_key | `KILOCODE_API_KEY` | `https://api.kilo.ai/api/gateway` | `KILOCODE_BASE_URL` | chat_completions | `hermes_cli/auth.py:229`; `plugins/model-providers/kilocode/__init__.py:6` |
| `huggingface` | api_key | `HF_TOKEN` | `https://router.huggingface.co/v1` | `HF_BASE_URL` | chat_completions | `hermes_cli/auth.py:230`; `plugins/model-providers/huggingface/__init__.py:6` |
| `xiaomi` | api_key | `XIAOMI_API_KEY` | `https://api.xiaomimimo.com/v1` | `XIAOMI_BASE_URL` | chat_completions | `hermes_cli/auth.py:231`; `plugins/model-providers/xiaomi/__init__.py:6` |
| `tencent-tokenhub` | api_key | `TOKENHUB_API_KEY` | `https://tokenhub.tencentmaas.com/v1` | `TOKENHUB_BASE_URL` | chat_completions | `hermes_cli/auth.py:232`; `plugins/model-providers/tencent-tokenhub/__init__.py:37` |
| `tencent-tokenplan` | api_key | `TOKENPLAN_API_KEY` | `https://api.lkeap.cloud.tencent.com/plan/anthropic` | `TOKENPLAN_BASE_URL` | anthropic_messages | `hermes_cli/auth.py:234` |
| `ollama-cloud` | api_key | `OLLAMA_API_KEY` | `https://ollama.com/v1` | `OLLAMA_BASE_URL` | chat_completions | `hermes_cli/auth.py:236`; `plugins/model-providers/ollama-cloud/__init__.py:38` |
| `bedrock` | aws_sdk | - | `https://bedrock-runtime.us-east-1.amazonaws.com` | `BEDROCK_BASE_URL` | bedrock_converse | `hermes_cli/auth.py:237`; `plugins/model-providers/bedrock/__init__.py:11` |
| `vertex` | vertex | - | `https://aiplatform.googleapis.com` | - | chat_completions | `hermes_cli/auth.py:241`; `plugins/model-providers/vertex/__init__.py:28` |
| `azure-foundry` | api_key | `AZURE_FOUNDRY_API_KEY` | (none) | `AZURE_FOUNDRY_BASE_URL` | chat_completions | `hermes_cli/auth.py:242`; `plugins/model-providers/azure-foundry/__init__.py:7` |
| `alibaba-cn` | api_key | `DASHSCOPE_API_KEY` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `DASHSCOPE_CN_BASE_URL` | chat_completions | `plugins/model-providers/alibaba/__init__.py:27` |
| `alibaba-token-plan` | api_key | `ALIBABA_TOKEN_PLAN_API_KEY` | `https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` | `ALIBABA_TOKEN_PLAN_BASE_URL` | chat_completions | `plugins/model-providers/alibaba/__init__.py:35` |
| `alibaba-token-plan-cn` | api_key | `ALIBABA_TOKEN_PLAN_CN_API_KEY`, `ALIBABA_TOKEN_PLAN_API_KEY` | `https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1` | `ALIBABA_TOKEN_PLAN_CN_BASE_URL` | chat_completions | `plugins/model-providers/alibaba/__init__.py:43` |
| `alibaba-coding-plan-cn` | api_key | `ALIBABA_CODING_PLAN_CN_API_KEY`, `ALIBABA_CODING_PLAN_API_KEY`, `DASHSCOPE_API_KEY` | `https://coding.dashscope.aliyuncs.com/v1` | `ALIBABA_CODING_PLAN_CN_BASE_URL` | chat_completions | `plugins/model-providers/alibaba-coding-plan/__init__.py:31` |
| `commandcode` | api_key | `COMMANDCODE_API_KEY` | `https://api.commandcode.ai/provider/v1` | `COMMANDCODE_BASE_URL` | chat_completions | `plugins/model-providers/commandcode/__init__.py:73` |
| `commandcode-anthropic` | api_key | `COMMANDCODE_API_KEY` | `https://api.commandcode.ai/provider/v1` | `COMMANDCODE_ANTHROPIC_BASE_URL` | anthropic_messages | `plugins/model-providers/commandcode/__init__.py:88` |
| `custom` | api_key | - | (none) | - | chat_completions | `plugins/model-providers/custom/__init__.py:95` |
| `deepinfra` | api_key | `DEEPINFRA_API_KEY` | `https://api.deepinfra.com/v1/openai` | `DEEPINFRA_BASE_URL` | chat_completions | `plugins/model-providers/deepinfra/__init__.py:53` |
| `fireworks` | api_key | `FIREWORKS_API_KEY` | `https://api.fireworks.ai/inference/v1` | - | chat_completions | `plugins/model-providers/fireworks/__init__.py:29` |
| `solstice` | oauth_external | - | `https://generativelanguage.googleapis.com/v1beta` | - | chat_completions | `plugins/model-providers/google/account.py:151` |
| `gemini` | api_key | `GOOGLE_API_KEY`, `GEMINI_API_KEY` | `https://generativelanguage.googleapis.com/v1beta` | - | chat_completions | `plugins/model-providers/google/api_key.py:107` |
| `meta-ai` | api_key | `MODEL_API_KEY`, `META_API_KEY`, `META_MODEL_API_KEY` | `https://api.meta.ai/v1` | `META_BASE_URL` | codex_responses | `plugins/model-providers/meta-ai/__init__.py:57` |
| `nebius-token-factory` | api_key | `NEBIUS_API_KEY`, `NEBIUS_TOKEN_FACTORY_API_KEY` | `https://api.tokenfactory.nebius.com/v1` | `NEBIUS_BASE_URL` | chat_completions | `plugins/model-providers/nebius-token-factory/__init__.py:34` |
| `novita` | api_key | `NOVITA_API_KEY` | `https://api.novita.ai/openai/v1` | `NOVITA_BASE_URL` | chat_completions | `plugins/model-providers/novita/__init__.py:7` |
| `openrouter` | api_key | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1` | `OPENROUTER_BASE_URL` | chat_completions | `plugins/model-providers/openrouter/__init__.py:207` |
| `router` | api_key | `RAMP_ROUTER_API_KEY`, `ROUTER_API_KEY` | `https://api.router.com/v1` | `RAMP_ROUTER_BASE_URL` | codex_responses | `plugins/model-providers/router/__init__.py:290` |
| `upstage` | api_key | `UPSTAGE_API_KEY` | `https://api.upstage.ai/v1` | `UPSTAGE_BASE_URL` | chat_completions | `plugins/model-providers/upstage/__init__.py:50` |

Notes on the table:

- **Nothing in the registry is "no authentication: local"** as an `auth_type`. Local servers are: `lmstudio` (key optional: with no key Hermes uses a placeholder, `hermes_cli/auth.py:2214-2218`, "No-auth LM Studio: a placeholder"), `actual` on a loopback URL, the managed `llamacpp` runtime (`hermes_cli/providers.py:615-616`), and `custom` with `model.base_url` (Ollama, vLLM, llama.cpp), which gets the key `"no-key-required"` when none is found (`hermes_cli/runtime_provider_backends.py:207-209`).
- Aliases that matter: `ollama`, `local`, `vllm`, `llamacpp`, `llama.cpp`, `llama-cpp` → `custom`; **`openai` → `openrouter`**; `claude`, `claude-code` → `anthropic`; `chatgpt`, `codex` → `openai-codex`; `google` → `gemini` (`hermes_cli/providers.py:116-138`; profile aliases in the plugin files).
- `anthropic`: `CLAUDE_CODE_OAUTH_TOKEN` and `ANTHROPIC_TOKEN` are sign-in tokens, not API keys, though listed as key variables (`hermes_cli/auth.py:205-209`, "CLAUDE_CODE_OAUTH_TOKEN is NOT an API key despite auth_type=\"api_key\""). The run-time order for Anthropic is `ANTHROPIC_TOKEN`, `CLAUDE_CODE_OAUTH_TOKEN`, then `ANTHROPIC_API_KEY`, then the pool, then the Claude Code login file (`agent/anthropic_credentials.py:703-721`).
- `nous`: sign-in (`oauth_device_code`); the profile also lists `NOUS_API_KEY` (`plugins/model-providers/nous/__init__.py:72`).
- `vertex`: the registry row has no static URL ("Vertex's endpoint is computed per request from project_id + region", `hermes_cli/auth.py:239-241`).
- `moa` ("Mixture of Agents") is a virtual provider: `auth_type="virtual"`, base `moa://local` (`hermes_cli/providers.py:29`).
- `solstice` is hidden (`hidden=True`) and a sign-in provider.
- No bundled provider has `auth_type="external_process"` (the type exists for plugin providers, `providers/base.py:199`, `:261`).
- API mode is not always the table value: host-mandated modes win (`api.anthropic.com` or a URL ending `/anthropic` → `anthropic_messages`; official OpenAI hosts, `api.x.ai`, `api.meta.ai`, `api.router.com` → `codex_responses`; `api.actual.inc` → `chat_completions`; `api.kimi.com/coding` → `anthropic_messages`) (`hermes_cli/providers.py:411-440`, `hermes_cli/runtime_provider.py:130-168`); `nous` picks per model (`hermes_cli/providers.py:443-460`); `opencode-zen`/`opencode-go` pick per model (`hermes_cli/auth.py:225-226`, "api_mode is per-model"); `azure-foundry` takes `model.api_mode` (`hermes_cli/providers.py:85-86`).

**Versions:** v0.23.5 and v0.23.6 have the same built-in rows and the same profiles. v0.23.4 differs: `gemini` is also a built-in row with a base-URL variable (`hermes_cli/auth.py` v0.23.4, `("gemini", "Google AI Studio", "https://generativelanguage.googleapis.com/v1beta", ("GOOGLE_API_KEY", "GEMINI_API_KEY"), "GEMINI_BASE_URL")`), its profile lives in `plugins/model-providers/gemini/__init__.py` (v0.23.5/6: `plugins/model-providers/google/api_key.py`), and `solstice` lives in `plugins/model-providers/solstice/__init__.py` with base `https://generativelanguage.googleapis.com/v1alpha` (v0.23.5/6: `.../v1beta`, `google/account.py`). `HERMES_OVERLAYS` and the alias table are identical in all three.

**How the settings name the model** (`config.yaml`, section `model`)

| Key | Meaning | Evidence |
|---|---|---|
| `model` (bare string) | legacy: the model id only; default settings have `"model": ""` | `hermes_cli/config_defaults.py:23`; `hermes_cli/runtime_provider.py:554-556` (`return {"default": model_cfg.strip()}`) |
| `model.default` | the model id. `model.model` and `model.name` are aliases, moved to `default` on load (precedence `default` > `model` > `name`) | `hermes_cli/config_model_section.py:25-33`; `cli-config.yaml.example:80-81` |
| `model.provider` | provider id, alias, `custom`, `custom:<name>` or the name/key of a named custom provider; `"auto"` or empty = detect from credentials. Order of the request: explicit argument, then `model.provider`, then `HERMES_INFERENCE_PROVIDER`, else `auto` | `hermes_cli/runtime_provider.py:578-590`, "Config beats the env"; `cli-config.yaml.example:83-113` |
| `model.base_url` | endpoint. Used when `model.provider` matches the provider being resolved (`_config_base_url_for_provider`), for bare `custom` only when trusted (provider is `custom` or an alias of it, or the host is loopback). `model.api_base` is an alias, migrated to `base_url` | `hermes_cli/runtime_provider.py:374-380`, `:106-121`; `hermes_cli/config_model_section.py:15-24` |
| `model.api_mode` | wire protocol: `chat_completions`, `codex_responses`, `anthropic_messages`, `bedrock_converse`, `codex_app_server` (or a plugin's own). Honoured only when `model.provider` matches the resolved provider. For bare `custom`: a stored `codex_responses` is ignored unless the URL is an OpenAI/xAI/Meta-type host; else `api_mode` or the URL-detected mode or `chat_completions` | `hermes_cli/runtime_provider.py:137`, `:171-180`, `:224-234`, `:246-256` |
| `model.key_env` (alias `model.api_key_env`) | **name** of the variable holding the key. Read (a) for a registry provider when `model.provider` equals that provider, before the provider's own variables; (b) for bare `custom`, only when the URL in use is exactly `model.base_url` | `hermes_cli/auth.py:355-371`, `:389-393`; `hermes_cli/runtime_provider_custom.py:48-77` |
| `model.api_key` (alias `model.api`) | inline key. Used only on the bare-`custom`/OpenRouter-fallback route and only when the URL in use is `model.base_url` (v0.23.6; v0.23.4/5 check only that the config URL is trusted) | `hermes_cli/runtime_provider_backends.py:128`, `:185-192` |
| `model.context_length`, `model.ollama_num_ctx` | context window override; Ollama `num_ctx` | `cli-config.yaml.example:138-154` |
| `model.streaming` | `false` forces non-streaming | `cli-config.yaml.example:118-127` |
| `model.default_headers` / `model.extra_headers` | extra HTTP headers (OpenAI wire) | `cli-config.yaml.example:159-176` |
| `model.auth_mode`, `model.entra.scope` | Azure Foundry keyless sign-in | `cli-config.yaml.example:129-135` |
| `model.openai_runtime` | `codex_app_server` hands the turn to a `codex app-server` subprocess | `hermes_cli/runtime_provider.py:135-136`, `:1281-1282` |
| `model.supports_vision`, `model.persist_switch_by_default`, `model.switch_context_confirm_tokens`, `model.codex_bin` | read somewhere in `hermes_cli`/`agent` (found by grep of `model_cfg.get(...)`); not examined | (grep only) |

**Named custom providers** (two forms; both end up as provider `custom` at run time):

- New form, mapping `providers: {<key>: {...}}` (default `"providers": {}`, `hermes_cli/config_defaults.py:24`). Entry keys read: `name`, `base_url` (also `url`, `api`), `key_env` / `api_key_env`, `api_key`, `key_cmd` (a command that prints a token), `default_model` (legacy) / `model`, `models`, `api_mode` / `transport`, `extra_headers`, `enabled`, `discover_models`, `session_affinity_header`, `extra_body` (`hermes_cli/runtime_provider_custom.py:280-311`; `hermes_cli/model_switch_providers.py:991-1017`; `cli-config.yaml.example:183-227`).
- Legacy form, list `custom_providers: [{name, base_url, api_key, key_env, model, models, api_mode, provider_key, extra_headers, ...}]` ("legacy list form; modern equivalent is providers: {}", `hermes_cli/config.py:945`; `hermes_cli/runtime_provider_custom.py:315-331`).
- **Reference:** `model.provider` is matched against `custom_provider_aliases(name, key)`: the name, the name with spaces → `-`, the `providers:` key, and each with a `custom:` prefix (canonical slug `custom:<key or name, lowercased, spaces → ->`) (`hermes_cli/providers.py:533-555`). A `providers:` entry needs a `base_url`, else it is skipped (`hermes_cli/runtime_provider_custom.py:292-294`).
- **Key of a named entry:** credential pool owning the URL (unless an explicit key was given), else `key_cmd`, else the first usable of `api_key`, `key_env`; "A declared credential that resolves to nothing gets no implicit host-gated env key"; an empty key becomes the placeholder `no-key-required` (`hermes_cli/runtime_provider_custom.py:929-947`, `:686-696`, `:48-65`). Note: `_match_new_style_provider` prefers `key_env` over `api_key` when building its result (`:297-300`), while `_entry_credential` lists `api_key` first (`:695`); `cli-config.yaml.example:2171` says "`api_key` wins if both are set".
- `providers.<name>.enabled: false` hides and disables an entry (`hermes_cli/runtime_provider.py:1272`, "disabled-provider guard").

---

## 3. Key resolution

**Which function:** `hermes_cli.runtime_provider.resolve_runtime_provider(*, requested=None, explicit_api_key=None, explicit_base_url=None, target_model=None) -> dict` (`hermes_cli/runtime_provider.py:1268`). Returns `{"provider", "api_mode", "base_url", "api_key", "source", "requested_provider", ...}` (`_runtime`, `hermes_cli/runtime_provider.py:362-367`). `api_key` may be a callable (`key_cmd`, Entra ID). Its documented ladder, "order is behavior" (`:1270-1282`):

1. disabled-provider guard (`providers.<name>.enabled: false`)
2. requested-name shortcuts: `moa`, anthropic@azure, `azure-foundry`, `vertex`
3. named custom provider / llamacpp alias / bare-custom direct alias
4. local-endpoint bypass (provider `auto`/unset and `model.base_url` at a non-cloud host)
5. `auth.resolve_provider` → explicit `--api-key`/`--base-url` path
6. **credential pool** (for OpenRouter only without a custom endpoint/override)
7. OAuth specs (nous/codex/xai/qwen) → minimax-oauth → external-process → anthropic env → bedrock → registry `api_key` providers
8. OpenRouter / bare-custom fallback
9. `model.openai_runtime` overlay

**Order in which a key is looked for, by kind of provider**

| Provider kind | Order | Evidence |
|---|---|---|
| Registry API-key provider (e.g. `deepseek`, `zai`, `gemini`, `openai-api`) | (a) explicit `--api-key`; (b) **credential pool** `load_pool(provider)` (rung 6): rows stored in the home's `auth.json` **plus rows seeded on every load from the provider's key variables**, home `.env` before process environment; (c) `_resolve_api_key_provider_secret`: a provider profile's own resolver, then `model.key_env` (only if `model.provider` is this provider), then each of `api_key_env_vars` in order, each read `.env` first then environment, then the credential pool again as "Fallback"; (d) no usable key → `AuthError("No usable credentials found for provider '<id>'. Set <VARS>.")`, code `missing_api_key` | `hermes_cli/runtime_provider.py:1349-1373`, `:814-838`; `agent/credential_pool.py:2803-2840`, `:2686-2725`; `hermes_cli/auth.py:374-419`; `hermes_cli/runtime_provider.py:1110-1134` |
| A `providers:` entry owning `model.base_url` of a registry provider | the entry's own credential replaces the built-in key ("the URL's owner supplies the key; the built-in's env key is another account's") | `hermes_cli/runtime_provider.py:1122-1124` |
| OpenRouter (`openrouter`, or `auto` falling through) | pool (rung 6, only for a plain `openrouter`/`auto` request with no custom endpoint); then explicit key, `OPENROUTER_API_KEY` (`.env` first), `OPENAI_API_KEY` only if bound to the same origin by `OPENAI_BASE_URL` or, unbound, if it looks like an OpenRouter key (`sk-or-`) | `hermes_cli/runtime_provider.py:692-704`; `hermes_cli/runtime_provider_backends.py:164-183` |
| Bare custom endpoint (`model.provider: custom` + `model.base_url`, or alias `ollama`/`vllm`/…) | explicit key; `model.api_key` (URL in use must be `model.base_url`); the variable named by `model.key_env` (same condition); host-gated environment keys (`OLLAMA_API_KEY` only for `ollama.com`, `OPENAI_API_KEY` only for OpenAI hosts or the exact `OPENAI_BASE_URL`, `OPENROUTER_API_KEY` only for `openrouter.ai`, `<VENDOR>_API_KEY` derived from the host name); then a credential pool owning that URL (when no explicit key); else the placeholder `"no-key-required"`. Base URL precedence: explicit > **`CUSTOM_BASE_URL`** > trusted `model.base_url` > `OPENROUTER_BASE_URL` > default | `hermes_cli/runtime_provider_backends.py:118-123`, `:184-209`; `hermes_cli/runtime_provider.py:459-494` |
| Named custom provider | pool owning the URL; `key_cmd`; `api_key`; `key_env`; else `no-key-required` | see section 2 |
| Anthropic | pool (rung 6); then `ANTHROPIC_TOKEN`, `CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_API_KEY`, the pool's token, the Claude Code login file | `agent/anthropic_credentials.py:703-721` |
| Sign-in providers (`nous`, `openai-codex`, `xai-oauth`, `qwen-oauth`, `minimax-oauth`) | pool / `auth.json` state, refreshed by Hermes | `hermes_cli/runtime_provider.py:1356-1367` |

- **`.env` beats the process environment** for provider key variables: `get_env_value_prefer_dotenv(key)` returns `load_env().get(key)` or else the scoped `os.environ` value (`hermes_cli/config.py:2691-2704`, "preferring ``~/.hermes/.env`` over ``os.environ``, so a deliberate .env edit beats a stale value inherited from the parent shell"). `load_env()` reads `<HERMES_HOME>/.env` (`hermes_cli/config.py:2302-2314`). The pool uses the same order (`agent/credential_pool.py:2589-2604`).
- **Not every read prefers `.env`:** `model.key_env`/`providers.<x>.key_env` on custom routes and the host-gated keys are read with `get_secret_str(name)` (`hermes_cli/runtime_provider_custom.py:60`; `hermes_cli/runtime_provider.py:489-494`), which reads the active profile scope and then `os.environ` (`agent/secret_scope.py:248-276`). (inference: in a single-home gateway the home's `.env` has been loaded into that scope/environment at start, so the result is the same; the design's spike reports "A home's `.env` overrides inherited variables".)
- **Inline settings come last or not at all:** `model.api_key` is honoured only on the bare-custom route; for a registry provider there is no inline key in `model` (only `model.key_env`, a variable name).
- An env-seeded pool row is `{"auth_type": "api_key", "access_token": <token>, "base_url", "label": <VAR>}` with source `env:<VAR>` (`agent/credential_pool.py:2634-2640`, `:2724`); the pool keeps a `secret_fingerprint` for such rows (`agent/credential_pool.py:173`, `:2276-2281`). How exactly the row is written to `auth.json` was not traced (see "Not found").
- Under `auto`, provider detection order is in `hermes_cli.auth.resolve_provider` (`hermes_cli/auth.py:1611`, "\"auto\" priority (explicit intent beats a stale OAuth login)"); not traced further, Compare always names the provider.

**Is there a public way for a dashboard plugin to get the key a provider would use?**

- Hermes' written rule (catalog rule 11, identical text in all three versions): "**Credentials come through Hermes, never from files.** A plugin gets secrets only through Hermes's routes. Its declared `requires_env` and `config_schema` secrets are read with `agent.secret_scope.get_secret(NAME)`, which honours the active profile (a bare `os.environ` read can pick up another profile's key under multiplexing). A subscription sign-in (Codex / ChatGPT today) is used only through `credentialed_provider_request` with `requires_auth` ... A plugin never reads `.env` files, Hermes's `auth.json`, another tool's login (a vendor CLI's token file, a browser profile, a keychain) or any other credential store directly, and never refreshes, rotates or writes OAuth tokens or presents itself as another vendor's client. If Hermes has no route for a credential a plugin needs, ask for one in a Hermes issue or PR; the plugin does not work around it." (`website/docs/developer-guide/plugins/catalog-submission.md:152-168`)
- Same rule in the developer guide: "Never read `.env`, `auth.json` or another tool's credential files yourself (catalog rule 11)." (`website/docs/developer-guide/plugins/index.md:1244`); and for sign-ins: a plugin "must **not** read, refresh or rewrite `~/.codex/auth.json` or Hermes's `auth.json`" (`:610-612`).
- `hermes_cli/plugin_provider_requests.py:1-13` (identical in all three versions): "Signed-in provider requests that core makes FOR plugins; the token never reaches plugin code. A plugin that needs the user's subscription sign-in (today: Codex / ChatGPT) must not read, refresh or rewrite Hermes's auth store or ``~/.codex/auth.json``. ... The caller is identified by file location: the nearest stack frame inside an installed plugin directory. Like capabilities this is consent and visibility, not a sandbox. In-process plugin code can still read any file the user can." Only provider today: `"openai-codex"`, origins `https://chatgpt.com:443` and `https://api.openai.com:443` (`:71-73`). Signature: `credentialed_provider_request(provider, method, url, *, json=None, headers=None, timeout=30.0) -> ProviderResponse(status, headers, body)`; raises `PermissionError` (caller not an installed plugin, provider not under `requires_auth`, origin not allowed) and `ProviderNotSignedIn` (`:134-147`, `:27-42`).
- **Public names that return a key value** (listed in `website/docs/developer-guide/plugins/public-api.md`, generated from `hermes_cli/data/plugin_api.json`; "A module row allows the module and every name in it that does not start with an underscore"):
  - `agent.secret_scope.get_secret(name, default=None)` / `get_secret_str(name, default="")` (whole module public): the value of one variable for the active profile; it reads the profile's secret scope, else `os.environ`; it does not open `auth.json` (`agent/secret_scope.py:248-276`, `:290-294`). The rule words it as for the plugin's "declared `requires_env` and `config_schema` secrets".
  - `hermes_cli.config` (whole module public): `get_env_value_prefer_dotenv(key)` (`.env` first, then scoped environment: the same order Hermes uses for provider keys), `get_env_value(key)`, `load_env()`, `load_config()` (`hermes_cli/config.py:2691`, `:2676`, `:2302`).
  - `agent.aux_accounting.main_endpoint_pricing_key(base_url)` (**v0.23.6 only**): "returns the key only when `base_url` is the configured main endpoint (`model.base_url`) ... returns `None` when a credential source (`key_cmd`) owns that endpoint or when config cannot be read" (`website/docs/developer-guide/plugins/index.md:1561-1569`; `agent/aux_accounting.py:88`).
  - `hermes_cli.auth_xai.resolve_xai_http_credentials` / `has_xai_credentials` (**v0.23.6 only** in the list).
  - `agent.credential_pool` (whole module public, all versions): `load_pool(provider)` gives pooled entries with their tokens, but loading it reads `auth.json`, seeds rows and can write the store (`agent/credential_pool.py:2803-2840`), which is exactly what rule 11 forbids a plugin to do by itself. Not a route for Compare.
- **Not public** (absent from the list in all three versions): `hermes_cli.auth.resolve_api_key_provider_credentials(provider_id) -> {"provider", "api_key", "base_url", "source"}` (`hermes_cli/auth.py:2203-2236`; it also falls back to the credential pool), `hermes_cli.runtime_provider.resolve_runtime_provider` (it selects from the pool with `mode="select"`, which "counts and rotates as the pick is made", `hermes_cli/runtime_provider.py:736-744`, i.e. it changes pool state), `hermes_cli.auth.PROVIDER_REGISTRY`, `hermes_cli.inventory`, `hermes_cli.models_pricing`, `hermes_cli.model_cost_guard`. `hermes plugins validate` "warns, without failing, on any other import of a Hermes module (catalog rule 9: public surfaces only)" (`public-api.md:13-15`).
- (inference) The public way that matches Hermes' own order for an API-key provider, without touching the sign-in store: take the variable names from `providers.get_provider_profile(id).env_vars` (public; drop names ending `_BASE_URL`) or from the table above, and read each with `hermes_cli.config.get_env_value_prefer_dotenv(name)`; first non-empty wins. This does not see keys that exist only as pool rows in `auth.json` (added with `hermes auth add`), nor `key_cmd` credentials. The design sentence "the key is read from the live settings in memory" is workable through these calls; it should name them.

**Versions:** `_resolve_api_key_provider_secret`, `_ladder_rungs` and `plugin_provider_requests.py` are identical in v0.23.4, v0.23.5, v0.23.6. `_resolve_openrouter_runtime`: v0.23.6 adds the check that an inline `model.api_key` goes only to `model.base_url` (`base_url == cfg_key_url`, `hermes_cli/runtime_provider_backends.py:189-190`) and a warning helper; v0.23.4 = v0.23.5 lack both. v0.23.6 adds a guard so external-process providers skip the pool rung (`hermes_cli/runtime_provider.py:817-818`). Public list: `main_endpoint_pricing_key`, `resolve_xai_http_credentials`, `has_xai_credentials`, `hermes_cli.config_effective.load_root_config` are in v0.23.6 only; `cron.plugin_api` and the Gemini helpers are in v0.23.5 and v0.23.6, not v0.23.4.

