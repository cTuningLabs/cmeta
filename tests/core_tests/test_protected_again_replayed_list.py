"""
A sealed-only repository protected again, when somebody who writes its folder and holds NO key puts things back.

The sealed list of a repository that a holder wrote back in clear (`cx protection unprotect`) says so. To copy that
file needs no key - so the list alone is not the holder's word NOW. The machine that unprotects keeps a note of that
very list on its own side (beside the keys' pins, in its cMeta home, under the repository's FOLDER as that home plugged
it - not under a word that a file of the folder says: the UID line of _cmr.yaml, the key file), and its next `protect`
counts on the note:

- the holder's own round trip on one machine: nothing is asked. The note counts for ONE protect - the first of that
  folder after the unprotect -, whatever it finds (somebody swapped, damaged or removed the list meanwhile) and
  however it ends (a refusal that comes before any key is opened included: test_protected_asks_after_a_refusal.py),
  so that a copy of the open list put back later finds no note that counts; a note counts for a day. What stays of it until a protect has finished says that this machine
  wrote a sealed-only repository in that folder back: a second, identical try - the list removed meanwhile, or the
  block too, or the UID line changed - goes no further than the first;
- two folders of one home that open one key have a note each; a second folder that somebody fills with copies of the
  first one's files takes nothing from the first one's note; a key file taken away beside a note that stays: nothing
  is done until the holder asks for a new key with --for and --take_clear, and the repository is sealed-only then.
  (A note is the convenience of the round trip alone - whatever protect finishes in a folder takes its note away.
  What keeps a repository sealed-only is what the machine remembers for good, of its key and of its folder:
  test_protected_machine_remembers.py. The steps below in which the FOLDER ALONE has to say what the repository
  was are made on a machine that remembers nothing of it - what this one remembers is emptied first.);
- the note is this machine's: a config of the pins' name that ANOTHER plugged repository brings is not read;
- a copy of such a list put back while _cmr.yaml says "protected", with an older sealed file and a planted clear one:
  `status` says that the list is open, `protect` does nothing until --take_clear;
- the same with the block taken out of _cmr.yaml: `protect` does nothing and writes nothing (what the folder then IS
  for a reader - a repository that is not protected - is said by _cmr.yaml alone, as the module's head says);
- a list written back by ANOTHER unprotect (an older round trip), and a machine that has no note: --take_clear;
- the word `sealed_only` alone taken out of the block, beside a list that opens: the word is put back;
- a file of the list's name that does not open, in a repository that _cmr.yaml does not call sealed-only: nothing
  is done until the holder says which of the two the repository is (--take_clear alone: never sealed-only - the file
  is left and said);
- `status` says of a list what is true: after an unprotect nothing "was taken out".

A machine also keeps the highest NUMBER of the sealed list that it saw, and refuses an older list before any of the
above is asked (test_protected_list_number.py). Where a step below puts an OLDER list back, it is told on a machine
that keeps no such number - one that never saw the newer list, or whose memory of it was lost (no_number): what
stands behind the number is what these stories are about.

Made-up names, a throwaway key of a made-up machine. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import hashlib
import importlib.util
import json
import pathlib
import shutil
import time

import pytest

_spec = importlib.util.spec_from_file_location('protected_again_helpers', str(pathlib.Path(__file__).with_name('test_protected_again_only_by_a_holder.py')))
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)

V1, V2, PLANTED = A.V1, A.V2, A.PLANTED
TEAM_UID = '1b2c3d4e5f607182'

NOTE = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.suspend(True)
try:
    f = cm.access({'category': 'repo', 'command': 'find', 'arg1': sys.argv[1], 'con': False})
finally:
    pr.suspend(False)
found = f.get('artifacts') or []
if f.get('return') != 0 or len(found) != 1:
    sys.stdout.write('NOTE no folder')                   # (not the same as "no note")
    sys.exit(0)
name = pr.note_name(str(found[0].get('path') or ''))     # the folder, as this home plugged it
was = pr.machine_note(cm, name)
if sys.argv[2:] == ['name']:
    sys.stdout.write('NAME %s ' % name)
elif sys.argv[2:] == ['forget']:
    pr.keep_machine_note(cm, name, '')                   # as on a machine that did not make the unprotect
elif sys.argv[2:] == ['older']:
    # as if the unprotect had been made two days ago (the same list)
    cm.access({'category': 'config', 'command': 'set', 'arg1': pr._pins_ref(cm), 'con': False,
               'meta': {pr.NOTE + name: '%s@%d' % (was.partition('@')[0], int(was.partition('@')[2]) - 48 * 3600)}})
sys.stdout.write('NOTE %s' % ('none' if not was else 'list' if pr.note_names_a_list(was) else 'no list'))
'''

FORGET = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
first = len(pr.machine_keys(cm))
kept = len([k for k in pr._machine.values() if k])
pr.forget_machine_keys()
sys.stdout.write('KEYS %d kept %d then %d again %d' % (first, kept, len(pr._machine), len(pr.machine_keys(cm))))
'''


def note(home, forget = False, older = False, repo = 'r-team'):
    out = home.run(['-c', NOTE, repo] + (['forget'] if forget else ['older'] if older else []))[1]
    return out[out.index('NOTE '):] if 'NOTE ' in out else out[-300:]


def note_name(home, repo = 'r-team'):
    """What this home keeps the note of a repository under (asked from the engine, in the home)."""
    out = home.run(['-c', NOTE, repo, 'name'])[1]
    assert 'NAME ' in out, out[-300:]
    return out[out.index('NAME ') + 5:].split()[0]


def no_number(home, uid = None):
    """As on a machine that keeps no number of the repository's sealed list: the line of that number in this home's
    memory is emptied (the machine then takes the number of the list that it sees next)."""
    rc, out = home.cx('config', 'set', 'local:protection-pins', '--meta.sealed-list-number-%s=' % (uid or TEAM_UID), '-q')
    assert rc == 0, out[-400:]


def make(box, strict = True):
    home = A.Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    defs, team = box / 'r-defs', box / 'r-team'
    A.write(defs / '_cmr.yaml', 'artifact: r-defs,0a1b2c3d4e5f6071\ncategory: %s\n' % A.REPO_CATEGORY)
    A.write(team / '_cmr.yaml', 'artifact: r-team,%s\ncategory: %s\n' % (TEAM_UID, A.REPO_CATEGORY))
    A.write(defs / 'category' / 'demo.person' / '_cmeta.yaml',
            "artifact: demo.person,3d4e5f6071829304\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % A.CATEGORY_CATEGORY)
    A.write(defs / 'category' / 'demo.person' / 'api' / 'v1.py', A.CATEGORY_CODE)
    for repo in (defs, team):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    people = team / 'demo.person'
    for alias in ('p1', 'p2'):
        rc, out = home.cx('demo.person', 'add', 'r-team:' + alias, '--meta.name=Made Up ' + alias, '-q')
        assert rc == 0, out
    A.write(people / 'p1' / '_desc.yaml', V1)
    A.write(people / 'p2' / '_desc.yaml', 'about: another made-up person\n')
    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]
    assert home.cx(*(['protection', 'protect', 'r-team', '--for=t-machine'] + (['--sealed_only'] if strict else []) + ['-q']))[0] == 0
    return home, team, people


def brief(answer):
    rc, a, out = answer
    return {'rc': rc, 'tail': out[-2400:], 'status': a.get('status') or {},
            **{k: a.get(k) for k in ('again', 'block_put_back', 'word_put_back', 'list_anew', 'stray_list', 'sealed_only', 'sealed_now')}}


def clear_block(team):
    return {k: v for k, v in (A.block_of(team) or {}).items() if k != 'for'}


@pytest.fixture(scope = 'module')
def replay(tmp_path_factory):
    home, team, people = make(tmp_path_factory.mktemp('replay'))
    s = {}
    desc, sealed, planted = people / 'p1' / '_desc.yaml', people / 'p1' / '_desc.yaml.fpk', people / 'p2' / 'planted.md'
    planted_sealed, listf = people / 'p2' / 'planted.md.fpk', team / '_cmr.sealed.fpk'
    old_blob = sealed.read_bytes()

    # ---- the holder's own round trip; somebody who reads the folder copies the list while the repository is in clear
    s['note_before'] = note(home)
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    open_list = listf.read_bytes()                       # (to COPY it needs no key)
    s['note_unprotected'] = note(home)
    s['unprotect_twice'] = brief(home.answer('protection', 'unprotect', 'r-team', '--unattended'))
    s['list_after_unprotect_twice'] = home.list(team)
    A.write(desc, V2)
    s['again'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['note_again'] = note(home)
    s['read_again'] = home.read(desc)
    s['once_more'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    good_list, new_blob = listf.read_bytes(), sealed.read_bytes()

    def put_right():
        for p in (planted, planted_sealed):
            if p.exists():
                p.unlink()
        sealed.write_bytes(new_blob)
        listf.write_bytes(good_list)
        assert home.read(desc) == 'READ ' + V2

    # ---- the block in place: the open list put back, the older sealed file put back, a clear file planted
    listf.write_bytes(open_list)
    no_number(home)
    sealed.write_bytes(old_blob)
    A.write(planted, PLANTED)
    s['s1_read_before'] = home.read(desc)
    s['s1_planted_before'] = home.read(planted)
    s['s1_status'] = brief(home.answer('protection', 'status', 'r-team', '--unattended'))
    s['s1_protect'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['s1_read_after'] = home.read(desc)
    s['s1_planted_after'] = home.read(planted)
    s['s1_planted_sealed'] = planted_sealed.exists()
    s['s1_list_after'] = home.list(team)
    put_right()

    # ---- the block out too: for a reader the folder is a repository that is not protected; the holder's command
    A.block_out_by_hand(team)
    listf.write_bytes(open_list)
    no_number(home)
    sealed.write_bytes(old_blob)
    A.write(planted, PLANTED)
    cmr = (team / '_cmr.yaml').read_bytes()
    s['s2_protect'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['s2_nothing_written'] = [(team / '_cmr.yaml').read_bytes() == cmr, listf.read_bytes() == open_list, sealed.read_bytes() == old_blob,
                               planted_sealed.exists()]
    s['s2_read_after'] = home.read(desc)
    # the holder looked, put the folder right, and says so
    planted.unlink()
    sealed.write_bytes(new_blob)
    s['s2_taken'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    s['s2_taken_read'] = home.read(desc)
    s['s2_taken_block'] = clear_block(team)

    # ---- a note is for ONE list: the list of an OLDER unprotect put back during a new round trip
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    newer_open = listf.read_bytes()
    listf.write_bytes(open_list)
    no_number(home)
    s['older_open_list'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['older_open_list_block'] = clear_block(team)
    s['older_open_list_note'] = note(home)               # (used: it names no list any more)
    listf.write_bytes(newer_open)
    s['its_own_list'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['its_own_list_taken'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))

    # ---- a note counts for a day
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    s['note_made_older'] = note(home, older = True)
    s['old_note'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['old_note_taken'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))

    # ---- a machine that has no note of the unprotect (it was made on another one)
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    s['note_forgotten'] = [note(home, forget = True), note(home)]
    s['no_note'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['no_note_block'] = clear_block(team)
    s['no_note_taken'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    s['no_note_taken_read'] = home.read(desc)
    return s


@pytest.fixture(scope = 'module')
def word_out(tmp_path_factory):
    home, team, people = make(tmp_path_factory.mktemp('word'))
    s = {}
    planted = people / 'p2' / 'planted.md'

    def word_out_by_hand():
        lines = (team / '_cmr.yaml').read_text(encoding = 'utf-8').split('\n')
        assert [l for l in lines if l.strip().startswith('sealed_only')]
        (team / '_cmr.yaml').write_text('\n'.join(l for l in lines if not l.strip().startswith('sealed_only')), encoding = 'utf-8')
        assert A.block_of(team) and not A.block_of(team).get('sealed_only')

    word_out_by_hand()
    s['protect'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['block'] = clear_block(team)
    word_out_by_hand()
    A.write(planted, PLANTED)
    s['planted_read_before'] = home.read(planted)        # (as the module's head says: _cmr.yaml alone says sealed-only to a reader)
    s['protect_planted'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['planted_read_after'] = home.read(planted)
    s['planted_sealed'] = (people / 'p2' / 'planted.md.fpk').exists()
    s['block_planted'] = clear_block(team)
    return s


@pytest.fixture(scope = 'module')
def plain(tmp_path_factory):
    home, team, people = make(tmp_path_factory.mktemp('plain'), strict = False)
    s = {}
    desc, stray = people / 'p1' / '_desc.yaml', team / '_cmr.sealed.fpk'
    s['clean'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    stray.write_bytes(b'put there by somebody with no key')
    s['with_the_file'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['with_the_file_on_the_word'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    s['read'] = home.read(desc)
    s['block'] = clear_block(team)
    # the holder's round trip with that file there
    s['unprotect'] = brief(home.answer('protection', 'unprotect', 'r-team', '--unattended'))
    s['again'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['again_take'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    s['again_block'] = clear_block(team)
    stray.unlink()                                        # the holder looked: the file is not the repository's
    s['again_without_the_file'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['end_block'] = clear_block(team)
    s['end_read'] = home.read(desc)
    return s


def test_the_holders_round_trip_on_one_machine_asks_nothing_and_uses_its_note_up(replay):
    s = replay
    assert s['note_before'] == 'NOTE none' and s['note_unprotected'] == 'NOTE list' and s['note_again'] == 'NOTE none', s
    a = s['again']
    assert a['rc'] == 0 and a['again'] is True and a['block_put_back'] is False and a['list_anew'] is True and a['sealed_only'] is True, a
    assert s['read_again'] == 'READ ' + V2
    b = s['once_more']
    assert b['rc'] == 0 and b['again'] is False and b['list_anew'] is False and b['sealed_now'] == 0, b


def test_unprotect_twice_changes_nothing_more(replay):
    assert replay['unprotect_twice']['rc'] == 0, replay['unprotect_twice']
    assert 'open True files 0' in replay['list_after_unprotect_twice']


def test_an_open_list_put_back_beside_the_block_is_no_round_trip(replay):
    s = replay
    # a reader, before the holder does anything: nothing of what was put there
    assert not s['s1_read_before'].startswith('READ') and PLANTED not in s['s1_planted_before'], s
    # status says that the list is open, and counts what it does not vouch for
    assert s['s1_status']['rc'] == 0 and s['s1_status']['status'].get('list_open') is True, s['s1_status']
    # the holder's routine command does nothing, and says how to go on
    p = s['s1_protect']
    assert p['rc'] != 0 and 'take_clear' in p['tail'] and 'unprotect' in p['tail'], p
    assert s['s1_planted_sealed'] is False and 'open True' in s['s1_list_after'], s
    assert V1 not in s['s1_read_after'] and PLANTED not in s['s1_planted_after'], s


def test_an_open_list_put_back_with_the_block_out_is_not_the_holders_word(replay):
    s = replay
    p = s['s2_protect']
    assert p['rc'] != 0 and 'take_clear' in p['tail'] and 'no note' in p['tail'], p
    assert s['s2_nothing_written'] == [True, True, True, False], s['s2_nothing_written']
    assert V1 not in s['s2_read_after'], s['s2_read_after']
    # ... until the holder, who looked, says so
    t = s['s2_taken']
    assert t['rc'] == 0 and t['again'] is True and t['list_anew'] is True and t['sealed_only'] is True, t
    assert s['s2_taken_read'] == 'READ ' + V2 and s['s2_taken_block'].get('sealed_only'), s


def test_a_note_is_for_one_list(replay):
    s = replay
    assert s['older_open_list']['rc'] != 0 and 'no note' in s['older_open_list']['tail'], s['older_open_list']
    assert s['older_open_list_block'] == {}, 'something was written: %s' % s['older_open_list_block']
    # the protect that found ANOTHER list than the noted one used the note: the noted list, back in the folder after
    # that, is a list put back - the holder's word is needed
    assert s['older_open_list_note'] == 'NOTE no list', s['older_open_list_note']
    assert s['its_own_list']['rc'] != 0 and 'no note' in s['its_own_list']['tail'], s['its_own_list']
    assert s['its_own_list_taken']['rc'] == 0 and s['its_own_list_taken']['list_anew'] is True, s['its_own_list_taken']


def test_a_note_counts_for_a_day(replay):
    s = replay
    assert s['note_made_older'] == 'NOTE list'
    assert s['old_note']['rc'] != 0 and 'no note' in s['old_note']['tail'] and 'hours' in s['old_note']['tail'], s['old_note']
    assert s['old_note_taken']['rc'] == 0 and s['old_note_taken']['list_anew'] is True, s['old_note_taken']


def test_a_machine_without_the_note_needs_the_holders_word(replay):
    s = replay
    assert s['note_forgotten'] == ['NOTE list', 'NOTE none'], s['note_forgotten']
    assert s['no_note']['rc'] != 0 and 'take_clear' in s['no_note']['tail'] and s['no_note_block'] == {}, s['no_note']
    assert s['no_note_taken']['rc'] == 0 and s['no_note_taken']['list_anew'] is True, s['no_note_taken']
    assert s['no_note_taken_read'] == 'READ ' + V2


def test_the_word_sealed_only_taken_out_of_the_block_is_put_back(word_out):
    s = word_out
    p = s['protect']
    assert p['rc'] == 0 and p['word_put_back'] is True and p['sealed_only'] is True and p['again'] is False and p['list_anew'] is False, p
    assert s['block'].get('sealed_only'), s['block']
    # with a clear file planted: the word is back, the file is not taken, and the command says so
    q = s['protect_planted']
    assert q['rc'] != 0 and 'take_clear' in q['tail'] and 'sealed-only' in q['tail'], q
    assert s['block_planted'].get('sealed_only') and s['planted_sealed'] is False, s
    assert PLANTED not in s['planted_read_after'], s['planted_read_after']


def test_a_file_of_the_lists_name_in_a_repository_that_never_was_sealed_only(plain):
    s = plain
    assert s['clean']['rc'] == 0 and s['clean']['stray_list'] is False
    w = s['with_the_file']
    assert w['rc'] != 0 and 'take_clear' in w['tail'] and '--sealed_only' in w['tail'], w
    # the holder's word that it never was sealed-only: the file is left, and said
    w = s['with_the_file_on_the_word']
    assert w['rc'] == 0 and w['stray_list'] is True and w['sealed_only'] is False, w
    assert s['read'].startswith('READ') and not s['block'].get('sealed_only'), s
    # the holder's round trip with that file there: _cmr.yaml says nothing meanwhile, so the holder says which it is
    assert s['unprotect']['rc'] == 0, s['unprotect']
    assert s['again']['rc'] != 0 and 'take_clear' in s['again']['tail'], s['again']
    assert s['again_take']['rc'] != 0 and '--sealed_only' in s['again_take']['tail'], s['again_take']
    assert s['again_block'] == {}, 'something was written: %s' % s['again_block']
    e = s['again_without_the_file']
    assert e['rc'] == 0 and e['again'] is True and e['sealed_only'] is False, e
    assert not s['end_block'].get('sealed_only') and s['end_read'].startswith('READ'), s


def test_a_process_drops_what_it_opened_with_the_machines_keys(tmp_path):
    """A process that must not open by itself (a server) asks the engine to drop what it kept; a later ask opens again."""
    home, team, people = make(tmp_path)
    out = home.run(['-c', FORGET])[1]
    assert 'KEYS 1 kept 1 then 0 again 1' in out, out[-300:]


# ----------------------------------------------------------------------------------- in the window between the two

def window(box, how):
    """unprotect; somebody who writes the folder and holds NO key changes the list while the repository is in clear
    (`swap`: a copy of the list of before; `damage`; `away`: the file removed); the holder protects. LATER that
    somebody takes the block out and puts a copy of the open list back, with an older sealed file and a planted one."""
    home, team, people = make(box)
    s = {}
    desc, sealed, planted = people / 'p1' / '_desc.yaml', people / 'p1' / '_desc.yaml.fpk', people / 'p2' / 'planted.md'
    listf = team / '_cmr.sealed.fpk'
    old_blob, list_before = sealed.read_bytes(), listf.read_bytes()      # (to COPY them needs no key)
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    open_list = listf.read_bytes()
    s['note after unprotect'] = note(home)
    if how == 'away':
        listf.unlink()
    else:
        listf.write_bytes(list_before if how == 'swap' else b'no list at all')
    no_number(home)
    A.write(desc, V2)
    s['window: protect'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['window: note'] = note(home)
    s['window: block'] = clear_block(team)
    more = ['--take_clear']                               # (this machine's note says what the repository was)
    s['window: protect on the word'] = brief(home.answer(*(['protection', 'protect', 'r-team', '--unattended'] + more)))
    s['window: read'] = home.read(desc)
    s['window: block on the word'] = clear_block(team)
    s['note after that protect'] = note(home)
    # ---- later
    A.block_out_by_hand(team)
    listf.write_bytes(open_list)
    no_number(home)
    sealed.write_bytes(old_blob)
    A.write(planted, PLANTED)
    s['later: protect'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['later: read'] = home.read(desc)
    s['later: planted sealed'] = (people / 'p2' / 'planted.md.fpk').exists()
    s['later: block'] = clear_block(team)
    return s


@pytest.fixture(scope = 'module', params = ['swap', 'damage', 'away'])
def gap(request, tmp_path_factory):
    return request.param, window(tmp_path_factory.mktemp('gap-' + request.param), request.param)


def test_the_note_is_used_up_by_the_protect_that_follows_whatever_it_finds(gap):
    how, s = gap
    assert s['note after unprotect'] == 'NOTE list', s['note after unprotect']
    # whatever the first protect found, the note names no list after it - and it stays, as the word that this machine
    # wrote a sealed-only repository back, until a protect has finished
    assert s['window: protect']['rc'] != 0 and s['window: note'] == 'NOTE no list', s
    if how == 'away':
        w = s['window: protect']
        assert 'take_clear' in w['tail'] and s['window: block'] == {}, s
    t = s['window: protect on the word']
    # (a list of before that opens stays the list: what waits is sealed and named in it; a list that is gone or does
    # not open is made anew)
    assert t['rc'] == 0 and t['sealed_only'] is True and t['list_anew'] is (how != 'swap'), t
    assert s['window: read'] == 'READ ' + V2 and s['window: block on the word'].get('sealed_only'), s
    assert s['note after that protect'] == 'NOTE none', 'the note of the unprotect outlives the protect that followed it'
    # the copy of the open list put back later is not this machine's word: nothing is done, nothing is written
    p = s['later: protect']
    assert p['rc'] != 0 and 'no note' in p['tail'], ('the routine protect took a list put back as this machine\'s own', p)
    assert s['later: block'] == {} and s['later: planted sealed'] is False, s
    # (the planted CLEAR file is read meanwhile by a reader for whom the folder is a repository that is not protected:
    # _cmr.yaml alone says that, as the module's head says - the older SEALED text is not)
    assert V1 not in s['later: read'], s['later: read']


# ------------------------------------------------------------------------------- a second try, and a third

def tries(box, how):
    """unprotect; somebody who writes the folder and holds NO key changes the list and plants a file; the holder's
    routine protect is refused. That somebody then takes away what stopped it - the list file (`damage`: a damaged
    one; `older-open`: the open list of an older round trip), the list file and the block (`older-closed`: the list
    of before the unprotect, which opens - the sealing itself refused what waits, the block is back), or puts the
    right list back (`away-and-back`: it was removed for the first try). The SAME command again."""
    home, team, people = make(box)
    s = {}
    desc, planted, listf = people / 'p1' / '_desc.yaml', people / 'p2' / 'planted.md', team / '_cmr.sealed.fpk'
    older_open = b''
    if how == 'older-open':
        assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
        older_open = listf.read_bytes()
        assert home.answer('protection', 'protect', 'r-team', '--unattended')[0] == 0
    list_before = listf.read_bytes()
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    own_open = listf.read_bytes()
    s['status in the window'] = brief(home.answer('protection', 'status', 'r-team', '--unattended'))
    s['status in the window, no key'] = brief(home.answer('protection', 'status', 'r-team'))
    if how == 'away-and-back':
        listf.unlink()
    else:
        listf.write_bytes({'damage': b'no list at all', 'older-open': older_open, 'older-closed': list_before}[how])
    no_number(home)
    A.write(planted, PLANTED)
    s['try 1'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['note after try 1'] = note(home)
    s['block after try 1'] = clear_block(team)
    if how == 'away-and-back':
        listf.write_bytes(own_open)
    else:
        listf.unlink()
        if A.block_of(team):
            A.block_out_by_hand(team)
    s['try 2'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['status after try 2'] = brief(home.answer('protection', 'status', 'r-team', '--unattended'))
    s['try 3'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['note after try 3'] = note(home)
    s['block after try 3'] = clear_block(team)
    s['planted sealed'] = (people / 'p2' / 'planted.md.fpk').exists()
    planted.unlink()                                      # the holder looked: the file is not the repository's
    s['on the word'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    s['note at the end'] = note(home)
    s['block at the end'] = clear_block(team)
    s['read at the end'] = home.read(desc)
    s['status at the end'] = brief(home.answer('protection', 'status', 'r-team', '--unattended'))
    return s


@pytest.fixture(scope = 'module', params = ['damage', 'older-open', 'older-closed', 'away-and-back'])
def again_and_again(request, tmp_path_factory):
    return request.param, tries(tmp_path_factory.mktemp('tries-' + request.param), request.param)


def test_a_second_identical_try_goes_no_further_than_the_first(again_and_again):
    how, s = again_and_again
    assert s['try 1']['rc'] != 0, (how, s['try 1'])
    assert s['note after try 1'] == 'NOTE no list', (how, s['note after try 1'])
    if how != 'older-closed':
        assert s['block after try 1'] == {}, 'a refused command wrote: %s' % s['block after try 1']
    for n in ('try 2', 'try 3'):
        assert s[n]['rc'] != 0 and 'take_clear' in s[n]['tail'], (
            'after a refusal, and what stopped it taken away, the same command went on', how, n, s[n])
    assert s['note after try 3'] == 'NOTE no list' and s['block after try 3'] == {} and s['planted sealed'] is False, (how, s)
    # the holder looked and says so: sealed-only again, and the note has no more to say
    t = s['on the word']
    assert t['rc'] == 0 and t['sealed_only'] is True and t['list_anew'] is True, (how, t)
    assert s['block at the end'].get('sealed_only') and s['read at the end'].startswith('READ'), (how, s)
    assert s['note at the end'] == 'NOTE none', (how, s['note at the end'])


def test_status_says_of_a_list_what_is_true(again_and_again, tmp_path):
    how, s = again_and_again
    # after the holder's own unprotect, nothing touched: the list is open - nobody took a word out of _cmr.yaml
    st = s['status in the window']
    assert st['rc'] == 0 and st['status'].get('list_open') is True, st
    assert not st['status'].get('list_without_word') and not st['status'].get('list_without_block'), st
    assert 'taken out' not in st['tail'], st['tail'][-700:]
    # ... and it says what this machine knows: it wrote the repository back, and no protect has finished since -
    # also after a refusal, whatever the folder holds then
    assert st['status'].get('written_back_here') is True and s['status after try 2']['status'].get('written_back_here') is True, s
    # with no key: of the list only that a file of that name is there; of the note, that this machine keeps it
    # (the note is this folder's - no key is needed to find it)
    nk = s['status in the window, no key']
    assert nk['rc'] == 0 and nk['status'].get('list_file') is True and 'taken out' not in nk['tail'], nk
    assert not nk['status'].get('list_open') and not nk['status'].get('list_without_word'), nk
    assert nk['status'].get('written_back_here') is True, nk
    # at the end nothing of it is said
    end = s['status at the end']['status']
    assert not [k for k in ('list_open', 'list_file', 'list_without_word', 'list_without_block', 'stray_list',
                            'written_back_here') if end.get(k)], end


def test_status_says_a_block_taken_out_beside_a_list_that_vouches(tmp_path):
    home, team, people = make(tmp_path)
    A.block_out_by_hand(team)
    st = brief(home.answer('protection', 'status', 'r-team', '--unattended'))
    assert st['rc'] == 0 and st['status'].get('list_without_block') is True and 'the block was taken out' in st['tail'], st
    assert not st['status'].get('list_without_word') and not st['status'].get('list_open'), st
    p = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    assert p['rc'] == 0 and p['block_put_back'] is True and p['sealed_only'] is True and p['list_anew'] is False, p


def test_a_uid_changed_by_hand_does_not_lose_the_note(tmp_path):
    """The UID of a repository is a line of _cmr.yaml - a clear file. Somebody who writes the folder and holds no key
    changes it in the window, plants a file, and - after the first refusal - removes the list: the note is this
    machine's word about the FOLDER as its home plugged it, so it is found all the same."""
    home, team, people = make(tmp_path)
    planted, listf, cmr = people / 'p2' / 'planted.md', team / '_cmr.sealed.fpk', team / '_cmr.yaml'
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    text = cmr.read_text(encoding = 'utf-8')
    assert text.count(TEAM_UID) == 1
    cmr.write_text(text.replace(TEAM_UID, '9a8b7c6d5e4f3a2b'), encoding = 'utf-8')
    A.write(planted, PLANTED)
    one = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    assert one['rc'] != 0, one
    listf.unlink()
    for n in (2, 3):
        again = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
        assert again['rc'] != 0 and 'take_clear' in again['tail'], ('try %d went on under a UID changed by hand' % n, again)
    assert not (people / 'p2' / 'planted.md.fpk').exists() and clear_block(team) == {}
    # the UID put back: still nothing by the routine command - the note stays until a protect has finished
    cmr.write_text(text, encoding = 'utf-8')
    back = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    assert back['rc'] != 0 and 'take_clear' in back['tail'] and note(home) == 'NOTE no list', back
    planted.unlink()                                      # the holder looked: the file is not the repository's
    t = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    assert t['rc'] == 0 and t['sealed_only'] is True and clear_block(team).get('sealed_only') and note(home) == 'NOTE none', t


@pytest.fixture(scope = 'module', params = ['gone', 'damaged'])
def block_by_hand(request, tmp_path_factory):
    """After a refusal in the window, somebody writes a block WITHOUT the word sealed_only into _cmr.yaml by hand; the
    list is removed, or left damaged. This machine's note stays."""
    how = request.param
    home, team, people = make(tmp_path_factory.mktemp('by-hand-' + how))
    s = {}
    planted, listf, cmr = people / 'p2' / 'planted.md', team / '_cmr.sealed.fpk', team / '_cmr.yaml'
    as_protected = cmr.read_text(encoding = 'utf-8')
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    listf.write_bytes(b'no list at all')
    A.write(planted, PLANTED)
    s['try 1'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    cmr.write_text(as_protected, encoding = 'utf-8')
    word_out_by_hand(team)
    if how == 'gone':
        listf.unlink()
    s['try 2'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['try 3'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['planted sealed'] = (people / 'p2' / 'planted.md.fpk').exists()
    s['block after the tries'] = clear_block(team)
    planted.unlink()                                      # the holder looked: the file is not the repository's
    s['on the word'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    s['block at the end'] = clear_block(team)
    s['note at the end'] = note(home)
    return how, s


def test_a_block_without_the_word_written_by_hand_beside_a_note_that_stays(block_by_hand):
    how, s = block_by_hand
    for n in ('try 1', 'try 2', 'try 3'):
        assert s[n]['rc'] != 0 and 'take_clear' in s[n]['tail'], (how, n, s[n])
    assert s['planted sealed'] is False and not s['block after the tries'].get('sealed_only'), (how, s)
    # --take_clear alone: this machine's note says what the repository was - sealed-only again, the word back
    t = s['on the word']
    assert t['rc'] == 0 and t['sealed_only'] is True and t['word_put_back'] is True and t['list_anew'] is True, (how, t)
    assert s['block at the end'].get('sealed_only') and s['note at the end'] == 'NOTE none', (how, s)


# ------------------------------------------------------- the word sealed_only out of the block, and the list not vouching

def word_out_by_hand(team):
    lines = (team / '_cmr.yaml').read_text(encoding = 'utf-8').split('\n')
    assert [l for l in lines if l.strip().startswith('sealed_only')]
    (team / '_cmr.yaml').write_text('\n'.join(l for l in lines if not l.strip().startswith('sealed_only')), encoding = 'utf-8')
    assert A.block_of(team) and not A.block_of(team).get('sealed_only')


@pytest.fixture(scope = 'module')
def word_and_list(tmp_path_factory):
    home, team, people = make(tmp_path_factory.mktemp('word-list'))
    s = {}
    planted, listf = people / 'p2' / 'planted.md', team / '_cmr.sealed.fpk'
    kept = listf.read_bytes()
    A.memory(home, 'forget')                              # as on a machine that never sealed this repository: the folder alone says what it was
    word_out_by_hand(team)
    listf.write_bytes(b'no list at all')
    s['status'] = brief(home.answer('protection', 'status', 'r-team', '--unattended'))
    s['nothing waits'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    A.write(planted, PLANTED)
    s['protect'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['planted sealed'] = (people / 'p2' / 'planted.md.fpk').exists()
    s['only the word'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--sealed_only'))
    planted.unlink()                                      # the holder looked: the file is not the repository's
    s['on the word'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear', '--sealed_only'))
    s['block'] = clear_block(team)
    s['read'] = home.read(people / 'p1' / '_desc.yaml')
    del kept
    return s


@pytest.fixture(scope = 'module')
def word_and_open_list(tmp_path_factory):
    home, team, people = make(tmp_path_factory.mktemp('word-open'))
    s = {}
    planted, listf = people / 'p2' / 'planted.md', team / '_cmr.sealed.fpk'
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    open_list = listf.read_bytes()
    assert home.answer('protection', 'protect', 'r-team', '--unattended')[0] == 0
    word_out_by_hand(team)
    listf.write_bytes(open_list)
    no_number(home)
    A.write(planted, PLANTED)
    s['status'] = brief(home.answer('protection', 'status', 'r-team', '--unattended'))
    s['protect'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    s['block after the refusal'] = clear_block(team)
    planted.unlink()
    s['on the word'] = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    s['block'] = clear_block(team)
    return s


def test_the_word_out_and_a_list_that_does_not_open(word_and_list):
    s = word_and_list
    assert s['status']['status'].get('stray_list') is True, s['status']
    # nothing waits in clear: nothing is done all the same, until the holder says what the folder is
    n = s['nothing waits']
    assert n['rc'] != 0 and 'take_clear' in n['tail'] and '--sealed_only' in n['tail'] and 'clear file(s) wait' not in n['tail'], n
    # a clear file waits: it is not taken until the holder says what the folder is
    p = s['protect']
    assert p['rc'] != 0 and 'take_clear' in p['tail'] and '--sealed_only' in p['tail'] and s['planted sealed'] is False, p
    assert s['only the word']['rc'] != 0 and 'take_clear' in s['only the word']['tail'], s['only the word']
    # the holder's word that it IS a sealed-only repository: the word back, the list made anew
    t = s['on the word']
    assert t['rc'] == 0 and t['sealed_only'] is True and t['word_put_back'] is True and t['list_anew'] is True and t['stray_list'] is False, t
    assert s['block'].get('sealed_only') and s['read'].startswith('READ'), s


def test_the_word_out_and_a_list_that_does_not_open_on_the_machine_that_remembers(tmp_path):
    home, team, people = make(tmp_path)
    word_out_by_hand(team)
    (team / '_cmr.sealed.fpk').write_bytes(b'no list at all')
    st = brief(home.answer('protection', 'status', 'r-team', '--unattended'))
    assert st['status'].get('stray_list') is True and st['status'].get('remembered_sealed_only') is True, st
    # the machine remembers what the repository is: nothing is done, and --take_clear alone is asked for
    n = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    assert n['rc'] != 0 and 'take_clear' in n['tail'] and '--sealed_only' not in n['tail'], n
    assert not clear_block(team).get('sealed_only'), 'something was written by a refused command'
    t = brief(home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear'))
    assert t['rc'] == 0 and t['sealed_only'] is True and t['word_put_back'] is True and t['list_anew'] is True, t
    assert clear_block(team).get('sealed_only') and home.read(people / 'p1' / '_desc.yaml').startswith('READ')


def test_the_word_out_and_an_open_list_put_back(word_and_open_list):
    s = word_and_open_list
    st = s['status']['status']
    assert st.get('list_without_word') is True and st.get('list_open') is True, s['status']
    assert s['protect']['rc'] != 0 and 'take_clear' in s['protect']['tail'], s['protect']
    assert not s['block after the refusal'].get('sealed_only'), 'something was written by a refused command'
    # a list that OPENS was written with the key: the repository is sealed-only, whatever _cmr.yaml says now
    t = s['on the word']
    assert t['rc'] == 0 and t['sealed_only'] is True and t['word_put_back'] is True and t['list_anew'] is True, t
    assert s['block'].get('sealed_only'), s['block']


# ------------------------------------------------------------------- the machine's memory is the home's own

TWIN_UID = '2c3d4e5f60718293'
OTHER_UID = '4e5f607182930a1b'


def routine(home, repo = 'r-team', *more):
    return brief(home.answer(*(['protection', 'protect', repo, '--unattended'] + list(more))))


@pytest.fixture(scope = 'module')
def twins(tmp_path_factory):
    """Two repositories of one home that open ONE key: a copied folder that got a name and a UID of its own - and a
    key file written for that UID by somebody who holds the key (the key file of a copy names the repository it was
    copied from, and opens nothing under another UID). The
    holder unprotects the first; the routine goes over the twin; then somebody who writes the first one's folder and
    holds no key removes its list and plants a file."""
    box = tmp_path_factory.mktemp('twins')
    home, team, people = make(box)
    s = {}
    twin = box / 'r-twin'
    shutil.copytree(team, twin)
    text = (twin / '_cmr.yaml').read_text(encoding = 'utf-8')
    assert text.count('r-team,' + TEAM_UID) == 1
    (twin / '_cmr.yaml').write_text(text.replace('r-team,' + TEAM_UID, 'r-twin,' + TWIN_UID), encoding = 'utf-8')
    A.the_key_file_names(home, twin, TWIN_UID)
    assert home.cx('repo', 'plug', str(twin), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    # (its list was written for the other UID: the holder says once what the folder is)
    s['twin_word'] = routine(home, 'r-twin', '--take_clear')
    s['twin_routine'] = routine(home, 'r-twin')
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    s['note_team'], s['note_twin'] = note(home), note(home, repo = 'r-twin')
    s['names_differ'] = note_name(home) != note_name(home, 'r-twin')
    s['twin_status'] = brief(home.answer('protection', 'status', 'r-twin', '--unattended'))
    s['team_status'] = brief(home.answer('protection', 'status', 'r-team'))
    s['twin_in_the_window'] = routine(home, 'r-twin')
    s['note_team_after'] = note(home)
    (team / '_cmr.sealed.fpk').unlink()
    A.write(people / 'p2' / 'planted.md', PLANTED)
    s['team_try_1'], s['team_try_2'] = routine(home), routine(home)
    s['planted_sealed'], s['block'] = (people / 'p2' / 'planted.md.fpk').exists(), clear_block(team)
    (people / 'p2' / 'planted.md').unlink(missing_ok = True)       # the holder looked: the file is not the repository's
    s['team_word'] = routine(home, 'r-team', '--take_clear')
    s['note_end'] = note(home)
    return s


def test_two_folders_that_open_one_key_have_a_note_each(twins):
    s = twins
    assert s['twin_word']['rc'] == 0 and s['twin_routine']['rc'] == 0, (s['twin_word'], s['twin_routine'])
    assert s['note_team'] == 'NOTE list' and s['note_twin'] == 'NOTE none' and s['names_differ'], (s['note_team'], s['note_twin'])
    assert not s['twin_status']['status'].get('written_back_here'), 'status says of the twin that this machine wrote it back'
    assert s['team_status']['status'].get('written_back_here') is True, s['team_status']        # (said with no key)
    assert s['twin_in_the_window']['rc'] == 0, s['twin_in_the_window']
    assert s['note_team_after'] == 'NOTE list', 'the routine protect of the twin took the note of the other folder'
    for n in ('team_try_1', 'team_try_2'):
        assert s[n]['rc'] != 0 and 'take_clear' in s[n]['tail'], (n, s[n])
    assert s['planted_sealed'] is False and s['block'] == {}
    assert s['team_word']['rc'] == 0 and s['team_word']['sealed_only'] is True and s['note_end'] == 'NOTE none', s['team_word']


def test_a_second_folder_filled_with_copies_takes_nothing_from_the_note(tmp_path):
    """Somebody who holds no key writes TWO folders of the home: into another protected repository of the routine go
    the first one's key file, its list of before the unprotect and its UID line (copies: no key needed). The routine
    goes over that folder, then over the first one - its list removed, a file planted."""
    home, team, people = make(tmp_path)
    other = tmp_path / 'r-other'
    A.write(other / '_cmr.yaml', 'artifact: r-other,%s\ncategory: %s\n' % (OTHER_UID, A.REPO_CATEGORY))
    assert home.cx('repo', 'plug', str(other), '-q')[0] == 0 and home.cx('--reindex', '-q')[0] == 0
    assert home.cx('protection', 'protect', 'r-other', '--for=t-machine', '-q')[0] == 0      # a key of its own
    key_file, list_before = (team / '_cmr.protected.fpk').read_bytes(), (team / '_cmr.sealed.fpk').read_bytes()
    cmr = (team / '_cmr.yaml').read_text(encoding = 'utf-8')
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    (other / '_cmr.protected.fpk').write_bytes(key_file)
    (other / '_cmr.sealed.fpk').write_bytes(list_before)
    (other / '_cmr.yaml').write_text(cmr.replace('r-team,' + TEAM_UID, 'r-other,' + TEAM_UID), encoding = 'utf-8')
    routine(home, 'r-other')                              # (whatever it answers)
    assert note(home) == 'NOTE list', 'a protect of another folder took the note of this one'
    (team / '_cmr.sealed.fpk').unlink()
    A.write(people / 'p2' / 'planted.md', PLANTED)
    for n in (1, 2):
        t = routine(home)
        assert t['rc'] != 0 and 'take_clear' in t['tail'], ('try %d went on' % n, t)
    assert not (people / 'p2' / 'planted.md.fpk').exists() and clear_block(team) == {}


@pytest.fixture(scope = 'module')
def key_file_gone(tmp_path_factory):
    """In the window somebody who writes the folder takes the KEY FILE away and plants a file."""
    home, team, people = make(tmp_path_factory.mktemp('nokey'))
    s = {}
    planted, keyf = people / 'p2' / 'planted.md', team / '_cmr.protected.fpk'
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    keyf.unlink()
    A.write(planted, PLANTED)
    s['status'] = brief(home.answer('protection', 'status', 'r-team'))
    s['routine'] = routine(home)
    s['note_after_routine'] = note(home)
    s['for_alone'] = brief(home.answer('protection', 'protect', 'r-team', '--for=t-machine'))
    s['nothing_written'] = [(people / 'p2' / 'planted.md.fpk').exists(), clear_block(team), keyf.exists()]
    planted.unlink(missing_ok = True)                     # the holder looked: the file is not the repository's
    s['for_and_word'] = brief(home.answer('protection', 'protect', 'r-team', '--for=t-machine', '--take_clear'))
    s['note_end'], s['block_end'], s['key_file_end'] = note(home), clear_block(team), keyf.exists()
    return s


def test_a_key_file_taken_away_beside_a_note_that_stays(key_file_gone):
    s = key_file_gone
    assert s['status']['status'].get('written_back_here') is True, s['status']       # (no key is there to open)
    t = s['routine']
    assert t['rc'] != 0 and 'take_clear' in t['tail'] and '--for' in t['tail'] and 'key file' in t['tail'], t
    assert s['note_after_routine'] == 'NOTE no list'
    t = s['for_alone']
    assert t['rc'] != 0 and 'take_clear' in t['tail'], ('a new key was made for a folder whose note stays, on --for alone', t)
    assert s['nothing_written'] == [False, {}, False], s['nothing_written']
    t = s['for_and_word']
    assert t['rc'] == 0 and t['sealed_only'] is True and s['block_end'].get('sealed_only') and s['key_file_end'], (t, s['block_end'])
    assert s['note_end'] == 'NOTE none'


def test_to_ask_for_a_note_writes_nothing_into_the_home(tmp_path):
    """status asks for this machine's note of the folder, with no key: a home that keeps no pins yet gets no artifact
    for them by that."""
    home = A.Home(tmp_path / 'home')
    plain = tmp_path / 'r-plain'
    A.write(plain / '_cmr.yaml', 'artifact: r-plain,5f60718293a4b5c6\ncategory: %s\n' % A.REPO_CATEGORY)
    assert home.cx('repo', 'plug', str(plain), '-q')[0] == 0
    st = brief(home.answer('protection', 'status', 'r-plain'))
    assert st['rc'] == 0 and not st['status'].get('written_back_here'), st
    assert not list((pathlib.Path(home.path) / 'repos').glob('*/config/protection-pins')), 'status made the artifact of the pins'


def test_pins_and_notes_that_another_repository_brings_are_not_this_machines(tmp_path):
    """A plugged repository whose content somebody else writes brings a config of the pins' name, with a note for a
    copy of an open list - on a home that has no pins of its own (yet, or any more): it is never read."""
    home, team, people = make(tmp_path)
    own = pathlib.Path(home.path) / 'repos' / 'local' / 'config' / 'protection-pins'
    assert (own / 'data.json').is_file(), 'the pins of this home are not where this test looks for them'
    listf = team / '_cmr.sealed.fpk'
    assert home.answer('protection', 'unprotect', 'r-team', '--unattended')[0] == 0
    open_list = listf.read_bytes()
    assert home.answer('protection', 'protect', 'r-team', '--unattended')[0] == 0
    name = note_name(home)
    theirs = tmp_path / 'r-defs' / 'config' / 'protection-pins'
    shutil.copytree(own, theirs)
    meta = json.loads((theirs / '_cmeta.json').read_text(encoding = 'utf-8'))
    meta['artifact'] = 'protection-pins,7e6d5c4b3a291807'
    (theirs / '_cmeta.json').write_text(json.dumps(meta), encoding = 'utf-8')
    data = json.loads((theirs / 'data.json').read_text(encoding = 'utf-8'))
    assert data.get(TEAM_UID), 'the pins of this home do not hold the key\'s pin where this test looks for it'
    data['written-back-' + name] = '%s@%d' % (hashlib.sha256(open_list).hexdigest(), int(time.time()))
    (theirs / 'data.json').write_text(json.dumps(data), encoding = 'utf-8')
    shutil.rmtree(own)
    assert home.cx('--reindex', '-q')[0] == 0
    assert note(home) == 'NOTE none', 'the note of another repository\'s config is read as this machine\'s'
    A.block_out_by_hand(team)
    listf.write_bytes(open_list)
    p = brief(home.answer('protection', 'protect', 'r-team', '--unattended'))
    assert p['rc'] != 0 and 'no note' in p['tail'], p
    assert clear_block(team) == {}
