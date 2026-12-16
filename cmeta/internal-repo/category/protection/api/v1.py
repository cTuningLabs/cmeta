"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

protection - files sealed with a key (README.md). The first piece (2026-12-01): one file.

    cx protection check                              which libsodium this Python reaches, or what gives it one
    cx protection selftest [--big=<MB>]              the checks of the format, with every libsodium found here
    cx protection newkey [--out=<file>]              a new key (256 random bits as 43 characters) and its fingerprint
    cx protection encode <file> [<sealed file>]      <file> sealed; by default into <file><extension>
    cx protection encode <file> --for=<key>          <file> sealed FOR a person's or a team's key: no secret is needed
    cx protection encode <file>                      no key named: FOR the key to lock for, else FOR my own key
    cx protection decode <sealed file> [<file>]      opened again
    cx protection open <sealed file> [--unattended]  does a file sealed FOR keys open here? Its content is never shown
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

ENCODE WITH NO KEY NAMED - none of --for, --key, --key_file, --key_env, --key_typed, and the variable not set: when
this machine says who I am (--identity for the one command, else the variable CMETA_PROTECTION_IDENTITY, else
protection_identity of the default config, which `cx protection.key identity` writes), the file is sealed FOR my
own key, as --for=<my key> seals it, and one warning line names that key. When nothing says who I am, the key is
asked at the console as before. --key_typed asks it there in any case: a key of one's own, typed. Before who I am
comes the key to lock for, when this machine says one (protection_lock_for of the default config, which `cx
protection.key lock_for <key>` writes; 2026-12-14): a person's or a team's key, apart from who I am - --identity on
the command still comes before it.

SEALED FOR KEYS (--for=<a person's or a team's key>; one more reader with each --for+=<key>): a key is made for
this one file, the content is sealed with it in the form above, and that key is sealed once for the public half of
each reader and written in front of the content, in a description that names the readers. Such a file starts with
CMLOCK1 (the form the task lock-file of cMeta AOps writes: one form for both). Sealing needs no private half and no
passphrase: an import at night, a machine that holds public halves alone. `decode` opens such a file for the person
I am - with my own key when the file was sealed for it, else with a team's key I hold a copy of - and for a team's
key given in a file (its recovery copy). A team's pair of halves is worked out from its key (team_pair), so whoever
holds the team's key opens what was sealed for the team, also a member who joined later.

OPENED INTO MEMORY, AND BY ITSELF (`open`, 2026-12-15): `open` says whether a file sealed for keys opens here, and
makes no file. Code of the same process hands over a dictionary (into = {}) and finds the content in it - a secret
that a server or a task needs in its own memory and nowhere else; what the command answers can be printed, logged
or sent anywhere. With --unattended the file is opened with a person's key of this cMeta home whose private half is
kept WITHOUT a passphrase (a machine's own key) and that the file was sealed for, and nothing is ever asked: a
server has no console. A file that names no such key is refused, with the keys it is sealed for.

libsodium comes from PyNaCl when it is installed, else from a libsodium library through ctypes (the standard
library): CMETA_LIBSODIUM names its file, else the system's own is looked for. CMETA_PROTECT_PROVIDER=pynacl|ctypes
forces one. Nothing else is needed. Without any libsodium, `check` says what gives one and `info` still reads a
header; cMeta itself is not affected.
"""

import base64
import ctypes
import ctypes.util
import datetime
import hashlib
import io
import json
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

# A file sealed FOR keys: what it starts with, the largest description of its readers that is read, and the person
# string that works a team's pair of halves out of the team's key. One rule wherever a team's key is kept: a second
# one would make files that the other side cannot open.
LOCK_MAGIC, LOCK_LIMIT = b'CMLOCK1\n', 4 * 1000 * 1000
TEAM_BOX = b'cmeta-team-box-1'
INTO_LIMIT = 64 * 1000 * 1000                    # the largest sealed file `open` reads into memory: a secret, settings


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
# a file sealed FOR keys: a key of its own, sealed once for the public half of each reader and kept inside the file

def public_fingerprint(public):
    """What is said of a public half: 12 characters of its SHA-256."""
    return hashlib.sha256(public).hexdigest()[:12]


def team_pair(sodium, key):
    """The pair of halves of a team's key: (the public half, the private half). The private half is worked out from
    the key itself (BLAKE2b, 32 bytes, with a person string of its own), the public half from the private one. So
    whoever holds the team's key has the pair - today or later - and anyone seals something FOR the team with the
    public half alone. Nothing new is kept secret."""
    if not isinstance(key, str) or not GENERATED.match(key):
        raise Refused('a team\'s pair of halves is worked out from a generated key (43 characters), from nothing else')
    private = hashlib.blake2b(key.encode('ascii'), digest_size = HALF, person = TEAM_BOX).digest()
    return sodium.box_public(private), private


def _words(text, most = 200):
    """A text taken from a file, as it may be shown: what a console could take for a command is replaced."""
    return ''.join(c if c.isprintable() else '?' for c in str(text))[:most]


def readers_head(readers, content, key, sodium):
    """What a file sealed for readers starts with, and the description inside it: (bytes, dictionary). `key` is the
    key of this one file; it is sealed once for each reader's public half. readers: [{'key': the name of the
    reader's key, 'kind': person | team, 'who': words, 'public': 32 bytes}]."""
    rows, seen = [], set()
    for r in readers or []:
        name, public = str(r.get('key') or '').strip(), r.get('public')
        if not name:
            raise Refused('a reader without a name: nothing was sealed')
        if not isinstance(public, bytes) or len(public) != HALF:
            raise Refused('%s has no public half (32 bytes): nothing can be sealed for it' % name)
        if public in seen:
            continue
        seen.add(public)
        rows.append({'key': name, 'kind': str(r.get('kind') or ''), 'who': str(r.get('who') or ''),
                     'public_fingerprint': public_fingerprint(public),
                     'box': base64.b64encode(sodium.box_seal(key.encode('ascii'), public)).decode()})
    if not rows:
        raise Refused('nobody could open it: no reader was named')

    description = {
        'format': 1,
        'content': dict(content or {}),
        'locked': datetime.datetime.now().astimezone().replace(microsecond = 0).isoformat(),
        'for': {'key': rows[0]['key'], 'kind': rows[0]['kind'], 'team': rows[0]['who'] if rows[0]['kind'] == 'team' else ''},
        'key_fingerprint': fingerprint(key),
        'holders': rows,
        'not_sealed_for': [],
    }
    raw = json.dumps(description, ensure_ascii = False, indent = 1).encode('utf-8')
    return LOCK_MAGIC + struct.pack('>I', len(raw)) + raw, description


def read_readers(read):
    """The description of a file sealed for readers, from read(n) at the start of the file: (dictionary, how many
    bytes of the file it takes - the sealed content begins there). No key is needed. Refused: not such a file, a
    cut or a changed one."""
    head = read(len(LOCK_MAGIC) + 4)
    if len(head) < len(LOCK_MAGIC) + 4 or head[:len(LOCK_MAGIC)] != LOCK_MAGIC:
        raise Refused('not a file sealed for readers (it does not start with CMLOCK1)')
    n = struct.unpack('>I', head[len(LOCK_MAGIC):])[0]
    if not 2 <= n <= LOCK_LIMIT:
        raise Refused('not a file sealed for readers that this code reads (its description would be %d bytes)' % n)
    raw = read(n)
    try:
        d = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError, RecursionError):
        d = None
    holders = d.get('holders') if isinstance(d, dict) else None
    if len(raw) != n or type(d.get('format') if isinstance(d, dict) else None) is not int or d['format'] != 1 or \
            not isinstance(holders, list) or \
            not all(isinstance(h, dict) and isinstance(h.get('key'), str) and isinstance(h.get('box'), str) for h in holders):
        raise Refused('the description of the readers cannot be read: the file is cut or changed')
    return d, len(LOCK_MAGIC) + 4 + n


def reader_key(description, entry, public, private, sodium):
    """The key of a file sealed for readers, from the copy kept for one of them (`entry` of the description's
    holders), opened with that reader's pair of halves. Refused: a copy that does not open with this pair, and a
    copy that opens but does not hold the key this file names (the copy of another file put in its place)."""
    try:
        box = base64.b64decode(entry['box'].encode('ascii'), validate = True)
    except (ValueError, UnicodeEncodeError):
        raise Refused('the copy of the file\'s key kept for %s cannot be read: the file was changed' % _words(entry.get('key')))
    key = sodium.box_open(box, public, private).decode('ascii', 'replace')
    if not GENERATED.match(key) or fingerprint(key) != description.get('key_fingerprint'):
        raise Refused('the copy kept for %s does not hold the key of this file (the copy of another file was put in its place?)'
                      % _words(entry.get('key')))
    return key


def seal_for_stream(read, write, readers, content = None, sodium = None):
    """Plain bytes from read(n) sealed into write(bytes) FOR readers: a key is made for this one stream, the
    description with that key sealed for each reader is written first, then the content sealed with the key as
    seal_stream seals it. No private half and no passphrase. Returns (the plain bytes, the description)."""
    sodium = sodium or provider()
    key = new_key()
    head, description = readers_head(readers, content, key, sodium)
    write(head)
    return seal_stream(read, write, key, None, sodium), description


def seal_for_file(src, dst, readers, force = False, sodium = None):
    """src sealed into dst for readers (seal_for_stream); the file itself stays. Returns (the plain bytes, the
    description). A file that changes while it is read is refused, and then nothing is made."""
    size, told = os.path.getsize(src), {}

    def work(read, write):
        total, told['description'] = seal_for_stream(read, write, readers, {'name': os.path.basename(src), 'kind': 'file', 'bytes': size}, sodium)
        if total != size:
            raise Refused('the file changed while it was sealed (%d bytes read, %d expected)' % (total, size))
        return total

    return _file(work, src, dst, force), told['description']


def open_for_file(src, dst, description, key, force = False, sodium = None):
    """A file sealed for readers opened into dst with its own key (reader_key), which was taken from `description`:
    the file must still start with that description."""
    def work(read, write):
        if read_readers(read)[0] != description:
            raise Refused('the file changed while it was opened')
        return open_stream(read, write, key, None, sodium)

    return _file(work, src, dst, force)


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

    def _key(self, ctx, key_file, key_env, key = None, identity = None, passphrase_file = None, passphrase_env = None, typed = False,
             repeat = None):
        """The key of a command: --key=<a key kept as an artifact>, else --key_file, else the variable, else asked at
        the console. Never the command line. typed (--key_typed of encode): asked at the console and nowhere else."""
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
                            'A file is sealed FOR this person with --for=%s (no passphrase is needed for that), with a team\'s key '
                            '(--key=<team key>; "cx protection.key status" lists them, and '
                            '"cx protection.key team <alias> --holders+=%s" makes one that this person alone opens), or with a key of '
                            'one\'s own (--key_file=<file>, or typed at the console: --key_typed)' % (name, name, name))

            control = _control(ctx)
            ask = bool(control.get('con') and not control.get('quiet') and self.cm.utils.sys.console_input())
            got = {}                                          # the key is put here, never into an answer
            words = {'category': KEYS, 'command': 'open', 'arg1': key, 'identity': identity, 'ask': ask,
                     'passphrase_file': passphrase_file, 'passphrase_env': passphrase_env, 'into': got, 'con': False}
            if repeat is not None:
                words['repeat'] = repeat
            r = self.cm.access(words)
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
        if not typed:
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
            if typed:
                return _err('no key was typed')
        elif typed:
            return _err('--key_typed asks the key at the console, and there is none here (the input is closed, or -q): '
                        '--key_file=<file> or the variable %s give a key without a console' % KEY_ENV)

        return _err('no key: name its file with --key_file=<file>, or put it into the variable %s' % name)

    def _me(self, identity = None):
        """The key a file with no key named is sealed for: ({key, kind, private, said_by, lock_for} of that key,
        None), (None, None) when nothing says one, or (None, the error). In this order: --identity for the one
        command (who I am); else the key to lock for (protection_lock_for of the default config, cx protection.key
        lock_for: a person's or a team's key, apart from who I am); else who I am as the category protection.key
        says it (the variable CMETA_PROTECTION_IDENTITY, else protection_identity of the default config). Never
        guessed: a name that is no key here, or a team's key named as who I am, is an error that seals nothing -
        a key to lock for that is gone is never replaced by who I am. Nothing secret is read and nothing is asked."""
        said, where = str(identity or '').strip(), '--identity'
        if not said:
            r = self.cm.access({'category': KEYS, 'command': 'lock_for', 'con': False})
            if r['return'] > 0:
                return None, r
            lock, lock_where = str(r.get('lock_for') or '').strip(), str(r.get('lock_for_from') or '')
            if lock:
                rest = ('with no key named, a file is sealed for the key to lock for on this machine, and nothing was sealed: '
                        '--for=<key> names the reader, --key_typed takes a key typed at the console, '
                        '"cx protection.key lock_for <key>" says another one, "cx protection.key lock_for --unset" removes it')
                s = self.cm.access({'category': KEYS, 'command': 'status', 'arg1': lock, 'con': False})
                if s['return'] > 0:
                    return None, _err('%s - it is named as the key to lock for (by %s); %s' % (s.get('error'), lock_where, rest))
                row = (s.get('keys') or [{}])[0]
                return {'key': row['name'], 'kind': row.get('kind'), 'private': str(row.get('private') or ''), 'said_by': lock_where,
                        'lock_for': True}, None
        if not said:
            r = self.cm.access({'category': KEYS, 'command': 'identity', 'con': False})
            if r['return'] > 0:
                return None, r
            said, where = str(r.get('identity') or '').strip(), str(r.get('identity_from') or '')
        if not said:
            return None, None

        rest = ('with no key named, a file is sealed for the key that says who I am on this machine, and nothing was sealed: '
                '--for=<key> names the reader, --key_typed takes a key typed at the console, '
                '"cx protection.key identity <person key>" says who I am')
        s = self.cm.access({'category': KEYS, 'command': 'status', 'arg1': said, 'con': False})
        if s['return'] > 0:
            return None, _err('%s - it is named as who I am (by %s); %s' % (s.get('error'), where, rest))
        row = (s.get('keys') or [{}])[0]
        if row.get('kind') != 'person':
            return None, _err('%s is a team\'s key, and it is named as who I am (by %s): that is a person\'s key; %s'
                              % (row.get('name') or said, where, rest))
        return {'key': row['name'], 'kind': 'person', 'private': str(row.get('private') or ''), 'said_by': where, 'lock_for': False}, None

    def _readers(self, names):
        """The readers a file is sealed for (--for): ([{key, kind, who, public}], None) or (None, the error). A
        person's key gives its public half, a team's key the public half recorded in it. Nothing secret is read and
        nothing is asked; a key that cannot be sealed for stops the command - no reader is left out silently."""
        wanted = [names] if isinstance(names, str) else list(names) if isinstance(names, (list, tuple)) else []
        wanted = [str(n).strip() for n in wanted]
        if not wanted or not all(wanted):
            return None, _err('for whom? --for=<a person\'s or a team\'s key>, once more with --for+=<key> for each further reader '
                              '("cx protection.key status" lists the keys of this machine)')

        readers, seen = [], set()
        for name in wanted:
            s = self.cm.access({'category': KEYS, 'command': 'status', 'arg1': name, 'con': False})
            if s['return'] > 0:
                return None, s
            row = (s.get('keys') or [{}])[0]
            full = row.get('name') or name
            if full in seen:
                continue
            seen.add(full)

            try:
                public = base64.b64decode(str(row.get('public') or '').encode('ascii', 'replace'), validate = True)
            except ValueError:
                public = b''
            if len(public) != HALF:
                if row.get('kind') == 'team':
                    return None, _err('the team\'s key %s has no public half recorded yet: cx protection.key team "%s" --public '
                                      'records it (a holder opens the key once for that); then anyone seals for the team' % (full, full))
                return None, _err('%s has no public half in its description (32 bytes as base64): nothing can be sealed for it' % full)
            readers.append({'key': full, 'kind': row.get('kind'), 'public': public,
                            'who': row.get('team') if row.get('kind') == 'team' else row.get('who')})
        return readers, None

    def _copy_of(self, holders, uid, mark, kinds):
        """The copy of a file's key kept for one key, among the readers of the file (`holders` of its description),
        or None: found by the UID of the key, else by the fingerprint of its public half (the same key recorded on
        another machine under another UID). A copy without a kind is a person's (as lock-file writes it)."""
        split = self.cm.utils.names.split_cmeta_name

        for h in holders:
            if (h.get('kind') or 'person') in kinds and uid and split(h['key'])[1] == uid:
                return h
        for h in holders:
            if (h.get('kind') or 'person') in kinds and mark and h.get('public_fingerprint') == mark:
                return h
        return None

    def _reader_key(self, ctx, d, sodium, key, key_file, key_env, identity, passphrase_file, passphrase_env, repeat = None, ask = False):
        """The key of a file sealed for readers (its description `d`), from the copy kept for one of them:
        {'return': 0, 'key', 'with'} or the error. Who opens it, in this order and never guessed:

          --key=<a team's key>       that team's copy, the team's key opened by the person I am
          --key_file / --key_env     a team's key itself (its recovery copy): the team's pair is worked out from it
          neither                    the person I am (--identity, else what `cx protection.key status` says): my own
                                     copy when the file was sealed for my key, else the copy of a team's key I hold

        A copy is found by the UID of its key, else by the fingerprint of the public half (the same key recorded on
        another machine under another UID). What does not fit is said before any passphrase is asked. `ask`: the
        passphrase may be asked at the console also when the caller's own lines are off (code that calls `open`
        for a person at a console); a command typed by a person asks by itself."""
        split = self.cm.utils.names.split_cmeta_name
        holders = d['holders']
        said = _words(', '.join(h['key'] for h in holders) or 'nobody', 600)

        def copy_of(uid, mark, kinds):
            return self._copy_of(holders, uid, mark, kinds)

        if not key and (key_file or key_env):
            r = self._key(ctx, key_file, key_env)
            if r['return'] > 0:
                return r
            try:
                public, private = team_pair(sodium, r['key'])
            except Refused:
                return _err('the key from %s is not a team\'s key (43 characters, as "cx protection newkey" makes): '
                            'this file is sealed for readers and opens with: %s' % (r['from'], said))
            h = copy_of('', public_fingerprint(public), ('team',))
            if h is None:
                return _err('the key from %s is not a key this file is sealed for. It opens with: %s' % (r['from'], said))
            try:
                return {'return': 0, 'key': reader_key(d, h, public, private, sodium), 'with': 'the team\'s key from %s (%s)' % (r['from'], _words(h['key']))}
            except Refused as e:
                return _err('not opened: %s' % e)

        s = self.cm.access({'category': KEYS, 'command': 'status', 'con': False})
        if s['return'] > 0:
            return s
        rows = s.get('keys') or []

        name = str(identity or s.get('identity') or '').strip()
        if not name:
            here = [k['name'] for k in rows if k.get('kind') == 'person' and str(k.get('private')).startswith(('sealed by', 'a plain file'))]
            return _err('which person\'s key opens it? --identity=<person key>, or the variable CMETA_PROTECTION_IDENTITY, or '
                        '"cx protection.key identity <person key>" says who I am on this machine. %s. This file opens with: %s'
                        % (('With a private half on this machine: ' + '; '.join(here)) if here else
                           'No person\'s key with a private half is on this machine', said))
        m = self.cm.access({'category': KEYS, 'command': 'status', 'arg1': name, 'con': False})
        if m['return'] > 0:
            return m
        me = (m.get('keys') or [{}])[0]
        if me.get('kind') != 'person':
            return _err('%s is a team\'s key: --identity names the person\'s key that opens the file (a team\'s key is named with --key)' % me.get('name'))
        mine = split(me['name'])[1]

        if key:
            t = self.cm.access({'category': KEYS, 'command': 'status', 'arg1': key, 'con': False})
            if t['return'] > 0:
                return t
            team = (t.get('keys') or [{}])[0]
            if team.get('kind') != 'team':
                return _err('%s is a person\'s key: --identity=<person key> says whose key opens the file; --key names a team\'s key' % team.get('name'))
            h = copy_of(split(team['name'])[1], team.get('public_fingerprint'), ('team',))
            if h is None:
                return _err('this file is not sealed for %s. It opens with: %s' % (team['name'], said))
            own, teams = None, [(team, h)]
        else:
            own, teams = copy_of(mine, me.get('public_fingerprint'), ('person',)), []
            if own is None:
                for k in rows:
                    if k.get('kind') == 'team' and any(split(x.get('key'))[1] == mine for x in k.get('holders') or []):
                        h = copy_of(split(k['name'])[1], k.get('public_fingerprint'), ('team',))
                        if h is not None:
                            teams.append((k, h))
            if own is None and not teams:
                return _err('this file is not sealed for %s, nor for a team\'s key that %s holds a copy of on this machine. It opens with: %s'
                            % (me['name'], me['name'], said))

        control = _control(ctx)
        ask = bool(ask) or bool(control.get('con') and not control.get('quiet') and self.cm.utils.sys.console_input())
        got = {}                                              # a key is put here, never into an answer
        words = {'category': KEYS, 'command': 'open', 'identity': me['name'], 'ask': ask, 'passphrase_file': passphrase_file,
                 'passphrase_env': passphrase_env, 'into': got, 'con': False}
        if repeat is not None:
            words['repeat'] = repeat
        try:
            if own is not None:
                r = self.cm.access(dict(words, arg1 = me['name']))
                if r['return'] > 0:
                    return r
                public = base64.b64decode(str(me.get('public') or '').encode('ascii', 'replace'))
                return {'return': 0, 'key': reader_key(d, own, public, got.pop('private'), sodium), 'with': me['name']}

            team, h = teams[0]
            r = self.cm.access(dict(words, arg1 = team['name']))
            if r['return'] > 0:
                return r
            public, private = team_pair(sodium, got.pop('key'))
            return {'return': 0, 'key': reader_key(d, h, public, private, sodium), 'with': '%s, opened by %s' % (team['name'], me['name'])}
        except (Refused, ValueError, KeyError) as e:
            return _err('not opened: %s' % e)
        finally:
            got.clear()

    def _unattended_key(self, d, sodium):
        """The key of a file sealed for readers (its description `d`), from a copy that opens BY ITSELF: the copy
        kept for a person's key of this cMeta home whose private half is kept without a passphrase (a machine's own
        key: cx protection.key person <alias> --no_passphrase). {'return': 0, 'key', 'with'} or the error;
        no_key_here in the error's answer says that no such key is among the readers (the file may be whole).

        Nothing is asked, at a console too, and no passphrase is taken from a file or a variable: only keys kept
        without one are tried. Who I am (protection_identity) plays no part - a machine's own key need not be the
        person at its console - and neither does a team's key: a file opens by itself only where it names the
        machine's own key. A copy is found as _reader_key finds it: by the UID of its key, else by the
        fingerprint of the public half. Two such keys open the same content: they are tried in the order of their
        names."""
        split = self.cm.utils.names.split_cmeta_name
        holders = d['holders']

        s = self.cm.access({'category': KEYS, 'command': 'status', 'con': False})
        if s['return'] > 0:
            return s
        people = [k for k in s.get('keys') or [] if k.get('kind') == 'person']
        plain = [k for k in people if k.get('private_sealed') == 'none']

        def copy_of(k):
            return self._copy_of(holders, split(k['name'])[1], k.get('public_fingerprint'), ('person',))

        ways = [(me, copy_of(me)) for me in plain if copy_of(me) is not None]
        if not ways:
            said = _words('; '.join('%s (%s, public fingerprint %s)' % (h['key'], h.get('kind') or 'person', h.get('public_fingerprint'))
                                    for h in holders) or 'nobody', 900)
            asked = [k['name'] for k in people if k.get('private_sealed') == 'passphrase' and copy_of(k) is not None]
            here = ('kept here without a passphrase: %s' % '; '.join(k['name'] for k in plain)) if plain else \
                'no person\'s key is kept here without a passphrase'
            return dict(_err('no key of this machine opens this file by itself. It is sealed for: %s. None of them is a person\'s key '
                             'of this cMeta home kept without a passphrase (%s%s), and nothing is asked here. "cx protection.key '
                             'status" lists the keys of this machine; a machine\'s own key is made with "cx protection.key person '
                             '<alias> --no_passphrase", and the file is then sealed again for it too (cx protection encode '
                             '--for=<key> --for+=<key>)'
                             % (said, here, ('; %s is here, with a passphrase' % '; '.join(asked)) if asked else '')),
                        no_key_here = True)

        failed = []
        for me, h in ways:
            got = {}                                          # the private half is put here, never into an answer
            try:
                r = self.cm.access({'category': KEYS, 'command': 'open', 'arg1': me['name'], 'ask': False, 'into': got, 'con': False})
                if r['return'] > 0:
                    failed.append('%s' % r.get('error'))
                    continue
                public = base64.b64decode(str(me.get('public') or '').encode('ascii', 'replace'))
                return {'return': 0, 'key': reader_key(d, h, public, got.pop('private'), sodium), 'with': me['name']}
            except (Refused, ValueError, KeyError) as e:
                failed.append('%s: %s' % (me['name'], e))
            finally:
                got.clear()
        return _err('not opened: %s' % '; '.join(failed))

    def _decode_for(self, ctx, src, dst, key, key_file, key_env, place, force, identity, passphrase_file, passphrase_env, repeat = None):
        """decode of a file sealed for readers (it starts with CMLOCK1)."""
        con = _control(ctx).get('con', False)
        if place:
            return _err('not opened: %s is sealed for readers; a place (--place) belongs to a file sealed with a key given directly' % src)
        try:
            with open(src, 'rb') as fh:
                d, _ = read_readers(fh.read)
        except (Refused, OSError) as e:
            return _err('not opened: %s' % e)
        if os.path.exists(dst) and not force:                 # said before a passphrase is asked
            return _err('not opened: %s is there already (--force replaces it)' % dst)

        try:
            sodium = provider()
        except Refused as e:
            return _err('%s' % e)
        except ImportError:
            return self._no_libsodium(con)

        r = self._reader_key(ctx, d, sodium, key, key_file, key_env, identity, passphrase_file, passphrase_env, repeat)
        if r['return'] > 0:
            return r
        try:
            n = open_for_file(src, dst, d, r.pop('key'), force, sodium)
        except (Refused, OSError) as e:
            return _err('not opened: %s' % e)

        if con:
            print('cMeta info: %s opened into %s (%d bytes) with %s' % (src, dst, n, r['with']))
        return {'return': 0, 'file': dst, 'plain_bytes': n, 'with': r['with']}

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
                identity = None, passphrase_file = None, passphrase_env = None, key_typed = False, repeat = None, **more):
        """Seal a file with a key, or FOR keys: <file> -> <file><extension>, or the second name.

        The file itself stays as it is. The key is a generated one (cx protection newkey); it comes from
        --key (a key kept as an artifact: cx protection.key), else --key_file, else the variable
        CMETA_PROTECTION_KEY.

        With --for=<a person's or a team's key> (--for+=<key> for each further reader) no key is given and nothing
        is asked: the file gets a key of its own, and that key is kept inside the sealed file once per reader,
        sealed for the reader's public half. It opens for the person whose key was named, and for whoever holds a
        copy of the team's key that was named (cx protection decode <sealed file>).

        With no key named at all, the file is sealed FOR the key to lock for when this machine says one
        (protection_lock_for of the default config: cx protection.key lock_for - a person's or a team's key), else
        FOR my own key when this machine says who I am (the variable CMETA_PROTECTION_IDENTITY, else
        protection_identity of the default config: cx protection.key identity); --identity on the command comes
        before both. A warning line names that key and what said it. When nothing says either, the key is asked
        at the console, as --key_typed asks it in any case.

        Args:
            arg1 (str): The file to seal.
            arg2 (str): The sealed file to make (default: the file's name with the extension of sealed files).
            for (list): Seal FOR these keys of protection.key (a person's or a team's), with their public halves.
            key (str): A key kept as an artifact of protection.key (a team's key): opened with the person's own key.
            key_file (str): A file whose first line is the key.
            key_env (str): The environment variable that holds the key, when it is not CMETA_PROTECTION_KEY.
            place (str): A text the sealed file is bound to: it opens only where the same text is given.
            force (bool): Replace a sealed file that is there (-f too).
            identity (str): With --key: the person's key that opens it (see cx protection.key open). With no key named: who I am, for this command (before the key to lock for).
            passphrase_file (str): With --key: a file whose first line is the passphrase of the person's key.
            passphrase_env (str): With --key: the environment variable that holds that passphrase.
            repeat (int): With --key: how many times its passphrase typed at the console is asked when it does not open (3).
            key_typed (bool): Ask the key at the console (a key of one's own, typed and not shown), whatever says who I am.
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

        # "for" is a word of Python: it comes among the other words of the request, never as a named parameter
        named = more.pop('for', None)
        if more:
            return _err('cx protection encode takes no %s (--help lists what it takes)' % ', '.join('--' + k for k in sorted(more)))

        if key_typed and (named is not None or key or key_file or key_env):
            return _err('--key_typed asks the key at the console: no other key is named with it (--for, --key, --key_file, --key_env)')

        # No key is named at all - no --for, --key, --key_file, --key_env, --key_typed, and the variable is not set: the
        # file is sealed FOR the key to lock for when this machine says one (cx protection.key lock_for; 2026-12-14),
        # else FOR my own key when this machine says who I am, and that is said in a warning (--identity on the
        # command comes before the key to lock for). When nothing says either, the key is asked at the console as
        # before. A place belongs to a key given directly: with --place the key is asked as before too.
        mine = None
        if named is None and not (key or key_file or key_env or key_typed or place) and not (os.environ.get(KEY_ENV) or '').strip():
            mine, e = self._me(identity)
            if e:
                return e
            if mine:
                named = [mine['key']]

        if named is not None:
            if key or key_file or key_env or place:
                return _err('--for seals the file for keys, with their public halves: no key is given with it '
                            '(--key, --key_file, --key_env) and no place (--place)')
            readers, e = self._readers(named)
            if e:
                if mine and mine['lock_for']:
                    return _err('%s (it is the key to lock for, said by %s): nothing was sealed' % (e.get('error'), mine['said_by']))
                return e
            try:
                sodium = provider()
            except Refused as e:
                return _err('%s' % e)
            except ImportError:
                return self._no_libsodium(con)

            if mine:
                if os.path.exists(dst) and not (force or f):      # said before the key is named: nothing would be sealed
                    return _err('not sealed: %s is there already (--force replaces it)' % dst)
                if con:
                    print('cMeta warning: the key %s is used by default (%s on this machine, said by %s%s): the file is sealed FOR it. '
                          '--for=<key> seals for another one, --key_typed takes a key typed at the console'
                          % (readers[0]['key'], 'the key to lock for' if mine['lock_for'] else 'who I am', mine['said_by'],
                             '' if mine['kind'] != 'person' or mine['private'].startswith(('sealed by', 'a plain file')) else
                             '; its private half is not on this machine'))

            try:
                n, d = seal_for_file(src, dst, readers, bool(force or f), sodium)
            except (Refused, OSError) as e:
                return _err('not sealed: %s' % e)

            size, names = os.path.getsize(dst), [h['key'] for h in d['holders']]
            if con:
                print('cMeta info: %s sealed into %s for %s (%d -> %d bytes; nothing secret was needed)' % (src, dst, ', '.join(names), n, size))
                print('cMeta info: it opens for the person whose key was named, and for whoever holds a copy of a team\'s key that was named'
                      if not mine else
                      'cMeta info: it opens for whoever holds a copy of the team\'s key %s' % readers[0]['key'] if mine['kind'] == 'team' else
                      'cMeta info: it opens with "cx protection decode" for the person whose key it is' if mine['lock_for'] else
                      'cMeta info: it opens with "cx protection decode" for the person I am on this machine')
            answer = {'return': 0, 'file': dst, 'plain_bytes': n, 'sealed_bytes': size, 'for': names, 'key_fingerprint': d['key_fingerprint']}
            if mine:
                answer.update({'default_key': readers[0]['key'], 'default_key_from': mine['said_by']})
            return answer

        r = self._key(ctx, key_file, key_env, key, identity, passphrase_file, passphrase_env, bool(key_typed), repeat)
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
                identity = None, passphrase_file = None, passphrase_env = None, repeat = None):
        """Open a sealed file with its key: <file><extension> -> <file>, or the second name.

        A wrong key, a changed or cut file and another place are refused, and then no file is made and a file
        that was there stays as it was.

        A file sealed FOR keys (cx protection encode --for) names its readers inside. It opens for the person I am
        (--identity, else the variable CMETA_PROTECTION_IDENTITY, else protection_identity of the default config):
        with my own key when the file was sealed for it, else with a team's key I hold a copy of. --key=<team key>
        names the team; --key_file / --key_env give a team's key itself (its recovery copy).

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
            repeat (int): With --key: how many times its passphrase typed at the console is asked when it does not open (3).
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

        # a sealed file says by its first bytes where its key comes from: a file sealed for readers keeps it inside
        try:
            with open(src, 'rb') as fh:
                first = fh.read(len(LOCK_MAGIC))
        except OSError as e:
            return _err('not opened: %s' % e)
        if first == LOCK_MAGIC:
            return self._decode_for(ctx, src, dst, key, key_file, key_env, place, bool(force or f), identity, passphrase_file, passphrase_env,
                                    repeat)

        r = self._key(ctx, key_file, key_env, key, identity, passphrase_file, passphrase_env, repeat = repeat)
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
    def open_(self, ctx, arg1 = None, unattended = False, identity = None, passphrase_file = None, passphrase_env = None, ask = False,
              into = None, repeat = None):
        """Does a file sealed FOR keys open here? It says yes - with which key, how many bytes - or why not. The
        content is never shown, and no file is made.

        Code of the same process hands over a dictionary (into) and finds the content there ("content", bytes): a
        secret that a server or a task needs in its own memory and nowhere else. Nothing of it is in the answer.

        With --unattended the file is opened BY ITSELF: with a person's key of this cMeta home whose private half
        is kept without a passphrase (a machine's own key: cx protection.key person <alias> --no_passphrase) and
        that the file was sealed for. Nothing is asked, at a console too, and no passphrase is taken from a file
        or a variable: what a server or a job at night can do. A file that names no such key is refused, with the
        keys it is sealed for - a team's key opens nothing by itself.

        Without it the file opens as `decode` opens it for the person I am (--identity, else the variable
        CMETA_PROTECTION_IDENTITY, else protection_identity of the default config): with my own key when the file
        was sealed for it, else with a team's key I hold a copy of. The passphrase comes from its file, else its
        variable, else the console.

        Args:
            arg1 (str): The sealed file: one sealed FOR keys (cx protection encode --for).
            unattended (bool): Open it by itself, with a key of this machine that needs no passphrase; nothing is asked.
            identity (str): Without --unattended: the person's key that opens it.
            passphrase_file (str): Without --unattended: a file whose first line is the passphrase of that key.
            passphrase_env (str): Without --unattended: the environment variable that holds that passphrase.
            ask (bool): Without --unattended: the passphrase may be asked at the console (a command typed by a person asks by itself).
            repeat (int): Without --unattended: how many times a passphrase typed at the console is asked when it does not open (3).
        """
        con = _control(ctx).get('con', False)
        if not arg1:
            return _err('which file? cx protection open <sealed file> [--unattended]')
        src = os.path.abspath(arg1)
        if not os.path.isfile(src):
            return _err('no such file: %s' % src)
        if unattended and (identity or passphrase_file or passphrase_env or ask or repeat is not None):
            return _err('--unattended opens the file by itself, with a key of this machine that needs no passphrase: nothing says '
                        'who I am with it, and no passphrase is given or asked (--identity, --passphrase_file, --passphrase_env, --repeat)')

        # the whole file once, into memory: its description and its content are then of one moment
        try:
            with open(src, 'rb') as fh:
                blob = fh.read(INTO_LIMIT + 1)
        except OSError as e:
            return _err('not opened: %s' % e)
        if len(blob) > INTO_LIMIT:
            return dict(_err('not opened: %s has more than %d bytes, and "open" reads a sealed file into memory (a secret, settings). '
                             '"cx protection decode" opens a file of any size into a file' % (src, INTO_LIMIT)), opens = False)
        if blob[:len(LOCK_MAGIC)] != LOCK_MAGIC:
            return dict(_err('not opened: %s is not a file sealed for keys (it does not start with CMLOCK1). "open" is for a file that '
                             '"cx protection encode --for" made; a file sealed with a key given directly opens with "cx protection decode"'
                             % src), opens = False, sealed_for_keys = False)

        stream = io.BytesIO(blob)
        try:
            d, _ = read_readers(stream.read)
        except Refused as e:
            return dict(_err('not opened: %s' % e), opens = False)
        readers = [{'key': h['key'], 'kind': h.get('kind') or 'person', 'who': h.get('who'), 'public_fingerprint': h.get('public_fingerprint')}
                   for h in d['holders']]
        told = {'opens': False, 'unattended': bool(unattended), 'for': readers}

        try:
            sodium = provider()
        except Refused as e:
            return dict(_err('%s' % e), **told)
        except ImportError:
            return dict(self._no_libsodium(con), **told)

        if unattended:
            r = self._unattended_key(d, sodium)
        else:
            r = self._reader_key(ctx, d, sodium, None, None, None, identity, passphrase_file, passphrase_env, repeat, ask)
        if r['return'] > 0:
            return dict(r, **told)

        # nothing is to be trusted before the whole content opened: only then is it handed over
        out = io.BytesIO() if isinstance(into, dict) else None
        try:
            n = open_stream(stream.read, out.write if out is not None else (lambda piece: None), r.pop('key'), None, sodium)
        except Refused as e:
            return dict(_err('not opened: %s' % e), **told)
        if out is not None:
            into['content'] = out.getvalue()

        if con:
            print('cMeta info: %s opens here%s with %s (%d bytes of content: not shown, and no file was made)'
                  % (src, ' by itself' if unattended else '', r['with'], n))
        return dict(told, **{'return': 0, 'file': src, 'opens': True, 'plain_bytes': n, 'with': r['with']})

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
        readers, start = None, 0
        with open(src, 'rb') as fh:
            if fh.read(len(LOCK_MAGIC)) == LOCK_MAGIC:           # sealed for readers: they are named in front
                fh.seek(0)
                try:
                    readers, start = read_readers(fh.read)
                except Refused as e:
                    return _err('%s: %s' % (src, e))
            fh.seek(start)
            facts = info(fh.read(FIXED))
        if facts is None:
            return _err('%s is not a sealed file in the header form (%s)' % (src, 'it does not start with PF2' if readers is None else
                                                                             'after the description of its readers no PF2 follows: it is cut or changed'))

        plain = plain_size(size - start, facts['chunk']) if facts['known'] and facts['chunk'] > 0 else None
        kind = ('the low cost: sealed with a generated key' if facts['low_cost'] else
                'libsodium\'s moderate cost, as for a typed password (3 passes, 256 MB)' if (facts['ops'], facts['mem']) == (OPS_MODERATE, MEM_MODERATE) else
                'a cost of its own')
        told = {}
        if readers is not None:
            content = readers.get('content') if isinstance(readers.get('content'), dict) else {}
            told = {'readers_inside': True, 'key_fingerprint': readers.get('key_fingerprint'), 'locked': readers.get('locked'),
                    'content': {'name': content.get('name'), 'kind': content.get('kind'), 'bytes': content.get('bytes')},
                    'for': [{'key': h['key'], 'kind': h.get('kind') or 'person', 'who': h.get('who'), 'public_fingerprint': h.get('public_fingerprint')}
                            for h in readers['holders']]}
        if con:
            print('cMeta info: %s' % src)
            if readers is not None:
                print('cMeta info:   sealed for readers: a key of its own is kept inside, once per reader (what the file says of itself; no key was needed)')
                print('cMeta info:   content: %s (%s, %s bytes), sealed %s' % (_words(told['content']['name']), _words(told['content']['kind']),
                                                                              _words(told['content']['bytes']), _words(told['locked'])))
                for h in told['for']:
                    print('cMeta info:   for:     %s (%s%s), public fingerprint %s' % (_words(h['key']), _words(h['kind']),
                                                                                    (': ' + _words(h['who'])) if h['who'] else '', _words(h['public_fingerprint'])))
                print('cMeta info:   it opens with "cx protection decode" for the person whose key is named, or who holds a copy of a team\'s key that is named')
            print('cMeta info:   form:    PF2, bytes %s%s' % (' '.join(str(b) for b in facts['form']), '' if facts['known'] else ' - NOT a form this code opens'))
            print('cMeta info:   key:     Argon2id, %d pass(es), %d bytes of memory - %s' % (facts['ops'], facts['mem'], kind))
            print('cMeta info:   chunks:  %d bytes each' % facts['chunk'])
            print('cMeta info:   salt:    %s' % facts['salt'])
            print('cMeta info:   size:    %d bytes sealed%s' % (size, (', %d bytes of content' % plain) if plain is not None else ', too short to be whole'))
        return dict({'return': 0, 'file': src, 'sealed_bytes': size, 'plain_bytes': plain}, **dict(facts, **told))

    ########################################################################################################
    def selftest_(self, ctx, big = None, work = None):
        """The checks of protected files on this machine, with every libsodium this Python reaches.

        Sizes around a chunk, refusals (another key, a changed byte, a changed header, a cut file, bytes after the
        end, a header that asks too much, another place), a file sealed for readers with their public halves alone
        (a person, a team whose pair is worked out from its key), the two libsodium against each other, files on the disk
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

            # a file sealed FOR readers: a key of its own inside, once per reader; a team's pair comes from its key
            team_key = new_key()
            t_public, t_private = team_pair(s, team_key)
            say(team_pair(s, team_key) == (t_public, t_private) and team_pair(s, new_key())[0] != t_public and s.box_public(t_private) == t_public and
                t_private == hashlib.blake2b(team_key.encode(), digest_size = 32, person = b'cmeta-team-box-1').digest() and
                refused(lambda: team_pair(s, 'a typed pass phrase')),
                '%s: a team\'s pair of halves is worked out from its key: the same key the same pair, another key another' % s.name)

            readers = [{'key': 'made-up-team-key', 'kind': 'team', 'who': 'a made-up team', 'public': t_public},
                       {'key': 'made-up-person-key', 'kind': 'person', 'who': 'a made-up person', 'public': public}]

            def for_readers(data, whom = readers):
                out = io.BytesIO()
                return seal_for_stream(io.BytesIO(data).read, out.write, whom, {'name': 'x', 'kind': 'file', 'bytes': len(data)}, s), out.getvalue()

            def by_reader(blob, name, pair):
                src, out = io.BytesIO(blob), io.BytesIO()
                d, _ = read_readers(src.read)
                open_stream(src.read, out.write, reader_key(d, [h for h in d['holders'] if h['key'] == name][0], pair[0], pair[1], s), None, s)
                return out.getvalue()

            (n, d), for_two = for_readers(plains[700000])
            say(n == 700000 and for_two.startswith(LOCK_MAGIC) and [h['key'] for h in d['holders']] == ['made-up-team-key', 'made-up-person-key'] and
                by_reader(for_two, 'made-up-person-key', (public, private)) == plains[700000] and
                by_reader(for_two, 'made-up-team-key', team_pair(s, team_key)) == plains[700000] and
                key.encode() not in for_two and team_key.encode() not in for_two,
                '%s: a file sealed for a team and a person with their public halves alone opens for each of them' % s.name)
            say(refused(lambda: by_reader(for_two, 'made-up-person-key', other)) and refused(lambda: by_reader(for_two, 'made-up-team-key', team_pair(s, new_key()))) and
                refused(lambda: by_reader(for_two, 'made-up-person-key', team_pair(s, team_key))),
                '%s: another person\'s halves, another team\'s key and a reader\'s copy opened by another reader are refused' % s.name)

            (_, d2), another = for_readers(plains[1310])
            start = read_readers(io.BytesIO(for_two).read)[1]
            swapped = dict(d, holders = [dict(d['holders'][0]), dict(d['holders'][1], box = d2['holders'][1]['box'])])
            raw = json.dumps(swapped).encode()
            say(refused(lambda: by_reader(LOCK_MAGIC + struct.pack('>I', len(raw)) + raw + for_two[start:], 'made-up-person-key', (public, private))),
                '%s: the copy of another file\'s key put in its place is refused' % s.name)
            say(refused(lambda: read_readers(io.BytesIO(for_two[:40]).read)) and refused(lambda: read_readers(io.BytesIO(for_two[:start - 3]).read)) and
                refused(lambda: read_readers(io.BytesIO(for_two[:8] + struct.pack('>I', 1 << 30) + for_two[12:]).read)) and
                refused(lambda: read_readers(io.BytesIO(blob).read)) and
                refused(lambda: by_reader(for_two[:start + 100] + bytes([for_two[start + 100] ^ 1]) + for_two[start + 101:], 'made-up-person-key', (public, private))) and
                refused(lambda: by_reader(for_two[:-5], 'made-up-person-key', (public, private))) and
                refused(lambda: by_reader(for_two + b'x', 'made-up-person-key', (public, private))),
                '%s: a cut or changed description, a changed byte of the content, a cut file and bytes after the end are refused' % s.name)
            say(refused(lambda: for_readers(plains[1], [])) and refused(lambda: for_readers(plains[1], [{'key': 'half', 'kind': 'person', 'public': public[:31]}])) and
                refused(lambda: for_readers(plains[1], [{'key': '', 'kind': 'person', 'public': public}])),
                '%s: nothing is sealed for nobody, for a public half that is not one, or for a reader without a name' % s.name)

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
            team_key = new_key()
            out = io.BytesIO()
            seal_for_stream(io.BytesIO(plains[CHUNK + 1]).read, out.write, [{'key': 'made-up-team-key', 'kind': 'team', 'public': team_pair(a, team_key)[0]}], None, a)
            src, back = io.BytesIO(out.getvalue()), io.BytesIO()
            d, _ = read_readers(src.read)
            open_stream(src.read, back.write, reader_key(d, d['holders'][0], *team_pair(c, team_key), c), None, c)
            say(team_pair(a, team_key) == team_pair(c, team_key) and back.getvalue() == plains[CHUNK + 1],
                'a team\'s pair of halves is the same through both, and a file sealed for the team through one opens through the other')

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
