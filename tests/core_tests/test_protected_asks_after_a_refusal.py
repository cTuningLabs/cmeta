"""
A sealed-only repository: what a command that was REFUSED leaves behind, an unprotect that has no sealed list to go
by, and what a refusal tells a hand to do.

- `unprotect` writes nothing of a sealed-only repository back when its sealed list is not there - with sealed files
  in the folder or with none (somebody who writes the folder and holds no key took the list AND every sealed file
  out, and put clear files of their own in their place): no list "written back" is made for what waits there in
  clear, no note is kept, and the protect that follows asks. The same when the word `sealed_only` alone was written
  into the block of a repository that never was sealed-only: nothing is written back on that word, and nothing of
  it is remembered.
- the note of an unprotect counts for ONE protect, however that protect ends - a refusal that comes before any key
  is opened included (another UID in the line `artifact:` of _cmr.yaml, a line that names none, a key file taken
  away, a block written back by hand beside it): what stopped it taken away again, the same command goes no
  further than the first.
- the command that a refusal prints for a hand names every line of this machine's memory of the folder (its line
  for the folder AND its note), works as printed, and is not printed where there is no such line (the remembered
  key alone refuses).
- what passes for a UID: 16 hex digits and nothing after them; a folder's line of the machine's memory is
  '<pin>@<when>@<UID>' or empty - with any other, what the machine remembers of THAT folder cannot be read: protect
  and unprotect do nothing there and name the line, the hand's command empties it; the other folders of the
  machine go on.
- `unprotect` asks first when the key file in a remembered folder opens ANOTHER key than the remembered one (under
  the folder's own UID too), and when a note alone says that the folder holds a sealed-only repository.

Made-up names, a throwaway key of a made-up machine. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import pathlib
import re
import shlex
import shutil

import pytest

from cmeta import protected as pr


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = _load('protected_again_helpers_3', 'test_protected_again_only_by_a_holder.py')
R = _load('protected_again_replayed_3', 'test_protected_again_replayed_list.py')
M = _load('protected_machine_remembers_3', 'test_protected_machine_remembers.py')
V = _load('protected_memory_vouched_3', 'test_protected_memory_vouched_for.py')

make, note, routine, clear_block = R.make, R.note, R.routine, R.clear_block
files_of, put, refused, unprotect, status, by_hand, add_other = (
    M.files_of, M.put, M.refused, M.unprotect, M.status, M.by_hand, M.add_other)
line, artifact_line, no_block, unprotect_answer = V.line, V.artifact_line, V.no_block, V.unprotect_answer
V1, PLANTED = A.V1, A.PLANTED
TEAM_UID, SOFT_UID = R.TEAM_UID, V.SOFT_UID
PLANT, KEY_FILE, LIST_FILE = M.PLANT, M.KEY_FILE, M.LIST_FILE
BOTH, NONE = M.BOTH, M.NONE
FRESH_UID = '7b8c9d0e1f2a3b4c'

# the command that a refusal prints for a hand, as the error of the answer says it
COMMAND = re.compile(r'cx config set (.*?) \((?:then protect again|then again)')


def asked(home, *words):
    """One command: its exit code, the error of its answer, everything it said."""
    rc, a, out = home.answer(*words)
    return {'rc': rc, 'error': str(a.get('error') or ''), 'tail': out[-2400:], 'sealed_only': a.get('sealed_only')}


def hand_of(error):
    """(the words of the printed command as a shell gives them, the kinds of the lines it names) - (None, []) when
    the refusal prints none."""
    m = COMMAND.search(error or '')
    if not m:
        return None, []
    words = shlex.split('cx config set ' + m.group(1))
    return words, sorted(re.sub(r'[0-9a-f]{64}=?$', '', w[len('--meta.'):]) for w in words if w.startswith('--meta.'))


def sealed_files(folder):
    """The sealed files of the artifacts of a folder (not the key file, not the list): {relative name: bytes}."""
    return {k: v for k, v in files_of(folder).items() if k.endswith('.fpk') and k not in (KEY_FILE, LIST_FILE)}


def word_in(folder):
    """What somebody who writes the folder does with an editor: the word sealed_only INTO the block."""
    p = pathlib.Path(folder) / '_cmr.yaml'
    text = p.read_text(encoding = 'utf-8')
    assert text.count('  key_file: _cmr.protected.fpk') == 1 and 'sealed_only' not in text
    p.write_text(text.replace('  key_file: _cmr.protected.fpk', '  key_file: _cmr.protected.fpk\n  sealed_only: yes'), encoding = 'utf-8')


# ------------------------------------------------------------------- unprotect, and no sealed list to go by

@pytest.mark.parametrize('remembers', [True, False])
@pytest.mark.parametrize('sealed', ['the sealed files there', 'the sealed files out, clear ones in their place'])
def test_unprotect_writes_nothing_back_when_a_sealed_only_repository_has_no_list(tmp_path, sealed, remembers):
    home, team, people = make(tmp_path)
    desc = people / 'p1' / '_desc.yaml'
    if not remembers:
        A.memory(home, 'forget')                          # as on a machine that never sealed it or wrote it back
    # ---- somebody who writes the folder and holds no key, ONE visit, before the holder's routine round trip
    (team / LIST_FILE).unlink()
    if sealed != 'the sealed files there':
        for rel in sealed_files(team):
            (team / rel).unlink()
        A.write(desc, PLANTED)                            # a text of their own in the place of the first one
        A.write(team / PLANT, PLANTED)
    before = files_of(team)
    # ---- the holder's round trip: unprotect, a program, protect
    u = unprotect_answer(home)
    assert u['rc'] != 0 and 'protect first' in u['tail'], 'unprotect went on with no sealed list: %s' % u['tail'][-400:]
    assert files_of(team) == before, 'a refused unprotect wrote into the folder'
    assert note(home) == 'NOTE none' and A.memory(home) == (BOTH if remembers else NONE)
    a = routine(home)
    assert refused(a) and files_of(team) == before, a
    # (where this machine remembers the folder, the refusal also names the line for the hand of an owner who gave
    # the folder to another repository)
    assert bool(V.HAND.search(a['tail'])) == remembers, a['tail'][-600:]
    assert PLANTED.strip() not in home.read(desc) and PLANTED.strip() not in home.read(team / PLANT), 'what was put there is read as the repository\'s'
    assert A.memory(home) == (BOTH if remembers else NONE) and clear_block(team).get('sealed_only')


def test_the_word_written_into_a_block_and_the_sealed_files_taken_away(tmp_path):
    home, team, people = make(tmp_path, strict = False)   # a repository that never was sealed-only
    assert routine(home)['rc'] == 0 and A.memory(home) == NONE
    kept = sealed_files(team)
    assert len(kept) > 1
    word_in(team)                                         # somebody who writes the folder and holds no key
    for rel in kept:
        (team / rel).unlink()                             # ... keeps the sealed files, and takes them out of the folder
    u = unprotect_answer(home)
    assert u['rc'] != 0 and not (team / LIST_FILE).exists(), 'a list was written on the word of _cmr.yaml alone: %s' % u['tail'][-400:]
    assert A.memory(home) == NONE and note(home) == 'NOTE none'
    for rel, data in kept.items():                        # the sealed files put back
        (team / rel).write_bytes(data)
    a = routine(home)                                     # sealed-only by that word, and no list: nothing is done
    assert a['rc'] != 0 and A.memory(home) == NONE and note(home) == 'NOTE none', a
    R.word_out_by_hand(team)                              # the word out again: the repository is what it was
    A.write(people / 'p2' / 'imported.md', 'written by a program that writes plain files\n')
    b = routine(home)
    assert b['rc'] == 0 and b['sealed_only'] is False and (people / 'p2' / 'imported.md.fpk').exists(), b
    assert unprotect_answer(home)['rc'] == 0 and routine(home)['rc'] == 0
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + V1 and A.memory(home) == NONE and note(home) == 'NOTE none'


# --------------------------------------------------------------- a protect refused before any key is opened

@pytest.mark.parametrize('how', ['another UID', 'no key file and a line that names no UID', 'a block by hand and no key file'])
def test_a_protect_refused_before_any_key_is_opened_uses_the_note_up(tmp_path, how):
    home, team, people = make(tmp_path)
    cmr = team / '_cmr.yaml'
    as_protected = cmr.read_text(encoding = 'utf-8')
    unprotect(home)                                       # the holder's round trip begins: a note of this unprotect is there
    assert note(home) == 'NOTE list'
    first = status(home)['status']
    assert first.get('written_back_here') is True and not first.get('note_used_up'), first
    in_the_window, key_file = cmr.read_text(encoding = 'utf-8'), (team / KEY_FILE).read_bytes()
    # ---- somebody who writes the folder and holds no key
    if how == 'another UID':
        artifact_line(team, 'r-team', FRESH_UID)
    elif how == 'no key file and a line that names no UID':
        (team / KEY_FILE).unlink()
        artifact_line(team, 'r-team', 'no-uid-at-all')
    else:
        (team / KEY_FILE).unlink()
        cmr.write_text(as_protected, encoding = 'utf-8')
    a = routine(home)
    assert a['rc'] != 0 and (team / KEY_FILE).exists() == (how == 'another UID'), a
    assert note(home) == 'NOTE no list', 'a protect that was refused before any key was opened left the note as it was (%s)' % how
    then = status(home)['status']                         # ... and status says so: the next protect asks
    assert then.get('written_back_here') is True and then.get('note_used_up') is True, then
    if how != 'another UID':
        b = by_hand(home, 'r-team', '--for=t-machine')    # no new key without the holder's word either
        assert b['rc'] != 0 and not (team / KEY_FILE).exists(), b
    # ---- ... takes away what stopped it, and plants a file
    cmr.write_text(in_the_window, encoding = 'utf-8')
    (team / KEY_FILE).write_bytes(key_file)
    A.write(team / PLANT, PLANTED)
    c = routine(home)
    assert refused(c) and not (team / (PLANT + '.fpk')).exists() and clear_block(team) == {}, (
        'after a refusal inside the round trip, and what stopped it taken away, the same command went on', how, c)
    (team / PLANT).unlink()                               # the holder looked: the file is not the repository's
    d = routine(home, 'r-team', '--take_clear')
    assert d['rc'] == 0 and d['sealed_only'] is True and note(home) == 'NOTE none' and A.memory(home) == BOTH, d
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + V1


# ------------------------------------------------------------------ the command that a refusal prints for a hand

def test_the_printed_command_names_the_folders_line_and_the_note_and_works_as_printed(tmp_path):
    home, team, people = make(tmp_path)
    soft = add_other(home, tmp_path, name = 'r-soft', uid = SOFT_UID, strict = False)
    unprotect(home)                                       # inside a round trip: the folder's line AND a note are there
    put(team, files_of(soft))                             # the OWNER gives the folder to a repository that is not to be sealed-only:
    artifact_line(team, 'r-team', SOFT_UID)               # (the name as the home knows it)
    M.given_to(home, team, 'r-soft')                      # its first folder unplugged, the folder's new UID taken by the home
    a = asked(home, 'protection', 'protect', 'r-team', '--unattended')
    words, kinds = hand_of(a['error'])
    assert a['rc'] != 0 and words, a
    assert kinds == ['sealed-only-at-', 'written-back-'], 'the printed command does not name both lines of the folder: %s' % kinds
    assert home.cx(*words[1:])[0] == 0, 'the printed command does not run as printed'
    assert note(home) == 'NOTE none' and not line(home, pr.KNOWN_AT + R.note_name(home))['there']
    b = routine(home)
    assert b['rc'] == 0 and b['sealed_only'] is False, 'the printed command was run as printed, and protect is refused still: %s' % b['tail'][-500:]
    assert unprotect_answer(home)['rc'] == 0 and routine(home)['rc'] == 0


def test_no_command_is_printed_where_the_remembered_key_alone_refuses(tmp_path):
    home, team, people = make(tmp_path)
    assert home.cx('repo', 'unplug', 'r-team', '-q')[0] == 0
    here = tmp_path / 'elsewhere' / 'r-team'              # the owner moved the folder: another folder for this machine,
    here.parent.mkdir()                                   # the key of its repository is remembered still
    shutil.move(str(team), str(here))
    assert home.cx('repo', 'plug', str(here), '-q')[0] == 0
    R.word_out_by_hand(here)                              # somebody who writes the folder and holds no key
    before = files_of(here)
    u = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    assert u['rc'] != 0 and 'sealed-only' in u['error'] and files_of(here) == before, u
    assert 'cx config set' not in u['error'], 'a command for a hand that names no line: %s' % u['error'][-300:]
    a = routine(home)                                     # protect puts the word back (the key is remembered)
    assert a['rc'] == 0 and a['sealed_only'] is True and clear_block(here).get('sealed_only'), a


# ------------------------------------------------------------- what is a UID, and what is a line of a folder

def test_what_passes_for_a_uid_is_16_hex_digits_and_nothing_after_them():
    key = 'k' * 43
    for good in (TEAM_UID, '0' * 16):
        pins = {}
        assert pr.UID.match(good) and pr.check_pin(pins, good, key) == 'kept' and good in pins
    for odd in (TEAM_UID + '\n', TEAM_UID.upper(), TEAM_UID + '0', TEAM_UID[:-1], '', 'sealed-only-at-' + 'a' * 64):
        pins = {}
        assert not pr.UID.match(odd), repr(odd)
        assert pr.check_pin(pins, odd, key) == 'other' and not pins, 'what is no UID is kept under: %r' % odd
        # (nothing is asked of the home for what is no UID: no line of a folder with it, no pin under it)
        assert pr.keep_known(None, {}, 'x', 'a' * 64, odd) is False and pr.take_new_pin(None, odd, key, 'a' * 64) is False
    name = pr.KNOWN_AT + pr.note_name('x')
    assert pr.known_uid({name: 'a' * 64 + '@1@' + TEAM_UID}, 'x') == TEAM_UID
    assert pr.known_uid({name: 'a' * 64 + '@1@' + TEAM_UID + '\n'}, 'x') == ''


def test_the_error_says_that_the_line_names_no_uid(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    artifact_line(team, 'r-team', 'no-uid-at-all')        # somebody who writes the folder and holds no key
    for words in (('status', 'r-team', '--unattended'), ('protect', 'r-team', '--unattended'), ('unprotect', 'r-team', '--unattended')):
        a = asked(home, 'protection', *words)
        assert a['rc'] != 0 and 'names no UID' in a['error'], (words[0], a['error'][-300:])
    artifact_line(team, 'r-team', TEAM_UID)               # the line as it was
    assert routine(home)['rc'] == 0 and home.read(people / 'p1' / '_desc.yaml') == 'READ ' + V1


def test_a_line_of_a_folder_is_as_the_engine_writes_it_or_empty():
    pin = 'a' * 64
    assert pr.AT_LINE.match('%s@1766500000@%s' % (pin, TEAM_UID))
    for odd in ('%s@1766500000' % pin, '%s@1766500000@' % pin, '%s@1766500000@%s\n' % (pin, TEAM_UID), '%s@@%s' % (pin, TEAM_UID),
                '%s@1766500000@%s@more' % (pin, TEAM_UID), 'yes', '%s@1766500000@%s' % (pin[:-1], TEAM_UID)):
        assert not pr.AT_LINE.match(odd), repr(odd)
    here, there = pr.KNOWN_AT + '1' * 64, pr.KNOWN_AT + '2' * 64
    assert pr.odd_lines({here: '%s@1@%s' % (pin, TEAM_UID), there: '', 'another-line': 'whatever', TEAM_UID: pin}) == []
    assert pr.odd_lines({here: '%s@1' % pin, there: 'yes'}) == [here, there]
    mine = pr.KNOWN_AT + pr.note_name('x')                # (a command about one folder looks at the line of that folder alone)
    assert pr.odd_lines({mine: 'yes', there: 'yes'}, 'x') == [mine] and pr.odd_lines({mine: '%s@1@%s' % (pin, TEAM_UID), there: 'yes'}, 'x') == []


def test_a_folders_line_that_is_not_as_the_engine_writes_it_stops_protect_and_unprotect_until_a_hand_empties_it(tmp_path):
    home, team, people = make(tmp_path)
    add_other(home, tmp_path)                             # another sealed-only repository of the machine, with a line of its own
    name = pr.KNOWN_AT + R.note_name(home)
    assert line(home, name, 'no-uid')['parts'] == 3 and A.memory(home)['read'] is False     # a hand cut the line (its UID)
    before = files_of(team)
    a = asked(home, 'protection', 'protect', 'r-team', '--unattended')
    assert a['rc'] != 0 and 'cannot be read' in a['error'] and name in a['error'], a
    u = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    assert u['rc'] != 0 and 'cannot be read' in u['error'] and name in u['error'], u
    assert status(home)['status'].get('memory_not_read') is True and files_of(team) == before
    # ... in THAT folder: the commands of another folder read no line but their own
    assert not status(home, 'r-other')['status'].get('memory_not_read')
    c = routine(home, 'r-other')
    assert c['rc'] == 0 and c['sealed_only'] is True and unprotect_answer(home, 'r-other')['rc'] == 0 and routine(home, 'r-other')['rc'] == 0, c
    words, kinds = hand_of(a['error'])
    assert words and kinds == ['sealed-only-at-'], a['error'][-500:]
    assert home.cx(*words[1:])[0] == 0 and A.memory(home)['read'] is True and not line(home, name)['there']
    b = routine(home)                                     # the key is remembered: sealed-only as it was, the line written anew
    assert b['rc'] == 0 and b['sealed_only'] is True and line(home, name)['parts'] == 3, b
    assert A.memory(home) == {'read': True, 'key': 2, 'at': 2}                # (the two repositories of this machine, as before)
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + V1


# --------------------------------------------------------------------------------------- unprotect asks first

def test_unprotect_asks_when_the_key_file_opens_another_key_under_the_folders_own_uid(tmp_path):
    home, team, people = make(tmp_path)
    soft = add_other(home, tmp_path, name = 'r-soft', uid = SOFT_UID, strict = False)
    put(team, files_of(soft))                             # another repository in the folder, whole ...
    artifact_line(team, 'r-team', TEAM_UID)               # ... under the UID that the folder had
    A.the_key_file_names(home, team, TEAM_UID)            # ... with its key file written for that UID, by a holder of that other key
    assert unprotect_answer(home)['rc'] != 0              # (the pin that this machine keeps under that UID refuses its key)
    assert line(home, TEAM_UID, 'set', '')['there']       # a hand took the pin's line out
    before = files_of(team)
    u = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    assert u['rc'] != 0 and 'opens another key' in u['error'], 'unprotect did not ask about ANOTHER key in a remembered folder: %s' % u['error'][-400:]
    assert {k: v for k, v in files_of(team).items() if k.endswith('.fpk')} == {k: v for k, v in before.items() if k.endswith('.fpk')}
    assert refused(routine(home))


def test_unprotect_asks_on_a_note_alone(tmp_path):
    home, team, people = make(tmp_path)
    unprotect(home)
    A.memory(home, 'forget')                              # a hand emptied the two lines: the note alone is left
    assert A.memory(home) == NONE and note(home) == 'NOTE list'
    (team / LIST_FILE).unlink()                           # somebody who writes the folder and holds no key
    u = asked(home, 'protection', 'unprotect', 'r-team', '--unattended')
    assert u['rc'] != 0 and 'cx protection protect r-team' in u['error'], 'a note alone asked nothing of unprotect: %s' % u['tail'][-400:]
    assert hand_of(u['error'])[1] == ['written-back-'], u['error'][-400:]
    assert note(home) == 'NOTE list' and not (team / LIST_FILE).exists()


# ------------------------------------------------------------------ what a refusal and `status` say, word for word

# protect, in one process, on a machine whose memory takes no write of the note (the config artifact of the pins):
# the note cannot be turned into one that names no list
NOTE_STAYS = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
real, tried = pr.keep_machine_note, []


def not_kept(cm_, name, mark):
    tried.append(mark)
    return False if mark == pr.NOTE_NO_LIST else real(cm_, name, mark)


pr.keep_machine_note = not_kept
r = cm.access({'category': 'protection', 'command': 'protect', 'arg1': sys.argv[1], 'unattended': True, 'con': False})
sys.stdout.write('STAYS %d %d %s' % (r.get('return', -1), tried.count(pr.NOTE_NO_LIST), 'could not be changed' in str(r.get('error') or '')))
'''


def raw_memory(home):
    """The lines of the machine's memory as its file holds them (the engine reads none of them while one is damaged)."""
    return json.loads((pathlib.Path(A.pins_path(home)) / 'data.json').read_text(encoding = 'utf-8'))


def test_protect_prints_no_command_either_where_the_remembered_key_alone_refuses(tmp_path):
    home, team, people = make(tmp_path)
    assert home.cx('repo', 'unplug', 'r-team', '-q')[0] == 0
    here = tmp_path / 'elsewhere' / 'r-team'              # the owner moved the folder: the key is remembered, the folder is not
    here.parent.mkdir()
    shutil.move(str(team), str(here))
    assert home.cx('repo', 'plug', str(here), '-q')[0] == 0
    (here / LIST_FILE).unlink()                           # somebody who writes the folder and holds no key
    before = files_of(here)
    a = asked(home, 'protection', 'protect', 'r-team', '--unattended')
    assert a['rc'] != 0 and '--take_clear' in a['error'] and files_of(here) == before, a
    assert 'cx config set' not in a['error'], 'a command for a hand that names no line: %s' % a['error'][-300:]


def test_status_names_the_line_that_cannot_be_read(tmp_path):
    home, team, people = make(tmp_path)
    name = pr.KNOWN_AT + R.note_name(home)
    assert line(home, name, 'no-uid')['parts'] == 3       # a hand cut the line (its UID)
    rc, a, out = home.answer('protection', 'status', 'r-team')
    assert (a.get('status') or {}).get('memory_not_read') is True, out[-600:]
    assert name in out, 'status says that the memory cannot be read and does not name the line: %s' % out[-600:]


def test_status_prints_the_sentence_of_a_note_that_is_used_up_and_not_the_one_of_before(tmp_path):
    home, team, people = make(tmp_path)
    unprotect(home)                                       # a round trip begins
    first = home.answer('protection', 'status', 'r-team')[2]
    assert 'asks nothing' in first and 'note used up' not in first, first[-600:]
    artifact_line(team, 'r-team', FRESH_UID)              # somebody who writes the folder and holds no key
    assert routine(home)['rc'] != 0
    artifact_line(team, 'r-team', TEAM_UID)
    then = home.answer('protection', 'status', 'r-team')[2]
    assert 'note used up' in then and '--take_clear' in then, then[-600:]
    assert 'asks nothing' not in then, 'status says of a note that a refused protect used up that the next protect asks nothing'


def test_with_two_damaged_lines_each_folder_names_its_own_and_its_command_empties_no_other(tmp_path):
    home, team, people = make(tmp_path)
    add_other(home, tmp_path)                             # another sealed-only repository of the machine
    mine, theirs = pr.KNOWN_AT + R.note_name(home), pr.KNOWN_AT + R.note_name(home, 'r-other')
    line(home, mine, 'set', 'a word')                     # a hand wrote into both lines
    line(home, theirs, 'set', 'another word')
    assert raw_memory(home)[mine] == 'a word' and raw_memory(home)[theirs] == 'another word'
    commands = {}
    for repo, own, other in (('r-team', mine, theirs), ('r-other', theirs, mine)):
        for command in ('protect', 'unprotect'):
            a = asked(home, 'protection', command, repo, '--unattended')
            assert a['rc'] != 0 and own in a['error'], (repo, command, a['error'][-400:])
            assert other not in a['error'], 'the refusal of one folder names the line of ANOTHER (%s %s)' % (command, repo)
            commands[repo, command] = hand_of(a['error'])
        out = home.answer('protection', 'status', repo)[2]
        assert own in out and other not in out, (repo, out[-600:])
    words, kinds = commands['r-team', 'protect']
    assert words and kinds == ['sealed-only-at-'] and sum(1 for w in words if w.startswith('--meta.')) == 1, words
    assert home.cx(*words[1:])[0] == 0
    after = raw_memory(home)
    assert not after.get(mine) and after.get(theirs) == 'another word', 'the command of one folder emptied the line of another'
    assert routine(home)['rc'] == 0                       # this folder goes on (the key is remembered: sealed-only as it was)
    assert routine(home, 'r-other')['rc'] != 0            # ... the other one is stopped until a hand empties ITS line


def test_a_note_that_cannot_be_turned_into_one_that_names_no_list_stops_protect(tmp_path):
    home, team, people = make(tmp_path)
    unprotect(home)                                       # a round trip begins: the note names the list of this folder
    A.write(team / PLANT, PLANTED)
    before = files_of(team)
    out = home.run(['-c', NOTE_STAYS, 'r-team'])[1]
    assert 'STAYS ' in out, out[-400:]
    rc, tried, said = out[out.index('STAYS ') + 6:].split()[:3]
    assert int(rc) > 0 and int(tried) == 1 and said == 'True', 'the note could not be used up, and protect went on: %s' % out[-300:]
    assert files_of(team) == before and note(home) == 'NOTE list'
