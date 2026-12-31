"""
A new repository key (cx protection rekey), asked of the functions of the core (cmeta/protected.py) themselves: every
place where a mistake would lose something. The command, and a command that is killed, are told in
test_protected_rekey.py and test_protected_rekey_cut.py; here the steps run in this process, so that each of them can be
looked at, refused or upset by itself.

What must hold, whatever happens at a step:

- a reader that takes the key which the key file IN PLACE seals reads every file, to the byte, with nothing in between;
- no clear byte of a sealed file is ever on the drive, under any name;
- the sealed file of before is replaced only by one that was read back and opens; the copy of the key file of before goes
  only when every sealed file in place opens with the new key - so that nothing which opens with the key of before
  alone is left without it;
- what another program does to the folder meanwhile - it takes a file away, brings one back, has one open, damages one -
  loses nothing: it is put right, or the place is named and everything that is needed for it stays;
- a writer that holds the key of before writes nothing once the new key is in force;
- once it has ended, the key of before opens no byte of the folder.

Made-up names, throwaway keys.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import errno
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys

import pytest

from cmeta import protected as pr

if not pr.sodium_ok():
    pytest.skip('no libsodium on this Python', allow_module_level = True)

SUFFIX = pr.SUFFIX
STRICT = pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'not sealed-only'])
CLEAR = {'demo.person/p1/_desc.yaml': b'about: the made-up person p1\n',
         'demo.person/p2/_desc.yaml': b'about: the made-up person p2\n',
         'demo.person/p1/ck/20261201/facts.yaml': b'answer: 41\n',
         'demo.person/p1/files/deep/er/picture.bin': bytes(range(256)) * 40,
         'README.md': b'a made-up repository\n'}


def write(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(data)


class Box:
    """A made-up repository in this process: its folder, the key it was sealed with, and one reader - a team's key, by
    which a key file is opened with no artifact and no home."""

    def __init__(self, box, strict):
        self.strict, self.root = strict, box / 'r-unit'
        self.uid = os.urandom(8).hex()                   # (a UID of its own: the number of a list only grows in a process)
        root = self.root
        write(root / '_cmr.yaml', ('artifact: r-unit,%s\ncategory: repo,f4f792ab40c7498f\nprotected:\n  key_file: _cmr.protected.fpk\n%s'
                                   % (self.uid, '  sealed_only: yes\n' if strict else '')).encode())
        for n, alias in enumerate(('p1', 'p2')):
            write(root / 'demo.person' / alias / '_cmeta.yaml',
                  ('artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up %s\n'
                   % (alias, '%016x' % (0xa1b2c3d4e5f60000 + n), alias)).encode())
        for place, data in CLEAR.items():
            write(root / place, data)
        P, S = pr.P(), pr.sodium()
        self.team, self.old, self.new = P.new_key(), P.new_key(), P.new_key()
        self.readers = [{'key': 't-team,00000000000000aa', 'kind': 'team', 'who': 'a made-up team', 'public': P.team_pair(S, self.team)[0]}]
        pr.write_key_file(str(root), self.readers, self.old, self.uid)
        assert pr.seal_repository(str(root), self.old, anew = True) == len(CLEAR) + 2
        self.row = pr._row_at(str(root))
        self.places = sorted(place for _, place in pr._rekey_items(str(root)))
        self.clear = {p: pr._opened(self.row, str(root / p), self.old) for p in self.places}
        assert all(self.clear[p] == data for p, data in CLEAR.items()) and len(self.places) == len(CLEAR) + 2
        self.before = self.tree()

    def tree(self):
        return {str(p.relative_to(self.root)).replace(os.sep, '/'): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(self.root.rglob('*')) if p.is_file()}

    def sealed(self, place):
        return self.root / (place + SUFFIX)

    def twin(self, place):
        return self.root / pr.REKEY_FOLDER / (place + SUFFIX)

    def key_in_place(self):
        """The key that the key file in place seals - as a reader takes it."""
        return pr.open_key_file_with_team(str(self.root), self.team, self.uid)

    def reads(self):
        """What a reader of this moment reads: every place, with the key that the key file in place seals - nothing kept
        of a look before."""
        pr.forget()
        key = self.key_in_place()
        return {p: pr._opened(self.row, str(self.root / p), key) if pr._view(self.row, key, str(self.root / p)) == 'sealed' else None
                for p in self.places}

    def begin(self):
        with pr.turn(str(self.root)):
            pr.rekey_begin(str(self.root), self.readers, self.new, self.uid, {'key_number': 2, 'key_since': '2026-12-28T00:00:00Z'})

    def stage(self):
        with pr.turn(str(self.root)):
            return pr.rekey_stage(str(self.root), self.row, self.old, self.new)

    def flip(self):
        with pr.turn(str(self.root)):
            pr.rekey_flip(str(self.root), self.row, self.new)

    def finish(self, old = True):
        with pr.turn(str(self.root)):
            return pr.rekey_finish(str(self.root), self.row, self.new, old_key = self.old if old is True else old)

    def undo(self):
        with pr.turn(str(self.root)):
            return pr.rekey_undo(str(self.root))

    def to_force(self):
        self.begin()
        self.stage()
        self.flip()

    def go_on(self):
        """What a next command does: it goes on from what the folder says - with the new key alone once that is in force."""
        state = pr.rekey_state(str(self.root))
        if not state:
            self.begin()
        if state in ('', 'staging'):
            self.stage()
            self.flip()
        return self.finish(old = None)

    def opened_by(self, key):
        """How many files of the folder a key opens - every file there, at every place that the repository has or that the
        engine's own files are bound to, and with no place said: what somebody who kept the key can try."""
        return len([p for p in self.root.rglob('*') if p.is_file() and self.opens(p.read_bytes(), key)])

    def opens(self, blob, key):
        for place in [None] + self.places + [pr.LIST_PLACE, pr.REKEY_PLAN, pr.REKEY_BEFORE]:
            try:
                pr.P().unseal(blob, key, place = place, sodium = pr.sodium())
                return True
            except Exception:
                pass
        return False

    def ended(self):
        """At rest under the new key: every file reads as before, nothing of the work is left, and the key of before opens
        nothing that lies there."""
        now = self.tree()
        assert pr.rekey_state(str(self.root)) == '' and sorted(now) == sorted(self.before), sorted(set(now) ^ set(self.before))
        assert self.key_in_place() == self.new and self.reads() == self.clear
        assert {p: d for p, d in now.items() if not p.endswith(SUFFIX)} == {p: d for p, d in self.before.items() if not p.endswith(SUFFIX)}
        assert self.opened_by(self.old) == 0 and self.opened_by(self.new) == len(self.places) + bool(self.strict)
        st = pr.status(str(self.root), self.new, self.row)
        assert not [w for w in ('not_opening', 'waiting', 'not_listed', 'other_bytes', 'gone', 'meta_changed', 'meta_not_vouched') if st.get(w)], st
        return True

    def clear_bytes_on_the_drive(self):
        """The files of the folder that hold clear bytes of a sealed file, whole."""
        return [str(p) for p in self.root.rglob('*') if p.is_file() and p.name != pr.LIST_LOCK and p.read_bytes() in self.clear.values()]


class Another(Exception):
    """What a step is made to raise that is no error of the drive."""


def at_each_step(monkeypatch, then):
    """`then(name of the step, 'before' or 'after')` around every step of the work that changes the folder."""
    move, remove = pr._rekey_move, pr._rekey_remove

    def move_(src, dst, what):
        then(what, 'before')
        move(src, dst, what)
        then(what, 'after')

    def remove_(path, what):
        then('remove-' + what, 'before')
        remove(path, what)
        then('remove-' + what, 'after')

    monkeypatch.setattr(pr, '_rekey_move', move_)
    monkeypatch.setattr(pr, '_rekey_remove', remove_)


# ----------------------------------------------------------------------------- every moment, every step

@STRICT
def test_at_every_step_a_reader_reads_every_file_and_no_clear_byte_is_on_the_drive(tmp_path, monkeypatch, strict):
    b, seen = Box(tmp_path, strict), []

    def look(what, when):
        in_force = b.key_in_place()
        assert b.reads() == b.clear, (what, when)
        assert (in_force == b.new) == (pr.rekey_state(str(b.root)) == 'in force') or not pr.rekey_state(str(b.root)), (what, when)
        assert b.clear_bytes_on_the_drive() == [], (what, when)
        seen.append((what, when, in_force == b.new))

    at_each_step(monkeypatch, look)
    b.to_force()
    assert b.finish()['ended'] is True and b.ended()
    steps = [w for w, when, _ in seen if when == 'after']
    n = len(b.places)
    assert steps == (['before', 'begin'] + ['twin'] * n + (['list'] if strict else ['remove-twin']) + ['plan', 'flip'] +
                     (['place_list'] if strict else []) + ['place'] * n + ['remove-before', 'remove-plan']), steps
    # the new key is the one in force from the flip on, and never before
    at = [i for i, (w, when, new) in enumerate(seen) if (w, when) == ('flip', 'after')][0]
    assert [new for _, _, new in seen] == [False] * at + [True] * (len(seen) - at)


@STRICT
def test_a_step_that_fails_loses_nothing_and_a_second_run_ends_the_work_or_takes_it_back(tmp_path, monkeypatch, strict):
    """A full drive, a drive that is gone: an error at each step in turn - and a program that is stopped there by
    something that is no error of the drive."""
    b = Box(tmp_path / 'one', strict)
    kept = tmp_path / 'kept'
    shutil.copytree(str(b.root), str(kept))
    n = len(b.places)
    todo = [('before', 1), ('begin', 1)] + [('twin', i) for i in range(1, n + 1)] + ([('list', 1)] if strict else []) + \
           [('plan', 1), ('flip', 1)] + ([('place_list', 1)] if strict else []) + [('place', i) for i in range(1, n + 1)] + \
           [('remove-before', 1), ('remove-plan', 1)]
    for what, nth in todo:
        for when in ('before', 'after'):
            for error in (OSError(errno.ENOSPC, 'made up: the drive is full'), Another('made up: stopped')):
                shutil.rmtree(str(b.root))
                shutil.copytree(str(kept), str(b.root))
                pr._serials.clear(), pr._lists.clear(), pr.forget()      # (as a process of its own begins)
                reached = [0]

                def stop(step, moment):
                    reached[0] += step == what and moment == when
                    if step == what and moment == when and reached[0] == nth:
                        raise error

                why = (what, nth, when, type(error).__name__)
                with monkeypatch.context() as m:
                    at_each_step(m, stop)
                    done = None
                    try:
                        b.to_force()
                        done = b.finish()
                    except (OSError, Another):
                        pass
                assert reached[0] >= nth, why
                pr._serials.clear(), pr._lists.clear()
                assert b.reads() == b.clear and b.clear_bytes_on_the_drive() == [], why
                state = pr.rekey_state(str(b.root))
                if done is not None:
                    # (a file that could not be put in place: named, and everything that it needs is there)
                    assert state == 'in force' and not done['ended'] and list(done['left'].values()) == ['held'], (why, done)
                if state in ('', 'staging') and b.key_in_place() == b.old:
                    # taken back: byte for byte what it was
                    shutil.rmtree(str(tmp_path / 'cut'), ignore_errors = True)
                    shutil.copytree(str(b.root), str(tmp_path / 'cut'))
                    if state:
                        assert b.undo() is True, why
                    assert pr.rekey_swept(str(b.root)) == [] and b.tree() == b.before and b.reads() == b.clear, why
                    shutil.rmtree(str(b.root))
                    shutil.copytree(str(tmp_path / 'cut'), str(b.root))
                    pr._serials.clear(), pr._lists.clear()
                pr.rekey_swept(str(b.root))
                if state or b.key_in_place() == b.old:
                    done = b.go_on()
                    assert done['ended'] is True and not done['left'], (why, done)
                assert b.ended(), why


@STRICT
def test_a_reader_that_looked_at_the_file_of_before_reads_when_the_work_ends_in_between(tmp_path, monkeypatch, strict):
    """Between a reader's look at the file in place and its look at the folder of the work every file goes into its place
    and that folder goes: the reader looks again."""
    b, place = Box(tmp_path, strict), 'demo.person/p1/_desc.yaml'
    b.to_force()
    real, fired = pr._read, []

    def read(path, patient = True):
        data = real(path, patient)
        if os.path.normcase(str(path)) == os.path.normcase(str(b.sealed(place))) and not fired:
            fired.append(1)
            assert b.finish()['ended'] is True
        return data

    pr.forget()
    with monkeypatch.context() as m:
        m.setattr(pr, '_read', read)
        assert pr._opened(b.row, str(b.root / place), b.new) == b.clear[place]
    assert fired == [1] and b.ended()


# ----------------------------------------------------------------------------- a program that has a file open (Windows)

class Held:
    """A file that another program has open - on Windows a file that is open without "delete" shared is replaced by
    nobody; `share`: 3 - others read and write it, 0 - it has the file for itself."""

    def __init__(self, path, share = 3):
        import ctypes
        from ctypes import wintypes
        self._k = ctypes.WinDLL('kernel32', use_last_error = True)
        self._k.CreateFileW.restype = wintypes.HANDLE
        self._k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        self._k.CloseHandle.argtypes = [wintypes.HANDLE]
        self._h = self._k.CreateFileW(str(path), 0x80000000, share, None, 3, 0x80, None)
        assert self._h not in (None, wintypes.HANDLE(-1).value), 'the file is not held: %d' % ctypes.get_last_error()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self._k.CloseHandle(self._h)


windows = pytest.mark.skipif(sys.platform != 'win32', reason = 'a file that somebody has open is replaced on this system')


@windows
@STRICT
@pytest.mark.parametrize('share', [3, 0], ids = ['others read it', 'for itself'])
def test_a_file_that_another_program_has_open_is_named_and_waits_and_the_next_run_puts_it_in_place(tmp_path, monkeypatch, strict, share):
    b, held = Box(tmp_path, strict), 'demo.person/p1/ck/20261201/facts.yaml'
    monkeypatch.setattr(pr, 'REKEY_PATIENCE', 0.3)
    b.to_force()
    with Held(b.sealed(held), share):
        done = b.finish()
        assert done['left'] == {held: 'held' if share else 'not read'} and not done['ended'] and done['placed'] == len(b.places) - 1, done
        assert pr.rekey_state(str(b.root)) == 'in force' and (b.root / pr.REKEY_FOLDER / (pr.REKEY_BEFORE + SUFFIX)).is_file()
        # every file is read - the held one where it waits
        if share:
            assert b.reads() == b.clear
        else:
            pr.forget()
            assert pr._opened(b.row, str(b.root / b.places[0]), b.new) == b.clear[b.places[0]]
    assert b.reads() == b.clear
    done = b.finish(old = None)
    assert done['ended'] is True and done['placed'] == 1 and b.ended()


@windows
@STRICT
def test_a_file_that_cannot_be_read_while_the_files_are_sealed_again_stops_the_work_with_nothing_changed(tmp_path, strict):
    b = Box(tmp_path, strict)
    b.begin()
    with Held(b.sealed('demo.person/p2/_desc.yaml'), 0):
        with pytest.raises(OSError):
            b.stage()
        with pytest.raises(pr.Refused):
            b.flip()
    assert pr.rekey_state(str(b.root)) == 'staging' and b.key_in_place() == b.old and b.reads() == b.clear
    assert b.undo() is True and b.tree() == b.before


@windows
@STRICT
def test_a_key_file_or_a_list_that_another_program_has_open_keeps_the_new_key_waiting(tmp_path, monkeypatch, strict):
    b = Box(tmp_path, strict)
    monkeypatch.setattr(pr, 'REKEY_PATIENCE', 0.3)
    b.begin()
    b.stage()
    with Held(b.root / pr.KEY_FILE):
        with pytest.raises(PermissionError):
            b.flip()
        assert pr.rekey_state(str(b.root)) == 'staging' and b.key_in_place() == b.old and b.reads() == b.clear
    b.flip()
    if strict:
        with Held(b.root / pr.LIST_FILE):
            done = b.finish()
            assert done['left'] == {pr.LIST_PLACE: 'held'} and done['placed'] == len(b.places) and not done['ended'], done
            assert b.reads() == b.clear
    assert b.finish()['ended'] is True and b.ended()


# ----------------------------------------------------------------------------- what the drive has no room for, what cannot be listed

@STRICT
def test_a_drive_without_the_room_for_a_second_copy_is_told_first(tmp_path, monkeypatch, strict):
    b = Box(tmp_path, strict)
    b.begin()
    real = shutil.disk_usage
    monkeypatch.setattr(shutil, 'disk_usage', lambda p: type(real(p))(10 ** 9, 10 ** 9 - 1000, 1000))
    with pytest.raises(pr.Refused, match = 'MB free'):
        b.stage()
    assert pr._rekey_twins(str(b.root)) == [] and b.reads() == b.clear
    assert b.undo() is True and b.tree() == b.before


@STRICT
def test_a_folder_that_cannot_be_listed_is_not_left_out_in_silence(tmp_path, monkeypatch, strict):
    """The sealed files in it would not be sealed again, and nobody would open them under the new key."""
    b, real = Box(tmp_path, strict), os.scandir
    closed = os.path.normcase(str(b.root / 'demo.person' / 'p1' / 'files'))

    def scandir(path = '.'):
        if os.path.normcase(str(path)) == closed:
            raise PermissionError(13, 'made up: no right to list it', str(path))
        return real(path)

    b.begin()
    with monkeypatch.context() as m:
        m.setattr(os, 'scandir', scandir)
        with pytest.raises((PermissionError, pr.Refused)):
            b.stage()
        with pytest.raises(pr.Refused):
            b.flip()
    assert b.key_in_place() == b.old and b.reads() == b.clear
    b.stage()
    b.flip()
    # ... nor at the end, when every file is looked at in its place: the key file of before stays
    with monkeypatch.context() as m:
        m.setattr(os, 'scandir', scandir)
        with pytest.raises(PermissionError):
            b.finish()
    assert pr.rekey_state(str(b.root)) == 'in force' and (b.root / pr.REKEY_FOLDER / (pr.REKEY_BEFORE + SUFFIX)).is_file()
    assert b.finish()['ended'] is True and b.ended()


# ----------------------------------------------------------------------------- a program that changes the folder meanwhile

@STRICT
def test_a_file_sealed_again_that_is_damaged_before_the_new_key_is_in_force_is_sealed_again(tmp_path, monkeypatch, strict):
    b, place, once = Box(tmp_path, strict), 'demo.person/p1/_desc.yaml', []

    def damage(what, when):
        if (what, when) == ('twin', 'after') and len(pr._rekey_twins(str(b.root))) == len(b.places) and not once:
            once.append(1)
            b.twin(place).write_bytes(b.twin(place).read_bytes()[:-7] + b'damaged')

    b.begin()
    with monkeypatch.context() as m:
        at_each_step(m, damage)
        b.stage()
    assert once == [1]
    b.flip()
    assert b.reads() == b.clear
    assert b.finish()['ended'] is True and b.ended()


@STRICT
@pytest.mark.parametrize('how', ['damaged', 'gone'])
def test_a_file_sealed_again_that_is_lost_once_the_new_key_is_in_force_is_made_again_from_the_one_of_before(tmp_path, strict, how):
    """The file in place is still the one of before, and its key is in the copy of the key file of before: nothing is
    lost while the work keeps that copy - and it keeps it until every file in place opens with the new key."""
    b, place = Box(tmp_path, strict), 'demo.person/p1/_desc.yaml'
    b.to_force()
    if how == 'gone':
        b.twin(place).unlink()
    else:
        b.twin(place).write_bytes(b'damaged')
    done = b.finish(old = None)                          # (a run that holds the new key alone)
    assert not done['ended'] and list(done['left']) == [place] and done['placed'] == len(b.places) - 1, done
    assert (b.root / pr.REKEY_FOLDER / (pr.REKEY_BEFORE + SUFFIX)).is_file() and pr.rekey_state(str(b.root)) == 'in force'
    # another key than the one that the plan names is not taken for the key of before
    assert list(b.finish(old = pr.P().new_key())['left']) == [place]
    done = b.finish()                                    # (one that holds the key of before too)
    assert done['ended'] is True and done['late'] == 1 and b.ended(), done


@STRICT
def test_a_file_that_was_taken_away_while_the_work_ran_is_there_again(tmp_path, strict):
    b, place = Box(tmp_path, strict), 'demo.person/p1/files/deep/er/picture.bin'
    b.to_force()
    shutil.rmtree(str(b.root / 'demo.person' / 'p1' / 'files'))
    done = b.finish()
    assert done['ended'] is True and done['back'] == [place] and b.ended(), done


@STRICT
def test_a_file_of_the_key_of_before_that_came_while_the_work_ran_is_not_lost(tmp_path, strict):
    """A program that writes the folder without the engine - a sync that brings a file that another holder sealed: at a
    new place, and in the place of a file that was sealed again already."""
    b = Box(tmp_path, strict)
    new, known = 'demo.person/p2/from-a-sync.yaml', 'demo.person/p2/_desc.yaml'
    b.to_force()
    for place, data in ((new, b'came: with a sync\n'), (known, b'about: written by another holder meanwhile\n')):
        write(b.sealed(place), pr.P().seal(data, b.old, place = place, sodium = pr.sodium()))
    done = b.finish()
    if strict:
        # nothing that the sealed list does not name is taken for the repository's own: the places are named, the files
        # stay as they are, and so does what is needed to open them - until somebody took them out
        assert done['left'] == {new: 'changed', known: 'changed'} and not done['ended'], done
        assert pr._opened(b.row, str(b.root / known), b.new) == b.clear[known]
        b.sealed(new).unlink(), b.sealed(known).unlink()
        done = b.finish(old = None)
        assert done['ended'] is True and done['back'] == [known] and b.ended(), done
        return
    assert done['ended'] is True and done['late'] == 2 and b.opened_by(b.old) == 0, done
    pr.forget()
    assert pr._opened(b.row, str(b.root / new), b.new) == b'came: with a sync\n'
    assert pr._opened(b.row, str(b.root / known), b.new) == b'about: written by another holder meanwhile\n'


def test_a_key_that_the_plan_does_not_name_brings_nothing_in(tmp_path):
    """Whoever writes the folder can put a key file of their own in the place of the copy that the work keeps, and a file
    sealed with that key: it is not the key of before, and what it opens is not sealed again as the repository's own."""
    b, theirs = Box(tmp_path, False), pr.P().new_key()
    planted, known = 'demo.person/p2/planted.yaml', 'demo.person/p2/_desc.yaml'
    b.to_force()
    for place in (planted, known):
        write(b.sealed(place), pr.P().seal(b'planted: yes\n', theirs, place = place, sodium = pr.sodium()))
    done = b.finish(old = theirs)
    assert done['left'] == {planted: 'changed', known: 'changed'} and done['late'] == 0 and not done['ended'], done
    assert pr._opened(b.row, str(b.root / known), b.new) == b.clear[known]


def test_the_word_sealed_only_taken_out_meanwhile_does_not_make_the_end_less_strict(tmp_path):
    """Whoever writes the folder takes the word out of _cmr.yaml while the files wait, and puts an older file of the key of
    before back: the plan of the work - a holder's word - says that the repository is sealed-only."""
    b, place = Box(tmp_path, True), 'demo.person/p1/_desc.yaml'
    older = b.sealed(place).read_bytes()
    pr.write_sealed(b.row, b.old, str(b.root / place), b'about: the newer one\n')
    b.clear[place] = b'about: the newer one\n'
    b.to_force()
    cmr = b.root / '_cmr.yaml'
    text = cmr.read_bytes()
    cmr.write_bytes(text.replace(b'  sealed_only: yes\n', b''))
    b.row = pr._row_at(str(b.root))
    assert not pr.strict(b.row)
    write(b.sealed(place), older)
    done = b.finish()
    assert done['left'] == {place: 'changed'} and done['late'] == 0 and done['sealed_only'] is True, done
    b.sealed(place).unlink()
    done = b.finish()
    assert done['ended'] is True and done['sealed_only'] is True, done
    cmr.write_bytes(text)
    b.row = pr._row_at(str(b.root))
    assert b.ended()


@STRICT
def test_a_sealed_file_of_nobody_that_came_while_the_work_ran_does_not_hold_it_up(tmp_path, strict):
    b, stray = Box(tmp_path, strict), 'demo.person/p2/stray.bin'
    b.to_force()
    write(b.sealed(stray), b'no file of this repository\n')
    done = b.finish(old = None)
    assert done['left'] == {stray: 'changed'} and not done['ended'], done      # (the key of before is not here to say that it opens nothing)
    done = b.finish()
    assert done['ended'] is True and done['not_opening'] == [stray], done
    b.sealed(stray).unlink()
    assert b.ended()


@STRICT
def test_without_its_plan_nothing_is_moved_and_the_way_by_hand_is_said(tmp_path, strict):
    """The plan is damaged after the new key came into force: what waits in the folder of the work are the only files that
    open with it - the refusal says so, and that folder is not to be removed."""
    b = Box(tmp_path, strict)
    b.to_force()
    plan = b.root / pr.REKEY_FOLDER / (pr.REKEY_PLAN + SUFFIX)
    plan.write_bytes(b'damaged')
    before = b.tree()
    with pytest.raises(pr.Refused, match = '%d of them open with the key in force .* NOT to be removed' % len(b.places)):
        b.finish()
    assert b.tree() == before and b.reads() == b.clear
    # by hand, as it says
    for p, place in pr._rekey_twins(str(b.root)):
        os.replace(p, str(b.sealed(place)))
    if strict:
        os.replace(str(b.root / pr.REKEY_FOLDER / pr.LIST_FILE), str(b.root / pr.LIST_FILE))
    assert b.reads() == b.clear
    done = b.finish(old = None)
    assert done['ended'] is True and b.ended(), done
    # a folder of that name that is nobody's work: nothing in it opens
    write(b.root / pr.REKEY_FOLDER / 'demo.person' / 'p1' / '_desc.yaml.fpk', b'made up')
    with pytest.raises(pr.Refused, match = 'None of them opens with the key in force'):
        b.finish(old = None)


@STRICT
def test_which_key_file_lies_in_place_says_which_key_is_in_force_whatever_a_sync_does_to_the_folder_of_the_work(tmp_path, strict):
    b = Box(tmp_path, strict)
    d = b.root / pr.REKEY_FOLDER
    b.begin()
    b.stage()
    staged = (d / pr.KEY_FILE).read_bytes()
    # the key file of the new key is taken away before it is in force: the key of before is, and stays, the one
    (d / pr.KEY_FILE).unlink()
    assert pr.rekey_state(str(b.root)) == 'staging' and b.reads() == b.clear
    with pytest.raises((pr.Refused, OSError)):
        b.flip()
    assert b.key_in_place() == b.old
    write(d / pr.KEY_FILE, staged)
    b.flip()
    # ... and brought back after it was put in force: the new key is the one, and nothing is taken back
    write(d / pr.KEY_FILE, staged)
    assert pr.rekey_state(str(b.root)) == 'in force' and b.reads() == b.clear
    with pytest.raises(pr.Refused, match = 'in force already'):
        b.undo()
    assert b.finish()['ended'] is True and b.ended()


def test_the_new_key_is_not_put_over_a_key_file_that_was_changed_meanwhile(tmp_path):
    """The readers were changed - by an engine of before this, or on another machine - while the work waited: the new
    key was sealed for the readers of then."""
    b = Box(tmp_path, True)
    b.begin()
    b.stage()
    pr.write_key_file(str(b.root), b.readers, b.old, b.uid)
    mark = pr.key_file_mark(str(b.root))
    with pytest.raises(pr.Refused, match = 'not the one that lay there when this work began'):
        b.flip()
    assert pr.key_file_mark(str(b.root)) == mark and b.key_in_place() == b.old and b.reads() == b.clear
    assert b.undo() is True and pr.rekey_state(str(b.root)) == '' and b.reads() == b.clear


# ----------------------------------------------------------------------------- the number of the sealed list

def test_a_new_key_that_is_taken_back_leaves_the_list_in_place_the_newest_one(tmp_path):
    """The list under the new key has a number one higher. Seen by this process - and kept by the machine - before that
    key is in force, it would make the list in place an OLDER one: locked, by a work that was taken back."""
    b = Box(tmp_path, True)
    number = pr.sealed_list(b.row, b.old)['serial']
    b.begin()
    b.stage()
    flip = pr._rekey_move
    try:
        def refuse(src, dst, what):
            raise OSError(errno.EIO, 'made up') if what == 'flip' else None
        pr._rekey_move = refuse
        with pytest.raises(OSError):
            b.flip()
    finally:
        pr._rekey_move = flip
    assert b.undo() is True
    L, why = pr.list_look(b.row, b.old, 'file')
    assert why == 'ok' and L['serial'] == number and pr._serials[b.uid] == number and b.reads() == b.clear
    pr.write_sealed(b.row, b.old, str(b.root / 'demo.person' / 'p1' / '_desc.yaml'), b'about: written after it\n')
    assert pr.sealed_list(b.row, b.old, 'file')['serial'] > number


# ----------------------------------------------------------------------------- who writes meanwhile, and after it

def tries(b, key):
    """What each writer of the engine says who holds `key`: {writer: its refusal, or ''}."""
    root, out = b.root, {}
    ways = {'a file': lambda: pr.write_sealed(b.row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'new\n'),
            'a file that is there': lambda: pr.write_sealed(b.row, key, str(root / 'README.md'), b'another\n'),
            'a meta': lambda: pr.write_meta(b.row, key, str(root / 'demo.person' / 'p1' / '_cmeta.yaml'),
                                            b'artifact: p1,a1b2c3d4e5f60000\ncategory: demo.person,3d4e5f6071829304\ntags: [t]\nname: x\n'),
            'a sealing': lambda: pr.seal_repository(str(root), key, take_clear = True, anew = True),
            'a writing back': lambda: pr.unseal_repository(str(root), key)}
    for name, call in ways.items():
        try:
            call()
            out[name] = ''
        except (pr.Refused, OSError) as x:
            out[name] = '%s: %s' % (type(x).__name__, x)
    return out


@STRICT
def test_no_writer_of_the_engine_writes_while_the_work_runs_nor_with_the_key_of_before_after_it(tmp_path, strict):
    b = Box(tmp_path, strict)
    b.begin()
    b.stage()
    for moment, key in (('staging', b.old), ('in force', b.old), ('in force', b.new)):
        if moment == 'in force' and pr.rekey_state(str(b.root)) == 'staging':
            b.flip()
        before = b.tree()
        said = tries(b, key)
        assert all('a new repository key is being taken' in s for s in said.values()), (moment, said)
        assert b.tree() == before, moment
    assert b.finish()['ended'] is True and b.ended()
    # after it: a program that still holds the key of before (a server that was unlocked) writes nothing that nobody
    # would open, and changes no clear part
    before = b.tree()
    said = tries(b, b.old)
    assert all(said.values()) and 'is not the one in force any more' in said['a meta'] and b.tree() == before, said
    assert strict or 'is not the one in force any more' in said['a file']
    pr.forget()
    with pytest.raises((PermissionError, FileNotFoundError)):
        pr._opened(b.row, str(b.root / 'README.md'), b.old)
    # ... and a holder of the new one writes on
    pr.write_sealed(b.row, b.new, str(b.root / 'demo.person' / 'p1' / 'new.txt'), b'new\n')
    pr.forget()
    assert pr._opened(b.row, str(b.root / 'demo.person' / 'p1' / 'new.txt'), b.new) == b'new\n'


def test_a_write_that_a_whole_new_key_overtakes_says_that_it_does_not_count(tmp_path, monkeypatch):
    """A repository that is not sealed-only gives a write of one file no turn: between its last question and its replace
    a whole new key can go by. The writer still has the bytes, and is told."""
    b, victim = Box(tmp_path, False), 'demo.person/p1/_desc.yaml'
    real, fired = pr._put, []

    def put(tmp, path):
        if os.path.normcase(str(path)) == os.path.normcase(str(b.sealed(victim))) and not fired:
            fired.append(1)
            b.to_force()
            assert b.finish()['ended'] is True
        return real(tmp, path)

    with monkeypatch.context() as m:
        m.setattr(pr, '_put', put)
        with pytest.raises(pr.Refused, match = 'write it again'):
            pr.write_sealed(b.row, b.old, str(b.root / victim), b'about: written late\n')
    assert fired == [1]
    pr.write_sealed(b.row, b.new, str(b.root / victim), b'about: written late\n')
    pr.forget()
    assert pr._opened(b.row, str(b.root / victim), b.new) == b'about: written late\n' and b.opened_by(b.old) == 0


def test_a_write_that_lands_after_the_last_look_and_before_the_new_key_is_in_force_is_sealed_again(tmp_path):
    b, place = Box(tmp_path, False), 'demo.person/p2/late.yaml'
    b.begin()
    b.stage()
    write(b.sealed(place), pr.P().seal(b'late: yes\n', b.old, place = place, sodium = pr.sodium()))     # (its replace, after its last question)
    b.flip()
    done = b.finish()
    assert done['ended'] is True and done['late'] == 1, done
    assert pr._opened(b.row, str(b.root / place), b.new) == b'late: yes\n' and b.opened_by(b.old) == 0


@STRICT
def test_a_sealing_of_the_whole_repository_and_a_new_key_wait_for_each_other(tmp_path, monkeypatch, strict):
    b = Box(tmp_path, strict)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '0.2')
    said = []
    import threading

    def other():
        try:
            b.begin()
        except BaseException as x:
            said.append(type(x).__name__)

    real, once = pr.plan, []

    def plan(root):
        if not once:
            once.append(1)
            t = threading.Thread(target = other)
            t.start(), t.join()
        return real(root)

    with monkeypatch.context() as m:
        m.setattr(pr, 'plan', plan)
        write(b.root / 'demo.person' / 'p1' / 'waits.txt', b'waits in clear\n')
        assert pr.seal_repository(str(b.root), b.old, take_clear = True) == 1
    assert said == ['TimeoutError'] and pr.rekey_state(str(b.root)) == ''


# ----------------------------------------------------------------------------- names, and what the key file says in clear

def test_only_what_the_work_itself_leaves_is_swept(tmp_path):
    """A copy of the folder of the work that somebody kept under a name of their own is nobody's leftover."""
    b = Box(tmp_path, True)
    b.begin()
    kept = b.root / (pr.REKEY_FOLDER + '.kept-by-hand')
    shutil.copytree(str(b.root / pr.REKEY_FOLDER), str(kept))
    assert b.undo() is True
    left = b.root / (pr.REKEY_FOLDER + '.tmp-0123abcd')
    write(left / 'x.yaml.fpk', b'x')
    assert pr.rekey_leftovers(str(b.root)) == [left.name] and pr.rekey_swept(str(b.root)) == []
    assert not left.exists() and (kept / pr.KEY_FILE).is_file()


def test_the_key_file_says_which_key_it_seals_and_never_the_key(tmp_path):
    b = Box(tmp_path, True)
    assert pr.key_said(str(b.root)) == {} and pr.key_of_before_said(str(b.root), pr.P().new_key()) == ''    # (a first key says nothing: as before)
    b.to_force()
    b.finish()
    said = pr.key_said(str(b.root))
    assert said == {'key_number': 2, 'key_since': '2026-12-28T00:00:00Z', 'key_pin': pr.pin_of(b.new)}
    raw = (b.root / pr.KEY_FILE).read_bytes()
    assert b.new.encode() not in raw and b.old.encode() not in raw
    # a change of the readers says the same of the same key; an engine of before this drops the words, and nothing is asked then
    pr.write_key_file(str(b.root), b.readers, b.new, b.uid, pr.key_said(str(b.root)))
    assert pr.key_said(str(b.root)) == said and pr.key_of_before_said(str(b.root), b.new) == '' != pr.key_of_before_said(str(b.root), b.old)
    pr.write_key_file(str(b.root), b.readers, b.new, b.uid)
    assert pr.key_said(str(b.root)) == {} and pr.key_of_before_said(str(b.root), b.old) == ''


def test_a_repository_at_rest_is_asked_nothing_more(tmp_path, monkeypatch):
    """A read of a file that opens looks at no name of a new key's work; a write looks at ONE more file, its key file."""
    b = Box(tmp_path, True)
    asked = []
    real = pr.rekey_state
    monkeypatch.setattr(pr, 'rekey_state', lambda root: asked.append(1) or real(root))
    assert b.reads() == b.clear and asked == []


def test_the_names_of_the_work_are_no_content(tmp_path):
    b = Box(tmp_path, True)
    b.begin()
    b.stage()
    st = pr.status(str(b.root), b.old, b.row)
    assert st['sealed'] == len(b.places) and st['waiting'] == [] and st['not_opening'] == [] and st['rekey'] == 'staging'
    assert pr.plan(str(b.root)) == [] and re.match(r'^\.', pr.REKEY_FOLDER)
    assert json.dumps(sorted(p for _, p in pr._rekey_items(str(b.root)))) == json.dumps(b.places)
