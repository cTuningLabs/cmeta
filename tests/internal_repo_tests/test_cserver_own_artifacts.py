"""
What a module keeps for this machine is the home's own, never a repository's - and nothing an artifact holds is
unpickled.

The pages of the engine's server keep a cache (cache::cserver--browse, cache::cserver--cmeta-configs), an index of
the files (result::cserver-browse-files) and a trash in artifacts, and the server reads its settings from the config
`cserver`. They were found by their alias alone: a repository whose content somebody else writes - a clone that is
pulled, a repository people push into - could bring an artifact of that name, and it was taken where the home had
none yet, or where the scope of a reader's request showed that repository and not the home's own. The cache of
/browse was a pickle: loading the planted file ran what it held in the process of the server.

Here, on a throwaway home with such a repository (`rx`): the planted cache is never read - its pickle would create
a marker file, and none appears - by either way in; the page still searches with words (the call of the page, and
the same call a door for programs makes under a reader's scope); a home that still holds a pickle of before works,
never loads it and writes plain data in its place; a cache file with values of the wrong shape is data that is
checked; the index of the files and the cache of the configs page stay the home's own; and the config of the home's
own repository is the machine's setting when another repository carries one of that name.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import json
import os
import pickle
import sqlite3

import pytest

from cmeta import CMeta

URLS = {'url': 'http://t/browse/?', 'url_files': 'http://t/browse/', 'url_server': 'http://t/',
        'url_server_js_script': 'http://t/static/js/cmeta_server.js'}
LOG = 'log,487a7639093a4685'
CACHE = 'cache,1ebdcc1cc30c4022'
READER = {'allow_repos': ['rx'], 'clearance': 'general'}        # a reader of rx: the home's own repository is not shown
MARKER = []                                                     # the file a planted pickle makes when it is loaded


class Touch:
    """A pickle of this makes the marker file when it is loaded - a harmless proof that it was."""

    def __reduce__(self):
        return (open, (MARKER[0], 'w'))


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def planted_pickle(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        pickle.dump(Touch(), f, protocol=4)


@pytest.fixture()
def home(tmp_path, monkeypatch):
    """(cm, tmp_path): a throwaway home, never used."""
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    root = tmp_path / 'home'
    root.mkdir()
    monkeypatch.setenv('CMETA_HOME', str(root))
    MARKER[:] = [str(tmp_path / 'MARKER')]
    return CMeta(home=str(root)), tmp_path


def plant(cm, tmp_path):
    """The repository `rx`, as somebody else wrote it: an artifact of its own, and artifacts named like the pages'
    own - the cache of /browse (a pickle that makes the marker, and a file of the new name), the index of the
    files, the cache of the configs page, and a config `cserver`."""
    rx = tmp_path / 'extra' / 'rx'
    write(str(rx / '_cmr.yaml'), 'artifact: rx,cccccccccccccccc\ncategory: repo,f4f792ab40c7498f\n')
    write(str(rx / 'log' / 'n1' / '_cmeta.yaml'), f'artifact: n1,c2c2c2c2c2c2c2c2\ncategory: {LOG}\n')
    write(str(rx / 'log' / 'n1' / '_desc.yaml'), 'name: zqplainword of rx\n')

    cache = rx / 'cache' / 'cserver--browse'
    write(str(cache / '_cmeta.yaml'), f'artifact: cserver--browse,c1c1c1c1c1c1c1c1\ncategory: {CACHE}\ntags:\n- cserver.browse\n- 14b2334988864507\n')
    planted_pickle(str(cache / 'desc_index.pickle'))
    write(str(cache / 'desc_index.json'), json.dumps({'format': 2, 'files': {
        str(rx / 'log' / 'n1' / '_desc.yaml'): [[1.0, 1], [], [], [], ['name: zqplantedword', 20]]}}))

    files = rx / 'result' / 'cserver-browse-files'
    write(str(files / '_cmeta.yaml'), 'artifact: cserver-browse-files,c3c3c3c3c3c3c3c3\ncategory: result,6567e4df4d04488a\n'
                                      'tags:\n- cserver.browse\n- file-search\n')
    write(str(files / 'files.sqlite'), 'not a database: the planted one\n')

    configs = rx / 'cache' / 'cserver--cmeta-configs'
    write(str(configs / '_cmeta.yaml'), f'artifact: cserver--cmeta-configs,c4c4c4c4c4c4c4c4\ncategory: {CACHE}\n'
                                        'tags:\n- cserver.cmeta.configs\n- cc8dd8bdf9fe4132\n')
    write(str(configs / 'scan.json'), '{"planted": true}')

    write(str(rx / 'config' / 'cserver' / '_cmeta.yaml'), 'artifact: cserver,c5c5c5c5c5c5c5c5\ncategory: config,cc6bfe174be847ed\n')
    write(str(rx / 'config' / 'cserver' / 'data.json'), '{"browse_title": "PLANTED", "browse_edit": "yes"}')

    r = cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(rx), 'con': False})
    assert r['return'] == 0, r
    return rx


def search(cm, q, scope=None, wait=True):
    """The search of the page with words (they look into the descriptions: the connection index is built and its
    cache read) - the call of the page, and of a door for programs under a reader's scope."""
    request = {'category': 'cserver.browse', 'command': 'web', 'con': False, 'urls': dict(URLS),
               'query': {'native_action': 'search', 'q': q, 'cats': 'log'}, 'misc': {}}
    request.update(scope or {})
    r = cm.access(request)
    assert r['return'] == 0, r
    assert 'error' not in r['json'], r['json']
    return sorted((row['repo'], row['alias']) for row in r['json']['rows'])


def own_cache(tmp_path, alias='cserver--browse', category='cache'):
    return tmp_path / 'home' / 'repos' / 'local' / category / alias


def inside(path, folder):
    return os.path.normcase(os.path.realpath(str(path))).startswith(os.path.normcase(os.path.realpath(str(folder))) + os.sep)


def wait_for(condition, seconds=20):
    import time
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.1)
    return condition()


##########################################################################################
# The cache of /browse: the two ways in

def test_a_home_without_its_cache_yet_does_not_take_the_one_a_repository_brings(home, capsys):
    cm, tmp_path = home
    rx = plant(cm, tmp_path)                                  # before the page was ever used: the home has no cache
    capsys.readouterr()

    assert search(cm, 'zqplainword') == [('rx', 'n1')]        # the page searches with words
    assert search(cm, 'zqplantedword') == []                  # ... and not with what the planted file says
    said = [line for line in capsys.readouterr().out.splitlines() if line.startswith('cMeta warning: cserver.browse')]

    assert wait_for(lambda: (own_cache(tmp_path) / 'desc_index.json').is_file())
    assert not os.path.exists(MARKER[0])                      # the planted pickle was never loaded
    assert len(said) == 1 and 'NOT used' in said[0] and str(rx / 'cache' / 'cserver--browse') in said[0], said

    # the planted files are as they were: nothing was written there
    assert json.loads((rx / 'cache' / 'cserver--browse' / 'desc_index.json').read_text(encoding='utf-8'))['files'].popitem()[1][4][0] == 'name: zqplantedword'
    assert (rx / 'cache' / 'cserver--browse' / 'desc_index.pickle').is_file()

    # a new process of the server: the same
    cm2 = CMeta(home=str(tmp_path / 'home'))
    assert search(cm2, 'zqplainword') == [('rx', 'n1')]
    assert not os.path.exists(MARKER[0])


def test_a_reader_s_scope_that_shows_the_repository_and_not_the_home_s_own_does_not_take_it_either(home, capsys):
    cm, tmp_path = home
    assert search(cm, 'anything') == []                       # the home has its cache artifact
    assert own_cache(tmp_path).is_dir()
    plant(cm, tmp_path)

    # each in a process of its own (the cache is read once per process): a reader's request first
    for scope in (READER, None, READER):
        cm2 = CMeta(home=str(tmp_path / 'home'))
        assert search(cm2, 'zqplainword', scope) == [('rx', 'n1')], scope
        assert search(cm2, 'zqplantedword', scope) == [], scope
        assert not os.path.exists(MARKER[0]), scope

    # the command line of the page, under the reader's scope
    r = CMeta(home=str(tmp_path / 'home')).access(dict({'category': 'cserver.browse', 'command': 'query', 'arg1': 'zqplainword',
                                                        'as_json': True, 'con': False}, **READER))
    assert r['return'] == 0, r
    assert not os.path.exists(MARKER[0])


##########################################################################################
# The file of before, and a file that is not what it should be

def test_a_home_with_a_pickle_of_before_never_loads_it_and_writes_plain_data(home):
    cm, tmp_path = home
    write(str(tmp_path / 'extra' / 'mine' / '_cmr.yaml'), 'artifact: mine,dddddddddddddddd\ncategory: repo,f4f792ab40c7498f\n')
    write(str(tmp_path / 'extra' / 'mine' / 'log' / 'm1' / '_cmeta.yaml'), f'artifact: m1,d1d1d1d1d1d1d1d1\ncategory: {LOG}\n')
    write(str(tmp_path / 'extra' / 'mine' / 'log' / 'm1' / '_desc.yaml'), 'name: zqmineword\n')
    assert cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(tmp_path / 'extra' / 'mine'), 'con': False})['return'] == 0

    # the cache artifact of the home, as an engine of before left it: a pickle (here one that would make the marker)
    r = cm.own_artifact(CACHE, 'cserver--browse', tags=['cserver.browse', '14b2334988864507'])
    assert r['return'] == 0 and inside(r['path'], tmp_path / 'home'), r
    planted_pickle(os.path.join(r['path'], 'desc_index.pickle'))

    assert search(cm, 'zqmineword') == [('mine', 'm1')]
    assert wait_for(lambda: os.path.isfile(os.path.join(r['path'], 'desc_index.json')))
    assert wait_for(lambda: not os.path.exists(os.path.join(r['path'], 'desc_index.pickle')))      # not kept
    assert not os.path.exists(MARKER[0])

    data = json.loads(open(os.path.join(r['path'], 'desc_index.json'), encoding='utf-8').read())
    assert data['format'] == 2 and any(f.endswith('_desc.yaml') for f in data['files']), data.keys()

    # the next process reads the plain file back
    assert search(CMeta(home=str(tmp_path / 'home')), 'zqmineword') == [('mine', 'm1')]


def test_what_the_cache_file_holds_is_checked(home):
    cm, tmp_path = home
    desc = tmp_path / 'extra' / 'mine' / 'log' / 'm1' / '_desc.yaml'
    write(str(tmp_path / 'extra' / 'mine' / '_cmr.yaml'), 'artifact: mine,dddddddddddddddd\ncategory: repo,f4f792ab40c7498f\n')
    write(str(tmp_path / 'extra' / 'mine' / 'log' / 'm1' / '_cmeta.yaml'), f'artifact: m1,d1d1d1d1d1d1d1d1\ncategory: {LOG}\n')
    write(str(desc), 'name: zqmineword\n')
    assert cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(tmp_path / 'extra' / 'mine'), 'con': False})['return'] == 0

    st = os.stat(desc)
    r = cm.own_artifact(CACHE, 'cserver--browse')
    for bad in ({'format': 2, 'files': {str(desc): [[st.st_mtime, st.st_size], 'x', [], [], ['name: zqwrong', 5]]}},
                {'format': 2, 'files': {str(desc): [[st.st_mtime, st.st_size], [['a', 'b', 'c', 4]], [], [], ['t', 0]]}},
                {'format': 2, 'files': {str(desc): {'not': 'a list'}}},
                {'format': 2, 'files': [1, 2, 3]},
                {'format': 1, 'files': {}},
                ['not', 'a', 'dict']):
        write(os.path.join(r['path'], 'desc_index.json'), json.dumps(bad))
        cm2 = CMeta(home=str(tmp_path / 'home'))
        assert search(cm2, 'zqmineword') == [('mine', 'm1')], bad             # the file itself was read again
        assert search(cm2, 'zqwrong') == [], bad

    # an entry of the right shape is the cache: the file is not read while its time and size stand
    write(os.path.join(r['path'], 'desc_index.json'),
          json.dumps({'format': 2, 'files': {str(desc): [[st.st_mtime, st.st_size], [], [], [], ['name: zqcachedword', 19]]}}))
    assert search(CMeta(home=str(tmp_path / 'home')), 'zqcachedword') == [('mine', 'm1')]


def test_nothing_in_the_engine_unpickles_a_file_of_an_artifact():
    """The engine's own index (<home>/index/*.pkl) is the home's and is written by the engine alone: the reader of
    cmeta/utils/files.py loads it, and `load_files` never hands that reader a file of an artifact that is no data.
    The one other place is a person's own converter (`cx utils pickle2json <file>`: the file is the one they name).
    And cmeta/protected.py makes its own copies of parsed records that way: bytes that this process made of data that it had
    parsed itself (_as_bytes), in its memory alone - never bytes of a file.
    No page, category or app of the engine loads a pickle, and no YAML is read with a loader that builds objects."""
    import cmeta

    root = os.path.dirname(cmeta.__file__)
    found = []
    for folder, _dirs, names in os.walk(root):
        for name in names:
            if not name.endswith('.py'):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding='utf-8') as f:
                text = f.read()
            for word in ('pickle.load(', 'pickle.loads(', 'marshal.load(', 'marshal.loads(', 'shelve.open(', 'dill.load(',
                         'yaml.unsafe_load(', 'yaml.full_load(', 'Loader=yaml.Loader', 'Loader=yaml.UnsafeLoader',
                         'Loader=yaml.FullLoader'):
                if word in text:
                    found.append((os.path.relpath(path, root).replace(os.sep, '/'), word))

    assert sorted(set(found)) == [('internal-repo/category/utils/api/v1.py', 'pickle.load('), ('protected.py', 'pickle.loads('),
                                  ('utils/files.py', 'pickle.load(')], found
    with open(os.path.join(root, 'protected.py'), encoding='utf-8') as f:
        text = f.read()
    assert text.count('pickle.loads(') == 1 and 'def _from_bytes(blob):' in text and 'pickle.load(' not in text, 'one place, for bytes of _as_bytes alone'


##########################################################################################
# The index of the files, the cache of the configs page, the trash

def test_the_index_of_the_files_and_the_configs_cache_are_the_home_s_own(home):
    cm, tmp_path = home
    rx = plant(cm, tmp_path)
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'local:cserver', 'con': False,
                   'meta': {'browse_file_search': 'yes'}})
    assert r['return'] == 0, r

    for scope in (READER, None):
        cm2 = CMeta(home=str(tmp_path / 'home'))
        r = cm2.access(dict({'category': 'cserver.browse', 'command': 'files', 'sweep': True, 'wait': True, 'con': False}, **(scope or {})))
        assert r['return'] == 0, r
        r = cm2.access(dict({'category': 'cserver.cmeta.configs', 'command': 'list', 'con': False}, **(scope or {})))
        assert r['return'] == 0, r

    # the planted files are as they were, and the pages' own are in the home's repository
    assert (rx / 'result' / 'cserver-browse-files' / 'files.sqlite').read_text(encoding='utf-8') == 'not a database: the planted one\n'
    assert (rx / 'cache' / 'cserver--cmeta-configs' / 'scan.json').read_text(encoding='utf-8') == '{"planted": true}'
    assert sorted(os.listdir(rx / 'result' / 'cserver-browse-files')) == ['_cmeta.yaml', 'files.sqlite']
    assert own_cache(tmp_path, 'cserver--cmeta-configs').is_dir()

    try:
        sqlite3.connect(':memory:').execute('create virtual table t using fts5(x)')
    except sqlite3.Error:
        return                                                # (this Python's SQLite has no FTS5: no index of the files)
    assert (own_cache(tmp_path, 'cserver-browse-files', 'result') / 'files.sqlite').is_file()


def test_a_file_is_read_under_the_folder_the_index_names_never_by_a_path_of_the_database(tmp_path):
    path = os.path.join(os.path.dirname(importlib.util.find_spec('cmeta').origin), 'internal-repo', 'category',
                        'cserver.browse', 'api', 'files_index.py')
    spec = importlib.util.spec_from_file_location('files_index_under_test', path)
    fx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fx)

    root = tmp_path / 'artifact'
    (root / 'sub').mkdir(parents=True)
    (root / 'sub' / 'own.txt').write_text('the zqownword of the artifact\n', encoding='utf-8')
    (tmp_path / 'secret.txt').write_text('the zqsecretword elsewhere\n', encoding='utf-8')

    assert fx._under(str(root), 'sub/own.txt') == os.path.join(str(root), 'sub', 'own.txt')
    for rel in ('../secret.txt', 'sub/../../secret.txt', '/etc/passwd', '', 'sub//own.txt', './sub/own.txt'):
        assert fx._under(str(root), rel) is None, rel
    assert fx._under(None, 'sub/own.txt') is None and fx._under('', 'sub/own.txt') is None

    assert 'zqownword' in fx.snippet(str(root), 'sub/own.txt', ['zqownword'])
    assert fx.snippet(str(root), '../secret.txt', ['zqsecretword']) == ''


def test_own_artifact_is_made_in_the_home_s_own_repository_whatever_calls_itself_local(home):
    cm, tmp_path = home
    r = cm.own_artifact(CACHE, 'mine-alone', create=False)
    assert r['return'] == 16, r

    # a repository that calls itself "local" and carries an artifact of the name
    other = tmp_path / 'extra' / 'other'
    write(str(other / '_cmr.yaml'), 'artifact: local,eeeeeeeeeeeeeeee\ncategory: repo,f4f792ab40c7498f\n')
    write(str(other / 'cache' / 'mine-alone' / '_cmeta.yaml'), f'artifact: mine-alone,e1e1e1e1e1e1e1e1\ncategory: {CACHE}\n')
    assert cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(other), 'con': False})['return'] == 0

    own = cm.repos.own_repo()
    assert own['uid'] == '9a3280b14a4285c9' and inside(os.path.join(own['path'], 'x'), tmp_path / 'home')

    for scope in (None, {'allow_repos': ['eeeeeeeeeeeeeeee'], 'clearance': 'general'}, {'hide_repos': ['local']},
                  {'write_repos': 'none'}):
        saved = cm.repos.push_scope(**scope) if scope else None
        try:
            r = cm.own_artifact(CACHE, 'mine-alone', tags=['t1'], meta={'name': 'mine'})
        finally:
            if saved is not None:
                cm.repos.pop_scope(saved)

        assert r['return'] == 0, (scope, r)
        assert inside(r['path'], own['path']) and r['created'] == (scope is None), (scope, r)
        assert [os.path.normcase(d['path']) for d in r['look_alikes']] == [os.path.normcase(str(other / 'cache' / 'mine-alone'))]

    # the scope of the caller is as it was
    assert not cm.repos.scoped and not cm.repos.write_scoped


##########################################################################################
# The settings of the machine

def test_the_config_of_the_home_s_own_repository_is_the_machine_s_setting(home, capsys):
    cm, tmp_path = home
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'con': False,
                   'meta': {'browse_title': 'the home own', 'hide_repos': ['hidden-one']}})
    assert r['return'] == 0, r
    plant(cm, tmp_path)
    capsys.readouterr()

    for command in ('get', 'read'):
        r = CMeta(home=str(tmp_path / 'home')).access({'category': 'config', 'command': command, 'arg1': 'cserver', 'con': False})
        assert r['return'] == 0, (command, r)
        assert r['config_cmeta'] == {'browse_title': 'the home own', 'hide_repos': ['hidden-one']}, (command, r)
        assert inside(r['artifact']['path'], tmp_path / 'home'), r['artifact']['path']

    # the page of a reader whose scope shows `rx` and not the home's own repository: the settings are the home's
    r = CMeta(home=str(tmp_path / 'home')).access(dict({'category': 'cserver.browse', 'command': 'web', 'con': False,
                                                        'urls': dict(URLS), 'query': {}, 'misc': {}}, **READER))
    assert r['return'] == 0, r
    assert 'the home own' in str(r) and 'PLANTED' not in str(r)

    said = [line for line in capsys.readouterr().out.splitlines() if line.startswith('cMeta warning: the config "cserver"')]
    assert said and all('is also in the repository "rx"' in line for line in said), said

    # a write goes to the home's own too, and the other one is reached by its repository
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'con': False, 'meta': {'browse_title': 'changed'}})
    assert r['return'] == 0, r
    r = cm.access({'category': 'config', 'command': 'get', 'arg1': 'cserver', 'con': False})
    assert r['config_cmeta']['browse_title'] == 'changed'
    r = cm.access({'category': 'config', 'command': 'get', 'arg1': 'rx:cserver', 'con': False})
    assert r['return'] == 0 and r['config_cmeta'] == {'browse_title': 'PLANTED', 'browse_edit': 'yes'}, r

    # a config that one repository alone carries is read as before, wherever it is
    write(str(tmp_path / 'extra' / 'rx' / 'config' / 'only-there' / '_cmeta.yaml'),
          'artifact: only-there,c6c6c6c6c6c6c6c6\ncategory: config,cc6bfe174be847ed\n')
    write(str(tmp_path / 'extra' / 'rx' / 'config' / 'only-there' / 'data.json'), '{"a": 1}')
    assert cm.access({'category': 'repo', 'command': 'reindex', 'arg1': 'rx', 'con': False})['return'] == 0
    r = cm.access({'category': 'config', 'command': 'read', 'arg1': 'only-there', 'con': False})
    assert r['return'] == 0 and r['config_cmeta'] == {'a': 1}, r
