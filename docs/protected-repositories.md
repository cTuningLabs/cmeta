# Protected repositories

[Protected files and keys](protection.md) seals one file at a time. A **protected repository** is the next step: the
files of all its artifacts are sealed at rest with a key of the repository's own, and the engine opens them in
memory for a call that holds the key. Without the key the repository is hidden: not found, listed, searched or read.
A copy of its folder - a clone, a backup, a synced folder - is unreadable bytes with readable names.

This page is the workflow: protect a repository, read it, let a program write plain files into it, add readers, and
what a machine keeps by itself so that somebody who can write the folder and holds no key cannot weaken it.

New in 0.50.0. It needs libsodium ([protection.md](protection.md), section 1); without
it cMeta works as before and protected repositories stay locked.

---

## 1. Protect a repository

```bash
cx protection.key person my-key                     # once per machine: your own key (protection.md, section 2)
cx protection protect people --for=my-key           # the repository "people", for the holders of that key
cx protection status people                         # what is there: counts only, no key needed
```

- Every file of its artifacts becomes `<file>.fpk`, sealed with the repository key and bound to its place in the
  repository: a sealed file moved to another place does not open.
- What stays readable: `_cmr.yaml`; of every `_cmeta` the alias, the UID, the category, the tags and the times (the
  index finds artifacts without a key); the names of folders and files; the category definitions (`category/`);
  the engine's lock of a file while it is written (`<file>.lock`, which holds nothing or one short line of the
  engine's own: no content).
  So name an artifact by something that may be read - a UID rather than a person's address.
- The repository key is in `_cmr.protected.fpk`, sealed **for** the readers named with `--for` (one more with each
  `--for+=<key>`): a person's, a team's or a machine's key of `protection.key`. Nothing secret is needed for the
  first `protect`. The block `protected:` of `_cmr.yaml` says that the repository is protected.
- Later, `cx protection protect people` seals what was written in clear since. Done twice, it does nothing.
- For a repository that is kept in git, `protect` makes sure that the file `.gitattributes` at its root holds the
  line `*.fpk binary` - in every repository that it seals, kept in git or not (the file is made, or the line added
  at its end; nothing else of it is changed, what another line of it says of the same files is not weighed, and the
  file is never sealed). Git guesses whether a file is text: a sealed file that it took for text would have its line
  ends changed by a checkout where git is set to change them, and would not open.
- Code is never loaded from a sealed file: keep Python files in a repository that is not protected (`status`
  counts the sealed ones as `code sealed`). The one exception is the code of the categories of a sealed-only
  repository: it counts after a holder of the key gave their word for it, in clear or sealed (section 4).

## 2. Read it

- **Locked = hidden.** A call that does not hold the key does not find, list, search or read anything of the
  repository - whatever the page or the script does.
- **On your own machine**, a command line opens what a key of this machine that needs no passphrase opens, when
  you ask for it:

  ```bash
  CMETA_PROTECTION_AUTO=yes cx person find            # Windows: set CMETA_PROTECTION_AUTO=yes
  ```

- **A program** (a site's server) hands over the keys that are open for a person with each call: the control word
  `protection_keys` = `{<repository UID>: <key>}` of the request. The engine takes it out of the request before
  anything else sees it - no log, no `ctx`, no error text holds it. The keys hold for that call and every call it
  makes; a nested call may only drop keys. The word is a program's: a command line that spells it - typed, or in a
  file that a word of the line names - is refused before anything is looked up, and before a log of the engine
  keeps the line (a key typed there would stay in the history of the shell and show in the list of processes).
  A program that sets the keys of its thread itself is not taken for the machine either: the machine's own keys
  are the ones that the engine opened for a command line.
  The engine takes a handed key as it is: it does not compare it with the repository's key file, nor with what
  the machine remembers - that is the work of whoever opened the key (a server that keeps a pin of the first key
  of each repository has `check_pin` for it). A call that hands, under a repository's UID, a key that is NOT that
  repository's sees the names of its artifacts and the clear part of each meta, and opens nothing that is sealed
  (a file read and the `update` of a sealed artifact are refused: "does not open with the key of its
  repository") - but an `add` there writes a NEW artifact sealed with the handed key, which the repository's own
  key does not open (`cx protection status` counts it: `not_opening`; not in a repository that was given a NEW
  repository key, section 6: its key file says which key is in force, and a writer with another one is refused),
  and a `delete` removes an artifact that it
  names, as whoever writes the folder can (a `move` is refused: the sealed files do not open). A SEALED-ONLY
  repository refuses its `add`: its sealed list does not open with that key. Its lookups (`find`, `load`) also
  answer nothing of the repository and nothing opens, as for a call with no key - so it names nothing there to
  move or to delete -, in a category that has an index and in one that has none, whose lookups scan the
  folders. In a category that has an index the category's `reindex` and `index`, which scan the folders too,
  ask no sealed list: they answer such a call the names of the artifacts and the clear part of each meta in a
  sealed-only repository too. In both kinds
  such a call counts as one that may see the repository's folders: a sentence that names a folder - the refusals
  where one UID is in two folders, below - names it to that call as to a holder. And a key that opens nothing
  does not make a folder of the repository count as gone: where the sealed meta does not open for a call, the
  line `artifact:` is read from the clear part - for a pair of one UID in two folders, for a category's
  `reindex`, and for an index run, which keeps the repository's artifacts in the index. The same holds for a
  holder and a folder whose sealed meta the repository's own key does not open: its line `artifact:` is read
  from the clear part, and the folder is in the index by it after a holder's index run as after anybody's - as a
  folder with a clear meta alone is. A holder who asks for such a folder is answered that clear part and nothing
  sealed. In a SEALED-ONLY repository a holder is answered so only where the sealed list vouches for the folder's
  clear part - an artifact of the repository's own whose sealed meta was replaced -, and nothing at all where it
  does not (a folder that somebody put there). Whoever
  writes the repository's folder can make both folders; what such a folder can bring about is said under "One
  UID in two folders", below. They can also change the line `artifact:` in the clear part beside a sealed meta
  that opens. Nothing vouches for the clear part in a repository that is not sealed-only: a call with the key
  reads the line from the sealed whole, a call without it from the clear part. A SEALED-ONLY repository, whose
  sealed list vouches for the clear part of every meta, answers nobody for such an artifact: `cx protection
  status --open` counts it (`meta_not_vouched`).
  WHAT A CHANGED LINE CANNOT DO on a machine that opened the repository. Such a machine remembers the folder as
  that repository (section 5), and for a call that CANNOT OPEN it the records that the index holds of its
  folders STAND, while a folder lies at their path, whatever the clear files there say by now. A call cannot
  open the repository when it holds no key of it; when the folder stays locked or is not as the home registered
  it (then no call can); and, in a sealed-only repository, when its sealed list does not open with the key of
  the call - a key that is not the repository's, or a list that somebody replaced. For such a call:
  - an index run - of one repository, or `cx --reindex` - takes no such record away and indexes its folder
    under no other UID (it says "... folder(s) of a protected repository that this machine remembers stay in
    the index as they were"), and another folder that carries the UID - ELSEWHERE, or in the repository itself
    - is left out of the index and said, as the second folder of a UID always is. A run that does not index
    the repository again, and still reads it for a category that another repository brought or changed, does
    the same;
  - the repository's own `_cmr.yaml` taken away, made unreadable or left without its line `artifact:` takes
    no record away either: while the folder is there, the repository stays in the index as it was - an index
    run of another repository, or of everything, reads nothing of that folder but the definitions of the
    categories that the repository defines itself (they are code, in clear in every state), and says so;
  - a category whose DEFINITION is away for a run - the repository that defines it was unplugged, or cannot be
    reached - is not known to that run, and its index file goes with the run. Not where the file holds a record
    of a protected repository that this machine remembers: the file stays, with those records alone, and they
    are there when the definition is back (a folder of the repository that the index had left out, because a
    folder elsewhere carried its UID and held the record, takes the record there, with its own alias);
  - a category's own `reindex`, `index`, `add`, `copy` and `move` give the UID to no folder elsewhere: they are
    refused and make no folder, and a category's `reindex` of the artifact's own folder takes no record away;
  - a command that MAKES the artifact that it does not find - `update --create`, `set`, `get` - makes none
    under the alias or the UID of an artifact of a protected repository that did not open for it (the folder
    stays locked, or the command asked this machine for its keys and none opened the repository): the name is
    "not found" for that command, and what it would make would lie in another repository, in clear. It is
    refused, names the repository, and nothing is made. A name with a repository in front, and a name that
    stands nowhere, are made as they always were; a call that was handed keys, and none of this repository, is
    told nothing of it;
  - a record that stands keeps the clear part of the meta, and no more.
  So a holder who asks by the UID is answered the artifact itself (in a sealed-only repository whose list does
  not vouch for the changed clear part: nobody) - or, once an index run met a second folder in a repository
  that comes BEFORE the protected one in the home's list, the refusal that names both folders ("One UID in two
  folders", below) -, and what a holder writes by the UID lands in no clear file. A holder's `cx protection
  protect` writes the clear part again from the sealed whole, and indexes the repository as a holder does.
  WHICH command holds the key: a call that a program hands it to - and, on a machine whose key opens by itself
  (`CMETA_PROTECTION_AUTO=yes`), a command line, for the repositories that are protected repositories of the
  home when the command STARTS and whose key the machine opens then. An index run that such a command line
  makes BEFORE a key is open - in the command that brings the repository into the home (`cx repo plug`, a
  first `cx repo pull`, a `cx repo unzip` that brings its key file) or lets the home take a folder's new name
  (`cx repo reindex <folder> --take_identity`,
  section 5), and where the engine builds or mends its index by itself while the keys are opened - is made
  AGAIN with the keys that open by then, and the command says what that second run left out.
  WHAT IS LEFT:
  - A call that hands a key which is NOT the repository's, in a repository that is NOT sealed-only, counts as
    one that opens it (no sealed list tells that key from the repository's own). Its index run of the
    repository, and its category `reindex` of the artifact's own folder, read the changed line and take the
    record from under the artifact's UID; its command that brings a folder elsewhere with that UID into the
    index hands the record to that folder. Nothing is refused or said; a holder who asks by the UID is
    answered THAT folder, and what a holder writes by the UID lands there, in clear. A holder's index run of
    the protected repository (`cx repo reindex <repository>`, `cx --reindex`) mends it, and a holder's
    `cx protection protect` closes it for that artifact. A program hands the key that it opened from the
    repository's key file, and no other.
  - Whoever writes the repository's folder can REMOVE the folder of an artifact. Its record leaves the index
    at the next index run, whoever runs it (a place where nothing lies is empty for every call), and a folder
    elsewhere that carries its UID is then the artifact under that UID - a UID alone does not say which
    repository: a holder who asks by the UID alone is answered that folder and writes into it in clear, and
    nothing is said.
  - A category that keeps NO index (`no_index`) has no record that could stand. While the repository stays
    locked - or does not open for a command that asked this machine for its keys: a key file that opens
    nothing, a sealed list that is gone -, nothing of its folder is read, and an artifact of such a category
    that is asked for by its UID or its alias alone is the folder that ANOTHER repository holds under that
    name: a `load` or a `find` is answered that folder. An `update`, a `set`, a `get` that would make the
    artifact, a `delete`, a `move` (a rename too) and a `copy` that name no repository are refused for as long
    as that repository holds a folder of the category, and say so (a name with its repository in front names
    what is meant). Keep an index for a category whose artifacts are protected.
  - An index that is built where NONE was - the index folder of the home removed - has no record that could
    stand: its first run reads the clear files. Only whoever writes the home can bring that about: do not
    remove the index folder of a home while one of its repositories stays locked (`cx --reindex` rebuilds the
    index and keeps what stands). And a
    repository whose FOLDER is not there at all - a drive that is detached - is out of reach as every other
    one: its records leave with the next index run, and come back when it is indexed again.
  - A machine that remembers nothing of the folder - it never opened the repository, or was told to forget
    the folder (`cx protection forget`), or its home is a new one - takes the folder for what its clear files
    say. There a call that cannot open the sealed whole takes a folder whose clear line was changed for one
    that no longer holds the artifact's UID: its index run of the repository takes the record from under that
    UID, and its command that brings a folder elsewhere with the UID into the index hands the record to that
    folder. The first command there that opens the key keeps the folder from then on; a holder's index run
    mends what came about before.
  In all three a call that NAMES the repository with the UID (`<repository>:<UID>`) is never answered a folder
  elsewhere and never writes into one: where the record under the UID is not the repository's, it is told "not
  found". So a program that writes private data names the repository with the UID. `cx protection status
  <repository> --open` is the question in every case: it answers `protected`, with its counts, only where the
  block is there and the key opens.
- **A page's code** reads through the engine's reader, which behaves as `os` and `builtins` do and sees the sealed
  files under their plain names:

  ```python
  from cmeta import protected as pr
  open = pr.open                    # this module only: builtins.open is not changed
  ```

  `isfile`, `exists`, `listdir`, `scandir`, `walk`, `glob`, `open`, `read_bytes`, `read_text`, `load`, `getmtime`,
  `getsize` and `stat` are there. A thread that a page starts gets the keys only when the page hands them over:
  `pr.carry(fn)`. The scope of the call (`hide_repos`, a clearance, grants, write scopes) is not the thread's: it
  lives on the engine object, and threads that work for one call through ONE engine object share it. What sets
  it aside for a moment - a call into the config category where a clearance or a write scope holds, the engine's
  own artifacts (`CMeta.own_artifact`) - sets it aside for every thread that acts through that object in that
  moment, and puts back what it found: where the moments of two threads cross, the object can be left without
  the scope of the call until the call ends (never past the lock of a protected repository: the keys are per
  thread). Such threads call the engine one at a time, or have an engine object each. The READ of what the
  machine remembers, which the lookups of protected repositories make, sets nothing aside: it is read whatever
  the call may see. One call of the kind above a lookup does make: a lookup that answers a UID which a second
  folder carries asks the setting `duplicate_uids` of the config - once per engine object, and not where the
  environment says the setting (`CMETA_DUPLICATE_UIDS`).
- Nothing that is opened is ever written to a disk.
- A write through the engine with the key is sealed in memory; without the key, a write beside a sealed file is
  refused.

## 3. A program that writes plain files

An import, an editor or a script that knows nothing of sealing works on plain files:

```bash
cx protection unprotect people          # everything written back in clear
#   ... the program writes its files ...
cx protection protect people            # sealed again with the key it had, for the same readers
```

On the machine that ran `unprotect`, the same day, the `protect` that follows asks nothing. What is in the folder at
that moment is taken as the repository: do not commit, push or sync between the two commands.

## 4. Sealed-only: when who may write matters

```bash
cx protection protect people --for=my-key --sealed_only           # said the first time
```

For a repository that is the ground truth of something - who has which clearance, for example - reading is half of
the matter. In a sealed-only repository:

- no clear file of an artifact is read, and none is run: a Python file that lies in clear in an artifact's folder
  (`api_v1.py`, or one that a program loads with `utils.sys.load_module`) is not there for the engine, whoever put it
  there. (A script or a source file that a tool of the system opens by its path is not the engine's to refuse.);
- a sealed file counts only when the repository's **sealed list** (`_cmr.sealed.fpk`, sealed with the repository
  key, so that only a holder of the key writes it) names its place with the hash of its sealed bytes. An older
  sealed file put back in the place of a newer one, or a sealed file that the list does not name, is not read;
- the list carries a NUMBER that grows with every write. An older LIST put back with the files of its time - the
  whole folder as it was: a sync, a push, a restore, or somebody who writes the folder - is refused by a process
  that saw a newer one, and by this machine after a restart too: it keeps the highest number that it saw (section
  5). Nothing of the repository is read then; the command line and `cx protection status <repository> --open`
  say both numbers. Where the older state was put back ON PURPOSE: `cx protection forget <repository>
  --list_number`, from a shell - the machine then takes that ONE list (its fingerprint is kept beside the
  number); every other older list stays refused, the state that was left too, and what is written next goes on
  above the highest number that the machine saw, so that other machines follow by themselves. Let that next write
  be a command line of this machine: a program that is handed its keys (a site's server) keeps no number of its own
  and writes on from the list that was taken, and its list is an older one for the machine again (the same
  command takes it). Or, when what the
  folder holds now IS the repository: `cx protection protect <repository> --take_clear` makes the list anew from
  it. Where the repository is kept in git, every move of its folder to an older state is such a case - a checkout
  of an older commit or of a branch that is behind, a reset, a revert, a pull after a forced push, a restore
  from a backup: the machine that saw the newer list reads the repository as locked until one of the two
  commands. A machine that never saw the newer state cannot know, and a program that hands the keys with its calls
  keeps such a number itself, if it wants one;
- an artifact that a holder DELETES (`cx <category> delete`) leaves the list with its folder: the lines of its files
  and of its meta go, inside the writer's turn, and what somebody kept of it and puts back after the delete is
  read by nobody (`status --open` counts it: `not_listed`, `meta_not_vouched`). A delete that was CUT - its
  program killed half-way - is settled by the next WRITER of the repository, by what lies in the folder then:
  until that writer comes, the files of the artifact are not there for a reader, and what was put back meanwhile
  is taken as it lies (it is what a holder had sealed; where the meta of the artifact is back, the same delete
  again ends it - a file that was put back without it is in no artifact for a command, and goes by hand). The
  delete of a whole repository (`cx repo delete`) takes its list with it. A folder that goes WITHOUT the engine - removed by hand,
  by a sync; and the folder of an `add` that failed at its last step and was undone - tells the list nothing:
  its lines stay, `status --open` counts the places (`gone`), and somebody who writes the folder and kept the
  files can put them back as they were - they are vouched for as before. That ends when an artifact takes the
  name - it is moved, copied or written there, or sealed there on your word: whatever the list still held under
  that folder, and does not lie there as the list names it, goes with it. (A kept file that was put back under
  the name BEFORE the newcomer came lies there as the list names it, and stays a file of the folder: `status
  --open` names the places that are `gone` - look at it before such a name is used again. And a file of the
  artifact's own that is out of its folder at the moment when the artifact takes the folder loses its line the
  same way: put back later, it is `not_listed`.);
- a clear file that waits in the folder is sealed by `protect` only with `--take_clear`, after a look at `status`:
  it was not written by a holder of the key.

**Several writers at once.** A sealed write changes two things: the sealed file, and the list that names it. The
engine does both for one writer at a time, and so that a reader beside a writer reads - the file of before, or the
new one:

- **One writer at a time.** A writer - a thread of a server, another server, a command line - waits for its turn (at
  most the engine's lock timeout: 30 s, `CMETA_LOCK_TIMEOUT`; a move between two sealed-only repositories waits so
  for the turn of each). One that did not get it says that it wrote nothing: the write is asked again. While a
  write runs, the file `_cmr.sealed.fpk.lock` is in the repository's folder: the engine's lock, not content - never
  sealed, not counted by `status`, taken by the next writer when a killed one left it. While `protect` seals a
  repository, or `unprotect` writes it back, it is that one writer: the others wait, or say that they wrote
  nothing. A write of the engine holds the lock of its own file too (`<file>.lock`, beside the file), also while it
  waits for its turn, and takes it away when it ends. In every protected repository such a file is the engine's
  lock, not content - never sealed, not counted by `status` - by its name AND by what it holds: nothing; or an
  empty first line and a note of at most 512 bytes after it (the note of its holder); or the one line that a lock
  holds on a drive without locks of its own (`<pid> <host> <time> <system>`, or its mark `released <pid>`). For a
  moment a lock on such a drive also uses the names `<file>.lock.take-<8 hex digits>` and
  `<file>.lock.probe-<pid>-<thread>`. A file of such a name that holds anything else is content like any other. So
  give no file of your own a name that ends in `.lock` (a `notes.lock` that holds one line like `12 apples 3` has
  the shape of a lock's line): it could stay in clear, and `status` would say that nothing waits. A name of a lock
  that cannot be opened at one moment (another program has it for itself) counts as content - the safe side: it
  waits, and `protect` refuses until it can be looked at.
- **The list first.** The list names the new bytes of a file and still names the bytes of before; then the file is
  put in place; then the list names the new bytes alone. A reader takes no lock: it gets the file of before or the
  new one, and looks up to three times before a refusal counts (three whole writes of ONE file, each between two
  looks of one read, refuse that read once: it is asked again). Nothing is put back.
- **A write that was cut.** Where the file could not be put in place, the list says so again at once - by what
  lies at the file's place: where that cannot be read at that moment either (another program has the file for
  itself), BOTH versions stay named, the file of before is read on, and a write of that very file is refused until
  what lies there can be read. A writer that is killed half-way leaves both versions of the one file that it was
  writing named too. The next writer of the repository - a write, a `protect` - settles it by what lies in the
  folder THEN: both versions are a holder's own bytes, and whoever writes the folder decides by that which of the
  two stays. `status --open` says `list_under_way` meanwhile (a meta counts twice there: its sealed whole, and its
  line). What a killed writer leaves beside the file's place (`<file>.fpk.tmp-...`) waits there like a clear file,
  until it is removed: in a sealed-only repository `protect` refuses while it is there.
- **The meta of an artifact** is vouched for with the bytes that the holder's own command wrote - not with what
  lies in the file a moment later. A file written into an artifact tells the list nothing of its meta. A meta is two
  files - its clear part, and the sealed whole beside it - and the clear part is put first: a write that was cut
  between the two leaves the new clear part beside the whole of before (beside none, for a new artifact). The
  artifact then has its line of before again (a new one: no line): the clear part that lies there is vouched for by
  nothing, `status --open` counts it (`meta_changed`; `meta_not_vouched` for a new artifact), and
  `cx protection protect` writes it again from the sealed whole (after a writer that was KILLED: once what it left
  beside the file's place is removed - above) - for a new artifact, its write is asked again. The line of a meta is
  the line of the UID that the meta names: a line that names it under another UID - the folder of an artifact went
  without the engine, and another one was moved or written to its name - counts for nothing, and goes with that
  move or write, as every other line that the list still held under that folder. A `_cmeta` that lies
  deeper inside an artifact is a file of the artifact like any other: the artifact's line is the meta of its own
  folder. A move hands on the line that the list had for the artifact where it was: an artifact of a sealed-only
  repository that had none gets none by a move. And a move looks at the lists of the two repositories BEFORE the
  folder is moved, inside the writer's turn: where the list of a sealed-only one of the two is not there, does not
  open, or cannot be read at that moment, nothing is moved, and the command says which (for a list that cannot be
  read: "again in a moment").
- **What cannot be read settles nothing - for a writer too.** A sealed list that is there and cannot be read at one
  moment (another program has the file for itself, a drive that does not answer) is not "no list": a write of a
  file, `protect` (with `--take_clear` too), `unprotect` and a move refuse then and say so, before anything is
  written; nothing is made anew, and nothing is written back, by what was read before. A reader is told that there
  is no list for its call, and the next look reads the file again. `status --open` says `list_unread`, and names
  the places of a write that stays under way (`list_under_way_at`). A write of a file, a sealing and a writing
  back look at the list once, at their start, inside their turn: a sealing and a writing back write the list at
  their end by that look, and nothing is left at their end that could refuse after the files were written. A move
  looks twice: before the folder is moved, and again when it seals the files for their new place (a refusal then
  puts the folder back where it was). What lies under the list's name and is no
  plain file - a folder, a pipe, a link that leads to a pipe or round in a circle - is no list: it is not read,
  and nobody waits at it.

What this does not reach: a program that writes the folder without the engine, and an engine of before this, take
no turn - beside them a line of the list can be lost, as before. And the lock is a lock of ONE folder on one system:
two machines that each write their own copy and sync the copies meet as files do. Inside one process the sealed
lists are read one thread at a time: while the list of one sealed-only repository is read from a slow drive, the
readers and the writers of the others in that process wait for it. On Windows, where a file cannot be opened for
an instant while a writer puts a new one in its place, a list that cannot be read is tried patiently (for an eighth
of a second) by the first reader that meets it; the readers of the quarter of a second after a failed try each try
once, without waiting. Elsewhere a read is tried once. A look that fails also drops what the process kept of that
list: from then until the file reads again, the readers of that process are told that there is no list - they
are not served by what was read before.

### The code of a sealed-only repository

```bash
cx protection vouch people                    # a holder's word for the code as it lies there now
cx protection vouch people --sealed           # the same, and its Python files are sealed: they run from memory
cx protection vouch people --clear            # the same, and its sealed Python files are written back in clear
cx protection vouch people --withdraw         # the word taken back
cx protection status people --open            # what the list says of the code against what lies there
```

A category definition (`category/<name>/`: its `_cmeta`, its `api/v<N>.py`, the helper modules beside it) is a clear
file in every protected repository, and no line of the sealed list names it: whoever writes the folder writes it.
A sealed-only repository therefore defines **no category that counts**: one that lies there is not found, with the
key or without it. Keep the categories of such a repository in a repository that is not protected - or let a
holder of the key give their word for them:

- `cx protection vouch <repository>` opens the repository key and names every file under `category/` in the
  sealed list, with the hash of its bytes (the list's part `code`; compiled copies - `__pycache__`, `*.pyc` - are
  left out). The files stay where they are, in clear, and readable by everybody: it is who may CHANGE the code that
  is settled, not who may read it. Look at the code before the command (`git diff`, `status`): it vouches for what
  lies there, and nobody looks at it afterwards. It says for which files its word is new: changed since the last
  word, new, gone.
- From then on a category of the repository counts, **for a call that holds the key**, when the list names its
  `_cmeta` with the bytes that lie there. Its code is then read through the list alone: the meta, the API file
  and every module that the code imports from its own folders are read once, compared with the list, and run from
  the bytes that were compared - never from a compiled copy, and none is written. A file with other bytes is not
  run (the error names it: `... is not code that the sealed list of its repository vouches for ... it was
  changed`); a file that the list does not name is no code (an API version, a helper module, a dated entry of
  section 8 that somebody put there are passed over as if they were not there, and a category put there is not
  found); a file that the list names and that is gone is not passed over for other code (a dated entry taken
  away does not give way to an older one - the call ends with an error). A category whose `_cmeta` was changed
  is not found until the word is given again.
- **A call that holds no key** finds none of the repository's categories, as it finds none of its artifacts - the
  common commands of such a category too.
- The holder who changes the code - or makes a category or a dated entry with the engine's commands, which say so
  (`waits_for_vouch`) - gives their word again with the same command; until then the changed file is not run. That
  holds for a holder's own `cx category update` too: it changes the `_cmeta` (the engine writes the whole of it
  sealed beside its clear part; the list then names both, and the category counts with the whole).
- A process that lives on - a server - goes by the word of the moment: every call weighs the API file, and the
  modules that it imported are looked at again as they are for all code (at most once a second); code that a holder
  gave a new word for is loaded anew.
- `protect` keeps the word. A writing back (`unprotect`) ends it: the repository is a plain one meanwhile, and after
  the next `protect` a holder gives their word again; so does one after a list that is made anew because there was
  none that opened (`--take_clear`). `--withdraw` takes the code out of the list: the repository defines no category
  again.

**The code sealed.** With `--sealed` the word is given for sealed files: every Python file of the category definitions
becomes `<file>.py.fpk`, bound to its place like every sealed file; its clear file and its compiled copies go (once the
list is written). A call that holds the key runs it as before, from the bytes that it opens in memory: no clear copy
and no compiled copy is written to a disk, by a run, an error, `--help` or a reload. Everything above holds for the
sealed file as it does for a clear one (changed, put back from before, moved to another place: not run).

- An error names the file by its plain name and the line. The text of the line is shown while the call that holds the
  key goes on; a command line that ends with a traceback shows the names and the numbers alone.
- A new version: write it in clear beside the sealed file (or `--clear` writes all of it back), and give the word
  with `--sealed`: it takes the place of the sealed one. Until then the sealed one runs; `vouch` without `--sealed`
  says that both lie there and does nothing. `cx category code_add` makes a sealed entry of a sealed one.
- The other files of a category - its `_cmeta`, a `_desc.yaml`, a template - stay readable, and so do the names of
  the files. A call without the key finds nothing of the category, as of every artifact of a locked repository.
  Code that opens its own Python file by its path (`__file__`) finds no file there: it reads it through
  `cmeta.protected` (`open`, `read_text`), as every sealed file.
- What it does not reach: a repository that is kept in git keeps in its history what was committed in clear before; a
  clear file that was removed may be recovered from the disk it lay on; and in the process that ran it the code stays
  in memory (its modules, and the lines that Python keeps of them) after the call that held the key ended - as the
  opened files of a repository do (section 9): other code of that process can reach it, a call without the key cannot.

What this does not reach. The list vouches for the files under `category/` and for what Python imports from a
category's own folders; what the code itself opens there (a template, a data file) it reads as any file - let it
keep such files in an artifact, or check them. The code of an ARTIFACT (the `api_v<N>.py` of a task) is no category
definition: `protect` seals it with the artifact, and a sealed file is not run; a program that loads such a file by
its path does not ask the list. The engine's own code, and the categories of other repositories
that this code calls, are not this list's matter. And a machine that remembers nothing of the folder takes the
folder as its clear files describe it (section 9): where the block `protected:` was taken out, the code of its
category definitions runs there as the code of any plain repository does.

## 5. What a machine keeps by itself

Somebody who can write the repository's folder - a push to its git repository, a sync - and holds no key cannot
read anything. Four small things, written by the engine itself into the config artifact `protection-pins` of the
home's own repository (never into the protected repository), keep them from changing what the repository IS:

| What | Written when | What it is for |
|---|---|---|
| a **pin**: the fingerprint of the repository key, under the repository's UID | this machine first opens the repository; `rekey` on this machine replaces it, on its holder's word (and keeps the pin of the key that it is making in a line of its own, `new-key-<UID>`, until its work has ended) | a key file replaced by one of another key is refused and said; the repository stays locked (after a `rekey` on another machine too: section 6) |
| a **note** of an unprotect, under the repository's folder | `unprotect` | the first `protect` of that folder on this machine after it, the same day, asks nothing (section 3); it serves once, however that `protect` ends - but for a `protect` that could not read the sealed list at that moment: it decides nothing and puts the note back (where the machine cannot keep it, the command says so). The folder is left as it was - but for the block of `_cmr.yaml` where the command had put it back otherwise than by its note - on the holder's own word (`--take_clear`), or beside a sealed list that vouches for the folder: that stays, and the error says so |
| the **memory** of a sealed-only repository: its key, and its folder with the repository's UID | this machine seals it sealed-only or writes it back, on what a key vouched for or on your own word (`--sealed_only`) | for that key and in that folder `protect` ends sealed-only or does nothing - whatever `_cmr.yaml` says by then |
| the **number** of the sealed list, under the repository's UID (`sealed-list-number-<UID>`) | at the end of a command that wrote the list, or that saw a higher number of it than the machine kept (a command that saw nothing new writes nothing) | an older state of a sealed-only repository put back whole reads as locked here, also after a restart (section 4); a list that a holder makes anew on this machine goes on from the number. After `cx protection forget <repository> --list_number` the line holds the number, raised by one, a colon, and the fingerprint of the one list that was taken (the SHA-256 of its file: it opens nothing). Lost: the machine takes the number of the list that it sees next. Two commands that end at the same moment leave the higher of their two numbers: each reads the line again and writes it under a lock of its own (a lock file beside the data file of the artifact, there only while one of them writes); a command that cannot take that lock within the engine's waiting time for a lock writes nothing, and the next command that opens the repository keeps the number. A memory that cannot be read at that moment is not written over: a later command keeps the number. A line that is no number is not guessed: no list of that repository counts until the same command empties it (the machine then takes the number of the list that it sees next) |

You never write these in ordinary use, and no set-up is needed. A command asks only when the folder changed in a way
that no key vouches for. It then does nothing, says what it found, and names what to do:

| What `protect` finds on a machine that remembers the repository | What it does | What you do after a look at `status` |
|---|---|---|
| the word `sealed_only`, or the whole block, taken out of `_cmr.yaml` | puts it back, stays sealed-only | nothing |
| the sealed list gone, not opening, or saying "written back" with no note of this machine that counts | nothing | `protect --take_clear` |
| the key file gone | nothing | put it back; or a new key: `protect --for=<key> --take_clear` |
| a key file of another key, or another UID in `_cmr.yaml` (for another UID, before any key is opened) | nothing | put it back; or `protect --take_clear` when what is there belongs there (for another UID: only where the home has taken it as the folder's name - below) |
| the folder was given to **another** repository, one that is not to be sealed-only | nothing, and it prints the one command that empties what this machine remembers of the folder | run that command, then `protect` |

A fifth thing is kept in the home's own list of repositories (`repos.json` - the home's file, not the folder's),
in the line of the repository's folder: the word `protected` - the UID of the protected repository that this
machine OPENED in that folder, whether it is sealed-only, and when. The engine writes it by itself: when a key of
this machine opens the repository there (a command line whose key opens by itself, `protect`, `unprotect`,
`readers`, `status --open`), and when a holder's `protect` writes the block - not on a word of the folder's clear
files alone, and not for a program that hands a key with its call. (A key file that opens for this machine can be
made by whoever writes the folder and knows the machine's PUBLIC half: with a block beside it, a plain repository
is remembered as a protected one - under a key that its maker knows - and stays locked when they take the two
away again, until `cx protection forget`. They gain nothing by it that writing the folder does not give them.)
It holds no key; an engine that does not know the word leaves it in the line - also where that engine writes the
repository back in clear: the folder then stays locked for this engine, until `cx protection forget`. From then
on the folder IS that repository on this machine, whatever its clear files say later:

- Where the folder no longer says so - its key file is gone, the block is out of its `_cmr.yaml`, the line
  `artifact:` names another UID, the file is not there or cannot be read; sealed-only: also the word `sealed_only`
  gone, or the sealed list - the repository **stays locked**: nothing of it is read, by a holder either, and a
  write into it is refused (nothing lands in clear). It is locked under the UIDs that the HOME knows the folder
  by: a line `artifact:` that names the UID of another repository of the home hides nothing of that
  repository. A command line that would open its key says so, with what is gone; `cx protection status
  <repository>` says `STAYS LOCKED` and how it is put right; an index run that names the repository does not
  index it again, leaves its records as they are, and says so. (`cx --reindex` reads the folder: the records
  that the index holds of it stand, and a folder that is NEW there comes into the index by its clear part -
  hidden like the rest. Where the folder's `_cmr.yaml` itself cannot be read, or names a subfolder for the
  content, no run reads anything of the folder but the definitions of its own categories: section 2.) A line
  `subdir:` in its `_cmr.yaml`, or the
  word `subdir` in its line of the home's list (`cx repo plug --subdir` of a new repository writes both), locks
  it too: a protected repository keeps its content in its own folder, and `cx protection protect` refuses a
  repository that names a subfolder for it in either place - the metas of its artifacts would stay in clear
  there. (`cx repo unplug` and `cx repo plug` of the folder make a line without the word. Content that still
  lies in the subfolder is moved into the repository's own folder first: plugged without the word, what lies in
  the subfolder is found by no lookup, and `cx protection protect` seals nothing of it. A word `subdir` that is
  no text - a number, a yes, a no, a list - is read as the name that it is written as, by the index and by the
  lock alike, and said: `subdir: true` locks a protected repository as `subdir: x` does. The two read the word at
  one time as well: every index run looks at the folders again before it decides, and asks about the very text
  that it reads - a line `subdir:` that a `cx repo pull` brings locks the repository with that pull, and no
  record leaves the index.)
- For a call that cannot open the repository, the records that the index holds of its folders stand (section 2).
- `cx repo duplicates` offers nothing that writes into a folder that stays locked, or takes something out of it.

The word is taken away by `unprotect` (a holder's, with the key), by `cx repo reindex <folder> --take_identity`
when the folder is given to another repository, and by `cx protection forget <repository>` - from a shell alone -
for a folder that was made a plain repository on purpose (written back in clear on another machine, for one):
the folder is then what its files say. `status` says `kept as protected` while it is kept. The word is this
machine's: it travels with nothing, and a home whose list does not hold it - a new home, a folder plugged again -
remembers nothing until a key of the machine opens the repository there again.

One more thing is the home's own, for **every** repository, protected or not yet, remembered or not: the name that
the cMeta home **registered** each folder with (its list of repositories, `repos.json` - the home's file, not the
folder's). A folder is the repository it was registered as. Where the line `artifact:` of its `_cmr.yaml` names
another UID - a made-up one, or the UID of another repository that somebody copied into the folder whole, with its
key file -, `protect`, `unprotect`, `readers` and `status --open` do nothing in the folder, with or without
`--take_clear`, and what the folder holds opens for nobody; `status` says `not as registered`. The commands ask one
look at the file, before any key is opened: a file that cannot be read at that moment refuses too ("again in a
moment"), and what a command keeps of a key is kept under the UID that it asked about. What seals a repository and
what writes it back look at the file once more themselves, and stop when the line - or the word `sealed_only` - is
no longer what the command asked about ("changed while this command ran": nothing more is written). That is one more
look, not a watch: a change after it is not seen by that command, `readers` has no such second look, and a `protect`
that is stopped there has written what came before - a first key file, the block, its pin. The same holds for a
folder that the home's list names twice under two names: it was plugged a second time under another way to write
its path - or the folder of ANOTHER line was replaced by a link to this one, which needs no key and no command of
yours (whoever may replace that folder locks this repository with it, until that line is unplugged). The refusal
names the lines; unplug the one that is not the repository's (`cx repo unplug <the path as that line writes it>`).
Otherwise: look at what the folder holds, then put the line back. When
you gave the folder to another repository yourself, let the home take its new name first, from a shell:
`cx repo reindex <folder> --take_identity` (a repository of that name that is plugged in another folder is unplugged
first; a call that was given a scope or handed keys - a server's - is refused).

In the cases of the table `unprotect` writes nothing back either, and names `protect` - nor does it write a sealed-only
repository back whose sealed list is gone, whatever else its folder holds. `cx protection status <repository>` says
what this machine remembers (`remembered sealed only`, `written back here`, `note used up`) and names the lines. A line of that
memory that a hand damaged is named by the commands, with the command that empties it.

## 6. Who may open it

```bash
cx protection readers people                                 # who may open it, as its description says; no key needed
cx protection readers people --add=example-team-key          # one more reader
cx protection readers people --remove=my-key                 # one reader less
```

- To add or take off a reader seals the one small key file again; no file of the repository is touched.
- The key file seals its readers: with the repository key it seals who it is sealed for (name, kind, public
  half), written by the holder who sealed it. `readers --add` and `--remove` take the readers that stay from
  there - never from the description at the head of the file, which is in clear so that anybody can ask who reads
  a repository, and which anybody who writes the folder can change. A name that the description gives and that
  the file was not sealed for opens nothing and is not taken on; a reader that it leaves out is sealed for again
  at the next change. `status --open` and `protect` say when the two differ (`readers changed`); any change of
  the readers writes the description anew from what is sealed - `readers <repository> --add=<key>` with a key of
  this home that the key file is sealed for is such a change, and changes no reader (the warning says which keys
  those are). A key that the file is not sealed for is added as a reader: your own key, in a repository that is
  sealed for a team alone.
- A reader that stays needs no key artifact on the machine that changes the readers: its public half is in the
  key file. A key that is added is found by its name among the key artifacts (`protection.key`) of every plugged
  repository, as `--for` finds it: a first `protect --for` and `readers --add` say the public fingerprint of each
  key that they seal for and the folder of its key artifact - compare them with what the reader gave you.
- A reader is not replaced by `--add`. A key is a reader by its UID - a name changes, and an alias is read without
  its capitals: a key artifact that is found under a reader's UID with another public half is refused, however
  its alias is written (both fingerprints and the folder are said), and so is a name without its UID that is a
  reader and is found as another key. Taken off and added in one command - `--remove=<the reader's name as the
  key file holds it> --add=<the name of the key that this home finds>`, the two words that the refusal names -,
  a reader is replaced; a key of a reader's alias with another UID is added beside it when it is named whole
  (`alias,UID`).
- The key file names its repository: with the repository key it seals the UID of the repository whose key it is.
  The key file of another repository - copied into a folder with its sealed files by somebody who holds no key -
  opens nothing there, on any machine: `protect`, `unprotect`, `readers` and `status --open` say "the key file of
  ANOTHER repository", and a call that opens keys by itself leaves the folder locked and says why.
- A team is one key, kept once per holder ([protection.md](protection.md), section 3): whoever holds it opens
  what is sealed for the team with their own key.
- A machine that must open by itself (`--unattended`: a server, a job at night) does not go through a team: its
  own key, kept without a passphrase, must be a reader itself.
- A reader that was taken off may have kept the repository key: only a new repository key shuts them out for good -
  the next part of this section.

### When a reader leaves: a new repository key

```bash
cx protection readers people --remove=colleague-key          # they are no reader any more
cx protection rekey people                                   # a NEW repository key, for the readers of today
cx protection rekey people --remove=colleague-key            # or both in one
```

Both steps are needed. `readers --remove` seals the small key file again without the reader; the repository key stays
the same, and whoever kept it still opens every file that lies in the folder. `rekey` opens every sealed file with the
key in force and seals it again under a new one: the key of before then opens nothing that lies there. The clear bytes
of every file stay what they were, at the same place and under the same name (the dates of dated records too); what is
in clear stays as it is. A sealed-only repository keeps its list - the same artifacts and places, its number one more.

- **For whom.** The readers of today; `--remove` and `--add` change them with the new key, `--for=<key>` (one more with
  each `--for+=<key>`) names every one of them. Whoever runs the command holds the new key and stays a reader:
  readers without a key that opens the repository here are refused.
- **Every repository that a key reads**, in one command:

  ```bash
  cx protection rekey_all colleague-key                       # a person leaves: each repository is named and asked about
  cx protection.key team team-key-2 --holders=my-key --team="The team as it is now" --out=team-key-2.key
  cx protection rekey_all example-team-key --instead=team-key-2       # a team lost a member
  ```

  A member of a team may have kept the team's key itself, so taking their copy away (`cx protection.key take`) is not
  enough where that matters: the team gets a new key, and each repository that the key of before reads gets a new
  repository key, sealed for the new one in its place. The command asks about one repository after the other (`--yes`
  asks nothing); one that refuses is said and the next is asked about; the same command again names what is left. It
  knows the repositories of this cMeta home alone.

**How it runs.** At every moment - also after the command was killed between any two files - every file opens for a
reader who takes the key from the key file that lies in place:

| Step | What lies in the repository's folder | The key in force |
|---|---|---|
| 1. the new key is made | a folder `.cmr-rekey` appears, with the new key file in it and a copy of the one of before. From here on nobody else writes into the repository: every other command is refused, and says why | the key of before |
| 2. every file is sealed again | the new sealed files, each at its place INSIDE that folder; nothing in place is touched. All of it is looked at again, and read back from the drive. Then the sealed list (a sealed-only repository) and the plan: which file was sealed again as what | the key of before |
| 3. the new key comes into force | the new key file takes the place of the one of before - ONE replace | the new key, from here on |
| 4. every file goes into its place | one replace each, the list first. A file that is not in its place yet is read where it waits | the new key |
| 5. the end | every sealed file is looked at in its place. Only when each of them opens with the new key, the copy of the key file of before and the folder go | the new key |

No clear byte is written to the drive, and no sealed file of before goes before the new one was read back and opened.
The drive needs room for the sealed files a second time until step 4; the command asks for that first.

- **A run that was cut.** `cx protection status people` says which of the two keys is in force and how many files wait.
  `cx protection rekey people` goes on: before step 3 on the machine that began it (it noted the key that it made, and
  puts no other one in force), after step 3 on any machine of a reader. `cx protection rekey people --undo` takes all
  of it back before step 3 - the folder is byte for byte what it was -; after step 3 there is no way back. A command
  that fails before step 3 (a full drive, a file that does not open) takes back what it began by itself.
- **A file that another program has open** (Windows) is waited for for a moment, then named. The rest goes on, the
  file is read where it waits, and the same command again puts it in place.
- **What another program does meanwhile.** Let no sync, `git pull` or restore write the folder while it runs. Where one
  does, a file that came or changed before step 3 is sealed again as it is then; after step 3 a file
  sealed with the key of before is sealed again (a repository that is not sealed-only), one that was taken away is put
  back; and what the command cannot settle is named and left, with the copy of the key file that it may need. Do not
  commit in the middle: finish first.
- **Never remove the folder `.cmr-rekey` by hand** (`git clean` does) while `status` says that the new key is in force:
  what waits there are the only files that open with it. Before step 3, `--undo` takes it away.
- **A repository that is not what it should be gets no new key**, and nothing is changed: a sealed file that does not
  open, a sealed-only repository whose list does not name what lies there, one whose word `sealed_only` was taken out
  of `_cmr.yaml`, a write that was cut and is not settled. `status --open` counts each kind.

**What a new key does not reach.**

- **Copies.** A backup, a clone, a synced folder and a disk snapshot of before hold the files sealed under the key of
  before, with the key file that sealed it for the readers of then - and so may the free space of the drive, where the
  replaced files were. Whoever kept that key reads them there.
- **The history of a git repository.** Its commits hold those files and those key files for good. A new key protects
  what is written from now on; a repository whose history must not be read any more is given a new history (one commit
  of what is there now, pushed over the old one, or a new repository), and every clone is made anew - no hosting
  service forgets at once what was pushed.
- **What a reader has read.** They keep it. A secret in the repository - a password, a token - is changed where it is
  used; sealing it again does not make it new.
- **A program that was unlocked.** A server that holds the key of before in its memory reads less and less from step 3
  on, and nothing at the end. It writes nothing either: a writer compares its key with the one that the key file says
  is in force (a fingerprint, in clear) before it writes and is refused - lock and unlock the repository there.

**Another machine of a reader** that opened the repository before kept the pin of the key of before (section 5). When the
new files reach it, the repository stays locked there and the command line says so. The folder alone does not tell a new
key of its holder from the key of somebody else who writes there; the holder does:

1. The machine that took the new key says the line for the others: at the end of `rekey`, and whenever it is asked - `cx
   protection status people --open`.
2. Its holder gives that line to the owner of the other machine - by a way that is not the repository itself -, who runs it
   there:

   ```bash
   cx protection take_key people --pin=<the whole fingerprint of the new key, 64 characters>
   ```

   Where the key in the folder has that fingerprint, the machine keeps it from now on - a machine that sealed a sealed-only
   repository itself too -, and the repository opens there again. Where it has another one, nothing is changed: not
   every file arrived yet, or somebody else put a key file there - ask.

The whole fingerprint is asked because a few letters are not enough: a key whose fingerprint begins with the same twelve
letters can be made.

## 7. What `status` says

`cx protection status <repository>` counts, without a key: sealed files, files that wait in clear, a clear file
beside a sealed one, sealed Python files. With `--open` (your passphrase is asked) or `--unattended` (a key of this
machine that needs none) it also says the sealed files that do not open and, for a sealed-only repository, what its
sealed list does not name or names with other bytes, and `list_under_way` when a write is under way at that moment
or was cut (section 4); and whom the key file was sealed for (`sealed_for`), with
`readers changed` when the description at the head of the key file names other readers than that (section 6). For
the code of a sealed-only repository (section 4 - sealed or not: `code_sealed` counts the sealed Python files that are
never run) it says how many files the list vouches for (`code_vouched`) and
which of them were changed (`code_changed`), are not named (`code_not_named`) or are gone (`code_gone`) - or, where
category definitions lie there and the list names none, how many wait for a holder's word (`code_not_vouched`). It
says which repository key is in force - the first, or its number and since when, as the key file says it in clear;
with the key also the first letters of its pin - and, while a new key is being taken or after a `rekey` that was cut,
which key is in force and how many files wait (`rekey`, `rekey waiting`: section 6). It
counts; it never prints a file's content or a key.

## 8. Dated records

Any artifact, protected or not, may keep dated records in `ck/<YYYYMMDD>[-tag|.source]/<file>.yaml`. The folder
names stay readable (the dates are not secret); the files are sealed with the rest. How they are read, written and
corrected, and what happens when two people write about one thing: [dated-records.md](dated-records.md).

```python
from cmeta import protected as pr
pr.entries(artifact_path)                  # its dated entries, oldest first
pr.records(artifact_path, '20270301')      # each record as it was known on that date
```

A request may carry the date of the run (`as_at`): the word of the outermost call of a process's main thread sets
it - a command line, a server's call for a page -, it holds for that call and every call it makes in that thread,
and `pr.today()` answers it. A word that is not a date is an error, said before the command runs (an empty word, or
none, asks for no date). The command of that call still receives the word as its caller wrote it - the same value,
at the same place among its words - where it can take it (it names `as_at`, or takes any word, or one dictionary),
and what is kept of the call for a replay (`--repro`, the `origin` of the context) holds it too - the word as it
was written: a replay holds the same word. A command that it calls receives the date (as `YYYYMMDD`) only where it names
`as_at` and its caller named none - and not in the categories that manage the home itself (`config`, `repo`,
`cache`, `category`, `protection`, `protection.key`, `tmp`, `log`, `index`: they run now). In another thread the
word stays an ordinary word of its request, and no date is set. This part is experimental: its words may still
change before the release.

### The code of a category in time

The date of a run also says which code of a category runs. Two ways, which a category may use together:

- **Versions by date** - `api_versions: [{version: 1}, {version: 2, from: '20270301'}]` in the category's
  `_cmeta`: a run with a date takes the newest version whose `from` is not later than it (`api/v<N>.py`); `--api=<N>`
  wins.
- **Dated entries** - `api_dated: yes` in the category's `_cmeta`: the category keeps its code beside its dated
  records, in `ck/<YYYYMMDD>[-<tag>]/api/v<N>.py`, with the helper modules of that code in the same folder:

  ```
  category/demo.price/
    _cmeta.yaml               api_dated: yes
    api/v1.py                 the code that the category began with
    ck/20270301/api/v1.py     the code that counts from 2027-03-01 ...
    ck/20270301/api/rates.py  ... with its own helper module
    ck/20270915/api/v1.py     from 2027-09-15
    ck/20270915-fix/api/v1.py a correction made for the same day: it runs from that day on
  ```

  The version is chosen as before (`--api`, `api_versions`, `last_api_version`); the date of the run - today
  without one - then says which file of that version runs: the newest entry not later than it (of two entries of
  one day, the one whose name sorts last: `-10` sorts before `-9`). Before the first entry the code of the folder `api` is in force, as
  for every category; where there is none, nothing was in force then, and the call ends with an error that names
  the first entry - later code is never run in its place (`--base` runs the common commands alone). An entry of a
  day to come is not run until that day; `--as_at=<that day>` runs it before, which is how new code is tried. In
  another thread, where no date of the run is set, the code of today runs. A run without a date asks for today at
  each call: one that goes on past midnight runs the code of the new day from then on - give it a date where that
  matters. A command that is called with an `as_at` of its own gets that as its word; which code runs is said by the
  date of the run alone.

  What the code is told: its `self.path` is the category's own folder, as always; `self.code_entry` is the name of
  its entry and `self.code_path` the entry's folder (both `None` for code of the folder `api`). In one process the
  code of several dates is loaded side by side: each entry is a package of its own
  (`<category>_<UID>.api_at_<entry>_<hash>`), and its `from . import <helper>` reads the entry's own folder. What
  OTHER code imports from the category by the name of its package (`<category>_<UID>.api.<module>`) is the folder
  `api`, whatever the date; and what the code of an entry imports from outside its own folder (`from .. import
  <module>`: a file of the category's folder) is one for all dates. What a run keeps for a replay (`--repro`) names the entry that ran (`api_code`), beside
  the version and the date.

  `cx category code <category> [--as_at=<day>]` says what is in force on a day and lists the entries;
  `cx category code_add <category> [--day=<YYYYMMDD>] [--tag=<word>]` makes a new entry as a copy of the code in
  force on that day - to change - and writes `api_dated: yes` into the category where it is not said. An entry
  that is there is never written over by it: a correction is a new entry, whose tag must sort after the entries of
  its day (one that would never run is refused). Nothing stops a hand from changing the
  file of an earlier entry; a repository that must rule that out keeps its history elsewhere too (git), or is a
  sealed-only repository whose list vouches for its code (section 4).

  A category that does not say `api_dated: yes` runs its folder `api` whatever lies under `ck`. The common
  commands of every category are the engine's own code: the release of cMeta that runs says which they are, and
  no date changes that.

## 9. What it does not do

- The names of artifacts, files and folders, the UIDs and the tags are not sealed.
- On the machine that opens a repository, its content is readable by whoever controls that machine at that moment.
- What says that a repository is protected, and sealed-only, is a block of `_cmr.yaml` - a clear file - and the
  key file beside it, and whoever writes the folder can take either away (as: the block out of the file, the
  key file removed). On a machine that OPENED the repository the folder then stays locked (section 5): nothing
  of it is read, nothing is written into it, and the commands say so. On a machine that remembers nothing of
  the folder - it never opened the repository, or was told to forget the folder - a folder is a protected
  repository of the home only while it holds BOTH: without one of them, for every command but `protect`,
  `unprotect` and `status` the folder is a plain repository there, and the commands that read and
  write there do not say so. For a **reader** its sealed files open for nobody, a clear file put there is read,
  and what a locked repository hides from a call without the key - its artifacts, the clear part of each meta -
  is hidden no more. For a **writer** - a holder too, on a machine whose key opens by itself too - what a
  command writes into the folder from then on is written in CLEAR (an `update`, an `add`, with the repository
  in front of the name or without it), a call without the key reads it, and a holder's index runs hold no key
  (section 2). What was sealed before stays sealed. A reader for whom that matters - a server - keeps the fact
  on its own side, as it keeps the key's pin. The holder's `protect`, `unprotect` and `status` on a machine that
  remembers the repository are not fooled (section 5); `cx protection status <repository> --open` answers
  `protected`, with its counts, only where the block is there and the key opens (the plain `status` reads the
  block alone: it still says `protected` where the key file is gone), and once the folder is put right
  `protect` deals with what was written in clear meanwhile as with every clear file that waits (sections 3 and
  4): a sealed-only repository counts it and asks; one that is not seals it - and a meta that an `update` wrote
  in clear meanwhile is then the artifact's WHOLE meta: that `update` read the clear part alone, and what the
  sealed whole held beside it is no longer there after this `protect` (`status --open` counts such a meta,
  `meta waiting`: look before `protect`). So: after whatever changes the folder by another way than cMeta's
  commands (a `git pull`, a sync), ask `cx protection status <repository> --open` before anybody writes there.
- A machine that never opened the repository remembers nothing of it: there the folder alone says what the
  repository is. A machine that opened it, and never sealed it sealed-only nor wrote it back, keeps that the
  folder is that repository (the word of the home's list, section 5) and nothing of what `protect` asks about.
  A machine whose `protection-pins` was removed has lost the pins of the keys, its notes and what `protect`
  asks about (a file that is there and damaged stops `protect` and `unprotect` instead); the word of its list
  stays. A folder that its owner moved, or plugged again at another path, is another folder for all of it; the
  key of its repository is remembered still.
- Between your `unprotect` and your `protect`, whatever is in the folder is taken as the repository.
- A sealing, or a writing back, that stops half-way - a file that goes away, or cannot be read or written - says
  so: how many files it sealed (or wrote back) before - a file counts once its sealed (or clear) file is in
  place - and what is known then; `status --open` counts the rest. A clear file is removed only after its sealed
  file is written, and a sealed file only after its clear file is written. In a repository that is not
  sealed-only the same command again goes on; after a first `protect --for` that stopped, that is `protect` with
  no `--for`. Where a writing back left a clear file beside its sealed file - the sealed file could not be
  removed -, the next one finds that the clear file is that file byte for byte, and has only the removal left;
  any other file in that place stops it before a file is written.
- In a sealed-only repository that has its sealed list, what a sealing sealed until it stopped is named in the list
  where it stops, and is read like every other sealed file. The list of a first sealing is made at its end: after
  one that stopped there is no list, nothing of the repository is read, and `protect` again says what it needs
  (`--take_clear`). A writing back that stops there leaves what it wrote back waiting in clear, while the list
  still names it as sealed: `protect` then refuses and names that cause among those that such files can have,
  and `protect --take_clear` takes them. `unprotect` refuses in the same way, with one exception: where all
  that the stop left in clear is one plain file beside its own sealed file (the first sealed file could not be
  removed), the next `unprotect` has only that removal left, there too, and goes on. (A writing back takes the
  files of a folder, then its folders, each in the order of their names, at every depth - the same order on every
  system.)
- Where the sealed list itself cannot be put in place - at the end of a sealing, or at such a stop: another
  program has it open at that moment, for one (on Windows the engine tries again for a moment first) - the
  sentence says so: what that run sealed is not vouched for by the list - a file that it sealed new is named by
  no list, a file that it sealed again is named there with the bytes of before -, is read by nobody, and
  `protect` does not take it. The list's own temporary file is removed - unless, on Windows, another program has
  that very file open at that moment: it stays then (`_cmr.sealed.fpk.tmp-<8 hex digits>`), is counted as a clear
  file that waits, and is removed by hand. The list of a sealed-only
  repository is made anew from what the folder holds on your word alone: with the list file taken out of the
  folder, `protect` refuses, says so and asks for `--take_clear` -
  and then takes every sealed file of the folder that opens with the key, as it is. Look first, while the list
  is still in the folder (`status --open`: without the list none of these kinds is counted). The run's own work
  is counted so: `not_listed` - a file that it sealed new; `other_bytes` - a file that it sealed again (a program
  wrote a new version of a file that has a sealed file; the whole meta of a known artifact written anew is one
  too); `meta_not_vouched` - an artifact that it sealed new; `meta_changed` - a known artifact whose meta it
  sealed again with other clear keys. `not_listed` and `other_bytes` together count exactly as many files as the
  sentence said were sealed (the sealed files that the run put in place; a clear part that it wrote again is not
  one). More than that: a sealed file is in the folder that the run did not put there - an older one put back,
  for one. Fewer: a sealed file of the run was taken away, or the one of before put back in its place. The
  counts are numbers, not names: they do not tell a sealed file of the run that was taken away while another was
  put back - in another place, or in its own. And they are about sealed files alone: what waits in clear by then
  (`waiting`, `meta_waiting`) is sealed by that `--take_clear` too, and the clear part of every meta is vouched
  for as it is then (a `meta_not_vouched` or a `meta_changed` that is not the run's own work) - look at them as
  before every `--take_clear`.
- A folder is the repository that the home registered it as (section 5). That does not reach: the home's own
  repository `local` and a line of the list written by hand, which have no registered name; whoever writes the
  home's folder, who writes the list (a repository that holds the home inside its own folder is one); a folder that
  you unplug and plug again, or give its new name (`--take_identity`), after a copy came - the home then registers
  what the file says, so look first; a server that hands a visitor's `repo` commands on with no write scope (such a
  call may unplug and plug). (A copy of another repository's key file and sealed files put into a folder that
  keeps its **own** line `artifact:` opens nothing: the key file names its repository - section 6.)
- One UID in two folders. A UID is in clear, so somebody who writes ANOTHER repository of the home, and holds no
  key, can put a folder there that carries the UID of an artifact of a protected repository. The index keeps one
  folder per UID - the one of the repository that comes first in the home's list - and leaves the other out.
  (What follows is said of an artifact that lies in its folder. Where somebody removed the folder there is no
  pair: the folder elsewhere is the artifact under the UID then. Where a hand changed the line `artifact:` of
  its clear part in place, the record stands on a machine that remembers the repository (section 2), and the
  pair comes about as for a line that nobody changed; what is left of that is said there - the keys that a
  program hands, a category without an index, a machine that remembers nothing.)
  - Where the index keeps the protected repository's own artifact, nothing changes: the planted folder is the one
    left out and answers for nothing, as a folder left out never did; the setting `duplicate_uids` says the rest.
    (A holder who deletes the artifact deletes it, as always; the index then takes the folder left out under the
    UID, as it does for every UID, and a reference by that UID in other artifacts means that folder from then on:
    look at `cx repo duplicates` first.)
  - Where the index keeps the planted folder, the pair COUNTS, whatever the setting says, when this home knows the
    protected repository by more than the word of its folder: the call holds its key, or this machine kept a pin
    of its key when it opened it (what the machine remembers is read for the lookup itself, whatever
    repositories the call may see; where it is there and cannot be read, the pair counts). A lookup that names
    the pair - the UID, the alias of either folder - is refused and names both folders (not a folder that the
    scope of the call hides - its repository, or its own label under a clearance -, nor the alias of such a
    folder, which names no pair for that call); a lookup of many - a
    pattern, a tag, the whole category - goes on without the two and says so (a `cMeta warning:` line, once per
    process, and `pairs_not_answered` of the answer) where the pattern of its name, if it has one, meets a copy
    that the call may see (a tag is not weighed for it): a pattern that only the name of a hidden folder meets
    is told nothing. (What a caller who knows the UID is still told by a category's commands: its `reindex` of a
    folder with that UID is refused where the index keeps the UID at a folder that the call may not see, and says
    that much - not the folder. `cx repo duplicates` and the index run of a repository are commands of who keeps
    the home: they name both folders of a pair to a call without the key too.) Nothing is read from the planted
    folder in the artifact's place, and nothing that a
    holder writes for the artifact lands there. A caller that names the repository of the planted folder
    (`<repository>:<alias>,<UID>`) means that folder, and is answered as the setting says; where it deletes that
    folder, or gives it another UID (a `move` to `<alias>,<new UID>`), the first folder left out that still
    carries the UID takes the record: the protected repository's own artifact, which answers again - or, where
    one more folder with that UID lies in a repository plugged before the protected one, that folder, and the
    pair counts on.
    A command typed with `.` inside the folder left out - the protected repository's own - names that artifact,
    and is answered as every lookup that names it.
  - The price: until the pair is settled, the protected artifact answers to nobody by its UID or its alias, and
    the alias of the planted folder answers to nobody by itself either.
    Somebody who writes a repository that is plugged BEFORE the protected one can bring that about, for each
    artifact whose UID they know; they cannot read or replace the artifact by it. The same the other way round:
    no key is needed to write a FOLDER, so somebody who writes the protected repository's own folder and puts a
    clear folder there with the UID of an artifact of a repository plugged before it makes a pair count, and
    that artifact - protected or not - answers to no lookup by its name until the pair is settled.
    `cx repo duplicates` lists the
    pair and says what is known of the repository of each folder; `cx repo duplicates --fix` offers every answer
    but one - to take away, or to give another UID to, a copy that the sealed list of its repository, opened by
    this call, names with its meta as it is - and Enter skips where one of the two lies in a protected
    repository; `cx repo unplug <repository>` takes a whole repository out of the home.
  - What makes NO pair count: a folder that only calls itself protected - a file named as a key file and a block
    in `_cmr.yaml`, which whoever writes a folder writes, whatever its line `artifact:` names (a pin is asked
    under a UID and nothing else; `cx repo duplicates` says "only its folder says so");
    and, for a call without the key, a machine that never opened the protected repository (the planted folder
    answers such a call as the setting says, as it always did - the call sees nothing of the protected
    repository). A repository that somebody else seals FOR one of your keys, and that your home plugs, is a
    protected repository that your calls open: a folder left out in it makes a pair count like one in a
    repository of your own, also with an artifact of a repository that is not protected - which then answers to
    no lookup by name until the pair is settled (`--fix`, or that repository unplugged).
  - By the same reasoning two writes are refused: `update` / `set` by ONE name - a UID, or an alias with no
    wildcard, with no repository in front - that meets an artifact inside a protected repository which the home
    knows and one outside it (a folder of the same alias in another repository; of the same UID, in a category
    that has no index) writes nothing, and the name with its repository in front names one of them; and, in a
    category that has an index, no artifact is made with the UID of an artifact that lies in a protected
    repository of the home - not by `add` (a record of the index alone, `--virtual`, and a folder put into the
    index under that name, `--index` or the command `index`, included), not by a `copy` or a `move` that names
    its target with that UID. (A category without an index keeps no record per UID that a folder could take:
    `add`, `copy` and `move` do make a folder with such a UID there. It is one more folder with that UID, as a
    hand could put there: a call without the key sees that folder alone; a holder's `load` by the UID alone is
    refused - more than one artifact -, a `find` lists both, the first of the two refusals holds for a write,
    and a `delete` by the UID alone removes both, as it removes whatever its name meets.)
  - All of this is asked of the INDEX: the pair and the refusal of a UID know the record that the index keeps
    under the UID and the records of the folders that it left out. A folder that came into a protected repository
    outside cMeta - a sync, a `git pull` by hand, a restore - is in neither until an index run of that repository
    (`cx repo reindex <repository>`). Until then the home does not know that artifact: a folder elsewhere that
    carries its UID - made by `add`, or put there by a hand - answers for it, and what a holder writes by that
    UID lands in that folder, in clear. After the index run the pair counts, or the index keeps the protected
    repository's own artifact, as above; what was written in clear before stays where it is. So: run the index
    of a protected repository after whatever brings folders into it by another way than cMeta's commands, before
    anybody works with it.
  - A category that two repositories carry is not part of this (the first one's commands run, as before).
- A key file is not carried from one UID to another: a copy of a protected repository that gets a UID of its own
  opens nothing. To give what a protected repository holds another UID: `unprotect`; change the line and let the
  home take the name (`cx repo reindex <the folder> --take_identity`); take the key file away; then `protect
  --for=<key>` - a new key. The machine that sealed a sealed-only repository remembers its folder under the old
  UID: there this `protect` is refused, and the refusal names the command that empties what the machine remembers
  of the folder; after it, `protect --for=<key> --sealed_only`.
- An older key file of the same repository, put back by somebody who writes the folder, is the repository's key
  file again - the same key, the same UID. Its readers are those of that day: a reader that was taken off since is
  a reader again, and stays one at the next change of the readers; a reader that was added since is none. No
  command says so. Only a new repository key ends it (section 6): an older key file that is put back after it opens
  nothing that lies there, and a machine that took the new key refuses it.
- Somebody who writes a folder can seal a key file of their own FOR the readers of its repository (to seal for a
  key needs its public half alone), with a key that they made up and the folder's own UID inside. A machine that
  has opened the repository before refuses it (the key is not the one it kept); a machine that sees the repository
  for the first time has nothing to compare with.
- `cx repo duplicates` settles no pair unasked whose copy in the index lies in a folder that is not as registered
  (the other repository's own artifact is not moved to the trash for a copy). Until such a folder is put right, an
  artifact whose UID a copy in an earlier folder of the list carries is not found; one index run after the cure
  finds it again.
- Capitals. The sealed list of a sealed-only repository names a place as its writer spelled it, and tells
  capitals apart; a disk of Windows, and the usual disk of macOS, does not. The engine's own commands take the
  folder of an artifact as the disk spells it, so the two agree. A program that hands the engine a folder or a
  file name in other capitals than the disk's writes a line of its own: what it wrote so is read under that
  spelling alone, a reader that goes by the disk's spelling is refused, and `status --open` counts both places
  (`gone`, and `not_listed` or `other_bytes`). A holder's delete follows the folder: on Windows its lines leave
  the list however the folder was spelled; on the usual disk of macOS a delete spelled in other capitals leaves
  them, counted as `gone` (on a disk that tells capitals apart such a spelling names no folder).
- A SHARDED category (`sharding_slices`: its artifacts lie one or more folders below the folder of the
  category) in a SEALED-ONLY repository: the sealed list vouches for a folder at `<category>/<name>` alone. What
  a holder adds to such a category there is answered to nobody afterwards, the holder included - the `add` ends
  without a word, and `status --open` counts nothing for it. Keep a sharded category in a repository that is
  protected and not sealed-only (a holder is answered there), until the list vouches for a sharded folder.
- Not there yet: writing into a protected repository through a server's API.

## 10. Two copies that exchange what each lacks

`cx repo exchange <repository> --with=<folder>` ([using-cmeta.md](using-cmeta.md) §7.12) carries a protected
repository sealed: a machine that holds no key can bring what one copy sealed to another one, and what it carries
stays unreadable there. A file that waits in clear is not carried and not listed. What needs the key:

| | without the key | where the key opens |
|---|---|---|
| a file that one side lacks, a version that follows the other | moves | moves, after it opened |
| a sealed description, meta, YAML or JSON file, page or document | moves unseen, and is named under "not looked into" | is looked into before it moves: with new lines that say what runs it is left, until `--take_code` |
| a file that both sides changed | a conflict | a conflict |
| the same, and it is a data file of a dated entry | a conflict, until a run where the key opens | both versions are kept, the one beside the file sealed for its own name |
| the same text sealed on both sides | a conflict | one of the two for both |
| the key files differ (a reader more, another key) | refused whole | the same repository key: they go by the lists; another one: refused whole |
| one copy **is taking a new key**, or took one | refused whole | refused whole |
| **sealed-only**, one side did not change since the last exchange | that side follows the other whole, its sealed list with it | the same |
| **sealed-only**, both sides sealed something new | refused whole: a sealed list names ONE state, and only a holder writes it | the two sealed lists become one, with a number above both |
| **sealed-only**, a holder deleted an artifact on one side | refused, until `--take_removals` | said and left, until `--take_removals` |
| **sealed-only**, code of a category that both hold is new on one side | refused, until `--take_code`: the list would name code that did not come | the code is left, and each list goes on vouching for the code that lies beside it |

**A look before it moves.** Without the key nobody can say whether a sealed file holds lines that say what runs. It moves
all the same, and the report names it. Who wants to know runs the same command with `--dry_run` on a machine where the key
opens, *before* the exchange without the key: once both copies hold the same file, no exchange looks at it again.

**A conflict over a sealed file** is settled with its text: write the same text on both sides, where the key opens, and
the exchange takes one of the two sealed files for both. Do not copy the one sealed file over the other: in a sealed-only
repository the sealed list of that copy does not name it, the engine does not read it there, and the next exchange with the
key says so. Until the conflict is settled, each of the two copies holds a state of its own: a sealed-only repository is
then not carried between them by a machine without the key.

**The name of a version** that is kept beside a dated file (`facts~20261230-161000-3f9a12bc45de.yaml.fpk`) is readable, as every
name is: which file it is, when that version was written, and 12 digits that say its content. They are made with the
repository key (HMAC-SHA-256): the same content has the same digits in every copy, and who does not hold the key learns nothing
from them. So are the digits of single values in the list of a copy, which only a run with the key writes (a machine
without the key passes them on); `_versions.yaml`, which says which values somebody wrote over, is sealed like every file.

One copy that is protected and one that is not (or sealed-only and not) are refused: protect both. A copy of a
sealed-only repository whose sealed list has a lower number than at the last exchange was put back to a state of
before, and is refused; two copies that never exchanged anything while their sealed lists differ ask for `--first`,
after a look at both - make the first exchange while they are the same, and nothing is asked.

**A new repository key** (`cx protection rekey`) counts for the copy in which it was taken. Before it: exchange, so that
the copies are the same. While it is being taken nothing is exchanged. After it: copy the folder of that copy over the
others anew (a home that kept the key of before stays locked until its holder takes the new one: section 6). What one of
them alone holds is taken out of it first, by a holder of its key.

**A holder's word for the code** (`cx protection vouch`) stays in the copy in which it was given. It goes along with code
that moves (`--take_code`) where both copies have such a word and the giving one vouches for the very file; code
without it never takes the place of code that has it. Where one copy alone has a word, the report says so: look at the
code of the other one, and vouch there.

**A sealed-only repository without its key** follows in one step: every file that has to be replaced is made ready first,
and where one of them cannot be replaced (another program holds it open) none is. A file that somebody wrote without the
key, and one that the giving side alone holds and that is not taken this time, is left and said; the rest moves.

A run that was killed is ended by the same command. Until then, with the key: every file that was there still reads, before
or after its change, but a category whose code was being replaced is not run. Without the key: a file that was replaced can
be unread, too.

What is replaced goes into the home's keep sealed, as it lay there: it opens with the key that the repository had then.

The list of a protected repository (`.cmeta-entries.jsonl`) is in clear: names that are readable anyway, and hashes of
sealed bytes. A list that was begun BEFORE the repository was protected holds hashes of its clear files, and whoever
can guess such a file - or one value of a dated file - can confirm it: `cx repo entries <repository>` says so, `--anew` puts that list into the home's
keep and begins a new one.

---

The commands are those of the category [`protection`](../cmeta/internal-repo/category/protection/README.md);
`cx protection protect --help`, `unprotect --help`, `status --help`, `readers --help`, `rekey --help`,
`rekey_all --help` and `take_key --help` list every flag.
