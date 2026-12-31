"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The rules of dated records (ck), one by one, on plain folders: what is visible, what is in force, who wins, what a
mark does, what a read says of what it passed over, what a writer refuses, and how the name of a new entry is taken.
The rules are in cmeta/protected.py, above entry_of().

Each story makes a small artifact folder by hand (made-up names and numbers, every date in 2020), reads it with the
reader's functions and writes into it with ck_write(). No cMeta home is needed: one process, pytest's temporary
folder.

    python -m pytest test_ck_rules_one_by_one.py -q -p no:cacheprovider
"""

import datetime
import json
import os
import pathlib

import pytest

from cmeta import protected as pr


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def facts(art, entry, *records, file = 'facts.yaml'):
    lines = ['list:']
    for rec in records:
        lines.append('- ' + '\n  '.join('%s: %s' % (k, json.dumps(v)) for k, v in rec.items()))
    write(art / 'ck' / entry / file, '\n'.join(lines) + '\n')


def marks(art, entry, *items):
    write(art / 'ck' / entry / 'marks.yaml',
          'list:\n' + ''.join('- ' + '\n  '.join('%s: %s' % (k, json.dumps(v)) for k, v in m.items()) + '\n' for m in items))


def val(art, name, as_at = None, known_at = None, **more):
    got = [r for r in pr.state(str(art), as_at, known_at, **more)['records'] if r.get('name') == name and not r.get('_planned')]
    return got[0]['value'] if got else None


def tree(folder):
    """{relative path: bytes} of every file under a folder."""
    out = {}
    for root, dirs, files in os.walk(str(folder)):
        for f in files:
            p = os.path.join(root, f)
            with open(p, 'rb') as h:
                out[os.path.relpath(p, str(folder)).replace(os.sep, '/')] = h.read()
    return out


@pytest.fixture
def art(tmp_path):
    a = tmp_path / 'a'
    a.mkdir()
    return a


############################################################ what is visible
def test_an_entry_written_at_the_second_of_known_at_is_visible(art):
    facts(art, '20201201-101500', {'name': 'v', 'value': 1})
    facts(art, '20201210-101500', {'name': 'v', 'value': 2})

    assert val(art, 'v', None, '20201210-101500') == 2 and val(art, 'v', None, '20201210-101459') == 1
    # a minute is its end, a day too; before the first entry nothing is known
    assert val(art, 'v', None, '20201210-1015') == 2 and val(art, 'v', None, '20201209') == 1
    assert pr.state(str(art), None, '20201130')['records'] == []


def test_an_entry_named_by_its_day_alone_counts_as_written_at_the_end_of_that_day(art):
    facts(art, '20201201', {'name': 'v', 'value': 1})
    facts(art, '20201210-090000', {'name': 'v', 'value': 2})
    before = pr.state(str(art), '20201225-1000', 'as_at')

    # written at 15:00 and named by the day alone: nobody can tell later when on that day it came
    name = pr.ck_write(str(art), {'facts.yaml': [{'name': 'v', 'value': 3}]}, precision = 'day', at = '20201225150000')
    assert name == '20201225'

    # ... so a read "as known at 10:00 that day" does not count it, at 23:59:59 it does
    after = pr.state(str(art), '20201225-1000', 'as_at')
    assert (after['records'], after['hash']) == (before['records'], before['hash']) and val(art, 'v', '20201225-1000', 'as_at') == 2
    assert val(art, 'v', '20201225', 'as_at') == 3 and val(art, 'v', None, '20201225-235958') == 2

    # for what is in force the day alone is still the start of its day: an entry with a time on that day is newer
    facts(art, '20201225-080000', {'name': 'v', 'value': 4})
    assert val(art, 'v', '20201225') == 4 and val(art, 'v') == 4


def test_digits_that_are_no_time_of_day_are_a_tag():
    said = lambda name: (pr.entry_of(name)['written'], pr.entry_of(name)['tag'])

    assert said('20201210-1300') == ('20201210130000', '') and said('20201210-130000-web') == ('20201210130000', 'web')
    assert said('20201210-9999') == ('20201210000000', '9999') and said('20201210-2460') == ('20201210000000', '2460')
    assert said('20201210-126000') == ('20201210000000', '126000') and said('20201210.1300') == ('20201210000000', '1300')
    # a line feed at the end is no part of a name
    assert pr.entry_of('20201210-1300\n') is None and pr.entry_of('20201210\n') is None


############################################################ what is in force, and who wins
def test_of_a_name_twice_in_one_file_the_first_one_holds_unless_a_start_date_tells_them_apart(art):
    facts(art, '20201201', {'name': 'temp', 'value': 1}, {'name': 'temp', 'value': 2},
          {'name': 'pair', 'value': 10, 'start_date': '20201101'}, {'name': 'pair', 'value': 20, 'start_date': '20201115'},
          {'name': 'pair', 'value': 30, 'start_date': '20201115'})
    st = pr.state(str(art))

    assert val(art, 'temp') == 1
    # the latest start_date that is not after the date; of two with the same one, the first
    assert val(art, 'pair', '20201110') == 10 and val(art, 'pair', '20201201') == 20
    assert {'entry': '20201201', 'record': 'facts.yaml:temp'} in st['repeats']
    assert {'entry': '20201201', 'record': 'facts.yaml:pair'} in st['repeats']


def test_a_start_date_with_a_time_zone_or_microseconds_is_that_moment_in_utc(art):
    facts(art, '20201101', {'name': 'a', 'value': 0}, {'name': 'b', 'value': 0}, {'name': 'c', 'value': 0})
    facts(art, '20201201', {'name': 'a', 'value': 1, 'start_date': '2020-12-05T10:00:00+02:00'},
          {'name': 'b', 'value': 1, 'start_date': '2020-12-05 10:00:00.250000'}, {'name': 'c', 'value': 1, 'start_date': '2020-12-05T10:00:00Z'})

    # 10:00 at two hours east of UTC is 08:00 UTC
    assert val(art, 'a', '20201205-0759') == 0 and val(art, 'a', '20201205-0800') == 1
    assert val(art, 'b', '20201205-0959') == 0 and val(art, 'b', '20201205-1000') == 1
    assert val(art, 'c', '20201205-0959') == 0 and val(art, 'c', '20201205-1000') == 1
    assert pr.state(str(art))['problems'] == []


def test_a_start_date_that_is_no_date_does_not_stop_the_read_and_is_said(art):
    facts(art, '20201101', {'name': 'price', 'value': 10}, {'name': 'q', 'value': 1}, {'name': 'w', 'value': 1})
    facts(art, '20201201', {'name': 'other', 'value': 5, 'start_date': 'tbd'}, {'name': 'q', 'value': 2, 'start_date': 'Q3 2020'},
          {'name': 'w', 'value': 2, 'start_date': '2020-13-45'})
    st = pr.state(str(art), '20201205')

    # read as before entries had times: the first 8 digits of the text against the day asked - none: from its entry on
    assert val(art, 'price', '20201205') == 10 and val(art, 'other', '20201205') == 5
    assert val(art, 'q', '20201205') == 1 and val(art, 'w', '20201205') == 1 and val(art, 'w', '2021') == 2
    assert [r['name'] for r in pr.records(str(art), '20201205', planned = True) if r.get('_planned')] == ['w', 'q']
    # each is said, with its entry, its file and its name
    assert sorted(st['problems']) == ["20201201/facts.yaml: the start_date of other is no date ('tbd')",
                                      "20201201/facts.yaml: the start_date of q is no date ('Q3 2020')",
                                      "20201201/facts.yaml: the start_date of w is no date ('2020-13-45')"]
    with pytest.raises(pr.Refused):
        pr.state(str(art), '20201205', strict = True)


def test_keys_that_are_no_text_are_read_and_hashed(art):
    write(art / 'ck' / '20201201' / 'facts.yaml',
          'list:\n- name: capacity\n  value: 1\n  2026: 100\n  2027: 150\n- name: fan\n  value: {yes: 3, no: 4, maybe: 1}\n  on: 5\n')
    st = pr.state(str(art))

    assert st['records'][0][2026] == 100 and st['records'][1]['value'] == {True: 3, False: 4, 'maybe': 1} and st['records'][1][True] == 5
    assert len(st['hash']) == 16
    write(art / 'ck' / '20201202' / 'facts.yaml', 'list:\n- name: capacity\n  value: 1\n  2026: 101\n  2027: 150\n')
    assert pr.state(str(art))['hash'] != st['hash']


############################################################ files that a read cannot use
def test_a_file_that_does_not_parse_stops_the_read_that_goes_by_it_and_no_other(art):
    facts(art, '20201201', {'name': 'price', 'value': 10})
    write(art / 'ck' / '20201210-101500' / 'facts.yaml', 'list:\n- name: "pri')
    write(art / 'ck' / '20201210-101500' / 'sheet.json', '{"rev": ')

    # as at a moment that the entry stands after, and as known before it was written: the read goes on
    assert val(art, 'price', '20201205') == 10 and val(art, 'price', None, '20201209') == 10
    assert pr.state(str(art), '20201205')['problems'] == ['20201210-101500/facts.yaml does not parse (line 2): the read went on without it',
                                                          '20201210-101500/sheet.json does not parse (line 1): the read went on without it']
    assert pr.state(str(art), None, '20201209')['problems'] == [] and pr.snapshots(str(art), '20201205') == {}
    assert len(pr.entries(str(art))) == 2 and len(pr.timeline(str(art))) == 2

    # where the read goes by the entry it is an error that names the entry and the file - of the reader's own kind
    for read in (lambda: pr.state(str(art)), lambda: pr.records(str(art), '20201210'), lambda: pr.snapshots(str(art))):
        with pytest.raises(pr.Refused) as stopped:
            read()
        assert '20201210-101500/' in str(stopped.value) and 'does not parse' in str(stopped.value)
    with pytest.raises(pr.Refused):
        pr.state(str(art), '20201205', strict = True)

    # an entry that a skip sets aside is passed over, and said
    marks(art, '20201211-090000', {'mark': 'skip', 'entry': '20201210-101500'})
    st = pr.state(str(art))
    assert val(art, 'price') == 10 and len(st['problems']) == 2 and pr.snapshots(str(art)) == {}


def test_a_list_that_holds_no_records_is_an_error_that_names_its_file(art):
    facts(art, '20201201', {'name': 'price', 'value': 10})
    write(art / 'ck' / '20201210' / 'facts.yaml', 'list: 5\n')

    assert val(art, 'price', '20201205') == 10
    with pytest.raises(pr.Refused) as stopped:
        pr.state(str(art))
    assert '20201210/facts.yaml holds no list of records' in str(stopped.value)


def test_marks_are_read_for_the_visible_entries_alone_and_bad_ones_are_said(art, monkeypatch):
    facts(art, '20201201', {'name': 'price', 'value': 10})
    facts(art, '20201210', {'name': 'price', 'value': 12})
    marks(art, '20201211-090000', {'mark': 'skip', 'entry': '20201210'})
    write(art / 'ck' / '20201218-101500' / 'marks.yaml', 'list:\n- mark: "sk')
    opened, real = [], pr.load

    def load(path):
        opened.append(os.path.basename(os.path.dirname(path)) + '/' + os.path.basename(path))
        return real(path)

    monkeypatch.setattr(pr, 'load', load)
    then = val(art, 'price', None, '20201210')
    seen_then = list(opened)
    now = pr.state(str(art))
    monkeypatch.undo()

    assert opened, 'the hook on load did not fire'
    # as known on the 10th: neither the skip of the 11th nor the marks of the 18th are opened
    assert then == 12 and not [p for p in seen_then if p.endswith('marks.yaml')]
    # as known now: the marks that do not parse are said, their entry holds no mark, the skip of the 11th holds
    assert [r['value'] for r in now['records']] == [10]
    assert now['problems'] == ['20201218-101500/marks.yaml does not parse (line 2): the entry counts as holding no mark']
    assert len(pr.entries(str(art))) == 4 and len(pr.timeline(str(art))) == 4


def test_marks_yaml_in_exactly_these_letters_is_the_engines_own_file(art):
    facts(art, '20201201', {'name': 'price', 'value': 10})
    write(art / 'ck' / '20201201' / 'marks.yaml', 'list:\n- {name: math, value: 5}\n')
    facts(art, '20201210', {'name': 'price', 'value': 12}, file = 'MARKS.yaml')
    st = pr.state(str(art))

    # neither is read as records; both are said
    assert [(r['name'], r['value']) for r in st['records']] == [('price', 10)] and pr.snapshots(str(art)) == {}
    assert any('20201210/MARKS.yaml' in p and 'neither as marks nor as records' in p for p in st['problems'])
    assert any('20201201/marks.yaml holds what is no mark' in p for p in st['problems'])

    # and no writer makes one, in any case of its letters
    for name in ('marks.yaml', 'MARKS.yaml', 'Marks.yaml'):
        with pytest.raises(pr.Refused):
            pr.ck_write(str(art), {name: [{'name': 'n', 'value': 1}]})


############################################################ marks
def test_a_skip_of_one_record_leaves_the_others_and_the_newest_mark_about_a_record_holds(art):
    facts(art, '20201201', {'name': 'a', 'value': 1}, {'name': 'b', 'value': 1})
    facts(art, '20201210', {'name': 'a', 'value': 2, 'uuid': 'u-a2'}, {'name': 'b', 'value': 2, 'uuid': 'u-b2'})
    both = lambda: (val(art, 'a'), val(art, 'b'))

    marks(art, '20201211-090000', {'mark': 'skip', 'entry': '20201210', 'name': 'a'})
    assert both() == (1, 2)
    # an unskip of the entry takes back the skip of its record
    marks(art, '20201212-090000', {'mark': 'unskip', 'entry': '20201210'})
    assert both() == (2, 2)
    # a record skipped by its uuid is used again by an unskip by its name: both are about that record
    marks(art, '20201213-090000', {'mark': 'skip', 'entry': '20201210', 'uuid': 'u-b2'})
    assert both() == (2, 1)
    marks(art, '20201214-090000', {'mark': 'unskip', 'entry': '20201210', 'name': 'b'})
    assert both() == (2, 2)
    # the whole entry skipped, then one record of it used again
    marks(art, '20201215-090000', {'mark': 'skip', 'entry': '20201210'})
    assert both() == (1, 1)
    marks(art, '20201216-090000', {'mark': 'unskip', 'entry': '20201210', 'uuid': 'u-a2'})
    assert both() == (2, 1)
    # and each state can be read again
    assert (val(art, 'a', None, '20201211'), val(art, 'b', None, '20201213')) == (1, 1)


def test_a_read_says_what_a_skip_took_also_the_only_record_of_a_name(art):
    facts(art, '20201201-090000-a', {'name': 'power', 'value': 100}, {'name': 'other', 'value': 1})
    facts(art, '20201202-090000-a', {'name': 'other', 'value': 2})
    write(art / 'ck' / '20201201-090000-a' / 'sheet.yaml', 'rev: A\n')
    assert pr.state(str(art))['skipped'] == []

    pr.ck_write(str(art), {}, marks = [{'mark': 'skip', 'entry': '20201201-090000-a', 'reason': 'not ours', 'by': 'writer-b'}], at = '20201205090000')
    st = pr.state(str(art))

    # power is gone from the records - and the read says where it went; the other record was not in force anyway
    assert [r['name'] for r in st['records']] == ['other'] and st['snapshots'] == {}
    assert st['skipped'] == [{'entry': '20201201-090000-a', 'file': 'facts.yaml', 'name': 'power', 'by': '20201205-090000', 'reason': 'not ours'},
                             {'entry': '20201201-090000-a', 'file': 'sheet.yaml', 'by': '20201205-090000', 'reason': 'not ours'}]
    # before the mark was written nothing was taken
    then = pr.state(str(art), None, '20201204')
    assert then['skipped'] == [] and [r['name'] for r in then['records']] == ['other', 'power']


def test_a_snapshot_of_a_skipped_entry_is_passed_over(art):
    write(art / 'ck' / '20201201' / 'sheet.yaml', 'rev: A\n')
    write(art / 'ck' / '20201210' / 'sheet.yaml', 'rev: B\n')
    assert pr.snapshots(str(art))['sheet.yaml']['data'] == {'rev': 'B'}

    marks(art, '20201211-090000', {'mark': 'skip', 'entry': '20201210'})
    s = pr.snapshots(str(art))['sheet.yaml']
    assert s == {'_entry': '20201201', 'data': {'rev': 'A'}, 'kept': 2} and pr.state(str(art))['snapshots']['sheet.yaml'] == s
    assert pr.snapshots(str(art), known_at = '20201210')['sheet.yaml']['data'] == {'rev': 'B'}


def test_a_mark_that_would_change_nothing_is_told_apart(art):
    facts(art, '20201201', {'name': 'a', 'value': 1, 'uuid': 'u-a1'}, {'name': 'b', 'value': 1})
    marks(art, '20201205-090000', {'mark': 'skip', 'entry': '20201201', 'name': 'b'})
    why = lambda **mark: pr.mark_changes(str(art), mark)

    assert why(mark = 'skip', entry = '20201201') is None and why(mark = 'skip', entry = '20201201', uuid = 'u-a1') is None
    assert why(mark = 'unskip', entry = '20201201') is None and why(mark = 'unskip', entry = '20201201', name = 'b') is None
    assert 'no skip to take back' in why(mark = 'unskip', entry = '20201201', name = 'a')
    assert 'set aside already' in why(mark = 'skip', entry = '20201201', name = 'b')
    assert 'holds no record with the name nosuch' in why(mark = 'skip', entry = '20201201', name = 'nosuch')
    assert 'holds no record with the uuid u-zz' in why(mark = 'unskip', entry = '20201201', uuid = 'u-zz')
    assert 'holds only marks' in why(mark = 'skip', entry = '20201205-090000')
    assert 'not there' in why(mark = 'skip', entry = '20190101')


############################################################ corrections
def test_a_correction_of_nothing_of_itself_and_a_ring_are_said(art):
    facts(art, '20201201', {'name': 'a', 'value': 1})
    facts(art, '20201202-000001', {'name': 'a', 'value': 2})
    marks(art, '20201202-000001', {'mark': 'corrects', 'entry': '20190101'})
    facts(art, '20201203-000001', {'name': 'b', 'value': 3})
    marks(art, '20201203-000001', {'mark': 'corrects', 'entry': '20201203-000001'})
    facts(art, '20201204-000001', {'name': 'c', 'value': 4})
    marks(art, '20201204-000001', {'mark': 'corrects', 'entry': '20201205-000001'})
    facts(art, '20201205-000001', {'name': 'c', 'value': 5})
    marks(art, '20201205-000001', {'mark': 'corrects', 'entry': '20201204-000001'})
    st = pr.state(str(art))

    # each of them stays at its own place, and the read says all three
    assert {r['name']: r['value'] for r in st['records']} == {'a': 2, 'b': 3, 'c': 5}
    assert st['problems'] == ['20201202-000001 corrects 20190101, which is not there', '20201203-000001 corrects itself',
                              'a ring of corrections: 20201204-000001, 20201205-000001']

    # no writer puts an entry on top of these: a correction of an entry that corrects itself or stands in a ring is
    # refused (they are made by a hand - an entry that is written can only correct one that is there before it)
    before = sorted(os.listdir(str(art / 'ck')))
    for entry in ('20201203-000001', '20201204-000001', '20201205-000001'):
        with pytest.raises(pr.Refused):
            pr.ck_write(str(art), {'facts.yaml': [{'name': 'c', 'value': 9}]}, corrects = entry)
    assert sorted(os.listdir(str(art / 'ck'))) == before
    # one of an entry that corrects nothing that is there is taken: it stands where that entry stands
    name = pr.ck_write(str(art), {'facts.yaml': [{'name': 'a', 'value': 9}]}, corrects = '20201202-000001', at = '20201220101500')
    assert val(art, 'a') == 9 and {e['name']: e['place'] for e in pr.timeline(str(art))}[name] == '20201202000001'


def test_a_fix_without_a_start_date_holds_from_when_the_record_it_corrects_holds(art):
    facts(art, '20201120', {'name': 'v', 'value': 1}, {'name': 'w', 'value': 1})
    facts(art, '20201201', {'name': 'v', 'value': 5, 'start_date': '20201215'}, {'name': 'w', 'value': 5})
    name = pr.ck_write(str(art), {'facts.yaml': [{'name': 'v', 'value': 6}, {'name': 'w', 'value': 6}, {'name': 'x', 'value': 6}]},
                       corrects = '20201201', at = '20201220101500')

    # v was planned from the 15th on, and so is its fix; w and x hold from the place of the corrected entry
    assert val(art, 'v', '20201205') == 1 and val(art, 'v', '20201216') == 6 and val(art, 'v', '20201216', '20201219') == 5
    assert val(art, 'w', '20201205') == 6 and val(art, 'x', '20201205') == 6
    assert 'start_date: ' in (art / 'ck' / name / 'facts.yaml').read_text(encoding = 'utf-8')
    # a fix that names its own keeps its own
    pr.ck_write(str(art), {'facts.yaml': [{'name': 'v', 'value': 7, 'start_date': '20201210'}]}, corrects = '20201201', at = '20201221101500')
    assert val(art, 'v', '20201212') == 7


def test_an_entry_that_corrects_and_holds_no_records_changes_nothing_and_is_said(art):
    facts(art, '20201201', {'name': 'price', 'value': 10})
    facts(art, '20201210', {'name': 'price', 'value': 12})
    marks(art, '20201220-101500', {'mark': 'corrects', 'entry': '20201201'})
    st = pr.state(str(art))

    assert val(art, 'price') == 12 and val(art, 'price', '20201205') == 10
    assert st['problems'] == ['20201220-101500 corrects 20201201 and holds no file of records: it is not whole']
    # an entry that corrects another one and holds no record of a name leaves that name as it was
    facts(art, '20201220-101500', {'name': 'depth', 'value': 7})
    assert val(art, 'price', '20201205') == 10 and val(art, 'depth', '20201205') == 7 and pr.state(str(art))['problems'] == []


############################################################ conflicts, pins, the hash
def test_two_entries_of_one_second_with_the_same_record_are_no_conflict(art):
    facts(art, '20201222-120000-a', {'name': 'speed', 'value': 10, 'uuid': 'u1'})
    facts(art, '20201222-120000-b', {'name': 'speed', 'value': 10, 'uuid': 'u2'})
    assert pr.state(str(art), strict = True)['open'] == []

    facts(art, '20201222-120000-c', {'name': 'speed', 'value': 11})
    o, = pr.state(str(art))['open']
    assert (o['record'], o['used']['entry'], o['used']['value']) == ('facts.yaml:speed', '20201222-120000-c', 11)
    assert [(x['entry'], x['value']) for x in o['others']] == [('20201222-120000-b', 10), ('20201222-120000-a', 10)]
    with pytest.raises(pr.Refused):
        pr.state(str(art), strict = True)


def test_a_pin_that_names_nothing_that_is_there_is_an_error(art):
    facts(art, '20201201', {'name': 'speed', 'value': 1})
    facts(art, '20201210', {'name': 'speed', 'value': 2}, {'name': 'cost', 'value': 5})

    assert val(art, 'speed', pins = {'speed': '20201201'}) == 1 and val(art, 'speed', pins = {'*': '20201201'}) == 1
    for pins in ({'nosuchname': '20201210'}, {'*': '20190101'}, {'cost': '20201201'}, {'other.yaml:speed': '20201201'}):
        with pytest.raises(pr.Refused):
            pr.state(str(art), pins = pins)


def test_the_hash_of_a_read_changes_with_the_records_and_the_snapshots_it_used(art):
    facts(art, '20201201', {'name': 'v', 'value': 1})
    one = pr.state(str(art))['hash']
    facts(art, '20201210', {'name': 'v', 'value': 2})
    two = pr.state(str(art))['hash']
    write(art / 'ck' / '20201215' / 'limits.yaml', 'max: 1\n')
    three = pr.state(str(art))['hash']
    write(art / 'ck' / '20201220' / 'limits.yaml', 'max: 2\n')
    four = pr.state(str(art))['hash']

    assert len({one, two, three, four}) == 4
    # what an earlier read used has the hash it had
    assert pr.state(str(art), None, '20201205')['hash'] == one and pr.state(str(art), '20201205')['hash'] == one
    assert pr.state(str(art), '20201212')['hash'] == two and pr.state(str(art), None, '20201216')['hash'] == three


############################################################ as known then, exactly
def story_of_2020(art):
    facts(art, '20201110', {'name': 'cost', 'value': 80})
    write(art / 'ck' / '20201110' / 'limits.yaml', 'max: 1\n')
    facts(art, '20201201', {'name': 'cost', 'value': 85}, {'name': 'depth', 'value': 7})
    facts(art, '20201210-130000-b', {'name': 'power', 'value': 96})
    facts(art, '20201210-160000-a', {'name': 'power', 'value': 100})
    facts(art, '20201220-101500', {'name': 'cost', 'value': 82})
    marks(art, '20201220-101500', {'mark': 'corrects', 'entry': '20201201'})


def later_writes(art):
    """Whatever a later writer may do: add, fix, fix a snapshot, back-date, skip an entry and a record."""
    return [pr.ck_write(str(art), {'facts.yaml': [{'name': 'cost', 'value': 1}, {'name': 'power', 'value': 2}, {'name': 'depth', 'value': 3}]}),
            pr.ck_write(str(art), {'facts.yaml': [{'name': 'cost', 'value': 4}]}, corrects = '20201201'),
            pr.ck_write(str(art), {'facts.yaml': [{'name': 'power', 'value': 5}]}, corrects = '20201210-130000-b', tag = 'web'),
            pr.ck_write(str(art), {'facts.yaml': [{'name': 'cost', 'value': 6, 'start_date': '20200101'}]}),
            pr.ck_write(str(art), {'limits.yaml': {'max': 9}}, corrects = '20201110'),
            pr.ck_write(str(art), {}, marks = [{'mark': 'skip', 'entry': '20201201'}]),
            pr.ck_write(str(art), {}, marks = [{'mark': 'skip', 'entry': '20201110'}, {'mark': 'skip', 'entry': '20201210-130000-b', 'name': 'power'}])]


def test_a_read_given_back_its_two_moments_is_the_same_after_every_later_write(art):
    story_of_2020(art)
    asks = [(None, None), ('20201205', None), (None, 'as_at'), ('20201205', 'as_at'), ('20201215', 'as_at'), ('20201231', '20201220-101500'),
            ('20201231', '20201219'), ('20201210-1400', 'as_at'), ('2030', None), ('2030', 'as_at')]
    first = [pr.state(str(art), as_at, known) for as_at, known in asks]

    # every answer says both moments to the second ...
    assert all(len(st['as_at']) == 14 and len(st['known_at']) == 14 for st in first)
    # ... the moment asked when it has passed, else the latest entry that the read counted (never the end of a day
    # that is not over)
    assert [st['known_at'] for st in first] == ['20201220101500', '20201220101500', '20201220101500', '20201205235959', '20201215235959',
                                                 '20201220101500', '20201219235959', '20201210140059', '20201220101500', '20201220101500']
    made = later_writes(art)
    assert len(set(made)) == 7 and pr.state(str(art))['hash'] != first[0]['hash']

    for (as_at, known), before in zip(asks, first):
        again = pr.state(str(art), before['as_at'], before['known_at'])
        assert (again['records'], again['snapshots'], again['hash']) == (before['records'], before['snapshots'], before['hash']), (as_at, known)
        assert (again['as_at'], again['known_at']) == (before['as_at'], before['known_at'])
        said = pr.moments(str(art), before['as_at'], before['known_at'])
        assert said == {'as_at': before['as_at'], 'known_at': before['known_at']}
        entries = [e['name'] for e in pr.entries(str(art), before['as_at'], known_at = before['known_at'])]
        assert not set(entries) & set(made)
        assert [e['name'] for e in pr.timeline(str(art), before['known_at'])] == [e['name'] for e in pr.timeline(str(art), before['known_at'], 'ck', '2999')]
        assert not {e['name'] for e in pr.timeline(str(art), before['known_at'])} & set(made)


def test_as_known_at_a_day_that_is_not_over_is_the_moment_of_the_read(art):
    today = datetime.datetime.now(datetime.timezone.utc)
    if (today.hour, today.minute) >= (23, 58):
        pytest.skip('the UTC day ends within two minutes')
    facts(art, '20201201', {'name': 'v', 'value': 1})
    # an entry that carries a later time of today in its name (a clock that runs ahead, a hand)
    facts(art, today.strftime('%Y%m%d') + '-235959', {'name': 'v', 'value': 2})

    then = pr.state(str(art), today.strftime('%Y%m%d'), 'as_at')
    # the day is asked to its end, and what counts is what is written by now
    assert then['as_at'] == today.strftime('%Y%m%d') + '235959' and then['known_at'] == '20201201235959'
    assert [r['value'] for r in then['records']] == [1]
    assert [r['value'] for r in pr.state(str(art), today.strftime('%Y%m%d'))['records']] == [2]
    assert [e['name'] for e in pr.timeline(str(art), 'as_at')] == ['20201201']


def test_today_for_a_read_is_the_later_of_the_machines_day_and_the_utc_day(art, monkeypatch):
    utc = datetime.datetime.now(datetime.timezone.utc)
    if (utc.hour, utc.minute) >= (23, 58):
        pytest.skip('the UTC day ends within two minutes')
    day = utc.strftime('%Y%m%d')
    real, fired = datetime.date, []

    class Yesterday(real):
        @classmethod
        def today(cls):
            fired.append('behind')
            return utc.date() - datetime.timedelta(days = 1)

    class Tomorrow(real):
        @classmethod
        def today(cls):
            fired.append('ahead')
            return utc.date() + datetime.timedelta(days = 1)

    # a machine west of UTC in its evening: its day is behind the day that entries are named by
    monkeypatch.setattr(pr.datetime, 'date', Yesterday)
    assert pr.ck_day() == day and pr.moment('today') == day + '235959'
    # a machine east of UTC in its morning: its day is ahead
    monkeypatch.setattr(pr.datetime, 'date', Tomorrow)
    ahead = (utc.date() + datetime.timedelta(days = 1)).strftime('%Y%m%d')
    assert pr.ck_day() == ahead and pr.moment('today', end = False) == ahead + '000000'
    monkeypatch.undo()
    assert fired == ['behind', 'behind', 'ahead', 'ahead'], 'the hook on the day of the machine did not fire'


############################################################ the writer
def test_the_name_of_a_new_entry_is_taken_never_shared(art, monkeypatch):
    first = pr.ck_write(str(art), {'facts.yaml': [{'name': 'n', 'value': 1}]}, tag = 'web', at = '20201230101500')
    second = pr.ck_write(str(art), {'facts.yaml': [{'name': 'n', 'value': 2}]}, tag = 'web', at = '20201230101500')
    third = pr.ck_write(str(art), {'facts.yaml': [{'name': 'n', 'value': 3}]}, tag = 'WEB', at = '20201230101500')

    # the counter has three digits, and a name that differs by the case of its letters alone counts as taken
    assert (first, second, third) == ('20201230-101500-web', '20201230-101500-web-001', '20201230-101500-WEB-002')
    assert 'value: 1' in (art / 'ck' / first / 'facts.yaml').read_text(encoding = 'utf-8')

    # another writer made the next name a moment ago - it is in no listing yet: the folder is not written into
    fired, real = [], pr.os.listdir

    def listdir(path = '.'):
        fired.append(path)
        return [n for n in real(path) if n != '20201230-101501-web']

    (art / 'ck' / '20201230-101501-web').mkdir()
    write(art / 'ck' / '20201230-101501-web' / 'facts.yaml', 'list:\n- {name: n, value: 4}\n')
    monkeypatch.setattr(pr.os, 'listdir', listdir)
    fourth = pr.ck_write(str(art), {'facts.yaml': [{'name': 'n', 'value': 5}]}, tag = 'web', at = '20201230101501')
    monkeypatch.undo()

    assert fired, 'the hook on the listing did not fire'
    assert fourth == '20201230-101501-web-001'
    assert 'value: 4' in (art / 'ck' / '20201230-101501-web' / 'facts.yaml').read_text(encoding = 'utf-8')
    assert sorted(os.listdir(str(art / 'ck' / '20201230-101501-web'))) == ['facts.yaml']

    # on a disk that tells WEB from web, a writer holds the name in other letters: it counts as taken there too
    del fired[:]
    monkeypatch.setattr(pr.os, 'listdir', lambda path = '.': fired.append(path) or real(path) + ['20201230-101502-WEB'])
    fifth = pr.ck_write(str(art), {'facts.yaml': [{'name': 'n', 'value': 6}]}, tag = 'web', at = '20201230101502')
    monkeypatch.undo()
    assert fired, 'the hook on the listing did not fire'
    assert fifth == '20201230-101502-web-001'


def test_twelve_entries_of_one_second_are_ranked_in_the_order_written(art):
    story_of_2020(art)
    before = tree(art)
    names = [pr.ck_write(str(art), {'facts.yaml': [{'name': 'n', 'value': i}]}, tag = 'web', at = '20201230101500') for i in range(12)]

    assert names == sorted(names) and len(set(names)) == 12 and names[11] == '20201230-101500-web-011'
    # the entry written last is the one used (and the read says that they are of one second)
    o, = pr.state(str(art), '20201230')['open']
    assert val(art, 'n', '20201230') == 11 and [x['entry'] for x in [o['used']] + o['others']] == names[::-1]
    after = tree(art)
    assert all(after[k] == v for k, v in before.items()) and len(after) == len(before) + 12

    # the day alone is for the first entry of a day only; after it the moment, then the counter
    days = [pr.ck_write(str(art), {'facts.yaml': [{'name': 'n', 'value': 20 + i}]}, precision = 'day', at = '20201231101500') for i in range(3)]
    assert days == ['20201231', '20201231-101500', '20201231-101500-001']


def test_a_write_that_fails_at_its_second_file_leaves_nothing(art, monkeypatch):
    facts(art, '20201201', {'name': 'price', 'value': 10})
    before = tree(art)
    fired, real = [], pr._ck_put

    def put(target, text):
        if not target.endswith('marks.yaml'):
            fired.append(target)
            raise OSError(28, 'no room (made up)')
        return real(target, text)

    monkeypatch.setattr(pr, '_ck_put', put)
    with pytest.raises(OSError):
        pr.ck_write(str(art), {'facts.yaml': [{'name': 'price', 'value': 13}]}, corrects = '20201201')
    monkeypatch.undo()

    assert fired, 'the hook on the writer of a file did not fire'
    assert tree(art) == before and sorted(os.listdir(str(art / 'ck'))) == ['20201201']


def test_a_reader_between_the_two_files_of_a_fix_gets_what_it_got_before(art, monkeypatch):
    facts(art, '20201201', {'name': 'price', 'value': 10})
    facts(art, '20201210', {'name': 'price', 'value': 12})
    seen, real_put, real_replace = {'files': []}, pr._ck_put, pr.os.replace

    def put(target, text):
        # the marks are written first; before the second file is put in place a reader comes by
        seen['files'].append(os.path.basename(target))
        if len(seen['files']) == 2:
            st = pr.state(str(art))
            seen['between'] = (val(art, 'price'), val(art, 'price', '20201205'), st['problems'], pr.entries(str(art))[-1]['files'])
        return real_put(target, text)

    def replace(src, dst):
        # a file on its way has another name, and is no file of its entry for a reader
        seen.setdefault('on its way', []).append((os.path.basename(src), os.path.basename(dst), sorted(os.listdir(os.path.dirname(dst))),
                                                   [e['files'] for e in pr.entries(str(art))][-1]))
        return real_replace(src, dst)

    monkeypatch.setattr(pr, '_ck_put', put)
    monkeypatch.setattr(pr.os, 'replace', replace)
    name = pr.ck_write(str(art), {'facts.yaml': [{'name': 'price', 'value': 11}]}, corrects = '20201201', at = '20201220101500')
    monkeypatch.undo()

    assert seen['files'] == ['marks.yaml', 'facts.yaml'] and 'between' in seen, 'the hook on the writer of a file did not fire'
    assert seen['between'] == (12, 10, ['%s corrects 20201201 and holds no file of records: it is not whole' % name], ['marks.yaml'])
    assert len(seen['on its way']) == 2, 'the hook on the replace did not fire'
    for (src, dst, there, files), want in zip(seen['on its way'], ('marks.yaml', 'facts.yaml')):
        assert dst == want and src.startswith(want + '.tmp-') and src in there and dst not in there and src not in files
    # whole: the fix stands at the place of the entry it corrects, the later entry still holds
    assert val(art, 'price') == 12 and val(art, 'price', '20201205') == 11 and pr.state(str(art))['problems'] == []
    assert sorted(os.listdir(str(art / 'ck' / name))) == ['facts.yaml', 'marks.yaml']


def test_what_a_writer_refuses_leaves_nothing(art):
    story_of_2020(art)
    before, folders = tree(art), sorted(os.listdir(str(art / 'ck')))
    record = {'facts.yaml': [{'name': 'n', 'value': 1}]}
    refused = [dict(tag = 'a b'), dict(tag = 'a/b'), dict(tag = '..'), dict(tag = 'x' * 300), dict(tag = 'web.'), dict(tag = 'web '),
               dict(tag = 'web\n'), dict(tag = '0900'), dict(tag = '093000'), dict(tag = '1200-x'), dict(tag = 'caf\u00e9'),
               dict(corrects = '20190101'), dict(corrects = '..'), dict(corrects = '../ck/20201201'), dict(at = '2020'), dict(at = '20201230101500\n'),
               dict(marks = [{'mark': 'skip', 'entry': 'nosuch'}]), dict(marks = [{'mark': 'delete', 'entry': '20201201'}]),
               dict(folder = '../other/ck'), dict(folder = str(art.parent / 'far')), dict(folder = 'ck/../../x')]

    for words in refused:
        with pytest.raises(pr.Refused):
            pr.ck_write(str(art), record, **words)
    for files in ({'a/b.yaml': []}, {'../x.yaml': []}, {'x.txt': []}, {'a\\b.yaml': []}, {},
                  {'facts.yaml': [{'name': 'n', 'value': 1, 'start_date': 'soon'}]}, {'facts.yaml': [{'name': 'n', 'value': 1, 'start_date': '2020-13-45'}]},
                  {'facts.yaml': [{'name': 'n', 'value': 1, 'start_date': 'now'}]}):
        with pytest.raises(pr.Refused):
            pr.ck_write(str(art), files)
    assert tree(art) == before and sorted(os.listdir(str(art / 'ck'))) == folders and not (art.parent / 'far').exists()

    # a tag of digits that are no time of day, and a start_date with a time, are taken
    name = pr.ck_write(str(art), {'facts.yaml': [{'name': 'n', 'value': 1, 'start_date': '2020-12-30 10:00'}]}, tag = '2460', at = '20201230101500')
    assert name == '20201230-101500-2460' and pr.entry_of(name)['tag'] == '2460'


def test_a_folder_of_entries_stays_inside_its_artifact(art, tmp_path):
    facts(art, '20201201', {'name': 'price', 'value': 10})
    other = tmp_path / 'b'
    facts(other, '20201201', {'name': 'theirs', 'value': 5})
    before = tree(tmp_path)
    reads = [lambda f: pr.state(str(art), folder = f), lambda f: pr.records(str(art), folder = f), lambda f: pr.snapshots(str(art), folder = f),
             lambda f: pr.entries(str(art), folder = f), lambda f: pr.timeline(str(art), folder = f), lambda f: pr.moments(str(art), folder = f),
             lambda f: pr.mark_changes(str(art), {'mark': 'skip', 'entry': '20201201'}, f),
             lambda f: pr.ck_write(str(art), {'facts.yaml': [{'name': 'planted', 'value': 1}]}, folder = f),
             lambda f: pr.ck_write(str(art), {}, folder = f, marks = [{'mark': 'skip', 'entry': '20201201'}])]

    for folder in ('../b/ck', '..', 'ck/../../b/ck', str(other / 'ck'), '/', '\\b\\ck', 'C:ck', 'c:/x', '..\\b\\ck', 'ck\x00'):
        for read in reads:
            with pytest.raises(pr.Refused):
                read(folder)
    assert tree(tmp_path) == before

    # a link inside the artifact that leads out of it is not followed either
    link = art / 'linked'
    try:
        os.symlink(str(other / 'ck'), str(link), target_is_directory = True)
    except (OSError, NotImplementedError, AttributeError):
        try:
            import _winapi
            _winapi.CreateJunction(str(other / 'ck'), str(link))
        except Exception:
            link = None
    if link is not None:
        assert os.path.isdir(str(link / '20201201'))
        for read in reads:
            with pytest.raises(pr.Refused):
                read('linked')
        assert tree(other) == {'ck/20201201/facts.yaml': before['b/ck/20201201/facts.yaml']}

    # a folder inside the artifact is one, also below another
    facts(art / 'scenarios', '20201201', {'name': 'kwh', 'value': 6})
    write(art / 'scenarios' / 'cheap' / '20201201' / 'facts.yaml', 'list:\n- {name: kwh, value: 5}\n')
    assert [r['value'] for r in pr.records(str(art), folder = 'scenarios/ck')] == [6]
    assert [r['value'] for r in pr.records(str(art), folder = 'scenarios/cheap')] == [5]
    assert pr.ck_folder(str(art), 'scenarios\\cheap') == os.path.join(str(art), 'scenarios\\cheap')
