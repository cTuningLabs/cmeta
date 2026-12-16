"""
Integration tests for the name a repository has on this machine: a registered folder keeps the name it was
registered with.

A repository says its own name - `artifact: <alias>,<UID>` in its _cmr.yaml - and that file is content of the
repository: whoever may push the repository writes it. Every run of the index took what each file said at that
moment. A pull could then give one repository the UID of another one - of the home's own too, whose UID is the same
in every home -, and the other one's artifacts, which name their repository by its UID, were read under the label of
the first; or its alias, and `local:<name>` and every artifact created without a repository named went into the
repository that had called itself `local`; and a new alias or UID took a repository out of the `hide_repos` that
named it.

Here: the folder is registered by the name its file says when it is plugged (repos.json), a file that names
another UID afterwards is said and not taken, a rename is found by the new alias while the scope of a call still
means the repository by the registered one, an alias or a UID stands for one repository - the one registered with
it, the home's own and the engine's before every other -, `cx repo reindex <folder> --take_identity` registers what
the file says now, and a home from before this rule is registered by the names its files say at the first run. Each
case by the four runs of the index: one that names no repository, the one of a pull, `cx repo reindex` and the full
`cx --reindex`.

Each test runs against a fresh <CMETA_HOME> in tmp_path so it does not touch the user's real cMeta state.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import json
import os
import pickle
import subprocess
import sys

import pytest

from cmeta import CMeta

LOG = 'log,487a7639093a4685'
REPO = 'category: repo,f4f792ab40c7498f\n'
LOCAL_UID = '9a3280b14a4285c9'

UID = {'rx': 'a' * 16, 'ry': 'b' * 16, 'rz': 'c' * 16}
NEW_UID = 'd' * 16

WAYS = ['any', 'pull', 'repo', 'full']


@pytest.fixture()
def home(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE',
                'CMETA_FAIL_ON_ERROR', 'CMETA_DUPLICATE_UIDS'):
        monkeypatch.delenv(var, raising=False)
    path = tmp_path / 'home'
    path.mkdir()
    monkeypatch.setenv('CMETA_HOME', str(path))
    return path


def access(cm, **params):
    params.setdefault('con', False)
    return cm.access(params)


def fresh(home):
    """The next start: nothing of what a process kept."""
    return CMeta(home=str(home))


def descriptor(repo, name, extra=''):
    """The _cmr.yaml of a repository, as a pull would leave it."""
    (repo / '_cmr.yaml').write_text(f'artifact: {name}\n{REPO}{extra}', encoding='utf-8')


def make_repo(tmp_path, folder, name, extra='', artifact=None):
    repo = tmp_path / 'extra' / folder
    repo.mkdir(parents=True)
    descriptor(repo, name, extra)
    if artifact:
        hand_made(repo, artifact[0], artifact[1])
    return repo


def hand_made(repo, alias, uid):
    folder = repo / 'log' / alias
    folder.mkdir(parents=True)
    (folder / '_cmeta.yaml').write_text(f'artifact: {alias},{uid}\ncategory: {LOG}\n', encoding='utf-8')
    return folder


def plug(home, repo, **params):
    return access(fresh(home), category='repo', command='plug', arg1=str(repo), **params)


@pytest.fixture()
def three(home, tmp_path):
    """rx and ry (confidential) and rz (no label), plugged in that order, each with an artifact of its own, and an
    artifact of the home's own repository."""
    r = access(fresh(home), category='log', command='create', arg1='local:home-own')
    assert r['return'] == 0, r

    repos = {}
    for n, (name, extra, artifact) in enumerate((('rx', 'sensitivity: confidential\n', 'x-secret'),
                                                 ('ry', 'sensitivity: confidential\n', 'y-secret'),
                                                 ('rz', '', 'z-public'))):
        repos[name] = make_repo(tmp_path, name, f'{name},{UID[name]}', extra, (artifact, f'{n + 1}' * 16))
        r = plug(home, repos[name])
        assert r['return'] == 0, r

    return repos


def run(home, way, repo, con=True):
    """One run of the index: 'any' names no repository (what a plug or a pull of another one runs), 'pull' is the
    run of a pull of this one, 'repo' is `cx repo reindex <its folder>`, 'full' is `cx --reindex`."""
    cm = fresh(home)
    if way == 'any':
        r = cm.repos.index(con=con)
    elif way == 'pull':
        r = cm.repos.index(con=con, add_repo_paths=[str(repo)])
    elif way == 'repo':
        r = access(cm, category='repo', command='reindex', arg1=str(repo), con=con)
    else:
        r = cm.repos.reindex(con=con)
    assert r['return'] == 0, r
    return r


def same(path):
    return os.path.normcase(os.path.normpath(str(path)))


def low(text):
    """A text with paths in it, for a comparison that does not look at the capitals or the slashes of a path."""
    return os.path.normcase(str(text))


def repos_of(home):
    """alias -> (UID, folder) of every repository in the index, by a new process."""
    r = access(fresh(home), category='repo', command='find')
    assert r['return'] == 0, r
    return {a['cmeta_ref_parts']['artifact_alias']: (a['cmeta_ref_parts']['artifact_uid'], same(a['path'])) for a in r['artifacts']}


def record_of(home, alias):
    r = access(fresh(home), category='repo', command='find', arg1=alias)
    assert r['return'] == 0 and len(r['artifacts']) == 1, r
    return r['artifacts'][0]


def found(home, **scope):
    """The aliases of the log artifacts a call of this scope finds."""
    r = access(fresh(home), category='log', command='find', **scope)
    assert r['return'] in (0, 16), r
    return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts', []))


def registered(home):
    """folder name -> the name it is registered with in repos.json (None: none)."""
    with open(home / 'repos.json', encoding='utf-8') as f:
        data = json.load(f)
    return {os.path.basename(path): (entry.get('meta') or {}).get('registered') for path, entry in data.items()}


def forget_registered(home, *folders):
    """repos.json as an engine from before this rule leaves it: no registered name for these folders (all: none given)."""
    name = home / 'repos.json'
    with open(name, encoding='utf-8') as f:
        data = json.load(f)
    for path, entry in data.items():
        if not folders or os.path.basename(path) in folders:
            (entry.get('meta') or {}).pop('registered', None)
    with open(name, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def lands_in(home, name):
    r = access(fresh(home), category='log', command='create', arg1=name)
    assert r['return'] == 0, r
    return same(r['path'])


EVERYTHING = ['home-own', 'x-secret', 'y-secret', 'z-public']


##########################################################################################
# Registered by the name its file says

def test_a_plug_registers_the_folder_by_the_name_its_descriptor_says(home, three, capsys):
    assert registered(home) == {'local': None, 'internal-repo': None,
                                'rx': 'rx,' + UID['rx'], 'ry': 'ry,' + UID['ry'], 'rz': 'rz,' + UID['rz']}
    assert repos_of(home)['rx'] == (UID['rx'], same(three['rx']))
    assert 'named' not in record_of(home, 'rx')                 # a record says nothing of a name that is the file's

    # nothing to say, and nothing written again: every later run finds the names as they are registered
    stamp = os.stat(home / 'repos.json').st_mtime_ns
    capsys.readouterr()
    run(home, 'any', three['rx'])
    out = capsys.readouterr().out
    assert 'registered by' not in out and 'cMeta warning' not in out, out
    assert os.stat(home / 'repos.json').st_mtime_ns == stamp


##########################################################################################
# Another UID in the file

@pytest.mark.parametrize('way', WAYS)
def test_a_file_that_names_another_uid_is_said_and_not_taken(home, three, capsys, way):
    rx = three['rx']
    descriptor(rx, 'rx2,' + NEW_UID, 'sensitivity: public\n')              # what a pull brought
    capsys.readouterr()
    r = run(home, way, rx)
    out = capsys.readouterr().out

    # said once, with the folder, the two names and the command - nothing else of the file
    said = [line for line in out.splitlines() if line.startswith('cMeta warning: repository "rx"') and 'names another repository now' in line]
    assert len(said) == 1, out
    assert str(rx) in said[0] and f'"rx2,{NEW_UID}"' in said[0] and f'registered as "rx,{UID["rx"]}"' in said[0], said
    assert f'cx repo reindex "{rx}" --take_identity' in said[0], said
    assert {'path': str(rx), 'registered': 'rx,' + UID['rx'], 'file': 'rx2,' + NEW_UID, 'taken': False} in r['names_changed']

    # it is the repository it was: its name, its registration, what a scope means by its name
    assert repos_of(home)['rx'] == (UID['rx'], same(rx)) and 'rx2' not in repos_of(home)
    assert registered(home)['rx'] == 'rx,' + UID['rx']
    assert found(home) == EVERYTHING
    assert found(home, hide_repos=['rx']) == ['home-own', 'y-secret', 'z-public']
    assert found(home, hide_repos=['rx,' + UID['rx']]) == ['home-own', 'y-secret', 'z-public']

    # the list says it beside the repository, and the record holds both names
    assert record_of(home, 'rx')['named'] == {'registered': 'rx,' + UID['rx'], 'file': 'rx2,' + NEW_UID}
    capsys.readouterr()
    access(fresh(home), category='repo', command='list', con=True)
    listed = [line for line in capsys.readouterr().out.splitlines() if line.startswith('rx ')]
    assert len(listed) == 1 and f'names "rx2,{NEW_UID}"' in listed[0] and 'not taken' in listed[0], listed

    # the label is the repository's own word and is read from the file, as ever - lowered, it is said
    assert 'is labelled "public" now - the index held "confidential"' in out, out


@pytest.mark.parametrize('whose', ['ry', 'local'])
@pytest.mark.parametrize('way', WAYS)
def test_the_uid_of_another_repository_opens_nothing(home, three, capsys, way, whose):
    rz = three['rz']
    theirs = UID['ry'] if whose == 'ry' else LOCAL_UID
    their_folder = three['ry'] if whose == 'ry' else home / 'repos' / 'local'
    descriptor(rz, 'rz,' + theirs, 'sensitivity: public\n')
    capsys.readouterr()
    run(home, way, rz)
    out = capsys.readouterr().out

    assert low(f'the UID of the repository in "{their_folder}"') in low(out) and 'it stays that repository' in out, out

    # every repository is the one it was, and nothing of the other one is read under the label of this one
    names = repos_of(home)
    assert names['rz'] == (UID['rz'], same(rz)) and names['ry'] == (UID['ry'], same(three['ry']))
    assert names['local'] == (LOCAL_UID, same(home / 'repos' / 'local'))
    assert found(home) == EVERYTHING                                         # nothing left the index either
    assert found(home, clearance='public') == ['z-public']
    assert found(home, clearance='general') == ['z-public']


@pytest.mark.parametrize('whose', ['ry', 'local'])
@pytest.mark.parametrize('way', WAYS)
def test_the_alias_of_another_repository_is_not_taken(home, three, capsys, way, whose):
    rz = three['rz']
    their_folder = three['ry'] if whose == 'ry' else home / 'repos' / 'local'
    descriptor(rz, f'{whose},{UID["rz"]}', 'sensitivity: public\n')          # a rename: its own UID kept
    capsys.readouterr()
    r = run(home, way, rz)
    out = capsys.readouterr().out

    assert low(f'calls it "{whose}" now, the name of the repository in "{their_folder}"') in low(out), out
    assert 'not taken - it stays "rz"' in out, out
    assert {'path': str(rz), 'registered': 'rz,' + UID['rz'], 'file': f'{whose},{UID["rz"]}', 'taken': False} in r['names_changed']

    names = repos_of(home)
    assert names['rz'] == (UID['rz'], same(rz))
    assert names[whose][1] == same(their_folder)

    # what is addressed to the name, and what is made without a repository named, goes where it always went
    local = same(home / 'repos' / 'local')
    assert lands_in(home, 'local:made-by-name').startswith(local + os.sep)
    assert lands_in(home, 'made-by-default').startswith(local + os.sep)
    if whose == 'ry':
        assert lands_in(home, 'ry:made-in-ry').startswith(same(three['ry']) + os.sep)


##########################################################################################
# A rename

@pytest.mark.parametrize('way', WAYS)
def test_a_rename_is_found_by_the_new_alias_and_a_scope_still_means_the_repository(home, three, capsys, way):
    rx = three['rx']
    descriptor(rx, 'rx-renamed,' + UID['rx'], 'sensitivity: confidential\n')
    capsys.readouterr()
    r = run(home, way, rx)
    out = capsys.readouterr().out

    said = [line for line in out.splitlines() if line.startswith('cMeta info: repository "rx-renamed"')]
    assert len(said) == 1 and 'was registered as "rx"' in said[0] and '--take_identity' in said[0], out
    assert {'path': str(rx), 'registered': 'rx,' + UID['rx'], 'file': 'rx-renamed,' + UID['rx'], 'taken': True} in r['names_changed']

    # found by the new alias; registered as before
    assert repos_of(home)['rx-renamed'] == (UID['rx'], same(rx)) and 'rx' not in repos_of(home)
    assert registered(home)['rx'] == 'rx,' + UID['rx']
    assert record_of(home, 'rx-renamed')['registered_alias'] == 'rx'

    # a denial means it by either alias: no rename takes a repository out of a hide_repos
    for name in ('rx', 'rx-renamed', 'rx,' + UID['rx'], 'rx*', 'rx-r*'):
        assert found(home, hide_repos=[name]) == ['home-own', 'y-secret', 'z-public'], name

    # a grant means it by the alias it was registered with: the new one opens nothing, the old one is not lost
    assert found(home, clearance='general') == ['z-public']
    assert found(home, clearance='general', allow_repos=['rx']) == ['x-secret', 'z-public']
    assert found(home, clearance='general', allow_repos=['rx-renamed']) == ['z-public']
    assert found(home, clearance='general', allow_repos=['rx,' + UID['rx']]) == ['x-secret', 'z-public']

    r = access(fresh(home), category='log', command='create', arg1='rx-renamed:written', write_repos=['rx'])
    assert r['return'] == 0, r
    r = access(fresh(home), category='log', command='create', arg1='rx-renamed:not-written', write_repos=['rx-renamed'])
    assert r['return'] > 0 and 'may not write' in r['error'], r

    rows = {row['alias']: row for row in fresh(home).repos.scope_table({'clearance': 'general', 'allow_repos': ['rx'], 'hide_repos': ['ry']})}
    assert rows['rx-renamed']['why'] == 'granted' and rows['ry']['why'] == 'denied', rows

    # the owner registers the new name: from then on it is the one a scope means
    r = access(fresh(home), category='repo', command='reindex', arg1=str(rx), take_identity=True)
    assert r['return'] == 0 and r['identity'] == {'path': str(rx), 'registered': 'rx,' + UID['rx'],
                                                  'file': 'rx-renamed,' + UID['rx'], 'taken': True}, r
    assert registered(home)['rx'] == 'rx-renamed,' + UID['rx']
    assert 'registered_alias' not in record_of(home, 'rx-renamed') and 'named' not in record_of(home, 'rx-renamed')
    assert found(home, clearance='general', allow_repos=['rx-renamed']) == ['written', 'x-secret', 'z-public']
    assert found(home, clearance='general', allow_repos=['rx']) == ['z-public']


##########################################################################################
# cx repo reindex <folder> --take_identity

def cx(*words, stdin=None):
    """The command line of the engine in this process's environment (the home of the fixture), as a person runs it."""
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(words), capture_output=True, env=env, timeout=600,
                       **({'stdin': subprocess.DEVNULL} if stdin is None else {'input': stdin.encode()}))
    return p.returncode, p.stdout.decode('utf-8', 'replace'), p.stderr.decode('utf-8', 'replace')


def test_take_identity_says_what_changes_and_asks(home, three):
    rx = three['rx']
    descriptor(rx, 'rx2,' + NEW_UID, 'sensitivity: confidential\n')
    run(home, 'pull', rx, con=False)

    says = [f'is registered as "rx,{UID["rx"]}"; its _cmr.yaml names "rx2,{NEW_UID}"', 'Taking that name changes, on this machine:',
            f'its UID: {UID["rx"]} -> {NEW_UID}', 'its alias: "rx" -> "rx2"', 'nothing of its content, and not its label']

    # nobody to answer: said, then an error that names -f - nothing changed
    code, out, err = cx('repo', 'reindex', str(rx), '--take_identity')
    assert code != 0 and all(x in out for x in says) and '-f (--force) to take the name without a question' in err, out + err
    assert registered(home)['rx'] == 'rx,' + UID['rx']

    # -q takes the default answer, which is no; so does "n"
    code, out, err = cx('repo', 'reindex', str(rx), '--take_identity', '-q')
    assert code == 0 and all(x in out for x in says) and 'Not taken: -q takes the default answer, which is no' in out, out + err
    code, out, err = cx('repo', 'reindex', str(rx), '--take_identity', stdin='n\n')
    assert code == 0 and 'Skipped!' in out, out + err
    assert registered(home)['rx'] == 'rx,' + UID['rx'] and 'rx' in repos_of(home)

    # "y", or -f without a question
    code, out, err = cx('repo', 'reindex', str(rx), '--take_identity', '-f')
    assert code == 0 and all(x in out for x in says) and 'Proceed' not in out, out + err
    assert f'Reindexed the repository in "{rx}" as "rx2,{NEW_UID}"' in out, out
    assert registered(home)['rx'] == 'rx2,' + NEW_UID
    assert repos_of(home)['rx2'] == (NEW_UID, same(rx)) and 'rx' not in repos_of(home)
    assert 'named' not in record_of(home, 'rx2')

    # its artifacts are the records of the new UID, and none of the old one is left
    r = access(fresh(home), category='log', command='find', arg1='x-secret')
    assert [a['cmeta_ref_parts']['repo_uid'] for a in r['artifacts']] == [NEW_UID], r
    assert found(home, hide_repos=['rx2']) == ['home-own', 'y-secret', 'z-public']

    # a second time: nothing to take
    code, out, err = cx('repo', 'reindex', str(rx), '--take_identity')
    assert code == 0 and 'Nothing to take' in out, out + err

    # back, with "y" at the question
    descriptor(rx, 'rx,' + UID['rx'], 'sensitivity: confidential\n')
    code, out, err = cx('repo', 'reindex', str(rx), '--take_identity', stdin='y\n')
    assert code == 0 and 'Proceed (y/N)?' in out, out + err
    assert registered(home)['rx'] == 'rx,' + UID['rx'] and repos_of(home)['rx'] == (UID['rx'], same(rx))


def test_take_identity_refuses_what_is_not_its_to_take(home, three):
    rz = three['rz']

    def take(repo, **params):
        return access(fresh(home), category='repo', command='reindex', arg1=str(repo), take_identity=True, **params)

    # a name that another registered repository has: its UID, its alias, the home's own
    for name, word in ((f'rz,{UID["ry"]}', 'is the UID of the repository in'), (f'rz,{LOCAL_UID}', 'is the UID of the repository in'),
                       (f'ry,{UID["rz"]}', 'is the name of the repository in'), (f'local,{UID["rz"]}', 'is the name of the repository in')):
        descriptor(rz, name)
        r = take(rz)
        assert r['return'] > 0 and word in r['error'] and 'nothing was changed' in r['error'], (name, r)
    assert registered(home)['rz'] == 'rz,' + UID['rz']

    # a call under a scope; the home's own repository; several repositories at once; a file that names nothing
    descriptor(rz, 'rz9,' + NEW_UID)
    r = take(rz, clearance='personal')
    assert r['return'] > 0 and 'without a scope' in r['error'], r
    r = take(rz, write_repos=['rz'])
    assert r['return'] > 0 and 'manages none' in r['error'], r
    r = take(home / 'repos' / 'local')
    assert r['return'] > 0 and 'known by their folders' in r['error'], r
    r = access(fresh(home), category='repo', command='reindex', arg1='r*', take_identity=True)
    assert r['return'] > 0 and 'for one repository' in r['error'], r
    assert registered(home)['rz'] == 'rz,' + UID['rz'] and repos_of(home)['rz'] == (UID['rz'], same(rz))

    # ... and then it is taken, by a call without a console and without a scope
    r = take(rz)
    assert r['return'] == 0 and r['identity']['taken'] and repos_of(home)['rz9'] == (NEW_UID, same(rz)), r


##########################################################################################
# Registration: a folder that names what another repository has

@pytest.mark.parametrize('whose', ['ry', 'local'])
def test_a_folder_plugged_under_the_alias_of_another_repository_gets_a_stand_in(home, three, tmp_path, capsys, whose):
    their_folder = three['ry'] if whose == 'ry' else home / 'repos' / 'local'
    uid = 'e' * 16
    other = make_repo(tmp_path, 'other', f'{whose},{uid}', 'sensitivity: public\n', ('o-own', '9' * 16))
    capsys.readouterr()
    r = plug(home, other, con=True)
    out = capsys.readouterr().out

    # plugged, as it always was - and said: the name stands for the repository that had it
    assert r['return'] == 0, r
    assert low(f'cMeta warning: two registered repositories are called "{whose}": the name stands for the one in "{their_folder}"') in low(out), out
    assert f'is called "repo-{uid}" here' in out, out
    warned = [line for line in out.splitlines() if line.startswith('cMeta warning: two registered repositories')]
    assert len(warned) == 1 and '--take_identity' not in warned[0], out

    names = repos_of(home)
    assert names[whose][1] == same(their_folder) and names['repo-' + uid] == (uid, same(other))
    assert registered(home)['other'] == f'{whose},{uid}'
    assert same(record_of(home, 'repo-' + uid)['named']['alias_of']) == same(their_folder)

    capsys.readouterr()
    access(fresh(home), category='repo', command='list', con=True)
    listed = [line for line in capsys.readouterr().out.splitlines() if line.startswith('repo-' + uid)]
    assert len(listed) == 1 and f'names "{whose},{uid}"' in listed[0] and low(their_folder) in low(listed[0]), listed

    # the name goes where it always went, and a scope that names it means the repository that has it
    assert lands_in(home, f'{whose}:made-by-name').startswith(same(their_folder) + os.sep)
    assert lands_in(home, 'made-by-default').startswith(same(home / 'repos' / 'local') + os.sep)
    r = access(fresh(home), category='log', command='create', arg1=f'{uid}:not-written', write_repos=[whose])
    assert r['return'] > 0 and 'may not write' in r['error'], r
    assert 'o-own' in found(home, hide_repos=[whose])

    # "cx repo duplicates" lists it with the folders that carry one UID; nothing there moves or renames a repository
    r = access(fresh(home), category='repo', command='duplicates')
    assert r['return'] == 0 and [(d['category'], d['what'], same(d['kept']), same(d['left_out'])) for d in r['duplicates']] == \
        [('repo', 'alias', same(their_folder), same(other))], r
    r = access(fresh(home), category='repo', command='duplicates', remove_identical=True)
    assert r['return'] == 0 and r['settled'] == [] and other.is_dir(), r

    # an alias of its own, and it is a repository like any other
    descriptor(other, f'other,{uid}', 'sensitivity: public\n')
    r = access(fresh(home), category='repo', command='reindex', arg1=str(other), take_identity=True)
    assert r['return'] == 0 and r['identity']['taken'], r
    assert repos_of(home)['other'] == (uid, same(other)) and 'repo-' + uid not in repos_of(home)
    assert access(fresh(home), category='repo', command='duplicates')['duplicates'] == []


def test_a_folder_plugged_under_the_old_alias_of_a_renamed_repository_is_told_how_the_rename_is_finished(home, three, tmp_path, capsys):
    rx = three['rx']

    # rx is renamed in its file and found by the new alias; it is still registered as "rx"
    descriptor(rx, 'rx-renamed,' + UID['rx'], 'sensitivity: confidential\n')
    run(home, 'repo', rx, con=False)
    assert repos_of(home)['rx-renamed'] == (UID['rx'], same(rx)) and 'rx' not in repos_of(home)

    # a newcomer under the old alias gets a stand-in, and the warning names the line that finishes the rename
    uid = 'e' * 16
    other = make_repo(tmp_path, 'other', f'rx,{uid}', 'sensitivity: public\n', ('o-own', '9' * 16))
    capsys.readouterr()
    r = plug(home, other, con=True)
    out = capsys.readouterr().out
    assert r['return'] == 0, r

    warned = [line for line in out.splitlines() if line.startswith('cMeta warning: two registered repositories are called "rx"')]
    assert len(warned) == 1, out
    assert low(f'the name stands for the one in "{rx}"') in low(warned[0]), warned
    assert 'calls it "rx-renamed" now' in warned[0], warned
    assert low(f'cx repo reindex "{rx}" --take_identity -f;') in low(warned[0]), warned
    assert low(f'is called "repo-{uid}" here until then (then: cx repo reindex "{other}")') in low(warned[0]), warned
    assert repos_of(home)['repo-' + uid] == (uid, same(other))

    # the line it names, as a person runs it: the rename is finished, and the old alias is free
    code, said, err = cx('repo', 'reindex', str(rx), '--take_identity', '-f')
    assert code == 0 and f'Reindexed the repository in "{rx}" as "rx-renamed,{UID["rx"]}"' in said, said + err
    assert registered(home)['rx'] == 'rx-renamed,' + UID['rx']

    # ... then the newcomer's reindex gives it the name it asked for; nothing is said about two names any more
    capsys.readouterr()
    run(home, 'repo', other)
    out = capsys.readouterr().out
    assert 'two registered repositories' not in out, out
    names = repos_of(home)
    assert names['rx'] == (uid, same(other)) and names['rx-renamed'] == (UID['rx'], same(rx)) and 'repo-' + uid not in names


def test_a_folder_that_names_a_registered_uid_is_not_plugged(home, three, tmp_path):
    for n, uid in enumerate((UID['ry'], LOCAL_UID)):
        other = make_repo(tmp_path, f'other{n}', f'other{n},{uid}', 'sensitivity: public\n')
        r = plug(home, other)
        assert r['return'] > 0 and 'already registered' in r['error'], r
    assert sorted(registered(home)) == ['internal-repo', 'local', 'rx', 'ry', 'rz']


##########################################################################################
# A home from before this rule; folders seen first now

def test_a_home_from_before_is_registered_by_the_names_its_files_say_once(home, three, capsys):
    forget_registered(home)
    capsys.readouterr()
    run(home, 'any', three['rx'])
    out = capsys.readouterr().out

    said = [line for line in out.splitlines() if 'registered by' in line]
    assert said == ['cMeta info: 3 repositories are registered by their names from now on (rx, ry, rz): a name that a '
                    '_cmr.yaml gives its repository later is said and is not taken by itself (cx repo reindex <repository> '
                    '--take_identity)'], out
    assert registered(home) == {'local': None, 'internal-repo': None,
                                'rx': 'rx,' + UID['rx'], 'ry': 'ry,' + UID['ry'], 'rz': 'rz,' + UID['rz']}

    run(home, 'any', three['rx'])
    assert 'registered by' not in capsys.readouterr().out


@pytest.mark.parametrize('whose', ['ry', 'local'])
@pytest.mark.parametrize('way', ['any', 'full'])
def test_a_folder_seen_first_now_with_the_uid_of_another_repository_is_left_out(home, three, capsys, monkeypatch, way, whose):
    """A home that was indexed by an engine from before while one of its repositories named the UID of another one:
    the folder that comes first is the repository - the registered one before a folder seen first now, the home's
    own before every other - and the other folder is left out of the index, listed like a folder whose artifact UID
    another folder carries, and never an error."""
    rx = three['rx']                                                     # (the FIRST of repos.json after the engine's two)
    theirs = UID['ry'] if whose == 'ry' else LOCAL_UID
    their_folder = three['ry'] if whose == 'ry' else home / 'repos' / 'local'
    forget_registered(home, 'rx')
    descriptor(rx, 'rx,' + theirs, 'sensitivity: public\n')
    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'error')
    capsys.readouterr()
    r = run(home, way, rx)
    out = capsys.readouterr().out

    assert low(f'cMeta warning: repo artifact {theirs} is in two folders: "{their_folder}" is in the index, "{rx}" is left out of it') in low(out), out
    assert '1 registered folder left out of the index: one UID names one repository' in out, out
    assert [(d['category'], d['uid'], same(d['kept']), same(d['left_out'])) for d in r['duplicates']] == \
        [('repo', theirs, same(their_folder), same(rx))], r['duplicates']

    # the other repository is what it was; nothing of the folder left out is in the index, and it stays registered
    names = repos_of(home)
    assert 'rx' not in names and names[whose] == (theirs, same(their_folder))
    assert found(home) == ['home-own', 'y-secret', 'z-public']
    assert found(home, clearance='public') == ['z-public']
    assert registered(home)['rx'] is None and 'rx' in registered(home)

    # listed, never settled by a command, and no command fails for it - whatever the setting says
    r = access(fresh(home), category='repo', command='duplicates')
    assert r['return'] == 0 and [(d['category'], d['what'], same(d['left_out'])) for d in r['duplicates']] == [('repo', 'uid', same(rx))], r
    capsys.readouterr()
    r = access(fresh(home), category='repo', command='duplicates', con=True)
    out = capsys.readouterr().out
    assert f'1. repo artifact {theirs}' in out and f'left out:     {rx}' in out and 'never an error' in out, out
    r = access(fresh(home), category='repo', command='reindex', arg1=str(three['rz']))
    assert r['return'] == 0, r
    r = access(fresh(home), category='repo', command='find', arg1=whose)
    assert r['return'] == 0 and len(r['artifacts']) == 1, r

    # a UID of its own again: indexed and registered at the reindex of its folder
    descriptor(rx, 'rx,' + UID['rx'], 'sensitivity: confidential\n')
    r = access(fresh(home), category='repo', command='reindex', arg1=str(rx))
    assert r['return'] == 0 and r['duplicates'] == [], r
    assert repos_of(home)['rx'] == (UID['rx'], same(rx)) and registered(home)['rx'] == 'rx,' + UID['rx']
    assert found(home) == EVERYTHING


##########################################################################################
# The lines: once per run, also by the quiet run of a start; a file's words are data

def test_a_start_that_builds_the_index_again_says_what_it_found(home, three, capsys):
    rx = three['rx']
    descriptor(rx, 'rx2,' + NEW_UID, 'sensitivity: confidential\n')

    # (an index that an engine from before wrote: without the mark of the wall for links, built again by the start)
    name = home / 'index' / 'repo.pkl'
    with open(name, 'rb') as f:
        data = pickle.load(f)
    data.pop('links_wall')
    with open(name, 'wb') as f:
        pickle.dump(data, f, protocol=4)

    capsys.readouterr()
    r = access(fresh(home), category='log', command='find', arg1='x-secret', con=True)
    out = capsys.readouterr().out

    assert r['return'] == 0 and 'indexing it again' in out, out
    assert len([line for line in out.splitlines() if 'names another repository now' in line]) == 1, out
    assert repos_of(home)['rx'] == (UID['rx'], same(rx))

    # a call says nothing: the lines are the index's
    capsys.readouterr()
    access(fresh(home), category='log', command='find', arg1='x-secret', con=True)
    access(fresh(home), category='repo', command='find', arg1='rx', con=True)
    assert 'names another repository now' not in capsys.readouterr().out


def test_a_name_that_a_file_gives_is_shown_as_data(home, three, capsys):
    rx = three['rx']
    (rx / '_cmr.yaml').write_text('artifact: "bad\\u001b[31m\\nname ' + 'x' * 200 + ',' + NEW_UID + '"\n' + REPO, encoding='utf-8')
    capsys.readouterr()
    run(home, 'pull', rx)
    out = capsys.readouterr().out

    said = [line for line in out.splitlines() if 'names another repository now' in line]
    assert len(said) == 1 and '"bad?[31m?name xxx' in said[0] and '\x1b' not in out, out
    assert 'x' * 81 not in said[0] and 'xxx..."' in said[0], said


def test_a_label_that_is_lowered_is_said_once(home, three, capsys):
    rx = three['rx']

    def labelled(extra, way='pull'):
        descriptor(rx, 'rx,' + UID['rx'], extra)
        capsys.readouterr()
        run(home, way, rx)
        return [line for line in capsys.readouterr().out.splitlines() if 'is labelled' in line]

    said = labelled('sensitivity: general\n')
    assert len(said) == 1 and said[0].startswith(f'cMeta warning: repository "rx" ({rx}) is labelled "general" now - the index held "confidential"'), said
    assert labelled('sensitivity: general\n') == []                          # once: the index holds the new one
    assert labelled('sensitivity: highly-confidential\n', 'any') == []       # raised: nothing to say
    said = labelled('', 'full')
    assert len(said) == 1 and 'is labelled "nothing (the default of a call)" now - the index held "highly-confidential"' in said[0], said
    assert labelled('sensitivity: public\n', 'repo') == []                   # a label where there was none
