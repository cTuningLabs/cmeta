"""
A key file names its repository.

The key file of a protected repository (`_cmr.protected.fpk`) seals, with the repository key, the UID of the repository
whose key it is. To copy a key file needs no key: somebody who writes folders and holds none puts the key file and the
sealed files of one repository into the folder of ANOTHER one, whose own line `artifact:` stays as the home registered
it. Then:

- what the copy holds opens for nobody through that folder - not for a call that opens keys by itself, not for
  `protect`, `unprotect`, `readers`, `status --open`, which say "the key file of ANOTHER repository" and write nothing;
- the machine keeps nothing of that key under the folder's UID, and the repository whose key file it is goes on;
- a key file that holds a key alone names no repository: it opens nothing, for no command.

Made-up names, throwaway keys of made-up machines. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import pathlib
import re

import pytest

from cmeta import protected as pr


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = _load('protected_again_helpers_7', 'test_protected_again_only_by_a_holder.py')
R = _load('protected_again_replayed_7', 'test_protected_again_replayed_list.py')
M = _load('protected_machine_remembers_7', 'test_protected_machine_remembers.py')

make, routine = R.make, R.routine
files_of, put, add_other = M.files_of, M.put, M.add_other
TEAM_UID, OTHER_UID = R.TEAM_UID, M.OTHER_UID
PLAIN_UID = '6071829304a1b2c3'
MINE = 'about: a made-up person of the plain repository\n'
THEIRS = 'about: a made-up person of the other repository\n'
ANOTHER = 'is the key file of ANOTHER repository'
NAMES_NONE = 'names no repository'
KEY_A, KEY_B = 'A' * 43, 'B' * 43                       # two made-up keys in the form of a generated one

# what the key file of a folder seals, opened with this machine's own key: whether a key, and the UID beside it -
# never the key
INSIDE = '''
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
got = {}
r = cm.access({'category': 'protection', 'command': 'open', 'arg1': os.path.join(sys.argv[1], pr.KEY_FILE), 'unattended': True,
               'into': got, 'con': False})
text = (got.pop('content', b'') or b'').decode('utf-8', 'replace') if r['return'] == 0 else ''
m = pr.KEY_LINE.match(text.partition('\\n')[0])          # (the first line; the readers that the file was sealed for follow)
sys.stdout.write('INSIDE %s %s' % ('a-key' if m else 'no-key', m.group(2) if m else '-'))
'''

# the key file of a repository written with the key ALONE (no UID beside it), sealed for the readers that the command
# hands over (the command is `readers --add`, a holder's)
KEY_ALONE = '''
import io
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)


def the_key_alone(root, readers, key, uid):
    out = io.BytesIO()
    pr.P().seal_for_stream(io.BytesIO(key.encode('ascii')).read, out.write, readers, {'name': pr.KEY_FILE, 'kind': 'repository key'}, pr.sodium())
    with open(os.path.join(root, pr.KEY_FILE), 'wb') as h:
        h.write(out.getvalue())


pr.write_key_file = the_key_alone
r = cm.access({'category': 'protection', 'command': 'readers', 'arg1': sys.argv[1], 'add': 't-second', 'unattended': True, 'con': False})
sys.stdout.write('KEY_ALONE %s %s' % (r.get('return'), r.get('error') or ''))
'''

# the copy that a team's holder opens (the function a server calls with the team's key in memory)
TEAM = '''
import io
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
S, P = pr.sodium(), pr.P()
team_key = sys.argv[3]
public, private = P.team_pair(S, team_key)
for root, uid in ((sys.argv[1], sys.argv[4]), (sys.argv[2], sys.argv[5])):
    # a key file that names the FIRST repository, in both folders
    pr.write_key_file(root, [{'key': 'a-team', 'kind': 'team', 'who': 'a made-up team', 'public': public}], 'C' * 43, sys.argv[4])
said = []
for root, uid in ((sys.argv[1], None), (sys.argv[1], sys.argv[4]), (sys.argv[2], None), (sys.argv[2], sys.argv[5]), (sys.argv[1], sys.argv[5])):
    try:
        k = pr.open_key_file_with_team(root, team_key, uid) if uid else pr.open_key_file_with_team(root, team_key)
        said.append('opened' if k == 'C' * 43 else 'something else')
    except pr.Refused as e:
        said.append('ANOTHER' if 'ANOTHER repository' in str(e) else 'refused: %s' % e)
sys.stdout.write('TEAM ' + ' | '.join(said))
'''


def inside(home, folder):
    out = home.run(['-c', INSIDE, str(folder)])[1]
    assert 'INSIDE ' in out, out[-600:]
    return out[out.index('INSIDE ') + 7:].split()[:2]


def asked(home, *words):
    rc, a, out = home.answer(*words)
    return {'rc': rc, 'error': str(a.get('error') or ''), 'out': out}


def lines_kept(home):
    """The names of the lines that the machine of this home keeps (pins by UID, what it remembers) - names only."""
    folder = pathlib.Path(A.pins_path(home))
    data = json.loads((folder / 'data.json').read_bytes().decode('utf-8')) if (folder / 'data.json').is_file() else {}
    return sorted(k for k, v in data.items() if v)


def in_clear(folder, text = THEIRS):
    return sorted(k for k, v in files_of(folder).items() if text.encode('utf-8') in v)


def with_the_key_alone(home, repo = 'r-team'):
    assert home.cx('protection.key', 'person', 't-second', '--no_passphrase', '--who=a second made-up machine', '-q')[0] == 0
    out = home.run(['-c', KEY_ALONE, repo])[1]
    assert 'KEY_ALONE 0' in out, out[-600:]


def a_plain_one_and_the_copy(box, home, other):
    """A plain repository `r-plain` of the same home, never protected; then somebody who writes its folder and holds
    no key puts everything that `other` holds into it - its key file, its sealed files, its sealed list, its block -
    and keeps r-plain's own line `artifact:`."""
    plain = box / 'r-plain'
    A.write(plain / '_cmr.yaml', 'artifact: r-plain,%s\ncategory: %s\n' % (PLAIN_UID, A.REPO_CATEGORY))
    assert home.cx('repo', 'plug', str(plain), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    assert home.cx('demo.person', 'add', 'r-plain:m1', '--meta.name=Made Up m1', '-q')[0] == 0
    A.write(plain / 'demo.person' / 'm1' / '_desc.yaml', MINE)
    theirs = files_of(other)
    cmr = theirs['_cmr.yaml'].decode('utf-8')
    assert cmr.count('artifact: r-other,' + OTHER_UID) == 1
    put(plain, dict(theirs, **{'_cmr.yaml': cmr.replace('artifact: r-other,' + OTHER_UID, 'artifact: r-plain,' + PLAIN_UID).encode('utf-8')}))
    assert home.cx('--reindex', '-q')[0] == 0
    return plain


# ----------------------------------------------------------------------------------------------- what a key file seals

@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_key_file_seals_the_uid_of_its_repository_with_the_key(tmp_path, strict):
    home, team, people = make(tmp_path, strict = strict)
    assert inside(home, team) == ['a-key', TEAM_UID]
    assert home.cx('protection.key', 'person', 't-second', '--no_passphrase', '--who=a second made-up machine', '-q')[0] == 0
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')
    assert a['rc'] == 0, a
    assert inside(home, team) == ['a-key', TEAM_UID]      # a reader more: the file is sealed again, and names it still
    assert asked(home, 'protection', 'unprotect', 'r-team', '--unattended')['rc'] == 0 and routine(home)['rc'] == 0
    assert inside(home, team) == ['a-key', TEAM_UID] and home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


def test_what_a_key_file_seals_is_read_strictly():
    # (the key and the UID of its repository are its first line; the readers that it was sealed for follow, one a line)
    reader = '\n' + pr._reader_line({'key': 'a-made-up-key', 'kind': 'person', 'who': 'a made-up person', 'public': bytes(range(32))})
    assert pr.key_in_file(('%s %s' % (KEY_A, TEAM_UID) + reader).encode('ascii'), TEAM_UID) == KEY_A
    assert pr.key_in_file('%s %s' % (KEY_A, TEAM_UID) + reader, TEAM_UID) == KEY_A
    with pytest.raises(pr.Refused, match = 'key file of ANOTHER repository'):
        pr.key_in_file('%s %s' % (KEY_A, OTHER_UID) + reader, TEAM_UID)
    with pytest.raises(pr.Refused, match = NAMES_NONE):
        pr.key_in_file(KEY_A, TEAM_UID)
    for junk in ('', KEY_A + ' ', KEY_A + '\n', '%s  %s' % (KEY_A, TEAM_UID), '%s %s' % (KEY_A, TEAM_UID.upper()), '%s %s ' % (KEY_A, TEAM_UID),
                 '%s %s' % (KEY_A[:42], TEAM_UID), '%s %s %s' % (KEY_A, TEAM_UID, OTHER_UID), TEAM_UID, 'a typed password', ' %s %s' % (KEY_A, TEAM_UID),
                 '%s %s\r' % (KEY_A, TEAM_UID)):
        for rest in ('', reader):
            with pytest.raises(pr.Refused, match = 'holds no repository key'):
                pr.key_in_file(junk + rest, TEAM_UID)
    with pytest.raises(pr.Refused, match = 'holds no repository key'):
        pr.key_in_file(b'\xff\xfe' + ('%s %s' % (KEY_A, TEAM_UID) + reader).encode('ascii'), TEAM_UID)
    for no_uid in ('', None, 'no-uid-at-all', TEAM_UID + '\n', TEAM_UID.upper()):
        with pytest.raises(pr.Refused, match = 'names no UID'):
            pr.key_in_file('%s %s' % (KEY_A, TEAM_UID) + reader, no_uid)


def test_a_key_file_is_not_written_without_the_uid_of_its_repository(tmp_path):
    for key, uid in ((KEY_A, ''), (KEY_A, None), (KEY_A, 'no-uid-at-all'), (KEY_A, TEAM_UID.upper()), ('a typed password', TEAM_UID), ('', TEAM_UID)):
        with pytest.raises(pr.Refused, match = 'a key file is written for a repository key and for the UID'):
            pr.write_key_file(str(tmp_path), [], key, uid)
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------------------- the key file of another repository, copied in

def test_the_key_file_and_the_sealed_files_of_another_repository_open_nothing_in_a_folder_that_keeps_its_own_line(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    other = add_other(home, tmp_path)
    assert home.read(other / 'demo.person' / 'q1' / '_desc.yaml') == 'READ ' + THEIRS
    assert home.cx('protection.key', 'person', 't-second', '--no_passphrase', '--who=a second made-up machine', '-q')[0] == 0
    lines = lines_kept(home)
    plain = a_plain_one_and_the_copy(tmp_path, home, other)
    before = files_of(plain)

    # a call that opens the machine's keys by itself: nothing of the copy is read through this folder
    got = home.read(plain / 'demo.person' / 'q1' / '_desc.yaml')
    assert 'READ ' not in got and THEIRS.strip() not in got, got
    assert ANOTHER in got and OTHER_UID in got and PLAIN_UID in got, got      # ... and it says why the folder stays locked
    # the holder's commands: each says it, opens nothing, writes nothing, keeps nothing
    for words in (['status', 'r-plain', '--open', '--unattended'], ['protect', 'r-plain', '--unattended'],
                  ['protect', 'r-plain', '--unattended', '--take_clear'], ['unprotect', 'r-plain', '--unattended'],
                  ['readers', 'r-plain', '--add=t-second', '--unattended'], ['readers', 'r-plain', '--remove=t-machine', '--add=t-second', '--unattended']):
        a = asked(home, 'protection', *words)
        assert a['rc'] != 0 and ANOTHER in a['error'] and OTHER_UID in a['error'] and PLAIN_UID in a['error'], (words, a)
        assert files_of(plain) == before and in_clear(plain) == [] and lines_kept(home) == lines, words
    # the repository whose key file it is goes on (a call that opens keys by itself says first why r-plain stays locked)
    assert home.read(other / 'demo.person' / 'q1' / '_desc.yaml').endswith('READ ' + THEIRS)
    assert routine(home, 'r-other')['rc'] == 0 and routine(home)['rc'] == 0 and lines_kept(home) == lines


def test_the_copy_kept_for_a_team_opens_in_its_own_repository_alone(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    other = add_other(home, tmp_path)
    out = home.run(['-c', TEAM, str(team), str(other), 'D' * 43, TEAM_UID, OTHER_UID])[1]      # (a made-up key of a made-up team)
    assert 'TEAM ' in out, out[-800:]
    # r-team's own file: opened (asked by its folder's line, and by its UID); the same file in r-other: of ANOTHER
    # repository both ways; r-team's file asked about under r-other's UID: of ANOTHER repository
    assert out[out.index('TEAM ') + 5:].strip() == 'opened | opened | ANOTHER | ANOTHER | ANOTHER', out[-800:]


# ------------------------------------------------------------------------- a key file that holds a key alone

def test_a_key_file_that_holds_a_key_alone_names_no_repository_and_opens_nothing(tmp_path):
    home, team, people = make(tmp_path)
    with_the_key_alone(home)
    assert inside(home, team) == ['no-key', '-']          # (not what a key file seals: a key, a space, a UID)
    before, lines = files_of(team), lines_kept(home)
    got = home.read(people / 'p1' / '_desc.yaml')
    assert 'READ ' not in got and NAMES_NONE in got, got
    for words in (['status', 'r-team', '--open', '--unattended'], ['unprotect', 'r-team', '--unattended'], ['protect', 'r-team', '--unattended'],
                  ['protect', 'r-team', '--unattended', '--take_clear'], ['readers', 'r-team', '--remove=t-second', '--unattended']):
        a = asked(home, 'protection', *words)
        assert a['rc'] != 0 and NAMES_NONE in a['error'], (words, a)
        assert files_of(team) == before and lines_kept(home) == lines, words


# ------------------------------------------------------------- what a protected repository holds, under another UID

NEW_UID = '9a8b7c6d5e4f3021'


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_what_a_protected_repository_holds_gets_a_uid_of_its_own_by_a_new_key(tmp_path, strict):
    """A key file is not carried from one UID to another. The way that the page writes: unprotect; change the line
    and let the home take the name; take the key file away; protect --for=<key> - a new key."""
    home, team, people = make(tmp_path, strict = strict)
    assert asked(home, 'protection', 'unprotect', 'r-team', '--unattended')['rc'] == 0
    text = (team / '_cmr.yaml').read_text(encoding = 'utf-8')
    assert text.count('artifact: r-team,' + TEAM_UID) == 1
    (team / '_cmr.yaml').write_text(text.replace('artifact: r-team,' + TEAM_UID, 'artifact: r-team,' + NEW_UID), encoding = 'utf-8')
    assert home.cx('repo', 'reindex', str(team), '--take_identity', '-f')[0] == 0
    # the key file of the old UID is still in the folder: it opens nothing under the new one, and says so
    a = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert a['rc'] != 0 and ANOTHER in a['error'] and TEAM_UID in a['error'] and NEW_UID in a['error'], a
    (team / pr.KEY_FILE).replace(tmp_path / 'the-key-file-taken-away')
    words = ['protection', 'protect', 'r-team', '--for=t-machine'] + (['--sealed_only'] if strict else [])
    a = asked(home, *words)
    if strict:
        # the machine that sealed a sealed-only repository remembers its folder under the old UID: refused, and the
        # refusal names the command that empties what the machine remembers of the folder
        assert a['rc'] != 0 and 'this machine remembers a sealed-only repository in this folder' in a['error'] and TEAM_UID in a['error'], a
        said = re.search(r'cx config set (\S+) ((?:"--meta\.[^"]*=" ?)+)', a['error'])
        assert said, a
        names = re.findall(r'"(--meta\.[^"]*=)"', said.group(2))
        assert names and home.cx('config', 'set', said.group(1), *names, '-q')[0] == 0
        a = asked(home, *words)
    assert a['rc'] == 0, a
    # a first protect says which key it sealed for: its public fingerprint, and the folder of its key artifact
    said = [line for line in a['out'].split('\n') if line.startswith('cMeta info: sealed for t-machine,')]
    assert len(said) == 1 and re.search(r': public fingerprint [0-9a-f]{12}, its key artifact is .*protection\.key.t-machine', said[0]), a['out'][-900:]
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
    rc, s, out = home.answer('protection', 'status', 'r-team', '--unattended')
    counts = {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in (s.get('status') or {}).items()}
    assert rc == 0 and bool(counts.get('sealed_only')) == strict and counts.get('sealed') == 4, out[-600:]
    assert not counts.get('waiting') and not counts.get('not_listed'), counts
    assert inside(home, team) == ['a-key', NEW_UID]       # (the new key file names the new UID)
    assert routine(home)['rc'] == 0 and home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
