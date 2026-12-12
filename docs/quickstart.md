# Try it in two minutes

```bash
curl -fLo uv-install.sh https://astral.sh/uv/install.sh   # uv, if you have none (Windows: see installation.md)
sh uv-install.sh
. "$HOME/.local/bin/env"                           # put uv on PATH in this shell
uv tool install "cmeta[server]"                    # cx / cmeta / cserver on PATH, in their own environment
                                                   # (no Python on the machine? add --python ">=3.9,<3.16": see installation.md)

cx --version                                       # the engine version and its home folder, ~/CMETA
cx repo get ctuninglabs@cmeta-aops                 # pull the reusable automations from GitHub
cx tool setup python                               # detect (or install) a tool and pin its version
cx program run test-nmm-c-cpu cpu                  # compile and run a small matmul benchmark
cx task run test-python -j                         # run a task; the trace shows every step it reused
cx app run cserver                                 # every web page as cards at http://127.0.0.1:8004
```

There is nothing to configure. Everything cMeta fetches or creates goes into one
folder, its home: `~/CMETA` (`%USERPROFILE%\CMETA` on Windows). To keep it
elsewhere, set `CMETA_HOME` to another path; `cx --version` always shows the home in
use, and `cx --print-home` prints its path alone, for scripts.

The web app answers on `127.0.0.1` alone until you tell it otherwise. Serving
it to your own phone, tablet, or another machine takes one flag, and one shared
password is enough to keep everyone else out:

```bash
cx config set cserver --meta.password="a passphrase of your own"   # ask once per browser
cx app run cserver --param.host=0.0.0.0 --param.port=8004          # reads the config at startup
```

See [`using-cmeta.md` §8.2.1](using-cmeta.md#821-a-shared-password-in-front-of-cserver)
for the other keys and for what this protection is and is not.

The same from Python:

```python
from cmeta import CMeta

cm = CMeta()
r = cm.access({'category': 'program', 'command': 'run', 'arg1': 'test-nmm-c-cpu', 'arg2': 'cpu'})
if r['return'] > 0:
    raise Exception(r['error'])
```
