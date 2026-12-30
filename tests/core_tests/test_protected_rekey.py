"""
A NEW repository key for a protected repository (cx protection rekey).

`cx protection readers --remove` seals the one small key file again for the readers that stay: the repository key
stays the same, and a reader that was taken off may have kept it. A new repository key ends that: every sealed file is
opened with the key in force and sealed again under a new one, and the key of before opens nothing of the repository
as it is from then on. What must hold:

- the clear content of every file is byte for byte what it was, at the same place and under the same name - dated
  records keep their dates and names -, and what was in clear stays as it was;
- afterwards the key of before opens no sealed file, the new key opens every one;
- the readers of the new key are the ones that --for names, or the readers of today;
- a sealed-only repository keeps its artifacts, and the number of its sealed list goes on;
- this machine opens the repository with the new key at once (its pin was replaced on the holder's word); a machine
  that opened it before keeps it locked, and says so, until its owner removes the pin of the key of before;
- nothing is written into the repository while a new key is being taken, and `status` says how far it is;
- a repository that is not as its sealed list says, or holds a sealed file that does not open, gets no new key - and
  nothing is changed;
- protect, unprotect and readers go on as before once it has ended.

What a command that was cut leaves, and how the next one goes on, is in test_protected_rekey_cut.py.

Made-up names, throwaway keys of made-up machines. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import hashlib
import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = _load('protected_again_replayed_list_rekey', 'test_protected_again_replayed_list.py')
A = R.A

TEAM_UID = R.TEAM_UID
WORK = '.cmr-rekey'
BINARY = bytes(range(256)) * 9 + b'\r\n\x00made up\n'
FACTS_1 = 'answer: 41\nsource: a made-up measurement\n'
FACTS_2 = 'answer: 42\nsource: the same, measured again\n'
README = 'A made-up repository of made-up people.\n'

# Everything a holder reads of the repository, with the machine's own key: {place: sha256 of the clear bytes}, and how
# many sealed files open with that key - and how far a new key is (the state, the counts of `status`, what a cut begin or
# undo left, the lines that this machine keeps of a new key). Asked of the engine in a process of its own. The key never
# leaves the process.
READS = '''
import hashlib, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
root = sys.argv[1]
keys = pr.machine_keys(cm)
pr.set_keys(keys)
row = pr._row_at(root)
key = keys.get(row['uid'])
L = (pr.sealed_list(row, key) or {}) if key and pr.strict(row) else {}
st = pr.status(root, key)
out = {'state': pr.rekey_state(root), 'left': pr.rekey_leftovers(root),
       'status': {k: v if isinstance(v, (str, int)) else len(v or []) for k, v in st.items()},
       'noted': sorted(k for k, v in (pr.machine_memory(cm) or {}).items() if k.startswith(pr.NEW_KEY) and v),
       'key': bool(key), 'pin': pr.pin_of(key)[:12] if key else '', 'clear': {}, 'opens': 0, 'not': 0,
       'list': {'serial': L.get('serial'), 'files': len(L.get('files') or {}), 'artifacts': len(L.get('artifacts') or {})} if L else None}
for r, dirs, files in os.walk(root):
    dirs[:] = sorted(d for d in dirs if d != '.git' and not (r == root and d.startswith('.cmr-rekey')))
    for f in sorted(files):
        if not f.endswith('.fpk') or f.startswith('_cmr.'):
            continue
        plain = os.path.join(r, f[:-4])
        place = os.path.relpath(plain, root).replace(os.sep, '/')
        try:
            data = pr.read_bytes(plain) if key else None
        except Exception as e:
            data = None
        if data is None:
            out['not'] += 1
        else:
            out['opens'] += 1
            out['clear'][place] = hashlib.sha256(data).hexdigest()
print('READS ' + json.dumps(out, sort_keys = True))
'''

# ONE process that holds the key of before: it reads the repository, takes a new key for it (the command, in this
# process), and then asks what the key of before still opens - of the files as they lie there - and what the key that
# the machine opens now does. Counts alone are said.
BEFORE_AND_AFTER = '''
import json, os, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
root, words = sys.argv[1], json.loads(sys.argv[2])
row = pr._row_at(root)
before = pr.machine_keys(cm).get(row['uid'])
r = cm.access(dict({'category': 'protection', 'command': 'rekey', 'arg1': root, 'unattended': True, 'con': False}, **words))
pr.forget_machine_keys()
pr.forget()
after = pr.machine_keys(cm).get(row['uid'])


def opens(key):
    n = 0
    for s, place in pr._rekey_items(root):
        with open(s, 'rb') as h:
            blob = h.read()
        try:
            pr.P().unseal(blob, key, place = place, sodium = pr.sodium())
            n += 1
        except Exception:
            pass
    return n


files = len(pr._rekey_items(root))
print('DONE ' + json.dumps({'return': r.get('return'), 'error': str(r.get('error') or '')[:600], 'files': files,
                            'other key': bool(before and after and before != after),
                            'before opens': opens(before) if before else None, 'after opens': opens(after) if after else None,
                            'answer': {k: r.get(k) for k in ('rekey', 'resumed', 'key_number', 'pinned', 'placed', 'in_place',
                                                             'late', 'files', 'no_longer_readers')},
                            'readers': sorted(x.get('key') for x in r.get('readers') or [])}))
'''


class Home(A.Home):
    """A cMeta home of its own; `auto`: a command line of a machine whose keys open by themselves."""

    def run(self, words, auto = False):
        env = dict(self.env(), **({'CMETA_PROTECTION_AUTO': 'yes'} if auto else {}))
        p = subprocess.run([sys.executable, '-B'] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = env, timeout = 900)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, auto = False):
        return self.run(['-m', 'cmeta'] + list(args), auto = auto)

    def answer(self, *args, auto = False):
        rc, out = self.cx(*(list(args) + ['-j']), auto = auto)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):]), out
        except ValueError:
            return rc, {}, out

    def found(self, category):
        r = self.answer(category, 'find', auto = True)[1]
        return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts') or [])


def said(out, word):
    line = [l for l in out.splitlines() if l.startswith(word + ' ')]
    assert line, out[-2000:]
    return json.loads(line[-1][len(word) + 1:])


def reads(home, team):
    return said(home.run(['-c', READS, str(team)])[1], 'READS')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tree(root):
    """Every file under a folder but git's own: {place: sha256 of its bytes}."""
    out = {}
    for p in sorted(pathlib.Path(root).rglob('*')):
        if p.is_file() and '.git' not in p.relative_to(root).parts:
            out[str(p.relative_to(root)).replace(os.sep, '/')] = sha(p.read_bytes())
    return out


def clear_of(t):
    """What of a tree is in clear: every file but the sealed ones, and but _cmr.yaml (its block says when it changed)."""
    return {k: v for k, v in t.items() if not k.endswith('.fpk') and k != '_cmr.yaml'}


def made(box, strict = True, readers = ('t-machine',)):
    """A home, the definitions in a repository of their own, and a repository of two made-up people - with dated
    records, a file that is no text and a file of the repository's own - protected for `readers` (made-up keys of this
    machine that need no passphrase). (home, the repository's folder, {place: sha256 of the clear bytes} as they were
    written.)"""
    home = Home(box / 'home')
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
    wrote = {'demo.person/p1/_desc.yaml': R.V1.encode(), 'demo.person/p2/_desc.yaml': b'about: another made-up person\n',
             'demo.person/p1/ck/20261201/facts.yaml': FACTS_1.encode(), 'demo.person/p1/ck/20261215.lab/facts.yaml': FACTS_2.encode(),
             'demo.person/p2/files/picture.bin': BINARY, 'README.md': README.encode()}
    for place, data in wrote.items():
        p = team / place
        p.parent.mkdir(parents = True, exist_ok = True)
        p.write_bytes(data)
    for name in sorted(set(readers) | {'t-machine'}):
        rc, out = home.cx('protection.key', 'person', name, '--no_passphrase', '--who=a made-up machine', '-q')
        assert rc == 0, out[-300:]
    words = ['protection', 'protect', 'r-team', '--for=' + readers[0]] + ['--for+=' + n for n in readers[1:]]
    rc, out = home.cx(*(words + (['--sealed_only'] if strict else []) + ['-q']))
    assert rc == 0, out[-600:]
    return home, team, {k: sha(v) for k, v in wrote.items()}


def names_of(answer):
    return sorted(str(r.get('key')).split(',')[0] for r in answer.get('readers') or [])


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'not sealed-only'])
def test_a_new_key_seals_every_file_again_and_the_key_of_before_opens_nothing(tmp_path, strict):
    home, team, wrote = made(tmp_path, strict)
    before, first = tree(team), reads(home, team)
    assert (first['list'] is not None) == strict
    assert first['key'] and first['not'] == 0 and {k: v for k, v in first['clear'].items() if not k.endswith('_cmeta.sealed')} == wrote
    done = said(home.run(['-c', BEFORE_AND_AFTER, str(team), '{}'])[1], 'DONE')
    assert done['return'] == 0, done
    # the key of before opens nothing of the folder as it is now; the key that the machine opens now opens all of it
    assert done['other key'] and done['before opens'] == 0 and done['after opens'] == done['files'] == len(first['clear'])
    assert done['answer']['rekey'] == 'done' and done['answer']['key_number'] == 2 and done['answer']['pinned'] is True
    assert done['answer']['files'] == done['answer']['placed'] == done['files'] and not done['answer']['resumed']
    after, second = tree(team), reads(home, team)
    # every clear byte as it was, under the same names (the dates of the records too) - read by a NEW process of this
    # machine, which opens the repository at once: its pin is the pin of the new key
    assert second['key'] and second['not'] == 0 and second['clear'] == first['clear'] and second['pin'] != first['pin']
    assert clear_of(after) == clear_of(before)
    # the same sealed files at the same places, every one with other bytes; nothing of the work is left
    sealed = lambda t: {k: v for k, v in t.items() if k.endswith('.fpk')}
    assert sorted(sealed(after)) == sorted(sealed(before)) and not [k for k in sealed(after) if sealed(after)[k] == sealed(before)[k]]
    assert not [n for n in os.listdir(team) if n.startswith(WORK) or '.tmp-' in n or n.endswith('.lock')]
    rc, a, out = home.answer('protection', 'status', 'r-team', '--unattended')
    st = a.get('status') or {}
    assert rc == 0 and not st.get('rekey') and not st.get('not_opening') and a.get('key', {}).get('key_number') == 2, (a, out[-600:])
    assert 'repository key: number 2' in out
    if strict:
        assert second['list'] == {'serial': first['list']['serial'] + 1, 'files': len(first['clear']), 'artifacts': 2}
        assert not [w for w in ('not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed') if st.get(w)], st
    # the lookups of the engine find what they found, and a write of a holder goes on as before
    assert home.found('demo.person') == ['p1', 'p2']
    rc, out = home.cx('demo.person', 'add', 'r-team:p3', '--meta.name=Made Up p3', '-q', auto = True)
    assert rc == 0 and home.found('demo.person') == ['p1', 'p2', 'p3'], out[-600:]
    assert reads(home, team)['not'] == 0


# The command in this process, and - at two moments of its run - what OTHER processes of the machine meet: a reader, a
# writer, the other commands of a repository. 'staging': everything is sealed again, the key of before is in force;
# 'in force': the key file of the new key is in place, no file is in its place yet.
DURING = '''
import json, os, subprocess, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
root, tries = sys.argv[1], json.loads(sys.argv[2])
seen = {}
env = dict(os.environ, CMETA_PROTECTION_AUTO = 'yes', CMETA_LOCK_TIMEOUT = '3')


def others(moment):
    out = {}
    for tag, words in tries.items():
        p = subprocess.run([sys.executable, '-B'] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = env)
        out[tag] = [p.returncode, p.stdout.decode('utf-8', 'replace').replace('\\r\\n', '\\n')[-6000:]]
    seen[moment] = out


flip, finish = pr.rekey_flip, pr.rekey_finish


def flip_(*a, **k):
    others('staging')
    return flip(*a, **k)


def finish_(*a, **k):
    others('in force')
    return finish(*a, **k)


pr.rekey_flip, pr.rekey_finish = flip_, finish_
r = cm.access({'category': 'protection', 'command': 'rekey', 'arg1': root, 'unattended': True, 'con': False})
print('DURING ' + json.dumps({'return': r.get('return'), 'error': str(r.get('error') or '')[:600], 'seen': seen}))
'''

# The lines that this machine keeps of a new key that is not finished (their names alone), and whether it keeps a pin
# of the repository.
NOTED = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
data = pr.machine_memory(cm) or {}
print('NOTED ' + json.dumps({'new key': sorted(k for k, v in data.items() if k.startswith(pr.NEW_KEY) and v),
                             'pin': bool(data.get(sys.argv[1]))}))
print('KEEPS ' + json.dumps([str(data.get(sys.argv[1]) or ''), sorted(v for k, v in data.items() if k.startswith(pr.KNOWN_AT))]))
'''

# The command by a call that is handed its keys, as a server makes it for a person: refused.
HANDED = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
row = pr._row_at(sys.argv[1])
key = pr.machine_keys(cm).get(row['uid'])
r = cm.access({'category': 'protection', 'command': 'rekey', 'arg1': sys.argv[1], 'unattended': True, 'con': False,
               'protection_keys': {row['uid']: key}})
print('HANDED ' + json.dumps({'return': r.get('return'), 'error': str(r.get('error') or '')[:300]}))
'''


def noted(home):
    return said(home.run(['-c', NOTED, TEAM_UID])[1], 'NOTED')


def keeps(home):
    """[the pin that this machine keeps of the repository, what it remembers of its folder]."""
    return said(home.run(['-c', NOTED, TEAM_UID])[1], 'KEEPS')


def at_rest(team):
    return not [n for n in os.listdir(team) if n.startswith(WORK) or '.tmp-' in n]


def status(home, *more):
    rc, a, out = home.answer('protection', 'status', 'r-team', '--unattended', *more)
    return dict(a.get('status') or {}, rc = rc, key = a.get('key'), out = out, sealed_for = names_of({'readers': a.get('sealed_for')}))


def test_the_new_key_is_sealed_for_the_readers_that_for_names_and_a_reader_left_out_opens_nothing(tmp_path):
    home, team, wrote = made(tmp_path, True, readers = ('t-machine', 't-ada'))
    assert status(home)['sealed_for'] == ['t-ada', 't-machine']
    # without --for: the readers of today
    done = said(home.run(['-c', BEFORE_AND_AFTER, str(team), '{}'])[1], 'DONE')
    assert done['return'] == 0 and sorted(n.split(',')[0] for n in done['readers']) == ['t-ada', 't-machine'], done
    assert not done['answer']['no_longer_readers'] and status(home)['sealed_for'] == ['t-ada', 't-machine']
    # --for: t-ada is left out, a key that was no reader comes in - and the key that t-ada may have kept opens nothing
    assert home.cx('protection.key', 'person', 't-ben', '--no_passphrase', '--who=one more made-up machine', '-q')[0] == 0
    done = said(home.run(['-c', BEFORE_AND_AFTER, str(team), json.dumps({'for': ['t-machine', 't-ben']})])[1], 'DONE')
    assert done['return'] == 0 and done['other key'] and done['before opens'] == 0 and done['after opens'] == done['files'], done
    assert [n.split(',')[0] for n in done['answer']['no_longer_readers']] == ['t-ada'] and done['answer']['key_number'] == 3
    st = status(home)
    assert st['sealed_for'] == ['t-ben', 't-machine'] and st['key']['key_number'] == 3 and not st.get('readers_changed'), st
    block = A.block_of(team)
    assert sorted(str(r['key']).split(',')[0] for r in block['for']) == ['t-ben', 't-machine'] and block.get('sealed_only') is True
    # a change of the readers after it says the same key number, and names the command for a reader that is taken off
    rc, out = home.cx('protection', 'readers', 'r-team', '--remove=t-ben', '--unattended')
    assert rc == 0 and 'cx protection rekey r-team' in out and 'not built yet' not in out, out[-600:]
    assert status(home)['key']['key_number'] == 3 and reads(home, team)['not'] == 0
    # a key that this home does not know: nothing is done
    before = tree(team)
    rc, out = home.cx('protection', 'rekey', 'r-team', '--for=t-nobody', '--unattended')
    assert rc != 0 and tree(team) == before and at_rest(team) and noted(home)['new key'] == [], out[-600:]


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'not sealed-only'])
def test_while_a_new_key_is_taken_every_reader_reads_and_every_other_writer_is_refused(tmp_path, strict):
    home, team, wrote = made(tmp_path, strict, readers = ('t-machine', 't-ada'))
    first = reads(home, team)
    cx = lambda *words: ['-m', 'cmeta'] + list(words)
    tries = {'reads': ['-c', READS, str(team)],
             'status': cx('protection', 'status', 'r-team', '--unattended', '-j'),
             'write': cx('demo.person', 'add', 'r-team:p9', '--meta.name=Made Up p9', '-q'),
             'delete': cx('demo.person', 'delete', 'r-team:p2', '--force', '-q'),
             'move': cx('demo.person', 'move', 'r-team:p1', 'r-team:p1-renamed', '-q'),
             'protect': cx('protection', 'protect', 'r-team', '--unattended', '-q'),
             'unprotect': cx('protection', 'unprotect', 'r-team', '--unattended', '-q'),
             'readers': cx('protection', 'readers', 'r-team', '--remove=t-ada', '--unattended', '-q'),
             'rekey': cx('protection', 'rekey', 'r-team', '--unattended', '-q')}
    d = said(home.run(['-c', DURING, str(team), json.dumps(tries)])[1], 'DURING')
    assert d['return'] == 0, d['error']
    for moment, key_in_force in (('staging', first['pin']), ('in force', None)):
        seen = d['seen'][moment]
        # a reader of that moment - a process of its own, with the key that the key file in place seals - reads all
        got = said(seen['reads'][1], 'READS')
        assert got['key'] and got['not'] == 0 and got['clear'] == first['clear'], (moment, got)
        assert (got['pin'] == first['pin']) == (moment == 'staging')
        # every other writer says why it does nothing, and does nothing
        for tag in ('write', 'delete', 'move', 'protect', 'unprotect', 'readers'):
            rc, out = seen[tag]
            assert rc != 0 and 'a new repository key is being taken' in A_line(out), (moment, tag, out[-700:])
        # a second command of the same kind waits for the turn of the first, and does nothing
        assert seen['rekey'][0] != 0, (moment, seen['rekey'][1][-700:])
        # status says which key is in force, and how many files wait
        tail = seen['status'][1].rsplit('-' * 60 + '\n', 1)[-1]
        st = json.loads(tail[tail.index('{'):])['status']
        assert st['rekey'] == moment and st['rekey_waiting'] == len(first['clear']) and not st.get('not_opening'), (moment, st)
        assert not [w for w in ('other_bytes', 'not_listed', 'gone') if st.get(w)], (moment, st)
        says = A_line(seen['status'][1])
        assert ('a NEW repository key is prepared for this repository and is NOT in force' in says) == (moment == 'staging'), says[-1500:]
        assert ('a NEW repository key is IN FORCE for this repository, and the work is not finished' in says) == (moment == 'in force'), says[-1500:]
    second = reads(home, team)
    assert second['not'] == 0 and second['clear'] == first['clear'] and second['pin'] != first['pin'] and at_rest(team)
    assert home.found('demo.person') == ['p1', 'p2'] and noted(home) == {'new key': [], 'pin': True}
    assert status(home)['sealed_for'] == ['t-ada', 't-machine']
    # ... and afterwards the same commands do their work
    rc, out = home.cx('demo.person', 'add', 'r-team:p9', '--meta.name=Made Up p9', '-q', auto = True)
    assert rc == 0 and home.found('demo.person') == ['p1', 'p2', 'p9'], out[-600:]
    rc, out = home.cx('protection', 'readers', 'r-team', '--remove=t-ada', '--unattended', '-q')
    assert rc == 0 and status(home)['sealed_for'] == ['t-machine'], out[-600:]
    assert home.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')[0] == 0
    assert (team / 'demo.person' / 'p1' / 'ck' / '20261215.lab' / 'facts.yaml').read_text(encoding = 'utf-8') == FACTS_2
    assert home.cx('protection', 'protect', 'r-team', '--unattended', '-q')[0] == 0 and reads(home, team)['not'] == 0


def A_line(out):
    """What a command said, on one line (a sentence is folded where the console is narrow)."""
    return ' '.join(out.split())


def test_a_machine_that_opened_the_repository_before_stays_locked_until_its_owner_takes_the_new_key(tmp_path):
    import shutil
    home, team, wrote = made(tmp_path, True)
    # another machine: a home of its own that plugs the same folders and holds the same reader's key
    other = Home(tmp_path / 'home-2')
    for repo in ('r-defs', 'r-team'):
        assert other.cx('repo', 'plug', str(tmp_path / repo), '-q')[0] == 0
    key = pathlib.Path('repos') / 'local' / 'protection.key' / 't-machine'
    assert (pathlib.Path(home.path) / key).is_dir() and other.cx('config', 'set', 'local:made-up', '--meta.x=1', '-q')[0] == 0
    shutil.copytree(str(pathlib.Path(home.path) / key), str(pathlib.Path(other.path) / key))
    assert other.cx('--reindex', '-q')[0] == 0
    # (it is a machine that sealed the repository too: it remembers the key for its next protect)
    assert other.cx('protection', 'protect', 'r-team', '--unattended', '-q')[0] == 0
    first = reads(other, team)
    assert first['key'] and first['not'] == 0 and noted(other)['pin']
    assert said(home.run(['-c', BEFORE_AND_AFTER, str(team), '{}'])[1], 'DONE')['return'] == 0
    # the machine that took the new key reads; the other one keeps the repository locked, and says why
    assert reads(home, team)['not'] == 0
    rc, out = other.run(['-c', READS, str(team)])
    got = said(out, 'READS')
    says = A_line(out)
    assert not got['key'] and got['opens'] == 0 and 'is not the one this machine kept' in says and 'cx protection rekey' in says
    assert other.found('demo.person') == []
    # ... it names the command that takes a new key, and no fingerprint: that comes from the machine that took the key,
    # whose `status` says the whole line; nothing changes by itself, however often it is asked
    now = status(home)
    pin, whole = now['key']['pin'], now['key']['fingerprint']
    line = 'cx protection take_key r-team --pin='
    assert len(pin) == 12 and len(whole) == 64 and whole.startswith(pin) and line + whole in A_line(now['out'])
    assert line + '<fingerprint>' in says and pin not in says, says[-1500:]
    before = tree(team)
    for words in (('protection', 'protect', 'r-team', '--unattended'), ('protection', 'readers', 'r-team', '--add=t-machine', '--unattended'),
                  ('protection', 'rekey', 'r-team', '--unattended')):
        rc, out = other.cx(*words)
        assert rc != 0 and 'is not the one this machine kept' in A_line(out) and tree(team) == before, (words, out[-900:])
    # what is not the whole fingerprint of the key that lies there takes nothing: no word, the twelve letters that a person
    # compares, another key's, none at all in a call that was given a scope
    kept = keeps(other)
    for words, why in (((), '--pin=<the whole fingerprint of the new key> is missing'), (('--pin=' + pin,), 'the WHOLE fingerprint'),
                       (('--pin=' + 'g' * 64,), 'the WHOLE fingerprint'), (('--pin=' + pin + '0' * 52,), 'is not the one that --pin names')):
        rc, out = other.cx('protection', 'take_key', 'r-team', '--unattended', *words)
        assert rc != 0 and why in A_line(out) and keeps(other) == kept and tree(team) == before, (words, out[-900:])
    assert not reads(other, team)['key']
    # its owner gives the line that the other machine said: the new key is taken, nothing of the folder is written
    rc, a, out = other.answer('protection', 'take_key', 'r-team', '--unattended', '--pin=' + whole.upper())
    assert rc == 0 and a['taken'] is True and a['pin'] == whole and tree(team) == before, out[-900:]
    assert keeps(other)[0] == whole and [v.partition('@')[0] for v in keeps(other)[1]] == [whole]
    rc, a, out = other.answer('protection', 'take_key', 'r-team', '--unattended', '--pin=' + whole)
    assert rc == 0 and a['taken'] is False and 'nothing is changed' in A_line(out), out[-900:]
    got = reads(other, team)
    assert got['key'] and got['not'] == 0 and got['clear'] == first['clear'] and got['pin'] == pin != first['pin']
    assert other.found('demo.person') == ['p1', 'p2']
    rc, out = other.cx('demo.person', 'add', 'r-team:p3', '--meta.name=Made Up p3', '-q', auto = True)
    assert rc == 0 and other.found('demo.person') == ['p1', 'p2', 'p3'], out[-600:]
    # a machine that SEALED it remembers the key for the folder: the new one now, and its next protect asks nothing
    rc, out = other.cx('protection', 'protect', 'r-team', '--unattended')
    assert rc == 0 and '--take_clear' not in out, out[-900:]
    assert reads(home, team)['not'] == 0 and reads(other, team)['not'] == 0


def test_the_new_key_of_another_machine_is_taken_only_with_what_this_machine_knows_of_the_folder(tmp_path):
    import shutil
    home, team, wrote = made(tmp_path, True)
    other = Home(tmp_path / 'home-2')
    for repo in ('r-defs', 'r-team'):
        assert other.cx('repo', 'plug', str(tmp_path / repo), '-q')[0] == 0
    key = pathlib.Path('repos') / 'local' / 'protection.key' / 't-machine'
    assert other.cx('config', 'set', 'local:made-up', '--meta.x=1', '-q')[0] == 0
    shutil.copytree(str(pathlib.Path(home.path) / key), str(pathlib.Path(other.path) / key))
    assert other.cx('--reindex', '-q')[0] == 0 and other.cx('protection', 'protect', 'r-team', '--unattended', '-q')[0] == 0
    old_list = (team / '_cmr.sealed.fpk').read_bytes()
    assert said(home.run(['-c', BEFORE_AND_AFTER, str(team), '{}'])[1], 'DONE')['return'] == 0
    whole, kept = status(home)['key']['fingerprint'], keeps(other)
    take = ('protection', 'take_key', 'r-team', '--unattended', '--pin=' + whole)
    new_list, cmr = (team / '_cmr.sealed.fpk').read_bytes(), (team / '_cmr.yaml').read_bytes()
    # the key file arrived before the list did
    for blob in (old_list, None):
        (team / '_cmr.sealed.fpk').unlink()
        if blob:
            (team / '_cmr.sealed.fpk').write_bytes(blob)
        rc, out = other.cx(*take)
        assert rc != 0 and 'nothing is changed' in A_line(out) and 'Did every file' in A_line(out) and keeps(other) == kept, out[-900:]
        (team / '_cmr.sealed.fpk').write_bytes(new_list)
    # the word "sealed-only" was taken out of the folder's clear file
    lines = [l for l in cmr.decode('utf-8').splitlines(True) if 'sealed_only' not in l]
    assert len(lines) < len(cmr.decode('utf-8').splitlines(True))
    (team / '_cmr.yaml').write_bytes(''.join(lines).encode('utf-8'))
    rc, out = other.cx(*take)
    assert rc != 0 and 'othing is changed' in A_line(out) and keeps(other) == kept, out[-900:]
    (team / '_cmr.yaml').write_bytes(cmr)
    assert not reads(other, team)['key']
    # everything is there: taken, and a machine that never opened the repository may be told the key beforehand
    assert other.cx(*take)[0] == 0 and reads(other, team)['not'] == 0
    third = Home(tmp_path / 'home-3')
    for repo in ('r-defs', 'r-team'):
        assert third.cx('repo', 'plug', str(tmp_path / repo), '-q')[0] == 0
    shutil.copytree(str(pathlib.Path(home.path) / key), str(pathlib.Path(third.path) / key))
    assert third.cx('--reindex', '-q')[0] == 0
    rc, out = third.cx('protection', 'take_key', 'r-team', '--unattended', '--pin=' + 'a' * 64)
    assert rc != 0 and 'is not the one that --pin names' in A_line(out) and not keeps(third)[0], out[-900:]
    rc, a, out = third.answer(*take)
    assert rc == 0 and a['taken'] is True and reads(third, team)['not'] == 0, out[-900:]


def damaged(team, how):
    people = team / 'demo.person'
    if how == 'does not open':
        (people / 'p1' / '_desc.yaml.fpk').write_bytes((people / 'p2' / '_desc.yaml.fpk').read_bytes())
    elif how == 'not named':
        (people / 'p2' / 'copy.yaml.fpk').write_bytes((people / 'p2' / '_desc.yaml.fpk').read_bytes())
    elif how == 'gone':
        (people / 'p1' / 'ck' / '20261201' / 'facts.yaml.fpk').unlink()
    elif how == 'reserved name':
        (team / '_cmr.rekey.fpk').write_bytes((team / 'README.md.fpk').read_bytes())


@pytest.mark.parametrize('strict, how', [(True, 'does not open'), (True, 'not named'), (True, 'gone'), (False, 'does not open'),
                                         (False, 'reserved name')])
def test_a_repository_that_is_not_what_its_key_or_its_list_says_gets_no_new_key_and_nothing_is_changed(tmp_path, strict, how):
    home, team, wrote = made(tmp_path, strict)
    damaged(team, how)
    before, pins = tree(team), noted(home)
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
    assert rc != 0 and 'no new key is taken' in A_line(out), out[-900:]
    assert 'Nothing is changed' in A_line(out) or 'nothing is changed' in A_line(out), out[-900:]
    assert tree(team) == before and at_rest(team) and noted(home) == pins and not status(home).get('rekey')


def test_a_new_key_is_taken_from_a_shell_and_for_a_protected_repository_alone(tmp_path):
    home, team, wrote = made(tmp_path, False)
    before = tree(team)
    # a call that is handed its keys - a server's, for a person - takes no new key
    got = said(home.run(['-c', HANDED, str(team)])[1], 'HANDED')
    assert got['return'] not in (0, None) and 'from a shell' in got['error'] and tree(team) == before and at_rest(team), got
    # a repository that is not protected: said, and nothing is made in it
    plain = tree(tmp_path / 'r-defs')
    rc, out = home.cx('protection', 'rekey', 'r-defs', '--unattended')
    assert rc != 0 and 'is not protected' in A_line(out) and tree(tmp_path / 'r-defs') == plain, out[-600:]
    # a word that the command does not take, and --undo where nothing is prepared
    rc, out = home.cx('protection', 'rekey', 'r-team', '--unattended', '--sealed_only')
    assert rc != 0 and 'takes no --sealed_only' in A_line(out) and tree(team) == before
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--undo')
    assert rc == 0 and a.get('undone') is False and 'nothing to take back' in A_line(out) and tree(team) == before
    # written back in clear, the repository has no key in force: no new key - and protected again, it takes one
    assert home.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')[0] == 0
    clear = tree(team)
    rc, out = home.cx('protection', 'rekey', 'r-team', '--unattended')
    assert rc != 0 and 'is not protected' in A_line(out) and tree(team) == clear, out[-600:]
    assert home.cx('protection', 'protect', 'r-team', '--unattended', '-q')[0] == 0
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
    assert rc == 0 and a.get('rekey') == 'done' and reads(home, team)['not'] == 0, out[-600:]
    assert 'what a new key does not reach' in A_line(out) and 'another machine' in A_line(out)


def test_without_libsodium_the_command_says_what_to_do_and_changes_nothing(tmp_path):
    home, team, wrote = made(tmp_path, True)
    before = tree(team)
    (tmp_path / 'not-a-library.bin').write_bytes(b'not a library')
    env = dict(home.env(), CMETA_PROTECT_PROVIDER = 'ctypes', CMETA_LIBSODIUM = str(tmp_path / 'not-a-library.bin'))
    p = subprocess.run([sys.executable, '-B', '-m', 'cmeta', 'protection', 'rekey', 'r-team', '--unattended'], stdin = subprocess.DEVNULL,
                       stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = env, timeout = 600)
    out = p.stdout.decode('utf-8', 'replace')
    assert p.returncode != 0 and 'cmeta[secure]' in out and tree(team) == before and at_rest(team), out[-600:]


# ----------------------------------------------------------------------------- what stands in the way, and what comes in between

# The command in this process, with ONE thing done to the engine first: 'full' - the drive is full at the third file
# that is sealed again; 'later' - `readers` (words[1:]) waits, its key file opened, while ANOTHER process takes a new key.
UPSET = '''
import errno, json, os, subprocess, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
root, how, words = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
if how == 'full':
    real, n = pr._rekey_move, [0]

    def move(src, dst, what):
        n[0] += what == 'twin'
        if what == 'twin' and n[0] == 3:
            raise OSError(errno.ENOSPC, 'No space left on device', dst)
        return real(src, dst, what)
    pr._rekey_move = move
if how == 'later':
    real = pr.readers_differ

    def differ(*a, **k):
        p = subprocess.run([sys.executable, '-B', '-m', 'cmeta', 'protection', 'rekey', root, '--unattended', '-q'], stdin = subprocess.DEVNULL,
                           stdout = subprocess.PIPE, stderr = subprocess.STDOUT)
        print('MEANWHILE %d' % p.returncode)
        return real(*a, **k)
    pr.readers_differ = differ
r = cm.access(dict({'category': 'protection', 'arg1': root, 'unattended': True, 'con': False}, **words))
print('UPSET ' + json.dumps({'return': r.get('return'), 'error': str(r.get('error') or '')[:900]}))
'''

# A program that was unlocked before a new key was taken (a server): it hands the key that it holds with its calls, and
# goes on doing so after another process took a new key. Names and counts alone are said.
UNLOCKED = '''
import json, subprocess, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
root = sys.argv[1]
uid = pr._row_at(root)['uid']


def ask(key, **words):
    r = cm.access(dict({'category': 'demo.person', 'con': False, 'protection_keys': {uid: key}}, **words))
    return [r.get('return'), str(r.get('error') or '')[:900], len(r.get('artifacts') or [])]


held = pr.machine_keys(cm)[uid]
out = {'before': ask(held, command = 'add', arg1 = 'r-team:p7', meta = {'name': 'Made Up p7'})}
p = subprocess.run([sys.executable, '-B', '-m', 'cmeta', 'protection', 'rekey', root, '--unattended', '-q'], stdin = subprocess.DEVNULL,
                   stdout = subprocess.PIPE, stderr = subprocess.STDOUT)
out['rekey'] = p.returncode
files = lambda: sorted(place for _, place in pr._rekey_items(root))
was = files()
out['add'] = ask(held, command = 'add', arg1 = 'r-team:p8', meta = {'name': 'Made Up p8'})
out['update'] = ask(held, command = 'update', arg1 = 'r-team:p1', meta = {'name': 'Another name'})
out['nothing new'] = files() == was
pr.forget_machine_keys()
new = pr.machine_keys(cm)[uid]
out['another key'] = new != held
out['unlocked again'] = ask(new, command = 'add', arg1 = 'r-team:p8', meta = {'name': 'Made Up p8'})
out['found'] = ask(new, command = 'find')
print('UNLOCKED ' + json.dumps(out))
'''


def test_a_full_drive_in_the_middle_changes_nothing_and_says_so(tmp_path):
    home, team, wrote = made(tmp_path, True)
    before = tree(team)
    got = said(home.run(['-c', UPSET, str(team), 'full', json.dumps({'command': 'rekey'})])[1], 'UPSET')
    assert got['return'] not in (0, None) and 'No space left' in got['error'] and 'Nothing is changed' in got['error'], got
    assert tree(team) == before and at_rest(team) and noted(home) == {'new key': [], 'pin': True} and reads(home, team)['not'] == 0
    assert home.answer('protection', 'rekey', 'r-team', '--unattended')[1].get('rekey') == 'done' and reads(home, team)['not'] == 0


@pytest.mark.skipif(sys.platform != 'win32', reason = 'a file that somebody has open is replaced on this system')
def test_a_file_that_another_program_has_open_is_named_by_the_command_and_put_in_place_by_the_next(tmp_path):
    held = _load('protected_rekey_core_held', 'test_protected_rekey_core.py').Held
    home, team, wrote = made(tmp_path, True)
    first, place = reads(home, team), 'demo.person/p1/ck/20261201/facts.yaml'
    with held(team / (place + '.fpk')):
        rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
        assert rc != 0 and a.get('rekey') == 'in force' and a.get('left') == {place: 'held'}, out[-900:]
        assert 'another program has it open' in A_line(out) and 'Then again: cx protection rekey r-team' in A_line(out), out[-900:]
        got = reads(home, team)
        assert got['not'] == 0 and got['clear'] == first['clear'] and got['pin'] != first['pin'], got
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
    assert rc == 0 and a.get('rekey') == 'done' and a.get('placed') == 1 and at_rest(team), out[-900:]
    got = reads(home, team)
    assert got['not'] == 0 and got['clear'] == first['clear'] and got['noted'] == []


def test_a_change_of_the_readers_that_a_new_key_overtook_does_not_put_the_key_of_before_back(tmp_path):
    """`readers` opens the key file - a person types a passphrase meanwhile -, and writes it again. A new key that was
    taken in between: the key that `readers` holds is the one of before, and written over the new key file it would
    leave every file of the repository sealed for nobody."""
    home, team, wrote = made(tmp_path, True, readers = ('t-machine', 't-ada'))
    first = reads(home, team)
    rc, out = home.run(['-c', UPSET, str(team), 'later', json.dumps({'command': 'readers', 'remove': 't-ada'})])
    got = said(out, 'UPSET')
    assert 'MEANWHILE 0' in out and got['return'] not in (0, None) and 'changed since this command opened it' in got['error'], out[-900:]
    now = reads(home, team)
    assert now['not'] == 0 and now['clear'] == first['clear'] and now['pin'] != first['pin']
    assert status(home)['sealed_for'] == ['t-ada', 't-machine']
    # asked again, it does its work
    assert home.cx('protection', 'readers', 'r-team', '--remove=t-ada', '--unattended', '-q')[0] == 0
    assert status(home)['sealed_for'] == ['t-machine'] and reads(home, team)['not'] == 0


@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'not sealed-only'])
def test_a_program_that_was_unlocked_before_writes_nothing_until_it_is_unlocked_again(tmp_path, strict):
    home, team, wrote = made(tmp_path, strict)
    got = said(home.run(['-c', UNLOCKED, str(team)])[1], 'UNLOCKED')
    assert got['before'][0] == 0 and got['rekey'] == 0 and got['another key'], got
    # nothing is sealed with a key that opens for nobody any more - and an artifact is not half-made
    assert got['add'][0] not in (0, None) and got['update'][0] not in (0, None) and got['nothing new'], got
    assert strict or 'not the one in force any more' in got['add'][1], got
    assert got['unlocked again'][0] == 0 and got['found'][2] == 4, got
    now = reads(home, team)
    assert now['not'] == 0 and not now['status'].get('not_opening') and home.found('demo.person') == ['p1', 'p2', 'p7', 'p8']


def test_a_sealed_only_repository_whose_word_was_taken_out_gets_no_new_key(tmp_path):
    """Whoever writes the folder writes _cmr.yaml. Without the word its sealed list would not be sealed again - and every
    sealed file that opens would be, an older one that somebody put back too."""
    home, team, wrote = made(tmp_path, True)
    cmr = team / '_cmr.yaml'
    text = cmr.read_bytes()
    assert b'  sealed_only: yes\n' in text.replace(b'\r\n', b'\n')
    cmr.write_bytes(text.replace(b'\r\n', b'\n').replace(b'  sealed_only: yes\n', b''))
    before = tree(team)
    rc, out = home.cx('protection', 'rekey', 'r-team', '--unattended')
    assert rc != 0 and 'does not say so' in A_line(out) and 'cx protection protect r-team' in A_line(out) and tree(team) == before, out[-900:]
    # on a machine that remembers nothing of it, the sealed list says it
    assert home.cx('config', 'delete', 'local:protection-pins', '--force', '-q')[0] == 0
    rc, out = home.cx('protection', 'rekey', 'r-team', '--unattended')
    assert rc != 0 and 'its sealed list, which opens with its key, says' in A_line(out) and tree(team) == before, out[-900:]


def test_what_somebody_who_writes_the_folder_puts_under_the_name_of_the_work_takes_no_key(tmp_path):
    home, team, wrote = made(tmp_path, True)
    before, first = tree(team), reads(home, team)
    # an empty folder: nothing waits in it, it is taken away - and the command does not say that a new key was taken
    (team / WORK).mkdir()
    rc, out = home.cx('demo.person', 'add', 'r-team:p9', '--meta.name=x', '-q', auto = True)
    assert rc != 0 and 'a new repository key is being taken' in A_line(out)
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--unattended')
    assert rc == 0 and a.get('rekey') == 'cleared' and 'NO new key was taken by this command' in A_line(out), out[-900:]
    assert tree(team) == before and reads(home, team)['pin'] == first['pin']
    # a key file of their own, sealed for this repository's reader (its public half is enough for that): this machine
    # made no such key
    public = said(home.run(['-c', """
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
r = cm.access({'category': 'protection.key', 'command': 'status', 'arg1': 't-machine', 'con': False})
print('PUBLIC ' + json.dumps([r['keys'][0]['public'], r['keys'][0]['name']]))
"""])[1], 'PUBLIC')
    (team / WORK).mkdir()
    rc, out = home.run(['-c', """
import base64, json, sys
from cmeta import protected as pr
public, name = json.loads(sys.argv[2])
pr.write_key_file(sys.argv[1], [{'key': name, 'kind': 'person', 'who': '', 'public': base64.b64decode(public)}], pr.P().new_key(), sys.argv[3])
""", str(team / WORK), json.dumps(public), TEAM_UID])
    assert rc == 0, out[-600:]
    rc, out = home.cx('protection', 'rekey', 'r-team', '--unattended')
    assert rc != 0 and 'it is not the key that a command of THIS machine made' in A_line(out), out[-900:]
    assert reads(home, team)['clear'] == first['clear']
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--undo')
    assert rc == 0 and a.get('undone') is True and tree(team) == before, out[-900:]
    # a file, or a link, under that name: nothing is written until it is gone
    (team / WORK).write_bytes(b'a file\n')
    rc, out = home.cx('protection', 'rekey', 'r-team', '--unattended')
    assert rc != 0 and 'is no plain folder' in A_line(out) and (team / WORK).is_file(), out[-900:]


def test_a_person_whose_key_has_a_passphrase_takes_a_new_key_and_stays_a_reader(tmp_path):
    home, team, wrote = made(tmp_path, True)
    (tmp_path / 'words.txt').write_text('a made-up passphrase\n', encoding = 'utf-8')
    words = '--passphrase_file=' + str(tmp_path / 'words.txt')
    rc, out = home.cx('protection.key', 'person', 't-ada', words, '--who=a made-up person', '-q')
    assert rc == 0, out[-600:]
    assert home.cx('protection', 'readers', 'r-team', '--add=t-ada', '--unattended', '-q')[0] == 0
    before = tree(team)
    # who takes a new key holds it: a --for without them is refused, and nothing is made
    rc, out = home.cx('protection', 'rekey', 'r-team', '--for=t-machine', '--identity=t-ada', words)
    assert rc != 0 and 'is not among the readers of the new key' in A_line(out) and 't-ada' in out and tree(team) == before, out[-900:]
    rc, a, out = home.answer('protection', 'rekey', 'r-team', '--for=t-ada', '--identity=t-ada', words)
    assert rc == 0 and a.get('rekey') == 'done' and [n.split(',')[0] for n in a.get('no_longer_readers')] == ['t-machine'], out[-900:]
    assert 'a made-up passphrase' not in out
    # the machine, no reader any more, opens nothing; the person does
    got = reads(home, team)
    assert not got['key'] and got['opens'] == 0
    rc, a, out = home.answer('protection', 'status', 'r-team', '--open', '--identity=t-ada', words)
    assert rc == 0 and names_of({'readers': a.get('sealed_for')}) == ['t-ada'] and not a['status'].get('not_opening'), out[-600:]
    # unattended: a new key that no key of this machine would open is not put in force
    home2, team2, _ = made(tmp_path / 'two', False)
    assert home2.cx('protection.key', 'person', 't-far', words, '--who=somebody else', '-q')[0] == 0
    before = tree(team2)
    rc, out = home2.cx('protection', 'rekey', 'r-team', '--for=t-far', '--unattended')
    assert rc != 0 and 'does not open here for the readers that it is sealed for' in A_line(out) and 'Nothing is changed' in A_line(out), out[-900:]
    assert tree(team2) == before and noted(home2)['new key'] == [] and reads(home2, team2)['not'] == 0


def test_a_home_without_a_protected_repository_is_asked_nothing_of_a_new_key(tmp_path):
    """Every question of a new key is counted while plain artifacts are made, found, written, moved, copied and deleted:
    none is asked - and the same commands do what they did."""
    home = Home(tmp_path / 'home')
    defs, team = tmp_path / 'r-defs', tmp_path / 'r-plain'
    A.write(defs / '_cmr.yaml', 'artifact: r-defs,0a1b2c3d4e5f6071\ncategory: %s\n' % A.REPO_CATEGORY)
    A.write(team / '_cmr.yaml', 'artifact: r-plain,%s\ncategory: %s\n' % (TEAM_UID, A.REPO_CATEGORY))
    A.write(defs / 'category' / 'demo.person' / '_cmeta.yaml',
            "artifact: demo.person,3d4e5f6071829304\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % A.CATEGORY_CATEGORY)
    A.write(defs / 'category' / 'demo.person' / 'api' / 'v1.py', A.CATEGORY_CODE)
    for repo in (defs, team):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    rc, out = home.run(['-c', """
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
asked = []
for name in ('rekey_state', 'rekey_said', 'key_said', 'key_of_before_said', '_rekey_twin', '_rekey_list', 'rekey_leftovers'):
    def count(*a, _real = getattr(pr, name), _name = name, **k):
        asked.append(_name)
        return _real(*a, **k)
    setattr(pr, name, count)
cm = CMeta()
ask = lambda command, arg1, **more: cm.access(dict({'category': 'demo.person', 'command': command, 'arg1': arg1, 'con': False}, **more)).get('return')
said = [ask('add', 'r-plain:p1', meta = {'name': 'x'}), ask('update', 'p1', meta = {'name': 'y'}), ask('move', 'p1', arg2 = 'r-plain:p2'),
        ask('copy', 'p2', arg2 = 'r-plain:p3'), ask('delete', 'p2', force = True), ask('find', '*')]
print('ASKED ' + json.dumps([said, asked]))
"""])
    did, asked = said(out, 'ASKED')
    assert did == [0] * 6 and asked == [], (did, asked, out[-900:])
