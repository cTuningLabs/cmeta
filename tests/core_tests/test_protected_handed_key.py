"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

A key that a program hands with a call (the control word `protection_keys` of a request) is taken as it is: the
engine does not compare it with the repository's key file, nor with what the machine remembers. What a call is
answered that hands, under a repository's UID, a key that is NOT that repository's (docs/protected-repositories.md,
"A program"):

  - a protected repository that is not sealed-only: the names of its artifacts and the clear part of each meta; a
    file read and the `update` of a sealed artifact are refused; an `add` writes a NEW artifact sealed with the
    handed key, which the repository's own key does not open (`cx protection status`: `not_opening`);
  - a sealed-only repository: its lists show nothing and nothing opens, as for a call with no key - and its `add`
    is refused (in a category without an index too: test_protected_clear_part.py).

In both, nothing that WAS in the repository is changed or gone, and a holder reads and writes it as before. In
both, such a call counts as one that may see the repository's folders - a sentence that names a folder names it to
that call as to a holder -, and a key that opens nothing does not make a folder of the repository count as gone:
where the sealed meta does not open for a call, WHICH artifact the folder holds is read from the clear part of its
meta - for a pair of one UID in two folders, for a category's `reindex` and for an index run; a holder's too, for a
folder whose sealed meta the repository's own key does not open. (Where the sealed meta opens and the clear part
beside it was changed, a call with the key reads the sealed whole and a call without it the clear part: the last
story.) The word itself is a program's: a command line that spells it is refused.

Throwaway keys and made-up names only; the key that is handed is 32 random bytes in the form of a key, made in the
process that hands it and never printed. Every command is a process of its own, in a cMeta home of its own.

    python -m pytest test_protected_handed_key.py -q -p no:cacheprovider
"""

import base64
import hashlib
import importlib.util
import json
import os
import pathlib

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


T = _load('protected_repository_helpers_h', 'test_protected_repository.py')

SHELF_UID = '1b2c3d4e5f607182'
NOT_ITS_KEY = 'does not open with the key of its repository'

HANDS = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr

cm = CMeta()
pr.home_of(cm)
uid, shelf = sys.argv[1], sys.argv[2]
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
made = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')
out = {'the machine holds the key': uid in real, 'the made-up key is another one': made != real.get(uid),
       'the made-up key has the form of a key': bool(pr.GENERATED.match(made))}


def call(keys, **p):
    p['con'] = False
    p[pr.WORD] = dict(keys)
    r = cm.access(p)
    said = {'return': r.get('return'), 'error': str(r.get('error') or '')[:300]}
    if 'artifacts' in r:
        said['artifacts'] = sorted(str(a['cmeta_ref_parts'].get('artifact_alias')) for a in r['artifacts'])
    if isinstance(r.get('cmeta'), dict):
        said['words of the meta'] = sorted(r['cmeta'])
    return said


wrong = {uid: made}
out['find'] = call(wrong, category = 'demo.note', command = 'find')
out['load'] = call(wrong, category = 'demo.note', command = 'load', arg1 = 'alpha')
out['update'] = call(wrong, category = 'demo.note', command = 'update', arg1 = 'alpha', meta = {'more': 'a made-up word'})
before = pr.set_keys(wrong)
try:
    out['a file read'] = 'read %d bytes' % len(pr.read_bytes(os.path.join(shelf, 'demo.note', 'alpha', '_desc.yaml')))
except Exception as e:
    out['a file read'] = {'refused': type(e).__name__, 'says': str(e)[:300]}
finally:
    pr.set_keys(before)
out['add'] = call(wrong, category = 'demo.note', command = 'add', arg1 = 'r-shelf:delta', meta = {'name': 'Delta (made up)'})
out['find, after the add'] = call(wrong, category = 'demo.note', command = 'find')
out['the holder: find'] = call(real, category = 'demo.note', command = 'find')
out['the holder: load'] = call(real, category = 'demo.note', command = 'load', arg1 = 'alpha')
out['no key: find'] = call({}, category = 'demo.note', command = 'find')
print('HANDS ' + json.dumps(out))
'''


def hashes(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(pathlib.Path(root).rglob('*')) if p.is_file()}


@pytest.mark.parametrize('kind', ['protected', 'sealed-only'])
def test_a_call_that_hands_a_key_which_is_not_the_repositorys(tmp_path, kind):
    home = T.Home(tmp_path / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    plain, shelf = tmp_path / 'r-open', tmp_path / 'r-shelf'
    T.write(plain / '_cmr.yaml', 'artifact: r-open,0a1b2c3d4e5f6071\ncategory: %s\n' % T.REPO_CATEGORY)
    T.write(shelf / '_cmr.yaml', 'artifact: r-shelf,%s\ncategory: %s\nname: a made-up shelf\n' % (SHELF_UID, T.REPO_CATEGORY))
    T.write(plain / 'category' / 'demo.note' / '_cmeta.yaml',
            "artifact: demo.note,2c3d4e5f60718293\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % T.CATEGORY_CATEGORY)
    T.write(plain / 'category' / 'demo.note' / 'api' / 'v1.py', T.CATEGORY_CODE)
    for folder in (plain, shelf):
        assert home.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    for where, alias, name in (('r-shelf', 'alpha', 'Alpha note'), ('r-open', 'gamma', 'Gamma note')):
        rc, out = home.cx('demo.note', 'add', '%s:%s' % (where, alias), '--meta.name=%s (made up)' % name, '-q')
        assert rc == 0, out[-300:]
    T.write(shelf / 'demo.note' / 'alpha' / '_desc.yaml', 'text: a made-up description of alpha\n')
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    rc, out = home.cx(*(['protection', 'protect', 'r-shelf', '--for=t-machine'] + (['--sealed_only'] if kind == 'sealed-only' else []) + ['-q']))
    assert rc == 0, out[-300:]

    before = hashes(shelf)
    rc, out = home.run(['-c', HANDS, SHELF_UID, str(shelf)])
    lines = [l for l in out.splitlines() if l.startswith('HANDS ')]
    assert rc == 0 and lines, out[-1500:]
    said = json.loads(lines[-1][6:])
    after = hashes(shelf)
    new = sorted(set(after) - set(before))
    assert said['the machine holds the key'] and said['the made-up key is another one'] and said['the made-up key has the form of a key'], said

    # nothing that WAS in the repository is changed or gone, and a call with the repository's key reads as before
    assert sorted(p for p in before if after.get(p) != before[p]) == [], said
    assert said['the holder: load']['return'] == 0 and 'name' in said['the holder: load']['words of the meta'], said
    assert said['no key: find']['artifacts'] == ['gamma'], said

    if kind == 'protected':
        # the names, and the clear part of each meta - nothing that is sealed
        assert said['find']['artifacts'] == ['alpha', 'gamma'], said
        assert said['load']['return'] == 0 and 'name' not in said['load']['words of the meta'], said
        assert said['update']['return'] not in (0, None) and NOT_ITS_KEY in said['update']['error'], said
        assert isinstance(said['a file read'], dict) and NOT_ITS_KEY in said['a file read']['says'], said
        # an `add` writes a NEW artifact, sealed with the handed key: the repository's own key does not open it
        assert said['add']['return'] == 0 and new and all(p.startswith('demo.note/delta/') for p in new), (said, new)
        assert said['find, after the add']['artifacts'] == ['alpha', 'delta', 'gamma'], said
        rc, r = home.answer('protection', 'status', 'r-shelf', '--unattended')
        assert (r.get('status') or {}).get('not_opening') == 1, r.get('status')
    else:
        # a sealed-only repository lists nothing for such a call and opens nothing, as for a call with no key, and
        # refuses its `add`
        assert said['find']['artifacts'] == ['gamma'] and said['find, after the add']['artifacts'] == ['gamma'], said
        assert said['load']['return'] not in (0, None) and said['update']['return'] not in (0, None), said
        assert isinstance(said['a file read'], dict), said
        assert said['add']['return'] not in (0, None) and 'sealed list' in said['add']['error'] and new == [], (said, new)
        rc, r = home.answer('protection', 'status', 'r-shelf', '--unattended')
        assert (r.get('status') or {}).get('not_opening') == 0, r.get('status')

    # afterwards the holder's own command line reads and writes what was there, as before
    assert 'alpha' in home.found('demo.note', auto = True)
    rc, r = home.answer('demo.note', 'load', 'alpha', auto = True)
    assert rc == 0 and 'name' in (r.get('cmeta') or {}), r.get('error')
    rc, r = home.answer('demo.note', 'update', 'alpha', '--meta.more=a-made-up-word-of-the-holder', '-q', auto = True)
    assert rc == 0, r.get('error')


# ------------------------------------------------- such a key where one UID is in two folders, and at an index run

U = _load('protected_one_uid_helpers_h', 'test_protected_one_uid_two_folders.py')

ORDERS = pytest.mark.parametrize('order', [('r-team', 'r-open'), ('r-open', 'r-team')], ids = ['the protected repository first', 'the plain repository first'])
KINDS = pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])

TOLD = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr

uid, team = sys.argv[1], sys.argv[2]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
made = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')
out = {'the machine holds the key': team in real, 'the made-up key is another one': made != real.get(team),
       'the made-up key has the form of a key': bool(pr.GENERATED.match(made))}


def call(keys, **p):
    p['con'] = False
    p[pr.WORD] = dict(keys)
    r = cm.access(p)
    arts = [a for a in (r.get('artifacts') or []) if isinstance(a, dict)]
    return {'return': r.get('return'), 'error': str(r.get('error') or ''),
            'aliases': sorted(str((a.get('cmeta_ref_parts') or {}).get('artifact_alias')) for a in arts),
            'paths': sorted(str(a.get('path')) for a in arts if a.get('path')),
            'pairs': [{'kept': str(x.get('kept')), 'left_out': str(x.get('left_out'))} for x in (r.get('pairs_not_answered') or [])]}


# (the holder is asked last: what it is answered says whether the calls before it moved anything)
for who, keys in (('no key', {}), ('a made-up key', {team: made}), ('the holder', real)):
    out[who] = {'find': call(keys, category = 'demo.person', command = 'find'),
                'load <UID>': call(keys, category = 'demo.person', command = 'load', arg1 = uid),
                'reindex r-open:p1': call(keys, category = 'demo.person', command = 'reindex', arg1 = 'r-open:p1')}
print('TOLD ' + json.dumps(out))
'''


def told(home, script, mark, *words):
    rc, said = home.run(['-c', script] + list(words))
    lines = [l for l in said.splitlines() if l.startswith(mark + ' ')]
    assert rc == 0 and lines, said[-1500:]
    return json.loads(lines[-1][len(mark) + 1:])


@KINDS
@ORDERS
def test_a_key_that_is_not_the_repositorys_does_not_make_its_folder_count_as_gone_where_one_uid_is_in_two_folders(tmp_path, order, strict):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = U.planted_in(nobody, folders, uid)
    o = told(nobody, TOLD, 'TOLD', uid, U.TEAM_UID)
    assert o['the machine holds the key'] and o['the made-up key is another one'] and o['the made-up key has the form of a key'], o
    nokey, wrong, right = o['no key'], o['a made-up key'], o['the holder']

    def names(answer):                                   # (whether an answer says the folder of the protected artifact)
        texts = [answer['error']] + answer['paths'] + [x[side] for x in answer['pairs'] for side in ('kept', 'left_out')]
        return any(str(real) in t for t in texts)

    # a call with no key is told that folder nowhere
    assert not [what for what, a in nokey.items() if names(a)], nokey

    if order[0] == 'r-team':
        # the index keeps the protected artifact: a category's reindex of the planted folder is refused for the
        # made-up key as for the holder, and names the folder to both - to a call with no key it names none
        for who in (wrong, right):
            a = who['reindex r-open:p1']
            assert a['return'] not in (0, None) and 'which still exists' in a['error'] and names(a), a
        assert 'a folder that this call may not see' in nokey['reindex r-open:p1']['error'], nokey['reindex r-open:p1']
    else:
        # the index keeps the planted folder: the pair counts for the made-up key as for the holder - the lookup
        # that names it is refused and names both folders, a lookup of many leaves the two out and says so
        for who in (wrong, right):
            a = who['load <UID>']
            assert a['return'] not in (0, None) and U.TWO_FOLDERS in a['error'] and names(a) and str(planted) in a['error'], a
            assert [pathlib.Path(x['left_out']) for x in who['find']['pairs']] == [real], who['find']
            assert not [p for p in who['find']['paths'] if pathlib.Path(p) in (real, planted)], who['find']
        assert 'a folder that this call may not see' in nokey['load <UID>']['error'], nokey['load <UID>']

    # the lists: a sealed-only repository lists nothing for the made-up key, as for no key; a protected repository
    # that is not sealed-only shows it the names
    if strict:
        assert wrong['find']['aliases'] == nokey['find']['aliases'] == ['v1'], (wrong['find'], nokey['find'])
    else:
        assert 'p2' in wrong['find']['aliases'] and 'p2' not in nokey['find']['aliases'], (wrong['find'], nokey['find'])

    # ... and nothing of the index moved: the holder, who was asked last, is answered the protected artifact where
    # the index keeps it, and the index keeps the folder that it kept. (`cx repo duplicates` and the index run of a
    # repository name both folders to a call without the key too)
    if order[0] == 'r-team':
        assert right['load <UID>']['return'] == 0 and [p for p in right['find']['paths'] if pathlib.Path(p) == real], right
        assert not [p for p in right['find']['paths'] if pathlib.Path(p) == planted], right['find']
    d, said = U.pair_of(nobody, uid)
    kept, left = (real, planted) if order[0] == 'r-team' else (planted, real)
    assert pathlib.Path(d['kept']) == kept and pathlib.Path(d['left_out']) == left, d
    rc, out = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert str(real) in out and str(planted) in out, out[-600:]


RUNS = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr

uid, team = sys.argv[1], sys.argv[2]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
made = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')
out = {'the machine holds the key': team in real, 'the made-up key is another one': made != real.get(team)}
r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': 'r-team', 'con': False, pr.WORD: {team: made}})
out['the index run'] = [r.get('return'), str(r.get('error') or '')[:300]]
r = cm.repos.find_in_index('demo.person', None, only_uids = True, skip_uids = True)
record = ((r.get('index') or {}).get(cm.repos.KEY_INDEX_UIDS) or {}).get(uid) or {}
out['the record'] = {'path': str(record.get('path') or ''), 'words of its meta': sorted(record.get('cmeta') or {})}
r = cm.access({'category': 'demo.person', 'command': 'find', 'con': False, pr.WORD: dict(real)})
out['the holder finds'] = sorted(str((a.get('cmeta_ref_parts') or {}).get('artifact_alias')) for a in r.get('artifacts') or [])
# (the clear part as it lies on the disk is read for a folder of a protected repository, and for no other)
out['the clear part of the protected folder'] = sorted(pr.clear_meta_on_disk(os.path.join(sys.argv[3], '_cmeta.json')) or {})
out['the clear part of a plain folder'] = pr.clear_meta_on_disk(os.path.join(sys.argv[4], '_cmeta.json'))
print('RUNS ' + json.dumps(out))
'''


@KINDS
def test_an_index_run_by_a_call_whose_key_is_not_the_repositorys_keeps_its_artifacts_in_the_index(tmp_path, strict):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    real = folders['r-team'] / 'demo.person' / 'p1'
    plain = folders['r-open'] / 'demo.person' / 'v1'
    assert (real / '_cmeta.json').is_file() and (plain / '_cmeta.json').is_file()
    o = told(nobody, RUNS, 'RUNS', uid, U.TEAM_UID, str(real), str(plain))
    assert o['the machine holds the key'] and o['the made-up key is another one'], o
    assert 'artifact' in o['the clear part of the protected folder'] and 'name' not in o['the clear part of the protected folder'], o
    assert o['the clear part of a plain folder'] is None, o

    assert o['the index run'][0] == 0, o['the index run']
    # the record of the index is there, with the clear part of the meta alone - as after an index run with no key
    assert pathlib.Path(o['the record']['path']) == real and 'artifact' in o['the record']['words of its meta'], o['the record']
    assert 'name' not in o['the record']['words of its meta'], o['the record']
    assert o['the holder finds'] == ['p1', 'p2', 'v1'], o
    # ... and afterwards a command line of the holder loads the artifact, and one without the key finds nothing of it
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and U.same(a['paths'], real) and a['names'] == [U.REAL], a
    assert U.asked(nobody, 'demo.person', 'find')['names'] == [U.VISITOR]


CHANGES = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr

team = sys.argv[1]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
made = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')
out = {'the machine holds the key': team in real, 'the made-up key is another one': made != real.get(team)}


def call(keys, **p):
    p['con'] = False
    p[pr.WORD] = dict(keys)
    r = cm.access(p)
    return {'return': r.get('return'), 'error': str(r.get('error') or '')[:300],
            'aliases': sorted(str((a.get('cmeta_ref_parts') or {}).get('artifact_alias')) for a in r.get('artifacts') or [])}


out['move'] = call({team: made}, category = 'demo.person', command = 'move', arg1 = 'p2', arg2 = 'p9')
out['the holder finds, after the move'] = call(real, category = 'demo.person', command = 'find')['aliases']
out['delete'] = call({team: made}, category = 'demo.person', command = 'delete', arg1 = 'p2', force = True)
out['the holder finds, after the delete'] = call(real, category = 'demo.person', command = 'find')['aliases']
print('CHANGES ' + json.dumps(out))
'''


@KINDS
def test_what_a_call_whose_key_is_not_the_repositorys_moves_and_deletes(tmp_path, strict):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    other = folders['r-team'] / 'demo.person' / 'p2'
    before = hashes(folders['r-team'])
    o = told(nobody, CHANGES, 'CHANGES', U.TEAM_UID)
    after = hashes(folders['r-team'])
    assert o['the machine holds the key'] and o['the made-up key is another one'], o

    # a move is refused in both kinds, and changes nothing
    assert o['move']['return'] not in (0, None) and o['the holder finds, after the move'] == ['p1', 'p2', 'v1'], o
    assert not (folders['r-team'] / 'demo.person' / 'p9').exists()

    if strict:
        # a sealed-only repository names nothing to such a call: nothing is deleted
        assert o['delete']['return'] not in (0, None) and after == before, (o['delete'], sorted(set(before) - set(after)))
        assert o['the holder finds, after the delete'] == ['p1', 'p2', 'v1'], o
    else:
        # a protected repository that is not sealed-only shows it the names: its delete removes the artifact that
        # it names, as whoever writes the folder can - and nothing else of the repository
        assert o['delete']['return'] == 0 and not other.exists(), o['delete']
        assert sorted(p for p in before if p not in after) == sorted(p for p in before if p.startswith('demo.person/p2/')), sorted(set(before) - set(after))
        assert sorted(p for p in after if after[p] != before.get(p)) == [], 'something else changed'
        assert o['the holder finds, after the delete'] == ['p1', 'v1'], o


def test_a_command_line_that_spells_the_word_of_a_handed_key_is_refused(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = True)
    made_up = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')       # (32 random bytes in the form of a key)
    refused = 'a key is not a word of a command line'
    in_a_file = tmp_path / 'words.json'
    in_a_file.write_text(json.dumps({'protection_keys': {U.TEAM_UID: made_up}}), encoding = 'utf-8')

    for who in (nobody, holder):
        for words in (['--protection_keys.%s=%s' % (U.TEAM_UID, made_up)], ['--protection-keys.%s=%s' % (U.TEAM_UID, made_up)],
                      ['--protection_keys=' + made_up], ['--protection_keys'], ['@' + str(in_a_file)]):
            rc, a, said = who.answer('demo.person', 'find', *words)
            shown = said.replace(made_up, '<the made-up key>')
            assert rc != 0 and refused in said, (words[0][:20], shown[-400:])
            # (nothing was looked up: the answer names no artifact)
            assert not a.get('artifacts') and U.VISITOR not in said, shown[-400:]
            # (the refusal does not repeat what was typed)
            assert made_up not in said, shown[-400:]

    # ... and the same command without the word answers as it did
    assert U.asked(nobody, 'demo.person', 'find')['names'] == [U.VISITOR]
    assert U.asked(holder, 'demo.person', 'find')['names'] == sorted([U.OTHER, U.REAL, U.VISITOR])


WHO = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr

team, who, root = sys.argv[1], sys.argv[2], sys.argv[3]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
made = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')
keys = {'no key': {}, 'a key that is not the repository\\'s': {team: made}, 'the holder': dict(real)}[who]
out = {'the machine holds the key': team in real, 'the made-up key is another one': made != real.get(team)}
r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': 'r-team', 'con': False, pr.WORD: keys})
out['the index run'] = [r.get('return'), str(r.get('error') or '')[:300]]
r = cm.repos.find_in_index('demo.person', None, only_uids = True, skip_uids = True)
records = (r.get('index') or {}).get(cm.repos.KEY_INDEX_UIDS) or {}
inside = os.path.normcase(os.path.abspath(root)) + os.sep
out['the records'] = sorted([uid, os.path.relpath(str(x.get('path')), root).replace(os.sep, '/'), sorted(x.get('cmeta') or {})]
                            for uid, x in records.items() if os.path.normcase(os.path.abspath(str(x.get('path') or ''))).startswith(inside))
print('WHO ' + json.dumps(out))
'''


@KINDS
def test_a_folder_whose_sealed_meta_does_not_open_is_in_the_index_by_its_clear_part_whoever_runs_the_index(tmp_path, strict):
    # where the sealed meta of a folder does not open for a call, which artifact the folder holds is in the clear
    # part - for a holder too. Two folders that somebody who writes the repository's folder and holds no key can
    # make there - one with a clear meta alone, one whose sealed meta the repository's own key does not open - are
    # in the index by their clear part after a run with no key, with a key that is not the repository's, and with
    # its key: the records are the same after each. (The story changes no clear part of an artifact that opens.)
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    team = folders['r-team']
    p2 = team / 'demo.person' / 'p2'
    clear, old = (p2 / '_cmeta.json').read_text(encoding = 'utf-8'), U.uid_of(p2)
    assert clear.count('"' + old + '"') == 1, clear[:200]
    for alias, new, shut in (('x-clear', 'aaaaaaaaaaaaaa01', False), ('x-shut', 'aaaaaaaaaaaaaa02', True)):
        folder = team / 'demo.person' / alias
        folder.mkdir()
        (folder / '_cmeta.json').write_text(clear.replace('"' + old + '"', '"' + new + '"'), encoding = 'utf-8')
        if shut:
            (folder / '_cmeta.sealed.fpk').write_bytes(b'made-up bytes under the name of a sealed meta\n')

    seen = []
    for who in ('no key', 'a key that is not the repository\'s', 'the holder', 'no key'):
        o = told(nobody, WHO, 'WHO', U.TEAM_UID, who, str(team))
        assert o['the machine holds the key'] and o['the made-up key is another one'], o
        assert o['the index run'][0] == 0, (who, o['the index run'])
        seen.append((who, o['the records']))

    first = seen[0][1]
    # (the set-up: the four folders are in it, each with the clear part of its meta alone)
    assert [r[1] for r in sorted(first, key = lambda r: r[1])] == ['demo.person/p1', 'demo.person/p2', 'demo.person/x-clear', 'demo.person/x-shut'], first
    assert all('artifact' in r[2] and 'name' not in r[2] for r in first), first
    assert {r[1]: r[0] for r in first}['demo.person/x-shut'] == 'aaaaaaaaaaaaaa02', first
    for who, records in seen[1:]:
        assert records == first, 'the index after a run by %s is another one: %r' % (who, records)

    # ... and nothing that is sealed opens by it: the holder who asks for one of the two folders is answered its clear
    # part where the repository shows its names, and nothing of it where a sealed list says what counts
    for alias, new in (('x-clear', 'aaaaaaaaaaaaaa01'), ('x-shut', 'aaaaaaaaaaaaaa02')):
        a = U.asked(holder, 'demo.person', 'load', new)
        if strict:
            assert a['rc'] != 0 and not a['paths'], (alias, a)
        else:
            assert a['rc'] == 0 and U.same(a['paths'], team / 'demo.person' / alias) and a['names'] == [], (alias, a)
    assert sorted(U.asked(holder, 'demo.person', 'find', '--tags=real')['names']) == sorted([U.REAL, U.OTHER])


CHANGED = r'''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr

team, root = sys.argv[1], sys.argv[2]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
st = pr.status(root, real[team])
print('CHANGED ' + json.dumps({k: len(v) for k, v in st.items() if isinstance(v, list)}))
'''


@KINDS
def test_a_clear_part_changed_beside_a_sealed_meta_that_opens_moves_no_record_for_a_call_without_the_key(tmp_path, strict):
    # Somebody who writes the repository's folder and holds no key changes the line `artifact:` in the clear part
    # of a meta; the sealed whole beside it is as it was, and opens. On a machine that remembers the repository
    # the record STANDS for a call without the key: the index keeps the folder under the UID of the sealed whole,
    # as a holder's run reads it. The limit that stays, and that the page says: a call that hands a key which is
    # NOT the repository's, in a repository that is not sealed-only, reads the line from the clear part, and the
    # index keeps the folder under that until a holder's run. A call without the key is answered nothing of the
    # artifact, either way.
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    team = folders['r-team']
    p2 = team / 'demo.person' / 'p2'
    clear, own, new = (p2 / '_cmeta.json').read_text(encoding = 'utf-8'), U.uid_of(p2), 'aaaaaaaaaaaaaa03'
    assert clear.count('"' + own + '"') == 1 and (p2 / '_cmeta.sealed.fpk').is_file(), clear[:200]
    (p2 / '_cmeta.json').write_text(clear.replace('"' + own + '"', '"' + new + '"'), encoding = 'utf-8')

    def load(who, u):
        return U.asked(who, 'demo.person', 'load', u)

    def nothing(a):
        return a['rc'] != 0 and not a['paths'] and not a['names']

    for who, reads in (('no key', own), ('a key that is not the repository\'s', own if strict else new), ('the holder', own), ('no key', own)):
        o = told(nobody, WHO, 'WHO', U.TEAM_UID, who, str(team))
        assert o['the machine holds the key'] and o['the made-up key is another one'], o
        assert o['the index run'][0] == 0, (who, o['the index run'])
        kept = {r[1]: r[0] for r in o['the records']}
        assert sorted(kept) == ['demo.person/p1', 'demo.person/p2'] and kept['demo.person/p2'] == reads, (who, kept)
        under, other = load(holder, reads), load(holder, own if reads == new else new)

        if strict:
            # a sealed-only repository, whose list vouches for the clear part of every meta, answers nobody for it
            assert nothing(under) and nothing(other), (who, under, other)
        else:
            # the holder is answered the artifact, whole, under the UID that the index keeps - and not under the other
            assert under['rc'] == 0 and U.same(under['paths'], p2) and under['names'] == [U.OTHER], (who, under)
            assert nothing(other), (who, other)

        assert nothing(load(nobody, own)) and nothing(load(nobody, new)), who

    counts = told(nobody, CHANGED, 'CHANGED', U.TEAM_UID, str(team))
    # (the sealed list names the clear part of each meta under the artifact's UID: a clear part with another UID is one
    # that it does not vouch for; where there is no list, nothing counts it)
    assert (counts.get('meta_not_vouched') or 0) == (1 if strict else 0) and not counts.get('meta_changed'), counts
