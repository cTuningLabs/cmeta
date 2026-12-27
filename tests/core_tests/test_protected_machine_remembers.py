"""
What a machine remembers for good of a sealed-only repository, and what `cx protection protect` does with it.

A machine that sealed a sealed-only repository, or wrote it back in clear (`cx protection unprotect`), writes two
lines beside the keys' pins, in its own cMeta home: that the repository of that KEY is sealed-only, and that its
FOLDER holds one (with the pin of its key). Somebody who writes the repository's folder writes neither. From then on
a `protect` on that machine ends sealed-only or does nothing - for that key, wherever its files are, and in that
folder, whatever key is there:

- the folder's own sealed files of before put back (the routine passes), then the clear files without block and
  list, and a file planted: nothing is done until the holder says --take_clear, and it is sealed-only then;
- ANOTHER sealed-only repository's files put into the folder: asked about first (by the UID line it brings, before
  a key is opened); what the holder takes there is sealed-only and remembered for the folder;
- the files of a written-back repository in another folder, or the repository moved and plugged elsewhere: the key
  is remembered;
- a second folder of the same key put into the first: asked about by its UID line; what the holder takes there
  takes the note of the unprotect, not the word;
- no key file in a remembered folder: no new key without the word; a new key made on the word is the one this
  machine keeps from then on;
- what the machine remembers is there and cannot be read: protect and unprotect do nothing, status says so;
- a remembered repository whose block lost the word: unprotect writes nothing back;
- a folder given to another repository: the line is taken out by hand, as the refusal says, and nothing else is;
- a repository that never was sealed-only is not remembered, and behaves as before.

A machine that never sealed the repository or wrote it back remembers nothing of it: there the folder alone has to
say what the repository is (test_protected_again_only_by_a_holder.py, test_protected_again_replayed_list.py).

Made-up names, a throwaway key of a made-up machine. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import os
import pathlib
import re
import shutil

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = _load('protected_again_helpers', 'test_protected_again_only_by_a_holder.py')
R = _load('protected_again_replayed', 'test_protected_again_replayed_list.py')

make, brief, note, routine, clear_block = R.make, R.brief, R.note, R.routine, R.clear_block
V1, PLANTED = A.V1, A.PLANTED
OTHER_UID, NEW_UID = '5f607182930a1b2c', '60718293a4b5c6d7'
PLANT = 'demo.person/p2/planted.md'
KEY_FILE, LIST_FILE = '_cmr.protected.fpk', '_cmr.sealed.fpk'
BOTH = {'read': True, 'key': 1, 'at': 1}
NONE = {'read': True, 'key': 0, 'at': 0}


def files_of(folder):
    """Every file of a folder, as somebody who reads it copies it (to copy needs no key)."""
    folder = pathlib.Path(folder)
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob('*')) if p.is_file()}


def put(folder, files):
    """The folder holds exactly these files (the folder itself stays where the home plugged it)."""
    folder = pathlib.Path(folder)
    for p in sorted(folder.rglob('*'), reverse = True):
        if p.is_file():
            p.unlink()
        elif p.is_dir():
            try:
                p.rmdir()
            except OSError:
                pass
    for rel, data in files.items():
        q = folder / rel
        q.parent.mkdir(parents = True, exist_ok = True)
        q.write_bytes(data)


def with_a_planted_file(files, key_file = True):
    """What somebody who holds no key puts into a folder: its clear files, no sealed list, and a file of their own."""
    back = {k: v for k, v in files.items() if k != LIST_FILE and (key_file or k != KEY_FILE)}
    back[PLANT] = PLANTED.encode('utf-8')
    return back


def refused(answer):
    return answer['rc'] != 0 and 'take_clear' in answer['tail']


# what the commands say in a folder whose _cmr.yaml names another UID than the home registered the folder with
AS_REGISTERED = 'than the one this cMeta home registered the folder with'


def given_to(home, folder, first = None):
    """The holder gives a plugged folder to ANOTHER repository, whose files are in it now: that repository's first
    folder is unplugged (`first`: its name - one UID names one repository in a home), and the home takes the folder's
    new name. From then on the folder is that repository, and is named by its name."""
    if first:
        assert home.cx('repo', 'unplug', first, '-q')[0] == 0
    rc, out = home.cx('repo', 'reindex', str(folder), '--take_identity', '-f')
    assert rc == 0, out[-800:]
    assert home.cx('--reindex', '-q')[0] == 0


def unprotect(home, repo = 'r-team'):
    rc, a, out = home.answer('protection', 'unprotect', repo, '--unattended')
    assert rc == 0, out[-600:]


def status(home, repo = 'r-team', *more):
    return brief(home.answer('protection', 'status', repo, *more))


def by_hand(home, repo, *more):
    return brief(home.answer('protection', 'protect', repo, *more))


def add_other(home, box, name = 'r-other', uid = OTHER_UID, strict = True):
    """Another protected repository of the home (sealed-only unless strict is False), with a key of its own that the
    same machine opens."""
    other = box / name
    A.write(other / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, A.REPO_CATEGORY))
    assert home.cx('repo', 'plug', str(other), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    rc, out = home.cx('demo.person', 'add', name + ':q1', '--meta.name=Made Up q1', '-q')
    assert rc == 0, out[-300:]
    A.write(other / 'demo.person' / 'q1' / '_desc.yaml', 'about: a made-up person of the other repository\n')
    assert home.cx(*(['protection', 'protect', name, '--for=t-machine'] + (['--sealed_only'] if strict else []) + ['-q']))[0] == 0
    return other


# ------------------------------------------------------------------------------- what is remembered, and when

def test_a_machine_remembers_what_it_sealed_as_sealed_only_and_what_it_wrote_back(tmp_path):
    home, team, people = make(tmp_path)
    assert A.memory(home) == BOTH, 'the first protect --sealed_only wrote nothing down'
    assert status(home)['status'].get('remembered_sealed_only') is True                 # (said with no key)
    # as on a machine that never sealed it: its unprotect writes it down ...
    A.memory(home, 'forget')
    assert A.memory(home) == NONE and not status(home)['status'].get('remembered_sealed_only')
    unprotect(home)
    assert A.memory(home) == BOTH, 'unprotect of a sealed-only repository wrote nothing down'
    # ... and so does a protect that ends sealed-only
    A.memory(home, 'forget')
    a = routine(home)
    assert a['rc'] == 0 and a['sealed_only'] is True, a
    assert A.memory(home) == BOTH, 'a protect that ended sealed-only wrote nothing down'
    b = routine(home)                                     # done twice it does nothing, and writes nothing
    assert b['rc'] == 0 and b['sealed_now'] == 0 and A.memory(home) == BOTH, b


def test_a_repository_that_never_was_sealed_only_is_not_remembered(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    assert A.memory(home) == NONE
    unprotect(home)
    a = routine(home)
    assert a['rc'] == 0 and a['again'] is True and a['sealed_only'] is False, a
    assert A.memory(home) == NONE and not status(home, 'r-team', '--unattended')['status'].get('remembered_sealed_only')
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + V1


# ------------------------------------------------------ somebody who writes the folder and holds no key, afterwards

def test_the_folder_s_own_sealed_files_put_back_then_its_block_and_list_taken_out(tmp_path):
    home, team, people = make(tmp_path)
    as_sealed = files_of(team)
    unprotect(home)
    in_clear = files_of(team)
    put(team, as_sealed)                                  # as it was before the unprotect: the routine passes
    R.no_number(home)                                     # (on a machine that keeps no number of the list: one that does refuses this older list first - test_protected_list_number.py)
    a = routine(home)
    assert a['rc'] == 0 and a['sealed_only'] is True and note(home) == 'NOTE none', a
    put(team, with_a_planted_file(in_clear))              # the clear files: no block, no list, a file planted
    for n in (1, 2):
        b = routine(home)
        assert refused(b), 'try %d: %s' % (n, b)
        assert not (team / (PLANT + '.fpk')).exists() and clear_block(team) == {}, 'a refused protect wrote into the folder'
    (team / PLANT).unlink()                               # the holder looked: the file is not the repository's
    c = routine(home, 'r-team', '--take_clear')
    assert c['rc'] == 0 and c['sealed_only'] is True and c['list_anew'] is True, c
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + V1


def test_another_sealed_only_repository_put_into_the_folder_is_asked_about(tmp_path):
    home, team, people = make(tmp_path)
    other = add_other(home, tmp_path)
    theirs = files_of(other)                              # (to copy a sealed-only repository needs no key)
    unprotect(home)
    in_clear = files_of(team)
    put(team, theirs)
    st = status(home)                                     # (with no key: none is opened in a folder that is not as the home registered it)
    assert st['rc'] == 0 and st['status'].get('remembered_other_uid') is True and st['status'].get('not_as_registered') is True, st
    assert status(home, 'r-team', '--unattended')['rc'] != 0
    a = routine(home)                                     # (the home registered the folder as another repository: before a key is opened)
    assert refused(a) and 'another UID' in a['tail'] and 'no key is opened' in a['tail'] and AS_REGISTERED in a['tail'], a
    put(team, with_a_planted_file(in_clear))
    b = routine(home)
    assert refused(b) and not (team / (PLANT + '.fpk')).exists() and clear_block(team) == {}, b
    (team / PLANT).unlink()
    c = routine(home, 'r-team', '--take_clear')
    assert c['rc'] == 0 and c['sealed_only'] is True, c
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + V1


def test_what_the_holder_takes_into_a_remembered_folder_is_sealed_only_and_remembered_there(tmp_path):
    home, team, people = make(tmp_path)
    other = add_other(home, tmp_path)
    theirs = files_of(other)
    unprotect(home)
    in_clear = files_of(team)
    put(team, theirs)
    t = routine(home, 'r-team', '--take_clear')           # (the word alone is not taken: the home registered the folder as another repository)
    assert t['rc'] != 0 and AS_REGISTERED in t['tail'] and files_of(team) == theirs, t
    given_to(home, team, 'r-other')                       # the holder moves it here: its first folder unplugged, the folder's new name taken
    a = routine(home, 'r-other', '--take_clear')          # the holder's word: what the folder holds belongs here
    assert a['rc'] == 0 and a['sealed_only'] is True, a
    st = status(home, 'r-other', '--unattended')['status']
    assert not st.get('remembered_other_key') and not st.get('remembered_other_uid') and not st.get('not_as_registered'), st
    put(team, with_a_planted_file(in_clear))              # ... and the files of the first one come back
    b = routine(home, 'r-other')
    assert refused(b) and 'another UID' in b['tail'] and not (team / (PLANT + '.fpk')).exists(), b


@pytest.mark.parametrize('written_back', [True, False])
def test_a_repository_that_is_not_sealed_only_taken_into_a_remembered_folder_ends_sealed_only(tmp_path, written_back):
    home, team, people = make(tmp_path)
    soft = add_other(home, tmp_path, name = 'r-soft', strict = False)
    assert A.memory(home) == BOTH                         # (the other one is not remembered: it is not sealed-only)
    theirs = files_of(soft)
    if written_back:
        unprotect(home)                                   # (then a note of the unprotect says it too; without one, the folder's line alone)
    put(team, theirs)                                     # a protected repository that is NOT sealed-only, in the folder
    t = routine(home, 'r-team', '--take_clear')           # (the word alone is not taken: the home registered the folder as another repository)
    assert t['rc'] != 0 and AS_REGISTERED in t['tail'] and not clear_block(team).get('sealed_only'), t
    given_to(home, team, 'r-soft')                        # the holder moves it here: its first folder unplugged, the folder's new name taken
    a = routine(home, 'r-soft')
    assert refused(a) and 'another UID' in a['tail'] and not clear_block(team).get('sealed_only'), a
    b = routine(home, 'r-soft', '--take_clear')           # the holder's word: in this folder it is sealed-only, whatever key is there
    assert b['rc'] == 0 and b['sealed_only'] is True and b['word_put_back'] is True, b
    assert clear_block(team).get('sealed_only')


def test_the_files_of_a_written_back_repository_in_another_folder_are_still_remembered(tmp_path):
    home, team, people = make(tmp_path)
    other = add_other(home, tmp_path)
    theirs = files_of(other)
    unprotect(home)
    put(other, with_a_planted_file(files_of(team)))       # its clear files, key file and UID line: in the folder of the other one
    put(team, theirs)
    a = routine(home, 'r-other')
    assert refused(a) and not (other / (PLANT + '.fpk')).exists() and clear_block(other) == {}, a


def test_a_second_folder_of_the_same_key_put_into_the_first_is_asked_about_and_takes_the_note_not_the_word(tmp_path):
    home, team, people = make(tmp_path)
    twin = tmp_path / 'r-twin'
    shutil.copytree(team, twin)
    text = (twin / '_cmr.yaml').read_text(encoding = 'utf-8')
    assert text.count('r-team,' + R.TEAM_UID) == 1
    (twin / '_cmr.yaml').write_text(text.replace('r-team,' + R.TEAM_UID, 'r-twin,' + R.TWIN_UID), encoding = 'utf-8')
    A.the_key_file_names(home, twin, R.TWIN_UID)          # (by a holder of the key: a copy's key file names the repository it came from)
    assert home.cx('repo', 'plug', str(twin), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    assert routine(home, 'r-twin', '--take_clear')['rc'] == 0      # (its list was written for the other UID: said once)
    of_the_twin = files_of(twin)
    unprotect(home)
    in_clear = files_of(team)
    put(team, of_the_twin)
    a = routine(home)                                     # the same key, ANOTHER repository by its UID line: nothing is done here
    assert refused(a) and 'another UID' in a['tail'] and AS_REGISTERED in a['tail'], a
    given_to(home, team, 'r-twin')                        # the holder gives the folder to the twin: its first folder unplugged, the new name taken
    a = routine(home, 'r-twin')                           # this machine remembers ANOTHER repository in the folder: asked about
    assert refused(a) and 'another UID' in a['tail'] and AS_REGISTERED not in a['tail'], a
    a = routine(home, 'r-twin', '--take_clear')           # the holder's word: it belongs here - and the note is taken away
    assert a['rc'] == 0 and a['sealed_only'] is True and note(home, repo = 'r-twin') == 'NOTE none', a
    put(team, with_a_planted_file(in_clear))
    b = routine(home, 'r-twin')
    assert refused(b) and not (team / (PLANT + '.fpk')).exists() and clear_block(team) == {}, b


# ------------------------------------------------------------------------------- the home's owner moves things

def test_a_moved_repository_is_still_remembered_and_so_is_its_old_folder(tmp_path):
    home, team, people = make(tmp_path)
    unprotect(home)
    assert home.cx('repo', 'unplug', 'r-team', '-q')[0] == 0
    new = tmp_path / 'elsewhere' / 'r-team'
    new.parent.mkdir()
    shutil.move(str(team), str(new))
    assert home.cx('repo', 'plug', str(new), '-q')[0] == 0
    (new / LIST_FILE).unlink()                            # somebody who writes the folder and holds no key
    A.write(new / PLANT, PLANTED)
    a = routine(home)
    assert refused(a) and not (new / (PLANT + '.fpk')).exists(), a       # the key is remembered, wherever its files are
    (new / PLANT).unlink()
    b = routine(home, 'r-team', '--take_clear')
    assert b['rc'] == 0 and b['sealed_only'] is True, b

    # at the old path, later: ANOTHER repository, a plain one
    A.write(team / '_cmr.yaml', 'artifact: r-new,%s\ncategory: %s\n' % (NEW_UID, A.REPO_CATEGORY))
    A.write(team / 'readme.txt', 'a plain repository of made-up things\n')
    assert home.cx('repo', 'plug', str(team), '-q')[0] == 0
    assert status(home, 'r-new')['status'].get('remembered_sealed_only') is True
    c = by_hand(home, 'r-new', '--for=t-machine')
    assert refused(c) and not (team / KEY_FILE).exists(), c
    # the refusal names the command that empties what this machine remembers of the folder - its line, and the
    # note of the unprotect that was made there; the holder does that by hand: the folder was given to another
    # repository
    command = re.search(r'cx config set (\S+) ((?:\\?"--meta\.[a-z-]+-[0-9a-f]{64}=\\?" ?)+)', c['tail'])
    assert command, c['tail']
    lines = re.findall(r'--meta\.([a-z-]+-[0-9a-f]{64})=', command.group(2))
    assert sorted(l.rsplit('-', 1)[0] for l in lines) == ['sealed-only-at', 'written-back'], lines
    rc, out = home.cx('config', 'set', command.group(1), *(['--meta.%s=' % l for l in lines] + ['-q']))
    assert rc == 0, out[-400:]
    assert not status(home, 'r-new')['status'].get('remembered_sealed_only')
    d = by_hand(home, 'r-new', '--for=t-machine')
    assert d['rc'] == 0 and d['sealed_only'] is False, d
    assert routine(home, 'r-team')['rc'] == 0             # (the moved one: as before)


@pytest.mark.skipif(os.name != 'nt', reason = 'two spellings of one folder that differ in the case of their letters alone')
def test_the_same_folder_plugged_again_in_another_case_keeps_its_note_and_what_is_remembered(tmp_path):
    home, team, people = make(tmp_path)
    unprotect(home)
    assert home.cx('repo', 'unplug', 'r-team', '-q')[0] == 0
    assert str(team).upper() != str(team)
    assert home.cx('repo', 'plug', str(team).upper(), '-q')[0] == 0
    st = status(home)
    assert st['status'].get('written_back_here') is True and st['status'].get('remembered_sealed_only') is True, st
    a = routine(home)                                     # the holder's round trip: nothing is asked
    assert a['rc'] == 0 and a['sealed_only'] is True and a['again'] is True, a


# ------------------------------------------------------------------------------------------------ the key file

def test_no_new_key_without_the_word_in_a_folder_that_the_machine_remembers(tmp_path):
    home, team, people = make(tmp_path)
    unprotect(home)
    in_clear = files_of(team)                             # (somebody copies the folder while it is in clear)
    assert routine(home)['rc'] == 0 and note(home) == 'NOTE none'       # the round trip is over: no note is left
    put(team, with_a_planted_file(in_clear, key_file = False))          # later: clear files, no block, no list, no key file
    a = by_hand(home, 'r-team', '--for=t-machine')
    assert refused(a) and not (team / KEY_FILE).exists() and not (team / (PLANT + '.fpk')).exists(), 'a new key on --for alone: %s' % a
    (team / PLANT).unlink()
    b = by_hand(home, 'r-team', '--for=t-machine', '--take_clear')
    assert b['rc'] == 0 and b['sealed_only'] is True, b


def test_a_new_key_made_on_the_holder_s_word_is_the_one_this_machine_keeps(tmp_path):
    home, team, people = make(tmp_path)
    unprotect(home)
    (team / KEY_FILE).unlink()                            # the key file is lost in the window
    a = routine(home)
    assert a['rc'] != 0 and '--for=<key> --take_clear' in a['tail'], a
    b = by_hand(home, 'r-team', '--for=t-machine')
    assert b['rc'] != 0 and not (team / KEY_FILE).exists(), 'a new key on --for alone: %s' % b
    c = by_hand(home, 'r-team', '--for=t-machine', '--take_clear')
    assert c['rc'] == 0 and c['sealed_only'] is True and 'not the one this machine kept' not in c['tail'], c
    d = routine(home)                                     # this machine opens the new key from then on
    assert d['rc'] == 0 and d['sealed_only'] is True and d['sealed_now'] == 0, d
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + V1
    assert A.memory(home) == {'read': True, 'key': 2, 'at': 1}       # (the old key stays remembered: its files may come back)


# ------------------------------------------------------------------------- what is remembered cannot be read

def test_when_what_the_machine_remembers_cannot_be_read_nothing_is_done(tmp_path):
    home, team, people = make(tmp_path)
    plain = tmp_path / 'r-plain'
    A.write(plain / '_cmr.yaml', 'artifact: r-plain,%s\ncategory: %s\n' % (NEW_UID, A.REPO_CATEGORY))
    assert home.cx('repo', 'plug', str(plain), '-q')[0] == 0
    pins = pathlib.Path(A.pins_path(home)) / 'data.json'
    good = pins.read_bytes()
    pins.write_bytes(good[:-9])                           # cut short: a crash, a full disk
    assert A.memory(home)['read'] is False
    before = files_of(team)
    st = status(home)
    assert st['rc'] == 0 and st['status'].get('memory_not_read') is True, st
    for words in (['protect', 'r-team', '--unattended'], ['protect', 'r-team', '--unattended', '--take_clear'],
                  ['unprotect', 'r-team', '--unattended'], ['protect', 'r-plain', '--for=t-machine']):
        a = brief(home.answer('protection', *words))
        assert a['rc'] != 0 and 'cannot be read' in a['tail'], (words, a)
    assert files_of(team) == before and not (plain / KEY_FILE).exists() and pins.read_bytes() == good[:-9]
    pins.write_bytes(good)                                # mended
    assert routine(home)['rc'] == 0 and by_hand(home, 'r-plain', '--for=t-machine')['rc'] == 0


# ------------------------------------------------------------------------------------- unprotect and the word

def test_unprotect_writes_nothing_back_when_the_word_or_the_block_was_taken_out_of_a_remembered_repository(tmp_path):
    home, team, people = make(tmp_path)
    R.word_out_by_hand(team)
    before = files_of(team)
    a = brief(home.answer('protection', 'unprotect', 'r-team', '--unattended'))
    assert a['rc'] != 0 and 'cx protection protect r-team' in a['tail'] and files_of(team) == before, a
    # (and the hand's way out, for a folder that was given to another repository: the line of this folder, as a command)
    assert 'cx config set ' in a['tail'] and '--meta.sealed-only-at-%s=' % R.note_name(home) in a['tail'], a['tail'][-500:]
    st = status(home)
    assert st['status'].get('remembered_sealed_only') is True and 'does not say so' in st['tail'], st
    b = routine(home)
    assert b['rc'] == 0 and b['word_put_back'] is True and b['sealed_only'] is True, b
    # the whole block out: the same (what the sealed list vouches for would not be asked for)
    A.block_out_by_hand(team)
    before = files_of(team)
    c = brief(home.answer('protection', 'unprotect', 'r-team', '--unattended'))
    assert c['rc'] != 0 and 'cx protection protect r-team' in c['tail'] and files_of(team) == before, c
    d = routine(home)
    assert d['rc'] == 0 and d['block_put_back'] is True and d['sealed_only'] is True, d
    # with the block back: as always - and a second unprotect of a repository that was written back does nothing more
    unprotect(home)
    again = brief(home.answer('protection', 'unprotect', 'r-team', '--unattended'))
    assert again['rc'] == 0, again
    assert routine(home)['rc'] == 0
