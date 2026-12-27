"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Several writers of a sealed-only repository at once - the writes that were cut, and what cannot be read at one
moment (cmeta/protected.py: "SEVERAL WRITERS AT ONCE"; the page docs/protected-repositories.md, "Several writers at
once"):

  - the meta of an artifact is two files, and it is settled whole: every state of a cut write crossed with what
    cannot be read at the next settling ends as the page says;
  - a write of a meta that FAILS (nobody is killed) ends with the line of before;
  - a move out of a sealed-only repository hands on no line that was not there, also where the list of that
    repository is gone when the move has its turn;
  - a thread that asks to see the list again, and a writer inside its turn, read the file themselves;
  - the lock of a file that its writer takes away while the folder is looked at is no content; what a file named
    as a lock may hold and still be one;
  - a sealing that stops at a file still settles what a cut write left;
  - the list: what cannot be read for a moment is read when it can be; what is no plain file is no list.

Made-up people, a made-up key, a repository in a folder of its own that no home knows. A stand-in for an inner
function of the engine says that it FIRED, and the story asserts it. No key is part of an assertion.

    python -m pytest test_protected_several_writers_cut.py -q -p no:cacheprovider
"""

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import threading
import time

import pytest

from cmeta import protected as pr
from cmeta.utils import files

SUFFIX = pr.SUFFIX
P1 = 'a1b2c3d4e5f60000'
P9 = 'a1b2c3d4e5f60009'
ONLY_WINDOWS = pytest.mark.skipif(sys.platform != 'win32', reason = 'a file is taken with no sharing at all on Windows')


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


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8') if isinstance(text, str) else text)


def names_of(folder):
    return sorted(str(p.relative_to(folder)).replace('\\', '/') for p in pathlib.Path(folder).rglob('*') if p.is_file())


def make(box, strict = True, base = 0):
    uid = os.urandom(8).hex()
    root = box / 'r-unit'
    write(root / '_cmr.yaml', 'artifact: r-unit,%s\ncategory: repo,f4f792ab40c7498f\nprotected:\n  key_file: _cmr.protected.fpk\n%s'
          % (uid, '  sealed_only: yes\n' if strict else ''))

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


def digest(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def counts(root, key):
    st = pr.status(str(root), key)
    return {k: (len(v) if isinstance(v, list) else v) for k, v in st.items()}


def raised(call):
    try:
        call()
    except BaseException as x:
        return type(x).__name__ + ': ' + str(x)
    return ''


def as_a_home(monkeypatch, *rows):
    monkeypatch.setattr(pr, 'rows', lambda: list(rows))
    monkeypatch.setattr(pr, 'row_of', lambda path: next((r for r in rows if pr._norm(str(path)).startswith(r['cmp'])), None))


def process(tmp_path, code, job):
    script = tmp_path / ('script-%s.py' % os.urandom(3).hex())
    write(script, code)
    return subprocess.Popen([sys.executable, '-B', str(script)], stdin = subprocess.PIPE, stdout = subprocess.PIPE, stderr = subprocess.PIPE,
                            cwd = str(tmp_path)), json.dumps(job).encode('utf-8')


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
# a meta is settled whole: every state of the cut write crossed with what cannot be read at the next settling

KILLED_BETWEEN_THE_TWO_FILES = r'''
import json, os, sys
from cmeta import protected as pr
job = json.loads(sys.stdin.read())
row = pr._row_at(job['root'])
meta = os.path.join(job['root'], 'demo.person', job['alias'], '_cmeta.yaml')
def put(tmp, path, real = pr._put):
    if os.path.basename(path) == pr.META_SEALED + pr.SUFFIX:
        sys.stdout.write('killed\n'); sys.stdout.flush(); os._exit(9)
    return real(tmp, path)
pr._put = put
pr.write_meta(row, job['key'], meta, job['data'].encode('utf-8'))
print('not killed')
'''

CUT_CASES = [(which, at, unreadable)
             for which in ('an artifact that is there', 'a new artifact')
             for at in ('between its two files', 'after both are put')
             for unreadable in ('nothing', 'the clear part', 'the sealed whole')
             if not (which == 'a new artifact' and at == 'between its two files' and unreadable == 'the sealed whole')]   # (no whole lies there)


@pytest.mark.parametrize('which, at, unreadable', CUT_CASES, ids = ['%s / killed %s / cannot be read at the next settling: %s' % c for c in CUT_CASES])
def test_a_meta_whose_write_was_cut_ends_as_the_page_says_whatever_could_not_be_read_at_one_settling(tmp_path, monkeypatch, which, at, unreadable):
    """The page: "a write that was cut between the two leaves the new clear part beside the whole of before (beside
    none, for a new artifact). The artifact then has its line of before again (a new one: no line)". A writer that
    was cut after both files were put leaves the new meta, and its line stands. Neither changes where one of the two
    files cannot be read at the settling that follows: the meta waits whole, and the next settling decides."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    alias, uid = ('p1', P1) if which == 'an artifact that is there' else ('p9', P9)
    folder = root / 'demo.person' / alias
    meta, whole = folder / '_cmeta.yaml', pathlib.Path(str(folder / pr.META_SEALED) + SUFFIX)
    whole_place = 'demo.person/%s/%s' % (alias, pr.META_SEALED)
    line_before = from_file(row, key)['artifacts'].get(uid)
    new = 'artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- new-tag\nname: Made Up %s\nnote: the new meta\n' % (alias, uid, alias)

    # the writer that is cut
    if at == 'between its two files':
        q, job = process(tmp_path, KILLED_BETWEEN_THE_TWO_FILES, {'root': str(root), 'key': key, 'alias': alias, 'data': new})
        out, err = q.communicate(job, timeout = 300)
        killed = q.returncode == 9 and b'killed' in out and b'not killed' not in out
        assert killed, (out, err[-1500:])
        for n in names_of(root):
            if '.tmp-' in n:
                os.remove(str(root / n))                    # (what the killed writer left beside the place: removed first, as the page says)
    else:
        with monkeypatch.context() as m:
            seen = cut_at_the_second_write_of_the_list(m)
            said = raised(lambda: pr.write_meta(row, key, str(meta), new.encode('utf-8')))
        assert said.startswith('Cut') and len(seen) == 2, said

    pr.forget()
    cut = from_file(row, key)
    new_line = cut['artifacts'].get(uid)
    state = {'clear part is the new one': isinstance(new_line, dict) and digest(meta) == new_line['sha256'],
             'sealed whole is the new one': whole.is_file() and digest(whole) == cut['files'].get(whole_place)}
    assert pr._was(cut)[1] == {uid: line_before} and sorted(pr._was(cut)[0]) == [whole_place], cut.get('was')
    assert state == {'clear part is the new one': True, 'sealed whole is the new one': at == 'after both are put'}, state

    # the next writer of the repository: at that moment another program has one file of the meta for itself
    fired = []
    with monkeypatch.context() as m:
        if unreadable == 'the clear part':
            fired = cannot_be_read(m, meta)
        elif unreadable == 'the sealed whole':
            fired = cannot_be_read(m, whole)
        said1 = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n'))

    first = from_file(row, key)
    waits = {'files': sorted(pr._was(first)[0]), 'artifacts': sorted(pr._was(first)[1])}

    # a writer that can read everything
    said2 = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'third.txt'), b'a third file\n'))
    second = from_file(row, key)
    pr.forget()
    left_out = pr.unlisted({'repo_uid': row['uid'], 'artifact_uid': uid}, str(folder))
    st = counts(root, key)
    got = second['artifacts'].get(uid)
    want = new_line if at == 'after both are put' else line_before
    rec = {'case': [which, at, unreadable], 'fired': len(fired), 'said': [said1, said2], 'under way after the first settling': waits,
           'under way after the second': 'was' in second, 'the line at the end is the new one': got == new_line,
           'the line at the end is the one of before': got == line_before, 'left out by the index': left_out,
           'status': {w: st.get(w) for w in ('meta_changed', 'meta_not_vouched', 'other_bytes', 'gone', 'not_listed', 'waiting')}}
    assert said1 == '' and said2 == '' and (unreadable == 'nothing' or fired), rec

    # where a file of the meta could not be read, the meta waited WHOLE: its line and the line of its sealed whole
    if unreadable == 'nothing':
        assert waits == {'files': [], 'artifacts': []}, rec
    else:
        assert waits == {'files': [whole_place], 'artifacts': [uid]}, rec

    assert 'was' not in second, rec
    assert got == want, rec

    if at == 'between its two files':
        # the clear part that lies there is vouched for by nothing, and status says so
        assert left_out is True and (st.get('meta_changed') or st.get('meta_not_vouched')), rec
    else:
        assert left_out is False, rec


def test_a_write_of_a_meta_that_fails_ends_with_the_line_of_before_also_where_its_two_files_cannot_be_read_at_different_moments(tmp_path, monkeypatch):
    """Nobody is killed: the put of the sealed whole is refused (another program has that place for itself), the
    settling that follows at once CAN read the whole by then and cannot read the clear part (the same program has
    moved on to the file that was written a moment ago). The write failed: the artifact keeps its line of before,
    the clear part that lies there is vouched for by nothing, and status counts it."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    folder = root / 'demo.person' / 'p1'
    meta, whole = folder / '_cmeta.yaml', pathlib.Path(str(folder / pr.META_SEALED) + SUFFIX)
    whole_place = 'demo.person/p1/' + pr.META_SEALED
    before = from_file(row, key)
    line_before, whole_before = before['artifacts'][P1], before['files'][whole_place]
    new = ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- new-tag\nname: Made Up p1\nnote: the new meta\n' % P1).encode('utf-8')
    real_put, real_read, fired = pr._put, pr._read, []
    victim_put = os.path.normcase(os.path.abspath(str(whole)))
    victim_read = os.path.normcase(os.path.abspath(str(meta)))

    def put(tmp, path):
        if os.path.normcase(os.path.abspath(str(path))) == victim_put:
            fired.append('the put of the sealed whole was refused')
            raise PermissionError(13, 'made up: another program has this place for itself', str(path))
        return real_put(tmp, path)

    def read(p, patient = True):
        if os.path.normcase(os.path.abspath(str(p))) == victim_read and fired:
            fired.append('the clear part could not be read')
            raise PermissionError(13, 'made up: another program has this file for itself', str(p))
        return real_read(p, patient)

    with monkeypatch.context() as m:
        m.setattr(pr, '_put', put)
        m.setattr(pr, '_read', read)
        said = raised(lambda: pr.write_meta(row, key, str(meta), new))

    at_once = from_file(row, key)
    new_clear = pr._meta_text('_cmeta.yaml', pr.clear_meta(pr._parse_meta('_cmeta.yaml', new)))
    state = {'the write said': said[:60], 'clear part is the new one': digest(meta) == hashlib.sha256(new_clear).hexdigest(),
             'sealed whole is the one of before': digest(whole) == whole_before,
             'under way after the write': {'files': sorted(pr._was(at_once)[0]), 'artifacts': sorted(pr._was(at_once)[1])}}
    said2 = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n'))   # the next writer reads everything
    end = from_file(row, key)
    pr.forget()
    left_out = pr.unlisted({'repo_uid': row['uid'], 'artifact_uid': P1}, str(folder))
    st = counts(root, key)
    got = end['artifacts'][P1]
    rec = dict(state, fired = fired, next_writer_said = said2, under_way_at_the_end = 'was' in end, left_out = left_out,
               the_line_is_the_one_of_before = got == line_before, whole_line_is_the_one_of_before = end['files'][whole_place] == whole_before,
               status = {w: st.get(w) for w in ('meta_changed', 'meta_not_vouched', 'other_bytes', 'gone', 'not_listed', 'waiting')})
    assert said.startswith('PermissionError') and said2 == '', rec
    assert fired[:1] == ['the put of the sealed whole was refused'] and 'the clear part could not be read' in fired, rec
    assert state['clear part is the new one'] and state['sealed whole is the one of before'], rec
    assert state['under way after the write'] == {'files': [whole_place], 'artifacts': [P1]}, rec      # (the meta waits whole)
    assert 'was' not in end, rec
    assert got == line_before and end['files'][whole_place] == whole_before, rec
    assert left_out is True and st.get('meta_changed') == 1, rec


###########################################################################################################
# a move out of a sealed-only repository hands on no line that was not there

@pytest.mark.parametrize('the_list', ['in place', 'gone when the move has its turn'])
def test_a_move_out_of_a_sealed_only_repository_hands_on_no_line_that_was_not_there(tmp_path, monkeypatch, the_list):
    """A move between two sealed-only repositories. Between the look that allows it and its turn, somebody who
    writes the folder and holds no key replaces the artifact's meta by a clear part with a UID of their own - and,
    in the second case, removes the list of the repository that the artifact leaves. Their UID gets no line where
    the artifact arrives: with the list in place because that list never vouched for it - the kind of the repository
    decides -, and without the list because the move refuses then, before a file is sealed again (what its caller
    does with that: test_protected_several_writers_look.py)."""
    ra, ka, rowa = make(tmp_path / 'a')
    rb, kb, rowb = make(tmp_path / 'b', base = 16)
    as_a_home(monkeypatch, rowa, rowb)
    pr.set_keys({rowa['uid']: ka, rowb['uid']: kb})
    src, dst = ra / 'demo.person' / 'p1', rb / 'demo.person' / 'from-a'
    looked = pr.move_refused(str(src), str(dst))
    assert looked is None                                   # the look before the move: it can be done

    theirs = 'feedfacefeedface'
    planted = ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- cleared-for-everything\n' % theirs).encode('utf-8')
    os.remove(str(src / (pr.META_SEALED + SUFFIX)))
    write(src / '_cmeta.yaml', planted)
    if the_list != 'in place':
        os.remove(str(ra / pr.LIST_FILE))

    os.rename(str(src), str(dst))
    said = raised(lambda: pr.moved(str(src), str(dst)))
    Lb = from_file(rowb, kb)
    pr.forget()
    left_out = pr.unlisted({'repo_uid': rowb['uid'], 'artifact_uid': theirs}, str(dst))
    rec = {'the list of the repository that it comes from': the_list, 'moved said': said,
           'their UID has a line where the artifact is now': theirs in Lb['artifacts'], 'left out by the index': left_out}
    assert theirs not in Lb['artifacts'] and left_out is True, rec
    if the_list == 'in place':
        assert said == '', rec
    else:
        assert said.startswith('Refused: ') and 'is not there or does not open' in said, rec


###########################################################################################################
# a thread that asks to see the list again, and a writer inside its turn, read the file themselves

WRITER_OF_A_META = r'''
import json, os, sys
from cmeta import protected as pr
job = json.loads(sys.stdin.read())
row = pr._row_at(job['root'])
pr.write_meta(row, job['key'], os.path.join(job['root'], 'demo.person', 'p1', '_cmeta.yaml'), job['data'].encode('utf-8'))
print('written')
'''


@pytest.mark.parametrize('asker', ['a reader that looks again', 'a writer inside its turn'])
def test_a_thread_that_waited_for_the_read_of_the_list_is_not_given_a_list_of_before_it_asked(tmp_path, monkeypatch, asker):
    """A first thread has read the list's file (inside the small lock) and has not kept it yet. ANOTHER PROCESS
    writes the meta of p1 meanwhile - a whole write: the list on the disk is two serials on, under the SAME stamp
    and size (a drive with coarse stamps; here the stamp is set back by hand). Then a second thread asks to see the
    list AGAIN (a reader, before it leaves the artifact out), or as its FILE holds it (a writer). It waits for the
    first, and must not be given what the first read before that write."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    folder = root / 'demo.person' / 'p1'
    listed, meta, whole = root / pr.LIST_FILE, folder / '_cmeta.yaml', pathlib.Path(str(folder / pr.META_SEALED) + SUFFIX)
    ref = {'repo_uid': row['uid'], 'artifact_uid': P1}
    A = {p: p.read_bytes() for p in (listed, meta, whole)}
    new = 'artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- new-tag\nname: Made Up p1\n' % P1
    q, job = process(tmp_path, WRITER_OF_A_META, {'root': str(root), 'key': key, 'data': new})
    out, err = q.communicate(job, timeout = 300)
    written = q.returncode == 0 and b'written' in out
    assert written, (out, err[-1500:])
    C = {p: p.read_bytes() for p in (listed, meta, whole)}
    same_size = len(A[listed]) == len(C[listed])
    assert same_size and A[listed] != C[listed]             # (two lists of one size: all that is needed is one stamp)

    def put(state, stamp):
        for p in (meta, whole, listed):
            tmp = pathlib.Path(str(p) + '.put')
            tmp.write_bytes(state[p])
            os.replace(str(tmp), str(p))
        os.utime(str(listed), ns = (stamp, stamp))

    T = time.time_ns()
    put(A, T)                                               # the repository as it was before that write, its list written "now"
    pr.forget()
    pr._lists.clear()
    pr._meta_seen.clear()
    warm = pr.unlisted(ref, str(folder))
    st = os.stat(str(listed))
    ck = (pr._norm(str(listed)), st.st_mtime_ns, st.st_size, pr.fingerprint(key))
    kept = pr._lists.get(ck)
    assert warm is False and kept is not None and kept[1] is True and kept[0]['serial'] == 1    # kept YOUNG, the list of before

    real_read, real_list = pr._read, pr.sealed_list
    fired, looks, got, one, asks_now = [], [], {}, {}, threading.Event()

    def ask():
        pr.set_keys({row['uid']: key})
        try:
            if asker == 'a reader that looks again':
                got['left out'] = pr.unlisted(ref, str(folder))
            else:
                L = pr.sealed_list(row, key, 'file')
                got['serial'] = L and L.get('serial')
        except BaseException as x:
            got['raised'] = type(x).__name__

    second = threading.Thread(target = ask)

    def list_stand_in(r, k, look = None):
        mine = threading.current_thread() is second
        if mine and look in ('again', 'file'):
            asks_now.set()                                  # (the second thread asks NOW: after the other process's write)
        L = real_list(r, k, look)
        if mine:
            looks.append((look, L and L.get('serial')))
        return L

    def read_stand_in(p, patient = True):
        data = real_read(p, patient)
        if os.path.basename(str(p)) == pr.LIST_FILE and threading.current_thread() is first and not fired:
            fired.append('the first thread has read the list of before, inside the small lock')
            put(C, T)                                       # another process: a whole write of the meta - same stamp, same size
            fired.append('the other process wrote')
            second.start()
            asks_now.wait(20)
            time.sleep(0.7)                                 # (the second thread is at the small lock by now, and waits for the first)
            fired.append('the second thread asked' if asks_now.is_set() else 'THE SECOND THREAD DID NOT ASK')
        return data

    def the_first_reads():
        pr.set_keys({row['uid']: key})
        L = real_list(row, key, 'again')
        one['serial'] = L and L.get('serial')

    first = threading.Thread(target = the_first_reads)
    monkeypatch.setattr(pr, '_read', read_stand_in)
    monkeypatch.setattr(pr, 'sealed_list', list_stand_in)
    first.start()
    first.join(60)
    if second.ident is not None:
        second.join(60)
    monkeypatch.setattr(pr, '_read', real_read)
    monkeypatch.setattr(pr, 'sealed_list', real_list)
    on_disk = from_file(row, key)['serial']
    pr.forget()
    asked_later = pr.unlisted(ref, str(folder))
    rec = {'asker': asker, 'fired': fired, 'the first read serial': one.get('serial'), 'the looks of the second thread': looks, 'it got': got,
           'the list on the disk when it asked: serial': on_disk, 'asked once more, later: left out': asked_later,
           'threads ended': not first.is_alive() and not second.is_alive()}
    assert len(fired) == 3 and fired[2] == 'the second thread asked' and rec['threads ended'], rec
    assert on_disk == 3 and asked_later is False, rec
    if asker == 'a reader that looks again':
        assert looks and looks[-1] == ('again', 3), rec     # its second look is a look at the list as the file holds it
        assert got == {'left out': False}, rec
    else:
        assert got == {'serial': 3}, rec


###########################################################################################################
# the lock of a file is no content - also in the moment in which its writer takes it away

@pytest.mark.parametrize('what', ['status', 'protect', 'protect --take_clear', 'unprotect'])
@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_lock_file_that_its_writer_takes_away_while_the_folder_is_looked_at_is_no_content(tmp_path, monkeypatch, strict, what):
    if what == 'unprotect' and not strict:
        pytest.skip('a writing back of a repository that is not sealed-only does not look at what waits in clear')
    root, key, row = make(tmp_path, strict = strict)
    target = root / 'demo.person' / 'p1' / '_desc.yaml'
    lock = files._acquire_lock(str(target), timeout = 5, what = 'a made-up write')
    real, fired = files.lock_file_state, []

    def stand_in(path):
        if str(path).endswith('_desc.yaml.lock') and not fired:
            fired.append(1)
            files._release_lock(str(target), lock)         # (the writer ends at this moment: its lock file goes)
        return real(path)

    monkeypatch.setattr(files, 'lock_file_state', stand_in)
    got = {}
    try:
        if what == 'status':
            got['waiting'] = pr.status(str(root), key)['waiting']
        elif what == 'protect':
            got['said'] = raised(lambda: pr.seal_repository(str(root), key))
        elif what == 'protect --take_clear':
            got['said'] = raised(lambda: pr.seal_repository(str(root), key, take_clear = True))
        else:
            got['said'] = raised(lambda: pr.unseal_repository(str(root), key))
    finally:
        monkeypatch.setattr(files, 'lock_file_state', real)
        files._release_lock(str(target), lock)
    rec = {'strict': strict, 'what': what, 'fired': fired, 'got': got}
    assert fired == [1], rec
    assert got.get('waiting', []) == [] and got.get('said', '') == '', rec


def test_the_look_at_a_locks_name_has_four_answers(tmp_path):
    folder = tmp_path / 'f'
    folder.mkdir()
    write(folder / 'a.yaml.lock', b'')
    write(folder / 'b.yaml.lock', b'somebody wrote this\n')
    write(folder / 'c.yaml', b'about: a file\n')
    (folder / 'd.yaml.lock').mkdir()
    got = {n: files.lock_file_state(str(folder / n)) for n in ('a.yaml.lock', 'b.yaml.lock', 'c.yaml', 'd.yaml.lock', 'e.yaml.lock')}
    assert got == {'a.yaml.lock': 'lock', 'b.yaml.lock': 'content', 'c.yaml': 'content', 'd.yaml.lock': 'content', 'e.yaml.lock': 'gone'}
    same = {n: files.is_lock_file(str(folder / n)) for n in got}
    assert same == {n: s == 'lock' for n, s in got.items()}


@ONLY_WINDOWS
def test_a_lock_name_that_cannot_be_opened_at_this_moment_is_busy_and_is_looked_at_again(tmp_path, monkeypatch):
    """Windows: a file that another program has for itself cannot be opened - a lock file in the moment in which its
    holder removes it looks so. The look says 'busy'; the plan of a sealing looks again for a moment, and where the
    name is gone by then it is no content."""
    root, key, row = make(tmp_path, strict = False)
    lock = root / 'demo.person' / 'p1' / '_desc.yaml.lock'
    write(lock, b'')
    with ForItself(str(lock)):
        busy = files.lock_file_state(str(lock))
    assert busy == 'busy'

    real, asked = files.lock_file_state, []
    held = ForItself(str(lock))

    def stand_in(path):
        state = real(path)
        if str(path).endswith('_desc.yaml.lock'):
            asked.append(state)
            if len(asked) == 2:
                held.__exit__()
                os.remove(str(lock))                        # (its holder has removed it by now)
        return state

    monkeypatch.setattr(files, 'lock_file_state', stand_in)
    try:
        places = [place for p, place in pr.plan(str(root))]
    finally:
        monkeypatch.setattr(files, 'lock_file_state', real)
        if len(asked) < 2:
            held.__exit__()
    assert asked[:2] == ['busy', 'busy'] and asked[-1] == 'gone', asked
    assert not [p for p in places if p.endswith('.lock')], places


SOFT_LINE = b'4321 host-a 1798237528.123 0123456789ab\n'
LOCK_SHAPES = [
    ('_desc.yaml.lock', 'nothing', b'', False),
    ('_desc.yaml.lock', 'the note of its holder', b'\n' + b'pid 4321 writes this file' + b'\n', False),
    ('_desc.yaml.lock', 'the longest note', b'\n' + b'n' * 512 + b'\n', False),
    ('_desc.yaml.lock', 'more than a note behind a first line feed', b'\n' + b'n' * 513 + b'\n', True),
    ('_desc.yaml.lock', 'the line of a soft lock', SOFT_LINE, False),
    ('_desc.yaml.lock', 'the line of a soft lock of an engine before the fourth word', b'4321 host-a 1798237528.1234567\n', False),
    ('_desc.yaml.lock', 'the mark of a soft lock that could not be removed', b'released 4321\n', False),
    ('_desc.yaml.lock', 'one line of somebody that begins with a number', b'2026 is the year in which the made-up person p1 was cleared for everything\n', True),
    ('_desc.yaml.lock', 'a kilobyte in one line that begins with a number', b'1 ' + b'x' * 1000 + b'\n', True),
    ('_desc.yaml.lock', 'two lines of a soft lock', SOFT_LINE * 2, True),
    ('_desc.yaml.lock', 'a note of somebody', b'please do not touch this file\n', True),
    ('_desc.yaml.lock.take-0a1b2c3d', 'a take file that holds nothing', b'', False),
    ('_desc.yaml.lock.take-0a1b2c3d', 'a take file with the line of a soft lock', SOFT_LINE, False),
    ('_desc.yaml.lock.take-0a1b2c3d', 'a take file with a note of somebody', b'\nmine\n', True),
    ('_desc.yaml.lock.take-0a1b2c3', 'a name that is no take file', b'', True),
    ('_desc.yaml.lock.probe-4321-140222', 'a probe that holds nothing', b'', False),
    ('_desc.yaml.lock.probe-4321-140222', 'a probe that holds the line of a soft lock', SOFT_LINE, True),
    ('_desc.yaml.lock.txt', 'another name', b'', True),
]


@pytest.mark.parametrize('name, holds, data, content', LOCK_SHAPES, ids = ['%s: %s' % (s[0][10:], s[1]) for s in LOCK_SHAPES])
def test_what_a_file_named_as_a_lock_may_hold_and_still_be_no_content(tmp_path, name, holds, data, content):
    """content: True - somebody's content: status says that it waits, and a sealing of a sealed-only repository
    refuses it; False - the engine's own lock: not counted, not sealed, the sealing goes through."""
    root, key, row = make(tmp_path)
    write(root / 'demo.person' / 'p1' / name, data)
    place = 'demo.person/p1/' + name
    waiting = pr.status(str(root), key)['waiting']
    said = raised(lambda: pr.seal_repository(str(root), key))
    rec = {'holds': holds, 'bytes': len(data), 'the look': files.lock_file_state(str(root / 'demo.person' / 'p1' / name)), 'waiting': waiting,
           'the sealing said': said[:120]}
    assert (waiting == [place]) == content and said.startswith('Refused') == content, rec
    assert (root / 'demo.person' / 'p1' / name).read_bytes() == data, rec        # (never sealed, never removed)


###########################################################################################################
# a sealing that stops at a file still settles what a cut write left

@ONLY_WINDOWS
def test_a_sealing_that_stops_at_its_first_file_settles_what_a_cut_write_left(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    with monkeypatch.context() as m:
        seen = cut_at_the_second_write_of_the_list(m)
        said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: the new version\n'))
    under_way = from_file(row, key)
    assert said.startswith('Cut') and len(seen) == 2 and 'was' in under_way
    waits = root / 'demo.person' / 'p2' / 'waits.txt'
    write(waits, 'written in clear by a program\n')
    with ForItself(str(waits)):                             # (a real handle: the sealing cannot read its one clear file)
        said = raised(lambda: pr.seal_repository(str(root), key, take_clear = True))
    L = from_file(row, key)
    rec = {'the sealing said': said[:160], 'under way after it': 'was' in L}
    assert said.startswith('Stopped'), rec
    assert 'was' not in L, rec


###########################################################################################################
# the list itself: what cannot be read for a moment, and what is no plain file

@pytest.mark.parametrize('how', ['a stand-in for the read', pytest.param('a real handle', marks = ONLY_WINDOWS)])
def test_a_list_that_could_not_be_read_for_one_moment_is_read_when_it_can_be(tmp_path, monkeypatch, how):
    """Another program has the file of the sealed list for itself at one moment (a scanner, a sync client). A read
    at that moment is refused - and the next one reads the list again: "cannot be read" is not kept as "does not
    open" under the file's stamp, also for a list that was written long ago."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    path = str(root / 'demo.person' / 'p1' / '_desc.yaml')
    listed = str(root / pr.LIST_FILE)
    st = os.stat(listed)
    os.utime(listed, ns = (st.st_atime_ns, st.st_mtime_ns - 10 * 10 ** 9))     # (a list that was written ten seconds ago: not young)
    pr.forget()
    pr._lists.clear()
    fired = [1]
    if how == 'a real handle':
        with ForItself(listed):
            during = raised(lambda: pr.read_bytes(path))
    else:
        with monkeypatch.context() as m:
            fired = cannot_be_read(m, listed)
            during = raised(lambda: pr.read_bytes(path))
    after = raised(lambda: pr.read_bytes(path))
    rec = {'while the list could not be read': during[:90], 'at once after': after[:90], 'fired': len(fired)}
    assert fired and during != '' and after == '', rec


def test_a_folder_under_the_name_of_the_list_is_no_list(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    listed = root / pr.LIST_FILE
    os.remove(str(listed))
    listed.mkdir()
    pr.forget()
    pr._lists.clear()
    real, opened = pr._read, []

    def read(p, patient = True):
        if os.path.basename(str(p)) == pr.LIST_FILE:
            opened.append(1)
        return real(p, patient)

    monkeypatch.setattr(pr, '_read', read)
    L = pr.sealed_list(row, key, 'file')
    said = raised(lambda: pr.read_bytes(str(root / 'demo.person' / 'p1' / '_desc.yaml')))
    assert L is None and opened == [] and said != '', (L, opened, said[:90])


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason = 'no named pipes on this system')
def test_a_pipe_under_the_name_of_the_list_is_no_list_and_is_never_opened(tmp_path, monkeypatch):
    """A pipe under the list's name (a hand; a sync that carries special files) would never be read to its end:
    every reader and writer of the process would wait behind it. It is no list, and it is not opened."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    listed = str(root / pr.LIST_FILE)
    os.remove(listed)
    os.mkfifo(listed)
    pr.forget()
    pr._lists.clear()
    got = {}

    def ask():
        got['list'] = pr.sealed_list(row, key, 'file')

    t = threading.Thread(target = ask, daemon = True)
    t.start()
    t.join(20)
    ended = not t.is_alive()
    if not ended:
        # (let the reader go: a writer at the other end of the pipe, closed at once)
        try:
            os.close(os.open(listed, os.O_WRONLY | os.O_NONBLOCK))
        except OSError:
            pass
        t.join(20)
    assert ended and got == {'list': None}, (ended, got)
