"""
The dot of a command line (`cx . ...`): the folder that the command is typed in says the repository, the category
and the artifact - as far down as the folder goes - and the words after the dot say the rest.

Six uses of every day, each from the folder it is typed in, in a home with two plain repositories - the one that
is typed in comes SECOND in the home's list, and the category is defined in the other one:

1. in a repository's folder, `cx . <category> add <name>`: the artifact is made in THAT repository;
2. in a category's folder, `cx . add <name>`: repository and category come from the folder;
3. in an artifact's folder, `cx . load`: that artifact;
4. in an artifact's folder, `cx . update --meta.x=1`: that artifact alone is changed;
5. in a category's folder, `cx . find`: the artifacts of that category in that repository;
6. in a repository's folder, `cx . <category> find`: the same, with the category typed.

And three places that are deeper (a home of their own): the dot typed BELOW an artifact's folder - that artifact;
in a repository whose folder lies inside the folder of another one - the one inside; and beside an artifact of the
same name in another repository, which comes first in the home's list - the one of the folder.

Made-up names. Every command is a process of its own, in a cMeta home of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import json
import os
import pathlib
import subprocess
import sys

import pytest

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent

CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''


def write(path, text):
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def meta_of(folder):
    for name in ('_cmeta.yaml', '_cmeta.json'):
        if (folder / name).is_file():
            return (folder / name).read_text(encoding = 'utf-8')
    return ''


def names(out):
    """The aliases of the artifacts that a `find -j` answered."""
    tail = out.rsplit('-' * 60 + '\n', 1)[-1]
    try:
        r = json.loads(tail[tail.index('{'):])
    except ValueError:
        return None
    return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts') or [])


@pytest.fixture(scope = 'module')
def told(tmp_path_factory):
    box = tmp_path_factory.mktemp('dot')
    home = box / 'home'
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
    env.update({'CMETA_HOME': str(home), 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})

    def cx(cwd, *words):
        p = subprocess.run([sys.executable, '-B', '-m', 'cmeta'] + list(words), cwd = str(cwd), env = env, stdin = subprocess.DEVNULL,
                           stdout = subprocess.PIPE, stderr = subprocess.STDOUT, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    mine, other = box / 'r-mine', box / 'r-other'
    write(mine / '_cmr.yaml', 'artifact: r-mine,1a2b3c4d5e6f7081\ncategory: repo,70ad3dc8b3084b1e\n')
    write(other / '_cmr.yaml', 'artifact: r-other,2b3c4d5e6f708192\ncategory: repo,70ad3dc8b3084b1e\n')
    write(other / 'category' / 'demo.thing' / '_cmeta.yaml',
          "artifact: demo.thing,3d4e5f6071829304\ncategory: category,dd9ea50e7f76467f\nlast_api_version: 1\n"
          "base_category_default_api_versions:\n  '1': 1\n")
    write(other / 'category' / 'demo.thing' / 'api' / 'v1.py', CODE)
    for folder in (other, mine):                        # (r-other comes FIRST in the home's list: the dot must still choose r-mine)
        rc, out = cx(box, 'repo', 'plug', str(folder), '-q')
        assert rc == 0, out[-400:]
    rc, out = cx(box, '--reindex', '-q')
    assert rc == 0, out[-400:]
    # (an artifact of the same category in the other repository: no command typed in r-mine may meet it)
    rc, out = cx(box, 'demo.thing', 'add', 'r-other:t9', '--meta.note=nine', '-q')
    assert rc == 0, out[-400:]

    things, t1, t2 = mine / 'demo.thing', mine / 'demo.thing' / 't1', mine / 'demo.thing' / 't2'
    made = lambda name: [(r / 'demo.thing' / name).is_dir() for r in (mine, other, home / 'repos' / 'local', home / 'local')]
    s = {}
    rc, out = cx(mine, '.', 'demo.thing', 'add', 't1', '--meta.note=one', '-q')
    s['add in a repository'] = {'rc': rc, 'made': made('t1'), 'said': out[-300:]}
    rc, out = cx(things, '.', 'add', 't2', '--meta.note=two', '-q')
    s['add in a category'] = {'rc': rc, 'made': made('t2'), 'said': out[-300:]}
    rc, out = cx(t1, '.', 'load', '-j')
    s['load in an artifact'] = {'rc': rc, 'one': '"note": "one"' in out, 'two': '"note": "two"' in out, 'nine': '"note": "nine"' in out}
    rc, out = cx(t1, '.', 'update', '--meta.x=1', '-q')
    changed = lambda folder: 'x:' in meta_of(folder) or '"x"' in meta_of(folder)
    s['update in an artifact'] = {'rc': rc, 'changed': [changed(t1), changed(t2), changed(other / 'demo.thing' / 't9')], 'said': out[-300:]}
    rc, out = cx(things, '.', 'find', '-j')
    s['find in a category'] = {'rc': rc, 'names': names(out)}
    rc, out = cx(mine, '.', 'demo.thing', 'find', '-j')
    s['find in a repository'] = {'rc': rc, 'names': names(out)}
    return s


def test_in_a_repository_s_folder_the_dot_and_a_category_add_an_artifact_to_that_repository(told):
    s = told['add in a repository']
    assert s['rc'] == 0 and s['made'] == [True, False, False, False], s


def test_in_a_category_s_folder_the_dot_adds_an_artifact_to_that_category_of_that_repository(told):
    s = told['add in a category']
    assert s['rc'] == 0 and s['made'] == [True, False, False, False], s


def test_in_an_artifact_s_folder_the_dot_loads_that_artifact(told):
    s = told['load in an artifact']
    assert s == {'rc': 0, 'one': True, 'two': False, 'nine': False}, s


def test_in_an_artifact_s_folder_the_dot_updates_that_artifact_alone(told):
    s = told['update in an artifact']
    assert s['rc'] == 0 and s['changed'] == [True, False, False], s


def test_in_a_category_s_folder_the_dot_finds_the_artifacts_of_that_category_in_that_repository(told):
    s = told['find in a category']
    assert s == {'rc': 0, 'names': ['t1', 't2']}, s


def test_in_a_repository_s_folder_the_dot_and_a_category_find_its_artifacts_there(told):
    s = told['find in a repository']
    assert s == {'rc': 0, 'names': ['t1', 't2']}, s


############################################################ deeper: below an artifact, a repository inside another one, the same name elsewhere
def answered(out):
    """What a command with -j answered, as a dictionary ({} where it answered none)."""
    tail = out.rsplit('-' * 60 + '\n', 1)[-1]
    try:
        return json.loads(tail[tail.index('{'):])
    except ValueError:
        return {}


@pytest.fixture(scope = 'module')
def deeper(tmp_path_factory):
    """Three plain repositories: r-other (FIRST in the home's list; it defines the category and holds a `t1` of its
    own), r-mine (it holds `t1` and `t2`), and r-inner, whose folder lies INSIDE the folder of r-mine and which
    comes last in the list."""
    box = tmp_path_factory.mktemp('dot-deeper')
    home = box / 'home'
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
    env.update({'CMETA_HOME': str(home), 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})

    def cx(cwd, *words):
        p = subprocess.run([sys.executable, '-B', '-m', 'cmeta'] + list(words), cwd = str(cwd), env = env, stdin = subprocess.DEVNULL,
                           stdout = subprocess.PIPE, stderr = subprocess.STDOUT, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    mine, other = box / 'r-mine', box / 'r-other'
    inner = mine / 'kept' / 'r-inner'
    write(mine / '_cmr.yaml', 'artifact: r-mine,1a2b3c4d5e6f7081\ncategory: repo,70ad3dc8b3084b1e\n')
    write(other / '_cmr.yaml', 'artifact: r-other,2b3c4d5e6f708192\ncategory: repo,70ad3dc8b3084b1e\n')
    write(inner / '_cmr.yaml', 'artifact: r-inner,3c4d5e6f70819203\ncategory: repo,70ad3dc8b3084b1e\n')
    write(other / 'category' / 'demo.thing' / '_cmeta.yaml',
          "artifact: demo.thing,3d4e5f6071829304\ncategory: category,dd9ea50e7f76467f\nlast_api_version: 1\n"
          "base_category_default_api_versions:\n  '1': 1\n")
    write(other / 'category' / 'demo.thing' / 'api' / 'v1.py', CODE)
    for folder in (other, mine, inner):                 # (r-other first, and the outer repository before the one inside it)
        rc, out = cx(box, 'repo', 'plug', str(folder), '-q')
        assert rc == 0, out[-400:]
    rc, out = cx(box, '--reindex', '-q')
    assert rc == 0, out[-400:]
    for name, note in (('r-other:t1', 'the one of the other repository'), ('r-mine:t1', 'one'), ('r-mine:t2', 'two')):
        rc, out = cx(box, 'demo.thing', 'add', name, '--meta.note=' + note, '-q')
        assert rc == 0, out[-400:]

    t1 = mine / 'demo.thing' / 't1'
    below = t1 / 'files' / 'deeper'
    below.mkdir(parents = True)
    changed = lambda folder, word: (word + ':') in meta_of(folder) or ('"%s"' % word) in meta_of(folder)
    where = lambda word: [changed(t1, word), changed(mine / 'demo.thing' / 't2', word), changed(other / 'demo.thing' / 't1', word)]
    note_of = lambda out: (answered(out).get('cmeta') or {}).get('note')
    s = {}
    # in the folder of an artifact whose name another repository - the first of the home's list - holds too
    rc, out = cx(t1, '.', 'load', '-j')
    s['load beside the same name'] = {'rc': rc, 'note': note_of(out)}
    rc, out = cx(t1, '.', 'update', '--meta.x=1', '-q')
    s['update beside the same name'] = {'rc': rc, 'changed': where('x')}
    # in a folder BELOW the folder of the artifact
    rc, out = cx(below, '.', 'load', '-j')
    s['load below an artifact'] = {'rc': rc, 'note': note_of(out)}
    rc, out = cx(below, '.', 'update', '--meta.y=2', '-q')
    s['update below an artifact'] = {'rc': rc, 'changed': where('y')}
    # in the folder of the repository that lies inside another one
    rc, out = cx(inner, '.', 'demo.thing', 'add', 't5', '--meta.note=five', '-q')
    s['add in the repository inside'] = {'rc': rc, 'made': [(r / 'demo.thing' / 't5').is_dir() for r in (inner, mine, other, home / 'repos' / 'local')],
                                        'said': out[-300:]}
    rc, out = cx(inner, '.', 'demo.thing', 'find', '-j')
    s['find in the repository inside'] = {'rc': rc, 'names': names(out)}
    return s


def test_beside_an_artifact_of_the_same_name_in_another_repository_the_dot_loads_the_one_of_its_folder(deeper):
    assert deeper['load beside the same name'] == {'rc': 0, 'note': 'one'}, deeper['load beside the same name']


def test_beside_an_artifact_of_the_same_name_in_another_repository_the_dot_updates_the_one_of_its_folder_alone(deeper):
    assert deeper['update beside the same name'] == {'rc': 0, 'changed': [True, False, False]}, deeper['update beside the same name']


def test_below_an_artifact_s_folder_the_dot_loads_that_artifact(deeper):
    assert deeper['load below an artifact'] == {'rc': 0, 'note': 'one'}, deeper['load below an artifact']


def test_below_an_artifact_s_folder_the_dot_updates_that_artifact_alone(deeper):
    assert deeper['update below an artifact'] == {'rc': 0, 'changed': [True, False, False]}, deeper['update below an artifact']


def test_in_a_repository_whose_folder_lies_inside_another_one_the_dot_adds_to_the_one_inside(deeper):
    s = deeper['add in the repository inside']
    assert s['rc'] == 0 and s['made'] == [True, False, False, False], s


def test_in_a_repository_whose_folder_lies_inside_another_one_the_dot_finds_what_the_one_inside_holds(deeper):
    assert deeper['find in the repository inside'] == {'rc': 0, 'names': ['t5']}, deeper['find in the repository inside']
