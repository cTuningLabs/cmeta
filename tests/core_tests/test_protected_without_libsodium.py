"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Protected repositories on a Python that reaches no libsodium (no PyNaCl of cmeta[secure], no system library):
nothing fails. Plain repositories answer as before; a protected repository stays locked, which is hidden; and where
something tries to open one - the machine's own keys (CMETA_PROTECTION_AUTO=yes), keys handed with a call - ONE line
says so and names the cure. A command that cannot work without it (protect, unprotect, a status that opens) says
what to do and changes nothing; a status that opens nothing still counts.

The repository is sealed first, with libsodium; a Python without one is then stood for by
CMETA_PROTECT_PROVIDER=ctypes with CMETA_LIBSODIUM naming a file that is no library. Throwaway keys and made-up names
only. The whole story runs once, in a cMeta home of its own under pytest's temporary folder (the home in use is never
read or written); each test looks at one thing it left.

    python -m pytest test_protected_without_libsodium.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import subprocess
import sys

import pytest

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
HINT = 'cmeta[secure]'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# keys handed with a call (as a site server hands them): opened here with libsodium, then the same call in a process
# that reaches none any more - counts only are said
HANDED = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm)
ask = lambda: len(cm.access({'category': 'demo.note', 'command': 'find', 'protection_keys': keys, 'con': False}).get('artifacts') or [])
with_sodium = ask()
pr._sodium = None
pr._no_sodium.append('this test took it away')
without = ask()
again = ask()
keys = None
print('COUNTS ' + json.dumps([with_sodium, without, again]))
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self, auto = False, more = None):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        e.update(more or {})
        return e

    def run(self, words, **kw):
        # the input is closed: a command that waited for a passphrase would end the test by its timeout
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(**kw), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, **kw):
        return self.run(['-m', 'cmeta'] + list(args), **kw)


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def found(out):
    """The aliases a `find -j` printed."""
    tail = out.rsplit('-' * 60 + '\n', 1)[-1]
    try:
        r = json.loads(tail[tail.index('{'):])
    except ValueError:
        return []
    return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts') or [])


def hints(out):
    return sum(1 for line in out.splitlines() if HINT in line)


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each command answered."""
    box = tmp_path_factory.mktemp('protected-no-libsodium')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: the repository of this test cannot be sealed (' + out[-200:] + ')')

    open_repo, shelf = box / 'r-open', box / 'r-shelf'
    write(open_repo / '_cmr.yaml', 'artifact: r-open,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(shelf / '_cmr.yaml', 'artifact: r-shelf,1b2c3d4e5f607182\ncategory: %s\n' % REPO_CATEGORY)
    write(open_repo / 'category' / 'demo.note' / '_cmeta.yaml',
          "artifact: demo.note,2c3d4e5f60718293\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % CATEGORY_CATEGORY)
    write(open_repo / 'category' / 'demo.note' / 'api' / 'v1.py', CATEGORY_CODE)
    for repo in (open_repo, shelf):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    for where, alias in (('r-shelf', 'alpha'), ('r-open', 'gamma')):
        assert home.cx('demo.note', 'add', '%s:%s' % (where, alias), '--meta.name=%s (made up)' % alias, '--tags=note,demo', '-q')[0] == 0
    write(shelf / 'demo.note' / 'alpha' / '_desc.yaml', 'text: a made-up description of alpha\n')
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    rc, out = home.cx('protection', 'protect', 'r-shelf', '--for=t-machine')
    assert rc == 0, out[-400:]

    write(box / 'not-a-library.bin', 'this is not a library')
    no = {'CMETA_PROTECT_PROVIDER': 'ctypes', 'CMETA_LIBSODIUM': str(box / 'not-a-library.bin')}
    files = lambda: sorted(p.relative_to(shelf).as_posix() for p in shelf.rglob('*') if p.is_file())

    s = {'files': files()}
    s['with'] = home.cx('demo.note', 'find', '-j', auto = True)
    s['without_auto'] = home.cx('demo.note', 'find', '-j', auto = True, more = no)
    s['without'] = home.cx('demo.note', 'find', '-j', more = no)
    s['load_sealed'] = home.cx('demo.note', 'load', 'alpha', '-j', auto = True, more = no)
    s['load_plain'] = home.cx('demo.note', 'load', 'gamma', '-j', auto = True, more = no)
    s['handed'] = home.run(['-c', HANDED])
    s['protect'] = home.cx('protection', 'protect', 'r-shelf', '--unattended', more = no)
    s['status'] = home.cx('protection', 'status', 'r-shelf', more = no)
    s['status_open'] = home.cx('protection', 'status', 'r-shelf', '--unattended', more = no)
    s['unprotect'] = home.cx('protection', 'unprotect', 'r-shelf', '--unattended', more = no)
    s['files_after'] = files()
    s['with_after'] = home.cx('demo.note', 'find', '-j', auto = True)
    return s


def test_with_libsodium_the_machine_key_opens_it_and_nothing_is_said(story):
    rc, out = story['with']
    assert rc == 0 and found(out) == ['alpha', 'gamma'] and hints(out) == 0


def test_without_libsodium_it_stays_locked_and_one_line_says_so(story):
    rc, out = story['without_auto']
    assert rc == 0 and found(out) == ['gamma'] and 'Traceback' not in out
    assert hints(out) == 1 and '1 protected repository stays locked' in out and 'libsodium' in out


def test_without_libsodium_nothing_is_said_when_nothing_tries_to_open(story):
    rc, out = story['without']
    assert rc == 0 and found(out) == ['gamma'] and hints(out) == 0


def test_without_libsodium_a_sealed_artifact_is_not_found_and_a_plain_one_loads(story):
    rc, out = story['load_sealed']
    assert rc == 16 and 'Traceback' not in out and hints(out) == 1

    rc, out = story['load_plain']
    assert rc == 0 and 'gamma (made up)' in out and 'Traceback' not in out


def test_keys_handed_with_a_call_open_nothing_without_libsodium(story):
    rc, out = story['handed']
    assert rc == 0, out[-400:]
    counts = json.loads([line for line in out.splitlines() if line.startswith('COUNTS ')][0][7:])

    # with libsodium both artifacts; without it the plain one alone, and the line is said once for the process
    assert counts == [2, 1, 1] and hints(out) == 1


def test_commands_that_need_it_say_what_to_do_and_change_nothing(story):
    for name in ('protect', 'status_open', 'unprotect'):
        rc, out = story[name]
        assert rc != 0 and 'libsodium' in out and 'Traceback' not in out, name
    assert story['files_after'] == story['files']

    # with libsodium again everything is as it was
    rc, out = story['with_after']
    assert rc == 0 and found(out) == ['alpha', 'gamma']


def test_a_status_that_opens_nothing_still_counts(story):
    rc, out = story['status']
    assert rc == 0 and 'protected' in out and 'sealed: 2' in out and 'Traceback' not in out
