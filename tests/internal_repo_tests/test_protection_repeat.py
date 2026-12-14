"""
Tests of the tries of a passphrase typed at the console (2026-12-15, the owner's word): a passphrase that does not
open a person's key is asked again, --repeat times in all (3 by default), for the key itself, a team's key it opens
and a file sealed for it; a passphrase from a file or a variable is tried once (it would say the same again); a new
passphrase refused at the console (the two differ, too short) is asked again too. And a key made at the console of
Windows by cMeta 0.43 until 2026-12-15 with the letter à in its passphrase (à and the key after it were left out) still
opens with what is typed today, with a warning. The console is played by a stand-in for cmeta.utils.sys.read_hidden;
throwaway keys and made-up passphrases only, in a cMeta home of its own under pytest's temporary folder.

    python -m pytest test_protection_repeat.py -q -p no:cacheprovider
"""

import os
import subprocess
import sys

import pytest

from cmeta import CMeta

KEYS = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
CLEAN = ('CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_PROTECTION_KEY',
         'CMETA_PROTECTION_IDENTITY', 'CMETA_PROTECTION_PASSPHRASE', 'CMETA_PROTECT_PROVIDER')
RIGHT = 'the right made-up phrase'
TYPED_WITH_A_GRAVE = 'pàqré made-up phrase'                       # what the owner typed
KEPT_BEFORE = 'pré made-up phrase'                                # what cMeta kept of it on Windows before 2026-12-15


class Home:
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

    def ok(self, *args, env = None):
        rc, out = self.cx(*args, env = env)
        assert rc == 0, out
        return out

    def call(self, request):
        return self.cm.access(dict({'con': False}, **request))

    def text(self, name, line):
        p = os.path.join(self.files, name)
        with open(p, 'w', encoding = 'utf-8', newline = '\n') as f:
            f.write(line + '\n')
        return p


class Console:
    """A stand-in for the console: the passphrases a person types, one per prompt, and the prompts seen."""

    def __init__(self, monkeypatch, home, typed):
        self.typed = list(typed)
        self.prompts = []
        monkeypatch.setattr(home.cm.utils.sys, 'console_input', lambda: True)
        monkeypatch.setattr(home.cm.utils.sys, 'read_hidden', self.read)

    def read(self, prompt = 'Password: ', **kwargs):
        self.prompts.append(prompt)
        if not self.typed:
            raise EOFError('the test typed nothing more')
        return self.typed.pop(0)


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
    h.right = h.text('right.phrase', RIGHT)
    h.before = h.text('before.phrase', KEPT_BEFORE)
    h.ok('protection.key', 'person', 'ana-key', '--who=Ana (made up)', '--passphrase_file=' + h.right)
    h.ok('protection.key', 'person', 'old-key', '--who=A key of before (made up)', '--passphrase_file=' + h.before)
    h.ok('protection.key', 'team', 'team-key', '--holders+=ana-key', '--team=A team (made up)')
    return h


def opened(home, key, **more):
    return home.call(dict({'category': KEYS, 'command': 'open', 'arg1': key, 'ask': True, 'into': {}}, **more))


############################################################ the person's key itself
def test_a_wrong_passphrase_is_asked_again_three_times_by_default(home, monkeypatch, capsys):
    c = Console(monkeypatch, home, ['wrong one', 'wrong two', RIGHT])
    r = opened(home, 'ana-key')
    assert r['return'] == 0, r
    assert len(c.prompts) == 3 and all(p.startswith('Passphrase of ana-key,') for p in c.prompts)
    out = capsys.readouterr().out
    assert 'does not open ana-key,' in out and '- try 2 of 3' in out and '- try 3 of 3' in out


def test_after_the_last_try_it_is_refused_and_says_how_many(home, monkeypatch):
    c = Console(monkeypatch, home, ['wrong'] * 5)
    r = opened(home, 'ana-key')
    assert r['return'] > 0 and '(3 tries)' in r['error'] and 'a wrong passphrase' in r['error']
    assert len(c.prompts) == 3


def test_repeat_says_how_many_times(home, monkeypatch):
    c = Console(monkeypatch, home, ['wrong'] * 4 + [RIGHT])
    assert opened(home, 'ana-key', repeat = 5)['return'] == 0 and len(c.prompts) == 5

    c = Console(monkeypatch, home, ['wrong', RIGHT])
    r = opened(home, 'ana-key', repeat = '1')
    assert r['return'] > 0 and 'tries' not in r['error'] and len(c.prompts) == 1

    for bad in ('0', '-2', 'many', True):
        c = Console(monkeypatch, home, [RIGHT])
        r = opened(home, 'ana-key', repeat = bad)
        assert r['return'] > 0 and '--repeat takes' in r['error'], r
        assert c.prompts == []                                          # said before anything is asked


def test_a_passphrase_from_a_file_or_a_variable_is_tried_once(home, monkeypatch):
    c = Console(monkeypatch, home, [RIGHT])
    wrong = home.text('wrong.phrase', 'not the phrase')
    r = opened(home, 'ana-key', passphrase_file = wrong)
    assert r['return'] > 0 and 'tries' not in r['error']
    monkeypatch.setenv('CMETA_PROTECTION_PASSPHRASE', 'not the phrase either')
    r = opened(home, 'ana-key')
    assert r['return'] > 0 and 'tries' not in r['error']
    assert c.prompts == []


############################################################ a team's key, a file sealed for it, the command line
def test_a_team_key_and_a_sealed_file_get_the_tries_too(home, monkeypatch):
    c = Console(monkeypatch, home, ['wrong', RIGHT])
    r = opened(home, 'team-key', identity = 'ana-key')
    assert r['return'] == 0 and len(c.prompts) == 2, r

    plain = home.text('made-up.txt', 'a made-up line')
    r = home.call({'category': PROTECTION, 'command': 'encode', 'arg1': plain, 'arg2': plain + '.fpk', 'for': 'team-key'})
    assert r['return'] == 0, r
    c = Console(monkeypatch, home, ['wrong', 'wrong again', RIGHT])
    r = home.call({'category': PROTECTION, 'command': 'decode', 'arg1': plain + '.fpk', 'arg2': plain + '.out',
                   'identity': 'ana-key', 'con': True})
    assert r['return'] == 0, r
    assert len(c.prompts) == 3
    with open(plain + '.out', encoding = 'utf-8') as f:
        assert f.read() == 'a made-up line\n'

    c = Console(monkeypatch, home, ['wrong', RIGHT])
    r = home.call({'category': PROTECTION, 'command': 'decode', 'arg1': plain + '.fpk', 'arg2': plain + '.out2',
                   'identity': 'ana-key', 'con': True, 'repeat': 1})
    assert r['return'] > 0 and len(c.prompts) == 1 and not os.path.exists(plain + '.out2')


def test_the_command_line_takes_repeat(home):
    rc, out = home.cx('protection.key', 'open', 'ana-key', '--repeat=zero', '--passphrase_file=' + home.right)
    assert rc != 0 and '--repeat takes' in out
    out = home.ok('protection.key', 'open', 'ana-key', '--repeat=2', '--passphrase_file=' + home.right)
    assert 'opens here' in out


############################################################ a key made before the Windows fix
def test_a_key_made_with_a_grave_before_the_fix_opens_with_what_is_typed_today(home, monkeypatch, capsys):
    c = Console(monkeypatch, home, [TYPED_WITH_A_GRAVE])
    r = opened(home, 'old-key')
    assert r['return'] == 0, r
    assert len(c.prompts) == 1
    out = capsys.readouterr().out
    assert 'as cMeta kept it on Windows before 2026-12-15' in out

    c = Console(monkeypatch, home, [KEPT_BEFORE])                     # what was kept then opens as it is, no warning
    assert opened(home, 'old-key')['return'] == 0
    assert 'kept it on Windows' not in capsys.readouterr().out

    c = Console(monkeypatch, home, ['pàqré made-up WRONG', TYPED_WITH_A_GRAVE])
    assert opened(home, 'old-key')['return'] == 0 and len(c.prompts) == 2


############################################################ a new key at the console
def test_a_new_passphrase_refused_at_the_console_is_asked_again(home, monkeypatch, capsys):
    c = Console(monkeypatch, home, ['first made-up', 'second made-up', 'short', 'short', 'the new made-up phrase', 'the new made-up phrase'])
    r = home.call({'category': KEYS, 'command': 'person', 'arg1': 'new-key', 'who': 'New (made up)', 'con': True})
    assert r['return'] == 0, r
    assert len(c.prompts) == 6
    out = capsys.readouterr().out
    assert 'the two passphrases differ - type it again (try 2 of 3)' in out
    assert 'characters at least' in out and '(try 3 of 3)' in out
    c = Console(monkeypatch, home, ['the new made-up phrase'])
    assert opened(home, 'new-key')['return'] == 0

    c = Console(monkeypatch, home, ['one made-up', 'two made-up'] * 3)
    r = home.call({'category': KEYS, 'command': 'person', 'arg1': 'never-key', 'who': 'Never (made up)', 'con': True})
    assert r['return'] > 0 and 'differ' in r['error'] and len(c.prompts) == 6
    assert home.call({'category': KEYS, 'command': 'status', 'arg1': 'never-key'})['return'] > 0
