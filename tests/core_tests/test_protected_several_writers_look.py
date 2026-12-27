"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Several writers of a sealed-only repository at once - a writer whose own LOOK fails, and what a look may take for
what (cmeta/protected.py: "SEVERAL WRITERS AT ONCE"; the page docs/protected-repositories.md, "Several writers at
once"):

  - a sealed list that is there and cannot be read at one moment is not "no list" for a writer: a write of a file or
    of a meta, a sealing (also on the holder's word, also one that would make the list anew), a list made from the
    folder and a writing back refuse on it before anything is written - and do their work when it can be read;
  - the look at the list says WHY there is none, and a writer refuses on one of the reasons alone;
  - a look at the file that fails drops what the process kept under its stamp;
  - the readers of the moment after a failed read each try once, without patience; a writer is always patient; a
    list that can be read again is read at once;
  - a move looks at the lists BEFORE the folder is moved, and holds the turns until the files are sealed again; a
    refusal after the folder moved says that nothing was sealed again;
  - at the command line: a move whose list cannot be read is refused with NOTHING moved, the artifact is found where
    it was, and the same move goes through when the list can be read; `protect`, `unprotect` and `status` say that
    the list cannot be read at this moment;
  - the mark that the engine itself leaves in a lock that it could not remove is the engine's lock, whatever its
    line end;
  - a lock's name that STAYS busy counts as content, and the look at a folder has an end;
  - a meta with the UID of an artifact that still waits is not written into another folder;
  - status names the places of a write that stays under way, and says when the list cannot be read;
  - a writing back, and a sealing that makes the list anew, look at the list ONCE, at their start: nothing at their
    end can refuse after the files were written;
  - what is no plain file under the list's name is not read and not waited for on every system - on Windows a link
    that leads to a pipe of the system -, and a link that leads round in a circle is no plain file;
  - every read that fails inside the moment begins the moment again;
  - ONE line names a meta: the meta of a copy, written with a UID of its own, takes the line of its place;
  - at the command line: a copy and a rename that are refused leave nothing behind; a `protect` that cannot read the
    list for one moment puts this machine's note of its unprotect back - and where the sealing's own look is the one
    that fails, takes the block that it had put back out again -; an `unprotect` that cannot take the mark of its
    list says that no note is kept.

Made-up people, made-up keys, repositories in folders of their own. A stand-in for an inner function of the engine
says that it FIRED, and the story asserts it. No key is part of an assertion.

    python -m pytest test_protected_several_writers_look.py -q -p no:cacheprovider
"""

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import time

import pytest

import cmeta
from cmeta import protected as pr
from cmeta.utils import files

PACKAGE = pathlib.Path(cmeta.__file__).parent
SUFFIX = pr.SUFFIX
P1 = 'a1b2c3d4e5f60000'
ONLY_WINDOWS = pytest.mark.skipif(sys.platform != 'win32', reason = 'a file is taken with no sharing at all on Windows')
ONLY_POSIX = pytest.mark.skipif(sys.platform == 'win32', reason = 'no pipe lies in a folder on Windows')
UNREAD = 'cannot be read at this moment'
NEW_META = ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- new-tag\nname: Made Up p1\n' % P1).encode('utf-8')


@pytest.fixture(scope = 'module', autouse = True)
def libsodium():
    if not pr.sodium_ok():
        pytest.skip('no libsodium on this Python')


@pytest.fixture(autouse = True)
def nothing_kept():
    pr.forget()
    pr.set_keys(None)
    pr._lists.clear()
    pr._unread.clear()
    yield
    pr.set_keys(None)
    pr._unread.clear()


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8') if isinstance(text, str) else text)


def names_of(folder):
    return sorted(str(p.relative_to(folder)).replace('\\', '/') for p in pathlib.Path(folder).rglob('*') if p.is_file())


def digest(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def whole(folder):
    """{name: sha256} of every file under a folder - but the locks of the moment."""
    return {n: digest(pathlib.Path(folder) / n) for n in names_of(folder) if not n.endswith('.lock')}


def make(box, base = 0):
    uid = os.urandom(8).hex()
    root = box / 'r-unit'
    write(root / '_cmr.yaml', 'artifact: r-unit,%s\ncategory: repo,f4f792ab40c7498f\nprotected:\n  key_file: _cmr.protected.fpk\n  sealed_only: yes\n' % uid)

    for n, alias in enumerate(('p1', 'p2')):
        write(root / 'demo.person' / alias / '_cmeta.yaml',
              'artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up %s\n' % (alias, '%016x' % (0xa1b2c3d4e5f60000 + base + n), alias))
        write(root / 'demo.person' / alias / '_desc.yaml', 'about: the made-up person %s\n' % alias)

    key = pr.P().new_key()
    sealed = pr.seal_repository(str(root), key, anew = True)
    assert sealed == 4
    return root, key, pr._row_at(str(root))


def from_file(row, key):
    return pr.sealed_list(row, key, 'file')


def raised(call):
    try:
        call()
    except BaseException as x:
        return type(x).__name__ + ': ' + str(x)
    return ''


def as_a_home(monkeypatch, *rows):
    monkeypatch.setattr(pr, 'rows', lambda: list(rows))
    monkeypatch.setattr(pr, 'row_of', lambda path: next((r for r in rows if pr._norm(str(path)).startswith(r['cmp'])), None))


class Cut(BaseException):
    """Stands for a writer that is killed: nothing of the engine catches it but the handlers of BaseException."""


def cut_at_the_second_write_of_the_list(m):
    real, seen = pr._write_list, []

    def stand_in(row, key, L):
        seen.append(1)
        if len(seen) == 2:
            raise Cut()
        return real(row, key, L)

    m.setattr(pr, '_write_list', stand_in)
    return seen


def cannot_be_read(m, *paths):
    """Another program has these files for itself at this moment: the engine's read of each fails (says that it fired)."""
    real, fired = pr._read, []
    victims = {os.path.normcase(os.path.abspath(str(p))) for p in paths}

    def stand_in(p, patient = True):
        if os.path.normcase(os.path.abspath(str(p))) in victims:
            fired.append(1)
            raise PermissionError(13, 'made up: another program has this file for itself', str(p))
        return real(p, patient)

    m.setattr(pr, '_read', stand_in)
    return fired


class ListReads:
    """A stand-in for the engine's read of a file. It counts the reads of the sealed lists' files, keeps the patience
    that each was asked with, and makes the next `failing` of them fail - or every one after the first `fail_after`:
    another program has the file for itself."""

    def __init__(self, m, only = None):
        self.real, self.patient, self.failed, self.failing, self.fail_after = pr._read, [], 0, 0, None
        self.only = None if only is None else os.path.normcase(os.path.abspath(str(only)))
        m.setattr(pr, '_read', self)

    def __call__(self, p, patient = True):
        mine = os.path.basename(str(p)) == pr.LIST_FILE and (self.only is None or os.path.normcase(os.path.abspath(str(p))) == self.only)
        if mine:
            self.patient.append(patient)
            if self.failing > 0 or (self.fail_after is not None and len(self.patient) > self.fail_after):
                self.failing = max(self.failing - 1, 0)
                self.failed += 1
                raise PermissionError(13, 'made up: another program has this file for itself', str(p))
        return self.real(p, patient)


class ForItself:
    """Another program has a file for itself for a moment (Windows: opened with no sharing at all)."""

    def __init__(self, path):
        import ctypes
        from ctypes import wintypes
        self._k = ctypes.windll.kernel32
        self._k.CreateFileW.restype = wintypes.HANDLE
        self._k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        self._k.CloseHandle.argtypes = [wintypes.HANDLE]
        self._h = self._k.CreateFileW(str(path), 0x80000000, 0, None, 3, 0x80, None)
        assert self._h not in (None, wintypes.HANDLE(-1).value), 'the file could not be taken'

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self._k.CloseHandle(self._h)


###########################################################################################################
# a writer whose own look at the list's file fails: it refuses, and nothing is written

WRITERS = {
    'a write of a file': lambda root, row, key: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n'),
    'a write of a meta': lambda root, row, key: pr.write_meta(row, key, str(root / 'demo.person' / 'p1' / '_cmeta.yaml'), NEW_META),
    'a sealing': lambda root, row, key: pr.seal_repository(str(root), key),
    'a sealing on the word of a holder': lambda root, row, key: pr.seal_repository(str(root), key, take_clear = True),
    'a sealing that would make the list anew': lambda root, row, key: pr.seal_repository(str(root), key, take_clear = True, anew = True),
    'a list made from the folder': lambda root, row, key: pr.write_sealed_list(str(root), key),
    'a writing back': lambda root, row, key: pr.unseal_repository(str(root), key),
}
THE_SERIAL_GOES_ON = ('a write of a file', 'a write of a meta', 'a list made from the folder')


@pytest.mark.parametrize('writer', sorted(WRITERS))
def test_a_writer_refuses_while_the_list_cannot_be_read_and_writes_when_it_can_be(tmp_path, monkeypatch, writer):
    """The list is there, and at the ONE moment of the writer's look at its file another program has it for itself.
    That is not "no list": the writer says so and writes nothing - no file of the folder is changed, added or taken
    away, the list is the one of before. The same call a moment later does its work, and the list goes on with its
    serial (it does not begin again)."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / '_desc.yaml'), b'about: version two\n')
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / '_desc.yaml'), b'about: version three\n')
    if writer.startswith('a sealing on') or writer.startswith('a sealing that'):
        write(root / 'demo.person' / 'p2' / 'waits.txt', 'written in clear by a program\n')
    serial, before = from_file(row, key)['serial'], whole(root)

    with monkeypatch.context() as m:
        reads = ListReads(m)
        reads.failing = 1
        said = raised(lambda: WRITERS[writer](root, row, key))
    rec = {'the writer': writer, 'reads of the list that failed': reads.failed, 'it said': said[:160]}
    assert reads.failed == 1, rec
    assert said.startswith('Refused: ') and UNREAD in said and 'nothing is written' in said, rec
    assert whole(root) == before, rec                       # nothing was written, made anew or written back
    assert from_file(row, key)['serial'] == serial, rec

    again = raised(lambda: WRITERS[writer](root, row, key))
    assert again == '', (rec, again)
    if writer in THE_SERIAL_GOES_ON:
        assert from_file(row, key)['serial'] > serial, rec
    if writer != 'a writing back':
        pr.forget()
        read = raised(lambda: pr._opened(row, str(root / 'demo.person' / 'p1' / '_desc.yaml'), key))
        assert read == '', (rec, read)                      # a read of this process afterwards is not refused
    else:
        assert (root / 'demo.person' / 'p1' / '_desc.yaml').read_bytes() == b'about: version three\n', rec


###########################################################################################################
# the look at the list says why there is none

@pytest.mark.parametrize('what', ['no key', 'not there', 'a folder under its name', 'bytes that do not open', 'the key of another repository',
                                  'cannot be read', 'its name cannot be looked at', 'there'])
def test_the_look_at_the_list_says_why_there_is_none_and_a_writer_refuses_on_one_reason_alone(tmp_path, monkeypatch, what):
    root, key, row = make(tmp_path)
    listed = root / pr.LIST_FILE
    asked, expected = key, {'no key': 'key', 'not there': 'gone', 'a folder under its name': 'kind', 'bytes that do not open': 'closed',
                            'the key of another repository': 'closed', 'cannot be read': 'unread', 'its name cannot be looked at': 'unread',
                            'there': 'ok'}[what]
    if what == 'no key':
        asked = None
    elif what == 'the key of another repository':
        asked = pr.P().new_key()
    elif what in ('not there', 'a folder under its name', 'bytes that do not open'):
        os.remove(str(listed))
        if what == 'a folder under its name':
            listed.mkdir()
        elif what == 'bytes that do not open':
            listed.write_bytes(b'this is no sealed list\n')
    pr._lists.clear()

    real_stat, not_looked_at = os.stat, []
    victim = os.path.normcase(os.path.abspath(str(listed)))

    def stat(p, *a, **k):
        if isinstance(p, (str, os.PathLike)) and os.path.normcase(os.path.abspath(os.fspath(p))) == victim:
            not_looked_at.append(1)
            raise PermissionError(13, 'made up: the name cannot be looked at, at this moment', str(p))
        return real_stat(p, *a, **k)

    with monkeypatch.context() as m:
        reads = ListReads(m)
        reads.failing = 3 if what == 'cannot be read' else 0
        if what == 'its name cannot be looked at':
            m.setattr(os, 'stat', stat)
        L, why = pr.list_look(row, asked)
        as_before = pr.sealed_list(row, asked)
        writer = raised(lambda: got.append(pr.list_for_writer(row, asked))) if (got := []) is not None else ''
    rec = {'what': what, 'why': why, 'reads of the list that failed': reads.failed, 'looks at the name that failed': len(not_looked_at),
           'a writer said': writer[:80], 'a writer got': [g[1] for g in got]}
    assert why == expected and (L is not None) == (what == 'there') and (as_before is not None) == (what == 'there'), rec
    if expected == 'unread':
        assert (reads.failed == 3) == (what == 'cannot be read') and (len(not_looked_at) == 3) == (what != 'cannot be read'), rec
        assert writer.startswith('Refused: ') and UNREAD in writer and got == [], rec
    else:
        assert reads.failed == 0 and writer == '' and [g[1] for g in got] == [expected], rec


def test_a_look_at_the_file_that_fails_drops_what_was_kept_under_its_stamp(tmp_path, monkeypatch):
    """The process keeps a list under the stamp and size of its file. A writer's look at the file fails (another
    program has it for itself): what was kept under that stamp was not weighed against the file as it is now, and
    the next look - a reader's - reads the file again."""
    root, key, row = make(tmp_path)
    reads = ListReads(monkeypatch)
    first = pr.sealed_list(row, key)
    kept = len(reads.patient)
    again = pr.sealed_list(row, key)
    assert first is not None and again is not None and kept >= 1 and len(reads.patient) == kept      # the state: it is kept, and not read again
    reads.failing = 1
    said = raised(lambda: pr.list_for_writer(row, key))
    assert reads.failed == 1 and said.startswith('Refused: ') and UNREAD in said, said
    after = pr.sealed_list(row, key)
    rec = {'reads before': kept, 'reads after the writer and one reader': len(reads.patient)}
    assert after is not None and after['serial'] == first['serial'] and len(reads.patient) == kept + 2, rec


def test_the_readers_of_the_moment_after_a_failed_read_try_once_and_a_writer_is_patient(tmp_path, monkeypatch):
    """Each patient try of a read lasts an eighth of a second inside the one small lock of the process (Windows), and
    the writers of every other repository wait behind it: after a read of a list's file that failed, the readers of
    the next moment each try ONCE. A writer inside its turn is patient whatever was before. A list that can be read
    again is read at once, by the next look - and after the moment a reader is patient again."""
    root, key, row = make(tmp_path)
    pr._lists.clear()
    monkeypatch.setattr(pr, 'UNREAD_MOMENT', 300.0)         # (the moment of the story: no pause of the machine ends it)
    reads = ListReads(monkeypatch)
    reads.failing = 3
    a = pr.list_look(row, key)
    b = pr.list_look(row, key)
    w = raised(lambda: pr.list_for_writer(row, key))
    c = pr.list_look(row, key)
    rec = {'the looks': [a[1], b[1], c[1]], 'the writer said': w[:60], 'the patience of each read': list(reads.patient)}
    assert reads.failed == 3 and a == (None, 'unread') and b == (None, 'unread') and w.startswith('Refused: '), rec
    assert c[1] == 'ok' and c[0] is not None, rec           # it can be read again: read at once
    assert reads.patient == [True, False, True, False], rec

    pr._lists.clear()
    reads.failing = 1
    d = pr.list_look(row, key)                              # (a read that went well ended the moment: patient again)
    monkeypatch.setattr(pr, 'UNREAD_MOMENT', 0.05)
    time.sleep(0.12)
    reads.failing = 1
    e = pr.list_look(row, key)                              # (the moment after the failed read is over: patient again)
    rec['later'] = [d[1], e[1], list(reads.patient[4:])]
    assert d == (None, 'unread') and e == (None, 'unread') and reads.patient[4:] == [True, True], rec


###########################################################################################################
# a move: the lists are looked at before the folder is moved, inside the turns

def two(tmp_path, monkeypatch):
    ra, ka, rowa = make(tmp_path / 'a')
    rb, kb, rowb = make(tmp_path / 'b', base = 16)
    as_a_home(monkeypatch, rowa, rowb)
    pr.set_keys({rowa['uid']: ka, rowb['uid']: kb})
    return (ra, ka, rowa), (rb, kb, rowb), ra / 'demo.person' / 'p1', rb / 'demo.person' / 'from-a'


@pytest.mark.parametrize('which', ['the list of the repository that it leaves', 'the list of the repository that it goes to'])
@pytest.mark.parametrize('how', ['cannot be read', 'not there'])
def test_the_look_before_a_move_says_why_not_and_nothing_is_moved(tmp_path, monkeypatch, which, how):
    """move_turns(): where the list of a sealed-only repository of the two cannot be gone by when the move has its
    turns, the caller is told why - and has moved nothing. The same look a moment later lets the move go on."""
    (ra, ka, rowa), (rb, kb, rowb), src, dst = two(tmp_path, monkeypatch)
    with monkeypatch.context() as m:
        # (the first look of all, before any turn: a list that cannot be read is not "no list" there either)
        first = ListReads(m, only = ra / pr.LIST_FILE)
        first.failing = 1
        pr._lists.clear()
        looked = pr.move_refused(str(src), str(dst))
    assert first.failed == 1 and looked and UNREAD in looked, looked
    assert pr.move_refused(str(src), str(dst)) is None      # the look before: it can be done
    victim = (ra if 'leaves' in which else rb) / pr.LIST_FILE
    before = (whole(ra), whole(rb))
    kept = victim.read_bytes()
    with monkeypatch.context() as m:
        reads = ListReads(m, only = victim)
        if how == 'cannot be read':
            reads.failing = 1
        else:
            os.remove(str(victim))
        with pr.move_turns(str(src), str(dst)) as why:
            said = why
    rec = {'which': which, 'how': how, 'the look said': (said or '')[:150], 'reads that failed': reads.failed}
    assert said and (UNREAD in said) == (how == 'cannot be read') and reads.failed == (1 if how == 'cannot be read' else 0), rec
    if how == 'not there':
        assert ('is not there' in said or 'no sealed list' in said), rec
        victim.write_bytes(kept)
    assert (whole(ra), whole(rb)) == before and src.is_dir() and not dst.exists(), rec
    with pr.move_turns(str(src), str(dst)) as why:
        assert why is None, why


def test_the_turns_of_a_move_are_held_until_its_block_ends(tmp_path, monkeypatch):
    """Between the look at the lists and the sealing of the moved files no other writer changes a list: the turns of
    the two repositories are held for as long as the caller is inside the block. A writer of another thread waits,
    says that it wrote nothing when its wait is over, and writes when the block has ended."""
    (ra, ka, rowa), (rb, kb, rowb), src, dst = two(tmp_path, monkeypatch)
    monkeypatch.setattr(files, 'lock_timeout', lambda *a, **k: 0.4)
    said = {}

    def other(name, root, row, key):
        pr.set_keys({rowa['uid']: ka, rowb['uid']: kb})
        said[name] = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n'))

    with pr.move_turns(str(src), str(dst)) as why:
        assert why is None, why
        for name, root, row, key in (('into the repository that it leaves', ra, rowa, ka), ('into the repository that it goes to', rb, rowb, kb)):
            t = threading.Thread(target = other, args = (name, root, row, key))
            t.start()
            t.join(60)
            assert not t.is_alive()
    assert all(s.startswith('TimeoutError: ') and 'nothing of this write was done' in s for s in said.values()) and len(said) == 2, said
    for name, root, row, key in (('a', ra, rowa, ka), ('b', rb, rowb, kb)):
        t = threading.Thread(target = other, args = (name, root, row, key))
        t.start()
        t.join(60)
    assert said['a'] == '' and said['b'] == '', said


@pytest.mark.parametrize('which', ['the list of the repository that it leaves', 'the list of the repository that it goes to'])
def test_a_move_whose_list_cannot_be_read_after_the_folder_moved_says_that_nothing_was_sealed_again(tmp_path, monkeypatch, which):
    """moved(): the folder is where it goes to, and at the look of moved() at the lists another program has one of
    them for itself. It refuses BEFORE a file is sealed again, and says so in a way that its caller can go by
    (`nothing_sealed_again`): the folder, put back, is the artifact as it was - every file of both repositories is
    the one of before. The same move then goes through, and the artifact arrives WITH the line that it had."""
    (ra, ka, rowa), (rb, kb, rowb), src, dst = two(tmp_path, monkeypatch)
    line = from_file(rowa, ka)['artifacts'][P1]
    assert pr.move_refused(str(src), str(dst)) is None
    before = (whole(ra), whole(rb))
    os.rename(str(src), str(dst))
    caught = []
    with monkeypatch.context() as m:
        reads = ListReads(m, only = (ra if 'leaves' in which else rb) / pr.LIST_FILE)
        reads.failing = 1
        try:
            pr.moved(str(src), str(dst))
        except Exception as e:
            caught.append(e)
    rec = {'which': which, 'reads that failed': reads.failed, 'moved said': [type(e).__name__ + ': ' + str(e)[:120] for e in caught]}
    assert reads.failed == 1 and len(caught) == 1 and isinstance(caught[0], pr.Refused) and UNREAD in str(caught[0]), rec
    assert getattr(caught[0], 'nothing_sealed_again', False) is True, rec
    os.rename(str(dst), str(src))                           # what the command does then
    assert (whole(ra), whole(rb)) == before, rec

    os.rename(str(src), str(dst))
    again = raised(lambda: pr.moved(str(src), str(dst)))
    La, Lb = from_file(rowa, ka), from_file(rowb, kb)
    pr.forget()
    rec.update({'the same move again said': again, 'it has its line where it is now': (Lb['artifacts'].get(P1) or {}).get('sha256') == line['sha256'],
                'the list that it left names it': P1 in La['artifacts'] or any(p.startswith('demo.person/p1/') for p in La['files']),
                'left out by the index': pr.unlisted({'repo_uid': rowb['uid'], 'artifact_uid': P1}, str(dst))})
    assert again == '' and rec['it has its line where it is now'] and not rec['the list that it left names it'] and rec['left out by the index'] is False, rec


###########################################################################################################
# the mark of a lock that could not be removed, written by the engine itself

def test_the_mark_that_the_engine_leaves_in_a_lock_that_it_could_not_remove_is_the_engines_lock(tmp_path, monkeypatch):
    """A drive without locks of its own: the lock is the line in the file. Its holder cannot remove the file when it
    lets go (somebody reads it at that moment), and the engine MARKS it released - the mark is written by the engine
    here, not by the story. The file is the engine's lock then: no content, nothing waits, a sealing goes on."""
    root, key, row = make(tmp_path)
    target = root / 'demo.person' / 'p1' / '_desc.yaml'
    lockfile = pathlib.Path(str(target) + '.lock')
    monkeypatch.setattr(files, '_lock_soft_dirs', list(files._lock_soft_dirs))
    files.use_soft_lock_under(str(root / 'demo.person' / 'p1'))
    monkeypatch.setattr(files, 'LOCK_SOFT_REMOVE_SECONDS', 0.2)
    lock = files._acquire_lock(str(target), timeout = 5, what = 'a made-up write')
    held = {'mode': lock.mode, 'the look': files.lock_file_state(str(lockfile)), 'waiting': pr.status(str(root), key)['waiting']}
    real, fired = os.unlink, []

    def unlink(p, *a, **k):
        if os.path.normcase(os.path.abspath(str(p))) == os.path.normcase(str(lockfile)):
            fired.append(1)
            raise PermissionError(13, 'made up: somebody reads the lock file at this moment', str(p))
        return real(p, *a, **k)

    with monkeypatch.context() as m:
        m.setattr(os, 'unlink', unlink)
        files._release_lock(str(target), lock)
    data = lockfile.read_bytes() if lockfile.exists() else None
    rec = {'while it was held': held, 'removals that were refused': len(fired), 'what the engine left in the file': re.sub(rb'\d+', b'<pid>', data or b''),
           'the look says': files.lock_file_state(str(lockfile)), 'waiting': pr.status(str(root), key)['waiting']}
    assert held == {'mode': 'soft', 'the look': 'lock', 'waiting': []} and fired, rec
    assert data is not None and re.fullmatch(rb'released \d+\n', data), rec     # one line feed, on every system
    assert rec['the look says'] == 'lock' and rec['waiting'] == [], rec
    assert raised(lambda: pr.seal_repository(str(root), key)) == '', rec


@pytest.mark.parametrize('holds, lock', [(b'released 4242\n', True), (b'released 4242\r\n', True), (b'released 4242', False),
                                         (b'released 4242\n\n', False), (b'released 4242 \n', False), (b'released\n', False),
                                         (b'released 4242\rmore\n', False)],
                         ids = ['one line feed', 'the line end of a module of before on Windows', 'no line end', 'two line feeds',
                                'a blank before the line end', 'no pid', 'more after a carriage return'])
def test_the_mark_of_a_released_lock_is_known_with_either_line_end_and_nothing_else_is(tmp_path, holds, lock):
    root, key, row = make(tmp_path)
    name = root / 'demo.person' / 'p1' / 'notes.txt.lock'
    name.write_bytes(holds)
    waiting = pr.status(str(root), key)['waiting']
    rec = {'holds': holds, 'the look': files.lock_file_state(str(name)), 'waiting': waiting}
    assert (rec['the look'] == 'lock') == lock and (waiting == []) == lock, rec


@pytest.mark.parametrize('after_the_first_line, lock', [(512, True), (513, True), (514, False)],
                         ids = ['512 bytes', '512 bytes and their line feed', '513 bytes and a line feed'])
def test_the_note_of_a_lock_is_at_most_as_long_as_the_page_says(tmp_path, after_the_first_line, lock):
    """The page: an empty first line, then a note of at most 512 bytes - with or without a line feed after it."""
    root, key, row = make(tmp_path)
    name = root / 'demo.person' / 'p1' / 'notes.txt.lock'
    note = b'x' * min(after_the_first_line, 512) + (b'' if after_the_first_line == 512 else b'\n' if after_the_first_line == 513 else b'x\n')
    name.write_bytes(b'\n' + note)
    assert files.LOCK_NOTE_MAX == 512
    rec = {'bytes after the first line': len(note), 'the look': files.lock_file_state(str(name)), 'waiting': pr.status(str(root), key)['waiting']}
    assert (rec['the look'] == 'lock') == lock and (rec['waiting'] == []) == lock, rec


###########################################################################################################
# a lock's name that stays busy

def test_a_lock_name_that_stays_busy_counts_as_content_and_is_not_asked_for_ever(tmp_path, monkeypatch):
    """Names of locks that cannot be opened - not at the first look, and not later. Each counts as content (the safe
    side: it waits, a sealing refuses and says what it may be), and the look at the folder ends: on Windows the
    names are looked at again for a moment that all of them SHARE, elsewhere each is asked once."""
    root, key, row = make(tmp_path)
    busy = [root / 'demo.person' / 'p1' / ('f%02d.yaml.lock' % n) for n in range(12)]
    for p in busy:
        write(p, b'')
    places = sorted('demo.person/p1/' + p.name for p in busy)
    real, asked = files.lock_file_state, []
    victims = {os.path.normcase(os.path.abspath(str(p))) for p in busy}

    let_go, got = threading.Event(), {}

    def state(p):
        if os.path.normcase(os.path.abspath(str(p))) in victims and not let_go.is_set():
            asked.append(1)
            return 'busy'
        return real(p)

    def look():
        since = time.monotonic()
        got['named'] = sorted(place for p, place in pr.plan(str(root)) if place.endswith('.lock'))
        got['took'], got['asks'] = time.monotonic() - since, len(asked)

    monkeypatch.setattr(files, 'lock_file_state', state)
    t = threading.Thread(target = look, daemon = True)
    t.start()
    t.join(20)
    ended = not t.is_alive()
    if not ended:
        let_go.set()                                        # (a look without an end fails the story: it does not hang it)
        t.join(60)
    assert ended, {'asked': len(asked)}
    named, took, asks = got['named'], got['took'], got['asks']
    waiting = pr.status(str(root), key)['waiting']
    said = raised(lambda: pr.seal_repository(str(root), key))
    rec = {'busy names': len(busy), 'asked': asks, 'seconds of the look': round(took, 3), 'named as content': len(named), 'protect said': said[:90]}
    assert named == places and waiting == places, rec
    assert said.startswith('Refused: 12 clear file(s) wait') and 'could not be opened at this moment' in said, rec
    if sys.platform == 'win32':
        # (looked at again, for a moment that the twelve share: well under twelve times the patience of one)
        assert asks > len(busy) and pr.BUSY_PATIENCE * 0.8 <= took < pr.BUSY_PATIENCE * 6, rec
    else:
        assert asks == len(busy), rec                       # (no short moment there: asked once each)


@ONLY_WINDOWS
def test_a_lock_name_that_another_program_keeps_for_itself_counts_as_content_and_the_look_ends(tmp_path):
    """The same with real handles: another program has each lock's name for itself and KEEPS it while the folder is
    looked at."""
    root, key, row = make(tmp_path)
    busy = [root / 'demo.person' / 'p1' / ('f%02d.yaml.lock' % n) for n in range(8)]
    for p in busy:
        write(p, b'')
    held, got = [ForItself(str(p)) for p in busy], {}

    def look():
        since = time.monotonic()
        got['named'] = sorted(place for p, place in pr.plan(str(root)) if place.endswith('.lock'))
        got['took'] = round(time.monotonic() - since, 3)

    t = threading.Thread(target = look, daemon = True)
    t.start()
    t.join(20)
    ended = not t.is_alive()
    said = raised(lambda: pr.seal_repository(str(root), key)) if ended else None
    for h in held:
        h.__exit__()
    t.join(60)
    rec = {'the look ended while the names were kept': ended, 'seconds': got.get('took'), 'named as content': got.get('named'), 'protect said': (said or '')[:90]}
    assert ended and got['named'] == sorted('demo.person/p1/' + p.name for p in busy), rec
    assert pr.BUSY_PATIENCE * 0.8 <= got['took'] < pr.BUSY_PATIENCE * 6, rec
    assert said.startswith('Refused: 8 clear file(s) wait') and 'could not be opened at this moment' in said, rec
    assert pr.status(str(root), key)['waiting'] == [], rec  # let go and empty: the engine's locks, no content


###########################################################################################################
# a pipe put under a name

def not_waited_for(call):
    """What `call` said, or None when it did not come back in ten seconds (it waits at a pipe)."""
    got = []
    t = threading.Thread(target = lambda: got.append(call()), daemon = True)
    t.start()
    t.join(10)
    return got[0] if got else None


@ONLY_POSIX
def test_a_pipe_put_under_the_name_of_the_list_after_the_look_at_its_name_is_not_waited_for(tmp_path, monkeypatch):
    """Somebody who writes the folder puts a pipe under the list's name BETWEEN the look at the name - a plain file -
    and the open. The open does not wait for a writer of the pipe, and the read is not begun: no plain file lies
    there, which is no list - and the small lock of the process is not held for ever."""
    root, key, row = make(tmp_path)
    listed = root / pr.LIST_FILE
    as_it_was = os.stat(str(listed))
    os.remove(str(listed))
    os.mkfifo(str(listed))
    pr._lists.clear()
    real, fired = os.stat, []
    victim = os.path.normcase(os.path.abspath(str(listed)))

    def stat(p, *a, **k):
        if isinstance(p, (str, os.PathLike)) and os.path.normcase(os.path.abspath(os.fspath(p))) == victim and not fired:
            fired.append(1)
            return as_it_was                                # (the look at the name: the plain file of a moment ago)
        return real(p, *a, **k)

    with monkeypatch.context() as m:
        m.setattr(os, 'stat', stat)
        said = not_waited_for(lambda: pr.list_look(row, key, 'file'))
    if said is None:
        os.close(os.open(str(listed), os.O_WRONLY | os.O_NONBLOCK))      # (lets the reader that waits at the pipe go)
        time.sleep(1)
    assert fired and said == (None, 'kind'), (fired, said)
    assert pr.list_look(row, key) == (None, 'kind')         # (the look at the name itself says so then)


@ONLY_POSIX
def test_a_pipe_under_the_name_of_a_sealed_file_is_not_waited_for(tmp_path):
    root, key, row = make(tmp_path)
    sealed = pathlib.Path(str(root / 'demo.person' / 'p1' / '_desc.yaml') + SUFFIX)
    os.remove(str(sealed))
    os.mkfifo(str(sealed))
    said = not_waited_for(lambda: raised(lambda: pr._read(str(sealed))))
    if said is None:
        os.close(os.open(str(sealed), os.O_WRONLY | os.O_NONBLOCK))
        time.sleep(1)
    assert said is not None and said.startswith('_NoPlainFile: '), said


def test_the_mark_of_a_list_is_the_digest_of_its_file_and_empty_where_it_cannot_be_read(tmp_path, monkeypatch):
    """The mark of a list tells it from every other with no key: `protect` and `unprotect` compare this machine's
    note with it. It is read by the engine's one read of a file - a file that another program has for itself, or
    that is gone, gives no mark."""
    root, key, row = make(tmp_path)
    listed = root / pr.LIST_FILE
    assert pr.list_mark(str(root)) == digest(listed)
    with monkeypatch.context() as m:
        fired = cannot_be_read(m, listed)
        mark = pr.list_mark(str(root))
    assert fired and mark == '', (fired, len(mark))
    assert pr.list_mark(str(root)) == digest(listed)
    os.remove(str(listed))
    assert pr.list_mark(str(root)) == ''


@ONLY_POSIX
def test_the_mark_of_a_list_is_not_waited_for_where_a_pipe_lies_under_its_name(tmp_path):
    root, key, row = make(tmp_path)
    listed = root / pr.LIST_FILE
    os.remove(str(listed))
    os.mkfifo(str(listed))
    said = not_waited_for(lambda: pr.list_mark(str(root)))
    if said is None:
        os.close(os.open(str(listed), os.O_WRONLY | os.O_NONBLOCK))
        time.sleep(1)
    assert said == '', said


###########################################################################################################
# one look at the list for a writer of the whole repository; what is no plain file, on every system; the moment

@pytest.mark.parametrize('what', ['a writing back', 'a sealing that makes the list anew'])
def test_a_writer_of_the_whole_repository_looks_at_the_list_once_and_nothing_at_its_end_can_refuse(tmp_path, monkeypatch, what):
    """A writing back, and a sealing that makes the list anew (the one that follows a writing back), look at the
    list's file ONCE, at their start, inside their turn. From then on another program has the file for itself:
    every later read of it would fail. The call ends whole - every file is written, and the list is written by the
    look of the start: it says what was done, and its serial went on by one."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    if what != 'a writing back':
        assert raised(lambda: pr.unseal_repository(str(root), key)) == ''
    serial = from_file(row, key)['serial']

    with monkeypatch.context() as m:
        reads = ListReads(m)
        reads.fail_after = 1                                # (every read of the list's file after the first one fails)
        if what == 'a writing back':
            said = raised(lambda: pr.unseal_repository(str(root), key))
        else:
            said = raised(lambda: pr.seal_repository(str(root), key, anew = True))
    L = from_file(row, key)
    sealed = [n for n in names_of(root) if n.endswith(SUFFIX) and os.path.basename(n) not in (pr.KEY_FILE, pr.LIST_FILE)]
    rec = {'what': what, 'it said': said[:200], 'reads of the list': len(reads.patient), 'reads that failed': reads.failed,
           'serial before': serial, 'serial after': (L or {}).get('serial'), 'sealed files': len(sealed)}
    assert said == '' and len(reads.patient) == 1 and reads.failed == 0, rec
    assert L is not None and L['serial'] == serial + 1, rec
    if what == 'a writing back':
        assert L.get('open') and not L['files'] and not sealed, rec
        assert (root / 'demo.person' / 'p1' / '_desc.yaml').read_bytes() == b'about: the made-up person p1\n', rec
    else:
        assert not L.get('open') and len(L['files']) == 4 and len(sealed) == 4, rec
        pr.forget()
        read = raised(lambda: pr._opened(row, str(root / 'demo.person' / 'p1' / '_desc.yaml'), key))
        assert read == '', (rec, read)                      # a read of this process afterwards is not refused


def link_or_skip(target, name):
    try:
        os.symlink(str(target), str(name))
    except (OSError, NotImplementedError) as e:
        pytest.skip('no link can be made in a folder here: %s' % type(e).__name__)


class PipeOfTheSystem:
    """A pipe of the system that a program keeps and never writes into (Windows; local: clients of other machines
    are refused; gone when the story lets it go)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self._k = ctypes.windll.kernel32
        self._k.CreateNamedPipeW.restype = wintypes.HANDLE
        self._k.CreateNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                                             wintypes.DWORD, wintypes.LPVOID]
        self._k.CloseHandle.argtypes = [wintypes.HANDLE]
        self.name = '\\\\.\\pipe\\cmeta-story-' + os.urandom(6).hex()
        made = [self._k.CreateNamedPipeW(self.name, 3, 8, 255, 4096, 4096, 0, None) for _ in range(16)]     # (3: both ways; 8: no clients of other machines)
        self._made = [h for h in made if h not in (None, wintypes.HANDLE(-1).value)]
        assert self._made, 'no pipe of the system could be made'

    def __enter__(self):
        return self

    def __exit__(self, *a):
        for h in self._made:
            self._k.CloseHandle(h)                          # (the program lets its pipe go: whoever waits at it is let go)


@ONLY_WINDOWS
@pytest.mark.parametrize('when', ['it lies there', 'it is put there after the look at the name'])
def test_a_link_to_a_pipe_under_the_name_of_the_list_is_not_waited_for_on_windows(tmp_path, monkeypatch, when):
    """No pipe lies in a folder on Windows - a LINK does, and it can lead to a pipe of the system that a program keeps
    and never writes into. What was OPENED is asked what it is, there too: the look at the list says that no plain
    file lies under its name, the mark of the list is empty, and neither waits (inside the small lock of the process
    the readers of every other repository would wait behind it)."""
    root, key, row = make(tmp_path)
    listed = root / pr.LIST_FILE
    as_it_was = os.stat(str(listed))
    real, fired = os.stat, []
    victim = os.path.normcase(os.path.abspath(str(listed)))

    def stat(p, *a, **k):
        if isinstance(p, (str, os.PathLike)) and os.path.normcase(os.path.abspath(os.fspath(p))) == victim and not fired:
            fired.append(1)
            return as_it_was                                # (the look at the name: the plain file of a moment ago)
        return real(p, *a, **k)

    with PipeOfTheSystem() as pipe:
        os.remove(str(listed))
        link_or_skip(pipe.name, listed)
        pr._lists.clear()
        with monkeypatch.context() as m:
            if when != 'it lies there':
                m.setattr(os, 'stat', stat)
            said = not_waited_for(lambda: pr.list_look(row, key, 'file'))
        mark = not_waited_for(lambda: pr.list_mark(str(root)))
    assert said == (None, 'kind') and mark == '', (said, mark, fired)
    assert bool(fired) == (when != 'it lies there'), fired


@pytest.mark.parametrize('how', ['a link to itself', 'two links to each other'])
def test_a_link_that_leads_round_in_a_circle_under_the_name_of_the_list_is_no_plain_file(tmp_path, monkeypatch, how):
    """A link that leads round in a circle is no file that "cannot be read at this moment" - a moment later it is the
    same. The look says that no plain file lies under the list's name; a writer goes on as with no list: it says
    that there is none, not "again in a moment"; and the mark is empty."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    listed = root / pr.LIST_FILE
    os.remove(str(listed))
    if how == 'a link to itself':
        link_or_skip(listed, listed)
    else:
        other = root / '.round'
        link_or_skip(listed, other)
        link_or_skip(other, listed)
    pr._lists.clear()
    look = pr.list_look(row, key, 'file')
    got = []
    writer = raised(lambda: got.append(pr.list_for_writer(row, key)))
    write_said = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n'))
    rec = {'the look': look, 'a writer said': writer[:80], 'a writer got': got, 'a write said': write_said[:160], 'the mark': pr.list_mark(str(root))}
    assert look == (None, 'kind') and writer == '' and got == [(None, 'kind')], rec
    assert 'no sealed list that opens' in write_said and UNREAD not in write_said, rec
    assert rec['the mark'] == '' and not (root / 'demo.person' / 'p2' / 'other.txt').exists(), rec


def test_the_moment_begins_again_with_every_read_that_fails_inside_it(tmp_path, monkeypatch):
    """Somebody KEEPS the list's file for longer than the moment. Every try that fails begins the moment again: the
    readers stay without patience for as long as the file cannot be read - they are not patient again one moment
    after the FIRST failure, each with the small lock of the process held for an eighth of a second. (The story
    rests on time: three looks two seconds apart, a moment of three seconds.)"""
    root, key, row = make(tmp_path)
    pr._lists.clear()
    monkeypatch.setattr(pr, 'UNREAD_MOMENT', 3.0)
    reads = ListReads(monkeypatch)
    reads.fail_after = 0                                    # (every read of the list's file fails)
    looks = []
    for pause in (0, 2.0, 2.0):
        time.sleep(pause)
        looks.append(pr.list_look(row, key)[1])
    rec = {'the looks': looks, 'the patience of each read': list(reads.patient)}
    assert looks == ['unread'] * 3 and reads.failed == 3, rec
    assert reads.patient == [True, False, False], rec       # (the third look: four seconds after the first failure, two after the last)
    reads.fail_after = None
    after = pr.list_look(row, key)
    assert after[1] == 'ok' and reads.patient[3:] == [False], (rec, after[1], reads.patient)      # (it can be read again: read at once)


COPIED = 'demo.person/from-a/_cmeta.yaml'               # the meta of the copy, as the list of the repository that it went to names it


def copied_and_written_with_its_own_uid(tmp_path, monkeypatch, new, cut = False):
    """p1 of one sealed-only repository copied into another one (as the command does it: the folder, then moved()),
    then its meta written with a UID of its own - `cut`: the writer is killed before its last write of the list, and
    the next writer of the repository settles what it left."""
    (ra, ka, rowa), (rb, kb, rowb), src, dst = two(tmp_path, monkeypatch)
    assert pr.move_refused(str(src), str(dst)) is None
    shutil.copytree(str(src), str(dst))
    assert raised(lambda: pr.moved(str(src), str(dst), copy = True)) == ''
    came = from_file(rowb, kb)['artifacts'].get(P1)
    assert came and came['meta'] == COPIED, came            # the state: the copy is vouched for under the UID that came along
    meta = ('artifact: from-a,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p1\n' % new).encode('utf-8')
    with monkeypatch.context() as m:
        seen = cut_at_the_second_write_of_the_list(m) if cut else None
        said = raised(lambda: pr.write_meta(rowb, kb, str(dst / '_cmeta.yaml'), meta))
    if cut:
        assert said.startswith('Cut') and len(seen) == 2, (said, seen)
        assert raised(lambda: pr.write_sealed(rowb, kb, str(rb / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')) == ''
    else:
        assert said == '', said
    Lb = from_file(rowb, kb)
    st = pr.status(str(rb), kb)
    return {'the lines that name the meta of the copy': sorted(u for u, a in Lb['artifacts'].items() if isinstance(a, dict) and a.get('meta') == COPIED),
            'the UID that came along has a line': P1 in Lb['artifacts'], 'under way': bool(Lb.get('was')),
            'not vouched for': {w: len(st[w]) for w in VOUCHED if st.get(w)},
            'the line where it was copied from': (from_file(rowa, ka)['artifacts'].get(P1) or {}).get('meta')}


@pytest.mark.parametrize('cut', [False, True], ids = ['the write is whole', 'the writer is killed before its last write of the list'])
@pytest.mark.parametrize('new', ['0000000000000001', 'ffffffffffffffff'], ids = ['a UID that sorts before the one that came along', 'a UID that sorts after it'])
def test_the_meta_of_a_copy_written_with_its_own_uid_takes_the_line_of_its_place(tmp_path, monkeypatch, new, cut):
    """A copy into another sealed-only repository comes with the meta of what was copied: until its own meta is
    written, the list of the repository that it went to vouches for that meta under the UID that came along. The
    write of its own meta - a UID of its own - takes that line away: ONE line names a meta, the line of the UID that
    the meta names. The list is then what the folder holds - status counts nothing that is not vouched for, whichever
    of the two UIDs sorts first -, also where the writer was killed before its last write of the list; and the
    repository that it was copied from keeps its line."""
    rec = copied_and_written_with_its_own_uid(tmp_path, monkeypatch, new, cut)
    assert rec['the lines that name the meta of the copy'] == [new] and not rec['the UID that came along has a line'], rec
    assert rec['not vouched for'] == {} and not rec['under way'], rec
    assert rec['the line where it was copied from'] == 'demo.person/p1/_cmeta.yaml', rec


def test_a_write_of_the_copys_own_meta_that_does_not_come_leaves_the_line_that_came_along(tmp_path, monkeypatch):
    """The write of the copy's own meta is refused when its files are to be put in place (another program has the
    sealed whole for itself): nothing of it came. The list is settled at once by what lies there - the meta that
    came along, vouched for under the UID that came along, as before the write; the UID of its own has no line."""
    (ra, ka, rowa), (rb, kb, rowb), src, dst = two(tmp_path, monkeypatch)
    shutil.copytree(str(src), str(dst))
    assert raised(lambda: pr.moved(str(src), str(dst), copy = True)) == ''
    before = whole(rb)
    meta = b'artifact: from-a,0000000000000001\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p1\n'
    real, fired = pr._put, []

    def put(tmp, path):
        if os.path.basename(str(path)) == pr.LIST_FILE:
            return real(tmp, path)                          # (the list itself is written: the files of the meta are not put in place)
        fired.append(os.path.basename(str(path)))
        raise PermissionError(13, 'made up: another program has this file for itself', str(path))

    with monkeypatch.context() as m:
        m.setattr(pr, '_put', put)
        said = raised(lambda: pr.write_meta(rowb, kb, str(dst / '_cmeta.yaml'), meta))
    Lb = from_file(rowb, kb)
    st = pr.status(str(rb), kb)
    rec = {'the write said': said[:120], 'puts that were refused': fired,
           'the lines that name the meta of the copy': sorted(u for u, a in Lb['artifacts'].items() if isinstance(a, dict) and a.get('meta') == COPIED),
           'under way': bool(Lb.get('was')), 'not vouched for': {w: len(st[w]) for w in VOUCHED if st.get(w)}}
    assert fired and said.startswith('PermissionError: '), rec
    assert rec['the lines that name the meta of the copy'] == [P1] and not rec['under way'] and rec['not vouched for'] == {}, rec
    assert {n: h for n, h in whole(rb).items() if n != pr.LIST_FILE} == {n: h for n, h in before.items() if n != pr.LIST_FILE}, rec


def test_a_link_under_the_name_of_a_lock_is_no_lock_file(tmp_path):
    """A lock is a plain file of the engine's own. A LINK under a lock's name - whatever it leads to: an empty file,
    which is what a lock holds, or nothing - is somebody's content: the look asks the name itself and follows no
    link. (A folder under such a name is asked the same; where a folder's size is above what a lock may hold, its
    size alone answers - a story with a folder does not show that the question is asked.)"""
    folder = tmp_path / 'f'
    folder.mkdir()
    (folder / 'empty').write_bytes(b'')
    link_or_skip(folder / 'empty', folder / 'a.yaml.lock')
    link_or_skip(folder / 'not-there', folder / 'b.yaml.lock')
    got = {n: files.lock_file_state(str(folder / n)) for n in ('a.yaml.lock', 'b.yaml.lock')}
    assert got == {'a.yaml.lock': 'content', 'b.yaml.lock': 'content'}, got
    assert not files.is_lock_file(str(folder / 'a.yaml.lock')) and not files.is_lock_file(str(folder / 'b.yaml.lock'))


###########################################################################################################
# an artifact that still waits: its UID is written nowhere else, and status names where it waits

def waits(tmp_path, monkeypatch, m):
    """The artifact p1 after a write of its meta that was cut, with a clear part that cannot be read: it stays under
    way. -> (root, key, row, the meta's file, the stand-in's `fired`)."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    with monkeypatch.context() as cut:
        seen = cut_at_the_second_write_of_the_list(cut)
        said = raised(lambda: pr.write_meta(row, key, str(meta), NEW_META))
    assert said.startswith('Cut') and len(seen) == 2
    fired = cannot_be_read(m, meta)
    assert raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')) == ''
    return root, key, row, meta, fired


def test_a_meta_with_the_uid_of_an_artifact_that_still_waits_is_not_written_into_another_folder(tmp_path, monkeypatch):
    """The list keeps ONE line of before per artifact. While p1 waits, a meta that names ITS UID is written into
    another folder - a place that is not under way itself. It is refused, and names the artifact that waits; the
    list is not changed, and the other folder gets no meta."""
    with monkeypatch.context() as m:
        root, key, row, meta, fired = waits(tmp_path, monkeypatch, m)
        under_way = from_file(row, key)
        line_kept = pr._was(under_way)[1].get(P1)
        elsewhere = root / 'demo.person' / 'p7' / '_cmeta.yaml'
        theirs = ('artifact: p7,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p7\n' % P1).encode('utf-8')
        listed = digest(root / pr.LIST_FILE)
        said = raised(lambda: pr.write_meta(row, key, str(elsewhere), theirs))
        after = from_file(row, key)
    rec = {'fired': len(fired), 'under way': sorted(pr._was(under_way)[1]), 'the write into the other folder said': said[:200],
           'the list changed': digest(root / pr.LIST_FILE) != listed, 'the other folder has a meta': elsewhere.exists()}
    assert fired and rec['under way'] == [P1] and line_kept is not None, rec
    assert said.startswith('PermissionError: ') and 'the artifact that this meta names (%s)' % P1 in said and 'is not settled' in said, rec
    assert 'status --open names the places' in said, rec
    assert not rec['the list changed'] and not rec['the other folder has a meta'] and pr._was(after)[1].get(P1) == line_kept, rec


def test_status_names_the_places_of_a_write_that_stays_under_way(tmp_path, monkeypatch):
    with monkeypatch.context() as m:
        root, key, row, meta, fired = waits(tmp_path, monkeypatch, m)
        st = pr.status(str(root), key)
    places = sorted(['demo.person/p1/' + pr.META_SEALED, 'demo.person/p1/_cmeta.yaml'])
    assert fired and st['list']['under_way'] == 2 and st['list']['under_way_at'] == places, (st['list'], places)
    pr.forget()
    pr._lists.clear()
    assert raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'third.txt'), b'a third file\n')) == ''
    settled = pr.status(str(root), key)['list']             # (the clear part can be read again: the next writer settled it)
    assert 'under_way' not in settled and 'under_way_at' not in settled, settled


def test_status_says_when_the_list_cannot_be_read(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    pr._lists.clear()
    reads = ListReads(monkeypatch)
    reads.failing = 10 ** 6
    st = pr.status(str(root), key)
    assert reads.failed >= 1 and st.get('list_unread') is True and st['list'] is None, {k: st.get(k) for k in ('list', 'list_unread')}
    reads.failing = 0
    st = pr.status(str(root), key)
    assert 'list_unread' not in st and isinstance(st['list'], dict), {k: st.get(k) for k in ('list', 'list_unread')}


###########################################################################################################
# the line of a meta is the line of the UID that the meta names

P2 = 'a1b2c3d4e5f60001'
OTHER_UIDS = pytest.mark.parametrize('other', ['0000000000000001', 'ffffffffffffffff'],
                                     ids = ['a UID that sorts before the one that the list had', 'a UID that sorts after it'])


def meta_of(alias, uid, more = ''):
    return ('artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up %s\n%s' % (alias, uid, alias, more)).encode('utf-8')


def lines_that_name(L, place):
    return sorted(u for u, a in L['artifacts'].items() if isinstance(a, dict) and a.get('meta') == place)


def counted(root, key):
    """What status counts as not vouched for, sealed or read: {word: how many}."""
    st = pr.status(str(root), key)
    return {w: len(st[w]) for w in VOUCHED if st.get(w)}


def test_an_artifact_renamed_to_the_name_of_one_that_was_deleted_takes_the_line_that_was_left_there(tmp_path, monkeypatch):
    """A folder that goes without the engine - removed by hand here - tells the sealed list nothing: the line of
    the artifact that was there stays, and names its meta. Another artifact is renamed to that name - as the command does it: the look, the turns, the folder, moved(). Its
    meta arrives at the place that the line names, and the line goes with the move: the line of a meta is the line
    of the UID that the meta names. status counts nothing, the artifact is read, and a writing back goes on."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    p1, p2 = root / 'demo.person' / 'p1', root / 'demo.person' / 'p2'
    place, elsewhere = 'demo.person/p2/_cmeta.yaml', '00000000000000b3'
    assert raised(lambda: pr.write_meta(row, key, str(root / 'demo.person' / 'p3' / '_cmeta.yaml'), meta_of('p3', elsewhere))) == ''
    shutil.rmtree(str(p2))
    left = lines_that_name(from_file(row, key), place)
    looked = pr.move_refused(str(p1), str(p2))
    with pr.move_turns(str(p1), str(p2)) as why:
        os.rename(str(p1), str(p2))
        said = raised(lambda: pr.moved(str(p1), str(p2)))
    L = from_file(row, key)
    pr.forget()
    rec = {'the line that the delete left': left, 'the looks said': [looked, why], 'moved said': said or 'nothing',
           'the lines that name the meta': lines_that_name(L, place), 'the UID of the one that was deleted has a line': P2 in L['artifacts'],
           'the line of an artifact that lies elsewhere names': (L['artifacts'].get(elsewhere) or {}).get('meta'),
           'counted': counted(root, key), 'left out': pr.unlisted({'repo_uid': row['uid'], 'artifact_uid': P1}, str(p2))}
    rec['a writing back said'] = raised(lambda: pr.unseal_repository(str(root), key))[:200] or 'nothing'
    assert left == [P2] and looked is None and why is None and said == '', rec
    assert rec['the lines that name the meta'] == [P1] and not rec['the UID of the one that was deleted has a line'], rec
    assert rec['the line of an artifact that lies elsewhere names'] == 'demo.person/p3/_cmeta.yaml', rec
    assert rec['counted'] == {} and rec['left out'] is False and rec['a writing back said'] == 'nothing', rec


def test_the_limit_an_artifact_whose_folder_was_removed_by_hand_and_is_put_back_as_it_was_is_vouched_for_again(tmp_path, monkeypatch):
    """A folder that goes WITHOUT the engine - removed by hand here - tells the sealed list nothing: its lines stay,
    and status counts their places as gone. Somebody who writes the folder and kept the files of the artifact puts
    them back, byte for byte: the list vouches for them as before - the artifact is read again, and status counts
    nothing. (A holder's delete tells the list, and an artifact that takes the name takes the folder in the list:
    test_protected_delete_tells_list.py.)"""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    p2 = root / 'demo.person' / 'p2'
    shutil.copytree(str(p2), str(tmp_path / 'kept'))
    shutil.rmtree(str(p2))
    pr.forget()
    gone = counted(root, key)
    shutil.copytree(str(tmp_path / 'kept'), str(p2))
    pr.forget()
    rec = {'counted while it is gone': gone, 'counted when it is back': counted(root, key),
           'left out when it is back': pr.unlisted({'repo_uid': row['uid'], 'artifact_uid': P2}, str(p2))}
    assert rec['counted while it is gone'] == {'gone': 2}, rec
    assert rec['counted when it is back'] == {} and rec['left out when it is back'] is False, rec


@OTHER_UIDS
def test_a_line_that_names_a_meta_under_another_uid_counts_for_nothing_and_goes_with_the_next_write(tmp_path, monkeypatch, other):
    """However a second line came to name a meta, the line that counts is the line of the UID that the meta names -
    as a reader asks. status counts nothing, whichever of the two UIDs sorts first (it does not keep one line per
    place), and the artifact is read. The next write of that meta by a holder takes the other line away."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    place = 'demo.person/p1/_cmeta.yaml'
    with pr.turn(str(root)):
        L = pr._list_to_write(row, key)
        L['artifacts'][other] = {'meta': place, 'sha256': '0' * 64}
        pr._write_list(row, key, L)
    pr.forget()
    rec = {'the lines that name the meta': lines_that_name(from_file(row, key), place), 'counted': counted(root, key),
           'left out': pr.unlisted({'repo_uid': row['uid'], 'artifact_uid': P1}, str(root / 'demo.person' / 'p1'))}
    rec['a write of the meta said'] = raised(lambda: pr.write_meta(row, key, str(root / 'demo.person' / 'p1' / '_cmeta.yaml'),
                                                                   meta_of('p1', P1, 'tags:\n- checked\n'))) or 'nothing'
    rec['the lines that name the meta after it'] = lines_that_name(from_file(row, key), place)
    rec['counted after it'] = counted(root, key)
    assert rec['the lines that name the meta'] == sorted([P1, other]), rec              # the state: two lines for one meta
    assert rec['counted'] == {} and rec['left out'] is False, rec
    assert rec['a write of the meta said'] == 'nothing' and rec['the lines that name the meta after it'] == [P1], rec
    assert rec['counted after it'] == {}, rec


@OTHER_UIDS
def test_while_the_write_of_a_copys_own_meta_is_under_way_the_line_of_before_is_its_line(tmp_path, monkeypatch, other):
    """The write of a copy's own meta takes the line of the UID that came along out of the list, and the list keeps
    it as a line of before. The writer is killed after its first write of the list, before a file is put in place:
    the folder holds the meta that came along, byte for byte. Until the next writer settles it the line of before is
    the line - a reader by the UID that the meta names is not left out, and status counts nothing, whichever of the
    two UIDs sorts first. The next writer settles it: the line that came along is back."""
    (ra, ka, rowa), (rb, kb, rowb), src, dst = two(tmp_path, monkeypatch)
    shutil.copytree(str(src), str(dst))
    assert raised(lambda: pr.moved(str(src), str(dst), copy = True)) == ''
    pr.forget()
    files_before = {n: h for n, h in whole(rb).items() if n != pr.LIST_FILE}
    real, refused = pr._put, []

    def put(tmp, path):
        if os.path.basename(str(path)) == pr.LIST_FILE:
            return real(tmp, path)
        refused.append(os.path.basename(str(path)))
        raise PermissionError(13, 'made up: the writer is stopped here', str(path))

    with monkeypatch.context() as m:
        seen = cut_at_the_second_write_of_the_list(m)       # (the list is written once, and never settled by this writer)
        m.setattr(pr, '_put', put)
        said = raised(lambda: pr.write_meta(rowb, kb, str(dst / '_cmeta.yaml'), meta_of('from-a', other)))
    pr.forget()
    pr._lists.clear()
    L = from_file(rowb, kb)
    rec = {'the write said': said[:60], 'writes of the list': len(seen), 'puts that did not come': refused,
           'every file is the one of before': {n: h for n, h in whole(rb).items() if n != pr.LIST_FILE} == files_before,
           'under way': sorted(pr._was(L)[1]), 'the lines that name the meta meanwhile': lines_that_name(L, COPIED),
           'left out meanwhile': pr.unlisted({'repo_uid': rowb['uid'], 'artifact_uid': P1}, str(dst)), 'counted meanwhile': counted(rb, kb)}
    settled = raised(lambda: pr.write_sealed(rowb, kb, str(rb / 'demo.person' / 'p2' / 'other.txt'), b'another file\n'))
    pr.forget()
    after = from_file(rowb, kb)
    rec.update({'the next writer said': settled or 'nothing', 'the lines that name the meta after it': lines_that_name(after, COPIED),
                'under way after it': bool(after.get('was')), 'counted after it': counted(rb, kb)})
    # the state: the writer was stopped after its first write of the list, and no file of it came
    assert said.startswith('Cut') and len(seen) == 2 and refused and rec['every file is the one of before'], rec
    assert P1 in rec['under way'] and rec['the lines that name the meta meanwhile'] == [other], rec
    assert rec['left out meanwhile'] is False and rec['counted meanwhile'] == {}, rec
    assert rec['the next writer said'] == 'nothing' and rec['the lines that name the meta after it'] == [P1], rec
    assert not rec['under way after it'] and rec['counted after it'] == {}, rec


def test_a_line_of_before_that_comes_back_beside_the_line_of_a_meta_counts_for_nothing(tmp_path, monkeypatch):
    """A line of BEFORE can come back for a meta that has its line by then. A holder writes the meta of p2 with the
    UID of p1 while another program has p2's clear part for itself: nothing of that write comes, and it stays under
    way - the list keeps the line of before of p1's UID, which names p1's meta. Meanwhile p1's meta is written with
    a UID of its own. The other program lets go and the next writer settles: the first write did not come, and its
    line of before is back - a second line for p1's meta, under a UID that the meta no longer names. It counts for
    nothing: status counts nothing, the artifact is read under its own UID, and the next write of the meta takes
    that line away."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    m1, m2 = root / 'demo.person' / 'p1' / '_cmeta.yaml', root / 'demo.person' / 'p2' / '_cmeta.yaml'
    place, new = 'demo.person/p1/_cmeta.yaml', '0000000000000001'
    real, refused = pr._put, []

    def put(tmp, path):
        if os.path.normcase(os.path.dirname(os.path.abspath(str(path)))) == os.path.normcase(str(m2.parent)):
            refused.append(os.path.basename(str(path)))
            raise PermissionError(13, 'made up: another program has this file for itself', str(path))
        return real(tmp, path)

    with monkeypatch.context() as m:
        fired = cannot_be_read(m, m2)
        m.setattr(pr, '_put', put)
        first = raised(lambda: pr.write_meta(row, key, str(m2), meta_of('p2', P1)))
        waits_for = sorted(pr._was(from_file(row, key))[1])
        second = raised(lambda: pr.write_meta(row, key, str(m1), meta_of('p1', new)))
    third = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n'))
    pr.forget()
    L = from_file(row, key)
    rec = {'1 said': first[:90], 'puts that were refused': refused, 'reads that failed': len(fired), 'under way after 1': waits_for,
           '2 said': second[:160] or 'nothing', '3 said': third or 'nothing', 'under way in the end': bool(L.get('was')),
           'the lines that name the meta of p1': lines_that_name(L, place), 'counted': counted(root, key),
           'left out': pr.unlisted({'repo_uid': row['uid'], 'artifact_uid': new}, str(m1.parent))}
    rec['a write of the meta said'] = raised(lambda: pr.write_meta(row, key, str(m1), meta_of('p1', new, 'tags:\n- checked\n'))) or 'nothing'
    rec['the lines that name the meta after it'] = lines_that_name(from_file(row, key), place)
    rec['counted after it'] = counted(root, key)
    assert first.startswith('PermissionError') and refused and fired and P1 in waits_for, rec      # the state of the first write: reached
    assert second == '' and third == '' and not rec['under way in the end'], rec
    assert rec['the lines that name the meta of p1'] == sorted([new, P1]), rec                      # the state: two lines for one meta
    assert rec['counted'] == {} and rec['left out'] is False, rec
    assert rec['a write of the meta said'] == 'nothing' and rec['the lines that name the meta after it'] == [new], rec
    assert rec['counted after it'] == {}, rec


def test_a_meta_that_the_list_names_under_the_uid_of_an_artifact_that_still_waits_gets_no_other_uid(tmp_path, monkeypatch):
    """The list keeps ONE line of before per artifact - also for a UID that the list names THIS meta under. A write
    of p1's meta is cut, and what lies at its clear part cannot be read (a folder lies there): p1's UID stays under
    way. Somebody who writes the folder puts a folder p9 there, with a clear meta that names p1's UID and a clear
    file, and the holder seals what waits, on their word: the line of p1's UID names p9's meta now, and the UID is
    still under way. A write of p9's meta with a UID of its own would take that line, and write over the line of
    before that the list keeps for p1's UID: it is refused, says under which UID the list names the meta, and the
    list is not changed."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    meta, there = root / 'demo.person' / 'p1' / '_cmeta.yaml', root / 'demo.person' / 'p9' / '_cmeta.yaml'
    with monkeypatch.context() as m:
        seen = cut_at_the_second_write_of_the_list(m)
        cut = raised(lambda: pr.write_meta(row, key, str(meta), NEW_META))
    os.remove(str(meta))
    meta.mkdir()
    write(there, meta_of('p9', P1))
    write(there.parent / 'note.txt', 'written in clear by a program\n')
    sealing = raised(lambda: pr.seal_repository(str(root), key, take_clear = True))
    before = from_file(row, key)
    kept = pr._was(before)[1].get(P1)
    listed = digest(root / pr.LIST_FILE)
    said = raised(lambda: pr.write_meta(row, key, str(there), meta_of('p9', '0000000000000001')))
    after = from_file(row, key)
    rec = {'the cut write said': cut[:20], 'writes of the list by it': len(seen), 'the sealing said': sealing[:120] or 'nothing',
           'under way before the write': sorted(pr._was(before)[1]), 'files under way': sorted(pr._was(before)[0]),
           'the line of the UID of p1 names': (before['artifacts'].get(P1) or {}).get('meta'), 'the write at p9 said': said[:330] or 'nothing',
           'the list changed': digest(root / pr.LIST_FILE) != listed,
           'the list still keeps the line of before': pr._was(after)[1].get(P1) == kept and kept is not None}
    # the state: reached - the UID is under way, its line names the meta of p9, and the sealed whole of p9 is not under way
    assert cut.startswith('Cut') and len(seen) == 2 and sealing == '', rec
    assert P1 in rec['under way before the write'] and rec['the line of the UID of p1 names'] == 'demo.person/p9/_cmeta.yaml', rec
    assert 'demo.person/p9/' + pr.META_SEALED not in rec['files under way'], rec
    assert said.startswith('PermissionError: ') and 'is not settled' in said, rec
    assert 'the artifact under whose UID the sealed list names this meta (%s)' % P1 in said, rec
    assert not rec['the list changed'] and rec['the list still keeps the line of before'], rec


###########################################################################################################
# at the command line, in a cMeta home of its own: every step is a process of its own

REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# what a call with the machine's own keys reads of an artifact folder: its _desc and the price of its whole meta
PROBE = '''
import json, os, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm)
pr.set_keys(keys)
folder = sys.argv[1]
out = {}
try:
    out['desc'] = pr.read_text(os.path.join(folder, '_desc.yaml'))
except Exception as e:
    out['desc'] = 'NOT READ ' + type(e).__name__
row = pr.row_of(folder)
try:
    m = pr._full_meta(row, keys.get(row['uid']), folder) if row is not None else None
    out['price'] = m.get('price') if isinstance(m, dict) else None
except Exception as e:
    out['price'] = 'NOT READ ' + type(e).__name__
print('ANSWER ' + json.dumps(out))
'''

# ONE command line in this process, with the engine's read of ONE sealed list made to fail (`how`); says "FIRED <n>".
#   turns    when the move takes its turns and looks at the lists - before the folder is moved
#   moved    when the files that came along are to be sealed again - after the folder was moved
#   always   at every read (another program keeps the file for itself)
#   first    at the first read that the COMMAND makes, once (another program has the file for itself for one moment;
#            a read that is made while the machine's own keys are opened, before the command, is not the command's)
#   mark     at the first read that takes the mark of the list (list_mark), once
#   opening  at the first read that is made while the machine's own keys are opened (machine_keys), once
#   turn     at the first read that the sealing makes, inside its turn (seal_repository), once
#   no-note  as `first` - and this machine cannot keep the note that the command puts back (says "NOT-KEPT <n>")
#   later    when a move has its turns for another artifact than the first one of this command line
AT_THE_COMMAND_LINE = '''
import os
import runpy
import sys
from cmeta import protected as pr
how, victim = sys.argv[1], os.path.normcase(os.path.abspath(sys.argv[2]))
fired, real = [], pr._read


def under(name):
    f = sys._getframe(2)
    while f is not None:
        if f.f_code.co_name == name:
            return True
        f = f.f_back
    return False


moved_first = []


def later():
    f = sys._getframe(2)
    while f is not None:
        if f.f_code.co_name == 'move_turns':
            src = os.path.normcase(os.path.abspath(str(f.f_locals.get('src'))))
            if not moved_first:
                moved_first.append(src)
            return src != moved_first[0]
        f = f.f_back
    return False


def read(p, patient = True):
    not_the_first = how == 'later' and later()
    if os.path.normcase(os.path.abspath(str(p))) == victim and (how == 'always' or (how == 'turns' and under('move_turns'))
                                                              or (how == 'moved' and under('_moved'))
                                                              or (how in ('first', 'no-note') and not fired and not under('machine_keys'))
                                                              or (how == 'mark' and not fired and under('list_mark'))
                                                              or (how == 'opening' and not fired and under('machine_keys'))
                                                              or (how == 'turn' and not fired and under('seal_repository'))
                                                              or not_the_first):
        fired.append(1)
        raise PermissionError(13, 'made up: another program has this file for itself', str(p))
    return real(p, patient)


pr._read = read
not_kept = []
if how == 'no-note':
    pr.put_machine_note_back = lambda cm, name, note: bool(not_kept.append(1))
sys.argv = ['cmeta'] + sys.argv[3:]
code = 0
try:
    runpy.run_module('cmeta', run_name = '__main__')
except SystemExit as e:
    code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
sys.stdout.flush()
print('FIRED %d' % len(fired), flush = True)
print('NOT-KEPT %d' % len(not_kept), flush = True)
sys.exit(code)
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self, auto = False):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        return e

    def run(self, words, auto = False, timeout = 600):
        p = subprocess.run([sys.executable, '-B'] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(auto), timeout = timeout)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, auto = False):
        return self.run(['-m', 'cmeta'] + list(args), auto)

    def with_a_list_that_cannot_be_read(self, how, victim, *args):
        """(exit code, how often the read was refused, what was printed) of one command line (the machine's keys open)."""
        rc, out = self.run(['-c', AT_THE_COMMAND_LINE, how, str(victim)] + list(args), auto = True)
        fired = re.findall(r'^FIRED (\d+)$', out, re.M)
        return rc, (int(fired[-1]) if fired else None), out

    def answer(self, *args, auto = False):
        rc, out = self.cx(*(list(args) + ['-j']), auto = auto)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):])
        except ValueError:
            return rc, {}

    def found(self, *args):
        rc, r = self.answer('demo.gpu', 'find', *args, auto = True)
        return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts') or [])

    def status(self, repo):
        rc, r = self.answer('protection', 'status', repo, '--unattended')
        return {k: (len(v) if isinstance(v, list) else v) for k, v in (r.get('status') or {}).items() if k != 'list'}

    def reads(self, folder):
        rc, out = self.run(['-c', PROBE, str(folder)])
        assert 'ANSWER ' in out, out[-800:]
        return json.loads(out.rsplit('ANSWER ', 1)[1].splitlines()[0])


def names(folder):
    folder = pathlib.Path(folder)
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else None


VOUCHED = ('waiting', 'clear_beside_sealed', 'not_opening', 'meta_waiting', 'not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed')
MOVES = {'g-turns-from': ('turns', 'r-from'), 'g-turns-to': ('turns', 'r-to'), 'g-moved-from': ('moved', 'r-from')}
MANY = ['g-many-a', 'g-many-b']


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('lists-look')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-from': '1b2c3d4e5f607182', 'r-to': '3d4e5f6071829304'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (GPU, CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0

    for repo, aliases in (('r-from', sorted(MOVES) + ['g-stays', 'g-copy', 'g-ren'] + MANY), ('r-to', ['g-there'])):
        for a in aliases:
            rc, out = home.cx('demo.gpu', 'add', '%s:%s' % (repo, a), '--meta.price=the price of %s' % a, '--tags=demo', '-q')
            assert rc == 0, out
            write(box / repo / 'demo.gpu' / a / '_desc.yaml', 'note: the text of %s\n' % a)
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    for repo in ('r-from', 'r-to'):
        rc, out = home.cx('protection', 'protect', repo, '--for=t-machine', '--sealed_only', '-q')
        assert rc == 0, out[-300:]
    assert home.cx('--reindex', '-q')[0] == 0

    gpu = lambda repo, alias: box / repo / 'demo.gpu' / alias
    lists = {r: box / r / pr.LIST_FILE for r in ('r-from', 'r-to')}
    s = {'home': home, 'box': box, 'found at the start': home.found('r-from:*')}

    # a move whose list cannot be read: nothing is moved - and the same move a moment later
    for alias, (how, victim) in sorted(MOVES.items()):
        before = (whole(box / 'r-from'), whole(box / 'r-to'))
        rc, fired, out = home.with_a_list_that_cannot_be_read(how, lists[victim], 'demo.gpu', 'move', 'r-from:' + alias, 'r-to:', '-q')
        s[alias] = {'rc': rc, 'fired': fired, 'out': out,
                    'every file is the one of before': (whole(box / 'r-from'), whole(box / 'r-to')) == before,
                    'where it was': names(gpu('r-from', alias)), 'where it would go': names(gpu('r-to', alias)),
                    'reads where it was': home.reads(gpu('r-from', alias))}
    s['found after the refusals'] = home.found('r-from:*')
    for alias in sorted(MOVES):
        rc, out = home.cx('demo.gpu', 'move', 'r-from:' + alias, 'r-to:', '-q', auto = True)
        s[alias].update({'again rc': rc, 'again out': out, 'left': names(gpu('r-from', alias)), 'reads where it is now': home.reads(gpu('r-to', alias))})
    s['found in the end'] = (home.found('r-from:*'), home.found('r-to:*'))
    s['status in the end'] = (home.status('r-from'), home.status('r-to'))

    # several artifacts in ONE command: the list cannot be read when the second of them has its turns
    rc, fired, out = home.with_a_list_that_cannot_be_read('later', lists['r-from'], 'demo.gpu', 'move', 'r-from:g-many-*', 'r-to:', '-q')
    many = {'rc': rc, 'fired': fired, 'out': out,
            'stayed': [a for a in MANY if names(gpu('r-from', a))], 'went': [a for a in MANY if names(gpu('r-to', a))]}
    many['reads'] = {a: home.reads(gpu('r-to' if a in many['went'] else 'r-from', a)) for a in MANY}
    many['status'] = (home.status('r-from'), home.status('r-to'))
    rc, out = home.cx('demo.gpu', 'move', 'r-from:g-many-*', 'r-to:', '-q', auto = True)
    many.update({'again rc': rc, 'again out': out,
                 'there in the end': [a for a in MANY if names(gpu('r-to', a)) and not names(gpu('r-from', a))],
                 'reads in the end': {a: home.reads(gpu('r-to', a)) for a in MANY}})
    s['many'] = many

    # a COPY that is refused after the folder was copied, a RENAME that is refused after the folder was renamed - and
    # the same commands a moment later
    both = lambda: (whole(box / 'r-from'), whole(box / 'r-to'))
    before, found_before = both(), (home.found('r-from:*'), home.found('r-to:*'))
    rc, fired, out = home.with_a_list_that_cannot_be_read('moved', lists['r-to'], 'demo.gpu', 'copy', 'r-from:g-copy', 'r-to:', '-q')
    s['copy'] = {'rc': rc, 'fired': fired, 'out': out, 'every file is the one of before': both() == before, 'the copy': names(gpu('r-to', 'g-copy')),
                 'found before': found_before, 'found': (home.found('r-from:*'), home.found('r-to:*'))}
    rc, out = home.cx('demo.gpu', 'copy', 'r-from:g-copy', 'r-to:', '-q', auto = True)
    s['copy'].update({'again rc': rc, 'again out': out, 'reads the copy': home.reads(gpu('r-to', 'g-copy')),
                      'reads the one that was copied': home.reads(gpu('r-from', 'g-copy'))})
    before = both()
    rc, fired, out = home.with_a_list_that_cannot_be_read('moved', lists['r-from'], 'demo.gpu', 'move', 'r-from:g-ren', 'g-ren2', '-q')
    s['rename'] = {'rc': rc, 'fired': fired, 'out': out, 'every file is the one of before': both() == before,
                   'under the old name': names(gpu('r-from', 'g-ren')), 'under the new name': names(gpu('r-from', 'g-ren2')),
                   'reads under the old name': home.reads(gpu('r-from', 'g-ren'))}
    rc, out = home.cx('demo.gpu', 'move', 'r-from:g-ren', 'g-ren2', '-q', auto = True)
    s['rename'].update({'again rc': rc, 'again out': out, 'reads under the new name': home.reads(gpu('r-from', 'g-ren2')),
                        'found in the end': home.found('r-from:*')})
    s['status after the copy and the rename'] = (home.status('r-from'), home.status('r-to'))

    # the three commands while another program keeps the list for itself
    before = whole(box / 'r-from')
    write(gpu('r-from', 'g-stays') / 'waits.txt', 'written in clear by a program\n')
    with_clear = whole(box / 'r-from')
    for name, words in (('status', ['protection', 'status', 'r-from', '--unattended']),
                        ('protect', ['protection', 'protect', 'r-from', '--unattended', '-q']),
                        ('protect --take_clear', ['protection', 'protect', 'r-from', '--unattended', '--take_clear', '-q']),
                        ('unprotect', ['protection', 'unprotect', 'r-from', '--unattended', '-q'])):
        rc, fired, out = home.with_a_list_that_cannot_be_read('always', lists['r-from'], *words)
        s[name] = {'rc': rc, 'fired': fired, 'out': out, 'every file is the one of before': whole(box / 'r-from') == with_clear}
    rc, out = home.cx('protection', 'protect', 'r-from', '--unattended', '--take_clear', '-q')
    s['taken'] = {'rc': rc, 'out': out, 'status': home.status('r-from'), 'the clear file is gone': not (gpu('r-from', 'g-stays') / 'waits.txt').exists()}

    # a writing back whose first look at the list fails, once - and the same command a moment later
    sealed = whole(box / 'r-from')
    rc, fired, out = home.with_a_list_that_cannot_be_read('first', lists['r-from'], 'protection', 'unprotect', 'r-from', '--unattended', '-q')
    s['unprotect, one moment'] = {'rc': rc, 'fired': fired, 'out': out, 'every file is the one of before': whole(box / 'r-from') == sealed}
    rc, out = home.cx('protection', 'unprotect', 'r-from', '--unattended', '-q')
    s['written back'] = {'rc': rc, 'out': out, 'clear again': (gpu('r-from', 'g-stays') / '_desc.yaml').is_file(),
                         'sealed files left': len([n for n in names_of(box / 'r-from') if n.endswith(SUFFIX) and n not in (pr.KEY_FILE, pr.LIST_FILE)])}

    # the sealing that follows, which cannot read the list for one moment - twice: at the look that opens the list,
    # then at the read that takes its mark. This machine's note of its unprotect is not used up by either: the same
    # command a moment later seals on that note, with no word of the holder
    clear = whole(box / 'r-from')
    noted = notes_of(home)
    time.sleep(1.1)                                         # (a note says its second: one that were written anew would say another)
    s['protect, one moment'] = {}
    for how in ('first', 'mark'):
        rc, fired, out = home.with_a_list_that_cannot_be_read(how, lists['r-from'], 'protection', 'protect', 'r-from', '--unattended', '-q')
        s['protect, one moment'][how] = {'rc': rc, 'fired': fired, 'out': out, 'every file is the one of before': whole(box / 'r-from') == clear,
                                         'the notes before': len(noted), 'the notes are as they were': notes_of(home) == noted}
    rc, out = home.cx('protection', 'protect', 'r-from', '--unattended', '-q')
    s['sealed again'] = {'rc': rc, 'out': out, 'status': home.status('r-from'), 'reads': home.reads(gpu('r-from', 'g-stays'))}

    # a writing back that cannot take the mark of the list that it wrote: it says that this machine keeps no note, and
    # the sealing that follows asks for the holder's word
    rc, fired, out = home.with_a_list_that_cannot_be_read('mark', lists['r-to'], 'protection', 'unprotect', 'r-to', '--unattended', '-q')
    s['no note'] = {'rc': rc, 'fired': fired, 'out': out}
    rc, out = home.cx('protection', 'protect', 'r-to', '--unattended', '-q')
    s['no note'].update({'then rc': rc, 'then out': out})
    rc, out = home.cx('protection', 'protect', 'r-to', '--unattended', '--take_clear', '-q')
    s['no note'].update({'on the word rc': rc, 'on the word out': out, 'status': home.status('r-to')})


    # the sealing's own look at the list, inside its turn - a moment after the command's -, cannot read it: the command
    # takes the block that it had put back out again and puts the note back; the same command a moment later seals
    rc, out = home.cx('protection', 'unprotect', 'r-from', '--unattended', '-q')
    s['turn'] = {'unprotect rc': rc, 'unprotect out': out}
    clear, noted = whole(box / 'r-from'), notes_of(home)
    time.sleep(1.1)
    rc, fired, out = home.with_a_list_that_cannot_be_read('turn', lists['r-from'], 'protection', 'protect', 'r-from', '--unattended', '-q')
    s['turn'].update({'rc': rc, 'fired': fired, 'out': out, 'every file is the one of before': whole(box / 'r-from') == clear,
                      'the notes before': len(noted), 'the notes are as they were': notes_of(home) == noted})
    rc, out = home.cx('protection', 'protect', 'r-from', '--unattended', '-q')
    s['turn'].update({'again rc': rc, 'again out': out, 'status': home.status('r-from'), 'reads': home.reads(gpu('r-from', 'g-stays'))})

    # the same sealing, and this machine cannot keep the note that the command puts back: the command says that
    # too, and the protect that follows asks for the holder's word
    rc, out = home.cx('protection', 'unprotect', 'r-from', '--unattended', '-q')
    s['note not kept'] = {'unprotect rc': rc, 'unprotect out': out}
    rc, fired, out = home.with_a_list_that_cannot_be_read('no-note', lists['r-from'], 'protection', 'protect', 'r-from', '--unattended', '-q')
    s['note not kept'].update({'rc': rc, 'fired': fired, 'out': out, 'not kept': int((re.findall(r'^NOT-KEPT (\d+)$', out, re.M) or ['-1'])[-1])})
    rc, out = home.cx('protection', 'protect', 'r-from', '--unattended', '-q')
    s['note not kept'].update({'then rc': rc, 'then out': out})
    rc, out = home.cx('protection', 'protect', 'r-from', '--unattended', '--take_clear', '-q')
    s['note not kept'].update({'on the word rc': rc, 'on the word out': out, 'status': home.status('r-from'),
                               'reads': home.reads(gpu('r-from', 'g-stays'))})

    # the list cannot be read at the moment when the machine's own keys are opened, before the command: said as what
    # it is - and the command, a moment later, reads
    rc, fired, out = home.with_a_list_that_cannot_be_read('opening', lists['r-from'], 'demo.gpu', 'find', 'r-from:g-stays', '-q')
    s['opening'] = {'rc': rc, 'fired': fired, 'out': out}

    # (where a pipe can lie in a folder) a pipe under the name of the other repository's list: no command waits at it
    s['pipe'] = {}

    def three_commands():
        for name, words in (('status', ['protection', 'status', 'r-to', '--unattended']),
                            ('protect', ['protection', 'protect', 'r-to', '--unattended', '-q']),
                            ('unprotect', ['protection', 'unprotect', 'r-to', '--unattended', '-q'])):
            try:
                rc, out = home.run(['-m', 'cmeta'] + words, timeout = 120)
            except subprocess.TimeoutExpired:
                rc, out = None, 'NOT ENDED in two minutes'
            # (os.path.isfile: pathlib's is_file raises before Python 3.13 when the instances of the system's pipe are busy)
            s['pipe'][name] = {'rc': rc, 'out': out, 'still a pipe': not os.path.isfile(str(lists['r-to'])) and os.path.lexists(str(lists['r-to']))}

    if sys.platform != 'win32':
        os.remove(str(lists['r-to']))
        os.mkfifo(str(lists['r-to']))
        three_commands()
    else:
        # (no pipe lies in a folder on Windows: a LINK does, and leads to a pipe of the system that this story keeps
        # and never writes into - where this account may make a link in a folder)
        with PipeOfTheSystem() as pipe:
            try:
                os.symlink(pipe.name, str(box / 'a-link'))
                os.remove(str(box / 'a-link'))
            except (OSError, NotImplementedError) as e:
                s['pipe'] = {'no link': type(e).__name__}
            else:
                os.remove(str(lists['r-to']))
                os.symlink(pipe.name, str(lists['r-to']))
                three_commands()
    return s


@pytest.mark.parametrize('alias', sorted(MOVES))
def test_at_the_command_a_move_whose_list_cannot_be_read_moves_nothing(story, alias):
    """The list of the repository that the artifact leaves, or of the one that it goes to, cannot be read when the
    move has its turns - or when its files are to be sealed again. The command says so and that nothing was moved:
    every file of both repositories is the one of before, the artifact is where it was and is read there."""
    s = story[alias]
    said = s['out'][-700:]
    assert s['fired'] and s['fired'] >= 1 and s['rc'] != 0, said
    assert ('%s" is where it was, nothing of it was moved or copied' % alias) in s['out'] and UNREAD in s['out'], said
    assert s['every file is the one of before'] and s['where it would go'] is None and s['where it was'], (said, s['where it was'], s['where it would go'])
    assert s['reads where it was'] == {'desc': 'note: the text of %s\n' % alias, 'price': 'the price of %s' % alias}, s['reads where it was']
    assert alias in story['found after the refusals'] and story['found after the refusals'] == story['found at the start']


def test_at_the_command_a_move_of_several_artifacts_names_the_one_that_stayed_where_it_was(story):
    """Two artifacts are moved by ONE command, and the list of the repository that they leave cannot be read when
    the second of them has its turns. The first was moved, whole; the command names the folder of the second, which
    is where it was - it does not say that nothing at all was moved. Both are read where they are, nothing waits in
    either repository, and the same command a moment later moves the one that stayed."""
    s = story['many']
    said = s['out'][-900:]
    assert s['fired'] and s['fired'] >= 1 and s['rc'] != 0 and UNREAD in s['out'], said
    assert len(s['stayed']) == 1 and len(s['went']) == 1 and sorted(s['stayed'] + s['went']) == MANY, (s['stayed'], s['went'], said)
    stayed, went = s['stayed'][0], s['went'][0]
    assert ('%s" is where it was, nothing of it was moved or copied' % stayed) in s['out'], said
    assert ('%s" is where it was' % went) not in s['out'], said
    for a in MANY:
        assert s['reads'][a] == {'desc': 'note: the text of %s\n' % a, 'price': 'the price of %s' % a}, (a, s['reads'][a])
    for st in s['status']:
        assert st.get('sealed_only') is True and all(not st.get(w) for w in VOUCHED) and not st.get('list_under_way'), st
    assert s['again rc'] == 0 and s['there in the end'] == MANY, s['again out'][-700:]
    for a in MANY:
        assert s['reads in the end'][a] == {'desc': 'note: the text of %s\n' % a, 'price': 'the price of %s' % a}, (a, s['reads in the end'][a])


@pytest.mark.parametrize('alias', sorted(MOVES))
def test_at_the_command_the_same_move_goes_through_when_the_list_can_be_read(story, alias):
    s = story[alias]
    assert s['again rc'] == 0, s['again out'][-700:]
    assert s['left'] is None and s['reads where it is now'] == {'desc': 'note: the text of %s\n' % alias, 'price': 'the price of %s' % alias}, s
    left, arrived = story['found in the end']
    assert alias not in left and alias in arrived, story['found in the end']
    for st in story['status in the end']:
        assert st.get('sealed_only') is True and all(not st.get(w) for w in VOUCHED) and not st.get('list_under_way'), st


@pytest.mark.parametrize('command', ['protect', 'protect --take_clear', 'unprotect'])
def test_at_the_command_a_sealing_and_a_writing_back_say_that_the_list_cannot_be_read(story, command):
    """Another program keeps the list for itself. `protect` - with `--take_clear` too, which would make a list anew
    where there is none - and `unprotect` say that it cannot be read at this moment, and change no file."""
    s = story[command]
    assert s['fired'] and s['rc'] != 0 and UNREAD in s['out'] and s['every file is the one of before'], s['out'][-700:]
    assert story['taken']['rc'] == 0 and story['taken']['the clear file is gone'], story['taken']['out'][-500:]
    assert all(not story['taken']['status'].get(w) for w in VOUCHED), story['taken']['status']


def test_at_the_command_a_writing_back_whose_first_look_at_the_list_fails_writes_nothing_back(story):
    """The list cannot be read for ONE moment, at the first look of `unprotect`. The command does not go on as if
    there were no list - it would write the repository back without having written down what this machine
    remembers of it. It says so, changes no file, and the same command a moment later writes the repository back."""
    s = story['unprotect, one moment']
    assert s['fired'] == 1 and s['rc'] != 0 and UNREAD in s['out'] and s['every file is the one of before'], s['out'][-700:]
    done = story['written back']
    assert done['rc'] == 0 and done['clear again'] and done['sealed files left'] == 0, (done['out'][-500:], done['sealed files left'])


@pytest.mark.parametrize('command', ['status', 'protect', 'unprotect'])
def test_at_the_command_a_pipe_under_the_name_of_the_list_is_not_waited_for(story, command):
    """Somebody who writes the folder put a pipe under the name of the sealed list - on Windows a link that leads to
    a pipe of the system. No command of a holder waits at it: each one ends."""
    if 'no link' in story['pipe']:
        pytest.skip('no link can be made in a folder here: %s' % story['pipe']['no link'])
    s = story['pipe'][command]
    assert s['rc'] is not None, s['out'][-300:]


def test_at_the_command_status_says_that_the_list_cannot_be_read(story):
    s = story['status']
    assert s['fired'] and 'list not read' in s['out'] and s['every file is the one of before'], s['out'][-700:]


def notes_of(home):
    """The notes that this machine keeps of its unprotects, as the artifact of the pins of the home's own repository
    holds them: {the name of a note: '<the mark of a list>@<when>'}."""
    kept = {}
    for f in sorted((pathlib.Path(home.path) / 'repos').glob('*/config/%s/data.json' % pr.PINS)):
        data = json.loads(f.read_text(encoding = 'utf-8'))
        kept.update({k: v for k, v in data.items() if k.startswith(pr.NOTE)})
    return kept


def test_at_the_command_a_copy_that_is_refused_after_the_folder_was_copied_leaves_no_copy(story):
    """The list of the repository that the copy goes to cannot be read when its files are to be sealed again - after
    the folder was copied. The command says so and that nothing was copied: no copy is left, every file of both
    repositories is the one of before, and the same command a moment later makes the copy, which is read."""
    s = story['copy']
    said = s['out'][-700:]
    assert s['fired'] and s['fired'] >= 1 and s['rc'] != 0 and UNREAD in s['out'], said
    assert 'g-copy" is where it was, nothing of it was moved or copied' in s['out'], said
    assert s['the copy'] is None and s['every file is the one of before'] and s['found'] == s['found before'], (said, s['the copy'], s['found'])
    assert s['again rc'] == 0, s['again out'][-500:]
    text = {'desc': 'note: the text of g-copy\n', 'price': 'the price of g-copy'}
    assert s['reads the copy'] == text and s['reads the one that was copied'] == text, (s['reads the copy'], s['reads the one that was copied'])


def test_at_the_command_a_rename_that_is_refused_after_the_folder_was_renamed_puts_the_name_back(story):
    """A rename inside one sealed-only repository, refused after the folder was renamed: the folder has its old name
    again, every file is the one of before, the artifact is read under the old name - and the same command a moment
    later renames it. Nothing waits in either repository afterwards."""
    s = story['rename']
    said = s['out'][-700:]
    assert s['fired'] and s['fired'] >= 1 and s['rc'] != 0 and UNREAD in s['out'], said
    assert 'g-ren" is where it was, nothing of it was moved or copied' in s['out'], said
    assert s['under the old name'] and s['under the new name'] is None and s['every file is the one of before'], (said, s['under the new name'])
    text = {'desc': 'note: the text of g-ren\n', 'price': 'the price of g-ren'}
    assert s['reads under the old name'] == text, s['reads under the old name']
    assert s['again rc'] == 0 and s['reads under the new name'] == text, (s['again out'][-500:], s['reads under the new name'])
    assert 'g-ren2' in s['found in the end'] and 'g-ren' not in s['found in the end'], s['found in the end']
    for st in story['status after the copy and the rename']:
        assert st.get('sealed_only') is True and all(not st.get(w) for w in VOUCHED) and not st.get('list_under_way'), st


@pytest.mark.parametrize('how', ['first', 'mark'])
def test_at_the_command_a_sealing_that_cannot_read_the_list_for_one_moment_keeps_the_note_of_this_machine(story, how):
    """After this machine's own `unprotect`, `protect` cannot read the list for ONE moment - at the look that opens it
    ('first'), or at the read that takes its mark ('mark'). It says so and does nothing. The note that this machine
    keeps of its unprotect, which every protect uses up, is put back as it was - with its own time, a note counts for
    a day -: the same command a moment later seals on that note - with no word of the holder (--take_clear) - and
    makes the list anew."""
    s = story['protect, one moment'][how]
    assert s['fired'] == 1 and s['rc'] != 0 and UNREAD in s['out'] and s['every file is the one of before'], s['out'][-700:]
    assert s['the notes before'] >= 1 and s['the notes are as they were'], {k: v for k, v in s.items() if k != 'out'}
    done = story['sealed again']
    assert done['rc'] == 0 and 'this machine wrote it back in clear with unprotect' in done['out'], done['out'][-700:]
    assert done['status'].get('sealed_only') is True and all(not done['status'].get(w) for w in VOUCHED), done['status']
    assert done['reads'] == {'desc': 'note: the text of g-stays\n', 'price': 'the price of g-stays'}, done['reads']


def test_at_the_command_a_writing_back_that_cannot_take_the_mark_of_its_list_says_that_no_note_is_kept(story):
    """`unprotect` wrote everything back and the list that says so, and cannot read that list for its mark at this
    moment: it says that this machine keeps no note of the unprotect. The `protect` that follows asks for the
    holder's word, as the warning said, and seals on it."""
    s = story['no note']
    assert s['fired'] == 1 and s['rc'] == 0 and 'keeps no note of the unprotect' in s['out'], s['out'][-700:]
    assert s['then rc'] != 0 and '--take_clear' in s['then out'], s['then out'][-700:]
    assert s['on the word rc'] == 0, s['on the word out'][-500:]
    assert s['status'].get('sealed_only') is True and all(not s['status'].get(w) for w in VOUCHED), s['status']


def test_at_the_command_a_sealing_whose_own_look_at_the_list_fails_leaves_everything_as_it_was(story):
    """`protect` after this machine's own `unprotect` looked at the list, took its mark and put the block back into
    _cmr.yaml; the sealing then looks at the list itself, inside its turn - and cannot read it at that moment.
    Nothing is sealed, and the command undoes what it did: the block is taken out again and the note of this machine
    is put back as it was - every file is the one of before. The same command a moment later seals, with no word of
    the holder."""
    s = story['turn']
    facts = {k: v for k, v in s.items() if not k.endswith('out')}
    assert s['unprotect rc'] == 0, s['unprotect out'][-500:]
    assert s['fired'] == 1 and s['rc'] != 0 and UNREAD in s['out'] and 'taken out again: everything is as before the command' in s['out'], s['out'][-900:]
    assert s['every file is the one of before'] and s['the notes before'] >= 1 and s['the notes are as they were'], facts
    assert s['again rc'] == 0 and 'this machine wrote it back in clear with unprotect' in s['again out'], s['again out'][-700:]
    assert s['status'].get('sealed_only') is True and all(not s['status'].get(w) for w in VOUCHED), s['status']
    assert s['reads'] == {'desc': 'note: the text of g-stays\n', 'price': 'the price of g-stays'}, s['reads']


def test_at_the_command_a_list_that_cannot_be_read_while_the_machines_keys_are_opened_is_said_as_that(story):
    """The machine opens its own keys before the command, and looks at the sealed list of a sealed-only repository
    that it opened. At that ONE moment another program has the list for itself: the warning says that the list
    cannot be read at this moment - not that it "is not there or does not open with its key" -, and the command
    itself, a moment later, reads the list and finds the artifact."""
    s = story['opening']
    assert s['fired'] == 1 and s['rc'] == 0, s['out'][-700:]
    assert 'is read at this moment' in s['out'] and 'cannot be read (another program has the file for itself' in s['out'], s['out'][-700:]
    assert 'is not there or does not open with its key' not in s['out'] and 'g-stays' in s['out'], s['out'][-700:]


def test_at_the_command_a_sealing_that_cannot_read_the_list_and_cannot_keep_its_note_says_so(story):
    """As above - `protect` after this machine's own `unprotect` cannot read the list for one moment -, and this
    machine cannot keep the note that the command wants to put back. The command says that too: the `protect` that
    follows asks for the holder's word, as it was told, and seals on that word."""
    s = story['note not kept']
    assert s['unprotect rc'] == 0, s['unprotect out'][-500:]
    assert s['fired'] == 1 and s['not kept'] == 1 and s['rc'] != 0 and UNREAD in s['out'], s['out'][-900:]
    assert 'could not keep its note of the unprotect' in s['out'] and '--take_clear' in s['out'], s['out'][-900:]
    assert s['then rc'] != 0 and '--take_clear' in s['then out'], s['then out'][-700:]
    assert s['on the word rc'] == 0, s['on the word out'][-500:]
    assert s['status'].get('sealed_only') is True and all(not s['status'].get(w) for w in VOUCHED), s['status']
    assert s['reads'] == {'desc': 'note: the text of g-stays\n', 'price': 'the price of g-stays'}, s['reads']
