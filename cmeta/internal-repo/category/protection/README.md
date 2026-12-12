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
4. asked at the console, not shown (not with `-q`, and not when the command's input is closed).

Never a word of the command line: it would stay in the shell's history and in the list of processes.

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

## Not there yet

A repository whose files are sealed and read by the engine as normal, a new key for a team with its files sealed
again, the unlock on a page.
