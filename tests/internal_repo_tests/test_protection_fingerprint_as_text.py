"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Tests of a fingerprint that a description says without quotes. The description of a key (its `_desc.yaml`) says the
fingerprint of its public half: twelve characters of 0-9 and a-f. The engine writes it in quotes where it is digits
alone. A hand that writes the file may leave the quotes out, and the value is read as a NUMBER then - twelve digits,
and in YAML also an octal number (a 0 first, no 8 and no 9) and a binary one (`0b` and ten digits). The engine
compares a fingerprint as the text that it is: the key is found by it, and what is sealed for the key opens.

Throwaway keys and made-up names only. Every test works in a cMeta home of its own under pytest's temporary folder:
the home in use is never read or written.

    python -m pytest test_protection_fingerprint_as_text.py -q -p no:cacheprovider
"""

import base64
import importlib.util
import json
import os
import re
import subprocess
import sys

import pytest
import yaml

import cmeta
from cmeta import CMeta

KEYS = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
VALUE = b'a made-up value of this test: 3f9a-55c1\n'
CLEAN = ('CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_PROTECTION_KEY',
         'CMETA_PROTECTION_IDENTITY', 'CMETA_PROTECTION_PASSPHRASE', 'CMETA_PROTECT_PROVIDER')

# twelve characters of a fingerprint that read as a number where they are written without quotes
DIGITS, OCTAL, BINARY = '466385891398', '012345670123', '0b1010101010'


def module():
    """The module of the category protection, as the engine's own code loads it."""
    base = os.environ.get('CMETA_INTERNAL_REPO_PATH') or os.path.join(os.path.dirname(os.path.abspath(cmeta.__file__)), 'internal-repo')
    spec = importlib.util.spec_from_file_location('protection_api_of_this_test', os.path.join(base, 'category', 'protection', 'api', 'v1.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Home:
    """A cMeta home of its own: commands as a person types them (cx) and calls of the same process (call)."""

    def __init__(self, path):
        self.path = str(path)
        self.files = os.path.join(self.path, 'files')
        os.makedirs(self.files)
        self.cm = CMeta(home = self.path)

    def cx(self, *args):
        e = {k: v for k, v in os.environ.items() if k not in CLEAN}
        e['CMETA_HOME'] = self.path
        p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                           stderr = subprocess.STDOUT, env = e, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace')

    def call(self, category, command, arg1 = None, **params):
        request = dict(dict({'con': False}, **params), category = category, command = command)
        if arg1 is not None:
            request['arg1'] = arg1
        return self.cm.access(request)

    def row(self, key):
        r = self.call(KEYS, 'status', key)
        assert r['return'] == 0, r
        return r['keys'][0]

    def file(self, name, data = None):
        p = os.path.join(self.files, name)
        if data is not None:
            with open(p, 'wb') as f:
                f.write(data)
        return p

    def key_with_this_pair(self, name, public, private, fingerprint_line):
        """A person's key without a passphrase whose description a hand wrote over: this public half, this private
        half, and the line of the fingerprint as given."""
        rc, out = self.cx('protection.key', 'person', name, '--who=a made-up machine', '--no_passphrase')
        assert rc == 0, out
        row = self.row(name)
        desc = os.path.join(row['path'], '_desc.yaml')
        with open(desc, encoding = 'utf-8') as f:
            text = f.read()
        assert text.count(row['public']) == 1 and len(re.findall(r'(?m)^public_fingerprint: .*$', text)) == 1, 'the set-up: the description of a key'
        text = text.replace(row['public'], base64.b64encode(public).decode())
        text = re.sub(r'(?m)^public_fingerprint: .*$', lambda m: fingerprint_line, text)
        with open(desc, 'w', encoding = 'utf-8', newline = '\n') as f:
            f.write(text)
        with open(os.path.join(row['path'], 'private.open'), 'wb') as f:
            f.write(base64.b64encode(private) + b'\n')
        return desc


@pytest.fixture()
def homes(tmp_path, monkeypatch):
    for var in CLEAN + ('CMETA_HOME',):
        monkeypatch.delenv(var, raising = False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    (tmp_path / 'home').mkdir()
    (tmp_path / 'other').mkdir()
    here = Home(tmp_path / 'home')
    rc, out = here.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    return here, Home(tmp_path / 'other')


def a_pair_whose_fingerprint_is_digits_alone(P):
    """A pair of halves whose public half has a fingerprint of twelve digits, the first one not 0: about one pair in
    three hundred. -> (public, private, the fingerprint)."""
    sodium = P.provider()
    for _ in range(200000):
        public, private = sodium.box_pair()
        mark = P.public_fingerprint(public)
        if re.fullmatch(r'[1-9][0-9]{11}', mark):
            return public, private, mark
    raise AssertionError('no pair with such a fingerprint in 200000 pairs')


############################################################ the comparison itself
@pytest.mark.parametrize('mark', [DIGITS, '100000000000', OCTAL, '000000000017', BINARY])
def test_a_fingerprint_is_the_said_one_where_the_description_reads_it_as_a_number(mark):
    P = module()
    said = yaml.safe_load(mark)
    assert type(said) is int, 'the set-up: without quotes this text reads as a number'
    assert P.same_fingerprint(mark, said) is True
    assert P.same_fingerprint(mark, said + 1) is False
    assert P.same_fingerprint(mark, mark) is True


def test_twelve_digits_in_a_description_written_as_json_are_the_same_fingerprint():
    P = module()
    said = json.loads('{"public_fingerprint": %s}' % DIGITS)['public_fingerprint']
    assert type(said) is int and P.same_fingerprint(DIGITS, said) is True


@pytest.mark.parametrize('mark, said', [
    (DIGITS, '466385891399'),                    # another text
    (DIGITS, 466385891399),                      # another number
    ('abc123abc123', 0),                         # a text that reads as no number
    (DIGITS, True), (DIGITS, 466385891398.0),    # not a whole number
    ('000000000001', True),                      # (without quotes this text reads as the number 1, and True counts as 1)
    (DIGITS, None), (None, None), (None, 466385891398),
    ('46638589139', 46638589139),                # eleven characters: no fingerprint
    (466385891398, 466385891398),                # the mark itself is always a text
    (' 466385891398', 466385891398), ('466385891398\n', 466385891398),
])
def test_what_is_not_the_said_fingerprint(mark, said):
    assert module().same_fingerprint(mark, said) is False


############################################################ through the commands: the same key under another name
@pytest.mark.parametrize('quotes', ['as the engine writes it', 'left out by a hand'])
def test_a_key_whose_description_says_its_fingerprint_without_quotes_opens_what_is_sealed_for_it(homes, quotes):
    """A file is sealed for a machine's key. On another machine the same key is kept under another name and UID: it
    is found there by the fingerprint of its public half, which the description of the key says. The fingerprint is
    twelve digits here, and a hand wrote the description - with the quotes, and without them."""
    P = module()
    here, other = homes
    public, private, mark = a_pair_whose_fingerprint_is_digits_alone(P)

    here.key_with_this_pair('a-machine-key', public, private, "public_fingerprint: '%s'" % mark)
    plain, sealed = here.file('mailbox.plain', VALUE), here.file('mailbox.fpk')
    r = here.call(PROTECTION, 'encode', plain, arg2 = sealed, force = True, **{'for': ['a-machine-key']})
    assert r['return'] == 0, r

    line = "public_fingerprint: '%s'" % mark if quotes == 'as the engine writes it' else 'public_fingerprint: ' + mark
    desc = other.key_with_this_pair('the-same-key-under-another-name', public, private, line)
    with open(desc, encoding = 'utf-8') as f:
        said = yaml.safe_load(f)['public_fingerprint']
    assert type(said) is (str if quotes == 'as the engine writes it' else int), 'the set-up: how the description reads the value'
    assert here.row('a-machine-key')['name'].rsplit(',', 1)[1] != other.row('the-same-key-under-another-name')['name'].rsplit(',', 1)[1], \
        'the set-up: another UID, so the key is found by its fingerprint'

    with open(sealed, 'rb') as f:
        there = other.file('mailbox.fpk', f.read())
    got = {}
    r = other.call(PROTECTION, 'open', there, into = got, unattended = True)
    assert r['return'] == 0 and got.get('content') == VALUE and r['with'].startswith('the-same-key-under-another-name,'), r


############################################################ a team's key: the fingerprint of the key itself
def a_key_whose_fingerprint_is_digits_alone(P):
    for _ in range(200000):
        key = P.new_key()
        mark = P.fingerprint(key)
        if re.fullmatch(r'[1-9][0-9]{11}', mark):
            return key, mark
    raise AssertionError('no key with such a fingerprint in 200000 keys')


@pytest.mark.parametrize('quotes', ['as the engine writes it', 'left out by a hand'])
def test_a_teams_key_whose_description_says_its_fingerprint_without_quotes_opens_for_its_holder(homes, quotes):
    """The description of a team's key says the fingerprint of the key, and the copy that a holder opens is checked
    against it. The fingerprint is twelve digits here; a hand wrote the line over - with the quotes, and without."""
    P = module()
    here, _ = homes
    key, mark = a_key_whose_fingerprint_is_digits_alone(P)
    key_file = here.file('team.key', (key + '\n').encode())

    rc, out = here.cx('protection.key', 'person', 'a-holder', '--who=a made-up machine', '--no_passphrase')
    assert rc == 0, out
    r = here.call(KEYS, 'team', 'a-team', holders = ['a-holder'], team = 'made-up administrators', key_file = key_file)
    assert r['return'] == 0, r
    os.remove(key_file)

    desc = os.path.join(here.row('a-team')['path'], '_desc.yaml')
    with open(desc, encoding = 'utf-8') as f:
        text = f.read()
    assert len(re.findall(r'(?m)^fingerprint: .*$', text)) == 1, 'the set-up: the description of a team\'s key says the fingerprint of the key'
    line = "fingerprint: '%s'" % mark if quotes == 'as the engine writes it' else 'fingerprint: ' + mark
    with open(desc, 'w', encoding = 'utf-8', newline = '\n') as f:
        f.write(re.sub(r'(?m)^fingerprint: .*$', lambda m: line, text))
    with open(desc, encoding = 'utf-8') as f:
        said = yaml.safe_load(f)['fingerprint']
    assert type(said) is (str if quotes == 'as the engine writes it' else int), 'the set-up: how the description reads the value'

    got = {}
    r = here.call(KEYS, 'open', 'a-team', identity = 'a-holder', into = got)
    the_key_itself = got.get('key') == key
    assert r['return'] == 0 and the_key_itself, {k: v for k, v in r.items() if k != 'key'}


############################################################ the copy that is kept for a key, among the readers of a file
class _OnlyNames:
    """What the function below asks of the category that it is a method of: how a name is split."""
    class cm:
        class utils:
            class names:
                @staticmethod
                def split_cmeta_name(name):
                    alias, _, uid = str(name or '').rpartition(',')
                    return (alias, uid) if alias else (uid, '')


@pytest.mark.parametrize('kind', ['person', 'team'])
@pytest.mark.parametrize('mark', [DIGITS, OCTAL, BINARY, 'abcdefabcdef'])
def test_the_copy_kept_for_a_key_is_found_by_its_fingerprint_as_a_description_reads_it_for_a_person_and_for_a_team(mark, kind):
    """The readers of a sealed file say the fingerprint of each key as a text (the engine wrote them). The same key
    recorded under another UID is found among them by the fingerprint that ITS description says - a number where a
    hand left the quotes out: for a person's key and for a team's key alike. No other reader is taken for it: not
    one of the other kind, and not one whose fingerprint is another."""
    P = module()
    readers = [{'key': 'somebody-else,aaaaaaaaaaaaaaa1', 'kind': kind, 'public_fingerprint': '0123456789ab'},
               {'key': 'a-made-up-key,aaaaaaaaaaaaaaa2', 'kind': kind, 'public_fingerprint': mark}]
    said = yaml.safe_load('public_fingerprint: %s' % mark)['public_fingerprint']
    assert type(said) is (str if mark == 'abcdefabcdef' else int), 'the set-up: how a description without quotes reads the value'
    under_another_uid = 'bbbbbbbbbbbbbbb9'
    assert P.Category._copy_of(_OnlyNames, readers, under_another_uid, said, (kind,)) is readers[1]
    assert P.Category._copy_of(_OnlyNames, readers, under_another_uid, said, ('team' if kind == 'person' else 'person',)) is None
    another = said + 1 if type(said) is int else mark[:-1] + '0'
    assert P.Category._copy_of(_OnlyNames, readers, under_another_uid, another, (kind,)) is None
