# Protected files and keys

A sensitivity label says who may read a repository **through a server** ([sensitivity.md](sensitivity.md)). It does
nothing for a copy of the files: a backup, a clone, a synced folder or a disk snapshot is readable by whoever
holds it. Protection is the other half. A file is **sealed with a key**, and a copy without the key is unreadable
bytes.

This page is the workflow: your own key, a team's key, giving it to a colleague, sealing and opening files. Two
categories of the engine do the work: `protection` (files) and `protection.key` (keys, kept as artifacts).

Available since cMeta 0.46.0.

---

## 1. Install what it needs

Sealing needs libsodium, which nothing else in cMeta needs. The extra `secure` brings it:

```bash
uv tool install --with pip "cmeta[server,secure]"            # a new installation
uv tool install --force --with pip "cmeta[server,secure]"    # add it to an installation made with uv tool
pip install "cmeta[secure]"                                  # in a virtual environment

cx protection check          # which libsodium this Python reaches, or what gives one on this system
```

Without the extra, the system's own libsodium is used when there is one; `cx protection check` prints the line
for your system. Without any libsodium, cMeta works as before and only sealed files stay closed.

## 2. Your own key, once per machine

```bash
cx protection.key person my-key --who="My Name" --default
```

- It makes a **pair of halves**. The public half is no secret: anyone uses it to seal something *for* you. The
  private half opens what was sealed for you.
- The private half is sealed by a **passphrase**, asked twice. Nobody can recover a forgotten one: you then make
  a new key and are given your teams' keys again.
- `--default` says "this key is me on this machine", so later commands ask for no identity.
  `cx protection.key identity` shows who you are here; `cx protection.key identity <key>` changes it.
- On a machine of your own, `--no_passphrase` keeps the private half as a plain file, as an ssh key without a
  passphrase is: nothing is ever asked. Keep such a key in a repository that is copied nowhere (the default,
  `local`, is the machine's own).

The key is an artifact: `protection.key::my-key`, with `_desc.yaml` (the public half) and `private.locked`
(or `private.open`).

## 3. A team's key

```bash
cx protection.key team example-team-key --holders+=my-key --team="An example team" --out=example-team.key
```

- It is a **generated key** that is written nowhere in clear. The artifact keeps its fingerprint and one copy
  per holder, each sealed for that holder's public half.
- `--out` also writes the key into a new file. Put that line into your organisation's password vault and delete
  the file: it is the **recovery copy**, and it opens the team's files without any person's key. Without `--out`
  the command asks you for the file when you type it at a console (Enter alone: none is written). Name a file
  outside every repository: a place inside one is refused, since the key would be copied and synced with it.
- A key that nobody would hold, with no `--out`, is refused.

## 4. Seal and open files

```bash
cx protection encode report.pdf --key=example-team-key        # makes report.pdf.fpk; report.pdf stays
cx protection decode report.pdf.fpk --key=example-team-key    # makes report.pdf again
cx protection info report.pdf.fpk                             # what the sealed file says of itself; no key
```

- A sealed file is the content plus 89 bytes, named `<file>.fpk` (file protection by key). Any size goes through
  one chunk at a time.
- `--key=<team key>` opens the team's key with your own key and asks your passphrase. With the recovery copy
  instead: `--key_file=<file>`.
- A wrong key, a changed byte or a cut file is refused, and a refusal leaves what was there as it was.
- `--place=<text>` binds a sealed file to a text, for example an artifact's UID and the file's path: it then
  opens only where the same text is given, so one sealed file cannot be put in the place of another.

## 5. A colleague joins, a colleague leaves

A colleague makes their own key on their machine (step 2) and sends you its **public half**, the line `public:`
of `cx protection.key status <their key>`. It is no secret.

```bash
cx protection.key person colleague-key --who="A Colleague" --public=<their public half>
cx protection.key give example-team-key colleague-key          # asks YOUR passphrase; nothing is asked of them
cx protection.key take example-team-key colleague-key          # their copy is deleted
```

- `give` needs someone who holds the key. `take` needs no key; the last copy is not taken without `--force`.
- What a person opened before, they may have kept, and an older copy of the key artifact still holds their
  copy. Where that matters, the team gets a new key and its files are sealed again.

## 6. What a command never does

- **It never prints a key that is kept.** `open` and `status` show fingerprints. A program of the same process
  hands over a dictionary and finds the key in it (the README of `protection.key`). The one key ever printed is a
  new one: `cx protection newkey` without `--out` prints the key it has just made, for a password manager.
- **It never takes a key or a passphrase from the command line.** They come from a file, from a variable
  (`CMETA_PROTECTION_KEY`, `CMETA_PROTECTION_PASSPHRASE`) or from a hidden prompt.
- **It never guesses who you are.** `--identity`, the variable `CMETA_PROTECTION_IDENTITY` or the default config
  says it; else the command stops and lists the keys to choose from.

## 7. What protection does not do

- It protects **copies**. On the machine that opens a file, the content is readable by whoever controls that
  machine at that moment.
- The names of artifacts, their UIDs and tags are not sealed: only files are.
- Not there yet: a repository whose files the engine seals and opens by itself, a new key for a team with its
  files sealed again in one command, and carrying your copy of a team's key to another machine.

## 8. Check a machine

```bash
cx protection selftest          # sealed files: sizes, refusals, both ways to libsodium
cx protection.key selftest      # keys: persons, a team, give and take, in a throwaway cMeta home
```

Both use throwaway keys and remove what they made.

---

The two categories have their own pages: [`protection`](../cmeta/internal-repo/category/protection/README.md)
(the form of a sealed file, byte by byte) and
[`protection.key`](../cmeta/internal-repo/category/protection.key/README.md) (the artifacts, from code).
