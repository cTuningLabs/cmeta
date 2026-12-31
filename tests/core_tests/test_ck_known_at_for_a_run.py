"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

"As known then" for a whole run (cmeta/core.py, cmeta/protected.py): the `known_at` of the OUTERMOST call - how much
of what was written counts: a moment, or the word `as_at` - holds for that call and every call nested in it, as the
date of the run does. A nested read of dated records (the command `ck`, or the reader's functions) that names no
`known_at` takes it; one that names its own keeps its own; `known_at=as_at` gives each nested read ITS OWN moment.
When the outermost call returns - or raises - nothing of it is left for the next call.

The story: a model category whose commands read two artifacts through nested calls. Each artifact has an entry that
was corrected later, so "as known now", "as known in the middle of March" and "as shown on that day" give three
different totals. Made-up names and numbers only; every date is in 2020. The story runs once, in a cMeta home of its
own under pytest's temporary folder; every step is a process of its own.

    python -m pytest test_ck_known_at_for_a_run.py -q -p no:cacheprovider
"""

import datetime
import json
import os
import pathlib
import subprocess
import sys

import pytest

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# the model: its code is kept in two versions by date, and its commands read two artifacts through nested calls
MODEL_CODE = '''import threading

from cmeta.category import InitCategory
from cmeta import protected as pr

VERSION = %(version)r


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def _cost(self, alias, **more):
        """The cost of one artifact, read by a nested call of the command ck."""
        r = self.cm.access(dict({'category': 'demo.gpu', 'command': 'ck', 'arg1': alias, 'file': 'facts', 'con': False}, **more))
        if r['return'] > 0:
            return r
        cost = [x for x in r['records'] if x['name'] == 'cost'][0]
        return {'return': 0, 'cost': cost['value'], 'from': cost['_entry'], 'as_at': r['as_at'], 'known_at': r.get('known_at')}

    def _both(self, a1 = None, a2 = None):
        read = {}
        for alias, more in (('a1', a1 or {}), ('a2', a2 or {})):
            r = self._cost(alias, **more)
            if r['return'] > 0:
                return r
            read[alias] = r
        return {'return': 0, 'code': VERSION, 'total': read['a1']['cost'] + read['a2']['cost'], 'read': read}

    def _path(self, alias):
        return self.cm.access({'category': 'demo.gpu', 'command': 'find', 'arg1': alias, 'con': False})['artifacts'][0]['path']

    def total_(self, ctx):
        """Two artifacts read through nested calls that name no moment at all."""
        return self._both()

    def own_(self, ctx):
        """The first nested read names its own known_at; the second names none."""
        return self._both(a1 = {'known_at': 'now'})

    def dated_(self, ctx):
        """Each nested read names its own as_at, and no known_at."""
        return self._both(a1 = {'as_at': '20200305'}, a2 = {'as_at': '20200320'})

    def functions_(self, ctx):
        """The same two artifacts read by the reader's functions, with no moment named."""
        out = {'return': 0, 'code': VERSION, 'read': {}}
        for alias in ('a1', 'a2'):
            p = self._path(alias)
            out['read'][alias] = {'records': [x['value'] for x in pr.records(p, file = 'facts') if x['name'] == 'cost'][0],
                                  'state': pr.state(p)['known_at'], 'snapshot': pr.snapshots(p)['sheet.yaml']['data']['revision'],
                                  'entries': len(pr.entries(p)), 'timeline': len(pr.timeline(p))}
        return out

    def fail_(self, ctx):
        """A command that fails in the middle, after its first nested read."""
        r = self._cost('a1')
        raise RuntimeError('a made-up failure after reading %%s' %% r.get('cost'))

    def refuse_(self, ctx):
        """A command that reads, and then returns an error."""
        r = self._cost('a1')
        return {'return': 1, 'error': 'a made-up refusal after reading %%s' %% r.get('cost')}

    def echo_(self, ctx, known_at = None):
        """A command that takes known_at as a parameter of its own: what it was handed, and what the run carries."""
        return {'return': 0, 'handed': known_at, 'run': pr.run_known()}

    def relay_(self, ctx):
        """A nested call of a command that takes known_at, naming none."""
        return self.cm.access({'category': 'demo.sum', 'command': 'echo', 'con': False})

    def threads_(self, ctx):
        """One thread that the command hands its call to (carry), and one that it does not."""
        p, seen = self._path('a1'), {}

        def look(name):
            seen[name] = [pr.run_known(), pr.as_at(), [x['value'] for x in pr.records(p, file = 'facts') if x['name'] == 'cost'][0]]

        threads = [threading.Thread(target = pr.carry(look), args = ('carried',)), threading.Thread(target = look, args = ('plain',))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        return {'return': 0, 'seen': seen}
'''

# a list of calls made one after another in ONE process: what each answered, and what it left behind for the next
CALLS = r'''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr

cm = CMeta()
out = []
for category, command, more in json.loads(sys.argv[1]):
    try:
        r = cm.access(dict({'category': category, 'command': command, 'con': False}, **more))
    except Exception as e:
        r = {'raised': '%s: %s' % (type(e).__name__, e)}
    out.append({'answer': r, 'left': [pr.as_at(), pr.run_moment(), pr.run_known()]})
sys.stdout.write('\n' + json.dumps(out))
'''

FEBRUARY = {'as_at': '2020-02'}


def recs(*records):
    return 'list:\n' + ''.join('- %s\n' % json.dumps(r) for r in records)


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        return e

    def run(self, words, cwd = None):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(), cwd = cwd, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, **kw):
        return self.run(['-m', 'cmeta'] + list(args), **kw)

    def answer(self, *args):
        """(exit code, the answer of a command as -j prints it, its whole output)."""
        rc, out = self.cx(*(list(args) + ['-j']))
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):]), out
        except ValueError:
            return rc, {}, out

    def calls(self, *calls):
        """[{'answer', 'left'}] of calls made one after another in one process - {'failed': the output} when it fails."""
        rc, out = self.run(['-c', CALLS, json.dumps([list(c) for c in calls])])
        try:
            if rc != 0:
                raise ValueError('exit %d' % rc)
            return json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {'failed': out[-3000:]}


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each call answered."""
    box = tmp_path_factory.mktemp('ck-known')
    home = Home(box / 'home')
    repo = box / 'r-run'
    write(repo / '_cmr.yaml', 'artifact: r-run,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(repo / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: demo.gpu,2c3d4e5f60718293\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % CATEGORY_CATEGORY)
    write(repo / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)

    # the model: version 1 in force from 2020-01-01, version 2 from 2020-07-01
    write(repo / 'category' / 'demo.sum' / '_cmeta.yaml',
          "artifact: demo.sum,3d4e5f6071829304\ncategory: %s\nlast_api_version: 2\napi_versions:\n- {version: 1, from: '20200101'}\n"
          "- {version: 2, from: '20200701'}\nbase_category_default_api_versions:\n  '1': 1\n  '2': 1\n" % CATEGORY_CATEGORY)
    for n in (1, 2):
        write(repo / 'category' / 'demo.sum' / 'api' / ('v%d.py' % n), MODEL_CODE % {'version': 'v%d' % n})

    # a1: 10 on 10 January, corrected to 11 on 1 March at 10:00; a2: 20 on 15 January, corrected to 22 on 1 April
    for alias, uid, day, cost, fixed_on, fixed in (('a1', 'a1a1a1a1a1a1a1a1', '20200110', 10, '20200301-100000', 11),
                                                   ('a2', 'a2a2a2a2a2a2a2a2', '20200115', 20, '20200401-100000', 22)):
        folder = repo / 'demo.gpu' / alias
        write(folder / '_cmeta.yaml', 'artifact: %s,%s\ncategory: demo.gpu,2c3d4e5f60718293\ntags:\n- demo\n' % (alias, uid))
        write(folder / 'ck' / day / 'facts.yaml', recs({'name': 'cost', 'value': cost}))
        write(folder / 'ck' / day / 'sheet.yaml', 'revision: A\n')
        write(folder / 'ck' / fixed_on / 'facts.yaml', recs({'name': 'cost', 'value': fixed}))
        write(folder / 'ck' / fixed_on / 'sheet.yaml', 'revision: B\n')
        write(folder / 'ck' / fixed_on / 'marks.yaml', recs({'mark': 'corrects', 'entry': day, 'reason': 'made up'}))

    rc, out = home.cx('repo', 'plug', str(repo), '-q')
    assert rc == 0, out[-400:]
    rc, out = home.cx('--reindex', '-q')
    assert rc == 0, out[-400:]

    s = {'home': home, 'days': {datetime.date.today().strftime('%Y%m%d')}}
    march, then = dict(FEBRUARY, known_at = '20200315'), dict(FEBRUARY, known_at = 'as_at')
    sum_ = lambda command, more = None: ('demo.sum', command, more or {})

    # one process: the same command with no word, a moment, the word as_at - and with no word again
    s['one after another'] = home.calls(sum_('total', FEBRUARY), sum_('total', march), sum_('total', then), sum_('total', FEBRUARY),
                                        sum_('total'), sum_('total', {'known_at': 'as_at'}), sum_('total', {'known_at': '20200315'}),
                                        sum_('total', dict(march, as_at = '2020-09')))
    s['own'] = home.calls(sum_('own', then), sum_('dated', then), sum_('dated', FEBRUARY), sum_('dated', march))
    s['functions'] = home.calls(sum_('functions', FEBRUARY), sum_('functions', march), sum_('functions', then), sum_('functions', FEBRUARY))
    s['failing'] = home.calls(sum_('fail', then), sum_('total', FEBRUARY), sum_('refuse', then), sum_('total', FEBRUARY),
                              sum_('total', dict(FEBRUARY, known_at = 'not-a-moment')), sum_('total', FEBRUARY),
                              sum_('total', {'as_at': 'not-a-date', 'known_at': 'as_at'}), sum_('total', FEBRUARY))
    s['handed'] = home.calls(sum_('echo', {'known_at': '2020-03-15'}), sum_('echo'), sum_('relay', {'known_at': '20200315'}), sum_('relay'),
                             sum_('relay', then), sum_('echo', {'known_at': ' As_At '}))
    s['first level'] = home.calls(('demo.gpu', 'ck', dict(FEBRUARY, arg1 = 'a1', file = 'facts')),
                                  ('demo.gpu', 'ck', dict(march, arg1 = 'a2', file = 'facts')),
                                  ('demo.gpu', 'ck', dict(FEBRUARY, arg1 = 'a1', file = 'facts', known_at = ' As_At ')),
                                  ('demo.gpu', 'ck', dict(FEBRUARY, arg1 = 'a1', entries = True, known_at = 'as_at')),
                                  ('demo.gpu', 'ck', dict(arg1 = 'a1', timeline = True, known_at = '20200201')),
                                  ('demo.gpu', 'ck', dict(FEBRUARY, arg1 = 'a1', known_at = 'not-a-moment')),
                                  ('demo.gpu', 'ck', dict(FEBRUARY, arg1 = 'a1', file = 'facts', known_at = '')),
                                  ('demo.gpu', 'ck', dict(FEBRUARY, arg1 = 'a1', file = 'facts')))
    s['with a time'] = home.calls(sum_('total', {'as_at': '20200301-0900', 'known_at': 'as_at'}),
                                  sum_('total', {'as_at': '20200301-1100', 'known_at': 'as_at'}),
                                  sum_('total', {'as_at': '2020-02', 'known_at': '20200301-0900'}),
                                  sum_('total', {'as_at': '2020-02', 'known_at': '20200301-1100'}))
    s['threads'] = home.calls(sum_('threads', then), sum_('threads', FEBRUARY))

    # whole command lines
    s['line then'] = home.answer('demo.sum', 'total', '--as_at=2020-02', '--known_at=as_at')
    s['line now'] = home.answer('demo.sum', 'total', '--as_at=2020-02')
    s['line march'] = home.answer('demo.sum', 'total', '--as_at=2020-02', '--known_at=2020-03-15')
    s['line bad'] = home.cx('demo.sum', 'total', '--as_at=2020-02', '--known_at=not-a-moment')
    s['line ck'] = home.answer('demo.gpu', 'ck', 'a1', '--file=facts', '--as_at=2020-02', '--known_at=as_at')

    # the record of a run (--repro), written where the command line was typed
    (box / 'typed').mkdir()
    rc, out = home.cx('demo.sum', 'total', '--as_at=2020-02', '--known_at=as_at', '--repro', cwd = str(box / 'typed'))
    s['repro'] = (rc, json.loads((box / 'typed' / 'cmeta-repro-input2.json').read_text(encoding = 'utf-8')) if rc == 0 else out[-400:])
    rc, out = home.cx('demo.sum', 'total', '--as_at=2020-02', '--repro', cwd = str(box / 'typed'))
    s['repro without'] = (rc, json.loads((box / 'typed' / 'cmeta-repro-input2.json').read_text(encoding = 'utf-8')) if rc == 0 else out[-400:])
    s['days'].add(datetime.date.today().strftime('%Y%m%d'))
    return s


def fine(calls):
    """The calls of one process that ran to its end."""
    assert isinstance(calls, list), calls.get('failed')
    return calls


def costs(call):
    """(the cost read of a1, the cost read of a2, the total) of an answer of the model."""
    r = call['answer']
    assert r.get('return') == 0, r
    return r['read']['a1']['cost'], r['read']['a2']['cost'], r['total']


NOTHING_LEFT = [None, None, None]


############################################################ the word of the outermost call reaches the nested reads
def test_a_nested_read_that_names_none_takes_the_known_at_of_the_run(story):
    now, march, then, again = fine(story['one after another'])[:4]
    # as known now: both corrections count; as known in the middle of March: the first one alone; as shown then: none
    assert costs(now) == (11, 22, 33)
    assert costs(march) == (11, 20, 31)
    assert costs(then) == (10, 20, 30)

    # the nested answers say the moment they were read with, to the second: where the run names nothing, the moment
    # of the latest entry that each read counted
    assert [now['answer']['read'][a]['known_at'] for a in ('a1', 'a2')] == ['20200301100000', '20200401100000']
    assert [march['answer']['read'][a]['known_at'] for a in ('a1', 'a2')] == ['20200315235959', '20200315235959']
    assert [then['answer']['read'][a]['known_at'] for a in ('a1', 'a2')] == ['20200229235959', '20200229235959']
    assert then['answer']['read']['a1']['from'] == '20200110' and now['answer']['read']['a1']['from'] == '20200301-100000'
    assert all(c['answer']['read']['a1']['as_at'] == '20200229' for c in (now, march, then))


def test_two_calls_after_one_another_leave_nothing_over(story):
    calls = fine(story['one after another'])
    now, march, then, again = calls[:4]
    assert costs(again) == costs(now) == (11, 22, 33) and again['answer'] == now['answer']
    assert all(c['left'] == NOTHING_LEFT for c in calls)


def test_the_word_without_a_date_and_with_another_date(story):
    calls = fine(story['one after another'])
    today, then_today, march_today, september = calls[4:]
    assert costs(today) == (11, 22, 33) and today['answer']['read']['a1']['as_at'] in story['days']
    # as_at for a run without a date: each read's own moment is today, as far as it is written - the answer says the
    # latest entry that it counted
    assert costs(then_today) == (11, 22, 33) and then_today['answer']['read']['a1']['known_at'] == '20200301100000'
    assert costs(march_today) == (11, 20, 31)
    # the date of the run chooses the code, the known_at of the run the records: the second version with what March knew
    assert september['answer']['code'] == 'v2' and march_today['answer']['code'] == 'v2' and costs(september) == (11, 20, 31)
    assert calls[0]['answer']['code'] == 'v1'


def test_a_nested_read_that_names_its_own_keeps_its_own(story):
    own, dated_then, dated_now, dated_march = fine(story['own'])
    # the first read says "now" itself, the second takes the word of the run
    assert costs(own) == (11, 20, 31)
    assert [own['answer']['read'][a]['known_at'] for a in ('a1', 'a2')] == ['20200301100000', '20200229235959']


def test_as_at_for_a_run_is_each_nested_reads_own_moment(story):
    own, dated_then, dated_now, dated_march = fine(story['own'])
    # the run is of February; a1 is read as of 5 March (its correction of 1 March was written by then), a2 as of
    # 20 March (its correction of 1 April was not)
    assert costs(dated_then) == (11, 20, 31)
    assert [dated_then['answer']['read'][a]['as_at'] for a in ('a1', 'a2')] == ['20200305', '20200320']
    assert costs(dated_now) == (11, 22, 33)
    assert costs(dated_march) == (11, 20, 31)
    assert all(c['left'] == NOTHING_LEFT for c in (own, dated_then, dated_now, dated_march))


def test_the_readers_functions_take_the_known_at_of_the_run_too(story):
    now, march, then, again = fine(story['functions'])
    read = lambda call, what: [call['answer']['read'][a][what] for a in ('a1', 'a2')]
    assert read(now, 'records') == [11, 22] and read(march, 'records') == [11, 20] and read(then, 'records') == [10, 20]
    assert read(now, 'state') == ['20200301100000', '20200401100000'] and read(march, 'state') == ['20200315235959'] * 2
    assert read(then, 'state') == ['20200229235959'] * 2
    assert read(now, 'snapshot') == ['B', 'B'] and read(march, 'snapshot') == ['B', 'A'] and read(then, 'snapshot') == ['A', 'A']
    # the entries and the timeline: what was written by then
    assert read(now, 'entries') == [2, 2] and read(march, 'entries') == [2, 1] and read(then, 'entries') == [1, 1]
    # (the timeline has no moment asked of its own: the word as_at is "now" for it, as when it is named by hand)
    assert read(now, 'timeline') == [2, 2] and read(march, 'timeline') == [2, 1] and read(then, 'timeline') == [2, 2]
    assert again['answer'] == now['answer'] and all(c['left'] == NOTHING_LEFT for c in (now, march, then, again))


############################################################ nothing is left behind
def test_a_call_that_fails_in_the_middle_leaves_nothing_behind(story):
    failed, after, refused, after_refusal, bad_word, after_bad_word, bad_date, after_bad_date = fine(story['failing'])
    assert failed['answer'] == {'raised': 'RuntimeError: a made-up failure after reading 10'} and failed['left'] == NOTHING_LEFT
    assert costs(after) == (11, 22, 33)

    assert refused['answer']['return'] == 1 and refused['answer']['error'] == 'a made-up refusal after reading 10'
    assert refused['left'] == NOTHING_LEFT and costs(after_refusal) == (11, 22, 33)


def test_a_word_that_is_no_moment_is_refused_before_anything_runs(story):
    failed, after, refused, after_refusal, bad_word, after_bad_word, bad_date, after_bad_date = fine(story['failing'])
    assert bad_word['answer']['return'] == 1 and 'not a date' in bad_word['answer']['error'] and 'not-a-moment' in bad_word['answer']['error']
    assert bad_word['left'] == NOTHING_LEFT and costs(after_bad_word) == (11, 22, 33)
    # a date that is none, with a word that is fine: nothing of either is left
    assert bad_date['answer']['return'] == 1 and 'not-a-date' in bad_date['answer']['error']
    assert bad_date['left'] == NOTHING_LEFT and costs(after_bad_date) == (11, 22, 33)

    rc, out = story['line bad']
    assert rc != 0 and 'not a date' in out and 'Traceback' not in out


############################################################ what exists stays as it is
def test_a_command_that_takes_known_at_is_still_handed_it(story):
    named, none, relayed, relayed_none, relayed_then, spaced = fine(story['handed'])
    # the outermost call: the word as it was given; a nested call that names none: the word of the run
    assert named['answer'] == {'return': 0, 'handed': '2020-03-15', 'run': '2020-03-15'}
    assert none['answer'] == {'return': 0, 'handed': None, 'run': None}
    assert relayed['answer'] == {'return': 0, 'handed': '20200315', 'run': '20200315'}
    assert relayed_none['answer'] == {'return': 0, 'handed': None, 'run': None}
    assert relayed_then['answer'] == {'return': 0, 'handed': 'as_at', 'run': 'as_at'}
    assert spaced['answer']['handed'] == ' As_At '
    assert all(c['left'] == NOTHING_LEFT for c in (named, none, relayed, relayed_none, relayed_then, spaced))


def test_a_first_level_read_is_what_it_was(story):
    plain, march, spaced, entries, timeline, bad, empty, again = fine(story['first level'])
    value = lambda call: [x['value'] for x in call['answer']['records'] if x['name'] == 'cost']
    # without the word: the best values known now - the answer says the moment of the latest entry that it counted,
    # and the same read gives the same answer
    assert value(plain) == [11] and plain['answer']['known_at'] == '20200301100000' and again['answer'] == plain['answer']
    # with it: read as known then, and the answer says the moment as it resolved, to the second
    assert value(march) == [20] and march['answer']['known_at'] == '20200315235959'
    assert value(spaced) == [10] and spaced['answer']['known_at'] == '20200229235959'
    assert [e['name'] for e in entries['answer']['entries']] == ['20200110'] and entries['answer']['known_at'] == '20200229235959'
    assert [e['name'] for e in timeline['answer']['timeline']] == ['20200110'] and timeline['answer']['known_at'] == '20200201235959'
    assert bad['answer']['return'] == 1 and 'not a date' in bad['answer']['error']
    # an empty word is no word
    assert empty['answer'] == plain['answer']
    assert all(c['left'] == NOTHING_LEFT for c in (plain, march, spaced, entries, timeline, bad, empty, again))


def test_a_run_with_a_time(story):
    before, after, known_before, known_after = fine(story['with a time'])
    # the correction of a1 was written on 1 March at 10:00
    assert costs(before) == (10, 20, 30) and costs(after) == (11, 20, 31)
    assert costs(known_before) == (10, 20, 30) and costs(known_after) == (11, 20, 31)


def test_a_thread_gets_the_word_only_when_the_call_is_handed_to_it(story):
    then, now = fine(story['threads'])
    assert then['answer']['seen'] == {'carried': ['as_at', '20200229', 10], 'plain': [None, None, 11]}
    assert now['answer']['seen'] == {'carried': [None, '20200229', 11], 'plain': [None, None, 11]}
    assert then['left'] == NOTHING_LEFT


def test_the_same_from_a_command_line(story):
    rc, r, out = story['line then']
    assert rc == 0 and (r['read']['a1']['cost'], r['read']['a2']['cost'], r['total']) == (10, 20, 30), out[-400:]
    rc, r, out = story['line now']
    assert rc == 0 and r['total'] == 33 and r['read']['a1']['known_at'] == '20200301100000'
    rc, r, out = story['line march']
    assert rc == 0 and r['total'] == 31 and r['read']['a2']['known_at'] == '20200315235959'

    rc, r, out = story['line ck']
    assert rc == 0 and [x['value'] for x in r['records']] == [10] and r['known_at'] == '20200229235959'


def test_the_record_of_a_run_keeps_the_word(story):
    rc, kept = story['repro']
    assert rc == 0 and kept == {'api': '1', 'as_at': '20200229', 'known_at': 'as_at'}, kept
    rc, kept = story['repro without']
    assert rc == 0 and kept == {'api': '1', 'as_at': '20200229'}, kept
