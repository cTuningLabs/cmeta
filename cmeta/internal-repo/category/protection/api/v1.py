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
FINGERPRINT = re.compile(r'[0-9a-f]{12}')        # what is said of a key or of a public half (fingerprint, public_fingerprint)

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
    raise ImportError('no libsodium for protected files (%s) - pip install "cmeta[secure]", or the system\'s own libsodium '
                      '(CMETA_LIBSODIUM names its file); cx protection check says what fits here'
                      % '; '.join('%s: %s' % (r['name'], r['detail']) for r in rows))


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


def same_fingerprint(mark, said):
    """Whether a fingerprint (`mark`: twelve characters, as fingerprint and public_fingerprint make them) is the one
    that a description SAYS. A description is a file that a hand may write, and a hand may leave the quotes out:
    twelve digits without quotes are read as a number there - and YAML reads twelve characters as an octal number (a 0
    first, no 8 and no 9) and as a binary one (`0b` and ten digits) too. So the two are the same where they are equal
    - and where the said one is a whole number, and the mark is read as that number when it stands without quotes."""
    if not isinstance(mark, str):
        return False
    if mark == said:
        return True
    if isinstance(said, bool) or not isinstance(said, int) or not FINGERPRINT.fullmatch(mark):
        return False
    import yaml
    try:
        read = yaml.safe_load(mark)
    except yaml.YAMLError:
        return False
    return type(read) is int and read == said


def team_pair(sodium, key):
    """The pair of halves of a team's key: (the public half, the private half). The private half is worked out from
    the key itself (BLAKE2b, 32 bytes, with a person string of its own), the public half from the private one. So
    whoever holds the team's key has the pair - today or later - and anyone seals something FOR the team with the
    public half alone. Nothing new is kept secret."""
    if not isinstance(key, str) or not GENERATED.match(key):
        raise Refused('a team\'s pair of halves is worked out from a generated key (43 characters), from nothing else')
    private = hashlib.blake2b(key.encode('ascii'), digest_size = HALF, person = TEAM_BOX).digest()
    return sodium.box_public(private), private


def same_key(a, b):
    """Whether two names of keys name one key: by the UID where both carry one (`alias,UID` - a name changes, and the
    index reads an alias without its capitals), else by the whole name, read without its capitals."""
    a, b = str(a or '').strip().lower(), str(b or '').strip().lower()
    ua, ub = [n.rpartition(',')[2].strip() if ',' in n else n for n in (a, b)]
    ua, ub = [u if len(u) == 16 and all(c in '0123456789abcdef' for c in u) else '' for u in (ua, ub)]
    return ua == ub if ua and ub else a == b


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


# Every name of the engine's core (cmeta/protected.py) that this file asks for. A process that was not started again
# after the engine was upgraded - a server - runs this file on the core that it started with: where that core lacks
# one of them, the commands of a repository say so before anything is read or written (_repository) - a key file
# made and nothing sealed after it is worse than no command. (A story reads this list against the file itself.)
_CORE = ('CODE_LIST', 'GIT_ATTRIBUTES', 'GIT_LINE', 'KEY_FILE', 'KNOWN_AT', 'KNOWN_KEY', 'LIST_FILE', 'LIST_UNREAD', 'NEW_KEY',
         'NOTE', 'NOTE_HOURS', 'NOTE_NO_LIST', 'PINS', 'REKEY_BEFORE', 'REKEY_FOLDER', 'Refused', 'SUFFIX', 'Stopped', 'TWICE',
         'UID', '_machine_pin', '_meta_items', '_meta_waiting', '_norm', '_pins_ref', '_row_at', '_says_protected', '_tls',
         'code_files', 'folder_in_list', 'folders_registered_as', 'forget_list_number', 'forget_protected', 'git_attributes',
         'gone_said', 'home_of', 'index_not_clear', 'keep_known', 'keep_machine_note', 'keep_new_key', 'keep_protected', 'kept_at',
         'key_file_mark', 'key_file_readers', 'key_in_file', 'key_said', 'keys_handed', 'known_at', 'known_key', 'known_uid',
         'lines_naming', 'list_look', 'list_mark', 'list_of', 'machine_memory', 'machine_note', 'memory_fault',
         'not_as_registered', 'note_is_for', 'note_name', 'note_names_a_list', 'number_of_this_machine', 'older_list',
         'older_said', 'opened_by_this_command', 'other_than_registered', 'pin_of', 'plan', 'put_machine_note_back',
         'readers_differ', 'refresh', 'registered_as', 'rekey_begin', 'rekey_finish', 'rekey_flip', 'rekey_plan', 'rekey_said',
         'rekey_stage', 'rekey_state', 'rekey_swept', 'rekey_undo', 'remember_opened', 'rows', 'seal_repository', 'sealed_list',
         'set_keys', 'sodium_ok', 'status', 'stays_locked_at', 'strict', 'subdir_in_list', 'suspend', 'take_new_pin', 'turn',
         'unseal_repository', 'vouch_code', 'vouched_code_report', 'write_key_file')
A_PIN = re.compile(r'^[0-9a-f]{64}\Z')                  # the whole fingerprint of a repository key (protected.pin_of)
NOT_A_READER = ('%s: no new key is taken. Whoever takes a new key holds it, and looks at the end whether every file opens with '
                'it - name a key that opens it here too, or let a reader who stays run this command')
OLDER_CORE = ('this process runs the engine of before this command - it was not started again after the engine was '
              'upgraded: nothing is done (start it again, or ask from a shell)')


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
                            'who': row.get('team') if row.get('kind') == 'team' else row.get('who'),
                            # (said, never sealed: the folder of the key artifact that was found, the name that was typed)
                            'at': row.get('path'), 'asked': name})
        return readers, None

    def _copy_of(self, holders, uid, mark, kinds):
        """The copy of a file's key kept for one key, among the readers of the file (`holders` of its description),
        or None: found by the UID of the key, else by the fingerprint of its public half (the same key recorded on
        another machine under another UID) - as the text that it is, also where the description of the key says it
        without quotes (same_fingerprint). A copy without a kind is a person's (as lock-file writes it)."""
        split = self.cm.utils.names.split_cmeta_name

        for h in holders:
            if (h.get('kind') or 'person') in kinds and uid and split(h['key'])[1] == uid:
                return h
        for h in holders:
            if (h.get('kind') or 'person') in kinds and mark and same_fingerprint(h.get('public_fingerprint'), mark):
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
    # PROTECTED REPOSITORIES (cmeta/protected.py): a repository whose files are sealed with its own key, which is
    # kept in _cmr.protected.fpk for its readers; _cmr.yaml says so in its block `protected:`.

    _MARK = '# protected: written by "cx protection protect" and "cx protection readers" - not by hand'

    def _repository(self, name, locked_too = False):
        """(the root of a repository named by alias, UID or alias,UID - or by its FOLDER: an absolute path that the
        list of the repositories of this cMeta home names, as the warnings of a folder that stays locked write it;
        None) or (None, the error). Its name is found with the lock set aside: a locked repository is hidden from
        every reading, never from its own commands. `locked_too`: a folder of which the home's list keeps that
        this machine opened a protected repository there is answered also where its _cmr.yaml is not there
        (status: it says what the folder is, and how it is put right)."""
        from cmeta import protected as pr
        if not name:
            return None, _err('which repository? cx protection <command> <repository>')
        if not all(hasattr(pr, word) for word in _CORE):
            # (a server that was not started again after the engine was upgraded runs this file on its older core:
            # said before anything of the repository is read or written)
            return None, _err(OLDER_CORE)
        pr.home_of(self.cm)
        remembered = lambda folder: bool(locked_too) and pr.kept_at(folder) is not None
        if os.path.isabs(str(name)) and os.path.isdir(str(name)):
            root = pr.folder_in_list(str(name), pr.list_of(self.cm))
            if root is None:
                return None, _err('the list of the repositories of this cMeta home could not be read at this moment: '
                                  'again in a moment')
            if not root:
                return None, _err('the folder %s is no repository of this cMeta home (cx repo list says its '
                                  'repositories)' % name)
            if not os.path.isfile(os.path.join(root, '_cmr.yaml')) and not remembered(root):
                return None, _err('the repository in %s has no _cmr.yaml' % root)
            return root, None
        pr.suspend(True)
        try:
            r = self.cm.access({'category': 'repo', 'command': 'find', 'arg1': name, 'con': False})
        finally:
            pr.suspend(False)
        if r['return'] == 16:
            # (a name that the home's own list keeps for ONE folder and that the index holds no record under - a
            # folder that is not as the home registered it, or whose record stands as it was: its own commands
            # find it by the list, and say what the folder is)
            listed = pr.folders_registered_as(name, pr.list_of(self.cm))
            if len(listed) == 1 and (os.path.isfile(os.path.join(listed[0], '_cmr.yaml')) or remembered(listed[0])):
                return listed[0], None
        if r['return'] > 0:
            return None, r
        found = r.get('artifacts') or []
        if len(found) != 1:
            return None, _err('"%s" names %d repositories here: name one by alias,UID' % (name, len(found)))
        root = str(found[0].get('path') or '')
        if not os.path.isfile(os.path.join(root, '_cmr.yaml')) and not remembered(root):
            return None, _err('the repository %s has no _cmr.yaml at %s' % (name, root))
        return root, None

    def _asked(self, root, word = '', row = False):
        """(the row of the folder, None) - what its _cmr.yaml says, read ONCE - or (None, the refusal) of a command in
        a folder that is not the repository this cMeta home registered it as: the line `artifact:` of its _cmr.yaml
        names another UID than the home's own list of repositories keeps for the folder (protected.registered_as), or
        the list names the folder more than once and not under one name. Asked before a key is made or opened and
        before anything is kept of one, and the command goes on with THIS row: what it keeps of a key is kept under
        the UID that was asked about, never under what a later look at the file says (somebody else may write it
        meanwhile), and the sealing and the writing back are handed what the command went by - that UID, and whether
        the repository is sealed-only - and stop where the file says otherwise by then (protected._as_asked). A list that cannot be read refuses; so does a _cmr.yaml that cannot be read at this look (held,
        half-written, no YAML) - nothing counts as "as registered" that was not read. A folder with no registered
        name is the repository that its file names. `word`: a word of the command that does not change the answer
        (said with it). `row`: what the command has read of the file already (None: it could not be read)."""
        from cmeta import protected as pr
        registered = pr.registered_as(root, pr.list_of(self.cm))   # (asked of the list of THIS home)
        if registered is None:
            return None, _err('the list of the repositories of this cMeta home cannot be read at this moment: nothing is '
                              'done in this folder, and no key is opened (again in a moment)')
        if row is False:
            row = pr._row_at(root)
        if row is None:
            return None, _err('_cmr.yaml of this folder cannot be read at this moment (another program holds or writes it, '
                              'or it holds no YAML): nothing is done in this folder, and no key is opened (again in a '
                              'moment; cx protection status says how the folder is)')
        if pr.other_than_registered(row.get('uid') or '', registered):
            said = pr.not_as_registered(row.get('uid') or '', registered,
                                        pr.lines_naming(root, pr.list_of(self.cm)) if registered == pr.TWICE else None)
            return None, _err(said.replace('nothing is done in this folder', 'nothing is done in this folder, with or without ' + word)
                              if word else said)
        return row, None

    def _repository_key(self, root, unattended, identity, passphrase_file, passphrase_env, repeat, row = False, sealed_for = None,
                        key_file = None, pin = True, seen = None):
        """(the repository key, the row of the folder, None) or (None, None, the error): _cmr.protected.fpk opened as
        `open` opens a file sealed for keys, then checked against the key this machine kept when it first opened the
        repository (protection-pins). Before anything is opened the folder is asked about (_asked, one look at its
        _cmr.yaml - or `row`, what the command has read of it already): in a folder that is not the repository this
        home registered it as, or whose line names no UID, no key is opened and no pin is kept. The pin is kept
        under the UID of that look, and the command goes on with the row that comes back. The key file names its
        repository inside what is sealed (pr.key_in_file): the file of ANOTHER repository opens nothing here.
        `sealed_for`: a list that is given, when the key comes back, the readers that the key file was sealed for -
        as the holder who sealed it wrote them inside what is sealed. `key_file`: another key file of this
        repository than the one in place - the one of a new key that is prepared and not in force (rekey); with
        `pin` False nothing is asked of this machine's pin and nothing is kept of the key: the caller weighs it.
        `seen`: a dictionary that is given 'mark' - the key file in place as it lay there BEFORE it was opened
        (pr.key_file_mark): a command that writes by the key asks inside its turn whether it is still that one -,
        'with': the name of the key that opened it, and 'person': the person's key behind it (a team's key is opened by
        one)."""
        from cmeta import protected as pr
        row, e = self._asked(root, row = row)
        if e:
            return None, None, e
        if not pr.UID.match(str(row.get('uid') or '')):
            # (before the key file is opened: what a machine keeps of a key is kept under a UID)
            return None, None, _err('the line "artifact:" of _cmr.yaml of this repository names no UID (16 hex digits after '
                                    'the comma): nothing done - a protected repository is known to this machine by its UID')
        got = {}
        if seen is not None:
            seen['mark'] = pr.key_file_mark(root)
        prev = pr.set_keys({})
        pr._tls.opening = True
        try:
            r = self.cm.access({'category': CATEGORY, 'command': 'open', 'arg1': key_file or os.path.join(root, pr.KEY_FILE),
                                'unattended': bool(unattended), 'identity': identity, 'passphrase_file': passphrase_file,
                                'passphrase_env': passphrase_env, 'repeat': repeat, 'ask': not unattended, 'into': got,
                                'con': False})
        finally:
            pr._tls.opening = False
            pr.set_keys(prev)
        if r['return'] > 0:
            got.clear()
            return None, None, r
        if seen is not None:
            seen['with'], _, by = str(r.get('with') or '').partition(', opened by ')
            seen['person'] = by or seen['with']
        inside = []
        try:
            key = pr.key_in_file(got.pop('content', b'') or b'', row['uid'], inside)
        except pr.Refused as x:
            got.clear()
            return None, None, _err('%s' % x)
        if not pin:
            if sealed_for is not None:
                sealed_for.extend(inside)
            return key, row, None
        if not pr._machine_pin(self.cm, row, key):
            key = None
            return None, None, _err('the key of this repository is not the one this machine kept when it first opened it: nothing done')
        # (kept in the home's list: the folder is this repository here from now on)
        pr.remember_opened(self.cm, row, key)
        if sealed_for is not None:
            sealed_for.extend(inside)
        return key, row, None

    def _said_other_readers(self, root, sealed, con, arg1, described = None):
        """What the description of the key file says other than what the file was sealed for (pr.readers_differ), said
        on the console: (the names not sealed for, the names left out)."""
        from cmeta import protected as pr
        if described is None:
            try:
                described = pr.key_file_readers(root)[1]
            except Exception:
                return [], []                           # (the key file read a second time: gone or cut meanwhile, nothing is said here)
        other, left_out = pr.readers_differ(described, sealed)
        if con and other:
            print('cMeta warning: the description of the key file names %d reader(s) that the key file was NOT sealed for '
                  'by a holder of its key: %s. They open nothing. (The description is in clear: anybody who writes the '
                  'folder can put a name into it.) The next change of the readers does not take them on, and writes the '
                  'description anew from what is sealed: %s'
                  % (len(other), ', '.join(_words(n) for n in other), self._no_reader_changes(arg1, sealed)))
        if con and left_out:
            print('cMeta warning: the description of the key file leaves out %d reader(s) that the key file was sealed '
                  'for: %s. They cannot open it as it is. The next change of the readers writes the description anew '
                  'from what is sealed, with them: %s'
                  % (len(left_out), ', '.join(_words(n) for n in left_out), self._no_reader_changes(arg1, sealed)))
        return other, left_out

    def _no_reader_changes(self, arg1, sealed):
        """The change of the readers that changes no reader, as a sentence: --add with a key that the key file is
        sealed for already - found in this home with the public half that was sealed for - leaves every reader as it
        is; a key that the file is not sealed for is added."""
        return ('cx protection readers %s --add=<key>, with a key of this home that the key file is sealed for (it is '
                'sealed for: %s), is such a change, and changes no reader - a key that it is not sealed for is added as '
                'a reader' % (arg1, ', '.join(_words(s['key']) for s in sealed or []) or 'no reader'))

    def _block(self, root, readers, sealed_only, before = None):
        """_cmr.yaml with its block `protected:` (readers by name, kind and public fingerprint - nothing secret)
        written, replaced or - readers None - taken out. The rest of the file stays as it is. `before`: what the
        command did before this, as a sentence - said where the file cannot be read or written."""
        path = os.path.join(root, '_cmr.yaml')
        not_done = 'its block "protected:" is not %s. %s' % (
            'written' if readers is not None else 'taken out', before or 'What this command did before that stays as it is')
        try:
            with open(path, encoding = 'utf-8', newline = '') as f:
                text = f.read()
        except (OSError, ValueError) as x:
            return _err('%s cannot be read at this moment (%s): %s' % (path, x.__class__.__name__, not_done))
        nl = '\r\n' if '\r\n' in text else '\n'
        lines = text.replace('\r\n', '\n').split('\n')
        at = [i for i, l in enumerate(lines) if l.startswith('protected:')]
        if len(at) > 1:
            return _err('%s has %d lines "protected:" and is not changed: %s' % (path, len(at), not_done))
        if at:
            i = j = at[0]
            if i > 0 and lines[i - 1] == self._MARK:
                i -= 1
            j += 1
            while j < len(lines) and (lines[j].startswith(' ') or lines[j].startswith('\t')):
                j += 1
            lines = lines[:i] + lines[j:]
        while lines and lines[-1] == '':
            lines.pop()
        if readers is not None:
            lines += ['', self._MARK, 'protected:', '  key_file: _cmr.protected.fpk']
            if sealed_only:
                lines.append('  sealed_only: yes')
            lines.append('  changed: %s' % json.dumps(datetime.datetime.now().astimezone().replace(microsecond = 0).isoformat()))
            lines.append('  for:')
            for r in readers:
                lines.append('  - {key: %s, kind: %s, public_fingerprint: %s}' % (json.dumps(r['key']), json.dumps(r.get('kind') or 'person'),
                                                                                json.dumps(r['public_fingerprint'])))
        try:
            with open(path + '.new', 'w', encoding = 'utf-8', newline = '') as f:
                f.write(nl.join(lines) + nl)
            os.replace(path + '.new', path)
        except OSError as x:
            try:
                os.remove(path + '.new')                # (not left behind: a file of that name would wait in clear)
            except OSError:
                pass
            return _err('%s cannot be written at this moment (%s): %s' % (path, x.__class__.__name__, not_done))
        return {'return': 0}

    def _kept(self, root, uid, sealed_only, con):
        """The home's list keeps from now on that this folder holds the protected repository `uid` (pr.keep_protected) -
        asked where a holder's command has written the block. Said when the list could not be written."""
        from cmeta import protected as pr
        if not pr.keep_protected(self.cm, root, uid, sealed_only) and con:
            print('cMeta warning: the list of the repositories of this cMeta home could not be written at this moment: '
                  'that this folder holds a protected repository is said by the folder alone here, until the next '
                  'command that opens its key')

    # (how a folder that stays locked - a row's 'gone' - is put right, as the words of a sentence)
    _WAY_BACK = {'line': 'cx protection forget <repository>, from a shell, then the next command that opens its key keeps it anew',
                 'file': 'put its _cmr.yaml back',
                 'key': 'put the key file back as it was (from the history of the repository, or a copy)',
                 'block': 'cx protection protect <repository> puts the block back (it opens the key first)',
                 'uid': 'put the line "artifact:" back as it was',
                 'word': 'cx protection protect <repository> puts the word back (it opens the key first)',
                 'list': 'cx protection protect <repository> says what it needs (--take_clear makes the list anew from what the folder holds: look first)',
                 'subdir': 'take the line "subdir:" out of its _cmr.yaml',
                 'subdir_line': 'cx repo unplug <the folder>, then cx repo plug <the folder> (its line of the list then names no '
                                'subfolder; content that lies in a subfolder is moved into the repository\'s own folder first)'}

    def _reindex(self, root, con, opened = False):
        """The repository indexed again: after a protect the index keeps the clear part of each meta alone, after an
        unprotect the whole one. None, or the error. `opened`: the command has just written the repository with
        its key (protect) - its index run is the holder's own, though no key is handed to it
        (pr.opened_by_this_command)."""
        from cmeta import protected as pr
        pr.refresh()
        words = {'category': 'repo', 'command': 'reindex', 'arg1': root, 'con': False}
        if opened:
            with pr.opened_by_this_command(root):
                r = self.cm.access(words)
        else:
            r = self.cm.access(words)
        if r['return'] > 0:
            return _err('the files are done, but the repository was not indexed again (%s): cx repo reindex %s' % (r.get('error'), root))
        if con:
            print('cMeta info: the repository is indexed again')
        return None

    def _counts(self, st):
        c = {k: (len(v) if isinstance(v, list) else v) for k, v in st.items() if k != 'list'}
        if isinstance(st.get('list'), dict) and st['list'].get('open'):
            c['list_open'] = True                       # the sealed list says: written back in clear (unprotect)
        if isinstance(st.get('list'), dict) and st['list'].get('under_way'):
            c['list_under_way'] = st['list']['under_way']    # lines of a write that is under way at this moment, or that was cut
            c['list_under_way_at'] = ', '.join(st['list'].get('under_way_at') or [])
        return c

    def protect_(self, ctx, arg1 = None, sealed_only = False, take_clear = False, unattended = False, identity = None,
                 passphrase_file = None, passphrase_env = None, repeat = None, **more):
        """Seal a repository: every file of its artifacts becomes <file>.fpk, sealed with the repository's own key and
        bound to its place; _cmeta stays readable for the index, category definitions and _cmr.yaml stay as they are.

        The first time, --for names who may open it (a person's, a team's or a machine's key of protection.key; one
        more with each --for+=<key>): a repository key is made, sealed FOR them into _cmr.protected.fpk, and the block
        `protected:` of _cmr.yaml says so. Nothing secret is needed for that. Later, the files written in clear since
        (an import) are sealed with the key, opened from _cmr.protected.fpk. Done twice it does nothing.

        A repository that was unprotected ("cx protection unprotect": a program that writes plain files does its work
        there, then this command again) is protected again with the key it had, for the same readers: what is there
        then is sealed, as at the first time, and a sealed-only repository is sealed-only again. That holds on the
        machine that unprotected it, the same day, when the folder holds the very list that unprotect wrote: the list
        says "written back in clear", and this machine kept a note of it (under the repository's folder as this home
        plugged it - not under a word that a file of the folder says). The note counts for the first protect of that
        folder after that unprotect, whatever that protect finds in the folder and however it ends - a refusal that
        comes before any key is opened included; what stays of it until a protect has finished in the folder says that
        this machine wrote a sealed-only repository there back. What keeps the repository sealed-only beyond that is
        what this machine remembers for good, outside the folder, of a sealed-only repository that it sealed or wrote
        back: its key, and its folder with the repository's UID. That is written on what a key vouched for (a sealed
        list that opened), on the holder's own word (--sealed_only), or when a sealing has ended sealed-only - never
        on the word of _cmr.yaml alone (a command that has that word alone to go by, and is refused, leaves nothing).
        For that key, wherever its files are, and in that folder, whatever key is there, a protect here ends
        sealed-only or does nothing - whatever _cmr.yaml and the list say, or no longer say; another key than the
        remembered one in that folder, or another UID in its _cmr.yaml, is asked about first (--take_clear; another
        UID with no key file there: nothing is done until that line is put back; another UID than the one that this
        HOME registered the folder with: nothing is done whatever the word - below). The engine never takes those lines
        away; a hand empties them ("cx protection status" names them). The same list without a note that counts (the
        unprotect was made on another machine, or longer ago; a protect here was refused, or did not finish; or a copy
        of an older list was put back - that needs no key), or beside a _cmr.yaml that says "protected" (an unprotect
        that did not finish), or no list at all - or no key file: a NEW key then, asked for with --for - while this
        machine's note stays or the machine remembers the repository: nothing is done until --take_clear says that
        what the folder holds is the repository.

        A sealed-only repository whose block - or the word sealed_only alone - was taken out of _cmr.yaml by hand
        beside a list that opens gets it back and is sealed the strict way: a clear file that waits is taken only with
        --take_clear. One whose sealed list does not open: nothing is done until --take_clear (and, when neither
        _cmr.yaml nor this machine - its note, what it remembers - says that it is sealed-only, --sealed_only) says
        what the folder is; beside a block that does not say sealed_only such a file may also be one that somebody put
        there: --take_clear alone leaves the file and the repository as they are, and says so. What the folder alone
        cannot say: on a machine that remembers nothing of it (it never sealed it or wrote it back while it kept this
        memory, and holds no note of it - a protect there that was refused wrote nothing down), a repository whose
        block AND list are gone is not told from one that never was sealed-only; a folder that its owner moved, or
        plugged again at another path, is another folder for this (the key of its repository is remembered still; a
        key file swapped there before any protect is not); and a folder put back whole as it was while unprotected is
        that repository, unprotected.

        A folder is the repository that this cMeta home registered it as: where the line "artifact:" of its _cmr.yaml
        names ANOTHER UID than the registered one - or the home's list names the folder twice, under two names -,
        nothing is done in the folder, with or without --take_clear. The question is asked of one look at the file,
        before a key is made or opened (a file that cannot be read at that look refuses too), and stays until the
        line is put back, or the home has taken the folder's new name ("cx repo reindex <folder> --take_identity",
        from a shell). "cx protection status" says it.

        Args:
            arg1 (str): The repository (alias, UID or alias,UID).
            for (list): The first time: the keys that may open it (protection.key).
            sealed_only (bool): The first time: a sealed-only repository - no clear file of an artifact is ever read, a
                sealed file counts when the repository's sealed list names it (written with the key).
            take_clear (bool): A sealed-only repository: my word that what the folder holds IS the repository (look
                at status first) - the clear files that wait are sealed; a sealed list that is gone, does not open, or
                says "written back in clear" with no note of this machine that counts is made anew from what is there.
                With --for, when the key file is gone from a folder that this machine remembers: a new key for what is
                there. With another key in such a folder than the remembered one, or another UID in its _cmr.yaml
                that this home has taken as the folder's name (no word changes a UID that the home did not register):
                what is there belongs here. The command says what the word was taken for when that was another
                key, another UID or the list (`taken_on_word` of the answer); a new key, and clear files that
                waited beside a list that vouches, are said by lines of their own.
            unattended (bool): Open the repository key with a key of this machine that needs no passphrase.
            identity (str): Who I am, to open the repository key (else as protection.key says it).
            passphrase_file (str): A file whose first line is the passphrase of my key.
            passphrase_env (str): The environment variable that holds it.
            repeat (int): How many times a passphrase typed at the console is asked when it does not open (3).
        """
        from cmeta import protected as pr
        con = _control(ctx).get('con', False)
        named = more.pop('for', None)
        if more:
            return _err('cx protection protect takes no %s (--help lists what it takes)' % ', '.join('--' + k for k in sorted(more)))
        said_strict = bool(sealed_only)                 # the holder's own word, on this command line
        if not pr.sodium_ok():
            return self._no_libsodium(con)
        root, e = self._repository(arg1)
        if e:
            return e
        if pr.rekey_said(root):
            return _err(pr.rekey_said(root))            # (a new repository key is being taken: before anything is read or noted)
        key_file = os.path.join(root, pr.KEY_FILE)
        row = pr._row_at(root)
        if (row or {}).get('subdir'):
            # (the metas of the artifacts are found in the repository's own folder: those of a content folder
            # would stay whole in clear beside the sealed files)
            return _err('this repository keeps its content in a subfolder (the line "subdir: %s" of its _cmr.yaml): cx '
                        'protection protect does not seal such a repository - the metas of its artifacts would stay in '
                        'clear. Nothing is done' % _words(row['subdir']))
        in_list = pr.subdir_in_list(root, pr.list_of(self.cm))
        if in_list:
            # (`cx repo plug --subdir` writes the subfolder into the folder's line of the home's list too, and the
            # index reads the content THERE whatever _cmr.yaml says by now)
            return _err('the list of the repositories of this cMeta home names a subfolder for the content of this '
                        'repository (the word "subdir: %s" of its line: the index reads the content there, whatever its '
                        '_cmr.yaml says by now): cx protection protect does not seal such a repository - the metas of its '
                        'artifacts would stay in clear. Nothing is done. (A repository that keeps its content in its own '
                        'folder is plugged without that word: cx repo unplug "%s", then cx repo plug "%s". Where the '
                        'content still lies in that subfolder, move it into the repository\'s own folder first: plugged '
                        'without the word, what lies in the subfolder is found by no lookup and is not sealed)'
                        % (_words(in_list), root, root))
        block = (row or {}).get('block') or {}
        first = not os.path.isfile(key_file)
        anew = first                                    # what the sealing may take as the repository's own, with no list
        again, put_back, word_back, stray, mine, lost_list = False, False, False, False, False, False
        # (the note of this machine is this FOLDER's, as this home plugged it: it is not found by a word that a file
        # of the folder says - the UID line of _cmr.yaml, the key file -, which somebody who writes the folder changes;
        # and two folders of this home that open one key have a note each)
        note, knew, noted_as = '', False, pr.note_name(root)
        cannot = ('the note this machine keeps of its last unprotect of the repository in this folder could not be changed '
                  '(the config artifact %s of this home): nothing is done - a note that stays as it is would count for a '
                  'list put back later' % pr.PINS)
        # What this machine remembers for good of the sealed-only repositories it sealed or wrote back (beside the
        # keys' pins, outside every repository's folder): this command never ends less strict than that. When that
        # memory is there and cannot be read, it does nothing - before a key is opened or anything is written.
        unread = ('what this machine remembers of protected repositories (the config artifact %s of this home) is there '
                  'and cannot be read: nothing is done - a repository that this machine knows as sealed-only could come '
                  'back less strict. Mend that artifact ("cx config find %s" says where it is), then again' % (pr.PINS, pr.PINS))
        unkept = ('this machine could not write down that this repository is sealed-only (the config artifact %s of this '
                  'home): nothing is done' % pr.PINS)
        memory = pr.machine_memory(self.cm, root)
        if memory is None:
            return _err(unread + pr.memory_fault(self.cm, root))
        at, pinned = pr.known_at(memory, root), True    # at: the pin of the key this machine remembers for this folder
        was_uid = pr.known_uid(memory, root)            # ... and the UID of the repository it remembers there
        uid = (row or {}).get('uid') or ''              # what _cmr.yaml says now - a word of the folder
        pin, vouched, other_uid, took = '', True, False, []     # took: what --take_clear was taken for (said at the end)
        # The note of this machine's unprotect of this folder counts for ONE protect: the first of this folder after
        # it, whatever that protect finds there and however it ends - a refusal that comes before any key is opened
        # included (another UID in _cmr.yaml, a line that names none, a key file taken away). So it is read here,
        # and before anything is decided or refused on what the folder says it is turned into one that names no
        # list. What stays says that this machine wrote a sealed-only repository in this folder back - a protect
        # that is refused, or does not finish, is not followed by one that goes on without the holder's word, nor
        # by one that takes the folder for a repository that never was sealed-only - and is taken away when a
        # protect has finished. (`note` keeps what was read: whether it is the note of the very list that the
        # folder holds is asked below.)
        note = pr.machine_note(self.cm, noted_as)
        if pr.note_names_a_list(note) and not pr.keep_machine_note(self.cm, noted_as, pr.NOTE_NO_LIST):
            return _err(cannot)
        # What a folder IS, is the home's word - the UID it registered the folder with -, never the folder's: where
        # the line "artifact:" names another UID, nothing is done in the folder, with or without --take_clear - no
        # key is made or opened, and nothing is written down under a UID that whoever writes the folder chose.
        # (Asked after the note: a note of an unprotect here has counted for this protect, as for every refusal.)
        row, e = self._asked(root, '--take_clear', row = row)
        if e:
            return e

        def hand():
            # The hand's way out, named by the refusals that this machine's memory of the FOLDER makes (its line for
            # the folder, a note of an unprotect there): every line to empty, in ONE command. Where the remembered
            # KEY alone refuses there is no such line, and no command is said: a key stays the key of a sealed-only
            # repository wherever its files are. The command is not the sentence's last word: the command line ends
            # an error with "!", and a "!" copied with the command would be written into the line - which would
            # then not be empty.
            lines = ([pr.KNOWN_AT + noted_as] if at else []) + ([pr.NOTE + noted_as] if note else [])
            if not lines:
                return ''
            return ('When the folder was given to ANOTHER repository, one that is not to be sealed-only, first empty '
                    'what this machine remembers of this folder: cx config set %s %s (then protect again)'
                    % (pr._pins_ref(self.cm), ' '.join('"--meta.%s="' % n for n in lines)))

        if first:
            if block:
                # (on a machine that keeps the folder as a protected repository, taking the block out leaves it locked)
                return _err('%s says it is protected but %s is not there: put the key file back%s'
                            % (os.path.join(root, '_cmr.yaml'), pr.KEY_FILE,
                               ' (this machine keeps the folder as a protected repository: without its key file it stays '
                               'locked here - cx protection status %s says the ways that work)' % arg1
                               if pr.stays_locked_at(root) else ', or take the block out of _cmr.yaml'))
            if not pr.UID.match(uid):
                # (a protected repository is known to its openers by its UID: what they keep of its key is kept under it)
                return _err('the line "artifact:" of %s names no UID (16 hex digits after the comma): nothing is done - a '
                            'protected repository is known to this machine by its UID' % os.path.join(root, '_cmr.yaml'))
            # this machine sealed a sealed-only repository in this folder, or wrote it back - what it remembers for
            # good, or a note of its unprotect that no protect has finished since
            knew = bool(at) or bool(note)
            if knew:
                # ... and no key file is in the folder now. Nothing says what the folder holds: a NEW key is the
                # holder's to ask for, with the word that what is there is the repository - sealed-only then, as
                # it was. (A note of an unprotect that was there has counted, for this protect: above.)
                if was_uid and uid != was_uid:
                    # The pin of a new key takes the place of the old one under the UID that this machine REMEMBERS
                    # for the folder - never under one that a file of the folder says now: that could be the UID of
                    # another repository of this home, whose pin would be replaced and which would stay locked here.
                    return _err('this machine remembers a sealed-only repository in this folder (it sealed it, or wrote it '
                                'back in clear - unprotect) with the UID %s; no key file (%s) is in the folder now, and the '
                                'line "artifact:" of its _cmr.yaml names another UID: nothing is done in the folder, with or '
                                'without --take_clear. Put that line back as it was (the UID %s), then protect again: it '
                                'says what it needs. %s' % (was_uid, pr.KEY_FILE, was_uid, hand()))
                if not take_clear:
                    return _err('this machine remembers a sealed-only repository in this folder (it sealed it, or wrote it '
                                'back in clear - unprotect), and no key file (%s) is in the folder now: nothing is done in '
                                'the folder. Put the key file back: protect then says what it needs, and ends sealed-only. '
                                'Or look at what the folder holds and, when that IS the repository, give it a NEW key: cx '
                                'protection protect %s --for=<key> --take_clear (it is sealed-only then, as it was; the pin '
                                'of the new key takes the place of the one this machine remembers for the folder). %s'
                                % (pr.KEY_FILE, arg1, hand()))
                sealed_only = True
            readers, e = self._readers(named)
            if e:
                return e
            key = new_key()
            # (sealed-only here is the holder's own word - --sealed_only -, or what this machine remembered or noted)
            if sealed_only and not pr.keep_known(self.cm, memory, root, pr.pin_of(key), uid):
                key = None                              # (before anything is written in the folder)
                return _err(unkept)
            pr.write_key_file(root, readers, key, uid)  # (the UID that this command asked about: above)
            for r in readers:
                r['public_fingerprint'] = public_fingerprint(r['public'])
            e = self._block(root, readers, sealed_only, before = 'The key file of the repository (%s) is written, and '
                                                                  'nothing is sealed with its key yet' % pr.KEY_FILE)
            if e['return'] > 0:
                return e
            self._kept(root, uid, sealed_only, con)
            # (the folder's line was asked about above: the command goes on - and keeps the pin of the new key -
            # under THAT UID, whatever the line says by now. Of the block as the file holds it at this look only the
            # rest is taken: the word is the one that this command wrote itself - next line)
            wrote = (pr._row_at(root) or {}).get('block') or {}
            row = dict(row, block = dict(wrote, sealed_only = bool(sealed_only)))
            if at:
                # the holder's word (--take_clear, above): the key that this machine remembered for the folder gives
                # way to the one this command has just made - under the UID that the machine remembers for the folder
                # (_cmr.yaml says the same one: looked at above)
                pinned = pr.take_new_pin(self.cm, was_uid, key, at)
            elif knew:
                # (a note alone - a hand emptied the folder's line: a pin kept under the UID of _cmr.yaml stays)
                pinned = pr._machine_pin(self.cm, row, key)
            else:
                pr._machine_pin(self.cm, row, key)
            if con:
                print('cMeta info: %s is protected now: a repository key was made and sealed for %s (fingerprints only are said)'
                      % (row['alias'], ', '.join(_words(r['key']) for r in readers)))
                for r in readers:
                    # (which key each name is: found by its name among the key artifacts of every plugged repository)
                    print('cMeta info: sealed for %s: public fingerprint %s, its key artifact is %s'
                          % (_words(r['key']), public_fingerprint(r['public']), _words(r.get('at') or 'in a folder that is not known', 1000)))
                if knew:
                    print('cMeta warning: this machine remembers a sealed-only repository in this folder, and no key file '
                          'was in the folder any more: on your word what the folder holds is the repository, with a NEW '
                          'key, sealed-only as it was')
                if not pinned:
                    print('cMeta warning: under the UID of this repository (%s) this machine keeps the pin of ANOTHER key '
                          'than the new one, which is not a key that it remembers for this folder: the repository stays locked on '
                          'this machine until that line is taken out of the config artifact %s of this home (look at the '
                          'line "artifact:" of _cmr.yaml first: is it this repository\'s own?)' % (row['uid'], pr.PINS))
        else:
            if named is not None:
                return _err('%s is protected already: "cx protection readers %s --add=<key>" adds a reader' % (arg1, arg1))
            has_list = os.path.isfile(os.path.join(root, pr.LIST_FILE))
            if sealed_only and block and not pr.strict(row or {'block': block}) and not has_list:
                return _err('--sealed_only is said the first time only')
            other_uid = bool(at) and bool(was_uid) and uid != was_uid
            if other_uid and not take_clear:
                # asked about before a key is opened: to open one keeps its pin under the UID that _cmr.yaml says
                return _err('this machine remembers a sealed-only repository in this folder (it sealed it, or wrote it back '
                            'in clear) with the UID %s, and the line "artifact:" of _cmr.yaml names another UID now: '
                            'nothing is done, and no key is opened. Look at that line and at what the folder holds (cx '
                            'protection status %s); when what the folder holds now IS the repository that belongs here, '
                            'say so: cx protection protect %s --take_clear (it is sealed-only then, and this machine '
                            'remembers it for the folder from then on). %s' % (was_uid, arg1, arg1, hand()))
            sealed = []                                 # the readers that the key file was sealed for
            key, _, e = self._repository_key(root, unattended, identity, passphrase_file, passphrase_env, repeat, row = row,
                                             sealed_for = sealed)
            if e:
                return e
            self._said_other_readers(root, sealed, con, arg1)
            for_block = [{'key': s['key'], 'kind': s['kind'], 'public_fingerprint': public_fingerprint(s['public'])} for s in sealed]
            pin = pr.pin_of(key)
            memory = pr.machine_memory(self.cm, root)   # (again: to open the key may have kept its pin there)
            if memory is None:
                key = None
                return _err(unread + pr.memory_fault(self.cm, root))
            at = pr.known_at(memory, root)
            known = pr.known_key(memory, pin) or bool(at)   # this machine remembers this key, or this folder, as sealed-only
            other_key = bool(at) and at != pin          # ... the folder, with ANOTHER key than the one opened now
            # A file of the sealed list's name in the folder. One that OPENS with the repository's key was written by a
            # holder of the key, once: the repository is, or was, sealed-only. Whether it is that holder's word NOW is
            # another matter - anybody who writes the folder puts a copy of an older list back. So: a list that says
            # "written back in clear" counts with the note this machine kept of that very list at its unprotect, or on
            # the holder's own word (--take_clear); the word of _cmr.yaml, which anybody who writes the folder changes,
            # decides nothing here that a list which opens contradicts. Every refusal of this command's own comes
            # before anything is written in the repository's folder (this machine's note was used first: above); the
            # sealing that follows may still refuse what waits in clear - the block is back by then, and the error
            # says so.
            listed, list_why = pr.list_look(row, key) if has_list and row is not None else (None, 'gone')
            said_open = bool(listed) and bool(listed.get('open'))
            # (the mark of a list that says "written back": what this machine's note is for. Its file is read once
            # more for it - a moment after the look above)
            mark = pr.list_mark(root) if said_open else ''
            if list_why == 'unread' or (said_open and not mark):
                # (a list that cannot be read at this moment is not one that "does not open": nothing is decided by
                # it, and nothing is done. The note of this machine's unprotect, which this protect read and used
                # above, is put back as it was: the protect of a moment later counts on it, as this one would have)
                key = None
                kept = not pr.note_names_a_list(note) or pr.put_machine_note_back(self.cm, noted_as, note)
                return _err(pr.LIST_UNREAD % os.path.join(root, pr.LIST_FILE) + ('' if kept else
                            ' (this machine could not keep its note of the unprotect - the config artifact %s of this '
                            'home -: the protect that follows asks for --take_clear)' % pr.PINS))
            was_strict = pr.strict(row or {'block': block})
            mine = said_open and pr.note_is_for(note, mark)
            # this machine sealed this sealed-only repository, or wrote it back - or one in this folder: what it
            # remembers for good, or a note of its unprotect here that no protect has finished since
            knew = known or bool(note)
            lost_list = knew and not has_list           # ... and no list is in the folder now
            # (the note was read, and used up, before any key was opened: above - `note` is what was read)
            look = 'Look at what the folder holds (cx protection status %s --open)' % arg1
            refused = None
            # (a list that OPENS and does not count on this machine: an older one than the machine saw - its number -,
            # or any list while the machine's line of that number is no number)
            older = pr.older_list(row['uid']) if has_list and listed is None and row is not None and list_why == 'closed' else None
            if has_list and listed is None:
                # a file of that name that does not open with the key: damaged, put back from before, or never a list
                if older and older[1] is None:
                    # (no list counts here, one that this command would make anew included: nothing is done, on the
                    # holder's word too, until the line is emptied)
                    refused = 'nothing is done: %s' % pr.older_said(row)
                elif older and not take_clear:
                    refused = ('nothing is done: %s. Or, when what the folder holds now IS the repository, say so: cx '
                               'protection protect %s --take_clear - its list is made anew from what the folder holds, '
                               'and goes on above the highest number that this machine saw' % (pr.older_said(row), arg1))
                elif block and not was_strict and take_clear and sealed_only:
                    word_back, anew = True, True        # the holder's own word: it IS a sealed-only repository
                elif block and not was_strict and not knew:
                    stray = True                        # not this repository's list, as far as anything says
                    waits = len(pr.plan(root)) + len([p for p in pr._meta_items(root) if pr._meta_waiting(p)])
                    if sealed_only:
                        refused = ('a file named %s that does not open with the key of this repository is in the folder, and '
                                   '_cmr.yaml does not say sealed-only. To say that this IS a sealed-only repository whose list '
                                   'is to be made anew from what the folder holds: cx protection protect %s --take_clear '
                                   '--sealed_only (%s first)' % (pr.LIST_FILE, arg1, look[0].lower() + look[1:]))
                    elif not take_clear:
                        refused = ('%sa file named %s that does not open with the key of this repository is in the folder '
                                   'while _cmr.yaml does not say sealed-only: what is left of the list of a sealed-only '
                                   'repository whose word was taken out, or a file put there by hand. Nothing is done. %s. '
                                   'The repository never was sealed-only: take that file out of the folder (cx protection '
                                   'protect %s --take_clear goes on this once and leaves the file - the next protect asks '
                                   'again). It was: cx protection protect %s --take_clear --sealed_only'
                                   % ('%d clear file(s) wait, and ' % waits if waits else '', pr.LIST_FILE, look, arg1, arg1))
                elif not take_clear:
                    refused = ('a sealed list (%s) is in the folder and does not open with the key of this repository - damaged, '
                               'put back from before, or put there by hand: nothing is done. %s; when that IS the repository, '
                               'say so: cx protection protect %s --take_clear%s'
                               % (pr.LIST_FILE, look, arg1, '' if block or knew else ' --sealed_only (it was a sealed-only '
                                  'repository; when it never was one, the file is not its own: take it out of the folder first)'))
                elif not block and not sealed_only and not knew:
                    refused = ('a sealed list (%s) is in the folder and does not open with the key of this repository, and '
                               '_cmr.yaml does not say what the repository was: say it. A sealed-only repository: cx protection '
                               'protect %s --take_clear --sealed_only (its list is made anew from what the folder holds). One '
                               'that never was: take that file out of the folder, then protect again' % (pr.LIST_FILE, arg1))
                else:
                    anew = True                         # the holder's own word
                    word_back = bool(block) and not was_strict
            elif said_open and block:
                if not take_clear:
                    refused = ('the sealed list of this repository says that a holder of its key wrote it back in clear '
                               '(unprotect) while _cmr.yaml says that it is protected - an unprotect that did not finish, or a '
                               'list put back from before: nothing is done. %s; when that IS the repository, say so: cx '
                               'protection protect %s --take_clear (it is sealed-only then, as its list says it was)' % (look, arg1))
                anew, word_back = True, not was_strict
            elif said_open:
                if not mine and not take_clear:
                    refused = ('the sealed list of this repository says that a holder of its key wrote it back in clear '
                               '(unprotect), but this machine has no note that counts for this list - none of the last %d '
                               'hours that a protect here has not used yet: the unprotect was made on another machine or '
                               'longer ago, a protect here was refused or did not finish, or the list was put back from '
                               'before. Nothing is done. %s; when that IS the repository, say so: cx protection protect %s '
                               '--take_clear' % (pr.NOTE_HOURS, look, arg1))
                anew = True
            elif has_list:
                anew = False                            # a list that vouches: what it does not name is not taken
                word_back = bool(block) and not was_strict
            elif lost_list:
                if not take_clear:
                    refused = ('this machine remembers that the repository in this folder is sealed-only (it sealed it, or '
                               'wrote it back in clear - unprotect), and no sealed list is in the folder now: nothing is '
                               'done. %s; when that IS the repository, say so: cx protection protect %s --take_clear (it is '
                               'sealed-only again, and its list is made anew from what the folder holds)%s'
                               % (look, arg1, ('. ' + hand()) if hand() else ''))
                anew, word_back = True, bool(block) and not was_strict
            elif block:
                anew = bool(take_clear)                 # sealed-only with no list: on the holder's own word only
            else:
                anew = True                             # not protected and never sealed-only, as far as anything says
            if other_key and not take_clear:
                refused = ('this machine remembers a sealed-only repository with ANOTHER key in this folder (it sealed it, or '
                           'wrote it back in clear), and the key file in the folder now opens a key that is not that one: '
                           'nothing is done. %s; when what the folder holds now IS the repository that belongs here, say so: '
                           'cx protection protect %s --take_clear (it is sealed-only then, and this machine remembers its '
                           'key for the folder from then on). %s' % (look, arg1, hand()))
            if refused:
                key = None
                return _err(refused)
            # The one rule over every branch above: for a key, and in a folder, that this machine remembers as
            # sealed-only, this command ends sealed-only or does nothing. (No branch above leaves it otherwise today:
            # this is what holds when one is changed.) And what ends sealed-only on a key's word or the holder's
            # (below) is remembered BEFORE anything is written in the folder - a protect that does not finish is not
            # followed by one that knows less.
            ends_strict = was_strict or (word_back and bool(block)) or (not block and (bool(sealed_only) or listed is not None or knew))
            if knew and not ends_strict:
                key = None
                return _err('this machine remembers that the repository in this folder is sealed-only, and what the folder '
                            'holds would be protected without that word: nothing is done. %s; then cx protection protect %s '
                            '--take_clear --sealed_only' % (look, arg1))
            # What is written down for good is what a KEY vouched for, or the holder's own word: a sealed list that
            # opened with this key (a holder of the key wrote it), what this machine remembers or noted already, or
            # --sealed_only on this command line. The word of _cmr.yaml alone - whoever writes the folder writes it,
            # and a command that has it alone to go by, and is refused, leaves nothing behind - is written down when
            # the sealing below has ended sealed-only.
            vouched = listed is not None or knew or said_strict
            if ends_strict and vouched and not pr.keep_known(self.cm, memory, root, pin, uid):
                key = None
                return _err(unkept)
            if take_clear:
                # what the holder's word was taken for, said when the command has finished
                if other_key:
                    took.append('ANOTHER key than the one this machine remembered for this folder: what the folder '
                                'holds belongs here now, sealed-only')
                if other_uid:
                    took.append('ANOTHER UID in _cmr.yaml than the one this machine remembered for this folder: what '
                                'the folder holds belongs here now, sealed-only')
                if lost_list:
                    took.append('no sealed list was in the folder: it is made anew from what the folder holds')
                elif has_list and listed is None and older:
                    took.append('the sealed list was an OLDER one (the number %d) than this machine saw (%d): it is '
                                'made anew from what the folder holds' % (older[0], older[1]))
                elif has_list and listed is None:
                    took.append('the sealed list did not open: it is made anew from what the folder holds')
                elif said_open and not mine:
                    took.append('the sealed list said "written back in clear" with no note of this machine that '
                                'counts: what the folder holds is the repository')
            if stray and con:
                print('cMeta warning: a file named %s is in the folder and does not open with the key of this repository; '
                      '_cmr.yaml says the repository is not sealed-only: the file is left as it is and counts for nothing - '
                      'take it out of the folder, every protect asks again while it is there. (If this repository WAS '
                      'sealed-only, that word was taken out of _cmr.yaml and its list damaged: cx protection protect %s '
                      '--take_clear --sealed_only)' % (pr.LIST_FILE, arg1))
            if word_back and block:
                # the block is there without its word sealed_only, beside a list that opens (or on the holder's word):
                # the word is put back
                e = self._block(root, for_block, True)  # (the readers that the key file was sealed for)
                if e['return'] > 0:
                    return e
                self._kept(root, uid, True, con)
                if con:
                    print('cMeta warning: _cmr.yaml did not say any more that this repository is sealed-only%s: the word is '
                          'put back%s - cx protection status %s --open says what waits'
                          % (', while its sealed list (written with its key) says it is' if listed is not None else
                             ' (this machine remembers that it was)' if knew else '',
                             '' if anew else ', and what the list does not vouch for is not taken', arg1))
            if not block:
                # not protected as this call begins, and its key file stayed: protected again with the same key, for the
                # readers it was sealed for. A sealed list that opens, or a note of this machine: sealed-only again. (A repository
                # whose block and list are both gone, with no such note, cannot be told from one that never was
                # sealed-only.)
                again = True
                readers = for_block
                put_back = has_list and not said_open
                sealed_only = bool(sealed_only) or listed is not None or knew
                e = self._block(root, readers, sealed_only)
                if e['return'] > 0:
                    return e
                self._kept(root, uid, sealed_only, con)
                if con:
                    print('cMeta info: %s is protected again with the key it had, for %s%s'
                          % (os.path.basename(root), ', '.join(r['key'] for r in readers),
                             ' - sealed-only, as it was' if listed is not None or knew else ' - sealed-only' if sealed_only else ''))
                    if put_back:
                        print('cMeta warning: _cmr.yaml did not say that this repository is protected, and its sealed list does '
                              'not say that a holder of its key had unprotected it: the block is put back%s - cx protection '
                              'status %s --open says what waits'
                              % (', and what the list does not vouch for is not taken' if listed is not None else '', arg1))
        # What this command goes by when it seals: the UID that it asked about, and whether the repository is
        # sealed-only - the word of that look, or the one that this command wrote itself since (a first key; the word
        # or the block put back). The sealing compares both with the file, at its own one look, and stops where somebody
        # else changed either meanwhile; what is said at the end is said of the repository that was asked about.
        went_by = dict(row, block = dict(row.get('block') or {}, sealed_only = bool(pr.strict(row) if first else ends_strict)))
        st = None
        # (the number of the sealed list that this machine keeps for the repository, where this command did not open it
        # against its pin - a new key on the holder's word: the list that the sealing writes goes on above it)
        pr.number_of_this_machine(self.cm, went_by)
        try:
            try:
                n = pr.seal_repository(root, key, take_clear = bool(take_clear), anew = anew, asked = (went_by['uid'], pr.strict(went_by)),
                                       progress = (lambda i, t: print('cMeta info:   sealed %d of %d' % (i, t), flush = True)) if con else None)
            except pr.Refused as ex:
                if getattr(ex, 'list_unread', False) and again and mine:
                    # (the sealing looks at the list itself, inside its turn - a moment after this command did - and
                    # could not read it: nothing is sealed. This command had put the block back on this machine's
                    # note of its unprotect: it takes the block out again and puts the note back as it was -
                    # everything is as before the command, and the same command a moment later does its work)
                    e = self._block(root, None, False, before = 'Nothing is sealed (its sealed list could not be read at this moment)')
                    if e['return'] > 0:
                        return _err('%s (%s)' % (ex, e['error']))
                    kept = pr.put_machine_note_back(self.cm, noted_as, note)
                    return _err('%s (the block that this command had put back in _cmr.yaml is taken out again%s)'
                                % (ex, ': everything is as before the command' if kept else
                                   '; this machine could not keep its note of the unprotect (the config artifact %s of this '
                                   'home): the protect that follows asks for --take_clear' % pr.PINS))
                return _err(str(ex) + (' (_cmr.yaml says again that the repository is %s: cx protection status %s says what '
                                       'waits in clear)' % ('sealed-only' if word_back else 'protected', arg1) if again or word_back else ''))
            except pr.Stopped as ex:
                # (the sealing stopped at a file - one that went away, or could not be read or written. Said as what
                # happened and what is known, and no more: how many files the command sealed before that, and whether
                # the repository's sealed list names them - the engine names them where a list was there. No way
                # back is advised: what a next command does depends on what the folder holds by then.)
                return _err('the command stopped%s (%s), after it sealed %d '
                            'file(s). A clear file is removed only after its sealed file is written.%s cx protection '
                            'status %s --open counts what is sealed and what waits in clear'
                            % (' at a file that could not be read or written' if isinstance(ex.cause, OSError) else '', ex, ex.done,
                               ' What it sealed is named in the sealed list of the repository.' if ex.listed is True and ex.done else
                               ' The sealed list of the repository could not be written: what this command sealed is not '
                               'named by it.' if ex.listed is False else
                               ' The sealed list of this sealed-only repository is made at the end of such a sealing: it '
                               'is not made.' if ex.listed is None and pr.strict(went_by) else '',
                               arg1))
            except OSError as ex:
                # (before a file was sealed: the writer's turn, which another writer kept for longer than the engine
                # waits - said in the turn's own words; or the look that the sealing takes first)
                if isinstance(ex, TimeoutError):
                    return _err('%s (nothing is sealed by this command)' % ex)
                return _err('a file of the repository could not be read at this moment (%s: %s): nothing is sealed by '
                            'this command' % (type(ex).__name__, ex))
            try:
                st = pr.status(root, key, went_by)
            except OSError as ex:
                # (the sealing ENDED, its list is written; the look that follows it could not read a file - another
                # program has one for itself at this moment. The command goes on with what does not need that look.)
                if con:
                    print('cMeta warning: the sealing ended (%d file(s) sealed now), and the look at the repository that '
                          'follows it could not read a file at this moment (%s: %s): its counts are not said here'
                          % (n, type(ex).__name__, ex))
        finally:
            key = None
        looked = st is not None
        if st is None:
            st = {'sealed_only': True} if pr.strict(went_by) else {}      # (what the sealing went by, and compared with the file)
        if not vouched and st.get('sealed_only') and not pr.keep_known(self.cm, memory, root, pin, uid) and con:
            # (the word of _cmr.yaml alone said sealed-only as this command began; the sealing has ended so, and the
            # repository's list is written with its key now: remembered from here on)
            print('cMeta warning: this machine could not write down that this repository is sealed-only (the config '
                  'artifact %s of this home): the next protect or unprotect here writes it' % pr.PINS)
        if note and not pr.keep_machine_note(self.cm, noted_as, '') and con:
            # (a protect that finished: the folder says again what the repository is, the note has no more to say)
            print('cMeta warning: the note this machine keeps of its unprotect of the repository in this folder could not be taken away '
                  '(the config artifact %s of this home): while it stays, a protect here that finds no sealed list in the '
                  'folder asks for --take_clear' % pr.PINS)
        list_anew = bool(anew and st.get('sealed_only'))
        # git is told that a sealed file is bytes (the line of .gitattributes at the root: made, or added where it
        # is not there - nothing else of that file is changed, and the sealing does not hang on it)
        git_says = pr.git_attributes(root)
        e = self._reindex(root, con, opened = True)
        if e:
            return e
        if con:
            if git_says in ('made', 'added'):
                print('cMeta info: %s of the repository tells git now that a sealed file is bytes (the line "%s")'
                      % (pr.GIT_ATTRIBUTES, pr.GIT_LINE))
            elif git_says is None:
                print('cMeta warning: %s of the repository is no plain file, or could not be read or written: it is left '
                      'as it is. Where the repository is kept in git, git should be told that a sealed file is bytes (the '
                      'line "%s")' % (pr.GIT_ATTRIBUTES, pr.GIT_LINE))
            if list_anew and not first:
                print('cMeta info: the sealed list is made anew: what the folder holds now is the repository (%s)'
                      % ('this machine wrote it back in clear with unprotect' if mine and not take_clear else 'on your word'))
            for t in took:
                print('cMeta warning: on your word (--take_clear) - %s' % t)
            c = self._counts(st) if looked else {}
            if looked:
                print('cMeta info: %d file(s) sealed now; the repository holds %d sealed, %d waiting in clear, %d clear beside sealed, %d not opening'
                      % (n, c['sealed'], c['waiting'], c['clear_beside_sealed'], c['not_opening']))
            if c.get('not_opening'):
                print('cMeta warning: %d sealed file(s) in the folder do not open with the key of this repository (sealed '
                      'with another key, or damaged): they are left as they are and nobody reads them - cx protection '
                      'status %s --open counts them' % (c['not_opening'], arg1))
            odd = [(w, c[w]) for w in ('not_listed', 'other_bytes', 'meta_not_vouched', 'meta_changed') if c.get(w)]
            if odd:
                print('cMeta warning: the sealed list does not vouch for all of it (%s): those are not read - '
                      'cx protection status <repository> --open counts them' % ', '.join('%s: %d' % x for x in odd))
            if c.get('code_sealed'):
                print('cMeta warning: %d Python file(s) are sealed here: cMeta does not load code from a sealed file (a task '
                      'whose code is sealed runs nothing) - keep code in a repository that is not protected' % c['code_sealed'])
        return {'return': 0, 'repository': root, 'sealed_now': n, 'status': self._counts(st) if looked else {}, 'looked': looked, 'first': first,
                'again': again, 'block_put_back': put_back, 'word_put_back': word_back, 'list_anew': list_anew,
                'stray_list': stray, 'sealed_only': bool(st.get('sealed_only')), 'taken_on_word': took, 'git_attributes': git_says}

    def status_(self, ctx, arg1 = None, open = False, unattended = False, identity = None, passphrase_file = None,
                passphrase_env = None, repeat = None):
        """What a protected repository holds - counts only, nothing opened: its readers (from _cmr.protected.fpk, no key
        needed), sealed files, files that wait in clear, a clear file beside a sealed one. With --open (or
        --unattended) the repository key is opened too, and it says also the sealed files that do not open, for a
        sealed-only repository what its sealed list does not name or names with other bytes, and when the description
        of the key file names other readers than the file was sealed for (`readers changed`). It also says when the
        folder is not as this cMeta home registered it (`not as registered`: the line "artifact:" of its _cmr.yaml
        names another UID): nothing opens there, and --open is refused.

        Args:
            arg1 (str): The repository.
            open (bool): Open the repository key (the passphrase of my key is asked).
            unattended (bool): Open it with a key of this machine that needs no passphrase.
        """
        from cmeta import protected as pr
        con = _control(ctx).get('con', False)
        root, e = self._repository(arg1, locked_too = True)
        if e:
            return e
        row = pr._row_at(root)
        registered = pr.registered_as(root, pr.list_of(self.cm))   # what THIS home registered the folder with (None: not read)
        protected = bool(row and row.get('block'))
        out = {'return': 0, 'repository': root, 'protected': protected, 'sealed_only': bool(row and pr.strict(row))}
        key_file = ''
        if os.path.isfile(os.path.join(root, pr.KEY_FILE)):
            try:
                d, readers = pr.key_file_readers(root)
                out['readers'] = readers
            except (ValueError, OSError) as ex:
                key_file = 'not read (%s: %s)' % (type(ex).__name__, ex)
        elif protected:
            key_file = 'gone'
        pr.refresh()
        here = [x for x in pr.rows() if x['cmp'] == pr._norm(root) + os.sep]
        here = here[0] if here else None                # (the folder as every other command of this home takes it)
        key, sealed = None, []
        if open or unattended:
            if not pr.sodium_ok():
                return self._no_libsodium(con)
            key, _, e = self._repository_key(root, unattended, identity, passphrase_file, passphrase_env, repeat, row = row,
                                             sealed_for = sealed)
            if e:
                return e
        key_opened = key is not None
        other_readers = ([], [])
        remembered = []                                 # the lines of what this machine remembers here, for the hand that empties one
        try:
            try:
                out['status'] = self._counts(pr.status(root, key, row))     # (the one look of this command: above)
            except OSError as ex:
                # (another program has a file of the folder for itself at this moment, or one went away under the look)
                return _err('a file of the repository could not be read at this moment (%s: %s): nothing is said of it'
                            % (type(ex).__name__, ex))
            if key_opened:
                # whom the key file was sealed for (by a holder, inside what is sealed) against what its description says
                out['sealed_for'] = [{'key': s['key'], 'kind': s['kind'], 'public_fingerprint': public_fingerprint(s['public'])}
                                     for s in sealed]
                other_readers = pr.readers_differ(out.get('readers'), sealed)
                if other_readers[0] or other_readers[1]:
                    out['status']['readers_changed'] = True
                    out['readers_not_sealed_for'], out['readers_left_out'] = other_readers
            if key_opened and row is not None and pr.strict(row):
                # (the code of the repository against what its sealed list vouches for - where it names code)
                code = pr.vouched_code_report(root, row, key)
                if code is not None:
                    out['status']['code_vouched'] = code['vouched']
                    for word in ('changed', 'not_named', 'gone'):
                        if code[word]:
                            out['status']['code_' + word] = code[word]
                else:
                    waits = len(pr.code_files(root))
                    if waits:
                        out['status']['code_not_vouched'] = waits
            if key_file:
                out['status']['key_file_' + ('gone' if key_file == 'gone' else 'not_read')] = True
            elif 'readers' in out:
                # which key of the repository is in force, as the description of its key file says it in clear (no
                # word: the first) - and, with the key, the first letters of what a machine keeps of it (its pin)
                said = pr.key_said(root)
                if said or key_opened:
                    # (... and the whole of it, which another machine is given to take a new key: take_key)
                    out['key'] = dict(said, **({'pin': pr.pin_of(key)[:12], 'fingerprint': pr.pin_of(key)} if key_opened else {}))
            if here is not None and (here.get('kept') or here.get('gone')):
                out['status']['kept_as_protected'] = True           # the home's list keeps that this machine opened one here
            if here is not None and here.get('gone'):
                out['status']['stays_locked'] = here['gone']        # what the folder no longer says of it (pr.GONE)
            if registered is None:
                out['status']['list_not_read'] = True               # the home's list of repositories, at this moment
            if row is None:
                out['status']['cmr_not_read'] = True                # the folder's own _cmr.yaml, at this look
            elif pr.other_than_registered(row['uid'], registered):
                out['status']['not_as_registered'] = True
            elif not pr.UID.match(row['uid']) and (protected or 'readers' in out):
                out['status']['no_uid'] = True                      # a protected repository whose line names no UID
            if ((row is not None and row.get('subdir')) or pr.subdir_in_list(root, pr.list_of(self.cm))) and (protected or 'readers' in out):
                out['status']['content_in_subfolder'] = True        # (the metas of its artifacts are not sealed by protect)
            if row is not None and not pr.strict(row) and os.path.isfile(os.path.join(root, pr.LIST_FILE)):
                # a file of the sealed list's name in a repository that _cmr.yaml does not call sealed-only
                listed = pr.sealed_list(row, key) if key else None
                if not key:
                    out['status']['list_file'] = True
                elif listed is None:
                    out['status']['stray_list'] = True
                elif row.get('block'):
                    out['status']['list_without_word'] = True       # a block that does not say what its list says
                    if listed.get('open'):
                        out['status']['list_open'] = True
                elif listed.get('open'):
                    out['status']['list_open'] = True               # written back in clear (unprotect): nothing was taken out
                else:
                    out['status']['list_without_block'] = True      # a list that vouches, and no block beside it
            noted = pr.machine_note(self.cm, pr.note_name(root))
            if noted:
                # this machine keeps a note that it wrote a sealed-only repository in this folder back in clear (no
                # key is needed to say so, and nothing is written); one that a protect here has used up - a refused
                # one too - says that much and counts for no list any more
                out['status']['written_back_here'] = True
                if not pr.note_names_a_list(noted):
                    out['status']['note_used_up'] = True
            # what this machine remembers for good (only read): of the folder with no key, of the key when it was opened
            memory = pr.machine_memory(self.cm, root)
            if memory is None:
                out['status']['memory_not_read'] = True
            else:
                at, was_uid = pr.known_at(memory, root), pr.known_uid(memory, root)
                key_known = bool(key) and pr.known_key(memory, pr.pin_of(key))
                if at or key_known:
                    out['status']['remembered_sealed_only'] = True
                if at and key and at != pr.pin_of(key):
                    out['status']['remembered_other_key'] = True
                if at and was_uid and row is not None and row['uid'] != was_uid:
                    out['status']['remembered_other_uid'] = True
                remembered = ([pr.KNOWN_AT + pr.note_name(root)] if at else []) + ([pr.KNOWN_KEY + pr.pin_of(key)] if key_known else [])
        finally:
            key = None
        if protected:
            # a home that indexed the repository before it was sealed (sealed elsewhere, then pulled or synced here)
            out['status']['index_not_clear'] = pr.index_not_clear(self.cm.repos, root)
        if con:
            print('cMeta info: %s: %s%s%s' % (row['alias'] if row else arg1, 'protected' if protected else 'NOT protected',
                                               ' (sealed only)' if out['sealed_only'] else '',
                                               ' - and it STAYS LOCKED on this machine, which opened a protected repository '
                                               'in this folder (the warning below says what is gone)'
                                               if out['status'].get('stays_locked') else ''))
            for r in out.get('readers') or []:
                print('cMeta info:   reader: %s (%s, public fingerprint %s)'
                      % (_words(r['key']), _words(r['kind']), _words(r['public_fingerprint'])))
            for k, v in out['status'].items():
                print('cMeta info:   %s: %s' % (k.replace('_', ' '), v))
            if 'readers' in out:
                print('cMeta info:   repository key: %s%s%s'
                      % ('number %d' % out['key']['key_number'] if (out.get('key') or {}).get('key_number') else 'the first',
                         ', since %s' % out['key']['key_since'] if (out.get('key') or {}).get('key_since') else '',
                         ', pin %s...' % out['key']['pin'] if (out.get('key') or {}).get('pin') else ''))
                if (out.get('key') or {}).get('key_number') and out['key'].get('fingerprint') and out['status'].get('rekey') != 'staging':
                    print('cMeta info:   another machine that kept the key of before takes this one with: cx protection take_key %s '
                          '--pin=%s' % (arg1, out['key']['fingerprint']))
            if out['status'].get('rekey') == 'staging':
                print('cMeta warning: a NEW repository key is prepared for this repository and is NOT in force: the key of '
                      'before is in force, every file in place is as it was, and %d file(s) lie sealed again in the folder '
                      '%s. Nothing else is written into the repository meanwhile. cx protection rekey %s goes on with it '
                      '(on the machine that began it, by a reader of the new key); cx protection rekey %s --undo takes it '
                      'back' % (out['status'].get('rekey_waiting') or 0, pr.REKEY_FOLDER, arg1, arg1))
            if out['status'].get('rekey') == 'in force':
                print('cMeta warning: a NEW repository key is IN FORCE for this repository, and the work is not finished: %d '
                      'file(s) sealed with it wait for their place in the folder %s (a reader that holds the new key reads '
                      'them there: that folder is NOT to be removed). Nothing else is written into the repository meanwhile. cx '
                      'protection rekey %s puts them in place' % (out['status'].get('rekey_waiting') or 0, pr.REKEY_FOLDER, arg1))
            if out['status'].get('rekey') == 'odd':
                print('cMeta warning: %s' % pr.rekey_said(root))
            if out['status'].get('rekey_left_behind'):
                print('cMeta info:   (rekey left behind: %d folder(s) at the top of the repository whose name begins with '
                      '%s. - what a begin or an undo of a new key that was cut left: no part of the repository, and of no '
                      'key that is in force. The next cx protection rekey takes them away)'
                      % (out['status']['rekey_left_behind'], pr.REKEY_FOLDER))
            if out['status'].get('readers_changed'):
                self._said_other_readers(root, sealed, True, arg1, described = out.get('readers'))
            if out['status'].get('stays_locked'):
                print('cMeta warning: the repository stays locked on this machine - %s. To put it right: %s. Or, %s'
                      % (pr.gone_said(here).replace(' - cx protection status "%s" says how' % here['root'], ''),
                         self._WAY_BACK.get(here['gone']) or 'look at what the folder holds',
                         'where the folder was made a plain repository on purpose (written back in clear on another '
                         'machine, for one): cx protection forget %s, from a shell - this machine then takes the folder '
                         'for what its files say' % arg1 if os.path.isfile(os.path.join(root, '_cmr.yaml')) else
                         'where the folder is no repository of this home any more: cx repo unplug "%s" - its records '
                         'leave the index, and this machine keeps nothing more of the folder' % root))
            elif out['status'].get('kept_as_protected'):
                print('cMeta info:   (kept as protected: this machine opened the repository in this folder, and the list '
                      'of the repositories of this cMeta home keeps that: the folder stays this repository here, and '
                      'locked, whatever its clear files say later - until a holder writes it back, or "cx protection '
                      'forget" from a shell)')
            if out['status'].get('content_in_subfolder'):
                print('cMeta warning: _cmr.yaml of this folder - or its line of the list of the repositories of this cMeta '
                      'home - names a subfolder for the content of the repository ("subdir:"), and a protected repository '
                      'keeps its content in its own folder: cx protection protect '
                      'seals no meta of an artifact in a subfolder - look at what the artifacts there hold in clear')
            if out['status'].get('key_file_not_read'):
                print('cMeta warning: a file named %s is in the folder and is no key file as the engine writes one (%s): '
                      'the repository opens for nobody until its key file is put back'
                      % (pr.KEY_FILE, key_file[len('not read ('):-1]))
            if out['status'].get('key_file_gone') and not out['status'].get('stays_locked'):
                print('cMeta warning: _cmr.yaml says that this repository is protected, and its key file (%s) is not in '
                      'the folder. This machine never opened the repository: for every other command the folder is a '
                      'plain repository here - what was sealed opens for nobody, and what a command writes into it is '
                      'written IN CLEAR. Put the key file back before anybody writes there' % pr.KEY_FILE)
            if out['status'].get('list_open'):
                print('cMeta info:   (list open: its sealed list says that a holder of the key wrote the repository back '
                      'in clear - unprotect - and it was not sealed again since)')
            if out['status'].get('list_without_block'):
                print('cMeta warning: a sealed list of this repository (%s) opens with its key and does not say that the '
                      'repository was written back in clear, while _cmr.yaml does not say that it is protected: the block '
                      'was taken out of _cmr.yaml - cx protection protect puts it back' % pr.LIST_FILE)
            if out['status'].get('note_used_up'):
                print('cMeta info:   (written back here, note used up: this machine wrote a sealed-only repository in this '
                      'folder back in clear - unprotect -, and a protect here was refused or did not finish since: its '
                      'note counts for no list any more. The next protect here asks for --take_clear, after a look at '
                      'what the folder holds; whatever protect finishes in this folder takes the note away)')
            elif out['status'].get('written_back_here'):
                print('cMeta info:   (written back here: this machine keeps a note of the sealed list it wrote when it wrote '
                      'a sealed-only repository in this folder back in clear - unprotect: the protect that follows here '
                      'within a day, with that very list in the folder, asks nothing. Whatever protect finishes in this '
                      'folder takes the note away)')
            if out['status'].get('remembered_sealed_only'):
                print('cMeta info:   (remembered sealed only: this machine sealed a sealed-only repository in this folder'
                      '%s, or wrote it back in clear, and remembers that outside the folder, for good: cx protection '
                      'protect ends sealed-only here, or does nothing and says what it needs. It is kept in the config '
                      'artifact %s of this home; the engine never takes these lines away, a hand empties one with cx '
                      'config set %s "--meta.<line>=" - here: %s%s)'
                      % (' - or the repository of this key' if key_opened else '', pr.PINS, pr._pins_ref(self.cm),
                         ' and '.join(remembered), '' if key_opened else ' (with --open: the line of the key too)'))
                if not out['sealed_only'] and (protected or not out['status'].get('written_back_here')):
                    # (not after this machine's own unprotect, whose note is there: that is the round trip)
                    print('cMeta warning: this machine remembers that the repository in this folder is sealed-only, and '
                          '_cmr.yaml does not say so (%s): cx protection protect puts it back, or says what it needs'
                          % ('the word was taken out, or another repository is in the folder' if protected else
                             'the whole block was taken out, or another repository is in the folder'))
            # (a word that is not taken while the folder is not as the home registered it is not named as a way on)
            strange = bool(out['status'].get('not_as_registered'))
            if out['status'].get('remembered_other_key'):
                print('cMeta warning: the key file in this folder opens ANOTHER key than the one this machine remembers for '
                      'the sealed-only repository in this folder: cx protection protect and unprotect do nothing %s'
                      % ('here (the next warning says what comes first)' if strange else
                         'until protect --take_clear says that what the folder holds belongs here'))
            if out['status'].get('remembered_other_uid'):
                print('cMeta warning: the line "artifact:" of _cmr.yaml names ANOTHER UID than the one this machine '
                      'remembers for the sealed-only repository in this folder: cx protection protect and unprotect do '
                      'nothing %s' % ('here (the next warning says what comes first)' if strange else
                                      'until that line is put back, or protect --take_clear says that what the folder '
                                      'holds belongs here'))
            if out['status'].get('not_as_registered'):
                print('cMeta warning: %s' % pr.not_as_registered(
                    row['uid'], registered, pr.lines_naming(root, pr.list_of(self.cm)) if registered == pr.TWICE else None).replace(
                    'nothing is done in this folder, and no key is opened',
                    'cx protection protect, unprotect and readers do nothing in this folder, and what it holds opens for nobody'))
            if out['status'].get('list_not_read'):
                print('cMeta warning: the list of the repositories of this cMeta home cannot be read at this moment: whether '
                      'this folder is the repository that the home registered it as is not said here, and cx protection '
                      'protect, unprotect and readers do nothing meanwhile (again in a moment)')
            if out['status'].get('cmr_not_read'):
                print('cMeta warning: _cmr.yaml of this folder cannot be read at this moment (another program holds or '
                      'writes it, or it holds no YAML): cx protection protect, unprotect and readers do nothing meanwhile')
            if out['status'].get('no_uid'):
                print('cMeta warning: the line "artifact:" of _cmr.yaml names no UID (16 hex digits after the comma): cx '
                      'protection protect, unprotect and readers do nothing in this folder - a protected repository is '
                      'known to this machine by its UID')
            if out['status'].get('memory_not_read'):
                print('cMeta warning: what this machine remembers of protected repositories (the config artifact %s of this '
                      'home) is there and cannot be read: cx protection protect and unprotect do nothing until it is '
                      'mended ("cx config find %s" says where it is)%s' % (pr.PINS, pr.PINS, pr.memory_fault(self.cm, root)))
            if out['status'].get('list_without_word'):
                print('cMeta warning: a sealed list of this repository (%s) opens with its key, while _cmr.yaml does not say '
                      'sealed-only: the word was taken out of _cmr.yaml - %s'
                      % (pr.LIST_FILE, 'and this list says that the repository was written back in clear: cx protection '
                                       'protect asks for --take_clear (after a look), and the word is back then'
                         if out['status'].get('list_open') else 'cx protection protect puts it back'))
            if out['status'].get('stray_list'):
                print('cMeta warning: a file named %s is in the folder and does not open with the key of this repository, '
                      'and _cmr.yaml does not say sealed-only: what is left of a sealed-only repository whose word was taken '
                      'out, or a file put there by hand%s'
                      % (pr.LIST_FILE, ' (this machine remembers that the repository in this folder is sealed-only: look '
                                       'at _cmr.yaml too - its line artifact: and its block)'
                         if out['status'].get('remembered_sealed_only') else ''))
            if out['status'].get('list_file'):
                print('cMeta info:   (list file: a file named %s is in the folder while _cmr.yaml does not say sealed-only: '
                      'status --open says what it is)' % pr.LIST_FILE)
            if out['status'].get('list_under_way'):
                print('cMeta info:   (list under way: the sealed list names two versions of %d file(s) or meta(s) - a write '
                      'is under way at this moment, or one was cut: the next write into the repository settles it by what '
                      'lies in the folder. Where it stays so, what lies at one of these places cannot be read: %s)'
                      % (out['status']['list_under_way'], out['status'].get('list_under_way_at') or '-'))
            if out['status'].get('code_not_vouched'):
                print('cMeta info:   (code: %d file(s) of category definitions lie in this repository and its sealed list names '
                      'none - its categories are not found until a holder looks at the code and gives their word: '
                      'cx protection vouch %s)' % (out['status']['code_not_vouched'], row['alias'] if row else arg1))
            if 'code_vouched' in out['status']:
                wrong = [(w, out['status'].get('code_' + w) or []) for w in ('changed', 'not_named', 'gone')]
                print('cMeta info:   (code: the sealed list vouches for %d file(s) of the category definitions%s)'
                      % (out['status']['code_vouched'],
                         '' if not any(v for _w, v in wrong) else ' - and what lies there is other than that: '
                         + '; '.join('%s: %s' % ({'changed': 'changed', 'not_named': 'not named by the list', 'gone': 'named and not there'}[w],
                                                 ', '.join(_words(x) for x in v[:8]) + (' ...' if len(v) > 8 else ''))
                                     for w, v in wrong if v)
                         + '. It is not run as it is: a holder looks at it and gives their word (cx protection vouch %s), '
                           'or puts it back' % (row['alias'] if row else arg1)))
            if out['status'].get('list_older') or out['status'].get('list_number_line'):
                print('cMeta warning: nothing of this repository is read on this machine - %s' % pr.older_said(row))
            if out['status'].get('list_unread'):
                print('cMeta info:   (list not read: the sealed list cannot be read at this moment - another '
                      'program has the file for itself, or the drive does not answer. That is not "no list": again in a '
                      'moment)')
            if out['status'].get('index_not_clear'):
                print('cMeta warning: the index of this cMeta keeps more than the clear part of the meta of %d artifact(s) of this '
                      'repository - it was indexed here before it was sealed: cx repo reindex %s'
                      % (out['status']['index_not_clear'], row['alias'] if row else arg1))
        return out

    @staticmethod
    def _names_key(n, name):
        """Whether the name that somebody typed (`n`) names the key `name` of a key file: alias,UID - or one of the two."""
        n, full = str(n).strip().lower(), str(name).lower()
        alias, _, uid = full.rpartition(',') if ',' in full else (full, '', '')
        return n in (full, alias, uid) and n != ''

    def _readers_after(self, sealed, added, remove, other = ()):
        """The readers of a repository after `--remove` and `--add`: (the readers, the names taken off, the keys added,
        None) - or (None, None, None, the refusal). `sealed`: whom the key file was sealed for; `added`: the keys to add
        (_readers); `other`: the names that the description of the key file gives and that it was not sealed for."""
        fits = lambda n, r: self._names_key(n, r['key'])
        removes, renewed = [], []
        for n in [remove] if isinstance(remove, str) else list(remove or []):
            hits = [r['key'] for r in sealed if fits(n, r)]
            if len(hits) > 1:
                return None, None, None, _err('%s names %d readers of this repository (%s): name one by alias,UID' % (n, len(hits), ', '.join(hits)))
            if hits:
                removes.append(hits[0])
            elif not any(fits(n, {'key': name}) for name in other):
                # (a name that the description alone gives is "taken off" by writing the description anew: below)
                return None, None, None, _err('not a reader of this repository: %s' % n)
        readers = [r for r in sealed if r['key'] not in removes]
        def alias_of(name):
            name = str(name).lower()
            return name.rpartition(',')[0] if ',' in name else name
        for a in added:
            if any(r['public'] == a['public'] for r in readers):
                continue                            # a reader already, by its public half: nothing changes for it
            there = [r for r in readers if same_key(r['key'], a['key'])]
            if there:
                # A reader that the key file was sealed for is not replaced by --add: the key of that name is
                # found among the key artifacts of EVERY plugged repository, and one of them may be brought by
                # somebody else. Taken off and added in one command, it is the holder's own word.
                return None, None, None, _err('%s is a reader of this repository: the key file was sealed for it with the public half '
                            '%s, and the key artifact that this home finds for it - %s, %s - has another one (%s). A '
                            'reader is not replaced by --add. --remove=%s --add=%s in one command takes the reader '
                            'off and seals for the key that this home finds - compare its public fingerprint with '
                            'the reader\'s own first'
                            % (_words(there[0]['key']), public_fingerprint(there[0]['public']), _words(a['key']),
                               _words(a.get('at') or 'its folder is not known', 1000), public_fingerprint(a['public']),
                               _words(there[0]['key']), _words(a['key'])))
            alike = [r for r in readers if alias_of(r['key']) == alias_of(a['key'])]
            asked = str(a.get('asked') or '').strip().lower()
            if alike and not (asked == str(a['key']).lower() or asked.endswith(':' + str(a['key']).lower())):
                # ... and a name without its UID that names a reader, found here as ANOTHER key (the same alias,
                # another UID), says too little: the key to add beside that reader is named whole
                return None, None, None, _err('%s names a reader of this repository (%s, public fingerprint %s), and the key artifact '
                            'that this home finds under that name is another key: %s (public fingerprint %s, %s). '
                            'Nothing is changed. A key that is added beside a reader of the same alias is named whole, '
                            'by alias,UID'
                            % (_words(a.get('asked')), _words(alike[0]['key']), public_fingerprint(alike[0]['public']),
                               _words(a['key']), public_fingerprint(a['public']), _words(a.get('at') or 'its folder is not known', 1000)))
            readers = readers + [a]
            renewed.append(a)
        return readers, removes, renewed, None

    def readers_(self, ctx, arg1 = None, add = None, remove = None, unattended = False, identity = None, passphrase_file = None,
                 passphrase_env = None, repeat = None):
        """Who may open a protected repository; --add / --remove change it (--add+=<key> for more than one). The
        repository key is opened (my key, or --unattended a key of this machine), then sealed again FOR the readers
        that stay and the ones added. Who stays is what the key file was SEALED for - the holder who sealed it wrote
        its readers, with their public halves, inside what is sealed - and never what the description at the head of
        the file says: that is in clear, and anybody who writes the folder can put a name into it. A name that the
        description gives and that the file was not sealed for is said and not taken on (--remove=<that name> is the
        same as any other change: the description is written anew); a reader that it leaves out is sealed for again.
        A key that is added is found by name among the key artifacts (protection.key) of every plugged repository,
        as --for finds it: the command says its public fingerprint and the folder of its artifact. A name that is a
        reader with another public half than the key that is found is refused - a reader is not replaced by --add;
        taken off and added in one command (--remove=<the reader's name> --add=<the name of the key that is found>:
        the refusal names both) it is. With no --add and no --remove the readers are
        listed as the description says them, with no key ("cx protection status --open" says when that is not what
        the file was sealed for). A reader taken
        off may have kept the repository key: only a new key shuts them out for good (cx protection rekey). In a folder whose
        _cmr.yaml names another UID than this cMeta home registered the folder with, nothing is changed and no key
        is opened.

        Args:
            arg1 (str): The repository.
            add (list): Keys of protection.key to add as readers.
            remove (list): Readers to take off, by the name the key file gives them.
            unattended (bool): Open the repository key with a key of this machine that needs no passphrase.
        """
        from cmeta import protected as pr
        con = _control(ctx).get('con', False)
        root, e = self._repository(arg1)
        if e:
            return e
        if not os.path.isfile(os.path.join(root, pr.KEY_FILE)):
            return _err('%s is not protected (no %s): cx protection protect %s --for=<key>' % (arg1, pr.KEY_FILE, arg1))
        d, now = pr.key_file_readers(root)
        adds = [add] if isinstance(add, str) else list(add or [])
        removes = [remove] if isinstance(remove, str) else list(remove or [])
        if not adds and not removes:
            if con:
                for r in now:
                    print('cMeta info: reader: %s (%s, public fingerprint %s)'
                          % (_words(r['key']), _words(r['kind']), _words(r['public_fingerprint'])))
            return {'return': 0, 'repository': root, 'readers': now}
        if pr.rekey_said(root):
            return _err(pr.rekey_said(root))            # (a new repository key is being taken: its readers are the ones it was made for)
        added, e = self._readers(adds) if adds else ([], None)  # (the keys to add: found here by name, nothing opened)
        if e:
            return e
        if not pr.sodium_ok():
            return self._no_libsodium(con)
        sealed, seen = [], {}
        key, row, e = self._repository_key(root, unattended, identity, passphrase_file, passphrase_env, repeat, sealed_for = sealed,
                                           seen = seen)
        if e:
            return e
        try:
            # Who stays is what the key file was SEALED for - written inside it by the holder who sealed it, with the
            # public half of each reader - and never what its description says: the description is in clear, and
            # anybody who writes the folder can put a name into it (the name of a key that this home knows would
            # have been sealed for here).
            other, left_out = pr.readers_differ(now, sealed)
            readers, removes, renewed, e = self._readers_after(sealed, added, remove, other)
            if e:
                return e
            if not readers:
                return _err('nobody would open the repository: one reader at least stays')
            try:
                # (inside the turn, and only over the very file that was opened: where a new repository key was taken
                # since - this command may have waited for a passphrase -, the key that it holds is the key of before,
                # and a key file that seals THAT over the new one would leave every file sealed for nobody)
                with pr.turn(root):
                    if pr.rekey_said(root):
                        raise pr.Refused(pr.rekey_said(root))
                    if not seen.get('mark') or pr.key_file_mark(root) != seen['mark']:
                        raise pr.Refused('the key file of this repository changed since this command opened it (another command '
                                         'changed the readers, or took a new repository key): nothing is changed by this one '
                                         '- again')
                    # (which key of the repository it is, as the description said it: the same key, said the same)
                    said = pr.key_said(root)
                    pr.write_key_file(root, readers, key, row['uid'], **({'said': said} if said else {}))
            except (pr.Refused, Refused, OSError) as x:
                return _err('%s' % x)
        finally:
            key = None
        readers = [dict(r, public_fingerprint = public_fingerprint(r['public'])) for r in readers]
        e = self._block(root, readers, bool(pr.strict(row)),    # (the row that was asked about: _repository_key)
                        before = 'The key file is sealed again for the readers as this command changed them')
        if e['return'] > 0:
            return e
        left_out = [n for n in left_out if n not in removes]
        if con:
            print('cMeta info: the readers of %s are now: %s' % (row['alias'], ', '.join(_words(r['key']) for r in readers)))
            if removes:
                print('cMeta warning: %s may have kept the repository key: a new repository key shuts them out for good - cx '
                      'protection rekey %s' % (', '.join(removes), arg1))
            for a in renewed:
                # (a key that this command added: which one it is - found by its name among the key artifacts of
                # every plugged repository)
                print('cMeta info: added %s: public fingerprint %s, its key artifact is %s'
                      % (_words(a['key']), public_fingerprint(a['public']), _words(a.get('at') or 'in a folder that is not known', 1000)))
            if other:
                print('cMeta warning: the description of the key file named %d reader(s) that the key file was NOT sealed for '
                      'by a holder of its key: %s. Not taken on - the repository key was never sealed for them, and is not '
                      'now. (The description is in clear: anybody who writes the folder can put a name into it.)'
                      % (len(other), ', '.join(_words(n) for n in other)))
            if left_out:
                print('cMeta warning: the description of the key file left out %d reader(s) that the key file was sealed '
                      'for: %s. Sealed for again.' % (len(left_out), ', '.join(_words(n) for n in left_out)))
        out = {'return': 0, 'repository': root, 'readers': [{k: r.get(k) for k in ('key', 'kind', 'public_fingerprint')} for r in readers]}
        if renewed:
            out['added'] = [{'key': a['key'], 'public_fingerprint': public_fingerprint(a['public']), 'at': a.get('at')} for a in renewed]
        if other:
            out['not_sealed_for'] = other
        if left_out:
            out['left_out'] = left_out
        return out

    def vouch_(self, ctx, arg1 = None, withdraw = False, sealed = False, clear = False, unattended = False, identity = None,
               passphrase_file = None, passphrase_env = None, repeat = None):
        """A holder's word for the code of a SEALED-ONLY repository as it lies there now. The category definitions of a
        protected repository (`category/`) are clear files that no sealed list names, and whoever writes the folder
        writes them: a sealed-only repository therefore defines no category of its own - until a holder gives their
        word for its code. This command opens the repository key (my key, or --unattended a key of this machine)
        and names every file of the category definitions in the repository's sealed list with the hash of its bytes.
        From then on a category of the repository counts, for a call that holds the key, as the list names it: its
        meta, its API files, their helper modules. A file that the list does not name is no code, and one that was
        changed is not run - until a holder gives their word again, with this command. A call that cannot open the
        list finds none of the repository's categories, as it finds none of its artifacts. Look at the code BEFORE
        this command (git diff, cx protection status): it vouches for what lies there. --withdraw takes the word
        back: the repository defines no category any more.

        --sealed seals the code with it: every Python file of the category definitions becomes <file>.fpk (its clear
        file and its compiled copies go), and a call that holds the key runs it from memory - nothing of it is
        written to a disk in clear. A new version is written in clear beside the sealed file (or --clear writes all of
        it back), and this command with --sealed puts it in its place. What a repository kept in git holds of its
        history is not changed: code that was committed in clear stays readable there.

        Args:
            arg1 (str): The repository.
            withdraw (bool): The list names no code any more.
            sealed (bool): Seal the Python files of the code that lie there in clear.
            clear (bool): Write the sealed Python files of the code back in clear.
            unattended (bool): Open the repository key with a key of this machine that needs no passphrase.
        """
        from cmeta import protected as pr
        con = _control(ctx).get('con', False)
        root, e = self._repository(arg1)
        if e:
            return e
        if not os.path.isfile(os.path.join(root, pr.KEY_FILE)):
            return _err('%s is not protected (no %s): cx protection protect %s --for=<key> --sealed_only' % (arg1, pr.KEY_FILE, arg1))
        if not pr.sodium_ok():
            return self._no_libsodium(con)
        if (withdraw and (sealed or clear)) or (sealed and clear):
            return _err('--withdraw, --sealed and --clear: one of them')
        key, row, e = self._repository_key(root, unattended, identity, passphrase_file, passphrase_env, repeat)
        if e:
            return e
        try:
            if not pr.strict(row):
                return _err('%s is not a sealed-only repository: its code is vouched for by a sealed list, which a '
                            'sealed-only repository alone has (cx protection protect %s --sealed_only)' % (arg1, arg1))
            said = {}
            try:
                L = pr.vouch_code(root, key, withdraw = bool(withdraw), sealed = True if sealed else False if clear else None, said = said)
            except (pr.Refused, Refused, TimeoutError, OSError) as x:
                return _err('%s' % x)
        finally:
            key = None
        pr.refresh()
        named = L.get(pr.CODE_LIST) if isinstance(L.get(pr.CODE_LIST), dict) else {}
        in_memory = sum(1 for place in named if place.endswith('.py.fpk'))
        if con:
            if withdraw:
                print('cMeta info: the sealed list of %s names no code any more: the repository defines no category '
                      'until a holder gives their word again (cx protection vouch %s)' % (row['alias'], row['alias']))
            else:
                print('cMeta info: the code of %s is vouched for as it lies there now: %d file(s) of its category definitions. '
                      'A file of them that is changed or added is not run until a holder gives their word again '
                      '(cx protection vouch %s); a call that holds no key of the repository finds none of its categories'
                      % (row['alias'], len(named), row['alias']))
                for word, places in (('changed since the last word', said.get('changed')), ('new', said.get('new')), ('gone', said.get('gone'))):
                    if places:
                        print('cMeta info:   %s: %s' % (word, ', '.join(_words(x) for x in places[:12]) + (' ... (%d in all)' % len(places) if len(places) > 12 else '')))
                if in_memory:
                    print('cMeta info: %d Python file(s) of it are sealed: a call that holds the key runs them from memory'
                          % in_memory)
                    in_clear = sum(1 for place in named if place.endswith('.py'))
                    if in_clear:
                        print('cMeta info: %d Python file(s) of it lie there in clear beside that: --sealed seals them too' % in_clear)
        return {'return': 0, 'repository': root, 'vouched': len(named), 'code_sealed': in_memory, 'withdrawn': bool(withdraw),
                'changed': said.get('changed') or [], 'new': said.get('new') or [], 'gone': said.get('gone') or []}

    # (why a file of a new key could not be put in place - pr.rekey_finish -, as the words of a sentence)
    _LEFT = {'held': 'another program has it open: close it',
             'not read': 'it cannot be read at this moment',
             'changed': 'what lies there is not what was sealed again: written by a program without the engine, or put there by hand - '
                        'look at it, take it out of the folder, and what was sealed again goes there',
             'damaged': 'what was sealed again for it is damaged or gone, and the file of before does not open here',
             'not planned': 'a file that the work did not put into its folder: look at it and take it out'}

    def _stays_reader(self, seen, sealed, readers):
        """Whether who opened the repository for this command (`seen`: _repository_key) opens it for the new `readers` too:
        the key that opened it is among them, by its public half - or a team's key of which the person holds a copy on
        this machine is. `sealed`: the readers that the key file in place was sealed for. (True, the name of that key)."""
        name, person = str(seen.get('with') or ''), str(seen.get('person') or '')
        mine = [s['public'] for s in sealed if name and same_key(s['key'], name)]
        for n in (name, person):
            mine += [r['public'] for r in (self._readers(n)[0] or [])] if n else []
        if any(r['public'] in mine for r in readers):
            return True, name
        rows = self.cm.access({'category': KEYS, 'command': 'status', 'con': False}).get('keys') or []
        held = set(k.get('public') for k in rows if k.get('kind') == 'team' and person and
                   any(same_key(str(h.get('key') or ''), person) for h in k.get('holders') or []))
        return any(base64.b64encode(r['public']).decode('ascii') in held for r in readers), name

    def rekey_(self, ctx, arg1 = None, undo = False, add = None, remove = None, unattended = False, identity = None,
               passphrase_file = None, passphrase_env = None, repeat = None, **more):
        """A NEW repository key for a protected repository: every sealed file is opened with the key in force and sealed
        again under a new one, and the new key is sealed FOR the readers that --for names (one more with each
        --for+=<key>) - without --for: the readers that the key file of today was sealed for, without the ones that
        --remove names and with the ones that --add names. What `readers --remove`
        cannot do - a reader that was taken off may have kept the repository key - this does: the key of before
        opens nothing of the repository as it is from then on. WHEN A READER LEAVES: cx protection readers
        <repository> --remove=<key>, then cx protection rekey <repository> - or, in one, cx protection rekey
        <repository> --remove=<key>. For every repository that the key reads: cx protection rekey_all <key>.

        The one who runs it holds the new key, and stays a reader: readers without a key that opens the repository
        here are refused.

        The clear content of every file stays byte for byte what it was, at the same place and under the same name
        (the dates and names of dated records too); what is in clear stays as it is; the sealed list of a sealed-only
        repository names its artifacts and places as before, its number one more.

        HOW IT RUNS, so that every file opens at every moment, also after the command was cut between any two files:
        (1) the new key is made, and its key file written into a folder of this work inside the repository
        (.cmr-rekey) - from then on nothing else is written into the repository (every other writer is refused, and
        says why); (2) every sealed file is sealed again INTO THAT FOLDER, each at its place - nothing in place is
        touched, the key of before is in force, and every reader reads on; (3) when all of it is there and was
        looked at again, the key file of the new key takes the place of the key file of before, by one replace: THE
        NEW KEY IS IN FORCE; (4) the files go into their places, one replace each - a reader that holds the new key
        reads a file that is not in its place yet where it waits; (5) every file is looked at in its place: only when
        each of them opens with the new key, the copy of the key file of before and the folder of the work go. The
        drive needs room for the sealed files a second time.

        A SECOND RUN says where the first one stopped and goes on: before (3), on the machine that began it and by a
        reader of the new key, it seals the rest again and puts the key in force - or, with --undo, takes all of it
        back (the folder goes; the key of before never stopped being in force). After (3) it puts the rest in place;
        there is no way back then. `cx protection status` says which of the two it is, and how many files wait.
        A file that another program has open (Windows) is waited for for a moment, then named: what waits for its
        place is read where it waits, and the next run puts it there.

        THIS MACHINE'S PIN of the repository key is replaced by this command alone, on its holder's word: before
        anything is written the machine notes the pin of the key that it is about to make, beside its pins. ANOTHER
        MACHINE that opened the repository before meets the new key at its next open as the pins define it: the
        repository stays locked there, and says so, until its owner takes the new key by the line that this command
        ends with (cx protection take_key).

        WHAT A NEW KEY DOES NOT REACH: copies, backups, synced folders and the history of a git repository that were
        made before hold the files sealed under the key of before - whoever kept that key reads them there, and a
        reader that was taken off keeps what they read. A program that holds the key of before in its memory reads
        less and less from (3) on, and nothing at the end, and writes nothing: it is unlocked again.

        From a shell, or by a call without a scope and with no keys handed to it.

        Args:
            arg1 (str): The repository.
            undo (bool): Take back a new key that is prepared and not in force yet.
            add (str): A key that becomes a reader with the new key (one more with each --add+=<key>).
            remove (str): A reader of today that the new key is not sealed for (one more with each --remove+=<key>).
            unattended (bool): Open the repository key with a key of this machine that needs no passphrase.
            identity (str): Who I am, to open the repository key (else as protection.key says it).
            passphrase_file (str): A file whose first line is the passphrase of my key.
            passphrase_env (str): The environment variable that holds it.
            repeat (int): How many times a passphrase typed at the console is asked when it does not open (3).
        """
        from cmeta import protected as pr
        con = _control(ctx).get('con', False)
        named = more.pop('for', None)
        if more:
            return _err('cx protection rekey takes no %s (--help lists what it takes)' % ', '.join('--' + k for k in sorted(more)))
        changed = bool(add) or bool(remove)
        if named is not None and changed:
            return _err('--for names every reader of the new key: it is said without --add and --remove, which change the readers of today')
        root, e = self._repository(arg1)
        if e:
            return e
        repos = self.cm.repos
        why = repos.managing_refused() if hasattr(repos, 'managing_refused') else None
        if why:
            return _err(why)
        if getattr(repos, 'given', None) or pr.keys_handed():
            return _err('a new repository key is taken from a shell, or by a call without a scope and with no keys handed to it')
        if not pr.sodium_ok():
            return self._no_libsodium(con)
        row = pr._row_at(root)
        if not os.path.isfile(os.path.join(root, pr.KEY_FILE)) or not (row or {}).get('block'):
            return _err('%s is not protected (its key file %s and the block "protected:" of its _cmr.yaml are not both '
                        'there): no new key is taken - cx protection status %s says how the folder is' % (arg1, pr.KEY_FILE, arg1))
        if row.get('subdir') or pr.subdir_in_list(root, pr.list_of(self.cm)):
            return _err('this repository keeps its content in a subfolder (the line "subdir:" of its _cmr.yaml, or of its '
                        'line in the list of the repositories of this cMeta home): no new key is taken')
        state = pr.rekey_state(root)
        if state == 'odd':
            return _err(pr.rekey_said(root))
        memory = pr.machine_memory(self.cm, root)
        if memory is None:
            return _err('what this machine remembers of protected repositories (the config artifact %s of this home) is '
                        'there and cannot be read: no new key is taken - its pin could not be kept. Mend that artifact '
                        '("cx config find %s" says where it is), then again%s' % (pr.PINS, pr.PINS, pr.memory_fault(self.cm, root)))
        if undo:
            return self._rekey_undone(root, row, named is not None or changed, con)

        # the words that open a key file of this repository, for each one that this command opens
        words = {'unattended': unattended, 'identity': identity, 'passphrase_file': passphrase_file, 'passphrase_env': passphrase_env,
                 'repeat': repeat}
        sealed, seen = [], {}                           # the readers that the key file IN PLACE was sealed for, how it opened
        key, row, e = self._repository_key(root, row = row, sealed_for = sealed, seen = seen, **words)
        if e:
            return e
        uid = row['uid']
        old, new, readers, went, pinned, staged, done = None, None, None, [], True, None, None

        def wanted():
            # (the readers that the words of this command ask for: (the readers, None) or (None, the refusal))
            if named is not None:
                return self._readers(named)
            added, e = self._readers(add) if add else ([], None)
            if e or not changed:
                return (None, e) if e else (list(sealed), None)
            return self._readers_after(sealed, added, remove)[::3]

        try:
            if state == 'in force':
                if named is not None or changed:
                    return _err('the new key of this repository is in force already, sealed for its readers: the rest of '
                                'the work is done without --for, --add and --remove (cx protection readers changes the readers '
                                'after it)')
                new, readers = key, list(sealed)
            else:
                e = self._rekey_less_strict(root, row, key, memory, arg1)
                if e:
                    return e
            if state == 'staging':
                staged_for = []
                new, _, e = self._repository_key(root, row = row, sealed_for = staged_for, pin = False,
                                                 key_file = os.path.join(root, pr.REKEY_FOLDER, pr.KEY_FILE), **words)
                if e:
                    return _err('a new key is prepared for this repository and is not in force, and its key file does not '
                                'open here (%s). The work is gone on with on the machine that began it, by a reader of the '
                                'NEW key - or taken back: cx protection rekey %s --undo (the key of before is in force, '
                                'and stays)' % (e.get('error'), arg1))
                if memory.get(pr.NEW_KEY + uid) != pr.pin_of(new):
                    new = None
                    return _err('a new key is prepared for this repository and is not in force, and it is not the key that '
                                'a command of THIS machine made (the machine keeps no note of it): it is not put in force '
                                'here. Go on with it on the machine that began it - or take it back: cx protection rekey '
                                '%s --undo, then again' % arg1)
                if named is not None or changed:
                    asked, e = wanted()
                    if e:
                        return e
                    if sorted(r['public'] for r in asked) != sorted(r['public'] for r in staged_for):
                        return _err('the new key that is prepared for this repository was sealed for other readers (%s) '
                                    'than this command names now: go on without --for, --add and --remove, or take it back '
                                    'first (--undo)' % ', '.join(_words(r['key']) for r in staged_for))
                old, readers = key, staged_for
            elif not state:
                readers, e = wanted()
                if e:
                    return e
                if not readers:
                    return _err('nobody would open the repository: the new key is sealed for one reader at least')
                stays, me = self._stays_reader(seen, sealed, readers)
                if not stays and not unattended:        # (unattended: any key of this machine will do - asked of the new key file itself, below)
                    return _err(NOT_A_READER % ('the key that opens this repository here (%s) is not among the readers of the '
                                                'new key' % _words(me or 'not known')))
                old, new = key, new_key()
            went = [s['key'] for s in sealed if state != 'in force' and not any(r['public'] == s['public'] for r in readers)]
            number = int(pr.key_said(root).get('key_number') or 1) + (0 if state == 'in force' else 1)
            when = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            noted = mine = False
            try:
                with pr.turn(root):
                    if pr.rekey_state(root) != state or not seen.get('mark') or pr.key_file_mark(root) != seen['mark']:
                        raise pr.Refused('another command changed the readers of this repository, or took a new key for it, '
                                         'while this one opened it or waited for its turn: nothing is done by this one - cx '
                                         'protection status says how the folder is; again')
                    if state != 'in force':
                        if not state:
                            pr.rekey_swept(root)
                            # (the holder's word, on this machine's side, BEFORE anything of the new key is in the
                            # folder: where the command is cut after the key is in force, this machine knows the
                            # key as its own. Inside the turn: the note of another run is not written over)
                            noted = pr.keep_new_key(self.cm, uid, pr.pin_of(new))
                            if not noted:
                                raise pr.Refused('this machine could not note the key that it is about to make (the config '
                                                 'artifact %s of this home): no new key is taken' % pr.PINS)
                            pr.rekey_begin(root, readers, new, uid, {'key_number': number, 'key_since': when})
                            mine = True
                            if unattended or passphrase_file or passphrase_env:
                                # (the one file that every other one will open by: opened as it lies there, by the
                                # reader who is here - where that asks nothing)
                                again, _, e = self._repository_key(root, row = row, pin = False,
                                                                   key_file = os.path.join(root, pr.REKEY_FOLDER, pr.KEY_FILE), **words)
                                opens, again = bool(again) and again == new, None
                                if not opens:
                                    raise pr.Refused(NOT_A_READER % ('the key file of the new key does not open here for the '
                                                                     'readers that it is sealed for (%s)'
                                                                     % ((e or {}).get('error') or 'it seals another key')))
                        staged = pr.rekey_stage(root, row, old, new, progress = (lambda i, n: print(
                            'cMeta info:   sealed again %d of %d' % (i, n), flush = True) if i % 500 == 0 else None) if con else None)
                        pr.rekey_flip(root, row, new)
                    # THE NEW KEY IS IN FORCE from here on: this machine's pin first, then every file into its place
                    pinned = pr.take_new_pin(self.cm, uid, new, pr.pin_of(old) if old else '')
                    if pr.strict(row):
                        pr.keep_known(self.cm, pr.machine_memory(self.cm, root), root, pr.pin_of(new), uid)
                    done = pr.rekey_finish(root, row, new, old_key = old)
                    if done['left'] and old is None and any(w in ('changed', 'damaged') for w in done['left'].values()):
                        # (a run that goes on with the work of another one holds the new key alone: what lies in place
                        # under the key of before opens with the copy of ITS key file, which the work keeps till its
                        # end - for a reader of that day)
                        old = self._key_of_before(root, row, new, words)
                        if old:
                            rest = pr.rekey_finish(root, row, new, old_key = old)
                            done = dict(rest, placed = done['placed'] + rest['placed'], in_place = done['in_place'] + rest['in_place'],
                                        back = done['back'] + rest['back'])
                    if done['ended'] and pinned:
                        # (a pin that could not be written stays noted: the next command that opens the key keeps it)
                        pr.keep_new_key(self.cm, uid, '')
            except (pr.Refused, Refused, OSError) as x:
                now = pr.rekey_state(root)
                tail = ''
                if noted and now in ('', 'staging') and (mine or not now):
                    # (begun by this command, and not in force: taken back at once - nothing in place was touched)
                    try:
                        if now:
                            with pr.turn(root):
                                pr.rekey_undo(root)
                        pr.keep_new_key(self.cm, uid, '')
                        tail = '. Nothing is changed: the key of before is in force, and what this command prepared is taken back'
                    except (pr.Refused, Refused, OSError):
                        tail = ('. The key of before is in force; what this command prepared could not be taken back at '
                                'this moment: cx protection rekey %s --undo' % arg1)
                elif now == 'staging':
                    tail = ('. The key of before is in force, and what was prepared stays: again, or cx protection rekey '
                            '%s --undo takes it back' % arg1)
                elif now == 'in force':
                    tail = ('. THE NEW KEY IS IN FORCE, and files wait for their place (they are read where they wait): cx '
                            'protection rekey %s puts them in place' % arg1)
                return _err('%s: %s%s' % (type(x).__name__, x, tail))
        finally:
            key = old = None
        if done['left'] or not done['ended']:
            new = None
            left = sorted(done['left'].items())
            return dict(_err('the new key of this repository is in force, and %s. Every file that waits for its place is read '
                             'where it waits, and nothing is put over what the work did not seal again itself. Then again: cx '
                             'protection rekey %s'
                             % ('%d file(s) could not be put in place yet: %s%s'
                                % (len(left), '; '.join('%s - %s' % (_words(p), self._LEFT.get(w, w)) for p, w in left[:8]),
                                   '; ...' if len(left) > 8 else '') if left else
                                'the folder of the work (%s) holds what the work did not put there, and stays: look at it, and '
                                'remove it' % pr.REKEY_FOLDER, arg1)),
                        repository = root, rekey = 'in force', left = done['left'], placed = done['placed'])
        readers = [dict(r, public_fingerprint = public_fingerprint(r['public'])) for r in readers]
        strict = bool(done['sealed_only'])
        if state == 'in force' and not done['planned'] and memory.get(pr.NEW_KEY + uid) != pr.pin_of(new):
            # (a folder of the work with nothing in it but itself: what is left of a run that had ended - or a folder
            # that somebody put there. No key was taken by this command, and it does not say that one was)
            new = None
            if con:
                print('cMeta info: NO new key was taken by this command: a folder %s lay in %s in which nothing waited, and it is '
                      'taken away. The key in force is %s, and every sealed file opens with it. For a new key: the same '
                      'command again' % (pr.REKEY_FOLDER, row['alias'],
                                         'its key number %d' % number if number > 1 else 'its first one'))
            return {'return': 0, 'repository': root, 'rekey': 'cleared', 'resumed': state, 'key_number': number, 'placed': 0}
        whole = pr.pin_of(new)                          # the fingerprint that another machine is given (take_key)
        new = None
        e = self._block(root, readers, strict,
                        before = 'The new repository key is in force, and every sealed file is sealed with it: the block names '
                                 'the readers of before until the next change of the readers writes it (cx protection readers)')
        if e['return'] > 0:
            return e
        files = (staged or {}).get('files')
        out = {'return': 0, 'repository': root, 'rekey': 'done', 'resumed': state or False, 'key_number': number, 'pinned': bool(pinned),
               'fingerprint': whole,
               'placed': done['placed'], 'in_place': done['in_place'], 'late': done['late'],
               'readers': [{k: r.get(k) for k in ('key', 'kind', 'public_fingerprint')} for r in readers]}
        if files is not None:
            out['files'] = files
        if went:
            out['no_longer_readers'] = went
        for word in ('back', 'missing', 'not_opening'):
            if done[word]:
                out[word] = done[word]
        if con:
            print('cMeta info: %s has a NEW repository key (its key number %d): %s, %d put in place now; sealed for %s '
                  '(fingerprints only are said)'
                  % (row['alias'], number, '%d sealed file(s) sealed again' % files if files is not None else
                     'the files were sealed again by an earlier run', done['placed'] + done['late'],
                     ', '.join(_words(r['key']) for r in readers)))
            if state:
                print('cMeta info: gone on with a run that was cut - %s'
                      % ('the key of before was still in force' if state == 'staging' else 'the new key was in force already'))
            for r in readers:
                print('cMeta info: sealed for %s: public fingerprint %s' % (_words(r['key']), r['public_fingerprint']))
            if went:
                print('cMeta warning: no longer readers: %s - the key that they may have kept opens nothing of the repository '
                      'as it is from now on' % ', '.join(_words(n) for n in went))
            some = lambda places: ', '.join(_words(p) for p in places[:8]) + (', ...' if len(places) > 8 else '')
            if done['back']:
                print('cMeta warning: %d file(s) were gone from their place when the new key came into force, and are there again '
                      '(taken away by a program without the engine while the work ran?): %s' % (len(done['back']), some(done['back'])))
            if done['missing']:
                print('cMeta warning: %d file(s) that were sealed again are neither in their place nor where they waited - taken '
                      'away by a program without the engine: %s' % (len(done['missing']), some(done['missing'])))
            if done['not_opening']:
                print('cMeta warning: %d sealed file(s) that came into the folder while the work ran open neither with the key of '
                      'before nor with the new one, and are left as they are: %s' % (len(done['not_opening']), some(done['not_opening'])))
            if not pinned:
                print('cMeta warning: this machine could not keep the pin of the new key (the config artifact %s of this home '
                      'could not be written at this moment, or holds the pin of ANOTHER key under the UID %s by now): the next '
                      'command that opens the repository keeps it. Where the repository stays locked here, empty that line'
                      % (pr.PINS, uid))
            print('cMeta info: what a new key does not reach - copies, backups, synced folders and the history of a git '
                  'repository made before now hold the files sealed under the key of before: whoever kept that key reads '
                  'them there. A program that holds the key of before in its memory (a server that was unlocked) reads '
                  'and writes nothing of the repository any more: it is unlocked again')
            print('cMeta info: another machine that opened this repository before keeps the key of before, and stays locked '
                  'when the new files reach it. Its owner runs this there - the line is given by you, never read from the '
                  'repository: cx protection take_key %s --pin=%s' % (arg1, out['fingerprint']))
        return out

    def rekey_all_(self, ctx, arg1 = None, instead = None, yes = False, unattended = False, identity = None, passphrase_file = None,
                   passphrase_env = None, repeat = None):
        """ONE key leaves every protected repository of this cMeta home: each repository that is sealed for it is named, asked
        about, and gets a NEW repository key for its readers without that key - with --instead: with another key in its
        place. One after the other, each as `cx protection rekey <repository> --remove=<key>` does it.

        For a person who leaves: cx protection rekey_all <their key>. For a team that lost a member - the member may have
        kept the team's key itself, so taking their copy away is not enough: make the team a new key first (cx
        protection.key team <new key> --holders=<who stays> ...), then cx protection rekey_all <the team's key of
        before> --instead=<the new one>.

        Which repositories: those that this home names, by the readers that their key files were sealed for - where this
        command opens them without a question (--unattended, a passphrase from a file or a variable) as it is written
        inside what is sealed; else as the description of the key file says it, in clear. A repository in which an
        earlier run was cut is named too, and gone on with. A repository that refuses is said, and the next one is
        asked about; asked again, the command names what is left.

        --yes answers each question; -q alone asks nothing, and does nothing. A repository that is not plugged into this
        home is not known to it: what else the key reads, its holders know. From a shell, or by a call without a scope
        and with no keys handed to it.

        Args:
            arg1 (str): The key that leaves: a reader, by its alias, its UID or alias,UID.
            instead (str): The key that takes its place.
            yes (bool): A new key for every one of them, with no question.
            unattended (bool): Open each repository key with a key of this machine that needs no passphrase.
            identity (str): Who I am, to open them (else as protection.key says it).
            passphrase_file (str): A file whose first line is the passphrase of my key.
            passphrase_env (str): The environment variable that holds it.
            repeat (int): How many times a passphrase typed at the console is asked when it does not open (3).
        """
        from cmeta import protected as pr
        control = _control(ctx)
        con = control.get('con', False)
        if not arg1:
            return _err('which key leaves? cx protection rekey_all <key> [--instead=<key>]')
        if not all(hasattr(pr, word) for word in _CORE):
            return _err(OLDER_CORE)
        repos = self.cm.repos
        why = repos.managing_refused() if hasattr(repos, 'managing_refused') else None
        if why:
            return _err(why)
        if getattr(repos, 'given', None) or pr.keys_handed():
            return _err('a new repository key is taken from a shell, or by a call without a scope and with no keys handed to it')
        if not pr.sodium_ok():
            return self._no_libsodium(con)
        if instead:
            _, e = self._readers(instead)               # (before anything is asked or opened: it is a key that can be sealed for)
            if e:
                return e
        pr.home_of(self.cm)
        pr.refresh()
        words = {'unattended': unattended, 'identity': identity, 'passphrase_file': passphrase_file, 'passphrase_env': passphrase_env,
                 'repeat': repeat}
        silent = bool(unattended or passphrase_file or passphrase_env)
        todo, not_known = [], []
        for x in pr.rows():
            if x.get('strange') or x.get('gone'):
                not_known.append(x)
                continue
            root, sealed, e = x['root'], [], None
            if silent:
                e = self._repository_key(root, sealed_for = sealed, **words)[2]
            if e or not silent:
                try:
                    sealed = pr.key_file_readers(root)[1]
                except (ValueError, OSError):
                    not_known.append(x)
                    continue
            hits = [r['key'] for r in sealed if self._names_key(arg1, r['key'])]
            if len(hits) > 1:
                return _err('%s names %d readers of %s (%s): name one by alias,UID' % (arg1, len(hits), x['alias'], ', '.join(hits)))
            state = pr.rekey_state(root)
            if hits or state:
                todo.append((x, hits[0] if hits else '', state))
        name = lambda x: '%s,%s' % (x['alias'], x['uid'])
        if con:
            for x in not_known:
                print('cMeta warning: %s (%s) stays locked here, or its key file cannot be read: it is not known whether %s reads it'
                      % (x['alias'], x['root'], _words(arg1)))
            print('cMeta info: %d protected repository(ies) of this cMeta home %s%s' % (len(todo), 'are sealed for %s' % _words(arg1), ':' if todo else ''))
            for x, hit, state in todo:
                print('cMeta info:   %s (%s)%s' % (x['alias'], x['root'],
                                                   ' - a new key that an earlier command began for it is not finished' if state else ''))
        if todo and not yes and control.get('quiet'):
            return dict(_err('nothing is done: -q asks nothing, and a new repository key is taken on a word - --yes takes one for '
                             'each of these %d repositories' % len(todo)), repositories = [])
        out, failed = [], 0
        for x, hit, state in todo:
            one = {'repository': x['root'], 'name': name(x)}
            out.append(one)
            if not yes:
                r = self.cm.utils.common.ask('A new repository key for %s, sealed for its readers without %s%s [y/N]? '
                                             % (x['alias'], hit or arg1, ' and with %s' % instead if instead else ''),
                                             how = '--yes for a new key for every one of them')
                if r['return'] > 0:
                    return dict(r, repositories = out[:-1])
                if r['answer'].strip().lower() not in ('y', 'yes'):
                    one['rekey'] = 'not wanted'
                    continue
            if state:
                r = self.rekey_(ctx, name(x), **words)   # (what was begun is ended first, for the readers it was begun for)
                if r['return'] == 0:
                    sealed = [d['key'] for d in pr.key_file_readers(x['root'])[1]]
                    hit = next((k for k in sealed if self._names_key(arg1, k)), '')
            if not state or (r['return'] == 0 and hit):
                r = self.rekey_(ctx, name(x), remove = hit, add = instead, **words)
            one['rekey'] = r.get('rekey') or 'refused'
            if r['return'] > 0:
                failed += 1
                one['error'] = r.get('error')
                if con:
                    print('cMeta warning: %s: %s' % (x['alias'], r.get('error')))
        done = [o for o in out if o['rekey'] in ('done', 'cleared')]
        if con and todo:
            print('cMeta info: %d of %d have a new repository key now%s' % (len(done), len(todo), '' if len(done) == len(todo) else
                  ' - the same command again names what is left'))
        answer = {'return': 0, 'repositories': out, 'done': len(done), 'not_known': [name(x) for x in not_known]}
        if failed:
            answer.update(_err('%d of %d repositories got no new key: %s' % (failed, len(todo), '; '.join(
                '%s - %s' % (o['name'], o['error']) for o in out if o.get('error')))))
        return answer

    def _rekey_undone(self, root, row, named, con):
        """`rekey --undo`: a new key that is prepared and not in force taken back, and what a run that was cut left of it
        - in the folder and in what this machine keeps."""
        from cmeta import protected as pr
        if named:
            return _err('--undo takes a new key back, and is said without --for, --add and --remove')
        row, e = self._asked(root, '--undo', row = row)
        if e:
            return e
        try:
            with pr.turn(root):
                state = pr.rekey_state(root)
                gone = pr.rekey_undo(root) if state else True
                left = pr.rekey_swept(root)
                # (inside the turn: the note of a run that is at work now is not taken away)
                if (pr.machine_memory(self.cm, root) or {}).get(pr.NEW_KEY + row['uid']):
                    pr.keep_new_key(self.cm, row['uid'], '')
        except (pr.Refused, Refused, OSError) as x:
            return _err('%s' % x)
        if con and not state:
            print('cMeta info: no new key is prepared for %s: nothing to take back' % row['alias'])
        elif con:
            print('cMeta info: the new key that was prepared for %s is taken back: the key of before is in force, as it '
                  'was all the time, and every file is as it was%s'
                  % (row['alias'], '' if gone and not left else ' (what could not be removed of the folder of that work '
                     'lies at the top of the repository\'s folder under a name that begins with %s. - no part of the '
                     'repository: remove it)' % pr.REKEY_FOLDER))
        return {'return': 0, 'repository': root, 'undone': bool(state), 'left_behind': left}

    def _key_of_before(self, root, row, new, words):
        """The key of before, from the copy of its key file that the work of a new key keeps till its end - None where it
        does not open for the reader who is here, or is not the key that the plan of the work names (the plan is sealed
        with the new key: a copy that somebody put there gives no key)."""
        from cmeta import protected as pr
        plan = pr.rekey_plan(root, row, new)
        copy = os.path.join(root, pr.REKEY_FOLDER, pr.REKEY_BEFORE + pr.SUFFIX)
        if plan is None or not os.path.isfile(copy):
            return None
        old, _, e = self._repository_key(root, row = row, pin = False, key_file = copy, **words)
        return old if not e and old and pr.pin_of(old) == plan.get('from') else None

    def _rekey_less_strict(self, root, row, key, memory, arg1):
        """The refusal of a new key where the folder is less than what this machine - or the folder's own sealed list -
        knows of the repository, or None: a sealed-only repository whose word was taken out of _cmr.yaml (whoever
        writes the folder writes that file) would be sealed again WITHOUT its list - every sealed file that opens
        taken for its own, an older one that somebody put back too -, and the list would open for nobody after it."""
        from cmeta import protected as pr
        pin, at, was_uid = pr.pin_of(key), pr.known_at(memory, root), pr.known_uid(memory, root)
        if at and (at != pin or (bool(was_uid) and was_uid != row['uid'])):
            return _err('this machine remembers ANOTHER sealed-only repository in this folder than the one that is there now: no '
                        'new key is taken. First: cx protection protect %s (it says what it needs)' % arg1)
        if pr.strict(row):
            return None
        listed, why = pr.list_look(row, key) if os.path.lexists(os.path.join(root, pr.LIST_FILE)) else (None, 'gone')
        if why == 'unread':
            return _err(pr.LIST_UNREAD % os.path.join(root, pr.LIST_FILE))
        if at or pr.known_key(memory, pin) or listed is not None:
            return _err('%s that this repository is sealed-only, and its _cmr.yaml does not say so (the word was taken out?): no new '
                        'key is taken - it would be sealed again without its sealed list. First: cx protection protect %s (it puts '
                        'the word back, or says what it needs)'
                        % ('its sealed list, which opens with its key, says' if listed is not None else 'this machine remembers', arg1))
        return None

    def take_key_(self, ctx, arg1 = None, pin = None, unattended = False, identity = None, passphrase_file = None,
                  passphrase_env = None, repeat = None):
        """THIS MACHINE takes the NEW key of a protected repository that a holder took on ANOTHER machine (cx protection
        rekey). A machine keeps the fingerprint (the pin) of the key that it met when it first opened a repository; a
        key file of another key keeps the repository locked here - a new key of its holder, or a key file that
        somebody who writes the folder put there: the folder alone does not say which. The holder's word does: --pin,
        the whole fingerprint of the new key, as the machine that took it says it - at the end of cx protection rekey,
        and in cx protection status <repository> --open there. Both write the line to run here.

        Take the line from that machine, or from its holder - never from this machine, nor from a file that travels
        with the repository. The whole fingerprint is asked, 64 characters: a key whose fingerprint begins with
        the same few letters can be made.

        Where the key that lies in the folder has that fingerprint, its pin takes the place of the one of before, and
        what this machine remembers of the folder as a sealed-only repository names the new key: the repository
        opens here again, and its next protect asks nothing. Where it has another one nothing is changed - the folder's
        files did not all arrive yet, or somebody else's key lies there. Nothing in the folder is written.

        From a shell, or by a call without a scope and with no keys handed to it. A server that runs is unlocked
        again, as after any new key.

        Args:
            arg1 (str): The repository.
            pin (str): The whole fingerprint of the new repository key (64 characters, 0-9 and a-f).
            unattended (bool): Open the repository key with a key of this machine that needs no passphrase.
            identity (str): Who I am, to open the repository key (else as protection.key says it).
            passphrase_file (str): A file whose first line is the passphrase of my key.
            passphrase_env (str): The environment variable that holds it.
            repeat (int): How many times a passphrase typed at the console is asked when it does not open (3).
        """
        from cmeta import protected as pr
        con = _control(ctx).get('con', False)
        root, e = self._repository(arg1)
        if e:
            return e
        repos = self.cm.repos
        why = repos.managing_refused() if hasattr(repos, 'managing_refused') else None
        if why:
            return _err(why)
        if getattr(repos, 'given', None) or pr.keys_handed():
            return _err('the new key of a repository is taken from a shell, or by a call without a scope and with no keys handed to it')
        where = ('the machine that took the new key says it: cx protection status %s --open there, or the last lines of its cx '
                 'protection rekey' % arg1)
        said = str(pin if pin is not None and pin is not True else '').strip().lower()
        if not said:
            return _err('--pin=<the whole fingerprint of the new key> is missing: nothing is changed. %s' % (where[:1].upper() + where[1:]))
        if not A_PIN.match(said):
            return _err('--pin is the WHOLE fingerprint of the new key, 64 characters 0-9 and a-f (this one has %d): nothing is '
                        'changed - a key whose fingerprint begins with the same few letters can be made. %s'
                        % (len(said), where[:1].upper() + where[1:]))
        if not os.path.isfile(os.path.join(root, pr.KEY_FILE)):
            return _err('%s is not protected (no %s): there is no key to take' % (arg1, pr.KEY_FILE))
        if not pr.sodium_ok():
            return self._no_libsodium(con)
        memory = pr.machine_memory(self.cm, root)
        if memory is None:
            return _err('what this machine remembers of protected repositories (the config artifact %s of this home) is '
                        'there and cannot be read: nothing is changed. Mend that artifact ("cx config find %s" says where it '
                        'is), then again%s' % (pr.PINS, pr.PINS, pr.memory_fault(self.cm, root)))

        # the key that lies in the folder, asked of nothing that this machine keeps: that is the question here
        key, row, e = self._repository_key(root, unattended, identity, passphrase_file, passphrase_env, repeat, pin = False)
        if e:
            return e
        try:
            uid, new = row['uid'], pr.pin_of(key)
            before = str(memory.get(uid) or '')
            if new != said:
                return _err('the key that lies in the folder of %s is not the one that --pin names (its fingerprint begins with '
                            '%s, --pin with %s): nothing is changed. Did every file of the repository arrive from the other '
                            'machine (a pull, a sync)? If so, somebody else put a key file there: ask its holder'
                            % (arg1, new[:12], said[:12]))

            # what this machine - or the repository's own sealed list - knows as sealed-only is taken as sealed-only alone
            at, at_uid = pr.known_at(memory, root), pr.known_uid(memory, root)
            if at and (at not in (before, new) or at_uid != uid):
                return _err('this machine remembers ANOTHER sealed-only repository in this folder than the one that is there now: '
                            'nothing is changed. First: cx protection protect %s (it says what it needs)' % arg1)
            listed, why = pr.list_look(row, key) if os.path.lexists(os.path.join(root, pr.LIST_FILE)) else (None, 'gone')
            if why == 'unread':
                return _err(pr.LIST_UNREAD % os.path.join(root, pr.LIST_FILE))
            strict = pr.strict(row)
            kept = [x.get('kept') or {} for x in pr.rows() if x['cmp'] == pr._norm(root) + os.sep]
            if not strict and (at or listed is not None or any(k.get('sealed_only') for k in kept)):
                return _err('%s is known as sealed-only, and its _cmr.yaml does not say so (the word was taken out?): nothing is '
                            'changed. Look at it on the machine that took the new key: cx protection status %s --open' % (arg1, arg1))
            if strict and listed is None:
                return _err('the sealed list of %s (%s) is not there or does not open with the new key: nothing is changed. Did every '
                            'file of the repository arrive from the other machine (a pull, a sync)?' % (arg1, pr.LIST_FILE))

            # (what the machine remembers of the folder first: cut between the two, this command is run again and ends
            # it - a pin of the new key beside a memory of the one of before would be asked about by every protect)
            if at and not pr.keep_known(self.cm, memory, root, new, uid) or not pr.take_new_pin(self.cm, uid, key, before):
                return _err('what this machine keeps of protected repositories (the config artifact %s of this home) could not be '
                            'written at this moment: the new key is not taken (again in a moment)' % pr.PINS)
            pr.remember_opened(self.cm, row, key)
        finally:
            key = None
        took = before != new
        if con:
            print('cMeta info: %s' % (
                'this machine keeps the new key of %s from now on%s: the repository opens here again. A server that runs here is '
                'unlocked again' % (row['alias'], '' if before else ' (it kept none before)')
                if took else 'this machine keeps that key of %s already: nothing is changed' % row['alias']))
        return {'return': 0, 'repository': root, 'taken': took, 'pin': new}

    def unprotect_(self, ctx, arg1 = None, unattended = False, identity = None, passphrase_file = None, passphrase_env = None,
                   repeat = None):
        """Every sealed file of a protected repository written back in clear, and the block `protected:` taken out of
        _cmr.yaml. _cmr.protected.fpk stays (sealed): "cx protection protect <repository>" protects it again with the
        same key, for the same readers. The sealed list of a sealed-only repository stays too, and says now that a
        holder wrote the repository back in clear: it names no file while the repository is not protected, and a
        repository that has one is sealed-only again when it is protected again (what is there then is sealed and
        listed, as at its first sealing). This machine keeps a note of that very list beside the keys' pins, under
        this folder as this home plugged it: the first protect of this folder HERE after it, the same day, when it
        finds that list, takes what the folder holds; on another machine, later, with another list, or after a protect
        here that was refused, it asks for --take_clear. Before anything is written back, this machine also writes
        down for good that the repository of this key, in this folder, is sealed-only - when its sealed list opened
        with the key (without one, nothing of a sealed-only repository is written back): its protect ends sealed-only,
        whatever the folder says by then.

        Nothing is written back, and protect is to be asked first: when this machine remembers ANOTHER repository in
        the folder (another key, or another UID in _cmr.yaml); when it remembers this one as sealed-only and _cmr.yaml
        does not say so any more (the word or the block was taken out) - unless its sealed list says that it was
        written back already; and, on any machine, when a sealed list that says "written back" stands beside sealed
        files in a repository that _cmr.yaml does not call sealed-only (a list that names nothing vouches for none of
        them - a check of what the folder holds: where this machine remembers nothing of the repository and that list
        is taken away too, nothing is left to check).

        Nothing is written back either, and no key is opened, in a folder whose _cmr.yaml names another UID than this
        cMeta home registered the folder with (protect says more): a copy of another repository put into a folder is
        not written back in clear there.

        Args:
            arg1 (str): The repository.
            unattended (bool): Open the repository key with a key of this machine that needs no passphrase.
        """
        from cmeta import protected as pr
        con = _control(ctx).get('con', False)
        if not pr.sodium_ok():
            return self._no_libsodium(con)
        root, e = self._repository(arg1)
        if e:
            return e
        if pr.rekey_said(root):
            return _err(pr.rekey_said(root))            # (a new repository key is being taken: nothing is written back meanwhile)
        key, row, e = self._repository_key(root, unattended, identity, passphrase_file, passphrase_env, repeat)
        if e:
            return e
        noted_as = pr.note_name(root)                   # (`row`: the one that was asked about, and pinned under)
        memory = pr.machine_memory(self.cm, root)
        if memory is None:
            key = None
            return _err('what this machine remembers of protected repositories (the config artifact %s of this home) is '
                        'there and cannot be read: nothing is written back - the protect that follows could not know what '
                        'this repository is. Mend that artifact ("cx config find %s" says where it is), then again%s'
                        % (pr.PINS, pr.PINS, pr.memory_fault(self.cm, root)))
        pin, uid = pr.pin_of(key), (row or {}).get('uid') or ''
        at, was_uid = pr.known_at(memory, root), pr.known_uid(memory, root)
        note = pr.machine_note(self.cm, noted_as)
        listed, list_why = pr.list_look(row, key) if row is not None and os.path.isfile(os.path.join(root, pr.LIST_FILE)) else (None, 'gone')
        if list_why == 'unread':
            key = None
            return _err(pr.LIST_UNREAD % os.path.join(root, pr.LIST_FILE))
        # (the hand's way out; the command is not the sentence's last word - protect says why)
        # (where the remembered KEY alone refuses there is no line of the folder to empty, and no command is said)
        lines = ([pr.KNOWN_AT + noted_as] if at else []) + ([pr.NOTE + noted_as] if note else [])
        hand = ('When the folder was given to ANOTHER repository, one that is not to be sealed-only, first empty what '
                'this machine remembers of this folder: cx config set %s %s (then again)'
                % (pr._pins_ref(self.cm), ' '.join('"--meta.%s="' % n for n in lines))) if lines else ''
        if at and (at != pin or (bool(was_uid) and uid != was_uid)):
            # ANOTHER repository than the remembered one in this folder - by its key, or by the UID that _cmr.yaml
            # says: asked about first, and protect is where the holder says it
            key = None
            return _err('this machine remembers ANOTHER sealed-only repository in this folder (it sealed it, or wrote it '
                        'back in clear) than the one that is there now - %s: nothing is written back. Say first what the '
                        'folder holds: cx protection protect %s (it asks, and takes --take_clear when what is there '
                        'belongs here); then unprotect. %s'
                        % ('its key file opens another key' if at != pin else 'the line "artifact:" of _cmr.yaml names another UID',
                           arg1, hand))
        if not pr.strict(row) and (pr.known_key(memory, pin) or at or note):
            # ... and _cmr.yaml does not say so. A repository that a holder wrote back already (its sealed list says
            # so) has nothing sealed-only left to write back; in every other case the word, or the whole block, was
            # taken out - and what the sealed list vouches for would not be asked for
            if not (listed and listed.get('open')):
                key = None
                return _err('this machine remembers that the repository in this folder is sealed-only, and _cmr.yaml '
                            'does not say so (the word or the block was taken out, or another repository is in the '
                            'folder): nothing is written back. First: cx protection protect %s (it puts the word back, '
                            'or says what it needs)%s' % (arg1, ('. ' + hand) if hand else ''))
        if not pr.strict(row) and listed and listed.get('open'):
            # A list that says "written back in clear" names nothing: it vouches for no sealed file. Sealed files
            # beside it were put there from before, or left by a protect that did not finish - they are not written
            # back on the word of a block that whoever writes the folder writes.
            left = self._counts(pr.status(root, key)).get('sealed') or 0
            if left:
                key = None
                return _err('the sealed list of this repository says that it was written back in clear already '
                            '(unprotect), and %d sealed file(s) are in the folder: a list that names nothing vouches for '
                            'none of them - put there from before, or left by a protect that did not finish. Nothing is '
                            'written back. Look at what the folder holds (cx protection status %s --open); then cx '
                            'protection protect %s says what it needs' % (left, arg1, arg1))
        # What this machine remembers for good is written down BEFORE anything is written back in clear - on what the
        # key vouched for: the sealed list of a sealed-only repository, which opened with it (without one nothing is
        # written back: below). The protect that follows knows that the repository is sealed-only, whatever the
        # folder says by then.
        if pr.strict(row) and listed is not None and not pr.keep_known(self.cm, memory, root, pin, uid):
            key = None
            return _err('this machine could not write down that this repository is sealed-only (the config artifact %s of '
                        'this home): nothing is written back - the protect that follows could not know it' % pr.PINS)
        try:
            n = pr.unseal_repository(root, key, asked = (row['uid'], pr.strict(row)))
        except pr.Refused as ex:
            return _err(str(ex))
        except pr.Stopped as ex:
            # (the writing back stopped at a file: a sealed file is removed only after its clear file is written
            # whole, and _cmr.yaml is changed after all of them. What happened and what is known, and no more.)
            return _err('the command stopped%s (%s), after it wrote %d file(s) '
                        'back in clear%s. A sealed file is removed only after its clear file is written, and _cmr.yaml '
                        'is changed only after all of them: this command did not change it.%s cx protection status %s '
                        '--open counts what is in clear and what is still sealed'
                        % (' at a file that could not be read or written' if isinstance(ex.cause, OSError) else '', ex, ex.done,
                           ' (and removed the sealed file of %d more, which it found written back already)' % ex.found if ex.found else '',
                           ' Every file is written back; the sealed list of the repository could not be written to say '
                           'so.' if ex.listed is False else
                           ' The sealed list of this sealed-only repository still names what was written back as '
                           'sealed.' if (ex.done or ex.found) and pr.strict(row) else '', arg1))
        except OSError as ex:
            # (before a file was written back: the writer's turn, which another writer kept for longer than the
            # engine waits - said in the turn's own words; or the look that the writing back takes first)
            if isinstance(ex, TimeoutError):
                return _err('%s (nothing is written back)' % ex)
            return _err('a file of the repository could not be read at this moment (%s: %s): nothing is written back'
                        % (type(ex).__name__, ex))
        finally:
            key = None
        e = self._block(root, None, False, before = 'Every sealed file is written back in clear by now (%d file(s))' % n)
        if e['return'] > 0:
            return e
        if not pr.forget_protected(self.cm, root) and con:
            print('cMeta warning: the list of the repositories of this cMeta home could not be written at this moment: it '
                  'still keeps this folder as a protected repository, and the folder stays locked here until "cx '
                  'protection forget %s" (from a shell) or the next protect' % arg1)
        # the list says "written back in clear" now. A copy of it can be put back later by somebody who holds no key:
        # this machine keeps a note of this very list on its own side - under the repository's folder as this home
        # plugged it, which no file of the folder says -, and its next protect counts on the note
        # (a sealed-only repository alone has a list of its own: a file of that name in another one is not noted)
        mark = pr.list_mark(root) if pr.strict(row) else ''
        if pr.strict(row) and not mark and con:
            print('cMeta warning: the sealed list that this command wrote could not be read at this moment, and this '
                  'machine keeps no note of the unprotect: the protect that follows will ask for --take_clear')
        if mark and not pr.keep_machine_note(self.cm, noted_as, mark) and con:
            print('cMeta warning: this machine could not keep its note of the unprotect (the config artifact %s of this '
                  'home): the protect that follows will ask for --take_clear' % pr.PINS)
        e = self._reindex(root, con)
        if e:
            return e
        if con:
            print('cMeta info: %d file(s) written back in clear; _cmr.yaml says the repository is not protected' % n)
        return {'return': 0, 'repository': root, 'unsealed': n}

    ########################################################################################################
    def forget_(self, ctx, arg1 = None, list_number = False):
        """This machine forgets that the folder of a repository held a protected one: the word that the list of the
        repositories of this cMeta home keeps of it (written when this machine opened the repository) is taken away,
        and the folder is what its files say from now on - a protected repository while it holds its key file and
        its block, a plain one otherwise. For a folder that was made plain on purpose (written back in clear on
        another machine), or given to another repository. Nothing in the folder is touched. From a shell alone: a
        call that was given a scope, or handed keys - a server's - is refused.

        With --list_number the machine does ONE thing instead, and touches nothing else that it keeps of the folder:
        it takes the sealed list that lies in the folder now, although it saw a higher number of that list. For an
        OLDER state of a sealed-only repository that was put back on purpose - a restore from a backup -, which
        reads as locked on a machine that saw a newer one. That ONE list counts from then on (its fingerprint is
        kept beside the number); every other older list stays refused, the state that was left too; and what is
        written next goes on above the highest number that the machine saw - other machines follow by themselves.
        Let that next write be a command of this shell: a program that is handed its keys (a server) keeps no number
        of its own and writes on from the list that was taken - its list is an older one for this machine again, and
        this command is asked once more. The number is the one of the repository that this machine keeps for the
        folder - where it keeps none, the one that this home registered the folder as; what the folder's own file
        names counts only where the folder's line of the home's list holds no registered name (the home's own
        repository, a line written by hand, a home of before the names were registered until its next index run).
        No key is asked. Look first (cx protection status <repository> --open): an older state that nobody put back
        on purpose is what the number is kept for. (A line of the number that is no number is emptied by the same
        command: the machine then takes the number of the list that it sees next.)

        Args:
            arg1 (str): The repository.
            list_number (bool): Take the sealed list that lies in the folder now, although this machine saw a higher
                number of it - and nothing else.
        """
        from cmeta import protected as pr
        if not hasattr(pr, 'forget_protected'):
            # (a server that was not restarted after the engine was upgraded runs this file on its older core)
            return _err('this process runs the engine of before this command - it was not started again after the engine was '
                        'upgraded: nothing is forgotten (start it again, or ask from a shell)')
        con = _control(ctx).get('con', False)
        repos = self.cm.repos
        why = repos.managing_refused() if hasattr(repos, 'managing_refused') else None
        if why:
            return _err(why)
        if getattr(repos, 'given', None) or pr.keys_handed():
            return _err('what this machine keeps of a folder is taken away from a shell, or by a call without a scope and '
                        'with no keys handed to it')
        root, e = self._repository(arg1)
        if e:
            return e
        pr.refresh()
        here = [x for x in pr.rows() if x['cmp'] == pr._norm(root) + os.sep]
        if list_number:
            # (the number is kept under the UID that this machine keeps for the folder - where it keeps none, the
            # one that this home REGISTERED the folder as. What the folder's own file names counts only where the
            # folder's line of the list holds no registered name: somebody who writes two folders could make one of
            # them name the repository of the other, and the owner's command for the one would take an older list
            # of the other)
            registered = pr.registered_as(root, pr.list_of(self.cm))
            if registered is None:
                return _err('the list of the repositories of this cMeta home cannot be read at this moment: nothing is '
                            'done (again in a moment)')
            if registered == pr.TWICE:
                return _err(pr.not_as_registered((pr._row_at(root) or {}).get('uid') or '', registered,
                                                 pr.lines_naming(root, pr.list_of(self.cm))))
            uid = (((here[0].get('kept') or {}) if here else {}).get('uid')
                   or (registered if pr.UID.match(str(registered or '')) else (pr._row_at(root) or {}).get('uid')) or '')
            took = pr.forget_list_number(self.cm, uid, root)
            if took is None:
                return _err('what this machine keeps of the sealed list of this repository (the config artifact %s of this '
                            'home) could not be read or written at this moment: nothing is done (again in a moment)' % pr.PINS)
            if con:
                print('cMeta info: %s' % {
                    'taken': 'this machine takes the sealed list that lies in the folder of this repository now - that ONE '
                             'list, although it saw a higher number: it counts again, every other older list stays '
                             'refused, and what is written next goes on above the highest number that the machine saw '
                             '(let the next write be a command of this shell: a program that is handed its keys - a '
                             'server - keeps no number, and its write would be an older list for this machine again)',
                    'emptied': 'the line that kept the number of the sealed list of this repository was no number, and is '
                               'emptied: this machine takes the number of the list that it sees next'}.get(
                    took, 'this machine keeps no number of the sealed list of this repository, or no sealed list lies in '
                          'its folder: nothing is done'))
            return {'return': 0, 'repository': root, 'list_number_forgotten': bool(took), 'list_number': took}
        was = bool(here and (here[0].get('kept') or here[0].get('gone')))
        if not pr.forget_protected(self.cm, root):
            return _err('the list of the repositories of this cMeta home could not be written at this moment: nothing is '
                        'forgotten (again in a moment)')
        row = pr._row_at(root)
        now = bool(row and pr._says_protected(row)) and os.path.isfile(os.path.join(root, pr.KEY_FILE))
        if con:
            print('cMeta info: %s. The folder is what its files say now: %s'
                  % ('this machine no longer keeps that the folder holds a protected repository' if was else
                     'this machine kept nothing of a protected repository in this folder',
                     'a protected repository (its key file and its block are there) - the next command that opens its key '
                     'keeps it again' if now else 'a plain repository - what a command writes into it is written in clear'))
        return {'return': 0, 'repository': root, 'forgotten': was, 'protected': now}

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
