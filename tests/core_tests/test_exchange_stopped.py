"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

`cx repo exchange` that does not come to its end: killed at any call that changes the disk, a drive that is full, a file that
another program holds open. Nothing that lay in one of the two copies is gone - it lies in a copy or in the keep -, every
version is read by the engine after the same command ran again, and the report names what did not move.

    python -m pytest test_exchange_stopped.py -q -p no:cacheprovider
"""

import errno
import os
import shutil
import sys

import pytest

from cmeta import exchange as ex
from cmeta import protected as pr
from exchange_copies import Copies, SealedCopies, DAY, DESC, facts, files, left, moved, stopped

FULL = OSError(errno.ENOSPC, 'No space left on device')
sodium = pytest.mark.skipif(not pr.sodium_ok(), reason = 'no libsodium on this Python')
windows = pytest.mark.skipif(sys.platform != 'win32', reason = 'a file that somebody has open is replaced on this system')


def everywhere(c):
    """Every text that lies in a copy or in the keep. (Not the sealed list: it is written anew with every sealed file.)"""
    return set(c.kept()) | {b for n in c.root for p, b in files(c.root[n]).items() if p != pr.LIST_FILE}


def story(c):
    """Something of every kind: an edit on each side, a day that both changed, a day that one changed, a removal, a new artifact with a
    file of code."""
    c.x('a', 'b')
    c.w('a', 'report/p1/gone.md', 'gone\n')
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\n')
    c.w('b', 'report/p2/_desc.yaml', 'about: b\n')
    c.w('a', DAY, facts(size = 1, a = 1))
    c.w('b', DAY, facts(size = 2, b = 1))
    c.w('a', 'report/p2/ck/20260301/facts.yaml', facts(size = 3))
    c.w('b', 'report/p3/_cmeta.yaml', 'artifact: p3,3333333333333333\ncategory: report,bfc4321ed14f4ac5\nname: third\n')
    c.w('b', 'report/p3/notes.md', 'x\n')
    c.rm('b', 'report/p1/gone.md')


def ended(c, key, said):
    """After the same command ran again: both copies hold everything, read alike, and a further run has nothing to do."""
    r = c.x('a', 'b', take_removals = True, **key)
    assert r['failed'] == [] and r['stopped'] is None and r['left'] == [], (said, r['left'], r['failed'])
    for n in 'ab':
        assert c.r(n, DESC) == 'about: a\n' and c.r(n, 'report/p2/_desc.yaml') == 'about: b\n' and c.r(n, 'report/p3/notes.md') == 'x\n', (said, n)
        assert sorted([c.r(n, DAY), *c.beside(n).values()]) == [facts(size = 1, a = 1), facts(size = 2, b = 1)] and c.texts(n, 'p2') == {'20260301': facts(size = 3)}, (said, n)
        assert c.odd(n) == {} and not (c.root[n] / ex.STAGE).exists() and c.r(n, 'report/p1/gone.md') is None, (said, n)
    assert c.x('a', 'b', **key)['moved'] == [] and {p: b for p, b in files(c.root['a']).items() if p != pr.KEY_FILE} == {p: b for p, b in files(c.root['b']).items() if p != pr.KEY_FILE}, said
    before = {n: c.list_of(n).read_bytes() for n in 'ab'}
    c.x('a', 'b', **key)
    assert before == {n: c.list_of(n).read_bytes() for n in 'ab'}, said


class Again:
    """Two copies put back as they were, in the same folders (a list knows the folder that it is of)."""

    def __init__(self, c):
        self.c, self.saved = c, c.box / 'saved'
        for n in 'ab':
            shutil.copytree(c.root[n], self.saved / n)
        self.keep = set(c.kept())

    def back(self):
        for n in 'ab':
            for p in self.c.root[n].iterdir():
                shutil.rmtree(p) if p.is_dir() else p.unlink()
            shutil.copytree(self.saved / n, self.c.root[n], dirs_exist_ok = True)
        shutil.rmtree(self.c.keep(), ignore_errors = True)


EVERY = int(os.environ.get('EVERY_STOP', 3))            # (each third call, beginning with another one in each of the three ways; 1: every call)


def at_each_call(c, how, key, look = lambda said: None):
    """The story of `c`, stopped at each call in turn, and what the same command makes of it."""
    again, n, stops = Again(c), ('before', 'after', 'half').index(how) % EVERY, []
    while True:
        again.back()
        had = everywhere(c)
        cut, said = stopped(c, n, how, bool(key.get('key', True)), take_removals = True)
        said = '%d: %s' % (n, said)
        assert had <= everywhere(c), said
        look(said)
        ended(c, key, said)
        assert had <= everywhere(c), said
        stops.append(said)
        if not cut:
            break
        n += EVERY
    assert n > 40, stops


@pytest.mark.parametrize('how', ['before', 'after', 'half'])
def test_in_clear_stopped_at_any_call(tmp_path, how):
    c = Copies(tmp_path)
    story(c)
    at_each_call(c, how, {})


@sodium
@pytest.mark.parametrize('strict', [True, False], ids = ['only-sealed', 'protected'])
@pytest.mark.parametrize('how', ['before', 'after', 'half'])
def test_with_the_key_stopped_at_any_call(tmp_path, how, strict):
    c = SealedCopies(tmp_path, strict = strict)
    story(c)

    def reads(said):
        """Whatever was there reads: before its change, or after it."""
        for n in 'ab':
            assert c.r(n, DESC) in ('about: first\n', 'about: a\n') and c.r(n, 'report/p2/_desc.yaml') in ('about: first\n', 'about: b\n'), (said, n)
            own = facts(size = 1, a = 1) if n == 'a' else facts(size = 2, b = 1)
            assert own == c.r(n, DAY) or own in c.beside(n).values(), (said, n)

    at_each_call(c, how, {'key': True}, reads)


@sodium
@pytest.mark.parametrize('how', ['before', 'after', 'half'])
def test_a_sealed_only_repository_without_its_key_stopped_at_any_call(tmp_path, how):
    c = SealedCopies(tmp_path)
    c.x('a', 'b')
    c.w('a', 'report/p1/gone.md', 'gone\n')
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\n')
    c.w('a', DAY, facts(size = 1))
    c.w('a', 'report/p3/_cmeta.yaml', 'artifact: p3,3333333333333333\ncategory: report,bfc4321ed14f4ac5\nname: third\n')
    again, n = Again(c), ('before', 'after', 'half').index(how) % EVERY
    want = files(c.root['a'])
    while True:
        again.back()
        had = everywhere(c)
        cut, said = stopped(c, n, how, False)
        assert had <= everywhere(c) and files(c.root['a']) == want, (n, said)
        r = c.x('a', 'b', key = None)
        assert r['left'] == [] and r['failed'] == [] and files(c.root['b']) == want and c.odd('b') == {} and had <= everywhere(c), (n, said, r['left'])
        if not cut:
            break
        n += EVERY
    assert n > 25


# --- a drive that is full

def full_at(monkeypatch, where, nth):
    """The nth write of one kind finds no room."""
    n = [0]
    module, name = where
    real = getattr(module, name)

    def call(*x, **k):
        n[0] += 1
        if n[0] == nth:
            raise FULL
        return real(*x, **k)

    monkeypatch.setattr(module, name, call)
    return n


@pytest.mark.parametrize('nth', [1, 2, 4, 7])
def test_a_full_drive_says_what_came_and_what_did_not(tmp_path, monkeypatch, nth):
    c = Copies(tmp_path)
    story(c)
    had = everywhere(c)
    with monkeypatch.context() as m:
        full_at(m, (ex, '_copied'), nth)
        r = c.x('a', 'b', take_removals = True)
    assert len(r['failed']) == 1 and 'No space left' in r['failed'][0]['why'] and r['moved'] and had <= everywhere(c)
    for x in r['moved']:
        assert (x['path'] in files(c.root[x['to'] == 'there' and 'b' or 'a'])) == (x['kind'] != 'remove')
    ended(c, {}, nth)


@pytest.mark.parametrize('nth', [1, 2, 3, 4, 5, 6])
def test_a_drive_that_is_full_when_the_lists_are_written(tmp_path, monkeypatch, nth):
    c = Copies(tmp_path)
    story(c)
    had, before = everywhere(c), {n: files(c.root[n]) for n in 'ab'}
    with monkeypatch.context() as m:
        n = [0]
        real = ex.Entries.write

        def call(self):
            if self.lines:
                n[0] += 1
                if n[0] == nth:
                    raise FULL
            return real(self)

        m.setattr(ex.Entries, 'write', call)
        try:
            r = c.x('a', 'b', take_removals = True)
        except OSError:
            assert nth <= 2 and before == {n: files(c.root[n]) for n in 'ab'}         # (before anything moved: nothing did)
        else:
            assert nth > 2 and 'No space left' in r['stopped'] and r['moved'] and not (c.root['a'] / ex.STAGE).exists()
    assert had <= everywhere(c)
    ended(c, {}, nth)


@sodium
@pytest.mark.parametrize('nth', [1, 2, 3, 4])
def test_a_drive_that_is_full_when_a_sealed_list_is_written(tmp_path, monkeypatch, nth):
    c = SealedCopies(tmp_path)
    story(c)
    had = everywhere(c)
    with monkeypatch.context() as m:
        full_at(m, (ex, '_put_list'), nth)
        r = c.x('a', 'b', take_removals = True)
    if r['stopped']:
        told = [(x['path'], x['to']) for x in r['moved'] + r['failed'] + r['left']]
        assert 'No space left' in r['stopped'] and len(told) == len(set(told)) and (DESC + '.fpk', 'there') in told
    else:
        assert nth == 4                                 # (two before, and - both lists are equal at the end - one or two after)
    assert had <= everywhere(c)
    for n in 'ab':
        assert c.r(n, DESC) in ('about: first\n', 'about: a\n')
    ended(c, {'key': True}, nth)


# --- a file that another program holds open

@windows
def test_each_file_that_is_held_open_is_named_and_the_others_move(tmp_path):
    c = Copies(tmp_path, more = {'report/p1/files/%d.txt' % n: 'x\n' for n in range(4)})
    c.x('a', 'b')
    for n in range(4):
        c.w('b', 'report/p1/files/%d.txt' % n, 'y %d\n' % n)
    held = [open(c.root['a'] / 'report' / 'p1' / 'files' / ('%d.txt' % n), 'rb') for n in (0, 2, 3)]
    try:
        r = c.x('a', 'b')
    finally:
        for f in held:
            f.close()
    assert [x['path'] for x in r['failed']] == ['report/p1/files/%d.txt' % n for n in (0, 2, 3)] and all(x['why'] for x in r['failed'])
    assert moved(r) == [('here', 'newer', 'report/p1/files/1.txt')] and r['stopped'] is None
    assert len(c.x('a', 'b')['moved']) == 3 and files(c.root['a']) == files(c.root['b'])


@sodium
@windows
def test_a_sealed_only_copy_that_follows_stays_whole_where_a_file_is_held_open(tmp_path, monkeypatch):
    """Without the key the sealed list names one state: where one file of it cannot be replaced, none is - and all read as before."""
    c = SealedCopies(tmp_path)
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\n')
    c.w('a', DAY, facts(size = 1))
    c.w('a', 'report/p2/_desc.yaml', 'about: a\n')
    before, real, done = files(c.root['b']), ex._do, []
    with monkeypatch.context() as m, open(c.root['b'] / 'report' / 'p1' / '_desc.yaml.fpk', 'rb'):
        m.setattr(ex, '_do', lambda plan, s, keep: done.append(s.place) or real(plan, s, keep))
        r = c.x('a', 'b', key = None)
    assert done == [] and files(c.root['b']) == before and c.odd('b') == {} and r['moved'] == []
    assert [x['path'] for x in r['failed']] == [DESC + '.fpk'] and set(left(r, 'left')) == {pr.LIST_FILE, DAY + '.fpk', 'report/p2/_desc.yaml.fpk'}
    c.x('a', 'b', key = None)
    assert files(c.root['a']) == files(c.root['b']) and c.odd('b') == {}


@sodium
@pytest.mark.parametrize('nth', [1, 2, 3, 4])
def test_what_was_replaced_is_put_back_where_the_next_file_cannot_be(tmp_path, monkeypatch, nth):
    c = SealedCopies(tmp_path)
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\n')
    c.w('a', DAY, facts(size = 1))
    c.w('a', 'report/p2/_desc.yaml', 'about: a\n')
    before = files(c.root['b'])
    with monkeypatch.context() as m:
        full_at(m, (ex, '_do'), nth)
        r = c.x('a', 'b', key = None)
    assert files(c.root['b']) == before and c.odd('b') == {} and r['moved'] == [] and len(r['failed']) == 1
    c.x('a', 'b', key = None)
    assert files(c.root['a']) == files(c.root['b']) and c.odd('b') == {}


@sodium
def test_what_somebody_writes_while_the_files_are_made_ready_is_not_replaced(tmp_path, monkeypatch):
    c = SealedCopies(tmp_path)
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\n')
    c.w('a', DAY, facts(size = 1))
    lies, before, real = c.root['b'] / 'report' / 'p1' / '_desc.yaml.fpk', files(c.root['b']), ex._held

    def held(path):
        if os.path.samefile(path, lies):
            lies.write_bytes(b'written just now')
        return real(path)

    with monkeypatch.context() as m:
        m.setattr(ex, '_held', held)
        r = c.x('a', 'b', key = None)
    assert [x['why'] for x in r['failed']] == ['changed while the command ran'] and r['moved'] == []
    assert files(c.root['b']) == dict(before, **{'report/p1/_desc.yaml.fpk': b'written just now'})


def test_a_run_that_a_person_stops_says_so_and_loses_nothing(tmp_path, monkeypatch):
    c = Copies(tmp_path)
    story(c)
    had, real, n = everywhere(c), ex._do, [0]

    def do(*x):
        n[0] += 1
        if n[0] == 5:
            raise KeyboardInterrupt
        return real(*x)

    with monkeypatch.context() as m:
        m.setattr(ex, '_do', do)
        with pytest.raises(KeyboardInterrupt):
            c.x('a', 'b', take_removals = True)
    assert had <= everywhere(c) and not (c.root['a'] / ex.STAGE).exists()
    ended(c, {}, 'stopped by hand')
