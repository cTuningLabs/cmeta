# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

**See `AGENTS.md` for the canonical agent brief** — it covers setup, architecture,
conventions, and env vars. This file adds Claude-Code-specific notes only.

## Commands

```bash
pip install -e ".[dev]"            # editable install with dev extras (or [all])
python -m pytest tests             # full test suite
python -m pytest tests/test_utils_obj_parse_cmeta_core.py::test_name   # single test
flake8 cmeta                       # lint
python -m build                    # build wheel/sdist
```

The commands above are the cross-platform source of truth. The author keeps
local Windows `.bat` wrappers around them, but those are personal workflow and
are not tracked here — don't expect to find them in a clone.

## Architecture — the load-bearing shape

Everything funnels through **one dispatch surface**:
`CMeta.access({'category', 'command', ...})` in Python; `cx <category> <command>` on
the CLI. When adding functionality, extend it through categories / tasks /
`api_v1.py` hooks rather than side entry points. `cmeta/core.py` is the dispatch.

Key modules (`cmeta/`):
- `core.py` / `core_async.py` — `CMeta` class + `access()` dispatch.
- `category.py`, `category_api_v1.py` — find/load artifacts, invoke `api_v1.py` hooks.
- `repos.py` — `Repos`: index and resolve content repos and artifacts by alias / UID / tags.
- `packages.py` — `Packages`: detect tools/versions, auto-install Python packages.
- `cli.py` — CLI entry points wired in `pyproject.toml` `[project.scripts]`.
- `internal-repo/` — built-in categories (`app`, `asset`, `cache`, `category`,
  `config`, `docs`, `experiment`, `journal`, `log`, `note`, `repo`, `report`,
  `research`, `result`, `script`, `tests`, `utils`, `website`, `work`). Shipped
  as package-data.
- `version.py` — single source of truth for `__version__` (wired via
  `[tool.setuptools.dynamic]`; do not hard-code the version anywhere else).

Artifacts are identified by `_cmeta.json|yaml` (UID, category, tags, features)
plus a `_desc.yaml` automation pipeline (`uses` → `prepend`/`append`/`update`
referencing tasks by `alias,UID`) and an optional `api_v1.py` with `customize*`
hooks. This repo is the **framework/engine**; the artifacts it runs live in
separate content repos (e.g. `cmeta-aops`).

## Conventions worth repeating

- Runtime deps are intentionally minimal (pyyaml, requests, setuptools, wheel,
  tabulate, tqdm, packaging). Justify any new one. File locks are the
  engine's own `cmeta.utils.files.PathLock` (no `filelock`); processes and the
  host's memory and cores come from the standard library (no `psutil`).
- Preserve module docstring/copyright headers — never strip or rewrite them.
  New files get the standard header; new artifacts/categories record `authors`
  and `copyright` in their `_cmeta.yaml`. Full rule, including reuse and
  citation: `AGENTS.md` §5.1 and `NOTICE`.
- Python 3.9–3.15 supported; don't use newer-only syntax.
- Tests live in `tests/` as `test_*.py` (pytest config in `pyproject.toml`).
- This is the public Apache-2.0 framework — keep product vision/strategy prose
  out; public docs describe *functionality*.

## Git workflow — sign-off, `dev`, PR titles

The full rule is `AGENTS.md` §5.0; in short:

- **Every commit is signed off: `git commit -s -m "…"`.** The `-s`/`--signoff`
  flag appends the DCO `Signed-off-by:` line required by `CONTRIBUTING.md` and
  the `DCO` file. This applies to commits an agent makes on the author's behalf
  exactly as it does to the author's own. A DCO check runs on every pull request
  and an unsigned commit blocks the merge. Repair before pushing:
  `git commit --amend -s --no-edit` (last commit) or
  `git rebase --signoff <base>` (a range).
- **The maintainer, and AI agents working for the maintainer, commit on `dev`.**
  `git switch dev && git pull --ff-only`, then commit and push to `dev`. One pull
  request `dev` → `main` carries the work; the maintainer merges it with a merge
  commit (not a squash), and `dev` is then fast-forwarded to `main`
  (`docs/releasing.md`). Never push to `main`.
- **Agents commit and push only when the maintainer explicitly says so.** Develop
  and test, leave the changes uncommitted, show what changed, and wait for a
  go-ahead for that piece of work. The same holds for pull requests, branch
  deletions, tags and releases. Several sessions may share one working copy:
  check `git status` and stage only your own files.
- **Everyone else branches from `dev` as `YYYYMMDD-<short-branch-name>`** —
  creation date, then a short kebab-case topic (e.g.
  `20260808-fix-repo-resolution`) — and opens the pull request into `dev`.
- **PR titles are `YYYYMMDD - <Title of PR>`** — date, spaced hyphen,
  human-readable title, e.g.
  `20260808 - Fix repo resolution for mixed-case aliases`
  (`gh pr create --title "20260808 - …"`). For `dev` → `main`, use the day the
  PR is opened; for a dated branch, the date of its prefix.

## Resolution & reindex — two things to internalize

- **`alias,UID` references are the recommended form.** When both are given,
  the **UID is authoritative** and the alias is advisory. This makes references
  rename-safe. Categories declare cross-category deps via `uses_categories:` in
  `_cmeta.yaml` and dereference at runtime as
  `self.cmeta['uses_categories']['<name>']`.
- **Fast index lives at `<CMETA_HOME>/index/<category>.pkl`.** cMeta keeps it
  fresh automatically on `create`/`update`/`delete` and on `cx repo` ops. If
  artifacts were touched outside cMeta (manual move, `git pull`, hand-edited
  YAML, wiped `CMETA_HOME`), reindex — but pick the narrowest command:
  `cx <cat> index <repo>:<artifact>` for a single hand-made (`mkdir`-ed) folder,
  `cx <cat> update <repo>:<artifact>` after editing an existing artifact's
  `_cmeta.*` meta, and `cx --reindex` (whole-home, slow) only as a last resort.
  Payload-only edits (`api/`, `files/`, `src/`, `_desc.yaml`) need no reindex.
  Categories with `no_index: true` are always found by filesystem scan.

## Debug env vars

`CMETA_DEBUG=1`, `CMETA_LOG=DEBUG|INFO`, `CMETA_LOG_FILE=<path>`,
`CMETA_FAIL_ON_ERROR=yes`, `CMETA_VERBOSE=yes`.

## More context

- User-facing walkthrough (repos, plugins, artifacts, reindex):
  `docs/using-cmeta.md`
- Releasing a version: `docs/releasing.md` (skill `release-cmeta`)
- Skills in `.claude/skills/<name>/SKILL.md`: `add-plugin`, `add-cserver-plugin`
  (a `cserver.*` category that renders a page and runs on both the internal
  `cserver` app and the cTuning.ai site), `add-repo`, `use-cmeta-cli`,
  `use-cmeta-python`, `release-cmeta`, `sensitivity-and-access` (labels, the scope of a call,
  serving people through a door - `docs/sensitivity.md`)
