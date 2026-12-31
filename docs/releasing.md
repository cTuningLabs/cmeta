# Releasing cMeta

The release procedure of the `cmeta` package, for maintainers. People and AI agents follow the same steps:
[`AGENTS.md`](../AGENTS.md) points here, so does the agent skill `release-cmeta`
(`.claude/skills/release-cmeta/`).

**Who does what.** The maintainer picks the version, merges into `main`, uploads to PyPI and decides
when users are told about the new version. An agent prepares everything else, on request, and never does
those four steps on its own.

| Step | Who |
|---|---|
| 1. Check that `dev` is ready | agent or maintainer |
| 2. Bump the version | agent or maintainer |
| 3. Build check | agent or maintainer |
| 4. PR `dev` → `main` | agent opens it, **the maintainer merges** |
| 5. Tag and GitHub release, fast-forward `dev` | agent or maintainer |
| 6. PyPI upload | **the maintainer** (PyPI token) |
| 7. Docs | maintainer |
| 8. Tell `cx --version` about it | **the maintainer** decides; anyone can make the change |

Below, `X.Y.Z` is the new version, `YYYY-MM-DD` / `YYYYMMDD` the release date.

---

## 1. Check that `dev` is ready

```bash
git switch dev && git pull --ff-only
python -m pytest tests                                         # all pass: on Windows, macOS and Linux
```

**The maintainers' own machines decide.** The whole suite, the tests of protected repositories included, passes at
the commit to be released on Windows, macOS and Linux, with the oldest and a current Python on each. Those tests need
PyNaCl (`pip install "cmeta[secure]"`) and take most of the time.

**The core tests also pass as on a fresh machine**, before the push: a machine with nothing of its user finds what the
maintainers' machines hide, such as a test that needs a library or a git name that is always there. That is a fresh
container on Linux; a new Python, an empty user folder and a temporary folder below it on Windows and macOS. cMeta is
installed there with `pip install .[all]`, without `secure`. What GitHub finds and this run did not becomes a condition
of this run.

**GitHub is a small last look.** `test-core.yml` starts by itself for a pull request to `main` (step 4) and covers Linux
and Windows with Python 3.9 and 3.15, each shared out over four machines, without the tests of protected repositories.
By hand on another branch: `gh workflow run test-core.yml --repo cTuningLabs/cmeta --ref <branch>`. `test-protection.yml`
can run the protected ones there too, on request (Python 3.14; it takes hours). A failure there is read and explained
before the release; a job that got no machine is not one.

The release tests of step 3 are skipped here: they need the bumped version.

## 2. Bump the version

One commit on `dev`. `cmeta/version.py` is the single source of the package version; the other files
carry it for people and for other tools:

| File | Change |
|---|---|
| `cmeta/version.py` | `__version__ = "X.Y.Z"`, `__release_date__ = "YYYY-MM-DD"` (`pyproject.toml` reads the version from here) |
| `cmeta/versions.json` | append `{"version": "X.Y.Z", "version_date": "YYYYMMDD"}` |
| `CHANGELOG.md` | `## DEV VERSION (...)` → `## X.Y.Z` |
| `CITATION.cff` | `version`, `date-released` |
| `docs/history.md` | the BibTeX `version = {X.Y.Z}` (and `year`) |
| `docs/installation.md` | the pinned examples (`cmeta[server]==X.Y.Z`, `cmeta==X.Y.Z`) |
| `docs/en/index.rst`, `docs/en/api/index.rst` | the version in their titles (the docs build regenerates both from `version.py`) |
| `cmeta/internal-repo/_cmr.yaml` | `version`, `version_date` |

Then look for anything left behind; only history should still name the previous version:

```bash
git grep -n -F "<previous version>" -- . ':!CHANGELOG.md' ':!cmeta/versions.json' ':!uv.lock'
```

## 3. Build check

Nothing is published here. Remove `build/`, `dist/` and `cmeta.egg-info/` first, because `uv build` adds
to `dist/` and does not clean it:

```bash
uv build                  # dist/cmeta-X.Y.Z.tar.gz, dist/cmeta-X.Y.Z-py3-none-any.whl
uvx twine check dist/*    # PASSED for both
```

Run twine with `uvx`, in its own environment, not with `uv run twine`. `uv run` first syncs `.venv` with
`uv.lock`. The lock pins an older `packaging` than recent twine needs, and twine then fails with
`ImportError: cannot import name 'errors' from 'packaging'`.

Then the release tests with that wheel - the suite of step 1 skips them: an older cMeta from PyPI indexes a
home, the wheel is installed over it the way users upgrade (`pip` into a venv, `uv tool install --force`), and
its first command must find what the new engine brings, with no reindex by hand. They need the network and
`uv`, and take a few minutes:

```bash
CMETA_RELEASE_TESTS=1 CMETA_RELEASE_WHEEL=dist/cmeta-X.Y.Z-py3-none-any.whl python -m pytest tests/release_tests -q -rs
```

(On Windows cmd, `set` the two variables first.) A release is checked against the installations people really
have, not only against a fresh home: 0.38.7 shipped a new built-in page that every upgraded installation
reported as "not found" until `cx repo reindex internal`, because the unit tests only ever ran the new engine
in a fresh home. The engine tells an upgrade by the version, so the tests need the bumped wheel: the case of the
release before is the one that matters. Run them on at least two operating systems (`cx task run test-on-hosts`
of cMeta AOps runs them on the fleet).

## 4. PR `dev` → `main`

```bash
git commit -s -m "cMeta vX.Y.Z"           # sign-off: a DCO check runs on every PR
git push origin dev
gh pr create --repo cTuningLabs/cmeta --base main --head dev \
  --title "YYYYMMDD - cMeta vX.Y.Z: <what is new, in a few words>" --body "<summary; see CHANGELOG.md>"
gh run list --repo cTuningLabs/cmeta --workflow test-core.yml --limit 1   # then: gh run watch <id> --repo cTuningLabs/cmeta
```

GitHub's tests start with the pull request, and again with every push to `dev` while it is open. All pass before the
merge.

The maintainer merges it with a **merge commit**, not a squash, so that `dev` only needs a
fast-forward afterwards.

## 5. Tag and GitHub release

After the merge:

```bash
sha=$(gh pr view <PR number> --repo cTuningLabs/cmeta --json mergeCommit --jq .mergeCommit.oid)
gh release create vX.Y.Z --repo cTuningLabs/cmeta --target "$sha" \
  --title "cMeta vX.Y.Z: stable release" \
  --notes "See https://github.com/cTuningLabs/cmeta/blob/main/CHANGELOG.md#xyz ."
git fetch origin && git switch dev && git merge --ff-only origin/main && git push origin dev
```

`#xyz` is the version without its dots: `## 0.32.4` is `#0324` on GitHub.

## 6. PyPI upload

From the released commit (`dev` after step 5 is that commit) and a clean tree. The maintainer runs this,
with their PyPI token:

```bash
git describe --tags --exact-match    # vX.Y.Z
# remove build/, dist/ and cmeta.egg-info/
uv build
uvx twine check dist/*
uvx twine upload dist/*
```

Check: <https://pypi.org/project/cmeta/X.Y.Z/> exists, and `pip install "cmeta==X.Y.Z"` in a fresh
environment, then `cx --version`, prints `X.Y.Z`.

## 7. Docs

```bash
pip install -r docs/requirements.txt
python docs/build_docs.py --build --docs-dir docs/en --cmeta-dir cmeta --site-dir <site dir>
```

The build writes the HTML of this version and its `_cmeta.yaml` stamp, which the cTuning.ai releases page
reads. It also rewrites the tracked `.rst` files under `docs/en/`; commit them on `dev` only if
`git status` shows that their text changed.

## 8. Tell `cx --version` about it

`cx --version` asks the cTuning.ai API (`default_ctuning_api`, command `get-last-cmeta-version`) for the
latest version. It warns when the installed one is older. The site answers the newer of two versions:
the cMeta that the site itself runs on, and `cmeta_last_version` of the site's settings when that names
a newer one.

This is deliberate: users are told to update only when the maintainer says so, and only **after** the
PyPI upload. Before it, `cx --version` would tell people to update to a version that pip cannot find.

- **The usual way: upgrade the site.** After the PyPI upload, upgrade the cMeta that the cTuning.ai site
  runs on and restart the site. It then announces the version it runs on; nothing else is set (0.47.0
  was announced this way).
- **Or announce without upgrading the site.** Set `cmeta_last_version: X.Y.Z` in the site's settings and
  restart the site; the setting is read when the server starts. Remove the line once the site itself
  runs that version.
- **Check.**

  ```bash
  python -c "import requests; print(requests.post('https://cTuning.ai/api/v1', json={'command': 'get-last-cmeta-version'}, timeout=10).json())"
  ```

  It should answer `last_cmeta_version: X.Y.Z`. An older install then prints
  `WARNING: Your cMeta version (...) is outdated.`, with the command that updates it.

## After the release

- `dev` equals `main` (fast-forwarded in step 5).
- The next change on `dev` opens `## DEV VERSION (X.Y.Z.1)` at the top of `CHANGELOG.md`.
- `cmeta/version.py` keeps `X.Y.Z` until the next release bumps it.
- cMeta AOps (`cTuningLabs/cmeta-aops`) has its own version, `CHANGELOG.md` and releases; this procedure
  does not cover it.
