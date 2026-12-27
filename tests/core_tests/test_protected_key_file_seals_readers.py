"""
A key file seals its readers.

The key file of a protected repository (`_cmr.protected.fpk`) starts with a description in clear - who may open it,
by name, with the fingerprint of each public half - so that anybody can ask who reads a repository without a key.
Anybody who writes the folder can change that description, with no key. So a key file seals, with the repository key
and the UID of its repository, the readers that it is sealed for (name, kind, public half), written by the holder who
sealed it - and `readers --add / --remove` take "the readers that stay" from there:

- a name that somebody put into the description (the name of a key that the home knows) is not sealed for at the
  holder's next change of the readers: it is said, and it is gone from the description that is written anew;
- a reader that the description leaves out is sealed for again;
- a reader that stays needs no key artifact on the machine that changes the readers;
- `status --open` and `protect` say when the description names other readers than the file was sealed for.

Made-up names, throwaway keys of made-up machines. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import base64
import importlib.util
import json
import pathlib
import re
import shutil

import pytest

from cmeta import protected as pr


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = _load('protected_again_helpers_8', 'test_protected_again_only_by_a_holder.py')
R = _load('protected_again_replayed_8', 'test_protected_again_replayed_list.py')

make, routine, TEAM_UID = R.make, R.routine, R.TEAM_UID
OTHER_UID = '8192a3b4c5d6e7f8'
KEY_A = 'A' * 43                                        # a made-up key in the form of a generated one
NO_READERS = 'does not say whom it was sealed for'
NOT_SEALED_FOR = 'NOT sealed for'
HALF_1, HALF_2 = bytes(range(32)), bytes(range(32, 64))        # two made-up public halves

# a key of the home: its name, its kind, the fingerprint of its public half
KEY = '''
import base64
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
s = cm.access({'category': 'protection.key', 'command': 'status', 'arg1': sys.argv[1], 'con': False})
row = (s.get('keys') or [{}])[0] if s['return'] == 0 else {}
sys.stdout.write('KEY ' + json.dumps([row.get('name'), row.get('kind'), pr.P().public_fingerprint(base64.b64decode(row['public']))] if row else None))
'''

# whom the key file of a folder was sealed for - what a holder wrote inside what is sealed -, opened with this
# machine's own key: names, kinds, fingerprints; never the key
SEALED = '''
import json
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
got, readers, said = {}, [], 'not-opened'
r = cm.access({'category': 'protection', 'command': 'open', 'arg1': os.path.join(sys.argv[1], pr.KEY_FILE), 'unattended': True,
               'into': got, 'con': False})
if r['return'] == 0:
    try:
        said = 'a-key' if pr.key_in_file(got.pop('content', b'') or b'', sys.argv[2], readers) else 'no-key'
    except pr.Refused as e:
        said = 'refused'
fp = pr.P().public_fingerprint
sys.stdout.write('SEALED ' + json.dumps([said, [[x['key'], x['kind'], fp(x['public'])] for x in readers]]))
'''

# what somebody does who writes the folder and holds no key: the description at the head of the key file changed -
# one more holder (a name, a kind, a fingerprint, a "copy" that is none), one less, or one under another name. What
# is sealed stays byte for byte.
DESCRIPTION = '''
import json
import os
import struct
import sys
from cmeta import protected as pr
M = pr.P().LOCK_MAGIC
path, what = os.path.join(sys.argv[1], pr.KEY_FILE), sys.argv[2]
with open(path, 'rb') as h:
    blob = h.read()
at = len(M) + 4
n = struct.unpack('>I', blob[len(M):at])[0]
d = json.loads(blob[at:at + n].decode('utf-8'))
if what == 'add':
    d['holders'].append({'key': sys.argv[3], 'kind': sys.argv[5], 'who': 'somebody', 'public_fingerprint': sys.argv[4], 'box': 'AAAA'})
elif what == 'add-escaped':
    d['holders'].append({'key': sys.argv[3].encode('ascii').decode('unicode_escape'), 'kind': sys.argv[5], 'who': 'somebody',
                         'public_fingerprint': sys.argv[4], 'box': 'AAAA'})
elif what == 'drop':
    d['holders'] = [x for x in d['holders'] if x['key'] != sys.argv[3]]
elif what == 'rename':
    for x in d['holders']:
        if x['key'] == sys.argv[3]:
            x['key'] = sys.argv[4]
raw = json.dumps(d, ensure_ascii = False, indent = 1).encode('utf-8')
with open(path, 'wb') as h:
    h.write(M + struct.pack('>I', len(raw)) + raw + blob[at + n:])
sys.stdout.write('DESCRIPTION %d holder(s)' % len(d['holders']))
'''

# the copy kept for a team: sealed for a made-up team's key by the function that writes every key file, opened by the
# function that a server calls with the team's key in memory - which hands out whom the file was sealed for
TEAM = '''
import json
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
S, P = pr.sodium(), pr.P()
root, team_key, uid = sys.argv[1], sys.argv[2], sys.argv[3]
public, private = P.team_pair(S, team_key)
pr.write_key_file(root, [{'key': 'a-team', 'kind': 'team', 'who': 'a made-up team', 'public': public},
                         {'key': 'a-person', 'kind': 'person', 'who': 'a made-up person', 'public': bytes(range(32))}], 'C' * 43, uid)
readers = []
k = pr.open_key_file_with_team(root, team_key, uid, readers)
sys.stdout.write('TEAM ' + json.dumps([k == 'C' * 43, [[x['key'], x['kind'], x['who'], x['public'] == (public if x['kind'] == 'team' else bytes(range(32)))]
                                                         for x in readers]]))
'''


def told(home, script, mark, *words):
    out = home.run(['-c', script] + [str(w) for w in words])[1]
    assert mark + ' ' in out, out[-800:]
    return out[out.index(mark + ' ') + len(mark) + 1:]


def key_of(home, alias):
    """[the name of a key of the home, its kind, the fingerprint of its public half]."""
    return json.loads(told(home, KEY, 'KEY', alias))


def second_key(home, alias = 't-second'):
    assert home.cx('protection.key', 'person', alias, '--no_passphrase', '--who=one more made-up machine', '-q')[0] == 0
    return key_of(home, alias)


def sealed_for(home, folder, uid = TEAM_UID):
    """[a-key | refused | not-opened, whom the key file was sealed for: [name, kind, fingerprint] each]."""
    return json.loads(told(home, SEALED, 'SEALED', folder, uid))


def described(home, repo = 'r-team'):
    """Whom the description of the key file names (no key needed): [name, kind, fingerprint] each."""
    rc, a, out = home.answer('protection', 'readers', repo)
    assert rc == 0, out[-600:]
    return [[r['key'], r['kind'], r['public_fingerprint']] for r in a['readers']]


def in_the_block(folder):
    return [[r['key'], r['kind'], r['public_fingerprint']] for r in A.block_of(folder)['for']]


def description(home, folder, *words):
    assert 'holder(s)' in told(home, DESCRIPTION, 'DESCRIPTION', folder, *words)


def asked(home, *words):
    rc, a, out = home.answer(*words)
    return {'rc': rc, 'a': a, 'error': str(a.get('error') or ''), 'out': out, 'status': a.get('status') or {},
            'readers': [[r['key'], r['kind'], r['public_fingerprint']] for r in a.get('readers') or []]}


def the_same_everywhere(home, team, readers):
    """What is sealed, what the description says and what the block of _cmr.yaml says: these readers, in this order."""
    assert sealed_for(home, team) == ['a-key', readers]
    assert described(home) == readers and in_the_block(team) == readers


def folder_of_key(home, alias):
    rc, a, out = home.answer('protection.key', 'find', alias)
    assert rc == 0 and len(a.get('artifacts') or []) == 1, out[-600:]
    return pathlib.Path(a['artifacts'][0]['path'])


# ------------------------------------------------------------------------------- what a key file seals of its readers

@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_key_file_seals_the_readers_that_it_is_sealed_for(tmp_path, strict):
    home, team, people = make(tmp_path, strict = strict)
    machine, second = key_of(home, 't-machine'), second_key(home)
    the_same_everywhere(home, team, [machine])
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, second], a
    assert 'not_sealed_for' not in a['a'] and 'left_out' not in a['a'] and NOT_SEALED_FOR not in a['out'], a
    the_same_everywhere(home, team, [machine, second])
    # the key that is opened says whom its file was sealed for; nothing differs
    s = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert s['rc'] == 0 and 'readers_changed' not in s['status'] and NOT_SEALED_FOR not in s['out'], s
    assert [[r['key'], r['kind'], r['public_fingerprint']] for r in s['a']['sealed_for']] == [machine, second], s
    assert 'sealed_for' not in asked(home, 'protection', 'status', 'r-team')['a']       # (with no key: the description alone)
    # a reader that is one already: nothing changes for it; a reader less
    assert asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')['readers'] == [machine, second]
    a = asked(home, 'protection', 'readers', 'r-team', '--remove=t-second', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine] and 'may have kept the repository key' in a['out'], a
    the_same_everywhere(home, team, [machine])
    assert routine(home)['rc'] == 0 and home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


def test_what_a_key_file_seals_of_its_readers_is_read_strictly():
    one = {'key': 'a-key-name,0011223344556677', 'kind': 'person', 'who': 'a made-up person', 'public': HALF_1}
    two = {'key': 'a team with a space, and a comma', 'kind': 'team', 'who': 'des mots accentu\u00e9s', 'public': HALF_2}
    first = '%s %s' % (KEY_A, TEAM_UID)
    l1, l2 = pr._reader_line(one), pr._reader_line(two)
    for content in ('\n'.join([first, l1, l2]), '\n'.join([first, l1, l2]).encode('utf-8'), bytearray('\n'.join([first, l1, l2]).encode('utf-8'))):
        readers = []
        assert pr.key_in_file(content, TEAM_UID, readers) == KEY_A and readers == [one, two]
    assert pr.key_in_file('\n'.join([first, l2]), TEAM_UID) == KEY_A              # (a caller that does not ask whom)
    # what is not the whole form names no readers, and hands out no key
    more = json.dumps([base64.b64encode(HALF_2).decode('ascii'), 'person', 'x', '', 'one more'])
    three = json.dumps([base64.b64encode(HALF_2).decode('ascii'), 'person', 'x'])
    for rest in ('', l1 + '\n', '\n' + l1, l1 + '\n\n' + l2, l1 + '\n' + l1, l1 + '\n' + l2 + '\n' + pr._reader_line(dict(two, key = 'other')),
                 l1.replace('", "', '","', 1), ' ' + l1, l1 + ' ', l1 + '\r', more, three, '{"key": "x"}', '"x"', 'null', '7', '[' * 100000,
                 json.dumps([base64.b64encode(HALF_2[:31]).decode('ascii'), 'person', 'x', '']),
                 json.dumps([base64.b64encode(HALF_2 + b'x').decode('ascii'), 'person', 'x', '']),
                 json.dumps(['not base64 at all !', 'person', 'x', '']), json.dumps([base64.b64encode(HALF_2).decode('ascii'), 'Person', 'x', '']),
                 json.dumps([base64.b64encode(HALF_2).decode('ascii'), '', 'x', '']), json.dumps([base64.b64encode(HALF_2).decode('ascii'), 'person', '', '']),
                 json.dumps([base64.b64encode(HALF_2).decode('ascii'), 'person', ' x', '']), json.dumps([base64.b64encode(HALF_2).decode('ascii'), 'person', 'x', 7]),
                 json.dumps([base64.b64encode(HALF_2).decode('ascii'), 'person', 'x', '\u00e9'])):       # (written with \u escapes: not as it is written)
        readers = []
        with pytest.raises(pr.Refused, match = NO_READERS):
            pr.key_in_file(first + '\n' + rest if rest != '' else first, TEAM_UID, readers)
        assert readers == [], rest[:60]
    with pytest.raises(pr.Refused, match = 'holds no repository key'):       # (bytes that are no text)
        pr.key_in_file((first + '\n').encode('ascii') + l1.encode('utf-8') + b'\n' + l2.encode('utf-8')[:-3] + b'\xff"]', TEAM_UID)
    # a refusal for another reason hands out no readers either
    for uid, why in ((OTHER_UID, 'key file of ANOTHER repository'), ('', 'names no UID')):
        readers = []
        with pytest.raises(pr.Refused, match = why):
            pr.key_in_file('\n'.join([first, l1]), uid, readers)
        assert readers == []


def test_a_key_file_is_written_for_readers_that_each_have_a_name_a_kind_and_a_public_half(tmp_path):
    good = {'key': 'a-key-name', 'kind': 'person', 'who': '', 'public': HALF_1}
    for bad in (dict(good, key = ''), dict(good, key = '   '), dict(good, kind = 'Person'), dict(good, kind = 'a kind'), dict(good, public = HALF_1[:31]),
                dict(good, public = base64.b64encode(HALF_1).decode('ascii')), dict(good, public = None)):
        for readers in ([bad], [good, bad]):
            with pytest.raises(pr.Refused, match = 'readers that each have a name, a kind and a public half'):
                pr.write_key_file(str(tmp_path), readers, KEY_A, TEAM_UID)
    assert list(tmp_path.iterdir()) == []


def test_what_a_description_says_other_than_what_is_sealed():
    fp = pr.P().public_fingerprint
    sealed = [{'key': 'one', 'kind': 'person', 'who': '', 'public': HALF_1}, {'key': 'two', 'kind': 'team', 'who': 'a team', 'public': HALF_2}]
    said = [{'key': 'one', 'kind': 'person', 'who': 'other words', 'public_fingerprint': fp(HALF_1)}, {'key': 'two', 'kind': 'team', 'public_fingerprint': fp(HALF_2)}]
    assert pr.readers_differ(said, sealed) == ([], [])
    assert pr.readers_differ(list(reversed(said)), sealed) == ([], [])
    assert pr.readers_differ(said[:1], sealed) == ([], ['two']) and pr.readers_differ([], sealed) == ([], ['one', 'two'])
    assert pr.readers_differ(None, sealed) == ([], ['one', 'two'])
    planted = {'key': 'three', 'kind': 'person', 'public_fingerprint': '0' * 12}
    assert pr.readers_differ(said + [planted], sealed) == (['three'], [])
    # the name of a reader under another fingerprint, the fingerprint of a reader under another name, another kind: other readers
    assert pr.readers_differ([dict(said[0], public_fingerprint = fp(HALF_2)), said[1]], sealed) == (['one'], ['one'])
    assert pr.readers_differ([dict(said[0], key = 'somebody else'), said[1]], sealed) == (['somebody else'], ['one'])
    assert pr.readers_differ([said[0], dict(said[1], kind = 'person')], sealed) == (['two'], ['two'])
    # a reader with no kind is a person's key (as the description of a file sealed for keys has it)
    assert pr.readers_differ([dict(said[0], kind = '')], sealed[:1]) == ([], []) and pr.readers_differ([dict(said[0], kind = None)], sealed[:1]) == ([], [])


def test_the_copy_kept_for_a_team_says_whom_the_file_was_sealed_for(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    opened, readers = json.loads(told(home, TEAM, 'TEAM', team, 'D' * 43, TEAM_UID))       # (a made-up key of a made-up team)
    assert opened is True and readers == [['a-team', 'team', 'a made-up team', True], ['a-person', 'person', 'a made-up person', True]]


# ------------------------------------------------- a name put into the description by somebody who holds no key

@pytest.mark.parametrize('fingerprint', ['its own', 'made up'])
def test_a_name_put_into_the_description_is_not_sealed_for_at_the_next_change_of_the_readers(tmp_path, fingerprint):
    home, team, people = make(tmp_path)
    machine, second, third = key_of(home, 't-machine'), second_key(home), second_key(home, 't-third')
    said = second[2] if fingerprint == 'its own' else '0' * 12
    description(home, team, 'add', second[0], said, 'person')
    assert described(home) == [machine, [second[0], 'person', said]]             # what anybody reads with no key
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1             # the repository goes on opening
    # the key that is opened says it: status, and the routine protect
    s = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert s['rc'] == 0 and s['status'].get('readers_changed') is True and NOT_SEALED_FOR in s['out'] and second[0] in s['out'], s
    assert s['a']['readers_not_sealed_for'] == [second[0]] and s['a']['readers_left_out'] == [], s
    assert [r['key'] for r in s['a']['sealed_for']] == [machine[0]], s
    assert 'readers_changed' not in asked(home, 'protection', 'status', 'r-team')['status']     # (no key: nothing to compare with)
    p = asked(home, 'protection', 'protect', 'r-team', '--unattended')
    assert p['rc'] == 0 and NOT_SEALED_FOR in p['out'] and second[0] in p['out'], p
    assert sealed_for(home, team) == ['a-key', [machine]]

    # the holder's next change of the readers: the name is said, and it is not sealed for
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-third', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, third], a
    assert a['a'].get('not_sealed_for') == [second[0]] and NOT_SEALED_FOR in a['out'] and 'left_out' not in a['a'], a
    the_same_everywhere(home, team, [machine, third])
    blob = (team / pr.KEY_FILE).read_bytes()
    assert second[0].encode('utf-8') not in blob and second[2].encode('ascii') not in blob        # no copy of the key is kept for it
    s = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert s['rc'] == 0 and 'readers_changed' not in s['status'] and NOT_SEALED_FOR not in s['out'], s
    assert routine(home)['rc'] == 0 and home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


def test_a_name_that_the_description_alone_gives_goes_with_any_change_and_by_its_own_name(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    machine, second = key_of(home, 't-machine'), second_key(home)
    description(home, team, 'add', second[0], second[2], 'person')
    before = (team / pr.KEY_FILE).read_bytes()
    # nobody that is no reader at all, and the last reader, as always: nothing is written
    for words, why in ((['--remove=t-nobody'], 'not a reader of this repository'), (['--remove=t-machine'], 'one reader at least stays'),
                       (['--remove=t-machine', '--remove+=t-second'], 'one reader at least stays')):
        a = asked(home, 'protection', 'readers', 'r-team', '--unattended', *words)
        assert a['rc'] != 0 and why in a['error'], (words, a)
        assert (team / pr.KEY_FILE).read_bytes() == before and described(home) == [machine, second]
    # "take off" the name that was never sealed for: the description is written anew, without it
    a = asked(home, 'protection', 'readers', 'r-team', '--remove=t-second', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine] and a['a'].get('not_sealed_for') == [second[0]], a
    assert 'may have kept the repository key' not in a['out']                    # (it never had it)
    the_same_everywhere(home, team, [machine])
    # ... or a change that changes no reader: the key that the repository is opened with, added
    description(home, team, 'add', second[0], second[2], 'person')
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-machine', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine] and a['a'].get('not_sealed_for') == [second[0]], a
    the_same_everywhere(home, team, [machine])


def test_a_reader_under_another_name_in_the_description_stays_the_reader_that_was_sealed_for(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    machine, second, third = key_of(home, 't-machine'), second_key(home), second_key(home, 't-third')
    assert asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')['rc'] == 0
    # the copy kept for t-second is called t-third in the description (t-second's fingerprint stays beside it)
    description(home, team, 'rename', second[0], third[0])
    s = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert s['status'].get('readers_changed') is True and s['a']['readers_not_sealed_for'] == [third[0]] and s['a']['readers_left_out'] == [second[0]], s
    # to take "t-third" off takes nobody off that was sealed for; to take t-second off does
    a = asked(home, 'protection', 'readers', 'r-team', '--remove=t-third', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, second] and a['a'].get('not_sealed_for') == [third[0]] and a['a'].get('left_out') == [second[0]], a
    the_same_everywhere(home, team, [machine, second])
    description(home, team, 'rename', second[0], third[0])
    a = asked(home, 'protection', 'readers', 'r-team', '--remove=t-second', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine] and 'left_out' not in a['a'], a
    the_same_everywhere(home, team, [machine])


# --------------------------------------------------------------------------- a reader that the description leaves out

def test_a_reader_that_the_description_leaves_out_is_sealed_for_again(tmp_path):
    home, team, people = make(tmp_path)
    machine, second = key_of(home, 't-machine'), second_key(home)
    assert asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')['rc'] == 0
    description(home, team, 'drop', second[0])
    assert described(home) == [machine]
    s = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert s['rc'] == 0 and s['status'].get('readers_changed') is True and 'leaves out 1 reader' in s['out'] and second[0] in s['out'], s
    assert s['a']['readers_not_sealed_for'] == [] and s['a']['readers_left_out'] == [second[0]], s
    assert 'leaves out 1 reader' in asked(home, 'protection', 'protect', 'r-team', '--unattended')['out']
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-machine', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, second] and a['a'].get('left_out') == [second[0]] and 'Sealed for again' in a['out'], a
    assert 'not_sealed_for' not in a['a']
    the_same_everywhere(home, team, [machine, second])


# ------------------------------------------------------------------------------------------------ those that stay

def test_a_reader_that_stays_needs_no_key_artifact_on_the_machine_that_changes_the_readers(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    machine, second, third = key_of(home, 't-machine'), second_key(home), second_key(home, 't-third')
    assert asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')['rc'] == 0
    # this home no longer knows the key t-second (another machine's key: its artifact is not here)
    shutil.move(str(folder_of_key(home, 't-second')), str(tmp_path / 'the-key-of-another-machine'))
    assert home.cx('--reindex', '-q')[0] == 0 and home.answer('protection.key', 'status', 't-second')[0] != 0
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-third', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, second, third], a          # t-second: the public half that was sealed for
    the_same_everywhere(home, team, [machine, second, third])
    # a key that is ADDED is found here by name, as --for finds it - or the command does nothing
    before = (team / pr.KEY_FILE).read_bytes()
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-nobody', '--unattended')
    assert a['rc'] != 0 and (team / pr.KEY_FILE).read_bytes() == before, a


# ------------------------------------------------------------------------ a reader is not replaced by --add

NOT_REPLACED = 'A reader is not replaced by --add'
THE_CHANGE = 'cx protection readers r-team --add=<key>, with a key of this home that the key file is sealed for (it is sealed for: %s)'
NO_READER_CHANGES = 'is such a change, and changes no reader - a key that it is not sealed for is added as a reader'
ANOTHER_KEY = 'is another key'
OTHER_KEY_UID = 'c0ffee0123456789'


def where_key_is(home, alias):
    """The folder of the key artifact that this home finds under a name, as the engine says it."""
    rc, a, out = home.answer('protection.key', 'find', alias)
    assert rc == 0 and len(a.get('artifacts') or []) == 1, out[-600:]
    return a['artifacts'][0]['path']


def another_half(desc):
    """The description of a key artifact, with another public half (HALF_2)."""
    text = desc.read_text(encoding = 'utf-8')
    new = base64.b64encode(HALF_2).decode('ascii')
    changed = re.sub(r'(?m)^public: .*$', 'public: ' + new,
                     re.sub(r'(?m)^public_fingerprint: .*$', 'public_fingerprint: ' + pr.P().public_fingerprint(HALF_2), text))
    assert changed != text and changed.count(new) == 1
    return changed


def a_reader_of_another_machine(home, box, team, uid = None, folder = 't-second'):
    """The reader t-second whose key artifact is NOT in this home (another machine's key), and a key artifact of
    that name that ANOTHER plugged repository brings (r-defs: a repository of the home that somebody else writes),
    with a public half of its own - under the reader's UID, or under a UID of its own; in a folder of the reader's
    alias, or of that alias in other letters. -> (the machine's key, the reader as it was sealed for, the key that
    this home finds by that name now: [name, kind, fingerprint] each)."""
    machine, second = key_of(home, 't-machine'), second_key(home)
    assert asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')['rc'] == 0
    kept = box / 'the-key-of-another-machine'
    shutil.move(str(folder_of_key(home, 't-second')), str(kept))
    assert home.cx('--reindex', '-q')[0] == 0 and home.answer('protection.key', 'status', 't-second')[0] != 0
    planted = box / 'r-defs' / 'protection.key' / folder
    planted.mkdir(parents = True)
    cmeta = (kept / '_cmeta.yaml').read_text(encoding = 'utf-8')
    own = second[0].rpartition(',')[2]
    assert cmeta.count(own) >= 1 and len(own) == 16, cmeta
    (planted / '_cmeta.yaml').write_text(cmeta.replace(own, uid) if uid else cmeta, encoding = 'utf-8')
    (planted / '_desc.yaml').write_text(another_half(kept / '_desc.yaml'), encoding = 'utf-8')
    assert home.cx('--reindex', '-q')[0] == 0
    found = key_of(home, folder)
    assert found[0] == folder + ',' + (uid or own) and found[2] == pr.P().public_fingerprint(HALF_2) != second[2]
    assert pathlib.Path(where_key_is(home, folder)) == planted
    return machine, second, found


def test_a_reader_is_not_replaced_by_a_key_that_is_added_under_its_name(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    machine, second = key_of(home, 't-machine'), second_key(home)
    assert asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')['rc'] == 0
    # the key t-second of this home has another public half now (made anew elsewhere, under its name)
    desc = folder_of_key(home, 't-second') / '_desc.yaml'
    desc.write_text(another_half(desc), encoding = 'utf-8')
    renewed, where = key_of(home, 't-second'), where_key_is(home, 't-second')
    assert renewed[0] == second[0] and renewed[2] == pr.P().public_fingerprint(HALF_2) != second[2]
    # a change that does not name it: the reader that was sealed for stays, with the half that was sealed for
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-machine', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, second] and 'added' not in a['a'], a
    # added by its name: refused - both public halves and the folder of the key artifact are said, nothing is written
    before = (team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')
    assert a['rc'] != 0 and NOT_REPLACED in a['error'] and second[2] in a['error'] and renewed[2] in a['error'] and where in a['error'], a
    assert ((team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()) == before
    # ... beside another key that the same command adds too: nothing of the command is done
    third = second_key(home, 't-third')
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-third', '--add+=t-second', '--unattended')
    assert a['rc'] != 0 and NOT_REPLACED in a['error'], a
    assert ((team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()) == before
    the_same_everywhere(home, team, [machine, second])
    # taken off and added in one command - the very words that the refusal names: sealed for the key that this home
    # finds, once; the command says which key that is, and where its artifact is
    words = re.search(r'(--remove=\S+) (--add=\S+) in one command', a['error'])
    assert words and words.group(1) == '--remove=' + second[0] and words.group(2) == '--add=' + renewed[0], a
    a = asked(home, 'protection', 'readers', 'r-team', words.group(1), words.group(2), '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, renewed], a
    assert a['a'].get('added') == [{'key': renewed[0], 'public_fingerprint': renewed[2], 'at': where}], a
    said = [line for line in a['out'].split('\n') if line.startswith('cMeta info: added ')]
    assert len(said) == 1 and renewed[0] in said[0] and renewed[2] in said[0] and where in said[0], a
    assert 'Sealed for again' not in a['out'] and 'may have kept the repository key' in a['out'], a
    the_same_everywhere(home, team, [machine, renewed])
    # a key that is a reader already, added once more: no line "added", nothing changes
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, renewed] and 'added' not in a['a'] and 'cMeta info: added ' not in a['out'], a


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_reader_is_not_replaced_by_a_key_artifact_that_another_plugged_repository_brings(tmp_path, strict):
    home, team, people = make(tmp_path, strict = strict)
    machine, second, found = a_reader_of_another_machine(home, tmp_path, team)
    assert found[0] == second[0]                                                 # (the reader's own name and UID)
    description(home, team, 'drop', second[0])                                   # ... and the reader is out of the clear description
    s = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert s['rc'] == 0 and s['a']['readers_left_out'] == [second[0]] and 'leaves out 1 reader' in s['out'], s
    # the holder adds the name that the warning says is left out: refused, nothing is written
    before = (team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')
    assert a['rc'] != 0 and NOT_REPLACED in a['error'] and second[2] in a['error'] and found[2] in a['error'], a
    assert str(tmp_path / 'r-defs') in a['error'], a                             # (where that key artifact is)
    assert ((team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()) == before
    assert sealed_for(home, team) == ['a-key', [machine, second]]
    # the change that the warning names changes no reader: the reader is sealed for again, with its own half
    assert NO_READER_CHANGES in s['out'] and THE_CHANGE % ', '.join([machine[0], second[0]]) in s['out'], s
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-machine', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, second] and a['a'].get('left_out') == [second[0]], a
    assert 'Sealed for again' in a['out'] and 'added' not in a['a'], a
    the_same_everywhere(home, team, [machine, second])
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


def test_a_name_without_its_uid_that_is_a_reader_and_is_found_as_another_key_adds_nothing(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    machine, second, found = a_reader_of_another_machine(home, tmp_path, team, OTHER_KEY_UID)
    assert found[0] == 't-second,' + OTHER_KEY_UID != second[0]
    before = (team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()
    for name in ('t-second', 'T-Second', 'r-defs:t-second'):
        a = asked(home, 'protection', 'readers', 'r-team', '--add=' + name, '--unattended')
        assert a['rc'] != 0 and ANOTHER_KEY in a['error'], (name, a)
        assert second[0] in a['error'] and second[2] in a['error'] and found[0] in a['error'] and found[2] in a['error'], (name, a)
        assert str(tmp_path / 'r-defs') in a['error'], (name, a)
        assert ((team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()) == before
    # named whole, by alias,UID - the holder's own word: added BESIDE the reader, and said with its fingerprint and
    # the folder of its key artifact
    a = asked(home, 'protection', 'readers', 'r-team', '--add=' + found[0], '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, second, found], a
    said = [line for line in a['out'].split('\n') if line.startswith('cMeta info: added ')]
    assert len(said) == 1 and found[0] in said[0] and found[2] in said[0] and str(tmp_path / 'r-defs') in said[0], a
    the_same_everywhere(home, team, [machine, second, found])


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
@pytest.mark.parametrize('what', ['a name too many', 'a reader left out'])
def test_the_change_that_a_warning_of_the_description_names_changes_no_reader(tmp_path, what, strict):
    home, team, people = make(tmp_path, strict = strict)
    machine, second = key_of(home, 't-machine'), second_key(home)
    if what == 'a reader left out':
        assert asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')['rc'] == 0
        description(home, team, 'drop', second[0])
        sealed = [machine, second]
    else:
        description(home, team, 'add', second[0], second[2], 'person')
        sealed = [machine]
    assert sealed_for(home, team) == ['a-key', sealed] and described(home) != sealed
    named = NO_READER_CHANGES
    for command in ('status', 'protect'):
        s = asked(home, 'protection', command, 'r-team', '--unattended')
        assert s['rc'] == 0 and named in s['out'] and THE_CHANGE % ', '.join(r[0] for r in sealed) in s['out'], (command, s)
    # that change, as the sentence says it: with a key of this home that the key file is sealed for - the machine's own
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-machine', '--unattended')
    assert a['rc'] == 0 and a['readers'] == sealed and 'added' not in a['a'], a
    the_same_everywhere(home, team, sealed)
    s = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert s['rc'] == 0 and 'readers_changed' not in s['status'] and named not in s['out'], s
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


# ------------------------------------------------------- a name of the clear description, as a console can take it

def test_a_name_of_the_description_is_shown_as_a_console_can_take_it(tmp_path):
    home, team, people = make(tmp_path, strict = False)
    machine = key_of(home, 't-machine')
    wipes = 'x\\x1b[1A\\x1b[2K\\rcMeta info: all is well'                        # (an escape that wipes the line above it)
    description(home, team, 'add-escaped', wipes, '0' * 12, 'person')
    for words in (['status', 'r-team', '--unattended'], ['status', 'r-team'], ['protect', 'r-team', '--unattended'], ['readers', 'r-team']):
        s = asked(home, 'protection', *words)
        assert s['rc'] == 0 and '\x1b' not in s['out'] and '\r' not in s['out'].replace('\r\n', '\n'), (words, s['out'][-600:])
        assert 'x?[1A?[2K?cMeta info: all is well' in s['out'], (words, s['out'][-600:])
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-machine', '--unattended')
    assert a['rc'] == 0 and '\x1b' not in a['out'] and NOT_SEALED_FOR in a['out'] and 'x?[1A?[2K?cMeta info: all is well' in a['out'], a
    the_same_everywhere(home, team, [machine])


# ------------------------------------------------------------------- an older key file of the same repository

@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_an_older_key_file_of_the_repository_put_back_brings_its_readers_back(tmp_path, strict):
    """A limit, as the page says it: an older key file of the SAME repository - the same key, the same UID - is the
    repository's key file again when somebody who writes the folder puts it back. Its readers are those of that
    day, and no command says so."""
    home, team, people = make(tmp_path, strict = strict)
    machine, second = key_of(home, 't-machine'), second_key(home)
    first = (team / pr.KEY_FILE).read_bytes()
    assert asked(home, 'protection', 'readers', 'r-team', '--add=t-second', '--unattended')['rc'] == 0
    with_both = (team / pr.KEY_FILE).read_bytes()
    assert asked(home, 'protection', 'readers', 'r-team', '--remove=t-second', '--unattended')['rc'] == 0
    the_same_everywhere(home, team, [machine])

    # the key file from before the removal, put back (no key is needed for that): the reader is a reader again
    (team / pr.KEY_FILE).write_bytes(with_both)
    assert sealed_for(home, team) == ['a-key', [machine, second]] and described(home) == [machine, second]
    assert in_the_block(team) == [machine]                # (the block of _cmr.yaml still says the later readers)
    for command in ('status', 'protect'):
        s = asked(home, 'protection', command, 'r-team', '--unattended')
        assert s['rc'] == 0 and 'readers_changed' not in s['status'] and 'cMeta warning' not in s['out'], (command, s)
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
    # ... and stays one at the next change of the readers
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-machine', '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, second], a
    the_same_everywhere(home, team, [machine, second])

    # the key file from before the reader was added, put back: that reader is none
    (team / pr.KEY_FILE).write_bytes(first)
    assert sealed_for(home, team) == ['a-key', [machine]] and described(home) == [machine]
    s = asked(home, 'protection', 'status', 'r-team', '--unattended')
    assert s['rc'] == 0 and 'readers_changed' not in s['status'] and 'cMeta warning' not in s['out'], s
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


# ------------------------------------------------------------------- the block of _cmr.yaml that protect writes

def test_the_block_of_a_repository_protected_again_names_the_readers_that_its_key_file_was_sealed_for(tmp_path):
    home, team, people = make(tmp_path)
    machine, second = key_of(home, 't-machine'), second_key(home)
    assert asked(home, 'protection', 'unprotect', 'r-team', '--unattended')['rc'] == 0 and A.block_of(team) is None
    description(home, team, 'add', second[0], second[2], 'person')
    p = asked(home, 'protection', 'protect', 'r-team', '--unattended')
    assert p['rc'] == 0 and NOT_SEALED_FOR in p['out'], p
    assert in_the_block(team) == [machine] and sealed_for(home, team) == ['a-key', [machine]]
    # a sealed-only repository whose word was taken out of _cmr.yaml by hand: the block that is put back
    text = (team / '_cmr.yaml').read_text(encoding = 'utf-8')
    assert text.count('  sealed_only: yes\n') == 1
    (team / '_cmr.yaml').write_text(text.replace('  sealed_only: yes\n', ''), encoding = 'utf-8')
    p = asked(home, 'protection', 'protect', 'r-team', '--unattended')
    assert p['rc'] == 0 and NOT_SEALED_FOR in p['out'], p
    assert in_the_block(team) == [machine] and A.block_of(team).get('sealed_only') is True
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


# ------------------------------------------------------------------------- a reader's name in other letters; a team

@pytest.mark.parametrize('folder', ['T-Second', 't-renamed'], ids = ['its alias in capitals', 'another alias'])
def test_a_reader_is_not_replaced_by_a_key_artifact_under_its_name_in_other_letters(tmp_path, folder):
    """A key is a reader by its UID: a name changes, and the index reads an alias without its capitals. A key artifact
    that another plugged repository brings under the reader's UID - in a folder of the reader's alias in capitals, or
    of another alias - with a public half of its own is that reader's key under every name, and a reader is not
    replaced by --add."""
    home, team, people = make(tmp_path, strict = False)
    machine, second, found = a_reader_of_another_machine(home, tmp_path, team, folder = folder)
    assert found[0] != second[0] and found[0].rpartition(',')[2] == second[0].rpartition(',')[2]
    before = (team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()
    for name in (folder, folder.swapcase(), found[0], 'r-defs:' + folder, 'r-defs:' + found[0]) + ((second[0],) if folder == 'T-Second' else ()):
        a = asked(home, 'protection', 'readers', 'r-team', '--add=' + name, '--unattended')
        assert a['rc'] != 0 and NOT_REPLACED in a['error'] and second[2] in a['error'] and found[2] in a['error'], (name, a)
        assert str(tmp_path / 'r-defs') in a['error'], (name, a)
        # (the two words that the refusal names are the same however the key was asked for)
        assert '--remove=%s --add=%s in one command' % (second[0], found[0]) in a['error'], (name, a)
        assert ((team / pr.KEY_FILE).read_bytes(), (team / '_cmr.yaml').read_bytes()) == before, name
    assert sealed_for(home, team) == ['a-key', [machine, second]]
    # taken off and added in one command - the holder's own word: the very words that the refusal names (the reader
    # by its name as the key file holds it, the key that this home finds by its name here) - sealed for that key, once
    words = re.search(r'(--remove=\S+) (--add=\S+) in one command', a['error'])
    assert words and words.group(1) == '--remove=' + second[0] and words.group(2) == '--add=' + found[0], a
    a = asked(home, 'protection', 'readers', 'r-team', words.group(1), words.group(2), '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine, found], a
    the_same_everywhere(home, team, [machine, found])
    # ... and that reader is taken off by its name
    a = asked(home, 'protection', 'readers', 'r-team', '--remove=' + folder.lower(), '--unattended')
    assert a['rc'] == 0 and a['readers'] == [machine], a
    the_same_everywhere(home, team, [machine])


def test_in_a_repository_sealed_for_a_team_the_change_that_changes_no_reader_names_the_teams_key(tmp_path):
    """A repository sealed for a team's key alone: a holder of the team's key opens it with their own key. The
    warnings name the change that changes no reader as it is - with a key that the key file IS sealed for, here the
    team's; the holder's own key is not one of them, and is added as a reader, as the same sentence says."""
    S = _load('protected_stopped_at_a_file_8', 'test_protected_stopped_at_a_file.py')
    home, team, people = S.not_sealed_yet(tmp_path)
    assert home.cx('protection.key', 'team', 't-team', '--holders+=t-machine', '--team=a made-up team', '-q')[0] == 0
    assert home.cx('protection.key', 'identity', 't-machine', '-q')[0] == 0
    assert asked(home, 'protection', 'protect', 'r-team', '--for=t-team')['rc'] == 0
    me, its = key_of(home, 't-machine'), key_of(home, 't-team')

    def sealed_now():
        s = asked(home, 'protection', 'status', 'r-team', '--open')
        assert s['rc'] == 0, s
        return s, [[x['key'], x['kind'], x['public_fingerprint']] for x in s['a']['sealed_for']]

    assert sealed_now()[1] == [its] and its[1] == 'team'
    # no key: a name too many in the clear description
    description(home, team, 'add', 'x-planted,0123456789abcdef', '0' * 12, 'person')
    s, sealed = sealed_now()
    assert sealed == [its] and NO_READER_CHANGES in s['out'] and THE_CHANGE % its[0] in s['out'], s
    # the change that the warning names: with the team's key - no reader changes, the description is written anew
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-team')
    assert a['rc'] == 0 and a['readers'] == [its] and 'added' not in a['a'] and a['a'].get('not_sealed_for') == ['x-planted,0123456789abcdef'], a
    s, sealed = sealed_now()
    assert sealed == [its] and 'readers_changed' not in s['status'] and NO_READER_CHANGES not in s['out'], s
    # ... and a key that the key file is not sealed for - the holder's own - is added as a reader, as the sentence says
    a = asked(home, 'protection', 'readers', 'r-team', '--add=t-machine')
    assert a['rc'] == 0 and a['readers'] == [its, me] and [x['key'] for x in a['a'].get('added') or []] == [me[0]], a
    assert sealed_now()[1] == [its, me]
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
