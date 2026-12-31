# Common commands and tips

A short, practical cheatsheet for everyday work with the `cx` CLI. Full
explanations live in [using-cmeta.md](using-cmeta.md); this page is the
"what do I type?" reference.

`cx` is the short alias for `cmeta` — both accept the same arguments.

---

## Discovery — finding your way around

```bash
cx --help                        # framework help + all global flags
cx repo list                     # which content repositories are plugged in
cx category list                 # which categories (plugins) exist
cx <category> --help             # commands available in a category
cx <category> <command> --help   # flags/args for one command
cx --version                     # version + check for a newer release
cx --print-home                  # the path of the cMeta home, alone (for scripts)
```

Global CLI aliases: `add→create`, `rm→delete`, `ls→list`, `search→find`,
`mv→move`, `cp→copy`, `ren`/`rename`→`move`, `load→read`.

---

## `cx .` — work from the current directory

**The single biggest everyday time-saver.** Put `.` where the category would
go, and cMeta walks up from the current directory to detect the enclosing
**repo**, the **category**, and — if you are inside one — the **artifact**. No
more typing repo and category names when you are already standing in them.

Inside a **category** directory:

```bash
cd <repo>/log
cx . add xyz                 # create artifact 'xyz' here
cx . find                    # list artifacts in this category/repo
cx . find --tags=demo        # ...filtered by tags
```

Inside an **artifact** directory:

```bash
cd <repo>/log/xyz
cx . info                    # what am I standing in? (see below)
cx . load                    # print this artifact's meta
cx . update --meta.description="..."
cx .                         # no command -> defaults to 'info'
```

Pass an explicit category after `.` to override detection:
`cx . <category> <command>`.

### `cx . info` — the "where am I?" command

Prints the artifact path, its reference `{{{<category>::<alias>,<UID>}}}` (how
notes, memories and docs name an artifact - the browse and cref pages make it a
link), and the alias + UID of the artifact, its category and its repo — and
copies the reference to your clipboard:

```console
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

| Flag | Effect |
|------|--------|
| *(default)* | Copy the reference `{{{<category>::<alias>,<UID>}}}` to the clipboard. |
| `--cref` | The full **cRef** instead, as `cRef=<category>,<UID>::<alias>,<UID>` (what `info` printed up to 0.38.9). |
| `--clip-` | Don't touch the clipboard. |
| `--url` | Also print and copy a shareable **cRef URL**. |
| `--name` | Copy the artifact **name** instead of the cRef. |
| `--jf=<file>` | Write the full result (including complete metadata) as JSON. |

`cx <category> info <alias>` does the same without `cd`-ing anywhere.

---

## Artifacts

```bash
cx <category> ls                       # list all artifacts
cx <category> ls --tags=demo,gpu       # tag filter (AND-match)
cx <category> find <alias-or-uid>      # resolve from the index
cx <category> read <alias>             # print the artifact's meta
cx <category> info <alias>             # path + {{{cRef}}} (+ clipboard; --plain: category,UID::alias,UID without the braces, --qplain: the same in quotes; -b: that full reference in braces; --cref: cRef=...)

cx <category> add <alias> --tags=t1,t2 --yaml
cx <category> add <repo>:<alias> --meta.owner="me"
cx <category> add <alias> -dt             # today's date in front: 20261105.<alias> (--dt=20261001: that date)
cx <category> get <alias> -dt             # read 20261105.<alias>, or make it: one name whether it exists or not
cx <category> update <alias> --meta.description="..."
cx <category> tags <alias> --add=t1,t2 --remove=t3
cx <category> mv <alias> <new-alias>        # refused while a program uses its folder (a panel, a terminal, an AI session)
cx <category> migrate <alias> <new-alias>   # the same, plus a stub: the old alias keeps working
cx <category> reindex <alias>          # refresh its index record from its folder (nothing is written)
cx <category> rm <alias>
```

`find` is the best universal lister — unlike a bare `ls` it also prunes by tags
and other filters.

`-dt` adds nothing to an alias that already starts with a date — a day, a month, a
year, a day with a time, with dashes or not, the unknown part written with `x`
(`2026xxxx`, `202604xx`), a range (`2020-2022`) — and the date alone names an artifact
given no alias. A category whose meta says `dated_aliases: true` (the engine's `work`,
`note`, `journal`, `experiment` and `research`) warns about a new alias without a date
and keeps the alias as typed; `<category>_create_repo` in the `default` config
(`cx config set default --meta.work_create_repo=my-repo`) names the repository a category's
new artifacts go to when the command names none.

### Searching *across* categories

`cx <category> find` only looks in one category. To search everywhere — or when
you don't know which category something lives in — use a cRef with wildcards:

```bash
cx utils find_by_cid "config"            # bare name -> implicit '*::' -> search all categories
cx utils find_by_cid "*::*server*"       # any artifact containing 'server', any category
cx utils view_cref work::20261104.x      # the artifact's page (/cref/...) on this machine's cMeta server, in a browser
cx utils view_cref .                     # ... of the artifact of the current directory ({{{cRef}}}/file opens that file)
cx config set default --meta.cserver_url=http://my-laptop:8004   # where that server is (default http://127.0.0.1:8004);
                                                                 # --meta.browser=firefox: a browser that is not the default
cx utils find_by_cid "cserver*::*"       # everything in categories starting with 'cserver'
cx utils find_by_cid "*::*" --tags=demo  # ...and filter by tags
cx utils cref "cserver*::*"              # the same command under the name of what it takes (a cRef)
cx utils cref "{{{work::x,<UID>}}}/notes.md"   # a path inside the artifact, exactly as written (or work::x,<UID>/notes.md)
cx utils smart_cref "see {{{work::x,<UID>}}}"  # smart_find_by_cid: a cRef found inside a line of text
```

Prints the path of each match. Handy flags: `--tags=`, `--skip_non_indexed`
(skip `no_index` categories — faster), `--web` (decode a `cmeta:///?…` link),
`--ask` (prompt for the CID), `--far` (open the first hit in FAR).

This is how you find **related artifacts across categories** — e.g. a task, a
tool and a result sharing an alias or tag.

---

## UIDs

```bash
cx utils uid                 # 16-hex cMeta UID, also copied to the clipboard
cx utils uid --clipboard-    # print only
cx utils uuid                # UUID4
cx utils api_key             # a random API key + the line to paste (api_key 3 = three)
cx utils hash_password       # asks without echo -> the digest for a config password
```

Needed when you create an artifact by hand (`mkdir` + `_cmeta.yaml`) rather
than with `cx <category> add`. Afterwards, register it so it enters the index:

```bash
cx <category> index <repo>:<artifact>
cx <category> reindex <artifact>        # the same, and it also refreshes an artifact the index knows already
```

---

## Repositories

```bash
cx repo list
cx repo get cmeta://<name>                       # default cTuning zip mirror
cx repo get <alias> --url=https://github.com/<org>/<repo>
cx repo get <alias> --url=<git-url> --checkout=main
cx repo get <alias> --url=<git-url> --depth=1 --checkout=<branch>  # shallow: no older history
cx repo pull <git-url> --identity=<secret alias | <cat>::<art>/<key file> | key file>  # a clone with its own git identity, kept by the clone
cx repo get <alias> --path=<local-path> --local  # register an existing folder
cx repo pull <alias>
cx repo status <alias>
cx repo unplug <alias>                           # detach without deleting
cx repo reindex <alias>                          # re-read its _cmr.yaml and rescan its artifacts; other repos untouched
cx repo links [<alias>]                          # the links the index left out: a link is not followed out of its repository
cx repo space                                    # disk usage
cx repo exchange <alias> --with=<folder> [--dry_run]   # two copies of one repository give each other what each lacks, without git
cx repo entries <alias> [--check]                # the list of what this copy held (--check: what changed behind its back)
```

---

## Configuration

```bash
cx config show                                   # all config artifacts
cx config get <name>
cx config set <name> --meta.<key>=<value>        # deep-merges, creates if missing
cx config unset <name> --meta.<key>
```

Common ones: `default` (framework defaults), `task` (caches, version checks),
`cserver` (local web app), `ctuning_server` (platform access). See
[configuration.md](configuration.md).

---

## Index and cache

```bash
cx <category> index <repo>:<artifact>   # register ONE hand-made artifact
cx <category> reindex <artifact>        # refresh ONE record from its folder: a meta edited by hand, a folder
                                        #   renamed or copied in; nothing is written, stale aliases are dropped
cx <category> reindex                   # every artifact of the category (hand-made folders included)
cx repo reindex <repo>                  # ONE repository: its _cmr.yaml and its artifacts; the others untouched
cx repo reindex <folder> --take_identity   # register the name its _cmr.yaml says now (said, then asked; -f: no question)
cx <category> update <repo>:<artifact>  # refresh after editing its meta (rewrites the file: a new timestamp)
cx --reindex                            # rebuild everything (slow — last resort)

cx cache show [--state=ok,running,crashed,failed,broken]   # every entry with its state (the folder's lock, its
                                        #   tags, its result file): ok = a usable result; running = another process
                                        #   builds it; crashed = a dead attempt; failed = the last attempt's error;
                                        #   broken = the result unreadable or a recorded path gone
cx cache classify [--tags=...]          # the same as an API result ({'states': {uid: {'state', 'why', ...}}})
cx cache clean                          # removes the crashed entries; --failed, --broken, --unfinished (the three),
                                        #   --all --force; a running entry is never removed
cx cache show --duplicates              # the usable entries that answer the same requests (the same name without
                                        #   its UID, task, tags, parameters and path), group by group; the first of a
                                        #   group is the newest, the one a request takes
cx cache clean --duplicates             # keeps the newest entry of each group and removes the others (nothing else)
cx cache delete <alias-or-uid>          # waits for a running attempt (CMETA_LOCK_TIMEOUT) and fails while it goes on
```

`reindex` never touches a folder, and the only record it removes is that of an
artifact whose folder now holds another artifact (it says so): a folder it cannot
find, a meta it cannot read, or one UID in two folders is an error that leaves
the index as it was. Payload-only edits (`api/`, `files/`, `src/`, `_desc.yaml`)
need **no** reindex — the index tracks meta, not content.

One UID names one artifact: when `cx --reindex`, `cx repo reindex`, `pull` or `plug`
meets two folders with the same UID, the copy in the repository that comes first in
`repos.json` stays in the index (in one repository: the folder whose name sorts
first), the other is left out, and a `cMeta warning:` line names both. Remove one
or give it a UID of its own, then `cx repo reindex <repo>` for the repository of
the folder you changed. When the indexed copy goes, the one left out takes its
place at once. `cx repo duplicates` lists them and compares the copies;
`cx repo duplicates --fix` settles them one by one (a new UID for one copy, or one
copy moved to the trash). With `cx config set default --meta.duplicate_uids=error`
such an artifact cannot be used and the index commands end with an error until it
is settled ([using-cmeta.md §11](using-cmeta.md)). A category that two repositories
carry is listed and said in the same way, and never refused: the copy of the
repository that comes first is the one whose commands run.

A registered repository keeps the name it was registered with (`registered` in its
line of `repos.json`): a `_cmr.yaml` that names another UID after a pull is said in a
`cMeta warning:` line at every index run and is not taken; a new alias with the same
UID is found, and the scope of a call still means the repository by the registered
one; an alias or a UID that another registered repository has is not taken at all
(the home's own repository and the engine's come before every other).
`cx repo reindex <folder> --take_identity` registers what the file says now; `cx
repo duplicates` lists a folder left out for its UID and a repository under a
stand-in alias ([using-cmeta.md §7.9](using-cmeta.md)).

A link is not followed out of the repository it is in: a folder of a category or of
an artifact, or a meta file, that is a symbolic link (on Windows also a junction)
whose real place lies outside the repository's own folder is left out of the index,
said in one `cMeta warning:` line per repository, and listed by `cx repo links
[<repo>]`; a `_desc` that is such a link is not read, and nothing is written through
one. A link inside its repository is followed as ever, and so is every link in the
home's own repository, `local` ([using-cmeta.md §11](using-cmeta.md)).

Categories holding very many artifacts can spread them into sub-directories
(`sharding_slices`) and/or skip the index entirely (`no_index: true`) — see
[using-cmeta.md §12](using-cmeta.md#12-scaling-a-category-to-very-many-artifacts).

---

## Output, scripting and debugging

```bash
cx <cat> <cmd> --json                   # print the return dict (console output first!)
cx <cat> <cmd> --jf=out.json            # clean JSON to a file — use this in scripts
cx <cat> <cmd> --quiet                  # auto-accept prompts (unattended)
cx <cat> <cmd> --verbose                # verbose progress

cx <cat> <cmd> --debug                  # DEBUG logging + raise on first error
cx <cat> <cmd> --fail                   # raise on first error only
cx <cat> <cmd> --log_file=cmeta.log
cx <cat> <cmd> --pause_if_error         # keep the console open (double-clicked .bat)

cx <cat> <cmd> --repro                  # write cmeta-repro-input/-output.json
cx <cat> <cmd> --dump                   # write cmeta-ctx.json (full context)
cx <cat> <cmd> --home=<path>            # one-shot <CMETA_HOME> override
```

The **exit code equals the call's `return` value**; `16` is a soft "not found",
not a failure. Details and shell examples in
[error-handling.md](error-handling.md).

---

## Flag syntax

- Booleans: `--flag` (True), `--flag-` or `--no-flag` (False); `--flag=yes` / `--flag=no` (also true/false,
  on/off, 1/0) when the command annotates the parameter `bool` - any other word is an error. A parameter without
  the annotation gets the text as it is. A category can describe sensitive parameters of a command in its
  `_cmeta` (`cli_params`: a type, allowed values, a range) and the engine checks them (using-cmeta.md §3.5).
- Strings: `--key=value` (last wins). `--key value` is the flag `--key` and a
  positional `value`.
- Bare `key=value` works when the part before `=` looks like a key; other text
  with `=` (`"echo a=b"`, a URL with a query) and negative numbers (`-5`) are
  positional.
- `--` passes everything after it to the command untouched (`unparsed`), for
  the commands that read it.
- Lists: `--key,=v1,v2,v3` (note the comma on the *key*), or one whole item per
  flag with `--key+="a, b; c" --key+=d` (nothing in a value is split; a value
  given before without `+` becomes the first item).
- Environment of a run: `--env.+PATH=<dir>` (a `+` in front of the variable)
  adds `<dir>` to `PATH`; `--env.+PATH+=<d1> --env.+PATH+=<d2>` adds several.
  `--env.PATH+=<dir>` is a list, not an addition: `PATH` becomes `<dir>` alone.
- Nested: `--parent.child=value` → `{'parent': {'child': value}}`.
- Param files: `@input.yaml` / `@input.json` deep-merge into the params
  (`@@input.yaml` also deletes the file after reading).
- Hyphens and underscores are interchangeable (`--log-level` == `--log_level`).

---

## Handy one-liners

```bash
# Where am I, and copy the cRef to paste elsewhere
cx . info

# Everything in a category, newest metadata included
cx <category> find --json

# Point cMeta at your own git org for `cx repo get <name>` short-hand
cx config set default --meta.default_git=git@github.com:

# Move the big file/build cache off the system drive
cx config set task --meta.file_cache=/path/to/large/cache

# Run the local web app: http://127.0.0.1:8004/ shows every page of the server as cards
cx app run cserver

# The same list of pages in a terminal
cx cserver.projects pages

# Search every artifact of every plugged repository (the /browse page does the same in a browser)
cx cserver.browse query "tag:report after:2026-09-01"
cx cserver.browse query "" --repos=myorg@my-repo --cats=task --sort=updated
cx cserver.browse query "_desc:mlperf has:_desc.connections"   # words and _desc: qualifiers read every _desc
cx cserver.browse query "tag:report" --as_at=2026-06-30         # what was known on that day (dated records, else created)

# Serve it to your own devices, behind one shared password
cx config set cserver --meta.password="a passphrase of your own"
cx app run cserver --param.host=0.0.0.0 --param.port=8004
cx app run cserver --param.host=tailscale --param.port=8004     # through Tailscale alone (its address, asked at each start)
```

---

Related: [using-cmeta.md](using-cmeta.md) (full guide) ·
[error-handling.md](error-handling.md) · [configuration.md](configuration.md) ·
[documentation index](README.md)
