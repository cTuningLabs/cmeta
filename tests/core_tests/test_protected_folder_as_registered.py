"""
What a folder IS, is the home's word.

The cMeta home registers every plugged folder with the name its `_cmr.yaml` said then (`repos.json`, the home's own
list of repositories - a file of the home, not of the folder), keeps that name against a file that changed, and lets it follow with
`cx repo reindex <folder> --take_identity`. The line `artifact:` of `_cmr.yaml` is a word of whoever writes the
folder. Somebody who writes a folder and holds no key copies ANOTHER repository of the same machine into it, whole -
its sealed files, its sealed list, its key file, its block - under that repository's UID or under a made-up one (to
copy needs no key). Then:

- `protect` (with or without `--take_clear`), `unprotect`, `readers` and `status --open` do nothing in that folder:
  no key is opened, nothing is written back in clear, and this machine writes down nothing new (a `protect` uses
  the note of an earlier unprotect up, as it always does);
- what the folder holds opens for nobody, and the repository that really has that UID goes on as before;
- `status` says it (`not as registered`);
- with the line put back everything goes on; a folder that its holder gave to another repository goes on after the
  home took its new name (`--take_identity` - which a protected repository of the home no longer refuses);
- a line in ANOTHER folder stops nothing in a repository's own folder.

The commands ask ONE look at the folder's file, before a key is opened, and go on with what that look said: a file
that cannot be read at it refuses, and the pin of a key is kept under the UID that was asked about. The home takes a
folder's new name from a shell alone - not for a call that was given a scope of any kind, or keys. A folder that the
home's list names twice under two names (plugged again under another way to write its path) opens for nobody. The
cleanup of duplicates moves nothing to the trash for a copy in such a folder. A line - or the word `sealed_only` -
that changes after a command asked stops what seals and what writes back, which look at the folder's file once.

Also here: a `_cmr.yaml` that is no UTF-8 in one plugged folder stops no command of the home; the line `artifact:` is
read as the engine reads it (a space after the comma), and `status` says a line that names no UID.

Made-up names, a throwaway key of a made-up machine. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import os
import pathlib

import pytest

from cmeta import protected as pr


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = _load('protected_again_helpers_6', 'test_protected_again_only_by_a_holder.py')
R = _load('protected_again_replayed_6', 'test_protected_again_replayed_list.py')
M = _load('protected_machine_remembers_6', 'test_protected_machine_remembers.py')
V = _load('protected_memory_vouched_6', 'test_protected_memory_vouched_for.py')

make, routine = R.make, R.routine
files_of, put, status, add_other = M.files_of, M.put, M.status, M.add_other
artifact_line, unprotect_answer = V.artifact_line, V.unprotect_answer
TEAM_UID, OTHER_UID, SOFT_UID = R.TEAM_UID, M.OTHER_UID, V.SOFT_UID
MADE_UP = 'c3d4e5f607182930'                            # a UID that no repository of the home has
THEIRS = 'about: a made-up person of the other repository\n'
SAID = 'than the one this cMeta home registered the folder with'

ROWS = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm))
found = {}
for repo in ('r-team', 'r-other'):
    r = cm.access({'category': 'demo.person', 'command': 'find', 'arg1': repo + ':*', 'con': False})
    found[repo] = sorted(str(a.get('cmeta', {}).get('name') or a.get('path')) for a in r.get('artifacts') or [])
registered = [pr.registered_as(p) for p in sys.argv[1:]]
kept, pr._current_home.repos_json = pr._current_home.repos_json, pr._current_home.repos_json + '.not-there'
unread = pr.registered_as(sys.argv[1])
pr._current_home.repos_json = kept
sys.stdout.write('ROWS ' + json.dumps({
    'rows': sorted([r['alias'], r['uid'], r['registered'], bool(r['strange'])] for r in pr.rows()),
    'locked': sorted(pr.locked_uids()), 'open': pr.open_uids(), 'found': found,
    'left_out': [pr.unlisted({'repo_uid': u, 'artifact_uid': '0' * 16}) for u in ('1b2c3d4e5f607182', 'c3d4e5f607182930')],
    'registered': registered, 'unread': unread,
    'into': str(pr.move_refused(sys.argv[2], sys.argv[1] + '/demo.person/q9')) if len(sys.argv) > 2 else '',
    'out_of': str(pr.move_refused(sys.argv[1] + '/demo.person/q1', sys.argv[2] + '/q8')) if len(sys.argv) > 2 else ''}))
'''

SCOPED = '''
import sys
from cmeta import CMeta
cm = CMeta()
r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': sys.argv[1], 'take_identity': True, 'force': True,
               'hide_repos': ['r-defs'], 'con': False})
sys.stdout.write('SCOPED %s %s' % (r.get('return'), r.get('error')))
'''


def asked(home, *words):
    rc, a, out = home.answer(*words)
    return {'rc': rc, 'error': str(a.get('error') or ''), 'out': out}


def in_clear(folder):
    """The files of the artifacts of a folder that hold the other repository's text in clear."""
    return sorted(k for k, v in files_of(folder).items() if THEIRS.encode('utf-8') in v)


def kept(home):
    """Everything that the machine of this home keeps beside its pins, as bytes (nothing of it is printed)."""
    folder = pathlib.Path(A.pins_path(home))
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file() and not p.name.endswith('.lock')}


def lines_kept(home):
    """The names of the lines that the machine of this home keeps (pins by UID, what it remembers) - names only."""
    data = json.loads(kept(home).get('data.json', b'{}').decode('utf-8'))
    return sorted(k for k, v in data.items() if v)


def rows_of(home, *paths):
    out = home.run(['-c', ROWS] + [str(p) for p in paths])[1]
    assert 'ROWS ' in out, out[-600:]
    return json.loads(out[out.index('ROWS ') + 5:].strip().splitlines()[0])


def the_other_copied_in(box, strict, uid):
    """r-team (sealed-only or not) and r-other (sealed-only) of one machine; then somebody who writes the folder of
    r-team and holds no key puts r-other into it, whole, under the UID `uid` in the line `artifact:`."""
    home, team, people = make(box, strict = strict)
    other = add_other(home, box)
    assert home.cx('protection.key', 'person', 't-second', '--no_passphrase', '--who=a second made-up machine', '-q')[0] == 0
    mine = files_of(team)
    put(team, files_of(other))
    artifact_line(team, 'r-team', uid)
    return home, team, other, mine


@pytest.mark.parametrize('uid', [OTHER_UID, MADE_UP], ids = ['other_uid', 'made_up_uid'])     # the UID of the other repository; one that no repository has
@pytest.mark.parametrize('strict', [False, True], ids = ['soft', 'strict'])                   # the folder's own repository: not sealed-only; sealed-only
def test_a_copy_of_another_repository_in_a_folder_is_not_opened_written_back_or_remembered(tmp_path, strict, uid):
    home, team, other, mine = the_other_copied_in(tmp_path, strict, uid)
    before, lines, key_file = files_of(team), lines_kept(home), (team / pr.KEY_FILE).read_bytes()
    assert uid == OTHER_UID or uid not in lines
    s = status(home, 'r-team')
    assert s['rc'] == 0 and s['status'].get('not_as_registered') is True, s['tail'][-900:]
    rc, said = home.cx('protection', 'status', 'r-team')
    assert rc == 0 and 'not as registered: True' in said and SAID in said and 'opens for nobody' in said, said[-900:]
    for words in (['unprotect', 'r-team', '--unattended'], ['protect', 'r-team', '--unattended'],
                  ['protect', 'r-team', '--unattended', '--take_clear'], ['readers', 'r-team', '--add=t-second', '--unattended'],
                  ['status', 'r-team', '--unattended']):
        a = asked(home, 'protection', *words)
        assert a['rc'] != 0 and SAID in a['error'] and uid in a['error'] and TEAM_UID in a['error'], (words, a['error'][-500:], a['out'][-300:])
        assert files_of(team) == before and in_clear(team) == [], (
            '%s wrote into the folder: %s' % (' '.join(words), in_clear(team)))
        assert (team / pr.KEY_FILE).read_bytes() == key_file
    # this machine wrote nothing down: no pin under the UID that the line names, no line for the folder
    assert lines_kept(home) == lines, sorted(set(lines_kept(home)) ^ set(lines))
    # what the folder holds opens for nobody, and is found by nobody ...
    assert THEIRS not in home.read(team / 'demo.person' / 'q1' / '_desc.yaml')
    r = rows_of(home, team, other / 'demo.person' / 'q1')
    assert ['r-team', uid, TEAM_UID, True] in r['rows'] and ['r-other', OTHER_UID, OTHER_UID, False] in r['rows'], r['rows']
    assert TEAM_UID in r['locked'] and OTHER_UID not in r['locked'] and r['open'] == [OTHER_UID], r
    assert 'does not hold its key' in r['into'] and 'does not hold its key' in r['out_of'], r
    # (The copy brings the UIDs of the other repository's artifacts, and of two folders that hold one artifact UID the
    # index of a home knows the first: the other repository's own artifact is not found by its name while the copy
    # is there - `cx repo duplicates` names the two. What is found through THIS folder is nothing.)
    assert r['found']['r-team'] == [] and r['left_out'] == [True, False], r
    assert home.cx('--reindex', '-q')[0] == 0             # the index looks at the folder again: the same
    r = rows_of(home, team, other / 'demo.person' / 'q1')
    assert r['found']['r-team'] == [] and TEAM_UID in r['locked'], r
    assert lines_kept(home) == lines
    # ... while the repository that really has that UID goes on (the reader says once that the other folder stays locked)
    said = home.read(other / 'demo.person' / 'q1' / '_desc.yaml')
    assert said.endswith('READ ' + THEIRS) and 'stays locked' in said and SAID in said, said[-900:]
    assert unprotect_answer(home, 'r-other')['rc'] == 0 and routine(home, 'r-other')['rc'] == 0
    assert home.read(other / 'demo.person' / 'q1' / '_desc.yaml').endswith('READ ' + THEIRS)


def test_with_the_line_put_back_everything_goes_on(tmp_path):
    home, team, other, mine = the_other_copied_in(tmp_path, False, MADE_UP)
    assert asked(home, 'protection', 'unprotect', 'r-team', '--unattended')['rc'] != 0
    put(team, mine)                                       # the holder put the folder back as it was
    s = status(home, 'r-team', '--unattended')
    assert s['rc'] == 0 and not s['status'].get('not_as_registered'), s['tail'][-600:]
    assert home.cx('--reindex', '-q')[0] == 0
    r = rows_of(home, team, other / 'demo.person' / 'q1')
    assert r['found'] == {'r-team': ['Made Up p1', 'Made Up p2'], 'r-other': ['Made Up q1']} and r['locked'] == [], r
    assert home.read(team / 'demo.person' / 'p1' / '_desc.yaml') == 'READ ' + A.V1
    assert unprotect_answer(home)['rc'] == 0 and routine(home)['rc'] == 0
    assert home.read(team / 'demo.person' / 'p1' / '_desc.yaml') == 'READ ' + A.V1


def test_a_folder_given_to_another_repository_goes_on_when_the_home_took_its_new_name(tmp_path):
    """... and the home takes a name while a sealed-only repository is plugged in it (r-other), which hides records
    of a call as a scope does and is no scope that somebody gave the call."""
    home, team, people = make(tmp_path, strict = False)
    add_other(home, tmp_path)                                         # sealed-only, and it stays plugged
    soft = add_other(home, tmp_path, name = 'r-soft', uid = SOFT_UID, strict = False)
    theirs = files_of(soft)
    assert home.cx('repo', 'unplug', 'r-soft', '-q')[0] == 0           # the OWNER moves r-soft into the folder of r-team
    put(team, theirs)
    u = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    assert u['rc'] != 0 and SAID in u['error'] and in_clear(team) == [], u['error'][-400:]
    # a call that was GIVEN a scope does not change what a folder is registered as ...
    out = home.run(['-c', SCOPED, str(team)])[1]
    assert 'SCOPED 1 ' in out and 'without a scope' in out, out[-400:]
    assert asked(home, 'protection', 'unprotect', 'r-team', '--unattended')['rc'] != 0
    # ... the holder, from a shell, does
    rc, out = home.cx('repo', 'reindex', str(team), '--take_identity', '-f')
    assert rc == 0, out[-800:]
    assert home.cx('--reindex', '-q')[0] == 0
    s = status(home, 'r-soft')
    assert s['rc'] == 0 and not s['status'].get('not_as_registered'), s['tail'][-600:]
    assert home.read(team / 'demo.person' / 'q1' / '_desc.yaml') == 'READ ' + THEIRS
    assert unprotect_answer(home, 'r-soft')['rc'] == 0 and in_clear(team) != []
    assert routine(home, 'r-soft')['rc'] == 0 and in_clear(team) == []
    assert home.read(team / 'demo.person' / 'q1' / '_desc.yaml') == 'READ ' + THEIRS


def test_no_first_key_is_made_in_a_folder_whose_line_names_another_uid(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    plain = tmp_path / 'r-plain'
    A.write(plain / '_cmr.yaml', 'artifact: r-plain,%s\ncategory: %s\n' % (SOFT_UID, A.REPO_CATEGORY))
    assert home.cx('repo', 'plug', str(plain), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    artifact_line(plain, 'r-plain', MADE_UP)              # somebody who writes the folder
    before, lines = files_of(plain), lines_kept(home)
    a = asked(home, 'protection', 'protect', 'r-plain', '--for=t-machine')
    assert a['rc'] != 0 and SAID in a['error'], a['error'][-400:]
    assert files_of(plain) == before and not (plain / pr.KEY_FILE).exists() and lines_kept(home) == lines
    artifact_line(plain, 'r-plain', SOFT_UID)             # the line put back: the first key is made
    assert home.cx('protection', 'protect', 'r-plain', '--for=t-machine', '-q')[0] == 0 and (plain / pr.KEY_FILE).is_file()


def test_a_line_in_another_folder_stops_nothing_in_a_repositorys_own_folder(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    soft = add_other(home, tmp_path, name = 'r-soft', uid = SOFT_UID, strict = False)
    assert unprotect_answer(home, 'r-soft')['rc'] == 0    # written back in clear by its holder ...
    artifact_line(team, 'r-team', SOFT_UID)               # ... and somebody writes its UID into the line of ANOTHER folder
    a = routine(home, 'r-soft')
    assert a['rc'] == 0, a['tail'][-600:]
    assert home.read(soft / 'demo.person' / 'q1' / '_desc.yaml').endswith('READ ' + THEIRS)
    assert not status(home, 'r-soft')['status'].get('not_as_registered')
    assert status(home, 'r-team')['status'].get('not_as_registered') is True


def test_what_the_home_registered_is_read_from_its_own_list(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    local = pathlib.Path(home.path) / 'repos' / 'local'
    r = rows_of(home, team, local, tmp_path / 'not-plugged')
    assert r['registered'][0] == TEAM_UID and r['registered'][2] == '' and r['unread'] is None, r
    assert r['found']['r-team'] == ['Made Up p1', 'Made Up p2'] and r['left_out'] == [False, False], r
    assert r['registered'][1] == '' or not local.is_dir(), r           # the home's own repository has no registered name
    assert r['rows'] == [['r-team', TEAM_UID, TEAM_UID, False]] and r['locked'] == [] and r['open'] == [TEAM_UID], r
    for named, registered, other in ((TEAM_UID, TEAM_UID, False), (MADE_UP, TEAM_UID, True), (MADE_UP.upper(), MADE_UP, False),
                                     (MADE_UP.upper(), TEAM_UID, True),
                                     ('', TEAM_UID, False), ('no-uid', TEAM_UID, False), (MADE_UP, '', False), (MADE_UP, None, False)):
        assert pr.other_than_registered(named, registered) is other, (named, registered)
    for entry, uid in (({'meta': {'registered': 'r-team,' + TEAM_UID}}, TEAM_UID), ({'meta': {'registered': TEAM_UID}}, TEAM_UID),
                       ({'meta': {'registered': 'a,b,' + TEAM_UID.upper()}}, TEAM_UID), ({'meta': {'registered': 'r-team,no-uid'}}, ''),
                       ({'meta': {'registered': 7}}, ''), ({'meta': 'x'}, ''), ({}, ''), (None, ''), ('x', '')):
        assert pr._registered_uid(entry) == uid, entry


def test_a_cmr_yaml_that_is_no_utf_8_stops_no_command_of_the_home(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    bad = tmp_path / 'r-bad'
    A.write(bad / '_cmr.yaml', 'artifact: r-bad,%s\ncategory: %s\n' % (SOFT_UID, A.REPO_CATEGORY))
    assert home.cx('repo', 'plug', str(bad), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    with open(str(bad / '_cmr.yaml'), 'ab') as f:
        f.write(b'# caf\xe9 - a byte that is no UTF-8\n')
    assert home.read(team / 'demo.person' / 'p1' / '_desc.yaml').endswith('READ ' + A.V1)
    s = status(home, 'r-team', '--unattended')
    assert s['rc'] == 0 and 'Traceback' not in s['tail'], s['tail'][-600:]
    assert routine(home)['rc'] == 0


# ------------------------------------------------------------------------------- one look; the home's own hands

ONE_LOOK = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
real, looks = pr._row_at, []


def the_first_look_says(root):
    # the FIRST look at the folder's _cmr.yaml says what the argument asks for; every later look is the real file
    looks.append(root)
    if len(looks) > 1:
        return real(root)
    if sys.argv[3] == 'nothing':
        return None
    return dict(real(root), uid = sys.argv[3])


pr._row_at = the_first_look_says
request = {'category': 'protection', 'command': sys.argv[1], 'arg1': sys.argv[2], 'unattended': True, 'con': False}
if sys.argv[1] == 'readers':
    request['add'] = ['t-second']
r = cm.access(request)
sys.stdout.write('ONE_LOOK ' + json.dumps({'rc': r.get('return', -1), 'error': str(r.get('error') or ''), 'looks': len(looks)}))
'''

GIVEN = '''
import json
import sys
from cmeta import CMeta
cm = CMeta()
request = {'category': 'repo', 'command': 'reindex', 'arg1': sys.argv[1], 'take_identity': True, 'force': True, 'con': False}
request.update(json.loads(sys.argv[2]))
r = cm.access(request)
sys.stdout.write('GIVEN %s %s' % (r.get('return'), r.get('error')))
'''

LISTED = '''
import json
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
with open(pr._current_home.repos_json, encoding = 'utf-8') as f:
    listed = json.load(f)
same = [p for p in listed if os.path.isdir(p) and os.path.samefile(p, sys.argv[1])]
sys.stdout.write('LISTED ' + json.dumps({'lines': len(same), 'names': sorted(pr._registered_uid(listed[p]) for p in same),
                                         'as': [pr.registered_as(p) for p in sys.argv[1:]],
                                         'rows': sorted([r['uid'], r['registered'], bool(r['strange']), bool(r.get('twice'))] for r in pr.rows()
                                                        if os.path.samefile(r['root'], sys.argv[1]))}))
'''

HELD = '''
import json
import os
import shutil
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm)                               # (the key of the repository that really has the UID is among them)
pr.set_keys(keys)
folder, uid = sys.argv[1], sys.argv[2]
q1, q7 = os.path.join(folder, 'demo.person', 'q1'), os.path.join(folder, 'demo.person', 'q7')
out = {'held': uid in keys, 'key_of': pr.key_of(pr.row_of(q1)) is not None}
found = pr.with_full_meta([{'path': q1, 'cmeta': {'artifact': 'x'}}])
out['whole_meta'] = found[0]['cmeta'] != {'artifact': 'x'}


def bytes_of(d):
    return {n: open(os.path.join(d, n), 'rb').read() for n in sorted(os.listdir(d))}


shutil.copytree(q1, q7)                                  # (as a copy of the artifact made by the file system alone)
before = bytes_of(q7)
try:
    pr.moved(q1, q7, copy = True)
    out['moved'] = 'went on'
except pr.Refused:
    out['moved'] = 'refused'
except Exception as e:
    out['moved'] = 'went on and stopped: ' + type(e).__name__
out['sealed_again'] = bytes_of(q7) != before
shutil.rmtree(q7)
pr.set_keys({sys.argv[3]: next(iter(keys.values()))})    # a call that holds a key under a UID that no repository of the home has
out['open'] = pr.open_uids()
sys.stdout.write('HELD ' + json.dumps(out))
'''


def told(home, script, *words):
    """What a script of this file printed after its mark (the first word of the script's name), as a dictionary."""
    mark = {ONE_LOOK: 'ONE_LOOK ', LISTED: 'LISTED ', HELD: 'HELD '}[script]
    out = home.run(['-c', script] + [str(w) for w in words])[1]
    assert mark in out, out[-800:]
    return json.loads(out[out.index(mark) + len(mark):].strip().splitlines()[0])


@pytest.mark.parametrize('first', ['nothing', TEAM_UID], ids = ['not_read', 'the_registered_line'])
@pytest.mark.parametrize('command', ['unprotect', 'readers'])
def test_the_question_and_the_pin_go_by_one_look_at_the_folders_file(tmp_path, command, first):
    """Somebody else writes the folder's _cmr.yaml while a command runs: the look that the command asks its question of
    cannot read the file, or reads the registered line - and every later look reads the made-up one."""
    home, team, other, mine = the_other_copied_in(tmp_path, False, MADE_UP)
    if first != 'nothing':
        # (the key file that the copy brought, written for the folder's registered UID by a holder of that other key:
        # as it came it names the other repository, and the command stops at the key file itself)
        A.the_key_file_names(home, team, TEAM_UID)
    before, lines, key_file = files_of(team), lines_kept(home), (team / pr.KEY_FILE).read_bytes()
    a = told(home, ONE_LOOK, command, 'r-team', first)
    assert a['rc'] != 0, a
    if first == 'nothing':
        # a look that cannot read the file is no "as registered": refused as a list that cannot be read is
        assert 'cannot be read at this moment' in a['error'] and 'no key is opened' in a['error'], a
    else:
        # asked of the registered line, the command goes on with THAT row: the key file that the copy brought is not
        # the key that this machine pinned for the folder's own repository
        assert 'not the one this machine kept' in a['error'], a
    assert files_of(team) == before and in_clear(team) == [] and (team / pr.KEY_FILE).read_bytes() == key_file
    assert lines_kept(home) == lines and MADE_UP not in lines_kept(home), sorted(set(lines_kept(home)) ^ set(lines))


def test_a_cmr_yaml_that_cannot_be_read_refuses_before_a_key_is_opened_and_status_says_it(tmp_path):
    home, team, other, mine = the_other_copied_in(tmp_path, False, MADE_UP)
    (team / '_cmr.yaml').write_bytes(b'artifact: [half a line, as a writer at work leaves it for a moment\n')
    before, lines = files_of(team), lines_kept(home)
    for words in (['unprotect', 'r-team', '--unattended'], ['protect', 'r-team', '--unattended', '--take_clear'],
                  ['readers', 'r-team', '--add=t-second', '--unattended'], ['status', 'r-team', '--unattended']):
        a = asked(home, 'protection', *words)
        assert a['rc'] != 0 and 'cannot be read at this moment' in a['error'] and 'no key is opened' in a['error'], (words, a['error'][-400:], a['out'][-300:])
        assert files_of(team) == before and lines_kept(home) == lines, words
    s = status(home, 'r-team')                            # (said with no key)
    assert s['rc'] == 0 and s['status'].get('cmr_not_read') is True and 'cannot be read at this moment' in s['tail'], s['tail'][-700:]
    put(team, mine)                                       # the folder as it was: everything goes on
    assert home.cx('--reindex', '-q')[0] == 0
    assert not status(home, 'r-team')['status'].get('cmr_not_read')
    assert unprotect_answer(home)['rc'] == 0 and routine(home)['rc'] == 0


def test_the_home_takes_a_folders_new_name_from_a_shell_alone(tmp_path):
    """The registered name decides what opens in a folder: a call that was GIVEN anything - a scope of any kind, or
    keys (a server's call for a person, also one for whom nothing opens) - does not change it."""
    home, team, people = make(tmp_path, strict = False)
    artifact_line(team, 'r-team', MADE_UP)                # somebody who writes the folder
    for given in ({'protection_keys': {}}, {'allow_repos': ['r-team']}, {'default_sensitivity': 'general'}, {'clearance': 'personal'},
                  {'hide_repos': ['r-defs']}, {'write_repos': ['r-team']}):
        out = home.run(['-c', GIVEN, str(team), json.dumps(given)])[1]
        assert 'GIVEN 1 ' in out and ('without a scope' in out or 'manages none' in out), (given, out[-400:])
        assert told(home, LISTED, team)['names'] == [TEAM_UID], given
    out = home.run(['-c', GIVEN, str(team), '{}'])[1]     # a program of the machine itself, with nothing given: as a shell
    assert 'GIVEN 0 ' in out, out[-400:]
    assert told(home, LISTED, team)['names'] == [MADE_UP]


def another_way_to_write(folder, box, how):
    """The same folder under another way to write its path: other letters (where the file system does not tell them
    apart), or a link."""
    if how == 'other_letters':
        other = pathlib.Path(str(folder).swapcase())
        if str(other) == str(folder) or not other.is_dir() or not os.path.samefile(str(other), str(folder)):
            pytest.skip('this file system tells the letters of a path apart')
        return other
    link = box / 'a-link-to-the-folder'
    try:
        os.symlink(str(folder), str(link), target_is_directory = True)
    except (OSError, NotImplementedError):
        try:
            import _winapi
            _winapi.CreateJunction(str(folder), str(link))
        except Exception:
            pytest.skip('no link can be made here')
    return link


@pytest.mark.parametrize('how', ['other_letters', 'a_link'])
def test_a_folder_plugged_a_second_time_under_another_way_to_write_its_path_opens_for_nobody(tmp_path, how):
    home, team, other, mine = the_other_copied_in(tmp_path, False, MADE_UP)
    second = another_way_to_write(team, tmp_path, how)
    lines, before = lines_kept(home), files_of(team)
    # the home's word is asked of the FOLDER, however its path is written
    assert told(home, LISTED, team, second)['as'] == [TEAM_UID, TEAM_UID]
    # the holder: "make sure it is plugged", from another way to write the path - the copy's made-up name is nobody's
    rc, out = home.cx('repo', 'plug', str(second), '-q')
    now = told(home, LISTED, team, second)
    if rc != 0 or now['lines'] < 2:
        # (an engine that refuses the second plug by itself: the folder has one line, and is as before)
        assert now['names'] == [TEAM_UID] and now['as'] == [TEAM_UID, TEAM_UID], (rc, now, out[-400:])
        pytest.skip('this engine refuses the second plug of the folder by itself: one line, as before')
    assert now['names'] == sorted([MADE_UP, TEAM_UID]) and now['as'] == [pr.TWICE, pr.TWICE], now
    assert now['rows'] and all(r[2] and r[3] for r in now['rows']), now['rows']      # every line of the folder: strange, twice
    for name in (TEAM_UID, MADE_UP):                      # the folder by the name of either line of the list
        for words in (['unprotect', name, '--unattended'], ['protect', name, '--unattended', '--take_clear'],
                      ['readers', name, '--add=t-second', '--unattended'], ['status', name, '--unattended'],
                      ['forget', name, '--list_number']):         # (the way back of the number of the sealed list)
            a = asked(home, 'protection', *words)
            assert a['rc'] != 0 and 'more than once' in a['error'] and 'no key is opened' in a['error'], (words, a['error'][-500:], a['out'][-300:])
            assert files_of(team) == before and in_clear(team) == [], words
    s = status(home, TEAM_UID)
    assert s['rc'] == 0 and s['status'].get('not_as_registered') is True and 'more than once' in s['tail'], s['tail'][-700:]
    # the reader, with this machine's keys, through either way to the folder: nothing opens, nothing is pinned
    for folder in (team, second):
        assert THEIRS not in home.read(folder / 'demo.person' / 'q1' / '_desc.yaml')
    assert lines_kept(home) == lines and MADE_UP not in lines_kept(home), sorted(set(lines_kept(home)) ^ set(lines))
    assert home.read(other / 'demo.person' / 'q1' / '_desc.yaml').endswith('READ ' + THEIRS)      # the real one goes on
    # the cure: the folder as it was, and ONE line of the list
    put(team, mine)
    assert home.cx('repo', 'unplug', str(second), '-q')[0] == 0
    if told(home, LISTED, team)['names'] != [TEAM_UID]:   # (an unplug that took the folder's first line, or both)
        home.cx('repo', 'unplug', str(team), '-q')
        home.cx('repo', 'unplug', str(second), '-q')
        assert home.cx('repo', 'plug', str(team), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    now = told(home, LISTED, team)
    assert now['lines'] == 1 and now['names'] == [TEAM_UID] and now['as'] == [TEAM_UID], now
    assert unprotect_answer(home)['rc'] == 0 and routine(home)['rc'] == 0
    assert home.read(team / 'demo.person' / 'p1' / '_desc.yaml') == 'READ ' + A.V1


def test_the_cleanup_of_duplicates_moves_nothing_for_a_copy_in_a_folder_that_is_not_as_registered(tmp_path):
    """The copy brings the UIDs of the other repository's artifacts, and the folder that somebody wrote comes first in
    the home's list: the index knows the COPY, and the other repository's own artifact is the one "left out"."""
    home, team, other, mine = the_other_copied_in(tmp_path, True, MADE_UP)
    assert home.cx('--reindex', '-q')[0] == 0
    theirs = files_of(other)
    rc, a, out = home.answer('repo', 'duplicates', '--remove_identical')
    assert rc == 0, out[-800:]
    assert files_of(other) == theirs, 'the other repository lost its own artifact to the trash: %s' % out[-600:]
    assert [s for s in a.get('settled') or [] if 'left where it is' in s.get('action', '') and 'not the repository this home registered' in s['action']], a
    assert 'left where it is' in out and '0 identical left-out copies moved to the trash' in out, out[-800:]
    put(team, mine)                                       # the folder put right, one index run: everything is found again
    assert home.cx('--reindex', '-q')[0] == 0
    r = rows_of(home, team, other / 'demo.person' / 'q1')
    assert r['found'] == {'r-team': ['Made Up p1', 'Made Up p2'], 'r-other': ['Made Up q1']} and r['locked'] == [], r


def test_status_names_no_word_that_is_not_taken_in_a_folder_that_is_not_as_registered(tmp_path):
    home, team, other, mine = the_other_copied_in(tmp_path, True, MADE_UP)
    rc, text = home.cx('protection', 'status', 'r-team')
    assert rc == 0 and 'remembered other uid: True' in text and 'not as registered: True' in text, text[-900:]
    assert 'protect --take_clear says' not in text and 'the next warning says what comes first' in text, text[-900:]
    a = asked(home, 'protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert a['rc'] != 0 and SAID in a['error'] and 'with or without --take_clear' in a['error'], a['error'][-500:]


def test_the_older_refusal_of_a_remembered_folder_holds_once_the_home_took_the_new_name(tmp_path):
    """A remembered folder, its key file gone, another UID in its line: while the home registered the folder with the
    remembered UID the new question answers; once the home has taken the line's UID as the folder's name - the
    holder's own command - what this MACHINE remembers of the folder still refuses a new key under another UID."""
    home, team, people = make(tmp_path)
    (team / pr.KEY_FILE).unlink()
    artifact_line(team, 'r-team', MADE_UP)
    V.no_block(team)
    a = M.by_hand(home, 'r-team', '--for=t-machine', '--take_clear')
    assert a['rc'] != 0 and SAID in a['tail'] and not (team / pr.KEY_FILE).exists(), a
    M.given_to(home, team)                                # the home takes the folder's new name
    assert told(home, LISTED, team)['names'] == [MADE_UP]
    b = M.by_hand(home, 'r-team', '--for=t-machine', '--take_clear')
    assert b['rc'] != 0 and SAID not in b['tail'] and 'remembers a sealed-only repository in this folder' in b['tail'], b
    assert TEAM_UID in b['tail'] and 'with or without --take_clear' in b['tail'] and not (team / pr.KEY_FILE).exists(), b
    artifact_line(team, 'r-team', TEAM_UID)               # the line put back, and the home's name with it
    M.given_to(home, team)
    c = M.by_hand(home, 'r-team', '--for=t-machine', '--take_clear')
    assert c['rc'] == 0 and c['sealed_only'] is True, c


def test_a_key_held_under_the_uid_that_the_file_names_opens_nothing_of_such_a_folder(tmp_path):
    """The line of the folder names the UID of the OTHER repository, which is plugged and whose key the call holds: the
    key is the other repository's, not this folder's - the whole meta is not added to a found record, a move is not
    followed, and a key held under a UID that only such a folder names counts as no open repository."""
    home, team, other, mine = the_other_copied_in(tmp_path, False, OTHER_UID)
    before = files_of(team)
    h = told(home, HELD, team, OTHER_UID, MADE_UP)
    assert h['held'] is True and h['key_of'] is False and h['whole_meta'] is False, h
    assert h['moved'] == 'refused' and h['sealed_again'] is False and files_of(team) == before, h
    assert h['open'] == [], h                             # (no repository of the home has the made-up UID)
    artifact_line(team, 'r-team', MADE_UP)                # the same folder under a UID that no repository has
    h = told(home, HELD, team, OTHER_UID, MADE_UP)
    assert h['open'] == [] and h['key_of'] is False and h['moved'] == 'refused', h


def test_the_line_is_read_as_the_engine_reads_it_and_a_line_with_no_uid_is_said(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    text = (team / '_cmr.yaml').read_text(encoding = 'utf-8')
    lines = lines_kept(home)

    def line(new):
        (team / '_cmr.yaml').write_text('\n'.join(new if l.startswith('artifact:') else l for l in text.split('\n')), encoding = 'utf-8')

    line('artifact: r-team, ' + MADE_UP)                  # a space after the comma: the engine reads the made-up UID
    s = status(home, 'r-team')
    assert s['rc'] == 0 and s['status'].get('not_as_registered') is True, s['tail'][-600:]
    a = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    assert a['rc'] != 0 and SAID in a['error'] and MADE_UP in a['error'], a['error'][-400:]
    line('artifact: r-team')                              # a line that names no UID
    s = status(home, 'r-team')
    assert s['rc'] == 0 and s['status'].get('no_uid') is True and 'names no UID' in s['tail'], s['tail'][-600:]
    a = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    assert a['rc'] != 0 and 'names no UID' in a['error'], a['error'][-400:]
    assert lines_kept(home) == lines
    line('artifact: r-team,' + TEAM_UID)                  # as it was
    assert unprotect_answer(home)['rc'] == 0 and routine(home)['rc'] == 0


# ------------------------------------------------------------------- a line that changes after the command asked

LATER = """
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
real, looks = pr._row_at, []


def later_looks_say(root):
    # the first look at the folder's _cmr.yaml is the real file; every later look names a made-up UID
    looks.append(root)
    row = real(root)
    return row if len(looks) == 1 or row is None else dict(row, uid = sys.argv[3])


pr._row_at = later_looks_say
r = cm.access({'category': 'protection', 'command': sys.argv[1], 'arg1': sys.argv[2], 'unattended': True, 'con': False})
sys.stdout.write('LATER ' + json.dumps({'rc': r.get('return', -1), 'error': str(r.get('error') or ''), 'looks': len(looks)}))
"""


def later(home, command):
    out = home.run(['-c', LATER, command, 'r-team', MADE_UP])[1]
    assert 'LATER ' in out, out[-800:]
    return json.loads(out[out.index('LATER ') + 6:].strip().splitlines()[0])


@pytest.mark.parametrize('strict', [False, True], ids = ['soft', 'strict'])
def test_a_line_that_changes_after_the_command_asked_stops_the_sealing_and_the_writing_back(tmp_path, strict):
    """The folder's OWN repository, as registered, its key pinned here. A command asks its question of the real file;
    every later look - of what writes back, of what seals - names a made-up UID, as when somebody else rewrote the
    file meanwhile. Nothing is written back, sealed or put into a sealed list under a UID that was not asked about,
    and with nobody at the file the repository is as it was."""
    home, team, people = make(tmp_path, strict = strict)
    before, lines = files_of(team), lines_kept(home)
    a = later(home, 'unprotect')
    assert a['rc'] != 0 and 'changed while this command ran' in a['error'] and MADE_UP in a['error'] and TEAM_UID in a['error'], a
    assert files_of(team) == before and lines_kept(home) == lines, 'an unprotect that stopped wrote something'
    assert unprotect_answer(home)['rc'] == 0              # nobody at the file: written back, as the holder asks
    clear, lines = files_of(team), lines_kept(home)
    assert A.V1.encode('utf-8') in clear['demo.person/p1/_desc.yaml']
    b = later(home, 'protect')
    assert b['rc'] != 0 and 'changed while this command ran' in b['error'], b
    now = files_of(team)
    assert {k: v for k, v in now.items() if k != '_cmr.yaml'} == {k: v for k, v in clear.items() if k != '_cmr.yaml'}, (
        'a protect that stopped sealed something, or wrote a list: %s' % sorted(set(now) ^ set(clear)))
    assert MADE_UP not in lines_kept(home)
    c = routine(home)                                     # nobody at the file: sealed again (a sealed-only one on the holder's word,
    if c['rc'] != 0:                                      # as after every protect that was refused: its note was used up)
        assert strict and M.refused(c), c
        c = routine(home, 'r-team', '--take_clear')
    assert c['rc'] == 0 and bool(c['sealed_only']) is strict, c
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + A.V1


# ------------------------------------------------------------------- the word sealed_only that changes after the command asked

WRITE = """
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm))
with pr.open(sys.argv[1], 'w', encoding = 'utf-8') as f:
    f.write(sys.argv[2])
sys.stdout.write('WRITTEN')
"""

LATER_WORD = """
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
real, looks, true_ones = pr._row_at, [], int(sys.argv[3])


def later_looks_say(root):
    # the first looks at the folder's _cmr.yaml (sys.argv[3] of them) are the real file; at every later look the word
    # sealed_only is the OTHER one - out of the block of a sealed-only repository, in the block of one that is not
    looks.append(root)
    row = real(root)
    if len(looks) <= true_ones or row is None:
        return row
    block = dict(row.get('block') or {})
    if pr.strict(row):
        block.pop('sealed_only', None)
    else:
        block['sealed_only'] = True
    return dict(row, block = block)


pr._row_at = later_looks_say
r = cm.access({'category': 'protection', 'command': sys.argv[1], 'arg1': sys.argv[2], 'unattended': True, 'con': False})
sys.stdout.write('LATER ' + json.dumps({'rc': r.get('return', -1), 'error': str(r.get('error') or ''), 'looks': len(looks),
                                        'sealed_only': r.get('sealed_only'), 'status': r.get('status') or {}}))
"""

INSIDE = """
import json
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
key = pr.machine_keys(cm)[sys.argv[2]]
if sys.argv[3] == 'sealed':
    # a first sealing's list is made by the sealing itself: the list goes once the program holds the key (a folder
    # of a sealed-only repository that this machine remembers stays locked for whoever comes without the key then)
    os.unlink(os.path.join(sys.argv[1], pr.LIST_FILE))
    pr.refresh()
real, looks, out = pr._row_at, [], {}


def later_looks_say(root):
    # the first look is the real file; at every later look the word sealed_only is out of the block
    looks.append(root)
    row = real(root)
    if len(looks) == 1 or row is None:
        return row
    return dict(row, block = {k: v for k, v in (row.get('block') or {}).items() if k != 'sealed_only'})


pr._row_at = later_looks_say
try:
    if sys.argv[3] == 'written_back':
        out['n'] = pr.unseal_repository(sys.argv[1], key)
    else:
        out['n'] = pr.seal_repository(sys.argv[1], key, take_clear = True, anew = True)
except pr.Refused as e:
    out['refused'] = str(e)
out['looks'] = len(looks)
sys.stdout.write('INSIDE ' + json.dumps(out))
"""


def later_word(home, command, true_ones = 1):
    out = home.run(['-c', LATER_WORD, command, 'r-team', str(true_ones)])[1]
    assert 'LATER ' in out, out[-800:]
    return json.loads(out[out.index('LATER ') + 6:].strip().splitlines()[0])


def inside(home, team, what):
    out = home.run(['-c', INSIDE, str(team), TEAM_UID, what])[1]
    assert 'INSIDE ' in out, out[-800:]
    return json.loads(out[out.index('INSIDE ') + 7:].strip().splitlines()[0])


def an_older_sealed_file_put_back(home, people):
    """A holder writes a newer text of p1 through the engine; somebody who writes the folder and holds no key puts
    the older sealed file back in its place (a copy needs no key): the sealed list does not vouch for it. Returns the
    newer sealed bytes."""
    sealed = people / 'p1' / ('_desc.yaml' + pr.SUFFIX)
    older = sealed.read_bytes()
    assert home.run(['-c', WRITE, str(people / 'p1' / '_desc.yaml'), 'about: a NEWER text of a made-up person\n'])[1].endswith('WRITTEN')
    newer = sealed.read_bytes()
    assert newer != older
    sealed.write_bytes(older)
    return newer


CHANGED = 'changed while this command ran'


def test_the_word_sealed_only_taken_out_after_the_command_asked_stops_the_writing_back_and_the_sealing(tmp_path):
    """A sealed-only repository, as registered, its key pinned here. The command asks its question of the real file -
    and then its holder types a passphrase: time enough for somebody who writes the folder to take the word
    `sealed_only` out of _cmr.yaml. What writes back and what seals look at the file then: they are handed what the
    command went by, and stop. An OLDER sealed file put back (which the sealed list does not vouch for) is not
    written back in clear; a clear file that waits is not sealed without the holder's word."""
    home, team, people = make(tmp_path, strict = True)
    newer = an_older_sealed_file_put_back(home, people)
    before, lines = files_of(team), lines_kept(home)
    a = later_word(home, 'unprotect')
    assert a['rc'] != 0 and CHANGED in a['error'] and 'sealed_only' in a['error'], a
    assert files_of(team) == before and lines_kept(home) == lines, 'an unprotect that stopped wrote something'
    b = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')      # nobody at the file: the list's own refusal
    assert b['rc'] != 0 and 'other_bytes: 1' in b['error'] and 'nothing written back' in b['error'], b['error'][-400:]
    assert files_of(team) == before
    (people / 'p1' / ('_desc.yaml' + pr.SUFFIX)).write_bytes(newer)           # the holder's own file back
    A.write(people / 'p2' / 'note.yaml', 'note: written in clear by somebody who holds no key\n')
    before, lines = files_of(team), lines_kept(home)
    c = later_word(home, 'protect')
    assert c['rc'] != 0 and CHANGED in c['error'] and 'sealed_only' in c['error'], c
    assert files_of(team) == before and lines_kept(home) == lines, 'a protect that stopped sealed something: %s' % sorted(
        set(files_of(team)) ^ set(before))
    d = routine(home)                                     # nobody at the file: what waits in clear is asked about, as ever
    assert M.refused(d), d
    (people / 'p2' / 'note.yaml').unlink()
    assert routine(home)['rc'] == 0 and home.read(people / 'p1' / '_desc.yaml') == 'READ about: a NEWER text of a made-up person\n'


def test_the_word_sealed_only_put_in_after_the_command_asked_stops_the_commands_too(tmp_path):
    """The other way round: a protected repository that is not sealed-only, and the word in its block at every look
    after the command's own. Nothing is written back or sealed as a sealed-only repository that nobody asked for."""
    home, team, people = make(tmp_path, strict = False)
    before, lines = files_of(team), lines_kept(home)
    for command in ('unprotect', 'protect'):
        a = later_word(home, command)
        assert a['rc'] != 0 and CHANGED in a['error'] and 'not sealed-only' in a['error'], (command, a)
        assert files_of(team) == before and lines_kept(home) == lines, 'a refused %s wrote or kept something' % command
    assert unprotect_answer(home)['rc'] == 0 and routine(home)['rc'] == 0     # nobody at the file: as the holder asks
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + A.V1


def test_what_writes_back_and_what_seals_look_at_the_folders_file_once(tmp_path):
    """What seals a repository, and what writes it back, looks at _cmr.yaml ONCE and goes by that look to
    its end: what it asks of the sealed list, what it writes back, the list that it makes. (Called here as a program
    calls them, with the key - a look that changed in between decided nothing.)"""
    home, team, people = make(tmp_path, strict = True)
    an_older_sealed_file_put_back(home, people)
    before = files_of(team)
    a = inside(home, team, 'written_back')
    assert a['looks'] == 1 and 'other_bytes: 1' in a.get('refused', '') and 'n' not in a, a
    assert files_of(team) == before, 'what the sealed list does not vouch for was written back'

    home, team, people = make(tmp_path / 'second', strict = True)
    b = inside(home, team, 'sealed')                      # (the list is taken out there, once the key is held)
    assert b['looks'] == 1 and 'refused' not in b, b
    s = status(home, 'r-team', '--unattended')
    assert s['rc'] == 0 and s['status'].get('sealed_only') is True and s['status'].get('not_listed') == 0, s
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + A.V1


def test_what_a_command_says_and_remembers_at_its_end_goes_by_what_it_asked(tmp_path):
    """`protect` of a repository that is NOT sealed-only: the word in the block at every look after the command's and
    the sealing's own (somebody wrote it in right after the sealing). The command says what it did - not sealed-only -
    and this machine writes nothing down of a sealed-only repository that never was. And `status` counts by its one
    look."""
    home, team, people = make(tmp_path, strict = False)
    lines = lines_kept(home)
    a = later_word(home, 'protect', true_ones = 2)
    assert a['rc'] == 0 and not a['sealed_only'] and not a['status'].get('sealed_only'), a
    assert lines_kept(home) == lines, 'this machine wrote down a sealed-only repository on the word of a later look'

    home, team, people = make(tmp_path / 'second', strict = True)
    b = later_word(home, 'status')
    assert b['rc'] == 0 and b['sealed_only'] is True and b['status'].get('sealed_only') is True and b['status'].get('not_listed') == 0, b
