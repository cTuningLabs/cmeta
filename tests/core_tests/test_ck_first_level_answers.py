"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The first level of dated records read by this reader: for whoever uses no new word, the answers are the ones that an
engine with the first level alone gave - to the letter, but for the keys that were added. Where the answers are
others ON PURPOSE, the class of artifacts is named here with its reason.

data/ck_first_level_answers.json holds made-up artifacts of the first level (a folder per day, records with a
start_date, snapshots - no marks, no corrections, no times), each with a class, and what the first level answered
for 1,680 reads of them (entries, records, planned records, snapshots - as of eight dates). It was made once by
data/make_ck_first_level_answers.py, which holds the seed; it is not made anew when the engine changes.

No cMeta home is needed: one process, pytest's temporary folder.

    python -m pytest test_ck_first_level_answers.py -q -p no:cacheprovider
"""

import json
import pathlib

import pytest

from cmeta import protected as pr

DATA = pathlib.Path(__file__).parent / 'data' / 'ck_first_level_answers.json'

# an entry says more than it did: when it was written, where it stands, what it corrects
ADDED_TO_AN_ENTRY = ('written', 'place', 'corrects')

# the classes whose every answer is the first level's
THE_SAME = ('plain', 'one day', 'twice', 'keys')

# the classes with a start_date: the first level's answers are what a read of that day gave (known_at = as_at)
WITH_A_START = ('starts later', 'starts anywhere', 'odd starts')

# the classes that give other answers on purpose, each with its reason
ON_PURPOSE = {
    'starts anywhere': 'a fact that was written down late - an entry of a later day, a start_date before it - counts '
                       'for a read with no new word: the default is what is known today',
    'time tags': 'four or six digits after the day and a dash that are a time of day ARE the time the entry was '
                 'written: it then stands after the entries of that day that carry no time',
    'marks file': 'marks.yaml is the engine\'s own file of an entry: it is not read as records or as a snapshot',
    'twice, with dates': 'of several records of one name in one file the one with the latest start_date that is not '
                         'after the date holds (the first one only where that does not tell them apart)',
    'unreadable': 'a file that does not parse, or whose list holds no records, was an error and is one: now it names '
                  'the entry and the file',
}


@pytest.fixture(scope = 'module')
def first(tmp_path_factory):
    """The artifacts of the file, made anew, and what the first level answered: {alias: [(the ask, its answer)]}."""
    data = json.loads(DATA.read_text(encoding = 'utf-8'))
    box = tmp_path_factory.mktemp('ck-first-level')
    asked = {}
    for alias, a in data['artifacts'].items():
        for rel, text in a['files'].items():
            if text is None:
                (box / alias / rel).mkdir(parents = True, exist_ok = True)
            else:
                (box / alias / rel).parent.mkdir(parents = True, exist_ok = True)
                (box / alias / rel).write_bytes(text.encode('utf-8'))
        numbers = iter(a['asked'])
        asked[alias] = [((kind, folder, date, a['file'] if with_file else None, planned), data['answers'][next(numbers)])
                        for folder in a['folders'] for date in data['dates'] for kind, with_file, planned in data['kinds']]
    return {'data': data, 'box': box, 'asked': asked,
            'of': lambda *classes: sorted(alias for alias, a in data['artifacts'].items() if a['class'] in classes)}


def read(first, alias, ask, known_at = None):
    """What this reader answers, as the file holds an answer: as JSON writes it, the keys added to an entry left out."""
    kind, folder, date, f, planned = ask
    path = str(first['box'] / alias)
    try:
        if kind == 'entries':
            out = [{k: v for k, v in e.items() if k != 'path' and k not in ADDED_TO_AN_ENTRY} for e in pr.entries(path, date, folder, known_at)]
        elif kind == 'records':
            out = pr.records(path, date, file = f, folder = folder, planned = planned, known_at = known_at)
        else:
            out = pr.snapshots(path, date, file = f, folder = folder, known_at = known_at)
    except pr.Refused as e:
        out = {'raised': 'Refused', 'said': str(e)}
    return json.loads(json.dumps(out, default = str, ensure_ascii = False))


def past(date):
    return date is not None and pr.moment(date) < pr.moment('today', end = False)


def test_the_file_is_of_the_first_level_and_every_class_is_told(first):
    data = first['data']
    assert data['seed'] == 20201 and len(data['artifacts']) == 41 and sum(len(a) for a in first['asked'].values()) == 1680
    # no answer of the file knows a key of a later level, and no artifact holds a mark that is one
    assert not any(k in e for answer in data['answers'] if isinstance(answer, list) for e in answer for k in ADDED_TO_AN_ENTRY)
    assert not any('mark:' in (text or '') for a in data['artifacts'].values() for text in a['files'].values())
    assert {a['class'] for a in data['artifacts'].values()} == set(THE_SAME) | set(WITH_A_START) | set(ON_PURPOSE)
    assert all(first['of'](cls) for cls in set(THE_SAME) | set(WITH_A_START) | set(ON_PURPOSE))


@pytest.mark.parametrize('cls', THE_SAME)
def test_an_artifact_of_the_first_level_reads_to_the_letter(first, cls):
    reads = 0
    for alias in first['of'](cls):
        for ask, answer in first['asked'][alias]:
            assert read(first, alias, ask) == answer, (alias, ask)
            reads += 1
            if past(ask[2]):
                # ... and what was known on that day is the same, where every entry is named by its day
                assert read(first, alias, ask, known_at = 'as_at') == answer, (alias, ask, 'as known then')
    assert reads >= 40


@pytest.mark.parametrize('cls', WITH_A_START)
def test_with_a_start_date_a_read_as_known_then_is_the_first_levels(first, cls):
    reads = 0
    for alias in first['of'](cls):
        for ask, answer in first['asked'][alias]:
            kind, folder, date, f, planned = ask
            if past(date):
                assert read(first, alias, ask, known_at = 'as_at') == answer, (alias, ask, 'as known then')
            else:
                # as of no date, or of a day still to come: everything written counts on both levels
                assert read(first, alias, ask) == answer, (alias, ask)
            reads += 1
            if cls != 'starts anywhere' and not planned:
                # a start_date not before the day of its entry: what is in force is the same with no new word too
                assert read(first, alias, ask) == answer, (alias, ask)
            if cls != 'starts anywhere' and planned and kind == 'records':
                # ... and --planned lists at least what it listed: the planned records of later entries come with them
                mine = read(first, alias, ask)
                assert [r for r in mine if not r.get('_planned')] == [r for r in answer if not r.get('_planned')], (alias, ask)
                assert all(r in mine for r in answer if r.get('_planned')), (alias, ask)
    assert reads >= 40


def test_a_fact_written_down_late_counts_by_default(first):
    assert 'default is what is known today' in ON_PURPOSE['starts anywhere']
    ask = ('records', 'ck', '20201205', None, False)
    was = dict(first['asked']['late-fact'])[ask]
    values = lambda rs: {r['name']: r['value'] for r in rs}

    # written on the 18th, true since the 2nd (rate) and since November (cost): the first level did not open that entry
    assert values(was) == {'rate': 4, 'cost': 80}
    assert values(read(first, 'late-fact', ask)) == {'rate': 5, 'cost': 90, 'late': 1}
    assert read(first, 'late-fact', ask, known_at = 'as_at') == was
    # and the planned records of a later entry are listed with --planned
    ask = ('records', 'ck', '2020-03', None, True)
    assert [r['name'] for r in dict(first['asked']['starts-later'])[ask] if r.get('_planned')] == []
    assert sorted(r['name'] for r in read(first, 'starts-later', ask) if r.get('_planned')) == ['a', 'b', 'c', 'd', 'mem', 'mem', 'tdp', 'tdp']


def test_digits_after_a_dash_that_are_a_time_of_day_are_the_time(first):
    assert 'ARE the time' in ON_PURPOSE['time tags']
    names = lambda entries: sorted(e['name'] for e in entries)
    for alias in first['of']('time tags'):
        for ask, answer in first['asked'][alias]:
            if ask[0] == 'entries':
                # the same entries are there as of every date - their order and their tag may be others
                assert names(read(first, alias, ask)) == names(answer), (alias, ask)

    was = dict(first['asked']['time-tags'])[('entries', 'ck', None, None, False)]
    now = read(first, 'time-tags', ('entries', 'ck', None, None, False))
    assert [e['tag'] for e in was if e['name'] == '20200601-1200'] == ['1200'] and [e['tag'] for e in now if e['name'] == '20200601-1200'] == ['']
    # the entry of 12:00 was older than the one named .vendor (by its name); it is the newer one of that day now
    ask = ('records', 'ck', '20200610', None, False)
    assert [r['value'] for r in dict(first['asked']['time-tags'])[ask] if r['name'] == 'tdp'] == [2]
    assert [r['value'] for r in read(first, 'time-tags', ask) if r['name'] == 'tdp'] == [1]


def test_marks_yaml_is_not_read_as_records_any_more(first):
    assert 'not read as records' in ON_PURPOSE['marks file']
    for ask, answer in first['asked']['marks-file']:
        mine = read(first, 'marks-file', ask)
        if ask[0] == 'records':
            assert mine == [r for r in answer if r['_file'] != 'marks.yaml'], ask
        elif ask[0] == 'snapshots':
            assert mine == {f: s for f, s in answer.items() if f != 'marks.yaml'}, ask
        else:
            assert mine == answer, ask
    # the first level did read them - and this reader says what it passes over
    assert any(r['_file'] == 'marks.yaml' for ask, answer in first['asked']['marks-file'] if ask[0] == 'records' for r in answer)
    assert len([p for p in pr.state(str(first['box'] / 'marks-file'))['problems'] if 'marks.yaml holds what is no mark' in p]) == 2


def test_of_a_name_twice_with_two_start_dates_the_later_one_in_force_holds(first):
    assert 'latest start_date' in ON_PURPOSE['twice, with dates']
    differ = 0
    for ask, answer in first['asked']['twice-dated']:
        mine = read(first, 'twice-dated', ask)
        if ask[0] != 'records':
            assert mine == answer, ask
            continue
        # every other name is as it was; pair held 10 (the first record) and holds 20 (since May), plan held 1 and
        # holds 2 from 2021 on
        others = lambda rs: [r for r in rs if r['name'] not in ('pair', 'plan') and not r.get('_planned')]
        assert others(mine) == others(answer), ask
        held = lambda rs: {r['name']: r['value'] for r in rs if r['name'] in ('pair', 'plan') and not r.get('_planned')}
        if held(answer):
            late = ask[2] in (None, '20210101', '2999')
            assert held(answer) == {'pair': 10, 'plan': 1} and held(mine) == {'pair': 20, 'plan': 2 if late else 1}, ask
            differ += 1
    assert differ >= 8


def test_a_file_that_cannot_be_read_is_an_error_where_it_was_one(first):
    assert 'was an error and is one' in ON_PURPOSE['unreadable']
    errors = 0
    for alias in first['of']('unreadable'):
        for ask, answer in first['asked'][alias]:
            mine = read(first, alias, ask)
            if isinstance(answer, dict) and 'raised' in answer:
                assert mine.get('raised') == 'Refused' and '20200601/specs.' in mine['said'], (alias, ask, mine)
                errors += 1
            else:
                assert mine == answer, (alias, ask)
    assert errors >= 30
