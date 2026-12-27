"""
More of "what a folder IS, is the home's word" (test_protected_folder_as_registered.py has the stories).

- The home's word is asked of the CALLER's own home: a process may serve more than one cMeta home, and "the home that
  the process looked at last" is then another thread's.
- A folder that the home's list names more than once, under two names, opens for nobody - also when nobody plugged
  anything: the folder of ANOTHER line was replaced by a link to this one. The refusal names the lines, and `cx repo
  unplug` of the line that is a link is the cure.
- A `_cmr.yaml` that is gone, a folder, or cannot be written at the moment when a command writes its block
  `protected:` ends the command in a sentence.
- The cleanup of duplicates leaves a pair alone when what the folder of the kept copy is cannot be said - and it
  asks the caller's own home too.
- What a command goes by is its ONE look: `readers` writes the word `sealed_only` that it asked about; a file that
  cannot be read at the look of what seals and what writes back stops both; `status --open` asks its question of the
  look that it counts by.
- Keys that were handed to a call stay "handed" in a nested call and in a thread that the call is carried into.
- A line of the list that keeps no name locks its folder under the UID that the file names.

Made-up names, throwaway keys of made-up machines. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import os
import pathlib
import threading

import pytest

from cmeta import protected as pr


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


F = _load('protected_folder_as_registered_9', 'test_protected_folder_as_registered.py')
A, R, M = F.A, F.R, F.M

S = _load('protected_stopped_at_a_file_9', 'test_protected_stopped_at_a_file.py')
make, routine, add_other = R.make, R.routine, M.add_other
files_of, put, artifact_line = M.files_of, M.put, F.artifact_line
TEAM_UID, OTHER_UID, MADE_UP, THEIRS, SAID = F.TEAM_UID, F.OTHER_UID, F.MADE_UP, F.THEIRS, F.SAID
CHANGED = 'changed while this command ran'

# one process, two cMeta homes: another thread goes on doing what the start of every call of the OTHER home does,
# while this thread asks the first home about a folder of its own
TWO_HOMES = '''
import json
import os
import sys
import threading
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
name, folder = sys.argv[1], sys.argv[2]
os.environ['CMETA_HOME'] = sys.argv[3]
other = CMeta()
os.environ['CMETA_HOME'] = sys.argv[4]
out = {'two homes': pr.list_of(other) != pr.list_of(cm) and bool(pr.list_of(other)), 'status': [], 'unprotect': [], 'asked': []}
stop = []


def serve():
    while not stop:
        pr.home_of(other)


t = threading.Thread(target = serve)
t.start()
try:
    for n in range(int(sys.argv[5])):
        r = cm.access({'category': 'protection', 'command': 'status', 'arg1': name, 'con': False})
        out['status'].append(bool((r.get('status') or {}).get('not_as_registered')))
        r = cm.access({'category': 'protection', 'command': 'unprotect', 'arg1': name, 'unattended': True, 'con': False})
        out['unprotect'].append([r.get('return'), 'registered the folder with' in str(r.get('error') or '')])
        out['asked'].append([pr.registered_as(folder, pr.list_of(cm)), pr.not_as_registered_at(os.path.join(folder, 'demo.person'), pr.list_of(cm))])
finally:
    stop.append(1)
    t.join()
sys.stdout.write('TWO ' + json.dumps(out))
'''

# `readers --add` while _cmr.yaml is taken away, turned into a folder, or cannot be written - at the moment after the
# key file was sealed again and before the block is written; a first `protect`, and an `unprotect`, whose _cmr.yaml
# cannot be put in place
BLOCK = '''
import json
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
real = pr.write_key_file


def and_then(root, readers, key, uid):
    real(root, readers, key, uid)
    path = os.path.join(root, '_cmr.yaml')
    if sys.argv[2] in ('gone', 'a_folder'):
        os.replace(path, path + '.moved-away')
    if sys.argv[2] == 'a_folder':
        os.mkdir(path)
    if sys.argv[2] == 'not_written':
        os.mkdir(path + '.new')
    if sys.argv[2] == 'not_replaced':
        os.replace = held


def held(src, dst, *more, **words):
    # (another program holds _cmr.yaml open: its new text is written beside it, and cannot be put in its place)
    if os.path.basename(str(dst)) == '_cmr.yaml':
        fired.append(1)
        raise PermissionError(13, 'made up: the file is held by another program')
    return real_replace(src, dst, *more, **words)


real_replace, fired = os.replace, []
pr.write_key_file = and_then
command = sys.argv[3] if len(sys.argv) > 3 else 'readers'
request = {'category': 'protection', 'command': command, 'arg1': sys.argv[1], 'unattended': True, 'con': False}
if command == 'readers':
    request['add'] = ['t-second']
elif command == 'protect':
    request.update(json.loads(sys.argv[4]))             # (a first protect: for, sealed_only)
    if 'for' not in request and sys.argv[2] == 'not_replaced':
        os.replace = held                               # (a protect again writes no key file: held from its start)
elif sys.argv[2] == 'not_replaced':
    os.replace = held                                   # (unprotect writes no key file: held from its start)
try:
    r = cm.access(request)
    out = {'rc': r.get('return', -1), 'error': str(r.get('error') or '')}
except Exception as e:
    out = {'rc': -9, 'error': 'RAISED ' + type(e).__name__}
out['fired'] = len(fired)
sys.stdout.write('BLOCK ' + json.dumps(out))
'''

# the cleanup of duplicates in a process that serves two homes: another thread goes on doing what the start of
# every call of the OTHER home does
CLEANUP_OF_TWO = '''
import json
import os
import sys
import threading
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
os.environ['CMETA_HOME'] = sys.argv[1]
other = CMeta()
os.environ['CMETA_HOME'] = sys.argv[2]
out = {'two homes': pr.list_of(other) != pr.list_of(cm) and bool(pr.list_of(other)), 'runs': []}
stop = []


def serve():
    while not stop:
        pr.home_of(other)


t = threading.Thread(target = serve)
t.start()
try:
    for n in range(int(sys.argv[3])):
        r = cm.access({'category': 'repo', 'command': 'duplicates', 'remove_identical': True, 'con': False})
        out['runs'].append([r.get('return'), [str(s.get('action') or '') for s in r.get('settled') or []]])
finally:
    stop.append(1)
    t.join()
sys.stdout.write('CLEANUP_OF_TWO ' + json.dumps(out))
'''

# the cleanup of duplicates, with a core that cannot say what a folder is, or that could not read it
CLEANUP = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
if sys.argv[1] == 'a_core_that_cannot_say':
    del pr.not_as_registered_at
else:
    pr.not_as_registered_at = lambda path, home = None: None
r = cm.access({'category': 'repo', 'command': 'duplicates', 'remove_identical': True, 'con': False})
sys.stdout.write('CLEANUP ' + json.dumps({'rc': r.get('return'), 'settled': [str(s.get('action') or '') for s in r.get('settled') or []]}))
'''

# a command whose FIRST look at the folder's _cmr.yaml is the real file; at every later look the file says something
# else: the word sealed_only is out of the block (word), or the file cannot be read (nothing)
LATER = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
real, looks = pr._row_at, []


def later_looks_say(root):
    looks.append(root)
    row = real(root)
    if len(looks) == 1 or row is None:
        return row
    if sys.argv[3] == 'nothing':
        return None
    return dict(row, block = {k: v for k, v in (row.get('block') or {}).items() if k != 'sealed_only'})


pr._row_at = later_looks_say
request = {'category': 'protection', 'command': sys.argv[1], 'arg1': sys.argv[2], 'unattended': True, 'con': False}
if sys.argv[1] == 'readers':
    request['add'] = ['t-second']
r = cm.access(request)
sys.stdout.write('LATER ' + json.dumps({'rc': r.get('return', -1), 'error': str(r.get('error') or ''), 'looks': len(looks)}))
'''

# a call inside a call that was handed keys (none of them: a visitor for whom nothing opens), which names its keys
# again; and the same asked with nothing named
NESTED = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
out = {}
for how in ('names_its_keys', 'names_nothing'):
    prev = pr.set_keys(pr.handed({}))
    try:
        request = {'category': 'repo', 'command': 'reindex', 'arg1': sys.argv[1], 'take_identity': True, 'force': True, 'con': False}
        if how == 'names_its_keys':
            request['protection_keys'] = {}
        r = cm.access(request)
        out[how] = [r.get('return'), str(r.get('error') or '')[:200]]
    finally:
        pr.set_keys(prev)
sys.stdout.write('NESTED ' + json.dumps(out))
'''

# a second line of the home's list for one folder, written by a hand: the path through a link, and NO registered name
NO_NAME = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
path = pr.list_of(cm)
with open(path, encoding = 'utf-8') as f:
    listed = json.load(f)
first = [p for p in listed if pr._folder_id(p) == pr._folder_id(sys.argv[1])]
assert len(first) == 1, first
listed[sys.argv[2]] = {k: v for k, v in listed[first[0]].items() if k != 'meta'}
with open(path, 'w', encoding = 'utf-8') as f:
    json.dump(listed, f, indent = 2)
pr.refresh()
pr.set_keys({})
sys.stdout.write('NO_NAME ' + json.dumps({'as': pr.registered_as(sys.argv[1], path), 'lines': sorted(n for p, n in pr.lines_naming(sys.argv[1], path)),
                                           'rows': sorted([r['uid'], r['registered'], bool(r['strange'])] for r in pr.rows() if pr._folder_id(r['root']) == pr._folder_id(sys.argv[1])),
                                           'locked': sorted(pr.locked_uids())}))
'''


def told(home, script, mark, *words):
    out = home.run(['-c', script] + [str(w) for w in words])[1]
    assert mark + ' ' in out, out[-800:]
    return json.loads(out[out.index(mark + ' ') + len(mark) + 1:].strip().splitlines()[0])


def asked(home, *words):
    rc, a, out = home.answer(*words)
    return {'rc': rc, 'a': a, 'error': str(a.get('error') or ''), 'out': out, 'status': a.get('status') or {}}


def a_link(at, to):
    """A link (a junction where no symbolic link can be made) at the path `at`, to the folder `to`."""
    try:
        os.symlink(str(to), str(at), target_is_directory = True)
    except (OSError, NotImplementedError):
        try:
            import _winapi
            _winapi.CreateJunction(str(to), str(at))
        except Exception:
            pytest.skip('no link can be made here')


def no_link(at):
    for take_away in (os.unlink, os.rmdir):
        try:
            take_away(str(at))
            return
        except OSError:
            pass


# ------------------------------------------------------------------------------------- the caller's own home

def test_what_a_folder_is_is_asked_of_the_callers_own_home(tmp_path):
    home, team, people = make(tmp_path / 'one', strict = False)
    second = A.Home(tmp_path / 'two' / 'home')
    assert second.cx('repo', 'list', '-q')[0] == 0        # a home of its own, with nothing of the first one
    artifact_line(team, 'r-team', MADE_UP)                # somebody who writes the folder
    before = files_of(team)
    a = told(home, TWO_HOMES, 'TWO', 'r-team', team, second.path, home.path, 8)
    assert a['two homes'] is True
    assert a['status'] == [True] * 8, a                   # `status` says it at every try ...
    assert a['unprotect'] == [[1, True]] * 8, a           # ... the command is refused by the home's word at every try ...
    assert a['asked'] == [[TEAM_UID, True]] * 8, a        # ... and the question itself is answered by the caller's list
    assert files_of(team) == before
    # with no home named: the one that this process looked at last, as it always was (a command line has one)
    r = F.rows_of(home, team)
    assert r['registered'] == [TEAM_UID] and r['unread'] is None, r


# ------------------------------------------------------ the folder of another line replaced by a link to this one

def test_a_listed_folder_replaced_by_a_link_to_another_one_is_said_with_the_lines_and_cured_by_an_unplug(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    other = add_other(home, tmp_path)
    assert home.read(other / 'demo.person' / 'q1' / '_desc.yaml') == 'READ ' + THEIRS
    theirs, lines = files_of(other), F.lines_kept(home)
    # no key, no command of a holder: the folder of r-team is moved away, and a link to the folder of r-other is in its place
    team.rename(tmp_path / 'r-team-moved-away')
    a_link(team, other)
    try:
        names = ['r-team,' + TEAM_UID, 'r-other,' + OTHER_UID]
        got = home.read(other / 'demo.person' / 'q1' / '_desc.yaml')
        assert THEIRS not in got and 'more than once' in got, got[-900:]              # locked for every call, and said
        assert all(n in got for n in names) and 'replaced by a link' in got, got[-900:]
        for words in (['unprotect', 'r-other', '--unattended'], ['protect', 'r-other', '--unattended'], ['status', 'r-other', '--unattended']):
            a = asked(home, 'protection', *words)
            assert a['rc'] != 0 and 'more than once' in a['error'] and 'no key is opened' in a['error'], (words, a['error'][-600:])
            assert all(n in a['error'] for n in names) and 'cx repo unplug' in a['error'], (words, a['error'][-600:])
            assert files_of(other) == theirs, words
        s = asked(home, 'protection', 'status', 'r-other')
        assert s['rc'] == 0 and s['status'].get('not_as_registered') is True and all(n in s['out'] for n in names), s['out'][-900:]
        # the cure that the refusal names: the line that is not this repository's is unplugged - by its path, as that line writes it
        assert home.cx('repo', 'unplug', str(team), '-q')[0] == 0
        now = F.told(home, F.LISTED, other)
        assert now['lines'] == 1 and now['names'] == [OTHER_UID] and now['as'] == [OTHER_UID], now
        assert home.read(other / 'demo.person' / 'q1' / '_desc.yaml').endswith('READ ' + THEIRS)
        s = asked(home, 'protection', 'status', 'r-other', '--unattended')
        assert s['rc'] == 0 and 'not_as_registered' not in s['status'], s['out'][-600:]
        assert files_of(other) == theirs and F.lines_kept(home) == lines
    finally:
        no_link(team)


# --------------------------------------------------------------- a _cmr.yaml that is not there when its block is written

@pytest.mark.parametrize('how', ['gone', 'a_folder', 'not_written', 'not_replaced'])
def test_a_cmr_yaml_that_cannot_be_read_or_written_when_its_block_is_written_ends_the_command_in_a_sentence(tmp_path, how):
    home, team, people = make(tmp_path)
    assert home.cx('protection.key', 'person', 't-second', '--no_passphrase', '--who=a second made-up machine', '-q')[0] == 0
    a = told(home, BLOCK, 'BLOCK', 'r-team', how)
    assert a['rc'] == 1 and 'its block "protected:" is not written' in a['error'], a
    assert ('cannot be written' if how in ('not_written', 'not_replaced') else 'cannot be read') in a['error'], a
    # (what the command did before that, and no word of what to do next)
    assert a['error'].endswith('is not written. The key file is sealed again for the readers as this command changed them'), a
    assert a['fired'] == (1 if how == 'not_replaced' else 0), a          # (the story happened; nothing is left beside the file: below)
    # the file put right, the command again: as if nothing had been
    path = team / '_cmr.yaml'
    if how == 'a_folder':
        path.rmdir()
    if how in ('gone', 'a_folder'):
        os.replace(str(path) + '.moved-away', str(path))
    if how == 'not_written':
        os.rmdir(str(path) + '.new')
    assert sorted(p.name for p in team.iterdir() if p.name.startswith('_cmr.yaml')) == ['_cmr.yaml']
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')
    assert a['rc'] == 0 and [r['key'].split(',')[0] for r in a['a']['readers']] == ['t-machine', 't-second'], a
    block = A.block_of(team)
    assert [r['key'].split(',')[0] for r in block['for']] == ['t-machine', 't-second'] and block.get('sealed_only') is True
    assert routine(home)['rc'] == 0 and home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_first_protect_whose_block_cannot_be_written_says_that_its_key_file_is_and_what_follows(tmp_path, strict):
    home, team, people = S.not_sealed_yet(tmp_path)
    words = {'for': ['t-machine']}
    if strict:
        words['sealed_only'] = True
    a = told(home, BLOCK, 'BLOCK', 'r-team', 'not_replaced', 'protect', json.dumps(words))
    assert a['rc'] == 1 and a['fired'] == 1, a
    assert a['error'].endswith('its block "protected:" is not written. The key file of the repository (%s) is written, and '
                               'nothing is sealed with its key yet' % pr.KEY_FILE), a
    # what the sentence says: the key file is there, the block is not, nothing is sealed - and nothing is left beside _cmr.yaml
    assert (team / pr.KEY_FILE).is_file() and A.block_of(team) is None
    assert sorted(p.name for p in team.iterdir() if p.name.startswith('_cmr.yaml')) == ['_cmr.yaml']
    assert not list(people.rglob('*.fpk')) and (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1
    # Not said by the sentence - what the commands that follow answer: the same command is refused (a key file is
    # there); protect with no --for goes on - in a sealed-only repository on the holder's word, which it asks for
    again = asked(home, 'protection', 'protect', 'r-team', '--for=t-machine', *(['--sealed_only'] if strict else []))
    assert again['rc'] != 0 and 'is protected already' in again['error'], again
    p = asked(home, 'protection', 'protect', 'r-team', '--unattended')
    if strict:
        assert p['rc'] != 0 and '--take_clear' in p['error'], p
        p = asked(home, 'protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert p['rc'] == 0, p
    block = A.block_of(team)
    assert block and bool(block.get('sealed_only')) == strict, block
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
    assert routine(home)['rc'] == 0 and home.read(people / 'p2' / '_desc.yaml') == 'READ about: another made-up person\n'


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_an_unprotect_whose_block_cannot_be_taken_out_says_that_everything_is_written_back_and_what_follows(tmp_path, strict):
    home, team, people = make(tmp_path, strict = strict)
    a = told(home, BLOCK, 'BLOCK', 'r-team', 'not_replaced', 'unprotect')
    assert a['rc'] == 1 and a['fired'] == 1, a
    assert a['error'].endswith('its block "protected:" is not taken out. Every sealed file is written back in clear by now (4 file(s))'), a
    # what the sentence says: everything is in clear, the block is still there - and nothing is left beside _cmr.yaml
    assert A.block_of(team) and not list(people.rglob('*.fpk'))
    assert (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1
    assert sorted(p.name for p in team.iterdir() if p.name.startswith('_cmr.yaml')) == ['_cmr.yaml']
    # Not said by the sentence - what the commands that follow answer
    u = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    if strict:
        # a sealed-only repository: its list says "written back" while _cmr.yaml says "protected". The commands
        # refuse, and name the holder's word; with it, and then the writing back: done
        assert u['rc'] != 0 and 'left by a command of a holder that stopped at a file' in u['error'], u
        p = asked(home, 'protection', 'protect', 'r-team', '--unattended')
        assert p['rc'] != 0 and 'an unprotect that did not finish' in p['error'] and '--take_clear' in p['error'], p
        assert asked(home, 'protection', 'protect', 'r-team', '--unattended', '--take_clear')['rc'] == 0
        assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
        u = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    assert u['rc'] == 0, u
    assert A.block_of(team) is None and not list(people.rglob('*.fpk'))
    assert (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1


# ------------------------------------------------------------------------------------- the cleanup of duplicates

@pytest.mark.parametrize('how', ['a_core_that_cannot_say', 'not_read'])
def test_the_cleanup_of_duplicates_leaves_a_pair_alone_when_what_the_folder_is_cannot_be_said(tmp_path, how):
    home, team, other, mine = F.the_other_copied_in(tmp_path, True, MADE_UP)
    assert home.cx('--reindex', '-q')[0] == 0
    theirs = files_of(other)
    a = told(home, CLEANUP, 'CLEANUP', how)
    assert a['rc'] == 0 and files_of(other) == theirs, 'the other repository lost its own artifact to the trash: %s' % a
    assert [s for s in a['settled'] if 'left where it is' in s and 'could not be read at this moment' in s], a


def test_the_cleanup_of_duplicates_asks_the_callers_own_home(tmp_path):
    """A process that serves two homes: the pair lies in a folder that is not as THIS home registered it - the other
    home, which another thread looks at meanwhile, does not list the folder at all."""
    home, team, other, mine = F.the_other_copied_in(tmp_path / 'one', True, MADE_UP)
    assert home.cx('--reindex', '-q')[0] == 0
    second = A.Home(tmp_path / 'two' / 'home')
    assert second.cx('repo', 'list', '-q')[0] == 0        # a home of its own, with nothing of the first one
    theirs = files_of(other)
    a = told(home, CLEANUP_OF_TWO, 'CLEANUP_OF_TWO', second.path, home.path, 8)
    assert a['two homes'] is True and len(a['runs']) == 8, a
    assert files_of(other) == theirs, 'the other repository lost its own artifact to the trash: %s' % a
    for rc, settled in a['runs']:
        assert rc == 0 and [s for s in settled if 'left where it is' in s and 'not the repository this home registered' in s], a


# ------------------------------------------------------------------------- the lines of the list that name a folder

def test_the_lines_that_name_a_folder_are_the_lines_of_that_folder_alone(tmp_path):
    """Made-up folders and a made-up list, no cMeta home: a folder that the list names twice, under two names, and
    another folder beside it."""
    def folder(name, uid):
        d = tmp_path / name
        d.mkdir()
        (d / '_cmr.yaml').write_text('artifact: %s,%s\ncategory: %s\n' % (name, uid, A.REPO_CATEGORY), encoding = 'utf-8')
        return d

    a, b = folder('r-a', TEAM_UID), folder('r-b', OTHER_UID)
    listed = tmp_path / 'repos.json'
    listed.write_text(json.dumps({str(a): {'meta': {'registered': 'r-a,' + TEAM_UID}},
                                  str(a) + os.sep: {'meta': {'registered': 'made-up,' + MADE_UP}},
                                  str(b): {'meta': {'registered': 'r-b,' + OTHER_UID}}}), encoding = 'utf-8')
    lines = pr.lines_naming(str(a), str(listed))
    assert sorted(lines) == sorted([(str(a), 'r-a,' + TEAM_UID), (str(a) + os.sep, 'made-up,' + MADE_UP)]), lines
    assert pr.lines_naming(str(b), str(listed)) == [(str(b), 'r-b,' + OTHER_UID)]
    assert pr.lines_naming(str(tmp_path / 'r-c'), str(listed)) == []
    assert pr.registered_as(str(a), str(listed)) == pr.TWICE and pr.registered_as(str(b), str(listed)) == OTHER_UID
    said = pr.not_as_registered(MADE_UP, pr.TWICE, lines)
    assert ('"r-a,%s"' % TEAM_UID) in said and ('"made-up,%s"' % MADE_UP) in said, said
    assert str(b) not in said and 'r-b,' not in said, said                # the other folder's line is not said


# ------------------------------------------------------------------------------------- what a command goes by

def test_readers_writes_the_word_sealed_only_that_it_asked_about(tmp_path):
    home, team, people = make(tmp_path)
    assert home.cx('protection.key', 'person', 't-second', '--no_passphrase', '--who=a second made-up machine', '-q')[0] == 0
    a = told(home, LATER, 'LATER', 'readers', 'r-team', 'word')
    assert a['rc'] == 0 and a['looks'] == 1, a            # (one look: the one that it asked about)
    block = A.block_of(team)
    assert block.get('sealed_only') is True and len(block['for']) == 2, block
    assert routine(home)['rc'] == 0 and home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


@pytest.mark.parametrize('command', ['unprotect', 'protect'])
def test_a_file_that_cannot_be_read_at_the_look_of_what_seals_and_what_writes_back_stops_both(tmp_path, command):
    home, team, people = make(tmp_path, strict = False)
    if command == 'protect':
        A.write(people / 'p1' / 'a-new-file.txt', 'written in clear by a program\n')     # (something to seal)
    before = files_of(team)
    a = told(home, LATER, 'LATER', command, 'r-team', 'nothing')
    assert a['rc'] != 0 and CHANGED in a['error'] and 'cannot be read now' in a['error'], a
    assert files_of(team) == before                       # nothing was written back, nothing was sealed
    assert routine(home)['rc'] == 0 and home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


def test_status_with_a_key_asks_its_question_of_the_look_that_it_counts_by(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    lines = F.lines_kept(home)
    # its one look says another UID than the home registered (every later look would be the real file): refused, no key opened
    a = F.told(home, F.ONE_LOOK, 'status', 'r-team', MADE_UP)
    assert a['rc'] != 0 and SAID in a['error'] and 'no key is opened' in a['error'] and a['looks'] == 1, a
    # its one look is the real file (every later look would name a made-up UID): it goes by that look (the one look
    # more is the count of what the index holds, which goes by the registered name)
    a = F.later(home, 'status')
    assert a['rc'] == 0 and a['looks'] <= 2, a
    assert F.lines_kept(home) == lines


# ------------------------------------------------------------------------------------- keys that were handed

def test_keys_that_were_handed_stay_handed_in_a_nested_call_and_in_a_thread_that_the_call_is_carried_into(tmp_path):
    # a thread that a call is carried into (a page's pool): the keys are the ones of the call, with their mark
    said = {}
    prev = pr.set_keys(pr.handed({}))
    try:
        carried = pr.carry(pr.keys_handed)
        assert pr.keys_handed() is True
    finally:
        pr.set_keys(prev)
    for name, fn in (('carried', carried), ('not carried', pr.keys_handed)):
        t = threading.Thread(target = lambda name = name, fn = fn: said.__setitem__(name, fn()))
        t.start()
        t.join()
    assert said == {'carried': True, 'not carried': False}
    # a call inside such a call: what only a shell may do stays refused, whether the inner call names its keys again or not
    home, team, people = make(tmp_path, strict = False)
    artifact_line(team, 'r-team', MADE_UP)
    a = told(home, NESTED, 'NESTED', team)
    for how in ('names_its_keys', 'names_nothing'):
        assert a[how][0] == 1 and ('without a scope' in a[how][1] or 'manages none' in a[how][1]), (how, a)
    assert F.told(home, F.LISTED, team)['names'] == [TEAM_UID]


# ------------------------------------------------------------------------------------- a line that keeps no name

def test_a_second_line_that_keeps_no_name_locks_the_folder_under_the_uid_that_the_file_names(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    link = tmp_path / 'a-link-to-the-folder'
    a_link(link, team)
    try:
        artifact_line(team, 'r-team', MADE_UP)            # the file names a made-up UID; the first line keeps the registered one
        a = told(home, NO_NAME, 'NO_NAME', team, link)
        assert a['as'] == pr.TWICE and a['lines'] == ['', 'r-team,' + TEAM_UID], a     # (no name counts as a name of its own)
        assert a['rows'] == sorted([[MADE_UP, TEAM_UID, True], [MADE_UP, '', True]]), a
        # locked under what the home knows the folder by - and, for the line that keeps no name, under what the file names
        assert a['locked'] == sorted([MADE_UP, TEAM_UID]), a
    finally:
        no_link(link)


# ------------------------------------------------------------- two lines "protected:"; a protect again whose block

@pytest.mark.parametrize('command', ['unprotect', 'readers'])
def test_a_cmr_yaml_with_two_lines_protected_says_what_the_command_did_before(tmp_path, command):
    """Whoever writes the folder can put a second line "protected:" into _cmr.yaml. The command that writes the block
    does not choose between them - and says what it did before that."""
    home, team, people = make(tmp_path, strict = False)
    assert home.cx('protection.key', 'person', 't-second', '--no_passphrase', '--who=a second made-up machine', '-q')[0] == 0
    path = team / '_cmr.yaml'
    lines = path.read_bytes().decode('utf-8').split('\n')
    at = next(i for i, l in enumerate(lines) if l.startswith('protected:'))
    j = at + 1
    while j < len(lines) and lines[j].startswith((' ', '\t')):
        j += 1
    path.write_bytes('\n'.join(lines[:j] + lines[at:j] + lines[j:]).encode('utf-8'))
    assert A.block_of(team)                                               # (the file still reads)
    key_file = (team / pr.KEY_FILE).read_bytes()
    not_changed = '_cmr.yaml has 2 lines "protected:" and is not changed: its block "protected:" is not '
    if command == 'unprotect':
        a = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
        assert a['rc'] == 1 and a['error'].endswith(not_changed + 'taken out. Every sealed file is written back in clear by now (4 file(s))'), a
        assert not list(people.rglob('*.fpk'))                            # (it did write everything back)
    else:
        a = asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')
        assert a['rc'] == 1 and a['error'].endswith(not_changed + 'written. The key file is sealed again for the readers as this '
                                                    'command changed them'), a
        assert (team / pr.KEY_FILE).read_bytes() != key_file              # (it did seal the key file again)
    assert sorted(p.name for p in team.iterdir() if p.name.startswith('_cmr.yaml')) == ['_cmr.yaml']


def test_a_protect_again_whose_block_cannot_be_written_says_that_what_it_did_before_stays(tmp_path):
    """The block was taken out of _cmr.yaml by a hand: `protect` puts it back - and cannot, at this moment. It is no
    first protect: this command wrote no key file, and its sentence does not say that one was written."""
    home, team, people = make(tmp_path, strict = False)
    A.block_out_by_hand(team)
    assert A.block_of(team) is None
    a = told(home, BLOCK, 'BLOCK', 'r-team', 'not_replaced', 'protect', json.dumps({}))
    assert a['rc'] == 1 and a['fired'] == 1, a
    assert a['error'].endswith('its block "protected:" is not written. What this command did before that stays as it is'), a
    assert 'The key file of the repository' not in a['error'], a
    assert A.block_of(team) is None and sorted(p.name for p in team.iterdir() if p.name.startswith('_cmr.yaml')) == ['_cmr.yaml']
    # the same command once more, with nothing in its way: the block is back
    assert asked(home, 'protection', 'protect', 'r-team', '--unattended')['rc'] == 0 and A.block_of(team)
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
