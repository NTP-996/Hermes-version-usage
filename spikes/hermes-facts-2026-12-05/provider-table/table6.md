| id | auth (`auth_type`) | key variables, in order | default base URL | base-URL variable | API mode | defined at |
|---|---|---|---|---|---|---|
| `nous` | oauth_device_code | `NOUS_API_KEY` | `https://inference-api.nousresearch.com/v1` | - | chat_completions | `hermes_cli/auth.py:176`; `plugins/model-providers/nous/__init__.py:71` |
| `openai-codex` | oauth_external | - | `https://chatgpt.com/backend-api/codex` | - | codex_responses | `hermes_cli/auth.py:180`; `plugins/model-providers/openai-codex/__init__.py:6` |
| `openai-api` | api_key | `OPENAI_API_KEY` | `https://api.openai.com/v1` | `OPENAI_BASE_URL` | codex_responses | `hermes_cli/auth.py:181` |
| `xai-oauth` | oauth_external | - | `https://api.x.ai/v1` | `XAI_BASE_URL` | codex_responses | `hermes_cli/auth.py:182` |
| `qwen-oauth` | oauth_external | `QWEN_API_KEY` | `https://portal.qwen.ai/v1` | `HERMES_QWEN_BASE_URL` | chat_completions | `hermes_cli/auth.py:185`; `plugins/model-providers/qwen-oauth/__init__.py:67` |
| `lmstudio` | api_key | `LM_API_KEY` | `http://127.0.0.1:1234/v1` | `LM_BASE_URL` | chat_completions | `hermes_cli/auth.py:186`; `plugins/model-providers/lmstudio/__init__.py:40` |
| `zai` | api_key | `GLM_API_KEY`, `ZAI_API_KEY`, `Z_AI_API_KEY` | `https://api.z.ai/api/paas/v4` | `GLM_BASE_URL` | chat_completions | `hermes_cli/auth.py:187`; `plugins/model-providers/zai/__init__.py:73` |
| `kimi-coding` | api_key | `KIMI_API_KEY`, `KIMI_CODING_API_KEY` | `https://api.moonshot.ai/v1` | `KIMI_BASE_URL` | chat_completions (default) | `hermes_cli/auth.py:191` |
| `kimi-coding-cn` | api_key | `KIMI_CN_API_KEY` | `https://api.moonshot.cn/v1` | - | chat_completions (default) | `hermes_cli/auth.py:193` |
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
| `meta-ai` | api_key | `MODEL_API_KEY`, `META_API_KEY`, `META_MODEL_API_KEY` | `EXPR:os.getenv('META_BASE_URL', '').strip() or 'https://api.meta.ai/v1'` | `META_BASE_URL` | codex_responses | `plugins/model-providers/meta-ai/__init__.py:57` |
| `nebius-token-factory` | api_key | `NEBIUS_API_KEY`, `NEBIUS_TOKEN_FACTORY_API_KEY` | `https://api.tokenfactory.nebius.com/v1` | `NEBIUS_BASE_URL` | chat_completions | `plugins/model-providers/nebius-token-factory/__init__.py:34` |
| `novita` | api_key | `NOVITA_API_KEY` | `https://api.novita.ai/openai/v1` | `NOVITA_BASE_URL` | chat_completions | `plugins/model-providers/novita/__init__.py:7` |
| `openrouter` | api_key | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1` | `OPENROUTER_BASE_URL` | chat_completions | `plugins/model-providers/openrouter/__init__.py:207` |
| `router` | api_key | `RAMP_ROUTER_API_KEY`, `ROUTER_API_KEY` | `EXPR:_base_url()` | `RAMP_ROUTER_BASE_URL` | codex_responses | `plugins/model-providers/router/__init__.py:290` |
| `upstage` | api_key | `UPSTAGE_API_KEY` | `https://api.upstage.ai/v1` | `UPSTAGE_BASE_URL` | chat_completions | `plugins/model-providers/upstage/__init__.py:50` |
