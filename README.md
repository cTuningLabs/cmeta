[![License](https://img.shields.io/badge/License-Apache%202.0-green)](LICENSE)
[![PyPI version](https://badge.fury.io/py/cmeta.svg)](https://pepy.tech/project/cmeta)
[![Python Version](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://github.com/ctuninglabs/cmeta)
[![Test cMeta core](https://github.com/cTuningLabs/cmeta/actions/workflows/test-core.yml/badge.svg)](https://github.com/cTuningLabs/cmeta/actions/workflows/test-core.yml)
[![Author: Grigori Fursin](https://img.shields.io/badge/author-Grigori%20Fursin-1f6feb)](https://cTuning.ai/@gfursin)
[![Designed by a human, extended with AI](https://img.shields.io/badge/designed%20by%20a%20human-extended%20with%20AI-8a2be2)](https://cTuning.ai/@gfursin)

# cMeta (Common Meta Framework)

**cMeta** (also known as **cX**) is a small, free and open-source framework. It keeps the pieces of research and
engineering work (code, data, models, tools, workflows, AI agents, notes and results) as plain folders with one
metadata file each, linked to each other. One command, `cx`, or one Python call finds, runs and connects them.

It is for R&D that is **collaborative, reproducible, reusable, scalable, portable and sustainable**: work that
colleagues and their AI agents can pick up, run, understand and build upon years later. Reproducibility is improved
step by step, not solved: cMeta records the context of a run and does not promise the same result on every machine.

cMeta was architected and written from scratch by [Grigori Fursin](https://cTuning.ai/@gfursin). Since 2025 it is
extended, tested and automated together with AI agents that run through cMeta itself, and every artifact records
who made it (the `generator` field of its metadata): **designed by a human, extended with AI**.

## Who it is for

- **People who share research or engineering work**: a colleague plugs in a repository and runs it.
- **Teams that build and measure software on many systems**: the same commands on Linux, Windows, macOS and Android.
- **People who work with AI coding agents**: an agent uses the same interface as a person.
- **Organizations that keep knowledge beside the work**: labels on repositories, files sealed with a key.

## Start

```bash
uv tool install "cmeta[server]"        # cx / cmeta / cserver on PATH, in their own environment
cx --version                           # the engine version and its home folder, ~/CMETA
cx repo get ctuninglabs@cmeta-aops     # pull the reusable automations from GitHub
```

## Where everything else is

| You want to ... | Go to |
|---|---|
| install without `uv`, or another way | the [interactive installer](https://cTuning.ai/project/cmeta/cmeta.install/) for your system |
| try more commands in two minutes | [docs/quickstart.md](docs/quickstart.md) |
| learn it | [cMeta in ten steps](https://cTuning.ai/project/cmeta/cmeta.tutorial/), then the courses [cMeta: from 0 to 1](https://cTuning.ai/project/cmeta/cmeta.course/) and [cMeta AOps: from 0 to 1](https://cTuning.ai/project/cmeta/cmeta.aops.course/) |
| read the guides | [docs/](docs/README.md); built for every release, with the Python API: [releases](https://cTuning.ai/project/cmeta/releases/) |
| see what you can run today | [cMeta AOps](https://github.com/cTuningLabs/cmeta-aops): [tools](https://cTuning.ai/project/cmeta/cmeta.tools/), [tasks](https://cTuning.ai/project/cmeta/cmeta.tasks/), [programs](https://cTuning.ai/project/cmeta/cmeta.programs/), [targets](https://cTuning.ai/project/cmeta/cmeta.targets/) |
| see what changed, and how the project is run | [CHANGELOG.md](CHANGELOG.md), [docs/project-status.md](docs/project-status.md), [known issues](docs/known-issues.md) |
| know what is protected, and what is not | [sensitivity labels](docs/sensitivity.md), [sealed files and keys](docs/protection.md), [protected repositories](docs/protected-repositories.md), [SECURITY.md](SECURITY.md) |
| point an AI agent at the project | [AGENTS.md](AGENTS.md) and [llms.txt](llms.txt) |
| see all of it on one page | [cTuning.ai/project/cmeta](https://cTuning.ai/project/cmeta) |

## License, contributing, security

- **License.** Apache 2.0 — see [LICENSE](LICENSE). This project may include minor functionality reused from
  [MLCommons CK/CM](https://github.com/mlcommons/ck), developed by the same author and licensed under the same
  Apache 2.0 terms. Copyright (C) 2025–2026 [Grigori Fursin](https://cTuning.ai/@gfursin) and
  [cTuning Labs](https://cTuning.ai).
- **Reuse.** Keep the copyright and attribution notices and reproduce the contents of [`NOTICE`](NOTICE) in your
  distribution, also when an AI agent or an LLM made the copy. How to cite: [docs/history.md](docs/history.md).
- **Contributing.** No CLA to sign: a one-flag `git commit -s` sign-off (DCO), see [`CONTRIBUTING.md`](CONTRIBUTING.md).
- **Security.** Do not report a vulnerability or a leaked secret in a public issue: see [SECURITY.md](SECURITY.md).
- **Author.** Created and developed by [Grigori Fursin](https://cTuning.ai/@gfursin) at cTuning Labs, as a research
  and prototyping project. cMeta is the next generation of the **Collective Knowledge** technology
  ([CK, now hosted by MLCommons](https://github.com/mlcommons/ck)): [docs/history.md](docs/history.md).
