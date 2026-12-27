"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The index of a home that knew a repository BEFORE it was sealed. `cx protection protect` indexes its repository again,
so the index of the machine it runs on keeps the clear part of each meta alone. Another machine that had the plain
repository and gets the sealed one by a pull or a sync still holds the records its index wrote before - the whole
metas, in clear, in the index folder of its home. Nothing of them is served (a locked repository is hidden), but they
lie there until the repository is indexed again on that machine.

`cx protection status <repository>` counts such records (index_not_clear) and says the cure; `cx repo reindex
<repository>` is the cure.

Throwaway keys and made-up names only. The story runs once, in a cMeta home of its own under pytest's temporary
folder; every step is a process of its own.

    python -m pytest test_protected_index_of_another_home.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'
WORD = 'price-9c1e-made-up'                       # a value of the sealed metas alone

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
        rc, out = self.cx('protection', 'status', repo, '-j')
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return json.loads(tail[tail.index('{'):]).get('status') or {}
        except ValueError:
            return {}

    def index(self):
        return pathlib.Path(self.path) / 'index'

    def hits(self, word):
        """In how many files of the home's index the word is."""
        n = 0
        for root, dirs, files in os.walk(str(self.index())):
            for f in files:
                try:
                    n += word.encode('utf-8') in pathlib.Path(root, f).read_bytes()
                except OSError:
                    pass
        return n


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('protected-index')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-data': '7182930415263748'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (GPU, CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    for alias in ('one', 'two'):
        rc, out = home.cx('demo.gpu', 'add', 'r-data:' + alias, '--meta.price=%s %s' % (WORD, alias), '--tags=demo', '-q')
        assert rc == 0, out
    seen = {'plain': home.hits(WORD)}

    # the index as a home keeps it that knows the repository plain
    kept = box / 'index-of-before'
    shutil.copytree(str(home.index()), str(kept))

    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    rc, out = home.cx('protection', 'protect', 'r-data', '--for=t-machine', '-q')
    assert rc == 0, out[-300:]
    seen['sealed here'] = home.hits(WORD)
    status = {'sealed here': home.status('r-data')}

    # the same home as another machine would have it: the sealed repository arrived, its index is the one of before
    for f in os.listdir(str(kept)):
        if (kept / f).is_file():
            shutil.copyfile(str(kept / f), str(home.index() / f))
    seen['the index of before'] = home.hits(WORD)
    rc, said = home.cx('protection', 'status', 'r-data')
    status['the index of before'] = home.status('r-data')
    # what a call without the key is answered while the index of before is in place (with every word of the answer)
    rc, found = home.cx('demo.gpu', 'find', 'r-data:*', '-j')
    rc, found_by_value = home.cx('demo.gpu', 'find', '--meta.price=%s one' % WORD, '-j')

    rc, out = home.cx('repo', 'reindex', 'r-data', '-q')
    assert rc == 0, out[-300:]
    seen['indexed again'] = home.hits(WORD)
    status['indexed again'] = home.status('r-data')
    return {'seen': seen, 'status': status, 'said': said, 'found locked': found + found_by_value}


def test_sealing_indexes_the_repository_again_on_its_own_machine(story):
    assert story['seen']['plain'] >= 1
    assert story['seen']['sealed here'] == 0
    assert story['status']['sealed here'].get('index_not_clear') == 0


def test_the_index_of_before_is_counted_and_the_cure_is_said(story):
    assert story['seen']['the index of before'] >= 1
    assert story['status']['the index of before'].get('index_not_clear') == 2
    line = [l for l in story['said'].splitlines() if l.startswith('cMeta warning:') and 'cx repo reindex' in l]
    assert len(line) == 1 and '2 artifact(s)' in line[0], story['said'][-600:]
    assert WORD not in story['said']


def test_indexed_again_the_index_keeps_the_clear_part_alone(story):
    assert story['seen']['indexed again'] == 0
    assert story['status']['indexed again'].get('index_not_clear') == 0


def test_nothing_of_it_was_served_meanwhile(story):
    assert WORD not in story['found locked']
