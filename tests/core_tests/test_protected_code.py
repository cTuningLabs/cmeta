"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Python files in a protected repository. cMeta does not load code from a sealed file, so the code of an artifact that
was sealed with the rest is not run - and nothing says so at the moment it should have run. What says it is the
moment of sealing: `cx protection protect` warns with the number of Python files it finds sealed, and the status
counts them (code_sealed).

Throwaway keys and made-up names only. The story runs once, in a cMeta home of its own under pytest's temporary
folder; every step is a process of its own.

    python -m pytest test_protected_code.py -q -p no:cacheprovider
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
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def cx(self, *args):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                           stderr = subprocess.STDOUT, env = e, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def status(self, repo):
        rc, out = self.cx('protection', 'status', repo, '--unattended', '-j')
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return json.loads(tail[tail.index('{'):]).get('status') or {}
        except ValueError:
            return {}


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('protected-code')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-code': '5f60718293041526', 'r-data': '6071829304152637'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (GPU, CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0

    for repo in ('r-code', 'r-data'):
        rc, out = home.cx('demo.gpu', 'add', repo + ':one', '-q')
        assert rc == 0, out
        write(box / repo / 'demo.gpu' / 'one' / 'notes.md', 'a note\n')
    write(box / 'r-code' / 'demo.gpu' / 'one' / 'run.py', 'print("made-up code")\n')
    write(box / 'r-code' / 'demo.gpu' / 'one' / 'src' / 'more.py', 'X = 1\n')
    write(box / 'r-code' / 'demo.gpu' / 'one' / 'happy.txt', 'not code, though its name ends with py\n')

    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    said = {}
    for repo in ('r-code', 'r-data'):
        rc, out = home.cx('protection', 'protect', repo, '--for=t-machine')
        assert rc == 0, out[-300:]
        said[repo] = out
    return {'box': box, 'home': home, 'said': said}


def test_protect_says_how_many_python_files_it_sealed(story):
    line = [l for l in story['said']['r-code'].splitlines() if 'Python file(s) are sealed' in l]
    assert len(line) == 1 and line[0].startswith('cMeta warning: 2 Python file(s)'), story['said']['r-code'][-600:]
    assert 'not protected' in line[0]


def test_a_repository_without_code_gets_no_such_warning(story):
    assert 'Python file' not in story['said']['r-data']


def test_the_status_counts_them(story):
    home = story['home']
    assert home.status('r-code').get('code_sealed') == 2
    assert home.status('r-data').get('code_sealed') == 0


def test_the_files_are_sealed_as_any_other(story):
    one = story['box'] / 'r-code' / 'demo.gpu' / 'one'
    assert (one / 'run.py.fpk').is_file() and not (one / 'run.py').exists()
    assert (one / 'src' / 'more.py.fpk').is_file()


def test_written_back_they_are_counted_no_more(story):
    home = story['home']
    rc, out = home.cx('protection', 'unprotect', 'r-code', '--unattended', '-q')
    assert rc == 0, out[-300:]
    one = story['box'] / 'r-code' / 'demo.gpu' / 'one'
    assert (one / 'run.py').read_text() == 'print("made-up code")\n'
    assert not home.status('r-code').get('code_sealed')
