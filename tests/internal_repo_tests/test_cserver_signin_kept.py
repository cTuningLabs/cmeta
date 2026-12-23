"""
How long a browser stays signed in to the engine's server (src/app.py of the app cserver), and what a start says
when its sign-ins will not outlive it.

The key that signs the session cookie is kept in the file session-secret beside the config cserver, so that a restart
keeps every browser signed in. A start that could keep no key - the config could not be read at that moment, the file
cannot be read or written, or is empty - took a random one without a word: every browser was asked again, and again
after the next restart. Here: such a start says it in ONE line of the standard output (what it means, why, what to
do) and never shows a key; a start with a kept key, a pinned one or `random` says nothing.

The tick "Keep me signed in for 7 days" counts from the sign-in: a browser that is used every day is asked again on
the eighth. session_renew_days of the config - off by default - lets each use of such a sign-in move its end to a
week after that use, never past that many days after the sign-in itself. Here: without the key the cookie holds what
it always held and the week counts from the sign-in; with it a use prolongs, the cap ends the sign-in whatever the
use (with login_mfa the password AND the mailed code are asked again), a sign-in that ran out stays out, and a
sign-in without the tick, by a code alone or made before the key was set is never prolonged; a value that prolongs
nothing is said in one line at the start and counts as not set.

The app runs in-process with FastAPI's TestClient on a fresh <CMETA_HOME> in tmp_path. The wall clock of the test
process is moved on by hand: the server, the signature of the cookie and the client's cookie jar all read it. The
mail goes to a fake SMTP server. Skipped without the server extra (fastapi) or httpx.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import base64
import builtins
import hashlib
import importlib.util
import json
import os
import re
import smtplib
import sys
import time

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from fastapi.testclient import TestClient  # noqa: E402

import cmeta  # noqa: E402
from cmeta import CMeta  # noqa: E402

APP_DIR = os.path.join(os.path.dirname(os.path.abspath(cmeta.__file__)), 'internal-repo', 'app', 'cserver')
PASSWORD = 'correct horse'
LOGIN = '/_cserver_login'
PAGE = '/static/js/cmeta_server.js'                    # behind the gate as every page, and served without a worker
NOT_KEPT = 'cMeta warning: cserver: every browser that was signed in to this server has to sign in again now'
DAY = 86400
WEEK = 7 * DAY


def clean_environment(monkeypatch, home):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE',
                'CMETA_FAIL_ON_ERROR', 'CSERVER_SESSION_SECRET', 'CSERVER_SESSION_MAX_AGE'):
        monkeypatch.delenv(var, raising=False)

    home.mkdir()
    monkeypatch.setenv('CMETA_HOME', str(home))
    monkeypatch.chdir(APP_DIR)


def load_module(name, before=None):
    """src/app.py as a module of its own; `before` are names put into it before its code runs."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(APP_DIR, 'src', 'app.py'))
    module = importlib.util.module_from_spec(spec)
    for key, value in (before or {}).items():
        setattr(module, key, value)
    spec.loader.exec_module(module)
    return module


##########################################################################################
# The line of a start that keeps no key

@pytest.fixture()
def load_app(tmp_path, monkeypatch):
    """Load src/app.py once per call on a fresh home - a start of the server; returns the module."""
    clean_environment(monkeypatch, tmp_path / 'home')
    loaded = []

    def load(before=None):
        loaded.append(load_module('cserver_app_signin_kept_%d' % len(loaded), before))
        return loaded[-1]

    yield load
    for module in loaded:
        module.cm.shutdown()


def own_config(tmp_path):
    return tmp_path / 'home' / 'repos' / 'local' / 'config' / 'cserver'


KEY_FILE = os.path.join('config', 'cserver', 'session-secret')      # as a line names it, after the home's folders


def make_config(tmp_path):
    """The config cserver of the home, before the server ever ran there: its folder is where the key is kept."""
    r = CMeta(home=str(tmp_path / 'home')).access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'con': False,
                                                   'meta': {'own': 'yes'}})
    assert r['return'] == 0, r
    assert own_config(tmp_path).is_dir()
    return own_config(tmp_path)


def said_of(capsys):
    """(the lines about a key that is not kept, everything on the standard output, everything on the standard error)"""
    captured = capsys.readouterr()
    return [line for line in captured.out.splitlines() if 'sign in again' in line], captured.out, captured.err


def config_answers(monkeypatch, answer):
    """The engine's `config get cserver` of this process answers `answer` (an exception is raised): a home that is
    busy at the moment of a start."""
    from cmeta.core import CMeta as Core
    real = Core.access

    def access(self, request):
        if (isinstance(request, dict) and request.get('command') == 'get' and request.get('arg1') == 'cserver'
                and str(request.get('category', '')).startswith('config')):
            if isinstance(answer, Exception):
                raise answer
            return dict(answer)
        return real(self, request)

    monkeypatch.setattr(Core, 'access', access)


def test_a_start_with_a_kept_key_says_nothing(load_app, tmp_path, capsys):
    first = load_app().session_secret                           # the first start makes the key and keeps it
    lines, out, err = said_of(capsys)
    assert lines == [] and 'session cookie' not in out + err, (out, err)
    assert (own_config(tmp_path) / 'session-secret').is_file()

    assert load_app().session_secret == first                   # the next one reads it
    lines, out, err = said_of(capsys)
    assert lines == [] and 'session cookie' not in out + err, (out, err)


def test_a_start_with_a_key_that_was_put_there_says_nothing(load_app, tmp_path, capsys):
    planted = 'a-kept-key-of-this-test-0123456789-abcdefghij'
    (make_config(tmp_path) / 'session-secret').write_text(planted + '\n', encoding='utf-8')
    capsys.readouterr()

    assert load_app().session_secret == planted
    assert said_of(capsys)[0] == []


@pytest.mark.parametrize('value', ['a-pinned-key-for-several-servers-0123456789', 'random'])
def test_a_start_with_a_key_of_the_environment_says_nothing(load_app, monkeypatch, capsys, value):
    monkeypatch.setenv('CSERVER_SESSION_SECRET', value)         # pinned, or a random one that was asked for
    load_app()
    lines, out, err = said_of(capsys)
    assert lines == [] and 'session cookie' not in out + err, (out, err)


@pytest.mark.parametrize('answer, reason', [
    ({'return': 1, 'error': 'the home is busy: no answer in 10 seconds'}, '(the home is busy: no answer in 10 seconds)'),
    ({'return': 0, 'artifact': {}}, '(its folder is not in the answer)'),
    (RuntimeError('the index is being written\nby another process'), '(RuntimeError: the index is being written)'),
])
def test_a_start_that_could_not_read_the_config_says_so(load_app, monkeypatch, capsys, answer, reason):
    config_answers(monkeypatch, answer)
    first = load_app().session_secret
    lines, out, err = said_of(capsys)

    assert len(lines) == 1 and lines[0].startswith(NOT_KEPT), (out, err)
    assert 'and again after its next restart - the key that signs the session cookie is a random one' in lines[0]
    assert 'the config "cserver" could not be read when the server started ' + reason in lines[0], lines
    assert 'Try "cx config get cserver"' in lines[0] and 'by another process' not in out
    assert 'sign in again' not in err                           # a warning: the standard output
    assert len(first) >= 32 and first not in out + err          # a key all the same, and never shown

    assert load_app().session_secret != first                   # ... of that start alone
    assert len(said_of(capsys)[0]) == 1


def test_a_start_whose_key_file_is_empty_says_so(load_app, tmp_path, capsys):
    path = make_config(tmp_path) / 'session-secret'
    path.write_text('', encoding='utf-8')
    capsys.readouterr()

    first = load_app().session_secret
    lines, out, err = said_of(capsys)
    assert len(lines) == 1 and lines[0].startswith(NOT_KEPT), (out, err)
    assert 'because the file ' in lines[0] and KEY_FILE + ' is empty. Remove that file' in lines[0], lines
    assert first not in out + err and path.read_text(encoding='utf-8') == ''

    assert load_app().session_secret != first                   # every start signs every browser out, and says it
    assert len(said_of(capsys)[0]) == 1

    path.unlink()                                               # what the line says to do
    kept = load_app().session_secret
    assert said_of(capsys)[0] == [] and path.read_text(encoding='utf-8').strip() == kept
    assert load_app().session_secret == kept


def test_a_start_that_cannot_write_the_key_file_says_so(load_app, tmp_path, monkeypatch, capsys):
    path = make_config(tmp_path) / 'session-secret'
    real = os.open

    def no_new_file_there(name, flags, *args, **kwargs):
        if os.path.basename(str(name)) == 'session-secret':
            raise PermissionError(13, 'Permission denied', str(name))
        return real(name, flags, *args, **kwargs)

    monkeypatch.setattr(os, 'open', no_new_file_there)
    capsys.readouterr()

    first = load_app().session_secret
    lines, out, err = said_of(capsys)
    assert len(lines) == 1 and lines[0].startswith(NOT_KEPT), (out, err)
    assert 'because the file ' in lines[0], lines
    assert KEY_FILE + ' cannot be written (PermissionError: Permission denied). Check the rights of its folder' in lines[0], lines
    assert first not in out + err and not path.exists()
    assert load_app().session_secret != first


def test_a_start_that_cannot_read_the_key_file_says_so(load_app, tmp_path, capsys):
    path = make_config(tmp_path) / 'session-secret'
    planted = 'a-kept-key-nobody-may-read-0123456789-abcdefghij'
    path.write_text(planted + '\n', encoding='utf-8')
    capsys.readouterr()

    def not_this_file(name, *args, **kwargs):
        if os.path.basename(str(name)) == 'session-secret':
            raise PermissionError(13, 'Permission denied', str(name))
        return builtins.open(name, *args, **kwargs)

    first = load_app(before={'open': not_this_file}).session_secret
    lines, out, err = said_of(capsys)
    assert len(lines) == 1 and lines[0].startswith(NOT_KEPT), (out, err)
    assert 'because the file ' in lines[0], lines
    assert KEY_FILE + ' cannot be read (PermissionError: Permission denied). Check whose that file is' in lines[0], lines
    assert first != planted and planted not in out + err and first not in out + err
    assert path.read_text(encoding='utf-8') == planted + '\n'   # the file is left as it is


def test_a_folder_in_the_place_of_the_key_file(load_app, tmp_path, capsys):
    """Nothing stands in for the file system here: the name is taken by a folder (it cannot be read as a file on one
    system, cannot be written on another)."""
    path = make_config(tmp_path) / 'session-secret'
    path.mkdir()
    capsys.readouterr()

    first = load_app().session_secret
    lines, out, err = said_of(capsys)
    assert len(lines) == 1 and lines[0].startswith(NOT_KEPT), (out, err)
    assert 'because the file ' in lines[0], lines
    assert KEY_FILE + ' cannot be read (' in lines[0] or KEY_FILE + ' cannot be written (' in lines[0], lines
    assert len(first) >= 32 and first not in out + err and path.is_dir()
    assert load_app().session_secret != first


def test_a_line_that_cannot_be_written_does_not_stop_the_start(load_app, tmp_path, monkeypatch, capsys):
    (make_config(tmp_path) / 'session-secret').write_text('', encoding='utf-8')
    load_app()                                                  # (the home is ready: this line alone is left to say)

    class Gone:
        """A console that is no longer there."""

        def write(self, text):
            raise OSError(22, 'Invalid argument')

        def flush(self):
            raise OSError(22, 'Invalid argument')

    with monkeypatch.context() as during:
        during.setattr(sys, 'stdout', Gone())
        app = load_app()
        line = app._session_key_not_kept('this is a test', 'Do nothing')

    assert len(app.session_secret) >= 32 and line.startswith(NOT_KEPT) and line.endswith('because this is a test. Do nothing')


##########################################################################################
# A sign-in prolonged by use

class FakeSMTP:
    """smtplib.SMTP / SMTP_SSL that keeps what it is given."""
    sent = []

    def __init__(self, host, port, timeout=None):
        self.host, self.port = host, port

    def ehlo(self):
        pass

    def starttls(self):
        pass

    def login(self, user, password):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)

    def quit(self):
        pass


class Clock:
    """The wall clock of this process, moved on by hand."""

    def __init__(self, monkeypatch):
        self.ahead = 0.0
        real = time.time
        monkeypatch.setattr(time, 'time', lambda: real() + self.ahead)

    def later(self, days=0.0, hours=0.0, minutes=0.0):
        self.ahead += days * DAY + hours * 3600 + minutes * 60


@pytest.fixture()
def server(tmp_path, monkeypatch):
    """(the cserver app module, a client that is not on the server's machine, the clock): a password is asked."""
    clean_environment(monkeypatch, tmp_path / 'home')
    monkeypatch.setattr(smtplib, 'SMTP', FakeSMTP)
    monkeypatch.setattr(smtplib, 'SMTP_SSL', FakeSMTP)
    FakeSMTP.sent = []
    app = load_module('cserver_app_signin_kept_gate')
    try:
        with TestClient(app.app) as client:
            # (the e-mailed codes in this test's own folder, and the settings of this test whatever a worker read:
            # test_cserver_gate_mfa.py says why)
            own = tmp_path / 'cserver-config'
            own.mkdir()
            app.cfg_path = str(own)
            app.cfg.clear()
            app.cfg.update({'password_sha256': hashlib.sha256(PASSWORD.encode('utf-8')).hexdigest(), 'password_allow_local': 'no'})
            app._login_failures.clear()
            yield app, client, Clock(monkeypatch)
    finally:
        app.cm.shutdown()


def with_mail(app, mfa):
    app.cfg.update({'login_email': 'me@example.com', 'login_mfa': 'yes' if mfa else 'no', 'login_smtp_host': 'smtp.example.com',
                    'login_smtp_user': 'admin@example.com', 'login_smtp_password': 'x'})


def post(client, **form):
    return client.post(LOGIN, data=dict({'next': PAGE}, **form), follow_redirects=False)


def sign_in(client, tick=True):
    r = post(client, password=PASSWORD, keep='1') if tick else post(client, password=PASSWORD)
    assert r.status_code == 303 and r.headers['location'] == PAGE, r.text
    return r


def code_of(msg):
    return re.search(r'\b(\d{6})\b', msg['Subject']).group(1)


def session_of(client):
    """What the session cookie of the client holds (it is signed, not hidden)."""
    value = client.cookies.get('cserver_session') or ''
    return json.loads(base64.b64decode(value.split('.')[0])) if value else {}


def is_in(client):
    r = client.get(PAGE)
    assert r.status_code in (200, 401), r.status_code
    assert (r.status_code == 401) == ('type="password"' in r.text or 'name="code"' in r.text)
    return r.status_code == 200


def near(seconds):
    return pytest.approx(seconds, abs=60)


def test_without_the_key_the_week_counts_from_the_sign_in(server):
    """As it always was: the cookie holds the two keys it held, the tick says the same words, no use moves the end."""
    app, client, clock = server
    r = client.get(PAGE)
    assert r.status_code == 401 and '> Keep me signed in for 7 days (12 hours otherwise)</label>' in r.text

    sign_in(client)
    session = session_of(client)
    assert sorted(session) == ['auth', 'auth_until'] and session['auth_until'] == near(time.time() + WEEK)

    for _ in range(6):                                          # used every day
        clock.later(days=1)
        assert is_in(client) and session_of(client) == session
    clock.later(hours=23, minutes=50)
    assert is_in(client)
    clock.later(minutes=20)                                     # a week after the sign-in: asked again
    assert not is_in(client)

    sign_in(client, tick=False)                                 # without the tick: 12 hours
    session = session_of(client)
    assert sorted(session) == ['auth', 'auth_until'] and session['auth_until'] == near(time.time() + 12 * 3600)
    clock.later(hours=11)
    assert is_in(client) and session_of(client) == session
    clock.later(hours=1, minutes=10)
    assert not is_in(client)


def test_with_the_key_a_use_moves_the_end_to_a_week_after_it(server):
    app, client, clock = server
    app.cfg['session_renew_days'] = '30'
    assert '> Keep me signed in for 7 days after the last use, 30 days at most (12 hours otherwise)</label>' in client.get(PAGE).text

    sign_in(client)
    made = time.time()
    session = session_of(client)
    assert sorted(session) == ['auth', 'auth_since', 'auth_until']
    assert session['auth_since'] == near(made) and session['auth_until'] == near(made + WEEK)

    for _ in range(4):                                          # used every five days: in on the 20th day
        clock.later(days=5)
        assert is_in(client)
        now = session_of(client)
        assert now['auth_until'] == near(time.time() + WEEK)
        assert now['auth_since'] == session['auth_since'] and now['auth'] == session['auth']

    session = session_of(client)
    clock.later(days=7, minutes=10)                             # not used for a week: asked again ...
    assert not is_in(client)
    clock.later(minutes=1)
    assert not is_in(client) and session_of(client) == session  # ... and a sign-in that ran out is not brought back


def test_the_days_are_a_limit_that_no_use_moves(server):
    app, client, clock = server
    app.cfg['session_renew_days'] = 10
    sign_in(client)
    made = time.time()

    clock.later(days=6)
    assert is_in(client) and session_of(client)['auth_until'] == near(made + 10 * DAY)     # not the 13th day
    clock.later(days=3)
    assert is_in(client) and session_of(client)['auth_until'] == near(made + 10 * DAY)
    clock.later(hours=23, minutes=50)
    assert is_in(client)
    clock.later(minutes=20)                                     # ten days after the sign-in, used the day before
    assert not is_in(client)
    assert session_of(client).get('auth_since') == near(made)   # the time of the sign-in was never moved

    sign_in(client)                                             # a new sign-in counts from itself
    assert session_of(client)['auth_since'] == near(time.time())


def test_days_beyond_the_life_of_the_cookie_itself(server):
    """The cookie has a life of its own (31 days from when it was last written): a use that prolongs writes it again."""
    app, client, clock = server
    app.cfg['session_renew_days'] = '60'
    sign_in(client)

    for _ in range(9):                                          # every six days, to the 54th
        clock.later(days=6)
        assert is_in(client)
    clock.later(days=5, hours=23)
    assert is_in(client)
    clock.later(hours=2)
    assert not is_in(client)


def test_a_sign_in_without_the_tick_is_never_prolonged(server):
    app, client, clock = server
    app.cfg['session_renew_days'] = '30'
    sign_in(client, tick=False)
    session = session_of(client)
    assert sorted(session) == ['auth', 'auth_until'] and session['auth_until'] == near(time.time() + 12 * 3600)

    for _ in range(11):                                         # used every hour
        clock.later(hours=1)
        assert is_in(client) and session_of(client) == session
    clock.later(hours=1, minutes=10)
    assert not is_in(client)

    # ... and the time of a sign-in WITH the tick does not stay behind for the next one without it
    sign_in(client)
    assert 'auth_since' in session_of(client)
    sign_in(client, tick=False)
    assert sorted(session_of(client)) == ['auth', 'auth_until']


def test_the_end_is_written_again_when_it_moves_by_an_hour(server):
    app, client, clock = server
    app.cfg['session_renew_days'] = '30'
    sign_in(client)
    session = session_of(client)

    clock.later(minutes=50)
    assert is_in(client) and session_of(client) == session      # the requests of one page do not write it each
    clock.later(minutes=15)
    assert is_in(client) and session_of(client)['auth_until'] == near(time.time() + WEEK)
    assert session_of(client)['auth_until'] - session['auth_until'] == near(65 * 60)


def test_a_sign_in_from_before_the_key_is_not_prolonged(server):
    app, client, clock = server
    sign_in(client)                                             # its cookie does not say when it was made
    session = session_of(client)

    app.cfg['session_renew_days'] = '30'                        # the key set, the server started again
    clock.later(days=6)
    assert is_in(client) and session_of(client) == session
    clock.later(days=1, minutes=10)
    assert not is_in(client)

    sign_in(client)                                             # the next sign-in is
    clock.later(days=6)
    assert is_in(client)
    clock.later(days=6)
    assert is_in(client)

    app.cfg.pop('session_renew_days')                           # the key taken away again: the end stays where it is
    session = session_of(client)
    clock.later(days=6)
    assert is_in(client) and session_of(client) == session
    clock.later(days=1, minutes=10)
    assert not is_in(client)


def test_with_two_steps_the_days_bring_both_back(server):
    """login_mfa: the password, then a mailed code. A use prolongs the sign-in; the days over, BOTH are asked again."""
    app, client, clock = server
    with_mail(app, mfa=True)
    app.cfg['session_renew_days'] = '14'

    r = post(client, password=PASSWORD, keep='1')
    assert r.status_code == 401 and 'name="code"' in r.text and len(FakeSMTP.sent) == 1
    assert 'auth_since' not in session_of(client) and not is_in(client)       # the password alone: nothing yet
    r = post(client, email='0', code=code_of(FakeSMTP.sent[0]))
    assert r.status_code == 303, r.text
    made = time.time()
    session = session_of(client)
    assert sorted(session) == ['auth', 'auth_email', 'auth_since', 'auth_until'] and session['auth_since'] == near(made)

    clock.later(days=5)
    assert is_in(client)
    clock.later(days=5)                                         # the tenth day: in by use alone, no code since the first
    assert is_in(client) and len(FakeSMTP.sent) == 1
    assert session_of(client)['auth_until'] == near(made + 14 * DAY)
    clock.later(days=3, hours=23)
    assert is_in(client)

    clock.later(hours=2)                                        # the days are over: the password first ...
    r = client.get(PAGE)
    assert r.status_code == 401 and 'type="password"' in r.text and 'name="code"' not in r.text
    assert 'The password first' in post(client, email='0', code='123456').text
    r = post(client, password=PASSWORD, keep='1')               # ... which mails a new code ...
    assert r.status_code == 401 and len(FakeSMTP.sent) == 2 and not is_in(client)
    assert 'auth_since' not in session_of(client) and 'auth_until' not in session_of(client)
    assert post(client, email='0', code=code_of(FakeSMTP.sent[1])).status_code == 303
    assert is_in(client) and session_of(client)['auth_since'] == near(time.time())          # ... and only that code opens


def test_with_two_steps_and_no_tick_nothing_is_prolonged(server):
    app, client, clock = server
    with_mail(app, mfa=True)
    app.cfg['session_renew_days'] = '14'

    post(client, password=PASSWORD)
    assert post(client, email='0', code=code_of(FakeSMTP.sent[0])).status_code == 303
    session = session_of(client)
    assert sorted(session) == ['auth', 'auth_email', 'auth_until']

    clock.later(hours=11)
    assert is_in(client) and session_of(client) == session
    clock.later(hours=1, minutes=10)
    assert not is_in(client)


def test_a_sign_in_by_a_code_alone_is_never_prolonged(server):
    app, client, clock = server
    with_mail(app, mfa=False)
    app.cfg.update({'session_renew_days': '30', 'login_days': '2'})

    sign_in(client)                                             # with the tick first: its time must not stay behind
    assert 'auth_since' in session_of(client)

    post(client, send='0')
    assert post(client, email='0', code=code_of(FakeSMTP.sent[0])).status_code == 303
    session = session_of(client)
    assert sorted(session) == ['auth_email', 'auth_until'] and session['auth_until'] == near(time.time() + 2 * DAY)

    clock.later(days=1, hours=12)
    assert is_in(client) and session_of(client) == session
    clock.later(hours=12, minutes=10)
    assert not is_in(client)


@pytest.mark.parametrize('value, said', [
    ('soon', 'session_renew_days "soon" is not a whole number of days above zero (30, for example): it counts as not set'),
    ('-5', 'session_renew_days "-5" is not a whole number of days above zero'),
    ('2.5', 'session_renew_days "2.5" is not a whole number of days above zero'),
    (True, 'session_renew_days "True" is not a whole number of days above zero'),
    ('3', 'session_renew_days "3" is not above the 7 days of the tick "Keep me signed in"'),
    (7, 'session_renew_days "7" is not above the 7 days of the tick "Keep me signed in"'),
])
def test_a_value_that_prolongs_nothing_is_said_and_counts_as_not_set(server, capsys, value, said):
    app, client, clock = server
    app.cfg['session_renew_days'] = value
    capsys.readouterr()

    lines = app._renew_days_said()
    captured = capsys.readouterr()
    assert len(lines) == 1 and lines[0].startswith('cMeta warning: cserver: ' + said), lines
    assert lines[0].endswith(' - no sign-in is prolonged by use') and '\n' not in lines[0]
    assert captured.out.splitlines() == lines and captured.err == ''

    # ... and everything is as without the key
    assert '> Keep me signed in for 7 days (12 hours otherwise)</label>' in client.get(PAGE).text
    sign_in(client)
    session = session_of(client)
    assert sorted(session) == ['auth', 'auth_until']
    clock.later(days=6)
    assert is_in(client) and session_of(client) == session
    clock.later(days=1, minutes=10)
    assert not is_in(client)


@pytest.mark.parametrize('value, days', [(None, 0), ('', 0), (0, 0), ('0', 0), (False, 0), ('30', 30), (' 8 ', 8), (30, 30),
                                         pytest.param('1' + '0' * 400, 36500, id='a-number-of-401-digits')])
def test_a_value_that_is_right_is_not_spoken_of(server, capsys, value, days):
    app, client, clock = server
    if value is not None:
        app.cfg['session_renew_days'] = value
    capsys.readouterr()

    assert app._renew_days_said() == [] and capsys.readouterr().out == ''
    assert app._renew_seconds() == days * DAY
    assert client.get(PAGE).status_code == 401                  # the page of the sign-in is drawn whatever the number
    sign_in(client)
    assert ('auth_since' in session_of(client)) == (days > 0)


def test_the_start_says_a_value_that_prolongs_nothing(load_app, monkeypatch, capsys, tmp_path):
    app = load_app()

    async def the_config_of_this_test(request):
        return {'return': 0, 'config_cmeta': {'session_renew_days': 'soon'}, 'artifact': {'path': str(tmp_path)}}

    monkeypatch.setattr(app.cm, 'access', the_config_of_this_test)
    capsys.readouterr()

    with TestClient(app.app):                                   # the start of the server
        pass

    captured = capsys.readouterr()
    lines = [line for line in captured.out.splitlines() if 'session_renew_days' in line]
    assert len(lines) == 1 and lines[0].startswith('cMeta warning: cserver: session_renew_days "soon" is not a whole number'), captured.out
    assert 'session_renew_days' not in captured.err
