"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Dated records of any artifact (cmeta/protected.py, the command `ck` of every category): an artifact keeps what was
recorded about it in dated entries `ck/<YYYYMMDD>[-<tag>]/<file>.yaml`. `cx <category> ck <artifact>` reads them as of
a date: per file and name the newest record not later than it, a record whose `start_date` is later left out (listed
apart with --planned); a file that holds one whole dictionary is a snapshot, the newest one not later than the date.
A partial date stands for the end of its period; without a date it is today (--entries: every entry).

The date of a run: the `as_at` of the outermost call reaches every nested command that takes `as_at` and names none,
and chooses the code of a category that keeps several versions by date (`api_versions` of its `_cmeta`); --api still
wins. The same commands read the records of a protected repository when it is open for the call, and find nothing of
it when it is locked.

Made-up artifacts, numbers and keys only; every date of the story is in 2020 or in 2999, so the answers do not move
with the day the test runs. The whole story runs once, in a cMeta home of its own under pytest's temporary folder
(the home in use is never read or written); each test looks at one thing it left.

    python -m pytest test_protected_ck.py -q -p no:cacheprovider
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
HOURS = 4 * 8760

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# the code of a category kept in two versions: the second one adds the price of power
CALC_CODE = '''from cmeta.category import InitCategory

HOURS = 4 * 8760
VERSION = %(version)r


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def code_(self, ctx):
        """Which version of this code runs."""
        return {'return': 0, 'code': VERSION}

    def price_(self, ctx, arg1 = None, as_at = None):
        """The price of one hour as of a date; the date is handed on by name."""
        r = self.cm.access({'category': 'demo.calc', 'command': 'ck', 'arg1': arg1, 'as_at': as_at, 'con': False})
        if r['return'] > 0:
            return r
        v = {x['name']: x['value'] for x in r['records']}
        price = v['capex_usd'] / HOURS%(extra)s
        return {'return': 0, 'code': VERSION, 'as_at': r['as_at'], 'inputs': v, 'usd_per_hour': round(price, 4)}

    def nested_(self, ctx, arg1 = None):
        """A command that takes no date: the nested call names none either."""
        r = self.cm.access({'category': 'demo.calc', 'command': 'ck', 'arg1': arg1, 'con': False})
        if r['return'] > 0:
            return r
        return {'return': 0, 'code': VERSION, 'nested_as_at': r['as_at'], 'values': {x['name']: x['value'] for x in r['records']}}

    def fixed_(self, ctx, arg1 = None):
        """A nested call that names its own date keeps it."""
        r = self.cm.access({'category': 'demo.calc', 'command': 'ck', 'arg1': arg1, 'as_at': '20200120', 'con': False})
        if r['return'] > 0:
            return r
        return {'return': 0, 'nested_as_at': r['as_at'], 'values': {x['name']: x['value'] for x in r['records']}}
'''

# one call of the engine from Python, in a process of its own
CALL = '''
import json, sys
from cmeta import CMeta
r = CMeta().access({'category': 'demo.gpu', 'command': 'ck', 'arg1': 'gpu-x1', 'as_at': '2020-06-20', 'file': 'observed-specs', 'con': False})
sys.stdout.write(json.dumps({'return': r['return'], 'as_at': r.get('as_at'), 'values': {x['name']: x['value'] for x in r.get('records') or []}}))
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self, auto = False, more = None):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        e.update(more or {})
        return e

    def run(self, words, **kw):
        # the input is closed: a command that waited for a passphrase would end the test by its timeout
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(**kw), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, **kw):
        return self.run(['-m', 'cmeta'] + list(args), **kw)

    def answer(self, *args, **kw):
        """(exit code, the answer of a command as -j prints it)."""
        rc, out = self.cx(*(list(args) + ['-j']), **kw)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):])
        except ValueError:
            return rc, {}

    def ck(self, category, artifact, *args, **kw):
        return self.answer(category, 'ck', artifact, *args, **kw)


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.lstrip('\n').encode('utf-8'))


def values(r):
    """{name: value} of the records in force of an answer."""
    return {x['name']: x['value'] for x in r.get('records') or [] if not x.get('_planned')}


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each command answered."""
    box = tmp_path_factory.mktemp('protected-ck')
    home = Home(box / 'home')
    pub, priv = box / 'r-pub', box / 'r-priv'
    write(pub / '_cmr.yaml', 'artifact: r-pub,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(priv / '_cmr.yaml', 'artifact: r-priv,1b2c3d4e5f607182\ncategory: %s\n' % REPO_CATEGORY)

    # a category with no code of its own: ck is the engine's, for every category
    write(pub / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: demo.gpu,2c3d4e5f60718293\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % CATEGORY_CATEGORY)
    write(pub / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)

    # a category whose code is dated: version 1 in force from 2020-01-01, version 2 from 2020-07-01
    write(pub / 'category' / 'demo.calc' / '_cmeta.yaml',
          "artifact: demo.calc,3d4e5f6071829304\ncategory: %s\nlast_api_version: 2\napi_versions:\n- {version: 1, from: '20200101'}\n"
          "- {version: 2, from: '20200701'}\nbase_category_default_api_versions:\n  '1': 1\n  '2': 1\n" % CATEGORY_CATEGORY)
    write(pub / 'category' / 'demo.calc' / 'api' / 'v1.py', CALC_CODE % {'version': 'v1', 'extra': ''})
    write(pub / 'category' / 'demo.calc' / 'api' / 'v2.py', CALC_CODE % {'version': 'v2', 'extra': " + v['power_kw'] * v['usd_per_kwh']"})

    for repo in (pub, priv):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    for category, where, alias in (('demo.gpu', 'r-pub', 'gpu-x1'), ('demo.calc', 'r-pub', 'cluster-a'), ('demo.gpu', 'r-priv', 'gpu-x1-deal')):
        rc, out = home.cx(category, 'add', '%s:%s' % (where, alias), '--meta.name=%s (made up)' % alias, '--tags=demo', '-q')
        assert rc == 0, out

    gpu = pub / 'demo.gpu' / 'gpu-x1' / 'ck'
    write(gpu / '20200301' / 'observed-specs.yaml', '''
list:
- {uuid: 0f3a9c2e5b7d4e10, name: memory.hbm_gb, value: 96, unit: GB, source: made-up datasheet}
''')
    write(gpu / '20200601-vendor' / 'observed-specs.yaml', '''
list:
- {uuid: 1a2b3c4d5e6f7081, name: power.tdp_w, value: 750, unit: W, source: made-up briefing}
- {uuid: 2b3c4d5e6f708192, name: memory.hbm_gb, value: 141, unit: GB, start_date: '20200615', source: made-up briefing}
''')
    write(gpu / '20200601-vendor' / 'datasheet.yaml', 'model: X1\nrevision: B\n')
    write(gpu / '20201001' / 'observed-specs.yaml', '''
list:
- {uuid: 3c4d5e6f70819203, name: power.tdp_w, value: 800, unit: W, start_date: '29990101', source: made-up roadmap}
''')
    write(gpu / '20201001' / 'datasheet.yaml', 'model: X1\nrevision: C\n')

    costs = pub / 'demo.calc' / 'cluster-a' / 'ck'
    write(costs / '20200115' / 'costs.yaml', '''
list:
- {name: capex_usd, value: 30000}
- {name: power_kw, value: 1.0}
- {name: usd_per_kwh, value: 0.10}
''')
    write(costs / '20200801' / 'costs.yaml', 'list:\n- {name: usd_per_kwh, value: 0.14}\n')
    write(costs / '20201201-quote' / 'costs.yaml', "list:\n- {name: capex_usd, value: 27000, start_date: '29990101'}\n")

    deal = priv / 'demo.gpu' / 'gpu-x1-deal' / 'ck'
    write(deal / '20200910' / 'terms.yaml', 'list:\n- {name: usd_per_gpu_hour, value: 2.10}\n- {name: gpus, value: 512}\n')
    write(deal / '20201120' / 'terms.yaml', 'list:\n- {name: usd_per_gpu_hour, value: 1.95}\n')
    write(deal / '20201120' / 'sheet.yaml', 'status: signed\nparties: 2\n')

    s = {'home': home, 'days': {datetime.date.today().strftime('%Y%m%d')}}
    ck = lambda *args, **kw: home.ck('demo.gpu', 'gpu-x1', *args, **kw)
    s['entries'] = ck('--entries')
    s['entries_june'] = ck('--entries', '--as_at=202006')
    s['may'] = ck('--as_at=2020-05', '--file=observed-specs')
    s['june10'] = ck('--as_at=20200610', '--file=observed-specs')
    s['june20'] = ck('--as_at=20200620', '--file=observed-specs.yaml')
    s['year'] = ck('--as_at=2020', '--file=observed-specs')
    s['today'] = ck('--file=observed-specs')
    s['planned'] = ck('--file=observed-specs', '--planned')
    s['far'] = ck('--as_at=2999-06', '--file=observed-specs')
    s['before_all'] = ck('--as_at=2020-02')
    s['sheet_july'] = ck('--as_at=20200701', '--file=datasheet')
    s['sheet_today'] = ck('--file=datasheet')
    s['whole'] = ck('--as_at=20200620')
    s['bad_date'] = home.cx('demo.gpu', 'ck', 'gpu-x1', '--as_at=not-a-date')
    s['nobody'] = home.ck('demo.gpu', 'no-such-artifact')
    s['python'] = home.run(['-c', CALL])

    calc = lambda command, *args: home.answer('demo.calc', command, *args)
    s['price_march'] = calc('price', 'cluster-a', '--as_at=2020-03')
    s['price_september'] = calc('price', 'cluster-a', '--as_at=2020-09')
    s['price_today'] = calc('price', 'cluster-a')
    s['price_far'] = calc('price', 'cluster-a', '--as_at=2999-02')
    s['price_march_api2'] = calc('price', 'cluster-a', '--as_at=2020-03', '--api=2')
    s['code_2019'] = calc('code', '--as_at=2019-06')
    s['code_june'] = calc('code', '--as_at=20200630')
    s['code_july'] = calc('code', '--as_at=20200701')
    s['code_today'] = calc('code')
    s['nested_march'] = calc('nested', 'cluster-a', '--as_at=2020-03')
    s['nested_today'] = calc('nested', 'cluster-a')
    s['fixed_september'] = calc('fixed', 'cluster-a', '--as_at=2020-09')

    # the private repository sealed: the same command, locked and open
    rc, out = home.cx('protection', 'check')
    s['sodium'] = rc == 0
    if s['sodium']:
        assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
        s['plain_october'] = home.ck('demo.gpu', 'gpu-x1-deal', '--as_at=2020-10')
        rc, out = home.cx('protection', 'protect', 'r-priv', '--for=t-machine')
        assert rc == 0, out[-400:]
        s['deal_files'] = sorted(p.relative_to(deal).as_posix() for p in deal.rglob('*') if p.is_file())
        s['locked_october'] = home.ck('demo.gpu', 'gpu-x1-deal', '--as_at=2020-10')
        s['open_october'] = home.ck('demo.gpu', 'gpu-x1-deal', '--as_at=2020-10', auto = True)
        s['open_today'] = home.ck('demo.gpu', 'gpu-x1-deal', auto = True)
        s['open_entries'] = home.ck('demo.gpu', 'gpu-x1-deal', '--entries', auto = True)
        s['public_when_locked'] = ck('--as_at=20200620', '--file=observed-specs')
    s['days'].add(datetime.date.today().strftime('%Y%m%d'))
    return s


############################################################ the entries
def test_entries_lists_every_dated_folder(story):
    rc, r = story['entries']
    assert rc == 0 and r['as_at'] is None and r['artifact'].startswith('gpu-x1,')
    assert [(e['name'], e['day'], e['tag']) for e in r['entries']] == [('20200301', '20200301', ''), ('20200601-vendor', '20200601', 'vendor'),
                                                                       ('20201001', '20201001', '')]
    assert [e['files'] for e in r['entries']] == [['observed-specs.yaml'], ['datasheet.yaml', 'observed-specs.yaml'],
                                                  ['datasheet.yaml', 'observed-specs.yaml']]


def test_entries_as_of_a_date_stop_at_it(story):
    rc, r = story['entries_june']
    assert rc == 0 and r['as_at'] == '20200630' and [e['name'] for e in r['entries']] == ['20200301', '20200601-vendor']


############################################################ records as of a date
def test_a_partial_date_is_the_end_of_its_period(story):
    rc, r = story['may']
    assert rc == 0 and r['as_at'] == '20200531' and values(r) == {'memory.hbm_gb': 96}

    rc, r = story['year']
    assert rc == 0 and r['as_at'] == '20201231' and values(r) == {'memory.hbm_gb': 141, 'power.tdp_w': 750}


def test_a_record_counts_from_its_start_date(story):
    # the 141 GB record is in the entry of 1 June but true from 15 June
    assert values(story['june10'][1]) == {'memory.hbm_gb': 96, 'power.tdp_w': 750}
    assert values(story['june20'][1]) == {'memory.hbm_gb': 141, 'power.tdp_w': 750}


def test_a_record_says_where_it_came_from(story):
    by_name = {x['name']: x for x in story['june20'][1]['records']}
    assert by_name['memory.hbm_gb']['_entry'] == '20200601-vendor' and by_name['memory.hbm_gb']['_file'] == 'observed-specs.yaml'
    assert by_name['memory.hbm_gb']['uuid'] == '2b3c4d5e6f708192' and by_name['memory.hbm_gb']['unit'] == 'GB'


def test_before_the_first_entry_there_is_nothing(story):
    rc, r = story['before_all']
    assert rc == 0 and r['records'] == [] and r['snapshots'] == {}


def test_without_a_date_it_is_today_and_planned_records_are_left_out(story):
    rc, r = story['today']
    assert rc == 0 and r['as_at'] in story['days']
    assert values(r) == {'memory.hbm_gb': 141, 'power.tdp_w': 750}
    assert not any(x.get('_planned') for x in r['records'])


def test_planned_records_are_listed_apart(story):
    rc, r = story['planned']
    assert rc == 0 and values(r) == {'memory.hbm_gb': 141, 'power.tdp_w': 750}

    planned = [x for x in r['records'] if x.get('_planned')]
    assert [(x['name'], x['value'], x['start_date'], x['_entry']) for x in planned] == [('power.tdp_w', 800, '29990101', '20201001')]
    assert r['records'][-1] is planned[0] or r['records'][-1] == planned[0]


def test_a_planned_record_is_in_force_from_its_start_date(story):
    rc, r = story['far']
    assert rc == 0 and r['as_at'] == '29990630' and values(r) == {'memory.hbm_gb': 141, 'power.tdp_w': 800}


def test_a_file_that_is_one_dictionary_is_a_snapshot(story):
    rc, r = story['sheet_july']
    assert rc == 0 and r['records'] == []
    assert r['snapshots'] == {'datasheet.yaml': {'_entry': '20200601-vendor', 'data': {'model': 'X1', 'revision': 'B'}, 'kept': 1}}

    rc, r = story['sheet_today']
    assert r['snapshots']['datasheet.yaml']['data']['revision'] == 'C' and r['snapshots']['datasheet.yaml']['kept'] == 2


def test_without_a_file_every_file_is_read(story):
    rc, r = story['whole']
    assert values(r) == {'memory.hbm_gb': 141, 'power.tdp_w': 750} and list(r['snapshots']) == ['datasheet.yaml']


def test_a_wrong_date_and_an_unknown_artifact_are_said(story):
    rc, out = story['bad_date']
    assert rc != 0 and 'not a date' in out and 'Traceback' not in out
    assert story['nobody'][0] == 16


def test_the_same_from_python(story):
    rc, out = story['python']
    assert rc == 0, out[-400:]
    assert json.loads(out[out.index('{'):]) == {'return': 0, 'as_at': '20200620', 'values': {'memory.hbm_gb': 141, 'power.tdp_w': 750}}


############################################################ the date of a run, and the code as of a date
def test_the_code_of_a_category_is_chosen_by_the_date(story):
    # version 1 from 2020-01-01, version 2 from 2020-07-01; the records of the date are read by the code of the date
    rc, r = story['price_march']
    assert rc == 0 and r['code'] == 'v1' and r['as_at'] == '20200331' and r['usd_per_hour'] == round(30000 / HOURS, 4)

    rc, r = story['price_september']
    assert rc == 0 and r['code'] == 'v2' and r['inputs']['usd_per_kwh'] == 0.14 and r['usd_per_hour'] == round(30000 / HOURS + 0.14, 4)

    assert story['code_june'][1]['code'] == 'v1' and story['code_july'][1]['code'] == 'v2'


def test_without_a_date_the_last_version_runs(story):
    assert story['code_today'][1]['code'] == 'v2'

    rc, r = story['price_today']
    assert rc == 0 and r['code'] == 'v2' and r['as_at'] in story['days'] and r['usd_per_hour'] == round(30000 / HOURS + 0.14, 4)


def test_a_planned_record_reaches_the_code_of_its_date(story):
    rc, r = story['price_far']
    assert rc == 0 and r['code'] == 'v2' and r['inputs']['capex_usd'] == 27000 and r['usd_per_hour'] == round(27000 / HOURS + 0.14, 4)


def test_api_wins_over_the_date(story):
    rc, r = story['price_march_api2']
    assert rc == 0 and r['code'] == 'v2' and r['as_at'] == '20200331' and r['usd_per_hour'] == round(30000 / HOURS + 0.10, 4)


def test_a_date_before_every_version_runs_the_first_one(story):
    rc, r = story['code_2019']
    assert rc == 0 and r['code'] == 'v1'


def test_the_date_of_the_run_reaches_a_nested_call_that_names_none(story):
    rc, r = story['nested_march']
    assert rc == 0 and r['code'] == 'v1' and r['nested_as_at'] == '20200331'
    assert r['values'] == {'capex_usd': 30000, 'power_kw': 1.0, 'usd_per_kwh': 0.10}

    rc, r = story['nested_today']
    assert rc == 0 and r['code'] == 'v2' and r['nested_as_at'] in story['days'] and r['values']['usd_per_kwh'] == 0.14


def test_a_nested_call_that_names_its_own_date_keeps_it(story):
    rc, r = story['fixed_september']
    assert rc == 0 and r['nested_as_at'] == '20200120' and r['values']['usd_per_kwh'] == 0.10


############################################################ sealed records
def test_sealed_records_are_read_when_the_repository_is_open(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    assert story['deal_files'] == ['20200910/terms.yaml.fpk', '20201120/sheet.yaml.fpk', '20201120/terms.yaml.fpk']

    rc, r = story['open_october']
    assert rc == 0 and r['as_at'] == '20201031' and values(r) == {'usd_per_gpu_hour': 2.10, 'gpus': 512}
    assert r == story['plain_october'][1]

    rc, r = story['open_today']
    assert rc == 0 and values(r) == {'usd_per_gpu_hour': 1.95, 'gpus': 512}
    assert r['snapshots']['sheet.yaml']['data'] == {'status': 'signed', 'parties': 2}


def test_sealed_entries_are_listed_under_their_plain_names(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    rc, r = story['open_entries']
    assert rc == 0 and [(e['name'], e['files']) for e in r['entries']] == [('20200910', ['terms.yaml']), ('20201120', ['sheet.yaml', 'terms.yaml'])]


def test_locked_the_records_of_a_protected_repository_are_not_found(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    rc, r = story['locked_october']
    assert rc == 16 and 'not found' in r.get('error', '')

    # a plain repository beside it answers as before
    assert values(story['public_when_locked'][1]) == {'memory.hbm_gb': 141, 'power.tdp_w': 750}
