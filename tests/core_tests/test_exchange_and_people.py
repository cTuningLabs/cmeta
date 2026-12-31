"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

People who work on copies of one repository, exchange them (`cx repo exchange`) and read them with the engine's own reader
of dated entries: two changes of one file are put together variable by variable, a value that two people changed is a
question on every copy, and a person's word on one copy settles it on all of them. The two halves by themselves:
test_exchange_values.py and test_ck_several_people.py.

    python -m pytest test_exchange_and_people.py -q -p no:cacheprovider
"""

import itertools
import json
import random

import pytest

from cmeta import protected as pr
from exchange_copies import Copies, DAY, facts, files

ANN, BEN = 'ann,00000000000000a1', 'ben,00000000000000b2'
DEAL = 'report/p1/ck/20260301/deal.yaml'


def art(c, n):
    return str(c.root[n] / 'report' / 'p1')


def read(c, n):
    """({variable: its value}, {variable: the values beside it that nobody has decided on}) - records and dictionaries."""
    st = pr.state(art(c, n), 'now')
    got = {r['name']: r['value'] for r in st['records']}
    for s in st['snapshots'].values():
        got.update(s['data'])
    return got, {o['record'].partition(':')[2]: sorted(x['value'] for x in o['others']) for o in st['open']}


def meet(c, *names):
    """Every copy with every other one, until nothing moves."""
    for n in range(4):
        if not [x for a, b in itertools.combinations(names or sorted(c.root), 2) for x in c.x(a, b)['moved']]:
            break
    assert all(files(c.root[a]) == files(c.root[b]) for a, b in itertools.combinations(names or sorted(c.root), 2))


@pytest.fixture()
def three(tmp_path):
    c = Copies(tmp_path, 'abc')
    meet(c)                                                     # (the copies know each other before anybody writes)
    c.w('a', DAY, facts(price = 100, power = 500))
    c.w('a', DEAL, 'stage: open\nowner: x\n')
    meet(c)
    return c


def test_two_people_changed_two_variables_of_one_file(three):
    three.w('a', DAY, facts(price = 106, power = 500))
    three.w('b', DAY, facts(price = 100, power = 700, pue = 2))
    three.w('a', DEAL, 'stage: signed\nowner: x\n')
    three.w('b', DEAL, 'stage: open\nowner: y\n')
    meet(three)
    for n in 'abc':
        assert read(three, n) == ({'price': 106, 'power': 700, 'pue': 2, 'stage': 'signed', 'owner': 'y'}, {})


def test_open_closed_and_open_again_after_the_exchange(three):
    """The newest edit is used at once, by the reader of that copy too: it does not wait for the next exchange."""
    three.w('a', DEAL, 'stage: closed\nowner: x\n', at = 1772600000)
    three.w('b', DEAL, 'stage: open\nowner: y\n', at = 1772500000)
    meet(three)
    assert [read(three, n)[0]['stage'] for n in 'abc'] == ['closed'] * 3 and three.r('a', DEAL).startswith('stage: closed')
    three.w('a', DEAL, 'stage: open\nowner: x\n')
    assert read(three, 'a') == ({'price': 100, 'power': 500, 'stage': 'open', 'owner': 'y'}, {})
    meet(three)
    assert [read(three, n) for n in 'abc'] == [({'price': 100, 'power': 500, 'stage': 'open', 'owner': 'y'}, {})] * 3
    # ... and where the other version says something else too, a person is asked, and sees it
    three.w('b', DEAL, 'stage: signed\nowner: x\n', at = 1772700000)
    three.w('c', DEAL, 'stage: lost\nowner: x\n', at = 1772800000)
    meet(three)
    three.w('b', DEAL, 'stage: open\nowner: x\n')
    got, asked = read(three, 'b')
    assert {got['stage'], *asked['stage']} == {'open', 'signed'} and got['owner'] == 'y'


def test_a_question_and_the_word_of_a_person_travel(three):
    three.w('a', DAY, facts(price = 106, power = 500), at = 1772600000)
    three.w('b', DAY, facts(price = 110, power = 500), at = 1772603600)
    meet(three)
    assert [read(three, n) for n in 'abc'] == [({'price': 110, 'power': 500, 'stage': 'open', 'owner': 'x'}, {'price': [106]})] * 3
    q, = pr.open_of(art(three, 'c'))
    pr.ck_word(art(three, 'c'), 'valid', id = q['others'][0]['id'], by = ANN)
    meet(three)
    assert all(read(three, n)[0]['price'] == 106 and read(three, n)[1] == {} for n in 'abc')


def test_two_people_decide_differently_and_a_new_value_ends_it(three):
    three.w('a', DAY, facts(price = 106, power = 500), at = 1772600000)
    three.w('b', DAY, facts(price = 110, power = 500), at = 1772603600)
    meet(three)
    q, = pr.open_of(art(three, 'a'))
    pr.ck_word(art(three, 'a'), 'valid', id = q['used']['id'], by = ANN, at = '20260401100000')
    pr.ck_word(art(three, 'b'), 'valid', id = q['others'][0]['id'], by = BEN, at = '20260401110000')
    meet(three)
    assert [read(three, n)[0]['price'] for n in 'abc'] == [106] * 3        # the later word, on every copy
    pr.ck_say(art(three, 'c'), 'facts.yaml', {'name': 'price', 'value': 108}, by = ANN, at = '20260402100000')
    meet(three)
    assert [read(three, n) for n in 'abc'] == [({'price': 108, 'power': 500, 'stage': 'open', 'owner': 'x'}, {})] * 3


def test_one_of_the_two_files_is_changed_or_deleted_by_hand_and_all_goes_on(three):
    three.w('a', DAY, facts(price = 106, power = 500))
    three.w('b', DAY, facts(price = 110, power = 700))
    meet(three)
    beside, = three.beside('a')
    folder = DAY.rpartition('/')[0]
    three.rm('a', folder + '/' + beside)
    got, asked = read(three, 'a')
    assert got['price'] in (106, 110) and got['power'] in (500, 700) and asked == {}
    three.x('a', 'b', take_removals = True)
    three.x('b', 'c', take_removals = True)
    three.x('a', 'c', take_removals = True)
    assert read(three, 'a') == read(three, 'b') == read(three, 'c') == (got, {})
    # what tells of the values that were written over is lost: a person is asked, no value goes
    three.w('a', DAY, facts(price = 120, power = got['power']))
    three.w('b', DAY, facts(price = got['price'], power = 800))
    meet(three)
    assert read(three, 'a')[1] == {}
    three.rm('a', folder + '/_versions.yaml')
    got, asked = read(three, 'a')
    assert {got['price'], *asked['price']} >= {120} and {got['power'], *asked['power']} >= {800}


@pytest.mark.parametrize('seed', range(12))
def test_no_value_goes_and_nobody_is_asked_without_need(tmp_path, seed):
    """People edit one file on three copies that exchange in any order. A value that nobody wrote over is used or shown
    beside the one that is used; one that somebody wrote over is neither."""
    R = random.Random(seed)
    dictionary = seed % 2
    place, names = (DEAL if dictionary else DAY), ('price', 'power', 'pue')
    said = {v: i for i, v in enumerate(names)}
    text = (lambda d: ''.join('%s: %d\n' % x for x in d.items())) if dictionary else (lambda d: facts(**d))
    c = Copies(tmp_path, 'abc')
    meet(c)
    c.w('a', place, text(said))
    meet(c)
    wrote, over, value = {v: {i} for i, v in enumerate(names)}, {v: set() for v in names}, 100
    for step in range(8):
        if R.random() < 0.6:
            n, v = R.choice('abc'), R.choice(names)
            what = pr.load(str(c.root[n].joinpath(*place.split('/'))))
            what = dict(what) if dictionary else {r['name']: r['value'] for r in what['list']}
            value += 1
            over[v].add(what[v])
            what[v] = value
            wrote[v].add(value)
            c.w(n, place, text(what))
        else:
            c.x(*R.sample('abc', 2))
    meet(c)
    got, asked = read(c, 'a')
    assert read(c, 'b') == read(c, 'c') == (got, asked)
    for v in names:
        assert {got[v], *asked.get(v, ())} == wrote[v] - over[v], (v, got, asked)
