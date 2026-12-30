"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The code of a sealed-only repository SEALED with the word that vouches for it (`cx protection vouch <repository>
--sealed`; without the word --sealed: test_protected_code_vouched.py) and run from memory:

- no clear file and no compiled copy of it stays in the repository, and no file of the cMeta home holds a line of it,
  also after it ran, failed, showed its help and was loaded again;
- a call that holds the key runs it as any code: its helper modules, a package, a module imported when a command runs,
  dated entries, the list of the commands and --help; an error names the file and the line; the lines of the code
  are shown while the key is held alone;
- a call without the key finds nothing of the category, its common commands included, in the process that has it loaded
  as in a new one;
- a sealed file that was changed, put back from before, or moved to another place is refused; a clear file put beside
  a sealed one is no code;
- a new version, written in clear beside the sealed one, counts after the holder's word, which seals it in its place -
  a living process then runs it and shows its lines; `vouch` without --sealed says that the two lie there;
- `code_add` makes a sealed entry of a sealed one; --clear and `unprotect` write the code back.

Throwaway keys and made-up names only. The story runs once, in a cMeta home of its own under pytest's temporary
folder.

    python -m pytest test_protected_code_sealed.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_protected_code_vouched as T

DEAL_UID = '3d4e5f6071829304'
MARK = 'a-line-of-the-sealed-code'                      # (every Python file of the code holds it in a constant: its compiled copy holds it too)

CODE = '''from cmeta.category import InitCategory
from . import helper

LABEL = %(label)r
MARK = 'a-line-of-the-sealed-code'


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def which_(self, ctx):
        """Which code runs: %(label)s."""
        return {'return': 0, 'label': LABEL, 'helper': helper.NAME, 'entry': self.code_entry}

    def modules_(self, ctx):
        """The modules beside the code."""
        from .lib import part
        from . import late
        return {'return': 0, 'lib': part.NAME, 'late': late.NAME}

    def fails_(self, ctx):
        """A failure in a helper module."""
        from . import late
        return late.fail()
'''

LATE = '''NAME, MARK = 'late', 'a-line-of-the-sealed-code'


def fail():
    raise RuntimeError('a made-up ' + 'failure')        # a-line-of-the-sealed-code
'''

SCRIPT = r'''
import json, os, pathlib, shutil, sys, traceback
sys.path.insert(0, sys.argv[2])
import test_protected_code_vouched as T
import test_protected_code_sealed as S
import cmeta
from cmeta import protected as pr
from cmeta.utils import sys as cm_sys

cm_sys.HELPER_CHECK_SECONDS = 0                         # (a changed helper module is seen by the next call)
box = pathlib.Path(sys.argv[1])
home = T.Home.__new__(T.Home)
home.path = os.environ['CMETA_HOME']
team = box / 'r-team'
deal = team / 'category' / 'demo.deal'
api = deal / 'api'
cm = cmeta.CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm)                              # (the key of this made-up machine: never printed)
out = {'keys held': len(keys)}


def ask(key = True, **words):
    # (before the first dated entry: the code of the folder `api` - where the call says no other date)
    first = {} if 'category' in words or words.get('command') == 'find' else {'as_at': '20200115'}
    words = dict({'category': 'demo.deal', 'command': 'which', 'con': False}, **dict(first, **words))
    if key:
        words[pr.WORD] = dict(keys)
    try:
        r = cm.access(words)
    except Exception as e:
        return {'raised': type(e).__name__, 'error': str(e)}
    return {k: r[k] for k in ('return', 'error', 'label', 'helper', 'entry', 'late', 'lib', 'help', 'waits_for_vouch') if k in r}


def vouch(*more):
    rc, said = home.cx('protection', 'vouch', 'r-team', '--unattended', '-j', *more)
    pr.refresh()
    r = json.loads(said[said.index('{', said.rfind('-' * 60 + '\n') + 1):])
    return {k: r[k] for k in ('return', 'error', 'vouched', 'code_sealed', 'changed', 'new', 'gone') if k in r}


def files():
    return sorted(p.relative_to(team / 'category').as_posix() for p in (team / 'category').rglob('*') if p.is_file())


out['files'] = files()
out['no key, first'] = ask(False)
out['key'] = ask()
out['modules'] = ask(command = 'modules')
out['no key, after'] = ask(False)
out['no key, the common commands'] = ask(False, command = 'find', arg1 = 'deal-1')
out['help'] = ask(command = 'which', help = True)
out['march'] = ask(as_at = '20200315')
out['a process of its own'] = home.holder('demo.deal', 'which')
out['a process of its own, no key'] = home.answer('demo.deal', 'which')

# --- an error: the file and the line, and the lines of the code while the key is held alone
before = pr.set_keys(dict(keys))
try:
    cm.access({'category': 'demo.deal', 'command': 'fails', 'as_at': '20200315', 'con': False})
except RuntimeError as e:
    out['a failure, the key held'] = traceback.format_exc()
finally:
    pr.set_keys(before)
rc, out['a failure, a command line'] = home.cx('demo.deal', 'fails', auto = True)
rc, out['the list of the commands'] = home.cx('demo.deal', auto = True)

# --- the drop-in reader of files
def read(path):
    try:
        return S.MARK in pr.read_text(str(path))
    except Exception as e:
        return type(e).__name__


out['read, no key'] = read(api / 'v1.py')
before = pr.set_keys(dict(keys))
out['read, the key held'] = read(api / 'v1.py')
pr.set_keys(before)

# --- somebody without the key: a changed file, one of before, one of another place, a clear one beside it
helper = api / 'helper.py.fpk'
first = helper.read_bytes()
helper.write_bytes(first[:-1] + bytes([first[-1] ^ 1]))
out['changed'] = ask()
helper.write_bytes((api / 'late.py.fpk').read_bytes())
out['of another place'] = ask()
helper.write_bytes(first)
out['put back'] = ask()
T.write(api / 'helper.py', "NAME = 'PLANTED'\n")
T.write(api / 'v3.py', "LABEL = 'PLANTED'\n")
out['a clear file beside it'] = ask()
out['a clear version put there'] = ask(api = 3)
out['vouch, the two beside each other'] = vouch()
(api / 'helper.py').unlink()
(api / 'v3.py').unlink()

# --- a new version of the holder: written in clear beside the sealed one, sealed in its place by the word
T.write(api / 'v1.py', S.CODE % {'label': 'second, with a line more'} + "\n    def new_(self, ctx):\n        return {'return': 0}\n")
T.write(api / 'helper.py', "NAME, MARK = 'helper of second', '" + S.MARK + "'\n")
out['before the word'] = ask()
out['vouch, the second'] = vouch('--sealed')
out['second'] = ask()
out['second, help'] = ask(command = 'which', help = True)
helper.write_bytes(first)
out['a sealed file of before'] = ask()
out['vouch, the sealed file of before'] = vouch()       # (a holder's word counts for it as for any file)
out['a sealed file of before, after the word'] = ask()

# --- a dated entry made of the sealed code
out['code_add'] = ask(category = 'category', command = 'code_add', arg1 = 'demo.deal', day = '20200901')
out['code_add, files'] = sorted(p.name for p in (deal / 'ck' / '20200901' / 'api').iterdir())
out['vouch, the new entry'] = vouch()
out['the new entry'] = ask(as_at = '20200915')
out['the new entry, modules'] = ask(command = 'modules', as_at = '20200915')

out['protect'] = home.cx('protection', 'protect', 'r-team', '--unattended', '-q')[0]
out['after protect'] = ask()
out['status'] = {k: v for k, v in home.status('r-team').items() if v and (k.startswith('code_') or k in ('not_listed', 'other_bytes', 'gone', 'not_opening', 'waiting'))}
out['files, after all'] = files()


# --- no line of the code in clear: in the repository, in the home, compiled or not
def holds(folder):
    return sorted(p.relative_to(box).as_posix() for p in folder.rglob('*') if p.is_file() and S.MARK.encode() in p.read_bytes())


out['files that hold a line of the code'] = holds(team) + holds(pathlib.Path(home.path))

# --- written back
out['both words'] = vouch('--sealed', '--clear')
out['--clear'] = vouch('--clear')
out['--clear, files'] = files()
out['--clear, runs'] = ask()
out['sealed again'] = vouch('--sealed')
out['unprotect'] = home.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')[0]
pr.refresh()
out['unprotect, files'] = files()
out['unprotect, runs'] = ask(False)
sys.stdout.write('ANSWER ' + json.dumps(out, default = str))
'''


def code_of(folder, label):
    T.write(folder / 'v1.py', CODE % {'label': label})
    T.write(folder / 'helper.py', 'NAME, MARK = %r, %r\n' % ('helper of ' + label, MARK))
    T.write(folder / 'late.py', LATE)
    T.write(folder / 'lib' / '__init__.py', 'MARK = %r\n' % MARK)
    T.write(folder / 'lib' / 'part.py', "NAME, MARK = 'part', %r\n" % MARK)


PLAIN_FILES = ['demo.deal/_cmeta.yaml'] + ['demo.deal/%s/%s' % (f, n) for f in ('api', 'ck/20200301/api')
                                          for n in ('helper.py', 'late.py', 'lib/__init__.py', 'lib/part.py', 'v1.py')]


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """What one living process, and command lines beside it, were answered."""
    box = tmp_path_factory.mktemp('code-sealed')
    home = T.Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    team = box / 'r-team'
    T.write(team / '_cmr.yaml', 'artifact: r-team,1b2c3d4e5f607182\ncategory: %s\n' % T.REPO_CATEGORY)
    deal = team / 'category' / 'demo.deal'
    T.write(deal / '_cmeta.yaml', T.meta('demo.deal', DEAL_UID, 'api_dated: yes\n').replace('ck/', ''))
    code_of(deal / 'api', 'first')
    code_of(deal / 'ck' / '20200301' / 'api', 'march')
    assert home.cx('repo', 'plug', str(team), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    assert home.cx('demo.deal', 'add', 'r-team:deal-1', '-q')[0] == 0
    s = {'in clear': home.answer('demo.deal', 'which', '--as_at=20200115')}
    s['in clear, left by Python'] = any(p.suffix == '.pyc' and MARK.encode() in p.read_bytes() for p in deal.rglob('*') if p.is_file())
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    rc, out = home.cx('protection', 'protect', 'r-team', '--for=t-machine', '--sealed_only', '-q')
    assert rc == 0, out[-600:]
    rc, s['vouch --sealed'] = home.cx('protection', 'vouch', 'r-team', '--unattended', '--sealed')
    assert rc == 0, s['vouch --sealed'][-600:]

    script = box / 'lives.py'
    T.write(script, SCRIPT)
    p = subprocess.run([sys.executable, str(script), str(box), str(pathlib.Path(__file__).resolve().parent)], stdin = subprocess.DEVNULL,
                       stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = home.env(), timeout = 1200)
    said = p.stdout.decode('utf-8', 'replace')
    assert p.returncode == 0 and 'ANSWER ' in said, said[-1500:]
    s.update(json.loads(said[said.index('ANSWER ') + 7:]))
    return s


def not_found(r):
    return r.get('return', r.get('rc', 0)) > 0 and 'label' not in r and 'not found' in r['error']


def sealed(files):
    return sorted(f + '.fpk' if f.endswith('.py') else f for f in files)


def test_the_word_seals_the_code_and_leaves_nothing_of_it_in_clear(story):
    assert story['in clear']['label'] == 'first' and story['in clear, left by Python'] is True
    assert '10 Python file(s) of it are sealed' in story['vouch --sealed'], story['vouch --sealed']
    assert story['files'] == sealed(PLAIN_FILES), story['files']


def test_a_call_with_the_key_runs_it_as_any_code(story):
    assert story['keys held'] == 1
    assert (story['key']['label'], story['key']['helper'], story['key']['entry']) == ('first', 'helper of first', None), story['key']
    assert story['modules'] == {'return': 0, 'lib': 'part', 'late': 'late'}, story['modules']
    assert (story['march']['label'], story['march']['helper'], story['march']['entry']) == ('march', 'helper of march', '20200301'), story['march']
    assert (story['a process of its own']['rc'], story['a process of its own']['label']) == (0, 'march'), story['a process of its own']


def test_a_call_without_the_key_finds_nothing_of_it(story):
    for name in ('no key, first', 'no key, after', 'no key, the common commands', 'a process of its own, no key'):
        assert not_found(story[name]), (name, story[name])


def test_the_help_and_the_list_of_the_commands_are_shown_to_a_holder(story):
    assert 'Which code runs: first.' in story['help']['help'], story['help']
    assert 'Which code runs: march.' in story['the list of the commands'] and 'late.py' not in story['the list of the commands'], story['the list of the commands'][-600:]


def test_an_error_names_the_file_and_the_line_and_shows_lines_of_the_code_to_a_holder_alone(story):
    held = story['a failure, the key held'].replace('\\', '/')
    assert 'demo.deal/ck/20200301/api/late.py", line 5' in held and MARK in held, held[-900:]
    said = story['a failure, a command line'].replace('\\', '/')
    assert 'demo.deal/ck/20200301/api/late.py", line 5' in said and 'a made-up failure' in said and MARK not in said, said[-900:]


def test_the_reader_of_files_opens_it_for_a_holder(story):
    assert story['read, the key held'] is True and story['read, no key'] == 'FileNotFoundError', (story['read, the key held'], story['read, no key'])


def test_a_sealed_file_that_is_not_the_one_that_the_list_names_is_refused(story):
    for name in ('changed', 'of another place', 'a sealed file of before'):
        r = story[name]
        assert r['return'] > 0 and 'label' not in r and 'helper.py.fpk' in r['error'] and 'it was changed' in r['error'], (name, r)
    assert story['put back'] == story['key'], story['put back']


def test_a_clear_file_beside_the_sealed_code_is_no_code(story):
    assert story['a clear file beside it'] == story['key'], story['a clear file beside it']
    assert story['a clear version put there']['return'] > 0 and "couldn't find category API" in story['a clear version put there']['error'], story['a clear version put there']
    r = story['vouch, the two beside each other']
    assert r['return'] > 0 and 'beside their sealed files' in r['error'] and 'helper.py' in r['error'], r


def test_a_new_version_counts_after_the_word_that_seals_it(story):
    assert story['before the word'] == story['key'], story['before the word']
    r = story['vouch, the second']
    assert (r['vouched'], r['code_sealed']) == (11, 10), r
    assert (r['changed'], r['new'], r['gone']) == (['category/demo.deal/api/helper.py.fpk', 'category/demo.deal/api/v1.py.fpk'], [], []), r
    assert (story['second']['label'], story['second']['helper']) == ('second, with a line more', 'helper of second'), story['second']
    assert 'Which code runs: second, with a line more.' in story['second, help']['help'], story['second, help']
    assert (story['a sealed file of before, after the word']['label'], story['a sealed file of before, after the word']['helper']) == \
        ('second, with a line more', 'helper of first'), story['a sealed file of before, after the word']


def test_an_entry_made_of_sealed_code_is_sealed(story):
    assert story['code_add'] == {'return': 0, 'entry': '20200901', 'waits_for_vouch': True}, story['code_add']
    assert story['code_add, files'] == ['helper.py.fpk', 'late.py.fpk', 'lib', 'v1.py.fpk'], story['code_add, files']
    assert (story['the new entry']['label'], story['the new entry']['entry']) == ('march', '20200901'), story['the new entry']
    assert story['the new entry, modules'] == {'return': 0, 'lib': 'part', 'late': 'late'}, story['the new entry, modules']


def test_the_repository_is_whole_for_its_status_and_a_protect_changes_nothing(story):
    assert story['protect'] == 0 and story['after protect']['return'] == 0, story['after protect']
    assert story['status'] == {'code_vouched': 16}, story['status']


def test_no_line_of_the_code_is_in_clear_anywhere(story):
    assert story['files that hold a line of the code'] == [], story['files that hold a line of the code']
    assert not any(f.endswith(('.py', '.pyc')) or '.tmp-' in f for f in story['files, after all']), story['files, after all']


def test_the_code_is_written_back_by_clear_and_by_unprotect(story):
    assert story['both words']['return'] > 0 and 'one of them' in story['both words']['error'], story['both words']
    assert (story['--clear']['return'], story['--clear']['code_sealed']) == (0, 0), story['--clear']
    for name in ('--clear, files', 'unprotect, files'):
        assert not any(f.endswith('.fpk') for f in story[name]) and sum(f.endswith('.py') for f in story[name]) == 15, (name, story[name])
    assert story['--clear, runs']['return'] == 0 and story['sealed again']['code_sealed'] == 15, (story['--clear, runs'], story['sealed again'])
    assert story['unprotect'] == 0 and story['unprotect, runs'] == story['--clear, runs'], story['unprotect, runs']
