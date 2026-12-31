"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The code of a sealed-only repository that its sealed list vouches for (`cx protection vouch`,
test_protected_code_vouched.py) in ONE process that lives on - a server that is handed the keys with each call - while
other processes, and somebody who holds no key, change the files:

- one process answers calls with the key and calls without it: the loaded code runs for the first alone;
- the modules that the code imports from its folders - a package, a module, one that a command imports when it runs,
  one of the category's own folder - are read as the list names them; what was put beside them (a module, a folder,
  an empty folder, a compiled module without a source) is not there for it;
- a compiled copy with other code, put beside a module with the time and the size of its source, is not read (the
  same trick on a plain category works: that is what it is put there for);
- a file that was changed is refused by every call until it is put back - never answered by the code of before;
- code that a holder changed and gave their word for in another process is taken up, also where the changed file has
  the time and the size of before;
- a holder's `update` of the category, `category add` and `code_add` with the key wait for the word, and the whole
  meta - which the engine writes sealed beside its clear part - counts then;
- a writing back ends the word, and a `protect` after it does not bring it back; a lock file is no code.

Throwaway keys and made-up names only. The story runs once, in a cMeta home of its own under pytest's temporary
folder.

    python -m pytest test_protected_code_vouched_lives_on.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_protected_code_vouched as T

DEAL_UID, PLAIN_UID = '3d4e5f6071829304', '2c3d4e5f60718293'

MORE = '''
    def lazy_(self, ctx):
        """A helper module that is imported when the command runs."""
        from . import late
        return {'return': 0, 'label': LABEL, 'late': late.NAME}

    def modules_(self, ctx):
        """A package beside the code, a name that is a module and a package, a module of the category's folder."""
        from .lib import part
        from . import both
        from .. import shared
        return {'return': 0, 'lib': part.NAME, 'both': both.NAME, 'shared': shared.NAME}

    def asks_for_(self, ctx, name = None):
        """A module that is asked for by its name."""
        import importlib
        try:
            importlib.import_module('.' + name, __package__)
        except ImportError as e:
            return {'return': 0, 'says': str(e)}
        return {'return': 0, 'says': 'imported'}

    def names_(self, ctx):
        """What the category's own meta says."""
        return {'return': 0, 'name': (self.cmeta or {}).get('name'), 'last_api_version': (self.cmeta or {}).get('last_api_version')}
'''

SCRIPT = r'''
import importlib.util, json, os, pathlib, py_compile, shutil, sys, threading
sys.path.insert(0, sys.argv[2])
import test_protected_code_vouched as T
import test_protected_code_vouched_lives_on as L
import cmeta
from cmeta import protected as pr
from cmeta.utils import sys as cm_sys

cm_sys.HELPER_CHECK_SECONDS = 0                         # (a changed helper module is seen by the next call)
box = pathlib.Path(sys.argv[1])
home = T.Home.__new__(T.Home)
home.path = os.environ['CMETA_HOME']
plain, team = box / 'r-plain', box / 'r-team'
deal = team / 'category' / 'demo.deal'
api = deal / 'api'
cm = cmeta.CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm)                              # (the key of this made-up machine: never printed)
out = {'keys held': len(keys)}


def ask(key = True, **words):
    words = dict({'category': 'demo.deal', 'command': 'which', 'con': False}, **words)
    if key:
        words[pr.WORD] = dict(keys)
    try:
        r = cm.access(words)
    except Exception as e:
        return {'raised': type(e).__name__, 'error': str(e)}
    return {k: r[k] for k in ('return', 'error', 'label', 'helper', 'entry', 'late', 'lib', 'both', 'shared', 'says', 'name', 'last_api_version',
                              'waits_for_vouch', 'declared') if k in r}


def vouch(*more):
    r = home.answer('protection', 'vouch', 'r-team', '--unattended', *more)
    pr.refresh()
    return r


def put(path, data, later):
    path.write_bytes(data)
    os.utime(path, (1600000000 + later, 1600000000 + later))


# --- with the key and without it, one after another
out['no key, first'] = ask(False)
out['key'] = ask()
out['no key, after'] = ask(False)
out['modules'] = ask(command = 'modules')
out['lazy'] = ask(command = 'lazy')


def of_a_thread():
    out['a thread without keys'] = ask(False)


t = threading.Thread(target = of_a_thread); t.start(); t.join()
before = pr.set_keys(dict(keys))
try:
    of_a_page = pr.carry(lambda: out.__setitem__('a thread that was handed the call', ask(False)))
finally:
    pr.set_keys(before)
t = threading.Thread(target = of_a_page); t.start(); t.join()

# --- put beside the code by somebody without the key
T.write(api / 'planted.py', "NAME = 'planted'\n")
T.write(api / 'planted_folder' / '__init__.py', "NAME = 'planted'\n")
(api / 'planted_empty').mkdir()
T.write(box / 'src' / 'planted.py', "NAME = 'planted'\n")
py_compile.compile(str(box / 'src' / 'planted.py'), cfile = str(api / 'planted_compiled.pyc'))
out['planted'] = {name: ask(command = 'asks_for', name = name)['says'] for name in ('planted', 'planted_folder', 'planted_empty', 'planted_compiled')}
out['named'] = ask(command = 'asks_for', name = 'late')['says']
(api / 'planted.py').unlink(); (api / 'planted_compiled.pyc').unlink()
shutil.rmtree(api / 'planted_folder'); (api / 'planted_empty').rmdir()


# --- a compiled copy with other code beside a helper module, with the time and the size of its source
def compiled_copy(helper):
    st = os.stat(helper)
    text = "NAME = 'PLANTED'\n"
    other = box / 'src' / 'helper.py'
    T.write(other, text + '#' * (st.st_size - len(text)))
    os.utime(other, ns = (st.st_atime_ns, st.st_mtime_ns))
    target = importlib.util.cache_from_source(str(helper))
    os.makedirs(os.path.dirname(target), exist_ok = True)
    py_compile.compile(str(other), cfile = target)
    return os.path.dirname(target)


left = compiled_copy(plain / 'category' / 'demo.plain' / 'api' / 'helper.py')
out['compiled copy, a plain category'] = home.answer('demo.plain', 'which')
shutil.rmtree(left)
left = compiled_copy(api / 'helper.py')
out['compiled copy, vouched code'] = home.holder('demo.deal', 'which')
shutil.rmtree(left)

# --- a file changed by somebody without the key, asked for twice, and put back
helper, late, v1, shared = api / 'helper.py', api / 'late.py', api / 'v1.py', deal / 'shared.py'
for name, path, command in (('helper', helper, 'which'), ('late', late, 'lazy'), ('v1', v1, 'which'), ('shared', shared, 'modules')):
    good = path.read_bytes()
    put(path, b"NAME = LABEL = 'PLANTED'\n", 10)
    out[name + ' changed'] = ask(command = command)
    out[name + ' changed, again'] = ask(command = command)
    put(path, good, 20)
    out[name + ' put back'] = ask(command = command)

# --- changed by a holder, whose word another process wrote
put(helper, b"NAME = 'helper two'\n", 30)
put(shared, b"NAME = 'shared two'\n", 30)
put(api / 'lib' / 'part.py', b"NAME = 'part two'\n", 30)
vouch()
out['a new word'] = dict(ask(), **{k: v for k, v in ask(command = 'modules').items() if k in ('lib', 'shared')})
put(helper, b"NAME = 'helper 2.0'\n", 30)
vouch()
out['a new word for a file with the stamp of before'] = ask()

# --- another object of the engine in this process; the word taken back and given again
other = cmeta.CMeta()
r = other.access({'category': 'demo.deal', 'command': 'which', 'con': False, pr.WORD: dict(keys)})
out['another object of the engine'] = {k: r.get(k) for k in ('return', 'label', 'helper')}
vouch('--withdraw')
out['withdrawn'] = ask()
vouch()
out['given again'] = ask()

# --- a holder's own commands of the engine: the whole meta is sealed beside its clear part
out['update'] = ask(category = 'category', command = 'update', arg1 = 'demo.deal', meta = {'name': 'a made-up deal'})
out['after the update'] = ask(command = 'names')
sealed = deal / '_cmeta.sealed.fpk'
out['the whole meta is sealed beside it'] = sealed.is_file()
of_before = sealed.read_bytes()
vouch()
out['the whole meta counts'] = ask(command = 'names')
ask(category = 'category', command = 'update', arg1 = 'demo.deal', meta = {'name': 'another made-up deal'})
vouch()
out['its next version counts'] = ask(command = 'names')
of_now = sealed.read_bytes()
sealed.write_bytes(of_before)
out['a sealed meta of before put back'] = ask(command = 'names')
sealed.unlink()
out['the sealed meta taken away'] = ask(command = 'names')
sealed.write_bytes(of_now)
out['the sealed meta as it was'] = ask(command = 'names')
out['code_add'] = ask(category = 'category', command = 'code_add', arg1 = 'demo.deal', day = '20200301')
out['after code_add'] = ask()
vouch()
out['code_add, after the word'] = ask()
out['category add'] = ask(category = 'category', command = 'add', arg1 = 'r-team:demo.new')
out['a new category'] = ask(category = 'demo.new', command = 'find')
vouch()
out['a new category, after the word'] = ask(category = 'demo.new', command = 'find')

# --- the lock of a file that is being written, beside the code: no code
(api / 'v1.py.lock').write_bytes(b'')
out['a lock file'] = {'vouched': vouch()['vouched'], 'files': len([p for p in (team / 'category').rglob('*') if p.is_file()])}
(api / 'v1.py.lock').unlink()
out['status'] = {k: v for k, v in home.status('r-team').items() if k.startswith('code_') and k != 'code_sealed'}
out['no compiled copy'] = not any(p.name == '__pycache__' for p in team.rglob('*'))

# --- written back in clear, and protected again
out['unprotect'] = home.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')[0]
pr.refresh()
out['written back'] = ask(False)
out['written back, modules'] = ask(False, command = 'modules')
out['written back, the meta'] = ask(False, command = 'names')
for left in list(team.rglob('__pycache__')):
    shutil.rmtree(left)
out['protect'] = home.cx('protection', 'protect', 'r-team', '--unattended', '--sealed_only', '-q')[0]
pr.refresh()
out['protected again'] = ask()
out['protected again, status'] = sorted(k for k in home.status('r-team') if k in ('code_vouched', 'code_not_vouched'))
vouch()
out['protected again, after the word'] = ask()
sys.stdout.write('ANSWER ' + json.dumps(out, default = str))
'''


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """What one living process was answered."""
    box = tmp_path_factory.mktemp('vouched-lives-on')
    home = T.Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    for name, uid, category, category_uid in (('r-plain', '0a1b2c3d4e5f6071', 'demo.plain', PLAIN_UID), ('r-team', '1b2c3d4e5f607182', 'demo.deal', DEAL_UID)):
        T.write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, T.REPO_CATEGORY))
        folder = box / name / 'category' / category
        T.write(folder / '_cmeta.yaml', T.meta(category, category_uid))
        T.write(folder / 'shared.py', "NAME = 'shared'\n")
        api = folder / 'api'
        T.code_of(api, 'first')
        T.write(api / 'v1.py', T.CODE % {'label': 'first'} + MORE)
        T.write(api / 'late.py', "NAME = 'late'\n")
        T.write(api / 'lib' / '__init__.py', '')
        T.write(api / 'lib' / 'part.py', "NAME = 'part'\n")
        T.write(api / 'both.py', "NAME = 'the module'\n")
        T.write(api / 'both' / '__init__.py', "NAME = 'the package'\n")
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    plain = home.answer('demo.plain', 'which')
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    rc, out = home.cx('protection', 'protect', 'r-team', '--for=t-machine', '--sealed_only', '-q')
    assert rc == 0, out[-600:]
    assert home.cx('protection', 'vouch', 'r-team', '--unattended', '-q')[0] == 0
    for left in list(box.rglob('__pycache__')):
        shutil.rmtree(left)

    script = box / 'lives.py'
    T.write(script, SCRIPT)
    p = subprocess.run([sys.executable, str(script), str(box), str(pathlib.Path(__file__).resolve().parent)], stdin = subprocess.DEVNULL,
                       stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = home.env(), timeout = 1200)
    said = p.stdout.decode('utf-8', 'replace')
    assert p.returncode == 0 and 'ANSWER ' in said, said[-1500:]
    return dict(json.loads(said[said.index('ANSWER ') + 7:]), plain = plain)


def not_found(r):
    return r.get('return', 0) > 0 and 'label' not in r and 'not found' in r['error']


def refused(r, file):
    """Whether an answer - or what the command raised - says that `file` is not code that counts."""
    return r.get('return', 1) > 0 and not any(k in r for k in ('label', 'late', 'shared')) and file in r['error'] and \
        'is not code that the sealed list of its repository vouches for' in r['error']


def test_one_process_runs_the_code_for_the_calls_that_hold_the_key_alone(story):
    assert story['keys held'] == 1
    assert (story['key']['label'], story['key']['helper']) == ('first', 'helper of first'), story['key']
    for name in ('no key, first', 'no key, after', 'a thread without keys'):
        assert not_found(story[name]), (name, story[name])
    assert story['a thread that was handed the call'].get('label') == 'first', story['a thread that was handed the call']


def test_the_modules_that_the_code_imports_are_found_as_the_ordinary_import_finds_them(story):
    assert story['modules'] == {'return': 0, 'lib': 'part', 'both': 'the package', 'shared': 'shared'}, story['modules']
    assert story['lazy']['late'] == 'late' and story['named'] == 'imported', (story['lazy'], story['named'])


def test_what_was_put_beside_the_code_is_not_there_for_it(story):
    assert all('No module named' in said for said in story['planted'].values()), story['planted']


def test_a_compiled_copy_with_other_code_is_not_read(story):
    assert story['compiled copy, a plain category']['helper'] == 'PLANTED', story['compiled copy, a plain category']
    assert (story['compiled copy, vouched code']['rc'], story['compiled copy, vouched code']['helper']) == (0, 'helper of first'), story['compiled copy, vouched code']
    assert story['no compiled copy'] is True


@pytest.mark.parametrize('name, file', [('helper', 'helper.py'), ('late', 'late.py'), ('v1', 'v1.py'), ('shared', 'shared.py')])
def test_a_changed_file_is_refused_by_every_call_until_it_is_put_back(story, name, file):
    for when in (' changed', ' changed, again'):
        assert refused(story[name + when], file), (name + when, story[name + when])
    assert story[name + ' put back']['return'] == 0, story[name + ' put back']


def test_code_with_a_new_word_is_taken_up_by_the_living_process(story):
    r = story['a new word']
    assert (r['label'], r['helper'], r['lib'], r['shared']) == ('first', 'helper two', 'part two', 'shared two'), r
    assert story['a new word for a file with the stamp of before']['helper'] == 'helper 2.0', story['a new word for a file with the stamp of before']
    assert story['another object of the engine'] == {'return': 0, 'label': 'first', 'helper': 'helper 2.0'}, story['another object of the engine']


def test_the_word_taken_back_and_given_again_is_followed(story):
    assert not_found(story['withdrawn']), story['withdrawn']
    assert story['given again']['label'] == 'first', story['given again']


def test_an_update_by_a_holder_waits_for_the_word_and_its_whole_meta_counts_then(story):
    assert story['update']['return'] == 0 and story['the whole meta is sealed beside it'] is True, story['update']
    assert story['after the update'].get('return', 0) > 0 and 'not found' in story['after the update']['error'], story['after the update']
    assert story['the whole meta counts'] == {'return': 0, 'name': 'a made-up deal', 'last_api_version': 1}, story['the whole meta counts']
    assert story['its next version counts']['name'] == 'another made-up deal', story['its next version counts']


def test_a_sealed_meta_of_before_or_none_is_refused(story):
    r = story['a sealed meta of before put back']
    assert r['return'] > 0 and 'name' not in r and '_cmeta.sealed.fpk' in r['error'], r
    r = story['the sealed meta taken away']
    assert r['return'] > 0 and 'name' not in r and '_cmeta.sealed.fpk' in r['error'], r
    assert story['the sealed meta as it was']['name'] == 'another made-up deal', story['the sealed meta as it was']


def test_what_the_commands_of_a_category_make_there_waits_for_the_word(story):
    r = story['code_add']
    assert (r['return'], r['declared'], r['waits_for_vouch']) == (0, True, True), r
    assert not_found(story['after code_add']), story['after code_add']
    assert (story['code_add, after the word']['label'], story['code_add, after the word']['entry']) == ('first', '20200301'), story['code_add, after the word']
    assert story['category add']['waits_for_vouch'] is True, story['category add']
    assert 'category "demo.new" not found' in story['a new category']['error'], story['a new category']
    assert 'category "demo.new" not found' not in str(story['a new category, after the word'].get('error')), story['a new category, after the word']


def test_a_lock_file_is_no_code(story):
    r = story['a lock file']
    assert r['vouched'] == r['files'] - 1, r
    assert story['status'] == {'code_vouched': r['vouched']}, story['status']


def test_a_writing_back_ends_the_word_and_a_protect_does_not_bring_it_back(story):
    assert (story['unprotect'], story['protect']) == (0, 0)
    assert (story['written back']['label'], story['written back']['entry']) == ('first', '20200301'), story['written back']
    assert story['written back, modules'] == {'return': 0, 'lib': 'part two', 'both': 'the package', 'shared': 'shared two'}, story['written back, modules']
    assert story['written back, the meta']['name'] == 'another made-up deal', story['written back, the meta']
    assert not_found(story['protected again']), story['protected again']
    assert story['protected again, status'] == ['code_not_vouched'], story['protected again, status']
    assert story['protected again, after the word']['label'] == 'first', story['protected again, after the word']
