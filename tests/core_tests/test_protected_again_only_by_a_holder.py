"""
A sealed-only repository protected again: whether what the folder holds is the repository's own is the word of a HOLDER
of its key, never the word of _cmr.yaml - a clear file that whoever writes the folder changes without any key.

- `cx protection unprotect` says in the repository's sealed list that a holder wrote it back in clear; the `protect`
  that follows takes what is there then, and says in its answer that the repository was protected again;
- somebody WITHOUT the key takes the block `protected:` out of _cmr.yaml by hand, puts an older sealed file back and
  plants a clear file: the holder's routine `protect` puts the block back and vouches for neither;
- the sealed list taken away, or damaged: nothing is sealed until the holder says, with --take_clear, that what the
  folder holds is the repository - and, when _cmr.yaml has no block either, with --sealed_only what it was;
- the block AND the list taken away: nothing in the folder says any more that it was sealed-only (the wanted answer
  is written as a test that is expected to fail until something outside the folder remembers it).

Made-up names, a throwaway key of a made-up machine. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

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

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

PROBE = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm))
try:
    sys.stdout.write('READ ' + pr.read_text(sys.argv[1]))
except PermissionError as e:
    sys.stdout.write('REFUSED ' + str(e))
except FileNotFoundError as e:
    sys.stdout.write('MISSING')
'''

LIST = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
# the repository key as this machine opens it, also while the repository is not protected (its key file stays)
import os
got = {}
r = cm.access({'category': 'protection', 'command': 'open', 'arg1': os.path.join(sys.argv[1], pr.KEY_FILE), 'unattended': True,
               'into': got, 'con': False})
key = (got.pop('content', b'') or b'').decode('utf-8').split(' ')[0] if r['return'] == 0 else None   # (the key, then a space and its repository's UID; its readers follow)
row = pr._row_at(sys.argv[1])
L = pr.sealed_list(row, key) or {}
sys.stdout.write('LIST serial %s open %s files %d' % (L.get('serial'), bool(L.get('open')), len(L.get('files') or {})))
'''

# The key file of a folder sealed anew FOR the readers it names, with another UID inside - as somebody writes it who
# holds the repository key that the file seals (a holder of the repository that a copy came from; or whoever made
# the key up): to seal for a reader needs the reader's public half alone.
NAMES = '''
import base64
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
root, uid = sys.argv[1], sys.argv[2]
got = {}
r = cm.access({'category': 'protection', 'command': 'open', 'arg1': os.path.join(root, pr.KEY_FILE), 'unattended': True,
               'into': got, 'con': False})
assert r['return'] == 0, r.get('error')
key = (got.pop('content', b'') or b'').decode('utf-8').split(' ')[0]
readers = []
for h in pr.key_file_readers(root)[1]:
    s = cm.access({'category': 'protection.key', 'command': 'status', 'arg1': h['key'], 'con': False})
    assert s['return'] == 0, s.get('error')
    row = s['keys'][0]
    readers.append({'key': row.get('name') or h['key'], 'kind': row.get('kind'), 'who': h.get('who'), 'public': base64.b64decode(row['public'])})
pr.write_key_file(root, readers, key, uid)
key = None
sys.stdout.write('NAMES %d reader(s)' % len(readers))
'''

MEMORY = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
m = pr.machine_memory(cm)
mine = sorted(k for k, v in (m or {}).items() if (k.startswith(pr.KNOWN_KEY) or k.startswith(pr.KNOWN_AT)) and v)
if sys.argv[1:2] == ['forget']:
    # as on a machine that never sealed the repository or wrote it back - or, with a name: one line taken out by hand
    gone = {k: '' for k in mine if not sys.argv[2:] or k in sys.argv[2:]}
    if gone:
        cm.access({'category': 'config', 'command': 'set', 'arg1': pr._pins_ref(cm), 'meta': gone, 'con': False})
sys.stdout.write('MEMORY ' + json.dumps({'read': m is not None, 'key': len([k for k in mine if k.startswith(pr.KNOWN_KEY)]),
                                          'at': len([k for k in mine if k.startswith(pr.KNOWN_AT)])}))
'''

PINS_PATH = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
r = cm.access({'category': 'config', 'command': 'find', 'arg1': pr._pins_ref(cm), 'con': False})
sys.stdout.write('PINS ' + str(((r.get('artifacts') or [{}])[0]).get('path') or ''))
'''


def memory(home, *words):
    """What the machine of this home remembers for good of sealed-only repositories, as it was BEFORE this call:
    {'read': whether it could be read, 'key': how many keys, 'at': how many folders}. With 'forget': all of it is
    emptied (as on a machine that never sealed the repository or wrote it back); with 'forget', <line>: that line."""
    out = home.run(['-c', MEMORY] + list(words))[1]
    assert 'MEMORY ' in out, out[-400:]
    return json.loads(out[out.index('MEMORY ') + 7:].strip().splitlines()[0])


def pins_path(home):
    """The folder of the config artifact in which the machine of this home keeps its pins and what it remembers."""
    out = home.run(['-c', PINS_PATH])[1]
    assert 'PINS ' in out and out[out.index('PINS ') + 5:].strip(), out[-400:]
    return out[out.index('PINS ') + 5:].strip().splitlines()[0]

V1 = 'about: the FIRST text of a made-up person\n'
V2 = 'about: the SECOND text of a made-up person, the one that counts\n'
PLANTED = 'planted by somebody who writes the folder and holds no key\n'


class Home:
    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})
        return e

    def run(self, words):
        p = subprocess.run([sys.executable, '-B'] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args):
        return self.run(['-m', 'cmeta'] + list(args))

    def answer(self, *args):
        """(exit code, the answer of the command as a dictionary, everything it said)."""
        rc, out = self.cx(*(list(args) + ['-j']))
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):]), out
        except ValueError:
            return rc, {}, out

    def read(self, path):
        return self.run(['-c', PROBE, str(path)])[1]

    def list(self, root):
        out = self.run(['-c', LIST, str(root)])[1]
        return out[out.index('LIST '):] if 'LIST ' in out else out[-300:]


def the_key_file_names(home, folder, uid):
    """The key file in `folder` names the repository `uid` from now on (NAMES): the key file of a copy names the
    repository it was copied from, and opens nothing under another UID - until somebody who holds its key writes it
    for that UID."""
    out = home.run(['-c', NAMES, str(folder), uid])[1]
    assert 'NAMES ' in out and ' reader(s)' in out, out[-800:]


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def block_of(root):
    return (yaml.safe_load((root / '_cmr.yaml').read_text(encoding = 'utf-8')) or {}).get('protected')


def block_out_by_hand(root):
    """What a writer of the folder does with an editor: the block `protected:` (and its remark line) out of _cmr.yaml."""
    lines = (root / '_cmr.yaml').read_text(encoding = 'utf-8').split('\n')
    at = next(i for i, l in enumerate(lines) if l.startswith('protected:'))
    j = at + 1
    while j < len(lines) and lines[j].startswith((' ', '\t')):
        j += 1
    i = at - 1 if at > 0 and lines[at - 1].startswith('#') else at
    (root / '_cmr.yaml').write_text('\n'.join(lines[:i] + lines[j:]), encoding = 'utf-8')
    assert block_of(root) is None


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('holder')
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
    for alias in ('p1', 'p2'):
        rc, out = home.cx('demo.person', 'add', 'r-team:' + alias, '--meta.name=Made Up ' + alias, '-q')
        assert rc == 0, out
    write(people / 'p1' / '_desc.yaml', V1)
    write(people / 'p2' / '_desc.yaml', 'about: another made-up person\n')
    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]
    assert home.cx('protection', 'protect', 'r-team', '--for=t-machine', '--sealed_only', '-q')[0] == 0
    s = {}
    desc, sealed, planted = people / 'p1' / '_desc.yaml', people / 'p1' / '_desc.yaml.fpk', people / 'p2' / 'planted.md'
    old_blob = sealed.read_bytes()                       # what a copy of the folder (a backup, git) holds: the first text, sealed
    s['list_first'] = home.list(team)

    # the holder's own round trip: written back in clear, the text changed, protected again
    s['unprotect'] = home.answer('protection', 'unprotect', 'r-team', '--unattended')
    s['list_unprotected'] = home.list(team)
    s['block_unprotected'] = block_of(team)
    write(desc, V2)
    s['again'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['list_again'] = home.list(team)
    s['read_again'] = home.read(desc)
    new_blob = sealed.read_bytes()

    # control: the old sealed file put back while the repository IS protected
    sealed.write_bytes(old_blob)
    s['control_read'] = home.read(desc)
    s['control_protect'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['control_read_after'] = home.read(desc)
    sealed.write_bytes(new_blob)
    assert home.read(desc) == 'READ ' + V2

    # somebody who writes the folder and holds NO key: the block out, the old sealed file back, a clear file planted;
    # then the holder's routine command
    block_out_by_hand(team)
    sealed.write_bytes(old_blob)
    write(planted, PLANTED)
    s['tampered'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['tampered_block'] = block_of(team)
    s['tampered_read'] = home.read(desc)
    s['tampered_planted'] = home.read(planted)
    s['tampered_planted_sealed'] = (people / 'p2' / 'planted.md.fpk').exists()
    # the holder looks (status), takes the planted file away and puts the right sealed file back
    planted.unlink()
    sealed.write_bytes(new_blob)
    s['put_right'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['put_right_read'] = home.read(desc)

    # the sealed list taken away while the block is there, and a clear file planted
    listf = team / '_cmr.sealed.fpk'
    kept_list = listf.read_bytes()
    listf.unlink()
    write(planted, PLANTED)
    s['no_list'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['no_list_planted_sealed'] = (people / 'p2' / 'planted.md.fpk').exists()
    s['no_list_read'] = home.read(desc)
    planted.unlink()
    s['no_list_taken'] = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    s['no_list_taken_read'] = home.read(desc)

    # the block out and the list damaged - on a machine that remembers nothing of this repository (it never sealed
    # it or wrote it back: what this one remembers is emptied here), the folder alone has to say what it was
    block_out_by_hand(team)
    listf.write_bytes(b'not a sealed list any more')
    s['memory_before'] = memory(home, 'forget')
    s['bad_list'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['bad_list_block'] = block_of(team)
    s['bad_list_taken'] = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    s['bad_list_taken_block'] = block_of(team)
    s['bad_list_said'] = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear', '--sealed_only')
    s['bad_list_said_block'] = block_of(team)
    s['bad_list_said_read'] = home.read(desc)
    s['memory_after'] = memory(home)                      # (the protect that ended sealed-only wrote it down)

    # the same on the machine that remembers: the holder's --take_clear is enough, and it ends sealed-only
    block_out_by_hand(team)
    listf.write_bytes(b'not a sealed list any more')
    s['known_bad_list'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['known_bad_list_block'] = block_of(team)
    s['known_bad_list_taken'] = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    s['known_bad_list_taken_block'] = block_of(team)
    s['known_bad_list_taken_read'] = home.read(desc)

    # the block out and the list gone: nothing in the folder says that it was sealed-only - the machine remembers
    block_out_by_hand(team)
    listf.unlink()
    s['nothing_left'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['nothing_left_block'] = block_of(team)
    # ... and a machine that remembers nothing
    memory(home, 'forget')
    s['nothing_left_elsewhere'] = home.answer('protection', 'protect', 'r-team', '--unattended')
    s['nothing_left_elsewhere_block'] = block_of(team)
    del kept_list
    return s


def test_unprotect_says_in_the_sealed_list_that_a_holder_wrote_the_repository_back(story):
    assert story['unprotect'][0] == 0, story['unprotect'][2][-400:]
    assert story['block_unprotected'] is None
    assert 'open False' in story['list_first'] and 'open True files 0' in story['list_unprotected'], (story['list_first'], story['list_unprotected'])


def test_the_protect_that_follows_takes_what_is_there_and_says_again(story):
    rc, answer, out = story['again']
    assert rc == 0, out[-400:]
    assert answer.get('again') is True and answer.get('block_put_back') is False and answer.get('sealed_only') is True, answer
    assert answer.get('list_anew') is True, answer
    assert story['read_again'] == 'READ ' + V2
    assert 'open False' in story['list_again'], story['list_again']
    # the serial of the list only grows: the first sealing, the unprotect, the sealing again
    serial = lambda text: int(text.split('serial ')[1].split()[0])
    assert serial(story['list_first']) < serial(story['list_unprotected']) < serial(story['list_again'])


def test_an_older_sealed_file_put_back_is_not_read_while_the_repository_is_protected(story):
    assert not story['control_read'].startswith('READ'), story['control_read']
    assert not story['control_read_after'].startswith('READ'), (story['control_protect'][2][-400:], story['control_read_after'])
    assert story['control_protect'][1].get('again') is False


def test_a_block_taken_out_by_hand_is_put_back_and_nothing_is_vouched_for(story):
    rc, answer, out = story['tampered']
    block = story['tampered_block'] or {}
    assert block.get('sealed_only'), 'the block after the holder\'s protect: %s' % {k: v for k, v in block.items() if k != 'for'}
    # the clear file that waits stops the sealing (it is taken with --take_clear only), and the command says so
    assert rc != 0 and 'take_clear' in out, (rc, out[-500:])
    assert V1 not in story['tampered_read'], 'the older text is read as the repository\'s own: %s' % story['tampered_read']
    assert PLANTED not in story['tampered_planted'] and story['tampered_planted_sealed'] is False


def test_after_the_holder_put_it_right_the_repository_reads_as_before(story):
    rc, answer, out = story['put_right']
    assert rc == 0, out[-400:]
    assert answer.get('again') is False and answer.get('sealed_only') is True, answer
    assert story['put_right_read'] == 'READ ' + V2


def test_without_its_sealed_list_nothing_is_sealed_until_the_holder_says_take_clear(story):
    rc, answer, out = story['no_list']
    assert rc != 0 and 'take_clear' in out, (rc, out[-500:])
    assert story['no_list_planted_sealed'] is False
    assert not story['no_list_read'].startswith('READ'), story['no_list_read']
    rc, answer, out = story['no_list_taken']
    assert rc == 0, out[-400:]
    assert story['no_list_taken_read'] == 'READ ' + V2


def test_a_damaged_sealed_list_and_no_block_nothing_is_done_until_the_holder_says_what_it_is(story):
    rc, answer, out = story['bad_list']
    assert rc != 0 and 'take_clear' in out, (rc, out[-500:])
    assert story['bad_list_block'] is None                       # nothing was written
    # nothing in the folder says what the repository was (no block, a list that does not open): the holder says it
    rc, answer, out = story['bad_list_taken']
    assert rc != 0 and '--sealed_only' in out, (rc, out[-500:])
    assert story['bad_list_taken_block'] is None                 # nothing was written
    rc, answer, out = story['bad_list_said']
    assert rc == 0, out[-400:]
    assert (story['bad_list_said_block'] or {}).get('sealed_only')
    assert answer.get('again') is True and answer.get('block_put_back') is True and answer.get('list_anew') is True, answer
    assert answer.get('sealed_only') is True and story['bad_list_said_read'] == 'READ ' + V2


def test_what_the_machine_remembers_stands_in_for_what_the_folder_no_longer_says(story):
    assert story['memory_before'] == {'read': True, 'key': 1, 'at': 1} == story['memory_after'], (story['memory_before'], story['memory_after'])
    rc, answer, out = story['known_bad_list']
    assert rc != 0 and 'take_clear' in out, (rc, out[-500:])
    assert story['known_bad_list_block'] is None                 # nothing was written
    # the machine remembers what the repository was: the holder's word that the folder holds it is enough
    rc, answer, out = story['known_bad_list_taken']
    assert rc == 0, out[-400:]
    assert answer.get('again') is True and answer.get('list_anew') is True and answer.get('sealed_only') is True, answer
    assert (story['known_bad_list_taken_block'] or {}).get('sealed_only') and story['known_bad_list_taken_read'] == 'READ ' + V2


def test_without_its_block_and_its_list_a_sealed_only_repository_does_not_come_back_less_strict_in_silence(story):
    # (the machine that sealed it remembers it, outside the folder)
    rc, answer, out = story['nothing_left']
    assert rc != 0 and 'take_clear' in out, (rc, out[-500:])
    assert story['nothing_left_block'] is None                   # nothing was written


@pytest.mark.xfail(strict = True, reason = 'on a machine that remembers nothing of the repository (it never sealed it or wrote '
                                           'it back), with the block and the sealed list both gone nothing says that it was '
                                           'sealed-only')
def test_the_same_on_a_machine_that_remembers_nothing_of_the_repository(story):
    rc, answer, out = story['nothing_left_elsewhere']
    block = story['nothing_left_elsewhere_block'] or {}
    assert rc != 0 or block.get('sealed_only'), 'protect answered 0 and the block is %s' % {k: v for k, v in block.items() if k != 'for'}
