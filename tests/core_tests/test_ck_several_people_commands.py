"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Several people and one artifact, through the commands: ck_add, ck_mark --right / --wrong, ck_open, what a computation is
told, and that nothing of it stays for the next call of a process. The rules by themselves: test_ck_several_people.py.

    python -m pytest test_ck_several_people_commands.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import re

import pytest

from cmeta import CMeta
from cmeta import protected as pr

ANN, BEN = 'ann,00000000000000a1', 'ben,00000000000000b2'
CODE = '''from cmeta import protected
from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def cost_(self, ctx, arg1, nested = False, stop = False, own = None):
        """price x power of an artifact: read here, or by a nested call."""
        r = self.cm.access({'category': 'demo.dc', 'command': 'find', 'arg1': arg1, 'con': False})
        if r['return'] > 0:
            return r
        path = r['artifacts'][0]['path']
        if nested:
            records = self.cm.access({'category': 'demo.dc', 'command': 'ck', 'arg1': arg1, 'con': False})['records']
        else:
            records = protected.records(path)
        if stop:
            raise ValueError('stopped after the read')
        v = {x['name']: x['value'] for x in records}
        return dict({'return': 0, 'cost': v['price'] * v['power']}, **({'open': own} if own else {}))

    def nothing_(self, ctx):
        return {'return': 0}
'''


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def fact(place, entry, name, value, by = None, at = None, saw = None):
    rec = {'name': name, 'value': value}
    if by:
        rec.update(by = by, at = at, saw = saw or [])
    write(place / 'ck' / entry / 'facts.yaml', 'list:\n- %s\n' % json.dumps(rec))


@pytest.fixture
def cm(tmp_path, monkeypatch):
    for k in [k for k in os.environ if k.startswith('CMETA_') and k != 'CMETA_INTERNAL_REPO_PATH'] + ['VIRTUAL_ENV', 'CONDA_PREFIX']:
        monkeypatch.delenv(k, raising = False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    defs = tmp_path / 'defs'
    write(defs / '_cmr.yaml', 'artifact: defs,0a1b2c3d4e5f6071\ncategory: repo,f4f792ab40c7498f\n')
    write(defs / 'category' / 'demo.dc' / '_cmeta.yaml', "artifact: demo.dc,5a6b7c8d9e0f1a2b\ncategory: category,dd9ea50e7f76467f\n"
          "last_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n")
    write(defs / 'category' / 'demo.dc' / 'api' / 'v1.py', CODE)
    cm = CMeta(home = str(tmp_path / 'home'))
    do(cm, 'plug', category = 'repo', arg1 = str(defs), quiet = True)
    for n in ('north', 'south'):
        do(cm, 'add', arg1 = 'defs:' + n, quiet = True)
        fact(defs / 'demo.dc' / n, '20200101', 'price', 100)
        fact(defs / 'demo.dc' / n, '20200101-more', 'power', 700)
    cm.north, cm.south = defs / 'demo.dc' / 'north', defs / 'demo.dc' / 'south'
    return cm


def do(cm, command, category = 'demo.dc', con = False, **words):
    r = cm.access(dict({'category': category, 'command': command, 'con': con}, **words))
    assert r['return'] == 0, r
    return r


def refused(cm, command, **words):
    r = cm.access(dict({'category': 'demo.dc', 'command': command, 'con': False}, **words))
    assert r['return'] > 0, r
    return r['error']


def question(cm):
    """Two people changed the price of the north, and neither saw the other's."""
    first = pr.record_id('20200101', 'facts.yaml', {'name': 'price', 'value': 100})
    fact(cm.north, '20200105-160000', 'price', 106, ANN, '2020-01-05T17:00:00+01:00', [first])
    fact(cm.north, '20200105-163000', 'price', 110, BEN, '2020-01-05T17:30:00+01:00', [first])


def test_a_computation_goes_on_and_is_told(cm, capsys):
    assert do(cm, 'cost', arg1 = 'north') == {'return': 0, 'cost': 70000}
    question(cm)

    for nested in (False, True):
        r = do(cm, 'cost', arg1 = 'north', nested = nested)
        o, = r['open_values']
        assert r['cost'] == 77000 and (o['artifact'], o['record']) == ('demo.dc::north', 'facts.yaml:price')
        assert (o['used']['value'], o['used']['by']) == (110, BEN) and [(x['value'], x['by']) for x in o['others']] == [(106, ANN)]
        assert str(cm.north.parent.parent) not in json.dumps(r)                 # no folder of the machine

    capsys.readouterr()
    do(cm, 'cost', arg1 = 'north', con = True)
    out = capsys.readouterr().out
    assert 'cMeta warning: a value with another one beside it is used here' in out
    assert '110 (ben, 2020-01-05T17:30:00+01:00) - also 106 (ann, 2020-01-05T17:00:00+01:00)' in out
    do(cm, 'cost', arg1 = 'north', con = True, quiet = True)
    assert 'warning' not in capsys.readouterr().out


def test_a_command_with_a_key_open_of_its_own_is_told_too(cm):
    question(cm)
    r = do(cm, 'cost', arg1 = 'north', own = ['monday', 'friday'])
    assert r['open'] == ['monday', 'friday'] and [o['record'] for o in r['open_values']] == ['facts.yaml:price']
    r = do(cm, 'ck', arg1 = 'north')                                            # the list itself: said once
    assert [o['record'] for o in r['open']] == ['facts.yaml:price'] and 'open_values' not in r


def test_a_file_named_without_its_ending(cm, capsys):
    write(cm.north / 'ck' / '20200102' / 'notes.json', '[{"name": "seats", "value": 5}]')
    r = do(cm, 'ck_fix', arg1 = 'north', entry = '20200102', file = 'notes', name = 'seats', value = 6, by = ANN)
    assert r['file'] == 'notes.json'
    assert [x['value'] for x in do(cm, 'ck', arg1 = 'north', file = 'notes')['records']] == [6]
    before = sorted(os.listdir(str(cm.north / 'ck')))
    assert 'holds no file facts to correct' in refused(cm, 'ck_fix', arg1 = 'north', entry = '20200102', file = 'facts', name = 'seats', value = 7)
    assert sorted(os.listdir(str(cm.north / 'ck'))) == before


def test_a_name_without_its_uid_is_said(cm, capsys):
    do(cm, 'ck_add', arg1 = 'north', file = 'facts', name = 'price', value = 104, by = 'ann', con = True)
    assert 'cMeta warning: "ann" is a name without its UID' in capsys.readouterr().out
    do(cm, 'ck_add', arg1 = 'north', file = 'facts', name = 'price', value = 105, by = ANN, con = True)
    assert 'warning' not in capsys.readouterr().out


def test_nothing_of_a_call_stays_for_the_next_one(cm):
    question(cm)
    try:
        assert cm.access({'category': 'demo.dc', 'command': 'cost', 'arg1': 'north', 'stop': True, 'con': False})['return'] > 0
    except ValueError:
        pass
    assert do(cm, 'nothing') == {'return': 0}
    assert do(cm, 'cost', arg1 = 'south') == {'return': 0, 'cost': 70000}


def test_the_list_and_the_two_words(cm, capsys):
    question(cm)
    r = do(cm, 'ck_open')
    o, = r['open']
    assert r['artifacts'] == 2 and o['artifact'] == 'demo.dc::north' and re.match('^[0-9a-f]{16}$', o['uid'])
    assert len(do(cm, 'ck_open', by = ANN)['open']) == 1 and do(cm, 'ck_open', by = 'eve,00000000000000e3')['open'] == []
    assert do(cm, 'ck_open', arg1 = 's*')['open'] == []

    do(cm, 'ck_mark', arg1 = 'north', id = o['others'][0]['id'], right = True, by = ANN, reason = 'the contract')
    assert do(cm, 'ck_open')['open'] == [] and do(cm, 'cost', arg1 = 'north') == {'return': 0, 'cost': 74200}
    do(cm, 'ck_mark', arg1 = 'north', id = o['others'][0]['id'], undecided = True, by = ANN)
    do(cm, 'ck_mark', arg1 = 'north', id = o['others'][0]['id'], wrong = True, by = ANN)
    assert do(cm, 'cost', arg1 = 'north') == {'return': 0, 'cost': 77000}

    capsys.readouterr()
    do(cm, 'ck_open', con = True)
    assert 'no value needs a decision' in capsys.readouterr().out


def test_who_am_i(cm):
    r = do(cm, 'ck_add', arg1 = 'north', file = 'facts', name = 'price', value = '104')
    rec, = [x for x in do(cm, 'ck', arg1 = 'north')['records'] if x['name'] == 'price']
    assert rec['_entry'] == r['entry'] and rec['value'] == 104 and 'by' not in rec and len(rec['saw']) == 1
    assert 'who am I' in refused(cm, 'ck_open', by = 'me')

    do(cm, 'set', category = 'config', arg1 = 'default', meta = {'person': ANN}, quiet = True)
    do(cm, 'ck_add', arg1 = 'north', file = 'facts', name = 'price', value = 105)
    do(cm, 'ck_add', arg1 = 'north', file = 'facts', name = 'power', value = 710, by = BEN)
    got = {x['name']: x for x in do(cm, 'ck', arg1 = 'north')['records']}
    assert (got['price']['value'], got['price']['by']) == (105, ANN) and (got['power']['value'], got['power']['by']) == (710, BEN)
    assert do(cm, 'ck_open', by = 'me')['open'] == []


def test_an_import_says_nothing_of_a_person(cm):
    do(cm, 'ck_add', arg1 = 'north', file = 'facts', records = [{'name': 'price', 'value': 101}, {'name': 'power', 'value': 701}])
    got = do(cm, 'ck', arg1 = 'north')
    assert {x['value'] for x in got['records']} == {101, 701} and not any(k in x for x in got['records'] for k in ('by', 'at', 'saw'))
    assert 'open' not in got


@pytest.mark.parametrize('words', [{}, {'right': True}, {'entry': '20200101'}, {'entry': '20200101', 'right': True, 'wrong': True},
                                   {'entry': '20200101', 'right': True}, {'id': '0' * 16, 'right': True},
                                   {'entry': '20200101', 'name': 'price', 'id': '0' * 16, 'wrong': True}])
def test_a_word_that_names_nothing_is_refused(cm, words):
    before = sorted(os.listdir(str(cm.north / 'ck')))
    assert refused(cm, 'ck_mark', arg1 = 'north', **words)
    assert sorted(os.listdir(str(cm.north / 'ck'))) == before


################################################################ the hour, the minute and the second; time zones
@pytest.mark.parametrize('text,at', [
    ('2020-03-05', '20200305235959'), ('20200305-1415', '20200305141559'), ('20200305-141502', '20200305141502'),
    ('2020-03-05 14:15:02', '20200305141502'), ('2020-03-05T14:15:02Z', '20200305141502'), ('2020-03-05T14:15:02.250Z', '20200305141502'),
    ('2020-03-05T14:15:02+01:00', '20200305131502'), ('2020-03-05T14:15+05:30', '20200305084559'), ('2020-03-05 14:15+0530', '20200305084559'),
    ('2020-03-05 14:15+05', '20200305091559'), ('2020-03-05 14:15-05', '20200305191559'), ('2020-03-05T22:15:02-05:00', '20200306031502'),
    ('20200305-141502-05', '20200305191502'), ('2020-03-05T14:15:02 +01:00', '20200305131502')])
def test_a_moment_as_people_write_it(text, at):
    assert pr.moment(text) == at and pr.with_time(text) == (text != '2020-03-05')
    assert pr._start(text) == (at if pr.with_time(text) and re.search(r'15(:?02)', text) else at[:12] + '00' if pr.with_time(text) else '20200305000000')


@pytest.mark.parametrize('text', ['20200305-1415-05', '2020-03-05T25:00', '2020-03-05+01:00', '2020-02-30 10:00', '2020-03-05 14:15+5', 'soon'])
def test_what_is_no_moment_is_refused_and_never_read_as_another_one(text):
    with pytest.raises(ValueError):
        pr.moment(text)


@pytest.mark.parametrize('nested', [False, True])
def test_a_computation_goes_by_the_second_that_was_asked(cm, nested):
    fact(cm.north, '20200305-141502', 'price', 110)
    cost = lambda at: do(cm, 'cost', arg1 = 'north', nested = nested, as_at = at)['cost']
    assert [cost(x) for x in ('2020-03-05T14:15:01Z', '2020-03-05T15:15:02+01:00', '2020-03-05T19:45:01+05:30', '20200305', '20200304')] \
        == [70000, 77000, 70000, 77000, 70000]
    assert do(cm, 'cost', arg1 = 'north', nested = nested)['cost'] == 77000             # (nothing of the moment stays for the next call)
    # what was known then: a correction of that evening is not
    fact(cm.north, '20200305-200000', 'price', 120)
    assert do(cm, 'cost', arg1 = 'north', nested = nested, known_at = '2020-03-05T19:00+01:00')['cost'] == 77000
    assert 'not a date or a moment' in refused(cm, 'cost', arg1 = 'north', as_at = '20200305-1415-05')
