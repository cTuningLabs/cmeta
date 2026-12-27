"""
Several writers of a sealed-only repository at once: one writer at a time, and the list first.

- ONE WRITER AT A TIME (its turn): among the threads of a process and between processes, by the engine's own lock of
  the list's file. A writer reads the list inside its turn, from the file: two writers never write over each other's
  lines. One that cannot have its turn in time says that it did nothing. The lock's file is no content.
- THE LIST FIRST: the list names the new bytes of a file, and keeps what it named there before, BEFORE the file is
  put in place; then the list is written without the line of before. A reader meets the file of before or the new
  one, and reads either. Nothing is ever put back.
- A write that did not come whole - the file could not be put in place, or the writer was killed - is settled by
  what lies in place: at once where the writer still runs, else by the next writer that has the turn. Until then
  the bytes of before stay named beside the new ones, for that one file. What cannot be READ settles nothing.
- The lock of its own file that a write of the engine holds, also while it waits for its turn, is no content.
- A reader looks again before it refuses: at the file and at the list, and a list that the process kept soon after
  it was written is read from its file.
- THE LIST VOUCHES FOR A META WITH THE BYTES THAT THE HOLDER'S CALL WROTE - never with what lies in the file a
  moment later; a file written into an artifact's folder tells the list nothing of the artifact; a write of a meta
  that is refused changes neither of its two files.
- A whole repository sealed or written back is one writer among the others; a write that comes behind a writing
  back writes nothing.

Made-up names, a made-up key, a repository in a folder of its own that no home knows. "Another program has the file
for itself" and "somebody writes the folder at that moment" are stand-ins that say that they fired; a killed writer
is a process that ends itself at one line, without a word.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import hashlib
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import threading
import time

import pytest

from cmeta import protected as pr

SUFFIX = pr.SUFFIX
P1 = 'a1b2c3d4e5f60000'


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


def left_behind(root):
    return [n for n in names_of(root) if '.tmp-' in n or n.endswith('.lock')]


def make(box, strict = True, base = 0):
    """A made-up repository of two made-up people, sealed with a made-up key (a first sealing): (its folder, the key,
    its row as the engine reads it). `base`: added to the UIDs of the two people."""
    uid = os.urandom(8).hex()                            # (a UID of its own: the serial of a list only grows in a process)
    root = box / 'r-unit'
    write(root / '_cmr.yaml', 'artifact: r-unit,%s\ncategory: repo,f4f792ab40c7498f\nprotected:\n  key_file: _cmr.protected.fpk\n%s'
          % (uid, '  sealed_only: yes\n' if strict else ''))
    for n, alias in enumerate(('p1', 'p2')):
        write(root / 'demo.person' / alias / '_cmeta.yaml',
              'artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up %s\n' % (alias, '%016x' % (0xa1b2c3d4e5f60000 + base + n), alias))
        write(root / 'demo.person' / alias / '_desc.yaml', 'about: the made-up person %s\n' % alias)
    key = pr.P().new_key()
    assert pr.seal_repository(str(root), key, anew = True) == 4          # two metas, two files
    return root, key, pr._row_at(str(root))


def from_file(row, key):
    """The list as its file holds it now."""
    return pr.sealed_list(row, key, 'file')


def digest(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def counts(root, key):
    st = pr.status(str(root), key)
    return {k: (len(v) if isinstance(v, list) else v) for k, v in st.items()}


def clean(root, key):
    """Nothing that the list does not vouch for, nothing of a write under way, nothing left behind."""
    c = counts(root, key)
    return (not any(c.get(w) for w in ('not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed', 'waiting'))
            and 'under_way' not in c['list'] and left_behind(root) == [])


def at_the_put_of(monkeypatch, victim, then = None, refuse = False):
    """A stand-in for the engine's one replace (pr._put) that knows ONE place - `victim`: it calls `then(before the
    put)`, puts the file (or refuses, as when another program has the place for itself), and says that it fired."""
    real, fired = pr._put, []
    victim = os.path.normcase(os.path.abspath(str(victim)))

    def stand_in(tmp, path):
        if os.path.normcase(os.path.abspath(str(path))) != victim:
            return real(tmp, path)
        fired.append(1)
        if then is not None:
            then()
        if refuse:
            raise PermissionError(13, 'made up: another program has this place for itself', str(path))
        return real(tmp, path)

    monkeypatch.setattr(pr, '_put', stand_in)
    return fired


def raised(call):
    try:
        call()
    except BaseException as x:
        return type(x).__name__ + ': ' + str(x)
    return ''


WRITER = r'''
import json, os, sys, time
from cmeta import protected as pr
job = json.loads(sys.stdin.read())
row = pr._row_at(job['root'])
while not os.path.exists(job['go']):
    time.sleep(0.002)
for n in range(job['files']):
    path = os.path.join(job['root'], 'demo.person', 'p1', 'w%s-%02d.txt' % (job['who'], n))
    pr.write_sealed(row, job['key'], path, ('written by writer %s, file %d\n' % (job['who'], n)).encode('utf-8'))
print('wrote %d' % job['files'])
'''

KILLED = r'''
import json, os, sys
from cmeta import protected as pr
job = json.loads(sys.stdin.read())
row = pr._row_at(job['root'])
if job['at'] == 'before the file is put':
    def put(tmp, path, real = pr._put):
        if path.endswith('a-file.txt' + pr.SUFFIX):
            sys.stdout.write('killed\n'); sys.stdout.flush(); os._exit(9)
        return real(tmp, path)
    pr._put = put
else:
    seen = []
    def write_list(row, key, L, real = pr._write_list):
        seen.append(1)
        if len(seen) == 2:
            sys.stdout.write('killed\n'); sys.stdout.flush(); os._exit(9)
        return real(row, key, L)
    pr._write_list = write_list
pr.write_sealed(row, job['key'], os.path.join(job['root'], 'demo.person', 'p1', 'a-file.txt'), job['data'].encode('utf-8'))
print('not killed')
'''


def process(tmp_path, code, job):
    script = tmp_path / ('script-%s.py' % os.urandom(3).hex())
    write(script, code)
    return subprocess.Popen([sys.executable, '-B', str(script)], stdin = subprocess.PIPE, stdout = subprocess.PIPE, stderr = subprocess.PIPE,
                            cwd = str(tmp_path)), json.dumps(job).encode('utf-8')


# ----------------------------------------------------------------------------- one writer at a time

def test_processes_that_write_at_once_lose_no_line_of_the_list(tmp_path):
    root, key, row = make(tmp_path)
    go = tmp_path / 'go'
    writers = [process(tmp_path, WRITER, {'root': str(root), 'key': key, 'who': w, 'files': 6, 'go': str(go)}) for w in 'abcd']
    for q, job in writers:
        q.stdin.write(job)
        q.stdin.close()
    time.sleep(1.0)                                      # (every writer is up and waits for the word)
    write(go, 'go')
    for q, job in writers:
        out = q.stdout.read().decode('utf-8', 'replace')
        err = q.stderr.read().decode('utf-8', 'replace')
        assert q.wait(timeout = 300) == 0 and 'wrote 6' in out, (out[-300:], err[-1500:])
    L = from_file(row, key)
    named = sorted(p for p in L['files'] if '/w' in p)
    assert len(named) == 24, named                       # every line of every writer
    for place in named:
        path = root / place
        assert pr._opened(row, str(path), key).startswith(b'written by writer '), place
    assert 'was' not in L and clean(root, key), counts(root, key)


def test_threads_that_write_at_once_lose_no_line_of_the_list(tmp_path):
    root, key, row = make(tmp_path)
    said = []

    def writer(who):
        try:
            for n in range(5):
                pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / ('t%d-%d.txt' % (who, n))), b'a thread wrote this\n')
        except BaseException as x:
            said.append(type(x).__name__ + ': ' + str(x))

    threads = [threading.Thread(target = writer, args = (w,)) for w in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert said == []
    assert len([p for p in from_file(row, key)['files'] if '/t' in p]) == 30 and clean(root, key)


def test_a_writer_that_cannot_have_its_turn_in_time_says_that_it_did_nothing(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '0.3')
    before = (from_file(row, key)['serial'], names_of(root))
    has_it, done, said = threading.Event(), threading.Event(), []

    def holder():
        with pr.turn(str(root)):
            has_it.set()
            done.wait(30)

    t = threading.Thread(target = holder)
    t.start()
    try:
        assert has_it.wait(30)
        began = time.monotonic()
        said.append(raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')))
        waited = time.monotonic() - began
        # (the lock's own file is there while the turn is held - and it is no content)
        during = [n for n in names_of(root) if n not in before[1]]
        waiting = pr.status(str(root), key)['waiting']
    finally:
        done.set()
        t.join()
    assert said[0].startswith('TimeoutError: ') and 'nothing of this write was done' in said[0], said
    assert 0.2 < waited < 10, waited
    assert during == [pr.LIST_LOCK] and waiting == [], (during, waiting)
    assert (from_file(row, key)['serial'], names_of(root)) == before         # nothing written, the lock's file gone with the turn
    # and when the turn is free, the same write is done
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
    assert pr._opened(row, str(root / 'demo.person' / 'p1' / 'new.txt'), key) == b'x\n' and clean(root, key)


def test_the_turn_is_taken_again_by_the_thread_that_has_it(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '0.3')
    with pr.turn(str(root)):
        with pr.turn(str(root)):
            pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'inside.txt'), b'inside two turns\n')
        assert (root / pr.LIST_LOCK).exists()            # (still held: the outer turn)
    assert not (root / pr.LIST_LOCK).exists()
    assert pr._opened(row, str(root / 'demo.person' / 'p1' / 'inside.txt'), key) == b'inside two turns\n' and clean(root, key)


def test_a_folder_under_the_name_of_the_lock_refuses_at_once_and_nothing_is_written(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '3')
    (root / pr.LIST_LOCK).mkdir()
    before = (from_file(row, key)['serial'], names_of(root))
    began = time.monotonic()
    said = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n'))
    assert said.startswith('Refused: ') and 'is no plain file' in said and 'nothing is written' in said, said
    assert time.monotonic() - began < 2.5                # (not the wait for a lock that is held)
    assert (from_file(row, key)['serial'], names_of(root)) == before
    (root / pr.LIST_LOCK).rmdir()
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
    assert clean(root, key)


@pytest.mark.skipif(sys.platform == 'win32', reason = 'a link is made without special rights on POSIX')
def test_a_link_under_the_name_of_the_lock_refuses_and_what_it_leads_to_is_not_touched(tmp_path):
    root, key, row = make(tmp_path)
    elsewhere = tmp_path / 'elsewhere.txt'
    os.symlink(str(elsewhere), str(root / pr.LIST_LOCK))
    said = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n'))
    assert said.startswith('Refused: ') and 'is no plain file' in said, said
    assert not elsewhere.exists() and not (root / 'demo.person' / 'p1' / ('new.txt' + SUFFIX)).exists()


def test_a_lock_file_that_a_killed_writer_left_is_no_content_and_is_taken_by_the_next_writer(tmp_path):
    root, key, row = make(tmp_path)
    write(root / pr.LIST_LOCK, b'')                      # (what a killed writer leaves: its lock went with it, the file stays)
    assert pr.status(str(root), key)['waiting'] == [] and pr.LIST_LOCK not in [place for path, place in pr.plan(str(root))]
    assert pr.seal_repository(str(root), key) == 0       # (a sealing finds nothing that waits)
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
    assert clean(root, key) and not (root / pr.LIST_LOCK).exists()


# ----------------------------------------------------------------------------- the list first

def test_the_list_names_the_new_bytes_before_the_file_is_in_place_and_a_reader_is_not_refused(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    place = 'demo.person/p1/_desc.yaml'
    old_bytes, old_hash = pr._opened(row, str(path), key), digest(str(path) + SUFFIX)
    seen = {}

    def at_that_moment():
        pr.forget()
        L = from_file(row, key)
        seen['file'] = digest(str(path) + SUFFIX)
        seen['line'], seen['was'] = L['files'].get(place), (L.get('was') or {}).get('files')
        seen['read'] = pr._opened(row, str(path), key)   # (a reader, at the worst moment)
        seen['status'] = counts(root, key)

    fired = at_the_put_of(monkeypatch, str(path) + SUFFIX, at_that_moment)
    pr.write_sealed(row, key, str(path), b'about: written anew\n')
    monkeypatch.undo()
    assert fired == [1]
    new_hash = digest(str(path) + SUFFIX)
    assert seen['file'] == old_hash != new_hash                          # the file of before is still in place,
    assert seen['line'] == new_hash and seen['was'] == {place: old_hash}  # the list names the new bytes and keeps the line of before,
    assert seen['read'] == old_bytes                                     # and the reader reads the file of before
    assert seen['status']['list'].get('under_way') == 1 and not seen['status']['other_bytes']
    # after the write: one line, the new bytes
    L = from_file(row, key)
    assert L['files'][place] == new_hash and 'was' not in L and clean(root, key)
    pr.forget()
    assert pr._opened(row, str(path), key) == b'about: written anew\n'


def test_a_reader_beside_a_writer_of_the_same_file_reads_a_version_and_is_never_refused(tmp_path):
    root, key, row = make(tmp_path)
    path = str(root / 'demo.person' / 'p1' / '_desc.yaml')
    versions = [('about: version %03d\n' % n).encode('utf-8') for n in range(40)]
    allowed = set(versions) | {pr._opened(row, path, key)}
    stop, odd, reads = threading.Event(), [], [0]

    def reader():
        while not stop.is_set():
            try:
                got = pr._opened(row, path, key)
            except BaseException as x:
                odd.append(type(x).__name__ + ': ' + str(x))
                continue
            reads[0] += 1
            if got not in allowed:
                odd.append('other bytes: %r' % got[:40])
            time.sleep(0.001)

    readers = [threading.Thread(target = reader) for _ in range(3)]
    for t in readers:
        t.start()
    try:
        for v in versions:
            pr.write_sealed(row, key, path, v)
    finally:
        stop.set()
        for t in readers:
            t.join()
    assert odd == [], odd[:3]
    assert reads[0] > 0 and clean(root, key)
    pr.forget()
    assert pr._opened(row, path, key) == versions[-1]


def test_where_the_file_cannot_be_put_in_place_the_list_is_settled_at_once(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    place = 'demo.person/p1/_desc.yaml'
    old_bytes, old_hash = pr._opened(row, str(path), key), digest(str(path) + SUFFIX)
    fired = at_the_put_of(monkeypatch, str(path) + SUFFIX, refuse = True)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: never in place\n'))
    monkeypatch.undo()
    assert fired == [1] and said.startswith('PermissionError: '), said
    L = from_file(row, key)
    assert L['files'][place] == old_hash and 'was' not in L              # the line of before is back; nothing was put back on the disk
    assert digest(str(path) + SUFFIX) == old_hash and clean(root, key)
    pr.forget()
    assert pr._opened(row, str(path), key) == old_bytes


def test_a_new_file_that_could_not_be_put_in_place_is_named_no_more(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / 'new.txt'
    fired = at_the_put_of(monkeypatch, str(path) + SUFFIX, refuse = True)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'never in place\n'))
    monkeypatch.undo()
    assert fired == [1] and said.startswith('PermissionError: '), said
    L = from_file(row, key)
    assert 'demo.person/p1/new.txt' not in L['files'] and 'was' not in L and clean(root, key)


@pytest.mark.parametrize('at', ['before the file is put', 'after the file is put'])
def test_a_writer_that_is_killed_leaves_both_versions_named_until_the_next_writer_has_its_turn(tmp_path, at):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / 'a-file.txt'
    place = 'demo.person/p1/a-file.txt'
    pr.write_sealed(row, key, str(path), b'the version of before\n')
    before = pathlib.Path(str(path) + SUFFIX).read_bytes()

    q, job = process(tmp_path, KILLED, {'root': str(root), 'key': key, 'at': at, 'data': 'the new version\n'})
    out, err = q.communicate(job, timeout = 300)
    assert q.returncode == 9 and b'killed' in out and b'not killed' not in out, (out, err[-1500:])

    # what the killed writer left: the list names both versions of that one file; a reader is not refused
    pr.forget()
    L = from_file(row, key)
    assert (L.get('was') or {}).get('files') == {place: hashlib.sha256(before).hexdigest()}, L.get('was')
    now = pathlib.Path(str(path) + SUFFIX).read_bytes()
    if at == 'before the file is put':
        assert now == before and pr._opened(row, str(path), key) == b'the version of before\n'
    else:
        assert now != before and pr._opened(row, str(path), key) == b'the new version\n'
        # THE LIMIT: until the next writer has its turn, the bytes of before are still named for that one file -
        # somebody who kept them and puts them back is read
        write(str(path) + SUFFIX, before)
        pr.forget()
        assert pr._opened(row, str(path), key) == b'the version of before\n'
        write(str(path) + SUFFIX, now)
    # (the two versions, and nothing else: other bytes at that place are what the list does not name)
    write(str(path) + SUFFIX, b'other bytes, put there by somebody who writes the folder')
    pr.forget()
    said = raised(lambda: pr._opened(row, str(path), key))
    assert said.startswith('PermissionError: ') and 'is not the sealed file the sealed list' in said, said
    write(str(path) + SUFFIX, now)
    pr.forget()
    assert counts(root, key)['list'].get('under_way') == 1
    # (the killed writer's own leftovers: its lock's file, and - killed before the put - the file beside the place)
    for name in left_behind(root):
        if '.tmp-' in name:
            os.remove(str(root / name))

    # the next writer of the repository - of ANOTHER file - settles it by what lies in place
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
    pr.forget()
    L = from_file(row, key)
    assert 'was' not in L and L['files'][place] == hashlib.sha256(now).hexdigest() and clean(root, key), counts(root, key)
    assert pr._opened(row, str(path), key) == (b'the version of before\n' if at == 'before the file is put' else b'the new version\n')
    if at == 'after the file is put':
        # and the bytes of before, put back now, are refused
        write(str(path) + SUFFIX, before)
        pr.forget()
        said = raised(lambda: pr._opened(row, str(path), key))
        assert said.startswith('PermissionError: ') and 'is not the sealed file the sealed list' in said, said


# ----------------------------------------------------------------------------- a reader looks again before it refuses

def test_a_list_that_was_kept_young_is_read_from_its_file_before_a_reader_refuses(tmp_path):
    root, key, row = make(tmp_path)
    path = str(root / 'demo.person' / 'p1' / '_desc.yaml')
    listed = str(root / pr.LIST_FILE)
    for n in range(6):                                   # (the serial gets two digits, and keeps them below)
        pr.write_sealed(row, key, path, b'about: version of before\n')
    pr.forget()
    assert pr._opened(row, path, key) == b'about: version of before\n'   # (the reader keeps the list: young)
    kept, st = dict(pr._lists), os.stat(listed)
    assert kept and all(v[1] for v in kept.values())

    # another writer writes the file anew; the new list lies under the SAME stamp and size as the one that is kept
    pr.write_sealed(row, key, path, b'about: version of now...\n')
    os.utime(listed, ns = (st.st_atime_ns, st.st_mtime_ns))
    now = os.stat(listed)
    assert (now.st_mtime_ns, now.st_size) == (st.st_mtime_ns, st.st_size)   # (the story is what it says)
    pr._lists.clear()
    pr._lists.update(kept)
    assert pr.sealed_list(row, key)['files'] != from_file(row, key)['files']     # (what is kept is the list of before)
    pr._lists.clear()
    pr._lists.update(kept)

    assert pr._opened(row, path, key) == b'about: version of now...\n'    # not refused: the list was read again


def test_a_list_that_was_kept_when_its_file_was_old_is_not_read_again_for_a_look(tmp_path):
    root, key, row = make(tmp_path)
    listed = str(root / pr.LIST_FILE)
    long_ago = time.time() - 60
    os.utime(listed, (long_ago, long_ago))
    pr.forget()
    pr._lists.clear()
    L = pr.sealed_list(row, key)
    assert L is not None and [v[1] for v in pr._lists.values()] == [False]      # kept, and not young
    reads = []
    real = pr._read

    def counting(path, patient = True):
        reads.append(os.path.basename(str(path)))
        return real(path, patient)

    pr._read = counting
    try:
        assert pr.sealed_list(row, key, 'again') is L and reads == []            # a reader's second look: the kept one
        assert pr.sealed_list(row, key, 'file') == L and reads == [pr.LIST_FILE]  # a writer's look: the file
    finally:
        pr._read = real


def test_a_writer_reads_the_list_from_its_file_whatever_its_process_kept(tmp_path):
    root, key, row = make(tmp_path)
    path = str(root / 'demo.person' / 'p1' / '_desc.yaml')
    place = 'demo.person/p1/_desc.yaml'
    listed = str(root / pr.LIST_FILE)
    for n in range(6):                                   # (the serial gets two digits, and keeps them below)
        pr.write_sealed(row, key, path, b'about: version of before\n')
    assert pr.sealed_list(row, key) is not None          # (this process keeps the list)
    kept, st = dict(pr._lists), os.stat(listed)
    pr.write_sealed(row, key, path, b'about: version of now...\n')        # (as another writer wrote it)
    new_hash = digest(path + SUFFIX)
    os.utime(listed, ns = (st.st_atime_ns, st.st_mtime_ns))
    now = os.stat(listed)
    assert (now.st_mtime_ns, now.st_size) == (st.st_mtime_ns, st.st_size) and kept
    pr._lists.clear()
    pr._lists.update(kept)                               # what the process kept is the list of before, under the stamp of the new one

    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
    L = from_file(row, key)
    assert L is not None and L['files'][place] == new_hash                # the line of the other writer is not written over
    pr.forget()
    assert pr._opened(row, path, key) == b'about: version of now...\n' and clean(root, key)


def test_a_writer_forgets_what_its_process_kept_of_the_list_and_a_list_of_before_is_refused_at_once(tmp_path):
    root, key, row = make(tmp_path)
    listed = root / pr.LIST_FILE
    assert pr.sealed_list(row, key) is not None
    kept, of_before = set(k for k in pr._lists if k[0] == pr._norm(str(listed))), listed.read_bytes()
    assert kept
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'new.txt'), b'x\n')
    assert not (kept & set(pr._lists))                   # nothing kept for the list that was there before the write
    # the list of before the write, put back by somebody who kept it: older than what this process wrote
    write(listed, of_before)
    assert pr.sealed_list(row, key, 'file') is None


# ----------------------------------------------------------------------------- the meta of an artifact

def meta_of_p1(more = ''):
    return ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- made-up\nname: Made Up p1%s\n' % (P1, more)).encode('utf-8')


def vouched(row, key, root, uid = P1, folder = 'p1'):
    return not pr._not_vouched_by(row, from_file(row, key), uid, str(root / 'demo.person' / folder), True)


def test_the_list_vouches_for_a_meta_with_the_bytes_that_the_call_wrote_not_with_what_lies_there_a_moment_later(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    planted = b'artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- planted\n' % P1.encode('ascii')

    # somebody who writes the folder puts other bytes over the clear part right after the holder's call put it there
    fired = at_the_put_of(monkeypatch, str(root / 'demo.person' / 'p1' / (pr.META_SEALED + SUFFIX)), lambda: write(meta, planted))
    pr.write_meta(row, key, str(meta), meta_of_p1())
    monkeypatch.undo()
    assert fired == [1] and meta.read_bytes() == planted
    line = from_file(row, key)['artifacts'][P1]
    own = pr._meta_text('_cmeta.yaml', pr.clear_meta(pr._parse_meta('_cmeta.yaml', meta_of_p1())))
    assert line == {'meta': 'demo.person/p1/_cmeta.yaml', 'sha256': hashlib.sha256(own).hexdigest()}
    assert line['sha256'] != hashlib.sha256(planted).hexdigest()
    assert not vouched(row, key, root) and counts(root, key)['meta_changed'] == 1       # the planted bytes are vouched for by nothing
    # a sealing by the holder puts the clear part right again, from the sealed whole - and vouches for what it wrote
    assert pr.seal_repository(str(root), key) == 1
    assert meta.read_bytes() == own and vouched(row, key, root) and clean(root, key)


@pytest.mark.parametrize('how', ['take_clear', 'anew'])
def test_a_sealing_vouches_for_the_clear_part_that_it_wrote_not_for_what_lies_there_when_the_list_is_written(tmp_path, monkeypatch, how):
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    write(meta, meta_of_p1('\nnote: written whole in clear by a program'))            # (a meta that waits)
    planted = b'artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- planted\n' % P1.encode('ascii')
    name = '_name_in_list' if how == 'take_clear' else '_list_of_now'
    real, fired = getattr(pr, name), []

    def at_the_list(*a, **k):
        # somebody who writes the folder puts other bytes over the clear part, after the sealing wrote it and before
        # the list is written
        fired.append(1)
        write(meta, planted)
        return real(*a, **k)

    if how == 'anew':
        os.remove(str(root / pr.LIST_FILE))              # (no list: the holder's word that what is there is the repository)
    monkeypatch.setattr(pr, name, at_the_list)
    assert pr.seal_repository(str(root), key, **{how: True}) == 1
    monkeypatch.undo()
    assert fired == [1] and meta.read_bytes() == planted
    own = pr._meta_text('_cmeta.yaml', pr.clear_meta(pr._parse_meta('_cmeta.yaml', meta_of_p1())))
    assert from_file(row, key)['artifacts'][P1] == {'meta': 'demo.person/p1/_cmeta.yaml', 'sha256': hashlib.sha256(own).hexdigest()}
    assert not vouched(row, key, root)


def test_a_file_written_into_an_artifact_tells_the_list_nothing_of_the_artifact(tmp_path):
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    line = dict(from_file(row, key)['artifacts'][P1])
    write(meta, meta.read_bytes().replace(b'p1,', b'px,'))                # (somebody who writes the folder changes the clear part)
    assert not vouched(row, key, root)
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'more.txt'), b'a file of the holder\n')
    assert from_file(row, key)['artifacts'][P1] == line and not vouched(row, key, root)
    assert counts(root, key)['meta_changed'] == 1


def test_a_write_of_a_meta_that_is_refused_changes_neither_of_its_files(tmp_path):
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    os.remove(str(root / pr.LIST_FILE))
    pr.forget()
    before = {n: digest(root / n) for n in names_of(root)}
    said = raised(lambda: pr.write_meta(row, key, str(meta), meta_of_p1('\nnote: never written')))
    assert said.startswith('PermissionError: ') and 'no sealed list that opens' in said, said
    assert {n: digest(root / n) for n in names_of(root)} == before


def test_the_meta_of_a_category_definition_gets_no_line_of_an_artifact(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    monkeypatch.setattr(pr, 'row_of', lambda path: row if pr._norm(str(path)).startswith(row['cmp']) else None)
    pr.set_keys({row['uid']: key})
    before = dict(from_file(row, key)['artifacts'])
    meta = root / 'category' / 'demo.thing' / '_cmeta.yaml'
    meta.parent.mkdir(parents = True)
    with pr.open(str(meta), 'w') as f:
        f.write('artifact: demo.thing,1111222233334444\ncategory: category,0123456789abcdef\nlast_api_version: 1\n')
    assert from_file(row, key)['artifacts'] == before and clean(root, key)


def test_an_artifact_is_vouched_for_while_its_meta_is_written(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    seen = []

    def look():
        L = from_file(row, key)
        seen.append((vouched(row, key, root), sorted((L.get('was') or {}).get('artifacts') or {}),
                     pr._meta_whole(row, key, str(meta)) is not None))

    first = at_the_put_of(monkeypatch, str(meta), look)                  # (before the clear part is put: the file of before)
    pr.write_meta(row, key, str(meta), meta_of_p1('\nnote: one'))
    monkeypatch.undo()
    second = at_the_put_of(monkeypatch, str(root / 'demo.person' / 'p1' / (pr.META_SEALED + SUFFIX)), look)   # (the new clear part, the whole of before)
    pr.write_meta(row, key, str(meta), meta_of_p1('\nnote: two'))
    monkeypatch.undo()
    assert first == [1] and second == [1]
    assert seen == [(True, [P1], True), (True, [P1], True)], seen
    L = from_file(row, key)
    assert 'was' not in L and vouched(row, key, root) and clean(root, key)
    pr.forget()
    assert b'note: two' in pr._meta_whole(row, key, str(meta))


def test_the_index_looks_again_before_it_leaves_an_artifact_out(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    monkeypatch.setattr(pr, 'rows', lambda: [row])
    pr.set_keys({row['uid']: key})
    ref = {'repo_uid': row['uid'], 'artifact_uid': P1}
    assert pr.unlisted(ref, str(root / 'demo.person' / 'p1')) is False
    # the holder writes the meta anew: what this process kept of the list (young) and of the meta's bytes is of before
    kept, seen = dict(pr._lists), dict(pr._meta_seen)
    st_list, st_meta = os.stat(str(root / pr.LIST_FILE)), os.stat(str(meta))
    pr.write_meta(row, key, str(meta), meta_of_p1('\nnote: x'))
    assert vouched(row, key, root)
    for path, st in ((str(root / pr.LIST_FILE), st_list), (str(meta), st_meta)):
        os.utime(path, ns = (st.st_atime_ns, st.st_mtime_ns))
    now = os.stat(str(root / pr.LIST_FILE))
    assert (now.st_mtime_ns, now.st_size) == (st_list.st_mtime_ns, st_list.st_size)      # (the story is what it says)
    pr._lists.clear()
    pr._lists.update(kept)
    pr._meta_seen.clear()
    pr._meta_seen.update(seen)
    assert pr._not_vouched_by(row, pr.sealed_list(row, key), P1, str(root / 'demo.person' / 'p1'), False)   # (by what is kept: not vouched for)
    pr._lists.clear()
    pr._lists.update(kept)
    pr._meta_seen.clear()
    pr._meta_seen.update(seen)
    assert pr.unlisted(ref, str(root / 'demo.person' / 'p1')) is False    # not left out: looked at again


# ----------------------------------------------------------------------------- a whole repository: one writer among the others

@pytest.mark.parametrize('what', ['a sealing', 'a writing back', 'a move'])
def test_a_whole_repository_sealed_or_written_back_and_a_move_are_one_writer_among_the_others(tmp_path, monkeypatch, what):
    root, key, row = make(tmp_path)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '0.3')
    write(root / 'demo.person' / 'p1' / 'waits.txt', 'written in clear by a program\n')
    # (inside each of the three, at a line that it runs once it has begun: another writer of the repository asks
    # for its turn)
    name = {'a sealing': 'plan', 'a writing back': 'not_vouched', 'a move': '_list_to_write'}[what]
    real, said = getattr(pr, name), []

    def inside(*a, **k):
        if not said:
            said.append('')
            t = threading.Thread(target = lambda: said.append(raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'beside.txt'), b'x\n'))))
            t.start()
            t.join()
        return real(*a, **k)

    if what == 'a sealing':
        monkeypatch.setattr(pr, name, inside)
        assert pr.seal_repository(str(root), key, take_clear = True) == 1
    elif what == 'a writing back':
        assert pr.seal_repository(str(root), key, take_clear = True) == 1
        monkeypatch.setattr(pr, name, inside)
        assert pr.unseal_repository(str(root), key) == 5
    else:
        os.remove(str(root / 'demo.person' / 'p1' / 'waits.txt'))
        monkeypatch.setattr(pr, 'row_of', lambda path: row if pr._norm(str(path)).startswith(row['cmp']) else None)
        pr.set_keys({row['uid']: key})
        os.rename(str(root / 'demo.person' / 'p1'), str(root / 'demo.person' / 'p9'))
        monkeypatch.setattr(pr, name, inside)
        assert pr.moved(str(root / 'demo.person' / 'p1'), str(root / 'demo.person' / 'p9')) == 2
    monkeypatch.undo()
    assert len(said) == 2 and said[1].startswith('TimeoutError: ') and 'nothing of this write was done' in said[1], said
    assert not (root / 'demo.person' / 'p2' / ('beside.txt' + SUFFIX)).exists()
    assert not (root / pr.LIST_LOCK).exists()


def test_a_write_that_comes_behind_a_writing_back_writes_nothing(tmp_path):
    root, key, row = make(tmp_path)
    assert pr.unseal_repository(str(root), key) == 4
    assert from_file(row, key).get('open') is True
    before = names_of(root)
    # (the writer looked at the repository before the writing back: its row still says sealed-only, and so does the file)
    said = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'late.txt'), b'too late\n'))
    assert said.startswith('Refused: ') and 'wrote it back in clear' in said and 'nothing is written sealed' in said, said
    said = raised(lambda: pr.write_meta(row, key, str(root / 'demo.person' / 'p1' / '_cmeta.yaml'), meta_of_p1()))
    assert said.startswith('Refused: ') and 'wrote it back in clear' in said, said
    assert names_of(root) == before
    # and where the command has taken the block out of _cmr.yaml by then
    cmr = root / '_cmr.yaml'
    write(cmr, cmr.read_bytes().replace(b'  sealed_only: yes\n', b''))
    said = raised(lambda: pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'late.txt'), b'too late\n'))
    assert said.startswith('Refused: ') and 'is not the sealed-only repository that it was' in said and 'nothing written' in said, said
    assert names_of(root) == [n for n in before]


def test_what_a_killed_writer_left_does_not_stop_a_writing_back(tmp_path):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / 'a-file.txt'
    pr.write_sealed(row, key, str(path), b'the version of before\n')
    q, job = process(tmp_path, KILLED, {'root': str(root), 'key': key, 'at': 'after the file is put', 'data': 'the new version\n'})
    out, err = q.communicate(job, timeout = 300)
    assert q.returncode == 9 and b'killed' in out, (out, err[-1500:])
    pr.forget()
    assert 'was' in from_file(row, key)
    assert pr.unseal_repository(str(root), key) == 5
    assert path.read_bytes() == b'the new version\n' and from_file(row, key).get('open') is True


# ----------------------------------------------------------------------------- an artifact that moves

def test_a_move_carries_the_line_that_vouched_for_the_artifact_and_vouches_for_nothing_new(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    monkeypatch.setattr(pr, 'row_of', lambda path: row if pr._norm(str(path)).startswith(row['cmp']) else None)
    pr.set_keys({row['uid']: key})
    src, dst = root / 'demo.person' / 'p1', root / 'demo.person' / 'p9'
    line = dict(from_file(row, key)['artifacts'][P1])

    # an artifact as the list vouches for it, renamed: its line follows, with the bytes that it vouched for
    os.rename(str(src), str(dst))
    assert pr.moved(str(src), str(dst)) == 2
    L = from_file(row, key)
    assert L['artifacts'][P1] == {'meta': 'demo.person/p9/_cmeta.yaml', 'sha256': line['sha256']}
    assert vouched(row, key, root, folder = 'p9') and clean(root, key)
    pr.forget()
    assert pr._opened(row, str(dst / '_desc.yaml'), key) == b'about: the made-up person p1\n'

    # one whose clear part somebody changed, renamed: the move vouches for nothing that the list did not vouch for
    meta = dst / '_cmeta.yaml'
    write(meta, meta.read_bytes() + b'tags:\n- planted\n')
    back = root / 'demo.person' / 'p1'
    os.rename(str(dst), str(back))
    assert pr.moved(str(dst), str(back)) == 2
    L = from_file(row, key)
    assert L['artifacts'][P1] == {'meta': 'demo.person/p1/_cmeta.yaml', 'sha256': line['sha256']}
    assert not vouched(row, key, root) and counts(root, key)['meta_changed'] == 1


@pytest.mark.parametrize('clear_part', ['as its sealed whole says', 'changed by somebody who writes the folder'])
def test_an_artifact_that_comes_from_a_repository_without_a_list_is_vouched_for_only_where_its_clear_part_says_its_sealed_whole(tmp_path, monkeypatch, clear_part):
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    src_root, src_key, src_row = make(tmp_path / 'a', strict = False, base = 16)
    came = 'a1b2c3d4e5f60010'
    root, key, row = make(tmp_path / 'b')
    rows = (src_row, row)
    monkeypatch.setattr(pr, 'row_of', lambda path: next((r for r in rows if pr._norm(str(path)).startswith(r['cmp'])), None))
    pr.set_keys({src_row['uid']: src_key, row['uid']: key})
    src, dst = src_root / 'demo.person' / 'p1', root / 'demo.person' / 'p7'
    if clear_part != 'as its sealed whole says':
        write(src / '_cmeta.yaml', (src / '_cmeta.yaml').read_bytes() + b'tags:\n- planted\n')
    os.rename(str(src), str(dst))
    assert pr.moved(str(src), str(dst)) == 2
    L = from_file(row, key)
    assert sorted(p for p in L['files'] if '/p7/' in p) == ['demo.person/p7/_cmeta.sealed', 'demo.person/p7/_desc.yaml']
    pr.forget()
    assert pr._opened(row, str(dst / '_desc.yaml'), key) == b'about: the made-up person p1\n'
    if clear_part == 'as its sealed whole says':
        assert L['artifacts'][came] == {'meta': 'demo.person/p7/_cmeta.yaml', 'sha256': digest(dst / '_cmeta.yaml')}
        assert vouched(row, key, root, uid = came, folder = 'p7') and clean(root, key)
    else:
        assert came not in L['artifacts'] and not vouched(row, key, root, uid = came, folder = 'p7')
        assert counts(root, key)['meta_not_vouched'] == 1


# ----------------------------------------------------------------------------- at the command line

def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# A holder's write through the engine in a home of its own; with "cut", the process ends itself between its two
# writes of the list.
HOLDER = r'''
import os, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
team, name, cut = sys.argv[1], sys.argv[2], sys.argv[3:] == ['cut']
row = pr._row_at(team)
key = pr.machine_keys(cm).get(row['uid'])
if cut:
    seen = []
    def write_list(row_, key_, L, real = pr._write_list):
        seen.append(1)
        if len(seen) == 2:
            sys.stdout.write('CUT\n'); sys.stdout.flush(); os._exit(9)
        return real(row_, key_, L)
    pr._write_list = write_list
pr.write_sealed(row, key, os.path.join(team, 'demo.person', 'p1', name), b'about: written by a holder\n')
sys.stdout.write('WRITTEN\n')
'''


def test_the_status_command_says_a_write_that_was_cut_and_the_next_write_settles_it(tmp_path):
    R = _load('protected_again_replayed_list_19', 'test_protected_again_replayed_list.py')
    home, team, people = R.make(tmp_path)
    rc, out = home.run(['-c', HOLDER, str(team), '_desc.yaml', 'cut'])
    assert rc == 9 and 'CUT' in out and 'WRITTEN' not in out, out[-800:]
    assert (team / pr.LIST_LOCK).exists()                # (what the cut writer left: the file of its lock)

    rc, a, said = home.answer('protection', 'status', 'r-team', '--unattended')
    assert rc == 0 and a['status'].get('list_under_way') == 1 and 'list under way' in said, said[-900:]
    assert not [w for w in ('waiting', 'other_bytes', 'not_listed', 'gone', 'meta_changed') if a['status'].get(w)], a['status']

    rc, out = home.run(['-c', HOLDER, str(team), 'another.yaml'])
    assert rc == 0 and 'WRITTEN' in out, out[-800:]
    rc, a, said = home.answer('protection', 'status', 'r-team', '--unattended')
    assert rc == 0 and not a['status'].get('list_under_way') and 'list under way' not in said, said[-900:]
    assert not [w for w in ('waiting', 'other_bytes', 'not_listed', 'gone', 'meta_changed') if a['status'].get(w)], a['status']
    assert not (team / pr.LIST_LOCK).exists()


KILLED_META = r'''
import json, os, sys
from cmeta import protected as pr
job = json.loads(sys.stdin.read())
row = pr._row_at(job['root'])
meta = os.path.join(job['root'], 'demo.person', job['alias'], '_cmeta.yaml')
def die():
    sys.stdout.write('killed\n'); sys.stdout.flush(); os._exit(9)
if job['at'] == 'before its clear part is put':
    def put(tmp, path, real = pr._put):
        if os.path.basename(path) == '_cmeta.yaml':
            die()
        return real(tmp, path)
    pr._put = put
elif job['at'] == 'between its two files':
    def put(tmp, path, real = pr._put):
        if os.path.basename(path) == pr.META_SEALED + pr.SUFFIX:
            die()
        return real(tmp, path)
    pr._put = put
else:
    seen = []
    def write_list(row, key, L, real = pr._write_list):
        seen.append(1)
        if len(seen) == 2:
            die()
        return real(row, key, L)
    pr._write_list = write_list
pr.write_meta(row, job['key'], meta, job['data'].encode('utf-8'))
print('not killed')
'''

P3 = 'a1b2c3d4e5f60077'


# ----------------------------------------------------------------------------- a meta is two files


def the_meta(alias, uid, more = ''):
    return ('artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- made-up\n- new-tag\nname: Made Up %s%s\n' % (alias, uid, alias, more)).encode('utf-8')


def clear_part_of(whole):
    return pr._meta_text('_cmeta.yaml', pr.clear_meta(pr._parse_meta('_cmeta.yaml', whole)))


def two_files(root, alias):
    folder = root / 'demo.person' / alias
    return folder / '_cmeta.yaml', pathlib.Path(str(folder / pr.META_SEALED) + SUFFIX)


def the_artifact(which):
    return ('p1', P1) if which == 'an artifact that is there' else ('p3', P3)


@pytest.mark.parametrize('at', ['before its clear part is put', 'between its two files', 'after both are put'])
@pytest.mark.parametrize('which', ['an artifact that is there', 'a new artifact'])
def test_a_writer_of_a_meta_that_is_killed_leaves_the_artifact_vouched_for_only_where_both_of_its_files_came(tmp_path, which, at):
    root, key, row = make(tmp_path)
    alias, uid = the_artifact(which)
    meta, whole = two_files(root, alias)
    there = which == 'an artifact that is there'
    if there:
        pr.write_meta(row, key, str(meta), meta_of_p1())
    clear_before = meta.read_bytes() if there else None
    whole_before = whole.read_bytes() if there else None
    line_before = from_file(row, key)['artifacts'].get(uid)
    assert (line_before is not None) == there
    new = the_meta(alias, uid, '\nnote: the new meta')
    line_new = {'meta': 'demo.person/%s/_cmeta.yaml' % alias, 'sha256': hashlib.sha256(clear_part_of(new)).hexdigest()}
    assert clear_part_of(new) != clear_before and line_new != line_before

    q, job = process(tmp_path, KILLED_META, {'root': str(root), 'key': key, 'at': at, 'alias': alias, 'data': new.decode('utf-8')})
    out, err = q.communicate(job, timeout = 300)
    assert q.returncode == 9 and b'killed' in out and b'not killed' not in out, (out, err[-1500:])

    # what the killed writer left: the list names the new line and keeps the one of before, for the two of them
    pr.forget()
    L = from_file(row, key)
    assert L['artifacts'][uid] == line_new
    assert L.get('was') == {'files': {'demo.person/%s/%s' % (alias, pr.META_SEALED): hashlib.sha256(whole_before).hexdigest() if there else None},
                            'artifacts': {uid: line_before}}, L.get('was')
    assert counts(root, key)['list'].get('under_way') == 2
    clear_came = at != 'before its clear part is put'
    whole_came = at == 'after both are put'
    assert (meta.read_bytes() if meta.is_file() else None) == (clear_part_of(new) if clear_came else clear_before)
    whole_now = whole.read_bytes() if whole.is_file() else None
    assert (whole_now != whole_before) is whole_came
    # (an artifact that was there is vouched for meanwhile - with the clear part of before or with the new one: both
    # are the holder's own; a new one where its clear part lies there)
    assert vouched(row, key, root, uid, alias) is (there or clear_came)
    for name in left_behind(root):
        if '.tmp-' in name:
            os.remove(str(root / name))

    # the next writer of the repository - of ANOTHER file - settles it by what lies in place
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
    pr.forget()
    L = from_file(row, key)
    assert 'was' not in L and 'under_way' not in counts(root, key)['list']
    if whole_came:
        # both files came: the new meta, vouched for
        assert L['artifacts'][uid] == line_new and vouched(row, key, root, uid, alias) and clean(root, key)
        assert b'note: the new meta' in pr._meta_whole(row, key, str(meta))
        return
    # the sealed whole did not come: the line of before is back - for a new artifact, no line
    assert L['artifacts'].get(uid) == line_before
    if not clear_came:
        # nothing came: as before the write
        assert vouched(row, key, root, uid, alias) is there and clean(root, key)
        assert (meta.read_bytes() if meta.is_file() else None) == clear_before
        return
    # THE WRITE WAS CUT BETWEEN ITS TWO FILES: the new clear part lies beside the whole of before (beside none, for a
    # new artifact). It is vouched for by nothing, and status says so
    assert not vouched(row, key, root, uid, alias) and not clean(root, key)
    c = counts(root, key)
    assert (c['meta_changed'], c['meta_not_vouched']) == ((1, 0) if there else (0, 1)), c
    if there:
        # the whole of before is what a holder reads; a holder's sealing writes the clear part again from it
        assert b'note: the new meta' not in pr._meta_whole(row, key, str(meta))
        assert pr.seal_repository(str(root), key) == 1
        pr.forget()
        assert meta.read_bytes() == clear_before and from_file(row, key)['artifacts'][uid] == line_before
    else:
        # a sealing has nothing to write it from: the write is asked again
        assert pr.seal_repository(str(root), key) == 0 and not vouched(row, key, root, uid, alias)
        pr.write_meta(row, key, str(meta), new)
        pr.forget()
        assert from_file(row, key)['artifacts'][uid] == line_new and b'note: the new meta' in pr._meta_whole(row, key, str(meta))
    assert vouched(row, key, root, uid, alias) and clean(root, key)


@pytest.mark.parametrize('which', ['an artifact that is there', 'a new artifact'])
def test_where_the_sealed_whole_of_a_meta_cannot_be_put_in_place_the_artifact_is_vouched_for_by_nothing_and_status_says_so(tmp_path, monkeypatch, which):
    root, key, row = make(tmp_path)
    alias, uid = the_artifact(which)
    meta, whole = two_files(root, alias)
    there = which == 'an artifact that is there'
    if there:
        pr.write_meta(row, key, str(meta), meta_of_p1())
    clear_before = meta.read_bytes() if there else None
    line_before = from_file(row, key)['artifacts'].get(uid)
    new = the_meta(alias, uid, '\nnote: the new meta')

    # another program has the place of the sealed whole for itself: the clear part is in place by then
    fired = at_the_put_of(monkeypatch, str(whole), refuse = True)
    said = raised(lambda: pr.write_meta(row, key, str(meta), new))
    monkeypatch.undo()
    assert fired == [1] and said.startswith('PermissionError: ') and 'made up' in said, said

    # the writer lives: the list is settled at once - the line of before (no line, for a new artifact) - and the new
    # clear part that lies there is vouched for by nothing
    pr.forget()
    L = from_file(row, key)
    assert 'was' not in L and L['artifacts'].get(uid) == line_before and left_behind(root) == []
    assert meta.read_bytes() == clear_part_of(new) != clear_before and whole.is_file() is there
    assert not vouched(row, key, root, uid, alias)
    c = counts(root, key)
    assert (c['meta_changed'], c['meta_not_vouched']) == ((1, 0) if there else (0, 1)), c

    # the write, asked again, puts both files and the line right
    pr.write_meta(row, key, str(meta), new)
    pr.forget()
    assert from_file(row, key)['artifacts'][uid] == {'meta': 'demo.person/%s/_cmeta.yaml' % alias, 'sha256': hashlib.sha256(clear_part_of(new)).hexdigest()}
    assert b'note: the new meta' in pr._meta_whole(row, key, str(meta)) and vouched(row, key, root, uid, alias) and clean(root, key)


# ----------------------------------------------------------------------------- the wait for a turn is one wait


def test_the_wait_for_a_turn_is_one_wait_what_a_thread_took_of_it_is_not_waited_again_for_a_process(tmp_path, monkeypatch):
    from cmeta.utils import files

    root, key, row = make(tmp_path)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '60')
    real, asked = files._acquire_lock, []

    def stand_in(path, timeout = None, **more):
        # (the engine's own lock of the list's file, asked for as the turn asks: it says how long it may wait)
        if os.path.basename(str(path)) == pr.LIST_FILE:
            asked.append(timeout)
        return real(path, timeout = timeout, **more)

    monkeypatch.setattr(files, '_acquire_lock', stand_in)
    has_it = threading.Event()

    def first():
        with pr.turn(str(root)):
            has_it.set()
            time.sleep(6.0)

    t = threading.Thread(target = first)
    t.start()
    try:
        assert has_it.wait(30)
        # a second writer of the same process: it waits for the thread that has the turn, then asks for the lock
        pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'waited.txt'), b'waited\n')
    finally:
        t.join()
    assert len(asked) == 2 and None not in asked, asked
    # (the bounds leave seconds to spare: a stall of the machine fails neither)
    assert 50.0 <= asked[0] <= 60.0, asked                  # the first writer waited for nobody: the whole wait
    assert 0.0 < asked[1] <= 60.0 - 3.0, asked              # the second: what its wait for the thread left
    assert pr._opened(row, str(root / 'demo.person' / 'p1' / 'waited.txt'), key) == b'waited\n' and clean(root, key)


# ----------------------------------------------------------------------------- the second form: what a first look found

def as_a_home(monkeypatch, *rows):
    """The repositories of the stories as the protected repositories of a home (what the reader asks: rows, row_of)."""
    monkeypatch.setattr(pr, 'rows', lambda: list(rows))
    monkeypatch.setattr(pr, 'row_of', lambda path: next((r for r in rows if pr._norm(str(path)).startswith(r['cmp'])), None))


class Cut(BaseException):
    """Stands for a writer that is killed: nothing of the engine catches it but the handlers of BaseException."""


def cut_at_the_second_write_of_the_list(monkeypatch, with_what = Cut):
    """The write of the list that drops the line of before (the second of a write) does not come: the writer is
    killed there (Cut), or the list cannot be written at that moment (an OSError). Says that it fired (two entries)."""
    real, seen = pr._write_list, []

    def stand_in(row, key, L):
        seen.append(1)
        if len(seen) == 2:
            raise Cut() if with_what is Cut else with_what(13, 'made up: the list could not be written')
        return real(row, key, L)

    monkeypatch.setattr(pr, '_write_list', stand_in)
    return seen


class ForItself:
    """Another program has a file for itself for a moment (Windows: opened with no sharing at all - nobody else reads
    it, writes it or puts another file in its place)."""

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


# --- what cannot be read settles nothing

@pytest.mark.skipif(sys.platform != 'win32', reason = 'a file is held with no sharing on Windows')
@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_where_another_program_has_the_sealed_file_for_itself_the_write_fails_and_the_file_of_before_is_read_on(tmp_path, strict):
    root, key, row = make(tmp_path, strict = strict)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    place = 'demo.person/p1/_desc.yaml'
    before = pr._opened(row, str(path), key)
    with ForItself(str(path) + SUFFIX):                    # (a real handle: no stand-in of the engine's replace)
        said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: never in place\n'))
    assert said.startswith('PermissionError'), said
    pr.forget()
    assert pr._opened(row, str(path), key) == before       # the file of before is read on
    assert left_behind(root) == []
    if strict:
        # the settling could not read the file either: both versions stay named, until a writer that can read it settles
        L = from_file(row, key)
        assert sorted(pr._was(L)[0]) == [place] and counts(root, key)['other_bytes'] == 0, L.get('was')
        pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
        L = from_file(row, key)
        assert 'was' not in L and L['files'][place] == digest(str(path) + SUFFIX) and clean(root, key)
        pr.forget()
        assert pr._opened(row, str(path), key) == before


def test_a_file_that_the_settling_cannot_read_for_a_moment_keeps_its_line_and_stays_under_way(tmp_path, monkeypatch):
    """A writer is killed after the put of a NEW file; the next writer settles, and at that moment another program
    has the file for itself. "Cannot be read" is not "nothing lies there": the line stays, the file is read on, and
    the write stays under way until a writer that can read the file has its turn."""
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / 'brand-new.txt'
    place = 'demo.person/p1/brand-new.txt'
    seen = cut_at_the_second_write_of_the_list(monkeypatch)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'a new file of the holder\n'))
    monkeypatch.undo()
    assert said.startswith('Cut') and len(seen) == 2
    assert pr._was(from_file(row, key))[0] == {place: None} and pathlib.Path(str(path) + SUFFIX).is_file()
    real, fired = pr._read, []
    victim = os.path.normcase(os.path.abspath(str(path) + SUFFIX))

    def stand_in(p, patient = True):
        if os.path.normcase(os.path.abspath(str(p))) == victim:
            fired.append(1)
            raise PermissionError(13, 'made up: another program has this file for itself', str(p))
        return real(p, patient)

    monkeypatch.setattr(pr, '_read', stand_in)
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')      # the next writer: it cannot read the file
    monkeypatch.undo()
    L = from_file(row, key)
    assert fired and place in L['files'] and pr._was(L)[0] == {place: None}, (fired, L.get('was'))
    assert 'demo.person/p2/other.txt' in L['files']        # (its own write is done, and named)
    pr.forget()
    assert pr._opened(row, str(path), key) == b'a new file of the holder\n'
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'third.txt'), b'a third file\n')      # a writer that can read it
    assert 'was' not in from_file(row, key) and clean(root, key)
    pr.forget()
    assert pr._opened(row, str(path), key) == b'a new file of the holder\n'


def cannot_be_read(monkeypatch, *paths):
    """Another program has these files for itself at this moment: the engine's read of each fails (says that it fired)."""
    real, fired = pr._read, []
    victims = {os.path.normcase(os.path.abspath(str(p))) for p in paths}

    def stand_in(p, patient = True):
        if os.path.normcase(os.path.abspath(str(p))) in victims:
            fired.append(1)
            raise PermissionError(13, 'made up: another program has this file for itself', str(p))
        return real(p, patient)

    monkeypatch.setattr(pr, '_read', stand_in)
    return fired


def test_a_file_whose_cut_write_could_not_be_settled_is_not_written_over_until_it_can_be_read(tmp_path, monkeypatch):
    """A writer is killed after the put of a file; while another program has that file for itself, the next writer
    cannot tell which of the two versions lies there - and the list keeps ONE line of before per place. A write of
    that very file is refused then, and changes nothing; once the file can be read, it is written."""
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    place = 'demo.person/p1/_desc.yaml'
    before = from_file(row, key)['files'][place]
    seen = cut_at_the_second_write_of_the_list(monkeypatch)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: the version of the killed writer\n'))
    monkeypatch.undo()
    assert said.startswith('Cut') and len(seen) == 2
    under_way, listed = from_file(row, key), digest(root / pr.LIST_FILE)
    assert pr._was(under_way)[0] == {place: before}
    fired = cannot_be_read(monkeypatch, str(path) + SUFFIX)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: a third version\n'))
    monkeypatch.undo()
    assert fired and said.startswith('PermissionError') and 'is not settled' in said and 'asked again' in said, said
    assert digest(root / pr.LIST_FILE) == listed and left_behind(root) == []           # nothing changed: both versions named, as before
    pr.forget()
    assert pr._opened(row, str(path), key) == b'about: the version of the killed writer\n'     # what lies there is read on
    pr.write_sealed(row, key, str(path), b'about: a third version\n')                  # the file can be read: it is written
    assert 'was' not in from_file(row, key) and clean(root, key)
    pr.forget()
    assert pr._opened(row, str(path), key) == b'about: a third version\n'


def test_a_meta_whose_cut_write_could_not_be_settled_stays_under_way_and_is_not_written_over(tmp_path, monkeypatch):
    """The same for the meta of an artifact: a writer is killed after both of its files came; the next writer cannot
    read the clear part at that moment. The artifact stays under way with both of its lines, and a write of that meta
    is refused until its files can be read."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    whole = 'demo.person/p1/' + pr.META_SEALED
    ref = {'repo_uid': row['uid'], 'artifact_uid': P1}
    line = dict(from_file(row, key)['artifacts'][P1])
    new = ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- new-tag\nname: Made Up p1\n' % P1).encode('utf-8')
    real = pr._write_list
    seen = cut_at_the_second_write_of_the_list(monkeypatch)
    said = raised(lambda: pr.write_meta(row, key, str(meta), new))
    monkeypatch.setattr(pr, '_write_list', real)
    assert said.startswith('Cut') and len(seen) == 2
    under_way = from_file(row, key)
    assert pr._was(under_way)[1] == {P1: line} and sorted(pr._was(under_way)[0]) == [whole]
    part = meta.read_bytes()

    real_read = pr._read
    fired = cannot_be_read(monkeypatch, meta)
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')     # the next writer: another file
    L = from_file(row, key)
    assert fired and pr._was(L)[1] == {P1: line} and L['artifacts'][P1] == under_way['artifacts'][P1], L.get('was')
    assert sorted(pr._was(L)[0]) == [whole] and 'demo.person/p2/other.txt' in L['files']   # (a meta is settled whole: its sealed whole waits with it)
    listed = digest(root / pr.LIST_FILE)
    said = raised(lambda: pr.write_meta(row, key, str(meta), new + b'note: a third version\n'))
    monkeypatch.setattr(pr, '_read', real_read)
    assert said.startswith('PermissionError') and 'is not settled' in said, said
    assert digest(root / pr.LIST_FILE) == listed and meta.read_bytes() == part and left_behind(root) == []
    pr.forget()
    assert pr.unlisted(ref, str(root / 'demo.person' / 'p1')) is False                 # the artifact is vouched for meanwhile

    pr.write_meta(row, key, str(meta), new + b'note: a third version\n')               # its files can be read: it is written
    assert 'was' not in from_file(row, key) and clean(root, key)
    pr.forget()
    assert pr.unlisted(ref, str(root / 'demo.person' / 'p1')) is False


def test_a_write_that_is_cut_while_an_earlier_one_is_still_under_way_leaves_both_under_way(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    a = root / 'demo.person' / 'p1' / 'brand-new.txt'
    b = root / 'demo.person' / 'p2' / '_desc.yaml'
    place_a, place_b = 'demo.person/p1/brand-new.txt', 'demo.person/p2/_desc.yaml'
    before_b = from_file(row, key)['files'][place_b]
    seen = cut_at_the_second_write_of_the_list(monkeypatch)
    said = raised(lambda: pr.write_sealed(row, key, str(a), b'a new file of the holder\n'))
    monkeypatch.undo()
    assert said.startswith('Cut') and len(seen) == 2
    # the next writer cannot read that file (another program has it) - and is killed itself before its last write of the list
    fired = cannot_be_read(monkeypatch, str(a) + SUFFIX)
    seen = cut_at_the_second_write_of_the_list(monkeypatch)
    said = raised(lambda: pr.write_sealed(row, key, str(b), b'about: the new version of b\n'))
    monkeypatch.undo()
    L = from_file(row, key)
    assert fired and said.startswith('Cut') and len(seen) == 2
    assert pr._was(L)[0] == {place_a: None, place_b: before_b}, L.get('was')
    pr.forget()
    assert pr._opened(row, str(a), key) == b'a new file of the holder\n' and pr._opened(row, str(b), key) == b'about: the new version of b\n'
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
    assert 'was' not in from_file(row, key) and clean(root, key)


def test_other_bytes_at_the_place_of_a_cut_write_leave_the_line_as_the_writer_wrote_it(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    place = 'demo.person/p1/_desc.yaml'
    seen = cut_at_the_second_write_of_the_list(monkeypatch)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: the new version\n'))
    monkeypatch.undo()
    assert said.startswith('Cut') and len(seen) == 2 and 'was' in from_file(row, key)
    meant = digest(str(path) + SUFFIX)
    write(str(path) + SUFFIX, b'other bytes, put there by somebody who writes the folder')
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
    L = from_file(row, key)
    assert 'was' not in L and L['files'].get(place) == meant and counts(root, key)['other_bytes'] == 1


def test_the_limit_after_a_killed_writer_whoever_writes_the_folder_decides_which_version_stays(tmp_path, monkeypatch):
    """THE LIMIT that the page says: the next writer settles a cut write "by what lies in the folder then". Both
    versions are a holder's own bytes - but which of the two stays is decided by whoever writes the folder: the
    bytes of before, put back before the next writer's turn, are the line for good, and status says nothing."""
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    place = 'demo.person/p1/_desc.yaml'
    before = pathlib.Path(str(path) + SUFFIX).read_bytes()
    seen = cut_at_the_second_write_of_the_list(monkeypatch)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: the new version\n'))
    monkeypatch.undo()
    assert said.startswith('Cut') and len(seen) == 2
    pr.forget()
    assert pr._opened(row, str(path), key) == b'about: the new version\n'            # the holder's write came: file and line
    write(str(path) + SUFFIX, before)                                                # somebody who writes the folder, and kept the bytes
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
    L = from_file(row, key)
    pr.forget()
    assert 'was' not in L and L['files'][place] == hashlib.sha256(before).hexdigest()
    assert pr._opened(row, str(path), key) == b'about: the made-up person p1\n' and clean(root, key)


def test_an_error_at_the_last_write_of_the_list_leaves_the_write_done_and_the_next_writer_settles(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    place = 'demo.person/p1/_desc.yaml'
    seen = cut_at_the_second_write_of_the_list(monkeypatch, PermissionError)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: the new version\n'))
    monkeypatch.undo()
    L = from_file(row, key)
    pr.forget()
    assert said == '' and len(seen) == 2 and 'was' in L and L['files'][place] == digest(str(path) + SUFFIX)
    assert pr._opened(row, str(path), key) == b'about: the new version\n'
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
    assert 'was' not in from_file(row, key)


def test_two_cut_writes_behind_each_other_leave_the_second_alone_under_way(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    a = root / 'demo.person' / 'p1' / '_desc.yaml'
    b = root / 'demo.person' / 'p2' / '_desc.yaml'
    for path, text in ((a, b'about: the new version of a\n'), (b, b'about: the new version of b\n')):
        seen = cut_at_the_second_write_of_the_list(monkeypatch)
        said = raised(lambda: pr.write_sealed(row, key, str(path), text))
        monkeypatch.undo()
        assert said.startswith('Cut') and len(seen) == 2
    L = from_file(row, key)
    assert sorted(pr._was(L)[0]) == ['demo.person/p2/_desc.yaml']                    # (the second writer settled the first)
    assert L['files']['demo.person/p1/_desc.yaml'] == digest(str(a) + SUFFIX) and L['files']['demo.person/p2/_desc.yaml'] == digest(str(b) + SUFFIX)
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p2' / 'other.txt'), b'another file\n')
    assert 'was' not in from_file(row, key)
    pr.forget()
    assert [pr._opened(row, str(p), key) for p in (a, b)] == [b'about: the new version of a\n', b'about: the new version of b\n']


@pytest.mark.parametrize('what', ['a clear file waits', 'nothing to seal'])
def test_a_sealing_is_a_writer_that_settles_what_a_cut_write_left(tmp_path, monkeypatch, what):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    seen = cut_at_the_second_write_of_the_list(monkeypatch)
    said = raised(lambda: pr.write_sealed(row, key, str(path), b'about: the new version\n'))
    monkeypatch.undo()
    assert said.startswith('Cut') and len(seen) == 2 and 'was' in from_file(row, key)
    if what == 'a clear file waits':
        write(root / 'demo.person' / 'p2' / 'waits.txt', 'written in clear by a program\n')
        assert pr.seal_repository(str(root), key, take_clear = True) == 1
    else:
        assert pr.seal_repository(str(root), key) == 0
    assert 'was' not in from_file(row, key) and clean(root, key)


# --- a reader beside a writer

@pytest.mark.parametrize('asks', ['isfile', 'read_bytes', 'unlisted', 'the list itself'])
def test_a_reader_thread_is_not_told_put_back_for_a_list_that_a_writer_thread_writes_while_it_reads(tmp_path, monkeypatch, asks):
    """The reader has the bytes of the list in its hand; a writer THREAD of the same process writes another file
    meanwhile (two newer lists). A list is read, and its serial weighed, in one step among the threads of a process:
    the reader's list does not count as "older than one that this process saw"."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    path = str(root / 'demo.person' / 'p1' / '_desc.yaml')
    other = str(root / 'demo.person' / 'p2' / 'other.txt')
    ref = {'repo_uid': row['uid'], 'artifact_uid': P1}
    assert pr.isfile(path) and pr.unlisted(ref, str(root / 'demo.person' / 'p1')) is False
    real, fired, me, said, go, done = pr._read, [], threading.get_ident(), [], threading.Event(), threading.Event()

    def writer():
        pr.set_keys({row['uid']: key})
        go.wait(30)
        said.append(raised(lambda: pr.write_sealed(row, key, other, b'another file, written by another thread\n')))
        done.set()

    def stand_in(p, patient = True):
        data = real(p, patient)
        if os.path.basename(str(p)) == pr.LIST_FILE and threading.get_ident() == me and not fired:
            fired.append(1)
            go.set()
            done.wait(1.0)                                 # (the writer writes now - as far as the reader lets it)
        return data

    t = threading.Thread(target = writer)
    t.start()
    pr._lists.clear()                                      # (the reader's process keeps no list for the stamp of now: it reads the file)
    pr.forget()
    monkeypatch.setattr(pr, '_read', stand_in)
    if asks == 'isfile':
        got, want = pr.isfile(path), True
    elif asks == 'read_bytes':
        got, want = raised(lambda: pr.read_bytes(path)), ''
    elif asks == 'the list itself':
        # (what the three above rest on: they look again before they refuse, and would hide a list refused here)
        got, want = pr.sealed_list(row, key) is not None, True
    else:
        got, want = pr.unlisted(ref, str(root / 'demo.person' / 'p1')), False
    monkeypatch.undo()
    t.join(60)
    assert fired == [1] and said == [''] and got == want, (asks, fired, said, got)
    assert pr._opened(row, other, key) == b'another file, written by another thread\n'


@pytest.mark.parametrize('which', ['another file', 'the same file'])
def test_readers_beside_a_writer_thread_are_told_nothing_that_is_not_so(tmp_path, monkeypatch, which):
    """Real threads, no stand-in: three readers of one process ask `isfile`, `unlisted` and `read_bytes` of a file
    while a writer thread of the same process writes 150 times. None is told "not there", "left out" or refused."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    path = str(root / 'demo.person' / 'p1' / '_desc.yaml')
    target = path if which == 'the same file' else str(root / 'demo.person' / 'p2' / 'other.txt')
    ref = {'repo_uid': row['uid'], 'artifact_uid': P1}
    stop, odd, reads = threading.Event(), {}, [0]

    def reader():
        pr.set_keys({row['uid']: key})
        while not stop.is_set():
            for name, call, want in (('isfile', lambda: pr.isfile(path), True),
                                     ('unlisted', lambda: pr.unlisted(ref, str(root / 'demo.person' / 'p1')), False)):
                try:
                    got = call()
                except BaseException as x:
                    got = type(x).__name__
                if got != want:
                    odd[name + ' -> ' + str(got)] = odd.get(name + ' -> ' + str(got), 0) + 1
            try:
                pr.read_bytes(path)
            except BaseException as x:
                odd['read_bytes -> ' + type(x).__name__] = odd.get('read_bytes -> ' + type(x).__name__, 0) + 1
            reads[0] += 1

    readers = [threading.Thread(target = reader) for _ in range(3)]
    for t in readers:
        t.start()
    try:
        for n in range(150):
            pr.write_sealed(row, key, target, ('about: version %03d\n' % n).encode('utf-8'))
    finally:
        stop.set()
        for t in readers:
            t.join()
    # (the file that is written 150 times in a row: the limit that the page says - three whole writes, each between
    # the two looks of one read, refuse that read; it is asked again. It is met by chance here, and it is all that is met)
    limit = odd.pop('read_bytes -> PermissionError', 0) if which == 'the same file' else 0
    assert reads[0] > 0 and odd == {} and limit * 50 <= reads[0], (reads[0], odd, limit)


@pytest.mark.parametrize('writes', [2, 3])
def test_a_reader_looks_three_times_before_a_refusal_counts(tmp_path, monkeypatch, writes):
    """Whole writes of the ONE file that a reader reads, each between its look at the file and its look at the list:
    with two of them the reader reads; with three it is refused once (the page says so), and reads when it asks again."""
    root, key, row = make(tmp_path)
    path = str(root / 'demo.person' / 'p1' / '_desc.yaml')
    real, fired, me, armed = pr.sealed_list, [], threading.get_ident(), []

    def stand_in(r, k, look = None):
        if threading.get_ident() == me and armed and len(fired) < writes:
            fired.append(1)
            t = threading.Thread(target = lambda: pr.write_sealed(row, key, path, ('about: version %d\n' % len(fired)).encode('utf-8')))
            t.start()
            t.join()
        return real(r, k, look)

    monkeypatch.setattr(pr, 'sealed_list', stand_in)
    pr.forget()
    armed.append(1)
    said = raised(lambda: pr._opened(row, path, key))
    armed.clear()
    monkeypatch.undo()
    assert len(fired) == writes
    assert (said == '') if writes == 2 else said.startswith('PermissionError'), said
    pr.forget()
    assert pr._opened(row, path, key) == ('about: version %d\n' % writes).encode('utf-8')


def test_threads_that_wait_for_the_list_take_the_read_of_the_first(tmp_path, monkeypatch):
    """The list is read from its file by one thread of a process at a time; a thread that waited for another one's
    read takes that read - one read of the file serves them all (the threads of a server after a write)."""
    root, key, row = make(tmp_path)
    real, reads, got = pr._read, [], []

    def stand_in(p, patient = True):
        if os.path.basename(str(p)) == pr.LIST_FILE:
            reads.append(threading.get_ident())
            time.sleep(0.5)                                # (the others arrive meanwhile, and wait)
        return real(p, patient)

    pr.forget()
    pr._lists.clear()
    monkeypatch.setattr(pr, '_read', stand_in)
    threads = [threading.Thread(target = lambda: got.append(pr.sealed_list(row, key))) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    monkeypatch.undo()
    assert len(reads) == 1 and len(got) == 4 and all(g and g == got[0] for g in got), (len(reads), len(got))


def kept_young(row, key, what):
    """What this process keeps of the list under the stamp and size of its file NOW, kept as young (its file written
    a moment ago): `what` - a list, or False for a read that did not open at that moment."""
    listed = os.path.join(row['root'], pr.LIST_FILE)
    st = os.stat(listed)
    pr._lists.clear()
    pr._lists[(pr._norm(listed), st.st_mtime_ns, st.st_size, pr.fingerprint(key))] = (what, True)


@pytest.mark.parametrize('kept', ['a list of before', 'a read that did not open'])
def test_not_there_and_left_out_count_only_after_a_second_look_at_a_list_that_was_kept_young(tmp_path, monkeypatch, kept):
    """What a process kept of the list a moment ago may be the list of before a write under the same stamp and size,
    or a read that did not open at that moment. Before a reader says "not there", or leaves an artifact out, the
    list is read from its file once more."""
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    path = str(root / 'demo.person' / 'p1' / '_desc.yaml')
    place = 'demo.person/p1/_desc.yaml'
    ref = {'repo_uid': row['uid'], 'artifact_uid': P1}
    now = from_file(row, key)
    what = False if kept != 'a list of before' else dict(now, files = {p: h for p, h in now['files'].items() if p != place},
                                                         artifacts = {u: a for u, a in now['artifacts'].items() if u != P1})
    pr.forget()
    kept_young(row, key, what)
    assert pr.isfile(path) is True
    pr.forget()
    kept_young(row, key, what)
    assert pr.unlisted(ref, str(root / 'demo.person' / 'p1')) is False


def test_a_writing_back_weighs_the_folder_against_the_list_as_its_file_holds_it(tmp_path):
    """What the process kept of the list a moment ago (the list of before a write) does not decide what a writing
    back finds "not vouched for": inside its turn it reads the list from its file."""
    root, key, row = make(tmp_path)
    place = 'demo.person/p1/_desc.yaml'
    now = from_file(row, key)
    kept_young(row, key, dict(now, files = {p: h for p, h in now['files'].items() if p != place}))
    assert raised(lambda: pr.unseal_repository(str(root), key)) == ''
    assert (root / 'demo.person' / 'p1' / '_desc.yaml').read_bytes() == b'about: the made-up person p1\n'


# --- the writers that wait

def test_a_write_without_the_key_is_refused_at_once_and_waits_for_no_turn(tmp_path, monkeypatch):
    """A call without the key writes nothing into a sealed-only repository, and is told so at once: it does not wait
    for a writer's turn first (a sealing may have it for minutes), and takes none."""
    from cmeta.utils import files

    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '60')
    target = root / 'demo.person' / 'p1' / 'note.txt'
    said = []

    def engine_write():
        pr.set_keys({})
        began = time.monotonic()
        try:
            r = files.safe_write_file(str(target), 'a note of somebody without the key\n')
            said.append((r.get('error') or 'written') if isinstance(r, dict) else repr(r))
        except BaseException as x:
            said.append(type(x).__name__ + ': ' + str(x))
        said.append(time.monotonic() - began)

    t = threading.Thread(target = engine_write)
    with pr.turn(str(root)):                               # (a writer has the turn: a sealing, a writing back)
        t.start()
        t.join(20)
        waits = t.is_alive()
    t.join(90)
    assert not waits and len(said) == 2 and said[1] < 15, said
    assert said[0] != 'written' and not target.exists() and not pathlib.Path(str(target) + SUFFIX).exists(), said
    assert [n for n in names_of(root) if n.endswith('.lock') and n != pr.LIST_LOCK] == []


@pytest.mark.parametrize('what', ['status', 'protect', 'protect --take_clear', 'unprotect'])
@pytest.mark.parametrize('writer', ['a write', 'an update'])
def test_the_lock_file_of_a_writer_that_waits_for_its_turn_is_no_content(tmp_path, monkeypatch, writer, what):
    """The engine's own write of a file takes the lock of that file (`<file>.lock`, beside it) - a plain write when
    it starts, an update (read, change, write) from its read on - and waits for its turn with it. That file is the
    engine's lock: the writer that has the turn (a sealing, a writing back) and a look at the folder (status) do not
    count it as a clear file that waits, and a sealing with take_clear neither seals nor removes it."""
    from cmeta.utils import files

    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '60')
    target = root / 'demo.person' / 'p1' / ('note.txt' if writer == 'a write' else '_cmeta.yaml')
    lock = pathlib.Path(str(target) + '.lock')
    said, got = [], {}

    def engine_write():
        pr.set_keys({row['uid']: key})
        try:
            if writer == 'a write':
                r = files.safe_write_file(str(target), 'a note of the holder\n')
            else:
                r = files.safe_read_file(str(target), lock = True, keep_locked = True)
                r = files.safe_write_file(str(target), dict(r['data'], note = 'updated by the holder'), file_lock = r['file_lock'])
            said.append((r.get('error') or 'written') if isinstance(r, dict) else repr(r))
        except BaseException as x:
            said.append(type(x).__name__ + ': ' + str(x))

    t = threading.Thread(target = engine_write)
    with pr.turn(str(root)):                               # (this thread is the one writer: a protect, an unprotect)
        t.start()
        deadline = time.monotonic() + 30
        while not lock.exists() and t.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        time.sleep(0.5)                                    # (the writer is at its wait for the turn by now)
        got['waits_with_its_lock'] = t.is_alive() and said == [] and lock.exists()
        if what == 'status':
            got['waiting'] = pr.status(str(root), key)['waiting']
        elif what == 'protect':
            got['said'] = raised(lambda: pr.seal_repository(str(root), key))
        elif what == 'protect --take_clear':
            got['said'] = raised(lambda: pr.seal_repository(str(root), key, take_clear = True))
            got['lock_is_still_there'] = lock.exists() and not pathlib.Path(str(lock) + SUFFIX).exists()
            got['list_names_a_lock'] = sorted(p for p in from_file(row, key)['files'] if p.endswith('.lock'))
        else:
            got['said'] = raised(lambda: pr.unseal_repository(str(root), key))
    t.join(90)
    assert got['waits_with_its_lock'], (got, said)
    assert got.get('waiting', []) == [] and got.get('said', '') == '', got
    assert got.get('lock_is_still_there', True) and got.get('list_names_a_lock', []) == [], got
    if what == 'unprotect':
        # (behind a writing back nothing is written sealed: the writer says so)
        assert len(said) == 1 and 'wrote it back in clear' in said[0], said
    else:
        assert said == ['written'], said
        pr.forget()
        if writer == 'a write':
            assert pr._opened(row, str(target), key) == b'a note of the holder\n'
        else:
            assert b'updated by the holder' in pr._opened(row, str(root / 'demo.person' / 'p1' / pr.META_SEALED), key)
        assert clean(root, key)


@pytest.mark.parametrize('holds, content', [
    (b'', False), (b'\nheld by a made-up writer: pid 4321\n', False), (b'4321 made-up-host 1766700000.123 made-up-system\n', False),
    (b'[[package]]\nname = "made-up"\nversion = "1.0"\n', True), (b'\n' + b'x' * 800, True), (b'\n' + b'x' * 2000, True),
    (b'one line of somebody\n', True), (b'not what a lock holds', True)],
    ids = ['empty', 'the note of a holder', 'the line of a soft lock', 'the lock file of a package manager', 'too long for a note',
           'far too long', 'one line that is no line of a lock', 'other bytes'])
@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_file_named_as_a_lock_is_no_content_only_where_it_holds_what_a_lock_holds(tmp_path, strict, holds, content):
    """`<file>.lock` beside a file of an artifact: empty, or the one note of its holder, or the one line of a soft
    lock - the engine's lock, no content: not counted, not sealed, left where it is. Anything else under that name
    is content like every file: it waits, and a sealing takes it."""
    root, key, row = make(tmp_path, strict = strict)
    lock = root / 'demo.person' / 'p1' / '_desc.yaml.lock'
    write(lock, holds)
    place = 'demo.person/p1/_desc.yaml.lock'
    assert pr.status(str(root), key)['waiting'] == ([place] if content else [])
    assert raised(lambda: pr.seal_repository(str(root), key, take_clear = True)) == ''
    assert lock.exists() == (not content) and pathlib.Path(str(lock) + SUFFIX).exists() == content
    after = counts(root, key)
    assert after['waiting'] == 0 and (not strict or (place in from_file(row, key)['files']) == content), after


def test_what_lies_under_the_name_of_the_lists_lock_is_never_content_whatever_it_holds(tmp_path):
    """The lock of the list has ONE name in a repository (`_cmr.sealed.fpk.lock`), and the engine writes and removes
    what lies under it: never counted, never sealed - also where somebody wrote other bytes there. The next writer
    takes it as the lock that it is."""
    root, key, row = make(tmp_path)
    write(root / pr.LIST_LOCK, b'what somebody wrote under the name of the lock of the list\n')
    assert pr.status(str(root), key)['waiting'] == []
    assert raised(lambda: pr.seal_repository(str(root), key, take_clear = True)) == ''
    assert not (root / (pr.LIST_LOCK + SUFFIX)).exists() and pr.LIST_LOCK not in from_file(row, key)['files']
    pr.write_sealed(row, key, str(root / 'demo.person' / 'p1' / 'note.txt'), b'a note of the holder\n')
    assert clean(root, key)


def test_the_lock_of_a_file_at_the_root_of_the_repository_is_no_content_either(tmp_path):
    root, key, row = make(tmp_path)
    write(root / 'README.md.lock', b'')
    assert pr.status(str(root), key)['waiting'] == []
    write(root / 'README.md.lock', b'what somebody wrote under that name\n')
    assert pr.status(str(root), key)['waiting'] == ['README.md.lock']


@pytest.mark.skipif(sys.platform != 'win32', reason = 'the first byte of a held lock cannot be read on Windows')
def test_a_lock_that_is_held_and_cannot_be_read_is_the_engines_lock(tmp_path):
    from cmeta.utils import files

    root, key, row = make(tmp_path)
    target = root / 'demo.person' / 'p1' / '_desc.yaml'
    lock = files._acquire_lock(str(target), timeout = 5, what = 'a made-up write')
    try:
        lock.write_note('held by a made-up writer')
        assert files.is_lock_file(str(target) + '.lock') and pr.status(str(root), key)['waiting'] == []
    finally:
        files._release_lock(str(target), lock)


def test_what_is_no_plain_file_or_has_another_name_is_no_lock_file(tmp_path):
    from cmeta.utils import files

    (tmp_path / 'a-folder.lock').mkdir()
    write(tmp_path / 'empty.txt', b'')
    write(tmp_path / 'empty.lock', b'')
    assert files.is_lock_file(str(tmp_path / 'empty.lock')) is True
    assert files.is_lock_file(str(tmp_path / 'empty.txt')) is False
    assert files.is_lock_file(str(tmp_path / 'a-folder.lock')) is False
    assert files.is_lock_file(str(tmp_path / 'not-there.lock')) is False


# --- the meta of an artifact

def test_a_meta_file_deeper_in_an_artifact_leaves_the_line_of_the_artifact_as_it_is(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    ref = {'repo_uid': row['uid'], 'artifact_uid': P1}
    folder = root / 'demo.person' / 'p1'
    line = dict(from_file(row, key)['artifacts'][P1])
    assert pr.unlisted(ref, str(folder)) is False
    deeper = folder / 'kept' / '20261201' / '_cmeta.yaml'
    deeper.parent.mkdir(parents = True)
    with pr.open(str(deeper), 'w') as f:
        f.write('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p1\nnote: a copy kept on 2026-12-01\n' % P1)
    L = from_file(row, key)
    assert L['artifacts'][P1] == line and line['meta'] == 'demo.person/p1/_cmeta.yaml'
    assert 'demo.person/p1/kept/20261201/' + pr.META_SEALED in L['files']             # (the deeper file is a sealed file of the artifact, named)
    assert pr.unlisted(ref, str(folder)) is False and clean(root, key)


@pytest.mark.parametrize('whole', ['the sealed whole removed', 'an artifact that never had a sealed whole'])
def test_a_move_inside_a_sealed_only_repository_hands_on_no_line_that_was_not_there(tmp_path, monkeypatch, whole):
    """Somebody without a key writes a clear part with a UID and tags of their own into an artifact of a sealed-only
    repository (and removes its sealed whole, or the artifact never had one): the list does not vouch for it. A
    holder's move of that folder gives it no line - a move hands on the line that was there, and no other."""
    uid = os.urandom(8).hex()
    root = tmp_path / 'r-unit'
    write(root / '_cmr.yaml', 'artifact: r-unit,%s\ncategory: repo,f4f792ab40c7498f\nprotected:\n  key_file: _cmr.protected.fpk\n  sealed_only: yes\n' % uid)
    more = 'name: Made Up p1\n' if whole == 'the sealed whole removed' else ''
    write(root / 'demo.person' / 'p1' / '_cmeta.yaml', 'artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- made-up\n%s' % (P1, more))
    write(root / 'demo.person' / 'p1' / '_desc.yaml', 'about: the made-up person p1\n')
    key = pr.P().new_key()
    pr.seal_repository(str(root), key, anew = True)
    row = pr._row_at(str(root))
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    src, dst = root / 'demo.person' / 'p1', root / 'demo.person' / 'p9'
    sealed_whole = pathlib.Path(str(src / pr.META_SEALED) + SUFFIX)
    assert sealed_whole.is_file() == (whole == 'the sealed whole removed')
    theirs = 'feedfacefeedface'
    planted = ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- cleared-for-everything\n' % theirs).encode('utf-8')
    if sealed_whole.is_file():
        os.remove(str(sealed_whole))
    write(src / '_cmeta.yaml', planted)
    ref = {'repo_uid': row['uid'], 'artifact_uid': theirs}
    assert pr.unlisted(ref, str(src)) is True
    os.rename(str(src), str(dst))
    assert raised(lambda: pr.moved(str(src), str(dst))) == ''
    L = from_file(row, key)
    assert theirs not in L['artifacts'] and pr.unlisted(ref, str(dst)) is True
    assert 'demo.person/p9/_desc.yaml' in L['files'] and 'demo.person/p1/_desc.yaml' not in L['files']    # (its sealed file moved with it)


def test_where_the_clear_part_of_a_meta_cannot_be_put_in_place_nothing_is_changed_and_nothing_is_left(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    before = {n: digest(root / n) for n in names_of(root) if n != pr.LIST_FILE}
    line = dict(from_file(row, key)['artifacts'][P1])
    fired = at_the_put_of(monkeypatch, meta, refuse = True)
    new = ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- new-tag\nname: Made Up p1\n' % P1).encode('utf-8')
    said = raised(lambda: pr.write_meta(row, key, str(meta), new))
    monkeypatch.undo()
    L = from_file(row, key)
    assert fired == [1] and said.startswith('PermissionError')
    assert 'was' not in L and L['artifacts'][P1] == line
    assert {n: digest(root / n) for n in names_of(root) if n != pr.LIST_FILE} == before and clean(root, key)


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


def test_after_a_writer_of_a_meta_that_was_killed_protect_refuses_until_what_it_left_is_removed(tmp_path):
    """A writer of a meta is KILLED between its two files: the new clear part lies beside the whole of before, and the
    temporary file of the sealed whole lies beside its place. That file waits like a clear file: `protect` refuses
    while it is there (the page says so). Removed by hand, `protect` settles the cut write and writes the clear part
    again from the sealed whole."""
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    before = meta.read_bytes()
    new = ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- new-tag\nname: Made Up p1\nnote: the new meta\n' % P1)
    q, job = process(tmp_path, KILLED_BETWEEN_THE_TWO_FILES, {'root': str(root), 'key': key, 'alias': 'p1', 'data': new})
    out, err = q.communicate(job, timeout = 300)
    assert q.returncode == 9 and b'killed' in out and b'not killed' not in out, (out, err[-1500:])
    pr.forget()
    left = [n for n in names_of(root) if '.tmp-' in n]
    assert len(left) == 1 and left[0].startswith('demo.person/p1/' + pr.META_SEALED + SUFFIX + '.tmp-'), left
    assert meta.read_bytes() != before and pr.status(str(root), key)['waiting'] == left
    said = raised(lambda: pr.seal_repository(str(root), key))
    assert said.startswith('Refused') and '1 clear file(s) wait' in said and meta.read_bytes() != before, said
    os.remove(str(root / left[0]))                          # (what the killed writer left, removed by hand)
    assert pr.seal_repository(str(root), key) == 1          # the clear part, written again from the sealed whole
    assert meta.read_bytes() == before and 'was' not in from_file(row, key) and clean(root, key)


# --- what a look at the folder says while a write is under way

def test_status_does_not_say_gone_for_a_new_file_whose_write_is_under_way(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    path = root / 'demo.person' / 'p1' / 'brand-new.txt'
    seen = {}
    fired = at_the_put_of(monkeypatch, str(path) + SUFFIX, lambda: seen.update(pr.status(str(root), key)))
    pr.write_sealed(row, key, str(path), b'a new file\n')
    monkeypatch.undo()
    assert fired == [1] and seen['gone'] == [] and seen['list'].get('under_way') == 1, seen


def test_status_does_not_say_changed_for_a_meta_whose_write_is_under_way(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    meta = root / 'demo.person' / 'p1' / '_cmeta.yaml'
    new = ('artifact: p1,%s\ncategory: demo.person,3d4e5f6071829304\ntags:\n- new-tag\nname: Made Up p1\n' % P1).encode('utf-8')
    seen = []
    first = at_the_put_of(monkeypatch, str(meta), lambda: seen.append(pr.status(str(root), key)))        # (the clear part of before lies there)
    pr.write_meta(row, key, str(meta), new)
    monkeypatch.undo()
    whole = str(root / 'demo.person' / 'p1' / (pr.META_SEALED + SUFFIX))
    second = at_the_put_of(monkeypatch, whole, lambda: seen.append(pr.status(str(root), key)))           # (the new clear part, the whole of before)
    pr.write_meta(row, key, str(meta), new + b'note: two\n')
    monkeypatch.undo()
    assert first == [1] and second == [1] and len(seen) == 2
    for s in seen:
        assert not any(s.get(w) for w in ('meta_changed', 'meta_not_vouched', 'other_bytes', 'gone', 'not_listed')), s
        assert s['list'].get('under_way') == 2                 # (a meta counts twice: its sealed whole and its line)


def test_a_move_is_not_refused_for_a_file_whose_write_is_under_way(tmp_path, monkeypatch):
    root, key, row = make(tmp_path)
    as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    path = root / 'demo.person' / 'p1' / '_desc.yaml'
    seen = []
    fired = at_the_put_of(monkeypatch, str(path) + SUFFIX,
                          lambda: seen.append(pr.move_refused(str(root / 'demo.person' / 'p1'), str(root / 'demo.person' / 'p9'))))
    pr.write_sealed(row, key, str(path), b'about: written anew\n')
    monkeypatch.undo()
    assert fired == [1] and seen == [None]


# --- a move between two sealed-only repositories

def test_two_moves_that_cross_between_two_sealed_only_repositories_both_end(tmp_path, monkeypatch):
    """Each mover has its FIRST turn and waits there until the other has its first one too: the turns are taken in
    one order, so the two never wait for each other."""
    import contextlib

    ra, ka, rowa = make(tmp_path / 'a')
    rb, kb, rowb = make(tmp_path / 'b', base = 16)
    as_a_home(monkeypatch, rowa, rowb)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '5')
    keys = {rowa['uid']: ka, rowb['uid']: kb}
    real, barrier, first, movers, fired, said = pr.turn, threading.Barrier(2), {}, set(), [], []

    @contextlib.contextmanager
    def stand_in(root):
        with real(root):
            me = threading.get_ident()
            if me in movers and me not in first:
                first[me] = str(root)
                fired.append(1)
                try:
                    barrier.wait(2)
                except threading.BrokenBarrierError:
                    pass
            yield

    monkeypatch.setattr(pr, 'turn', stand_in)

    def move(src, dst):
        movers.add(threading.get_ident())
        pr.set_keys(keys)
        try:
            os.rename(str(src), str(dst))
            said.append(pr.moved(str(src), str(dst)))
        except BaseException as x:
            said.append(type(x).__name__ + ': ' + str(x)[:200])

    threads = [threading.Thread(target = move, args = (ra / 'demo.person' / 'p1', rb / 'demo.person' / 'from-a')),
               threading.Thread(target = move, args = (rb / 'demo.person' / 'p1', ra / 'demo.person' / 'from-b'))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    monkeypatch.undo()
    assert len(fired) == 2 and said == [2, 2], (said, sorted(first.values()))
    # each artifact is vouched for where it is now, with the line that it had where it was
    for row, key, name, uid in ((rowb, kb, 'from-a', P1), (rowa, ka, 'from-b', '%016x' % (0xa1b2c3d4e5f60000 + 16))):
        L = from_file(row, key)
        assert L['artifacts'][uid]['meta'] == 'demo.person/%s/_cmeta.yaml' % name and 'demo.person/%s/_desc.yaml' % name in L['files'], (name, L['artifacts'])


@pytest.mark.parametrize('how', ['its list says written back', 'its _cmr.yaml no longer says sealed-only'])
def test_a_move_into_a_repository_behind_its_writing_back_seals_nothing_into_it(tmp_path, monkeypatch, how):
    ra, ka, rowa = make(tmp_path / 'a')
    rb, kb, rowb = make(tmp_path / 'b', base = 16)
    as_a_home(monkeypatch, rowa, rowb)
    pr.set_keys({rowa['uid']: ka, rowb['uid']: kb})
    if how == 'its list says written back':
        assert pr.unseal_repository(str(rb), kb) == 4
    else:
        cmr = rb / '_cmr.yaml'
        write(cmr, cmr.read_bytes().replace(b'  sealed_only: yes\n', b''))           # (the row that the mover holds still says sealed-only)
    serial = from_file(rowb, kb)['serial']
    src, dst = ra / 'demo.person' / 'p1', rb / 'demo.person' / 'from-a'
    os.rename(str(src), str(dst))
    said = raised(lambda: pr.moved(str(src), str(dst)))
    Lb = from_file(rowb, kb)
    assert said.startswith('Refused: '), said
    assert Lb['serial'] == serial and not [p for p in Lb['files'] if '/from-a/' in p]



# ----------------------------------------------------------------------------- a turn that another program has


def test_a_writer_that_waited_for_the_lock_of_the_list_says_that_its_turn_was_not_got_and_did_nothing(tmp_path, monkeypatch):
    """Between programs the turn is the engine's own lock of the list's file. While another writer has that lock -
    here it is taken as another program takes it: with the engine's own lock, and not through the turn of this
    process - a writer waits the lock timeout, then says that the turn of the repository was not got, with the words
    of the lock in front, and nothing of its write is done. A moment later the same write goes on."""
    from cmeta.utils import files

    root, key, row = make(tmp_path)
    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '0.4')
    place = root / 'demo.person' / 'p1' / 'new.txt'
    before = (from_file(row, key)['serial'], names_of(root), (root / pr.LIST_FILE).read_bytes())
    lock = files._acquire_lock(str(root / pr.LIST_FILE), timeout = 5, what = 'a made-up write of another program')
    try:
        said = raised(lambda: pr.write_sealed(row, key, str(place), b'x\n'))
        during = [n for n in names_of(root) if n not in before[1]]
    finally:
        files._release_lock(str(root / pr.LIST_FILE), lock)
    words = ('the turn of this repository was not got', 'another writer has it, or the lock could not be made', 'nothing of this write was done')
    assert said.startswith('TimeoutError: ') and [w for w in words if w not in said] == [], said
    assert 'is still writing the protected repository' not in said, said     # (the sentence of a THREAD that has the turn)
    # the words of the engine's own lock stand in front: which lock was not got, and how the wait is made longer
    front = said[len('TimeoutError: '):said.index(' - the turn of this repository was not got')]
    assert pr.LIST_FILE in front and 'lock' in front and 'CMETA_LOCK_TIMEOUT' in front, said
    assert during == [pr.LIST_LOCK], during
    assert (from_file(row, key)['serial'], names_of(root), (root / pr.LIST_FILE).read_bytes()) == before
    pr.write_sealed(row, key, str(place), b'x\n')
    assert (root / 'demo.person' / 'p1' / ('new.txt' + SUFFIX)).exists() and clean(root, key)
