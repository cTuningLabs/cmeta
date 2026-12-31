"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

`cx repo exchange` and a dated fact that was corrected: the older one never becomes the one that is read, in no copy. Where the
lists do not prove which of two versions of a dated file is newer, both are kept, on both sides: the reader says where they differ.

Copies of a repository in clear, as folders under pytest's temporary folder (exchange_copies.py).

    python -m pytest test_exchange_older_facts.py -q -p no:cacheprovider
"""

import os
import shutil

import pytest

from cmeta import exchange as ex
from exchange_copies import Copies, DAY, DESC, facts, files, left

OLD, NEW = facts(size = 96), facts(size = 100)


def four(tmp_path):
    c = Copies(tmp_path, 'abcd')
    for n in 'bcd':
        c.x('a', n)
    return c


def test_a_file_that_was_held_open_does_not_bring_the_old_fact_back(tmp_path, monkeypatch):
    """The run that brings the correction cannot replace the file; before it is repeated, that copy meets one that has the old fact too."""
    c = four(tmp_path)
    c.w('c', DAY, NEW)
    real = ex.pr._put

    def held(tmp, path):
        if str(path).replace(os.sep, '/').endswith('a/' + DAY):
            raise PermissionError(13, 'open in another program')
        return real(tmp, path)

    monkeypatch.setattr(ex.pr, '_put', held)
    assert [x['path'] for x in c.x('a', 'c')['failed']] == [DAY]
    monkeypatch.setattr(ex.pr, '_put', real)
    assert c.x('a', 'b')['moved'] == []
    for x in ('ac', 'cd', 'ab'):
        assert c.x(*x)['left'] == []
    assert [c.r(n, DAY) for n in 'abcd'] == [NEW] * 4


def test_four_copies_that_met_two_by_two_come_to_the_same(tmp_path):
    """A version that was corrected in a third copy meanwhile may be kept beside the file (one question more), but never at the path."""
    c = four(tmp_path)
    c.w('a', DAY, facts(size = 1))
    c.w('b', DAY, facts(size = 2))
    c.x('a', 'd')
    c.x('b', 'c')
    c.w('d', DAY, facts(size = 3))                      # (it corrects the one of a)
    c.w('c', DAY, facts(size = 4))                      # (and this one that of b)
    for x in ('ab', 'cd', 'ad', 'bc', 'ac', 'bd', 'ab', 'cd'):
        assert c.x(*x)['left'] == []
    assert len({str(files(c.root[n])) for n in 'abcd'}) == 1
    stand = {facts(size = 3), facts(size = 4)}
    assert c.r('a', DAY) in stand and stand <= {c.r('a', DAY), *c.beside('a').values()}


def test_the_first_exchange_of_two_copies_keeps_both(tmp_path):
    """Two copies that somebody carried by hand for a while: one went on, the other did not. No list says so - the time at which each
    file was written does, and it is a guess."""
    c = Copies(tmp_path)
    c.w('a', DAY, NEW)
    c.written('b', DAY, 1780000000)
    r = c.x('a', 'b')
    assert r['first'] and [x['stays'] for x in r['both']] == ['here'] and r['left'] == []
    assert c.r('a', DAY) == c.r('b', DAY) == NEW and list(c.beside('a').values()) == list(c.beside('b').values()) == [OLD]


@pytest.mark.parametrize('how', ['lost', 'older', 'folder put back'])
def test_a_list_that_is_lost_or_older_keeps_both(tmp_path, how):
    c = Copies(tmp_path)
    c.written('b', DAY, 1780000000)
    c.x('a', 'b')
    if how == 'folder put back':
        shutil.copytree(c.root['b'], tmp_path / 'backup')
        c.w('a', DAY, NEW)
        c.x('a', 'b')
        for p in c.root['b'].iterdir():                 # (the backup is written back INTO the folder: the same place)
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        shutil.copytree(tmp_path / 'backup', c.root['b'], dirs_exist_ok = True)
    else:
        before = c.list_of('b').read_bytes()
        c.w('a', 'report/p2/_desc.yaml', 'about: second\n')
        c.x('a', 'b')
        c.w('a', DAY, NEW)
        c.list_of('b').unlink() if how == 'lost' else c.list_of('b').write_bytes(before)
    c.x('a', 'b')
    for n in 'ab':
        assert c.r(n, DAY) == NEW and list(c.beside(n).values()) == [OLD]
    assert c.x('a', 'b')['moved'] == []


def test_a_list_that_was_lost_in_a_third_copy_does_not_choose(tmp_path):
    c = Copies(tmp_path, 'abc')
    c.x('a', 'b')
    c.x('b', 'c')
    c.list_of('c').unlink()
    c.x('b', 'c')
    c.w('a', DAY, NEW)
    r = c.x('a', 'b')
    assert r['left'] == [] and c.r('a', DAY) == c.r('b', DAY) == NEW


def test_what_is_written_beside_an_older_list_stays_a_conflict(tmp_path):
    """The list of b is put back to one of before, and so is a file - to a text that a never had. It looks like an edit, now and at
    the runs after it."""
    c = Copies(tmp_path)
    c.x('a', 'b')
    before = c.list_of('b').read_bytes()
    c.w('a', DESC, 'about: second\n')
    c.w('a', DAY, NEW)
    c.x('a', 'b')
    c.list_of('b').write_bytes(before)
    c.w('b', 'report/p2/_desc.yaml', 'about: of nobody knows when\n')
    for _ in range(3):
        r = c.x('a', 'b')
        assert r['moved'] == [] and left(r) == [('report/p2/_desc.yaml', 'conflict')]
    assert c.r('a', DAY) == c.r('b', DAY) == NEW


@pytest.mark.parametrize('nth', [1, 2])
def test_a_run_that_was_stopped_between_the_two_marks_is_no_lost_list(tmp_path, monkeypatch, nth):
    """One list has the mark of the run, the other drive was full (or pulled out) before its own: the next run knows that run by its
    beginning, which lies in both."""
    c = Copies(tmp_path)
    c.x('a', 'b')
    c.w('a', DESC, 'about: second\n')
    real, n = ex.Entries.write, [0]

    def write(self):
        n[0] += any('mark' in d for d in self.lines)
        if n[0] == nth and any('mark' in d for d in self.lines):
            raise OSError(28, 'No space left on device')
        return real(self)

    monkeypatch.setattr(ex.Entries, 'write', write)
    assert c.x('a', 'b')['stopped']
    monkeypatch.setattr(ex.Entries, 'write', real)
    c.w('a', DAY, NEW)
    c.w('b', DESC, 'about: third\n')
    r = c.x('a', 'b')
    assert r['left'] == [] and r['notes'] == [] and c.r('b', DAY) == NEW and c.r('a', DESC) == 'about: third\n'


def test_a_record_that_was_taken_out_does_not_come_back(tmp_path):
    c = Copies(tmp_path)
    for n in 'ab':
        c.w(n, DAY, facts(size = 1, wrong = 2))
    c.x('a', 'b')
    c.w('a', DAY, facts(size = 1))
    c.w('b', DAY, facts(size = 1, wrong = 2, more = 3))
    assert c.x('a', 'b')['left'] == [] and len(c.beside('a')) == 1
    c.w('a', DAY, facts(size = 1, more = 3))            # a person settles it, and takes the version beside it out
    for name in c.beside('a'):
        c.rm('a', 'report/p1/ck/20260301/' + name)
    for x in ('ab', 'ba'):
        assert left(c.x(*x, take_removals = True)) == [] and c.now('a') == c.now('b') == {'size': 1, 'more': 3}
