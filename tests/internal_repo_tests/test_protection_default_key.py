"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Tests of cx protection encode <file> with NO key named: the file is sealed FOR my own key when this machine says who
I am (--identity, the variable CMETA_PROTECTION_IDENTITY, protection_identity of the default config), the key is
asked at the console as before when nothing says it, --key_typed asks it in any case, and a named key, a key file,
the variable and a place behave as before. Through the command line as a person types it and through cm.access as
a page or a task calls it. Throwaway keys and made-up names only. Every test works in a cMeta home of its own under
pytest's temporary folder: the home in use is never read or written.

    python -m pytest test_protection_default_key.py -q -p no:cacheprovider
"""

import json
import os
import re
import struct
import subprocess
import sys

import pytest

from cmeta import CMeta

KEYS = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
FOR_KEYS, WITH_A_KEY = b'CMLOCK1\n', b'PF2\0'                     # what a sealed file starts with, one way and the other
CONFIG = 'the key protection_identity of the default config'
VARIABLE = 'the variable CMETA_PROTECTION_IDENTITY'
WARNING = re.compile(r'^cMeta warning: the key (\S+) is used by default \(who I am on this machine, said by ([^)]+)\): '
                     r'the file is sealed FOR it\. --for=<key> seals for another one, --key_typed takes a key typed at the console$')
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

    def i_am(self, key):
        rc, out = self.cx('protection.key', 'identity', key)
        assert rc == 0, out

    def made(self):
        """The sealed files that are there."""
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
    return [l for l in out.splitlines() if l.startswith('cMeta warning: ')]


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
    """Ana (a passphrase), Ben and Eva (no passphrase), a team's key that Ana holds and whose key is also in a
    vault's file, a made-up file to seal. Nothing says yet who I am on this machine."""
    home.phrase = home.text('ana.phrase', 'a made-up phrase for ana')
    home.vault = os.path.join(home.files, 'team.vault')
    for words in (['person', 'ana-key', '--who=Ana (made up)', '--passphrase_file=' + home.phrase],
                  ['person', 'ben-key', '--who=Ben (made up)', '--no_passphrase'],
                  ['person', 'eva-key', '--who=Eva (made up)', '--no_passphrase'],
                  ['team', 'example-team-key', '--holders+=ana-key', '--team=An example', '--out=' + home.vault]):
        rc, out = home.cx('protection.key', *words)
        assert rc == 0, out
    with open(home.vault, encoding = 'utf-8') as f:
        home.key = f.readline().strip()
    home.data = b'a made-up line\n' * 300 + os.urandom(70000)
    home.plain = home.file('notes.bin')
    with open(home.plain, 'wb') as f:
        f.write(home.data)
    home.sealed = home.plain + '.fpk'
    return home


class Console:
    """A person at the console, for a call of the same process: what was asked, and what is typed."""

    def __init__(self, home, monkeypatch, typed):
        self.asked = []
        monkeypatch.setattr(home.cm.utils.sys, 'console_input', lambda: True)

        def hidden(prompt = '', *args, **kwargs):
            self.asked.append(prompt)
            if isinstance(typed, BaseException):
                raise typed
            return typed

        monkeypatch.setattr(home.cm.utils.sys, 'read_hidden', hidden)


############################################################ who I am is said: for my own key
def test_with_no_key_named_a_file_is_sealed_for_my_own_key(people):
    people.i_am('ben-key')
    ben = people.name('ben-key')

    rc, out = people.cx('protection', 'encode', people.plain)
    assert rc == 0, out
    said = warnings(out)
    assert len(said) == 1 and WARNING.match(said[0]).groups() == (ben, CONFIG), out
    assert 'sealed into %s for %s (' % (people.sealed, ben) in out and 'nothing secret was needed' in out, out
    assert 'it opens with "cx protection decode" for the person I am on this machine' in out
    assert 'Key:' not in out and 'assphrase' not in out and 'Traceback' not in out, out

    # the same file as --for=<my key> makes: one reader, me; and it opens here with no word more
    assert readers(people.sealed) == [('ben-key', 'person')] and read(people.plain) == people.data
    rc, out = people.cx('protection', 'info', people.sealed)
    assert rc == 0 and 'for:     %s (person: Ben (made up))' % ben in out, out
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('back.bin'))
    assert rc == 0 and 'with %s' % ben in out and read(people.file('back.bin')) == people.data, out

    # an output that is there is refused and replaced as with --for
    rc, out = people.cx('protection', 'encode', people.plain)
    assert rc != 0 and 'is there already' in out and warnings(out) == [], out
    rc, out = people.cx('protection', 'encode', people.plain, '-f')
    assert rc == 0 and len(warnings(out)) == 1, out

    # a key with a passphrase: sealing for it asks nothing; opening asks the passphrase
    people.i_am('ana-key')
    rc, out = people.cx('protection', 'encode', people.plain, people.file('for-ana.fpk'))
    assert rc == 0 and WARNING.match(warnings(out)[0]).group(1) == people.name('ana-key') and 'assphrase' not in out, out
    assert readers(people.file('for-ana.fpk')) == [('ana-key', 'person')]
    rc, out = people.cx('protection', 'decode', people.file('for-ana.fpk'), people.file('ana.bin'))
    assert rc != 0 and 'the passphrase of' in out and not os.path.exists(people.file('ana.bin')), out
    rc, out = people.cx('protection', 'decode', people.file('for-ana.fpk'), people.file('ana.bin'), '--passphrase_file=' + people.phrase)
    assert rc == 0 and read(people.file('ana.bin')) == people.data, out


def test_who_i_am_is_said_by_the_command_then_the_variable_then_the_config(people):
    people.i_am('ben-key')
    variable = {'CMETA_PROTECTION_IDENTITY': 'eva-key'}

    for words, env, who, where in (([], None, 'ben-key', CONFIG),
                                   ([], variable, 'eva-key', VARIABLE),
                                   (['--identity=ana-key'], variable, 'ana-key', '--identity'),
                                   (['--identity=' + people.name('ana-key')], None, 'ana-key', '--identity')):
        rc, out = people.cx('protection', 'encode', people.plain, '-f', *words, env = env)
        assert rc == 0, out
        assert WARNING.match(warnings(out)[0]).groups() == (people.name(who), where), out
        assert readers(people.sealed) == [(who, 'person')], (words, env)

    # -q changes nothing of it: no question was there to leave out
    rc, out = people.cx('protection', 'encode', people.plain, '-f', '-q')
    assert rc == 0 and readers(people.sealed) == [('ben-key', 'person')], out


def test_who_i_am_must_be_a_persons_key_of_this_machine(people, monkeypatch):
    # a name that is no key here, and a team's key: said, and nothing is sealed - not for anyone else, not asked
    for said, error in (('no-such-key', 'no key "no-such-key" is here'), ('example-team-key', 'is a team\'s key')):
        rc, out = people.cx('protection', 'encode', people.plain, env = {'CMETA_PROTECTION_IDENTITY': said})
        assert rc != 0 and error in out and 'named as who I am (by %s)' % VARIABLE in out and 'nothing was sealed' in out, out
        assert '--for=<key>' in out and '--key_typed' in out and 'Traceback' not in out and warnings(out) == [], out
        rc, out = people.cx('protection', 'encode', people.plain, '--identity=' + said)
        assert rc != 0 and error in out and 'named as who I am (by --identity)' in out, out
    assert people.made() == []

    # also with a person at the console: a wrong name is not turned into a question
    console = Console(people, monkeypatch, people.key)
    monkeypatch.setenv('CMETA_PROTECTION_IDENTITY', 'no-such-key')
    r = people.call(PROTECTION, 'encode', people.plain, con = True)
    assert r['return'] > 0 and 'no key "no-such-key" is here' in r['error'] and console.asked == [] and people.made() == []
    monkeypatch.delenv('CMETA_PROTECTION_IDENTITY')

    # a person whose private half is elsewhere: a file can be sealed for them here, and the warning says what that means
    public = people.call(KEYS, 'status', 'eva-key')['keys'][0]['public']
    assert people.cx('protection.key', 'person', 'far-key', '--who=A person elsewhere (made up)', '--public=' + public)[0] == 0
    rc, out = people.cx('protection', 'encode', people.plain, env = {'CMETA_PROTECTION_IDENTITY': 'far-key'})
    assert rc == 0 and len(warnings(out)) == 1, out
    assert 'said by %s; its private half is not on this machine): the file is sealed FOR it' % VARIABLE in warnings(out)[0], out
    assert readers(people.sealed) == [('far-key', 'person')]


############################################################ nothing says who I am: as before
def test_when_nothing_says_who_i_am_the_key_is_asked_as_before(people, monkeypatch, capsys):
    # no console (the input is closed, or -q): the answer of before, and nothing is made
    for words in ([], ['-q']):
        rc, out = people.cx('protection', 'encode', people.plain, *words)
        assert rc == 1 and 'no key' in out and '--key_file' in out and warnings(out) == [] and 'Traceback' not in out, out
    assert people.made() == []
    r = people.call(PROTECTION, 'encode', people.plain)
    assert r['return'] == 1 and 'no key' in r['error'] and 'default_key' not in r

    # a person at the console: the key is asked, hidden, and the file is sealed with it - the form of before
    console = Console(people, monkeypatch, people.key)
    capsys.readouterr()
    r = people.call(PROTECTION, 'encode', people.plain, con = True)
    out = capsys.readouterr().out
    assert r['return'] == 0 and console.asked == ['Key: '] and 'default_key' not in r and 'for' not in r, r
    assert len(r['fingerprint']) == 12 and people.key not in out and warnings(out) == [], out
    assert read(people.sealed)[:4] == WITH_A_KEY
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('back.bin'), '--key_file=' + people.vault)
    assert rc == 0 and read(people.file('back.bin')) == people.data, out

    # a typed password is refused as before, and so is nothing typed
    for typed, error in (('a typed pass phrase', 'is not a generated one'), ('', 'no key'), (EOFError(), 'no key was typed')):
        Console(people, monkeypatch, typed)
        r = people.call(PROTECTION, 'encode', people.plain, people.file('typed.out'), con = True)
        assert r['return'] > 0 and error in r['error'] and not os.path.exists(people.file('typed.out')), r


############################################################ --key_typed: a key of one's own, in any case
def test_key_typed_asks_the_key_at_the_console_whatever_says_who_i_am(people, monkeypatch, capsys):
    people.i_am('ben-key')
    other = people.call(PROTECTION, 'newkey')['key']                # a second made-up key, for the variable

    console = Console(people, monkeypatch, people.key)
    capsys.readouterr()
    r = people.call(PROTECTION, 'encode', people.plain, key_typed = True, con = True)
    out = capsys.readouterr().out
    assert r['return'] == 0 and console.asked == ['Key: '] and 'default_key' not in r and 'for' not in r, r
    assert warnings(out) == [] and people.key not in out and read(people.sealed)[:4] == WITH_A_KEY, out

    # the flag is a word of the command: it goes before the variable of the shell
    monkeypatch.setenv('CMETA_PROTECTION_KEY', other)
    console = Console(people, monkeypatch, people.key)
    typed = people.call(PROTECTION, 'encode', people.plain, people.file('typed.fpk'), key_typed = True, con = True)
    ambient = people.call(PROTECTION, 'encode', people.plain, people.file('ambient.fpk'), con = True)
    assert typed['return'] == 0 and ambient['return'] == 0 and console.asked == ['Key: '], (typed, ambient)
    assert typed['fingerprint'] == r['fingerprint'] != ambient['fingerprint']
    monkeypatch.delenv('CMETA_PROTECTION_KEY')

    # nothing typed, and a typed password
    for answer, error in (('', 'no key was typed'), (KeyboardInterrupt(), 'no key was typed'), ('a typed pass phrase', 'is not a generated one')):
        Console(people, monkeypatch, answer)
        r = people.call(PROTECTION, 'encode', people.plain, people.file('typed.out'), key_typed = True, con = True)
        assert r['return'] > 0 and error in r['error'] and not os.path.exists(people.file('typed.out')), r

    # without a console it is said, and the file is NOT sealed for my own key instead
    for words in (['--key_typed'], ['--key_typed', '-q']):
        rc, out = people.cx('protection', 'encode', people.plain, people.file('closed.out'), *words)
        assert rc != 0 and '--key_typed asks the key at the console, and there is none here' in out and warnings(out) == [], out
    assert not os.path.exists(people.file('closed.out'))

    # one way to a key at a time
    for words in (['--for=eva-key'], ['--key=example-team-key'], ['--key_file=' + people.vault], ['--key_env=SOME_NAME']):
        rc, out = people.cx('protection', 'encode', people.plain, people.file('two.out'), '--key_typed', *words)
        assert rc != 0 and 'no other key is named with it' in out and 'Traceback' not in out, out
    assert not os.path.exists(people.file('two.out'))


############################################################ a named key, a key file, the variable, a place: as before
def test_a_named_key_a_key_file_the_variable_and_for_are_what_they_were(people):
    people.i_am('ben-key')
    ben, n = people.name('ben-key'), 0

    for words, env in ((['--key_file=' + people.vault], None),
                       ([], {'CMETA_PROTECTION_KEY': people.key}),
                       (['--key_env=MY_OWN_NAME'], {'MY_OWN_NAME': people.key}),
                       (['--key=example-team-key', '--identity=ana-key', '--passphrase_file=' + people.phrase], None)):
        n += 1
        sealed = people.file('as-before-%d.fpk' % n)
        rc, out = people.cx('protection', 'encode', people.plain, sealed, *words, env = env)
        assert rc == 0 and warnings(out) == [] and ben not in out and 'the key\'s fingerprint is' in out, out
        assert read(sealed)[:4] == WITH_A_KEY and len(read(sealed)) == len(people.data) + 89
        rc, out = people.cx('protection', 'decode', sealed, sealed + '.back', '--key_file=' + people.vault)
        assert rc == 0 and read(sealed + '.back') == people.data, out

    # a reader that is named is the only reader: I am not added to it
    rc, out = people.cx('protection', 'encode', people.plain, '--for=eva-key')
    assert rc == 0 and warnings(out) == [] and readers(people.sealed) == [('eva-key', 'person')], out
    assert 'for the person whose key was named' in out

    # a variable that is named and not set is said as before, not replaced by my own key
    rc, out = people.cx('protection', 'encode', people.plain, people.file('unset.out'), '--key_env=NOT_SET_ANYWHERE')
    assert rc == 1 and 'NOT_SET_ANYWHERE is not set' in out and not os.path.exists(people.file('unset.out')), out

    # a person's key named with --key seals nothing, as before; the answer names the flag of today
    rc, out = people.cx('protection', 'encode', people.plain, people.file('person.out'), '--key=ben-key')
    assert rc != 0 and 'is a person\'s key' in out and '--key_typed' in out and not os.path.exists(people.file('person.out')), out


def test_a_place_belongs_to_a_key_given_directly_so_the_key_is_asked_as_before(people, monkeypatch):
    people.i_am('ben-key')

    rc, out = people.cx('protection', 'encode', people.plain, '--place=uid-1/notes.bin')
    assert rc == 1 and 'no key' in out and warnings(out) == [] and people.made() == [], out

    console = Console(people, monkeypatch, people.key)
    r = people.call(PROTECTION, 'encode', people.plain, place = 'uid-1/notes.bin', con = True)
    assert r['return'] == 0 and console.asked == ['Key: '] and 'default_key' not in r and read(people.sealed)[:4] == WITH_A_KEY, r
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('back.bin'), '--key_file=' + people.vault, '--place=uid-2/notes.bin')
    assert rc != 0 and 'not sealed for this place' in out and not os.path.exists(people.file('back.bin')), out
    rc, out = people.cx('protection', 'decode', people.sealed, people.file('back.bin'), '--key_file=' + people.vault, '--place=uid-1/notes.bin')
    assert rc == 0 and read(people.file('back.bin')) == people.data, out


############################################################ as a page or a task calls it
def test_the_answer_from_python_names_the_key_taken_by_default(people, capsys):
    people.i_am('ben-key')
    ben = people.name('ben-key')

    capsys.readouterr()
    r = people.call(PROTECTION, 'encode', people.plain)
    assert capsys.readouterr().out == ''                             # nothing is printed for code: the answer says it
    assert r['return'] == 0 and r['for'] == [ben] and r['default_key'] == ben and r['default_key_from'] == CONFIG, r
    assert r['plain_bytes'] == len(people.data) and len(r['key_fingerprint']) == 12 and 'fingerprint' not in r
    json.dumps(r)                                                    # what a page gets is plain data

    named = people.call(PROTECTION, 'encode', people.plain, people.file('named.fpk'), **{'for': 'ben-key'})
    assert named['return'] == 0 and named['for'] == [ben] and 'default_key' not in named and 'default_key_from' not in named

    r = people.call(PROTECTION, 'encode', people.plain, people.file('ana.fpk'), identity = 'ana-key')
    assert r['return'] == 0 and r['default_key'] == people.name('ana-key') and r['default_key_from'] == '--identity', r

    # decode did not change: a file sealed with a key given directly still takes its key as before
    assert people.call(PROTECTION, 'encode', people.plain, people.file('direct.fpk'), key_file = people.vault)['return'] == 0
    r = people.call(PROTECTION, 'decode', people.file('direct.fpk'), people.file('direct.back'))
    assert r['return'] == 1 and 'no key' in r['error'] and not os.path.exists(people.file('direct.back')), r
