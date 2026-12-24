"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

An artifact of a protected repository renamed, moved or copied. A sealed file is bound to its place and sealed with
its repository's key, so a folder that simply went elsewhere would hold files that open no more. The rule, as
cmeta/protected.py keeps it (move_refused, moved):

- inside its repository (a rename, a copy), with the key: the sealed files are sealed again for the new place; a
  sealed-only repository's list follows;
- into another protected repository, with both keys: sealed again with that repository's key;
- into a repository that is not protected: refused before anything is touched (the files would be written in clear);
- without the key the artifact is not found at all;
- a clear artifact moved into a protected repository waits there, as any clear file does.

Throwaway keys and made-up names only. The story runs once, in a cMeta home of its own under pytest's temporary
folder; every step is a process of its own.

    python -m pytest test_protected_move.py -q -p no:cacheprovider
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
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'
WORD = 'price-7f3a-made-up'                       # a value of the sealed metas alone

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# what a call with the machine's own keys reads of an artifact folder: its _desc and its whole meta
PROBE = '''
import json, os, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm)
pr.set_keys(keys)
folder = sys.argv[1]
out = {}
try:
    out['desc'] = pr.read_text(os.path.join(folder, '_desc.yaml'))
except Exception as e:
    out['desc'] = 'NOT READ ' + type(e).__name__
row = pr.row_of(folder)
try:
    m = pr._full_meta(row, keys.get(row['uid']), folder) if row is not None else None
    out['meta'] = {k: m.get(k) for k in ('artifact', 'price')} if isinstance(m, dict) else None
except Exception as e:
    out['meta'] = 'NOT READ ' + type(e).__name__
print('ANSWER ' + json.dumps(out))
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

    def run(self, words, auto = False):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(auto), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, auto = False):
        return self.run(['-m', 'cmeta'] + list(args), auto)

    def answer(self, *args, auto = False):
        rc, out = self.cx(*(list(args) + ['-j']), auto = auto)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):])
        except ValueError:
            return rc, {}

    def found(self, *args, auto = False):
        rc, r = self.answer('demo.gpu', 'find', *args, auto = auto)
        return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts') or [])

    def status(self, repo):
        rc, r = self.answer('protection', 'status', repo, '--unattended')
        return {k: (len(v) if isinstance(v, list) else v) for k, v in (r.get('status') or {}).items() if k != 'list'}

    def reads(self, folder):
        rc, out = self.run(['-c', PROBE, str(folder)])
        assert 'ANSWER ' in out, out[-800:]
        return json.loads(out.rsplit('ANSWER ', 1)[1].splitlines()[0])

    def hits(self, word):
        """In how many files of the home but its repositories (its indexes) the word is."""
        n = 0
        for root, dirs, files in os.walk(self.path):
            dirs[:] = [d for d in dirs if d != 'repos']
            for f in files:
                try:
                    n += word.encode('utf-8') in pathlib.Path(root, f).read_bytes()
                except OSError:
                    pass
        return n


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def names(folder):
    folder = pathlib.Path(folder)
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else None


CLEAN = ('waiting', 'clear_beside_sealed', 'not_opening', 'meta_waiting')
VOUCHED = CLEAN + ('not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed')


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('protected-move')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-open': '2c3d4e5f60718293', 'r-team': '1b2c3d4e5f607182',
             'r-other': '3d4e5f6071829304', 'r-strict': '4e5f607182930415'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (GPU, CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0

    made = {'r-team': ('t-rename', 't-copy', 't-out', 't-across', 't-locked'), 'r-open': ('o-in',), 'r-other': ('x-there',),
            'r-strict': ('s-rename', 's-copy', 's-stay')}
    for repo, aliases in made.items():
        for a in aliases:
            rc, out = home.cx('demo.gpu', 'add', '%s:%s' % (repo, a), '--meta.price=%s %s' % (WORD, a), '--tags=demo', '-q')
            assert rc == 0, out
            write(box / repo / 'demo.gpu' / a / '_desc.yaml', 'note: the text of %s\n' % a)
            write(box / repo / 'demo.gpu' / a / 'ck' / '20200101' / 'facts.yaml', 'fact: a record of %s\n' % a)
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    for repo, more in (('r-team', []), ('r-other', []), ('r-strict', ['--sealed_only'])):
        rc, out = home.cx('protection', 'protect', repo, '--for=t-machine', '-q', *more)
        assert rc == 0, out[-300:]
    assert home.cx('--reindex', '-q')[0] == 0

    gpu = lambda repo, alias: box / repo / 'demo.gpu' / alias
    s = {'home': home, 'box': box, 'hits_before': home.hits(WORD)}

    # without the key the artifact is not there at all
    s['no_key'] = home.cx('demo.gpu', 'move', 'r-team:t-locked', 'r-team:t-unlocked', '-q')
    s['no_key_names'] = names(gpu('r-team', 't-locked'))

    # a rename inside the repository
    s['rename'] = home.cx('demo.gpu', 'move', 'r-team:t-rename', 'r-team:t-renamed', '-q', auto = True)
    s['rename_names'] = names(gpu('r-team', 't-renamed'))
    s['rename_ck'] = names(gpu('r-team', 't-renamed') / 'ck' / '20200101')
    s['rename_reads'] = home.reads(gpu('r-team', 't-renamed'))
    s['rename_old'] = names(gpu('r-team', 't-rename'))
    s['rename_found'] = home.found('r-team:*', auto = True)

    # a copy inside the repository (it gets a UID of its own)
    s['copy'] = home.cx('demo.gpu', 'copy', 'r-team:t-copy', 'r-team:t-copied', '-q', auto = True)
    s['copy_reads'] = home.reads(gpu('r-team', 't-copied'))
    s['copy_source_reads'] = home.reads(gpu('r-team', 't-copy'))

    # out of protection: refused, nothing touched
    before = names(gpu('r-team', 't-out'))
    s['out'] = home.cx('demo.gpu', 'move', 'r-team:t-out', 'r-open:', '-q', auto = True)
    s['out_untouched'] = names(gpu('r-team', 't-out')) == before and names(gpu('r-open', 't-out')) is None
    s['out_copy'] = home.cx('demo.gpu', 'copy', 'r-team:t-out', 'r-open:t-out-copy', '-q', auto = True)
    s['out_copy_untouched'] = names(gpu('r-open', 't-out-copy')) is None

    # into another protected repository, both keys held
    s['across'] = home.cx('demo.gpu', 'move', 'r-team:t-across', 'r-other:', '-q', auto = True)
    s['across_reads'] = home.reads(gpu('r-other', 't-across'))
    s['across_left'] = names(gpu('r-team', 't-across'))

    # a clear artifact moved in: it waits
    s['in'] = home.cx('demo.gpu', 'move', 'r-open:o-in', 'r-team:', '-q', auto = True)
    s['in_names'] = names(gpu('r-team', 'o-in'))
    s['status_team_waiting'] = home.status('r-team')
    rc, out = home.cx('protection', 'protect', 'r-team', '--unattended', '-q')
    assert rc == 0, out[-300:]
    s['status_team'] = home.status('r-team')
    s['status_other'] = home.status('r-other')
    s['hits_after'] = home.hits(WORD)

    # a sealed-only repository: its list follows
    s['strict_rename'] = home.cx('demo.gpu', 'move', 'r-strict:s-rename', 'r-strict:s-renamed', '-q', auto = True)
    s['strict_rename_reads'] = home.reads(gpu('r-strict', 's-renamed'))
    s['status_strict_renamed'] = home.status('r-strict')
    s['strict_copy'] = home.cx('demo.gpu', 'copy', 'r-strict:s-copy', 'r-strict:s-copied', '-q', auto = True)
    s['strict_copy_reads'] = home.reads(gpu('r-strict', 's-copied'))
    s['strict_copy_source_reads'] = home.reads(gpu('r-strict', 's-copy'))
    s['status_strict'] = home.status('r-strict')
    s['strict_found'] = home.found('r-strict:*', auto = True)
    s['strict_found_locked'] = home.found('r-strict:*')
    return s


def test_without_the_key_the_artifact_is_not_found(story):
    rc, out = story['no_key']
    assert rc != 0 and 'not found' in out
    assert story['no_key_names'] == ['_cmeta.json', '_cmeta.sealed.fpk', '_desc.yaml.fpk', 'ck']


def test_a_rename_seals_the_files_again_for_the_new_place(story):
    rc, out = story['rename']
    assert rc == 0, out[-400:]
    assert story['rename_old'] is None
    assert story['rename_names'] == ['_cmeta.json', '_cmeta.sealed.fpk', '_desc.yaml.fpk', 'ck']
    assert story['rename_ck'] == ['facts.yaml.fpk']
    assert story['rename_reads']['desc'] == 'note: the text of t-rename\n'
    assert story['rename_reads']['meta']['price'] == WORD + ' t-rename'
    assert 't-renamed' in story['rename_found'] and 't-rename' not in story['rename_found']


def test_a_copy_opens_at_its_place_with_a_uid_of_its_own(story):
    rc, out = story['copy']
    assert rc == 0, out[-400:]
    copy, source = story['copy_reads'], story['copy_source_reads']
    assert copy['desc'] == source['desc'] == 'note: the text of t-copy\n'
    assert copy['meta']['price'] == source['meta']['price'] == WORD + ' t-copy'
    assert copy['meta']['artifact'] != source['meta']['artifact']


def test_out_of_protection_is_refused_and_nothing_is_touched(story):
    for step, untouched in (('out', 'out_untouched'), ('out_copy', 'out_copy_untouched')):
        rc, out = story[step]
        assert rc != 0 and 'not protected' in out and 'refused' in out, out[-400:]
        assert story[untouched]


def test_into_another_protected_repository_with_both_keys(story):
    rc, out = story['across']
    assert rc == 0, out[-400:]
    assert story['across_left'] is None
    assert story['across_reads']['desc'] == 'note: the text of t-across\n'
    assert story['across_reads']['meta']['price'] == WORD + ' t-across'
    assert all(story['status_other'][w] == 0 for w in CLEAN), story['status_other']


def test_a_clear_artifact_moved_in_waits_and_is_sealed_by_protect(story):
    rc, out = story['in']
    assert rc == 0, out[-400:]
    assert story['in_names'] == ['_cmeta.json', '_desc.yaml', 'ck']
    assert story['status_team_waiting']['waiting'] == 2 and story['status_team_waiting']['meta_waiting'] == 1
    assert all(story['status_team'][w] == 0 for w in CLEAN), story['status_team']


def test_nothing_of_the_sealed_metas_reaches_the_indexes(story):
    # before: the index holds the word once, for the one artifact that was still in a repository that is not protected;
    # after the renames, the copies and the moves - and that artifact sealed too - it holds it nowhere
    assert story['hits_before'] == 1 and story['hits_after'] == 0


def test_a_sealed_only_repository_follows_a_rename(story):
    rc, out = story['strict_rename']
    assert rc == 0, out[-400:]
    assert story['strict_rename_reads']['desc'] == 'note: the text of s-rename\n'
    assert story['strict_rename_reads']['meta']['price'] == WORD + ' s-rename'
    assert all(story['status_strict_renamed'][w] == 0 for w in VOUCHED), story['status_strict_renamed']


def test_a_sealed_only_repository_follows_a_copy(story):
    rc, out = story['strict_copy']
    assert rc == 0, out[-400:]
    copy, source = story['strict_copy_reads'], story['strict_copy_source_reads']
    assert copy['desc'] == source['desc'] == 'note: the text of s-copy\n'
    assert copy['meta']['artifact'] != source['meta']['artifact']
    assert all(story['status_strict'][w] == 0 for w in VOUCHED), story['status_strict']
    assert story['strict_found'] == ['s-copied', 's-copy', 's-renamed', 's-stay']
    assert story['strict_found_locked'] == []
