"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

`cx repo exchange`: which of two versions of a file follows the other one. A version is replaced only where the lists of
the copies prove that the other one came after it; where they do not - a list that was lost, put back or carried by another
program, an old file that was put back, a file that a pulled drive left empty - it is a conflict, and nothing moves.

Copies of a repository in clear, as folders under pytest's temporary folder (exchange_copies.py).

    python -m pytest test_exchange_which_follows.py -q -p no:cacheprovider
"""

import hashlib
import json
import os
import random
import shutil

import pytest

from cmeta import exchange as ex
from cmeta import protected as pr
from exchange_copies import Copies, DAY, DESC, facts, files, left, moved, stopped, write


@pytest.fixture()
def two(tmp_path):
    """Two copies that exchanged while they were the same."""
    c = Copies(tmp_path)
    assert c.x('a', 'b')['moved'] == []
    return c


@pytest.fixture()
def three(tmp_path):
    c = Copies(tmp_path, 'abc')
    for x in ('ab', 'bc', 'ac'):
        c.x(*x)
    return c


# --- three copies

def test_an_edit_goes_round_three_copies_in_any_order(three):
    for n, order in enumerate((('ab', 'bc', 'ac'), ('ac', 'cb', 'ab'), ('ca', 'ab', 'bc'))):
        writer = order[0][0]
        three.w(writer, DESC, 'about: edit %d\n' % n)
        for x in order:
            r = three.x(*x)
            assert r['left'] == [] and r['failed'] == []
        assert [three.r(x, DESC) for x in 'abc'] == ['about: edit %d\n' % n] * 3


def test_a_value_that_was_set_back_is_not_undone_by_a_third_copy(three):
    three.w('a', DESC, 'about: closed\n')
    assert moved(three.x('a', 'b')) == [('there', 'newer', DESC)]
    three.w('b', DESC, 'about: first\n')                # the newest word: the text of before, on purpose
    three.x('b', 'c')                                   # (c still has the first text: nothing moves)
    for x in ('ac', 'bc', 'ab', 'bc'):
        three.x(*x)
    assert three.r('b', DESC) == three.r('c', DESC) == 'about: first\n'


def test_a_file_that_was_put_back_is_not_removed_by_a_third_copy(three):
    F = 'report/p1/notes.md'
    three.w('a', F, 'x\n')
    for x in ('ab', 'bc', 'ac'):
        three.x(*x)
    three.rm('a', F)
    three.x('a', 'b', take_removals = True)
    three.w('b', F, 'x\n')
    for x in ('bc', 'ac', 'bc', 'ab'):
        three.x(*x, take_removals = True)
    assert three.r('b', F) == three.r('c', F) == 'x\n'


def test_a_copy_that_met_only_one_of_two_is_known_to_the_other(tmp_path):
    """One and two never met: a third copy carries between them. What all three held from the start is one version for all."""
    c = Copies(tmp_path, 'abc')
    c.x('c', 'a')
    c.x('c', 'b')
    c.w('a', DESC, 'about: by a\n')
    c.x('c', 'a')
    r = c.x('c', 'b')
    assert moved(r) == [('there', 'newer', DESC)] and c.r('b', DESC) == 'about: by a\n'
    c.w('b', DESC, 'about: by b\n')
    assert moved(c.x('a', 'b')) == [('here', 'newer', DESC)]


@pytest.mark.parametrize('seed', range(int(os.environ.get('SEEDS', 10))))
def test_a_version_goes_only_where_the_next_one_followed_it(tmp_path, seed):
    """Three copies, writers, removals, runs of every kind, lists that are lost, carried or put back. What a run replaces or removes
    lies in the keep, and the one who wrote the version that came - or who removed the file - had it before him."""
    rnd = random.Random(700 + seed)
    c = Copies(tmp_path, 'abc')
    places = [DESC, 'report/p2/_desc.yaml', DAY, 'report/p1/ck/20260302/facts.yaml', 'report/p1/notes.md']
    had, removed, old, runs = {}, set(), {}, 0         # {a text: what its writer had before him}
    went = {}                                           # {(a copy, a path): what lay there and was removed}

    def beside(lie, place):
        folder, _, name = place.rpartition('/')
        return [text for p, text in lie.items() if p.startswith(folder + '/') and (pr.version_of(p.rpartition('/')[2]) or ('',))[0] == name]

    def followed(text):
        found, todo = {text}, [text]
        while todo:
            more = had.get(todo.pop(), set()) - found
            found |= more
            todo += more
        return found

    for step in range(45):
        n, what, place = rnd.choice('abc'), rnd.random(), rnd.choice(places)
        lie = files(c.root[n])
        if what < 0.45:
            text = (facts(size = step, **{'by_' + n: step}) if 'facts' in place else 'about: %s %d\n' % (n, step)).encode()
            had[text] = ({lie[place]} if place in lie else set()) | went.get((n, place), set())
            c.w(n, place, text)
        elif what < 0.5 and place in lie:
            removed |= followed(lie[place])
            went.setdefault((n, place), set()).update(followed(lie[place]))
            c.rm(n, place)
        elif what < 0.55:
            c.list_of(n).unlink(missing_ok = True)
        elif what < 0.58 and n in old:
            c.list_of(n).write_bytes(old[n])
        elif what < 0.62:
            other = rnd.choice([x for x in 'abc' if x != n])
            if c.list_of(other).exists():
                shutil.copy2(c.list_of(other), c.list_of(n))
        else:
            other = rnd.choice([x for x in 'abc' if x != n])
            before = {x: files(c.root[x]) for x in (n, other)}
            for x in (n, other):
                if c.list_of(x).exists() and rnd.random() < 0.3:
                    old[x] = c.list_of(x).read_bytes()
            r = c.x(n, other, **rnd.choice([{}, {}, {}, {'take_removals': True}, {'bring_back': True}, {'one_way': 'here'}, {'only': ['report/p1']}]))
            runs += 1
            assert r['failed'] == [] and r['stopped'] is None
            kept = set(c.kept())
            for x in (n, other):
                after = files(c.root[x])
                for p, text in before[x].items():
                    if after.get(p) == text:
                        continue
                    assert text in kept, (step, p)
                    if p.endswith('/_versions.yaml'):   # (the exchange's own, made anew from what the lists know)
                        continue
                    if p in after:
                        # (or it lies beside that version now: nobody can say of a dated file which of the two is newer)
                        assert text in followed(after[p]) or text in beside(after, p), (step, x, p, text, after[p])
                    else:
                        assert text in removed, (step, x, p, text)
                        went.setdefault((x, p), set()).update(followed(text))
                assert not [q for q in r['left'] if q['kind'] == 'conflict' and '/ck/' in q['path']], (step, r['left'])
    assert runs > 5


# --- a list that is not the one that it should be

def test_a_lost_list_makes_a_conflict_of_what_differs(two):
    two.w('a', DESC, 'about: closed\n')
    two.x('a', 'b')
    two.w('a', DESC, 'about: first\n')                  # the newest word, and no run saw it yet
    two.list_of('a').unlink()
    for _ in range(3):
        r = two.x('a', 'b')
        assert r['moved'] == [] and left(r, 'conflict') == [DESC]
    assert 'does not know the last exchange' not in ''.join(r['notes'])       # (said once: the runs after it have a list again)
    two.w('a', DESC, 'about: closed\n')                 # settled by a person
    assert two.x('a', 'b')['left'] == []
    two.w('b', DESC, 'about: more\n')
    assert moved(two.x('a', 'b')) == [('here', 'newer', DESC)]


def test_an_older_list_that_was_put_back_is_noticed(two):
    old = two.list_of('b').read_bytes()
    for n in range(3):
        two.w('a', DESC, 'about: %d\n' % n)
        two.x('a', 'b')
    two.w('b', DESC, 'about: first\n')                  # set back on purpose, after the last exchange - and then the list of before
    two.list_of('b').write_bytes(old)
    r = two.x('a', 'b')
    assert r['moved'] == [] and left(r, 'conflict') == [DESC] and 'does not know the last exchange' in r['notes'][0]
    assert left(two.x('b', 'a'), 'conflict') == [DESC]


def test_a_list_that_another_program_carried_proves_nothing(two):
    """A sync program that takes what is newer: the list went along, the file that was newer there stayed."""
    two.w('a', DESC, 'about: by a\n')
    ex.entries(str(two.root['a']))
    two.w('b', DESC, 'about: by b\n')
    shutil.copy2(two.list_of('a'), two.list_of('b'))
    r = two.x('a', 'b')
    assert r['moved'] == [] and left(r, 'conflict') == [DESC] and 'came there with a copy of the folder' in r['notes'][0]
    assert (two.r('a', DESC), two.r('b', DESC)) == ('about: by a\n', 'about: by b\n')


def test_a_first_copy_that_was_stopped_half_way_removes_nothing(tmp_path):
    c = Copies(tmp_path, more = {'report/p1/files/%02d.md' % n: '%d\n' % n for n in range(20)})
    ex.entries(str(c.root['a']))
    shutil.rmtree(c.root['b'])
    shutil.copytree(c.root['a'], c.root['b'])           # (the list comes first: its name begins with a dot)
    for n in range(8, 20):
        c.rm('b', 'report/p1/files/%02d.md' % n)
    before = files(c.root['a'])
    r = c.x('a', 'b', take_removals = True)
    assert files(c.root['a']) == files(c.root['b']) == before
    assert [x['kind'] for x in r['moved']] == ['new'] * 12 and r['left'] == []


def test_a_folder_that_was_renamed_keeps_its_list(two):
    two.root['b'].rename(two.box / 'renamed')
    two.root['b'] = two.box / 'renamed'
    two.w('b', DESC, 'about: by b\n')
    two.rm('b', 'report/p2/_desc.yaml')
    r = two.x('a', 'b')
    # (a system that does not tell when a folder was made cannot tell it from a copy: that is a conflict once)
    known = 'born' in two.list_of('b').read_text(encoding = 'utf-8') and ex._place_of(str(two.root['b']))['born']
    assert moved(r) == ([('here', 'newer', DESC)] if known else [('there', 'new', 'report/p2/_desc.yaml')])


def test_a_list_cut_at_any_line_never_replaces_a_new_edit(two):
    for n, who in enumerate('aba'):
        two.w(who, DESC, 'about: %d\n' % n)
        if n < 2:
            two.x('a', 'b')
    raw = two.list_of('a').read_bytes()
    saved = {n: two.box / ('saved-' + n) for n in 'ab'}
    for n in 'ab':
        shutil.copytree(two.root[n], saved[n])
    ends = [i + 1 for i, c in enumerate(raw) if c == 10]
    for cut in [0] + ends + [i + 17 for i in ends if i + 17 < len(raw)]:
        for n in 'ab':
            shutil.rmtree(two.root[n])
            shutil.copytree(saved[n], two.root[n])
        two.list_of('a').write_bytes(raw[:cut])
        two.x('a', 'b')
        assert two.r('a', DESC) == 'about: 2\n', cut


def test_lines_that_say_nonsense_are_counted_and_never_believed(two):
    two.w('b', DESC, 'about: by b\n')
    with open(two.list_of('a'), 'ab') as f:
        for line in (b'\x00\x00', b'[]', b'{"path": 5}', b'{"path": "report/p1/_desc.yaml", "sha256": "zz"}', b'{"path": "report/p1/_desc.yaml", "knows": {"x": 7}}',
                     b'{"path": "report/p1/_desc.yaml", "knows": "x"}', b'{"mark": 5}', b'{"place": 7}'):
            f.write(line + b'\n')
    r = two.x('a', 'b')
    assert r['odd_lines']['here'] == 8 and moved(r) == [('here', 'newer', DESC)]


# --- a file that is not what a person wrote

def test_old_files_that_were_put_back_do_not_go_over_newer_ones(two):
    before = two.r('b', DESC)
    two.w('a', DESC, 'about: closed\n')
    two.x('a', 'b')
    two.w('b', DESC, before)                            # (a backup without the names that begin with a dot)
    r = two.x('a', 'b')
    assert r['moved'] == [] and left(r, 'conflict') == [DESC] and 'put back' in r['left'][0]['why']


LONG = 'about: a description with some words\nstate: open\nmore: words that are at the end\n'


@pytest.mark.parametrize('place', [DESC, DAY, 'report/p1/notes.md'])
@pytest.mark.parametrize('what, why', [(b'', 'empty'), (b'\0' * 80, 'zero bytes'), (LONG.encode()[:50], 'breaks off'), (LONG.encode()[:40] + b'\0' * 41, 'zero bytes')],
                         ids = ['empty', 'zeros', 'cut', 'cut and zeros'])
def test_what_a_pulled_drive_leaves_is_no_newer_version(two, place, what, why):
    two.w('a', place, LONG)
    two.x('a', 'b')
    write(two.root['b'], place, what)
    if place == DAY and what == b'':                    # (a dated file that says nothing any more: it lies beside the whole one)
        r = two.x('a', 'b')
        assert [x['stays'] for x in r['both']] == ['here'] and two.r('b', place) == LONG and list(two.beside('b').values()) == ['']
        return
    for _ in range(2):
        r = two.x('a', 'b')
        assert r['moved'] == [] and left(r, 'conflict') == [place] and why in r['left'][0]['why'] and two.r('a', place) == LONG
    two.w('b', place, LONG)
    assert two.x('a', 'b')['left'] == []


def test_lines_that_a_person_took_out_at_the_end_are_an_edit(two):
    two.w('a', DESC, LONG)
    two.x('a', 'b')
    two.w('b', DESC, LONG.split('more:')[0])
    assert moved(two.x('a', 'b')) == [('here', 'newer', DESC)]


@pytest.mark.skipif(os.name != 'nt', reason = 'the serial number of a drive is asked on Windows')
def test_two_drives_that_get_one_letter_are_two_places(tmp_path, monkeypatch):
    """The root folder of every drive has one and the same number."""
    real, serial = os.stat, [1]

    def stat(p, *x, **k):
        st = real(p, *x, **k)
        if str(p) != str(tmp_path):
            return st
        return type('Stat', (), dict(st_ino = 1407374883553285, st_dev = (77 << 32) + serial[0], st_birthtime = 1700000000.0 + serial[0], st_ctime = 1700000000.0 + serial[0]))

    monkeypatch.setattr(ex.os, 'stat', stat)
    one = ex._place_of(str(tmp_path))
    assert ex._one_place(one, ex._place_of(str(tmp_path)))
    serial[0] = 2
    assert not ex._one_place(one, ex._place_of(str(tmp_path)))


# --- settled by a person, and what the lists say then

def test_a_conflict_that_was_settled_is_known_to_all(three):
    three.w('a', DESC, 'about: by a\n')
    three.w('b', DESC, 'about: by b\n')
    assert left(three.x('a', 'b'), 'conflict') == [DESC]
    three.w('b', DESC, 'about: by a\n')                 # b takes the version of a
    assert three.x('a', 'b')['left'] == []
    three.w('b', DESC, 'about: more\n')
    assert moved(three.x('b', 'a')) == [('there', 'newer', DESC)]
    assert moved(three.x('a', 'c')) == [('there', 'newer', DESC)]
    before = {n: three.list_of(n).read_bytes() for n in 'abc'}
    three.x('a', 'c')
    three.x('a', 'c')
    assert before == {n: three.list_of(n).read_bytes() for n in 'abc'}         # (nothing is new: nothing is written)


def test_a_day_that_both_wrote_is_one_state_for_both(two):
    two.w('a', DAY, facts(size = 1))
    two.w('b', DAY, facts(size = 2))
    assert two.x('a', 'b')['left'] == [] and files(two.root['a']) == files(two.root['b'])
    two.w('a', DAY, facts(size = 3))                    # an edit on one side goes over, whichever of the two versions lay at the path
    assert moved(two.x('a', 'b')) == [('there', 'newer', DAY)] and two.r('b', DAY) == facts(size = 3) and len(two.beside('b')) == 1


def test_a_text_of_before_that_is_written_into_an_entry_anew_keeps_both(two):
    two.w('a', DAY, facts(size = 1))
    two.x('a', 'b')
    two.w('a', DAY, facts(size = 4))
    ex.entries(str(two.root['a']))
    two.w('a', DAY, facts(size = 1))
    assert two.x('a', 'b')['both'] == []                # (both hold it: nothing differs)
    two.w('a', DAY, facts(size = 5))
    two.x('a', 'b')
    two.w('a', DAY, facts(size = 1))
    r = two.x('a', 'b')                                 # (b had that very text before: set back on purpose, or an old file put back)
    assert [x['stays'] for x in r['both']] == ['here'] and 'had before' in r['moved'][0]['why'] and files(two.root['a']) == files(two.root['b'])
    assert two.r('b', DAY) == facts(size = 1) and list(two.beside('b').values()) == [facts(size = 5)]
    two.w('a', DAY, facts(size = 6))
    assert moved(two.x('a', 'b')) == [('there', 'newer', DAY)] and two.r('b', DAY) == facts(size = 6)


def test_a_day_that_both_wrote_where_a_run_is_cut(tmp_path):
    c = Copies(tmp_path)
    c.x('a', 'b')
    for n in range(0, 40, 4):
        two = {facts(size = 1, n = n), facts(size = 2, n = n)}
        for x in 'ab':
            for name in c.beside(x):
                c.rm(x, 'report/p1/ck/20260301/' + name)
        c.w('a', DAY, facts(size = 1, n = n))
        c.w('b', DAY, facts(size = 2, n = n))
        c.w('a', DESC, 'about: %d\n' % n)
        cut, said = stopped(c, n)
        for _ in range(2):
            assert all(facts(size = i, n = n) in [c.r(x, DAY), *c.beside(x).values()] for i, x in ((1, 'a'), (2, 'b'))), said
            r = c.x('a', 'b')
            assert r['left'] == [] and c.r('b', DESC) == 'about: %d\n' % n and files(c.root['a']) == files(c.root['b']), said
            assert {c.r('a', DAY), *c.beside('a').values()} == two and len(c.beside('a')) == 1, said


FOLDER = 'report/p1/ck/20260301/'


def both(two, a = facts(size = 1), b = facts(size = 2), **words):
    """Both write the file of one day, b later than a."""
    two.w('a', DAY, a, 1780000000)
    two.w('b', DAY, b, 1780000100)
    return two.x('a', 'b', **words)


def test_an_edit_of_the_version_at_the_path_replaces_it_where_the_other_side_keeps_one_more_beside(tmp_path):
    """b keeps two versions, a went on from the one that lies at the path of b: there is no third one to keep."""
    c = Copies(tmp_path, 'abc')
    for n in range(2):
        c.x('a', 'b')
        c.x('b', 'c')
        c.w('a', DAY, facts(size = 1), 1780000000)
    c.w('b', DAY, facts(size = 2), 1780000200)
    c.x('b', 'a')
    c.w('c', DAY, facts(size = 3), 1780000100)
    assert len(c.x('b', 'c')['both']) == 1 and c.r('b', DAY) == facts(size = 2) and list(c.beside('b').values()) == [facts(size = 3)]
    c.w('a', DAY, facts(size = 4), 1780000300)
    r = c.x('a', 'b')
    assert r['both'] == [] and ('there', 'newer', DAY) in moved(r)
    assert all(c.r(n, DAY) == facts(size = 4) and list(c.beside(n).values()) == [facts(size = 3)] for n in 'ab')


def test_a_version_beside_the_file_that_somebody_changed_leaves_its_name_to_the_one_that_the_name_says(two):
    both(two)
    beside, = two.beside('a')
    two.w('a', FOLDER + beside, facts(size = 3), 1780000300)
    two.list_of('b').unlink()                           # (so nobody knows which of the two is newer)
    r = two.x('a', 'b')
    assert r['left'] == [] and files(two.root['a']) == files(two.root['b'])
    lie = two.beside('a')
    assert lie[beside] == facts(size = 1) and sorted(lie.values()) == [facts(size = 1), facts(size = 3)] and two.r('b', DAY) == facts(size = 2)
    assert all(hashlib.sha256(x.encode()).hexdigest()[:12] in n for n, x in lie.items())


def test_which_one_lies_at_the_path_is_a_guess_and_the_same_from_either_side(tmp_path):
    """The one that was written later; equal: by the digits; a time that lies ahead of the run is not believed."""
    for n, (one, other, later) in enumerate(((1780000000, 1780000100, 'b'), (1780000100, 1780000000, 'a'), (1780000000, 1780000000, None))):
        names = []
        for way in ('ab', 'ba'):
            c = Copies(tmp_path / ('%d%s' % (n, way)))
            c.x('a', 'b')
            c.w('a', DAY, facts(size = 1), one)
            c.w('b', DAY, facts(size = 2), other)
            c.x(*way)
            names.append((c.r('a', DAY), sorted(c.beside('a').items())))
            assert files(c.root['a']) == files(c.root['b']) and later in (None, 'a' if names[-1][0] == facts(size = 1) else 'b')
        assert names[0] == names[1]
    c = Copies(tmp_path / 'ahead')
    c.x('a', 'b')
    c.w('a', DAY, facts(size = 1), 4000000000)
    c.x('a', 'b')
    assert '"written"' not in [x for x in c.list_of('a').read_text(encoding = 'utf-8').splitlines() if DAY in x][-1]


def test_a_dated_file_that_went_on_one_side_and_changed_on_the_other_comes_back(two):
    two.rm('a', DAY)
    two.w('b', DAY, facts(size = 2))
    r = two.x('a', 'b')
    assert moved(r) == [('here', 'back', DAY)] and 'changed on the other side' in r['moved'][0]['why'] and r['left'] == [] and two.r('a', DAY) == facts(size = 2)
    two.rm('a', DAY)                                    # (one that did not change stays away, and is said)
    assert left(two.x('a', 'b')) == [(DAY, 'removed')] and two.r('a', DAY) is None


def test_a_version_that_both_changed_has_a_name_of_its_own_and_none_is_a_version_of_a_version(two):
    both(two)
    V = FOLDER + next(iter(two.beside('a')))
    two.w('a', V, facts(size = 5))
    two.w('b', V, facts(size = 6))
    r = two.x('a', 'b')
    assert r['left'] == [] and [x['path'] for x in r['both']] == [V] and files(two.root['a']) == files(two.root['b'])
    assert two.r('a', DAY) == facts(size = 2) and sorted(two.beside('a').values()) == [facts(size = 5), facts(size = 6)] and two.r('a', V) in (facts(size = 5), facts(size = 6))
    assert all(x.count('~') == 1 for x in two.beside('a')) and two.x('b', 'a')['moved'] == []


@pytest.mark.parametrize('text', ['a: [1\n', 'list:\n- {name: size, value: 3, cmd: rm}\n'], ids = ['no YAML', 'says what runs'])
def test_a_dated_file_that_is_not_known_as_plain_data_stays_a_conflict(two, text):
    r = both(two, b = text, take_code = True)
    assert r['moved'] == [] and left(r) == [(DAY, 'conflict')] and 'not known as plain data' in r['left'][0]['why'] and r['both'] == []
    assert two.beside('a') == two.beside('b') == {} and two.r('b', DAY) == text


def test_a_picture_of_a_day_is_kept_twice_and_a_name_that_no_system_holds_is_not_made(two):
    P, LONG = 'report/p1/ck/20260301/picture.png', 'report/p1/ck/20260301/%s.txt' % ('x' * 230)
    for n in 'ab':
        two.w(n, P, b'\x89PNG ' + n.encode())
        two.w(n, LONG, n)
    r = two.x('a', 'b')
    assert left(r) == [(LONG, 'conflict')] and 'no name can be made' in r['left'][0]['why']
    lie = {p: x for p, x in files(two.root['b']).items() if 'picture' in p}
    assert len(lie) == 2 and set(lie.values()) == {b'\x89PNG a', b'\x89PNG b'} and all(p.endswith('.png') for p in lie)


@pytest.mark.parametrize('what', ['the name beside it', 'the file'])
def test_a_file_held_open_when_both_versions_are_kept(two, monkeypatch, what):
    """What lies at the path is not replaced before it lies beside it, and the same command goes on."""
    two.w('a', DAY, facts(size = 1), 1780000000)
    two.w('b', DAY, facts(size = 2), 1780000100)
    put, new = ex.pr._put, ex._put_new

    def held(tmp, path):
        if ('~' in os.path.basename(str(path))) == (what == 'the name beside it') and 'facts' in str(path):
            raise PermissionError(13, 'open in another program')
        return (new if '~' in os.path.basename(str(path)) else put)(tmp, path)

    with monkeypatch.context() as m:
        m.setattr(ex.pr, '_put', held)
        m.setattr(ex, '_put_new', held)
        r = two.x('a', 'b')
    assert r['failed'] and facts(size = 1) in [two.r('a', DAY), *two.beside('a').values()] and two.r('b', DAY) == facts(size = 2)
    assert two.r('a', DAY) == facts(size = 1)
    r = two.x('a', 'b')
    assert r['failed'] == [] and r['left'] == [] and files(two.root['a']) == files(two.root['b']) and list(two.beside('a').values()) == [facts(size = 1)]


def test_both_versions_in_one_direction_and_for_some_paths(two):
    r = both(two, only = ['report/p2'])
    assert r['moved'] == [] and two.beside('a') == two.beside('b') == {} and r['both'] == []
    r = two.x('a', 'b', one_way = 'here')
    assert {x['to'] for x in r['moved']} == {'here'} and two.beside('b') == {} and two.r('a', DAY) == facts(size = 2) and list(two.beside('a').values()) == [facts(size = 1)]
    r = two.x('a', 'b')
    assert r['left'] == [] and files(two.root['a']) == files(two.root['b'])


def test_a_folder_with_another_name_on_the_other_side_is_refused(two, monkeypatch):
    """`PROTEC~1.KEY` is the folder `protection.key` on a Windows that makes short names."""
    write(two.root['b'], 'report/LONGNA~1/notes.md', 'x\n')
    real, short = os.path.lexists, os.path.join(str(two.root['a']), 'report', 'LONGNA~1')
    monkeypatch.setattr(os.path, 'lexists', lambda p: str(p) == short or real(p))
    r = two.x('a', 'b')
    assert r['moved'] == [] and left(r, 'refused') == ['report/LONGNA~1/notes.md']


@pytest.mark.parametrize('line', ['{"path": "report/p1/_desc.yaml", "sha256": "%s", "machine": "\\ud800"}' % ('0' * 64), '[' * 100000, '{"path": "report/p1/_desc.yaml", "knows": ["x"]}',
                                  '{"path": "report/p1/_desc.yaml", "of": "x"}', '{"path": "report/p1/_desc.yaml", "sha256": 7}', '{"mark": "x", "with": []}', '7', 'no line'], ids = list('abcdefgh'))
def test_a_line_that_is_none_stops_no_run(two, line):
    with open(two.list_of('a'), 'ab') as f:
        f.write(line.encode() + b'\n')
    two.w('a', DESC, 'about: a\n')
    two.w('b', DESC, 'about: b\n')
    r = two.x('a', 'b')
    assert left(r, 'conflict') == [DESC] and r['stopped'] is None and r['odd_lines']['here'] == (0 if 'with' in line else 1)
    assert two.x('b', 'a')['stopped'] is None


def test_the_keep_of_a_home_does_not_travel(two):
    """The home's own repository can have a second copy as well: what was replaced there belongs to that home."""
    write(two.root['a'], 'result/%s/_cmeta.yaml' % ex.KEEP_ALIAS, 'artifact: %s,4444444444444444\ncategory: result,6567e4df4d04488a\n' % ex.KEEP_ALIAS)
    write(two.root['a'], 'result/%s/run/00001-notes.md' % ex.KEEP_ALIAS, 'replaced\n')
    write(two.root['a'], 'result/another/notes.md', 'x\n')
    assert moved(two.x('a', 'b')) == [('there', 'new', 'result/another/notes.md')]
    assert ex.KEEP_ALIAS not in two.list_of('a').read_text(encoding = 'utf-8')


def test_the_list_says_what_it_is_in_lines_of_json(two):
    two.w('a', DAY, facts(size = 1))
    two.w('b', DAY, facts(size = 2))
    two.x('a', 'b')
    lines = [json.loads(x) for x in two.list_of('a').read_text(encoding = 'utf-8').splitlines()]
    assert lines[0]['format'] == ex.FORMAT and set(lines[0]['place']) == {'path', 'folder', 'born'} and 'mark' in lines[-1]
    assert str(two.box) not in two.list_of('a').read_text(encoding = 'utf-8')       # (the place is a hash)
    known = {'format', 'made', 'machine', 'place', 'path', 'sha256', 'size', 'seen', 'written', 'says', 'wrote', 'over', 'change', 'knows', 'came', 'on', 'anew', 'exchange', 'began', 'mark', 'at', 'with'}
    assert set(k for x in lines for k in x) <= known
