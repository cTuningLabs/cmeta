# Project status

**A research and prototyping project by Grigori Fursin and cTuning Labs, in active development.** It is not a
supported product: it is used daily by its author and improved step by step.

- **Releases.** Frequent and small: 35 releases from November 2, 2026 (0.38.0) to December 16, 2026 (0.49.0). Each
  says what changed in [CHANGELOG.md](../CHANGELOG.md); the documentation of each release, with the Python API, is
  built at [cTuning.ai/project/cmeta/releases](https://cTuning.ai/project/cmeta/releases/).
- **Compatibility.** Changes are made by extension: an existing command, flag, key or returned value keeps its
  meaning, and new ones are added beside it ([design-concepts.md](design-concepts.md)). Each release is also tested
  as an upgrade in place of an older release from PyPI ([releasing.md](releasing.md), step 3).
- **Where it runs.** Linux, Windows and macOS, with Python 3.9 to 3.15 ([installation.md](installation.md)).
- **Scope.** The design goal is a small, uniform core that people and AI agents extend through content
  repositories and skills, **not** a big feature surface. The reusable automations (tools, tasks, programs, compute
  targets) are in [cMeta AOps](https://github.com/cTuningLabs/cmeta-aops).
- **Known defects** and rough edges that are understood but not yet fixed are tracked in
  [known-issues.md](known-issues.md).

cMeta also takes a first pass at co-developing the framework itself together with AI agents (see the shipped
[skills](../.claude/skills/), the `ctx` dictionary, and the uniform `access()` interface documented in
[`using-cmeta.md`](using-cmeta.md)).

**You're very welcome to try it, fork it, build on it — and to send a pull request.** Contributing is deliberately
low-ceremony: Apache 2.0, no CLA to sign, and a one-flag `git commit -s` sign-off (DCO) that certifies you have the
right to submit the change. See [`CONTRIBUTING.md`](../CONTRIBUTING.md) — the whole flow is five steps.

Bug reports and questions via GitHub issues are welcome too; I answer when I can. Large new-feature proposals are
best raised as an issue first, since the design goal is a small core. If you're building something interesting on
top of cMeta, do reach out via [my page](https://cTuning.ai/@gfursin). A vulnerability or a leaked secret is never
reported in a public issue: see [SECURITY.md](../SECURITY.md).
