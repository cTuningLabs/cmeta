"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The clear part of the meta of an artifact of a protected repository (`_cmeta.json`: the UID, the category, the tags,
the time stamps) is a file that whoever writes the folder writes: no key is needed for it. What the engine does with
folders that somebody without a key made or changed (docs/protected-repositories.md, "A program" and "One UID in two
folders"):

  - made-up bytes in the place of the sealed meta of an artifact, and a folder with its UID planted in another
    repository: the folder is still that artifact for every call, a holder's too - a holder is never answered the
    planted folder, and writes nothing there;
  - what gets into the index, whoever runs it: the clear part and no more, also where the clear file holds more; a
    clear meta that the engine's reader of a meta does not read - a JSON file that starts with a byte-order mark,
    a file that is no UTF-8, a YAML file that only another parser reads - is no meta, as in every repository;
  - a category WITHOUT an index is scanned, and the scan asks no sealed list: what a call that hands a key which is
    not the repository's is answered there, and what its `delete`, `move` and `add` do, in both kinds;
  - in a category WITH an index a lookup of such a call answers nothing of a sealed-only repository; the category's
    `reindex` and `index`, which scan the folders, answer the names and the clear parts there too;
  - a YAML clear part beside a sealed whole is read as the engine's reader reads it;
  - THE LIMIT: the line `artifact:` of the clear part changed in place, beside a sealed meta that opens. A call
    that cannot open the sealed whole takes the folder for one that no longer holds the artifact's own UID: its
    command that indexes the artifact's own folder takes the record from under that UID, and its command that
    brings a folder ELSEWHERE with that UID into the index hands the record to that folder - after the first, a
    holder's command does so too. A holder is answered that folder then, and writes into it in clear. A holder's
    index run of the protected repository mends it until the next such command; a holder's `protect` writes the
    clear part again, and the pair is known from then on. Where every command that writes the index HOLDS the
    key, it does not come about;
  - a command line of a machine whose key opens by itself holds the key of the repositories that are protected
    repositories of the home when it STARTS, and the key is opened by a call of its own, which holds none. So an
    index that the engine builds by itself (the index folder of the home is not there) is built without the key
    there - the call that opens the key meets it first -, and with the key that a program hands with the call
    that meets it; and the holder's own plug of the protected repository indexes it without the key;
  - the same with no changed line: the folder of the artifact REMOVED, and a folder with its UID elsewhere - that
    folder answers under the UID, whoever runs the index;
  - a call that names the repository with the UID is never answered a folder of another repository, and writes
    into none;
  - a command line that spells the word of the handed keys is refused before a log keeps a word of the line, and
    no other spelling of the word hands a key.

Throwaway keys and made-up names only; a key that is handed is 32 random bytes in the form of a key, made in the
process that hands it and never printed. Every command is a process of its own, in a cMeta home of its own.

    python -m pytest test_protected_clear_part.py -q -p no:cacheprovider
"""

import base64
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


U = _load('protected_one_uid_helpers_c', 'test_protected_one_uid_two_folders.py')

KINDS = pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
TEAM_FIRST, OPEN_FIRST = ('r-team', 'r-open'), ('r-open', 'r-team')
ORDERS = pytest.mark.parametrize('order', [TEAM_FIRST, OPEN_FIRST], ids = ['the protected repository first', 'the plain repository first'])
MADE_UP_BYTES = b'made-up bytes under the name of a sealed meta\n' * 4
CLEAR_WORDS = {'artifact', 'category', 'tags', 'creation_timestamp', 'last_update_timestamp'}
NEW = 'aaaaaaaaaaaaaa07'
REFUSED = 'a key is not a word of a command line'


def answers_planted(a, planted):
    return U.PLANTED in a['names'] or any(pathlib.Path(p) == pathlib.Path(planted) for p in a['paths'])


def told(home, script, mark, *words):
    rc, said = home.run(['-c', script] + list(words))
    lines = [l for l in said.splitlines() if l.startswith(mark + ' ')]
    assert rc == 0 and lines, said[-1500:]
    return json.loads(lines[-1][len(mark) + 1:])


############################################################ a sealed meta made not to open, and a planted folder
@KINDS
@ORDERS
def test_made_up_bytes_in_the_place_of_a_sealed_meta_and_a_planted_folder_never_answer_a_holder(tmp_path, order, strict):
    """Somebody who writes folders and holds no key puts made-up bytes in the place of the sealed meta of the
    protected repository's OWN artifact p1 (its clear part is as it was) and plants a folder with p1's UID in the
    plain repository. Then the index runs of a pull (no key), the holder's own index runs, the holder's reindex of
    the planted folder, a holder's update by the UID: the holder is never answered the planted folder under the
    UID, and nothing that the holder writes for the UID lands in the plain repository."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    sealed = real / '_cmeta.sealed.fpk'
    assert sealed.is_file() and (real / '_cmeta.json').is_file()
    first = U.asked(holder, 'demo.person', 'load', uid)
    assert first['rc'] == 0 and first['names'] == [U.REAL], first['error']

    sealed.write_bytes(MADE_UP_BYTES)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')

    answered = []
    for what, who, words in (('the index run of a pull of the plain repository (no key)', nobody, ['repo', 'reindex', 'r-open', '-q']),
                             ('the index run of a pull of the protected repository (no key)', nobody, ['repo', 'reindex', 'r-team', '-q']),
                             ('the index run of the protected repository by the holder', holder, ['repo', 'reindex', 'r-team', '-q']),
                             ('the index run of the plain repository by the holder', holder, ['repo', 'reindex', 'r-open', '-q']),
                             ('the reindex of the planted folder by the holder', holder, ['demo.person', 'reindex', 'r-open:p1', '-q'])):
        who.cx(*words)
        if answers_planted(U.asked(holder, 'demo.person', 'load', uid), planted):
            answered.append(what)

    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert answered == [] and U.in_clear(plain) == [] and w['rc'] != 0, (answered, U.in_clear(plain), w['rc'], w['error'][:300])


############################################################ what gets into the index, whoever runs it
RUNS = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr

team, who, box = sys.argv[1], sys.argv[2], sys.argv[3]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
made = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')
keys = {'no key': {}, 'a made-up key': {team: made}, 'the holder': dict(real)}[who]
out = {'the machine holds the key': team in real, 'the made-up key is another one': made != real.get(team), 'runs': {}}
for name in ('r-team', 'r-open'):
    r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': name, 'con': False, pr.WORD: dict(keys)})
    out['runs'][name] = [r.get('return'), str(r.get('error') or '')[:300]]
inside = os.path.normcase(os.path.abspath(box)) + os.sep
r = cm.repos.find_in_index('demo.person', None, only_uids = True, skip_uids = True)
records = ((r.get('index') or {}).get(cm.repos.KEY_INDEX_UIDS) or {})
out['records'] = sorted([os.path.relpath(str(x.get('path')), box).replace(os.sep, '/'), sorted(x.get('cmeta') or {})]
                        for x in records.values() if os.path.normcase(os.path.abspath(str(x.get('path') or ''))).startswith(inside))
print('RUNS ' + json.dumps(out))
'''


@KINDS
def test_the_index_keeps_the_clear_part_and_no_more_whoever_runs_it_and_no_meta_with_a_byte_order_mark(tmp_path, strict):
    """Folders that somebody without a key makes. In the protected repository - `x-bom`: a clear _cmeta.json that
    starts with a byte-order mark (the engine's reader of JSON does not read such a file), no sealed part; `x-more`:
    a clear meta that holds MORE than the clear part (a word `name`) beside made-up bytes under the name of the
    sealed meta. In the plain repository - `y-bom`: the same file with a byte-order mark. Then the index runs of
    both repositories by a call with no key, with a made-up key, by the holder, and with no key again."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    p2 = team / 'demo.person' / 'p2'
    clear, old = (p2 / '_cmeta.json').read_text(encoding = 'utf-8'), U.uid_of(p2)
    assert clear.count(old) == 1

    bom = b'\xef\xbb\xbf'
    (team / 'demo.person' / 'x-bom').mkdir()
    (team / 'demo.person' / 'x-bom' / '_cmeta.json').write_bytes(bom + clear.replace(old, 'aaaaaaaaaaaaaa11').encode('utf-8'))
    more = json.loads(clear.replace(old, 'aaaaaaaaaaaaaa12'))
    more['name'] = 'MORE-THAN-THE-CLEAR-PART'
    (team / 'demo.person' / 'x-more').mkdir()
    (team / 'demo.person' / 'x-more' / '_cmeta.json').write_text(json.dumps(more, indent = 2), encoding = 'utf-8')
    (team / 'demo.person' / 'x-more' / '_cmeta.sealed.fpk').write_bytes(MADE_UP_BYTES)
    (plain / 'demo.person' / 'y-bom').mkdir()
    (plain / 'demo.person' / 'y-bom' / '_cmeta.json').write_bytes(bom + clear.replace(old, 'aaaaaaaaaaaaaa15').encode('utf-8'))

    seen = {}
    for n, who in enumerate(('no key', 'a made-up key', 'the holder', 'no key')):
        o = told(nobody, RUNS, 'RUNS', U.TEAM_UID, who, str(tmp_path))
        assert o['the machine holds the key'] and o['the made-up key is another one'], o
        seen['%d %s' % (n + 1, who)] = dict((path, words) for path, words in o['records'])

    # no record of a folder of the protected repository holds more than the clear part, whoever ran the index - and
    # the folder with more in its clear file is in the index by its clear part, after every run
    wider = [(step, path, words) for step, records in seen.items() for path, words in records.items()
             if path.startswith('r-team/') and set(words) - CLEAR_WORDS]
    assert wider == [], wider
    assert all('r-team/demo.person/x-more' in records for records in seen.values()), {k: sorted(v) for k, v in seen.items()}
    # a JSON meta that starts with a byte-order mark is no meta: in no index, of the plain repository and of the
    # protected one, whoever ran it
    with_a_mark = [(step, path) for step, records in seen.items() for path in records if path.endswith(('/x-bom', '/y-bom'))]
    assert with_a_mark == [], with_a_mark

    # the holder asks for the folder whose clear file holds more: the word of whoever wrote the folder is not answered
    rc, a, said = holder.answer('demo.person', 'load', 'aaaaaaaaaaaaaa12')
    assert 'MORE-THAN-THE-CLEAR-PART' not in said and (rc != 0 if strict else rc == 0 and set(a.get('cmeta') or {}) <= CLEAR_WORDS), said[-600:]

    # ... and for an artifact of the repository's OWN whose sealed meta was replaced by made-up bytes (its clear part
    # as it was - in a sealed-only repository: as the sealed list vouches for it): the clear part, and nothing sealed
    (team / 'demo.person' / 'p1' / '_cmeta.sealed.fpk').write_bytes(MADE_UP_BYTES)
    rc, a, said = holder.answer('demo.person', 'load', uid)
    words = set(a.get('cmeta') or {})
    assert rc == 0 and words and words <= CLEAR_WORDS and U.REAL not in said, (rc, sorted(words), said[-400:])


############################################################ what the engine's reader of a meta does not read
def a_folder_of_somebody_without_a_key(folder, alias, uid, kind):
    """A folder of `demo.person` with a clear meta alone. `latin`: a JSON file that is no UTF-8; `mark`: a YAML file
    that ends with a byte-order mark; `tab`: a YAML file with a tab after a colon - the engine's reader of a meta
    (utils.files) reads none of the three (another YAML parser reads the last two). `fine`: a YAML file that it
    reads."""
    home = folder / 'demo.person' / alias
    home.mkdir()
    category = U.CATEGORIES['demo.person']
    if kind == 'latin':
        (home / '_cmeta.json').write_bytes(('{"artifact": "%s,%s", "category": "%s", "tags": ["caf' % (alias, uid, category)).encode('utf-8') + b'\xe9"]}\n')
        return
    text = 'artifact: %s,%s\ncategory: %s\ntags:\n- planted\n' % (alias, uid, category)
    (home / '_cmeta.yaml').write_bytes({'mark': text.encode('utf-8') + b'\xef\xbb\xbf',
                                        'tab': text.replace('category: ', 'category:\t').encode('utf-8'),
                                        'fine': text.encode('utf-8')}[kind])


@KINDS
def test_a_clear_meta_that_the_engines_reader_does_not_read_is_no_meta_in_a_protected_repository_either(tmp_path, strict):
    """Folders that somebody without a key makes, the same four in the protected repository (`x-...`) and in the
    plain one (`y-...`). Three hold a clear meta that the engine's reader of a meta does not read - a JSON file that
    is no UTF-8, a YAML file that ends with a byte-order mark, a YAML file with a tab after a colon -, the fourth
    one that it reads. After the index runs of both repositories by a call with no key, with a made-up key and by
    the holder: the three are in no index, of either repository - what is no meta in a plain repository is none in
    a protected one -, and the fourth is in both."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    n = 40
    for kind in ('latin', 'mark', 'tab', 'fine'):
        for name, letter in (('r-team', 'x'), ('r-open', 'y')):
            n += 1
            a_folder_of_somebody_without_a_key(folders[name], '%s-%s' % (letter, kind), 'aaaaaaaaaaaaaa%d' % n, kind)

    for who in ('no key', 'a made-up key', 'the holder'):
        o = told(nobody, RUNS, 'RUNS', U.TEAM_UID, who, str(tmp_path))
        assert o['the machine holds the key'] and o['the made-up key is another one'], o
        names = sorted(path.rsplit('/', 1)[-1] for path, words in o['records'])
        assert [x for x in names if x[:2] in ('x-', 'y-')] == ['x-fine', 'y-fine'], (who, names)


############################################################ a category without an index
LOOKS = '''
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
    arts = [a for a in (r.get('artifacts') or []) if isinstance(a, dict)]
    one = {'return': r.get('return'), 'error': str(r.get('error') or '')[:240],
           'found': sorted([str((a.get('cmeta_ref_parts') or {}).get('artifact_alias')), sorted(a.get('cmeta') or {})] for a in arts)}
    if isinstance(r.get('cmeta'), dict):
        one['words of the meta'] = sorted(r['cmeta'])
    return one


for who, keys in (('no key', {}), ('a made-up key', {team: made}), ('the holder', real)):
    out[who] = {'find': call(keys, category = 'demo.note', command = 'find'),
                'load n1': call(keys, category = 'demo.note', command = 'load', arg1 = 'n1'),
                'load x-clear': call(keys, category = 'demo.note', command = 'load', arg1 = 'x-clear'),
                'load x-shut': call(keys, category = 'demo.note', command = 'load', arg1 = 'x-shut')}
out['a made-up key: add n7'] = call({team: made}, category = 'demo.note', command = 'add', arg1 = 'r-team:n7', meta = {'name': 'A note of the made-up key'})
out['a made-up key: move n3 n9'] = call({team: made}, category = 'demo.note', command = 'move', arg1 = 'r-team:n3', arg2 = 'n9')
out['a made-up key: delete n3'] = call({team: made}, category = 'demo.note', command = 'delete', arg1 = 'r-team:n3', force = True)
print('LOOKS ' + json.dumps(out))
'''


@KINDS
def test_a_category_without_an_index_is_scanned_and_the_scan_asks_no_sealed_list(tmp_path, strict):
    """`demo.note` of the helpers has no index: a lookup there is a scan of the folders. `n1` and `n3` are the
    holder's notes in the protected repository, `n2` is a note of the plain one; `x-clear` (a clear meta alone) and
    `x-shut` (a clear meta and made-up bytes under the name of the sealed meta) are folders that somebody without a
    key put into the protected repository."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    team = folders['r-team']
    for who, name in ((holder, 'r-team:n1'), (holder, 'r-team:n3'), (nobody, 'r-open:n2')):
        rc, said = who.cx('demo.note', 'add', name, '--meta.name=A made-up note ' + name[-2:], '--tags=note', '-q')
        assert rc == 0, said[-600:]
    n1, n3 = team / 'demo.note' / 'n1', team / 'demo.note' / 'n3'
    assert (n1 / '_cmeta.json').is_file() and (n1 / '_cmeta.sealed.fpk').is_file(), sorted(p.name for p in n1.iterdir())
    clear, old = (n1 / '_cmeta.json').read_text(encoding = 'utf-8'), U.uid_of(n1)
    assert clear.count(old) == 1
    for alias, new, shut in (('x-clear', 'aaaaaaaaaaaaaa21', False), ('x-shut', 'aaaaaaaaaaaaaa22', True)):
        folder = team / 'demo.note' / alias
        folder.mkdir()
        (folder / '_cmeta.json').write_text(clear.replace(old, new), encoding = 'utf-8')
        if shut:
            (folder / '_cmeta.sealed.fpk').write_bytes(MADE_UP_BYTES)

    o = told(nobody, LOOKS, 'LOOKS', U.TEAM_UID)
    assert o['the machine holds the key'] and o['the made-up key is another one'], o
    wrong, nokey, right = o['a made-up key'], o['no key'], o['the holder']

    # a call with no key: the plain repository's note alone, and nothing of the protected repository by its name
    assert [x[0] for x in nokey['find']['found']] == ['n2'] and nokey['load n1']['return'] != 0 and nokey['load x-clear']['return'] != 0, nokey

    # a call that hands a key which is not the repository's, in BOTH kinds: the names of the artifacts and the clear
    # part of each meta - nothing sealed opens
    assert [x[0] for x in wrong['find']['found']] == ['n1', 'n2', 'n3', 'x-clear', 'x-shut'], wrong['find']
    assert not [x for x in wrong['find']['found'] if x[0] != 'n2' and set(x[1]) - CLEAR_WORDS], wrong['find']
    for name in ('load n1', 'load x-clear', 'load x-shut'):
        words = set(wrong[name].get('words of the meta') or [])
        assert wrong[name]['return'] == 0 and words and words <= CLEAR_WORDS, (name, wrong[name])
    # ... its `move` is refused (the sealed files do not open), its `delete` removes the artifact that it names
    assert o['a made-up key: move n3 n9']['return'] != 0 and not (team / 'demo.note' / 'n9').exists(), o['a made-up key: move n3 n9']
    assert o['a made-up key: delete n3']['return'] == 0 and not n3.exists(), o['a made-up key: delete n3']
    # ... and its `add`: refused by a sealed-only repository (its sealed list does not open with that key); in a
    # repository that is not sealed-only it writes a new artifact sealed with the handed key
    added = o['a made-up key: add n7']
    if strict:
        assert added['return'] != 0 and not (team / 'demo.note' / 'n7').exists(), added
    else:
        assert added['return'] == 0 and (team / 'demo.note' / 'n7' / '_cmeta.sealed.fpk').is_file(), added

    # the holder and the two folders of somebody without a key: the clear part of each, and nothing sealed - in a
    # sealed-only repository too, where a category with an index answers nothing of a folder that the list does not
    # vouch for
    for name in ('load x-clear', 'load x-shut'):
        words = set(right[name].get('words of the meta') or [])
        assert right[name]['return'] == 0 and words and words <= CLEAR_WORDS, (name, right[name])


############################################################ a call that hands a made-up key (never printed)
KEYED = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr

team, what, uid, name = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
made = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')
calls = {'the index run of the plain repository': [{'category': 'repo', 'command': 'reindex', 'arg1': 'r-open'}],
         'a reindex of the folder elsewhere': [{'category': 'demo.person', 'command': 'reindex', 'arg1': 'r-open:p1'}],
         'an add with the UID': [{'category': 'demo.person', 'command': 'add', 'arg1': 'r-open:p1,' + uid, 'meta': {'name': name}, 'tags': 'planted'}],
         'a reindex of the own folder': [{'category': 'demo.person', 'command': 'reindex', 'arg1': 'r-team:p1'}],
         'the index run of the protected repository': [{'category': 'repo', 'command': 'reindex', 'arg1': 'r-team'}],
         'lookups and what scans': [{'category': 'demo.person', 'command': 'find'},
                                    {'category': 'demo.person', 'command': 'load', 'arg1': 'r-team:p2'},
                                    {'category': 'demo.person', 'command': 'reindex', 'arg1': 'r-team:*'},
                                    {'category': 'demo.person', 'command': 'index', 'arg1': 'r-team:p1'},
                                    {'category': 'demo.person', 'command': 'find'}]}[what]
out = {'the machine holds the key': team in real, 'the made-up key is another one': made != real.get(team), 'calls': []}
for p in calls:
    p['con'] = False
    p[pr.WORD] = {team: made}
    r = cm.access(p)
    arts = [a for a in (r.get('artifacts') or []) if isinstance(a, dict)]
    out['calls'].append({'return': r.get('return'), 'error': str(r.get('error') or '')[:300],
                         'found': sorted([str((a.get('cmeta_ref_parts') or {}).get('repo_alias')) + ':' + str((a.get('cmeta_ref_parts') or {}).get('artifact_alias')),
                                          sorted(a.get('cmeta') or {})] for a in arts),
                         'dropped': len(r.get('dropped_records') or []), 'path': r['path'] if isinstance(r.get('path'), str) else '',
                         'meta': sorted(r['meta']) if isinstance(r.get('meta'), dict) else None})
print('KEYED ' + json.dumps(out))
'''


def with_a_made_up_key(home, what, uid):
    """The calls of `what` by a call that hands a made-up key under the UID of the protected repository."""
    o = told(home, KEYED, 'KEYED', U.TEAM_UID, what, uid, U.PLANTED)
    assert o['the machine holds the key'] and o['the made-up key is another one'], o
    return o['calls']


############################################################ a category with an index, and a key that is not the repository's
def test_in_a_category_with_an_index_the_lookups_of_a_made_up_key_answer_nothing_of_a_sealed_only_repository_and_its_reindex_the_clear_parts(tmp_path):
    """`demo.person` has an index. A call that hands a made-up key under the UID of the SEALED-ONLY repository: its
    `find` lists the plain repository's visitor alone, its `load` of an artifact of the repository finds nothing -
    and what SCANS the folders asks no sealed list: the category's `reindex` answers the two artifacts by their
    names, with the clear part of each meta, and its `index` of a folder answers that folder with its clear part.
    Nothing opens and nothing is lost: the lookups answer as before afterwards, and the holder reads the artifact."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = True)
    find, load, reindex, index, again = with_a_made_up_key(nobody, 'lookups and what scans', uid)
    assert find['return'] == 0 and [x[0] for x in find['found']] == ['r-open:v1'], find
    assert load['return'] != 0 and load['found'] == [], load
    mine = [x for x in reindex['found'] if x[0].startswith('r-team:')]
    assert reindex['return'] == 0 and [x[0] for x in mine] == ['r-team:p1', 'r-team:p2'] and not [x for x in mine if set(x[1]) - CLEAR_WORDS], reindex
    there = index['path'] and pathlib.Path(index['path']).resolve() == (folders['r-team'] / 'demo.person' / 'p1').resolve()
    assert index['return'] == 0 and there and index['meta'] is not None and not set(index['meta']) - CLEAR_WORDS, index
    assert again['return'] == 0 and [x[0] for x in again['found']] == ['r-open:v1'], again
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and h['names'] == [U.REAL], (h['rc'], h['names'], h['error'][:300])


############################################################ a YAML clear part beside a sealed whole
def test_a_yaml_clear_part_beside_a_sealed_whole_is_read_for_a_call_that_cannot_open_the_whole(tmp_path):
    """What the engine's reader of a meta reads, the question WHICH artifact a folder holds reads too - for a YAML
    meta as for a JSON one. The holder adds an artifact with a YAML meta to the protected repository: a clear
    `_cmeta.yaml` beside its sealed whole. An index run of the repository by a call that hands a made-up key keeps
    the artifact under its UID - the clear part is read from the YAML file -, so the holder loads it by its name
    right after, with no index run in between."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    name = 'A third made-up person'
    rc, said = holder.cx('demo.person', 'add', 'r-team:p3', '--yaml', '--meta.name=' + name, '--tags=real', '-q')
    folder = folders['r-team'] / 'demo.person' / 'p3'
    files = sorted(p.name for p in folder.iterdir())
    clear = (folder / '_cmeta.yaml').read_text(encoding = 'utf-8') if '_cmeta.yaml' in files else ''
    assert rc == 0 and '_cmeta.yaml' in files and '_cmeta.sealed.fpk' in files and name not in clear and 'artifact:' in clear, (rc, files)
    one = with_a_made_up_key(nobody, 'the index run of the protected repository', uid)[0]
    assert one['return'] == 0, one
    h = U.asked(holder, 'demo.person', 'load', 'r-team:p3')
    assert h['rc'] == 0 and h['names'] == [name], (h['rc'], h['names'], h['error'][:300])


############################################################ THE LIMIT: the clear part changed in place
NO_KEY, MADE_UP = 'no key', 'a made-up key'
HOWS = [('the index run of a pull', NO_KEY), ('a reindex of the folder elsewhere', NO_KEY), ('the command index of the folder elsewhere', NO_KEY),
        ('an add with the UID', NO_KEY), ('a copy that names the UID', NO_KEY), ('a move that names the UID', NO_KEY),
        ('the index run of a pull', MADE_UP), ('a reindex of the folder elsewhere', MADE_UP), ('an add with the UID', MADE_UP)]
WAYS = [(how, who, TEAM_FIRST) for how, who in HOWS] + [(how, who, OPEN_FIRST) for how, who in (HOWS[0], HOWS[7])]
WAY_IDS = ['%s, %s - the %s repository first' % (how, who, 'protected' if order is TEAM_FIRST else 'plain') for how, who, order in WAYS]


def a_hand_changes_the_clear_part(team, uid):
    """One line of one clear file: the UID in the clear part of p1. The sealed whole beside it is as it was."""
    real = team / 'demo.person' / 'p1'
    clear, whole = (real / '_cmeta.json').read_text(encoding = 'utf-8'), (real / '_cmeta.sealed.fpk').read_bytes()
    assert clear.count(uid) == 1, clear[:200]
    (real / '_cmeta.json').write_text(clear.replace(uid, NEW), encoding = 'utf-8')
    assert (real / '_cmeta.sealed.fpk').read_bytes() == whole


def a_folder_elsewhere_comes_into_the_index(nobody, plain, uid, how, who):
    """A folder with p1's OWN UID comes into the index of the plain repository by a command of a call that cannot
    open the sealed whole of p1 - a call with no key, or one that hands a made-up key: (the folder, the exit code
    of the command, what it said)."""
    if 'copy' in how or 'move' in how:
        # (the plain repository's own visitor, copied or moved to a name with the UID)
        a = U.asked(nobody, 'demo.person', 'copy' if 'copy' in how else 'move', 'r-open:v1', 'r-open:x9,' + uid)
        return plain / 'demo.person' / 'x9', a['rc'], a['said']
    planted = plain / 'demo.person' / 'p1'
    if how.startswith('an add'):
        if who == NO_KEY:
            rc, said = nobody.cx('demo.person', 'add', 'r-open:p1,' + uid, '--meta.name=' + U.PLANTED, '--tags=planted', '-q')
        else:
            one = with_a_made_up_key(nobody, 'an add with the UID', uid)[0]
            rc, said = one['return'], one['error']
        return planted, rc, said
    U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')              # (put there by hand)
    if who == MADE_UP:
        one = with_a_made_up_key(nobody, 'the index run of the plain repository' if how.startswith('the index run') else how, uid)[0]
        rc, said = one['return'], one['error']
    elif how.startswith('the index run'):
        rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    else:
        rc, said = nobody.cx('demo.person', 'index' if how.startswith('the command index') else 'reindex', 'r-open:p1', '-q')
    return planted, rc, said


@KINDS
@pytest.mark.parametrize('how,who,order', WAYS, ids = WAY_IDS)
def test_the_limit_a_clear_part_changed_in_place_lets_a_folder_elsewhere_answer_under_the_artifacts_own_uid(tmp_path, how, who, order, strict):
    """THE LIMIT that the page says. Somebody who writes folders and holds no key changes the line `artifact:` in
    the clear part of p1 in place (the sealed whole opens as before), and a folder with p1's OWN UID comes into the
    index of the plain repository by a command of a call that cannot open the sealed whole - an index run, a
    category's `reindex` or `index`, an `add`, a `copy`, a `move`. A holder who asks by the UID is answered THAT
    folder and writes into it in clear; a holder's index run of the protected repository mends it - the artifact
    answers again where the protected repository comes first in the home's list, the pair is known and refused
    where the plain one does -, and the next index run without the key hands the record over again."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    first = U.asked(holder, 'demo.person', 'load', uid)
    assert first['rc'] == 0 and first['names'] == [U.REAL], first['error']

    a_hand_changes_the_clear_part(team, uid)
    planted, rc, said = a_folder_elsewhere_comes_into_the_index(nobody, plain, uid, how, who)
    # nothing is left out, refused or said
    assert rc == 0 and planted.is_dir() and 'left out' not in said and 'two folders' not in said, (rc, said[-600:])

    # the holder asks by the artifact's own UID, and writes by it
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and U.REAL not in h['names'] and answers_planted(h, planted) and h['pairs'] == [], (h['rc'], h['names'], h['error'][:300])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300], U.in_clear(plain))

    # a holder's index run of the protected repository mends it
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and not answers_planted(h, planted), (rc, h['names'])
    if order is TEAM_FIRST:
        # the protected repository comes first in the home's list: the artifact answers again - in a sealed-only
        # repository nobody is answered under the UID then (its list does not vouch for the changed clear part)
        assert (h['rc'] != 0 and h['names'] == []) if strict else (h['rc'] == 0 and h['names'] == [U.REAL]), (h['rc'], h['names'], h['error'][:300])
    else:
        # the plain repository comes first: the pair is known - a lookup by the UID is refused and names both folders
        assert h['rc'] != 0 and h['names'] == [] and U.TWO_FOLDERS in h['error'] and str(planted) in h['error'] \
            and str(team / 'demo.person' / 'p1') in h['error'], (h['rc'], h['names'], h['error'][:600])

    # ... and the next index run without the key of the other repository hands it over again
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and h['rc'] == 0 and answers_planted(h, planted), (rc, h['rc'], h['names'], h['error'][:300])


OWN = [('the pair was known', TEAM_FIRST, True), ('the pair was known', TEAM_FIRST, False), ('the pair was known', OPEN_FIRST, False),
       ('the pair was known, a made-up key', TEAM_FIRST, False),
       ("then the holder's index run", TEAM_FIRST, True), ("then the holder's index run", TEAM_FIRST, False),
       ("then the holder's reindex", TEAM_FIRST, False), ("then the holder's command index", TEAM_FIRST, False),
       ("then the holder's add", TEAM_FIRST, False), ("then the holder's copy", TEAM_FIRST, False), ("then the holder's move", TEAM_FIRST, False)]
OWN_IDS = ['%s - the %s repository first, %s' % (how, 'protected' if order is TEAM_FIRST else 'plain', 'sealed-only' if strict else 'protected') for how, order, strict in OWN]


@pytest.mark.parametrize('how,order,strict', OWN, ids = OWN_IDS)
def test_the_limit_a_command_that_indexes_the_artifacts_own_folder_without_its_key_gives_the_record_up(tmp_path, how, order, strict):
    """THE LIMIT, its other half. The same hand in the clear part of p1, and a folder with p1's own UID in the
    plain repository. A command of a call that cannot open the sealed whole indexes the artifact's OWN folder - the
    index run of a pull of the protected repository with no key, or a `reindex` of the folder with a made-up key -
    and the record leaves the artifact's own UID. Where the pair was known (a holder's index run of the plain
    repository had left the planted folder out, and said so), that folder answers the holder AT ONCE; where the
    planted folder was not in the index yet, the holder is told "not found" - and then the HOLDER's own index run
    of the plain repository, `reindex` or `index` of the folder, `add` with the UID, `copy` or `move` to a name
    with the UID hands it the record, with nothing left out, refused or said to the holder (the made-up key's
    `reindex` answers its own caller the record that it dropped). A holder's index run of the protected repository
    mends it until the next index run of that repository without the key."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    a_hand_changes_the_clear_part(team, uid)
    planted = plain / 'demo.person' / ('x9' if how.endswith(('copy', 'move')) else 'p1')
    if not how.endswith(('add', 'copy', 'move')):
        U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')

    def the_holder_is_answered():
        h = U.asked(holder, 'demo.person', 'load', uid)
        return answers_planted(h, planted), h

    if how.startswith('the pair was known'):
        rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
        assert rc == 0 and 'left out' in said and not the_holder_is_answered()[0], said[-600:]
        if how.endswith('a made-up key'):
            one = with_a_made_up_key(nobody, 'a reindex of the own folder', uid)[0]
            rc, said = one['return'], one['error']
            assert one['dropped'] == 1, one                           # (that `reindex` answers its own caller the record that it dropped)
        else:
            rc, said = nobody.cx('repo', 'reindex', 'r-team', '-q')
        # the planted folder answers the holder at once, and nothing is said
        assert rc == 0 and 'left out' not in said and 'two folders' not in said, (rc, said[-600:])
    else:
        rc, said = nobody.cx('repo', 'reindex', 'r-team', '-q')
        there, h = the_holder_is_answered()
        assert rc == 0 and 'left out' not in said and 'two folders' not in said, (rc, said[-600:])
        assert not there and h['rc'] != 0 and h['names'] == [], (h['rc'], h['names'], h['error'][:300])
        # ... and the command that hands the record over is the HOLDER's own
        if how.endswith('index run'):
            rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
        elif how.endswith('reindex'):
            rc, said = holder.cx('demo.person', 'reindex', 'r-open:p1', '-q')
        elif how.endswith('command index'):
            rc, said = holder.cx('demo.person', 'index', 'r-open:p1', '-q')
        elif how.endswith('add'):
            rc, said = holder.cx('demo.person', 'add', 'r-open:p1,' + uid, '--meta.name=' + U.PLANTED, '--tags=planted', '-q')
        else:
            a = U.asked(holder, 'demo.person', 'copy' if how.endswith('copy') else 'move', 'r-open:v1', 'r-open:x9,' + uid)
            rc, said = a['rc'], a['said']
        assert rc == 0 and 'left out' not in said and 'two folders' not in said, (rc, said[-600:])
    there, h = the_holder_is_answered()
    assert there and h['rc'] == 0 and h['pairs'] == [], (how, h['rc'], h['names'], h['error'][:300])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300], U.in_clear(plain))

    # a holder's index run of the protected repository mends it, until the next one without the key
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0 and not the_holder_is_answered()[0], said[-600:]
    rc, said = nobody.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0 and the_holder_is_answered()[0], said[-600:]


@KINDS
@ORDERS
def test_a_call_that_names_the_repository_is_answered_no_folder_elsewhere_and_a_holders_protect_writes_the_clear_part_again(tmp_path, order, strict):
    """The state of the limit: the clear part of p1 changed in place, a folder with p1's own UID in the plain
    repository, the index run of a pull without the key - the holder who asks by the UID alone is answered the
    planted folder. A call that NAMES the repository with the UID is not: it is told "not found", and its `update`
    writes nothing, anywhere. Then the holder's `cx protection protect` of the repository: the clear part is
    written again from the sealed whole, and the repository is indexed. From then on the pair is KNOWN, whoever
    runs the index: where the protected repository comes first in the home's list the artifact answers and the
    holder's write stays sealed in it, where the plain one comes first a lookup or a write by the UID is refused
    and names both folders - and nothing of the holder's lands in clear."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    assert nobody.cx('repo', 'reindex', 'r-open', '-q')[0] == 0
    assert answers_planted(U.asked(holder, 'demo.person', 'load', uid), planted)

    # the repository named with the UID
    second = U.PRIVATE + '-2'
    h = U.asked(holder, 'demo.person', 'load', 'r-team:' + uid)
    w = U.asked(holder, 'demo.person', 'update', 'r-team:' + uid, '--meta.salary=' + second, '-q')
    assert h['rc'] != 0 and h['names'] == [] and h['paths'] == [] and w['rc'] != 0, (h['rc'], h['names'], h['error'][:300], w['rc'])
    assert U.in_clear(plain, second) == [] and U.in_clear(team, second) == []

    # the holder's protect
    rc, said = holder.cx('protection', 'protect', 'r-team', '--identity=t-machine', '-q')
    assert rc == 0 and U.uid_of(real) == uid, said[-600:]

    def the_holder_asks():
        h = U.asked(holder, 'demo.person', 'load', uid)
        assert not answers_planted(h, planted), h['names']
        if order is TEAM_FIRST:
            assert h['rc'] == 0 and h['names'] == [U.REAL], (h['rc'], h['names'], h['error'][:300])
        else:
            assert h['rc'] != 0 and h['names'] == [] and U.TWO_FOLDERS in h['error'] and str(planted) in h['error'] \
                and str(real) in h['error'], (h['rc'], h['names'], h['error'][:600])

    the_holder_asks()
    for who, name in ((nobody, 'r-open'), (nobody, 'r-team'), (holder, 'r-open'), (nobody, 'r-open')):
        rc, said = who.cx('repo', 'reindex', name, '-q')
        assert rc == 0, said[-600:]
        the_holder_asks()
    third = U.PRIVATE + '-3'
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + third, '-q')
    assert (w['rc'] == 0) == (order is TEAM_FIRST) and U.in_clear(plain, third) == [] and U.in_clear(team, third) == [], (w['rc'], w['error'][:300])


@KINDS
@ORDERS
def test_the_limit_a_folder_removed_and_a_folder_with_its_uid_elsewhere_answers_whoever_runs_the_index(tmp_path, order, strict):
    """THE LIMIT with no changed line. Somebody who writes folders and holds no key REMOVES the folder of p1 from
    the protected repository and puts a folder with p1's own UID into the plain one. Every index run and every call
    after it is the HOLDER's (the two repositories are indexed in the order of the home's list): the planted folder
    is the artifact under that UID - a UID alone does not say which repository -, the holder who asks by the UID
    is answered it and writes into it in clear, and nothing is left out, refused or said. A call that names the
    repository with the UID is told "not found" and writes nothing."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    shutil.rmtree(team / 'demo.person' / 'p1')
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')

    for name in order:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0 and 'left out' not in said and 'two folders' not in said, (name, rc, said[-600:])
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and h['names'] == [U.PLANTED] and answers_planted(h, planted) and h['pairs'] == [], (h['rc'], h['names'], h['error'][:300])

    second = U.PRIVATE + '-2'
    h = U.asked(holder, 'demo.person', 'load', 'r-team:' + uid)
    w = U.asked(holder, 'demo.person', 'update', 'r-team:' + uid, '--meta.salary=' + second, '-q')
    assert h['rc'] != 0 and h['names'] == [] and h['paths'] == [] and w['rc'] != 0, (h['rc'], h['names'], h['error'][:300], w['rc'])
    assert U.in_clear(plain, second) == [] and U.in_clear(team, second) == []

    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300], U.in_clear(plain))


############################################################ THE LIMIT: an index that the engine builds by itself
HANDED = '''
import json, os, shutil, sys
from cmeta import CMeta
from cmeta import protected as pr

team = sys.argv[1]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine: never printed)
index = str(cm.index_path)
shutil.rmtree(index)
out = {'the machine holds the key': team in real, 'the index was gone': not os.path.isdir(index)}
r = cm.access({'category': 'demo.person', 'command': 'find', 'con': False, pr.WORD: {team: real[team]}})
out['find'] = r.get('return')
out['the index is there again'] = os.path.isdir(index)
print('HANDED ' + json.dumps(out))
'''

BY_ITSELF = ['a machine whose key opens by itself', 'a program that hands the key']


@KINDS
@pytest.mark.parametrize('who', BY_ITSELF)
def test_the_limit_an_index_that_the_engine_builds_by_itself_is_built_by_the_call_that_meets_it(tmp_path, who, strict):
    """THE LIMIT, and the index runs that the engine starts by itself. A hand changed the clear part of p1 in place
    and put a folder with p1's own UID into the plain repository; every index run so far is the holder's, so the
    pair is known. Then the index folder of the home is gone, and the engine builds the index for the call that
    meets that. A program that HANDS the key with that call: the index run is the call's, and the pair is known as
    before. A machine whose key opens BY ITSELF: the key is opened by a call of its own, which holds none and
    meets the missing index first - the index is built without the key, the planted folder is the artifact under
    the UID for the holder, and nothing is said; the holder's `cx --reindex` mends it."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')

    def the_pair_is_known():
        h = U.asked(holder, 'demo.person', 'load', uid)
        if strict:                                                    # (nobody is answered under the UID)
            return h['rc'] != 0 and h['names'] == [] and h['paths'] == []
        return h['rc'] == 0 and h['names'] == [U.REAL] and not answers_planted(h, planted)

    for name in TEAM_FIRST:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, rc, said[-600:])
    assert the_pair_is_known()

    index = tmp_path / 'home' / 'index'
    assert index.is_dir()

    if who == 'a program that hands the key':
        o = told(nobody, HANDED, 'HANDED', U.TEAM_UID)
        assert o == {'the machine holds the key': True, 'the index was gone': True, 'find': 0, 'the index is there again': True}, o
        assert the_pair_is_known()
        return

    shutil.rmtree(index)
    a = U.asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and index.is_dir() and 'two folders' not in a['said'] and 'left out' not in a['said'], (a['rc'], a['error'][:300], a['said'][-600:])
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and h['names'] == [U.PLANTED] and answers_planted(h, planted) and h['pairs'] == [], (h['rc'], h['names'], h['error'][:300])

    rc, said = holder.cx('--reindex', '-q')
    assert rc == 0 and 'two folders' in said, (rc, said[-600:])
    assert the_pair_is_known()


############################################################ THE LIMIT: the command that brings the repository into the home
PLUGS = [('the line changed', False, 'r-team'), ('the line changed', True, 'r-team'), ('the line changed', False, 'r-team, then r-open'),
         ('the line changed', False, 'r-team, by a first pull'), ('the line as it was', False, 'r-team')]
PLUG_IDS = ['%s - %s - plugged: %s' % (line, 'sealed-only' if strict else 'protected', plugged) for line, strict, plugged in PLUGS]


def a_first_pull(holder, box, team, monkeypatch):
    """The holder's first `cx repo pull` of the protected repository, with no network: a git repository of its
    folder is made on this disk, and git is told - for the commands of this test alone - that the address of the
    name is that folder. The folder of the pulled repository in the home."""
    remote = box / 'remote' / 'r-team'
    shutil.copytree(team, remote)
    for words in (['init', '-q'], ['add', '-A'], ['commit', '-q', '-m', 'the repository']):
        q = subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.org', '-c', 'commit.gpgsign=false', '-c', 'core.autocrlf=false'] + words,
                           cwd = str(remote), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT)
        assert q.returncode == 0, words
    monkeypatch.setenv('GIT_CONFIG_COUNT', '1')
    monkeypatch.setenv('GIT_CONFIG_KEY_0', 'url.' + (box / 'remote').as_posix() + '/.insteadOf')
    monkeypatch.setenv('GIT_CONFIG_VALUE_0', 'https://github.com/ctuninglabs/')
    # (a git that does not read the three variables above would ask the network for the name: it may use files alone,
    # and asks nobody)
    monkeypatch.setenv('GIT_ALLOW_PROTOCOL', 'file')
    monkeypatch.setenv('GIT_TERMINAL_PROMPT', '0')
    rc, said = holder.cx('repo', 'pull', 'r-team', '-q')
    return rc, said, box / 'home' / 'repos' / 'ctuninglabs@r-team'


@pytest.mark.parametrize('line,strict,plugged', PLUGS, ids = PLUG_IDS)
def test_the_limit_the_holders_plug_of_the_protected_repository_indexes_it_without_the_key(tmp_path, monkeypatch, line, strict, plugged):
    """THE LIMIT, and the command that brings the protected repository into the home. A command line holds the key
    of the repositories that are protected repositories of the home when it STARTS - on a machine whose key opens
    by itself too. `cx repo plug <folder>` starts when the repository is not in the home's list: its index run is
    an index run without the key, typed by the holder too. Every command here is the holder's: the protected
    repository is unplugged, a hand changes the clear part of p1 and puts a folder with p1's own UID into the plain
    repository, the plain repository is indexed, the protected one is plugged. From that plug on the holder who
    asks by the UID is answered the planted folder and writes into it in clear, and nothing is said - while the
    holder who names the repository is answered the real artifact (the key opens for that command line; a
    sealed-only repository answers nobody for an artifact whose clear part its list does not vouch for). With the
    plain repository plugged AFTER the protected one it is the same: the holder's plug of the plain repository
    hands the record over. And a first `cx repo pull` of the repository ends with the same index run as a plug.
    The holder's index run of the protected repository mends it. The control, the line as it was: the plug knows
    the pair and says so."""
    pulled = plugged.endswith('pull')
    if pulled and shutil.which('git') is None:
        pytest.skip('no git here')
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    both = plugged.endswith('r-open')

    for name in (['r-team', 'r-open'] if both else ['r-team']):
        rc, said = holder.cx('repo', 'unplug', name, '-q')
        assert rc == 0, (name, rc, said[-600:])
    if line == 'the line changed':
        a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    if not both:
        rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
        h = U.asked(holder, 'demo.person', 'load', uid)
        assert rc == 0 and answers_planted(h, planted), (rc, h['rc'], h['names'])           # (no protected repository is in the home)

    if pulled:
        rc, said, team = a_first_pull(holder, tmp_path, team, monkeypatch)
        real = team / 'demo.person' / 'p1'
    else:
        rc, said = holder.cx('repo', 'plug', str(team), '-q')
    known = 'left out' in said and 'two folders' in said
    if both:
        assert rc == 0 and not known, (rc, said[-600:])
        rc, said = holder.cx('repo', 'plug', str(plain), '-q')
        known = 'left out' in said and 'two folders' in said
    assert rc == 0 and known == (line == 'the line as it was'), (rc, said[-600:])

    h = U.asked(holder, 'demo.person', 'load', uid)
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    if line == 'the line as it was':
        assert U.refused_for_both(h, uid, real, planted) and w['rc'] != 0 and U.in_clear(plain) == [], (h['rc'], h['error'][:300], w['rc'])
        return
    named = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert h['rc'] == 0 and h['names'] == [U.PLANTED] and answers_planted(h, planted) and h['pairs'] == [], (h['rc'], h['names'], h['error'][:300])
    if strict:                                                       # (a sealed-only repository answers nobody for an artifact whose clear part its list does not vouch for)
        assert named['rc'] != 0 and named['names'] == [], (named['rc'], named['names'], named['error'][:300])
    else:
        assert named['rc'] == 0 and named['names'] == [U.REAL], (named['rc'], named['names'], named['error'][:300])
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300])

    # the holder's index run of the protected repository mends it
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and not answers_planted(h, planted), (rc, said[-600:], h['names'])
    if both:                                                          # (the protected repository comes first in the home's list)
        assert h['rc'] == 0 and h['names'] == [U.REAL], (h['rc'], h['names'], h['error'][:300])
    else:
        assert 'two folders' in said and U.refused_for_both(h, uid, real, planted), (said[-600:], h['rc'], h['error'][:300])


@KINDS
@ORDERS
def test_the_limit_does_not_come_about_where_every_index_run_and_command_holds_the_key(tmp_path, order, strict):
    """The same hand in the clear part of p1, the same folder with p1's own UID in the plain repository - then the
    index run of the plain repository, the reindex of the folder, an add with the UID, a copy and a move that name
    it and an update by it, each by the HOLDER: a command line of a machine whose key opens by itself, started
    when the protected repository is in the home's list - so every command that writes the index HOLDS the key
    (the plug of the repository and an index that the engine builds by itself do not: their stories are above):
    the pair is known. Where the protected
    repository comes first in the home's list the folder is left out and said, and its reindex is refused; where
    the plain one comes first a lookup by the UID is refused and names both folders. The add, the copy and the
    move are refused, the holder is never answered the planted folder, and nothing that the holder writes lands in
    clear."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    first = order[0] == 'r-team'
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')

    def the_holder_asks():
        h = U.asked(holder, 'demo.person', 'load', uid)
        assert not answers_planted(h, planted), h['names']
        if first:
            # (the artifact itself; in a sealed-only repository nobody is answered: its list does not vouch for the changed clear part)
            assert (h['rc'] != 0 and h['names'] == []) if strict else (h['rc'] == 0 and h['names'] == [U.REAL]), (h['rc'], h['names'], h['error'][:300])
        else:
            assert h['rc'] != 0 and h['names'] == [] and U.TWO_FOLDERS in h['error'] and str(planted) in h['error'] \
                and str(team / 'demo.person' / 'p1') in h['error'], (h['rc'], h['names'], h['error'][:600])

    rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
    assert rc == 0 and 'left out' in said, said[-600:]
    the_holder_asks()
    rc, said = holder.cx('demo.person', 'reindex', 'r-open:p1', '-q')
    assert (rc != 0 and 'which still exists' in said) if first else rc == 0, said[-600:]
    the_holder_asks()
    rc, said = holder.cx('demo.person', 'add', 'r-open:q1,' + uid, '--meta.name=' + U.PLANTED, '-q')
    assert rc != 0 and not (plain / 'demo.person' / 'q1').exists(), said[-600:]
    the_holder_asks()
    for command in ('copy', 'move'):
        a = U.asked(holder, 'demo.person', command, 'r-open:v1', 'r-open:x9,' + uid)
        assert a['rc'] != 0 and not (plain / 'demo.person' / 'x9').exists() and (plain / 'demo.person' / 'v1').is_dir(), (command, a['rc'], a['error'][:300])
        the_holder_asks()
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert U.in_clear(plain) == [] and U.in_clear(team) == [], (w['rc'], U.in_clear(plain), U.in_clear(team))
    the_holder_asks()


############################################################ the command line
def test_no_spelling_of_the_word_hands_a_key_and_a_log_keeps_nothing_of_a_refused_line(tmp_path):
    """Twenty ways to spell the word of the handed keys on a command line, with a made-up key under the UID of a
    protected repository that is not sealed-only (a made-up key that is TAKEN shows the names of its artifacts; a
    call with no key is shown the plain repository's visitor alone). The ones that are the word - typed, or in a
    file that a word of the line names - are refused with the sentence; the others are no word that the command
    knows. None hands a key, none is repeated in what is said - and a debug log, asked for on that very line, keeps
    no word of a line that is refused: not the key, not the word, not another word of that line."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = False)
    made_up = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')       # (32 random bytes in the form of a key)
    T = U.TEAM_UID
    files = {}
    for name, text in (('a.json', json.dumps({'protection_keys': {T: made_up}})),
                       ('b.yaml', 'protection_keys:\n  %s: %s\n' % (T, made_up)),
                       ('c.json', json.dumps({'protection_keys': {T: made_up}})),
                       ('d.json', json.dumps({'protection-keys': {T: made_up}})),
                       ('e.json', json.dumps({'Protection_Keys': {T: made_up}})),
                       ('f.json', json.dumps({'meta': {'protection_keys': {T: made_up}}}))):
        files[name] = tmp_path / name
        files[name].write_text(text, encoding = 'utf-8')

    the_word = [
        ('two dashes', ['--protection_keys.%s=%s' % (T, made_up)]),
        ('one dash', ['-protection_keys.%s=%s' % (T, made_up)]),
        ('no dash', ['protection_keys.%s=%s' % (T, made_up)]),
        ('a dash for the underscore', ['--protection-keys.%s=%s' % (T, made_up)]),
        ('+=', ['--protection_keys+=' + made_up]),
        (',=', ['--protection_keys,=' + made_up]),
        ('--no-', ['--no-protection-keys']),
        ('a dash at the end', ['--protection_keys-']),
        ('two dots', ['--protection_keys..%s=%s' % (T, made_up)]),
        ('@ a JSON file', ['@' + str(files['a.json'])]),
        ('@ a YAML file', ['@' + str(files['b.yaml'])]),
        ('@@ a file, which is removed', ['@@' + str(files['c.json'])]),
    ]
    another_word = [
        ('capitals', ['--Protection_Keys.%s=%s' % (T, made_up)]),
        ('all capitals', ['--PROTECTION_KEYS.%s=%s' % (T, made_up)]),
        ('a blank after the word', ['--protection_keys .%s=%s' % (T, made_up)]),
        ('a dash for the underscore, in a file', ['@' + str(files['d.json'])]),
        ('capitals, in a file', ['@' + str(files['e.json'])]),
        ('inside the value of another word, in a file', ['@' + str(files['f.json'])]),
        ('inside another word', ['--meta.protection_keys.%s=%s' % (T, made_up)]),
        ('after the separator', ['--', '--protection_keys.%s=%s' % (T, made_up)]),
    ]
    refused, taken, repeated = [], [], []
    for name, words in the_word + another_word:
        a = U.asked(nobody, 'demo.person', 'find', *words)
        if REFUSED in a['said']:
            refused.append(name)
        if [p for p in a['paths'] if 'r-team' in p]:
            taken.append(name)
        if made_up in a['said']:
            repeated.append(name)
    assert refused == [name for name, _ in the_word], refused
    assert taken == [] and repeated == [], (taken, repeated)
    assert not files['c.json'].exists()

    # a debug log, asked for on the refused line itself - and on a line without the word, which such a log keeps whole
    log, other = tmp_path / 'debug.log', tmp_path / 'other.log'
    rc, said = nobody.cx('demo.person', 'find', '--protection_keys.%s=%s' % (T, made_up), '--tags=a-word-of-the-refused-line', '--log_level=debug', '--log_file=' + str(log))
    kept = log.read_text(encoding = 'utf-8', errors = 'replace') if log.is_file() else ''
    logged = made_up in kept
    said_it = made_up in said
    assert rc != 0 and REFUSED in said and not said_it and not logged, 'the refused line: rc %s, the made-up key in what was said: %s, in the log: %s' % (rc, said_it, logged)
    # ... nor another word of that line: its tag, the word of the handed keys, the UID under it
    words_kept = [w for w in ('a-word-of-the-refused-line', 'protection_keys', T) if w in kept]
    assert words_kept == [], words_kept
    rc, said = nobody.cx('demo.person', 'find', '--tags=a-word-of-this-line', '--log_level=debug', '--log_file=' + str(other))
    assert other.is_file() and 'a-word-of-this-line' in other.read_text(encoding = 'utf-8', errors = 'replace'), said[-400:]

    # the same command without the word
    assert U.asked(nobody, 'demo.person', 'find')['names'] == [U.VISITOR]


# ----------------------------------------------------------------------------- which command holds the key: three more facts


STRANGE_UID = '7182930415263748'
SPARE_UID = '6071829304152637'


@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_the_limit_while_the_repository_stays_locked_the_holders_own_index_runs_hold_no_key(tmp_path, strict):
    """THE LIMIT, and a repository that STAYS LOCKED. A command line holds the key of the repositories that are
    protected repositories of the home when it starts AND THAT OPEN THEN. Whoever writes the folder can make it not
    open: one more changed line of a clear file - the UID in the line `artifact:` of the repository's `_cmr.yaml`
    (the folder is "not as registered" then). The pair was KNOWN (the holder indexed both repositories). From that
    line on every command of the holder says "stays locked", and the holder's own `cx repo reindex <repository>`
    and `cx --reindex` are index runs WITHOUT the key: they hand the record to the planted folder, the holder who
    asks by the UID is answered it and writes into it in clear, and nothing is said of the pair. With the line put
    back, the holder's index run of the protected repository holds the key again and mends it."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    for name in TEAM_FIRST:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, said[-600:])
    assert 'left out' in said and 'two folders' in said, said[-600:]                 # (the pair is known, and said)
    assert not answers_planted(U.asked(holder, 'demo.person', 'load', uid), planted)

    cmr = team / '_cmr.yaml'
    text = cmr.read_text(encoding = 'utf-8')
    assert text.count(U.TEAM_UID) == 1
    cmr.write_text(text.replace(U.TEAM_UID, STRANGE_UID), encoding = 'utf-8')

    # the line alone, before any index run: nothing opens, the command says that the repository stays locked
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [] and 'stays locked' in a['said'] and not answers_planted(a, planted), (a['rc'], a['names'])

    # the holder's own index runs - the commands that mend the limit where the repository opens - hold no key now
    for words in (('repo', 'reindex', 'r-team', '-q'), ('--reindex', '-q')):
        rc, said = holder.cx(*words)
        assert rc == 0 and 'stays locked' in said and 'left out' not in said and 'two folders' not in said, (words, rc, said[-600:])
        a = U.asked(holder, 'demo.person', 'load', uid)
        assert a['rc'] == 0 and answers_planted(a, planted), (words, a['rc'], a['names'])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300])

    # the folder put right FIRST: then the holder's index run of the protected repository holds the key, and mends it
    cmr.write_text(text, encoding = 'utf-8')
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0 and 'stays locked' not in said and 'left out' in said and 'two folders' in said, (rc, said[-600:])
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert not answers_planted(a, planted) and 'stays locked' not in a['said']
    assert (a['rc'] != 0 and a['names'] == []) if strict else (a['rc'] == 0 and a['names'] == [U.REAL]), (a['rc'], a['names'])


@pytest.mark.parametrize('line', ['the line changed', 'the line as it was'])
def test_the_limit_the_holders_reindex_that_takes_a_folders_new_name_indexes_it_without_the_key(tmp_path, line):
    """THE LIMIT, and the command that lets the home take a folder's new name. The holder gave the folder of a plain
    repository of the home (`r-spare`) to the protected repository - its files, whole, with the descriptor and the
    key file - and types `cx repo reindex <folder> --take_identity`. When that command starts, the folder is no
    protected repository of the home (it is "not as registered": nothing of it opens): its index run holds no key,
    typed by the holder too. With a changed clear part of p1 and a folder with p1's own UID in another plain
    repository, the holder who asks by the UID is answered the planted folder from that command on and writes into
    it in clear, and nothing is said - while the holder who names the repository is answered the real artifact
    (the key opens for the next command line). The holder's `cx repo reindex <repository>` mends it. The control,
    the line as it was: the command knows the pair and says so."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team, plain = folders['r-team'], folders['r-open']
    rc, said = holder.cx('repo', 'unplug', 'r-team', '-q')
    assert rc == 0, said[-400:]
    spare = U.repo(tmp_path, 'r-spare', SPARE_UID)
    rc, said = holder.cx('repo', 'plug', str(spare), '-q')
    assert rc == 0, said[-400:]

    shutil.copytree(team, spare, dirs_exist_ok = True)                # (the holder gives the folder to the protected repository)
    if line == 'the line changed':
        a_hand_changes_the_clear_part(spare, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
    assert rc == 0 and answers_planted(U.asked(holder, 'demo.person', 'load', uid), planted), said[-400:]
    rc, said = holder.cx('protection', 'status', 'r-spare')           # (the name that the home registered the folder with)
    assert 'not as registered' in said, said[-600:]
    assert U.asked(holder, 'demo.person', 'load', 'r-team:p1')['rc'] != 0                  # nothing of it opens yet

    rc, said = holder.cx('repo', 'reindex', str(spare), '--take_identity', '-f', '-q')
    assert rc == 0 and 'Reindexed the repository in' in said and 'r-team' in said, (rc, said[-600:])     # the name is taken
    known = 'left out' in said and 'two folders' in said
    real = spare / 'demo.person' / 'p1'
    a = U.asked(holder, 'demo.person', 'load', uid)
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    if line == 'the line as it was':
        assert known and U.refused_for_both(a, uid, real, planted) and w['rc'] != 0 and U.in_clear(plain) == [], (known, a['rc'], w['rc'])
        return
    # the index run of that command held no key: nothing is said, the planted folder answers the holder
    assert not known and a['rc'] == 0 and answers_planted(a, planted) and a['pairs'] == [], (known, a['rc'], a['names'])
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300])
    named = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert named['rc'] == 0 and named['names'] == [U.REAL], (named['rc'], named['names'])      # (the key opens for the next command line)
    # the holder's index run of the protected repository mends it
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and 'two folders' in said and U.refused_for_both(a, uid, real, planted), (rc, a['rc'], a['names'])


def test_in_a_sealed_only_repository_the_reindex_of_the_own_folder_by_a_made_up_key_drops_no_record(tmp_path):
    """The made-up key's `reindex` of the artifact's OWN folder hands the record over in a repository that is NOT
    sealed-only (the story of the own folder, above). In a SEALED-ONLY repository it drops no record: the lookups
    of a made-up key answer nothing of the repository, so the `reindex` finds no record to drop. The pair stays
    known, and the holder is not answered the planted folder."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = True)
    team, plain = folders['r-team'], folders['r-open']
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    for name in TEAM_FIRST:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, said[-600:])
    assert 'left out' in said and 'two folders' in said, said[-600:]

    one = with_a_made_up_key(nobody, 'a reindex of the own folder', uid)[0]
    assert one['return'] == 0 and one['dropped'] == 0, one
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [] and not answers_planted(a, planted), (a['rc'], a['names'])
    # the pair is still known: the holder's index run of the plain repository leaves the planted folder out, and says so
    rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and 'left out' in said and 'two folders' in said and not answers_planted(a, planted), (rc, said[-600:])


def test_the_holder_is_not_told_that_the_engine_built_the_index_by_itself(tmp_path):
    """Where the index of a home is not there, the engine builds it by itself. A command line with no key says so
    ("Reindexing all repos ..."). On a machine whose key opens by itself the call that opens the key meets the
    missing index first, and that call says nothing at a console: the holder's lookup says the same lines as the
    same lookup right after it, and none of them names an index."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    index = tmp_path / 'home' / 'index'
    assert index.is_dir()
    shutil.rmtree(index)
    rc, said = holder.cx('demo.person', 'find')
    assert rc == 0 and index.is_dir(), said[-600:]
    assert [l for l in said.splitlines() if 'index' in l.lower()] == [], said[-800:]
    rc2, again = holder.cx('demo.person', 'find')
    assert rc2 == 0 and len(again.splitlines()) == len(said.splitlines()), (len(again.splitlines()), len(said.splitlines()))
    # the comparison: a command line that opens no key by itself
    shutil.rmtree(index)
    rc3, said3 = nobody.cx('demo.person', 'find')
    assert rc3 == 0 and index.is_dir() and 'Reindexing all repos' in said3, said3[-800:]


# ----------------------------------------------------------------------------- a folder that lost what makes it a protected repository

GONE = ['the key file removed', 'the block taken out of _cmr.yaml']
NO_KEY_FILE = 'the key file replaced by other bytes'
KINDS_X = pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])


def a_hand_in_the_folder(team, what):
    """A hand in the protected repository's own folder, with no key: its key file removed, the block taken out of
    its `_cmr.yaml`, or its key file replaced by what is no key file. Answers the file and its bytes of before."""
    file = team / ('_cmr.yaml' if what == GONE[1] else '_cmr.protected.fpk')
    kept = file.read_bytes()
    if what == GONE[0]:
        file.unlink()
    elif what == GONE[1]:
        U.A.block_out_by_hand(team)
    else:
        file.write_bytes(b'other bytes, put there by somebody who writes the folder\n' * 8)
    return file, kept


@KINDS_X
@pytest.mark.parametrize('what', GONE)
def test_the_limit_a_folder_without_its_key_file_or_its_block_is_a_plain_repository_and_a_holder_writes_in_clear(tmp_path, what, strict):
    """THE LIMIT of the block and of the key file (the page, "What it does not do"). A folder is a protected
    repository of the home while its `_cmr.yaml` holds the block AND the key file lies beside it. Whoever writes
    the folder takes either away, with no key. From then on the folder is a plain repository for every command
    but `protect`, `unprotect` and `status` - on the machine whose key opens by itself too -, and the commands
    that read and write there do not say so: a call without the key is answered the artifact that the lock hid,
    and what the HOLDER writes - an `update`, an `add`, with the repository in front of the name or without it -
    is written in clear in the folder. `cx protection status <repository> --open` is the question: it answers
    `protected` only where the block is there and the key opens. Put right, `protect` deals with what was written
    in clear meanwhile as with every clear file that waits: a sealed-only repository counts it and asks; one that
    is not seals it - and the meta that an `update` wrote in clear is then the artifact's whole meta: what its
    sealed whole held before is gone."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team = folders['r-team']
    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert rc == 0 and 'r-team: protected' in said, said[-600:]                       # (while nothing is taken away)
    assert U.asked(nobody, 'demo.person', 'load', 'r-team:p1')['rc'] != 0             # locked = hidden
    assert U.asked(holder, 'demo.person', 'load', 'r-team:p1')['names'] == [U.REAL]   # (the name is sealed: the holder reads it)

    file, kept = a_hand_in_the_folder(team, what)

    a = U.asked(nobody, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] == 0 and 'locked' not in a['said'], (a['rc'], a['error'][:200])    # hidden no more, and nothing says so
    for words in (('update', 'r-team:p1', '--meta.salary=' + U.PRIVATE), ('update', 'p1', '--meta.bonus=' + U.PRIVATE),
                  ('add', 'r-team:p7', '--meta.salary=' + U.PRIVATE)):
        w = U.asked(holder, 'demo.person', *words, '-q')
        assert w['rc'] == 0 and 'locked' not in w['said'], (words, w['rc'], w['error'][:300])
    leaked = U.in_clear(team)
    assert len(leaked) == 2 and all('_cmeta' in n for n in leaked), leaked            # the meta of p1 and of p7, in clear
    a = U.asked(nobody, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] == 0 and U.PRIVATE in a['said'], (a['rc'], a['error'][:200])       # and a call without the key reads it

    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert 'r-team: protected' not in said, said[-600:]
    assert (rc != 0 and '_cmr.protected.fpk' in said) if what == GONE[0] else (rc == 0 and 'NOT protected' in said), (rc, said[-600:])

    # put right
    if what == GONE[0]:
        rc, said = holder.cx('protection', 'protect', 'r-team', '--identity=t-machine', '-q')
        assert rc != 0 and 'put the key file back' in said and U.in_clear(team) == leaked, (rc, said[-400:])
        file.write_bytes(kept)
    rc, said = holder.cx('protection', 'protect', 'r-team', '--identity=t-machine', '-q')
    if strict:
        # (a sealed-only repository takes no clear file unasked: it counts them, and asks)
        assert rc != 0 and 'clear file(s) wait' in said and U.in_clear(team) == leaked, (rc, said[-600:])
    else:
        assert rc == 0 and U.in_clear(team) == [], (rc, said[-600:])
        # (the limit inside the limit: the `update` read the clear part alone, and the meta that it wrote in clear is
        # the artifact's WHOLE meta after this protect - what the sealed whole held before, the name, is gone)
        a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
        assert a['rc'] == 0 and a['names'] == [], (a['rc'], a['names'])
    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert rc == 0 and 'r-team: protected' in said, said[-600:]
    assert U.asked(nobody, 'demo.person', 'load', 'r-team:p1')['rc'] != 0             # locked = hidden again


@KINDS_X
@pytest.mark.parametrize('what', GONE + [NO_KEY_FILE])
def test_the_limit_where_the_machine_does_not_open_the_key_and_nothing_says_so_the_holders_index_runs_hold_no_key(tmp_path, what, strict):
    """THE LIMIT, and the cases in which NOTHING says that the machine does not open the key: the key file removed
    or the block taken out of `_cmr.yaml` (the folder is no protected repository of the home then), and the key
    file replaced by what is no key file (it is one, and locked). The pair was KNOWN (the holder indexed both
    repositories). After the hand no command says "stays locked", and the holder's own
    `cx repo reindex <repository>` and `cx --reindex` are index runs WITHOUT the key: they hand the record to the
    planted folder, the holder who asks by the UID is answered it and writes into it in clear, and nothing is
    said of the pair. With the file as it was, the holder's index run of the protected repository holds the key
    again and mends it."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    for name in TEAM_FIRST:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, said[-600:])
    assert 'left out' in said and 'two folders' in said, said[-600:]                 # (the pair is known, and said)

    file, kept = a_hand_in_the_folder(team, what)

    for words in (('repo', 'reindex', 'r-team', '-q'), ('--reindex', '-q')):
        rc, said = holder.cx(*words)
        assert rc == 0 and 'locked' not in said and 'left out' not in said and 'two folders' not in said, (words, rc, said[-600:])
        a = U.asked(holder, 'demo.person', 'load', uid)
        assert a['rc'] == 0 and answers_planted(a, planted) and 'locked' not in a['said'], (words, a['rc'], a['names'])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300])

    # the file as it was FIRST: then the holder's index run of the protected repository holds the key, and mends it
    file.write_bytes(kept)
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0 and 'left out' in said and 'two folders' in said, (rc, said[-600:])
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert not answers_planted(a, planted), (a['rc'], a['names'])
    assert (a['rc'] != 0 and a['names'] == []) if strict else (a['rc'] == 0 and a['names'] == [U.REAL]), (a['rc'], a['names'])


@KINDS_X
def test_a_key_file_that_is_no_key_file_keeps_the_repository_locked_for_the_holder_too_and_nothing_is_written_in_clear(tmp_path, strict):
    """The other side of the same hand: a folder whose key file was replaced by what is no key file is STILL a
    protected repository of the home (the block, and a file of the key file's name), and locked - for the holder
    as for everybody. No command says "stays locked" (the limit), but nothing of it is answered and nothing is
    written into it: not in clear either. `cx protection status <repository> --open` does not answer `protected`."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team = folders['r-team']
    before = U.files_of(team)
    file, kept = a_hand_in_the_folder(team, NO_KEY_FILE)
    before['_cmr.protected.fpk'] = file.read_bytes()

    for who in (holder, nobody):
        a = U.asked(who, 'demo.person', 'load', 'r-team:p1')
        assert a['rc'] != 0 and a['names'] == [] and 'locked' not in a['said'], (a['rc'], a['names'])
    for words in (('update', 'r-team:p1', '--meta.salary=' + U.PRIVATE), ('update', 'p1', '--meta.bonus=' + U.PRIVATE),
                  ('update', uid, '--meta.more=' + U.PRIVATE), ('add', 'r-team:p7', '--meta.salary=' + U.PRIVATE)):
        w = U.asked(holder, 'demo.person', *words, '-q')
        assert w['rc'] != 0, (words, w['rc'])
    assert U.in_clear(tmp_path) == [] and U.files_of(team) == before
    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert rc != 0 and 'r-team: protected' not in said, (rc, said[-300:])
