"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

A protected repository and a program that writes plain files (an import that was written before the repository was
protected, a hand with an editor). Such a program does not seal as it writes, so a holder of the key opens the
repository for it and closes it after:

    cx protection unprotect <repository>        everything back in clear, the key file stays
    ... the program does its work ...
    cx protection protect <repository>          protected again with the key it had, for the same readers

What must hold for that round trip:

- protected again, the repository is what is there then - changed files, new artifacts, without the ones that went -
  as at its first sealing: no word more is asked of the holder;
- a sealed-only repository is sealed-only again without being told so (its sealed list stayed; a repository never
  becomes less strict by itself), and its list is made again from what is there: nothing "gone", nothing "not listed";
- the serial of the sealed list goes on, so a process that was reading the repository goes on reading it;
- a repository that IS protected still refuses clear files that wait in it (sealed-only) until the holder says
  --take_clear - and a refused command changes nothing, `_cmr.yaml` included.

Throwaway keys and made-up names only. The story runs once, in a cMeta home of its own under pytest's temporary
folder; every step is a process of its own.

    python -m pytest test_protected_again_after_plain_writes.py -q -p no:cacheprovider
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
PEOPLE = {'p1': 'Ada Exemplar', 'p2': 'Ben Sampleton', 'p3': 'Cy Madeupson'}
BOOKS = {'b1': 'A made-up book', 'b2': 'Another made-up book'}

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# a file of a protected repository read through the engine by this process, with the machine's own keys or with none
PROBE = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm) if sys.argv[2] == 'key' else {})
try:
    sys.stdout.write('READ ' + pr.read_text(sys.argv[1]))
except PermissionError as e:
    sys.stdout.write('REFUSED ' + str(e))
except FileNotFoundError as e:
    sys.stdout.write('MISSING')
'''

# the serial of a sealed-only repository's sealed list, opened with the machine's own key
SERIAL = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm)
row = pr._row_at(sys.argv[1])
L = pr.sealed_list(row, keys.get(row['uid'])) or {}
sys.stdout.write('SERIAL %s FILES %d ARTIFACTS %d' % (L.get('serial'), len(L.get('files') or {}), len(L.get('artifacts') or {})))
'''

# one process that reads a sealed file, lives through the round trip (two commands, processes of their own) and
# reads the file again
LONG = '''
import subprocess, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm))
one = pr.read_text(sys.argv[1])
for words in (['protection', 'unprotect', sys.argv[2], '--unattended', '-q'], ['protection', 'protect', sys.argv[2], '--unattended', '-q']):
    p = subprocess.run([sys.executable, '-m', 'cmeta'] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT)
    if p.returncode != 0:
        sys.stdout.write('STEP FAILED ' + p.stdout.decode('utf-8', 'replace')[-300:])
        sys.exit(0)
pr.refresh()
try:
    two = pr.read_text(sys.argv[1])
    sys.stdout.write('SAME' if one == two else 'OTHER')
except Exception as e:
    sys.stdout.write('REFUSED %s: %s' % (type(e).__name__, e))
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

    def run(self, words, **kw):
        # the input is closed: a command that waited for a passphrase would end the test by its timeout
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(**kw), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, **kw):
        return self.run(['-m', 'cmeta'] + list(args), **kw)

    def answer(self, *args, **kw):
        """(exit code, the answer of a command as -j prints it, everything it printed)."""
        rc, out = self.cx(*(list(args) + ['-j']), **kw)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):]), out
        except ValueError:
            return rc, {}, out

    def found(self, category, *args, **kw):
        r = self.answer(category, 'find', *args, **kw)[1]
        return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts') or [])

    def probe(self, path, key):
        return self.run(['-c', PROBE, str(path), 'key' if key else 'none'])[1]

    def serial(self, root):
        out = self.run(['-c', SERIAL, str(root)])[1]
        words = out[out.index('SERIAL '):].split() if 'SERIAL ' in out else []
        return {'serial': int(words[1]), 'files': int(words[3]), 'artifacts': int(words[5])} if len(words) > 5 and words[1].isdigit() else {}

    def status(self, repository):
        return self.answer('protection', 'status', repository, '--unattended')[1].get('status') or {}


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def cmr(root):
    return yaml.safe_load((root / '_cmr.yaml').read_text(encoding = 'utf-8'))


def fpk(root):
    """The sealed files of the artifacts of a repository (the key file and the sealed list are not of them)."""
    return sorted(str(p.relative_to(root)).replace(os.sep, '/') for p in root.rglob('*.fpk') if not p.name.startswith('_cmr.'))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each step answered and left on the disk."""
    box = tmp_path_factory.mktemp('protected-again')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    defs, team, shelf = box / 'r-defs', box / 'r-team', box / 'r-shelf'
    write(defs / '_cmr.yaml', 'artifact: r-defs,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(team / '_cmr.yaml', 'artifact: r-team,1b2c3d4e5f607182\ncategory: %s\n' % REPO_CATEGORY)
    write(shelf / '_cmr.yaml', 'artifact: r-shelf,2c3d4e5f60718293\ncategory: %s\n' % REPO_CATEGORY)
    for name, uid in (('demo.person', '3d4e5f6071829304'), ('demo.book', '4e5f607182930415')):
        write(defs / 'category' / name / '_cmeta.yaml',
              "artifact: %s,%s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (name, uid, CATEGORY_CATEGORY))
        write(defs / 'category' / name / 'api' / 'v1.py', CATEGORY_CODE)
    for repo in (defs, team, shelf):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0

    people, books = team / 'demo.person', shelf / 'demo.book'
    for alias, name in PEOPLE.items():
        rc, out = home.cx('demo.person', 'add', 'r-team:' + alias, '--meta.name=' + name, '--tags=member,demo', '-q')
        assert rc == 0, out
        write(people / alias / '_desc.yaml', 'about: a made-up person called %s\n' % name)
    for alias, name in BOOKS.items():
        rc, out = home.cx('demo.book', 'add', 'r-shelf:' + alias, '--meta.title=' + name, '-q')
        assert rc == 0, out
        write(books / alias / 'text.md', '# %s\n' % name)
    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]

    s = {'home': home, 'team': team, 'shelf': shelf}
    assert home.cx('protection', 'protect', 'r-team', '--for=t-machine', '--sealed_only', '-q')[0] == 0
    assert home.cx('protection', 'protect', 'r-shelf', '--for=t-machine', '-q')[0] == 0
    s['list_first'] = home.serial(team)
    s['key_file_first'] = (team / '_cmr.protected.fpk').read_bytes()

    # one process reads a sealed file, lives through a round trip and reads it again
    s['long'] = home.run(['-c', LONG, str(people / 'p2' / '_desc.yaml'), 'r-team'])[1]
    s['list_after_long'] = home.serial(team)

    # the round trip of a program that writes plain files
    s['unprotect'] = home.answer('protection', 'unprotect', 'r-team', '--unattended')
    s['cmr_open'] = cmr(team)
    s['list_file_open'] = (team / '_cmr.sealed.fpk').is_file()
    s['fpk_open'] = fpk(team)
    s['found_open_no_key'] = home.found('demo.person')
    s['text_open'] = (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8')

    write(people / 'p1' / '_desc.yaml', 'about: a made-up person, written again by a program that does not seal\n')
    rc, out = home.cx('demo.person', 'add', 'r-team:p9', '--meta.name=Eve Newcomer', '--tags=member,demo', '-q')
    assert rc == 0, out
    write(people / 'p9' / '_desc.yaml', 'about: a made-up person who came with the program\n')
    shutil.rmtree(people / 'p3')

    s['protect_again'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['cmr_again'] = cmr(team)
    s['key_file_again'] = (team / '_cmr.protected.fpk').read_bytes()
    s['status_again'] = home.status('r-team')
    s['list_again'] = home.serial(team)
    s['clear_left'] = sorted(p.name for p in people.rglob('_desc.yaml'))
    s['locked'] = home.found('demo.person')
    s['open'] = home.found('demo.person', auto = True)
    s['read_key'] = home.probe(people / 'p1' / '_desc.yaml', True)
    s['read_none'] = home.probe(people / 'p1' / '_desc.yaml', False)
    s['twice'] = home.answer('protection', 'protect', 'r-team', '--unattended')

    # a clear file that waits in the repository while it IS protected: refused, and the refusal changes nothing
    write(people / 'p2' / 'notes.txt', 'written by a program that does not seal\n')
    before = (team / '_cmr.yaml').read_bytes()
    s['refused'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['cmr_same_after_refusal'] = (team / '_cmr.yaml').read_bytes() == before
    s['open_after_refusal'] = home.found('demo.person', auto = True)
    s['take_clear'] = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    s['status_taken'] = home.status('r-team')

    # a repository that is not sealed-only stays what it was
    s['shelf_unprotect'] = home.answer('protection', 'unprotect', 'r-shelf', '--unattended')
    write(books / 'b1' / 'text.md', '# A made-up book, a second edition\n')
    s['shelf_again'] = home.answer('protection', 'protect', 'r-shelf', '--unattended')
    s['shelf_cmr'] = cmr(shelf)
    s['shelf_list_file'] = (shelf / '_cmr.sealed.fpk').is_file()
    s['shelf_status'] = home.status('r-shelf')
    s['shelf_open'] = home.found('demo.book', auto = True)
    s['shelf_read'] = home.probe(books / 'b1' / 'text.md', True)
    return s


def test_unprotect_gives_the_plain_repository_back_and_keeps_the_key_file_and_the_sealed_list(story):
    rc, r, out = story['unprotect']
    assert rc == 0, out[-400:]
    assert 'protected' not in story['cmr_open']
    assert story['fpk_open'] == [] and story['list_file_open'] is True
    assert story['found_open_no_key'] == sorted(PEOPLE)
    assert story['text_open'] == 'about: a made-up person called %s\n' % PEOPLE['p1']


def test_protected_again_it_is_what_is_there_then_and_nothing_more_is_asked(story):
    rc, r, out = story['protect_again']
    assert rc == 0, out[-400:]
    assert 'take_clear' not in out and 'Traceback' not in out
    st = story['status_again']
    # the two people who stayed and the one who came: a description and a whole meta each
    assert st['sealed'] == 6 and st.get('meta_sealed') == 3
    for word in ('waiting', 'clear_beside_sealed', 'not_opening', 'not_listed', 'other_bytes', 'gone', 'meta_not_vouched',
                 'meta_changed', 'meta_waiting', 'index_not_clear'):
        assert not st.get(word), (word, st.get(word))
    assert story['clear_left'] == []


def test_a_sealed_only_repository_is_sealed_only_again_without_being_told(story):
    rc, r, out = story['protect_again']
    block = story['cmr_again'].get('protected') or {}
    assert block.get('sealed_only') in (True, 'yes')
    assert 'sealed-only, as it was' in out
    assert story['status_again']['sealed_only'] is True


def test_it_is_the_same_key_for_the_same_readers(story):
    assert story['key_file_again'] == story['key_file_first']
    assert [x['key'].split(',')[0] for x in story['cmr_again']['protected']['for']] == ['t-machine']


def test_locked_it_shows_nothing_and_open_it_shows_the_work_of_the_program(story):
    assert story['locked'] == []
    assert story['open'] == ['p1', 'p2', 'p9']
    assert story['read_key'] == 'READ about: a made-up person, written again by a program that does not seal\n'
    assert not story['read_none'].startswith('READ')


def test_the_sealed_list_is_made_from_what_is_there_and_its_serial_goes_on(story):
    first, mid, again = story['list_first'], story['list_after_long'], story['list_again']
    assert first and mid and again, (first, mid, again)
    assert first['serial'] < mid['serial'] < again['serial']
    assert again['artifacts'] == 3 and again['files'] == 6


def test_a_process_that_was_reading_goes_on_reading_after_the_round_trip(story):
    assert story['long'].endswith('SAME'), story['long'][-400:]


def test_done_twice_it_does_nothing(story):
    rc, r, out = story['twice']
    assert rc == 0 and r.get('sealed_now') == 0, out[-300:]


def test_a_protected_sealed_only_repository_still_refuses_what_waits_and_the_refusal_changes_nothing(story):
    rc, r, out = story['refused']
    assert rc != 0 and 'take_clear' in out and 'Traceback' not in out
    assert story['cmr_same_after_refusal'] is True
    # what was there before the clear file came is still read
    assert story['open_after_refusal'] == ['p1', 'p2', 'p9']
    rc, r, out = story['take_clear']
    assert rc == 0 and r.get('sealed_now') == 1, out[-300:]
    assert story['status_taken']['sealed'] == 7 and not story['status_taken'].get('waiting')


def test_a_repository_that_was_not_sealed_only_stays_so(story):
    rc, r, out = story['shelf_unprotect']
    assert rc == 0, out[-300:]
    rc, r, out = story['shelf_again']
    assert rc == 0 and 'sealed-only' not in out, out[-300:]
    block = story['shelf_cmr'].get('protected') or {}
    assert block and not block.get('sealed_only')
    assert story['shelf_list_file'] is False
    # the two books: a text and a whole meta each
    assert story['shelf_status']['sealed'] == 4 and not story['shelf_status'].get('waiting')
    assert story['shelf_open'] == sorted(BOOKS)
    assert story['shelf_read'] == 'READ # A made-up book, a second edition\n'
