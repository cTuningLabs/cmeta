# Protected repositories

[Protected files and keys](protection.md) seals one file at a time. A **protected repository** is the next step: the
files of all its artifacts are sealed at rest with a key of the repository's own, and the engine opens them in
memory for a call that holds the key. Without the key the repository is hidden: not found, listed, searched or read.
A copy of its folder - a clone, a backup, a synced folder - is unreadable bytes with readable names.

This page is the workflow: protect a repository, read it, let a program write plain files into it, add readers, and
what a machine keeps by itself so that somebody who can write the folder and holds no key cannot weaken it.

New in the development version (0.49.0.1). It needs libsodium ([protection.md](protection.md), section 1); without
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
  index finds artifacts without a key); the names of folders and files; the category definitions (`category/`).
  So name an artifact by something that may be read - a UID rather than a person's address.
- The repository key is in `_cmr.protected.fpk`, sealed **for** the readers named with `--for` (one more with each
  `--for+=<key>`): a person's, a team's or a machine's key of `protection.key`. Nothing secret is needed for the
  first `protect`. The block `protected:` of `_cmr.yaml` says that the repository is protected.
- Later, `cx protection protect people` seals what was written in clear since. Done twice, it does nothing.
- Code is never loaded from a sealed file: keep Python files in a repository that is not protected (`status`
  counts the sealed ones as `code sealed`).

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
  makes; a nested call may only drop keys.
- **A page's code** reads through the engine's reader, which behaves as `os` and `builtins` do and sees the sealed
  files under their plain names:

  ```python
  from cmeta import protected as pr
  open = pr.open                    # this module only: builtins.open is not changed
  ```

  `isfile`, `exists`, `listdir`, `scandir`, `walk`, `glob`, `open`, `read_bytes`, `read_text`, `load`, `getmtime`,
  `getsize` and `stat` are there. A thread that a page starts gets the keys only when the page hands them over:
  `pr.carry(fn)`.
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

- no clear file of an artifact is read;
- a sealed file counts only when the repository's **sealed list** (`_cmr.sealed.fpk`, sealed with the repository
  key, so that only a holder of the key writes it) names its place with the hash of its sealed bytes. An older
  sealed file put back in the place of a newer one, or a sealed file that the list does not name, is not read;
- a clear file that waits in the folder is sealed by `protect` only with `--take_clear`, after a look at `status`:
  it was not written by a holder of the key.

## 5. What a machine keeps by itself

Somebody who can write the repository's folder - a push to its git repository, a sync - and holds no key cannot
read anything. Three small things, written by the engine itself into the config artifact `protection-pins` of the
home's own repository (never into the protected repository), keep them from changing what the repository IS:

| What | Written when | What it is for |
|---|---|---|
| a **pin**: the fingerprint of the repository key, under the repository's UID | this machine first opens the repository | a key file replaced by one of another key is refused and said; the repository stays locked |
| a **note** of an unprotect, under the repository's folder | `unprotect` | the first `protect` of that folder on this machine after it, the same day, asks nothing (section 3); it serves once, however that `protect` ends |
| the **memory** of a sealed-only repository: its key, and its folder with the repository's UID | this machine seals it sealed-only or writes it back, on what a key vouched for or on your own word (`--sealed_only`) | for that key and in that folder `protect` ends sealed-only or does nothing - whatever `_cmr.yaml` says by then |

You never write these in ordinary use, and no set-up is needed. A command asks only when the folder changed in a way
that no key vouches for. It then does nothing, says what it found, and names what to do:

| What `protect` finds on a machine that remembers the repository | What it does | What you do after a look at `status` |
|---|---|---|
| the word `sealed_only`, or the whole block, taken out of `_cmr.yaml` | puts it back, stays sealed-only | nothing |
| the sealed list gone, not opening, or saying "written back" with no note of this machine that counts | nothing | `protect --take_clear` |
| the key file gone | nothing | put it back; or a new key: `protect --for=<key> --take_clear` |
| a key file of another key, or another UID in `_cmr.yaml` (for another UID, before any key is opened) | nothing | put it back; or `protect --take_clear` when what is there belongs there (for another UID: only where the home has taken it as the folder's name - below) |
| the folder was given to **another** repository, one that is not to be sealed-only | nothing, and it prints the one command that empties what this machine remembers of the folder | run that command, then `protect` |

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
- A reader that was taken off may have kept the repository key: only a new repository key shuts them out for good
  (not there yet).

## 7. What `status` says

`cx protection status <repository>` counts, without a key: sealed files, files that wait in clear, a clear file
beside a sealed one, sealed Python files. With `--open` (your passphrase is asked) or `--unattended` (a key of this
machine that needs none) it also says the sealed files that do not open and, for a sealed-only repository, what its
sealed list does not name or names with other bytes; and whom the key file was sealed for (`sealed_for`), with
`readers changed` when the description at the head of the key file names other readers than that (section 6). It
counts; it never prints a file's content or a key.

## 8. Dated records

Any artifact, protected or not, may keep dated records in `ck/<YYYYMMDD>[-tag|.source]/<file>.yaml`. The folder
names stay readable (the dates are not secret); the files are sealed with the rest.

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

## 9. What it does not do

- The names of artifacts, files and folders, the UIDs and the tags are not sealed.
- On the machine that opens a repository, its content is readable by whoever controls that machine at that moment.
- What says that a repository is protected, and sealed-only, is a block of `_cmr.yaml` - a clear file. Whoever
  writes the folder can take it out: for a **reader** the repository is then a plain one, its sealed files open for
  nobody and a clear file put there is read. A reader for whom that matters - a server - keeps the fact on its own
  side, as it keeps the key's pin. The holder's `protect`, `unprotect` and `status` on a machine that remembers the
  repository are not fooled (section 5).
- A machine that never sealed the repository nor wrote it back remembers nothing of it: there the folder alone says
  what the repository is. So does a machine whose `protection-pins` was removed (a file that is there and damaged
  stops `protect` and `unprotect` instead). A folder that its owner moved, or plugged again at another path, is
  another folder for the memory; the key of its repository is remembered still.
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
  put back - in another place, or in its own.
- A folder is the repository that the home registered it as (section 5). That does not reach: the home's own
  repository `local` and a line of the list written by hand, which have no registered name; whoever writes the
  home's folder, who writes the list (a repository that holds the home inside its own folder is one); a folder that
  you unplug and plug again, or give its new name (`--take_identity`), after a copy came - the home then registers
  what the file says, so look first; a server that hands a visitor's `repo` commands on with no write scope (such a
  call may unplug and plug). (A copy of another repository's key file and sealed files put into a folder that
  keeps its **own** line `artifact:` opens nothing: the key file names its repository - section 6.)
- A key file is not carried from one UID to another: a copy of a protected repository that gets a UID of its own
  opens nothing. To give what a protected repository holds another UID: `unprotect`; change the line and let the
  home take the name (`cx repo reindex <the folder> --take_identity`); take the key file away; then `protect
  --for=<key>` - a new key. The machine that sealed a sealed-only repository remembers its folder under the old
  UID: there this `protect` is refused, and the refusal names the command that empties what the machine remembers
  of the folder; after it, `protect --for=<key> --sealed_only`.
- An older key file of the same repository, put back by somebody who writes the folder, is the repository's key
  file again - the same key, the same UID. Its readers are those of that day: a reader that was taken off since is
  a reader again, and stays one at the next change of the readers; a reader that was added since is none. No
  command says so. Only a new repository key ends it (not there yet).
- Somebody who writes a folder can seal a key file of their own FOR the readers of its repository (to seal for a
  key needs its public half alone), with a key that they made up and the folder's own UID inside. A machine that
  has opened the repository before refuses it (the key is not the one it kept); a machine that sees the repository
  for the first time has nothing to compare with.
- `cx repo duplicates` settles no pair unasked whose copy in the index lies in a folder that is not as registered
  (the other repository's own artifact is not moved to the trash for a copy). Until such a folder is put right, an
  artifact whose UID a copy in an earlier folder of the list carries is not found; one index run after the cure
  finds it again.
- Not there yet: a new repository key with everything sealed again in one command; writing into a protected
  repository through a server's API.

---

The commands are those of the category [`protection`](../cmeta/internal-repo/category/protection/README.md);
`cx protection protect --help`, `unprotect --help`, `status --help` and `readers --help` list every flag.
