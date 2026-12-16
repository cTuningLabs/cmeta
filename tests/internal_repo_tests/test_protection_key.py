"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Tests of the category protection.key (keys kept as artifacts: a person's key, a team's key, give, take, open),
through the command line as a person types it and through cm.access as a page or a task calls it. Throwaway keys
and made-up names only. Every test works in a cMeta home of its own under pytest's temporary folder: the home in
use is never read or written.

    python -m pytest test_protection_key.py -q -p no:cacheprovider
"""

import os
import subprocess
import sys

import pytest
import yaml

from cmeta import CMeta

KEYS = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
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
        p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                           stderr = subprocess.STDOUT, env = e, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace')

    def call(self, category, command, arg1 = None, arg2 = None, **params):
        request = dict(params, category = category, command = command, con = False)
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

    def desc(self, key):
        r = self.call(KEYS, 'find', key)
        assert r['return'] == 0 and len(r['artifacts']) == 1, r
        with open(os.path.join(r['artifacts'][0]['path'], '_desc.yaml'), encoding = 'utf-8') as f:
            return r['artifacts'][0]['path'], yaml.safe_load(f)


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
def team(home):
    """Ana (a passphrase), Ben (none), and a team's key that Ana holds; its key is also in a vault's file."""
    home.phrase = home.text('ana.phrase', 'a made-up phrase for ana')
    home.vault = os.path.join(home.files, 'team.vault')
    for words in (['person', 'ana-key', '--who=Ana (made up)', '--passphrase_file=' + home.phrase],
                  ['person', 'ben-key', '--who=Ben (made up)', '--no_passphrase'],
                  ['team', 'example-team-key', '--holders+=ana-key', '--team=An example', '--out=' + home.vault]):
        rc, out = home.cx('protection.key', *words)
        assert rc == 0, out
    with open(home.vault, encoding = 'utf-8') as f:
        home.key = f.readline().strip()
    return home


############################################################ a person's key, a team's key
def test_a_persons_key_and_a_teams_key_as_a_person_types_them(team):
    path, d = team.desc('ana-key')
    assert d['kind'] == 'person' and d['private_sealed'] == 'passphrase' and d['who'] == 'Ana (made up)'
    assert os.path.getsize(os.path.join(path, d['private'])) == 32 + 89

    path, d = team.desc('ben-key')
    assert d['private'] == 'private.open' and d['private_sealed'] == 'none'

    path, d = team.desc('example-team-key')
    assert d['kind'] == 'team' and d['team'] == 'An example' and len(d['holders']) == 1 and len(team.key) == 43
    assert d['holders'][0]['key'].startswith('ana-key,') and os.path.getsize(os.path.join(path, d['holders'][0]['copy'])) == 43 + 48

    rc, out = team.cx('protection.key', 'status')
    assert rc == 0 and 'person  ana-key,' in out and 'team    example-team-key,' in out and d['fingerprint'] in out

    # the listing is the command's own answer: two headings, plain lines, a holder of a team's key per line
    lines = [x.rstrip() for x in out.splitlines()]
    assert 'Self key:' in lines and 'All keys:' in lines and lines.index('Self key:') < lines.index('All keys:')
    assert not any(x.startswith('cMeta info:') for x in lines), out
    assert any(x.strip().startswith('1 holder(s)') for x in lines)
    assert [x.strip() for x in lines if x.strip().startswith('- ')] == ['- ' + d['holders'][0]['key']]

    rc, out = team.cx('protection.key', 'status', 'example-team-key')
    assert rc == 0 and 'Key:' in [x.rstrip() for x in out.splitlines()] and 'All keys:' not in out
    assert any(x.strip().startswith('- ' + d['holders'][0]['key']) and ', since ' in x for x in out.splitlines()), out


def test_give_and_take(team):
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ben-key')
    assert rc != 0 and 'holds no copy' in out

    rc, out = team.cx('protection.key', 'give', 'example-team-key', 'ben-key', '--identity=ana-key', '--passphrase_file=' + team.phrase)
    assert rc == 0 and 'now holds a copy' in out, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ben-key')
    assert rc == 0 and 'opens here with ben-key,' in out, out

    rc, out = team.cx('protection.key', 'give', 'example-team-key', 'ben-key', '--identity=ana-key', '--passphrase_file=' + team.phrase)
    assert rc == 0 and 'already' in out

    rc, out = team.cx('protection.key', 'take', 'example-team-key', 'ben-key')
    assert rc == 0, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ben-key')
    assert rc != 0 and 'holds no copy' in out

    rc, out = team.cx('protection.key', 'take', 'example-team-key', 'ana-key')
    assert rc != 0 and 'last copy' in out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ana-key', '--passphrase_file=' + team.phrase)
    assert rc == 0, out


def test_a_key_that_got_a_new_name_is_listed_under_it(team):
    """A key keeps its UID when it gets a new name, and a record keeps the name of before: the holders of a team's
    key and "I am" were listed under names that no key of the machine had any more."""
    rc, out = team.cx('protection.key', 'give', 'example-team-key', 'ben-key', '--identity=ana-key', '--passphrase_file=' + team.phrase)
    assert rc == 0, out
    rc, out = team.cx('protection.key', 'identity', 'ben-key')
    assert rc == 0, out

    rc, out = team.cx('protection.key', 'mv', 'ben-key', 'ben-renamed-key')
    assert rc == 0, out

    # the key still opens the team's key (its copy is found by the UID), and a file is opened by the recorded "I am"
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ben-renamed-key')
    assert rc == 0 and 'opens here with ben-renamed-key,' in out, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key')
    assert rc == 0, out

    rc, out = team.cx('protection.key', 'status')
    lines = [x.strip() for x in out.splitlines()]
    assert rc == 0 and any(x.startswith('- ben-renamed-key,') for x in lines), out
    assert not any(x.startswith('- ben-key,') for x in lines), out
    assert any(x.startswith('I am ben-renamed-key,') and '; recorded there as ben-key,' in x for x in lines), out

    rc, out = team.cx('protection.key', 'status', 'example-team-key')
    assert rc == 0 and any(x.strip().startswith('- ben-renamed-key,') and ', recorded as ben-key,' in x for x in out.splitlines()), out

    # what code reads: the recorded name stays where it was, the name of today is beside it
    r = team.call(KEYS, 'status')
    holders = [h for k in r['keys'] if k['kind'] == 'team' for h in k['holders']]
    ben = [h for h in holders if h['key'].startswith('ben-key,')]
    assert r['return'] == 0 and len(ben) == 1 and ben[0]['now'].startswith('ben-renamed-key,'), r
    assert [h['now'] for h in holders if h['key'].startswith('ana-key,')] == [None]
    assert r['identity'].startswith('ben-key,') and r['identity_now'].startswith('ben-renamed-key,')


def test_a_file_sealed_with_a_teams_key_opens_for_a_holder_and_for_the_vaults_copy(team):
    plain = os.path.join(team.files, 'notes.txt')
    with open(plain, 'wb') as f:
        f.write(b'a made-up line\n' * 400)

    rc, out = team.cx('protection', 'encode', plain, '--key=example-team-key', '--identity=ana-key', '--passphrase_file=' + team.phrase)
    assert rc == 0, out
    sealed = [n for n in os.listdir(team.files) if n.startswith('notes.txt.')]
    assert len(sealed) == 1
    sealed = os.path.join(team.files, sealed[0])

    back = os.path.join(team.files, 'back.txt')
    rc, out = team.cx('protection', 'decode', sealed, back, '--key=example-team-key', '--identity=ben-key')
    assert rc != 0 and not os.path.exists(back) and 'holds no copy' in out

    rc, out = team.cx('protection', 'decode', sealed, back, '--key=example-team-key', '--identity=ana-key', '--passphrase_file=' + team.phrase)
    assert rc == 0 and open(back, 'rb').read() == open(plain, 'rb').read(), out

    rc, out = team.cx('protection', 'decode', sealed, back + '2', '--key_file=' + team.vault)
    assert rc == 0 and open(back + '2', 'rb').read() == open(plain, 'rb').read(), out


def test_a_persons_key_seals_no_file_and_that_is_said_before_anything_is_asked(team):
    """--key=<a person's key> asked the passphrase, opened the private half and then ended in a KeyError: a
    person's key holds nothing to seal a file with. It is said at once, with what does seal."""
    plain = os.path.join(team.files, 'notes.txt')
    with open(plain, 'wb') as f:
        f.write(b'a made-up line\n')

    for words in (['encode', plain, '--key=ana-key', '--passphrase_file=' + team.phrase],           # the right passphrase at hand
                  ['encode', plain, '--key=ana-key'],                                               # none: nothing is asked for
                  ['encode', plain, '--key=ben-key'],                                               # a key without a passphrase
                  ['decode', plain, plain + '.out', '--key=ben-key']):
        rc, out = team.cx('protection', *words)
        assert rc != 0 and 'is a person\'s key' in out and 'cx protection.key team' in out, out
        assert 'Traceback' not in out and 'KeyError' not in out and 'Passphrase' not in out, out
    assert sorted(os.listdir(team.files)) == sorted(['ana.phrase', 'team.vault', 'notes.txt'])       # nothing was written

    r = team.call(PROTECTION, 'encode', plain, key = 'ana-key', passphrase_file = team.phrase)
    assert r['return'] > 0 and 'is a person\'s key' in r['error']

    # a key that is not there is said as before
    rc, out = team.cx('protection', 'encode', plain, '--key=no-such-key')
    assert rc != 0 and 'no key "no-such-key" is here' in out


############################################################ what is never printed, what is never guessed
def test_no_command_prints_a_key(team):
    printed = ''
    for words in (['status'], ['status', 'example-team-key'], ['status', 'ana-key'], ['list'], ['find', 'example-team-key'],
                  ['open', 'example-team-key', '--identity=ana-key', '--passphrase_file=' + team.phrase],
                  ['open', 'example-team-key', '--identity=ana-key', '--passphrase_file=' + team.phrase, '-j'],
                  ['open', 'ana-key', '--passphrase_file=' + team.phrase, '-j'],
                  ['give', 'example-team-key', 'ben-key', '--identity=ana-key', '--passphrase_file=' + team.phrase, '-j']):
        rc, out = team.cx('protection.key', *words)
        assert rc == 0, out
        printed += out

    assert team.key not in printed and 'Traceback' not in printed
    assert team.desc('ana-key')[1]['public'] in printed                     # a public half is no secret


def test_the_identity_is_never_guessed(team):
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--passphrase_file=' + team.phrase)
    assert rc != 0 and 'which person' in out and 'ana-key,' in out and 'ben-key,' in out

    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--passphrase_file=' + team.phrase, env = {'CMETA_PROTECTION_IDENTITY': 'ana-key'})
    assert rc == 0, out

    rc, out = team.cx('config', 'set', 'default', '--meta.protection_identity=ana-key')
    assert rc == 0, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--passphrase_file=' + team.phrase)
    assert rc == 0 and 'opens here with ana-key,' in out, out
    rc, out = team.cx('protection.key', 'status')
    assert 'I am ana-key' in out and 'default config' in out

    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=nobody-key')
    assert rc != 0 and 'no key "nobody-key"' in out


def test_the_passphrase_its_sources_and_a_closed_input(team):
    # the input of these commands is closed: nothing may wait for a key (on Windows the null device says it is a terminal)
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ana-key')
    assert rc != 0 and 'passphrase' in out and 'Traceback' not in out

    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ana-key', env = {'CMETA_PROTECTION_PASSPHRASE': 'a made-up phrase for ana'})
    assert rc == 0, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ana-key', '--passphrase_env=MY_OWN_NAME', env = {'MY_OWN_NAME': 'a made-up phrase for ana'})
    assert rc == 0, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ana-key', '--passphrase_env=MY_OWN_NAME')
    assert rc != 0 and 'MY_OWN_NAME' in out

    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ana-key', '--passphrase_file=' + team.text('wrong.phrase', 'not the phrase'))
    assert rc != 0 and 'wrong passphrase' in out

    rc, out = team.cx('protection.key', 'person', 'short-key', '--passphrase_file=' + team.text('short.phrase', 'short'))
    assert rc != 0 and '8 characters' in out
    assert team.call(KEYS, 'find', 'short-key').get('artifacts', []) == []


def test_identity_makes_a_key_mine_on_this_machine(team):
    rc, out = team.cx('protection.key', 'identity')
    assert rc == 0 and 'nobody yet' in out

    rc, out = team.cx('protection.key', 'identity', 'ben-key')
    assert rc == 0 and 'on this machine I am ben-key,' in out, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key')
    assert rc != 0 and 'ben-key' in out and 'holds no copy' in out                 # the identity is taken from the config

    rc, out = team.cx('protection.key', 'identity', 'ana-key')
    assert rc == 0, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--passphrase_file=' + team.phrase)
    assert rc == 0 and 'opens here with ana-key,' in out, out
    rc, out = team.cx('protection.key', 'identity')
    assert rc == 0 and 'I am ana-key,' in out and 'default config' in out

    # only a person's key whose private half is here can say who I am
    rc, out = team.cx('protection.key', 'identity', 'example-team-key')
    assert rc != 0 and "a person's key is needed" in out
    public = team.desc('ben-key')[1]['public']
    assert team.cx('protection.key', 'person', 'seen-from-here', '--public=' + public)[0] == 0
    rc, out = team.cx('protection.key', 'identity', 'seen-from-here')
    assert rc != 0 and 'not on this machine' in out
    rc, out = team.cx('protection.key', 'person', 'half-only', '--public=' + public, '--default')
    assert rc != 0 and '--default' in out

    # at creation
    rc, out = team.cx('protection.key', 'person', 'dan-key', '--no_passphrase', '--default')
    assert rc == 0 and 'on this machine I am dan-key,' in out, out
    rc, out = team.cx('protection.key', 'status')
    assert 'I am dan-key,' in out


############################################################ halves that are elsewhere, keys from a vault, names
def test_a_person_known_by_the_public_half_and_a_key_from_a_vault(team):
    public = team.desc('ben-key')[1]['public']
    rc, out = team.cx('protection.key', 'person', 'ben-seen-from-here', '--public=' + public)
    assert rc == 0 and 'not on this machine' in out, out
    rc, out = team.cx('protection.key', 'person', 'bad-half', '--public=not-a-half')
    assert rc != 0 and '32 bytes' in out

    rc, out = team.cx('protection.key', 'give', 'example-team-key', 'ben-seen-from-here', '--identity=ana-key', '--passphrase_file=' + team.phrase)
    assert rc == 0, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=ben-seen-from-here')
    assert rc != 0 and 'not on this machine' in out

    # the copy made for that public half opens with the private half that is elsewhere: here, in ben-key
    path, d = team.desc('example-team-key')
    copy = [h['copy'] for h in d['holders'] if h['key'].startswith('ben-seen-from-here,')][0]
    got = {}
    r = team.call(KEYS, 'open', 'ben-key', into = got)
    assert r['return'] == 0 and len(got['private']) == 32

    rc, out = team.cx('protection.key', 'team', 'kept-again', '--holders+=ben-key', '--key_file=' + team.vault)
    assert rc == 0 and d['fingerprint'] in out, out
    rc, out = team.cx('protection.key', 'team', 'held-by-nobody')
    assert rc != 0 and 'nobody holds' in out
    assert os.path.isfile(os.path.join(path, copy))


def test_a_name_with_its_own_uid_and_the_base_commands(team):
    uid = team.call('utils', 'uid', clipboard = False)['uid']
    name = 'example-user-%s-key' % uid

    rc, out = team.cx('protection.key', 'person', '%s,%s' % (name, uid), '--no_passphrase')
    assert rc == 0, out
    path, d = team.desc(uid)
    assert os.path.basename(path) == name

    rc, out = team.cx('protection.key', 'give', 'example-team-key', uid, '--identity=ana-key', '--passphrase_file=' + team.phrase)
    assert rc == 0, out
    rc, out = team.cx('protection.key', 'open', 'example-team-key', '--identity=' + name)
    assert rc == 0, out

    rc, out = team.cx('protection.key', 'list')
    assert rc == 0 and name in out and 'ana-key' in out
    rc, out = team.cx('protection.key', 'rm', name, '-f')
    assert rc == 0, out
    assert team.call(KEYS, 'find', uid).get('artifacts', []) == []


############################################################ from code
def test_a_key_never_leaves_in_an_answer(team):
    got = {}
    r = team.call(KEYS, 'open', 'example-team-key', identity = 'ana-key', passphrase_file = team.phrase, into = got)
    assert r['return'] == 0 and got['key'] == team.key
    assert team.key not in repr(r) and 'key' not in r and r['fingerprint'] == team.desc('example-team-key')[1]['fingerprint']

    # one passphrase, then the private half handed back opens each key without it
    got = {}
    r1 = team.call(KEYS, 'open', 'ana-key', passphrase_file = team.phrase, into = got)
    r2 = team.call(KEYS, 'open', 'example-team-key', identity = 'ana-key', into = got)
    assert r1['return'] == 0 and r2['return'] == 0 and got['key'] == team.key and len(got['private']) == 32
    assert 'private' not in r1 and repr(got['private']) not in repr(r1)

    r = team.call(KEYS, 'open', 'example-team-key', identity = 'ana-key', into = {'private': os.urandom(32)})
    assert r['return'] > 0 and 'not the one' in r['error']

    r = team.call(KEYS, 'open', 'example-team-key', identity = 'ana-key')
    assert r['return'] > 0 and 'passphrase' in r['error']


def test_changed_and_exchanged_copies_are_noticed(team):
    rc, out = team.cx('protection.key', 'team', 'another-team-key', '--holders+=ana-key')
    assert rc == 0, out
    path, d = team.desc('example-team-key')
    other_path, other = team.desc('another-team-key')
    mine, theirs = os.path.join(path, d['holders'][0]['copy']), os.path.join(other_path, other['holders'][0]['copy'])
    kept = open(mine, 'rb').read()

    with open(mine, 'wb') as f:
        f.write(open(theirs, 'rb').read())
    r = team.call(KEYS, 'open', 'example-team-key', identity = 'ana-key', passphrase_file = team.phrase, into = {})
    assert r['return'] > 0 and 'fingerprints differ' in r['error']

    with open(mine, 'wb') as f:
        f.write(kept[:-1] + bytes([kept[-1] ^ 1]))
    r = team.call(KEYS, 'open', 'example-team-key', identity = 'ana-key', passphrase_file = team.phrase, into = {})
    assert r['return'] > 0 and 'does not open' in r['error']

    with open(mine, 'wb') as f:
        f.write(kept)
    ana_path, ana = team.desc('ana-key')
    ana['public'] = team.desc('ben-key')[1]['public']
    with open(os.path.join(ana_path, '_desc.yaml'), 'w', encoding = 'utf-8') as f:
        yaml.safe_dump(ana, f, sort_keys = False)
    r = team.call(KEYS, 'open', 'ana-key', passphrase_file = team.phrase, into = {})
    assert r['return'] > 0 and 'not the other half' in r['error']


def test_a_description_cannot_point_a_command_at_a_file_outside_its_artifact(team):
    outside = os.path.join(team.files, 'someone-elses.txt')
    with open(outside, 'w', encoding = 'utf-8') as f:
        f.write('not a copy of a key\n')

    path, d = team.desc('example-team-key')
    for name in (os.path.relpath(outside, path), outside, '/etc/hostname', 'copies/../../x', 'C:x'):
        changed = dict(d, holders = [dict(d['holders'][0], copy = name)])
        with open(os.path.join(path, '_desc.yaml'), 'w', encoding = 'utf-8') as f:
            yaml.safe_dump(changed, f, sort_keys = False)

        r = team.call(KEYS, 'open', 'example-team-key', identity = 'ana-key', passphrase_file = team.phrase, into = {})
        assert r['return'] > 0 and 'not in its place' in r['error'], (name, r)

        r = team.call(KEYS, 'take', 'example-team-key', 'ana-key', force = True)
        assert os.path.isfile(outside), name                                # whatever take answers, the file outside stays
        with open(os.path.join(path, '_desc.yaml'), 'w', encoding = 'utf-8') as f:
            yaml.safe_dump(d, f, sort_keys = False)


############################################################ without libsodium, and the whole self-test
def test_without_libsodium_a_command_says_what_gives_one(home):
    fake = home.text('not-a-library.bin', 'this is not a library')
    env = {'CMETA_PROTECT_PROVIDER': 'ctypes', 'CMETA_LIBSODIUM': fake}

    rc, out = home.cx('protection.key', 'person', 'nobody-key', '--no_passphrase', env = env)
    assert rc != 0 and 'Traceback' not in out and 'pip install pynacl' in out
    assert home.call(KEYS, 'find', 'nobody-key').get('artifacts', []) == []

    rc, out = home.cx('protection.key', 'status', env = env)
    assert rc == 0 and 'no key is kept' in out                              # reading what is there needs no libsodium


def test_the_self_test_passes_in_a_home_of_its_own(home):
    rc, out = home.cx('protection.key', 'selftest')
    assert rc == 0 and ' 0 failed' in out and 'FAIL  ' not in out, out[-1500:]
    assert home.call(KEYS, 'find', '*').get('artifacts', []) == []          # nothing of it is left in the home it was started from


############################################################ what protects nothing; where a key in clear may be written
def test_a_new_passphrase_of_spaces_alone_is_refused(home):
    blank = home.text('blank.phrase', ' ' * 12)
    rc, out = home.cx('protection.key', 'person', 'cleo-key', '--passphrase_file=' + blank)
    assert rc != 0 and 'spaces alone' in out, out
    rc, out = home.cx('protection.key', 'person', 'cleo-key', '--passphrase_env=BLANK_PHRASE', env = {'BLANK_PHRASE': ' ' * 10})
    assert rc != 0 and 'spaces alone' in out, out
    assert not home.call(KEYS, 'find', 'cleo-key').get('artifacts')

    phrase = home.text('cleo.phrase', '  a made-up phrase with spaces around  ')        # spaces inside a real one are kept
    rc, out = home.cx('protection.key', 'person', 'cleo-key', '--passphrase_file=' + phrase)
    assert rc == 0, out
    rc, out = home.cx('protection.key', 'open', 'cleo-key', '--passphrase_file=' + phrase)
    assert rc == 0, out


def test_a_recovery_copy_is_never_written_inside_a_repository_or_a_missing_folder(team):
    inside = os.path.join(team.path, 'repos', 'local', 'never.key')
    rc, out = team.cx('protection.key', 'team', 'second-team-key', '--holders+=ana-key', '--out=' + inside)
    assert rc != 0 and 'inside the repository' in out, out
    assert not os.path.exists(inside) and not team.call(KEYS, 'find', 'second-team-key').get('artifacts')

    missing = os.path.join(team.files, 'no-such-folder', 'x.key')
    rc, out = team.cx('protection.key', 'team', 'second-team-key', '--holders+=ana-key', '--out=' + missing)
    assert rc != 0 and 'is not there' in out, out
    assert not team.call(KEYS, 'find', 'second-team-key').get('artifacts')


def test_at_the_console_the_place_of_the_recovery_copy_is_asked(team, monkeypatch):
    import builtins

    monkeypatch.setattr(team.cm.utils.sys, 'console_input', lambda: True)
    asked = []

    def answer(text):
        def typed(prompt = ''):
            asked.append(prompt)
            if isinstance(text, BaseException):
                raise text
            return text
        return typed

    def make(name, **more):
        return team.cm.access(dict({'category': KEYS, 'command': 'team', 'arg1': name, 'holders': ['ana-key'], 'con': True}, **more))

    # a place is typed (quotes and spaces around it are what a person types): the key goes there
    place = os.path.join(team.files, 'asked.vault')
    monkeypatch.setattr(builtins, 'input', answer('  "%s"  ' % place))
    r = make('asked-team-key')
    assert r['return'] == 0 and r['out'] == os.path.abspath(place) and len(asked) == 1 and 'recovery copy' in asked[0], r
    with open(place, encoding = 'utf-8') as f:
        assert len(f.readline().strip()) == 43

    # Enter alone: no copy is written, the key is made (it has a holder)
    monkeypatch.setattr(builtins, 'input', answer(''))
    r = make('quiet-team-key')
    assert r['return'] == 0 and r['out'] is None, r

    # the input ends, or Ctrl-C: nothing is made
    for end in (EOFError(), KeyboardInterrupt()):
        monkeypatch.setattr(builtins, 'input', answer(end))
        r = make('never-team-key')
        assert r['return'] > 0 and 'no place was given' in r['error'], r
        assert not team.call(KEYS, 'find', 'never-team-key').get('artifacts')

    # a place inside a repository, typed at the prompt, is refused like one given with --out
    monkeypatch.setattr(builtins, 'input', answer(os.path.join(team.path, 'repos', 'local', 'typed.key')))
    r = make('never-team-key')
    assert r['return'] > 0 and 'inside the repository' in r['error'], r

    # nothing is asked when --out says it, when the key comes from a vault's file, with -q, or without a console
    def never(prompt = ''):
        raise AssertionError('asked: ' + prompt)

    monkeypatch.setattr(builtins, 'input', never)
    assert make('said-team-key', out = os.path.join(team.files, 'said.vault'))['return'] == 0
    assert make('vault-team-key', key_file = team.vault)['return'] == 0
    assert make('q-team-key', quiet = True)['return'] == 0
    monkeypatch.setattr(team.cm.utils.sys, 'console_input', lambda: False)
    assert make('closed-team-key')['return'] == 0
