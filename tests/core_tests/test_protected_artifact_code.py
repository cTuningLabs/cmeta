"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The code of an ARTIFACT (api_v1.py in its folder) and a sealed-only repository. Such a repository counts no clear file of
an artifact - whoever may write its folder must not be able to say anything there. A Python file is no exception: put
there in clear it is not run, neither by the loader of an artifact's code nor by the loader of modules, for a holder of
the key as for anybody else. Everywhere else code runs as it did: in a repository that is not protected, in a protected
one that is not sealed-only, and the code of a category.

Throwaway keys and made-up names only; every step is a process of its own with a cMeta home of its own.

    python -m pytest test_protected_artifact_code.py -q -p no:cacheprovider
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
JOB = 'demo.job,3d4e5f6071829304'

# a category whose commands run the code of an artifact in the two ways there are
JOB_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def go_(self, ctx, arg1 = None, version = None):
        """Runs the code of an artifact as a category does it: the loader of an artifact's code."""
        r = self.cm.access({'category': 'utils', 'command': 'select_artifact', 'select_category': 'demo.job', 'select_artifact': arg1,
                            'con': False, 'quiet': True, 'load_files': ['_desc'], 'load_api': True, 'load_api_class': 'Job',
                            'load_api_ver': version})
        if r['return'] > 0:
            return r
        code = r.get('api_code')
        return {'return': 0, 'said': code.say() if code is not None else 'no code'}

    def path_(self, ctx, arg1 = None):
        """Runs it by its path: the loader of modules."""
        r = self.cm.access({'category': 'demo.job', 'command': 'find', 'arg1': arg1, 'con': False})
        if r['return'] > 0:
            return r
        r = self.cm.utils.sys.load_module(r['artifacts'][0]['path'] + '/api_v1.py', self.cm.module_cache, init_class = 'Job', cmeta = self.cm)
        return r if r['return'] > 0 else {'return': 0, 'said': r['cache']['initialized_class'].say()}
'''

ARTIFACT_CODE = '''class Job:
    def __init__(self, cm = None):
        pass

    def say(self):
        return %r
'''

# one process that lives on: it runs the code, the repository becomes a sealed-only one meanwhile, it runs it again
LIVES_ON = '''
import json, subprocess, sys, time
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
def said(command):
    pr.set_keys(pr.machine_keys(cm))
    r = cm.access({'category': 'demo.job', 'command': command, 'arg1': sys.argv[1], 'con': False})
    return r.get('said') if r['return'] == 0 else 'error %d' % r['return']
out = [said('go'), said('path')]
subprocess.run([sys.executable, '-m', 'cmeta'] + json.loads(sys.argv[2]), stdin = subprocess.DEVNULL, stdout = subprocess.DEVNULL, check = True)
open(sys.argv[3], 'w').write(open(sys.argv[4]).read())
time.sleep(pr.REFRESH + 0.2)          # (a process looks at the registered repositories again after that time)
out += [said('go'), said('path')]
print('RESULT ' + json.dumps(out))
'''


class Home:
    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'CMETA_PROTECTION_AUTO': 'yes'})
        return e

    def run(self, words):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args):
        return self.run(['-m', 'cmeta'] + list(args))

    def said(self, command, artifact, *more, category = 'demo.job'):
        """What the code of an artifact said for the owner of this home (the keys open by themselves), or the error's number."""
        rc, out = self.cx(category, command, *([artifact] if artifact else []), '-j', *more)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        r = json.loads(tail[tail.index('{'):]) if '{' in tail else {'return': rc}
        return r.get('said') if r.get('return') == 0 else 'error %s' % r.get('return')


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('protected-artifact-code')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-plain': '1b2c3d4e5f607182', 'r-prot': '2c3d4e5f60718293', 'r-only': '4e5f607182930415',
             'r-live': '5f60718293041526'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.job' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (JOB, CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.job' / 'api' / 'v1.py', JOB_CODE)
    # (a category of a protected repository itself: its code runs as before; one of a sealed-only repository counts not at all)
    own = JOB_CODE.replace('def go_(self, ctx, arg1 = None, version = None):',
                           "def hello_(self, ctx):\n        return {'return': 0, 'said': 'hello'}\n\n    def go_(self, ctx, arg1 = None, version = None):")
    write(box / 'r-prot' / 'category' / 'demo.own' / '_cmeta.yaml',
          "artifact: demo.own,6071829304152637\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % CATEGORY_CATEGORY)
    write(box / 'r-prot' / 'category' / 'demo.own' / 'api' / 'v1.py', own)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0

    for ref in ('r-plain:plain', 'r-prot:prot', 'r-prot:prot-bare', 'r-only:sealed', 'r-only:bare', 'r-live:live'):
        rc, out = home.cx('demo.job', 'add', ref, '-q')
        assert rc == 0, out
    code = {a: box / r / 'demo.job' / a / 'api_v1.py' for r, a in (('r-plain', 'plain'), ('r-prot', 'prot'), ('r-prot', 'prot-bare'),
                                                                   ('r-only', 'sealed'), ('r-only', 'bare'), ('r-live', 'live'))}
    for a in ('plain', 'prot', 'sealed', 'live'):
        write(code[a], ARTIFACT_CODE % 'its own')
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0

    s = {'before': [home.said(c, a) for a in ('plain', 'prot', 'sealed') for c in ('go', 'path')]}
    for words in (['r-prot'], ['r-only', '--sealed_only']):
        rc, out = home.cx('protection', 'protect', words[0], '--for=t-machine', '-q', *words[1:])
        assert rc == 0, out[-500:]
    s['sealed_away'] = [code[a].is_file() for a in ('prot', 'sealed')]
    s['protected'] = [home.said(c, a) for a in ('prot', 'sealed') for c in ('go', 'path')]

    # somebody who may write the folders puts Python files there: beside a sealed one, where none was, another version
    for a in ('prot', 'prot-bare', 'sealed', 'bare'):
        shutil.rmtree(code[a].parent / '__pycache__', ignore_errors = True)
        write(code[a], ARTIFACT_CODE % 'PUT THERE')
    write(code['bare'].parent / 'api_v2.py', ARTIFACT_CODE % 'PUT THERE')
    s['put_only'] = {a: [home.said(c, a) for c in ('go', 'path')] for a in ('sealed', 'bare')}
    s['put_only_v2'] = home.said('go', 'bare', '--version=2')
    s['put_prot'] = {a: [home.said(c, a) for c in ('go', 'path')] for a in ('prot', 'prot-bare')}
    s['plain_after'] = [home.said(c, 'plain') for c in ('go', 'path')]
    s['own'] = home.said('hello', None, category = 'demo.own')

    probe, put = box / 'lives_on.py', box / 'put.py'
    write(probe, LIVES_ON)
    write(put, ARTIFACT_CODE % 'PUT THERE')
    rc, out = home.run([str(probe), 'live', json.dumps(['protection', 'protect', 'r-live', '--for=t-machine', '--sealed_only', '-q']), str(code['live']), str(put)])
    s['live'] = json.loads(out.split('RESULT ', 1)[1]) if 'RESULT ' in out else out[-800:]
    return s


def test_before_anything_is_protected_the_code_runs(story):
    assert story['before'] == ['its own'] * 6


def test_a_repository_without_protection_is_as_before(story):
    assert story['plain_after'] == ['its own', 'its own']


def test_protect_seals_the_code_and_it_is_not_run(story):
    assert story['sealed_away'] == [False, False]
    assert story['protected'] == ['no code', 'error 16'] * 2


def test_a_file_put_beside_the_sealed_code_of_a_sealed_only_repository_is_not_run(story):
    assert story['put_only']['sealed'] == ['no code', 'error 16']


def test_a_file_put_where_no_code_was_is_not_run(story):
    assert story['put_only']['bare'] == ['no code', 'error 16']


def test_a_version_put_there_is_not_there(story):
    assert story['put_only_v2'] == 'error 1'


def test_a_protected_repository_that_is_not_sealed_only_is_as_before(story):
    assert story['put_prot'] == {'prot': ['PUT THERE', 'PUT THERE'], 'prot-bare': ['PUT THERE', 'PUT THERE']}


def test_the_code_of_a_category_in_a_protected_repository_is_as_before(story):
    assert story['own'] == 'hello'


def test_a_process_that_ran_the_code_before_does_not_run_what_lies_there_after(story):
    assert story['live'] == ['its own', 'its own', 'no code', 'error 16']
