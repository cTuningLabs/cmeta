"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

cMeta core tests - the roots macOS trusts for cMeta's Python (utils.net.use_macos_trusted_roots at the engine's
start): the certificates of the system's keychains that Apple's verifier trusts, written whole into a file of the
cMeta home and given to Python as SSL_CERT_FILE - only on a Mac, only when the person said nothing about roots and
Python would read Apple's old copy, made again when a keychain changes. Apple's command is replaced by a stand-in,
so these run on every system; the last test reads the real keychains on a Mac.
"""

import os
import ssl
import subprocess
import sys
import types

import pytest

import cmeta.utils.net as net


def pem(body):
    """A PEM block around a made-up body (base64 letters only: nothing reads it as a certificate)."""
    return '-----BEGIN CERTIFICATE-----\n' + body + '\n-----END CERTIFICATE-----'


GOOD1, GOOD2, BAD = pem('R09PRDE' + 'A' * 60), pem('R09PRDI' + 'B' * 60), pem('QkFE' + 'C' * 60)


def stand_in(exported, trusted = ('R09PRD',), calls = None, export_code = 0, raises_on = None):
    """subprocess.run as Apple's security answers: find-certificate prints `exported`, verify-cert trusts a file
    whose content holds one of `trusted`."""
    def run(cmd, **kwargs):
        if calls is not None:
            calls.append(cmd)
        if cmd[1] == 'find-certificate':
            return subprocess.CompletedProcess(cmd, export_code, exported.encode('ascii'), b'no such keychain' if export_code else b'')
        with open(cmd[3], encoding = 'ascii') as f:
            content = f.read()
        if raises_on and raises_on in content:
            raise OSError('cannot run')
        return subprocess.CompletedProcess(cmd, 0 if any(t in content for t in trusted) else 2)
    return run


@pytest.fixture()
def keychains(tmp_path):
    """Two keychain files (their content is never read: only that they are there, and their dates)."""
    out = []
    for name in ('roots.keychain', 'system.keychain'):
        (tmp_path / name).write_bytes(b'kych')
        out.append(str(tmp_path / name))
    return out


############################################################
def test_the_certificates_of_a_pem_text():
    text = 'keychain: "/x"\n' + GOOD1 + '\n\n' + BAD + '\nattributes ...\n' + GOOD1.replace('\n', '\r\n') + '\n' + GOOD2
    assert net.pem_certificates(text) == [GOOD1, BAD, GOOD2]           # in order, each once, nothing around them
    assert net.pem_certificates('') == [] and net.pem_certificates(None) == []


def test_only_what_the_system_trusts_is_written(tmp_path, keychains):
    calls = []
    path = str(tmp_path / 'roots.pem')
    r = net.macos_trusted_roots(path, security = '/usr/bin/security', keychains = keychains,
                                run = stand_in('\n'.join([GOOD1, BAD, GOOD2, GOOD1]), calls = calls))

    assert r == {'return': 0, 'path': path, 'count': 2, 'exported': 3}
    assert calls[0] == ['/usr/bin/security', 'find-certificate', '-a', '-p'] + keychains
    assert all(c[1:3] == ['verify-cert', '-c'] and c[4:] == ['-l', '-L', '-R', 'offline'] for c in calls[1:])

    with open(path, encoding = 'ascii') as f:
        text = f.read()
    assert net.pem_certificates(text) == [GOOD1, GOOD2]
    assert text.startswith('# The roots macOS trusts, written by cMeta') and '(2 of 3)' in text
    assert [n for n in os.listdir(tmp_path) if '.tmp-' in n] == []     # written whole: no temporary file left


def test_a_keychain_that_is_not_there_is_not_asked_about(tmp_path, keychains):
    calls = []
    r = net.macos_trusted_roots(str(tmp_path / 'roots.pem'), keychains = [keychains[0], str(tmp_path / 'gone.keychain')],
                                run = stand_in(GOOD1, calls = calls))
    assert r['count'] == 1 and calls[0][4:] == [keychains[0]]


@pytest.mark.parametrize('case, said', [
    ('no keychain', 'none of the keychains of roots is there'),
    ('export fails', 'ended with 1: no such keychain'),
    ('nothing exported', 'gave no certificate'),
    ('none trusted', 'trusted none of the 1 certificates'),
])
def test_nothing_is_written_when_the_roots_are_not_read(tmp_path, keychains, case, said):
    path = tmp_path / 'roots.pem'
    path.write_text('the file of before')

    run = {'no keychain': stand_in(GOOD1), 'export fails': stand_in(GOOD1, export_code = 1),
           'nothing exported': stand_in('nothing'), 'none trusted': stand_in(BAD)}[case]
    r = net.macos_trusted_roots(str(path), keychains = [str(tmp_path / 'gone')] if case == 'no keychain' else keychains, run = run)

    assert r['return'] == 1 and said in r['error']
    assert path.read_text() == 'the file of before'                    # what was there stays


def test_a_certificate_the_verifier_cannot_be_asked_about_is_left_out(tmp_path, keychains):
    r = net.macos_trusted_roots(str(tmp_path / 'roots.pem'), keychains = keychains,
                                run = stand_in('\n'.join([GOOD1, GOOD2]), raises_on = 'R09PRDI'))
    assert r['count'] == 1 and r['exported'] == 2


def test_the_file_is_made_again_when_a_keychain_changes(tmp_path, keychains):
    path = str(tmp_path / 'roots.pem')
    assert not net.roots_file_fresh(path, keychains)

    with open(path, 'w') as f:
        f.write(GOOD1)
    os.utime(keychains[0], (1000000000, 1000000000))
    os.utime(keychains[1], (1000000000, 1000000000))
    os.utime(path, (2000000000, 2000000000))
    assert net.roots_file_fresh(path, keychains)
    assert net.roots_file_fresh(path, keychains + [str(tmp_path / 'gone')])   # a keychain that is not there: no change

    os.utime(keychains[1], (2000000100, 2000000100))                   # an administrator added a root; a macOS update
    assert not net.roots_file_fresh(path, keychains)


@pytest.mark.parametrize('environ, cafile, switch, wanted, said', [
    ({}, '/etc/ssl/cert.pem', None, True, ''),                                      # Apple's old copy
    ({}, None, None, True, ''),                                                     # no file at all (python.org's)
    ({}, '/etc/ssl/cert.pem', 'off', False, 'CMETA_SYSTEM_ROOTS=off'),              # the person's word
    ({}, '/etc/ssl/cert.pem', 'No', False, 'CMETA_SYSTEM_ROOTS=No'),
    ({}, '/etc/ssl/cert.pem', 'yes', True, ''),
    ({'SSL_CERT_FILE': '/mine.pem'}, '/mine.pem', None, False, 'SSL_CERT_FILE=/mine.pem (set before cMeta started)'),
    ({'SSL_CERT_DIR': '/my/certs'}, '/etc/ssl/cert.pem', None, False, 'SSL_CERT_DIR=/my/certs'),
    ({'SSL_CERT_FILE': ' '}, '/etc/ssl/cert.pem', None, True, ''),                   # empty: as if not set
    ({}, '/opt/homebrew/etc/openssl@3/cert.pem', None, False, "Python's own file of roots: /opt/homebrew/etc/openssl@3/cert.pem"),
])
def test_when_the_roots_of_macos_are_given(environ, cafile, switch, wanted, said):
    got = net.macos_roots_wanted(environ, cafile, switch)
    assert got[0] is wanted and said in got[1]


############################################################
@pytest.fixture()
def mac(monkeypatch, tmp_path):
    """A Mac whose Python has no file of its own (python.org's); macos_trusted_roots replaced: it counts its calls and writes a file."""
    monkeypatch.setattr(ssl, 'get_default_verify_paths', lambda: types.SimpleNamespace(openssl_cafile = '/no/such/cert.pem'))
    made = []

    def make(path, **kwargs):
        made.append(path)
        with open(path, 'w') as f:
            f.write(GOOD1)
        return {'return': 0, 'path': path, 'count': 1, 'exported': 1}

    monkeypatch.setattr(net, 'macos_trusted_roots', make)
    monkeypatch.setattr(net, 'MACOS_KEYCHAINS', [])                    # roots_file_fresh: no keychain changed since
    return made


def test_on_a_mac_the_file_is_made_once_and_given_to_python(mac, tmp_path):
    environ = {}
    r = net.use_macos_trusted_roots(tmp_path, environ = environ, platform = 'darwin')
    path = str(tmp_path / net.MACOS_ROOTS_FILE)

    assert r['used'] and r['made'] and r['path'] == path and environ == {'SSL_CERT_FILE': path}
    assert 'the roots macOS trusts' in r['text'] and mac == [path]

    # the next start: the file is there and no keychain changed - nothing made, the same file given
    environ = {}
    r = net.use_macos_trusted_roots(tmp_path, environ = environ, platform = 'darwin')
    assert r['used'] and not r['made'] and environ == {'SSL_CERT_FILE': path} and len(mac) == 1

    # a process started by cMeta, or a second engine of the same process: the variable is cMeta's, nothing to do
    r = net.use_macos_trusted_roots(tmp_path, environ = environ, platform = 'darwin')
    assert r['used'] and len(mac) == 1


@pytest.mark.parametrize('platform', ['linux', 'win32'])
def test_elsewhere_nothing_changes(mac, tmp_path, platform):
    environ = {}
    r = net.use_macos_trusted_roots(tmp_path, environ = environ, platform = platform)
    assert not r['used'] and environ == {} and mac == [] and os.listdir(tmp_path) == []
    assert r['text'] == "Python's own (the system's roots)"


def test_the_persons_word_wins(mac, tmp_path):
    environ = {'SSL_CERT_FILE': '/mine.pem'}
    r = net.use_macos_trusted_roots(tmp_path, environ = environ, platform = 'darwin')
    assert not r['used'] and environ == {'SSL_CERT_FILE': '/mine.pem'} and mac == []

    environ = {}
    r = net.use_macos_trusted_roots(tmp_path, switch = 'off', environ = environ, platform = 'darwin')
    assert not r['used'] and environ == {} and 'CMETA_SYSTEM_ROOTS=off' in r['text']


def test_apples_old_copy_is_replaced_a_pythons_own_file_is_kept(mac, monkeypatch, tmp_path):
    apple, brew = tmp_path / 'cert.pem', tmp_path / 'brew-cert.pem'
    apple.write_text(GOOD1)
    brew.write_text(GOOD2)
    monkeypatch.setattr(net, 'MACOS_STATIC_CAFILE', str(apple))

    # the file Python's OpenSSL was built to read - not the one SSL_CERT_FILE of the process points at
    monkeypatch.setattr(ssl, 'get_default_verify_paths', lambda: types.SimpleNamespace(openssl_cafile = str(apple), cafile = 'other'))
    environ = {}
    assert net.use_macos_trusted_roots(tmp_path, environ = environ, platform = 'darwin')['used'] and 'SSL_CERT_FILE' in environ

    monkeypatch.setattr(ssl, 'get_default_verify_paths', lambda: types.SimpleNamespace(openssl_cafile = str(brew)))
    environ = {}
    r = net.use_macos_trusted_roots(tmp_path, environ = environ, platform = 'darwin')
    assert not r['used'] and environ == {} and r['text'] == "Python's own file of roots: " + str(brew)


def test_roots_that_cannot_be_read_change_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(ssl, 'get_default_verify_paths', lambda: types.SimpleNamespace(openssl_cafile = '/no/such/cert.pem'))
    monkeypatch.setattr(net, 'macos_trusted_roots', lambda path, **k: {'return': 1, 'error': 'no keychain'})

    environ = {}
    r = net.use_macos_trusted_roots(tmp_path, environ = environ, platform = 'darwin')
    assert not r['used'] and environ == {} and 'were not read: no keychain' in r['text']

    # a file made before, older than a keychain now, and not made again: still better than Apple's old copy
    path = tmp_path / net.MACOS_ROOTS_FILE
    path.write_text(GOOD1)
    os.utime(path, (1000000000, 1000000000))
    keychain = tmp_path / 'k.keychain'
    keychain.write_bytes(b'k')
    monkeypatch.setattr(net, 'MACOS_KEYCHAINS', [str(keychain)])

    r = net.use_macos_trusted_roots(tmp_path, environ = environ, platform = 'darwin')
    assert r['used'] and environ == {'SSL_CERT_FILE': str(path)} and 'not made again: no keychain' in r['text']


############################################################
@pytest.mark.skipif(sys.platform != 'darwin', reason = 'the keychains of a Mac')
def test_the_real_keychains_of_this_mac(tmp_path):
    path = str(tmp_path / 'roots.pem')
    r = net.macos_trusted_roots(path)
    assert r['return'] == 0, r.get('error')
    assert 50 < r['count'] <= r['exported']

    # every certificate written is one Python's OpenSSL takes as a root
    context = ssl.create_default_context(cafile = path)
    assert context.cert_store_stats()['x509_ca'] == r['count']
