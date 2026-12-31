"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Several people and one artifact, at the edges: values that begin on another day than the one they were written on, words
about values that were decided or replaced already, corrections of corrections, clocks that differ, entries of one name
on two copies, and what a person is told. The plain cases are in test_ck_several_people.py.

    python -m pytest test_ck_people_at_the_edges.py -q -p no:cacheprovider
"""

import errno
import io
import itertools
import json
import os
import shutil
import sys

import pytest

from cmeta import protected as pr
from test_ck_several_people import ANN, BEN, D, EVE, F, by_import, exchange, id_of, put, read, say, two  # noqa: F401


@pytest.fixture
def clock(monkeypatch):
    now = {'at': '20200601120000'}
    monkeypatch.setattr(pr, '_utc_now', lambda: now['at'])
    monkeypatch.setattr(pr, 'ck_day', lambda: now['at'][:8])
    return now


def word(art, what, value, by, at, name = 'price'):
    return pr.ck_word(str(art), what, id = id_of(art, value, name), by = by, at = at)


################################################################ a value that begins on another day
def test_a_planned_value_is_not_lost_when_somebody_writes_what_holds_today(two, clock):
    a, _ = two
    pr.ck_say(str(a), F, {'name': 'price', 'value': 200, 'start_date': '20220101'}, ANN, at = '20200301090000')
    say(a, 'price', 110, BEN, '20200401090000')                     # Ben saw the plan too: it says nothing about today
    assert read(a, as_at = '20200701') == ({'price': 110}, {})
    assert read(a, as_at = '20220701') == ({'price': 200}, {})      # the plan takes over on its day, and nobody is asked


def test_a_new_plan_for_that_time_replaces_the_plan(two, clock):
    a, _ = two
    pr.ck_say(str(a), F, {'name': 'price', 'value': 200, 'start_date': '20220101'}, ANN, at = '20200301090000')
    pr.ck_say(str(a), F, {'name': 'price', 'value': 210, 'start_date': '20220101'}, BEN, at = '20200401090000')
    assert read(a, as_at = '20200701') == ({'price': 100}, {}) and read(a, as_at = '20220701') == ({'price': 210}, {})


def test_plans_written_in_another_order_than_they_begin(two, clock):
    a, _ = two
    pr.ck_say(str(a), F, {'name': 'price', 'value': 300, 'start_date': '20230101'}, ANN, at = '20200301090000')
    pr.ck_say(str(a), F, {'name': 'price', 'value': 200, 'start_date': '20220101'}, ANN, at = '20200301091000')
    assert [read(a, as_at = d) for d in ('20210701', '20220701', '20230701')] == [({'price': v}, {}) for v in (100, 200, 300)]


def test_a_value_dated_back_beside_one_that_its_writer_had_not_seen_is_a_question(two):
    a, b = two
    say(a, 'price', 110, BEN, '20200301090000')
    pr.ck_say(str(b), F, {'name': 'price', 'value': 106, 'start_date': '20200201'}, ANN, at = '20200302090000')
    exchange(a, b)
    assert read(a, as_at = '20200401') == ({'price': 110}, {'price': [106]})
    assert read(a, as_at = '20200215') == ({'price': 106}, {})


def test_a_day_that_begins_ends_the_silence_about_a_question(two, clock):
    """No question today is no question today: two plans of two people meet on the day they begin."""
    a, b = two
    for art, v, who in ((a, 200, ANN), (b, 210, BEN)):
        pr.ck_say(str(art), F, {'name': 'price', 'value': v, 'start_date': '20220101'}, who, at = '20200301090000' if who == ANN else '20200301091000')
    exchange(a, b)
    assert pr.open_of(str(a)) == [] and not pr.may_wait(str(a))
    clock['at'] = '20220102090000'
    assert pr.may_wait(str(a)) and [o['record'] for o in pr.open_of(str(a))] == ['facts.yaml:price']


def test_a_read_that_names_no_day_uses_no_plan_where_a_person_wrote(two, clock):
    a, _ = two
    pr.ck_say(str(a), F, {'name': 'price', 'value': 200, 'start_date': '20220101'}, ANN, at = '20200301090000')
    say(a, 'price', 110, BEN, '20200401090000')
    assert [r['value'] for r in pr.records(str(a))] == [110]        # what a program reads that thinks of no day
    clock['at'] = '20220102090000'
    assert [r['value'] for r in pr.records(str(a))] == [200]


def test_where_imports_alone_wrote_a_read_without_a_day_is_as_before(two, clock):
    a, _ = two
    by_import(a, '20200301', {'name': 'price', 'value': 200, 'start_date': '20220101', 'source': 'import'})
    assert [r['value'] for r in pr.records(str(a))] == [200] and [r['value'] for r in pr.records(str(a), '20200601')] == [100]


def test_a_correction_of_a_plan_in_a_dictionary_is_a_plan(two, clock):
    a, _ = two
    put(a, '20200102', 'deal.json', '{"price": 100}')
    e = pr.ck_say(str(a), 'deal.json', {'name': 'price', 'value': 200, 'start_date': '20220101'}, ANN, at = '20200301090000')
    say(a, 'price', 205, ANN, '20200302090000', file = 'deal.json', corrects = e)
    assert pr.snapshots(str(a))['deal.json']['data'] == pr.snapshots(str(a), '20200601')['deal.json']['data'] == {'price': 100}
    assert pr.snapshots(str(a), '20220601')['deal.json']['data'] == {'price': 205}


@pytest.mark.parametrize('file', [None, 'facts'])
def test_the_moments_of_a_read_without_a_day_give_the_same_answer_later(two, clock, file):
    """... and a plan is not used before its day, also where an import holds it, once people write into the artifact."""
    a, _ = two
    by_import(a, '20200301', {'name': 'power', 'value': 700, 'start_date': '20220101', 'source': 'import'})
    assert sorted(r['value'] for r in pr.records(str(a))) == [100, 700]             # imports alone: everything that is there, as ever
    pr.ck_say(str(a), F, {'name': 'price', 'value': 200, 'start_date': '20220101'}, ANN, at = '20200301090000')
    st = pr.state(str(a), file = file)
    assert [r['value'] for r in st['records']] == [100] and st['as_at'] == '20200601235959'
    clock['at'] = '20220601090000'
    again = pr.state(str(a), st['as_at'], st['known_at'], file)
    assert [r['value'] for r in again['records']] == [100] and again['hash'] == st['hash']


def test_a_correction_of_a_plan_replaces_that_plan(two, clock):
    a, _ = two
    e = pr.ck_say(str(a), F, {'name': 'price', 'value': 200, 'start_date': '20220101'}, ANN, at = '20200301090000')
    say(a, 'price', 205, BEN, '20200401090000', corrects = e)
    assert read(a, as_at = '20220701') == ({'price': 205}, {}) and read(a, as_at = '20200701') == ({'price': 100}, {})


@pytest.mark.parametrize('ann,ben', [('20200201', '20200201'), ('20200201', '20200215'), ('20200215', '20200201')])
def test_right_about_values_that_name_their_day(two, ann, ben):
    a, b = two
    pr.ck_say(str(a), F, {'name': 'price', 'value': 106, 'start_date': ann}, ANN, at = '20200301090000')
    pr.ck_say(str(b), F, {'name': 'price', 'value': 110, 'start_date': ben}, BEN, at = '20200301100000')
    exchange(a, b)
    for v in (106, 110, 106):
        word(a, 'valid', v, EVE, '20200302090000')
        assert read(a, as_at = '20200401') == ({'price': v}, {})


@pytest.mark.skipif(sys.platform != 'win32', reason = 'only Windows refuses to open a file that is being put in place')
def test_a_file_that_was_written_this_moment_is_waited_for_and_an_older_one_is_not(two, monkeypatch):
    a, _ = two
    e = say(a, 'price', 106, ANN, '20200105090000')
    path, real, asked = str(a / 'ck' / e / F), pr._entry_read, []

    def refused(p):
        if p == path:
            asked.append(p)
            if len(asked) % 4:
                raise PermissionError(errno.EACCES, 'Permission denied', p)
        return real(p)

    monkeypatch.setattr(pr, '_entry_read', refused)
    assert read(a) == ({'price': 106}, {}) and len(asked) == 4
    os.utime(path, (1.6e9, 1.6e9))
    with pytest.raises(PermissionError):
        read(a)
    assert len(asked) == 5


################################################################ words about what was decided or replaced
def test_right_is_said_again_when_somebody_wrote_beside_it(two):
    a, b = two
    c = a.parent / 'third'
    shutil.copytree(str(a), str(c))
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(a, 'valid', 106, ANN, '20200106090000')
    say(c, 'price', 120, EVE, '20200107090000')                     # (this copy holds neither of them)
    exchange(a, c)
    assert read(a) == ({'price': 106}, {'price': [120]})
    word(a, 'valid', 106, ANN, '20200108090000')
    assert read(a) == ({'price': 106}, {})
    with pytest.raises(pr.Refused):                                 # and once more says nothing new
        word(a, 'valid', 106, ANN, '20200109090000')


def test_right_about_a_value_that_was_replaced_says_what_to_do(two):
    a, _ = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(a, 'price', 110, BEN, '20200106090000')
    with pytest.raises(pr.Refused, match = r'110 \(ben\) was written later, .* write it as a new one'):
        word(a, 'valid', 106, ANN, '20200107090000')
    assert read(a) == ({'price': 110}, {})


def test_two_people_say_right_about_two_values_and_neither_knew(two):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(a, 'valid', 106, ANN, '20200106090000')
    word(b, 'valid', 110, BEN, '20200106100000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 110}, {'price': [106]})
    word(a, 'valid', 106, EVE, '20200107090000')                    # somebody who sees both words decides
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 106}, {})


def crossed(two, first, second):
    """Two values, two people, and two words of which neither writer knew the other's."""
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(a, first[0], first[1], ANN, '20200106090000')
    word(b, second[0], second[1], BEN, '20200106100000')
    exchange(a, b)
    return a, b


@pytest.mark.parametrize('first,second', [(('valid', 106), ('skip', 106)), (('skip', 106), ('valid', 106)), (('skip', 106), ('skip', 110))])
def test_words_that_contradict_each_other_decide_nothing(two, first, second):
    a, b = crossed(two, first, second)
    assert read(a) == read(b) == ({'price': 110}, {'price': [106]})             # the later value, and still a question
    word(a, 'skip', 106, EVE, '20200107090000')                                 # somebody who sees both words
    assert read(a) == ({'price': 110}, {})
    exchange(a, b)
    assert read(b) == ({'price': 110}, {})


def test_words_that_contradict_each_other_are_taken_back_together(two):
    a, b = crossed(two, ('valid', 106), ('skip', 106))
    word(a, 'unskip', 106, EVE, '20200107080000')
    assert read(a) == ({'price': 110}, {'price': [106]})
    word(a, 'valid', 106, EVE, '20200107090000')
    assert read(a) == ({'price': 106}, {})


@pytest.mark.parametrize('order', list(itertools.permutations(range(4))))
def test_two_people_who_both_reject_both_values(two, order):
    """Whatever the clocks say about the order of the words: each of the two had said it of both values."""
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    at = ['202001060%d0000' % (n + 1) for n in order]
    word(a, 'skip', 106, ANN, at[0])
    word(a, 'skip', 110, ANN, at[1])
    word(b, 'skip', 106, BEN, at[2])
    word(b, 'skip', 110, BEN, at[3])
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 100}, {})


def test_a_word_of_somebody_who_saw_one_value_alone(two):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(b, a)                                      # (both hold both)
    word(b, 'skip', 110, BEN, '20200106080000')
    e = sorted(p for p in (b / 'ck').iterdir())[-1]     # as if Ben had 110 alone: nothing stood beside it for this word
    text = (e / 'marks.yaml').read_text(encoding = 'utf-8')
    data = json.loads(json.dumps(__import__('yaml').safe_load(text)))
    assert data['list'][0]['beside'] == [id_of(a, 106)]
    data['list'][0]['beside'] = []
    (e / 'marks.yaml').write_text(json.dumps(data), encoding = 'utf-8')
    word(a, 'skip', 106, ANN, '20200106090000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 110}, {'price': [106]})


def test_right_against_wrong_about_the_only_value(two):
    """Beside it stands what would stand without it."""
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    exchange(a, b)
    word(a, 'valid', 106, ANN, '20200106090000')
    word(b, 'skip', 106, BEN, '20200106100000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 106}, {'price': [100]})
    word(b, 'valid', 100, EVE, '20200107090000')
    assert read(b) == ({'price': 100}, {})


@pytest.mark.parametrize('words', [('valid', 'skip', 'valid'), ('skip', 'valid', 'skip')])
def test_a_third_word_by_somebody_who_knew_neither_decides_nothing(two, words):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    c = a.parent / 'third'
    shutil.copytree(a, c)
    for n, (x, w, who) in enumerate(zip((a, b, c), words, (ANN, BEN, EVE))):
        word(x, w, 106, who, '2020010609%02d00' % n)
    exchange(a, b)
    exchange(a, c)
    exchange(a, b)
    assert read(a) == read(b) == read(c) == ({'price': 110}, {'price': [106]})


@pytest.mark.parametrize('last', ['confirmed', 'the other one', 'a new value'])
def test_a_new_value_and_a_word_whose_writers_knew_nothing_of_each_other(two, last):
    """Ann says that 106 is right; Ben, who had seen 106 and 110 but not her word, writes 120: both stand, and whoever
    sees that decides with one word."""
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(a, 'valid', 106, ANN, '20200106090000')
    say(b, 'price', 120, BEN, '20200106100000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 106}, {'price': [120]})
    if last == 'a new value':
        say(b, 'price', 130, EVE, '20200107090000')                             # (it says which words were there: `knew`)
        assert read(b) == ({'price': 130}, {})
    else:
        word(b, 'valid', 106 if last == 'confirmed' else 120, EVE, '20200107090000')
        assert read(b) == ({'price': 106 if last == 'confirmed' else 120}, {})
    exchange(a, b)
    assert read(a) == read(b)


def test_a_new_value_by_somebody_who_knew_the_word_replaces_the_right_one(two):
    a, _ = two
    say(a, 'price', 106, ANN, '20200105090000')
    e = word(a, 'valid', 106, BEN, '20200106090000')[0]
    say(a, 'price', 120, EVE, '20200107090000')
    assert read(a) == ({'price': 120}, {})
    assert next(r for r in pr.records(str(a)) if r['name'] == 'price')['knew'] == [e]


def test_a_correction_by_a_stranger_brings_back_nothing_that_was_decided(two):
    """106 right (Ann), 120 by somebody who did not know it: asked - and 120 is right, says one who knew all of it. Then
    somebody who has 120, but none of the words, corrects it to 125: 125 counts, and 106 stays set aside."""
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    exchange(a, b)
    word(a, 'valid', 106, ANN, '20200106090000')
    e = say(b, 'price', 120, BEN, '20200106100000')
    c = a.parent / 'third'
    shutil.copytree(b, c)
    exchange(a, b)
    assert read(a) == ({'price': 106}, {'price': [120]})
    word(a, 'valid', 120, EVE, '20200107090000')
    assert read(a) == ({'price': 120}, {})
    say(c, 'price', 125, BEN, '20200107100000', corrects = e)
    exchange(a, c)
    assert read(a) == read(c) == ({'price': 125}, {})


@pytest.mark.parametrize('then', ['right', 'the other', 'new'])
@pytest.mark.parametrize('later', ['a person', 'an import'])
def test_a_correction_that_was_said_to_be_right_is_not_passed_over(two, later, then):
    """110 is there. Somebody who saw it writes 120, or an import brings it; somebody else corrects 110 to 118 and says
    that 118 is right: neither knew of the other, so both stand, and 118 is used until somebody decides."""
    a, b = two
    e = say(a, 'price', 110, ANN, '20200105090000')
    exchange(a, b)
    say(b, 'price', 118, BEN, '20200106090000', corrects = e)
    word(b, 'valid', 118, BEN, '20200106100000')
    if later == 'a person':
        say(a, 'price', 120, ANN, '20200106080000')
    else:
        by_import(a, '20200107', {'name': 'price', 'value': 120, 'source': 'import'})
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 118}, {'price': [120]})
    if then == 'new':
        say(a, 'price', 130, EVE, '20200108090000')
    else:
        word(a, 'valid', 118 if then == 'right' else 120, EVE, '20200108090000')
    assert read(a) == ({'price': {'right': 118, 'the other': 120, 'new': 130}[then]}, {})


def test_a_correction_without_a_word_stands_at_the_place_of_what_it_corrects(two):
    a, b = two
    e = say(a, 'price', 110, ANN, '20200105090000')
    exchange(a, b)
    say(b, 'price', 118, BEN, '20200106090000', corrects = e)
    say(a, 'price', 120, ANN, '20200106080000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 120}, {})


def test_a_value_that_does_not_say_which_words_its_writer_knew_replaces_what_it_saw(two):
    a, _ = two
    old = say(a, 'price', 106, ANN, '20200105090000')
    word(a, 'valid', 106, ANN, '20200106090000')
    put(a, '20200107-090000', F, json.dumps({'list': [{'name': 'price', 'value': 120, 'by': BEN, 'at': 'x', 'saw': [id_of(a, 106)]}]}))
    assert old and read(a) == ({'price': 120}, {})
    assert json.loads(json.dumps(pr.records(str(a))[0].get('knew'))) is None
    say(a, 'price', 130, EVE, '20200108090000')
    assert len(pr.records(str(a))[0]['knew']) == 1


@pytest.mark.parametrize('read_with', ['state', 'snapshots'])
def test_the_only_value_of_a_dictionary_is_asked_about_by_every_reader(two, read_with):
    a, b = two
    put(a, '20200102', 'deal.json', '{"owner": "x"}')
    e = say(a, 'price', 106, ANN, '20200105090000', file = 'deal.json')
    exchange(a, b)
    for x, w, who in ((a, 'valid', ANN), (b, 'skip', BEN)):
        pr.ck_word(str(x), w, entry = e, name = 'price', by = who, at = '20200106090000' if w == 'valid' else '20200106100000')
    exchange(a, b)
    before = pr.set_open({})
    try:
        getattr(pr, read_with)(str(a))
        rows = pr.open_values()
    finally:
        pr.set_open(before)
    assert [(r['record'], r['used']['value'], r['others'][0]['gone']) for r in rows] == [('deal.json:price', 106, True)]


def test_a_right_by_somebody_who_knows_every_word_ends_the_question(two):
    """Three values; two people called one of them wrong each, and neither knew of the other. 110 is left; whoever says
    that it is right brings back nothing."""
    a, b = two
    c = a.parent / 'third'
    shutil.copytree(a, c)
    for x, v, who, at in ((a, 106, ANN, '09'), (b, 110, BEN, '10'), (c, 120, EVE, '11')):
        say(x, 'price', v, who, '20200105%s0000' % at)
    for x, y in ((a, b), (a, c), (a, b)):
        exchange(x, y)
    assert read(a) == read(b) == ({'price': 120}, {'price': [110, 106]})
    word(a, 'skip', 120, ANN, '20200106090000')
    word(b, 'skip', 106, EVE, '20200106100000')
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 110}, {})
    word(a, 'valid', 110, BEN, '20200107090000')
    assert read(a) == ({'price': 110}, {})


def test_the_only_value_right_for_one_and_wrong_for_another(two):
    """There is no other value to show, and it is a question all the same."""
    a, b = two
    say(a, 'power', 700, ANN, '20200105090000')
    exchange(a, b)
    word(a, 'valid', 700, ANN, '20200106090000', 'power')
    e = word(b, 'skip', 700, BEN, '20200106100000', 'power')[0]
    assert 'power' not in read(b)[0]
    exchange(a, b)
    row = pr.state(str(a))['open']
    assert [(r['record'], r['used']['value'], r['others']) for r in row] == [
        ('facts.yaml:power', 700, [{'id': '', 'entry': e, 'file': F, 'value': None, 'gone': True, 'by': BEN, 'at': pr._said_at('20200106100000')}])]
    assert pr.open_of(str(a)) and pr.may_wait(str(a))
    with pytest.raises(pr.Refused, match = 'power'):
        pr.state(str(a), strict = True)
    word(b, 'skip', 700, EVE, '20200107090000', 'power')
    assert 'power' not in read(b)[0] and not pr.state(str(b))['open']
    word(a, 'valid', 700, EVE, '20200107090000', 'power')
    assert read(a)[0]['power'] == 700 and not pr.state(str(a))['open']


def test_how_the_console_asks_about_the_only_value(two, capsys):
    a, b = two
    say(a, 'power', 700, ANN, '20200105090000')
    exchange(a, b)
    word(a, 'valid', 700, ANN, '20200106090000', 'power')
    word(b, 'skip', 700, BEN, '20200106100000', 'power')
    exchange(a, b)
    pr.say_open(pr.open_of(str(a)), used = False)
    said = capsys.readouterr().out
    assert 'power = 700 (ann, ' in said and 'also no longer there (ben, ' in said and '--right   (or --wrong)' in said


def test_right_sets_aside_what_stands_behind_the_other_value_too(two):
    """101, replaced by 106; 106 and 110 stand beside each other, and each was called wrong by somebody. Whoever says
    that 110 is right is not asked about 101 next."""
    a, b = two
    say(a, 'price', 101, ANN, '20200104090000')
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(b, 'skip', 106, BEN, '20200106090000')
    word(a, 'skip', 110, ANN, '20200106100000')
    exchange(a, b)
    assert read(a) == ({'price': 110}, {'price': [106]})
    word(a, 'valid', 110, EVE, '20200107090000')
    assert read(a) == ({'price': 110}, {})


@pytest.mark.parametrize('how', ['entry', 'name'])
def test_a_word_about_a_whole_entry_or_a_name_goes_by_the_same_rule(two, how):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    e = say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(b, 'skip', 106, BEN, '20200106090000')
    pr.ck_word(str(a), 'skip', entry = e, by = ANN, at = '20200106100000', **({'name': 'price'} if how == 'name' else {}))
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 110}, {'price': [106]})


def test_all_wrong_by_people_who_knew_leaves_the_one_before(two):
    a, _ = crossed(two, ('skip', 106), ('skip', 110))
    word(a, 'skip', 106, EVE, '20200107090000')
    word(a, 'skip', 110, EVE, '20200107100000')
    assert read(a) == ({'price': 100}, {})


def test_words_that_agree_are_one_word(two):
    a, b = crossed(two, ('valid', 106), ('skip', 110))
    assert read(a) == read(b) == ({'price': 106}, {})


def test_a_word_of_a_machine_whose_clock_is_ahead_stops_nobody(two):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(a, 'valid', 106, ANN, '20200106100000')                    # ten minutes ahead
    word(a, 'valid', 110, BEN, '20200106095500')
    assert read(a) == ({'price': 110}, {})


@pytest.mark.parametrize('odd', [5, 'x', {'a': 1}, [5], None])
def test_a_mark_that_a_hand_made_stops_no_read(two, odd):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    for n, (v, w) in enumerate([(106, 'valid'), (110, 'valid'), (106, 'skip')]):
        e = next(e['name'] for e in pr._timeline(str(a), 'now', pr.NOW, 'ck')[0] for f, r, i in pr._held(e) if r['value'] == v)
        put(a, '20200107-09000%d' % n, 'marks.yaml', json.dumps({'list': [
            {'mark': w, 'entry': e, 'id': id_of(a, v), 'knew': odd, 'over': odd, 'beside': odd}]}))
    assert read(a)[0] == {'price': 110}


def test_a_word_is_the_last_one_also_when_the_clock_of_its_machine_is_behind(two):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(a, 'valid', 106, ANN, '20200106120000')
    word(a, 'unskip', 106, BEN, '20200106113000')
    assert read(a) == ({'price': 110}, {'price': [106]})


def test_the_words_of_two_entries_of_one_name_both_count(two):
    """An exchange keeps both marks files where two people wrote in one second."""
    a, _ = two
    put(a, '20200102', D, 'x: 1\ny: 1\n')
    text = json.dumps({'list': [{'mark': 'set', 'file': D, 'name': 'x', 'value': 2, 'by': ANN, 'at': '2020-01-05T09:00:00Z', 'saw': []}]})
    put(a, '20200105-090000', 'marks.yaml', text)
    put(a, '20200105-090000', 'marks~20200106-090000-0123456789ab.yaml', text.replace('"x"', '"y"').replace(ANN, BEN))
    assert read(a, D)[0] == {'x': 2, 'y': 2}
    assert pr.state(str(a), 'now')['problems'] == [] and not any('marks' in r['_file'] for r in pr.state(str(a), 'now')['records'])


################################################################ imports
def test_an_import_of_a_dictionary_said_to_be_wrong_leaves_what_a_person_wrote(two):
    a, _ = two
    put(a, '20200102', D, 'x: 1\ny: 1\n')
    say(a, 'y', 7, ANN, '20200105090000', file = D)
    pr.ck_word(str(a), 'skip', '20200102', by = BEN, at = '20200106090000')
    assert read(a, D)[0] == {'y': 7}


def test_an_import_says_what_only_an_import_had_replaced(two):
    a, _ = two
    by_import(a, '20200201', {'name': 'price', 'value': 90, 'source': 'import'})
    say(a, 'price', 95, ANN, '20200205090000')                      # Ann saw 90, never 100
    by_import(a, '20200301', {'name': 'price', 'value': 90, 'source': 'import'})
    assert read(a) == ({'price': 95}, {})                           # what she had replaced, said again
    by_import(a, '20200401', {'name': 'price', 'value': 100, 'source': 'import'})
    assert read(a) == ({'price': 100}, {'price': [95]})             # the source says something else now


def test_an_import_does_not_replace_an_import_that_a_person_said_is_right(two):
    a, _ = two
    say(a, 'price', 95, ANN, '20200105090000')
    by_import(a, '20200201', {'name': 'price', 'value': 90, 'source': 'import'})
    word(a, 'valid', 90, BEN, '20200202090000')
    by_import(a, '20200301', {'name': 'price', 'value': 91, 'source': 'import'})
    assert read(a) == ({'price': 90}, {'price': [91]})


################################################################ corrections
def test_a_correction_of_a_correction_keeps_the_first_place(two):
    a, _ = two
    e1 = say(a, 'price', 106, ANN, '20200105090000')
    say(a, 'price', 110, BEN, '20200106090000')
    e2 = say(a, 'price', 105, ANN, '20200107090000', corrects = e1)
    say(a, 'price', 104, ANN, '20200108090000', corrects = e2)
    assert read(a) == ({'price': 110}, {}) and read(a, as_at = '20200105') == ({'price': 104}, {})


def test_a_correction_of_the_value_that_was_said_to_be_right(two):
    a, b = two
    e = say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(a, 'valid', 106, BEN, '20200106090000')
    say(a, 'price', 105, ANN, '20200107090000', corrects = e)
    assert read(a) == ({'price': 105}, {})                          # what the word set aside is not asked again


def test_a_correction_by_somebody_who_did_not_know_the_word(two):
    a, b = two
    e = say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    word(a, 'valid', 106, ANN, '20200106090000')
    say(b, 'price', 105, BEN, '20200107090000', corrects = e)
    exchange(a, b)
    assert read(a) == read(b) == ({'price': 105}, {})               # 110 was set aside, and stays so


def test_the_file_that_is_there_is_the_one_that_is_meant(two):
    a, _ = two
    put(a, '20200102', 'notes.json', json.dumps([{'name': 'x', 'value': 1}]))
    assert pr.ck_file(str(a), 'notes') == 'notes.json' and pr.ck_file(str(a), 'facts') == F
    assert pr.ck_file(str(a), 'new') == 'new.yaml' and pr.ck_file(str(a), 'notes.yaml') == 'notes.yaml'
    assert pr.ck_file(str(a), 'notes', corrects = '20200102') == 'notes.json'
    with pytest.raises(pr.Refused, match = 'holds no file facts to correct: it holds notes.json'):
        pr.ck_file(str(a), 'facts', corrects = '20200102')


def test_a_correction_of_a_variable_of_a_dictionary_finds_its_file(two):
    a, _ = two
    put(a, '20200102', 'deal.json', '{"stage": "open", "owner": "x"}')
    e = say(a, 'stage', 'signed', ANN, '20200105090000', file = pr.ck_file(str(a), 'deal'))
    f = pr.ck_file(str(a), 'deal', corrects = e)
    assert f == 'deal.json'
    say(a, 'stage', 'lost', ANN, '20200106090000', file = f, corrects = e)
    assert read(a, f) == ({'stage': 'lost', 'owner': 'x'}, {})


@pytest.mark.parametrize('later', ['list:\n', '{}\n', 'stage: open\n'])
def test_a_later_file_of_another_form_takes_no_value_of_a_person_away(two, later):
    a, _ = two
    say(a, 'price', 106, ANN, '20200105090000')
    put(a, '20200201', F, later)
    assert [r['value'] for r in pr.records(str(a), '20200301')] == [106]
    say(a, 'price', 107, BEN, '20200302090000')                     # and the next one goes on as the variable was
    assert [r['value'] for r in pr.records(str(a), '20200303')] == [107]
    assert 'price' not in (pr.snapshots(str(a), '20200303').get(F) or {'data': {}})['data']


def test_a_record_beside_a_dictionary_of_the_same_file_is_a_variable_of_it(two):
    """Ben's copy did not hold the dictionary yet when he wrote one variable of that file."""
    a, b = two
    put(a, '20200201', D, 'stage: open\nowner: x\n')
    say(b, 'stage', 'signed', BEN, '20200202100000', file = D)
    exchange(a, b)
    assert read(a, D)[0] == read(b, D)[0] == {'stage': 'signed', 'owner': 'x'}


################################################################ what is compared and what is said
def test_a_number_is_the_same_number(two):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 106.0, BEN, '20200105140000')
    exchange(a, b)
    assert read(a)[1] == {}


def test_a_warning_never_stops_a_command(two, monkeypatch):
    """A console that does not know the letters of a name."""
    a, b = two
    say(a, 'price', 106, '\u5f20\u4f1f,00000000000000a1', '20200105090000')
    say(b, 'price', 110, 'Fran\u00e7ois,00000000000000b2', '20200105140000')
    exchange(a, b)
    out = io.TextIOWrapper(io.BytesIO(), encoding = 'cp1252')
    monkeypatch.setattr(sys, 'stdout', out)
    pr.say_open(pr.open_of(str(a)))
    out.flush()
    said = out.buffer.getvalue().decode('cp1252')
    assert 'Fran\u00e7ois' in said and '\\u5f20\\u4f1f' in said and '106' in said


def test_what_is_gone_is_said_in_words(two, capsys):
    a, _ = two
    put(a, '20200102', D, 'x: 1\ny: 1\n')
    say(a, 'y', 7, ANN, '20200105090000', file = D)
    put(a, '20200201', D, 'x: 1\n')
    o = [x for x in pr.open_of(str(a)) if x['record'].endswith(':y')][0]
    assert o['used']['gone'] is True and o['used']['value'] is None and o['others'][0]['value'] == 7
    pr.say_open([o])
    assert 'y = no longer there' in capsys.readouterr().out


def test_a_look_at_another_moment_is_not_remembered_for_today(two, clock):
    a, b = two
    say(a, 'price', 106, ANN, '20200105090000')
    say(b, 'price', 110, BEN, '20200105140000')
    exchange(a, b)
    before = pr.set_known('20200102')
    try:
        assert pr.open_of(str(a)) == []
    finally:
        pr.set_known(before)
    assert pr.may_wait(str(a)) and len(pr.open_of(str(a))) == 1


def test_the_kept_look_names_nothing(two, tmp_path):
    a, _ = two
    kept = tmp_path / 'kept.json'
    pr.look_over([str(a)], str(kept))
    text = kept.read_text(encoding = 'utf-8')
    assert len(json.loads(text)) >= 1 and 'north' not in text and 'demo' not in text


@pytest.mark.parametrize('value', ['0001-01-01T00:00+05:00', '9999-12-31T23:00-05:00'])
def test_a_moment_outside_the_calendar_is_refused_in_words(value):
    with pytest.raises(ValueError, match = 'calendar'):
        pr.moment(value)
