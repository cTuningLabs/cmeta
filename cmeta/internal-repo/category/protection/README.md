# protection - files sealed with a key

The first piece (2026-12-01): **one file**. A file is sealed with a key into a file nobody reads without that
key, and opened again. The keys themselves are kept by the category [`protection.key`](../protection.key/README.md)
(a key per person, a team's key held by its members); repositories whose files are sealed come in a later piece.

It needs libsodium, which cMeta itself does not: `pip install "cmeta[secure]"` brings it (PyNaCl), or the system's
own library is used. Without one, cMeta works as before and only sealed files stay closed.

## Try it

```
cx protection check                                    does this machine reach a libsodium? if not: what gives one
cx protection selftest                                 the checks of the format on this machine
cx protection newkey --out=my.key                      a new key in a file; its fingerprint is printed
cx protection encode notes.txt --key_file=my.key       -> notes.txt.fpk   (notes.txt stays)
cx protection info notes.txt.fpk                      what the sealed file says of itself; no key
cx protection decode notes.txt.fpk --key_file=my.key  -> notes.txt
```

A second name gives the output its own name: `cx protection encode notes.txt sealed.bin --key_file=my.key`.

Sealed **for** a key, with nothing secret at hand (the keys are artifacts of `protection.key`):

```
cx protection encode notes.txt --for=example-team-key   -> notes.txt.fpk, for whoever holds the team's key
cx protection info notes.txt.fpk                        for whom it is sealed; no key
cx protection decode notes.txt.fpk                      by the person I am on this machine
cx protection open notes.txt.fpk                        does it open here? yes or why not; no file, nothing shown
cx protection open notes.txt.fpk --unattended           ... by itself, with this machine's own key? nothing is asked
```

With **no key named at all**, a file is sealed for my own key - who I am on this machine - and a warning says so:

```
cx protection.key identity my-laptop-key                once: which person's key is mine on this machine
cx protection encode notes.txt                          -> notes.txt.fpk, for my own key
cx protection decode notes.txt.fpk                      by the person I am on this machine
```

A sealed file is named `<the file's name>.fpk`: file protection by key.

## The file

A sealed file, byte by byte:

| Bytes | What |
|---|---|
| 0-3 | `PF2` and a zero byte |
| 4-7 | the form: 1 1 1 0 |
| 8-15, 16-23 | the cost of the key: passes and bytes of memory of Argon2id |
| 24-27 | the size of a chunk: 262,144 |
| 28-31 | zero |
| 32-47 | the salt |
| 48-71 | the start of libsodium's secretstream (XChaCha20-Poly1305) |
| 72- | the content in chunks, each 17 bytes longer than its content, the last one marked |

A sealed file is 89 bytes longer than its content, plus 17 bytes for every further chunk. The first 48 bytes are
authenticated with the first chunk: a changed header opens nothing. A file of any size is sealed and opened one
chunk at a time.

The extension of a sealed file is one line of `_desc.yaml` (`extension`).

## Sealed for keys

`cx protection encode <file> --for=<a person's or a team's key>` needs no key, no private half and no passphrase:
an import at night seals so, and a machine that holds public halves alone. One more reader is one more
`--for+=<key>`.

- The file gets **a key of its own**, made for this one file. The content is sealed with it, in the form above.
- That key is sealed once **for the public half of each reader** (91 bytes: libsodium's sealed box) and written in
  front of the content, in a description that names the readers. The file starts with `CMLOCK1`; the table below
  says what follows. It is the form that the task `lock-file` of cMeta AOps writes: one form for both, so `decode`
  opens a file that task locked, and that task unlocks a file sealed here for a person.
- **A person** is a reader by their own public half. **A team** is a reader by the team's public half: the team's
  pair of halves is worked out from the team's key (below), so whoever holds a copy of the team's key opens the
  file - also a member who was given the key after the file was sealed. Nothing is written again for them.
- A team's key made by cMeta 0.46 or 0.47 has no public half written down yet. Nothing is sealed for it, and
  nothing is guessed, until a holder records it once: `cx protection.key team <team key> --public`.

| Bytes | What |
|---|---|
| 0-7 | `CMLOCK1` and a line end |
| 8-11 | the length N of the description (big-endian) |
| 12- | the description, N bytes of JSON: `format` 1, `content` (name, kind, bytes), `locked` (when), `for`, `key_fingerprint` (of the file's own key), `holders` |
| 12+N- | the content, sealed with the file's own key: a whole file in the form of the first table |

Each entry of `holders` is one reader: `key` (the name of the reader's key, alias,UID), `kind` (`person` or `team`;
an entry without one is a person's), `who`, `public_fingerprint`, and `box`, the file's key sealed for that
reader's public half, as base64.

**A team's pair of halves.** The private half is BLAKE2b of the team's key (its 43 characters; 32 bytes of digest;
the person string `cmeta-team-box-1`), the public half is worked out from the private one by libsodium. This is
the one rule wherever a team's key is kept: the function `team_pair` here, and a site that keeps teams' keys
itself. A second rule would make files that the other side cannot open.

`cx protection decode <sealed file>` reads the first bytes and so knows where the key comes from. A file sealed
for keys opens for:

1. `--key=<a team's key>`: that team's copy, the team's key opened by the person I am;
2. `--key_file=<file>` or `--key_env=<NAME>`: a team's key itself (its recovery copy);
3. neither: **the person I am** (`--identity`, the variable `CMETA_PROTECTION_IDENTITY`, `protection_identity` of
   the default config) - with my own key when the file was sealed for it, else with a team's key I hold a copy of.

A reader's copy is found by the UID of its key, else by the fingerprint of the public half: a team recorded on
another machine under another name is still the same key. Who cannot open the file is told so, with the names of
the keys that do, before any passphrase is asked.

The description is no secret and it is not signed: it says for whom the file is sealed, not who sealed it. Anyone
who knows a public half can seal a file for it. What a reader gets is guarded whole: the content opens only with
the file's own key, and a copy from another file put in a reader's place is refused (the fingerprints differ).

### Opened into memory, and by itself

`cx protection open <sealed file>` says whether a file sealed for keys opens here - with which key, how many
bytes - or why not. It makes **no file** and shows nothing of the content. Code of the same process hands over a
dictionary and finds the content in it; nothing of it is in the answer, which can be printed, logged or sent
anywhere:

```python
got = {}
r = cm.access({'category': 'protection,f879b85c86694178', 'command': 'open', 'arg1': sealed_file,
               'unattended': True, 'into': got, 'con': False})
# r['return'] == 0: got['content'] holds the bytes; r says 'with' (the key that opened it), 'plain_bytes', 'for'
# r['return'] > 0:  r['error'] says why, and r['no_key_here'] is True when no key of this machine opens it
got.clear()
```

**`--unattended`** (`'unattended': True`) opens the file **by itself**: with a person's key of this cMeta home
whose private half is kept without a passphrase - a machine's own key, `cx protection.key person <alias>
--no_passphrase` - and that the file was sealed for. It is how a server or a job at night reads a secret:

- **Nothing is asked**, at a console too, and no passphrase is taken from a file or a variable. Only keys kept
  without one are tried.
- **Who I am plays no part**: a machine's own key need not be the person at its console. **A team's key opens
  nothing by itself**: a file opens so only where it names the machine's own key - the list of readers in the
  file says on which machines.
- The machine's copy is found as every reader's copy is: by the UID of its key, else by the fingerprint of the
  public half. Two such keys of one machine open the same content; they are tried in the order of their names.
- A file that names no such key is refused with the keys it is sealed for (names, kinds, public fingerprints),
  the keys kept here without a passphrase, and `cx protection.key status` as the command that lists them. The
  answer holds `no_key_here: True` then, and `for` (the readers, as `info` gives them).

Without `--unattended` the file opens as `decode` opens it for the person I am (case 3 above; `--identity`,
`--passphrase_file`, `--passphrase_env`, `--repeat`): the passphrase from its file, its variable, or the console.
Code that opens a file for a person at a console, with its own lines off, says `'ask': True`.

`open` is for a file sealed for keys. It reads the whole sealed file into memory - 64 MB at most: a secret,
settings - and hands nothing over before the whole content opened. A larger file, and a file sealed with a key
given directly, open with `decode`. The cserver app reads its SMTP password so (`login_smtp_password_file` of its
config: a file sealed for the server's own key and for a key of its owner).

## The key

- A key is **generated**: 256 random bits as 43 characters (`cx protection newkey`).
- Because nobody can guess such a key, its cost is the lowest libsodium allows, and a small file opens in a
  fraction of a millisecond. `encode` therefore takes **no other key**: a typed password at that cost could be
  guessed.
- `decode` follows the cost that a file's own header names, up to a limit (16 passes, 1 GiB). A file sealed at
  libsodium's moderate cost, as for a typed password, opens too, in about a quarter of a second.
- The **fingerprint** (12 characters of the key's SHA-256) is what may be said of a key: in a log, a message, a
  repository's description.

Where a command takes the key from, in this order:

1. `--key=<a key kept as an artifact>`: a team's key of `protection.key`, opened with the person's own key
   (`--identity`, `--passphrase_file`, `--passphrase_env` as that category takes them);
2. `--key_file=<file>`: the first line of the file;
3. the environment variable `CMETA_PROTECTION_KEY`, or the one `--key_env=<NAME>` names;
4. `encode` with none of these and no `--for`: no key is taken - the file is sealed **for the key to lock for**,
   when this machine says one, else **for my own key**, when this machine says who I am (the next section);
5. asked at the console, not shown (not with `-q`, and not when the command's input is closed): at `decode` of a
   file sealed with a key given directly, at `encode` when nothing says who I am, and at `encode --key_typed`
   whatever says it.

Never a word of the command line: it would stay in the shell's history and in the list of processes.

## No key named: for my own key

`cx protection encode <file>` with no key named at all - none of `--for`, `--key`, `--key_file`, `--key_env`,
`--key_typed`, and the variable `CMETA_PROTECTION_KEY` not set - seals the file **for my own key**, when this
machine says who I am:

1. `--identity=<person key>`, for the one command;
2. the environment variable `CMETA_PROTECTION_IDENTITY`;
3. the key `protection_identity` of the default config, which `cx protection.key identity <person key>` writes.

It is the file that `--for=<my key>` makes: nothing secret is needed to seal it, and it opens here with `cx
protection decode <sealed file>`. One line says which key was taken, and what says that it is mine:

```
cMeta warning: the key my-laptop-key,0123456789abcdef is used by default (who I am on this machine, said by the key protection_identity of the default config): the file is sealed FOR it. --for=<key> seals for another one, --key_typed takes a key typed at the console
```

- **When nothing says who I am**, the key is asked at the console as before; with `-q` or a closed input the
  command answers "no key".
- **`--key_typed`** asks the key at the console whatever says who I am: a key of one's own, typed and not shown.
  It goes before the variable `CMETA_PROTECTION_KEY` too, and takes no other key beside it.
- **A named key, a key file and the variable are what they were**: a command that gives a key makes the same
  file as before, and a reader named with `--for` is the only reader - my own key is not added.
- **A place** (`--place`) belongs to a key given directly: with it the key is asked as before.
- Who I am is never guessed and never replaced: a name that is no key of this machine, or a team's key, seals
  nothing and says so. A person's key whose private half is elsewhere can be sealed for; the warning then adds
  that its private half is not on this machine.
- Code that calls `encode` gets no line: its answer holds `default_key` and `default_key_from`.

### The key to lock for

A machine may say a key that a file with no key named is sealed for, apart from who I am: a person's or a team's
key - say a team's key held by my own key and a recovery key, so that what I seal opens with either. It is the key
`protection_lock_for` of the default config, which `cx protection.key lock_for <key>` writes as `alias,UID` (the
README of `protection.key`). The order, with no key named:

1. `--identity=<person key>` on the command: who I am for this one command, as above;
2. the key to lock for;
3. who I am on this machine: the variable `CMETA_PROTECTION_IDENTITY`, else `protection_identity`.

The file is the one `--for=<that key>` makes - for a team's key, sealed for the team's public half: whoever holds
the team's key opens it. The warning names it as the key to lock for:

```
cMeta warning: the key my-team-key,0123456789abcdef is used by default (the key to lock for on this machine, said by the key protection_lock_for of the default config): the file is sealed FOR it. --for=<key> seals for another one, --key_typed takes a key typed at the console
```

- It is found by its UID: a key renamed since is the same key, a key that took its old alias is not.
- A key to lock for that is not a key of this machine (removed since, or named by hand), and a team's key without a
  recorded public half, seal nothing and say so - the file is never sealed for who I am instead.
- `default_key_from` of the answer is then `the key protection_lock_for of the default config`.

## A place

`--place=<text>` binds a sealed file to a text, for example an artifact's UID and the file's path. The file then
opens only where the same text is given: a sealed file copied over another one does not open there.

A place is for a generated key only. Its salt is worked out from the key and the text; from a typed password it
would let a guess be checked at once, without the cost that guards a password. Code that seals with a typed
password and a place is refused.

## What is refused

Another key; a changed byte anywhere; a file that is cut short or has bytes after its end; another place; a header
that asks for more memory than the limit (before any work is done); a form this code does not know; an output
that is there already (`--force` or `-f` replaces it). After a refusal no output is made, and a file that was there
stays as it was.

With `--for`: no reader, a key that is not on this machine, a team's key without a recorded public half, a key
given beside it (`--key`, `--key_file`, `--key_env`) or a place. With `--key_typed`: any other key beside it, and a
command with no console to ask at. With no key named: who I am named by a key that is not a person's key of this
machine, and a key to lock for that is not a key of this machine or a team's key without a recorded public half.
At `decode` of a file sealed for keys: a person
the file was not sealed for, a description that is cut or changed, a reader's copy that was changed or taken from
another file. At `open`: the same, a file that is not sealed for keys, one of more than 64 MB, and with
`--unattended` a file that names no key kept on this machine without a passphrase, or any word that says who I am
or gives a passphrase beside it.

Sealing with an empty key, or one of white space alone, is refused by the sealing functions themselves, whoever
calls them: such a file would open for anyone. Opening is not refused, so that a file sealed so elsewhere can be
opened and sealed again.

## libsodium

Python's standard library has no cipher of this kind. libsodium is looked for in this order:

1. **PyNaCl**, when it is installed (`pip install pynacl`, or the extra `pip install "cmeta[secure]"`): it carries
   libsodium inside.
2. **A libsodium library through `ctypes`** (the standard library): the file that `CMETA_LIBSODIUM` names, else the
   system's own.

`CMETA_PROTECT_PROVIDER=pynacl|ctypes` leaves only one. Both give the same files (the self-test checks it when both
are there).

Where neither is there, `cx protection check` ends with 1 and prints the ways that fit the system (the block
`libsodium` of `_desc.yaml`: the package of each distribution, each with what was really tried). `info` still reads
a header. Nothing else in cMeta is affected.

## Tests

- `cx protection selftest [--big=<MB>]`: on any machine, with every libsodium found there. Throwaway keys and
  random bytes; its folder is removed.
- `tests/test_protection.py`: the commands as a person types them and as a page calls them.
- `tests/test_protection_for.py`: files sealed for keys, in cMeta homes of their own.
- `tests/test_protection_default_key.py`: `encode` with no key named - for my own key, the question of before,
  `--key_typed`, and what did not change.
- `tests/test_protection_open.py`: `open` - into memory, by itself with a machine's own key, never a question, the
  refusals; `tests/test_cserver_sealed_smtp_password.py`: the cserver app reads its SMTP password so.

## A protected repository

`cx protection protect <repository> --for=<key>` seals the files of every artifact of a repository with a key of
the repository's own, `unprotect` writes them back in clear, `status` counts what is there, `readers` says and
changes who may open it, and `rekey` gives it a new key when a reader leaves (`rekey_all`: every repository that a
key reads; `take_key`: another machine takes that new key); the engine reads such a repository as any other for a call that holds its key. The
workflow, sealed-only repositories and what a machine keeps by itself are on the page
[protected-repositories.md](../../../../docs/protected-repositories.md); `--help` of each command lists its flags.

## Not there yet

An artifact whose files are sealed with one key of the artifact (its lock in its own `_cmeta.yaml`), a large file
with its readers in a file beside it, one more reader added to a sealed file without writing it again, the
unlock on a page.

Open: whether a file sealed for keys keeps the form of `lock-file` (as built) or gets a form byte of its own in
the `PF2` header.
