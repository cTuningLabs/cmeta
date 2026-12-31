"""
Protected repositories and dated records (ck), for every artifact - one reader for both.

A PROTECTED repository keeps its files sealed at rest: `<file>.fpk`, the header form of the category protection (PF2),
sealed with the repository's own key and bound to the file's place in the repository (a sealed file moved to another
place does not open). What stays readable: `_cmr.yaml`, every `_cmeta.yaml` / `_cmeta.json` (names, UIDs, tags - the
index), the folder names (the dates of `ck/<day>` included) and the category definitions (`category/`: code is never
read from a sealed file). The repository's key itself is in `_cmr.protected.fpk`: a file sealed FOR keys (CMLOCK1) -
the teams, persons and machines that may open the repository; `_cmr.yaml` says so in its block `protected:`.

THE KEYS OF A CALL: a program (a site server) hands the repository keys that are open for a person with the call -
the control word `protection_keys` = {repository UID: its key} of the request; CMeta.access takes it out of the
request before anything else sees it (no log, no ctx, no --repro, no error text holds it). The keys hold for that
call and every call it makes, in the thread that made it; a nested call may only drop keys. A thread a page starts
gets them only when the page hands them over: carry(fn). A thread nobody handed them to opens nothing.

LOCKED = HIDDEN: a protected repository whose key the call does not hold is hidden by the engine itself (as if
`hide_repos` named it): not found, listed, searched or read - whatever the page does.

THE READER: isfile, exists, listdir, scandir, walk, glob, open, read_bytes, read_text, load, getmtime, getsize and
stat behave as os / builtins do; inside a protected repository whose key the call holds they also see the sealed
files under their plain names and open them in memory. Nothing opened is ever written to a disk. A page's code uses
them as drop-in names:

    from cmeta import protected as pr
    open = pr.open                                        # this module only - builtins.open is not changed

A plain file in a protected repository is read as it is (an import writes plain files; `cx protection protect`
seals them later, `status` counts them). A write next to a sealed file is refused (no clear copy beside it).

SEALED ONLY (`protected: {sealed_only: yes}` - a repository that is the ground truth of something, such as people's
status and clearance, where who may WRITE matters more than who may read): no clear file of an artifact is read; a
sealed file counts when the repository's sealed list (`_cmr.sealed.fpk`, sealed with the repository key, so that only
a holder of the key writes it) names its place with the hash of its sealed bytes - one put back from before, or not
named, is refused; an artifact counts when the list names its UID with the hash of its _cmeta. A write through this
reader (or the engine's own writes) with the key seals in memory and names the file in the list; without the key it is
refused. In EVERY protected repository a sealed file wins over a clear one beside it, and a write beside a sealed file
seals (with the key) or is refused (without). `unprotect` (a holder writes the repository back in clear, for a program
that writes plain files) says so in the sealed list, and the machine that did it keeps a note of that very list on its
own side, beside the keys' pins, under the repository's FOLDER as that cMeta home plugged it (no file of the folder
says where the note is - not the UID that `_cmr.yaml` says, not the key file -, and two folders that open one key have
a note each). The first `protect` of that folder on that machine after it, when it finds that very list, within a day,
takes what is there then as the repository's own. The note counts for that one `protect`, whatever it finds in the
folder and however it ends - a refusal that comes before any key is opened included -, and it is taken away when a
`protect` there has finished. (`unprotect` writes nothing of a sealed-only repository back without a sealed list that
opens, whatever else its folder holds.) A list that says so WITHOUT a note that counts - written on another machine,
or a copy of an older one put back by somebody who holds no key (to copy a file needs none), or after a `protect`
there that was refused or did not finish - is taken on the holder's own word alone (`take_clear`, after a look at
`status`); so is a folder whose list is gone, or does not open, or whose key file is gone (a new key then: `--for`),
on a machine that remembers the repository (next paragraph). A block taken out of `_cmr.yaml` by hand beside a list
that opens is put back by the next `protect`, which stays strict; so is the word `sealed_only` alone.

WHAT A MACHINE REMEMBERS FOR GOOD of a sealed-only repository that it sealed, or wrote back in clear: that the
repository of that KEY is sealed-only, and that its FOLDER (as the cMeta home plugged it) holds one, with the pin of
its key and its UID - two lines beside the keys' pins, in the machine's own home. They are written on what a key
vouched for, or on the holder's own word, alone: a sealed list that opened with the repository's key, `sealed_only`
said on the command line, a sealing that has ended sealed-only - never on the word of `_cmr.yaml` alone (whoever
writes the folder writes that: a command that has that word alone to go by, and is refused, leaves nothing). A
`protect` on that machine never ends less strict than that: for that key, wherever its files are, and in that folder,
whatever key is there, it ends sealed-only or does nothing and says what it needs - whatever `_cmr.yaml` and the list
say, or no longer say. (A note above that is still there says the same of its folder until a `protect` has finished
there; one that is gone, used up or kept under another folder costs a question - `take_clear` -, never the word.)
Another key than the remembered one in that folder, or another UID in its `_cmr.yaml`, is asked about the same way by
`protect` (another UID with no key file there: nothing is done until that line is put back; another UID than the one
that the HOME registered the folder with: nothing is done whatever the word - WHAT A FOLDER IS, below), and `unprotect` writes
nothing back there until `protect` was asked. The engine takes neither line away - it writes the folder's line anew
when the holder says that what the folder holds now belongs there -; a hand empties them: a folder given to another
repository, a repository that is to be sealed-only no more. What this does not reach: a machine that never sealed the
repository or wrote it back while it kept this memory, and holds no note of it, remembers nothing of it (a `protect`
there that was refused wrote nothing down); so does one whose memory was removed (it is kept beside the keys' pins,
and goes as they go: one that is gone is not told from one that never was - one that is there and cannot be read stops
`protect` and `unprotect`, and so does, in its own folder, a line of it that a hand damaged); a folder that its owner
moved, or plugged again at another path, is another folder (the key of its repository is remembered still; a key file
swapped there before any `protect` is not); and a READER asks none of this (next paragraph).

WHAT SAYS THAT A REPOSITORY IS PROTECTED, and sealed-only, is the block of its `_cmr.yaml` - a clear file - and the
key file beside it. Whoever writes the folder can take either away. On a machine that remembers nothing of the
folder the repository is then a plain one for every reader (its sealed files open for nobody, a clear file put there
is read); a reader for whom that matters there keeps the fact on its own side, as it keeps the key's pin, or looks
at `cx protection status`. A machine that OPENED the repository remembers it (next paragraph).

WHAT THE HOME KEEPS OF A FOLDER THAT THIS MACHINE OPENED: one word (KEPT) of the folder's own line in the home's list
of repositories - the UID of the protected repository, whether it is sealed-only, and when (keep_protected). It is
written when a key of this machine opened the repository there (remember_opened: its key file opened, named this
repository, and gave the key that the machine pinned) and when a holder's protect wrote the block - not on a word
of the folder's clear files alone (a key file that opens for this machine can be made by whoever writes the folder
and knows the machine's PUBLIC half: the page says what that gives them), and not for a key that a program hands
with its call -; it is taken away by unprotect,
by the reindex that gives the folder to another repository, and by `cx protection forget` (a shell's alone:
forget_protected). While it is kept the folder IS that repository for every call:
- a folder that no longer says so (_gone: its _cmr.yaml, its key file, the block, the UID of its line; sealed-only:
  the word, the sealed list) STAYS LOCKED - a row with 'gone': no call holds its key (_key), nothing of it is read
  (_view), a write into it is refused (_writer), an index run that names it leaves its records as they are
  (Repos.index), and the commands say why (gone_said);
- for a call that CANNOT OPEN the repository (cannot_open_at: it holds no key of it; the row is 'gone' or 'strange';
  sealed-only, and the sealed list does not open with the key) the records that the index holds of its folders STAND
  while a folder lies at their path (Repos._carries): an index run takes none away, indexes such a folder under no
  other UID and gives its UID to no other folder (Repos._index: stands, standing; a full rebuild carries them over:
  carried), and neither does the write of one record (Repos._stands_under, _held_where_it_stands,
  _remove_from_index) nor a category's own command; a record that stands keeps the clear part of the meta alone;
- a command line on a machine whose keys open by themselves makes an index run that it made before a key was open
  AGAIN with the keys (opens_now, index_with_what_opens_now; index_run_noted for a run that the engine makes by
  itself while the keys are opened), and says what that run left out.
What this does not reach: a machine that never opened the repository, or was told to forget the folder, or whose
home's list does not hold the line; a call that hands a key which is not the repository's, in a repository that is
not sealed-only (no sealed list tells that key from the repository's own: the call counts as one that opens it); the
folder of an artifact that was REMOVED (a place where nothing lies is empty for every call: its record leaves, and
a folder elsewhere may then carry its UID).

THE KEY OF A REPOSITORY IS PINNED by whoever opens it (a machine, a site): sealing FOR a public half needs no secret,
so a writer with no key could put in place a whole repository of a key of their own, sealed for the same readers. The
first key an opener opens is kept as a hash in the opener's own home or state - never in the repository - and another
key is refused and said.

WHAT A FOLDER IS, is the home's word: the UID that the cMeta home registered the folder with (its own list of
repositories, repos.json - the home's file, not the folder's; the engine keeps that name against a file that changed,
and `cx repo reindex <folder> --take_identity` lets it follow - from a shell: not for a call that was given a scope
or handed keys). The line `artifact:` of `_cmr.yaml` is a word of whoever writes the folder. Where it names ANOTHER
UID than the registered one - or the home's list names the folder more than once and not under ONE name (plugged
again under another way to write its path, or the folder of another line replaced by a link to this one: TWICE) -:
`protect`, `unprotect`, `readers` and `status --open` do nothing
in the folder (not_as_registered); `status` says it; and what the folder holds opens for nobody (_key: locked for
every call, under the UID that the index knows the folder by). The commands ask ONE look at the file, before a key
is made or opened: a file that cannot be read at that look refuses, as a list that cannot be read does, and what a
command keeps of a key is kept under the UID of that look - never under what the file says later. What seals a
repository and writes it back (seal_repository, unseal_repository) reads the file itself - once, before it seals
or writes anything back: it is handed what the command went by (the UID of that look, and whether the repository
is sealed-only) and stops where the file says otherwise by then (_as_asked). So a copy of
another repository put into a folder - whole, under that repository's UID or a made-up one - is not written back in
clear there by the holder's own `unprotect`, and is not read through that folder. What this does not reach: a folder
with no registered name (the home's own repository and the engine's; a line of the list that a hand wrote without
one; a home of before the rule until its next index run) is the repository that its file names; the list is the
home's - whoever writes the home's folder writes it (a repository that holds the home inside its own folder is
written by the same hands); a copy that keeps the folder's OWN line and brings another repository's key file, in a
folder whose key this machine has not pinned (a plain repository that was never protected here is one); a folder that
its holder unplugs and plugs again, or gives its new name (--take_identity), after such a copy came - the
registration then says what the file says.

SEVERAL WRITERS AT ONCE (a sealed-only repository: a sealed write changes a sealed file AND the list that names it).
ONE WRITER AT A TIME: a writer takes its turn (turn) - among the threads of a process, and between processes by the
engine's own lock of the list's file (its file `_cmr.sealed.fpk.lock` is in the repository's folder while a write
runs; no content: never sealed, never a file that waits) - and reads the list inside its turn, from the file: two
writers never write over each other's lines. A write of the engine waits for its turn with the lock of its own file
taken (utils.files: `<file>.lock`, beside the file): that file is the engine's lock too - no content (plan,
utils.files.is_lock_file). One that waited the engine's lock timeout in vain has done nothing, and says so. A whole repository sealed or written back holds ONE turn from its look at `_cmr.yaml` to its last write of
the list (_one_writer); a move holds the turn of both repositories. A write that comes behind a writing back writes
nothing: its list says "written back in clear", or the folder is no longer the sealed-only repository that the write
began in (_still). THE LIST FIRST (_put_listed): the list names the new bytes at the file's place and keeps what it
named there before (`was`); then the file is put in place; then the list is written without `was`. A reader takes
no turn and creates nothing: it meets the file of before or the new one, the list names both meanwhile
(_names_bytes), and before it refuses it looks again - at the file, and at the list (read from its file where this
process kept it less than YOUNG seconds after it was written: another list may lie under the same stamp and size).
Nothing is ever put back. A write that did not come whole is settled by what lies in place (_settled) - where that
can be READ: a file that is there and cannot be read at that moment settles nothing, and both versions stay named -:
at once where the file could not be put there; else - a writer that was KILLED between its two writes of the list - by the
next writer of the repository that has its turn, and until then the bytes of before stay named beside the new ones
for that one file (status: under_way). THE LIST VOUCHES FOR A META WITH THE BYTES THAT A HOLDER'S CALL WROTE
(write_meta; a sealing that writes a clear part) - never with what lies in the file a moment later; a file written
into an artifact's folder tells the list nothing of the artifact; a move carries the line that vouched for the
artifact where it was. A HOLDER'S DELETE TELLS THE LIST (delete_turn): the lines of the artifact leave the list with
its folder. A folder that goes without the engine tells it nothing - and an artifact that TAKES a folder (written
anew, moved or copied there, sealed there) takes what the list still held under it. A META IS TWO FILES, the clear part put first: where its write was cut between the two - the
new clear part lies beside the whole of before, or beside none - the settling gives the artifact its line of before
back (a new artifact: none): the clear part that lies there is vouched for by nothing, status says so, and a sealing
writes it again from the whole - what such a write left before there were turns. The holder's own word stays what it
was: a first sealing, and a sealing with take_clear, take the clear part of every meta that they did not write
themselves as it lies there then. NOT covered: a writer of an
engine of before this, or a program that writes the folder without the engine, takes no turn - beside it lines are
lost as before; the turn holds where the writers see ONE folder on one system (a sync carries no lock, a network
file system carries it or not); what a killed writer leaves beside a place (`<file>.fpk.tmp-<8 hex>`) waits there
as a clear file does, until it is removed; the files of a move that stops half-way are not named by the list
(status says them), as before.

DATED RECORDS (ck): `ck/<YYYYMMDD>[-tag|.source]/<file>.yaml` inside ANY artifact, sealed or not. entries() lists
them, records() reads them as of a date (the newest record of each name not later than it). THE DATE OF A RUN:
`as_at` of a request holds for that call and every call it makes (nested calls that name no date get it); as_at()
and today() answer it; a category whose `_cmeta` lists `api_versions: [{version: 1}, {version: 2, from: 20270301}]`
runs the version that was in force on that date. `known_at` of a request - how much of what was written counts - is
carried the same way (run_known()): a nested read that names none takes it.

THE CODE OF A CATEGORY IN DATED ENTRIES: a category whose `_cmeta` says `api_dated: yes` keeps its code as it keeps
dated records - `ck/<YYYYMMDD>[-tag]/api/v<N>.py`, with the helper modules of that code beside it. The version is
chosen as for every category; the date of the run (today without one) then says which FILE of it runs: the newest
entry not later than the date; before the first entry the folder `api`; where there is none, an error - later code is
never run in the place of what was not there (code_at; the engine's core asks it, utils.sys.load_module loads each
entry as a package of its own).

THE CODE OF A SEALED-ONLY REPOSITORY: a category definition is a clear file that no line of the sealed list names, so
such a repository defines no category that counts - until a holder of the key gives their word for its code as it lies
there (vouch_code, `cx protection vouch`): the list then names every file under `category/` with the hash of its
bytes, and a category counts, for a call that holds the key, as the list names it (code_reader, VouchedCode). It says
who may CHANGE the code; the code stays readable - or is SEALED with it (`vouch --sealed`): each Python file is then a
sealed file like any other, bound to its place, and what the call imports is made from the bytes opened in memory
(VouchedCode.read, utils.sys._read_code) - no clear and no compiled copy is written to a disk.

Standard library only (libsodium as the category protection reaches it).

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import base64
import builtins
import datetime
import calendar
import contextlib
import errno
import fnmatch
import functools
import glob as _glob
import hashlib
import hmac
import importlib.util
import io
import json
import os
import pathlib
import re
import stat as _stat
import sys
import threading
import time

SUFFIX = '.fpk'
KEY_FILE = '_cmr.protected.fpk'
LIST_FILE = '_cmr.sealed.fpk'                           # a sealed-only repository's list of its sealed files
LIST_PLACE = '_cmr.sealed'
LIST_FORMAT = 'cmeta-sealed-list-1'
LIST_LOCK = LIST_FILE + '.lock'                         # the engine's own lock of the list's file (utils.files: <path>.lock): there while one writer has its turn
HIDDEN_FILES = frozenset([KEY_FILE, LIST_FILE])
WORD = 'protection_keys'
NOT_ON_A_COMMAND_LINE = ('a key is not a word of a command line - it would stay in the history of the shell and show in the list of processes: '
                         '"%s" is the word with which a program hands keys with its call. On a command line a protected repository is read with a '
                         'key of this machine that needs no passphrase (%s=yes)' % (WORD, 'CMETA_PROTECTION_AUTO'))
DATE_WORD = 'as_at'
KNOWN_WORD = 'known_at'
AUTO_ENV = 'CMETA_PROTECTION_AUTO'
NEVER_SEALED = frozenset(['_cmeta.yaml', '_cmeta.json', '_cmr.yaml', '.gitignore', '.gitattributes'])
GIT_ATTRIBUTES, GIT_LINE = '.gitattributes', '*%s binary' % SUFFIX     # (what tells git that a sealed file is bytes)
META_NAMES = ('_cmeta.yaml', '_cmeta.json')
META_SEALED = '_cmeta.sealed'                          # the whole meta of an artifact, sealed beside its clear part
CLEAR_META = ('artifact', 'category', 'tags', 'creation_timestamp', 'last_update_timestamp')   # what stays in clear (tags too: the index finds by them without a key)
CODE_FOLDERS = frozenset(['category'])                  # category definitions: code and schema, never sealed
GENERATED = re.compile(r'^[A-Za-z0-9_-]{43}$')
KEY_LINE = re.compile(r'^([A-Za-z0-9_-]{43}) ([0-9a-f]{16})\Z')        # the first line of what a repository's key file seals: the key, one space, the UID of the repository whose key it is
READER_KIND = re.compile(r'^[a-z][a-z0-9._-]{0,31}\Z')                  # the kind of a reader's key (person, team)
UID = re.compile(r'^[0-9a-f]{16}\Z')                    # a repository's UID as cMeta makes one: what a pin is kept under (16 hex digits and nothing after them - no line feed either)
CACHE_LIMIT = 256 * 1000 * 1000                         # bytes of opened content kept in a process (memory only)
REFRESH = 2.0                                           # seconds a look at the registered repositories is kept
LOOKS = 3                                               # how often a reader looks at a sealed file and at the list before a refusal counts
YOUNG = 2.0                                             # seconds: a list that was kept this soon after its file was written is read again before it refuses

_tls = threading.local()


class Refused(ValueError):
    pass


###########################################################################################################
# the sealing code of the engine (category protection), loaded once by its path

class Stopped(OSError):
    """A sealing, or a writing back, that stopped on its way. `cause`: what stopped it - an OSError where it stopped
    at a file that went away or could not be read or written. `done`: the files that the call sealed - the sealed
    files that it put in place; a clear part of a meta that it wrote again is not one - or wrote back, each counted
    once its sealed (or clear) file is in place. `found`, for a writing back: the files that it found written back
    already, byte for byte, and whose sealed file it removed. `listed`, for a sealed-only repository: True - what
    the call sealed is named in the repository's sealed list (or, after a writing back, the list says "written
    back"); False - the list could not be written; None - no list is kept at such a stop (a list that is made from
    the whole folder, at the end: a first sealing, or one that makes it anew), or the repository is not sealed-only.
    `at`: the file that the call was at when it stopped (its place in the repository). The text of a stop says it,
    in quotes - unless the cause names its file itself: a file error that carries a file's name, a refusal of this
    module."""

    def __init__(self, cause, done, listed = None, found = 0, at = None):
        # (a file error that carries a file's name says it itself, in quotes, and so do the refusals of this module
        # that a stop can carry - each is made at a file; anything else is said with the file that the call was at,
        # in quotes too: a file's name is the word of whoever writes the folder, and must not read as words of the
        # sentence that carries it)
        itself = isinstance(cause, Refused) or (isinstance(cause, OSError) and cause.filename is not None)
        super().__init__('%s: %s%s' % (type(cause).__name__, cause, '; the file it was at: %r' % at if at and not itself else ''))
        self.cause, self.done, self.listed, self.found, self.at = cause, done, listed, found, at


def _drop(path):
    """A temporary file of this process taken away, when it is there (nothing is said when it is not)."""
    try:
        if path:
            os.remove(path)
    except OSError:
        pass


def _put(tmp, path):
    """A file put in the place of another by one replace. On Windows the replace is refused for an instant while
    another program has the file open: tried again for a moment (an eighth of a second in all) before the refusal
    counts."""
    delay = 0.001
    while sys.platform == 'win32' and delay < 0.1:
        try:
            return os.replace(tmp, path)
        except PermissionError:
            time.sleep(delay)
            delay *= 2
    return os.replace(tmp, path)


def _same_bytes(path, data):
    """Whether a plain file - no link, no folder - holds exactly these bytes. False where it cannot be read."""
    try:
        return (os.path.isfile(path) and not os.path.islink(path) and os.path.getsize(path) == len(data)
                and _read(path) == data)
    except OSError:
        return False


_P = None
_P_lock = threading.Lock()


def P():
    """The module of the category protection (its api/v1.py), loaded once per process."""
    global _P
    if _P is None:
        with _P_lock:
            if _P is None:
                base = os.environ.get('CMETA_INTERNAL_REPO_PATH') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'internal-repo')
                path = os.path.join(base, 'category', 'protection', 'api', 'v1.py')
                spec = importlib.util.spec_from_file_location('cmeta_protected_sealing', path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                _P = module
    return _P


_sodium = None


def sodium():
    global _sodium
    if _sodium is None:
        _sodium = P().provider()
    return _sodium


_no_sodium = []                                         # [why] once a process found no libsodium
_no_sodium_said = []


def sodium_ok():
    """Whether this Python reaches a libsodium (PyNaCl of cmeta[secure], or the system's own through ctypes). Asked
    once per process; plain repositories never ask."""
    if _sodium is not None:
        return True
    if _no_sodium:
        return False
    try:
        sodium()
        return True
    except (ImportError, OSError, AttributeError) as e:
        _no_sodium.append(str(e))
        return False


def say_no_sodium(how_many = None):
    """One line on stdout, once per process: protected repositories stay locked here, and the cure."""
    if _no_sodium_said:
        return
    _no_sodium_said.append(1)
    n = len(rows()) if how_many is None else how_many
    print('cMeta warning: %d protected repositor%s stay%s locked: this Python reaches no libsodium - pip install '
          '"cmeta[secure]", or the system\'s own libsodium (CMETA_LIBSODIUM names its file); cx protection check '
          'says what fits here' % (n, 'y' if n == 1 else 'ies', 's' if n == 1 else ''), flush = True)


def fingerprint(key):
    return hashlib.sha256(key.encode()).hexdigest()[:12]


###########################################################################################################
# the protected repositories of a cMeta home: what their _cmr.yaml says, looked at again every few seconds

def _norm(path):
    return os.path.normcase(os.path.abspath(path))


def subdir_word(word):
    """The folder that a word `subdir` names for the content of a repository - ONE reading for every reader of the
    word: the descriptor of a folder (_read_cmr) and its line of the home's list (_line_subdir), which decide whether
    a protected repository opens, and the index (Repos._get_full_path), which reads the content there. '' where
    there is no word, or an empty text; a text without the spaces around it; and a word that is NO text - a yes, a
    no, a number, a list, a dictionary, which a hand or a reader of the file left there - is the name that it is
    written as, never "no subfolder". (Two readings of one word are a way past the lock: with a yes in the
    descriptor, one reader said "no subfolder" and the protected repository opened, while the index looked for its
    content in a folder of that name, found nothing there and let every record of the repository go - and a folder
    elsewhere took their UIDs.)"""
    if word is None:
        return ''
    return (word if isinstance(word, str) else repr(word)).strip()


def _read_cmr(path):
    """(alias, uid, protected block, subdir) of a repository's _cmr.yaml - the block None where the file holds
    none, the subdir '' where it names no folder for the content (subdir_word: a word that is no text names the
    folder that it is written as) -, or None: a file that is not there, cannot be read, is no UTF-8 or holds no YAML
    dictionary names nothing."""
    f = os.path.join(path, '_cmr.yaml')
    try:
        with builtins.open(f, encoding = 'utf-8') as h:
            text = h.read()
    except (OSError, ValueError):                       # (ValueError: a byte that is no UTF-8)
        return None
    try:
        import yaml
        meta = yaml.safe_load(text) or {}
    except Exception:
        return None
    if not isinstance(meta, dict):
        return None
    art = str(meta.get('artifact') or meta.get('alias') or '')
    alias, _, uid = art.rpartition(',') if ',' in art else (art, '', str(meta.get('uid') or ''))
    block = meta.get('protected')
    subdir = meta.get('subdir')
    # (the two parts without the spaces around them, as the engine reads the line: `artifact: name, <UID>`; then the
    # folder that the file names for the content of the repository, `subdir`, '' where it names none)
    return alias.strip(), uid.strip().lower(), block if isinstance(block, dict) else None, subdir_word(subdir)


KEPT = 'protected'      # a word of a folder's line in the home's list of repositories (its `meta`): this machine opened a protected repository in the folder

# What a folder that the home's list keeps as a protected repository no longer says of itself (a row's 'gone'), as
# the words of a sentence: "... stays locked: <words>".
GONE = {'line': 'what the list of the repositories of this cMeta home keeps of the folder (the word "%s" of its line) is not as the engine writes it' % KEPT,
        'file': 'its _cmr.yaml is not there or cannot be read',
        'key': 'its key file (%s) is not in the folder any more' % KEY_FILE,
        'block': 'the block "protected:" is not in its _cmr.yaml any more',
        'uid': 'the line "artifact:" of its _cmr.yaml names another UID than the repository that this machine opened there',
        'word': 'the word "sealed_only" is not in the block "protected:" of its _cmr.yaml any more',
        'list': 'its sealed list (%s) is not in the folder' % LIST_FILE,
        'subdir': 'its _cmr.yaml names a subfolder for its content (the line "subdir:"), and a protected repository keeps its content in its own folder',
        'subdir_line': 'the list of the repositories of this cMeta home names a subfolder for its content (the word "subdir" of its line), and a protected repository keeps its content in its own folder'}


def _kept(entry):
    """What the home's list of repositories keeps, in the line of ONE folder, of a protected repository that this
    machine opened there (KEPT, written by keep_protected): {'uid', 'sealed_only'}. None when it keeps nothing of
    one - every folder of a home that has no protected repository; False when the word is there and is not as the
    engine writes it: what it said of the folder is not guessed, and the folder stays locked."""
    meta = entry.get('meta') if isinstance(entry, dict) else None
    if not isinstance(meta, dict) or KEPT not in meta:
        return None
    v = meta[KEPT]
    if not isinstance(v, dict) or not UID.match(str(v.get('uid') or '')) or not isinstance(v.get('sealed_only', False), bool):
        return False
    return {'uid': v['uid'], 'sealed_only': bool(v.get('sealed_only', False))}


def kept_in_line(entry):
    """What ONE line of the home's list of repositories keeps of a protected repository that this machine opened in
    its folder (KEPT) - for a run of the index, which holds the list: the UID of that repository; where the word is
    not as the engine writes it (such a folder stays locked too), the UID that the line registered the folder with,
    '' where it registered none; None where the line keeps nothing of one - every line of a home that has no
    protected repository."""
    k = _kept(entry)
    if k is None:
        return None
    return k['uid'] if k else _registered_uid(entry)


def _line_subdir(entry):
    """The folder that ONE line of the home's list of repositories names for the content of its repository - the
    word `subdir` of the line's `meta`: `cx repo plug --subdir` writes it there as well as into the descriptor, and
    an index run lays the line over the descriptor (it reads the content there whatever the file says by now). ''
    where the line names none; a word that is no text is said as it is, never read as "none" (subdir_word)."""
    meta = entry.get('meta') if isinstance(entry, dict) else None
    return subdir_word(meta.get('subdir')) if isinstance(meta, dict) else ''


def _known_by(row):
    """The UIDs that the HOME knows the folder of a row by - the one that its list registered the folder with, the
    one of the protected repository that this machine opened there (KEPT): what a folder that stays locked is locked
    under, and what of the index is left out for it. The UID that the folder's own FILE names counts only where the
    home knows the folder by none: a file is the word of whoever wrote it, and one that names the UID of another
    repository of the home hides nothing of that repository."""
    known = [u for u in (row.get('registered'), (row.get('kept') or {}).get('uid')) if u]
    return known or [u for u in (row.get('uid'),) if u]


def _gone(path, cmr, has_key, kept, entry = None):
    """What the folder `path` no longer says of the protected repository that the home's list keeps for it (a word
    of GONE), '' while it says all of it. cmr: what _read_cmr answered for the folder; has_key: whether its key
    file is there; kept: what _kept answered (not None); entry: the folder's line of the home's list."""
    if kept is False:
        return 'line'
    if cmr is None:
        return 'file'
    if not has_key:
        return 'key'
    if cmr[2] is None:
        return 'block'
    if cmr[1] != kept['uid']:
        return 'uid'
    if cmr[3]:
        # (a protected repository keeps its content in its own folder - protect refuses another one: a line that
        # names a subfolder was written since, and what a run reads there is not the repository)
        return 'subdir'
    if _line_subdir(entry):
        # (the folder's line of the home's list names one too - `cx repo plug --subdir` writes it there as well -,
        # and an index run lays the line over the descriptor: it reads the content there whatever the file says)
        return 'subdir_line'
    if kept['sealed_only']:
        if not strict({'block': cmr[2]}):
            return 'word'
        if not os.path.isfile(os.path.join(path, LIST_FILE)):
            return 'list'
    return ''


def read_elsewhere(entry, meta):
    """For a run of the index, at the moment when it has read the descriptor of a folder - `meta`: the dictionary of
    its _cmr.yaml with the folder's line of the home's list (`entry`) laid over it, which is what the run looks for
    the content of the repository by -: the word of GONE under which the folder stays locked FOR THAT RUN, '' where
    there is none. A folder that the home's list keeps as a protected repository of this machine (KEPT) keeps its
    content in its own folder; where the text that the run has in its hand names a subfolder - 'subdir_line': the
    folder's line of the list does; 'subdir': the descriptor does -, the folder no longer says what the machine
    remembers, whatever a look of a moment ago said of it (_Home.look is kept for REFRESH seconds, and the line may
    have arrived since). ONE reading at ONE time: the run asks about the very text by which it would look for the
    content. And 'uid' where the line keeps the repository and registered NO name for the folder (a home of before
    the names were registered, until its next run; a line written by hand), and the text names another UID than
    the one that the line keeps: with no registered name to hold against it, the run would take the name that the
    file says - and with the UID of another repository of the home, leave the folder out with every record. ''
    for every folder whose line keeps nothing of a protected repository - every folder of a home that has none:
    nothing more is asked."""
    kept = _kept(entry)
    if kept is None:
        return ''
    if kept and not _registered_uid(entry) and isinstance(meta, dict) and isinstance(meta.get('artifact'), str) and \
       meta['artifact'].rpartition(',')[2].strip().lower() != kept['uid']:
        return 'uid'
    if not isinstance(meta, dict) or not subdir_word(meta.get('subdir')):
        return ''
    return 'subdir_line' if _line_subdir(entry) else 'subdir'


def kept_at(root):
    """The UID of the protected repository that the home's list keeps for the folder `root` (KEPT), None where it
    keeps none; False where the word of the line is not as the engine writes it."""
    try:
        c = _norm(root) + os.sep
    except (TypeError, ValueError):
        return None
    for r in rows():
        if r['cmp'] == c:
            k = r.get('kept')
            return (k or {}).get('uid') if k is not False else False
    return None


def stays_locked_at(root):
    """Why the repository in the folder `root` stays locked on this machine - the folder no longer says what the
    machine remembers of it (gone_said) -, '' where it does not."""
    rs = rows()
    if not rs:
        return ''
    try:
        c = _norm(root) + os.sep
    except (TypeError, ValueError):
        return ''
    for r in rs:
        if r['cmp'] == c and r.get('gone'):
            return gone_said(r)
    return ''


def cannot_open_at(path):
    """Whether `path` lies in a protected repository that this machine REMEMBERS (the home's list keeps it: a row
    with 'kept', or one that stays locked) and that the current call CANNOT OPEN: its folder no longer says what the
    machine remembers of it, or is not as the home registered it; or the call holds no key for it; or it is
    sealed-only and its sealed list does not open with the key. What the index holds of a folder there STANDS for
    such a call while the folder is there (Repos._carries): the clear files of the folder are the word of whoever
    wrote them, and a run that cannot open the repository takes no record of such a folder away and indexes it
    under no other UID. (A record whose folder is gone leaves, as in every repository.) False for every folder of
    a home that has no such repository (asked of no file)."""
    if not rows():
        return False
    r = row_of(path)
    if r is None or not (r.get('kept') or r.get('gone')):
        return False
    if r.get('gone') or r.get('strange'):
        return True
    if r['cmp'] in (getattr(_tls, 'opened_here', None) or ()):
        return False                                    # (the index run of the holder's own command: opened_by_this_command)
    key = key_of(r)
    if not key:
        return True
    if strict(r):
        try:
            return sealed_list(r, key) is None
        except Exception:
            return True
    return False


def machine_asked():
    """Whether the keys of the current call are THIS MACHINE's own: a command line on a machine whose keys open by
    themselves (AUTO_ENV) - the engine asked for them when the call began, and a protected repository that the call
    holds no key of did not open with any of them. Not a call whose keys its caller handed to it (a server's call
    for a person: an empty set too), not a program that set the keys of its thread itself (it did not ask the
    machine), and not a shell that opens nothing by itself (it has no keys at all). The engine marks the keys that
    it opens for a command line (of_the_machine: core.access, opens_now)."""
    return isinstance(keys(), _Machine)


def does_not_open_at(root):
    """Whether the folder `root` is a protected repository that this machine REMEMBERS (the home's list keeps it: a
    row with 'kept', or one that stays locked) and that DID NOT OPEN for the current call although the call asked
    for it: the folder stays locked or is not as the home registered it (nothing of it opens for any call); or the
    call holds its key and - sealed-only - its sealed list does not open with the key; or the call holds no key of
    it and its keys are the machine's own (machine_asked: they were asked for, and none opened it - a key file that
    is in its place and opens nothing, a machine whose key is no reader any more). NOT for a call that simply
    holds no key of it - a visitor, a shell that opens nothing by itself: from such a call the repository is
    hidden, as every protected repository whose key a call does not hold. Asked before a name with no repository
    in front is written (category_api_v1: _written_beside_a_locked_folder,
    _made_in_the_place_of_a_hidden_artifact). False for every folder of a home that has no such repository (asked
    of no file)."""
    rs = rows()
    if not rs:
        return False
    try:
        c = _norm(root) + os.sep
    except (TypeError, ValueError):
        return False
    for r in rs:
        if r['cmp'] != c:
            continue
        if not (r.get('kept') or r.get('gone')):
            return False
        if r.get('gone') or r.get('strange'):
            return True
        key = key_of(r)
        if not key:
            return machine_asked()
        if strict(r):
            try:
                return sealed_list(r, key) is None
            except Exception:
                return True
        return False
    return False


def handed_a_key_of(root):
    """Whether the keys that the current call was HANDED by its caller hold one under a UID that the home knows the
    folder `root` by (_known_by) - whatever state the folder is in (key_of answers no key for a folder that stays
    locked or is not as registered). Such a call is a holder's: it may be told that a name stands in the
    repository. False for a call that was handed no keys, and for one that was handed none of this folder's."""
    k = keys()
    if not isinstance(k, _Handed):
        return False
    try:
        c = _norm(root) + os.sep
    except (TypeError, ValueError):
        return False
    for r in rows():
        if r['cmp'] == c:
            return any(k.get(u) for u in _known_by(r))
    return False


@contextlib.contextmanager
def opened_by_this_command(root):
    """A holder's command that has just written the repository in `root` with its key - protect - indexes it at its
    end, and that index run is handed no key. While this holds, the repository counts as one that the calls of this
    thread CAN open (cannot_open_at): what the run reads in the folder takes the place of what the index held, and
    the record of a folder that is gone leaves - as with a holder's own index run. Not for a folder that stays
    locked or is not as the home registered it: nothing opens there for any command."""
    held = getattr(_tls, 'opened_here', None)
    if held is None:
        held = _tls.opened_here = []
    try:
        c = _norm(root) + os.sep
    except (TypeError, ValueError):
        c = None
    held.append(c)
    try:
        yield
    finally:
        held.pop()


def gone_said(row):
    """What a command says of a folder that this machine remembers as a protected repository and that no longer
    says so (a row with 'gone'), after "... stays locked - "."""
    return ('%s. This machine opened a protected repository in this folder%s, and the folder is that repository '
            'here whatever its files say by now: nothing of it is read, and nothing is written into it, until it is '
            'put right - cx protection status "%s" says how' % (GONE.get(row.get('gone')) or 'it is not as this machine remembers it',
                                                                 ' (sealed-only)' if (row.get('kept') or {}).get('sealed_only') else '', row['root']))


class _Home:
    """The protected repositories registered in one cMeta home (repos.json)."""

    def __init__(self, repos_json):
        self.repos_json = repos_json
        self.at = -1e9
        self.stamp = None
        self.rows = []            # [{'uid', 'alias', 'root', 'cmp', 'block', 'registered', 'strange'}]
        self.gen = 0              # one more each time the rows change
        self.lock = threading.Lock()

    def look(self):
        now = time.monotonic()
        if now - self.at < REFRESH:
            return self.rows
        with self.lock:
            if now - self.at < REFRESH:
                return self.rows
            try:
                st = os.stat(self.repos_json)
                with builtins.open(self.repos_json, encoding = 'utf-8') as h:
                    listed = json.load(h)
                paths = list(listed)
            except (OSError, ValueError):
                listed, paths = {}, []
                st = None
            stamps = []
            for p in paths:
                try:
                    cmr_st = os.stat(os.path.join(p, '_cmr.yaml'))
                    stamps.append((p, (cmr_st.st_mtime_ns, cmr_st.st_size)))
                except OSError:
                    stamps.append((p, None))
            line = listed.get if isinstance(listed, dict) else (lambda p: None)
            # (whether the key file and the sealed list are in a folder - asked, beside its _cmr.yaml, of the
            # folders that the home's list keeps as a protected repository or that the last look made a row of:
            # a home has many repositories and few protected ones, or none, and no other folder is asked)
            watched = set(r['listed'] for r in self.rows)
            there = tuple((p, os.path.isfile(os.path.join(p, KEY_FILE)), os.path.isfile(os.path.join(p, LIST_FILE)))
                          for p in paths if p in watched or _kept(line(p)) is not None)
            stamp = (st.st_mtime_ns if st else None, tuple(stamps), there)
            if stamp != self.stamp:
                rows = []
                names = None
                for p, _ in stamps:
                    # (a row is a folder that holds a key file AND whose _cmr.yaml holds the block - or one that
                    # the home's list keeps as a protected repository, whatever its files say by now. The cheap
                    # questions first: a _cmr.yaml is parsed only where a key file is, or where the list keeps
                    # the folder so)
                    kept = _kept(line(p))
                    has_key = os.path.isfile(os.path.join(p, KEY_FILE))
                    if not has_key and kept is None:
                        continue
                    r = _read_cmr(p)
                    if kept is None and not (r and r[2] is not None):
                        continue
                    if names is None:
                        names = _names_by_folder(listed)
                    # ('uid': what the folder's file names; 'registered': what this home registered the folder
                    # with - this line of its list; 'twice': the list names the folder more than once, and not
                    # under one name; 'strange': the file names another UID than the registered one, or
                    # 'twice' - nothing of such a folder opens; 'kept': what the home's list keeps of a protected
                    # repository that this machine opened in the folder; 'gone': what the folder no longer
                    # says of it (GONE) - nothing of such a folder opens either, and nothing is written there;
                    # 'listed': the folder as the home's list writes it)
                    reg = _registered_uid(line(p))
                    twice = len(names.get(_folder_id(p), ())) > 1
                    gone = _gone(p, r, has_key, kept, line(p)) if kept is not None else ''
                    block = dict(r[2]) if r and r[2] is not None else {}
                    if kept and kept['sealed_only'] and not strict({'block': block}):
                        block['sealed_only'] = True     # (what the machine remembers: it stays locked, and counts no clear file)
                    uid = r[1] if r else ((kept or {}).get('uid') or reg)
                    rows.append({'uid': uid, 'alias': r[0] if r else os.path.basename(os.path.abspath(p)), 'root': os.path.abspath(p), 'cmp': _norm(p) + os.sep, 'block': block,
                                 'registered': reg, 'twice': twice, 'strange': twice or other_than_registered(uid, reg),
                                 'kept': kept or None, 'gone': gone, 'listed': p})
                self.rows, self.stamp = rows, stamp
                self.gen += 1
                ck_forget()                             # (a repository may have been protected since: nothing parsed before is kept)
            self.at = time.monotonic()
            return self.rows


_homes = {}
_current_home = None


def home_at(repos_config_path):
    """The protected repositories of the home whose list of repositories is this file (made once per home in a
    process) - and the home that the lock looks at from now on. Every call through access names its own (home_of),
    and so does every run of the index (Repos.index): a program that starts a run itself made no call through
    access yet, or its process asked another home last - the lock then looked at no home, or at the other one, and
    nothing of a repository that this machine remembers stood for that run."""
    global _current_home
    path = str(repos_config_path or '')
    h = _homes.get(path)
    if h is None:
        h = _homes.setdefault(path, _Home(path))
    _current_home = h
    return h


def home_of(cm):
    """The protected repositories of a CMeta object's home (made once per home in a process)."""
    return home_at(getattr(cm.repos, 'repos_config_path', ''))


def refresh():
    """The protected repositories looked at again at the next rows(): a command changed a block of _cmr.yaml - or a
    run of the index begins (Repos.index), which looks again before it decides anything: the command that makes the
    run may have changed the files itself since its last look (a pull brings them and indexes at once, inside the
    REFRESH seconds for which a look is kept)."""
    if _current_home is not None:
        _current_home.at = -1e9


def rows():
    return _current_home.look() if _current_home is not None else []


def _registered_uid(entry):
    """The UID in what the home's list of repositories (repos.json) keeps for ONE folder: the name that the folder
    was registered with, `<alias>,<UID>` under meta.registered. '' when it keeps none there (the home's own
    repository and the engine's are known by their folders; a line that a hand wrote without one; a home of before
    the rule, until its next index run - `cx repo plug` registers the name at once)."""
    meta = entry.get('meta') if isinstance(entry, dict) else None
    name = meta.get('registered') if isinstance(meta, dict) else None
    uid = name.rpartition(',')[2].strip().lower() if isinstance(name, str) else ''
    return uid if UID.match(uid) else ''


TWICE = 'twice'         # registered_as(): the home's list names the folder more than once, and not under ONE name


def _folder_id(path):
    """What tells one folder from another however its path is written - other letters where the file system does
    not tell them apart, a link or a junction on the way, /var and /private/var: the file system's own number of
    the folder; where it gives none, or the folder is not there, the path as the system resolves it."""
    try:
        st = os.stat(path)
        if st.st_ino:
            return (st.st_dev, st.st_ino)
    except (OSError, TypeError, ValueError):
        pass
    try:
        return _norm(os.path.realpath(path))
    except (OSError, TypeError, ValueError):
        return ('?', str(path))


def _names_by_folder(listed):
    """{a folder (_folder_id): the registered names that the lines of the home's list keep for it ('' for none)}.
    One line per folder is the rule; a folder plugged a second time under another way to write its path has two,
    and may have two names."""
    out = {}
    if isinstance(listed, dict):
        for p, entry in listed.items():
            out.setdefault(_folder_id(p), set()).add(_registered_uid(entry))
    return out


def other_than_registered(named, registered):
    """Whether the UID that a folder's _cmr.yaml names is ANOTHER one than the UID this home registered the folder
    with - or the home's list names the folder more than once and not under one name (TWICE): nothing that the file
    names is the registered one then. Otherwise asked where both are UIDs: a line that names no UID is refused by
    the commands on its own (before a key is opened), and a folder with no registered name is the repository that
    its file names."""
    if registered == TWICE:
        return True
    named, registered = str(named or '').lower(), str(registered or '').lower()
    return bool(UID.match(named)) and bool(UID.match(registered)) and named != registered


def list_of(cm):
    """The file of the list of repositories (repos.json) of a CMeta object's OWN home, for what is asked of that
    home's list (registered_as, not_as_registered_at, lines_naming): a process may serve more than one home, and
    "the home that this process looked at last" is then another thread's."""
    return str(getattr(getattr(cm, 'repos', None), 'repos_config_path', '') or '') or None


def _home_list(home = None):
    """The home's list of repositories as it is now: of the home whose file `home` is (list_of) - else of the home
    that this process looked at last. None when it cannot be read."""
    h = _current_home
    path = home or (h.repos_json if h is not None else None)
    if not path:
        return None
    try:
        listed = json.loads(_read(path).decode('utf-8'))
    except (OSError, ValueError):
        return None
    return listed if isinstance(listed, dict) else None


def registered_as(root, home = None):
    """The UID that this home registered the folder `root` with, read now from the home's own list of repositories
    (repos.json: the home's file, written by the engine - plug, unplug, --take_identity, the index). Every line that
    names THIS folder counts, however its path is written there (_folder_id). '' when the list keeps no name for the
    folder (a folder that the list does not name is no plugged repository); TWICE when its lines keep more than one
    name; None when the list cannot be read - the commands then refuse, and status says so. `home`: the list of the
    caller's own home (list_of(cm)); not given: of the home that this process looked at last."""
    listed = _home_list(home)
    if listed is None:
        return None
    here = _folder_id(root)
    names = set(_registered_uid(entry) for p, entry in listed.items() if _folder_id(p) == here)
    if len(names) > 1:
        return TWICE
    return names.pop() if names else ''


def folder_in_list(path, home = None):
    """The folder `path` as the home's list of repositories writes it - its first line that names THIS folder,
    however the path is written (_folder_id) -, '' when the list names no such folder, None when the list cannot
    be read. `home`: as for registered_as."""
    listed = _home_list(home)
    if listed is None:
        return None
    here = _folder_id(path)
    for p in listed:
        if _folder_id(p) == here:
            return str(p)
    return ''


def folders_registered_as(name, home = None):
    """The folders that the home's list of repositories keeps under the name `name` - a UID, an alias (read without
    its capitals) or '<alias>,<UID>' -, each folder once, as its first line writes its path. [] when it keeps none
    under that name, or cannot be read."""
    want = str(name or '').strip().lower()
    if not want:
        return []
    out, seen = [], set()
    for p, entry in (_home_list(home) or {}).items():
        meta = entry.get('meta') if isinstance(entry, dict) else None
        kept = meta.get('registered') if isinstance(meta, dict) else None
        if not isinstance(kept, str) or not kept.strip():
            continue
        alias, _, uid = kept.strip().lower().rpartition(',')
        if want not in (kept.strip().lower(), uid) and not (alias and want == alias):
            continue
        here = _folder_id(p)
        if here not in seen:
            seen.add(here)
            out.append(str(p))
    return out


def subdir_in_list(root, home = None):
    """The subfolder that the home's list of repositories names for the content of the repository in the folder
    `root` (_line_subdir of the lines that name THIS folder, however each writes its path: the first that names
    one), '' where no line names one - and where the list cannot be read (the commands refuse on that themselves:
    registered_as). `home`: as for registered_as."""
    here = _folder_id(root)
    for p, entry in (_home_list(home) or {}).items():
        if _folder_id(p) == here:
            sub = _line_subdir(entry)
            if sub:
                return sub
    return ''


def lines_naming(root, home = None):
    """The lines of the home's list that name the folder `root`, however each writes its path: [(the path as the
    line writes it, the name that it keeps - '<alias>,<UID>', or '')]. [] when the list cannot be read."""
    here, out = _folder_id(root), []
    for p, entry in (_home_list(home) or {}).items():
        if _folder_id(p) == here:
            meta = entry.get('meta') if isinstance(entry, dict) else None
            name = meta.get('registered') if isinstance(meta, dict) else None
            out.append((str(p), name if isinstance(name, str) else ''))
    return out


def not_as_registered(named, registered, lines = None):
    """What the commands say in a folder whose _cmr.yaml names another repository than the home registered it as -
    or that the home's list names more than once, under two names (TWICE; `lines`: those lines, lines_naming)."""
    if registered == TWICE:
        which = '; '.join('%s - registered as %s' % (p, '"%s"' % n if n else 'no name') for p, n in lines or [])
        return ('the list of the repositories of this cMeta home names this folder more than once, and not under one '
                'name%s: nothing is done in this folder, and no key is opened - what a folder is, is ONE line of the '
                'home\'s list. It comes about in two ways: the folder was plugged again under another way to write its '
                'path (other letters, a link); or the folder of ANOTHER line was replaced by a link to this one (by '
                'whoever may replace that folder - no key and no command of yours is needed for it). Look at what the '
                'folder holds and at the line "artifact:" of its _cmr.yaml first; then unplug the line that is not this '
                'repository\'s (cx repo unplug <the path as that line writes it>), and again'
                % (' (the lines: %s)' % which if which else ''))
    return ('the line "artifact:" of _cmr.yaml in this folder names another UID (%s) than the one this cMeta home '
            'registered the folder with (%s - kept in the home\'s own list of repositories, not in the folder): nothing '
            'is done in this folder, and no key is opened - what a folder is, is not taken from a file of the folder. '
            'Look at what the folder holds first: whoever writes the folder may have put another repository there. Put '
            'the line back as it was; or, when YOU gave the folder to another repository, let the home take its name - '
            'cx repo reindex <the folder> --take_identity, from a shell (a repository of that name that is plugged in '
            'another folder is unplugged first: one UID names one repository) -, then again' % (named, registered))


def not_as_registered_at(path, home = None):
    """Whether `path` lies in a folder of the home's list - any repository, protected or not - that is not the
    repository the home registered it as: its _cmr.yaml names another UID now, or the list names the folder more than
    once under two names. Asked now. False for a path in no listed folder; None when the home's list or the folder's
    file cannot be read (nothing is decided on that). `home`: the list of the caller's own home (list_of(cm))."""
    listed = _home_list(home)
    try:
        p = _norm(path) + os.sep
    except (OSError, TypeError, ValueError):
        return None
    if listed is None:
        return None
    best = None
    for q in listed:
        try:
            c = _norm(q) + os.sep
        except (TypeError, ValueError):
            continue
        if p.startswith(c) and (best is None or len(c) > len(best[0])):
            best = (c, q)
    if best is None:
        return False
    registered, named = registered_as(best[1], home), _read_cmr(best[1])
    if registered is None or named is None:
        return None
    return other_than_registered(named[1], registered)


def row_of(path):
    """The protected repository a path is in, or None (fast when there is none)."""
    rs = rows()
    if not rs:
        return None
    try:
        p = _norm(path) + os.sep
    except (TypeError, ValueError):
        return None
    for r in rs:
        if p.startswith(r['cmp']):
            return r
    return None


###########################################################################################################
# the keys of the current call (this thread), and the date of the run

def keys():
    """{repository UID: key} open for the current call in this thread, or None (no call has set any)."""
    return getattr(_tls, 'keys', None)


def set_keys(value):
    prev = getattr(_tls, 'keys', None)
    _tls.keys = value
    _tls.gen = getattr(_tls, 'gen', 0) + 1
    return prev


class _Handed(dict):
    """The keys that its CALLER handed to a call (the request named them - a server's call for a person), told from
    the keys of the machine itself (a command line)."""


def handed(k):
    return _Handed(k)


class _Machine(dict):
    """The keys of THIS MACHINE itself, as the engine opened them for a call that named none (a command line on a
    machine whose keys open by themselves): told from the keys that its caller handed to a call, and from keys that
    a program set for its thread itself (set_keys with a dictionary of its own) - such a call did not ask the
    machine for its keys."""


def of_the_machine(k):
    return _Machine(k)


def keys_handed():
    """Whether the keys of the current call were handed to it by its caller - an empty set of them too (a visitor
    for whom nothing opens). A shell has none, or the machine's own."""
    return isinstance(keys(), _Handed)


def _key(k, row):
    """The key that a call holds (k: its keys) for the repository of a row - none for a folder that is not as the
    home registered it (its _cmr.yaml names another UID), and none for one that no longer says what this machine
    remembers of it (a row's 'gone'): what such a folder holds opens for nobody."""
    return None if not k or row is None or row.get('strange') or row.get('gone') else k.get(row['uid'])


def key_of(row):
    return _key(keys(), row)


_EMPTY = frozenset()


def locked_uids():
    """The UIDs of the protected repositories whose key the current call does not hold (they are hidden). Asked for
    every record of a search: kept per thread until the keys or the repositories change."""
    if getattr(_tls, 'suspended', 0):
        return _EMPTY
    h = _current_home
    if h is None:
        return _EMPTY
    rs = h.look()
    if not rs:
        return _EMPTY
    tag = (h.gen, getattr(_tls, 'gen', 0))
    c = getattr(_tls, 'locked', None)
    if c is not None and c[0] == tag:
        return c[1]
    k = keys() or {}
    # (a folder that is not as the home registered it is locked for every call, under the UID that the home - and so
    # the index - knows it by; the UID that its file names says nothing of the repository that really has that UID.
    # A folder that no longer says what this machine remembers of it is locked for every call too, under the UIDs
    # that the HOME knows it by - the registered one, the one that the machine opened there (_known_by) - and never
    # under a UID that only its file names: a file that names the UID of another repository of the home - a plain
    # one, the home's own, the engine's - hides nothing of that repository)
    v = frozenset(r['uid'] for r in rs if not r.get('strange') and not r.get('gone') and r['uid'] not in k) | \
        frozenset(r['registered'] or r['uid'] for r in rs if r.get('strange')) | \
        frozenset(u for r in rs if r.get('gone') for u in _known_by(r))
    _tls.locked = (tag, v)
    return v


def open_uids():
    k = keys() or {}
    return sorted(u for u in k if any(r['uid'] == u and not r.get('strange') and not r.get('gone') for r in rows()))


def remembering():
    """Whether this thread is reading what the machine remembers for a lookup (memory_now): the lookups of that
    reading ask nothing of it."""
    return getattr(_tls, 'remembering', False)


def memory_now(cm):
    """What this machine remembers (machine_memory), as a lookup asks it: read through the engine object of the
    lookup ITSELF (cm) - never through another caller's -, whatever repositories the call may see (the machine's
    memory is the machine's), once for the keys that the thread has now and for REFRESH seconds at most. {} while
    that reading itself runs; None when the memory is there and cannot be read - a reading that ends with an
    exception too.

    NOTHING of the call is set aside for it: not its scope - which lives on the engine object, and is the scope of
    every thread that works through that object - and not its keys. The read makes no call into a category
    (_memory_read, _memory_of_a_lookup: the data file of the artifact in the home's own repository, found in the
    index whatever the scope hides)."""
    if remembering():
        return {}
    home = list_of(cm)
    memo = getattr(_tls, 'memo', None)
    if memo is not None and memo[0] == home and memo[1] == getattr(_tls, 'gen', 0) and time.monotonic() - memo[2] < REFRESH:
        return memo[3]
    _tls.remembering = True
    try:
        data = machine_memory(cm)
    except Exception:
        data = None
    finally:
        _tls.remembering = False
    _tls.memo = (home, getattr(_tls, 'gen', 0), time.monotonic(), data)
    return data


def how_known(row, reader = None):
    """How this home knows the repository of a row as protected by MORE than the word of its folder - a file named
    as a key file and a block in _cmr.yaml make a row, and whoever writes the folder writes both: 'key' (the
    current call holds its key), 'locked' (the home's own list keeps the folder as a protected repository that this
    machine opened, and the folder no longer says what the machine remembers of it: it stays locked for every
    call), 'pin' (this machine opened it before - the home's own list keeps the folder as that repository, or the
    machine kept a pin of its key under the UID of the repository), 'unread' (what the machine remembers is
    there and cannot be read, or the caller gives no `reader` of it: what it says of the row is not guessed, and
    the row counts as known) - or '' (the folder's word alone). `reader`: what reads the machine's memory for the
    lookup that asks, through that lookup's own engine object (Repos.machine_memory_reader: memory_now).

    A folder that is not as the home registered it opens for no call, and its pin is asked under the UID that the
    home REGISTERED it with; the pin of any other folder under the UID that its file names - where that IS a UID: a
    pin is kept under a UID and under nothing else, and the name of another line of the machine's memory, written
    into the line `artifact:` of a folder, is asked of nothing. (A folder that the home's list keeps WITHOUT a
    registered name is the repository that its file names - the limit that the commands say of such a folder.)"""
    if row is None:
        return ''
    strange = row.get('strange')
    if not strange and key_of(row):
        return 'key'
    if row.get('gone'):
        return 'locked'                                 # (the home's own list keeps it, and the folder no longer says so)
    if row.get('kept'):
        return 'pin'                                    # (the home's own list keeps it as one that this machine opened)
    memory = reader() if reader is not None else None
    if memory is None:
        return 'unread'
    uid = str((row.get('registered') if strange else row.get('uid')) or '')
    return 'pin' if (UID.match(uid.lower()) and memory.get(uid)) or known_at(memory, row['root']) else ''


def known(row, reader = None):
    return bool(how_known(row, reader))


def said_of_copy(path, uid, category = None, reader = None):
    """What is known of the repository that the folder of an artifact lies in, and of the artifact in it, for a
    pair of two folders with one UID (cx repo duplicates): {'protected': the folder lies in a protected repository
    of the home - the word of that repository's folder; 'known': how_known of it (`reader`: as how_known
    takes it); 'vouched': True where the
    current call opened the sealed list of a sealed-only repository and the list names the artifact in this
    folder with its meta as it is, False where it opened the list and the list does not, None where that cannot be
    asked; 'list': why it cannot - 'strange' (the folder is not as the home registered it), 'code' (a category:
    its folder is code, which no list names before a holder gave their word for it: vouch_code), 'none' (the repository is not sealed-only: it has no list), 'key'
    (the call does not hold the key), 'gone' (no list in the folder, or one that does not open), 'locked' (the
    folder stays locked on this machine for another reason than its list: `known` says 'locked') - else ''."""
    row = row_of(path)
    if row is None:
        return {'protected': False, 'known': '', 'vouched': None, 'list': ''}
    out = {'protected': True, 'known': how_known(row, reader), 'vouched': None, 'list': ''}
    key = key_of(row)
    if row.get('strange'):
        out['list'] = 'strange'
    elif row.get('gone'):
        out['list'] = 'gone' if row['gone'] == 'list' else 'locked'
    elif category == 'category' and not (strict(row) and VouchedCode(row).open_for_this_call() is None):
        out['list'] = 'code'
    elif not strict(row):
        out['list'] = 'none'
    elif not key:
        out['list'] = 'key'
    elif sealed_list(row, key) is None:
        out['list'] = 'gone'
    else:
        # (asked of the row that the folder lies in - not of the repository that a record of the index names)
        out['vouched'] = not unlisted({'repo_uid': row['uid'], 'artifact_uid': uid}, path)
    return out


def carry(fn):
    """fn made to run with the keys, the date and the known_at of the current call, in whatever thread runs it (a page's pool).

    What a thread gets NO copy of is the scope of the call (hide_repos, a clearance, grants, write scopes): that
    lives on the engine object, and the threads of one call that act through ONE engine object share it. Whatever
    sets it aside, or narrows it, for a moment (Repos.suspend_scope - for a call into the config category where a
    clearance or a write scope holds, for CMeta.own_artifact -, the scope of a nested call) does so for every
    thread that acts through the object in that moment, and puts back what IT found: where the moments of two
    threads cross, the object can be left without the scope of the call, or with a narrower one, until the call
    ends. Never past the lock of a protected repository: the keys are the thread's own. (The lookups of this
    module set nothing aside: what the machine remembers is read for them whatever the call may see - memory_now.)
    A page that lets several threads work for one call lets one of them at a time call the engine, or gives each
    an engine object of its own."""
    k, d, w, t = keys(), as_at(), run_known(), run_today()
    if getattr(_tls, 'open', None) is None:
        _tls.open = {}
    met = _tls.open                                     # (the open values that the threads of a call meet are the call's)

    def run(*args, **kwargs):
        pk, pd, pw, pt, depth = set_keys(k), set_date(d), set_known(w), set_today(t), enter()
        before, _tls.open = getattr(_tls, 'open', None), met
        try:
            return fn(*args, **kwargs)
        finally:
            leave(depth)
            set_keys(pk)
            set_date(pd)
            set_known(pw)
            set_today(pt)
            _tls.open = before

    return run


def valid_keys(given):
    """The keys a request hands over, checked: {uid: key}; anything else is refused."""
    if given is None:
        return {}
    if not isinstance(given, dict):
        raise Refused('the keys of a call are a dictionary {repository UID: key} handed over by a program - never words of a command line')
    out = {}
    for u, k in given.items():
        if isinstance(u, str) and isinstance(k, str) and re.match(r'^[0-9a-fA-F]{16}$', u) and GENERATED.match(k):
            out[u.lower()] = k
    return out


def suspend(on):
    """The lock set aside (the engine's suspend_scope): names may be listed for a model of every viewer; nothing is
    opened by it - opening needs the keys, which are another thing."""
    _tls.suspended = getattr(_tls, 'suspended', 0) + (1 if on else -1)


# --- the date of the run

def norm_date(value, end = True):
    """YYYYMMDD from a date as people write it: 20261216, 2026-12-16, 202612 (the end of December), 2026 (its end),
    'today'. A partial date stands for the END of its period (end=True)."""
    if value is None or value == '':
        return None
    s = str(value).strip().lower()
    if s in ('today', 'now'):
        return datetime.date.today().strftime('%Y%m%d')
    d = re.sub(r'[^0-9]', '', s)
    if len(d) == 8:
        datetime.date(int(d[:4]), int(d[4:6]), int(d[6:]))        # a wrong day stops here
        return d
    if len(d) == 6:
        y, m = int(d[:4]), int(d[4:])
        return '%04d%02d%02d' % (y, m, calendar.monthrange(y, m)[1] if end else 1)
    if len(d) == 4:
        return d + ('1231' if end else '0101')
    raise ValueError('not a date: %r (YYYYMMDD, YYYYMM, YYYY or today)' % value)


def as_at():
    """The date of the current run (YYYYMMDD) or None: today, as the categories read it."""
    return getattr(_tls, 'date', None)


def set_typed(value):
    """(the depth of the outermost call, the word `as_at` as its request carried it, the names of the words that
    followed it there) - or None. Returns what was set before."""
    prev = getattr(_tls, 'typed', None)
    _tls.typed = value
    return prev


def typed_here():
    """The word `as_at` as the request of the outermost call carried it - for the command of THAT call alone: None
    in a nested call, in another thread, and where the outermost call named no date."""
    t = getattr(_tls, 'typed', None)
    return t[1] if t is not None and t[0] == getattr(_tls, 'depth', 0) else None


def typed_after():
    """The names of the words that followed `as_at` in the request of the outermost call - its place among them -,
    for the command of that call alone (as typed_here); none elsewhere."""
    t = getattr(_tls, 'typed', None)
    return t[2] if t is not None and len(t) > 2 and t[0] == getattr(_tls, 'depth', 0) else ()


def set_date(value):
    prev = getattr(_tls, 'date', None)
    _tls.date = value
    return prev


def today():
    return as_at() or datetime.date.today().strftime('%Y%m%d')


def run_moment():
    """The moment of the current run when it was given with a time (YYYYMMDDHHMMSS), else None: its day is as_at()."""
    return getattr(_tls, 'moment', None)


def set_moment(value):
    prev = getattr(_tls, 'moment', None)
    _tls.moment = value
    return prev


def run_today():
    """Whether the current run was started with the word today as its date: a read of dated records then goes by
    ck_day(), as one that names no date does."""
    return getattr(_tls, 'today', False)


def set_today(value):
    prev = getattr(_tls, 'today', False)
    _tls.today = bool(value)
    return prev


def date_handed():
    """Whether the `as_at` of the command now running is the date of the run, handed on by the engine - the command's
    caller named none (a call that names its own day reads to the end of that day, whatever the time of the run)."""
    return getattr(_tls, 'handed', False)


def set_handed(value):
    prev = getattr(_tls, 'handed', False)
    _tls.handed = bool(value)
    return prev


def run_known():
    """How much of what was written counts for the current run - the `known_at` of its outermost call as it was
    given (a moment, or the word as_at: for each read the moment that it asks about) - or None: everything. The
    reads of dated records that name no known_at of their own take it."""
    return getattr(_tls, 'known', None)


def set_known(value):
    prev = getattr(_tls, 'known', None)
    _tls.known = value
    return prev


def outermost():
    """Whether the call now entering is the outermost one of the process's main thread."""
    return getattr(_tls, 'depth', 0) == 0 and threading.current_thread() is threading.main_thread()


def in_outermost():
    """Whether the call that runs now (after enter()) is the outermost one of its thread."""
    return getattr(_tls, 'depth', 0) == 1


def enter():
    d = getattr(_tls, 'depth', 0)
    _tls.depth = d + 1
    return d


def leave(d):
    _tls.depth = d


###########################################################################################################
# opening a sealed file (memory only)

_cache = {}
_cache_bytes = 0
_cache_lock = threading.Lock()


def place_of(row, plain_path):
    return os.path.relpath(os.path.abspath(plain_path), row['root']).replace(os.sep, '/')


def _place_cmp(place):
    """A place of the list for a COMPARISON alone, as the system tells names apart (what _norm does for a folder:
    capitals count where they count for the system). The list keeps a place as it was written."""
    return os.path.normcase(place) if isinstance(place, str) else place


def _opened(row, plain_path, key):
    """The content of plain_path + .fpk, opened with the repository key: bytes. Kept in this process's memory by
    the sealed file's identity and the key's fingerprint; served again only to a call that holds that key. While a
    NEW repository key is in force and a file is not in its place yet (rekey_state: 'in force'), the file as the
    new key seals it lies in the folder of that work, at the same place: it is read there - asked only where the
    file in place does not open for the call, so that nothing more is asked of any other read."""
    seen = []
    try:
        return _opened_at(row, plain_path, key, plain_path + SUFFIX, seen)
    except PermissionError:
        twin = _rekey_twin(row, plain_path)
        if twin is None:
            # (no file waits for this place - now: where the one in place is not the one that was looked at, it
            # was put there a moment ago, and it is read. A sealed-only repository was looked at LOOKS times already)
            if strict(row) or not seen or _file_stamp(plain_path + SUFFIX) in (None, seen[-1]):
                raise
            return _opened_at(row, plain_path, key, plain_path + SUFFIX)
    try:
        return _opened_at(row, plain_path, key, twin)
    except FileNotFoundError:
        # (put in its place a moment ago: read there)
        return _opened_at(row, plain_path, key, plain_path + SUFFIX)


def _file_stamp(path):
    """What tells one file under a name from another that was put there since: (its time, its size, its number on the
    drive) - None where nothing is there."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size, st.st_ino


def _opened_at(row, plain_path, key, sealed, seen = None):
    """_opened() for ONE sealed file of plain_path: the one in place, or the one that waits for its place. `seen`: a
    list that is given what each look found under the name (_file_stamp)."""
    global _cache_bytes
    look = None
    for n in range(LOOKS):
        st = os.stat(sealed)
        if seen is not None:
            seen.append((st.st_mtime_ns, st.st_size, st.st_ino))
        ck = (_norm(sealed), st.st_mtime_ns, st.st_size, fingerprint(key))
        hit = _cache.get(ck)
        if hit is not None:
            return hit
        blob = _read(sealed)
        if not strict(row) or _names_bytes(sealed_list(row, key, look), place_of(row, plain_path), hashlib.sha256(blob).hexdigest()):
            break
        # (before a refusal counts, the file and the list are looked at again: a holder's write may have gone by
        # between the look at the one and the look at the other; and a list that this process kept YOUNG is read
        # from its file)
        look = 'again'
    else:
        raise PermissionError('%s is not the sealed file the sealed list of its repository names (put back from '
                              'before, or written without naming it)' % plain_path)
    try:
        data = P().unseal(blob, key, place = place_of(row, plain_path), sodium = sodium())
    except P().Refused as e:
        raise PermissionError('%s does not open with the key of its repository: %s' % (plain_path, e))
    with _cache_lock:
        if len(data) < CACHE_LIMIT // 8:
            while _cache and _cache_bytes + len(data) > CACHE_LIMIT:
                old = next(iter(_cache))
                _cache_bytes -= len(_cache.pop(old))
            _cache[ck] = data
            _cache_bytes += len(data)
    return data


def forget():
    """Everything opened is dropped from this process's memory (a lock of the last key; tests)."""
    global _cache_bytes
    _full.clear()
    with _cache_lock:
        _cache.clear()
        _cache_bytes = 0


def _sealed_path(path):
    """(row, key) when path is a plain name of a sealed file this call may open; (row, None) when it is in a
    protected repository but not openable now; (None, None) otherwise."""
    r = row_of(path)
    if r is None:
        return None, None
    return r, key_of(r)


def _row_at(root):
    """A row as rows() gives it for the repository at root (its _cmr.yaml read now), or None."""
    c = _read_cmr(root)
    if not c:
        return None
    return {'uid': c[1], 'alias': c[0], 'root': os.path.abspath(root), 'cmp': _norm(root) + os.sep, 'block': c[2] or {},
            'subdir': c[3]}


def _as_asked(row, asked):
    """A command that asked what a folder is - one look at its _cmr.yaml - hands what it went by on to what seals the
    repository and writes it back: `asked` = (the UID of that look, whether the repository is sealed-only - the word
    of that look, or the one that the command wrote itself since). `row`: the look of the function that seals or
    writes back - its one look. Where the file names another UID by now, says the other word, or cannot be read,
    somebody else wrote it meanwhile: Refused, before anything is sealed, written back or put into a sealed list -
    under a UID that was not asked about, or without what a sealed-only repository asks. (No `asked`: a caller that
    asked nothing - as before.)"""
    if not asked:
        return
    uid, word = asked
    if row is None or row.get('uid') != uid:
        raise Refused('the line "artifact:" of _cmr.yaml in this folder changed while this command ran (it named the UID '
                      '%s when the command asked; %s): nothing more is written - cx protection status says how the folder '
                      'is now' % (uid, 'the file cannot be read now' if row is None else 'it names %s now' % (row.get('uid') or 'no UID')))
    if strict(row) != bool(word):
        raise Refused('the word "sealed_only" of the block "protected:" in _cmr.yaml of this folder changed while this '
                      'command ran (the command went by a repository that is %ssealed-only, and the file says %s now): '
                      'nothing more is written - cx protection status says how the folder is now'
                      % (('', 'no such word') if word else ('not ', 'sealed-only')))


###########################################################################################################
# a SEALED-ONLY repository: its sealed list, what counts in it, how it is written

def strict(row):
    """Whether a protected repository counts its sealed files alone (protected: {sealed_only: yes})."""
    if row is None:
        return False
    v = (row.get('block') or {}).get('sealed_only')
    return v is True or str(v).strip().lower() in ('yes', 'on', 'true', '1')


def any_strict():
    return any(strict(r) for r in rows())


def _readable(row, path):
    """A file a sealed-only repository keeps and reads in clear: _cmeta, _cmr.yaml, git's own files, the category
    definitions - what plan() never seals."""
    parts = place_of(row, path).split('/')
    return parts[0] in CODE_FOLDERS or parts[0].startswith('.') or parts[-1] in NEVER_SEALED


class _NoPlainFile(OSError):
    pass


def _read(path, patient = True):
    """The bytes of a file - of a PLAIN file alone: on every system the file is read from ONE handle that was looked
    at itself, and what was OPENED is a plain file. (Somebody who writes the folder can put a pipe under a name
    between a look at the name and the open - on Windows a link that leads to a pipe of the system; a link is
    followed, as a look at the name follows it: the open does not wait for it, and the read is not begun -
    _NoPlainFile, an OSError: the file cannot be read.) On Windows a file that is there cannot be opened for an
    instant while a writer puts a new one in its place: tried again for a moment (an eighth of a second in all)
    before the refusal counts - with patient = False it is tried once. Elsewhere `patient` means nothing: a read is
    tried once."""
    if sys.platform != 'win32':
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOCTTY', 0) | getattr(os, 'O_CLOEXEC', 0))
        try:
            if not _stat.S_ISREG(os.fstat(fd).st_mode):
                raise _NoPlainFile(errno.EINVAL, 'no plain file', path)
            parts = []
            while True:
                part = os.read(fd, 1 << 20)
                if not part:
                    return b''.join(parts)
                parts.append(part)
        finally:
            os.close(fd)
    delay = 0.001
    while patient and delay < 0.1:
        try:
            return _read_plain(path)
        except PermissionError:
            time.sleep(delay)
            delay *= 2
    return _read_plain(path)


def _read_plain(path):
    """_read() on Windows, one try: the bytes of the file that was OPENED, where that is a plain file (a link can lie
    in a folder there and lead to a pipe of the system: its open does not wait, a read of it would)."""
    with builtins.open(path, 'rb') as h:
        if not _stat.S_ISREG(os.fstat(h.fileno()).st_mode):
            raise _NoPlainFile(errno.EINVAL, 'no plain file', path)
        return h.read()


def _hash_file(path):
    with builtins.open(path, 'rb') as h:
        return hashlib.sha256(h.read()).hexdigest()


NOT_READ = object()                                     # in the place of a hash: a file is there and cannot be read at this moment
_lists = {}                                             # (the list's file, its stamp, its size, the key's fingerprint) -> (the list or False, whether it was kept YOUNG)
_list_lock = threading.RLock()                          # the small dicts of this block are read and written inside it
_serials = {}
_numbers_kept = {}                                      # {repository UID: the highest number of its sealed list that this MACHINE keeps, as read when the repository was opened against its pin - None: its line is no number}
_older = {}                                             # {repository UID: (the number of the list that lies in the folder, the highest number seen - None: the machine's line is no number)}: a list that was refused
_accepted = {}                                          # {repository UID: (the mark of the ONE older list that the owner of this machine took on purpose - the SHA-256 of its file -, the number that the machine's line holds with it)}
_taken = {}                                             # {repository UID: (the number of that list, the highest number seen)}: the list that lies in the folder counts by that word
_turns = {}                                             # the folder of a repository -> [the turn among this process's threads, how deep it is taken, the engine's lock of the list's file]


def _after_fork_in_child():
    """A forked child starts with locks of its own: a thread of the parent may have held one at that moment, and a
    turn that the parent has is not the child's."""
    global _list_lock
    _list_lock = threading.RLock()
    _turns.clear()


if hasattr(os, 'register_at_fork'):
    os.register_at_fork(after_in_child = _after_fork_in_child)


@contextlib.contextmanager
def turn(root):
    """ONE WRITER of a sealed-only repository at a time - its TURN: among the threads of this process, and between
    processes by the engine's own lock of the list's file (utils.files: `_cmr.sealed.fpk.lock` in the repository's
    folder - there while the turn is held and removed with it; one that a killed writer left is taken by the next).
    Whoever changes the list reads it INSIDE the turn, from its file (_list_to_write): two writers never write over
    each other's lines. Taken again by the thread that has it, it counts. A writer that waited the engine's lock
    timeout for another one - ONE wait, for the threads and then for the processes: what the first took is not
    waited again - raises TimeoutError before it has done anything. Something under the name of the lock
    that is no plain file (a folder, a link - somebody put it there) refuses at once. A reader takes no turn and
    creates nothing."""
    from .utils import files as _files
    with _list_lock:
        t = _turns.setdefault(_norm(root), [threading.RLock(), 0, None])
    wait, since = float(_files.lock_timeout()), time.monotonic()
    if not t[0].acquire(timeout = min(wait, threading.TIMEOUT_MAX)):
        raise TimeoutError("another thread of this process is still writing the protected repository at '%s': nothing "
                           "of this write was done - try again" % root)
    try:
        if t[1] == 0:
            p, lock = os.path.join(root, LIST_FILE), os.path.join(root, LIST_LOCK)
            try:
                plain = _stat.S_ISREG(os.lstat(lock).st_mode)      # (ONE look at what is under the name - itself, not what a link leads to)
            except FileNotFoundError:
                plain = True
            if not plain:
                raise Refused("'%s' is no plain file (a folder, or a link) under the name of the lock of this "
                              "repository's sealed list: no writer gets a turn while it is there, and nothing is "
                              "written - somebody put it there: remove it" % lock)
            try:
                t[2] = _files._acquire_lock(p, timeout = max(wait - (time.monotonic() - since), 0.0),
                                            what = "the write into the protected repository at '%s'" % root)
            except TimeoutError as e:
                raise TimeoutError('%s - the turn of this repository was not got (the lock of its sealed list: another writer '
                                   'has it, or the lock could not be made - the words in front say which): '
                                   'nothing of this write was done - try again' % e) from None
        t[1] += 1
        try:
            yield
        finally:
            t[1] -= 1
            if t[1] == 0:
                lock, t[2] = t[2], None
                _files._release_lock(os.path.join(root, LIST_FILE), lock)
    finally:
        t[0].release()


def _one_writer(fn):
    """fn(root, ..., row) - a whole repository sealed, written back or listed anew - is one writer among the others.
    The ONE look at the folder's _cmr.yaml is taken here and handed to fn (`row`): where it says a protected
    repository, fn runs inside ONE turn (turn) - a sealed-only one: to its last write of the list; any: no new
    repository key is taken (rekey_begin) in the middle of it."""
    @functools.wraps(fn)
    def held(root, *args, **kwargs):
        row = _row_at(root)
        if row is None or not row.get('block'):
            return fn(root, *args, row = row, **kwargs)
        with turn(root):
            return fn(root, *args, row = row, **kwargs)
    return held


LIST_UNREAD = ("the sealed list of this sealed-only repository ('%s') cannot be read at this moment - "
               "another program has the file for itself, or the drive does not answer. What cannot be read settles "
               "nothing: nothing is written - again in a moment")
MOVE_NO_LIST = 'the sealed list of the sealed-only repository %s is not there or does not open'
UNREAD_MOMENT = 0.25                                    # seconds for which "cannot be read" is kept: a reader of that moment tries once, without patience
_unread = {}                                            # the list's file -> when a read of it failed (the monotonic clock)


def list_look(row, key, look = None):
    """sealed_list() with WHY there is no list: (the list, 'ok'), or (None, why) - 'key': the call holds no key;
    'gone': no file; 'kind': no plain file lies under its name; 'closed': it does not open with the key, is no list
    of this repository, or is older than one that this process saw; 'unread': the file - or its name: nothing says
    then whether a file is there - CANNOT BE READ AT THIS MOMENT. A reader needs no more than "no list for this
    call". A WRITER does: 'unread' settles nothing - it is not "not there" -, and every writer refuses on it before
    it writes anything (list_for_writer): a write of a file, a sealing and a writing back look at the list ONCE
    inside their turn, at their start, and write the list by that look; a move looks before the folder is moved
    (move_turns) and again when it seals the files for their new place (moved)."""
    return _look_at_list(row, key, look)


def list_for_writer(row, key):
    """Inside a writer's turn: (the list as its FILE holds it now - never as this process kept it -, why there is
    none: list_look). A file that is there and cannot be read at this moment REFUSES the writer here: a writer that
    went on would make the list anew, begin its serial again, write by a list of before, or hand on no line. That
    refusal carries `list_unread` (an attribute of the exception): a command that did something for this writer
    before - `protect` puts a block back - undoes it, and the same command a moment later does its work."""
    L, why = _look_at_list(row, key, 'file')
    if why == 'unread':
        e = Refused(LIST_UNREAD % os.path.join(row['root'], LIST_FILE))
        e.list_unread = True                            # (nothing was decided by the list, and this writer wrote nothing)
        raise e
    return L, why


def sealed_list(row, key, look = None):
    """The sealed list of a sealed-only repository opened with its key: {'format', 'repo', 'serial', 'made', 'files':
    {place: sha256 of the sealed bytes}, 'artifacts': {UID: {'meta': place of its _cmeta, 'sha256': of its bytes}}} -
    and, while a holder's write is under way (or after one that was cut), 'was': what the list named before that
    write (_was). None when the call holds no key, when it is not there, is no plain file, does not open, or is older
    than one this process saw (then nothing of the repository counts) - and where its file cannot be read at this
    moment, which is not kept as a list: the next look reads the file again (for a quarter of a second -
    UNREAD_MOMENT - a reader's look tries once, without patience). None has these six meanings, and a caller that
    WRITES must tell the last from the others: list_look says which, list_for_writer refuses on it.
    Kept per its stat and the key. `look`: None - as this process kept it; 'again' - read
    from the file where the kept one was kept YOUNG (its file was written less than YOUNG seconds before: another
    list may have followed it under the same stamp and size), which is what a reader asks before it refuses;
    'file' - read from the file whatever is kept, which is what a writer asks inside its turn."""
    return _look_at_list(row, key, look)[0]


def _unread_now(name, look):
    """Whether a read of the list's file `name` failed less than UNREAD_MOMENT ago - for a reader, whose try is then
    made once, without patience: a writer inside its turn ('file') is always patient."""
    if look == 'file':
        return False
    t = _unread.get(name)
    return t is not None and 0 <= time.monotonic() - t < UNREAD_MOMENT


def _look_at_list(row, key, look):
    """list_look(): the one place that looks at the list's file to OPEN it (list_mark reads the same file, through
    the same _read, for its hash alone). While a NEW repository key is in force and its list is not in its place
    yet (rekey_state: 'in force'), the list as the new key seals it lies in the folder of that work: it is looked
    at there - asked only where the list in place is not there or does not open for the call."""
    p = os.path.join(row['root'], LIST_FILE)
    seen = []
    L, why = _look_at_list_at(row, key, look, p, seen)
    if L is None and key and why in ('closed', 'gone'):
        staged = _rekey_list(row)
        if staged is not None:
            waits = _look_at_list_at(row, key, look, staged)
            if waits[0] is not None:
                return waits
        if _file_stamp(p) not in (None, seen[-1] if seen else None):
            # (another list lies in place than the one that was looked at: the one that waited was put there a moment
            # ago)
            return _look_at_list_at(row, key, look, p)
    return L, why


def _look_at_list_at(row, key, look, p, seen = None):
    """_look_at_list() for ONE file of the list: the one in place, or the one that waits for its place. `seen`: a list
    that is given what this look found under the name (_file_stamp)."""
    if not key:
        return None, 'key'
    try:
        st = os.stat(p)
        if seen is not None:
            seen.append((st.st_mtime_ns, st.st_size, st.st_ino))
    except (FileNotFoundError, NotADirectoryError):
        return None, 'gone'
    except OSError as e:
        if e.errno == errno.ELOOP or getattr(e, 'winerror', None) == 1921:
            return None, 'kind'                          # (a link that leads round in a circle is no plain file, and a moment later it is none either)
        return None, 'unread'                            # (the name cannot be looked at, at this moment: that settles nothing)
    if not _stat.S_ISREG(st.st_mode):
        return None, 'kind'                              # (a folder, a pipe ... under the list's name is no list: never opened)
    ck = (_norm(p), st.st_mtime_ns, st.st_size, fingerprint(key))
    hit = _lists.get(ck)
    if hit is not None and look != 'file' and not (look == 'again' and hit[1]):
        return (hit[0] or None), ('ok' if hit[0] else 'closed')
    opens, S = P(), sodium()
    with _list_lock:
        # (the file is READ and its serial WEIGHED in one step among the threads of this process: a list read outside
        # it can be older than the one that another thread reads, or writes, a moment later - and would count as put
        # back. A thread that waited here for another one's read takes that read: one read of the file serves them
        # all - but not one that asked to see the file ('again': the read that it would take may have been made
        # before it asked; 'file': a writer inside its turn goes by the file alone)
        read = _lists.get(ck)
        if read is not None and read is not hit and look is None:
            return (read[0] or None), ('ok' if read[0] else 'closed')
        # (a read of this file failed a moment ago: the readers of that moment each try ONCE - a patient try lasts an
        # eighth of a second inside this small lock, and the writers of every other repository of the process would
        # wait behind each of them. A file that can be read again is read at once)
        patient = not _unread_now(ck[0], look)
        try:
            raw = _read(p, patient)
        except _NoPlainFile:
            return None, 'kind'
        except OSError:
            # (the file is there and cannot be read at this moment - another program has it for itself -, or it went
            # away: that settles nothing. Nothing is kept under its stamp as a list, and what WAS kept under it is
            # dropped - it was not weighed against the file as it is now: the next look reads the file again)
            _lists.pop(ck, None)
            if len(_unread) > 256:
                _unread.clear()
            _unread[ck[0]] = time.monotonic()
            return None, 'unread'
        _unread.pop(ck[0], None)
        try:
            d = json.loads(opens.unseal(raw, key, place = LIST_PLACE, sodium = S).decode('utf-8'))
            if not isinstance(d, dict) or d.get('format') != LIST_FORMAT or str(d.get('repo') or '').lower() != row['uid'] \
                    or not isinstance(d.get('files'), dict) or not isinstance(d.get('artifacts'), dict):
                d = False
        except Exception:
            d = False
        young = abs(time.time() - st.st_mtime) < YOUNG
        if d:
            # a list from before (put back) is refused: the serial only grows - in a process, and on a machine,
            # which keeps the highest one that it saw (seen_number) - but for the ONE older list that the owner of the
            # machine took on purpose (forget_list_number). Where the machine's line is no number, what it said is
            # not guessed: no list of the repository counts until the line is emptied
            n = int(d.get('serial') or 0)
            seen = _serials.get(row['uid'], 0)
            if row['uid'] in _numbers_kept and _numbers_kept[row['uid']] is None:
                _older[row['uid']] = (n, None)
                _taken.pop(row['uid'], None)
                d = False
            elif n < seen and _taken_on_purpose(row['uid'], raw, seen):
                # (an older list - the ONE that the owner of this machine took on purpose: it counts, and the highest
                # number seen stays as it is: what is written after it goes on above every list that the machine saw)
                _taken[row['uid']] = (n, seen)
                _older.pop(row['uid'], None)
            elif n < seen:
                _older[row['uid']] = (n, seen)
                _taken.pop(row['uid'], None)
                d = False
            else:
                _serials[row['uid']] = n
                _older.pop(row['uid'], None)
                _taken.pop(row['uid'], None)
        else:
            _older.pop(row['uid'], None)                # (what lies there is no list of this key and repository at all: it is not said as an older one)
            _taken.pop(row['uid'], None)
        if len(_lists) > 256:
            _lists.clear()
        _lists[ck] = (d, young)
    return (d or None), ('ok' if d else 'closed')


def _was(L):
    """What a list keeps of a write that is under way, or that was cut: ({place: the hash that the list named there
    before that write - None: a new file}, {UID: the artifact's line before it - None: a new artifact})."""
    w = L.get('was') if isinstance(L, dict) else None
    if not isinstance(w, dict):
        return {}, {}
    f, a = w.get('files'), w.get('artifacts')
    return (f if isinstance(f, dict) else {}), (a if isinstance(a, dict) else {})


def _names_bytes(L, place, digest):
    """Whether the list names these sealed bytes (their sha256) at this place: as the line of the place says - or,
    while a holder's write of that very file is under way, as the line said before it. Both are bytes that a
    holder's call made; nothing else is named."""
    if not L:
        return False
    if L['files'].get(place) == digest:
        return True
    old = _was(L)[0].get(place)
    return old is not None and old == digest


def _listed(row, key, path):
    """Whether the list names a sealed file at the place of `path`. Before "not named" counts, the list is looked at
    again (sealed_list, 'again'): a holder's write may have gone by since this process kept it."""
    place = place_of(row, path)
    L = sealed_list(row, key)
    if L and place in L['files']:
        return True
    L = sealed_list(row, key, 'again')
    return bool(L) and place in L['files']


def _view(row, key, path):
    """How a call that holds key (or none) sees the plain name path inside the protected repository row: 'sealed' (the
    sealed file, opened in memory), 'clear' (the file on the disk as it is) or None (nothing there for it). A sealed
    file wins over a clear one beside it; a sealed-only repository reads no clear file of an artifact and no sealed
    file its list does not name."""
    st = strict(row) or bool(row.get('gone'))           # (a folder that stays locked counts no clear file of an artifact)
    if st and _readable(row, path):
        if path.endswith('.py') and key and os.path.isfile(path + SUFFIX) and in_code_folder(row, path) and _listed(row, key, path):
            return 'sealed'                             # (the code of a category, sealed: vouch_code)
        return 'clear' if os.path.isfile(path) else None
    if key and os.path.isfile(path + SUFFIX):
        if not st or _listed(row, key, path):
            return 'sealed'
        return None
    if os.path.isfile(path) and not st:
        return 'clear'
    return None


def _missing(path):
    return FileNotFoundError(errno.ENOENT, 'not there for this call (a protected repository: sealed and its key not held, '
                             'or a clear file that a sealed-only repository never reads)', path)


def _artifact_folder(row, path):
    """The folder of the artifact a path is in (<category>/<artifact>/...), or None."""
    parts = place_of(row, path).split('/')
    if len(parts) < 3 or parts[0] in CODE_FOLDERS or parts[0].startswith('.'):
        return None
    return os.path.join(row['root'], parts[0], parts[1])


def _meta_of(folder):
    """(the path of an artifact folder's _cmeta, its UID) - (None, None) without one; the UID None when unreadable."""
    for name in ('_cmeta.yaml', '_cmeta.json'):
        p = os.path.join(folder, name)
        if not os.path.isfile(p):
            continue
        try:
            with builtins.open(p, encoding = 'utf-8') as h:
                text = h.read()
            if name.endswith('.json'):
                m = json.loads(text)
            else:
                import yaml
                m = yaml.safe_load(text)
        except Exception:
            return p, None
        return p, _uid_in(m)
    return None, None


def _uid_in(meta):
    """The UID that a meta names (its line `artifact:`), or None."""
    if not isinstance(meta, dict):
        return None
    art = str(meta.get('artifact') or '')
    uid = (art.rpartition(',')[2] if ',' in art else str(meta.get('uid') or art)).strip().lower()
    return uid if re.match(r'^[0-9a-f]{16}$', uid) else None


def _write_list(row, key, L):
    """A sealed list written (its serial one more), sealed with the repository key, put in place by one replace."""
    L = dict(L)
    L['format'], L['repo'] = LIST_FORMAT, row['uid']
    # (one more than the list that the writer read inside its turn - and never a number that this process, or this
    # machine, has seen already: a list that a holder makes ANEW from what the folder holds goes on from there, and
    # is no older list for the machine that made it)
    L['serial'] = max(int(L.get('serial') or 0), _serials.get(row['uid'], 0) or 0) + 1
    L['made'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    data = json.dumps(L, sort_keys = True, separators = (',', ':')).encode('utf-8')
    blob = P().seal(data, key, place = LIST_PLACE, sodium = sodium())
    p = os.path.join(row['root'], LIST_FILE)
    tmp = p + '.tmp-' + os.urandom(4).hex()
    made = False
    try:
        with builtins.open(tmp, 'xb') as h:
            made = True
            h.write(blob)
        _put(tmp, p)
    except BaseException:
        if made:
            _drop(tmp)                                  # (not left behind: it would count as a clear file that waits)
        raise
    with _list_lock:
        # (what this process kept of the list is forgotten: another list may lie under the same stamp and size)
        for ck in [c for c in _lists if c[0] == _norm(p)]:
            del _lists[ck]
        _serials[row['uid']] = max(_serials.get(row['uid'], 0), L['serial'])
    return L


def _still(row):
    """Inside a writer's turn: the folder is looked at again - the writer before this one may have written the
    repository back in clear. Refused where its _cmr.yaml no longer says the sealed-only repository that the write
    began in: nothing is sealed into a repository that is no longer one."""
    now = _row_at(row['root'])
    if now is None or now['uid'] != row['uid'] or not strict(now):
        raise Refused("'%s' is not the sealed-only repository that it was when this write began (its _cmr.yaml says "
                      "otherwise by now, or cannot be read: written back in clear, or changed, while the write waited "
                      "for its turn): nothing written" % row['root'])


def _settled(row, L):
    """A list without what it kept of a write that did not finish (`was`: a writer that was killed between its two
    writes of the list, or whose file could not be put in place) - a copy that the caller may change. For each line
    of such a write, what lies at its place decides: the bytes that the writer meant - its line stands; the bytes of
    before (or, for a new file, nothing) - the line of before comes back; anything else - the line stands as the
    writer wrote it, and status says that other bytes lie there. Both hashes are a holder's own. THE LINE OF AN
    ARTIFACT stands only where the sealed whole of its meta came too: a meta is two files, the clear part is put
    first, and a write that was cut between the two leaves the new clear part beside the whole of before. The line of
    before comes back then (for a new artifact: no line) - the clear part in place is vouched for by nothing, status
    says so, and a sealing writes it again from the whole: what a cut write of a meta left before there were turns.
    A META IS SETTLED WHOLE: where its clear part or its sealed whole cannot be read at this moment, the artifact's
    line AND the line of its sealed whole stay under way together - a whole that was settled alone would read, at
    the next settling, as "the whole came".
    WHAT CANNOT BE READ SETTLES NOTHING: only a place where NOTHING lies counts as empty. Where a file is there and
    cannot be read at this moment (another program has it for itself), the line stays as the writer wrote it AND
    the list keeps what it kept of it (`was`, in the copy that is returned): both versions stay named, the file of
    before is read on, and the next writer that has the turn asks again. A place that never reads keeps its lines
    under way for as long as that lasts: status names such places (`under_way_at` of its list)."""
    files, arts = _was(L)
    meant = L['files']                                   # (the lines as the cut write named them)
    L = dict(L, files = dict(L['files']), artifacts = dict(L['artifacts']))
    L.pop('was', None)
    left = {'files': {}, 'artifacts': {}}                # what stays under way: a file of it cannot be read at this moment
    asked = {}

    def lies(place, suffix = ''):
        # (the hash of what lies at a place - None: nothing lies there; NOT_READ: a file is there and cannot be read.
        # Asked once per settling: every line weighs the same answer)
        p = os.path.join(row['root'], *str(place).split('/')) + suffix
        if p not in asked:
            try:
                asked[p] = hashlib.sha256(_read(p)).hexdigest()
            except (FileNotFoundError, NotADirectoryError):
                asked[p] = None
            except OSError:
                asked[p] = NOT_READ
        return asked[p]

    def whole_of(line):
        # (the place of the sealed whole beside the clear part that a line names)
        return str(line.get('meta') or '').rpartition('/')[0] + '/' + META_SEALED

    waits, held = set(), set()                           # the artifacts that stay under way, and the places of their sealed wholes
    for uid, old in arts.items():
        lines = [x for x in (L['artifacts'].get(uid), old) if isinstance(x, dict)]
        if any(lies(str(x.get('meta') or ''), '') is NOT_READ or lies(whole_of(x), SUFFIX) is NOT_READ for x in lines):
            waits.add(uid)
            held.update(whole_of(x) for x in lines)

    for place, old in files.items():
        now = lies(place, SUFFIX)
        if now is NOT_READ or place in held:
            left['files'][place] = old
            continue
        if now is not None and now == L['files'].get(place):
            continue
        if now == old:
            if old is None:
                L['files'].pop(place, None)
            else:
                L['files'][place] = old
    def whole_came(line):
        # (the sealed whole that this write named beside the clear part: the bytes that the writer meant lie there)
        place = whole_of(line)
        return place not in files or lies(place, SUFFIX) == meant.get(place)

    for uid, old in arts.items():
        new = L['artifacts'].get(uid)
        if uid in waits:
            left['artifacts'][uid] = old if isinstance(old, dict) else None
            continue
        came = isinstance(new, dict) and whole_came(new)
        if came and lies(new.get('meta') or '') == new.get('sha256'):
            continue
        if not isinstance(old, dict):
            if isinstance(new, dict) and (not came or lies(new.get('meta') or '') is None):
                L['artifacts'].pop(uid, None)
        elif (isinstance(new, dict) and not came) or lies(old.get('meta') or '') == old.get('sha256'):
            # (a line that a write TOOK AWAY - the line of another UID at the meta that it wrote - comes back only
            # where the bytes that it vouched for lie there again)
            L['artifacts'][uid] = old
    if left['files'] or left['artifacts']:
        L['was'] = left
    return L


def _list_to_write(row, key):
    """Inside a writer's turn: the list as its FILE holds it now (never as this process kept it), settled (_settled):
    a copy that the writer changes and writes. None: no list that opens with the key. Refused where the file is
    there and cannot be read at this moment (list_for_writer)."""
    L = list_for_writer(row, key)[0]
    return None if L is None else _settled(row, L)


@_one_writer
def write_sealed_list(root, key, asked = None, row = None):
    """The sealed list of a sealed-only repository made from what is there now: every sealed file that opens with the
    key at its place, every artifact's _cmeta as it is - the word of a holder of the key that this IS the repository
    (its first sealing, or after a look at status). `asked`: what the command went by (_as_asked). One writer among
    the others, and `row` its one look at the folder's _cmr.yaml (_one_writer)."""
    _as_asked(row, asked)
    if row is None or not strict(row):
        raise Refused('%s: not a sealed-only protected repository (protected: {sealed_only: yes} in _cmr.yaml)' % root)
    _no_rekey(root, key)
    return _list_of_now(root, row, key)


def _list_of_now(root, row, key, own = None, serial = None):
    """write_sealed_list() for a caller that has looked at the folder's _cmr.yaml already (`row`: that look - the
    file is not read a second time) and holds the turn. `own`: {UID: the line} of the artifacts whose clear part the
    caller wrote itself - vouched for with the bytes that it wrote, not with what the file holds by now. The serial
    goes on from the list of before as its file holds it: one that cannot be read at this moment refuses
    (list_for_writer) - its serial would begin again, and this process would then refuse its own list. `serial`:
    the serial of that list as a caller read it already inside this turn (a sealing looks at the list ONCE, at its
    start: at its end, when every file is sealed, no look is left that could refuse)."""
    code = None
    if serial is None:
        before = list_for_writer(row, key)[0] or {}
        serial = before.get('serial', 0)
        code = before.get(CODE_LIST)                    # (a holder's word for the code: hashes - kept as they are)
    S = sodium()
    files, arts = {}, {}
    for r, dirs, fs in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != '.git' and not (r == root and _rekey_name(d)))
        for f in sorted(fs):
            if not f.endswith(SUFFIX) or f in HIDDEN_FILES:
                continue
            s = os.path.join(r, f)
            place = os.path.relpath(s[:-len(SUFFIX)], root).replace(os.sep, '/')
            with builtins.open(s, 'rb') as h:
                blob = h.read()
            try:
                P().unseal(blob, key, place = place, sodium = S)
            except Exception:
                continue                                # not of this key, or not of this place: never named
            files[place] = hashlib.sha256(blob).hexdigest()
    for cat in sorted(os.listdir(root)):
        cp = os.path.join(root, cat)
        if cat.startswith('.') or cat in CODE_FOLDERS or not os.path.isdir(cp):
            continue
        for art in sorted(os.listdir(cp)):
            ap = os.path.join(cp, art)
            if os.path.isdir(ap):
                mp, uid = _meta_of(ap)
                if mp and uid:
                    arts[uid] = {'meta': place_of(row, mp), 'sha256': _hash_file(mp)}
    arts.update(own or {})
    L = {'serial': serial, 'files': files, 'artifacts': arts}
    if isinstance(code, dict):
        L[CODE_LIST] = code
    return _write_list(row, key, L)


def _name_in_list(root, row, key, L, hashes, own):
    """What a sealing sealed, named in the repository's sealed list `L` (the list as the sealing read it inside its
    turn): the hash of each sealed file that it put in place; the artifacts that these files are in, vouched for
    with their _cmeta as it is now - a sealing puts files in place on the holder's own word for what waits in clear
    (take_clear) -; and, over that, `own`: {UID: the line} of the artifacts whose clear part the sealing wrote
    itself, vouched for with the bytes that it wrote. An artifact that TAKES its folder by that - the list had no
    line of its UID there, or names a meta of the folder under another UID - takes what the list still held under
    the folder (_left_in_folder); what is under way there is not touched. Called at the end of a sealing, and
    where a sealing stops at a file."""
    L = dict(L, files = dict(L['files']), artifacts = dict(L['artifacts']))
    L['files'].update(hashes)
    folders = set(_artifact_folder(row, os.path.join(root, *pl.split('/'))) for pl in hashes)
    lines = {}
    for f in folders - {None}:
        mp, uid = _meta_of(f)
        if mp and uid:
            lines[uid] = {'meta': place_of(row, mp), 'sha256': _hash_file(mp)}
    lines.update(own)
    under_way = _was(L)
    for uid, line in sorted(lines.items()):
        places, uids = _left_in_folder(row, L, uid, line.get('meta'), hashes)
        for p in places:
            if p not in under_way[0]:
                del L['files'][p]
        for u in uids:
            if u not in lines:
                del L['artifacts'][u]
        L['artifacts'][uid] = line
    return _write_list(row, key, L)


def write_sealed(row, key, path, data):
    """data sealed with the repository key into path + .fpk (bound to its place) by one replace - no clear copy on any
    disk. In a sealed-only repository the writer takes its TURN (turn) and THE LIST COMES FIRST (_put_listed). A file
    written into an artifact's folder tells the list nothing of that artifact: an artifact is vouched for where a
    holder's call writes its meta (write_meta), with the bytes that the call wrote."""
    if not key:
        raise PermissionError('%s: a protected repository is written sealed by a holder of its key alone' % path)
    _no_rekey(row['root'], key)                         # (a new repository key is being taken: nothing else is written meanwhile - nor with the key of before after it)
    place = place_of(row, path)
    S = sodium()
    blob = P().seal(data, key, place = place, sodium = S)
    if P().unseal(blob, key, place = place, sodium = S) != data:
        raise Refused('%s did not open back to the same bytes: nothing written' % place)
    if strict(row):
        with turn(row['root']):
            _put_listed(row, key, path, blob)
        return
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok = True)
    tmp = path + SUFFIX + '.tmp-' + os.urandom(4).hex()
    try:
        with builtins.open(tmp, 'xb') as h:
            h.write(blob)
        _no_rekey(row['root'], key)                     # (asked again at the last moment: this writer takes no turn)
        _put(tmp, path + SUFFIX)
    except BaseException:
        _drop(tmp)
        raise
    said = key_of_before_said(row['root'], key)
    if said:
        # (a new key was put in force in that very moment, and its work may have looked at this place already: the
        # caller, who still has the bytes, is told that this write does not count)
        raise Refused('%s was sealed with the key of before while a new one was put in force: write it again - %s' % (place, said))


def _put_listed(row, key, path, blob, clear = None, rekey = False):
    """Inside the writer's turn, a sealed-only repository: the sealed bytes `blob` put at path + .fpk, THE LIST FIRST.
    (1) The list is written: it names the new bytes at the file's place and keeps what it named there until now
    (`was`). (2) The file is put in place by one replace. (3) The list is written without `was`. A reader meets the
    file of before or the new one at any moment, and the list names both meanwhile (_names_bytes): nothing is ever
    put back, and a reader that looks again reads (_opened: LOOKS looks). Where (2) cannot be done, the list is settled
    again at once (_settled); a writer that is KILLED between (1) and (3) leaves the `was` of this one file in the
    list - the bytes of before stay named beside the new ones until the next writer of the repository has its turn
    and settles it. `clear`: None, or - the sealed file is the whole meta of an artifact - (the path of its _cmeta,
    its clear part as bytes, the UID that it names or None): the clear part is put in place with it, before the
    sealed whole, and the list vouches for the artifact with THESE bytes - never with what the file holds a moment
    later - and keeps the line of before in `was` the same way. THE LINE OF A META is the line of the UID that the
    meta names: a line that names a meta of this folder under another UID (the meta of a copy came with the UID of
    what was copied; the folder of an artifact went without the engine, which tells the list nothing) goes with
    this write, kept in `was` like the line of before, and counted like it by a reader and by status until the
    write is settled (_not_vouched_by). AN ARTIFACT THAT TAKES A FOLDER - the list had no line of its UID there, or
    names a meta of the folder under another UID - takes with it what the list still held under the folder
    (_left_in_folder): the lines of files that do not lie there as the list names them. They are forgotten with
    the first write of the list, also where this write is cut: they named bytes that do not lie there, and a cut
    write brings nothing of them back. A place whose earlier write was cut and could not be settled yet (what lies there cannot be
    read) is not written over: this write is refused, and asked again. `rekey`: a step of the work of a new key itself
    (_rekey_late) - every other writer is refused while there is one."""
    place = place_of(row, path)
    if not rekey:
        _no_rekey(row['root'], key)                     # (inside the turn: a new key whose work was cut holds no turn, and nothing is written beside it)
    _still(row)
    L = _list_to_write(row, key)
    if L is None:
        raise PermissionError('%s: this sealed-only repository has no sealed list that opens with the key - a holder '
                              'makes it first (its first sealing, or write_sealed_list)' % place)
    if L.get('open'):
        raise Refused('%s: the sealed list of this sealed-only repository says that a holder wrote it back in clear '
                      '(unprotect): nothing is written sealed into it - cx protection protect seals it again first' % place)
    # (what an earlier write that was cut still has under way - a file of it could not be read when it was settled -
    # stays named beside this write's own. A place that is itself still under way is NOT written over: which of its
    # two versions lies there is not known, and the list keeps ONE line of before per place)
    kept = _was(L)
    if place in kept[0]:
        raise PermissionError('%s: an earlier write of it was cut and is not settled, because what lies there cannot be '
                              'read at this moment (another program has the file for itself?): nothing is written over '
                              'it - the write is asked again' % place)
    # (ONE line names the meta of a folder - the line of the UID that the meta names: the lines that name a meta of
    # this folder under ANOTHER UID go with this write. The meta of a copy came with the UID of what was copied, and
    # is written with its own. And an artifact that takes the folder takes what the list still held under it: the
    # lines of files that do not lie there as the list names them - `stale`)
    stale, others = ([], []) if clear is None or not clear[2] else _left_in_folder(row, L, clear[2], place_of(row, clear[0]), (place,))
    stale = [p for p in stale if p not in kept[0]]      # (a place that is itself still under way keeps its lines)
    under_way = [u for u in ([clear[2]] if clear is not None and clear[2] else []) + others if u in kept[1]]
    if under_way:
        # (the UID that this meta names is the UID of an artifact whose own earlier write is still under way, in
        # this folder or in ANOTHER one: the list keeps ONE line of before per artifact, and this write would take
        # it. A UID that the list names this meta UNDER is weighed too: its line of before would be written over
        # the same way. That is reached: the write of an artifact's meta is cut and cannot be settled, a folder
        # with a clear meta of that UID is put elsewhere, and a holder's sealing vouches for it there - the line of
        # the UID names THIS meta then, and the UID is still under way)
        raise PermissionError('%s: %s (%s) has an earlier write that was cut and is not '
                              'settled, because what lies in its folder cannot be read at this moment (another program '
                              'has the file for itself?): nothing is written - the write is asked again (cx protection '
                              'status --open names the places that are under way)'
                              % (place, 'the artifact that this meta names' if under_way[0] == clear[2] else
                                 'the artifact under whose UID the sealed list names %s'
                                 % ('this meta' if (L['artifacts'].get(under_way[0]) or {}).get('meta') == place_of(row, clear[0])
                                    else 'a meta of this folder'), under_way[0]))
    was = {'files': dict(kept[0]), 'artifacts': dict(kept[1])}
    was['files'][place] = L['files'].get(place)
    if rekey and isinstance(L.get(CODE_LIST), dict) and L['files'].get(place) and L[CODE_LIST].get(place + SUFFIX) == L['files'][place]:
        # (a sealed file of the code that a holder gave their word for: the word goes on for the same content)
        L[CODE_LIST] = dict(L[CODE_LIST], **{place + SUFFIX: hashlib.sha256(blob).hexdigest()})
    L['files'][place] = hashlib.sha256(blob).hexdigest()
    for p in stale:
        del L['files'][p]                               # (forgotten for good: no line of before - a cut write brings nothing of it back)
    if clear is not None and clear[2]:
        old = L['artifacts'].get(clear[2])
        was['artifacts'][clear[2]] = old if isinstance(old, dict) else None
        for u in others:
            was['artifacts'][u] = L['artifacts'].pop(u)   # (a line of before, as the one above: a write that is cut is settled by what lies there)
        L['artifacts'][clear[2]] = {'meta': place_of(row, clear[0]), 'sha256': hashlib.sha256(clear[1]).hexdigest()}
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok = True)
    tmp = tmp_clear = None
    listed = False
    try:
        tmp = path + SUFFIX + '.tmp-' + os.urandom(4).hex()
        with builtins.open(tmp, 'xb') as h:
            h.write(blob)
        if clear is not None:
            tmp_clear = clear[0] + '.tmp-' + os.urandom(4).hex()
            with builtins.open(tmp_clear, 'xb') as h:
                h.write(clear[1])
        L = _write_list(row, key, dict(L, was = was))
        listed = True
        if tmp_clear is not None:
            _put(tmp_clear, clear[0])                   # (the clear part first: a crash never leaves a whole meta in clear)
            tmp_clear = None
        _put(tmp, path + SUFFIX)
        tmp = None
    except BaseException:
        _drop(tmp)
        _drop(tmp_clear)
        if listed:
            # the list names a write that did not come whole: it is settled by what lies in place now - and where
            # even that cannot be written, by the next writer that has the turn
            try:
                _write_list(row, key, _settled(row, L))
            except Exception:
                pass
        raise
    done = {k: v for k, v in L.items() if k != 'was'}
    if kept[0] or kept[1]:
        done['was'] = {'files': dict(kept[0]), 'artifacts': dict(kept[1])}   # (still under way: not this write's to settle)
    try:
        _write_list(row, key, done)
    except OSError:
        # (the file is in place and the list names it: the write is done. What the list could not drop - the line of
        # before of this one file - is settled by the next writer that has the turn)
        pass


def _forget_folder(L, folder):
    """Taken out of the list `L` (a copy that a writer changes, inside its turn): every line under the artifact
    folder at the place `folder` - of its files, and of the artifacts whose meta lies in it, under either name of
    a meta. For a folder that an artifact left, and for one that an artifact arrives at, before its own lines are
    written. What the list keeps of a write that is under way - its lines of before - is not touched."""
    under = folder + '/'
    metas = set(under + n for n in META_NAMES)
    for p in [p for p in L['files'] if p.startswith(under)]:
        del L['files'][p]
    for u in [u for u, a in L['artifacts'].items() if isinstance(a, dict) and a.get('meta') in metas]:
        del L['artifacts'][u]


def _left_in_folder(row, L, uid, meta, brought = ()):
    """What the list `L` still holds under the folder of the meta at the place `meta` when the artifact `uid` gets
    its line there, and that the artifact does not bring: ([the places of files], [UIDs]). Nothing where the
    artifact was there already - the list has a line of this UID in the folder, and of no other: an ordinary write.
    Else the artifact TAKES the folder - it is written anew, copied there, sealed there on a holder's word - and
    another one may have been there whose folder went without the engine (removed by hand, by a sync: that tells
    the list nothing; a holder's delete does - delete_turn): the UIDs of the other lines that name a meta of the
    folder, under either name of a meta; and the places of files under the folder where the bytes that the list
    names do not lie - nothing lies there, or other bytes - but for `brought` (the places that the caller writes
    itself). A file that is there and cannot be read at this moment keeps its line: what cannot be read settles
    nothing."""
    folder = str(meta or '').rpartition('/')[0]
    if not folder:
        return [], []
    metas = set(folder + '/' + n for n in META_NAMES)
    uids = sorted(u for u, a in L['artifacts'].items() if u != uid and isinstance(a, dict) and a.get('meta') in metas)
    old = L['artifacts'].get(uid)
    if not uids and isinstance(old, dict) and old.get('meta') in metas:
        return [], []
    places = []
    for p in sorted(L['files']):
        if not p.startswith(folder + '/') or p in brought:
            continue
        try:
            lies = hashlib.sha256(_read(os.path.join(row['root'], *p.split('/')) + SUFFIX)).hexdigest()
        except (FileNotFoundError, NotADirectoryError):
            lies = None
        except OSError:
            continue
        if lies != L['files'][p]:
            places.append(p)
    return places, uids


@contextlib.contextmanager
def delete_turn(folder):
    """AROUND the deletion of the artifact folder `folder` by a call that holds the key of its sealed-only
    repository: A DELETE TELLS THE LIST, THE LIST FIRST - as a write does it (_put_listed). The writer's turn is
    taken, and (1) the list is written without the lines that it holds under the folder - of its files, and of the
    artifacts whose meta lies in it, under either name of a meta - and keeps them as lines of before (`was`); (2)
    the caller deletes the folder, inside the block; (3) when the block is left, the list is settled by what lies
    in the folder THEN (_settled): nothing - the lines are gone, and what somebody kept of the artifact and puts
    back is named by nothing; a file that could not be deleted - its line is back. A delete that is KILLED between
    (1) and (3) is settled the same way by the next writer that has the turn. From (1) on a reader is told that
    the files of the artifact are not there.
    Yields None where the delete can go on, else WHY NOT - the turn was not had in time; the list is there and
    cannot be read at this moment; the repository is no longer the sealed-only one that it was; an earlier write
    under the folder was cut and is not settled: NOTHING IS DELETED then, and the caller deletes nothing.
    NO TURN is taken, and None is yielded, for a folder outside a sealed-only repository, for a call that does not
    hold the key (a sealed-only repository names nothing to such a call), and for the folder that the repository
    itself is - the delete of a whole repository: its list goes with it, and the lock of the turn is a file of the
    engine in that very folder (a folder with an open file in it is deleted by nobody on Windows). Everywhere else
    the turn is asked first - the delete can be refused for it; then None is yielded, and no list is written, where
    no list opens with the key and where the list holds no line under the folder."""
    row = row_of(folder)
    if row is not None and _norm(folder) + os.sep != row['cmp'] and rekey_state(row['root']):
        # (a new repository key is being taken: no artifact leaves the repository meanwhile - sealed-only or not,
        # with the key or without)
        yield rekey_said(row['root'])
        return
    key = _key(keys() or {}, row) if row is not None and strict(row) else None
    if not key or _norm(folder) + os.sep == row['cmp']:
        yield None
        return
    # (the folder as the system tells names apart: where capitals do not count, a folder that its caller spells in
    # other capitals than the list does is the same folder, and its lines are the lines of this delete)
    under = _place_cmp(place_of(row, folder) + '/')
    metas = set(under + _place_cmp(n) for n in META_NAMES)
    with contextlib.ExitStack() as turns:
        why = L = None
        try:
            turns.enter_context(turn(row['root']))
            _still(row)
            L = _list_to_write(row, key)
            if L is not None:
                kept = _was(L)
                files = {p: h for p, h in L['files'].items() if _place_cmp(p).startswith(under)}
                arts = {u: a for u, a in L['artifacts'].items() if isinstance(a, dict) and _place_cmp(a.get('meta')) in metas}
                waits = sorted([p for p in kept[0] if _place_cmp(p).startswith(under)] +
                               [u for u, old in kept[1].items() if u in arts or (isinstance(old, dict) and _place_cmp(old.get('meta')) in metas)])
                if waits:
                    # (the list keeps ONE line of before per place and per artifact: a delete would take it)
                    raise PermissionError('an earlier write of %s was cut and is not settled, because what lies there '
                                          'cannot be read at this moment (another program has the file for itself?) - '
                                          'the delete is asked again (cx protection status --open names the places that '
                                          'are under way)' % waits[0])
                if files or arts:
                    was = {'files': dict(kept[0]), 'artifacts': dict(kept[1])}
                    was['files'].update(files)
                    was['artifacts'].update(arts)
                    for p in files:
                        del L['files'][p]
                    for u in arts:
                        del L['artifacts'][u]
                    L = _write_list(row, key, dict(L, was = was))
                else:
                    L = None                            # (the list names nothing under the folder: nothing to tell)
        except (ValueError, OSError) as e:
            why, L = str(e), None
        try:
            yield why
        finally:
            if L is not None:
                _full.pop(_norm(folder), None)
                try:
                    _write_list(row, key, _settled(row, L))
                except Exception:
                    # (the folder is gone, or it is not: what the list still keeps as lines of before is settled
                    # by the next writer that has the turn - by what lies there)
                    pass


_meta_seen = {}


def unlisted(cmeta_ref_parts, path = None):
    """Whether an artifact is left out because it is in a sealed-only repository whose sealed list does not vouch for
    it: its UID not named, its _cmeta changed (or moved) since, the list not there or not open for this call."""
    rs = rows()
    if not rs:
        return False
    u = str(cmeta_ref_parts.get('repo_uid') or '').lower()
    r = None
    for x in rs:
        if x.get('strange'):
            # (not as the home registered it: the index knows this folder by its registered UID, and nothing of it
            # counts; the repository that really has the UID that its file names is another row)
            if (x.get('registered') or x['uid']) == u:
                return True
            continue
        if x.get('gone'):
            # (no longer what this machine remembers of it: nothing of it counts, under any UID that the HOME knows
            # it by - _known_by; the UID that its file names by now is no such word)
            if u and u in _known_by(x):
                return True
            continue
        if x['uid'] == u:
            r = x
            break
    if r is None or not strict(r):
        return False
    uid = str(cmeta_ref_parts.get('artifact_uid') or '').lower()
    L = sealed_list(r, key_of(r)) or sealed_list(r, key_of(r), 'again')
    if not L:
        return True
    if path and in_code_folder(r, path):
        # (a category definition is code: no line of an artifact names it. It counts where a holder gave their word
        # for the repository's code and the list names its meta as it lies there - looked at again before it is
        # left out, as below)
        return not code_vouched(r, L, path) and not code_vouched(r, sealed_list(r, key_of(r), 'again'), path)
    if not _not_vouched_by(r, L, uid, path, False):
        return False
    # (before the artifact is left out, its meta and the list are looked at again, from their files: a holder's write
    # may have gone by between the look at the one and the look at the other)
    L = sealed_list(r, key_of(r), 'again')
    return not L or _not_vouched_by(r, L, uid, path, True)


def _not_vouched_by(r, L, uid, path, again):
    """unlisted() for one look at the list `L`: whether L does not vouch for the artifact - its line names another
    folder, or the meta there holds other bytes than the line says (and than it said before a write of that meta
    that is under way; where such a write TOOK the line of this UID away - the meta is written with another UID -,
    the line of before is the line meanwhile). `again`: the meta's bytes are read now, whatever this process kept
    of them."""
    a = L['artifacts'].get(uid)
    old = _was(L)[1].get(uid)
    if not isinstance(a, dict):
        # (no line - and a write that is under way took it away: the meta of a copy came with the UID of what was
        # copied, and is being written with a UID of its own. Until that write is settled the bytes of before lie
        # there, under the UID of before, and the line of before vouches for them - as beside a line that changed)
        if not isinstance(old, dict):
            return True
        a, old = old, None
    meta = os.path.join(r['root'], *str(a.get('meta') or '').split('/'))
    if path and _norm(os.path.dirname(meta)) != _norm(path):
        return True
    try:
        st = os.stat(meta)
    except OSError:
        return True
    ck = _norm(meta)
    seen = _meta_seen.get(ck)
    if again or seen is None or seen[0] != (st.st_mtime_ns, st.st_size):
        try:
            seen = ((st.st_mtime_ns, st.st_size), hashlib.sha256(_read(meta)).hexdigest())
        except OSError:
            return True
        _meta_seen[ck] = seen
    if seen[1] == a.get('sha256'):
        return False
    return not (isinstance(old, dict) and old.get('meta') == a.get('meta') and seen[1] == old.get('sha256'))


class _Sealing(io.BytesIO):
    """What a call writes, kept in memory; sealed and put in place on close (nothing when the block failed)."""

    def __init__(self, row, key, path):
        super().__init__()
        self._w = (row, key, path)
        self._skip = False

    def __exit__(self, t, v, tb):
        if t is not None:
            self._skip = True
        return super().__exit__(t, v, tb)

    def close(self):
        try:
            if not self.closed and not self._skip:
                self._skip = True
                write_sealed(self._w[0], self._w[1], self._w[2], self.getvalue())
        finally:
            super().close()


class _SealingText(io.TextIOWrapper):
    def __exit__(self, t, v, tb):
        if t is not None:
            self.buffer._skip = True
        return super().__exit__(t, v, tb)


class _MetaSealing(io.BytesIO):
    """A _cmeta of a protected repository written by a holder of its key : on close the whole file is sealed
    beside it (_cmeta.sealed.fpk) and the file itself keeps its clear part alone; nothing when the block failed."""

    def __init__(self, row, key, path):
        super().__init__()
        self._w = (row, key, path)
        self._skip = False

    def __exit__(self, t, v, tb):
        if t is not None:
            self._skip = True
        return super().__exit__(t, v, tb)

    def close(self):
        try:
            if not self.closed and not self._skip:
                self._skip = True
                write_meta(self._w[0], self._w[1], self._w[2], self.getvalue())
        finally:
            super().close()


def clear_meta(meta):
    """The clear part of an artifact's meta in a protected repository : what the index needs, nothing more."""
    if not isinstance(meta, dict):
        return meta
    return {k: meta[k] for k in CLEAR_META if k in meta}


def git_attributes(root):
    """Makes sure that git takes a sealed file of the repository at root for bytes - never for text, whose line ends
    a checkout may change and which a diff prints and a merge joins: the line `*.fpk binary` in the file
    .gitattributes at the root (git's own file: never sealed, it travels with the repository). 'made' where the file
    was not there, 'added' where no line of it said so (at its end: nothing else of the file is changed), 'there'
    where a line says it already (what another line of the file says of the same files is not weighed); None where
    the name is taken by what is no plain file (a link, a folder), or the file cannot be read or written - it is left
    as it is, and nothing hangs on it. Asked for every repository that is sealed: whether it is kept in git is not
    looked at."""
    path = os.path.join(root, GIT_ATTRIBUTES)
    tmp = None
    try:
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            st = None
        if st is not None and not _stat.S_ISREG(st.st_mode):
            return None
        data = b''
        if st is not None:
            with builtins.open(path, 'rb') as h:
                data = h.read()
            for line in data.decode('utf-8', 'replace').splitlines():
                words = line.split()
                if words[:1] == ['*' + SUFFIX] and 'binary' in words[1:]:
                    return 'there'
            if not os.access(path, os.W_OK):
                # (a file that may not be written: left as it is - also where a replace asks the folder, not the file)
                return None
        tmp = path + '.tmp-' + os.urandom(4).hex()
        with builtins.open(tmp, 'xb') as h:
            h.write(data + (b'' if not data or data.endswith(b'\n') else b'\n') + GIT_LINE.encode('ascii') + b'\n')
        _put(tmp, path)
        return 'made' if st is None else 'added'
    except OSError:
        _drop(tmp)
        return None


def clear_meta_on_disk(meta_file):
    """The clear part of the meta of an artifact of a protected repository as it lies on the disk - what a call with
    no key reads, and what the index keeps. For the question WHICH artifact a folder holds (the line `artifact:`)
    where the sealed whole does not open for the call: a key handed under the repository's UID that is not its key,
    a sealed meta that the repository's own key does not open. (Where the sealed whole opens, a call reads the line
    from it.) None where the file is in no protected repository, is not there, or is no meta - read as the engine
    reads the meta of an artifact of any repository (utils.files: the same text stream, the same two parsers): a
    file that this reader does not read - a JSON file that starts with a byte-order mark, a file that is no
    UTF-8, a YAML file that only another parser reads - is none."""
    if not rows() or row_of(meta_file) is None:
        return None
    try:
        suffix = os.path.splitext(str(meta_file))[1].lower()
        with builtins.open(meta_file, 'r', encoding = 'utf-8') as h:
            if suffix == '.json':
                m = json.load(h)
            elif suffix in ('.yaml', '.yml'):
                import yaml
                m = yaml.safe_load(h)
            else:
                m = None
    except Exception:
        return None
    return clear_meta(m) if isinstance(m, dict) else None


def index_not_clear(repos, root):
    """How many artifacts of the protected repository at root the index of this home records with more than the clear
    part of their meta. That is the index of a home that knew the repository before it was sealed: it was sealed on
    another machine and came here by a pull or a sync, and what the index holds was written before. Cured by indexing
    the repository again (cx repo reindex <repository>). A count only; 0 when there is nothing to look at."""
    row = _row_at(root)
    folder, ext = getattr(repos, 'index_path', None), getattr(repos, 'index_extension', '.pkl')
    if row is None or not folder or not os.path.isdir(str(folder)):
        return 0
    # (the index knows a folder by its registered UID - in the list of the home whose index this is)
    reg = registered_as(root, str(getattr(repos, 'repos_config_path', '') or '') or None)
    uid, n = str(reg if reg and reg != TWICE else row['uid']).lower(), 0
    for name in sorted(os.listdir(str(folder))):
        # (the records of repositories and of category definitions are not sealed: they stay as they are)
        if not name.endswith(ext) or name in ('repo' + ext, 'category' + ext):
            continue
        data = repos._read_index_file(os.path.join(str(folder), name))
        for record in ((data or {}).get(repos.KEY_INDEX_UIDS) or {}).values():
            if not isinstance(record, dict) or str((record.get('cmeta_ref_parts') or {}).get('repo_uid') or '').lower() != uid:
                continue
            meta = record.get('cmeta')
            if isinstance(meta, dict) and set(meta) - set(CLEAR_META):
                n += 1
    return n


def _meta_sealed(meta_path):
    return os.path.join(os.path.dirname(meta_path), META_SEALED)


def _parse_meta(name, data):
    text = data.decode('utf-8-sig') if isinstance(data, bytes) else data
    if name.endswith('.json'):
        return json.loads(text)
    import yaml
    try:
        loader = yaml.CSafeLoader
    except AttributeError:
        loader = yaml.SafeLoader
    return yaml.load(text, Loader = loader)


def _meta_text(name, meta):
    """The clear part written in the form of its file."""
    if name.endswith('.json'):
        return (json.dumps(meta, indent = 2, ensure_ascii = False) + '\n').encode('utf-8')
    import yaml
    return yaml.safe_dump(meta, sort_keys = False, allow_unicode = True, default_flow_style = False, width = 1000).encode('utf-8')


def _meta_waiting(path):
    """Whether a clear _cmeta holds more than its clear part (written whole in clear since: it waits to be sealed)."""
    try:
        with builtins.open(path, 'rb') as h:
            m = _parse_meta(os.path.basename(path), h.read())
    except Exception:
        return False
    return isinstance(m, dict) and bool(set(m) - set(CLEAR_META))


def _meta_items(root):
    """The _cmeta of every artifact of a repository (category definitions apart)."""
    out = []
    for cat in sorted(os.listdir(root)):
        cp = os.path.join(root, cat)
        if cat.startswith('.') or cat in CODE_FOLDERS or not os.path.isdir(cp):
            continue
        for art in sorted(os.listdir(cp)):
            ap = os.path.join(cp, art)
            if not os.path.isdir(ap):
                continue
            for name in META_NAMES:
                p = os.path.join(ap, name)
                if os.path.isfile(p):
                    out.append(p)
                    break
    return out


def write_meta(row, key, path, data):
    """A whole _cmeta written by a holder of the key: its clear part in the file (put in place first: a crash never
    leaves the whole in clear), the whole file sealed beside it. A sealed-only repository: both in ONE turn of the
    writer, the list first (_put_listed) - the sealed whole named in its list, the artifact vouched for with the
    clear part that THIS call wrote; where the write is refused (no list that opens, a repository that is no longer
    the one it was), neither file is changed."""
    if not key:
        raise PermissionError('%s: the meta of an artifact of a protected repository is written by a holder of its key alone' % path)
    _no_rekey(row['root'], key)
    name = os.path.basename(path)
    try:
        meta = _parse_meta(name, data)
    except Exception as e:
        raise Refused('%s: not a meta that reads (%s): nothing written' % (path, e))
    if not isinstance(meta, dict):
        raise Refused('%s: a meta holds keys (a mapping): nothing written' % path)
    whole = data if isinstance(data, bytes) else data.encode('utf-8')
    part = clear_meta(meta)
    clear = _meta_text(name, part)
    if strict(row):
        ms = _meta_sealed(path)
        place = place_of(row, ms)
        S = sodium()
        blob = P().seal(whole, key, place = place, sodium = S)
        if P().unseal(blob, key, place = place, sodium = S) != whole:
            raise Refused('%s did not open back to the same bytes: nothing written' % place)
        # (a category definition is code: its meta gets no line of an artifact, as before)
        # (and so does a `_cmeta` that lies deeper inside an artifact: the line of an artifact is the meta of its OWN
        # folder - a deeper one is a file of the artifact like any other)
        folder = _artifact_folder(row, path)
        uid = _uid_in(part) if folder and _norm(os.path.dirname(path)) == _norm(folder) else None
        try:
            with turn(row['root']):
                _put_listed(row, key, ms, blob, (path, clear, uid))
        finally:
            _full.pop(_norm(os.path.dirname(path)), None)
        return
    tmp = path + '.tmp-' + os.urandom(4).hex()
    try:
        with builtins.open(tmp, 'xb') as h:
            h.write(clear)
        _put(tmp, path)
    except BaseException:
        _drop(tmp)
        raise
    write_sealed(row, key, _meta_sealed(path), whole)
    _full.pop(_norm(os.path.dirname(path)), None)


def _meta_whole(r, k, path):
    """The whole _cmeta of an artifact whose meta is sealed, opened for a holder of the key: bytes, else None."""
    if not k or os.path.basename(path) not in META_NAMES:
        return None
    ms = _meta_sealed(path)
    if not os.path.isfile(ms + SUFFIX):
        return None
    if strict(r) and not _listed(r, k, ms):
        return None
    return _opened(r, ms, k)


_full = {}                                               # artifact folder -> (looked at, stamp, key fingerprint, meta)


def _full_meta(row, key, folder):
    """The whole meta of an artifact of an open protected repository, parsed once and kept in this process's memory -
    served again only for the same key, looked at again after REFRESH seconds."""
    now = time.monotonic()
    nf, fp = _norm(folder), fingerprint(key)
    hit = _full.get(nf)
    if hit is not None and hit[2] == fp and now - hit[0] < REFRESH:
        return hit[3]
    mp = next((os.path.join(folder, n) for n in META_NAMES if os.path.isfile(os.path.join(folder, n))), None)
    if mp is None:
        return None
    ms = _meta_sealed(mp)
    try:
        st = os.stat(ms + SUFFIX)
        stamp = ('sealed', st.st_mtime_ns, st.st_size)
    except OSError:
        st = os.stat(mp)
        stamp = ('clear', st.st_mtime_ns, st.st_size)
    if hit is not None and hit[2] == fp and hit[1] == stamp:
        m = hit[3]
    elif stamp[0] == 'sealed':
        m = _parse_meta(os.path.basename(mp), _opened(row, ms, key)) if (not strict(row) or _listed(row, key, ms)) else None
    else:
        with builtins.open(mp, 'rb') as h:
            m = _parse_meta(os.path.basename(mp), h.read())
    if not isinstance(m, dict):
        m = None
    if len(_full) > 200000:
        _full.clear()
    _full[nf] = (now, stamp, fp, m)
    return m


def with_full_meta(artifacts):
    """Index records of a find: those of a protected repository whose key this call holds get their whole meta (the
    index keeps the clear part alone). One that does not open keeps what the index says."""
    k = keys()
    if not k or not rows():
        return artifacts
    out = []
    for a in artifacts:
        m = None
        try:
            folder = a.get('path') if isinstance(a, dict) else None
            row = row_of(folder) if folder else None
            key = _key(k, row)
            if key:
                m = _full_meta(row, key, folder)
        except Exception:
            m = None
        if isinstance(m, dict):
            a = dict(a)
            a['cmeta'] = m
        out.append(a)
    return out


def _writer(row, key, path, mode, encoding, errors, newline):
    """A write into a protected repository where it cannot be a clear file: beside a sealed file, anywhere in a
    sealed-only repository, or anywhere in a folder that no longer says what this machine remembers of it (a row's
    'gone': refused for everybody). With the key: sealed in memory on close; without it: refused. (The meta of an
    artifact that a holder writes does not come here: open() hands it to write_meta, whole.)"""
    if (strict(row) or row.get('gone')) and _readable(row, path) and os.path.basename(path) not in ('_cmeta.yaml', '_cmeta.json'):
        return builtins.open(path, mode, encoding = encoding, errors = errors, newline = newline)
    if row.get('gone'):
        raise PermissionError('%s: nothing is written here - the protected repository in %s stays locked - %s'
                              % (path, row['root'], gone_said(row)))
    if not key:
        raise PermissionError('%s: %s is written by a holder of its key alone - nothing in clear'
                              % (path, 'a sealed-only repository' if strict(row) else 'beside a sealed file, a protected repository'))
    if 'a' in mode or '+' in mode:
        raise PermissionError('%s: a sealed file is written whole (mode w or x), never appended to' % path)
    if 'x' in mode and (os.path.exists(path + SUFFIX) or os.path.exists(path)):
        raise FileExistsError(errno.EEXIST, 'there already', path)
    b = _Sealing(row, key, path)
    if 'b' in mode:
        return b
    return _SealingText(b, encoding = encoding or 'utf-8', errors = errors, newline = newline)


def sealed_write(path):
    """Whether a write to path goes through the reader's sealing (the engine's safe_write_file asks)."""
    r = row_of(path)
    if r is not None and r.get('gone'):
        return True                                     # (the sealing refuses it: no call holds the key of such a folder)
    if r is not None and os.path.basename(path) in META_NAMES and (key_of(r) or os.path.isfile(_meta_sealed(path) + SUFFIX)):
        return True
    return r is not None and (strict(r) or os.path.isfile(path + SUFFIX))


###########################################################################################################
# the reader: drop-in names for os / builtins

def isfile(path):
    r, k = _sealed_path(path)
    if r is None:
        return os.path.isfile(path)
    return _view(r, k, path) is not None


def may_run(path):
    """Whether a loader of code may run the file on the disk at `path` (it runs that file itself, never through the
    reader). Always, but in a sealed-only repository and in a folder that stays locked: there a clear file of an
    artifact counts for nobody, whoever put it there - alone or beside a sealed one."""
    r = row_of(path)
    return r is None or not (strict(r) or r.get('gone')) or _readable(r, path)


def exists(path):
    r, k = _sealed_path(path)
    if r is None:
        return os.path.exists(path)
    return os.path.isdir(path) or _view(r, k, path) is not None


isdir = os.path.isdir


def _names(folder, names):
    """A folder's names as a call sees them: sealed files under their plain names where it holds the key, not at
    all where it does not; the repository's key file never."""
    r = row_of(os.path.join(folder, '_')) if names else None
    if r is None:
        return names
    k = key_of(r)
    st = strict(r) or bool(r.get('gone'))               # (a folder that stays locked names no clear file of an artifact, as _view reads none)
    out, seen = [], set()
    for n in names:
        if n in HIDDEN_FILES or n == META_SEALED + SUFFIX:
            continue
        full = os.path.join(folder, n)
        if n.endswith(SUFFIX):
            plain = n[:-len(SUFFIX)]
            if k and (not st or _listed(r, k, os.path.join(folder, plain))) and plain not in seen:
                seen.add(plain)
                out.append(plain)
            continue
        if st and not _readable(r, full) and not os.path.isdir(full):
            continue
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def listdir(path = '.'):
    return _names(path, os.listdir(path))


class _Entry:
    """A DirEntry of a sealed file under its plain name."""

    def __init__(self, entry, name):
        self._e = entry
        self.name = name
        self.path = os.path.join(os.path.dirname(entry.path), name)

    def is_file(self, follow_symlinks = True):
        return True

    def is_dir(self, follow_symlinks = True):
        return False

    def is_symlink(self):
        return False

    def stat(self, follow_symlinks = True):
        return self._e.stat()

    def inode(self):
        return self._e.inode()

    def __fspath__(self):
        return self.path

    def __repr__(self):
        return '<protected DirEntry %r>' % self.name


class _Scan:
    def __init__(self, path):
        self._it = os.scandir(path)
        self._list = None
        self._path = path

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def close(self):
        self._it.close()

    def __iter__(self):
        entries = list(self._it)
        by = {e.name: e for e in entries}
        r = row_of(os.path.join(self._path, '_'))
        k = key_of(r) if r is not None else None
        for n in _names(self._path, [e.name for e in entries]):
            s = by.get(n + SUFFIX)
            if s is not None and (n not in by or _view(r, k, os.path.join(self._path, n)) == 'sealed'):
                yield _Entry(s, n)
            elif n in by:
                yield by[n]


def scandir(path = '.'):
    if row_of(os.path.join(path, '_')) is None:
        return os.scandir(path)
    return _Scan(path)


def walk(top, topdown = True, onerror = None, followlinks = False):
    for root, dirs, files in os.walk(top, topdown = topdown, onerror = onerror, followlinks = followlinks):
        yield root, dirs, _names(root, files)


def glob(pattern, recursive = False):
    found = _glob.glob(pattern, recursive = recursive)
    out = [f for f in found if not f.endswith(SUFFIX) and os.path.basename(f) not in HIDDEN_FILES]
    if rows():
        out = [f for f in out if _globbed(f)]
        have = set(out)
        for f in _glob.glob(pattern + SUFFIX, recursive = recursive):
            plain = f[:-len(SUFFIX)]
            r, k = _sealed_path(plain)
            if k and plain not in have and (not strict(r) or _listed(r, k, plain)):
                have.add(plain)
                out.append(plain)
    return sorted(out) if out != found else found


def _globbed(f):
    """A name glob found on the disk as the call sees it (a clear file of an artifact of a sealed-only repository: not)."""
    r, k = _sealed_path(f)
    return r is None or not strict(r) or os.path.isdir(f) or _readable(r, f)


def read_bytes(path):
    r, k = _sealed_path(path)
    if r is not None:
        whole = _meta_whole(r, k, path)
        if whole is not None:
            return whole
        v = _view(r, k, path)
        if v == 'sealed':
            return _opened(r, path, k)
        if v is None:
            raise _missing(path)
    with builtins.open(path, 'rb') as h:
        return h.read()


def read_text(path, encoding = 'utf-8', errors = 'strict'):
    return read_bytes(path).decode(encoding, errors).replace('\r\n', '\n')


_WRITE = set('wax+')


def open(file, mode = 'r', buffering = -1, encoding = None, errors = None, newline = None, closefd = True, opener = None):
    """builtins.open, which also reads a sealed file of a protected repository in memory for a call that holds its
    key. A write beside a sealed file is refused: a clear copy of it would lie on the disk."""
    if isinstance(file, int) or not isinstance(file, (str, bytes, os.PathLike)):
        return builtins.open(file, mode, buffering, encoding, errors, newline, closefd, opener)
    path = os.fsdecode(file)
    r, k = _sealed_path(path)
    if r is None:
        return builtins.open(file, mode, buffering, encoding, errors, newline, closefd, opener)
    if _WRITE & set(mode):
        if r.get('gone'):
            # (no longer what this machine remembers of it: nothing is written into an artifact of it, by anybody)
            return _writer(r, None, path, mode, encoding, errors, newline)
        if os.path.basename(path) in META_NAMES and (k or os.path.isfile(_meta_sealed(path) + SUFFIX)):
            # the meta of an artifact: written whole by a holder of the key - sealed, its clear part left
            if not k:
                raise PermissionError('%s: the meta of this artifact is sealed: written by a holder of the repository key alone' % path)
            if 'a' in mode or '+' in mode:
                raise PermissionError('%s: a meta is written whole (mode w or x), never appended to' % path)
            b = _MetaSealing(r, k, path)
            return b if 'b' in mode else _SealingText(b, encoding = encoding or 'utf-8', errors = errors, newline = newline)
        if strict(r) or os.path.isfile(path + SUFFIX):
            return _writer(r, k, path, mode, encoding, errors, newline)
        return builtins.open(file, mode, buffering, encoding, errors, newline, closefd, opener)
    whole = _meta_whole(r, k, path)
    if whole is not None:
        return io.BytesIO(whole) if 'b' in mode else io.TextIOWrapper(io.BytesIO(whole), encoding = encoding or 'utf-8', errors = errors, newline = newline)
    v = _view(r, k, path)
    if v == 'clear':
        return builtins.open(file, mode, buffering, encoding, errors, newline, closefd, opener)
    if v is None:
        raise _missing(path)
    data = _opened(r, path, k)
    if 'b' in mode:
        return io.BytesIO(data)
    return io.TextIOWrapper(io.BytesIO(data), encoding = encoding or 'utf-8', errors = errors, newline = newline)


def load(path):
    """A YAML or JSON file (by its name), sealed or not: its content, or None when it is not there."""
    if not isfile(path):
        return None
    text = read_text(path)
    if path.endswith('.json'):
        return json.loads(text)
    import yaml
    try:
        loader = yaml.CSafeLoader
    except AttributeError:
        loader = yaml.SafeLoader
    return yaml.load(text, Loader = loader)


def stat(path):
    r, k = _sealed_path(path)
    if r is not None and not os.path.isdir(path):
        v = _view(r, k, path)
        if v == 'sealed':
            return os.stat(path + SUFFIX)
        if v is None:
            raise _missing(path)
    return os.stat(path)


def getmtime(path):
    return stat(path).st_mtime


def getsize(path):
    r, k = _sealed_path(path)
    if r is not None and not os.path.isdir(path):
        v = _view(r, k, path)
        if v == 'sealed':
            return len(_opened(r, path, k))
        if v is None:
            raise _missing(path)
    return os.path.getsize(path)


###########################################################################################################
# dated records (ck) of any artifact
#
# An entry is a folder ck/<name>. Its name says WHEN IT WAS WRITTEN, in UTC: <YYYYMMDD>[-<HHMM>|-<HHMMSS>][-<tag>]
# (a time is 4 or 6 digits right after the day and a `-` that are a valid hour, minute, second - `x` may follow
# it; anything else is a tag - also digits that are no time of day, and digits after a dot). An entry is never
# changed. A later entry may say, in its marks.yaml, that it CORRECTS an earlier one - it then stands at that
# entry's place in the timeline - or mark an entry, or one record of it, as skipped. marks.yaml, in exactly these
# letters, is the engine's own file of an entry: it is never read as records. The folder of the entries is a name
# inside its artifact (ck_folder).
#
# A read names two moments:
#   as_at     the moment asked about (a date stands for the end of its period);
#   known_at  how much of what was written counts: everything by default (the best values known now for that
#             moment); the moment itself (the word 'as_at') gives what a read at that time gave - never more than
#             what is written at the moment of the read. A read that names none takes the known_at of the run, when
#             its outermost call named one (run_known).
# Its answer says both as they were resolved: given back, they give the same answer whatever was written since.
#
# The rules, per record name of a file:
#   visible   an entry written not later than known_at - an entry named by its day alone counts as written at the
#             END of that day here (nobody can tell when on that day), and nowhere else;
#   in force  a record whose start_date - else the place of its entry - is not later than as_at;
#   who wins  the latest place; at one place the entry written last; inside an entry the latest start_date, then the
#             FIRST record of the file;
#   marks     skip / unskip of an entry or of one record of it (by its uuid or its name): the newest visible mark
#             that is about a record holds - so an unskip of an entry takes back the skips of its records too;
#   open      two values of one variable stand, and nobody who wrote one of them had seen the other (below): the later
#             one is used, the answer names both - and is an error for a strict read;
#   pins      a read may choose an entry for a name by hand; what the rules would have chosen is said;
#   problems  what a read passed over is said (and is an error for a strict read): a file that does not parse in
#             an entry that the read does not go by, a start_date that is no date, marks that do not parse, a
#             correction of nothing, of itself or in a ring, an entry that corrects another and holds no records.
#
# Several people, one variable. A record written by a person (ck_add, ck_fix) says who (`by`), when (`at`, with the
# time zone), which values of the variable stood in front of them (`saw`: the ids of those records) and which words about
# them were there (`knew`, also when it is none). A value that another one names there, or that stands behind one it names, is REPLACED - unless
# somebody said that it is right, and neither of the two knew of the other. What is left stands:
#   - one value, or several that say the same: nothing to decide;
#   - several: the latest is used, and the read says the others (`open`) until a person decides - with a mark `valid`
#     (this one is right: it is used, and what stood beside it then is set aside) or `skip` (this one is wrong: it no
#     longer counts), taken back by `unskip`. A mark is an entry like any other: nothing is removed or written over.
#     A new value whose writer had seen all of them decides as well;
#   - words go by the same rule as values: one takes the place of the words about that record that its writer knew (`knew`),
#     and all that are left count together. Where one of them says right and another one wrong, or where all the values that
#     somebody left standing (`beside`) were said to be wrong too, some of them by people who did not know that word, nobody
#     has decided: the value stands, and where nothing stands beside it, what would stand without it does (or nothing).
# A record without `saw` (an import, an entry made by hand) replaces the earlier records without `saw`, as before
# there were people here; it does not replace what a person wrote - and where it only says again what that person had
# seen and replaced, it is no news and changes nothing. A record that holds from a day of its own (a start_date other
# than the day it was written) is about that time: it is used from there on, with no question - and what a person writes for
# today does not take away what begins later. A read that names no day is as of today where people wrote into the artifact
# and a value of it begins later (where imports alone wrote: everything that is there, as before).
#
# A whole dictionary (a snapshot) goes by the same rules, variable by variable: the copies of one day are put
# together (the latest copy of a variable counts); a copy of a later day stands for the whole. One variable of it that
# a person changes is a mark `set` ({file, name, value, by, at, saw, knew}) - no copy of the whole is written.
#
# A file that an exchange of two copies kept beside another one (version_of) is a second version of that file: the
# variables of all versions count, and where two versions differ in one, that is an open value too - unless the exchange
# knows (_versions.yaml) that one of the two is what both sides had before: then the changed one is used, with no question.

RE_DAY = re.compile(r'^(\d{8})(?:([-.])(.+))?\Z')
RE_ENTRY = re.compile(r'^(\d{8})(?:[-T](\d{6}|\d{4})(?=\Z|[-.Zx]))?Z?(x*)(?:[-.](.+))?\Z')
RE_TAG = re.compile(r'^[A-Za-z0-9](?:[A-Za-z0-9_.-]{0,39}[A-Za-z0-9_-])?\Z')
RE_STAMP = re.compile(r'^(\d{4})-?(\d{2})-?(\d{2})[t _-]?(\d{2})(:?)(\d{2})(?::?(\d{2})(?:[.,]\d+)?)?\s*(z|[+-]\d{2}(?::?\d{2})?)?\Z')
RE_ON_ITS_WAY = re.compile(r'\.tmp-[0-9a-f]{8}\Z')      # a file that a writer has not put in place yet
MARKS = 'marks.yaml'
VERSIONS = '_versions.yaml'                             # what an exchange of two copies knows of the versions it kept
MARK_WORDS = ('corrects', 'skip', 'unskip', 'valid', 'set')
SAID = ('uuid', 'by', 'at', 'saw', 'knew', 'source', 'start_date')      # what a record says about itself, not about the variable
NOW = '99991231235959'
NOTHING = '00010101000000'                              # the moment known of a read that counted no entry: before all of them
AS_AT = 'as_at'                                         # known_at: as it was known at the moment asked about
CK_SAME_SECOND = 1000                                   # how many entries of one second and one tag get a name
RE_VERSION = re.compile(r'^(.+)~(\d{8})-(\d{6})-([0-9a-f]{12})(\.[^.~]+)?\Z')


def version_of(name):
    """(the plain name, the moment YYYYMMDDHHMMSS, the 12 digits) of a file that an exchange kept beside a file of a
    dated entry - `facts~20261230-161000-3f9a12bc45de.yaml` is a version of `facts.yaml` -, or None."""
    m = RE_VERSION.match(name)
    return (m.group(1) + (m.group(5) or ''), m.group(2) + m.group(3), m.group(4)) if m else None


def version_name(name, moment, digits):
    """The name of a version of the file `name` (its plain name) first seen at `moment` (YYYYMMDDHHMMSS, UTC)."""
    stem, ext = os.path.splitext(name)
    return '%s~%s-%s-%s%s' % (stem, moment[:8], moment[8:14], digits, ext)


def digits_of(text, key = None):
    """The 12 digits in the name of a version of a dated file: they say its content (`text`: the bytes, in clear). In a
    protected repository (`key`: its key) they are the same for the same text, and tell nothing to who does not have the key."""
    if not key:
        return hashlib.sha256(text).hexdigest()[:12]
    of_names = hmac.new(key.encode('utf-8'), b'cmeta: the name of a version', hashlib.sha256).digest()
    return hmac.new(of_names, text, hashlib.sha256).hexdigest()[:12]


def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M%S')


def ck_day():
    """Today for a read of dated records that names no day: the LATER of the machine's day and the UTC day. Entries
    are named in UTC - so what was written a moment ago is read in every time zone, and so is an entry that a hand
    named by the machine's day."""
    return max(datetime.date.today().strftime('%Y%m%d'), _utc_now()[:8])


def run_day():
    """The day of the current run for a read of dated records, or None: as_at() - and ck_day() for a run that was
    started with the word today (run_today)."""
    d = as_at()
    return ck_day() if d and run_today() else d


def _named(name):
    """(what entry_of() says of a name, whether the name holds a time of day) - (None, False) when it is no entry."""
    m = RE_DAY.match(name)
    if not m:
        return None, False
    day, t, tag = m.group(1), '', m.group(3) or ''
    f = RE_ENTRY.match(name)
    if f and f.group(2):
        d = f.group(2)
        if int(d[:2]) < 24 and int(d[2:4]) < 60 and (len(d) == 4 or int(d[4:]) < 60):
            t, tag = (d + '00')[:6], f.group(4) or ''
    return {'name': name, 'day': day, 'written': day + (t or '000000'), 'tag': tag}, bool(t)


def entry_of(name):
    """What the name of an entry says: {'name', 'day', 'written' (YYYYMMDDHHMMSS), 'tag'} - None when it is no entry."""
    return _named(name)[0]


def with_time(value):
    """Whether a date as people write it holds a time of day too (what moment() reads finer than a day)."""
    s = str(value).strip().lower()
    return bool(RE_STAMP.match(s)) or not re.search(r'[+:]', s) and len(re.sub(r'[^0-9]', '', s)) in (12, 14)


def moment(value, end = True):
    """YYYYMMDDHHMMSS (UTC) from a moment as people write it: a date as norm_date() takes it (the END of its period, or
    its start with end=False), a date with a time (2026-12-10 13:00, 20261210T130000, 20261210-1300), 'today' (ck_day),
    'now'. A time is UTC, as the names of entries are, unless it says its zone: 2026-12-10T14:00+01:00, ...Z."""
    if value is None or value == '':
        return None
    s = str(value).strip().lower()
    if s == 'now':
        return NOW
    if s == 'today':
        return ck_day() + ('235959' if end else '000000')
    forms = '(YYYYMMDD, YYYYMM, YYYY, today, or a day with a time: YYYYMMDD-HHMM, YYYYMMDD-HHMMSS, 2026-12-10T14:00+01:00)'
    m = RE_STAMP.match(s)
    if m:
        year, month, day, hour, colon, minute, second, zone = m.groups()
        if zone and zone[0] == '-' and len(zone) == 3 and not colon and not second:
            raise ValueError('not a date or a moment: %r - the last two digits can be seconds or a time zone: write %s:00 for the zone %s'
                             % (value, zone, forms))
        t = datetime.datetime(int(year), int(month), int(day), int(hour), int(minute), int(second or (59 if end else 0)))
        if zone and zone != 'z':
            away = datetime.timedelta(hours = int(zone[1:3]), minutes = int(zone[-2:]) if len(zone) > 3 else 0)
            try:
                t = t + away if zone[0] == '-' else t - away
            except OverflowError:
                raise ValueError('not a moment that a calendar holds: %r' % value) from None
        return '%04d%s' % (t.year, t.strftime('%m%d%H%M%S'))
    d = re.sub(r'[^0-9]', '', s)
    if with_time(s):
        datetime.datetime(int(d[:4]), int(d[4:6]), int(d[6:8]), int(d[8:10]), int(d[10:12]), int(d[12:14] or 0))
        return d + ('' if len(d) == 14 else '59' if end else '00')
    try:
        return norm_date(value, end) + ('235959' if end else '000000')
    except ValueError as e:
        if not str(e).startswith('not a date'):
            raise
    raise ValueError('not a date or a moment: %r %s' % (value, forms))


def _start(text):
    """The moment a record holds from, as its start_date says it: what moment() takes (a date is the START of its
    period). None when it says no date at all."""
    try:
        return moment(text, end = False)
    except (ValueError, OverflowError):
        return None


def _real(path):
    """The real place of a path (every link on its way resolved), in the form two places are compared in."""
    real = os.path.realpath(path)
    if real.startswith('\\\\?\\UNC\\'):
        real = '\\\\' + real[8:]
    elif real.startswith('\\\\?\\'):
        real = real[4:]
    return os.path.normcase(real)


def ck_folder(artifact_path, folder = 'ck'):
    """The folder of the dated entries of an artifact: its path - `folder` is a name INSIDE the artifact. An
    absolute path, a drive, a `..`, or a folder whose real place is not inside the artifact's own (a link) is
    refused (Refused) before anything is listed, read or written there: every reader and writer of dated entries
    asks here."""
    name = str(folder if folder not in (None, '') else 'ck')
    parts = name.replace('\\', '/').split('/')
    if name.startswith(('/', '\\')) or os.path.isabs(name) or os.path.splitdrive(name)[0] or ':' in name or '..' in parts \
            or '\x00' in name:
        raise Refused('the folder of dated entries is a name inside its artifact (no path, no drive, no ..): %r' % (folder,))
    base = os.path.join(artifact_path, name)
    home, real = _real(artifact_path), _real(base)
    if real != home and not real.startswith(home.rstrip(os.sep) + os.sep):
        raise Refused('the folder of dated entries %r is reached through a link that leaves its artifact: nothing is '
                      'read or written there' % (folder,))
    return base


# --- one look per call, and what a process keeps of the entries it parsed
#
# ONE PASS: inside `with one_pass():` the reads below list each entry and parse each of its files once - the command
# ck reads the records and the snapshots of an artifact in one look. A pass belongs to the call that opened it, in
# its thread, and ends with it.
#
# THE MEMORY OF A PROCESS: the parsed files of entries that lie IN THE CLEAR are kept between two reads - by path,
# and used again while the file has the size and the modification time (in nanoseconds) that it had; the stamp is
# asked at every use. A file changed less than CK_MEMORY_AGE seconds ago is not kept (on some file systems a stamp
# stands still that long). A file of a protected repository - sealed or not - is never kept and never taken from
# the memory: who may read it is decided per call (_sealed_path() names its repository, asked at every use), and
# everything kept is dropped when the protected repositories of a home are found changed. What is kept is the
# parsed data as bytes: every read gets data of its own, which it may change. Memory only, per process (a forked
# one starts empty), bounded - the file kept first goes first; CMETA_CK_MEMORY=no switches it off.

CK_MEMORY_ENV = 'CMETA_CK_MEMORY'                       # no | off | false | 0: nothing is kept between two reads
CK_MEMORY_FILES = 50000                                 # how many parsed files of entries a process keeps ...
CK_MEMORY_BYTES = 64 * 1000 * 1000                      # ... and how many bytes of their text
CK_MEMORY_AGE = 2.0                                     # seconds since a file changed before it is kept

_EXACT = frozenset([str, int, float, bool, type(None), bytes, datetime.date, datetime.datetime])
_ck_kept = None


class _Pass:
    """What one call listed and parsed of dated entries (one_pass)."""

    def __enter__(self):
        self.before = getattr(_tls, 'ck_pass', None)
        _tls.ck_pass = {'keys': getattr(_tls, 'gen', 0), 'listed': {}, 'files': {}}
        return self

    def __exit__(self, *exc):
        _tls.ck_pass = self.before
        return False


def one_pass():
    """`with one_pass():` - the reads of dated entries that this thread makes inside the block (state, records,
    snapshots, entries, timeline) list each entry and parse each file once: one look at an artifact for one call.
    The pass ends with the block, and at once when the keys of the thread are set anew inside it."""
    return _Pass()


def _pass():
    """The pass that this thread is in, or None - none either once its keys were set anew since the pass began."""
    p = getattr(_tls, 'ck_pass', None)
    return p if p is not None and p['keys'] == getattr(_tls, 'gen', 0) else None


class _Kept:
    """The parsed files of dated entries that ONE process keeps: {path: ((size, mtime in ns), the parsed data as
    bytes)}, in the order kept."""

    def __init__(self):
        self.pid = os.getpid()
        self.lock = threading.Lock()                    # around the table alone - never held while a file is read or parsed
        self.table = {}
        self.bytes = 0
        self.dropped = 0                                # how often everything was dropped: what was read before is not kept after
        self.hits = self.kept = 0


def _ck_parsed():
    """The memory of this process, made at its first use - and anew in a process forked from one that had it."""
    global _ck_kept
    m = _ck_kept
    if m is None or m.pid != os.getpid():
        m = _ck_kept = _Kept()
    return m


def _ck_on():
    return os.environ.get(CK_MEMORY_ENV, '').strip().lower() not in ('no', 'off', 'false', '0')


def ck_memory():
    """What this process keeps of the dated entries it parsed: {'on' (False with CMETA_CK_MEMORY=no), 'files',
    'bytes' (of their text), 'hits' (reads served from the memory), 'kept' (files put into it so far)}."""
    m = _ck_parsed()
    with m.lock:
        return {'on': _ck_on(), 'files': len(m.table), 'bytes': m.bytes, 'hits': m.hits, 'kept': m.kept}


def ck_forget():
    """Every parsed file of a dated entry is dropped from this process's memory - asked by the engine when the
    protected repositories of a home are found changed (one of them may have been protected since), and by tests."""
    m = _ck_kept
    if m is not None and m.pid == os.getpid():
        with m.lock:
            m.table.clear()
            m.bytes = 0
            m.dropped += 1


def _copies_exactly(data):
    """Whether parsed data holds only what comes back from bytes exactly as it was parsed: dictionaries, lists,
    text, numbers, dates. A set does not (its order is not kept): a file that holds one is parsed at every read."""
    todo, seen = [data], set()
    while todo:
        x = todo.pop()
        t = type(x)
        if t in _EXACT:
            continue
        if t not in (dict, list, tuple):
            return False
        if id(x) in seen:
            continue
        seen.add(id(x))
        if t is dict:
            todo.extend(x.keys())
            todo.extend(x.values())
        else:
            todo.extend(x)
    return True


def _as_bytes(data):
    """Parsed data as the bytes kept of it - None for data that would not come back exactly."""
    import pickle
    if not _copies_exactly(data):
        return None
    try:
        return pickle.dumps(data, pickle.HIGHEST_PROTOCOL)
    except Exception:
        return None


def _from_bytes(blob):
    """The parsed data again, made anew: the caller may change it."""
    import pickle
    return pickle.loads(blob)


def _entry_read(path):
    """(what load(path) gives for a file of a dated entry, the bytes kept of it or None). A file of a protected
    repository - _sealed_path() names its row - is read for this call alone: nothing of it is kept or taken from the
    memory, and what the memory held of that path is dropped. A file in the clear is parsed once while it stays the
    same file (path, size, modification time) and the process keeps it."""
    now = time.time_ns()
    m = _ck_parsed()
    dropped = m.dropped
    row, key = _sealed_path(path)
    if row is not None:
        if m.table:
            with m.lock:
                old = m.table.pop(_norm(path), None)
                if old is not None:
                    m.bytes -= old[0][0]
        return load(path), None
    if not _ck_on():
        return load(path), None

    try:
        st = os.stat(path)
    except OSError:
        return load(path), None
    if not _stat.S_ISREG(st.st_mode):
        return load(path), None
    name, stamp = _norm(path), (st.st_size, st.st_mtime_ns)
    with m.lock:
        hit = m.table.get(name)
        if hit is not None and hit[0] != stamp:
            # the file changed: what was kept of it is of no use any more
            m.bytes -= m.table.pop(name)[0][0]
            hit = None
        if hit is not None:
            m.hits += 1
    if hit is not None:
        return _from_bytes(hit[1]), hit[1]

    data = load(path)
    if now - st.st_mtime_ns < CK_MEMORY_AGE * 1e9 or st.st_size > CK_MEMORY_BYTES // 8:
        return data, None
    try:
        after = os.stat(path)
    except OSError:
        return data, None
    if (after.st_size, after.st_mtime_ns) != stamp or _sealed_path(path)[0] is not None:
        return data, None                               # it changed while it was read, or its repository is protected by now
    blob = _as_bytes(data)
    if blob is None:
        return data, None
    with m.lock:
        if m.dropped == dropped:
            old = m.table.pop(name, None)
            if old is not None:
                m.bytes -= old[0][0]
            while m.table and (len(m.table) >= CK_MEMORY_FILES or m.bytes + st.st_size > CK_MEMORY_BYTES):
                m.bytes -= m.table.pop(next(iter(m.table)))[0][0]
            m.table[name] = (stamp, blob)
            m.bytes += st.st_size
            m.kept += 1
    return data, blob


def _just_written(path, read):
    """What read() gives. On Windows a file that was put in its place a moment ago (many write at once, a scanner looks
    at it) cannot be opened for an instant: tried again for up to a second. A file that is older is refused at once."""
    def age():
        try:
            return abs(time.time() - os.stat(path).st_mtime)
        except OSError:
            return 0                                    # (its place is being taken right now)

    delay = 0.001
    while sys.platform == 'win32' and delay < 0.6:
        try:
            return read()
        except PermissionError as e:
            if e.errno != errno.EACCES or age() > 10:
                raise
            time.sleep(delay)
            delay *= 2
    return read()


def _entry_data(path):
    """What load(path) gives for a file of a dated entry, for a caller that may change it: parsed once in a pass
    (one_pass) and, for a file in the clear, once while the process keeps it (_entry_read)."""
    once = _pass()
    if once is not None:
        blob = once['files'].get(path)
        if blob is not None:
            return _from_bytes(blob)
    data, blob = _just_written(path, lambda: _entry_read(path))
    if once is not None:
        if blob is None:
            blob = _as_bytes(data)
        if blob is not None:
            once['files'][path] = blob
    return data


def _entry_folders(base):
    """[(what entry_of() says of its name - and `_seen`, the moment it counts as written for what is visible -, path,
    (files))] of the entries in a folder of dated entries, by name - `files` as entries() says them (a file that a
    writer has not put in place yet is none of them). Listed once in a pass."""
    once = _pass()
    if once is not None and base in once['listed']:
        return once['listed'][base]
    out = []
    if os.path.isdir(base):
        for name in sorted(os.listdir(base)):
            e, timed = _named(name)
            full = os.path.join(base, name)
            if e is None or not os.path.isdir(full):
                continue
            e['_seen'] = e['written'] if timed else e['day'] + '235959'
            files = []
            for root, dirs, fs in walk(full):
                dirs.sort()
                rel = '.' if root == full else os.path.relpath(root, full)      # (the entry's own folder comes first, as it was named)
                for f in sorted(fs):
                    if RE_ON_ITS_WAY.search(f):
                        continue
                    files.append(f if rel == '.' else os.path.join(rel, f).replace(os.sep, '/'))
            out.append((e, full, tuple(files)))
    if once is not None:
        once['listed'][base] = out
    return out


def _why_not(error):
    """Why a file did not parse, in words that hold nothing of what is in it."""
    mark = getattr(error, 'problem_mark', None)
    line = mark.line + 1 if mark is not None else getattr(error, 'lineno', None)
    return 'does not parse (line %d)' % line if line else 'does not parse'


def _parsed(path):
    """(the data of a file of an entry, None) - or (None, why) when it does not parse."""
    import yaml
    try:
        return _entry_data(path), None
    except Refused:
        raise
    except (yaml.YAMLError, ValueError, RecursionError) as e:
        return None, _why_not(e)


def _entry_file(e, f, asked, aside):
    """(the data of a file of a visible entry, None). One that does not parse is an error (Refused, naming the entry
    and the file) where the read goes by its entry for sure: the entry stands not later than the moment asked and no
    skip sets it aside. Elsewhere (None, why) comes back and the read goes on without the file."""
    data, why = _parsed(os.path.join(e['path'], f))
    if why is not None and e['place'] <= asked and not aside:
        raise Refused('%s/%s %s: the read goes by this entry and stops here - mend the file, or set the entry aside '
                      '(a skip)' % (e['name'], f, why))
    return data, why


def _written_over(e):
    """{(a file, its version as version_of() says it or None): the variables whose value there somebody wrote over later}, by
    what an exchange of two copies wrote down (_versions.yaml) beside a file that it kept in two versions. Where that says
    nothing, or cannot be read, the values count and a person is asked: it costs a question, never a value."""
    from .exchange_data import digits_of_values
    out = {}
    try:
        told, why = _parsed(os.path.join(e['path'], VERSIONS))
    except Refused:
        return out
    for f in e['files'] if isinstance(told, dict) else ():
        v = version_of(f) if '~' in f else None
        said_ = told.get(f)                             # (of each version by itself: what somebody wrote there later is not named)
        if not isinstance(said_, dict):
            continue
        gone = set(str(x) for x in said_['over']) if isinstance(said_.get('over'), list) else set()
        if gone:
            path = os.path.join(e['path'], f)
            try:
                digits = digits_of_values(f, read_bytes(path), _sealed_path(path)[1])
            except Exception:                           # (no YAML, not to be opened: said where the file itself is read)
                continue
            out[v[0] if v else f, v] = set(name for name, x in digits.items() if x in gone)
    return out


def _marks(e, problems):
    """The marks of a visible entry (its marks.yaml). One that does not parse is said - the entry then counts as
    holding no mark; so are a file whose name differs from marks.yaml by the case of its letters alone (it is read
    neither as marks nor as records) and a marks.yaml that holds something else than marks (it is no file of
    records)."""
    mine = []
    for f in e['files']:
        if f == MARKS or '~' in f and (version_of(f) or ('',))[0] == MARKS:
            mine.append(f)                              # (two people whose new entries had one name: the marks of both)
        elif f.lower() == MARKS:
            problems.append('%s/%s: the marks of an entry are in %s, in exactly these letters - this file is read neither '
                            'as marks nor as records' % (e['name'], f, MARKS))
    out = []
    for f in sorted(mine, reverse = True):
        data, why = _parsed(os.path.join(e['path'], f))
        if why is not None:
            problems.append('%s/%s %s: the entry counts as holding no mark' % (e['name'], f, why))
            continue
        items = data.get('list') if isinstance(data, dict) else data
        items = items if isinstance(items, list) else []
        got = [m for m in items if isinstance(m, dict) and m.get('mark')
               and (m.get('file') and m.get('name') if m['mark'] == 'set' else m.get('entry'))]
        if data is not None and (not items or any(m not in got or m['mark'] not in MARK_WORDS for m in items)):
            problems.append('%s/%s holds what is no mark: it is the engine\'s own file of an entry and is not read as '
                            'records' % (e['name'], f))
        out.extend(m for m in got if m not in out)
    return out


def _timeline(artifact_path, as_at_date, known_at, folder, extra = None):
    """(the entries visible at known_at with their marks and their place, the moment asked, the moment known,
    problems, the moment known as an answer says it). A read that names no known_at takes the one of the run
    (run_known), as it takes the date of the run. The word as_at is the moment asked - and not more than what is
    written at the moment of the read. The marks of an entry that is not visible are not opened. What an answer
    says, to the second: the moment known when it has passed; else - the default, the word as_at for a day that is
    not over, a moment still to come - the moment of the latest entry that the read counted (NOTHING when it counted
    none): given back, it counts the same entries whatever is written later, and two reads of the same entries say
    the same. extra: an entry that is not written yet (_not_yet), read as if it were there."""
    fine = run_moment()                                 # (a run that asked for a moment of its day)
    if as_at_date not in (None, ''):
        asked = fine if fine and date_handed() and str(as_at_date) == as_at() else moment(as_at_date)
    else:
        asked = fine or moment(run_day()) if as_at() else NOW
    if known_at in (None, ''):
        known_at = run_known()
    now = _utc_now()
    if str(known_at or '').strip().lower() == AS_AT:
        known = min(asked, now)
    else:
        known = moment(known_at) if known_at not in (None, '') else NOW

    vis, problems = [], []
    for named, full, files in _entry_folders(ck_folder(artifact_path, folder)):
        if named['_seen'] > known:
            continue
        e = dict(named, path = full, files = list(files))
        e['marks'] = _marks(e, problems)
        e['_over'] = _written_over(e) if VERSIONS in e['files'] else {}
        e['corrects'] = next((str(m['entry']) for m in e['marks'] if m['mark'] == 'corrects'), None)
        vis.append(e)
    if extra is not None:
        vis.append(extra)
    vis.sort(key = lambda e: (e['written'], e['name']))

    by = {e['name']: e for e in vis}
    for e in vis:
        seen, x = set(), e
        while x['corrects'] and x['corrects'] in by and x['name'] not in seen:
            seen.add(x['name'])
            x = by[x['corrects']]
        said = None
        if x['corrects'] and x['corrects'] not in by:
            said = '%s corrects %s, which is not there' % (x['name'], x['corrects'])
        elif x['corrects']:
            # the way came back to an entry it had passed: a correction of itself, or a ring - each stays at its own place
            ring, y = [x['name']], by[x['corrects']]
            while y['name'] != x['name']:
                ring.append(y['name'])
                y = by[y['corrects']]
            said = '%s corrects itself' % x['name'] if len(ring) == 1 else 'a ring of corrections: %s' % ', '.join(sorted(ring))
        if said and said not in problems:
            problems.append(said)
        e['place'] = x['written']
        e['_fixed'] = () if x['corrects'] in by else _all_corrected(e, by)          # (a ring of corrections corrects nothing)
        if e['corrects'] and not any(_record_file(f, None) for f in e['files']) and not any(m['mark'] == 'set' for m in e['marks']):
            problems.append('%s corrects %s and holds no file of records: it is not whole' % (e['name'], e['corrects']))

    # the moment known as an answer says it: the moment asked when it has passed; for a read that counts whatever is
    # written by now, the moment of the latest entry it counted (NOTHING: it counted none)
    said = known if known < now else max(e['_seen'] for e in vis) if vis else NOTHING
    return vis, asked, known, problems, said


def _all_corrected(e, by):
    """The names of all that an entry corrects: the entry it names, the one that this one corrects, ... to the first."""
    out = []
    while e['corrects']:
        out.append(e['corrects'])
        if e['corrects'] not in by:
            break
        e = by[e['corrects']]
        if e.get('_fixed'):                             # (known already, for most: they are gone through oldest first)
            return tuple(out) + e['_fixed']
    return tuple(out)


def _not_yet(at, marks):
    """An entry of marks as _timeline() makes it, of one that nobody has written."""
    return dict(entry_of('%s-%s' % (at[:8], at[8:])), path = '', files = [], marks = marks, _over = {}, corrects = None, _seen = at)


def moments(artifact_path, as_at_date = None, known_at = None, folder = 'ck'):
    """The two moments of a read as they resolve, to the second: {'as_at', 'known_at'} (_timeline). Given back,
    they give the same read whatever is written later - the limits: an entry whose name says an earlier moment than
    it was made at, one written in the very second of known_at, and a read that counted an entry named later than
    the moment of the read (by a hand, or by the day alone on its own day)."""
    vis, asked, known, problems, said = _timeline(artifact_path, as_at_date, known_at, folder)
    return {'as_at': asked, 'known_at': said}


def entries(artifact_path, as_at_date = None, folder = 'ck', known_at = None):
    """The dated entries of an artifact in the order written: [{'name', 'day', 'tag', 'written', 'place', 'corrects',
    'path', 'files'}] - `files` are the names inside, sealed ones under their plain names (sub-folders as a/b). A date
    (as_at, padded to the end of its period) keeps the entries whose place is not later than it; without one, the
    date of the run (when one is set), else all. known_at keeps the entries written by then."""
    vis, asked, known, problems, said = _timeline(artifact_path, as_at_date, known_at, folder)
    return [{k: v for k, v in e.items() if k != 'marks' and k[:1] != '_'} for e in vis if e['place'] <= asked]


def _ids(x):
    return [str(i) for i in x] if isinstance(x, (list, tuple)) else []


def _skips(vis):
    """The visible marks that are words about records: {(entry, which record): [words, oldest first]} - which: '' (the
    whole entry), 'id:<id>', 'uuid:<uuid>' or 'name:<name>' - and {('', '<id>'): [the `skip` words whose writer left
    that record standing]}. A word carries `_entry` (the entry that holds it), `_turn` (a later one has a larger one),
    `_knew` (the entries of the words that its writer knew; None: it does not say, and `_beside`: the ids that stood there)."""
    marks, turn = {}, 0
    for e in vis:
        for m in e['marks']:
            if m['mark'] in ('skip', 'unskip', 'valid'):
                turn += 1
                which = 'id:%s' % m['id'] if m.get('id') else 'uuid:%s' % m['uuid'] if m.get('uuid') else \
                    'name:%s' % m['name'] if m.get('name') else ''
                w = dict(m, _entry = e['name'], _turn = turn, _knew = frozenset(_ids(m['knew'])) if isinstance(m.get('knew'), list) else None,
                         _beside = frozenset(_ids(m.get('beside'))) if m['mark'] == 'skip' and isinstance(m.get('knew'), list) else frozenset())
                marks.setdefault((str(m['entry']), which), []).append(w)
                for i in w['_beside']:
                    marks.setdefault(('', i), []).append(w)
    return marks


def _after(a, b):
    """Whether the word a takes the place of the word b: its writer knew that one. (Where one of the two does not say
    what its writer knew - a mark made by hand, or before there were people here -, the later one does.)"""
    if a['_knew'] is None or b['_knew'] is None:
        return a['_turn'] > b['_turn']
    return b['_entry'] in a['_knew']


def _words_on(marks, entry, rec = None, rid = None):
    """(every word about an entry, or about this record of it - by its entry, its id, its uuid or its name -, those of
    them that count: no other one took their place), oldest first. Whoever says that one value is wrong, and leaves
    another one standing that they knew was called wrong, takes that word back."""
    if not marks:
        return [], []
    rid = (rid() if callable(rid) else rid) if rec is not None else None
    found = list(marks.get((entry, ''), ()))
    if rec is not None:
        for which in ('id:%s' % rid if rid else None, 'uuid:%s' % rec['uuid'] if rec.get('uuid') else None, 'name:%s' % rec['name'] if rec.get('name') else None):
            found.extend(marks.get((entry, which), ()) if which else ())
    found.sort(key = lambda w: w['_turn'])
    left = marks.get(('', rid), ()) if rid else ()
    return found, [w for w in found if not any(x is not w and _after(x, w) for x in found)
                   and not (w['mark'] == 'skip' and any(x['_knew'] and w['_entry'] in x['_knew'] for x in left))]


def _word_on(marks, entry, rec = None, rid = None):
    """The word that is in force about an entry, or about this record of it: a skip, a valid or an unskip; one with the
    mark 'both' where one person says right and another one wrong; None when nobody said anything."""
    words = _words_on(marks, entry, rec, rid)[1]
    says = {w['mark']: w for w in words}                # (the latest of each)
    if 'skip' in says and 'valid' in says:
        return dict(words[-1], mark = 'both')
    return says.get('skip') or says.get('valid') or says.get('unskip')


def _skipped(marks, entry, rec = None, rid = None):
    """The mark that skips an entry, or this record of it - None when nothing does."""
    best = _word_on(marks, entry, rec, rid)
    return best if best is not None and best['mark'] == 'skip' else None


def _plain(rec):
    return {k: v for k, v in rec.items() if not str(k).startswith('_') and k != 'uuid'}


def keys_as_text(data):
    """Data with every key of a dictionary as text, as JSON writes a key (2026, true, false, null): what a hash is
    made from, and what is printed, where keys of several kinds stand side by side (a year, yes / no beside words)."""
    if isinstance(data, dict):
        return {(k if isinstance(k, str) else 'true' if k is True else 'false' if k is False else 'null' if k is None else str(k)):
                keys_as_text(v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return [keys_as_text(v) for v in data]
    return data


def _record_file(f, file):
    if '~' in f and version_of(f):
        f = version_of(f)[0]
    if f.lower() in (MARKS, VERSIONS) or not f.endswith(('.yaml', '.yml', '.json')) or '/' in f:
        return False
    return not file or f == file or os.path.splitext(f)[0] == file


# what is decided about one variable (the rules are above, with the others)

def _content(rec):
    """What a record says about its variable, as one text to compare: without who said it, when, and where from."""
    return json.dumps(keys_as_text({k: v for k, v in rec.items() if k not in SAID and not str(k).startswith('_')}),
                      sort_keys = True, default = str)


def _numbers(x):
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, dict):
        return {k: _numbers(v) for k, v in x.items()}
    return [_numbers(v) for v in x] if isinstance(x, (list, tuple)) else x


def _says(rec):
    """_content(), to compare two records: 100 and 100.0 say the same."""
    text = _content(rec)
    return _content(_numbers(rec)) if '.0' in text or 'e+' in text else text


def record_id(entry, file, rec):
    """The id of a record of a dated entry: the same in every copy of the repository, another one when anything that
    the record says about its variable is another. `file`: the plain name of the file."""
    said = json.dumps([entry, file, str(rec.get('name') or ''), str(rec.get('uuid') or ''), _content(rec)])
    return hashlib.sha256(said.encode('utf-8')).hexdigest()[:16]


def _candidate(e, f, v, rec, start, i, marks):
    """One record that is in force and may be the value of its variable. v: the version of the file it is from
    (version_of) or None."""
    c = {'rec': rec, 'entry': e, 'file': f, 'v': v, 'start': start, 'i': i, 'said': isinstance(rec.get('saw'), list), '_id': None,
         'over': bool(e.get('_over')) and str(rec.get('name') or rec.get('uuid') or '') in e['_over'].get((f, v), ())}
    c['words'], words = _words_on(marks, e['name'], rec, lambda: _id_of(c))
    c['wrong'], c['rights'] = [[w for w in words if w['mark'] == mark] for mark in ('skip', 'valid')]
    # both: nobody has decided - the record stands, and so does what would stand without it
    c['both'] = bool(c['wrong'] and c['rights'])
    c['skip'] = c['wrong'][-1] if c['wrong'] and not c['both'] else None
    c['right'] = c['rights'][-1] if c['rights'] and not c['both'] else None
    return c


def _id_of(c):
    if c['_id'] is None:
        c['_id'] = record_id(c['entry']['name'], c['file'], c['rec'])
    return c['_id']


def _rank(c):
    # (of the versions of one file the one at the file's own place comes last: an exchange puts the later one there)
    return (c['entry']['place'], c['entry']['written'], c['entry']['name'], (0, c['v'][1] + c['v'][2]) if c['v'] else (1, ''), c['start'], -c['i'])


def _side_by_side(a, b):
    """Whether two records without `saw` were written beside each other: in two versions of one file, or in two
    entries of one moment."""
    if a['entry']['name'] == b['entry']['name']:
        return a['v'] != b['v']
    return (a['entry']['place'], a['entry']['written']) == (b['entry']['place'], b['entry']['written'])


def _own_time(c):
    """The day from which a record holds when it names one of its own - other than the day it was written."""
    if c['rec'].get('start_date') in (None, '') or c['start'][:8] == c['entry']['written'][:8]:
        return None
    return c['start']


def _none_left(rs):
    """Whoever says that a value is wrong leaves the others standing (`beside`). Where people who did not know that word
    took out every one of those, nobody has decided: neither the one word nor the others count (nothing else was said
    about them by somebody who knew it)."""
    out = [c for c in rs if any(w['_beside'] for w in c['wrong'])]
    if not out:
        return
    by_id, open_ = {}, set()
    for c in rs:
        by_id.setdefault(_id_of(c), []).append(c)
    for c in out:
        for w in c['wrong']:
            left = [i for i in w['_beside'] if i in by_id and not any(_after(later, w) for later in by_id[i][0]['words'])]
            if left and all(by_id[i][0]['skip'] for i in w['_beside'] if i in by_id):
                open_.update([_id_of(c)], left)
    for i in open_:
        for c in by_id[i]:
            c['skip'], c['both'] = None, True


def _behind(starts, back):
    """Every record that stands behind one of `starts` (their positions), by the links `back`."""
    met, todo = set(), [x for s in starts for x in back[s]]
    while todo:
        x = todo.pop()
        if x not in met:
            met.add(x)
            todo.extend(back[x])
    return met


def _decide(rs):
    """(the record in force, the others that stand beside it and that nobody has decided on, {position in rs: why it is
    set aside}, the ids of all that stand - None: the one in force and those beside it) of the records of one variable
    - rs in the order of _rank(), at least one of them not skipped."""
    live = [n for n, c in enumerate(rs) if not c['skip']]
    if not any(c['said'] or c['v'] or c['rights'] or c['both'] for c in rs):
        # nobody wrote here but imports and hands: the latest one, as ever
        best = live[-1]
        beside = [n for n in live[:-1] if _side_by_side(rs[n], rs[best])] if len(live) > 1 else []
        return best, [n for n in beside if _says(rs[n]['rec']) != _says(rs[best]['rec'])], {}, None

    # what stands right behind each one
    at, back = {}, []
    for n, c in enumerate(rs):
        at.setdefault(_id_of(c), []).append(n)          # (two versions of a file may hold one and the same record)
    for n, c in enumerate(rs):
        links = set()
        if c['said']:
            # what its writer saw - without a value that begins on a later day: that one takes over then
            till = max(c['start'], c['entry']['written'])
            links = {m for i in c['rec']['saw'] for m in at.get(str(i), ())
                     if not _own_time(rs[m]) or rs[m]['start'] <= till or rs[m]['entry']['name'] in c['entry']['_fixed']}
            if c['entry']['_fixed']:
                # the value that was said to be right, made better: what that word set aside stays aside
                links.update(m for x in rs if x['right'] and x['entry']['name'] in c['entry']['_fixed']
                             for w in x['rights'] for i in _ids(w.get('over')) for m in at.get(i, ()))
        else:
            last = None
            for m in range(n - 1, -1, -1):
                x = rs[m]
                if x['said'] or x['rights'] or _side_by_side(x, c):
                    continue
                if last is not None and not _side_by_side(x, last):
                    break
                last = last or x
                links.add(m)
        back.append(links - {n})
    # {a value that somebody said to be right: [(the entry of the word, what that person had before them)]} - of the words
    # in force, and of those that they took the place of: such a word was said about a value that stood
    right_of = {}
    for m, c in enumerate(rs):
        for w in c['words'] if c['rights'] else ():
            if w['mark'] == 'valid' and w['_knew'] is not None and any(x is w or _after(x, w) for x in c['rights']):
                had = [x for i in _ids(w.get('over')) for x in at.get(i, ())]
                right_of.setdefault(m, []).append((w, set(had) | _behind(had, back)))

    def apart(m, n):
        """The words that say that the value m is right and that know nothing of the record n, nor its writer of them: n
        does not replace m then. (A record of a person that does not say which words were there replaces what it saw.)"""
        knew = rs[n]['rec'].get('knew') if rs[n]['said'] else []
        return [w for w, had in right_of.get(m, ()) if n not in had and w['_entry'] not in _ids(knew)] if isinstance(knew, list) else []

    for m in right_of:
        name, id_ = rs[m]['entry']['name'], _id_of(rs[m])
        for n, x in enumerate(rs):
            fixed = x['entry']['_fixed']
            if m in back[n] and name not in fixed and any(
                    # (not a correction of a value that was said to be right instead of this one, by somebody who knew the word)
                    not any(y['right'] and y['entry']['name'] in fixed and _after(z, w) and id_ in _ids(z.get('over')) for y in (rs if fixed else ()) for z in y['rights'])
                    for w in apart(m, n)):
                back[n].discard(m)

    again = lambda h, seen: not rs[h]['said'] and (_says(rs[h]['rec']), _own_time(rs[h])) in seen
    pairs = lambda ns: {(_says(rs[m]['rec']), x) for m in ns for x in (_own_time(rs[m]), None)}
    names = {c['entry']['name'] for c in rs}
    first = lambda n: (rs[n]['entry']['_fixed'] or (rs[n]['entry']['name'],))[-1]

    def standing(live):
        """(what nothing of `live` replaces, the same without the imports that say nothing new, why one was left out)."""
        covered, why = _behind(live, back), {}
        for n in live:
            # of a file that lies there in two versions: a value that somebody wrote over later, where another one is left
            c = rs[n]
            if c['over'] and not c['rights'] and any(not rs[m]['over'] and rs[m]['file'] == c['file'] and rs[m]['entry']['name'] == c['entry']['name'] for m in live):
                if n not in covered:
                    why[n] = 'somebody wrote over it later'
                covered.add(n)
        after = {}
        for n in live:
            # a correction stands at the place of what it corrects, to the first: whoever came after that one came after it
            fixed = rs[n]['entry']['_fixed']
            if fixed and n not in covered:
                if fixed[-1] not in after:
                    others = [m for m in live if first(m) != fixed[-1]]
                    after[fixed[-1]] = others, {(rs[m]['entry']['name']) for m in _behind(others, back)}
                others, met = after[fixed[-1]]
                known = not names.isdisjoint(fixed)
                if met.intersection(fixed) if known else any(rs[m]['entry']['place'] > rs[n]['entry']['place'] for m in others):
                    # (but for a correction that somebody said to be right, where none of those who came after knew that)
                    if n not in right_of or not all(apart(n, m) for m in others if (
                            any(rs[p]['entry']['name'] in fixed for p in _behind([m], back)) if known else rs[m]['entry']['place'] > rs[n]['entry']['place'])):
                        covered.add(n)
        there = [n for n in live if n not in covered] or live[-1:]
        heads = list(there)
        if len(heads) > 1:
            # an import that says again what a person had seen and replaced
            for g in [n for n in there if rs[n]['said']]:
                old = pairs(m for p in {g} | _behind([g], back) if rs[p]['said'] for i in rs[p]['rec']['saw'] for m in at.get(str(i), ()))
                for h in list(heads):
                    if not rs[h]['rights'] and again(h, old):
                        heads.remove(h)
                        why[h] = 'says again what was replaced'
        return there, heads, why

    there, heads, why = standing(live)
    without = [n for n in live if not rs[n]['both']]
    if len(without) < len(live) and without and len({_says(rs[n]['rec']) for n in heads}) == 1 and any(rs[n]['both'] for n in heads):
        # one value, and nobody has decided whether it is right or wrong: beside it stands what would stand without it
        more = standing(without)
        there, heads = (sorted(set(a) | set(b)) for a, b in zip((there, heads), more))
        why = {n: x for n, x in why.items() if n not in heads}
    stand = [_id_of(rs[n]) for n in there]

    since = lambda n: (_own_time(rs[n]) or rs[n]['entry']['place'], n)
    best = max(heads, key = since)
    right = [n for n in heads if rs[n]['right']]
    if right:
        r = max(right, key = lambda n: rs[n]['right']['_turn'])
        # what each of these words set aside, with all that stands behind it
        aside = [(w, [m for i in _ids(w.get('over')) for m in at.get(i, ())]) for w in rs[r]['rights']]
        aside = [(w, set(ns) | _behind(ns, back)) for w, ns in aside]
        # (a value that begins on a later day than this one, and that was not there when the word was given, takes over on its day)
        if not (_own_time(rs[best]) and since(best)[0][:8] > since(r)[0][:8] and not any(best in ns for w, ns in aside)):
            best = r
            for w, ns in aside:
                old = pairs(ns)
                for h in [h for h in heads if h != r and (h in ns or again(h, old))]:
                    # (not where somebody said the same of that one, and neither knew of the other's word)
                    if all(_after(w, x) for x in rs[h]['rights']):
                        heads.remove(h)
                        why[h] = 'set aside: the other value was said to be right' + (' by %s' % w['by'] if w.get('by') else '')
    mine = _says(rs[best]['rec'])
    # (a value of its own time takes over on its day from what was said before that day, and that is no question)
    begins = (_own_time(rs[best]) or '')[:8]
    beside = [h for h in heads if h != best and _says(rs[h]['rec']) != mine
              and not begins > max(since(h)[0], rs[h]['entry']['written'])[:8]]
    return best, beside, why, stand


def _who(c):
    """How an answer names a record among several: {'id', 'entry', 'file', 'value' (or the 'record'), 'by', 'at'}."""
    e, rec = c['entry'], c['rec']
    out = {'id': _id_of(c), 'entry': e['name'], 'file': version_name(c['file'], c['v'][1], c['v'][2]) if c['v'] else c['file']}
    rest = {k: v for k, v in rec.items() if k not in SAID and k != 'name' and not str(k).startswith('_')}
    out.update({'value': rec['value']} if list(rest) == ['value'] else {'value': None, 'gone': True} if rec.get('gone') is True else {'record': rest})
    for k in ('by', 'source'):
        if rec.get(k):
            out[k] = rec[k]
    w = c['v'][1] if c['v'] else e['written']
    out['at'] = rec.get('at') or ('%s-%s-%sT%s:%s:%sZ' % (w[:4], w[4:6], w[6:8], w[8:10], w[10:12], w[12:14]) if c['v'] or _named(e['name'])[1]
                                  else '%s-%s-%s' % (w[:4], w[4:6], w[6:8]))
    return out


def _others(rs, best, beside, f):
    """What stands beside the record in use, as an answer names it (_who), the latest first. Where that record is the only
    value there is, right for one person and wrong for another: that there would be none, with who said that it is wrong."""
    if beside or not best['both'] or not all(c['both'] for c in rs if not c['skip']):
        return [_who(rs[m]) for m in reversed(beside)]
    words = {w['_entry']: w for c in rs for w in c['wrong'] if c['both']}
    return [dict({'id': '', 'entry': k, 'file': f, 'value': None, 'gone': True, 'at': w.get('at') or k}, **({'by': w['by']} if w.get('by') else {}))
            for k, w in sorted(words.items(), reverse = True)]


def set_open(met):
    """The open values that a call has met so far (None: none), set for this thread. -> what was there before."""
    before = getattr(_tls, 'open', None)
    _tls.open = met
    return before


def open_values(clear = False):
    """The open values that the reads of this call met: [{'artifact': '<category>::<artifact>', 'record':
    '<file>:<variable>', 'used', 'others'}] - each one once, in values that JSON can write. clear: forget them."""
    met = getattr(_tls, 'open', None)
    out = list(met.values()) if met else []
    if clear:
        _tls.open = None
    return out


_no_question = {}                                       # {_look_key(): the state of its files that holds no question}
_nothing_open = {}                                      # the same for one day, learned by reading the records: in the memory of this process alone


def _state_of(artifact_path, folder):
    """(the state of the files of an artifact's dated entries - names, sizes, times -, [the files in clear], whether one is
    sealed) - or None where the artifact has none."""
    base = os.path.join(artifact_path, folder)
    files, state_, sealed = [], [], False
    try:
        for e in os.scandir(base):
            if not RE_DAY.match(e.name) or not e.is_dir():
                continue
            for f in os.scandir(e.path):
                low = f.name.lower()
                if low.endswith(('.yaml', '.yml', '.json', SUFFIX)):
                    s = f.stat()
                    state_.append((e.name, f.name, s.st_mtime_ns, s.st_size))
                    if low.endswith(SUFFIX):
                        sealed = True
                    else:
                        files.append(f)
    except OSError:
        if not os.path.isdir(base):
            return None
        raise
    return hashlib.sha256(json.dumps(sorted(state_)).encode('utf-8', 'replace')).hexdigest()[:16], files, sealed


def _look_key(artifact_path, folder):
    """How an artifact is called where a look at it is kept: 24 digits of its path (a file of them names nothing)."""
    return hashlib.sha256(('%s|%s' % (os.path.normcase(os.path.abspath(artifact_path)), folder)).encode('utf-8', 'surrogatepass')).hexdigest()[:24]


def _remember(table, key, state_):
    if len(table) > 100000:
        table.clear()
    table[key] = state_


def open_of(artifact_path, folder = 'ck'):
    """The values of one artifact that wait for a person's word, as everything stands today: [{'artifact', 'record',
    'used', 'others'}] (state's `open`, without the imports of one moment that differ among themselves)."""
    looked = _state_of(artifact_path, folder)
    if looked is None:
        return []
    before, _tls.open = getattr(_tls, 'open', None), {}
    try:
        with one_pass():
            state(artifact_path, moment(ck_day()), None, None, folder)
        rows = list(_tls.open.values())
    finally:
        _tls.open = before
    if not rows and run_known() in (None, ''):
        _remember(_nothing_open, _look_key(artifact_path, folder), '%s|%s' % (looked[0], ck_day()))
    return rows


def may_wait(artifact_path, folder = 'ck'):
    """A quick look at an artifact: False when none of its values can wait for a person's word - no record of it says
    what its writer saw, and no file of it has a second version; or its records were read (open_of) and held no
    question. The files are looked at, not parsed, and only again when one of them changed; a sealed file is not looked
    into (True)."""
    try:
        looked = _state_of(artifact_path, folder)
    except OSError:
        return True
    if looked is None:
        return False
    state_, files, sealed = looked
    key = _look_key(artifact_path, folder)
    if state_ == _no_question.get(key) or run_known() in (None, '') and _nothing_open.get(key) == '%s|%s' % (state_, ck_day()):
        return False
    if sealed or any('~' in f.name for f in files):
        return True
    for f in files:
        with open(f.path, 'rb') as h:
            text = h.read()
        if b'saw' in text or b'knew' in text:
            return True
    _remember(_no_question, key, state_)
    return False


def look_over(artifact_paths, kept = None, folder = 'ck'):
    """may_wait() over many artifacts, for a process that will ask for them again: what the looks found is kept in memory
    and, with `kept` (a file), for the next process too - digits of the paths and of the state of their files, no name and
    no value. A kept file that is gone or cannot be read costs one full look."""
    if kept and os.path.isfile(kept):
        try:
            with open(kept, encoding = 'utf-8') as h:
                known = json.load(h)
            for k, v in (known.items() if isinstance(known, dict) else ()):
                if isinstance(v, str):
                    _no_question.setdefault(k, v)
        except (OSError, ValueError):
            pass
    before = dict(_no_question)
    for p in artifact_paths:
        may_wait(p, folder)
    if kept and _no_question != before or kept and not os.path.isfile(kept):
        new = '%s.%s.tmp' % (kept, os.urandom(4).hex())
        try:
            with open(new, 'w', encoding = 'utf-8') as h:
                json.dump(_no_question, h)
            os.replace(new, kept)
        except OSError:                                         # (kept for speed alone: a disk that refuses it stops nothing)
            try:
                os.remove(new)
            except OSError:
                pass


def say_open(rows, most = 5, used = True):
    """The open values said to a person at a console: which value is used, what else stands there, and how to decide.
    used: a command has just computed with them (else: they are listed)."""
    def say(line):
        try:
            print(line)
        except UnicodeEncodeError:                      # (a console that does not know the letters of a name: no reason to stop)
            to = getattr(sys.stdout, 'encoding', None) or 'ascii'
            print(line.encode(to, 'backslashreplace').decode(to, 'replace'))
    def text(x):
        v = 'no longer there' if x.get('gone') else x['value'] if 'value' in x else x['record']
        who = str(x.get('by') or x.get('source') or '').split(',')[0]
        return '%s (%s%s)' % (v if isinstance(v, (str, int, float)) else json.dumps(v, default = str), who + ', ' if who else '', x['at'])
    if used:
        say('cMeta warning: %s used here, and nobody has decided yet:'
              % ('a value with another one beside it is' if len(rows) == 1 else '%d values with others beside them are' % len(rows)))
    else:
        say('cMeta info: %d value(s) need a decision - the first one of each line is used until then:' % len(rows))
    for o in rows[:most]:
        category, artifact = o['artifact'].split('::', 1)
        say('  %s %s, %s = %s - also %s' % (category, artifact, o['record'], text(o['used']), ', '.join(text(x) for x in o['others'])))
        say('    the right one: cx %s ck_mark %s --id=%s --right   (%s)'
              % (category, artifact, o['used']['id'], 'or --id=%s' % o['others'][0]['id'] if o['others'][0]['id'] else 'or --wrong'))
    if len(rows) > most:
        say('  ... and %d more' % (len(rows) - most))


def _met_open(path, row):
    met = getattr(_tls, 'open', None)
    if met is None:
        met = _tls.open = {}
    if len(met) < 1000:
        said = dict({'artifact': '::'.join(pathlib.PurePath(path).parts[-2:])}, **row)
        met[(path, row['record'])] = json.loads(json.dumps(keys_as_text(said), default = str))


def _ck_taken(c, f, name = None):
    """How a read says a record (or a snapshot) that a skip took away: {'entry', 'file', 'name', 'by', 'reason'}."""
    out = {'entry': c['entry']['name'], 'file': f}
    if name is not None:
        out['name'] = name
    out['by'] = c['skip']['_entry']
    if c['skip'].get('reason'):
        out['reason'] = str(c['skip']['reason'])
    return out


def state(artifact_path, as_at_date = None, known_at = None, file = None, folder = 'ck', planned = False, strict = False,
          pins = None, heads = None, extra = None):
    """The records of an artifact in force at a moment, by the rules above, with what the read used:
    {'records': [...each with _entry and _file], 'snapshots': {file: {'_entry', 'data', 'kept'}} (as snapshots() gives
    them), 'used': {'<file>:<name>': '<entry>'}, 'alternatives': {...: [{'entry', 'why', 'record'}]}, 'open':
    [{'record': '<file>:<name>', 'used', 'others'}: values that stand beside the one used, and nobody has decided -
    each {'id', 'entry', 'file', 'value' (or 'record'), 'by', 'at'}; the only value there is, called right and wrong:
    the other one is {'id': '', 'gone': True, ...} with who said wrong; the record used carries the others too, as
    `_also`, where a person wrote one of them], 'repeats': [...], 'skipped': [{'entry', 'file', 'name', 'by', 'reason'}: what a skip took that would have
    been in force], 'problems': [...], 'pins': {...}, 'as_at', 'known_at' (both as they resolved, to the second: given
    back, they give this read again), 'hash'} - the hash is of what was used (the records, the snapshots, the pins),
    not of the moments asked: two reads that used the same have the same hash. pins: {'<name>' | '<file>:<name>' |
    '*': '<entry>'} - one that names nothing that is there raises Refused. A file that does not parse (or whose `list`
    holds no records) raises Refused where the read goes by its entry, and is said under problems elsewhere. A strict
    read with open values or problems raises Refused. heads: a dictionary that is filled for a writer - {'<file>:<name>':
    {'stand': [the ids of the records that stand], 'used': the id of the one in force, 'ids': [(entry, id) of every one],
    'says': {id: what it says}, 'place': {id: ...}}}. extra: an entry of marks that is not written yet (_not_yet)."""
    vis, asked, known, problems, said = _timeline(artifact_path, as_at_date, known_at, folder, extra)
    marks = _skips(vis)
    cand, order, later, later_order, repeats, snaps, sets = {}, [], {}, [], [], [], []
    for e in sorted(vis, key = lambda e: (e['place'], e['written'], e['name']), reverse = True):
        aside = _skipped(marks, e['name'])
        whole = []
        if e['place'] <= asked:
            sets.extend((e, i, m) for i, m in enumerate(e['marks']) if m['mark'] == 'set' and _record_file(str(m['file']), file))
        for f in e['files']:
            if not _record_file(f, file):
                continue
            v = version_of(f) if '~' in f else None
            data, why = _entry_file(e, f, asked, aside or heads is not None)       # (a writer goes on past a broken file)
            items = data.get('list') if isinstance(data, dict) else data if isinstance(data, list) else None
            if why is None and items is not None and not isinstance(items, (list, str, dict)):
                why = 'holds no list of records (its list is %s)' % ('a number' if isinstance(items, (int, float)) else 'no list')
                if e['place'] <= asked and not aside and heads is None:
                    raise Refused('%s/%s %s: the read goes by this entry and stops here - mend the file, or set the '
                                  'entry aside (a skip)' % (e['name'], f, why))
            if why is not None:
                problems.append('%s/%s %s: the read went on without it' % (e['name'], f, why))
                continue
            if isinstance(data, dict) and not isinstance(items, list):
                # a whole dictionary: a snapshot, in force by the place of its entry alone
                if e['place'] <= asked:
                    whole.append((v[0] if v else f, v, data))
                continue
            if v:
                f = v[0]                                # (a version of a file: its records are records of that file)

            seen = set()
            for i, rec in enumerate(items or []):
                if not isinstance(rec, dict):
                    continue
                name = str(rec.get('name') or rec.get('uuid') or '')
                if not name:
                    continue
                sd = str(rec.get('start_date') or '')
                start = _start(sd) if sd else e['place']
                if start is None:
                    # no date at all: read as it was before entries had times - held back while the first 8 digits
                    # of the text are later than the day asked, else a record without a start_date - and said
                    digits = re.sub(r'[^0-9]', '', sd)[:8]
                    said = '%s/%s: the start_date of %s is no date (%r)' % (e['name'], f, name, sd[:40])
                    if said not in problems:
                        problems.append(said)
                    if e['place'] <= asked and digits > asked[:8]:
                        lk = (f, name, digits)
                        if planned and lk not in later:
                            later[lk] = dict(rec, _entry = e['name'], _file = f, _planned = True)
                            later_order.append(lk)
                        continue
                    sd, start = '', e['place']
                key = (f, name)
                if start > asked:
                    # planned: never the record in force; listed after the others with planned=True
                    lk = (f, name, start[:8])
                    if planned and sd and lk not in later:
                        later[lk] = dict(rec, _entry = e['name'], _file = f, _planned = True)
                        later_order.append(lk)
                    continue
                if key in seen and (e['name'], f, name) not in repeats:
                    repeats.append((e['name'], f, name))
                seen.add(key)
                if key not in cand:
                    cand[key] = []
                    order.append(key)
                cand[key].append(_candidate(e, f, v, rec, start, i, marks))
        if whole:
            snaps.append((e, aside, whole))
    if asked == NOW:
        asked = _as_of(vis, [c for rs in cand.values() for c in rs], sets, file)
        for key in list(order) if asked != NOW else ():
            for c in cand[key]:
                if c['start'] > asked and planned and c['rec'].get('start_date'):
                    lk = (key[0], key[1], c['start'][:8])
                    if lk not in later:
                        later[lk] = dict(c['rec'], _entry = c['entry']['name'], _file = key[0], _planned = True)
                        later_order.append(lk)
            cand[key] = [c for c in cand[key] if c['start'] <= asked]
            if not cand[key]:
                del cand[key]
                order.remove(key)
    for key, found in _into_dictionaries(cand, {f for e, aside, whole in snaps for f, v, data in whole if set(data) != {'list'}}):
        sets.extend(found)
        order.remove(key)

    records_, used, alts, open_, pinned, taken, met = [], {}, {}, [], {}, [], set()
    pins, by_people = dict(pins or {}), {}

    def choose(label, name, f, rs):
        """The record of one variable that is used (None: every one is skipped), with what is said about the others.
        rs: in the order of _rank()."""
        _none_left(rs)
        live = [c for c in rs if not c['skip']]
        taken.extend(_ck_taken(c, f, name) for c in rs if c['skip'] and (not live or _rank(c) > _rank(live[-1])))
        pin = pins.get(label) or pins.get(name) or pins.get('*')
        got = [n for n, c in enumerate(rs) if c['entry']['name'] == pin] if pin else []
        if got:
            pinned[label] = pin
            met.add(label if pins.get(label) else name if pins.get(name) else '*')
            n, beside, why, stand = got[-1], [], {}, None
        elif pin and (pins.get(label) or pins.get(name)):
            raise Refused('the pinned entry %s holds no record %s in force and known at these moments' % (pin, label))
        elif live:
            n, beside, why, stand = _decide(rs)         # ('*': the entry pins the names it holds, the others follow the rules)
        else:
            return None
        best = rs[n]
        if heads is not None:
            heads[label] = {'stand': stand or [_id_of(rs[m]) for m in [n] + beside], 'ids': [(c['entry']['name'], _id_of(c)) for c in rs],
                            'says': {_id_of(c): _says(c['rec']) for c in rs}, 'place': {_id_of(c): c['entry']['place'] for c in rs},
                            'used': _id_of(best)}
        others = _others(rs, best, beside, f) if stand is not None else [_who(rs[m]) for m in reversed(beside)]
        if others:
            row = {'record': label, 'used': _who(best), 'others': others}
            open_.append(row)
            if stand is not None:
                # (two entries of one moment that hold no word of a person are said by this answer alone, as before)
                by_people[label] = row['others']
                if heads is None:                       # (a writer looks at what stands there: that is no use of it)
                    _met_open(artifact_path, row)
        used[label] = best['entry']['name']
        a = []
        for m, c in enumerate(rs):
            if c is best:
                continue
            ahead = _rank(c) > _rank(best)
            if c['skip']:
                if ahead or c['entry']['place'] == best['entry']['place']:
                    a.append((c, 'skipped by %s%s' % (c['skip']['_entry'], (': ' + str(c['skip']['reason'])) if c['skip'].get('reason') else '')))
            elif m in beside:
                a.append((c, 'says something else, and nobody has decided'))
            elif m in why:
                a.append((c, why[m]))
            elif label in pinned and ahead:
                a.append((c, 'the rules would choose it (pinned away)'))
            elif c['entry']['place'] == best['entry']['place'] and c['entry']['name'] != best['entry']['name']:
                a.append((c, 'written at the same moment, and says the same' if c['entry']['written'] == best['entry']['written']
                          and _says(c['rec']) == _says(best['rec']) else 'corrected by %s' % best['entry']['name'] if best['entry']['corrects']
                          else 'replaced by %s' % best['entry']['name']))
        if a:
            alts[label] = [{'entry': c['entry']['name'], 'record': c['rec'], 'why': said_} for c, said_ in a]
        return best

    for key in order:
        f, name = key
        label = '%s:%s' % (f, name)
        best = choose(label, name, f, sorted(cand[key], key = _rank))
        if best is None:
            continue
        out = dict(best['rec'], _entry = best['entry']['name'], _file = f)
        if best['entry']['corrects']:
            out['_corrects'] = best['entry']['corrects']
        if label in by_people:
            out['_also'] = by_people[label]
        records_.append(out)

    # the snapshots in force - and those that a skip took
    snapshots_, passed = {}, {}
    copies = [(e, aside, v, f, data) for e, aside, whole in reversed(snaps) for f, v, data in whole]
    copies.sort(key = lambda x: (x[0]['place'], x[0]['written'], x[0]['name'], (0, x[2][1] + x[2][2]) if x[2] else (1, '')))
    for f, value in _whole(copies, sets, marks, choose, asked, every = heads is not None).items():
        snapshots_[f] = value
    for e, aside, v, f, data in copies:
        passed[f] = passed.get(f, []) + [{'entry': e, 'skip': aside}] if aside else []
    for f in sorted(passed):
        taken.extend(_ck_taken(c, f) for c in passed[f])

    for what in pins:
        if what not in met:
            raise Refused('the pin %s@%s names nothing that is there: no record of that name in that entry is in force '
                          'and known at these moments' % (what, pins[what]))

    if strict and (open_ or problems):
        said_ = []
        if open_:
            said_.append('values that nobody has decided on: ' + '; '.join(
                '%s in %s' % (o['record'], ' and '.join(sorted(set(x['entry'] for x in [o['used']] + o['others'])))) for o in open_))
        if problems:
            said_.append('problems: ' + '; '.join(problems))
        raise Refused(' - '.join(said_))
    stamp = {'used': used, 'records': [_plain(r) for r in records_], 'pins': pinned}
    if snapshots_:
        stamp['snapshots'] = {f: {'_entry': s['_entry'], 'data': s['data']} for f, s in snapshots_.items()}
    try:
        stamp = json.dumps(stamp, sort_keys = True, default = str)
    except TypeError:
        stamp = json.dumps(keys_as_text(stamp), sort_keys = True, default = str)     # keys of several kinds side by side
    return {'records': records_ + [later[k] for k in sorted(later_order, key = lambda k: (k[2], k[0], k[1]))],
            'snapshots': snapshots_, 'used': used, 'alternatives': alts, 'open': open_,
            'repeats': [{'entry': e, 'record': '%s:%s' % (f, n)} for e, f, n in repeats], 'skipped': taken,
            'problems': problems, 'pins': pinned,
            'as_at': asked, 'known_at': said, 'hash': hashlib.sha256(stamp.encode('utf-8')).hexdigest()[:16]}


def _as_of(vis, found, sets, file):
    """The moment of a read that names none: everything that is there (NOW) - and where a value begins later than today
    in an artifact that people write about, the end of today, or the moment of the latest entry when a clock is ahead:
    given back, it gives the same answer. found: the records read; sets: [(entry, position, mark)] (`set`); file: the
    read was asked for this file alone."""
    today = max([moment(ck_day())] + [e['_seen'] for e in vis])
    starts = [c['start'] for c in found if 'start' in c] + [_start(str(m['start_date'])) or '' for e, i, m in sets if m.get('start_date')]
    if not any(x > today for x in starts):
        return NOW
    people = any(c['said'] for c in found) or any(isinstance(m.get('saw'), list) for e, i, m in sets)
    if not people and file:                             # (the answer is the same for every file of the artifact)
        people = any(isinstance(rec.get('saw'), list) for e in vis for f, rec, i in _held(e))
    return today if people else NOW


def _into_dictionaries(cand, forms):
    """[((file, name), [its records as marks `set`])] of the variables that people alone wrote as records in a file that
    is a whole dictionary in another entry (the copy that they had did not hold that one yet): the same as setting them
    there. cand: {(file, name): [records]}; forms: the files that are whole dictionaries."""
    out = []
    for key in [k for k in cand if k[0] in forms]:
        found = [_as_set(c) for c in cand[key]]
        if all(found):
            out.append((key, found))
    return out


def _as_set(c):
    """(entry, position, mark) of a record that a person wrote about one variable, as the mark `set` that says the same;
    None for any other record."""
    rec = c['rec']
    if not c['said'] or 'value' not in rec or not rec.get('name') or set(rec) - {'name', 'value', 'by', 'at', 'saw', 'knew', 'uuid', 'start_date', 'source'}:
        return None
    return c['entry'], c['i'], dict(rec, mark = 'set', file = c['file'])


def _whole(copies, sets, marks, choose, asked, every = False):
    """{file: {'_entry', 'data', 'kept'}} - the whole dictionaries (snapshots) in force: of each file the latest copy
    not set aside, with the variables that other copies of the same day hold, and those that a person set (_from: {the
    variable: its entry}, for the ones that come from elsewhere). copies: [(entry, its skip, version, file, data)],
    oldest first. sets: [(entry, position, mark)] - the marks `set`. choose: what decides one variable. every: each
    variable goes through choose, also where one copy alone is there (for a writer)."""
    out = {}
    for f in dict.fromkeys([x[3] for x in copies] + [str(m['file']) for e, i, m in reversed(sets)]):
        mine = [x for x in copies if x[3] == f]
        live = [x for x in mine if not x[1]]
        fixed = {x[0]['name']: x[0]['corrects'] for x in live if x[0]['corrects']}
        gone = set()
        for name in fixed:
            # a correction stands for the whole of the copy that it corrects, and of what that one corrects (a ring of
            # corrections corrects nothing)
            way = [name]
            while fixed.get(way[-1]) and fixed[way[-1]] not in way:
                way.append(fixed[way[-1]])
            if not fixed.get(way[-1]):
                gone.update(way[1:])
        live = [x for x in live if x[0]['name'] not in gone]
        by_hand = sorted(((e, i, m) for e, i, m in sets if str(m['file']) == f), key = lambda x: (x[0]['place'], x[0]['written'], x[0]['name'], x[1]))
        if not live and not by_hand:
            continue
        last = live[-1] if live else None
        day = last[0]['place'][:8] if live else None
        near = [x for x in live if x[0]['place'][:8] == day]
        if len(near) < 2 and not by_hand and not every:
            out[f] = {'_entry': last[0]['name'], 'data': last[4], 'kept': len(mine)}
            continue

        names = {str(m['name']) for e, i, m in by_hand}
        data = dict(last[4]) if live else {}
        text = {str(k): k for x in reversed(live) for k in x[4]}               # (a key may be a number: found by its text)
        came = {}
        for name in list(dict.fromkeys([str(k) for x in reversed(near) for k in x[4]] + [str(m['name']) for e, i, m in by_hand])):
            k = text.get(name, name)
            rs = []
            for n, (e, aside, v, f_, d) in enumerate(live if name in names else near):
                if k in d:
                    rs.append(_candidate(e, f, v, {'name': name, 'value': d[k]}, e['place'], 0, marks))
                elif rs and any(c['entry']['place'][:8] != e['place'][:8] for c in rs):
                    # a copy of a later day that no longer holds the variable: it is gone from there on
                    rs.append(_candidate(e, f, v, {'name': name, 'gone': True}, e['place'], 0, marks))
            for e, i, m in by_hand:
                if str(m['name']) == name:
                    rec = {x: y for x, y in m.items() if x not in ('mark', 'file', 'reason')}
                    rec['saw'] = m['saw'] if isinstance(m.get('saw'), list) else []
                    start = _start(str(m['start_date'])) if m.get('start_date') else None
                    rs.append(_candidate(e, f, None, rec, start or e['place'], i, marks))
            rs = [c for c in rs if c['start'] <= asked]
            best = choose('%s:%s' % (f, name), name, f, sorted(rs, key = _rank)) if rs else None
            if best is None or best['rec'].get('gone'):
                data.pop(k, None)
                continue
            data[k] = best['rec'].get('value')
            if not live or best['entry']['name'] != last[0]['name'] or best['v'] != last[2]:
                came[name] = best['entry']['name']
        out[f] = {'_entry': last[0]['name'] if live else by_hand[-1][0]['name'], 'data': data, 'kept': len(mine)}
        if came:
            out[f]['_from'] = came
    return out


def records(artifact_path, as_at_date = None, file = None, folder = 'ck', planned = False, known_at = None, strict = False,
            pins = None):
    """The records of an artifact as of a date: from each YAML file of its dated entries (or only the files named
    `file`), the record in force of each name by the rules above; a record whose start_date is later than the date
    is left out (planned = True keeps them, after the others). Each record carries `_entry` (the folder it came
    from) and `_file`. state() says more: what was used, what was set aside, conflicts, a hash."""
    return state(artifact_path, as_at_date, known_at, file, folder, planned, strict, pins)['records']


def snapshots(artifact_path, as_at_date = None, file = None, folder = 'ck', known_at = None):
    """The snapshots of an artifact as of a date: for each YAML / JSON file name of its dated entries that holds a
    whole dict (not a list of records), the one in force - {file: {'_entry', 'data', 'kept'}} (`kept`: how many dated
    copies of that file there are up to the date; `_from`: the variables that come from another entry of the same day,
    or that a person set, with their entry). An entry marked as skipped is passed over. A file that does not
    parse raises Refused where the read goes by its entry, and is passed over elsewhere (state() says it)."""
    vis, asked, known, problems, said = _timeline(artifact_path, as_at_date, known_at, folder)
    marks = _skips(vis)
    copies, sets, lists = [], [], {}
    for e in sorted(vis, key = lambda e: (e['place'], e['written'], e['name'])):
        if e['place'] > asked:
            continue
        aside = _skipped(marks, e['name'])
        sets.extend((e, i, m) for i, m in enumerate(e['marks']) if m['mark'] == 'set' and _record_file(str(m['file']), file))
        for f in e['files']:
            if not _record_file(f, file):
                continue
            data, why = _entry_file(e, f, asked, aside)
            v = version_of(f) if '~' in f else None
            items = data.get('list') if isinstance(data, dict) else data
            if why is None and isinstance(items, list):
                for i, rec in enumerate(items):
                    if isinstance(rec, dict) and ((_start(str(rec['start_date'])) if rec.get('start_date') else None) or '') <= asked:
                        c = {'entry': e, 'file': v[0] if v else f, 'i': i, 'rec': rec, 'said': isinstance(rec.get('saw'), list)}
                        lists.setdefault((c['file'], str(rec.get('name') or rec.get('uuid') or '')), []).append(c)
            elif why is None and isinstance(data, dict):
                copies.append((e, aside, v, v[0] if v else f, data))
    for key, found in _into_dictionaries(lists, {x[3] for x in copies if set(x[4]) != {'list'}}):
        sets.extend(found)
    if asked == NOW:
        asked = _as_of(vis, [c for rs in lists.values() for c in rs], sets, file)
    copies.sort(key = lambda x: (x[0]['place'], x[0]['written'], x[0]['name'], (0, x[2][1] + x[2][2]) if x[2] else (1, '')))

    def choose(label, name, f, rs):
        _none_left(rs)
        if all(c['skip'] for c in rs):
            return None
        n, beside, why, stand = _decide(rs)
        others = _others(rs, rs[n], beside, f) if stand is not None else []
        if others:
            _met_open(artifact_path, {'record': label, 'used': _who(rs[n]), 'others': others})
        return rs[n]

    return _whole(copies, sets, marks, choose, asked)


def timeline(artifact_path, known_at = None, folder = 'ck', as_at_date = None):
    """The entries as they stand in the timeline, by place (what corrects an entry comes right after it):
    [{'name', 'written', 'place', 'corrects', 'tag', 'files', 'marks'}] - every entry visible at known_at; with a
    date (as_at) those that stand not later than it, and the word as_at for known_at is that moment: the chain as it
    was known then."""
    vis, asked, known, problems, said = _timeline(artifact_path, as_at_date if as_at_date not in (None, '') else 'now', known_at, folder)
    rows = sorted((e for e in vis if e['place'] <= asked), key = lambda e: (e['place'], e['written'], e['name']))
    return [{k: e[k] for k in ('name', 'written', 'place', 'corrects', 'tag', 'files', 'marks')} for e in rows]


def _held(e):
    """[(the plain name of its file, record, its id)] of everything an entry holds: the records of its files, the
    variables of its whole dictionaries, and those that a person set (its marks `set`)."""
    out = []
    for f in e['files']:
        if not _record_file(f, None):
            continue
        data, why = _parsed(os.path.join(e['path'], f))
        v = version_of(f) if '~' in f else None
        items = data.get('list') if isinstance(data, dict) else data
        if isinstance(data, dict) and not isinstance(items, list):
            items = [{'name': str(k), 'value': x} for k, x in data.items()]
        out.extend((v[0] if v else f, rec) for rec in (items if isinstance(items, list) else []) if isinstance(rec, dict))
    out.extend((str(m['file']), {k: x for k, x in m.items() if k not in ('mark', 'file', 'reason')}) for m in e['marks'] if m['mark'] == 'set')
    return [(f, rec, record_id(e['name'], f, rec)) for f, rec in out]


def find_record(artifact_path, rid, folder = 'ck'):
    """(the entry, the plain name of the file, the record) of an id (record_id), or None."""
    vis = _timeline(artifact_path, 'now', NOW, folder)[0]
    return next(((e['name'], f, rec) for e in vis for f, rec, i in _held(e) if i == str(rid)), None)


def mark_changes(artifact_path, mark, folder = 'ck', again = False):
    """Why a mark would change nothing - None when it changes what is read. `mark`: {'mark': 'skip' | 'unskip' |
    'valid', 'entry', 'id', 'uuid' or 'name' (one record of the entry)}. Nothing changes when the entry holds only
    marks, when it holds no record of that id, name or uuid, when what is named is marked so already (again: that is not
    asked), and when nothing of what an unskip names carries a mark."""
    vis, asked, known, problems, said = _timeline(artifact_path, 'now', NOW, folder)      # (everything that is there)
    e = next((x for x in vis if x['name'] == str(mark.get('entry'))), None)
    if e is None:
        return 'the entry is not there: %s' % mark.get('entry')
    marks, held = _skips(vis), _held(e)
    if not held and not any(_record_file(f, None) for f in e['files']):
        return 'the entry %s holds only marks: there is nothing of it to %s' % (e['name'], mark['mark'])
    one = next((k for k in ('id', 'uuid', 'name') if mark.get(k)), None)
    if one:
        held = [x for x in held if str((x[2] if one == 'id' else x[1].get(one)) or '') == str(mark[one])]
        if not held:
            return 'the entry %s holds no record with the %s %s' % (e['name'], one, mark[one])
    words = [] if one else [_word_on(marks, e['name'])]
    words += [_word_on(marks, e['name'], rec, rid) for f, rec, rid in held]
    now = [w['mark'] if w is not None else 'unskip' for w in words]
    if mark['mark'] in ('skip', 'valid') and not again and all(w == mark['mark'] for w in now):
        return '%s of the entry %s %s already (by %s)' % ('that record' if one else 'everything', e['name'],
                                                         'is set aside' if mark['mark'] == 'skip' else 'is said to be right',
                                                         ', '.join(sorted(set(m['_entry'] for m in words))))
    if mark['mark'] == 'unskip' and all(w == 'unskip' for w in now):
        return 'nothing of %s is set aside: there is no skip to take back' % ('that record of the entry ' + e['name'] if one else 'the entry ' + e['name'])
    return None


def _corrects_of(base, entry):
    """The entry that an entry says it corrects (in its marks.yaml), or None."""
    data, why = _parsed(os.path.join(base, entry, MARKS))
    items = data.get('list') if isinstance(data, dict) else data
    if not isinstance(items, list):
        return None
    return next((str(m['entry']) for m in items if isinstance(m, dict) and m.get('mark') == 'corrects' and m.get('entry')), None)


def _starts_of(folder, f):
    """{the name of a record: its start_date} of a file of an entry: what a correction that names none takes over."""
    out = {}
    data, why = _parsed(os.path.join(folder, f))
    items = data.get('list') if isinstance(data, dict) else data
    for rec in items if isinstance(items, list) else []:
        if isinstance(rec, dict) and rec.get('start_date') not in (None, ''):
            name = str(rec.get('name') or rec.get('uuid') or '')
            if name and name not in out and _start(str(rec['start_date'])) is not None:
                out[name] = rec['start_date']
    return out


def _ck_put(target, text):
    """One file of a new entry put in place whole: sealed for a call that holds the key of its repository (no clear
    copy on any disk); else written beside its place - under the name that the writers of a protected repository
    give a file on its way - and put there by one replace. A reader sees the file whole or not at all."""
    row = row_of(target)
    key = key_of(row) if row is not None else None
    if key:
        write_sealed(row, key, target, text.encode('utf-8'))
        return
    tmp = target + '.tmp-' + os.urandom(4).hex()
    try:
        with open(tmp, 'x', encoding = 'utf-8', newline = '\n') as h:
            h.write(text)
        _put(tmp, target)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _free_names(day, time_of_day, tag, day_alone):
    """The names a new entry tries, in this order: the day alone (when asked, for the first entry of a day), the
    moment, then the moment with a counter of three digits - so the order of the names is the order written."""
    end = '-%s' % tag if tag else ''
    if day_alone:
        yield day + end
    stem = '%s-%s%s' % (day, time_of_day, end)
    yield stem
    for n in range(1, CK_SAME_SECOND):
        yield '%s-%03d' % (stem, n)


def ck_write(artifact_path, files, folder = 'ck', tag = None, corrects = None, marks = None, at = None, precision = 'second'):
    """A NEW entry of an artifact, never over one that is there: ck/<the moment written, UTC>[-<tag>]/ with `files`
    ({name: a list of records | a whole dict}) and, when it corrects an entry or carries marks, its marks.yaml -
    written FIRST: an entry that corrects is never seen as a plain new one (one that would correct an entry in a
    ring of corrections is refused). The name is taken by making its folder;
    where a writer of the same second has it, the next one is tried (-001, -002 ...; names that differ by the case
    of their letters alone count as one). Every file is put in place whole. In a protected repository the files are
    written sealed (the call holds the key, else it is refused). A record of a correction that names no start_date
    takes the one of the record it corrects (same file and name); a start_date that is no date is refused.
    precision 'day': the day alone when this is that day's first entry. -> the name of the entry."""
    import yaml
    now = at or _utc_now()
    if not re.match(r'^\d{14}\Z', now):
        raise Refused('the moment of an entry is YYYYMMDDHHMMSS: %r' % at)
    if tag:
        tag = str(tag)
        if not RE_TAG.match(tag):
            raise Refused('the tag of an entry is a short word of letters, digits, - _ . that does not end in a dot: %r' % tag)
        if _named('20000101-' + tag)[1]:
            raise Refused('the tag %r reads as a time of day, and the name of an entry says when it was written: '
                          'choose another word' % tag)
    base = ck_folder(artifact_path, folder)
    names = os.listdir(base) if os.path.isdir(base) else []
    there, taken = set(names), set(n.lower() for n in names)
    all_marks = list(marks or [])
    if corrects:
        if str(corrects) not in there or entry_of(str(corrects)) is None:
            raise Refused('the entry to correct is not there: %s' % corrects)
        all_marks.insert(0, {'mark': 'corrects', 'entry': str(corrects)})
    for m in all_marks:
        if m.get('mark') not in MARK_WORDS:
            raise Refused('a mark is skip, unskip, valid, set or corrects: %r' % m.get('mark'))
        if m['mark'] == 'set':
            if not m.get('name') or not _record_file(str(m.get('file') or ''), None):
                raise Refused('a variable that is set names its file and itself: %r' % m.get('name'))
            continue
        if str(m.get('entry') or '') not in there or entry_of(str(m['entry'])) is None:
            raise Refused('the entry to %s is not there: %s' % ('correct' if m['mark'] == 'corrects' else m['mark'], m.get('entry')))
    if not files and not all_marks:
        raise Refused('an entry with nothing in it is not written')
    corrected = next((str(m['entry']) for m in all_marks if m['mark'] == 'corrects'), None)
    if corrected:
        # an entry that corrects itself, or stands in a ring of corrections (a hand made it), has no place of its
        # own: nothing is put on top of it
        chain, x = [], corrected
        while x is not None and x not in chain:
            chain.append(x)
            x = _corrects_of(base, x) if x in there else None
        if x is not None:
            raise Refused('the entry to correct stands in a ring of corrections (%s): take the ring apart by hand first'
                          % ', '.join(sorted(chain[chain.index(x):])))

    written = {MARKS: {'list': all_marks}} if all_marks else {}
    for f, data in (files or {}).items():
        if f.lower() == MARKS or '/' in f or '\\' in f or not f.endswith(('.yaml', '.yml', '.json')):
            raise Refused('a file of an entry is a YAML or JSON file by its name alone (%s is the engine\'s own): %r' % (MARKS, f))
        if isinstance(data, list):
            starts = _starts_of(os.path.join(base, corrected), f) if corrected else {}
            recs = []
            for rec in data:
                if isinstance(rec, dict):
                    name = str(rec.get('name') or rec.get('uuid') or '')
                    if rec.get('start_date') in (None, '') and name in starts:
                        rec = dict(rec, start_date = starts[name])      # a fix holds from when the record it corrects holds
                    sd = rec.get('start_date')
                    if sd not in (None, ''):
                        try:
                            ok = re.search(r'[0-9]', str(sd)) and moment(str(sd), end = False)
                        except (ValueError, OverflowError):
                            ok = None
                        if not ok:
                            raise Refused('the start_date of the record %s is no date: %r (YYYYMMDD, YYYYMM, YYYY, or a day '
                                          'with a time: YYYYMMDD-HHMM)' % (name, sd))
                recs.append(rec)
            data = {'list': recs}
        written[f] = data

    day = now[:8]
    day_alone = precision == 'day' and not any((entry_of(n) or {}).get('day') == day for n in names)
    os.makedirs(base, exist_ok = True)
    final = full = None
    for name in _free_names(day, now[8:], tag, day_alone):
        if name.lower() in taken:
            continue
        try:
            os.mkdir(os.path.join(base, name))          # the name is TAKEN here: of two writers at once, one gets it
        except FileExistsError:
            continue
        final, full = name, os.path.join(base, name)
        break
    if full is None:
        raise Refused('no name is free for one more entry of the second %s-%s%s' % (day, now[8:], (' with the tag ' + tag) if tag else ''))

    try:
        for f, data in written.items():
            text = json.dumps(data, indent = 2, ensure_ascii = False) + '\n' if f.endswith('.json') else \
                yaml.safe_dump(data, sort_keys = False, allow_unicode = True, default_flow_style = False, width = 1000)
            _ck_put(os.path.join(full, f), text)
    except BaseException:
        # nothing half written stays: an entry is there whole or not at all
        try:
            for n in os.listdir(full):
                os.remove(os.path.join(full, n))
            os.rmdir(full)
        except OSError:
            pass
        raise
    return final


def _said_at(moment):
    """A moment (YYYYMMDDHHMMSS, UTC) as a person's clock here shows it, with its time zone."""
    m = datetime.datetime.strptime(moment, '%Y%m%d%H%M%S').replace(tzinfo = datetime.timezone.utc)
    return m.astimezone().isoformat(timespec = 'seconds')


def ck_file(artifact_path, file, folder = 'ck', corrects = None):
    """The file of the dated entries that `file` names, with its ending: a name without one means the file that is there
    (of the entry `corrects`, else of the newest entry that has one), and <file>.yaml where there is none. Refused: a
    correction of an entry that does not hold this file."""
    file, ends = str(file), ('.yaml', '.yml', '.json')
    names = [file] if file.endswith(ends) else [file + x for x in ends]
    vis = _timeline(artifact_path, 'now', NOW, folder)[0]
    fixed = [e for e in vis if e['name'] == str(corrects)] if corrects else []
    # (an entry that sets one variable of a whole dictionary names the file of it in its mark)
    files_of = lambda e: [f for f in e['files'] if _record_file(f, None) and '~' not in f] + [str(m['file']) for m in e['marks'] if m['mark'] == 'set']
    for e in fixed or vis[::-1]:
        for f in names:
            if f in files_of(e):
                return f
    held = sorted(set(f for e in fixed for f in files_of(e)))
    if held and not any(f.lower() == MARKS for f in names):
        raise Refused('the entry %s holds no file %s to correct: it holds %s' % (corrects, file, ', '.join(held)))
    return names[0]


def _words_about(vis, marks, variables):
    """The entries of all the words about the records of some variables: {(file, name)}. marks: _skips(vis)."""
    if not marks:
        return set()
    return {w['_entry'] for e in vis for f, rec, rid in _held(e) if (f, str(rec.get('name') or rec.get('uuid') or '')) in variables
            for w in _words_on(marks, e['name'], rec, rid)[0]}


def ck_say(artifact_path, file, record, by = None, reason = None, corrects = None, folder = 'ck', tag = None,
           precision = 'second', at = None):
    """What a person says about ONE variable of an artifact, written as a new entry: `record` ({'name', 'value', ...})
    with who (`by`: '<alias>,<UID>'), when, which values of the variable stood there (`saw`) and which words about them
    (`knew`) - what a reader needs to know whether it replaces them. In a file that is a whole
    dictionary the variable is set by a mark of the new entry. -> the name of the entry."""
    day = moment(at[:8] if at else ck_day())
    at = at or _utc_now()
    heads = {}
    # what stands there today - for a value that begins on a later day (or corrects one that does), what stands there then
    since = begins = record.get('start_date')
    if corrects and since in (None, ''):
        since = begins = next((rec.get('start_date') for e in _timeline(artifact_path, 'now', NOW, folder)[0] if e['name'] == str(corrects)
                      for f, rec, i in _held(e) if f == file and record.get('name') and rec.get('name') == record['name']), None)
    since = _start(str(since)) if since not in (None, '') else None
    st = state(artifact_path, max(day, since or day), 'now', file, folder, heads = heads)
    if file not in st['snapshots'] and not any(r['_file'] == file for r in st['records']):
        st['snapshots'] = snapshots(artifact_path, 'now', file, folder, 'now')         # (what a clock that is ahead wrote tells the form of the file)
    there = heads.get('%s:%s' % (file, record.get('name') or record.get('uuid'))) or {'stand': [], 'ids': [], 'place': {}}
    rec = dict(record)
    if by:
        rec.setdefault('by', by)
    rec['at'] = _said_at(at)
    rec['saw'] = there['stand']
    if corrects:
        # what the corrected entry said; where it did not say it (or its file does not parse), what stood there before it
        at_ = (entry_of(str(corrects)) or {}).get('written', '')
        rec['saw'] = [i for e, i in there['ids'] if e == str(corrects)] or [i for i in there['stand'] if there['place'][i] <= at_]
    vis = _timeline(artifact_path, 'now', NOW, folder)[0]
    knew = _words_about(vis, _skips(vis), {(file, str(record.get('name') or record.get('uuid') or ''))})
    rec['knew'] = sorted(knew)                          # (also where there were none: a record without the key does not say)
    marks = []
    if corrects:
        marks.append({k: v for k, v in (('mark', 'corrects'), ('entry', str(corrects)), ('reason', reason), ('by', by)) if v})
    called = str(record.get('name') or record.get('uuid') or '')
    if set((st['snapshots'].get(file) or {'data': {'list': None}})['data']) != {'list'} \
            and not any(r['_file'] == file and str(r.get('name') or r.get('uuid') or '') == called for r in st['records']):
        more = set(rec) - {'name', 'value', 'uuid', 'by', 'at', 'saw', 'knew', 'start_date'}
        if more or 'name' not in rec or 'value' not in rec:
            raise Refused('%s is a whole dictionary here: a variable of it has a name and a value, and no more keys%s'
                          % (file, (' (%s)' % ', '.join(sorted(map(str, more)))) if more else ''))
        if corrects and since:
            rec['start_date'] = begins                  # a fix holds from when the value that it corrects holds
        marks.append(dict({'mark': 'set', 'file': file}, **dict(rec, **({'reason': reason} if reason else {}))))
        return ck_write(artifact_path, {}, folder, tag, marks = marks, precision = precision, at = at)
    return ck_write(artifact_path, {file: [rec]}, folder, tag, marks = marks, precision = precision, at = at)


def ck_word(artifact_path, word, entry = None, id = None, uuid = None, name = None, by = None, reason = None, folder = 'ck',
            tag = None, at = None):
    """A person's word about a record of a dated entry (by its id, its uuid or its name), or about the whole entry,
    written as a new entry: 'valid' (this one is right: what stands beside it now is set aside), 'skip' (it is wrong:
    the records that stand beside it and say the same go with it) or 'unskip' (the word is taken back). A word that
    would change nothing is refused. -> (the name of the new entry, the name of the entry it is about)."""
    if word not in ('valid', 'skip', 'unskip'):
        raise Refused('a word about a record is valid, skip or unskip: %r' % word)
    if len([x for x in (id, uuid, name) if x]) > 1:
        raise Refused('one record of the entry is named by its id, by its uuid or by its name, not by several of them')
    if id:
        found = find_record(artifact_path, id, folder)
        if found is None or (entry and str(entry) != found[0]):
            raise Refused('no record with the id %s%s' % (id, ' in the entry %s' % entry if entry else ''))
        entry = found[0]
    if not entry:
        raise Refused('which entry is it about?')
    if word == 'valid' and not (id or uuid or name):
        raise Refused('which record of the entry is the right one?')
    day = moment(at[:8] if at else ck_day())
    at = at or _utc_now()
    m = {k: v for k, v in (('mark', word), ('entry', str(entry)), ('id', id and str(id)), ('uuid', uuid), ('name', name),
                           ('reason', reason), ('by', by), ('at', _said_at(at))) if v}
    weighed = word in ('valid', 'skip')                 # (what such a word does is tried before it is written)
    nothing = mark_changes(artifact_path, m, folder, again = weighed)
    if nothing:
        raise Refused(nothing)

    # a word comes after the words that are there about the same variable, also where the clock of the machine that wrote
    # those was ahead: the name of the entry says a second later than theirs (`at` says when it was said)
    vis = _timeline(artifact_path, 'now', NOW, folder)[0]
    every = [(e['name'], f, rec, rid) for e in vis for f, rec, rid in _held(e)]
    held = [x for x in every if x[0] == str(entry)]
    if id or uuid or name:
        held = [x for x in held if (x[3] == str(id) if id else str(x[2].get('uuid' if uuid else 'name') or '') == str(uuid or name))]
    these = {(f, str(rec.get('name') or rec.get('uuid') or '')) for e, f, rec, rid in held}
    marks, when = _skips(vis), {e['name']: e['written'] for e in vis}
    known = {w['_entry'] for w in _words_on(marks, str(entry))[0]} | _words_about(vis, marks, these)
    m['knew'] = sorted(known)
    last = max([when[e] for e in known], default = '')
    if last >= at:
        at = (datetime.datetime.strptime(last, '%Y%m%d%H%M%S') + datetime.timedelta(seconds = 1)).strftime('%Y%m%d%H%M%S')

    more, heads, then = [], {}, {}
    if weighed:
        begins = max([_start(str(rec['start_date'])) or '' for e, f, rec, rid in held if rec.get('start_date') not in (None, '')], default = '')
        asked = max(day, begins)
        before = state(artifact_path, asked, 'now', None, folder, heads = heads)
    if word == 'skip':
        mine, m['beside'] = {rid for e, f, rec, rid in held}, []
        for x in heads.values():
            if mine.intersection(x['stand']):
                same = [(e, i) for e, i in dict.fromkeys(x['ids']) if id and i in x['stand'] and x['says'][i] == x['says'][str(id)]]
                m['beside'] += [i for i in x['stand'] if i not in mine and i not in {i for e, i in same}]
                more = [(e, i) for e, i in same if i != str(id)]
        more = [dict(m, entry = e, id = i) for e, i in more]
        after = state(artifact_path, asked, 'now', None, folder, heads = then, extra = _not_yet(at, [m] + more))
    elif word == 'valid':
        mine = {i for x in heads.values() for e, i in x['ids'] if e == str(entry)}
        if id:
            mine &= {str(id)}
        about = {label for label, x in heads.items() if mine & {i for e, i in x['ids']} and (not name or label.partition(':')[2] == str(name))}
        m['over'] = sorted({i for label in about for i in heads[label]['stand']} - mine)
        after = state(artifact_path, asked, 'now', None, folder, heads = then, extra = _not_yet(at, [m]))
        if about and not any(then[label]['used'] in mine for label in about if label in then):
            best = [heads[label]['used'] for label in sorted(about)][0]
            by_id = {i: rec for e, f, rec, i in every}
            now, had_seen, todo = by_id.get(best, {}), set(), [best]
            while todo:
                for i in _ids(by_id.get(todo.pop(), {}).get('saw')):
                    if i not in had_seen:
                        had_seen.add(i)
                        todo.append(i)
            raise Refused('%s%s %s: to go back to this value, write it as a new one'
                          % (json.dumps(now['value'], default = str) if 'value' in now else 'another value', (' (%s)' % str(now['by']).split(',')[0]) if now.get('by') else '',
                             'was written later, by somebody who had seen this value' if mine & had_seen else 'is used here, whatever is said about this value'))
    if weighed and (after['used'], after['open']) == (before['used'], before['open']):
        nothing = mark_changes(artifact_path, m, folder)
        if nothing:
            raise Refused(nothing)
    return ck_write(artifact_path, {}, folder, tag, marks = [m] + more, precision = 'second', at = at), str(entry)


# the code of a category kept in dated entries (a category is an artifact: its code in time lies beside its records)

CODE_IN_TIME = 'api_dated'                              # the word of a category's _cmeta that says so
CODE_FOLDER = 'api'                                     # the folder of an entry that holds the code: ck/<day>[-tag]/api/v<N>.py


def code_in_time(category_meta):
    """Whether a category says that its code is kept in dated entries (`api_dated: yes` in its _cmeta). Said by the
    category, never read off a folder that happens to be there."""
    v = category_meta.get(CODE_IN_TIME) if isinstance(category_meta, dict) else None
    return v is True or (v is not None and str(v).strip().lower() in ('yes', 'on', 'true', '1'))


def code_entries(category_path, version, folder = 'ck', reader = None):
    """The dated entries of a category that hold its code of one API version, oldest first: [{'name': the entry
    (`<day>`, `<day>-<tag>`, `<day>.<source>`), 'day', 'folder': the entry's folder, 'path': its file
    `api/v<version>.py`}]. Of two entries of one day the one whose name sorts last is the later one (a correction
    made the same day: `<day>-fix`). Code is read from clear files alone: a sealed file is no code. `reader`: what
    reads the code of a repository whose sealed list vouches for it (code_reader) - the entries are then the ones
    that the LIST names, whatever lies in the folder: an entry that was taken away is not passed over for an older
    one, and one that was put there is none."""
    base = os.path.join(category_path, folder)
    if reader is not None:
        names = sorted(reader.names(base))
    else:
        try:
            names = sorted(os.listdir(base))
        except OSError:
            return []
    out = []
    for name in names:
        m = RE_DAY.match(name)
        if not m:
            continue
        full = os.path.join(base, name)
        path = os.path.join(full, CODE_FOLDER, 'v%s.py' % version)
        if reader.isfile(path) if reader is not None else os.path.isfile(path):
            out.append({'name': name, 'day': m.group(1), 'folder': full, 'path': path})
    out.sort(key = lambda e: (e['day'], e['name']))
    return out


def code_at(category_path, version, day = None, folder = 'ck', reader = None):
    """The code of a category's API version that was in force on a day (YYYYMMDD; None: today, or the date of the
    run): {'entry': the newest dated entry not later than the day (as code_entries gives it) or None, 'first': the
    oldest dated entry of that version or None, 'day': the day that was asked}. An entry of a later day is not in
    force yet, whatever the day of the run. `reader`: as code_entries takes it."""
    day = day or today()
    found = code_entries(category_path, version, folder, reader)
    in_force = [e for e in found if e['day'] <= day]
    return {'entry': in_force[-1] if in_force else None, 'first': found[0] if found else None, 'day': day}


# the code of a SEALED-ONLY repository that its sealed list vouches for. The category definitions of a protected
# repository are clear files (code is never read from a sealed file) that no line of the list names: whoever writes
# the folder writes them, and a sealed-only repository therefore defines no category that counts (unlisted). A
# holder of the key may give their word for the code as it lies there (vouch_code: the list names every file of
# the code folders with the hash of its bytes). From then on a category of that repository counts as the list names
# it - its meta, its API files, their helper modules -, for a call that holds the key: a file that the list does
# not name is no code, and one with other bytes is not run. For a call that cannot open the list nothing of the
# repository counts, its categories as little as its artifacts.

CODE_LIST = 'code'                                      # the list's own part: {place: sha256 of the file's bytes}


def in_code_folder(row, path):
    """Whether `path` lies in one of the repository's code folders (category/...)."""
    return place_of(row, path).split('/', 1)[0] in CODE_FOLDERS


def code_vouched(row, L, folder):
    """Whether the list `L` vouches for the category definition in `folder`: it names code, and every meta file
    that lies in the folder (at least one) at its place with the bytes that the file holds now."""
    named = L.get(CODE_LIST) if L else None
    if not isinstance(named, dict):
        return False
    found = False
    for name in META_NAMES:
        p = os.path.join(folder, name)
        if not os.path.isfile(p):
            continue
        try:
            if named.get(place_of(row, p)) != _hash_file(p):
                return False
        except OSError:
            return False
        found = True
    return found


def code_files(root):
    """The files of a repository's code folders (category/...), as [(path, place)]: every file but what Python
    leaves beside code that ran (__pycache__, *.pyc) and the engine's locks of files that are being written. A code
    folder that is a link is not followed."""
    from .utils.files import is_lock_file
    out = []
    for cf in sorted(CODE_FOLDERS):
        base = os.path.join(root, cf)
        if not os.path.isdir(base) or os.path.islink(base):
            continue
        for r, dirs, fs in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d != '__pycache__')
            for f in sorted(fs):
                p = os.path.join(r, f)
                if f.endswith(('.pyc', '.pyo')) or (f.endswith('.lock') and is_lock_file(p)):
                    continue
                out.append((p, os.path.relpath(p, root).replace(os.sep, '/')))
    return out


def _drop_compiled(root, sources):
    """The compiled copies of a repository's code taken away - code as good as in clear: all that lie in its code
    folders, and those of `sources` (the files) where this Python keeps such copies elsewhere."""
    for p in sources:
        try:
            _drop(importlib.util.cache_from_source(p))
        except (NotImplementedError, ValueError):
            pass
    for base in [os.path.join(root, cf) for cf in sorted(CODE_FOLDERS)]:
        if os.path.islink(base):
            continue                                    # (as code_files: a code folder that is a link is not followed)
        for r, dirs, files in os.walk(base, topdown = False):
            for f in files:
                if f.endswith(('.pyc', '.pyo')):
                    os.remove(os.path.join(r, f))
            if os.path.basename(r) == '__pycache__' and not os.listdir(r):
                os.rmdir(r)


def resealed_code(row, key, path, to):
    """The sealed Python file path + .fpk of a repository's code sealed for ANOTHER place of it, `to` (a sealed file is
    bound to its place): the bytes to write to `to` + .fpk. In memory alone."""
    S = sodium()
    data = P().unseal(_read(path + SUFFIX), key, place = place_of(row, path), sodium = S)
    return P().seal(data, key, place = place_of(row, to), sodium = S)


@_one_writer
def vouch_code(root, key, withdraw = False, sealed = None, said = None, row = None):
    """A holder's word for the code of a sealed-only repository AS IT LIES THERE NOW: every file of its code folders
    named in the sealed list with the hash of its bytes (the holder looked at the code first: nobody looks at it
    afterwards). `withdraw`: the list names no code any more. `sealed`: True - every Python file of the code folders
    that lies there in clear is sealed first (one beside a sealed file takes its place: the holder's new version), and
    what is left of it in clear goes after the list was written: the file and its compiled copies; False - every
    sealed one is written back in clear; None - each stays as it is. `said`: a dictionary that gets what the word is new
    for, as places - 'changed' (other bytes than the list named until now), 'new', 'gone'. One writer among the
    others (_one_writer). Returns the list as it was written."""
    if row is None or not strict(row):
        raise Refused('%s: not a sealed-only protected repository (protected: {sealed_only: yes} in _cmr.yaml)' % root)
    L = _list_to_write(row, key)
    if L is None:
        raise Refused(MOVE_NO_LIST % root)
    if L.get('open'):
        raise Refused('the sealed list of this sealed-only repository says that a holder wrote it back in clear '
                      '(unprotect): nothing is vouched for in it - cx protection protect seals it again first')
    _no_rekey(root, key)                                # (a new repository key is being taken: the word for the code goes on with it, as it is)
    files = code_files(root)
    there = set(place for _p, place in files)
    clear = [(p, place) for p, place in files if place.endswith('.py')]
    beside = sorted(place for _p, place in clear if place + SUFFIX in there)
    if beside and not withdraw and sealed is not True:
        raise Refused('%d Python file(s) of the code lie in clear beside their sealed files (%s): nothing says which of the two '
                      'is the code - "--sealed" seals the clear ones in the place of the sealed ones, or remove one of each'
                      % (len(beside), ', '.join(beside[:4]) + (' ...' if len(beside) > 4 else '')))
    S = sodium()
    gone, made = [], {}
    tmp = None
    try:
        if sealed is True and not withdraw:
            for p, place in clear:
                data = _read(p)
                blob = P().seal(data, key, place = place, sodium = S)
                if P().unseal(blob, key, place = place, sodium = S) != data:
                    raise Refused('%r did not open back to the same bytes: this file is left as it was' % place)
                tmp = p + SUFFIX + '.tmp-' + os.urandom(4).hex()
                with builtins.open(tmp, 'xb') as h:
                    h.write(blob)
                _put(tmp, p + SUFFIX)
                gone.append(p)
                made[place + SUFFIX] = hashlib.sha256(blob).hexdigest()
        elif sealed is False and not withdraw:
            for p, place in files:
                if place.endswith('.py' + SUFFIX):
                    data = P().unseal(_read(p), key, place = place[:-len(SUFFIX)], sodium = S)
                    tmp = p[:-len(SUFFIX)] + '.tmp-' + os.urandom(4).hex()
                    with builtins.open(tmp, 'xb') as h:
                        h.write(data)
                    _put(tmp, p[:-len(SUFFIX)])
                    gone.append(p)
                    made[place[:-len(SUFFIX)]] = hashlib.sha256(data).hexdigest()
    except BaseException:
        _drop(tmp)
        raise
    if withdraw:
        L.pop(CODE_LIST, None)
    else:
        # (what this call wrote is named with the bytes that it wrote - whatever lies there a moment later)
        named = {place: made.get(place) or _hash_file(p) for p, place in code_files(root) if p not in gone}
        if said is not None:
            before = L.get(CODE_LIST) if isinstance(L.get(CODE_LIST), dict) else {}
            said.update(changed = sorted(pl for pl in named if pl in before and before[pl] != named[pl]),
                        new = sorted(pl for pl in named if pl not in before), gone = sorted(pl for pl in before if pl not in named))
        L[CODE_LIST] = named
        # (a sealed file of the code is named among the sealed files too, as every sealed file of the repository is)
        for place in [pl for pl in L['files'] if pl.split('/', 1)[0] in CODE_FOLDERS and pl.endswith('.py') and pl + SUFFIX not in named]:
            del L['files'][place]
        L['files'].update((place[:-len(SUFFIX)], digest) for place, digest in named.items() if place.endswith('.py' + SUFFIX))
    L = _write_list(row, key, L)
    # (after the list: a word that could not be written leaves the code of before in place, which the list names)
    for p in gone:
        os.remove(p)
    if sealed is True and not withdraw:
        _drop_compiled(root, gone)
    return L


class VouchedCode:
    """What reads the code of a sealed-only repository (code_reader), for the current call: the bytes of a file as the
    list names them, or a refusal that says why. Nothing is kept from one read to the next: every read looks at the
    list (which is kept per its file's stamp) and at the file. The loader of modules (utils.sys.load_module) asks it."""

    def __init__(self, row):
        self.row = row

    def _named(self):
        """(the list's part for code, None) - or (None, why the call has none)."""
        row = self.row
        key = key_of(row)
        if not key:
            return None, ("locked: the code of the sealed-only repository at '%s' counts as its sealed list names "
                          "it, and this call holds no key of it" % row['root'])
        L = sealed_list(row, key) or sealed_list(row, key, 'again')
        if L is None:
            return None, ("locked: the code of the sealed-only repository at '%s' counts as its sealed list names "
                          "it, and the list does not open for this call (cx protection status says why)" % row['root'])
        named = L.get(CODE_LIST)
        if not isinstance(named, dict):
            return None, ("the sealed list of the sealed-only repository at '%s' names no code: a category of such a "
                          "repository counts after a holder of its key looked at the code and gave their word for "
                          "it (cx protection vouch <repository>)" % row['root'])
        return named, None

    def open_for_this_call(self):
        """None when this call can ask the list about code - else why not, as a sentence."""
        return self._named()[1]

    def _lies(self, named, path):
        """(the file that the list names for `path`, its place): a Python file that the list names sealed (vouch_code) is
        the sealed file, under its plain name - whatever lies beside it in clear."""
        place = place_of(self.row, path)
        if place.endswith('.py') and place + SUFFIX in named:
            return path + SUFFIX, place + SUFFIX
        return path, place

    def isfile(self, path):
        """Whether the list names a file at the place of `path` (what lies in the folder decides nothing)."""
        named = self._named()[0]
        return bool(named) and self._lies(named, path)[1] in named

    def names(self, folder):
        """The names directly under `folder` that the list names something in - a sealed Python file's plain name."""
        named = self._named()[0] or {}
        under = place_of(self.row, folder).rstrip('/') + '/'
        names = set(pl[len(under):].split('/', 1)[0] for pl in named if pl.startswith(under))
        return sorted(set(n[:-len(SUFFIX)] if n.endswith('.py' + SUFFIX) else n for n in names))

    def mark(self, path):
        """What changes when the file at `path`, or what the list says of it, changes: loaded code is weighed by it."""
        named = self._named()[0] or {}
        file, place = self._lies(named, path)
        st = os.stat(file)
        return st.st_mtime_ns, st.st_size, named.get(place)

    def meta(self, path):
        """The bytes of the _cmeta at `path` - the whole of it where a holder's command of the engine wrote it: the
        clear part in the file, the whole sealed beside it (write_meta) -, each file as the list names it."""
        data = self.read(path)
        ms = _meta_sealed(path)
        if not self.isfile(ms + SUFFIX) and not os.path.isfile(ms + SUFFIX):
            return data
        blob = self.read(ms + SUFFIX)
        try:
            return P().unseal(blob, key_of(self.row), place = place_of(self.row, ms), sodium = sodium())
        except P().Refused as e:
            raise Refused('%s does not open with the key of its repository: %s' % (ms + SUFFIX, e)) from None

    def read(self, path):
        """The bytes of the file at `path` where the list names them - Refused with the reason otherwise. A Python file
        that the list names sealed is opened in memory."""
        named, why = self._named()
        if named is None:
            raise Refused(why)
        plain, (path, place) = path, self._lies(named, path)
        try:
            with builtins.open(path, 'rb') as h:
                data = h.read()
        except OSError as e:
            if place in named:
                raise Refused("'%s' is code that the sealed list of its repository names, and it cannot be read (%s): "
                              "taken away, or held by another program - nothing is run in its place"
                              % (path, e.__class__.__name__)) from None
            raise
        digest = hashlib.sha256(data).hexdigest()
        if named.get(place) != digest:
            # (a holder may have given their word since this process kept the list: one more look before a refusal)
            again = sealed_list(self.row, key_of(self.row), 'again')
            named = (again or {}).get(CODE_LIST) if again else named
            named = named if isinstance(named, dict) else {}
        if named.get(place) != digest and place.endswith(SUFFIX):
            # (while a new repository key is in force and this file is not in its place yet, the list names the one that
            # waits for it: _opened - read there, or in its place where it was put a moment ago)
            twin = _rekey_twin(self.row, path[:-len(SUFFIX)])
            for lies in (twin, path) if twin is not None else ():
                try:
                    waits = _read(lies)
                except OSError:
                    continue
                if hashlib.sha256(waits).hexdigest() == named.get(place):
                    data, digest = waits, named[place]
                    break
        if named.get(place) == digest:
            if path == plain:
                return data
            try:
                return P().unseal(data, key_of(self.row), place = place_of(self.row, plain), sodium = sodium())
            except P().Refused as e:
                raise Refused('%s does not open with the key of its repository: %s' % (path, e)) from None
        raise Refused("'%s' is not code that the sealed list of its repository vouches for (%s): it is not run. A "
                      "holder of the key looks at it and gives their word (cx protection vouch <repository>), or puts "
                      "the file back as it was"
                      % (path, 'the list names other bytes at its place - it was changed' if place in named
                         else 'the list does not name it - it was put there'))


def code_reader(path):
    """None where the code under `path` is read as any file - everywhere but in a sealed-only repository, whose
    code counts as its sealed list names it alone (VouchedCode). Fast where the home has no protected repository."""
    row = row_of(path)
    if row is None or not strict(row) or not in_code_folder(row, path):
        return None
    return VouchedCode(row)


def vouched_meta(reader, folder):
    """The _cmeta of a category's folder as its reader hands it (VouchedCode): a dictionary. Refused where the list
    does not name it, names other bytes, or what it holds is no meta."""
    for name in META_NAMES:
        p = os.path.join(folder, name)
        if reader.isfile(p) or os.path.isfile(p):
            data = reader.meta(p)
            try:
                m = _parse_meta(name, data)
            except Exception as e:
                raise Refused("'%s' cannot be read as a meta (%s)" % (p, e.__class__.__name__)) from None
            if not isinstance(m, dict):
                raise Refused("'%s' holds no meta" % p)
            return m
    raise Refused("no _cmeta in '%s'" % folder)


def vouched_code_report(root, row, key):
    """What the list says of the repository's code against what lies there: {'vouched': how many files it names,
    'changed': [places with other bytes], 'not_named': [places that the list does not name], 'gone': [places that
    it names and that are not there]} - None where the list names no code."""
    L = sealed_list(row, key, 'again') if key else None
    named = L.get(CODE_LIST) if L else None
    if not isinstance(named, dict):
        return None
    # (while a new repository key is in force: a file that waits for its place is looked at where it waits)
    waits = {place + SUFFIX: p for p, place in _rekey_twins(root)} if rekey_state(root) == 'in force' else {}
    there = {}
    for p, place in code_files(root):
        try:
            there[place] = _hash_file(waits.get(place, p))
        except OSError:
            there[place] = None
    return {'vouched': len(named),
            'changed': sorted(pl for pl in named if pl in there and there[pl] != named[pl]),
            'not_named': sorted(pl for pl in there if pl not in named),
            'gone': sorted(pl for pl in named if pl not in there)}


###########################################################################################################
# a repository protected: sealed, opened, looked at (the category protection's commands call these)

BUSY_PATIENCE = 0.125                                   # seconds for which ONE look at a folder looks again at names that cannot be opened


def _lock_or_gone(p, patience = None):
    """Whether a name of a folder's listing is no content because it is the engine's lock of a file
    (utils.files.lock_file_state): it holds what a lock holds - or it is gone, taken away by its writer since the
    folder was listed. One that is there and cannot be opened at this moment counts as CONTENT - the safe side: it
    waits, and a sealing refuses -, after it was looked at again where that can be a short moment: on Windows, where
    a holder that removes its lock has it for itself for an instant (elsewhere a name that cannot be opened - no
    right to read it, a drive that fails - is not a short moment, and is not waited for). `patience`: a list of one
    number, the seconds that are left for that - shared by all the names of ONE look at a folder (plan), so that
    many such names cost the look an eighth of a second together, not each."""
    from .utils import files as _files
    if patience is None:
        patience = [BUSY_PATIENCE]
    delay = 0.001
    while True:
        state = _files.lock_file_state(p)
        if state != 'busy' or sys.platform != 'win32' or patience[0] <= 0:
            return state in ('lock', 'gone')
        nap = min(delay, patience[0])
        time.sleep(nap)
        patience[0] -= nap
        delay *= 2


def plan(root):
    """The files of a repository to seal: every file of every artifact but the readable ones (_cmeta, _cmr.yaml), and
    the repository's own files at its root; category definitions (category/) stay readable. The engine's lock of a
    file (`<file>.lock` that holds what a lock holds: utils.files.lock_file_state) is no content - a writer has it
    while it writes, and while it waits for its turn, and takes it away when it ends (_lock_or_gone). [(path, place)]"""
    out = []
    patience = [BUSY_PATIENCE]                           # (for the names of this look that cannot be opened: _lock_or_gone)
    for name in sorted(os.listdir(root)):
        full = os.path.join(root, name)
        if os.path.isfile(full) and name not in NEVER_SEALED and name not in (KEY_FILE, LIST_LOCK) and not name.endswith(SUFFIX) \
                and not name.startswith('.') and not _lock_or_gone(full, patience):
            out.append((full, name))               # the repository's own files (README, IMPORT.md ...): sealed too
            continue
        if not os.path.isdir(full) or name.startswith('.') or name in CODE_FOLDERS:
            continue
        for r, dirs, files in os.walk(full):
            dirs[:] = sorted(d for d in dirs if d not in ('.git', '__pycache__'))
            for f in sorted(files):
                if f in NEVER_SEALED or f.endswith(SUFFIX) or f.endswith('.pyc'):
                    continue
                p = os.path.join(r, f)
                if _lock_or_gone(p, patience):
                    continue                            # (the engine's lock of a file, held, left behind or just taken away: no content)
                out.append((p, os.path.relpath(p, root).replace(os.sep, '/')))
    return out


def status(root, key = None, row = False):
    """What a repository holds: sealed files, plain files that wait to be sealed, files sealed AND plain (a clear
    copy beside a sealed one), and - with its key - sealed files that do not open. A sealed-only repository, with its
    key, also: its sealed list, the sealed files the list does not name or names with other bytes, the places it names
    that are gone, the artifacts whose _cmeta it does not vouch for or vouched for otherwise (the clear files that wait
    there are never read). And how many of the sealed files are Python files (code_sealed): code is not loaded from a
    sealed file."""
    if row is False:                                    # (`row`: the look of a caller that has one - a command's, or the one of what seals or writes back)
        row = _row_at(root)
    sealed, waiting, both, broken, code = 0, [], [], [], 0
    for p, place in plan(root):
        if os.path.isfile(p + SUFFIX):
            both.append(place)
        else:
            waiting.append(place)
    found = {}
    for r, dirs, files in os.walk(root):
        # (the names of not_opening: in one order on every system; what a new key seals again and keeps in the
        # folder of its work until it is in place is counted apart - below)
        dirs[:] = sorted(d for d in dirs if d != '.git' and not (r == root and _rekey_name(d)))
        for f in sorted(files):
            if f.endswith(SUFFIX) and f not in HIDDEN_FILES:
                sealed += 1
                p = os.path.join(r, f)[:-len(SUFFIX)]
                place = os.path.relpath(p, root).replace(os.sep, '/')
                # (the sealed code of a category of a sealed-only repository is run, from memory: vouch_code)
                code += f.endswith('.py' + SUFFIX) and not (strict(row) and place.split('/', 1)[0] in CODE_FOLDERS)
                found[place] = p
                if key:
                    try:
                        with builtins.open(p + SUFFIX, 'rb') as h:
                            P().unseal(h.read(), key, place = place, sodium = sodium())
                    except Exception:
                        broken.append(place)
    metas = _meta_items(root)
    out = {'sealed': sealed, 'waiting': waiting, 'clear_beside_sealed': both, 'not_opening': broken, 'code_sealed': code,
           'meta_sealed': sum(1 for p in metas if os.path.isfile(_meta_sealed(p) + SUFFIX)),
           'meta_waiting': [os.path.relpath(p, root).replace(os.sep, '/') for p in metas if _meta_waiting(p)]}
    # A NEW repository key that is being taken (nothing is said of it at rest: one look at one name): which key is
    # in force - 'staging': the key of before, 'in force': the new one -, and how many files lie sealed again in the
    # folder of that work. While the new key is in force, a file that waits there for its place is read there: it
    # is not counted as one that does not open.
    rekey = rekey_state(root)
    twins = set(place for _, place in _rekey_twins(root)) if rekey in ('staging', 'in force') else set()
    if rekey:
        out['rekey'], out['rekey_waiting'] = rekey, len(twins)
        if rekey == 'in force':
            out['not_opening'] = [p for p in broken if p not in twins]
    if rekey_leftovers(root):
        out['rekey_left_behind'] = rekey_leftovers(root)
    if row is not None and strict(row):
        out['sealed_only'] = True
        if key:
            L, why = _look_at_list(row, key, None)
            out.update(_list_report(row, L, found))
            if rekey == 'in force' and out.get('other_bytes'):
                out['other_bytes'] = [p for p in out['other_bytes'] if p not in twins]
            if why == 'unread':
                out['list_unread'] = True               # (the list cannot be read at this moment: that is not "no list")
            older = _older.get(row['uid']) if L is None and why == 'closed' else None
            if older and older[1] is None:
                out['list_number_line'] = 'no number'   # (the machine's line of the number: what it said is not guessed)
            elif older:
                # (an OLDER list than one that this process - or this machine - saw: the folder as it was before?)
                out['list_older'] = {'number': older[0], 'seen': older[1]}
            elif L is not None and _taken.get(row['uid']):
                # (an older list that the owner of this machine took on purpose: it counts)
                out['list_taken_older'] = {'number': _taken[row['uid']][0], 'seen': _taken[row['uid']][1]}
    return out


def _list_report(row, L, found):
    if not L:
        return {'list': None}
    rep = {'list': {'serial': L.get('serial'), 'made': L.get('made'), 'files': len(L['files']), 'artifacts': len(L['artifacts'])},
           'not_listed': [], 'other_bytes': [], 'gone': [], 'meta_not_vouched': [], 'meta_changed': []}
    if L.get('open'):
        rep['list']['open'] = True                       # written back in clear by a holder, not sealed again yet
    was_files, was_arts = _was(L)
    if was_files or was_arts:
        # a holder's write is under way at this moment - or one was cut: the next writer settles what it left
        rep['list']['under_way'] = len(was_files) + len(was_arts)
        # (the places: a line that cannot be settled - what lies there cannot be read - stays under way until it can,
        # and a person finds it by its name)
        metas = [str(((L['artifacts'].get(u) if isinstance(L['artifacts'].get(u), dict) else None) or
                      (a if isinstance(a, dict) else None) or {}).get('meta') or u) for u, a in was_arts.items()]
        rep['list']['under_way_at'] = sorted(set(list(was_files) + metas))
    for place, p in sorted(found.items()):
        h = L['files'].get(place)
        if h is None and was_files.get(place) is None:
            # (no line - and none of before that a write or a delete which is under way took: named by nothing)
            rep['not_listed'].append(place)
        elif not _names_bytes(L, place, _hash_file(p + SUFFIX)):
            rep['other_bytes'].append(place)
    rep['gone'] = sorted(pl for pl in L['files'] if pl not in found and not (pl in was_files and was_files[pl] is None))
    for cat in sorted(os.listdir(row['root'])):
        cp = os.path.join(row['root'], cat)
        if cat.startswith('.') or cat in CODE_FOLDERS or not os.path.isdir(cp):
            continue
        for art in sorted(os.listdir(cp)):
            ap = os.path.join(cp, art)
            if not os.path.isdir(ap):
                continue
            mp, uid = _meta_of(ap)
            if not mp:
                continue
            # (the line that counts for a meta is the line of the UID that the meta NAMES - as a reader asks
            # (_not_vouched_by). A line that names this meta under another UID - of an artifact whose folder went
            # without the engine, which tells the list nothing - counts for nothing, and goes with the next move
            # or write to this place. Where a write that is under way took the line of this UID away, the line of before is
            # the line meanwhile)
            here = place_of(row, mp)
            a, old = (L['artifacts'].get(uid), was_arts.get(uid)) if uid else (None, None)
            if not isinstance(a, dict):
                a, old = old, None
            if not (isinstance(a, dict) and a.get('meta') == here):
                rep['meta_not_vouched'].append(here)
            elif _hash_file(mp) != a.get('sha256'):
                if not (isinstance(old, dict) and old.get('meta') == here and _hash_file(mp) == old.get('sha256')):
                    rep['meta_changed'].append(here)
    return rep


@_one_writer
def seal_repository(root, key, remove_plain = True, progress = None, take_clear = False, anew = False, asked = None, row = None):
    """Every file of plan(root) sealed with the repository key (bound to its place); the plain file removed when
    the sealed one opened back to the same bytes. A file sealed already and unchanged is not touched. A sealed-only
    repository: its first sealing writes its sealed list (everything there now - the holder's word for it); later the
    clear files that wait are sealed only with take_clear (they were not written through the reader by a holder of the
    key: look at status first), named in the list, their artifacts vouched for. No list, one that does not open, or
    one that says the repository was written back in clear (unseal_repository): refused - unless anew (the first
    sealing; the sealing that follows this machine's own unprotect; or the holder's own word that what is there is the
    repository): the list is then made from what is there, and its serial goes on. Whether an "open" list is the word
    of a holder NOW is not said by the list - anybody puts a copy of an old one back: the caller knows (machine_note,
    note_is_for). A sealed-only repository is sealed inside ONE turn of a writer: the other writers of the repository
    wait, or say that they did nothing. `row`: the one look at the folder's _cmr.yaml (_one_writer)."""
    S = sodium()
    done = 0
    _no_rekey(root, key)                                # (a new repository key is being taken: no file is sealed with the key of before meanwhile - nor after it)
    items = plan(root)
    _as_asked(row, asked)                               # (`asked`: what the command went by; from here on THIS look alone)
    st = row is not None and strict(row)
    L = _list_to_write(row, key) if st else None
    # (the ONE look of this sealing at the list: a list that it makes anew at its end goes on from this serial)
    serial = int((L or {}).get('serial') or 0)
    # (what a write that was cut left under way is settled in this copy of the list: written at the end also where
    # this sealing finds nothing to seal)
    settles = L is not None and any(_was(sealed_list(row, key)))
    if L is not None and L.get('open'):
        if not anew:
            raise Refused('the sealed list of this sealed-only repository says that a holder of its key wrote it back in '
                          'clear (unprotect), and nothing here says that this is so now - an unprotect that did not '
                          'finish, or a list put back from before: nothing is sealed. Look at what the folder holds '
                          '(status); when that IS the repository, say so with take_clear and the list is made from it')
        L = None                                         # written back in clear by a holder: made anew below
    elif st and L is None and not anew:
        raise Refused('the sealed list of this sealed-only repository is not there or does not open with its key: nothing '
                      'of it counts and nothing is sealed - look at what the folder holds (status); when that IS the '
                      'repository, say so with take_clear and the list is made from it')
    metas = [p for p in _meta_items(root) if _meta_waiting(p)]     # metas written whole in clear
    if st and L is not None and (items or metas) and not take_clear:
        raise Refused('%d clear file(s) wait in a sealed-only repository: written without the key, by a program that '
                      'does not seal as it writes, or by a writing back of this repository that stopped (unprotect) - '
                      'look at them (status), then seal them with take_clear or remove them. (The name of a lock - '
                      '<file>.lock - that could not be opened at this moment counts as one of them: another program '
                      'has it for itself; again in a moment)' % (len(items) + len(metas)))
    hashes = {}
    own = {}                                            # UID -> the line of an artifact whose clear part THIS call wrote (the bytes that it wrote)
    tmp = at = None
    try:
        for p in metas:
            # the whole meta sealed beside it, the file itself left with its clear part
            at = os.path.relpath(p, root).replace(os.sep, '/')
            with builtins.open(p, 'rb') as h:
                data = h.read()
            ms = _meta_sealed(p)
            place = os.path.relpath(ms, root).replace(os.sep, '/')
            part = clear_meta(_parse_meta(os.path.basename(p), data))
            clear = _meta_text(os.path.basename(p), part)
            blob = P().seal(data, key, place = place, sodium = S)
            if P().unseal(blob, key, place = place, sodium = S) != data:
                raise Refused('%r did not open back to the same bytes: this meta is left as it was' % place)
            tmp = ms + SUFFIX + '.tmp-' + os.urandom(4).hex()
            with builtins.open(tmp, 'xb') as h:
                h.write(blob)
            os.replace(tmp, ms + SUFFIX)
            hashes[place] = hashlib.sha256(blob).hexdigest()    # (sealed by this call once its sealed file is IN PLACE: a stop counts it then)
            done += 1                                   # (what a whole run returns)
            tmp = p + '.tmp-' + os.urandom(4).hex()
            with builtins.open(tmp, 'xb') as h:
                h.write(clear)
            os.replace(tmp, p)
            if _uid_in(part):
                own[_uid_in(part)] = {'meta': at, 'sha256': hashlib.sha256(clear).hexdigest()}
            _full.pop(_norm(os.path.dirname(p)), None)
        for p in _meta_items(root):
            at = os.path.relpath(p, root).replace(os.sep, '/')
            # a meta sealed with another clear part (the clear keys changed since): its clear part written again from the
            # whole sealed meta - in a sealed-only repository only a sealed meta its list names
            ms = _meta_sealed(p)
            if p in metas or not os.path.isfile(ms + SUFFIX):
                continue
            place = os.path.relpath(ms, root).replace(os.sep, '/')
            with builtins.open(ms + SUFFIX, 'rb') as h:
                blob = h.read()
            if st and (L is None or L['files'].get(place) != hashlib.sha256(blob).hexdigest()):
                continue
            name = os.path.basename(p)
            try:
                whole = P().unseal(blob, key, place = place, sodium = S)
            except Exception:
                # a sealed meta that this key does not open - sealed with another key (the folder held another repository,
                # or its key file was replaced), or damaged - is not this repository's to write again: it is left as it
                # is, nobody reads it, and `status` counts it with what does not open
                continue
            want = clear_meta(_parse_meta(name, whole))
            with builtins.open(p, 'rb') as h:
                raw = h.read()
            try:
                same = _parse_meta(name, raw) == want
            except Exception:
                # (a clear part that does not read as a meta - cut, or written over by whoever writes the folder -
                # is one that differs: written again from the sealed whole, like any other)
                same = False
            if same:
                continue
            clear = _meta_text(name, want)
            tmp = p + '.tmp-' + os.urandom(4).hex()
            with builtins.open(tmp, 'xb') as h:
                h.write(clear)
            os.replace(tmp, p)
            _full.pop(_norm(os.path.dirname(p)), None)
            if _uid_in(want):
                own[_uid_in(want)] = {'meta': at, 'sha256': hashlib.sha256(clear).hexdigest()}
            done += 1
        for i, (p, place) in enumerate(items):
            at = place
            with builtins.open(p, 'rb') as h:
                data = h.read()
            blob = P().seal(data, key, place = place, sodium = S)
            if P().unseal(blob, key, place = place, sodium = S) != data:
                raise Refused('%r did not open back to the same bytes: this file is left as it was' % place)
            tmp = p + SUFFIX + '.tmp-' + os.urandom(4).hex()
            with builtins.open(tmp, 'xb') as h:
                h.write(blob)
            os.replace(tmp, p + SUFFIX)
            hashes[place] = hashlib.sha256(blob).hexdigest()    # (sealed by this call once it is IN PLACE: a stop names it, and counts it, then)
            done += 1                                   # (what a whole run returns)
            if remove_plain:
                os.remove(p)
            if progress and (i + 1) % 500 == 0:
                progress(i + 1, len(items))
    except BaseException as e:
        # The sealing stops - at a file that went away or could not be read or written, at anything else that went
        # wrong on the way, or because the process itself is stopped. What THIS call sealed until here is named in
        # the list that was there, as at the end of a sealing - its own bytes; nothing else is vouched for by that -
        # so that nothing of the call is left that no list names (such a file is read by nobody, and no later
        # sealing takes it). The temporary file of the file in progress is not left behind (it would wait in clear).
        # A list that is made from the whole folder - a first sealing, or one that makes the list anew - is made at
        # the END only: none is kept here.
        _drop(tmp)
        listed = None
        if st and L is not None:
            listed = True
            if hashes or own or settles:
                try:
                    _name_in_list(root, row, key, L, hashes, own)
                except OSError:
                    listed = False
        if not isinstance(e, Exception):
            raise                                       # (the process is stopped: the stop goes on as it came)
        # (what it SEALED: the sealed files that it put in place - a clear part that it wrote again is not one)
        raise Stopped(e, len(hashes), listed, at = at) from e
    if st:
        try:
            if L is None:
                _list_of_now(root, row, key, own, serial)
            elif hashes or own or settles:
                _name_in_list(root, row, key, L, hashes, own)
        except (OSError, Refused) as e:
            raise Stopped(e, len(hashes), False) from e     # (everything is sealed, and its list could not be written)
    return done


def not_vouched(root, key, row = False):
    """What a sealed-only repository holds that its sealed list does not vouch for, as counts: {} when it is what the
    list says (or the repository is not sealed-only), else {'no_list': 1} - no list that opens, WHATEVER else the
    folder holds: sealed files or none, clear files or none - or the words of status() that are not empty
    ('not_listed', 'other_bytes', 'waiting', 'meta_waiting', 'meta_not_vouched', 'meta_changed'). `row`: the look at
    the folder's _cmr.yaml of a caller that has one (the file is not read a second time then)."""
    if row is False:
        row = _row_at(root)
    if row is None or not strict(row):
        return {}
    st = status(root, key, row)
    if st.get('list') is None:
        return {'no_list': 1}
    words = ('not_listed', 'other_bytes', 'waiting', 'meta_waiting', 'meta_not_vouched', 'meta_changed')
    return {w: len(st[w]) for w in words if st.get(w)}


@_one_writer
def unseal_repository(root, key, asked = None, row = None):
    """Every sealed file of a repository written back in clear. Nothing is written until everything was looked at:
    a sealed-only repository is what its sealed list vouches for (what the list does not name was never read, and
    does not become the repository's own content now) - one whose list is not there, or does not open, is not
    written back at all, also when nothing sealed is left in its folder: nothing says then what it holds, and a list
    "written back" made for it would vouch for whatever waits there in clear -, every sealed file opens with the
    key, no clear file stands in its place. A sealed-only repository is written back inside ONE turn of a writer, to
    the list that says "written back". `row`: the one look at the folder's _cmr.yaml (_one_writer)."""
    S = sodium()
    _no_rekey(root, key)                                # (a new repository key is being taken: nothing is written back meanwhile)
    _as_asked(row, asked)                               # (`asked`: what the command went by; from here on THIS look alone)
    st = row is not None and strict(row)
    first = None
    if st:
        # (inside the turn: the folder is weighed against the list as its FILE holds it now - one that cannot be read
        # at this moment refuses: nothing is written back by what this process kept of it before. The ONE look of
        # this writing back at the list: the list that says "written back", at its end, goes on from this serial)
        first = list_for_writer(row, key)[0]
    odd = not_vouched(root, key, row)
    if 'no_list' in odd:
        raise Refused('the sealed list of this sealed-only repository is not there or does not open: nothing of it '
                      'counts, nothing written back - protect first: it says what it needs (a look at what the folder '
                      'holds, then --take_clear)')
    if odd:
        raise Refused('this sealed-only repository holds what its sealed list does not vouch for (%s) - written '
                      'without the key, or left by a command of a holder that stopped at a file: nothing written back. '
                      'Status with the key counts each kind'
                      % ', '.join('%s: %d' % (w, n) for w, n in odd.items()))
    todo = []
    for r, dirs, files in os.walk(root):
        # (in the order of the names, on every system: how far a writing back that stops has come - what it wrote
        # back, the file that it was at - does not depend on the order in which a system lists a folder)
        dirs[:] = sorted(d for d in dirs if d != '.git' and not (r == root and _rekey_name(d)))
        for f in sorted(files):
            if not f.endswith(SUFFIX) or f in HIDDEN_FILES:
                continue
            s = os.path.join(r, f)
            p = s[:-len(SUFFIX)]
            place = os.path.relpath(p, root).replace(os.sep, '/')
            mp = None
            if f == META_SEALED + SUFFIX:
                mp = next((os.path.join(r, n) for n in META_NAMES if os.path.isfile(os.path.join(r, n))), None)
                if mp is None:
                    raise Refused('%s: the clear part of this meta is not there: nothing written back' % s)
            # (a clear file beside its sealed file: when it IS that file, byte for byte - what a writing back leaves
            # where it wrote the clear file and could not remove the sealed one - only the removal is left to do;
            # anything else in its place stops the command before a file is written)
            there = mp is None and os.path.exists(p)
            try:
                with builtins.open(s, 'rb') as h:
                    data = P().unseal(h.read(), key, place = place, sodium = S)
            except Exception as e:
                if there:
                    raise Refused('%s is there in clear already: nothing written back' % p)
                raise Refused('%s does not open (%s): nothing written back' % (place + SUFFIX, e))
            if there and not _same_bytes(p, data):
                raise Refused('%s is there in clear already: nothing written back' % p)
            todo.append((s, p, place, mp, there))
    done = found = 0
    tmp = at = None
    try:
        for s, p, place, mp, there in todo:
            at = place
            with builtins.open(s, 'rb') as h:
                data = P().unseal(h.read(), key, place = place, sodium = S)
            if there:
                # (looked at above, and once more now: the sealed file goes only while the clear one is that file)
                if not _same_bytes(p, data):
                    raise Refused('%r changed while the command ran: its sealed file is not removed' % p)
                os.remove(s)
                found += 1
                continue
            if mp is not None:
                # the whole meta back in its file, byte for byte
                tmp = mp + '.tmp-' + os.urandom(4).hex()
                with builtins.open(tmp, 'xb') as h:
                    h.write(data)
                os.replace(tmp, mp)
                _full.pop(_norm(os.path.dirname(mp)), None)
            else:
                with builtins.open(p, 'xb') as h:
                    tmp = p                             # (begun by this call: not left half-written where it stops)
                    h.write(data)
                tmp = None
            done += 1                                   # (written back by this call once its clear file is whole IN PLACE)
            os.remove(s)
    except BaseException as e:
        # The writing back stops - at a file, at anything else that went wrong on the way, or with the process: a
        # sealed file is removed only after its clear file is written whole, and what the call began and did not
        # finish is not left behind. The list still names what is sealed.
        _drop(tmp)
        if not isinstance(e, Exception):
            raise                                       # (the process is stopped: the stop goes on as it came)
        raise Stopped(e, done, found = found, at = at) from e
    if st:
        # the holder's word that the repository was written back in clear - kept in its sealed list, written with the
        # key (the list names nothing any more). A COPY of that file can be put back later by anybody: the command
        # that calls this keeps a note of this very list on the machine's own side (machine_note), and a sealing that
        # follows takes what is there on that note, or on the holder's own word
        try:
            _write_list(row, key, {'serial': int((first or {}).get('serial') or 0), 'files': {}, 'artifacts': {}, 'open': True})
        except (OSError, Refused) as e:
            raise Stopped(e, done, False, found) from e     # (everything is written back, and the list could not say so)
    return done + found


###########################################################################################################
# an artifact folder renamed, moved or copied: its sealed files are bound to the place they had

def _sealed_under(folder):
    out = []
    for r, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d != '.git')
        for f in sorted(files):
            if f.endswith(SUFFIX) and f not in HIDDEN_FILES:
                out.append(os.path.join(r, f))
    return out


def move_refused(src, dst):
    """Before the artifact folder src is renamed, moved or copied to dst (a place in the repository it goes to): None
    when that can be done right, else why not. A sealed file is bound to its place and sealed with its repository's
    key, so:
    - no sealed file under src: nothing to say (clear files that land in a protected repository wait there);
    - dst in the same protected repository: this call holds its key, every sealed file opens and, in a sealed-only
      repository, is what the sealed list names - moved() seals them again for the new place;
    - dst in another protected repository: this call holds both keys;
    - dst in a repository that is not protected: refused - the files would be written in clear there, which is a
      holder's own decision (unprotect), never the side effect of a move."""
    row = row_of(src)
    for r in (row, row_of(dst)):
        if r is not None and rekey_state(r['root']):
            return rekey_said(r['root'])                # (a new repository key is being taken there: nothing moves in or out meanwhile)
    if row is None:
        return None
    sealed = _sealed_under(src)
    if not sealed:
        return None
    k = keys() or {}
    key = _key(k, row)
    if not key:
        return ('"%s" holds sealed files of the protected repository %s, and this call does not hold its key'
                % (os.path.basename(src), row['alias']))
    to = row_of(dst)
    if to is None:
        return ('"%s" holds %d sealed file%s of the protected repository %s: an artifact is not moved or copied out of '
                'a protected repository into one that is not protected (its files would be written in clear there)'
                % (os.path.basename(src), len(sealed), '' if len(sealed) == 1 else 's', row['alias']))
    if to.get('strange') or to.get('gone') or (to['uid'] != row['uid'] and not k.get(to['uid'])):
        # (a folder that is not as the home registered it, or as this machine remembers it: no call holds its key - _key)
        return ('"%s" goes into the protected repository %s, and this call does not hold its key'
                % (os.path.basename(src), to['alias']))
    for r, held in ((row, key), (to, _key(k, to))):
        if held and key_of_before_said(r['root'], held):
            return key_of_before_said(r['root'], held)  # (a new repository key was taken since this call's key was opened)
    L = None
    if strict(row):
        L, why = _look_at_list(row, key, None)
        if why == 'unread':
            return LIST_UNREAD % os.path.join(row['root'], LIST_FILE)
        if L is None:
            return MOVE_NO_LIST % row['alias']
    S = sodium()
    for s in sealed:
        place = place_of(row, s[:-len(SUFFIX)])
        with builtins.open(s, 'rb') as h:
            blob = h.read()
        if L is not None and not _names_bytes(L, place, hashlib.sha256(blob).hexdigest()):
            return '%s is not what the sealed list of %s names (status says more)' % (place + SUFFIX, row['alias'])
        try:
            P().unseal(blob, key, place = place, sodium = S)
        except Exception as e:
            return '%s does not open (%s)' % (place + SUFFIX, e)
    return None


def _lists_of_move(dst, row, to, key, key_to):
    """Inside the turns of a move: (the list of the repository that the artifact goes to, the list of the one that it
    leaves) - each None where that repository keeps none -, read from their files and settled. Raises where a
    sealed-only repository of the two has no list that a move can go by: not there, does not open, written back in
    clear - or there and not to be read at this moment (list_for_writer)."""
    L_to = L_from = None
    if strict(to):
        _still(to)
        L_to = _list_to_write(to, key_to)
        if L_to is None:
            raise PermissionError('%s: this sealed-only repository has no sealed list that opens with the key' % dst)
        if L_to.get('open'):
            raise Refused('%s: the sealed list of this sealed-only repository says that a holder wrote it back in clear '
                          '(unprotect): nothing is sealed into it - cx protection protect seals it again first' % dst)
    if strict(row):
        L_from = L_to if to['uid'] == row['uid'] else _list_to_write(row, key)
        if L_from is None:
            # (the list of the sealed-only repository that the artifact leaves: nothing says what was vouched for there)
            raise Refused(MOVE_NO_LIST % row['alias'])
    return L_to, L_from


@contextlib.contextmanager
def move_turns(src, dst):
    """BEFORE the artifact folder src is moved or copied to dst (move_refused() said it can be): the writers' turns
    that moved() needs are taken - the same, in the same order: moved() takes them again inside -, and the sealed
    lists of the sealed-only repositories of the two are read from their files. Yields None where the move can go
    on, else WHY NOT - a list is not there, does not open or cannot be read at this moment (the list of the
    repository that the artifact goes to: also where it says "written back"); or a turn was not had in time:
    NOTHING WAS MOVED, and the caller moves nothing. The turns are held until the caller
    leaves the block: the folder is moved, and its files are sealed again (moved), inside it - no other writer
    changes a list between this look and that."""
    row = row_of(src)
    to = row_of(dst) if row is not None else None
    if row is None or to is None or not _sealed_under(src):
        yield None                                      # (nothing sealed moves, or move_refused said why not)
        return
    k = keys() or {}
    key, key_to = _key(k, row), _key(k, to)
    roots = {}
    for r in (row, to):
        if strict(r):
            roots[_norm(r['root'])] = r['root']
    if not roots or not key or not key_to:
        yield None
        return
    with contextlib.ExitStack() as turns:
        why = None
        try:
            for n in sorted(roots):                     # (always in one order: two moves never wait for each other)
                turns.enter_context(turn(roots[n]))
            _lists_of_move(dst, row, to, key, key_to)
        except (ValueError, OSError) as e:
            why = str(e)
        yield why


def moved(src, dst, copy = False):
    """After the artifact folder src was renamed or moved to dst, or copied there (move_refused() said it can be):
    every sealed file under dst is sealed again for the place it has now, with the key of the repository it is in now;
    the sealed lists of sealed-only repositories follow (a copy is vouched for when its own meta is written, with its
    new UID: until then the list of the repository that it went to names its meta under the UID that came along,
    and that line goes with the write; whatever the list still held under the folder that the artifact ARRIVES at -
    the lines of one whose folder went without the engine - goes with the move, and so does every line under the
    folder that it LEFT). The writer has its turn in every sealed-only repository of the two (always in one order; each turn is
    waited for by itself), and looks at their lists before a file is sealed again. The artifact is vouched for where
    it is now with the bytes that its line vouched for where it was (a meta is not changed by a move). With no such
    line: where it comes from a repository that keeps no list, with its clear part as this call read it, once, and
    only where that says the clear part of the sealed whole that came along; where it comes from a sealed-only
    repository whose list did not vouch for it, with nothing - a move hands on no line that was not there. A
    sealed-only repository of the two whose list cannot be gone by when the move has its turn - not there, does not
    open, cannot be read at this moment - refuses before a file is sealed again; the caller asks that BEFORE it
    moves the folder (move_turns), so that such a refusal leaves everything where it was. What refuses here for the
    keys, the turns or the lists - before a file was sealed again - carries `nothing_sealed_again` (an attribute
    of the exception): the caller that moved the folder puts it back. (A sealed file that does not open by then -
    changed since move_refused looked at it - refuses without that word.)
    -> how many files were sealed again."""
    row = row_of(src)
    if row is None:
        return 0
    if not _sealed_under(dst):
        return 0
    to = row_of(dst)
    roots = {}
    for r in (row, to):
        if r is not None and strict(r):
            roots[_norm(r['root'])] = r['root']
    with contextlib.ExitStack() as turns:
        try:
            for n in sorted(roots):                     # (always in one order: two moves never wait for each other)
                turns.enter_context(turn(roots[n]))
        except (ValueError, OSError) as e:
            e.nothing_sealed_again = True               # (no turn: nothing of the move's sealing was begun)
            raise
        return _moved(src, dst, copy, row, to)


def _moved(src, dst, copy, row, to):
    """moved() inside the turns that it needs."""
    sealed = _sealed_under(dst)
    k = keys() or {}
    key, key_to = _key(k, row), _key(k, to)
    if not key or not key_to:
        e = Refused('%s: its sealed files are not sealed again without the keys of where it was and where it is' % dst)
        e.nothing_sealed_again = True
        raise e
    same = to['uid'] == row['uid']
    # the lists first - read from their files, inside the turn, before a file is sealed again
    try:
        _no_rekey(row['root'], key)                     # (asked again: a repository that is not sealed-only gives a move no turn)
        _no_rekey(to['root'], key_to)
        L_to, L_from = _lists_of_move(dst, row, to, key, key_to)
    except (ValueError, OSError) as e:
        e.nothing_sealed_again = True                   # (for the caller: the folder can go back where it was)
        raise
    mp, uid = _meta_of(dst)
    line = None
    if mp and uid and L_from is not None:
        line = L_from['artifacts'].get(uid)
        if not (isinstance(line, dict) and line.get('meta') == place_of(row, os.path.join(src, os.path.basename(mp)))):
            line = None                                 # (no line that vouched for this artifact where it was)
    S = sodium()
    hashes = {}
    whole = None
    for s in sealed:
        new_plain = s[:-len(SUFFIX)]
        old_place = place_of(row, os.path.join(src, os.path.relpath(new_plain, dst)))
        new_place = place_of(to, new_plain)
        with builtins.open(s, 'rb') as h:
            data = P().unseal(h.read(), key, place = old_place, sodium = S)
        if os.path.basename(new_plain) == META_SEALED and _norm(os.path.dirname(new_plain)) == _norm(dst):
            whole = data
        blob = P().seal(data, key_to, place = new_place, sodium = S)
        if P().unseal(blob, key_to, place = new_place, sodium = S) != data:
            raise Refused('%s did not open back to the same bytes: left as it was' % new_place)
        tmp = s + '.tmp-' + os.urandom(4).hex()
        try:
            with builtins.open(tmp, 'xb') as h:
                h.write(blob)
            _put(tmp, s)
        except BaseException:
            _drop(tmp)
            raise
        hashes[new_place] = hashlib.sha256(blob).hexdigest()
    for folder in (src, dst):
        _full.pop(_norm(folder), None)
    if L_to is not None:
        if same and not copy:
            # (the folder that the artifact LEFT is no more: every line that the list held under it goes - of the
            # files that moved, and whatever else the list still named there. The artifact's own line is written
            # below, with the bytes that `line` vouched for)
            _forget_folder(L_to, place_of(row, src))
        # (the folder that the artifact ARRIVES at is the artifact's, whole: whatever the list still held under it -
        # the lines of an artifact whose folder went without the engine, which tells the list nothing: of its
        # files, and of its meta under either name of a meta - goes with this move, as it goes with a write of
        # the meta (_put_listed). What the list keeps of a write that is under way - its lines of before - is not
        # touched)
        _forget_folder(L_to, place_of(to, dst))
        L_to['files'].update(hashes)
        if mp and uid and (not copy or uid not in L_to['artifacts']):
            # (no line where it was: this move vouches for it only where the repository that it comes from is not
            # sealed-only - the kind of the repository decides. A sealed-only one whose list cannot be gone by at
            # this moment refused above: _lists_of_move)
            digest = line.get('sha256') if line is not None else (_clear_part_read(mp, whole) if not strict(row) else None)
            if digest:
                L_to['artifacts'][uid] = {'meta': place_of(to, mp), 'sha256': digest}
        _write_list(to, key_to, L_to)
    if L_from is not None and not same and not copy:
        _forget_folder(L_from, place_of(row, src))      # (the folder that the artifact left is no more: every line under it goes)
        _write_list(row, key, L_from)
    return len(sealed)


def _clear_part_read(mp, whole):
    """The sha256 of the clear _cmeta at mp as THIS call reads it, once - None where a sealed whole came along
    (`whole`: its bytes) and the file does not say the clear part of that whole: such a meta is not vouched for by
    a move (cx protection protect writes the clear part again from the whole)."""
    try:
        raw = _read(mp)
        if whole is not None and _parse_meta(os.path.basename(mp), raw) != clear_meta(_parse_meta(os.path.basename(mp), whole)):
            return None
    except Exception:
        return None
    return hashlib.sha256(raw).hexdigest()


KEY_OF_ANOTHER = ('the key file in this folder (' + KEY_FILE + ') is the key file of ANOTHER repository: inside what is sealed it '
                  'names the UID %s, and this folder is the repository %s. Nothing is opened with it - a key file is not '
                  'moved from one repository to another. Put this repository\'s own key file back')
KEY_NAMES_NONE = ('the key file in this folder (' + KEY_FILE + ') names no repository: a key file seals, with the repository key, '
                  'the UID of the repository whose key it is, and this one holds a key alone. Nothing is opened with it')
KEY_NAMES_NO_READERS = ('the key file in this folder (' + KEY_FILE + ') does not say whom it was sealed for: a key file seals, with '
                        'the repository key and the UID of its repository, the readers that it is sealed for, and this one '
                        'holds no such list that can be read. Nothing is opened with it')


def _reader_line(reader):
    """One reader as a key file seals it - one line of JSON: the public half (base64), the kind of the key, its name,
    the words of who it is."""
    name, kind, who, public = (str(reader.get('key') or '').strip(), str(reader.get('kind') or 'person'),
                               str(reader.get('who') or ''), reader.get('public'))
    if not name or not READER_KIND.match(kind) or not isinstance(public, bytes) or len(public) != 32:
        raise Refused('a key file is written for readers that each have a name, a kind and a public half (32 bytes)')
    return json.dumps([base64.b64encode(public).decode('ascii'), kind, name, who], ensure_ascii = False)


def _readers_in_file(text):
    """The readers that a key file was sealed for, out of the lines after its first one: [{'key', 'kind', 'who',
    'public': 32 bytes}]. Read strictly - one reader at least, every line as _reader_line writes it, no public half
    twice: what is anything else names no readers. Raises Refused."""
    out, seen = [], set()
    for line in text.split('\n'):
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            row = None
        if not (isinstance(row, list) and len(row) == 4 and all(isinstance(x, str) for x in row)):
            raise Refused(KEY_NAMES_NO_READERS)
        try:
            public = base64.b64decode(row[0].encode('ascii'), validate = True)
        except ValueError:
            public = b''
        if len(public) != 32 or public in seen:
            raise Refused(KEY_NAMES_NO_READERS)
        seen.add(public)
        reader = {'key': row[2], 'kind': row[1], 'who': row[3], 'public': public}
        try:
            same = _reader_line(reader) == line
        except Refused:
            same = False
        if not same:
            raise Refused(KEY_NAMES_NO_READERS)
        out.append(reader)
    return out


def key_in_file(content, uid, readers = None):
    """The repository key out of what a key file sealed - `content` - for the folder that the caller asked about, and
    that its home registered under `uid`. A key file names the UID of its repository INSIDE what is sealed
    (write_key_file): the file of another repository - put into this folder whole, with its sealed files, by somebody
    who writes the folder and holds no key - opens nothing here, on any machine, whatever the folder's own _cmr.yaml
    says. And it names, inside what is sealed too, the readers that it was sealed for: `readers`, a list, is given
    them when the key comes back ([{'key', 'kind', 'who', 'public': 32 bytes}], as the holder who sealed the file
    wrote them - the description at the head of the file says the same names in clear, and anybody who writes the
    folder can change that). Raises Refused."""
    try:
        text = bytes(content).decode('utf-8') if isinstance(content, (bytes, bytearray)) else str(content or '')
    except UnicodeDecodeError:
        text = ''
    first, _, rest = text.partition('\n')
    m = KEY_LINE.match(first)
    if not m:
        raise Refused(KEY_NAMES_NONE if len(text) == 43 and GENERATED.match(text) else '%s holds no repository key' % KEY_FILE)
    sealed_for = _readers_in_file(rest)
    if not UID.match(str(uid or '')):
        raise Refused('the line "artifact:" of _cmr.yaml of this repository names no UID (16 hex digits): nothing is opened')
    if m.group(2) != str(uid):
        raise Refused(KEY_OF_ANOTHER % (m.group(2), uid))
    if readers is not None:
        readers.extend(sealed_for)
    return m.group(1)


def readers_differ(described, sealed):
    """What the description of a key file says other than what the file was sealed for: (the names that it gives and
    that the file was not sealed for, the names that the file was sealed for and that it leaves out). `described`:
    the rows of the description (key_file_readers - in clear, no key needed to read or to change them); `sealed`:
    what key_in_file handed out. A reader is a public half (here by its fingerprint) under a name and a kind."""
    fp = P().public_fingerprint
    inside = [(fp(s['public']), str(s['key']), str(s.get('kind') or 'person')) for s in sealed or []]
    said = [(str(d.get('public_fingerprint') or ''), str(d.get('key') or ''), str(d.get('kind') or 'person')) for d in described or []]
    return [n[1] for n in said if n not in inside], [n[1] for n in inside if n not in said]


def write_key_file(root, readers, key, uid, said = None):
    """The repository key sealed FOR readers into _cmr.protected.fpk (a file sealed for keys, CMLOCK1) - and with
    it, inside what is sealed, the UID of the repository whose key it is and the readers that it is sealed for
    (key_in_file). `said`: what the description of the file says of the key in clear (KEY_SAID: which key of the
    repository it is, since when, its pin - key_said reads it; a change of the readers hands it on as it was)."""
    if not (len(str(key or '')) == 43 and GENERATED.match(str(key))) or not UID.match(str(uid or '')):
        raise Refused('a key file is written for a repository key and for the UID of its repository')
    lines, seen = [], set()
    for r in readers or []:
        line = _reader_line(r)
        if r['public'] not in seen:                         # (one copy for one public half: as the description has it)
            seen.add(r['public'])
            lines.append(line)
    try:
        content = '\n'.join(['%s %s' % (key, uid)] + lines).encode('utf-8')
    except UnicodeEncodeError:
        raise Refused('a key file is written for readers whose names are text')
    if lines and key_in_file(content, uid) != key:          # (never a key file that this code would not read)
        raise Refused('the key file was not written: what it would seal does not read back')
    out = io.BytesIO()
    head = {'name': KEY_FILE, 'kind': 'repository key'}
    head.update({w: said[w] for w in KEY_SAID if (said or {}).get(w) not in (None, '')})
    P().seal_for_stream(io.BytesIO(content).read, out.write, readers, head, sodium())
    path = os.path.join(root, KEY_FILE)
    tmp = path + '.tmp-' + os.urandom(4).hex()
    try:
        with builtins.open(tmp, 'xb') as h:
            h.write(out.getvalue())
            _onto_the_disk(h)                           # (the one file that every other one opens by: on the disk before it takes its name)
        _put(tmp, path)
    except BaseException:
        _drop(tmp)
        raise


def key_file_readers(root):
    """Who may open the repository (no key needed): [{'key', 'kind', 'who', 'public_fingerprint'}]."""
    with builtins.open(os.path.join(root, KEY_FILE), 'rb') as h:
        d, _ = P().read_readers(h.read)
    return d, [{k: h.get(k) for k in ('key', 'kind', 'who', 'public_fingerprint')} for h in d['holders']]


def open_key_file_with_team(root, team_key, uid = None, readers = None):
    """The repository key, from the copy kept for a team (its key in memory): None when the team is no reader.
    `uid`: the UID that the caller asked about and found registered for the folder (not given: what the folder's
    _cmr.yaml says at this moment). A key file that names another repository, or none, is refused (key_in_file).
    `readers`: a list that is given the readers that the file was sealed for (key_in_file)."""
    with builtins.open(os.path.join(root, KEY_FILE), 'rb') as h:
        blob = h.read()
    stream = io.BytesIO(blob)
    d, _ = P().read_readers(stream.read)
    S = sodium()
    public, private = P().team_pair(S, team_key)
    fp = P().public_fingerprint(public)
    for h in d['holders']:
        if h.get('public_fingerprint') == fp:
            fkey = P().reader_key(d, h, public, private, S)
            out = io.BytesIO()
            P().open_stream(stream.read, out.write, fkey, None, S)
            return key_in_file(out.getvalue(), uid if uid is not None else (_row_at(root) or {}).get('uid'), readers)
    return None


###########################################################################################################
# a NEW repository key: every sealed file sealed again under it, beside the files of before until it is in force

REKEY_FOLDER = '.cmr-rekey'                             # in the repository's own folder, while a new key is taken: what is sealed with the new key - each file at its place -, the key file that seals the new key until it is in force
REKEY_LEFT = re.compile('^' + re.escape(REKEY_FOLDER) + r'\.(tmp|undo)-[0-9a-f]{8}\Z')     # the names of what a cut begin or undo leaves beside it
REKEY_PLAN = '_cmr.rekey'                               # + SUFFIX, in that folder: what was sealed again ({place: the hash of before, the hash under the new key}), sealed with the NEW key
REKEY_BEFORE = '_cmr.before'                            # + SUFFIX, in that folder: the key file of before as it lay in the repository's folder, kept until every file is in its place
REKEY_FORMAT = 'cmeta-rekey-1'
REKEY_LOOKS = 4                                         # how often the sealed files are looked at before "they change while they are sealed again" counts
REKEY_PATIENCE = 10.0                                   # seconds, for one run: how long a file that another program has open (Windows) is waited for before it is named and left for the next run
REKEY_OWN = frozenset([KEY_FILE[:-len(SUFFIX)], LIST_PLACE, REKEY_PLAN, REKEY_BEFORE])    # the places of that folder's own files
NEW_KEY = 'new-key-'                                    # + the repository's UID, in the artifact of the pins: the pin of the key that a command of THIS machine made for the repository, until that key is in force and every file is in its place
KEY_SAID = ('key_number', 'key_since', 'key_pin')       # what the description of a key file says of the key in clear: which key of the repository it is (the first: no word), since when, and what an opener keeps of it to know it again (pin_of: a hash)


def _plain_folder(path):
    """Whether a plain folder lies under a name - itself: no link, and on Windows no junction either (what such a
    name leads to is not this folder's)."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    tags = (getattr(_stat, 'IO_REPARSE_TAG_SYMLINK', None), getattr(_stat, 'IO_REPARSE_TAG_MOUNT_POINT', None))
    return _stat.S_ISDIR(st.st_mode) and getattr(st, 'st_reparse_tag', 0) not in [t for t in tags if t is not None]


def _lies(path):
    """The bytes of a file - None where nothing lies under the name, NOT_READ where something does and it cannot be
    read at this moment."""
    try:
        return _read(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError:
        return NOT_READ


def _lies_hash(path):
    """The sha256 of the bytes of a file - None, NOT_READ: as _lies says it."""
    data = _lies(path)
    return hashlib.sha256(data).hexdigest() if isinstance(data, bytes) else data


def rekey_state(root):
    """How far a NEW repository key is for the repository in the folder `root`, read from the folder alone (no key):
    '' - none is being taken (every repository at rest: ONE look at one name); 'staging' - a command seals the
    files again under a new key, or was cut while it did: THE KEY OF BEFORE IS IN FORCE, every file in place is as
    it was, and what was sealed again lies in the folder REKEY_FOLDER beside the key file of the new key; 'in
    force' - the key file of the new key was put in the place of the one of before (one replace): THE NEW KEY IS IN
    FORCE, and what is still in that folder waits for its place - a reader reads it there meanwhile (_opened,
    _look_at_list); 'odd' - something lies under the name of that folder that is no plain folder (a file, a link:
    somebody put it there), or the name cannot be looked at: nothing is written into the repository until it is
    gone. The folder appears with the new key file inside it (one rename) and loses it by the replace that puts
    the key in force: no moment reads as the wrong one. WHICH KEY FILE LIES IN PLACE decides, not a name alone: a
    program that brings the new key file back into that folder (a sync) after it was put in force does not make the
    key of before the one in force, and one that takes it away before does not make the new key it."""
    d = os.path.join(root, REKEY_FOLDER)
    try:
        os.lstat(d)
    except (FileNotFoundError, NotADirectoryError):
        return ''
    except OSError:
        return 'odd'
    if not _plain_folder(d):
        return 'odd'
    staged = _lies(os.path.join(d, KEY_FILE))           # (looked at BEFORE the one in place: the replace goes that way)
    placed = _lies(os.path.join(root, KEY_FILE))
    if staged is not None:
        return 'in force' if staged is not NOT_READ and staged == placed else 'staging'
    before = _lies(os.path.join(d, REKEY_BEFORE + SUFFIX))
    return 'staging' if isinstance(before, bytes) and before == placed else 'in force'


def rekey_said(root):
    """Why nothing is written into the repository in `root` at this moment - a new repository key is being taken
    for it (rekey_state) -, as the words of a refusal; '' while none is."""
    state = rekey_state(root)
    if not state:
        return ''
    if state == 'odd':
        return ("'%s' is no plain folder (a file, or a link - somebody put it there): it is the name of the folder in "
                "which a new repository key is prepared, and nothing is written into this repository while it lies "
                "there: remove it" % os.path.join(root, REKEY_FOLDER))
    return ('a new repository key is being taken for the repository at \'%s\' (%s): nothing else is written into it '
            'until that has ended - cx protection rekey "%s" goes on with it%s; cx protection status says how far it is'
            % (root, 'the key of before is still in force' if state == 'staging' else
               'the new key is in force, and files wait for their place', root,
               ', and with --undo takes it back' if state == 'staging' else ''))


def key_of_before_said(root, key):
    """Why a writer that holds `key` writes nothing into the repository in `root`: the description of its key file says
    the pin of ANOTHER key (KEY_SAID) - a new repository key was taken since this key was opened, and what is sealed
    with the key of before would open for nobody. '' where the description says this key, or no pin: the first key of
    a repository, and a key file that an engine of before this wrote, say none. The description is in clear: whoever
    writes the folder can make a writer refuse by it, and never make one write."""
    said = key_said(root).get('key_pin')
    if not said or said == pin_of(key):
        return ''
    return ('the key that is held here for the protected repository at \'%s\' is not the one in force any more - a new '
            'repository key was taken since it was opened (cx protection status says which key it is, and since when), '
            'and what is sealed with the key of before opens for nobody: nothing is written. Open the repository again '
            '(a program that was unlocked: lock it and unlock it), then write again' % root)


def _no_rekey(root, key = None):
    """A writer's question before it writes: refused while a new repository key is being taken (rekey_said) and -
    with the `key` that it seals with - where another key is in force by now (key_of_before_said)."""
    said = rekey_said(root) or (key_of_before_said(root, key) if key else '')
    if said:
        raise Refused(said)


def _rekey_name(name):
    """Whether a name at the top of a repository's folder is the folder of a new key, or what a cut begin or undo of
    one left (REKEY_LEFT) - and no other name: a copy of that folder that somebody kept under a name of their own is a
    folder like any other."""
    return name == REKEY_FOLDER or bool(REKEY_LEFT.match(name))


def rekey_leftovers(root):
    """The names, at the top of the repository's folder, of what a begin or an undo of a new key that was cut left
    behind (folders REKEY_FOLDER + '.tmp-...' / '.undo-...'): no part of the repository, and of no key that is or
    will be in force - the next `cx protection rekey` takes them away."""
    try:
        return sorted(n for n in os.listdir(root) if REKEY_LEFT.match(n))
    except OSError:
        return []


def _rekey_walk(folder):
    """[(file, its place under `folder`)] of every file under a folder of this work, in the order of the names -
    through plain folders alone (_plain_folder): what a link or a junction leads to is never walked."""
    out, todo = [], ['']
    while todo:
        rel = todo.pop()
        here = os.path.join(folder, *rel.split('/')) if rel else folder
        try:
            names = sorted(os.listdir(here))
        except OSError:
            continue
        for n in names:
            p, place = os.path.join(here, n), (rel + '/' + n if rel else n)
            if _plain_folder(p):
                todo.append(place)
            elif os.path.isfile(p) and not os.path.islink(p):
                out.append((p, place))
    return sorted(out, key = lambda x: x[1])


def _rekey_twins(root):
    """[(file, place)]: the files that were sealed again under the new key and lie in the folder of that work, each
    for the place that it has there - the folder's own files (the key file, the list, the plan) are none."""
    out = []
    for p, name in _rekey_walk(os.path.join(root, REKEY_FOLDER)):
        if name.endswith(SUFFIX) and name[:-len(SUFFIX)] not in REKEY_OWN:
            out.append((p, name[:-len(SUFFIX)]))
    return out


def _rekey_twin(row, plain_path):
    """For a reader: where the file of plain_path lies while a new key is IN FORCE and the file is not in its place
    yet - None while no new key is in force (at rest, and while the key of before still is)."""
    if rekey_state(row['root']) != 'in force':
        return None
    return os.path.join(row['root'], REKEY_FOLDER, *place_of(row, plain_path).split('/')) + SUFFIX


def _rekey_list(row):
    """For a reader: the sealed list of the new key where it waits for its place (a new key is IN FORCE) - None
    where there is none."""
    p = os.path.join(row['root'], REKEY_FOLDER, LIST_FILE)
    return p if os.path.isfile(p) and rekey_state(row['root']) == 'in force' else None


def _rekey_items(root):
    """[(sealed file, place)] of every sealed file of a repository, in the order of the names: what a new key seals
    again (as a writing back walks the folder - without what git keeps, and without the folders of this work). A
    folder that cannot be listed RAISES (an OSError): the sealed files in it would be left out in silence, and nobody
    would open them under the new key."""
    def not_listed(e):
        if not isinstance(e, FileNotFoundError):        # (one that went away since the folder above it was listed is not there)
            raise e
    out = []
    for r, dirs, files in os.walk(root, onerror = not_listed):
        dirs[:] = sorted(d for d in dirs if d != '.git' and not (r == root and _rekey_name(d)))
        for f in sorted(files):
            if f.endswith(SUFFIX) and f not in HIDDEN_FILES:
                s = os.path.join(r, f)
                out.append((s, os.path.relpath(s[:-len(SUFFIX)], root).replace(os.sep, '/')))
    return out


def _rekey_move(src, dst, what):
    """ONE step of a new key that changes what lies in the repository's folder - a file, or the folder of the work,
    put under its name by one replace. `what` names the step: 'begin' (the folder appears, with the new key file
    in it), 'twin' (a file sealed again, into that folder), 'list', 'plan', 'flip' (THE NEW KEY IS IN FORCE),
    'place_list', 'place' (a file into its place), 'undo' (the folder leaves its name)."""
    _put(src, dst)


def _rekey_move_waiting(src, dst, what, patience):
    """_rekey_move() that waits for another program to let the file go (Windows: a file that somebody has open is not
    replaced). `patience`: a list of one number, the seconds that are left for that - shared by the steps of a run."""
    while True:
        try:
            return _rekey_move(src, dst, what)
        except PermissionError:
            if sys.platform != 'win32' or patience[0] <= 0:
                raise
            nap = min(0.2, patience[0])
            time.sleep(nap)
            patience[0] -= nap


def _rekey_remove(path, what):
    """ONE step of a new key that takes a file of the work away ('twin', 'before', 'plan'); nothing where it is gone."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def _onto_the_disk(h):
    """An open file that was written, asked onto the disk. A drive that does not know the question is no error; one
    that answers that the bytes could not be written (full, a fault) is: nothing goes on over them."""
    h.flush()
    try:
        os.fsync(h.fileno())
    except OSError as e:
        if e.errno not in (errno.EINVAL, errno.ENOSYS, getattr(errno, 'ENOTSUP', None), getattr(errno, 'EOPNOTSUPP', None)):
            raise


def _names_onto_the_disk(folders):
    """The names in these folders asked onto the disk (a rename is a change of its folder), where the system has that
    question - Windows has none. Nothing is refused by it."""
    if sys.platform == 'win32':
        return
    for folder in folders:
        try:
            fd = os.open(folder, os.O_RDONLY)
        except OSError:
            continue
        try:
            os.fsync(fd)
        except OSError:
            pass
        finally:
            os.close(fd)


def _rekey_written(path, data, what):
    """Bytes written under a name of the work by one replace, asked onto the disk first, and read back: what a new
    key is put in force over lies there whole."""
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok = True)
    tmp = path + '.tmp-' + os.urandom(4).hex()
    try:
        with builtins.open(tmp, 'xb') as h:
            h.write(data)
            _onto_the_disk(h)
        if _read(tmp) != data:
            raise OSError(errno.EIO, 'what was written does not read back', tmp)
        _rekey_move(tmp, path, what)
    except BaseException:
        _drop(tmp)
        raise


def _rekey_cleared(folder, own_only = False):
    """A folder of this work taken away with what it holds - a key file first: never left behind where the rest
    cannot go. Through plain folders alone (_rekey_walk). `own_only`: only what the work itself leaves at its end -
    the files that it began and did not finish (`.tmp-` + 8 hex), empty folders - is taken; anything else stays, and
    the folder with it. True when the folder is gone."""
    if not own_only:
        for name in (KEY_FILE, REKEY_BEFORE + SUFFIX):
            _drop(os.path.join(folder, name))
    for p, place in _rekey_walk(folder):
        if not own_only or re.search(r'\.tmp-[0-9a-f]{8}\Z', p):
            _drop(p)
    folders = [folder]
    for here in folders:
        try:
            folders.extend(os.path.join(here, n) for n in sorted(os.listdir(here)) if _plain_folder(os.path.join(here, n)))
        except OSError:
            pass
    for here in reversed(folders):
        try:
            os.rmdir(here)
        except OSError:
            pass
    return not os.path.lexists(folder)


def rekey_swept(root):
    """What a begin or an undo of a new key that was cut left at the top of the repository's folder
    (rekey_leftovers), taken away. Returns the names that could not be."""
    return [n for n in rekey_leftovers(root)
            if not (_plain_folder(os.path.join(root, n)) and _rekey_cleared(os.path.join(root, n)))]


def key_file_mark(root):
    """The sha256 of the repository's key file as it lies there now - '' where it is not there or cannot be read. A
    command that opened a key asks it before it opens the file and again inside its turn, before it writes by that
    key: another key file by then is another command's work, and is not written over."""
    now = _lies_hash(os.path.join(root, KEY_FILE))
    return now if isinstance(now, str) else ''


def key_said(root, folder = None):
    """What the description of the repository's key file says of the key in clear (KEY_SAID): {'key_number': which
    key of the repository it is - 2 after the first new key -, 'key_since': when it was made, 'key_pin': its pin
    (pin_of)} - {} for the first key of a repository, and where the file is not there or says nothing that reads. In
    clear: anybody who writes the folder can change it, and nothing is opened or taken by it (a writer asks the pin
    before it writes: key_of_before_said). `folder`: where the key file lies (the repository's own folder)."""
    try:
        d = key_file_readers(folder or root)[0]
    except Exception:
        return {}
    c = d.get('content') if isinstance(d.get('content'), dict) else {}
    out = {}
    if isinstance(c.get('key_number'), int) and not isinstance(c.get('key_number'), bool) and 1 < c['key_number'] < 10 ** 9:
        out['key_number'] = c['key_number']
    if isinstance(c.get('key_since'), str) and re.match(r'^[0-9T:Z+-]{8,32}\Z', c['key_since']):
        out['key_since'] = c['key_since']
    if isinstance(c.get('key_pin'), str) and re.match(r'^[0-9a-f]{64}\Z', c['key_pin']):
        out['key_pin'] = c['key_pin']
    return out


def keep_new_key(cm, uid, pin):
    """This machine keeps, beside its pins, the pin of the key that a command of this machine has just made for the
    repository `uid` on its holder's word (NEW_KEY): written BEFORE anything of that key is in the repository's
    folder, taken away (pin '') when the key is in force with every file in its place, or when the work was taken
    back. While the line is there, the key of that pin is this machine's own for the repository: where it is found
    in force - the command was cut after it put the key file in place -, its pin takes the place of the pin of the
    key of before (_machine_pin). The line is the machine's: no file of the repository's folder writes it. True
    when the config artifact took it."""
    if not UID.match(str(uid or '')):
        return False
    prev = set_keys({})
    _tls.opening = True
    try:
        r = cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'meta': {NEW_KEY + uid: str(pin or '')}, 'con': False})
        return r.get('return') == 0
    finally:
        _tls.opening = False
        set_keys(prev)


def rekey_begin(root, readers, new_key, uid, said = None):
    """Inside the writers' turn: the folder of a new key appears in the repository's folder - by ONE rename, with the
    key file of the new key in it (sealed for `readers`, naming the repository `uid`; `said`: what its description
    says of the key - KEY_SAID; its pin is said always) and a copy of the key file of before as it lies there. From
    that moment the repository reads as 'staging' (rekey_state): no other writer writes into it. Nothing in place is
    touched."""
    if rekey_state(root):
        raise Refused(rekey_said(root))
    d = os.path.join(root, REKEY_FOLDER)
    tmp = d + '.tmp-' + os.urandom(4).hex()
    os.mkdir(tmp)
    try:
        write_key_file(tmp, readers, new_key, uid, dict(said or {}, key_pin = pin_of(new_key)))
        _rekey_written(os.path.join(tmp, REKEY_BEFORE + SUFFIX), _read(os.path.join(root, KEY_FILE)), 'before')
        _rekey_move(tmp, d, 'begin')
    except BaseException:
        _rekey_cleared(tmp)
        raise


def _rekey_room(root, items):
    """Whether the drive has the room for what a new key seals again beside the files of before - asked first: hours of
    sealing do not end at a full drive. Raises Refused."""
    import shutil
    need = 0
    for s, place in items:
        try:
            if not os.path.isfile(os.path.join(root, REKEY_FOLDER, *place.split('/')) + SUFFIX):
                need += os.path.getsize(s) + 4096
        except OSError:
            pass
    try:
        free = shutil.disk_usage(root).free
    except OSError:
        return
    if need > free:
        raise Refused('the drive of the repository has %d MB free, and a new key seals every file again beside the one of '
                      'before - %d MB until they are in their place: no new key is taken' % (free // 10 ** 6, need // 10 ** 6 + 1))


def _rekey_one(root, place, blob, key, new_key, S):
    """ONE sealed file (its bytes: `blob`) opened with the key in force and sealed again with the new one, bound to
    the same place, into the folder of the work: (the hash of what lies there for it, whether this call sealed it -
    False: what lay there from a run that was cut opens with the new key to the very same bytes, and stays)."""
    try:
        data = P().unseal(blob, key, place = place, sodium = S)
    except Exception as e:
        raise Refused("'%s' does not open with the key of the repository (%s): no new key is taken, and nothing is "
                      "changed - cx protection status with the key says what does not open" % (place + SUFFIX, e))
    twin = os.path.join(root, REKEY_FOLDER, *place.split('/')) + SUFFIX
    try:
        have = _read(twin)
        if P().unseal(have, new_key, place = place, sodium = S) == data:
            return hashlib.sha256(have).hexdigest(), False
    except Exception:
        pass
    new = P().seal(data, new_key, place = place, sodium = S)
    if P().unseal(new, new_key, place = place, sodium = S) != data:
        raise Refused("'%s' did not open back to the same bytes under the new key: no new key is taken" % place)
    _rekey_written(twin, new, 'twin')
    return hashlib.sha256(new).hexdigest(), True


def rekey_plan(root, row, key):
    """What a new key sealed again, as the work wrote it down when everything was sealed (REKEY_PLAN, sealed with the
    NEW key): {'files': {place: {'was': the hash of the sealed file of before, 'now': the hash of the one under the
    new key}}, 'from': the pin of the key of before, 'to': the pin of the new key, 'sealed_only': whether the
    repository is, 'staged': when} - None where it is not there, does not open with `key`, or is not of this
    repository and this key."""
    try:
        raw = _read(os.path.join(root, REKEY_FOLDER, REKEY_PLAN + SUFFIX))
        d = json.loads(P().unseal(raw, key, place = REKEY_PLAN, sodium = sodium()).decode('utf-8'))
    except Exception:
        return None
    if not isinstance(d, dict) or d.get('format') != REKEY_FORMAT or str(d.get('repo') or '') != row['uid'] \
            or d.get('to') != pin_of(key) or not isinstance(d.get('files'), dict):
        return None
    hexes = re.compile(r'^[0-9a-f]{64}\Z')
    for line in d['files'].values():
        if not (isinstance(line, dict) and hexes.match(str(line.get('was') or '')) and hexes.match(str(line.get('now') or ''))):
            return None
    return d


def rekey_stage(root, row, key, new_key, progress = None):
    """Inside the writers' turn, while the key of before is in force (rekey_state: 'staging'): EVERY sealed file of
    the repository opened with the key in force (`key`) and sealed again with the new one (`new_key`), bound to its
    place, INTO THE FOLDER OF THE WORK - nothing in place is touched, and every reader reads on as before. Then all
    of it is looked at again: the files in place (one that changed is sealed again as it is now) and, read back from
    the drive, what was sealed again - until a look finds nothing changed. Then,
    for a sealed-only repository, its sealed list under the new key (the same artifacts, the same places, the
    hashes of the files as the new key seals them; its number one more); then the plan (rekey_plan) - written last:
    where it lies and opens, everything is sealed again. A run that was cut is taken up: what lies there for a file
    and opens with the new key to the same bytes stays.
    Refused - nothing in place was touched - where a sealed file does not open with the key in force; where a
    sealed-only repository has no list that opens, a list that says "written back", a write that is not settled,
    a sealed file that its list does not name or names with other bytes, or a place that the list names and where
    nothing lies; where a folder cannot be listed; where the drive has no room for the files beside those of before;
    where the files go on changing while they are sealed again. `progress`: asked with (how many, of how many) after
    each file that was sealed. Returns {'files', 'sealed', 'kept'}."""
    if rekey_state(root) != 'staging':
        raise Refused("no new key is prepared in '%s' (or one is in force already): nothing is sealed again" % root)
    S = sodium()
    d = os.path.join(root, REKEY_FOLDER)
    st = strict(row)
    L = None
    if st:
        _still(row)
        L = _list_to_write(row, key)
        if L is None:
            raise Refused('the sealed list of this sealed-only repository is not there or does not open with its key: '
                          'nothing of it counts, and no new key is taken - cx protection status says how it is put right')
        if L.get('open'):
            raise Refused('the sealed list of this sealed-only repository says that a holder wrote it back in clear '
                          '(unprotect): no new key is taken - cx protection protect seals it again first')
        if any(_was(L)):
            raise Refused('a write into this repository was cut, and what it left cannot be settled at this moment (what '
                          'lies at one of its places cannot be read): no new key is taken - again in a moment; cx '
                          'protection status with the key names the places')
    files, made, kept = {}, 0, 0
    for again in range(REKEY_LOOKS):
        items = _rekey_items(root)
        if not again:
            _rekey_room(root, items)
        places = set(place for _, place in items)
        own = sorted(places & REKEY_OWN)
        if own:
            raise Refused("a sealed file of the repository has a name that the work of a new key keeps for itself ('%s'): "
                          "no new key is taken" % (own[0] + SUFFIX))
        if st:
            odd = sorted(p for p in places if p not in L['files']) + sorted(p for p in L['files'] if p not in places)
            if odd:
                raise Refused("this sealed-only repository holds a sealed file that its sealed list does not name, or the "
                              "list names a place where nothing lies ('%s'%s): no new key is taken, and nothing is "
                              "changed - cx protection status with the key says each; cx protection protect puts it right"
                              % (odd[0] + SUFFIX, '' if len(odd) == 1 else ', and %d more' % (len(odd) - 1)))
        moved = 0
        for s, place in items:
            try:
                blob = _read(s)
            except FileNotFoundError:
                moved += 1                              # (went away since the folder was listed: the next look says what is there)
                continue
            digest = hashlib.sha256(blob).hexdigest()
            if st and L['files'].get(place) != digest:
                raise Refused("'%s' holds other bytes than the sealed list of this sealed-only repository names: no new "
                              "key is taken, and nothing is changed - cx protection status with the key says each"
                              % (place + SUFFIX))
            if place in files and files[place]['was'] == digest and \
                    _lies_hash(os.path.join(d, *place.split('/')) + SUFFIX) == files[place]['now']:
                continue                                # (as it was sealed again, and that lies on the drive whole)
            moved += bool(again)
            now, sealed = _rekey_one(root, place, blob, key, new_key, S)
            files[place] = {'was': digest, 'now': now}
            made, kept = made + bool(sealed), kept + (not sealed)
            if progress is not None:
                progress(len(files), len(items))
        for place in sorted(p for p in files if p not in places):
            # (gone from its place since it was sealed again: nothing of it waits for a place)
            _rekey_remove(os.path.join(d, *place.split('/')) + SUFFIX, 'twin')
            del files[place]
            moved += 1
        if again and not moved:
            break
    else:
        raise Refused('the sealed files of this repository changed while they were sealed again, at %d looks in a row - '
                      'a program writes the folder without the engine (a sync?): no new key is in force; let it end, '
                      'then again (or take the work back: --undo)' % REKEY_LOOKS)
    for p, place in _rekey_twins(root):
        if place not in files:
            _rekey_remove(p, 'twin')                    # (left by a run that was cut, for a file that is no longer there)
    if st:
        L1 = dict(L, files = {place: files[place]['now'] for place in L['files']}, artifacts = dict(L['artifacts']))
        L1.pop('was', None)
        if isinstance(L.get(CODE_LIST), dict):
            # (a holder's word for the code goes on: a sealed file of the code that is the very one of that word is named as
            # the new key seals it. Every other line stays as it is: what was changed since the word is not vouched for)
            def as_sealed_again(place, digest):
                line = files.get(place[:-len(SUFFIX)]) if place.endswith(SUFFIX) else None
                return line['now'] if line and line['was'] == digest else digest
            L1[CODE_LIST] = {place: as_sealed_again(place, digest) for place, digest in L[CODE_LIST].items()}
        L1['format'], L1['repo'] = LIST_FORMAT, row['uid']
        L1['serial'] = max(int(L.get('serial') or 0), _serials.get(row['uid'], 0) or 0) + 1
        L1['made'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        data = json.dumps(L1, sort_keys = True, separators = (',', ':')).encode('utf-8')
        _rekey_written(os.path.join(d, LIST_FILE), P().seal(data, new_key, place = LIST_PLACE, sodium = S), 'list')
    else:
        _rekey_remove(os.path.join(d, LIST_FILE), 'twin')    # (of a run that was cut while the repository was sealed-only: it is none now)
    doc = {'format': REKEY_FORMAT, 'repo': row['uid'], 'from': pin_of(key), 'to': pin_of(new_key), 'files': files, 'sealed_only': st,
           'staged': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
    data = json.dumps(doc, sort_keys = True, separators = (',', ':')).encode('utf-8')
    _rekey_written(os.path.join(d, REKEY_PLAN + SUFFIX), P().seal(data, new_key, place = REKEY_PLAN, sodium = S), 'plan')
    return {'files': len(files), 'sealed': made, 'kept': kept}


def rekey_flip(root, row, new_key):
    """Inside the writers' turn: THE NEW KEY IS PUT IN FORCE - the key file of the new key takes the place of the key
    file of before, by ONE replace; before it and after it every file of the repository opens for a holder of the
    key that the key file in place seals. Only where everything was sealed again: the plan lies in the folder of
    the work and opens with the new key; a sealed-only repository has its list there, which opens with it and names
    the very files of the plan. And only over the key file that lay there when the work began: another one - its
    readers were changed meanwhile, by an engine of before this or on another machine - is not written over."""
    d = os.path.join(root, REKEY_FOLDER)
    if rekey_state(root) != 'staging':
        raise Refused("no new key is prepared in '%s' (or one is in force already)" % root)
    plan = rekey_plan(root, row, new_key)
    whole = plan is not None and bool(plan.get('sealed_only')) == strict(row)
    if whole and strict(row):
        # (opened here, and not through _look_at_list: this process, and the machine after it, would take the number
        # of a list that is not in force as seen - and the list in place for an older one if the work is taken back)
        try:
            L = json.loads(P().unseal(_read(os.path.join(d, LIST_FILE)), new_key, place = LIST_PLACE, sodium = sodium()).decode('utf-8'))
            whole = L.get('repo') == row['uid'] and L.get('files') == {p: x['now'] for p, x in plan['files'].items()}
        except Exception:
            whole = False
    if not whole:
        raise Refused('not everything was sealed again under the new key: it is not put in force')
    if not isinstance(_lies(os.path.join(root, KEY_FILE)), bytes) or \
            _lies(os.path.join(root, KEY_FILE)) != _lies(os.path.join(d, REKEY_BEFORE + SUFFIX)):
        raise Refused('the key file of the repository (%s) is not the one that lay there when this work began, or cannot be '
                      'read at this moment - its readers were changed meanwhile?: the new key was sealed for the readers of '
                      'then, and is not put in force. Take it back (--undo), then again' % KEY_FILE)
    _names_onto_the_disk([d] + sorted(set(os.path.dirname(p) for p, _ in _rekey_twins(root))))
    _rekey_move_waiting(os.path.join(d, KEY_FILE), os.path.join(root, KEY_FILE), 'flip', [REKEY_PATIENCE])
    _names_onto_the_disk([root, d])
    _machine.pop(row['uid'], None)                      # (what this process opened by itself for the repository was the key of before)
    refresh()


def _rekey_late(root, row, key, place, data, S):
    """While a new key is in force: the clear bytes of ONE file whose sealed file in place is still one of the key of
    before, sealed with the key in force into its place - in a sealed-only repository with the list first, as every
    write (_put_listed)."""
    new = P().seal(data, key, place = place, sodium = S)
    if P().unseal(new, key, place = place, sodium = S) != data:
        raise Refused("'%s' did not open back to the same bytes under the new key" % place)
    dst = os.path.join(root, *place.split('/'))
    if strict(row):
        _put_listed(row, key, dst, new, rekey = True)
    else:
        _rekey_written(dst + SUFFIX, new, 'place')


def _opens_there(path, key, place, S):
    """Whether a sealed file opens with a key at a place."""
    try:
        P().unseal(_read(path), key, place = place, sodium = S)
        return True
    except Exception:
        return False


def rekey_finish(root, row, key, old_key = None):
    """Inside the writers' turn, while a new key is in force (rekey_state: 'in force'; `key`: the key in force):

    (1) the sealed list of the new key into its place (a sealed-only repository);
    (2) every file that was sealed again into its place - each by one replace, only what the plan names, read back
        from the drive first, and only over the sealed file of before (its hash as the plan kept it) or where
        nothing lies by now ('back': the places). A file that lies in place under the new key already is left, and
        what waited for it is taken away;
    (3) EVERY sealed file of the repository is looked at in its place: it is the one that the plan names, or it opens
        with the key in force. With `old_key` (the key of before - taken only where its pin is the one that the plan
        names) a file that opens with THAT is sealed again as it is now ('late'): one written into the folder of a
        repository that is not sealed-only while the work ran, or one whose sealed-again file was damaged or taken
        away since. In a sealed-only repository only the very file of before is taken so: another one, though it
        opened with the key of before, is not what the list named;
    (4) where nothing is left to do, and not before: the copy of the key file of before and the plan are taken away,
        and the folder of the work - the repository is at rest, under the new key.

    A place that none of this settles is LEFT as it is, with what waits for it, and named ('left': {place: why -
    'held': another program has the file open; 'not read'; 'changed': what lies there is not what was sealed again and
    opens with no key that is held here; 'damaged': what waited for it is, and what lies there opens with none; 'not
    planned'}): the key file of before is kept as long as there is one, and the next run goes on. 'not_opening': the
    places of sealed files that open with neither key and that the plan does not name - no files of the repository;
    'missing': places of the plan where nothing lies and nothing waits. Returns {'placed', 'in_place', 'back',
    'late', 'left', 'not_opening', 'missing', 'sealed_only', 'planned', 'ended'}."""
    if rekey_state(root) != 'in force':
        raise Refused("no new key waits for its files in '%s'" % root)
    S = sodium()
    d = os.path.join(root, REKEY_FOLDER)
    waits = _rekey_twins(root)
    staged = os.path.join(d, LIST_FILE)
    plan = rekey_plan(root, row, key)
    if plan is None and (waits or os.path.lexists(staged)):
        # (the plan was written before the key came into force, and opened then: it was damaged or taken away since - or
        # this folder is nobody's work. What waits here and opens with the key in force is the ONLY file that does)
        theirs = [place for twin, place in waits if _opens_there(twin, key, place, S)]
        raise Refused("the folder '%s' holds files that wait for a place, and no plan that opens with the key in force "
                      "(%s): nothing is moved. %s"
                      % (d, REKEY_PLAN + SUFFIX,
                         "%d of them open with the key in force and are read where they wait: that folder is NOT to be removed - "
                         "it may hold the only files that open. Put the plan back from a copy; or move each file of the folder "
                         "into its place in the repository by hand (%s too, where it is there; not %s), then again: the "
                         "command looks at every file in its place before it ends"
                         % (len(theirs), LIST_FILE, REKEY_BEFORE + SUFFIX) if theirs else
                         "None of them opens with the key in force: they are not of this key's work - look at what lies there, and "
                         "remove that folder"))
    files = plan['files'] if plan else {}
    if plan and plan.get('sealed_only') and not strict(row):
        # (the plan is sealed with the new key: a holder's word. The word taken out of _cmr.yaml meanwhile - whoever writes
        # the folder writes that file - does not make the end of the work less strict than its beginning)
        row = dict(row, block = dict(row.get('block') or {}, sealed_only = True))
    if old_key and (plan is None or pin_of(old_key) != plan.get('from')):
        old_key = None
    out = {'placed': 0, 'in_place': 0, 'back': [], 'late': 0, 'left': {}, 'not_opening': [], 'missing': [],
           'sealed_only': strict(row), 'planned': plan is not None, 'ended': False}
    left, patience = out['left'], [REKEY_PATIENCE]

    def opened(blob, k, place):
        # (the clear bytes, or None: they do not open with that key at that place)
        try:
            return P().unseal(blob, k, place = place, sodium = S) if k else None
        except Exception:
            return None

    if os.path.lexists(staged):
        if _look_at_list_at(row, key, 'file', staged)[0] is None:
            left[LIST_PLACE] = 'not read'
        else:
            try:
                _rekey_move_waiting(staged, os.path.join(root, LIST_FILE), 'place_list', patience)
            except OSError:
                left[LIST_PLACE] = 'held'
            with _list_lock:
                for ck in [c for c in _lists if c[0] in (_norm(staged), _norm(os.path.join(root, LIST_FILE)))]:
                    del _lists[ck]

    for twin, place in waits:
        line, dst = files.get(place), os.path.join(root, *place.split('/')) + SUFFIX
        if line is None:
            left[place] = 'not planned'
            continue
        lies = _lies_hash(dst)
        if lies is NOT_READ:
            left[place] = 'not read'
            continue
        if lies in (None, line['was']) and _lies_hash(twin) == line['now']:
            try:
                if lies is None:
                    os.makedirs(os.path.dirname(dst), exist_ok = True)
                _rekey_move_waiting(twin, dst, 'place', patience)
            except OSError:
                left[place] = 'held'
                continue
            out['placed'] += 1
            if lies is None:
                out['back'].append(place)
            continue
        if lies is None:
            left[place] = 'damaged'
            continue
        blob = _lies(dst)
        if isinstance(blob, bytes) and (hashlib.sha256(blob).hexdigest() == line['now'] or opened(blob, key, place) is not None):
            _rekey_remove(twin, 'twin')                 # (under the new key already: what lies in place counts)
            out['in_place'] += 1
        elif lies != line['was'] and (strict(row) or opened(blob, old_key, place) is None):
            left[place] = 'changed'
        elif not old_key:
            left[place] = 'damaged'
        # (else: a file of the key of before, and the key is held - sealed again as it is now: below)

    there = set()
    for s, place in _rekey_items(root):
        there.add(place)
        if place in left:
            continue
        blob = _lies(s)
        if not isinstance(blob, bytes):
            left[place] = 'not read'
            continue
        digest, line = hashlib.sha256(blob).hexdigest(), files.get(place)
        if (line and digest == line['now']) or opened(blob, key, place) is not None:
            continue
        data = opened(blob, old_key, place)
        if data is None:
            if old_key and line is None:
                out['not_opening'].append(place)
            else:
                left[place] = 'changed'
            continue
        if (strict(row) and (line is None or digest != line['was'])) or LIST_PLACE in left:
            left[place] = 'changed'
            continue
        try:
            _rekey_late(root, row, key, place, data, S)
        except OSError:
            left[place] = 'held'
            continue
        _rekey_remove(os.path.join(d, *place.split('/')) + SUFFIX, 'twin')
        out['late'] += 1
    out['missing'] = sorted(p for p in files if p not in there and p not in left)
    if left:
        return out
    _names_onto_the_disk([root] + sorted(set(os.path.dirname(os.path.join(root, *p.split('/'))) for p in files)))
    _rekey_remove(os.path.join(d, REKEY_BEFORE + SUFFIX), 'before')
    _rekey_remove(os.path.join(d, REKEY_PLAN + SUFFIX), 'plan')
    if _lies(os.path.join(d, KEY_FILE)) == _lies(os.path.join(root, KEY_FILE)):
        _drop(os.path.join(d, KEY_FILE))                # (the key file in place, brought back into this folder by another program)
    out['ended'] = _rekey_cleared(d, own_only = True)
    return out


def rekey_undo(root):
    """Inside the writers' turn, while the key of before is still in force (rekey_state: 'staging'): the work of a
    new key TAKEN BACK - the folder of the work leaves its name by one rename (the repository is at rest from that
    moment, as it was: nothing in place was ever touched), and is then taken away, the key file of the new key
    first. True when nothing of it is left. Refused once the new key is in force: there is no way back to a key
    whose key file is no longer in place - and refused where the key files cannot be read at this moment: which key
    is in force is not guessed."""
    d = os.path.join(root, REKEY_FOLDER)
    if NOT_READ in [_lies(p) for p in (os.path.join(d, KEY_FILE), os.path.join(root, KEY_FILE))]:
        raise Refused('the key file of the repository, or the one of the new key, cannot be read at this moment (another '
                      'program has it for itself?): which key is in force is not known, and nothing is taken back - '
                      'again in a moment')
    state = rekey_state(root)
    if state != 'staging':
        raise Refused('the new key is in force already: it is not taken back - cx protection rekey goes on with it'
                      if state == 'in force' else "no new key is prepared in '%s': nothing to take back" % root)
    gone = d + '.undo-' + os.urandom(4).hex()
    _rekey_move(d, gone, 'undo')
    return _rekey_cleared(gone)


###########################################################################################################
# the owner's machine: keys that open by themselves (CMETA_PROTECTION_AUTO=yes, a command line only)

_machine = {}
_said_strange = set()                                   # the folders that machine_keys said are not as registered (once per process)

PINS = 'protection-pins'


def pin_of(key):
    """What an opener keeps of a repository key to know it again: a hash of it - never the key."""
    return hashlib.sha256(b'cmeta-repository-key-pin:' + key.encode('ascii')).hexdigest()


def check_pin(pins, uid, key):
    """A repository key against the one its opener kept (pins: {repository UID: pin}): 'kept' (the first one - pins
    changed, the opener writes them), 'same', or 'other' (refused). What is no UID is kept under nothing, and is
    refused: the line `artifact:` of _cmr.yaml is a word that whoever writes the folder writes, and an opener may
    keep other lines beside its pins."""
    if not UID.match(str(uid or '')):
        return 'other'
    want, have = pins.get(uid), pin_of(key)
    if not want:
        pins[uid] = have
        return 'kept'
    return 'same' if want == have else 'other'


def _pins_ref(cm):
    """How the config artifact of this machine's pins is asked for: by its name IN THE HOME'S OWN REPOSITORY. Asked by
    the name alone, a config of that name which another plugged repository brings - one whose content somebody else
    writes - would answer on a home that has none yet, and would be this machine's memory."""
    own = getattr(getattr(cm, 'repos', None), 'own_repo', None)
    own = own() if own is not None else None
    return '%s,%s:%s' % (own['alias'], own['uid'], PINS) if own and own.get('alias') and own.get('uid') else PINS


def _machine_pin(cm, row, key):
    """The key of a repository this machine opened against the one it kept the first time (the config artifact
    protection-pins of this home's own repository); another key is refused and said. So is a repository whose
    _cmr.yaml names no UID: the pins, the notes and what the machine remembers are lines of one dictionary, and a
    "UID" that is none could name any of them."""
    if not UID.match(str(row.get('uid') or '')):
        print('cMeta warning: the line "artifact:" of _cmr.yaml of the protected repository %s names no UID (16 hex '
              'digits): the repository stays locked' % row.get('alias'), flush = True)
        return False
    prev = set_keys({})
    _tls.opening = True
    try:
        r = cm.access({'category': 'config', 'command': 'get', 'arg1': _pins_ref(cm), 'con': False})
        data = ((r.get('loaded_files') or {}).get('data.json') or {}).get('data') if r.get('return') == 0 else None
        pins = dict(data) if isinstance(data, dict) else {}
        v = check_pin(pins, row['uid'], key)
        if v == 'kept':
            cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'meta': {row['uid']: pins[row['uid']]}, 'con': False})
        elif v == 'same' and pins.get(NEW_KEY + row['uid']) == pin_of(key) and not rekey_state(row['root']):
            # (the line of a key that was in force already when its command was cut: it has done its work. Left there,
            # it would take the key back by itself when a later key replaced it and somebody put this one's files back)
            cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'meta': {NEW_KEY + row['uid']: ''}, 'con': False})
        elif v == 'other' and pins.get(NEW_KEY + row['uid']) == pin_of(key):
            # (the key that a command of THIS machine made for the repository on its holder's word - cx protection
            # rekey - and put in force before it was cut: its pin takes the place of the pin of the key of before.
            # The line that says so is the machine's own, beside its pins: no file of the repository's folder
            # writes it)
            pins[row['uid']] = pin_of(key)
            cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'con': False,
                       'meta': {row['uid']: pins[row['uid']], NEW_KEY + row['uid']: ''}})
            v = 'same'
    finally:
        _tls.opening = False
        set_keys(prev)
    if v == 'other':
        print('cMeta warning: the key of the protected repository %s is not the one this machine kept when it first opened '
              'it - the repository stays locked (put in place by a writer of another key?); a new key is taken after its '
              'line is removed from the config artifact %s. A holder who took a new key for the repository on another '
              'machine (cx protection rekey) gives you the line that takes it here, with the whole fingerprint of that key '
              '(cx protection status %s --open says it there): cx protection take_key %s --pin=<fingerprint>'
              % (row['alias'], PINS, row['alias'], row['alias']), flush = True)
        return False
    # (the highest number of its sealed list that this machine saw, read with the pin: a list of a lower number that
    # lies in the folder is an older one for this process from here on)
    seen_number(row, number_kept(pins, row['uid']), mark_kept(pins, row['uid']))
    return True


LIST_NUMBER = 'sealed-list-number-'                     # + the repository's UID, in the artifact of the pins: the highest number of its sealed list that this machine saw - and, after a colon, the mark of the ONE older list that its owner took on purpose
A_NUMBER = re.compile(r'^([0-9]{1,15})(?::([0-9a-f]{64}))?\Z')


def number_kept(data, uid):
    """The highest number of the sealed list of the repository `uid` that this machine keeps (data: what the config
    artifact of the pins holds): 0 where it keeps none - no line, or an empty one -, None where the line holds what
    is no number as the engine writes one: what such a line said is not guessed."""
    v = (data or {}).get(LIST_NUMBER + str(uid))
    if v is None or v == '':
        return 0
    if isinstance(v, bool) or not isinstance(v, (str, int)):
        return None
    m = A_NUMBER.match(str(v))
    return int(m.group(1)) if m else None


def mark_kept(data, uid):
    """The mark that the line of the number carries after its colon: of the ONE older list that the owner of this
    machine took on purpose (forget_list_number) - the SHA-256 of that list's file. '' where the line carries none,
    or is no line as the engine writes one."""
    v = (data or {}).get(LIST_NUMBER + str(uid))
    m = A_NUMBER.match(v) if isinstance(v, str) else None
    return (m.group(2) or '') if m else ''


def _taken_on_purpose(uid, raw, seen):
    """Is the list whose file holds the bytes `raw` the ONE older list that the owner of this machine took on purpose?
    Its mark is kept with the machine's number, and counts while this process saw no higher number than the one
    kept with it (seen): a list that is read or written after it ends that word."""
    mark, number = _accepted.get(uid) or ('', 0)
    return bool(mark) and seen <= number and hashlib.sha256(raw).hexdigest() == mark


def seen_number(row, number, mark = ''):
    """The number that this MACHINE keeps of the sealed list of the row's repository (number_kept), taken as seen by
    this process too: a list of a lower number that lies in the folder is an older one from now on (_look_at_list),
    as after a list of that number was read - but for the ONE list whose mark the line carries (mark_kept). None -
    the machine's line is no number: no list of the repository counts. What this process kept of the list's file
    was weighed without that number, and is dropped."""
    with _list_lock:
        uid = row['uid']
        was, was_mark = _numbers_kept.get(uid, 0), (_accepted.get(uid) or ('', 0))[0]
        _numbers_kept[uid] = number
        if mark and number is not None:
            _accepted[uid] = (mark, number)
        else:
            _accepted.pop(uid, None)
        if number is None or was is None or number > _serials.get(uid, 0) or (mark or '') != was_mark:
            if number is not None and number > _serials.get(uid, 0):
                _serials[uid] = number
            p = _norm(os.path.join(row['root'], LIST_FILE))
            for ck in [c for c in _lists if c[0] == p]:
                del _lists[ck]


def number_of_this_machine(cm, row):
    """The number that this machine keeps of the sealed list of the row's repository, read now and taken as seen by
    this process (seen_number) - where the process did not read it yet: asked by a command before it WRITES a list
    in a repository that it did not open against its pin (one that gets a new key on the holder's word), so that
    the list goes on above the number and is no older one for the machine that made it. Where the machine's memory
    cannot be read at this moment, nothing is taken."""
    if row['uid'] in _numbers_kept:
        return
    data = _memory_read(cm)
    if isinstance(data, dict):
        seen_number(row, number_kept(data, row['uid']), mark_kept(data, row['uid']))


def older_list(uid):
    """(the number of the sealed list that lies in the folder of the repository `uid`, the highest number that this
    process - or this machine - saw of it; None in its place: the machine's line of the number is no number) where
    that list was refused at the last look for its number; else None."""
    return _older.get(uid)


def older_said(row):
    """The sentence for a sealed list that was refused for its number (older_list), with the one command by which
    the owner of the machine takes what lies in the folder on purpose - '' where the list of the row's repository
    was not refused so."""
    older = _older.get((row or {}).get('uid'))
    if not older:
        return ''
    if older[1] is None:
        return ('the line %s of the config artifact %s of this home is no number as the engine writes one. It keeps the '
                'highest number of the sealed list (%s) of this repository that this machine saw, and what it said is '
                'not guessed: no list counts until the line is emptied (look first: cx protection status "%s" --open): '
                'cx protection forget "%s" --list_number - from a shell; this machine then takes the number of the list '
                'that it sees next' % (LIST_NUMBER + row['uid'], PINS, LIST_FILE, row['root'], row['root']))
    return ('its sealed list (%s) has the number %d, and this machine saw the number %d of it: an OLDER state of the '
            'folder lies there - put back by a restore, a sync or a push, or by somebody who writes the folder. Where '
            'that was done on purpose (look first: cx protection status "%s" --open): cx protection forget "%s" '
            '--list_number - from a shell; this machine then takes that ONE list - every other older one stays refused -, '
            'and what is written after it goes on above the highest number that the machine saw (let the next write be '
            'a command of this shell: a program that is handed its keys - a server - keeps no number, and its write '
            'would be an older list for this machine again)'
            % (LIST_FILE, older[0], older[1], row['root'], row['root']))


def numbers_to_keep():
    """{repository UID: number}: the sealed lists of which this process saw a higher number than this machine keeps
    - of the repositories that it opened against their pin (_machine_pin), and not where the machine's line is no
    number."""
    if not _numbers_kept:
        return {}
    with _list_lock:
        return {u: _serials[u] for u, kept in _numbers_kept.items() if kept is not None and (_serials.get(u, 0) or 0) > kept}


NUMBERS_LOCK = '.numbers'                               # + the data file of the pins: what the engine locks wherever it writes a number line of this home - a hand's `config set` of the line takes no lock - (utils.files: a lock file <that>.lock, gone when the lock is let go) around its read of the line and its write


def _numbers_locked(path):
    """The lock of the number lines of the home whose pins lie in the data file `path`, taken - with the waiting time
    of every lock of the engine: what a writer of a line read before, it reads again under it, so that the line is
    compared and written with nothing in between. None where the lock cannot be taken at this moment (the folder
    cannot be written, or another program holds the lock for longer than a lock is waited for): nothing is written
    then."""
    if not path:
        return None
    try:
        from .utils import files as _files
        r = _files.lock_path(str(path) + NUMBERS_LOCK)
    except Exception:
        return None
    return r.get('file_lock') if isinstance(r, dict) and r.get('return') == 0 else None


def _numbers_freed(path, lock):
    """The lock of _numbers_locked let go (nothing where none was taken)."""
    if lock is None:
        return
    try:
        from .utils import files as _files
        _files.unlock_path(str(path) + NUMBERS_LOCK, lock)
    except Exception:
        pass


def keep_list_numbers(cm):
    """What numbers_to_keep names, written into the config artifact of this machine's pins: one line per repository
    (LIST_NUMBER), never a lower number than the line holds. Asked by the engine at the end of the outermost call
    of a thread: a command that wrote into a sealed-only repository, or that saw a higher number of its list than
    the machine kept, writes the line once - a call that saw nothing new writes nothing, and a home that opened no
    sealed-only repository is asked nothing. Returns what it wrote. What cannot be written at this moment is
    written by a later call; nothing is raised. The line is read and written under a lock of its own
    (_numbers_locked): two commands that end at the same moment leave the higher of their two numbers - what is
    written is decided by the read under the lock. A command that cannot take the lock within the engine's waiting
    time for a lock writes nothing (a later call keeps the number). A memory that cannot be read at this moment is
    no empty memory: nothing is written over it."""
    if not _numbers_kept or opening() or getattr(_tls, 'keeping', False):
        return {}
    more = numbers_to_keep()
    if not more:
        return {}
    prev = set_keys({})
    _tls.opening = _tls.keeping = True
    path = lock = None
    try:
        r = cm.access({'category': 'config', 'command': 'get', 'arg1': _pins_ref(cm), 'con': False})
        if r.get('return') != 0:
            return {}
        path = ((r.get('loaded_files') or {}).get('data.json') or {}).get('path')
        lock = _numbers_locked(path)
        if lock is None:
            return {}
        # (read again under the lock: what another process kept a moment ago is in it)
        r = cm.access({'category': 'config', 'command': 'get', 'arg1': _pins_ref(cm), 'con': False})
        if r.get('return') != 0:
            return {}
        data = ((r.get('loaded_files') or {}).get('data.json') or {}).get('data')
        data = data if isinstance(data, dict) else {}
        # (another process may have kept a higher number: the line is not written below what is read here, under
        # the lock; a line that is no number is left as it is - the next open says it)
        has = {u: number_kept(data, u) for u in more}
        lines = {u: n for u, n in more.items() if has[u] is not None and has[u] < n}
        if lines:
            r = cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'con': False,
                           'meta': {LIST_NUMBER + u: str(n) for u, n in lines.items()}})
            if r.get('return') != 0:
                return {}
        with _list_lock:
            for u, n in more.items():
                if has[u] is not None and _numbers_kept.get(u) is not None:
                    _numbers_kept[u] = max(_numbers_kept[u], n, has[u])
        return lines
    except Exception:
        return {}
    finally:
        _numbers_freed(path, lock)
        _tls.keeping = False
        _tls.opening = False
        set_keys(prev)


def forget_list_number(cm, uid, root):
    """The way back, on the word of the machine's owner alone (the command asks whether the call is a shell's; no key
    is needed): this machine takes the sealed list that lies in the folder `root` of the repository `uid` NOW,
    although it saw a higher number. The mark of that list - the SHA-256 of its file - is kept with the machine's
    number, raised by one: that ONE list counts; every other list below the number stays refused, the state that
    was left too; and what is written after it goes on above the number - 'taken' (asked again for the same list:
    nothing more is written). A line that is no number is emptied instead - the machine takes the number of the
    list that it sees next: 'emptied'. '' where the machine keeps no number of the repository, or no list lies in
    the folder: nothing is done. None when the config artifact could not be read or written at this moment
    (nothing is done then)."""
    if not UID.match(str(uid or '')):
        return ''
    done, number, mark = '', 0, ''
    prev = set_keys({})
    _tls.opening = True
    path = lock = None
    try:
        r = cm.access({'category': 'config', 'command': 'find', 'arg1': _pins_ref(cm), 'con': False})
        if r.get('return') == 0 and r.get('artifacts'):
            r = cm.access({'category': 'config', 'command': 'get', 'arg1': _pins_ref(cm), 'con': False})
            if r.get('return') != 0:
                return None
            # (the line is read again and written under the lock of the number lines, as a command that keeps a
            # number does it: a number that such a command keeps at this moment is not written over)
            path = ((r.get('loaded_files') or {}).get('data.json') or {}).get('path')
            lock = _numbers_locked(path)
            if lock is None:
                return None
            r = cm.access({'category': 'config', 'command': 'get', 'arg1': _pins_ref(cm), 'con': False})
            if r.get('return') != 0:
                return None
            data = ((r.get('loaded_files') or {}).get('data.json') or {}).get('data')
            data = data if isinstance(data, dict) else {}
            line = None
            if data.get(LIST_NUMBER + uid) not in (None, ''):
                number = number_kept(data, uid)
                if number is None:
                    line, done = '', 'emptied'
                else:
                    mark = list_mark(root)
                    if mark and mark == mark_kept(data, uid):
                        done = 'taken'                  # (asked again for the same list: the line stays as it is)
                    elif mark:
                        number += 1
                        line, done = '%d:%s' % (number, mark), 'taken'
            if line is not None:
                r = cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'meta': {LIST_NUMBER + uid: line}, 'con': False})
                if r.get('return') != 0:
                    return None
        elif r.get('return') not in (0, 16):
            return None
    finally:
        _numbers_freed(path, lock)
        _tls.opening = False
        set_keys(prev)
    if done:
        with _list_lock:
            _older.pop(uid, None)
            _taken.pop(uid, None)
            if done == 'emptied':
                _serials.pop(uid, None)
                _accepted.pop(uid, None)
                if uid in _numbers_kept:
                    _numbers_kept[uid] = 0
            else:
                _accepted[uid] = (mark, number)
                _serials[uid] = max(_serials.get(uid, 0), number)
                if _numbers_kept.get(uid) is not None:
                    _numbers_kept[uid] = max(_numbers_kept.get(uid, 0), number)
            _lists.clear()
    return done


NOTE = 'written-back-'                                  # + note_name(root), in the artifact of the pins


def list_mark(root):
    """What tells one sealed list from every other, with no key: the SHA-256 of its file - '' when there is none,
    when no plain file lies under its name (a pipe is not waited for: _read), and when it cannot be read."""
    try:
        return hashlib.sha256(_read(os.path.join(root, LIST_FILE))).hexdigest()
    except OSError:
        return ''


NOTE_HOURS = 24                                         # how long a note counts for the list it names: an unprotect and its protect are one piece of work
NOTE_NO_LIST = '-'                                      # in the place of a list's mark: a note that names no list


def note_name(root):
    """What a machine's note of a repository is kept under: the repository's FOLDER, as the path this cMeta home
    plugged it at gives it (root: what the home's own list of repositories answers for it). No file of the folder says
    it: the UID line of _cmr.yaml and the key file are words that somebody who writes the folder changes, and one key
    may open two folders of a home. A note follows its folder: a repository plugged at another path, or moved, has
    none there, and whatever protect finishes in a folder takes the note kept under it away - also the protect of
    another repository whose files were put there. So a note decides the round trip with no flag and nothing
    else: what keeps a repository sealed-only is what the machine remembers for good (machine_memory)."""
    return hashlib.sha256(_norm(root).encode('utf-8', 'surrogatepass')).hexdigest()


def machine_note(cm, name):
    """The note THIS machine keeps of the sealed list it wrote when it wrote a sealed-only repository back in clear
    (unprotect): '<the mark of that list>@<when, seconds>' - with NOTE_NO_LIST in the place of the mark once a protect
    here has used it (it names no list then, and says only that this machine wrote the repository in that folder
    back) -, '' when there is none or it cannot be read. Kept beside the keys' pins, in the config artifact of the
    home's own repository: outside the repository's folder. `name`: note_name(root). Only read: a home that has no
    such artifact yet gets none by this."""
    prev = set_keys({})
    _tls.opening = True
    try:
        r = cm.access({'category': 'config', 'command': 'find', 'arg1': _pins_ref(cm), 'con': False})
        if r.get('return') != 0 or not r.get('artifacts'):
            return ''
        r = cm.access({'category': 'config', 'command': 'get', 'arg1': _pins_ref(cm), 'con': False})
        data = ((r.get('loaded_files') or {}).get('data.json') or {}).get('data') if r.get('return') == 0 else None
        return str((data if isinstance(data, dict) else {}).get(NOTE + name) or '')
    finally:
        _tls.opening = False
        set_keys(prev)


def keep_machine_note(cm, name, mark):
    """The note (kept under `name`, as machine_note says) written for the list with this mark (list_mark;
    NOTE_NO_LIST: for no list), with the time - or, mark '', taken away. True when the config artifact took it."""
    prev = set_keys({})
    _tls.opening = True
    try:
        r = cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm),
                       'meta': {NOTE + name: ('%s@%d' % (mark, int(time.time()))) if mark else ''}, 'con': False})
        return r.get('return') == 0
    finally:
        _tls.opening = False
        set_keys(prev)


def put_machine_note_back(cm, name, note):
    """The note that a protect read (machine_note) and used, written back AS IT WAS - with its own time: the protect
    could not read the sealed list at that moment, decided nothing by it and wrote nothing, and the protect of a
    moment later counts on the note as this one would have. True when the config artifact took it."""
    prev = set_keys({})
    _tls.opening = True
    try:
        r = cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'meta': {NOTE + name: str(note or '')}, 'con': False})
        return r.get('return') == 0
    finally:
        _tls.opening = False
        set_keys(prev)


def note_is_for(note, mark, any_age = False):
    """Whether a machine's note is for the sealed list with this mark - and, unless any_age, was written within the
    last NOTE_HOURS hours by this machine's clock (an older note, or one from a time to come, is no word any more)."""
    noted, _, at = str(note or '').partition('@')
    if not noted or noted == NOTE_NO_LIST or not mark or noted != mark:
        return False
    if any_age:
        return True
    try:
        age = time.time() - int(at)
    except ValueError:
        return False
    return 0 <= age <= NOTE_HOURS * 3600


def note_names_a_list(note):
    """Whether a machine's note still names the list of its unprotect (one that a protect has used names none)."""
    return str(note or '').partition('@')[0] not in ('', NOTE_NO_LIST)


KNOWN_KEY = 'sealed-only-key-'                          # + pin_of(key), in the artifact of the pins: the repository of this key is sealed-only
KNOWN_AT = 'sealed-only-at-'                            # + note_name(root): this folder holds a sealed-only repository - '<pin of its key>@<when>@<its UID>'
AT_LINE = re.compile(r'^[0-9a-f]{64}@[0-9]{1,12}@[0-9a-f]{16}\Z')     # ... the whole of such a line (or it is empty: a hand emptied it)


def _memory_of_a_lookup(cm):
    """What _memory_read answers, read for a LOOKUP (memory_now) - with no call into a category, so that nothing of
    the call is set aside for it: neither its keys nor its scope, which lives on the engine object and is the
    scope of every thread that works through it. The artifact is asked of the index of the config category - the
    record of the pins' name in the home's own repository (as _pins_ref names it), whatever the scope of the call
    hides: the machine's memory is the machine's - and its data file is read as it lies there. That repository is
    known by its folder, never by a name or a UID (Repos.own_repo): the record must name it AND lie in its folder
    (Repos.in_own_repo). The same answers: {} when this home has none yet (no such artifact, or one with no data
    file), None when it is there and cannot be read or holds what is no dictionary - and where the home's own
    repository is not known, or the index holds what cannot be: two records of the name there, or a record that
    names that repository and lies elsewhere."""
    from .utils import files as _files

    repos = cm.repos
    own = repos.own_repo()
    if not own or not own.get('uid'):
        return None
    r = repos.find_in_index('config', None, PINS, None, repos = [own['uid']], only_uids = True, scope = False)
    if r.get('return') == 16:
        return {}
    if r.get('return') != 0:
        return None
    uids = r.get('artifact_uids') or []
    if not uids:
        return {}
    if len(uids) > 1:
        return None
    record = ((r.get('index') or {}).get(repos.KEY_INDEX_UIDS) or {}).get(uids[0]) or {}
    if not repos.in_own_repo(record, own):
        return None
    file = os.path.join(str(record['path']), 'data.json')
    if not os.path.isfile(file):
        return {}
    r = _files.safe_read_file(file, fail_on_error = False)
    data = r.get('data') if r.get('return') == 0 else None
    return dict(data) if isinstance(data, dict) else None


def _memory_read(cm):
    """What the data file of the config artifact of this machine's pins holds, as it is: a dictionary - {} when this
    home has none yet (no such artifact, or one with no data file) -, None when it is there and cannot be read or
    holds what is no dictionary. Only read. (What the lines say is machine_memory's to look at.) A command reads
    it through the config category; the reading of a lookup (remembering) makes no call into a category:
    _memory_of_a_lookup."""
    if remembering():
        return _memory_of_a_lookup(cm)
    prev = set_keys({})
    _tls.opening = True
    try:
        r = cm.access({'category': 'config', 'command': 'find', 'arg1': _pins_ref(cm), 'con': False})
        if r.get('return') == 16 or (r.get('return') == 0 and not r.get('artifacts')):
            return {}
        if r.get('return') != 0:
            return None
        found = r.get('artifacts') or []
        r = cm.access({'category': 'config', 'command': 'get', 'arg1': _pins_ref(cm), 'con': False})
        if r.get('return') != 0:
            return None
        data = ((r.get('loaded_files') or {}).get('data.json') or {}).get('data')
        if isinstance(data, dict):
            return dict(data)
        if data is not None:
            return None
        # nothing was read: an artifact with no data file remembers nothing yet - one whose data file is there and
        # holds no dictionary (`null`) is not that
        folder = str((found[0] or {}).get('path') or '') if isinstance(found[0], dict) else ''
        return None if not folder or os.path.isfile(os.path.join(folder, 'data.json')) else {}
    finally:
        _tls.opening = False
        set_keys(prev)


def odd_lines(data, root = None):
    """The folders' lines (KNOWN_AT) of what the config artifact of this machine's pins holds that are neither empty
    nor '<pin>@<when>@<UID>' as the engine writes one - a hand changed or cut them: their names, sorted. With
    `root`: the line of that folder alone."""
    only = KNOWN_AT + note_name(root) if root is not None else None
    return sorted(str(n) for n, line in (data or {}).items()
                  if str(n).startswith(KNOWN_AT) and only in (None, str(n)) and line not in ('', None) and not AT_LINE.match(str(line)))


def machine_memory(cm, root = None):
    """What the config artifact of this machine's pins holds - the pins, the notes (NOTE) and what the machine
    remembers for good of sealed-only repositories (KNOWN_KEY, KNOWN_AT) - as a dictionary: {} when this home has
    none yet - no such artifact (one whose folder was removed is not told from one that never was), or one with no
    data file; None when it is THERE and cannot be read, or its data file holds what is no dictionary, or the line
    of a folder in it (KNOWN_AT) is neither empty nor '<pin>@<when>@<UID>': what such a line said of its folder is
    not guessed (a command that must not end less strict than the machine knows does nothing then, and names the
    line: memory_fault). A command about ONE folder gives `root`: it reads the line of no other folder, and the
    line of another folder does not stop it; without `root`, any such line does. Only read: a home that has no
    such artifact yet gets none by this."""
    data = _memory_read(cm)
    return None if data is None or odd_lines(data, root) else data


def memory_fault(cm, root = None):
    """What a command adds where it says that this machine's memory cannot be read (machine_memory answered None):
    the lines of folders (with `root`: of that folder) that are not as the engine writes them, by their names
    alone, and the command that empties them - '' when that is not what stops the reading. (The command is not the
    sentence's last word: an error ends with "!" on the command line, and a "!" copied with the command would be
    written into the line.)"""
    names = odd_lines(_memory_read(cm), root)
    if not names:
        return ''
    return ('. Not as the engine writes it ("<pin>@<when>@<UID>"): the line%s %s of that artifact - what such a line '
            'said of its folder is not guessed. To empty %s: cx config set %s %s (then again - look first at what the '
            'folder holds: cx protection status; a protect that ends sealed-only writes the line of its folder anew)'
            % ('' if len(names) == 1 else 's', ', '.join(names), 'it' if len(names) == 1 else 'them', _pins_ref(cm),
               ' '.join('"--meta.%s="' % n for n in names)))


def known_key(memory, pin):
    """Whether this machine remembers that the repository of the key with this pin is sealed-only (memory:
    machine_memory)."""
    return bool(pin) and bool((memory or {}).get(KNOWN_KEY + pin))


def known_at(memory, root):
    """The pin of the key of the sealed-only repository that this machine remembers in this folder (root: what
    the home's own list of repositories answers for it, as note_name takes it) - '' when it remembers none there."""
    return str((memory or {}).get(KNOWN_AT + note_name(root)) or '').partition('@')[0]


def known_uid(memory, root):
    """The UID of the sealed-only repository that this machine remembers in this folder - '' when it remembers none
    there (a folder's line always holds its UID: machine_memory reads no other)."""
    parts = str((memory or {}).get(KNOWN_AT + note_name(root)) or '').split('@')
    return parts[2] if len(parts) > 2 and UID.match(parts[2]) else ''


def keep_known(cm, memory, root, pin, uid = ''):
    """This machine remembers from now on, for good, that the repository of the key with this pin is sealed-only
    and that this folder holds it, with its UID (memory: machine_memory as read just before - nothing is written
    when it says all of that already). True when it is kept. The caller asks this on what a key vouched for or on
    the holder's own word alone - never on a word of the folder's clear files, which whoever writes the folder
    writes. The engine takes neither line away; it writes the folder's line anew when the holder says that what
    the folder holds now - another key, another UID - belongs there. What is no UID is not kept (False): a
    folder's line always holds the UID of its repository."""
    if not UID.match(str(uid or '')):
        return False
    if known_key(memory, pin) and known_at(memory, root) == pin and known_uid(memory, root) == uid:
        return True
    prev = set_keys({})
    _tls.opening = True
    try:
        r = cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'con': False,
                       'meta': {KNOWN_KEY + pin: str((memory or {}).get(KNOWN_KEY + pin) or int(time.time())),
                                KNOWN_AT + note_name(root): '%s@%d@%s' % (pin, int(time.time()), uid)}})
        return r.get('return') == 0
    finally:
        _tls.opening = False
        set_keys(prev)


def take_new_pin(cm, uid, key, old):
    """The pin this machine keeps under a repository's UID replaced by the pin of a NEW key that this machine has
    just made for the repository on its holder's word - when the pin it keeps there is `old` (the key it remembered
    for the folder), or none. `uid` is the UID that the machine REMEMBERS for the folder (known_uid), never one
    that a file of the folder says now: that could be the UID of another repository of the home, whose pin would
    be replaced. True when the pin of the new key is the one kept now; False when another key is pinned under that
    UID (it stays), when it is no UID, or when the pin could not be written."""
    new = pin_of(key)
    if not UID.match(str(uid or '')):
        return False
    prev = set_keys({})
    _tls.opening = True
    try:
        r = cm.access({'category': 'config', 'command': 'get', 'arg1': _pins_ref(cm), 'con': False})
        data = ((r.get('loaded_files') or {}).get('data.json') or {}).get('data') if r.get('return') == 0 else None
        have = str((data if isinstance(data, dict) else {}).get(uid) or '')
        if have == new:
            return True
        if have and have != old:
            return False
        r = cm.access({'category': 'config', 'command': 'set', 'arg1': _pins_ref(cm), 'meta': {uid: new}, 'con': False})
        return r.get('return') == 0
    finally:
        _tls.opening = False
        set_keys(prev)


def keep_protected(cm, root, uid, sealed_only):
    """This machine keeps from now on that the folder `root` holds the protected repository `uid` (sealed-only or
    not): one word (KEPT) of the folder's own line in the list of the repositories of the cMeta home - the home's
    file, written by the engine alone, which no file of the folder changes. While it is kept the folder IS that
    repository for every call, whatever its clear files say (_Home.look, a row's 'gone'). The caller asks this on
    what a key file of the folder that opened for a key of this machine vouched for (remember_opened), or on the
    holder's own word (protect) - not on a word of the folder's clear files alone. True when it is kept (nothing
    is written when the line says all of it already)."""
    repos = getattr(cm, 'repos', None)
    if repos is None or not UID.match(str(uid or '')):
        return False
    for r in rows():
        if r['cmp'] == _norm(root) + os.sep and r.get('kept') == {'uid': uid, 'sealed_only': bool(sealed_only)}:
            return True
    r = repos.keep_in_line(root, KEPT, {'uid': uid, 'sealed_only': bool(sealed_only), 'at': int(time.time())})
    refresh()
    return r.get('return') == 0 and bool(r.get('lines'))


def forget_protected(cm, root):
    """What keep_protected kept of the folder `root` taken away: the folder is what its files say from now on.
    Asked by the command that writes a repository back in clear (a holder's, with the key) and by the one that
    makes this machine forget a folder (a shell's alone). True when the list keeps nothing of it now."""
    repos = getattr(cm, 'repos', None)
    if repos is None:
        return False
    r = repos.keep_in_line(root, KEPT, None)
    refresh()
    return r.get('return') == 0


def _says_protected(row):
    """Whether the _cmr.yaml of the row's folder holds the block "protected:" (an empty one counts): asked of the
    row, and of the file where the row's block holds nothing."""
    if row.get('block'):
        return True
    c = _read_cmr(row['root'])
    return bool(c) and c[2] is not None


def remember_opened(cm, row, key):
    """A repository that this machine has just OPENED - its key file opened for a key of this machine, named this
    repository, and gave the key that the machine pinned - is kept as a protected repository of its folder
    (keep_protected): sealed-only where it was kept so already, or where the folder's block says so and its sealed
    list opens with the key (only a holder writes a list that opens). Nothing is kept of a folder whose _cmr.yaml
    holds no block "protected:" - a repository that its holder wrote back in clear keeps its key file, and a command
    that opens that file must not lock the folder again; the protect that writes the block keeps the word itself."""
    kept = row.get('kept')
    if kept is None and 'listed' not in row:
        # (a row that a command read from the folder's file itself: what the home's list keeps is asked of the home)
        kept = ([x.get('kept') for x in rows() if x['cmp'] == row['cmp']] or [None])[0]
    kept = kept or {}
    if kept.get('uid') == row['uid'] and (kept.get('sealed_only') or not strict(row)):
        return True
    if not _says_protected(row):
        return False
    sealed_only = bool(kept.get('sealed_only')) and kept.get('uid') == row['uid']
    if not sealed_only and strict(row):
        try:
            sealed_only = sealed_list(row, key) is not None
        except Exception:
            sealed_only = False
    return keep_protected(cm, row['root'], row['uid'], sealed_only)


def forget_machine_keys():
    """What machine_keys opened and kept in this process's memory is dropped (a process that must not open by
    itself - a server - asks this once; a later machine_keys opens again)."""
    _machine.clear()


def machine_keys(cm):
    """{uid: key} of the protected repositories that open with a key of this machine kept without a passphrase.
    Tried once per repository and process."""
    out = {}
    if rows() and not sodium_ok():
        say_no_sodium()
        return out
    for r in rows():
        if r.get('strange'):
            # (not as the home registered it: no key is opened there, and nothing is kept of one)
            if r['cmp'] not in _said_strange:
                _said_strange.add(r['cmp'])
                print('cMeta warning: the protected repository in %s stays locked - %s' % (r['root'], not_as_registered(
                    r['uid'], TWICE if r.get('twice') else r['registered'],
                    lines_naming(r['root'], list_of(cm)) if r.get('twice') else None).replace('nothing is done in this folder, and no key is opened',
                                                                                             'nothing of it is opened')), flush = True)
            continue
        if r.get('gone'):
            # (no longer what this machine remembers of it: no key is opened there, and the command says why)
            if r['cmp'] not in _said_strange:
                _said_strange.add(r['cmp'])
                print('cMeta warning: the protected repository in %s stays locked - %s' % (r['root'], gone_said(r)), flush = True)
            continue
        if r['uid'] in _machine:
            if _machine[r['uid']]:
                out[r['uid']] = _machine[r['uid']]
            continue
        got = {}
        prev = set_keys({})
        _tls.opening = True
        try:
            x = cm.access({'category': 'protection', 'command': 'open', 'arg1': os.path.join(r['root'], KEY_FILE),
                           'unattended': True, 'into': got, 'con': False})
        finally:
            _tls.opening = False
            set_keys(prev)
        content, key = ((got.pop('content', b'') or b'') if x.get('return') == 0 else b''), ''
        if content:
            try:
                # (the UID that the folder's file names - the registered one wherever the home registered a
                # name for the folder: asked above)
                key = key_in_file(content, r['uid'])
            except Refused as e:
                print('cMeta warning: the protected repository in %s stays locked - %s' % (r['root'], e), flush = True)
            content = None
        if key and not _machine_pin(cm, r, key):
            key = ''
        if key:
            remember_opened(cm, r, key)
            if strict(r) and r['cmp'] not in _said_strange:
                # (sealed-only, and no list that opens: nothing of it is read with this key either - said once. A list
                # that cannot be read at this moment is not "no list": said as what it is, and asked again by the next
                # command of this process)
                try:
                    opens, why = list_look(r, key)
                except Exception:
                    opens, why = None, 'closed'
                if opens is None and why == 'unread':
                    print('cMeta warning: nothing of the protected repository in %s is read at this moment - its sealed list '
                          '(%s) cannot be read (another program has the file for itself, or the drive does not answer): '
                          'again in a moment' % (r['root'], LIST_FILE), flush = True)
                elif opens is None and older_list(r['uid']):
                    _said_strange.add(r['cmp'])
                    print('cMeta warning: nothing of the protected repository in %s is read - %s' % (r['root'], older_said(r)), flush = True)
                elif opens is None:
                    _said_strange.add(r['cmp'])
                    print('cMeta warning: nothing of the protected repository in %s is read - it is sealed-only, and its sealed '
                          'list (%s) is not there or does not open with its key (cx protection status "%s" says how it is put '
                          'right)' % (r['root'], LIST_FILE, r['root']), flush = True)
        _machine[r['uid']] = key
        if key:
            out[r['uid']] = key
    return out


def opening():
    return getattr(_tls, 'opening', False)


def index_run_noted():
    """Asked by every index run at its start: a run that is made WHILE the keys of the machine are being opened (the
    engine builds or mends its index by itself for the lookups of that opening) holds no key - noted for the call
    that opens them (indexed_while_opening)."""
    if opening():
        _tls.indexed_while_opening = True


def indexed_while_opening():
    """Whether an index run was made while this thread opened the keys of the machine (asked once: then no more)."""
    v = getattr(_tls, 'indexed_while_opening', False)
    _tls.indexed_while_opening = False
    return v


def open_roots():
    """The folders of the protected repositories that open for the current call (it holds their key)."""
    return [r['root'] for r in rows() if key_of(r)]


def opens_now(cm):
    """For a command line on a machine whose keys open by themselves (AUTO_ENV): the protected repositories of the
    home that open with a key of this machine NOW and whose key the current call does not hold yet - a repository
    that came into the home's list after the command line started (a plug, a pull), a folder that took its new
    name. Their keys are opened for the call. Returns (the folders of those repositories, what puts the keys of the
    call back as they were), or None where nothing changes: no such machine, a call whose keys were HANDED to it (a
    server's call for a person opens nothing by itself), keys that are being opened at this moment, a home without
    a protected repository, nothing more that opens."""
    if os.environ.get(AUTO_ENV, '').strip().lower() not in ('yes', 'on', 'true', '1') or opening() or keys_handed():
        return None
    refresh()
    home_of(cm)
    if not rows():
        return None
    cur = keys()
    more = machine_keys(cm)
    new = {u: k for u, k in more.items() if (cur or {}).get(u) != k}
    roots = [r['root'] for r in rows() if r['uid'] in new and not r.get('strange') and not r.get('gone')]
    if not roots:
        return None
    merged = of_the_machine(cur or {})
    merged.update(new)
    prev = set_keys(merged)
    return roots, (lambda: set_keys(prev))


def index_with_what_opens_now(cm):
    """An index run that a command made where it held no key of a protected repository yet is made AGAIN over the
    repositories that open now, with their keys (opens_now): what the index holds of them is then what a holder's
    run reads, not what their clear files say. Returns the answer of that run, or None where there was nothing to
    do."""
    got = opens_now(cm)
    if got is None:
        return None
    roots, put_back = got
    try:
        return cm.repos.index(clean = False, con = False, add_repo_paths = roots)
    finally:
        put_back()
