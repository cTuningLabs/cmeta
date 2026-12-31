"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The code of a category kept in time. A category that says `api_dated: yes` in its `_cmeta` keeps its code in dated
entries beside its dated records: `ck/<YYYYMMDD>[-<tag>]/api/v<N>.py`, with the helper modules of that code in the
same folder. The code of an entry counts from its day. A call runs the code that is in force on the date of the run
(`as_at` of the outermost call; today without one): the newest entry not later than it - before the first entry the
code of the folder `api`, as for every category, and where there is none, nothing (an error: later code is never
run in its place). The API version is chosen as before (`--api`, `api_versions`, `last_api_version`); the date then
says which FILE of that version runs. A category that does not say the word runs its folder `api`, whatever lies
under `ck`.

The commands of the category `category`: `code` (what is in force on a day, and the entries that there are) and
`code_add` (a new dated entry, a copy of the code in force on its day, never written over).

Made-up names only; every date of the story is in 2020 or in 2999, so the answers do not move with the day the test
runs. The whole story runs once, in a cMeta home of its own under pytest's temporary folder; every command is a
process of its own.

    python -m pytest test_code_in_time.py -q -p no:cacheprovider
"""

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
TIMED_UID = '2c3d4e5f60718293'

# the code of a category in one of its states: it says which one it is, and which helper module it found beside it
CODE = '''from cmeta.category import InitCategory
from . import helper

LABEL = %(label)r


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def which_(self, ctx):
        """Which code runs."""
        import os
        return {'return': 0, 'label': LABEL, 'helper': helper.NAME, 'file': os.path.relpath(__file__, self.path).replace(os.sep, '/'),
                'entry': self.code_entry, 'place': os.path.basename(self.path), 'api': str(self.api_version),
                'code_path': None if self.code_path is None else os.path.relpath(self.code_path, self.path).replace(os.sep, '/')}

    def boom_(self, ctx):
        """A failure inside this code."""
        raise RuntimeError('a made-up failure of ' + LABEL)
%(more)s'''

ONLY_MARCH = '''
    def only_march_(self, ctx):
        """A command that the code of March alone has."""
        return {'return': 0, 'label': LABEL}
'''

# a category of its own whose command calls the one above: what a NESTED call runs
OUTER = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def calls_(self, ctx):
        """What a command that this one calls runs."""
        r = self.cm.access({'category': 'demo.timed', 'command': 'which', 'con': False})
        return {'return': r['return'], 'label': r.get('label'), 'entry': r.get('entry'), 'error': r.get('error')}
'''

# one process that asks for several dates, one after another, and from a thread
CALL = r'''
import importlib, json, os, pathlib, sys, threading, time
from cmeta import CMeta

cm = CMeta()
category = pathlib.Path(sys.argv[1])
out = {}


def which(**words):
    r = cm.access(dict({'category': 'demo.timed', 'command': 'which', 'con': False}, **words))
    return {k: r.get(k) for k in ('return', 'label', 'helper', 'entry', 'error') if k in r}


out['march'] = which(as_at = '2020-03-15')
out['august'] = which(as_at = '20200815')
out['march again'] = which(as_at = '2020-03-15')
out['no date'] = which()

# an entry that is added while the process runs is found by the next call
entry = category / 'ck' / '20200801' / 'api'
entry.mkdir(parents = True)
(entry / 'v1.py').write_bytes(sys.argv[2].replace('@@LABEL@@', 'august').encode('utf-8'))
(entry / 'helper.py').write_bytes(b"NAME = 'helper of august'\n")
out['august after a new entry'] = which(as_at = '20200815')
out['march after a new entry'] = which(as_at = '2020-03-15')

# the file of an entry that changes on the disk is loaded again, with its helper
(entry / 'v1.py').write_bytes(sys.argv[2].replace('@@LABEL@@', 'august, changed').encode('utf-8'))
(entry / 'helper.py').write_bytes(b"NAME = 'helper of august, changed'\n")
later = time.time() + 5
os.utime(entry / 'v1.py', (later, later))
os.utime(entry / 'helper.py', (later, later))
out['august after its file changed'] = which(as_at = '20200815')

# another thread has no date of the run: the code of today
def work():
    out['in a thread'] = which()

t = threading.Thread(target = work)
t.start()
t.join()

# a call that may write into no repository adds no code either
r = cm.access({'category': 'category', 'command': 'code_add', 'arg1': 'demo.silent', 'day': '20201001', 'write_repos': 'none', 'con': False})
out['code_add without the right to write'] = {'return': r['return'], 'error': r.get('error'),
                                              'made': (category.parent / 'demo.silent' / 'ck' / '20201001').exists()}

# the category's own package, by its name, is the folder api - whatever dated code was loaded
m = importlib.import_module('demo_timed_%s.api.helper' % sys.argv[3])
out['package by its name'] = m.NAME
out['packages of entries'] = sorted(set(n.rsplit('.', 1)[0].split('.')[-1][:15] for n in sys.modules if n.startswith('demo_timed_') and '.api_at_' in n and n.endswith('.v1')))
sys.stdout.write('ANSWER ' + json.dumps(out, default = str))
'''

SHOWN = ('return', 'error', 'label', 'helper', 'file', 'entry', 'place', 'api', 'code_path', 'code')


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def meta(name, uid, more = ''):
    return ("artifact: %s,%s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n  '2': 1\n%s"
            % (name, uid, CATEGORY_CATEGORY, more))


def code_of(folder, label, more = ''):
    write(folder / 'v1.py', CODE % {'label': label, 'more': more})
    write(folder / 'helper.py', 'NAME = %r\n' % ('helper of ' + label))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each command answered."""
    box = tmp_path_factory.mktemp('code-in-time')
    home = box / 'home'
    home.mkdir()
    pub = box / 'r-pub'
    write(pub / '_cmr.yaml', 'artifact: r-pub,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)

    # demo.timed: says the word; the folder api, four dated entries (two of one day), one of a far year
    timed = pub / 'category' / 'demo.timed'
    write(timed / '_cmeta.yaml', meta('demo.timed', TIMED_UID, 'api_dated: yes\n'))
    code_of(timed / 'api', 'the folder api')
    code_of(timed / 'ck' / '20200301' / 'api', 'march', ONLY_MARCH)
    code_of(timed / 'ck' / '20200701' / 'api', 'july')
    code_of(timed / 'ck' / '20200701-fix' / 'api', 'july, corrected')
    code_of(timed / 'ck' / '29990101' / 'api', 'the far year')
    write(timed / 'ck' / '20200301' / 'notes.yaml', 'list:\n- {name: a-record, value: 1}\n')      # (a dated record beside the code)

    # demo.silent: the same folders, and it does NOT say the word
    silent = pub / 'category' / 'demo.silent'
    write(silent / '_cmeta.yaml', meta('demo.silent', '3d4e5f6071829304'))
    code_of(silent / 'api', 'the folder api')
    code_of(silent / 'ck' / '20200301' / 'api', 'march')

    # demo.born: says the word and has no folder api - its first code is of June
    born = pub / 'category' / 'demo.born'
    write(born / '_cmeta.yaml', meta('demo.born', '4e5f607182930415', 'api_dated: yes\n'))
    code_of(born / 'ck' / '20200601' / 'api', 'june')

    # demo.both: versions by date (api_versions) AND dated entries - v2 counts from July, its dated code from September
    both = pub / 'category' / 'demo.both'
    write(both / '_cmeta.yaml', meta('demo.both', '5f60718293041526', "last_api_version: 2\napi_dated: yes\napi_versions:\n- {version: 1, from: '20200101'}\n"
                                     "- {version: 2, from: '20200701'}\n").replace('last_api_version: 1\n', '', 1))
    code_of(both / 'api', 'v1 of the folder api')
    write(both / 'api' / 'v2.py', CODE % {'label': 'v2 of the folder api', 'more': ''})
    write(both / 'ck' / '20200901' / 'api' / 'v2.py', CODE % {'label': 'v2 of september', 'more': ''})
    write(both / 'ck' / '20200901' / 'api' / 'helper.py', "NAME = 'helper of september'\n")

    # demo.outer: a plain category whose command calls demo.timed
    write(pub / 'category' / 'demo.outer' / '_cmeta.yaml', meta('demo.outer', '6071829304152637'))
    write(pub / 'category' / 'demo.outer' / 'api' / 'v1.py', OUTER)

    # demo.fresh: a plain category, for code_add
    fresh = pub / 'category' / 'demo.fresh'
    write(fresh / '_cmeta.yaml', meta('demo.fresh', '7182930415263748'))
    code_of(fresh / 'api', 'the folder api')

    env = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
    env.update({'CMETA_HOME': str(home), 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})

    def run(words, cwd = None):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = env,
                           timeout = 600, cwd = cwd)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def answer(*args, **kw):
        rc, out = run(['-m', 'cmeta'] + list(args) + ['-j'], **kw)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            r = json.loads(tail[tail.index('{'):])
        except ValueError:
            r = {'error': out[-600:]}
        return dict({k: r[k] for k in SHOWN if k in r}, rc = rc)

    plugged = run(['-m', 'cmeta', 'repo', 'plug', str(pub), '-q'])
    assert plugged[0] == 0, plugged[1][-300:]
    indexed = run(['-m', 'cmeta', '--reindex', '-q'])
    assert indexed[0] == 0, indexed[1][-300:]

    s = {}

    # --- the date says which code runs
    s['no date'] = answer('demo.timed', 'which')
    s['before the first entry'] = answer('demo.timed', 'which', '--as_at=2020-02')
    s['march'] = answer('demo.timed', 'which', '--as_at=2020-03-15')
    s['the day of an entry'] = answer('demo.timed', 'which', '--as_at=20200301')
    s['the day before an entry'] = answer('demo.timed', 'which', '--as_at=20200630')
    s['two entries of one day'] = answer('demo.timed', 'which', '--as_at=20200701')
    s['the far year'] = answer('demo.timed', 'which', '--as_at=2999-06')
    s['a version asked for'] = answer('demo.timed', 'which', '--as_at=2020-03-15', '--api=1')
    s['a version that is nowhere'] = answer('demo.timed', 'which', '--as_at=2020-03-15', '--api=7')
    s['a command of march, in march'] = answer('demo.timed', 'only_march', '--as_at=2020-03-15')
    s['a command of march, today'] = answer('demo.timed', 'only_march')
    s['the common commands'] = answer('demo.timed', 'find', 'nothing-of-that-name', '--as_at=2020-03-15')

    rc, out = run(['-m', 'cmeta', 'demo.timed', 'boom', '--as_at=2020-03-15'])
    s['a failure'] = {'rc': rc, 'names the dated file': 'ck/20200301/api/v1.py' in out.replace('\\', '/'), 'says': 'a made-up failure of march' in out}

    rc, out = run(['-m', 'cmeta', 'demo.timed', '--as_at=2020-03-15'])
    s['the commands of march'] = {'rc': rc, 'only_march': 'only_march' in out, 'the dated file': 'ck/20200301/api/v1.py' in out.replace('\\', '/')}
    rc, out = run(['-m', 'cmeta', 'demo.timed'])
    s['the commands of today'] = {'rc': rc, 'only_march': 'only_march' in out}

    # --- a category that does not say the word; one that has no folder api; versions by date beside dated entries
    s['silent'] = answer('demo.silent', 'which', '--as_at=2020-03-15')
    s['silent, no date'] = answer('demo.silent', 'which')
    s['born, before its first code'] = answer('demo.born', 'which', '--as_at=2020-03')
    s['born, the common commands alone'] = answer('demo.born', 'find', 'nothing-of-that-name', '--as_at=2020-03', '--base')
    s['born, later'] = answer('demo.born', 'which', '--as_at=2020-07')
    s['both, march'] = answer('demo.both', 'which', '--as_at=2020-03')
    s['both, august'] = answer('demo.both', 'which', '--as_at=2020-08')
    s['both, october'] = answer('demo.both', 'which', '--as_at=2020-10')
    s['both, october, v1 asked for'] = answer('demo.both', 'which', '--as_at=2020-10', '--api=1')

    # --- a nested call keeps the date of the run
    s['nested, march'] = answer('demo.outer', 'calls', '--as_at=2020-03-15')
    s['nested, no date'] = answer('demo.outer', 'calls')

    # --- what is kept of a run for a replay names the entry
    where = box / 'replay'
    where.mkdir()
    run(['-m', 'cmeta', 'demo.timed', 'which', '--as_at=2020-03-15', '--repro'], cwd = str(where))
    try:
        s['replay'] = json.loads((where / 'cmeta-repro-input2.json').read_text(encoding = 'utf-8'))
    except (OSError, ValueError) as e:
        s['replay'] = {'error': str(e)}
    where2 = box / 'replay-silent'
    where2.mkdir()
    run(['-m', 'cmeta', 'demo.silent', 'which', '--as_at=2020-03-15', '--repro'], cwd = str(where2))
    try:
        s['replay, silent'] = json.loads((where2 / 'cmeta-repro-input2.json').read_text(encoding = 'utf-8'))
    except (OSError, ValueError) as e:
        s['replay, silent'] = {'error': str(e)}

    # --- the commands of the category `category`
    def said(*args):
        rc, out = run(['-m', 'cmeta'] + list(args) + ['-j'])
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return dict(json.loads(tail[tail.index('{'):]), rc = rc)
        except ValueError:
            return {'error': out[-600:], 'rc': rc}

    s['code, march'] = said('category', 'code', 'demo.timed', '--as_at=2020-03-15')
    s['code, silent'] = said('category', 'code', 'demo.silent')
    s['code_add, a part of a date'] = said('category', 'code_add', 'demo.fresh', '--day=2020-09')
    s['code_add'] = said('category', 'code_add', 'demo.fresh', '--day=2020-09-01')
    s['fresh says the word'] = 'api_dated: true' in (fresh / '_cmeta.yaml').read_text(encoding = 'utf-8').lower()
    s['fresh, the entry'] = sorted(p.name for p in (fresh / 'ck' / '20200901' / 'api').iterdir())
    s['fresh, before'] = answer('demo.fresh', 'which', '--as_at=2020-08')
    s['fresh, after'] = answer('demo.fresh', 'which', '--as_at=2020-10')
    write(fresh / 'ck' / '20200901' / 'api' / 'v1.py', CODE % {'label': 'september', 'more': ''})
    s['fresh, after its entry was written'] = answer('demo.fresh', 'which', '--as_at=2020-10')
    s['code_add, a second time'] = said('category', 'code_add', 'demo.fresh', '--day=2020-09-01')
    s['fresh, the entry kept'] = 'september' in (fresh / 'ck' / '20200901' / 'api' / 'v1.py').read_text(encoding = 'utf-8')
    s['code_add, a correction'] = said('category', 'code_add', 'demo.fresh', '--day=2020-09-01', '--tag=fix')
    s['fresh, the correction'] = answer('demo.fresh', 'which', '--as_at=2020-10')
    s['code_add, a far day'] = said('category', 'code_add', 'demo.fresh', '--day=29990101')
    s['fresh, today'] = answer('demo.fresh', 'which')
    s['fresh, the far day'] = answer('demo.fresh', 'which', '--as_at=29990101')

    # --- one process, several dates
    script = box / 'call.py'
    write(script, CALL)
    rc, out = run([str(script), str(timed), CODE % {'label': '@@LABEL@@', 'more': ''}, TIMED_UID])
    assert rc == 0 and 'ANSWER ' in out, out[-900:]
    s['one process'] = json.loads(out[out.index('ANSWER ') + 7:])

    return s


def test_without_a_date_the_newest_entry_that_is_in_force_today_runs(story):
    r = story['no date']
    assert (r['rc'], r['label'], r['entry'], r['helper']) == (0, 'july, corrected', '20200701-fix', 'helper of july, corrected'), r


def test_an_entry_of_a_later_day_is_not_run_before_its_day(story):
    assert story['no date']['label'] != 'the far year'
    assert story['the day before an entry']['label'] == 'march', story['the day before an entry']


def test_a_date_runs_the_code_that_was_in_force_then_with_its_own_helper(story):
    r = story['march']
    assert (r['rc'], r['label'], r['helper'], r['entry'], r['file']) == (0, 'march', 'helper of march', '20200301', 'ck/20200301/api/v1.py'), r


def test_an_entry_counts_from_its_own_day(story):
    assert story['the day of an entry']['label'] == 'march', story['the day of an entry']


def test_before_the_first_entry_the_folder_api_is_in_force(story):
    r = story['before the first entry']
    assert (r['rc'], r['label'], r['helper'], r['entry'], r['file']) == (0, 'the folder api', 'helper of the folder api', None, 'api/v1.py'), r


def test_of_two_entries_of_one_day_the_later_name_runs(story):
    r = story['two entries of one day']
    assert (r['label'], r['entry']) == ('july, corrected', '20200701-fix'), r


def test_a_date_after_a_planned_entry_runs_it(story):
    assert (story['the far year']['label'], story['the far year']['entry']) == ('the far year', '29990101'), story['the far year']


def test_the_place_of_the_category_stays_its_own_folder_and_the_entry_is_said(story):
    r = story['march']
    assert (r['place'], r['code_path'], r['api']) == ('demo.timed', 'ck/20200301', '1'), r
    assert story['before the first entry']['code_path'] is None


def test_a_version_asked_for_runs_its_dated_code_of_that_date(story):
    r = story['a version asked for']
    assert (r['rc'], r['label'], r['entry']) == (0, 'march', '20200301'), r


def test_a_version_that_is_nowhere_is_refused_as_before(story):
    r = story['a version that is nowhere']
    assert r['rc'] != 0 and "couldn't find category API" in r['error'] and 'v7.py' in r['error'], r


def test_a_command_exists_on_the_dates_on_which_its_code_was_in_force(story):
    assert (story['a command of march, in march']['rc'], story['a command of march, in march']['label']) == (0, 'march')
    r = story['a command of march, today']
    assert r['rc'] != 0 and "doesn't exist" in r['error'], r


def test_the_common_commands_run_as_before(story):
    assert story['the common commands']['rc'] in (0, 16), story['the common commands']
    assert "no code of category" not in str(story['the common commands'].get('error'))


def test_a_failure_names_the_file_of_the_dated_entry(story):
    assert story['a failure'] == {'rc': 1, 'names the dated file': True, 'says': True}, story['a failure']


def test_the_list_of_commands_is_the_one_of_the_date(story):
    assert story['the commands of march'] == {'rc': 0, 'only_march': True, 'the dated file': True}, story['the commands of march']
    assert story['the commands of today'] == {'rc': 0, 'only_march': False}, story['the commands of today']


def test_a_category_that_does_not_say_the_word_runs_its_folder_api_whatever_lies_under_ck(story):
    for name in ('silent', 'silent, no date'):
        r = story[name]
        assert (r['rc'], r['label'], r['entry'], r['file']) == (0, 'the folder api', None, 'api/v1.py'), (name, r)


def test_before_the_first_code_of_a_category_nothing_is_run_and_no_later_code_in_its_place(story):
    r = story['born, before its first code']
    assert r['rc'] != 0 and 'label' not in r, r
    assert 'no code of category "demo.born"' in r['error'] and 'was in force on 20200331' in r['error'] and 'its first dated code is of 20200601' in r['error'], r


def test_the_common_commands_alone_can_be_asked_for_before_the_first_code(story):
    r = story['born, the common commands alone']
    assert 'no code of category' not in str(r.get('error')), r


def test_from_its_first_code_on_such_a_category_runs(story):
    assert (story['born, later']['rc'], story['born, later']['label']) == (0, 'june'), story['born, later']


def test_versions_by_date_choose_the_version_and_the_entries_its_file(story):
    assert (story['both, march']['label'], story['both, march']['api'], story['both, march']['entry']) == ('v1 of the folder api', '1', None), story['both, march']
    assert (story['both, august']['label'], story['both, august']['api'], story['both, august']['entry']) == ('v2 of the folder api', '2', None), story['both, august']
    r = story['both, october']
    assert (r['label'], r['api'], r['entry'], r['helper']) == ('v2 of september', '2', '20200901', 'helper of september'), r


def test_a_version_asked_for_wins_over_the_versions_by_date(story):
    r = story['both, october, v1 asked for']
    assert (r['rc'], r['label'], r['api'], r['entry']) == (0, 'v1 of the folder api', '1', None), r


def test_a_nested_call_runs_the_code_of_the_date_of_the_run(story):
    assert (story['nested, march']['rc'], story['nested, march']['label'], story['nested, march']['entry']) == (0, 'march', '20200301'), story['nested, march']
    assert story['nested, no date']['label'] == 'july, corrected', story['nested, no date']


def test_what_is_kept_for_a_replay_names_the_entry_that_ran(story):
    r = story['replay']
    assert (r.get('api'), r.get('as_at'), r.get('api_code')) == ('1', '20200315', '20200301'), r
    assert 'api_code' not in story['replay, silent'] and story['replay, silent'].get('api') == '1', story['replay, silent']


def test_code_says_what_is_in_force_on_a_day_and_the_entries_that_there_are(story):
    r = story['code, march']
    assert (r['rc'], r['api_dated'], r['as_at']) == (0, True, '20200315'), r
    (v,) = r['versions']
    assert v['version'] == '1' and v['in_force']['entry'] == '20200301', v
    assert [(e['name'], e['state']) for e in v['entries']] == [('20200301', 'in force'), ('20200701', 'later'), ('20200701-fix', 'later'), ('29990101', 'later')], v


def test_code_says_of_a_category_without_the_word_that_its_folder_api_runs(story):
    r = story['code, silent']
    assert (r['rc'], r['api_dated']) == (0, False), r
    assert r['versions'][0]['in_force']['entry'] is None and [e['name'] for e in r['versions'][0]['entries']] == ['20200301'], r


def test_code_add_makes_an_entry_from_the_code_in_force_and_the_category_says_the_word(story):
    r = story['code_add']
    assert (r['rc'], r['entry'], r['copied_from'], r['declared'], r['files']) == (0, '20200901', None, True, 2), r
    assert story['fresh says the word'] is True
    assert story['fresh, the entry'] == ['helper.py', 'v1.py'], story['fresh, the entry']
    assert (story['fresh, before']['label'], story['fresh, before']['entry']) == ('the folder api', None), story['fresh, before']
    assert (story['fresh, after']['label'], story['fresh, after']['entry']) == ('the folder api', '20200901'), story['fresh, after']
    assert story['fresh, after its entry was written']['label'] == 'september'


def test_code_add_takes_a_whole_day_alone(story):
    r = story['code_add, a part of a date']
    assert r['rc'] != 0 and 'is no day' in r['error'], r


def test_code_add_never_writes_over_an_entry(story):
    r = story['code_add, a second time']
    assert r['rc'] != 0 and 'never written over' in r['error'], r
    assert story['fresh, the entry kept'] is True


def test_a_correction_is_a_new_entry_made_from_the_one_before_it(story):
    r = story['code_add, a correction']
    assert (r['rc'], r['entry'], r['copied_from'], r['declared']) == (0, '20200901-fix', '20200901', False), r
    assert (story['fresh, the correction']['label'], story['fresh, the correction']['entry']) == ('september', '20200901-fix'), story['fresh, the correction']


def test_code_of_a_day_to_come_is_run_by_a_call_as_at_that_day_alone(story):
    assert (story['code_add, a far day']['rc'], story['code_add, a far day']['copied_from']) == (0, '20200901-fix'), story['code_add, a far day']
    assert story['fresh, today']['entry'] == '20200901-fix', story['fresh, today']
    assert story['fresh, the far day']['entry'] == '29990101', story['fresh, the far day']


def test_one_process_runs_the_code_of_several_dates(story):
    p = story['one process']
    assert (p['march']['label'], p['march']['helper']) == ('march', 'helper of march'), p['march']
    assert (p['august']['label'], p['august']['helper']) == ('july, corrected', 'helper of july, corrected'), p['august']
    assert p['march again'] == p['march']
    assert p['no date']['label'] == 'july, corrected', p['no date']


def test_an_entry_added_while_a_process_runs_is_found_by_its_next_call(story):
    p = story['one process']
    assert (p['august after a new entry']['label'], p['august after a new entry']['helper']) == ('august', 'helper of august'), p['august after a new entry']
    assert p['march after a new entry'] == p['march']


def test_the_file_of_an_entry_that_changed_is_loaded_again_with_its_helper(story):
    r = story['one process']['august after its file changed']
    assert (r['label'], r['helper']) == ('august, changed', 'helper of august, changed'), r


def test_another_thread_has_no_date_of_the_run(story):
    assert story['one process']['in a thread']['label'] == 'august, changed', story['one process']['in a thread']


def test_code_add_is_a_write_into_the_repository_for_the_scope_of_a_call(story):
    r = story['one process']['code_add without the right to write']
    assert r['return'] > 0 and 'adding code to a category refused' in r['error'] and r['made'] is False, r


def test_the_package_of_the_category_by_its_name_stays_the_folder_api(story):
    p = story['one process']
    assert p['package by its name'] == 'helper of the folder api', p['package by its name']
    assert len(p['packages of entries']) >= 3, p['packages of entries']

