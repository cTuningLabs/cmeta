"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Tests of the category protection (the first piece: one file), through the command line as a person types it and
through cm.access as a page or a task calls it. Throwaway keys and made-up bytes only; every file is made in pytest's
temporary folder, in a cMeta home of this file's own: a home that another installation of the engine indexed keeps that
installation's categories, and a category new in this engine would not be found there.

    python -m pytest test_protection.py -q -p no:cacheprovider
"""

import json
import os
import subprocess
import sys

import pytest

from cmeta import CMeta

PLAIN = b'a made-up line\nsecond line\n' + bytes(range(256)) * 9
NO_LIBSODIUM = {'CMETA_PROTECT_PROVIDER': 'ctypes'}             # with CMETA_LIBSODIUM = a file that is no library


def cx(*args, env = None, cwd = None):
    """One `cx` command as a person types it: (exit code, what it printed)."""
    e = dict(os.environ)
    for k in ('CMETA_PROTECTION_KEY', 'CMETA_PROTECT_PROVIDER'):
        e.pop(k, None)
    e.update(env or {})
    p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                       stderr = subprocess.STDOUT, env = e, cwd = cwd, timeout = 600)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


@pytest.fixture(scope = 'module', autouse = True)
def own_home(tmp_path_factory):
    """A cMeta home for this file alone, indexed by the engine under test at its first command."""
    patch = pytest.MonkeyPatch()
    for name in ('CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX'):
        patch.delenv(name, raising = False)
    path = str(tmp_path_factory.mktemp('home'))
    patch.setenv('CMETA_HOME', path)
    yield path
    patch.undo()


@pytest.fixture(scope = 'module')
def cm(own_home):
    return CMeta(home = own_home)


@pytest.fixture(scope = 'module')
def works():
    rc, out = cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    return True


@pytest.fixture()
def box(tmp_path):
    """A folder with a file, a key file and a second key file."""
    (tmp_path / 'notes.txt').write_bytes(PLAIN)
    for name in ('my.key', 'other.key'):
        rc, out = cx('protection', 'newkey', '--out=' + str(tmp_path / name))
        assert rc == 0, out
    return tmp_path


def no_libsodium(tmp_path):
    fake = tmp_path / 'not-a-library.bin'
    fake.write_bytes(b'this is not a library')
    return dict(NO_LIBSODIUM, CMETA_LIBSODIUM = str(fake))


############################################################ what is here
def test_check_says_what_works(works):
    rc, out = cx('protection', 'check')
    assert rc == 0 and 'protected files work here' in out


def test_check_without_libsodium_says_how_to_get_one(tmp_path):
    rc, out = cx('protection', 'check', env = no_libsodium(tmp_path))
    assert rc == 1
    assert 'pip install pynacl' in out and 'CMETA_LIBSODIUM' in out and 'protected files stay closed' in out
    assert 'Traceback' not in out


def test_a_wrong_provider_name_is_said(tmp_path):
    rc, out = cx('protection', 'check', env = {'CMETA_PROTECT_PROVIDER': 'something'})
    assert rc == 1 and 'pynacl or ctypes' in out and 'Traceback' not in out


def test_selftest_passes(works):
    rc, out = cx('protection', 'selftest')
    assert rc == 0, out[-1500:]
    assert ', 0 failed' in out and 'FAIL' not in out


############################################################ a key
def test_newkey_prints_a_key_and_its_fingerprint():
    rc, out = cx('protection', 'newkey')
    lines = out.strip().splitlines()
    assert rc == 0 and len(lines[0]) == 43 and 'fingerprint' in lines[1]

    rc, more = cx('protection', 'newkey')
    assert more.strip().splitlines()[0] != lines[0]


def test_newkey_file_is_never_replaced(box):
    before = (box / 'my.key').read_text()
    assert len(before.strip()) == 43 and before.endswith('\n') and '\r' not in before

    rc, out = cx('protection', 'newkey', '--out=' + str(box / 'my.key'))
    assert rc == 1 and 'never replaced' in out
    assert (box / 'my.key').read_text() == before

    if os.name != 'nt':
        assert (os.stat(box / 'my.key').st_mode & 0o077) == 0


############################################################ a file
def test_encode_info_decode_with_the_default_names(works, box):
    rc, out = cx('protection', 'encode', 'notes.txt', '--key_file=my.key', cwd = box)
    assert rc == 0, out
    sealed = (box / 'notes.txt.fpk').read_bytes()
    assert sealed[:4] == b'PF2\0' and len(sealed) == len(PLAIN) + 89 and PLAIN[:27] not in sealed
    assert (box / 'notes.txt').read_bytes() == PLAIN

    rc, out = cx('protection', 'info', 'notes.txt.fpk', cwd = box)
    assert rc == 0 and 'the low cost' in out and '%d bytes of content' % len(PLAIN) in out

    os.remove(box / 'notes.txt')
    rc, out = cx('protection', 'decode', 'notes.txt.fpk', '--key_file=my.key', cwd = box)
    assert rc == 0, out
    assert (box / 'notes.txt').read_bytes() == PLAIN


def test_an_output_that_is_there_is_refused_without_force(works, box):
    assert cx('protection', 'encode', 'notes.txt', '--key_file=my.key', cwd = box)[0] == 0
    first = (box / 'notes.txt.fpk').read_bytes()

    rc, out = cx('protection', 'encode', 'notes.txt', '--key_file=my.key', cwd = box)
    assert rc == 1 and 'is there already' in out and (box / 'notes.txt.fpk').read_bytes() == first

    rc, out = cx('protection', 'decode', 'notes.txt.fpk', '--key_file=my.key', cwd = box)
    assert rc == 1 and 'is there already' in out

    for flag in ('--force', '-f'):
        rc, out = cx('protection', 'encode', 'notes.txt', flag, '--key_file=my.key', cwd = box)
        assert rc == 0, out
    assert (box / 'notes.txt.fpk').read_bytes() != first          # sealed again: other random bytes, the same content


def test_another_key_opens_nothing_and_leaves_what_was_there(works, box):
    assert cx('protection', 'encode', 'notes.txt', '--key_file=my.key', cwd = box)[0] == 0

    rc, out = cx('protection', 'decode', 'notes.txt.fpk', 'back.txt', '--key_file=other.key', cwd = box)
    assert rc == 1 and 'a wrong key' in out and not (box / 'back.txt').exists()

    (box / 'back.txt').write_bytes(b'what was there')
    rc, out = cx('protection', 'decode', 'notes.txt.fpk', 'back.txt', '--force', '--key_file=other.key', cwd = box)
    assert rc == 1 and (box / 'back.txt').read_bytes() == b'what was there'
    assert not [n for n in os.listdir(box) if '.tmp-' in n]


def test_a_changed_or_cut_file_is_refused(works, box):
    assert cx('protection', 'encode', 'notes.txt', '--key_file=my.key', cwd = box)[0] == 0
    sealed = (box / 'notes.txt.fpk').read_bytes()

    for name, data in (('changed.fpk', sealed[:200] + bytes([sealed[200] ^ 1]) + sealed[201:]), ('cut.fpk', sealed[:-9]),
                       ('longer.fpk', sealed + b'x'), ('other.fpk', b'not a sealed file at all, only some text of this length ...')):
        (box / name).write_bytes(data)
        rc, out = cx('protection', 'decode', name, 'out-' + name, '--key_file=my.key', cwd = box)
        assert rc == 1 and 'not opened' in out and not (box / ('out-' + name)).exists(), name


def test_a_typed_password_is_not_taken_for_sealing(works, box):
    (box / 'typed.key').write_text('a typed pass phrase\n')
    rc, out = cx('protection', 'encode', 'notes.txt', '--key_file=typed.key', cwd = box)
    assert rc == 1 and 'not a generated one' in out and not (box / 'notes.txt.fpk').exists()


def test_a_file_sealed_for_a_place_opens_only_there(works, box):
    assert cx('protection', 'encode', 'notes.txt', 'placed.fpk', '--key_file=my.key', '--place=uid-1/notes.txt', cwd = box)[0] == 0

    rc, out = cx('protection', 'decode', 'placed.fpk', 'p1.txt', '--key_file=my.key', '--place=uid-2/notes.txt', cwd = box)
    assert rc == 1 and 'not sealed for this place' in out and not (box / 'p1.txt').exists()

    rc, out = cx('protection', 'decode', 'placed.fpk', 'p2.txt', '--key_file=my.key', '--place=uid-1/notes.txt', cwd = box)
    assert rc == 0 and (box / 'p2.txt').read_bytes() == PLAIN


############################################################ where the key comes from
def test_the_key_in_a_variable(works, box):
    key = (box / 'my.key').read_text().strip()

    rc, out = cx('protection', 'encode', 'notes.txt', env = {'CMETA_PROTECTION_KEY': key}, cwd = box)
    assert rc == 0 and key not in out, out
    rc, out = cx('protection', 'decode', 'notes.txt.fpk', 'back.txt', '--key_env=MY_OWN_NAME', env = {'MY_OWN_NAME': key}, cwd = box)
    assert rc == 0 and (box / 'back.txt').read_bytes() == PLAIN

    rc, out = cx('protection', 'decode', 'notes.txt.fpk', 'back2.txt', '--key_env=NOT_SET_ANYWHERE', cwd = box)
    assert rc == 1 and 'NOT_SET_ANYWHERE is not set' in out


def test_no_key_is_an_answer_not_a_question(works, box):
    rc, out = cx('protection', 'encode', 'notes.txt', '-q', cwd = box)
    assert rc == 1 and 'no key' in out and '--key_file' in out


############################################################ without libsodium
def test_without_libsodium_a_command_says_what_to_do_and_info_still_reads(works, box):
    assert cx('protection', 'encode', 'notes.txt', '--key_file=my.key', cwd = box)[0] == 0
    env = no_libsodium(box)

    rc, out = cx('protection', 'decode', 'notes.txt.fpk', 'back.txt', '--key_file=my.key', env = env, cwd = box)
    assert rc == 1 and 'pip install pynacl' in out and 'Traceback' not in out and not (box / 'back.txt').exists()

    rc, out = cx('protection', 'info', 'notes.txt.fpk', env = env, cwd = box)
    assert rc == 0 and '%d bytes of content' % len(PLAIN) in out


############################################################ as a page or a task calls it
def test_the_commands_from_python(works, cm, box):
    r = cm.access({'category': 'protection', 'command': 'encode', 'arg1': str(box / 'notes.txt'), 'key_file': str(box / 'my.key'), 'con': False})
    assert r['return'] == 0 and r['plain_bytes'] == len(PLAIN) and r['sealed_bytes'] == len(PLAIN) + 89 and len(r['fingerprint']) == 12

    r = cm.access({'category': 'protection', 'command': 'info', 'arg1': r['file'], 'con': False})
    assert r['return'] == 0 and r['low_cost'] and r['known'] and r['plain_bytes'] == len(PLAIN)
    json.dumps(r)                                                   # what a page gets is plain data

    r = cm.access({'category': 'protection', 'command': 'decode', 'arg1': str(box / 'notes.txt.fpk'), 'arg2': str(box / 'b.txt'),
                   'key_file': str(box / 'other.key'), 'con': False})
    assert r['return'] == 1 and 'a wrong key' in r['error']

    r = cm.access({'category': 'protection', 'command': 'check', 'con': False})
    assert r['return'] == 0 and r['works'] and r['through'] in ('pynacl', 'ctypes')


def test_with_the_input_closed_a_command_does_not_wait_for_a_key(box):
    # no key is named and the input is closed (on Windows the null device says it is a terminal): no prompt, no wait
    rc, out = cx('protection', 'encode', str(box / 'notes.txt'))
    assert rc != 0 and 'no key' in out and 'Traceback' not in out
    assert not [n for n in os.listdir(box) if n.startswith('notes.txt.')]


def _api():
    """The category's own code, as code of the same process uses it: its sealing functions."""
    import importlib.util

    import cmeta

    path = os.path.join(os.path.dirname(cmeta.__file__), 'internal-repo', 'category', 'protection', 'api', 'v1.py')
    spec = importlib.util.spec_from_file_location('protection_api_under_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_nothing_is_sealed_with_an_empty_key_by_any_function(works, tmp_path):
    """Below the commands: a page or a task that calls the sealing functions itself cannot seal with nothing either."""
    P = _api()
    (tmp_path / 'notes.txt').write_bytes(PLAIN)

    for key in ('', ' ', '        ', '\t\n', None):
        with pytest.raises(P.Refused):
            P.seal(PLAIN, key)
        with pytest.raises(P.Refused):
            P.seal_file(str(tmp_path / 'notes.txt'), str(tmp_path / 'notes.txt.fpk'), key)
        assert os.listdir(str(tmp_path)) == ['notes.txt']                       # no output, no leftover

    key = P.new_key()
    assert P.unseal(P.seal(PLAIN, key), key) == PLAIN                           # a real key seals as before


def test_a_file_sealed_elsewhere_with_an_empty_key_still_opens(works):
    """Opening is not refused: such a file can be opened and sealed again with a real key."""
    P = _api()
    sodium = P.provider()
    salt = os.urandom(P.SALT)
    head = P.header(P.OPS_LOW, P.MEM_LOW, salt)
    state, start = sodium.push_start(sodium.key(b'', salt, P.OPS_LOW, P.MEM_LOW))
    blob = head + start + sodium.push(state, b'made elsewhere', head, True)
    assert P.unseal(blob, '') == b'made elsewhere'
