"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The meta of an artifact in a protected repository (cmeta/protected.py): `_cmeta.json` keeps in clear only what the
index needs to find an artifact without a key - `artifact`, `category`, `tags` and the two times - and the whole meta
is sealed beside it in `_cmeta.sealed.fpk`. Nobody lists keys: every other key, a nested one or one added later, is
sealed by itself.

A holder of the key reads and writes the meta as before: find, load, a match on any value, update and add give and
take the whole meta, and the engine splits it on every write. The index of the home never holds a sealed value,
whoever builds it. Without the key the artifact is hidden, and a write of its meta is refused.

Throwaway keys and made-up names only. The whole story runs once, in a cMeta home of its own under pytest's
temporary folder (the home in use is never read or written); each test looks at one thing it left.

    python -m pytest test_protected_metas.py -q -p no:cacheprovider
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
CLEAR = {'artifact', 'category', 'tags', 'creation_timestamp', 'last_update_timestamp'}

# made-up people: alias -> (name, badge); the names and badges are in the metas alone
PEOPLE = {'p1': ('Ada Exemplar', 'badge-0a17'), 'p2': ('Ben Sampleton', 'badge-1b28'),
          'p3': ('Cy Madeupson', 'badge-2c39'), 'p4': ('Di Placeholder', 'badge-3d4a')}
WORDS = sorted(w for pair in PEOPLE.values() for w in pair)
NOTE = 'a made-up note written sealed 5e6f'
NEW_NAME = 'Eve Inventedby Thetest'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# a file of a protected repository read or written through the engine by this process: with the machine's own keys,
# or with none - one line says what happened
PROBE = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm) if sys.argv[2] == 'key' else {})
try:
    if sys.argv[3] == 'read':
        sys.stdout.write('READ ' + pr.read_text(sys.argv[1]))
    else:
        with pr.open(sys.argv[1], 'w', encoding = 'utf-8') as f:
            f.write(sys.argv[4])
        sys.stdout.write('WRITTEN')
except PermissionError as e:
    sys.stdout.write('REFUSED ' + str(e))
except FileNotFoundError as e:
    sys.stdout.write('MISSING')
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

    def found(self, category, *args, **kw):
        rc, r = self.answer(category, 'find', *args, **kw)
        return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts') or [])

    def probe(self, path, key, what, text = ''):
        return self.run(['-c', PROBE, str(path), 'key' if key else 'none', what, text])[1]

    def hits(self, words):
        """How many of the words are in any file of the home but its repositories (its indexes): bytes, UTF-8."""
        blobs = []
        for root, dirs, files in os.walk(self.path):
            dirs[:] = [d for d in dirs if d != 'repos']
            for f in files:
                try:
                    blobs.append(pathlib.Path(root, f).read_bytes())
                except OSError:
                    pass
        return sum(1 for w in words if any(w.encode('utf-8') in b for b in blobs))


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def metas(team):
    """{alias: the _cmeta.json of each person as it lies on the disk}"""
    return {p.parent.name: json.loads(p.read_text(encoding = 'utf-8')) for p in sorted((team / 'demo.person').glob('*/_cmeta.json'))}


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each step answered and left on the disk."""
    box = tmp_path_factory.mktemp('protected-metas')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    defs, team = box / 'r-defs', box / 'r-team'
    write(defs / '_cmr.yaml', 'artifact: r-defs,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(team / '_cmr.yaml', 'artifact: r-team,1b2c3d4e5f607182\ncategory: %s\n' % REPO_CATEGORY)
    write(defs / 'category' / 'demo.person' / '_cmeta.yaml',
          "artifact: demo.person,3d4e5f6071829304\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % CATEGORY_CATEGORY)
    write(defs / 'category' / 'demo.person' / 'api' / 'v1.py', CATEGORY_CODE)
    for repo in (defs, team):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0

    for alias, (name, badge) in PEOPLE.items():
        rc, out = home.cx('demo.person', 'add', 'r-team:' + alias, '--meta.name=' + name, '--meta.badge=' + badge,
                          '--meta.contact.room=room of ' + alias, '--tags=member,demo', '-q')
        assert rc == 0, out
    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]

    s = {'home': home, 'team': team}
    s['before'] = metas(team)
    s['bytes_before'] = {a: (team / 'demo.person' / a / '_cmeta.json').read_bytes() for a in PEOPLE}
    s['hits_before'] = home.hits(WORDS)

    s['protect'] = home.answer('protection', 'protect', 'r-team', '--for=t-machine')
    s['clear'] = metas(team)
    s['sealed_beside'] = sorted(p.parent.name for p in (team / 'demo.person').glob('*/_cmeta.sealed.fpk'))
    s['hits_protected'] = home.hits(WORDS)
    assert home.cx('--reindex', '-q')[0] == 0
    s['hits_reindexed'] = home.hits(WORDS)

    s['locked'] = {'all': home.found('demo.person'), 'tags': home.found('demo.person', '--tags=member'),
                   'match': home.found('demo.person', '--match.badge=badge-1b28'), 'load': home.answer('demo.person', 'load', 'p2')}
    s['open'] = {'all': home.answer('demo.person', 'find', auto = True)[1].get('artifacts') or [],
                 'tags': home.found('demo.person', '--tags=member', auto = True),
                 'no_tag': home.found('demo.person', '--tags=nobody-has-this-tag', auto = True),
                 'match': home.found('demo.person', '--match.badge=badge-1b28', auto = True),
                 'match_nested': home.found('demo.person', '--match.contact.room=room of p3', auto = True),
                 'load': home.answer('demo.person', 'load', 'p2', auto = True)}

    # a holder of the key updates a meta and adds an artifact
    s['update'] = home.cx('demo.person', 'update', 'p2', '--meta.note=' + NOTE, '-q', auto = True)
    s['clear_updated'] = metas(team)['p2']
    s['whole_updated'] = home.probe(team / 'demo.person' / 'p2' / '_cmeta.json', True, 'read')
    s['add'] = home.cx('demo.person', 'add', 'r-team:p9', '--meta.name=' + NEW_NAME, '--tags=member,demo', '-q', auto = True)
    new = team / 'demo.person' / 'p9'
    s['new_files'] = sorted(p.name for p in new.iterdir()) if new.is_dir() else []
    s['new_clear'] = metas(team).get('p9') or {}
    s['hits_written'] = home.hits([NOTE, NEW_NAME])
    s['found_note'] = home.found('demo.person', '--match.note=' + NOTE, auto = True)
    s['found_new'] = home.found('demo.person', '--match.name=' + NEW_NAME, auto = True)
    s['status'] = home.answer('protection', 'status', 'r-team', '--unattended')

    # without the key
    meta3 = team / 'demo.person' / 'p3' / '_cmeta.json'
    s['write_refused'] = home.probe(meta3, False, 'write', '{"artifact": "forged"}')
    s['meta3_bytes'] = meta3.read_bytes()
    s['read_no_key'] = home.probe(meta3, False, 'read')
    s['update_no_key'] = home.cx('demo.person', 'update', 'p3', '--meta.note=forged', '-q')
    s['add_no_key'] = home.cx('demo.person', 'add', 'r-team:p10', '--meta.name=No Key Here', '--tags=member,demo', '-q')
    s['p10'] = (team / 'demo.person' / 'p10').exists()

    s['unprotect'] = home.answer('protection', 'unprotect', 'r-team', '--unattended')
    s['after'] = metas(team)
    s['bytes_after'] = {a: (team / 'demo.person' / a / '_cmeta.json').read_bytes() for a in PEOPLE}
    s['sealed_left'] = sorted(p.as_posix() for p in team.rglob('*.fpk') if p.name != '_cmr.protected.fpk')
    s['hits_after'] = home.hits(WORDS)
    s['found_after'] = home.found('demo.person')
    return s


############################################################ what lies on the disk and in the index
def test_before_the_sealing_the_index_holds_the_whole_metas(story):
    # what makes the checks below mean something: the made-up names and badges are in the index of a plain repository
    assert story['hits_before'] == len(WORDS)


def test_the_clear_part_is_artifact_category_tags_and_the_times(story):
    assert story['protect'][0] == 0 and story['protect'][1]['status']['meta_sealed'] == len(PEOPLE)

    for alias, whole in story['before'].items():
        clear = story['clear'][alias]
        assert set(clear) == set(whole) & CLEAR == {'artifact', 'category', 'tags', 'creation_timestamp'}
        assert all(clear[k] == whole[k] for k in clear)
        assert not {'name', 'badge', 'contact'} & set(clear)


def test_the_whole_meta_is_sealed_beside_its_clear_part(story):
    assert story['sealed_beside'] == sorted(PEOPLE)


def test_the_index_holds_no_sealed_value(story):
    # right after protect (it indexes the repository again), and after a reindex of everything by a process with no key
    assert story['hits_protected'] == 0
    assert story['hits_reindexed'] == 0


############################################################ locked, and with the key
def test_locked_nothing_is_found_whatever_is_searched(story):
    locked = story['locked']
    assert locked['all'] == [] and locked['tags'] == [] and locked['match'] == []
    assert locked['load'][0] == 16


def test_with_the_key_find_gives_every_whole_meta(story):
    arts = {a['cmeta_ref_parts']['artifact_alias']: a['cmeta'] for a in story['open']['all']}
    assert arts == story['before']


def test_with_the_key_the_tag_filter_works(story):
    assert story['open']['tags'] == sorted(PEOPLE)
    assert story['open']['no_tag'] == []


def test_with_the_key_a_match_on_a_sealed_value_finds_it(story):
    assert story['open']['match'] == ['p2']
    assert story['open']['match_nested'] == ['p3']


def test_with_the_key_load_gives_the_whole_meta(story):
    rc, r = story['open']['load']
    assert rc == 0 and r['cmeta'] == story['before']['p2']


############################################################ a holder of the key writes
def test_an_update_with_the_key_keeps_the_split(story):
    rc, out = story['update']
    assert rc == 0, out[-300:]

    clear = story['clear_updated']
    assert set(clear) == CLEAR and 'note' not in clear

    assert story['whole_updated'].startswith('READ ')
    whole = json.loads(story['whole_updated'][5:])
    assert whole['note'] == NOTE and all(whole[k] == v for k, v in story['before']['p2'].items())
    assert story['found_note'] == ['p2']


def test_an_add_with_the_key_seals_the_new_meta(story):
    rc, out = story['add']
    assert rc == 0, out[-300:]
    assert story['new_files'] == ['_cmeta.json', '_cmeta.sealed.fpk']
    assert set(story['new_clear']) <= CLEAR and story['new_clear']['tags'] == ['member', 'demo']
    assert story['found_new'] == ['p9']


def test_what_a_holder_wrote_is_not_in_the_index(story):
    assert story['hits_written'] == 0


def test_status_says_no_meta_waits(story):
    rc, r = story['status']
    assert rc == 0 and r['status']['meta_waiting'] == 0 and r['status']['meta_sealed'] == len(PEOPLE) + 1


############################################################ without the key
def test_a_meta_write_without_the_key_is_refused(story):
    assert story['write_refused'].startswith('REFUSED ') and 'holder of the repository key' in story['write_refused']
    assert b'forged' not in story['meta3_bytes']


def test_a_meta_read_without_the_key_gives_the_clear_part(story):
    assert story['read_no_key'].startswith('READ ')
    assert set(json.loads(story['read_no_key'][5:])) <= CLEAR


def test_update_and_add_without_the_key_change_nothing(story):
    # locked = hidden: the artifact is not found, the repository is out of the scope of the call
    assert story['update_no_key'][0] == 16 and 'not found' in story['update_no_key'][1]
    assert story['add_no_key'][0] != 0 and 'out of the scope' in story['add_no_key'][1]
    assert not story['p10']


############################################################ unprotect
def test_unprotect_writes_the_whole_metas_back(story):
    rc, r = story['unprotect']
    assert rc == 0 and story['sealed_left'] == []

    # the metas nobody changed are the bytes they were; the updated one is whole, with its note
    for alias in ('p1', 'p3', 'p4'):
        assert story['bytes_after'][alias] == story['bytes_before'][alias]
    assert story['after']['p2']['note'] == NOTE and story['after']['p2']['name'] == PEOPLE['p2'][0]
    assert story['after']['p9']['name'] == NEW_NAME


def test_after_unprotect_the_index_has_the_metas_again(story):
    assert story['hits_after'] == len(WORDS)
    assert story['found_after'] == sorted(list(PEOPLE) + ['p9'])
