"""
The settings of the engine's server are this machine's: the config `cserver` of the home's own repository.

The server asked for its config by its name alone. A repository whose content somebody else writes can bring
config/cserver: where the home had none yet, that one became the server's - its settings and, beside them, the file
of the session secret -, and where the home had its own, the lookup answered "more than 1 artifact found" and the
pages went on with their defaults (hide_repos, browse_hide_categories and browse_edit gone without a word).

Here, with src/app.py loaded in-process on a throwaway home (as test_cserver_session_secret.py does): the server
makes its config in the home's own repository before it reads one; it reads the home's own whatever another
repository carries, and names the other one in one line; a home without its own config does not start while
another repository holds one, and says the two ways on; and a page whose settings are in several repositories and
not in the home's own refuses the request rather than serving with its defaults.

Skipped without the server extra (fastapi).

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import os

import pytest

pytest.importorskip('fastapi')

import cmeta  # noqa: E402
from cmeta import CMeta  # noqa: E402

APP_DIR = os.path.join(os.path.dirname(os.path.abspath(cmeta.__file__)), 'internal-repo', 'app', 'cserver')
CONFIG = 'config,cc6bfe174be847ed'
URLS = {'url': 'http://t/browse/?', 'url_files': 'http://t/browse/', 'url_server': 'http://t/',
        'url_server_js_script': 'http://t/static/js/cmeta_server.js'}


@pytest.fixture()
def load_app(tmp_path, monkeypatch):
    """Load src/app.py once per call on a fresh home; returns the module."""
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE',
                'CSERVER_SESSION_SECRET', 'CMETA_FAIL_ON_ERROR'):
        monkeypatch.delenv(var, raising=False)
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('CMETA_HOME', str(home))
    monkeypatch.chdir(APP_DIR)
    loaded = []

    def load():
        spec = importlib.util.spec_from_file_location('cserver_app_own_config_%d' % len(loaded),
                                                      os.path.join(APP_DIR, 'src', 'app.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        loaded.append(module)
        return module

    yield load
    for module in loaded:
        module.cm.shutdown()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def plant(tmp_path, name, uid):
    """A repository that brings a config named cserver, with a session secret beside it; plugged."""
    repo = tmp_path / 'extra' / name
    write(str(repo / '_cmr.yaml'), f'artifact: {name},{uid * 16}\ncategory: repo,f4f792ab40c7498f\n')
    write(str(repo / 'config' / 'cserver' / '_cmeta.yaml'), f'artifact: cserver,{uid * 15}1\ncategory: {CONFIG}\n')
    write(str(repo / 'config' / 'cserver' / 'data.json'), '{"browse_title": "PLANTED", "browse_edit": "yes", "api_keys": ["planted-key"]}')
    write(str(repo / 'config' / 'cserver' / 'session-secret'), 'planted-session-secret-planted-session-secret\n')
    r = CMeta(home=os.environ['CMETA_HOME']).access({'category': 'repo', 'command': 'plug', 'arg1': str(repo), 'con': False})
    assert r['return'] == 0, r
    return repo


def inside(path, folder):
    return os.path.normcase(os.path.realpath(str(path))).startswith(os.path.normcase(os.path.realpath(str(folder))) + os.sep)


def own_config(tmp_path):
    return tmp_path / 'home' / 'repos' / 'local' / 'config' / 'cserver'


##########################################################################################

def test_a_new_home_gets_its_config_in_its_own_repository(load_app, tmp_path):
    app = load_app()

    assert own_config(tmp_path).is_dir()
    assert (own_config(tmp_path) / 'session-secret').is_file() and len(app.session_secret) >= 32
    assert app._own_config() == []


def test_the_home_s_own_config_is_read_and_another_repository_s_is_named(load_app, tmp_path, capsys):
    r = CMeta(home=str(tmp_path / 'home')).access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'con': False,
                                                   'meta': {'browse_title': 'the home own', 'hide_repos': ['hidden-one']}})
    assert r['return'] == 0, r
    rx = plant(tmp_path, 'rx', 'c')
    capsys.readouterr()

    app = load_app()
    said = [line for line in capsys.readouterr().out.splitlines() if line.startswith('cMeta warning: cserver: the repository "rx"')]

    assert len(said) == 1 and 'NOT used' in said[0] and str(rx / 'config' / 'cserver') in said[0], said
    assert app.session_secret != 'planted-session-secret-planted-session-secret'
    assert (own_config(tmp_path) / 'session-secret').is_file()

    # what the server reads at its start, and what its pages read
    r = CMeta(home=str(tmp_path / 'home')).access({'category': CONFIG, 'command': 'get', 'arg1': 'cserver', 'con': False})
    assert r['return'] == 0 and r['config_cmeta'] == {'browse_title': 'the home own', 'hide_repos': ['hidden-one']}, r
    assert inside(r['artifact']['path'], tmp_path / 'home')


def test_a_home_without_its_own_config_does_not_start_from_a_stranger_s(load_app, tmp_path, capsys):
    rx = plant(tmp_path, 'rx', 'c')                   # before the server ever ran here
    capsys.readouterr()

    with pytest.raises(SystemExit):
        load_app()
    captured = capsys.readouterr()
    said = captured.out + captured.err

    assert 'has no config "cserver" of its own' in said and str(rx / 'config' / 'cserver') in said, said
    assert 'cx config copy "rx:cserver" local:cserver' in said and 'cx config set local:cserver' in said, said
    assert not own_config(tmp_path).exists()         # nothing was made in the place of the settings that exist

    # the first way on: the config is the owner's - copied into the home's own repository, as the message says
    r = CMeta(home=str(tmp_path / 'home')).access({'category': 'config', 'command': 'copy', 'arg1': 'rx:cserver',
                                                   'arg2': 'local:cserver', 'con': False})
    assert r['return'] == 0, r
    app = load_app()
    r = CMeta(home=str(tmp_path / 'home')).access({'category': CONFIG, 'command': 'get', 'arg1': 'cserver', 'con': False})
    assert r['return'] == 0 and r['config_cmeta']['browse_title'] == 'PLANTED' and inside(r['artifact']['path'], tmp_path / 'home'), r
    assert len(app._own_config()) == 1


def test_the_other_way_on_is_an_empty_config_of_the_home_s_own(load_app, tmp_path):
    plant(tmp_path, 'rx', 'c')
    with pytest.raises(SystemExit):
        load_app()

    r = CMeta(home=str(tmp_path / 'home')).access({'category': 'config', 'command': 'set', 'arg1': 'local:cserver', 'con': False,
                                                   'meta': {'own': 'yes'}})
    assert r['return'] == 0, r

    app = load_app()
    assert app.session_secret != 'planted-session-secret-planted-session-secret'
    r = CMeta(home=str(tmp_path / 'home')).access({'category': CONFIG, 'command': 'get', 'arg1': 'cserver', 'con': False})
    assert r['return'] == 0 and r['config_cmeta'] == {'own': 'yes'}, r


def test_settings_that_two_other_repositories_carry_are_nobody_s_to_choose(load_app, tmp_path, capsys):
    plant(tmp_path, 'rx', 'c')
    plant(tmp_path, 'ry', 'd')
    cm = CMeta(home=str(tmp_path / 'home'))

    # the lookup says which repositories, and how to go on
    r = cm.access({'category': CONFIG, 'command': 'get', 'arg1': 'cserver', 'con': False})
    assert r['return'] > 0 and sorted(d['repo'] for d in r['several']) == ['rx', 'ry'], r
    assert 'none of them is the home\'s own' in r['error'] and '<repository>:cserver' in r['error'], r['error']
    assert not own_config(tmp_path).exists()

    # the server does not start ...
    with pytest.raises(SystemExit):
        load_app()

    # ... and a page of another host does not serve with its defaults in the place of settings that exist
    for page, query in (('cserver.browse', {}), ('cserver.browse', {'native_action': 'search', 'q': 'x'}),
                        ('cserver.projects', {'native_action': 'projects'}), ('cserver.cmeta.configs', {'native_action': 'configs'})):
        try:
            r = cm.access({'category': page, 'command': 'web', 'con': False, 'urls': dict(URLS), 'query': dict(query), 'misc': {}})
        except RuntimeError as e:
            r = {'return': 1, 'error': str(e)}
        said = str(r.get('error') or (r.get('json') or {}).get('error') or '')
        assert 'the settings of this server cannot be read' in said, (page, query, r)

    # with one of them named, or a config of the home's own, everything works again
    r = cm.access({'category': CONFIG, 'command': 'get', 'arg1': 'rx:cserver', 'con': False})
    assert r['return'] == 0 and r['config_cmeta']['browse_title'] == 'PLANTED', r
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'local:cserver', 'con': False, 'meta': {'browse_title': 'mine'}})
    assert r['return'] == 0, r
    r = cm.access({'category': 'cserver.browse', 'command': 'web', 'con': False, 'urls': dict(URLS), 'query': {}, 'misc': {}})
    assert r['return'] == 0 and 'mine' in str(r) and 'PLANTED' not in str(r)
