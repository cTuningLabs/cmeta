"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Two copies of one PROTECTED repository exchange what each lacks (`cx repo exchange`): it travels sealed, and the machine
that carries it needs no key; what both sides sealed is brought together where the key opens; a sealed-only repository
moves without its key as a whole or not at all; and nothing that an exchange leaves is a repository that does not open.

Throwaway keys and made-up names only. Three cMeta homes under pytest's temporary folder: `one` and `two` hold the key of
the same made-up person, `carrier` holds none. The home in use is never read or written. Every command is a process of
its own.

    python -m pytest test_exchange_protected.py -q -p no:cacheprovider
"""

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

import cmeta
from cmeta import exchange as ex

PACKAGE = pathlib.Path(cmeta.__file__).parent
CMR = 'artifact: people,0a1b2c3e4f5e6071\ncategory: repo,f4f792ab40c7498f\n'
REPORT = 'report,bfc4321ed14f4ac5'
SECRET = 'a made-up sentence that nobody without the key reads'

# the engine's own reader and writer in a process of its own, with the keys of its home
PROBE = '''
import json, os, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.of_the_machine(pr.machine_keys(cm)))
root = sys.argv[1]
if sys.argv[2] == 'write':
    for place, text in json.loads(sys.argv[3]).items():
        with pr.open(os.path.join(root, *place.split('/')), 'w', encoding = 'utf-8') as f:
            f.write(text)
elif sys.argv[2] == 'key':
    row = pr.row_of(root)
    print(json.dumps(pr.key_of(row)))
else:
    out = {}
    for name in sorted(os.listdir(os.path.join(root, 'report'))):
        folder = os.path.join(root, 'report', name)
        out[name] = {r['name']: r['value'] for r in pr.records(folder)}
        p = os.path.join(folder, '_desc.yaml')
        out[name]['desc'] = pr.read_text(p) if pr.isfile(p) else None
    print(json.dumps(out))
'''

KILLED = '''
import os, sys
from cmeta import exchange as ex
do, n = ex._do, [int(sys.argv[4])]
def cut(plan, s, keep):
    if n[0] == 0:
        os._exit(9)
    n[0] -= 1
    do(plan, s, keep)
ex._do = cut
if n[0] < 0:
    put = ex._put_list
    def after_one(*a, **kw):
        put(*a, **kw)
        os._exit(9)
    ex._put_list = after_one
ex.exchange(sys.argv[1], sys.argv[2], key = os.environ.get('MADE_UP_KEY') or None, keep = lambda: sys.argv[3])
'''


def write(root, place, text):
    p = pathlib.Path(root, *place.split('/'))
    p.parent.mkdir(parents = True, exist_ok = True)
    p.write_bytes(text if isinstance(text, bytes) else text.encode('utf-8'))
    return p


def facts(**values):
    return 'list:\n' + ''.join('- {name: %s, value: %s}\n' % x for x in sorted(values.items()))


def files(root):
    root = pathlib.Path(root)
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file() and not p.name.startswith(ex.LIST_FILE)}


def run(home, words, more = None):
    e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
    e.update({'CMETA_HOME': str(home), 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
              'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})
    e.update(more or {})
    p = subprocess.run([sys.executable] + [str(w) for w in words], stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                       stderr = subprocess.STDOUT, env = e, timeout = 600)
    return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


def cx(home, *words, auto = False):
    return run(home, ('-m', 'cmeta') + words, {'CMETA_PROTECTION_AUTO': 'yes'} if auto else None)


def answer(home, *words, auto = False):
    rc, out = cx(home, *(words + ('-j',)), auto = auto)
    tail = out.rsplit('-' * 60 + '\n', 1)[-1]
    assert '{' in tail, out
    return json.loads(tail[tail.index('{'):])


@pytest.fixture(scope = 'module')
def made(tmp_path_factory):
    """A home with a key, and the repository protected in each of its two ways: made once, copied for each test."""
    box = tmp_path_factory.mktemp('exchange-protected')
    home = box / 'home'
    rc, out = cx(home, 'protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    rc, out = cx(home, 'protection.key', 'person', 't-person', '--no_passphrase', '--who=a made-up person', '-q')
    assert rc == 0, out[-300:]
    rc, out = cx(home, 'protection.key', 'person', 't-other', '--no_passphrase', '--who=another made-up person', '-q')
    assert rc == 0, out[-300:]
    # (a home is copied without its index and its list of repositories: both name folders of the home that they are of)
    shutil.copytree(home, box / 'key', ignore = shutil.ignore_patterns('index', 'repos.json'))
    for kind in ('sealed', 'strict'):
        root = box / kind
        write(root, '_cmr.yaml', CMR)
        for alias, uid in (('p1', '1111111111111111'), ('p2', '2222222222222222')):
            write(root, 'report/%s/_cmeta.yaml' % alias, 'artifact: %s,%s\ncategory: %s\nname: %s\n' % (alias, uid, REPORT, SECRET))
            write(root, 'report/%s/_desc.yaml' % alias, 'about: %s\n' % SECRET)
            write(root, 'report/%s/ck/20260301/facts.yaml' % alias, facts(size = 96))
        shutil.copytree(root, box / (kind + '-clear'))
        assert cx(home, 'repo', 'plug', str(root), '-q')[0] == 0
        rc, out = cx(home, 'protection', 'protect', 'people', '--for=t-person', *(['--sealed_only'] if kind == 'strict' else []))
        assert rc == 0, out
        assert cx(home, 'repo', 'unplug', 'people', '-q')[0] == 0
    return box


class Three:
    """`one` and `two` hold the key and a copy each; `carrier` holds a third copy and no key."""

    def __init__(self, made, box, kind):
        self.made, self.box, self.kind = made, box, kind
        self.root = {n: box / ('copy-' + n) for n in ('one', 'two', 'carrier')}
        self.home = {n: box / ('home-' + n) for n in self.root}
        for n in self.root:
            shutil.copytree(made / kind, self.root[n])
            if n != 'carrier':
                shutil.copytree(made / 'key', self.home[n])
            rc, out = cx(self.home[n], 'repo', 'plug', str(self.root[n]), '-q')
            assert rc == 0, out

    def exchange(self, a, b, *words, auto = None):
        """An exchange by the home of `a`, with the copy of `b`."""
        return answer(self.home[a], 'repo', 'exchange', 'people', '--with=' + str(self.root[b]), *words, auto = a != 'carrier' if auto is None else auto)

    def ok(self, a, b, *words, **kw):
        r = self.exchange(a, b, *words, **kw)
        assert r['return'] == 0, r.get('error')
        return r

    def refused(self, a, b, *words, **kw):
        before = {n: files(x) for n, x in self.root.items()}
        r = self.exchange(a, b, *words, **kw)
        assert r['return'] == 1 and {n: files(x) for n, x in self.root.items()} == before
        return r['error']

    def write(self, n, **texts):
        rc, out = run(self.home[n], ['-c', PROBE, self.root[n], 'write', json.dumps({k.replace('__', '/').replace('_y', '.yaml'): v for k, v in texts.items()})])
        assert rc == 0, out

    def entry(self, n, alias, day, **values):
        if self.kind == 'sealed':
            # (a program that writes plain files, and the command that seals them)
            write(self.root[n], 'report/%s/ck/%s/facts.yaml' % (alias, day), facts(**values))
            rc, out = cx(self.home[n], 'protection', 'protect', 'people', '--unattended')
            assert rc == 0, out
            return
        rc, out = run(self.home[n], ['-c', PROBE, self.root[n], 'write', json.dumps({'report/%s/ck/%s/facts.yaml' % (alias, day): facts(**values)})])
        assert rc == 0, out

    def reads(self, n):
        rc, out = run(self.home[n], ['-c', PROBE, self.root[n], 'read'])
        assert rc == 0, out
        return json.loads(out.splitlines()[-1])

    def key(self, n):
        return json.loads(run(self.home[n], ['-c', PROBE, self.root[n], 'key'])[1].splitlines()[-1])

    def status(self, n):
        """What a holder's look at the copy counts that is not as it should be."""
        st = answer(self.home[n], 'protection', 'status', 'people', '--unattended')['status']
        odd = ('waiting', 'meta_waiting', 'not_opening', 'not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed', 'list_under_way', 'no_list')
        return {k: v for k, v in st.items() if k in odd and v}

    def same(self, a, b):
        return files(self.root[a]) == files(self.root[b])


@pytest.fixture()
def sealed(made, tmp_path):
    return Three(made, tmp_path, 'sealed')


@pytest.fixture()
def strict(made, tmp_path):
    return Three(made, tmp_path, 'strict')


def left(r, kind):
    return sorted(x['path'] for x in r['left'] if x['kind'] == kind)


# --- a protected repository

def test_a_machine_without_the_key_carries_it_and_a_holder_opens_it(sealed):
    three = sealed
    three.entry('one', 'p1', '20260401', size = 100)
    three.entry('two', 'p2', '20260501', size = 120)
    assert cx(three.home['carrier'], 'report', 'find')[1].count('p1') == 0             # hidden there

    three.ok('carrier', 'one')
    three.ok('carrier', 'two')
    r = three.ok('carrier', 'one')
    assert r['left'] == [] and three.same('one', 'two') and three.same('one', 'carrier')
    assert three.exchange('carrier', 'two')['moved'] == []

    want = {'p1': {'size': 100, 'desc': 'about: %s\n' % SECRET}, 'p2': {'size': 120, 'desc': 'about: %s\n' % SECRET}}
    assert three.reads('one') == three.reads('two') == want
    assert three.status('one') == three.status('two') == {}
    # nothing of what it holds is in clear on the machine that carried it: not in the copy, not in its list, not in its home
    for p in list(three.root['carrier'].rglob('*')) + list(three.home['carrier'].rglob('*')):
        assert not p.is_file() or SECRET.encode() not in p.read_bytes()
    assert '"report/p1/ck/20260401/facts.yaml.fpk"' in (three.root['carrier'] / ex.LIST_FILE).read_text(encoding = 'utf-8')


def test_the_same_day_sealed_on_both_sides_keeps_both_versions_where_the_key_opens(sealed):
    three = sealed
    F = 'report/p1/ck/20260401/facts.yaml.fpk'
    three.entry('one', 'p1', '20260401', size = 1, first = 7)
    three.entry('two', 'p1', '20260401', size = 2, second = 8)
    three.ok('carrier', 'one')
    r = three.ok('carrier', 'two')                                  # without the key nobody looks into the two
    assert r['moved'] == [] and left(r, 'conflict') == [F] and 'where the key opens' in r['left'][0]['why'] and r['both'] == []
    before = {n: files(three.root[n]) for n in ('one', 'two')}

    rc, out = cx(three.home['one'], 'repo', 'exchange', 'people', '--with=' + str(three.root['two']), auto = True)
    assert rc == 0 and out.count('BOTH VERSIONS ARE KEPT') == 1 and 'CONFLICT' not in out, out
    assert three.same('one', 'two') and three.status('one') == three.status('two') == {}
    day = {p: b for p, b in files(three.root['one']).items() if '/ck/20260401/' in p}
    assert len(day) == 2 and day[F] in (before['one'][F], before['two'][F])         # (the other one is sealed anew, for its own name)
    a = three.reads('one')
    assert a == three.reads('two') and a['p1']['first'] == 7 and a['p1']['second'] == 8
    # the digits in the name of a version tell nothing to who does not have the key: they are not those of the text, nor of the file
    beside = [p for p in day if p != F][0]
    assert not any(hashlib.sha256(x).hexdigest()[:12] in beside for x in (facts(size = 1, first = 7).encode(), facts(size = 2, second = 8).encode(), *day.values()))

    r = three.ok('carrier', 'one')                                  # and who carries follows
    assert r['left'] == [] and three.ok('carrier', 'two')['moved'] == [] and three.same('one', 'carrier') and three.same('one', 'two')


def test_two_changes_of_a_sealed_file_are_put_together_by_the_engines_reader(sealed):
    three = sealed
    three.entry('one', 'p1', '20260401', size = 1, first = 7)
    three.ok('one', 'two')
    three.entry('one', 'p1', '20260401', size = 5, first = 7)
    three.entry('two', 'p1', '20260401', size = 1, first = 9)
    r = three.ok('one', 'two')
    assert len(r['both']) == 1 and r['left'] == [] and three.same('one', 'two') and three.status('one') == three.status('two') == {}
    a = three.reads('one')
    assert a == three.reads('two') and (a['p1']['size'], a['p1']['first']) == (5, 9)
    # who has no key carries it all, and sees neither a value nor the digits of one
    three.ok('carrier', 'one')
    told = [b for p, b in files(three.root['carrier']).items() if '_versions.yaml' in p]
    assert len(told) == 1 and three.same('one', 'carrier') and b'over' not in told[0]


def test_a_description_sealed_anew_follows_and_the_same_text_sealed_twice_is_one(sealed):
    three = sealed
    # (the copy that carries takes part while all are the same: of a copy that has no list yet nobody knows whether what lies in it
    # is older or was put back - a difference is a conflict there. It was taken for older before)
    three.ok('carrier', 'one')
    three.ok('one', 'two')
    three.write('two', report__p1___desc_y = 'about: better\n')
    r = three.ok('one', 'two')
    assert [(x['kind'], x['path']) for x in r['moved']] == [('newer', 'report/p1/_desc.yaml.fpk')]
    assert three.reads('one')['p1']['desc'] == 'about: better\n'

    three.write('one', report__p1___desc_y = 'about: both\n')
    three.write('two', report__p1___desc_y = 'about: both\n')
    assert left(three.ok('carrier', 'one'), 'conflict') == []
    r = three.ok('one', 'two')
    assert [x['kind'] for x in r['moved']] == ['twice'] and three.same('one', 'two')

    three.write('one', report__p1___desc_y = 'about: mine\n')
    three.write('two', report__p1___desc_y = 'about: theirs\n')
    r = three.ok('one', 'two')
    assert r['moved'] == [] and left(r, 'conflict') == ['report/p1/_desc.yaml.fpk']


def test_a_meta_is_two_files_that_go_together(sealed):
    three = sealed
    three.ok('one', 'two')
    rc, out = cx(three.home['two'], 'report', 'update', 'p1', '--meta.name=another', '--meta.tags=new', auto = True)
    assert rc == 0, out
    r = three.ok('one', 'two')
    assert sorted(x['path'] for x in r['moved']) == ['report/p1/_cmeta.sealed.fpk', 'report/p1/_cmeta.yaml'] and three.status('one') == {}

    for n in ('one', 'two'):
        rc, out = cx(three.home[n], 'report', 'update', 'p1', '--meta.name=by ' + n, auto = True)
        assert rc == 0, out
    r = three.ok('one', 'two')
    assert r['moved'] == [] and len(left(r, 'conflict')) == 2 and three.status('one') == three.status('two') == {}


def test_what_waits_in_clear_is_not_carried_and_not_listed(sealed):
    three = sealed
    write(three.root['one'], 'report/p1/letter.txt', SECRET)
    write(three.root['one'], 'report/p3/_cmeta.yaml', 'artifact: p3,3333333333333333\ncategory: %s\nname: %s\n' % (REPORT, SECRET))
    r = three.ok('one', 'two')
    assert r['moved'] == [] and left(r, 'waits') == ['report/p1/letter.txt', 'report/p3/_cmeta.yaml']
    assert 'letter' not in (three.root['one'] / ex.LIST_FILE).read_text(encoding = 'utf-8')


def test_a_sealed_file_that_does_not_open_is_not_taken_where_the_key_opens(sealed):
    three = sealed
    p = three.root['two'] / 'report' / 'p1' / 'ck' / '20260301' / 'facts.yaml.fpk'
    write(three.root['two'], 'report/p1/ck/20260302/facts.yaml.fpk', p.read_bytes())      # sealed for another place
    r = three.ok('one', 'two')
    assert r['moved'] == [] and left(r, 'refused') == ['report/p1/ck/20260302/facts.yaml.fpk']


def test_a_reader_more_travels_by_a_holder_and_another_key_never(sealed, made):
    three = sealed
    three.ok('one', 'two')
    rc, out = cx(three.home['two'], 'protection', 'readers', 'people', '--add=t-other', '--unattended')
    assert rc == 0, out
    assert 'the key files of the two copies differ' in three.refused('carrier', 'two')
    r = three.ok('one', 'two')
    assert sorted(x['path'] for x in r['moved']) == ['_cmr.protected.fpk', '_cmr.yaml'] and three.same('one', 'two')
    assert three.reads('one')['p1']['size'] == 96

    # the same repository protected anew somewhere else: another repository key
    other = three.box / 'other'
    home = three.box / 'home-other'
    shutil.copytree(made / 'sealed-clear', other)
    shutil.copytree(made / 'key', home)
    assert cx(home, 'repo', 'plug', str(other), '-q')[0] == 0
    assert cx(home, 'protection', 'protect', 'people', '--for=t-person')[0] == 0
    three.root['other'] = other
    assert 'they hold two repository keys' in three.refused('one', 'other')
    assert 'only a call that opens both' in three.refused('carrier', 'other')
    assert three.reads('one')['p1']['size'] == 96


def test_a_copy_that_took_a_new_key_is_copied_anew_and_then_exchanges(sealed):
    three = sealed
    three.ok('one', 'two')
    three.write('one', report__p1___desc_y = 'about: better\n')
    rc, out = cx(three.home['one'], 'protection', 'rekey', 'people', '--unattended', '-q', auto = True)
    assert rc == 0, out
    for a, b in (('one', 'two'), ('two', 'one'), ('carrier', 'one')):
        said = three.refused(a, b)
        assert 'copy the folder anew from the copy that counts' in said and 'Traceback' not in said, said
    shutil.rmtree(three.root['two'])                                    # what the sentence says
    shutil.copytree(three.root['one'], three.root['two'])
    assert three.ok('one', 'two')['moved'] == []
    three.write('one', report__p1___desc_y = 'about: best\n')
    assert [x['kind'] for x in three.ok('one', 'two')['moved']] == ['newer'] and three.same('one', 'two') and three.status('one') == {}


def test_a_copy_in_clear_and_a_sealed_one_are_not_mixed(sealed, made):
    three = sealed
    three.root['clear'] = three.box / 'clear'
    shutil.copytree(made / 'sealed-clear', three.root['clear'])
    assert 'one copy is protected and the other is not' in three.refused('one', 'clear')


def test_the_list_of_before_the_sealing_is_said_and_begun_anew(made, tmp_path):
    root, home = tmp_path / 'copy', tmp_path / 'home'
    shutil.copytree(made / 'sealed-clear', root)
    shutil.copytree(made / 'key', home)
    assert cx(home, 'repo', 'plug', str(root), '-q')[0] == 0
    assert answer(home, 'repo', 'entries', 'people')['of_clear_files'] == 0
    assert cx(home, 'protection', 'protect', 'people', '--for=t-person')[0] == 0
    assert (root / ex.LIST_FILE).is_file()                          # (never sealed, and it does not wait)
    assert answer(home, 'repo', 'entries', 'people')['of_clear_files'] == 4
    r = answer(home, 'repo', 'entries', 'people', '--anew')
    assert r['return'] == 0 and r['of_clear_files'] == 0 and pathlib.Path(r['moved_to']).is_file()


# --- a sealed-only one

def test_a_sealed_only_repository_follows_whole_without_its_key(strict):
    three = strict
    for n in ('one', 'two'):
        three.ok('carrier', n)                                      # while they are the same: the lists begin
    three.entry('one', 'p1', '20260401', size = 100)
    three.write('one', report__p1___desc_y = 'about: better\n')
    rc, out = cx(three.home['one'], 'report', 'create', 'people:p4', '--meta.name=fourth', auto = True)
    assert rc == 0, out
    assert 'follow' not in three.ok('carrier', 'one')
    three.ok('carrier', 'two')
    assert three.same('one', 'two') and three.status('one') == three.status('two') == {}
    assert three.reads('two') == three.reads('one') and three.reads('two')['p1'] == {'size': 100, 'desc': 'about: better\n'}
    assert three.ok('carrier', 'two')['moved'] == [] and three.ok('two', 'one')['moved'] == []


def test_both_sealed_something_new_nothing_moves_without_the_key_and_with_it_the_two_lists_become_one(strict):
    three = strict
    for n in ('one', 'two'):
        three.ok('carrier', n)
    three.ok('one', 'two')
    three.entry('one', 'p1', '20260401', size = 1, first = 7)
    three.entry('one', 'p2', '20260402', size = 100)
    three.entry('two', 'p1', '20260401', size = 2, second = 8)
    three.write('two', report__p2___desc_y = 'about: better\n')
    for n, more in (('one', 'p4'), ('two', 'p5')):
        rc, out = cx(three.home[n], 'report', 'create', 'people:' + more, '--meta.name=made up', auto = True)
        assert rc == 0, out

    three.ok('carrier', 'one')
    assert 'both sides sealed something new' in three.refused('carrier', 'two')
    three.refused('one', 'two', auto = False)

    r = three.ok('one', 'two')
    assert [x['path'] for x in r['both']] == ['report/p1/ck/20260401/facts.yaml.fpk'] and r['left'] == [] and r['failed'] == [] and three.same('one', 'two')
    assert three.status('one') == three.status('two') == {}
    a = three.reads('one')
    assert a == three.reads('two') and set(a) == {'p1', 'p2', 'p4', 'p5'} and a['p2'] == {'size': 100, 'desc': 'about: better\n'}
    assert a['p1']['first'] == 7 and a['p1']['second'] == 8         # (the day that both wrote lies there in both versions)
    assert three.ok('one', 'two')['moved'] == [] and three.ok('two', 'one')['moved'] == []

    # each of the two goes on writing, and the machine that carries follows again
    three.entry('two', 'p1', '20260801', later = 9)
    three.entry('one', 'p1', '20260701', size = 8)
    three.ok('two', 'one')
    three.ok('carrier', 'two')
    assert three.same('one', 'carrier') and three.reads('one')['p1']['later'] == 9 and three.status('one') == three.status('two') == {}


def test_what_both_changed_stays_on_each_side_and_each_list_names_its_own(strict):
    three = strict
    three.ok('one', 'two')
    three.write('one', report__p1___desc_y = 'about: mine\n')
    three.write('two', report__p1___desc_y = 'about: theirs\n')
    three.entry('two', 'p1', '20260401', size = 100)
    for _ in range(2):
        r = three.ok('one', 'two')
        assert left(r, 'conflict') == ['report/p1/_desc.yaml.fpk'] and three.status('one') == three.status('two') == {}
    assert r['moved'] == []
    lists = [(three.root[n] / ex.LIST_FILE).read_bytes() for n in ('one', 'two')]
    three.ok('one', 'two')
    assert lists == [(three.root[n] / ex.LIST_FILE).read_bytes() for n in ('one', 'two')]
    assert three.reads('one')['p1'] == {'size': 100, 'desc': 'about: mine\n'} and three.reads('two')['p1'] == {'size': 100, 'desc': 'about: theirs\n'}


def test_one_direction_leaves_the_other_list_alone(strict):
    three = strict
    three.ok('one', 'two')
    three.entry('one', 'p1', '20260401', size = 100)
    three.entry('two', 'p1', '20260501', size = 120)
    before = files(three.root['one'])
    three.ok('one', 'two', '--one_way=to')
    assert files(three.root['one']) == before and three.status('one') == three.status('two') == {}
    assert three.reads('one')['p1']['size'] == 100 and three.reads('two')['p1']['size'] == 120
    three.ok('one', 'two')
    assert three.same('one', 'two') and three.reads('one')['p1']['size'] == 120 and three.status('one') == {}


def test_a_holders_delete_is_followed_on_a_word(strict):
    three = strict
    for n in ('one', 'two'):
        three.ok('carrier', n)
    rc, out = cx(three.home['one'], 'report', 'delete', 'p2', '-f', auto = True)
    assert rc == 0, out
    assert 'removed on the other side' in three.refused('carrier', 'one')
    three.ok('carrier', 'one', '--take_removals')
    three.ok('carrier', 'two', '--take_removals')
    assert set(three.reads('two')) == {'p1'} and three.status('two') == {} and three.same('one', 'two')


def test_a_holders_delete_stays_deleted_where_the_key_opens(strict):
    three = strict
    three.ok('one', 'two')
    rc, out = cx(three.home['one'], 'report', 'delete', 'p2', '-f', auto = True)
    assert rc == 0, out
    r = three.ok('one', 'two')
    assert r['moved'] == [] and len(left(r, 'removed')) == 4
    assert set(three.reads('one')) == {'p1'} and three.reads('two')['p2']['size'] == 96 and three.status('one') == three.status('two') == {}
    three.ok('one', 'two', '--take_removals')
    assert set(three.reads('two')) == {'p1'} and three.status('one') == three.status('two') == {}


def test_a_state_of_before_that_was_put_back_brings_nothing(strict):
    three = strict
    three.ok('one', 'two')
    old = {n: three.box / ('old-' + n) for n in ('two',)}
    shutil.copytree(three.root['two'], old['two'])
    three.write('one', report__p1___desc_y = 'about: revoked\n')
    three.ok('one', 'two')
    (three.root['two'] / ex.LIST_FILE).replace(three.box / 'list')
    shutil.rmtree(three.root['two'])
    shutil.copytree(old['two'], three.root['two'])
    (three.box / 'list').replace(three.root['two'] / ex.LIST_FILE)         # (whoever put it back kept the newest list)
    assert 'holds an OLDER state than at the last exchange' in three.refused('one', 'two')
    assert three.reads('one')['p1']['desc'] == 'about: revoked\n'


def test_two_copies_with_no_exchange_in_common_need_a_word(strict):
    three = strict
    three.entry('one', 'p1', '20260401', size = 100)
    three.entry('two', 'p1', '20260501', size = 120)
    assert 'no exchange in common' in three.refused('one', 'two')
    three.refused('carrier', 'one')
    three.ok('one', 'two', '--first')
    assert three.same('one', 'two') and three.reads('two')['p1']['size'] == 120 and three.status('one') == three.status('two') == {}


def test_a_state_of_before_that_was_put_back_is_not_carried_without_the_key(strict):
    three = strict
    for n in ('one', 'two'):
        three.ok('carrier', n)
    old = files(three.root['carrier'])
    three.write('one', report__p1___desc_y = 'about: revoked\n')
    three.ok('carrier', 'one')
    for place, data in old.items():                                     # somebody with no key puts the files of before back
        write(three.root['carrier'], place, data)
    assert 'a sealed list of before was put back' in three.refused('carrier', 'one')


def test_a_file_that_its_sealed_list_does_not_name_is_not_taken(strict):
    three = strict
    three.ok('one', 'two')
    p = three.root['two'] / 'report' / 'p1' / 'ck' / '20260301' / 'facts.yaml.fpk'
    before = p.read_bytes()
    three.entry('two', 'p1', '20260301', size = 97)
    p.write_bytes(before)                                               # an older sealed file put back
    write(three.root['two'], 'report/p1/ck/20260401/facts.yaml.fpk', before)
    r = three.ok('one', 'two')
    assert r['moved'] == [] and left(r, 'refused') == ['report/p1/ck/20260401/facts.yaml.fpk']
    assert three.reads('one')['p1']['size'] == 96 and three.status('one') == {}


def test_bytes_of_before_that_lie_on_both_sides_are_not_vouched_for_again(strict):
    three = strict
    three.ok('one', 'two')
    p = three.root['one'] / 'report' / 'p1' / '_desc.yaml.fpk'
    before = p.read_bytes()
    three.write('one', report__p1___desc_y = 'about: revoked\n')
    p.write_bytes(before)                                               # put back with no key; the other copy still names it
    three.exchange('one', 'two')
    three.exchange('two', 'one')
    assert three.status('one') == {'other_bytes': 1}
    assert 'PermissionError' in run(three.home['one'], ['-c', PROBE, three.root['one'], 'read'])[1]


FAILING = '''
import os, sys
from cmeta import exchange as ex
put, do = ex.pr._put, ex._do
def full(plan, s, keep):
    if s.kind == 'newer':
        raise OSError(28, 'No space left on device')
    do(plan, s, keep)
ex._do = full
r = ex.exchange(sys.argv[1], sys.argv[2], key = os.environ['MADE_UP_KEY'], keep = lambda: sys.argv[3])
print(len(r['failed']))
'''


def test_a_file_that_could_not_be_replaced_stays_read_as_it_was(strict):
    three = strict
    three.ok('one', 'two')
    three.write('two', report__p1___desc_y = 'about: better\n')
    three.entry('two', 'p1', '20260401', size = 100)
    rc, out = run(three.home['one'], ['-c', FAILING, three.root['one'], three.root['two'], three.box / 'kept'], {'MADE_UP_KEY': three.key('one')})
    assert rc == 0 and out.strip() == '1', out
    assert three.reads('one')['p1'] == {'size': 100, 'desc': 'about: %s\n' % SECRET} and three.status('one') == three.status('two') == {}
    three.ok('one', 'two')
    assert three.reads('one')['p1']['desc'] == 'about: better\n' and three.same('one', 'two') and three.status('one') == {}


@pytest.mark.parametrize('after', [-1, 0, 2, 4])
def test_a_run_with_the_key_that_was_killed_leaves_both_open(strict, after):
    three = strict
    three.ok('one', 'two')
    three.entry('one', 'p2', '20260402', size = 100)
    three.write('two', report__p2___desc_y = 'about: better\n')
    three.write('two', report__p1___desc_y = 'about: better\n')
    rc, out = cx(three.home['two'], 'report', 'create', 'people:p5', '--meta.name=made up', auto = True)
    assert rc == 0, out
    rc, out = run(three.home['one'], ['-c', KILLED, three.root['one'], three.root['two'], three.box / 'kept', after], {'MADE_UP_KEY': three.key('one')})
    assert rc == 9, out
    for n in ('one', 'two'):                                            # every file that was there reads: before, or after
        got = three.reads(n)
        assert {'p1', 'p2'} <= set(got) and got['p1']['size'] == 96 and got['p1']['desc'].startswith('about: ')
    three.ok('one', 'two')
    assert three.same('one', 'two') and three.status('one') == three.status('two') == {}
    a = three.reads('one')
    assert a == three.reads('two') and a['p2'] == {'size': 100, 'desc': 'about: better\n'} and 'p5' in a


@pytest.mark.parametrize('after', [1, 2, 3])
def test_a_run_without_the_key_that_was_killed_is_ended_by_the_next(strict, after):
    three = strict
    for n in ('one', 'two'):
        three.ok('carrier', n)
    three.entry('one', 'p2', '20260402', size = 100)
    three.write('one', report__p1___desc_y = 'about: better\n')
    three.entry('one', 'p1', '20260403', size = 101)
    rc, out = run(three.home['carrier'], ['-c', KILLED, three.root['two'], three.root['one'], three.box / 'kept', after])
    assert rc == 9, out
    three.ok('carrier', 'one')
    three.ok('carrier', 'two')
    assert three.same('one', 'two') and three.status('two') == {} and three.reads('one') == three.reads('two')
