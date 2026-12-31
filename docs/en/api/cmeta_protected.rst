cmeta.protected module
======================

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

Classes
-------

.. autoclass:: cmeta.protected.VouchedCode
   :members:
   :undoc-members:
   :show-inheritance:

Functions
---------

.. autofunction:: cmeta.protected.P

.. autofunction:: cmeta.protected.any_strict

.. autofunction:: cmeta.protected.as_at

.. autofunction:: cmeta.protected.cannot_open_at

.. autofunction:: cmeta.protected.carry

.. autofunction:: cmeta.protected.check_pin

.. autofunction:: cmeta.protected.ck_day

.. autofunction:: cmeta.protected.ck_file

.. autofunction:: cmeta.protected.ck_folder

.. autofunction:: cmeta.protected.ck_forget

.. autofunction:: cmeta.protected.ck_memory

.. autofunction:: cmeta.protected.ck_say

.. autofunction:: cmeta.protected.ck_word

.. autofunction:: cmeta.protected.ck_write

.. autofunction:: cmeta.protected.clear_meta

.. autofunction:: cmeta.protected.clear_meta_on_disk

.. autofunction:: cmeta.protected.code_at

.. autofunction:: cmeta.protected.code_entries

.. autofunction:: cmeta.protected.code_files

.. autofunction:: cmeta.protected.code_in_time

.. autofunction:: cmeta.protected.code_reader

.. autofunction:: cmeta.protected.code_vouched

.. autofunction:: cmeta.protected.date_handed

.. autofunction:: cmeta.protected.delete_turn

.. autofunction:: cmeta.protected.digits_of

.. autofunction:: cmeta.protected.does_not_open_at

.. autofunction:: cmeta.protected.enter

.. autofunction:: cmeta.protected.entries

.. autofunction:: cmeta.protected.entry_of

.. autofunction:: cmeta.protected.exists

.. autofunction:: cmeta.protected.find_record

.. autofunction:: cmeta.protected.fingerprint

.. autofunction:: cmeta.protected.folder_in_list

.. autofunction:: cmeta.protected.folders_registered_as

.. autofunction:: cmeta.protected.forget

.. autofunction:: cmeta.protected.forget_list_number

.. autofunction:: cmeta.protected.forget_machine_keys

.. autofunction:: cmeta.protected.forget_protected

.. autofunction:: cmeta.protected.getmtime

.. autofunction:: cmeta.protected.getsize

.. autofunction:: cmeta.protected.git_attributes

.. autofunction:: cmeta.protected.glob

.. autofunction:: cmeta.protected.gone_said

.. autofunction:: cmeta.protected.handed

.. autofunction:: cmeta.protected.handed_a_key_of

.. autofunction:: cmeta.protected.home_at

.. autofunction:: cmeta.protected.home_of

.. autofunction:: cmeta.protected.how_known

.. autofunction:: cmeta.protected.in_code_folder

.. autofunction:: cmeta.protected.in_outermost

.. autofunction:: cmeta.protected.index_not_clear

.. autofunction:: cmeta.protected.index_run_noted

.. autofunction:: cmeta.protected.index_with_what_opens_now

.. autofunction:: cmeta.protected.indexed_while_opening

.. autofunction:: cmeta.protected.isfile

.. autofunction:: cmeta.protected.keep_known

.. autofunction:: cmeta.protected.keep_list_numbers

.. autofunction:: cmeta.protected.keep_machine_note

.. autofunction:: cmeta.protected.keep_new_key

.. autofunction:: cmeta.protected.keep_protected

.. autofunction:: cmeta.protected.kept_at

.. autofunction:: cmeta.protected.kept_in_line

.. autofunction:: cmeta.protected.key_file_mark

.. autofunction:: cmeta.protected.key_file_readers

.. autofunction:: cmeta.protected.key_in_file

.. autofunction:: cmeta.protected.key_of

.. autofunction:: cmeta.protected.key_of_before_said

.. autofunction:: cmeta.protected.key_said

.. autofunction:: cmeta.protected.keys

.. autofunction:: cmeta.protected.keys_as_text

.. autofunction:: cmeta.protected.keys_handed

.. autofunction:: cmeta.protected.known

.. autofunction:: cmeta.protected.known_at

.. autofunction:: cmeta.protected.known_key

.. autofunction:: cmeta.protected.known_uid

.. autofunction:: cmeta.protected.leave

.. autofunction:: cmeta.protected.lines_naming

.. autofunction:: cmeta.protected.list_for_writer

.. autofunction:: cmeta.protected.list_look

.. autofunction:: cmeta.protected.list_mark

.. autofunction:: cmeta.protected.list_of

.. autofunction:: cmeta.protected.listdir

.. autofunction:: cmeta.protected.load

.. autofunction:: cmeta.protected.locked_uids

.. autofunction:: cmeta.protected.look_over

.. autofunction:: cmeta.protected.machine_asked

.. autofunction:: cmeta.protected.machine_keys

.. autofunction:: cmeta.protected.machine_memory

.. autofunction:: cmeta.protected.machine_note

.. autofunction:: cmeta.protected.mark_changes

.. autofunction:: cmeta.protected.mark_kept

.. autofunction:: cmeta.protected.may_run

.. autofunction:: cmeta.protected.may_wait

.. autofunction:: cmeta.protected.memory_fault

.. autofunction:: cmeta.protected.memory_now

.. autofunction:: cmeta.protected.moment

.. autofunction:: cmeta.protected.moments

.. autofunction:: cmeta.protected.move_refused

.. autofunction:: cmeta.protected.move_turns

.. autofunction:: cmeta.protected.moved

.. autofunction:: cmeta.protected.norm_date

.. autofunction:: cmeta.protected.not_as_registered

.. autofunction:: cmeta.protected.not_as_registered_at

.. autofunction:: cmeta.protected.not_vouched

.. autofunction:: cmeta.protected.note_is_for

.. autofunction:: cmeta.protected.note_name

.. autofunction:: cmeta.protected.note_names_a_list

.. autofunction:: cmeta.protected.number_kept

.. autofunction:: cmeta.protected.number_of_this_machine

.. autofunction:: cmeta.protected.numbers_to_keep

.. autofunction:: cmeta.protected.odd_lines

.. autofunction:: cmeta.protected.of_the_machine

.. autofunction:: cmeta.protected.older_list

.. autofunction:: cmeta.protected.older_said

.. autofunction:: cmeta.protected.one_pass

.. autofunction:: cmeta.protected.open

.. autofunction:: cmeta.protected.open_key_file_with_team

.. autofunction:: cmeta.protected.open_of

.. autofunction:: cmeta.protected.open_roots

.. autofunction:: cmeta.protected.open_uids

.. autofunction:: cmeta.protected.open_values

.. autofunction:: cmeta.protected.opened_by_this_command

.. autofunction:: cmeta.protected.opening

.. autofunction:: cmeta.protected.opens_now

.. autofunction:: cmeta.protected.other_than_registered

.. autofunction:: cmeta.protected.outermost

.. autofunction:: cmeta.protected.pin_of

.. autofunction:: cmeta.protected.place_of

.. autofunction:: cmeta.protected.plan

.. autofunction:: cmeta.protected.put_machine_note_back

.. autofunction:: cmeta.protected.read_bytes

.. autofunction:: cmeta.protected.read_elsewhere

.. autofunction:: cmeta.protected.read_text

.. autofunction:: cmeta.protected.readers_differ

.. autofunction:: cmeta.protected.record_id

.. autofunction:: cmeta.protected.records

.. autofunction:: cmeta.protected.refresh

.. autofunction:: cmeta.protected.registered_as

.. autofunction:: cmeta.protected.rekey_begin

.. autofunction:: cmeta.protected.rekey_finish

.. autofunction:: cmeta.protected.rekey_flip

.. autofunction:: cmeta.protected.rekey_leftovers

.. autofunction:: cmeta.protected.rekey_plan

.. autofunction:: cmeta.protected.rekey_said

.. autofunction:: cmeta.protected.rekey_stage

.. autofunction:: cmeta.protected.rekey_state

.. autofunction:: cmeta.protected.rekey_swept

.. autofunction:: cmeta.protected.rekey_undo

.. autofunction:: cmeta.protected.remember_opened

.. autofunction:: cmeta.protected.remembering

.. autofunction:: cmeta.protected.resealed_code

.. autofunction:: cmeta.protected.row_of

.. autofunction:: cmeta.protected.rows

.. autofunction:: cmeta.protected.run_day

.. autofunction:: cmeta.protected.run_known

.. autofunction:: cmeta.protected.run_moment

.. autofunction:: cmeta.protected.run_today

.. autofunction:: cmeta.protected.said_of_copy

.. autofunction:: cmeta.protected.say_no_sodium

.. autofunction:: cmeta.protected.say_open

.. autofunction:: cmeta.protected.scandir

.. autofunction:: cmeta.protected.seal_repository

.. autofunction:: cmeta.protected.sealed_list

.. autofunction:: cmeta.protected.sealed_write

.. autofunction:: cmeta.protected.seen_number

.. autofunction:: cmeta.protected.set_date

.. autofunction:: cmeta.protected.set_handed

.. autofunction:: cmeta.protected.set_keys

.. autofunction:: cmeta.protected.set_known

.. autofunction:: cmeta.protected.set_moment

.. autofunction:: cmeta.protected.set_open

.. autofunction:: cmeta.protected.set_today

.. autofunction:: cmeta.protected.set_typed

.. autofunction:: cmeta.protected.snapshots

.. autofunction:: cmeta.protected.sodium

.. autofunction:: cmeta.protected.sodium_ok

.. autofunction:: cmeta.protected.stat

.. autofunction:: cmeta.protected.state

.. autofunction:: cmeta.protected.status

.. autofunction:: cmeta.protected.stays_locked_at

.. autofunction:: cmeta.protected.strict

.. autofunction:: cmeta.protected.subdir_in_list

.. autofunction:: cmeta.protected.subdir_word

.. autofunction:: cmeta.protected.suspend

.. autofunction:: cmeta.protected.take_new_pin

.. autofunction:: cmeta.protected.timeline

.. autofunction:: cmeta.protected.today

.. autofunction:: cmeta.protected.turn

.. autofunction:: cmeta.protected.typed_after

.. autofunction:: cmeta.protected.typed_here

.. autofunction:: cmeta.protected.unlisted

.. autofunction:: cmeta.protected.unseal_repository

.. autofunction:: cmeta.protected.valid_keys

.. autofunction:: cmeta.protected.version_name

.. autofunction:: cmeta.protected.version_of

.. autofunction:: cmeta.protected.vouch_code

.. autofunction:: cmeta.protected.vouched_code_report

.. autofunction:: cmeta.protected.vouched_meta

.. autofunction:: cmeta.protected.walk

.. autofunction:: cmeta.protected.with_full_meta

.. autofunction:: cmeta.protected.with_time

.. autofunction:: cmeta.protected.write_key_file

.. autofunction:: cmeta.protected.write_meta

.. autofunction:: cmeta.protected.write_sealed

.. autofunction:: cmeta.protected.write_sealed_list

Exceptions
----------

.. autoexception:: cmeta.protected.Refused

.. autoexception:: cmeta.protected.Stopped

Constants
---------

.. autodata:: cmeta.protected.AS_AT

.. autodata:: cmeta.protected.AUTO_ENV

.. autodata:: cmeta.protected.BUSY_PATIENCE

.. autodata:: cmeta.protected.CACHE_LIMIT

.. autodata:: cmeta.protected.CK_MEMORY_AGE

.. autodata:: cmeta.protected.CK_MEMORY_BYTES

.. autodata:: cmeta.protected.CK_MEMORY_ENV

.. autodata:: cmeta.protected.CK_MEMORY_FILES

.. autodata:: cmeta.protected.CK_SAME_SECOND

.. autodata:: cmeta.protected.CLEAR_META

.. autodata:: cmeta.protected.CODE_FOLDER

.. autodata:: cmeta.protected.CODE_IN_TIME

.. autodata:: cmeta.protected.CODE_LIST

.. autodata:: cmeta.protected.DATE_WORD

.. autodata:: cmeta.protected.GIT_ATTRIBUTES

.. autodata:: cmeta.protected.GIT_LINE

.. autodata:: cmeta.protected.GONE

.. autodata:: cmeta.protected.KEPT

.. autodata:: cmeta.protected.KEY_FILE

.. autodata:: cmeta.protected.KEY_NAMES_NONE

.. autodata:: cmeta.protected.KEY_NAMES_NO_READERS

.. autodata:: cmeta.protected.KEY_OF_ANOTHER

.. autodata:: cmeta.protected.KEY_SAID

.. autodata:: cmeta.protected.KNOWN_AT

.. autodata:: cmeta.protected.KNOWN_KEY

.. autodata:: cmeta.protected.KNOWN_WORD

.. autodata:: cmeta.protected.LIST_FILE

.. autodata:: cmeta.protected.LIST_FORMAT

.. autodata:: cmeta.protected.LIST_LOCK

.. autodata:: cmeta.protected.LIST_NUMBER

.. autodata:: cmeta.protected.LIST_PLACE

.. autodata:: cmeta.protected.LIST_UNREAD

.. autodata:: cmeta.protected.LOOKS

.. autodata:: cmeta.protected.MARKS

.. autodata:: cmeta.protected.MARK_WORDS

.. autodata:: cmeta.protected.META_NAMES

.. autodata:: cmeta.protected.META_SEALED

.. autodata:: cmeta.protected.MOVE_NO_LIST

.. autodata:: cmeta.protected.NEW_KEY

.. autodata:: cmeta.protected.NOTE

.. autodata:: cmeta.protected.NOTE_HOURS

.. autodata:: cmeta.protected.NOTE_NO_LIST

.. autodata:: cmeta.protected.NOTHING

.. autodata:: cmeta.protected.NOT_ON_A_COMMAND_LINE

.. autodata:: cmeta.protected.NOW

.. autodata:: cmeta.protected.NUMBERS_LOCK

.. autodata:: cmeta.protected.PINS

.. autodata:: cmeta.protected.REFRESH

.. autodata:: cmeta.protected.REKEY_BEFORE

.. autodata:: cmeta.protected.REKEY_FOLDER

.. autodata:: cmeta.protected.REKEY_FORMAT

.. autodata:: cmeta.protected.REKEY_LOOKS

.. autodata:: cmeta.protected.REKEY_PATIENCE

.. autodata:: cmeta.protected.REKEY_PLAN

.. autodata:: cmeta.protected.SAID

.. autodata:: cmeta.protected.SUFFIX

.. autodata:: cmeta.protected.TWICE

.. autodata:: cmeta.protected.UNREAD_MOMENT

.. autodata:: cmeta.protected.VERSIONS

.. autodata:: cmeta.protected.WORD

.. autodata:: cmeta.protected.YOUNG
