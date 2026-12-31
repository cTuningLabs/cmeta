"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Dated records (ck) with real processes: eight writers of one artifact at one moment - each write gets an entry of
its own, none is written over, readers beside them see no error; and a fix whose writer is stopped between its two
files - the entry it leaves is not whole, the read says so and gives what it gave before. The same for an artifact in
the clear and for one of a sealed-only repository.

Made-up names and numbers only. Every writer, reader and command is a process of its own, in a cMeta home of its own
under pytest's temporary folder.

    python -m pytest test_ck_writers_at_once_and_stopped.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import subprocess
import sys
import time

import pytest
import yaml

import cmeta
from cmeta import protected as pr

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# one writer, one reader, or a writer that is stopped - each a process of its own; its last line is what it saw
WORKER = '''
import json, os, sys, time
from cmeta import CMeta
from cmeta import protected as pr

kind, art = sys.argv[1], sys.argv[2]
cm = CMeta()
ck = lambda **words: cm.access(dict({'category': 'demo.gpu', 'arg1': art, 'con': False}, **words))
assert cm.access({'category': 'demo.gpu', 'command': 'find', 'arg1': art, 'con': False})['return'] == 0

if kind == 'write':
    when, who, how_many, tag = float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
    ready = time.time() < when
    while time.time() < when:
        time.sleep(0.0005)
    out = []
    for i in range(how_many):
        words = dict(command = 'ck_add', file = 'facts', name = 'n', value = who * 1000 + i, by = 'w%d' % who)
        if tag != '-':
            words['tag'] = tag
        r = ck(**words)
        out.append([r['return'], r.get('entry'), str(r.get('error', ''))[-200:], who * 1000 + i])
    print(json.dumps({'ready': ready, 'writes': out}))

elif kind == 'read':
    when, seconds = float(sys.argv[3]), float(sys.argv[4])
    while time.time() < when - 0.3:
        time.sleep(0.001)
    reads, errors, end = 0, [], time.time() + seconds
    while time.time() < end:
        for words in (dict(command = 'ck', file = 'facts'), dict(command = 'ck', entries = True), dict(command = 'ck', timeline = True)):
            r = ck(**words)
            reads += 1
            if r['return'] > 0 or r.get('problems'):
                errors.append(str(r.get('error') or r.get('problems'))[-200:])
    print(json.dumps({'reads': reads, 'errors': errors[:5], 'how many errors': len(errors)}))

elif kind in ('stopped', 'between', 'stopped early'):
    entry, fired, real_put, real_replace = sys.argv[3], [], pr._ck_put, pr.os.replace
    seen = {}

    def put(target, text):
        fired.append(os.path.basename(target))
        if len(fired) == 2 and kind == 'stopped':
            sys.stdout.flush()
            os._exit(9)                                  # the process ends here: its marks are written, its records are not
        if len(fired) == 2 and kind == 'between':
            r = ck(command = 'ck', file = 'facts')
            seen.update(value = [x['value'] for x in r['records']], problems = r.get('problems'), hash = r['hash'],
                        files = ck(command = 'ck', entries = True)['entries'][-1]['files'])
        return real_put(target, text)

    def replace(src, dst):
        if kind == 'stopped early':
            sys.stdout.flush()
            os._exit(8)                                  # ... or here: its first file is written, and not put in place
        return real_replace(src, dst)

    pr._ck_put, pr.os.replace = put, replace
    r = ck(command = 'ck_fix', entry = entry, file = 'facts', name = 'price', value = 11, reason = 'a slip')
    print(json.dumps({'fired': fired, 'between': seen, 'return': r['return'], 'entry': r.get('entry'), 'error': r.get('error')}))
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self, auto = False):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        return e

    def cx(self, *args, auto = False):
        p = subprocess.run([sys.executable, '-B', '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                           stderr = subprocess.STDOUT, env = self.env(auto), timeout = 600, cwd = self.path)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def answer(self, *args, auto = False):
        rc, out = self.cx(*(list(args) + ['-j']), auto = auto)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):]), out
        except ValueError:
            return rc, {}, out

    def ck(self, artifact, *args, auto = False):
        rc, r, out = self.answer('demo.gpu', 'ck', artifact, '--file=facts', *args, auto = auto)
        return r if rc == 0 else {'error': r.get('error') or out[-300:]}

    def start(self, script, *words, auto = False):
        """A worker started, not waited for."""
        return subprocess.Popen([sys.executable, '-B', str(script)] + [str(w) for w in words], stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                                stderr = subprocess.STDOUT, env = self.env(auto), cwd = self.path)


def done(process):
    """(exit code, what the worker saw - its last line -, the end of its output)."""
    out = process.communicate(timeout = 600)[0].decode('utf-8', 'replace').replace('\r\n', '\n')
    try:
        return process.returncode, json.loads(out.strip().splitlines()[-1]), out[-600:]
    except (ValueError, IndexError):
        return process.returncode, None, out[-600:]


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


@pytest.fixture(scope = 'module')
def place(tmp_path_factory):
    box = tmp_path_factory.mktemp('ck-at-once')
    home = Home(box / 'home')
    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-open': '2c3d4e5f60718293', 'r-strict': '4e5f607182930415'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (GPU, CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)
    write(box / 'worker.py', WORKER)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    for repo, alias in (('r-open', 'k1'), ('r-open', 'k2'), ('r-open', 'k3'), ('r-open', 'k4'), ('r-strict', 's1'), ('r-strict', 's2')):
        rc, out = home.cx('demo.gpu', 'add', '%s:%s' % (repo, alias), '--tags=demo', '-q')
        assert rc == 0, out[-400:]
    sodium = home.cx('protection', 'check')[0] == 0
    if sodium:
        assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
        assert home.cx('protection', 'protect', 'r-strict', '--for=t-machine', '--sealed_only', '-q')[0] == 0
    return {'home': home, 'box': box, 'worker': box / 'worker.py', 'sodium': sodium, 'art': lambda repo, alias: box / repo / 'demo.gpu' / alias}


############################################################ several writers at one moment
@pytest.mark.parametrize('alias,tag', [('k1', 'web'), ('k2', '-')])
def test_eight_writers_at_one_moment_each_get_an_entry_of_their_own(place, alias, tag):
    home, art, name = place['home'], place['art']('r-open', alias), 'r-open:' + alias
    writers, each = 8, 6
    when = time.time() + 30                              # every process is up and waits for this moment
    ps = [home.start(place['worker'], 'write', name, when, i + 1, each, tag) for i in range(writers)]
    readers = [home.start(place['worker'], 'read', name, when, 6) for i in range(2)]
    got, read = [done(p) for p in ps], [done(p) for p in readers]

    assert all(rc == 0 and seen is not None for rc, seen, out in got + read), [out for rc, seen, out in got + read if rc != 0 or seen is None][:1]
    assert sum(1 for rc, seen, out in got if seen['ready']) >= 6, 'the writers were not up in time: this was no race'
    rows = [x for rc, seen, out in got for x in seen['writes']]

    # every write answers "written", with a name of its own
    assert [x for x in rows if x[0] != 0] == [] and len(rows) == writers * each
    assert len({x[1].lower() for x in rows}) == len(rows)
    # every entry holds the one record of the write that was told its name - none is written over, none is shared
    folders = sorted(os.listdir(str(art / 'ck')))
    held = {}
    for n in folders:
        text = (art / 'ck' / n / 'facts.yaml').read_text(encoding = 'utf-8') if (art / 'ck' / n / 'facts.yaml').is_file() else ''
        held[n] = (sorted(os.listdir(str(art / 'ck' / n))), [int(line.split(':')[1]) for line in text.splitlines() if line.strip().startswith('value:')])
    assert sorted(x[1] for x in rows) == folders
    assert all(held[x[1]] == (['facts.yaml'], [x[3]]) for x in rows), [(x, held[x[1]]) for x in rows if held[x[1]] != (['facts.yaml'], [x[3]])][:3]
    # they did fall on each other: at least eight entries carry the same second, told apart by a counter of three digits
    seconds = sorted({n[:15] for n in folders})
    most = max(seconds, key = lambda s: sum(1 for n in folders if n[:15] == s))
    crowd = [n for n in folders if n[:15] == most]
    assert len(crowd) >= 8, 'the writes did not fall into one second (%d at most): this was no race' % len(crowd)
    stem = most + ('-' + tag if tag != '-' else '')
    assert crowd == [stem] + ['%s-%03d' % (stem, i) for i in range(1, len(crowd))]
    # the readers beside them saw no error and nothing passed over
    assert all(seen['how many errors'] == 0 and seen['reads'] > 0 for rc, seen, out in read), [seen for rc, seen, out in read]

    # the read after: of the values that no other writer had seen, the one whose entry comes last holds - and where
    # there are several (a quick machine may leave one alone at the end), the read says that they differ
    recs = {n: yaml.safe_load((art / 'ck' / n / 'facts.yaml').read_text(encoding = 'utf-8')) for n in folders}
    recs = {n: (x['list'] if isinstance(x, dict) else x)[0] for n, x in recs.items()}
    had_seen = {i for x in recs.values() for i in x['saw']}
    stand = [n for n in folders if pr.record_id(n, 'facts.yaml', recs[n]) not in had_seen]
    r = home.ck(name)
    assert stand and [x['value'] for x in r['records']] == held[stand[-1]][1]
    assert [o['record'] for o in r.get('open', [])] == (['facts.yaml:n'] if len(stand) > 1 else [])
    assert ('nobody has decided' in str(home.ck(name, '--strict').get('error'))) == (len(stand) > 1)


############################################################ a writer that is stopped
def start_of_a_price(place, repo, alias):
    """An artifact with a price of 10 and, in a later entry, of 12 - written by the commands (sealed where the
    repository is sealed-only): (its name, the two entries, whether the calls hold the keys of the machine)."""
    home, name, auto = place['home'], '%s:%s' % (repo, alias), repo == 'r-strict'
    made = []
    for value in (10, 12):
        rc, r, out = home.answer('demo.gpu', 'ck_add', name, '--file=facts', '--name=price', '--value=%d' % value, auto = auto)
        assert rc == 0, out[-300:]
        made.append(r['entry'])
        time.sleep(1.1)
    return name, made, auto


@pytest.mark.parametrize('repo,alias', [('r-open', 'k3'), ('r-strict', 's1')])
def test_a_fix_whose_writer_is_stopped_between_its_files_changes_nothing_and_is_said(place, repo, alias):
    if repo == 'r-strict' and not place['sodium']:
        pytest.skip('no libsodium on this Python')
    home, art = place['home'], place['art'](repo, alias)
    name, (first, second), auto = start_of_a_price(place, repo, alias)
    before = home.ck(name, auto = auto)
    assert [x['value'] for x in before['records']] == [12] and 'problems' not in before

    # the writer of a fix of the first entry ends after its marks and before its records
    rc, seen, out = done(home.start(place['worker'], 'stopped', name, first, auto = auto))
    assert rc == 9, 'the writer was not stopped where it should be (exit %s): %s' % (rc, out)
    left = [n for n in sorted(os.listdir(str(art / 'ck'))) if n not in (first, second)]
    assert len(left) == 1 and sorted(os.listdir(str(art / 'ck' / left[0]))) == ['marks.yaml.fpk' if auto else 'marks.yaml']

    # every read gives what it gave before - the newest price, and the first one as it was known then - and says
    # that an entry is not whole
    after = home.ck(name, auto = auto)
    assert (after['records'], after['hash']) == (before['records'], before['hash'])
    assert after['problems'] == ['%s corrects %s and holds no file of records: it is not whole' % (left[0], first)]
    assert [x['value'] for x in home.ck(name, '--pin+=price@' + first, auto = auto)['records']] == [10]
    assert 'not whole' in home.ck(name, '--strict', auto = auto)['error']

    # the fix written again, whole: it stands at the place of the first entry, and the half one is still said
    time.sleep(1.1)
    rc, r, out = home.answer('demo.gpu', 'ck_fix', name, '--entry=' + first, '--file=facts', '--name=price', '--value=11', auto = auto)
    assert rc == 0, out[-300:]
    whole = home.ck(name, '--explain', auto = auto)
    assert [x['value'] for x in whole['records']] == [12] and len(whole['problems']) == 1
    assert [x['value'] for x in home.ck(name, '--known_at=' + second[:15], auto = auto)['records']] == [12]
    assert [x['value'] for x in home.ck(name, '--pin+=price@' + r['entry'], auto = auto)['records']] == [11]


def test_a_writer_that_is_stopped_before_its_first_file_is_in_place_leaves_no_file_of_an_entry(place):
    home, art = place['home'], place['art']('r-open', 'k4')
    name, (first, second), auto = start_of_a_price(place, 'r-open', 'k4')
    before = home.ck(name)

    rc, seen, out = done(home.start(place['worker'], 'stopped early', name, first))
    assert rc == 8, 'the writer was not stopped where it should be (exit %s): %s' % (rc, out)
    left = [n for n in sorted(os.listdir(str(art / 'ck'))) if n not in (first, second)]
    on_its_way = os.listdir(str(art / 'ck' / left[0]))
    assert len(left) == 1 and len(on_its_way) == 1 and on_its_way[0].startswith('marks.yaml.tmp-')

    # the entry is there with no file at all: nothing is read from it, nothing changes
    after = home.ck(name)
    assert (after['records'], after['hash']) == (before['records'], before['hash']) and 'problems' not in after
    rc, r, out = home.answer('demo.gpu', 'ck', name, '--entries')
    assert [(e['name'], e['files']) for e in r['entries']] == [(first, ['facts.yaml']), (second, ['facts.yaml']), (left[0], [])]


@pytest.mark.parametrize('repo,alias', [('r-open', 'k3'), ('r-strict', 's2')])
def test_a_reader_between_the_two_files_of_a_fix_gets_what_it_got_before(place, repo, alias):
    if repo == 'r-strict' and not place['sodium']:
        pytest.skip('no libsodium on this Python')
    home = place['home']
    if alias == 'k3':
        # (the artifact of the story above: its half entry stays, and is said by every read)
        name, auto = 'r-open:k3', False
        first = sorted(os.listdir(str(place['art'](repo, alias) / 'ck')))[0]
    else:
        name, (first, second), auto = start_of_a_price(place, repo, alias)
    before = home.ck(name, auto = auto)

    rc, seen, out = done(home.start(place['worker'], 'between', name, first, auto = auto))
    assert rc == 0 and seen is not None and seen['return'] == 0, out
    assert seen['fired'] == ['marks.yaml', 'facts.yaml'], 'the hook on the writer of a file did not fire'
    # between the marks and the records: the entry is there, holds its marks alone, and the read is the one of before
    assert seen['between']['value'] == [12] and seen['between']['hash'] == before['hash'] and seen['between']['files'] == ['marks.yaml']
    assert '%s corrects %s and holds no file of records: it is not whole' % (seen['entry'], first) in seen['between']['problems']

    after = home.ck(name, auto = auto)
    assert [x['value'] for x in after['records']] == [12] and not any(seen['entry'] in p for p in after.get('problems', []))
    assert [x['value'] for x in home.ck(name, '--pin+=price@' + seen['entry'], auto = auto)['records']] == [11]
