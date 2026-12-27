"""
What a machine's memory of sealed-only repositories is written on, what it is kept under, and what a hand does.

The machine that sealed a sealed-only repository, or wrote it back in clear, remembers its KEY and its FOLDER for
good, beside the keys' pins (test_protected_machine_remembers.py). This file is about the memory itself:

- it is written on what a key vouched for, or on the holder's own word, alone - a sealed list that opened,
  --sealed_only on the command line, a sealing that ended sealed-only: never on the word `sealed_only` of
  _cmr.yaml alone (whoever writes the folder writes that): a command that has that word alone to go by, and is
  refused, leaves nothing;
- a note of an unprotect that is still there says the same of its folder as the two lines do;
- the folder's line always keeps the repository's UID: a NEW key made on the holder's word is pinned under that UID alone,
  and another UID in _cmr.yaml than the remembered one is asked about - so a second folder of the same key, or
  another repository of the home, is never locked out by a word of this folder;
- what is no UID is kept under nothing: the UID line of _cmr.yaml cannot name another line of the memory;
- unprotect asks what protect asks, and writes nothing back beside a list that says "written back";
- a data file of the memory that holds no dictionary cannot be read;
- sealed files of another key that were left in a folder do not stop a first protect there: they are left as they
  are, counted and said, and nobody reads them;
- the refusals that the memory of a folder makes (another key or another UID there, a key file gone from it, a
  lost list) name what a hand empties, as ONE command that works when it is copied; protect says what
  --take_clear was taken for; status names the lines.

Made-up names, a throwaway key of a made-up machine. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import os
import pathlib
import re
import shutil
import stat

import pytest

from cmeta import protected as pr


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = _load('protected_again_helpers_2', 'test_protected_again_only_by_a_holder.py')
R = _load('protected_again_replayed_2', 'test_protected_again_replayed_list.py')
M = _load('protected_machine_remembers_2', 'test_protected_machine_remembers.py')

make, brief, note, routine, clear_block = R.make, R.brief, R.note, R.routine, R.clear_block
files_of, put, with_a_planted_file, refused, unprotect, status, by_hand, add_other = (
    M.files_of, M.put, M.with_a_planted_file, M.refused, M.unprotect, M.status, M.by_hand, M.add_other)
AS_REGISTERED, given_to = M.AS_REGISTERED, M.given_to
V1, V2, PLANTED = A.V1, A.V2, A.PLANTED
TEAM_UID, TWIN_UID, OTHER_UID, SOFT_UID = R.TEAM_UID, R.TWIN_UID, M.OTHER_UID, '6a7b8c9d0e1f2a3b'
PLANT, KEY_FILE, LIST_FILE = M.PLANT, M.KEY_FILE, M.LIST_FILE
BOTH, NONE = M.BOTH, M.NONE
# the command a refusal prints for the hand that empties a line (in an answer as JSON its quotes come with a backslash)
HAND = re.compile(r'cx config set (\S+) \\?"--meta\.((?:sealed-only-at-|written-back-)[0-9a-f]{64})=\\?"(.)')

# one line of the machine's dictionary, as booleans and lengths (never its value)
LINE = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
m = pr.machine_memory(cm) or {}
v = str(m.get(sys.argv[1]) or '')
if sys.argv[2:3] == ['set']:
    cm.access({'category': 'config', 'command': 'set', 'arg1': pr._pins_ref(cm), 'meta': {sys.argv[1]: sys.argv[3]}, 'con': False})
if sys.argv[2:3] == ['no-uid']:
    # the line as it is with no UID kept in it (its first two parts)
    cm.access({'category': 'config', 'command': 'set', 'arg1': pr._pins_ref(cm), 'meta': {sys.argv[1]: '@'.join(v.split('@')[:2])}, 'con': False})
sys.stdout.write('LINE ' + json.dumps({'there': bool(v), 'parts': len(v.split('@')) if v else 0, 'is': v == (sys.argv[3] if sys.argv[3:] else None)}))
'''

# protect, in one process, on a machine whose memory reads the first time and cannot be read the second
SECOND_READ = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
real, calls = pr.machine_memory, []


def once(cm_, root = None):
    calls.append(1)
    return real(cm_, root) if len(calls) == 1 else None


pr.machine_memory = once
r = cm.access({'category': 'protection', 'command': 'protect', 'arg1': sys.argv[1], 'unattended': True, 'con': False})
sys.stdout.write('SECOND %d %d %s' % (r.get('return', -1), len(calls), 'cannot be read' in str(r.get('error') or '')))
'''


# protect --for --take_clear, in one process, while somebody rewrites the UID line of the folder's _cmr.yaml between
# the command's look at that line and its end (here: as soon as the new key file is written)
LINE_CHANGED_MEANWHILE = '''
import pathlib
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
real = pr.write_key_file


def and_then_the_line(root, readers, key, uid):
    real(root, readers, key, uid)
    p = pathlib.Path(root) / '_cmr.yaml'
    lines = p.read_text(encoding = 'utf-8').split(chr(10))
    p.write_text(chr(10).join('artifact: %s,%s' % (sys.argv[2], sys.argv[3]) if l.startswith('artifact:') else l for l in lines), encoding = 'utf-8')


pr.write_key_file = and_then_the_line
r = cm.access({'category': 'protection', 'command': 'protect', 'arg1': sys.argv[1], 'for': 't-machine', 'take_clear': True, 'con': False})
sys.stdout.write('MEANWHILE %d %s' % (r.get('return', -1), r.get('error') or ''))
'''


def line(home, name, *more):
    out = home.run(['-c', LINE, name] + list(more))[1]
    assert 'LINE ' in out, out[-400:]
    return json.loads(out[out.index('LINE ') + 5:].strip().splitlines()[0])


def artifact_line(folder, alias, uid):
    """What somebody who writes the folder does with an editor: the line `artifact:` of _cmr.yaml."""
    p = pathlib.Path(folder) / '_cmr.yaml'
    lines = p.read_text(encoding = 'utf-8').split('\n')
    assert len([l for l in lines if l.startswith('artifact:')]) == 1
    p.write_text('\n'.join('artifact: %s,%s' % (alias, uid) if l.startswith('artifact:') else l for l in lines), encoding = 'utf-8')


def no_block(folder):
    if A.block_of(pathlib.Path(folder)) is not None:
        A.block_out_by_hand(pathlib.Path(folder))


def a_twin(home, box, team):
    """A second folder of the home that opens the SAME key: a copy of the repository with a name and a UID of its own,
    and a key file that a holder of the key wrote for that UID (the key file of a copy names the repository it was
    copied from, and opens nothing under another UID)."""
    twin = box / 'r-twin'
    shutil.copytree(team, twin)
    artifact_line(twin, 'r-twin', TWIN_UID)
    A.the_key_file_names(home, twin, TWIN_UID)
    assert home.cx('repo', 'plug', str(twin), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    assert routine(home, 'r-twin', '--take_clear')['rc'] == 0      # (its list was written for the other UID: said once)
    return twin


def unprotect_answer(home, repo = 'r-team'):
    return brief(home.answer('protection', 'unprotect', repo, '--unattended'))


# ------------------------------------------------------------------------------- a note says what the lines say

@pytest.mark.parametrize('gone', ['the list', 'the key file'])
def test_a_note_of_an_unprotect_says_that_the_folder_is_sealed_only_when_the_two_lines_are_not_there(tmp_path, gone):
    home, team, people = make(tmp_path)
    unprotect(home)
    A.memory(home, 'forget')                              # as after an unprotect made before the machine kept the lines - or a hand emptied them
    assert A.memory(home) == NONE and note(home) == 'NOTE list'
    (team / (KEY_FILE if gone == 'the key file' else LIST_FILE)).unlink()      # somebody who writes the folder and holds no key
    A.write(team / PLANT, PLANTED)

    if gone == 'the list':
        a = routine(home)
        assert refused(a) and not (team / (PLANT + '.fpk')).exists() and clear_block(team) == {}, a
        (team / PLANT).unlink()                           # the holder looked: the file is not the repository's
        b = routine(home, 'r-team', '--take_clear')
    else:
        a = by_hand(home, 'r-team', '--for=t-machine')
        assert a['rc'] != 0 and '--for=<key> --take_clear' in a['tail'] and not (team / KEY_FILE).exists(), a
        named = HAND.search(a['tail'])
        assert named and named.group(2).startswith('written-back-'), 'the refusal does not name the note\'s line: %s' % a['tail'][-500:]
        (team / PLANT).unlink()
        b = by_hand(home, 'r-team', '--for=t-machine', '--take_clear')

    assert b['rc'] == 0 and b['sealed_only'] is True and clear_block(team).get('sealed_only'), b
    assert A.memory(home) == BOTH and note(home) == 'NOTE none'    # (written down again; the note has no more to say)


# ---------------------------------------------------------------------------------- written on what a key vouched for

def test_the_word_of_cmr_yaml_alone_is_not_written_down_and_a_refused_command_leaves_nothing(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    assert routine(home)['rc'] == 0 and A.memory(home) == NONE
    text = (team / '_cmr.yaml').read_text(encoding = 'utf-8')
    assert text.count('  key_file: _cmr.protected.fpk') == 1 and 'sealed_only' not in text
    (team / '_cmr.yaml').write_text(text.replace('  key_file: _cmr.protected.fpk', '  key_file: _cmr.protected.fpk\n  sealed_only: yes'),
                                    encoding = 'utf-8')    # somebody who writes the folder and holds no key
    a = routine(home)                                     # sealed-only by that word, and no list: the sealing refuses
    assert a['rc'] != 0 and A.memory(home) == NONE, 'a refused protect wrote the word of _cmr.yaml down: %s' % a['tail'][-300:]
    b = unprotect_answer(home)
    assert b['rc'] != 0 and A.memory(home) == NONE, 'a refused unprotect wrote the word of _cmr.yaml down: %s' % b['tail'][-300:]
    assert not status(home, 'r-team', '--unattended')['status'].get('remembered_sealed_only')
    (team / '_cmr.yaml').write_text(text, encoding = 'utf-8')      # ... and the file as it was
    c = routine(home)
    assert c['rc'] == 0 and c['sealed_only'] is False, 'a repository that never was sealed-only is stuck: %s' % c['tail'][-300:]
    assert unprotect_answer(home)['rc'] == 0 and routine(home)['rc'] == 0 and A.memory(home) == NONE


def test_a_sealing_that_ended_sealed_only_is_remembered_from_then_on(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    text = (team / '_cmr.yaml').read_text(encoding = 'utf-8')
    (team / '_cmr.yaml').write_text(text.replace('  key_file: _cmr.protected.fpk', '  key_file: _cmr.protected.fpk\n  sealed_only: yes'),
                                    encoding = 'utf-8')
    a = routine(home, 'r-team', '--take_clear')           # the holder's word: what the folder holds is the repository - its list is made
    assert a['rc'] == 0 and a['sealed_only'] is True and a['list_anew'] is True, a
    assert A.memory(home) == BOTH, 'a sealing that ended sealed-only was not written down'
    assert line(home, pr.KNOWN_AT + R.note_name(home))['parts'] == 3       # the pin of its key, when, its UID


def test_unprotect_writes_its_memory_down_when_the_sealed_list_opened(tmp_path):
    home, team, people = make(tmp_path)
    A.memory(home, 'forget')
    unprotect(home)
    assert A.memory(home) == BOTH                         # (the list opened with the key: before anything was written back)


# --------------------------------------------------------------------------------- the UID the folder's line keeps

def test_a_new_key_is_pinned_under_the_uid_that_the_machine_remembers_and_a_twin_keeps_opening(tmp_path):
    home, team, people = make(tmp_path)
    twin = a_twin(home, tmp_path, team)
    assert routine(home, 'r-twin')['rc'] == 0 and home.read(twin / 'demo.person' / 'p1' / '_desc.yaml') == 'READ ' + V1
    (team / KEY_FILE).unlink()                            # somebody who writes the folder and holds no key:
    artifact_line(team, 'r-team', TWIN_UID)               # the key file away, and the UID of the OTHER folder in this one
    no_block(team)
    a = by_hand(home, 'r-team', '--for=t-machine', '--take_clear')     # what the refusal of the routine names
    assert a['rc'] != 0 and 'names another UID' in a['tail'] and TEAM_UID in a['tail'] and not (team / KEY_FILE).exists(), a
    b = routine(home, 'r-twin')                           # the twin, never touched, opens as before
    said = home.read(twin / 'demo.person' / 'p1' / '_desc.yaml')      # (the reader says once that the other folder stays locked)
    assert b['rc'] == 0 and said.endswith('READ ' + V1) and 'stays locked' in said, (
        'the pin of the other folder of the same key was replaced: %s' % b['tail'][-300:])
    artifact_line(team, 'r-team', TEAM_UID)               # the line put back, as the refusal says
    c = by_hand(home, 'r-team', '--for=t-machine', '--take_clear')
    assert c['rc'] == 0 and c['sealed_only'] is True and 'stays locked' not in c['tail'], c
    assert routine(home)['rc'] == 0                       # this machine opens the new key of this folder ...
    d = routine(home, 'r-twin')                           # ... and the old one of the twin
    assert d['rc'] == 0 and home.read(twin / 'demo.person' / 'p1' / '_desc.yaml') == 'READ ' + V1, d


def test_a_uid_line_changed_while_the_new_key_is_made_moves_no_pin_of_another_folder(tmp_path):
    home, team, people = make(tmp_path)
    twin = a_twin(home, tmp_path, team)
    (team / KEY_FILE).unlink()
    no_block(team)
    # the line says the folder's own UID when the command looks at it, and the twin's a moment later: the new key is
    # made and pinned under the UID that the command asked about, and the sealing - which looks at the file itself -
    # stops and says that the line changed (nothing is sealed, or put into a list, under the other UID)
    listed = (team / LIST_FILE).read_bytes()              # (the list of before the key file was taken away)
    out = home.run(['-c', LINE_CHANGED_MEANWHILE, 'r-team', 'r-team', TWIN_UID])[1]
    assert 'MEANWHILE 1 ' in out and 'changed while this command ran' in out and TWIN_UID in out, out[-600:]
    assert TWIN_UID in (team / '_cmr.yaml').read_text(encoding = 'utf-8')     # (the line was changed while the command ran)
    assert (team / LIST_FILE).read_bytes() == listed, 'a list was written under the UID that the line named by then'
    artifact_line(team, 'r-team', TEAM_UID)               # (two folders that say one UID: the first answers a reader - the line put back)
    b = routine(home, 'r-twin')                           # the new pin went under the UID that the machine REMEMBERED
    assert b['rc'] == 0 and home.read(twin / 'demo.person' / 'p1' / '_desc.yaml').endswith('READ ' + V1), (
        'the pin of the other folder of the same key was replaced: %s' % b['tail'][-300:])
    c = by_hand(home, 'r-team', '--unattended', '--take_clear')       # the folder's own repository, with its new key: on the holder's word
    assert c['rc'] == 0 and c['sealed_only'] is True, c
    assert routine(home)['rc'] == 0


def test_the_uid_of_another_repository_in_a_folder_whose_key_file_is_gone_changes_nothing_for_that_repository(tmp_path):
    home, team, people = make(tmp_path)
    other = add_other(home, tmp_path)
    (team / KEY_FILE).unlink()
    artifact_line(team, 'r-team', OTHER_UID)
    no_block(team)
    a = by_hand(home, 'r-team', '--for=t-machine', '--take_clear')
    assert a['rc'] != 0 and 'names another UID' in a['tail'] and not (team / KEY_FILE).exists(), a
    b = routine(home, 'r-other')
    said = home.read(other / 'demo.person' / 'q1' / '_desc.yaml')     # (the reader says once that the other folder stays locked)
    assert b['rc'] == 0 and said.splitlines()[-1].startswith('READ ') and 'stays locked' in said, (b, said[-400:])


def test_another_uid_in_a_remembered_folder_is_asked_about_before_a_key_is_opened(tmp_path):
    home, team, people = make(tmp_path)
    twin = a_twin(home, tmp_path, team)
    in_the_twin = files_of(twin)
    put(team, in_the_twin)                                # the same key, ANOTHER repository by its UID line
    # What a folder is, is the home's word: while the line names another UID than the home registered the folder
    # with, nothing is done here and no key is opened - with or without the holder's word.
    for a in (routine(home), routine(home, 'r-team', '--take_clear'), unprotect_answer(home)):
        assert a['rc'] != 0 and 'another UID' in a['tail'] and 'no key is opened' in a['tail'] and AS_REGISTERED in a['tail'], a
        assert files_of(team) == in_the_twin
    st = status(home)                                     # (said with no key)
    assert st['status'].get('remembered_other_uid') is True and st['status'].get('not_as_registered') is True, st
    # The holder gives the folder to the twin (its first folder unplugged, the folder's new name taken by the home).
    # This machine remembers ANOTHER repository in the folder: asked about, as before, before a key is opened.
    given_to(home, team, 'r-twin')
    a = routine(home, 'r-twin')
    assert refused(a) and 'another UID' in a['tail'] and 'no key is opened' in a['tail'] and HAND.search(a['tail']), a
    st = status(home, 'r-twin')                           # (said with no key)
    assert st['status'].get('remembered_other_uid') is True and 'ANOTHER UID' in st['tail'], st
    assert not st['status'].get('not_as_registered'), st
    u = unprotect_answer(home, 'r-twin')
    assert u['rc'] != 0 and 'another UID' in u['tail'] and files_of(team) == in_the_twin, u
    rc, answer, out = home.answer('protection', 'protect', 'r-twin', '--unattended', '--take_clear')
    assert rc == 0 and answer.get('sealed_only') is True, out[-600:]
    assert any('ANOTHER UID' in t for t in answer.get('taken_on_word') or []) and 'on your word (--take_clear) - ANOTHER UID' in out, out[-800:]
    assert not status(home, 'r-twin')['status'].get('remembered_other_uid') and routine(home, 'r-twin')['rc'] == 0


def test_another_key_under_the_folder_s_own_uid_is_asked_about_once_its_pin_is_out(tmp_path):
    home, team, people = make(tmp_path)
    other = add_other(home, tmp_path)
    put(team, files_of(other))                            # the other repository's files and key file ...
    artifact_line(team, 'r-team', TEAM_UID)               # ... under the UID line of this folder
    A.the_key_file_names(home, team, TEAM_UID)            # ... and its key file written for this UID, by a holder of that other key
    a = routine(home)
    assert a['rc'] != 0 and 'not the one this machine kept' in a['tail'], a      # the pin: said, and nothing done
    assert line(home, TEAM_UID, 'set', '')['there']       # a hand takes the pin's line out, as that warning says
    b = routine(home)
    assert refused(b) and 'ANOTHER key' in b['tail'] and HAND.search(b['tail']), b
    st = status(home, 'r-team', '--unattended')
    assert st['status'].get('remembered_other_key') is True and not st['status'].get('remembered_other_uid'), st


def test_a_pin_of_a_third_key_under_the_remembered_uid_stays_and_is_said(tmp_path):
    home, team, people = make(tmp_path)
    third = 'f' * 64
    assert line(home, TEAM_UID, 'set', third)['there']    # a hand wrote another pin under the repository's UID
    (team / KEY_FILE).unlink()
    no_block(team)
    a = by_hand(home, 'r-team', '--for=t-machine', '--take_clear')
    assert a['rc'] == 0 and 'stays locked' in a['tail'], a
    assert line(home, TEAM_UID, 'is', third)['is'] is True, 'a pin that was neither the old one nor none was replaced'


# ------------------------------------------------------------------------------------------ what is no UID

def test_a_first_protect_of_a_repository_that_names_no_uid_does_nothing(tmp_path):
    home, team, people = make(tmp_path)
    plain = tmp_path / 'r-plain'
    A.write(plain / '_cmr.yaml', 'artifact: r-plain,%s\ncategory: %s\n' % (SOFT_UID, A.REPO_CATEGORY))
    assert home.cx('repo', 'plug', str(plain), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    assert home.cx('demo.person', 'add', 'r-plain:q1', '--meta.name=Made Up q1', '-q')[0] == 0
    artifact_line(plain, 'r-plain', 'no-uid-at-all')      # (by hand)
    a = by_hand(home, 'r-plain', '--for=t-machine')
    assert a['rc'] != 0 and 'names no UID' in a['tail'] and not (plain / KEY_FILE).exists(), a
    artifact_line(plain, 'r-plain', SOFT_UID)
    b = by_hand(home, 'r-plain', '--for=t-machine')
    assert b['rc'] == 0 and (plain / KEY_FILE).exists(), b


def test_what_is_no_uid_is_kept_under_nothing():
    key = 'k' * 43
    pins = {}
    assert pr.check_pin(pins, 'sealed-only-at-' + 'a' * 64, key) == 'other' and pins == {}
    assert pr.check_pin(pins, '', key) == 'other' and pr.check_pin(pins, TEAM_UID.upper(), key) == 'other' and pins == {}
    assert pr.check_pin(pins, TEAM_UID, key) == 'kept' and pins == {TEAM_UID: pr.pin_of(key)}
    assert pr.check_pin(pins, TEAM_UID, key) == 'same' and pr.check_pin(pins, TEAM_UID, 'j' * 43) == 'other'
    assert pr.known_uid({pr.KNOWN_AT + pr.note_name('x'): 'p@1@' + TEAM_UID}, 'x') == TEAM_UID
    assert pr.known_uid({pr.KNOWN_AT + pr.note_name('x'): 'p@1'}, 'x') == '' and pr.known_uid({pr.KNOWN_AT + pr.note_name('x'): 'p@1@nothing'}, 'x') == ''


@pytest.mark.parametrize('whose', ['its own folder', 'another folder'])
def test_the_uid_line_of_cmr_yaml_names_no_line_of_the_memory(tmp_path, whose):
    home, team, people = make(tmp_path, strict = False)
    soft = add_other(home, tmp_path, name = 'r-soft', uid = SOFT_UID, strict = False)
    assert A.memory(home) == NONE
    name = pr.KNOWN_AT + R.note_name(home, 'r-team' if whose == 'its own folder' else 'r-soft')
    artifact_line(team, 'r-team', name)                   # somebody who writes the folder and holds no key
    a = status(home, 'r-team', '--unattended')            # the key is asked for: its "pin" would be kept under that line
    assert a['rc'] != 0 and 'names no UID' in a['tail'], a
    out = home.read(people / 'p1' / '_desc.yaml')         # ... and a reader says that the folder stays locked, and opens nothing
    assert 'stays locked' in out and 'names another UID than the repository that this machine opened there' in out \
        and V1.strip() not in out, 'a reader opened a repository whose line names no UID, or said nothing: %s' % out[-400:]
    assert A.memory(home) == NONE and not line(home, name)['there'], 'a line of the memory was written through the UID line'
    artifact_line(team, 'r-team', TEAM_UID)               # the line as it was
    for repo in ('r-team', 'r-soft'):
        b = routine(home, repo)
        assert b['rc'] == 0 and b['sealed_only'] is False, (repo, b)
        assert unprotect_answer(home, repo)['rc'] == 0 and routine(home, repo)['rc'] == 0


def test_sealed_files_of_another_key_left_in_a_folder_do_not_stop_a_first_protect_and_nobody_reads_them(tmp_path):
    home, team, people = make(tmp_path)
    (team / KEY_FILE).unlink()                            # the folder is given to another repository: its key file and
    no_block(team)                                        # its block are gone, its old sealed files are still there
    assert line(home, pr.KNOWN_AT + R.note_name(home), 'set', '')['there']     # (a hand emptied the folder's line, as the refusal says)
    assert line(home, TEAM_UID, 'set', '')['there']       # (... and the pin of the old key under this UID, as the pin's warning says)
    old = {k: v for k, v in files_of(team).items() if k.endswith('.fpk')}
    assert len(old) > 1
    a = by_hand(home, 'r-team', '--for=t-machine')        # a first protect with a NEW key, not sealed-only
    assert a['rc'] == 0 and a['sealed_only'] is False and 'Traceback' not in a['tail'], a['tail'][-900:]
    assert a['status'].get('not_opening') and 'do not open with the key of this repository' in a['tail'], a
    assert {k: v for k, v in files_of(team).items() if k in old} == old, 'a sealed file of the other key was changed'
    # The new key is the one this machine opens now. The sealed list of the repository that was here before is not
    # this one's: the routine says so and does nothing until it is taken out of the folder; then what the new key
    # seals is read - what the other key sealed is not.
    A.write(people / 'p2' / 'new.md', V2)
    b = routine(home)
    assert b['rc'] != 0 and LIST_FILE in b['tail'] and not (people / 'p2' / 'new.md.fpk').exists(), b['tail'][-600:]
    (team / LIST_FILE).unlink()
    old.pop(LIST_FILE)
    c = routine(home)
    assert c['rc'] == 0 and c['sealed_only'] is False and home.read(people / 'p2' / 'new.md') == 'READ ' + V2, c['tail'][-600:]
    assert not home.read(team / 'demo.person' / 'p1' / '_desc.yaml').startswith('READ ')
    assert {k: v for k, v in files_of(team).items() if k in old} == old, 'a sealed file of the other key was changed by the routine'


# --------------------------------------------------------------------------------------------------- unprotect

def test_unprotect_asks_about_another_repository_in_a_remembered_folder_as_protect_does(tmp_path):
    home, team, people = make(tmp_path)
    other = add_other(home, tmp_path)
    theirs = files_of(other)
    put(team, theirs)                                     # the folder holds the other sealed-only repository, whole
    before = A.memory(home)
    # (somebody who writes the folder: the home did not register it as that repository - no key is opened)
    a = unprotect_answer(home)
    assert a['rc'] != 0 and AS_REGISTERED in a['tail'] and 'no key is opened' in a['tail'], a
    assert files_of(team) == theirs and A.memory(home) == before, a
    b = routine(home)
    assert b['rc'] != 0 and AS_REGISTERED in b['tail'] and files_of(team) == theirs and A.memory(home) == before, b
    # the holder moved it here: this machine remembers ANOTHER repository in the folder, and asks as protect does
    given_to(home, team, 'r-other')
    a = unprotect_answer(home, 'r-other')
    assert a['rc'] != 0 and 'ANOTHER sealed-only repository' in a['tail'] and 'cx protection protect r-other' in a['tail'], a
    assert HAND.search(a['tail']) and files_of(team) == theirs and A.memory(home) == before, a
    b = routine(home, 'r-other')
    assert refused(b) and files_of(team) == theirs, b


@pytest.mark.parametrize('out', ['the word', 'the block'])
@pytest.mark.parametrize('remembers', [True, False])
def test_unprotect_writes_nothing_back_beside_a_list_that_says_written_back(tmp_path, out, remembers):
    home, team, people = make(tmp_path)
    desc, sealed, listf = people / 'p1' / '_desc.yaml', people / 'p1' / '_desc.yaml.fpk', team / LIST_FILE
    old = sealed.read_bytes()                             # the first text, sealed (to copy needs no key)
    unprotect(home)
    open_list = listf.read_bytes()                        # the list of that round trip: "written back in clear"
    A.write(desc, V2)
    assert routine(home)['rc'] == 0 and home.read(desc) == 'READ ' + V2
    # ---- later, somebody who writes the folder and holds no key
    if out == 'the word':
        R.word_out_by_hand(team)
    else:
        A.block_out_by_hand(team)
    listf.write_bytes(open_list)
    R.no_number(home)                                     # (on a machine that keeps no number of the list: one that does refuses this older list first - test_protected_list_number.py)
    sealed.write_bytes(old)
    if not remembers:
        A.memory(home, 'forget')
        note(home, forget = True)
    before = files_of(team)
    a = unprotect_answer(home)
    assert a['rc'] != 0 and files_of(team) == before and not desc.exists(), 'an older sealed file was written back in clear: %s' % a['tail'][-300:]
    assert 'vouches for none of them' in a['tail'] and 'cx protection protect r-team' in a['tail'], a


# ---------------------------------------------------------------------------------- the memory that cannot be read

@pytest.mark.parametrize('holds', ['null', '[]', '"text"'])
def test_a_data_file_of_the_memory_that_holds_no_dictionary_cannot_be_read(tmp_path, holds):
    home, team, people = make(tmp_path)
    data = pathlib.Path(A.pins_path(home)) / 'data.json'
    good = data.read_bytes()
    data.write_text(holds, encoding = 'utf-8')
    assert A.memory(home)['read'] is False
    a = routine(home)
    assert a['rc'] != 0 and 'cannot be read' in a['tail'], a
    assert unprotect_answer(home)['rc'] != 0 and status(home)['status'].get('memory_not_read') is True
    data.write_bytes(good)
    assert routine(home)['rc'] == 0 and A.memory(home) == BOTH


def test_a_memory_whose_data_file_is_gone_remembers_nothing_and_the_folder_says_what_it_is(tmp_path):
    home, team, people = make(tmp_path)
    (pathlib.Path(A.pins_path(home)) / 'data.json').unlink()
    assert A.memory(home) == NONE                         # (not told from a machine that never kept one)
    a = routine(home)
    assert a['rc'] == 0 and a['sealed_only'] is True and A.memory(home) == BOTH, a


def test_when_the_memory_cannot_be_written_nothing_is_done_in_the_folder(tmp_path):
    home, team, people = make(tmp_path)
    data = pathlib.Path(A.pins_path(home)) / 'data.json'
    A.memory(home, 'forget')
    before = files_of(team)
    os.chmod(data, stat.S_IREAD)
    try:
        a, u = routine(home), unprotect_answer(home)
        taken = A.memory(home) != NONE                    # (an account that writes a read-only file: nothing to say then)
        same = files_of(team) == before
    finally:
        os.chmod(data, stat.S_IREAD | stat.S_IWRITE)
    if not taken:
        assert a['rc'] != 0 and u['rc'] != 0 and same, (a['tail'][-300:], u['tail'][-300:])
        assert 'could not write down' in a['tail'] and 'could not write down' in u['tail']
    assert routine(home)['rc'] == 0 and A.memory(home) == BOTH


def test_a_memory_that_cannot_be_read_after_the_key_was_opened_stops_protect(tmp_path):
    home, team, people = make(tmp_path)
    out = home.run(['-c', SECOND_READ, 'r-team'])[1]
    assert 'SECOND ' in out, out[-400:]
    rc, calls, said = out[out.index('SECOND ') + 7:].split()[:3]
    assert int(rc) > 0 and int(calls) == 2 and said == 'True', out[-300:]


# -------------------------------------------------------------------------------------------- what a hand does

def test_the_line_to_empty_is_named_as_a_command_that_works_when_it_is_copied(tmp_path):
    home, team, people = make(tmp_path)
    soft = add_other(home, tmp_path, name = 'r-soft', uid = SOFT_UID, strict = False)
    line_of_the_folder = pr.KNOWN_AT + R.note_name(home)
    theirs = files_of(soft)                               # the owner gives the folder to a repository that is NOT to be sealed-only:
    put(team, theirs)
    given_to(home, team, 'r-soft')                        # (its first folder unplugged, the folder's new name taken by the home)
    st = status(home, 'r-soft')
    assert line_of_the_folder in st['tail'], 'status does not name the line of this folder: %s' % st['tail'][-600:]
    a = routine(home, 'r-soft')
    u = unprotect_answer(home, 'r-soft')
    assert a['rc'] != 0 and u['rc'] != 0, (a, u)
    for said in (a, u):
        named = HAND.search(said['tail'])
        assert named and named.group(2) == line_of_the_folder, said['tail'][-600:]
        assert named.group(3) == ' ', 'the command is the last word of the sentence: a "!" would be copied with it'
    named = HAND.search(a['tail'])
    assert home.cx('config', 'set', named.group(1), '--meta.%s=' % named.group(2))[0] == 0     # as printed
    assert A.memory(home) == {'read': True, 'key': 1, 'at': 0}
    b = routine(home, 'r-soft')
    assert b['rc'] == 0 and b['sealed_only'] is False, 'the folder is still remembered after its line was emptied: %s' % b['tail'][-300:]
    assert unprotect_answer(home, 'r-soft')['rc'] == 0 and routine(home, 'r-soft')['rc'] == 0


def test_protect_says_what_take_clear_was_taken_for(tmp_path):
    home, team, people = make(tmp_path)
    other = add_other(home, tmp_path)
    theirs = files_of(other)
    (team / LIST_FILE).unlink()                           # somebody who writes the folder: the list away
    a = routine(home)
    assert refused(a) and 'ANOTHER key' not in a['tail'] and 'ANOTHER UID' not in a['tail'], a
    assert HAND.search(a['tail']), 'the refusal for a lost list does not name the line a hand empties: %s' % a['tail'][-500:]
    rc, answer, out = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert rc == 0 and answer.get('taken_on_word') and 'no sealed list was in the folder' in answer['taken_on_word'][0], out[-600:]
    assert 'on your word (--take_clear) - no sealed list was in the folder' in out
    (team / LIST_FILE).unlink()
    put(team, theirs)                                     # ... then the other repository, whole, before the holder says the word again
    # (the word is not taken while the line names another UID than the home registered the folder with)
    t = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    assert t['rc'] != 0 and AS_REGISTERED in t['tail'] and files_of(team) == theirs, t
    given_to(home, team, 'r-other')                       # the holder looked: this folder IS that repository now
    rc, answer, out = home.answer('protection', 'protect', 'r-other', '--unattended', '--take_clear')
    assert rc == 0 and answer.get('sealed_only') is True, out[-600:]
    took = ' | '.join(answer.get('taken_on_word') or [])
    assert 'ANOTHER key' in took and 'ANOTHER UID' in took, 'the word was taken for another repository and nothing says so: %s' % out[-800:]
    rc, answer, out = home.answer('protection', 'protect', 'r-other', '--unattended')
    assert rc == 0 and answer.get('taken_on_word') == [], out[-400:]


def test_status_warns_when_the_whole_block_is_gone_and_not_after_the_machines_own_unprotect(tmp_path):
    home, team, people = make(tmp_path)
    A.block_out_by_hand(team)                             # somebody who writes the folder and holds no key
    st = status(home)
    assert st['status'].get('remembered_sealed_only') is True and 'does not say so' in st['tail'], st
    assert routine(home)['rc'] == 0 and 'does not say so' not in status(home)['tail']
    unprotect(home)                                       # the holder's own round trip: nothing to warn of
    st = status(home)
    assert st['status'].get('remembered_sealed_only') is True and st['status'].get('written_back_here') is True, st
    assert 'does not say so' not in st['tail'], st
