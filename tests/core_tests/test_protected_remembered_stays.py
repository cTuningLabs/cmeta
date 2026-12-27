"""
A protected repository that this machine remembers, while a hand that holds no key changes the clear files of its
folder.

Whoever writes the folder of a protected repository writes every clear file of it - its descriptor `_cmr.yaml`, the
clear line of an artifact's meta, a new folder - and holds no key. On a machine that remembers the repository (it
opened the repository there: the home's list of repositories keeps that in the line of the folder) none of it hands
the UID of an artifact of the repository to another folder, in the repository itself or in another one of the home:

- the descriptor away - taken away, made no YAML, its line `artifact:` taken out - while an index run goes by, of
  another repository or of all of them: the repository stays in the index as it was, with every record; nothing of
  its folder is read by that run; the run says so. A folder elsewhere that carries the UID of one of its artifacts
  takes nothing. The holder is answered as before as soon as the descriptor is back, with no index run between,
  and what the holder writes is sealed; so it is where the word of the list is not as the engine writes it;
- a folder that a hand puts in clear into the repository meanwhile is read by no such run, of a call with the key
  or without: the index holds what it held. With the descriptor back the repository is what it was - one that is
  not sealed-only takes a folder in clear, as it always did; a sealed-only one names nothing that its list does not
  vouch for;
- what the commands say meanwhile: `cx protection status` takes the folder itself, as the warnings name it, says
  that the repository stays locked and how it is put right; `cx repo unplug <folder>` forgets the folder; a folder
  that is not there at all is out of reach as every repository is, and its records come back with it;
- a protected repository keeps its content in its own folder: `cx protection protect` refuses a repository whose
  descriptor names a subfolder for it (`subdir`: the metas of its artifacts would stay in clear), and a line
  `subdir:` written into the descriptor of a remembered repository locks it;
- a second folder with the UID of an artifact INSIDE the protected repository, while the artifact's own clear line
  names another UID: a run that cannot open the repository leaves the record with the folder that it stands for -
  in a run of that repository, in a full rebuild, in a run that only reads the repository for a category that
  another repository changed, and whatever the names of the two folders sort like;
- the line `artifact:` of the remembered folder made to name the UID of ANOTHER repository of the home hides
  nothing of that repository;
- a category that keeps no index: while the repository stays locked, a write that names no repository is refused;
  with the repository in front it is written; a repository that is as the machine remembers it, and a home with
  no protected repository, write as they did;
- a folder that stays locked names no clear file of an artifact, and reads none;
- the record of the repository in the index keeps the block of its descriptor, not the word of the home's list;
- one process that runs on sees a descriptor that changed while its time was kept;
- an unzip over a registered folder is followed by the index run with the keys that open by now, as a pull is;
  the files of the commands run on a core of before these names and end in no traceback;
- a record that stands keeps the clear part alone, whatever the index held of it; a record whose folder is gone
  leaves; a status that opens the key file after an unprotect keeps no word; the reindex that gives the folder
  another name takes the word away.

Made-up names, throwaway keys of a made-up machine. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import os
import pathlib
import shutil

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


U = _load('protected_one_uid_helpers_9', 'test_protected_one_uid_two_folders.py')
A = U.A

X = 'aaaaaaaaaaaaaa46'                                   # the UID that a hand writes into a clear line
DEFS_UID = '0a1b2c3d4e5f6071'
TEAM_FIRST, OPEN_FIRST = ('r-team', 'r-open'), ('r-open', 'r-team')
BOTH_ORDERS = pytest.mark.parametrize('order', [TEAM_FIRST, OPEN_FIRST], ids = ['the protected repository first', 'the plain repository first'])
BOTH_KINDS = pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
STAYS = 'it stays in the index as it was'
LOCKED = 'stays locked'
STAYS_LOCKED = 'STAYS LOCKED'
NO_INDEX = 'keeps no index'
CLEAR = {'artifact', 'category', 'tags', 'creation_timestamp', 'last_update_timestamp'}

RECORDS = '''
import json, os, sys
from cmeta import CMeta
cm = CMeta()
box = sys.argv[1]
r = cm.repos.find_in_index('demo.person', None, only_uids = True, skip_uids = True, scope = False)
index = r.get('index') or {}
rel = lambda p: os.path.relpath(str(p), box).replace(os.sep, '/')
out = {'kept': sorted([uid, rel(x.get('path')), sorted(x.get('cmeta') or {})] for uid, x in (index.get(cm.repos.KEY_INDEX_UIDS) or {}).items()),
       'left out': sorted([uid, rel(x.get('path'))] for uid, xs in (index.get(cm.repos.KEY_INDEX_LEFT_OUT) or {}).items() for x in xs)}
print('RECORDS ' + json.dumps(out))
'''


def records_of(home, box):
    """What the index holds for demo.person - a script of its own, no key, the index as it is: the records that it
    keeps ([UID, folder, the words of the meta that it holds]) and the folders that it left out ([UID, folder])."""
    rc, said = home.run(['-c', RECORDS, str(box)])
    line = [l for l in said.splitlines() if l.startswith('RECORDS ')]
    assert line, said[-800:]
    return json.loads(line[-1][8:])


def places(records):
    return [x[:2] for x in records['kept']]


def one_line(said):
    return ' '.join(str(said).split())


def answered(a, folder):
    """Whether a lookup was answered the planted folder."""
    return U.PLANTED in a['names'] or any(pathlib.Path(p) == pathlib.Path(folder) for p in a['paths'])


def kept_words(home):
    listed = json.loads((pathlib.Path(home.path) / 'repos.json').read_text(encoding = 'utf-8'))
    return {os.path.basename(p): (line.get('meta') or {}).get('protected') for p, line in listed.items() if isinstance(line, dict)}


def set_word(home, name, value):
    file = pathlib.Path(home.path) / 'repos.json'
    listed = json.loads(file.read_text(encoding = 'utf-8'))
    for p, line in listed.items():
        if os.path.basename(p) == name:
            line.setdefault('meta', {})['protected'] = value
    new = file.with_name(file.name + '.by-hand')
    new.write_text(json.dumps(listed, indent = 2), encoding = 'utf-8')
    os.replace(str(new), str(file))


HANDS = ['the file taken away', 'the file made no YAML', 'the line artifact taken out']


def the_hand(team, hand):
    """Somebody who writes the folder and holds no key: its descriptor taken away, or made no YAML, or left without
    its line `artifact:`. (the file, the bytes that it held)"""
    cmr = team / '_cmr.yaml'
    kept = cmr.read_bytes()
    if hand == HANDS[0]:
        cmr.unlink()
    elif hand == HANDS[1]:
        cmr.write_bytes(b'{ this is : no YAML [\n')
    else:
        cmr.write_bytes(b'\n'.join(l for l in kept.split(b'\n') if not l.startswith(b'artifact:')))
    return cmr, kept


def another_uid_in_the_clear_line(folder, uid):
    """The same hand: the clear line of an artifact's meta names another UID from now on."""
    clear = folder / '_cmeta.json'
    text = clear.read_text(encoding = 'utf-8')
    assert text.count(uid) == 1
    clear.write_text(text.replace(uid, X), encoding = 'utf-8')


# ------------------------------------------------------------------ the descriptor away while an index run goes by

RUNS = {'an index run of another repository': ['repo', 'reindex', 'r-open', '-q'], 'a full rebuild': ['--reindex', '-q']}
AWAY = [(hand, order, run, True) for hand in HANDS for order in (TEAM_FIRST, OPEN_FIRST) for run in RUNS] + \
       [(HANDS[0], OPEN_FIRST, run, False) for run in RUNS]


@pytest.mark.parametrize('hand,order,run,line', AWAY,
                         ids = ['%s, %s first, %s%s' % (h, o[0], r, '' if l else ', the clear line as it was') for h, o, r, l in AWAY])
def test_the_descriptor_away_while_an_index_run_goes_by_hands_no_uid_to_a_folder_elsewhere(tmp_path, hand, order, run, line):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = False)
    team, plain = folders['r-team'], folders['r-open']
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    assert nobody.cx('repo', 'reindex', 'r-open', '-q')[0] == 0
    records = records_of(nobody, tmp_path)
    first = U.asked(holder, 'demo.person', 'load', uid)
    assert not answered(first, planted), first

    # the hand, then an index run by a call without the key (what a pull of another repository does)
    cmr, kept = the_hand(team, hand)
    if line:
        another_uid_in_the_clear_line(team / 'demo.person' / 'p1', uid)
    rc, said = nobody.cx(*RUNS[run])
    assert rc == 0 and STAYS in one_line(said) and str(team) in said, said[-900:]
    assert records_of(nobody, tmp_path) == records
    away = U.asked(holder, 'demo.person', 'load', uid)
    assert away['rc'] != 0 and away['names'] == [] and away['paths'] == [], away

    # the descriptor back as it was: the holder is answered as before, with no index run between
    cmr.write_bytes(kept)
    back = U.asked(holder, 'demo.person', 'load', uid)
    assert (back['rc'], back['names'], back['paths']) == (first['rc'], first['names'], first['paths']), (first, back)
    U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert U.in_clear(tmp_path) == []

    # and after one more such run
    rc, said = nobody.cx(*RUNS[run])
    assert rc == 0 and STAYS not in one_line(said), said[-600:]
    assert places(records_of(nobody, tmp_path)) == places(records)
    last = U.asked(holder, 'demo.person', 'load', uid)
    assert (last['rc'], last['names'], last['paths']) == (first['rc'], first['names'], first['paths']), (first, last)
    U.asked(holder, 'demo.person', 'update', uid, '--meta.bonus=' + U.PRIVATE, '-q')
    assert U.in_clear(tmp_path) == []


def test_what_the_commands_say_while_the_descriptor_is_away_and_the_holder_s_own_rebuild_after_it(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    records, word = records_of(nobody, tmp_path), kept_words(nobody)['r-team']
    cmr, kept = the_hand(team, HANDS[0])
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert rc == 0 and STAYS in one_line(said) and 'nothing of the folder is read by this run' in one_line(said) and \
        'cx protection status "%s"' % team in said and 'cx repo unplug %s' % team in said, said[-900:]

    # the holder: nothing of the folder is read, nothing is written into it, and the list still names it
    a = U.asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and a['names'] == [U.VISITOR], a
    w = U.asked(holder, 'demo.person', 'add', 'r-team:p7', '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and not (team / 'demo.person' / 'p7').exists() and U.in_clear(tmp_path) == [], w
    rc, said = holder.cx('repo', 'list')
    assert rc == 0 and 'r-team' in said.split() and LOCKED in said, said[-600:]

    # status, asked with the folder as the warning names it, and by the name: what the folder is, and the way back
    for name in (str(team), 'r-team', U.TEAM_UID):
        rc, a, said = holder.answer('protection', 'status', name)
        assert rc == 0 and a['status'].get('stays_locked') == 'file' and a['status'].get('kept_as_protected') is True, said[-900:]
        assert STAYS_LOCKED in said and 'put its _cmr.yaml back' in one_line(said) and 'cx repo unplug "%s"' % team in said, said[-900:]
    for words in (['status', str(team), '--unattended'], ['forget', 'r-team'], ['unprotect', 'r-team', '--unattended', '-q'],
                  ['protect', str(team), '--for=t-machine', '-q']):
        rc, said = holder.cx('protection', *words)
        assert rc != 0 and 'Traceback' not in said, (words, said[-600:])
    assert kept_words(nobody)['r-team'] == word and not cmr.exists()

    # the holder's own index run of everything meanwhile changes nothing either; then the descriptor is back
    rc, said = holder.cx('--reindex', '-q')
    assert rc == 0 and STAYS in one_line(said), said[-600:]
    assert records_of(nobody, tmp_path) == records
    cmr.write_bytes(kept)
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a
    rc, said = holder.cx('--reindex', '-q')
    assert rc == 0 and STAYS not in one_line(said), said[-600:]
    assert records_of(nobody, tmp_path) == records and kept_words(nobody)['r-team'] == word
    a = U.asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and a['names'] == sorted([U.REAL, U.OTHER, U.VISITOR]), a
    rc, a, said = holder.answer('protection', 'status', str(team))
    assert rc == 0 and a['protected'] is True and 'stays_locked' not in a['status'], said[-600:]


def test_status_takes_the_folder_of_a_repository_of_the_home_and_no_other_folder(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = True)
    team, plain = folders['r-team'], folders['r-open']
    by_name = holder.answer('protection', 'status', 'r-team')[1]
    spellings = [str(team), str(team).replace(os.sep, '/')] + ([str(team).upper()] if os.name == 'nt' else [])
    for folder in spellings:
        rc, a, said = holder.answer('protection', 'status', folder)
        assert rc == 0 and a.get('status') == by_name['status'] and a['protected'] is True and a['sealed_only'] is True, said[-600:]
        assert pathlib.Path(a['repository']) == team
    rc, a, said = holder.answer('protection', 'status', str(team), '--open', '--identity=t-machine')
    assert rc == 0 and a['status'].get('not_opening') == 0 and isinstance(a['status'].get('meta_changed'), int), said[-600:]
    rc, a, said = holder.answer('protection', 'status', str(plain))
    assert rc == 0 and a['protected'] is False, said[-600:]
    rc, said = holder.cx('protection', 'status', str(tmp_path))
    assert rc != 0 and 'is no repository of this cMeta home' in one_line(said), said[-600:]

    # the key file away: the folder says why it stays locked, and the way back
    (team / '_cmr.protected.fpk').unlink()
    rc, a, said = holder.answer('protection', 'status', str(team))
    assert rc == 0 and a['status'].get('stays_locked') == 'key' and STAYS_LOCKED in said and 'put the key file back' in one_line(said) and \
        'cx protection forget' in said, said[-900:]


def test_unplug_forgets_the_folder_and_a_folder_that_is_not_there_is_out_of_reach_as_every_repository_is(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    records = records_of(nobody, tmp_path)
    cmr, kept = the_hand(team, HANDS[0])
    assert nobody.cx('repo', 'reindex', 'r-open', '-q')[0] == 0 and records_of(nobody, tmp_path) == records

    # unplug, as the run names it: the records leave, and the home keeps nothing of the folder
    rc, said = nobody.cx('repo', 'unplug', str(team), '-q')
    assert rc == 0, said[-600:]
    assert [x for x in places(records_of(nobody, tmp_path)) if x[1].startswith('r-team/')] == [] and 'r-team' not in kept_words(nobody)
    cmr.write_bytes(kept)
    rc, said = holder.cx('repo', 'plug', str(team), '-q')
    assert rc == 0, said[-600:]
    assert places(records_of(nobody, tmp_path)) == places(records) and kept_words(nobody).get('r-team')
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a

    # the FOLDER itself away - a drive that is detached: out of reach, said as for every repository; back with it
    aside = tmp_path / 'aside'
    shutil.move(str(team), str(aside))
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert rc == 0 and 'cannot be reached' in said and STAYS not in one_line(said), said[-900:]
    assert [x for x in places(records_of(nobody, tmp_path)) if x[1].startswith('r-team/')] == []
    shutil.move(str(aside), str(team))
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert rc == 0, said[-600:]
    assert places(records_of(nobody, tmp_path)) == places(records)
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL] and U.in_clear(tmp_path) == [], a


NEW_UID, NEW_NAME = 'bbbbbbbbbbbbbb46', 'A NEW made-up person put there in clear'


@BOTH_KINDS
@pytest.mark.parametrize('who', ['a call without the key', 'the holder'])
def test_a_folder_put_in_clear_into_the_repository_while_the_descriptor_is_away_is_read_by_no_run(tmp_path, strict, who):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team = folders['r-team']
    records = records_of(nobody, tmp_path)
    cmr, kept = the_hand(team, HANDS[0])
    U.person(team, 'p9', NEW_UID, NEW_NAME, U.PLANTED_TEXT, 'planted')
    home = nobody if who == 'a call without the key' else holder
    for run in RUNS:
        rc, said = home.cx(*RUNS[run])
        assert rc == 0 and STAYS in one_line(said), (run, said[-600:])
        assert records_of(nobody, tmp_path) == records, run
        for asks in (nobody, holder):
            a = U.asked(asks, 'demo.person', 'find')
            assert a['rc'] == 0 and NEW_NAME not in a['names'], (run, a)
            a = U.asked(asks, 'demo.person', 'load', NEW_UID)
            assert a['rc'] != 0 and a['names'] == [], (run, a)

    # the descriptor back: the repository is what it was, for the folder in clear too
    cmr.write_bytes(kept)
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a
    rc, said = home.cx('--reindex', '-q')
    assert rc == 0 and STAYS not in one_line(said), said[-600:]
    a = U.asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and (NEW_NAME in a['names']) == (not strict) and U.REAL in a['names'], a
    a = U.asked(nobody, 'demo.person', 'find')
    assert a['rc'] == 0 and a['names'] == [U.VISITOR], a
    assert U.in_clear(tmp_path) == []


def test_a_word_of_the_list_that_is_not_as_the_engine_writes_it_keeps_the_repository_in_the_index_too(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team, plain = folders['r-team'], folders['r-open']
    records = records_of(nobody, tmp_path)
    set_word(nobody, 'r-team', 'yes')                    # (a hand in the home's own list: the folder stays locked)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    cmr, kept = the_hand(team, HANDS[0])
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert rc == 0 and STAYS in one_line(said), said[-900:]
    held = records_of(nobody, tmp_path)
    assert held['kept'] == records['kept'] and held['left out'] == [[uid, 'r-open/demo.person/p1']], held
    cmr.write_bytes(kept)
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [] and not answered(a, planted), a


def test_an_unzip_over_a_registered_folder_is_followed_by_the_index_run_with_the_keys_that_open_by_now(tmp_path):
    """A machine whose keys open by themselves. The folder is registered as a plain repository; an archive of the
    protected repository - its key file with it - is unzipped over it. The index run of the unzip is made before a
    key of the repository is open; it is made again with the key, as after a pull: the machine remembers the
    repository at once, and not only after the next command."""
    import zipfile
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = True)
    team = folders['r-team']
    archive = tmp_path / 'team.zip'
    with zipfile.ZipFile(str(archive), 'w') as z:
        for p in sorted(team.rglob('*')):
            if p.is_file():
                z.write(str(p), p.relative_to(team).as_posix())
    assert nobody.cx('repo', 'unplug', str(team), '-q')[0] == 0
    shutil.rmtree(team)
    U.repo(tmp_path, 'r-team', U.TEAM_UID)
    assert nobody.cx('repo', 'plug', str(team), '-q')[0] == 0 and kept_words(nobody).get('r-team') is None
    rc, said = holder.cx('repo', 'unzip', str(archive), '--path=' + str(team), '-q')
    assert rc == 0, said[-900:]
    word = kept_words(nobody).get('r-team')
    assert isinstance(word, dict) and word.get('uid') == U.TEAM_UID and word.get('sealed_only') is True, (word, said[-600:])
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


OLDER = '''
import json, sys, types
import cmeta
from cmeta import CMeta
from cmeta import protected as real
team, uid = sys.argv[1], sys.argv[2]
HIDDEN = ('index_with_what_opens_now', 'remember_opened', 'forget_protected', 'folder_in_list')
for name in HIDDEN:
    assert hasattr(real, name), name


class Older(types.ModuleType):
    """The core of before these names, as the files of the commands see it."""
    def __getattr__(self, name):
        if name in HIDDEN:
            raise AttributeError(name)
        return getattr(real, name)


cm = CMeta()
cm.access({'category': 'demo.person', 'command': 'find', 'con': False})
older = Older('cmeta.protected')
sys.modules['cmeta.protected'] = older
cmeta.protected = older
out = {}
for tag, words in (('reindex', {'category': 'repo', 'command': 'reindex', 'arg1': 'r-open'}),
                   ('status that opens the key', {'category': 'protection', 'command': 'status', 'arg1': 'r-team', 'unattended': True}),
                   ('status of the folder', {'category': 'protection', 'command': 'status', 'arg1': team}),
                   ('forget', {'category': 'protection', 'command': 'forget', 'arg1': 'r-team'}),
                   ('load', {'category': 'demo.person', 'command': 'load', 'arg1': uid})):
    try:
        r = cm.access(dict(words, con = False))
        out[tag] = [r.get('return'), str(r.get('error') or '')[:240]]
    except Exception as e:
        out[tag] = ['raised ' + type(e).__name__, str(e)[:240]]
print('OLDER ' + json.dumps(out))
'''


def test_the_commands_run_on_a_core_of_before_these_names_and_end_in_no_traceback(tmp_path):
    """A server that was not started again after the engine was upgraded runs the new files of the commands on its
    older core: they say so, or do what that core can do."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    word = kept_words(nobody).get('r-team')
    rc, said = holder.run(['-c', OLDER, str(folders['r-team']), uid])
    line = [l for l in said.splitlines() if l.startswith('OLDER ')]
    assert line, said[-1500:]
    facts = json.loads(line[-1][6:])
    assert not [k for k, v in facts.items() if str(v[0]).startswith('raised')], facts
    assert facts['reindex'][0] == 0 and facts['status that opens the key'][0] == 0 and facts['load'][0] == 0, facts
    assert facts['forget'][0] != 0 and 'was not started again' in facts['forget'][1], facts
    assert facts['status of the folder'][0] != 0, facts
    assert word and kept_words(nobody).get('r-team') == word


# ------------------------------------------------------ a protected repository keeps its content in its own folder

def a_home_with_a_content_subfolder(tmp_path):
    """A home with the definitions and a repository `r-team` that keeps its content in the subfolder `content` (the
    line `subdir:` of its descriptor), the made-up person p1 in it with a text; a key of a made-up machine:
    (nobody, holder, the folder of the repository, p1's folder)."""
    nobody, holder = U.homes(tmp_path, 'warn')
    rc, out = nobody.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    defs = U.repo(tmp_path, 'r-defs', DEFS_UID)
    team = U.repo(tmp_path, 'r-team', U.TEAM_UID)
    cmr = team / '_cmr.yaml'
    cmr.write_text(cmr.read_text(encoding = 'utf-8') + 'subdir: content\n', encoding = 'utf-8')
    (team / 'content').mkdir()
    A.write(defs / 'category' / 'demo.person' / '_cmeta.yaml',
            "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (U.CATEGORIES['demo.person'], A.CATEGORY_CATEGORY))
    A.write(defs / 'category' / 'demo.person' / 'api' / 'v1.py', A.CATEGORY_CODE)
    for folder in (defs, team):
        assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert nobody.cx('--reindex', '-q')[0] == 0
    rc, out = nobody.cx('demo.person', 'add', 'r-team:p1', '--meta.name=' + U.REAL, '--meta.salary=' + U.PRIVATE, '--tags=real', '-q')
    assert rc == 0, out[-600:]
    p1 = team / 'content' / 'demo.person' / 'p1'
    A.write(p1 / '_desc.yaml', U.REAL_TEXT)
    assert nobody.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    return nobody, holder, team, p1


@BOTH_KINDS
def test_protect_refuses_a_repository_that_keeps_its_content_in_a_subfolder(tmp_path, strict):
    """The metas of the artifacts are found in the repository's own folder: in a content subfolder the files of the
    artifacts were sealed, and the meta of every artifact stayed whole in clear beside them."""
    nobody, holder, team, p1 = a_home_with_a_content_subfolder(tmp_path)
    protect = ['protection', 'protect', 'r-team', '--for=t-machine'] + (['--sealed_only'] if strict else []) + ['-q']
    before = U.files_of(team)
    assert 'content/demo.person/p1/_desc.yaml' in before
    rc, said = nobody.cx(*protect)
    assert rc != 0 and 'keeps its content in a subfolder' in one_line(said) and 'Nothing is done' in said, said[-900:]
    assert U.files_of(team) == before and kept_words(nobody).get('r-team') is None
    rc, a, said = holder.answer('protection', 'status', 'r-team')
    assert rc == 0 and a['protected'] is False, said[-600:]

    # its content in the repository's own folder: the same repository is sealed, and its metas with it
    cmr = team / '_cmr.yaml'
    cmr.write_text(cmr.read_text(encoding = 'utf-8').replace('subdir: content\n', ''), encoding = 'utf-8')
    shutil.move(str(team / 'content' / 'demo.person'), str(team / 'demo.person'))
    (team / 'content').rmdir()
    assert nobody.cx('repo', 'reindex', 'r-team', '-q')[0] == 0
    rc, said = nobody.cx(*protect)
    assert rc == 0, said[-900:]
    assert U.in_clear(team) == [] and U.in_clear(team, U.REAL) == []
    a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


@BOTH_KINDS
def test_a_line_subdir_in_the_descriptor_of_a_remembered_repository_locks_it(tmp_path, strict):
    """A hand that holds no key writes `subdir: x` into the descriptor: the content of the repository would be
    another folder from then on. An index run of the holder's own read that folder, and every record of the
    repository left the index; a folder elsewhere then took their UIDs."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    records = records_of(nobody, tmp_path)
    cmr = team / '_cmr.yaml'
    text = cmr.read_text(encoding = 'utf-8')
    lines = text.split('\n')
    at = next(i for i, l in enumerate(lines) if l.startswith('category:'))
    cmr.write_text('\n'.join(lines[:at + 1] + ['subdir: x'] + lines[at + 1:]), encoding = 'utf-8')
    (team / 'x').mkdir()
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    for who, words in ((holder, ['repo', 'reindex', 'r-team', '-q']), (holder, ['--reindex', '-q']), (nobody, ['repo', 'reindex', 'r-open', '-q'])):
        who.cx(*words)
        assert places(records_of(nobody, tmp_path)) == places(records), words
    assert records_of(nobody, tmp_path)['left out'] == [[uid, 'r-open/demo.person/p1']]
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [] and not answered(a, planted), a
    w = U.asked(holder, 'demo.person', 'add', 'r-team:p9', '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and U.in_clear(tmp_path) == [] and list((team / 'x').iterdir()) == [], w
    rc, a, said = holder.answer('protection', 'status', str(team))
    assert rc == 0 and a['status'].get('stays_locked') == 'subdir' and 'take the line "subdir:" out' in one_line(said), said[-900:]

    # the line out again: the repository is what it was
    cmr.write_text(text, encoding = 'utf-8')
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a
    assert places(records_of(nobody, tmp_path)) == places(records)


# ------------------------------------------------- a second folder with the UID, inside the protected repository

ONE, FULL = ['repo', 'reindex', 'r-team', '-q'], ['--reindex', '-q']
SECOND = [('a run of the repository', 'zz', [ONE], [ONE, ['repo', 'reindex', 'r-open', '-q']], False),
          ('a full rebuild', 'zz', [FULL], [FULL], False),
          ('a folder whose name sorts first', 'a0', [ONE], [ONE, ['repo', 'reindex', 'r-open', '-q']], False),
          ('a run that reads the repository for a category that another one changed', 'zz', [['repo', 'reindex', 'r-defs', '-q']],
           [ONE, ['repo', 'reindex', 'r-open', '-q']], True)]


@BOTH_KINDS
@BOTH_ORDERS
@pytest.mark.parametrize('what,alias,first_runs,later_runs,definition', SECOND, ids = [s[0] for s in SECOND])
def test_a_second_folder_with_the_uid_inside_the_protected_repository_takes_no_record(tmp_path, strict, order, what, alias, first_runs,
                                                                                    later_runs, definition):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', order, strict = strict)
    team, plain, defs = folders['r-team'], folders['r-open'], folders['r-defs']
    mine = [uid, 'r-team/demo.person/p1']
    assert mine in places(records_of(nobody, tmp_path))

    # a hand without the key: the clear line of p1 names another UID, and a SECOND folder of the repository carries
    # p1's UID
    another_uid_in_the_clear_line(team / 'demo.person' / 'p1', uid)
    second = U.person(team, alias, uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    if definition:
        cat = defs / 'category' / 'demo.person' / '_cmeta.yaml'
        cat.write_text(cat.read_text(encoding = 'utf-8') + 'note: one more line of the definition\n', encoding = 'utf-8')
    for words in first_runs:
        rc, said = nobody.cx(*words)
        assert rc == 0, said[-600:]
    held = records_of(nobody, tmp_path)
    assert mine in places(held) and not [x for x in held['kept'] if x[0] == X], held

    # the hand again: the second folder goes away, a folder with p1's UID lies in the plain repository
    shutil.rmtree(second)
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted')
    for words in later_runs:
        rc, said = nobody.cx(*words)
        assert rc == 0, said[-600:]
    held = records_of(nobody, tmp_path)
    assert not [x for x in held['kept'] if x[0] == X], held
    assert mine in places(held) or mine in held['left out'], held

    # the holder asks by the UID alone, and writes by it
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert not answered(a, planted) and a['names'] in ([], [U.REAL]), a
    U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert U.in_clear(tmp_path) == []


def test_a_record_that_stands_among_the_folders_left_out_is_indexed_under_no_other_uid(tmp_path):
    """The plain repository comes first in the home's list and holds a folder with the UID of p1: the index keeps
    that folder and leaves p1's own out - the pair counts, and a lookup that names it is refused. A hand changes
    the clear line of p1; a run reads the protected repository for a category that another repository changed."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', OPEN_FIRST, strict = False)
    team, defs = folders['r-team'], folders['r-defs']
    planted = U.planted_in(nobody, folders, uid)
    mine = [uid, 'r-team/demo.person/p1']
    held = records_of(nobody, tmp_path)
    assert [uid, 'r-open/demo.person/p1'] in places(held) and held['left out'] == [mine], held
    another_uid_in_the_clear_line(team / 'demo.person' / 'p1', uid)
    cat = defs / 'category' / 'demo.person' / '_cmeta.yaml'
    cat.write_text(cat.read_text(encoding = 'utf-8') + 'note: one more line of the definition\n', encoding = 'utf-8')
    for words in (['repo', 'reindex', 'r-defs', '-q'], ['repo', 'reindex', 'r-open', '-q'], ['--reindex', '-q']):
        rc, said = nobody.cx(*words)
        assert rc == 0, said[-600:]
        held = records_of(nobody, tmp_path)
        assert not [x for x in held['kept'] + held['left out'] if x[0] == X] and held['left out'] == [mine], (words, held)
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [] and not answered(a, planted), a


# ------------------------------------------- the line `artifact:` of the remembered folder names another repository

@pytest.mark.parametrize('whose', ['r-open', 'r-defs', 'local', 'the engine'])
def test_the_uid_of_another_repository_in_the_descriptor_of_the_remembered_folder_hides_nothing_of_that_one(tmp_path, whose):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    if whose in ('r-open', 'r-defs'):
        other_uid = {'r-open': U.OPEN_UID, 'r-defs': DEFS_UID}[whose]
    else:
        rc, a, said = nobody.answer('repo', 'find', 'local' if whose == 'local' else 'internal')
        found = [x for x in (a.get('artifacts') or []) if isinstance(x, dict)]
        assert rc == 0 and len(found) == 1, said[-600:]
        other_uid = str((found[0].get('cmeta_ref_parts') or {}).get('artifact_uid') or '')
    assert len(other_uid) == 16 and other_uid != U.TEAM_UID
    cmr = team / '_cmr.yaml'
    text = cmr.read_text(encoding = 'utf-8')
    assert text.count(U.TEAM_UID) == 1
    cmr.write_text(text.replace(U.TEAM_UID, other_uid), encoding = 'utf-8')

    for who in (holder, nobody):
        a = U.asked(who, 'demo.person', 'find', 'r-open:v1')
        assert a['rc'] == 0 and a['names'] == [U.VISITOR], a
        a = U.asked(who, 'demo.person', 'find')
        assert a['rc'] == 0 and a['names'] == [U.VISITOR], a
        rc, said = who.cx('repo', 'list')
        assert rc == 0 and 'r-open' in said.split() and 'local' in said.split(), said[-600:]
    rc, said = holder.cx('demo.person', 'add', 'r-open:v2', '--meta.name=another visitor', '-q')
    assert rc == 0, said[-600:]
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [], a
    rc, a, said = holder.answer('protection', 'status', str(team))
    assert rc == 0 and a['status'].get('stays_locked') == 'uid', said[-600:]

    # the line back as it was: the repository is what it was
    cmr.write_text(text, encoding = 'utf-8')
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


# -------------------------------------------------------------------------------- a category that keeps no index

@BOTH_KINDS
def test_a_category_without_an_index_is_not_written_by_a_name_alone_while_the_repository_stays_locked(tmp_path, strict):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    rc, said = holder.cx('demo.note', 'add', 'r-team:n1', '--meta.name=A made-up note', '--tags=note', '-q')
    assert rc == 0, said[-600:]
    note_uid = U.uid_of(team / 'demo.note' / 'n1')
    U.person(plain, 'n5', '93a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')

    # the repository is as the machine remembers it: a name alone is written as it always was, with or without a key
    for who in (holder, nobody):
        a = U.asked(who, 'demo.note', 'update', 'n5', '--meta.more=x', '-q')
        assert a['rc'] == 0 and a['names'] == [U.VISITOR], a

    # the key file away: the repository stays locked. A folder under the note's name lies in the plain repository
    key_file = team / '_cmr.protected.fpk'
    kept = key_file.read_bytes()
    key_file.unlink()
    planted = U.person(plain, 'n1', note_uid, U.PLANTED, U.PLANTED_TEXT, 'planted', 'demo.note')
    before = {n: U.files_of(f) for n, f in folders.items()}
    for who in (holder, nobody):
        for name in (note_uid, 'n1', 'n1,' + note_uid, 'n5', 'n*'):
            for command in (('update', 'set') if '*' not in name else ('update',)):     # (a `set` names one artifact)
                a = U.asked(who, 'demo.note', command, name, '--meta.salary=' + U.PRIVATE, '-q')
                assert a['rc'] != 0 and NO_INDEX in a['error'] and LOCKED in a['error'] and str(team) in a['error'] and \
                    '"<repository>:%s"' % name in a['error'] and 'Nothing is written' in a['error'], (name, command, a)
    assert {n: U.files_of(f) for n, f in folders.items()} == before and U.in_clear(tmp_path) == []

    # a name with its repository in front names what is meant, and is written
    for name, whom in (('r-open:n5', U.VISITOR), ('r-open:n1', U.PLANTED)):
        a = U.asked(holder, 'demo.note', 'update', name, '--meta.more=y', '-q')
        assert a['rc'] == 0 and a['names'] == [whom], a
    # (what is left, as the page says it: a lookup by the name alone is answered the folder that is there)
    a = U.asked(holder, 'demo.note', 'load', note_uid)
    assert a['rc'] == 0 and answered(a, planted), a

    # the key file back: one name that meets an artifact inside the repository and one outside is not written through
    key_file.write_bytes(kept)
    a = U.asked(holder, 'demo.note', 'load', 'r-team:n1')
    assert a['rc'] == 0 and a['names'] == ['A made-up note'], a
    a = U.asked(holder, 'demo.note', 'update', note_uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert a['rc'] != 0 and NO_INDEX not in a['error'] and str(planted) in a['error'], a
    a = U.asked(holder, 'demo.note', 'update', 'n5', '--meta.more=z', '-q')
    assert a['rc'] == 0 and U.in_clear(tmp_path) == [], a


def test_a_locked_repository_that_holds_no_folder_of_the_category_refuses_nothing(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team, plain = folders['r-team'], folders['r-open']
    U.person(plain, 'n5', '93a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')
    (team / '_cmr.protected.fpk').unlink()
    assert not (team / 'demo.note').exists()
    for who in (holder, nobody):
        for name in ('n5', '93a3b4c5d6e7f809', 'n*'):
            a = U.asked(who, 'demo.note', 'update', name, '--meta.more=x', '-q')
            assert a['rc'] == 0 and a['names'] == [U.VISITOR], (name, a)


def test_a_home_with_no_protected_repository_writes_a_category_without_an_index_as_it_did(tmp_path):
    nobody, holder = U.homes(tmp_path, 'warn')
    defs = U.repo(tmp_path, 'r-defs', DEFS_UID)
    plain = U.repo(tmp_path, 'r-open', U.OPEN_UID)
    other = U.repo(tmp_path, 'r-late', U.LATE_UID)
    for name, more in (('demo.person', ''), ('demo.note', 'no_index: true\n')):
        A.write(defs / 'category' / name / '_cmeta.yaml',
                "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n%s" % (U.CATEGORIES[name], A.CATEGORY_CATEGORY, more))
        A.write(defs / 'category' / name / 'api' / 'v1.py', A.CATEGORY_CODE)
    for folder in (defs, plain, other):
        assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert nobody.cx('--reindex', '-q')[0] == 0
    U.person(plain, 'n1', '92a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')
    U.person(other, 'n2', '94a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')
    for who in (nobody, holder):
        for name, n in (('n1', 1), ('92a3b4c5d6e7f809', 1), ('n2', 1), ('n*', 2)):
            a = U.asked(who, 'demo.note', 'update', name, '--meta.more=x', '-q')
            assert a['rc'] == 0 and len(a['paths']) == n, (name, a)


# ----------------------------------------------------------------------------- what a folder that stays locked names

NAMES = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm))
print('NAMES ' + json.dumps(sorted(pr.listdir(sys.argv[1]))))
'''


def names_in(home, folder):
    rc, said = home.run(['-c', NAMES, str(folder)])
    line = [l for l in said.splitlines() if l.startswith('NAMES ')]
    assert line, said[-800:]
    return json.loads(line[-1][6:])


def test_a_folder_that_stays_locked_names_no_clear_file_of_an_artifact_and_reads_none(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    planted = team / 'demo.person' / 'p1' / 'planted.txt'
    planted.write_text('PLANTED-CLEAR-TEXT', encoding = 'utf-8')
    # (a repository that is not sealed-only names and reads a clear file that was put there, while it opens)
    assert 'planted.txt' in names_in(holder, planted.parent) and 'PLANTED-CLEAR-TEXT' in holder.read(planted)
    (team / '_cmr.protected.fpk').unlink()
    for who in (holder, nobody):
        assert 'planted.txt' not in names_in(who, planted.parent)
        assert 'PLANTED-CLEAR-TEXT' not in who.read(planted)


# ------------------------------------------------------ the record of the repository itself, and a process that runs on

def test_the_record_of_the_repository_keeps_the_block_of_its_descriptor_not_the_word_of_the_list(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    word = kept_words(nobody)['r-team']
    assert isinstance(word, dict) and word.get('uid') == U.TEAM_UID
    for run in (['repo', 'reindex', 'r-open', '-q'], ['--reindex', '-q']):
        assert nobody.cx(*run)[0] == 0
        rc, a, said = nobody.answer('repo', 'find', 'r-team')
        found = [x for x in (a.get('artifacts') or []) if isinstance(x, dict)]
        assert rc == 0 and len(found) == 1, said[-600:]
        assert (found[0].get('cmeta') or {}).get('protected') == A.block_of(team), found[0].get('cmeta')
    assert kept_words(nobody)['r-team'] == word


RUNS_ON = '''
import json, os, sys, time
from cmeta import CMeta
from cmeta import protected as pr
team, uid, what = sys.argv[1], sys.argv[2], sys.argv[3]
cm = CMeta()
out = {}

def ask(tag):
    r = cm.access({'category': 'demo.person', 'command': 'load', 'arg1': uid, 'con': False})
    name = ((r.get('artifact') or {}).get('cmeta') or r.get('cmeta') or {}).get('name')
    w = cm.access({'category': 'demo.person', 'command': 'update', 'arg1': uid, 'meta': {'salary_' + tag: 'PRIVATE-NUMBER'}, 'con': False})
    out[tag] = {'load': [r.get('return'), name], 'update': w.get('return')}

ask('start')
key_file, cmr = os.path.join(team, pr.KEY_FILE), os.path.join(team, '_cmr.yaml')
if what == 'key':
    kept = open(key_file, 'rb').read()
    os.remove(key_file)
else:
    kept = open(cmr, 'rb').read()
    lines = kept.decode('utf-8').split('\\n')
    at = next(i for i, l in enumerate(lines) if l.startswith('protected:'))
    j = at + 1
    while j < len(lines) and lines[j].startswith((' ', '\\t')):
        j += 1
    st = os.stat(cmr)
    with open(cmr, 'wb') as f:
        f.write('\\n'.join(lines[:at] + lines[j:]).encode('utf-8'))
    os.utime(cmr, ns = (st.st_atime_ns, st.st_mtime_ns))            # (the hand keeps the time of the file)
time.sleep(pr.REFRESH + 0.6)
ask('later')
with open(key_file if what == 'key' else cmr, 'wb') as f:
    f.write(kept)
time.sleep(pr.REFRESH + 0.6)
ask('back')
print('RUNS-ON ' + json.dumps(out))
'''


@pytest.mark.parametrize('what', ['key', 'block'], ids = ['the key file taken away', 'the block taken out, the time of the file kept'])
def test_one_process_that_runs_on_sees_what_a_hand_did_to_the_folder(tmp_path, what):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    rc, said = holder.run(['-c', RUNS_ON, str(folders['r-team']), uid, what])
    line = [l for l in said.splitlines() if l.startswith('RUNS-ON ')]
    assert line, said[-1500:]
    facts = json.loads(line[-1][8:])
    assert facts['start'] == {'load': [0, U.REAL], 'update': 0}, facts
    assert facts['later']['load'][0] != 0 and facts['later']['load'][1] is None and facts['later']['update'] != 0, facts
    assert facts['back'] == {'load': [0, U.REAL], 'update': 0} and U.in_clear(tmp_path) == [], facts


# ------------------------------------------------------------------------------------------- records that stand

def test_a_record_that_stands_keeps_the_clear_part_alone_whatever_the_index_held_of_it(tmp_path):
    """The index holds the WHOLE meta of a folder that the machine keeps as a protected repository and cannot open:
    here the repository was written back in clear and indexed, and the word is in the home's list again (what an
    engine of before the word leaves behind when it writes a repository back). A hand changes the line `artifact:`
    of an artifact's meta; an index run without a key: the record stands under the UID of before, with the clear
    part and no more."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    word = kept_words(nobody)['r-team']
    rc, said = holder.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')
    assert rc == 0 and kept_words(nobody).get('r-team') is None, said[-600:]
    set_word(nobody, 'r-team', word)
    before = records_of(nobody, tmp_path)
    assert [x for x in before['kept'] if x[0] == uid and 'name' in x[2]], before      # (the premise: the whole meta is in the index)
    metas = [p for p in (team / 'demo.person' / 'p1').iterdir() if p.name in ('_cmeta.json', '_cmeta.yaml')]
    assert len(metas) == 1, metas
    text = metas[0].read_text(encoding = 'utf-8')
    assert text.count(uid) == 1
    metas[0].write_text(text.replace(uid, X), encoding = 'utf-8')
    rc, said = nobody.cx('--reindex', '-q')
    after = records_of(nobody, tmp_path)
    mine = [x for x in after['kept'] if x[0] == uid]
    assert rc == 0 and len(mine) == 1 and mine[0][1] == 'r-team/demo.person/p1' and set(mine[0][2]) <= CLEAR, after
    assert not [x for x in after['kept'] if x[0] == X], after


def test_a_record_whose_folder_is_gone_leaves_with_an_index_run_without_the_key(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    assert [x for x in places(records_of(nobody, tmp_path)) if x[1] == 'r-team/demo.person/p2']
    shutil.rmtree(team / 'demo.person' / 'p2')
    assert nobody.cx('repo', 'reindex', 'r-team', '-q')[0] == 0
    after = places(records_of(nobody, tmp_path))
    assert not [x for x in after if x[1] == 'r-team/demo.person/p2'] and [uid, 'r-team/demo.person/p1'] in after, after
    a = U.asked(holder, 'demo.person', 'find')
    assert a['rc'] == 0 and a['names'] == sorted([U.REAL, U.VISITOR]), a


OWN = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr
team_uid = sys.argv[1]
cm = CMeta()
pr.home_of(cm)
made = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')       # a made-up key: never printed
r = cm.access({'category': 'demo.person', 'command': 'reindex', 'arg1': 'r-team:p1', 'con': False, pr.WORD: {team_uid: made}})
made = None
print('OWN ' + json.dumps({'rc': r.get('return')}))
'''


def test_the_index_run_of_one_artifact_by_a_call_that_hands_another_key_leaves_the_record_as_it_stands(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = True)
    another_uid_in_the_clear_line(folders['r-team'] / 'demo.person' / 'p1', uid)
    rc, said = nobody.run(['-c', OWN, U.TEAM_UID])
    assert [l for l in said.splitlines() if l.startswith('OWN ')], said[-1200:]
    held = places(records_of(nobody, tmp_path))
    assert [uid, 'r-team/demo.person/p1'] in held and not [x for x in held if x[0] == X], held


def test_after_an_unprotect_a_status_that_opens_the_key_file_keeps_no_word(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    assert kept_words(nobody).get('r-team')
    rc, said = holder.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')
    assert rc == 0 and kept_words(nobody).get('r-team') is None, said[-600:]
    for name in ('r-team', str(folders['r-team'])):
        rc, said = holder.cx('protection', 'status', name, '--open', '--identity=t-machine')
        assert rc == 0 and kept_words(nobody).get('r-team') is None, said[-600:]
    a = U.asked(holder, 'demo.person', 'load', 'r-team:p1')
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


def test_the_reindex_that_gives_the_folder_another_name_takes_the_word_away(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    assert kept_words(nobody).get('r-team')
    cmr = team / '_cmr.yaml'
    text = cmr.read_text(encoding = 'utf-8')
    assert text.count(U.TEAM_UID) == 1
    cmr.write_text(text.replace(U.TEAM_UID, '9f8e7d6c5b4a3921'), encoding = 'utf-8')
    rc, said = nobody.cx('repo', 'reindex', str(team), '--take_identity', '-f')
    listed = json.loads((pathlib.Path(nobody.path) / 'repos.json').read_text(encoding = 'utf-8'))
    meta = [line.get('meta') or {} for p, line in listed.items() if os.path.basename(p) == 'r-team']
    assert rc == 0 and len(meta) == 1 and str(meta[0].get('registered', '')).endswith('9f8e7d6c5b4a3921') and 'protected' not in meta[0], said[-900:]
