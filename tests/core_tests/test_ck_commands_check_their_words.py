"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The commands of dated records (ck, ck_add, ck_fix, ck_mark) check their words: a folder of entries stays inside its
artifact - whatever the call may write, see or open; a date that is none is refused with its word and its value; a
word that a command does not use is refused, not dropped; a mark that would change nothing is refused; a read says
what a skip took, and both of its moments - given back, they give the same answer.

Made-up names and numbers only. The story runs once, in a cMeta home of its own under pytest's temporary folder;
every step is a process of its own.

    python -m pytest test_ck_commands_check_their_words.py -q -p no:cacheprovider
"""

import datetime
import json
import os
import pathlib
import subprocess
import sys
import time

import pytest

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'
DAY = 'demo.day,6b7c8d9e0f1a2b3c'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# a category whose commands read dated records through nested calls
DAY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def _read(self, arg1, **more):
        r = self.cm.access(dict({'category': 'demo.gpu', 'command': 'ck', 'arg1': arg1, 'file': 'facts', 'con': False}, **more))
        if r['return'] > 0:
            return r
        return {'as_at': r['as_at'], 'values': {x['name']: x['value'] for x in r['records']}}

    def days_(self, ctx, arg1 = None):
        """Two nested reads: one that names its own day, one that names none."""
        return {'return': 0, 'own': self._read(arg1, as_at = '20201221'), 'none': self._read(arg1)}

    def relay_(self, ctx, arg1 = None, day = None, known = None):
        """A nested read that names a day and a known_at of its own."""
        r = self._read(arg1, as_at = day, known_at = known)
        return r if 'return' in r else {'return': 0, 'read': r}
'''

# calls whose scope is narrower than the home: what they may write (write_repos) and see (hide_repos)
SCOPES = '''
import json, sys
from cmeta import CMeta
cm = CMeta()
there = '../../../r-other/demo.gpu/o1/ck'
out = {}

def call(what, **words):
    r = cm.access(dict({'category': 'demo.gpu', 'con': False}, **words))
    out[what] = [r['return'], str(r.get('error', ''))[:200], sorted(k for k in r if k not in ('return', 'error'))]

add = dict(command = 'ck_add', file = 'facts', name = 'planted', value = 1)
call('add into r-other, the call may write r-open alone', arg1 = 'r-other:o1', write_repos = 'r-open', **add)
call('mark in r-other, the call may write r-open alone', command = 'ck_mark', arg1 = 'r-other:o1', entry = '20201201', skip = True, write_repos = 'r-open')
call('add into r-open, the call may write r-open alone', arg1 = 'r-open:c3', write_repos = 'r-open', **add)
call('add past write_repos', arg1 = 'r-open:c1', folder = there, write_repos = 'r-open', **add)
call('fix past write_repos', command = 'ck_fix', arg1 = 'r-open:c1', folder = there, write_repos = 'r-open', entry = '20201201', file = 'facts', name = 'theirs', value = 2)
call('mark past write_repos', command = 'ck_mark', arg1 = 'r-open:c1', folder = there, write_repos = 'r-open', entry = '20201201', skip = True)
call('add into a hidden repository', arg1 = 'r-open:c1', folder = there, hide_repos = 'r-other', **add)
call('read of a hidden repository', command = 'ck', arg1 = 'r-open:c1', folder = there, hide_repos = 'r-other')
call('timeline of a hidden repository', command = 'ck', arg1 = 'r-open:c1', folder = there, hide_repos = 'r-other', timeline = True)
call('entries of a hidden repository', command = 'ck', arg1 = 'r-open:c1', folder = there, hide_repos = 'r-other', entries = True)
call('the hidden artifact by its name', command = 'ck', arg1 = 'r-other:o1', hide_repos = 'r-other')
print(json.dumps(out))
'''

SECRETS = ('secretname', 'secretreason', 'secretmodel', 'corrects')


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self, auto = False, zone = None):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX', 'TZ')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        if zone:
            e['TZ'] = zone
        return e

    def run(self, words, auto = False, zone = None):
        p = subprocess.run([sys.executable, '-B'] + list(words), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(auto, zone), timeout = 600, cwd = self.path)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, **kw):
        return self.run(['-m', 'cmeta'] + list(args), **kw)

    def answer(self, *args, **kw):
        """(exit code, the answer of a command as -j prints it, its whole output)."""
        rc, out = self.cx(*(list(args) + ['-j']), **kw)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):]), out
        except ValueError:
            return rc, {}, out

    def ck(self, artifact, *args, **kw):
        rc, r, out = self.answer('demo.gpu', 'ck', artifact, *args, **kw)
        return r if rc == 0 else {'error': r.get('error') or (out.strip().splitlines()[-1] if out.strip() else 'exit %d' % rc), 'out': out}

    def value(self, artifact, name, *args, **kw):
        r = self.ck(artifact, '--file=facts', *args, **kw)
        if 'error' in r:
            return 'ERROR: ' + r['error']
        got = [x for x in r.get('records') or [] if x.get('name') == name]
        return got[0]['value'] if got else None

    def said(self, *args, **kw):
        """(exit code, what a command printed last, as a person sees it)."""
        rc, out = self.cx(*args, **kw)
        lines = [x for x in out.strip().splitlines() if x.strip()]
        return rc, ' | '.join(lines[-4:]), 'Traceback' in out


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def facts(folder, entry, *records, file = 'facts.yaml'):
    lines = ['list:']
    for rec in records:
        lines.append('- ' + '\n  '.join('%s: %s' % (k, json.dumps(v)) for k, v in rec.items()))
    write(folder / 'ck' / entry / file, '\n'.join(lines) + '\n')


def files_under(folder):
    folder = str(folder)
    return sorted(os.path.relpath(os.path.join(r, f), folder).replace(os.sep, '/') for r, d, fs in os.walk(folder) for f in fs)


def zones():
    """(a zone in which it is still the day before the UTC day, one in which it is the day after already) - waits
    for a minute in which both can be made, and stay so for the steps that use them."""
    while datetime.datetime.now(datetime.timezone.utc).minute in (0, 58, 59):
        time.sleep(5)
    hour = datetime.datetime.now(datetime.timezone.utc).hour
    return 'XYZ%d:59' % hour, 'XYZ-%d:59' % (23 - hour)


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each command answered."""
    box = tmp_path_factory.mktemp('ck-words')
    home = Home(box / 'home')
    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-open': '2c3d4e5f60718293', 'r-other': '3d4e5f6071829304', 'r-team': '1b2c3d4e5f607182',
             'r-strict': '4e5f607182930415'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, REPO_CATEGORY))
    for label, code in ((GPU, CATEGORY_CODE), (DAY, DAY_CODE)):
        write(box / 'r-defs' / 'category' / label.split(',')[0] / '_cmeta.yaml',
              "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (label, CATEGORY_CATEGORY))
        write(box / 'r-defs' / 'category' / label.split(',')[0] / 'api' / 'v1.py', code)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    aliases = [('r-open', a) for a in ('c1', 'c2', 'c3', 'd1', 'd2', 'd3', 'd4', 'g1', 'h1', 'k1', 'x1', 'z1', 'z2')] + \
              [('r-other', 'o1'), ('r-team', 'p1'), ('r-strict', 's1')]
    for repo, alias in aliases:
        rc, out = home.cx('demo.gpu', 'add', '%s:%s' % (repo, alias), '--tags=demo', '-q')
        assert rc == 0, out[-400:]
    art = lambda repo, alias: box / repo / 'demo.gpu' / alias
    s = {'home': home, 'box': box}
    add = ['--file=facts', '--name=planted', '--value=1']

    # ----- a folder of entries stays inside its artifact
    facts(art('r-open', 'c1'), '20201201', {'name': 'mine', 'value': 1})
    facts(art('r-open', 'c2'), '20201201', {'name': 'of-c2', 'value': 6})
    facts(art('r-other', 'o1'), '20201201', {'name': 'theirs', 'value': 5})
    far = box / 'far away'
    before = {x: files_under(art(*x)) for x in (('r-open', 'c2'), ('r-other', 'o1'))}
    outside = {}
    for what, folder in (('another artifact', '../c2/ck'), ('an absolute path', str(far)), ('another repository', '../../../r-other/demo.gpu/o1/ck')):
        outside[what] = {'add': home.said('demo.gpu', 'ck_add', 'r-open:c1', '--folder=' + folder, *add),
                         'fix': home.said('demo.gpu', 'ck_fix', 'r-open:c1', '--folder=' + folder, '--entry=20201201', '--file=facts', '--name=x', '--value=2'),
                         'mark': home.said('demo.gpu', 'ck_mark', 'r-open:c1', '--folder=' + folder, '--entry=20201201', '--skip'),
                         'read': home.said('demo.gpu', 'ck', 'r-open:c1', '--folder=' + folder),
                         'timeline': home.said('demo.gpu', 'ck', 'r-open:c1', '--folder=' + folder, '--timeline'),
                         'entries': home.said('demo.gpu', 'ck', 'r-open:c1', '--folder=' + folder, '--entries')}
    s['outside'] = outside
    s['outside left'] = ({x: files_under(art(*x)) for x in before} == before, far.exists())
    rc, out = home.run(['-c', SCOPES])
    s['scopes'] = json.loads(out.strip().splitlines()[-1]) if rc == 0 else {'failed': out[-2000:]}
    s['scopes left'] = (files_under(art('r-other', 'o1')) == before[('r-other', 'o1')], files_under(art('r-open', 'c3')))
    s['inside'] = (home.answer('demo.gpu', 'ck_add', 'r-open:c1', '--folder=scenarios/cheap', '--file=costs', '--name=kwh', '--value=0.05')[0],
                   [x['value'] for x in home.ck('r-open:c1', '--folder=scenarios/cheap').get('records', [])],
                   [x['name'] for x in home.ck('r-open:c1').get('records', [])])

    # ----- the writers check their words
    d1 = art('r-open', 'd1')
    facts(d1, '20201120', {'name': 'v', 'value': 1}, {'name': 'cost', 'value': 85})
    facts(d1, '20201201', {'name': 'v', 'value': 5, 'start_date': '20201215'})
    facts(d1, '20201222-120000-a', {'name': 'speed', 'value': 10})
    facts(d1, '20201222-120000-b', {'name': 'speed', 'value': 11})
    then = sorted(os.listdir(str(d1 / 'ck')))
    refused = {}
    for what, words in (('add: a start_date that is no date', ['ck_add', 'r-open:d1', '--file=facts', '--name=other', '--value=1', '--start_date=soon']),
                        ('fix: a start_date that is no date', ['ck_fix', 'r-open:d1', '--entry=20201120', '--file=facts', '--name=v', '--value=2', '--start_date=Q3 2020']),
                        ('add: a name and no value', ['ck_add', 'r-open:d1', '--file=facts', '--name=only-a-name']),
                        ('add: a snapshot with --by', ['ck_add', 'r-open:d1', '--file=sheet', '--data.model=X1', '--by=vendor']),
                        ('add: a snapshot with --start_date', ['ck_add', 'r-open:d1', '--file=sheet', '--data.model=X1', '--start_date=20200101']),
                        ('add: a tag that reads as a time', ['ck_add', 'r-open:d1', '--tag=0900', '--precision=day'] + add),
                        ('add: a tag that ends in a dot', ['ck_add', 'r-open:d1', '--tag=web.'] + add),
                        ('add: the file marks', ['ck_add', 'r-open:d1', '--file=marks', '--name=x', '--value=1']),
                        ('add: the file MARKS', ['ck_add', 'r-open:d1', '--file=MARKS', '--name=x', '--value=1']),
                        ('fix: the file Marks.yaml', ['ck_fix', 'r-open:d1', '--entry=20201120', '--file=Marks.yaml', '--name=x', '--value=1']),
                        ('fix: nothing to write', ['ck_fix', 'r-open:d1', '--entry=20201120', '--file=facts']),
                        ('read: as_at 20201232', ['ck', 'r-open:d1', '--as_at=20201232']),
                        ('read: as_at with a wrong time', ['ck', 'r-open:d1', '--as_at=20201210-9999']),
                        ('read: as_at of ten digits', ['ck', 'r-open:d1', '--as_at=2020121013']),
                        ('read: known_at 20201232', ['ck', 'r-open:d1', '--known_at=20201232']),
                        ('read: known_at that is no date', ['ck', 'r-open:d1', '--known_at=whenever']),
                        ('nested read: as_at 20201232', ['demo.day', 'relay', 'r-open:d1', '--day=20201232']),
                        ('nested read: known_at that is no date', ['demo.day', 'relay', 'r-open:d1', '--day=20201205', '--known=whenever']),
                        ('read: a pin of a name that is not there', ['ck', 'r-open:d1', '--file=facts', '--pin+=nosuchname@20201222-120000-a']),
                        ('read: a pin of everything to no entry', ['ck', 'r-open:d1', '--file=facts', '--pin+=*@20190101']),
                        ('timeline: strict', ['ck', 'r-open:d1', '--timeline', '--strict']),
                        ('timeline: explain, a file and a pin', ['ck', 'r-open:d1', '--timeline', '--explain', '--file=facts', '--pin+=speed@20201201']),
                        ('timeline: planned and entries', ['ck', 'r-open:d1', '--timeline', '--planned', '--entries']),
                        ('entries: strict and explain', ['ck', 'r-open:d1', '--entries', '--strict', '--explain']),
                        ('entries: a pin', ['ck', 'r-open:d1', '--entries', '--pin+=speed@20201222-120000-a'])):
        refused[what] = home.said(*(words if words[0] == 'demo.day' else ['demo.gpu'] + words))
    s['refused'] = refused
    s['refused left'] = sorted(os.listdir(str(d1 / 'ck'))) == then

    # a fix that names no start_date: v was planned from the 15th on
    s['fix'] = home.answer('demo.gpu', 'ck_fix', 'r-open:d1', '--entry=20201201', '--file=facts', '--name=v', '--value=6')
    s['fix values'] = (home.value('r-open:d1', 'v', '--as_at=20201205'), home.value('r-open:d1', 'v', '--as_at=20201216'))
    fixed = s['fix'][1].get('entry', '')
    s['fix file'] = (d1 / 'ck' / fixed / 'facts.yaml').read_text(encoding = 'utf-8') if fixed else ''

    # the chain as it stands at a moment, as known then
    s['timeline'] = {'all': home.ck('r-open:d1', '--timeline'), 'as at the 5th': home.ck('r-open:d1', '--timeline', '--as_at=20201205'),
                     'as at the 5th, known then': home.ck('r-open:d1', '--timeline', '--as_at=20201205', '--known_at=as_at'),
                     'known on the 21st': home.ck('r-open:d1', '--timeline', '--known_at=20201221')}
    s['entries then'] = home.ck('r-open:d1', '--entries', '--as_at=20201205', '--known_at=as_at')
    s['pinned'] = home.ck('r-open:d1', '--file=facts', '--pin+=speed@20201222-120000-a')

    # how values are typed, and a snapshot that is fixed
    d2 = art('r-open', 'd2')
    rc, r, out = home.answer('demo.gpu', 'ck_add', 'r-open:d2', '--file=facts', '--name=typed', '--value=1.10', '--record.n=5', '--record.ratio=1.5',
                             '--record.code=007', '--record.flag=true', '--record.unit=USD', '--start_date=today')
    s['typed'] = (rc, (d2 / 'ck' / r['entry'] / 'facts.yaml').read_text(encoding = 'utf-8') if rc == 0 else out[-300:])
    rc, r, out = home.answer('demo.gpu', 'ck_add', 'r-open:d2', '--file=more', '--name=plain', '--value=5', '--record.yes=false')
    s['typed too'] = (rc, (d2 / 'ck' / r['entry'] / 'more.yaml').read_text(encoding = 'utf-8') if rc == 0 else out[-300:])
    time.sleep(1.1)
    rc, r, out = home.answer('demo.gpu', 'ck_add', 'r-open:d2', '--file=sheet', '--data.model=X1', '--data.rev=D', '--data.by=vendor')
    sheet = r.get('entry', '')
    time.sleep(1.1)
    s['snapshot before'] = home.ck('r-open:d2', '--file=sheet')
    s['snapshot fix'] = home.answer('demo.gpu', 'ck_fix', 'r-open:d2', '--entry=' + sheet, '--file=sheet', '--data.model=X1', '--data.rev=E', '--by=fixer',
                                    '--reason=a slip')
    s['snapshot after'] = home.ck('r-open:d2', '--file=sheet')
    s['snapshot then'] = home.ck('r-open:d2', '--file=sheet', '--known_at=' + s['snapshot before'].get('known_at', ''))
    s['snapshot nowhere'] = home.ck('r-open:d2', '--file=sheet', '--as_at=2019')
    s['snapshot marks'] = [m for e in home.ck('r-open:d2', '--timeline').get('timeline', []) for m in e['marks']]

    # a nested call that names its own day, in a run that was started with a time on that day
    d3 = art('r-open', 'd3')
    for t, v in (('090000', 1), ('113000', 2), ('160000', 3)):
        facts(d3, '20201221-' + t, {'name': 'v', 'value': v})
    s['days'] = {what: home.answer('demo.day', 'days', 'r-open:d3', *words)[1] for what, words in
                 (('no date', []), ('that day', ['--as_at=20201221']), ('10:00 that day', ['--as_at=20201221-1000']),
                  ('10:00 the day after', ['--as_at=20201222-1000']))}
    s['relayed'] = home.answer('demo.day', 'relay', 'r-open:d3', '--day=20201221-1000', '--known=as_at')[1]

    # ----- both moments of a read, given back
    g1 = art('r-open', 'g1')
    facts(g1, '20201201', {'name': 'v', 'value': 1})
    write(g1 / 'ck' / '20201201' / 'limits.yaml', 'max: 1\n')
    rc, r, out = home.answer('demo.gpu', 'ck_add', 'r-open:g1', '--file=facts', '--name=v', '--value=2')
    assert rc == 0, out[-300:]
    time.sleep(1.1)
    asks = {'plain': [], 'as known then': ['--known_at=as_at'], 'planned': ['--planned'], 'a past day': ['--as_at=20201205'],
            'a past day, as known then': ['--as_at=20201205', '--known_at=as_at']}
    first = {what: home.ck('r-open:g1', *words) for what, words in asks.items()}
    s['first'] = first
    s['first entries'] = home.ck('r-open:g1', '--entries', '--known_at=as_at')
    time.sleep(1.1)
    s['later writes'] = [home.answer('demo.gpu', 'ck_add', 'r-open:g1', '--file=facts', '--name=v', '--value=3')[0],
                         home.answer('demo.gpu', 'ck_fix', 'r-open:g1', '--entry=20201201', '--file=facts', '--name=v', '--value=4')[0],
                         home.answer('demo.gpu', 'ck_add', 'r-open:g1', '--file=limits', '--data.max=2')[0],
                         home.answer('demo.gpu', 'ck_mark', 'r-open:g1', '--entry=' + r['entry'], '--skip')[0],
                         home.answer('demo.gpu', 'ck_add', 'r-open:g1', '--file=facts', '--name=v', '--value=5', '--precision=day')[0]]
    s['again'] = {what: home.ck('r-open:g1', '--as_at=%s' % first[what].get('as_at'), '--known_at=%s' % first[what].get('known_at'),
                                *[w for w in words if w == '--planned']) for what, words in asks.items()}
    s['entries again'] = home.ck('r-open:g1', '--entries', '--known_at=%s' % s['first entries'].get('known_at'))
    s['now'] = home.ck('r-open:g1')

    # ----- the day of a writer and the day of a reader
    west, east = zones()
    days = {}
    for what, zone in (('behind', west), ('ahead', east)):
        rc, out = home.run(['-c', 'import datetime; print(datetime.date.today().strftime("%Y%m%d"), '
                                  'datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d"))'], zone = zone)
        days[what] = out.split()[:2]
    s['days of the zones'] = days
    rc, r, out = home.answer('demo.gpu', 'ck_add', 'r-open:z1', '--file=facts', '--name=fresh', '--value=1', zone = west)
    s['behind'] = (rc, r.get('entry', '')[:8], home.value('r-open:z1', 'fresh', zone = west), home.ck('r-open:z1', zone = west).get('as_at'),
                   home.value('r-open:z1', 'fresh', '--as_at=today', zone = west), home.value('r-open:z1', 'fresh', '--as_at=' + days['behind'][0], zone = west))
    facts(art('r-open', 'z2'), days['ahead'][0], {'name': 'by-hand', 'value': 7})
    s['ahead'] = (home.value('r-open:z2', 'by-hand', zone = east), home.ck('r-open:z2', zone = east).get('as_at'),
                  home.value('r-open:z2', 'by-hand', '--as_at=' + days['ahead'][1], zone = east))

    # ----- marks say what they do
    h1 = art('r-open', 'h1')
    facts(h1, '20201201-090000-a', {'name': 'power', 'value': 100, 'uuid': 'u-p1'}, {'name': 'cost', 'value': 80, 'uuid': 'u-c1'})
    facts(h1, '20201205-090000-a', {'name': 'cost', 'value': 85, 'uuid': 'u-c2'})
    mark = lambda *words: home.said('demo.gpu', 'ck_mark', 'r-open:h1', *words)
    count = lambda: len(os.listdir(str(h1 / 'ck')))
    idle = {'an unskip without a skip': mark('--entry=20201201-090000-a', '--unskip'),
            'a name that the entry does not hold': mark('--entry=20201205-090000-a', '--skip', '--name=power'),
            'a uuid that the entry does not hold': mark('--entry=20201205-090000-a', '--skip', '--uuid=u-zz'),
            'a uuid and a name': mark('--entry=20201201-090000-a', '--skip', '--uuid=u-p1', '--name=power'),
            'an entry that is not there': mark('--entry=20190101', '--skip')}
    s['idle marks'], s['idle marks left'] = idle, count() == 2
    s['skip'] = home.answer('demo.gpu', 'ck_mark', 'r-open:h1', '--entry=20201201-090000-a', '--skip', '--reason=not ours', '--by=writer-b')
    skip = s['skip'][1].get('entry', '')
    time.sleep(1.1)
    s['after the skip'] = home.ck('r-open:h1', '--file=facts')
    s['before the skip'] = home.ck('r-open:h1', '--file=facts', '--known_at=20201231')
    s['idle marks 2'] = {'a skip of what is set aside': mark('--entry=20201201-090000-a', '--skip'),
                         'a skip of an entry of marks': mark('--entry=' + skip, '--skip'),
                         'an unskip of an entry of marks': mark('--entry=' + skip, '--unskip')}
    s['idle marks 2 left'] = count() == 3
    s['skip one'] = home.answer('demo.gpu', 'ck_mark', 'r-open:h1', '--entry=20201205-090000-a', '--skip', '--uuid=u-c2')[0]
    time.sleep(1.1)
    s['after the skip of one'] = home.ck('r-open:h1', '--file=facts')
    s['unskip'] = [home.answer('demo.gpu', 'ck_mark', 'r-open:h1', '--entry=20201205-090000-a', '--unskip')[0]]
    time.sleep(1.1)
    s['unskip'].append(home.answer('demo.gpu', 'ck_mark', 'r-open:h1', '--entry=20201201-090000-a', '--unskip', '--name=power')[0])
    time.sleep(1.1)
    s['after the unskips'] = home.ck('r-open:h1', '--file=facts')

    # ----- no read ends in a traceback
    k1, x1 = art('r-open', 'k1'), art('r-open', 'x1')
    write(k1 / 'ck' / '20201201' / 'facts.yaml', 'list:\n- name: capacity\n  value: 1\n  2026: 100\n- name: fan\n  value: {yes: 3, no: 4, maybe: 1}\n  on: 5\n'
                                                 '- name: delivery\n  value: 2026-03-01\n')
    s['keys'] = (home.ck('r-open:k1'), home.said('demo.gpu', 'ck', 'r-open:k1'), home.said('demo.gpu', 'ck', 'r-open:k1', '--yaml'))
    facts(x1, '20201201', {'name': 'price', 'value': 10})
    write(x1 / 'ck' / '20201210-101500' / 'facts.yaml', 'list:\n- name: "pri')
    s['broken'] = {'now': home.said('demo.gpu', 'ck', 'r-open:x1'), 'before it': home.ck('r-open:x1', '--as_at=20201205'),
                   'before it, strict': home.said('demo.gpu', 'ck', 'r-open:x1', '--as_at=20201205', '--strict'),
                   'entries': home.ck('r-open:x1', '--entries'), 'timeline': home.ck('r-open:x1', '--timeline'),
                   'a fix of it': home.said('demo.gpu', 'ck_fix', 'r-open:x1', '--entry=20201210-101500', '--file=facts', '--name=price', '--value=11')}
    s['broken']['skip'] = home.said('demo.gpu', 'ck_mark', 'r-open:x1', '--entry=20201210-101500', '--skip')
    time.sleep(1.1)
    s['broken']['after the skip'] = home.ck('r-open:x1')

    # ----- protected repositories: sealed at rest, and no way in through a folder
    s['sodium'] = home.cx('protection', 'check')[0] == 0
    if s['sodium']:
        assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
        assert home.cx('protection', 'protect', 'r-team', '--for=t-machine', '-q')[0] == 0
        assert home.cx('protection', 'protect', 'r-strict', '--for=t-machine', '--sealed_only', '-q')[0] == 0
        sealed = {}
        for repo, alias in (('r-team', 'p1'), ('r-strict', 's1')):
            name, folder = '%s:%s' % (repo, alias), '--folder=../../../%s/demo.gpu/%s/ck' % (repo, alias)
            rc, r, out = home.answer('demo.gpu', 'ck_add', name, '--file=facts', '--name=secretname', '--value=77', '--tag=sealedtag', auto = True)
            assert rc == 0, out[-300:]
            e1 = r['entry']
            time.sleep(1.1)
            rc, r, out = home.answer('demo.gpu', 'ck_fix', name, '--entry=' + e1, '--file=facts', '--name=secretname', '--value=78', '--reason=secretreason',
                                     auto = True)
            assert rc == 0, out[-300:]
            e2 = r['entry']
            time.sleep(1.1)
            rc, r, out = home.answer('demo.gpu', 'ck_mark', name, '--entry=' + e2, '--skip', '--reason=secretreason', auto = True)
            assert rc == 0, out[-300:]
            time.sleep(1.1)
            rc, r, out = home.answer('demo.gpu', 'ck_add', name, '--file=sheet', '--data.model=secretmodel', auto = True)
            assert rc == 0, out[-300:]
            at_rest = files_under(art(repo, alias) / 'ck')
            clear = b''.join((art(repo, alias) / 'ck' / f).read_bytes() for f in at_rest)
            through = {'add': home.said('demo.gpu', 'ck_add', 'r-open:c1', folder, '--file=facts', '--name=secretname', '--value=1'),
                       'mark': home.said('demo.gpu', 'ck_mark', 'r-open:c1', folder, '--entry=' + e1, '--skip'),
                       'timeline': home.cx('demo.gpu', 'ck', 'r-open:c1', folder, '--timeline'),
                       'entries': home.cx('demo.gpu', 'ck', 'r-open:c1', folder, '--entries'),
                       'read': home.cx('demo.gpu', 'ck', 'r-open:c1', folder)}
            locked = {what: home.cx('demo.gpu', *words) for what, words in
                      (('read', ['ck', name]), ('timeline', ['ck', name, '--timeline']), ('add', ['ck_add', name, '--file=facts', '--name=x', '--value=1']),
                       ('mark', ['ck_mark', name, '--entry=' + e1, '--skip']))}
            sealed[repo] = {'files at rest': len(at_rest), 'clear files at rest': [f for f in at_rest if not f.endswith('.fpk')],
                            'secret words at rest': [x for x in SECRETS if x.encode() in clear],
                            'marks at rest': sorted(f.split('/')[1] for f in at_rest if '/marks.yaml' in f),
                            'open, now': home.value(name, 'secretname', auto = True),
                            'open, as known before the mark': home.value(name, 'secretname', '--known_at=' + e2[:15], auto = True),
                            'open, skipped': home.ck(name, '--file=facts', auto = True).get('skipped'), 'fix': e2,
                            'through a folder': {what: (x[0], 'sealedtag' in x[1] or 'secret' in x[1] or e2 in x[1], 'Traceback' in x[1], x[1][-300:])
                                                 for what, x in through.items()},
                            'locked': {what: (x[0], 'not found' in x[1], 'sealedtag' in x[1] or 'secret' in x[1]) for what, x in locked.items()},
                            'files after': files_under(art(repo, alias) / 'ck') == at_rest}
        s['sealed'] = sealed
    return s


############################################################ a folder of entries stays inside its artifact
@pytest.mark.parametrize('where', ['another artifact', 'an absolute path', 'another repository'])
def test_a_folder_outside_the_artifact_is_refused_for_every_command(story, where):
    for what, (rc, said, traceback) in story['outside'][where].items():
        assert rc != 0 and 'the folder of dated entries is a name inside its artifact' in said and not traceback, (what, said)
    # nothing was written there, and nothing of it was read
    assert story['outside left'] == (True, False)
    assert not any('of-c2' in said or 'theirs' in said or '20201201' in said for rc, said, traceback in story['outside'][where].values())


def test_a_folder_does_not_take_a_call_past_what_it_may_write_or_see(story):
    seen = story['scopes']
    assert 'failed' not in seen, seen
    # by its name: the scope of the call decides
    assert seen['add into r-other, the call may write r-open alone'][0] == 1 and 'may not write' in seen['add into r-other, the call may write r-open alone'][1]
    assert seen['mark in r-other, the call may write r-open alone'][0] == 1 and 'may not write' in seen['mark in r-other, the call may write r-open alone'][1]
    assert seen['add into r-open, the call may write r-open alone'][0] == 0 and seen['the hidden artifact by its name'][0] > 0
    # through a folder: refused before anything is read or written
    for what in ('add past write_repos', 'fix past write_repos', 'mark past write_repos', 'add into a hidden repository', 'read of a hidden repository',
                 'timeline of a hidden repository', 'entries of a hidden repository'):
        assert seen[what][0] == 1 and 'a name inside its artifact' in seen[what][1] and seen[what][2] == [], what
    assert story['scopes left'][0] and len(story['scopes left'][1]) == 2


def test_a_folder_inside_the_artifact_is_one(story):
    assert story['inside'] == (0, [0.05], ['mine'])


def test_a_folder_does_not_lead_into_a_protected_repository_without_its_key(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    for repo in ('r-team', 'r-strict'):
        for what, (rc, names, traceback, tail) in story['sealed'][repo]['through a folder'].items():
            assert rc != 0 and not names and not traceback and 'a name inside its artifact' in tail, (repo, what, tail)
        assert story['sealed'][repo]['files after']


############################################################ the writers check their words
def test_what_the_writers_refuse_is_said_and_leaves_nothing(story):
    r = story['refused']
    assert all(rc != 0 and not traceback for rc, said, traceback in r.values()), [k for k, v in r.items() if v[0] == 0 or v[2]]
    assert story['refused left']

    said = {k: v[1] for k, v in r.items()}
    assert "the start_date of the record other is no date: 'soon'" in said['add: a start_date that is no date']
    assert "is no date: 'Q3 2020'" in said['fix: a start_date that is no date'] and 'fixing a dated entry' in said['fix: a start_date that is no date']
    assert 'holds nothing but its name' in said['add: a name and no value']
    assert 'a snapshot (--data) is one whole file' in said['add: a snapshot with --by'] and '--data.by' in said['add: a snapshot with --by']
    assert 'a snapshot (--data) is one whole file' in said['add: a snapshot with --start_date']
    assert 'reads as a time of day' in said['add: a tag that reads as a time'] and 'does not end in a dot' in said['add: a tag that ends in a dot']
    for what in ('add: the file marks', 'add: the file MARKS', 'fix: the file Marks.yaml'):
        assert "marks.yaml is the engine's own" in said[what], what
    assert 'nothing to write' in said['fix: nothing to write'] and '--data' in said['fix: nothing to write']


def test_an_error_of_a_date_names_its_word_and_its_value(story):
    said = {k: v[1] for k, v in story['refused'].items()}
    assert '--as_at=20201232: ' in said['read: as_at 20201232'] and 'day' in said['read: as_at 20201232']
    assert '--as_at=20201210-9999: ' in said['read: as_at with a wrong time'] and 'hour' in said['read: as_at with a wrong time']
    # the hint names a time, and the word as_at where it is taken
    assert '--as_at=2020121013: not a date' in said['read: as_at of ten digits'] and 'YYYYMMDD-HHMM' in said['read: as_at of ten digits']
    assert '--known_at=20201232: ' in said['read: known_at 20201232']
    for what in ('read: known_at that is no date', 'nested read: known_at that is no date'):
        assert '--known_at=whenever: not a date' in said[what] and 'YYYYMMDD-HHMM' in said[what] and 'the word as_at' in said[what], what
    assert '--as_at=20201232: ' in said['nested read: as_at 20201232']


def test_a_word_that_a_list_of_entries_does_not_use_is_refused(story):
    said = {k: v[1] for k, v in story['refused'].items()}
    assert '--timeline' in said['timeline: strict'] and 'does not take --strict' in said['timeline: strict']
    assert 'does not take --file, --explain, --pin' in said['timeline: explain, a file and a pin']
    assert 'does not take --entries, --planned' in said['timeline: planned and entries']
    assert 'does not take --strict, --explain' in said['entries: strict and explain'] and 'does not take --pin' in said['entries: a pin']


def test_a_pin_that_names_nothing_is_an_error(story):
    said = {k: v[1] for k, v in story['refused'].items()}
    assert 'the pin nosuchname@20201222-120000-a names nothing that is there' in said['read: a pin of a name that is not there']
    assert 'the pin *@20190101 names nothing that is there' in said['read: a pin of everything to no entry']
    assert story['pinned']['pins'] == {'facts.yaml:speed': '20201222-120000-a'}


def test_a_fix_that_names_no_start_date_takes_the_one_of_the_record_it_corrects(story):
    rc, r, out = story['fix']
    assert rc == 0, out[-300:]
    assert story['fix values'] == (1, 6) and "start_date: '20201215'" in story['fix file']


def test_the_timeline_goes_by_both_moments(story):
    names = lambda what: [e['name'] for e in story['timeline'][what]['timeline']]
    fixed = story['fix'][1]['entry']

    assert names('all') == ['20201120', '20201201', fixed, '20201222-120000-a', '20201222-120000-b']
    assert names('as at the 5th') == ['20201120', '20201201', fixed]
    # the chain as it was known on the 5th: the fix was not written then
    assert names('as at the 5th, known then') == ['20201120', '20201201'] and names('known on the 21st') == ['20201120', '20201201']
    assert story['timeline']['as at the 5th, known then']['known_at'] == '20201205235959'
    assert [e['name'] for e in story['entries then']['entries']] == ['20201120', '20201201'] and story['entries then']['known_at'] == '20201205235959'


def test_a_value_and_a_key_of_a_record_are_typed_the_same_way(story):
    rc, text = story['typed']
    assert rc == 0, text
    # a number only where the text writes back as the same text; true stays the text that was typed
    lines = [line[2:] for line in text.splitlines()]
    for line in ("value: '1.10'", 'n: 5', 'ratio: 1.5', "code: '007'", "flag: 'true'", 'unit: USD'):
        assert line in lines, (line, text)
    # the word today is written as the day it is
    assert "start_date: '%s" % datetime.datetime.now(datetime.timezone.utc).strftime('%Y') in text
    rc, text = story['typed too']
    assert rc == 0 and 'value: 5' in [line[2:] for line in text.splitlines()] and "'yes': 'false'" in [line[2:] for line in text.splitlines()], text


def test_a_snapshot_is_fixed_as_a_record_is_and_the_hash_covers_it(story):
    before, after, then, nowhere = (story[k] for k in ('snapshot before', 'snapshot after', 'snapshot then', 'snapshot nowhere'))
    rc, r, out = story['snapshot fix']
    assert rc == 0, out[-300:]

    assert before['snapshots']['sheet.yaml']['data'] == {'model': 'X1', 'rev': 'D', 'by': 'vendor'}
    assert after['snapshots']['sheet.yaml']['data'] == {'model': 'X1', 'rev': 'E'} and after['snapshots']['sheet.yaml']['kept'] == 2
    assert after['snapshots']['sheet.yaml']['_entry'] == r['entry']
    # who fixed it and why are kept with the correction, where the timeline shows them
    assert [(m['mark'], m.get('by'), m.get('reason')) for m in story['snapshot marks']] == [('corrects', 'fixer', 'a slip')]
    # three reads with three different snapshots have three hashes; what was read before the fix has the hash it had
    assert len({before['hash'], after['hash'], nowhere['hash']}) == 3 and nowhere['snapshots'] == {}
    assert then['hash'] == before['hash'] and then['snapshots'] == before['snapshots']


def test_a_nested_call_that_names_its_own_day_reads_to_the_end_of_that_day(story):
    values = lambda what, which: story['days'][what][which].get('values')

    assert values('no date', 'own') == {'v': 3} and values('that day', 'own') == {'v': 3}
    # the run is as at 10:00: a read that names none takes that moment, one that names the day reads the whole day
    assert values('10:00 that day', 'none') == {'v': 1} and values('10:00 that day', 'own') == {'v': 3}
    assert values('10:00 the day after', 'own') == {'v': 3} and values('10:00 the day after', 'none') == {'v': 3}
    assert story['days']['10:00 that day']['none']['as_at'] == '20201221100059' and story['days']['10:00 that day']['own']['as_at'] == '20201221'
    # a nested read that names a time of its own keeps it
    assert story['relayed']['read'] == {'as_at': '20201221100059', 'values': {'v': 1}}


############################################################ both moments of a read
def test_an_answer_says_both_moments_and_given_back_they_give_the_same_answer(story):
    first, again = story['first'], story['again']
    today = datetime.datetime.now(datetime.timezone.utc).strftime('%Y')

    for what in first:
        assert 'error' not in first[what] and 'error' not in again[what], (what, first[what], again[what])
        # the day asked as it was asked, the moment known to the second
        assert len(first[what]['known_at']) == 14 and first[what]['as_at'][:4] in (today, '2020', str(int(today) + 1)), what
        for key in ('records', 'snapshots', 'hash', 'known_at'):
            assert again[what][key] == first[what][key], (what, key)
    assert first['plain']['known_at'][:4] == today and first['a past day, as known then']['known_at'] == '20201205235959'
    assert [x['value'] for x in first['plain']['records']] == [2]

    # ... whatever was written in between: an add, a fix, a snapshot, a skip
    assert story['later writes'] == [0, 0, 0, 0, 0]
    assert story['now']['hash'] != first['plain']['hash'] and story['now']['snapshots']['limits.yaml']['data'] == {'max': 2}
    assert [e['name'] for e in story['entries again']['entries']] == [e['name'] for e in story['first entries']['entries']]
    assert len(story['first entries']['entries']) == 2


def test_what_was_just_written_is_read_whatever_the_time_zone(story):
    behind, ahead = story['days of the zones']['behind'], story['days of the zones']['ahead']
    assert behind[0] < behind[1] and ahead[0] > ahead[1], 'the zones did not give the days they were made for: %s' % story['days of the zones']

    # a machine whose day is behind the UTC day: the entry is named by the UTC day, and the default read is of that day
    rc, day, value, as_at, today, own_day = story['behind']
    assert rc == 0 and day == behind[1] and value == 1 and as_at == behind[1] and today == 1
    # an explicit day is that day of the names
    assert own_day is None
    # a machine whose day is ahead: an entry that a hand named by its own day is in the default read too
    value, as_at, utc_day = story['ahead']
    assert value == 7 and as_at == ahead[0] and utc_day is None


############################################################ marks say what they do
def test_a_mark_that_would_change_nothing_is_refused(story):
    for idle, left in ((story['idle marks'], story['idle marks left']), (story['idle marks 2'], story['idle marks 2 left'])):
        assert all(rc != 0 and not traceback for rc, said, traceback in idle.values()), idle
        assert left
    said = {k: v[1] for d in (story['idle marks'], story['idle marks 2']) for k, v in d.items()}
    assert 'there is no skip to take back' in said['an unskip without a skip']
    assert 'holds no record with the name power' in said['a name that the entry does not hold']
    assert 'holds no record with the uuid u-zz' in said['a uuid that the entry does not hold']
    assert 'not by several of them' in said['a uuid and a name'] and 'not there' in said['an entry that is not there']
    assert 'set aside already' in said['a skip of what is set aside']
    assert 'holds only marks' in said['a skip of an entry of marks'] and 'holds only marks' in said['an unskip of an entry of marks']


def test_a_read_says_what_a_skip_took(story):
    rc, r, out = story['skip']
    assert rc == 0, out[-300:]
    after, before = story['after the skip'], story['before the skip']

    # power was held by the skipped entry alone: it is gone from the records, and the read says where it went
    assert [(x['name'], x['value']) for x in after['records']] == [('cost', 85)]
    assert after['skipped'] == [{'entry': '20201201-090000-a', 'file': 'facts.yaml', 'name': 'power', 'by': r['entry'], 'reason': 'not ours'}]
    assert 'skipped' not in before and sorted((x['name'], x['value']) for x in before['records']) == [('cost', 85), ('power', 100)]

    # one record skipped by its uuid: the older cost would be next - and is skipped with its entry
    one = story['after the skip of one']
    assert story['skip one'] == 0 and one['records'] == []
    assert sorted((x['entry'], x['name']) for x in one['skipped']) == [('20201201-090000-a', 'cost'), ('20201201-090000-a', 'power'),
                                                                        ('20201205-090000-a', 'cost')]


def test_an_unskip_takes_back_the_skips_of_the_records_too(story):
    # the entry of the 5th unskipped as a whole (its one record was skipped by its uuid); power used again by its name
    assert story['unskip'] == [0, 0]
    r = story['after the unskips']
    assert sorted((x['name'], x['value']) for x in r['records']) == [('cost', 85), ('power', 100)] and 'skipped' not in r


############################################################ no read ends in a traceback
def test_keys_that_are_no_text_are_read_and_printed(story):
    r, (rc, said, traceback), (rc_yaml, said_yaml, traceback_yaml) = story['keys']
    assert 'error' not in r and [x['name'] for x in r['records']] == ['capacity', 'fan', 'delivery'] and len(r['hash']) == 16
    assert r['records'][0]['2026'] == 100 and r['records'][1]['value']['maybe'] == 1
    assert (rc, traceback, rc_yaml, traceback_yaml) == (0, False, 0, False)


def test_a_file_that_does_not_parse_is_an_error_of_the_command_or_a_problem(story):
    b = story['broken']
    rc, said, traceback = b['now']
    assert rc != 0 and not traceback and '20201210-101500/facts.yaml does not parse (line 2)' in said

    # as at a day before that entry the read goes on, and says what it passed over; a strict read stops
    assert [x['value'] for x in b['before it']['records']] == [10]
    assert b['before it']['problems'] == ['20201210-101500/facts.yaml does not parse (line 2): the read went on without it']
    rc, said, traceback = b['before it, strict']
    assert rc != 0 and not traceback and 'problems: 20201210-101500/facts.yaml does not parse' in said
    assert len(b['entries']['entries']) == 2 and len(b['timeline']['timeline']) == 2

    # the writers go on too: a fix of that entry, and a skip of it - after which the default read answers again (the
    # fix stands at the place of the entry that it corrects)
    assert b['a fix of it'][0] == 0 and b['skip'][0] == 0 and not b['skip'][2]
    after = b['after the skip']
    assert [x['value'] for x in after['records']] == [11] and len(after['problems']) == 1


############################################################ protected repositories
def test_in_a_protected_repository_every_file_of_an_entry_is_sealed_marks_too(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    for repo in ('r-team', 'r-strict'):
        seen = story['sealed'][repo]
        assert seen['files at rest'] == 5 and seen['clear files at rest'] == [] and seen['secret words at rest'] == [], (repo, seen)
        assert len(seen['marks at rest']) == 2
        # open: the fix is skipped; before the mark it held - and the read says what the skip took
        assert seen['open, now'] == 77 and seen['open, as known before the mark'] == 78
        assert [(x['entry'], x['name']) for x in seen['open, skipped']] == [(seen['fix'], 'secretname')]
        # locked: not found, and nothing is named
        assert all(rc != 0 and not_found and not names for rc, not_found, names in seen['locked'].values()), (repo, seen['locked'])
