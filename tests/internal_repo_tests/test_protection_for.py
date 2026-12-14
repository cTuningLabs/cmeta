"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Tests of files sealed FOR keys (cx protection encode --for=<a person's or a team's key>, decode by a holder,
cx protection.key team --public), through the command line as a person types it and through cm.access as a page or a
task calls it. Throwaway keys and made-up names only. Every test works in a cMeta home of its own under pytest's
temporary folder: the home in use is never read or written.

    python -m pytest test_protection_for.py -q -p no:cacheprovider
"""

import base64
import hashlib
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys

import pytest
import yaml

import cmeta
from cmeta import CMeta

KEYS = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
MAGIC = b'CMLOCK1\n'
GENERATED = re.compile(r'^[A-Za-z0-9_-]{43}$')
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

    def file(self, name, data = None):
        p = os.path.join(self.files, name)
        if data is not None:
            with open(p, 'wb') as f:
                f.write(data)
        return p

    def desc(self, key):
        r = self.call(KEYS, 'find', key)
        assert r['return'] == 0 and len(r['artifacts']) == 1, r
        with open(os.path.join(r['artifacts'][0]['path'], '_desc.yaml'), encoding = 'utf-8') as f:
            return r['artifacts'][0]['path'], yaml.safe_load(f)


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


def _api():
    """The functions of the category, as code of the same process reaches them."""
    path = os.path.join(os.path.dirname(cmeta.__file__), 'internal-repo', 'category', 'protection', 'api', 'v1.py')
    spec = importlib.util.spec_from_file_location('protection_api_under_test_for', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
    """Ana (a passphrase) holds a team's key, whose key is also in a vault's file; Ben and Eva (no passphrase) hold
    nothing; a made-up file to seal."""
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
    home.data = b'a made-up line\n' * 400 + os.urandom(300000)
    home.plain = home.file('notes.bin', home.data)
    home.sealed = home.plain + '.fpk'
    home.ana = ['--identity=ana-key', '--passphrase_file=' + home.phrase]
    return home


def leftovers(home):
    return [n for n in os.listdir(home.files) if '.tmp-' in n]


############################################################ sealed for a team, for a person, for several
def test_a_file_is_sealed_for_a_team_without_any_secret_and_opens_for_a_holder(team):
    # nothing says who I am, no passphrase is anywhere, the input is closed: sealing needs public halves alone
    rc, out = team.cx('protection', 'encode', team.plain, '--for=example-team-key')
    assert rc == 0 and 'nothing secret was needed' in out and 'for example-team-key,' in out, out
    assert read(team.plain) == team.data                                     # the file itself stays

    blob = read(team.sealed)
    d, start = described(blob)
    assert d['format'] == 1 and d['content'] == {'name': 'notes.bin', 'kind': 'file', 'bytes': len(team.data)}
    assert [(h['key'].split(',')[0], h['kind'], h['who']) for h in d['holders']] == [('example-team-key', 'team', 'An example')]
    assert len(base64.b64decode(d['holders'][0]['box'])) == 43 + 48          # the file's own key, sealed for the team's public half
    assert blob[start:start + 4] == b'PF2\0' and team.key.encode() not in blob and b'a made-up line' not in blob

    back = team.file('back.bin')
    rc, out = team.cx('protection', 'decode', team.sealed, back, *team.ana)
    assert rc == 0 and read(back) == team.data and 'opened by ana-key,' in out, out

    # the default name, and a person who holds no copy of the team's key: said before anything is asked
    os.remove(team.plain)
    rc, out = team.cx('protection', 'decode', team.sealed, *team.ana)
    assert rc == 0 and read(team.plain) == team.data, out
    rc, out = team.cx('protection', 'decode', team.sealed, back + '2', '--identity=ben-key')
    assert rc != 0 and 'not sealed for ben-key,' in out and 'It opens with: example-team-key,' in out and not os.path.exists(back + '2'), out


def test_a_file_sealed_for_a_person_opens_with_that_persons_key_alone(team):
    rc, out = team.cx('protection', 'encode', team.plain, '--for=ben-key')
    assert rc == 0, out
    back = team.file('back.bin')
    rc, out = team.cx('protection', 'decode', team.sealed, back, '--identity=ben-key')
    assert rc == 0 and read(back) == team.data and 'with ben-key,' in out, out

    rc, out = team.cx('protection', 'decode', team.sealed, back + '2', *team.ana)
    assert rc != 0 and 'not sealed for ana-key,' in out and not os.path.exists(back + '2'), out

    # for a person with a passphrase: asked for by name, never waited for; a wrong one; then the right one
    sealed = team.file('for-ana.fpk')
    assert team.cx('protection', 'encode', team.plain, sealed, '--for=ana-key')[0] == 0
    rc, out = team.cx('protection', 'decode', sealed, back + '3', '--identity=ana-key')
    assert rc != 0 and 'passphrase' in out and 'Traceback' not in out and not os.path.exists(back + '3'), out
    rc, out = team.cx('protection', 'decode', sealed, back + '3', '--identity=ana-key', '--passphrase_file=' + team.text('wrong.phrase', 'not the phrase'))
    assert rc != 0 and 'wrong passphrase' in out and not os.path.exists(back + '3'), out
    rc, out = team.cx('protection', 'decode', sealed, back + '3', '--identity=ana-key', env = {'CMETA_PROTECTION_PASSPHRASE': 'a made-up phrase for ana'})
    assert rc == 0 and read(back + '3') == team.data, out


def test_several_readers_and_a_member_who_joined_later(team):
    rc, out = team.cx('protection', 'encode', team.plain, '--for=example-team-key', '--for+=eva-key', '--for+=example-team-key')
    assert rc == 0, out
    d, _ = described(read(team.sealed))
    assert [h['key'].split(',')[0] for h in d['holders']] == ['example-team-key', 'eva-key']        # a reader named twice is one reader
    assert d['for']['key'].startswith('example-team-key,') and d['for']['kind'] == 'team'

    back = team.file('back.bin')
    rc, out = team.cx('protection', 'decode', team.sealed, back, '--identity=eva-key')
    assert rc == 0 and read(back) == team.data and 'with eva-key,' in out, out
    rc, out = team.cx('protection', 'decode', team.sealed, back + '2', *team.ana)
    assert rc == 0 and read(back + '2') == team.data, out

    # Ben was no holder when the file was sealed: the file is not written again, he is given the team's key
    rc, out = team.cx('protection', 'decode', team.sealed, back + '3', '--identity=ben-key')
    assert rc != 0 and not os.path.exists(back + '3')
    before = read(team.sealed)
    rc, out = team.cx('protection.key', 'give', 'example-team-key', 'ben-key', *team.ana)
    assert rc == 0, out
    rc, out = team.cx('protection', 'decode', team.sealed, back + '3', '--identity=ben-key')
    assert rc == 0 and read(back + '3') == team.data and read(team.sealed) == before, out

    # and taken away again, it no longer opens for him here
    assert team.cx('protection.key', 'take', 'example-team-key', 'ben-key')[0] == 0
    rc, out = team.cx('protection', 'decode', team.sealed, back + '4', '--identity=ben-key')
    assert rc != 0 and not os.path.exists(back + '4')


def test_the_team_named_and_the_vaults_copy(team):
    assert team.cx('protection', 'encode', team.plain, '--for=example-team-key')[0] == 0
    back = team.file('back.bin')

    rc, out = team.cx('protection', 'decode', team.sealed, back, '--key=example-team-key', *team.ana)
    assert rc == 0 and read(back) == team.data, out
    rc, out = team.cx('protection', 'decode', team.sealed, back + '2', '--key_file=' + team.vault)
    assert rc == 0 and read(back + '2') == team.data and 'the team\'s key from the file' in out, out
    rc, out = team.cx('protection', 'decode', team.sealed, back + '3', '--key_env=TEAM_KEY_OF_MINE', env = {'TEAM_KEY_OF_MINE': team.key})
    assert rc == 0 and read(back + '3') == team.data, out

    # another team's key, a typed text, a person's key named as the team, a team the file is not sealed for, a place
    assert team.cx('protection.key', 'team', 'other-team-key', '--holders+=ana-key', '--out=' + team.file('other.vault'))[0] == 0
    for words, said in ((['--key_file=' + team.file('other.vault')], 'not a key this file is sealed for'),
                        (['--key_file=' + team.text('typed.key', 'a typed pass phrase')], 'not a team\'s key'),
                        (['--key=ana-key'] + team.ana, 'is a person\'s key'),
                        (['--key=other-team-key'] + team.ana, 'not sealed for other-team-key,'),
                        (['--key=no-such-key'] + team.ana, 'no key "no-such-key" is here'),
                        (['--place=somewhere'] + team.ana, 'sealed for readers')):
        rc, out = team.cx('protection', 'decode', team.sealed, back + '4', *words)
        assert rc != 0 and said in out and not os.path.exists(back + '4') and 'Traceback' not in out, out

    # the variable of a key given directly is not a reader's key by itself: who I am opens such a file
    rc, out = team.cx('protection', 'decode', team.sealed, back + '4', env = {'CMETA_PROTECTION_KEY': team.key})
    assert rc != 0 and 'which person\'s key opens it' in out and not os.path.exists(back + '4'), out


def test_who_i_am_is_never_guessed(team):
    assert team.cx('protection', 'encode', team.plain, '--for=example-team-key')[0] == 0
    back = team.file('back.bin')

    rc, out = team.cx('protection', 'decode', team.sealed, back, '--passphrase_file=' + team.phrase)
    assert rc != 0 and 'which person\'s key opens it' in out and 'ana-key,' in out and 'ben-key,' in out and not os.path.exists(back), out

    rc, out = team.cx('protection', 'decode', team.sealed, back, '--passphrase_file=' + team.phrase, env = {'CMETA_PROTECTION_IDENTITY': 'ana-key'})
    assert rc == 0 and read(back) == team.data, out

    assert team.cx('protection.key', 'identity', 'ana-key')[0] == 0
    rc, out = team.cx('protection', 'decode', team.sealed, back + '2', '--passphrase_file=' + team.phrase)
    assert rc == 0 and read(back + '2') == team.data, out

    for words, said in ((['--identity=nobody-key'], 'no key "nobody-key" is here'), (['--identity=example-team-key'], 'is a team\'s key')):
        rc, out = team.cx('protection', 'decode', team.sealed, back + '3', *words)
        assert rc != 0 and said in out and not os.path.exists(back + '3'), out


############################################################ what is refused when a file is sealed
def test_what_encode_refuses_with_for(team):
    def made():
        return sorted(n for n in os.listdir(team.files) if n.endswith('.fpk') or '.tmp-' in n)

    for words, said in ((['--for='], 'for whom?'),
                        (['--for'], 'for whom?'),
                        (['--for=no-such-key'], 'no key "no-such-key" is here'),
                        (['--for=example-team-key', '--for+=no-such-key'], 'no key "no-such-key" is here'),
                        (['--for=example-team-key', '--key=example-team-key'], 'no key is given with it'),
                        (['--for=example-team-key', '--key_file=' + team.vault], 'no key is given with it'),
                        (['--for=example-team-key', '--key_env=SOME_NAME'], 'no key is given with it'),
                        (['--for=example-team-key', '--place=somewhere'], 'no key is given with it'),
                        (['--for=example-team-key', '--four=x'], 'takes no --four')):
        rc, out = team.cx('protection', 'encode', team.plain, *words)
        assert rc != 0 and said in out and 'Traceback' not in out, out
        assert made() == [], (words, made())

    # an empty key seals nothing (as before), also on a machine that knows keys to seal for
    rc, out = team.cx('protection', 'encode', team.plain, '--key_file=' + team.text('empty.key', ''))
    assert rc != 0 and 'empty' in out and made() == [], out

    rc, out = team.cx('protection', 'encode', team.file('not-there.bin'), '--for=example-team-key')
    assert rc != 0 and 'no such file' in out

    r = team.call(PROTECTION, 'encode', team.plain, **{'for': []})
    assert r['return'] > 0 and 'for whom?' in r['error']
    r = team.call(PROTECTION, 'encode', team.plain, **{'for': ['example-team-key', '']})
    assert r['return'] > 0 and 'for whom?' in r['error'] and made() == []

    # below the commands: nothing is sealed for nobody, or for a half that is not one
    P = _api()
    for readers in ([], None, [{'key': 'someone', 'kind': 'person', 'public': b'short'}], [{'key': ' ', 'kind': 'person', 'public': os.urandom(32)}]):
        with pytest.raises(P.Refused):
            P.seal_for_file(team.plain, team.sealed, readers)
        assert made() == []


def test_an_output_that_is_there_is_never_replaced_without_force(team):
    assert team.cx('protection', 'encode', team.plain, '--for=example-team-key')[0] == 0
    first = read(team.sealed)

    rc, out = team.cx('protection', 'encode', team.plain, '--for=example-team-key')
    assert rc != 0 and 'there already' in out and read(team.sealed) == first, out
    rc, out = team.cx('protection', 'encode', team.plain, '--for=example-team-key', '-f')
    assert rc == 0 and read(team.sealed) != first, out                      # a new key of its own: other bytes
    rc, out = team.cx('protection', 'encode', team.plain, '--for=ben-key', '--force')
    assert rc == 0, out

    back = team.file('back.bin', b'what was there')
    rc, out = team.cx('protection', 'decode', team.sealed, back, '--identity=ben-key')
    assert rc != 0 and 'there already' in out and read(back) == b'what was there', out

    # it is said before a passphrase is asked for: none was given here, and the answer is still about the file
    assert team.cx('protection', 'encode', team.plain, team.file('for-ana.fpk'), '--for=ana-key')[0] == 0
    rc, out = team.cx('protection', 'decode', team.file('for-ana.fpk'), back, '--identity=ana-key')
    assert rc != 0 and 'there already' in out and 'passphrase' not in out, out

    rc, out = team.cx('protection', 'decode', team.sealed, back, '--identity=ben-key', '-f')
    assert rc == 0 and read(back) == team.data, out
    assert leftovers(team) == []


def test_a_cut_or_changed_file_is_refused_and_leaves_what_was_there(team):
    assert team.cx('protection', 'encode', team.plain, '--for=example-team-key', '--for+=ben-key')[0] == 0
    whole = read(team.sealed)
    d, start = described(whole)
    back = team.file('back.bin', b'what was there')

    assert team.cx('protection', 'encode', team.file('other.bin', b'another made-up file\n'), '--for=ben-key')[0] == 0
    foreign = described(read(team.file('other.bin.fpk')))[0]['holders'][0]['box']

    def holders(change):
        rows = [dict(h) for h in d['holders']]
        change(rows)
        return with_description(whole, dict(d, holders = rows))

    cases = {
        'cut in the description': whole[:40],
        'cut at the end of the description': whole[:start - 2],
        'cut in the content': whole[:start + 1000],
        'cut by the last bytes': whole[:-3],
        'bytes after the end': whole + b'x',
        'a changed byte of the content': whole[:start + 500] + bytes([whole[start + 500] ^ 1]) + whole[start + 501:],
        'a changed byte of the header inside': whole[:start + 9] + bytes([whole[start + 9] ^ 1]) + whole[start + 10:],
        'a description that asks for too much': whole[:8] + struct.pack('>I', 1 << 31) + whole[12:],
        'a description that is not JSON': whole[:12] + b'{' * (start - 12) + whole[start:],
        'a description of lists inside lists': MAGIC + struct.pack('>I', 200000) + b'[' * 200000 + whole[start:],
        'another format': with_description(whole, dict(d, format = 2)),
        'the copy of another file\'s key': holders(lambda rows: rows[1].update(box = foreign)),
        'a changed copy': holders(lambda rows: rows[1].update(box = base64.b64encode(os.urandom(91)).decode())),
        'a copy that is no base64': holders(lambda rows: rows[1].update(box = '***')),
        'no copy for this reader': holders(lambda rows: rows.pop(1)),
        'another fingerprint of the file\'s key': with_description(whole, dict(d, key_fingerprint = '0' * 12)),
    }
    for what, blob in cases.items():
        with open(team.sealed, 'wb') as f:
            f.write(blob)
        rc, out = team.cx('protection', 'decode', team.sealed, back, '--identity=ben-key', '-f')
        assert rc != 0 and 'Traceback' not in out, (what, out)
        assert read(back) == b'what was there' and leftovers(team) == [], what

    # a description may be changed where it carries no key (it is no secret and it is not signed): the content,
    # which the key guards whole, still opens as it was sealed
    with open(team.sealed, 'wb') as f:
        f.write(with_description(whole, dict(d, content = {'name': 'something else'})))
    rc, out = team.cx('protection', 'decode', team.sealed, back, '--identity=ben-key', '-f')
    assert rc == 0 and read(back) == team.data, out


############################################################ a team's public half
def test_the_public_half_of_a_teams_key_is_shown(team):
    path, d = team.desc('example-team-key')
    public = base64.b64decode(d['public'])
    assert len(public) == 32 and d['public_fingerprint'] == hashlib.sha256(public).hexdigest()[:12]

    # the one rule of a team's pair: the private half is BLAKE2b of the key with this person string, the public half
    # comes from the private one - the same wherever a team's key is kept
    P = _api()
    private = hashlib.blake2b(team.key.encode('ascii'), digest_size = 32, person = b'cmeta-team-box-1').digest()
    assert P.team_pair(P.provider(), team.key) == (public, private) and P.provider().box_public(private) == public

    r = team.call(KEYS, 'team', 'example-team-key', public = True)
    assert r['return'] == 0 and r['public'] == d['public'] and r['recorded'] is False
    assert not any(isinstance(v, str) and GENERATED.match(v) for v in r.values())
    rc, out = team.cx('protection.key', 'team', 'example-team-key', '--public')
    assert rc == 0 and d['public'] in out.splitlines() and team.key not in out, out
    rc, out = team.cx('protection.key', 'status', 'example-team-key')
    assert rc == 0 and 'public: ' + d['public'] in out and 'public fingerprint ' + d['public_fingerprint'] in out, out

    for words, said in ((['no-such-team', '--public'], 'no key "no-such-team" is here'),
                        (['ana-key', '--public'], 'a team\'s key is needed'),
                        (['example-team-key', '--public', '--holders+=ben-key'], '--public alone'),
                        (['half-team', '--public=not-a-half'], '32 bytes'),
                        (['half-team', '--public=' + d['public'], '--holders+=ben-key'], 'nobody gets a copy')):
        rc, out = team.cx('protection.key', 'team', *words)
        assert rc != 0 and said in out and 'Traceback' not in out, out
    assert team.call(KEYS, 'find', 'half-team').get('artifacts', []) == []


def test_a_teams_key_made_before_gets_its_public_half_from_a_holder(team):
    """A team's key made by cMeta 0.46 / 0.47 has no public half in its description: nothing is sealed for it - and
    nothing is guessed - until a holder opens the key once."""
    path, d = team.desc('example-team-key')
    older = {k: v for k, v in d.items() if k not in ('public', 'public_fingerprint')}
    with open(os.path.join(path, '_desc.yaml'), 'w', encoding = 'utf-8', newline = '\n') as f:
        yaml.safe_dump(older, f, sort_keys = False)

    rc, out = team.cx('protection', 'encode', team.plain, '--for=example-team-key')
    assert rc != 0 and 'no public half recorded yet' in out and '--public' in out and not os.path.exists(team.sealed), out
    rc, out = team.cx('protection.key', 'status')
    assert rc == 0 and 'public half: not recorded yet' in out, out

    # the key still seals and opens as it did (--key), and its holder still opens it
    rc, out = team.cx('protection', 'encode', team.plain, team.file('direct.fpk'), '--key=example-team-key', *team.ana)
    assert rc == 0, out

    rc, out = team.cx('protection.key', 'team', 'example-team-key', '--public', '--identity=ben-key')
    assert rc != 0 and 'holds no copy' in out
    rc, out = team.cx('protection.key', 'team', 'example-team-key', '--public', '--identity=ana-key')
    assert rc != 0 and 'passphrase' in out and 'Traceback' not in out                  # never waited for
    rc, out = team.cx('protection.key', 'team', 'example-team-key', '--public', *team.ana)
    assert rc == 0 and d['public'] in out.splitlines() and 'written into its description' in out and team.key not in out, out
    assert team.desc('example-team-key')[1]['public'] == d['public']

    rc, out = team.cx('protection', 'encode', team.plain, '--for=example-team-key')
    assert rc == 0, out
    rc, out = team.cx('protection', 'decode', team.sealed, team.file('back.bin'), *team.ana)
    assert rc == 0 and read(team.file('back.bin')) == team.data, out


def test_a_machine_that_holds_public_halves_alone_seals_and_cannot_open(team, tmp_path):
    """The laptop, or the machine of an import: it knows the team by its public half and holds no key at all."""
    _, d = team.desc('example-team-key')
    uid = team.call(KEYS, 'find', 'example-team-key')['artifacts'][0]['cmeta']['artifact']

    (tmp_path / 'laptop').mkdir()
    laptop = Home(tmp_path / 'laptop')
    # once under its own name and UID (as a person's public half is registered), once under a name of the laptop's own
    rc, out = laptop.cx('protection.key', 'team', 'example-team-key,' + uid, '--public=' + d['public'], '--team=An example')
    assert rc == 0 and 'not on this machine' in out, out
    rc, out = laptop.cx('protection.key', 'team', 'the-same-team-under-another-name', '--public=' + d['public'])
    assert rc == 0, out
    rc, out = laptop.cx('protection.key', 'status')
    assert rc == 0 and out.count('its public half alone') == 2, out

    plain = laptop.file('report.txt', team.data)
    one, two = laptop.file('one.fpk'), laptop.file('two.fpk')
    rc, out = laptop.cx('protection', 'encode', plain, one, '--for=example-team-key')
    assert rc == 0, out
    rc, out = laptop.cx('protection', 'encode', plain, two, '--for=the-same-team-under-another-name')
    assert rc == 0, out

    # the laptop cannot open what it sealed: it has no person's key, and no team's key
    rc, out = laptop.cx('protection', 'decode', one, laptop.file('back.txt'))
    assert rc != 0 and 'No person\'s key with a private half is on this machine' in out and not os.path.exists(laptop.file('back.txt')), out
    assert laptop.cx('protection.key', 'person', 'someone-key', '--no_passphrase')[0] == 0
    for words, said in ((['--identity=someone-key'], 'not sealed for someone-key,'),
                        (['--identity=someone-key', '--key=example-team-key'], 'only the public half of that team')):
        rc, out = laptop.cx('protection', 'decode', one, laptop.file('back.txt'), *words)
        assert rc != 0 and said in out and not os.path.exists(laptop.file('back.txt')), out

    # where the team's key is, both open: by the key's UID, and by the fingerprint of its public half
    for sealed in (one, two):
        back = team.file('back-' + os.path.basename(sealed))
        rc, out = team.cx('protection', 'decode', sealed, back, *team.ana)
        assert rc == 0 and read(back) == team.data, out


############################################################ what a sealed file says, what is never printed
def test_info_names_the_readers_without_any_key_and_without_libsodium(team):
    assert team.cx('protection', 'encode', team.plain, '--for=example-team-key', '--for+=ben-key')[0] == 0

    fake = team.text('not-a-library.bin', 'this is not a library')
    rc, out = team.cx('protection', 'info', team.sealed, env = {'CMETA_PROTECT_PROVIDER': 'ctypes', 'CMETA_LIBSODIUM': fake})
    assert rc == 0 and 'sealed for readers' in out and 'example-team-key,' in out and 'ben-key,' in out and 'An example' in out, out
    assert '%d bytes of content' % len(team.data) in out and 'notes.bin' in out

    r = team.call(PROTECTION, 'info', team.sealed)
    assert r['return'] == 0 and r['readers_inside'] is True and r['plain_bytes'] == len(team.data) and r['low_cost'] and r['known']
    assert [(x['key'].split(',')[0], x['kind']) for x in r['for']] == [('example-team-key', 'team'), ('ben-key', 'person')]
    assert not any('box' in x for x in r['for'])

    # a file sealed with a key given directly says nothing of readers, as before
    assert team.cx('protection', 'encode', team.plain, team.file('direct.fpk'), '--key_file=' + team.vault)[0] == 0
    r = team.call(PROTECTION, 'info', team.file('direct.fpk'))
    assert r['return'] == 0 and 'readers_inside' not in r and r['plain_bytes'] == len(team.data)

    # what a description says is shown as text: nothing that a console would take for a command
    whole = read(team.sealed)
    d, _ = described(whole)
    d['holders'][0]['key'] = 'a-key\x1b[2J\r\nwith-a-line'
    with open(team.sealed, 'wb') as f:
        f.write(with_description(whole, d))
    rc, out = team.cx('protection', 'info', team.sealed)
    assert rc == 0 and '\x1b' not in out and 'a-key?[2J??with-a-line' in out, out
    rc, out = team.cx('protection', 'decode', team.sealed, team.file('back.bin'), '--identity=eva-key')
    assert rc != 0 and '\x1b' not in out and 'a-key?[2J??with-a-line' in out, out


def test_no_command_prints_a_key_and_no_answer_holds_one(team):
    printed = ''
    for words in (['protection', 'encode', team.plain, '--for=example-team-key', '--for+=ben-key'],
                  ['protection', 'encode', team.plain, team.file('j.fpk'), '--for=example-team-key', '-j'],
                  ['protection', 'info', team.sealed], ['protection', 'info', team.sealed, '-j'],
                  ['protection', 'decode', team.sealed, team.file('b1')] + team.ana,
                  ['protection', 'decode', team.sealed, team.file('b2'), '-j'] + team.ana,
                  ['protection', 'decode', team.sealed, team.file('b3'), '--key_file=' + team.vault, '-j'],
                  ['protection', 'decode', team.sealed, team.file('b4'), '--identity=ben-key', '-j'],
                  ['protection.key', 'team', 'example-team-key', '--public'], ['protection.key', 'team', 'example-team-key', '--public', '-j'],
                  ['protection.key', 'status'], ['protection.key', 'status', 'example-team-key']):
        rc, out = team.cx(*words)
        assert rc == 0, out
        printed += out
    assert team.key not in printed and 'Traceback' not in printed
    assert not re.search(r'(?<![A-Za-z0-9_+/=-])[A-Za-z0-9_-]{43}(?![A-Za-z0-9_+/=-])', printed)      # nor any other key: the file's own

    # the answers of the same process: the file's own key is in none of them
    for r in (team.call(PROTECTION, 'decode', team.sealed, team.file('b5'), identity = 'ben-key'),
              team.call(PROTECTION, 'encode', team.plain, team.file('k.fpk'), **{'for': 'ben-key'}),
              team.call(PROTECTION, 'info', team.sealed)):
        assert r['return'] == 0 and not any(isinstance(v, str) and GENERATED.match(v) for v in r.values()), r


############################################################ from Python; the form that the task lock-file writes
def test_the_commands_and_the_functions_from_python(team):
    r = team.call(PROTECTION, 'encode', team.plain, **{'for': ['example-team-key', 'ben-key']})
    assert r['return'] == 0 and r['file'] == team.sealed and r['plain_bytes'] == len(team.data) and len(r['for']) == 2, r

    back = team.file('back.bin')
    r = team.call(PROTECTION, 'decode', team.sealed, back, identity = 'ana-key', passphrase_file = team.phrase)
    assert r['return'] == 0 and read(back) == team.data and r['with'].startswith('example-team-key,') and 'opened by ana-key,' in r['with'], r
    r = team.call(PROTECTION, 'decode', team.sealed, back + '2', identity = 'eva-key')
    assert r['return'] > 0 and 'not sealed for eva-key,' in r['error'] and not os.path.exists(back + '2')

    # code of the same process: the functions of the category, a stream at a time
    P = _api()
    sodium = P.provider()
    public, private = P.team_pair(sodium, team.key)
    with open(team.sealed, 'rb') as f:
        d, start = P.read_readers(f.read)
        key = P.reader_key(d, d['holders'][0], public, private, sodium)
        out = bytearray()
        assert P.open_stream(f.read, out.extend, key, None, sodium) == len(team.data) and bytes(out) == team.data
    with pytest.raises(P.Refused):
        P.reader_key(d, d['holders'][1], public, private, sodium)           # the copy kept for another reader
    with pytest.raises(P.Refused):
        P.team_pair(sodium, 'a typed pass phrase')


def test_a_file_in_the_form_the_task_lock_file_writes_opens_here(team):
    """One form for both: the description that the task lock-file of cMeta AOps writes names persons and gives them
    no kind. Such a file opens with `cx protection decode`, whatever its name ends with."""
    assert team.cx('protection', 'encode', team.plain, '--for=ben-key', '--for+=ana-key')[0] == 0
    whole = read(team.sealed)
    d, _ = described(whole)
    as_lock_file = dict(d, holders = [{k: v for k, v in h.items() if k != 'kind'} for h in d['holders']],
                        **{'for': {'key': d['holders'][0]['key'], 'kind': 'person', 'team': ''}})
    locked = team.file('notes.bin.locked', with_description(whole, as_lock_file))

    rc, out = team.cx('protection', 'decode', locked, '--identity=ben-key', '-f')
    assert rc == 0 and read(team.plain) == team.data, out                    # the name: notes.bin.locked -> notes.bin
    rc, out = team.cx('protection', 'decode', locked, team.file('back.bin'), *team.ana)
    assert rc == 0 and read(team.file('back.bin')) == team.data, out
    rc, out = team.cx('protection', 'decode', locked, team.file('back2.bin'), '--identity=eva-key')
    assert rc != 0 and 'not sealed for eva-key,' in out
    rc, out = team.cx('protection', 'info', locked)
    assert rc == 0 and 'ben-key,' in out and '(person' in out, out


def test_without_libsodium_a_command_says_what_gives_one(team):
    fake = team.text('not-a-library.bin', 'this is not a library')
    env = {'CMETA_PROTECT_PROVIDER': 'ctypes', 'CMETA_LIBSODIUM': fake}
    rc, out = team.cx('protection', 'encode', team.plain, '--for=ben-key', env = env)
    assert rc != 0 and 'libsodium' in out and 'Traceback' not in out and not os.path.exists(team.sealed), out
    assert team.cx('protection', 'encode', team.plain, '--for=ben-key')[0] == 0
    rc, out = team.cx('protection', 'decode', team.sealed, team.file('back.bin'), '--identity=ben-key', env = env)
    assert rc != 0 and 'libsodium' in out and 'Traceback' not in out and not os.path.exists(team.file('back.bin')), out
