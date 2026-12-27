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
  - a category WITHOUT an index, whose lookups scan the folders, answers as a category with an index does: a
    holder the whole meta, a call that hands a key which is not the repository's what an index would answer it -
    nothing of a sealed-only repository -, and what its `delete`, `move` and `add` do, in both kinds;
  - in a category WITH an index a lookup of such a call answers nothing of a sealed-only repository; the category's
    `reindex` and `index`, which scan the folders, answer the names and the clear parts there too;
  - a YAML clear part beside a sealed whole is read as the engine's reader reads it;
  - the line `artifact:` of the clear part changed in place, beside a sealed meta that opens. On the machine that
    opened the repository - the home's list of repositories keeps the word for its folder - the record of the
    artifact STANDS for a call that cannot open the repository: its command that indexes the artifact's own
    folder takes no record from under the UID and says that the folder stays in the index as it was, and its
    command that brings a folder ELSEWHERE with that UID to another repository gives that folder nothing - it
    is refused, or leaves a folder out and says so. A holder is never answered the folder elsewhere and writes
    nothing into it; a holder's `protect` writes the clear part again;
  - THE LIMIT that is left: a call that hands a key which is NOT the repository's, in a repository that is NOT
    sealed-only. No sealed list says there that the key is another one, so the record does not stand for that
    call: its commands take the record from under the UID, or hand it to a folder elsewhere, as the clear part
    says - a holder is answered that folder then, and writes into it in clear, until a holder's index run of
    the protected repository;
  - a command line of a machine whose key opens by itself holds the key of the repositories that are protected
    repositories of the home when it STARTS, and the key is opened by a call of its own, which holds none. So an
    index that the engine builds by itself (the index folder of the home is not there) is built without the key
    first - the call that opens the key meets it -, and so is the index run of the holder's own plug of the
    protected repository, of a first pull, of a reindex that takes a folder's new name: each is made AGAIN with
    the keys that open by then, before the command goes on; a program that hands the key with the call that
    meets a missing index has it built with that key;
  - a folder of which the home's list of repositories keeps that this machine opened a protected repository there
    IS that repository, whatever its clear files say by now: without its key file, without its block, or with
    another UID in the line of its `_cmr.yaml`, it STAYS LOCKED - the holder's commands say so, nothing of it is
    read, nothing is written into it, and the holder's own index runs take no record of it away - until it is
    put right. A home that keeps no such word of the folder (an engine of before the word left it so; the holder
    said `cx protection forget`) is where the limit of the block and of the key file is what it was;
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


def no_word_of_the_folder(home):
    """A home that keeps no word of the folder (an engine of before this step left it so; `cx protection forget`
    does the same on the holder's word): the key `protected` taken out of the `meta` of every line of the home's
    list of repositories. Answers how many lines kept one. What the machine remembers beside it - its pins - stays."""
    file = pathlib.Path(home.path) / 'repos.json'
    listed = json.loads(file.read_text(encoding = 'utf-8'))
    kept = [line['meta'] for line in listed.values() if isinstance(line, dict) and isinstance(line.get('meta'), dict) and 'protected' in line['meta']]
    for meta in kept:
        del meta['protected']
    new = file.with_name(file.name + '.by-hand')
    new.write_text(json.dumps(listed, indent = 2), encoding = 'utf-8')
    os.replace(str(new), str(file))
    return len(kept)


def stays_locked(said, folder):
    """How many times a command said that the protected repository in `folder` stays locked (its warning names the
    folder; an index run says of the same folder, in words of its own, that it is not indexed again)."""
    return said.count('cMeta warning: the protected repository in %s stays locked - ' % folder)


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
def test_a_category_without_an_index_answers_as_a_category_with_an_index_does(tmp_path, strict):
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
    added, moved, deleted = o['a made-up key: add n7'], o['a made-up key: move n3 n9'], o['a made-up key: delete n3']
    found = dict((x[0], x[1]) for x in right['find']['found'])

    # a call with no key: the plain repository's note alone, and nothing of the protected repository by its name
    assert [x[0] for x in nokey['find']['found']] == ['n2'] and nokey['load n1']['return'] != 0 and nokey['load x-clear']['return'] != 0, nokey

    # the holder: the whole meta of the repository's own notes - in the list, and one by one
    assert 'name' in found.get('n1', []) and 'name' in found.get('n3', []) and 'name' in (right['load n1'].get('words of the meta') or []), right

    if strict:
        # A SEALED-ONLY repository and a call that hands a key which is not the repository's: nothing of it, as for
        # a call with no key - so it names nothing there to move or to delete -, and its `add` is refused
        assert [x[0] for x in wrong['find']['found']] == ['n2'], wrong['find']
        for name in ('load n1', 'load x-clear', 'load x-shut'):
            assert wrong[name]['return'] != 0 and not wrong[name].get('words of the meta'), (name, wrong[name])
        assert moved['return'] != 0 and deleted['return'] != 0 and n3.is_dir() and not (team / 'demo.note' / 'n9').exists(), (moved, deleted)
        assert added['return'] != 0 and not (team / 'demo.note' / 'n7').exists(), added
        # ... and the holder is answered nothing of a folder that the sealed list does not vouch for
        assert sorted(found) == ['n1', 'n2', 'n3'] and right['load x-clear']['return'] != 0 and right['load x-shut']['return'] != 0, right
    else:
        # A repository that is not sealed-only, and such a call: the names of the artifacts and the clear part of
        # each meta - nothing sealed opens
        assert [x[0] for x in wrong['find']['found']] == ['n1', 'n2', 'n3', 'x-clear', 'x-shut'], wrong['find']
        assert not [x for x in wrong['find']['found'] if x[0] != 'n2' and set(x[1]) - CLEAR_WORDS], wrong['find']
        for name in ('load n1', 'load x-clear', 'load x-shut'):
            words = set(wrong[name].get('words of the meta') or [])
            assert wrong[name]['return'] == 0 and words and words <= CLEAR_WORDS, (name, wrong[name])
        # ... its `move` is refused (the sealed files do not open), its `delete` removes the artifact that it names,
        # its `add` writes a new artifact sealed with the handed key
        assert moved['return'] != 0 and not (team / 'demo.note' / 'n9').exists(), moved
        assert deleted['return'] == 0 and not n3.exists(), deleted
        assert added['return'] == 0 and (team / 'demo.note' / 'n7' / '_cmeta.sealed.fpk').is_file(), added
        # ... and the holder and the two folders of somebody without a key: both are answered, the one beside
        # made-up bytes by its clear part and nothing sealed
        assert sorted(found) == ['n1', 'n2', 'n3', 'x-clear', 'x-shut'] and right['load x-clear']['return'] == 0, right
        words = set(right['load x-shut'].get('words of the meta') or [])
        assert right['load x-shut']['return'] == 0 and words and words <= CLEAR_WORDS, right['load x-shut']


LABELLED = '''
import json
from cmeta import CMeta

cm = CMeta()
out = {}
for who, more in (('no clearance', {}), ('a clearance below the label', {'clearance': 'public'})):
    p = dict(more, category = 'demo.note', command = 'find', con = False)
    r = cm.access(p)
    arts = [a for a in (r.get('artifacts') or []) if isinstance(a, dict)]
    p = dict(more, category = 'demo.note', command = 'load', arg1 = 'n1', con = False)
    one = cm.access(p)
    out[who] = {'find': r.get('return'), 'found': sorted(str((a.get('cmeta_ref_parts') or {}).get('artifact_alias')) for a in arts),
                'load n1': one.get('return'), 'error': str(one.get('error') or '')[:400]}
print('LABELLED ' + json.dumps(out))
'''


@KINDS
def test_in_a_category_without_an_index_the_label_in_a_sealed_meta_is_weighed_against_the_clearance_of_the_call(tmp_path, strict):
    """The label of an artifact of a protected repository (`sensitivity`) is in its SEALED meta; the clear part
    does not hold it. A holder's call with a clearance below the label of the note n1: the scan of the category
    does not answer n1 - not in the list, not by its name."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    for who, name, more in ((holder, 'r-team:n1', ['--meta.sensitivity=confidential']), (holder, 'r-team:n3', []), (nobody, 'r-open:n2', [])):
        rc, said = who.cx(*(['demo.note', 'add', name, '--meta.name=A made-up note ' + name[-2:], '--tags=note'] + more + ['-q']))
        assert rc == 0, said[-600:]
    n1 = folders['r-team'] / 'demo.note' / 'n1'
    clear = json.loads((n1 / '_cmeta.json').read_text(encoding = 'utf-8'))
    assert 'sensitivity' not in clear and set(clear) <= CLEAR_WORDS, sorted(clear)

    o = told(holder, LABELLED, 'LABELLED')
    assert o['no clearance']['found'] == ['n1', 'n2', 'n3'] and o['no clearance']['load n1'] == 0, o
    low = o['a clearance below the label']
    assert low['found'] == ['n2', 'n3'] and low['load n1'] != 0 and str(n1) not in low['error'], o


OWN_COPY = '''
import json, sys, time
from cmeta import CMeta
from cmeta import protected as pr

category = sys.argv[1]
cm = CMeta()
out = {}


def meta_of(name, **more):
    r = cm.access(dict(more, category = category, command = 'find', arg1 = name, con = False))
    arts = r.get('artifacts') or []
    return arts[0]['cmeta'] if r.get('return') == 0 and arts else None


first = meta_of('n1')
out['the first answer'] = [first.get('name'), sorted(first.get('tags') or [])]
# the caller changes what it was answered - in memory, as a page does that prepares a meta for showing
first['name'] = 'changed in memory'
first.setdefault('tags', []).append('added-in-memory')
first['a word of the caller'] = 'in no file'
again = meta_of('n1')
out['the second answer is the object of the first'] = again is first
out['the second answer'] = [again.get('name'), sorted(again.get('tags') or []), 'a word of the caller' in again]
r = cm.access({'category': category, 'command': 'load', 'arg1': 'n1', 'con': False})
out['a load'] = [(r.get('cmeta') or {}).get('name'), 'a word of the caller' in (r.get('cmeta') or {})]
# the label of an artifact is in its sealed meta: the caller takes the word out of the meta that it was answered
out['below the label, before'] = meta_of('s1', clearance = 'public') is not None
mine = meta_of('s1')
out['the label'] = mine.get('sensitivity')
mine.pop('sensitivity', None)
out['below the label, after'] = meta_of('s1', clearance = 'public') is not None
time.sleep(pr.REFRESH + 0.6)                  # (what the engine keeps of its look at the home is looked at again after this long)
later = meta_of('n1')
out['a moment later'] = [later.get('name'), 'a word of the caller' in later, meta_of('s1', clearance = 'public') is not None]
# a call with a clearance that is answered the artifact (n1 carries no label) changes what it was answered the same way
low = meta_of('n1', clearance = 'public')
out['with a clearance'] = [low.get('name'), sorted(low.get('tags') or [])]
low['name'] = 'changed in memory, by a call with a clearance'
low.setdefault('tags', []).append('added-in-memory')
low['a word of the caller'] = 'in no file'
again = meta_of('n1', clearance = 'public')
out['with a clearance, again'] = [again is low, again.get('name'), sorted(again.get('tags') or []), 'a word of the caller' in again]
plain = meta_of('n1')
out['after a call with a clearance'] = [plain.get('name'), sorted(plain.get('tags') or []), 'a word of the caller' in plain]
print('OWN ' + json.dumps(out))
'''


@KINDS
@pytest.mark.parametrize('category', ['demo.person', 'demo.note'], ids = ['with an index', 'without an index'])
def test_what_a_lookup_answers_a_holder_is_the_callers_own_copy_and_no_change_in_memory_is_answered_again(tmp_path, category, strict):
    """One process that runs on, as a server is. A caller changes, IN MEMORY, the meta that a `find` answered it -
    a word, a tag, the label - and writes nothing. The next lookups of the process answer the artifact as its files
    say it, and a call with a clearance below the label of `s1` is not answered `s1`: with an index, where an
    answer was always the caller's copy, and without one, where a holder is answered the whole meta that the
    process keeps for the sealed file. The same for a caller whose call carries a clearance and is answered `n1`."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    for name, more in (('r-team:n1', []), ('r-team:s1', ['--meta.sensitivity=confidential'])):
        rc, said = holder.cx(*([category, 'add', name, '--meta.name=A made-up one ' + name[-2:], '--tags=real'] + more + ['-q']))
        assert rc == 0, said[-600:]

    o = told(holder, OWN_COPY, 'OWN', category)
    assert o['the first answer'] == ['A made-up one n1', ['real']], o
    assert o['the second answer is the object of the first'] is False and o['the second answer'] == ['A made-up one n1', ['real'], False], o
    assert o['a load'] == ['A made-up one n1', False], o
    assert o['below the label, before'] is False and o['the label'] == 'confidential' and o['below the label, after'] is False, o
    assert o['a moment later'] == ['A made-up one n1', False, False], o
    assert o['with a clearance'] == ['A made-up one n1', ['real']], o
    assert o['with a clearance, again'] == [False, 'A made-up one n1', ['real'], False], o
    assert o['after a call with a clearance'] == ['A made-up one n1', ['real'], False], o


def test_a_copy_of_a_holders_folder_under_another_name_is_not_answered_where_no_index_is_kept(tmp_path):
    """Somebody who writes the folder of a SEALED-ONLY repository copies the holder's own note `n1` - every file,
    byte for byte - to the name `n9`: one UID in two folders, and the sealed list vouches for the UID at `n1`
    alone. A category that keeps no index scans both folders: the copy is answered to nobody, the holder included -
    by its name, by a pattern, by the UID -, and the note itself is answered as before."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = True)
    team = folders['r-team']
    rc, said = holder.cx('demo.note', 'add', 'r-team:n1', '--meta.name=A made-up note', '--tags=note', '-q')
    assert rc == 0, said[-600:]
    n1, n9 = team / 'demo.note' / 'n1', team / 'demo.note' / 'n9'
    shutil.copytree(str(n1), str(n9))
    one = U.uid_of(n1)
    seen = {}
    for words in (['find'], ['find', 'n*'], ['find', 'n9'], ['load', 'n9'], ['load', one], ['find', one], ['load', 'n1']):
        a = U.asked(holder, 'demo.note', *words)
        seen[' '.join(words).replace(one, '<the UID>')] = [a['rc'] != 0, sorted(os.path.basename(p) for p in a['paths'])]
    assert seen == {'find': [False, ['n1']], 'find n*': [False, ['n1']], 'find n9': [True, []], 'load n9': [True, []],
                    'load <the UID>': [False, ['n1']], 'find <the UID>': [False, ['n1']], 'load n1': [False, ['n1']]}, seen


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
    out['calls'].append({'return': r.get('return'), 'error': str(r.get('error') or '')[:900],
                         'found': sorted([str((a.get('cmeta_ref_parts') or {}).get('repo_alias')) + ':' + str((a.get('cmeta_ref_parts') or {}).get('artifact_alias')),
                                          sorted(a.get('cmeta') or {})] for a in arts),
                         'dropped': len(r.get('dropped_records') or []), 'path': r['path'] if isinstance(r.get('path'), str) else '',
                         'left out': [str(d.get('left_out')) for d in (r.get('duplicates') or []) if isinstance(d, dict)],
                         'stood': [str(d.get('path')) for d in (r.get('stood') or []) if isinstance(d, dict)],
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


############################################################ the clear part changed in place: the record stands
NO_KEY, MADE_UP = 'no key', 'a made-up key'
HOWS = [('the index run of a pull', NO_KEY), ('a reindex of the folder elsewhere', NO_KEY), ('the command index of the folder elsewhere', NO_KEY),
        ('an add with the UID', NO_KEY), ('a copy that names the UID', NO_KEY), ('a move that names the UID', NO_KEY),
        ('the index run of a pull', MADE_UP), ('a reindex of the folder elsewhere', MADE_UP), ('an add with the UID', MADE_UP)]
WAYS = [(how, who, TEAM_FIRST) for how, who in HOWS] + [(how, who, OPEN_FIRST) for how, who in (HOWS[0], HOWS[7])]
WAY_IDS = ['%s, %s - the %s repository first' % (how, who, 'protected' if order is TEAM_FIRST else 'plain') for how, who, order in WAYS]
# Every way in both kinds of repository. One limit is left: a call that hands a key which is NOT the repository's,
# in a repository that is NOT sealed-only - those cases are the story of the limit, all others the story of what holds
CASES = [((how, who, order, strict), '%s-%s' % (way, 'sealed-only' if strict else 'protected'))
         for (how, who, order), way in zip(WAYS, WAY_IDS) for strict in (True, False)]
THE_LIMIT = [(case, name) for case, name in CASES if case[1] == MADE_UP and not case[3]]
WHAT_HOLDS = [(case, name) for case, name in CASES if (case, name) not in THE_LIMIT]
STANDS = 'stay in the index as they were'


def says_the_pair(said):
    """A command line said that one UID is in two folders, and which of the two is left out of the index."""
    return 'left out' in said and 'two folders' in said


def never_the_folder_elsewhere(h, uid, real, planted, first, vouched = True):
    """What a holder who asks by the UID of the protected repository's artifact is answered: never the folder
    elsewhere. Where the protected repository comes first in the home's list (`first`): the artifact itself - and
    nobody, "not found", in a sealed-only repository whose list does not vouch for a clear part that a hand
    changed (`vouched` is False); where the plain one comes first: the refusal of two folders, which names both."""
    if answers_planted(h, planted):
        return False
    if not first:
        return U.refused_for_both(h, uid, real, planted)
    if not vouched:
        return h['rc'] != 0 and h['names'] == [] and h['paths'] == []
    return h['rc'] == 0 and h['names'] == [U.REAL] and [pathlib.Path(p) for p in h['paths']] == [pathlib.Path(real)]


def a_hand_changes_the_clear_part(team, uid):
    """One line of one clear file: the UID in the clear part of p1. The sealed whole beside it is as it was."""
    real = team / 'demo.person' / 'p1'
    clear, whole = (real / '_cmeta.json').read_text(encoding = 'utf-8'), (real / '_cmeta.sealed.fpk').read_bytes()
    assert clear.count(uid) == 1, clear[:200]
    (real / '_cmeta.json').write_text(clear.replace(uid, NEW), encoding = 'utf-8')
    assert (real / '_cmeta.sealed.fpk').read_bytes() == whole


def a_folder_elsewhere_comes_into_the_index(nobody, plain, uid, how, who):
    """A folder with p1's OWN UID comes to the plain repository by a command of a call that cannot open the sealed
    whole of p1 - a call with no key, or one that hands a made-up key: (the folder, the exit code of the command,
    what it said, whether it said - a program's call: answered - that a folder is left out of the index)."""
    if 'copy' in how or 'move' in how:
        # (the plain repository's own visitor, copied or moved to a name with the UID)
        a = U.asked(nobody, 'demo.person', 'copy' if 'copy' in how else 'move', 'r-open:v1', 'r-open:x9,' + uid)
        return plain / 'demo.person' / 'x9', a['rc'], a['said'], says_the_pair(a['said'])
    planted = plain / 'demo.person' / 'p1'
    if how.startswith('an add'):
        if who == NO_KEY:
            rc, said = nobody.cx('demo.person', 'add', 'r-open:p1,' + uid, '--meta.name=' + U.PLANTED, '--tags=planted', '-q')
            return planted, rc, said, says_the_pair(said)
        one = with_a_made_up_key(nobody, 'an add with the UID', uid)[0]
        return planted, one['return'], one['error'], one['left out'] != []
    U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')              # (put there by hand)
    if who == MADE_UP:
        one = with_a_made_up_key(nobody, 'the index run of the plain repository' if how.startswith('the index run') else how, uid)[0]
        return planted, one['return'], one['error'], one['left out'] != []
    if how.startswith('the index run'):
        rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    else:
        rc, said = nobody.cx('demo.person', 'index' if how.startswith('the command index') else 'reindex', 'r-open:p1', '-q')
    return planted, rc, said, says_the_pair(said)


@pytest.mark.parametrize('how,who,order,strict', [case for case, name in WHAT_HOLDS], ids = [name for case, name in WHAT_HOLDS])
def test_a_clear_part_changed_in_place_lets_no_folder_elsewhere_answer_under_the_artifacts_own_uid(tmp_path, how, who, order, strict):
    """Somebody who writes folders and holds no key changes the line `artifact:` in the clear part of p1 in place
    (the sealed whole opens as before), and a folder with p1's OWN UID comes to the plain repository by a command
    of a call that cannot open the protected one - with no key: an index run, a category's `reindex` or `index`,
    an `add`, a `copy`, a `move`; with a made-up key under the UID of a SEALED-ONLY repository, whose sealed list
    that key does not open: an index run, a `reindex`, an `add`. The home's list of repositories keeps that this
    machine opened a protected repository in the folder of p1. For a call that cannot open that repository the
    record of p1 STANDS under its UID, whatever the clear file says by now - a clear file is the word of whoever
    wrote it, and such a call cannot ask the sealed whole. So the command gives the folder elsewhere nothing: an
    index run leaves that folder out and says so; a category's own command is refused in the words of its question,
    and makes no folder. The holder who asks by the UID is answered the artifact
    itself where the protected repository comes first in the home's list (in a sealed-only repository nobody is
    answered under the UID: its list does not vouch for the changed clear part), and the refusal that names both
    folders where the plain one does. The holder's index run of the protected repository and the next index runs
    without the key change nothing of that, and what the holder writes by the UID lands in no clear file."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    first = U.asked(holder, 'demo.person', 'load', uid)
    assert first['rc'] == 0 and first['names'] == [U.REAL], first['error']

    def the_holder_asks(after, known):
        # (`known`: an index run met the folder elsewhere, and the pair is in the index. Until then the index is as it
        # was - a category's own command was refused -, and the holder is answered as where the protected repository
        # comes first in the home's list)
        h = U.asked(holder, 'demo.person', 'load', uid)
        assert never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST or not known, vouched = not strict), \
            (after, known, h['rc'], h['names'], h['error'][:600])

    a_hand_changes_the_clear_part(team, uid)
    planted, rc, said, left_out = a_folder_elsewhere_comes_into_the_index(nobody, plain, uid, how, who)
    known = how.startswith('the index run')
    # the holder asks by the artifact's own UID: never the folder elsewhere
    the_holder_asks(how, known)
    # ... an index run left the folder out and said so (a program's call: answered it); a category's own command was
    # refused in the words of its question, and made no folder (a folder that a hand put there is as it was)
    if how.startswith('the index run'):
        assert rc == 0 and left_out, (rc, said[-600:])
    else:
        why = 'which still exists' if 'reindex' in how else 'is the UID of an artifact that lies in a protected repository of this home'
        by_hand = 'reindex' in how or 'command index' in how
        assert rc != 0 and not left_out and why in said and planted.is_dir() == by_hand, (rc, said[-900:], planted.is_dir())

    # the holder's index run of the protected repository, then the index runs without the key: no record changes hands
    for who_runs, name in ((holder, 'r-team'), (nobody, 'r-open'), (nobody, 'r-team')):
        rc, said = who_runs.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, rc, said[-600:])
        if who_runs is nobody and name == 'r-open' and planted.is_dir():
            assert says_the_pair(said), said[-600:]
            known = True
        if who_runs is nobody and name == 'r-team':
            # (the clear file names another UID than the index holds the folder under: the record stands, and the run says so)
            assert STANDS in said, said[-600:]
        the_holder_asks((who_runs is holder, name), known)

    # what the holder writes by the UID is written into the artifact itself, sealed - or nowhere
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert U.in_clear(plain) == [] and U.in_clear(team) == [], (w['rc'], w['error'][:300], U.in_clear(plain), U.in_clear(team))
    assert (w['rc'] == 0) == (order is TEAM_FIRST and not strict), (w['rc'], w['error'][:300])


############################################################ a sealed-only repository whose sealed list does not open
LIST_HANDS = ['the sealed list removed', 'the sealed list replaced by other bytes']
NOT_READ = 'is not there or does not open with its key'


@pytest.mark.parametrize('what', LIST_HANDS)
def test_in_a_sealed_only_repository_whose_sealed_list_is_gone_or_does_not_open_a_holders_index_runs_hand_nothing_to_a_folder_elsewhere(tmp_path, what):
    """In a sealed-only repository holding the key is not enough: its sealed list must open too. Somebody who writes
    folders and holds no key changed the clear part of p1, put a folder with p1's own UID into the plain repository
    (the pair is known: the holder's index runs said it), and now removes the sealed list of the repository - or
    replaces it by other bytes. Nothing of the repository is read any more, by the holder either, and every command
    says why: "stays locked" where the list is gone, "... is not there or does not open with its key" where it is
    other bytes. The holder's index runs - of the repository, and the full one - take no record from under p1's
    UID: the holder who asks by the UID is never answered the folder elsewhere, and what the holder writes by the
    UID lands in no clear file. With the list put back as it was, the holder's index run says the pair again."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = True)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    for name in TEAM_FIRST:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, said[-600:])
    assert says_the_pair(said), said[-600:]

    listed = team / '_cmr.sealed.fpk'
    kept = listed.read_bytes()
    removed = what == LIST_HANDS[0]
    if removed:
        listed.unlink()
    else:
        listed.write_bytes(b'other bytes, put there by somebody who writes the folder\n' * 8)
    why = 'stays locked' if removed else NOT_READ

    def the_holder_asks(after):
        h = U.asked(holder, 'demo.person', 'load', uid)
        assert h['rc'] != 0 and h['names'] == [] and not answers_planted(h, planted) and why in h['said'], (after, h['rc'], h['names'], h['said'][-600:])

    the_holder_asks('the hand alone')
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    # (the list gone: the repository is not indexed again; other bytes: its records stand)
    assert rc == 0 and why in said and ('is not indexed again' if removed else STANDS) in said, (rc, said[-900:])
    the_holder_asks('the index run of the repository')
    rc, said = holder.cx('--reindex', '-q')
    assert rc == 0 and why in said and says_the_pair(said), (rc, said[-900:])
    the_holder_asks('the full index run')

    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and U.in_clear(plain) == [] and U.in_clear(team) == [], (w['rc'], w['error'][:300], U.in_clear(plain), U.in_clear(team))
    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert rc == 0 and why in said, (rc, said[-900:])

    # the list as it was: the holder's index run finds the pair as it was known before
    listed.write_bytes(kept)
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and says_the_pair(said) and 'locked' not in said, (rc, said[-900:])
    assert never_the_folder_elsewhere(h, uid, real, planted, True, vouched = False), (h['rc'], h['names'], h['error'][:600])


############################################################ below the commands: the write of one record
BELOW = '''
import copy, json, os, sys
import yaml
from cmeta import CMeta
from cmeta import protected as pr

planted, uid = sys.argv[1], sys.argv[2]
cm = CMeta()
pr.home_of(cm)
r = cm.access({'category': 'demo.person', 'command': 'find', 'arg1': 'r-open:v1', 'con': False})
parts = copy.deepcopy(r['artifacts'][0]['cmeta_ref_parts'])
parts['artifact_uid'], parts['artifact_alias'] = uid, 'p1'
if 'artifact_alias_lowercase' in parts:
    parts['artifact_alias_lowercase'] = 'p1'
name = [n for n in ('_cmeta.json', '_cmeta.yaml') if os.path.isfile(os.path.join(planted, n))][0]
with open(os.path.join(planted, name), encoding = 'utf-8') as f:
    meta = json.load(f) if name.endswith('.json') else yaml.safe_load(f)
index = os.path.join(str(cm.repos.index_path), 'demo.person' + cm.repos.index_extension)
with open(index, 'rb') as f:
    before = f.read()
one = cm.repos.add_to_index(meta, parts, planted)
many = cm.repos.add_records_to_index([{'cmeta': meta, 'cmeta_ref_parts': parts, 'path': planted}])
with open(index, 'rb') as f:
    after = f.read()
print('BELOW ' + json.dumps({'one': [one.get('return'), str(one.get('error') or '')[:400]],
                             'many': [many.get('return'), str(many.get('error') or '')[:400]],
                             'the index file is as it was': after == before}))
'''
NOT_WRITTEN = 'nothing is written into the index for'


@pytest.mark.parametrize('line', ['the line changed', 'the line as it was', 'the folder removed'])
@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_below_the_commands_the_write_of_one_record_gives_the_uid_of_a_record_that_stands_to_no_other_folder(tmp_path, strict, line):
    """The commands of a category ask before they write. Below them, the engine's write of ONE record
    (`add_to_index`, `add_records_to_index`) holds the same for whatever calls it: a program of a call that cannot
    open the protected repository hands it a folder elsewhere with p1's own UID - whether a hand changed the clear
    part of p1 or not. Both writes are an error that says why, the index file of the category is as it was to the
    byte, and the holder who asks by the UID is answered as before: never the folder elsewhere. A record whose
    folder is GONE does not stand - a place where nothing lies is empty for every call: both writes go through
    (the limit of a removed folder)."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    if line == 'the line changed':
        a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    if line == 'the folder removed':
        shutil.rmtree(real)
        o = told(nobody, BELOW, 'BELOW', str(planted), uid)
        assert o['one'] == [0, ''] and o['many'] == [0, ''] and not o['the index file is as it was'], o
        return
    o = told(nobody, BELOW, 'BELOW', str(planted), uid)
    assert o['one'][0] and NOT_WRITTEN in o['one'][1] and o['many'][0] and NOT_WRITTEN in o['many'][1], o
    assert o['the index file is as it was'], o
    h = U.asked(holder, 'demo.person', 'load', uid)
    vouched = not (strict and line == 'the line changed')
    assert never_the_folder_elsewhere(h, uid, real, planted, True, vouched = vouched), (h['rc'], h['names'], h['error'][:600])


@pytest.mark.parametrize('how,who,order,strict', [case for case, name in THE_LIMIT], ids = [name for case, name in THE_LIMIT])
def test_the_limit_a_key_that_is_not_the_repositorys_in_a_repository_that_is_not_sealed_only_hands_the_record_to_a_folder_elsewhere(tmp_path, how, who, order, strict):
    """THE LIMIT that is left. A call that hands a key which is NOT the repository's, in a repository that is NOT
    sealed-only, sees the clear part of each meta, adds and deletes (the page says so): no sealed list tells the
    engine that the key is another one, so the call counts as one that opens the repository, the record of p1
    does not stand for it, and WHICH artifact a folder holds is read from the clear part. So, with the line
    `artifact:` of p1 changed in place, such a call's index run of the plain repository, its `reindex` of a folder
    elsewhere and its `add` with the UID hand the record of p1 to the folder elsewhere, and nothing is left out,
    refused or said. The holder who asks by the UID is answered THAT folder and writes into it in clear - while a
    call that names the repository with the UID is told "not found" and writes nothing. The holder's index run of
    the protected repository mends it: the artifact answers again where the protected repository comes first in
    the home's list, the pair is known and refused where the plain one does. An index run WITHOUT a key does not
    hand the record over again - for that call the record stands -: it leaves a folder out and says so."""
    assert who == MADE_UP and not strict
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    first = U.asked(holder, 'demo.person', 'load', uid)
    assert first['rc'] == 0 and first['names'] == [U.REAL], first['error']

    a_hand_changes_the_clear_part(team, uid)
    planted, rc, said, left_out = a_folder_elsewhere_comes_into_the_index(nobody, plain, uid, how, who)
    # nothing is left out, refused or said
    assert rc == 0 and planted.is_dir() and not left_out and said == '', (rc, left_out, said[-600:])

    # the holder asks by the artifact's own UID, and writes by it
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and U.REAL not in h['names'] and answers_planted(h, planted) and h['pairs'] == [], (h['rc'], h['names'], h['error'][:300])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300], U.in_clear(plain))

    # the repository named with the UID: no folder elsewhere answers, and nothing is written
    second = U.PRIVATE + '-2'
    named = U.asked(holder, 'demo.person', 'load', 'r-team:' + uid)
    w = U.asked(holder, 'demo.person', 'update', 'r-team:' + uid, '--meta.salary=' + second, '-q')
    assert named['rc'] != 0 and named['names'] == [] and named['paths'] == [] and w['rc'] != 0, (named['rc'], named['names'], named['error'][:300], w['rc'])
    assert U.in_clear(plain, second) == [] and U.in_clear(team, second) == []

    # a holder's index run of the protected repository mends it
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST), (rc, h['rc'], h['names'], h['error'][:600])

    # ... and an index run WITHOUT a key does not hand the record over again: a folder is left out, and said
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and says_the_pair(said), (rc, said[-600:])
    assert never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST), (h['rc'], h['names'], h['error'][:600])


OWN = [('the pair was known', TEAM_FIRST, True), ('the pair was known', TEAM_FIRST, False), ('the pair was known', OPEN_FIRST, False),
       ('the pair was known, a made-up key', TEAM_FIRST, False),
       ("then the holder's index run", TEAM_FIRST, True), ("then the holder's index run", TEAM_FIRST, False),
       ("then the holder's reindex", TEAM_FIRST, False), ("then the holder's command index", TEAM_FIRST, False),
       ("then the holder's add", TEAM_FIRST, False), ("then the holder's copy", TEAM_FIRST, False), ("then the holder's move", TEAM_FIRST, False)]
OWN_IDS = ['%s - the %s repository first, %s' % (how, 'protected' if order is TEAM_FIRST else 'plain', 'sealed-only' if strict else 'protected') for how, order, strict in OWN]
# (the made-up key, in a repository that is not sealed-only, is the limit that is left: the second story below)
OWN_LIMIT = [(case, name) for case, name in zip(OWN, OWN_IDS) if case[0].endswith('a made-up key') and not case[2]]
OWN_HOLDS = [(case, name) for case, name in zip(OWN, OWN_IDS) if (case, name) not in OWN_LIMIT]


@pytest.mark.parametrize('how,order,strict', [case for case, name in OWN_HOLDS], ids = [name for case, name in OWN_HOLDS])
def test_a_command_that_indexes_the_artifacts_own_folder_without_its_key_takes_no_record_from_under_its_uid(tmp_path, how, order, strict):
    """The other half. The same hand in the clear part of p1, and a folder with p1's own UID in the plain
    repository. A command of a call with no key indexes the artifact's OWN folder: the index run of a pull of the
    protected repository. It reads a clear file that names another UID than the index holds the folder under, and
    it cannot ask the sealed whole - on the machine that opened the repository the record STANDS under the UID that
    the index holds it under, the folder is indexed under no other one, and the run says how many folders stay as
    they were and which run says what they are. Where the pair was known (a holder's index run of the plain
    repository had left the planted folder out, and said so) it is known as before; where the planted folder was
    not in the index yet, the artifact still answers the holder under its UID - and then the HOLDER's own index
    run of the plain repository, `reindex` or `index` of the folder, `add` with the UID, `copy` or `move` to a
    name with the UID gives that folder nothing: the holder's command holds the key, and is refused or leaves
    the folder out and says so. The holder is never answered the planted folder, what the holder writes by the UID
    lands in no clear file, and the next index runs of the protected repository - the holder's, then one without
    the key - change nothing of that."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    a_hand_changes_the_clear_part(team, uid)
    planted = plain / 'demo.person' / ('x9' if how.endswith(('copy', 'move')) else 'p1')
    if not how.endswith(('add', 'copy', 'move')):
        U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')

    def the_holder_asks(after):
        h = U.asked(holder, 'demo.person', 'load', uid)
        assert never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST, vouched = not strict), (after, h['rc'], h['names'], h['error'][:600])

    def the_own_folder_is_indexed_without_the_key():
        rc, said = nobody.cx('repo', 'reindex', 'r-team', '-q')
        # the record stands, and the run says so
        assert rc == 0 and STANDS in said and str(real) in said, (rc, said[-900:])
        the_holder_asks('the index run of the own folder without the key')

    if how.startswith('the pair was known'):
        rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
        assert rc == 0 and says_the_pair(said), said[-600:]
        the_holder_asks("the holder's index run of the plain repository")
        the_own_folder_is_indexed_without_the_key()
    else:
        the_own_folder_is_indexed_without_the_key()
        # ... and the HOLDER's own command for the folder elsewhere gives it nothing
        if how.endswith('index run'):
            rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
            assert rc == 0 and says_the_pair(said), (rc, said[-600:])
        elif how.endswith('reindex'):
            rc, said = holder.cx('demo.person', 'reindex', 'r-open:p1', '-q')
            assert rc != 0 and 'which still exists' in said, (rc, said[-600:])
        elif how.endswith('command index'):
            rc, said = holder.cx('demo.person', 'index', 'r-open:p1', '-q')
            assert rc != 0 and 'is the UID of an artifact that lies in a protected repository of this home' in said, (rc, said[-600:])
        elif how.endswith('add'):
            rc, said = holder.cx('demo.person', 'add', 'r-open:p1,' + uid, '--meta.name=' + U.PLANTED, '--tags=planted', '-q')
            assert rc != 0 and not planted.exists(), (rc, said[-600:])
        else:
            a = U.asked(holder, 'demo.person', 'copy' if how.endswith('copy') else 'move', 'r-open:v1', 'r-open:x9,' + uid)
            assert a['rc'] != 0 and not planted.exists() and (plain / 'demo.person' / 'v1').is_dir(), (a['rc'], a['error'][:300])
        the_holder_asks(how)

    # the next index runs of the protected repository: the holder's, then one without the key
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0 and STANDS not in said, said[-600:]
    the_holder_asks("the holder's index run of the protected repository")
    the_own_folder_is_indexed_without_the_key()

    # what the holder writes by the UID is written into the artifact itself, sealed - or nowhere
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert U.in_clear(plain) == [] and U.in_clear(team) == [], (w['rc'], w['error'][:300], U.in_clear(plain), U.in_clear(team))
    assert (w['rc'] == 0) == (order is TEAM_FIRST and not strict), (w['rc'], w['error'][:300])


@pytest.mark.parametrize('how,order,strict', [case for case, name in OWN_LIMIT], ids = [name for case, name in OWN_LIMIT])
def test_the_limit_a_key_that_is_not_the_repositorys_in_a_repository_that_is_not_sealed_only_takes_the_record_of_the_artifacts_own_folder(tmp_path, how, order, strict):
    """THE LIMIT that is left, its other half. The same hand in the clear part of p1, a folder with p1's own UID
    in the plain repository, and the pair known: the holder's index run of the plain repository left the planted
    folder out, and said so. Then a call that hands a key which is NOT the repository's, in a repository that is
    NOT sealed-only, types the category's `reindex` of the artifact's OWN folder. No sealed list tells the engine
    that the key is another one: the record does not stand for that call, the folder is read by its clear part,
    and the record leaves the artifact's own UID (the `reindex` answers its own caller the record that it
    dropped). The planted folder, left out until then, answers the holder AT ONCE, and the holder writes into it
    in clear; nothing is left out, refused or said. The holder's index run of the protected repository mends it.
    An index run of the protected repository WITHOUT a key does not take the record again: for that call it
    stands, and the run says so. (In a sealed-only repository that `reindex` drops no record: its story is below.)"""
    assert how.endswith('a made-up key') and not strict
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    rc, said = holder.cx('repo', 'reindex', 'r-open', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and says_the_pair(said) and never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST), (said[-600:], h['rc'], h['names'])

    one = with_a_made_up_key(nobody, 'a reindex of the own folder', uid)[0]
    # nothing is left out, refused or said - the `reindex` answers its own caller the record that it dropped
    assert one['return'] == 0 and one['error'] == '' and one['dropped'] == 1 and one['left out'] == [] and one['stood'] == [], one
    # the planted folder answers the holder at once
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and answers_planted(h, planted) and h['pairs'] == [], (h['rc'], h['names'], h['error'][:300])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] == 0 and U.in_clear(plain) != [], (w['rc'], w['error'][:300], U.in_clear(plain))

    # a holder's index run of the protected repository mends it
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST), (rc, said[-600:], h['rc'], h['names'])

    # ... and an index run of the protected repository WITHOUT a key takes no record: it stands, and the run says so
    rc, said = nobody.cx('repo', 'reindex', 'r-team', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and STANDS in said, (rc, said[-900:])
    assert never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST), (h['rc'], h['names'], h['error'][:600])


@KINDS
@ORDERS
def test_a_call_that_names_the_repository_is_answered_no_folder_elsewhere_and_a_holders_protect_writes_the_clear_part_again(tmp_path, order, strict):
    """The clear part of p1 changed in place, a folder with p1's own UID in the plain repository, the index run of
    a pull without the key. On the machine that opened the protected repository that run hands the planted folder
    nothing - the record of p1 stands, a folder is left out and the run says so -, so the holder who asks by the
    UID alone is never answered the planted folder (the story that began with that folder answering has no command
    left that brings it about for a call without the key or for a holder). A call that NAMES the repository with
    the UID is answered no folder elsewhere either: where the protected repository comes first in the home's list
    it is answered the artifact of that repository - in a sealed-only repository nobody, "not found": its list
    does not vouch for the changed clear part -, and where the plain one comes first it is refused and told both
    folders, as the call by the UID alone. Then the holder's `cx protection protect` of the repository: the clear
    part is written again from the sealed whole, and the repository is indexed. From then on the pair is KNOWN to
    every call, whoever runs the index - a call with no key, the holder, a call that hands a made-up key -:
    where the protected repository comes first the artifact answers and the holder's write stays sealed in it,
    where the plain one comes first a lookup or a write by the UID is refused and names both folders - and
    nothing of the holder's lands in clear, with the repository named or without it."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and says_the_pair(said), (rc, said[-600:])
    assert never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST, vouched = not strict), (h['rc'], h['names'], h['error'][:600])

    # the repository named with the UID: the artifact of that repository, nobody, or the refusal - never a folder elsewhere
    named = U.asked(holder, 'demo.person', 'load', 'r-team:' + uid)
    assert never_the_folder_elsewhere(named, uid, real, planted, order is TEAM_FIRST, vouched = not strict), (named['rc'], named['names'], named['paths'], named['error'][:600])

    # the holder's protect (the line of the hand is there until then)
    assert U.uid_of(real) == NEW
    rc, said = holder.cx('protection', 'protect', 'r-team', '--identity=t-machine', '-q')
    assert rc == 0 and U.uid_of(real) == uid, said[-600:]

    def the_holder_asks(after):
        h = U.asked(holder, 'demo.person', 'load', uid)
        assert never_the_folder_elsewhere(h, uid, real, planted, order is TEAM_FIRST), (after, h['rc'], h['names'], h['error'][:600])

    the_holder_asks('protect')
    for who, name in ((nobody, 'r-open'), (nobody, 'r-team'), (holder, 'r-open'), (nobody, 'r-open')):
        rc, said = who.cx('repo', 'reindex', name, '-q')
        assert rc == 0 and STANDS not in said, said[-600:]                # (the clear file names the UID again: nothing stands against it)
        the_holder_asks((who is holder, name))
    # ... and a call that hands a key which is not the repository's finds the clear part right, in both kinds: its
    # index run answers the folder that it left out
    one = with_a_made_up_key(nobody, 'the index run of the plain repository', uid)[0]
    assert one['return'] == 0 and one['left out'] != [], one
    the_holder_asks('the index run of a made-up key')

    second, third = U.PRIVATE + '-2', U.PRIVATE + '-3'
    named = U.asked(holder, 'demo.person', 'load', 'r-team:' + uid)
    assert never_the_folder_elsewhere(named, uid, real, planted, order is TEAM_FIRST), (named['rc'], named['names'], named['paths'], named['error'][:600])
    w = U.asked(holder, 'demo.person', 'update', 'r-team:' + uid, '--meta.salary=' + second, '-q')
    assert (w['rc'] == 0) == (order is TEAM_FIRST) and U.in_clear(plain, second) == [] and U.in_clear(team, second) == [], (w['rc'], w['error'][:300])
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


############################################################ an index that the engine builds by itself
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
def test_an_index_that_the_engine_builds_by_itself_is_made_again_with_the_keys_that_open(tmp_path, who, strict):
    """The index runs that the engine starts by itself. A hand changed the clear part of p1 in place and put a
    folder with p1's own UID into the plain repository; every index run so far is the holder's, so the pair is
    known. Then the index folder of the home is gone, and the engine builds the index for the call that meets
    that. A program that HANDS the key with that call: the index run is the call's, and the pair is known as
    before. A machine whose key opens BY ITSELF: the key is opened by a call of its own, which holds none and
    meets the missing index first - that index is built without the key, from the clear files. The engine notes
    that a run was made while the keys were being opened, and makes the index run of the protected repositories
    that opened AGAIN, with their keys, before the command goes on: the pair is known to the very command that
    met the missing index - the holder is answered the artifact (in a sealed-only repository nobody), never the
    planted folder, and what the holder writes by the UID lands in no clear file. The holder's `cx --reindex`
    finds the pair as it was, and says it. And the command that met the missing index says that a folder was
    left out."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')

    def the_pair_is_known():
        h = U.asked(holder, 'demo.person', 'load', uid)
        return never_the_folder_elsewhere(h, uid, real, planted, True, vouched = not strict), (h['rc'], h['names'], h['error'][:600])

    for name in TEAM_FIRST:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, rc, said[-600:])
    assert says_the_pair(said), said[-600:]
    known, answered = the_pair_is_known()
    assert known, answered

    index = tmp_path / 'home' / 'index'
    assert index.is_dir()

    if who == 'a program that hands the key':
        o = told(nobody, HANDED, 'HANDED', U.TEAM_UID)
        assert o == {'the machine holds the key': True, 'the index was gone': True, 'find': 0, 'the index is there again': True}, o
        known, answered = the_pair_is_known()
        assert known, answered
        return

    shutil.rmtree(index)
    a = U.asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and index.is_dir() and not answers_planted(a, planted), (a['rc'], a['names'], a['error'][:300])
    # the pair is known to the next command, with no index run typed in between
    known, answered = the_pair_is_known()
    assert known, answered

    rc, said = holder.cx('--reindex', '-q')
    assert rc == 0 and 'two folders' in said, (rc, said[-600:])
    known, answered = the_pair_is_known()
    assert known, answered
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert (w['rc'] == 0) == (not strict) and U.in_clear(plain) == [] and U.in_clear(team) == [], (w['rc'], w['error'][:300], U.in_clear(plain))

    # ... and the command that met the missing index said that a folder was left out
    assert says_the_pair(a['said']), a['said'][-900:]


############################################################ the command that brings the repository into the home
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
def test_the_holders_plug_of_the_protected_repository_is_followed_by_an_index_run_with_its_key(tmp_path, monkeypatch, line, strict, plugged):
    """The command that brings the protected repository into the home. A command line holds the key of the
    repositories that are protected repositories of the home when it STARTS - on a machine whose key opens by
    itself too -, and `cx repo plug <folder>` starts when the repository is not in the home's list: its first index
    run holds no key, typed by the holder too, and reads the clear files. On a machine whose key opens by itself
    the command then opens the key of what it brought in and makes the index run of that repository AGAIN, with
    the key: what the index holds of it is what a holder's run reads, not what its clear files say. Every command
    here is the holder's: the protected repository is unplugged, a hand changes the clear part of p1 and puts a
    folder with p1's own UID into the plain repository, the plain repository is indexed, the protected one is
    plugged. From that plug on the pair is known: the holder who asks or writes by the UID - or by the name, with
    the repository in front of it - is refused and told both folders (the plain repository comes first in the
    home's list now), and nothing of the holder's lands in clear. With the plain repository plugged AFTER the
    protected one, the protected one comes first: the plug of the plain repository starts with the key, leaves
    the planted folder out, and the artifact answers. A first `cx repo pull` of the repository ends as a plug
    does. The holder's index run of the protected repository finds everything as the plug left it. The control,
    the line as it was: the same. And the command that made the pair known SAYS it."""
    pulled = plugged.endswith('pull')
    if pulled and shutil.which('git') is None:
        pytest.skip('no git here')
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    real = team / 'demo.person' / 'p1'
    both = plugged.endswith('r-open')
    changed = line == 'the line changed'

    for name in (['r-team', 'r-open'] if both else ['r-team']):
        rc, said = holder.cx('repo', 'unplug', name, '-q')
        assert rc == 0, (name, rc, said[-600:])
    if changed:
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
    if both:
        assert rc == 0 and not says_the_pair(said), (rc, said[-600:])     # (the plain repository is not in the home yet: no pair)
        rc, said = holder.cx('repo', 'plug', str(plain), '-q')
    assert rc == 0, (rc, said[-600:])
    plug_said = said

    # from that plug on the pair is known: the holder is never answered the planted folder, and writes nothing in clear
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert never_the_folder_elsewhere(h, uid, real, planted, both), (h['rc'], h['names'], h['error'][:600])
    named = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert never_the_folder_elsewhere(named, uid, real, planted, both), (named['rc'], named['names'], named['error'][:600])

    # the holder's index run of the protected repository finds everything as the plug left it
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and 'two folders' in said and never_the_folder_elsewhere(h, uid, real, planted, both), (rc, said[-600:], h['rc'], h['names'], h['error'][:600])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert (w['rc'] == 0) == both and U.in_clear(plain) == [] and U.in_clear(team) == [], (w['rc'], w['error'][:300], U.in_clear(plain), U.in_clear(team))

    # ... and the command that made the pair known said it
    assert says_the_pair(plug_said) and plug_said.count('is in two folders') == 1, plug_said[-900:]


@KINDS
@ORDERS
def test_the_limit_does_not_come_about_where_every_index_run_and_command_holds_the_key(tmp_path, order, strict):
    """The same hand in the clear part of p1, the same folder with p1's own UID in the plain repository - then the
    index run of the plain repository, the reindex of the folder, an add with the UID, a copy and a move that name
    it and an update by it, each by the HOLDER: a command line of a machine whose key opens by itself, started
    when the protected repository is in the home's list - so every command that writes the index HOLDS the key
    (the plug of the repository and an index that the engine builds by itself hold none at first, and their index
    run is made again with it: their stories are above): the pair is known. Where the protected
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
    knows. None hands a key, none is repeated in what is said - not by a line that the parser itself refuses (a
    flag with three dashes, a word below the word) either - and a debug log, asked for on that very line, keeps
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

    # ... nor does a line that the PARSER refuses repeat a key - a flag with three dashes, a word below the word
    files['g.json'] = tmp_path / 'g.json'
    files['g.json'].write_text(json.dumps({'protection_keys': made_up}), encoding = 'utf-8')
    not_refused, taken, repeated = [], [], []
    for name, words in (('three dashes', ['---protection_keys.%s=%s' % (T, made_up)]),
                        ('a word below the key', ['--protection_keys.%s=%s' % (T, made_up), '--protection_keys.%s.x=1' % T]),
                        ('the word as text, and a word below it', ['--protection_keys=' + made_up, '--protection_keys.x=1']),
                        ('the word in a file, and a word below the key', ['@' + str(files['a.json']), '--protection_keys.%s.x=1' % T]),
                        ('the word as text in a file, and a word below it', ['@' + str(files['g.json']), '--protection_keys.x=1'])):
        a = U.asked(nobody, 'demo.person', 'find', *words)
        if a['rc'] == 0:
            not_refused.append(name)
        if [p for p in a['paths'] if 'r-team' in p]:
            taken.append(name)
        if made_up in a['said']:
            repeated.append(name)
    assert not_refused == [] and taken == [] and repeated == [], (not_refused, taken, repeated)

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


INDEX_RUNS = ['the index run of the repository, then of the plain one', 'the index run of everything']


def the_holders_index_runs(run):
    """The index runs of a story, as the holder types them: `cx repo reindex <repository>` of the protected
    repository and then of the plain one - or `cx --reindex`, which indexes everything anew."""
    return [('repo', 'reindex', 'r-team', '-q'), ('repo', 'reindex', 'r-open', '-q')] if run == INDEX_RUNS[0] else [('--reindex', '-q')]


@pytest.mark.parametrize('run', INDEX_RUNS)
@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_while_the_repository_stays_locked_the_holders_own_index_runs_leave_its_records_as_they_are(tmp_path, strict, run):
    """A repository that STAYS LOCKED, on the machine that opened it. Whoever writes the folder can make it not
    open: one more changed line of a clear file - the UID in the line `artifact:` of the repository's `_cmr.yaml`
    (the folder is "not as registered" then). The home's list of repositories keeps that this machine opened the
    protected repository in the folder: the folder is that repository here, whatever its clear files say. The pair
    was KNOWN (the holder indexed both repositories). From that line on every command of the holder says "stays
    locked", and the holder's own index runs hold no key: `cx repo reindex <repository>` does not index the folder
    again, and says so, and `cx --reindex` leaves its records as they are. The record is NOT handed to the planted
    folder: the holder who asks by the UID is not answered it, a call without the key is not either, and nothing
    that the holder writes lands in clear. With the line put back, the holder's index run of the protected
    repository holds the key again, and the pair is known as it was."""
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
    before = {name: U.files_of(folder) for name, folder in folders.items()}

    # the line alone, before any index run: nothing opens, the command says that the repository stays locked
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [] and stays_locked(a['said'], team) == 1 and not answers_planted(a, planted), (a['rc'], a['names'], a['said'][-900:])

    # the holder's own index runs hold no key now - and take no record of the folder that stays locked away: the
    # planted folder is not answered, to the holder or to a call without the key, and nothing lands in clear
    for words in the_holders_index_runs(run):
        rc, said = holder.cx(*words)
        assert rc == 0 and stays_locked(said, team) == 1, (words, rc, said[-1200:])
        if words[:3] == ('repo', 'reindex', 'r-team'):
            assert 'is not indexed again, and its records stay as they are: it stays locked' in said and 'Not indexed again - it stays locked: repository "r-team"' in said, said[-1200:]
        elif words[:3] == ('repo', 'reindex', 'r-open'):
            assert 'left out' in said and 'two folders' in said, said[-1200:]         # (the pair is known as it was, and said)
        for who in (holder, nobody):
            a = U.asked(who, 'demo.person', 'load', uid)
            assert a['rc'] != 0 and a['names'] == [] and a['paths'] == [] and not answers_planted(a, planted), (words, who is holder, a['rc'], a['names'], a['error'][:300])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and U.in_clear(tmp_path) == [], (w['rc'], w['error'][:300], U.in_clear(tmp_path))
    assert {name: U.files_of(folder) for name, folder in folders.items()} == before

    # the folder put right: then the holder's index run of the protected repository holds the key, and the pair
    # is known as it was
    cmr.write_text(text, encoding = 'utf-8')
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0 and 'stays locked' not in said and 'left out' in said and 'two folders' in said, (rc, said[-600:])
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert not answers_planted(a, planted) and 'stays locked' not in a['said']
    assert (a['rc'] != 0 and a['names'] == []) if strict else (a['rc'] == 0 and a['names'] == [U.REAL]), (a['rc'], a['names'])


@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_the_limit_in_a_home_that_keeps_no_word_of_the_folder_while_the_repository_stays_locked_the_holders_own_index_runs_hold_no_key(tmp_path, strict):
    """THE LIMIT, and a repository that STAYS LOCKED - in a home whose list of repositories keeps no word of the
    folder: an engine of before the word left the home so, and the machine knows the repository by the pin of its
    key alone. A command line holds the key of the repositories that are protected repositories of the home when
    it starts AND THAT OPEN THEN. Whoever writes the folder can make it not open: one more changed line of a clear
    file - the UID in the line `artifact:` of the repository's `_cmr.yaml` (the folder is "not as registered"
    then). The pair was KNOWN (the holder indexed both repositories). From that line on every command of the
    holder says "stays locked", and the holder's own `cx repo reindex <repository>` and `cx --reindex` are index
    runs WITHOUT the key: they hand the record to the planted folder, the holder who asks by the UID is answered
    it and writes into it in clear, and nothing is said of the pair. With the line put back, the holder's index
    run of the protected repository holds the key again and mends it."""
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
    # (the word is taken away after the last command that opened the key: such a command keeps it again)
    assert no_word_of_the_folder(holder) == 1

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
def test_the_holders_reindex_that_takes_a_folders_new_name_is_followed_by_an_index_run_with_its_key(tmp_path, line):
    """The command that lets the home take a folder's new name. The holder gave the folder of a plain repository
    of the home (`r-spare`) to the protected repository - its files, whole, with the descriptor and the key file -
    and types `cx repo reindex <folder> --take_identity`. When that command starts, the folder is no protected
    repository of the home (it is "not as registered": nothing of it opens): its first index run holds no key,
    typed by the holder too, and reads the clear files. On a machine whose key opens by itself the command then
    opens the key of the repository whose name the folder took and makes its index run AGAIN, with the key. With a
    changed clear part of p1 and a folder with p1's own UID in another plain repository, the pair is known from
    that command on: the holder who asks or writes by the UID - or by the name, with the repository in front of
    it - is refused and told both folders (the plain repository comes first in the home's list), and nothing of
    the holder's lands in clear. The holder's `cx repo reindex <repository>` finds everything as that command
    left it. The control, the line as it was: the same. And the command that made the pair known SAYS it."""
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
    took_said = said
    real = spare / 'demo.person' / 'p1'
    # from that command on the pair is known: the planted folder does not answer the holder, and nothing lands in clear
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert U.refused_for_both(a, uid, real, planted), (a['rc'], a['names'], a['error'][:600])
    named = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert U.refused_for_both(named, uid, real, planted), (named['rc'], named['names'], named['error'][:600])
    # the holder's index run of the protected repository finds everything as that command left it
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert rc == 0 and 'two folders' in said and U.refused_for_both(a, uid, real, planted), (rc, said[-600:], a['rc'], a['names'])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and U.in_clear(plain) == [] and U.in_clear(spare) == [], (w['rc'], w['error'][:300], U.in_clear(plain), U.in_clear(spare))

    # ... and the command that made the pair known said it
    assert says_the_pair(took_said) and took_said.count('is in two folders') == 1, took_said[-900:]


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


NO_LONGER_SAID = {GONE[0]: 'its key file (_cmr.protected.fpk) is not in the folder any more', GONE[1]: 'the block "protected:" is not in its _cmr.yaml any more'}


@KINDS_X
@pytest.mark.parametrize('what', GONE)
def test_a_folder_without_its_key_file_or_its_block_stays_locked_on_the_machine_that_opened_it_and_nothing_is_written_in_clear(tmp_path, what, strict):
    """The block and the key file, on the machine that opened the repository. Whoever writes the folder takes
    either away, with no key. The home's list of repositories keeps that this machine opened a protected
    repository in the folder: the folder is that repository here whatever its clear files say, and it STAYS LOCKED
    until it is put right. A call without the key is answered nothing of it, as before the hand; every command of
    the HOLDER says that the repository stays locked and what is gone, reads nothing of it, and writes nothing
    into it - an `update`, an `add`, with the repository in front of the name or without it: nothing lands in
    clear. `cx protection status <repository>` says what is gone and how the folder is put right. Put right - the
    key file put back as it was; the block put back by `protect`, which opens the key first -, the repository is
    what it was: what its sealed files held is all there."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team = folders['r-team']
    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert rc == 0 and 'r-team: protected' in said, said[-600:]                       # (while nothing is taken away)
    assert U.asked(nobody, 'demo.person', 'load', 'r-team:p1')['rc'] != 0             # locked = hidden
    assert U.asked(holder, 'demo.person', 'load', 'r-team:p1')['names'] == [U.REAL]   # (the name is sealed: the holder reads it)

    file, kept = a_hand_in_the_folder(team, what)
    before = U.files_of(team)

    a = U.asked(nobody, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] != 0 and a['names'] == [] and a['paths'] == [], (a['rc'], a['error'][:200])     # hidden as it was
    a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] != 0 and a['names'] == [] and a['paths'] == [], (a['rc'], a['error'][:200])     # ... for the holder too
    assert stays_locked(a['said'], team) == 1 and NO_LONGER_SAID[what] in a['said'], a['said'][-900:]
    for words in (('update', 'r-team:p1', '--meta.salary=' + U.PRIVATE), ('update', 'p1', '--meta.bonus=' + U.PRIVATE),
                  ('update', uid, '--meta.more=' + U.PRIVATE), ('add', 'r-team:p7', '--meta.salary=' + U.PRIVATE)):
        w = U.asked(holder, 'demo.person', *words, '-q')
        assert w['rc'] != 0 and stays_locked(w['said'], team) == 1, (words, w['rc'], w['error'][:300])
    assert U.in_clear(tmp_path) == [] and U.files_of(team) == before

    # `cx protection status` is the question: it says that the folder stays locked, what is gone, and both ways on
    rc, said = holder.cx('protection', 'status', 'r-team')
    assert rc == 0 and 'STAYS LOCKED on this machine' in said and 'kept as protected: True' in said and \
        'stays locked: %s' % ('key' if what == GONE[0] else 'block') in said, (rc, said[-1500:])
    assert 'the repository stays locked on this machine - ' + NO_LONGER_SAID[what] in said and 'cx protection forget r-team, from a shell' in said and \
        ('To put it right: put the key file back as it was' if what == GONE[0] else 'To put it right: cx protection protect <repository> puts the block back') in said, said[-1500:]
    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert (rc != 0 and '_cmr.protected.fpk' in said) if what == GONE[0] else (rc == 0 and 'r-team: NOT protected - and it STAYS LOCKED' in said), (rc, said[-600:])

    # put right
    if what == GONE[0]:
        rc, said = holder.cx('protection', 'protect', 'r-team', '--identity=t-machine', '-q')
        assert rc != 0 and 'put the key file back' in said and U.files_of(team) == before, (rc, said[-400:])
        file.write_bytes(kept)
    rc, said = holder.cx('protection', 'protect', 'r-team', '--identity=t-machine', '-q')
    assert rc == 0 and U.in_clear(tmp_path) == [], (rc, said[-600:])
    if what == GONE[1]:
        # (the block is put back - with the word of a sealed-only repository where it was one: this machine remembers it)
        assert 'r-team is protected again with the key it had' in said and ('sealed-only, as it was' in said) is strict and U.A.block_of(team) is not None, said[-900:]
        assert bool(U.A.block_of(team).get('sealed_only')) is strict, U.A.block_of(team)
    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert rc == 0 and 'r-team: protected%s' % (' (sealed only)' if strict else '') in said and 'STAYS LOCKED' not in said and 'stays locked' not in said, said[-600:]
    assert U.asked(nobody, 'demo.person', 'load', 'r-team:p1')['rc'] != 0             # locked = hidden, as it was
    # ... and what the sealed files held is all there: nothing was written in clear meanwhile
    a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] == 0 and a['names'] == [U.REAL] and 'stays locked' not in a['said'], (a['rc'], a['names'], a['said'][-600:])


@KINDS_X
@pytest.mark.parametrize('what', GONE)
def test_the_limit_once_the_machine_forgot_the_folder_one_without_its_key_file_or_its_block_is_a_plain_repository_and_a_holder_writes_in_clear(tmp_path, what, strict):
    """THE LIMIT of the block and of the key file (the page, "What it does not do"), where the home's list of
    repositories keeps no word of the folder - here on the holder's own word, `cx protection forget <repository>`
    from a shell, said of a folder that stays locked (it takes that word away, and nothing else of what the
    machine remembers); a machine that never opened the repository there, or a home that an engine of before the
    word left, is in the same place. A folder is a protected repository of such a home while its `_cmr.yaml` holds
    the block AND the key file lies beside it. Whoever writes the folder takes either away, with no key. From
    then on the folder is a plain repository for every command but `protect`, `unprotect` and `status` - on the
    machine whose key opens by itself too -, and the commands that read and write there do not say so: a call
    without the key is answered the artifact that the lock hid, and what the HOLDER writes - an `update`, an
    `add`, with the repository in front of the name or without it - is written in clear in the folder.
    `cx protection status <repository> --open` is the question: it answers `protected` only where the block is
    there and the key opens - and a question changes nothing of what the folder is. Put right, `protect` deals
    with what was written in clear meanwhile as with every clear file that waits: a sealed-only repository counts
    it and asks; one that is not seals it - and the meta that an `update` wrote in clear is then the artifact's
    whole meta: what its sealed whole held before is gone."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team = folders['r-team']
    rc, said = holder.cx('protection', 'status', 'r-team', '--open', '--identity=t-machine')
    assert rc == 0 and 'r-team: protected' in said, said[-600:]                       # (while nothing is taken away)
    assert U.asked(nobody, 'demo.person', 'load', 'r-team:p1')['rc'] != 0             # locked = hidden
    assert U.asked(holder, 'demo.person', 'load', 'r-team:p1')['names'] == [U.REAL]   # (the name is sealed: the holder reads it)

    file, kept = a_hand_in_the_folder(team, what)

    # the folder stays locked on this machine, which opened the repository in it - until the holder says that the
    # machine is to forget the folder: the word of the home's list is taken away, and nothing else
    a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] != 0 and stays_locked(a['said'], team) == 1, (a['rc'], a['said'][-600:])
    pins = list((tmp_path / 'home').rglob('protection-pins/data.json'))
    assert len(pins) == 1, pins
    remembered = pins[0].read_bytes()
    rc, said = holder.cx('protection', 'forget', 'r-team')
    assert rc == 0 and 'this machine no longer keeps that the folder holds a protected repository' in said and 'a plain repository' in said, (rc, said[-900:])
    as_it_was = pins[0].read_bytes() == remembered
    assert no_word_of_the_folder(holder) == 0 and as_it_was                           # (no word is left; what the machine remembers beside it stays)
    rc, said = holder.cx('protection', 'forget', 'r-team')                            # (said twice: nothing more to forget)
    assert rc == 0 and 'this machine kept nothing of a protected repository in this folder' in said, (rc, said[-900:])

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
    assert 'r-team: protected' not in said and 'STAYS LOCKED' not in said, said[-600:]
    assert (rc != 0 and '_cmr.protected.fpk' in said) if what == GONE[0] else (rc == 0 and 'NOT protected' in said), (rc, said[-600:])
    # (what the folder is for the next command, after that question: asked here, and looked at when the story ends)
    after_the_question = U.asked(nobody, 'demo.person', 'load', 'r-team:p1')
    kept_again = no_word_of_the_folder(nobody)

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

    # ... and the question `status --open`, asked of the folder that the machine was told to forget, changed
    # nothing: the home's list kept no word of the folder after it, and the folder was the plain repository that
    # it was before the question (the story took a word that it found there away again, to go on as above)
    assert kept_again == 0 and after_the_question['rc'] == 0 and U.PRIVATE in after_the_question['said'], \
        (kept_again, after_the_question['rc'], after_the_question['error'][:200])


@pytest.mark.parametrize('run', INDEX_RUNS)
@KINDS_X
@pytest.mark.parametrize('what', GONE + [NO_KEY_FILE])
def test_where_the_machine_does_not_open_the_key_the_holders_index_runs_leave_the_records_of_the_repository_as_they_are(tmp_path, what, strict, run):
    """The cases in which the machine does not open the key, on the machine that opened the repository before -
    the home's list of repositories keeps that it did, in the line of the folder. The key file removed, or the
    block taken out of `_cmr.yaml`: the folder no longer says what the machine remembers of it and STAYS LOCKED -
    every command of the holder says so, and what is gone. The key file replaced by what is no key file: the
    folder says all that it said, and is locked - no command says "stays locked". The pair was KNOWN (the holder
    indexed both repositories). After the hand the holder's own `cx repo reindex <repository>` and `cx --reindex`
    are index runs WITHOUT the key, and take no record of the repository away: a folder that stays locked is not
    indexed again, and the run says so; the records of a repository that the run does not open stay in the index as
    they were, and the run says so. The record is NOT handed to the planted folder: the holder who asks by the
    UID is not answered it, a call without the key is not either, and nothing that the holder writes lands in
    clear. With the file as it was, the holder's index run of the protected repository holds the key again."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    for name in TEAM_FIRST:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, said[-600:])
    assert 'left out' in said and 'two folders' in said, said[-600:]                 # (the pair is known, and said)

    file, kept = a_hand_in_the_folder(team, what)
    before = {name: U.files_of(folder) for name, folder in folders.items()}

    for words in the_holders_index_runs(run):
        rc, said = holder.cx(*words)
        assert rc == 0, (words, rc, said[-1200:])
        if what == NO_KEY_FILE:
            assert 'stays locked - ' not in said, (words, said[-1200:])
        else:
            assert stays_locked(said, team) == 1 and NO_LONGER_SAID[what] in said, (words, said[-1200:])
        if words[:3] == ('repo', 'reindex', 'r-team') and what == NO_KEY_FILE:
            assert '1 folder(s) of a protected repository that this machine remembers stay in the index as they were' in said and \
                'this run does not open the repository' in said, said[-1200:]
        elif words[:3] == ('repo', 'reindex', 'r-team'):
            assert 'is not indexed again, and its records stay as they are: it stays locked' in said and 'Not indexed again - it stays locked: repository "r-team"' in said, said[-1200:]
        elif words[:3] == ('repo', 'reindex', 'r-open'):
            assert 'left out' in said and 'two folders' in said, said[-1200:]         # (the pair is known as it was, and said)
        for who in (holder, nobody):
            a = U.asked(who, 'demo.person', 'load', uid)
            assert a['rc'] != 0 and a['names'] == [] and a['paths'] == [] and not answers_planted(a, planted), (words, who is holder, a['rc'], a['names'], a['error'][:300])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and U.in_clear(tmp_path) == [], (w['rc'], w['error'][:300], U.in_clear(tmp_path))
    assert {name: U.files_of(folder) for name, folder in folders.items()} == before

    # the file as it was: then the holder's index run of the protected repository holds the key, and the pair is
    # known as it was
    file.write_bytes(kept)
    rc, said = holder.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0 and 'left out' in said and 'two folders' in said and 'locked' not in said, (rc, said[-600:])
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert not answers_planted(a, planted) and 'stays locked' not in a['said'], (a['rc'], a['names'])
    assert (a['rc'] != 0 and a['names'] == []) if strict else (a['rc'] == 0 and a['names'] == [U.REAL]), (a['rc'], a['names'])


@KINDS_X
@pytest.mark.parametrize('what', GONE + [NO_KEY_FILE])
def test_the_limit_in_a_home_that_keeps_no_word_of_the_folder_where_the_machine_does_not_open_the_key_and_nothing_says_so_the_holders_index_runs_hold_no_key(tmp_path, what, strict):
    """THE LIMIT, and the cases in which NOTHING says that the machine does not open the key - in a home whose list
    of repositories keeps no word of the folder (an engine of before the word left the home so: the machine knows
    the repository by the pin of its key alone): the key file removed or the block taken out of `_cmr.yaml` (the
    folder is no protected repository of the home then), and the key file replaced by what is no key file (it is
    one, and locked). The pair was KNOWN (the holder indexed both repositories). After the hand no command says
    "stays locked", and the holder's own `cx repo reindex <repository>` and `cx --reindex` are index runs WITHOUT
    the key: they hand the record to the planted folder, the holder who asks by the UID is answered it and writes
    into it in clear, and nothing is said of the pair. With the file as it was, the holder's index run of the
    protected repository holds the key again and mends it."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    a_hand_changes_the_clear_part(team, uid)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    for name in TEAM_FIRST:
        rc, said = holder.cx('repo', 'reindex', name, '-q')
        assert rc == 0, (name, said[-600:])
    assert 'left out' in said and 'two folders' in said, said[-600:]                 # (the pair is known, and said)

    file, kept = a_hand_in_the_folder(team, what)
    # (the word is taken away after the last command that opened the key: such a command keeps it again)
    assert no_word_of_the_folder(holder) == 1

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


############################################################ a record that stands keeps the clear part alone
RECORDS = '''
import json, os, sys
from cmeta import CMeta

box = sys.argv[1]
cm = CMeta()
inside = os.path.normcase(os.path.abspath(box)) + os.sep
r = cm.repos.find_in_index('demo.person', None, only_uids = True, skip_uids = True)
records = ((r.get('index') or {}).get(cm.repos.KEY_INDEX_UIDS) or {})
print('RECORDS ' + json.dumps(sorted([os.path.relpath(str(x.get('path')), box).replace(os.sep, '/'), sorted(x.get('cmeta') or {})]
                                     for x in records.values() if os.path.normcase(os.path.abspath(str(x.get('path') or ''))).startswith(inside))))
'''


@KINDS
def test_the_holders_protect_indexes_as_a_holder_and_a_record_that_stands_keeps_the_clear_part_alone(tmp_path, strict):
    """The index of a home that held the repository in clear keeps the WHOLE meta of each artifact. (1) The holder
    writes the repository back in clear, a program removes the folder of p2, and `protect` seals it again: the
    index run at the end of that `protect` is the holder's own - the record of p2 leaves, and no record holds more
    than the clear part. (2) The index of the clear time is put back by hand - what a home holds that indexed the
    repository before it was sealed elsewhere, and whose machine has opened it since. An index run WITHOUT the key
    takes what is more than the clear part out of the record of p1, which stands (the run cannot open the
    repository); the record of p2 leaves - no folder lies at its path, and that is so for every call; the holder
    reads as before."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, index, aside = folders['r-team'], tmp_path / 'home' / 'index', tmp_path / 'index-of-the-clear-time'
    p1, p2 = 'r-team/demo.person/p1', 'r-team/demo.person/p2'

    def records():
        return dict((path, set(words)) for path, words in told(nobody, RECORDS, 'RECORDS', str(tmp_path)) if path.startswith('r-team/'))

    def not_clear():
        # (what `status` counts: the records of the repository that hold more than the clear part)
        return (holder.answer('protection', 'status', 'r-team', '--unattended')[1].get('status') or {}).get('index_not_clear')

    rc, said = holder.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')
    assert rc == 0, said[-600:]
    clear_time = records()
    assert sorted(clear_time) == [p1, p2] and all(words - CLEAR_WORDS for words in clear_time.values()), clear_time
    shutil.copytree(index, aside)
    shutil.rmtree(team / 'demo.person' / 'p2')

    # (1) the holder's protect: its own index run is a holder's
    rc, said = nobody.cx('protection', 'protect', 'r-team', '--unattended', '-q')
    assert rc == 0, said[-600:]
    after = records()
    assert sorted(after) == [p1] and not after[p1] - CLEAR_WORDS, after
    assert not not_clear()

    # (2) the index of the clear time, and an index run without the key
    shutil.rmtree(index)
    shutil.copytree(aside, index)
    before = records()
    assert sorted(before) == [p1, p2] and all(words - CLEAR_WORDS for words in before.values()) and not_clear() == 2, (before, not_clear())
    rc, said = nobody.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0, said[-600:]
    stood = records()
    assert sorted(stood) == [p1] and not stood[p1] - CLEAR_WORDS, stood
    assert not not_clear()
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and h['names'] == [U.REAL], (h['rc'], h['names'], h['error'][:300])


OTHER_HANDS = [('the word sealed_only taken out of the block', True), ('the sealed list removed', True), ('_cmr.yaml removed', True),
               ('_cmr.yaml removed', False), ('the line artifact: of _cmr.yaml changed to another UID', True),
               ('the line artifact: of _cmr.yaml changed to another UID', False)]
OTHER_SAID = {'the word sealed_only taken out of the block': 'the word "sealed_only" is not in the block "protected:" of its _cmr.yaml any more',
              'the sealed list removed': 'its sealed list (_cmr.sealed.fpk) is not in the folder',
              '_cmr.yaml removed': 'its _cmr.yaml is not there or cannot be read'}


@pytest.mark.parametrize('what,strict', OTHER_HANDS, ids = ['%s - %s' % (w, 'sealed-only' if s else 'protected') for w, s in OTHER_HANDS])
def test_whatever_else_the_folder_no_longer_says_of_the_repository_that_this_machine_opened_nothing_is_read_or_written(tmp_path, what, strict):
    """The other hands in the folder of a protected repository that this machine opened, with no key: the word
    `sealed_only` taken out of its block, its sealed list removed, its `_cmr.yaml` removed - the repository STAYS
    LOCKED, and the command says which of them it is - or the line `artifact:` of its `_cmr.yaml` changed to another
    UID - the folder is not as the home registered it, and the command says how that is put right. In each the
    holder is answered nothing of the repository, an update by the UID writes nothing, nothing lands in clear, and
    every file of the folder is the one of before."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team = folders['r-team']
    assert U.asked(holder, 'demo.person', 'load', 'r-team:p1')['names'] == [U.REAL]   # (while nothing is taken away)
    cmr = team / '_cmr.yaml'
    lines = cmr.read_text(encoding = 'utf-8').split('\n')
    if what.startswith('the word'):
        cmr.write_text('\n'.join(l for l in lines if 'sealed_only' not in l), encoding = 'utf-8')
        assert len([l for l in lines if 'sealed_only' in l]) == 1
    elif what.startswith('the sealed list'):
        (team / '_cmr.sealed.fpk').unlink()
    elif what.startswith('_cmr.yaml'):
        cmr.unlink()
    else:
        at = [i for i, l in enumerate(lines) if l.startswith('artifact:')]
        assert len(at) == 1
        lines[at[0]] = lines[at[0]].rsplit(',', 1)[0] + ',00000000000000ee'
        cmr.write_text('\n'.join(lines), encoding = 'utf-8')
    before = U.files_of(team)

    a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.more=' + U.PRIVATE, '-q')
    facts = {'the load': a['rc'], 'names': len(a['names']), 'paths': len(a['paths']), 'the update': w['rc'],
             'in clear': len(U.in_clear(tmp_path)), 'every file is the one of before': U.files_of(team) == before}
    assert a['rc'] != 0 and a['names'] == [] and a['paths'] == [] and w['rc'] != 0, (facts, a['said'][-700:])
    assert facts['in clear'] == 0 and facts['every file is the one of before'], facts
    if what in OTHER_SAID:
        for said in (a['said'], w['said']):
            assert stays_locked(said, team) == 1 and OTHER_SAID[what] in said, (what, said[-900:])
    else:
        for said in (a['said'], w['said']):
            assert 'Put the line back as it was' in said and '--take_identity' in said, (what, said[-900:])


@KINDS
def test_the_limit_a_folder_removed_and_a_categorys_command_without_the_key_gives_its_uid_to_a_folder_elsewhere(tmp_path, strict):
    """THE LIMIT of a removed folder, at a category's own command. Somebody who writes folders and holds no key
    REMOVES the folder of p1 from the protected repository and puts a folder with p1's own UID into the plain one.
    A place where nothing lies is empty for every call: the category's `index` of the planted folder, by a call
    without the key, is not refused - the record goes to that folder, and nothing is said. (While the folder of the
    artifact is there, the same command is refused: the story of a clear part changed in place.)"""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    shutil.rmtree(team / 'demo.person' / 'p1')
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    rc, said = nobody.cx('demo.person', 'index', 'r-open:p1', '-q')
    assert rc == 0 and 'is the UID of an artifact that lies in a protected repository' not in said and 'which still exists' not in said, (rc, said[-700:])
    a = U.asked(nobody, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and answers_planted(a, planted), (a['rc'], a['names'], a['error'][:300])


############################################################ the word is kept when the machine's own key opens
def words_of_the_home(home):
    """What the home's list of repositories keeps of its folders under the key `protected` (read, nothing changed)."""
    listed = json.loads((pathlib.Path(home.path) / 'repos.json').read_text(encoding = 'utf-8'))
    return [line['meta']['protected'] for line in listed.values()
            if isinstance(line, dict) and isinstance(line.get('meta'), dict) and 'protected' in line['meta']]


@KINDS_X
def test_a_machine_that_kept_no_word_of_the_folder_keeps_it_once_its_own_key_opens_the_repository_there(tmp_path, strict):
    """The word of the home's list, on a machine that kept none of the folder: a repository that arrived protected
    (pulled, copied, synced), a home that an engine of before the word left, or - here - the holder's own
    `cx protection forget`, said of a folder that is whole. The folder is a protected repository there by its
    files (its block and its key file). The first command whose own key opens it - the holder's load - keeps the
    word again, with nothing typed, and as sealed-only where the repository is one. From then on the folder is
    that repository on this machine whatever its clear files say: its key file removed by whoever writes the
    folder, the repository stays locked, and nothing is written in clear."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team = folders['r-team']

    def kept():
        # (asked by a command line that opens no key by itself: the question keeps nothing)
        rc, said = nobody.cx('protection', 'status', 'r-team')
        assert rc == 0, said[-600:]
        return 'kept as protected: True' in said

    assert kept() and len(words_of_the_home(nobody)) == 1                             # (the holder's protect kept it)
    rc, said = nobody.cx('protection', 'forget', 'r-team')
    assert rc == 0 and 'the next command that opens its key keeps it again' in said, (rc, said[-600:])
    assert not kept() and words_of_the_home(nobody) == []

    a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] == 0 and a['names'] == [U.REAL], (a['rc'], a['names'], a['error'][:300])
    words = words_of_the_home(nobody)
    assert kept() and [w.get('sealed_only') for w in words] == [strict], words

    a_hand_in_the_folder(team, GONE[0])
    before = U.files_of(team)
    a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] != 0 and a['names'] == [] and a['paths'] == [] and stays_locked(a['said'], team) == 1, (a['rc'], a['said'][-600:])
    w = U.asked(holder, 'demo.person', 'update', uid, '--meta.more=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and stays_locked(w['said'], team) == 1, (w['rc'], w['said'][-600:])
    assert U.in_clear(tmp_path) == [] and U.files_of(team) == before


############################################################ below the commands, in a folder that stays locked
HELD = '''
import json, os, sys
import yaml
from cmeta import CMeta
from cmeta import protected as pr

team, what, uid = sys.argv[1], sys.argv[2], sys.argv[3]
cm = CMeta()
pr.home_of(cm)
real = pr.machine_keys(cm)                    # (the keys of this made-up machine, opened while the folder is whole: never printed)
out = {'keys of the machine': len(real)}


def call(**p):
    p['con'] = False
    p[pr.WORD] = dict(real)
    r = cm.access(p)
    return {'return': r.get('return'), 'found': len([a for a in (r.get('artifacts') or []) if isinstance(a, dict)]),
            'name': str((r.get('cmeta') or {}).get('name') or ''), 'words of the meta': sorted(r.get('cmeta') or {})}


def write(path):
    try:
        with pr.open(path, 'w', encoding = 'utf-8') as f:
            f.write('written below the commands')
        return ['written', '']
    except Exception as e:
        return [type(e).__name__, str(e)]


def read(path):
    try:
        with pr.open(path, 'r', encoding = 'utf-8') as f:
            return ['read', sorted(yaml.safe_load(f.read()) or {})]
    except Exception as e:
        return [type(e).__name__, []]


out['while the folder is whole'] = call(category = 'demo.person', command = 'load', arg1 = 'r-team:p1')
if what == 'the key file removed':
    os.remove(os.path.join(team, '_cmr.protected.fpk'))
else:
    with open(os.path.join(team, '_cmr.yaml'), encoding = 'utf-8') as f:
        cmr = yaml.safe_load(f)
    del cmr['protected']
    with open(os.path.join(team, '_cmr.yaml'), 'w', encoding = 'utf-8', newline = '') as f:
        yaml.safe_dump(cmr, f)
pr.refresh()
out['commands'] = {'load': call(category = 'demo.person', command = 'load', arg1 = 'r-team:p1'),
                   'load by the uid': call(category = 'demo.person', command = 'load', arg1 = uid),
                   'find': call(category = 'demo.person', command = 'find', arg1 = 'r-team:*'),
                   'update': call(category = 'demo.person', command = 'update', arg1 = uid, meta = {'more': 'x'})}
p1 = os.path.join(team, 'demo.person', 'p1')
sealed = sorted(n[:-4] for n in os.listdir(p1) if n.endswith('.fpk') and not n.startswith('_cmeta'))
prev = pr.set_keys(pr.handed(dict(real)))     # (a category's own code, inside a call that was handed the key)
try:
    out['writes'] = {'a new file': write(os.path.join(p1, 'note-below.txt')),
                     'beside a sealed file': write(os.path.join(p1, sealed[0])),
                     'the meta': write(os.path.join(p1, '_cmeta.yaml'))}
    out['the meta read'] = read(os.path.join(p1, '_cmeta.yaml'))
finally:
    pr.set_keys(prev)
print('HELD ' + json.dumps(out))
'''


@KINDS_X
@pytest.mark.parametrize('what', GONE)
def test_with_the_key_handed_nothing_of_a_folder_that_stays_locked_is_read_and_a_write_below_the_commands_says_that_it_stays_locked(tmp_path, what, strict):
    """A folder that stays locked, and a call that HOLDS the key of the repository - one process opened it while
    the folder was whole, and hands it to every call after the hand in the folder (a server's call for a person
    who unlocked; a process that runs on). The key opens nothing there: the commands are answered nothing of the
    repository; below the commands, the engine's own open reads nothing of a meta (not its sealed part with the
    key either), and a write - of a new file, of a file beside a sealed one, of a meta - is refused with the
    sentence of a repository that stays locked: what is gone, and where it is put right. Nothing lands in clear,
    and no file of the folder changes but the one that the hand took."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team = folders['r-team']
    before = U.files_of(team)
    o = told(holder, HELD, 'HELD', str(team), what, uid)
    assert o['keys of the machine'] == 1 and o['while the folder is whole']['return'] == 0 and \
        o['while the folder is whole']['name'] == U.REAL, o['while the folder is whole']                # (the key is the one that opens)
    for name, c in o['commands'].items():
        assert c['return'] != 0 and c['found'] == 0 and not c['name'] and c['words of the meta'] == [], (name, c)
    for name, (kind, text) in o['writes'].items():
        assert kind == 'PermissionError' and 'nothing is written here - the protected repository in' in text and \
            'stays locked - ' + NO_LONGER_SAID[what] in text and 'cx protection status' in text, (name, kind, text[-700:])
    assert o['the meta read'][0] in ('FileNotFoundError', 'PermissionError') and o['the meta read'][1] == [], o['the meta read']
    after = U.files_of(team)
    assert sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k)) == \
        ['_cmr.protected.fpk' if what == GONE[0] else '_cmr.yaml'] and U.in_clear(tmp_path) == []


############################################################ the holder's protect reads the folders themselves
@KINDS
def test_the_holders_protect_indexes_a_folder_that_names_another_artifact_since_the_clear_time_under_the_uid_that_it_names(tmp_path, strict):
    """The index run at the end of the holder's `protect` is the holder's own, though no key is handed to it. The
    holder writes the repository back in clear; a program puts ANOTHER artifact into the folder of p2 - its meta
    names another UID from now on -; `protect` seals the repository again. A run that cannot open the repository
    leaves a record under its UID while its folder is there, and indexes the folder under no other; the holder's
    own run reads the folder itself: the record under the UID of before leaves, the folder is indexed under the
    UID that it names, and the holder loads it by that UID alone. A call without the key is answered neither."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    meta = folders['r-team'] / 'demo.person' / 'p2' / '_cmeta.json'
    rc, said = holder.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')
    assert rc == 0 and meta.is_file(), said[-600:]
    text = meta.read_text(encoding = 'utf-8')
    old = json.loads(text)['artifact']
    assert text.count(old) == 1 and old != NEW
    meta.write_text(text.replace(old, NEW), encoding = 'utf-8')

    rc, said = nobody.cx('protection', 'protect', 'r-team', '--unattended', '-q')
    assert rc == 0, said[-600:]
    a = U.asked(holder, 'demo.person', 'load', NEW)
    assert a['rc'] == 0 and [pathlib.Path(p).name for p in a['paths']] == ['p2'], (a['rc'], a['paths'], a['error'][:300])
    a = U.asked(holder, 'demo.person', 'load', old)
    assert a['rc'] != 0 and a['names'] == [] and a['paths'] == [], (a['rc'], a['paths'])
    for what in (old, NEW):
        a = U.asked(nobody, 'demo.person', 'load', what)
        assert a['rc'] != 0 and a['names'] == [] and a['paths'] == [], (what == NEW, a['rc'], a['paths'])
    assert U.in_clear(tmp_path) == []
