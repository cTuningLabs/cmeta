"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Dated records (ck) written by several people, corrected and marked - and read again as they were read before.

An entry (ck/<YYYYMMDD>[-<HHMMSS>][-<tag>]/) is never changed. Its name says when it was written. A later entry may
correct an earlier one (it then stands at that entry's place in the timeline) or mark one as skipped. A read names
the moment asked about (--as_at) and how much of what was written counts (--known_at: everything by default; `as_at`
gives what a read at that moment gave). The rules are in cmeta/protected.py, above entry_of().

Made-up names and numbers only. The story runs once, in a cMeta home of its own under pytest's temporary folder;
every step is a process of its own.

    python -m pytest test_ck_writers_and_corrections.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import time

import pytest

import cmeta
from cmeta import protected as pr

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'
sodium = pytest.mark.skipif(not pr.sodium_ok(), reason = 'no libsodium on this Python')

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self, auto = False):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        return e

    def cx(self, *args, auto = False):
        p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                           stderr = subprocess.STDOUT, env = self.env(auto), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def answer(self, *args, auto = False):
        """(exit code, the answer of a command as -j prints it, its whole output)."""
        rc, out = self.cx(*(list(args) + ['-j']), auto = auto)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):]), out
        except ValueError:
            return rc, {}, out

    def ck(self, artifact, *args, auto = False):
        rc, r, out = self.answer('demo.gpu', 'ck', artifact, *args, auto = auto)
        return r if rc == 0 else {'error': r.get('error') or (out.strip().splitlines()[-1] if out.strip() else 'exit %d' % rc)}

    def value(self, artifact, name, *args, auto = False):
        r = self.ck(artifact, '--file=facts', *args, auto = auto)
        if 'error' in r:
            return r['error']
        got = [x for x in r.get('records') or [] if x.get('name') == name]
        return got[0]['value'] if got else None


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def facts(folder, entry, *records, file = 'facts.yaml'):
    lines = ['list:']
    for i, rec in enumerate(records):
        rec = dict(rec, uuid = rec.get('uuid') or '%s-%d' % (re.sub(r'[^0-9a-z]', '', entry), i))
        lines.append('- ' + '\n  '.join('%s: %s' % (k, json.dumps(v)) for k, v in rec.items()))
    write(folder / 'ck' / entry / file, '\n'.join(lines) + '\n')


def marks(folder, entry, *items):
    write(folder / 'ck' / entry / 'marks.yaml', 'list:\n' + ''.join('- ' + '\n  '.join('%s: %s' % (k, json.dumps(v)) for k, v in m.items()) + '\n'
                                                                    for m in items))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('ck-writers')
    home = Home(box / 'home')

    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-open': '2c3d4e5f60718293', 'r-team': '1b2c3d4e5f607182', 'r-strict': '4e5f607182930415'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (GPU, CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    for repo, alias in (('r-open', 'g1'), ('r-open', 'g2'), ('r-open', 'g3'), ('r-team', 'g4'), ('r-strict', 'g5')):
        rc, out = home.cx('demo.gpu', 'add', '%s:%s' % (repo, alias), '--tags=demo', '-q')
        assert rc == 0, out

    # ----- g1: entries made by hand, so that their names are known
    g1 = box / 'r-open' / 'demo.gpu' / 'g1'
    # two writers on one day: A at 16:00, B at 13:00; five days later A's entry is marked as wrong
    facts(g1, '20201210-130000-b', {'name': 'power_mw', 'value': 96})
    facts(g1, '20201210-160000-a', {'name': 'power_mw', 'value': 100})
    marks(g1, '20201215-090000', {'mark': 'skip', 'entry': '20201210-160000-a', 'reason': 'a wrong sheet'})
    # a past entry fixed later: the entries of 11-10, 12-01, 12-10; on 12-20 the one of 12-01 is corrected, then the fix itself
    facts(g1, '20201110', {'name': 'cost', 'value': 80})
    facts(g1, '20201201', {'name': 'cost', 'value': 85}, {'name': 'depth', 'value': 7})
    facts(g1, '20201210', {'name': 'cost', 'value': 90})
    facts(g1, '20201220-101500-w07', {'name': 'cost', 'value': 82})
    marks(g1, '20201220-101500-w07', {'mark': 'corrects', 'entry': '20201201', 'reason': 'a typing slip'})
    # a fact that arrives late: written on 12-18, true since 12-02; and one that is planned
    facts(g1, '20201218', {'name': 'rate', 'value': 5, 'start_date': '2020-12-02'}, {'name': 'later', 'value': 1, 'start_date': '2031-01-01'})
    # two entries of the same second that differ; a name twice in one file
    facts(g1, '20201222-120000-a', {'name': 'speed', 'value': 10})
    facts(g1, '20201222-120000-b', {'name': 'speed', 'value': 11})
    facts(g1, '20201223', {'name': 'temp', 'value': 1}, {'name': 'temp', 'value': 2})
    # whole dictionaries (snapshots)
    write(g1 / 'ck' / '20201110' / 'limits.yaml', 'max: 1\n')
    write(g1 / 'ck' / '20201210' / 'limits.yaml', 'max: 2\n')

    s = {'home': home, 'box': box}
    v = lambda name, *args: home.value('r-open:g1', name, *args)
    s['ab'] = {'that day, as shown then': v('power_mw', '--as_at=20201210', '--known_at=as_at'),
               'that day, known now': v('power_mw', '--as_at=20201210'),
               'at 14:00, as shown then': v('power_mw', '--as_at=20201210-1400', '--known_at=as_at'),
               'two days later, as shown then': v('power_mw', '--as_at=20201212', '--known_at=as_at'),
               'the day of the mark, as shown then': v('power_mw', '--as_at=20201215', '--known_at=as_at'),
               'today': v('power_mw')}
    s['ab_explained'] = home.ck('r-open:g1', '--file=facts', '--as_at=20201210', '--explain')
    s['fix'] = {'11-15': v('cost', '--as_at=20201115'), '12-05, known now': v('cost', '--as_at=20201205'),
                '12-05, as shown then': v('cost', '--as_at=20201205', '--known_at=as_at'),
                '12-05, known on 12-20': v('cost', '--as_at=20201205', '--known_at=20201220'),
                '12-05, known on 12-19': v('cost', '--as_at=20201205', '--known_at=20201219'),
                'today': v('cost'), 'depth on 12-05': v('depth', '--as_at=20201205')}
    s['fix_explained'] = home.ck('r-open:g1', '--file=facts', '--as_at=20201205', '--explain')
    s['hash_before_second_fix'] = (home.ck('r-open:g1', '--file=facts', '--as_at=20201205', '--known_at=as_at').get('hash'),
                                   home.ck('r-open:g1', '--file=facts', '--as_at=20201221').get('hash'))
    # a fix of the fix
    facts(g1, '20201221-090000', {'name': 'cost', 'value': 83})
    marks(g1, '20201221-090000', {'mark': 'corrects', 'entry': '20201220-101500-w07'})
    s['fix2'] = {'12-05, known now': v('cost', '--as_at=20201205'), '12-05, known on 12-20': v('cost', '--as_at=20201205', '--known_at=20201220'),
                 'today': v('cost')}
    s['hash_after_second_fix'] = (home.ck('r-open:g1', '--file=facts', '--as_at=20201205', '--known_at=as_at').get('hash'),
                                  home.ck('r-open:g1', '--file=facts', '--as_at=20201221', '--known_at=20201220').get('hash'))
    s['late'] = {'12-05, known now': v('rate', '--as_at=20201205'), '12-05, as shown then': v('rate', '--as_at=20201205', '--known_at=as_at'),
                 '12-01': v('rate', '--as_at=20201201')}
    s['planned'] = (v('later'), [x['name'] for x in home.ck('r-open:g1', '--file=facts', '--planned').get('records', []) if x.get('_planned')])
    s['conflict'] = home.ck('r-open:g1', '--file=facts', '--as_at=20201222')
    s['strict'] = home.ck('r-open:g1', '--file=facts', '--as_at=20201222', '--strict')
    s['pinned'] = home.ck('r-open:g1', '--file=facts', '--as_at=20201222', '--pin+=speed@20201222-120000-a', '--explain')
    s['pin_wrong'] = home.ck('r-open:g1', '--file=facts', '--as_at=20201222', '--pin+=speed@20201110')
    s['pin_cost'] = home.value('r-open:g1', 'cost', '--pin+=cost@20201201')
    s['repeat'] = home.ck('r-open:g1', '--file=facts')
    s['snapshots'] = {d: (home.ck('r-open:g1', '--as_at=' + d).get('snapshots') or {}).get('limits.yaml', {}) for d in ('20201105', '20201205', '20201215')}
    s['timeline'] = [(e['name'], e['place'], e['corrects']) for e in home.ck('r-open:g1', '--timeline').get('timeline', [])]
    s['entries_1205'] = [e['name'] for e in home.ck('r-open:g1', '--entries', '--as_at=20201205').get('entries', [])]
    s['entries_1205_then'] = [e['name'] for e in home.ck('r-open:g1', '--entries', '--as_at=20201205', '--known_at=as_at').get('entries', [])]
    s['bad_moment'] = home.ck('r-open:g1', '--as_at=20201232')

    # ----- g2: the writers
    add = lambda *args, **kw: home.answer('demo.gpu', *args, **kw)
    s['add1'] = add('ck_add', 'r-open:g2', '--file=facts', '--name=price', '--value=10', '--by=writer-1')
    time.sleep(1.1)                                 # two entries of one second that differ would be a conflict
    s['add2'] = add('ck_add', 'r-open:g2', '--file=facts', '--name=price', '--value=12', '--tag=web')
    time.sleep(1.1)
    e1, e2 = s['add1'][1].get('entry', ''), s['add2'][1].get('entry', '')
    g2 = box / 'r-open' / 'demo.gpu' / 'g2'
    s['add1_file'] = (g2 / 'ck' / e1 / 'facts.yaml').read_text(encoding = 'utf-8') if e1 else ''
    s['after_adds'] = home.value('r-open:g2', 'price')
    s['fix_cmd'] = add('ck_fix', 'r-open:g2', '--entry=' + e1, '--file=facts', '--name=price', '--value=11', '--reason=a typing slip')
    ef = s['fix_cmd'][1].get('entry', '')
    s['fix_marks'] = (g2 / 'ck' / ef / 'marks.yaml').read_text(encoding = 'utf-8') if ef else ''
    s['after_fix'] = home.value('r-open:g2', 'price')
    s['mark_cmd'] = add('ck_mark', 'r-open:g2', '--entry=' + e2, '--skip', '--reason=not ours')
    s['after_skip'] = home.value('r-open:g2', 'price')
    s['unmark_cmd'] = add('ck_mark', 'r-open:g2', '--entry=' + e2, '--unskip')
    s['after_unskip'] = home.value('r-open:g2', 'price')
    s['g2_entries'] = sorted(p.name for p in (g2 / 'ck').iterdir())
    s['fix_nothing'] = add('ck_fix', 'r-open:g2', '--entry=20200101', '--file=facts', '--name=price', '--value=1')
    s['add_no_file'] = add('ck_add', 'r-open:g2', '--name=price', '--value=1')
    s['add_bad_tag'] = add('ck_add', 'r-open:g2', '--file=facts', '--name=price', '--value=1', '--tag=a person/name')
    s['g2_entries_after_refusals'] = sorted(p.name for p in (g2 / 'ck').iterdir())

    # ----- g3: a name by the day alone for the first entry of a day
    s['day1'] = add('ck_add', 'r-open:g3', '--file=facts', '--name=n', '--value=1', '--precision=day')
    time.sleep(1.1)
    s['day2'] = add('ck_add', 'r-open:g3', '--file=facts', '--name=n', '--value=2', '--precision=day')
    s['day_value'] = home.value('r-open:g3', 'n')

    # ----- g4, g5: protected repositories (without libsodium their tests are skipped, the others run)
    if not pr.sodium_ok():
        return s
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    assert home.cx('protection', 'protect', 'r-team', '--for=t-machine', '-q')[0] == 0
    assert home.cx('protection', 'protect', 'r-strict', '--for=t-machine', '--sealed_only', '-q')[0] == 0
    s['sealed_add'] = add('ck_add', 'r-team:g4', '--file=facts', '--name=secret_price', '--value=77', auto = True)
    e4 = s['sealed_add'][1].get('entry', '')
    time.sleep(1.1)
    g4 = box / 'r-team' / 'demo.gpu' / 'g4'
    s['sealed_files'] = sorted(p.name for p in (g4 / 'ck' / e4).iterdir()) if e4 else []
    s['sealed_value'] = home.value('r-team:g4', 'secret_price', auto = True)
    s['sealed_fix'] = add('ck_fix', 'r-team:g4', '--entry=' + e4, '--file=facts', '--name=secret_price', '--value=78', auto = True)
    s['sealed_fixed_value'] = home.value('r-team:g4', 'secret_price', auto = True)
    s['sealed_no_key_read'] = home.value('r-team:g4', 'secret_price')
    s['sealed_no_key_add'] = add('ck_add', 'r-team:g4', '--file=facts', '--name=secret_price', '--value=1')
    s['strict_add'] = add('ck_add', 'r-strict:g5', '--file=facts', '--name=secret_price', '--value=5', auto = True)
    s['strict_value'] = home.value('r-strict:g5', 'secret_price', auto = True)
    rc, r, out = home.answer('protection', 'status', 'r-strict', '--unattended')
    s['strict_status'] = {k: (len(x) if isinstance(x, list) else x) for k, x in (r.get('status') or {}).items() if k != 'list'}
    return s


def test_two_writers_on_one_day_and_a_mark(story):
    assert story['ab'] == {'that day, as shown then': 100, 'that day, known now': 96, 'at 14:00, as shown then': 96,
                           'two days later, as shown then': 100, 'the day of the mark, as shown then': 96, 'today': 96}


def test_a_read_says_what_it_set_aside(story):
    r = story['ab_explained']
    assert r['used']['facts.yaml:power_mw'] == '20201210-130000-b'
    a = r['alternatives']['facts.yaml:power_mw']
    assert [(x['entry'], x['record']['value']) for x in a] == [('20201210-160000-a', 100)]
    assert a[0]['why'] == 'skipped by 20201215-090000: a wrong sheet'


def test_a_past_entry_is_fixed_by_a_new_one(story):
    assert story['fix'] == {'11-15': 80, '12-05, known now': 82, '12-05, as shown then': 85, '12-05, known on 12-20': 82,
                            '12-05, known on 12-19': 85, 'today': 90, 'depth on 12-05': 7}
    r = story['fix_explained']
    cost = [x for x in r['records'] if x['name'] == 'cost'][0]
    assert cost['_entry'] == '20201220-101500-w07' and cost['_corrects'] == '20201201'
    assert [(x['entry'], x['record']['value'], x['why']) for x in r['alternatives']['facts.yaml:cost']] == \
        [('20201201', 85, 'corrected by 20201220-101500-w07')]


def test_a_fix_of_a_fix_and_what_was_read_before_reads_the_same(story):
    assert story['fix2'] == {'12-05, known now': 83, '12-05, known on 12-20': 82, 'today': 90}
    # what a read of 12-05 gave then, and what a read on 12-20 gave, have the hashes they had before the second fix
    assert story['hash_before_second_fix'] == story['hash_after_second_fix']
    assert all(story['hash_before_second_fix'])


def test_a_fact_that_arrives_late_and_a_planned_one(story):
    assert story['late'] == {'12-05, known now': 5, '12-05, as shown then': None, '12-01': None}
    assert story['planned'] == (None, ['later'])


def test_two_entries_of_one_second_that_differ_are_a_conflict(story):
    c = story['conflict']
    assert [x['value'] for x in c['records'] if x['name'] == 'speed'] == [11]
    assert [(o['record'], o['used']['entry'], [x['entry'] for x in o['others']]) for o in c['open']] == [('facts.yaml:speed', '20201222-120000-b', ['20201222-120000-a'])]
    assert 'nobody has decided' in story['strict']['error'] and 'facts.yaml:speed' in story['strict']['error']


def test_a_pin_chooses_by_hand_and_says_what_the_rules_would_choose(story):
    p = story['pinned']
    assert [x['value'] for x in p['records'] if x['name'] == 'speed'] == [10]
    assert p['pins'] == {'facts.yaml:speed': '20201222-120000-a'} and 'open' not in p
    assert [(x['entry'], x['why']) for x in p['alternatives']['facts.yaml:speed']] == [('20201222-120000-b', 'the rules would choose it (pinned away)')]
    assert 'holds no record' in story['pin_wrong']['error']
    assert story['pin_cost'] == 85


def test_a_name_twice_in_one_file_the_first_one_holds_and_it_is_said(story):
    r = story['repeat']
    assert [x['value'] for x in r['records'] if x['name'] == 'temp'] == [1]
    assert {'entry': '20201223', 'record': 'facts.yaml:temp'} in r['repeats']


def test_snapshots_follow_the_moment(story):
    assert story['snapshots']['20201105'] == {}
    assert story['snapshots']['20201205']['data'] == {'max': 1} and story['snapshots']['20201205']['_entry'] == '20201110'
    assert story['snapshots']['20201215']['data'] == {'max': 2} and story['snapshots']['20201215']['kept'] == 2


def test_the_timeline_puts_a_correction_right_after_what_it_corrects(story):
    names = [n for n, place, corrects in story['timeline']]
    assert names[:5] == ['20201110', '20201201', '20201220-101500-w07', '20201221-090000', '20201210']
    assert dict((n, c) for n, p, c in story['timeline'])['20201221-090000'] == '20201220-101500-w07'
    assert dict((n, p) for n, p, c in story['timeline'])['20201221-090000'] == '20201201000000'
    assert story['entries_1205'] == ['20201110', '20201201', '20201220-101500-w07', '20201221-090000']
    assert story['entries_1205_then'] == ['20201110', '20201201']
    assert 'error' in story['bad_moment']


def test_ck_add_writes_a_new_entry_named_by_its_moment(story):
    (rc1, r1, out1), (rc2, r2, out2) = story['add1'], story['add2']
    assert rc1 == 0 and rc2 == 0, out1[-300:] + out2[-300:]
    assert re.match(r'^\d{8}-\d{6}(-\d+)?$', r1['entry']) and re.match(r'^\d{8}-\d{6}-web(-\d+)?$', r2['entry'])
    assert 'name: price' in story['add1_file'] and 'value: 10' in story['add1_file'] and 'uuid: ' in story['add1_file'] \
        and 'by: writer-1' in story['add1_file']
    assert str(story['after_adds']) == '12'


def test_ck_fix_and_ck_mark_write_entries_and_change_nothing_that_is_there(story):
    rc, r, out = story['fix_cmd']
    assert rc == 0, out[-300:]
    assert 'mark: corrects' in story['fix_marks'] and 'reason: a typing slip' in story['fix_marks']
    assert str(story['after_fix']) == '12'                      # the later entry still holds
    assert story['mark_cmd'][0] == 0 and str(story['after_skip']) == '11'       # ... until it is skipped: the fixed first entry
    assert story['unmark_cmd'][0] == 0 and str(story['after_unskip']) == '12'
    assert len(story['g2_entries']) == 5


def test_what_cannot_be_written_is_refused_and_leaves_nothing(story):
    assert story['fix_nothing'][0] != 0 and 'not there' in story['fix_nothing'][2]
    assert story['add_no_file'][0] != 0 and '--file' in story['add_no_file'][2]
    assert story['add_bad_tag'][0] != 0 and 'tag' in story['add_bad_tag'][2]
    assert story['g2_entries_after_refusals'] == story['g2_entries']


def test_the_first_entry_of_a_day_may_be_named_by_the_day_alone(story):
    (rc1, r1, out1), (rc2, r2, out2) = story['day1'], story['day2']
    assert rc1 == 0 and rc2 == 0
    assert re.match(r'^\d{8}$', r1['entry']) and re.match(r'^\d{8}-\d{6}$', r2['entry'])
    assert str(story['day_value']) == '2'


@sodium
def test_in_a_protected_repository_an_entry_is_written_sealed(story):
    rc, r, out = story['sealed_add']
    assert rc == 0, out[-300:]
    assert story['sealed_files'] == ['facts.yaml.fpk']
    assert str(story['sealed_value']) == '77'
    assert story['sealed_fix'][0] == 0 and str(story['sealed_fixed_value']) == '78'
    assert 'not found' in str(story['sealed_no_key_read'])
    assert story['sealed_no_key_add'][0] != 0 and 'not found' in story['sealed_no_key_add'][2]


@sodium
def test_a_sealed_only_repository_vouches_for_the_new_entry(story):
    rc, r, out = story['strict_add']
    assert rc == 0, out[-300:]
    assert str(story['strict_value']) == '5'
    assert all(story['strict_status'].get(w) == 0 for w in ('waiting', 'not_listed', 'other_bytes', 'meta_not_vouched', 'meta_changed', 'not_opening')), \
        story['strict_status']
