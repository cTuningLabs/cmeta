"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

What a page is told before an action with a side effect (misc.same_origin): true for a call of a page of this
server, never for a link that was followed. Until 0.46.0 a GET that a browser marks "none" (a link in a mail, a
chat, a document; a typed address) - and one it does not mark at all, on a plain-http server reached by a name of
the network - counted as the server's own page: the address of a changing action, followed by somebody whose
browser the server lets in, ran that action. The app runs in-process with FastAPI's TestClient against a fresh
<CMETA_HOME>; a stand-in for the engine's access keeps what a page would be handed. Skipped without fastapi or
httpx.
"""

import importlib.util
import os

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from fastapi.testclient import TestClient  # noqa: E402

import cmeta  # noqa: E402

APP_DIR = os.path.join(os.path.dirname(os.path.abspath(cmeta.__file__)), 'internal-repo', 'app', 'cserver')


@pytest.fixture()
def asked(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    monkeypatch.chdir(APP_DIR)
    spec = importlib.util.spec_from_file_location('cserver_app_own_call_under_test', os.path.join(APP_DIR, 'src', 'app.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    seen = []
    try:
        with TestClient(module.app, base_url='http://testserver') as client:
            module.cfg.clear()

            async def access(params):
                if isinstance(params.get('misc'), dict):
                    seen.append(params['misc'].get('same_origin'))
                return {'return': 0, 'json': {'ok': True}}

            module.cm.access = access

            def ask(method='GET', headers=None):
                seen.clear()
                url = '/made-up-page/?native_action=change'
                r = client.post(url, json={}, headers=headers or {}) if method == 'POST' else client.get(url, headers=headers or {})
                assert r.status_code == 200 and len(seen) == 1, (method, headers, r.status_code, seen)
                return seen[0]

            yield ask
    finally:
        module.cm.shutdown()


def test_a_link_that_was_followed_is_a_read(asked):
    # what a browser sends for a link in a mail or a document, and for a typed address
    assert asked(headers={'sec-fetch-site': 'none'}) is False
    # the page of another site that names the address (an image, a frame, a link on it)
    assert asked(headers={'sec-fetch-site': 'cross-site'}) is False
    assert asked(headers={'sec-fetch-site': 'same-site'}) is False
    # a browser that marks nothing (a plain-http server reached by a name of the network): a followed link has no
    # Referer, or another site's
    assert asked() is False
    assert asked(headers={'referer': 'https://elsewhere.example/a-page'}) is False


def test_the_pages_own_get_is_its_own(asked):
    assert asked(headers={'sec-fetch-site': 'same-origin'}) is True
    # ... and where the browser marks nothing, the page the request came from says it
    assert asked(headers={'referer': 'http://testserver/made-up-page/'}) is True
    # what the browser says wins over what a Referer says
    assert asked(headers={'referer': 'http://testserver/made-up-page/', 'sec-fetch-site': 'cross-site'}) is False


def test_a_post_is_as_before(asked):
    # the pages call their actions by POST: a browser names the page's own origin, or marks the request
    assert asked('POST', {'origin': 'http://testserver'}) is True
    assert asked('POST', {'sec-fetch-site': 'same-origin', 'origin': 'http://testserver'}) is True
    assert asked('POST', {'sec-fetch-site': 'cross-site'}) is False
    assert asked('POST', {'origin': 'https://elsewhere.example'}) is False
    # a program (the CLI, curl, a script) sends no header of a browser: it did not come from a page of another site
    assert asked('POST') is True
