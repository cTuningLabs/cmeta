"""
Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.

Two copies of ONE repository give each other what each lacks, without git (`cx repo exchange`), and the list of what a
copy held (`cx repo entries`). Two folders on one machine; the same UID in both `_cmr.yaml`.

THE LIST (LIST_FILE, at the root of each copy) is only ever added to. One line of JSON per version of a file that the
copy held - path, sha256, size, when and on which machine that version was first seen -, a line for a file that went,
and a MARK at the end of each run. A copy of the folder made by hand carries the list with it; an exchange never carries
it (each list says what its own copy held). It holds paths and hashes alone: of a protected repository the names that are
readable anyway and the hashes of sealed bytes; a file that waits there in clear is not listed (its hash would tell its
content to whoever can guess it).

WHICH VERSION FOLLOWS WHICH (Plan._who) is read from CHANGES, never from clocks. Every change of a file that a run finds
gets a name of its own (`change`), and each list keeps, per file, which changes the version that lies there takes into
account: those that its own copy went through, and those that it learned from another copy with a version that came from
there (`knows`). One version follows another where its side knows every change that the other side knows, and one more.
Where each side has a change that the other one does not know, nobody can say which is newer: a CONFLICT, and nothing is
replaced. So is a version that follows by the lists and yet looks like one that was put back: the very bytes that the other
side had before, an empty file, one that breaks off (_looks_broken).

A LIST THAT LIES SOMEWHERE ELSE than where it was written last (its `place`) came with a copy of the folder - made by hand,
by a program that was stopped half way, by a sync that carries the list and leaves files. What is found there now against
such a list is not known to follow it: a file that is missing was never there (it comes, and is no removal), one that
differs is a conflict. What is written after that run counts as ever.

NOTHING IS LOST. A file is put where nothing lies, or in the place of a version that it is known to follow, and what lay
there is put into the home's own keep first (Keep) - as is a file whose removal is taken on a word.

A DATED FILE (`ck/<day>[.<tag>]/<file>`) that is plain data is no conflict where nobody can say which version is newer
(Plan._both): both are kept, on both sides - one at the path, the other one beside it, under a name that says of which file it
is a version, when that was written, and what it holds (cmeta.protected.version_name). Bytes are copied, never merged: the reader
of dated entries says where the two differ. Which of them lies at the path is a guess - the one that was written later -, and
no value hangs on it. From then on they are files like any others: a version beside the file that a person removed or changed
goes the way of every file. A dated file that went on one side and changed on the other comes back.

WHICH VALUES SOMEBODY WROTE OVER. Two versions of a file differ where ONE side changed a value, too. So a list also keeps, of a
dated YAML or JSON file, 12 digits per value (cmeta.exchange_data.digits_of_values), which change wrote each of them, and which of
these writings somebody wrote over (`says`, `wrote`, `over`): sets that only grow, and that two lists give each other whole
(Entries.meet). A value was written over when every known writing of it was: so one that two people wrote, or that somebody writes
again, is not lost with the first. Where a file is kept in two versions, _versions.yaml of its entry names those values of each
version (Plan._tell), and the reader asks a person about the others alone.

CODE IS NOT DATA (cmeta.exchange_data): what is not known as plain data is said and left, unless a word says so. The code of
one category moves as a whole or not at all.

A PROTECTED REPOSITORY travels sealed. Without its key: what one side lacks, and what follows - unseen: what a sealed file says
is only looked at where the key opens, and before it moves. A SEALED-ONLY one is read by its sealed list, which a holder
alone writes: without the key it follows the other side as far as that list goes, and in one step - every file that has to
be replaced is ready before the first one is, and all are put back where one of them cannot be; with the key the two lists
become one. A holder's word for the code stays with the bytes that it was given for. Two key files that differ need the key:
another repository key is refused, and so is a repository that is taking a new one.

Standard library only (libsodium as cmeta.protected reaches it, for a call that holds a key).
"""

import datetime
import fnmatch
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import time
import unicodedata

from . import protected as pr
from .exchange_data import code_in, looked_into, parsed, digits_of_values, FIRST
from .exchange_data import plain_name as _plain
from .utils import files as _files

LIST_FILE = '.cmeta-entries.jsonl'
KEEP_ALIAS = 'cmeta-exchange-kept'                      # the artifact of a home that takes what is replaced or removed: it belongs to that home, and stays there
STAGE = '.cmeta-exchange'                               # files on their way, in the copy that gets them; empty between two runs
FORMAT = 'cmeta-entries-1'
VERSIONS = '_versions.yaml'                             # in a dated entry with a file that is kept in two versions: the values that somebody wrote over (Plan._told)
SAYS, MOST_SAID = ('.yaml', '.yml', '.json'), 256 * 1024     # a dated file that is asked for its values, and up to which size
DESCRIPTOR = '_cmr.yaml'
HERE, THERE = 'here', 'there'
TEMPORARY = re.compile(r'\.tmp-[0-9a-f]{8}\Z')           # what a killed writer of the engine leaves beside a file
RESERVED = re.compile(r'\A(con|prn|aux|nul|com[0-9\u00b9\u00b2\u00b3]|lpt[0-9\u00b9\u00b2\u00b3]|conin\$|conout\$)\Z')

SEALED_NAMES = frozenset([pr.KEY_FILE, pr.LIST_FILE])
MOVES = frozenset(['new', 'newer', 'twice', 'both', 'told', 'back', 'remove'])    # what a run does; everything else is said and left

TO_SETTLE = ('make the file the same on both sides - copy the version that counts over the other one, or put into both what each of them says -, then the '
             'same command; a file that went on one side: remove it on the other side too, or bring it back (--bring_back --only=<path>)')
SEALED_TOO = ('a sealed file: write the same text on both sides where the key opens, do not copy the sealed file over the other one - the exchange takes one of '
              'the two for both')
WHAT_DIFFERS = 'cx <category> ck <artifact> says what differs'
CLOSE_IT = 'another program may hold it open, or it is read-only: close the program, then the same command'


class Refused(ValueError):
    """The whole exchange is refused: nothing was moved."""


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _sha(data):
    return hashlib.sha256(data).hexdigest()


###########################################################################################################
# a name, and what lies under it

def _own_name(name):
    """Whether a name at the top of a copy is the exchange's own, or the work of a new repository key: never listed, never
    moved."""
    low = name.casefold()
    return low.startswith((LIST_FILE, STAGE)) or pr._rekey_name(low)


def name_fault(place):
    """Why a path of one copy is no path of the other, or ''. The names of every system count, not of this one alone:
    a repository goes from one system to another."""
    if not place or place.startswith('/') or '\\' in place or re.match(r'\A[A-Za-z]:', place):
        return 'a path that leaves the repository'
    for name in place.split('/'):
        if name in ('', '.', '..'):
            return 'a path that leaves the repository'
        if any(ord(c) < 32 or c in '<>:"|?*' or unicodedata.category(c) == 'Cs' for c in name) or name[-1] in ' .':
            return 'a name that not every system can hold'
        plain = ''.join(c for c in unicodedata.normalize('NFKC', name) if unicodedata.category(c) != 'Cf').casefold()
        if RESERVED.match(plain.split('.')[0].strip()):
            return 'a name that Windows reserves'
        if plain.rstrip(' .') == '.git' or re.match(r'\Agit~[0-9]', plain):
            return 'a name that stands for the folder of git'
    if _own_name(place.split('/')[0]):
        return 'a name that the engine keeps for itself'
    return ''


def _key_of_name(place):
    return unicodedata.normalize('NFC', place).casefold()


def _upto(place):
    """a, a/b, a/b/c of the path a/b/c."""
    parts = place.split('/')
    return ['/'.join(parts[:i]) for i in range(1, len(parts) + 1)]


def _inside(base, place):
    """A path as the folder of the content (`subdir:` of the descriptor) sees it."""
    return place[len(base):] if place.startswith(base) else place


def _is_code(base, place):
    """Whether a path lies in a folder of category definitions."""
    parts = _inside(base, place).split('/')
    return len(parts) > 1 and parts[0].casefold() in pr.CODE_FOLDERS


###########################################################################################################
# the list

def _place_of(root):
    """What says that a list still lies where it was written: the path on this machine, and the folder itself - its number
    on the drive and the second in which it was made. On Windows the serial number of the drive too: the root
    folder of every drive has the same number there, and two drives can get one letter. Hashes: the list is readable text that travels."""
    st = os.stat(root)
    born = getattr(st, 'st_birthtime', None)
    if born is None and os.name == 'nt':
        born = st.st_ctime
    def said(*x):
        return _sha('|'.join(str(y) for y in x).encode('utf-8', 'replace'))[:16]
    return {'path': said(platform.node(), os.path.normcase(os.path.realpath(root))), 'folder': said(st.st_ino, st.st_dev & 0xffffffff) if os.name == 'nt' else said(st.st_ino),
            'born': int(born) if born else 0}


def _one_place(x, y):
    """Whether two places are one: the same folder of the drive - under the same path, or (a drive that has another letter
    now) made in the same second. A copy of a folder is another folder."""
    return x.get('folder') == y.get('folder') and (x.get('path') == y.get('path') or bool(y.get('born')) and x.get('born') == y.get('born'))


class Entries:
    """The list of one copy: its file as it is, and the lines that this run adds."""

    def __init__(self, root, machine = None):
        self.root, self.path = root, os.path.join(root, LIST_FILE)
        self.machine = machine or platform.node() or 'unknown'
        self.run = os.urandom(8).hex()                  # what names the changes that this look finds
        self.lines = []                                 # to be added
        self.held = {}                                  # {path: [(number of the line, sha256 or None: it went, its change, what it learned, whether it begins anew)]}
        self.known = {}                                 # {path: {change: the sha256 that it made, or None}}: what the version that lies there takes into account
        self.first = {}                                 # {(path, sha256): (seen, machine, written)}
        self.says, self.side = {}, None                 # {(path, sha256): the values of a dated file, 12 digits each}; the copy that is asked for them
        self.wrote, self.over = {}, {}                  # {a dated file: {(the change that wrote it, a value)}} of all its versions, and which of these writings somebody wrote over
        self.marks = {}                                 # {mark: (number of the line, {side: the number of its sealed list then})}
        self.cut = False                                # ... as the file said it when this run began
        self.unfinished = False                         # an exchange began here and did not come to its mark
        self.began = set()                              # every exchange that began here (one that was stopped between the marks of the two lists is known to both)
        self.places = []                                # where this list was written, since it began or came here with a copy
        self.met = []                                   # [(the place of another copy, the mark of an exchange with it)]
        self.lost, self.last = False, None              # the other copy knows an exchange with this one that is not in this list, and which was the last
        self.doubted = 0                                # files that were found different from a list that came with a copy
        self.odd = 0                                    # lines that cannot be read
        self.n = 0
        self.there = os.path.lexists(self.path)
        if self.there and (_files.is_link(self.path) or not os.path.isfile(self.path)):
            raise Refused('%s is no plain file (a link, a folder): somebody put it there - remove it' % self.path)
        self.torn = False
        if self.there:
            with open(self.path, 'rb') as f:
                raw = f.read()
            self.torn = bool(raw) and not raw.endswith(b'\n')
            for line in raw.split(b'\n'):
                if line.strip():
                    self._take(line)
        self.cut = self.unfinished
        self.place = _place_of(root)
        self.elsewhere = self.there and not any(_one_place(x, self.place) for x in self.places)
        self.alone = not self.met                       # (as the file said it: this copy never exchanged anything, nobody else knows what it calls its changes)

    def weigh(self, other):
        """Whether this list is the one that exchanged with the other copy the last time. It is not where it was lost, cut short, or
        an older one was put back: what this copy did since is not in it then, and a version here that looks old may be the newest."""
        last = [mark for place, mark in other.met if _one_place(place, self.place)]
        self.lost = bool(last) and last[-1] not in self.marks and last[-1] not in self.began
        self.last = last[-1] if self.lost else None

    def _take(self, line):
        try:
            d = json.loads(line.decode('utf-8'))
            if b'\\u' in line:
                json.dumps(d, ensure_ascii = False).encode('utf-8')     # (half a character that no file can hold: the line is not read)
            path, mark = d.get('path'), d.get('mark')
            if isinstance(path, str):
                learned = d.get('knows') or {}
                if any(not (x is None or re.match(r'\A[0-9a-f]{64}\Z', x)) for x in learned.values()):
                    raise ValueError('no hash')
                if 'gone' in d or 'sha256' in d:
                    if 'gone' not in d and not re.match(r'\A[0-9a-f]{64}\Z', d['sha256']):
                        raise ValueError('no hash')
                    self._know(d)
                elif learned or 'wrote' in d:
                    self._learn(path, learned)
                    self._values_of(d, set(), '')
                else:
                    self.odd += 1
            elif isinstance(mark, str):
                self.n += 1
                self.marks[mark] = (self.n, {k: v for k, v in (('own', d.get('number')), ('other', d.get('other'))) if isinstance(v, int)})
                if isinstance(d.get('with'), dict):
                    self.met.append((d['with'], mark))
                self.unfinished = False
            elif 'exchange' in d:
                self.n += 1
                self.unfinished = True
                self.began.add(str(d['exchange']))
            elif isinstance(d.get('place'), dict):
                self.n += 1
                self.places = ([] if d.get('copied') or 'format' in d else self.places) + [d['place']]
            elif 'format' not in d:
                self.odd += 1
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            self.odd += 1

    def _know(self, d):
        """A line about a version, or about a file that went. `anew`: what was known before says nothing about it."""
        self.n += 1
        path, sha = d['path'], None if 'gone' in d else d['sha256']
        change = d.get('change') or _sha(json.dumps([path, sha, d.get('seen') or d.get('gone'), d.get('machine')]).encode('utf-8'))[:16]
        one, before = (self.n, sha, str(change), d.get('knows') or {}, bool(d.get('anew'))), self.says.get((path, self.at(path)), set())
        self.held.setdefault(path, []).append(one)
        self.known[path] = self._after(self.known.get(path, {}), one)
        if sha:
            self.first.setdefault((path, sha), (d.get('seen'), d.get('machine'), d.get('written')))
            if 'says' in d:
                self.says[path, sha] = set(str(x) for x in d['says'])
                self._values_of(d, before, str(change))

    @staticmethod
    def _after(known, one):
        _, sha, change, learned, anew = one
        if anew and sha is None:
            return {}                                   # (it never lay here)
        return dict({} if anew else known, **dict(learned, **{change: sha}))

    def _learn(self, path, learned):
        self.n += 1
        self.known[path] = dict(self.known.get(path, {}), **learned)

    def _add(self, d):
        if not self.there and not self.lines:
            self.lines.append({'format': FORMAT, 'made': _now(), 'machine': self.machine, 'place': self.place})
            self.places = [self.place]
        self.lines.append(d)

    def at(self, path):
        """What the copy holds at a path by its list: a hash, or None."""
        held = self.held.get(path)
        return held[-1][1] if held else None

    def versions(self, path):
        """Every version that the one here came after, and this one."""
        return set(x for x in self.known.get(path, {}).values() if x)

    def change(self, path):
        """The change that made what lies here now, or None."""
        held = self.held.get(path)
        return held[-1][2] if held else None

    def up_to(self, path, sha):
        """(the change that made a version of a path in this copy, what was known with it), or None: it never made it. The last
        time counts."""
        known, found = {}, None
        for one in self.held.get(path, ()):
            known = self._after(known, one)
            if one[1] == sha:
                found = one[2], known
        return found

    def _values_of(self, d, before, change):
        """What a line tells of the values of a dated file. A person's edit names nothing but what the file says now: that change wrote what
        was not said `before`, and wrote over every writing of what is not said any more. Any other line has both by name."""
        root, says = Plan._version_of(d['path'])[0], set(str(x) for x in d.get('says') or ())
        wrote, over = (x.setdefault(root, set()) for x in (self.wrote, self.over))
        if 'wrote' in d:
            for of, word in ((wrote, 'wrote'), (over, 'over')):
                of.update((mark, str(x)) for mark, found in (d.get(word) or {}).items() for x in (says if found == 'says' else found))
        else:
            known = set(x for _, x in wrote)
            over.update([(mark, x) for mark, x in wrote if x in before - says] + [('', x) for x in before - says - known])
            wrote.update((change, x) for x in says - before)

    def _written_since(self, files, other):
        """This list was lost. The list of the other copy knows what lay here after the last exchange of the two: a value that was not
        said there was written since, and that somebody wrote over the same one before says nothing about it."""
        for p in [p for p in files if '/ck/' in p]:
            lay = [one[1] for one in other.held.get(p, ()) if one[0] < other.marks[self.last][0]] or [None]
            new = self.says.get((p, self.at(p)), set()) - other.says.get((p, lay[-1]), set())
            if any((self.change(p), x) not in self.wrote.get(Plan._version_of(p)[0], ()) for x in new):
                d = {'path': p, 'wrote': {self.change(p): sorted(new)}}
                self.n += 1
                self._values_of(d, set(), '')
                self._add(d)

    def _told_by(self, other, path, says = ()):
        """{'wrote', 'over'}: what the list of the other copy knows of the values of a dated file, and this one does not."""
        root, found = Plan._version_of(path)[0], {}
        for word in ('wrote', 'over') if other else ():
            for mark, x in sorted(getattr(other, word).get(root, set()) - getattr(self, word).get(root, set())):
                found.setdefault(word, {}).setdefault(mark, []).append(x)
        return {word: {mark: 'says' if len(x) > 1 and set(x) == set(says) else x for mark, x in marks.items()} for word, marks in found.items()}

    def meet(self, other):
        """What the other list knows of the values of dated files, in this one too: whichever version lies here."""
        for root in sorted(set(other.wrote) | set(other.over)):
            found = self._told_by(other, root)
            if found:
                d = dict({'path': root, 'wrote': {}}, **found)
                self.n += 1
                self._values_of(d, set(), '')
                self._add(d)

    def _values(self, path, sha, size, giver, change):
        """What a line says of the values of a dated file (_values_of). A list that begins cannot know who wrote them, and what is there
        in two such lists counts as one writing (''); where the list of the other copy does not know it, this change wrote it (`change`
        None: a version that this run laid beside its file, nobody wrote anything). Of a list that was lost or came with a copy: what
        the version before in it did not say."""
        says, was, (root, beside) = sorted(set(self.side.values(path, sha, size).values())) if self.side else [], self.at(path), Plan._version_of(path)
        begins = giver is None and (not self.there or was is not None and (path, was) not in self.says)
        if not says or giver is None and not begins:
            return {'says': says} if says else {}
        found, known = self._told_by(giver, path, says), set(x for _, x in giver.wrote.get(root, ())) if giver else set()
        new, mark = [x for x in says if x not in known], '' if begins else change
        if giver is False and (beside or not self.cut):
            new = [x for x in new if x not in self.says.get((path, was), says)]
        if new and mark is not None:
            found.setdefault('wrote', {})[mark] = 'says' if new == says else new
        return dict({'says': says, 'wrote': {}}, **found)

    def record(self, path, sha, size = 0, first = None, change = None, knows = None, anew = False, written = None, giver = None):
        """A version that lies there now (sha None: the file went). `first`: (seen, machine, written) of another copy's list,
        for a version that came from there; `change`, `knows`: what that list calls it, and what it takes into account;
        `written`: the moment that the file itself gives; `giver`: that other list (False: nobody edited it, and it is not known where
        it came from)."""
        if self.at(path) == sha and not anew:
            return self.learn(path, knows or {})
        now = _now()
        if sha is None:
            d = {'path': path, 'gone': now, 'machine': self.machine}
        else:
            seen, machine, written = (first if first and first[0] else None) or self.first.get((path, sha)) or (now, self.machine, written)
            d = {'path': path, 'sha256': sha, 'size': size, 'seen': seen, 'machine': machine}
            if written and str(written) < str(seen):    # (a clock that is ahead is not believed)
                d['written'] = written
            if seen != now or machine != self.machine:
                d.update(came = now, on = self.machine)
        d['change'] = change or _sha(json.dumps([self.run, path, sha]).encode('utf-8'))[:16]
        if sha and '/ck/' in path:
            d.update(self._values(path, sha, size, giver, None if giver and not change else d['change']))
        if anew:
            d['anew'] = True
        before = {} if anew else self.known.get(path, {})
        learned = {k: v for k, v in (knows or {}).items() if k not in before and k != d['change']}
        if learned:
            d['knows'] = learned
        self._know(d)
        self._add(d)
        return True

    def adopt(self, path, other):
        """The version that lies here is the one of the other copy, and it is called what that one calls it."""
        size = os.path.getsize(os.path.join(self.root, *path.split('/')))
        self.record(path, self.at(path), size, change = other.change(path), knows = other.known.get(path), anew = True, giver = other)

    def learn(self, path, knows):
        """What lies here takes these changes into account too: it is what the other side has."""
        learned = {k: v for k, v in knows.items() if k not in self.known.get(path, {})}
        if learned:
            self._learn(path, learned)
            self._add({'path': path, 'knows': learned})
        return bool(learned)

    def look_at(self, side):
        """The files of a copy against its list: ([new], [changed], [gone]). What cannot be looked at is not gone."""
        files = side.files
        new = [p for p in files if self.at(p) is None]
        changed = [p for p in files if self.at(p) not in (None, files[p][0])]
        gone = [p for p in self.held if p not in files and self.at(p) is not None and not side.hidden(p)]
        return sorted(new), sorted(changed), sorted(gone)

    def bring_up_to_date(self, side, other = None):
        """What lies there now, in the list. `other`: the list of the other copy - after a run that was cut here, a version
        that came from there and is in no line yet is known by it."""
        self.side, files, (new, changed, gone) = side, side.files, self.look_at(side)
        doubt = self.elsewhere
        if doubt or self.there and self.place not in self.places:
            self.n += 1
            self._add(dict({'place': self.place, 'at': _now(), 'machine': self.machine}, **({'copied': True} if doubt else {})))
            self.places, self.elsewhere = ([] if doubt else self.places) + [self.place], False
        for p in new + changed:
            sha, size = files[p]
            came = other.up_to(p, sha) if other is not None and self.cut and not doubt and sha not in self.versions(p) else None
            anew = (doubt or self.lost and came is None) and p in self.held     # (what an older list does not say is not known at the next run either)
            self.doubted += doubt and p in self.held
            self.record(p, sha, size, other.first.get((p, sha)) if came else None, *(came or (None, None)), anew = anew,
                        written = side.written(p) if '/ck/' in p else None, giver = other if came else False if anew or self.cut or self.lost else None)
        for p in gone:
            self.doubted += doubt
            self.record(p, None, anew = doubt)
        if self.lost:
            self._written_since(files, other)
        side.data = {}
        return new, changed, gone

    def begin(self, run):
        self.n += 1
        self._add({'exchange': run, 'began': _now(), 'machine': self.machine})

    def mark(self, run, number = None, other = None, place = None):
        d = {'mark': run, 'at': _now(), 'machine': self.machine}
        d.update({k: v for k, v in (('number', number), ('other', other), ('with', place)) if v is not None})
        self.n += 1
        self.marks[run] = (self.n, {k: v for k, v in (('own', number), ('other', other)) if v is not None})
        self._add(d)

    def write(self):
        """The new lines at the end of the file, and on the disk before anything goes on."""
        if not self.lines:
            return
        text = ''.join(json.dumps(d, ensure_ascii = False, separators = (', ', ': ')) + '\n' for d in self.lines)
        with open(self.path, 'ab') as f:
            f.write((b'\n' if self.torn else b'') + text.encode('utf-8'))
            pr._onto_the_disk(f)
        self.lines, self.there, self.torn = [], True, False


###########################################################################################################
# one copy

class Side:
    """One copy, as it lies there now."""

    def __init__(self, name, root):
        self.name, self.root = name, os.path.abspath(root)
        self.files = {}                                 # {path: (sha256, size)}
        self.odd = {}                                   # {path: why it is not carried}
        self.waits = set()                              # a protected repository: files that wait in clear
        self.folders = set()
        self.row = pr._row_at(self.root)
        if _files.is_link(os.path.join(self.root, DESCRIPTOR)) or self.row is None:
            raise Refused('%s holds no %s that can be read: no repository (a first copy is made with any program that copies a folder)'
                          % (self.root, DESCRIPTOR))
        self.uid = self.row['uid']
        self.base = '/'.join(p for p in re.split(r'[\\/]', self.row['subdir']) if p)
        self.base += '/' if self.base else ''
        self.protected = bool(self.row['block']) or os.path.lexists(os.path.join(self.root, pr.KEY_FILE))
        self.key = None                                 # (of a protected repository, where the call holds it)
        self.data, self.held = {}, 0                    # {path: the bytes of a dated file}, for a moment, and how many
        self.strict = self.protected and pr.strict(self.row)
        self._metas = None

    def hidden(self, place):
        """Whether something lies at a path, or on its way, that is not looked at: nothing is known of the path then."""
        return any(up in self.odd for up in _upto(place)) or place in self.waits

    def full(self, place):
        return os.path.join(self.root, *place.split('/'))

    def read(self, place, most = -1):
        with open(self.full(place), 'rb') as f:
            return f.read(most)

    def written(self, place):
        """The moment at which a file was written, as the file says, or None."""
        try:
            return datetime.datetime.fromtimestamp(os.stat(self.full(place)).st_mtime, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        except (OSError, OverflowError, ValueError):
            return None

    def values(self, place, sha, size):
        """{a variable: 12 digits of its name and value} of a YAML or JSON file of a dated entry; {} where nobody can say it here."""
        sealed = place.endswith(pr.SUFFIX)
        if size > MOST_SAID or not _plain(place).endswith(SAYS) or _plain(place).endswith('/' + VERSIONS) or self.protected and not (sealed and self.key):
            return {}
        try:
            data = self.data.pop(place, None) or self.read(place)
            text = pr.P().unseal(data, self.key, place = _plain(place), sodium = pr.sodium()) if sealed else data
            return digits_of_values(place, text, self.key) if _sha(data) == sha else {}
        except Exception:                               # (no YAML, another key: a person is asked about more then)
            return {}

    def in_clear(self, place):
        """Whether a file of a protected repository waits there in clear (what `protect` would seal)."""
        parts = _inside(self.base, place).split('/')
        if place.endswith(pr.SUFFIX) or parts[0].startswith('.') or parts[0] in pr.CODE_FOLDERS:
            return False
        if parts[-1] in pr.META_NAMES and len(parts) == 3:
            return pr._meta_waiting(self.full(place))
        return parts[-1] not in pr.NEVER_SEALED

    def scan(self):
        """Every file, by its bytes. Not looked at: the folder of git, what Python and the engine leave for a moment, the
        list itself, the work of a new repository key, what the exchanges of a home replaced (KEEP_ALIAS, in the home's own
        repository), and another repository that lies inside this one."""
        todo = ['']
        while todo:
            folder = todo.pop()
            try:
                with os.scandir(self.full(folder[:-1]) if folder else self.root) as listed:
                    names = sorted(listed, key = lambda e: e.name)
            except OSError as x:
                if not folder:
                    raise Refused('%s cannot be listed (%s)' % (self.root, type(x).__name__))
                self.odd[folder[:-1]] = 'cannot be read (%s)' % type(x).__name__
                continue
            for e in names:
                place, low = folder + e.name, e.name.casefold()
                if low == '.git' or low == '__pycache__' or low.endswith('.pyc') or (not folder and _own_name(e.name)) or \
                        (e.name == KEEP_ALIAS and folder.count('/') == self.base.count('/') + 1):
                    continue
                if _files.is_link(entry = e):
                    self.odd[place] = 'a link'
                    continue
                why = name_fault(place)
                if why:
                    self.odd[place] = why
                elif e.is_dir(follow_symlinks = False):
                    if os.path.lexists(os.path.join(e.path, DESCRIPTOR)):
                        self.odd[place] = 'another repository inside this one'
                    else:
                        self.folders.add(place)
                        todo.append(place + '/')
                elif not e.is_file(follow_symlinks = False):
                    self.odd[place] = 'no plain file'
                elif TEMPORARY.search(low) or _files.lock_file_state(e.path) in ('lock', 'gone'):
                    continue
                elif self.protected and self.in_clear(place):
                    self.waits.add(place)
                else:
                    try:
                        if '/ck/' in place and _plain(place).endswith(SAYS) and self.held < 256 << 20 and e.stat().st_size <= MOST_SAID:
                            self.data[place] = data = self.read(place)          # (what it says is asked in a moment: a file is opened once)
                            self.files[place], self.held = (_sha(data), len(data)), self.held + len(data)
                        else:
                            self.files[place] = _hash_of(e.path)
                    except OSError as x:
                        self.odd[place] = 'cannot be read (%s)' % type(x).__name__

    def metas(self):
        """{the folder of an artifact: {the name of its meta: its UID or None}} - the outermost meta of a path."""
        if self._metas is None:
            self._metas = {}
            for place in self.files:
                folder, _, name = place.rpartition('/')
                if name in pr.META_NAMES and place.startswith(self.base) and folder[len(self.base):].count('/') >= 1:
                    try:
                        uid = pr._uid_in(parsed(os.path.splitext(name)[1], self.read(place)))
                    except Exception:
                        uid = None
                    self._metas.setdefault(folder, {})[name] = uid
        return self._metas


def _hash_of(path):
    h, size = hashlib.sha256(), 0
    with open(path, 'rb') as f:
        while True:
            part = f.read(1 << 20)
            if not part:
                return h.hexdigest(), size
            h.update(part)
            size += len(part)


###########################################################################################################
# what a run would do

class Step:
    """What is said, or done, about one path. `kind`: one of MOVES, or why it is left: conflict, removed, code, refused,
    waits, left (another direction, not among the paths asked for, or it waits for another file). `to`: the side that gets
    it, or that loses it."""

    def __init__(self, kind, place, to, why = '', sha = None, source = None, data = None):
        self.kind, self.place, self.to, self.why, self.sha = kind, place, to, why, sha
        self.source, self.data = source, data           # (another path that it is a copy of: (side, path); its bytes, sealed for its place)
        self.both = None                                # (what the report says of a dated file whose two versions are kept)
        self.after = []                                 # (other steps of this run that have to be done before)
        self.staged = self.kept = None                  # (its bytes, ready in the folder for files on their way; what lay there, in the keep)
        self.done = False
        self.wants = kind                               # what it would be if nothing held it

    def hold(self, kind, why):
        self.kind, self.why = kind, why

    def says(self):
        d = {'path': self.place, 'kind': self.kind, 'to': self.to}
        if self.why:
            d['why'] = self.why
        return d


class Plan:

    def __init__(self, here, there, lists, key = None, take_code = False, take_removals = False, bring_back = False, only = None, one_way = None):
        self.sides, self.lists = {HERE: here, THERE: there}, lists
        self.key, self.take_code, self.take_removals, self.bring_back = key, take_code, take_removals, bring_back
        self.only, self.one_way = only or [], one_way
        self.protected, self.strict, self.base = here.protected, here.strict, here.base
        self.steps, self.same = [], 0
        self.doubted = []                               # (side, path): it looks old there by a list that is not the last one
        self.alike = []                                 # paths where both sides hold the same, or nothing, and their lists do not know that yet
        self.closed = []                                # sealed files that move and could not be looked into
        self.notes = []                                 # what a person should know besides
        self.folders = set()                            # the folders in which this run put a name
        self.sealed, self.blobs = {}, {}                # {side: the sealed list of a sealed-only repository, opened}, and its bytes
        self.after = {}                                 # {side: {path: hash}} as the run goes on
        self.versions = {}                              # {a file of a dated entry: the paths of its versions beside it, on either side}
        self.told = {}                                  # {_versions.yaml of a dated entry: {a file: {'over': [..], 'again': [..]}}}
        self.follows = None                             # the side that follows the other one whole: a sealed-only repository without its key
        common = [m for m in lists[HERE].marks if m in lists[THERE].marks]
        self.mark = max(common, key = lambda m: lists[HERE].marks[m][0]) if common else None

    def other(self, side):
        return THERE if side == HERE else HERE

    # --- which version follows which

    def _who(self, place):
        """'here' or 'there': the side whose version takes every change of the other one into account, and one more; 'both':
        each side has a change that the other one does not know; None: the lists know the same of two files that differ."""
        a, b = (set(self.lists[s].known.get(place, ())) for s in (HERE, THERE))
        who = None if a == b else HERE if a > b else THERE if b > a else 'both'
        if who == 'both' and self.dated(place):
            # (a dated file that is kept in two versions knows the changes of the one beside it too: what counts is the change that
            # lies at the path. The side that knows the one of the other side, and is not known to it, came after it)
            after = [s for s, mine, its in ((HERE, a, b), (THERE, b, a)) if self.lists[self.other(s)].change(place) in mine and self.lists[s].change(place) not in its]
            who = after[0] if after else who
        if who in (HERE, THERE) and self.lists[self.other(who)].lost and place in self.sides[self.other(who)].files:
            self.doubted.append((self.other(who), place))
            return 'both'
        return who

    def _not_known(self, place):
        """Why nobody can say which of two versions is newer."""
        a, b = (set(self.lists[s].known.get(place, ())) for s in (HERE, THERE))
        return 'changed on both sides since the last exchange' if a & b and a != b else 'the lists do not say which side changed it'

    def _looks_broken(self, place, side):
        """Why the version of one side looks like what a drive leaves that was pulled out, or a program that was stopped, beside
        the version of the other side - or ''."""
        new, old = self.sides[side], self.sides[self.other(side)]
        size, before = new.files[place][1], old.files[place][1]
        if not size or not before:
            return 'it is empty on one side' if before else ''
        # (so far: the new one is a beginning of the old one; it is zero bytes alone; each of the two holds a zero byte)
        head, nothing, zero, zero_before, last, after = True, True, False, False, b'', b''
        with open(new.full(place), 'rb') as f, open(old.full(place), 'rb') as g:
            while True:
                x, y = f.read(1 << 20), g.read(1 << 20)
                if not x and not y:
                    break
                head, last = head and y.startswith(x), x[-1:] or last
                nothing = nothing and not x.strip(b'\0')
                zero, zero_before = zero or b'\0' in x, zero_before or b'\0' in y
            if size < before:
                g.seek(size)
                after = g.read(1)
        if nothing or zero and not zero_before:
            return 'it holds zero bytes on one side, as a file does that did not reach its drive'
        if head and size < before and (place.endswith(pr.SUFFIX) or last != b'\n' and after not in (b'\n', b'\r')):
            return 'it breaks off on one side'
        return ''

    def dated(self, place):
        """Whether a file belongs to a dated entry of an artifact."""
        folder = self.artifact(place) if '/ck/' in place else ''
        parts = place[len(folder) + 1:].split('/')
        return bool(folder) and len(parts) > 2 and parts[0] == 'ck' and bool(pr.RE_DAY.match(parts[1]))

    def artifact(self, place):
        """The folder of the artifact that a path is in, or ''."""
        for up in _upto(place)[:-1]:
            if any(up in s.metas() for s in self.sides.values()):
                return up
        return ''

    def _open(self, side, place, sha):
        """A sealed file opened with the key of the call (in memory), as the sealed list of its side names it."""
        s = self.sides[side]
        try:
            blob = s.read(place)
        except OSError as e:
            raise ValueError('it cannot be read (%s)' % type(e).__name__)
        if _sha(blob) != sha:
            raise ValueError('changed while the command ran')
        if self.strict and self.sealed[side]['files'].get(_plain(place)) != sha:
            raise ValueError('the sealed list of its side (%s) does not name it' % side)
        try:
            return pr.P().unseal(blob, self.key, place = _plain(place), sodium = pr.sodium())
        except pr.P().Refused:
            raise ValueError('it does not open with the key of the repository')

    # --- one path

    def _one(self, place):
        a, b = (self.sides[s].files.get(place, (None,))[0] for s in (HERE, THERE))
        if a == b:
            self.same += 1
            self._alike(place)
            return []
        if any(self.sides[s].hidden(place) for s in (HERE, THERE)):
            return [Step('refused', place, '', 'what lies there on the other side is not looked at')]
        who = self._who(place)
        sealed = self.protected and place.endswith(pr.SUFFIX) and place not in SEALED_NAMES
        return self._differs(place, a, b, who, sealed) if a and b else self._alone(place, a, b, who, sealed)

    def _alike(self, place):
        if self.lists[HERE].known.get(place, {}).keys() != self.lists[THERE].known.get(place, {}).keys():
            self.alike.append(place)

    def _differs(self, place, a, b, who, sealed):
        """Two versions of a file."""
        if sealed and self.key:
            try:
                if self._open(HERE, place, a) == self._open(THERE, place, b):
                    # (one content sealed twice: one of the two for both - where none follows, every pair of copies takes the same one)
                    to = self.one_way or (self.other(who) if who in (HERE, THERE) else THERE if a < b else HERE)
                    return [Step('twice', place, to, 'the same content, sealed twice', a if to == THERE else b)]
            except ValueError as e:
                return [Step('refused', place, '', str(e))]
        if who not in (HERE, THERE):
            return self._both(place, None, self._not_known(place))
        to, new = self.other(who), a if who == HERE else b
        if new in self.lists[to].versions(place):
            return self._both(place, who, 'sealed bytes of before were put back on one side' if self.protected and place.endswith(pr.SUFFIX) else
                              'one side holds again what the other one had before: set back on purpose, or an old file put back')
        broken = self._looks_broken(place, who)
        if broken:
            return self._both(place, to, broken)
        return [self._vouched(Step('newer', place, to, '', new))]

    def _both(self, place, stays, why):
        """Two versions of which nobody can say that one follows the other. A conflict - but of a data file of a dated entry both
        are kept, on both sides: one at the path, the other one beside it under a name of its own (pr.version_name), and the
        reader of dated entries says where they differ. `stays`: the side whose version is at the path then; None: the one
        that was written later, as far as the lists and the files say it. That is a guess, and it may be wrong."""
        sha = {s: self.sides[s].files[place][0] for s in (HERE, THERE)}
        sealed = place.endswith(pr.SUFFIX)
        if not self.dated(place) or _is_code(self.base, place):
            return [Step('conflict', place, '', why)]
        if sealed and not self.key:
            return [Step('conflict', place, '', '%s: a run where the key opens keeps both versions' % why)]
        try:
            what = self._no_data(Step('newer', place, THERE, '', sha[HERE])) or self._no_data(Step('newer', place, HERE, '', sha[THERE]))
            text = {s: self._open(s, place, sha[s]) if sealed else None for s in sha}
        except ValueError as e:
            return [Step('refused', place, '', str(e))]
        if what:
            return [Step('conflict', place, '', '%s, and not known as plain data (%s)' % (why, what))]
        digits = {s: pr.digits_of(text[s], self.key) if sealed else sha[s][:12] for s in sha}
        root, own = self._version_of(place)
        if own in digits.values():                      # (a version beside its file that somebody changed: the one that the name says keeps it)
            stays = HERE if digits[HERE] == own else THERE
        stays = stays or max((HERE, THERE), key = lambda s: (self._moment(place, root, sha[s], digits[s]), digits[s]))
        goes = self.other(stays)
        beside = sorted(p for p in self.versions.get(root, ()) if self._version_of(p)[1] == digits[goes])
        steps = []
        if not beside:
            folder, _, plain = _plain(root).rpartition('/')
            name = pr.version_name(plain, self._moment(place, root, sha[goes], digits[goes]) or re.sub('[^0-9]', '', _now()), digits[goes])
            if digits[goes] == digits[stays] or len(name.encode('utf-8')) > 250 or (pr.version_of(name) or ('',))[0] != plain:
                return [Step('conflict', place, '', '%s, and no name can be made for the second version' % why)]
            beside = ['%s/%s%s' % (folder, name, pr.SUFFIX if sealed else '')]
            data = pr.P().seal(text[goes], self.key, place = _plain(beside[0]), sodium = pr.sodium()) if sealed else None
            steps = [Step('both', beside[0], s, why, _sha(data) if sealed else sha[goes], (goes, place), data) for s in (goes, stays)]
            self.versions.setdefault(root, set()).add(beside[0])
        last = Step('both', place, goes, why, sha[stays])
        last.after = steps[:1]                          # (what lies there is not replaced before it lies beside it)
        for s in steps + [last]:
            s.both = {'path': place, 'beside': beside[0], 'stays': stays}
        return steps + [last]

    def _tell(self):
        """Of the files that are kept in more than one version: which of the values that each version will say after this run somebody
        wrote over - every writing of it that the two lists know. The reader asks about the others alone. It is said of each version
        by itself: a value that somebody writes there after the run is none of these, whoever wrote over the same one before."""
        steps = {(s.place, s.to): s for s in self.steps if s.kind in MOVES and s.kind != 'remove'}
        for root, beside in self.versions.items() if self.key or not self.protected else ():
            wrote, over = (set().union(*(getattr(x, w).get(root, ()) for x in self.lists.values())) for w in ('wrote', 'over'))
            gone, at = set(x for _, x in over) - set(x for _, x in wrote - over), len(self.artifact(root).split('/')) + 2
            for p in [root, *beside] if gone else ():
                lie = [(steps[p, s].source or (self.other(s), p)) if (p, s) in steps else (s, p) for s in self.sides]
                says = set().union(*(self.lists[s].says.get((x, self.sides[s].files.get(x, ('',))[0]), ()) for s, x in lie))
                if says & gone:
                    told = self.told.setdefault('%s/%s%s' % ('/'.join(root.split('/')[:at]), VERSIONS, pr.SUFFIX if self.protected else ''), {})
                    told['/'.join(_plain(p).split('/')[at:])] = sorted(says & gone)

    def _told(self, place):
        """_versions.yaml of a dated entry: one text for both sides, made from what the lists know alone - the file is the engine's own,
        whatever somebody wrote into it. Without the key, or where somebody removed it on one side, it is a file like any other."""
        lies, told = {s: self.sides[s].files[place][0] for s in (HERE, THERE) if place in self.sides[s].files}, self.told.get(place, {})
        if self.protected and not self.key or len(lies) == 1 and any(place in x.held for s, x in self.lists.items() if s not in lies):
            return self._one(place)
        text = ('# Written by cx repo exchange: the values of each version that somebody wrote over (12 digits of a name and its value)\n' +
                (''.join('%s: %s\n' % (json.dumps(k), json.dumps({'over': told[k]})) for k in sorted(told)) or '{}\n')).encode('utf-8')
        said = {}
        for s in lies:
            try:
                said[s] = self._open(s, place, lies[s]) if self.protected else self.sides[s].read(place)
            except (ValueError, OSError):
                said[s] = None                          # (it is written anew)
        if len(lies) == 2 and lies[HERE] == lies[THERE] and said[HERE] == text:
            return self._one(place)
        have = min((lies[s], s) for s in lies if said[s] == text) if text in said.values() else None
        data = self.sides[have[1]].read(place) if have else pr.P().seal(text, self.key, place = _plain(place), sodium = pr.sodium()) if self.protected else text
        return [Step('told', place, s, 'the values that somebody wrote over', _sha(data), None, data) for s in (HERE, THERE) if lies.get(s) != _sha(data)]

    @staticmethod
    def _version_of(place):
        """(the file of a dated entry that a path is a version of - the path itself where it is none -, its 12 digits or '')."""
        folder, _, name = _plain(place).rpartition('/')
        found = pr.version_of(name)
        digits = found[2] if found else ''
        while found:
            name, found = found[0], pr.version_of(found[0])
        return '%s/%s%s' % (folder, name, pr.SUFFIX if place.endswith(pr.SUFFIX) else ''), digits

    def _moment(self, place, root, sha, digits):
        """When a version was written, or first seen: YYYYMMDDHHMMSS by the lists of both sides and by the names beside the
        file, the earliest of them; '' where none says it (older than any)."""
        said = [x.first.get((place, sha), (None, None, None)) for x in self.lists.values()]
        said = [re.sub('[^0-9]', '', str(x[2] or x[0])) for x in said]
        said += [pr.version_of(_plain(p).rpartition('/')[2])[1] for p in self.versions.get(root, ()) if self._version_of(p)[1] == digits]
        return min([x for x in said if len(x) == 14], default = '')

    def _alone(self, place, a, b, who, sealed):
        """A file that lies on one side."""
        has, lacks = (HERE, THERE) if a else (THERE, HERE)
        if sealed and self.key:
            try:
                self._open(has, place, a or b)
            except ValueError as e:
                return [Step('refused', place, '', str(e))]
        if who == has:
            return [self._vouched(Step('new', place, lacks, '', a or b))]
        if self.bring_back:
            return [self._vouched(Step('back', place, lacks, 'it went there', a or b))]
        if who != lacks and self.dated(place) and not _is_code(self.base, place):
            return [self._vouched(Step('back', place, lacks, 'it went there, and it changed on the other side since', a or b))]
        if who != lacks:
            return [Step('conflict', place, '', 'removed on one side (%s), and the lists do not say that the other one had the same version' % lacks)]
        if self.take_removals:
            return [Step('remove', place, has, 'removed on the other side', a or b)]
        return [Step('removed', place, has, 'removed on the other side (%s)' % lacks, a or b)]

    def _vouched(self, s):
        """A sealed-only repository with its key: the clear part of a meta moves where the sealed list of its side names it."""
        if self.strict and self.key and s.kind in MOVES and s.place.rpartition('/')[2] in pr.META_NAMES and not _is_code(self.base, s.place) and \
                not any(x.get('meta') == s.place and x.get('sha256') == s.sha for x in self.sealed[self.other(s.to)]['artifacts'].values()):
            s.hold('refused', 'the sealed list of its side does not name it')
        return s

    # --- all of them

    def make(self):
        here, there = self.sides[HERE], self.sides[THERE]
        for side in (here, there):
            for place, why in side.odd.items():
                self.steps.append(Step('refused', place, '', '%s (%s)' % (why, side.name)))
            for place in sorted(side.waits):
                self.steps.append(Step('waits', place, '', 'in clear in a protected repository (%s): cx protection protect seals it first' % side.name))
        for place in [*here.files, *there.files]:
            if '~' in place and self.dated(place) and self._version_of(place)[1]:
                self.versions.setdefault(self._version_of(place)[0], set()).add(place)
        places = set(here.files) | set(there.files)
        last = set(p for p in places if _plain(p).endswith('/' + VERSIONS) and self.dated(p))
        for place in sorted(places - last):
            if self.strict and place == pr.LIST_FILE:
                if place in here.files and here.files[place] == there.files.get(place):
                    self._alike(place)
            else:
                self._look(place, self._one)
        self._tell()
        for place in sorted(last | set(self.told)):
            self._look(place, self._told)
        for place in sorted(set(self.lists[HERE].known) | set(self.lists[THERE].known)):
            if place not in here.files and place not in there.files and not here.hidden(place) and not there.hidden(place):
                self._alike(place)                      # (it went on both sides)
        self._names()
        self._code()
        self._asked_for()
        self._units()
        self._pairs()
        self._artifacts()
        if self.strict and not self.key:
            self._whole()
        if not self.key:
            self.closed = sorted(set(s.place for s in self._arrivals() if s.place.endswith(pr.SUFFIX) and s.place not in SEALED_NAMES and looked_into(s.place)))
        return self

    def _look(self, place, how):
        try:
            self.steps.extend(how(place))
        except OSError as e:
            self.steps.append(Step('refused', place, '', 'it cannot be read (%s)' % type(e).__name__))

    def moves(self, to = None):
        return [s for s in self.steps if s.kind in MOVES and to in (None, s.to)]

    def left(self):
        return [s for s in self.steps if s.kind not in MOVES]

    def _arrivals(self):
        return [s for s in self.steps if s.kind in MOVES and s.kind != 'remove']

    def _names(self):
        """A path that the receiving side cannot hold: a link or a file on the way, two names that differ in capitals
        (or in the way of writing an accent) alone."""
        spelled = {}
        for side in self.sides.values():
            for place in [*side.files, *side.odd, *side.waits, *side.folders]:
                for up in _upto(place):
                    spelled.setdefault(_key_of_name(up), set()).add(up)
        for s in self._arrivals():
            to, ups = self.sides[s.to], _upto(s.place)
            if to.hidden(s.place):
                s.hold('refused', 'something lies there that is not looked at (%s)' % s.to)
            elif any(len(spelled.get(_key_of_name(up), ())) > 1 for up in ups):
                s.hold('refused', 'names that differ in capitals alone')
            elif any(up not in to.folders and up not in to.files and os.path.lexists(to.full(up)) for up in ups[:-1]):
                s.hold('refused', 'a folder on its way has another name there (a short name of Windows)')
            elif s.place != _plain(s.place) and _plain(s.place) in to.waits:
                s.hold('refused', 'a file waits in clear in its place (%s)' % s.to)
            elif any(up in to.files or up in to.waits for up in ups[:-1]) or s.place in to.folders:
                s.hold('refused', 'a file on one side, a folder on the other')

    # --- code

    def _code(self):
        """What is not known as plain data is left without a word for it."""
        for s in self.steps:
            code = _is_code(self.base, s.place)
            if s.kind == 'remove':
                if code and not self.take_code:
                    s.hold('code', 'a removal of code')
            elif s.kind in MOVES and s.kind not in ('twice', 'both', 'told') and not self.take_code and s.place not in SEALED_NAMES:
                try:
                    why = self._no_data(s)
                    if why:
                        s.hold('code', why)
                except (OSError, ValueError) as e:
                    s.hold('refused', '%s' % (e if isinstance(e, ValueError) else 'it cannot be read (%s)' % type(e).__name__))
            if code and s.kind in MOVES and self.sealed:
                self._word(s)
        if self.sealed:
            words = [isinstance(self.sealed[s].get(pr.CODE_LIST), dict) for s in (HERE, THERE)]
            if words[0] != words[1]:
                self.notes.append('a holder\'s word for the code lies in one of the two copies alone (%s): it is not carried. In the other one, after a look at the '
                                  'code: cx protection vouch' % (HERE if words[0] else THERE))
            for s in (HERE, THERE):
                self._not_named(s, self.other(s))

    def _not_named(self, s, other):
        """Sealed files that somebody copied over by hand: the same on both sides, and the sealed list of the one does not name
        them. The engine does not read them there, and an exchange does not vouch for them (SealedLists.wanted)."""
        named, a, b = self.sealed[s]['files'], self.sides[s].files, self.sides[other].files
        some = sorted(p for p, sha in self.sealed[other]['files'].items() if named.get(p) != sha and a.get(p + pr.SUFFIX, (None,))[0] == sha == b.get(p + pr.SUFFIX, (None,))[0])
        if some and not self.lists[s].cut:
            self.notes.append('%d sealed file(s) are the same on both sides, and the sealed list of one of them (%s) does not name what lies there, so it is not read '
                              'there: %s%s. Write the text there anew, where the key opens' % (len(some), s, ', '.join(some[:3]), ' ...' if len(some) > 3 else ''))

    def _no_data(self, s):
        """Why what would arrive is not known as plain data, or ''."""
        side, place = self.other(s.to), s.place
        giver, to = self.sides[side], self.sides[s.to]
        lies = place if place in to.files else self._version_of(place)[0]       # (a version beside a dated file: against the file)
        sha, there = giver.files[place][0], to.files.get(lies, (None,))[0]
        if place.endswith(pr.SUFFIX):
            if not (self.protected and self.key):
                return code_in(place, None, base = self.base)
            data, other = self._open(side, place, sha), None
            if there:
                try:
                    other = self._open(s.to, lies, there)
                except ValueError:
                    pass
            return code_in(place, data, other, self.base)
        whole = looked_into(place)
        data = giver.read(place, -1 if whole else FIRST)
        if whole and _sha(data) != sha:
            raise ValueError('changed while the command ran')
        return code_in(place, data, to.read(lies) if whole and there else None, self.base)

    def _word(self, s):
        """A sealed-only repository with its key, a file of code that moves: what the two lists say of it (a holder's word for
        the code). Code without a word never takes the place of code that has one."""
        if s.kind == 'twice':
            return
        own, given = (self.sealed[x].get(pr.CODE_LIST) for x in (s.to, self.other(s.to)))
        if s.kind == 'remove':
            if isinstance(own, dict) and s.place in own and (not isinstance(given, dict) or s.place in given):
                s.hold('code', 'a holder vouches for it there, and the list of the other side does not say that it went')
        elif isinstance(given, dict) and given.get(s.place) != s.sha:
            s.hold('code', 'it is not what a holder vouched for on its side (cx protection vouch there, after a look at the code)')
        elif isinstance(own, dict) and not isinstance(given, dict):
            s.hold('code', 'no holder vouches for the code of its side, and one does for the code of the other (cx protection vouch there, after a look at the code)')

    def _units(self):
        """The code of a category - its folder, and each of its dated entries - is one thing: it moves as a whole and in one
        direction, or not at all. (A new API file without the helper module that it asks for is a category that stops.)"""
        units = {}
        for s in self.steps:
            parts = _inside(self.base, s.place).split('/')
            if _is_code(self.base, s.place) and len(parts) > 2:
                units.setdefault('/'.join(parts[:4 if parts[2] == 'ck' and len(parts) > 4 else 2]), []).append(s)
        for unit, steps in units.items():
            stays, moves = [s for s in steps if s.kind not in MOVES], [s for s in steps if s.kind in MOVES]
            for s in moves:
                if stays:
                    s.hold(stays[0].kind, 'the code in %s moves as a whole, and %s stays: %s' % (unit, stays[0].place, stays[0].why))
                elif len(set(x.to for x in moves)) > 1:
                    s.hold('conflict', 'changed on both sides, in different files of one code (%s)' % unit)

    # --- what belongs together

    def _asked_for(self):
        for s in self.steps:
            if s.kind in MOVES and self.one_way and s.to != self.one_way:
                s.hold('left', 'the other direction')
            elif s.kind in MOVES and self.only and not any(fnmatch.fnmatchcase(p, x) or p.startswith(x.rstrip('/') + '/')
                                                           for x in self.only for p in (s.place, s.source[1] if s.source else s.place)):
                s.hold('left', 'not among the paths asked for')

    def _pairs(self):
        """Two files that are one thing: the clear part of a meta and its sealed whole; the descriptor of a protected
        repository and its key file. They go together or stay together."""
        if not self.protected:
            return
        by = {s.place: s for s in self.steps}
        pairs = [(p, p.rpartition('/')[0] + '/' + pr.META_SEALED + pr.SUFFIX) for p in by if p.rpartition('/')[2] in pr.META_NAMES]
        for one, two in pairs + [(DESCRIPTOR, pr.KEY_FILE)]:
            x, y = by.get(one), by.get(two)
            if x is None or y is None:
                continue
            for s, t in ((x, y), (y, x)):
                if s.kind in MOVES and t.kind not in MOVES:
                    s.hold(t.kind, 'it belongs to %s: %s' % (t.place, t.why))
            if x.kind in MOVES and y.kind in MOVES and x.to != y.to:
                if 'twice' in (x.kind, y.kind):
                    s, t = (x, y) if x.kind == 'twice' else (y, x)
                    s.to, s.sha = t.to, self.sides[self.other(t.to)].files[s.place][0]
                else:
                    x.hold('conflict', 'its two files (%s) changed on two sides' % two)
                    y.hold('conflict', 'its two files (%s) changed on two sides' % one)
            if x.kind in MOVES and y.kind in MOVES and 'remove' not in (x.kind, y.kind):
                x.after.append(y)

    def _artifacts(self):
        """What holds for an artifact as a whole: a folder is one artifact, a UID is one folder, a meta comes with its
        files, and an artifact that was removed on one side goes only where nothing of it changed since."""
        groups = {}
        for s in self.steps:
            folder = self.artifact(s.place)
            if folder:
                groups.setdefault(folder, []).append(s)
        metas = {side: self.sides[side].metas() for side in (HERE, THERE)}

        def hold(steps, kind, why):
            for s in steps:
                if s.kind in MOVES:
                    s.hold(kind, why)

        for folder, steps in groups.items():
            a, b = metas[HERE].get(folder, {}), metas[THERE].get(folder, {})
            if a and b:
                if len(set(filter(None, list(a.values()) + list(b.values())))) > 1:
                    hold(steps, 'conflict', 'two artifacts under one name (%s)' % folder)
                for s in steps:
                    names = [folder + '/' + n for n in metas.get(s.to, {}).get(folder, {})]
                    if s.kind in ('new', 'back') and s.place.rpartition('/')[0] == folder and s.place.rpartition('/')[2] in pr.META_NAMES and \
                            not all(any(x.place == n and x.kind == 'remove' for x in steps) for n in names):
                        s.hold('conflict', 'another meta file of the artifact lies there')
                continue
            of_meta = [s for s in steps if s.place.rpartition('/')[2] in pr.META_NAMES and s.place.rpartition('/')[0] == folder]
            if any(s.wants in ('removed', 'remove') for s in of_meta):
                if any(s.wants not in ('removed', 'remove') for s in steps):
                    hold(steps, 'conflict', 'its artifact was removed on one side and changed on the other since')
            elif of_meta and not any(s.kind in MOVES for s in of_meta):
                hold(steps, of_meta[0].kind, 'the meta of its artifact stays: %s' % of_meta[0].why)
        for folder, steps in groups.items():
            coming = [s for s in steps if s.kind in ('new', 'back') and s.place.rpartition('/')[0] == folder and s.place.rpartition('/')[2] in pr.META_NAMES]
            for s in coming:
                uid = metas[self.other(s.to)].get(folder, {}).get(s.place.rpartition('/')[2])
                category = _inside(self.base, folder).split('/')[0]
                for other, names in metas[s.to].items():
                    if uid is None or uid not in names.values() or other == folder or _inside(self.base, other).split('/')[0] != category:
                        continue
                    old = [x for x in groups.get(other, ()) if x.place in ['%s/%s' % (other, n) for n in names]]
                    if old and all(x.kind == 'remove' for x in old):
                        continue                        # (a rename, taken whole)
                    renamed = bool(old) and all(x.wants == 'removed' and x.kind == 'removed' for x in old)
                    hold(steps, 'removed' if renamed else 'conflict', '%s of the same UID lies in %s there' % (
                        'renamed: the artifact' if renamed else 'an artifact', other))

    # --- a sealed-only repository

    def _whole(self):
        """Without its key a sealed-only repository follows the other side as its sealed list says: this call cannot write that
        list, and it names every file of ONE state. A file that would stop reading by it - it lies on the side that follows as
        that side's own list names it, and the version of the new list does not come - refuses the run; so does new code of a
        category that lies there already (the list says which code of it is in force). Any other file that stays is said, and
        the rest moves: one that lies on the giving side alone, one that somebody wrote with no key (it did not read before
        either)."""
        a, b = (self.sides[s].files.get(pr.LIST_FILE, (None,))[0] for s in (HERE, THERE))
        ours = [s for s in self.steps if s.place not in SEALED_NAMES and (
            s.place.endswith(pr.SUFFIX) or s.place.rpartition('/')[2] in pr.META_NAMES or _is_code(self.base, s.place))]
        if a == b:
            # (one state on both sides by the word of a holder. A file that differs is one that somebody wrote without the
            # key - or that a run which was cut did not bring: the list of that side says so)
            for s in ours:
                if s.kind in MOVES and not self.lists[s.to].unfinished and s.kind != 'new':
                    s.hold('conflict', 'the sealed list is the same on both sides and names one version of it alone: a run where the key opens says which')
            return
        who = self._who(pr.LIST_FILE) if a and b else 'both'
        if who not in (HERE, THERE):
            raise Refused(ONE_STATE % ('both sides sealed something new since the last exchange' if self._not_known(pr.LIST_FILE).startswith('changed') else
                                       'the lists of the two copies do not say which side came after the other'))
        to, new = self.other(who), b if who == THERE else a
        if new in self.lists[to].versions(pr.LIST_FILE):
            raise Refused(ONE_STATE % 'a sealed list of before was put back on one side')
        broken = self._looks_broken(pr.LIST_FILE, who)
        if broken:
            raise Refused(ONE_STATE % ('the sealed list of the side that is newer looks damaged: %s' % broken))
        if self.one_way and to != self.one_way:
            for s in ours:
                if s.kind in MOVES:
                    s.hold('left', 'the other direction')
            return
        def category(place):
            return '/'.join(_inside(self.base, place).split('/')[:2]) if _is_code(self.base, place) else None

        runs = set(category(p) for p in self.sides[to].files) - {None}
        for s in ours:
            if s.kind in MOVES and s.to == to:
                continue
            if s.place in self.sides[to].files and not self._written_without(s.place, to) or s.place not in self.sides[to].files and category(s.place) in runs:
                step = {'removed': ' - "--take_removals" removes it there too', 'code': ' - look at it, and "--take_code" takes it along'}.get(s.kind, '')
                raise Refused(ONE_STATE % ('%s would stop %s in the copy that follows (%s)%s' % (s.place, 'reading' if category(s.place) is None else 'counting', s.why or 'it would go the other way', step)))
            if s.kind in MOVES:
                s.hold('left', 'the sealed list of the other side does not say anything of it: a run where the key opens settles it')
        stay = [s.place for s in ours if s.kind not in MOVES and s.place in self.sides[who].files and s.place not in self.sides[to].files]
        if stay:
            self.notes.append('the sealed list that goes %s names files that stay behind (%d: %s%s): cx protection status counts them as gone there until they come' % (
                to, len(stay), stay[0], ', ...' if len(stay) > 1 else ''))
        self.steps.append(Step('newer', pr.LIST_FILE, to, '', new))
        self.follows = to

    def _written_without(self, place, side):
        """Whether a file changed on the side that follows, or came there, and the list of that side did not change (it follows):
        no holder wrote it."""
        x, theirs = self.lists[side], self.lists[self.other(side)].known.get(place, {})
        if theirs:
            return bool(x.known.get(place, {}).keys() & theirs.keys()) and x.change(place) not in theirs
        # (the other side never had it: it came after the last exchange of the two, and the sealed list lies there since before)
        return self.mark is not None and x.held[place][0][0] > x.marks[self.mark][0] >= x.held[pr.LIST_FILE][-1][0]


ONE_STATE = ('a sealed-only repository moves as a whole where its key does not open - its sealed list names ONE state, and only a holder of the '
             'key writes it: %s. Nothing was moved. Or run it on a machine whose key opens the repository (there the two lists become one)')


###########################################################################################################
# doing it

class Keep:
    """Where what is taken away goes: a folder of the home's own, one per run, with a line per file (kept.jsonl)."""

    def __init__(self, folder):
        self.folder, self.n = folder, 0

    def take(self, side, place, sha, why):
        """The version that lies at a place, copied - and on the disk before anything takes its place. Returns the copy."""
        os.makedirs(self.folder, exist_ok = True)
        self.n += 1
        name = '%05d-%s' % (self.n, re.sub(r'[^A-Za-z0-9._-]', '_', place.rpartition('/')[2])[-80:])
        target = os.path.join(self.folder, name)
        _copied(side.full(place), target)
        if _hash_of(target)[0] != sha:
            os.remove(target)
            raise ValueError('changed while the command ran')
        with open(os.path.join(self.folder, 'kept.jsonl'), 'a', encoding = 'utf-8', newline = '\n') as f:
            f.write(json.dumps({'file': name, 'repository': side.root, 'path': place, 'sha256': sha, 'why': why, 'at': _now()}, ensure_ascii = False) + '\n')
            pr._onto_the_disk(f)
        return target


def _copied(source, target):
    """A file copied, its bytes on the disk before the call ends."""
    shutil.copyfile(source, target)
    with open(target, 'r+b') as f:
        pr._onto_the_disk(f)


def _way_is_free(side, place):
    """The folders on the way to a path, looked at now: none is a link, none is a file. They are made."""
    at = side.root
    for name in place.split('/')[:-1]:
        at = os.path.join(at, name)
        if _files.is_link(at) or os.path.lexists(at) and not os.path.isdir(at):
            raise ValueError('a link or a file lies on its way')
    os.makedirs(at, exist_ok = True)


def _put_new(tmp, path):
    """A file put where nothing lies - never over anything."""
    if os.name == 'nt':
        os.rename(tmp, path)                            # (refuses a name that is there)
        return
    try:
        os.link(tmp, path)
    except FileExistsError:
        raise
    except OSError:                                     # (a drive without hard links)
        if os.path.lexists(path):
            raise FileExistsError(path)
        os.rename(tmp, path)
        return
    os.remove(tmp)


def _make_ready(plan, s, name = 'file'):
    """The bytes of a step in the folder for files on their way, on the drive that they go to: whole, those that were looked
    at when the run began, and on the disk."""
    to = plan.sides[s.to]
    tmp = os.path.join(to.root, STAGE, name)
    try:
        side, place = s.source or (plan.other(s.to), s.place)
        source = plan.sides[side].full(place)
        if _files.is_link(source):
            raise ValueError('changed while the command ran')
        if s.data is None:
            _copied(source, tmp)
        else:
            with open(tmp, 'wb') as f:
                f.write(s.data)
                pr._onto_the_disk(f)
        if _hash_of(tmp)[0] != s.sha:
            raise ValueError('changed while the command ran')
        st = os.stat(source if s.source or s.data is None else tmp)      # (what this run made is written now)
        os.utime(tmp, ns = (st.st_atime_ns, st.st_mtime_ns))
        if os.name != 'nt' and plan.take_code and st.st_mode & stat.S_IXUSR:
            os.chmod(tmp, 0o755)
    except BaseException:
        pr._drop(tmp)
        raise
    s.staged = tmp


def _do(plan, s, keep):
    """One step, on the side that it is for. What lies on both sides is looked at once more, right before."""
    to = plan.sides[s.to]
    path = to.full(s.place)
    lying = to.files.get(s.place, (None,))[0]
    if s.kind == 'remove':
        with _lock(to, s.place):
            s.kept = keep.take(to, s.place, lying, 'removed on the other side')
            os.remove(path)
        folder = os.path.dirname(path)
        while folder != to.root:
            try:
                os.rmdir(folder)                        # (an empty one)
            except OSError:
                break
            folder = os.path.dirname(folder)
        return
    if lying is None:
        _way_is_free(to, s.place)
    if s.staged is None:
        _make_ready(plan, s)
    try:
        if lying is None:
            _put_new(s.staged, path)
        else:
            with _lock(to, s.place):
                if s.kept is None:
                    s.kept = keep.take(to, s.place, lying, 'both versions are kept, this one beside the other' if s.both else 'a version that follows it came from the other side')
                elif _files.is_link(path) or _hash_of(path)[0] != lying:
                    raise ValueError('changed while the command ran')
                pr._put(s.staged, path)
    finally:
        pr._drop(s.staged)
    plan.folders.add(os.path.dirname(path))


def _held(path):
    """Why a file cannot be replaced at this moment, or '': on Windows a file that another program has open is not given up.
    Asked before the first file of many is replaced. (Elsewhere a file that is open does not mind.)"""
    if os.name != 'nt':
        return ''
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32', use_last_error = True)
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.CreateFileW.restype = wintypes.HANDLE
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    delay = 0.001
    while True:
        h = k.CreateFileW(_files._to_extended_path(path), 0x00010000, 7, None, 3, 0, None)  # (the right to delete it, everything shared, an existing file)
        if h != wintypes.HANDLE(-1).value:
            k.CloseHandle(h)
            return ''
        why = ctypes.FormatError(ctypes.get_last_error()).strip()
        if delay > 0.1:
            return why
        time.sleep(delay)                               # (what looks through new files has one open for an instant)
        delay *= 2


class _lock:
    """The engine's own lock of a file, for the moment in which it is replaced."""

    def __init__(self, side, place):
        self.path = side.full(_plain(place))

    def __enter__(self):
        self.lock = _files._acquire_lock(self.path)

    def __exit__(self, *_):
        _files._release_lock(self.path, self.lock)


def _order(plan):
    """What goes first: the files of an artifact, then its meta (an artifact that came in half is none); what is
    replaced after what is new; the sealed list after the new files that it names; a removal at the end, the meta of its
    artifact first."""
    def key(s):
        name = s.place.rpartition('/')[2]
        if s.kind == 'remove':
            return 5, 0 if name in pr.META_NAMES else 1, s.place
        if s.place in (DESCRIPTOR, pr.KEY_FILE):
            return 4, 0, s.place
        if s.place == pr.LIST_FILE:
            return 1, 0, s.place
        if name in pr.META_NAMES:
            return 3, 0, s.place
        if s.kind == 'told' or name == VERSIONS:
            return 2, 1, s.place                        # (after the values that it speaks of: where a run is cut, a person is asked about more)
        return 2 if s.place in plan.sides[s.to].files else 0, 0, s.place
    return sorted(plan.moves(), key = key)


class _Run:
    """The steps of a run, one after the other, and what became of each."""

    def __init__(self, plan, kept, report):
        self.plan, self.kept, self.report, self.done = plan, kept, report, []
        self.replaced = False                           # something that lay there does not lie there any more: it is in the keep

    def failed(self, s, e):
        why = '%s' % e if isinstance(e, ValueError) else '%s: %s' % (type(e).__name__, e.strerror or e)
        self.report['failed'].append(dict(s.says(), why = '%s - %s' % (why.rstrip('.'), CLOSE_IT) if os.name == 'nt' and isinstance(e, PermissionError) else why))
        if s.kept and not self.replaced:                # (asked of the file itself: a drive can say no and have done it)
            to = self.plan.sides[s.to]
            try:
                self.replaced = _hash_of(to.full(s.place))[0] != to.files[s.place][0]
            except OSError:
                self.replaced = True

    def waits(self, s, why):
        s.hold('left', why)
        self.report['left'].append(s.says())

    def came(self, s):
        plan, s.done = self.plan, True
        self.done.append(s)
        self.replaced = self.replaced or s.kind == 'remove' or s.kept is not None
        giver, mine = plan.lists[plan.other(s.to)], plan.lists[s.to]
        if s.kind == 'remove':
            plan.after[s.to].pop(s.place, None)
            mine.record(s.place, None, change = giver.change(s.place), knows = giver.known.get(s.place))
            return
        plan.after[s.to][s.place] = s.sha
        size = os.path.getsize(plan.sides[s.to].full(s.place))
        if s.source or s.data:                          # (new on both sides: one change, found by this run)
            side, place = s.source or (s.to, s.place)
            return mine.record(s.place, s.sha, size, plan.lists[side].first.get((place, plan.sides[side].files.get(place, (None,))[0])), giver = plan.lists[side])
        mine.record(s.place, s.sha, size, giver.first.get((s.place, s.sha)), change = giver.change(s.place), knows = giver.known.get(s.place), giver = giver)

    def one(self, s):
        """A step done - or said why not. The next one goes on."""
        lacks = [x.place for x in s.after if not x.done]
        if lacks:
            return self.waits(s, 'it waits for %s' % lacks[0])
        try:
            _do(self.plan, s, self.kept)
        except (OSError, ValueError) as e:
            return self.failed(s, e)
        self.came(s)

    def follow(self, steps):
        """A sealed-only repository without its key, the side that follows: its sealed list and the files that it names are one
        state. The new files first, which no list names yet; then every file that is replaced is made ready, and none is
        replaced before all of them can be; and where one is not replaced all the same, the ones before it are put back."""
        plan = self.plan
        files = plan.sides[plan.follows].files
        gone = [s for s in steps if s.kind == 'remove']
        new, old = ([s for s in steps if s.kind != 'remove' and (s.place in files) == lies] for lies in (False, True))
        for s in new:
            self.one(s)
        for n, s in enumerate(old if not self.report['failed'] else []):
            try:
                _make_ready(plan, s, 'file-%d' % n)
                s.kept = self.kept.take(plan.sides[s.to], s.place, files[s.place][0], 'a version that follows it came from the other side')
                why = _held(plan.sides[s.to].full(s.place))
                if why:
                    raise PermissionError(None, why)
            except (OSError, ValueError) as e:
                self.failed(s, e)
        put = []
        try:
            for s in old if not self.report['failed'] else ():
                try:
                    _do(plan, s, self.kept)
                except (OSError, ValueError) as e:
                    self.failed(s, e)
                    break
                put.append(s)
        except BaseException:
            self._put_back(put)
            raise
        if self.report['failed']:
            back = self._put_back(put)
            said = [x['path'] for x in self.report['failed']]
            for s in old + gone:
                if any(s is x for x in back):
                    self.came(s)
                elif s.place not in said:
                    self.waits(s, 'a sealed-only repository moves as a whole: it waits for %s' % said[0])
            return
        for s in put:
            self.came(s)
        for s in gone:
            self.one(s)

    def _put_back(self, put):
        """The versions of before back in their places. Returns the steps where that was not possible."""
        still = []
        for s in reversed(put):
            to = self.plan.sides[s.to]
            back = os.path.join(to.root, STAGE, 'back')
            try:
                _copied(s.kept, back)
                with _lock(to, s.place):
                    pr._put(back, to.full(s.place))
            except (OSError, ValueError) as e:
                still.append(s)
                self.report['failed'].append(dict(s.says(), why = 'replaced, and the version of before could not be put back (%s): it is kept in %s' % (e, s.kept)))
            finally:
                pr._drop(back)
        return still


# --- the sealed lists of a sealed-only repository, with its key

def open_list(root, key, uid):
    """The sealed list of a copy opened with the key: (the list, its bytes). Not weighed against the number that this
    machine keeps: that number is of the home's own copy, and the other one may be behind it."""
    try:
        blob = pr._read(os.path.join(root, pr.LIST_FILE))
        d = json.loads(pr.P().unseal(blob, key, place = pr.LIST_PLACE, sodium = pr.sodium()).decode('utf-8'))
    except Exception as e:
        raise Refused('the sealed list of %s is not there, cannot be read, or does not open with the key (%s)' % (root, type(e).__name__))
    if not isinstance(d, dict) or d.get('format') != pr.LIST_FORMAT or str(d.get('repo') or '').lower() != uid or \
            not isinstance(d.get('files'), dict) or not isinstance(d.get('artifacts'), dict):
        raise Refused('the sealed list of %s is no list of this repository' % root)
    if d.get('open'):
        raise Refused('%s is written back in clear (unprotect): cx protection protect seals it again first' % root)
    if d.get('was'):
        d = pr._settled(dict(pr._row_at(root), root = root), d)
        if d.get('was'):
            raise Refused('a write into %s is under way, or was cut and cannot be settled now: again in a moment' % root)
        d['was'] = {}                                   # (its file still says so: it is written again)
    return d, blob


def _put_list(side, key, d, serial, blob = None):
    """A sealed list put in place in one copy. Not through the engine's own writer: that one counts the numbers of
    ONE folder, and a higher number written into the other copy would make this machine refuse its own list."""
    if blob is None:
        d = dict(d, format = pr.LIST_FORMAT, repo = side.uid, serial = serial, made = _now())
        blob = pr.P().seal(json.dumps(d, sort_keys = True, separators = (',', ':')).encode('utf-8'), key, place = pr.LIST_PLACE, sodium = pr.sodium())
    path = os.path.join(side.root, pr.LIST_FILE)
    tmp = os.path.join(side.root, STAGE, 'list')
    with open(tmp, 'wb') as f:
        f.write(blob)
        pr._onto_the_disk(f)
    pr._put(tmp, path)
    return blob


class SealedLists:
    """The two sealed lists while a run goes: what each has to name at the end, written before (all that comes, beside what
    lies there) and after. A list keeps every part of its own that this run does not change - the files, the artifacts, a
    holder's word for the code (pr.CODE_LIST), and what a later engine may add."""

    OWN = ('format', 'repo', 'serial', 'made', 'was')   # what each writing of a list says anew

    def __init__(self, plan):
        self.plan, self.now = plan, dict(plan.sealed)
        self.blobs = {s: plan.blobs[s] for s in plan.sealed}

    def _content(self, d):
        return dict({k: v for k, v in d.items() if k not in self.OWN}, was = d.get('was'))

    def before(self):
        """The list first, as the engine writes a sealed file: it names the bytes that come beside those that lie there. Where
        a run is cut, what lies there by then decides (pr._settled), and no version that came is without a name."""
        for to in (HERE, THERE):
            coming = [s for s in self.plan.moves(to) if s.kind != 'remove' and s.place != pr.KEY_FILE and
                      (s.place.endswith(pr.SUFFIX) or s.place.rpartition('/')[2] in pr.META_NAMES)]
            if not coming:
                continue
            d = dict(self.now[to], files = dict(self.now[to]['files']), artifacts = dict(self.now[to]['artifacts']))
            was = {'files': {}, 'artifacts': {}}
            given = {(x.get('meta'), x.get('sha256')): (uid, x) for uid, x in self.plan.sealed[self.plan.other(to)]['artifacts'].items()}
            for s in coming:
                if s.place.endswith(pr.SUFFIX):
                    was['files'][_plain(s.place)] = d['files'].get(_plain(s.place))
                    d['files'][_plain(s.place)] = s.sha
                elif (s.place, s.sha) in given:
                    uid, line = given[(s.place, s.sha)]
                    was['artifacts'][uid] = d['artifacts'].get(uid)
                    d['artifacts'][uid] = line
            d['was'] = was
            self._write(to, d, int(d.get('serial') or 0) + 1)

    def _write(self, to, d, serial, blob = None):
        self.blobs[to] = _put_list(self.plan.sides[to], self.plan.key, d, serial, blob)
        self.now[to] = dict(d, serial = serial)

    def wanted(self, done = ()):
        """What the list of each copy has to name: what it named, without what this run removed, and with what this run
        brought - under the hash that the other list vouches for. Bytes that merely lie on both
        sides are not vouched for by that: somebody without the key can put an older file back into one copy that the
        other one still names. After a run that was cut also what lies here, was not named here, and the other list names; and
        what went from here is not named any more where the other list does not name it either."""
        plan, want = self.plan, {}
        for me in (HERE, THERE):
            mine, other, files = plan.sealed[me], plan.sealed[plan.other(me)], plan.after[me]
            gone = set(_plain(x.place) for x in done if x.kind == 'remove' and x.to == me)
            came = {x.place: x for x in done if x.kind != 'remove' and x.to == me}
            cut = plan.lists[me].cut and plan.one_way in (None, me)
            went = (lambda p: p not in files and not plan.sides[me].hidden(p)) if cut else (lambda p: False)
            stays = {p: h for p, h in mine['files'].items() if p not in gone and (p in other['files'] or not went(p + pr.SUFFIX))}
            d = dict(self._content(mine), files = stays, artifacts = dict(mine['artifacts']), was = None)
            for x in came.values():
                if x.place.endswith(pr.SUFFIX) and x.place not in SEALED_NAMES and (x.data or other['files'].get(_plain(x.place)) == x.sha):
                    d['files'][_plain(x.place)] = x.sha
            for p, h in other['files'].items() if cut else ():
                if p not in d['files'] and files.get(p + pr.SUFFIX) == h:
                    d['files'][p] = h
            for uid, line in other['artifacts'].items():
                place = line.get('meta')
                if files.get(place) == line.get('sha256') and (place in came or cut and uid not in mine['artifacts']):
                    d['artifacts'][uid] = line
            d['artifacts'] = {u: x for u, x in d['artifacts'].items() if x.get('meta') not in gone and (u in other['artifacts'] or not went(x.get('meta') or ''))}
            if isinstance(mine.get(pr.CODE_LIST), dict):
                d[pr.CODE_LIST] = self._code(me, came, files, cut, went)
            want[me] = d
        return want

    def _code(self, me, came, files, cut, went):
        """A holder's word for the code of a copy: as it was, and for a file of code that came (or that a run which was cut
        brought) as the list of the other copy gives it for those very bytes. A copy without the word gets none."""
        plan, theirs = self.plan, self.plan.sealed[self.plan.other(me)].get(pr.CODE_LIST)
        code, theirs = dict(plan.sealed[me][pr.CODE_LIST]), theirs if isinstance(theirs, dict) else {}
        for place in [p for p in code if p not in files and (p in plan.sides[me].files or p not in theirs and went(p))]:
            del code[place]                             # (this run removed it, or the one before that was cut)
        for place, sha in theirs.items():
            if files.get(place) == sha and (place in came or cut and code.get(place) != sha):
                code[place] = sha
        for place, x in came.items():
            if x.kind == 'twice' and code.get(place) == plan.sides[me].files[place][0]:
                code[place] = x.sha                     # (the same code, sealed anew)
        return code

    def settled(self):
        """Whether the two lists are as they should be with nothing moved."""
        want = self.wanted()
        return all(self._content(self.now[s]) == want[s] for s in want) and (self.blobs[HERE] == self.blobs[THERE] or want[HERE] != want[THERE])

    def after(self, done):
        """Both lists name what lies there now. Equal lists become one file."""
        plan, want = self.plan, self.wanted(done)
        top = max(int(self.now[s].get('serial') or 0) for s in (HERE, THERE))
        may = [s for s in (THERE, HERE) if plan.one_way in (None, s)]
        right = {s: self._content(self.now[s]) == want[s] for s in (HERE, THERE)}
        if want[HERE] == want[THERE]:
            if self.blobs[HERE] != self.blobs[THERE] or not right[HERE]:
                best = max((HERE, THERE), key = lambda s: (int(self.now[s].get('serial') or 0), _sha(self.blobs[s])))
                blob, d, serial = (self.blobs[best], self.now[best], top) if right[best] else (None, self._bare(want[HERE]), top + 1)
                for to in may:
                    if blob is None or self.blobs[to] != blob:
                        self._write(to, d, serial, blob)
                        blob = self.blobs[to]
        else:
            for to in may:
                if not right[to]:
                    self._write(to, self._bare(want[to]), top + 1)
        pr._lists.clear()                               # (what this process kept of the home's own list)
        return {s: int(self.now[s].get('serial') or 0) for s in (HERE, THERE)}

    def _bare(self, d):
        return {k: v for k, v in d.items() if k not in self.OWN}


###########################################################################################################
# the two commands

def _stage(sides, there):
    """The folder for files on their way, in each copy: made empty, or taken away. Both are looked at before one is touched."""
    paths = [os.path.join(s.root, STAGE) for s in sides]
    for path in paths:
        if _files.is_link(path) or os.path.lexists(path) and not os.path.isdir(path):
            raise Refused('%s is no folder of the exchange (a link, a file): somebody put it there - remove it' % path)
    for path in paths:
        if os.path.isdir(path):
            shutil.rmtree(path)
        if there:
            os.mkdir(path)


class _Turns:
    """Both copies for this run alone: the lock of each list, and the writer's turn of a protected repository - no holder
    writes into it meanwhile, and no new repository key is taken. In one order whichever of the two is named first."""

    def __init__(self, sides):
        self.sides, self.held = sorted(sides, key = lambda s: os.path.normcase(os.path.realpath(s.root))), []

    def __enter__(self):
        try:
            for s in self.sides:
                path = os.path.join(s.root, LIST_FILE)
                lock = _files._acquire_lock(path, what = 'the exchange')
                self.held.append(lambda path = path, lock = lock: _files._release_lock(path, lock))
                if s.protected:
                    turn = pr.turn(s.root)
                    turn.__enter__()
                    self.held.append(lambda turn = turn: turn.__exit__(None, None, None))
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_):
        while self.held:
            self.held.pop()()


def _one_repository(here, there, uid):
    if os.path.realpath(here.root) == os.path.realpath(there.root):
        raise Refused('both are one folder: %s' % here.root)
    for a, b in ((here, there), (there, here)):
        if _files.is_path_within(os.path.realpath(a.root), os.path.realpath(b.root)):
            raise Refused('one copy lies inside the other: %s' % b.root)
    if not pr.UID.match(here.uid) or here.uid != there.uid or uid and here.uid != uid:
        raise Refused('not two copies of one repository: the line "artifact:" of %s names %s here and %s there%s' % (
            DESCRIPTOR, here.uid or 'no UID', there.uid or 'no UID', ' (this home registered the folder as %s)' % uid if uid and uid != here.uid else ''))
    if here.base != there.base:
        raise Refused('the line "subdir:" of %s differs: %r here, %r there' % (DESCRIPTOR, here.base, there.base))


COPY_ANEW = ('Where a new repository key was taken for one of them (cx protection rekey), or it was protected anew: copy the folder anew from the copy that '
             'counts - what the other one alone holds is taken out of it first, by a holder of its key')


def _key_in_force(here, there, key):
    """A key that is not the one in force any more seals nothing: a new repository key was taken since the call got it."""
    for s in (here, there):
        said = pr.key_of_before_said(s.root, key)
        if said:
            raise Refused('%s. %s' % (said, COPY_ANEW))


def _one_key(here, there, key, same_key):
    """Both copies are protected in the same way, with the same repository key - else a sealed file that moves would
    not open where it arrives."""
    if here.protected != there.protected or here.strict != there.strict:
        raise Refused('one copy is %s and the other is not: protect both (or copy the folder anew)' % ('protected' if here.protected != there.protected else 'sealed-only'))
    if not here.protected:
        return
    marks = []
    for s in (here, there):
        try:
            marks.append(_sha(pr._read(os.path.join(s.root, pr.KEY_FILE))))
        except OSError:
            raise Refused('the key file of %s is not there or cannot be read' % s.root)
        if not s.row['block']:
            raise Refused('%s of %s has no block "protected:"' % (DESCRIPTOR, s.root))
    if marks[0] != marks[1]:
        same = same_key(there.root) if key and same_key else None
        if not same:
            raise Refused('the key files of the two copies differ, and %s: nothing is moved - a sealed file of another key would not open where it arrives. %s' % (
                'they hold two repository keys' if same is False else 'only a call that opens both can say whether they hold one key (run it where the key opens)', COPY_ANEW))


def _two_copies(root, other, uid, key, same_key):
    """The two copies as they lie there now, and the key that counts for them - or Refused."""
    here, there = Side(HERE, root), Side(THERE, other)
    _one_repository(here, there, uid)
    key = key if here.protected else None
    for s in (here, there) if here.protected or there.protected else ():
        if pr.rekey_said(s.root):
            raise Refused(pr.rekey_said(s.root))
    _one_key(here, there, key, same_key)
    if key:
        _key_in_force(here, there, key)
    return here, there, key


def exchange(root, other, uid = None, key = None, same_key = None, dry_run = False, one_way = None, only = None, take_code = False,
             take_removals = False, bring_back = False, first = False, keep = None, machine = None):
    """Two copies of one repository, each given what it lacks. `root`: the copy of this home; `other`: the folder of the
    other one; `uid`: what the home registered the first as; `key`: the repository key that the call holds, or None;
    `same_key(folder)`: whether the key file of the other copy opens to that key; `one_way`: 'here' or 'there', the only
    side that gets something; `only`: patterns of paths; `first`: two copies of a sealed-only repository that never
    exchanged anything, on the word of a person; `keep`: () -> the folder that takes what is replaced or removed.
    Returns the report. Raises Refused where nothing was moved; a run that stopped half way (a full drive) returns its
    report all the same, with the reason under `stopped`."""
    words = (one_way, only, take_code, take_removals, bring_back, first, keep, machine)
    here, there, own = _two_copies(root, other, uid, key, same_key)
    if dry_run:
        return _exchange(here, there, own, True, *words)
    with _Turns([here, there]):
        # (asked again now that nobody else writes: a new repository key may have been taken while this run waited)
        kinds = [(s.protected, s.strict) for s in (here, there)]
        here, there, own = _two_copies(root, other, uid, key, same_key)
        if kinds != [(s.protected, s.strict) for s in (here, there)]:
            raise Refused('the repository was protected, or written back in clear, while this command began: again')
        return _exchange(here, there, own, False, *words)


def _exchange(here, there, key, dry_run, one_way, only, take_code, take_removals, bring_back, first, keep, machine):
    sides = {HERE: here, THERE: there}
    lists = {s: Entries(sides[s].root, machine) for s in sides}
    unfinished = any(x.unfinished for x in lists.values())
    here.key = there.key = key if here.protected else None
    run = lists[THERE].run = lists[HERE].run            # (what both copies hold by now, and neither had before, is ONE change)
    for s in sides:
        sides[s].scan()
    for s, x in lists.items():
        x.weigh(lists[THERE if s == HERE else HERE])
    for s, x in lists.items():
        x.bring_up_to_date(sides[s], lists[THERE if s == HERE else HERE])
    plan = Plan(here, there, lists, key, take_code, take_removals, bring_back, only, one_way)
    if here.strict and key:
        _numbers(plan, first)
    plan.make()
    for s, x in lists.items():
        if x.doubted:
            plan.notes.append('%d file(s) of the copy in %s are not as its list says, and the list came there with a copy of the folder (or the folder was moved): which '
                              'version is newer is not known of them, and one that is missing was never there. A first exchange right after the copy avoids that'
                              % (x.doubted, sides[s].root))
        if x.lost:
            plan.notes.append('the list of the copy in %s does not know the last exchange of these two: it was lost, or an older one was put back. What differs there '
                              'is a conflict - of a data file of a dated entry both versions are kept' % sides[s].root)
    report = {'run': run, 'dry_run': dry_run, 'here': here.root, 'there': there.root, 'uid': here.uid, 'unfinished_before': unfinished,
              'same': plan.same, 'moved': [], 'both': [], 'left': [s.says() for s in plan.left()], 'failed': [],
              'not_looked_into': plan.closed, 'notes': plan.notes, 'stopped': None,
              'kept_in': None, 'first': plan.mark is None, 'odd_lines': {s: lists[s].odd for s in lists}}
    if dry_run:
        report['moved'], report['both'] = [s.says() for s in _order(plan)], _both_said(_order(plan))
        return report
    plan.after = {s: {p: x[0] for p, x in sides[s].files.items()} for s in sides}
    sealed = SealedLists(plan) if here.strict and key else None
    if not plan.moves() and not unfinished and not plan.alike and not plan.doubted and plan.mark is not None and \
            all(x.marks[plan.mark][0] == x.n for x in lists.values()) and (sealed is None or sealed.settled()):
        return report                                   # (nothing moves, and nothing is new since the last mark: the lists stay as they are)
    taken = [s for s in plan.moves() if s.kind == 'remove' or s.place in plan.sides[s.to].files]
    if taken and keep is None:
        raise Refused('no place is given for what is replaced or removed (keep)')
    kept = Keep(os.path.join(keep(), '%s-%s' % (_now().replace(':', ''), run))) if taken else None
    _stage(sides.values(), True)
    steps, go, numbers = _order(plan), _Run(plan, kept, report), {}
    try:
        _begun(plan)
        for s in sides:
            lists[s].begin(run)
            lists[s].write()
    except BaseException:
        _stage(sides.values(), False)                   # (nothing was moved)
        raise
    try:
        try:
            if sealed:
                sealed.before()
            if plan.follows:
                go.follow(steps)
            else:
                for s in steps:
                    go.one(s)
        finally:
            # (also where the run is stopped: what came is in the lists, and the sealed lists name what lies there)
            try:
                if sealed:
                    numbers = sealed.after(go.done)
                    for s in sides:
                        plan.after[s][pr.LIST_FILE], size = _hash_of(os.path.join(sides[s].root, pr.LIST_FILE))
                        lists[s].record(pr.LIST_FILE, plan.after[s][pr.LIST_FILE], size)
            finally:
                _ended(plan, go.done)
        if not report['failed']:
            for s in sides:
                lists[s].mark(run, numbers.get(s), numbers.get(plan.other(s)), lists[plan.other(s)].place)
                lists[s].write()
    except OSError as e:
        # (files came, or may have: the report says which, and the next run goes on)
        report['stopped'] = '%s: %s' % (type(e).__name__, e.strerror or e)
    if report['stopped']:
        said = set((x['path'], x['to']) for x in report['failed'] + report['left'])
        report['failed'] += [dict(s.says(), why = 'the run stopped before it') for s in steps if not s.done and (s.place, s.to) not in said]
    report['moved'], report['both'] = [s.says() for s in go.done], _both_said(go.done)
    report['kept_in'] = kept.folder if go.replaced else None
    return report


def _both_said(steps):
    """The dated files whose two versions are kept, each once: its path, the version beside it, whose version is at the path."""
    return list({s.both['path']: s.both for s in steps if s.both}.values())


def _begun(plan):
    """What a look at both copies says of them, in their lists before anything moves. Where both hold the same, a copy that never
    exchanged anything calls it what the other one calls it (so a third copy that met the other one knows it too), and two that
    did know what both know."""
    here, there = plan.lists[HERE], plan.lists[THERE]
    for place in plan.alike:
        if there.alone and not there.lost and there.at(place) and here.at(place):
            there.adopt(place, here)
        elif here.alone and not here.lost and there.at(place) and here.at(place):
            here.adopt(place, there)
        else:
            _both_know(plan, place)
    for side, place in dict.fromkeys(plan.doubted):
        x, (sha, size) = plan.lists[side], plan.sides[side].files[place]
        x.record(place, sha, size, anew = True, giver = False)


def _both_know(plan, place):
    known = {s: dict(plan.lists[s].known.get(place, {})) for s in (HERE, THERE)}
    for s in (HERE, THERE):
        plan.lists[s].learn(place, known[plan.other(s)])


def _ended(plan, done):
    """What each copy knows by now, in its list: after the files themselves are on the disk, and their names."""
    try:
        pr._names_onto_the_disk(sorted(plan.folders))
        for place in [s.place for s in done] + [pr.LIST_FILE]:
            if plan.after[HERE].get(place) == plan.after[THERE].get(place):
                _both_know(plan, place)
        plan.lists[HERE].meet(plan.lists[THERE])
        plan.lists[THERE].meet(plan.lists[HERE])
    finally:
        try:
            for s in (HERE, THERE):
                plan.lists[s].write()
        finally:
            _stage(plan.sides.values(), False)


def _numbers(plan, first):
    """The two sealed lists opened, and whether the state of each may be weighed against the other: a copy whose list
    has a lower number than at the last exchange was put back to a state of before."""
    if pr.list_look(plan.sides[HERE].row, plan.key, 'file')[0] is None:
        raise Refused('the sealed list of %s does not count on this machine%s - cx protection status says how it is put right' % (
            plan.sides[HERE].root, ': ' + pr.older_said(plan.sides[HERE].row) if pr.older_list(plan.sides[HERE].uid) else ''))
    for s in (HERE, THERE):
        plan.sealed[s], plan.blobs[s] = open_list(plan.sides[s].root, plan.key, plan.sides[s].uid)
    if plan.blobs[HERE] == plan.blobs[THERE] or plan.mark is None and first:
        return
    if plan.mark is None:
        raise Refused('these two copies of a sealed-only repository have no exchange in common, and their sealed lists differ: which files are older, '
                      'and which were removed on purpose, is not known. Where both are what they should be: the same command with --first')
    for s in (HERE, THERE):
        # (the number of each copy as both lists say it: the list of the other copy is the word of whoever writes its folder)
        for number in (plan.lists[s].marks[plan.mark][1].get('own', 0), plan.lists[plan.other(s)].marks[plan.mark][1].get('other', 0)):
            if int(plan.sealed[s].get('serial') or 0) < number:
                raise Refused('the copy in %s holds an OLDER state than at the last exchange (its sealed list has the number %s, and had %s then): it was '
                              'put back. Nothing is moved: copy the folder of the newer one anew' % (plan.sides[s].root, plan.sealed[s].get('serial'), number))


def entries(root, check = False, anew = None, machine = None, key = None):
    """The list of one copy brought up to date - or, with `check`, asked what changed behind its back (nothing is
    written). `anew`: () -> a folder that takes the list as it is: a new one is begun. `key`: of a protected repository, where
    the call holds it."""
    side = Side(HERE, root)
    side.key = key if side.protected else None
    if check:
        x = Entries(side.root, machine)
        side.scan()
        new, changed, gone = x.look_at(side)
        return dict(_said(side, x, new, changed, gone), there = x.there)
    with _Turns([side]):
        x = Entries(side.root, machine)
        moved_to = None
        if anew is not None and x.there:
            moved_to = os.path.join(anew(), '%s-%s-%s' % (_now().replace(':', ''), side.uid, LIST_FILE.lstrip('.')))
            _copied(x.path, moved_to)
            os.remove(x.path)
            x = Entries(side.root, machine)
        side.scan()
        new, changed, gone = x.bring_up_to_date(side)
        if x.lines:
            unfinished = x.unfinished
            x.mark(os.urandom(8).hex())
            if unfinished:
                x.begin('unfinished')                   # (an exchange that was cut stays said until the next one ends)
            x.write()
        return dict(_said(side, x, new, changed, gone), there = True, moved_to = moved_to)


def _said(side, x, new, changed, gone):
    # (a protected repository whose list was begun before it was sealed: hashes of clear files - what they held can be
    # guessed and confirmed by whoever reads the list)
    clear = [p for p in x.held if side.protected and side.in_clear(p) and not p.rpartition('/')[2] in pr.META_NAMES] if side.protected else []
    return {'root': side.root, 'uid': side.uid, 'list': x.path, 'files': len(side.files), 'new': new, 'changed': changed, 'gone': gone,
            'left_out': [{'path': p, 'why': w} for p, w in sorted(side.odd.items())] + [{'path': p, 'why': 'waits in clear'} for p in sorted(side.waits)],
            'odd_lines': x.odd, 'unfinished': x.unfinished, 'of_clear_files': len(clear)}
