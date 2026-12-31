cmeta.exchange module
=====================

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

Classes
-------

.. autoclass:: cmeta.exchange.Entries
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: cmeta.exchange.Keep
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: cmeta.exchange.Plan
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: cmeta.exchange.SealedLists
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: cmeta.exchange.Side
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: cmeta.exchange.Step
   :members:
   :undoc-members:
   :show-inheritance:

Functions
---------

.. autofunction:: cmeta.exchange.entries

.. autofunction:: cmeta.exchange.exchange

.. autofunction:: cmeta.exchange.name_fault

.. autofunction:: cmeta.exchange.open_list

Exceptions
----------

.. autoexception:: cmeta.exchange.Refused

Constants
---------

.. autodata:: cmeta.exchange.CLOSE_IT

.. autodata:: cmeta.exchange.COPY_ANEW

.. autodata:: cmeta.exchange.DESCRIPTOR

.. autodata:: cmeta.exchange.FIRST

.. autodata:: cmeta.exchange.FORMAT

.. autodata:: cmeta.exchange.HERE

.. autodata:: cmeta.exchange.KEEP_ALIAS

.. autodata:: cmeta.exchange.LIST_FILE

.. autodata:: cmeta.exchange.MOST_SAID

.. autodata:: cmeta.exchange.ONE_STATE

.. autodata:: cmeta.exchange.SAYS

.. autodata:: cmeta.exchange.SEALED_TOO

.. autodata:: cmeta.exchange.STAGE

.. autodata:: cmeta.exchange.THERE

.. autodata:: cmeta.exchange.TO_SETTLE

.. autodata:: cmeta.exchange.VERSIONS

.. autodata:: cmeta.exchange.WHAT_DIFFERS
