"""
The number of the sealed list, kept per machine.

The sealed list of a sealed-only repository carries a number that grows with every write. A process refuses a list
that is older than one that it saw; the MACHINE keeps the highest number, so that an older state of the folder that
somebody puts back whole - a sync, a push, a restore - reads as locked after a restart too:

- the number is kept by the command that wrote the list - one line of the config artifact of the pins -, and a
  command that saw nothing new writes nothing;
- an older state put back: nothing of the repository is read, and the command line and `status --open` say both
  numbers and the one command of the way back; nothing is written by them;
- that command - `cx protection forget <repository> --list_number`, a shell's alone - takes the older state on
  purpose: the ONE list that lies there counts again (its mark is kept beside the number, raised by one), and nothing
  else that the machine keeps of the folder is touched; every other older list stays refused, the state that was left
  too, and what is written next goes on above the highest number that the machine saw;
- the holder's word that what the folder holds IS the repository (`protect --take_clear`) makes the list anew above
  the number; an OPEN list of before that is put back meets the number first, and what stood before the number
  stands behind it;
- a list that a holder makes anew on the machine goes on from the number that the machine keeps;
- a line that is no number is not guessed: no list counts, and the same command empties it; a machine that keeps
  no number takes the one that it sees; a repository that is protected and not sealed-only keeps none, and a home
  without a protected repository gets no such artifact;
- what the line may hold, a list that is written in a process that saw a higher number, and what is to keep;
- the line is read again and written under a lock of its own: two commands that end at the same moment leave the
  higher of their two numbers, and a memory that cannot be read at that moment is not written over;
- the way back goes by what the machine keeps for the folder, then by what the home registered the folder as - never
  by what the file of another folder names; a call that was given a scope is refused; `status` says an older list
  itself; a call that is cut keeps its number, and the keeping leaves the thread its keys.

Made-up names, throwaway keys of a made-up machine. The command-line stories run every step as a process of its
own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

import pytest

from cmeta import protected as pr


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


U = _load('protected_one_uid_helpers_45', 'test_protected_one_uid_two_folders.py')
W = _load('protected_several_writers_helpers_45', 'test_protected_several_writers.py')
A = U.A

LINE = pr.LIST_NUMBER + U.TEAM_UID
OLDER = 'an OLDER state of the folder lies there'
NO_NUMBER = 'is no number as the engine writes one'
THE_WAY = '--list_number'


@pytest.fixture(scope = 'module', autouse = True)
def libsodium():
    if not pr.sodium_ok():
        pytest.skip('no libsodium on this Python')


@pytest.fixture(autouse = True)
def nothing_kept():
    pr.forget()
    pr.set_keys(None)
    yield
    pr.set_keys(None)
    # (what a story of this file made the process keep of a made-up machine's number is no other story's)
    for kept_here in (pr._numbers_kept, pr._older, pr._accepted, pr._taken):
        kept_here.clear()


def kept(box):
    """What the data file of this machine's memory holds: (the file's bytes and its stamp - None where there is no
    such file -, the line of the number of the made-up repository - '' where there is none)."""
    files = list((box / 'home').rglob('protection-pins/data.json'))
    if not files:
        return None, ''
    raw = files[0].read_bytes()
    line = json.loads(raw.decode('utf-8')).get(LINE, '')
    return (raw, files[0].stat().st_mtime_ns), ('' if line is None else str(line))


def number(nobody, folder):
    """The number of the sealed list as its FILE holds it now: read with the key by a script of its own, which asks
    the machine nothing."""
    out = nobody.list(folder)
    assert out.startswith('LIST serial ') and out.split()[2].isdigit(), out
    return int(out.split()[2])


def put_back(folder, files):
    """The whole folder as it was: every file of now removed, every file of then written (what a restore, a sync or
    a push of an older state does - and what somebody who writes the folder and holds no key can do)."""
    shutil.rmtree(str(folder))
    for name, data in files.items():
        path = folder / name
        path.parent.mkdir(parents = True, exist_ok = True)
        path.write_bytes(data)


def made_and_written(box):
    """U.made (a sealed-only repository protected on this machine), the folder as it is then - the OLDER state of
    later -, and one write of the holder after it: (nobody, holder, the folder, the files of the older state, the
    number of the older list, the number of the newer one)."""
    nobody, holder, folders, uid = U.made(box, 'warn')
    team = folders['r-team']
    first, before = number(nobody, team), U.files_of(team)
    a = U.asked(holder, 'demo.person', 'update', 'p1', '--meta.note=written after the older state', '-q')
    assert a['rc'] == 0, a
    newer = number(nobody, team)
    assert newer > first, (first, newer)
    return nobody, holder, team, before, first, newer


def mark(folder):
    """What tells the sealed list that lies in a folder from every other, with no key: the SHA-256 of its file."""
    return hashlib.sha256((folder / pr.LIST_FILE).read_bytes()).hexdigest()


def status(holder):
    rc, a, said = holder.answer('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert rc == 0, said[-900:]
    return a.get('status') or {}, said


# --- the command line


def test_the_number_is_kept_by_the_command_that_wrote_the_list_and_a_command_that_saw_nothing_new_writes_nothing(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    file, line = kept(tmp_path)
    assert line == str(newer), (line, first, newer)
    for words in (('demo.person', 'load', 'p1'), ('demo.person', 'find', 'p*'), ('protection', 'status', 'r-team', '--open', '--identity=t-machine'),
                  ('protection', 'status', 'r-team')):
        rc, said = holder.cx(*words)
        assert rc == 0, said[-600:]
        assert kept(tmp_path) == (file, line), words          # (byte for byte, and not written again)
    a = U.asked(holder, 'demo.person', 'update', 'p2', '--meta.note=one more write', '-q')
    assert a['rc'] == 0, a
    assert kept(tmp_path)[1] == str(number(nobody, team)) and number(nobody, team) > newer


def test_an_older_state_of_the_folder_that_is_put_back_reads_as_locked_after_a_restart_and_both_numbers_are_said(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    file, line = kept(tmp_path)
    put_back(team, before)
    assert number(nobody, team) == first and U.files_of(team) == before
    # a new process of the holder: nothing of the repository is read, and it says why and what to do
    for words in (('demo.person', 'load', 'p1'), ('demo.person', 'find', 'p*')):
        a = U.asked(holder, *words)
        assert a['names'] == [] and U.REAL not in a['said'], (words, a)
        assert OLDER in a['said'] and 'has the number %d' % first in a['said'] and 'saw the number %d' % newer in a['said'] \
            and THE_WAY in a['said'], a['said'][-900:]
    st, said = status(holder)
    assert st.get('list_older') == {'number': first, 'seen': newer}, said[-900:]
    assert OLDER in said and THE_WAY in said, said[-900:]
    # a write of the holder is refused, and nothing was written by any of it: neither the folder nor the number
    w = U.asked(holder, 'demo.person', 'update', 'p1', '--meta.note=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and U.in_clear(tmp_path) == [], w
    assert U.files_of(team) == before and kept(tmp_path) == (file, line)


@pytest.mark.parametrize('who', ['a shell that opens nothing by itself', 'a shell whose keys open by themselves'])
def test_the_owner_of_the_machine_takes_the_older_state_on_purpose_with_one_command_and_the_number_follows(tmp_path, who):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    put_back(team, before)
    shell = nobody if who == 'a shell that opens nothing by itself' else holder
    rc, a, said = shell.answer('protection', 'forget', 'r-team', THE_WAY)
    assert rc == 0 and a.get('list_number_forgotten') is True and a.get('list_number') == 'taken', said[-900:]
    # the ONE list that lies there: its mark beside the number, raised by one
    line = '%d:%s' % (newer + 1, mark(team))
    assert kept(tmp_path)[1] == line, kept(tmp_path)[1]
    # nothing else that the machine keeps of the folder went with it; the list counts, and status says by which word
    st, said = status(holder)
    assert st.get('kept_as_protected') is True and 'list_older' not in st, said[-900:]
    assert st.get('list_taken_older') == {'number': first, 'seen': newer + 1}, said[-900:]
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL] and OLDER not in b['said'], b
    file = kept(tmp_path)
    assert file[1] == line                                      # (nothing grew: the line stays)
    # asked again for the same list: nothing more is written
    rc, a, said = shell.answer('protection', 'forget', 'r-team', THE_WAY)
    assert rc == 0 and a.get('list_number') == 'taken' and kept(tmp_path) == file, said[-600:]
    # what the holder writes goes on ABOVE the highest number that the machine saw, and the line is a number again
    c = U.asked(holder, 'demo.person', 'update', 'p1', '--meta.note=written after the way back', '-q')
    assert c['rc'] == 0 and number(nobody, team) > newer + 1 and kept(tmp_path)[1] == str(number(nobody, team)), (c, kept(tmp_path)[1])
    assert U.in_clear(tmp_path, 'written after the way back') == []


def test_after_the_way_back_every_other_older_list_stays_refused_the_state_that_was_left_too(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    middle = U.files_of(team)                                   # (a state between the older one and the newest)
    a = U.asked(holder, 'demo.person', 'update', 'p2', '--meta.note=the state that the owner leaves', '-q')
    assert a['rc'] == 0, a
    newest, left = number(nobody, team), U.files_of(team)
    assert newest > newer and kept(tmp_path)[1] == str(newest)
    put_back(team, before)                                      # the older state, on purpose
    rc, a, said = nobody.answer('protection', 'forget', 'r-team', THE_WAY)
    assert rc == 0 and a.get('list_number') == 'taken' and kept(tmp_path)[1] == '%d:%s' % (newest + 1, mark(team)), said[-900:]
    file = kept(tmp_path)
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL] and OLDER not in b['said'], b
    # another older list than the one that was taken, and the state that was left - the newest that the machine saw
    for files, n in ((middle, newer), (left, newest)):
        put_back(team, files)
        b = U.asked(holder, 'demo.person', 'load', 'p1')
        assert b['names'] == [] and U.REAL not in b['said'], (n, b)
        assert OLDER in b['said'] and 'has the number %d' % n in b['said'] and 'saw the number %d' % (newest + 1) in b['said'], (n, b['said'][-900:])
        assert kept(tmp_path) == file
    # the list that was taken, put back once more: it counts; a write goes on above everything that the machine saw
    put_back(team, before)
    c = U.asked(holder, 'demo.person', 'update', 'p1', '--meta.note=written after the way back', '-q')
    above = number(nobody, team)
    assert c['rc'] == 0 and above > newest + 1 and kept(tmp_path)[1] == str(above), (c, above, kept(tmp_path)[1])
    # ... and once a higher number was seen, the list that was taken is an older one like every other
    put_back(team, before)
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['names'] == [] and OLDER in b['said'] and 'has the number %d' % first in b['said'] \
        and 'saw the number %d' % above in b['said'], b['said'][-900:]


def test_the_holder_s_word_that_what_the_folder_holds_is_the_repository_makes_the_list_anew_above_the_number(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    put_back(team, before)
    # the routine command does nothing, and says both numbers and both ways
    rc, a, said = nobody.answer('protection', 'protect', 'r-team', '--unattended')
    err = str(a.get('error') or '')
    assert rc != 0 and OLDER in err and 'has the number %d' % first in err and 'saw the number %d' % newer in err, said[-1200:]
    assert THE_WAY in err and '--take_clear' in err and U.files_of(team) == before and kept(tmp_path)[1] == str(newer), said[-1200:]
    rc, a, said = nobody.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert rc == 0 and a.get('list_anew') is True and 'was an OLDER one' in said, said[-1200:]
    assert number(nobody, team) > newer and kept(tmp_path)[1] == str(number(nobody, team)), (number(nobody, team), kept(tmp_path)[1])
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL] and OLDER not in b['said'], b


def test_a_new_key_on_the_holder_s_word_makes_a_list_that_goes_on_above_the_number(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    assert nobody.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    n_open = number(nobody, team)
    assert kept(tmp_path)[1] == str(n_open)
    (team / '_cmr.protected.fpk').unlink()                      # the key file is lost while the repository is in clear
    rc, a, said = nobody.answer('protection', 'protect', 'r-team', '--for=t-machine', '--take_clear')
    assert rc == 0 and a.get('sealed_only') is True, said[-1200:]
    # the command did not open the repository against its pin - the key is new -, and its list is no older one here
    assert number(nobody, team) > n_open and kept(tmp_path)[1] == str(number(nobody, team)), (n_open, number(nobody, team), kept(tmp_path)[1])
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL] and OLDER not in b['said'], b


def test_an_open_list_of_before_that_is_put_back_meets_the_number_first_and_what_stood_before_stands_behind_it(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    assert nobody.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    open_list, n_open = (team / pr.LIST_FILE).read_bytes(), number(nobody, team)     # (to COPY the file needs no key)
    assert nobody.answer('protection', 'protect', 'r-team', '--unattended', '-q')[0] == 0
    n_again = number(nobody, team)
    assert n_again > n_open and kept(tmp_path)[1] == str(n_again)
    files, file = U.files_of(team), kept(tmp_path)
    (team / pr.LIST_FILE).write_bytes(open_list)                # somebody who writes the folder and holds no key
    others = lambda: {k: v for k, v in U.files_of(team).items() if k != pr.LIST_FILE}
    # the machine's number refuses it first: status and the routine protect say both numbers, and nothing is written
    rc, a, said = nobody.answer('protection', 'status', 'r-team', '--unattended')
    st = a.get('status') or {}
    assert rc == 0 and st.get('list_older') == {'number': n_open, 'seen': n_again} and not st.get('list_open'), said[-900:]
    rc, a, said = nobody.answer('protection', 'protect', 'r-team', '--unattended')
    err = str(a.get('error') or '')
    assert rc != 0 and OLDER in err and 'has the number %d' % n_open in err and 'saw the number %d' % n_again in err, said[-1200:]
    assert THE_WAY in err and '--take_clear' in err, said[-1200:]
    assert others() == {k: v for k, v in files.items() if k != pr.LIST_FILE} and (team / pr.LIST_FILE).read_bytes() == open_list
    assert kept(tmp_path) == file
    # the owner of the machine takes that list on purpose: what stood before the number stands behind it - an open
    # list that is put back beside the block is not this machine's word, and the routine protect does nothing
    rc, a, said = nobody.answer('protection', 'forget', 'r-team', THE_WAY)
    assert rc == 0 and a.get('list_number') == 'taken', said[-600:]
    rc, a, said = nobody.answer('protection', 'status', 'r-team', '--unattended')
    st = a.get('status') or {}
    assert rc == 0 and st.get('list_open') is True and 'list_older' not in st, said[-900:]
    rc, a, said = nobody.answer('protection', 'protect', 'r-team', '--unattended')
    err = str(a.get('error') or '')
    assert rc != 0 and OLDER not in err and 'wrote it back in clear' in err and '--take_clear' in err, said[-1200:]
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['names'] == [] and U.REAL not in b['said'], b
    assert others() == {k: v for k, v in files.items() if k != pr.LIST_FILE}
    # the holder looked, and says that what the folder holds is the repository: the list anew, above the number
    rc, a, said = nobody.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert rc == 0 and a.get('list_anew') is True, said[-1200:]
    assert number(nobody, team) > n_again + 1 and kept(tmp_path)[1] == str(number(nobody, team)), (number(nobody, team), kept(tmp_path)[1])
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL], b


FORGET_HANDED = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
r = cm.access({'category': 'protection', 'command': 'forget', 'arg1': sys.argv[1], 'list_number': True, 'con': False, pr.WORD: {}})
print('FORGET ' + json.dumps({'rc': r.get('return'), 'error': str(r.get('error') or '')[:300]}))
'''


def test_the_way_back_is_a_shell_s_alone_a_call_that_was_handed_keys_is_refused_and_the_number_stays(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    put_back(team, before)
    was = kept(tmp_path)
    rc, said = holder.run(['-c', FORGET_HANDED, 'r-team'])
    line = [x for x in said.splitlines() if x.startswith('FORGET ')]
    assert line, said[-600:]
    a = json.loads(line[-1][7:])
    assert a['rc'] == 1 and 'from a shell' in a['error'], a
    assert kept(tmp_path) == was
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['names'] == [] and OLDER in b['said'], b


def test_a_list_that_a_holder_makes_anew_on_the_machine_goes_on_from_the_number_that_the_machine_keeps(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    (team / pr.LIST_FILE).unlink()                              # (somebody who writes the folder; or a list that was lost)
    rc, said = holder.cx('protection', 'protect', 'r-team', '--take_clear', '--identity=t-machine', '-q')
    assert rc == 0, said[-900:]
    anew = number(nobody, team)
    assert anew > newer and kept(tmp_path)[1] == str(anew), (first, newer, anew, kept(tmp_path)[1])
    b = U.asked(holder, 'demo.person', 'load', 'p1')            # (a new process: the list of this machine's own making is no older one)
    assert b['rc'] == 0 and b['names'] == [U.REAL] and OLDER not in b['said'], b


@pytest.mark.parametrize('who', ['a shell that opens the key for the command', 'a shell whose keys open by themselves'])
def test_a_repository_that_is_written_back_in_clear_and_protected_again_goes_on_with_its_number(tmp_path, who):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    shell = nobody if who == 'a shell that opens the key for the command' else holder
    seen = [newer]
    for words in (('protection', 'unprotect', 'r-team', '--unattended'), ('protection', 'protect', 'r-team', '--unattended', '-q')):
        rc, a, said = shell.answer(*words)
        assert rc == 0, (words, said[-900:])
        seen.append(number(nobody, team))
        # each command wrote the list - the mark of a repository in clear, then the list of the sealed files again -
        # and kept the number that it wrote
        assert seen[-1] > seen[-2] and kept(tmp_path)[1] == str(seen[-1]), (words, seen, kept(tmp_path)[1])
    b = U.asked(holder, 'demo.person', 'load', 'p1')            # (a new process: no older list, nothing to forget)
    assert b['rc'] == 0 and b['names'] == [U.REAL] and OLDER not in b['said'], b
    c = U.asked(holder, 'demo.person', 'update', 'p1', '--meta.note=written after it was protected again', '-q')
    assert c['rc'] == 0 and number(nobody, team) > seen[-1] and kept(tmp_path)[1] == str(number(nobody, team)), c
    assert U.in_clear(tmp_path, 'written after it was protected again') == []


@pytest.mark.parametrize('word', ['abc', '12x', '-3'])
def test_a_line_that_is_no_number_is_not_guessed_no_list_counts_and_the_same_command_empties_it(tmp_path, word):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    assert nobody.cx('config', 'set', 'local:protection-pins', '--meta.%s=%s' % (LINE, word), '-q')[0] == 0
    file, line = kept(tmp_path)
    assert line == word, line
    a = U.asked(holder, 'demo.person', 'load', 'p1')
    assert a['names'] == [] and U.REAL not in a['said'], a
    assert NO_NUMBER in a['said'] and LINE in a['said'] and THE_WAY in a['said'], a['said'][-900:]
    st, said = status(holder)
    assert st.get('list_number_line') == 'no number' and 'list_older' not in st and NO_NUMBER in said, said[-900:]
    # protect does nothing, on the holder's word too: a list that it made anew would not count either
    was = U.files_of(team)
    for more in ([], ['--take_clear']):
        rc, x, said = nobody.answer(*(['protection', 'protect', 'r-team', '--unattended'] + more))
        assert rc != 0 and NO_NUMBER in str(x.get('error') or '') and THE_WAY in str(x.get('error') or ''), (more, said[-900:])
    assert U.files_of(team) == was
    assert kept(tmp_path) == (file, line)                       # (the line is left as it is until the command empties it)
    rc, x, said = nobody.answer('protection', 'forget', 'r-team', THE_WAY)
    assert rc == 0 and x.get('list_number_forgotten') is True and x.get('list_number') == 'emptied', said[-600:]
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL] and NO_NUMBER not in b['said'], b
    assert kept(tmp_path)[1] == str(newer)


def test_a_machine_that_keeps_no_number_takes_the_one_that_it_sees(tmp_path):
    """The limit that the page says: a machine that never saw the newer state - or whose line was emptied, or whose
    memory was lost - cannot know that a state is an older one."""
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    put_back(team, before)
    assert nobody.cx('config', 'set', 'local:protection-pins', '--meta.%s=' % LINE, '-q')[0] == 0
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL] and OLDER not in b['said'], b
    assert kept(tmp_path)[1] == str(first)


def test_a_repository_that_is_protected_and_not_sealed_only_keeps_no_number(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = False)
    a = U.asked(holder, 'demo.person', 'update', 'p1', '--meta.note=a write of the holder', '-q')
    assert a['rc'] == 0, a
    files = list((tmp_path / 'home').rglob('protection-pins/data.json'))
    assert files, 'the machine keeps its pin there'
    assert [k for k in json.loads(files[0].read_text(encoding = 'utf-8')) if k.startswith(pr.LIST_NUMBER)] == []
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL], b


def test_a_home_without_a_protected_repository_gets_no_artifact_of_a_machine_s_memory(tmp_path):
    nobody, holder = U.homes(tmp_path, 'warn')
    for who in (nobody, holder):
        assert who.cx('config', 'set', 'local:made-up-settings', '--meta.word=a made-up word', '-q')[0] == 0
        rc, a, said = who.answer('config', 'find', 'made-up-settings')
        assert rc == 0 and len(a.get('artifacts') or []) == 1, said[-600:]
    assert list((tmp_path / 'home').rglob('protection-pins')) == []


# --- inside a process


UID_ = '0123456789abcdef'


@pytest.mark.parametrize('value, number', [(None, 0), ('', 0), ('0', 0), ('17', 17), (17, 17), ('007', 7), ('9' * 15, int('9' * 15)),
                                           ('abc', None), ('12x', None), ('-1', None), (-1, None), ('1.5', None), (1.5, None),
                                           (True, None), (False, None), ([17], None), ({'n': 17}, None), ('\uff11\uff12', None),
                                           ('1' * 16, None), (' 5', None), ('5 ', None), ('5\n', None),
                                           ('17:' + 'a1' * 32, 17), ('17:' + 'A1' * 32, None), ('17:abc', None), ('17:', None),
                                           (':' + 'a1' * 32, None), ('17:' + 'a1' * 32 + ':' + 'a1' * 32, None), ('17:' + 'a1' * 33, None)],
                         ids = lambda v: repr(v)[:20].encode('ascii', 'backslashreplace').decode('ascii'))
def test_what_the_line_of_the_number_may_hold(value, number):
    data = {} if value is None else {pr.LIST_NUMBER + UID_: value}
    got = pr.number_kept(data, UID_)
    assert got == number and type(got) is type(number), (value, got)
    assert pr.number_kept(None, UID_) == 0 and pr.number_kept({pr.LIST_NUMBER + 'another': 'abc'}, UID_) == 0
    # the mark beside the number: of a line as the engine writes one alone
    assert pr.mark_kept(data, UID_) == ('a1' * 32 if value == '17:' + 'a1' * 32 else ''), (value, pr.mark_kept(data, UID_))
    assert pr.mark_kept(None, UID_) == ''


def test_a_list_that_is_written_goes_on_from_the_highest_number_that_was_seen(tmp_path):
    root, key, row = W.make(tmp_path)
    n = W.from_file(row, key)['serial']
    try:
        assert (pr.sealed_list(row, key) or {}).get('serial') == n      # (kept by this process, weighed without a number of the machine)
        pr.seen_number(row, n + 40)                             # (as on a machine that kept a higher number of this list)
        assert pr.sealed_list(row, key) is None                 # (what the process kept of the list is weighed again)
        assert pr.sealed_list(row, key, 'file') is None and pr.older_list(row['uid']) == (n, n + 40)
        assert 'has the number %d' % n in pr.older_said(row) and 'saw the number %d' % (n + 40) in pr.older_said(row)
        assert pr.status(str(root), key).get('list_older') == {'number': n, 'seen': n + 40}
        # the holder says that what the folder holds counts: the list is made anew - and is no older one here
        pr.seal_repository(str(root), key, take_clear = True, anew = True)
        L = W.from_file(row, key)
        assert L is not None and L['serial'] > n + 40, L and L['serial']
        assert pr.older_list(row['uid']) is None and pr.older_said(row) == '' and W.clean(root, key)
    finally:
        pr._numbers_kept.pop(row['uid'], None)


def test_what_is_to_keep_is_what_grew_and_nothing_where_the_line_is_no_number(tmp_path):
    root, key, row = W.make(tmp_path)
    n = W.from_file(row, key)['serial']
    try:
        assert row['uid'] not in pr.numbers_to_keep()           # (a repository that was not opened against its pin: nothing of it is kept)
        pr.seen_number(row, n)
        assert row['uid'] not in pr.numbers_to_keep()           # (nothing grew)
        pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
        more = W.from_file(row, key)['serial']
        assert more > n and pr.numbers_to_keep().get(row['uid']) == more
        pr.seen_number(row, None)                               # (the machine's line is no number)
        assert row['uid'] not in pr.numbers_to_keep()
        assert pr.sealed_list(row, key, 'file') is None and pr.older_list(row['uid']) == (more, None)
        assert pr.status(str(root), key).get('list_number_line') == 'no number' and 'list_older' not in pr.status(str(root), key)
        assert pr.LIST_NUMBER + row['uid'] in pr.older_said(row) and '--list_number' in pr.older_said(row)
        pr.seen_number(row, 0)                                  # (the line emptied: the list counts from its own number)
        assert (pr.sealed_list(row, key, 'file') or {}).get('serial') == more and pr.older_list(row['uid']) is None
    finally:
        pr._numbers_kept.pop(row['uid'], None)


def test_what_is_no_list_at_all_is_not_said_as_an_older_list(tmp_path):
    root, key, row = W.make(tmp_path)
    n = W.from_file(row, key)['serial']
    try:
        pr.seen_number(row, n + 3)
        assert pr.sealed_list(row, key, 'file') is None and pr.older_list(row['uid']) == (n, n + 3)
        # the file is written over with what no key opens: that is no list at all - and no older one
        (root / pr.LIST_FILE).write_bytes(b'made-up bytes that no key opens\n' * 4)
        assert pr.sealed_list(row, key, 'file') is None
        assert pr.older_list(row['uid']) is None and pr.older_said(row) == ''
        st = pr.status(str(root), key)
        assert 'list_older' not in st and 'list_number_line' not in st, sorted(st)
    finally:
        pr._numbers_kept.pop(row['uid'], None)


class Memory:
    """A stand-in for the engine where the machine's memory is asked: it answers `config find`, `get` and `set` of
    the artifact of the pins from a dictionary, keeps every call, and can refuse a write, fail to read, or raise.
    `folder`: where the data file of the memory would lie (the lock of the number lines lies beside it) - without
    one the stand-in names no file, as an engine object that keeps no such artifact. It also keeps, for every call
    of `get` and `set`, whether the lock of the number lines was held at that moment. `after_get`: what another
    process does right after the n-th read of this one ({n: a function}) - the answer of that read is as before."""

    def __init__(self, folder = None):
        self.data, self.calls, self.sets, self.refuse, self.raises, self.unread = {}, [], [], False, False, False
        self.gets, self.after_get = 0, {}
        self.unread_next = []                               # (whether the next reads fail, one after the other: [False, True] - the second one)
        self.path = str(pathlib.Path(str(folder)) / 'data.json') if folder is not None else None
        self.locked_at = []

    def access(self, request):
        assert request['category'] == 'config' and request['arg1'] == pr.PINS, request
        self.calls.append(request['command'])
        if self.raises:
            raise OSError('made up: the drive does not answer')
        if request['command'] == 'find':
            return {'return': 0, 'artifacts': [{'path': 'made-up'}]}
        if self.path is not None:
            from cmeta.utils import files
            self.locked_at.append(os.path.exists(self.path + pr.NUMBERS_LOCK + files.LOCK_SUFFIX))
        if request['command'] == 'get':
            if self.unread or (self.unread_next and self.unread_next.pop(0)):
                return {'return': 1, 'error': 'made up: cannot be read at this moment'}
            self.gets += 1
            answer = {'return': 0, 'loaded_files': {'data.json': dict({'data': dict(self.data)}, **({'path': self.path} if self.path else {}))}}
            then = self.after_get.pop(self.gets, None)
            if then is not None:
                then()
            return answer
        assert request['command'] == 'set', request
        if self.refuse:
            return {'return': 1, 'error': 'made up: cannot be written at this moment'}
        self.sets.append(dict(request['meta']))
        self.data.update(request['meta'])
        return {'return': 0}


def test_the_line_never_goes_down_nothing_is_asked_where_nothing_is_new_and_what_cannot_be_written_is_tried_again(tmp_path):
    root, key, row = W.make(tmp_path)
    uid, line = row['uid'], pr.LIST_NUMBER + row['uid']
    n = W.from_file(row, key)['serial']
    cm = Memory(tmp_path)
    try:
        pr.seen_number(row, 0)                                  # (opened against its pin on a machine that kept no number)
        assert pr.keep_list_numbers(cm).get(uid) == n and cm.data[line] == str(n) and cm.sets == [{line: str(n)}]
        calls = len(cm.calls)
        assert pr.keep_list_numbers(cm) == {} and len(cm.calls) == calls        # (nothing is new: nothing is asked)
        # a write: the number grows. While the keys are being opened nothing is kept
        pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
        more = W.from_file(row, key)['serial']
        assert more > n
        pr._tls.opening = True
        try:
            assert pr.keep_list_numbers(cm) == {} and len(cm.calls) == calls
        finally:
            pr._tls.opening = False
        # a write that is refused, and an engine that raises: nothing is kept, nothing is raised, and it is tried again
        cm.refuse = True
        assert pr.keep_list_numbers(cm) == {} and cm.data[line] == str(n) and pr.numbers_to_keep().get(uid) == more
        cm.refuse, cm.raises = False, True
        assert pr.keep_list_numbers(cm) == {} and pr.numbers_to_keep().get(uid) == more
        cm.raises = False
        # another process kept a higher number meanwhile: the line stays, and this process takes it as kept
        cm.data[line] = str(more + 5)
        sets = len(cm.sets)
        assert pr.keep_list_numbers(cm) == {} and len(cm.sets) == sets and cm.data[line] == str(more + 5)
        assert uid not in pr.numbers_to_keep()
        # the way back: the list that lies there is taken - its mark beside the number, raised by one
        m = hashlib.sha256((root / pr.LIST_FILE).read_bytes()).hexdigest()
        assert pr.forget_list_number(cm, uid, str(root)) == 'taken' and cm.data[line] == '%d:%s' % (more + 6, m), cm.data[line]
        sets = len(cm.sets)
        assert pr.forget_list_number(cm, uid, str(root)) == 'taken' and len(cm.sets) == sets      # (the same list again: nothing more is written)
        assert (pr.sealed_list(row, key, 'file') or {}).get('serial') == more and pr.older_list(uid) is None
        assert pr.status(str(root), key).get('list_taken_older') == {'number': more, 'seen': more + 6}
        assert uid not in pr.numbers_to_keep() and pr.keep_list_numbers(cm) == {} and len(cm.sets) == sets
        # what is written after it goes on above the number, and the line is a number again
        taken = (root / pr.LIST_FILE).read_bytes()
        pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'more.txt'), b'y\n')
        above = W.from_file(row, key)['serial']
        assert above > more + 6
        # ... and with that higher number seen, the list that was taken is an older one like every other - in this
        # process too, before the line is written
        newest = (root / pr.LIST_FILE).read_bytes()
        (root / pr.LIST_FILE).write_bytes(taken)
        assert pr.sealed_list(row, key, 'file') is None and pr.older_list(uid) == (more, above)
        (root / pr.LIST_FILE).write_bytes(newest)
        assert (pr.sealed_list(row, key, 'file') or {}).get('serial') == above
        assert pr.keep_list_numbers(cm).get(uid) == above and cm.data[line] == str(above)
        assert 'list_taken_older' not in pr.status(str(root), key)
        assert pr.forget_list_number(cm, 'no uid', str(root)) == ''
        cm.refuse = True
        assert pr.forget_list_number(cm, uid, str(root)) is None and cm.data[line] == str(above)       # (not written at this moment: nothing is done)
        # a line that is no number is emptied; where no line is kept, or no list lies in the folder, nothing is done
        cm.refuse = False
        cm.data[line] = 'abc'
        assert pr.forget_list_number(cm, uid, str(root)) == 'emptied' and cm.data[line] == ''
        assert pr.forget_list_number(cm, uid, str(root)) == ''
        cm.data[line] = str(above)
        assert pr.forget_list_number(cm, uid, str(tmp_path / 'no such folder')) == '' and cm.data[line] == str(above)
    finally:
        pr._tls.opening = False
        pr._numbers_kept.pop(uid, None)
        pr._accepted.pop(uid, None)


# --- the second round: the line under a lock of its own, a memory that cannot be read, what the stories did not ask


def test_a_memory_that_cannot_be_read_at_the_end_of_a_call_is_no_empty_memory_nothing_is_written_over(tmp_path):
    """A read of the machine's memory that fails at the end of a call writes nothing: not over a higher number that
    another process kept, not over the line of the way back, not over a line that is no number."""
    root, key, row = W.make(tmp_path)
    uid, line = row['uid'], pr.LIST_NUMBER + row['uid']
    cm = Memory(tmp_path)
    try:
        pr.seen_number(row, 0)
        pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
        more = W.from_file(row, key)['serial']
        for held in (str(more + 5), '%d:%s' % (more + 5, 'a1' * 32), 'abc'):
            pr._numbers_kept[uid] = 0                       # (as this process read it when it opened the repository)
            cm.data[line], cm.unread, cm.sets = held, True, []
            wrote = pr.keep_list_numbers(cm)
            assert wrote == {} and cm.data[line] == held and cm.sets == [], (held[:12], wrote, cm.data[line])
            assert pr.numbers_to_keep().get(uid) == more    # (it is tried again by a later call)
            # ... and where it is the read UNDER the lock that fails (the one that the write is decided on)
            cm.unread, cm.unread_next = False, [False, True]
            wrote = pr.keep_list_numbers(cm)
            assert wrote == {} and cm.data[line] == held and cm.sets == [] and cm.unread_next == [], (held[:12], wrote, cm.data[line])
        # ... and read, none of the three is written over either
        for held in (str(more + 5), '%d:%s' % (more + 5, 'a1' * 32), 'abc'):
            pr._numbers_kept[uid] = 0
            cm.data[line], cm.unread, cm.sets = held, False, []
            wrote = pr.keep_list_numbers(cm)
            assert wrote == {} and cm.data[line] == held and cm.sets == [], (held[:12], wrote)
        # the way back with a memory that cannot be read - at its first read, or under the lock: nothing is done, and
        # the command is told so
        cm.data[line], cm.unread = str(more + 5), True
        assert pr.forget_list_number(cm, uid, str(root)) is None and cm.data[line] == str(more + 5) and cm.sets == []
        cm.unread, cm.unread_next = False, [False, True]
        assert pr.forget_list_number(cm, uid, str(root)) is None and cm.data[line] == str(more + 5) and cm.sets == []
        assert cm.unread_next == []
    finally:
        pr._numbers_kept.pop(uid, None)
        pr._accepted.pop(uid, None)


def test_a_line_that_became_no_number_while_a_command_ran_is_left_as_it_is(tmp_path):
    root, key, row = W.make(tmp_path)
    uid, line = row['uid'], pr.LIST_NUMBER + row['uid']
    cm = Memory(tmp_path)
    try:
        pr.seen_number(row, 0)
        assert W.from_file(row, key) is not None
        cm.data[line] = 'abc'                               # (a hand wrote it after this process opened the repository)
        wrote = pr.keep_list_numbers(cm)
        assert wrote == {} and cm.data[line] == 'abc' and cm.sets == [], (wrote, cm.data[line], cm.sets)
    finally:
        pr._numbers_kept.pop(uid, None)


def test_what_is_written_is_decided_by_the_read_under_the_lock(tmp_path):
    """Between a command's read of the line before the lock and its read under it, another process keeps a HIGHER
    number: the keeping writes nothing over it, and the way back raises THAT number by one. A line that became no
    number between the two reads is left as it is."""
    root, key, row = W.make(tmp_path)
    uid, line = row['uid'], pr.LIST_NUMBER + row['uid']
    cm = Memory(tmp_path)
    try:
        pr.seen_number(row, 0)
        pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
        more = W.from_file(row, key)['serial']
        # the keeping: the line held a lower number at the first read, and holds a higher one under the lock
        cm.data[line] = '1'
        cm.after_get = {1: lambda: cm.data.__setitem__(line, str(more + 5))}
        assert pr.keep_list_numbers(cm) == {} and cm.data[line] == str(more + 5) and cm.sets == [], (cm.data[line], cm.sets)
        assert cm.calls == ['get', 'get'] and cm.after_get == {} and cm.locked_at == [False, True]
        # ... and a line that became no number between the two reads is left as it is
        pr._numbers_kept[uid] = 0
        cm.data[line], cm.gets = '1', 0
        cm.after_get = {1: lambda: cm.data.__setitem__(line, 'abc')}
        assert pr.keep_list_numbers(cm) == {} and cm.data[line] == 'abc' and cm.sets == [] and cm.after_get == {}
        # the way back: a command kept a higher number between its two reads - THAT number is raised by one
        n = W.from_file(row, key)['serial']
        cm.data[line], cm.gets, cm.calls = str(n), 0, []
        cm.after_get = {1: lambda: cm.data.__setitem__(line, str(n + 4))}
        assert pr.forget_list_number(cm, uid, str(root)) == 'taken' and cm.after_get == {}
        assert cm.data[line] == '%d:%s' % (n + 5, mark(root)) and cm.calls == ['find', 'get', 'get', 'set'], (cm.data[line][:24], cm.calls)
    finally:
        pr._numbers_kept.pop(uid, None)
        pr._accepted.pop(uid, None)


def test_the_line_is_read_again_and_written_under_a_lock_of_its_own(tmp_path, monkeypatch):
    """Every writer of a number line reads the line again and writes it under ONE lock (a lock file beside the data
    file of the machine's memory, there only while the line is written). While another writer holds it, nothing is
    written - by the keeping (a later call keeps the number) and by the way back (the command says so)."""
    from cmeta.utils import files
    root, key, row = W.make(tmp_path)
    uid, line = row['uid'], pr.LIST_NUMBER + row['uid']
    cm = Memory(tmp_path)
    lock_file = cm.path + pr.NUMBERS_LOCK + files.LOCK_SUFFIX
    try:
        pr.seen_number(row, 0)
        n = W.from_file(row, key)['serial']
        assert pr.keep_list_numbers(cm).get(uid) == n
        # the line was read BEFORE the lock (where the file lies) and AGAIN under it, and written under it
        assert cm.calls == ['get', 'get', 'set'] and cm.locked_at == [False, True, True], (cm.calls, cm.locked_at)
        assert not os.path.exists(lock_file)                # (the lock is let go, and its file with it)
        # another writer holds the lock: the keeping writes nothing, and nothing is raised
        pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
        more = W.from_file(row, key)['serial']
        monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '1')
        held = files.lock_path(cm.path + pr.NUMBERS_LOCK)
        assert held['return'] == 0, held
        try:
            sets = len(cm.sets)
            assert pr.keep_list_numbers(cm) == {} and len(cm.sets) == sets and cm.data[line] == str(n)
            assert pr.numbers_to_keep().get(uid) == more
            # ... and the way back does nothing, and answers that it could not be done at this moment
            assert pr.forget_list_number(cm, uid, str(root)) is None and len(cm.sets) == sets and cm.data[line] == str(n)
        finally:
            files.unlock_path(cm.path + pr.NUMBERS_LOCK, held['file_lock'])
        # the lock is free again: the number is kept by the next call
        assert pr.keep_list_numbers(cm).get(uid) == more and cm.data[line] == str(more)
        # an engine object that names no file of the memory: nothing is written (no lock can be taken)
        nowhere = Memory()
        pr._numbers_kept[uid] = 0
        assert pr.keep_list_numbers(nowhere) == {} and nowhere.sets == []
    finally:
        pr._numbers_kept.pop(uid, None)
        pr._accepted.pop(uid, None)


SLOW_END = '''
import os, sys, time
from cmeta import CMeta
from cmeta import protected as pr
at_the_write, go_on = sys.argv[1], sys.argv[2]
cm = CMeta()
real = cm.access

def slow(request):
    # (the engine's own code; only its timing is held: this command waits between its read of the machine's line
    # and its write of it)
    if getattr(pr._tls, 'keeping', False) and isinstance(request, dict) and request.get('category') == 'config' and request.get('command') == 'set':
        with open(at_the_write, 'w') as f:
            f.write('here')
        since = time.time()
        while not os.path.exists(go_on) and time.time() - since < 120:
            time.sleep(0.05)
    return real(request)

cm.access = slow
r = cm.access({'category': 'demo.person', 'command': 'update', 'arg1': 'p1', 'meta': {'note': 'written by the command whose end is slow'}, 'con': False})
sys.stdout.write('SLOW rc %s %s' % (r.get('return'), str(r.get('error') or '')[:200]))
'''


def test_two_commands_that_end_at_the_same_moment_leave_the_higher_of_their_two_numbers(tmp_path):
    """A command whose end is slow - it has read the machine's line and has not written it yet - and a second command
    that writes the list meanwhile: the second waits with its number until the first has written, and the line holds
    the HIGHER number in the end. The state that the slower command saw last, put back whole, is an older one."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn')
    team = folders['r-team']
    n0 = number(nobody, team)
    assert kept(tmp_path)[1] == str(n0)
    at_the_write, go_on = tmp_path / 'at-the-write', tmp_path / 'go-on'
    slow = subprocess.Popen([sys.executable, '-B', '-c', SLOW_END, str(at_the_write), str(go_on)], stdin = subprocess.DEVNULL,
                            stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = holder.env())
    fast = None
    try:
        since = time.time()
        while not at_the_write.exists() and slow.poll() is None and time.time() - since < 300:
            time.sleep(0.1)
        assert at_the_write.exists(), 'the slow command did not come to its write of the line'
        n1, state1 = number(nobody, team), U.files_of(team)             # (what the slow command wrote, and saw last)
        assert n1 > n0 and kept(tmp_path)[1] == str(n0)
        # a second command of the same machine writes the list meanwhile ...
        fast = subprocess.Popen([sys.executable, '-B', '-m', 'cmeta', 'demo.person', 'update', 'p2', '--meta.note=a fast command', '-q'],
                                stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = holder.env())
        since = time.time()
        while number(nobody, team) == n1 and fast.poll() is None and time.time() - since < 300:
            time.sleep(0.2)
        n3 = number(nobody, team)
        assert n3 > n1, (n1, n3)
        # ... and does not write its number while the first one is between its read and its write
        time.sleep(3)
        assert fast.poll() is None and kept(tmp_path)[1] == str(n0), (fast.poll(), kept(tmp_path)[1])
    finally:
        go_on.write_text('go')
        said_slow = slow.communicate(timeout = 300)[0].decode('utf-8', 'replace')
        said_fast = fast.communicate(timeout = 300)[0].decode('utf-8', 'replace') if fast is not None else ''
    assert 'SLOW rc 0' in said_slow and fast.returncode == 0, (said_slow[-600:], said_fast[-600:])
    assert kept(tmp_path)[1] == str(n3), (n0, n1, n3, kept(tmp_path)[1])
    # the state of the slower command's write, put back whole: an older one for this machine
    put_back(team, state1)
    b = U.asked(holder, 'demo.person', 'load', 'p2')
    assert b['names'] == [] and OLDER in b['said'] and 'has the number %d' % n1 in b['said'] and 'saw the number %d' % n3 in b['said'], b
    assert kept(tmp_path)[1] == str(n3)


FORGET_SCOPED = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
r = cm.access({'category': 'protection', 'command': 'forget', 'arg1': sys.argv[1], 'list_number': True, 'con': False, 'hide_repos': sys.argv[2]})
print('SCOPED ' + json.dumps({'rc': r.get('return'), 'error': str(r.get('error') or '')[:300], 'list_number': r.get('list_number')}))
'''


def test_status_says_the_older_list_itself_and_the_way_back_goes_by_what_the_machine_keeps_for_the_folder(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    left = U.files_of(team)
    put_back(team, before)
    # status of a shell that opens nothing by itself: the sentence is its own (no warning of a command line before it)
    rc, a, said = nobody.answer('protection', 'status', 'r-team', '--unattended')
    st = a.get('status') or {}
    assert rc == 0 and st.get('list_older') == {'number': first, 'seen': newer}, said[-900:]
    assert OLDER in said and THE_WAY in said and 'has the number %d' % first in said and 'saw the number %d' % newer in said, said[-900:]
    assert 'let the next write be a command of this shell' in said, said[-900:]
    # the way back asked by a call that was given a scope (and no keys): refused, nothing is written
    was = kept(tmp_path)
    rc, said = nobody.run(['-c', FORGET_SCOPED, 'r-team', 'r-open'])
    line = [x for x in said.splitlines() if x.startswith('SCOPED ')]
    assert line, said[-600:]
    x = json.loads(line[-1][7:])
    assert x['rc'] == 1 and 'from a shell' in x['error'], x
    assert kept(tmp_path) == was
    # unprotect of the older state: refused, and nothing is written
    rc, a, said = nobody.answer('protection', 'unprotect', 'r-team', '--unattended')
    assert rc != 0 and U.files_of(team) == before and kept(tmp_path) == was, said[-900:]
    # somebody who writes the folder changed the UID of its _cmr.yaml: the way back goes by the UID that the MACHINE
    # keeps for the folder - and touches nothing else that the machine keeps
    memory_was = json.loads(kept(tmp_path)[0][0].decode('utf-8'))
    lists_were = [p.read_bytes() for p in (tmp_path / 'home').rglob('repos.json')]
    cmr = (team / '_cmr.yaml').read_bytes()
    assert U.TEAM_UID.encode() in cmr
    (team / '_cmr.yaml').write_bytes(cmr.replace(U.TEAM_UID.encode(), b'f' * 16))
    rc, a, said = nobody.answer('protection', 'forget', str(team), THE_WAY)
    (team / '_cmr.yaml').write_bytes(cmr)
    assert rc == 0 and a.get('list_number') == 'taken', said[-900:]
    assert 'let the next write be a command of this shell' in said, said[-900:]
    assert kept(tmp_path)[1] == '%d:%s' % (newer + 1, mark(team)), kept(tmp_path)[1]
    memory_now = json.loads(kept(tmp_path)[0][0].decode('utf-8'))
    assert {k: v for k, v in memory_now.items() if k != LINE} == {k: v for k, v in memory_was.items() if k != LINE}
    assert [p.read_bytes() for p in (tmp_path / 'home').rglob('repos.json')] == lists_were
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['rc'] == 0 and b['names'] == [U.REAL] and OLDER not in b['said'], b
    # the state that was left, put back: an older one now. The holder's word says both numbers the right way round
    put_back(team, left)
    rc, a, said = nobody.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert rc == 0 and a.get('list_anew') is True, said[-1200:]
    assert '(the number %d) than this machine saw (%d)' % (newer, newer + 1) in said, said[-1200:]
    assert number(nobody, team) > newer + 1


def test_the_way_back_asked_for_a_folder_whose_file_names_another_repository_takes_no_list_of_that_repository(tmp_path):
    """Somebody who writes TWO folders of the home and holds no key makes the plain repository name the UID of the
    sealed-only one, and lays a copy of ITS older list there. The owner's way back, asked for the plain folder, goes
    by what the home REGISTERED that folder as: nothing of the other repository is taken."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn')
    team, plain = folders['r-team'], folders['r-open']
    first, before = number(nobody, team), U.files_of(team)
    a = U.asked(holder, 'demo.person', 'update', 'p1', '--meta.note=written after the older state', '-q')
    assert a['rc'] == 0, a
    newer = number(nobody, team)
    was = kept(tmp_path)
    assert newer > first and was[1] == str(newer)
    cmr = (plain / '_cmr.yaml').read_bytes()
    assert U.OPEN_UID.encode() in cmr
    (plain / '_cmr.yaml').write_bytes(cmr.replace(U.OPEN_UID.encode(), U.TEAM_UID.encode()))
    (plain / pr.LIST_FILE).write_bytes(before[pr.LIST_FILE])
    try:
        rc, a, said = nobody.answer('protection', 'forget', str(plain), THE_WAY)
    finally:
        (plain / '_cmr.yaml').write_bytes(cmr)
        (plain / pr.LIST_FILE).unlink()
    assert rc == 0 and not a.get('list_number'), said[-900:]
    assert kept(tmp_path) == was, kept(tmp_path)[1]
    # the older state of the sealed-only repository, put back whole: refused as before
    put_back(team, before)
    b = U.asked(holder, 'demo.person', 'load', 'p1')
    assert b['names'] == [] and OLDER in b['said'], b


CUT_CALL = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
real = cm._access_scoped

def cut(request):
    r = real(request)
    if not pr.opening() and getattr(pr._tls, 'depth', 0) == 1 and isinstance(request, dict) and request.get('command') == 'update':
        raise KeyboardInterrupt('made up: the call is cut after its write')
    return r

cm._access_scoped = cut
try:
    cm.access({'category': 'demo.person', 'command': 'update', 'arg1': 'p1', 'meta': {'note': 'written by a call that is cut'}, 'con': False})
    sys.stdout.write('CUT nothing was raised')
except KeyboardInterrupt:
    sys.stdout.write('CUT raised')
'''

OWN_KEYS = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm))
before = len(pr.keys() or {})
r = cm.access({'category': 'demo.person', 'command': 'update', 'arg1': 'p2', 'meta': {'note': 'written by a program that set its keys'}, 'con': False})
after = pr.keys()
print('KEYS ' + json.dumps({'rc': r.get('return'), 'error': str(r.get('error') or '')[:200], 'before': before,
                            'after': None if after is None else len(after), 'opening': bool(pr.opening())}))
'''


def test_a_call_that_is_cut_keeps_its_number_and_the_keeping_leaves_the_thread_its_keys(tmp_path):
    nobody, holder, team, before, first, newer = made_and_written(tmp_path)
    assert kept(tmp_path)[1] == str(newer)
    # an outermost call that is cut after its command wrote the list (a KeyboardInterrupt): the number is kept
    rc, said = holder.run(['-c', CUT_CALL])
    assert 'CUT raised' in said, said[-900:]
    cut = number(nobody, team)
    assert cut > newer and kept(tmp_path)[1] == str(cut), (newer, cut, kept(tmp_path)[1])
    # a program that set the keys of its thread itself: after an outermost call that wrote, it still holds them
    rc, said = nobody.run(['-c', OWN_KEYS])
    line = [x for x in said.splitlines() if x.startswith('KEYS ')]
    assert line, said[-600:]
    x = json.loads(line[-1][5:])
    again = number(nobody, team)
    assert x['rc'] == 0 and again > cut and kept(tmp_path)[1] == str(again), (x, cut, again, kept(tmp_path)[1])
    assert x['before'] == 1 and x['after'] == 1 and x['opening'] is False, x
