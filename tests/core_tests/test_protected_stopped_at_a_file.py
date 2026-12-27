"""
A sealing, or a writing back, that stops at a file: what the engine does, and what it says.

A file that goes away - or cannot be read or written - while `cx protection protect` seals a repository, or while
`cx protection unprotect` writes it back, ends the command in a sentence. The sentence says what happened and what
is known at that moment, and advises no way back:

- how many files the command sealed (or wrote back) before it stopped;
- while it seals: a clear file is removed only after its sealed file is written;
- while it writes back: a sealed file is removed only after its clear file is written, and `_cmr.yaml` is changed
  only after all of them (the command did not change it);
- for a sealed-only repository that has its sealed list: what the command sealed until it stopped IS named in the
  list - the engine names it there where it stops, so that nothing is left that no list names;
- for a first sealing of a sealed-only repository: its list is made at the end, and is not made;
- for a writing back in a sealed-only repository: its list still names what was written back as sealed (the
  refusals that the holder meets next name a writing back that stopped among the causes that clear files there can
  have).

What stops a command BEFORE a file is sealed or written back says that nothing was. A look that cannot read a file
AFTER a sealing that ended is a warning of its own, and the command goes on.

Made-up names, throwaway keys of made-up machines. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import pathlib

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = _load('protected_again_replayed_list_10', 'test_protected_again_replayed_list.py')
A = R.A

LIST_FILE = '_cmr.sealed.fpk'

# One command in this process, with ONE thing made to happen under it (`how`); what happened is said back ("fired").
#   gone        the file `victim` goes away right after the sealing has listed what it will do
#   in-the-way  a folder stands where a later clear file will be written back (made after the first file is back)
#   no-list     as "gone", and the sealed list cannot be written where the sealing stops
#   plan        the look that the sealing takes first cannot read a file
#   look        the look that follows a sealing that ended cannot read a file
#   vouched     the look that the writing back takes first cannot read a file
#   half        the clear file `victim` cannot be written whole while it is written back
#   status      the look of `status` cannot read a file
#   not-removed        the sealed file `victim` cannot be removed after its clear file is written back (once)
#   clear-not-removed  the clear file `victim` cannot be removed after its sealed file is put in place (once)
#   list-not-put       the sealed list cannot be put in place (its new bytes are written beside it by then)
#   not-a-file-error   the sealing meets, at the clear file `victim`, something that is no file error
#   turn               another thread of the process HAS the writer's turn of the repository `victim` (for real), and
#                      the engine waits 0.3 s for a lock
STOPPED = '''
import builtins
import json
import os
import sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
how, command, name, victim = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
fired = []
ending = []


def caller(depth = 2):
    return sys._getframe(depth).f_code.co_name


def held(*words):
    raise PermissionError(13, 'made up: another program has this file for itself', victim)


if how in ('gone', 'no-list'):
    real_plan = pr.plan

    def plan(root):
        items = real_plan(root)
        if caller() == 'seal_repository' and not fired:
            fired.append(len(items))
            os.remove(victim)                       # (the file went away between the list and its turn)
        return items

    pr.plan = plan
    if how == 'no-list':
        real_write = pr._write_list

        def write_list(row, key, L):
            if caller() == '_name_in_list':
                fired.append('list')
                held()
            return real_write(row, key, L)

        pr._write_list = write_list
elif how == 'in-the-way':
    real_remove = os.remove

    def remove(path, *more, **words):
        real_remove(path, *more, **words)
        if caller() == 'unseal_repository' and not fired:
            fired.append(1)
            os.makedirs(victim)                     # (a folder stands where a later clear file will be written)

    os.remove = remove
elif how == 'plan':
    real_plan = pr.plan

    def plan(root):
        if caller() == 'seal_repository':
            fired.append(1)
            held()
        return real_plan(root)

    pr.plan = plan
elif how == 'turn':
    import threading
    os.environ['CMETA_LOCK_TIMEOUT'] = '0.3'
    has_it, done = threading.Event(), threading.Event()

    def holder():
        with pr.turn(victim):
            has_it.set()
            done.wait(120)

    other = threading.Thread(target = holder, daemon = True)
    other.start()
    assert has_it.wait(30)
    fired.append(1)
    ending.append(lambda: (done.set(), other.join(30)))     # (the turn is given back: its lock's file goes with it)
elif how in ('look', 'status'):
    real_status = pr.status

    def status(*a, **k):
        if caller() == ('protect_' if how == 'look' else 'status_'):
            fired.append(1)
            held()
        return real_status(*a, **k)

    pr.status = status
elif how == 'vouched':
    real_vouched = pr.not_vouched

    def not_vouched(*a, **k):
        if caller() == 'unseal_repository':
            fired.append(1)
            held()
        return real_vouched(*a, **k)

    pr.not_vouched = not_vouched
elif how == 'half':
    class Half:
        """The clear file `victim`, opened to be written back: half of it is written, then the disk says no."""

        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *x):
            self.f.close()
            return False

        def write(self, data):
            self.f.write(data[:len(data) // 2])
            self.f.flush()
            fired.append(1)
            raise OSError(28, 'made up: no space left on the device', victim)

    class Builtins:
        def __getattr__(self, word):
            return getattr(builtins, word)

        def open(self, path, mode = 'r', *a, **k):
            f = builtins.open(path, mode, *a, **k)
            if os.path.normcase(os.path.abspath(str(path))) == os.path.normcase(os.path.abspath(victim)) and 'x' in mode:
                return Half(f)
            return f

    pr.builtins = Builtins()

elif how in ('not-removed', 'clear-not-removed'):
    real_remove = os.remove

    def remove(path, *more, **words):
        if not fired and caller() == ('unseal_repository' if how == 'not-removed' else 'seal_repository') and \
                os.path.normcase(os.path.abspath(str(path))) == os.path.normcase(os.path.abspath(victim)):
            fired.append(1)
            held()                                  # (another program reads that file at this moment)
        return real_remove(path, *more, **words)

    os.remove = remove
elif how == 'list-not-put':
    real_replace = os.replace

    def replace(src, dst, *more, **words):
        if os.path.basename(str(dst)) == '_cmr.sealed.fpk':
            fired.append(1)
            held()                                  # (a reader has the list open: it cannot be replaced)
        return real_replace(src, dst, *more, **words)

    os.replace = replace
elif how == 'not-a-file-error':
    class Builtins:
        def __getattr__(self, word):
            return getattr(builtins, word)

        def open(self, path, mode = 'r', *a, **k):
            if caller() == 'seal_repository' and os.path.normcase(os.path.abspath(str(path))) == os.path.normcase(os.path.abspath(victim)):
                fired.append(1)
                raise ValueError('made up: not a file error')
            return builtins.open(path, mode, *a, **k)

    pr.builtins = Builtins()

request = {'category': 'protection', 'command': command, 'arg1': name, 'unattended': True, 'con': False}
request.update(json.loads(sys.argv[5]) if len(sys.argv) > 5 else {})
try:
    r = cm.access(request)
    out = {'rc': r.get('return', -1), 'error': str(r.get('error') or ''), 'raised': '',
           'looked': r.get('looked'), 'sealed_now': r.get('sealed_now')}
except BaseException as x:
    out = {'rc': -9, 'error': '', 'raised': type(x).__name__ + ': ' + str(x)[:200]}
for end in ending:
    end()
out['fired'] = fired
sys.stdout.write('STOPPED ' + json.dumps(out))
'''


def told(home, how, command, victim, **words):
    out = home.run(['-c', STOPPED, how, command, 'r-team', str(victim), json.dumps(words)])[1]
    assert 'STOPPED ' in out, out[-800:]
    a = json.loads(out[out.index('STOPPED ') + 8:].strip().splitlines()[0])
    assert a['fired'], ('the story did not happen', a)
    assert a['raised'] == '', a
    return a


def names_of(folder):
    return sorted(str(p.relative_to(folder)).replace('\\', '/') for p in pathlib.Path(folder).rglob('*') if p.is_file())


def counts(home):
    rc, st, out = home.answer('protection', 'status', 'r-team', '--unattended')
    assert rc == 0, out[-600:]
    return st.get('status') or {}


def counted(home, word):
    n = counts(home).get(word) or 0
    return len(n) if isinstance(n, (list, dict)) else int(n)


def no_advice(error):
    """A sentence of a stop advises no way back: it names no next command but `status`, and never the list's file."""
    for word in ('aside', 'take_clear', 'again', LIST_FILE, 'cx protection protect', 'cx protection unprotect'):
        assert word not in error, (word, error)


# ------------------------------------------------------------------ a sealing that stops at a file

@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_a_sealing_that_stops_at_a_file_says_what_happened_and_leaves_nothing_that_no_list_names(tmp_path, strict):
    home, team, people = R.make(tmp_path, strict = strict)
    assert (team / LIST_FILE).is_file() == strict
    # two files that wait in clear, written by a program without the key; the second one goes away under the sealing
    A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    A.write(people / 'p1' / 'b-second.txt', 'written in clear by a program, and gone a moment later\n')
    before = names_of(team)

    a = told(home, 'gone', 'protect', people / 'p1' / 'b-second.txt', **({'take_clear': True} if strict else {}))
    assert a['fired'][0] >= 2 and a['rc'] > 0, a                # (the loop had both files in its list)
    for said in ('the command stopped at a file that could not be read or written (FileNotFoundError', 'b-second.txt',
                 'after it sealed 1 file(s)', 'A clear file is removed only after its sealed file is written',
                 'cx protection status r-team --open counts'):
        assert said in a['error'], (said, a)
    assert ('What it sealed is named in the sealed list of the repository' in a['error']) == strict, a
    assert 'could not be written' not in a['error'] and 'is not made' not in a['error'], a
    no_advice(a['error'])

    # what the sentence claims: a clear file is removed only after its sealed file is written
    after = names_of(team)
    for name in before:
        if name not in after and not name.endswith('b-second.txt'):
            assert name + '.fpk' in after, (name, after)
    assert 'demo.person/p1/a-first.txt.fpk' in after and 'demo.person/p1/a-first.txt' not in after, after
    assert not [n for n in after if '.tmp-' in n], after       # (nothing of the file in progress is left behind)
    # ... status counts, and - a sealed-only repository - what the command sealed IS named in the list: it is read
    st = counts(home)
    if strict:
        assert not st.get('not_listed') and not st.get('other_bytes') and not st.get('gone'), st
    assert home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1

    # (not said by the sentence, and so: the routine command after the stop finds nothing odd)
    assert R.routine(home)['rc'] == 0
    assert home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'
    assert counted(home, 'not_listed') == 0


@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_a_sealed_file_that_cannot_be_put_in_its_place_leaves_nothing_half_done(tmp_path, strict):
    """No hook: a FOLDER stands where the sealed file of the second clear file will be put (whoever writes the folder
    can make one). The sealed bytes are written beside it, and cannot be put in place."""
    home, team, people = R.make(tmp_path, strict = strict)
    A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    A.write(people / 'p1' / 'b-second.txt', 'written in clear by a program\n')
    (people / 'p1' / 'b-second.txt.fpk').mkdir()

    rc, a, out = home.answer('protection', 'protect', 'r-team', '--unattended', *(['--take_clear'] if strict else []))
    error = str(a.get('error') or '')
    assert rc > 0 and 'the command stopped at a file that could not be read or written (' in error, out[-800:]
    assert 'b-second.txt' in error and 'after it sealed 1 file(s)' in error, error      # (the story happened: at that file, after the first)
    assert ('What it sealed is named in the sealed list of the repository' in error) == strict, error
    no_advice(error)

    after = names_of(team)
    assert not [n for n in after if '.tmp-' in n], after                # the sealed bytes of the file in progress are not left behind
    assert 'demo.person/p1/b-second.txt' in after                        # its clear file is not removed: no sealed file was written for it
    assert 'demo.person/p1/a-first.txt.fpk' in after and 'demo.person/p1/a-first.txt' not in after, after
    st = counts(home)
    if strict:
        # the list names what was put in place, and nothing that was not
        assert not st.get('not_listed') and not st.get('other_bytes') and not st.get('gone'), st
    assert home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1

    # the folder taken away, the same command again: done
    (people / 'p1' / 'b-second.txt.fpk').rmdir()
    rc, a, out = home.answer('protection', 'protect', 'r-team', '--unattended', *(['--take_clear'] if strict else []))
    assert rc == 0, out[-600:]
    assert home.read(people / 'p1' / 'b-second.txt') == 'READ written in clear by a program\n'
    st = counts(home)
    assert not st.get('waiting') and not st.get('not_listed'), st


def test_where_the_list_cannot_be_written_at_the_stop_the_sentence_says_that_no_list_names_it(tmp_path):
    """The rare second failure: the sealing stops at a file, and the list cannot be written either. What the command
    sealed is then named by no list - status counts it - and the sentence says exactly that."""
    home, team, people = R.make(tmp_path, strict = True)
    A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    A.write(people / 'p1' / 'b-second.txt', 'written in clear by a program, and gone a moment later\n')

    a = told(home, 'no-list', 'protect', people / 'p1' / 'b-second.txt', take_clear = True)
    assert 'list' in a['fired'] and a['rc'] > 0, a
    assert 'after it sealed 1 file(s)' in a['error'], a
    assert 'The sealed list of the repository could not be written: what this command sealed is not named by it' in a['error'], a
    assert 'What it sealed is named' not in a['error'], a
    no_advice(a['error'])
    assert counted(home, 'not_listed') == 1
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1    # (what the list named before is read as before)

    # Not said by the sentence - what follows, as it was before this sentence was there: what no list names is read
    # by nobody, and protect does not take it (with or without the word) ...
    assert home.read(people / 'p1' / 'a-first.txt') == 'MISSING'
    for words in ([], ['--take_clear']):
        rc, again, out = home.answer('protection', 'protect', 'r-team', '--unattended', *words)
        assert rc == 0 and counted(home, 'not_listed') == 1 and home.read(people / 'p1' / 'a-first.txt') == 'MISSING', (words, out[-600:])
    # ... the list is made anew from what the folder holds on the holder's word alone: with the list file taken out
    # of the folder, protect refuses, says so and asks for the word; with it, everything that opens with the key is read
    (team / LIST_FILE).replace(tmp_path / 'the-list-taken-out')
    rc, again, out = home.answer('protection', 'protect', 'r-team', '--unattended')
    assert rc != 0 and 'no sealed list is in the folder now' in str(again.get('error')) and '--take_clear' in str(again.get('error')), out[-600:]
    rc, anew, out = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert rc == 0 and counted(home, 'not_listed') == 0, out[-600:]
    assert home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


def test_what_stops_a_sealing_before_a_file_is_sealed_says_that_nothing_is_sealed(tmp_path):
    home, team, people = R.make(tmp_path, strict = True)
    A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    before = {n: (team / n).read_bytes() for n in names_of(team)}

    a = told(home, 'plan', 'protect', people / 'p1' / 'a-first.txt', take_clear = True)
    assert a['rc'] > 0, a
    assert 'a file of the repository could not be read at this moment (PermissionError' in a['error'], a
    assert 'nothing is sealed by this command' in a['error'] and 'the command stopped' not in a['error'], a
    no_advice(a['error'])
    assert {n: (team / n).read_bytes() for n in names_of(team)} == before


@pytest.mark.parametrize('waits', [True, False], ids = ['a file waits', 'nothing to seal'])
def test_a_look_that_cannot_read_a_file_after_a_sealing_that_ended_does_not_say_that_the_sealing_stopped(tmp_path, waits):
    """Another program has a sealed file for itself at the moment of the look that follows the sealing. The sealing
    ENDED: the command answers 0, says that its counts are not known, and what it sealed is read."""
    home, team, people = R.make(tmp_path, strict = True)
    if waits:
        A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')

    a = told(home, 'look', 'protect', people / 'p1' / '_desc.yaml.fpk', **({'take_clear': True} if waits else {}))
    assert a['rc'] == 0 and a['error'] == '', a
    assert a['looked'] is False and a['sealed_now'] == (1 if waits else 0), a
    assert counted(home, 'not_listed') == 0 and counted(home, 'waiting') == 0
    if waits:
        assert home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


def test_status_that_cannot_read_a_file_says_so(tmp_path):
    home, team, people = R.make(tmp_path, strict = True)
    a = told(home, 'status', 'status', people / 'p1' / '_desc.yaml.fpk')
    assert a['rc'] > 0, a
    assert 'a file of the repository could not be read at this moment (PermissionError' in a['error'], a
    assert 'nothing is said of it' in a['error'], a


# ------------------------------------------------------------------ a FIRST sealing that stops

def not_sealed_yet(box):
    """The home and the repository of R.make, before its first `protect`: two made-up people in clear, the key of a
    made-up machine."""
    home = A.Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    defs, team = box / 'r-defs', box / 'r-team'
    A.write(defs / '_cmr.yaml', 'artifact: r-defs,0a1b2c3d4e5f6071\ncategory: %s\n' % A.REPO_CATEGORY)
    A.write(team / '_cmr.yaml', 'artifact: r-team,%s\ncategory: %s\n' % (R.TEAM_UID, A.REPO_CATEGORY))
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
    A.write(people / 'p1' / '_desc.yaml', R.V1)
    A.write(people / 'p2' / '_desc.yaml', 'about: another made-up person\n')
    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]
    return home, team, people


@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_a_first_sealing_that_stops_says_that_its_list_is_not_made(tmp_path, strict):
    home, team, people = not_sealed_yet(tmp_path)
    A.write(people / 'p2' / 'z-last.txt', 'a file that goes away under the first sealing\n')

    words = {'for': 't-machine'}
    if strict:
        words['sealed_only'] = True
    a = told(home, 'gone', 'protect', people / 'p2' / 'z-last.txt', **words)
    assert a['rc'] > 0 and 'the command stopped at a file that could not be read or written' in a['error'], a
    assert 'z-last.txt' in a['error'] and 'cx protection status r-team --open counts' in a['error'], a
    assert ('is made at the end of such a sealing: it is not made' in a['error']) == strict, a
    assert 'What it sealed is named' not in a['error'], a
    no_advice(a['error'])
    assert not (team / LIST_FILE).exists()                  # (as the sentence says for a sealed-only repository)
    assert not [n for n in names_of(team) if '.tmp-' in n]

    # Not said by the sentence - what the commands that follow answer, as they did before this sentence was there:
    if strict:
        # nothing of the repository is read without its list; the same command again refuses and names what it
        # needs itself; with that word the list is made from what the folder holds, and everything is read
        said = home.read(people / 'p1' / '_desc.yaml')      # (a sealed-only repository of this machine without its list: said)
        assert said.endswith('MISSING') and 'stays locked - its sealed list' in said, said[-400:]
        rc, again, out = home.answer('protection', 'protect', 'r-team', '--unattended')
        assert rc != 0 and '--take_clear' in str(again.get('error') or out), out[-600:]
        rc, anew, out = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
        assert rc == 0, out[-600:]
        assert (team / LIST_FILE).is_file() and counted(home, 'not_listed') == 0
    else:
        rc, again, out = home.answer('protection', 'protect', 'r-team', '--unattended')
        assert rc == 0, out[-600:]
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
    assert home.read(people / 'p2' / '_desc.yaml') == 'READ about: another made-up person\n'


# ------------------------------------------------------------------ a writing back that stops at a file

@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_a_writing_back_that_stops_at_a_file_says_what_happened(tmp_path, strict):
    home, team, people = R.make(tmp_path, strict = strict)
    before = names_of(team)
    assert len([n for n in before if n.endswith('_desc.yaml.fpk')]) == 2, before

    a = told(home, 'in-the-way', 'unprotect', people / 'p2' / '_desc.yaml')
    assert a['rc'] > 0, a
    for said in ('the command stopped at a file that could not be read or written (', 'back in clear',
                 'A sealed file is removed only after its clear file is written',
                 '_cmr.yaml is changed only after all of them: this command did not change it',
                 'cx protection status r-team --open counts'):
        assert said in a['error'], (said, a)
    assert 'after it wrote 0 file(s)' not in a['error'] and 'could not be written to say so' not in a['error'], a
    no_advice(a['error'])

    # what the sentence claims: a sealed file is removed only after its clear file is written ...
    after = names_of(team)
    for name in before:
        if name.endswith('.fpk') and name not in after and not name.startswith('_cmr.'):
            assert name[:-4] in after or name.endswith('_cmeta.sealed.fpk'), (name, after)
    assert 'demo.person/p2/_desc.yaml.fpk' in after, after           # (the one that could not be written back is still sealed)
    # ... and _cmr.yaml is not changed (it says that the repository is protected, as before); status counts
    assert A.block_of(team), 'the block "protected:" is gone'
    counts(home)

    def again(*words):
        rc, a, out = home.answer('protection', *words)
        return {'rc': rc, 'error': str(a.get('error') or ''), 'out': out}

    (people / 'p2' / '_desc.yaml').rmdir()                           # (what stood in the way is taken away)
    if not strict:
        assert 'still names what was written back as sealed' not in a['error'], a
        assert again('unprotect', 'r-team', '--unattended')['rc'] == 0          # the same command, once more: done
    else:
        # A sealed-only repository: what was written back waits in clear, and its list still names it as sealed -
        # the sentence says so, and the refusals that the holder meets next name this cause among those that such
        # files can have (they are the holder's own, and by now the only, copies)
        assert 'The sealed list of this sealed-only repository still names what was written back as sealed' in a['error'], a
        u = again('unprotect', 'r-team', '--unattended')
        assert u['rc'] > 0 and 'left by a command of a holder that stopped at a file' in u['error'], u
        p = again('protect', 'r-team', '--unattended')
        assert p['rc'] > 0 and 'by a writing back of this repository that stopped (unprotect)' in p['error'], p
        # the way that this refusal names, and then the writing back: done
        assert again('protect', 'r-team', '--unattended', '--take_clear')['rc'] == 0
        assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1
        assert again('unprotect', 'r-team', '--unattended')['rc'] == 0
    assert not A.block_of(team) and not [n for n in names_of(team) if n.endswith('.fpk') and not n.startswith('_cmr.')], names_of(team)
    assert (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1
    assert (people / 'p2' / '_desc.yaml').read_text(encoding = 'utf-8') == 'about: another made-up person\n'


def test_a_clear_file_that_is_not_written_whole_is_not_left_behind(tmp_path):
    """The disk says no in the middle of a clear file: the half that was written is taken away again, and its sealed
    file stays - the file is as it was before the command."""
    home, team, people = R.make(tmp_path, strict = False)
    sealed = (people / 'p2' / '_desc.yaml.fpk').read_bytes()

    a = told(home, 'half', 'unprotect', people / 'p2' / '_desc.yaml')
    assert a['rc'] > 0 and 'the command stopped at a file that could not be read or written (' in a['error'], a
    assert 'no space left' in a['error'], a
    assert not (people / 'p2' / '_desc.yaml').exists()
    assert (people / 'p2' / '_desc.yaml.fpk').read_bytes() == sealed
    assert home.read(people / 'p2' / '_desc.yaml') == 'READ about: another made-up person\n'


def test_what_stops_a_writing_back_before_a_file_is_written_says_that_nothing_is_written_back(tmp_path):
    home, team, people = R.make(tmp_path, strict = True)
    before = {n: (team / n).read_bytes() for n in names_of(team)}

    a = told(home, 'vouched', 'unprotect', people / 'p1' / '_desc.yaml.fpk')
    assert a['rc'] > 0, a
    assert 'a file of the repository could not be read at this moment (PermissionError' in a['error'], a
    assert 'nothing is written back' in a['error'] and 'the command stopped' not in a['error'], a
    no_advice(a['error'])
    assert {n: (team / n).read_bytes() for n in names_of(team)} == before


# ------------------------------------------------------------------ what a command counts, and what it leaves

@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'sealed-only'])
def test_a_stop_after_the_sealed_file_is_in_place_counts_that_file(tmp_path, strict):
    """The clear file cannot be removed after its sealed file is put in place (another program reads it at that
    moment): the file is sealed by the command - counted, and named in the sealed list."""
    home, team, people = R.make(tmp_path, strict = strict)
    A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    A.write(people / 'p1' / 'b-second.txt', 'written in clear by a program\n')

    a = told(home, 'clear-not-removed', 'protect', people / 'p1' / 'a-first.txt', **({'take_clear': True} if strict else {}))
    assert a['rc'] > 0 and 'the command stopped at a file that could not be read or written (PermissionError' in a['error'], a
    assert 'after it sealed 1 file(s)' in a['error'], a
    assert ('What it sealed is named in the sealed list of the repository' in a['error']) == strict, a
    no_advice(a['error'])
    after = names_of(team)
    assert 'demo.person/p1/a-first.txt.fpk' in after and 'demo.person/p1/a-first.txt' in after, after
    assert 'demo.person/p1/b-second.txt.fpk' not in after and not [n for n in after if '.tmp-' in n], after
    if strict:
        assert counted(home, 'not_listed') == 0

    # the same command again: done
    rc, again, out = home.answer('protection', 'protect', 'r-team', '--unattended', *(['--take_clear'] if strict else []))
    assert rc == 0, out[-600:]
    assert home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'
    assert home.read(people / 'p1' / 'b-second.txt') == 'READ written in clear by a program\n'
    st = counts(home)
    assert not st.get('waiting') and not st.get('not_listed'), st


def test_a_writing_back_that_could_not_remove_a_sealed_file_says_so_and_the_same_command_again_goes_on(tmp_path):
    """A sealed file cannot be removed after its clear file is written (another program reads it at that moment): the
    clear file is whole beside its sealed file. The same command again finds that the clear file IS its sealed file,
    byte for byte, and has only the removal left."""
    home, team, people = R.make(tmp_path, strict = False)
    before = names_of(team)

    a = told(home, 'not-removed', 'unprotect', people / 'p1' / '_desc.yaml.fpk')
    assert a['rc'] > 0, a
    for said in ('the command stopped at a file that could not be read or written (PermissionError', '_desc.yaml.fpk',
                 'A sealed file is removed only after its clear file is written',
                 '_cmr.yaml is changed only after all of them: this command did not change it'):
        assert said in a['error'], (said, a)
    no_advice(a['error'])
    after = names_of(team)
    assert 'demo.person/p1/_desc.yaml' in after and 'demo.person/p1/_desc.yaml.fpk' in after, after
    assert (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1 and A.block_of(team)
    # the count: what is back in clear, whole - the sealed files that are gone, and that one
    gone = [n for n in before if n.endswith('.fpk') and n not in after]
    assert 'after it wrote %d file(s) back in clear' % (len(gone) + 1) in a['error'], (gone, a)

    # the same command again: done
    rc, again, out = home.answer('protection', 'unprotect', 'r-team', '--unattended')
    assert rc == 0, out[-600:]
    assert not A.block_of(team) and not [n for n in names_of(team) if n.endswith('.fpk') and not n.startswith('_cmr.')], names_of(team)
    assert (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1
    assert (people / 'p2' / '_desc.yaml').read_text(encoding = 'utf-8') == 'about: another made-up person\n'


def test_a_list_that_cannot_be_put_in_place_at_the_end_of_a_sealing_leaves_nothing_of_its_own(tmp_path):
    """Everything is sealed, and the sealed list cannot be put in place - another program has it open at that moment.
    The sentence says that; the list's own temporary file is not left in the folder, where it would count as a
    clear file that waits."""
    home, team, people = R.make(tmp_path, strict = True)
    A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')

    a = told(home, 'list-not-put', 'protect', people / 'p1' / 'a-first.txt', take_clear = True)
    assert a['rc'] > 0 and 'after it sealed 1 file(s)' in a['error'], a
    assert 'The sealed list of the repository could not be written: what this command sealed is not named by it' in a['error'], a
    no_advice(a['error'])
    assert not [n for n in names_of(team) if '.tmp-' in n], names_of(team)
    st = counts(home)
    assert not st.get('waiting') and counted(home, 'not_listed') == 1, st
    # (not said by the sentence: the routine command after it finds nothing that waits)
    assert R.routine(home)['rc'] == 0 and counted(home, 'not_listed') == 1


def test_a_writing_back_whose_list_cannot_say_so_says_that_every_file_is_written_back(tmp_path):
    home, team, people = R.make(tmp_path, strict = True)

    a = told(home, 'list-not-put', 'unprotect', people / 'p1' / '_desc.yaml')
    assert a['rc'] > 0 and 'after it wrote 4 file(s) back in clear' in a['error'], a
    assert 'Every file is written back; the sealed list of the repository could not be written to say so' in a['error'], a
    assert 'still names what was written back as sealed' not in a['error'], a
    no_advice(a['error'])
    names = names_of(team)
    assert not [n for n in names if '.tmp-' in n] and not [n for n in names if n.endswith('.fpk') and not n.startswith('_cmr.')], names
    assert A.block_of(team) and (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1

    # (not said by the sentence: the list still names every file as sealed, so both commands refuse, and name a
    # writing back that stopped among the causes; on the holder's word everything is sealed again)
    rc, u, out = home.answer('protection', 'unprotect', 'r-team', '--unattended')
    assert rc != 0 and 'left by a command of a holder that stopped at a file' in str(u.get('error')), out[-600:]
    rc, p, out = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert rc == 0, out[-600:]
    assert home.read(people / 'p1' / '_desc.yaml') == 'READ ' + R.V1


def test_a_stop_that_is_no_file_error_is_said_as_that_and_names_what_was_sealed(tmp_path):
    home, team, people = R.make(tmp_path, strict = True)
    A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    A.write(people / 'p1' / 'b-second.txt', 'written in clear by a program\n')

    a = told(home, 'not-a-file-error', 'protect', people / 'p1' / 'b-second.txt', take_clear = True)
    assert a['rc'] > 0 and ('the command stopped (ValueError: made up: not a file error; the file it was at: '
                            "'demo.person/p1/b-second.txt'), after it sealed 1 file(s)") in a['error'], a
    assert 'could not be read or written' not in a['error'], a
    assert 'What it sealed is named in the sealed list of the repository' in a['error'], a
    no_advice(a['error'])
    assert counted(home, 'not_listed') == 0
    assert home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'


@pytest.mark.parametrize('then', ['unprotect', 'protect'])
def test_in_a_sealed_only_repository_a_stop_that_left_one_clear_file_beside_its_sealed_file(tmp_path, then):
    """A sealed-only repository; the writing back stops at the removal of its FIRST sealed file - a plain file whose
    name sorts before its artifact's meta -, so all that it leaves in clear is that one file, beside its own sealed
    file. `unprotect` has only that removal left, there too, and goes on; `protect` refuses, names a writing back
    that stopped among the causes, and takes the file on the holder's word."""
    home, team, people = R.make(tmp_path, strict = True)
    A.write(people / 'p1' / 'A-note.txt', 'a note whose name sorts before the meta\n')
    rc, sealed, out = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert rc == 0, out[-600:]

    a = told(home, 'not-removed', 'unprotect', people / 'p1' / 'A-note.txt.fpk')
    assert a['rc'] > 0 and 'after it wrote 1 file(s) back in clear' in a['error'], a
    assert 'The sealed list of this sealed-only repository still names what was written back as sealed' in a['error'], a
    no_advice(a['error'])
    after = names_of(team)
    in_clear = [n for n in after if not n.endswith('.fpk') and not n.startswith('_cmr.') and '/_cmeta.' not in n and n != '.gitattributes']
    assert in_clear == ['demo.person/p1/A-note.txt'] and 'demo.person/p1/A-note.txt.fpk' in after, after
    st = counts(home)
    assert st.get('clear_beside_sealed') == 1 and not st.get('waiting') and not st.get('meta_waiting'), st

    if then == 'unprotect':
        rc, u, out = home.answer('protection', 'unprotect', 'r-team', '--unattended')
        assert rc == 0, out[-600:]
        assert not A.block_of(team) and not [n for n in names_of(team) if n.endswith('.fpk') and not n.startswith('_cmr.')], names_of(team)
        assert (people / 'p1' / 'A-note.txt').read_text(encoding = 'utf-8') == 'a note whose name sorts before the meta\n'
        assert (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1
    else:
        rc, p, out = home.answer('protection', 'protect', 'r-team', '--unattended')
        assert rc != 0 and 'by a writing back of this repository that stopped (unprotect)' in str(p.get('error')), out[-600:]
        rc, p, out = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
        assert rc == 0, out[-600:]
        assert home.read(people / 'p1' / 'A-note.txt') == 'READ a note whose name sorts before the meta\n'
        st = counts(home)
        assert not st.get('clear_beside_sealed') and not st.get('waiting') and not st.get('not_listed'), st


def test_a_writing_back_says_apart_what_it_found_written_back_already(tmp_path):
    """A writing back that stopped left one clear file beside its sealed file. The next one finds it, removes that
    sealed file, and stops at another file: its sentence counts what it wrote itself, and says apart the file that
    it found written back already. The command after that ends the writing back."""
    home, team, people = R.make(tmp_path, strict = False)
    a = told(home, 'not-removed', 'unprotect', people / 'p1' / '_desc.yaml.fpk')
    assert a['rc'] > 0 and 'which it found written back already' not in a['error'], a
    before = names_of(team)

    b = told(home, 'not-removed', 'unprotect', people / 'p2' / '_desc.yaml.fpk')
    assert b['rc'] > 0, b
    after = names_of(team)
    assert 'demo.person/p1/_desc.yaml.fpk' not in after and 'demo.person/p2/_desc.yaml.fpk' in after, after
    # the sealed files that this command removed: the one that it found written back, and those that it wrote back
    # before it stopped; the file that it stopped at is written back too, with its sealed file still beside it
    gone = [n for n in before if n.endswith('.fpk') and n not in after]
    assert ('after it wrote %d file(s) back in clear (and removed the sealed file of 1 more, which it found written '
            'back already). A sealed file is removed only after' % len(gone)) in b['error'], (gone, b)
    no_advice(b['error'])

    rc, again, out = home.answer('protection', 'unprotect', 'r-team', '--unattended')
    assert rc == 0, out[-600:]
    assert not A.block_of(team) and not [n for n in names_of(team) if n.endswith('.fpk') and not n.startswith('_cmr.')], names_of(team)
    assert (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1


# ------------------------------------------------------------------ a name of somebody's choice; a found file alone

def test_a_name_that_somebody_chose_is_said_in_quotes_in_the_sentence_of_a_stop(tmp_path):
    """A file's name is the word of whoever writes the folder. The sentence of a stop says it in quotes, as a file
    error says a path: here a name that tries to say a count and a sentence of the command."""
    home, team, people = R.make(tmp_path, strict = True)
    name = 'x), after it sealed 7 file(s). What it sealed is named in the sealed list of the repository. (y'
    A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    A.write(people / 'p1' / name, 'written in clear by somebody\n')

    a = told(home, 'not-a-file-error', 'protect', people / 'p1' / name, take_clear = True)
    said = 'the command stopped (ValueError: made up: not a file error; the file it was at: %r), after it sealed 1 file(s). ' \
        % ('demo.person/p1/' + name)
    assert a['rc'] > 0 and said in a['error'], a
    # (the name's own words stand inside the quotes; what the command says of itself comes after them)
    assert a['error'].index('after it sealed 7 file(s)') < a['error'].index("(y')") < a['error'].index('after it sealed 1 file(s)'), a
    no_advice(a['error'])
    assert counted(home, 'not_listed') == 0
    assert home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'


def test_a_writing_back_that_found_a_file_and_wrote_none_still_says_what_the_list_names(tmp_path):
    """A sealed-only repository. A writing back stopped and left one clear file beside its sealed file; the next one
    finds it, removes that sealed file, and stops before it wrote a file itself. Its sentence says 0 files, says the
    found one apart - and says that the list still names what was written back as sealed: the found file is that."""
    home, team, people = R.make(tmp_path, strict = True)
    A.write(people / 'p1' / 'A-note.txt', 'a note whose name sorts before the meta\n')
    A.write(people / 'p1' / 'B-note.txt', 'another note whose name sorts before the meta\n')
    rc, sealed, out = home.answer('protection', 'protect', 'r-team', '--unattended', '--take_clear')
    assert rc == 0, out[-600:]
    a = told(home, 'not-removed', 'unprotect', people / 'p1' / 'A-note.txt.fpk')
    assert a['rc'] > 0 and 'after it wrote 1 file(s) back in clear. A sealed file is removed only after' in a['error'], a

    b = told(home, 'in-the-way', 'unprotect', people / 'p1' / 'B-note.txt')
    assert b['rc'] > 0 and ('after it wrote 0 file(s) back in clear (and removed the sealed file of 1 more, which it found '
                            'written back already). A sealed file is removed only after') in b['error'], b
    assert 'The sealed list of this sealed-only repository still names what was written back as sealed.' in b['error'], b
    no_advice(b['error'])
    after = names_of(team)
    assert 'demo.person/p1/A-note.txt' in after and 'demo.person/p1/A-note.txt.fpk' not in after, after
    assert 'demo.person/p1/B-note.txt.fpk' in after and (people / 'p1' / 'B-note.txt').is_dir(), after
    in_clear = [n for n in after if not n.endswith('.fpk') and not n.startswith('_cmr.') and '/_cmeta.' not in n and n != '.gitattributes']
    assert in_clear == ['demo.person/p1/A-note.txt'], after              # (the found file alone is in clear)


def test_a_file_that_a_run_sealed_again_whose_list_cannot_be_put_in_place_is_read_by_nobody(tmp_path):
    """A program wrote a new version of a file that has a sealed file; the run seals it and cannot put its list in
    place. The list still names that place with the bytes of before: `status` counts the file as `other_bytes`, and
    not as `not_listed`; nobody reads it - neither the new version nor the one of before -, and `protect` does not
    take it, with or without the word."""
    home, team, people = R.make(tmp_path, strict = True)
    A.write(people / 'p1' / '_desc.yaml', 'about: a made-up person, as a program wrote it anew\n')

    a = told(home, 'list-not-put', 'protect', people / 'p1' / '_desc.yaml', take_clear = True)
    assert a['rc'] > 0 and 'after it sealed 1 file(s)' in a['error'], a
    assert 'The sealed list of the repository could not be written: what this command sealed is not named by it' in a['error'], a
    no_advice(a['error'])
    assert not [n for n in names_of(team) if '.tmp-' in n], names_of(team)

    def as_the_run_left_it(why):
        st = counts(home)
        assert counted(home, 'other_bytes') == 1 and counted(home, 'not_listed') == 0 and not st.get('waiting'), (why, st)
        got = home.read(people / 'p1' / '_desc.yaml')
        assert got.startswith('REFUSED ') and 'is not the sealed file the sealed list of its repository names' in got, (why, got)

    as_the_run_left_it('after the run')
    assert home.read(people / 'p2' / '_desc.yaml') == 'READ about: another made-up person\n'    # (what the list names is read as before)
    for words in ([], ['--take_clear']):
        rc, again, out = home.answer('protection', 'protect', 'r-team', '--unattended', *words)
        assert rc == 0, (words, out[-600:])
        as_the_run_left_it(words)


@pytest.mark.parametrize('command', ['protect', 'unprotect'])
def test_a_turn_that_another_writer_has_is_said_as_that_and_nothing_is_done(tmp_path, command):
    """A sealing and a writing back of a sealed-only repository wait for the writer's turn first. Where another
    writer keeps it for longer than the engine waits, the command says THAT, in the turn's own words - not that a
    file could not be read -, and that nothing is sealed (written back); every file is as it was, and the same
    command does its work when the turn is free."""
    home, team, people = R.make(tmp_path, strict = True)
    words = {}
    if command == 'protect':
        A.write(people / 'p1' / 'a-first.txt', 'written in clear by a program\n')
        words = {'take_clear': True}
    before = {n: (team / n).read_bytes() for n in names_of(team)}

    a = told(home, 'turn', command, team, **words)
    assert a['rc'] > 0, a
    assert 'is still writing the protected repository' in a['error'] and 'nothing of this write was done' in a['error'], a
    assert 'could not be read' not in a['error'] and 'TimeoutError' not in a['error'], a
    assert a['error'].endswith('(nothing is sealed by this command)' if command == 'protect' else '(nothing is written back)'), a
    assert {n: (team / n).read_bytes() for n in names_of(team)} == before

    rc, _, out = home.answer('protection', command, 'r-team', '--unattended', *(['--take_clear'] if command == 'protect' else []))
    assert rc == 0, out[-600:]
    if command == 'protect':
        assert counted(home, 'waiting') == 0 and home.read(people / 'p1' / 'a-first.txt') == 'READ written in clear by a program\n'
    else:
        assert (people / 'p1' / '_desc.yaml').read_text(encoding = 'utf-8') == R.V1 and not (people / 'p1' / '_desc.yaml.fpk').exists()
