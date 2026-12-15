"""
Tests of the key to lock for (2026-12-14): protection_lock_for of the default config, which `cx protection.key
lock_for <key>` writes as alias,UID, shows and removes. `cx protection encode <file>` with no key named seals for
it - a person's or a team's key, apart from who I am - and without it for who I am, as before. --for, --key, a key
file, the variable, --key_typed, --place and --identity on the command come first. A key renamed since is found by
its UID; a key that is gone is said and nothing is sealed - never another key in its place. Through the command
line as a person types it and through cm.access as a page or a task calls it. Throwaway keys and made-up names
only. Every test works in a cMeta home of its own under pytest's temporary folder: the home in use is never read
or written.

    python -m pytest test_protection_lock_for.py -q -p no:cacheprovider
"""

import json
import os
import re
import struct
import subprocess
import sys

import pytest
import yaml

from cmeta import CMeta

KEYS = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
FOR_KEYS, WITH_A_KEY = b'CMLOCK1\n', b'PF2\0'
LOCK_FOR = 'the key protection_lock_for of the default config'
IDENTITY = 'the key protection_identity of the default config'
WARNING = re.compile(r'^cMeta warning: the key (\S+) is used by default \((the key to lock for|who I am) on this machine, said by ([^;)]+)'
                     r'(; its private half is not on this machine)?\): the file is sealed FOR it\. --for=<key> seals for another one, '
                     r'--key_typed takes a key typed at the console$')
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
        # the input is closed: a command that waited for a key or a passphrase would end the test by its timeout
        p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                           stderr = subprocess.STDOUT, env = e, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace')

    def ok(self, *args, env = None):
        rc, out = self.cx(*args, env = env)
        assert rc == 0, out
        return out

    def call(self, category, command, arg1 = None, arg2 = None, **params):
        request = dict(dict({'con': False}, **params), category = category, command = command)
        if arg1 is not None:
            request['arg1'] = arg1
        if arg2 is not None:
            request['arg2'] = arg2
        return self.cm.access(request)

    def text(self, name, line):
        p = os.path.join(self.files, name)
        with open(p, 'w', encoding = 'utf-8', newline = '\n') as f:
            f.write(line + '\n')
        return p

    def file(self, name):
        return os.path.join(self.files, name)

    def name(self, key):
        """alias,UID of a key of this home."""
        r = self.call(KEYS, 'status', key)
        assert r['return'] == 0, r
        return r['keys'][0]['name']

    def config(self):
        """The default config of this home as its file holds it."""
        r = self.call('config', 'read', 'default')
        assert r['return'] == 0, r
        return r.get('config_cmeta') or {}

    def made(self):
        return sorted(n for n in os.listdir(self.files) if n.endswith(('.fpk', '.out')) or '.tmp-' in n)


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def readers(path):
    """The keys a file sealed for keys names as its readers: [(alias, kind)]."""
    blob = read(path)
    assert blob[:8] == FOR_KEYS, blob[:8]
    n = struct.unpack('>I', blob[8:12])[0]
    d = json.loads(blob[12:12 + n].decode('utf-8'))
    return [(h['key'].rsplit(',', 1)[0], h.get('kind')) for h in d['holders']]


def warnings(out):
    return [x for x in out.splitlines() if x.startswith('cMeta warning: ')]


def said(out):
    """(the key, as what, said by) of the one warning of a file sealed for a default key."""
    lines = warnings(out)
    assert len(lines) == 1, out
    m = WARNING.match(lines[0])
    assert m, lines[0]
    return m.group(1), m.group(2), m.group(3)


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
def people(home):
    """Ana (a passphrase; who I am here), Ben and Eva (no passphrase), a team's key that Ana and Ben hold (the double
    key: its key is also in a vault's file), a person known here by the public half alone, a made-up file."""
    home.phrase = home.text('ana.phrase', 'a made-up phrase for ana')
    home.vault = home.file('double.vault')
    for words in (['person', 'ana-key', '--who=Ana (made up)', '--passphrase_file=' + home.phrase, '--default'],
                  ['person', 'ben-key', '--who=Ben (made up)', '--no_passphrase'],
                  ['person', 'eva-key', '--who=Eva (made up)', '--no_passphrase'],
                  ['team', 'double-key', '--holders+=ana-key', '--holders+=ben-key', '--team=A double key (made up)', '--out=' + home.vault]):
        home.ok('protection.key', *words)
    public = home.call(KEYS, 'status', 'eva-key')['keys'][0]['public']
    home.ok('protection.key', 'person', 'far-key', '--who=A person elsewhere (made up)', '--public=' + public)
    with open(home.vault, encoding = 'utf-8') as f:
        home.key = f.readline().strip()
    home.data = b'a made-up line\n' * 300 + os.urandom(70000)
    home.plain = home.file('notes.bin')
    with open(home.plain, 'wb') as f:
        f.write(home.data)
    home.sealed = home.plain + '.fpk'
    return home


############################################################ the command: set, show, remove
def test_lock_for_is_set_shown_and_removed_as_alias_uid_in_the_default_config(people):
    ana, double = people.name('ana-key'), people.name('double-key')

    # nothing said: the show says what a file is sealed for instead, and the status is the one of before
    out = people.ok('protection.key', 'lock_for')
    assert 'no key to lock for is said on this machine' in out and 'sealed for who I am (%s)' % ana in out, out
    r = people.call(KEYS, 'lock_for')
    assert r['return'] == 0 and r['lock_for'] is None and r['lock_for_from'] is None and r['found'] is False, r
    out = people.ok('protection.key', 'status')
    assert 'Lock for:' not in out and 'lock_for' not in out, out
    r = people.call(KEYS, 'status')
    assert r['lock_for'] is None and r['lock_for_from'] is None and 'lock_for_now' not in r, r

    # said by its alias, written as alias,UID; who I am is not touched
    out = people.ok('protection.key', 'lock_for', 'double-key')
    assert 'with no key named, a file is locked FOR %s on this machine (protection_lock_for of the default config)' % double in out, out
    assert people.config()['protection_lock_for'] == double and people.config()['protection_identity'] == ana

    out = people.ok('protection.key', 'lock_for')
    assert 'a file is locked FOR %s (said by %s)' % (double, LOCK_FOR) in out, out
    r = people.call(KEYS, 'lock_for')
    assert r['lock_for'] == double and r['lock_for_from'] == LOCK_FOR and r['kind'] == 'team' and r['found'] is True, r

    out = people.ok('protection.key', 'status')
    lines = [x.rstrip() for x in out.splitlines()]
    assert lines.index('Self key:') < lines.index('Lock for:') < lines.index('All keys:'), out
    assert '  %s (said by %s): with no key named, a file is sealed FOR it' % (double, LOCK_FOR) in lines, out
    assert any(x.startswith('  I am %s' % ana) for x in lines), out
    r = people.call(KEYS, 'status')
    assert r['lock_for'] == double and r['lock_for_from'] == LOCK_FOR and r['identity'] == ana, r

    # a person's key, also one whose private half is elsewhere
    out = people.ok('protection.key', 'lock_for', 'far-key')
    assert people.config()['protection_lock_for'] == people.name('far-key') and 'not on this machine' in out, out

    # removed: the config key is gone (not left empty), and a second removal has nothing to do
    out = people.ok('protection.key', 'lock_for', '--unset')
    assert 'is removed from the default config' in out and 'sealed for who I am again (%s)' % ana in out, out
    assert 'protection_lock_for' not in people.config() and people.config()['protection_identity'] == ana
    out = people.ok('protection.key', 'lock_for', '--unset')
    assert 'nothing to remove' in out, out
    assert 'Lock for:' not in people.ok('protection.key', 'status')


def test_lock_for_names_one_key_of_this_machine_or_nothing_is_written(people):
    people.ok('protection.key', 'lock_for', 'double-key')
    before = people.config()

    for words, error in ((['nobody-key'], 'no key "nobody-key" is here'),
                         (['double-key', '--unset'], '--unset removes the key to lock for: it takes no key')):
        rc, out = people.cx('protection.key', 'lock_for', *words)
        assert rc != 0 and error in out and 'Traceback' not in out, out
    assert people.config() == before

    r = people.call(KEYS, 'lock_for', 'nobody-key')
    assert r['return'] > 0 and 'no key "nobody-key" is here' in r['error'] and people.config() == before


############################################################ encode with no key named
def test_with_no_key_named_a_file_is_sealed_for_the_team_to_lock_for(people):
    double = people.name('double-key')
    people.ok('protection.key', 'lock_for', 'double-key')

    rc, out = people.cx('protection', 'encode', people.plain)
    assert rc == 0, out
    assert said(out) == (double, 'the key to lock for', LOCK_FOR), out
    assert 'sealed into %s for %s (' % (people.sealed, double) in out and 'nothing secret was needed' in out, out
    assert 'it opens for whoever holds a copy of the team\'s key %s' % double in out, out
    assert 'assphrase' not in out and 'Key:' not in out and 'Traceback' not in out, out

    # the file --for=<the team> makes: the team itself is the reader
    assert readers(people.sealed) == [('double-key', 'team')]
    out = people.ok('protection', 'info', people.sealed)
    assert 'for:     %s (team' % double in out, out

    # it opens for each holder - with the passphrase for ana - for the vault's copy, and for nobody else
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('by-ana.bin'), '--passphrase_file=' + people.phrase)
    assert rc == 0 and read(people.file('by-ana.bin')) == people.data and 'opened by %s' % people.name('ana-key') in out, out
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('by-ben.bin'), '--identity=ben-key')
    assert rc == 0 and read(people.file('by-ben.bin')) == people.data, out
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('by-vault.bin'), '--key_file=' + people.vault)
    assert rc == 0 and read(people.file('by-vault.bin')) == people.data, out
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('by-eva.bin'), '--identity=eva-key')
    assert rc != 0 and 'not sealed for' in out and not os.path.exists(people.file('by-eva.bin')), out

    # an output that is there is refused before the key is named, and replaced with -f
    rc, out = people.cx('protection', 'encode', people.plain)
    assert rc != 0 and 'is there already' in out and warnings(out) == [], out
    rc, out = people.cx('protection', 'encode', people.plain, '-f')
    assert rc == 0 and said(out)[0] == double, out


def test_a_person_to_lock_for_and_no_identity_needed(home):
    """The key to lock for needs no "who I am": a machine that only seals, for a person whose private half is
    elsewhere. Here that person's half is also kept under another name with its private half (eva-key): the file
    opens with it, found by the fingerprint of the half, as any file sealed for a key recorded under another UID."""
    home.ok('protection.key', 'person', 'eva-key', '--who=Eva (made up)', '--no_passphrase')
    half = home.call(KEYS, 'status', 'eva-key')['keys'][0]['public']
    home.ok('protection.key', 'person', 'far-key', '--who=Far (made up)', '--public=' + half)
    home.ok('protection.key', 'lock_for', 'far-key')
    assert home.call(KEYS, 'identity')['identity'] is None

    plain = home.text('note.txt', 'a made-up note')
    rc, out = home.cx('protection', 'encode', plain)
    assert rc == 0, out
    assert said(out) == (home.name('far-key'), 'the key to lock for', LOCK_FOR), out
    assert '; its private half is not on this machine' in warnings(out)[0], out
    assert 'it opens with "cx protection decode" for the person whose key it is' in out, out
    assert readers(plain + '.fpk') == [('far-key', 'person')]

    rc, out = home.cx('protection', 'decode', plain + '.fpk', plain + '.back', '--identity=far-key')
    assert rc != 0 and 'not on this machine' in out and not os.path.exists(plain + '.back'), out
    rc, out = home.cx('protection', 'decode', plain + '.fpk', plain + '.back', '--identity=eva-key')
    assert rc == 0 and read(plain + '.back') == b'a made-up note\n', out


def test_what_comes_before_the_key_to_lock_for(people, monkeypatch):
    """--for, --key, a key file, the variable, --key_typed and --place behave as before; --identity on the command
    comes before the key to lock for; the key to lock for comes before who I am (the config, and the variable)."""
    double = people.name('double-key')
    people.ok('protection.key', 'lock_for', 'double-key')
    n = 0

    def sealed():
        nonlocal n
        n += 1
        return people.file('case-%d.fpk' % n)

    # who I am - from the default config and from the variable - does not change what a file is sealed for
    for env in (None, {'CMETA_PROTECTION_IDENTITY': 'eva-key'}):
        path = sealed()
        out = people.ok('protection', 'encode', people.plain, path, env = env)
        assert said(out) == (double, 'the key to lock for', LOCK_FOR) and readers(path) == [('double-key', 'team')], out

    # --identity on the command: who I am for this command, as before - before the key to lock for
    path = sealed()
    out = people.ok('protection', 'encode', people.plain, path, '--identity=ben-key')
    assert said(out) == (people.name('ben-key'), 'who I am', '--identity') and readers(path) == [('ben-key', 'person')], out

    # a reader named is the only reader
    path = sealed()
    out = people.ok('protection', 'encode', people.plain, path, '--for=eva-key')
    assert warnings(out) == [] and readers(path) == [('eva-key', 'person')] and double not in out, out

    # a key given: the form of before, no reader at all
    for words, env in ((['--key_file=' + people.vault], None),
                       ([], {'CMETA_PROTECTION_KEY': people.key}),
                       (['--key_env=MY_OWN_NAME'], {'MY_OWN_NAME': people.key}),
                       (['--key=double-key', '--identity=ana-key', '--passphrase_file=' + people.phrase], None)):
        path = sealed()
        out = people.ok('protection', 'encode', people.plain, path, *words, env = env)
        assert warnings(out) == [] and double not in out and read(path)[:4] == WITH_A_KEY, (words, out)

    # --place and --key_typed ask the key at the console; without one they say so and seal nothing
    for words, error in ((['--place=uid-1/notes.bin'], 'no key'), (['--key_typed'], '--key_typed asks the key at the console')):
        rc, out = people.cx('protection', 'encode', people.plain, people.file('asked.out'), *words)
        assert rc != 0 and error in out and warnings(out) == [] and not os.path.exists(people.file('asked.out')), out

    # from Python: the answer names the key taken and what said it
    r = people.call(PROTECTION, 'encode', people.plain, sealed())
    assert r['return'] == 0 and r['for'] == [double] and r['default_key'] == double and r['default_key_from'] == LOCK_FOR, r
    r = people.call(PROTECTION, 'encode', people.plain, sealed(), identity = 'ben-key')
    assert r['return'] == 0 and r['default_key'] == people.name('ben-key') and r['default_key_from'] == '--identity', r

    # removed: who I am again, exactly as before
    people.ok('protection.key', 'lock_for', '--unset')
    path = sealed()
    out = people.ok('protection', 'encode', people.plain, path)
    assert said(out) == (people.name('ana-key'), 'who I am', IDENTITY) and readers(path) == [('ana-key', 'person')], out


############################################################ never another key: gone, renamed, no public half
def test_a_key_to_lock_for_that_is_gone_seals_nothing_and_never_falls_back(people, monkeypatch):
    # named by hand, and a key that was removed after it was said
    for value in ('no-such-key', 'gone-key,0123456789abcdef'):
        people.ok('config', 'set', 'default', '--meta.protection_lock_for=' + value)
        rc, out = people.cx('protection', 'encode', people.plain)
        assert rc != 0 and 'no key "%s" is here' % value in out and 'named as the key to lock for (by %s)' % LOCK_FOR in out, out
        assert 'nothing was sealed' in out and 'cx protection.key lock_for --unset' in out and warnings(out) == [], out
        assert 'Traceback' not in out and people.made() == [], out

        out = people.ok('protection.key', 'status')
        assert '  %s (said by %s): NOT a key of this machine' % (value, LOCK_FOR) in out, out
        rc, out = people.cx('protection.key', 'lock_for')
        assert rc == 0 and 'no key "%s" is here' % value in out and 'nothing is sealed by default' in out, out

    # a person at the console is not asked a key instead
    asked = []
    monkeypatch.setattr(people.cm.utils.sys, 'console_input', lambda: True)
    monkeypatch.setattr(people.cm.utils.sys, 'read_hidden', lambda prompt = '', *a, **k: asked.append(prompt) or people.key)
    r = people.call(PROTECTION, 'encode', people.plain, con = True)
    assert r['return'] > 0 and 'named as the key to lock for' in r['error'] and asked == [] and people.made() == [], r


def test_a_renamed_key_to_lock_for_is_found_by_its_uid(people):
    """Names change, UIDs stay: the key to lock for is the same key after a rename, under its name of today; a new
    key that takes its old alias is another key and is never taken for it."""
    old = people.name('double-key')
    people.ok('protection.key', 'lock_for', 'double-key')
    people.ok('protection.key', 'mv', 'double-key', 'double-renamed-key')
    new = people.name('double-renamed-key')
    assert new.split(',')[1] == old.split(',')[1] and new != old

    # another key takes the old alias
    people.ok('protection.key', 'person', 'double-key', '--who=Someone else (made up)', '--no_passphrase')
    assert people.name('double-key') != old

    assert people.config()['protection_lock_for'] == old                    # the record keeps what was said
    out = people.ok('protection.key', 'lock_for')
    assert 'a file is locked FOR %s (said by %s; recorded there as %s)' % (new, LOCK_FOR, old) in out, out
    r = people.call(KEYS, 'status')
    assert r['lock_for'] == old and r['lock_for_now'] == new, r
    out = people.ok('protection.key', 'status')
    assert '  %s (said by %s; recorded there as %s): with no key named' % (new, LOCK_FOR, old) in out, out

    rc, out = people.cx('protection', 'encode', people.plain)
    assert rc == 0 and said(out) == (new, 'the key to lock for', LOCK_FOR), out
    assert readers(people.sealed) == [('double-renamed-key', 'team')]
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('back.bin'), '--identity=ben-key')
    assert rc == 0 and read(people.file('back.bin')) == people.data, out

    # said again by the name of today, it is written so
    people.ok('protection.key', 'lock_for', 'double-renamed-key')
    assert people.config()['protection_lock_for'] == new and 'lock_for_now' not in people.call(KEYS, 'status')

    # the renamed key removed: the new key with the old alias is still not taken
    people.ok('protection.key', 'lock_for', old)
    assert people.config()['protection_lock_for'] == new                    # old,UID names the key of today
    people.ok('protection.key', 'rm', 'double-renamed-key', '--force')
    rc, out = people.cx('protection', 'encode', people.plain, people.file('never.fpk'))
    assert rc != 0 and 'named as the key to lock for' in out and not os.path.exists(people.file('never.fpk')), out


def test_a_team_to_lock_for_without_a_public_half_is_said_and_seals_nothing_here(people):
    """A team's key made before teams had a public half: lock-file locks for its holders; encode refuses it with
    the line that records the half, and names the key to lock for."""
    r = people.call(KEYS, 'find', 'double-key')
    path = os.path.join(r['artifacts'][0]['path'], '_desc.yaml')
    with open(path, encoding = 'utf-8') as f:
        d = yaml.safe_load(f)
    d.pop('public')
    d.pop('public_fingerprint')
    with open(path, 'w', encoding = 'utf-8', newline = '\n') as f:
        yaml.safe_dump(d, f, sort_keys = False)
    double = people.name('double-key')

    out = people.ok('protection.key', 'lock_for', 'double-key')
    assert 'has no public half recorded yet' in out and 'the task lock-file locks for its holders' in out, out
    assert people.config()['protection_lock_for'] == double
    assert 'its public half is not recorded yet' in people.ok('protection.key', 'status')

    rc, out = people.cx('protection', 'encode', people.plain)
    assert rc != 0 and 'has no public half recorded yet' in out and '--public' in out, out
    assert '(it is the key to lock for, said by %s): nothing was sealed' % LOCK_FOR in out and people.made() == [], out

    # a holder records the half; then the same command seals for the team
    people.ok('protection.key', 'team', 'double-key', '--public', '--identity=ben-key')
    rc, out = people.cx('protection', 'encode', people.plain)
    assert rc == 0 and said(out)[0] == double and readers(people.sealed) == [('double-key', 'team')], out
