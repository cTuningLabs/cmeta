"""
What a machine remembers of a protected repository, second part: a category whose definition is away for one run
of the index, and a name that is written while the repository did not open.

The first part (test_protected_remembered_stays.py) holds the records of a remembered repository through a run
that cannot read its descriptor. Here:

- a category that the remembered repository DEFINES ITSELF stays known to a run that carries the repository over:
  its index file stays, with every record; a folder elsewhere that carries the UID of one of its artifacts takes
  nothing, in that run and in the runs after it. With the plain repository FIRST in the home's list such a folder
  makes the pair that it makes while the descriptor is in its place: refused for everybody;
- the definition of a category away for one run - moved out of the plain repository that defines it, or out of
  the protected one - leaves the index file of the category in its place, reduced to the records of the remembered
  protected repository (the clear part alone); with the definition back the artifact is the one that it was, and
  what a holder writes is sealed. A file that holds no such record goes with the run, and a home with no protected
  repository removes such a file as it always did;
- a category without an index: a write that names no repository is refused also where the key file - or the
  sealed list - is in its place and opens nothing; a call that simply holds no key is asked nothing; a delete, a
  move, a rename and a copy by such a name are refused as an update is;
- a command that makes the artifact that it does not find (`update --create`, `set`, `get`) makes none under the
  name of an artifact of a repository that did not open; a name that stands nowhere is made as it always was; a
  shell that opens nothing by itself, and a call that was handed no key of the repository, are told nothing;
- the folder of the content as the home's own line names it: protect refuses it, and the way that its sentence
  names works; a remembered repository whose line names one stays locked;
- the commands of a repository on a core that lacks ONE name that their file asks for say so and write nothing,
  whichever name it is; the list of those names is the list of the names that the file asks for;
- a line of the home's list that says "unreachable", by hand, of a repository that a run carries over loses the
  word with that run;
- a category WITH an index is written by a name alone while the repository stays locked; status takes the folder
  however its path is written; a descriptor that goes away inside a holder's own command line takes no record;
  a plain folder whose owner gave it another UID is indexed under it.

Made-up names, throwaway keys of a made-up machine. Every step is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import ast
import importlib.util
import json
import os
import pathlib
import shutil

import pytest

import cmeta


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


S = _load('protected_remembered_helpers_2', 'test_protected_remembered_stays.py')
U, A = S.U, S.A

TEAM_FIRST, OPEN_FIRST = S.TEAM_FIRST, S.OPEN_FIRST
THING = 'team.thing,6a7b8c9d0e1f2031'
PLAIN = 'demo.plain,7b8c9d0e1f203142'
NOT_OPEN = 'did not open for this command'
OLDER_CORE = 'was not started again'

STATE = '''
import json, os, sys
from cmeta import CMeta, utils
cm = CMeta()
box, category = sys.argv[1], sys.argv[2]
rel = lambda p: os.path.relpath(str(p), box).replace(os.sep, '/')
folder = str(cm.repos.index_path)
out = {'files': sorted(f for f in os.listdir(folder) if f.endswith(cm.repos.index_extension)), 'kept': None, 'left out': [], 'aliases': []}
f = os.path.join(folder, category + cm.repos.index_extension)
if os.path.isfile(f):
    index = utils.files.safe_read_file(f, fail_on_error = False).get('data') or {}
    out['kept'] = sorted([uid, rel(x.get('path')), sorted(x.get('cmeta') or {})] for uid, x in (index.get(cm.repos.KEY_INDEX_UIDS) or {}).items())
    out['left out'] = sorted([uid, rel(x.get('path'))] for uid, xs in (index.get(cm.repos.KEY_INDEX_LEFT_OUT) or {}).items() for x in xs)
    out['aliases'] = sorted(index.get(cm.repos.KEY_INDEX_LOWERCASE_ALIASES) or {})
out['file'] = category + cm.repos.index_extension
print('STATE ' + json.dumps(out))
'''


def state(home, box, category):
    """The index file of one category as it lies in the home - a script of its own, no key: whether the file is
    there (`kept` None where it is not), the records that it keeps ([UID, folder, the words of the meta]), the
    folders that it left out, the aliases that it knows."""
    rc, said = home.run(['-c', STATE, str(box), category])
    line = [l for l in said.splitlines() if l.startswith('STATE ')]
    assert line, said[-800:]
    return json.loads(line[-1][6:])


def places(st):
    return [x[:2] for x in st['kept'] or []]


def definition(folder, name, more = ''):
    A.write(folder / 'category' / name.split(',')[0] / '_cmeta.yaml',
            "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n%s" % (name, A.CATEGORY_CATEGORY, more))
    A.write(folder / 'category' / name.split(',')[0] / 'api' / 'v1.py', A.CATEGORY_CODE)
    return folder / 'category' / name.split(',')[0]


def thing(folder, alias, uid, name, tag, category = THING):
    A.write(folder / category.split(',')[0] / alias / '_cmeta.yaml', 'artifact: %s,%s\ncategory: %s\ntags:\n- %s\nname: %s\n' % (alias, uid, category, tag, name))
    A.write(folder / category.split(',')[0] / alias / '_desc.yaml', U.PLANTED_TEXT)
    return folder / category.split(',')[0] / alias


def made_with_a_category_of_its_own(box, order):
    """As U.made (a repository that is protected and not sealed-only) - and the protected repository `r-team`
    defines the category team.thing itself; the made-up things t1 and t2 lie in it, and a plain category demo.plain
    of the repository of the definitions has one artifact, in the plain repository: (nobody, holder, the folders,
    t1's UID)."""
    nobody, holder = U.homes(box, 'warn')
    rc, out = nobody.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    defs = U.repo(box, 'r-defs', S.DEFS_UID)
    folders = {'r-open': U.repo(box, 'r-open', U.OPEN_UID), 'r-team': U.repo(box, 'r-team', U.TEAM_UID), 'r-defs': defs}
    for name, more in ((U.CATEGORIES['demo.person'], ''), (U.CATEGORIES['demo.note'], 'no_index: true\n'), (PLAIN, '')):
        definition(defs, name, more)
    team = folders['r-team']
    definition(team, THING)
    for folder in [defs] + [folders[n] for n in order]:
        assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert nobody.cx('--reindex', '-q')[0] == 0
    for category, alias, name in (('demo.person', 'p1', U.REAL), ('demo.person', 'p2', U.OTHER), ('team.thing', 't1', U.REAL), ('team.thing', 't2', U.OTHER)):
        rc, out = nobody.cx(category, 'add', 'r-team:' + alias, '--meta.name=' + name, '--tags=real', '-q')
        assert rc == 0, out
    for category, alias in (('demo.person', 'v1'), ('demo.plain', 'x1')):
        rc, out = nobody.cx(category, 'add', 'r-open:' + alias, '--meta.name=' + U.VISITOR, '--tags=plain', '-q')
        assert rc == 0, out
    assert nobody.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    assert nobody.cx('protection', 'protect', 'r-team', '--for=t-machine', '-q')[0] == 0
    return nobody, holder, folders, U.uid_of(team / 'team.thing' / 't1')


def line_of(home, name):
    listed = json.loads((pathlib.Path(home.path) / 'repos.json').read_text(encoding = 'utf-8'))
    return [line for p, line in listed.items() if os.path.basename(p) == name][0]


def write_line(home, name, change):
    """A hand that writes the home's own list: `change` is given the line of the folder `name`."""
    file = pathlib.Path(home.path) / 'repos.json'
    listed = json.loads(file.read_text(encoding = 'utf-8'))
    for p, line in listed.items():
        if os.path.basename(p) == name:
            change(line)
    new = file.with_name(file.name + '.by-hand')
    new.write_text(json.dumps(listed, indent = 2), encoding = 'utf-8')
    os.replace(str(new), str(file))


# ------------------------------------------------------ a category that the remembered repository defines itself

@pytest.mark.parametrize('run', list(S.RUNS))
@pytest.mark.parametrize('line', ['the clear line as it was', 'the clear line changed'])
def test_a_category_that_the_remembered_repository_defines_itself_stays_known_while_its_descriptor_is_away(tmp_path, line, run):
    """The run that carries the repository over passed its folder by whole - its `category/` too: the category was
    not known to the run, its index file went with the run, and a folder elsewhere had the UID of its artifact
    from the next run on."""
    nobody, holder, folders, uid = made_with_a_category_of_its_own(tmp_path, TEAM_FIRST)
    team, plain = folders['r-team'], folders['r-open']
    before = state(nobody, tmp_path, 'team.thing')
    assert [uid, 'r-team/team.thing/t1'] in places(before)
    first = U.asked(holder, 'team.thing', 'load', uid)
    assert first['rc'] == 0 and first['names'] == [U.REAL], first

    # somebody who writes folders and holds no key; then an index run by a call without the key
    planted = thing(plain, 't1', uid, U.PLANTED, 'planted')
    cmr, kept = S.the_hand(team, S.HANDS[0])
    if line.endswith('changed'):
        S.another_uid_in_the_clear_line(team / 'team.thing' / 't1', uid)
    rc, said = nobody.cx(*S.RUNS[run])
    assert rc == 0 and S.STAYS in S.one_line(said) and str(team) in said, said[-900:]
    now = state(nobody, tmp_path, 'team.thing')
    assert now['kept'] is not None and places(now) == places(before), (before, now)
    assert now['left out'] == [[uid, 'r-open/team.thing/t1']], now

    # the descriptor back as it was: the holder is answered as before, with no index run between
    cmr.write_bytes(kept)
    for again in (None, S.RUNS[run], ['repo', 'reindex', 'r-open', '-q']):
        if again:
            who = holder if again[0] == 'repo' else nobody
            assert who.cx(*again)[0] == 0
        a = U.asked(holder, 'team.thing', 'load', uid)
        assert a['rc'] == 0 and a['names'] == [U.REAL] and not S.answered(a, planted), (again, a)
        U.asked(holder, 'team.thing', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
        assert U.in_clear(tmp_path) == [], again
        assert places(state(nobody, tmp_path, 'team.thing')) == places(before), again


def test_with_the_plain_repository_first_a_folder_that_a_run_meets_under_the_uid_makes_the_pair_and_no_more(tmp_path):
    """The plain repository comes BEFORE the protected one in the home's list: a folder there that a run meets under
    the UID is the one that the index keeps, the artifact of the protected repository is the folder left out, and
    the pair answers nobody - with the descriptor away as with the descriptor in its place."""
    nobody, holder, folders, uid = made_with_a_category_of_its_own(tmp_path, OPEN_FIRST)
    team, plain = folders['r-team'], folders['r-open']
    planted = thing(plain, 't1', uid, U.PLANTED, 'planted')
    cmr, kept = S.the_hand(team, S.HANDS[0])
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert rc == 0 and S.STAYS in S.one_line(said), said[-900:]
    now = state(nobody, tmp_path, 'team.thing')
    assert [uid, 'r-open/team.thing/t1'] in places(now) and now['left out'] == [[uid, 'r-team/team.thing/t1']], now
    assert [x[1] for x in now['kept'] if x[0] != uid] == ['r-team/team.thing/t2'], now
    cmr.write_bytes(kept)
    for name in (uid, 't1'):
        a = U.asked(holder, 'team.thing', 'load', name)
        assert U.refused_for_both(a, uid, planted, team / 'team.thing' / 't1'), a
        w = U.asked(holder, 'team.thing', 'update', name, '--meta.salary=' + U.PRIVATE, '-q')
        assert w['rc'] != 0 and U.in_clear(tmp_path) == [], w
    # the other artifact of the repository is the one that it was
    a = U.asked(holder, 'team.thing', 'load', 't2')
    assert a['rc'] == 0 and a['names'] == [U.OTHER], a


# ------------------------------------------------------------ the definition of a category away for one index run

AWAY_RUNS = {'a run of another repository': ['repo', 'reindex', 'r-open', '-q'], 'a full rebuild': ['--reindex', '-q']}
BACK_RUNS = {'a run of the repository that defines it': None, 'a run of the plain repository': ['repo', 'reindex', 'r-open', '-q'],
             'a full rebuild': ['--reindex', '-q']}
DEFINITION_AWAY = [('r-defs', 'a run of another repository', 'a run of the repository that defines it', True),
                   ('r-defs', 'a run of another repository', 'a full rebuild', False),
                   ('r-defs', 'a full rebuild', 'a run of the plain repository', False),
                   ('r-defs', 'a full rebuild', 'a full rebuild', True),
                   ('r-team', 'a run of another repository', 'a run of the plain repository', True),
                   ('r-team', 'a run of another repository', 'a full rebuild', False),
                   ('r-team', 'a full rebuild', 'a run of the plain repository', True)]


@pytest.mark.parametrize('where,away,back,line', DEFINITION_AWAY,
                         ids = ['defined in %s, away for %s, back with %s%s' % (w, a, b, ', the clear line changed' if l else '') for w, a, b, l in DEFINITION_AWAY])
def test_the_definition_of_a_category_away_for_one_run_takes_no_record_of_a_remembered_repository(tmp_path, where, away, back, line):
    """The index file of a category that a run does not know went with that run, and with it every record of the
    category in the protected repository: when the definition was back, the run that met the category again had no
    record to weigh a folder elsewhere against."""
    nobody, holder, folders, thing_uid = made_with_a_category_of_its_own(tmp_path, TEAM_FIRST)
    team, plain, defs = folders['r-team'], folders['r-open'], folders['r-defs']
    if where == 'r-defs':
        category, alias, uid, name = 'demo.person', 'p1', U.uid_of(team / 'demo.person' / 'p1'), U.CATEGORIES['demo.person']
    else:
        category, alias, uid, name = 'team.thing', 't1', thing_uid, THING
    before = state(nobody, tmp_path, category)
    of_team = [x for x in places(before) if x[1].startswith('r-team/')]
    assert len(of_team) == 2 and before['file'] in before['files']

    # the hand: the definition moved out of its repository, a folder under the UID elsewhere, the clear line
    aside = tmp_path / 'the-definition-aside'
    shutil.move(str(folders[where] / 'category' / category), str(aside))
    planted = thing(plain, alias, uid, U.PLANTED, 'planted', category = name)
    if line:
        S.another_uid_in_the_clear_line(team / category / alias, uid)
    assert nobody.cx(*AWAY_RUNS[away])[0] == 0
    now = state(nobody, tmp_path, category)
    assert now['kept'] is not None and before['file'] in now['files'], now
    assert places(now) == of_team and now['left out'] == [], now                # (the records of the remembered repository, and no other)
    assert all(set(x[2]) <= S.CLEAR for x in now['kept']), now                 # (the clear part alone)
    assert now['aliases'] == sorted(x[1].split('/')[-1] for x in of_team), now

    # the definition back; then the run that meets the category again, by a call without the key
    shutil.move(str(aside), str(folders[where] / 'category' / category))
    assert nobody.cx(*(BACK_RUNS[back] or ['repo', 'reindex', where, '-q']))[0] == 0
    then = state(nobody, tmp_path, category)
    assert [x for x in places(then) if x[1].startswith('r-team/')] == of_team, then
    assert [uid, 'r-open/%s/%s' % (category, alias)] not in places(then), then
    a = U.asked(holder, category, 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL] and not S.answered(a, planted), a
    U.asked(holder, category, 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert U.in_clear(tmp_path) == []
    if category == 'demo.person':
        v = U.asked(nobody, 'demo.person', 'load', 'v1')                       # (what is plain is read again, as always)
        assert v['rc'] == 0 and v['names'] == [U.VISITOR], v


def test_the_index_file_of_a_category_that_no_run_knows_goes_where_it_holds_no_record_of_a_remembered_repository(tmp_path):
    nobody, holder, folders, uid = made_with_a_category_of_its_own(tmp_path, TEAM_FIRST)
    defs = folders['r-defs']
    before = state(nobody, tmp_path, 'demo.plain')
    assert places(before) and before['file'] in before['files']
    aside = tmp_path / 'the-definition-aside'
    shutil.move(str(defs / 'category' / 'demo.plain'), str(aside))
    assert nobody.cx('repo', 'reindex', 'r-open', '-q')[0] == 0
    now = state(nobody, tmp_path, 'demo.plain')
    assert now['kept'] is None and before['file'] not in now['files'], now
    shutil.move(str(aside), str(defs / 'category' / 'demo.plain'))
    assert nobody.cx('repo', 'reindex', 'r-defs', '-q')[0] == 0
    assert places(state(nobody, tmp_path, 'demo.plain')) == places(before)


@pytest.mark.parametrize('away', list(AWAY_RUNS))
def test_the_index_file_of_a_category_whose_definition_is_away_keeps_the_clear_part_alone_and_no_record_whose_folder_is_gone(tmp_path, away):
    """The index of a home that held the repository in clear keeps the WHOLE meta of each artifact; it is put back
    by hand - what a home holds that indexed the repository before it was sealed elsewhere, and whose machine has
    opened it since. A program removes the folder of p2, and the definition of the category is away for a run
    WITHOUT the key: the file of the category stays for the record of p1 - reduced to the clear part, as a record
    that stands is in a category that the run knows -, and keeps no record of p2: no folder lies at its path, and
    that is so for every call."""
    nobody, holder, folders, thing_uid = made_with_a_category_of_its_own(tmp_path, TEAM_FIRST)
    team, defs = folders['r-team'], folders['r-defs']
    index, kept_index = tmp_path / 'home' / 'index', tmp_path / 'index-of-the-clear-time'
    rc, said = holder.cx('protection', 'unprotect', 'r-team', '--unattended', '-q')
    assert rc == 0, said[-600:]
    clear_time = state(nobody, tmp_path, 'demo.person')
    of_team = [x for x in clear_time['kept'] if x[1].startswith('r-team/')]
    assert len(of_team) == 2 and all(set(x[2]) - S.CLEAR for x in of_team), clear_time                # (the state: the whole meta is in the index)
    shutil.copytree(index, kept_index)
    rc, said = nobody.cx('protection', 'protect', 'r-team', '--unattended', '-q')
    assert rc == 0, said[-600:]
    shutil.rmtree(index)
    shutil.copytree(kept_index, index)
    assert [x for x in state(nobody, tmp_path, 'demo.person')['kept'] if x[1].startswith('r-team/')] == of_team

    shutil.rmtree(team / 'demo.person' / 'p2')
    aside = tmp_path / 'the-definition-aside'
    shutil.move(str(defs / 'category' / 'demo.person'), str(aside))
    assert nobody.cx(*AWAY_RUNS[away])[0] == 0
    now = state(nobody, tmp_path, 'demo.person')
    assert now['kept'] is not None and places(now) == [x[:2] for x in of_team if x[1].endswith('/p1')], now
    assert all(set(x[2]) <= S.CLEAR for x in now['kept']), now
    assert now['aliases'] == ['p1'] and now['left out'] == [], now

    shutil.move(str(aside), str(defs / 'category' / 'demo.person'))
    assert nobody.cx('repo', 'reindex', 'r-defs', '-q')[0] == 0
    a = U.asked(holder, 'demo.person', 'load', 'p1')
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


@pytest.mark.parametrize('planted_as', ['p1', 'zz'], ids = ['under the same alias', 'under another alias'])
def test_the_folder_that_was_left_out_takes_the_record_in_the_index_file_of_a_category_whose_definition_is_away(tmp_path, planted_as):
    """The plain repository comes BEFORE the protected one in the home's list, and a run met a folder there under the
    UID of p1: the index keeps that folder, and the artifact of the protected repository is the folder LEFT OUT -
    the pair answers nobody, and while the repository does not open no artifact is made under the name of p1 (the
    alias of a folder left out is asked too). The definition of the category is away for a run: the file of the
    category stays with the records of the remembered repository alone - the record of the plain folder goes with
    the run -, and the folder that was left out takes the record under its UID, with its OWN alias. So, with the
    definition back and the category made known again by a command that reads no folder, the holder finds the
    artifact, and what the holder writes by its name is written into it, sealed - it was "not found" there, and an
    `update --create` made a twin in clear in another repository. A run that reads the plain repository again
    meets the pair again."""
    nobody, holder, folders, thing_uid = made_with_a_category_of_its_own(tmp_path, OPEN_FIRST)
    team, plain, defs = folders['r-team'], folders['r-open'], folders['r-defs']
    uid, other = U.uid_of(team / 'demo.person' / 'p1'), U.uid_of(team / 'demo.person' / 'p2')
    planted = thing(plain, planted_as, uid, U.PLANTED, 'planted', category = U.CATEGORIES['demo.person'])
    assert nobody.cx('repo', 'reindex', 'r-open', '-q')[0] == 0
    pair = state(nobody, tmp_path, 'demo.person')
    assert [uid, 'r-open/demo.person/' + planted_as] in places(pair) and pair['left out'] == [[uid, 'r-team/demo.person/p1']], pair    # (the state: reached)
    key_file = team / '_cmr.protected.fpk'
    the_key_file = key_file.read_bytes()
    local = tmp_path / 'home' / 'repos' / 'local'
    named = folders_named(tmp_path, 'p1', 'P1')

    def no_maker_makes_one(told):
        # (the repository does not open - its key file is taken away: a command that would MAKE an artifact under
        # the name of p1 - its alias, its UID - makes none, and writes nothing in clear)
        key_file.unlink()
        files = U.files_of(local) if local.is_dir() else {}
        for name in ('p1', 'P1', uid, 'p1,' + uid):
            a = U.asked(holder, 'demo.person', 'update', name, '--create', '--meta.salary=' + U.PRIVATE, '-q')
            assert a['rc'] != 0, (name, a)
            if name in told:
                assert 'is the name of an artifact in a protected repository' in a['error'] and 'Nothing is made' in a['error'], (name, a)
        assert U.in_clear(tmp_path) == [] and (U.files_of(local) if local.is_dir() else {}) == files and folders_named(tmp_path, 'p1', 'P1') == named
        key_file.write_bytes(the_key_file)

    # the pair: where the folder of the plain repository carries another alias, the alias of p1 is the alias of a
    # folder LEFT OUT alone - no lookup finds it, and the maker is told why it makes nothing
    no_maker_makes_one(('p1', 'P1') if planted_as != 'p1' else ())

    aside = tmp_path / 'the-definition-aside'
    shutil.move(str(defs / 'category' / 'demo.person'), str(aside))
    assert nobody.cx('repo', 'reindex', 'r-open', '-q')[0] == 0
    now = state(nobody, tmp_path, 'demo.person')
    assert now['kept'] is not None and sorted(places(now)) == sorted([[uid, 'r-team/demo.person/p1'], [other, 'r-team/demo.person/p2']]), now
    assert now['left out'] == [] and now['aliases'] == ['p1', 'p2'] and all(set(x[2]) <= S.CLEAR for x in now['kept']), now

    # the definition is back, and the category is made known again by a command that reads no folder: the file of
    # the category is the one of that run
    shutil.move(str(aside), str(defs / 'category' / 'demo.person'))
    assert nobody.cx('category', 'reindex', 'r-defs:demo.person', '-q')[0] == 0
    known = state(nobody, tmp_path, 'demo.person')
    assert sorted(places(known)) == sorted(places(now)) and known['left out'] == [] and known['aliases'] == ['p1', 'p2'], known   # (the state: reached)
    no_maker_makes_one(('p1', 'P1', uid, 'p1,' + uid))

    # everything opens: the holder finds the artifact by its alias and by its UID, and writes into it
    for name in ('p1', uid):
        a = U.asked(holder, 'demo.person', 'load', name)
        assert a['rc'] == 0 and a['names'] == [U.REAL] and not S.answered(a, planted), (name, a)
    w = U.asked(holder, 'demo.person', 'update', 'p1', '--create', '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] == 0 and [p for p in w['paths'] if not p.startswith(str(team))] == [], w
    assert U.in_clear(tmp_path) == [] and folders_named(tmp_path, 'p1', 'P1') == named

    # a run that reads the plain repository meets the pair again
    assert nobody.cx('repo', 'reindex', 'r-open', '-q')[0] == 0
    then = state(nobody, tmp_path, 'demo.person')
    for name in (uid, 'p1'):
        a = U.asked(holder, 'demo.person', 'load', name)
        assert not S.answered(a, planted), (a, then)
        w = U.asked(holder, 'demo.person', 'update', name, '--meta.salary2=' + U.PRIVATE, '-q')
        assert U.in_clear(tmp_path) == [], (w, then)
    a = U.asked(holder, 'demo.person', 'load', 'p2')
    assert a['rc'] == 0 and a['names'] == [U.OTHER], a


@pytest.mark.parametrize('run', list(AWAY_RUNS))
def test_a_home_with_no_protected_repository_removes_the_index_file_of_a_category_that_a_run_does_not_know(tmp_path, run):
    nobody, holder = U.homes(tmp_path, 'warn')
    defs = U.repo(tmp_path, 'r-defs', S.DEFS_UID)
    plain = U.repo(tmp_path, 'r-open', U.OPEN_UID)
    definition(defs, U.CATEGORIES['demo.person'])
    for folder in (defs, plain):
        assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert nobody.cx('--reindex', '-q')[0] == 0
    assert nobody.cx('demo.person', 'add', 'r-open:v1', '--meta.name=' + U.VISITOR, '--tags=plain', '-q')[0] == 0
    before = state(nobody, tmp_path, 'demo.person')
    assert places(before) and before['file'] in before['files']
    aside = tmp_path / 'the-definition-aside'
    shutil.move(str(defs / 'category' / 'demo.person'), str(aside))
    assert nobody.cx(*AWAY_RUNS[run])[0] == 0
    now = state(nobody, tmp_path, 'demo.person')
    assert now['kept'] is None and before['file'] not in now['files'], now
    shutil.move(str(aside), str(defs / 'category' / 'demo.person'))
    assert nobody.cx('repo', 'reindex', 'r-defs', '-q')[0] == 0
    assert places(state(nobody, tmp_path, 'demo.person')) == places(before)


# ------------------------------------------- a category without an index: a key file or a list that opens nothing

OPENS_NOTHING = [('other bytes in the key file', False), ('other bytes in the key file', True), ('other bytes in the sealed list', True)]


@pytest.mark.parametrize('hand,strict', OPENS_NOTHING, ids = ['%s, %s' % (h, 'sealed-only' if s else 'protected') for h, s in OPENS_NOTHING])
def test_a_category_without_an_index_is_not_written_by_a_name_alone_while_a_file_in_its_place_opens_nothing(tmp_path, hand, strict):
    """The key file REPLACED by bytes that open nothing (not taken away), or the sealed list: every file of the
    repository is in its place, and the folder does not "stay locked" - and nothing of it is read. The holder's
    update by the UID landed in the folder of another repository, in clear."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = strict)
    team, plain = folders['r-team'], folders['r-open']
    rc, said = holder.cx('demo.note', 'add', 'r-team:n1', '--meta.name=A made-up note', '--tags=note', '-q')
    assert rc == 0, said[-600:]
    note_uid = U.uid_of(team / 'demo.note' / 'n1')
    U.person(plain, 'n5', '93a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')
    planted = U.person(plain, 'n1', note_uid, U.PLANTED, U.PLANTED_TEXT, 'planted', 'demo.note')
    file = team / ('_cmr.sealed.fpk' if hand.endswith('sealed list') else '_cmr.protected.fpk')
    kept = file.read_bytes()
    file.write_bytes(b'made-up bytes under the name of a file of the repository\n')
    before = {n: U.files_of(f) for n, f in folders.items()}

    # the machine whose key opens by itself asked for the repository, and it did not open
    for name in (note_uid, 'n1', 'n5', 'n*'):
        for words in (['update', name, '--meta.salary=' + U.PRIVATE, '-q'], ['set', name, '--meta.salary=' + U.PRIVATE, '-q']):
            if words[0] == 'set' and '*' in name:
                continue                                                        # (a `set` names one artifact)
            a = U.asked(holder, 'demo.note', *words)
            assert a['rc'] != 0 and S.NO_INDEX in a['error'] and NOT_OPEN in a['error'] and S.LOCKED not in a['error'] and \
                str(team) in a['error'] and '"<repository>:%s"' % name in a['error'] and 'Nothing is written' in a['error'], (words, a)
    for words in (['delete', note_uid, '-f', '-q'], ['move', note_uid, 'n1moved', '-q'], ['copy', note_uid, 'r-open:n1copy', '-q']):
        a = U.asked(holder, 'demo.note', *words)
        assert a['rc'] != 0 and S.NO_INDEX in a['error'] and NOT_OPEN in a['error'] and 'Nothing is done' in a['error'], (words, a)
    assert {n: U.files_of(f) for n, f in folders.items()} == before and U.in_clear(tmp_path) == []

    # a call that simply holds no key is asked nothing: the repository is hidden from it, as it always was
    a = U.asked(nobody, 'demo.note', 'update', 'n5', '--meta.more=x', '-q')
    assert a['rc'] == 0 and a['names'] == [U.VISITOR], a
    # a name with its repository in front names what is meant
    a = U.asked(holder, 'demo.note', 'update', 'r-open:n5', '--meta.more=y', '-q')
    assert a['rc'] == 0 and a['names'] == [U.VISITOR], a

    # the file back: the note is the one that it was
    file.write_bytes(kept)
    a = U.asked(holder, 'demo.note', 'load', 'r-team:n1')
    assert a['rc'] == 0 and a['names'] == ['A made-up note'] and not S.answered(a, planted), a


def test_a_delete_a_move_and_a_copy_by_a_name_alone_are_refused_as_an_update_is_while_the_repository_stays_locked(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team, plain = folders['r-team'], folders['r-open']
    assert holder.cx('demo.note', 'add', 'r-team:n1', '--meta.name=A made-up note', '--tags=note', '-q')[0] == 0
    note_uid = U.uid_of(team / 'demo.note' / 'n1')
    planted = U.person(plain, 'n1', note_uid, U.PLANTED, U.PLANTED_TEXT, 'planted', 'demo.note')

    # the repository opens: a delete by a name that lies in one folder is done as it always was
    U.person(plain, 'n6', '95a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')
    a = U.asked(holder, 'demo.note', 'delete', 'n6', '-f', '-q')
    assert a['rc'] == 0 and not (plain / 'demo.note' / 'n6').exists(), a

    (team / '_cmr.protected.fpk').unlink()
    before = {n: U.files_of(f) for n, f in folders.items()}
    for who in (holder, nobody):
        for words, what in ((['delete', note_uid, '-f', '-q'], 'deleting'), (['delete', 'n1', '-f', '-q'], 'deleting'),
                            (['move', note_uid, 'n1moved', '-q'], 'moving'), (['move', 'n1', 'r-open:n1there', '-q'], 'moving'),
                            (['copy', note_uid, 'r-open:n1copy', '-q'], 'copying')):
            a = U.asked(who, 'demo.note', *words)
            assert a['rc'] != 0 and a['error'].startswith(what + ' an artifact refused') and S.NO_INDEX in a['error'] and \
                S.LOCKED in a['error'] and 'Nothing is done' in a['error'] and str(planted) in a['error'], (words, a)
    assert {n: U.files_of(f) for n, f in folders.items()} == before

    # a name with its repository in front names what is meant
    a = U.asked(holder, 'demo.note', 'copy', 'r-open:n1', 'r-open:n1copy', '-q')
    assert a['rc'] == 0 and (plain / 'demo.note' / 'n1copy').is_dir(), a
    a = U.asked(holder, 'demo.note', 'delete', 'r-open:n1copy', '-f', '-q')
    assert a['rc'] == 0 and not (plain / 'demo.note' / 'n1copy').exists(), a


# ----------------------------------------- a command that makes the artifact that it does not find, and a hidden name

MAKERS = {'update --create': lambda name: ['update', name, '--create', '--meta.salary=' + U.PRIVATE, '-q'],
          'set': lambda name: ['set', name, '--meta.salary=' + U.PRIVATE, '-q'],
          'get': lambda name: ['get', name, '--meta.salary=' + U.PRIVATE, '-q']}
STATES = ['the key file taken away', 'other bytes in the key file']


def folders_named(box, *names):
    return sorted(str(p.relative_to(box)).replace('\\', '/') for p in pathlib.Path(box).rglob('*')
                  if p.is_dir() and p.name in names and not str(p.relative_to(box)).startswith('pt-'))


@pytest.mark.parametrize('how', STATES)
@pytest.mark.parametrize('command', list(MAKERS))
def test_no_artifact_is_made_under_the_name_of_one_that_is_hidden_because_its_repository_did_not_open(tmp_path, command, how):
    """`update p1 --create`, `set p1`, `get p1` by the holder while the repository did not open: the name was "not
    found", the command made the artifact where a name without a repository goes - the home's own repository - and
    wrote the value there in clear."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    assert holder.cx('demo.note', 'add', 'r-team:n1', '--meta.name=A made-up note', '--tags=note', '-q')[0] == 0

    # the repository opens: the command writes into the artifact that is there, sealed
    for category, name in (('demo.person', 'p1'), ('demo.note', 'n1')):
        a = U.asked(holder, category, *MAKERS[command](name))
        assert a['rc'] == 0, (category, a)
    assert U.in_clear(tmp_path) == [] and folders_named(tmp_path, 'p1', 'n1') == ['r-team/demo.note/n1', 'r-team/demo.person/p1']

    key_file = team / '_cmr.protected.fpk'
    if how == STATES[0]:
        key_file.unlink()
    else:
        key_file.write_bytes(b'made-up bytes under the name of a key file\n')
    said_how = S.LOCKED if how == STATES[0] else NOT_OPEN
    files = U.files_of(tmp_path / 'home' / 'repos' / 'local') if (tmp_path / 'home' / 'repos' / 'local').is_dir() else {}

    # with an index: a record of the name stands in the repository - by the alias, by the UID, by both
    for name in ('p1', uid, 'p1,' + uid, 'P1'):
        a = U.asked(holder, 'demo.person', *MAKERS[command](name))
        assert a['rc'] != 0 and a['paths'] == [], (name, a)
        if name not in (uid, 'p1,' + uid):                                      # (a new artifact is given no UID of a protected one: said by `add` itself)
            assert 'is the name of an artifact in a protected repository' in a['error'] and said_how in a['error'] and \
                str(team) in a['error'] and 'Nothing is made' in a['error'], (name, a)
    # without one: the name may be the name of an artifact there
    for name in ('n1', 'n9'):
        a = U.asked(holder, 'demo.note', *MAKERS[command](name))
        assert a['rc'] != 0 and S.NO_INDEX in a['error'] and said_how in a['error'] and 'it met nothing elsewhere' in a['error'] and \
            'Nothing is made' in a['error'], (name, a)
    assert U.in_clear(tmp_path) == [] and folders_named(tmp_path, 'p1', 'n1', 'n9', 'P1') == ['r-team/demo.note/n1', 'r-team/demo.person/p1']
    assert (U.files_of(tmp_path / 'home' / 'repos' / 'local') if (tmp_path / 'home' / 'repos' / 'local').is_dir() else {}) == files

    # a name that stands nowhere is made as it always was; and a name with its repository in front
    a = U.asked(holder, 'demo.person', *MAKERS[command]('p9'))
    assert a['rc'] == 0 and folders_named(tmp_path, 'p9') and not folders_named(tmp_path, 'p9')[0].startswith('r-team/'), a
    a = U.asked(holder, 'demo.person', *MAKERS[command]('r-open:p1'))
    assert a['rc'] == 0 and 'r-open/demo.person/p1' in folders_named(tmp_path, 'p1'), a


@pytest.mark.parametrize('how', STATES)
def test_a_name_whose_folder_in_the_repository_that_did_not_open_is_gone_is_the_name_of_no_hidden_artifact(tmp_path, how):
    """The repository did not open, and the folder of p2 in it was removed - by a hand, by a sync. The index still
    keeps a record of p2 (no run looked at the folder since), and a place where nothing lies is empty for every
    call: `update p2 --create` makes its own artifact where a name without a repository goes, as it always did.
    The name of p1, whose folder is there, is refused."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    key_file = team / '_cmr.protected.fpk'
    if how == STATES[0]:
        key_file.unlink()
    else:
        key_file.write_bytes(b'made-up bytes under the name of a key file\n')
    shutil.rmtree(team / 'demo.person' / 'p2')
    a = U.asked(holder, 'demo.person', 'update', 'p2', '--create', '--meta.more=x', '-q')
    made = folders_named(tmp_path, 'p2')
    assert a['rc'] == 0 and len(made) == 1 and not made[0].startswith('r-team/'), (a, made)
    a = U.asked(holder, 'demo.person', 'update', 'p1', '--create', '--meta.more=x', '-q')
    assert a['rc'] != 0 and 'is the name of an artifact in a protected repository' in a['error'], a
    assert folders_named(tmp_path, 'p1') == ['r-team/demo.person/p1']


def test_a_shell_that_opens_nothing_by_itself_makes_its_own_artifact_as_it_always_did(tmp_path):
    """A call that simply holds no key of the repository: the repository is hidden from it, as every protected
    repository whose key a call does not hold, and nothing says what it holds."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    a = U.asked(nobody, 'demo.person', 'update', 'p1', '--create', '--meta.more=x', '-q')
    assert a['rc'] == 0 and len(a['paths']) == 1 and not a['paths'][0].startswith(str(folders['r-team'])), a
    assert 'protected' not in a['error'] and U.in_clear(tmp_path) == []


HANDED = '''
import base64, json, os, sys
from cmeta import CMeta
from cmeta import protected as pr
team_uid, which = sys.argv[1], sys.argv[2]
category, name = (sys.argv[3], sys.argv[4]) if len(sys.argv) > 4 else ('demo.person', 'p1')
cm = CMeta()
pr.home_of(cm)
keys = {}
if which.startswith('a key'):
    keys = {team_uid: base64.urlsafe_b64encode(os.urandom(32)).decode('ascii').rstrip('=')}       # a made-up key: never printed
r = cm.access({'category': category, 'command': 'update', 'arg1': name, 'create': True, 'meta': {'more': 'x'}, 'con': False, pr.WORD: keys})
keys = None
print('HANDED ' + json.dumps({'rc': r.get('return'), 'error': str(r.get('error') or '')[:400]}))
'''


@pytest.mark.parametrize('which', ['no key', 'a key', 'no key, on a machine whose keys open by themselves',
                                   'no key, the key file holds other bytes, on a machine whose keys open by themselves',
                                   'a key of another repository'])
def test_a_call_that_was_handed_no_key_of_the_repository_is_told_nothing_and_one_that_was_handed_one_is_refused(tmp_path, which):
    """A program that hands keys with its call (a server's call for a person), while the folder stays locked: with
    no key of the repository the call is told nothing of what the repository holds - it makes its own artifact, as
    it did; with a key under the UID of the repository it is a holder's call, and no twin is made. A machine whose
    keys open by themselves changes nothing for a call that was handed its keys: they are not the machine's - also
    where the key file is in its place and opens nothing. A key that was handed under the UID of ANOTHER repository
    is no key of this one: such a call is told nothing either."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    if 'other bytes' in which:
        (folders['r-team'] / '_cmr.protected.fpk').write_bytes(b'made-up bytes under the name of a key file\n')
    else:
        (folders['r-team'] / '_cmr.protected.fpk').unlink()
    rc, said = (holder if 'by themselves' in which else nobody).run(['-c', HANDED, U.OPEN_UID if 'another repository' in which else U.TEAM_UID, which])
    line = [l for l in said.splitlines() if l.startswith('HANDED ')]
    assert line, said[-1200:]
    answer = json.loads(line[-1][7:])
    made = [f for f in folders_named(tmp_path, 'p1') if not f.startswith('r-team/')]
    if which != 'a key':
        assert answer['rc'] == 0 and 'protected' not in answer['error'] and len(made) == 1, (answer, made)
    else:
        assert answer['rc'] != 0 and 'is the name of an artifact in a protected repository' in answer['error'] and made == [], (answer, made)


def test_in_a_category_without_an_index_a_call_that_was_handed_its_keys_is_not_taken_for_the_machine_s_own(tmp_path):
    """The key file is in its place and opens nothing, on a machine whose keys open by themselves. The machine's own
    command line asked for the key, and is told that the repository did not open: its write by a name alone is
    refused. A program that hands its keys with the call - an empty set - did not ask the machine for them: the
    repository is hidden from it, as from every call that holds no key of it, and its write goes on as it always
    did."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    assert holder.cx('demo.note', 'add', 'r-team:n1', '--meta.name=A made-up note', '--tags=note', '-q')[0] == 0
    (folders['r-team'] / '_cmr.protected.fpk').write_bytes(b'made-up bytes under the name of a key file\n')
    a = U.asked(holder, 'demo.note', 'update', 'n1', '--create', '--meta.more=x', '-q')
    assert a['rc'] != 0 and NOT_OPEN in a['error'] and folders_named(tmp_path, 'n1') == ['r-team/demo.note/n1'], a
    rc, said = holder.run(['-c', HANDED, U.TEAM_UID, 'no key', 'demo.note', 'n1'])
    line = [l for l in said.splitlines() if l.startswith('HANDED ')]
    assert line, said[-1200:]
    answer = json.loads(line[-1][7:])
    made = [f for f in folders_named(tmp_path, 'n1') if not f.startswith('r-team/')]
    assert answer['rc'] == 0 and 'protected' not in answer['error'] and len(made) == 1, (answer, made)


# ------------------------------------------------- the folder of the content, as the home's own line names it too

def test_protect_refuses_a_content_subfolder_that_the_home_s_own_line_still_names(tmp_path):
    """`cx repo plug --subdir` writes the subfolder into the descriptor AND into the folder's line of the home's
    list, and the index goes by the line. With the line taken out of the descriptor alone, protect went on: "0
    file(s) sealed", and the meta of every artifact lay whole in clear in the subfolder."""
    nobody, holder = U.homes(tmp_path, 'warn')
    rc, out = nobody.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    defs = U.repo(tmp_path, 'r-defs', S.DEFS_UID)
    definition(defs, U.CATEGORIES['demo.person'])
    team = tmp_path / 'r-team'
    team.mkdir()
    assert nobody.cx('repo', 'plug', str(defs), '-q')[0] == 0
    assert nobody.cx('repo', 'plug', str(team), '--subdir=content', '-q')[0] == 0
    assert (line_of(nobody, 'r-team').get('meta') or {}).get('subdir') == 'content'
    assert nobody.cx('--reindex', '-q')[0] == 0
    rc, out = nobody.cx('demo.person', 'add', 'r-team:p1', '--meta.name=' + U.REAL, '--meta.salary=' + U.PRIVATE, '--tags=real', '-q')
    assert rc == 0 and (team / 'content' / 'demo.person' / 'p1').is_dir(), out[-600:]
    assert nobody.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    protect = ['protection', 'protect', 'r-team', '--for=t-machine', '-q']

    # the line out of the FILE (what the first refusal names): the home's line still names the subfolder
    cmr = team / '_cmr.yaml'
    cmr.write_text('\n'.join(l for l in cmr.read_text(encoding = 'utf-8').split('\n') if not l.startswith('subdir:')), encoding = 'utf-8')
    before = U.files_of(team)
    rc, said = nobody.cx(*protect)
    assert rc != 0 and 'names a subfolder for the content of this repository' in S.one_line(said) and 'of its line' in S.one_line(said) and \
        'Nothing is done' in said and 'cx repo unplug' in said, said[-900:]
    assert U.files_of(team) == before and S.kept_words(nobody).get('r-team') is None
    rc, a, said = nobody.answer('protection', 'status', 'r-team')
    assert rc == 0 and not a.get('protected'), said[-600:]

    # the way that the sentence names: the content into the repository's own folder, unplug, plug
    shutil.move(str(team / 'content' / 'demo.person'), str(team / 'demo.person'))
    (team / 'content').rmdir()
    assert nobody.cx('repo', 'unplug', str(team), '-q')[0] == 0
    assert nobody.cx('repo', 'plug', str(team), '-q')[0] == 0
    assert (line_of(nobody, 'r-team').get('meta') or {}).get('subdir') is None
    rc, said = nobody.cx(*protect)
    assert rc == 0, said[-900:]
    assert U.in_clear(team) == [] and U.in_clear(tmp_path / 'home') == []
    a = U.asked(holder, 'demo.person', 'load', 'p1')
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


def test_a_remembered_repository_whose_line_of_the_home_s_list_names_a_subfolder_stays_locked(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    records = S.records_of(nobody, tmp_path)
    write_line(nobody, 'r-team', lambda line: line.setdefault('meta', {}).__setitem__('subdir', 'x'))
    (team / 'x').mkdir()
    for who, words in ((holder, ['repo', 'reindex', 'r-team', '-q']), (nobody, ['repo', 'reindex', 'r-open', '-q'])):
        who.cx(*words)
        assert S.places(S.records_of(nobody, tmp_path)) == S.places(records), words
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [], a
    w = U.asked(holder, 'demo.person', 'add', 'r-team:p9', '--meta.salary=' + U.PRIVATE, '-q')
    assert w['rc'] != 0 and U.in_clear(tmp_path) == [] and list((team / 'x').iterdir()) == [], w
    rc, a, said = holder.answer('protection', 'status', str(team))
    assert rc == 0 and a['status'].get('stays_locked') == 'subdir_line' and a['status'].get('content_in_subfolder') and \
        'cx repo unplug' in S.one_line(said), said[-900:]

    # the word out of the line again: the repository is what it was
    write_line(nobody, 'r-team', lambda line: line['meta'].pop('subdir'))
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a
    assert S.places(S.records_of(nobody, tmp_path)) == S.places(records)


@pytest.mark.parametrize('word', [7, ['x'], True, 0, False], ids = ['a number', 'a list', 'a yes', 'a zero', 'a no'])
def test_a_word_subdir_of_the_home_s_line_that_is_no_text_is_never_read_as_none(tmp_path, word):
    """A hand - or a program - wrote the word `subdir` into the folder's line of the home's list as something that is
    no text. It is not read as "the line names no subfolder": the repository stays locked, as with a text there.
    And every index run of the home ends as an index run does - it ended in a traceback at that word -, says the
    word, and takes no record of the repository away."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    records = S.places(S.records_of(nobody, tmp_path))
    write_line(nobody, 'r-team', lambda line: line.setdefault('meta', {}).__setitem__('subdir', word))
    rc, a, said = holder.answer('protection', 'status', str(team))
    assert rc == 0 and a['status'].get('stays_locked') == 'subdir_line', (rc, a.get('status'), said[-600:])
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] != 0 and a['names'] == [], a
    for who, words in ((holder, ['repo', 'reindex', 'r-open', '-q']), (nobody, ['--reindex', '-q']), (holder, ['--reindex', '-q'])):
        rc, said = who.cx(*words)
        assert rc == 0 and 'Traceback' not in said, (words, said[-1200:])
        if words[0] == '--reindex':
            assert 'the word "subdir" of the repository in' in S.one_line(said) and 'is no text (%r)' % (word,) in S.one_line(said), (words, said[-1200:])
        assert S.places(S.records_of(nobody, tmp_path)) == records, words
    write_line(nobody, 'r-team', lambda line: line['meta'].pop('subdir'))
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


def test_a_word_subdir_that_is_no_text_in_the_line_of_a_plain_repository_ends_no_index_run_in_a_traceback(tmp_path):
    """A home with no protected repository, and the same hand in the line of a plain repository: the word is read
    as the name that it is written as - a folder `False`, which is not there, so nothing of the repository is read -,
    it is said, and no index run ends in a traceback. With the word out of the line the repository is what it was."""
    nobody, holder = U.homes(tmp_path, 'warn')
    defs = U.repo(tmp_path, 'r-defs', S.DEFS_UID)
    plain = U.repo(tmp_path, 'r-open', U.OPEN_UID)
    definition(defs, U.CATEGORIES['demo.person'])
    for folder in (defs, plain):
        assert nobody.cx('repo', 'plug', str(folder), '-q')[0] == 0
    assert nobody.cx('--reindex', '-q')[0] == 0
    assert nobody.cx('demo.person', 'add', 'r-open:v1', '--meta.name=' + U.VISITOR, '--tags=plain', '-q')[0] == 0
    before = places(state(nobody, tmp_path, 'demo.person'))
    assert before
    write_line(nobody, 'r-open', lambda line: line.setdefault('meta', {}).__setitem__('subdir', False))
    for words in (['repo', 'reindex', 'r-defs', '-q'], ['--reindex', '-q']):
        rc, said = nobody.cx(*words)
        assert 'Traceback' not in said and 'AttributeError' not in said, (words, said[-1200:])
    assert 'the word "subdir" of the repository in' in S.one_line(said) and S.one_line(said).count('is no text (False)') == 1, said[-1200:]
    assert not (plain / 'False').exists()
    assert [x for x in places(state(nobody, tmp_path, 'demo.person')) if x[1].startswith('r-open/')] == []
    write_line(nobody, 'r-open', lambda line: line['meta'].pop('subdir'))
    assert nobody.cx('--reindex', '-q')[0] == 0
    assert places(state(nobody, tmp_path, 'demo.person')) == before
    a = U.asked(nobody, 'demo.person', 'load', 'v1')
    assert a['rc'] == 0 and a['names'] == [U.VISITOR], a


# -------------------------------------------------- the commands of a repository on a core that lacks one name

LACKS = '''
import json, sys, types
import cmeta
from cmeta import CMeta
from cmeta import protected as real
team, hidden = sys.argv[1], sys.argv[2]
assert hasattr(real, hidden), hidden


class Older(types.ModuleType):
    """A core that lacks one name, as the file of the commands sees it."""
    def __getattr__(self, name):
        if name == hidden:
            raise AttributeError(name)
        return getattr(real, name)


cm = CMeta()
cm.access({'category': 'demo.person', 'command': 'find', 'con': False})
older = Older('cmeta.protected')
sys.modules['cmeta.protected'] = older
cmeta.protected = older
out = {}
for tag, words in (('protect', {'category': 'protection', 'command': 'protect', 'arg1': 'r-late', 'for': 't-machine'}),
                   ('status', {'category': 'protection', 'command': 'status', 'arg1': 'r-team'}),
                   ('status of the folder', {'category': 'protection', 'command': 'status', 'arg1': team}),
                   ('readers', {'category': 'protection', 'command': 'readers', 'arg1': 'r-team'}),
                   ('unprotect', {'category': 'protection', 'command': 'unprotect', 'arg1': 'r-team', 'unattended': True}),
                   ('forget', {'category': 'protection', 'command': 'forget', 'arg1': 'r-team'})):
    try:
        r = cm.access(dict(words, con = False))
        out[tag] = [r.get('return'), str(r.get('error') or '')[:240]]
    except Exception as e:
        out[tag] = ['raised ' + type(e).__name__, str(e)[:240]]
print('LACKS ' + json.dumps(out))
'''
ONE_NAME = ['subdir_in_list', 'keep_protected', 'gone_said', 'opened_by_this_command', 'seal_repository', 'write_key_file']


@pytest.mark.parametrize('hidden', ONE_NAME)
def test_the_commands_of_a_repository_say_so_on_a_core_that_lacks_one_name_and_write_nothing(tmp_path, hidden):
    """A server that was not started again after the engine was upgraded runs the new file of the commands on the
    core that it started with. Where that core lacked a name that the file asks for, `protect` ended in a traceback
    AFTER the key file was made and the block written: nothing was sealed."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', ('r-open', 'r-team', 'r-late'), strict = False)
    late = folders['r-late']
    assert nobody.cx('demo.person', 'add', 'r-late:q1', '--meta.name=' + U.OTHER, '--meta.salary=' + U.PRIVATE, '--tags=late', '-q')[0] == 0
    before = {n: U.files_of(f) for n, f in folders.items()}
    word = S.kept_words(nobody).get('r-team')
    rc, said = holder.run(['-c', LACKS, str(folders['r-team']), hidden])
    line = [l for l in said.splitlines() if l.startswith('LACKS ')]
    assert line, said[-1500:]
    facts = json.loads(line[-1][6:])
    assert all(v[0] not in (0, None) and not str(v[0]).startswith('raised') and OLDER_CORE in v[1] for v in facts.values()), facts
    assert {n: U.files_of(f) for n, f in folders.items()} == before and not (late / '_cmr.protected.fpk').exists()
    assert word and S.kept_words(nobody).get('r-team') == word


def test_the_names_that_the_commands_ask_the_core_for_are_the_names_of_their_list():
    file = pathlib.Path(cmeta.__file__).parent / 'internal-repo' / 'category' / 'protection' / 'api' / 'v1.py'
    tree = ast.parse(file.read_text(encoding = 'utf-8'))
    asked = set(n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == 'pr')
    listed = [n.value for n in tree.body if isinstance(n, ast.Assign) and [t for t in n.targets if isinstance(t, ast.Name) and t.id == '_CORE']]
    assert len(listed) == 1
    names = [e.value for e in listed[0].elts]
    assert sorted(names) == sorted(asked) and len(set(names)) == len(names), sorted(asked ^ set(names))
    from cmeta import protected
    assert [n for n in names if not hasattr(protected, n)] == []


# ------------------------------------------------------------------------------------ what the first part missed

def test_a_line_that_says_unreachable_by_hand_of_a_repository_that_a_run_carries_over_loses_the_word(tmp_path):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    records = S.records_of(nobody, tmp_path)
    cmr, kept = S.the_hand(team, S.HANDS[0])
    write_line(nobody, 'r-team', lambda line: line.__setitem__('unreachable', True))
    rc, said = nobody.cx('repo', 'reindex', 'r-open', '-q')
    assert rc == 0 and S.STAYS in S.one_line(said), said[-900:]
    assert 'unreachable' not in line_of(nobody, 'r-team') and S.kept_words(nobody).get('r-team')
    assert S.records_of(nobody, tmp_path) == records
    cmr.write_bytes(kept)
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


def test_a_category_with_an_index_is_written_by_a_name_alone_while_the_repository_stays_locked(tmp_path):
    """The refusal of a category WITHOUT an index is asked of no other category: where an index is kept, the record
    of an artifact of the locked repository stands, and a name alone that meets a plain artifact names that one."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    (folders['r-team'] / '_cmr.protected.fpk').unlink()
    for who in (holder, nobody):
        for name in ('v1', 'v*'):
            a = U.asked(who, 'demo.person', 'update', name, '--meta.more=x', '-q')
            assert a['rc'] == 0 and a['names'] == [U.VISITOR], (name, a)
        a = U.asked(who, 'demo.person', 'set', 'v1', '--meta.more=y', '-q')
        assert a['rc'] == 0, a
    a = U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert a['rc'] != 0 and S.NO_INDEX not in a['error'] and U.in_clear(tmp_path) == [], a


def another_way_to_the_folder(link, target):
    """A junction (Windows) or a symbolic link to a folder; False where neither can be made here."""
    try:
        if os.name == 'nt':
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        else:
            os.symlink(str(target), str(link), target_is_directory = True)
        return os.path.isdir(str(link))
    except (OSError, ImportError, AttributeError):
        return False


def test_status_takes_the_folder_of_a_repository_however_its_path_is_written(tmp_path):
    """The folder is found in the home's list by what the file system says it is - not by the text of its path."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    link = tmp_path / 'another-way'
    if not another_way_to_the_folder(link, team):
        pytest.skip('neither a junction nor a symbolic link can be made here')
    (team / '_cmr.protected.fpk').unlink()
    for path in (str(team), str(link), str(link) + os.sep):
        rc, a, said = holder.answer('protection', 'status', path)
        assert rc == 0 and a['status'].get('stays_locked') == 'key' and a['status'].get('kept_as_protected'), (path, said[-600:])
    rc, a, said = holder.answer('protection', 'status', str(tmp_path / 'r-open' / 'demo.person'))
    assert rc != 0 and 'is no repository of this cMeta home' in S.one_line(said), said[-600:]


INSIDE = '''
import json, os, runpy, sys
from cmeta import repos as _repos
from cmeta import protected as pr
team, uid, how = sys.argv[1], sys.argv[2], sys.argv[3]
words = sys.argv[4:]
fired = []
real = _repos.Repos.index


def index(self, *a, **k):
    if not fired:
        # (the command looked at its repositories just now - as its start did -, then the hand, then the run)
        pr.refresh()
        looked = [r.get('gone') for r in pr.rows()]
        os.remove(os.path.join(team, '_cmr.yaml'))
        if how == 'pair':
            clear = os.path.join(team, 'demo.person', 'p1', '_cmeta.json')
            text = open(clear, encoding = 'utf-8').read()
            assert text.count(uid) == 1
            open(clear, 'w', encoding = 'utf-8').write(text.replace(uid, 'aaaaaaaaaaaaaa55'))
        fired.append(1)
        sys.stdout.write('HOOK FIRED ' + json.dumps({'gone at the look before the hand': looked, 'keys of the call': len(pr.keys() or {})}) + chr(10))
        sys.stdout.flush()
    return real(self, *a, **k)


_repos.Repos.index = index
sys.argv = ['cx'] + words
try:
    runpy.run_module('cmeta', run_name = '__main__')
except SystemExit as e:
    sys.stdout.write(chr(10) + 'EXIT %s' % e.code + chr(10))
'''
INSIDE_CASES = {'a full rebuild': ('full', ['--reindex', '-q']), 'a run of the repository of a planted folder': ('pair', ['repo', 'reindex', 'r-open', '-q'])}


@pytest.mark.parametrize('case', list(INSIDE_CASES))
def test_a_descriptor_that_goes_away_inside_a_command_line_of_the_holder_takes_no_record(tmp_path, case):
    """The holder's own command line - its keys are open, its look at the repositories is fresh - and the hand comes
    between that look and the index run of the command: the run carries the repository over, and every record of it
    stands, in a full rebuild too."""
    how, words = INSIDE_CASES[case]
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team, plain = folders['r-team'], folders['r-open']
    planted = U.person(plain, 'p1', uid, U.PLANTED, U.PLANTED_TEXT, 'planted') if how == 'pair' else None
    before = [x for x in S.places(S.records_of(nobody, tmp_path)) if x[1].startswith('r-team/')]
    cmr = team / '_cmr.yaml'
    kept = cmr.read_bytes()
    rc, said = holder.run(['-c', INSIDE, str(team), uid, how] + words)
    hook = [json.loads(l[len('HOOK FIRED '):]) for l in said.splitlines() if l.startswith('HOOK FIRED ')]
    assert len(hook) == 1 and not cmr.exists(), said[-1500:]                    # (the hand came, once)
    assert hook[0]['gone at the look before the hand'] == [''] and hook[0]['keys of the call'] == 1, hook
    assert [x for x in S.places(S.records_of(nobody, tmp_path)) if x[1].startswith('r-team/')] == before
    cmr.write_bytes(kept)
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL] and not (planted and S.answered(a, planted)), a
    U.asked(holder, 'demo.person', 'update', uid, '--meta.salary=' + U.PRIVATE, '-q')
    assert U.in_clear(tmp_path) == []


@pytest.mark.parametrize('run', [('repo', 'reindex', 'r-open', '-q'), ('--reindex', '-q')], ids = ['the run of its repository', 'the whole run'])
def test_a_plain_folder_whose_owner_gave_it_another_uid_is_indexed_under_it(tmp_path, run):
    """What stands is of a protected repository that the machine remembers - nothing of a PLAIN one. The owner of
    the plain repository gives v1 another UID; a run of that repository, and a whole run, index the folder under
    its new UID alone - with no key, the protected repository beside it - and the records of the protected one are
    the ones of before. (A run of ANOTHER repository that reads the category again - its definition changed - adds
    the new record and leaves the old one until the folder's own repository is run: so the engine did before there
    was a protected repository, and it is no matter of this file.)"""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    plain = folders['r-open']
    before = S.places(S.records_of(nobody, tmp_path))
    new = 'dddddddddddddd55'
    meta = plain / 'demo.person' / 'v1' / '_cmeta.json'
    old = U.uid_of(plain / 'demo.person' / 'v1')
    text = meta.read_text(encoding = 'utf-8')
    assert text.count(old) == 1 and [old, 'r-open/demo.person/v1'] in before
    meta.write_text(text.replace(old, new), encoding = 'utf-8')
    assert nobody.cx(*run)[0] == 0
    held = S.places(S.records_of(nobody, tmp_path))
    assert sorted(held) == sorted([x for x in before if x[0] != old] + [[new, 'r-open/demo.person/v1']]), (before, held)
    a = U.asked(nobody, 'demo.person', 'load', new)
    assert a['rc'] == 0 and a['names'] == [U.VISITOR], a
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a



# ------------------------------------------------------------------------ what the check of the second form found

SETS_ITS_KEYS = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
pr.set_keys({})                               # (a program that sets the keys of its thread itself: an empty set)
out = {'the keys of the thread': [type(pr.keys()).__name__, len(pr.keys())], 'handed': bool(pr.keys_handed()),
       'the machine was asked': bool(pr.machine_asked()), 'calls': []}
for category, command, name, more in json.loads(sys.argv[1]):
    r = cm.access(dict(more, category = category, command = command, arg1 = name, con = False))
    out['calls'].append([r.get('return'), str(r.get('error') or '')[:400]])
print('SETS ' + json.dumps(out))
'''


@pytest.mark.parametrize('machine', ['a shell that opens nothing by itself', 'a process told that the keys of this machine open by themselves'])
def test_a_program_that_sets_the_keys_of_its_thread_itself_is_not_taken_for_the_machine(tmp_path, machine):
    """A home in which nothing is wrong. A program sets an EMPTY set of keys for its thread itself - it hands none
    with its requests - and calls. It did not ask the machine for its keys, also in a process whose environment
    says that they open by themselves: the protected repository is hidden from it as from every call that holds no
    key of it, it is told nothing of what the repository holds, and its writes by a name alone go on as they
    always did. The machine's own command line is answered as before."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team = folders['r-team']
    assert holder.cx('demo.note', 'add', 'r-team:n1', '--meta.name=A made-up note', '--tags=note', '-q')[0] == 0
    U.person(folders['r-open'], 'n5', '91a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')
    before = U.files_of(team)
    calls = [['demo.person', 'update', 'p1', {'create': True, 'meta': {'more': 'x'}}],
             ['demo.note', 'update', 'n5', {'meta': {'more': 'x'}}],
             ['demo.note', 'delete', 'n5', {'force': True}]]
    rc, said = (nobody if machine.startswith('a shell') else holder).run(['-c', SETS_ITS_KEYS, json.dumps(calls)])
    line = [l for l in said.splitlines() if l.startswith('SETS ')]
    assert line, said[-1200:]
    o = json.loads(line[-1][5:])
    assert o['the keys of the thread'] == ['dict', 0] and o['handed'] is False and o['the machine was asked'] is False, o
    assert all(answer[0] == 0 and 'protected' not in answer[1] for answer in o['calls']), o
    assert len([f for f in folders_named(tmp_path, 'p1') if not f.startswith('r-team/')]) == 1 and U.files_of(team) == before
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a


TAKE = '''
import json, sys, types
import cmeta
from cmeta import CMeta
from cmeta import protected as real
folder, hidden = sys.argv[1], sys.argv[2]
assert hasattr(real, hidden), hidden


class Older(types.ModuleType):
    """A core that lacks one name, as the file of the command sees it."""
    def __getattr__(self, name):
        if name == hidden:
            raise AttributeError(name)
        return getattr(real, name)


cm = CMeta()
cm.access({'category': 'demo.person', 'command': 'find', 'con': False})
older = Older('cmeta.protected')
sys.modules['cmeta.protected'] = older
cmeta.protected = older
try:
    r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': folder, 'take_identity': True, 'force': True, 'con': False})
    out = [r.get('return'), str(r.get('error') or '')[:240]]
except Exception as e:
    out = ['raised ' + type(e).__name__, str(e)[:240]]
print('TAKE ' + json.dumps(out))
'''


@pytest.mark.parametrize('hidden', ['kept_at', 'KEPT', 'keys_handed'])
def test_take_identity_says_so_on_a_core_that_lacks_one_name_and_changes_nothing(tmp_path, hidden):
    """`cx repo reindex <folder> --take_identity` in a process that was not started again after the engine was
    upgraded: where the core lacks a name that the command asks for - whichever it is - the command says so before
    anything is asked, and the home's list is as it was."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    # (the descriptor of the plain repository names another UID by now: there is a name to take)
    cmr = folders['r-open'] / '_cmr.yaml'
    text = cmr.read_text(encoding = 'utf-8')
    assert text.count(U.OPEN_UID) == 1, text
    A.write(cmr, text.replace(U.OPEN_UID, 'eeeeeeeeeeeeee58'))
    listed = (pathlib.Path(nobody.path) / 'repos.json').read_bytes()
    rc, said = nobody.run(['-c', TAKE, str(folders['r-open']), hidden])
    line = [l for l in said.splitlines() if l.startswith('TAKE ')]
    assert line, said[-1500:]
    answer = json.loads(line[-1][5:])
    assert answer[0] not in (0, None) and not str(answer[0]).startswith('raised') and 'engine core older than this command' in answer[1], answer
    assert (pathlib.Path(nobody.path) / 'repos.json').read_bytes() == listed


def test_a_plain_repository_that_only_calls_itself_protected_refuses_nothing_elsewhere(tmp_path):
    """A plain repository whose descriptor says `protected:` - by the hand of whoever writes its folder - is no
    repository that this machine remembers: it does not count as one that "did not open", and the holder's writes
    by a name alone in a category without an index, in another repository, go on as they always did."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', ('r-team', 'r-open', 'r-late'), strict = False)
    plain, late = folders['r-open'], folders['r-late']
    U.person(plain, 'n5', '93a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')
    U.person(late, 'm1', '95a3b4c5d6e7f809', U.VISITOR, 'about: nothing\n', 'plain', 'demo.note')
    U.calls_itself_protected(nobody, plain, 'r-open')
    for words in (['update', 'm1', '--meta.more=x', '-q'], ['copy', 'm1', 'm1-copy', '-q'], ['delete', 'm1-copy', '-f', '-q'],
                  ['update', 'm9', '--create', '--meta.more=x', '-q']):
        a = U.asked(holder, 'demo.note', *words)
        assert a['rc'] == 0, (words, a)


def test_a_copy_a_move_and_a_delete_by_a_name_alone_go_on_where_an_index_is_kept_while_the_repository_stays_locked(tmp_path):
    """The refusal of a category WITHOUT an index is asked of no other category - for a copy, a move and a delete
    neither: where an index is kept, a name alone that meets a plain artifact names that one."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    team, plain = folders['r-team'], folders['r-open']
    (team / '_cmr.protected.fpk').unlink()
    for words in (['copy', 'v1', 'v1-copy', '-q'], ['move', 'v1-copy', 'v1-moved', '-q'], ['delete', 'v1-moved', '-f', '-q']):
        a = U.asked(holder, 'demo.person', *words)
        assert a['rc'] == 0, (words, a)
    assert sorted(p.name for p in (plain / 'demo.person').iterdir()) == ['v1']


def test_a_run_of_another_repository_that_reads_the_category_again_indexes_a_plain_folder_under_its_new_uid(tmp_path):
    """The owner of the plain repository gives v1 another UID; the definition of the category gets one more line,
    and the run of the repository of the definitions reads every repository for that category - the protected one
    too, without the key. Nothing of a PLAIN repository stands: its folder is in the index under the new UID after
    that run, and it is answered."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', TEAM_FIRST, strict = False)
    plain, defs = folders['r-open'], folders['r-defs']
    new = 'dddddddddddddd55'
    meta = plain / 'demo.person' / 'v1' / '_cmeta.json'
    old = U.uid_of(plain / 'demo.person' / 'v1')
    text = meta.read_text(encoding = 'utf-8')
    assert text.count(old) == 1
    meta.write_text(text.replace(old, new), encoding = 'utf-8')
    cat = defs / 'category' / 'demo.person' / '_cmeta.yaml'
    A.write(cat, cat.read_text(encoding = 'utf-8') + 'note: one more line of the definition\n')
    assert nobody.cx('repo', 'reindex', 'r-defs', '-q')[0] == 0
    assert [new, 'r-open/demo.person/v1'] in S.places(S.records_of(nobody, tmp_path))
    a = U.asked(nobody, 'demo.person', 'load', new)
    assert a['rc'] == 0 and a['names'] == [U.VISITOR], a
    a = U.asked(holder, 'demo.person', 'load', uid)
    assert a['rc'] == 0 and a['names'] == [U.REAL], a
