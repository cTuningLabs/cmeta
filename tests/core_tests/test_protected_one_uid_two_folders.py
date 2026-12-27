"""
One UID in two folders, where a protected repository is concerned.

A UID is in clear, also in a sealed-only repository. Somebody who writes ANOTHER repository of the home and holds no
key puts a folder there whose meta carries the UID of an artifact of the protected repository. The index keeps one
of the two folders - the one of the repository that comes first in the home's list - and leaves the other out. In
the default setting (`duplicate_uids: warn`) the folder in the index answered for the UID: where that was the
planted folder, a holder's `load` got the planted copy, and a holder's `update` was written into it in clear.

Now a pair COUNTS where the folder left out lies in a protected repository that the home knows as one by more than
the word of its folder - the call holds its key, or this machine opened it before: the home's list of repositories
keeps that in the line of the folder, and the machine kept a pin of its key - and the folder in the index does not
lie in that repository:

- a lookup that names the pair (the UID, the alias of either folder) is refused and says both folders - nothing is
  read, nothing is written; a lookup of many (a pattern, a tag, everything) goes on without the pair and says so;
- a caller that names the repository of the copy in the index means that copy: as the setting says;
- `cx repo duplicates` says what is known of the repository of each copy; `--fix` offers every answer but the one
  that takes away a copy which the sealed list of its repository, opened by this call, names; Enter skips;
  `--remove_identical` moves nothing of a pair with a copy in a protected repository;
- a folder that only CALLS itself protected (a file named as a key file, a block in _cmr.yaml) makes no pair count;
- a folder of which the home's list keeps that this machine opened a protected repository there IS that repository
  whatever its clear files say by now: one that no longer says so - its block, its sealed list taken away - stays
  locked, and the pair counts as it did; a home that keeps no such word of the folder (an engine of before the
  word left it so, or the holder said `cx protection forget`) knows the repository by its pin, or by the word of
  its folder alone;
- where the index keeps the protected repository's own artifact, and for two plain folders, the answers are the
  ones the setting always gave;
- one name that meets an artifact inside a protected repository and one outside it is not written through, and, in
  a category that has an index, no artifact - nor a record of the index alone - is made with the UID of an artifact
  of a protected repository: not by `add` (with `--virtual` or `--index` too, and by the command `index`), not by a
  `copy` or a `move` that names its target with that UID;
- a lookup of many says a pair only where its pattern, if it has one, meets a copy that the call may see;
- a copy in the index that is deleted, or given another UID, hands the record to the folder left out;
- all of it is asked of the index: a folder that came into a protected repository with no index run is known after
  one, and not before;
- what the machine remembers is read - for a folder of which the home's list keeps no word; for one of which it
  keeps the word nothing is read - through the engine object of the lookup itself, whatever the call may see and
  with nothing of the call set aside (its scope stays, also for the threads of a page), and a pin is asked under
  what is a UID.

Made-up names, throwaway keys of made-up machines. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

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


A = _load('protected_again_helpers_8', 'test_protected_again_only_by_a_holder.py')

TEAM_UID, OPEN_UID, LATE_UID = '1b2c3d4e5f607182', '2c3d4e5f60718293', '4e5f607182930415'
REAL, OTHER, VISITOR, PLANTED = 'The REAL made-up person', 'Another made-up person', 'A made-up visitor', 'PLANTED by somebody without the key'
REAL_TEXT, PLANTED_TEXT = 'about: the REAL text of a made-up person\n', 'about: a PLANTED text\n'
TWO_FOLDERS = 'is in two folders'
IN_PROTECTED = 'it lies in a protected repository of this home'
BY_SETTING = 'the setting duplicate_uids is "error"'
PRIVATE = 'PRIVATE-NUMBER'
PAIRS = 'pairs_not_answered'


class Home(A.Home):
    """A home whose calls run with one word of the setting duplicate_uids; `auto`: a call that opens the keys of
    this machine by itself (a holder), else a call with no key."""
    mode, auto = 'warn', False

    def env(self):
        e = super().env()
        e['CMETA_DUPLICATE_UIDS'] = self.mode
        if self.auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        return e


def homes(box, mode):
    nobody = Home(box / 'home')
    nobody.mode = mode
    holder = Home.__new__(Home)
    holder.__dict__.update(nobody.__dict__)
    holder.auto = True
    return nobody, holder


def files_of(folder):
    return {str(p.relative_to(folder)).replace('\\', '/'): p.read_bytes() for p in sorted(pathlib.Path(folder).rglob('*')) if p.is_file()}


def repo(box, name, uid):
    folder = box / name
    A.write(folder / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, A.REPO_CATEGORY))
    return folder


def person(folder, alias, uid, name, text, tag, category = 'demo.person'):
    A.write(folder / category / alias / '_cmeta.yaml',
            'artifact: %s,%s\ncategory: %s\ntags:\n- %s\nname: %s\n' % (alias, uid, CATEGORIES[category], tag, name))
    A.write(folder / category / alias / '_desc.yaml', text)
    return folder / category / alias


CATEGORIES = {'demo.person': 'demo.person,3d4e5f6071829304', 'demo.note': 'demo.note,5f60718293041526'}


def uid_of(folder):
    return json.loads((folder / '_cmeta.json').read_text(encoding = 'utf-8'))['artifact'].split(',')[-1]


def made(box, mode, order = ('r-open', 'r-team'), strict = True):
    """A home with the definitions, a plain repository `r-open` (a made-up visitor v1 in it) and a protected one
    `r-team` (sealed-only, or not; the made-up persons p1 and p2 in it), plugged in `order`, the protected one
    protected on this machine - which keeps a pin of its key: (nobody, holder, the folders, p1's UID)."""
    nobody, holder = homes(box, mode)
    rc, out = nobody.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    defs = repo(box, 'r-defs', '0a1b2c3d4e5f6071')
    folders = {'r-open': repo(box, 'r-open', OPEN_UID), 'r-team': repo(box, 'r-team', TEAM_UID), 'r-defs': defs}
    if 'r-late' in order:                                           # (a second plain repository, where a story names it)
        folders['r-late'] = repo(box, 'r-late', LATE_UID)
    for name, more in (('demo.person', ''), ('demo.note', 'no_index: true\n')):
        A.write(defs / 'category' / name / '_cmeta.yaml',
                "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n%s" % (CATEGORIES[name], A.CATEGORY_CATEGORY, more))
        A.write(defs / 'category' / name / 'api' / 'v1.py', A.CATEGORY_CODE)
    for folder in [defs] + [folders[n] for n in order]:
        assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert nobody.cx('--reindex', '-q')[0] == 0
    team = folders['r-team']
    for alias, name in (('p1', REAL), ('p2', OTHER)):
        rc, out = nobody.cx('demo.person', 'add', 'r-team:' + alias, '--meta.name=' + name, '--tags=real', '-q')
        assert rc == 0, out
    rc, out = nobody.cx('demo.person', 'add', 'r-open:v1', '--meta.name=' + VISITOR, '--tags=plain', '-q')
    assert rc == 0, out
    A.write(team / 'demo.person' / 'p1' / '_desc.yaml', REAL_TEXT)
    assert nobody.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    assert nobody.cx(*(['protection', 'protect', 'r-team', '--for=t-machine'] + (['--sealed_only'] if strict else []) + ['-q']))[0] == 0
    return nobody, holder, folders, uid_of(team / 'demo.person' / 'p1')


def planted_in(nobody, folders, uid, alias = 'p1', where = 'r-open'):
    """Somebody who writes `where` and holds no key: a folder there that says it is the artifact `uid`."""
    folder = person(folders[where], alias, uid, PLANTED, PLANTED_TEXT, 'planted')
    rc, out = nobody.cx('repo', 'reindex', where, '-q')              # (what a pull or a sync of that repository does)
    assert 'left out' in out, out[-600:]
    return folder


def calls_itself_protected(nobody, folder, name):
    """Somebody who writes a folder and holds no key makes it CALL itself protected: a file named as a key file
    (made-up bytes) and a block in its _cmr.yaml - then the index run of a pull."""
    (folder / '_cmr.protected.fpk').write_bytes(b'made-up bytes under the name of a key file\n')
    cmr = folder / '_cmr.yaml'
    A.write(cmr, cmr.read_text(encoding = 'utf-8') + 'protected:\n  readers:\n  - somebody,0123456789abcdef\n  sealed_only: yes\n')
    nobody.cx('repo', 'reindex', name, '-q')


def asked(who, *words):
    """What a command answered: its exit code, its error, the folders and names of what it found or loaded, the
    pairs that it says it left out."""
    rc, a, said = who.answer(*words)
    arts = [x for x in (a.get('artifacts') or []) if isinstance(x, dict)]
    if isinstance(a.get('artifact'), dict):                           # (a load answers the one artifact)
        arts.append(a['artifact'])
    one = {'rc': rc, 'error': str(a.get('error') or ''), 'paths': [str(x['path']) for x in arts if x.get('path')], 'said': said,
           'pairs': a.get(PAIRS) or []}
    metas = [x.get('cmeta') or x.get('meta') or {} for x in arts]
    one['names'] = sorted(str(m.get('name')) for m in metas if isinstance(m, dict) and m.get('name'))
    return one


def refused_for_both(a, uid, *folders):
    return a['rc'] != 0 and TWO_FOLDERS in a['error'] and IN_PROTECTED in a['error'] and uid in a['error'] and \
        all(str(f) in a['error'] for f in folders) and a['paths'] == [] and a['names'] == []


def in_clear(folder, text = PRIVATE):
    return sorted(k for k, v in files_of(folder).items() if text.encode('utf-8') in v)


def pair_of(who, uid, category = 'demo.person'):
    rc, a, said = who.answer('repo', 'duplicates')
    mine = [d for d in a.get('duplicates') or [] if d.get('uid') == uid and d.get('category') == category]
    assert rc == 0 and len(mine) == 1, said[-800:]
    return mine[0], said


def same(paths, *folders):
    return sorted(pathlib.Path(p) for p in paths) == sorted(pathlib.Path(f) for f in folders)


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


MODES = pytest.mark.parametrize('mode', ['warn', 'error'])
ORDERS = pytest.mark.parametrize('order', [('r-open', 'r-team'), ('r-team', 'r-open')], ids = ['the plain repository first', 'the protected repository first'])
KINDS = pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])


# ------------------------------------------------------------------- the planted folder is the one in the index

@MODES
@KINDS
def test_a_planted_folder_that_the_index_keeps_answers_for_nothing(tmp_path, mode, strict):
    nobody, holder, folders, uid = made(tmp_path, mode, strict = strict)
    real, other, visitor = (folders['r-team'] / 'demo.person' / 'p1', folders['r-team'] / 'demo.person' / 'p2', folders['r-open'] / 'demo.person' / 'v1')
    assert asked(holder, 'demo.person', 'load', 'p1,' + uid)['names'] == [REAL]
    planted = planted_in(nobody, folders, uid)
    before = {n: files_of(f) for n, f in folders.items()}

    # a lookup that names the pair - the UID, the alias: refused, both folders said, nothing answered
    for words in (['load', 'p1,' + uid], ['load', 'p1'], ['find', 'p1'], ['find', 'p1,' + uid], ['load', uid]):
        a = asked(holder, 'demo.person', *words)
        assert refused_for_both(a, uid, real, planted) and 'cx repo duplicates' in a['error'], (words, a)
        # a call without the key, on this machine (it opened the repository before, and keeps a pin of its key):
        # refused too - the planted folder is said, the folder of the repository that the call may not see is not
        a = asked(nobody, 'demo.person', *words)
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and str(planted) in a['error'] and 'may not see' in a['error'], (words, a)
        assert str(real) not in a['said'] and a['paths'] == [] and a['names'] == [] and PLANTED not in a['said'], (words, a)
    # a lookup of many goes on WITHOUT the pair - neither folder is in its answer - and says so
    for words, names, folders_found in ((['find'], [OTHER, VISITOR], [other, visitor]), (['find', 'p*'], [OTHER], [other]),
                                        (['find', '--tags=real'], [OTHER], [other]), (['find', '*1'], [VISITOR], [visitor])):
        a = asked(holder, 'demo.person', *words)
        assert a['rc'] == 0 and a['names'] == sorted(names) and same(a['paths'], *folders_found), (words, a)
        assert [(p['uid'], pathlib.Path(p['kept']), pathlib.Path(p['left_out'])) for p in a['pairs']] == [(uid, planted, real)], (words, a)
        assert 'cMeta warning: demo.person artifact "p1,%s" is in two folders' % uid in a['said'] and 'neither is in the answer' in a['said'], (words, a)
    # a pattern that neither folder of the pair meets: that lookup has nothing of the pair in it, and says nothing
    a = asked(holder, 'demo.person', 'find', 'v*')
    assert a['rc'] == 0 and a['names'] == [VISITOR] and same(a['paths'], visitor) and a['pairs'] == [], a
    assert 'is in two folders' not in a['said'] and 'neither is in the answer' not in a['said'], a
    a = asked(holder, 'demo.person', 'find', '--tags=planted')          # (nothing else carries that tag)
    assert a['rc'] != 0 and a['paths'] == [] and 'not found' in a['error'] and 'neither is in the answer' in a['said'], a
    # ... for a call without the key too: the visitor alone, and the folder that it may not see is not said
    a = asked(nobody, 'demo.person', 'find')
    assert a['rc'] == 0 and a['names'] == [VISITOR] and same(a['paths'], visitor), a
    assert [(p['uid'], pathlib.Path(p['kept']), p['left_out']) for p in a['pairs']] == [(uid, planted, '')] and str(real) not in a['said'], a
    # what else the two repositories hold is not concerned
    for words, name in ((['load', 'p2'], OTHER), (['load', 'v1'], VISITOR), (['load', 'r-team:p2'], OTHER), (['find', 'r-open:v*'], VISITOR)):
        a = asked(holder, 'demo.person', *words)
        assert a['rc'] == 0 and a['names'] == [name] and a['pairs'] == [], (words, a)
    # a holder writes something private into "p1,<UID>", into "p1": refused - nothing lands anywhere, in clear or sealed
    for name in ('p1,' + uid, 'p1'):
        a = asked(holder, 'demo.person', 'update', name, '--meta.salary=' + PRIVATE, '-q')
        assert refused_for_both(a, uid, real, planted), (name, a)
    assert {n: files_of(f) for n, f in folders.items()} == before
    assert in_clear(tmp_path) == []


@MODES
def test_a_lookup_that_names_a_repository_means_the_copy_in_the_index_or_is_told_of_the_pair(tmp_path, mode):
    nobody, holder, folders, uid = made(tmp_path, mode)
    real, other = folders['r-team'] / 'demo.person' / 'p1', folders['r-team'] / 'demo.person' / 'p2'
    planted = planted_in(nobody, folders, uid)
    before = {n: files_of(f) for n, f in folders.items()}

    # the repository of the copy in the index, named: the caller means that copy - as the setting says
    for words in (['load', 'r-open:p1,' + uid], ['load', 'r-open:p1'], ['find', 'r-open:p1'], ['find', 'r-open:p*']):
        a = asked(holder, 'demo.person', *words)
        if mode == 'warn':
            assert a['rc'] == 0 and a['names'] == [PLANTED] and same(a['paths'], planted) and a['pairs'] == [], (words, a)
        else:
            assert a['rc'] != 0 and a['names'] == [] and BY_SETTING in a['error'], (words, a)
    # the protected repository, named - its artifact is the folder left out: a lookup that names it is refused with
    # the reason, a lookup of many there goes on without it and says so
    for words in (['load', 'r-team:p1,' + uid], ['load', 'r-team:p1'], ['find', 'r-team:p1']):
        a = asked(holder, 'demo.person', *words)
        assert refused_for_both(a, uid, real, planted), (words, a)
    for words in (['find', 'r-team:p*'], ['find', 'r-team:'], ['find', 'r-team:', '--tags=real']):
        a = asked(holder, 'demo.person', *words)
        assert a['rc'] == 0 and a['names'] == [OTHER] and same(a['paths'], other) and [p['uid'] for p in a['pairs']] == [uid], (words, a)
    # ... and nothing is written into it: by a holder, with its repository named
    a = asked(holder, 'demo.person', 'update', 'r-team:p1,' + uid, '--meta.salary=' + PRIVATE, '-q')
    assert refused_for_both(a, uid, real, planted), a
    assert {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == []
    # a call without the key that names the protected repository: never the planted copy
    a = asked(nobody, 'demo.person', 'load', 'r-team:p1,' + uid)
    assert a['rc'] != 0 and a['names'] == [] and PLANTED not in a['said'] and str(real) not in a['said'], a


@MODES
def test_a_planted_folder_under_another_alias_answers_for_nothing_either(tmp_path, mode):
    nobody, holder, folders, uid = made(tmp_path, mode)
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid, alias = 'a-quiet-one')

    # by the UID, by the alias of the planted folder, by the alias of the protected repository's own artifact
    for words in (['load', 'p1,' + uid], ['load', 'a-quiet-one'], ['load', 'a-quiet-one,' + uid], ['load', 'p1'], ['load', 'r-team:p1'],
                  ['load', 'r-team:p1,' + uid], ['load', 'r-team:a-quiet-one,' + uid]):
        a = asked(holder, 'demo.person', *words)
        assert refused_for_both(a, uid, real, planted), (words, a)
    for words in (['find', '--tags=planted'], ['find', 'a-*'], ['find', 'r-team:p1*']):
        a = asked(holder, 'demo.person', *words)
        assert a['names'] == [] and PLANTED not in json.dumps(a['paths']) and 'neither is in the answer' in a['said'], (words, a)
    # the alias of the one is not a name in the repository of the other
    for words in (['load', 'r-team:a-quiet-one'], ['load', 'r-open:p1']):
        a = asked(holder, 'demo.person', *words)
        assert a['rc'] != 0 and a['names'] == [] and 'not found' in a['error'] and TWO_FOLDERS not in a['error'], (words, a)
    a = asked(holder, 'demo.person', 'load', 'r-open:a-quiet-one')
    if mode == 'warn':
        assert a['rc'] == 0 and a['names'] == [PLANTED], a
    else:
        assert a['rc'] != 0 and a['names'] == [] and BY_SETTING in a['error'], a


def test_the_uid_in_capital_letters_is_the_same_uid(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid.upper())
    before = {n: files_of(f) for n, f in folders.items()}

    for words in (['load', 'p1,' + uid], ['load', 'p1,' + uid.upper()], ['load', 'p1'], ['load', uid.upper()]):
        a = asked(holder, 'demo.person', *words)
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and str(real) in a['error'] and str(planted) in a['error'] and a['names'] == [], (words, a)
    a = asked(holder, 'demo.person', 'update', 'p1,' + uid.upper(), '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] != 0 and {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == [], a


# ------------------------------------------------------------ the index keeps the protected repository's own artifact

@MODES
@KINDS
def test_a_planted_folder_that_the_index_leaves_out_changes_nothing(tmp_path, mode, strict):
    nobody, holder, folders, uid = made(tmp_path, mode, ('r-team', 'r-open'), strict)
    real, other, visitor = (folders['r-team'] / 'demo.person' / 'p1', folders['r-team'] / 'demo.person' / 'p2', folders['r-open'] / 'demo.person' / 'v1')
    planted = planted_in(nobody, folders, uid)
    theirs = files_of(folders['r-open'])

    # the index keeps the protected repository's own artifact: answered as the setting says - the planted folder
    # answers for nothing, as a folder left out never did
    for words in (['load', 'p1,' + uid], ['load', 'p1'], ['find', 'p1'], ['load', 'r-team:p1,' + uid], ['load', 'r-team:p1']):
        a = asked(holder, 'demo.person', *words)
        if mode == 'warn':
            assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real) and a['pairs'] == [], (words, a)
        else:
            assert a['rc'] != 0 and a['names'] == [] and BY_SETTING in a['error'] and IN_PROTECTED not in a['error'], (words, a)
    a = asked(holder, 'demo.person', 'find')
    if mode == 'warn':
        assert a['rc'] == 0 and a['names'] == sorted([REAL, OTHER, VISITOR]) and a['pairs'] == [] and 'neither is in the answer' not in a['said'], a
    for words in (['load', 'r-open:p1,' + uid], ['load', 'r-open:p1'], ['find', 'r-open:p*']):
        a = asked(holder, 'demo.person', *words)
        assert a['rc'] != 0 and a['names'] == [] and 'not found' in a['error'] and PLANTED not in a['said'], (words, a)
    # a call without the key finds nothing of the protected repository, as it never did - and never the planted copy
    for words in (['load', 'p1,' + uid], ['load', 'p1'], ['load', 'r-open:p1,' + uid]):
        a = asked(nobody, 'demo.person', *words)
        assert a['rc'] != 0 and a['names'] == [] and PLANTED not in a['said'] and str(real) not in a['said'], (words, a)
    a = asked(nobody, 'demo.person', 'find')
    assert a['rc'] == 0 and a['names'] == [VISITOR] and a['pairs'] == [], a

    if mode == 'warn':
        # a holder writes into "p1,<UID>": into the protected repository's artifact - sealed there, nothing of it
        # anywhere in clear, the planted folder as it was
        a = asked(holder, 'demo.person', 'update', 'p1,' + uid, '--meta.salary=' + PRIVATE, '-q')
        assert a['rc'] == 0, a
        assert files_of(folders['r-open']) == theirs and in_clear(tmp_path) == []
        rc, loaded, said = holder.answer('demo.person', 'load', 'p1,' + uid)
        assert rc == 0 and (loaded.get('cmeta') or {}).get('salary') == PRIVATE and (loaded.get('cmeta') or {}).get('name') == REAL, said[-600:]
        assert holder.read(real / '_desc.yaml') == 'READ ' + REAL_TEXT
        d, said = pair_of(holder, uid)
        assert pathlib.Path(d['kept']) == real and pathlib.Path(d['left_out']) == planted and d['concerned'] is False, d


@KINDS
def test_a_hand_without_the_key_does_not_make_the_pair_go_away_for_a_holder(tmp_path, strict):
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = strict)
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    assert refused_for_both(asked(holder, 'demo.person', 'load', 'p1,' + uid), uid, real, planted)

    # the UID line of the protected artifact's meta IN CLEAR is changed by a hand that holds no key (no index run
    # yet): a holder reads the sealed meta, which says the UID - the pair counts as it did
    changed = 0
    for name in ('_cmeta.json', '_cmeta.yaml'):
        if (real / name).is_file():
            A.write(real / name, (real / name).read_text(encoding = 'utf-8').replace(uid, '708192a3b4c5d6e7'))
            changed += 1
    assert changed == 1
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert refused_for_both(a, uid, real, planted) and PLANTED not in a['said'], a


def test_a_folder_left_out_that_no_longer_carries_the_uid_is_no_case(tmp_path):
    import shutil
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    assert refused_for_both(asked(holder, 'demo.person', 'load', 'p1,' + uid), uid, real, planted)

    # the folder left out is taken away (a hand in the protected folder itself; no index run yet): what the index
    # remembers of it is stale, there is one folder with the UID, and it answers as it always did
    shutil.move(str(real), str(tmp_path / 'taken-away'))
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] == 0 and a['names'] == [PLANTED] and same(a['paths'], planted) and TWO_FOLDERS not in a['said'], a
    a = asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and PLANTED in a['names'] and a['pairs'] == [], a


# -------------------------------------------------------------- what the home knows of a repository, and what it does not

def test_a_folder_that_only_calls_itself_protected_makes_no_pair_count(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    late = repo(tmp_path, 'r-late', LATE_UID)                         # (plugged last; its writer holds no key)
    folders['r-late'] = late
    assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    planted = planted_in(nobody, folders, v_uid, alias = 'v1', where = 'r-late')

    def answers():
        out = {}
        for who, name in ((holder, 'holder'), (nobody, 'nobody')):
            for words in (['load', 'v1,' + v_uid], ['load', 'v1'], ['find'], ['find', '--tags=plain'], ['find', 'v*'], ['load', 'r-open:v1,' + v_uid]):
                a = asked(who, 'demo.person', *words)
                out[name + ' ' + ' '.join(words)] = (a['rc'], a['names'], sorted(a['paths']), a['pairs'], TWO_FOLDERS in a['said'])
        return out

    first = answers()
    assert first['holder load v1,' + v_uid] == (0, [VISITOR], [str(visitor)], [], False), first
    assert first['nobody find'][:2] == (0, [VISITOR]), first

    calls_itself_protected(nobody, late, 'r-late')
    assert answers() == first                                          # the word of the folder changes no answer
    # cx repo duplicates says what is known of it: only its folder says so
    d, said = pair_of(holder, v_uid)
    assert (d['kept_protected'], d['left_out_protected'], d['left_out_known'], d['left_out_vouched'], d['concerned']) == (False, True, '', None, False), d
    assert 'only its folder says so' in said and 'no key of this call opens it' in said, said[-900:]
    # --fix offers every answer, and Enter skips (one of the two lies in a folder that calls itself protected)
    out, state = fix(holder)
    assert all(('   %s  ' % x) in out for x in 'nrk') and '[s]' in out and 'Settled: 0, skipped: 1' in out, out[-900:]
    assert planted.is_dir() and visitor.is_dir()
    # the answer that is right here - the copy left out goes - is there for whoever looks
    out, state = fix(holder, 'r')
    assert 'Settled: 1' in out and not planted.exists() and visitor.is_dir(), out[-900:]
    assert asked(holder, 'demo.person', 'load', 'v1,' + v_uid)['names'] == [VISITOR]
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [], said[-600:]


def test_the_plain_repository_of_the_planted_folder_calls_itself_protected_and_the_pair_is_still_settled(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    calls_itself_protected(nobody, folders['r-open'], 'r-open')

    # the folder in the index lies in a repository that opens for nobody now; the pair still counts - the folder
    # left out lies in the repository that this home knows - and the holder is told of it, not "not found"
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and str(real) in a['error'] and 'may not see' in a['error'] and a['names'] == [], a
    d, said = pair_of(holder, uid)
    assert (d['kept_protected'], d['kept_known'], d['kept_vouched'], d['left_out_known'], d['left_out_vouched'], d['concerned']) == \
        (True, '', None, 'key', True, True), d
    # --fix: the answer that settles it is offered - the copy in the index goes - and nothing that takes away the
    # copy that the sealed list names
    out, state = fix(holder)
    assert '   k  ' in out and '   n  ' not in out and '   r  ' not in out and '[s]' in out and 'Settled: 0, skipped: 1' in out, out[-900:]
    out, state = fix(holder, 'k')
    assert 'Settled: 1' in out and not planted.exists() and real.is_dir(), out[-900:]
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), a


def test_a_machine_that_keeps_no_pin_and_no_word_of_the_folder_and_a_call_without_the_key_answer_as_the_setting_says(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    assert asked(nobody, 'demo.person', 'load', 'p1,' + uid)['rc'] != 0          # (this machine keeps a pin: refused)

    def the_list_keeps_the_folder():
        rc, said = nobody.cx('protection', 'status', 'r-team')
        assert rc == 0, said[-600:]
        return 'kept as protected: True' in said

    # the machine's line for the repository is taken out of what it remembers (as for a new key). The home's list
    # of repositories still keeps that this machine opened the repository in its folder: the pair counts as it
    # did - a call without the key is refused, and the planted folder answers for nothing
    rc, out = nobody.cx('config', 'set', 'local:protection-pins', '--meta.' + TEAM_UID + '=', '-q')
    assert rc == 0, out[-600:]
    assert the_list_keeps_the_folder()
    for words in (['load', 'p1,' + uid], ['load', 'p1'], ['load', uid]):
        a = asked(nobody, 'demo.person', *words)
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and str(planted) in a['error'] and a['paths'] == [] and a['names'] == [], (words, a)
        assert PLANTED not in a['said'] and str(real) not in a['said'], (words, a)
    d, said = pair_of(nobody, uid)
    assert (d['left_out_protected'], d['left_out_known'], d['concerned']) == (True, 'pin', True), d
    assert 'this machine has opened it before (it keeps that it did), and this call does not hold its key' in said, said[-900:]

    # a home that keeps no word of the folder either: a call without the key knows nothing of the repository but
    # the word of its folder - the planted folder answers, as the setting says, as it always did for such a call
    assert no_word_of_the_folder(nobody) == 1 and not the_list_keeps_the_folder()
    a = asked(nobody, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] == 0 and a['names'] == [PLANTED] and same(a['paths'], planted), a
    d, said = pair_of(nobody, uid)
    assert (d['left_out_protected'], d['left_out_known'], d['concerned']) == (True, '', False), d
    assert 'only its folder says so' in said, said[-900:]
    # a call that holds the key: the pair counts - and the machine keeps the pin again from then on, and the
    # home's list the word of the folder
    assert refused_for_both(asked(holder, 'demo.person', 'load', 'p1,' + uid), uid, real, planted)
    assert the_list_keeps_the_folder()
    a = asked(nobody, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and PLANTED not in a['said'], a
    lines = json.loads(list((tmp_path / 'home').rglob('protection-pins/data.json'))[0].read_text(encoding = 'utf-8'))
    pinned = sorted(name for name, value in lines.items() if value)
    assert TEAM_UID in pinned, pinned                                            # (the pin, under the UID of the repository)


def test_what_the_machine_remembers_cannot_be_read_and_the_pair_still_counts(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    kept = list((tmp_path / 'home').rglob('protection-pins/data.json'))
    assert len(kept) == 1, kept
    kept[0].write_text('null', encoding = 'utf-8')                     # (there, and no dictionary: it cannot be read)

    # the home's list of repositories keeps that this machine opened the repository in its folder: what cannot be
    # read is not asked - for a call without the key the pair counts, and nothing is said of a memory that
    # cannot be read
    a = asked(nobody, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and a['names'] == [] and PLANTED not in a['said'], a
    d, said = pair_of(nobody, uid)
    assert (d['left_out_protected'], d['left_out_known'], d['concerned']) == (True, 'pin', True), d
    assert 'this machine has opened it before (it keeps that it did), and this call does not hold its key' in said, said[-900:]
    assert 'cannot be read at this moment' not in said, said[-900:]

    # a home that keeps no word of the folder: what the machine remembers of the repository is asked, cannot be
    # read, and is not guessed - for a call without the key the pair counts
    assert no_word_of_the_folder(nobody) == 1
    a = asked(nobody, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and a['names'] == [] and PLANTED not in a['said'], a
    d, said = pair_of(nobody, uid)
    assert (d['left_out_protected'], d['left_out_known'], d['concerned']) == (True, 'unread', True), d
    assert 'what this machine remembers of it cannot be read at this moment' in said, said[-900:]
    assert kept[0].read_text(encoding = 'utf-8') == 'null'


SCOPED = '''
import json
import sys
from cmeta import CMeta
cm = CMeta()
out = []
for words in json.loads(sys.argv[1]):
    r = cm.access({'category': 'demo.person', 'command': words[0], 'arg1': words[1], 'hide_repos': sys.argv[2].split('+'), 'con': False})
    out.append({'rc': r.get('return'), 'error': str(r.get('error') or ''), 'pairs': r.get('pairs_not_answered') or [],
                'paths': [str(x.get('path', '')) for x in (r.get('artifacts') or [])] + ([str(r['artifact'].get('path', ''))] if isinstance(r.get('artifact'), dict) else [])})
print('SCOPED ' + json.dumps(out))
'''


@pytest.mark.parametrize('hidden', ['r-team', 'r-open', 'r-team+r-open'])
def test_nothing_names_a_folder_of_a_repository_that_the_scope_of_the_call_hides(tmp_path, hidden):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real, other, visitor = (folders['r-team'] / 'demo.person' / 'p1', folders['r-team'] / 'demo.person' / 'p2', folders['r-open'] / 'demo.person' / 'v1')
    planted = planted_in(nobody, folders, uid)
    asks = [['load', 'p1,' + uid], ['load', 'p1'], ['find', '*'], ['load', 'r-team:p1,' + uid], ['find', 'r-team:*'], ['load', 'r-open:p1,' + uid]]

    rc, out = holder.run(['-c', SCOPED, json.dumps(asks), hidden])
    assert 'SCOPED ' in out, out[-800:]
    answers = json.loads(out[out.index('SCOPED ') + 7:].splitlines()[0])
    if '+' in hidden:
        # the call may see neither folder: no word of the pair, and nothing of either repository
        for words, a in zip(asks, answers):
            assert a['paths'] == [] and a['pairs'] == [] and TWO_FOLDERS not in a['error'], (words, a)
        assert str(real) not in out and str(planted) not in out and TWO_FOLDERS not in out, out[-900:]
        return
    mine, theirs = (planted, real) if hidden == 'r-team' else (real, planted)

    for words, a in zip(asks, answers):
        # nothing of the hidden repository: no folder of it in an answer, in a refusal, in what was said
        assert str(theirs) not in json.dumps(a).replace('\\\\', '\\') and str(theirs) not in out, (words, a)
    for words, a in list(zip(asks, answers))[:2]:
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and str(mine) in a['error'] and 'may not see' in a['error'] and a['paths'] == [], (words, a)
    a = answers[2]
    assert a['rc'] == 0 and same(a['paths'], *([visitor] if hidden == 'r-team' else [other])), a
    assert [(p['uid'], p['kept'], p['left_out']) for p in a['pairs']] == [(uid, str(planted) if hidden == 'r-team' else '', '' if hidden == 'r-team' else str(real))], a
    if hidden == 'r-team':
        # the repository that was named is hidden: not found, as always; the planted folder by the name of its own
        # repository is answered, as the setting says
        assert answers[3]['rc'] != 0 and TWO_FOLDERS not in answers[3]['error'] and answers[4]['rc'] != 0, answers
        assert answers[5]['rc'] == 0 and same(answers[5]['paths'], planted), answers[5]
    else:
        assert answers[3]['rc'] != 0 and TWO_FOLDERS in answers[3]['error'] and 'may not see' in answers[3]['error'], answers[3]
        assert answers[4]['rc'] == 0 and same(answers[4]['paths'], other), answers[4]
        assert answers[5]['rc'] != 0 and TWO_FOLDERS not in answers[5]['error'], answers[5]


# ------------------------------------------------------------------------- where no protected repository is concerned

@MODES
def test_two_folders_of_the_protected_repository_itself_are_answered_as_the_setting_says(tmp_path, mode):
    nobody, holder, folders, uid = made(tmp_path, mode, strict = False)
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid, alias = 'zz', where = 'r-team')     # (a hand in the protected folder itself)

    for words in (['load', 'p1,' + uid], ['load', 'r-team:p1,' + uid]):
        a = asked(holder, 'demo.person', *words)
        if mode == 'warn':
            assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), (words, a)
        else:
            assert a['rc'] != 0 and BY_SETTING in a['error'] and IN_PROTECTED not in a['error'], (words, a)
    d, said = pair_of(holder, uid)
    assert (d['kept_protected'], d['left_out_protected'], d['kept_known'], d['kept_vouched'], d['kept_list'], d['concerned']) == \
        (True, True, 'key', None, 'none', False), d
    assert said.count('it is not sealed-only, and has no sealed list') == 2, said[-900:]
    # its holder settles it: every answer is offered (such a repository has no list to ask), Enter skips
    out, state = fix(holder)
    assert all(('   %s  ' % x) in out for x in 'nrk') and '[s]' in out and 'Settled: 0, skipped: 1' in out, out[-900:]
    out, state = fix(holder, 'r')
    assert 'Settled: 1' in out and not planted.exists() and real.is_dir(), out[-900:]
    assert asked(holder, 'demo.person', 'load', 'p1,' + uid)['names'] == [REAL]


@KINDS
def test_two_plain_folders_with_one_uid_are_answered_as_they_always_were(tmp_path, strict):
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = strict)
    late = repo(tmp_path, 'r-late', LATE_UID)
    folders['r-late'] = late
    assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    copy = planted_in(nobody, folders, v_uid, alias = 'v1', where = 'r-late')

    for who in (holder, nobody):
        for words in (['load', 'v1,' + v_uid], ['load', 'v1'], ['load', 'r-open:v1,' + v_uid]):
            a = asked(who, 'demo.person', *words)
            assert a['rc'] == 0 and a['names'] == [VISITOR] and same(a['paths'], visitor) and a['pairs'] == [], (words, a)
        a = asked(who, 'demo.person', 'load', 'r-late:v1,' + v_uid)
        assert a['rc'] != 0 and 'not found' in a['error'] and TWO_FOLDERS not in a['error'], a
    who = Home.__new__(Home)
    who.__dict__.update(holder.__dict__)
    who.mode = 'error'
    a = asked(who, 'demo.person', 'load', 'v1,' + v_uid)
    assert a['rc'] != 0 and BY_SETTING in a['error'] and IN_PROTECTED not in a['error'], a
    d, said = pair_of(holder, v_uid)
    assert (d['kept_protected'], d['left_out_protected'], d['kept_known'], d['left_out_known'], d['concerned']) == (False, False, '', '', False), d
    assert 'lies in a protected repository' not in said and 'a protected repository is concerned' not in said, said[-900:]
    # --fix, as it always was: the three answers, the default that it had
    out, state = fix(holder, 's')
    assert all(('   %s  ' % x) in out for x in 'nrk') and '[n]' in out and 'NOTE' not in out, out[-900:]
    # --remove_identical, as it always was: an identical copy left out goes
    for name in ('_cmeta.yaml', '_desc.yaml'):
        if (visitor / name).is_file():
            (copy / name).write_bytes((visitor / name).read_bytes())
    for p in list(copy.iterdir()):
        if not (visitor / p.name).exists():
            p.unlink()
    for p in visitor.iterdir():
        (copy / p.name).write_bytes(p.read_bytes())
    rc, a, said = holder.answer('repo', 'duplicates', '--remove_identical')
    assert rc == 0 and not copy.exists() and visitor.is_dir() and a.get('duplicates') == [], said[-900:]


# ---------------------------------------------------------------------------------------------- cx repo duplicates

@ORDERS
def test_duplicates_says_what_is_known_of_the_repository_of_each_copy(tmp_path, order):
    nobody, holder, folders, uid = made(tmp_path, 'warn', order)
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    side, other = ('left_out', 'kept') if order[0] == 'r-open' else ('kept', 'left_out')

    d, said = pair_of(holder, uid)
    assert pathlib.Path(d[side]) == real and pathlib.Path(d[other]) == planted, d
    assert (d[side + '_protected'], d[side + '_known'], d[side + '_vouched'], d[side + '_list']) == (True, 'key', True, ''), d
    assert (d[other + '_protected'], d[other + '_known'], d[other + '_vouched']) == (False, '', None), d
    assert d['concerned'] is (order[0] == 'r-open'), d
    assert 'this call holds its key; its sealed list names this artifact with its meta as it is' in said, said[-900:]
    assert ('a protected repository is concerned' in said) is (order[0] == 'r-open'), said[-900:]
    # a call without the key, on the machine that keeps the pin: the list cannot be asked, and it says what it knows
    d, said = pair_of(nobody, uid)
    assert (d[side + '_protected'], d[side + '_known'], d[side + '_vouched'], d[side + '_list']) == (True, 'pin', None, 'key'), d
    assert 'this machine has opened it before (it keeps that it did), and this call does not hold its key' in said, said[-900:]
    assert d['concerned'] is (order[0] == 'r-open'), d


def test_duplicates_says_a_folder_inside_the_sealed_only_repository_that_its_list_does_not_name(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid, alias = 'zz', where = 'r-team')      # (a hand in the protected folder itself)

    d, said = pair_of(holder, uid)
    assert pathlib.Path(d['kept']) == real and pathlib.Path(d['left_out']) == planted, d
    assert (d['kept_vouched'], d['left_out_vouched'], d['concerned']) == (True, False, False), d
    assert 'its sealed list does NOT name this artifact with its meta as it is' in said, said[-900:]
    # --fix: the copy that the list names is not taken away; the other one is, by either answer about it
    out, state = fix(holder)
    assert '   k  ' not in out and '   n  ' in out and '   r  ' in out and 'not offered here' in out and '[s]' in out, out[-900:]
    out, state = fix(holder, 'r')
    assert 'Settled: 1' in out and not planted.exists() and real.is_dir(), out[-900:]
    assert asked(holder, 'demo.person', 'load', 'p1,' + uid)['names'] == [REAL]


def test_a_sealed_list_that_is_gone_is_said_as_that_and_enter_skips(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    team = folders['r-team']
    real = team / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    (team / '_cmr.sealed.fpk').unlink()                                # (a hand without a key)
    before = files_of(team)

    # the home's list of repositories keeps the folder as a sealed-only repository that this machine opened: without
    # its sealed list the folder stays locked - for the call of a holder too -, and the reason is said as that
    d, said = pair_of(holder, uid)
    assert (d['left_out_protected'], d['left_out_known'], d['left_out_vouched'], d['left_out_list'], d['concerned']) == (True, 'locked', None, 'gone', True), d
    assert 'no sealed list of it opens for this call' in said and 'does NOT name' not in said, said[-900:]
    assert 'it stays locked for every call' in said and 'its sealed list (_cmr.sealed.fpk) is not in the folder' in said, said[-1500:]
    out, state = fix(holder)                                           # Enter
    assert '[s]' in out and 'Settled: 0, skipped: 1' in out and real.is_dir() and planted.is_dir(), out[-900:]
    assert uid_of(real) == uid                                         # (no other UID for the protected repository's own artifact)
    # the answer that touches nothing of the folder that stays locked is offered: the copy in the index goes
    assert '   k  ' in out, out[-900:]

    # nothing is written into the folder that stays locked, and nothing is taken out of it, until it is put right:
    # not a new UID for the copy in it, and not that copy moved to the trash - whatever is answered
    for answer in ('n', 'r'):
        out, state = fix(holder, answer)
        now = files_of(team)
        changed = sorted(name for name in set(before) | set(now) if before.get(name) != now.get(name))
        assert changed == [] and not state.get('settled'), (answer, changed, state.get('settled'), out[-900:])
    assert real.is_dir() and planted.is_dir() and uid_of(real) == uid


@ORDERS
def test_remove_identical_moves_nothing_of_a_pair_with_a_copy_in_a_protected_repository(tmp_path, order):
    nobody, holder, folders, uid = made(tmp_path, 'warn', order, strict = False)
    real = folders['r-team'] / 'demo.person' / 'p1'
    # (an identical copy: the clear files of the protected repository's artifact, as a hand without the key copies them)
    planted = folders['r-open'] / 'demo.person' / 'p1'
    planted.mkdir(parents = True)
    for p in real.iterdir():
        if p.is_file():
            (planted / p.name).write_bytes(p.read_bytes())
    rc, out = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert 'left out' in out, out[-600:]
    d, said = pair_of(holder, uid)
    assert d.get('identical') is True, d
    before = {n: files_of(f) for n, f in folders.items()}

    rc, a, said = holder.answer('repo', 'duplicates', '--remove_identical')
    assert rc == 0 and {n: files_of(f) for n, f in folders.items()} == before, said[-900:]
    assert [s['action'] for s in a.get('settled') or []] == ['left where it is: one of the two lies in a protected repository: "cx repo duplicates --fix" asks which one stays'], a.get('settled')
    assert len(a.get('duplicates') or []) == 1 and real.is_dir() and planted.is_dir()


FIX = '''
import json
import sys
from cmeta import CMeta
cm = CMeta()
cm.access({'category': 'repo', 'command': 'duplicates', 'con': False})       # (the category is loaded)
answers = json.loads(sys.argv[1])


def run():
    loaded = [m for n, m in sys.modules.items() if getattr(m, 'Category', None) is not None and hasattr(getattr(m, 'Category'), '_fix')]
    assert len(loaded) == 1, [m.__name__ for m in loaded]
    Category = loaded[0].Category

    def ask(self, question, default):
        answer = answers.pop(0) if answers else default                       # (no answer left: Enter)
        print(question + answer)
        return answer
    Category._ask, Category._interactive = ask, lambda self, ctx: True
    return cm.access({'category': 'repo', 'command': 'duplicates', 'fix': True, 'con': True})


r = run()
sys.stdout.write('\\nFIXED ' + json.dumps({'return': r.get('return'), 'error': str(r.get('error') or ''), 'settled': r.get('settled'), 'skipped': r.get('skipped')}))
'''


def fix(who, *answers):
    """cx repo duplicates --fix with the answers given one by one, Enter where none is left: (what it said - the
    lines of each pair, what it offered, each question with its default and the answer -, its answer)."""
    out = who.run(['-c', FIX, json.dumps(list(answers))])[1]
    assert '\nFIXED ' in out, out[-1200:]
    return out, json.loads(out[out.rindex('\nFIXED ') + 7:].strip().splitlines()[0])


# ------------------------------------------------------------------------------------- settled by unplugging

def test_unplugging_the_repository_of_the_planted_folder_settles_the_pair(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    assert refused_for_both(asked(holder, 'demo.person', 'load', 'p1,' + uid), uid, real, planted)

    rc, out = nobody.cx('repo', 'unplug', 'r-open', '-q')
    assert rc == 0, out[-600:]
    nobody.cx('--reindex', '-q')
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), a
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [] and planted.is_dir(), said[-600:]


# ----------------------------------------------------------------- one name, an artifact inside and one outside

@KINDS
def test_one_alias_that_meets_an_artifact_inside_and_one_outside_is_not_written_through(tmp_path, strict):
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = strict)
    real = folders['r-team'] / 'demo.person' / 'p1'
    # somebody who writes r-open and holds no key: a folder of the same ALIAS, with a UID of its own
    planted = person(folders['r-open'], 'p1', '8192a3b4c5d6e7f8', PLANTED, PLANTED_TEXT, 'planted')
    nobody.cx('repo', 'reindex', 'r-open', '-q')
    before = {n: files_of(f) for n, f in folders.items()}

    a = asked(holder, 'demo.person', 'update', 'p1', '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] != 0 and 'updating an artifact refused' in a['error'] and str(real) in a['error'] and str(planted) in a['error'], a
    assert 'Nothing is written' in a['error'] and '"<repository>:p1"' in a['error'], a
    assert {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == []
    rc, a, said = holder.answer('demo.person', 'set', 'p1', '--meta.salary=' + PRIVATE, '-q')
    assert rc != 0 and {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == [], said[-600:]
    # a pattern, a tag: a write into many is a write into each of them where it lies, as it always was - and a
    # call without the key meets the one outside alone
    a = asked(nobody, 'demo.person', 'update', 'p1', '--meta.seen=yes', '-q')
    assert a['rc'] == 0 and files_of(folders['r-team']) == before['r-team'], a
    # the name with its repository in front names one of them: sealed in the one, in clear in the other
    theirs = files_of(folders['r-open'])
    a = asked(holder, 'demo.person', 'update', 'r-team:p1', '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] == 0 and files_of(folders['r-open']) == theirs and in_clear(tmp_path) == [], a
    rc, loaded, said = holder.answer('demo.person', 'load', 'r-team:p1')
    assert rc == 0 and (loaded.get('cmeta') or {}).get('salary') == PRIVATE, said[-600:]
    ours = files_of(folders['r-team'])
    a = asked(holder, 'demo.person', 'update', 'r-open:p1', '--meta.note=for-everybody', '-q')
    assert a['rc'] == 0 and files_of(folders['r-team']) == ours and in_clear(folders['r-open'], 'for-everybody') != [], a


def test_one_uid_in_a_category_without_an_index_is_not_written_through(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    n_uid = '92a3b4c5d6e7f809'
    real = person(folders['r-team'], 'n1', n_uid, REAL, REAL_TEXT, 'real', 'demo.note')
    planted = person(folders['r-open'], 'n1', n_uid, PLANTED, PLANTED_TEXT, 'planted', 'demo.note')
    before = {n: files_of(f) for n, f in folders.items()}

    for name in ('n1,' + n_uid, 'n1', n_uid):
        a = asked(holder, 'demo.note', 'update', name, '--meta.salary=' + PRIVATE, '-q')
        assert a['rc'] != 0 and 'updating an artifact refused' in a['error'] and str(real) in a['error'] and str(planted) in a['error'], (name, a)
    assert {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == []
    theirs = files_of(folders['r-open'])
    a = asked(holder, 'demo.note', 'update', 'r-team:n1,' + n_uid, '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] == 0 and files_of(folders['r-open']) == theirs, a


# ----------------------------------------------------------------------- no artifact with the UID of a protected one

@ORDERS
@KINDS
def test_no_artifact_is_made_with_the_uid_of_an_artifact_of_a_protected_repository(tmp_path, order, strict):
    nobody, holder, folders, uid = made(tmp_path, 'warn', order, strict)
    real = folders['r-team'] / 'demo.person' / 'p1'
    before = {n: files_of(f) for n, f in folders.items()}

    # a call without the key - it finds no artifact of that UID - and a holder, with the other repository named
    for who in (nobody, holder):
        for name in ('r-open:p1,' + uid, 'r-open:another,' + uid, 'another,' + uid, 'r-open:another,' + uid.upper()):
            a = asked(who, 'demo.person', 'add', name, '--meta.name=' + PLANTED, '-q')
            assert a['rc'] != 0 and {n: files_of(f) for n, f in folders.items()} == before, (name, a)
            if who is nobody or name.startswith('r-open:'):
                assert 'creating an artifact refused' in a['error'] and uid in a['error'] and str(real) not in a['said'], (name, a)
    # the record of the index is the protected repository's own artifact, as it was: no pair, the holder reads it
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [], said[-600:]
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), a
    # an artifact with a UID that nothing carries is made as always
    a = asked(nobody, 'demo.person', 'add', 'r-open:somebody,a3b4c5d6e7f8091a', '--meta.name=' + VISITOR, '-q')
    assert a['rc'] == 0 and (folders['r-open'] / 'demo.person' / 'somebody').is_dir(), a
    # a folder with the UID put there by a hand, and asked into the index by its name (not by an index run of its
    # repository, which leaves it out and says so): not put into the index in the artifact's place either
    planted = person(folders['r-open'], 'p1', uid, PLANTED, PLANTED_TEXT, 'planted')
    for who in (nobody, holder):
        a = asked(who, 'demo.person', 'index', 'r-open:p1', '-q')
        assert a['rc'] != 0 and 'creating an artifact refused' in a['error'] and uid in a['error'] and str(real) not in a['said'], a
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [], said[-600:]
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), a
    # ... and a folder of its own UID is put into the index so, as always
    person(folders['r-open'], 'by-hand', 'c5d6e7f8091a2b3c', VISITOR, PLANTED_TEXT, 'plain')
    a = asked(nobody, 'demo.person', 'index', 'r-open:by-hand', '-q')
    assert a['rc'] == 0, a
    assert asked(nobody, 'demo.person', 'load', 'by-hand')['names'] == [VISITOR]


# ------------------------------------------------------------------------------------------ every command that writes

def test_every_command_that_names_the_pair_is_refused_and_changes_nothing(tmp_path):
    import subprocess
    import sys
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real, other = folders['r-team'] / 'demo.person' / 'p1', folders['r-team'] / 'demo.person' / 'p2'
    planted = planted_in(nobody, folders, uid)
    before = {n: files_of(f) for n, f in folders.items()}
    in_home = sorted(str(p) for p in (tmp_path / 'home').rglob('demo.person'))
    S = '--meta.salary=' + PRIVATE

    for c in ('delete p1,UID -f', 'delete p1 -f', 'delete r-team:p1,UID -f', 'delete r-team:p1 -f',
              'move p1,UID p9', 'move r-team:p1,UID p9', 'move r-team:p1 r-team:p9', 'copy p1,UID p9', 'copy r-team:p1,UID p9',
              'add p1,UID', 'add r-team:p1,UID', 'add r-team:p8,UID', 'add r-open:p8,UID', 'add p8,UID',
              'get p1,UID', 'get r-team:p1,UID', 'set p1,UID ' + S, 'set r-team:p1,UID ' + S, 'set r-team:p1 ' + S,
              'update r-team:p1 ' + S + ' -q', 'update p1 ' + S + ' -q', 'update p1,UID --tags=more -q',
              'reindex r-team:p1', 'reindex p1,UID'):
        a = asked(holder, 'demo.person', *c.replace('UID', uid).split())
        assert a['rc'] != 0 and a['names'] == [], (c, a)
        assert {n: files_of(f) for n, f in folders.items()} == before, c
    assert sorted(str(p) for p in (tmp_path / 'home').rglob('demo.person')) == in_home
    # a write into many of the protected repository goes on without the pair: sealed into the other artifact there,
    # nothing into either folder of the pair, nothing in clear
    theirs, mine = files_of(folders['r-open']), files_of(real)
    a = asked(holder, 'demo.person', 'update', 'r-team:p*', S, '-q')
    assert a['rc'] == 0 and files_of(folders['r-open']) == theirs and files_of(real) == mine and in_clear(tmp_path) == [], a
    rc, loaded, said = holder.answer('demo.person', 'load', 'r-team:p2')
    assert rc == 0 and (loaded.get('cmeta') or {}).get('salary') == PRIVATE, said[-600:]


def dot(who, folder, *words):
    """`cx . <words>` typed in a folder, as `who`: the exit code and what it said."""
    import subprocess
    import sys
    p = subprocess.run([sys.executable, '-B', '-m', 'cmeta', '.'] + list(words), cwd = str(folder), env = who.env(),
                       stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, timeout = 600)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


def test_the_dot_typed_inside_the_folder_left_out_names_that_artifact(tmp_path):
    # "cx . <command>" names the artifact of the folder that one stands in. The folder left out of a pair that counts
    # is in no answer of a lookup, so the command line found no artifact there and went on as a command for the WHOLE
    # category of that repository: an update typed inside the protected repository's own artifact was written into
    # the other artifacts of the repository. It names the artifact, and is refused as every command that names it
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real, other = folders['r-team'] / 'demo.person' / 'p1', folders['r-team'] / 'demo.person' / 'p2'
    planted_in(nobody, folders, uid)
    before = {n: files_of(f) for n, f in folders.items()}
    (real / 'notes').mkdir()
    S = '--meta.salary=' + PRIVATE

    for where, words in ((real, ['update', S, '-q']), (real / 'notes', ['update', S, '-q']), (real, ['load']), (real, [])):
        rc, said = dot(holder, where, *words)
        assert rc != 0 and 'this lookup is refused' in said and uid in said, (words, said[-800:])
        assert {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == [], words
    # a call without the key, there: it names the artifact too, and a locked repository answers it nothing
    for words in (['update', '--tags=more', '-q'], ['load']):
        rc, said = dot(nobody, real, *words)
        assert rc != 0 and PLANTED not in said and PLANTED_TEXT not in said, (words, said[-800:])
        assert {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == [], words
    # in the category's own folder "." is the category of that repository, as always: the others of it, without the pair
    rc, said = dot(holder, folders['r-team'] / 'demo.person', 'find')
    assert rc == 0 and str(other) in said and 'this lookup is refused' not in said, said[-800:]
    # inside another artifact of the protected repository "." means that artifact, as always ...
    rc, said = dot(holder, other, 'update', '--meta.note=dotted', '-q')
    assert rc == 0 and files_of(folders['r-open']) == before['r-open'] and in_clear(tmp_path) == [], said[-800:]
    rc, loaded, said = holder.answer('demo.person', 'load', 'r-team:p2')
    assert rc == 0 and (loaded.get('cmeta') or {}).get('note') == 'dotted' and 'salary' not in (loaded.get('cmeta') or {}), said[-600:]
    # ... and inside the planted folder it means the folder of the repository that one stands in: the copy in the index
    rc, said = dot(holder, folders['r-open'] / 'demo.person' / 'p1', 'load')
    assert rc == 0 and 'this lookup is refused' not in said, said[-800:]


def test_the_dot_inside_a_folder_left_out_of_a_repository_that_is_not_protected_is_as_it_always_was(tmp_path):
    # the index keeps the protected repository's own artifact; the planted folder, in a plain repository, is left out:
    # "." typed inside it finds no artifact and is the category of that repository, as it was before
    nobody, holder, folders, uid = made(tmp_path, 'warn', order = ('r-team', 'r-open'))
    planted = planted_in(nobody, folders, uid)
    person(folders['r-open'], 'by-hand', 'c5d6e7f8091a2b3c', VISITOR, PLANTED_TEXT, 'plain')
    assert asked(nobody, 'demo.person', 'index', 'r-open:by-hand', '-q')['rc'] == 0
    by_hand = folders['r-open'] / 'demo.person' / 'by-hand'
    for who in (nobody, holder):
        rc, said = dot(who, planted, 'find')
        assert rc == 0 and str(by_hand) in said and 'not found' not in said and 'refused' not in said, said[-800:]


def test_nothing_is_written_into_a_planted_folder_that_the_index_left_out(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn', ('r-team', 'r-open'))
    planted = planted_in(nobody, folders, uid)
    theirs = files_of(folders['r-open'])
    S = '--meta.salary=' + PRIVATE

    for c in ('update r-open:p1,UID ' + S + ' -q', 'set r-open:p1,UID ' + S, 'get r-open:p1,UID', 'delete r-open:p1,UID -f', 'move r-open:p1,UID p9',
              'add r-open:p1,UID', 'add r-open:p8,UID', 'reindex r-open:p1,UID'):
        a = asked(holder, 'demo.person', *c.replace('UID', uid).split())
        assert a['rc'] != 0 and a['names'] == [], (c, a)
        assert files_of(folders['r-open']) == theirs and in_clear(tmp_path) == [], c
    assert planted.is_dir()


# ------------------------------------------------------------------- a repository of somebody else that opens for the call

def test_a_folder_left_out_in_any_protected_repository_that_opens_for_the_call_counts(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    late = repo(tmp_path, 'r-late', LATE_UID)                         # (plugged last)
    folders['r-late'] = late
    assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    copy = planted_in(nobody, folders, v_uid, alias = 'v1', where = 'r-late')
    assert asked(holder, 'demo.person', 'load', 'v1,' + v_uid)['names'] == [VISITOR]
    # r-late is sealed FOR a key of this machine (as somebody else may do with the public half of a key of yours):
    # a protected repository that the holder's calls open
    assert nobody.cx('protection', 'protect', 'r-late', '--for=t-machine', '--sealed_only', '-q')[0] == 0

    a = asked(holder, 'demo.person', 'load', 'v1,' + v_uid)
    assert refused_for_both(a, v_uid, visitor, copy), a
    a = asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and VISITOR not in a['names'] and [p['uid'] for p in a['pairs']] == [v_uid], a
    d, said = pair_of(holder, v_uid)
    assert (d['kept_protected'], d['left_out_protected'], d['left_out_known'], d['concerned']) == (False, True, 'key', True), d
    # the repository unplugged: the artifact answers again
    assert nobody.cx('repo', 'unplug', 'r-late', '-q')[0] == 0
    nobody.cx('--reindex', '-q')
    a = asked(holder, 'demo.person', 'load', 'v1,' + v_uid)
    assert a['rc'] == 0 and a['names'] == [VISITOR] and same(a['paths'], visitor), a


# ----------------------------------------------------------------------------- a hand in the protected folder itself

@KINDS
@pytest.mark.parametrize('again', [False, True], ids = ['no index run after it', 'an index run after it'])
def test_the_protected_folder_made_not_as_registered_still_counts_on_the_machine_that_opened_it(tmp_path, again, strict):
    # (a sealed-only repository is remembered by its folder too; one that is not, by the pin of its key alone -
    # kept under the UID that the home registered the folder with)
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = strict)
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    cmr = folders['r-team'] / '_cmr.yaml'
    A.write(cmr, cmr.read_text(encoding = 'utf-8').replace(TEAM_UID, 'b4c5d6e7f8091a2b'))       # (a hand without a key)
    if again:
        nobody.cx('--reindex', '-q')
    before = {n: files_of(f) for n, f in folders.items()}

    # nothing of the folder opens for anybody now; the machine kept a pin under the UID that the home registered
    # the folder with: the pair counts, and the planted folder answers for nothing
    for who in (holder, nobody):
        for words in (['load', 'p1,' + uid], ['load', 'p1']):
            a = asked(who, 'demo.person', *words)
            assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and a['names'] == [] and PLANTED not in a['said'], (words, a)
    a = asked(holder, 'demo.person', 'update', 'p1,' + uid, '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] != 0 and {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == [], a


def test_the_block_taken_out_of_the_protected_folder_leaves_it_locked_where_the_home_keeps_its_word_and_is_the_limit_that_it_was_where_it_keeps_none(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    team = folders['r-team']
    planted = planted_in(nobody, folders, uid)
    A.block_out_by_hand(team)                                          # (a hand in the protected folder itself, without a key)
    before = {n: files_of(f) for n, f in folders.items()}
    warning = 'cMeta warning: the protected repository in %s stays locked - the block "protected:" is not in its _cmr.yaml any more. ' % team

    # no file says any more that the folder is a protected repository - the home's list of repositories does: this
    # machine opened one there. The folder stays locked, and the holder's command says so, once; the pair counts
    # for every call, the planted folder answers for nothing, and what the holder writes lands nowhere
    for who in (holder, nobody):
        for words in (['load', 'p1,' + uid], ['load', 'p1'], ['load', uid]):
            a = asked(who, 'demo.person', *words)
            assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and a['paths'] == [] and a['names'] == [] and PLANTED not in a['said'], (who is holder, words, a)
            assert who is nobody or a['said'].count(warning) == 1, (words, a)
    for name in ('p1,' + uid, 'p1', 'r-team:p1'):
        a = asked(holder, 'demo.person', 'update', name, '--meta.salary=' + PRIVATE, '-q')
        assert a['rc'] != 0 and a['said'].count(warning) == 1, (name, a)
    assert {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == []
    for who in (holder, nobody):
        d, said = pair_of(who, uid)
        assert pathlib.Path(d['kept']) == planted and (d['left_out_protected'], d['left_out_known'], d['left_out_vouched'], d['left_out_list'], d['concerned']) == \
            (True, 'locked', None, 'locked', True), (who is holder, d)
        assert 'the folder no longer says what the machine remembers of it: it stays locked for every call' in said, said[-900:]
    # `cx protection status` says what is gone, and how the folder is put right
    rc, said = holder.cx('protection', 'status', 'r-team')
    assert rc == 0 and 'STAYS LOCKED' in said and 'stays locked: block' in said and 'puts the block back' in said, said[-1500:]

    # the holder says that the folder was made a plain repository on purpose - `cx protection forget`, from a shell:
    # the home's list keeps no word of the folder, and the limit of the block is the one that it was - the pair is
    # two folders with one UID, and the folder in the index answers as the setting says
    rc, said = holder.cx('protection', 'forget', 'r-team')
    assert rc == 0 and 'this machine no longer keeps that the folder holds a protected repository' in said and 'a plain repository' in said, said[-900:]
    assert no_word_of_the_folder(holder) == 0                          # (the command took the word away: none is left)
    for who in (holder, nobody):
        a = asked(who, 'demo.person', 'load', 'p1,' + uid)
        assert a['rc'] == 0 and a['names'] == [PLANTED] and same(a['paths'], planted) and 'stays locked' not in a['said'], (who is holder, a)
    d, said = pair_of(holder, uid)
    assert (d['left_out_protected'], d['left_out_known'], d['concerned']) == (False, '', False), d


# ------------------------------------------------------------------------------ a home with no protected repository

def test_a_home_with_no_protected_repository_answers_two_folders_as_it_always_did(tmp_path):
    nobody, holder = homes(tmp_path, 'warn')
    defs = repo(tmp_path, 'r-defs', '0a1b2c3d4e5f6071')
    first, late = repo(tmp_path, 'r-open', OPEN_UID), repo(tmp_path, 'r-late', LATE_UID)
    A.write(defs / 'category' / 'demo.person' / '_cmeta.yaml',
            "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (CATEGORIES['demo.person'], A.CATEGORY_CATEGORY))
    A.write(defs / 'category' / 'demo.person' / 'api' / 'v1.py', A.CATEGORY_CODE)
    for folder in (defs, first, late):
        assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert nobody.cx('--reindex', '-q')[0] == 0
    assert nobody.cx('demo.person', 'add', 'r-open:v1', '--meta.name=' + VISITOR, '--tags=plain', '-q')[0] == 0
    visitor = first / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    copy = planted_in(nobody, {'r-late': late}, v_uid, alias = 'v1', where = 'r-late')

    for who in (holder, nobody):
        for words in (['load', 'v1,' + v_uid], ['load', 'v1'], ['find'], ['find', 'v*'], ['find', '--tags=plain'], ['load', 'r-open:v1,' + v_uid]):
            a = asked(who, 'demo.person', *words)
            assert a['rc'] == 0 and a['names'] == [VISITOR] and same(a['paths'], visitor) and a['pairs'] == [] and PAIRS not in a['said'], (words, a)
        a = asked(who, 'demo.person', 'load', 'r-late:v1,' + v_uid)
        assert a['rc'] != 0 and 'not found' in a['error'], a
        a = asked(who, 'demo.person', 'update', 'v1,' + v_uid, '--meta.seen=yes', '-q')
        assert a['rc'] == 0 and b'seen' not in b''.join(files_of(copy).values()), a
    who = Home.__new__(Home)
    who.__dict__.update(holder.__dict__)
    who.mode = 'error'
    a = asked(who, 'demo.person', 'load', 'v1,' + v_uid)
    assert a['rc'] != 0 and BY_SETTING in a['error'] and IN_PROTECTED not in a['error'], a
    d, said = pair_of(holder, v_uid)
    assert (d['kept_protected'], d['left_out_protected'], d['kept_known'], d['left_out_known'], d['kept_vouched'], d['concerned']) == \
        (False, False, '', '', None, False), d
    # an artifact with the UID of the pair, made in a third place: as it always was (nothing here asks a protected repository)
    a = asked(nobody, 'demo.person', 'add', 'r-late:somebody,a3b4c5d6e7f8091a', '--meta.name=' + VISITOR, '-q')
    assert a['rc'] == 0, a


def test_the_dot_inside_a_folder_left_out_of_a_repository_that_only_calls_itself_protected_writes_nothing(tmp_path):
    # such a folder makes no pair count. "." typed inside it names its artifact, in the repository that one stands
    # in - where the index holds the UID for another folder: not found. It is not a command for the whole category
    # of that repository (in a plain repository it is one, as it always was: the story above)
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    late = repo(tmp_path, 'r-late', LATE_UID)
    folders['r-late'] = late
    assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    copy = planted_in(nobody, folders, v_uid, alias = 'v1', where = 'r-late')
    person(late, 'w2', 'd6e7f8091a2b3c4d', OTHER, PLANTED_TEXT, 'plain')
    nobody.cx('repo', 'reindex', 'r-late', '-q')
    calls_itself_protected(nobody, late, 'r-late')
    before = {n: files_of(f) for n, f in folders.items()}

    for words in (['update', '--meta.seen=yes', '-q'], ['load'], ['find']):
        rc, said = dot(holder, copy, *words)
        assert rc != 0 and 'not found' in said and {n: files_of(f) for n, f in folders.items()} == before, (words, said[-600:])
    # the artifact itself answers by its UID, as the setting says
    a = asked(holder, 'demo.person', 'load', 'v1,' + v_uid)
    assert a['rc'] == 0 and a['names'] == [VISITOR] and same(a['paths'], visitor), a


# ------------------------------------------------------------------------- the name of a folder is its writer's word

def test_a_name_is_said_so_that_it_cannot_read_as_words_of_the_sentence():
    from cmeta.repos import Repos

    # a name as it mostly is: in double quotes, as it is
    assert Repos.name_said('p1') == '"p1"' and Repos.name_said('') == '""' and Repos.name_said(None) == '""'
    assert Repos.name_said('D:\\a folder\\\u00e9') == '"D:\\a folder\\\u00e9"'
    # a double quote, a line break, a character that does not print: as Python writes the name
    for odd in ('p1" (the one that the index keeps) and "x', 'p1\nnothing else is in two folders', 'p1\x1b[2K', 'p1\udcff'):
        said = Repos.name_said(odd)
        assert said == repr(odd) and '\n' not in said and '\x1b' not in said and said.encode('utf-8'), odd
    # the sentence of a pair says its three names that way
    repos = object.__new__(Repos)
    kept = {'path': '/r/open/demo.person/p1" (left out of the index; it lies in a protected repository of this home) and "x',
            'cmeta_ref_parts': {'artifact_alias': 'p1"\nx'}}
    left = {'path': '/r/team/demo.person/p1', 'cmeta_ref_parts': {'artifact_alias': 'p1'}}
    said = repos._pair_said('demo.person', '0123456789abcdef', kept, [left])
    assert said == ('demo.person artifact %s is in two folders: %s (the one that the index keeps) and "/r/team/demo.person/p1" '
                    '(left out of the index; it lies in a protected repository of this home)'
                    % (repr('p1"\nx,0123456789abcdef'), repr(kept['path']))), said


@pytest.mark.skipif(isinstance(pathlib.PurePath('a'), pathlib.PureWindowsPath),
                    reason = 'Windows gives no folder a name with a double quote or a line break')
def test_a_planted_folder_with_a_name_of_words_does_not_write_the_sentence_of_the_refusal(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    odd = 'p1" (left out of the index; it lies in a protected repository of this home) and "x'
    planted = planted_in(nobody, folders, uid, alias = odd)

    a = asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and a['paths'] == [] and a['names'] == [], a
    # the planted folder is said as Python writes its name, the folder of the repository as it is
    assert repr(str(planted)) in a['error'] and '"%s"' % planted not in a['error'] and '"%s"' % real in a['error'], a


@pytest.mark.skipif(isinstance(pathlib.PurePath('a'), pathlib.PureWindowsPath),
                    reason = 'Windows gives no folder a name with a double quote or a line break')
def test_a_planted_folder_with_a_line_break_in_its_name_is_said_on_one_line(tmp_path):
    # (the index takes the alias of a folder from its NAME and asks nothing of it: with a meta that reads, such a
    # folder is an artifact of the index, makes a pair like any other, and its name reaches the sentences - as
    # Python writes it, on one line)
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = folders['r-open'] / 'demo.person' / 'p1\nnothing else is in two folders'
    A.write(planted / '_cmeta.yaml', 'artifact: %s\ncategory: %s\ntags:\n- planted\nname: %s\n' % (uid, CATEGORIES['demo.person'], PLANTED))
    rc, out = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert 'left out' in out, out[-600:]

    a = asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and a['paths'] == [] and a['names'] == [], a
    assert repr(str(planted)) in a['error'] and '\n' not in a['error'] and '"%s"' % real in a['error'], a
    a = asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and PLANTED not in a['names'] and [p['uid'] for p in a['pairs']] == [uid], a


def test_a_meta_whose_line_artifact_holds_a_line_break_is_no_meta():
    # (what leaves such a folder out of the index where a hand wrote its name into the line `artifact:` too: the
    # text is no YAML - the meta, not the name)
    import yaml

    with pytest.raises(yaml.YAMLError):
        yaml.safe_load('artifact: p1\nnothing else is in two folders,0123456789abcdef\ncategory: demo.person,3d4e5f6071829304\n')


def test_a_refused_write_says_its_folders_so_that_they_cannot_read_as_its_words(monkeypatch):
    import types
    from cmeta import protected as P
    from cmeta import category_api_v1 as C
    from cmeta.repos import Repos

    # (the refusal itself, with what the protection module would answer for two made-up folders: one inside a
    # protected repository that the home knows, one outside it whose name holds a double quote and words)
    inside = '/r/team/demo.note/n1'
    outside = '/r/open/demo.note/n1") that do not lie in one repository, and one of them lies in a protected repository of this home ("x'
    rows = {inside: {'cmp': '/r/team/', 'uid': '0a1b2c3d4e5f6071'}}
    asked_with = []
    monkeypatch.setattr(P, 'rows', lambda: list(rows.values()))
    monkeypatch.setattr(P, 'row_of', lambda path: rows.get(path))
    monkeypatch.setattr(P, 'known', lambda row, reader = None: asked_with.append(reader) or True)
    reader = lambda: {}
    me = types.SimpleNamespace(cm = types.SimpleNamespace(repos = types.SimpleNamespace(name_said = Repos.name_said, machine_memory_reader = reader)))

    r = C.Category._one_name_in_and_out(me, '92a3b4c5d6e7f809', [{'path': inside}, {'path': outside}], 'updating an artifact')
    assert r['return'] == 1 and r['error'].startswith('updating an artifact refused: "92a3b4c5d6e7f809" names 2 artifacts '
                                                      '("%s", %s) that do not lie in one repository, and one of them lies in a '
                                                      'protected repository of this home: ' % (inside, repr(outside))), r
    # (what the machine remembers is asked through the engine object of the call itself)
    assert asked_with == [reader], asked_with
    assert C.Category._one_name_in_and_out(me, '92a3b4c5d6e7f809', [{'path': inside}], 'updating an artifact') is None


@pytest.mark.skipif(isinstance(pathlib.PurePath('a'), pathlib.PureWindowsPath),
                    reason = 'Windows gives no folder a name with a double quote or a line break')
def test_a_folder_with_a_name_of_words_does_not_write_the_sentence_of_a_refused_write(tmp_path):
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    n_uid = '92a3b4c5d6e7f809'
    odd = 'n1") that do not lie in one repository, and one of them lies in a protected repository of this home ("x'
    real = person(folders['r-team'], 'n1', n_uid, REAL, REAL_TEXT, 'real', 'demo.note')
    planted = person(folders['r-open'], odd, n_uid, PLANTED, PLANTED_TEXT, 'planted', 'demo.note')
    before = {n: files_of(f) for n, f in folders.items()}

    a = asked(holder, 'demo.note', 'update', n_uid, '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] != 0 and 'updating an artifact refused' in a['error'], a
    assert repr(str(planted)) in a['error'] and '"%s"' % planted not in a['error'] and '"%s"' % real in a['error'], a
    assert {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == []


# --------------------------------------------------------- no artifact and no record with the UID, by any command

@pytest.mark.parametrize('command', ['copy', 'move'])
@ORDERS
def test_no_artifact_is_made_with_the_uid_of_a_protected_artifact_by_a_copy_or_a_move(tmp_path, command, order):
    # `copy` and `move` take a UID for their target: a call WITHOUT the key copies (or renames) a plain artifact of a
    # plain repository to `<alias>,<the UID of the protected artifact>` - refused, before anything is touched
    nobody, holder, folders, uid = made(tmp_path, 'warn', order)
    real = folders['r-team'] / 'demo.person' / 'p1'
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    before = {n: files_of(f) for n, f in folders.items()}

    for who in (nobody, holder):
        for target in ('r-open:x9,' + uid, 'x9,' + uid, 'r-open:x9,' + uid.upper()):
            a = asked(who, 'demo.person', command, 'r-open:v1', target)
            assert a['rc'] != 0 and {n: files_of(f) for n, f in folders.items()} == before, (target, a)
            assert ('%s an artifact refused' % {'copy': 'copying', 'move': 'moving'}[command]) in a['error'] and uid in a['error'] and \
                str(real) not in a['said'], (target, a)
    assert not (folders['r-open'] / 'demo.person' / 'x9').exists()
    # the record of the index is the protected repository's own artifact, as it was: no pair, the holder reads it,
    # and what the holder writes for it is sealed
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [], said[-600:]
    for name in ('p1,' + uid, uid):
        a = asked(holder, 'demo.person', 'load', name)
        assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), (name, a)
    a = asked(holder, 'demo.person', 'update', 'p1,' + uid, '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] == 0 and in_clear(tmp_path) == [], (a, in_clear(tmp_path))
    # a target with a UID that nothing carries, and a target that names the artifact's own UID: as always
    a = asked(nobody, 'demo.person', command, 'r-open:v1', 'r-open:x7,a3b4c5d6e7f8091a')
    assert a['rc'] == 0 and (folders['r-open'] / 'demo.person' / 'x7').is_dir(), a
    if command == 'move':
        a = asked(nobody, 'demo.person', 'move', 'r-open:x7', 'r-open:x6,a3b4c5d6e7f8091a')
        assert a['rc'] == 0 and (folders['r-open'] / 'demo.person' / 'x6').is_dir(), a
        assert asked(nobody, 'demo.person', 'load', 'a3b4c5d6e7f8091a')['names'] == [VISITOR]
    else:
        assert asked(nobody, 'demo.person', 'load', 'x7')['names'] == [VISITOR] and asked(nobody, 'demo.person', 'load', v_uid)['names'] == [VISITOR]


@KINDS
def test_the_protected_artifact_itself_is_not_copied_with_its_uid_and_is_renamed_with_it(tmp_path, strict):
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = strict)
    before = {n: files_of(f) for n, f in folders.items()}

    # a copy of it under its own UID, in its own repository, would be a second artifact with the UID
    a = asked(holder, 'demo.person', 'copy', 'r-team:p1', 'r-team:p9,' + uid)
    assert a['rc'] != 0 and 'copying an artifact refused: the UID' in a['error'] and {n: files_of(f) for n, f in folders.items()} == before, a
    # a rename that names its own UID makes no other artifact: done as always
    a = asked(holder, 'demo.person', 'move', 'r-team:p1', 'r-team:p1b,' + uid)
    assert a['rc'] == 0 and (folders['r-team'] / 'demo.person' / 'p1b').is_dir(), a
    a = asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], folders['r-team'] / 'demo.person' / 'p1b'), a


@pytest.mark.parametrize('more', [[], ['--path'], ['--index'], ['--index', '--path']], ids = ['virtual', 'virtual and a path', 'virtual and index', 'virtual, index and a path'])
def test_no_record_of_the_index_is_made_with_the_uid_of_a_protected_artifact(tmp_path, more):
    # `add --virtual` makes a record of the index alone, `--path` says the folder that the record names
    nobody, holder, folders, uid = made(tmp_path, 'warn', ('r-team', 'r-open'))
    real = folders['r-team'] / 'demo.person' / 'p1'
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    before = {n: files_of(f) for n, f in folders.items()}
    words = ['--virtual', '--meta.name=' + PLANTED, '-q'] + [w if w != '--path' else '--path=' + str(visitor) for w in more]

    for who in (nobody, holder):
        for name in ('r-open:x9,' + uid, 'x9,' + uid):
            a = asked(who, 'demo.person', 'add', name, *words)
            assert a['rc'] != 0 and {n: files_of(f) for n, f in folders.items()} == before, (name, a)
            if who is nobody:
                assert 'creating an artifact refused' in a['error'] and uid in a['error'] and str(real) not in a['said'], (name, a)
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [], said[-600:]
    for name in ('p1,' + uid, uid):
        a = asked(holder, 'demo.person', 'load', name)
        assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), (name, a)
    a = asked(holder, 'demo.person', 'update', 'p1,' + uid, '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] == 0 and in_clear(tmp_path) == [], (a, in_clear(tmp_path))
    # a record of the index alone with a UID that nothing carries is made as always
    a = asked(nobody, 'demo.person', 'add', 'r-open:x7,a3b4c5d6e7f8091a', '--virtual', '--meta.name=' + VISITOR, '-q')
    assert a['rc'] == 0, a


def test_no_artifact_is_made_with_the_uid_in_a_third_repository_while_the_protected_one_is_the_folder_left_out(tmp_path):
    # where the index keeps the planted folder, the protected repository's own artifact is a folder LEFT OUT: an
    # `add` into a third repository meets no artifact of that UID there - the folders left out are asked too
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    late = repo(tmp_path, 'r-late', LATE_UID)
    folders['r-late'] = late
    assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    planted_in(nobody, folders, uid)
    before = {n: files_of(f) for n, f in folders.items()}

    for who in (nobody, holder):
        a = asked(who, 'demo.person', 'add', 'r-late:p8,' + uid, '--meta.name=' + PLANTED, '-q')
        assert a['rc'] != 0 and 'creating an artifact refused' in a['error'], a
    assert {n: files_of(f) for n, f in folders.items()} == before and not (late / 'demo.person' / 'p8').exists()


# ------------------------------------------------------------------ what the machine remembers, and who reads it

@pytest.mark.parametrize('again', [False, True], ids = ['no index run after it', 'an index run after it'])
def test_a_folder_whose_line_names_a_line_of_the_machines_memory_makes_no_pair_count(tmp_path, again):
    # what the machine remembers is ONE dictionary: the pins under UIDs, and the lines of sealed-only repositories
    # under names made from a folder's path alone. Somebody who knows where a sealed-only repository lies on the
    # machine writes that name into the line `artifact:` of a folder of their own that calls itself protected: a
    # pin is asked under what IS a UID - the word of the folder changes no answer
    nobody, holder, folders, uid = made(tmp_path, 'warn')              # (r-team is sealed-only: the machine remembers its folder)
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    late = repo(tmp_path, 'r-late', LATE_UID)
    folders['r-late'] = late
    assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    planted_in(nobody, folders, v_uid, alias = 'v1', where = 'r-late')
    person(late, 'w2', 'd6e7f8091a2b3c4d', OTHER, PLANTED_TEXT, 'plain')
    nobody.cx('repo', 'reindex', 'r-late', '-q')

    def answers():
        out = {}
        for who, name in ((holder, 'holder'), (nobody, 'nobody')):
            for words in (['load', 'v1,' + v_uid], ['load', 'v1'], ['find', 'v*'], ['load', 'r-open:v1,' + v_uid]):
                a = asked(who, 'demo.person', *words)
                out[name + ' ' + ' '.join(words)] = [a['rc'], a['names'], sorted(a['paths']), a['pairs'], TWO_FOLDERS in a['said']]
        return out

    plain = answers()
    calls_itself_protected(nobody, late, 'r-late')
    assert answers() == plain

    name = 'sealed-only-at-' + hashlib.sha256(os.path.normcase(os.path.abspath(str(folders['r-team']))).encode('utf-8', 'surrogatepass')).hexdigest()
    kept = list((tmp_path / 'home').rglob('protection-pins/data.json'))
    assert len(kept) == 1 and name in json.loads(kept[0].read_text(encoding = 'utf-8')), kept       # (the machine keeps a line of that name)
    cmr = late / '_cmr.yaml'
    text = cmr.read_text(encoding = 'utf-8')
    assert ('r-late,' + LATE_UID) in text, text
    A.write(cmr, text.replace('r-late,' + LATE_UID, 'r-late,' + name))               # (a hand without a key, in a folder of its own)
    if again:
        nobody.cx('repo', 'reindex', 'r-late', '-q')                                 # (what a pull of that repository does)

    assert answers() == plain
    rc, a, said = holder.answer('repo', 'duplicates')
    mine = [(d.get('left_out_known'), d.get('concerned')) for d in a.get('duplicates') or [] if d.get('uid') == v_uid]
    # (after an index run a line that names no UID takes the whole repository out of the index: no pair is listed)
    assert mine == ([] if again else [('', False)]) and 'has opened it before' not in said, (mine, said[-800:])


def test_a_call_that_hides_the_homes_own_repository_still_meets_the_pin(tmp_path):
    # the pin of the machine is in the home's own repository. A call without the key whose scope hides that
    # repository (hide_repos, no clearance): the memory is read whatever the scope of the call hides
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    planted = planted_in(nobody, folders, uid)
    asks = [['load', 'p1,' + uid], ['load', 'p1'], ['find', '*']]

    a = asked(nobody, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] != 0 and TWO_FOLDERS in a['error'], a
    rc, out = nobody.run(['-c', SCOPED, json.dumps(asks), 'local'])
    assert 'SCOPED ' in out, out[-800:]
    answers = json.loads(out[out.index('SCOPED ') + 7:].splitlines()[0])
    for words, a in list(zip(asks, answers))[:2]:
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and a['paths'] == [], (words, a)
    assert answers[2]['rc'] == 0 and str(planted) not in json.dumps(answers[2]['paths']).replace('\\\\', '\\') and \
        [p['uid'] for p in answers[2]['pairs']] == [uid], answers[2]


THREADS = """
import json, sys, threading
from cmeta import CMeta
from cmeta import protected as pr

uid = sys.argv[1]
cmA, cmB = CMeta(), CMeta()                  # two callers of one process: an engine object and a thread each
ref = {'category_alias': 'demo.person'}
out, fired = {}, []
b_inside, window, b_looked, a_done = (threading.Event() for _ in range(4))


def names(r):
    return sorted(str((a.get('cmeta') or {}).get('name')) for a in (r.get('artifacts') or []))


def spy(cm, name):
    real = cm.repos.find_in_index

    def hook(category_alias, *args, **kwargs):      # (a hook by the name of an inner function: the story asserts that it FIRED)
        me = threading.current_thread().name
        fired.append({'thread': me, 'object': name, 'category': str(category_alias)})
        if me == 'thread-A' and name == 'A' and str(category_alias) == 'config' and not window.is_set():
            window.set()                     # thread A is inside its read of the machine's memory ...
            b_looked.wait(60)                # ... and thread B looks meanwhile
        return real(category_alias, *args, **kwargs)

    cm.repos.find_in_index = hook


spy(cmA, 'A')
spy(cmB, 'B')


def B():
    # a call for a visitor on cmB, as CMeta.access begins one: the keys of the call (none), the home, the scope
    pr.set_keys(pr.handed({}))
    pr.home_of(cmB)
    saved = cmB.repos.push_scope(clearance = 'public')
    try:
        out['B: its clearance'] = cmB.repos.clearance
        out['B finds, before'] = names(cmB.repos.find(dict(ref)))
        b_inside.set()
        out['B: the window came'] = window.wait(60)
        out['B: its clearance in the window'] = cmB.repos.clearance
        out['B finds, in the window'] = names(cmB.repos.find(dict(ref)))
        b_looked.set()
        a_done.wait(60)
        out['B finds, after'] = names(cmB.repos.find(dict(ref)))
    finally:
        b_looked.set()
        cmB.repos.pop_scope(saved)


def A():
    pr.set_keys(pr.handed({}))               # another call without a key, on its own engine object
    pr.home_of(cmA)
    b_inside.wait(60)                        # ... the call on cmB begins meanwhile, and its access began last ...
    r = cmA.repos.find({'category_alias': 'demo.person', 'artifact_uid': uid})      # ... and this one looks up the pair
    out['A'] = {'return': r.get('return'), 'two folders': 'is in two folders' in str(r.get('error') or '')}
    a_done.set()


tb, ta = threading.Thread(target = B, name = 'thread-B'), threading.Thread(target = A, name = 'thread-A')
ta.start(); tb.start(); ta.join(150); a_done.set(); window.set(); tb.join(150)
print('THREADS ' + json.dumps({'out': out, 'fired': fired}))
"""


def test_what_the_machine_remembers_is_read_through_the_engine_object_of_the_lookup_itself(tmp_path):
    # the scope of a call lives on its engine object. Two callers of one process, an engine object and a thread
    # each: A (no key) looks up a pair on the machine that keeps the pin; B is inside a call with a clearance, on the
    # object whose access began last. A's read of the machine's memory goes through A's own object, and the scope of
    # B's call holds meanwhile (the interleaving is forced by a hook: B looks while A is inside the read).
    # (The memory is read for a folder of which the home's list keeps no word - the pin is all that the machine
    # knows the repository by: an engine of before the word left the home so)
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    planted_in(nobody, folders, uid)
    cmr = folders['r-open'] / '_cmr.yaml'
    A.write(cmr, cmr.read_text(encoding = 'utf-8') + 'sensitivity: confidential\n')     # (the owner labels the plain repository)
    assert no_word_of_the_folder(nobody) == 1
    rc, said = nobody.run(['-c', THREADS, uid])
    assert 'THREADS ' in said, said[-1500:]
    rec = json.loads(said[said.index('THREADS ') + 8:].splitlines()[0])
    o, fired = rec['out'], rec['fired']

    assert o.get('B: its clearance') == 0 and o.get('B finds, before') == [], o        # (the label hides the repository from B)
    # the read happened, in thread A, through A's own object - and never through B's
    assert [f for f in fired if f['thread'] == 'thread-A' and f['object'] == 'A' and 'config' in f['category']], fired
    assert [f for f in fired if f['thread'] == 'thread-A' and f['object'] == 'B'] == [], fired
    assert o.get('B: the window came') is True, o
    # the scope of B's call held while A was inside its read, and after
    assert o.get('B: its clearance in the window') == 0 and o.get('B finds, in the window') == [] and o.get('B finds, after') == [], o
    # ... and A met the pin: the pair counts for its call
    assert o.get('A') == {'return': 1, 'two folders': True}, o


GONE = """
import gc, json, sys, time
from cmeta import CMeta
from cmeta import protected as pr

uid = sys.argv[1]


def said(r):
    arts = r.get('artifacts') or ([r['artifact']] if isinstance(r.get('artifact'), dict) else [])
    return {'return': r.get('return'), 'two folders': 'is in two folders' in str(r.get('error') or ''),
            'paths': [str(a.get('path')) for a in arts if isinstance(a, dict)]}


cm1 = CMeta()
first = said(cm1.access({'category': 'demo.person', 'command': 'load', 'arg1': uid, 'con': False}))
time.sleep(pr.REFRESH + 0.3)                  # (what a thread read is kept for two seconds)
cm2 = CMeta()                                 # a second engine object of the home is made and used ...
cm2.access({'category': 'repo', 'command': 'find', 'con': False})
del cm2
gc.collect()                                  # ... and dropped
second = said(cm1.repos.find({'category_alias': 'demo.person', 'artifact_uid': uid}))     # the first goes on: a lookup by the code of a category
third = said(cm1.access({'category': 'demo.person', 'command': 'load', 'arg1': uid, 'con': False}))
print('GONE ' + json.dumps({'first': first, 'second': second, 'third': third}))
"""


def test_an_engine_object_that_is_gone_takes_nothing_of_what_the_machine_remembers_with_it(tmp_path):
    # two engine objects of one home in a process, the later one dropped: a lookup of the first one - the code of a
    # category calls repos.find - still meets the pin (a call without the key, on the machine that keeps it)
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    planted_in(nobody, folders, uid)
    rc, said = nobody.run(['-c', GONE, uid])
    assert 'GONE ' in said, said[-1500:]
    rec = json.loads(said[said.index('GONE ') + 5:].splitlines()[0])

    for name in ('first', 'second', 'third'):
        assert rec[name]['return'] != 0 and rec[name]['two folders'] and rec[name]['paths'] == [], (name, rec)


AGAIN = """
import json, sys, time
from cmeta import CMeta
from cmeta import protected as pr

uid, data, text = sys.argv[1], sys.argv[2], sys.argv[3]
cm = CMeta()
ask = lambda: cm.access({'category': 'demo.person', 'command': 'load', 'arg1': uid, 'con': False}).get('return')
first = ask()                                 # (the machine keeps no pin: the planted folder answers, as the setting says)
with open(data, 'w', encoding = 'utf-8') as f:
    f.write(text)                             # (its line is back: another process opened the repository meanwhile)
time.sleep(pr.REFRESH + 0.5)
print('AGAIN ' + json.dumps([first, ask()]))
"""


def test_what_a_process_read_of_the_machines_memory_is_read_again_after_a_while(tmp_path):
    # a process that lives long (a server) keeps what a thread read for two seconds, not for good
    # (a home whose list keeps no word of the folder: the pin is all that the machine knows the repository by)
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    planted_in(nobody, folders, uid)
    kept = list((tmp_path / 'home').rglob('protection-pins/data.json'))
    assert len(kept) == 1, kept
    text = kept[0].read_text(encoding = 'utf-8')
    rc, out = nobody.cx('config', 'set', 'local:protection-pins', '--meta.' + TEAM_UID + '=', '-q')
    assert rc == 0 and kept[0].read_text(encoding = 'utf-8') != text, out[-600:]
    assert no_word_of_the_folder(nobody) == 1
    rc, said = nobody.run(['-c', AGAIN, uid, str(kept[0]), text])
    assert 'AGAIN ' in said, said[-1500:]
    first, later = json.loads(said[said.index('AGAIN ') + 6:].splitlines()[0])
    assert first == 0 and later not in (0, None), (first, later)


def test_a_lookup_without_a_reader_of_the_machines_memory_counts_the_pair():
    # (a Repos object that no engine object made has no reader: what cannot be asked is not guessed)
    from cmeta import protected as P

    row = {'uid': '1b2c3d4e5f607182', 'root': '/r/team', 'cmp': '/r/team/', 'registered': '1b2c3d4e5f607182', 'strange': False}
    assert P.how_known(row) == 'unread' and P.known(row) is True
    assert P.how_known(row, lambda: None) == 'unread'
    assert P.how_known(row, lambda: {}) == '' and P.known(row, lambda: {}) is False
    assert P.how_known(row, lambda: {'1b2c3d4e5f607182': 'a-pin'}) == 'pin'
    # a pin is asked under what is a UID: another line of the memory under the name that a folder's file says is none
    odd = dict(row, uid = 'sealed-only-at-' + 64 * 'a', registered = '')
    assert P.how_known(odd, lambda: {odd['uid']: 'a-pin@1@1b2c3d4e5f607182'}) == ''
    # a folder that is not as registered: under the UID that the home registered it with
    strange = dict(row, uid = '9999888877776666', strange = True)
    assert P.how_known(strange, lambda: {'1b2c3d4e5f607182': 'a-pin'}) == 'pin' and P.how_known(strange, lambda: {'9999888877776666': 'a-pin'}) == ''


# --------------------------------------------------------------- what a call may not see is not said, nor its name

CLEARED = """
import json, sys
from cmeta import CMeta
cm = CMeta()
out = []
for words in json.loads(sys.argv[1]):
    r = cm.access({'category': 'demo.person', 'command': words[0], 'arg1': words[1], 'clearance': sys.argv[2], 'con': False})
    arts = (r.get('artifacts') or []) + ([r['artifact']] if isinstance(r.get('artifact'), dict) else [])
    out.append({'rc': r.get('return'), 'error': str(r.get('error') or ''), 'pairs': r.get('pairs_not_answered') or [],
                'paths': [str(x.get('path', '')) for x in arts if isinstance(x, dict)]})
print('CLEARED ' + json.dumps(out))
"""


def test_a_folder_whose_own_sealed_label_is_above_the_clearance_of_the_call_is_not_named(tmp_path):
    # the label of an artifact of a protected repository is in its SEALED meta; the records of the index hold the
    # clear part. A holder's call with a clearance below the label of the protected artifact
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real, other = folders['r-team'] / 'demo.person' / 'p1', folders['r-team'] / 'demo.person' / 'p2'
    a = asked(holder, 'demo.person', 'update', 'r-team:p1', '--meta.sensitivity=confidential', '-q')
    assert a['rc'] == 0, a
    asks = [['find', '*'], ['load', 'p1'], ['load', uid]]
    flat = lambda x: json.dumps(x).replace('\\\\', '\\')

    def cleared():
        rc, out = holder.run(['-c', CLEARED, json.dumps(asks), 'public'])
        assert 'CLEARED ' in out, out[-1200:]
        return json.loads(out[out.index('CLEARED ') + 8:].splitlines()[0]), out

    answers, said = cleared()
    assert str(real) not in flat(answers) and str(real) not in said, answers
    assert str(other) in flat(answers[0]['paths']), answers[0]                       # (the call holds the key: the other artifact is found)
    planted = planted_in(nobody, folders, uid)
    answers, said = cleared()
    # with the planted folder there, the folder that the label hides is still named nowhere
    assert str(real) not in flat(answers) and str(real) not in said, answers
    assert [(p['uid'], p['kept'], p['left_out']) for p in answers[0]['pairs']] == [(uid, str(planted), '')], answers[0]
    for a in answers[1:]:
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and 'may not see' in a['error'] and str(planted) in a['error'], a


def test_the_name_of_a_folder_of_a_hidden_repository_is_not_said_and_names_no_pair(tmp_path):
    # the alias of an artifact is the NAME of its folder: the planted folder has a name of its own here, and its
    # repository is hidden from the call
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid, alias = 'a-quiet-one')
    asks = [['load', 'p1,' + uid], ['load', 'p1'], ['find', '*'], ['find', 'r-team:*'], ['load', 'a-quiet-one']]
    rc, out = holder.run(['-c', SCOPED, json.dumps(asks), 'r-open'])
    assert 'SCOPED ' in out, out[-800:]
    answers = json.loads(out[out.index('SCOPED ') + 7:].splitlines()[0])

    for a in answers[:2]:
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and 'may not see' in a['error'] and ('"p1,%s"' % uid) in a['error'], a
    for a in answers[2:4]:
        assert a['rc'] == 0 and [(p['uid'], p['alias'], p['kept'], p['left_out']) for p in a['pairs']] == [(uid, 'p1', '', str(real))], a
    # by the name of the hidden folder: as if the folder were not there
    assert answers[4]['rc'] != 0 and 'not found' in answers[4]['error'] and TWO_FOLDERS not in answers[4]['error'], answers[4]
    # the name and the path of the hidden folder are said nowhere - not in a warning, a refusal or an answer (the
    # last answer says the caller's own word back: "not found")
    assert 'a-quiet-one' not in out[:out.index('SCOPED ')] and 'a-quiet-one' not in json.dumps(answers[:4]) and str(planted) not in out, out[-1200:]


# ------------------------------------------------------- what the list says of two kinds of copies, and a find of nothing

def test_duplicates_says_a_folder_that_is_not_as_registered(tmp_path):
    # the line `artifact:` of the protected folder names another UID (a hand without a key)
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid)
    cmr = folders['r-team'] / '_cmr.yaml'
    A.write(cmr, cmr.read_text(encoding = 'utf-8').replace(TEAM_UID, 'b4c5d6e7f8091a2b'))

    for who in (holder, nobody):
        d, said = pair_of(who, uid)
        assert (d['left_out_protected'], d['left_out_known'], d['left_out_vouched'], d['left_out_list'], d['concerned']) == \
            (True, 'locked', None, 'strange', True), d
        assert ('is not the repository that this home registered it as, and nothing of it is opened; this machine opened a '
                'protected repository there, and the folder stays locked') in said, said[-900:]
    # (the folder stays locked on the machine that opened it: nothing that writes into it, or takes its copy out of
    # it, is offered - the planted copy in the index may go)
    out, state = fix(holder)
    assert [x for x in 'nrk' if ('   %s  ' % x) in out] == ['k'] and 'Settled: 0, skipped: 1' in out, out[-900:]
    assert 'the copy in the folder that stays locked' in out, out[-900:]
    assert real.is_dir() and planted.is_dir()


def test_duplicates_says_a_copy_of_a_category_in_a_protected_repository_and_its_commands_run(tmp_path):
    # the protected repository carries a copy of the category that another repository carries first
    import shutil

    nobody, holder, folders, uid = made(tmp_path, 'warn')
    shutil.copytree(str(folders['r-defs'] / 'category' / 'demo.person'), str(folders['r-team'] / 'category' / 'demo.person'))
    nobody.cx('repo', 'reindex', 'r-team', '-q')
    rc, a, said = holder.answer('repo', 'duplicates')
    cats = [d for d in a.get('duplicates') or [] if d.get('category') == 'category']
    assert len(cats) == 1, said[-800:]
    d = cats[0]
    assert (d['left_out_protected'], d['left_out_vouched'], d['left_out_list'], d['concerned']) == (True, None, 'code', False), d
    assert asked(holder, 'demo.person', 'load', 'p1,' + uid)['names'] == [REAL] and asked(nobody, 'demo.person', 'find')['rc'] == 0


def test_a_find_that_found_nothing_says_the_pair_that_it_left_out(tmp_path):
    # where the pair was all that a lookup of many would have met, the answer is "not found" - and it carries
    # pairs_not_answered too (the warning line is said once per process)
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    planted_in(nobody, folders, uid)

    a = asked(holder, 'demo.person', 'find', '--tags=planted')
    assert a['rc'] != 0 and 'not found' in a['error'] and a['paths'] == [], a
    assert [p['uid'] for p in a['pairs']] == [uid], a


@pytest.mark.parametrize('says', ['sealed-only', 'protected'])
def test_the_dot_inside_a_folder_left_out_of_a_folder_that_calls_itself_protected_and_names_no_uid_writes_nothing(tmp_path, says):
    # a folder that calls itself protected and whose line `artifact:` names NO UID (a hand, no index run yet) is
    # not locked for a call. The dot inside its folder left out names that artifact - not found, nothing written:
    # it is not a command for the other artifacts of the category
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    late = repo(tmp_path, 'r-late', LATE_UID)
    folders['r-late'] = late
    assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    copy = planted_in(nobody, folders, v_uid, alias = 'v1', where = 'r-late')
    person(late, 'w2', 'd6e7f8091a2b3c4d', OTHER, PLANTED_TEXT, 'plain')
    nobody.cx('repo', 'reindex', 'r-late', '-q')
    calls_itself_protected(nobody, late, 'r-late')
    cmr = late / '_cmr.yaml'
    text = cmr.read_text(encoding = 'utf-8').replace('r-late,' + LATE_UID, 'r-late,no-uid-at-all')
    if says == 'protected':                                           # (the block without the word sealed_only)
        assert '  sealed_only: yes\n' in text, text
        text = text.replace('  sealed_only: yes\n', '')
    A.write(cmr, text)
    before = {n: files_of(f) for n, f in folders.items()}

    assert asked(nobody, 'demo.person', 'find', 'r-late:')['rc'] == 0                 # (the premise: such a folder is not locked)
    rc, said = dot(nobody, copy, 'update', '--meta.seen=yes', '-q')
    assert rc != 0 and {n: files_of(f) for n, f in folders.items()} == before, said[-600:]


# ----------------------------------------------- the UID of the name, whatever `--index` says; a category without an index

@ORDERS
def test_no_artifact_is_made_with_the_uid_by_an_add_or_an_index_that_names_it(tmp_path, order):
    # `add --index` and the command `index` put a folder into the index under the name that the caller gives. Where
    # no folder of that name is there, or it holds no meta, or a meta that names no UID, the UID of the NAME is the
    # one that the artifact would get: asked like the UID of a plain `add`. (A folder whose meta names a UID of its
    # own is put into the index under THAT one: under a name with the UID of the protected artifact it is refused -
    # the name was wrong.)
    nobody, holder, folders, uid = made(tmp_path, 'warn', order)
    real = folders['r-team'] / 'demo.person' / 'p1'
    there = folders['r-open'] / 'demo.person'
    A.write(there / 'x-empty' / 'a-file.txt', 'a folder with no meta\n')
    A.write(there / 'x-no-uid' / '_cmeta.yaml', 'category: %s\nname: %s\n' % (CATEGORIES['demo.person'], PLANTED))
    person(folders['r-open'], 'x-own', 'c5d6e7f8091a2b3c', VISITOR, PLANTED_TEXT, 'plain')
    before = {n: files_of(f) for n, f in folders.items()}

    for who in (nobody, holder):
        for alias in ('x-none', 'x-empty', 'x-no-uid', 'x-own'):
            for words in (['add', '--index'], ['index']):
                for name in ('r-open:%s,%s' % (alias, uid), '%s,%s' % (alias, uid.upper())):
                    a = asked(who, 'demo.person', words[0], name, *(words[1:] + ['--meta.name=' + PLANTED, '-q']))
                    assert a['rc'] != 0 and {n: files_of(f) for n, f in folders.items()} == before, (alias, words, name, a)
                    if who is nobody or name.startswith('r-open:'):
                        assert 'creating an artifact refused' in a['error'] and uid in a['error'] and str(real) not in a['said'], (alias, words, name, a)
        # ... and a name that is the UID alone (the folder would be named by it)
        for words in (['add', '--index'], ['index']):
            a = asked(who, 'demo.person', words[0], 'r-open:' + uid, *(words[1:] + ['--meta.name=' + PLANTED, '-q']))
            assert a['rc'] != 0 and {n: files_of(f) for n, f in folders.items()} == before, (words, a)
            assert 'creating an artifact refused' in a['error'] and str(real) not in a['said'], (words, a)
    assert not (there / 'x-none').exists() and not (there / uid).exists()
    # the record of the index is the protected repository's own artifact, as it was: no pair, the holder reads it,
    # and what the holder writes for it is sealed
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [], said[-600:]
    for name in ('p1,' + uid, uid):
        a = asked(holder, 'demo.person', 'load', name)
        assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), (name, a)
    a = asked(holder, 'demo.person', 'update', 'p1,' + uid, '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] == 0 and in_clear(tmp_path) == [], (a, in_clear(tmp_path))
    # under a name with a UID that nothing carries, and by its own name, a folder is put into the index as always
    a = asked(nobody, 'demo.person', 'add', 'r-open:x-none,a3b4c5d6e7f8091a', '--index', '--meta.name=' + VISITOR, '-q')
    assert a['rc'] == 0 and (there / 'x-none').is_dir(), a
    a = asked(nobody, 'demo.person', 'index', 'r-open:x-empty,b4c5d6e7f8091a2b', '--meta.name=' + VISITOR, '-q')
    assert a['rc'] == 0, a
    a = asked(nobody, 'demo.person', 'index', 'r-open:x-own', '-q')
    assert a['rc'] == 0, a
    for u in ('a3b4c5d6e7f8091a', 'b4c5d6e7f8091a2b', 'c5d6e7f8091a2b3c'):
        assert asked(nobody, 'demo.person', 'load', u)['names'] == [VISITOR], u


def test_in_a_category_without_an_index_a_folder_made_with_the_uid_is_one_more_folder(tmp_path):
    # a category without an index keeps no record per UID that a folder could take, and the question is not asked
    # there: `add`, `copy` and `move` do make a folder with the UID of a note of the protected repository - one more
    # folder with that UID. A call without the key sees it alone; a holder's `load` by the UID alone is refused, a
    # `find` lists both, and a write by one name that meets both is refused
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    uids = {'n1': '92a3b4c5d6e7f809', 'n2': 'a3b4c5d6e7f8091b', 'n3': 'b4c5d6e7f8091b2c'}
    theirs = {'n1': 'n9', 'n2': 'n8', 'n3': 'n7'}
    for alias, n_uid in uids.items():
        rc, out = holder.cx('demo.note', 'add', 'r-team:%s,%s' % (alias, n_uid), '--meta.name=' + REAL, '-q')
        assert rc == 0, out[-600:]
    for alias in ('m1', 'm2'):
        assert nobody.cx('demo.note', 'add', 'r-open:' + alias, '--meta.name=' + VISITOR, '-q')[0] == 0
    by = {'n1': ['add', 'r-open:n9,' + uids['n1'], '--meta.name=' + PLANTED], 'n2': ['copy', 'r-open:m1', 'r-open:n8,' + uids['n2']],
          'n3': ['move', 'r-open:m2', 'r-open:n7,' + uids['n3']]}

    for alias, words in by.items():
        a = asked(nobody, 'demo.note', *(words + ['-q']))
        assert a['rc'] == 0 and (folders['r-open'] / 'demo.note' / theirs[alias]).is_dir(), (words, a)
    before = {n: files_of(f) for n, f in folders.items()}
    for alias, n_uid in uids.items():
        real, planted = folders['r-team'] / 'demo.note' / alias, folders['r-open'] / 'demo.note' / theirs[alias]
        a = asked(nobody, 'demo.note', 'load', n_uid)                 # (a call without the key sees that folder alone)
        assert a['rc'] == 0 and same(a['paths'], planted), (alias, a)
        a = asked(holder, 'demo.note', 'load', n_uid)
        assert a['rc'] != 0 and 'more than 1 artifact' in a['error'] and a['paths'] == [], (alias, a)
        a = asked(holder, 'demo.note', 'find', n_uid)
        assert a['rc'] == 0 and same(a['paths'], real, planted), (alias, a)
        a = asked(holder, 'demo.note', 'update', n_uid, '--meta.salary=' + PRIVATE, '-q')
        assert a['rc'] != 0 and 'updating an artifact refused' in a['error'] and str(real) in a['error'] and str(planted) in a['error'], (alias, a)
        assert {n: files_of(f) for n, f in folders.items()} == before and in_clear(tmp_path) == [], alias
    # the name with its repository in front names one of them
    a = asked(holder, 'demo.note', 'load', 'r-team:n1,' + uids['n1'])
    assert a['rc'] == 0 and same(a['paths'], folders['r-team'] / 'demo.note' / 'n1'), a
    their_files = files_of(folders['r-open'])
    a = asked(holder, 'demo.note', 'update', 'r-team:n1,' + uids['n1'], '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] == 0 and files_of(folders['r-open']) == their_files and in_clear(tmp_path) == [], (a, in_clear(tmp_path))
    # ... and a holder's `delete` by the UID alone removes both folders, as it removes whatever its name meets
    a = asked(holder, 'demo.note', 'delete', uids['n3'], '-f', '-q')
    left = [k for n in ('r-team', 'r-open') for k in files_of(folders[n]) if k.startswith(('demo.note/n3/', 'demo.note/n7/'))]
    assert a['rc'] == 0 and left == [] and in_clear(tmp_path) == [], (a, left)


# ------------------------------------------------------------- a pattern does not spell the name of a hidden folder

def test_a_pattern_that_only_the_name_of_a_hidden_folder_meets_is_told_nothing(tmp_path):
    # a lookup of many says the pairs that it would have met. A copy that the call may not see meets nothing: else
    # `find p1*`, `find p?` ... would spell the name of the hidden folder, letter by letter
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real, other = folders['r-team'] / 'demo.person' / 'p1', folders['r-team'] / 'demo.person' / 'p2'
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    planted = planted_in(nobody, folders, uid, alias = 'a-quiet-one')
    said_pair = lambda a: [(p['uid'], p['alias'], p['kept'], p['left_out']) for p in a['pairs']]

    # a call without the key, on the machine that keeps the pin: the pair counts, and the folder of the locked
    # repository (p1) is the hidden one
    for pattern in ('p1*', 'p?', 'p*', 'P1*', 'q*'):
        a = asked(nobody, 'demo.person', 'find', pattern)
        assert a['rc'] != 0 and 'not found' in a['error'] and a['pairs'] == [] and a['paths'] == [], (pattern, a)
        assert TWO_FOLDERS not in a['said'] and str(real) not in a['said'] and uid not in a['said'], (pattern, a)
    for pattern in ('a-quiet*', 'a-*', '*-one'):
        a = asked(nobody, 'demo.person', 'find', pattern)
        assert a['rc'] != 0 and said_pair(a) == [(uid, 'a-quiet-one', str(planted), '')] and a['paths'] == [], (pattern, a)
        assert str(real) not in a['said'], (pattern, a)
    a = asked(nobody, 'demo.person', 'find', '*')
    assert a['rc'] == 0 and same(a['paths'], visitor) and said_pair(a) == [(uid, 'a-quiet-one', str(planted), '')], a

    # the other way round: a holder whose call hides the repository of the planted folder
    asks = [['find', 'a-quiet*'], ['find', 'a-*'], ['find', '*-one'], ['find', 'p1*'], ['find', 'p?'], ['find', '*']]
    rc, out = holder.run(['-c', SCOPED, json.dumps(asks), 'r-open'])
    assert 'SCOPED ' in out, out[-800:]
    answers = json.loads(out[out.index('SCOPED ') + 7:].splitlines()[0])
    for words, a in list(zip(asks, answers))[:3]:
        assert a['rc'] != 0 and 'not found' in a['error'] and a['pairs'] == [] and a['paths'] == [], (words, a)
    assert answers[3]['rc'] != 0 and answers[3]['paths'] == [], answers[3]
    assert answers[4]['rc'] == 0 and same(answers[4]['paths'], other) and answers[5]['rc'] == 0 and same(answers[5]['paths'], other), answers[4:]
    for words, a in list(zip(asks, answers))[3:]:
        assert [(p['uid'], p['alias'], p['kept'], p['left_out']) for p in a['pairs']] == [(uid, 'p1', '', str(real))], (words, a)
    # the name and the folder of the hidden copy are said nowhere (a refusal says the caller's own pattern back)
    assert 'a-quiet-one' not in out and str(planted) not in out, out[-1200:]


# -------------------------------------------- a read that ends with an exception; the scope of the call after a read

def test_a_read_of_the_machines_memory_that_ends_with_an_exception_cannot_be_read(monkeypatch):
    # (function level: nothing of a home) what the machine remembers is there or it is not. A reading that ENDS
    # WITH AN EXCEPTION says neither, and is never "nothing remembered": the row of a repository then counts as
    # known ('unread'), nothing of the call was set aside, and the reading is over
    import types
    from cmeta import protected as P

    class Scope:
        repos_config_path = '/a/made-up/home/repos.json'

        def __init__(self):
            self.steps = []

        def suspend_scope(self):
            self.steps.append('aside')
            return 'saved'

        def pop_scope(self, saved):
            self.steps.append('back: ' + saved)

    def broken(cm, root = None):
        raise OSError('a made-up fault of the disk')

    row = {'uid': '1b2c3d4e5f607182', 'root': '/r/team', 'cmp': '/r/team/', 'registered': '1b2c3d4e5f607182', 'strange': False}
    monkeypatch.setattr(P, 'key_of', lambda row: None)
    cm = types.SimpleNamespace(repos = Scope())
    reader = lambda: P.memory_now(cm)

    monkeypatch.setattr(P, 'machine_memory', broken)
    monkeypatch.setattr(P._tls, 'memo', None, raising = False)
    assert P.memory_now(cm) is None
    assert cm.repos.steps == [] and P.remembering() is False                    # (the scope of the call is not touched)
    assert P.how_known(row, reader) == 'unread' and P.known(row, reader) is True
    # ... and a reading that answers says what it read
    monkeypatch.setattr(P._tls, 'memo', None, raising = False)
    monkeypatch.setattr(P, 'machine_memory', lambda cm, root = None: {})
    assert P.memory_now(cm) == {} and P.how_known(row, reader) == '' and P.known(row, reader) is False
    monkeypatch.setattr(P._tls, 'memo', None, raising = False)
    monkeypatch.setattr(P, 'machine_memory', lambda cm, root = None: {'1b2c3d4e5f607182': 'a-pin'})
    assert P.how_known(row, reader) == 'pin' and cm.repos.steps == []


BACK = """
import json, sys
from cmeta import CMeta
from cmeta import protected as pr

uid = sys.argv[1]
cm = CMeta()
out, fired = {}, []
real = pr.machine_memory


def state():
    r = cm.repos
    return [r.clearance, sorted(r.hidden_repos or ()), len(r._write_scopes), getattr(pr._tls, 'suspended', 0), pr.remembering()]


def hook(cm_, root = None):                  # (a hook by the name of an inner function: the story asserts that it FIRED)
    fired.append({'own object': cm_ is cm, 'scope': state()})
    return real(cm_, root)


pr.machine_memory = hook
pr.REFRESH = 3600.0                          # (what a thread read is kept: no clock decides the second lookup below)
pr.set_keys(pr.handed({}))                   # a call without a key, as CMeta.access begins one
pr.home_of(cm)
saved = cm.repos.push_scope(hide_repos = ['r-nothing-of-that-name'], clearance = 'general', write_repos = 'none')
try:
    out['before'] = state()
    r = cm.repos.find({'category_alias': 'demo.person', 'artifact_uid': uid})
    out['lookup'] = {'return': r.get('return'), 'two folders': 'is in two folders' in str(r.get('error') or '')}
    out['after'] = state()
    n = len(fired)
    cm.repos.find({'category_alias': 'demo.person'})
    out['read again at once'] = len(fired) - n
    out['after the second'] = state()
finally:
    cm.repos.pop_scope(saved)
out['at the end'] = state()
print('BACK ' + json.dumps({'out': out, 'fired': fired}))
"""


def test_the_scope_of_a_call_is_as_it_was_after_the_read_of_the_machines_memory(tmp_path):
    # a call with a scope (a hidden name, a clearance, a write scope) and no key looks up a pair: the machine's
    # memory is read for it with NOTHING of that scope set aside - it is the same before the lookup, inside the
    # read, and after. (The memory is read for a folder of which the home's list keeps no word: the pin is all
    # that the machine knows the repository by)
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    planted_in(nobody, folders, uid)
    assert no_word_of_the_folder(nobody) == 1
    rc, said = nobody.run(['-c', BACK, uid])
    assert 'BACK ' in said, said[-1500:]
    rec = json.loads(said[said.index('BACK ') + 5:].splitlines()[0])
    o, fired = rec['out'], rec['fired']

    # the read happened (the hook fired), through the lookup's own object, with the scope of the call as it is
    assert fired and all(f['own object'] is True and f['scope'] == o['before'][:4] + [True] for f in fired), fired
    assert o['lookup'] == {'return': 1, 'two folders': True}, o
    # the scope of the call: a clearance, the hidden name, one write scope - before, after, and after a second lookup
    assert o['before'][0] is not None and o['before'][1:] == [['r-nothing-of-that-name'], 1, 0, False], o
    assert o['after'] == o['before'] and o['after the second'] == o['before'], o
    assert o['read again at once'] == 0, o                                      # (kept for the thread)
    assert o['at the end'] == [None, [], 0, 0, False], o


def test_a_folder_of_which_the_homes_list_keeps_the_word_is_known_with_no_read_of_the_machines_memory(tmp_path):
    # the home's list of repositories keeps that this machine opened the protected repository in its folder: a
    # call without the key that looks up the pair is refused all the same, and the machine's memory is not read
    # for it - not at the lookup of the pair, not at a lookup of many after it. The scope of the call is as it was
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    planted_in(nobody, folders, uid)

    def looked():
        rc, said = nobody.run(['-c', BACK, uid])
        assert 'BACK ' in said, said[-1500:]
        rec = json.loads(said[said.index('BACK ') + 5:].splitlines()[0])
        return rec['out'], rec['fired']

    o, fired = looked()
    assert fired == [] and o['read again at once'] == 0, fired                  # (no read: the hook did not fire)
    assert o['lookup'] == {'return': 1, 'two folders': True}, o
    assert o['before'][0] is not None and o['before'][1:] == [['r-nothing-of-that-name'], 1, 0, False], o
    assert o['after'] == o['before'] and o['after the second'] == o['before'] and o['at the end'] == [None, [], 0, 0, False], o
    # ... with the machine's memory emptied too: the word of the home's list is enough
    kept = list((tmp_path / 'home').rglob('protection-pins/data.json'))
    assert len(kept) == 1, kept
    text = kept[0].read_text(encoding = 'utf-8')
    kept[0].write_text('{}', encoding = 'utf-8')
    o, fired = looked()
    assert fired == [] and o['lookup'] == {'return': 1, 'two folders': True}, (o, fired)
    # ... and where the folder no longer says what the home's list keeps of it (its block taken out by a hand
    # without a key: it stays locked): no read either, and the pair counts
    cmr = folders['r-team'] / '_cmr.yaml'
    said_so = cmr.read_bytes()
    A.block_out_by_hand(folders['r-team'])
    o, fired = looked()
    assert fired == [] and o['lookup'] == {'return': 1, 'two folders': True}, (o, fired)
    cmr.write_bytes(said_so)
    # the same lookups in a home that keeps no word of the folder: the memory is read (the hook is one that fires),
    # and says what the machine knows - nothing, and the planted folder answers; its pin, and the pair counts
    assert no_word_of_the_folder(nobody) == 1
    o, fired = looked()
    assert fired and o['lookup'] == {'return': 0, 'two folders': False}, (o, fired)
    kept[0].write_text(text, encoding = 'utf-8')
    o, fired = looked()
    assert fired and o['lookup'] == {'return': 1, 'two folders': True}, (o, fired)


# ---------------------------------------------------------------- the copy in the index goes: the folder left out

@pytest.mark.parametrize('how', ['a move to another UID', 'a delete'])
def test_the_copy_in_the_index_goes_and_the_protected_artifact_takes_the_record(tmp_path, how):
    # the index keeps the planted folder, the protected artifact is the folder left out: the pair counts. A call
    # WITHOUT the key names the repository of its copy (it means that copy) and gives it another UID, or deletes
    # it: the folder left out takes the record of the UID - the artifact answers again, and its UID is not free
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid, alias = 'a-quiet-one')
    assert refused_for_both(asked(holder, 'demo.person', 'load', uid), uid, real, planted)
    # (the copy in the index written again under ITS UID - an update of it, the category's reindex of it - changes
    # nothing of the pair: the folder left out is not forgotten)
    for words in (['update', 'r-open:a-quiet-one,' + uid, '--meta.seen=yes'], ['reindex', 'r-open:a-quiet-one']):
        a = asked(nobody, 'demo.person', *(words + ['-q']))
        assert a['rc'] == 0, (words, a)
        assert refused_for_both(asked(holder, 'demo.person', 'load', uid), uid, real, planted), words
    new = 'f8091a2b3c4d5e6f'
    words = ['move', 'r-open:a-quiet-one,' + uid, 'r-open:a-quiet-one,' + new] if how.startswith('a move') else ['delete', 'r-open:a-quiet-one,' + uid, '-f']
    a = asked(nobody, 'demo.person', *(words + ['-q']))
    assert a['rc'] == 0, a

    # the protected repository's own artifact answers again, by its UID and by its alias; no pair is left
    for name in (uid, 'p1', 'p1,' + uid):
        a = asked(holder, 'demo.person', 'load', name)
        assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), (name, a)
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [], said[-600:]
    # ... and its UID is not free: no artifact is made with it
    before = {n: files_of(f) for n, f in folders.items()}
    for who in (nobody, holder):
        a = asked(who, 'demo.person', 'add', 'r-open:x8,' + uid, '--meta.name=' + PLANTED, '-q')
        assert a['rc'] != 0 and 'creating an artifact refused' in a['error'] and {n: files_of(f) for n, f in folders.items()} == before, a
    # what the holder writes for the artifact is sealed; a folder that was moved answers under its new UID
    a = asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] == 0 and in_clear(tmp_path) == [], a
    if how.startswith('a move'):
        a = asked(nobody, 'demo.person', 'load', new)
        assert a['rc'] == 0 and a['names'] == [PLANTED], a


@pytest.mark.parametrize('home', ['a home with no protected repository', 'a home with one'])
def test_two_plain_folders_and_a_move_of_the_copy_in_the_index_are_as_they_always_were(tmp_path, home):
    # two PLAIN folders with one UID, and the copy in the index is given another UID: as before this work, the
    # record of the old UID goes, and the folder left out comes in at the next index run of its repository. (It
    # takes the record at once only where a folder left out lies in a protected repository: the story above.)
    if home == 'a home with one':
        nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
        first, late = folders['r-open'], repo(tmp_path, 'r-late', LATE_UID)
        assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    else:
        nobody, holder = homes(tmp_path, 'warn')
        defs = repo(tmp_path, 'r-defs', '0a1b2c3d4e5f6071')
        first, late = repo(tmp_path, 'r-open', OPEN_UID), repo(tmp_path, 'r-late', LATE_UID)
        A.write(defs / 'category' / 'demo.person' / '_cmeta.yaml',
                "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (CATEGORIES['demo.person'], A.CATEGORY_CATEGORY))
        A.write(defs / 'category' / 'demo.person' / 'api' / 'v1.py', A.CATEGORY_CODE)
        for folder in (defs, first, late):
            assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
        assert nobody.cx('--reindex', '-q')[0] == 0
        assert nobody.cx('demo.person', 'add', 'r-open:v1', '--meta.name=' + VISITOR, '--tags=plain', '-q')[0] == 0
    v_uid = uid_of(first / 'demo.person' / 'v1')
    copy = planted_in(nobody, {'r-late': late}, v_uid, alias = 'v1', where = 'r-late')

    new = 'f8091a2b3c4d5e6f'
    a = asked(nobody, 'demo.person', 'move', 'r-open:v1,' + v_uid, 'r-open:v1,' + new, '-q')
    assert a['rc'] == 0, a
    a = asked(nobody, 'demo.person', 'load', new)
    assert a['rc'] == 0 and a['names'] == [VISITOR], a
    a = asked(nobody, 'demo.person', 'load', v_uid)
    assert a['rc'] != 0 and 'not found' in a['error'] and a['names'] == [], a
    # an artifact with that UID is made as it always was (nothing here asks a protected repository)
    a = asked(nobody, 'demo.person', 'add', 'r-open:somebody,' + v_uid, '--meta.name=' + OTHER, '-q')
    assert a['rc'] == 0, a
    a = asked(nobody, 'demo.person', 'load', v_uid)
    assert a['rc'] == 0 and a['names'] == [OTHER], a
    assert copy.is_dir()


LEFT_ALONE = """
import sys
from cmeta import CMeta, utils
cm = CMeta()
r = cm.repos.find_in_index('demo.person', None, None, None, only_uids = True, scope = False)
index_file = r['index_file']
data = utils.files.safe_read_file(index_file)['data']
record = data[cm.repos.KEY_INDEX_UIDS].pop(sys.argv[1])
alias = str(record['cmeta_ref_parts'].get('artifact_alias') or '').lower()
uids = data[cm.repos.KEY_INDEX_LOWERCASE_ALIASES].get(alias, [])
if sys.argv[1] in uids:
    uids.remove(sys.argv[1])
    if not uids:
        del data[cm.repos.KEY_INDEX_LOWERCASE_ALIASES][alias]
r = utils.files.safe_write_file(index_file, data, atomic = True, sort_keys = False)
print('ALONE %s %d' % (r.get('return'), len((data.get(cm.repos.KEY_INDEX_LEFT_OUT) or {}).get(sys.argv[1]) or [])))
"""


def test_the_uid_of_a_folder_left_out_is_not_free_where_the_index_keeps_no_record_under_it(tmp_path):
    # an index that keeps NO record under the UID while the protected repository's own artifact is a folder left
    # out under it (an engine of before wrote it so, where the copy that the index kept was given another UID):
    # the question about a UID reads the folders left out there too - no artifact is made with the UID
    import shutil
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid, alias = 'a-quiet-one')
    rc, said = nobody.run(['-c', LEFT_ALONE, uid])
    assert 'ALONE 0 1' in said, said[-800:]
    shutil.rmtree(planted)                                           # (the copy that the index kept is gone)
    a = asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [], a                      # (the premise: nothing answers under the UID)

    before = {n: files_of(f) for n, f in folders.items()}
    for who in (nobody, holder):
        for words in (['add', 'r-open:x9,' + uid, '--meta.name=' + PLANTED], ['add', 'r-open:x9,' + uid, '--index', '--meta.name=' + PLANTED],
                      ['add', 'r-open:x9,' + uid, '--virtual', '--meta.name=' + PLANTED], ['index', 'r-open:x9,' + uid],
                      ['copy', 'r-open:v1', 'r-open:y9,' + uid], ['move', 'r-open:v1', 'r-open:y9,' + uid]):
            a = asked(who, 'demo.person', *(words + ['-q']))
            assert a['rc'] != 0 and 'refused' in a['error'] and uid in a['error'], (words, a)
            assert str(real) not in a['said'] and {n: files_of(f) for n, f in folders.items()} == before, (words, a)
    # an artifact with a UID that nothing carries is made as always
    a = asked(nobody, 'demo.person', 'add', 'r-open:somebody,a3b4c5d6e7f8091a', '--meta.name=' + VISITOR, '-q')
    assert a['rc'] == 0, a
    # the index run of the protected repository puts its artifact back under the UID
    rc, out = holder.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0, out[-600:]
    a = asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), a


# ------------------------------------------------------------------------ all of it is asked of the index

@ORDERS
def test_a_folder_that_came_into_the_protected_repository_with_no_index_run_is_known_after_one(tmp_path, order):
    # the limit, as the page says it: the pair and the refusal of a UID know what the INDEX knows. The folder of
    # an artifact that came into a protected repository outside cMeta (a sync, a pull by hand, a restore) is known
    # after an index run of that repository - and not before
    import shutil
    nobody, holder, folders, uid = made(tmp_path, 'warn', order, strict = False)
    u3 = 'd6e7f8091a2b3c4d'
    real3, x3 = folders['r-team'] / 'demo.person' / 'p3', folders['r-open'] / 'demo.person' / 'x3'
    a = asked(holder, 'demo.person', 'add', 'r-team:p3,' + u3, '--meta.name=' + REAL, '--tags=real', '-q')
    assert a['rc'] == 0 and real3.is_dir(), a
    shutil.copytree(real3, tmp_path / 'aside-p3')
    a = asked(holder, 'demo.person', 'delete', 'r-team:p3,' + u3, '-f', '-q')
    assert a['rc'] == 0 and not real3.exists(), a
    shutil.copytree(tmp_path / 'aside-p3', real3)                    # (what a sync brings: the folder, and no index run)
    in_x3 = lambda: [k for k in in_clear(tmp_path) if k.endswith('r-open/demo.person/x3/_cmeta.json')]

    # before the index run the home does not know the artifact ...
    a = asked(holder, 'demo.person', 'load', u3)
    assert a['rc'] != 0 and a['names'] == [], a
    # ... a folder elsewhere with its UID is made, answers for it, and takes what a holder writes - in clear
    a = asked(nobody, 'demo.person', 'add', 'r-open:x3,' + u3, '--meta.name=' + PLANTED, '-q')
    assert a['rc'] == 0 and x3.is_dir(), a
    a = asked(holder, 'demo.person', 'load', u3)
    assert a['rc'] == 0 and a['names'] == [PLANTED] and same(a['paths'], x3), a
    a = asked(holder, 'demo.person', 'update', u3, '--meta.salary=' + PRIVATE, '-q')
    assert a['rc'] == 0 and len(in_x3()) == 1, a

    # the index run of the protected repository: the home knows the artifact from then on
    rc, out = holder.cx('repo', 'reindex', 'r-team', '-q')
    assert rc == 0 and 'left out' in out, out[-600:]
    a = asked(holder, 'demo.person', 'load', u3)
    if order[0] == 'r-open':
        # (the plain repository comes first: its folder stays in the index, the artifact is the folder left out)
        assert refused_for_both(a, u3, real3, x3), a
        a = asked(holder, 'demo.person', 'update', u3, '--meta.pay=SECOND-NUMBER', '-q')
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'], a
    else:
        # (the protected repository comes first: the index keeps its own artifact, and a holder's write is sealed)
        assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real3), a
        a = asked(holder, 'demo.person', 'update', u3, '--meta.pay=SECOND-NUMBER', '-q')
        assert a['rc'] == 0, a
    assert in_clear(tmp_path, 'SECOND-NUMBER') == []
    # what was written in clear before stays where it is
    assert len(in_x3()) == 1


# --------------------------------------------------- a category's reindex and a folder that the call may not see

def test_the_reindex_of_a_category_does_not_say_a_folder_that_the_call_may_not_see(tmp_path):
    # the index keeps the protected repository's own artifact (plugged first). A call WITHOUT the key asks the
    # category to `reindex` a folder of the plain repository that carries the UID: refused, as before - and the
    # refusal does not say where the artifact of the locked repository lies
    nobody, holder, folders, uid = made(tmp_path, 'warn', ('r-team', 'r-open'))
    real = folders['r-team'] / 'demo.person' / 'p1'
    planted = planted_in(nobody, folders, uid, alias = 'a-quiet-one')
    before = {n: files_of(f) for n, f in folders.items()}
    told = lambda text: str(real) in text or str(real).replace('\\', '\\\\') in text

    for words in (['reindex', 'r-open:a-quiet-one'], ['reindex', 'a-quiet*'], ['reindex'], ['reindex', 'r-open:', '--ignore_errors']):
        rc, a, said = nobody.answer('demo.person', *(words + ['-q']))
        assert not told(said) and not told(str(a.get('error') or '')), (words, said[-800:])
    rc, a, said = nobody.answer('demo.person', 'reindex', 'r-open:a-quiet-one', '-q')
    assert rc != 0 and 'is indexed at a folder that this call may not see, which still exists' in str(a.get('error')), said[-800:]
    assert str(planted) in str(a.get('error')), said[-800:]                    # (its own folder: said, as before)
    # a holder may see the folder of the artifact, and is told it as before
    rc, a, said = holder.answer('demo.person', 'reindex', 'r-open:a-quiet-one', '-q')
    assert rc != 0 and ('is indexed at "%s", which still exists' % real) in str(a.get('error')), said[-800:]
    # ... the same with no hand in any folder: a folder whose meta names the UID, made by a command
    a = asked(nobody, 'demo.person', 'add', 'r-open:x-cmd', '--meta.artifact=' + uid, '--meta.name=' + PLANTED, '-q')
    assert a['rc'] == 0 and not told(a['said']), a
    rc, a, said = nobody.answer('demo.person', 'reindex', 'r-open:x-cmd', '-q')
    assert rc != 0 and 'a folder that this call may not see' in str(a.get('error')) and not told(said), said[-800:]
    # nothing of the protected repository changed, and the holder reads the artifact
    assert files_of(folders['r-team']) == before['r-team']
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), a


# ----------------------------------------------------------- a copy that its own label hides, and a pattern

@pytest.mark.parametrize('labelled', ['the planted folder', 'the protected artifact'])
def test_a_pattern_that_only_the_name_of_a_copy_hidden_by_its_own_label_meets_is_told_nothing(tmp_path, labelled):
    # the other kind of "hidden": not the repository of a copy, but the copy's own label under a clearance. A
    # holder whose call has a clearance below the label of ONE copy: a pattern that only the name of that copy
    # meets is told nothing; a pattern that the other copy meets is told the pair, without the hidden folder
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    real = folders['r-team'] / 'demo.person' / 'p1'
    if labelled == 'the protected artifact':
        a = asked(holder, 'demo.person', 'update', 'r-team:p1,' + uid, '--meta.sensitivity=confidential', '-q')
        assert a['rc'] == 0 and b'confidential' not in (real / '_cmeta.json').read_bytes(), a      # (the label is in the sealed meta)
    planted = folders['r-open'] / 'demo.person' / 'a-quiet-one'
    A.write(planted / '_cmeta.yaml', 'artifact: a-quiet-one,%s\ncategory: %s\ntags:\n- planted\nname: %s\n%s' %
            (uid, CATEGORIES['demo.person'], PLANTED, 'sensitivity: confidential\n' if labelled == 'the planted folder' else ''))
    rc, out = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert 'left out' in out, out[-600:]

    hidden, seen = (planted, real) if labelled == 'the planted folder' else (real, planted)
    of_hidden, of_seen = (['a-quiet*', 'a-*', '*-one'], ['p1*', '*']) if labelled == 'the planted folder' else (['p1*', '?1'], ['a-quiet*', '*'])
    asks = [['find', p] for p in of_hidden + of_seen]
    rc, said = holder.run(['-c', CLEARED, json.dumps(asks), 'general'])
    assert 'CLEARED ' in said, said[-1200:]
    answers = json.loads(said[said.index('CLEARED ') + 8:].splitlines()[0])
    flat = lambda x: json.dumps(x).replace('\\\\', '\\')
    n = len(of_hidden)

    # (the premise: the pair counts for this call, and is said where the pattern meets the copy that it may see)
    for a in answers[n:]:
        assert [p['uid'] for p in a['pairs']] == [uid] and str(seen) in flat(a['pairs']), a
        assert a['pairs'][0]['alias'] == seen.name and str(hidden) not in flat(a), a
    # a pattern that only the name of the hidden copy meets: no pair, and nothing of that copy
    for a in answers[:n]:
        assert a['pairs'] == [] and str(hidden) not in flat(a) and str(seen) not in flat(a), a
    assert str(hidden) not in said and str(hidden) not in flat(said), said[-1200:]


# ------------------------------------------------------ a program's request that names the artifact as a dictionary

REQUESTS = """
import json, sys
from cmeta import CMeta
cm = CMeta()
out = []
for req in json.loads(sys.argv[1]):
    r = cm.access(dict(req, category = 'demo.person', con = False))
    out.append({'rc': r.get('return'), 'error': str(r.get('error') or '')})
print('REQUESTS ' + json.dumps(out))
"""


@ORDERS
def test_no_artifact_is_made_with_the_uid_by_a_request_that_names_it_in_a_dictionary(tmp_path, order):
    # a command line puts a UID into small letters; a PROGRAM may hand the name as a dictionary, as it is - the
    # UID in capitals, or with a blank around it. It is the same UID: refused, and nothing is made
    nobody, holder, folders, uid = made(tmp_path, 'warn', order)
    real = folders['r-team'] / 'demo.person' / 'p1'
    before = {n: files_of(f) for n, f in folders.items()}
    requests = [{'command': 'create', 'arg1': {'artifact_alias': 'x-d1', 'artifact_uid': how, 'artifact_repo_alias': 'r-open'}, 'meta': {'name': PLANTED}}
                for how in (uid.upper(), uid, ' %s ' % uid)]
    requests += [{'command': 'create', 'arg1': {'artifact_alias': 'x-d2', 'artifact_uid': uid.upper(), 'artifact_repo_alias': 'r-open'}, 'index': True, 'meta': {'name': PLANTED}},
                 {'command': 'create', 'arg1': {'artifact_alias': 'x-d3', 'artifact_uid': uid.upper(), 'artifact_repo_alias': 'r-open'}, 'virtual': True, 'meta': {'name': PLANTED}},
                 {'command': 'copy', 'arg1': 'r-open:v1', 'arg2': {'repo_alias': 'r-open', 'alias': 'x-d6', 'uid': uid.upper()}},
                 {'command': 'move', 'arg1': 'r-open:v1', 'arg2': {'repo_alias': 'r-open', 'alias': 'x-d7', 'uid': uid.upper()}}]

    for who in (nobody, holder):
        rc, said = who.run(['-c', REQUESTS, json.dumps(requests)])
        assert 'REQUESTS ' in said, said[-1200:]
        answers = json.loads(said[said.index('REQUESTS ') + 9:].splitlines()[0])
        for q, a in zip(requests, answers):
            assert a['rc'] not in (0, None) and str(real) not in a['error'], (q, a)
        assert {n: files_of(f) for n, f in folders.items()} == before, said[-1200:]
    # the record of the index is the protected repository's own artifact, as it was
    rc, a, said = holder.answer('repo', 'duplicates')
    assert a.get('duplicates') == [], said[-600:]
    a = asked(holder, 'demo.person', 'load', 'p1,' + uid)
    assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), a


# ------------------------------------- what the machine remembers, read for a lookup: nothing of the call is set aside

POOL = """
import json, sys, threading, time
from cmeta import CMeta
from cmeta import protected as pr

uid, kind, rounds, workers = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
cm = CMeta()                                  # ONE engine object, ONE call - and worker threads of that call
scope = {'clearance': 'public'} if kind == 'a clearance' else {'hide_repos': ['r-open']}
inside, most, fired, seen, faults, alone = [0], [0], [], [], [], []
count, both_in = threading.Lock(), threading.Barrier(2, timeout = 20)
real = pr.machine_memory


def state():
    r = cm.repos
    return [r.clearance, sorted(r.hidden_repos or ()), len(r._write_scopes)]


def found():
    r = cm.repos.find({'category_alias': 'demo.person'})
    return sorted(str((a.get('cmeta') or {}).get('name')) for a in (r.get('artifacts') or []))


def hook(cm_, root = None):                   # (a hook by the name of an inner function: the story asserts that it FIRED)
    me = threading.current_thread().name
    with count:
        inside[0] += 1
        most[0] = max(most[0], inside[0])
        fired.append(me)
        seen.append(state())
    try:
        if me.startswith('slow-'):
            try:
                both_in.wait()                # (each of the two waits inside its read until the other is inside its own)
            except threading.BrokenBarrierError:
                alone.append(me)
        return real(cm_, root)
    finally:
        with count:
            inside[0] -= 1


def lookups(names):
    go = threading.Barrier(len(names), timeout = 30)

    def work():
        try:
            go.wait()
            cm.repos.find({'category_alias': 'demo.person', 'artifact_uid': uid})
        except Exception as e:
            faults.append('%s: %s' % (type(e).__name__, str(e)[:120]))

    ts = [threading.Thread(target = pr.carry(work), name = n) for n in names]
    for t in ts: t.start()
    for t in ts: t.join(120)


pr.machine_memory = hook
pr.set_keys(pr.handed({}))                    # a call without a key, as CMeta.access begins one
pr.home_of(cm)
out = {}

# two workers of the call, started together: each is inside its read while the other is inside its own
saved = cm.repos.push_scope(**scope)
out['scope before'] = state()
out['the call finds, before'] = found()
n0 = len(fired)
lookups(['slow-1', 'slow-2'])
out['fired in'] = sorted(set(fired[n0:]))
out['alone in its read'] = sorted(alone)
out['most reads at one time'] = most[0]
out['scope after both'] = state()
out['the call finds, after'] = found()
cm.repos.pop_scope(saved)
out['scope after the call'] = state()

# a pool of workers with nothing made slow: some rounds, the scope of the call set anew for each
lost = 0
for i in range(rounds):
    saved = cm.repos.push_scope(**scope)
    before = state()
    lookups(['w%d-%d' % (i, j) for j in range(workers)])
    lost += int(state() != before)
    cm.repos.pop_scope(saved)
out['rounds after which the scope was not as before'] = lost
out['reads'] = len(fired)
out['the scope inside the reads'] = [list(x) for x in sorted(set(tuple(tuple(y) if isinstance(y, list) else y for y in s) for s in seen), key = str)]
out['faults'] = faults[:5]
out['scope at the end'] = state()
print('POOL ' + json.dumps(out))
"""


@pytest.mark.parametrize('kind', ['a clearance', 'hidden repositories'])
def test_the_threads_of_one_call_read_the_machines_memory_and_the_scope_of_the_call_stays(tmp_path, kind):
    # what a thread read of the machine's memory is kept per THREAD, and `carry` sets the keys of its thread: each
    # worker of a pool reads for itself, at its first lookup of a pair. The scope of the call lives on the engine
    # object that the workers share - and the read sets nothing of it aside: inside every read, and when the
    # workers are done, it is the scope that the call was given, and no lookup of a worker ends with a fault.
    # (The memory is read for a folder of which the home's list keeps no word: the pin is all that the machine
    # knows the repository by)
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    planted_in(nobody, folders, uid)
    if kind == 'a clearance':
        cmr = folders['r-open'] / '_cmr.yaml'
        A.write(cmr, cmr.read_text(encoding = 'utf-8') + 'sensitivity: confidential\n')         # (the plain repository is labelled)
    assert no_word_of_the_folder(nobody) == 1
    rounds, workers = 10, 6
    rc, said = nobody.run(['-c', POOL, uid, kind, str(rounds), str(workers)])
    assert 'POOL ' in said, said[-1500:]
    o = json.loads(said[said.index('POOL ') + 5:].splitlines()[0])

    # each worker made a read of its own (the hook fired in both), the one inside the other's, and the call has
    # the scope that hides `r-open`
    assert o['fired in'] == ['slow-1', 'slow-2'] and o['alone in its read'] == [] and o['most reads at one time'] == 2, o
    assert o['the call finds, before'] == [] and o['scope before'] != [None, [], 0], o
    # the scope is as it was when both are done, and the call finds nothing of what it hides
    assert o['scope after both'] == o['scope before'] and o['the call finds, after'] == [] and o['scope after the call'] == [None, [], 0], o
    # a pool with nothing made slow: every worker read, after no round the scope of the call was another, inside
    # every read of the story it was the scope of the call, and no lookup ended with a fault
    assert o['reads'] >= 2 + rounds * workers and o['rounds after which the scope was not as before'] == 0, o
    assert o['the scope inside the reads'] == [o['scope before']] and o['faults'] == [] and o['scope at the end'] == [None, [], 0], o


STATES = """
import json
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)


def kind(x):
    return 'cannot be read' if x is None else 'no dictionary' if not isinstance(x, dict) else 'nothing' if x == {} else '%d line(s)' % len(x)


# the keys of the thread while a lookup reads what the machine remembers (memory_now: the index, the data file):
# the thread's own, not set aside (the hook on the read of a file says that it fired: one entry per file read)
mine = pr.handed({'0123456789abcdef': 'A' * 43})      # (no key of anything: 43 letters in the form of one)
before = pr.set_keys(mine)
from cmeta.utils import files as _files
seen, real = [], _files.safe_read_file


def spy(*args, **kwargs):
    seen.append(pr.keys() is mine)
    return real(*args, **kwargs)


_files.safe_read_file = spy
try:
    pr.memory_now(cm)
finally:
    _files.safe_read_file = real
    pr.set_keys(before)

print('STATES ' + json.dumps([kind(pr._memory_read(cm)), kind(pr._memory_of_a_lookup(cm)), pr._memory_read(cm) == pr._memory_of_a_lookup(cm), seen]))
"""


def test_the_read_for_a_lookup_answers_what_the_read_through_the_config_category_answers(tmp_path):
    # a command reads what the machine remembers through the config category; a lookup reads the data file of the
    # same artifact with no call into a category. In every state of that artifact the two answer the same
    import shutil
    nobody, holder, folders, uid = made(tmp_path, 'warn', strict = False)
    kept = list((tmp_path / 'home').rglob('protection-pins/data.json'))
    assert len(kept) == 1, kept
    data, own = kept[0], kept[0].parent
    text = data.read_text(encoding = 'utf-8')
    got = {}

    def read(state):
        rc, said = nobody.run(['-c', STATES])
        assert 'STATES ' in said, said[-800:]
        got[state] = json.loads(said[said.index('STATES ') + 7:].splitlines()[0])

    def link(target, at):
        try:
            os.symlink(str(target), str(at), target_is_directory = target.is_dir())
        except (OSError, NotImplementedError):
            try:
                import _winapi
                _winapi.CreateJunction(str(target), str(at))
            except Exception:
                return False
        return True

    read('a dictionary')
    for state, content in (('null', 'null'), ('not json', 'not json {'), ('a list', '[1, 2]'), ('an empty dictionary', '{}')):
        data.write_text(content, encoding = 'utf-8')
        read(state)
    data.unlink()
    read('no data file')
    data.mkdir()
    read('a folder at the name of the data file')
    data.rmdir()
    data.write_text(text, encoding = 'utf-8')
    # (the home's own repository has no wall: what a link there leads to is read, by both)
    aside = tmp_path / 'pins-aside'
    shutil.copytree(own, aside)
    (aside / 'data.json').write_text(json.dumps({'a-made-up-line': 'x', 'another': 'y', 'a-third': 'z'}), encoding = 'utf-8')
    shutil.rmtree(own)
    linked = link(aside, own)
    if linked:
        read('the folder of the artifact is a link')
        os.unlink(str(own)) if os.path.islink(str(own)) else os.rmdir(str(own))
    read('the folder of the artifact is gone (the index still names it)')
    assert nobody.cx('--reindex', '-q')[0] == 0
    read('no artifact')

    assert all(x[2] is True for x in got.values()), got
    # ... and the keys of the thread were its own at every file that the read for a lookup read - the index, the
    # data file - in every state (the read sets nothing aside: not the scope, not the keys; the hook fired in each)
    assert all(x[3] and all(v is True for v in x[3]) for x in got.values()), got
    expected = {'a dictionary': '1 line(s)', 'null': 'cannot be read', 'not json': 'cannot be read', 'a list': 'cannot be read', 'an empty dictionary': 'nothing',
                'no data file': 'nothing', 'a folder at the name of the data file': 'nothing', 'the folder of the artifact is gone (the index still names it)': 'nothing',
                'no artifact': 'nothing'}
    if linked:
        expected['the folder of the artifact is a link'] = '3 line(s)'
    assert {k: v[1] for k, v in got.items()} == expected, got


def test_a_config_of_the_pins_name_in_another_repository_is_not_what_the_machine_remembers(tmp_path):
    # the machine's memory is the config of that name in the HOME'S OWN repository. Somebody who writes another
    # repository and holds no key makes it call itself protected, and brings a config of the pins' name that says
    # a pin under the UID of that folder: no lookup reads it - the folder still only calls itself protected
    import shutil
    nobody, holder, folders, uid = made(tmp_path, 'warn')
    visitor = folders['r-open'] / 'demo.person' / 'v1'
    v_uid = uid_of(visitor)
    late = repo(tmp_path, 'r-late', LATE_UID)                         # (plugged last; its writer holds no key)
    folders['r-late'] = late
    assert nobody.cx('repo', 'plug', str(late), '-q')[0] == 0
    planted_in(nobody, folders, v_uid, alias = 'v1', where = 'r-late')
    own = list((tmp_path / 'home').rglob('protection-pins/data.json'))
    assert len(own) == 1, own
    theirs = late / 'config' / 'protection-pins'
    shutil.copytree(own[0].parent, theirs)
    meta = json.loads((theirs / '_cmeta.json').read_text(encoding = 'utf-8'))
    meta['artifact'] = 'protection-pins,7e6d5c4b3a291807'
    (theirs / '_cmeta.json').write_text(json.dumps(meta), encoding = 'utf-8')
    (theirs / 'data.json').write_text(json.dumps({LATE_UID: 'a-made-up-pin'}), encoding = 'utf-8')
    assert nobody.cx('repo', 'reindex', 'r-late', '-q')[0] == 0
    rc, a, said = nobody.answer('config', 'find', 'protection-pins')
    assert len(a.get('artifacts') or []) == 2, said[-600:]            # (the premise: the index holds two configs of that name)
    calls_itself_protected(nobody, late, 'r-late')

    for who in (holder, nobody):
        a = asked(who, 'demo.person', 'load', 'v1,' + v_uid)
        assert a['rc'] == 0 and a['names'] == [VISITOR] and same(a['paths'], visitor), a
        a = asked(who, 'demo.person', 'find', 'v*')
        assert a['rc'] == 0 and a['names'] == [VISITOR] and a['pairs'] == [], a
    d, said = pair_of(holder, v_uid)
    assert (d['left_out_protected'], d['left_out_known'], d['concerned']) == (True, '', False), d
    assert 'only its folder says so' in said, said[-900:]


def test_the_read_for_a_lookup_guesses_nothing_where_the_home_has_no_repository_of_its_own_or_the_index_is_odd():
    # (function level: nothing of a home) the machine's memory is in the home's own repository: where the index of
    # the repositories does not hold that one (a home that is being set up), what the machine remembers is not
    # guessed - and a config of the pins' name is asked of no other repository
    import types
    from cmeta import protected as P

    asked_of, answer = [], [{'return': 16, 'error': 'not found'}]

    def find_in_index(*args, **kwargs):
        asked_of.append((args[:4], kwargs.get('repos'), kwargs.get('scope')))
        return answer[0]

    # (the stand-in of Repos.in_own_repo: the record names the repository and lies in its folder)
    in_own = lambda record, own = None: (record.get('cmeta_ref_parts') or {}).get('repo_uid') == own['uid'] and \
                                        str(record.get('path') or '').startswith(own['path'] + '/')

    for own in (None, {}, {'alias': 'local', 'uid': '', 'path': '/a/made-up/home/local'}):
        cm = types.SimpleNamespace(repos = types.SimpleNamespace(own_repo = lambda own = own: own, find_in_index = find_in_index, in_own_repo = in_own,
                                                                 KEY_INDEX_UIDS = 'uids'))
        assert P._memory_of_a_lookup(cm) is None, own
    assert asked_of == []
    # ... with one: the record of the pins' name is asked of that repository alone, whatever the scope of the call
    cm = types.SimpleNamespace(repos = types.SimpleNamespace(own_repo = lambda: {'alias': 'local', 'uid': '0123456789abcdef', 'path': '/a/made-up/home/local'},
                                                             find_in_index = find_in_index, in_own_repo = in_own, KEY_INDEX_UIDS = 'uids'))
    assert P._memory_of_a_lookup(cm) == {}                           # (none yet: nothing remembered)
    assert asked_of == [(('config', None, P.PINS, None), ['0123456789abcdef'], False)]
    answer[0] = {'return': 0, 'artifact_uids': [], 'index': {}}
    assert P._memory_of_a_lookup(cm) == {}
    # an index that cannot be read, that has two records of that name there, a record with no folder, or a record
    # that names the repository and lies ELSEWHERE (the home's own repository is known by its folder): not guessed
    mine = {'repo_uid': '0123456789abcdef'}
    here = '/a/made-up/home/local/config/'
    for odd in ({'return': 1, 'error': 'a made-up fault of the index'},
                {'return': 0, 'artifact_uids': ['1111111111111111', '2222222222222222'],
                 'index': {'uids': {'1111111111111111': {'path': here + 'a', 'cmeta_ref_parts': mine}, '2222222222222222': {'path': here + 'b', 'cmeta_ref_parts': mine}}}},
                {'return': 0, 'artifact_uids': ['1111111111111111'], 'index': {'uids': {'1111111111111111': {'cmeta_ref_parts': mine}}}},
                {'return': 0, 'artifact_uids': ['1111111111111111'], 'index': {'uids': {'1111111111111111': {'path': '/somewhere/else/config/a', 'cmeta_ref_parts': mine}}}}):
        answer[0] = odd
        assert P._memory_of_a_lookup(cm) is None, odd
    # ... and a record of that repository, in its folder, whose folder holds no data file: nothing remembered
    answer[0] = {'return': 0, 'artifact_uids': ['1111111111111111'], 'index': {'uids': {'1111111111111111': {'path': here + 'a-made-up-folder', 'cmeta_ref_parts': mine}}}}
    assert P._memory_of_a_lookup(cm) == {}


CROSSED = """
import json
from cmeta import CMeta
cm = CMeta()
state = lambda: [cm.repos.clearance, sorted(cm.repos.hidden_repos or ()), len(cm.repos._write_scopes)]
out = {'no scope': state()}
call = cm.repos.push_scope(hide_repos = ['r-nothing-of-that-name'], clearance = 'general', write_repos = 'none')
out['the scope of the call'] = state()
one = cm.repos.suspend_scope()                # the moment of one thread begins ...
two = cm.repos.suspend_scope()                # ... the moment of another begins inside it ...
cm.repos.pop_scope(one)                       # ... the first ends: it puts back what IT saved ...
out['when the first is done'] = state()
cm.repos.pop_scope(two)                       # ... and the second puts back what it found: no scope
out['when both are done'] = state()
cm.repos.pop_scope(call)
out['after the call'] = state()
print('CROSSED ' + json.dumps(out))
"""


def test_two_moments_that_set_the_scope_aside_and_cross_leave_it_as_the_second_found_it(tmp_path):
    # the limit that `carry` and Repos.suspend_scope say, as the released engine has it: the scope of a call lives
    # on the engine object, and whoever sets it aside puts back what THEY saved. The order of two threads whose
    # moments cross, written out in one thread: the object is left without the scope of the call until the call
    # ends. (The READ of the machine's memory for a lookup sets nothing aside: the stories above. The one call of
    # the config that a lookup of a pair does make - for the setting - is the story below.)
    nobody, holder = homes(tmp_path, 'warn')
    rc, said = nobody.run(['-c', CROSSED])
    assert 'CROSSED ' in said, said[-1500:]
    o = json.loads(said[said.index('CROSSED ') + 8:].splitlines()[0])
    assert o['no scope'] == [None, [], 0] and o['the scope of the call'] != o['no scope'], o
    assert o['when the first is done'] == o['the scope of the call'], o
    assert o['when both are done'] == o['no scope'] and o['after the call'] == o['no scope'], o


# ------------------------------------- the one call of the config that a lookup of a pair makes: for the setting

class Unsaid(Home):
    """A home whose calls do NOT say the setting duplicate_uids by the environment: the engine asks its config."""

    def env(self):
        e = super().env()
        e.pop('CMETA_DUPLICATE_UIDS', None)
        return e


SETTING = """
import json, sys, traceback
from cmeta import CMeta
from cmeta import protected as pr

uid = sys.argv[1]
cm = CMeta()
pr.home_of(cm)
held = pr.machine_keys(cm)                    # (the keys of this made-up machine: their count alone is said)
fired, real, control = [], cm.repos.suspend_scope, [False]
state = lambda: [cm.repos.clearance, sorted(cm.repos.hidden_repos or ()), len(cm.repos._write_scopes)]


def hook():                                   # (a hook by the name of an inner function: the story asserts that it FIRED)
    stack = [f.name for f in traceback.extract_stack()]
    found = state()
    saved = real()
    fired.append({'control': control[0], 'found': found, 'left': state(), 'inside a lookup': 'find_in_index' in stack,
                  'for the setting': '_duplicate_uids_setting' in stack, 'inside the read of the memory': 'memory_now' in stack})
    return saved


cm.repos.suspend_scope = hook
pr.set_keys(pr.handed(dict(held)))            # a call that HOLDS the key, as CMeta.access begins one
call = cm.repos.push_scope(clearance = 'general')
out = {'keys held': len(held), 'scope before': state(), 'lookups': []}
for _ in range(2):
    r = cm.repos.find({'category_alias': 'demo.person', 'artifact_uid': uid})
    out['lookups'].append({'return': r.get('return'), 'paths': [str(a.get('path')) for a in (r.get('artifacts') or [])], 'fired so far': len(fired)})
out['scope after'] = state()
control[0] = True
cm.repos.pop_scope(cm.repos.suspend_scope())  # (the control: the hook is in place, and says so)
cm.repos.pop_scope(call)
out['fired'] = fired
print('SETTING ' + json.dumps(out))
"""


def test_a_lookup_that_answers_a_uid_which_a_second_folder_carries_asks_the_setting_of_the_config_once(tmp_path):
    # the index keeps the protected repository's own artifact (plugged first), a planted folder is left out. A call
    # that HOLDS the key, under a clearance, looks the UID up twice through one engine object. The read of the
    # machine's memory sets nothing aside (the stories above) - but where the environment does not say the setting
    # duplicate_uids, the lookup asks it of the config: ONE call into the config category per engine object, with
    # the scope of the call set aside for it and back after it (the limit that the page says for a page with
    # threads). Where the environment says the setting, no such call is made
    nobody, holder, folders, uid = made(tmp_path, 'warn', ('r-team', 'r-open'), strict = False)
    real = folders['r-team'] / 'demo.person' / 'p1'
    cmr = folders['r-open'] / '_cmr.yaml'
    A.write(cmr, cmr.read_text(encoding = 'utf-8') + 'sensitivity: confidential\n')     # (the owner labels the plain repository)
    planted_in(nobody, folders, uid)
    unsaid = Unsaid.__new__(Unsaid)
    unsaid.__dict__.update(holder.__dict__)
    assert 'CMETA_DUPLICATE_UIDS' not in unsaid.env() and holder.env().get('CMETA_DUPLICATE_UIDS') == 'warn'

    for who, says in ((unsaid, False), (holder, True)):
        rc, said = who.run(['-c', SETTING, uid])
        assert 'SETTING ' in said, said[-1500:]
        o = json.loads(said[said.index('SETTING ') + 8:].splitlines()[0])
        assert o['keys held'] >= 1 and o['scope before'][0] is not None and o['scope before'][1:] == [[], 0], o
        assert [f['control'] for f in o['fired']][-1] is True, o                          # the hook FIRED where it was asked to
        for one in o['lookups']:
            assert one['return'] == 0 and same(one['paths'], real), (says, o)
        mine = [f for f in o['fired'] if not f['control']]
        if says:
            assert mine == [], o
        else:
            # once per engine object: at the first lookup, not at the second
            assert len(mine) == 1 and [x['fired so far'] for x in o['lookups']] == [1, 1], o
            assert mine[0]['for the setting'] and mine[0]['inside a lookup'] and not mine[0]['inside the read of the memory'], o
            assert mine[0]['found'] == o['scope before'] and mine[0]['left'] == [None, [], 0], o
        assert o['scope after'] == o['scope before'], o


# -------------------------------------------------- three folders with one UID, and the copy in the index goes

@pytest.mark.parametrize('how', ['a move to another UID', 'a delete'])
@pytest.mark.parametrize('order', [('r-open', 'r-late', 'r-team'), ('r-open', 'r-team', 'r-late')],
                         ids = ['two plain repositories before the protected one', 'the protected repository second'])
def test_of_three_folders_with_one_uid_the_first_one_left_out_takes_the_record(tmp_path, order, how):
    # the index keeps the planted folder of the first plain repository; a second planted folder (in `r-late`) and
    # the protected repository's own artifact are left out, in the order of their repositories. The copy in the
    # index is given another UID, or deleted, by a call without the key: the FIRST folder left out takes the record
    nobody, holder, folders, uid = made(tmp_path, 'warn', order)
    real = folders['r-team'] / 'demo.person' / 'p1'
    one = planted_in(nobody, folders, uid, alias = 'a-quiet-one')
    two = planted_in(nobody, folders, uid, alias = 'b-quiet-two', where = 'r-late')
    a = asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and TWO_FOLDERS in a['error'] and a['names'] == [], a
    new = 'f8091a2b3c4d5e6f'
    words = ['move', 'r-open:a-quiet-one,' + uid, 'r-open:a-quiet-one,' + new] if how.startswith('a move') else ['delete', 'r-open:a-quiet-one,' + uid, '-f']
    a = asked(nobody, 'demo.person', *(words + ['-q']))
    assert a['rc'] == 0, a

    mine, said = pair_of(holder, uid)                                   # (a folder is still left out: the pair is listed)
    if order[1] == 'r-late':
        # the second planted folder takes the record; the protected artifact stays the folder left out, and the
        # pair counts on: the artifact answers to nobody, a write by its UID is refused
        assert same([mine['kept']], two), mine
        for name in (uid, 'p1,' + uid):
            assert refused_for_both(asked(holder, 'demo.person', 'load', name), uid, real, two), name
        a = asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + PRIVATE, '-q')
        assert a['rc'] != 0 and TWO_FOLDERS in a['error'], a
    else:
        # the protected repository's own artifact takes the record, and answers again; what the holder writes for
        # it is sealed
        assert same([mine['kept']], real), mine
        for name in (uid, 'p1', 'p1,' + uid):
            a = asked(holder, 'demo.person', 'load', name)
            assert a['rc'] == 0 and a['names'] == [REAL] and same(a['paths'], real), (name, a)
        a = asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + PRIVATE, '-q')
        assert a['rc'] == 0, a
    assert in_clear(tmp_path) == []
    # either way the UID is not free, and a call without the key is not told where the artifact lies
    before = {n: files_of(f) for n, f in folders.items()}
    for who in (nobody, holder):
        a = asked(who, 'demo.person', 'add', 'r-open:x8,' + uid, '--meta.name=' + PLANTED, '-q')
        assert a['rc'] != 0 and 'creating an artifact refused' in a['error'] and {n: files_of(f) for n, f in folders.items()} == before, a
    a = asked(nobody, 'demo.person', 'load', uid)
    assert a['names'] in ([], [PLANTED]) and str(real) not in a['said'], a


# ------------------------------- a category's reindex under a scope, in a home with NO protected repository

REINDEX_SCOPED = """
import json
from cmeta import CMeta
cm = CMeta()
out = []
for scope in ({}, {'hide_repos': ['r-open']}, {'clearance': 'general'}):
    r = cm.access(dict({'category': 'demo.person', 'command': 'reindex', 'arg1': 'r-late:v1', 'con': False}, **scope))
    out.append({'rc': r.get('return'), 'error': str(r.get('error') or '')})
print('REINDEX ' + json.dumps(out))
"""


def test_the_reindex_of_a_category_does_not_say_a_folder_that_the_scope_of_the_call_hides(tmp_path):
    # a home with NO protected repository: two plain folders with one UID, the index keeps the one of `r-open`. A
    # category's `reindex` of the folder left out is refused and says where the UID is indexed - word for word as
    # it always did, to a call that may see that folder; "a folder that this call may not see" to a call whose
    # scope hides its repository, and to one whose clearance is below its label
    nobody, holder = homes(tmp_path, 'warn')
    defs = repo(tmp_path, 'r-defs', '0a1b2c3d4e5f6071')
    first, late = repo(tmp_path, 'r-open', OPEN_UID), repo(tmp_path, 'r-late', LATE_UID)
    A.write(defs / 'category' / 'demo.person' / '_cmeta.yaml',
            "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (CATEGORIES['demo.person'], A.CATEGORY_CATEGORY))
    A.write(defs / 'category' / 'demo.person' / 'api' / 'v1.py', A.CATEGORY_CODE)
    for folder in (defs, first, late):
        assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert nobody.cx('--reindex', '-q')[0] == 0
    assert nobody.cx('demo.person', 'add', 'r-open:v1', '--meta.name=' + VISITOR, '--tags=plain', '-q')[0] == 0
    kept = first / 'demo.person' / 'v1'
    copy = planted_in(nobody, {'r-late': late}, uid_of(kept), alias = 'v1', where = 'r-late')
    cmr = first / '_cmr.yaml'
    A.write(cmr, cmr.read_text(encoding = 'utf-8') + 'sensitivity: confidential\n')     # (the owner labels the repository of the copy in the index)

    rc, said = nobody.run(['-c', REINDEX_SCOPED])
    assert 'REINDEX ' in said, said[-1500:]
    plain, hidden, cleared = json.loads(said[said.index('REINDEX ') + 8:].splitlines()[0])
    assert plain['rc'] != 0 and ('is indexed at "%s", which still exists' % kept) in plain['error'], plain
    for a in (hidden, cleared):
        assert a['rc'] != 0 and 'is indexed at a folder that this call may not see, which still exists' in a['error'], a
        assert str(kept) not in a['error'] and str(copy) in a['error'], a          # (its own folder: said, as before)
