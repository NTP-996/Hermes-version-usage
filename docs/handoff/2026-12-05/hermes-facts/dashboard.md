# Hermes dashboard plugin SDK and API mounting: fact sheet

> **Hand-off record: partial and unverified.** The extraction was cut off by a usage limit on 2026-12-05 before
> this sheet was finished, and no checker read it. The Hermes clones it cites were not carried into the
> repository. Check a fact against Hermes' source before relying on it (EPIC-03, feature 03.2).

Source: `<hermes v0.23.6 source>` (tag v0.23.6, commit a6d60eda), checked against the
v0.23.4 and v0.23.5 clones. Paths are relative to the clone. Line numbers are v0.23.6 unless a version is named.
"(same in .4/.5)" means the file or the quoted lines are byte-identical in the two older clones (checked with `diff`).
"INFERENCE" marks a conclusion that the source does not state in words.

## 1. Dashboard plugin manifest (`<plugin dir>/dashboard/manifest.json`)

### Where it is parsed

- Server: `hermes_cli/web_server_dashboard.py`, `_discover_dashboard_plugins()` (751-799) reads the file,
  `_dashboard_plugin_entry()` (597-635) turns it into the entry the server keeps.
  (web_server_dashboard.py:781, "data = json.loads(manifest_file.read_text(encoding=\"utf-8-sig\"))")
  Same code in .4/.5 (the only diffs in that file are a font string at 363, an import at 641 and the hosted-plugin
  lookup at 1214-1232).
- Server → browser: `GET /api/dashboard/plugins` returns the entries minus every key that starts with `_`.
  (hermes_cli/web_routers/dashboard_ui.py:121, "return [{k: v for k, v in p.items() if not k.startswith(\"_\")}")
- Web: type `PluginManifest` in `web/src/plugins/types.ts:5-32`; loaded by `usePlugins()` in
  `web/src/plugins/usePlugins.ts`; navigation and routes built in `web/src/App.tsx` (`buildNavItems` 256-289,
  `partitionSidebarNav` 292-305, `buildRoutes` 307-368). `web/src/plugins/*` is identical in all three versions.

### Fields the server reads (everything else in the JSON is ignored)

| JSON key | Default | What the server does | Evidence (web_server_dashboard.py) |
|---|---|---|---|
| `name` | the plugin directory name | plugin identity: URL prefix `/api/plugins/<name>/`, asset URL `/dashboard-plugins/<name>/`, registry key in the browser | 782, "name = data.get(\"name\", child.name)" |
| `label` | `name` | sent as `label` | 623, "\"label\": data.get(\"label\", name)" |
| `description` | `""` | sent as `description` | 624 |
| `icon` | `"Puzzle"` | sent as `icon` | 625, "\"icon\": data.get(\"icon\", \"Puzzle\")" |
| `version` | `"0.0.0"` | sent as `version` | 626 |
| `tab` (object; a non-object counts as `{}`) | `{}` | see next rows | 600 |
| `tab.path` | `"/<name>"` | sent as `tab.path` | 601, "\"path\": raw_tab.get(\"path\", f\"/{name}\")" |
| `tab.position` | `"end"` | sent as `tab.position`, not validated on the server | 601 |
| `tab.override` | absent | kept only if it is a string starting with `/` | 602-604, "if isinstance(override_path, str) and override_path.startswith(\"/\")" |
| `tab.hidden` | absent | `tab.hidden = True` is sent only when truthy | 605-606, "if bool(raw_tab.get(\"hidden\")): tab_info[\"hidden\"] = True" |
| `slots` | `[]` | list of non-empty strings, others dropped; sent as `slots` | 608-609 |
| `entry` | `"dist/index.js"` | sent as `entry` (path relative to `dashboard/`) | 629 |
| `css` | `None` | sent as `css` | 630 |
| `api` | none | must be a non-empty **relative** path that resolves inside `dashboard/`; else refused with a warning and the plugin keeps its UI only. Sent to the browser only as `has_api: bool`; kept server-side as `_api_file` | 529-551, 611-620, 631-634 |

- Extra keys the server adds to each entry: `source` (`"user"`, `"bundled"` or `"project"`), and internal
  `_dir` (absolute path of `dashboard/`), `_api_file`, `_spellings`, `_owned`, `_stamp`.
  (web_server_dashboard.py:632-634 and 792)
- `integrity` (an SRI hash) is declared in the web type and honoured by the loader, but the server never copies it
  from the manifest, so it never reaches the browser: `grep integrity hermes_cli/web_server*.py` finds nothing.
  (web/src/plugins/types.ts:30, "integrity?: string;"; web/src/plugins/usePlugins.ts:209-212,
  "if (manifest.integrity && typeof manifest.integrity === \"string\") { script.integrity = manifest.integrity;").
  INFERENCE: SRI is dead code in these versions.
- No other manifest key is read: no `sdk_version`, no `permissions`, no `requires`. (sdk.d.ts:30-31 lists a
  `manifest.sdk_version` check as an open question only: "Should the host assert at runtime that a plugin's declared
  ``manifest.sdk_version`` is compatible before executing it?")
- A manifest that is not valid JSON, or whose top level is not an object, skips the plugin with a log warning.
  (web_server_dashboard.py:796-798, "Bad dashboard plugin manifest %s: %s")
- The file is read as `utf-8-sig` (a BOM is tolerated). (781)

### Name rules

- First plugin with a given `name` wins, in scan order (user roots, then bundled, then project).
  (web_server_dashboard.py:783-784, "if name in seen_names: continue")
- A dashboard `name` that is the name of *another* installed plugin (its directory, its `plugin.yaml` name) is
  not registered at all: no tab, no files, no backend. (720-740, "Dashboard plugin at %s is not registered: its
  dashboard name '%s' is the name of the plugin installed at %s")
- For a **user** plugin the names that turn it on (`_owned`) are: its directory name, each other spelling
  (its `plugin.yaml` name) no other installed plugin answers to, and its dashboard `name` unless that name is one of
  its `plugin.yaml` spellings that it shares. (743-748, 791, "enabled_by = owned if name in spellings else owned | {name}")
- Hot-mount refuses names containing `/`, `\`, `{`, `}` or equal to `..`.
  (1278, "if not name or any(c in name for c in \"/\\\\{}\") or name == \"..\"")

### When a plugin is listed at all

- `GET /api/dashboard/plugins` drops (a) names in `dashboard.hidden_plugins` of config.yaml and (b) every plugin
  whose "consent is withheld". (dashboard_ui.py:115-118, "if p.get(\"name\", \"\") not in hidden and not
  _plugin_consent_withheld(p)")
- Consent rule (`_plugin_api_mount_skip_reason`, web_server_dashboard.py:1001-1021):
  - any source: a name in `plugins.disabled` → off ("explicitly disabled");
  - `user` source: must have one of its `_owned` names in `plugins.enabled`, else off ("not in plugins.enabled");
  - `bundled`: on unless disabled; `project`: UI on unless disabled, backend never imported (1377-1384).
- So a user plugin that is not in `plugins.enabled` has **no tab, no assets (404) and no API** in all three versions.
  (dashboard_ui.py:427-436 for assets, "return None if not plugin or _plugin_consent_withheld(plugin) else plugin")
- `GET /api/dashboard/plugins` is a public path (no session token needed).
  (hermes_cli/dashboard_auth/public_paths.py:23, "\"/api/dashboard/plugins\",")

### `tab.hidden`

- Hidden plugins get no navigation entry. (web/src/App.tsx:264, "if (manifest.tab.hidden) continue;")
- Their bundle is still loaded (the loader loops over all manifests: usePlugins.ts:171-230) and their component
  is still mounted as a route at `tab.path`, unless that path is `/plugins`, a built-in route, or the plugin has
  `tab.override`. (App.tsx:356-365, "key: `plugin:hidden:${m.name}`, path: m.tab.path, element: <PluginPage name={m.name} />")
- Hidden plugins are left out of `pluginTabMeta` (the list used for page titles). (App.tsx:477-485)
- Doc wording: "When `tab.hidden: true`, the plugin registers its component (for direct URL visits) and any slots,
  but never adds a tab to the navigation." (website/docs/user-guide/features/extending-the-dashboard.md:708)

### `tab.position`

- Allowed values: `"end"` (default), `"after:<segment>"`, `"before:<segment>"`, where `<segment>` is a tab path
  without the leading slash. Anything else behaves as `"end"`; an unknown target also appends at the end.
  (App.tsx:272-285, "const target = \"/\" + pos.slice(6); const idx = items.findIndex((i) => i.path === target);")
- The merged list is then split: items whose path is a built-in path go to the core list, all others to a
  separate "plugins" group below it. (App.tsx:292-305; group rendered at 917-935 under
  `t.app.pluginNavSection`). INFERENCE: `position` cannot place a plugin tab between built-in tabs any more; it only
  orders plugin tabs relative to each other (a plugin inserted "after:skills" comes before one appended at "end").
  The doc still says "your tab appears in the nav bar, after **Skills**" (extending-the-dashboard.md:421).
- Built-in tab paths that can be targets (App.tsx:140-222): `/chat`, `/sessions`, `/files`, `/analytics`, `/models`,
  `/logs`, `/cron`, `/skills`, `/plugins`, `/mcp`, `/channels`, `/webhooks`, `/pairing`, `/profiles`, `/config`,
  `/env`, `/system`, `/docs`. `/analytics` is filtered out of the nav when token analytics are off (App.tsx:466).

### `tab.override`

- A string starting with `/`. The plugin component replaces the built-in page at that path, and the plugin gets no
  tab of its own. (App.tsx:263 "if (manifest.tab.override) continue;", 332-339)
- `/chat` override delays the first render until plugins are loaded. (usePlugins.ts:55-71)

### Navigation label and icon

- Label: `manifest.label` verbatim (not translated; built-in items use `labelKey`, plugin items have none).
  (App.tsx:266-270, "label: manifest.label, icon: resolveIcon(manifest.icon)"; 836-838)
- Icon: `manifest.icon` looked up in a fixed map of lucide-react icons; an unknown name gives `Puzzle`.
  (App.tsx:252-254, "return ICON_MAP[name] ?? Puzzle;")
- `ICON_MAP` (App.tsx:226-250), 23 names: `Activity`, `BarChart3`, `Clock`, `Cpu`, `FileText`, `FolderOpen`,
  `KeyRound`, `MessageSquare`, `Package`, `Settings`, `Puzzle`, `Sparkles`, `Terminal`, `Globe`, `Database`,
  `Shield`, `Users`, `Wrench`, `Zap`, `Heart`, `Star`, `Code`, `Eye`. (The doc at
  extending-the-dashboard.md:491 lists 20 and omits `Cpu`, `FolderOpen`, `Users`.) Same in .4/.5 (the App.tsx diff
  between .4 and .6 is only the banner components at 74-77 and 576-582).
- A plugin route that would collide is dropped silently: `tab.path === "/plugins"` or any built-in route path.
  (App.tsx:347-348)

### Slots

- `slots` in the manifest is documentation only; binding happens when the bundle calls
  `window.__HERMES_PLUGINS__.registerSlot(pluginName, slotName, Component)`.
  (extending-the-dashboard.md:482, "**Documentation aid only**"; web/src/plugins/slots.ts:119-135)
- The registry accepts any slot string; the shell renders only the known ones. (slots.ts:9-13)
- `KNOWN_SLOT_NAMES` (web/src/plugins/slots.ts:61-94), 30 names:

| Kind | Names |
|---|---|
| Shell-wide (10) | `backdrop`, `header-left`, `header-right`, `header-banner`, `sidebar`, `pre-main`, `post-main`, `footer-left`, `footer-right`, `overlay` |
| Page-scoped (20) | `sessions:top`, `sessions:bottom`, `analytics:top`, `analytics:bottom`, `logs:top`, `logs:bottom`, `cron:top`, `cron:bottom`, `skills:top`, `skills:bottom`, `plugins:top`, `plugins:bottom`, `config:top`, `config:bottom`, `env:top`, `env:bottom`, `docs:top`, `docs:bottom`, `chat:top`, `chat:bottom` |

- `sidebar` renders only when the theme's `layoutVariant === "cockpit"`. (slots.ts:27-28)
- Several plugins may fill one slot (stacked in registration order); the same (plugin, slot) pair registered again
  replaces the earlier component. (slots.ts:125-135)

### How the browser loads a plugin

- Asset URL: `${HERMES_BASE_PATH}/dashboard-plugins/@<profile>/<name>/<file>` (the `@<profile>/` segment only when
  a profile is known). (usePlugins.ts:80-87)
- CSS: one `<link rel="stylesheet">` in `<head>` if `css` is set. JS: one `<script async src=...>` appended to
  `<body>`, classic script (not `type="module"`). (usePlugins.ts:173-229)
- The bundle must call `window.__HERMES_PLUGINS__.register(<manifest name>, Component)`; if it has not by the
  microtask after `onload`, the tab shows the error `NO_REGISTER`; a script load error shows `LOAD_FAILED`.
  (usePlugins.ts:213-227; PluginPage.tsx:60-63)
- The component is rendered with no props: `<Component />`. (web/src/plugins/PluginPage.tsx:28-30)
- Manifests are cached in `sessionStorage` under `hermes:plugin-manifests:<profile>`. (usePlugins.ts:28-33)
- Asset serving: suffix allow-list only (`.js .mjs .css .json .html .svg .png .jpg .jpeg .gif .webp .ico .woff2
  .woff .ttf .otf .map`); anything else, `.py` included, is 404; no authentication; `Cache-Control: no-store,
  no-cache, must-revalidate`. (dashboard_ui.py:396-402, 416-420, 449)

## 2. The SDK the web app gives plugin bundles

Built in `web/src/plugins/registry.ts`, function `exposePluginSDK()` (141-223), called once before the first render
from `web/src/main.tsx:19` ("exposePluginSDK();"). Typed contract: `web/src/plugins/sdk.d.ts` (hand-written, marked
"STATUS: spike", sdk.d.ts:9). All of `web/src/plugins/` is byte-identical in v0.23.4, v0.23.5 and v0.23.6.
`@nous-research/ui` (version 0.19.1, web/package.json:22) is not in the clone (no `node_modules`), so the props of
the UI components below are taken from how the host's own pages use them, not from the package's types.

### `window.__HERMES_PLUGINS__` (registry.ts:142-147)

| Member | Runtime signature | Notes |
|---|---|---|
| `register` | `(name: string, component: React.ComponentType) => void` | `name` must equal the manifest `name`; component is rendered with no props. Ignored when the `<script>` belongs to a profile no longer selected (registry.ts:92-97) |
| `registerSlot` | `(plugin: string, slot: string, component: React.ComponentType) => void` | registry.ts:144-146, "registerSlot: (plugin, slot, component) => {" |

- The typed contract has the first two `registerSlot` parameters the other way round:
  sdk.d.ts:89 "registerSlot(slot: string, name: string, component: ComponentType): void;". Runtime
  (slots.ts:125-129 "export function registerSlot(plugin: string, slot: string, component") and the docs
  (extending-the-dashboard.md:571 "registerSlot(\"my-plugin\", \"sidebar\", MySidebar)") agree on plugin first.
- Nothing else is on this object: no unregister, no navigation, no events.

### `window.__HERMES_PLUGIN_SDK__` (registry.ts:149-222): complete list

| Key | What it is | Evidence |
|---|---|---|
| `sdkVersion` | string `"1.1.0"` (`SDK_CONTRACT_VERSION`) | registry.ts:135, "export const SDK_CONTRACT_VERSION = \"1.1.0\";" |
| `React` | the host's React default export (React 19.3.0, web/package.json:38) | registry.ts:154 |
| `hooks.useState`, `useEffect`, `useCallback`, `useMemo`, `useRef`, `useContext`, `createContext` | React's own | registry.ts:155-162 |
| `hooks.useToast` | `() => { showToast(message: string, type: "success" \| "error"): void; toast: { message, type } \| null }` | registry.ts:168; sdk.d.ts:116-119 |
| `hooks.useConfirmDelete` | `<TId>(opts: { onDelete(id: TId): Promise<void> }) => { requestDelete(id), confirm(): Promise<void>, cancel(), isOpen, isDeleting, pendingId }` | registry.ts:169; sdk.d.ts:126-133 |
| `api` | the host's whole REST client object (`export const api = {` at web/src/lib/api.ts:419; several hundred methods such as `getStatus`, `getSessions`, `getConfig`, `getPlugins`, `rescanPlugins`) | registry.ts:173 |
| `fetchJSON` | see below | registry.ts:175 |
| `authedFetch` | `(url, init?) => Promise<Response>`; same URL and auth handling as `fetchJSON`, returns the raw `Response`, does not throw on non-2xx, no 401 handling | registry.ts:179; web/src/lib/api.ts:322-343 |
| `buildWsUrl` | `(path, params?) => Promise<string>`; absolute `ws(s)://` URL with `token=` (loopback) or a fresh single-use `ticket=` (gated); adds `profile=` for `/api/plugins/` paths | registry.ts:183; api.ts:358-365 |
| `buildWsAuthParam` | `() => Promise<[name, value]>`: `["token", <session token>]` or `["ticket", <ticket>]` | registry.ts:186; api.ts:296-303 |
| `components` | 25 entries, table below | registry.ts:189-215 |
| `utils.cn` | `twMerge(clsx(inputs))` | web/src/lib/utils.ts:4-6 |
| `utils.timeAgo` | `(ts: number) => string`; `ts` is Unix **seconds** ("just now", "5m ago", "3h ago", "yesterday", "4d ago") | utils.ts:17-25, "Relative time from a Unix epoch timestamp (seconds)." |
| `utils.isoTimeAgo` | `(iso: string) => string`; "unknown" for a future or unparsable date | utils.ts:27-35 |
| `useI18n` | `() => { locale, setLocale(l), t }` where `t` is the translations **object** (e.g. `t.common.loading`), not a function | web/src/i18n/context.tsx:66-70, 107-109 |

- sdk.d.ts contradicts the code in two more places: `timeAgo` "Accepts an epoch-ms number" (sdk.d.ts:165; the code
  divides `Date.now()` by 1000, utils.ts:19) and "Plugins typically call ``useI18n().t(...)``" (sdk.d.ts:174).
- **Not exposed** (checked against the full object above): any router helper (`useNavigate`, `Link`, `NavLink`,
  `useLocation`), the host's `Markdown` component (it exists at web/src/components/Markdown.tsx:12 with props
  `{ content, highlightTerms?, streaming? }` but is not in the SDK), `Spinner`, `Typography`, `Textarea`, `Switch`,
  `Tooltip`, table components, icons (lucide-react is not exposed), the theme context, the profile context,
  `HERMES_BASE_PATH`, `ApiError`.

### `components` (registry.ts:189-215)

Props are those the host's own pages pass (a count of JSX usages under `web/src`); the package's full prop types are
not in the clone. Rows marked "no host usage found" are in the SDK but the props could not be read from the clone.

| Name | Props seen in host code |
|---|---|
| `Card`, `CardHeader`, `CardTitle`, `CardContent` | `className`, children |
| `Badge` | `tone`: `"outline"`, `"success"`, `"secondary"`, `"warning"`, `"destructive"`; `className` |
| `Button` | boolean style flags `ghost`, `outlined`, `destructive`; `size`: `"sm"`, `"icon"`, `"xs"`; `prefix` (a node, usually an icon); `onClick`, `disabled`, `type` |
| `Checkbox` | `checked`, `onCheckedChange`, `disabled` |
| `ConfirmDialog` | `open`, `onConfirm`, `onCancel`, `description`, `confirmLabel`, `cancelLabel`, `destructive`, `loading` (plus a title prop; not counted) |
| `Dialog` | `open`, `onOpenChange` |
| `DialogContent`, `DialogHeader`, `DialogTitle`, `DialogDescription`, `DialogFooter`, `DialogClose` | `className`, children |
| `Input` | native input props (`value`, `onChange`, `placeholder`, `type`, `disabled`, `onKeyDown`, `min`, `max`, ...) |
| `Label` | `htmlFor`, `className` |
| `Select` | `value`, `onValueChange`, `disabled`, `placeholder` |
| `SelectOption` | `value`, children |
| `Separator` | no host usage found |
| `Tabs`, `TabsList`, `TabsTrigger` | no host usage found. sdk.d.ts:155-156 only says some components "require props like ``active``/``value``/``name``" |
| `Toast` | `toast` (the value from `useToast()`): `<Toast toast={toast} />` (web/src/pages/CronPage.tsx:895). The plugin must mount it itself (sdk.d.ts:113-114) |
| `PluginSlot` | `name: string`, `fallback?: ReactNode` (slots.ts:174-180) |

### `fetchJSON` exactly (web/src/lib/api.ts:164-261)

Signature: `fetchJSON<T>(url: string, init?: RequestInit, options?: { allowUnauthorized?: boolean }): Promise<T>`.

1. **Profile parameter.** If a management profile is known and the path starts with one of
   `PROFILE_SCOPED_PREFIXES`, `?profile=<name>` is appended unless the URL already contains `profile=`.
   `"/api/plugins/"` is on that list. (api.ts:154-162; web/src/lib/api-request-scope.ts:57, "\"/api/plugins/\", // a
   plugin's backend: the selected profile's copy, as its bundle is (PLG-3)"). So a plugin route can receive an extra
   `profile` query parameter it did not ask for. Same list entry in v0.23.4 and v0.23.5.
2. **Base URL.** `target = HERMES_BASE_PATH + url`, where `HERMES_BASE_PATH` is `window.__HERMES_BASE_PATH__`
   normalised (leading slash, no trailing slash; empty when served at the root). Pass a path such as
   `/api/plugins/<name>/x`. (api.ts:81-91, 170)
3. **Same origin only.** A URL that resolves to another origin throws `Error("Refusing to send the Hermes session
   to <url>: ...")` before any request; `mode: "same-origin"` is forced after `...init`.
   (api-request-scope.ts:72-92; api.ts:190)
4. **Auth.** Header `X-Hermes-Session-Token: <window.__HERMES_SESSION_TOKEN__>` when the token exists and the
   caller did not set that header; `credentials: init?.credentials ?? "include"` (cookie auth in gated mode).
   (api.ts:114-120, 172-186)
5. **Body.** Nothing is done for the caller: no `Content-Type`, no `JSON.stringify`. The host's own calls pass
   `{ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(x) }` (api.ts:983-987).
6. **Network failure.** Throws `ApiError` with `status: 0` and message "Hermes dashboard cannot reach the Hermes
   service. Is `hermes dashboard` still running?". (api.ts:192-199; web/src/lib/api-error.ts:12-13, 98-101)
7. **401.** If the JSON body has `error` equal to `"unauthenticated"` or `"session_expired"` and a `login_url`,
   the page navigates there and the promise never settles. Otherwise, when not gated and `allowUnauthorized` is not
   set, the page reloads **once** (stale session token after a server restart) and the promise never settles; if the
   one reload was already used, it falls through to the error below. (api.ts:201-244)
8. **Other non-2xx.** Throws `ApiError` (`name: "ApiError"`, fields `status`, `body` (raw text), `url`, getter
   `details`). `message` is the body's `detail` / `message` / `error` string when present (FastAPI validation lists
   are joined with "; "; a structured `detail: {message}` gives its `message`), else a fixed sentence per status.
   (api.ts:254-259; api-error.ts:36-68, 70-96)
9. **Success.** Returns `res.json()`; a 2xx with an empty or non-JSON body therefore rejects with a `SyntaxError`
   (INFERENCE from `return res.json();`, api.ts:260).

- Version differences in this function: only comments, and v0.23.6 clears the one-shot reload guard only when a
  token exists ("if (window.__HERMES_SESSION_TOKEN__) { clearDashboardTokenReloadAttempt(); }", api.ts:250-252);
  .4 and .5 clear it on every 2xx. No change to URL, auth, body or error handling.

### Linking and navigating

- The SDK has no router helper. The app runs under react-router's `BrowserRouter` with
  `basename={HERMES_BASE_PATH || undefined}` (web/src/main.tsx:22), and every unknown non-`/api/` path is answered
  with `index.html` (hermes_cli/web_server_dashboard.py:296-323, "return _serve_index(request, prefix)").
- So a plain `<a href="/<tab path>">` to the plugin's own tab or to a built-in page works as a full page load
  (INFERENCE from the catch-all; the bundled plugins contain no in-app navigation code to copy:
  `grep` for `useNavigate`, `pushState`, `react-router` in `plugins/*/dashboard/dist/*.js` finds nothing).
  Under a reverse-proxy prefix the link must start with `window.__HERMES_BASE_PATH__`.
- A plugin page gets no route parameters: its route is the literal `tab.path` (App.tsx:349-353), so
  `/compare/123` would not match the plugin route; state belongs in the query string or in component state
  (INFERENCE: react-router matches `path: m.tab.path` exactly unless the manifest path itself ends in `/*`;
  the source has no example of a wildcard plugin path).
- Globals a bundle can read: `window.__HERMES_BASE_PATH__`, `window.__HERMES_SESSION_TOKEN__` (absent in gated
  mode), `window.__HERMES_AUTH_REQUIRED__`, `window.__HERMES_DASHBOARD_PROFILE__`,
  `window.__HERMES_INITIAL_PROFILE__`, `window.__HERMES_DASHBOARD_EMBEDDED_CHAT__`.
  (web_server_dashboard.py:233-242)

### Markdown, toasts, theme

- Markdown renderer: none in the SDK (see "Not exposed"). A plugin must bring its own.
- Toasts: `hooks.useToast()` + `components.Toast`; one toast at a time, types `"success"` and `"error"` only.
- CSS: a plugin's `css` file is added as a `<link>`; no scoping, so use plugin-specific class names
  (extending-the-dashboard.md:795).
- Theme variables on `:root` that plugin CSS may use (web/src/index.css:131-135, 166-199): `--color-foreground`,
  `--color-card`, `--color-card-foreground`, `--color-primary`, `--color-primary-foreground`, `--color-secondary`,
  `--color-secondary-foreground`, `--color-muted`, `--color-muted-foreground`, `--color-accent`,
  `--color-accent-foreground`, `--color-destructive` (`#fb2c36`), `--color-destructive-foreground`,
  `--color-success` (`#4ade80`), `--color-warning` (`#ffbd38`), `--color-border`, `--color-input`, `--color-ring`,
  `--color-popover`, `--color-popover-foreground`, `--radius-sm|md|lg|xl`, `--spacing`, `--font-sans`, `--font-mono`;
  palette layers `--background`, `--background-base`, `--midground`, `--midground-base`, `--foreground`; theme
  knobs `--theme-radius`, `--theme-spacing-mul`, `--theme-font-sans`, `--theme-font-mono`, `--theme-font-display`.
  Doc: "The dashboard exposes every shadcn token as `--color-*` plus theme extras (`--theme-asset-*`,
  `--component-<bucket>-*`, `--radius`, `--spacing-mul`)." (extending-the-dashboard.md:810)
- Tailwind: the host CSS is built by Tailwind v4 from the host's own sources (index.css:1, 9). INFERENCE: a utility
  class that the host build never uses does not exist in the served CSS, so a plugin can rely only on its own CSS
  file and inline styles, not on arbitrary Tailwind classes. The doc hints at it: "If your plugin needs styles
  beyond Tailwind classes and inline `style=`, add a CSS file" (extending-the-dashboard.md:787).
- Fonts differ by version: v0.23.4 imports the design system's `fonts.css`; v0.23.5 serves a local `Mondwest` face;
  v0.23.6 maps `--font-mondwest` and the Rules faces to `'Oswald'` loaded from Google Fonts (web/index.html:11-17;
  index.css:21-25). Plugin CSS should use `var(--font-sans)` / `var(--font-mono)`, which exist in all three.

## 3. The plugin's backend (`api` file)

### Import and mount

- When: once at import of `hermes_cli.web_server` (module level), for every discovered plugin that passes the
  gates. (hermes_cli/web_server.py:882, "_mount_plugin_api_routes()"; web_server_dashboard.py:1235-1262)
- How: the file is executed with `importlib` under the module name `hermes_dashboard_plugin_<manifest name>`, kept
  in `sys.modules`; it must define a module-level `router` (a FastAPI `APIRouter`).
  (web_server_dashboard.py:1404-1410, "mod = import_user_code(api_path, f\"hermes_dashboard_plugin_{plugin['name']}\")",
  "router = getattr(mod, \"router\", None)"; hermes_cli/plugin_isolation.py:260-279,
  "spec = importlib.util.spec_from_file_location(module_name, path)")
- `sys.path` is not touched by the importer: it is a single-file import, not a package. A backend that imports
  sibling modules must add its own folder to `sys.path` itself (INFERENCE from plugin_isolation.py:269-279, which
  only builds a spec, registers the module and runs it; the bundled backends import only `hermes_cli.*`,
  `hermes_constants`, `fastapi`, the standard library).
- Mount: `app.include_router(router, prefix=f"/api/plugins/{plugin['name']}", dependencies=[Depends(_plugin_route_secret_scope)])`.
  (web_server_dashboard.py:1411-1415). URL prefix is therefore `/api/plugins/<manifest name>/`.
- Any exception while importing or mounting is logged as a warning ("Failed to load plugin %s API routes: %s",
  1419) and the plugin is skipped; the server starts anyway. A file without `router` logs "Plugin %s api file has
  no 'router' attribute" (1409).
- Gates before import (`_plugin_api_mount_skip_reason`, 1001-1021; `_mount_one_plugin_api`, 1356-1420): user
  plugin must be in `plugins.enabled` and not in `plugins.disabled`; bundled must not be disabled; **project**
  plugins never get their Python imported (1377-1384); `api` must resolve inside `dashboard/` and exist.
- With `plugins.isolation: host` (default is `in_process`: hermes_cli/config_defaults.py:1678, "\"isolation\":
  \"in_process\"") a **user** plugin's module is not imported into the dashboard process; a forwarding route sends
  each request to the profile's plugin-host process instead. Responses are buffered, so no streaming and no
  websockets; a request with no answer after 60 s gets HTTP 504; `Set-Cookie` is dropped.
  (web_server_dashboard.py:1177-1203, 1372-1376; hermes_cli/web_server_plugin_profiles.py:54
  "HOSTED_REQUEST_TIMEOUT_SECS = 60.0", 207-220, 245-257)
- **A request for another profile than the one the server was started with also runs in a plugin host**, whatever
  `plugins.isolation` says. `fetchJSON` adds `?profile=<selected profile>` to every `/api/plugins/` call (section
  2), so when the user picks another profile in the dashboard's profile switcher, a user plugin's backend is
  served from that profile's own plugin-host process (its own module state, its own `plugins.enabled`).
  (web_server_plugin_profiles.py:3-9, "A request scoped to another served profile (its native grant, a
  ``?profile=`` selection) gets that profile's own plugins: discovered under its own home and the root, gated by
  its own ``plugins.enabled`` / ``plugins.disabled``, and run in its own plugin host ... whatever its
  ``plugins.isolation`` says"; web_server.py:443-448). Present in all three versions (the v0.23.4 file differs only
  in the cache tuple and how the host object is fetched).

### Authentication and gates on `/api/plugins/*` (order of execution, outermost first)

| Step | Rule | Failure answer | Evidence (hermes_cli/web_server.py unless noted) |
|---|---|---|---|
| CORS | only trusted loopback origins; all methods and headers allowed | no CORS headers | 585-599 |
| Token seam | native Desktop ticket / registered bearer routes; `/api/peer/` handled apart | its own rejection | 489-506 |
| Session token (loopback mode) | every `/api/` path not in `PUBLIC_API_PATHS` needs header `X-Hermes-Session-Token: <token>` or `Authorization: Bearer <token>` | `401 {"detail": "Unauthorized"}` | 466-486, 302-313 |
| OAuth gate (gated mode: non-loopback bind) | session cookie instead of the token | 401 with `error` / `login_url` body | 456-463 |
| Host header | `Host` must match the bound host | `400 {"detail": "Invalid Host header. ..."}` | 391-409 |
| Plugin runtime gate | consent re-checked on **every** request (a plugin disabled while the server runs stops answering); unknown name counts as a user plugin | `404 {"detail": "Plugin not found"}` | 422-449; web_server_dashboard.py:1070-1083 |
| Route dependency `_plugin_route_secret_scope(conn, profile: Optional[str] = None)` | binds the Hermes home and secret scope of `?profile=` for the handler; a secondary profile reaches the in-process router only for a bundled plugin | `404 {"detail": "Plugin not found"}` | web_server_dashboard.py:1155-1174 |

- The session token: random per server start (`secrets.token_urlsafe(32)`) unless `HERMES_DASHBOARD_SESSION_TOKEN`
  is set (a `file:<path>` value reads it from a file). It is written into the served `index.html` as
  `window.__HERMES_SESSION_TOKEN__` in loopback mode. (hermes_cli/web_server_session_token.py:16-38;
  web_server_dashboard.py:219-221). So every local process that can `GET /` on the dashboard port can call the
  plugin's routes (INFERENCE; the source says it itself for the gateway listener: "The SPA session token is a
  bearer credential any loopback peer (any OS user) could read from GET /", gateway/run_api.py:98-100).
- `profile` is declared as a query parameter of the dependency, so a plugin route sees `?profile=` in
  `request.query_params` but need not declare it. An unknown profile name is refused by the scope helper before
  the handler runs (web_server_profiles.py:246-249, `_resolve_profile_dir`; exact status not traced: see Not found).
- Inside a handler, `hermes_constants.get_hermes_home()` returns the home of the profile the request is scoped to
  (context-local override first), not necessarily the process's own. (hermes_constants.py:208-215, "Hermes home:
  context-local override → ``HERMES_HOME`` env var → platform default"). Sync `def` handlers see the same scope
  ("``run_in_threadpool`` copies the request context into the worker", web_server_dashboard.py:1162-1163).
  A thread the plugin starts itself does not inherit it unless the plugin copies the context (INFERENCE:
  the override is a `contextvars` value; `threading.Thread` starts with an empty context).

### Methods, bodies, limits

- In-process (the default): whatever the plugin's `APIRouter` declares: any HTTP method, JSON or any other body,
  websockets (`@router.websocket`, used by the bundled kanban plugin: plugins/kanban/dashboard/plugin_api.py:1800),
  file responses, streaming. Nothing in the mount restricts it. (web_server_dashboard.py:1411-1415)
- The fallback route for not-yet-mounted plugins and the plugin-host forwarder both list
  `["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]`. (1200-1202, 1351-1353)
- Body size: **no limit applies to `/api/plugins/*`**. The two body-limit middlewares cover other paths only:
  `AuthBodyLimitMiddleware` (64 KiB) acts on `POST /auth/...` public paths
  (hermes_cli/dashboard_auth/body_limit.py:12, 25-27) and `ChatFileUploadLimitMiddleware` on
  `/api/chat/file-upload` and `/api/chat/image-upload` (hermes_cli/web_upload_limit.py:23-26). A plugin that takes
  a prompt or a file must cap the size itself. WebSocket frames: `ws_max_size=_DESKTOP_ATTACHMENT_WS_MAX_BYTES`
  (web_server.py:1126).
- Error bodies are the plugin's own; `fetchJSON` reads a string `detail`, `message` or `error` field (section 2).

### Background threads and child processes

- Nothing in the mount code forbids or supervises them; the module is ordinary Python in the server process.
  The bundled achievements backend starts a daemon thread from its payload function (`_start_background_scan`, called while answering requests):
  "thread = threading.Thread(target=_run_scan_and_update_cache, ..., name=\"hermes-achievements-scan\",
  daemon=True)" (plugins/hermes-achievements/dashboard/plugin_api.py:822). The bundled kanban backend imports
  `ThreadPoolExecutor` (plugins/kanban/dashboard/plugin_api.py:19).
- No lifecycle hook is offered to a plugin router: the app's lifespan is Hermes' own
  (web_server_app.py:240-242) and `include_router` is called with prefix and dependencies only. A plugin gets no
  "server is stopping" callback from Hermes (INFERENCE: none is wired in `_mount_one_plugin_api`). On shutdown
  uvicorn waits at most 3 s ("timeout_graceful_shutdown=3", web_server.py:1131); daemon threads die with the
  process, child processes are not reaped by Hermes.
- Child processes: no restriction found in the dashboard code. Hermes' own routes spawn `hermes` subcommands with
  `subprocess.Popen` (web_server.py:707-747, `_spawn_gateway_restart`). INFERENCE: a child started by a plugin
  inherits the dashboard's environment (which holds the user's `.env` secrets, section 6) unless the plugin passes
  its own `env`.
- Doc rule: "API handlers run on the gateway's event loop ... A handler that blocks ... holds all of them until it
  returns ... Use `async def` with async I/O, or move blocking work off the loop with `await
  asyncio.to_thread(...)` (a plain `def` handler also runs in a worker thread)."
  (website/docs/user-guide/features/extending-the-dashboard.md:754-759)

### Rescan

- `GET /api/dashboard/plugins/rescan` re-reads the manifests only: `_get_dashboard_plugins(force_rescan=True)`
  replaces the cached list and returns `{"ok": true, "count": N}`. It imports nothing and unmounts nothing.
  (hermes_cli/web_routers/dashboard_ui.py:125-129; web_server.py:774-786). It is under `/api/` and not on the
  public list, so it needs the session token (the doc's bare `curl` at extending-the-dashboard.md:840 would get 401).
- The cache also refreshes by itself when a cached plugin's `dashboard/` folder has disappeared. (web_server.py:781-785)
- A module that is already mounted is never imported again in that process: `_mount_one_plugin_api` returns early
  when routes under `/api/plugins/<name>` exist ("if _plugin_api_mounted(app, plugin.get(\"name\", \"\")): return
  False", web_server_dashboard.py:1366-1367). The old module object stays in `sys.modules` and its routes stay in
  the route table until the process ends. New backend code needs a dashboard restart. Doc: "plugin API routes are
  mounted once at startup, **not** on rescan" (extending-the-dashboard.md:936).
- Hot mount: a plugin that was **not** mounted at start (installed or enabled later) is imported and mounted on the
  first request to `/api/plugins/<name>/...`, and that same request is then answered by the new routes.
  (web_server_dashboard.py:1265-1304, 1319-1340, "Hot-mounted plugin API routes on first request"). So the doc
  sentence above is out of date for the first mount, and true for re-import.
- A plugin disabled at run time keeps its module and routes; the runtime gate answers 404 until it is enabled again.
  ("a plugin disabled while the server runs keeps its router mounted until restart, so every request is checked
  again", web_server_dashboard.py:1073-1075)
- Browser side: a new bundle is fetched on page reload (`Cache-Control: no-store`), and the manifest list is
  re-fetched on every page load. (dashboard_ui.py:449; usePlugins.ts:138-160)

### Process model

- `hermes dashboard` → `cmd_dashboard` (hermes_cli/main.py:2419) → `start_server` → one `uvicorn.Server` driven in
  the CLI process itself: one process, one asyncio event loop, no `workers` argument.
  (web_server.py:1112-1133, "config = uvicorn.Config(served_app, host=host, port=port, log_level=\"warning\", ...";
  1552-1581). Defaults: host `127.0.0.1`, port `9119` (web_server.py:1456-1457).
- `async def` handlers run on that loop; plain `def` handlers run in Starlette's worker-thread pool (standard
  FastAPI behaviour, confirmed by the doc line quoted above). No custom thread-pool size was found in
  `web_server*.py`.
- One backend per machine: a second `hermes dashboard` (any profile) finds the running one, prints its URL and
  exits 0, unless `--isolated`. A named-profile launch re-executes as `-p default dashboard --open-profile <name>`.
  (hermes_cli/main_dashboard.py:1042-1114, 1117-1186)
- The same FastAPI `app` (plugin routers included) can also be mounted inside a **gateway** process: "The
  gateway's local HTTP/WS listener: the native session WebSocket plus the dashboard API ... The dashboard is mounted
  on its first request (imported off the event loop) or warmed after READY for a supervised gateway"
  (gateway/run_api.py:1-13). INFERENCE: a plugin's backend module can be live in more than one process at once
  (the standalone dashboard and a gateway's listener, plus plugin hosts of other profiles), each with its own
  module state and threads; a plugin that must run one job at a time needs a cross-process lock, not a module
  variable. This also applies to a gateway started inside a trial run home: it imports the backends of whatever
  user plugins that home has enabled, on the first HTTP request to its listener.
- The standalone server's lifespan also starts Hermes' own background threads (cron ticker, hosted rooms, local
  runtime boot). (hermes_cli/web_server_app.py:29-155)

## 4. Storage: `plugins.plugin_storage.plugin_data_dir`

- Signature: `plugin_data_dir(name: str) -> pathlib.Path`. Returns **and creates**
  `<hermes home>/plugin-data/<name>/`. (plugins/plugin_storage.py:27-34, "return
  mkdir_under_hermes_home(get_hermes_home() / \"plugin-data\" / _validate_name(name))"). The file is byte-identical
  in v0.23.4, v0.23.5 and v0.23.6.
- `name` must match `^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$` and not contain `..`; else `ValueError("invalid plugin
  name for storage: ...")`. (plugin_storage.py:18, 21-24). The name is not tied to the calling plugin: any string
  that passes gives a folder.
- **Per profile, not per root.** It calls `get_hermes_home()` on every call, which is the request's profile scope
  first, then `HERMES_HOME`, then the platform default. ("resolves ``get_hermes_home()`` on every call so it
  follows the active profile — don't cache across profile switches", plugin_storage.py:28-29;
  hermes_constants.py:208-215). Default profile: `~/.hermes/plugin-data/<name>/`; a named profile:
  `<root>/profiles/<profile>/plugin-data/<name>/` (INFERENCE from the profile home layout
  `<root>/profiles/<name>` quoted at web_server_dashboard.py:559).
  Consequence with section 3: a request that carries `?profile=<other>` resolves a different folder than the
  module-level code that ran at import. To pin one folder, resolve it once from
  `hermes_constants.get_process_hermes_home()` (hermes_constants.py:257-266) or pass an explicit path.
- Raises `FileNotFoundError` when the active named profile was deleted or renamed, instead of recreating its home.
  (plugin_storage.py:31-32; hermes_constants.py:483-492)
- **Permissions: nothing private.** Creation ends in `Path.mkdir(mode=0o777, parents=..., exist_ok=True)`, so the
  mode is `0777` minus the process umask (0755 with the usual 022). No `chmod`, no `0o700` anywhere in
  `plugin_storage.py`. (hermes_constants.py:495-520; hermes_dir_acl.py:422-436, "def make_user_dir(path, mode: int
  = 0o777, ...", "Off Windows or unelevated this is ``Path.mkdir`` and nothing else."). A plugin that wants
  owner-only files must `chmod` the folder and files itself.
- Companion: `plugin_db(name: str, filename: str = "data.db") -> sqlite3.Connection` opens
  `<data dir>/<filename>` through Hermes' `open_db` with WAL where possible, `foreign_keys=True`,
  `check_same_thread=False`; `filename` must be a bare file name. (plugin_storage.py:37-47)
- Import path: `from plugins.plugin_storage import plugin_data_dir`. The bundled achievements backend guards the
  import with a fallback for the case that the `plugins` package is not importable
  (plugins/hermes-achievements/dashboard/plugin_api.py:152-158, "Standalone dashboard import (no plugins package on
  sys.path): same layout, computed locally.").
- Rule from the docs: never keep state in `<hermes home>/plugins/<name>/` ("the install tree, and `hermes plugins
  update` / `remove` git-pull or delete it"); secrets do not belong in the data folder.
  (website/docs/developer-guide/plugins/index.md:1375-1397)

