"""
A new repository key (cx protection rekey) whose command is CUT - the process ends at one step, as a process that is
killed ends: nothing that it began is finished or put right. What must hold, wherever it was cut:

- every file of the repository opens, for a new process of the machine, with the key that the key file in place
  seals - at once, with no command in between - and its clear content is byte for byte what it was;
- `status` says which key is in force and how many files wait;
- before the new key is in force, a second run goes on and ends the work - or, with --undo, takes all of it back: the
  folder is then byte for byte what it was before the first command;
- once the new key is in force, a second run puts the rest in place; --undo is refused (there is no way back to a key
  whose key file is no longer in place);
- at the end nothing of the work is left: not in the repository's folder, not in what the machine keeps.

The steps of a run, in their order (the names that the engine gives them: protected._rekey_move, _rekey_remove):

    begin          the folder of the work appears, with the key file of the new key in it
    twin  (N)      one sealed file after the other is sealed again, into that folder
    list           the sealed list under the new key (a sealed-only repository)
    plan           what was sealed again, written down
    flip           the key file of the new key takes the place of the one of before: THE NEW KEY IS IN FORCE
    pin            this machine's pin of the repository key is replaced
    place_list     the sealed list goes into its place (a sealed-only repository)
    place (N)      one file after the other goes into its place
    remove-before, remove-plan      the copy of the key file of before and the plan are taken away
    finish         the folder of the work is gone

Made-up names, throwaway keys of made-up machines. Every command is a process of its own, in a cMeta home of its own;
the repository is made once per story, and put back as it was before each cut.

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


M = _load('protected_rekey_story_cut', 'test_protected_rekey.py')

# The command in this process, cut at ONE step: `what` (a step of the list above), the `nth` time that step is
# reached, `when` - before the step is done, or right after it.
CUT = '''
import json, os, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
root, what, nth, when = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
reached = [0]


def end(moment):
    sys.stdout.write('CUT %s %s %d\\n' % (moment, what, nth))
    sys.stdout.flush()
    os._exit(9)


def cut(mine, fn):
    def run(*a, **k):
        hit = mine(*a, **k)
        reached[0] += bool(hit)
        if hit and reached[0] == nth and when == 'before':
            end('before')
        r = fn(*a, **k)
        if hit and reached[0] == nth and when == 'after':
            end('after')
        return r
    return run


pr._rekey_move = cut(lambda src, dst, step: step == what, pr._rekey_move)
pr._rekey_remove = cut(lambda path, step: 'remove-' + step == what, pr._rekey_remove)
pr.take_new_pin = cut(lambda *a, **k: what == 'pin', pr.take_new_pin)
pr.rekey_finish = cut(lambda *a, **k: what == 'finish', pr.rekey_finish)
r = cm.access({'category': 'protection', 'command': 'rekey', 'arg1': root, 'unattended': True, 'con': False})
print('NOT CUT ' + json.dumps({'return': r.get('return'), 'error': str(r.get('error') or '')[:400]}))
'''


class Story:
    """A repository made once (M.made), and put back as it was - with its home - before each cut."""

    def __init__(self, box, strict):
        self.box, self.strict = box, strict
        self.home, self.team, self.wrote = M.made(box, strict)
        self.first = M.reads(self.home, self.team)
        self.before = M.tree(self.team)
        self.files = len(self.first['clear'])
        self.keep('made')

    def keep(self, name):
        for folder in ('home', 'r-team'):
            shutil.rmtree(str(self.box / ('kept-%s-%s' % (name, folder))), ignore_errors = True)
            shutil.copytree(str(self.box / folder), str(self.box / ('kept-%s-%s' % (name, folder))))

    def back(self, name):
        for folder in ('home', 'r-team'):
            shutil.rmtree(str(self.box / folder))
            shutil.copytree(str(self.box / ('kept-%s-%s' % (name, folder))), str(self.box / folder))

    def cut(self, what, nth, when):
        self.back('made')
        rc, out = self.home.run(['-c', CUT, str(self.team), what, str(nth), when])
        assert rc == 9 and 'CUT %s %s %d' % (when, what, nth) in out, (what, nth, when, out[-900:])
        return M.reads(self.home, self.team)

    def reads_all(self, got, key_of_before, why):
        """Every file opens for a new process, to the bytes that it held - with the key of before, or with another."""
        assert got['key'] and got['not'] == 0 and got['clear'] == self.first['clear'], (why, got)
        assert (got['pin'] == self.first['pin']) == key_of_before, (why, got['pin'])

    def ended(self, why):
        """The work has ended: the new key in force, every file in its place, nothing of the work left."""
        got = M.reads(self.home, self.team)
        self.reads_all(got, False, why)
        now = M.tree(self.team)
        # (killed after its last step, with nothing left to go on with: the file of its lock lies there until the next
        # writer that takes its turn - no content)
        now.pop('_cmr.sealed.fpk.lock', None)
        sealed = [k for k in now if k.endswith('.fpk')]
        assert M.clear_of(now) == M.clear_of(self.before) and sorted(sealed) == sorted(k for k in self.before if k.endswith('.fpk')), why
        assert not [k for k in sealed if now[k] == self.before[k]], why
        assert M.at_rest(self.team) and got['state'] == '' and got['left'] == [] and got['noted'] == [], (why, got)
        assert not [w for w in ('not_opening', 'other_bytes', 'not_listed', 'gone') if got['status'].get(w)], (why, got['status'])
        if self.strict:
            assert got['list'] == {'serial': self.first['list']['serial'] + 1, 'files': self.files, 'artifacts': 2}, (why, got['list'])


def steps_before(story):
    """The cuts while the key of before is in force: (what, nth, when, what `status` says - None: nothing of a new key)."""
    n = story.files
    every = range(1, n + 1) if story.strict else (1, n)
    out = [('begin', 1, 'before', None), ('begin', 1, 'after', 'staging'), ('twin', 1, 'before', 'staging')]
    out += [('twin', i, 'after', 'staging') for i in every]
    out += [('list', 1, 'after', 'staging')] if story.strict else []
    out += [('plan', 1, 'before', 'staging'), ('flip', 1, 'before', 'staging')]
    return out


def steps_after(story):
    """The cuts once the new key is in force: (what, nth, when, what `status` says, how many files wait)."""
    n = story.files
    every = range(1, n + 1) if story.strict else (1, n)
    out = [('flip', 1, 'after', 'in force', n), ('pin', 1, 'before', 'in force', n), ('pin', 1, 'after', 'in force', n)]
    out += [('place_list', 1, 'before', 'in force', n), ('place_list', 1, 'after', 'in force', n)] if story.strict else []
    out += [('place', 1, 'before', 'in force', n)]
    out += [('place', i, 'after', 'in force', n - i) for i in every]
    out += [('remove-before', 1, 'after', 'in force', 0), ('remove-plan', 1, 'after', 'in force', 0), ('finish', 1, 'after', '', 0)]
    return out


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'not sealed-only'])
def test_cut_before_the_new_key_is_in_force_a_second_run_goes_on_or_takes_it_back(tmp_path, strict):
    story = Story(tmp_path, strict)
    home, team = story.home, story.team
    for what, nth, when, state in steps_before(story):
        why = '%s %d %s' % (what, nth, when)
        got = story.cut(what, nth, when)
        # the key of before is in force, and every file is read as it was
        story.reads_all(got, True, why)
        assert got['state'] == (state or '') and (got['left'] != []) == (state is None), (why, got['state'], got['left'])
        if state:
            assert got['status']['rekey'] == 'staging' and not got['status'].get('not_opening'), (why, got['status'])
            # nothing in place was touched: the folder is what it was, but for the folder of the work (and the lock
            # of the turn that the cut command held)
            now = M.tree(team)
            assert {k: v for k, v in now.items() if not k.startswith(M.WORK) and not k.endswith('.lock')} == story.before, why
        if what in ('begin', 'plan'):
            # the command `status`, with no key: which key is in force, how many files lie sealed again, what a begin left
            rc, a, out = home.answer('protection', 'status', 'r-team')
            says, st = M.A_line(out), a.get('status') or {}
            assert rc == 0 and st.get('rekey') == state and (st.get('rekey_left_behind') == 1) == (state is None), (why, out[-900:])
            assert ('is NOT in force' in says and '%d file(s) lie sealed again' % st['rekey_waiting'] in says and '--undo takes it back' in says) \
                if state else 'rekey left behind: 1 folder(s)' in says, (why, out[-900:])
        story.keep('cut')
        # ---- a second run goes on, and ends the work
        rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
        assert rc == 0 and a.get('rekey') == 'done' and a.get('resumed') == (state or False), (why, out[-900:])
        story.ended(why)
        # ---- or: taken back - byte for byte what it was before the first command
        story.back('cut')
        rc, a, out = home.answer('protection', 'rekey', 'r-team', '--undo')
        assert rc == 0 and a.get('undone') is bool(state) and a.get('left_behind') == [], (why, out[-900:])
        assert M.tree(team) == story.before, why
        got = M.reads(home, team)
        story.reads_all(got, True, why)
        assert got['state'] == '' and got['left'] == [] and got['noted'] == [], (why, got)


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'not sealed-only'])
def test_cut_once_the_new_key_is_in_force_every_file_opens_and_a_second_run_puts_the_rest_in_place(tmp_path, strict):
    story = Story(tmp_path, strict)
    home, team = story.home, story.team
    for what, nth, when, state, waiting in steps_after(story):
        why = '%s %d %s' % (what, nth, when)
        got = story.cut(what, nth, when)
        # the new key is in force: a new process of this machine opens every file with it, at once - also the files
        # that are not in their place yet
        story.reads_all(got, False, why)
        assert got['state'] == state, (why, got['state'])
        if state:
            assert got['status']['rekey'] == 'in force' and got['status']['rekey_waiting'] == waiting, (why, got['status'])
            assert not [w for w in ('not_opening', 'other_bytes', 'not_listed', 'gone') if got['status'].get(w)], (why, got['status'])
            if what == 'flip':
                rc, a, out = home.answer('protection', 'status', 'r-team')
                says = M.A_line(out)
                assert rc == 0 and a['status']['rekey_waiting'] == story.files and 'repository key: number 2' in says, (why, out[-900:])
                assert 'is IN FORCE for this repository, and the work is not finished: %d file(s)' % story.files in says, (why, out[-900:])
            # there is no way back
            rc, out = home.cx('protection', 'rekey', 'r-team', '--undo')
            assert rc != 0 and 'in force already' in M.A_line(out), (why, out[-600:])
            # a second run puts the rest in place
            rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
            assert rc == 0 and a.get('rekey') == 'done' and a.get('resumed') == 'in force', (why, out[-900:])
            assert a.get('placed') == waiting and a.get('key_number') == 2, (why, a)
        story.ended(why)
        # a holder's write goes on as before
        rc, out = home.cx('demo.person', 'add', 'r-team:p3', '--meta.name=Made Up p3', '-q', auto = True)
        assert rc == 0 and home.found('demo.person') == ['p1', 'p2', 'p3'], (why, out[-600:])


# One file of the repository written through the engine's reader, with the key that this machine opens.
WRITE = '''
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys(pr.machine_keys(cm))
with pr.open(sys.argv[1], 'wb') as h:
    h.write(sys.argv[2].encode('utf-8'))
print('WROTE')
'''


def test_a_file_that_came_while_the_command_was_cut_is_never_written_over(tmp_path):
    """A repository that is not sealed-only, and a program that writes its folder WITHOUT the engine between a command
    that was cut and the next one - a sync that brings a file. What lies in place is then not what was sealed again.
    Sealed by another holder under the key of before: the next command opens that key from the copy of its key file,
    which the work keeps till its end, and seals the file again as it is NOW. Bytes that open with no key: the place is
    left as it is and named, what was sealed again for it waits and is read, and goes there once somebody took the
    other out."""
    story = Story(tmp_path, False)
    home, team = story.home, story.team
    place = 'demo.person/p2/_desc.yaml'
    late, other = team / (place + '.fpk'), team / 'demo.person' / 'p1' / '_desc.yaml.fpk'
    # the file as another holder writes it, sealed for its place under the key of before
    rc, out = home.run(['-c', WRITE, str(team / place), 'about: written by another holder meanwhile'])
    assert 'WROTE' in out, out[-600:]
    newer, stray = late.read_bytes(), other.read_bytes()
    story.cut('flip', 1, 'after')
    late.write_bytes(newer)
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
    assert rc == 0 and a.get('rekey') == 'done' and a.get('late') == 1, out[-900:]
    got = M.reads(home, team)
    assert got['not'] == 0 and got['clear'] == dict(story.first['clear'], **{place: M.sha(b'about: written by another holder meanwhile')}), got
    assert M.at_rest(team) and got['noted'] == []
    # ---- bytes that open at this place with no key
    story.cut('flip', 1, 'after')
    late.write_bytes(stray)
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
    assert rc != 0 and a.get('rekey') == 'in force' and a.get('left') == {place: 'changed'}, out[-900:]
    assert late.read_bytes() == stray and 'take it out of the folder' in M.A_line(out), out[-900:]
    got = M.reads(home, team)
    # every other file is in its place; the one that was sealed again for this place still waits, and is read there
    assert got['state'] == 'in force' and got['status']['rekey_waiting'] == 1 and got['not'] == 0 and got['clear'] == story.first['clear'], got
    late.unlink()
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
    assert rc == 0 and a.get('rekey') == 'done' and a.get('placed') == 1 and a.get('back') == [place], out[-900:]
    story.ended('taken out')
