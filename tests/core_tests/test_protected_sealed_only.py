"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

A sealed-only repository (`cx protection protect <repository> --for=<key> --sealed_only`, the block
`protected: {sealed_only: yes}` of `_cmr.yaml`): a repository that is the ground truth of something, where who can
WRITE matters more than who can read. Somebody who can write into its folder but holds no key changes nothing that is
read. The rule, as cmeta/protected.py keeps it:

- no clear file of an artifact is ever read: a clear file beside a sealed one is passed over, a clear file alone waits;
- a sealed file counts only when the repository's sealed list (`_cmr.sealed.fpk`, sealed with the repository key, so
  written by a holder alone) names its place with the hash of its sealed bytes: an older sealed file put back is
  refused;
- an artifact counts only when the list vouches for its `_cmeta`: an artifact written in clear is not found, an
  artifact whose `_cmeta` was changed in clear is hidden;
- a write through the engine with the key is sealed in memory and named in the list, with no clear copy; without the
  key it is refused;
- clear files written by a program that does not seal (an import) are sealed only when a holder says `--take_clear`,
  after a look at `status`.

Throwaway keys and made-up names only. The whole story runs once, in a cMeta home of its own under pytest's
temporary folder (the home in use is never read or written); each test looks at one thing it left.

    python -m pytest test_protected_sealed_only.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest
import yaml

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
PEOPLE = {'p1': 'Ada Exemplar', 'p2': 'Ben Sampleton', 'p3': 'Cy Madeupson', 'p4': 'Di Placeholder'}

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

    def status(self, repository):
        return self.answer('protection', 'status', repository, '--unattended')[1].get('status') or {}


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each step answered and left on the disk."""
    box = tmp_path_factory.mktemp('protected-sealed-only')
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

    people = team / 'demo.person'
    for alias, name in PEOPLE.items():
        rc, out = home.cx('demo.person', 'add', 'r-team:' + alias, '--meta.name=' + name, '--tags=member,demo', '-q')
        assert rc == 0, out
        write(people / alias / '_desc.yaml', 'about: a made-up person called %s\n' % name)
    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]

    s = {'home': home, 'team': team}
    s['protect'] = home.answer('protection', 'protect', 'r-team', '--for=t-machine', '--sealed_only')
    s['cmr'] = yaml.safe_load((team / '_cmr.yaml').read_text(encoding = 'utf-8'))
    s['list_file'] = (team / '_cmr.sealed.fpk').is_file()
    s['status_fresh'] = home.answer('protection', 'status', 'r-team', '--unattended')
    s['locked'] = home.found('demo.person')
    s['open'] = home.found('demo.person', auto = True)

    # a holder of the key writes a file through the engine
    desc4 = people / 'p4' / '_desc.yaml'
    s['holder_write'] = home.probe(desc4, True, 'write', 'about: written by a holder\n')
    s['holder_files'] = sorted(p.name for p in (people / 'p4').iterdir())
    s['holder_read'] = home.probe(desc4, True, 'read')
    s['status_holder'] = home.status('r-team')

    # somebody with no key writes: through the engine it is refused
    s['write_no_key'] = home.probe(people / 'p2' / '_desc.yaml', False, 'write', 'about: forged\n')
    s['write_new_no_key'] = home.probe(people / 'p2' / 'new-file.yaml', False, 'write', 'about: forged\n')
    s['p2_files'] = sorted(p.name for p in (people / 'p2').iterdir())

    # ... and straight into the folder: a clear file beside a sealed one, a whole artifact in clear, a meta changed
    write(people / 'p1' / '_desc.yaml', 'about: FORGED\n')
    s['beside_read'] = home.probe(people / 'p1' / '_desc.yaml', True, 'read')

    write(people / 'p-forged' / '_cmeta.json', json.dumps({'artifact': 'aaaabbbbccccdddd', 'category': 'demo.person,3d4e5f6071829304',
                                                           'tags': ['member', 'demo'], 'name': 'Forged Person'}))
    meta3 = people / 'p3' / '_cmeta.json'
    meta3_bytes = meta3.read_bytes()
    changed = json.loads(meta3_bytes.decode('utf-8'))
    changed['tags'] = ['member', 'demo', 'boss']
    write(meta3, json.dumps(changed, indent = 2))
    assert home.cx('--reindex', '-q')[0] == 0
    s['forged_open'] = home.found('demo.person', auto = True)
    s['forged_boss'] = home.found('demo.person', '--tags=boss', auto = True)
    s['forged_locked'] = home.found('demo.person')
    s['status_forged'] = home.status('r-team')

    # an import writes a dated record in clear; the forged files are removed by the holder after the look at status
    record = people / 'p2' / 'ck' / '20200101-import' / 'note.yaml'
    write(record, 'note: a made-up record written in clear\n')
    s['protect_refuses'] = home.cx('protection', 'protect', 'r-team', '--unattended')
    s['record_still_clear'] = record.is_file() and not pathlib.Path(str(record) + '.fpk').exists()

    (people / 'p1' / '_desc.yaml').unlink()
    shutil.rmtree(people / 'p-forged')
    meta3.write_bytes(meta3_bytes)
    s['take_clear'] = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    s['record_files'] = sorted(p.name for p in record.parent.iterdir())
    s['record_read'] = home.probe(record, True, 'read')
    s['status_taken'] = home.status('r-team')
    s['open_taken'] = home.found('demo.person', auto = True)

    # an older sealed file put back in the place of a newer one
    sealed4 = pathlib.Path(str(desc4) + '.fpk')
    older = sealed4.read_bytes()
    s['newer_write'] = home.probe(desc4, True, 'write', 'about: a newer text\n')
    newer = sealed4.read_bytes()
    sealed4.write_bytes(older)
    s['older_read'] = home.probe(desc4, True, 'read')
    s['status_older'] = home.status('r-team')

    # protect says it; unprotect refuses and writes nothing back
    s['protect_older'] = home.cx('protection', 'protect', 'r-team', '--unattended')
    before = sorted(str(p.relative_to(team)) for p in team.rglob('*') if p.is_file() and '.git' not in p.parts)
    s['unprotect_older'] = home.cx('protection', 'unprotect', 'r-team', '--unattended')
    s['desc4_after'] = desc4.read_text(encoding = 'utf-8') if desc4.is_file() else None
    s['files_same_after_refusal'] = before == sorted(str(p.relative_to(team)) for p in team.rglob('*')
                                                      if p.is_file() and '.git' not in p.parts)
    s['cmr_after_refusal'] = yaml.safe_load((team / '_cmr.yaml').read_text(encoding = 'utf-8'))

    # a clear file that waits stops it too (it was never read: it does not become the repository's content)
    planted = people / 'p2' / 'planted.yaml'
    sealed4.write_bytes(newer)
    write(planted, 'about: planted in clear\n')
    s['unprotect_waiting'] = home.cx('protection', 'unprotect', 'r-team', '--unattended')
    s['sealed4_still_there'] = sealed4.is_file() and not desc4.exists()
    planted.unlink()

    # the repository as its list says it: written back whole
    s['unprotect_right'] = home.cx('protection', 'unprotect', 'r-team', '--unattended')
    s['desc4_right'] = desc4.read_text(encoding = 'utf-8') if desc4.is_file() else None
    s['sealed_left'] = sorted(p.name for p in people.rglob('*.fpk'))
    s['cmr_right'] = yaml.safe_load((team / '_cmr.yaml').read_text(encoding = 'utf-8'))
    s['found_right'] = home.found('demo.person')
    return s


############################################################ the repository
def test_the_block_says_sealed_only_and_the_sealed_list_is_there(story):
    rc, r = story['protect']
    assert rc == 0 and r['first'] is True and r['status']['sealed'] == 2 * len(PEOPLE)
    assert story['cmr']['protected']['sealed_only'] is True and story['list_file']


def test_status_with_the_key_checks_the_sealed_list(story):
    rc, r = story['status_fresh']
    assert rc == 0 and r['sealed_only'] is True

    st = r['status']
    assert st['sealed_only'] is True and st['sealed'] == 2 * len(PEOPLE)
    for word in ('waiting', 'clear_beside_sealed', 'not_opening', 'not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed'):
        assert st[word] == 0, word


def test_locked_is_hidden_and_the_key_opens_it(story):
    assert story['locked'] == [] and story['open'] == sorted(PEOPLE)


############################################################ writes
def test_a_holder_writes_sealed_with_no_clear_copy(story):
    assert story['holder_write'] == 'WRITTEN'
    assert story['holder_files'] == ['_cmeta.json', '_cmeta.sealed.fpk', '_desc.yaml.fpk']
    assert story['holder_read'] == 'READ about: written by a holder\n'

    # the sealed list names what was written
    assert story['status_holder']['not_listed'] == 0 and story['status_holder']['other_bytes'] == 0


def test_a_write_without_the_key_is_refused(story):
    for said in (story['write_no_key'], story['write_new_no_key']):
        assert said.startswith('REFUSED ') and 'holder of its key alone' in said
    assert story['p2_files'] == ['_cmeta.json', '_cmeta.sealed.fpk', '_desc.yaml.fpk']


############################################################ clear files put into the folder
def test_a_clear_file_beside_a_sealed_one_is_passed_over(story):
    assert story['beside_read'] == 'READ about: a made-up person called %s\n' % PEOPLE['p1']
    assert story['status_forged']['clear_beside_sealed'] == 1


def test_an_artifact_written_in_clear_is_not_found(story):
    assert 'p-forged' not in story['forged_open'] and story['forged_locked'] == []
    assert story['status_forged']['meta_not_vouched'] == 1


def test_an_artifact_whose_meta_was_changed_in_clear_is_hidden(story):
    assert story['forged_open'] == ['p1', 'p2', 'p4']
    assert story['forged_boss'] == []
    assert story['status_forged']['meta_changed'] == 1


def test_clear_files_are_not_sealed_by_themselves(story):
    rc, out = story['protect_refuses']
    assert rc != 0 and 'take_clear' in out and 'Traceback' not in out
    assert story['record_still_clear']


def test_take_clear_seals_what_the_holder_looked_at(story):
    rc, r = story['take_clear']
    assert rc == 0 and r['sealed_now'] == 1
    assert story['record_files'] == ['note.yaml.fpk']
    assert story['record_read'] == 'READ note: a made-up record written in clear\n'

    st = story['status_taken']
    for word in ('waiting', 'clear_beside_sealed', 'not_listed', 'other_bytes', 'meta_not_vouched', 'meta_changed'):
        assert st[word] == 0, word
    assert story['open_taken'] == sorted(PEOPLE)


############################################################ an older sealed file put back
def test_an_older_sealed_file_put_back_is_refused(story):
    assert story['newer_write'] == 'WRITTEN'
    assert story['older_read'].startswith('REFUSED ') and 'sealed list' in story['older_read']
    assert story['status_older']['other_bytes'] == 1


def test_protect_says_what_the_sealed_list_does_not_vouch_for(story):
    rc, out = story['protect_older']
    assert rc == 0, out[-300:]
    assert 'cMeta warning: the sealed list does not vouch for all of it' in out and 'other_bytes: 1' in out


def test_unprotect_does_not_take_a_sealed_file_the_list_does_not_vouch_for(story):
    rc, out = story['unprotect_older']
    assert rc != 0 and 'other_bytes: 1' in out and 'nothing written back' in out, out[-300:]
    assert story['desc4_after'] is None
    assert story['files_same_after_refusal']
    assert (story['cmr_after_refusal'].get('protected') or {}).get('sealed_only') in (True, 'yes')


def test_unprotect_does_not_take_a_clear_file_that_waits(story):
    rc, out = story['unprotect_waiting']
    assert rc != 0 and 'waiting: 1' in out and 'nothing written back' in out, out[-300:]
    assert story['sealed4_still_there']


def test_unprotect_writes_back_whole_what_the_list_vouches_for(story):
    rc, out = story['unprotect_right']
    assert rc == 0, out[-300:]
    assert story['desc4_right'] == 'about: a newer text\n'
    assert story['sealed_left'] == []
    assert not story['cmr_right'].get('protected')
    assert len(story['found_right']) == len(PEOPLE)
