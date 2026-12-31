# Using cMeta

This guide walks through everyday use of the **cMeta** framework: driving it
via the `cx` CLI (or `cm.access(...)` in Python), pulling in new content
repositories, adding your own categories (plugins) and artifacts, and keeping
the local index healthy.

If you haven't installed cMeta yet, start with
[installation.md](installation.md).

---

## 1. Mental model in 60 seconds

- The **engine** is the `cmeta` Python package. It offers **one entry point**:
  `cm.access({'category': ..., 'command': ..., ...})` — mirrored on the CLI as
  `cx <category> <command> [args] [--flags]`.
- A **category** is a plugin type (`repo`, `app`, `experiment`, `note`, ...).
  Each category lives as an artifact of the `category` category and implements
  its commands in `api/v1.py`.
- An **artifact** is any content managed by a category: a config, an app, an
  experiment record, a note. Each artifact is a folder with an
  `_cmeta.yaml` (or `_cmeta.json`) sidecar carrying identity + metadata.
- A **content repository** is a directory that holds artifacts and has an
  `_cmr.yaml` at its root. cMeta indexes all plugged-in repos together.
- Every install has three tiers of repos indexed under one `<CMETA_HOME>`:
  (1) the shipped **internal repo** with foundational categories, (2) a
  **default local scratch** repo (`<CMETA_HOME>/repos/local/`) created on
  first launch, (3) any **user repos** you pull or plug in. Full detail in §7.
- `<CMETA_HOME>` is chosen from `CMETA_HOME` env → `VIRTUAL_ENV/CMETA` →
  `CONDA_PREFIX/CMETA` → `CMETA_HOME2` → `~/CMETA`. Deleting a
  `<CMETA_HOME>` is safe — the shell is recreated on next launch (see §7.4).

Environment variables worth knowing:
`CMETA_HOME` (state directory, default under user home), `CMETA_DEBUG=1`,
`CMETA_LOG=DEBUG|INFO`, `CMETA_LOG_FILE=<path>`, `CMETA_VERBOSE=yes`,
`CMETA_FAIL_ON_ERROR=yes`, `CMETA_INDEX_LOCK_TIMEOUT=<seconds>` (how long a
write to the index waits for a running `cx --reindex`; 600),
`CMETA_LOCK_TIMEOUT=<seconds>` (how long a writer waits for the lock of a file
held by another process; 30, with a notice after 3),
`CMETA_SOFT_LOCK_PATHS=<folder>[<os.pathsep><folder>...]` (the folders - a home,
a repository - that several systems write at once through a shared drive, whose
lock files use the soft lock; `*` for everywhere; a repository can ask for it in
its own `_cmr.yaml` with `lock: soft` - see the concurrency guide),
`CMETA_UNZIP_MAX_GB=<n>` (the most an archive may declare to unpack; 16, `0` for
no bound).

---

## 2. First checks after install

```bash
cmeta --version
cx --version                     # short alias

cx repo list                     # what repos are plugged in (starts with the built-in)
cx category list                 # what plugins are available
cx <category> --help             # list commands available in a category
cx <category> <command> --help   # per-command flags/args
```

Global CLI aliases (from `cmeta/config.py`): `add→create`, `rm→delete`,
`ls→list`, `search→find`, `mv→move`, `cp→copy`, `ren/rename→move`,
`load→read`. Use whichever reads naturally.

---

## 3. Common CLI flags

Run `cx --help` for the authoritative list; the tables below (extracted from
`cmeta/config.py`) group flags by what they do. Any of these can appear on
any command unless noted.

### 3.1 Global flags

| Flag | Type | Effect |
|------|------|--------|
| `--help`, `-h` | bool | Show help. On a category or command, prints its usage. |
| `--version`, `-V` | bool | Print cMeta version and check for a newer release. |
| `--reindex` | bool | Clean and rebuild the fast index (`<CMETA_HOME>/index/*.pkl`): every repository, every category. Use after a cleared `CMETA_HOME` or a bulk change; for one artifact or one repository, `cx <category> reindex <artifact>` and `cx repo reindex <repo>` are the narrower forms (§11). |
| `--verbose`, `-v` | bool | Verbose output — extra progress info from repo ops and package detection. |
| `--quiet`, `-q` | bool | Auto-accept the default answer for any interactive prompt (safe for scripts). |
| `--repro`, `-r` | bool | Write `cmeta-repro-input.json` (+ `-input2.json`, `-output.json`) for reproducibility of the call. |

### 3.2 Command dispatch flags

| Flag | Type | Effect |
|------|------|--------|
| `--base` | bool | Force the **base** category command (from `category_api_v1.py`) instead of the category's own override. Useful when a category wraps a base command and you want to bypass its wrapper. |
| `--api` | int | Pin a specific category API version (loads `api/v<n>.py`). Defaults to the category's `last_api_version`. |

### 3.3 Output / debug flags (apply to any command)

| Flag | Type | Effect |
|------|------|--------|
| `--con` | bool | Force console output (some commands are quiet by default when called from Python). |
| `--json`, `-j` | bool | Print the command's return dict as JSON to stdout. |
| `--json_file`, `--json-file`, `--jf` | str | Also write the JSON return dict to the given file. |
| `--dump` | bool | Dump the full request/response context to `cmeta-ctx.json` at the end of the command. |
| `--pause_at_the_end` | bool | Pause before returning — handy for double-clicking `.bat` scripts on Windows. |

### 3.4 Framework initialisation flags

These affect how the engine starts up. Also settable via env vars (in parens).

| Flag | Type | Effect |
|------|------|--------|
| `--home <path>` | str | Override `<CMETA_HOME>` for this invocation. (`CMETA_HOME`) |
| `--debug` | bool | Enable debug mode — sets `--log_level=DEBUG` **and** `--fail_on_error`. (`CMETA_DEBUG=1`) |
| `--fail_on_error`, `--fail`, `--fail-on-error` | bool | Raise an exception on first error instead of returning `{'return': >0, 'error': ...}`. Great for debugging; noisy in scripts. (`CMETA_FAIL_ON_ERROR=yes`) |
| `--log_level <lvl>`, `--log-level` | str | `DEBUG`, `INFO`, `WARNING`/`WARN`, `ERROR`, `CRITICAL`/`FATAL`. (`CMETA_LOG`) |
| `--log_file <path>`, `--log-file` | str | Send log output to this file instead of stderr. (`CMETA_LOG_FILE`) |
| `--pause_if_error`, `--pif` | bool | Pause before exiting on error (useful when running via double-click on Windows). |

### 3.5 Flag syntax rules

Parsed by `cmeta/utils/cli.py::parse_cmd`. Full rules:

**Booleans**
- `--flag` → **True** (bare presence).
- `--flag-` → **False** (trailing dash — handy when you want to explicitly
  override a default `True`).
- `--no-flag` → **False** (alternative form).
- `--flag=no` / `--flag=yes` → a **boolean** when the command annotates the
  parameter `bool` (`sort: bool = False` in its signature, which `--help` shows):
  `yes`/`no`, `true`/`false`, `on`/`off`, `1`/`0`, any case. Any other word is
  an error naming the parameter and the command. The engine's own control flags
  (`--quiet`, `--verbose`, `--json`, ...) read the same words. A parameter
  without the annotation gets the text as it is (`"false"` is a true string).
  `CMETA_CLI_TYPES=off` keeps every word text, as before cMeta 0.37, and so does
  `cli_types: false` in a category's `_cmeta`; only the command line is read,
  never the Python API.
- A category can **describe** the sensitive parameters of a command in its
  `_cmeta` and the engine converts and checks them: a type (`bool`, `int`,
  `float`, `str`), allowed `values`, a `min` and a `max`. Nothing else is
  checked; describe what matters, when it matters.

  ```yaml
  cli_params:
    show:                      # the command
      limit: int               # --limit=10 arrives as 10, --limit=ten is an error
      mode:
        values: [fast, full]   # --mode=auto is an error
      ratio:
        type: float
        min: 0
        max: 1
  ```

**Strings and ints**
- `--key=value`, with the `=`: `--key value` is the flag `--key` (True)
  followed by the positional `value` — there is no separate-value form.
- Repeated `--key=v1 --key=v2` → **last value wins**. For real lists, use:
- `--key,=v1,v2,v3` → list `[v1, v2, v3]`. Trailing comma on the *key*
  signals CSV split. `--key,=` alone → `[]`.
- `--key+=value` → appends one whole item to a list: `--key+="a, b; c"
  --key+=d` → `['a, b; c', 'd']`. Nothing in a value is split, so an item may
  hold commas, `;` and spaces (aliases and paths do). A value the key got
  before without `+` becomes the first item: `--key=a --key+=b` → `['a', 'b']`;
  `--key=value` alone stays a value, as always (cMeta 0.45.3). Quote each value
  for the shell: double quotes work the same in bash, zsh, cmd and PowerShell.
- A parameter that a category (`cli_params` of a command in its `_cmeta`) or a
  task (`cli_params` in its `_desc`) describes with `type: list` gets a list
  from one plain value too: `--key=value` → `['value']`, never split.
- A `+` at the END of a key builds a list; a `+` in FRONT of the name of an
  environment variable adds to that variable. `--env.+PATH=<dir>` puts `<dir>`
  in front of the system's `PATH` for the commands a task, a tool or a program
  runs (any variable: `+LD_LIBRARY_PATH`, `+DYLD_LIBRARY_PATH`, ...), and
  `--env.+PATH+=<dir1> --env.+PATH+=<dir2>` adds several, each whole.
  `--env.PATH+=<dir>` does not add: it is the list `['<dir>']`, so `PATH`
  becomes `<dir>` alone for that run.
- Shells: `+` and `=` need no quotes in cmd, PowerShell, bash, zsh, sh or fish;
  `;` does in PowerShell and in the Unix shells (it ends a command there), not
  in cmd. Windows PowerShell splits a word that starts with ONE dash and holds a
  dot when it passes it to a program (`-env.PATH=x` arrives as `-env` and
  `.PATH=x`): write nested keys with two dashes (`--env.PATH=x`).

**Nested keys** (dot notation)
- `--parent.child=value` → `{'parent': {'child': 'value'}}`.
- Multiple `--k.a=1 --k.b=2 --k.c.d=3` merge into `{'k': {'a':'1','b':'2','c':{'d':'3'}}}`.

**Positional tokens** — anything not consumed as a flag becomes `arg1`, `arg2`,
... in order. First two are conventionally `<category>` and `<command>`. A
negative number (`-5`, `-1.5`) is a positional token too, not a flag
(`--delta=-5` is a value, as always).

**Hyphen / underscore equivalence** — `--log-level` == `--log_level`.

**Bare `key=value`** (no leading dashes) is treated the same as `--key=value`
when the part before the first `=` looks like a key: a letter or `_`, then
letters, digits, `_`, `.`, `,` or `-` (`name=v`, `a.b=v`, `tags,=a,b`). The
value may hold anything (`path=C:\x\y`, `url=https://x/f?id=42`). Any other
token with an `=` — a command such as `"echo a=b"`, a URL with a query string,
an expression — is one positional token, kept as it is.

**`--` separator** — everything after a lone `--` reaches the command
untouched, as the list `unparsed`, for the commands that pass words on to a
program of their own (in cmeta-aops: `cx task run cmd -- echo a=b`,
`cx tool run <tool> -- --its-own-flag`, `cxt run-ai -- <harness flags>`, or its short form `cxai -- <harness flags>`). A
command that does not read it stops with `"<category> <command>" takes no
arguments after "--"`.

**`@file` inclusion (YAML or JSON)** — replace a bunch of `--k=v` flags with a
single reusable file:

```bash
cx category add @create-args.yaml       # reads YAML/JSON and merges as flags
cx experiment run e1 @run-config.json   # same, JSON
cx <cat> <cmd> @@one-shot.yaml          # `@@` deletes the file after reading
```

The included file is **deep-merged** into the parsed params. Format is
auto-detected from extension (`.yaml`, `.yml`, `.json`). Example `run-config.json`:

```json
{
  "meta": {"description": "pilot run", "hw": {"gpu": "A100"}},
  "verbose": true,
  "ctx": {"agent": {"session": "sess-42"}}
}
```

You can mix `@file` inclusions with regular flags — flags to the right override
values from the file(s) to the left. On Windows, quote paths containing
backslashes so `shlex.split` doesn't mangle them: `@"C:\path\to\file.yaml"`.

Only a **whole argument** is read as a file. In `--desc=@keys.yaml` the value is
the text `@keys.yaml`, and the parameters that take keys - `meta` (add, update,
get, set, repo get) and `desc` (add, update, get) - refuse a text with a hint.
Put the keys under their parameter in the file instead:

```bash
cx <category> update <alias> @desc.yaml   # desc.yaml holds:  desc: {owner: me, notes: [first]}
```

**Triple dashes rejected** — `---bogus` returns an error.

### 3.6 A few useful combinations

```bash
cx <category> <command> ... --debug              # print full dispatch trace + fail fast
cx <category> <command> ... -v --con             # noisy output for troubleshooting
cx <category> <command> ... --repro              # capture inputs/outputs for later replay
cx <category> <command> ... -j --jf=out.json     # machine-readable result to stdout + file
cx --reindex                                     # rebuild the fast index
cx <category> reindex <artifact>                 # refresh one artifact's index record from its folder
cx --home=D:\work\cmeta-home <category> <cmd>    # one-shot alternative CMETA_HOME
```

---

## 4. Built-in categories (plugins)

All shipped in `cmeta/internal-repo/` and available immediately after install.

| Category | What it manages / provides |
|----------|----------------------------|
| **category** | The category system itself — `add`, `find`, `ls`, `rm`, `mv`. |
| **repo** | Content repositories — `get`, `clone`, `pull`, `checkout`, `status`, `zip`/`unzip`, `plug`/`unplug`, `space`, `list`. |
| **config** | Named configuration artifacts — `get`, `set`, `unset`, `read`, `show`. |
| **utils** | Helper commands — UID/UUID, JSON⇄YAML, clipboard helpers, native messaging hosts. |
| **app** | Runnable applications. Ships the `cserver` local web app. |
| **script** | Portable shell / Python scripts. |
| **asset** | Data / model / file assets. |
| **cache** | Content-addressed cache entries — `show`, `clean`, `delete`. |
| **experiment**, **result**, **research**, **report** | Records for collaborative & reproducible research. |
| **journal**, **note**, **log** | Chronological entries, notes, structured logs. |
| **docs**, **website** | Documentation artifacts and website builds. |
| **work** | Work items / tasks. |
| **tests** | Test artifacts — group and manage test cases as cMeta artifacts. |

Every category inherits the standard base commands: `find`, `list`, `read`,
`create`, `update`, `delete`, `move`, `copy`, `info`, `tags`, `get`, `set`,
`index`, `test`. Categories add their own commands on top (e.g. `repo get`,
`app run`).

### Native messaging hosts for cMeta add-ons

An add-on artifact can declare `native-host.json` with its Mozilla host name,
allowed extension IDs, a Python `entry` inside the artifact, and optional
non-interactive `checks`. Its entry exports `dispatch(request, cm)` and returns
a JSON-serializable dictionary. For example:

```json
{
  "name": "example_cmeta_host",
  "description": "Example cMeta add-on",
  "entry": "bridge/host.py",
  "allowed_extensions": ["example@example.org"],
  "checks": [{"command": "ping"}]
}
```

Use the artifact's UID-only `<category-UID>::<artifact-UID>` reference so a
rename does not break registration:

```bash
cx --print-home
cx utils native-host-install <category-UID>::<artifact-UID> --apply
cx utils native-host-check <category-UID>::<artifact-UID>
```

The per-user launcher calls `cx utils native-host-run` using that reference.
Each request uses the cMeta home active in the desktop session and resolves
the artifact from its repository anew. No Python executable or repository path
is saved in the launcher. Mozilla still requires an absolute manifest path;
cMeta keeps that manifest in per-user application data. Keep `cx` or `cmeta` on the
desktop session's PATH and ensure its active home contains the artifact.
`native-host-check` sends the declared requests without opening an AI session.

---

## 5. Working with artifacts

### 5.1 Find and inspect

```bash
cx <category> find <alias-or-uid>              # returns matches from the index
cx <category> ls                               # list all artifacts of a category
cx <category> ls --tags=demo,gpu               # AND-match on tags
cx <category> info <alias>                     # show path + {{{cRef}}}, copied to clipboard (--cref: cRef=...)
cx . info                                      # auto-detect artifact in current dir
cx <category> read <alias>                     # parse and print _cmeta.yaml
```

### 5.2 Create, update, tag, delete

```bash
cx <category> add <alias> --yaml               # create with _cmeta.yaml
cx <category> add <repo>:<alias> --tags=t1,t2  # create in a specific repo
cx <category> add <alias> -dt                  # today's date in front: 20261105.<alias> (--dt=20261001: that date)
cx <category> get <alias> -dt                  # read 20261105.<alias>, or make it: one name whether it exists or not
cx <category> update <alias> --meta.description="..."   # merge metadata
cx <category> add <alias> -ai                  # ask which AI contexts it uses (ai_uses in its _desc.yaml)
cx <category> add <alias> -ai=cmeta,mine       # by their aliases, no question; update appends the same way
cx <category> update <alias> -ai               # what it uses first ("-1": chosen = removed), then what it may add
cx <category> update <alias> -ai=-mine         # "-" in front removes
cx <category> update <alias> --connect=<name>  # connect both ways: each _desc.yaml names the other (full cRefs)
cx <category> update <alias> --ct=<name>       # --connect-to: this artifact only
cx <category> update <alias> --connect=-<name> # disconnect both ways (--ct=-<name>: this side only)
cx <category> update <alias> --connect="<cRef>;<cRef>"   # several at once: ";" between cRefs
cx <category> update <alias> --connect         # ask: its connections ("-N" disconnects), then names to add
cx <category> update <alias> --desc.ck.owner=me   # merge any key into _desc.yaml (several: @file.yaml holding desc:)
cx utils ai_context                            # the declared AI contexts (alias, cRef, title); --names=a,b resolves names
cx utils find_by_cid "*::*" --match.template.ai_uses.alias=*   # the same by the index search: "*" = any value (the key exists)
cx <category> tags <alias> --add=t1,t2 --remove=t3
cx <category> mv <old> <new>                   # move within/between repos
cx <category> migrate <old> [<repo>:]<new>     # rename, and keep the old alias working
cx <category> rm <alias>                       # delete (blocked if permanent: true)
```

Prefer YAML sidecars (`--yaml`) — they match the shipped artifacts and are
easy to read/edit by hand.

**Dated aliases: `-dt`.** Work items, notes and journal entries are named by their
date (`20261105.improve the dashboard`), so that they sort by it. `-dt` on `add`, `get`
and `set` of any category puts today's date in front of the alias (`--dt=20261001` a
given one; the date alone names an artifact given no alias) and adds nothing to an alias
that already starts with a date: a day, a month or a year, a day with a time, with dashes
or not (`20261105`, `2026-11-05`, `202611`, `2026`, `20261105-1430`), the unknown part
written with `x` (`2026xxxx`, `202604xx`, `198xxxxx`), a range by its first date
(`2020-2022`) - one rule, `cmeta.utils.names.date_in_alias`, also behind the date window
of `cx utils find_by_cid` and the dated order of the `/browse` page. A category whose
meta says `dated_aliases: true` (the engine's `work`, `note`, `journal`, `experiment`
and `research`) warns about a new alias without a date (`cMeta warning: ...` on stdout,
`warnings` in the answer, nothing under `-q`) and keeps the alias as typed: nothing is
added behind your back. `get <name> -dt` reads `20261105.<name>` or makes it - the same
name whether it exists or not. The repository a category's new artifacts go to when the
command names none is `<category>_create_repo` in the `default` config (the category's
alias with `_` for its dots):

```bash
cx config set default --meta.work_create_repo=my-repo --meta.my_notes_create_repo=my-repo
cx work add "improve the dashboard" -dt        # my-repo/work/20261105.improve the dashboard
cx work add "improve the dashboard"            # the same name as typed, with a warning
```

**Connections and the AI context are lists in `_desc.yaml`.** `-ai`, `--connect` and
`--connect-to` (`--ct`) take aliases, `category::alias` or full cRefs (`{{{cRef}}}` too) and
always write the full cRef; an entry is the same artifact by its UID, so a name given
twice, or an entry written before a rename, is never doubled. A name with `-` in front
removes - also one whose artifact is gone. A hand-written `_desc.yaml` keeps its text: only
the lines of the items that change are touched. A single value given with
`--desc.<key>=` for a list is appended to it, never put in its place.

**Hand-written YAML stays as written.** `update`, `tags`, `mv`/copy with a new UID and
the other commands that rewrite an existing `_cmeta.yaml` edit only the top-level keys
whose values changed — comments, blank lines, quoting, the order of the keys and the
line endings stay byte-identical elsewhere — and the result is read back and compared
with the intended meta before it replaces the file. A text that cannot be edited that
way (anchors, duplicate keys, a flow mapping at the top level) is dumped in full in a
style that keeps the order of the keys and never folds a long string. `index` adds only
what a hand-made file lacks (tags, a missing `artifact` or `category`), and a new file
from `add --yaml` is written in the same style with a fixed key order (identity, then
`tags`/`desc`/`note`, authors and copyright, timestamps, the engine's keys). `-v` on
`update` says whether the file was edited in place or rewritten.

**Renaming without breaking the old alias: `migrate`.** `mv` keeps the UID, so
`alias,UID` and UID references survive a rename, but a command that names the
artifact by its old alias alone (`cx task run <old>` in a script, a doc, a
scheduler) stops resolving. `migrate` moves the artifact the same way and leaves
a **stub** under the old alias:

- **The stub:** a new UID and two keys:
  - `migrated_to`, the new `alias,UID`;
  - `migrated_when`, the date and time of the migration (ISO 8601, UTC).
- **Commands that use an artifact** (`find`, `info`, `read`, `cx task run`, …)
  and look up the old alias alone get the artifact behind the stub. They print
  the notice `<category> "<old>" was migrated to "<new>,<UID>" …` once per
  process.
- **Commands that change artifacts** (`update`, `tags`, `mv`, `rm`) act on the
  stub itself. `cx <category> rm <old>` removes the stub once nobody uses the old
  alias.
- **Lookups with a UID** always return exactly what they name.
- **`list`** shows the stub as `<old>  -> <new>,<UID> (migrated)`.
- **`find <old> --follow_migrated=no`** returns the stub itself.

```bash
cx task migrate my-task my-project-task          # task/my-task becomes task/my-project-task
cx task run my-task                              # still runs it, with the notice
cx task migrate local:my-task shared:my-task-v2  # to another repository, under a new alias
```

A category alias is not migrated: the `category` category refuses to rename one,
so `migrate` stops before it leaves a stub.

**An artifact in use is not moved.** `mv` and `migrate` stop before anything changes
when a program uses the artifact's folder: its working directory is in it (a Far or
mc panel, a terminal, an AI session standing there) or it has a file of it open. On
Linux and macOS the programs are named (from `/proc`, or `lsof`); on Windows the
system refuses the rename, and every folder of a wildcard is tested before any is
moved. Leave the folder and run the command again. A folder is renamed on its own file
system and copied to another one, either completely or not at all. `--ignore_in_use`
moves it anyway on Linux and macOS (the program is then left in a folder that went
elsewhere); `cp` (a copy only reads the folder) is not stopped.

```bash
cx work mv my-work archive:                     # refused while a terminal stands in work/my-work:
# in use - nothing was moved:
#   my-work: bash (pid 4321) has its working directory in it
```

### 5.3 From Python

Anything you can do on the CLI you can do via `cm.access(...)`:

```python
from cmeta import CMeta
cm = CMeta()

r = cm.access({'category': 'repo', 'command': 'list'})
if cm.catch_error(r): raise RuntimeError(r['error'])
# See error-handling.md — `catch_error` skips soft "not found" errors (code 16)
# and raises at the point of failure when debugging is on.

# Fetch a config artifact:
r = cm.access({'category': 'config', 'command': 'get', 'arg1': 'default'})
config_cmeta = r['config_cmeta']

# Find using a UID for guaranteed resolution:
r = cm.access({'category': 'category,dd9ea50e7f76467f',
               'command': 'find',
               'arg1':    'repo,f4f792ab40c7498f'})
```

Every response is a dict; `return == 0` means success, anything else carries an
`error` string.

**The scope of a call.** A server's page, an API or an agent's key passes with every request what the
person it serves may see and do; the engine applies it to that call and to every call it makes, and
nothing is left behind when it returns:

```python
r = cm.access({'category': 'note', 'command': 'find', 'arg1': '*',
               'hide_repos': 'secrets,drafts',        # the artifacts of these repositories are not found, listed or read
               'clearance': 'general',               # nor those labelled above general (sensitivity: in a repository's
                                                     # _cmr.yaml, or in an artifact's own _cmeta; no label = public)
               'allow_repos': 'deals',               # read whatever its label: a grant above the clearance
               'write_repos': 'notes'})              # the only repository this call may write into ('none': no write)
```

The whole story for an organisation - labels, records, what a person gets, the rules of use - is in
[sensitivity.md](sensitivity.md). In short: the labels are the four of Microsoft 365 - `public`, `general`, `confidential`, `highly-confidential`
(`internal`, `private`, `conf`, `conf-high`, `restricted` are read as synonyms) - and `personal`, what belongs to
a person: above the four, read by a named grant (`allow_repos`) or by the clearance `personal` - the server
owner's, which reads everything on the server, every person's personal repositories included (give it to the owner
alone). A word that is no clearance is refused, never read as everything. A repository without a label is public: the
labels are an extra an organisation adds repository by repository, and nothing changes for the repositories that
carry none (a server sets `default_sensitivity` for the unlabelled ones it serves: `general` for the default marking
of Microsoft 365, `personal` to show none of them). Three things are ranked with `personal` without saying so: a
word that is no label (a typing mistake hides, never shows), a repository of secrets, and the machine's own `local`
repository - its logs, caches and config artifacts; the engine's `internal` repository is public (the categories
live there). An artifact raises its own label with `sensitivity:` in its `_cmeta` and never lowers it; a named
grant lifts a repository, never such an artifact. A label edited in `_cmr.yaml` counts at the next call.

What a scope holds, in one place:

| | |
|---|---|
| read | what is labelled at or below the `clearance`, plus `allow_repos`, minus `hide_repos` (which wins) |
| write | only into `write_repos` (`none`: nowhere), never into what the call does not read |
| a nested call | only narrows: a wider clearance, a grant or a lower default asked inside a cleared call count for nothing |
| a connection | a write on both sides (`--ct`: this side only); under a clearance written on the higher label's side only |
| move, copy | under a clearance never to a lower label (reclassifying down is done from a shell) |
| repositories | a call with a write scope manages none (`pull`, `create`, `unzip`, `unplug`, `delete`) |
| the machine's settings | a call into `config` made by the code that serves the request (no scope keys of its own) is not scoped; the request a server forwards for a person is |

The same keys are flags of every command (`cx note find '*' --clearance=general --write-repos=none`).
`cmeta.repos.scope_for(record, default_sensitivity='general')` turns a person's record - `{'clearance': 'general',
'repos': {'deals': 'read', 'notes': 'write', 'drafts': 'none'}}` - and the site's default label into those keys, and
`cx repo scope` with the same flags
(`cm.repos.scope_table(scope)` from Python) prints for every repository its label and whether such a call reads it
and writes into it - what a page of users shows per person:

```
REPOSITORY   SENSITIVITY              READ  WRITE
deals        confidential             yes   -      above the clearance, granted by name
drafts       general                  -     -      hidden by name
notes        general                  yes   yes    within the clearance
plans        highly-confidential      -     -      above the clearance
local        personal (this machine)  -     -      above the clearance
```

A server does its own bookkeeping inside a request - a model built once for every viewer, its state in `local` -
between `saved = cm.repos.suspend_scope()` and `cm.repos.pop_scope(saved)`, never around what the person asked for.
A shell on the machine passes none of the keys and sees what the machine holds: the scope is for the doors, the
machine's own access control is for the machine. And a scope is no sandbox: a door that lets a person write into a
repository that defines categories, tasks or pages lets that person run code - keep what people write through a door
in repositories of data.

### 5.4 `ctx` — thread state (and AI-agent context) through nested calls

Every `access()` call receives — or creates — a `ctx` dict. It's the
framework's shared context bus: the same object is passed down into every
nested `self.cm.access(...)` invocation, so any hook in the call tree can read
or annotate it.

**Framework-owned keys** (set/managed by `cmeta/core.py`; treat as read-only):

| Key | What it holds |
|-----|---------------|
| `origin` | Set once on the first call: `{'pwd': cwd, 'params': original_request, 'cli': {'caller','cmd'}, 'control': first_control_params}`. |
| `nested_call` | Depth counter — incremented on entry, decremented on exit. |
| `control` | Current call's control flags (`con`, `verbose`, `quiet`, `base`, `api`, `json`, ...). Swapped in per call and restored on exit. |
| `command` | Resolved command name (after alias resolution). |
| `category` | Category `cmeta_ref_parts` (`{artifact_alias, artifact_uid}`). |
| `category_artifact` | Full category artifact (`{path, cmeta, cmeta_ref_parts, ...}`). |
| `category_cmeta` | Category's own `_cmeta.yaml`. |
| `last_self_time` | Perf timing of the last call (seconds). |
| `repro` | Present when `--repro` is set. |

**Attach your own state under a namespaced key** — never touch the ones
above. Because ctx is shared across the whole call tree, you can pass
anything (session id, trace id, an AI-agent budget, tool-call breadcrumbs)
without threading extra args through every function:

CLI (nested `--ctx.<key>[.<child>]=<v>` flags parse into a dict):

```bash
cx experiment run e1 \
   --ctx.agent.session_id=sess-42 \
   --ctx.agent.trace_id=trace-abc \
   --ctx.agent.budget_tokens=20000 \
   --dump                         # writes post-call ctx to cmeta-ctx.json
```

Python:

```python
r = cm.access({
    'category': 'experiment', 'command': 'run', 'arg1': 'e1',
    'ctx': {'agent': {'session_id': 'sess-42', 'budget_tokens': 20000}},
})
```

Inside any category `api/v1.py` hook:

```python
def run_(self, ctx, arg1=None):
    agent = ctx.setdefault('agent', {})
    self.logger.info(f"agent session={agent.get('session_id')}")
    agent['budget_tokens'] = agent.get('budget_tokens', 0) - 100

    # Delegate — the same ctx is threaded down automatically.
    p = self._prepare_input_from_params({'ctx': ctx, 'arg1': arg1}, base=True)
    p['command'] = 'find'
    return self.cm.access(p)
```

Notes:
- ctx is **not deep-copied per call** (only the top level of `params` is), so
  hook edits are visible upstream. `copy.deepcopy` a subtree before passing it
  down if you want isolation.
- Put only JSON-serialisable data in ctx if you'll rely on `--dump` /
  `--repro` — file handles or model objects should live outside ctx.
- Great primitive for AI-agent orchestration: agents inject a session/trace
  namespace once at the top-level call and read/write it from any hook the
  framework subsequently invokes.

### 5.5 Working from the current directory (`cx .`)

When you are already inside a repo, you can use `.` in place of the category.
cMeta walks up from the current directory to detect the enclosing **repo**, then
the enclosing **category**, and — if you are inside an artifact — the **artifact**
itself, so you don't have to type any of them.

**Inside a category directory** (e.g. `<repo>/log/`), the category and repo are
inferred:

```bash
cd <repo>/log

cx . add xyz             # add a new artifact 'xyz' to this category/repo
cx . find                # list artifacts in this category/repo
cx . find --tags=demo    # ...pruned by tags
```

Tip: `find` is a good universal lister — unlike a bare `ls` it also prunes by
tags and other filters, so you can use it everywhere.

**Inside an artifact directory** (e.g. `<repo>/log/xyz/`), the artifact is the
target, so no category or artifact name is needed:

```bash
cd <repo>/log/xyz

cx . load                # print this artifact's meta
cx . update --meta.description="..."   # update this artifact
cx .                     # with no command, defaults to 'info'
```

You can still pass an explicit category after `.` to override detection
(`cx . <category> <command>`). The same detection is available from Python via
`cm.utils.common.detect_cid_in_the_current_directory(cm)`.

**`cx . info` — identify whatever you are standing in.** This is the everyday
"where am I?" command. It resolves the current directory and prints the
artifact path, the full **cRef**, and the alias/UID of the artifact, its
category and its repo:

```console
$ cd <repo>/category/config
$ cx . info
Artifact path: ...\cmeta\internal-repo\category\config

{{{category::config,cc6bfe174be847ed}}}

artifact_alias: config
artifact_uid:   cc6bfe174be847ed
category_alias: category
category_uid:   dd9ea50e7f76467f
repo_alias:     internal
repo_uid:       21f6ce28893e4de8
```

Useful flags:

| Flag | Effect |
|------|--------|
| *(default)* | Copies the reference `{{{<category>::<alias>,<UID>}}}` to the clipboard, ready to paste into a note, a memory or a message. |
| `--cref` | The full **cRef** instead, as `cRef=<category>,<UID>::<alias>,<UID>` (what `info` printed up to 0.38.9). |
| `--clip-` | Don't touch the clipboard (the boolean off-switch). |
| `--url` | Also print — and copy — a **cRef URL** pointing at the configured server, for sharing a link to the artifact. |
| `--name` | Copy the artifact **name** to the clipboard instead of the cRef. |
| `--jf=<file>` | Write the full result — including the artifact's complete `_cmeta` metadata — as JSON. |

`cx <category> info <alias>` does the same for an artifact you name explicitly,
without having to `cd` into it.

### 5.6 Generating UIDs (and other `utils` helpers)

When you create an artifact or a category by hand — `mkdir` plus a
`_cmeta.yaml`, rather than `cx <category> add` — you need a UID for the
`artifact:` field. Generate one with:

```bash
cx utils uid                 # -> 7dc971950cfe4eec  (also copied to the clipboard)
cx utils uid --clipboard-    # print only, don't touch the clipboard
cx utils uuid                # -> 7938f1d4-7187-4bed-baae-26b9345635c5 (UUID4)
```

`cx utils uid` prints a **16-hex-character** cMeta UID — the same format the
framework generates internally — and copies it to the clipboard by default, so
you can paste it straight into a `_cmeta.yaml`. Suppress that with the boolean
off-switch `--clipboard-`. For scripts, take it from the return dict:

```bash
cx utils uid --clipboard- --jf=uid.json     # {"return": 0, "uid": "29576481b25846ba"}
```

From Python the underlying helper is `cm.utils.names.generate_cmeta_uid()`.

Remember to register a hand-made artifact afterwards so it enters the index:
`cx <category> index <repo>:<artifact>`, or `cx <category> reindex <artifact>`,
which also refreshes an artifact the index knows already (see §11).

Two neighbours of these generators exist for credentials. `cx utils api_key`
prints random keys from `secrets.token_urlsafe` together with the
`cx config set ... --meta.api_keys,=` line to paste, one per device if you pass a
count (`cx utils api_key 3`); `--nbytes=` changes the length and `--bare` prints
the keys alone. And `cx utils hash_password` turns a password into the SHA-256
digest a config expects — so the plain text never
reaches disk. With no argument it asks without echoing, asks again to catch a
typo, and prints the `cx config set ...` line to paste; `--bare` prints the
digest alone. Its first use is the `cserver` shared password (§8.2.1).

### 5.7 Searching across categories (`cx utils find_by_cid`)

`cx <category> find <alias>` searches **one** category. When you don't know
which category something is in — or want to sweep several at once —
`cx utils find_by_cid` searches by a full **cRef** and accepts wildcards on
both halves:

```bash
cx utils find_by_cid "<category>::<artifact>"
```

```bash
# Just a name — the category defaults to '*', so this searches everywhere
cx utils find_by_cid "config"

# Any artifact whose name contains 'server', in any category
cx utils find_by_cid "*::*server*"

# Every artifact of every category whose name starts with 'cserver'
cx utils find_by_cid "cserver*::*"

# Narrow by tags as well
cx utils find_by_cid "*::*" --tags=demo,gpu
```

It prints the path of each match (and returns them in `artifacts`). If you omit
`::`, cMeta prepends `*::` for you — so a bare name is a global search. Omitting
the argument entirely searches for `*`.

`cx utils cref` is the same command under the name of what it takes — a cRef, as
`cx info` prints it (`{{{<category>::<alias>,<UID>}}}` is accepted as it is). A
path inside the artifact may follow the cRef, with or without the braces — the
way memories, records and docs name a place (§6.1); `\` works as well as `/`.
The answer is then that file or folder (`path`, and `paths` with one per
artifact that has it):

```bash
cx utils cref "cserver.browse"
cx utils cref "{{{category::cserver.browse,<UID>}}}"
cx utils cref "{{{category::cserver.browse,<UID>}}}/files/js/move.js"
cx utils cref "category::cserver.browse/README.md"
```

`cref` is exact: the path must exist as written (in each artifact a wildcard
finds; those without it are left out of the answer), `..` and another drive are
refused, and so is any text around the cRef. `cx utils smart_cref`
(`smart_find_by_cid`) is the lenient one: it finds a cRef inside a line of
text, takes the longest existing part of the path after it, and returns a path
of the file system as it is.

This is the tool for finding **related artifacts across categories** — the same
alias or tag used by a task, a tool and a result, for instance — which the
per-category `find` cannot express.

| Flag | Effect |
|------|--------|
| `--tags=<t1,t2>` | Filter matches by tags. |
| `--skip_non_indexed` | Skip `no_index` categories (see §12.2) — much faster when some categories are scanned rather than indexed. |
| `--web` | Accept a web-style `cmeta:///?<encoded-cid>` input and URL-decode it. |
| `--ask` | Prompt for the CID interactively. |
| `--far` | Open the first match in the FAR file manager (Windows). |

`cx utils smart_find_by_cid` (alias `smart_cref`) is the wrapped-CID variant, for pasting a cRef that
is embedded in surrounding text.

Other frequently used `utils` commands (full list: `cx utils --help`):

| Command | What it does |
|---------|--------------|
| `cx utils uid` / `uuid` | Generate a 16-hex cMeta UID / a UUID4. |
| `cx utils yaml2json <file>` / `json2yaml` | Convert between YAML and JSON. |
| `cx utils pickle2json <file>` (`pkl2json`) / `json2pickle` | Convert between pickle and JSON — handy for inspecting `index/*.pkl`. |
| `cx utils find_by_cid <cid>` (`cref`) / `smart_find_by_cid` (`smart_cref`) | Find artifacts by an exact cRef, with an optional `/<path>` inside / by a cRef inside text. |
| `cx utils artifacts` | Analyse all artifacts across all categories. |
| `cx utils copy_text_to_clipboard` / `copy_date_to_clipboard` | Clipboard helpers. |
| `cx utils utf8sig_to_utf8 <file>` | Strip a UTF-8 BOM. |
| `cx utils convert_old_entries <path>` | Convert legacy CK/CM/CMX entries. |

Note that `utils` sets `skip_base_category_commands: true` — it provides
helpers only and has no `find`/`create`/`delete` of its own.

---

## 6. Resolving categories & artifacts (alias / UID / `alias,UID`)

Every category and artifact has:
- an **alias** — human-friendly name (e.g. `repo`)
- a **UID** — stable 16-hex-char identifier (e.g. `f4f792ab40c7498f`)

You may pass any of these three forms wherever a category or artifact reference
is expected:

| Form | Example | Notes |
|------|---------|-------|
| alias | `repo` | Human-friendly, may break on rename. |
| UID | `f4f792ab40c7498f` | Always resolves, not readable. |
| `alias,UID` | `repo,f4f792ab40c7498f` | **Best.** The **UID is authoritative**; the alias is advisory. Rename-safe. |

Additional forms:
- Cross-repo reference: `<repo>:<name>`, e.g. `cmeta-aops:my-script`.
- Full cMeta ref (`cRef`): `<category>::<artifact>`, e.g.
  `category,dd9ea50e7f76467f::repo,f4f792ab40c7498f`.

An alias may hold commas and spaces (`Kim Doe, joined Example Co, 20260922`).
A name is read by its **last** comma: the part after it is the UID only when it
is a valid UID, otherwise the whole name is the alias - so
`demo.person::Kim Doe, joined Example Co, 20260922` names the alias, and
`...20260922,5ca1ab1e5ca1ab1e` the same artifact by its UID. One alias is refused
for that reason: one whose last comma is followed by a UID (`notes,0123456789abcdef`
would always read as the alias `notes` and that UID). Code reads a name with
`cmeta.utils.names.split_cmeta_name` (or `parse_cmeta_name` / `parse_cmeta_ref`),
never by splitting it at a comma of its own. A list of plain names is separated by
commas and a list that holds cRefs by `;` (`--connect`, `ai_uses`), so an alias
with commas goes into such a list as a cRef, which keeps its commas:
`--connect="demo.person::Kim Doe, joined Example Co, 20260922"`.

Because `alias,UID` resolution only looks at the UID, references written in
that form remain valid even if the alias is later renamed (a bare old alias
keeps working only when the rename was a `migrate`, §5.2). This is what makes
cMeta references **semantically portable** across projects, forks and time —
recommended for anything you share, publish, or automate against.

### 6.1 A location inside an artifact, in text

In a README, a note, an agent's memory or any text that travels between
machines, write a file or folder inside an artifact as the reference followed
by the relative path, not as one machine's absolute path:

```
{{{<category>::<artifact alias>,<artifact UID>}}}/<relative path, forward slashes>

{{{example.project::cMeta,1a2b3c4d5e6f7a8b}}}/cmeta/docs/using-cmeta.md
{{{repo::my-repo,2b3c4d5e6f7a8b9c}}}/work           # a repository root, or a folder of it that is no artifact
```

The braces stand for the artifact's folder on whichever machine reads the
text: `cx utils cref "{{{<cRef>}}}/<path>"` prints the full path there (the
path must exist; `cx utils cref <cRef>` alone, the folder), and a viewer can
turn them into links. Keep the artifact's `alias,UID` (a rename
keeps the UID). A path outside cMeta stays a full path that names its machine.
Do not use the form inside a templated value of a `_desc.yaml` (`cmd`, `env`,
...): the engine's own `{{ }}` expansion would read `{{{x}}}` as a key `{x`.

---

## 7. cMeta repositories

### 7.1 What a cMeta repo is

A **cMeta repository** is a directory that:

1. Has an `_cmr.yaml` (or `_cmr.json`) at its root — the *repo descriptor*.
2. Contains artifacts under `<repo>/<category>/<artifact>/`, each with its own
   `_cmeta.yaml`.

### 7.2 The three tiers you always have

Every cMeta install starts with three tiers of repositories, indexed together
under a single `<CMETA_HOME>`:

| Tier | Path | Editable? | Purpose |
|------|------|-----------|---------|
| **1. Internal (shipped)** | `<pkg>/cmeta/internal-repo/` (package data) — override with `CMETA_INTERNAL_REPO_PATH` | Read-only (part of the pip package) | Foundational categories: `category`, `repo`, `config`, `utils`, `app`, `cache`, `experiment`, `note`, `journal`, `log`, ... See the built-in-plugins table in §4. |
| **2. Default local scratch** | `<CMETA_HOME>/repos/local/` — created on first launch | Yes | A ready-to-use scratch pad. Anything you create with `cx <cat> add <alias>` (no `<repo>:` prefix) lands here. Safe to delete the whole `<CMETA_HOME>` to start from scratch. |
| **3. User repos** | Wherever you pull/init them — registered in `<CMETA_HOME>/repos.json` | Yes | Repos you `cx repo get`, `init`, `plug` from git/zip/`cmeta://` — plus any local folder you register. See §7.5. |

`repos.json` is an **ordered map**; the framework reads it top-to-bottom, so
the built-in local repo is checked first when resolving refs (and the internal
repo is always present as tier 1).

### 7.3 Where things live under `<CMETA_HOME>`

```
<CMETA_HOME>/
├── repos.json                # registry (ordered map path → {'meta': {...}})
├── repos/
│   └── local/                # the default local scratch repo (tier 2)
│       └── _cmr.yaml
│   └── <alias>/              # each `cx repo get` / `init` lands here by default
│       └── _cmr.yaml
└── index/
    └── <category>.pkl        # fast per-category index (rebuild with cx --reindex)
```

### 7.4 Picking `<CMETA_HOME>` (env vars + per-project collections)

`<CMETA_HOME>` is resolved by `cmeta/config.py::home_from_env()` in
this order (first match wins):

1. `$CMETA_HOME` env var (or `--home=<path>` on the CLI, or `home=` in Python).
2. `$VIRTUAL_ENV/CMETA` — auto-lives inside your active venv.
3. `$CONDA_PREFIX/CMETA` — auto-lives inside your active conda env.
4. `$CMETA_HOME2` env var (secondary fallback, useful for team-wide defaults).
5. `~/CMETA` — your user home.

`cx --version` names the rule that applied (`cMeta home chosen by: …`, the line
after the home path; `config.home_choice(home)` in Python), and the command that
sets up a new home says where it is and what chose it, once, in one line on the
standard output (`cMeta info: a new cMeta home is set up in …`). So a script
never has to assume `~/CMETA` - and must not: ask `cx --print-home` for the home
(one line, the absolute path; `config.home_path()` in Python) and
`cx repo find <alias>` for the folder of a repository.

> **Installing `cx` globally does not give you a global home.** Rule 2 reads an
> environment variable, not the location of the `cx` you invoked — so a `cx`
> installed as a standalone command (`uv tool install cmeta`, see
> [installation.md](installation.md)) still resolves `<CMETA_HOME>` to
> `$VIRTUAL_ENV/CMETA` whenever it runs in a shell with a project venv
> activated. Export `CMETA_HOME` if you want one home regardless, or
> `CMETA_HOME2` if an activated venv should still be allowed to win.

Because each `<CMETA_HOME>` has its own `repos.json`, its own local scratch
repo, and its own index, you can maintain **multiple independent collections
of repos** and switch between them just by changing an env var. Typical setups:

```bash
# Per-project collection (Bash / zsh):
export CMETA_HOME=/data/projects/proj-a/cmeta
cx repo list       # sees only proj-a repos

export CMETA_HOME=/data/projects/proj-b/cmeta
cx repo list       # sees only proj-b repos

# One-shot override (no export):
cx --home=D:\work\clientX <category> <command>

# Windows batch:
set CMETA_HOME=D:\my-cmeta-home
uv run cx repo list
```

Related env vars:

| Env var | Purpose |
|---------|---------|
| `CMETA_HOME` | Primary override. Any string path. |
| `CMETA_HOME2` | Secondary fallback used only if none of `CMETA_HOME`/`VIRTUAL_ENV`/`CONDA_PREFIX` are set. |
| `CMETA_INTERNAL_REPO_PATH` | Override tier 1 — point the internal repo at a different path (used to hack on the shipped categories). |
| `VIRTUAL_ENV`, `CONDA_PREFIX` | If set (and `CMETA_HOME` isn't), `<CMETA_HOME>` becomes `<venv>/CMETA` — a nice way to keep repo state co-located with a Python env. |

Deleting a `<CMETA_HOME>` directory is safe — cMeta will recreate the shell
(default local repo, registry, index) on next launch. Only your custom
artifacts inside `<CMETA_HOME>/repos/` would be lost; external user repos
registered via `cx repo plug` live wherever you told them to and are not
affected.

### 7.5 Registered repos on disk

Registered repos live in **two places**:

- `<CMETA_HOME>/repos.json` — the registry (an ordered map of
  `path → {"meta": {"method": "...", "subdir": "...", "registered": "<alias>,<UID>", ...}}`;
  `registered` is the name the folder was registered with, see §7.9).
- `<CMETA_HOME>/repos/<alias>/` — the default drop location when cMeta itself
  clones or extracts a repo. You can put a repo anywhere else and register it
  via `--path=` (see §7.6, `plug`).

Adding, removing or updating repos triggers an index refresh automatically. If
you changed things outside cMeta, see §10.

### 7.6 `_cmr.yaml` — the repo descriptor

Every repo has an `_cmr.yaml` at its root. Example from
`cmeta/internal-repo/_cmr.yaml`:

```yaml
artifact:  internal,21f6ce28893e4de8       # repo alias + stable UID
category:  repo,f4f792ab40c7498f           # always the "repo" category
authors:   "[Grigori Fursin](https://cKnowledge.org/gfursin)"
copyright: "..."
permanent: true                            # cx repo delete refuses this repo
version:   0.29.0
```

Fields worth knowing:

| Field | Purpose |
|-------|---------|
| `artifact` | Repo identity — `<alias>,<UID>`. Generated for you if you omit it on `cx repo add`. A machine that has registered the repository keeps the name it registered (§7.9). |
| `category` | Always `repo,f4f792ab40c7498f` (repos are themselves artifacts of the `repo` category). |
| `permanent: true` | Refuse `cx repo delete` (used for shipped/foundational repos). |
| `subdir` | Optional — if set, only that subdirectory of the repo is scanned for artifacts. Handy when a git repo carries mixed content. |
| `method` | Set at registration time — `git`, `zip`, `local`, `local_zip`. Tells the framework how the repo was obtained. |
| `keep: true` | Keep the descriptor and registration on `--reindex` even if the path is temporarily missing (useful for USB / network drives). |
| `version`, `authors`, `copyright` | Provenance of the repository itself. |
| `artifact_defaults` | `authors`, `copyright` and `generator` stamped on each new artifact of this repository (see below). |

Everything else you'd want to attach to the repo (tags, description, ...) is
just extra YAML keys — they are preserved and returned by `cx repo find`.

**Who made an artifact, and how.** A new artifact's `_cmeta` records `authors`, `copyright` and a
`generator` object - how it was made. Keys given explicitly (`--meta.authors=...`) are kept; missing
ones are filled like this:

| Key | Taken from, in order |
|-----|----------------------|
| `authors` | `CMETA_AUTHORS`, then `artifact_defaults.authors` - the person at work comes first |
| `copyright` | `artifact_defaults.copyright`, then `CMETA_COPYRIGHT` - the repository decides |
| `generator` | `CMETA_GENERATOR`, then `artifact_defaults.generator`; `by` defaults to the authors |

```yaml
# _cmr.yaml
artifact_defaults:
  authors: Jane Doe
  copyright: Copyright (C) 2026 Example Org. All rights reserved.
  generator:
    method: manual        # what a plain `cx ... add` from a terminal records
```

`CMETA_GENERATOR` holds a JSON object that a task, a script or an AI-agent launcher sets for the
commands it runs, for example
`{"method": "task", "task": "<alias>,<UID>", "run": "<log reference>", "agent": "<agent and version>",
"model": "<model>", "effort": "<effort>"}`; a single word is read as `{"method": "<word>"}`. Suggested
methods: `manual` (written by hand), `agent` (an interactive AI-agent session), `task` (a cMeta task
run), `script` (a generator script), `unrecorded` (made before provenance was kept). When
`CMETA_GENERATOR` is set during `cx ... update`, the artifact also gets `last_generator` with the date,
so a regeneration stays visible next to how the artifact was created. Record only what is known: leave
a field out rather than guess it.

### 7.7 Getting a repo (pull existing)

```bash
# From the default cTuning zip mirror (short-hand):
cx repo get cmeta://<name>                        # latest
cx repo get cmeta://<name> --checkout=<tag>       # specific tag/version

# By git URL (method auto-detected as "git"):
cx repo get <alias> --url=https://github.com/<org>/<repo>
cx repo get <alias> --url=git@github.com:<org>/<repo>.git --checkout=main

# By zip URL (auto-detected from .zip suffix, method = "zip"):
cx repo get <alias> --url=https://example.com/<name>.zip

# By local zip file:
cx repo unzip <path-to-zip>            # method = "local_zip"

# Short-hand for cTuning-hosted git repos:
cx repo get <name>                     # -> https://github.com/ctuninglabs/<name>
cx repo get <org>@<name>               # -> https://github.com/<org>/<name>
```

**An archive is checked whole before anything is written.** An archive somebody
else made (`cx repo unzip`, `--zip_file`, a `.zip` by URL) is refused - nothing of
it is unpacked - when a member would land outside the folder (`..`, a full path, a
drive, on Windows a backslash or a colon inside a name), when two members go to
one file or to names that differ in capitals alone, and when it declares more
than 16 GB to unpack (`CMETA_UNZIP_MAX_GB=<n>` changes the bound, `0` lifts it). A
member that is a link or a device is not made; the answer names it in `skipped`.

**Shallow clones (`--depth`).** `--depth=N` clones only the last N commits, with no older
history. Use it for large repositories, and for any repository whose old history should not
land on your disk (a secret that was committed and later removed stays in the history).

```bash
cx repo get <alias> --url=<git-url> --depth=1                     # the default branch, one commit
cx repo get <alias> --url=<git-url> --depth=1 --checkout=<branch> # a branch or a tag, cloned directly
cx repo get <alias> --url=<git-url> --depth=1 --checkout=<sha>    # a commit: use its full SHA
cx repo checkout <alias> <other-branch>   # a shallow clone fetches a missing ref first
cx repo pull <alias>                      # new commits only; the clone stays shallow
```

The same flag works for `cx repo clone`. `pull` does not pass `--depth` on to `git pull`: a plain pull
already keeps a shallow clone shallow, while `git pull --depth` would cut the history under your
local commits, and git then refuses to merge them.

**A clone with a git identity of its own (`--identity`).** A person with several GitHub accounts, or a
colleague who clones a company's repositories with their own key, gives the clone its identity once:

```bash
cx repo pull <git-url> --identity=git-work                              # the alias of a secret of kind git or ssh (cx secret)
cx repo pull <git-url> --identity=my-vault::ssh-work/2026/id_ed25519    # a key file kept inside an artifact
cx repo pull <git-url> --identity=~/.ssh/id_ed25519_work                # a key file
cx repo pull <alias> --identity=git-work                                # an existing clone: applied before the pull
cx repo status <alias>                                                  # prints the identity
```

The clone runs with that key (`GIT_SSH_COMMAND`), and the settings are written into the clone's own git
configuration (`git config --local`: `core.sshCommand` with `IdentitiesOnly`, and for a git secret also
`user.name`, `user.email` and the signing keys), so every later pull, fetch, push and commit in that clone -
by cx or by you - uses the identity without being told again. The identity's name is kept in the
repository's registration of this machine (`repos.json`), never in the shared `_cmr.yaml`; nothing of a
key's content is printed or stored. A wrong identity is refused before anything is cloned, and so is an
identity given to a pull of every repository or to a pattern that matches several. The secret form needs
the `secret` category of cMeta AOps (`cx secret settings <alias>` shows the settings it gives).

**A repository of the Hugging Face Hub (`hf://`).** A cMeta repository kept as a dataset (or a model, a
space) of the Hub is pulled by the Hub's API, with nothing but the standard library: no git, no git-lfs,
no `hf` CLI, no package. The files of the revision are fetched in parallel, each checked against the
digest the Hub names; the folder is `repos/hf-<owner>@<name>`, and `.cmeta-hf.json` in it records what
was fetched, so that the next pull takes the changes alone (what the repository dropped is removed, what
was added locally stays):

```bash
cx repo pull hf://ctuning/cmeta-repo-ck-legacy-program-output           # a dataset of the Hub (the default kind)
cx repo pull hf://models/<owner>/<name>@<branch or tag>                   # a model, at a revision
cx repo pull https://huggingface.co/datasets/<owner>/<name>/tree/dev      # the page's address works too
cx repo pull <alias>                                                     # later: the changes alone
cx repo status <alias>                                                   # the repository, revision, commit, when it was synced
```

A public repository needs no token. A private or gated one takes the token of the machine (`HF_TOKEN`,
or the file `hf auth login` writes), or - better - an identity of its own with `--identity`, kept and
reused as for a git clone: the alias of a token secret (`cx secret`; its value is opened inside
`cx secret call` at the fetch and never returned or stored), `<category>::<artifact>/<token file>`, or
a token file. A repository of the Hub is pushed to with the `upload-to-hf` task of cMeta AOps.

```bash
cx repo pull hf://ctuning/cmeta-repo-ctuning-midatasets --identity=my-hf-token              # a token secret
cx repo pull hf://<owner>/<private> --identity=my-vault::hub-tokens/read.token              # a token file in an artifact
```

**A cMeta repo inside another project (`--subdir`).** A project that is not a cMeta repository can
carry one in a sub-folder, without touching the rest of its tree. The first time, `--subdir` writes
`subdir: <dir>` into a new `_cmr.yaml` at the project root, and artifacts then live in `<dir>/`:

```bash
cx repo get <org>@<project> --url=<git-url> --subdir=_cmr        # first time: writes _cmr.yaml
# commit _cmr.yaml and _cmr/ in the project - after that, everyone uses the plain command:
cx repo get <org>@<project> --url=<git-url>
```

Where things end up:
- Git clone / zip extract → `<CMETA_HOME>/repos/<alias>/` (unless you pass
  `--path=<other-dir>` or `--folder=<name>`).
- Registration entry appended to `<CMETA_HOME>/repos.json`.
- If `_cmr.yaml` is missing at the root it's created; if present it's read and
  augmented (UID generated when absent).

### 7.8 Creating a new local repo

Use when you're starting a fresh repo of your own artifacts (no upstream):

```bash
cx repo add <alias>              # alias for create (via global alias add→create)
cx repo create <alias>           # create <CMETA_HOME>/repos/<alias>/ with _cmr.yaml
cx repo init <alias>             # same, but errors if the repo already exists
```

Or point the new repo at any path you like:

```bash
cx repo add <alias> --path=<absolute-or-relative-path>
cx repo add <alias> --path=<path> --meta.description="research notes"
```

`init` is the "safe first-time" variant — it refuses to reuse an existing
folder that's already registered. `add`/`create` will happily attach to an
existing empty folder.

### 7.9 Attaching / detaching an existing directory

Already have a directory (git-cloned by hand, cloned by a colleague, sitting
on a shared drive)? Register it without moving files:

```bash
cx repo plug                     # register the current directory as a repo
cx repo plug <path>              # register the given directory
cx repo plug <alias> --path=<path>

# Detach without deleting the files:
cx repo unplug <alias>           # unregister a repo
cx repo unplug <path>            # ... by the path of its folder (also when the folder cannot be reached)
cx repo unplug                   # unregister repo detected in current directory
```

`plug` is `get_` with `--local --path=...`. `unplug` is `delete` with the
`--unplug` flag, which unregisters without touching the folder.

**A repository that cannot be reached stays registered.** When the index is built
and the folder of a registered repository is not there - a detached USB drive, a
network share that is down - or its `_cmr.yaml` cannot be read, the repository is
left out of the index, its line in `repos.json` is kept and marked
`unreachable: true`, and a notice names it. Nothing has to be plugged again: the
next index run of any kind (`cx --reindex`, a `pull` or `plug` of another
repository, `cx repo reindex <path>`) finds it back and indexes it. `cx repo unplug
<path>` forgets it for good. (Before 0.35.0 such a repository was dropped from
`repos.json` without a word.) `cx repo plug --keep` goes further for a removable
drive: it stores the descriptor, so the repository stays in the repository index
while the drive is away.

**A registered repository keeps its name.** A repository says its own name -
`artifact: <alias>,<UID>` in its `_cmr.yaml` - and that file is content of the
repository: whoever may push the repository writes it. The machine remembers the
name each folder was registered with (`registered` in its line of `repos.json`,
written by `plug`, `pull` and `get`; a home from before this rule gets it at its
first index run, which says so in one `cMeta info:` line). Every index run compares:

- **Another UID in the file** - the repository goes on under its registered name.
  One `cMeta warning:` line per run names the folder, the name it is registered
  with and the name the file says. Nothing is taken from a file that changed: not a
  UID that another repository has, not the UID of the home's own repository (it is
  the same in every home).
- **Another alias, the same UID** (a rename) - the repository is found by the new
  alias when no other repository has it, and one `cMeta info:` line says so. The
  scope of a call (§ [sensitivity.md](sensitivity.md)) still means it by the alias
  it was registered with: a `hide_repos` that names the old alias goes on hiding
  it, and an `allow_repos` or `write_repos` that names the new one grants nothing
  until the new name is registered.
- **A name that another repository has** - an alias stands for one repository, a
  UID names one repository. The repository that was registered with the name has
  it; the home's own repository (`local`) and the engine's internal one are known
  by their folders and come before every other one, whatever the order of
  `repos.json`. A folder whose UID another registered folder has is left out of the
  index; a repository whose alias another one has is called `repo-<its UID>` here.
  Both are said, and listed by `cx repo duplicates` with the folders that carry one
  artifact UID - never an error, whatever the setting `duplicate_uids`, and never
  moved by `--fix` or `--remove_identical`.

```bash
cx repo list                                  # a repository whose file does not say its name here has a note beside it
cx repo reindex <folder> --take_identity      # register the name its _cmr.yaml says now: says what changes, then asks
cx repo reindex <folder> --take_identity -f   # ... without a question (-q takes the default answer, which is no)
cx repo duplicates                            # the folders left out for their UID, the repositories under a stand-in alias
```

`--take_identity` is for one repository, refuses a name that another registered
repository has, and is refused under a scope. In JSON (`cx repo find -j`) such a
repository's record has `named`: `{"registered": ..., "file": ...}`. The label
(`sensitivity`) is another matter: it is the repository's own word, read from its
`_cmr.yaml` at every call - an index run that finds it LOWER than the index held
says so in one `cMeta warning:` line, once.

**Renaming a repository of your own.** Change the alias in `artifact:` of its
`_cmr.yaml` (the UID stays), then register the new name, in one step:

```bash
cx repo reindex <folder> --take_identity -f   # by its folder, or by an alias the index knows
```

Without that word a plain `cx repo reindex` - or any other run of the index -
finds the repository by the new alias and no longer by the old one, while the old
alias stays the name the repository is registered with: a scope of a call that
names it still means this repository, and another repository plugged under the old
alias is called `repo-<its UID>` until the name is free (`cx repo list` shows a
note beside each of the two, and the warning said at the newcomer's plug or index
run names the line above for the renamed one; then `cx repo reindex <newcomer>`
gives the newcomer the name). Everything else of an edited `_cmr.yaml` is taken as
ever, with no word to say: the label (`sensitivity`, read at every call), `subdir`,
a title, a description. An engine from before this rule does not know
`--take_identity` and refuses the command (`unexpected keyword argument`); there a
plain `cx repo reindex` takes the new name by itself - a script for both tries the
first line and, when it is refused, the plain one.

### 7.10 Everyday repo commands

```bash
cx repo list                     # list registered repos (unsorted, insertion order)
cx repo find <alias-or-uid>      # find a repo by alias/UID
cx repo status <alias>           # git status + remote URL for git-backed repos
cx repo pull <alias>             # git pull; also refreshes the index
cx repo pull                     # every git-backed repo, the same way (asks first; -q does not ask); one that
                                 # cannot be updated never stops the others - the command fails at the end, naming it
cx repo update <alias>           # same as pull
cx repo checkout <alias> <ref>   # git checkout branch/tag/commit
cx repo space <alias>            # disk usage for the repo
cx repo zip <alias>              # dump repo to cmr-<alias>-YYYYMMDD-HHMMSS.zip
cx repo unzip <path.zip>         # inverse of the above (see §6.3)
cx repo delete <alias>           # unregister AND delete files (unless permanent)
cx repo reindex <alias>          # read its _cmr.yaml and its artifacts again (--take_identity: §7.9)
cx repo duplicates               # one UID in two folders - artifacts, categories, repositories (§7.9, §11)
cx repo exchange <alias> --with=<folder>   # two copies of one repository give each other what each lacks (§7.12)
cx repo entries <alias>          # the list of what this copy held: every version of every file (§7.12)
```

`cx repo move` is intentionally **not supported** (renaming a repo would break
`alias,UID` references written elsewhere) — create a new repo, copy/move
artifacts, and delete the old one if truly needed.

### 7.11 Programmatic use

Everything above is available from Python too:

```python
r = cm.access({'category': 'repo', 'command': 'add',
               'arg1': 'my-notes',
               'path': '/data/my-notes'})

r = cm.access({'category': 'repo', 'command': 'get',
               'arg1': 'cmeta-aops',
               'url':  'https://github.com/ctuninglabs/cmeta-aops',
               'checkout': 'main'})

r = cm.access({'category': 'repo', 'command': 'list'})
```

### 7.12 Two copies of one repository, without git

A repository of notes, facts and descriptions can live in several folders - this machine, a drive that travels, a
folder of another machine that is mounted here - with no git between them:

```bash
cx repo exchange my-notes --with=E:/my-notes --dry_run     # what would move; nothing is written
cx repo exchange my-notes --with=E:/my-notes               # both directions
cx repo entries my-notes                                   # bring the list of this copy up to date
cx repo entries my-notes --check                           # what changed since, behind its back
```

Only two copies of ONE repository: the line `artifact:` of both `_cmr.yaml` names the same UID, and it is the one
that this home registered. The first copy is made with any program that copies a folder. **Make the first exchange right
after the copy, while both are the same**: from then on the lists of the two know what each side did. The report says
when an exchange is the first one of two copies: a file that differs by then is a conflict (of a dated file both versions
are kept), unless the lists prove - through a third copy - which version is newer.

| What the two sides hold | What the exchange does |
|---|---|
| a file that one side lacks | copies it there |
| a file with different bytes, and the lists prove that one version follows the other | takes the version that follows; the one of before goes into the keep |
| a file that both sides changed, or of which the lists do not prove who is newer | a **conflict**: said, and left as it is on both sides |
| the same, and it is a data file of a dated entry (`ck/<day>/`) | keeps **both versions**, on both sides (below) |
| a file that went on one side | says it and leaves the other side; `--take_removals` removes it there too, `--bring_back` copies it back |
| what is **not known as plain data** (below) | says it and leaves it; `--take_code` moves it, after a look at it |
| a link, a name that not every system holds (`aux.txt`, `a:b`, `x.`), names that differ in capitals alone, a file on one side and a folder on the other | refuses that path |
| two artifacts under one name, one UID in two folders, an artifact that was removed on one side and continued on the other | a conflict for the whole artifact |

`--one_way=to` or `--one_way=from` moves in one direction alone; `--only=<folder or pattern>` for some paths alone.
A run that was cut leaves both copies usable, and the same command goes on with it. A file that another program holds
open, or a drive that is full, does not stop the others: the report names every file that did not move, and why. The
repository of this home is indexed again at the end; a home that uses the other copy does it with `cx repo reindex`.

A program reads the result of the call (`-j` at a console). A file that failed, or a run that stopped, makes the command
fail: `return` is 1, and `failed` and `stopped` say why. **A conflict does not**: the exit code is 0, and a program looks
for the records of `left` whose `kind` is `conflict`.

**A conflict** is settled by a person: make the file the same on both sides - copy the version that counts over the
other one, or put into both what each of them says -, then the same command. A file that went on one side: remove it on
the other side too, or bring it back (`--bring_back --only=<path>`).

**A dated entry** (`ck/<day>[.<tag>]/`) may be written on both sides on the same day: no conflict, nothing to settle first.
Where both changed one data file of it, both copies hold both versions after the run - one at its path, the other one beside
it, under a name of its own:

```
ck/20261230/facts.yaml                                      the version that was written later
ck/20261230/facts~20261230-161000-3f9a12bc45de.yaml         the other one: its moment (UTC), 12 digits of its SHA-256
```

- The report names such files under `both`. `cx <category> ck <artifact>` reads a file and its versions as one, and names what
  they do not agree on (`open`): a person says which value is right (`ck_mark --right`, `--wrong`), or writes a new one.
- Where the two sides changed different values of the file, nobody is asked: `_versions.yaml` in the same entry says of each
  version which of its values somebody wrote over (`over`: 12 digits of a name and its value), and the reader leaves those out
  as long as another value is there. A value that two people wrote counts until both writings of it were written over, and one
  that somebody writes again counts again, at once. The file is the exchange's own, made from what the two lists know and
  nothing else: only where a file is kept in two versions, with no name of a machine or a person. Where it is missing, or a
  list was lost, a person is asked about more.
- The lists see a file when a command looks at it (`cx repo exchange`, `cx repo entries`): a value that was changed and set back
  between two looks was not written for them. Where the list of a copy was lost, the list of the other one says what lay there
  after their last exchange; every value that differs from it counts, and a person is asked about more. A copy that never
  exchanged with this one cannot see that its list was lost: a value that was there before the first list, and that somebody
  wrote again after the loss, can be left out there without a word. So after a loss exchange once before anybody writes. Of
  two copies that were changed before either had a list, or after both lists were lost, a value that both hold counts as one,
  whoever wrote it: begin with an exchange while they are the same.
- "Later" is what the files say of themselves, no proof. Nothing hangs on it: every value of both versions is read.
- The bytes are those that the two sides wrote; nothing is merged into a file.
- A version beside the file is a file like any other. Remove it when it is of no use any more: the other copy says that it went,
  and `--take_removals` removes it there too.
- A dated file that went on one side and changed on the other comes back, and the report says so.
- What is not known as plain data (below), and a YAML or JSON file that cannot be read, stays a conflict.

**What is plain data** is a list of what is let in, not of what is kept out: texts, tables, YAML and JSON, pictures,
sound, films, PDF and office documents, arrays of numbers. Everything else is said and left until `--take_code`: the
folder of a category, the artifacts of `config`, `protection`, `protection.key` and `cache` and those of categories whose
artifacts run (`task`, `tool`, `program`, `script`, `skill`, `prompt`, ...), programs and scripts, notebooks, pages in HTML,
the files that a tool goes by (`requirements.txt`, `package.json`, `CLAUDE.md`, ...), a name with a dot in front, a file
of an unknown kind. Some files of a known kind are looked into as well:

- a YAML or JSON file, for lines that say what runs (`cmd`, `script`, `hooks`, ...) and are new or different. In a
  descriptor (`_cmeta`, `_desc`, `_cmr`) more words count: what is used or fetched (`uses`, `url`, `path`, ...),
  `migrated_to` in `_cmeta`, `lock` in `_cmr`;
- a picture (SVG), and a text in Markdown, reStructuredText or AsciiDoc, for a script in it. `.txt`, `.csv` and `.log` are
  not looked into;
- a PDF or an office document, for macros and other files inside.

It is a look at a file that no person checked, and no proof that the file is harmless.

**Left out without a word**, as no copy needs them from the other one: the folder `.git`, `__pycache__`, `*.pyc`, the locks
of the engine and its temporary files (names that end in `.tmp-` and eight digits or letters a to f), what an exchange or
a new repository key keeps at the top of the folder, and the keep of the home.

**The keep.** What is replaced or removed is copied into this home first: a folder per run in the artifact
`cmeta-exchange-kept` (category `result`) of the home's own repository, `<home>/repos/local/result/cmeta-exchange-kept`; the
report names it. In each, `kept.jsonl` says which file came from where, its hash and why it was taken.

- Only the home whose command it was writes there - also what was replaced in the other copy. No clean-up of the cache
  removes it, and an exchange never carries it. A sealed file stays sealed there: it opens with the key that its repository
  had then, at the path that it had.
- When it is lost, both copies are as they were; what they replaced is gone then.
- It grows until a person empties it: remove the folders of the runs that nobody needs any more.

**The list** is `.cmeta-entries.jsonl` in the folder of each copy: one line per version of a file (path, SHA-256,
size, when and on which machine it was first seen; of a dated file also when it was written, and for a YAML or JSON file up to
256 KB 12 digits of SHA-256 for each value, and which change wrote it or wrote over it), one line for a file that went, a
mark at the end of each run. It is only ever added to, and it is readable text.

- An exchange does not carry it: each list says what its own copy held, and which changes of the other copies it has
  taken in. That is how one version is known to follow another; the clocks of the machines are not asked for it (only for
  which of two versions of a dated file lies at its path).
- It holds no content. It names the machine: look at it before a folder with a list is given away. Leave it out of git
  where the repository is also kept there.
- A list that is **lost** costs no file. The next run begins a new one with what lies there; nothing is known of before
  then - a file that was removed on purpose comes back from the other copy, one that differs is a conflict, and a dated one is
  kept in both versions, the older one too. So it is where an **older** list was put back (a backup): the other copy knows an
  exchange that is not in it.
- A list that **came with a copy of the folder** (by hand, by a sync program, by a copy that stopped half way) is seen by
  its place: a file that is missing beside it was never there and comes, one that differs is a conflict. From that run on
  it is the list of this copy. A folder that moved to another drive counts as a copy too, and so does a drive that goes from
  one operating system to another, or a FAT drive on Linux after it was mounted anew: what was written on the drive itself
  since the last exchange is then a conflict. Write into the copies in your homes, and let the drive only carry.
- Whoever writes the folder writes the list. It decides which of two versions follows the other, never whether
  something is kept.

**What it cannot know.** An old file that somebody put back looks like an edit. The exchange says a conflict (of a dated file:
keeps both) where the other side had those very bytes before, where a file is empty, breaks off, or holds the zero bytes that a drive leaves
that was pulled out too early - but an old version that the other side never had, or a file that was damaged in another way,
goes on as a new one (the version that it replaces is in the keep). The same holds where somebody changed the lines of a
list, or put older lists back in both copies.

A [protected repository](protected-repositories.md) travels sealed: section 10 there.

---

## 8. Configuring categories via `config` artifacts

Any tunable value (server URLs, API keys, default repos, cache locations,
tool paths, ...) belongs in a **`config` artifact** — an artifact of the
built-in `config` category whose payload lives in a `data.json` sidecar next
to `_cmeta.yaml`.

Categories and apps pick up config artifacts by name via `cm.access(...)`,
so you (or another agent) can change behavior at runtime without touching
any code.

### 8.1 The `config` category — five commands

| Command | Behavior |
|---------|----------|
| `cx config get <name>` | Return the config (`config_cmeta` key on the response). Reads `<config>/<name>/data.json`. |
| `cx config read <name>` | Same as `get`, follows the base-read semantics. |
| `cx config show <name>` | Pretty-print as flat `--meta.a.b=c` lines — ready to copy into a `set`. |
| `cx config set <name> --meta.<key>[.<child>]=<value>` | Deep-merge the given keys into `data.json` (creates the config artifact if missing). |
| `cx config unset <name> --meta.<key>[.<child>]` | Deep-remove the given keys. |

Notes:
- Configs are just artifacts — everything else works too: `cx config ls`,
  `cx config find <name>`, `cx config rm <name>`, `cx config info <name>`.
- Multiple named configs coexist under `<repo>/config/`. Conventions the
  shipped code already uses: `default` (framework defaults), `cserver` (the
  local FastAPI app), `ctuning_server` (external API creds), `task` (cache /
  version checks).
- Values live in JSON, but you edit them from the CLI using dot-notation.
- **The home's own config is the machine's setting.** A repository you pull can
  carry a `config/<name>` of its own. When several repositories carry a config of
  one name, the one of the home's own repository (`local`) is the one read, and
  each other one is said once in a `cMeta warning:` line with its place. A name
  that several other repositories carry and the home does not is an error that
  names them: say which one (`cx config get <repo>:<name>`) or make the home's
  own (`cx config set local:<name> --meta.<key>=<value>`). A config that one
  other repository alone carries is read as before. The engine's server makes
  `config::cserver` in the home's own repository before it reads one and does not
  start on a home that has none while another repository holds one (`cx config
  copy "<repo>:cserver" local:cserver` takes that one over).

### 8.2 Everyday examples

```bash
# Point cMeta at your own git org for `cx repo get <name>` short-hand:
cx config set default --meta.default_git_repo=my-org --meta.default_git=git@github.com:

# Move the big file / build cache off the system drive:
cx config set task --meta.file_cache=D:\cmeta-file-cache --meta.tool.check_versions

# Store credentials for the cTuning zip mirror once:
cx config set ctuning_server --meta.api_key=$CTUNING_API_KEY --meta.skip_ssl_certificate-

# Configure the local web server (used by `cserver` / `cx app run cserver`):
cx config set cserver --meta.api_keys,=key1,key2
cx config set cserver --meta.default_page=/projects    # what "/" shows (§8.2.2)

# Ask for one shared password before showing any page (§8.2.1):
cx config set cserver --meta.password="a passphrase of your own"

# Inspect and confirm:
cx config show default
cx config show cserver

# Remove a single key or a whole subtree:
cx config unset cserver --meta.api_keys
cx config unset default --meta.default_git_repo
```

### 8.2.1 A shared password in front of `cserver`

By default `cserver` listens on `127.0.0.1` and anyone who can reach the port
can read every page. As soon as it listens on a routable address — so that a
phone or a tablet can open it, directly or through a private overlay network —
it is worth putting one shared password in front of it:

```bash
cx config set cserver --meta.password="a passphrase of your own"
cx config unset cserver --meta.password          # open again
```

**Your own devices only, through Tailscale.** `--param.host=tailscale` makes the
server listen on this machine's Tailscale address alone, which it asks Tailscale
for at each start (`tailscale ip -4`, found on PATH or where Tailscale's
installers put it), so no address is written in a script and no LAN or public
network reaches the port. Tailscale missing, stopped or logged out stops the
start with its reason - the server never falls back to another address. Every
device of the tailnet can still reach it, so keep the password on, and open it
by the machine's Tailscale name (`http://<machine>:8004/`), on that machine too:
`127.0.0.1` is not served then.

```bash
cx app run cserver --param.host=tailscale --param.port=8004
```

**Restart the server after changing any of these keys.** The app reads its
config once, at startup, so a password set while it is running does not take
effect and the pages stay open until it is restarted — check it yourself before
trusting it. Once restarted, the next request from a browser shows a small
prompt instead of the page, and a correct answer is remembered in the session
cookie, so the password is asked once per browser and not again on every page.

| Key | Default | What it does |
|---|---|---|
| `password` | — | The shared password. Any value here turns the prompt on. |
| `password_sha256` | — | The same, as a SHA-256 digest, so the plain text is not stored on disk. Takes precedence over `password`. |
| `password_allow_local` | `yes` | Requests from the machine itself skip the prompt, so the CLI and local development are untouched. Set to `no` to be asked locally too. |
| `password_realm` | `cMeta server` | The heading shown on the prompt. |
| `password_max_attempts` | `10` | Wrong answers from one address before it is told to wait. |
| `password_lockout_min` | `5` | How many minutes that wait lasts. |
| `password_trust_proxy` | `no` | Count failed attempts per forwarded client instead of per connection. Set it only when the server sits behind a reverse proxy you control. |

**A code by e-mail instead of, or beside, the password.** Set `login_email` to
your address (a comma-separated list is fine) and the SMTP settings below, and
the prompt offers a "Send a code" button next to the masked address: a six-digit
code arrives by mail, is good for ten minutes, and a correct one keeps the
browser in for `login_days`. A password set as well stays a second way in. The
codes live hashed, with their expiry, in `login-codes.json` of the cserver
config artifact, so the server's workers share them. The same restart rule and
the same caveat apply: the code and the cookie travel in clear text unless HTTPS
or a private overlay network carries them.

| Key | Default | What it does |
|---|---|---|
| `login_email` | — | Who receives the codes. Any value here turns the e-mail way on. |
| `login_smtp_host`, `login_smtp_port` | —, `587` | The SMTP server. Port 465 means TLS from the start, any other port STARTTLS (`login_smtp_starttls=no` turns it off). |
| `login_smtp_user`, `login_smtp_password` | — | The SMTP login; `login_smtp_password_file` reads the password from a file instead, at each mail - a plain file, or one sealed for keys (below). |
| `login_smtp_from` | the user | The sender address. |
| `login_days` | `30` | How long a code keeps a browser in. |
| `login_code_minutes` | `10` | How long a code is good for. One code per address per minute, five tries. |

**The SMTP password sealed for keys.** A plain password file is readable in
every copy of it: a backup, a synced repository of secrets. Seal it instead for
this machine's own key and for a key of your own, and keep no plain file
([protection.md](protection.md) §5):

```bash
cx repo create machine-keys                 # a repository that no backup or sync copies
cx protection.key person machine-keys:vm1-key --no_passphrase --who="this machine"
cx protection encode password.txt mailbox.fpk --for=vm1-key --for+=site-admins
cx protection open mailbox.fpk --unattended   # does it open here by itself, as the server will open it?
cx config set cserver --meta.login_smtp_password_file=<folder>/mailbox.fpk
```

`encode` leaves `password.txt` as it is: remove it once the sealed file opens. With cMeta AOps, `cx secret store
<alias> --for=vm1-key --for+=site-admins` does all of it for a secret artifact - the value typed at a hidden prompt
or taken from the plain file of before, sealed in `files/token.fpk`, proven to open, and no plain file left.

The server knows a sealed file by what it starts with, whatever its name. It
opens it by itself, in its own process, at each mail - with the person's key of
this cMeta home that is kept without a passphrase and that the file names - and
asks nothing: the password is in the memory of that one mail, never in the
server's environment, a log, a page or a file. The file is read at each mail, so
a renewed one is used by the next code without a restart. What does not open is
said on the login page after "The code could not be sent": the file, the keys
it is sealed for, that no key of this machine opens it. The second key
(`site-admins` above, a team's key opened with your own key and its passphrase)
is the way back on any machine: `cx protection decode mailbox.fpk <a private
file>`. A plain file is read as before.

**Behind a reverse proxy.** A proxy adds `X-Forwarded-For`, and any caller can
send that header too, so it is never taken as proof of where a request came
from: a request carrying one never receives the loopback exemption, whatever it
claims. That also means a proxy running on the same host does not accidentally
exempt the whole internet. Two consequences worth knowing. If your proxy adds no
forwarding header at all, set `password_allow_local=no`, because every request
then arrives from loopback. And unless `password_trust_proxy` is set, all
requests that carry a header share one lockout counter, so one determined client
can use up the attempts for the others; setting it gives each forwarded client
its own counter, which is right when the header comes from your own proxy and
wrong when anyone can reach the port directly.

To keep the plain text off disk, let `cx utils hash_password` produce the
digest. With no argument it asks for the password without echoing it, asks
again to catch a typo, and prints both the digest and the line to paste:

```bash
$ cx utils hash_password
Password:
Repeat:

8b1a9953c4611296a827abf8c47804d7...

cx config set cserver --meta.password_sha256=8b1a9953c4611296a827abf8c47804d7...
```

| Flag | What it does |
|---|---|
| `<password>` as the first argument | Hashes it without prompting. It stays in your shell history, so the command says so. |
| `--bare` | Prints the digest alone, for scripts. |
| `--clipboard` | Copies the digest to the clipboard. |
| `--config=<name> --key=<key>` | Names a different config and key in the printed line. |

Two related settings are read from the environment rather than the config,
because the cookie is signed before any config is loaded. Both are exported by
`cx app run cserver --param.<key>=<value>` and by a `param:` block in this same
config:

| Environment variable | Default | What it does |
|---|---|---|
| `CSERVER_SESSION_SECRET` | the file `session-secret` of the config artifact | The key that signs the session cookie. Left unset, the server makes one at its first start and keeps it in the folder of its config artifact (owner-only), so restarts and upgrades keep every browser signed in; set it to pin your own, or when several servers must share one. `random` makes a new key at each start and keeps nothing (a test or a throwaway server): every restart, and every reload of `--reload`, signs every browser out. |
| `CSERVER_SESSION_MAX_AGE` | `604800` (a week) | How long a password login keeps a browser signed in, in seconds, with the tick "Keep me signed in" of the login page (ticked by default; unticked, 12 hours). |

A start that was asked for no key and can keep none says so in one
`cMeta warning:` line: every browser that was signed in has to sign in again
now, and again after the next restart, because - the reason follows, with what
to do - the config could not be read at that moment (a busy home), or the file
`session-secret` cannot be read, cannot be written, or is empty. A start with a
kept key, a pinned one or `random` says nothing.

**A sign-in prolonged by use.** The tick's week counts from the sign-in, and no
use prolongs it: a browser that is used every day is asked again on the eighth.
With `session_renew_days` in the config, a sign-in made with the tick ends a
week after its *last* use instead, and that many days after the sign-in itself
at the latest:

```bash
cx config set cserver --meta.session_renew_days=30    # then restart the server
```

| Key | Default | What it does |
|---|---|---|
| `session_renew_days` | `0` (off) | A whole number of days. Each use of a sign-in made with the tick - a request that its cookie opens the door for - moves its end to a week (`CSERVER_SESSION_MAX_AGE`) after that use, to within an hour, and never past this many days after the sign-in itself. `0` or no key: the week counts from the sign-in, as before. |

The days are a limit that no use moves: when they are over the password is
asked again, and with `login_mfa` the code after it - so the second step cannot
be given once and never again, and a cookie that somebody copied is not good
for ever. Choose them with that in mind. Never prolonged: a sign-in without the
tick (12 hours), one by a code alone (`login_days`), one that ran out, and one
made before the key was set - its cookie does not say when it was made, so the
next sign-in is the first that is prolonged. The key never shortens a sign-in:
days that are not above the tick's own change nothing. A value that prolongs
nothing - a text, a negative number, days not above the tick's - is said in one
`cMeta warning:` line at the start; the server starts all the same and sign-ins
last as without the key. With the key in force the tick of the login page says
it: "Keep me signed in for 7 days after the last use, 30 days at most".

What this is and is not. It is a door with a lock: one shared secret, no
accounts, no password reset, and a naive per-address delay after repeated wrong
answers. It keeps port scanners and curious passers-by out of a server that
answers on a routable address. It is not a login system, and unless the server
is reached over HTTPS or through an encrypted overlay network the password
travels in clear text — so use a passphrase you do not use anywhere else.

A request carrying a valid `api_keys` value is let through without the prompt,
so existing automation keeps working; an AJAX call is answered with a JSON
`401` rather than the HTML prompt, so a page can report it instead of rendering
a form into its own data.

### 8.2.2 The home page: every page of the server

`cserver` opens on `/projects` (titled Projects). That page is category `cserver.projects`, shipped in
the internal repository. It shows every `cserver.*` page of every plugged repository
as a card, grouped by repository, with:

- a search box on the left of its bar: `/` focuses it, and Enter opens the first match;
- pins and copy-URL buttons, kept in the browser;
- A− / A+ for the size, and a dark theme, kept in the browser too.

**Your own view.** The page's **Customized** switch (kept in the browser; off by
default: the cards) shows the pages as sections of buttons with names of your own,
in the order you choose. The first time, "Make my view" builds it from the pages of
this machine - a section per repository, a button per page - in the repository you
pick. Then **Edit**: drag a button to another place or section (a long press first on
a phone), drag a section by its handle, rename it with its pencil, click a button to
change its title, its page or address, its section or Important (a filled button),
or to delete it; "+" adds a button to a section, "+ Section" a new one. A button opens a page of the server that
shows it (`browse`, `monitor?watch=x`) or any address, a page of another machine
too. Every change is saved at once and its message offers **Undo**.

Each button is an artifact of the category `cserver.projects`, its `_desc.yaml`
holding `title`, `page` or `url`, `section`, `order`, `star` and `note`; so the view is kept
where its buttons are, and a repository that syncs between your machines shows each
of them the same view. A page the view names that a machine does not have is dimmed
there; the pages of a machine the view does not name are listed under it ("Not in
your view"), to be dragged into a section. The view is changed from a browser on
the server's machine, or one that passed its password.

```bash
cx cserver.projects view               # the view in a terminal (--as_json)
```

Under the cards come the version of the server and links to cMeta and cMeta AOps on
GitHub and to cTuning.ai/project/cmeta.

There is no list to maintain. The page asks the index for `cserver.*` categories, so a
page appears as soon as its repository is plugged in and vanishes when it is
unplugged. Each category is shown in one of two ways:

- **with `web_`**: a card, made of the `name` and `desc` of its `_cmeta.yaml`;
- **without `web_`** (helper actions only): a footnote.

```bash
cx cserver.projects pages                  # the same list in a terminal
cx cserver.projects pages --repo=aops      # only the repositories whose alias contains "aops"
cx cserver.projects pages --all --as_json  # with the footnote categories, as JSON
```

The page takes `?repo=<text>` for the same filter, and answers `?native_action=projects`
with the list as JSON.

Two keys of the `cserver` config shape it:

| Key | Default | What it does |
|---|---|---|
| `default_page` | `/projects` | The page `/` shows: any `cserver.<name>` as `/<name>`, or `none` for a plain welcome page with the version and the same links. Read at startup, so restart the server after changing it. |
| `hide_repos` | — | Repositories the server's pages leave out: the cards of this home page and the artifacts of `/browse` (§8.2.3). Aliases or `fnmatch` patterns, comma-separated (`a,b*`) or a list (`--meta.hide_repos,=a,b*`). Read on every request. |

`/` never turns into an error. When its page cannot be shown (its repository is not
plugged in, it fails, or it refuses the `api_key`), `/` shows the welcome page instead.
With `api_keys` set, a request without a key gets the welcome page rather than the
list. `/?out=json` still answers `{"return": 0, "text": "Welcome to the cMeta server
v<version>!"}`.

Hiding a repository takes it off the list only. Its pages stay reachable at their own
URLs, so on a shared server put the password of §8.2.1 in front of them as well.

### 8.2.3 Browse: search, browse and graph every artifact

`/browse` (category `cserver.browse`, shipped in the internal repository) shows the
artifacts of every plugged repository through one query in three views:

- **Search**: the results as a list, best matches first, with the text that matched;
- **Browse**: a sortable table with facets (repositories, categories, tags, years,
  how the artifacts were made); a click on a facet narrows the query;
- **Graph**: the results joined by their connections (below).

Next to the search box: pickers for repositories and categories (one, several or all),
and created-after / created-before dates. A click on an artifact opens its detail:

- its cRef, its meta and its `_desc`;
- what it connects to, what it uses (a task: the tasks it runs), and what connects to it,
  each a link;
- **Focus graph**, with a depth: this artifact with what connects to it, drawn (below);
- its files, when the browser runs on the server's machine (below): `_cmeta` and `_desc`
  first, a click shows one (text inline, images and PDFs as they are);
- **Open folder**, **Shell** and **Far**, when the browser runs on the server's machine:
  its folder in the file manager, a terminal (`cmd` on Windows, Terminal on macOS, the
  first terminal emulator found on Linux) or Far Manager (far2l on macOS and Linux), on
  that machine; a button shows only when its program is there;
- the `cx` commands that reach it (find, info, read, tags, update), with copy buttons.

**The graph.** Each artifact hangs off its category node (that is the layout); the
connections in each `_desc` are dashed lines, drawn for the node under the pointer and
the selected one, or all at once with **Connections**; a `uses` edge (a task and what it
runs) is an arrow, and so is an `ai_uses` edge (an artifact and the artifacts whose memory
and skills its AI sessions read - the directed counterpart of `connections`, written once
at the artifact that reads; drawn dashed with an arrow). The detail lists "AI uses" and,
among what connects into an artifact, who reads it. Hover a node and the rest fades;
names never cover each other (the hovered node and its neighbours first, then the biggest
categories). The switches:

| Switch | What it does |
|---|---|
| categories | off: artifacts only, laid out by their connections; isolated ones hidden unless **isolated** |
| cMeta | the cMeta node in the middle, joined to every category |
| show | **only these** artifacts; **with what connects to them** (what they connect to, and what connects to them, of any category; `around=linked`); **within the whole cloud**: everything in the repositories of the page, these lit and the rest pale, on the same map whatever is lit (`around=all`) |
| nodes | at most this many artifacts (300); over it, a sample spread across categories, the best connected first |
| all | every artifact that matches, no sample (up to 20,000): more than a thousand are drawn on a canvas, each category a disc of its artifacts - `max_nodes=all` in the address |
| all names | every artifact's name, even where names overlap |
| more | the rarer switches: **cMeta**, **isolated** and **all names**; **less** puts them away and off |
| group by | every result in one node per category, repository or tag, with its count; a line between two groups says how many pairs of their artifacts connect, a click opens a group: its artifacts are drawn |

**Focus graph** is one action wherever artifacts are listed or shown - above a list, in the
detail, on the page of an artifact: the graph of exactly those artifacts in the full window
(`full=1`), where **show** chooses what stands around them; Esc or **Back** returns to where
you were. **Full window** above the drawing does the same for the graph you see.

A focus (**Focus graph** of one artifact, or double-click a node) shows everything within N
connections of one artifact; the pickers still apply, the query words do not, and a new
query leaves the focus. Double-click a category node for the graph of that category.
Wheel to zoom, drag to pan or to move a node, **Fit** / **1:1** / **Re-layout** above
the drawing. A line under it times every stage: on the server (catalog, connections,
selection, graph), the transfer, the drawing and the layout.

**As at a day.** An artifact may keep dated records - folders `ck/<YYYYMMDD>[-<tag>]/` of
its own. When some of the artifacts in view do, a line under the pickers holds a slider
that stops at the days of those records and a field that takes any day: Browse, Search
and Graph then show what was known on that day - an artifact from the first day of its
dated records, or from the day it was created when that is earlier or it has none (one
that says neither stays) - and the page of an artifact lists its records up to that day,
with the copy of each file in force then. Connections carry no date: one is drawn when
both its ends are known. **today** shows everything again; **play** lets the view grow from
its first day to today, and another click stops it at the day it reached. Without dated
records the line does not show.

The query lives in the URL, so a view can be shared or bookmarked (`as_at=2026-06-30`,
`group=category&open=<keys>` too). The footer shows the same query as a command.

The meta comes from the index (every artifact's `_cmeta` with its repository and
category), so a search over ten thousand artifacts takes milliseconds. The `_desc` files -
their connections and their text - are read in the background as the page opens. What each
one declared is kept in the cache artifact `cache::cserver--browse` of the `local`
repository - the home's own, whatever another repository carries under that name -
as plain data (`desc_index.json`), by file, modification time and size, so a new server process, a restart or
the terminal command read again only the `_desc` files that changed (on ten thousand
artifacts: about 0.3 s instead of 1-3 s). The artifact is made on first use; `cx cache rm
cserver--browse` removes it, and it comes back with one full read. After an index change,
a reload (↻), or on a request more than 30 s after the last check, the changed files are
read again; the first search with words and the first graph wait for them, a graph then
takes about 0.1 s on the server. A spinner shows during every wait.

| Query | Meaning |
|---|---|
| `word "a phrase"` | in the alias, UID, tags, the values of the meta (never its key names; not the values of the keys `browse_search_skip_keys` leaves out - the authorship, see below) or the text of the `_desc` - not its `connections`, `uses` and `ai_uses` lists, which the graph shows (case-insensitive) |
| `-word` | in none of them |
| `repo:<name>` `cat:<name>` | a repository / category: alias, UID or the part after `@`; several = any of them |
| `tag:<tag>` `-tag:<tag>` | has / has not this tag |
| `after:2026-09-01` `before:2026-10` | created on or after / before (a year or a month works too) |
| `has:<key>` `-has:<key>` | the meta has / has not this key (dotted keys: `generator.method`) |
| `<key>:<value>` | a meta value contains it (any item of a list) |
| `_desc:<text>` `-_desc:<text>` | the `_desc` contains it (keys and values, its links too) / does not |
| `_desc.<key>:<value>` | a value at that key of the `_desc` contains it (dotted keys, any item of a list) |
| `has:_desc` `has:_desc.<key>` | has a `_desc` / its `_desc` has this key (`-has:` for not) |
| `uid:<prefix>` | the UID starts with it |
| `<category>::<artifact>` | a cRef |
| `*` `?` | patterns: `repo:myorg@*`, `tag:sla*` |

```bash
cx cserver.browse query "tag:report after:2026-09-01"          # the same search in a terminal
cx cserver.browse query "" --repos=myorg@my-repo --cats=task    # the pickers as flags
cx cserver.browse query "sla" --sort=updated --limit=50 --as_json
cx cserver.browse query "sla" --as_at=2026-06-30                 # what was known on that day
```

(`search` is a global alias of `find`, so the terminal command is `query`.)
`?native_action=search|options|artifact|graph|index|files|file|open` answer with JSON; the
graph takes `focus`, `depth`, `max_nodes`, `categories`, `core`, `isolated`, `neighbors`,
`group`, `open` and `around` next to the query, and `search`, `graph` and `artifact` take `as_at`; `open` takes `uid`, `what` (`folder`, `shell`, `far`) and `dry=1` (say
what would run, run nothing).

A company's own view: a bare `/browse` (a URL without a query) opens with what the
`cserver` config says, and the page carries its title:

```bash
cx config set cserver --meta.browse_title="Acme knowledge"
cx config set cserver --meta.browse_default_repos="acme@*" --meta.browse_default_view=graph
cx config set cserver --meta.browse_default_cats=report,person --meta.browse_default_query="after:2026"
```

The repository and category pickers hold what is ticked: every one by default, a name
with `-` in front left out (`repos=-my-archive` in the address), `-*` none, `*` all; the
picker has **all**, **none** and **only the shown**. Repositories you never want in a view
until you tick them - an archive - are unticked whenever an address names none:

```bash
cx config set cserver --meta.browse_untick_repos=my-archive
```

A site that lets the page search only some repositories for a viewer hands the page its
list (`allowed: {repos: [...]}` in the page's `misc`; `cats` the same way): the picker then
offers those alone and counts them (`9 of 10`), the whole list stays out of the address -
a reload or a link asks the site again, so a repository it adds later comes in by itself -
and a line under the bar names the ones not ticked, with **search all**.

The Graph also groups by keys of your own artifacts' meta - a source, a status, an owner - that
the configuration names (dotted keys; each value a node with its count):

```bash
cx config set cserver --meta.browse_group_keys="source, generator.method: made by"
```

A site names them for its own page in the call it makes (`group_keys` of the command `web`, or
`group_keys` in the page's `misc`: `[{key: source, name: source}]`); an address never does.

Groups by sensitivity label ([sensitivity.md](sensitivity.md)) are off until you switch them on, since a site may
not want to show its readers how it labels:

```bash
cx config set cserver --meta.browse_group_sensitivity=yes
```

(a site for its own page: `group_sensitivity: true` in `misc`). The label is the one the engine weighs a clearance
against; where neither the artifact nor its repository declares one, it says so: `public (no label)`.

**ways in**, a switch of the Graph (`ways=1`), draws how people and programs reach the knowledge,
on a ring around the artifacts: on this server its pages, the command line, Python, the JSON of
the page and an AI agent that uses them. Each is joined to the categories it reads where that is
known - a page by the `uses_categories` of its category; the command line reaches every one, and
shows its lines under the pointer. Where nothing says it, the card a click opens does, and no
line is drawn. Name more, or say what one reads, in the config - `cx config set cserver @ways.yaml`
with this file:

```yaml
meta:
  browse_ways_in:
  - {name: Weekly report, kind: python, text: writes the weekly report, reads: [benchmark, report]}
  - {name: MCP door, kind: api, url: https://example.org/mcp, reads: [report]}
  - {name: Assistant, kind: ai, through: [MCP door]}
```

`kind` is `page`, `cli`, `python`, `api` or `ai`; `reads` a list of categories or `"*"`; an entry
with the name of a way the page knows takes its place. A site that hosts the page shows the page
alone and what it names itself - the ways its reader may use - in the call (`ways_in` of the
command `web`, or `ways_in` in the page's `misc`).

**flow**, beside it (`flow=1`), lets small dots move along what is drawn: from the artifacts to
their category, from there to the ways in that read it, and along the connections that have a
direction (`uses`, `ai_uses`; a connection has none). It is off unless switched on, stops while
the tab is hidden, and is not shown where the system asks for less motion.

**Slides.** A slide is a view of this page - the words of its address - with a title and a few
words. Any artifact may hold a list of them in its `_desc.yaml`:

```yaml
slides:
- title: What was known in June
  text: The view as at the end of June, one node per category.
  view: "view=graph&group=category&as_at=2026-06-30"
- title: The list behind it
  view: "view=browse&cats=report"
```

**Present its slides** on the page of that artifact (or `/browse?slides=<cRef>`, `&slide=3` for
the third) shows them in the full window, one after the other: the arrow keys and Page Up /
Page Down turn them, Esc leaves. **This view as a slide: copy**, at the foot of the page and in
the full window, gives the entry of the view you see. A slide shows its reader what that reader
may see, as any address of the page does.

A category lists its artifacts by name unless it declares another order: its own meta
(`browse_sort: -alias` - the engine's `work` and `note` do: their names start with the
date, so from the end means the latest first; `created,updated` would be by creation,
then by update; a `-` in front of a key turns it around), or the server's config, which
goes first:

```bash
cx config set cserver --meta.browse_category_sort="work,note:-alias;report:created,updated"
```

A browser on the server's own machine sees the files of an artifact and, on every row, the
buttons that open its folder in the file manager, a shell or Far. "Its own machine" is
a loopback address, or the machine's own address when the page is opened by its LAN or
Tailscale name - that name listed in the config:

```bash
cx config set cserver --meta.local_hosts=my-laptop        # comma-separated names
```

On a shared server:

- `hide_repos` leaves repositories out, as on the home page.
- `browse_hide_categories` leaves categories out. By default it leaves out anything
  matching `*crypt*`, `*secret*` or `*credential*`, so that key bundles never show; `none`
  shows every category.
- `browse_search_skip_keys` names the keys of the meta and the `_desc` whose values the plain
  words of a search do not read (the key names are never read). By default `copyright`, `control`,
  `authors`, `contributors`, `generator`, `last_generator` and `artifact_defaults`: the authorship every artifact carries, so
  that a person's name finds the artifacts about them, not every artifact they made.
  Patterns, on the dotted key or any part in front (`generator` covers `generator.by`);
  `none` searches every value. The key qualifiers (`authors:lovelace`, `has:copyright`) read
  every key whatever the setting. The dashboard and the pages that search through `/browse`
  follow it; a change takes effect at the next search.
- An artifact's local path, its files and the open buttons are only for a browser on the
  server's own machine: the engine `cserver` tells the page when the request comes from a
  loopback address, with no proxy header and a `Host` that names the machine (`localhost`,
  a loopback address), so a page reached by DNS rebinding does not count. `browse_files:
  yes` shows the files to everyone, `no` to no one. Dot-files, key-like files (`id_*`,
  `*.pem`, `*token*`, ...) and anything outside the artifact's folder are never shown.
- The open buttons start programs, so they also need a request that a page of this server
  sent (the browser's `Sec-Fetch-Site` / `Origin`): another web site open in the same
  browser cannot use them. They open only the folder of an artifact the page shows, never a
  path from the request. `browse_open: no` turns them off; `browse_far` and
  `browse_terminal` name the programs when they are not found (or `CMETA_FAR`,
  `CMETA_TERMINAL`).
- The page writes nothing into the artifacts: changes go through the `cx` commands it shows.

### 8.3 The pattern from Python — reading a config from any category

Every category that needs configuration should declare `config` under
`uses_categories:` in its own `_cmeta.yaml` and dereference by
alias-and-UID at call time (rename-safe):

```yaml
# <repo>/<category>/<my-cat>/_cmeta.yaml
uses_categories:
  config: config,cc6bfe174be847ed
```

```python
# <repo>/<category>/<my-cat>/api/v1.py

class Category(InitCategory):
    def do_something_(self, ctx, arg1=None):
        # Load a specific config artifact by name
        r = self.cm.access({
            'category': self.cmeta['uses_categories']['config'],
            'command':  'get',
            'arg1':     'my-cat',          # or self.cm.cfg['default_config_name']
        })
        if self.cm.catch_error(r): return r

        cfg = r['config_cmeta']
        endpoint = cfg.get('endpoint', 'https://default.example')
        timeout  = cfg.get('timeout',  30)
        # ... use cfg values ...

        return {'return': 0}
```

Real examples in the shipped code:
- `internal-repo/category/repo/api/v1.py` reads the `default` config for
  `default_git`, `default_git_repo`, `default_cmeta_repo_url` and the
  `ctuning_server` config for `api_key` + `skip_ssl_certificate`.
- `internal-repo/category/app/api/v1.py` reads the config named in an app's
  `_cmeta.yaml::config_name` (if set) and merges `env`, `param`, `vars` into
  the process env before running `_run.bat` / `_run.sh`.

### 8.4 Configuring a shipped app (the `app` convention)

An artifact of category `app` can declare a linked config in its
`_cmeta.yaml`:

```yaml
# <repo>/app/<my-app>/_cmeta.yaml
category:         app,554a9a2199104713
config_name:      my-app                     # links to config,<uid>::my-app
default_env:                                  # baseline env vars merged first
  MYAPP_HOST: 127.0.0.1
  MYAPP_PORT: '8080'
param_env_prefix: MYAPP_                      # --param.PORT=9000 → MYAPP_PORT=9000
run_script:       _run                        # default; picks .bat / .sh
```

At runtime `cx app run <my-app>` (or the entry-point convenience script if
one is defined) does:

1. `cm.access({'category': 'config,cc6bfe174be847ed', 'command': 'get',
   'arg1': 'my-app'})` → `config_cmeta`.
2. Merges `config_cmeta.env` **first** (config-provided baseline), then
   `default_env` from the app artifact (overlay).
3. Merges `config_cmeta.param` and CLI `--param.*` flags → env vars using
   `param_env_prefix + <KEY.UPPER()>`.
4. cd's into the artifact dir and runs `_run.bat` / `_run.sh`.

So you can retune a shipped app without editing any files:

```bash
cx config set my-app --meta.env.MYAPP_HOST=0.0.0.0 --meta.env.MYAPP_PORT=9090
cx config set my-app --meta.param.debug=1
cx app run my-app
```

### 8.5 The `cserver` (FastAPI) example — configs consumed by async server code

The shipped `cserver` app is a FastAPI service that reads its config on
startup and uses it in request handlers. Distilled from
`cmeta/internal-repo/app/cserver/src/app.py`:

```python
from fastapi import FastAPI
from cmeta.core_async import CMetaAsync

app = FastAPI()
cm  = CMetaAsync(max_workers=8)
cfg = {}

@app.on_event("startup")
async def load_config():
    global cfg
    r = await cm.access({
        'category': 'config,cc6bfe174be847ed',  # `config` category by UID
        'command':  'get',
        'arg1':     'cserver',
    })
    if r['return'] > 0:
        raise RuntimeError(r['error'])
    cfg = r['config_cmeta']

@app.get("/health")
async def health(request):
    # Live-read a config value on every request:
    allowed = cfg.get('api_keys', [])
    return {"ok": True, "requires_auth": bool(allowed)}
```

Update `cserver`'s config at any time from the CLI — the running server will
pick up new values on the next call because `cfg` is a live dict populated
from a single mutable source of truth:

```bash
cx config set cserver --meta.api_keys,=k1,k2
```

Tips:
- Reference the `config` category by `alias,UID` (or `uses_categories`) so
  your server keeps working if the `config` alias is ever renamed.
- Use `CMetaAsync` in FastAPI/anything asyncio — it delegates `access()` to
  a `ProcessPoolExecutor` so a long CLI-style call can't block the event
  loop.
- Keep per-run overrides in `ctx['agent']` (see §5.4) — they don't leak into
  the persisted config.

### 8.6 Where config artifacts live on disk

- Default local scratch: `<CMETA_HOME>/repos/local/config/<name>/`
- Any other repo: `<repo>/config/<name>/`

Each folder contains a `_cmeta.yaml` (identity) and a `data.json` (payload).
You can hand-edit either; run `cx --reindex` if you moved things around
outside cMeta.

---

## 9. Adding a new category (plugin)

A **category** groups a set of commands and is itself an artifact of the
`category` category.

```bash
# Into the default local repo:
cx category add <alias>

# Into a specific repo:
cx category add <repo>:<alias>

# With extras:
cx category add <alias> --tags=tag1,tag2 --meta.description="What this manages"
```

This creates:

```
<repo>/<alias>/
├── _cmeta.yaml           # UID, category ref, api version, ...
└── api/
    └── v1.py             # copied from v1-template.py — edit this
```

Verify:

```bash
cx category find <alias>          # confirm it's indexed
cx <alias> --help                 # lists inherited base commands + your test_/test2
cx <alias> test hello --flag1     # smoke-test the generated api/v1.py
```

### 9.1 Editing `api/v1.py`

Every category API subclasses `cmeta.category.InitCategory`. The **trailing
underscore on a method name matters**:

```python
from cmeta.category import InitCategory

class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path=__file__, **kwargs)

    # Convention A — typed kwargs + ctx (RECOMMENDED for new commands)
    def hello_(self, ctx, arg1=None, flag1=False, name="world"):
        """One-line summary shown in `cx <category> hello --help`."""
        print(f"Hello {name}! arg1={arg1} flag1={flag1}")
        return {'return': 0}

    # Convention B — raw params dict (for dispatch / thin wrappers)
    def dump(self, params: dict):
        import json
        print(json.dumps(params, indent=2))
        return {'return': 0}
```

- `foo_` (single trailing `_`, not `__`) → called with `**command_params`
  (typed kwargs, incl. `ctx`). User invokes it as `foo`.
- `foo`, `foo__`, `foo___` → called with **one positional `params` dict**.
  Trailing `__`/`___` are stripped from the CLI name (used to avoid clashing
  with Python builtins like `list`, `type`).

Return contract: `{'return': 0, ...}` on success; `{'return': >0, 'error':
'...'}` on failure. The CLI turns non-zero into a stderr message + exit code.

### 9.2 Prefer `self.cm.utils.*` over stdlib re-implementations

Every hook has `self.cm.utils` bound to the framework helpers (`common`,
`files`, `names`, `net`, `sys`, `cli`). **Default to these.** Every shipped
category (`repo`, `config`, `app`, `utils`, `note`, `experiment`, ...) is
written this way, and there are strong reasons for you to follow suit:

- **Reusability & composability** — helpers return the same
  `{'return': 0, ...}` dict as `access()`, so errors propagate with a plain
  `if r['return'] > 0: return r`; no adapters, no wrappers.
- **Portability** — cross-platform path quoting, Windows process-tree kill,
  extended-path support for `rm -rf`, file locks that work on all OSes,
  atomic writes.
- **Debuggability** — helpers log through `self.logger` and honour
  `--debug` / `CMETA_DEBUG=1` and `self.fail_on_error` — consistent behavior
  across every category.
- **Safety** — `safe_read_file` / `safe_write_file` do file locking, atomic
  rename, retries, and format auto-detection (YAML/JSON). Rolling your own
  with `open()` risks partial writes and races.
- **Reproducibility** — `sys.run(..., save_script='...', capture_env=True,
  hide_in_cmd=[...], hide_in_env=[...])` writes the exact command that ran,
  captures its env delta, and masks secrets — for free.

Common substitutions to reach for first:

| Instead of | Use |
|------------|-----|
| `open(p).read()` + `json/yaml.load` | `self.cm.utils.files.safe_read_file(p, lock=True)` |
| `open(p, 'w').write(...)` | `self.cm.utils.files.safe_write_file(p, obj, atomic=True)` |
| `shutil.rmtree(p)` | `self.cm.utils.files.remove_files_and_dirs_in_path(p)` |
| `subprocess.run([...])` | `self.cm.utils.sys.run(cmd, env=..., envs=..., capture_env=True, hide_in_cmd=[...], save_script='...')` |
| Manual dict recursion | `self.cm.utils.common.deep_merge(target, source, append_lists=..., ignore_root_keys=...)` |
| `del d[k]` / manual pruning | `self.cm.utils.common.deep_remove(target, spec)` |
| `d.get('a', {}).get('b')` | `self.cm.utils.common.smart_get(d, 'a.b')` |
| `d.setdefault('a', {})['b'] = v` | `self.cm.utils.common.smart_set(d, 'a.b', v)` |
| `s.split(',')` for tags | `self.cm.utils.common.normalize_tags(s)` |
| `str(uuid.uuid4())[:16]` | `self.cm.utils.names.generate_cmeta_uid()` |
| `urllib.request.urlopen` | `self.cm.utils.net.download(url, path=..., api_key=..., skip_ssl_certificate=..., resume=True)` (checks the announced size; `resume` continues a partial file) |
| `input(...)` | `self.cm.utils.common.ask(question, how='-q (--quiet) ...')` (no terminal: an error that names the flag, not a traceback) |
| `requests.post` (for cMeta APIs) | `self.cm.utils.net.access_api(url, params)` |

Also on `self.cm` itself: `self.cm.j`, `self.cm.jj`, `self.cm.js` (safe JSON
print), `self.cm.q` / `self.cm.qq` (path quoting), `self.cm.error(...)`,
`self.cm.catch_error(r)`.

Concrete example from `internal-repo/category/config/api/v1.py::set_`:

```python
r = utils.files.safe_read_file(path, lock=True, keep_locked=True,
                               fail_on_error=self.fail_on_error,
                               logger=self.logger)
if r['return'] > 0 and r['return'] != 16: return r
config_data      = r.get('data', {})
config_file_lock = r.get('file_lock')

if unset:
    config_data = self.cm.utils.common.deep_remove(config_data, meta)
else:
    config_data = self.cm.utils.common.deep_merge(config_data, meta,
                                                  append_lists=False)

r = utils.files.safe_write_file(path, config_data,
                                file_lock=config_file_lock, atomic=True,
                                fail_on_error=self.fail_on_error,
                                logger=self.logger, sort_keys=False)
if r['return'] > 0: return r
```

Six lines of helper calls replace ~40 lines of `open`/`json`/lock/rename
boilerplate — and behave identically on Windows.

Full catalog of `cm.utils.*` in [`.claude/skills/use-cmeta-python/SKILL.md`
§6.6 and §7](../.claude/skills/use-cmeta-python/SKILL.md).

### 9.3 Calling other categories from your plugin

Use `self.cm.access(...)`. For **cross-category** calls, declare dependencies
in your `_cmeta.yaml`:

```yaml
uses_categories:
  config: config,cc6bfe174be847ed
  utils:  utils,234ce5e3262e4d52
```

Then reference them semantically — this is rename-safe because the UID is
authoritative:

```python
r = self.cm.access({'category': self.cmeta['uses_categories']['config'],
                    'command':  'get',
                    'arg1':     self.cm.cfg['default_config_name']})
```

For the **base CRUD of your own category**, use
`_prepare_input_from_params(..., base=True)` and set `command`:

```python
def status_(self, ctx, arg1=None):
    p = self._prepare_input_from_params({'ctx': ctx, 'arg1': arg1}, base=True)
    p['command'] = 'find'
    return self.cm.access(p)
```

Add per-category CLI aliases in `_cmeta.yaml`:

```yaml
command_aliases:
  hi: hello
  greet: hello
```

---

## 10. Adding artifacts of a category

Any category (that doesn't set `skip_base_category_commands: true`) supports:

```bash
cx <category> add <alias> --yaml --tags=t1,t2
cx <category> add <repo>:<alias> --meta.owner="me"
cx <category> add <alias> --virtual --path=<existing-dir>   # register w/o moving files
```

For each artifact, cMeta writes a `_cmeta.yaml`. Useful fields:

| Field | Purpose |
|-------|---------|
| `artifact` | UID (or `alias,UID`). Required. |
| `category` | Category reference in `alias,UID`. |
| `tags` | List of strings for tag search. |
| `authors`, `copyright`, `creation_timestamp` | Provenance. |
| `permanent: true` | Refuses `delete` (shipped foundational artifacts). |
| `no_index: true` | Skip the fast index; find by filesystem scan (useful for very large / ephemeral artifacts — see §12.2). |
| `sharding_slices: [2, 2]` | Category-level: spread artifacts into nested sub-directories by slicing the alias, for categories with very many artifacts (see §12.1). |
| **Category-only fields** | Only meaningful on category artifacts. |
| `last_api_version: <n>` | Highest API version the category ships. |
| `api_versions: [{version: 1}, {version: 2, from: '20270301'}]` | The API version in force by the date of a run (`--as_at`): the newest whose `from` is not later than it; `--api=<n>` wins. |
| `api_dated: yes` | The category keeps its code in dated entries, `ck/<YYYYMMDD>[-<tag>]/api/v<n>.py`: the date of a run (today without one) says which file of the chosen version runs; `cx category code`, `cx category code_add` (see `protected-repositories.md`, section 8). |
| `base_category_default_api_versions: {'1': 1}` | Base API version to inherit per category API version. |
| `min_cmeta_version: {'1': '0.30.0'}` | Minimum cMeta version per API version. |
| `skip_base_category_commands: true` | Category doesn't inherit base CRUD. |
| `command_aliases` | Per-category CLI aliases. |
| `find_sort: false` | Disable default alpha-sort for `find`. |
| `uses_categories` | Cross-category dependencies (see §9.3). |
| `default_env`, `param_env_prefix`, `config_name` | Used by the `app` category to run apps with pre-configured env vars + a named `config` artifact. |

For advanced needs (per-artifact automation), an artifact can ship its own
`api_v1.py` with `customize*` hooks called at defined lifecycle points from a
`_desc.yaml` automation pipeline.

---

## 11. Fast index & when to `cx --reindex`

cMeta keeps a **per-category fast index** at
`<CMETA_HOME>/index/<category>.pkl` so `find`/`list`/`load` don't have to scan
the filesystem. The framework refreshes it automatically:

- when you `create`/`update`/`delete` artifacts,
- when repos are added/removed via `cx repo` operations,
- on first launch if the index is missing.

When artifacts were touched outside cMeta, refresh the narrowest thing:

```bash
cx <category> reindex <artifact>   # one artifact: its record is rewritten from the meta file in its folder
cx <category> reindex              # every artifact of the category, folders made by hand included
cx repo reindex <repo>             # one repository: its _cmr.yaml re-read, its artifacts rescanned
cx --reindex                       # everything: a clean rebuild of every index file
```

`cx <category> reindex <artifact>` reads the artifact's `_cmeta.*` from its folder
and rewrites its index record, and writes nothing on disk — after a meta edited by
hand, a folder renamed, moved or copied in from another machine, or when
`cx <category> find <alias>` returns something surprising. The artifact is named
by its alias, UID, `alias,UID` or `repo:alias`, with wildcards (`--tags` prunes);
a folder the index does not know yet is found on disk in the repositories, and an
artifact whose indexed folder is gone is looked for by its UID in its repository,
so after a rename by hand the new name, the UID and the old name all work, and
the old alias is dropped from the index. No folder is touched, and the only record
ever removed is that of an artifact whose folder, still there, holds another
artifact now (replaced by hand) — said in the output. A folder that cannot be
found, a meta that cannot be read or has no valid `artifact` UID, a meta of
another category, or one UID found in two existing folders is an error that
leaves the index as it was (`--ignore_errors` reindexes the other artifacts and
reports these). An empty `cx <category> update <artifact>`
refreshes the record too, but it also rewrites the meta file (a new
`last_update_timestamp` and a generator record): use `reindex` when the file must
stay as it is, for instance in a folder that another machine syncs.

`cx repo reindex <repo>` — by alias, UID, the path of its folder, or `.` from
inside it — does what `cx repo pull` and `cx repo plug` do once a repository is
in place: its `_cmr.yaml` is re-read and its artifacts are indexed again, and the
records of the other repositories stay as they are. A repository whose folder is
not there (a detached drive) is refused and nothing changes; once the folder is
back, `cx repo reindex <path>` - or any other index run - indexes it again (§7.9).

**Progress.** Without `--verbose` an index run at a console says what it does in one
line and, when it is done within 3 seconds, nothing more. A run that takes longer
shows from then on what `--verbose` shows: the lines of its first seconds at once,
then each repository and category as it is reached and, on a terminal, a bar for
the artifacts of each category and for the index files (a log or a pipe gets the
lines without the bars). With `--verbose` everything is shown from the start; a
call from Python or from a page without a console shows nothing. `cx <category>
reindex` of a whole category shows the progress of its scan of the folders the same
way, then a line per artifact; it writes all the records of the category in one
write of its index file. At its end a run says the number of artifacts in the index
and, when it read only some repositories, how many artifacts it read.

**One UID names one artifact.** Two folders can end up with the same UID: a folder
copied by hand, a file sync that brings back an artifact that was moved to another
repository, two repositories that ship the same artifact. The index holds one of
them, and every kind of run - `cx --reindex`, `cx repo reindex`, `pull`, `plug` -
picks the same one: the copy in the repository that comes first in
`<CMETA_HOME>/repos.json`, and inside one repository the folder whose name sorts
first. The other folder is left out of the index. The run goes on, says each case
in a `cMeta warning:` line that names both folders, and lists them in `duplicates`
of its answer. To settle it, remove one of the two folders or give one a UID of its
own (the `artifact` key of its meta file), then run `cx repo reindex <repo>` for
the repository of the folder you changed. The folder left out is remembered in the
index: when the copy that was indexed goes - deleted, or its repository unplugged
or indexed again without it - the one that stays is found at once. A record whose
folder is gone, or holds another artifact now, is no duplicate: the folder that
carries the UID takes the record.
(`cx <category> reindex <artifact>` answers one UID in two folders with an error
and changes nothing, as said above.)

`cx repo duplicates` lists every UID that two folders carry, from the index alone,
and compares the two copies file by file:

```bash
cx repo duplicates                     # the list: both folders, their repositories, identical or what differs
cx repo duplicates --fix               # a question per UID (a person at a terminal, never with -q)
cx repo duplicates --remove_identical  # the copies identical to the one in the index go to the trash
```

`--fix` offers, for each UID: `n` give the copy left out a new UID (both stay, as
two artifacts: only the UID in the `artifact` key of its meta file changes), `r`
move the copy left out to the trash, `k` keep the copy left out and move the one in
the index to the trash, `s` skip, `q` quit. Enter takes the suggestion: `r` for
identical copies, `n` for copies that differ. A copy is never deleted: it is moved,
on the same disk, into the artifact `cmeta-duplicate-uids-trash` of the local
repository (the `tmp` category, else `cache`), with a `.moved-from.txt` note beside
it; the repositories concerned are indexed again after each answer. An index command
that meets such a UID asks at a terminal whether to settle them now; with `-q`, or
without a terminal, it does not ask.

How strict cMeta is about it is the setting `duplicate_uids` of the config default
(the environment variable `CMETA_DUPLICATE_UIDS` goes first):

```bash
cx config set default --meta.duplicate_uids=error   # strict
cx config set default --meta.duplicate_uids=warn    # the default
```

- `warn`: the copy in the index is used, and every index run that meets the UID says
  so.
- `error`: an artifact whose UID another folder carries cannot be used - a lookup of
  it fails and names both folders - and `cx --reindex`, `cx repo reindex`, `pull`
  and `plug` end with an error when they met one. The index they write is complete
  and every other artifact works; the error stays until the UID is settled.

Where a **protected repository** is concerned, the setting is not asked: the folder
that the index left out lies in a protected repository that this home knows (the call
holds its key, or this machine opened it before), and the folder in the index does
not lie in that repository. Until the pair is settled, a lookup that names the UID
or the alias of either folder is refused and names both (a folder that the scope of
the call hides is not named, and its alias names no pair for that call: "not
found"), and a lookup of many - a pattern, a tag, the whole category - goes on
without the two and says so where its pattern, if it has one, meets a copy that the
call may see (a `cMeta warning:` line, and `pairs_not_answered` of its answer). A
lookup that names the repository of the copy in the index
(`<repository>:<alias>,<UID>`) answers that copy as the setting says.
`cx repo duplicates` says what is known of the repository of each copy
([protected-repositories.md](protected-repositories.md)).

A **category** is an artifact too. One that two repositories carry is listed by
`cx repo duplicates` (as a `category artifact`) and said at the end of every index
run, like any other UID in two folders; the copy of the repository that comes first
in `repos.json` is the one whose commands run. It is never refused, whatever the
setting says, and no index command fails for it: a repository may carry a copy of a
category on purpose (the repository of a site, for example), and refusing it would
stop every command of that category. `--fix` asks about it, and Enter skips it;
`--remove_identical` leaves it where it is. When the two copies differ, the list
says so - then the commands that run may not be the ones you are editing.

**A link is not followed out of its repository.** A repository whose content
somebody else writes - a clone that is pulled, a repository people push into - can
hold links. A folder of a category or of an artifact, a folder on the way to them,
or a meta file (`_cmeta.*`, `_desc.*`, the `_cmr.yaml` of the repository) that is a
symbolic link - on Windows also a junction - whose real place lies outside the
repository's own folder is not read: followed, it made another repository's
artifacts records of this one, with this one's label and readers, and gave any
file of the machine that parses as YAML or JSON back as a description. The
`subdir` of a `_cmr.yaml` is held to the same rule: a folder inside the repository.
The index leaves such an entry out, says so in one `cMeta warning:` line per
repository in the run that meets it, and lists it in `links_left_out` of its
answer:

```bash
cx repo links                # every repository that holds such links: each link, what it is, where it leads
cx repo links <repo>         # one repository
```

An artifact whose folder or `_cmeta` is such a link is no artifact of the
repository; one whose `_desc` is such a link stays, without its description
(`load_files` answers `left_out` in the place of `data`). Nothing is written or
removed through such a link either: `update`, a `_desc` change, `add`, `rm`,
`mv`, `cp` and `cx repo plug` refuse, and say the path. A link that stays inside
its repository is followed as ever, and so is a repository whose own folder is
reached through a link (real places are compared). Two repositories are not
walled, the two that are this machine's own: the engine's internal repository (an
installer may link its files into a store of its own) and the home's own
repository, `local` - nobody pulls it or pushes into it, and a state or a cache of
it may be kept on another disk through a link. (`mv` does not carry a link that
leaves its repository into the home's own: it refuses and names the link; `cp`
leaves such links out.) To have what a link names in any other repository, put
the files themselves there, or plug the place it leads to as a repository of its
own, then `cx repo reindex <repo>`. Not covered: a
hard link (it has no other place), a file system mounted inside a repository, and
an entry replaced by a link between the look and the read. An index that an engine
from before this rule wrote is built again, whole, by the first start of an engine
that has it (one `cMeta info:` line says so), once.

**What a repository brings is data.** A file of an artifact that is loaded by
name (`--load_files`, `load_files` of `read` and `find`) is loaded as data - JSON,
YAML, text - whatever its ending: a `.pkl` or `.pickle` is not unpickled (loading
one runs what it holds) and answers `left_out` with the reason. What a module of
the engine keeps for itself - the cache of the browse page, its file index, its
trash - is an artifact of the home's own repository (`local`), found there by the
repository's folder and UID and made there when it is missing: an artifact of the
same name in another repository is never taken, and is said once in a `cMeta
warning:` line. Code of your own asks the same way:
`cm.own_artifact('cache', '<name>')` answers `path`, `created` and `look_alikes`.
The engine's index (`<CMETA_HOME>/index/*.pkl`) is the home's own and is no file
of a repository. A repository that brings a category brings code, by design: plug
only the repositories whose categories you would run.

`cx --reindex` rebuilds every index file from scratch — after a `CMETA_HOME`
wipe, a bulk change across repositories, or when in doubt. It's safe, idempotent
and typically fast. Categories that set `no_index: true` in their `_cmeta.yaml`
are always found by filesystem scan and are never written to the index.

Task-level content caches produced by workflows live under the `cache`
category and are managed separately:

```bash
cx cache show                # list cache entries with their state (with --tags= filters; --state=failed,broken)
cx cache classify            # the states as an API result: ok, running (built by another process), crashed
                             #   (a dead attempt), failed (the last attempt's error), broken (no usable result)
cx cache clean               # remove the crashed entries; --failed, --broken, --unfinished, --all --force
cx cache show --duplicates   # only the usable entries that answer the same requests, group by group, newest first
cx cache clean --duplicates  # keep the newest entry of each such group, remove the others
cx cache delete <alias-or-uid>   # waits for a running attempt and fails while it goes on
```

The task engine of cmeta-aops resumes a crashed, failed or broken entry in place when the
same request comes again, never serves a failed one, and waits for a running one (see the
cmeta-aops documentation, "The cache entry of a run").

Two usable entries are **duplicates** when no request can tell them apart: the same name
(the alias without the UID at its end), the same task, the same tags (the state tags
aside), the same parameters and the same path - a path inside the entry's own folder, such
as the `tool_path` of a tool installed into its entry, counts as the same in both. An entry
with a name of its own, such as the build workspace of a program
(`task--program--<program>`), is found by that name and is nobody's duplicate. Duplicates
come from a run with `--new`, or from identical requests that ran at once before
cmeta-aops 0.45. The task engine takes the newest of them (the time
of creation in the entry's meta); `show --duplicates` prints each group in that order and
says which entry stays, `clean --duplicates` removes the older ones and nothing else.
What was installed into a removed entry is set up again when a request needs it.

Reproducibility helpers:

```bash
cx <category> <command> ... --repro    # writes cmeta-repro-input.json / -output.json
cx <category> <command> ... --dump     # writes cmeta-ctx.json (full ctx)
```

---

## 12. Scaling a category to very many artifacts

A category normally stores each artifact as one directory directly under
`<repo>/<category>/`. That is fine for hundreds of artifacts. At tens or
hundreds of thousands it stops being fine: filesystems slow down with huge flat
directories, and the per-category index pickle grows until loading it costs
more than the lookup saves.

Two independent mechanisms handle this — **sharding** (spread artifacts into
sub-directories) and **`no_index`** (don't index the category at all). They can
be used separately or together.

### 12.1 Sharding — `sharding_slices`

`sharding_slices` is a list of integers that splits the artifact's directory
name into nested sub-directories. Each number is how many characters to take
for that level:

```yaml
# in the category's _cmeta.yaml
sharding_slices: [2, 2]
```

```
shard_name('example', [2, 2])  ->  ex/am/example
```

so the artifact lands at `<repo>/<category>/ex/am/example/` instead of
`<repo>/<category>/example/`. With `[2, 2]` you get at most 256×256 leaf
directories at two levels, which keeps any single directory small.

The **name being sharded is the artifact's alias** — or its UID when the
artifact has no alias. That is what makes the "by year" layout work: if your
aliases are date-prefixed (as the `note` category's are, e.g.
`20260802.my-note`), then

```yaml
sharding_slices: [4, 2]
```

gives `2026/08/20260802.my-note` — artifacts grouped by year, then month.

Names shorter than the slices are padded with underscores so the depth stays
predictable:

| Alias | `sharding_slices` | Path |
|-------|-------------------|------|
| `example` | `[2, 2]` | `ex/am/example` |
| `example` | `[3, 2]` | `exa/mp/example` |
| `example` | `[1]` | `e/example` |
| `ab` | `[2, 2]` | `ab/__/ab` |
| `a` | `[2, 2]` | `a_/__/a` |
| `20260802.my-note` | `[4, 2]` | `2026/08/20260802.my-note` |

**Where to declare it.** Two places, with the repo winning:

```yaml
# 1. On the category (default for every repo) — <repo>/category/<name>/_cmeta.yaml
sharding_slices: [2, 2]
```

```yaml
# 2. On a repo, per category UID (overrides the category default) — _cmr.yaml
sharding_slices:
  <category-uid>: [4, 2]
```

The per-repo form lets one repo shard a category deeply while another keeps it
flat — useful when only your bulk-data repo has the volume problem.

**What cMeta handles for you.** `create`, `move`/`copy` and `delete` all apply
the same sharding when computing paths, the index record stores
`sharding_slices_num` so lookups know how deep to look, and deleting an
artifact prunes shard directories that have become empty. You keep referring to
artifacts by `alias` / `UID` / `alias,UID` exactly as before — the layout is an
implementation detail.

> Change `sharding_slices` only on an empty (or freshly migrated) category.
> Existing artifacts are **not** relocated automatically, and the old paths
> won't match the new scheme.

### 12.2 Skipping the index — `no_index`

```yaml
# in the category's (or artifact's) _cmeta.yaml
no_index: true
```

Artifacts of a `no_index` category are never written to
`<CMETA_HOME>/index/<category>.pkl`. Lookups fall back to scanning the
filesystem (`Repos.find_in_file_system`), which still supports wildcards on the
alias.

Use it when:

- the category holds so many artifacts that maintaining and loading the index
  costs more than it saves;
- artifacts are created and deleted constantly (logs, scratch results), so the
  index would be rewritten continuously;
- the artifacts are managed by something outside cMeta and the index would go
  stale anyway.

The trade-off: **you rely on the alias (or the directory layout) to find
things**, so aliases must be unique and predictable within the category — the
index is what normally makes UID lookups fast. Filesystem scanning is slower
for broad queries but avoids the index entirely, which is the point.

`cx --reindex` skips these categories, and a lookup can skip them explicitly
with `skip_non_indexed` (exposed by `cx utils find_by_cid --skip_non_indexed`).

### 12.3 Combining them

Sharding and `no_index` solve different halves of the problem and compose well:
sharding keeps the *filesystem* fast, `no_index` keeps the *index* from
becoming the bottleneck. A large archive category with date-prefixed aliases
might use both:

```yaml
sharding_slices: [4, 2]   # <category>/2026/08/<alias>/
no_index: true            # find by scanning, alias is the key
```

---

## 13. Where to look next

Other guides ([documentation index](README.md)):

- Why cMeta exists and its design principles: [motivation.md](motivation.md)
- Installing and verifying: [installation.md](installation.md)
- Error handling and debugging: [error-handling.md](error-handling.md)
- Async use and concurrency:
  [async-and-concurrency.md](async-and-concurrency.md)
- The `config` category in depth: [configuration.md](configuration.md)
- Connecting to the cTuning.ai platform: [ctuning-ai.md](ctuning-ai.md)
- Lineage, publications and citation: [history.md](history.md)

Source of truth in the code:

- Framework agent guide: [`AGENTS.md`](../AGENTS.md)
- Add-a-plugin walkthrough for AI agents:
  [`.claude/skills/add-plugin/SKILL.md`](../.claude/skills/add-plugin/SKILL.md)
- Base commands (source of truth for signatures): `cmeta/category_api_v1.py`
- Alias/UID parsing: `cmeta/utils/names.py`
- Repo/index internals: `cmeta/repos.py`
- Global config & CLI aliases: `cmeta/config.py`
