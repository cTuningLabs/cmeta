"""
ONE key leaves every protected repository of a cMeta home (cx protection rekey_all): a person who leaves, a team that lost
a member. Each repository that is sealed for the key is named, asked about, and gets a new repository key without it. What
must hold:

- the repositories that the key reads are named, and no other one is touched;
- each is asked about by itself: a no leaves it as it is, no answer stops the command, --yes asks nothing;
- a team's key of before gives way to the new one (--instead), also where the one who runs the command opens the
  repositories through the team's key alone;
- one that refuses is said, and the next one gets its new key; asked again, the command names what is left;
- a repository in which an earlier run was cut is gone on with first.

And `rekey --remove / --add`, by which it does each of them: the readers of today, changed with the new key.

Made-up names, throwaway keys of made-up machines. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import pathlib
import subprocess
import sys

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


C = _load('protected_rekey_cut_all', 'test_protected_rekey_cut.py')
M = C.M
A = M.A

UIDS = {'r-one': '1b2c3d4e5f607182', 'r-two': '2c3d4e5f60718293', 'r-three': '3d4e5f6071829304', 'r-plain': '4e5f607182930415'}


def made(box, sealed_for, people = ('t-machine', 't-ada')):
    """A home, the definitions, and a repository per line of `sealed_for` ({name: (its readers, sealed-only)}; no
    readers: not protected) with one made-up person in it."""
    home = M.Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    defs = box / 'r-defs'
    A.write(defs / '_cmr.yaml', 'artifact: r-defs,0a1b2c3d4e5f6071\ncategory: %s\n' % A.REPO_CATEGORY)
    A.write(defs / 'category' / 'demo.person' / '_cmeta.yaml',
            "artifact: demo.person,3d4e5f6071829304\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % A.CATEGORY_CATEGORY)
    A.write(defs / 'category' / 'demo.person' / 'api' / 'v1.py', A.CATEGORY_CODE)
    assert home.cx('repo', 'plug', str(defs), '-q')[0] == 0
    for name in people:
        rc, out = home.cx('protection.key', 'person', name, '--no_passphrase', '--who=a made-up machine', '-q')
        assert rc == 0, out[-300:]
    for name in sealed_for:
        A.write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, UIDS[name], A.REPO_CATEGORY))
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
        rc, out = home.cx('demo.person', 'add', '%s:in-%s' % (name, name), '--meta.name=Made Up', '-q')
        assert rc == 0, out[-600:]
        A.write(box / name / 'demo.person' / ('in-' + name) / '_desc.yaml', 'about: somebody of %s\n' % name)
    return home


def protect(home, sealed_for):
    for name, (readers, strict) in sealed_for.items():
        if readers:
            rc, out = home.cx(*(['protection', 'protect', name, '--for=' + readers[0]] + ['--for+=' + r for r in readers[1:]] +
                                (['--sealed_only'] if strict else []) + ['-q']))
            assert rc == 0, out[-600:]


def readers(home, name):
    a = home.answer('protection', 'readers', name)[1]
    return sorted(r['key'].split(',')[0] for r in a.get('readers') or [])


def answered(home, typed, *words):
    """A command whose questions are answered by what is typed (a pipe): (the exit code, its answer, its output)."""
    p = subprocess.run([sys.executable, '-B', '-m', 'cmeta'] + list(words) + ['-j'], input = typed.encode(), stdout = subprocess.PIPE,
                       stderr = subprocess.STDOUT, env = home.env(), timeout = 900)
    out = p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    tail = out.rsplit('-' * 60 + '\n', 1)[-1]
    try:
        return p.returncode, json.loads(tail[tail.index('{'):]), out
    except ValueError:
        return p.returncode, {}, out


def what(a):
    return [(r['name'].split(',')[0], r['rekey']) for r in a.get('repositories') or []]


HANDED = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
key = pr.machine_keys(cm)[sys.argv[1]]
r = cm.access({'category': 'protection', 'command': 'rekey_all', 'arg1': 't-ada', 'yes': True, 'unattended': True, 'con': False,
               'protection_keys': {sys.argv[1]: key}})
print('HANDED ' + json.dumps([r.get('return'), str(r.get('error') or '')[:300]]))
'''

BOTH = {'r-one': (('t-machine', 't-ada'), False), 'r-two': (('t-machine', 't-ada'), True), 'r-three': (('t-machine',), True), 'r-plain': ((), False)}


def test_a_person_who_leaves_leaves_every_repository_of_the_home_and_no_other_one_is_touched(tmp_path):
    home = made(tmp_path, BOTH)
    protect(home, BOTH)
    first = {n: M.reads(home, tmp_path / n) for n in ('r-one', 'r-two', 'r-three')}
    untouched = {n: M.tree(tmp_path / n) for n in ('r-three', 'r-plain')}
    rc, a, out = home.answer('protection', 'rekey_all', 't-ada', '--unattended', '--yes')
    assert rc == 0 and what(a) == [('r-one', 'done'), ('r-two', 'done')] and a.get('done') == 2 and a.get('not_known') == [], out[-1500:]
    said = M.A_line(out)
    assert '2 protected repository(ies) of this cMeta home are sealed for t-ada:' in said and '2 of 2 have a new repository key now' in said, said[-1500:]
    for name in ('r-one', 'r-two', 'r-three'):
        got = M.reads(home, tmp_path / name)
        assert got['not'] == 0 and got['clear'] == first[name]['clear'] and (got['pin'] == first[name]['pin']) == (name == 'r-three'), (name, got)
        assert readers(home, name) == ['t-machine'] and got['noted'] == [] and M.at_rest(tmp_path / name)
    assert {n: M.tree(tmp_path / n) for n in untouched} == untouched
    # asked again there is nothing left - and a key that the home does not know at all reads nothing
    for name in ('t-ada', 't-nobody'):
        rc, a, out = home.answer('protection', 'rekey_all', name, '--unattended', '--yes')
        assert rc == 0 and what(a) == [], out[-900:]


def test_each_repository_is_asked_about_by_itself(tmp_path):
    home = made(tmp_path, BOTH)
    protect(home, BOTH)
    before = {n: M.tree(tmp_path / n) for n in BOTH}
    now = lambda: [n for n in BOTH if M.tree(tmp_path / n) != before[n]]
    # nobody to answer, or a command that asks nothing: nothing is done
    for more in ((), ('-q',)):
        rc, a, out = answered(home, '', 'protection', 'rekey_all', 't-ada', '--unattended', *more)
        assert rc != 0 and '--yes' in M.A_line(out) and now() == [], (more, out[-900:])
    # a call that is handed keys - a server's, for a person - is told nothing of the repositories
    rc, out = home.run(['-c', HANDED, UIDS['r-three']])
    got = M.said(out, 'HANDED')
    assert got[0] not in (0, None) and 'from a shell' in got[1] and 'r-one' not in out and now() == [], out[-900:]
    # a no, and a yes
    rc, a, out = answered(home, '\ny\n', 'protection', 'rekey_all', 't-ada', '--unattended')
    assert rc == 0 and what(a) == [('r-one', 'not wanted'), ('r-two', 'done')] and now() == ['r-two'], out[-900:]
    assert 'A new repository key for r-one, sealed for its readers without t-ada,' in M.A_line(out) and '1 of 2 have a new repository key now' in M.A_line(out)
    # the same command again names what is left
    rc, a, out = answered(home, 'yes\n', 'protection', 'rekey_all', 't-ada', '--unattended')
    assert rc == 0 and what(a) == [('r-one', 'done')] and now() == ['r-one', 'r-two'] and readers(home, 'r-one') == ['t-machine'], out[-900:]


def test_a_team_that_lost_a_member_reads_on_with_its_new_key(tmp_path):
    """The one who runs it opens the repositories through the team's key of before alone, and holds the new one."""
    repos = {'r-one': (('t-team',), False), 'r-two': (('t-team', 't-machine'), True)}
    home = made(tmp_path, repos, people = ('t-machine', 't-boss', 't-gone'))
    assert home.cx('protection.key', 'identity', 't-boss', '-q')[0] == 0
    rc, out = home.cx('protection.key', 'team', 't-team', '--holders+=t-boss', '--holders+=t-gone', '--team=made up', '-q')
    assert rc == 0, out[-600:]
    protect(home, repos)
    first = {n: M.tree(tmp_path / n) for n in repos}
    # with nothing in its place nobody of the team would open the one that is sealed for the team alone
    rc, a, out = home.answer('protection', 'rekey_all', 't-team', '--yes')
    assert rc != 0 and 'nobody would open the repository' in M.A_line(out) and {n: M.tree(tmp_path / n) for n in repos} == first, out[-900:]
    rc, out = home.cx('protection.key', 'team', 't-team-2', '--holders+=t-boss', '--team=made up', '-q')
    assert rc == 0, out[-600:]
    rc, a, out = home.answer('protection', 'rekey_all', 't-team', '--instead=t-team-2', '--yes')
    assert rc == 0 and what(a) == [('r-one', 'done'), ('r-two', 'done')], out[-1500:]
    assert readers(home, 'r-one') == ['t-team-2'] and readers(home, 'r-two') == ['t-machine', 't-team-2']
    rc, a, out = home.answer('protection', 'status', 'r-one', '--open')
    assert rc == 0 and not a['status'].get('not_opening') and a['key']['key_number'] == 2, out[-600:]
    # the member who left opens it no more, with the key of the team that they may have kept
    rc, out = home.cx('protection', 'status', 'r-one', '--open', '--identity=t-gone')
    assert rc != 0 and 'is not sealed for' in M.A_line(out), out[-600:]


def test_one_that_refuses_is_said_and_the_next_one_gets_its_new_key(tmp_path):
    home = made(tmp_path, BOTH)
    protect(home, BOTH)
    bad = tmp_path / 'r-one' / 'demo.person' / 'in-r-one' / '_desc.yaml.fpk'
    good = bad.read_bytes()
    bad.write_bytes(good[:-3] + b'...')
    before = M.tree(tmp_path / 'r-one')
    rc, a, out = home.answer('protection', 'rekey_all', 't-ada', '--unattended', '--yes')
    assert rc != 0 and what(a) == [('r-one', 'refused'), ('r-two', 'done')] and '1 of 2 repositories got no new key' in M.A_line(out), out[-1500:]
    assert M.tree(tmp_path / 'r-one') == before and readers(home, 'r-one') == ['t-ada', 't-machine'] and readers(home, 'r-two') == ['t-machine']
    bad.write_bytes(good)
    rc, a, out = home.answer('protection', 'rekey_all', 't-ada', '--unattended', '--yes')
    assert rc == 0 and what(a) == [('r-one', 'done')] and readers(home, 'r-one') == ['t-machine'], out[-900:]


@pytest.mark.parametrize('step', ['plan', 'flip'])
def test_a_repository_in_which_an_earlier_run_was_cut_is_gone_on_with(tmp_path, step):
    home = made(tmp_path, BOTH)
    protect(home, BOTH)
    first = M.reads(home, tmp_path / 'r-one')
    rc, out = home.run(['-c', C.CUT, str(tmp_path / 'r-one'), step, '1', 'after'])      # (a new key for the readers of today, cut)
    assert rc == 9, out[-600:]
    rc, a, out = home.answer('protection', 'rekey_all', 't-ada', '--unattended', '--yes')
    assert rc == 0 and what(a) == [('r-one', 'done'), ('r-two', 'done')] and 'is not finished' in M.A_line(out), out[-1500:]
    got = M.reads(home, tmp_path / 'r-one')
    assert got['not'] == 0 and got['clear'] == first['clear'] and got['noted'] == [] and M.at_rest(tmp_path / 'r-one')
    assert readers(home, 'r-one') == ['t-machine'] and readers(home, 'r-two') == ['t-machine']


def test_the_readers_of_today_are_changed_with_the_new_key(tmp_path):
    home = made(tmp_path, {'r-one': (('t-machine', 't-ada', 't-far'), True)}, people = ('t-machine', 't-ada', 't-far', 't-ben'))
    protect(home, {'r-one': (('t-machine', 't-ada', 't-far'), True)})
    # a reader whose key artifact is on no repository of this home stays: its public half is in the key file
    assert home.cx('protection.key', 'delete', 't-far', '--force', '-q')[0] == 0
    before = M.tree(tmp_path / 'r-one')
    for words, says in ((('--remove=t-nobody',), 'not a reader of this repository'), (('--remove=t-ada', '--for=t-machine'), 'said without --add and --remove'),
                        (('--remove=t-ada', '--undo'), 'said without --for')):
        rc, out = home.cx('protection', 'rekey', 'r-one', '--unattended', *words)
        assert rc != 0 and says in M.A_line(out) and M.tree(tmp_path / 'r-one') == before, out[-900:]
    rc, a, out = home.answer('protection', 'rekey', 'r-one', '--unattended', '--remove=t-ada', '--add=t-ben')
    assert rc == 0 and a.get('rekey') == 'done' and [n.split(',')[0] for n in a.get('no_longer_readers')] == ['t-ada'], out[-900:]
    assert readers(home, 'r-one') == ['t-ben', 't-far', 't-machine'] and M.reads(home, tmp_path / 'r-one')['not'] == 0
