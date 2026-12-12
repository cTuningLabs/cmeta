"""
Integration tests for `cx repo pull --site=<address>` (2026-12-08): the set of repositories a cMeta site lists for the
person whose key it is - its /repositories.json - cloned or brought up to date and registered on this machine.

A stand-in site on this machine's loopback answers /repositories.json to one key; the repositories it lists are local
bare repositories reached through file:// URLs (the git door of a real site, with the key in git's environment, is
tested with the site's own server, where it lives). A fresh CMETA_HOME, git's global and system configuration
replaced by a throwaway one.

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import http.server
import json
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from cmeta import CMeta

pytestmark = pytest.mark.skipif(shutil.which('git') is None, reason='git is not installed')

KEY = 'test_' + 'k' * 32


def _git(cwd, *args):
    p = subprocess.run(['git', *args], cwd=str(cwd), capture_output=True, text=True, check=True)
    return p.stdout.strip()


def _upstream(tmp_path, alias, uid):
    """A bare repository of cMeta (its _cmr.yaml first) and the work tree to push new commits from."""
    work = tmp_path / f'{alias}-work'
    work.mkdir()
    _git(work, 'init', '-q', '-b', 'main')
    (work / '_cmr.yaml').write_text(f'artifact: {alias},{uid}\ncategory: repo,f4f792ab40c7498f\n')
    _git(work, 'add', '-A')
    _git(work, 'commit', '-q', '-m', 'the record')
    bare = tmp_path / f'{alias}.git'
    _git(tmp_path, 'clone', '-q', '--bare', str(work), str(bare))
    _git(work, 'remote', 'add', 'origin', str(bare))
    return work, bare


class Site:
    """/repositories.json for one key, and nothing else."""

    def __init__(self, listed):
        self.listed, self.asked = listed, []
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                site.asked.append({'path': self.path, 'authorization': self.headers.get('Authorization', '')})
                if self.path != '/repositories.json':
                    self.send_response(404)
                    self.end_headers()
                    return
                if self.headers.get('Authorization', '') != 'Bearer ' + KEY:
                    body, code = b'{"return": 99, "error": "access forbidden"}', 403
                else:
                    body, code = json.dumps(site.listed).encode(), 200
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = 'http://127.0.0.1:%d' % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture()
def env(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_SITE_KEY'):
        monkeypatch.delenv(var, raising=False)

    gitconfig = tmp_path / 'gitconfig'
    gitconfig.write_text('[user]\n\tname = t\n\temail = t@example.com\n'
                         '[commit]\n\tgpgsign = false\n[tag]\n\tgpgsign = false\n'
                         '[init]\n\tdefaultBranch = main\n[pull]\n\trebase = false\n')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', str(gitconfig))
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.setenv('GIT_TERMINAL_PROMPT', '0')

    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('CMETA_HOME', str(home))

    key_file = tmp_path / 'site.key'
    key_file.write_text(KEY + '\n')

    return {'cm': CMeta(home=str(home)), 'home': home, 'tmp': tmp_path, 'key_file': str(key_file)}


def _pull(env, site, identity=None, **more):
    p = {'category': 'repo', 'command': 'pull', 'site': site, 'con': False}
    if identity is not None:
        p['identity'] = identity
    p.update(more)
    return env['cm'].access(p)


def _found(env, alias):
    r = env['cm'].access({'category': 'repo', 'command': 'find', 'arg1': alias, 'con': False})
    return [a['path'] for a in r.get('artifacts', [])] if r['return'] == 0 else []


def test_the_set_of_a_site_is_cloned_registered_and_brought_up(env):
    team_work, team_bare = _upstream(env['tmp'], 'example-team-books', 'a' * 16)
    src_work, src_bare = _upstream(env['tmp'], 'example@shared', 'b' * 16)
    _git(team_work, 'branch', 'review')
    _git(team_work, 'push', '-q', 'origin', 'review')
    site = Site({'return': 0, 'email': 'member@example.test', 'repositories': [
        {'repo': 'example-team-books', 'kind': 'git', 'git': team_bare.as_uri(), 'branch': 'review'},
        {'repo': 'example@shared', 'kind': 'source', 'source': src_bare.as_uri(), 'branch': 'main'}]})
    try:
        r = _pull(env, site.url, env['key_file'])
        assert r['return'] == 0, r.get('error')
        assert sorted((x['repo'], x['how']) for x in r['pulled']) == [('example-team-books', 'cloned'), ('example@shared', 'cloned')]
        books = env['home'] / 'repos' / 'example-team-books'
        assert _found(env, 'example-team-books') == [str(books)] and _git(books, 'rev-parse', '--abbrev-ref', 'HEAD') == 'review'
        assert _found(env, 'example@shared') == [str(env['home'] / 'repos' / 'example@shared')]
        assert site.asked[-1]['authorization'] == 'Bearer ' + KEY

        # new commits there: a second pull brings both up
        (team_work / 'ledger.txt').write_text('an entry\n')
        _git(team_work, 'add', '-A')
        _git(team_work, 'commit', '-q', '-m', 'an entry')
        _git(team_work, 'push', '-q', 'origin', 'HEAD:review')
        r = _pull(env, site.url, env['key_file'])
        assert r['return'] == 0, r.get('error')
        assert sorted(x['how'] for x in r['pulled']) == ['updated', 'updated'] and (books / 'ledger.txt').is_file()

        # a clone on another branch than the site's is left as it is, and named; the others are pulled all the same
        _git(books, 'checkout', '-q', '-b', 'mine')
        r = _pull(env, site.url, env['key_file'])
        assert r['return'] == 1 and [f['repo'] for f in r['failed']] == ['example-team-books']
        assert 'left as it is' in r['failed'][0]['error'] and [x['repo'] for x in r['pulled']] == ['example@shared']
    finally:
        site.stop()


def test_the_key_from_the_environment_and_the_refusals(env, monkeypatch):
    _, bare = _upstream(env['tmp'], 'example-one', 'c' * 16)
    site = Site({'return': 0, 'email': 'member@example.test', 'repositories': [
        {'repo': 'example-one', 'kind': 'git', 'git': bare.as_uri()}]})
    try:
        r = _pull(env, site.url)
        assert r['return'] == 1 and 'CMETA_SITE_KEY' in r['error']                        # no key at all

        monkeypatch.setenv('CMETA_SITE_KEY', 'wrong')
        r = _pull(env, site.url)
        assert r['return'] == 1 and 'refused the key' in r['error'] and _found(env, 'example-one') == []

        monkeypatch.setenv('CMETA_SITE_KEY', KEY)
        r = _pull(env, site.url)
        assert r['return'] == 0 and _found(env, 'example-one') == [str(env['home'] / 'repos' / 'example-one')]

        # what the address may be: https, or http on the loopback alone; nothing else with --site
        for bad in ('http://example.test', 'ftp://127.0.0.1', site.url + '/?x=1', 'https://user:pw@example.test'):
            r = _pull(env, bad)
            assert r['return'] == 1 and 'address of a cMeta site' in r['error'], bad
        r = _pull(env, site.url, arg1='example-one')
        assert r['return'] == 1 and 'name no repository' in r['error']

        # a folder that is there and is no clone is never touched
        monkeypatch.setenv('CMETA_SITE_KEY', KEY)
        site.listed['repositories'].append({'repo': 'example-two', 'kind': 'git', 'git': bare.as_uri()})
        taken = env['home'] / 'repos' / 'example-two'
        taken.mkdir()
        (taken / 'mine.txt').write_text('somebody\'s\n')
        r = _pull(env, site.url)
        assert r['return'] == 1 and [f['repo'] for f in r['failed']] == ['example-two'] and sorted(p.name for p in taken.iterdir()) == ['mine.txt']
    finally:
        site.stop()


def test_a_site_without_the_list(env):
    site = Site({})
    site.server.RequestHandlerClass.do_GET = lambda h: (h.send_response(404), h.end_headers())
    try:
        r = _pull(env, site.url, env['key_file'])
        assert r['return'] == 1 and 'no /repositories.json' in r['error']
    finally:
        site.stop()
