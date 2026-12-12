"""
Integration tests: `config set` / `config unset` ask whether the call may write.

The values of a config artifact lie in a file of their own (data.json) that the config category writes itself. Until
this fix a person's own request changed a config artifact of any repository it could READ, also where the scope of
the request said that it may write nowhere (write_repos) - an ordinary artifact's update under the same scope was
refused. Now the same question is asked. What the code that serves a call does for the machine's settings - a call
into the config category that carries no scope key itself - is as before: no scope holds there.

Each test runs against a fresh <CMETA_HOME> in tmp_path with repositories of its own, one per label.

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import os
import subprocess
import sys

import pytest

from cmeta import CMeta

# the repositories of a test home: alias -> the label written into its _cmr.yaml
REPOS = {'gen-repo': 'general', 'conf-repo': 'confidential'}

# the config artifacts: name as given to the config category -> a value of its own
CONFIGS = {'machine-settings': 'blue', 'gen-repo:shared-settings': 'green', 'conf-repo:kept-settings': 'red'}

# scopes of a person's own request that may read gen-repo and may not write into it
NO_WRITE = ({'clearance': 'general', 'write_repos': 'none'}, {'clearance': 'general', 'write_repos': 'conf-repo'},
            {'write_repos': 'none'}, {'write_repos': 'local'})


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path))
    cm = CMeta(home=str(tmp_path))

    for alias, label in REPOS.items():
        r = cm.access({'category': 'repo', 'command': 'create', 'arg1': alias, 'con': False, 'meta': {'sensitivity': label}})
        assert r['return'] == 0, r

    for name, colour in CONFIGS.items():
        r = cm.access({'category': 'config', 'command': 'set', 'arg1': name, 'meta': {'colour': colour, 'size': 'small'}, 'con': False})
        assert r['return'] == 0, r
    return cm


def values(cm, name, **scope):
    r = cm.access(dict({'category': 'config,cc6bfe174be847ed', 'command': 'get', 'arg1': name, 'con': False}, **scope))
    return r.get('config_cmeta') if r.get('return') == 0 else None


def change(cm, command, name, meta, **scope):
    return cm.access(dict({'category': 'config', 'command': command, 'arg1': name, 'meta': meta, 'con': False}, **scope))


def clean(cm):
    repos = cm.repos
    return repos.clearance is None and repos.hidden_repos == () and repos._write_scopes == ()


def test_a_persons_own_request_changes_a_config_only_where_it_may_write(cm):
    name, as_it_was = 'gen-repo:shared-settings', {'colour': 'green', 'size': 'small'}

    # read, yes: the repository is within the clearance - changed or emptied, no: the write scope does not name it
    for scope in NO_WRITE:
        r = change(cm, 'set', name, {'colour': 'changed'}, **scope)
        assert r['return'] == 1 and 'changing a config refused' in r['error'], (scope, r)
        r = change(cm, 'unset', name, {'colour': None}, **scope)
        assert r['return'] == 1 and 'changing a config refused' in r['error'], (scope, r)
        assert values(cm, name) == as_it_was, scope

    # the reason is the one every other write gives
    r = change(cm, 'set', name, {'colour': 'changed'}, clearance='general', write_repos='none')
    assert 'this call may write into no repository' in r['error'], r
    r = change(cm, 'set', name, {'colour': 'changed'}, write_repos='conf-repo')
    assert 'this call may not write into the repository "gen-repo"' in r['error'], r

    # ... as an ordinary artifact's update under the same scope is refused
    r = cm.access({'category': 'log', 'command': 'create', 'arg1': 'gen-repo:a-note', 'con': False})
    assert r['return'] == 0, r
    r = cm.access({'category': 'log', 'command': 'update', 'arg1': 'gen-repo:a-note', 'meta': {'x': 1}, 'con': False,
                   'clearance': 'general', 'write_repos': 'none'})
    assert r['return'] == 1 and 'this call may write into no repository' in r['error'], r
    assert clean(cm)


def test_where_the_write_scope_names_the_repository_the_config_is_changed(cm):
    name = 'gen-repo:shared-settings'

    r = change(cm, 'set', name, {'colour': 'teal'}, clearance='general', write_repos='gen-repo')
    assert r['return'] == 0, r
    assert values(cm, name) == {'colour': 'teal', 'size': 'small'}

    r = change(cm, 'unset', name, {'size': None}, clearance='general', write_repos='gen-*')
    assert r['return'] == 0, r
    assert values(cm, name) == {'colour': 'teal'}

    # a clearance alone is no write scope: a call that reads the repository writes into it, as any artifact's update
    r = change(cm, 'set', name, {'colour': 'green'}, clearance='general')
    assert r['return'] == 0, r
    assert values(cm, name) == {'colour': 'green'}
    assert clean(cm)


def test_a_config_of_a_repository_out_of_the_scope_is_neither_changed_nor_told_apart(cm):
    # above the clearance, or hidden by name: the request does not reach it, whatever its write scope says
    for scope in ({'clearance': 'general'}, {'clearance': 'general', 'write_repos': 'conf-repo'}, {'hide_repos': 'conf-repo'}):
        for command, meta in (('set', {'colour': 'changed'}), ('unset', {'colour': None})):
            r = change(cm, command, 'conf-repo:kept-settings', meta, **scope)
            assert r['return'] > 0, (scope, command, r)
        assert values(cm, 'conf-repo:kept-settings') == {'colour': 'red', 'size': 'small'}, scope
    assert clean(cm)


def test_without_any_scope_every_write_goes_through_as_ever(cm):
    for name in CONFIGS:
        r = change(cm, 'set', name, {'more': 1})
        assert r['return'] == 0, (name, r)
        assert values(cm, name)['more'] == 1, name
        r = change(cm, 'unset', name, {'more': None})
        assert r['return'] == 0, (name, r)
        assert 'more' not in values(cm, name), name

    # a new one is made on demand, as ever
    r = change(cm, 'set', 'a-new-config', {'colour': 'white'})
    assert r['return'] == 0, r
    assert values(cm, 'a-new-config') == {'colour': 'white'}
    assert clean(cm)


def test_the_code_that_serves_a_call_keeps_the_machines_settings_whatever_the_scope(cm):
    # a call into the config category that carries no scope key itself, made while a scope holds: the code of a
    # category or of a page that reads and keeps a setting - the scope is set aside for it, as before this fix
    for scope in ({'clearance': 'public', 'write_repos': 'none'}, {'clearance': 'general', 'write_repos': 'gen-repo'},
                  {'write_repos': 'none'}):
        saved = cm.repos.push_scope(**scope)
        try:
            for name in CONFIGS:
                r = change(cm, 'set', name, {'kept': 'yes'})
                assert r['return'] == 0, (scope, name, r)
                r = change(cm, 'unset', name, {'kept': None})
                assert r['return'] == 0, (scope, name, r)
        finally:
            cm.repos.pop_scope(saved)
    for name, colour in CONFIGS.items():
        assert values(cm, name) == {'colour': colour, 'size': 'small'}, name
    assert clean(cm)


def test_showing_a_config_writes_nothing_and_is_not_refused(cm):
    # `config set <name>` without keys only shows it: no write, no question
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'gen-repo:shared-settings', 'con': False,
                   'clearance': 'general', 'write_repos': 'none'})
    assert r['return'] == 0, r
    assert clean(cm)


def test_the_command_line(cm, tmp_path):
    env = dict(os.environ, CMETA_HOME=str(tmp_path))
    for var in ('CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX'):
        env.pop(var, None)

    def cx(*args):
        p = subprocess.run([sys.executable, '-m', 'cmeta', *args], env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        return p.returncode, p.stdout.decode('utf-8', 'replace')

    code, out = cx('config', 'set', 'gen-repo:shared-settings', '--meta.colour=changed', '--clearance=general', '--write_repos=none')
    assert code != 0 and 'changing a config refused' in out, out
    code, out = cx('config', 'unset', 'gen-repo:shared-settings', '--meta.colour', '--write_repos=none')
    assert code != 0 and 'changing a config refused' in out, out
    assert values(cm, 'gen-repo:shared-settings') == {'colour': 'green', 'size': 'small'}

    code, out = cx('config', 'set', 'gen-repo:shared-settings', '--meta.colour=teal', '--clearance=general', '--write_repos=gen-repo')
    assert code == 0, out
    assert values(cm, 'gen-repo:shared-settings')['colour'] == 'teal'

    code, out = cx('config', 'set', 'gen-repo:shared-settings', '--meta.colour=green')
    assert code == 0, out
