"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

protection - files sealed with a key (README.md). The first piece (2026-12-01): one file.

    cx protection check                              which libsodium this Python reaches, or what gives it one
    cx protection selftest [--big=<MB>]              the checks of the format, with every libsodium found here
    cx protection newkey [--out=<file>]              a new key (256 random bits as 43 characters) and its fingerprint
    cx protection encode <file> [<sealed file>]      <file> sealed; by default into <file><extension>
    cx protection decode <sealed file> [<file>]      opened again
    cx protection info <sealed file>                 what a sealed file says of itself; no key is needed

THE FILE: 48 bytes that start with PF2 and name the cost of the key, the 24 bytes that start libsodium's
secretstream (XChaCha20-Poly1305), then the content in chunks of 262,144 bytes, each 17 bytes longer in the file,
the last one marked. The first 48 bytes are authenticated with the first chunk.

THE KEY is a generated one - 256 random bits as 43 characters, as `newkey` makes it - so its cost is the lowest
libsodium allows and a small file opens in a fraction of a millisecond. `encode` takes no other key: a typed
password at that cost could be guessed. `decode` follows the cost a file's own header names (up to a limit), so a
file sealed at the cost of a typed password opens too.

WHERE THE KEY COMES FROM: --key=<a key kept as an artifact> (the category protection.key opens it with the person's
own key), else --key_file=<file> (its first line), else the environment variable CMETA_PROTECTION_KEY
(--key_env=<NAME> names another one), else it is asked at the console and not shown. Never a word of the command
line: that would stay in the shell's history and in the list of processes.

libsodium comes from PyNaCl when it is installed, else from a libsodium library through ctypes (the standard
library): CMETA_LIBSODIUM names its file, else the system's own is looked for. CMETA_PROTECT_PROVIDER=pynacl|ctypes
forces one. Nothing else is needed. Without any libsodium, `check` says what gives one and `info` still reads a
header; cMeta itself is not affected.
"""

import base64
import ctypes
import ctypes.util
import hashlib
import io
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import sysconfig
import tempfile
import time

from cmeta.category import InitCategory

CATEGORY = 'protection,f879b85c86694178'
KEYS = 'protection.key,26da69567c10456c'         # the category that keeps keys as artifacts (--key=<artifact>)
DESC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_desc.yaml')
KEY_ENV = 'CMETA_PROTECTION_KEY'

MAGIC, FORM, FIXED, CHUNK, ABYTES, SSHDR, SALT = b'PF2\0', bytes([1, 1, 1, 0]), 48, 262144, 17, 24, 16
BOX, HALF = 48, 32                               # what sealing for a public half adds; the size of each half of a pair
OPS_LOW, MEM_LOW = 1, 8192                       # libsodium's own lower limits for Argon2id: a generated key only
OPS_MODERATE, MEM_MODERATE = 3, 268435456        # libsodium's "moderate" cost, for a typed password: 3 passes, 256 MB
OPS_MAX, MEM_MAX = 16, 1 << 30                   # what a reader gives a header at most
ARGON2ID, TAG_MESSAGE, TAG_FINAL = 2, 0, 3
GENERATED = re.compile(r'^[A-Za-z0-9_-]{43}$')   # a key as `newkey` makes it


class Refused(ValueError):
    """A file that is not opened or made: a wrong key, a changed or cut file, another place, a header that asks too
    much, an output that is there already."""


############################################################################################################
# libsodium: two providers with the same five calls

class _PyNaCl:
    name = 'pynacl'
    title = 'PyNaCl (libsodium inside the Python package)'

    def __init__(self):
        import nacl
        import nacl.bindings as b

        missing = [n for n in ('crypto_pwhash_alg', 'crypto_secretstream_xchacha20poly1305_state',
                               'crypto_secretstream_xchacha20poly1305_init_push', 'crypto_secretstream_xchacha20poly1305_push',
                               'crypto_secretstream_xchacha20poly1305_init_pull', 'crypto_secretstream_xchacha20poly1305_pull')
                   if not hasattr(b, n)]
        if missing:                                              # an older PyNaCl: said, and the next way is tried
            raise ImportError('PyNaCl %s is too old for sealed files (it has no %s)' % (nacl.__version__, missing[0]))

        self.b = b
        self.detail = 'PyNaCl %s' % nacl.__version__

    def key(self, password, salt, ops, mem):
        return self.b.crypto_pwhash_alg(32, password, salt, ops, mem, ARGON2ID)

    def push_start(self, key):
        state = self.b.crypto_secretstream_xchacha20poly1305_state()
        return state, self.b.crypto_secretstream_xchacha20poly1305_init_push(state, key)

    def push(self, state, piece, ad, final):
        return self.b.crypto_secretstream_xchacha20poly1305_push(state, piece, ad, TAG_FINAL if final else TAG_MESSAGE)

    def pull_start(self, key, header):
        state = self.b.crypto_secretstream_xchacha20poly1305_state()
        self.b.crypto_secretstream_xchacha20poly1305_init_pull(state, header, key)
        return state

    def pull(self, state, block, ad):
        try:
            piece, tag = self.b.crypto_secretstream_xchacha20poly1305_pull(state, block, ad)
        except Exception:
            raise Refused('a wrong key, or the file was changed')
        return piece, tag == TAG_FINAL

    # a pair of halves, and something sealed for a public half (libsodium's sealed box): what only the private half opens
    def _box(self, name):
        call = getattr(self.b, name, None)
        if call is None:
            raise Refused('%s has no %s: keys kept per holder need a newer PyNaCl' % (self.detail, name))
        return call

    def box_pair(self):
        return self._box('crypto_box_keypair')()

    def box_public(self, private):
        return self._box('crypto_scalarmult_base')(private)

    def box_seal(self, message, public):
        return self._box('crypto_box_seal')(message, public)

    def box_open(self, box, public, private):
        call = self._box('crypto_box_seal_open')
        try:
            return call(box, public, private)
        except Exception:
            raise Refused('this copy does not open with this key (another holder\'s copy, or it was changed)')


class _CTypes:
    name = 'ctypes'
    title = 'a libsodium library through ctypes (CMETA_LIBSODIUM, else the system\'s own)'

    def __init__(self):
        path = os.environ.get('CMETA_LIBSODIUM') or ctypes.util.find_library('sodium')

        if not path:
            for p in ('/opt/homebrew/lib/libsodium.dylib', '/usr/local/lib/libsodium.dylib'):
                if os.path.isfile(p):
                    path = p
                    break
        if not path and sys.platform.startswith('linux'):
            # find_library needs ldconfig or a compiler, which a small system (Alpine) or a Python that is not the
            # system's own may not have: the library is then asked for by its own name (the names are facts of
            # _desc.yaml), and the system's loader finds it where it looks for every library
            for name in (_read_yaml(DESC).get('libsodium') or {}).get('library_names') or []:
                try:
                    ctypes.CDLL(name)
                    path = name
                    break
                except OSError:
                    pass
        if not path:
            raise ImportError('no libsodium library is found on this system, and CMETA_LIBSODIUM names none')

        lib = ctypes.CDLL(path)
        if lib.sodium_init() < 0:
            raise ImportError('libsodium did not start: %s' % path)

        ull, size, buf = ctypes.c_ulonglong, ctypes.c_size_t, ctypes.c_char_p
        lib.sodium_version_string.restype = ctypes.c_char_p
        version = lib.sodium_version_string().decode()

        try:                                                     # an older library lacks some of them: said, and passed over
            lib.crypto_secretstream_xchacha20poly1305_statebytes.restype = size
            lib.crypto_pwhash.argtypes = [buf, ull, buf, ull, buf, ull, size, ctypes.c_int]
            lib.crypto_secretstream_xchacha20poly1305_init_push.argtypes = [ctypes.c_void_p, buf, buf]
            lib.crypto_secretstream_xchacha20poly1305_push.argtypes = [ctypes.c_void_p, buf, ctypes.POINTER(ull), buf, ull, buf, ull, ctypes.c_ubyte]
            lib.crypto_secretstream_xchacha20poly1305_init_pull.argtypes = [ctypes.c_void_p, buf, buf]
            lib.crypto_secretstream_xchacha20poly1305_pull.argtypes = [ctypes.c_void_p, buf, ctypes.POINTER(ull), ctypes.POINTER(ctypes.c_ubyte), buf, ull, buf, ull]
            lib.crypto_box_keypair.argtypes = [buf, buf]
            lib.crypto_scalarmult_base.argtypes = [buf, buf]
            lib.crypto_box_seal.argtypes = [buf, buf, ull, buf]
            lib.crypto_box_seal_open.argtypes = [buf, buf, ull, buf, buf]
        except AttributeError:
            raise ImportError('libsodium %s (%s) is too old for sealed files: 1.0.14 or newer has what they need' % (version, path))

        self.lib, self.ull = lib, ull
        self.state_bytes = lib.crypto_secretstream_xchacha20poly1305_statebytes()
        self.detail = 'libsodium %s (%s)' % (version, path)

    def key(self, password, salt, ops, mem):
        out = ctypes.create_string_buffer(32)
        if self.lib.crypto_pwhash(out, 32, password, len(password), salt, ops, mem, ARGON2ID) != 0:
            raise Refused('the key could not be made (not enough memory for what the header asks?)')
        return out.raw

    def push_start(self, key):
        state = ctypes.create_string_buffer(self.state_bytes)
        header = ctypes.create_string_buffer(SSHDR)
        self.lib.crypto_secretstream_xchacha20poly1305_init_push(state, header, key)
        return state, header.raw

    def push(self, state, piece, ad, final):
        out = ctypes.create_string_buffer(len(piece) + ABYTES)
        n = self.ull(0)
        self.lib.crypto_secretstream_xchacha20poly1305_push(state, out, ctypes.byref(n), piece, len(piece), ad or None, len(ad or b''),
                                                              TAG_FINAL if final else TAG_MESSAGE)
        return out.raw[:n.value]

    def pull_start(self, key, header):
        state = ctypes.create_string_buffer(self.state_bytes)
        if self.lib.crypto_secretstream_xchacha20poly1305_init_pull(state, header, key) != 0:
            raise Refused('a damaged start of the file')
        return state

    def pull(self, state, block, ad):
        out = ctypes.create_string_buffer(max(1, len(block)))
        n, tag = self.ull(0), ctypes.c_ubyte(0)
        if self.lib.crypto_secretstream_xchacha20poly1305_pull(state, out, ctypes.byref(n), ctypes.byref(tag), block, len(block),
                                                                 ad or None, len(ad or b'')) != 0:
            raise Refused('a wrong key, or the file was changed')
        return out.raw[:n.value], tag.value == TAG_FINAL

    # a pair of halves, and something sealed for a public half (libsodium's sealed box): what only the private half opens
    def box_pair(self):
        public, private = ctypes.create_string_buffer(HALF), ctypes.create_string_buffer(HALF)
        if self.lib.crypto_box_keypair(public, private) != 0:
            raise Refused('a pair of halves could not be made')
        return public.raw, private.raw

    def box_public(self, private):
        public = ctypes.create_string_buffer(HALF)
        if len(private) != HALF or self.lib.crypto_scalarmult_base(public, private) != 0:
            raise Refused('not a private half')
        return public.raw

    def box_seal(self, message, public):
        out = ctypes.create_string_buffer(len(message) + BOX)
        if len(public) != HALF or self.lib.crypto_box_seal(out, message, len(message), public) != 0:
            raise Refused('nothing could be sealed for this public half')
        return out.raw

    def box_open(self, box, public, private):
        if len(box) < BOX or len(public) != HALF or len(private) != HALF:
            raise Refused('this copy does not open with this key (it is cut, or the key is not a pair of halves)')
        out = ctypes.create_string_buffer(max(1, len(box) - BOX))
        if self.lib.crypto_box_seal_open(out, box, len(box), public, private) != 0:
            raise Refused('this copy does not open with this key (another holder\'s copy, or it was changed)')
        return out.raw[:len(box) - BOX]


KINDS = {'pynacl': _PyNaCl, 'ctypes': _CTypes}


def providers():
    """Every way to libsodium, tried: (the ones that work, a row per way with what it is or why it is not here).
    CMETA_PROTECT_PROVIDER=pynacl|ctypes leaves only that one."""
    forced = (os.environ.get('CMETA_PROTECT_PROVIDER') or '').strip().lower()
    if forced and forced not in KINDS:
        raise Refused('CMETA_PROTECT_PROVIDER is "%s": it takes pynacl or ctypes' % forced)

    found, rows = [], []
    for name in ([forced] if forced else ['pynacl', 'ctypes']):
        try:
            s = KINDS[name]()
            found.append(s)
            rows.append({'name': name, 'title': KINDS[name].title, 'works': True, 'detail': s.detail})
        except (ImportError, OSError, AttributeError) as e:
            rows.append({'name': name, 'title': KINDS[name].title, 'works': False, 'detail': '%s' % e})
    return found, rows


def provider(name = None):
    """The libsodium to use: the one asked for, else PyNaCl, else ctypes. ImportError when there is none."""
    if name:
        return KINDS[name]()
    found, rows = providers()
    if found:
        return found[0]
    raise ImportError('no libsodium for protected files (%s)' % '; '.join('%s: %s' % (r['name'], r['detail']) for r in rows))


############################################################################################################
# keys, places, headers

def new_key():
    """A generated key: 256 random bits as 43 characters."""
    return base64.urlsafe_b64encode(os.urandom(32)).rstrip(b'=').decode()


def fingerprint(key):
    """What may be said of a key: 12 characters of its SHA-256."""
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def place_salt(key, place):
    """The salt of a file sealed for a place: a keyed BLAKE2b of the place, 16 bytes."""
    k = hashlib.sha256(b'cmeta-place\0' + key.encode()).digest()
    return hashlib.blake2b(place.encode(), key = k, digest_size = SALT).digest()


def header(ops, mem, salt):
    return MAGIC + FORM + struct.pack('<QQI', ops, mem, CHUNK) + b'\0' * 4 + salt


def info(head):
    """What the first 48 bytes say, without any key. None: not a file in the header form."""
    if len(head) < FIXED or head[:4] != MAGIC:
        return None
    ops, mem, chunk = struct.unpack('<QQI', head[8:28])
    return {'form': list(head[4:8]), 'known': head[4:8] == FORM, 'ops': ops, 'mem': mem, 'chunk': chunk,
            'salt': head[32:48].hex(), 'low_cost': (ops, mem) == (OPS_LOW, MEM_LOW)}


############################################################################################################
# streams: one chunk in memory, whatever the size

def seal_stream(read, write, key, place = None, sodium = None, cost = (OPS_LOW, MEM_LOW)):
    """Plain bytes from read(n) sealed into write(bytes). The low cost is for a generated key only, and so is a place:
    the salt of a place is worked out from the key, and from a typed password it would let a guess be checked at once,
    without the cost that guards it.

    Nothing is sealed with an empty key, or with one of white space alone: such a file would open for whoever presses
    Enter. Every way of sealing passes here, so no caller can forget the check. Opening is not refused: a file that
    was sealed so elsewhere can still be opened and sealed again."""
    if not isinstance(key, str) or not key.strip():
        raise Refused('nothing is sealed with an empty key (or one of spaces alone): the file would open for anyone')
    if place and not GENERATED.match(key):
        raise Refused('a place is for a generated key only: with a typed password its salt would let a guess be checked without the cost')
    sodium = sodium or provider()
    salt = place_salt(key, place) if place else os.urandom(SALT)
    head = header(cost[0], cost[1], salt)
    state, start = sodium.push_start(sodium.key(key.encode(), salt, cost[0], cost[1]))
    write(head)
    write(start)

    piece, first, total = read(CHUNK), True, 0
    while True:
        after = read(CHUNK)                                  # the last chunk is known only by what follows it
        write(sodium.push(state, piece, head if first else b'', not after))
        total += len(piece)
        first = False
        if not after:
            return total
        piece = after


def open_stream(read, write, key, place = None, sodium = None):
    """A sealed stream from read(n) opened into write(bytes); nothing is to be trusted before it returned."""
    sodium = sodium or provider()
    head = read(FIXED)
    facts = info(head)

    if facts is None:
        raise Refused('not a file in the header form (it does not start with PF2)')
    if not facts['known']:
        raise Refused('a form of the file this code does not know (its bytes 4 to 7 are %s)' % facts['form'])
    if facts['ops'] > OPS_MAX or facts['mem'] > MEM_MAX or not 0 < facts['chunk'] <= 1 << 24:
        raise Refused('the header asks for more than a reader gives')
    if place and head[32:48] != place_salt(key, place):
        raise Refused('this file was not sealed for this place (or the key is another)')

    state = sodium.pull_start(sodium.key(key.encode(), head[32:48], facts['ops'], facts['mem']), read(SSHDR))
    first, total = True, 0
    while True:
        block = read(facts['chunk'] + ABYTES)
        if not block:
            raise Refused('the file is cut short')
        piece, final = sodium.pull(state, block, head if first else b'')
        write(piece)
        total += len(piece)
        first = False
        if final:
            if read(1):
                raise Refused('there are bytes after the end of the sealed file')
            return total


def seal(plain, key, place = None, sodium = None, cost = (OPS_LOW, MEM_LOW)):
    src, out = io.BytesIO(plain), io.BytesIO()
    seal_stream(src.read, out.write, key, place, sodium, cost)
    return out.getvalue()


def unseal(blob, key, place = None, sodium = None):
    src, out = io.BytesIO(blob), io.BytesIO()
    open_stream(src.read, out.write, key, place, sodium)
    return out.getvalue()


def _file(work, src, dst, force):
    """One file made from another: a temporary file beside the output takes its name only on success, so a failure
    leaves what was there as it was."""
    if os.path.exists(dst) and not force:
        raise Refused('%s is there already (--force replaces it)' % dst)
    tmp = '%s.tmp-%s' % (dst, os.urandom(4).hex())
    try:
        with open(src, 'rb') as fin, open(tmp, 'xb') as fout:
            total = work(fin.read, fout.write)
            fout.flush()
            os.fsync(fout.fileno())
        os.replace(tmp, dst)
        return total
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def seal_file(src, dst, key, place = None, force = False, sodium = None, cost = (OPS_LOW, MEM_LOW)):
    return _file(lambda r, w: seal_stream(r, w, key, place, sodium, cost), src, dst, force)


def open_file(src, dst, key, place = None, force = False, sodium = None):
    return _file(lambda r, w: open_stream(r, w, key, place, sodium), src, dst, force)


def plain_size(size, chunk):
    """The size of the content of a sealed file of `size` bytes, or None when the file is too short to be whole."""
    body = size - FIXED - SSHDR
    if body < ABYTES:
        return None
    chunks = max(1, -(-body // (chunk + ABYTES)))
    return body - chunks * ABYTES


############################################################################################################
# small helpers

def _read_yaml(path):
    import yaml
    try:
        with open(path, 'r', encoding = 'utf-8') as f:
            return yaml.safe_load(f) or {}
    except (OSError, ValueError):
        return {}


def _control(ctx):
    return (ctx or {}).get('control') or {}


def _free_threaded():
    return bool(sysconfig.get_config_var('Py_GIL_DISABLED'))


def _system():
    """(windows | macos | linux | <sys.platform>, the words of ID and ID_LIKE of /etc/os-release)."""
    if os.name == 'nt':
        return 'windows', set()
    if sys.platform == 'darwin':
        return 'macos', set()

    like = set()
    try:
        with open('/etc/os-release', 'r', encoding = 'utf-8') as f:
            for line in f:
                k, _, v = line.strip().partition('=')
                if k in ('ID', 'ID_LIKE'):
                    like |= set(v.strip('"\'').lower().split())
    except OSError:
        pass
    return ('linux' if sys.platform.startswith('linux') else sys.platform), like


def _err(text):
    return {'return': 1, 'error': text}


############################################################################################################
class Category(InitCategory):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    ########################################################################################################
    def _extensions(self):
        """(the extension a sealed file gets, every extension a sealed file is known by) - facts of _desc.yaml."""
        d = _read_yaml(DESC)
        ext = d.get('extension') or '.fpk'
        known = [ext] + [e for e in (d.get('extensions_read') or []) if e != ext]
        return ext, known

    def _hints(self):
        """The ways to a libsodium on this system, from the block `libsodium` of _desc.yaml: [(what, command, note)]."""
        d = _read_yaml(DESC).get('libsodium') or {}
        system, like = _system()
        out = []

        p = d.get('python_package') or {}
        if p.get('install'):
            out.append(('the Python package', p['install'], p.get('note') or ''))

        for s in d.get('system') or []:
            when = s.get('when') or {}
            if when.get('os') == system and (not when.get('like') or set(when['like']) & like):
                out.append(('the system\'s own library', s.get('install') or '', s.get('note') or ''))

        v = d.get('variable') or {}
        if v.get('name'):
            out.append(('a library file of your own', 'set %s to the file' % v['name'], v.get('note') or ''))
        return out

    def _no_libsodium(self, con, rows = None):
        """The answer of a command that needs libsodium where there is none: the ways to get one, then the error."""
        if rows is None:
            rows = providers()[1]
        if con:
            print('cMeta warning: no libsodium is reachable from this Python (%s%s, %s), so protected files stay closed here.'
                  % (platform.python_version(), ' free-threaded' if _free_threaded() else '', _system()[0]))
            for r in rows:
                print('cMeta warning:   %s: %s' % (r['name'], r['detail']))
            print('cMeta info: one of these gives it (nothing else in cMeta needs it):')
            for what, how, note in self._hints():
                print('cMeta info:   %s: %s' % (what, how))
                if note:
                    print('cMeta info:       %s' % note)
        return {'return': 1, 'works': False, 'providers': rows,
                'error': 'protected files need libsodium and this Python reaches none: "cx protection check" says how to get one'}

    def _key(self, ctx, key_file, key_env, key = None, identity = None, passphrase_file = None, passphrase_env = None):
        """The key of a command: --key=<a key kept as an artifact>, else --key_file, else the variable, else asked at
        the console. Never the command line."""
        if key:
            # A person's key seals no file: it opens the copies of the team keys that were made for it. That is said
            # before anything is asked - the passphrase was asked first, and then the command ended in a KeyError
            # (2026-12-07). What a key is, is no secret: the status says it.
            s = self.cm.access({'category': KEYS, 'command': 'status', 'arg1': key, 'con': False})
            if s['return'] > 0:
                return s
            row = (s.get('keys') or [{}])[0]
            if row.get('kind') != 'team':
                name = row.get('name') or key
                return _err('%s is a person\'s key: it seals no file itself - it opens the copies of the team keys that were made for it. '
                            'A file is sealed with a team\'s key (--key=<team key>; "cx protection.key status" lists them, and '
                            '"cx protection.key team <alias> --holders+=%s" makes one that this person alone opens), or with a key of '
                            'one\'s own (--key_file=<file>, or typed when no --key is given)' % (name, name))

            control = _control(ctx)
            ask = bool(control.get('con') and not control.get('quiet') and self.cm.utils.sys.console_input())
            got = {}                                          # the key is put here, never into an answer
            r = self.cm.access({'category': KEYS, 'command': 'open', 'arg1': key, 'identity': identity, 'ask': ask,
                                'passphrase_file': passphrase_file, 'passphrase_env': passphrase_env, 'into': got, 'con': False})
            if r['return'] > 0:
                return r
            if not got.get('key'):
                return _err('%s did not hand over a key to seal or open with' % r.get('name', key))
            return {'return': 0, 'key': got.pop('key'), 'from': 'the key %s' % r.get('name', key)}

        if key_file:
            try:
                with open(key_file, 'r', encoding = 'utf-8') as f:
                    key = f.readline().strip()
            except (OSError, ValueError) as e:
                return _err('the key file is not read: %s' % e)
            if not key:
                return _err('the key file %s has an empty first line' % key_file)
            return {'return': 0, 'key': key, 'from': 'the file %s' % key_file}

        name = key_env or KEY_ENV
        key = (os.environ.get(name) or '').strip()
        if key:
            return {'return': 0, 'key': key, 'from': 'the variable %s' % name}
        if key_env:
            return _err('the variable %s is not set (or empty)' % name)

        control = _control(ctx)
        if control.get('con') and not control.get('quiet') and self.cm.utils.sys.console_input():
            try:
                key = self.cm.utils.sys.read_hidden('Key: ').strip()
            except (KeyboardInterrupt, EOFError):
                return _err('no key was typed')
            if key:
                return {'return': 0, 'key': key, 'from': 'the console'}

        return _err('no key: name its file with --key_file=<file>, or put it into the variable %s' % name)

    ########################################################################################################
    def check_(self, ctx):
        """Which libsodium this Python reaches for protected files, or what gives it one.

        Exit 0 when protected files work here, 1 when they do not. Nothing is installed or changed.
        """
        con = _control(ctx).get('con', False)
        try:
            found, rows = providers()
        except Refused as e:
            return _err('%s' % e)

        system, like = _system()
        facts = {'python': platform.python_version(), 'free_threaded': _free_threaded(), 'system': system,
                 'machine': platform.machine(), 'providers': rows}

        if con:
            print('cMeta info: Python %s%s on %s (%s)' % (facts['python'], ' free-threaded' if facts['free_threaded'] else '',
                                                           system + (' ' + '/'.join(sorted(like)) if like else ''), facts['machine']))
        if not found:
            return dict(self._no_libsodium(con, rows), **facts)

        if con:
            for r in rows:
                print('cMeta info:   %s: %s' % (r['name'], r['detail'] if r['works'] else 'not here (%s)' % r['detail']))
            print('cMeta info: protected files work here, through %s' % found[0].detail)
        return dict({'return': 0, 'works': True, 'through': found[0].name}, **facts)

    ########################################################################################################
    def newkey_(self, ctx, out = None):
        """A new key for sealing files: 256 random bits as 43 characters, and its fingerprint.

        Without --out the key is printed, alone on the first line: for a password manager. With --out=<file> it is
        written into a new file that only its owner reads (on Windows: with the rights of its folder) and only the
        fingerprint is printed. A key file that is there is never replaced.

        Args:
            out (str): The file to write the key into; it must not exist.
        """
        con = _control(ctx).get('con', False)
        key = new_key()
        mark = fingerprint(key)

        if not out:
            if con:
                print(key)
                print('cMeta info: fingerprint %s (what may be said of this key; the key itself opens the files)' % mark)
            return {'return': 0, 'key': key, 'fingerprint': mark}

        path = os.path.abspath(out)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return _err('%s is there already: a key file is never replaced' % path)
        except OSError as e:
            return _err('the key file is not made: %s' % e)
        with os.fdopen(fd, 'w', encoding = 'utf-8', newline = '\n') as f:
            f.write(key + '\n')

        if con:
            print('cMeta info: a new key is in %s, fingerprint %s' % (path, mark))
            print('cMeta info: whoever reads that file opens everything sealed with it; without it nothing opens')
        return {'return': 0, 'file': path, 'fingerprint': mark}

    ########################################################################################################
    def encode_(self, ctx, arg1 = None, arg2 = None, key = None, key_file = None, key_env = None, place = None, force = False, f = False,
                identity = None, passphrase_file = None, passphrase_env = None):
        """Seal a file with a key: <file> -> <file><extension>, or the second name.

        The file itself stays as it is. The key is a generated one (cx protection newkey); it comes from
        --key (a key kept as an artifact: cx protection.key), else --key_file, else the variable
        CMETA_PROTECTION_KEY, else it is asked at the console.

        Args:
            arg1 (str): The file to seal.
            arg2 (str): The sealed file to make (default: the file's name with the extension of sealed files).
            key (str): A key kept as an artifact of protection.key (a team's key): opened with the person's own key.
            key_file (str): A file whose first line is the key.
            key_env (str): The environment variable that holds the key, when it is not CMETA_PROTECTION_KEY.
            place (str): A text the sealed file is bound to: it opens only where the same text is given.
            force (bool): Replace a sealed file that is there (-f too).
            identity (str): With --key: the person's key that opens it (see cx protection.key open).
            passphrase_file (str): With --key: a file whose first line is the passphrase of the person's key.
            passphrase_env (str): With --key: the environment variable that holds that passphrase.
        """
        con = _control(ctx).get('con', False)
        if not arg1:
            return _err('which file? cx protection encode <file> [<sealed file>]')
        src = os.path.abspath(arg1)
        if not os.path.isfile(src):
            return _err('no such file: %s' % src)

        ext, _ = self._extensions()
        dst = os.path.abspath(arg2) if arg2 else src + ext
        if os.path.normcase(dst) == os.path.normcase(src):
            return _err('the sealed file needs a name of its own')

        r = self._key(ctx, key_file, key_env, key, identity, passphrase_file, passphrase_env)
        if r['return'] > 0:
            return r
        key = r['key']
        if not GENERATED.match(key):
            return _err('the key from %s is not a generated one (43 characters, as "cx protection newkey" makes): '
                        'a typed password would be guessed at the cost a file is sealed with here' % r['from'])

        try:
            sodium = provider()
        except Refused as e:
            return _err('%s' % e)
        except ImportError:
            return self._no_libsodium(con)

        try:
            n = seal_file(src, dst, key, place or None, bool(force or f), sodium)
        except (Refused, OSError) as e:
            return _err('not sealed: %s' % e)

        size = os.path.getsize(dst)
        if con:
            print('cMeta info: %s sealed into %s (%d -> %d bytes; the key\'s fingerprint is %s)' % (src, dst, n, size, fingerprint(key)))
        return {'return': 0, 'file': dst, 'plain_bytes': n, 'sealed_bytes': size, 'fingerprint': fingerprint(key)}

    ########################################################################################################
    def decode_(self, ctx, arg1 = None, arg2 = None, key = None, key_file = None, key_env = None, place = None, force = False, f = False,
                identity = None, passphrase_file = None, passphrase_env = None):
        """Open a sealed file with its key: <file><extension> -> <file>, or the second name.

        A wrong key, a changed or cut file and another place are refused, and then no file is made and a file
        that was there stays as it was.

        Args:
            arg1 (str): The sealed file.
            arg2 (str): The file to make (default: the sealed file's name without its extension).
            key (str): A key kept as an artifact of protection.key (a team's key): opened with the person's own key.
            key_file (str): A file whose first line is the key.
            key_env (str): The environment variable that holds the key, when it is not CMETA_PROTECTION_KEY.
            place (str): The text the file was sealed for, when it was sealed for a place.
            force (bool): Replace a file that is there (-f too).
            identity (str): With --key: the person's key that opens it (see cx protection.key open).
            passphrase_file (str): With --key: a file whose first line is the passphrase of the person's key.
            passphrase_env (str): With --key: the environment variable that holds that passphrase.
        """
        con = _control(ctx).get('con', False)
        if not arg1:
            return _err('which file? cx protection decode <sealed file> [<file>]')
        src = os.path.abspath(arg1)
        if not os.path.isfile(src):
            return _err('no such file: %s' % src)

        if arg2:
            dst = os.path.abspath(arg2)
        else:
            ext, known = self._extensions()
            cut = [e for e in known if src.lower().endswith(e.lower()) and len(os.path.basename(src)) > len(e)]
            if not cut:
                return _err('the name of %s does not end with %s: name the file to make' % (src, ' or '.join(known)))
            dst = src[:-len(cut[0])]
        if os.path.normcase(dst) == os.path.normcase(src):
            return _err('the opened file needs a name of its own')

        r = self._key(ctx, key_file, key_env, key, identity, passphrase_file, passphrase_env)
        if r['return'] > 0:
            return r
        key = r['key']

        try:
            sodium = provider()
        except Refused as e:
            return _err('%s' % e)
        except ImportError:
            return self._no_libsodium(con)

        try:
            n = open_file(src, dst, key, place or None, bool(force or f), sodium)
        except (Refused, OSError) as e:
            return _err('not opened: %s' % e)

        if con:
            print('cMeta info: %s opened into %s (%d bytes)' % (src, dst, n))
        return {'return': 0, 'file': dst, 'plain_bytes': n}

    ########################################################################################################
    def info_(self, ctx, arg1 = None):
        """What a sealed file says of itself: the form, the cost of its key, the sizes. No key and no libsodium.

        Args:
            arg1 (str): The sealed file.
        """
        con = _control(ctx).get('con', False)
        if not arg1:
            return _err('which file? cx protection info <sealed file>')
        src = os.path.abspath(arg1)
        if not os.path.isfile(src):
            return _err('no such file: %s' % src)

        size = os.path.getsize(src)
        with open(src, 'rb') as fh:
            facts = info(fh.read(FIXED))
        if facts is None:
            return _err('%s is not a sealed file in the header form (it does not start with PF2)' % src)

        plain = plain_size(size, facts['chunk']) if facts['known'] and facts['chunk'] > 0 else None
        kind = ('the low cost: sealed with a generated key' if facts['low_cost'] else
                'libsodium\'s moderate cost, as for a typed password (3 passes, 256 MB)' if (facts['ops'], facts['mem']) == (OPS_MODERATE, MEM_MODERATE) else
                'a cost of its own')
        if con:
            print('cMeta info: %s' % src)
            print('cMeta info:   form:    PF2, bytes %s%s' % (' '.join(str(b) for b in facts['form']), '' if facts['known'] else ' - NOT a form this code opens'))
            print('cMeta info:   key:     Argon2id, %d pass(es), %d bytes of memory - %s' % (facts['ops'], facts['mem'], kind))
            print('cMeta info:   chunks:  %d bytes each' % facts['chunk'])
            print('cMeta info:   salt:    %s' % facts['salt'])
            print('cMeta info:   size:    %d bytes sealed%s' % (size, (', %d bytes of content' % plain) if plain is not None else ', too short to be whole'))
        return dict({'return': 0, 'file': src, 'sealed_bytes': size, 'plain_bytes': plain}, **facts)

    ########################################################################################################
    def selftest_(self, ctx, big = None, work = None):
        """The checks of protected files on this machine, with every libsodium this Python reaches.

        Sizes around a chunk, refusals (another key, a changed byte, a changed header, a cut file, bytes after the
        end, a header that asks too much, another place), the two libsodium against each other, files on the disk
        (an output that is there, a failure that leaves no file) and the commands of this category. Throwaway keys
        and random bytes only; its folder is removed.

        Args:
            big (int): Also seal and open one file of that many MB as a stream.
            work (str): The folder for the test files (default: a new temporary one).
        """
        results = []

        def say(ok, text, detail = ''):
            results.append(bool(ok))
            print('%s  %s%s' % ('PASS' if ok else 'FAIL', text, ('  - ' + detail) if detail else ''), flush = True)

        def refused(call):
            try:
                call()
                return False
            except Refused:
                return True

        try:
            found, rows = providers()
        except Refused as e:
            return _err('%s' % e)
        print('system: %s, Python %s%s, %s' % (sys.platform, platform.python_version(), ' free-threaded' if _free_threaded() else '', platform.machine()))
        for r in rows:
            if not r['works']:
                print('note  %s is not here: %s' % (r['name'], r['detail'][:160]))
        say(bool(found), 'a libsodium is found', '; '.join('%s = %s' % (s.name, s.detail) for s in found))
        if not found:
            return self._no_libsodium(True, rows)

        key = new_key()
        sizes = [0, 1, 1310, CHUNK - 1, CHUNK, CHUNK + 1, 2 * CHUNK, 700000]
        plains = {n: os.urandom(n) for n in sizes}

        for s in found:
            say(all(unseal(seal(plains[n], key, sodium = s), key, sodium = s) == plains[n] for n in sizes),
                '%s: sealed and opened again, %d sizes from 0 to %d bytes' % (s.name, len(sizes), max(sizes)))
            blob = seal(plains[1310], key, sodium = s)
            say(info(blob[:FIXED])['low_cost'] and len(blob) == FIXED + SSHDR + 1310 + ABYTES and plain_size(len(blob), CHUNK) == 1310,
                '%s: the header names the low cost; 89 bytes are added' % s.name)
            say(refused(lambda: unseal(blob, new_key(), sodium = s)), '%s: another key is refused' % s.name)
            say(refused(lambda: unseal(blob[:100] + bytes([blob[100] ^ 1]) + blob[101:], key, sodium = s)), '%s: a changed byte is refused' % s.name)
            say(refused(lambda: unseal(blob[:8] + struct.pack('<Q', 2) + blob[16:], key, sodium = s)), '%s: a changed cost in the header is refused' % s.name)
            say(refused(lambda: unseal(blob[:-5], key, sodium = s)), '%s: a cut file is refused' % s.name)
            say(refused(lambda: unseal(blob + b'x', key, sodium = s)), '%s: bytes after the end are refused' % s.name)
            say(refused(lambda: unseal(blob[:16] + struct.pack('<Q', 1 << 40) + blob[24:], key, sodium = s)), '%s: a header that asks for 1 TiB is refused before any work' % s.name)
            say(refused(lambda: unseal(blob[:4] + bytes([2, 1, 1, 0]) + blob[8:], key, sodium = s)), '%s: a form this code does not know is refused' % s.name)

            at = seal(plains[1310], key, 'uid-a\n_desc.yaml', sodium = s)
            say(unseal(at, key, 'uid-a\n_desc.yaml', sodium = s) == plains[1310] and refused(lambda: unseal(at, key, 'uid-b\n_desc.yaml', sodium = s)),
                '%s: a file sealed for a place opens there and nowhere else' % s.name)

            t = time.perf_counter()
            try:                                                 # 256 MB of memory: a small machine may not give it
                typed = seal(plains[1310], 'a typed pass phrase', sodium = s, cost = (OPS_MODERATE, MEM_MODERATE))
                ok, why = unseal(typed, 'a typed pass phrase', sodium = s) == plains[1310] and not info(typed[:FIXED])['low_cost'], ''
            except Exception as e:
                ok, why = False, '%s: %s' % (type(e).__name__, e)
            say(ok, '%s: a file at the cost of a typed password (256 MB) opens by its own header' % s.name, why or '%.2f s' % (time.perf_counter() - t))
            say(refused(lambda: seal(plains[1310], 'a typed pass phrase', 'uid-a\n_desc.yaml', sodium = s, cost = (OPS_MODERATE, MEM_MODERATE))),
                '%s: a place with a typed password is refused (its salt would let a guess be checked without the cost)' % s.name)

            # a pair of halves, and a key sealed for a public half: what a copy of a key kept for a holder is
            public, private = s.box_pair()
            other = s.box_pair()
            box = s.box_seal(key.encode(), public)
            say(len(public) == HALF and len(private) == HALF and s.box_public(private) == public and len(box) == len(key) + BOX and
                s.box_open(box, public, private) == key.encode(),
                '%s: a key sealed for a public half (%d bytes) opens with its private half' % (s.name, len(box)))
            say(refused(lambda: s.box_open(box, other[0], other[1])) and refused(lambda: s.box_open(box[:-1] + bytes([box[-1] ^ 1]), public, private)) and
                refused(lambda: s.box_open(box[:40], public, private)),
                '%s: another pair, a changed copy and a cut copy are refused' % s.name)

            blobs = [seal(plains[1310], key, sodium = s) for _ in range(1000)]
            t = time.perf_counter()
            for x in blobs:
                unseal(x, key, sodium = s)
            say(True, '%s: 1000 files of 1310 bytes opened' % s.name, '%.3f s' % (time.perf_counter() - t))

        if len(found) == 2:
            a, c = found
            say(all(unseal(seal(plains[n], key, sodium = a), key, sodium = c) == plains[n] and
                    unseal(seal(plains[n], key, sodium = c), key, sodium = a) == plains[n] for n in sizes),
                'the two libsodium give the same files, both ways')
            (pa, sa), (pc, sc) = a.box_pair(), c.box_pair()
            say(c.box_open(a.box_seal(key.encode(), pc), pc, sc) == key.encode() and a.box_open(c.box_seal(key.encode(), pa), pa, sa) == key.encode() and
                a.box_public(sc) == pc and c.box_public(sa) == pa,
                'a key sealed for a public half through one libsodium opens through the other, both ways')

        own = not work
        work = os.path.abspath(work) if work else tempfile.mkdtemp(prefix = 'cmeta-protection-')
        os.makedirs(work, exist_ok = True)
        made = []

        def path(name):
            p = os.path.join(work, name)
            if os.path.exists(p):
                os.remove(p)
            made.append(p)
            return p

        def same(p, data):
            return os.path.isfile(p) and open(p, 'rb').read() == data

        try:
            # files on the disk
            s = found[0]
            src, sealed, back = path('plain.bin'), path('plain.bin.sealed'), path('plain.back')
            with open(src, 'wb') as fh:
                fh.write(plains[700000])
            seal_file(src, sealed, key, sodium = s)
            open_file(sealed, back, key, sodium = s)
            say(same(back, plains[700000]) and same(src, plains[700000]), 'a file sealed and opened on the disk; the file itself is untouched')
            say(refused(lambda: seal_file(src, sealed, key, sodium = s)) and refused(lambda: open_file(sealed, back, key, sodium = s)),
                'an output that is there is refused without --force')
            with open(back, 'wb') as fh:
                fh.write(b'what was there')
            say(refused(lambda: open_file(sealed, back, new_key(), force = True, sodium = s)) and same(back, b'what was there') and
                not [n for n in os.listdir(work) if '.tmp-' in n], 'a wrong key leaves the file that was there, and no temporary file')
            open_file(sealed, back, key, force = True, sodium = s)
            say(same(back, plains[700000]), '--force replaces it')

            # the commands of this category, as a caller reaches them
            kf, enc, dec = path('command.key'), path('plain.bin.cmd'), path('plain.cmd.back')
            r1 = self.cm.access({'category': CATEGORY, 'command': 'newkey', 'out': kf, 'con': False})
            r2 = self.cm.access({'category': CATEGORY, 'command': 'encode', 'arg1': src, 'arg2': enc, 'key_file': kf, 'con': False})
            r3 = self.cm.access({'category': CATEGORY, 'command': 'info', 'arg1': enc, 'con': False})
            r4 = self.cm.access({'category': CATEGORY, 'command': 'decode', 'arg1': enc, 'arg2': dec, 'key_file': kf, 'con': False})
            say(all(r.get('return') == 0 for r in (r1, r2, r3, r4)) and same(dec, plains[700000]) and r3.get('plain_bytes') == 700000 and
                r3.get('low_cost') and r2.get('fingerprint') == r1.get('fingerprint'), 'the commands newkey, encode, info, decode give the file back',
                '' if all(r.get('return') == 0 for r in (r1, r2, r3, r4)) else '; '.join(str(r.get('error')) for r in (r1, r2, r3, r4) if r.get('return')))
            r5 = self.cm.access({'category': CATEGORY, 'command': 'newkey', 'out': kf, 'con': False})
            say(r5.get('return', 0) > 0, 'newkey never replaces a key file')

            pw = path('typed.key')
            with open(pw, 'w', encoding = 'utf-8') as fh:
                fh.write('a typed pass phrase\n')
            r6 = self.cm.access({'category': CATEGORY, 'command': 'encode', 'arg1': src, 'arg2': path('typed.out'), 'key_file': pw, 'con': False})
            say(r6.get('return', 0) > 0 and not os.path.exists(os.path.join(work, 'typed.out')), 'encode refuses a key that is not a generated one')

            ext, known = self._extensions()
            named = os.path.join(work, 'note.txt' + ext)
            made.extend([named, os.path.join(work, 'note.txt')])
            with open(os.path.join(work, 'note.txt'), 'wb') as fh:
                fh.write(plains[1310])
            r7 = self.cm.access({'category': CATEGORY, 'command': 'encode', 'arg1': os.path.join(work, 'note.txt'), 'key_file': kf, 'con': False})
            os.remove(os.path.join(work, 'note.txt'))
            r8 = self.cm.access({'category': CATEGORY, 'command': 'decode', 'arg1': named, 'key_file': kf, 'con': False})
            say(r7.get('return') == 0 and r7.get('file') == named and r8.get('return') == 0 and same(os.path.join(work, 'note.txt'), plains[1310]),
                'the default names: note.txt -> note.txt%s -> note.txt' % ext)

            if big:
                big = int(big)
                src, sealed, back = path('big.bin'), path('big.bin' + ext), path('big.back')
                size, block = big * 1000000, os.urandom(1 << 20)
                digest = hashlib.sha256()
                with open(src, 'wb') as fh:
                    left = size
                    while left > 0:
                        piece = block[:min(left, len(block))]
                        fh.write(piece)
                        digest.update(piece)
                        left -= len(piece)
                t = time.perf_counter()
                seal_file(src, sealed, key, 'uid-a\nbig.bin', sodium = s)
                t_seal = time.perf_counter() - t
                say(os.path.getsize(sealed) == FIXED + SSHDR + size + ABYTES * max(1, -(-size // CHUNK)), 'a file of %d MB sealed as a stream' % big,
                    '%.0f MB/s' % (big / t_seal))
                t = time.perf_counter()
                open_file(sealed, back, key, 'uid-a\nbig.bin', sodium = s)
                t_open = time.perf_counter() - t
                check = hashlib.sha256()
                with open(back, 'rb') as fh:
                    for piece in iter(lambda: fh.read(1 << 20), b''):
                        check.update(piece)
                say(check.digest() == digest.digest(), 'opened again as a stream: the same bytes', '%.0f MB/s' % (big / t_open))
        finally:
            if own:
                shutil.rmtree(work, ignore_errors = True)
            else:
                for p in made:
                    if os.path.exists(p):
                        os.remove(p)

        failed = results.count(False)
        print('\n%d checks, %d failed (%s, through %s)' % (len(results), failed, sys.platform, ' and '.join(s.name for s in found)))
        r = {'return': 0, 'checks': len(results), 'failed': failed, 'through': [s.name for s in found]}
        if failed:
            r.update({'return': 1, 'error': '%d of %d checks of protected files failed on this machine' % (failed, len(results))})
        return r
