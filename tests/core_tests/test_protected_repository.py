"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

A protected repository through its commands (cmeta/protected.py, the category protection): `cx protection protect`
seals every file of its artifacts into `<file>.fpk` with the repository's own key, writes the block `protected:` of
`_cmr.yaml` and the key file `_cmr.protected.fpk` (sealed FOR its readers); `status` counts what is there; `readers`
adds and takes off who may open it; `unprotect` writes every file back, byte for byte.

Locked is hidden: a call that holds no key finds, lists and loads nothing of a protected repository - a plain
repository beside it answers as before. On a machine that owns a key kept without a passphrase, a command line run
with CMETA_PROTECTION_AUTO=yes opens the repository by itself and reads what was there before the sealing.

Throwaway keys and made-up names only. The whole story runs once, in a cMeta home of its own under pytest's
temporary folder (the home in use is never read or written); each test looks at one thing it left.

    python -m pytest test_protected_repository.py -q -p no:cacheprovider
"""

import base64
import hashlib
import json
import os
import pathlib
import subprocess
import sys

import pytest
import yaml

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
ADDED = ('_cmr.yaml', '_cmr.protected.fpk', '_cmr.sealed.fpk')        # what protection itself writes at the top

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# a file of a protected repository as the engine gives it to this process: with the machine's own keys, or with none
READ = '''
import base64, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm) if sys.argv[2] == 'key' else {})
sys.stdout.write(base64.b64encode(pr.read_bytes(sys.argv[1])).decode('ascii'))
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

    def opened(self, path, key = True):
        """The bytes of a file as the engine reads it for a holder of the machine's key (or for nobody), else None."""
        rc, out = self.run(['-c', READ, str(path), 'key' if key else 'none'])
        return base64.b64decode(out.strip().splitlines()[-1]) if rc == 0 and out.strip() else None


def write(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))


def tree(root):
    """{place: sha256} of every file of a repository but the ones protection itself writes at its top."""
    out = {}
    for p in sorted(pathlib.Path(root).rglob('*')):
        place = p.relative_to(root).as_posix()
        if p.is_file() and place not in ADDED:
            out[place] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each step answered and left on the disk."""
    box = tmp_path_factory.mktemp('protected-repository')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    open_repo, shelf = box / 'r-open', box / 'r-shelf'
    write(open_repo / '_cmr.yaml', 'artifact: r-open,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(shelf / '_cmr.yaml', 'artifact: r-shelf,1b2c3d4e5f607182\ncategory: %s\nname: a made-up shelf\n' % REPO_CATEGORY)
    write(open_repo / 'category' / 'demo.note' / '_cmeta.yaml',
          "artifact: demo.note,2c3d4e5f60718293\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % CATEGORY_CATEGORY)
    write(open_repo / 'category' / 'demo.note' / 'api' / 'v1.py', CATEGORY_CODE)
    for repo in (open_repo, shelf):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0

    for where, alias, name in (('r-shelf', 'alpha', 'Alpha note'), ('r-shelf', 'beta', 'Beta note'), ('r-open', 'gamma', 'Gamma note')):
        rc, out = home.cx('demo.note', 'add', '%s:%s' % (where, alias), '--meta.name=%s (made up)' % name, '--tags=note,demo', '-q')
        assert rc == 0, out
    alpha = shelf / 'demo.note' / 'alpha'
    write(alpha / '_desc.yaml', 'text: a made-up description of alpha\n')
    write(alpha / 'notes' / 'readme.md', '# Alpha\n\nA made-up page.\n')
    write(alpha / 'data.bin', bytes(range(256)) * 8)
    write(shelf / 'demo.note' / 'beta' / '_desc.yaml', 'text: a made-up description of beta\n')

    for key in ('t-machine', 't-reader'):
        rc, out = home.cx('protection.key', 'person', key, '--no_passphrase', '--who=a made-up machine', '-q')
        assert rc == 0, out[-300:]

    s = {'home': home, 'shelf': shelf, 'alpha': alpha}
    s['before'] = tree(shelf)
    s['bytes_before'] = {place: (shelf / place).read_bytes() for place in s['before']}
    s['cmr_before'] = yaml.safe_load((shelf / '_cmr.yaml').read_text(encoding = 'utf-8'))
    s['found_before'] = home.found('demo.note')

    s['nobody'] = home.cx('protection', 'protect', 'r-shelf', '--for=nobody-here')
    s['protect'] = home.answer('protection', 'protect', 'r-shelf', '--for=t-machine')
    s['sealed'] = tree(shelf)
    s['cmr_protected'] = yaml.safe_load((shelf / '_cmr.yaml').read_text(encoding = 'utf-8'))
    s['key_file'] = (shelf / '_cmr.protected.fpk').is_file()
    s['status'] = home.answer('protection', 'status', 'r-shelf')
    s['status_key'] = home.answer('protection', 'status', 'r-shelf', '--unattended')

    s['locked_found'] = home.found('demo.note')
    s['locked_load'] = home.answer('demo.note', 'load', 'alpha')
    s['locked_bytes'] = home.opened(alpha / '_desc.yaml', key = False)
    s['open_found'] = home.found('demo.note', auto = True)
    s['open_load'] = home.answer('demo.note', 'load', 'alpha', auto = True)
    s['open_bytes'] = {place: home.opened(shelf / place) for place in s['before']}

    s['again'] = home.answer('protection', 'protect', 'r-shelf', '--unattended')
    s['named_again'] = home.cx('protection', 'protect', 'r-shelf', '--for=t-reader')
    s['sealed_only_later'] = home.cx('protection', 'protect', 'r-shelf', '--unattended', '--sealed_only')

    # a sealed file copied to another place of the repository
    moved = shelf / 'demo.note' / 'beta' / 'copied.yaml.fpk'
    moved.write_bytes((alpha / '_desc.yaml.fpk').read_bytes())
    s['moved_bytes'] = home.opened(shelf / 'demo.note' / 'beta' / 'copied.yaml')
    s['moved_status'] = home.answer('protection', 'status', 'r-shelf', '--unattended')
    moved.unlink()

    s['readers'] = home.answer('protection', 'readers', 'r-shelf')
    s['reader_added'] = home.answer('protection', 'readers', 'r-shelf', '--add=t-reader', '--unattended')
    s['cmr_two'] = yaml.safe_load((shelf / '_cmr.yaml').read_text(encoding = 'utf-8'))
    s['reader_removed'] = home.answer('protection', 'readers', 'r-shelf', '--remove=t-reader', '--unattended')
    s['last_reader'] = home.cx('protection', 'readers', 'r-shelf', '--remove=t-machine', '--unattended')
    s['open_after_readers'] = home.found('demo.note', auto = True)

    s['unprotect'] = home.answer('protection', 'unprotect', 'r-shelf', '--unattended')
    s['after'] = tree(shelf)
    s['cmr_after'] = yaml.safe_load((shelf / '_cmr.yaml').read_text(encoding = 'utf-8'))
    s['key_file_after'] = (shelf / '_cmr.protected.fpk').is_file()
    s['found_after'] = home.found('demo.note')

    s['protect_again'] = home.cx('protection', 'protect', 'r-shelf', '--unattended')
    s['sealed_again'] = tree(shelf)
    s['locked_found_again'] = home.found('demo.note')
    s['open_found_again'] = home.found('demo.note', auto = True)

    # the same repository put in place under ANOTHER repository key, sealed for the same reader
    assert home.cx('protection', 'unprotect', 'r-shelf', '--unattended')[0] == 0
    (shelf / '_cmr.protected.fpk').unlink()
    s['other_key'] = home.cx('protection', 'protect', 'r-shelf', '--for=t-machine')
    s['other_key_open'] = home.cx('demo.note', 'find', '-j', auto = True)
    return s


############################################################ protect
def test_before_the_sealing_everything_is_found(story):
    assert story['found_before'] == ['alpha', 'beta', 'gamma']


def test_a_key_nobody_has_here_is_said(story):
    rc, out = story['nobody']
    assert rc != 0 and 'nobody-here' in out and 'Traceback' not in out


def test_protect_seals_every_file_of_the_artifacts(story):
    rc, r = story['protect']
    assert rc == 0 and r['return'] == 0 and r['first'] is True

    # two artifacts: four data files and the two whole metas, each sealed beside its clear part
    assert r['sealed_now'] == 6 and r['status']['sealed'] == 6 and r['status']['meta_sealed'] == 2
    assert r['status']['waiting'] == 0 and r['status']['not_opening'] == 0

    places = set(story['sealed'])
    for place in story['before']:
        if place.endswith('/_cmeta.json'):
            assert place in places and place.replace('_cmeta.json', '_cmeta.sealed.fpk') in places
        else:
            assert place not in places and place + '.fpk' in places


def test_a_sealed_file_does_not_hold_its_content(story):
    sealed = (story['alpha'] / '_desc.yaml.fpk').read_bytes()
    assert b'made-up description' not in sealed
    assert bytes(range(256)) not in (story['alpha'] / 'data.bin.fpk').read_bytes()


def test_the_block_of_cmr_yaml_names_the_readers(story):
    block = story['cmr_protected']['protected']
    assert block['key_file'] == '_cmr.protected.fpk' and story['key_file']
    assert [r['key'].split(',')[0] for r in block['for']] == ['t-machine']
    assert all(r['kind'] == 'person' and r['public_fingerprint'] for r in block['for'])

    # what the repository said of itself before is still there
    assert {k: v for k, v in story['cmr_protected'].items() if k != 'protected'} == story['cmr_before']


def test_status_counts_without_a_key_and_with_one(story):
    for rc, r in (story['status'], story['status_key']):
        assert rc == 0 and r['protected'] is True and r['sealed_only'] is False
        assert [x['key'].split(',')[0] for x in r['readers']] == ['t-machine']
        assert r['status']['sealed'] == 6 and r['status']['waiting'] == 0 and r['status']['clear_beside_sealed'] == 0

    assert story['status_key'][1]['status']['not_opening'] == 0


############################################################ locked is hidden
def test_locked_nothing_of_it_is_found(story):
    assert story['locked_found'] == ['gamma']


def test_locked_a_load_says_not_found(story):
    rc, r = story['locked_load']
    assert rc == 16 and r['return'] == 16 and 'not found' in r['error']


def test_locked_a_sealed_file_is_not_read(story):
    assert story['locked_bytes'] is None


def test_with_the_machine_key_everything_is_found(story):
    assert story['open_found'] == ['alpha', 'beta', 'gamma']


def test_with_the_machine_key_a_load_gives_the_meta_it_had(story):
    rc, r = story['open_load']
    before = json.loads(story['bytes_before']['demo.note/alpha/_cmeta.json'].decode('utf-8'))
    assert rc == 0 and r['cmeta'] == before and before['name'] == 'Alpha note (made up)'


def test_with_the_machine_key_every_file_reads_as_before(story):
    assert story['open_bytes'] == story['bytes_before']


############################################################ again, and the readers
def test_protect_twice_does_nothing(story):
    rc, r = story['again']
    assert rc == 0 and r['first'] is False and r['sealed_now'] == 0 and r['status']['sealed'] == 6


def test_for_is_said_the_first_time_only(story):
    rc, out = story['named_again']
    assert rc != 0 and 'protected already' in out and 'readers' in out


def test_sealed_only_is_said_the_first_time_only(story):
    rc, out = story['sealed_only_later']
    assert rc != 0 and 'the first time only' in out


def test_a_sealed_file_is_bound_to_its_place(story):
    # the same sealed bytes at another place of the repository do not open, and status with the key says so
    assert story['moved_bytes'] is None
    assert story['moved_status'][1]['status']['not_opening'] == 1


def test_readers_are_listed_added_and_taken_off(story):
    rc, r = story['readers']
    assert rc == 0 and [x['key'].split(',')[0] for x in r['readers']] == ['t-machine']

    rc, r = story['reader_added']
    assert rc == 0 and sorted(x['key'].split(',')[0] for x in r['readers']) == ['t-machine', 't-reader']
    assert sorted(x['key'].split(',')[0] for x in story['cmr_two']['protected']['for']) == ['t-machine', 't-reader']

    rc, r = story['reader_removed']
    assert rc == 0 and [x['key'].split(',')[0] for x in r['readers']] == ['t-machine']


def test_the_last_reader_stays(story):
    rc, out = story['last_reader']
    assert rc != 0 and 'one reader at least stays' in out
    assert story['open_after_readers'] == ['alpha', 'beta', 'gamma']


############################################################ unprotect, and protect again
def test_unprotect_writes_every_file_back_byte_for_byte(story):
    rc, r = story['unprotect']
    assert rc == 0 and r['unsealed'] == 6
    # (what `protect` wrote for git stays - the file that says a sealed file is bytes -, and no other file)
    after = dict(story['after'])
    assert after.pop('.gitattributes', None) is not None
    assert after == story['before']


def test_unprotect_takes_the_block_out_and_leaves_the_key_file(story):
    assert story['cmr_after'] == story['cmr_before']
    assert story['key_file_after']


def test_after_unprotect_everything_is_found_with_no_key(story):
    assert story['found_after'] == ['alpha', 'beta', 'gamma']


def test_protect_again_after_unprotect_takes_the_key_it_had(story):
    rc, out = story['protect_again']
    assert rc == 0 and 'protected again with the key it had' in out, out[-400:]
    assert set(story['sealed_again']) == set(story['sealed'])
    assert story['locked_found_again'] == ['gamma'] and story['open_found_again'] == ['alpha', 'beta', 'gamma']


############################################################ the key a machine kept
def test_another_repository_key_is_refused_by_the_machine_that_kept_the_first(story):
    # a machine keeps a hash of the first key that opened a repository (the config artifact protection-pins of its
    # home, never the key): the repository under another key stays locked there and one line says why
    rc, out = story['other_key']
    assert rc == 0, out[-400:]

    rc, out = story['other_key_open']
    assert rc == 0 and 'is not the one this machine kept' in out and 'stays locked' in out
    tail = out.rsplit('-' * 60 + '\n', 1)[-1]
    assert [a['cmeta_ref_parts']['artifact_alias'] for a in json.loads(tail[tail.index('{'):])['artifacts']] == ['gamma']
