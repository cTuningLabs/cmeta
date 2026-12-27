"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Tests of a file sealed FOR keys opened into memory, and by itself (2026-12-15): `cx protection open <sealed file>`
says whether the file opens here and makes no file; code of the same process hands over a dictionary (into) and
finds the content there. With --unattended the file opens with a person's key of this cMeta home whose private half
is kept without a passphrase (a machine's own key) and that the file names - nothing is asked, at a console too,
and no passphrase is taken from a file or a variable; a file that names no such key is refused with the keys it is
sealed for. Without it the file opens for the person I am, as `decode` opens it. `cx protection.key status` says
how a private half is kept as a field (private_sealed), beside its words.

Through the command line as a person types it and through cm.access as a server or a task calls it. Throwaway keys
and made-up names only. Every test works in a cMeta home of its own under pytest's temporary folder: the home in
use is never read or written.

    python -m pytest test_protection_open.py -q -p no:cacheprovider
"""

import base64
import json
import os
import re
import shutil
import struct
import subprocess
import sys

import pytest

import cmeta
from cmeta import CMeta

KEYS = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
MAGIC = b'CMLOCK1\n'
VALUE = b'a made-up value of this test: 7c1e-0d5a\n'
PHRASE = 'a made-up phrase for ana'
CLEAN = ('CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_PROTECTION_KEY',
         'CMETA_PROTECTION_IDENTITY', 'CMETA_PROTECTION_PASSPHRASE', 'CMETA_PROTECT_PROVIDER')


class Home:
    """A cMeta home of its own: commands as a person types them (cx) and calls of the same process (call)."""

    def __init__(self, path):
        self.path = str(path)
        self.files = os.path.join(self.path, 'files')
        os.makedirs(self.files)
        self.cm = CMeta(home = self.path)

    def cx(self, *args, env = None):
        e = {k: v for k, v in os.environ.items() if k not in CLEAN}
        e['CMETA_HOME'] = self.path
        e.update(env or {})
        # the input is closed: a command that waited for a passphrase would end the test by its timeout
        p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                           stderr = subprocess.STDOUT, env = e, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace')

    def call(self, category, command, arg1 = None, **params):
        request = dict(dict({'con': False}, **params), category = category, command = command)
        if arg1 is not None:
            request['arg1'] = arg1
        return self.cm.access(request)

    def opened(self, sealed, **params):
        """(the answer of `open`, the dictionary it was handed)."""
        got = {}
        return self.call(PROTECTION, 'open', sealed, into = got, **params), got

    def text(self, name, line):
        p = os.path.join(self.files, name)
        with open(p, 'w', encoding = 'utf-8', newline = '\n') as f:
            f.write(line + '\n')
        return p

    def file(self, name, data = None):
        p = os.path.join(self.files, name)
        if data is not None:
            with open(p, 'wb') as f:
                f.write(data)
        return p

    def row(self, key):
        r = self.call(KEYS, 'status', key)
        assert r['return'] == 0, r
        return r['keys'][0]

    def sealed_for(self, name, *keys, data = VALUE):
        """`data` sealed for these keys into files/<name>; the plain file does not stay."""
        plain, sealed = self.file(name + '.plain', data), self.file(name)
        r = self.call(PROTECTION, 'encode', plain, arg2 = sealed, force = True, **{'for': list(keys)})
        assert r['return'] == 0, r
        os.remove(plain)
        return sealed


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def described(blob):
    """(the description a file sealed for readers starts with, where its sealed content begins)."""
    assert blob[:8] == MAGIC
    n = struct.unpack('>I', blob[8:12])[0]
    return json.loads(blob[12:12 + n].decode('utf-8')), 12 + n


def with_description(blob, d):
    raw = json.dumps(d).encode('utf-8')
    return MAGIC + struct.pack('>I', len(raw)) + raw + blob[described(blob)[1]:]


def no_prompt(monkeypatch):
    """A console is there and nobody may be asked at it: every way cMeta asks ends the test. Returns the list of
    what was asked (it stays empty)."""
    asked = []

    def trap(*args, **kwargs):
        asked.append(args)
        raise AssertionError('a question was asked: %s' % (args,))
    monkeypatch.setattr(cmeta.utils.sys, 'console_input', lambda: True)
    monkeypatch.setattr(cmeta.utils.sys, 'read_hidden', trap)
    monkeypatch.setattr('builtins.input', trap)
    monkeypatch.setattr('getpass.getpass', trap)
    return asked


@pytest.fixture()
def home(tmp_path, monkeypatch):
    for var in CLEAN + ('CMETA_HOME',):
        monkeypatch.delenv(var, raising = False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    (tmp_path / 'home').mkdir()

    h = Home(tmp_path / 'home')
    rc, out = h.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    return h


@pytest.fixture()
def machine(home):
    """A machine's own key (no passphrase), Ana (a passphrase) who holds the administrators' team key, and a person
    known here by the public half alone."""
    home.phrase = home.text('ana.phrase', PHRASE)
    for words in (['person', 'vm1-key', '--who=a made-up machine', '--no_passphrase'],
                  ['person', 'ana-key', '--who=Ana (made up)', '--passphrase_file=' + home.phrase],
                  ['team', 'site-admins', '--holders+=ana-key', '--team=made-up administrators'],
                  ['person', 'far-key', '--who=someone elsewhere', '--public=' + base64.b64encode(os.urandom(32)).decode()]):
        rc, out = home.cx('protection.key', *words)
        assert rc == 0, out
    home.vm1, home.ana, home.admins = home.row('vm1-key')['name'], home.row('ana-key')['name'], home.row('site-admins')['name']
    return home


############################################################ how a private half is kept, as a field
def test_status_says_how_a_private_half_is_kept_as_a_field(machine):
    rows = {k['name'].rsplit(',', 1)[0]: k for k in machine.call(KEYS, 'status')['keys']}
    assert rows['vm1-key']['private_sealed'] == 'none' and rows['vm1-key']['private'] == 'a plain file (no passphrase)'
    assert rows['ana-key']['private_sealed'] == 'passphrase' and rows['ana-key']['private'] == 'sealed by a passphrase'
    assert rows['far-key']['private_sealed'] is None and rows['far-key']['private'].startswith('not on this machine')
    assert 'private_sealed' not in rows['site-admins']                       # a team's key has no private half of its own

    # a private half that is named and not there is not "kept without a passphrase"
    os.remove(os.path.join(rows['vm1-key']['path'], 'private.open'))
    row = machine.row('vm1-key')
    assert row['private_sealed'] is None and row['private'].startswith('named by the description'), row

    # the listing a person reads is the one of before: the field adds no line
    rc, out = machine.cx('protection.key', 'status')
    assert rc == 0 and 'private_sealed' not in out and 'private half: sealed by a passphrase' in out, out


############################################################ by itself: the machine's own key
def test_a_file_opens_by_itself_with_the_machines_own_key(machine, monkeypatch):
    sealed = machine.sealed_for('mailbox.fpk', 'vm1-key', 'site-admins')
    before = sorted(os.listdir(machine.files))
    asked = no_prompt(monkeypatch)

    r, got = machine.opened(sealed, unattended = True)
    assert r['return'] == 0 and r['opens'] is True and r['unattended'] is True and r['with'] == machine.vm1, r
    assert got == {'content': VALUE} and r['plain_bytes'] == len(VALUE) and r['file'] == sealed
    assert [(h['key'], h['kind']) for h in r['for']] == [(machine.vm1, 'person'), (machine.admins, 'team')]
    assert r['for'][0]['public_fingerprint'] == machine.row('vm1-key')['public_fingerprint']
    assert VALUE.strip().decode() not in repr(r) and asked == []             # nothing of the content is in the answer

    # who I am plays no part, and neither does a passphrase in the environment
    monkeypatch.setenv('CMETA_PROTECTION_IDENTITY', 'ana-key')
    r, got = machine.opened(sealed, unattended = True)
    assert r['return'] == 0 and r['with'] == machine.vm1 and got['content'] == VALUE and asked == []

    # without a dictionary nothing is kept: the answer alone
    r = machine.call(PROTECTION, 'open', sealed, unattended = True)
    assert r['return'] == 0 and r['plain_bytes'] == len(VALUE) and VALUE.strip().decode() not in repr(r)
    assert sorted(os.listdir(machine.files)) == before                       # and no file was made


def test_the_command_says_that_it_opens_and_shows_nothing(machine):
    sealed = machine.sealed_for('mailbox.fpk', 'vm1-key', 'site-admins')
    before = sorted(os.listdir(machine.files))
    private = read(os.path.join(machine.row('vm1-key')['path'], 'private.open')).strip().decode()

    printed = ''
    for words in ([], ['-j'], ['--json_file=' + machine.file('answer.json')]):
        rc, out = machine.cx('protection', 'open', sealed, '--unattended', *words)
        assert rc == 0 and 'opens here by itself with ' + machine.vm1 in out and '(%d bytes of content' % len(VALUE) in out, out
        printed += out
    printed += read(machine.file('answer.json')).decode('utf-8')
    os.remove(machine.file('answer.json'))
    assert VALUE.strip().decode() not in printed and private not in printed and 'Traceback' not in printed
    assert sorted(os.listdir(machine.files)) == before

    # a key renamed since is the same key: it is found by its UID
    assert machine.cx('protection.key', 'mv', 'vm1-key', 'laptop-key')[0] == 0
    rc, out = machine.cx('protection', 'open', sealed, '--unattended')
    assert rc == 0 and 'opens here by itself with laptop-key,' in out, out


def test_two_keys_of_the_machine_and_one_that_does_not_open(machine):
    assert machine.cx('protection.key', 'person', 'vm0-key', '--no_passphrase')[0] == 0
    sealed = machine.sealed_for('mailbox.fpk', 'vm1-key', 'vm0-key')
    r, got = machine.opened(sealed, unattended = True)
    assert r['return'] == 0 and r['with'] == machine.row('vm0-key')['name'] and got['content'] == VALUE      # by their names

    # the private half of the first one is not its other half any more: the second key opens the file
    half = os.path.join(machine.row('vm0-key')['path'], 'private.open')
    with open(half, 'w', encoding = 'utf-8', newline = '\n') as f:
        f.write(base64.b64encode(os.urandom(32)).decode() + '\n')
    r, got = machine.opened(sealed, unattended = True)
    assert r['return'] == 0 and r['with'] == machine.vm1 and got['content'] == VALUE, r

    # neither: said for each, and nothing is handed over
    shutil.copyfile(half, os.path.join(machine.row('vm1-key')['path'], 'private.open'))
    r, got = machine.opened(sealed, unattended = True)
    assert r['return'] > 0 and got == {} and r['opens'] is False and not r.get('no_key_here'), r
    assert 'vm0-key,' in r['error'] and 'vm1-key,' in r['error'] and 'is not the other half' in r['error'], r


############################################################ refused: nothing is asked, never
def test_a_key_with_a_passphrase_is_refused_without_asking(machine, monkeypatch):
    """The file names Ana's key, which is here WITH a passphrase, and the team she holds: unattended opening asks
    nothing - with a console too - and takes no passphrase from the environment."""
    sealed = machine.sealed_for('mailbox.fpk', 'ana-key', 'site-admins')
    asked = no_prompt(monkeypatch)
    monkeypatch.setenv('CMETA_PROTECTION_PASSPHRASE', PHRASE)
    monkeypatch.setenv('CMETA_PROTECTION_IDENTITY', 'ana-key')

    for con in (False, True):
        r, got = machine.opened(sealed, unattended = True, con = con)
        assert r['return'] > 0 and r['no_key_here'] is True and r['opens'] is False and got == {} and asked == [], r
        e = r['error']
        assert 'no key of this machine opens this file by itself' in e and 'nothing is asked here' in e, e
        assert '%s (person, public fingerprint %s)' % (machine.ana, machine.row('ana-key')['public_fingerprint']) in e, e
        assert '%s (team, public fingerprint %s)' % (machine.admins, machine.row('site-admins')['public_fingerprint']) in e, e
        assert 'kept here without a passphrase: ' + machine.vm1 in e and machine.ana + ' is here, with a passphrase' in e, e
        assert '"cx protection.key status"' in e and '--no_passphrase' in e and PHRASE not in e, e
        assert [h['key'] for h in r['for']] == [machine.ana, machine.admins]

    # the trap is a live one: the same file opened for the person I am, with a question allowed, asks
    typed = []
    monkeypatch.delenv('CMETA_PROTECTION_PASSPHRASE')
    monkeypatch.setattr(cmeta.utils.sys, 'read_hidden', lambda prompt, *a, **k: typed.append(prompt) or PHRASE)
    r, got = machine.opened(sealed, ask = True)
    assert r['return'] == 0 and got['content'] == VALUE and r['with'] == machine.ana and r['unattended'] is False, r
    assert len(typed) == 1 and 'Passphrase of ana-key,' in typed[0]


def test_the_command_with_its_input_closed_ends_at_once(machine):
    sealed = machine.sealed_for('mailbox.fpk', 'ana-key', 'site-admins')
    for env in ({}, {'CMETA_PROTECTION_PASSPHRASE': PHRASE, 'CMETA_PROTECTION_IDENTITY': 'ana-key'}):
        rc, out = machine.cx('protection', 'open', sealed, '--unattended', env = env)        # (a wait would be the timeout)
        assert rc != 0 and 'no key of this machine opens this file by itself' in out and 'Traceback' not in out, out
        assert PHRASE not in out and VALUE.strip().decode() not in out

    # without --unattended, with the input closed: the passphrase is needed, and said so
    rc, out = machine.cx('protection', 'open', sealed, '--identity=ana-key')
    assert rc != 0 and 'the passphrase of ana-key,' in out and 'is needed' in out, out


def test_a_file_sealed_for_keys_that_are_not_here(machine, tmp_path):
    (tmp_path / 'elsewhere').mkdir()
    other = Home(tmp_path / 'elsewhere')
    assert other.cx('protection.key', 'person', 'vm2-key', '--no_passphrase')[0] == 0
    vm2 = other.row('vm2-key')
    there = other.sealed_for('mailbox.fpk', 'vm2-key')
    r, got = other.opened(there, unattended = True)
    assert r['return'] == 0 and got['content'] == VALUE                      # where its key is, it opens by itself

    sealed = machine.file('mailbox.fpk', read(there))
    r, got = machine.opened(sealed, unattended = True)
    assert r['return'] > 0 and r['no_key_here'] is True and got == {}, r
    assert '%s (person, public fingerprint %s)' % (vm2['name'], vm2['public_fingerprint']) in r['error'], r
    assert 'kept here without a passphrase: ' + machine.vm1 in r['error'] and 'with a passphrase' not in r['error'], r

    # for the person I am it is said the way `decode` says it
    r, got = machine.opened(sealed, identity = 'ana-key', passphrase_file = machine.phrase)
    assert r['return'] > 0 and 'this file is not sealed for ana-key,' in r['error'] and got == {} and r['opens'] is False, r

    # a key known here by its public half alone opens nothing; nor does a home without any key
    r, got = machine.opened(machine.sealed_for('far.fpk', 'far-key', 'site-admins'), unattended = True)
    assert r['return'] > 0 and r['no_key_here'] is True and got == {} and 'far-key,' in r['error'], r
    (tmp_path / 'bare').mkdir()
    bare = Home(tmp_path / 'bare')
    r, got = bare.opened(bare.file('mailbox.fpk', read(there)), unattended = True)
    assert r['return'] > 0 and r['no_key_here'] is True and got == {}, r
    assert 'no person\'s key is kept here without a passphrase' in r['error'], r

    # the same key recorded there under another name and UID: found by the fingerprint of its public half
    private = read(os.path.join(vm2['path'], 'private.open'))
    assert bare.cx('protection.key', 'person', 'the-same-key-under-another-name', '--no_passphrase')[0] == 0
    path = bare.row('the-same-key-under-another-name')['path']
    with open(os.path.join(path, '_desc.yaml'), encoding = 'utf-8') as f:
        text = f.read()
    mine = bare.row('the-same-key-under-another-name')
    # (the fingerprint as the engine writes it, in quotes: twelve characters that are digits alone read as a number
    # without them - the story of test_protection_fingerprint_as_text.py)
    text = text.replace(mine['public'], vm2['public'])
    assert len(re.findall(r'(?m)^public_fingerprint: .*$', text)) == 1, text
    text = re.sub(r'(?m)^public_fingerprint: .*$', lambda m: "public_fingerprint: '%s'" % vm2['public_fingerprint'], text)
    with open(os.path.join(path, '_desc.yaml'), 'w', encoding = 'utf-8', newline = '\n') as f:
        f.write(text)
    with open(os.path.join(path, 'private.open'), 'wb') as f:
        f.write(private)
    r, got = bare.opened(bare.file('mailbox.fpk'), unattended = True)
    assert r['return'] == 0 and got['content'] == VALUE and r['with'].startswith('the-same-key-under-another-name,'), r


############################################################ for the person I am: a passphrase, a team's key
def test_the_person_i_am_opens_it_into_memory(machine, monkeypatch):
    sealed = machine.sealed_for('mailbox.fpk', 'vm1-key', 'site-admins')
    before = sorted(n for n in os.listdir(machine.files))

    # through the team's key Ana holds a copy of, with her passphrase from its file
    r, got = machine.opened(sealed, identity = 'ana-key', passphrase_file = machine.phrase)
    assert r['return'] == 0 and got == {'content': VALUE} and r['unattended'] is False, r
    assert r['with'] == '%s, opened by %s' % (machine.admins, machine.ana)

    # who I am said by the machine, the passphrase by its variable
    monkeypatch.setenv('CMETA_PROTECTION_IDENTITY', 'ana-key')
    monkeypatch.setenv('CMETA_PROTECTION_PASSPHRASE', PHRASE)
    r, got = machine.opened(sealed)
    assert r['return'] == 0 and got['content'] == VALUE, r

    # a wrong passphrase, and none where nobody can be asked: refused, nothing handed over
    monkeypatch.setenv('CMETA_PROTECTION_PASSPHRASE', 'not the phrase of ana')
    r, got = machine.opened(sealed)
    assert r['return'] > 0 and 'does not open' in r['error'] and got == {} and r['opens'] is False, r
    monkeypatch.delenv('CMETA_PROTECTION_PASSPHRASE')
    r, got = machine.opened(sealed)
    assert r['return'] > 0 and 'the passphrase of ana-key,' in r['error'] and got == {}, r

    # the machine's own key as who I am: its own copy, no passphrase
    r, got = machine.opened(sealed, identity = 'vm1-key')
    assert r['return'] == 0 and r['with'] == machine.vm1 and got['content'] == VALUE, r

    rc, out = machine.cx('protection', 'open', sealed, '--identity=ana-key', '--passphrase_file=' + machine.phrase)
    assert rc == 0 and 'opens here with %s, opened by %s' % (machine.admins, machine.ana) in out and 'by itself' not in out, out
    assert VALUE.strip().decode() not in out and PHRASE not in out
    assert sorted(os.listdir(machine.files)) == before


############################################################ a damaged file, and what `open` is not for
def test_a_damaged_file_is_refused_and_nothing_is_handed_over(machine):
    sealed = machine.sealed_for('mailbox.fpk', 'vm1-key', 'site-admins')
    whole = read(sealed)
    d, start = described(whole)
    other, _ = described(read(machine.sealed_for('another.fpk', 'vm1-key', data = b'another made-up value\n')))

    def refused(name, blob, *said):
        r, got = machine.opened(machine.file(name, blob), unattended = True)
        assert r['return'] > 0 and got == {} and r.get('opens') is False and not r.get('no_key_here'), (name, r)
        assert any(text in r['error'] for text in said), (name, r['error'])
        assert VALUE.strip().decode() not in r['error']
        rc, out = machine.cx('protection', 'open', machine.file(name), '--unattended')
        assert rc != 0 and 'Traceback' not in out and VALUE.strip().decode() not in out, out

    flipped = bytearray(whole)
    flipped[start + 80] ^= 1
    refused('changed.fpk', bytes(flipped), 'a wrong key, or the file was changed')
    refused('cut.fpk', whole[:-5], 'a wrong key, or the file was changed', 'the file is cut short')
    refused('longer.fpk', whole + b'x', 'a wrong key, or the file was changed', 'there are bytes after the end of the sealed file')
    refused('no-content.fpk', whole[:start], 'not a file in the header form')
    refused('cut-description.fpk', whole[:start - 3], 'the description of the readers cannot be read')
    refused('magic-alone.fpk', MAGIC, 'not a file sealed for readers')

    # the copy of another file's key put in the machine's place: it opens, and is not the key of this file
    swapped = dict(d, holders = [dict(d['holders'][0], box = other['holders'][0]['box']), d['holders'][1]])
    refused('swapped.fpk', with_description(whole, swapped), 'does not hold the key of this file')
    damaged = dict(d, holders = [dict(d['holders'][0], box = 'not base64 !'), d['holders'][1]])
    refused('copy.fpk', with_description(whole, damaged), 'cannot be read: the file was changed')

    r, got = machine.opened(sealed, unattended = True)                      # the file itself is whole
    assert r['return'] == 0 and got['content'] == VALUE


def test_what_open_is_not_for(machine):
    sealed = machine.sealed_for('mailbox.fpk', 'vm1-key')

    r = machine.call(PROTECTION, 'open')
    assert r['return'] > 0 and 'which file?' in r['error']
    r, got = machine.opened(machine.file('no-such-file.fpk'), unattended = True)
    assert r['return'] > 0 and 'no such file' in r['error'] and got == {}

    # a plain file, and a file sealed with a key given directly: said, with the command that opens the second
    key = machine.file('own.key')
    assert machine.cx('protection', 'newkey', '--out=' + key)[0] == 0
    plain = machine.file('plain.txt', VALUE)
    assert machine.cx('protection', 'encode', plain, machine.file('with-a-key.fpk'), '--key_file=' + key)[0] == 0
    for name in ('plain.txt', 'with-a-key.fpk'):
        r, got = machine.opened(machine.file(name), unattended = True)
        assert r['return'] > 0 and r['sealed_for_keys'] is False and r['opens'] is False and got == {}, r
        assert 'is not a file sealed for keys' in r['error'] and 'cx protection decode' in r['error'], r

    # by itself is by itself: nothing says who I am with it, no passphrase is given
    for words in ({'identity': 'ana-key'}, {'passphrase_file': machine.phrase}, {'passphrase_env': 'SOME_VARIABLE'}, {'ask': True},
                  {'repeat': 2}):
        r, got = machine.opened(sealed, unattended = True, **words)
        assert r['return'] > 0 and '--unattended opens the file by itself' in r['error'] and got == {}, (words, r)
    rc, out = machine.cx('protection', 'open', sealed, '--unattended', '--identity=vm1-key')
    assert rc != 0 and '--unattended opens the file by itself' in out, out

    # a word this command does not take is refused by the engine: nothing is done with it
    rc, out = machine.cx('protection', 'open', sealed, '--unattended', '--key_file=' + key)
    assert rc != 0 and 'key_file' in out, out

    # what is read into memory has a limit; `decode` is the command for a large file
    module = [v['python_module'] for v in machine.cm.module_cache.values()
              if isinstance(v, dict) and hasattr(v.get('python_module'), 'INTO_LIMIT')]
    assert len(module) == 1 and module[0].INTO_LIMIT >= 1000000
    limit, module[0].INTO_LIMIT = module[0].INTO_LIMIT, os.path.getsize(sealed) - 1
    try:
        r, got = machine.opened(sealed, unattended = True)
    finally:
        module[0].INTO_LIMIT = limit
    assert r['return'] > 0 and 'reads a sealed file into memory' in r['error'] and 'cx protection decode' in r['error'] and got == {}, r
    r, got = machine.opened(sealed, unattended = True)
    assert r['return'] == 0 and got['content'] == VALUE


def test_without_libsodium_open_says_what_gives_one(machine):
    sealed = machine.sealed_for('mailbox.fpk', 'vm1-key')
    fake = machine.text('not-a-library.bin', 'this is not a library')
    rc, out = machine.cx('protection', 'open', sealed, '--unattended', env = {'CMETA_PROTECT_PROVIDER': 'ctypes', 'CMETA_LIBSODIUM': fake})
    assert rc != 0 and 'libsodium' in out and 'Traceback' not in out, out


def test_decode_is_what_it_was(machine):
    """`open` came beside `decode`: a file sealed for the machine and the team still opens into a file for the
    person I am, with the words of before, and `decode` takes none of the new ones."""
    sealed = machine.sealed_for('mailbox.fpk', 'vm1-key', 'site-admins')
    back = machine.file('back.txt')
    rc, out = machine.cx('protection', 'decode', sealed, back, '--identity=ana-key', '--passphrase_file=' + machine.phrase)
    assert rc == 0 and read(back) == VALUE and 'opened into' in out, out
    rc, out = machine.cx('protection', 'decode', sealed, machine.file('back2.txt'), '--unattended')
    assert rc != 0 and 'unattended' in out and not os.path.exists(machine.file('back2.txt')), out
