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

## 5. Seal for a key, with nothing secret at hand

Step 4 opens the team's key to seal: a holder must be there and type a passphrase. Sealing **for** a key needs
neither. The public half is enough - of a person, or of a team:

```bash
cx protection encode report.pdf --for=example-team-key        # no passphrase: makes report.pdf.fpk for the team
cx protection encode report.pdf --for=example-team-key --for+=colleague-key      # for a team and a person
cx protection info report.pdf.fpk                             # for whom it is sealed; no key
cx protection decode report.pdf.fpk                           # by you: asks your passphrase
```

- The file gets a key of its own; that key is kept inside the sealed file, once per reader, sealed for the
  reader's public half. The readers are named in the file (`info` lists them).
- It opens for the person whose key was named, and for **whoever holds a copy of the team's key** that was named -
  also a colleague who joined after the file was sealed (step 6). `decode` works out which of your keys opens
  it; when none does, it says which keys do, before it asks for anything.
- The recovery copy of the team's key opens it too: `cx protection decode report.pdf.fpk --key_file=<file>`.
- This is how an import or a scheduled job writes sealed files: it holds no key and types no passphrase, and
  after the run that machine cannot read what it wrote.
- **With no key named at all**, `cx protection encode report.pdf` seals for **your own key** - who you are on this
  machine (step 2: `--default`, or `cx protection.key identity <key>`) - and a warning line names that key. It
  opens with `cx protection decode report.pdf.fpk`. On a machine where nothing says who you are, the command asks
  for a key as before; `--key_typed` asks for one in any case.
- **A key to lock for, apart from who you are.** `cx protection.key lock_for example-team-key` makes a file with no
  key named sealed for that key instead - a person's or a team's key, for example a team's key held by your own key
  and a recovery key, so that what you seal opens with either. `cx protection.key lock_for` shows it, `--unset`
  removes it; `--identity` on a command still comes first. The task `lock-file` of cMeta AOps (`cxt lock-file`)
  follows it too.

**A machine that only seals** keeps the team's public half and nothing else:

```bash
cx protection.key team example-team-key --public              # where the team's key is: prints its public half
cx protection.key team "example-team-key,<UID>" --public=<that line>      # on the other machine
cx protection encode report.pdf --for=example-team-key        # there: sealed for the team; it cannot open it
```

A team's key made by cMeta 0.46 or 0.47 has no public half written down. `cx protection.key team <team key>
--public` records it once (a holder opens the key for that); until then `--for=<that key>` is refused with this
line.

**A machine that opens by itself** - a server that needs a password at night, with nobody to type a passphrase -
has a key of its own: a person's key whose private half is kept there **without a passphrase**, in a repository
that no backup or sync copies. A secret is sealed for that key and for a key of yours, and no plain file is kept:

```bash
cx repo create machine-keys                                   # on the machine: a repository that is copied nowhere
cx protection.key person machine-keys:vm1-key --no_passphrase --who="this machine"
cx protection encode password.txt mailbox.fpk --for=vm1-key --for+=example-team-key
cx protection open mailbox.fpk --unattended                   # does it open here by itself? yes or why not; nothing is shown
rm password.txt                                               # encode leaves the file it sealed: remove it once that says yes
```

- `cx protection open <sealed file>` says whether a file sealed for keys opens here. It makes no file and shows
  nothing of the content. A program of the same process hands over a dictionary and finds the content in it
  (the README of `protection`): the cserver app reads its SMTP password so (`login_smtp_password_file`,
  [using-cmeta.md](using-cmeta.md) §8.2.1).
- `--unattended` opens it with a key of this machine that is kept without a passphrase **and that the file
  names**. Nothing is asked, at a console too, and no passphrase is taken from a file or a variable. A file that
  names no such key is refused, with the keys it is sealed for. A team's key opens nothing by itself.
- Whoever holds a copy of the sealed file **and** of the machine's key holds the secret: that is why the key
  lives in a repository of its own. The other key is the way back, with your passphrase, on any machine: `cx
  protection decode mailbox.fpk <a private file>`.
- A second machine opens the same file once the file is sealed for its key too. Its **public half** is enough
  for that (step 6: `cx protection.key person vm2-key --public=<its public half>`), then `--for+=vm2-key`.

## 6. A colleague joins, a colleague leaves

A colleague makes their own key on their machine (step 2) and sends you its **public half**, the line `public:`
of `cx protection.key status <their key>`. It is no secret.

```bash
cx protection.key person colleague-key --who="A Colleague" --public=<their public half>
cx protection.key give example-team-key colleague-key          # asks YOUR passphrase; nothing is asked of them
cx protection.key take example-team-key colleague-key          # their copy is deleted
```

- `give` needs someone who holds the key. `take` needs no key; the last copy is not taken without `--force`.
- What a person opened before, they may have kept, and an older copy of the key artifact still holds their
  copy. Where that matters, the team gets a new key (step 3) and its files are sealed again: for the protected
  repositories of a cMeta home that is one command, `cx protection rekey_all <the team's key> --instead=<the new one>`
  ([protected-repositories.md](protected-repositories.md), section 6).

## 7. What a command never does

- **It never prints a key that is kept.** `open` and `status` show fingerprints. A program of the same process
  hands over a dictionary and finds the key in it (the README of `protection.key`). The one key ever printed is a
  new one: `cx protection newkey` without `--out` prints the key it has just made, for a password manager.
- **It never takes a key or a passphrase from the command line.** They come from a file, from a variable
  (`CMETA_PROTECTION_KEY`, `CMETA_PROTECTION_PASSPHRASE`) or from a hidden prompt.
- **It never guesses who you are.** `--identity`, the variable `CMETA_PROTECTION_IDENTITY` or the default config
  says it; else the command stops and lists the keys to choose from.
- **It never asks where it was told to open by itself.** `cx protection open --unattended` tries only keys kept
  without a passphrase; with none it stops and names the keys the file is sealed for.

## 8. What protection does not do

- It protects **copies**. On the machine that opens a file, the content is readable by whoever controls that
  machine at that moment.
- The names of artifacts, their UIDs and tags are not sealed: only files are.
- A file sealed for keys says for whom it is sealed, not who sealed it: anyone who knows a public half can seal
  a file for it.
- A whole repository that the engine seals and opens by itself has its own page:
  [protected-repositories.md](protected-repositories.md).
- Not there yet: an artifact sealed with a key of its own, single files sealed for a team (section 5) sealed again for
  its new key in one command, and carrying your copy of a team's key to another machine.

## 9. Check a machine

```bash
cx protection selftest          # sealed files: sizes, refusals, both ways to libsodium
cx protection.key selftest      # keys: persons, a team, give and take, files sealed for keys, in a throwaway cMeta home
```

Both use throwaway keys and remove what they made.

---

The two categories have their own pages: [`protection`](../cmeta/internal-repo/category/protection/README.md)
(the form of a sealed file, byte by byte) and
[`protection.key`](../cmeta/internal-repo/category/protection.key/README.md) (the artifacts, from code).
