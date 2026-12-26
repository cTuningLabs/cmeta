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
moment"), and what a command keeps of a key is kept under the UID that it asked about; a line - or the word
`sealed_only` - that somebody changes while a command runs stops the command before it seals or writes anything back
("changed while this command ran"). The same holds for a folder
that the home's list names twice under two names - plugged a second time under another way to write its path -:
unplug the line that is not the repository's. Otherwise: look at what the folder holds, then put the line back. When
you gave the folder to another repository yourself, let the home take its new name first, from a shell:
`cx repo reindex <folder> --take_identity` (a repository of that name that is plugged in another folder is unplugged
first; a call that was given a scope or handed keys - a server's - is refused).

In the cases of the table `unprotect` writes nothing back either, and names `protect` - nor does it write a sealed-only
repository back whose sealed list is gone, whatever else its folder holds. `cx protection status <repository>` says
what this machine remembers (`remembered sealed only`, `written back here`, `note used up`) and names the lines. A line of that
memory that a hand damaged is named by the commands, with the command that empties it.

## 6. Who may open it

```bash
cx protection readers people                                 # who may open it; no key needed
cx protection readers people --add=example-team-key          # one more reader
cx protection readers people --remove=my-key                 # one reader less
```

- To add or take off a reader seals the one small key file again; no file of the repository is touched.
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
sealed list does not name or names with other bytes. It never prints a file's content or a key.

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
- A folder is the repository that the home registered it as (section 5). That does not reach: the home's own
  repository `local` and a line of the list written by hand, which have no registered name; whoever writes the
  home's folder, who writes the list (a repository that holds the home inside its own folder is one); a folder that
  you unplug and plug again, or give its new name (`--take_identity`), after a copy came - the home then registers
  what the file says, so look first; a server that hands a visitor's `repo` commands on with no write scope (such a
  call may unplug and plug); and a copy of another repository's key file and sealed files put into a folder that
  keeps its **own** line `artifact:`, on a machine that has not pinned the key of that folder yet - a plain
  repository that was never protected there is one: what the copy holds is then read through that folder by a call
  that holds this machine's keys.
- `cx repo duplicates` settles no pair unasked whose copy in the index lies in a folder that is not as registered
  (the other repository's own artifact is not moved to the trash for a copy). Until such a folder is put right, an
  artifact whose UID a copy in an earlier folder of the list carries is not found; one index run after the cure
  finds it again.
- Not there yet: a new repository key with everything sealed again in one command; writing into a protected
  repository through a server's API.

---

The commands are those of the category [`protection`](../cmeta/internal-repo/category/protection/README.md);
`cx protection protect --help`, `unprotect --help`, `status --help` and `readers --help` list every flag.
