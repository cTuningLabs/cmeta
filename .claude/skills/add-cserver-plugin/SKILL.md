---
name: add-cserver-plugin
description: Author a `cserver.*` cMeta category that renders an interactive web page (HTML + CSS + JS + AJAX) and runs unchanged on BOTH the engine's internal `cserver` app and the cTuning.ai site (`ctuning.server`). Covers the `web_()` contract, the `urls`/`query`/`misc` inputs, the `native_action` AJAX pattern, forwarding page params into AJAX calls, asset cache-busting, dark-theme handling, the cTuning.ai site's project pointer, and how to run/verify on both hosts. Use when the user asks to "add a cserver plugin/project", "add a page/dashboard/visualization to the platform", or "make a cMeta category render a web UI".
---

# add-cserver-plugin — one category, two web hosts

A **cserver plugin** is a cMeta category named `cserver.<name>` whose `api/v1.py`
renders an interactive HTML page. The same category is served by two different
hosts, and a plugin is only "done" when it works on both:

| | **internal cserver** (engine) | **the cTuning.ai site** (`ctuning.server`) |
|---|---|---|
| App | `cmeta/internal-repo/app/cserver/src/app.py` | `…-platform/repo/app/ctuning.server/dev/project_v1.py` |
| Default port | `8004` | `8118` |
| Page URL | `/<name>` → category `cserver.<name>` | `/project/<username>/<project>/` |
| `urls['url']` | `http://…/<name>/?` | `http://…/project/<user>/<project>/?` |
| `urls['url_files']` | `http://…/<name>/` | `http://…/project/<user>/<project>/files/` |
| Wiring needed | none — route derives the category from the path | a `project-<name>.json` pointer (see §5) |
| Auth | optional `api_keys` in the `cserver` config | session + `private`/`private_usernames` |
| `command` from query | any (defaults to `web`) | only if listed in `allowed_commands` |
| `misc` | minimal, **no theme** | `theme`, `theme_bg_color`, `ctuning_server: True` |

**The two hosts differ only in launch and URL convention.** Everything else is
identical, which is exactly why the rules below ("build every URL from `urls`",
"handle the dark theme", "cache-bust your assets") are not optional polish —
each one is a place where a plugin silently works on one host and breaks on the
other.

---

## 1. Scaffold

```bash
cx category add <repo>:cserver.<name>     # creates the folder, _cmeta.yaml, api/v1.py stub
cx category find cserver.<name>           # confirm it resolves; note the UID
```

**Give it a `name` and a `desc` in `_cmeta.yaml`: they are its card.** The home page
of the internal cserver (`/`, which is `/projects`, category `cserver.projects`) lists
every `cserver.*` category whose api defines `web_`, straight from the index, with no
registration. The part of `name` before ` - ` is the card's title, and `desc` (or the
rest of `name`) its text. `cx cserver.projects pages` prints the same list.

If you create the folder **by hand** (`mkdir` + `_cmeta.yaml`), register just
that one artifact instead of rebuilding the whole home:

```bash
cx category index  <repo>:cserver.<name>   # index a hand-made folder
cx category reindex cserver.<name>         # after editing its _cmeta.* meta (nothing written; since cMeta 0.34.0)
cx category update <repo>:cserver.<name>   # the same, but it rewrites the file too
cx repo reindex <repo>                     # the whole repository, when several things changed in it
```

`cx --reindex` walks every category and is slow — keep it for a wiped
`CMETA_HOME` or a bulk change across repositories. **Editing `api/`, `files/` or
`src/` needs no reindex at all**; a server restart (or `--reload`) picks those up.

Layout:

```
category/cserver.<name>/
  _cmeta.yaml              # artifact UID + category: category,dd9ea50e7f76467f
  api/v1.py                # web_() — renders the page AND serves its AJAX
  files/
    index.html             # page body only (no <html>/<head>)
    css/layout.css
    js/graph.js            # your page logic
    *.json                 # data, if any
```

---

## 2. The `web_` contract

```python
from cmeta.category import InitCategory

class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path=__file__, **kwargs)

    def web_(self, ctx, urls, query={}, misc={}):
        ...
```

- **The trailing `_` is required.** Methods ending in a single `_` are called
  with unpacked kwargs (`func(**params)`); without it cMeta passes one
  positional dict and you get a `TypeError`. Command `web` → method `web_`.
- **`urls`** — `url` (this page's `?`-terminated endpoint), `url2`, `url_files`,
  `url_server`, `url_server_js_script` (`…/static/js/cmeta_server.js`).
  **Never hardcode a path**; the prefixes differ per host and the cTuning.ai site may sit
  behind `CTUNING_SERVER_URL_PREFIX` / a reverse proxy.
- **`query`** — merged GET params **and POST JSON body**, plus `username` on
  the cTuning.ai site and `native_action` for AJAX calls. Both hosts merge the body:
  engine `cmeta/utils/net.py::unify_request`, platform `dev/utils.py::unify_request`.
- **`misc`** — session bits. `theme` is `'dark'`/`'light'` on the cTuning.ai site and
  **absent** on the internal cserver.
- **`ctx`** — `{'category','command','control':{'con':bool},…}`. Re-enter the
  framework with `self.cm.access(...)`; your own path is `self.path`.

Return **one of**:

```python
{'return': 0, 'html_meta': {...}}   # full page
{'return': 0, 'json': {...}}        # AJAX response (both hosts return it as JSONResponse)
```

On failure return the standard error dict — `return self.cm.error('...')` — and
check nested calls with `if self.cm.catch_error(r): return r`. Don't let an
exception escape `web_()`: both hosts expect a dict. For an AJAX branch,
prefer returning `{'return': 0, 'json': {'error': '...'}}` so the page can
render the message instead of the request failing. See
`docs/error-handling.md`.

`html_meta` keys the hosts consume: `html` (body, rendered safe), `page_title`,
`page_extra_style` (inject `<script>`/`<link>`), `global_footer`. The cTuning.ai site also
adds `project_home_url` / `projects_home_url` when the project sets `add_home` /
`add_back_to_projects`.

---

## 3. The `native_action` AJAX pattern

**One category serves both the page and its API.** The page JS calls back into
the same URL with `native_action=<x>`; `web_` branches on it.

Both hosts serve `cmeta_server.js`, which exposes:

```js
accessCT(api_url, dict)   // fetch POST, JSON body, returns parsed JSON
```

### Forwarding page params into the AJAX call

The page may be opened with params (`?limit=5`), but the graph data is fetched
by a *second* request that the server never sees the page URL of. Declare, in
one place, which query keys each action accepts, and forward them:

```python
# Which query keys each AJAX native_action reads from the high-level page request.
# Both the page URL (GET) and POST body fields are honored.
NATIVE_ACTION_PARAMS = {
    'load_graph': ['limit', 'max_nodes'],
}

def _js(obj):
    """Serialize to a JSON/JS literal safe to embed inside a <script> tag."""
    return json.dumps(obj).replace('</', '<\\/')
```

```python
def web_(self, ctx, urls, query={}, misc={}):
    native_action = query.get('native_action', '')
    if native_action == 'load_graph':
        return self._build_graph(query)          # -> {'return':0,'json':{...}}

    # allow-listed params the user passed to the page, per action
    initial_params = {}
    for action, keys in NATIVE_ACTION_PARAMS.items():
        picked = {k: query[k] for k in keys
                  if k in query and query[k] not in (None, '')}
        if picked:
            initial_params[action] = picked
```

…embedded into the page as `CONFIG.params` / `CONFIG.param_keys`, then on the JS
side merged from three sources (later overriding earlier):

```js
function collectActionParams(action) {
  const params = {};
  if (CONFIG.params && CONFIG.params[action])       // 1. server-forwarded
    Object.assign(params, CONFIG.params[action]);
  const allowed = (CONFIG.param_keys && CONFIG.param_keys[action]) || [];
  const sp = new URLSearchParams(window.location.search || '');
  allowed.forEach(k => { if (sp.has(k)) params[k] = sp.get(k); });   // 2. live URL
  document.querySelectorAll('[data-action="' + action + '"]').forEach(el => {
    if (el.name && el.value !== '') params[el.name] = el.value;      // 3. UI fields
  });
  return params;
}

const params = collectActionParams('load_graph');
const out = await accessCT(CONFIG.api_url + 'native_action=load_graph', params);
```

Give the page real controls rather than making the user hand-edit the URL — an
`<input name="limit" data-action="load_graph">` plus a Reload button is enough,
since `collectActionParams` already reads them. Seed those inputs from the
effective params on load, and write the params of the last request back with
`history.replaceState` so the view stays shareable and a plain reload reproduces
it (the server re-forwards them).

**Adding a param is then a one-line change** to `NATIVE_ACTION_PARAMS` plus an
input whose `name` matches. Only declared keys are forwarded — an undeclared or
misspelled key (`num_nodes` vs `max_nodes`) is silently ignored by design.

---

## 4. Three gotchas that only bite on one host

### 4.1 Cache-bust your `files/` assets — **the** cross-host trap

Neither host sends `Cache-Control` for artifact files (engine `task_files`,
platform `project_files`), so browsers apply *heuristic* freshness and can keep
running a stale `graph.js` for a long time after you edit it. The classic
symptom: the plugin works on the host you just started and appears broken on the
other, with a `ReferenceError` for a function you know you wrote.

Fix it in the category, so both hosts benefit and neither server needs changing:

```python
def _asset(path_to_files, url_files, rel):
    """Build a versioned URL for a file under files/ (mtime -> new URL per edit)."""
    url = url_files + rel
    try:
        return f'{url}?v={int(os.path.getmtime(os.path.join(path_to_files, *rel.split("/"))))}'
    except Exception:
        return url
```

```python
f'<link rel="stylesheet" href="{_asset(path_to_files, url_files, "css/layout.css")}">\n'
f'<script src="{_asset(path_to_files, url_files, "js/graph.js")}"></script>\n'
```

When debugging a "works here, broken there" report, **check which copy of the JS
actually ran** before assuming the server logic is wrong:

```js
// in the page console / javascript_tool
[...document.scripts].map(s => s.src)
typeof myFunctionAddedInTheLastEdit      // "undefined" => stale cache
```

### 4.2 Handle the dark theme

The cTuning.ai site passes the user's theme; the internal cserver has none. A page styled
only for light renders as a near-white panel with light-grey labels for every
dark-theme platform user.

```python
theme = misc.get('theme', '')
dark = 'true' if theme == 'dark' else 'false'      # into CONFIG.dark_mode
```

```js
const darkMode = (typeof CONFIG !== 'undefined' && CONFIG.dark_mode) === true;
if (darkMode) document.getElementById('<root-id>').classList.add('dark');
```

Then style `#<root-id>.dark …` in your CSS (panel background, borders, control
inputs, legend text) and flip any colors your JS sets inline — SVG strokes,
label fills, canvas colors — since CSS can't reach those.

### 4.3 Live inside the cTuning.ai site's shell

Since its layout of 2026-10-31 the cTuning.ai site wraps a page in a shell:

- a sticky top bar (`.ctp-bar`, z-index 40, `--ctp-bar-h` = 56px);
- a sticky menu on the left (`.ctp-side`, no z-index, before the page in the DOM);
- the theme on `html[data-ctp-theme]`.

Three traps, found 2026-11-04 when a dark page cut the shell's menu:

- **Paint nothing past the page's box.** A dark page may fill the window on
  the internal cserver with `box-shadow: 0 0 0 100vmax` and
  `clip-path: inset(0 -100vmax)`. In the shell that band paints over the menu:
  the clip-path makes a stacking context, painted after the menu in tree order.
  `elementFromPoint` still finds the menu, because shadows are not hit-tested,
  so check this with screenshot pixels.
- **Put sticky bars under the shell's bar.** Use `top: var(--ctp-bar-h, 0px)`.
  Add the same offset to `scroll-margin-top` and to any fixed spinner at the top.
- **Follow the shell's theme.** The browser's own choice
  (`localStorage ctp-theme`) wins over the account's theme, and it switches
  without a reload, so `misc.theme` can disagree with the shell. The shell's
  `body.ctp` background is `!important`, so the page cannot colour the window.

So tell the page it is hosted, and branch on that:

```python
'hosted': bool(misc.get('ctuning_server')),        # into CONFIG
```

```js
if (CONFIG.hosted) {                                // and hide the page's own theme switch
  root.classList.add('hosted');
  const html = document.documentElement;
  const follow = () => { const t = html.getAttribute('data-ctp-theme');
                         root.classList.toggle('dark', t ? t === 'dark' : CONFIG.dark_mode === true); };
  follow();
  new MutationObserver(follow).observe(html, {attributes: true, attributeFilter: ['data-ctp-theme']});
}
```

```css
#root.dark:not(.hosted) { box-shadow: 0 0 0 100vmax var(--bg); clip-path: inset(0 -100vmax); }   /* engine only */
#root.hosted { --top: var(--ctp-bar-h, 0px); --bg: var(--ctp-bg, #fff); }                       /* the shell's */
.bar { position: sticky; top: var(--top, 0px); }
```

To check it without deploying, render the page's `web_` with the cTuning.ai site's
`misc` (`{'ctuning_server': True, 'theme': 'dark'}`) into a copy of the shell:

- the platform's `ctp-layout.css` and `<html data-ctp-theme="dark">`;
- `<body class="ctp">` with a `header.ctp-bar`;
- an `aside.ctp-side` with enough links to fill the window;
- a tall spacer after the page, so it can scroll.

In a headless browser, compare a pixel of the menu below the page's top edge
with one at the menu's top, before and after a scroll.

---

## 5. Wire it into the cTuning.ai site

The internal cserver needs nothing: `/<name>` already maps to `cserver.<name>`.

The cTuning.ai site needs a **userspace pointer** at
`…-platform/repo/ctuning.user/___<xx>/___<username>/projects/project-<name>.json`:

```json
{
  "name": "cMeta connections",
  "menu_name": "cMeta connections",
  "private": true,
  "private_usernames": ["gh_<user>", "go_<user>@example.com"],
  "cmeta_params_for_html": {
    "category": "cserver.<name>,<UID>",
    "command": "web",
    "api": 1
  },
  "add_back_to_projects": true,
  "cmeta_artifact_for_files": "category::cserver.<name>,<UID>"
}
```

- `cmeta_artifact_for_files` is what makes `…/files/**` resolve to the
  category's `files/` dir (path-traversal guarded).
- Optional: `group` (+ `group_sort`) lists the project under a heading on the user's
  projects page (`<li class="ctp-project-group">`, styled by the platform stylesheet or the
  user's `project_extra_html`); the course/install/tools pointers of `___cmeta` show the pattern.
- Optional: `allowed_commands` (permits `?command=…`), `skip_files_prefix`
  (drops `/files/` from `url_files`), `logged`, `sort`, `add_home`.
- **Reference by `alias,UID`.** The UID is authoritative and the alias advisory,
  so the folder can gain/lose a `cserver.` prefix without breaking the pointer.

---

## Before you finish: the concepts every change keeps

A plugin is part of cMeta, so it keeps cMeta's five concepts (`AGENTS.md` §5.3 of the engine, and
`docs/design-concepts.md` there):

- **Add, do not replace.** A new key, command, flag or `api/v2.py` goes beside what exists; an existing key,
  command, flag, default or returned value keeps its meaning. Older artifacts and older callers keep working as
  they are.
- **Follow the version of what you wrap.** Code that depends on another program asks cMeta which version is there
  and takes the mechanism for it. A new version gets a mechanism added; the older mechanisms stay.
- **Work everywhere.** A missing or older system gets reduced functionality and a plain message, not a failure
  (a real bug, a security issue and a forced configuration that is not available are the cases to fail).
- **Never guess.** Find things by `alias,UID`, the repository's record and the artifact's own path - never by the
  names of folders, a first or last match, or the order of a listing. When the defined way does not hold, stop
  with an error. An alias may hold commas: read a name or a cRef with `utils.names.parse_cmeta_name` /
  `parse_cmeta_ref` (every engine; `split_cmeta_name` since 0.45.3) - the part after the LAST comma is the UID only
  when it is one - never by a comma of your own (`split(',')[0]`, `partition(',')`); in JavaScript, the last comma
  and a UID check.
- **Names change, UIDs stay.** Whatever the page keeps names an artifact, a category or a repository by `alias,UID`
  and finds it again by the UID - the next section.

A change that cannot keep one of them is raised with the maintainer before it is written.

### Names change, UIDs stay: what a page keeps

The maintainer's rule (2026-12-14): an artifact, a category or a repository may be renamed; its UID stays. A page
that keeps a name and compares it as text loses its state at the first rename - a star, a pin, a choice kept in the
browser, a button that opens nothing.

- **Keep `alias,UID`** in whatever outlives the moment: `localStorage`, cookies, a state file, a key of a config
  artifact (`config::cserver`), the `_desc.yaml` of an artifact the page writes. A bare alias only for what cannot
  be renamed.
- **Find it again by the UID.** Compare UIDs - a small `uidOf` (JavaScript) / `split_cmeta_name` (Python): the part
  after the LAST comma when it is 16 hex digits -, or hand the whole `alias,UID` to the engine. Its `find` / `get`
  resolve it by the UID and do not check the alias: after a rename `cx note find old-name` is "not found", while
  `old-name,<UID>`, `any-name,<UID>` and `<UID>` find the renamed artifact, and `today's-name,<UID nobody has>` is
  "not found" - the alias is never a fallback (checked on cMeta 0.47.0, a category too: `cx old-cat,<UID> find x`).
- **Never compare a kept name as text** with today's names: no `==`, `in`, `indexOf`, a dict keyed by the name, or a
  `<select>` whose value is the alias. Only a value kept before the rule (no UID in it) is matched by its name - once,
  to convert it.
- **Show today's name**, taken from the index (the page's catalog, `cx <category> find <UID>`), not the kept one.
- **Convert old values on the first read, losing nothing.** A bare alias found once (one match) is kept as
  `alias,UID` from then on; one not found, or found twice, stays as it is. A write that converts runs only for a
  viewer who may change that state and only on a page's own call (`misc['same_origin']`): a followed link changes
  nothing.
- **A list saved on `/settings` comes back split at its commas** (`note,<UID>,work` -> `[note, <UID>, work]`): join a
  UID to the alias before it when reading (cserver.browse `_ref_list`).
- **Older readers of the same file keep working.** A repository synced to a machine with an older cMeta reads the
  same artifacts: add the UID beside what they read, do not change the meaning of an old key. A button of the view of
  cserver.projects keeps `page: browse` and adds `page_category: cserver.browse,14b2334988864507`. An older cMeta
  also WRITES the old key and leaves the new one as it was: write the two together (the alias in `alias,UID` is the
  name of that moment), and when that alias is no longer the name the old key holds, the old key was changed since -
  it decides, and the UID is taken anew from it.
- **Scope keys** (`hide_repos`, `allow_repos`, `write_repos` of a call): the UID alone on every engine; an item of a
  list that is `alias,UID` names its repository by the UID only after cMeta 0.47.0, and one text `'<alias>,<UID>'`
  is split into two names, its alias matched as a name (skill `sensitivity-and-access`).

In the engine: cserver.browse (`browse_favourite_categories`; the last repository of a new artifact and of Move to),
cserver.projects (the pins; `page_category` of a button).

**The check - rename, reload, act**, in a throwaway home (`CMETA_HOME` given to that process only) on a server of
its own (a port of its own, never the real home's server):

1. Keep something on the page: a star, a pin, a choice, a button.
2. Rename what it names:
   - an artifact: `cx <category> move <old> <new>`, or the page's Rename;
   - a category: `cx category move` refuses a new alias. Move its folder by hand with its `_cmeta.yaml` (the UID
     stays) and the folder of its artifacts (`<repo>/<old>` -> `<repo>/<new>`), then `cx repo reindex <repo>`. A
     category made anew with `cx category add` has a NEW UID: nothing can follow it;
   - a repository: its alias in `_cmr.yaml` (`artifact: <new>,<UID>`), then `cx repo reindex <UID>`.
3. Reload the page and act on what was kept (open it, unstar it, move to it): it is there, under its new name, and
   an old-format value in the storage is `alias,UID` now.
4. Look at it in dark and light, and in the page's own tests: a test that renames, then reads.

## 6. Run and verify — both hosts, every time

```bash
# A) internal cserver (from CMETA_HOME)
cx app run cserver                      # -> http://127.0.0.1:8004/<name>
cx app run cserver --param.port=8010 --con
# If the launcher can't find _run.bat, run uvicorn directly from the app artifact:
#   cd <cmeta>/internal-repo/app/cserver && python -m uvicorn src.app:app --host 127.0.0.1 --port 8004

# B) the cTuning.ai site (from repo/app/ctuning.server/)
./6_run_uvicorn.sh                      # 6_run_uvicorn.bat on Windows -> :8118
# -> http://localhost:8118/project/<username>/<name>/
```

Exercise the AJAX branch straight from the shell (no browser, no session on the
internal cserver):

```bash
curl -s -X POST 'http://127.0.0.1:8004/<name>/?native_action=load_graph' \
     -H 'Content-Type: application/json' -d '{"limit":"2"}'
```

Then in a browser, on **both** hosts:

- [ ] Page renders; no console errors.
- [ ] Internal cserver: the page is a card on the home page `/` (only a footnote
      there means its api has no `web_`).
- [ ] `?<param>=N` in the URL changes the result **and** seeds the matching UI input.
- [ ] Changing an input + Reload re-fetches and updates the URL.
- [ ] The loaded asset URLs carry a `?v=` stamp matching your latest edit.
- [ ] The cTuning.ai site in dark theme is legible (panel, labels, controls, node strokes).
- [ ] The cTuning.ai site: the shell's menu stays whole once the page scrolls, sticky bars
      stop under its top bar, and its theme switch turns the page too (§4.3).
- [ ] All links/assets came from `urls` — nothing hardcoded.
- [ ] Rename, reload, act: what the page keeps (storage, config keys, files it writes) is `alias,UID`, survives a
      rename of what it names and shows the new name; an old-format value is converted ("Names change, UIDs stay").

---

## 7. Reference implementations

The pages the engine ships, in `cmeta/internal-repo/category/`:

- `cserver.projects` — the home page `/`: every `cserver.*` category as a card,
  found in the index. The smallest complete page to copy: `web_` with one JSON
  action (`?native_action=projects`), `_asset()` cache-busting, the dark theme
  (`?dark=1` here, `misc['theme']` on the cTuning.ai site).
- `cserver.browse` — search, browse and graph of every plugged repository: a
  dozen JSON actions in one `web_` (`search`, `graph`, `options`, `open`,
  `save`, `create`, ...), the state of the page kept in its address.
- `cserver.cref` — the page of one artifact named by its cRef
  (`/cref/<category>::<alias>,<UID>[/<relative path>]`): a page whose address
  carries a path.

Related skills: `add-plugin` (category scaffolding + `api/v1.py` conventions),
`use-cmeta-cli`, `use-cmeta-python`.
