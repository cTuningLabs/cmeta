"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Which values somebody wrote over: where `cx repo exchange` keeps a dated file in two versions, _versions.yaml of that entry
says it of the values of each version (12 digits of a name and its value), so that a reader asks a person about those alone
that nobody wrote over. A reader of a few lines stands here for the engine's own (`counted`; both together are in
test_exchange_and_people.py). Copies of one repository as
folders, no process of a command, made-up names only.
"""

import json
import os
import random

import pytest

from cmeta import exchange as ex
from cmeta import protected as pr
from cmeta.exchange_data import digits_of_values
from exchange_copies import Copies, SealedCopies, DAY, DESC, facts, files, left, moved, write

TOLD = 'report/p1/ck/20260301/_versions.yaml'
sodium = pytest.mark.skipif(not pr.sodium_ok(), reason = 'no libsodium on this Python')


def told(c, n, place = TOLD):
    text = c.r(n, place)
    return ex.parsed('.yaml', text.encode()) if text else {}


def counted(c, n, key = None):
    """{variable: the values that a reader of a copy asks about}: a value that somebody wrote over is left out while another one is there."""
    all_, some = {}, {}
    for name, text in {'facts.yaml': c.r(n, DAY), **c.beside(n)}.items():
        over = (told(c, n).get(name) or {'over': []})['over']
        digits = digits_of_values(DAY, text.encode(), key)
        for r in ex.parsed('.yaml', text.encode())['list']:
            all_.setdefault(r['name'], set()).add(r['value'])
            if digits[r['name']] not in over:
                some.setdefault(r['name'], set()).add(r['value'])
    return {k: sorted(some.get(k) or v) for k, v in all_.items()}


@pytest.fixture()
def two(tmp_path):
    c = Copies(tmp_path)
    c.x('a', 'b')
    c.w('a', DAY, facts(price = 1, power = 10, colour = 5))
    c.x('a', 'b')
    return c


def test_each_side_changed_another_value_and_nobody_is_asked(two):
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.w('b', DAY, facts(price = 1, power = 20, colour = 5))
    r = two.x('a', 'b')
    assert len(r['both']) == 1 and sorted(x[:2] for x in moved(r, told = True) if x[2] == TOLD) == [('here', 'told'), ('there', 'told')]
    assert files(two.root['a']) == files(two.root['b'])
    for n in 'ab':
        assert counted(two, n) == {'price': [2], 'power': [20], 'colour': [5]}
    assert told(two, 'a').keys() == {'facts.yaml', *two.beside('a')} and all(len(x['over']) == 1 for x in told(two, 'a').values())
    assert two.x('a', 'b')['moved'] == []


def test_both_changed_one_value_and_a_person_is_asked_about_that_one(two):
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.w('b', DAY, facts(price = 3, power = 20, colour = 5))
    two.x('a', 'b')
    assert counted(two, 'a') == counted(two, 'b') == {'price': [2, 3], 'power': [20], 'colour': [5]}
    # an edit of another value on one side changes nothing of that, and the next exchange knows what it wrote over
    now = dict(price = 2, power = 10, colour = 6) if 'value: 2}' in two.r('a', DAY) else dict(price = 3, power = 20, colour = 6)
    two.w('a', DAY, facts(**now))
    assert counted(two, 'a') == {'price': [2, 3], 'power': [20], 'colour': [5, 6]}
    two.x('a', 'b')
    assert counted(two, 'a') == counted(two, 'b') == {'price': [2, 3], 'power': [20], 'colour': [6]}


def test_with_three_versions_the_newest_value_is_not_left_out(two):
    """Two versions that say the same new value beside an older one that says the old one: `as before` is no answer there."""
    two.w('a', DAY, facts(price = 1, power = 11, colour = 5))
    two.w('b', DAY, facts(price = 1, power = 12, colour = 5))
    two.x('a', 'b')
    now = {n: v for n, v in (('power', 11), ('power', 12)) if '- {name: power, value: %d}' % v in two.r('a', DAY)}
    two.w('a', DAY, facts(price = 2, colour = 5, **now))
    two.x('a', 'b')
    two.w('a', DAY, facts(price = 2, colour = 6, **now))
    two.w('b', DAY, facts(price = 2, colour = 7, **now))
    two.x('a', 'b')
    assert len(two.beside('a')) == 2
    assert counted(two, 'a') == counted(two, 'b') == {'price': [2], 'power': [11, 12], 'colour': [6, 7]}


def test_a_value_that_was_written_again_counts(two):
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.x('a', 'b')
    two.w('b', DAY, facts(price = 1, power = 10, colour = 5))          # (set back, by somebody who had the new one)
    two.w('a', DAY, facts(price = 3, power = 10, colour = 5))
    two.x('a', 'b')
    assert counted(two, 'a') == counted(two, 'b') == {'price': [1, 3], 'power': [10], 'colour': [5]}


def test_a_value_that_two_people_wrote_counts_until_both_writings_are_written_over(two):
    look = lambda n: ex.entries(str(two.root[n]))       # (cx repo entries: every edit is a change of its own)
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5)), look('a')
    two.w('a', DAY, facts(price = 3, power = 10, colour = 5)), look('a')
    two.w('b', DAY, facts(price = 2, power = 10, colour = 5)), look('b')
    two.x('a', 'b')                                     # one of the two took his own back, and knew nothing of the other one
    assert counted(two, 'a') == counted(two, 'b') == {'price': [2, 3], 'power': [10], 'colour': [5]}
    n = 'facts.yaml' if '- {name: price, value: 2}' in two.r('a', DAY) else next(iter(two.beside('a')))
    two.w('a', 'report/p1/ck/20260301/' + n, facts(price = 4, power = 10, colour = 5))
    two.x('a', 'b')                                     # now somebody who had both writings wrote over them
    assert counted(two, 'a') == counted(two, 'b') == {'price': [3, 4], 'power': [10], 'colour': [5]}


def test_a_value_that_is_written_again_after_the_exchange_is_not_left_out_until_the_next_one(two):
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5), at = 1772600000)
    two.w('b', DAY, facts(price = 1, power = 20, colour = 5), at = 1772500000)
    two.x('a', 'b')
    assert '- {name: price, value: 2}' in two.r('a', DAY) and counted(two, 'a')['price'] == [2]
    two.w('a', DAY, facts(price = 1, power = 10, colour = 5))
    assert counted(two, 'a') == {'price': [1], 'power': [20], 'colour': [5]}
    two.x('a', 'b')
    assert counted(two, 'a') == counted(two, 'b') == {'price': [1], 'power': [20], 'colour': [5]}


def test_what_was_there_when_the_lists_began_is_one_writing(tmp_path):
    """Two folders that were copied by hand, and changed on both sides before any list was there."""
    c = Copies(tmp_path, 'abc')
    for n in 'abc':
        c.w(n, DAY, facts(price = 1, power = 10, colour = 5))
        ex.entries(str(c.root[n]))
    c.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    c.w('b', DAY, facts(price = 1, power = 20, colour = 5))
    c.x('a', 'b')
    c.x('b', 'c')
    assert all(counted(c, n) == {'price': [2], 'power': [20], 'colour': [5]} for n in 'bc')


def test_a_list_that_was_lost_takes_no_value_for_a_new_one(two):
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.x('a', 'b')
    two.w('a', DAY, facts(price = 3, power = 10, colour = 5))
    two.list_of('b').unlink()
    r = two.x('a', 'b')                                 # (which one is newer nobody knows: both are kept, and a knows what it wrote over)
    assert len(r['both']) == 1 and counted(two, 'a') == counted(two, 'b') == {'price': [3], 'power': [10], 'colour': [5]}
    two.w('a', 'report/p1/notes.md', 'more')            # (nor does the version that the run laid beside the file count as written by it)
    two.x('a', 'b')
    assert counted(two, 'a') == counted(two, 'b') == {'price': [3], 'power': [10], 'colour': [5]}


def test_after_a_run_that_was_cut_nobody_is_taken_to_have_written_over_anything(tmp_path):
    """The run of a and b died when a held both versions of the day and no line of its list said so; then a meets c."""
    c = Copies(tmp_path, 'abc')
    for n in range(2):
        c.x('a', 'b')
        c.x('b', 'c')
        c.w('a', DAY, facts(price = 1, power = 10))
    c.w('a', DAY, facts(price = 2, power = 10))
    ex.entries(str(c.root['a']))
    with open(c.list_of('a'), 'a', encoding = 'utf-8') as f:
        f.write(json.dumps({'exchange': '0123456789abcdef', 'began': '2026-03-01T10:00:00Z', 'machine': 'x'}) + '\n')
    c.w('a', 'report/p1/ck/20260301/' + pr.version_name('facts.yaml', '20260301100000', pr.digits_of(facts(price = 2, power = 10).encode())), facts(price = 2, power = 10))
    c.w('a', DAY, facts(price = 3, power = 10))
    c.x('a', 'c')
    assert counted(c, 'a') == counted(c, 'c') and set(counted(c, 'a')['price']) >= {2, 3}


def test_where_nobody_knows_what_was_written_over_nothing_is_told(tmp_path):
    c = Copies(tmp_path)
    c.w('b', DAY, facts(size = 96, more = 1))
    r = c.x('a', 'b')                                   # the first exchange of two copies that differ already
    assert r['first'] and len(r['both']) == 1 and c.r('a', TOLD) is None and c.r('b', TOLD) is None


def test_it_is_made_from_the_lists_and_from_nothing_that_lies_in_it(two):
    for n in 'ab':
        write(two.root[n], 'report/p2/ck/20260301/_versions.yaml', '%s.yaml: {over: [%s]}\n' % (n, n * 12))
    write(two.root['b'], TOLD, 'facts.yaml: {over: [%s], cmd: rm}\nmore: {over: [aaaaaaaaaaaa]}\nless: 1\n' % ', '.join(digits_of_values(DAY, facts(colour = 5).encode()).values()))
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.w('b', DAY, facts(price = 1, power = 20, colour = 5))
    r = two.x('a', 'b')
    assert r['left'] == [] and files(two.root['a']) == files(two.root['b'])
    assert told(two, 'a', 'report/p2/ck/20260301/_versions.yaml') == {}
    assert told(two, 'a').keys() == {'facts.yaml', *two.beside('a')} and all(x.keys() == {'over'} and len(x['over']) == 1 for x in told(two, 'a').values())
    assert two.x('a', 'b')['moved'] == []


@pytest.mark.parametrize('there', ['{', '- 1\n', None])
def test_one_that_cannot_be_read_is_written_anew(two, there):
    write(two.root['a'], TOLD, 'facts.yaml: {over: [\n')
    if there:
        write(two.root['b'], TOLD, there)
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.w('b', DAY, facts(price = 1, power = 20, colour = 5))
    r = two.x('a', 'b')
    assert r['left'] == [] and files(two.root['a']) == files(two.root['b']) and counted(two, 'a') == {'price': [2], 'power': [20], 'colour': [5]}
    assert b'facts.yaml: {over: [\n' in two.kept() and (there is None or there.encode() in two.kept())
    assert two.x('a', 'b')['moved'] == []


def test_a_file_named_versions_yaml_is_a_persons_and_a_file_like_any_other(two):
    OWN = 'report/p1/ck/20260301/versions.yaml'
    for n in range(2):                                  # (new on both sides, then changed on both)
        two.w('a', OWN, 'python: 3.1%d\n' % n)
        two.w('b', OWN, 'python: 3.2%d\n' % n)
        r = two.x('a', 'b')
        assert [x['path'] for x in r['both']] == [OWN] and r['left'] == [] and files(two.root['a']) == files(two.root['b'])
    assert {'python: 3.11\n', 'python: 3.21\n'} <= {two.r('b', OWN), *two.beside('b', OWN).values()}


def test_what_a_removal_of_the_file_and_of_its_versions_leaves(two):
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.w('b', DAY, facts(price = 1, power = 20, colour = 5))
    two.x('a', 'b')
    for place in [p for p in files(two.root['a']) if p.startswith('report/p1/ck/20260301/')]:
        two.rm('a', place)
    r = two.x('a', 'b')
    assert r['moved'] == [] and len(left(r, 'removed')) == 3
    r = two.x('a', 'b', take_removals = True)
    assert r['left'] == [] and not [p for p in files(two.root['b']) if p.startswith('report/p1/ck/20260301/')]
    assert two.x('b', 'a')['moved'] == []


@pytest.mark.parametrize('name, text, names', [
    ('facts.yaml', 'list:\n- {name: a, value: 1}\n- {uuid: u7, value: 2}\n- {value: 3}\n- text\n', ['a', 'u7']),
    ('facts.yaml', '- {name: a, value: 1}\n- {name: a, value: 2}\n- {name: b, value: 1}\n', ['b']),      # (a name that comes twice has none)
    ('facts.yaml', 'a: 1\n7: {b: [1, 2]}\n', ['7', 'a']), ('facts.json', '{"a": 1, "b": null}', ['a', 'b']),
    ('facts.yaml', 'text\n', []), ('facts.yaml', '', []), ('facts.yaml', '- 1\n- 2\n', [])])
def test_the_values_of_a_file(name, text, names):
    said = digits_of_values('report/p1/ck/20260301/' + name, text.encode())
    assert sorted(said) == names and all(len(x) == 12 for x in said.values()) and len(set(said.values())) == len(names)
    assert not set(said.values()) & set(digits_of_values('x/' + name, text.encode(), 'a key').values())


def test_the_same_value_written_in_another_way_has_the_same_digits():
    a = digits_of_values('x/facts.yaml', b'list:\n- {name: a, value: 1, unit: W}\n')
    assert a == digits_of_values('x/facts.json.fpk', b'[{"unit": "W", "value": 1, "name": "a"}]') != digits_of_values('x/facts.yaml', b'- {name: a, value: "1", unit: W}\n')


@pytest.mark.parametrize('look', [True, False], ids = ['a-list-was-begun-anew', 'no-list'])
def test_what_is_written_after_a_list_was_lost_is_never_left_out(two, look):
    """A value of before, written again when no list was there: the other copy knows that it wrote over it, and not that it came back."""
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.x('a', 'b')
    two.list_of('b').unlink()
    two.w('b', DAY, facts(price = 1, power = 10, colour = 5))          # (the very bytes that both copies held once)
    if look:
        ex.entries(str(two.root['b']))
    two.w('a', DAY, facts(price = 3, power = 11, colour = 5))
    two.x('a', 'b')
    for n in 'ab':
        got = counted(two, n)
        assert {1, 3} <= set(got['price']) and got['colour'] == [5] and 11 in got['power']


def test_what_is_written_after_a_lost_list_was_begun_anew_is_a_writing(two):
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.x('a', 'b')
    two.list_of('b').unlink()
    ex.entries(str(two.root['b']))                      # (cx repo entries: a new list)
    two.w('b', DAY, facts(price = 1, power = 10, colour = 5))          # a value of before, written again
    two.w('a', DAY, facts(price = 3, power = 10, colour = 5))
    two.x('a', 'b')
    for n in 'ab':
        got = counted(two, n)
        assert {1, 3} <= set(got['price']) and got['power'] == [10]


@pytest.mark.parametrize('more', [{'says': 5}, {'says': [1, None, 'x']}, {'says': ['x'], 'wrote': [1]}, {'says': ['x'], 'wrote': {'m': [1, 'a', [2]], '': 3}},
                                  {'says': ['x'], 'wrote': {}, 'over': {'m': 'says', 'n': ['b', 1]}}])
def test_lines_that_somebody_wrote_into_a_list_stop_nothing(two, more):
    two.w('a', DAY, facts(price = 2, power = 10, colour = 5))
    two.w('b', DAY, facts(price = 1, power = 20, colour = 5))
    with open(two.list_of('a'), 'a', encoding = 'utf-8') as f:
        f.write(json.dumps(dict({'path': DAY, 'sha256': '0' * 64, 'seen': '2026-03-01T10:00:00Z', 'machine': 'x', 'change': 'c'}, **more)) + '\n')
        f.write(json.dumps(dict({'path': DAY, 'wrote': {}}, **more)) + '\n')
    r = two.x('a', 'b')
    got = counted(two, 'a')                             # (a question more, no value less)
    assert r['stopped'] is None and r['left'] == [] and files(two.root['a']) == files(two.root['b']) and set(got['price']) >= {2} and set(got['power']) >= {20}
    assert two.x('b', 'a')['moved'] == []


def test_a_large_file_a_table_and_a_file_outside_dated_entries_are_not_asked(two):
    write(two.root['a'], 'report/p1/ck/20260301/large.yaml', 'list:\n' + '- {name: x, value: 1}\n' * 20000)
    write(two.root['a'], 'report/p1/ck/20260301/table.csv', 'a,b\n1,2\n')
    write(two.root['a'], 'report/p1/notes.yaml', 'a: 1\n')
    two.x('a', 'b')
    says = {}
    for line in two.list_of('a').read_text(encoding = 'utf-8').splitlines():
        d = json.loads(line)
        if d.get('path'):
            says[d['path']] = max(len(d.get('says') or ()), says.get(d['path'], 0))
    assert says[DAY] == 3 and says['report/p1/ck/20260301/large.yaml'] == says['report/p1/ck/20260301/table.csv'] == says['report/p1/notes.yaml'] == says[DESC] == 0


@sodium
@pytest.mark.parametrize('strict', [True, False], ids = ['only-sealed', 'protected'])
def test_in_a_protected_repository_the_digits_are_made_with_its_key(tmp_path, strict):
    c = SealedCopies(tmp_path, 'abc', strict = strict)
    first = facts(price = 1, power = 10)
    for n in range(2):
        c.x('a', 'b')
        c.x('b', 'c')
        c.w('a', DAY, first)
    c.x('a', 'b')
    c.x('b', 'c')
    c.w('a', DAY, facts(price = 2, power = 10))
    c.w('b', DAY, facts(price = 1, power = 20))
    r = c.x('a', 'b')
    assert r['left'] == [] and [x for x in moved(r, told = True) if x[1] == 'told'] == [(n, 'told', TOLD + pr.SUFFIX) for n in ('here', 'there')]
    assert counted(c, 'a', c.key) == counted(c, 'b', c.key) == {'price': [2], 'power': [20]} and c.odd('a') == c.odd('b') == {}
    told_ = [x for d in told(c, 'a').values() for x in d['over']]
    assert sorted(told_) == sorted(digits_of_values(DAY, first.encode(), c.key).values())
    # nothing in a list tells a value to who does not have the key
    clear = set(digits_of_values(DAY, first.encode()).values())
    assert not any(x.encode() in c.list_of(n).read_bytes() for x in clear for n in 'ab')
    # and a copy without the key carries it
    r = c.x('c', 'a', key = None)
    assert r['left'] == [] and counted(c, 'c', c.key) == {'price': [2], 'power': [20]} and c.odd('c') == {}
    # ... with what the lists know of the values, though it can read none of them
    c.w('a', DAY, facts(price = 3, power = 10 if 'value: 10' in c.r('a', DAY) else 20))
    ex.entries(str(c.root['a']), key = c.key)
    c.x('c', 'a', key = None)
    known = ex.Entries(str(c.root['c']))
    assert known.wrote == ex.Entries(str(c.root['a'])).wrote and known.over == ex.Entries(str(c.root['a'])).over and any(known.over.values())


@sodium
def test_without_the_key_two_that_differ_are_said(tmp_path):
    c = SealedCopies(tmp_path, strict = False)
    c.x('a', 'b')
    c.w('a', TOLD, 'a.yaml: {over: [aaaaaaaaaaaa]}\n')
    c.w('b', TOLD, 'b.yaml: {over: [bbbbbbbbbbbb]}\n')
    r = c.x('a', 'b', key = None)
    assert r['moved'] == [] and left(r) == [(TOLD + pr.SUFFIX, 'conflict')] and 'where the key opens' in r['left'][0]['why']
    r = c.x('a', 'b')
    assert r['left'] == [] and c.r('a', TOLD) == c.r('b', TOLD) and told(c, 'a') == {} and c.odd('a') == c.odd('b') == {}


@pytest.mark.parametrize('seed', range(int(os.environ.get('SEEDS', 6))))
def test_no_value_is_left_out_that_nobody_wrote_over(tmp_path, seed):
    """Three copies, edits of one value at a time (each value once), runs in any order."""
    rnd = random.Random(900 + seed)
    c = Copies(tmp_path, 'abc')
    for n in range(2):
        c.x('a', 'b')
        c.x('b', 'c')
        c.w('a', DAY, facts(p = 0, q = 0, r = 0))
    before = {}                                         # {(a name, a value): the values that it was written over}
    for step in range(1, 22):
        n = rnd.choice('abc')
        if rnd.random() < 0.5:
            now = {r['name']: r['value'] for r in ex.parsed('.yaml', c.r(n, DAY).encode())['list']}
            k = rnd.choice('pqr')
            before[k, step] = before.get((k, now[k]), set()) | {now[k]}
            c.w(n, DAY, facts(**dict(now, **{k: step})))
            continue
        o = rnd.choice([x for x in 'abc' if x != n])
        assert c.x(n, o)['left'] == [] and files(c.root[n]) == files(c.root[o])
        lie = {}
        for text in (c.r(n, DAY), *c.beside(n).values()):
            for r in ex.parsed('.yaml', text.encode())['list']:
                lie.setdefault(r['name'], set()).add(r['value'])
        for k, asked in counted(c, n).items():
            assert {v for v in lie[k] if not any(v in before.get((k, w), ()) for w in lie[k])} <= set(asked), (step, k)
