# protection.key - the keys of protected files, kept as artifacts

The category [`protection`](../protection/README.md) seals a file with a key. This one keeps the keys: a key for
each person, and a key for each team that is held by its members. No command of it prints a key.

It needs libsodium, as `protection` does (`cx protection check` says what this machine has).

## Try it

```
cx protection.key person my-key --who="Me" --default        a passphrase is asked twice; --default: this key is me here
cx protection.key team example-team-key --holders+=my-key   a new key that only I hold
cx protection.key status                                    the keys of this machine, and who I am

cx protection encode notes.txt --key=example-team-key
cx protection decode notes.txt.fpk back.txt --key=example-team-key
```

The last two lines ask the passphrase of `my-key`. A key made with `--no_passphrase` asks nothing.

A file sealed **for** a key needs nothing secret to seal; who holds the key opens it:

```
cx protection encode notes.txt --for=example-team-key       no passphrase: the team's public half seals
cx protection decode notes.txt.fpk back.txt                 the passphrase of my-key: I hold the team's key
cx protection.key team example-team-key --public            the team's public half, for another machine
```

`cx protection.key selftest` runs every check in a throwaway cMeta home and removes it. With
`--work=<folder>` the home is kept, for a look at the files.

## A person's key

An artifact with a pair of halves:

```
protection.key/my-key/
  _cmeta.yaml
  _desc.yaml          kind: person, who, made, public, public_fingerprint, private, private_sealed
  private.locked      the private half, sealed by the passphrase (121 bytes)
```

- **The public half** is in `_desc.yaml` and is no secret. With it anyone seals something *for* this person.
- **The private half** opens what was sealed for them. It is `private.locked`: a sealed file in the same form as
  every sealed file, but sealed by a passphrase at the cost of a typed password
  (Argon2id, 3 passes over 256 MB), with a random salt. A forgotten passphrase cannot be recovered by anyone: the
  person makes a new key and is given their teams' keys again.
- **`--no_passphrase`** keeps the private half as a plain file, `private.open`. Nothing is asked then. It is for a
  machine of one's own, in a repository that is copied nowhere - as an ssh key without a passphrase is. On Linux
  and macOS the file is readable by its owner only; on Windows it has the rights of its folder. It is **a
  machine's own key**: what is sealed for it opens there by itself - a server's password, with nobody to type a
  passphrase (`cx protection open <sealed file> --unattended`, the README of `protection`).
- **`--public=<public half>`** keeps only the public half of a person whose private half is elsewhere. That is
  enough to give them a team's key on this machine. A person prints their public half with
  `cx protection.key status <their key>`.

## A team's key

A generated key, the kind `cx protection newkey` makes, that is written nowhere in clear:

```
protection.key/example-team-key/
  _desc.yaml                               kind: team, fingerprint, made, state, public, public_fingerprint, holders
  copies/my-key--<UID of my-key>.box       the key sealed for one holder's public half (91 bytes)
```

- **Making it** needs no private half and no passphrase: only the public halves of its holders.
- **`--out=<new file>`** also writes the key itself into a file, for a vault. That copy opens every file sealed
  with the key, with `cx protection decode --key_file=...`, without any person's key and without this machine.
  A person at the console who gives no `--out` is asked for the file (Enter alone: none is written). The place is
  refused inside a repository of this cMeta home: the key in clear would be copied and synced with it.
- **`--key_file=<file>`** takes the key from a file instead of making one: a key from a vault after a loss.
- A key that nobody would hold, with no `--out`, is refused.

### The public half of a team

A team's key has a public half too. It is worked out from the key (`team_pair` of the category `protection`) and
written into `_desc.yaml` when the key is made. It is no secret: with it anyone seals a file **for** the team
(`cx protection encode <file> --for=<team key>`) without holding the key, and only who holds the key opens it.

```
cx protection.key team example-team-key --public                        print it (also in: status <team key>)
cx protection.key team "example-team-key,<UID>" --public=<that line>    on another machine: the team by its public half
```

- **`--public` alone**, with a team's key that is here, prints the half. A key made by cMeta 0.46 or 0.47 has none
  written down: a holder then opens the key once (`--identity`, the passphrase as everywhere) and the half is
  written into the description. Until then nothing is sealed for that team.
- **`--public=<half>`** with a new name makes no key. The artifact keeps the public half of a team whose key is
  elsewhere: enough to seal for it, on a laptop or on the machine of an import. Named with the team key's own
  `alias,UID` it is the same artifact name everywhere; under another name the team is still found, by the
  fingerprint of its public half.
- Someone who can write into the repository of the keys could put another public half in a team's place; files
  would then be sealed for the wrong key. The fingerprint that `status` prints is what a team's members compare.

## Give and take

```
cx protection.key give example-team-key colleague-key --identity=my-key
cx protection.key take example-team-key colleague-key
```

- **`give`** opens the key with the giver's own key and seals a copy for the new holder. The new holder is asked
  nothing and nothing is sent to anyone.
- **`take`** deletes a holder's copy. It needs no key. The last copy is not taken without `--force`.
- What a person opened before, they may have kept; and an older copy of the artifact still holds their copy.
  Where that matters, the team gets a new key and its files are sealed again (a later piece).

## Who I am

A command that opens a team's key is told which person's key opens it, in this order:

1. `--identity=<person key>`;
2. the environment variable `CMETA_PROTECTION_IDENTITY`;
3. the key `protection_identity` of the default config.

The third one is the usual way, set once per machine:

```
cx protection.key identity my-key        this key is me on this machine (person ... --default does the same at creation)
cx protection.key identity               who am I here, and where is that said
```

Nothing is guessed. With none of the three, the command stops and lists the person's keys whose private half is
on this machine. Only a key whose private half is here can be made the identity.

The same three say for whom `cx protection encode <file>` seals when no key is named at all: for my own key,
with a warning that names it (the README of `protection`, "No key named") - unless this machine says a key to
lock for (the next section). With none of them, that command asks a key at the console as before.

## The key to lock for

Who I am opens things. A file sealed with no key named may be meant for another key: a team's key held by my own
key and a recovery key kept elsewhere, so that a backup opens with either. The key to lock for says it, apart from
who I am:

```
cx protection.key lock_for example-team-key      with no key named, files are sealed FOR this key on this machine
cx protection.key lock_for                       which key that is, and where that is said
cx protection.key lock_for --unset               none: files are sealed for who I am again
```

- It is the key `protection_lock_for` of the default config, written as `alias,UID` (the same as `cx config set
  default --meta.protection_lock_for=<key>`; `cx config unset default --meta.protection_lock_for` removes it).
  `status` shows it under `Lock for:`, and its answer holds `lock_for`, `lock_for_from` and - for a key renamed
  since - `lock_for_now`. Without it nothing is shown and everything is as before.
- **A person's key or a team's key**, also one whose private half or key is elsewhere: only its public half
  seals. A team's key without a recorded public half (made by cMeta 0.46 or 0.47) can be named: the task
  `lock-file` of cMeta AOps locks for its holders, and `cx protection encode` refuses it with the line that records
  the half (`cx protection.key team <key> --public`).
- **Who reads it:** `cx protection encode <file>` and the task `lock-file` when no key is named. `--for`, `--key`,
  a key file, the variable `CMETA_PROTECTION_KEY`, `--key_typed`, `--place` and `--identity` on the command come
  first; then the key to lock for; then who I am (the variable `CMETA_PROTECTION_IDENTITY`, `protection_identity`).
  The warning line says which: `(the key to lock for on this machine, said by the key protection_lock_for of the
  default config)`.
- **Found by its UID.** A key renamed since (`cx protection.key mv`) is still the key to lock for, under its name of
  today ("recorded there as" the name said); another key that took its old alias is not.
- **Never guessed, never replaced.** A name that is no key here is refused by `lock_for <key>`. A key said before
  and gone since is shown as "NOT a key of this machine", and a command with no key named then seals nothing and
  says so - it does not seal for who I am instead.

## The passphrase

In this order: `--passphrase_file=<file>` (its first line), the environment variable
`CMETA_PROTECTION_PASSPHRASE` (`--passphrase_env=<NAME>` names another one), a hidden prompt at the console. It
is never a word of the command line. A command started with its input closed does not wait for a passphrase: it
says how to give one.

- **A typed passphrase gets three tries.** One typed at the console that does not open the key is asked again,
  three times in all by default; `--repeat=<n>` sets how many (`open`, `give`, `person`; `cx protection decode` and
  `encode --key`; the task `lock-file` of cMeta AOps). A new one refused there - the two differ, too short - is
  asked again the same way. A passphrase from a file or a variable is tried once: it would say the same again.
- **Every letter typed counts, `à` too.** On Windows cMeta 0.43 until 2026-12-15 read the console with `msvcrt.getwch()`,
  which gives `à` (the key "0" of a French keyboard) with the code of an arrow key's first half: `à` was left out
  together with the key typed after it. The console's key events are read since. A key made then with an `à` in its
  passphrase still opens with what is typed today: the passphrase is also tried as it was kept then, and a warning
  says so.

## From code

`status` answers with a row per key (`keys`). A person's row says how the private half is kept **on this machine**
in words for a person (`private`) and as a field for code, `private_sealed`: `none` (a plain file: the key opens
with no passphrase), `passphrase`, or nothing when the private half is not here. Code reads the field, never the
words.

A key never leaves in an answer, so an answer can be printed, logged or sent anywhere. Code of the same process
hands over a dictionary and finds the key in it:

```python
got = {}
r = cm.access({'category': 'protection.key,26da69567c10456c', 'command': 'open', 'arg1': 'my-key',
               'passphrase_file': phrase_file, 'into': got, 'con': False})
# got['private'] is the private half; the same dictionary opens each team's key with no passphrase again:
r = cm.access({'category': 'protection.key,26da69567c10456c', 'command': 'open', 'arg1': 'example-team-key',
               'identity': 'my-key', 'into': got, 'con': False})
# got['key'] is the team's key; r holds its fingerprint only
```

## What is refused

Another passphrase; a person who holds no copy; a private half that is not the other half of the public one; a
copy that was changed; a copy of another key put in a holder's place (the fingerprints differ); a new passphrase
of fewer than 8 characters, or of spaces alone; a team's key nobody would hold; a recovery copy inside a repository
or in a folder that is not there; the last copy, without `--force`; a public half that is not 32 bytes; `--public`
together with what makes a key.

## Not there yet

A new key for a team with its files sealed again; a holder's copy carried to another machine; a repository whose
files the engine seals and opens by itself (the block `protected:` of `_cmr.yaml`); a timed unlock; anything on a
page. Two `give` on one key at the same moment are not kept apart yet: the second may write the list of holders
without the first one's entry (that person's copy is there and unused; `give` again puts the entry back).
