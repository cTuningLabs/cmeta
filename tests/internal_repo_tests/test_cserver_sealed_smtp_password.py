"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Tests for the SMTP password of the cserver app kept SEALED FOR KEYS (2026-12-15): login_smtp_password_file may
name a file that `cx protection encode --for=<this machine's key> --for+=<a team's key>` made. The server knows it
by what it starts with, whatever its name, and opens it by itself in its own process at each mail - with a person's
key of this cMeta home kept without a passphrase - so the right password reaches the SMTP server, a renewed file
is used by the next code without a restart, and a plain file is read as before. What does not open - keys that are
not here, a key with a passphrase (nothing is asked), a damaged file - is said on the login page with the reason
and the file's keys. The password is in no page, no printed line, no error and not in the environment.

The app runs in-process with FastAPI's TestClient against a fresh <CMETA_HOME> in tmp_path; the mail goes to a
stand-in SMTP server of the test on 127.0.0.1 (a port the system picks) that keeps what AUTH it was given.
Throwaway keys and made-up names only. Skipped without the server extra (fastapi), httpx or a libsodium.
"""

import base64
import email
import email.policy
import hashlib
import html
import importlib.util
import os
import re
import socket
import subprocess
import sys
import threading

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from fastapi.testclient import TestClient  # noqa: E402

import cmeta  # noqa: E402
from cmeta import CMeta  # noqa: E402

APP_DIR = os.path.join(os.path.dirname(os.path.abspath(cmeta.__file__)), 'internal-repo', 'app', 'cserver')
KEYS = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
PASSWORD = 'correct horse'
LOGIN = '/_cserver_login'
USER = 'mailbox@example.com'
VALUE, RENEWED = 'a made-up mailbox value 5e2b-91c7', 'a made-up value after its renewal 0a44'
PHRASE = 'a made-up phrase for ana'
CLEAN = ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_PROTECTION_KEY',
         'CMETA_PROTECTION_IDENTITY', 'CMETA_PROTECTION_PASSPHRASE', 'CMETA_PROTECT_PROVIDER')


class Mailbox:
    """A stand-in SMTP server on 127.0.0.1, on a port the system picks: it keeps the AUTH it was given (user,
    password) and the mails, and speaks no more SMTP than smtplib needs to send one."""

    def __init__(self):
        self.auth, self.mails, self.talks = [], [], 0
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def close(self):
        self.sock.close()

    def _serve(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._talk, args=(conn,), daemon=True).start()

    def _talk(self, conn):
        self.talks += 1
        with conn, conn.makefile('rwb') as f:
            def say(line):
                f.write(line.encode('ascii') + b'\r\n')
                f.flush()

            say('220 stand-in ESMTP')
            while True:
                line = f.readline()
                if not line:
                    return
                words = line.strip().decode('utf-8', 'replace')
                upper = words.upper()
                if upper.startswith('EHLO'):
                    say('250-stand-in')
                    say('250 AUTH PLAIN')
                elif upper.startswith('AUTH PLAIN'):
                    given = words[len('AUTH PLAIN'):].strip()
                    if not given:
                        say('334 ')
                        given = f.readline().strip().decode('ascii', 'replace')
                    parts = base64.b64decode(given).split(b'\0')
                    self.auth.append((parts[-2].decode('utf-8'), parts[-1].decode('utf-8')))
                    say('235 accepted')
                elif upper.startswith(('MAIL FROM', 'RCPT TO', 'RSET', 'NOOP', 'HELO')):
                    say('250 ok')
                elif upper == 'DATA':
                    say('354 go on')
                    data = b''
                    for more in iter(f.readline, b''):
                        if more == b'.\r\n':
                            break
                        data += more
                    self.mails.append(email.message_from_bytes(data, policy=email.policy.default))
                    say('250 kept')
                elif upper == 'QUIT':
                    say('221 bye')
                    return
                else:
                    say('502 not here')


class Home:
    """The keys and the sealed files of a cMeta home of the test: commands as a person types them, and calls."""

    def __init__(self, path):
        self.path = str(path)
        self.files = os.path.join(self.path, 'files')
        os.makedirs(self.files)
        self.cm = CMeta(home=self.path)

    def cx(self, *args):
        e = {k: v for k, v in os.environ.items() if k not in CLEAN}
        e['CMETA_HOME'] = self.path
        p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, env=e, timeout=600)
        return p.returncode, p.stdout.decode('utf-8', 'replace')

    def key(self, *words):
        rc, out = self.cx('protection.key', *words)
        assert rc == 0, out
        r = self.cm.access({'category': KEYS, 'command': 'status', 'arg1': words[1], 'con': False})
        assert r['return'] == 0, r
        return r['keys'][0]

    def file(self, name, data=None):
        p = os.path.join(self.files, name)
        if data is not None:
            with open(p, 'wb') as f:
                f.write(data)
        return p

    def sealed(self, name, keys, value=VALUE):
        """The value sealed for these keys into files/<name>, put in place at once (a renewal never leaves half a
        file); the plain file does not stay."""
        plain, new, path = self.file(name + '.plain', (value + '\n').encode('utf-8') if isinstance(value, str) else value), \
            self.file(name + '.new'), self.file(name)
        r = self.cm.access({'category': PROTECTION, 'command': 'encode', 'arg1': plain, 'arg2': new, 'force': True, 'for': list(keys),
                            'con': False})
        assert r['return'] == 0, r
        os.remove(plain)
        os.replace(new, path)
        return path


class Pages:
    """Everything the server answered, kept to look for the password in it."""

    def __init__(self, client):
        self.client, self.texts = client, []

    def post(self, **form):
        r = self.client.post(LOGIN, data=dict({'next': '/settings'}, **form), follow_redirects=False)
        self.texts.append(r.text + repr(dict(r.headers)))
        return r

    def get(self, url):
        r = self.client.get(url)
        self.texts.append(r.text + repr(dict(r.headers)))
        return r

    def said(self, r):
        """The message of the login page, as a person reads it."""
        m = re.search(r'<p class="msg[^"]*">(.*?)</p>', r.text, re.S)
        return html.unescape(m.group(1)) if m else ''

    def sign_in(self, mailbox):
        """The password, then the code the stand-in server was mailed: the pages open. Returns the page after the password."""
        before = len(mailbox.mails)
        r = self.post(password=PASSWORD)
        assert 'A code was sent to m***@example.com' in r.text, self.said(r)
        assert len(mailbox.mails) == before + 1 and mailbox.mails[-1]['To'] == 'me@example.com'
        code = re.search(r'\b(\d{6})\b', mailbox.mails[-1]['Subject']).group(1)
        assert self.post(email='0', code=code).status_code == 303 and self.get('/settings').status_code == 200
        return r


@pytest.fixture()
def server(tmp_path, monkeypatch):
    """The cserver app module, its pages, a stand-in SMTP server and the keys of a fresh home: this machine's own key
    (no passphrase), Ana's (a passphrase) and the administrators' team key she holds. MFA is set up; the SMTP
    password comes from the file a test names in app.cfg['login_smtp_password_file']."""
    for var in CLEAN:
        monkeypatch.delenv(var, raising=False)
    (tmp_path / 'home').mkdir()
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))

    home = Home(tmp_path / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    with open(home.file('ana.phrase'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(PHRASE + '\n')
    home.vm1 = home.key('person', 'vm1-key', '--who=a made-up machine', '--no_passphrase')
    home.ana = home.key('person', 'ana-key', '--who=Ana (made up)', '--passphrase_file=' + home.file('ana.phrase'))
    home.admins = home.key('team', 'site-admins', '--holders+=ana-key', '--team=made-up administrators')

    monkeypatch.chdir(APP_DIR)
    mailbox = Mailbox()
    spec = importlib.util.spec_from_file_location('cserver_app_sealed_smtp_under_test', os.path.join(APP_DIR, 'src', 'app.py'))
    app_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app_module)
    try:
        with TestClient(app_module.app) as client:
            # the e-mailed codes in this test's own folder (see test_cserver_gate_mfa.py)
            own = tmp_path / 'cserver-config'
            own.mkdir()
            app_module.cfg_path = str(own)
            app_module.cfg.clear()
            app_module.cfg.update({'password_sha256': hashlib.sha256(PASSWORD.encode('utf-8')).hexdigest(),
                                   'login_email': 'me@example.com', 'login_mfa': 'yes', 'password_allow_local': 'no',
                                   'login_smtp_host': '127.0.0.1', 'login_smtp_port': mailbox.port, 'login_smtp_starttls': 'no',
                                   'login_smtp_user': USER, 'login_smtp_timeout': 20})
            app_module._login_failures.clear()
            yield app_module, Pages(client), mailbox, home
    finally:
        mailbox.close()
        app_module.cm.shutdown()


def nowhere(value, pages, capfd, home, but=()):
    """The password is in no page, no printed line, not in the environment, and in no file of the home but the
    ones named (a plain password file of a test)."""
    assert not [t for t in pages.texts if value in t]
    out, err = capfd.readouterr()
    assert value not in out and value not in err
    assert not [k for k, v in os.environ.items() if value in v]
    for folder, _, names in os.walk(os.path.dirname(home.path)):
        for name in names:
            path = os.path.join(folder, name)
            if path not in but:
                with open(path, 'rb') as f:
                    assert value.encode('utf-8') not in f.read(), path


def no_prompt(monkeypatch):
    """A console is there and nobody may be asked at it: every way cMeta asks ends the test."""
    asked = []

    def trap(*args, **kwargs):
        asked.append(args)
        raise AssertionError('a question was asked: %s' % (args,))
    monkeypatch.setattr(cmeta.utils.sys, 'console_input', lambda: True)
    monkeypatch.setattr(cmeta.utils.sys, 'read_hidden', trap)
    monkeypatch.setattr('builtins.input', trap)
    monkeypatch.setattr('getpass.getpass', trap)
    return asked


def test_the_sealed_password_reaches_the_smtp_server(server, capfd, monkeypatch):
    app, pages, mailbox, home = server
    asked = no_prompt(monkeypatch)
    app.cfg['login_smtp_password_file'] = home.sealed('mailbox.fpk', ['vm1-key', 'site-admins'])
    listed = sorted(os.listdir(home.files))

    pages.sign_in(mailbox)
    assert mailbox.auth == [(USER, VALUE)] and asked == []                   # the stand-in was given the sealed value
    assert sorted(os.listdir(home.files)) == listed                          # and no file was made beside the sealed one
    nowhere(VALUE, pages, capfd, home)


def test_a_renewed_sealed_file_is_used_by_the_next_code_without_a_restart(server, capfd):
    app, pages, mailbox, home = server
    app.cfg['login_smtp_password_file'] = home.sealed('mailbox.fpk', ['vm1-key', 'site-admins'])
    pages.sign_in(mailbox)

    # the value renewed and sealed again into the same file, the server left running: the next code uses it
    home.sealed('mailbox.fpk', ['vm1-key', 'site-admins'], RENEWED)
    pages.client.cookies.clear()
    pages.sign_in(mailbox)
    assert mailbox.auth == [(USER, VALUE), (USER, RENEWED)]
    nowhere(VALUE, pages, capfd, home)
    nowhere(RENEWED, pages, capfd, home)


def test_the_plain_file_as_before(server, capfd):
    """A plain file is read at each mail as it always was - also one whose name ends like a sealed file's; and a
    sealed file is known by what it starts with, not by its name."""
    app, pages, mailbox, home = server
    plain = home.file('password', (VALUE + '\n').encode('utf-8'))
    app.cfg['login_smtp_password_file'] = plain
    pages.sign_in(mailbox)

    with open(plain, 'w', encoding='utf-8', newline='\n') as f:             # renewed: the next code, no restart
        f.write('  ' + RENEWED + '\r\n')
    pages.client.cookies.clear()
    pages.sign_in(mailbox)

    named_as_sealed = home.file('plain-all-the-same.fpk', (VALUE + '\n').encode('utf-8'))
    app.cfg['login_smtp_password_file'] = named_as_sealed
    pages.client.cookies.clear()
    pages.sign_in(mailbox)

    app.cfg['login_smtp_password_file'] = home.sealed('password-without-an-extension', ['vm1-key'], RENEWED)
    pages.client.cookies.clear()
    pages.sign_in(mailbox)

    assert mailbox.auth == [(USER, VALUE), (USER, RENEWED), (USER, VALUE), (USER, RENEWED)]
    nowhere(VALUE, pages, capfd, home, but=(plain, named_as_sealed))

    # the password of the config itself still comes first: the file is not read at all
    app.cfg['login_smtp_password'] = 'the one of the config'
    app.cfg['login_smtp_password_file'] = home.file('no-such-file')
    pages.client.cookies.clear()
    pages.sign_in(mailbox)
    assert mailbox.auth[-1] == (USER, 'the one of the config')


def test_a_file_sealed_for_keys_that_are_not_here_is_said_on_the_page(server, capfd, tmp_path):
    app, pages, mailbox, home = server
    (tmp_path / 'elsewhere').mkdir()
    other = Home(tmp_path / 'elsewhere')
    vm2 = other.key('person', 'vm2-key', '--no_passphrase')
    path = home.file('mailbox.fpk', open(other.sealed('mailbox.fpk', ['vm2-key']), 'rb').read())
    app.cfg['login_smtp_password_file'] = path

    r = pages.post(password=PASSWORD)
    said = pages.said(r)
    assert ('The code could not be sent: login_smtp_password_file %s is sealed for keys and this server does not open it by itself: '
            'no key of this machine opens this file by itself.' % path) in said, said
    assert 'It is sealed for: %s (person, public fingerprint %s).' % (vm2['name'], vm2['public_fingerprint']) in said, said
    assert 'kept here without a passphrase: ' + home.vm1['name'] in said and '"cx protection.key status"' in said, said
    assert 'name="send"' in r.text and mailbox.talks == 0 and mailbox.mails == []        # nothing was sent, no code is kept

    # sealed again for this machine's key too: the retry right after it is not told to wait a minute
    app.cfg['login_smtp_password_file'] = home.sealed('mailbox.fpk', ['vm1-key', 'site-admins'])
    r = pages.post(send='0')
    assert 'A code was sent to m***@example.com' in r.text and mailbox.auth == [(USER, VALUE)], pages.said(r)
    nowhere(VALUE, pages, capfd, home)


def test_a_key_with_a_passphrase_is_refused_without_asking(server, capfd, monkeypatch):
    """The file names keys that are here - Ana's, with a passphrase, and her team's: the server asks nothing, with a
    console too, and takes no passphrase from its environment."""
    app, pages, mailbox, home = server
    asked = no_prompt(monkeypatch)
    monkeypatch.setenv('CMETA_PROTECTION_PASSPHRASE', PHRASE)
    monkeypatch.setenv('CMETA_PROTECTION_IDENTITY', 'ana-key')
    app.cfg['login_smtp_password_file'] = home.sealed('mailbox.fpk', ['ana-key', 'site-admins'])

    r = pages.post(password=PASSWORD)
    said = pages.said(r)
    assert 'The code could not be sent: login_smtp_password_file ' in said and 'does not open it by itself' in said, said
    assert '%s (person, public fingerprint %s)' % (home.ana['name'], home.ana['public_fingerprint']) in said, said
    assert '%s (team, public fingerprint %s)' % (home.admins['name'], home.admins['public_fingerprint']) in said, said
    assert home.ana['name'] + ' is here, with a passphrase' in said and 'nothing is asked here' in said, said
    assert asked == [] and mailbox.talks == 0 and PHRASE not in ''.join(pages.texts)
    nowhere(VALUE, pages, capfd, home)

    # the machine's own key moved away (its private half is not here any more): said the same way
    app.cfg['login_smtp_password_file'] = home.sealed('mailbox.fpk', ['vm1-key', 'site-admins'])
    os.replace(os.path.join(home.vm1['path'], 'private.open'), home.file('moved-away.open'))
    said = pages.said(pages.post(send='0'))
    assert 'no key of this machine opens this file by itself' in said and home.vm1['name'] + ' (person, public fingerprint' in said, said
    assert 'no person\'s key is kept here without a passphrase' in said and asked == [] and mailbox.talks == 0, said

    # and put back: the next code is sent, without a restart
    os.replace(home.file('moved-away.open'), os.path.join(home.vm1['path'], 'private.open'))
    assert 'A code was sent' in pages.post(send='0').text and mailbox.auth == [(USER, VALUE)] and asked == []
    nowhere(VALUE, pages, capfd, home)


def test_a_damaged_sealed_file_is_said_and_nothing_is_sent(server, capfd):
    app, pages, mailbox, home = server
    path = home.sealed('mailbox.fpk', ['vm1-key', 'site-admins'])
    app.cfg['login_smtp_password_file'] = path
    whole = open(path, 'rb').read()

    changed = bytearray(whole)
    changed[-20] ^= 1
    form = {'password': PASSWORD}                                            # the password once, then "Send again"
    for blob, why in ((bytes(changed), 'a wrong key, or the file was changed'),
                      (whole[:-30], 'a wrong key, or the file was changed'),
                      (whole[:200], 'the description of the readers cannot be read: the file is cut or changed'),
                      (whole[:8], 'not a file sealed for readers')):
        home.file('mailbox.fpk', blob)
        said, form = pages.said(pages.post(**form)), {'send': '0'}
        assert ('The code could not be sent: login_smtp_password_file %s is sealed for keys and this server does not open it by '
                'itself: not opened: ' % path) in said and why in said, said
        assert mailbox.talks == 0

    # what opens and is not text is said without a byte of it
    home.sealed('mailbox.fpk', ['vm1-key'], b'\xff\xfe\x00not text\x9c')
    said = pages.said(pages.post(send='0'))
    assert 'opens, but what it holds is not text (UTF-8)' in said and '0xff' not in said and 'codec' not in said, said

    home.file('mailbox.fpk', whole)                                          # whole again: the next code is sent
    assert 'A code was sent' in pages.post(send='0').text and mailbox.auth == [(USER, VALUE)]
    nowhere(VALUE, pages, capfd, home)


def test_the_server_knows_a_sealed_file_by_the_engines_own_first_bytes(server):
    """The app keeps the first bytes of a file sealed for keys as a constant of its own: it is the engine's."""
    app, pages, mailbox, home = server
    path = os.path.join(os.path.dirname(os.path.abspath(cmeta.__file__)), 'internal-repo', 'category', 'protection', 'api', 'v1.py')
    spec = importlib.util.spec_from_file_location('protection_api_under_test_cserver', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert app.SEALED_FOR_KEYS == module.LOCK_MAGIC
    assert open(home.sealed('mailbox.fpk', ['vm1-key']), 'rb').read(len(app.SEALED_FOR_KEYS)) == app.SEALED_FOR_KEYS
