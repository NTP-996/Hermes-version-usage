# Trial copy of one Hermes version: source facts

> **Hand-off record: partial and unverified.** The extraction was cut off by a usage limit on 2026-12-05 before
> this sheet was finished, and no checker read it. The Hermes clones it cites were not carried into the
> repository. Check a fact against Hermes' source before relying on it (EPIC-03, feature 03.2).

Source: `spikes/compare-2026-12-04/v0.23.{4,5,6}/hermes-agent` (tags v0.23.4 = 8fc03744, v0.23.5 = a428f534,
v0.23.6 = a6d60eda). Paths are relative to the clone. Line numbers are for **v0.23.6** unless a version is named.
"INFERENCE" marks what the source does not state literally. `<root>` = the Hermes data root
(`get_default_hermes_root()`, section 5), `<code>` = the checkout, `<key>` = the install key.
Nothing was run; all facts come from reading source and from static scripts over it.

## 1. How an install is laid out and started

### 1.1 The launcher

- Location: `<code>/.hermes/bin/hermes` and `<code>/.hermes/bin/hermes-acp` (inside the checkout, not the data
  root). (hermes_cli/_launchers.py:861-863, "local = root / ".hermes" / "bin"; local.mkdir(parents=True, exist_ok=True)";
  names from `WINDOWS_BIN_LAUNCHERS = ("hermes", "hermes-acp")` :128)
- Writer: `stage_launcher(name, repo_root, out_dir)` -> `mint_launcher(...)` -> on POSIX
  `_mint_shell_launcher` -> `_write_shell`. (_launchers.py:610-629, 273-286, 560-561, 544-557)
- `stage_launcher` returns `None` and writes nothing when the store Python is not recorded: "Publish one launcher
  bound to store Python, or refuse missing tools". (_launchers.py:610-617, 629)
- Exact POSIX content: `#!/bin/sh\nexec <shlex.join([python, "-I", "-c", script])> "$@"\n`, mode 0755, written to
  `<name>.stage.<pid>` then `os.replace`d. (_launchers.py:545 "body = f'#!/bin/sh\nexec {shlex.join(command)} "$@"\n'";
  :555 "staging.chmod(0o755)"; :260-263). If the file already has exactly these bytes and is executable it is
  left untouched (:547-549).
- `<python>` = absolute path of the store Python: `<store>/<facts.packages.python.entry>/bin/python3`, read from
  `<store>/facts.json`. (_launchers.py:159-176, "rel = ... "bin/python3""; "candidate = runtime / entry / rel")
  The path is used as spelled by `store_root()`; it is **not** symlink-resolved in the default (unstamped) case
  (pm/environments.py:290 "return get_default_hermes_root() / "tools"").
- The `-c` script (`_launcher_script`, _launchers.py:470-541), in order:
  1. `import os, re, sys` / `import contextlib, hashlib, io, pathlib, shutil, subprocess`
  2. `os.environ.pop('PYTHONHOME', None)`, `os.environ.pop('PYTHONPATH', None)`
  3. `sys.path.insert(0, '<absolute resolved checkout path>')` (:481 "root = str(repo_root.resolve())", :504)
  4. the `_hermes_closure_repair()` function text (repair of a checkout torn by a killed `hermes update`; :375-467)
  5. `--print-runtime-command` branch (prints a JSON argv; :506-521)
  6. `sys._hermes_pin_default_home = True` (:522; `PIN_DEFAULT_HOME_FLAG` :28)
  7. `import hermes_bootstrap` (:524)
  8. `if not os.environ.get('HERMES_HOME'): os.environ['HERMES_HOME'] = str(get_default_hermes_root())` (:528-530)
  9. `--run-module <module>` branch (:531-537)
  10. `from hermes_cli.main import main` ... `sys.exit(main())` (:538-540; entry points :132-135)
- So: the launcher finds its Python by an absolute path baked in at write time, and its code by an absolute
  checkout path baked in at write time. It honours an existing `HERMES_HOME`; only when unset does it pin the
  default root. (_launchers.py:528-530; hermes_bootstrap.py:551-559 "_pin_launcher_home")
- `-I` (isolated mode) means the launcher's Python ignores `PYTHON*` variables and the user site.
- The dependencies are **not** baked in: "Bootstrap reads the selected dependency generation at each start."
  (_launchers.py:3-5). `mint_launcher(..., site_packages=None)` (:617).
- Who calls the writer (non-test):
  | Caller | When | Evidence |
  |---|---|---|
  | `hermes_cli.venv_sync.publish_launchers(root, create=...)` -> `ensure_install_launchers` + `expose_cli` | from `pm install` when the package `python` is installed (`create=False`); from `venv_sync.sync()`; from `prepare_launch` at start-up when the install is not current or the running interpreter is not the store Python (`create=True`) | venv_sync.py:69-100, 117, 128, 593; pm/cli.py:238-241 |
  | `python hermes_cli/_launchers.py <out_dir>` (module `__main__`) | manual / installers; exits 1 with "store interpreter is missing; finish pm install before publishing launchers" when no store Python | _launchers.py:1185-1202 |
  | `hermes_cli/gateway.py:3060-3072`, `hermes_cli/_install_repair.py`, `hermes_cli/doctor_platform.py:960`, `update_cmd_maint.py:804,1147` | service install, repair, doctor, update | grep `ensure_install_launchers|stage_launcher|expose_cli` |
- `ensure_install_launchers(repo_root, out_dir)` (:859-888): for each name, keeps an existing launcher only when it
  "execs a live interpreter outside *store*" (`_kept_shared_launcher`, :809-856), else re-stages it. The "outside
  the store" test resolves the store directory and each parent of the launcher's Python
  (:842-843 "store_dir = store.resolve(); foreign = not any(parent.resolve() == store_dir for parent in python.parents)").
  CONSEQUENCE (INFERENCE from :833-846 and :874-879): if a process whose `HERMES_HOME` reaches the same store
  through a symlink (`<run home>/tools -> <trial>/home/tools`) ever calls this function, the existing launcher is
  *not* "foreign" and its Python path spelling differs from `own`, so the launcher is rewritten with the
  symlinked spelling `<run home>/tools/...`. It is only reached from the callers in the table; at start-up that
  is `prepare_launch`, which returns early under `HERMES_DISABLE_LAZY_INSTALLS=1` (section 2.4).
- `expose_cli(root, create=True)` additionally writes forwarders `hermes`, `hermes-acp`, `hermes-agent` into
  `Path.home()/.local/bin` when they do not exist yet (and config `cli.expose_on_path` is not false), each
  `exec <code>/.hermes/bin/<name>`. With `create=False` only forwarders that already point at this checkout are
  rewritten. (_launchers.py:913-947, 590-607)

### 1.2 `<root>/tools` (the "store": Python, uv and other pinned tools)

- Path: `store_root(project_root)` (pm/environments.py:261-290), first match wins:
  1. `HERMES_RUNTIME_DIR` if set: `Path(override).resolve()` (:270-273);
  2. sealed payload manifest `store` (:275-278);
  3. nearest `install-stamp.json` in the checkout or any parent directory: its `runtimeDir`, else
     `_unstamped_store` = `(owning_home_root(project_root) or get_default_hermes_root()) / "tools"` (:281-289, 293-301);
  4. no stamp anywhere: `get_default_hermes_root() / "tools"` (:290).
- State file: `<store>/facts.json` (pm/paths.py:62-63 "return store_root() / "facts.json""), JSON
  `{"schema": ..., "packages": {<name>: {"entry", "version", "env", "target", "artifacts", "digest"}}}`
  (pm/lock.py:266-292).
- Entry directory name: `<name>-<version>-<target>` (pm/package.py:152-153), e.g. `python-3.14.9+20261021-linux-x64`,
  `uv-0.13.5-linux-x64` (versions from pm/lock.json, same in all three versions).
- Python binary inside its entry: `bin/python3`; uv: `uv`. (pm/packages.py:241 "binary_rel = {"win32": "python.exe",
  "posix": "bin/python3"}"; :207 "binary_rel = {"win32": "uv.exe", "posix": "uv"}")
- Where they come from: pinned URLs + sha256 in `pm/lock.json` (`packages.<name>.artifacts.<target>[] = {url, sha256}`,
  no size field). linux-x64: python = `https://github.com/astral-sh/python-build-standalone/releases/download/20261021/cpython-3.14.9+20261021-x86_64...`,
  uv = `https://github.com/astral-sh/uv/releases/download/0.13.5/uv-x86_64-unknown-linux-gnu.tar.gz`.
  Fallback mirror for every pinned artifact: `https://hermes-assets.nousresearch.com/upstream/sha256/<sha256>`
  (pm/artifact-mirror.json; pm/artifact_mirror.py:12-35).
- Code that fetches and publishes: `pm.install.ensure(name)` -> `_install` (pm/install.py:608-671, 471-566):
  `Store.fetch_many` downloads into `<store>/.staging-XXXX/fetch-<sha256>/<file>` and publishes the verified
  archive as `<store>/fetch-<sha256>/` (pm/store.py:442-485); `package.unpack` + `package.stage`; `package.verify`;
  atomic rename to `<store>/<entry>`; `facts.record(...)`; then `_remove_downloads` deletes the `fetch-<sha256>`
  archive entries (pm/install.py:311-314, 559). Download transport is stdlib `urllib` with
  `ssl.create_default_context()` (pm/downloader.py:107-118), resumable partials under
  `get_default_hermes_root()/cache/partials` (pm/paths.py:47-59).
- `uv` depends on `python` (pm/packages.py:204 "deps = ("python",)"), `venv` depends on `uv` (:908), so
  ensuring `uv` or `venv` installs `python` first. `uv` is `internal = True` (:205), `python` is `optional = True`
  (:239) but always part of a source install (pm/registry.py:60 "name == "python" or not ...is_optional").
- Other files directly in `<store>`: `.install.lock` (pm/store.py:529), `.staging-*` scratch dirs (:490),
  `.previous-<entry>` and `.reclaim-*` during replacement (pm/install.py:270, 514).

### 1.3 `<root>/installs/<key>/...`

- `<key>` = `hashlib.sha256(str(Path(project_root).resolve()).encode("utf-8")).hexdigest()[:16]`
  (pm/environments.py:20-22). It depends only on the resolved absolute checkout path: a different checkout at
  the same path has the same key; the same checkout moved has a new key.
- Folder: `install_state_dir(project_root)` = `named_install_state_dir() or installs_root() / install_key(project_root)`
  (pm/environments.py:54-55); `installs_root()` = `dependency_home_root() / "installs"` (:33-34);
  `dependency_home_root()` = `get_default_hermes_root()` (:25-30).
- Contents (v0.23.6):
  | Path under `installs/<key>/` | What | Written by (evidence) |
  |---|---|---|
  | `facts.json` | the selection: `packages.venv = {stamp, extras, environment, resolved_lock}`; `environment` and `resolved_lock` are absolute **resolved** paths | pm/lock.py:294-304 "fact["environment"] = str(environment.resolve())"; read by pm/environments.py:374-395 |
  | `environments/<uuid4 hex>/venv/` | one dependency generation (a relocatable uv venv) | pm/packages.py:961-962 "generation = install_state_dir(project) / "environments" / uuid.uuid4().hex; candidate = generation / "venv""; pm/environment.py:519 "venv --relocatable" |
  | `environments/<gen>/workspace/{pyproject.toml,uv.lock,...}` | generated workspace the generation was synced from | pm/packages.py:993-996; pm/workspace.py:1004-1041 |
  | `environments/<gen>/.lease-managed` | marker: generation takes part in lease-based collection | pm/packages.py:975, 1009 |
  | `pm-runtime/selected.json`, `pm-runtime/generations/<uuid4 hex>/` (+ `pm-runtime.json`, `.lease-managed` inside), `pm-runtime/.prepare.lock` | PM's own private venv (packaging, tomli-w, ruamel.yaml, truststore) | pm/runtime.py:151-194, 275; pm/pyproject.toml |
  | `locks/install.lock`, `.install.lock` | per-install dependency lock (new and old location; both are taken) | hermes_cli/runtime_state.py:57-59; pm/filesystem.py:187-212 |
  | `locks/prepare.lock` | PM runtime staging lock | pm/runtime.py:131 |
  | `leases/environments/<gen>/<uuid4 hex>`, `leases/pm-runtime/<gen>/<uuid4 hex>` | one lease file per running process, flock'ed | hermes_cli/runtime_state.py:149-197 |
  | `inputs/` (`.project-root`, mtime stamps of `uv.lock`, `pyproject.toml`, `setup.py`, `pm/lock.json`) | written after a full default `pm install` only | pm/environments.py:144-182; pm/cli.py:388, 423-427 |
  | `publication.json` | journal of a plugin/config publication in flight | hermes_cli/runtime_state.py:94-136 |
  | `.recovery.lock`, `.repair-incomplete` | repair lock and marker | hermes_cli/_early_recovery.py:1417, 1465-1480 |
  | `source-completion-pending`, `source-completion-attempts` | update-tail markers | hermes_cli/venv_sync.py:168-201 |
  | `declined-packages.json`, declined-extras file | `--without` opt-outs | pm/defaults.py:22, 36-40; pm/extras.py:323 |
  | `bootstrap/<name>.json` | boot records | hermes_cli/boot_bootstrap.py:122 |
- Builder of a generation: `pm.install.sync_venv` -> `_sync_locked` -> `_commit_selection` -> `Venv.apply`
  (pm/install.py:1041-1138, 1012-1038, 884-907; pm/packages.py:946-1010): `uv venv --relocatable --no-project
  --no-config --python <store python> <gen>/venv`, then `uv sync --frozen --all-packages --python <python>
  --compile-bytecode [--extra X ...]` in `<gen>/workspace` (pm/environment.py:515-528, 554-607), then
  `os.sync()` (pm/environments.py:304-323), then `facts.record_state("venv", stamp, enabled, environment=..., resolved_lock=...)`
  (pm/install.py:897-901). The record is written last and is "the generation's completion marker".
- The stamp that decides "current": sha256 over `uv.lock` digest, digest of `pyproject.toml`/`setup.py`/`setup.cfg`,
  the sorted extras, `(python version, target, python artifact sha256s)` from pm/lock.json, and the plugin
  member stamp (pm/packages.py:923-944, 356-366). The checkout path is not part of the stamp.
- How a start uses it: `hermes_bootstrap` calls `activate_dependencies(_root)` (hermes_bootstrap.py:618), which
  reads `installs/<key>/facts.json`, requires `packages.venv.environment` to be inside
  `installs/<key>/environments` and to hold `pyvenv.cfg`, and puts `<venv>/lib/pythonX.Y/site-packages` on
  `sys.path` of the store Python (pm/environments.py:599-670, 374-395). It sets
  `PYTHONPATH=<code>:<site-packages>`, removes `VIRTUAL_ENV`, and prepends `<code>/.hermes/bin` and `<venv>/bin`
  to `PATH` (:655-670).

## 2. The package manager (`hermes pm ...` = `pm/cli.py`)

- Dispatch: `hermes pm X` -> `hermes_cli/main.py:520-523` ("if sys.argv[1:2] == ["pm"]: from pm.cli import main as _pm_main").
  Also runnable without Hermes' dependencies as `python -m pm.cli X` from the checkout (setup-hermes.sh:181
  ""$boot_py" -m pm.cli install "${pm_args[@]}"").
- Two-stage execution: `pm.cli.main` parses args; if the process is not PM's own runtime it re-runs itself:
  `run_cli` -> `[<pm-runtime python>, "-I", "-B", "<code>/pm/launch.py", *argv]` with environment
  `runtime_environment()` = ambient minus `PYTHON*`, `VIRTUAL_ENV` and non-forwarded `UV_*`, plus
  `HERMES_HOME=<get_hermes_home()>` and `HERMES_RUNTIME_DIR=<store_root()>` (pm/cli.py:1113-1118; pm/runtime.py:23-33,
  279-297; pm/environment.py:291-304). `is_runtime()` = `<sys.prefix>/pm-runtime.json` exists (pm/runtime.py:57-61).

### 2.1 Sub-commands (pm/cli.py:1025-1108)

| Command | What it does | Evidence |
|---|---|---|
| `lock` | no args: re-resolve `uv.lock` from `pyproject.toml`; `--bump NAME VERSION`: pin a tool in `pm/lock.json` | :1028-1036 |
| `install [names...] [--extra NAME] [--without NAME] [--tools-only] [--trust-recorded] [--test-environment [EXTRAS]] [--target T]` | "install packages (default: all required + optional defaults)". No names: every required tool, then the venv with extras `["all"]`, then the optional defaults (chromium, cua-driver). With names: exactly those packages (`venv` is a package name); the venv is synced only if `--extra` is given or no names are given | :1038-1059, 348-428, 327 |
| `env [names...]` | print the composed env of installed packages as JSON | :1061-1063, 431-438 |
| `doctor [--repair]` | "check installed state against the lockfile"; `--repair` removes corrupt entries from PM's uv cache | :1065-1068 |
| `repair` | "rebuild the recorded dependency environment without changing its graph" (2.2) | :1070-1071, 928-940 |
| `environment NAME [--extra E] [--requirement R]` | build/reuse the side venv `HERMES_HOME/environments/NAME`, print its python | :1073-1082 |
| `gc` | "remove store entries nothing references"; also removes unselected dependency generations, PM runtime generations, and install-state dirs of deleted checkouts under `installs_root()` | :1084-1085, 620-639 |
| `bundle --out DIR [--ref R] [--cache C]` | stage a sealed payload | :1087-1091 |
| `status` | print the latest pm sync receipt (JSON) from `<HERMES_HOME>/logs/update_receipts/` | :1093-1094, 912-925; pm/receipt.py:129 |
| `update [names] [--check] [--target] [--skip-target] [--uv] [--pnpm] [--termux]` | "resolve latest versions and re-pin the lockfile" (developer command; network) | :1095-1108 |

- What a bare `pm install` selects on linux-x64 (v0.23.6; INFERENCE from the class flags, pm/registry.py:53-66 and
  pm/defaults.py:79-99): required tools `python`, `node`, `npm`, `pnpm`, `ffmpeg`, `ripgrep` (+ internal `uv`
  through dependencies); then venv `[all]`; then optional defaults `chromium`, `cua-driver`. Not selected
  (`optional = True`, not default): `bws`, `iron-proxy`, `gh`, `git`, `just`, `llamacpp-*`, `whispercpp-cpu`,
  `termux-docker`. (pm/packages.py class attributes at :205, 239, 1079, 1282, 1363, 1400, 1519, 1544-1546,
  1616-1620, 1730, 1947; pm/security_packages.py:24, 67)
- `pm install python` also publishes the launchers: "if name == "python": ... publish_launchers(repo_root(), create=False)"
  (pm/cli.py:237-241).
- `pm install venv` = `ensure("venv", explicit=True)` -> `sync_venv(explicit=True)` with no extras
  (pm/install.py:632-638): on a fresh state the selection is the base dependencies only
  (pm/install.py:880 "enabled = sorted(set(_carried(package, fact.get("extras", shipped or []))) | set(extras or []))").
  `mcp` is an extra, not a base dependency (pyproject.toml `[project.optional-dependencies]`, `all` =
  cron, pty, mcp, uvloop, sms, acp, google, web, youtube).

### 2.2 `pm repair`, step by step (v0.23.6)

1. `cmd_repair` refuses on a Nix package, else `recover_if_needed(repo_root(), explicit=True)`; on success prints
   "Restart Hermes to use the repaired dependency environment." (pm/cli.py:928-940)
2. `recover_if_needed` (hermes_cli/_early_recovery.py:1397-1458): refuses when `HERMES_INSTALL_STATE_DIR` is set
   (:1411-1416); needs `<code>/pyproject.toml` (:1421); takes `installs/<key>/.recovery.lock` (creating
   `installs/<key>/`; :1465-1480); if no marker exists writes `installs/<key>/.repair-incomplete` =
   `{"attempts": 0}` (:1432); prints "hermes: repairing the recorded dependency environment..." (:1441).
3. `pm.recovery.repair_dependencies(root)` (pm/recovery.py:61-71): `sync_venv(repair=True)` then
   `collect_superseded_generations(root)`.
4. `sync_venv(repair=True)` (pm/install.py:1041-1138 via pm/client.py:325-356): takes the install lock without a
   timeout (`patient=explicit or repair`), then `_target_selection(repair=True)` (:862-877): extras = the
   recorded `facts.venv.extras`; **when nothing is recorded**: `frozen` feature list, else the extras of a
   pre-PM in-tree venv, else `["all"]` (:875 "enabled = frozen if frozen is not None else pre_pm_baseline(package.project_root()) or ["all"]").
   `current` is forced False (:1033 "current = not repair and ..."), so a new generation is always built.
5. `Venv.apply(repair=True)` (pm/packages.py:946-1010): new `environments/<uuid>/venv`; ensures the toolchain
   with `explicit=True` (`managed_environment(..., explicit=explicit or repair)` :963-964 -> `_toolchain` ->
   `ensure("uv", explicit=True)`, pm/_uv.py:24-25), i.e. missing python/uv are downloaded; if a previous
   generation is recorded its `workspace/` is copied and re-synced (`replay`, :978-988; pm/workspace.py:1029-1039),
   otherwise the workspace is generated from the checkout's `uv.lock`; `uv sync --frozen`; `environment.check`;
   `validate_environment` imports ruamel.yaml, dotenv, click, certifi, rich, cryptography, jwt, pydantic_core,
   pydantic in the candidate (pm/recovery.py:13-58).
6. `facts.record_state` selects the new generation; markers are removed; prints "hermes: dependency environment repaired".
7. `collect_superseded_generations`: removes unselected generations older than a day with no live lease, and
   unused PM-runtime generations (hermes_cli/venv_sync.py:134-155; hermes_cli/runtime_state.py:200-225).
- `hermes_bootstrap` special-cases the command: "Repair needs only stdlib. Do not activate the damaged tree to
  reach it." (`_pm_repair = command_argv(sys.argv[1:])[:2] == ["pm", "repair"]`, hermes_bootstrap.py:586-588): no
  `prepare_launch`, no `activate_dependencies`.
- Plugin members are dropped on repair: "members = [] if repair else ..." (pm/packages.py:971).

### 2.3 What is downloaded, from where, and the caches

| What | Host(s) | Cache / destination | Evidence |
|---|---|---|---|
| Tool archives (python, uv, node, ffmpeg, ripgrep, pnpm, chromium, cua-driver, ...) | `github.com` (python-build-standalone, uv, ffmpeg builds, ripgrep, cua, gh, bws, iron-proxy, llama.cpp), `nodejs.org`, `registry.npmjs.org` (pnpm), `cdn.playwright.dev` (chromium), `archive.ubuntu.com`, `raw.githubusercontent.com`; fallback `hermes-assets.nousresearch.com/upstream/sha256/<sha>` | published to `<store>/<name>-<version>-<target>/`; archive kept as `<store>/fetch-<sha256>/` only until publication; partial downloads in `<default root>/cache/partials` | pm/lock.json (parsed); pm/store.py:442-485; pm/install.py:311-314; pm/paths.py:47-59; pm/artifact_mirror.py |
| PM runtime wheels (4 packages + deps; `packaging==26.3`, `tomli-w==1.2.0`, `ruamel.yaml==0.18.16`, `truststore==0.10.5`) | `files.pythonhosted.org` (pm/uv.lock: 8 URLs, registry `https://pypi.org/simple`) | uv cache | pm/pyproject.toml; pm/uv.lock; pm/runtime_stage.py:13-52 |
| Application wheels (uv.lock: 338 packages in v0.23.6, 355 in v0.23.4/5) | `files.pythonhosted.org`; `github.com` for git sources: `psutil` (a **base** dependency pinned to a git commit) and `NousResearch/misaki` | uv cache | uv.lock (parsed); pyproject.toml base dependency "psutil @ git+https://github.com/giampaolo/psutil.git@380bd2b5..." |

- The uv cache is **not** uv's default one: `UV_CACHE_DIR` is forced to `get_default_hermes_root() / "cache" / "uv"`
  (pm/packages.py:445-449 "return get_default_hermes_root() / "cache" / "uv""; pm/environment.py:466-467
  "env.update(UV_PYTHON=..., UV_PROJECT_ENVIRONMENT=..., UV_CACHE_DIR=native(self.cache), UV_PYTHON_DOWNLOADS="never")").
  An ambient `UV_CACHE_DIR` is dropped: only index/transport `UV_*` names are forwarded (pm/environment.py:299-301;
  pm/index_config.py:26-31, 46-47). "anchored to the DEFAULT hermes root" (pm/packages.py:861-863).
  CONSEQUENCE: with `HERMES_HOME=<trial>/home` the cache is `<trial>/home/cache/uv`, empty for a new trial copy;
  the user's `~/.hermes/cache/uv` is not consulted. (INFERENCE: pre-seeding or linking `<trial>/home/cache/uv`
  would be the only way to reuse an existing cache; the source has no setting for another location, other than
  the `cache=` argument of build operations that `pm install`/`repair` do not expose.)
- Sizes: `pm/lock.json` and the code carry no artifact sizes ("size" is absent from every artifact row). The only
  size hints in source: "~200 MB each" per install state (pm/install_states.py:5-6) and "first run on a fresh
  checkout can take 1-5 minutes" (setup-hermes.sh:166). Not found: per-artifact download sizes.
- Offline with a warm cache? What the source shows: PM never adds `--offline` on the `pm install`/`pm repair`
  path (`offline` defaults False in `managed_environment`, pm/environment.py:369-372; the flag is only set by
  build operations and the bundled-seed retry, :598-602); `uv sync` runs `--frozen` (no resolution) with
  `UV_PYTHON_DOWNLOADS=never`; tools already recorded in `<store>/facts.json` with matching pins are not
  downloaded again (pm/install.py:517-525). INFERENCE: whether uv then completes without any network request
  depends on uv itself and on the cache holding every wheel and the `psutil` git checkout; the Hermes source
  does not guarantee it. Not found: an offline switch for `pm repair`.

### 2.4 "Lazy install", `HERMES_DISABLE_LAZY_INSTALLS`, `security.allow_lazy_installs`

- A lazy install = PM installing something on demand, without an explicit install command: a missing tool on
  first use, an extra at first use, an out-of-sync venv. "Policy: may pm install things on demand right now?"
  (pm/install.py:185-186). Explicit commands (`hermes pm install`, `hermes update`, repair) are exempt:
  "those ARE the remedy the lazy-install policy names, so the policy does not apply to them" (:619-621).
- `lazy_installs_allowed()` (pm/install.py:185-214): returns False when `HERMES_DISABLE_LAZY_INSTALLS` (stripped,
  lower-cased) is `1`, `true` or `yes`; else reads config: `cfg_get(load_config_readonly(), "security",
  "allow_lazy_installs", default=True) is True`; an unreadable config returns False ("config errors fail
  closed"); True when `hermes_cli.config` is genuinely absent. Default of the setting: **True**.
- Where the policy bites (v0.23.6):
  | Place | Effect when not allowed | Evidence |
  |---|---|---|
  | `pm.install.ensure(name)` non-explicit, package missing | `InstallError("<name>", "not installed and lazy installs are disabled: ...", "enable security.allow_lazy_installs or run `hermes pm install`")`, and a refusal receipt | pm/install.py:660-661, 234-243 |
  | `pm.client.ensure` (app side) | same refusal before any worker starts | pm/client.py:21-40 |
  | `_sync_locked` non-explicit, venv not current | `_refuse_lazy("venv", ...)` | pm/install.py:1034-1035 |
  | `_worker_command` | PM runtime is not bootstrapped (`bootstrap=False`) and the worker gets `HERMES_DISABLE_LAZY_INSTALLS=1` | pm/client.py:73-84 |
  | `runtime_python(bootstrap=False)` / `prepare_runtime(bootstrap=False)` | "not installed and lazy installs are disabled" | pm/runtime.py:179-181, 253-255 |
  | frozen feature set of a sealed bundle | extras outside it refused | pm/install.py:802-811 |
- **The environment variable alone** also switches off the whole start-up update/sync step:
  `prepare_launch` returns `None` at once when `os.environ.get("HERMES_DISABLE_LAZY_INSTALLS", "").lower() in
  ("1", "true", "yes")` (hermes_cli/venv_sync.py:509-518). That skips: adoption stamping of the checkout
  (`step_adopt_blessed_checkout`), the currency check, any launch-time `sync_venv`, `publish_launchers`
  (launcher rewrite + `~/.local/bin` forwarders) and the relaunch. The config key does **not** do this: it is
  not read in `prepare_launch`.
- The variable does not switch off `activate_dependencies` (lock + lease, section 6) nor `recover_if_needed`
  (automatic repair when the selected environment is missing; hermes_bootstrap.py:616-618).
