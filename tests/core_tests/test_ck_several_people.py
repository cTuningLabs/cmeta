"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Several people and one artifact: what a read uses when two of them wrote about the same thing, what it says about the
other value, and how a person decides (right / wrong). The rules are in cmeta/protected.py, above entry_of().

    python -m pytest test_ck_several_people.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import random
import shutil

import pytest

from cmeta import protected as pr

ANN, BEN, EVE = 'ann,00000000000000a1', 'ben,00000000000000b2', 'eve,00000000000000e3'
F, D = 'facts.yaml', 'deal.yaml'


def put(art, entry, file, text):
    p = pathlib.Path(art) / 'ck' / entry / file
    p.parent.mkdir(parents = True, exist_ok = True)
    p.write_bytes(text.encode('utf-8'))


def by_import(art, entry, *records, file = F):
    put(art, entry, file, 'list:\n' + ''.join('- %s\n' % json.dumps(r) for r in records))


def say(art, name, value, by, at, file = F, **more):
    return pr.ck_say(str(art), file, {'name': name, 'value': value}, by, at = at, **more)


def read(art, file = None, **more):
    """{variable: its value} and {variable: the other values that stand beside it}."""
    st = pr.state(str(art), more.pop('as_at', 'now'), more.pop('known_at', None), file, **more)
    got = {r['name']: r['value'] for r in st['records']}
    for s in st['snapshots'].values():
        got.update(s['data'])
    return got, {o['record'].partition(':')[2]: [x['value'] for x in o['others']] for o in st['open']}


def id_of(art, value, name = 'price'):
    vis = pr._timeline(str(art), 'now', pr.NOW, 'ck')[0]
    return next(i for e in vis for f, r, i in pr._held(e) if r.get('name') == name and r.get('value') == value)


def exchange(a, b):
    """Two copies of an artifact get each other's entries (nothing is ever written over)."""
    for x, y in ((a, b), (b, a)):
        for e in sorted(os.listdir(str(x / 'ck'))):
            if not (y / 'ck' / e).exists():
                shutil.copytree(str(x / 'ck' / e), str(y / 'ck' / e))


@pytest.fixture
def two(tmp_path):
    """Two copies of one artifact: an import wrote price 100 on the first day."""
    a, b = tmp_path / 'one' / 'demo.dc' / 'north', tmp_path / 'two' / 'demo.dc' / 'north'
    by_import(a, '20200101', {'name': 'price', 'value': 100, 'source': 'import'})
    shutil.copytree(str(a), str(b))
    pr.open_values(clear = True)
    return a, b


################################################################ what is merged without a question
def test_two_variables_of_one_day_are_put_together(two):
    a, b = two
    say(a, 'price', 104, ANN, '20200105090000')
    say(b, 'power', 700, BEN, '20200105140000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 104, 'power': 700}, {})


def test_who_saw_the_value_replaces_it(two):
    a, b = two
    say(a, 'price', 104, ANN, '20200105090000')
    exchange(a, b)
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 110}, {})
    assert read(a, as_at = '20200105100000') == ({'price': 104}, {})        # between the two, to the second
    assert read(a, as_at = '20200105085959') == ({'price': 100}, {})


def test_two_people_who_say_the_same_are_no_question(two):
    a, b = two
    say(a, 'price', 104, ANN, '20200105090000')
    say(b, 'price', 104, BEN, '20200105090500')
    exchange(a, b)
    assert read(a) == ({'price': 104}, {})


def test_imports_go_on_as_before(two):
    a, b = two
    by_import(a, '20200102', {'name': 'price', 'value': 101, 'source': 'import'})
    by_import(a, '20200103', {'name': 'price', 'value': 102, 'source': 'import'})
    assert read(a) == ({'price': 102}, {})


################################################################ two values, and nobody saw the other's
@pytest.fixture
def asked(two):
    a, b = two
    say(a, 'price', 106, ANN, '20200105160000')
    say(b, 'price', 110, BEN, '20200105163000')
    exchange(a, b)
    return a, b


def test_both_stay_the_later_is_used_and_the_read_says_so(asked):
    a, b = asked
    assert read(a) == read(b) == ({'price': 110}, {'price': [106]})
    rec, = pr.state(str(a))['records']
    assert [(x['value'], x['by']) for x in rec['_also']] == [(106, ANN)] and rec['by'] == BEN
    assert rec['at'].endswith(('Z', '+00:00')) or rec['at'][-6] in '+-'           # with its time zone
    # a program that computes with it is told: the call has the open value
    pr.open_values(clear = True)
    assert [r['value'] for r in pr.records(str(a))] == [110]
    met, = pr.open_values()
    assert (met['record'], met['used']['value'], [x['value'] for x in met['others']]) == ('facts.yaml:price', 110, [106])
    with pytest.raises(pr.Refused, match = 'nobody has decided'):
        pr.state(str(a), strict = True)


def test_this_one_is_right(asked):
    a, b = asked
    pr.ck_word(str(a), 'valid', id = id_of(a, 106), by = ANN, reason = 'the contract', at = '20200106100000')
    assert read(a) == ({'price': 106}, {})
    # a read of a moment before the word: the best that is known now - or what a read gave then
    assert read(a, as_at = '20200106095959') == ({'price': 106}, {})
    assert read(a, as_at = '20200106095959', known_at = 'as_at') == ({'price': 110}, {'price': [106]})
    exchange(a, b)
    assert read(b) == ({'price': 106}, {})
    pr.ck_word(str(b), 'unskip', id = id_of(a, 106), by = BEN, at = '20200107100000')
    assert read(b) == ({'price': 110}, {'price': [106]})                                  # the question is back
    with pytest.raises(pr.Refused):
        pr.ck_word(str(b), 'unskip', id = id_of(a, 106), by = BEN, at = '20200107100100')


def test_this_one_is_wrong(asked):
    a, b = asked
    pr.ck_word(str(a), 'skip', id = id_of(a, 110), by = BEN, at = '20200106100000')
    assert read(a) == ({'price': 106}, {})


def test_wrong_takes_every_record_that_says_the_same(asked):
    a, b = asked
    c = a.parent / 'copy'
    shutil.copytree(str(a), str(c))
    shutil.rmtree(str(c / 'ck'))
    by_import(c, '20200101', {'name': 'price', 'value': 100, 'source': 'import'})
    say(c, 'price', 106, EVE, '20200105170000')
    exchange(a, c)
    assert read(a)[1] == {'price': [110, 110]} or read(a) == ({'price': 106}, {'price': [110]})
    pr.ck_word(str(a), 'skip', id = id_of(a, 106), by = BEN, at = '20200106100000')
    assert read(a) == ({'price': 110}, {})


def test_every_value_wrong_leaves_the_one_before(asked):
    a, b = asked
    pr.ck_word(str(a), 'skip', id = id_of(a, 110), by = ANN, at = '20200106100000')
    pr.ck_word(str(a), 'skip', id = id_of(a, 106), by = ANN, at = '20200106100100')
    assert read(a) == ({'price': 100}, {})


def test_a_new_value_from_somebody_who_saw_both_decides(asked):
    a, b = asked
    say(a, 'price', 108, EVE, '20200106100000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 108}, {})


def test_a_value_written_after_the_word_without_seeing_it_is_a_question(asked):
    a, b = asked
    pr.ck_word(str(a), 'valid', id = id_of(a, 106), by = ANN, at = '20200106100000')
    say(b, 'price', 120, BEN, '20200106110000')                # b does not know the word; it saw 110 and 106
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 106}, {'price': [120]})             # the right one stays in use until it is settled
    c = a.parent / 'copy'
    by_import(c, '20200101', {'name': 'price', 'value': 100, 'source': 'import'})
    say(c, 'price', 130, EVE, '20200106120000')                # saw the import alone
    exchange(a, c)
    assert read(a) == ({'price': 106}, {'price': [130, 120]})


def test_a_deleted_entry_costs_a_question_at_most(asked):
    a, b = asked
    say(a, 'price', 108, EVE, '20200106100000')
    before = read(a)
    for e in sorted(os.listdir(str(a / 'ck'))):
        kept = a.parent / 'aside'
        shutil.move(str(a / 'ck' / e), str(kept))
        got, open_ = read(a)
        assert got['price'] in (100, 106, 108, 110)
        shutil.move(str(kept), str(a / 'ck' / e))
    assert read(a) == before


################################################################ people and imports
def test_an_import_after_a_person_is_a_question_unless_it_says_what_was_replaced(two):
    a, b = two
    say(a, 'price', 104, ANN, '20200105090000')
    by_import(a, '20200110', {'name': 'price', 'value': 100, 'source': 'import'})
    assert read(a) == ({'price': 104}, {})                      # the old value once more: Ann had seen and replaced it
    by_import(a, '20200111', {'name': 'price', 'value': 99, 'source': 'import'})
    assert read(a) == ({'price': 99}, {'price': [104]})
    pr.ck_word(str(a), 'valid', id = id_of(a, 104), by = ANN, at = '20200112090000')
    assert read(a) == ({'price': 104}, {})
    by_import(a, '20200113', {'name': 'price', 'value': 99, 'source': 'import'})
    assert read(a) == ({'price': 104}, {})                      # 99 was decided against: the same import asks no more
    by_import(a, '20200114', {'name': 'price', 'value': 98, 'source': 'import'})
    assert read(a) == ({'price': 104}, {'price': [98]})         # news: said, and the right value stays in use


def test_a_value_for_a_later_day_is_no_question(two):
    a, b = two
    say(a, 'price', 104, ANN, '20200105090000')
    pr.ck_say(str(b), F, {'name': 'price', 'value': 120, 'start_date': '20200601'}, BEN, at = '20200105100000')
    exchange(a, b)
    assert read(a, as_at = '20200301') == ({'price': 104}, {}) and read(a, as_at = '20200701') == ({'price': 120}, {})


def test_a_correction_by_a_person_keeps_its_place(two):
    a, b = two
    by_import(a, '20200110', {'name': 'price', 'value': 90, 'source': 'import'})
    pr.ck_say(str(a), F, {'name': 'price', 'value': 95}, ANN, corrects = '20200101', at = '20200112090000')
    assert read(a) == ({'price': 90}, {}) and read(a, as_at = '20200105') == ({'price': 95}, {})


################################################################ whole dictionaries
def test_a_variable_of_a_dictionary_is_changed_alone(two):
    a, b = two
    for x in two:
        put(x, '20200102', D, 'price: 100\npower: 600\nnote: first\n')
    say(a, 'price', 104, ANN, '20200105090000', file = D)
    say(b, 'power', 700, BEN, '20200105100000', file = D)
    exchange(a, b)
    assert read(a, D) == read(b, D) == ({'price': 104, 'power': 700, 'note': 'first'}, {})
    s = pr.state(str(a), file = D)['snapshots'][D]
    assert s['_entry'] == '20200102' and s['_from'] == {'price': '20200105-090000', 'power': '20200105-100000'}
    assert pr.snapshots(str(a), file = D)[D]['data'] == s['data']
    assert not (a / 'ck' / '20200105-090000' / D).exists()      # no copy of the whole was written


def test_two_changes_of_one_variable_of_a_dictionary_are_a_question(two):
    a, b = two
    for x in two:
        put(x, '20200102', D, 'price: 100\npower: 600\n')
    say(a, 'price', 104, ANN, '20200105090000', file = D)
    say(b, 'price', 110, BEN, '20200105100000', file = D)
    exchange(a, b)
    assert read(a, D) == ({'price': 110, 'power': 600}, {'price': [104]})
    pr.ck_word(str(a), 'valid', id = id_of(a, 104), by = ANN, at = '20200106090000')
    assert read(a, D) == ({'price': 104, 'power': 600}, {})


def test_copies_of_a_dictionary_of_one_day_are_put_together_and_a_later_day_stands_for_the_whole(two):
    a, b = two
    put(a, '20200102-080000', D, 'price: 100\npower: 600\n')
    put(a, '20200102-120000', D, 'price: 105\n')
    assert read(a, D) == ({'price': 105, 'power': 600}, {})
    assert read(a, D, as_at = '20200102100000') == ({'price': 100, 'power': 600}, {})
    put(a, '20200103', D, 'price: 107\n')
    assert read(a, D) == ({'price': 107}, {})


def test_a_correction_of_a_whole_dictionary_stands_for_the_whole_of_it(two):
    a, b = two
    put(a, '20200105', D, 'price: 105\nowner: x\n')
    put(a, '20200105-more', D, 'power: 7\n')
    fix = pr.ck_write(str(a), {D: {'price': 106}}, marks = [{'mark': 'corrects', 'entry': '20200105'}], at = '20200106090000')
    assert read(a, D) == ({'price': 106, 'power': 7}, {})        # the owner went with the copy that was corrected; the other copy stays
    pr.ck_write(str(a), {D: {'price': 107, 'owner': 'y'}}, marks = [{'mark': 'corrects', 'entry': fix}], at = '20200106100000')
    assert read(a, D) == ({'price': 107, 'owner': 'y', 'power': 7}, {})
    # a ring of corrections (by hand) corrects nothing: every copy is there
    for x, y in (('20200110-r1', '20200110-r2'), ('20200110-r2', '20200110-r1')):
        put(a, x, D, '%s: 1\n' % x[-2:])
        put(a, x, 'marks.yaml', 'list:\n- {mark: corrects, entry: %s}\n' % y)
    assert read(a, D)[0] == {'r1': 1, 'r2': 1}


def test_a_person_can_write_beside_a_file_that_does_not_parse(two):
    a, b = two
    put(a, '20200105', F, 'list:\n- {name: price, value: 105\n')
    with pytest.raises(pr.Refused):
        read(a)
    say(a, 'price', 106, ANN, '20200106090000', corrects = '20200105')
    pr.ck_word(str(a), 'skip', entry = '20200105', by = ANN, at = '20200106100000')
    assert read(a) == ({'price': 106}, {})                       # (the import before it was seen: no question)


def test_a_correction_of_an_old_entry_does_not_replace_what_came_later(two):
    a, b = two
    by_import(a, '20200105', {'name': 'price', 'value': 105})
    by_import(a, '20200101-cost', {'name': 'cost', 'value': 5})
    say(a, 'price', 99, ANN, '20200106090000', corrects = '20200101-cost')         # (that entry holds no price)
    assert read(a)[0]['price'] == 105


################################################################ two versions of one file, kept by an exchange
def test_the_versions_of_a_file_are_read_as_one_file(two):
    a, b = two
    v = pr.version_name(F, '20200105160000', '0123456789ab')
    assert pr.version_of(v) == (F, '20200105160000', '0123456789ab') and pr.version_of(F) is None
    by_import(a, '20200105', {'name': 'price', 'value': 106}, {'name': 'power', 'value': 700}, file = v)
    by_import(a, '20200105', {'name': 'price', 'value': 110}, {'name': 'cost', 'value': 5})
    assert read(a) == ({'price': 110, 'power': 700, 'cost': 5}, {'price': [106]})
    pr.ck_word(str(a), 'valid', id = id_of(a, 106), by = ANN, at = '20200106090000')
    assert read(a)[0]['price'] == 106 and read(a)[1] == {}
    (a / 'ck' / '20200105' / v).unlink()                        # one file deleted by hand: the other goes on
    assert read(a) == ({'price': 110, 'cost': 5}, {})


def test_the_versions_of_a_dictionary_are_read_as_one_file(two):
    a, b = two
    put(a, '20200105', pr.version_name(D, '20200105160000', '0123456789ab'), 'price: 106\npower: 700\n')
    put(a, '20200105', D, 'price: 110\ncost: 5\n')
    put(a, '20200105', '_versions.yaml', 'made: by the exchange\n')
    assert read(a, D) == ({'price': 110, 'power': 700, 'cost': 5}, {'price': [106]})
    pr.ck_word(str(a), 'skip', id = id_of(a, 110), by = ANN, at = '20200106090000')
    assert read(a, D) == ({'price': 106, 'power': 700, 'cost': 5}, {})


def versions(art, file, first, second, before, again = ()):
    """A file in two versions, and what the exchange wrote down of them when it knew the version of before: a value that one
    side changed is written over (a value that is left alone on both sides is not). It is said of each version by itself."""
    from cmeta.exchange_data import digits_of_values
    beside = pr.version_name(file, '20200105160000', '0123456789ab')
    put(art, '20200105', beside, first)
    put(art, '20200105', file, second)
    a, b, c = (set(digits_of_values(file, x.encode('utf-8')).values()) for x in (first, second, before))
    over = ((c - a) | (c - b)) - set(again)
    told = {beside: {'over': sorted(over & a)}, file: {'over': sorted(over & b)}}
    put(art, '20200105', '_versions.yaml', ''.join('%s: %s\n' % (json.dumps(k), json.dumps(x)) for k, x in told.items()))
    return beside


def rows(**said):
    return 'list:\n' + ''.join('- %s\n' % json.dumps({'name': k, 'value': v}) for k, v in said.items())


@pytest.mark.parametrize('file,text', [(F, rows), (D, lambda **x: json.dumps(x))], ids = ['records', 'dictionary'])
def test_each_side_changed_another_variable_no_question(two, file, text):
    a, b = two
    before = text(price = 105, power = 500, pue = 1.2)
    beside = versions(a, file, text(price = 106, power = 500, pue = 1.2), text(price = 105, power = 700, pue = 1.2), before)
    assert read(a, file) == ({'price': 106, 'power': 700, 'pue': 1.2}, {})
    # one of the two files deleted by hand: what the other one says counts, all of it
    (a / 'ck' / '20200105' / beside).unlink()
    assert read(a, file) == ({'price': 105, 'power': 700, 'pue': 1.2}, {})


def test_both_sides_changed_one_variable_and_one_side_another(two):
    a, b = two
    versions(a, F, rows(price = 106, power = 500), rows(price = 110, power = 700), rows(price = 105, power = 500))
    assert read(a) == ({'price': 110, 'power': 700}, {'price': [106]})


def test_a_value_written_again_counts_again(two):
    from cmeta.exchange_data import digits_of_values
    a, b = two
    old = digits_of_values(F, rows(price = 105).encode())['price']
    versions(a, F, rows(price = 105), rows(price = 110), rows(price = 105), again = [old])
    assert read(a) == ({'price': 110}, {'price': [105]})


def test_a_word_of_a_person_stands_above_what_the_exchange_wrote_down(two):
    a, b = two
    versions(a, F, rows(price = 105), rows(price = 110), rows(price = 105))
    assert read(a) == ({'price': 110}, {})
    pr.ck_word(str(a), 'valid', id = id_of(a, 105), by = ANN, at = '20200106090000')
    assert read(a) == ({'price': 105}, {})
    pr.ck_word(str(a), 'unskip', id = id_of(a, 105), by = ANN, at = '20200106100000')
    pr.ck_word(str(a), 'skip', id = id_of(a, 110), by = ANN, at = '20200106110000')
    assert read(a) == ({'price': 105}, {})                      # the changed value is wrong: the one of before is there


def test_a_variable_that_one_side_took_out_is_not_lost(two):
    a, b = two
    versions(a, F, rows(price = 105, cost = 5), rows(price = 106), rows(price = 105, cost = 5))
    assert read(a) == ({'price': 106, 'cost': 5}, {})


@pytest.mark.parametrize('text', ['', '[1, 2]', '{', '"facts.yaml": 5', '"facts.yaml": {over: 7}', '"facts.yaml": {over: [zz]}'])
def test_a_list_of_the_exchange_that_says_nothing_costs_a_question_alone(two, text):
    a, b = two
    versions(a, F, rows(price = 105), rows(price = 110), rows(price = 105))
    put(a, '20200105', '_versions.yaml', text)
    assert read(a) == ({'price': 110}, {'price': [105]})


def test_a_file_of_a_person_called_versions_is_data_like_any_other(two):
    a, b = two
    put(a, '20200105', 'versions.yaml', 'cuda: 13.2\n')
    put(a, '20200105', '_versions.yaml', '{}\n')
    assert read(a, 'versions.yaml') == ({'cuda': 13.2}, {}) and '_versions.yaml' not in pr.state(str(a), 'now')['snapshots']


################################################################ random stories: several copies, several people
def story(seed, place):
    """People write, decide and exchange in any order. After everybody got everything:
    - every copy gives one answer, and no entry was lost;
    - two values that nobody decided between are never silent;
    - whoever writes then ends the question."""
    g = random.Random(seed)
    arts = [place / str(n) / 'demo.dc' / 'x' for n in range(g.randint(2, 3))]
    for a in arts:
        by_import(a, '20200101', {'name': 'a', 'value': 0, 'source': 'import'}, {'name': 'b', 'value': 0, 'source': 'import'})
    t, words = 0, 0
    clock = lambda: '202001%02d%02d%02d00' % (2 + t // 1440, t // 60 % 24, t % 60)
    for n in range(g.randint(4, 14)):
        t += g.randint(1, 90)
        a, k = g.choice(arts), g.random()
        if k < .55:
            say(a, g.choice('ab'), g.randint(1, 4), g.choice((ANN, BEN, EVE)), clock())
        elif k < .7:
            held = [i for e in pr._timeline(str(a), 'now', pr.NOW, 'ck')[0] for f, r, i in pr._held(e)]
            try:
                pr.ck_word(str(a), g.choice(('valid', 'skip', 'unskip')), id = g.choice(held), by = ANN, at = clock())
                words += 1
            except pr.Refused:
                pass
        elif k < .75:
            by_import(a, clock()[:8] + '-' + clock()[8:] + '-import%d' % n, {'name': g.choice('ab'), 'value': g.randint(1, 4), 'source': 'import'})
        else:
            exchange(*g.sample(arts, 2))
    every = set().union(*(os.listdir(str(a / 'ck')) for a in arts))
    for _ in arts:
        for x, y in zip(arts, arts[1:]):
            exchange(x, y)
    got = [read(a) for a in arts]
    assert all(x == got[0] for x in got), seed
    assert all(set(os.listdir(str(a / 'ck'))) == every for a in arts), seed

    said = {}
    for e in pr._timeline(str(arts[0]), 'now', pr.NOW, 'ck')[0]:
        for f, r, i in pr._held(e):
            if isinstance(r.get('saw'), list):
                said.setdefault(r['name'], {})[i] = r
    for name, rs in said.items():
        seen = {i for r in rs.values() for i in r['saw']}
        stand = {r['value'] for i, r in rs.items() if i not in seen}
        if not words and len(stand) > 1:
            assert got[0][1].get(name), (seed, name, stand)
    t += 100
    for name in 'ab':
        say(arts[0], name, 9, EVE, clock())
    assert read(arts[0]) == ({'a': 9, 'b': 9}, {}), seed
    return bool(got[0][1])


def test_random_stories(tmp_path):
    n = int(os.environ.get('CMETA_TEST_STORIES', '60'))
    first = int(os.environ.get('CMETA_TEST_STORIES_FROM', '0'))
    asked = 0
    for seed in range(first, first + n):
        asked += story(seed, tmp_path / str(seed))
        shutil.rmtree(str(tmp_path / str(seed)))
    assert asked > n // 10                                       # (the stories do hold questions)
