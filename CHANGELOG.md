# Changelog

All notable changes to cMeta are documented here, newest first.

## DEV VERSION (0.51.0.1)
- **The knowledge browser shows what a sealed artifact declares.** In a protected repository the `_desc` of an artifact is
  sealed. A reader who holds the key found the artifact and saw it in the graph, but its page in `/browse` showed no
  description, no connections and no uses. They are shown now, opened in memory for that call and kept nowhere; without the
  key nothing changes. Tests: `tests/internal_repo_tests/test_cserver_browse_protected.py`.

## 0.51.0
- **Several people may write about one artifact, and nothing stops.** Dated records (`ck/`) are read variable by
  variable: two people who wrote different ones are put together. Where both wrote about the same one and neither had
  seen the other's value, both are kept, the later one is used, and every command that computes with it says so (a
  warning on the console, `open_values` in the answer, `open` in the answer of `ck`). A person decides when they like:
  `cx <category> ck_open` lists what waits, `ck_mark --id=<id> --right`, `--wrong` or `--undecided` says the word - as
  a new entry; nothing is written over. What a person writes with `ck_add` or `ck_fix` carries who (`by`, or the new
  key `person` of the default config), when (`at`, with the time zone), which values stood there (`saw`) and which
  words about them (`knew`). Records without them (imports, files written by hand) are read as before. A word takes the
  place of the words that its writer knew, and all that are left count together: words that contradict each other
  decide nothing, and the question stays. Two things are new for existing data: copies of one day of a whole dictionary
  are put together, variable by variable (before, the last entry of the day stood for the whole); and where people
  wrote into an artifact, a read that names no day is as of today and does not use a value before the day on which it
  begins (`start_date`) - where imports alone wrote, such a read takes everything that is there, as before. On Windows
  a file of an entry that another process puts in place at the same moment is waited for (before: `Permission denied`
  now and then when many wrote at once). New page: `docs/dated-records.md`. Tests:
  `tests/core_tests/test_ck_several_people.py`, `test_ck_people_at_the_edges.py`, `test_ck_several_people_commands.py`.
- **Two copies of one repository that both changed a file of a dated entry are read together.** Where `cx repo exchange`
  keeps such a file in two versions, a reader puts them together variable by variable: what one side changed counts, and
  only a variable that both sides changed is a question. `_versions.yaml` of the entry, written by the exchange alone, says
  which values somebody wrote over (12 digits of each, no value); where it is lost, a person is asked about more, and no
  value goes. Either of the two files may be deleted. Tests: `tests/core_tests/test_exchange_and_people.py`.
- **The knowledge browser shows the values that wait for a decision.** `/browse` says how many there are and how many are
  about a value of the person who looks, with the buttons "This one is right" and "This one is wrong", a reason and an
  undo; the page of an artifact shows its own. Each click writes one small entry (who, when, why); nothing is deleted. In a
  protected repository a person who holds the key decides too, and the word is written sealed. A
  host that signs its readers in says who the person is (`misc.person`, `<alias>,<UID>`), never the request. The first look
  over a home runs in the background; what it found is kept without values in `cache::cserver--browse`. Tests:
  `tests/internal_repo_tests/test_cserver_browse_decisions.py`.
- **A moment may name any time zone.** `--as_at` and `--known_at` take `2026-12-29T14:30+05:30`, `Z` or `-05:00`; a time
  without a zone is UTC, and one that could be read in two ways is refused. A time of day in `--as_at` counts for every
  command that reads dated records, in the commands that it calls too.
- **Dated records are read as of a moment, and as known at a moment.** `cx <category> ck` takes `--as_at` to the second
  and `--known_at` (what was written by then; `as_at`: what a read at that moment gave), `--explain`, `--timeline`,
  `--pin` and `--strict`; a value entered later with an earlier `start_date` counts for that earlier day, unless
  `--known_at` says otherwise. New commands write without writing over: `ck_add`, `ck_fix` (a past entry corrected by a
  new one), `ck_mark`. The outermost call of a run may name `known_at` as it names `as_at`. Tests: `test_ck_*.py`.
- **A clear Python file in an artifact of a sealed-only repository is not run.** Such a repository counts no clear file of
  an artifact, but the two loaders of code (`utils.sys.load_module`, and `select_artifact` with `load_api`) looked at the
  disk alone: a file `api_v1.py` that somebody with the right to write the folder put there was run by a holder of the
  key whose program loads the code of that artifact. Both ask now what the repository counts
  (`protected.may_run`): the file is not there, alone or beside a sealed one, also for a process that loaded the code
  before the repository was protected. Everywhere else code runs as before. Tests:
  `tests/core_tests/test_protected_artifact_code.py`.
- **The knowledge browser reads a view as at a day.** Where artifacts in view keep dated records
  (`ck/<YYYYMMDD>[-<tag>]/`), `/browse` has a slider over the days of those records and a date field (`as_at=` in the
  address, `--as_at` of `cx cserver.browse query`): Browse, Search and Graph show what was known on that day - an
  artifact from the first day of its dated records, or from the day it was created -, the detail and the page of an
  artifact (`cserver.cref`) its records up to it, with the copy of each file in force then. A home without dated
  records sees nothing new. **play** beside the slider lets the view grow from its first day to today - the Graph from
  one answer of the server, Browse and Search day by day. Tests:
  `tests/internal_repo_tests/test_cserver_browse_as_at.py`.
- **The Graph of the knowledge browser groups.** `group by` category, repository or tag (`group=` in the address) draws
  each group as one node with its count, a line between two groups with how many pairs of their artifacts connect; a
  click opens a group (`open=`): its artifacts are drawn. Also by the keys of the artifacts' own meta that
  `browse_group_keys` (or a host's call) names: `source, generator.method: made by` - and by sensitivity label, as the
  engine weighs it, where `browse_group_sensitivity` (or a host's call) switches it on; an artifact of a repository
  that declares none stands under `public (no label)`. The rarer switches of the Graph (cMeta, isolated, all names)
  stand behind **more**.
- **The Graph of the knowledge browser draws thousands of artifacts.** `all` beside `nodes` (`max_nodes=all`) draws
  every artifact that matches, up to 20,000 (before: 1,000 at most); 300 stays the number for who does not ask. More
  than a thousand are drawn on a canvas (`graph_large.js`, no library): each category a disc of its artifacts, the best
  connected in the middle, or - without categories - the connections as springs over a quadtree. Up to a thousand the
  graph is drawn as before. Tests: `tests/internal_repo_tests/test_cserver_browse_graph.py`.
- **Ways in: how people and programs reach the knowledge, around the Graph.** The switch `ways in` (`ways=1`) draws the
  pages of this server, the command line, Python, the JSON of the page and an AI agent that uses them on a ring around
  the artifacts, each joined to the categories it reads where that is known (`uses_categories`, or what
  `browse_ways_in` or a host's call names); where it is not, its card says so. A click tells what one is and opens it.
  `flow` (`flow=1`) lets small dots move from the artifacts to their categories and to the ways in, and along the
  connections with a direction - not where the system asks for less motion, nor while the tab is hidden.
- **Slides: views of the knowledge browser, one after the other.** An artifact may hold a list in its `_desc`
  (`slides: [{title, text, view: "<the words of an address of /browse>"}]`); its page offers to present them in the full
  window (`slides=<cRef>&slide=<n>`): the arrow keys and Page Up / Page Down turn them, Esc leaves. `This view as a
  slide: copy` gives the entry of the view on the screen.
- **Focus graph: one action wherever artifacts are listed or shown.** Above a list of `/browse`, in the detail and on the
  page of an artifact, **Focus graph** draws exactly those artifacts in the full window (`full=1`; Esc or Back returns);
  it takes the place of the links "graph" and "Focus the graph here". There - and on the Graph tab, in the place of
  "+ connected" - **show** chooses what stands around them (`around=`): only these, with what connects to them (of any
  category), or within the whole cloud, these lit and the rest pale. An address with `neighbors=1` still opens.

- **A category may keep its code in dated entries (`api_dated: yes`).** Beside the versions by date (`api_versions`),
  a category that says `api_dated: yes` in its `_cmeta` keeps its code as it keeps dated records:
  `ck/<YYYYMMDD>[-<tag>]/api/v<N>.py`, with the helper modules of that code in the same folder. The API version is
  chosen as before; the date of the run (`as_at` of the outermost call; today without one) then says which file of
  that version runs - the newest entry not later than it; before the first entry the folder `api`; where there is
  none, an error that names the first entry (later code is never run in its place). One process runs the code of
  several dates side by side; `self.code_entry` and `self.code_path` say the entry to the code, `--repro` keeps it
  (`api_code`). New commands of the category `category`: `code` (what is in force on a day) and `code_add` (a new
  entry, a copy of the code in force on its day; an entry is never written over, and one that would never run - of
  the entries of one day the name that sorts last is in force - is refused). The page that lists the web categories
  counts a page in an entry that has begun. A category that does not say the word is run exactly as before.
  Experimental, as `as_at`. Tests: `tests/core_tests/test_code_in_time.py`, `test_code_in_time_lives_on.py`;
  `docs/protected-repositories.md`, section 8.
- **A sealed-only repository may define categories: `cx protection vouch <repository>`.** A category definition is a
  clear file that no sealed list names, so a category that lies in a sealed-only repository was never found, and it
  still is not - until a holder of the key gives their word for the repository's code: `vouch` names every file under
  `category/` in the sealed list with the hash of its bytes (`--withdraw` takes the word back). For a call that holds
  the key such a category then counts as the list names it: its `_cmeta`, its API file, the helper modules that it
  imports and its dated entries are read through the list and run from the bytes that were compared (no compiled copy
  is read or written); a file that was changed is not run and the error names it, a file or a category that was put
  there is passed over, a file that is gone is not passed over for other code. A call without the key finds none of
  the repository's categories, as before. `status` with the key says `code_vouched` / `code_changed` /
  `code_not_named` / `code_gone` / `code_not_vouched`; a category or a dated entry that the engine's commands make
  there says `waits_for_vouch`. Nothing changes for a home without such a repository, and for every other repository.
  Tests: `tests/core_tests/test_protected_code_vouched.py`, `test_protected_code_vouched_lives_on.py`;
  `docs/protected-repositories.md`, section 4.
- **... and that code may be sealed: `cx protection vouch <repository> --sealed`.** Every Python file of the category
  definitions becomes a sealed file (its clear file and its compiled copies go), and a call that holds the key runs it
  from memory - helper modules, dated entries, `--help`, reload and the lines of errors included; nothing of it is
  written to a disk in clear. `--clear` (and `unprotect`) write it back; `cx category code_add` makes a sealed entry
  of a sealed one. The code of an artifact (`api_v<N>.py`) that is sealed is not run, as before. Tests:
  `tests/core_tests/test_protected_code_sealed.py`.

- **A new repository key: `cx protection rekey <repository>`.** `readers --remove` takes a reader off, but a reader who
  kept the repository key still opened what lies in the folder. `rekey` seals every file again under a NEW repository
  key, for the readers of today (`--remove`, `--add`) or those that `--for` names; the clear bytes of every file stay
  the same, and the key of before opens nothing that lies there afterwards. The files are sealed again beside those of
  before (the folder `.cmr-rekey`), the new key comes into force by one replace of the key file, and the files then go
  into their places: at every moment, and after a kill between any two files, every file opens for the readers. A
  second run goes on where the first was cut and says so, `--undo` takes back what is not in force yet, `status` says
  which key is in force (its number, since when, the first letters of its pin) and how many files wait. Every other
  writer of the engine is refused while a new key is being taken, and so is one that still holds the key of before
  after it (the key file says a fingerprint of the key in force, in clear; a key file without it - every one written
  before this - is asked nothing). The machine that took the key replaces its pin; another machine stays locked until
  its owner takes the new key there, by the line that `rekey` and `status --open` say: `cx protection take_key
  <repository> --pin=<its whole fingerprint>`. What a new key does not reach - copies, backups, a git history - is said
  by the command and in `docs/protected-repositories.md` (section 6). **`cx protection rekey_all <key>
  [--instead=<key>]`** does it for every protected repository of the home that a key reads, each asked: a person who
  leaves, a team that lost a member. Also: `readers --add / --remove` writes the key file only over the very file that
  it opened, inside the writers' turn; a sealing and a writing back of a protected repository that is not sealed-only
  take the writers' turn too; a key file that cannot be put in place leaves no temporary file. A repository that is not
  protected, and a home without one, are asked nothing more. Tests: `tests/core_tests/test_protected_rekey.py`,
  `test_protected_rekey_core.py`, `test_protected_rekey_cut.py`, `test_protected_rekey_all.py`.
- **Two copies of a repository exchange what each lacks, without git.** `cx repo exchange <repository> --with=<the
  folder of its other copy>` (`--dry_run` says what would move): a file that one side lacks is copied; a file that
  differs moves only where the lists of the two copies prove that one version follows the other, else it is a conflict
  that is said and left. Of a data file of a dated entry (`ck/<day>/`) that both sides changed both versions are kept, on
  both sides: one at its path, the other one beside it (`facts~20261230-161000-3f9a12bc45de.yaml`: the file, when it was
  written, 12 digits of its content), and `cx <category> ck <artifact>` says what differs. Where the two sides changed
  different values of the file nobody is asked: `_versions.yaml` of that entry says which values somebody wrote over.
  Removals are said, and move on a word (`--take_removals`). So does everything that is not
  known as plain data - programs, notebooks, pages with scripts, files that a tool goes by, lines that say what runs
  (`--take_code`). What is replaced or removed goes into a lasting artifact of the home first (`cmeta-exchange-kept`,
  category `result`). A protected repository travels sealed, by a machine that needs no key; a sealed-only one as a
  whole, or - where its key opens - with its two sealed lists made one, a holder's word for the code included; a
  repository that is taking a new key is refused. `cx repo entries <repository>` keeps the list that this goes by,
  `.cmeta-entries.jsonl` in the folder of each copy (every version of every file: hash, size, first seen, on which
  machine; `--check` names what changed behind its back). A home that uses neither is as before. New modules
  `cmeta/exchange.py`, `cmeta/exchange_data.py`; docs: `docs/using-cmeta.md` §7.12, `docs/protected-repositories.md`
  section 10. Tests: `tests/core_tests/test_exchange_*.py`.
- **GitHub's tests are a small second look; the whole suite runs on the maintainers' machines before a release**
  (`docs/releasing.md`), on Windows, macOS and Linux, the tests of protected repositories included. `test-core.yml`
  runs on Linux and Windows with Python 3.9 and 3.15 (before: nine jobs, three of them on macOS, for which GitHub
  often had no machine) and leaves out `tests/core_tests/test_protected_*`: they need libsodium, and took that run from
  about 35 minutes to about 2.5 hours where it is there. `test-protection.yml` runs those on Linux and Windows with
  PyNaCl (the extra `secure`, Python 3.14), on request.
  `test-core.yml` starts by itself for a pull request to `main`, with the test files shared out over four machines for
  each system and Python (`tests/share_out.py`): about a quarter of the time. Before a push the same tests run on the
  maintainers' machines as on a fresh one: a new container, or a new Python with an empty user folder.
- **`cx --version` says in one short line that the latest version could not be asked for.** Without a connection, or
  when the site does not answer, the whole error of the network library was printed. Now: `cMeta warning: the latest
  version of cMeta could not be asked for - use -v to see more info`; the reason is printed with `-v` (or
  `CMETA_VERBOSE`), and is in the answer (`last_cmeta_version_error`) and in the log as before. Tests:
  `tests/core_tests/test_version_when_the_site_is_down.py`.
- **A request to cMeta is a dictionary.** `access()` reads a mapping of another kind (`collections.UserDict`, a
  `ChainMap`, a class with `keys()`) as a dictionary, as before; anything else - a list, a text, `None`, a number, an
  object without `keys()` - is refused at once with one error (`a request to cMeta is a dictionary - this one is ...:
  nothing was done`), before any word of it is read: such a request would have run without the scope and the keys that
  it names, which are taken out of a dictionary alone (before, each kind failed further down with an error of its own,
  or ran). Tests: `tests/core_tests/test_request_is_a_dictionary.py`.
- **The knowledge browser (`cserver.browse`) follows a host's list of repositories.** A host that lets the page search
  only some repositories (or categories) for a viewer says them in the page's `misc` (`allowed: {repos: [...], cats:
  [...]}`, a list or a text with commas; the page's config `offered`): the picker offers those alone and says how many
  of them are ticked (`9 of 10`), the whole list stays out of the address, a choice is written by the names ticked,
  and a line under the bar names the repositories of the list that are not ticked, with **search all**. Before, the
  page wrote the host's list into its address, and a reload, a bookmark or a link kept that list: a repository the
  host added to it later (one unlocked later) was not searched there. Without that word the page is as before.
  Tests: `tests/internal_repo_tests/test_cserver_browse.py`.

## 0.50.0
- **`utils.sys.run`: a script for a person, and a shell instead of the commands.** `save_script` writes each variable
  with its value quoted for its shell (`set "K=V"` with `%` doubled in a .bat, `export K='V'` in a .sh): a value with a
  space, a quote, `& | < > ^ % $` or a backquote keeps its text (before: `set K=V`, and `"V"` on POSIX only for a
  space). `open_shell_instead` opens the shell INSTEAD of the commands (they are printed; its exit code is the
  returncode); `shell_prompt` marks the prompt of any shell it opens (cmd.exe `PROMPT`, bash and zsh after their own
  start-up files, else `PS1`) and sets `CMETA_SHELL`; `open_shell` and `open_shell_after` without it open the shell as
  before, and the docstring of `open_shell` says what it does (the shell BEFORE the command, which then runs). New
  helpers `script_env_line` and `open_interactive_shell`. Used by the task `cmd` of cmeta-aops for `--cmd_prepare` /
  `--cmd_shell`. Tests: `tests/core_tests/test_utils_sys_run_script_and_shell.py`.
- **Protected repositories: a repository whose files the engine seals and opens by itself.** `cx protection protect
  <repository> --for=<key>` seals every file of its artifacts with a key of the repository's own (`<file>.fpk`, bound
  to its place; the key itself sealed for the readers in `_cmr.protected.fpk`); `unprotect` writes them back for a
  program that writes plain files, `status` counts what is there, `readers` says and changes who may open it. A call
  that holds the key - the control word `protection_keys` of a request; on a command line, a key of the machine
  that needs no passphrase, with `CMETA_PROTECTION_AUTO=yes` - reads the repository as any other (the index, `find`,
  `load`, the browser pages) through one reader, `cmeta.protected`, which opens sealed files in memory and writes
  nothing that it opened to a disk; a call without the key does not see the repository at all. `--sealed_only`
  makes a repository in which no clear file of an artifact is read and a sealed file counts only when the
  repository's sealed list names it. A machine keeps by itself, in the config `protection-pins` of its own home,
  the pin of each repository key it opened, a note of its unprotect, and what it sealed as sealed-only: `protect`
  there cannot be made to end less strict by somebody who writes the folder and holds no key - it does nothing and
  says what it needs. Dated records (`ck/<YYYYMMDD>/`) of any artifact are read as of a date (`entries`,
  `records`, the word `as_at` of a request; experimental - the command of the call still receives the word as its
  caller wrote it, also one that takes any word or one dictionary, and what is kept of a dated call for a
  replay holds the same word). Without libsodium everything works as before and
  protected repositories stay locked; a repository that is not protected, and a home that has none, behave as
  before. A folder is the repository that the home registered it as: where its `_cmr.yaml` names another
  UID - or the home's list names the folder twice, under two names -, `protect`, `unprotect`, `readers` and
  `status --open` do nothing there (one look at the file, before a key is opened; a file that cannot be read then
  refuses) and what it holds opens for nobody. `cx repo reindex <folder> --take_identity` is for a shell: refused
  for a call that was given a scope or handed keys, and no longer refused only because a protected repository of
  the home is locked or sealed-only. `cx repo duplicates` moves no artifact to the trash unasked for a copy in a
  folder that is not as registered. A key file names its repository: it seals the repository's UID with the key,
  and whatever opens a key file opens nothing with the file of another repository (copied into a folder that keeps
  its own line, with its sealed files). A key file seals its readers too: `readers --add / --remove` take the
  readers that stay from what is sealed, never from the description in clear (a name put into the description by
  somebody who writes the folder is said and not sealed for), and `status --open` says when the two differ. A
  reader is not replaced by `readers --add`: a key of a reader's name with another public half is refused (taken
  off and added in one command, it is); a first `protect --for` and `readers --add` say the fingerprint and the
  folder of the key artifact of every key that they seal for. What the protection commands and the cleanup of
  duplicates ask of the home's list of repositories, they ask of the caller's own home (a process may serve two
  homes; what opens by itself for a call goes by the home that the process looked at last, as before), the refusal
  for a folder that the list names twice names the lines, and a `_cmr.yaml` that cannot be read or written when its
  block is written ends the command in a sentence; so does a file that goes away, or cannot be read or written,
  while `protect` seals or `unprotect` writes back: the sentence says how many files were sealed or written back
  before (a file counts once its sealed, or clear, file is in place), and what a sealing sealed until it stopped
  is named in the sealed list of a sealed-only repository that has its list, where it stops - at a stop that is
  no file error too (said with the file that the command was at, in quotes); where the list cannot be put in
  place the sentence says that, and the list's own temporary file is removed (unless, on Windows, another
  program has that very file open: it stays, and is removed by hand). A writing back that could not remove a
  sealed file after its clear file was written goes on at the next `unprotect` (in a sealed-only repository:
  where nothing else that it wrote back waits in clear); a writing back takes the files of a folder, then its
  folders, in the order of their names on every system (it followed the order in which the system lists a
  folder: how far a stop had come differed between Windows and Linux or macOS). `readers --add` compares a key
  with the readers by its UID: a key artifact under a reader's UID with another public half is refused however
  its alias is written. A clear part of a meta that does not read is written again from the sealed whole by
  `protect`. A home pays little for repositories that are not protected: the `_cmr.yaml` of a plugged folder is
  parsed, once per process, only where the folder holds a key file (before, of every plugged repository: about
  0.6 ms each at the first command of a process). A `_cmr.yaml` that is no UTF-8 no longer stops the protection
  commands of the home. One UID in two folders: where the folder that the index leaves out lies in a protected
  repository that the home knows (a key of the call opens it, or the machine kept its pin) and the folder in the
  index does not lie in it, the pair answers to no lookup by its name alone until it is settled, whatever the
  setting `duplicate_uids` - a lookup by the UID or the alias is refused and names both folders, a lookup of many
  leaves the two out and says so where its pattern, if it has one, meets a copy that the call may see (before, in
  the default setting, a folder put into a repository that comes first answered in the protected artifact's place,
  and a holder's write landed there in clear). `cx repo duplicates` says what is known of the repository of each
  copy, and `--fix` does not offer to take away a copy that a sealed list opened by the call names; one name that
  meets an artifact inside such a repository and one outside it is not written through, and, in a category that has
  an index, no artifact - nor a record of the index alone - is made with the UID of an artifact of a protected
  repository that the index knows (`add`, with `--virtual` or `--index` too, and the command `index`; a `copy` or a
  `move` that names its target with it) - a folder that came there outside cMeta is known after an index run. Where
  a folder left out lies in a protected repository, a copy in the index that is given another UID hands the record
  over at once, as a delete does. What a machine remembers of its protected repositories is read for a lookup with
  nothing of the call set aside. Threads that work for one call through one engine object share its scope: what that
  means for a page is said where a page with threads reads (`carry`). Several writers of a sealed-only repository at
  once: one writer at a time has the turn (the engine's lock of the list's file, `_cmr.sealed.fpk.lock`, among
  threads and between processes; one that does not get it in time says that it wrote nothing), a writer reads the
  list inside its turn, and the list comes first - it names the new bytes of a file and keeps the line of before
  until the file is in place, so a reader meets the file of before or the new one and reads either (before, two
  writers could write over each other's lines of the list, and a reader could meet a file that the list did not name
  yet); a write that was cut is settled by what lies in place, at once or by the next writer; the list vouches for
  the meta of an artifact with the bytes that the holder's own call wrote (before: with what lay in the file when
  the list was written), a file written into an artifact no longer vouches for its meta, and a write of a meta that
  is refused changes neither of its two files. A sealed list that is there and cannot be read at one moment is not
  "no list" for a writer: a write of a file, a sealing, a writing back and a move refuse on it before anything is
  written (a write, a sealing and a writing back look at the list once, at their start), and a move looks at the
  lists of the two repositories before the folder is moved - a refusal leaves the folder where it was - and again
  when it seals the files for their new place. The line that counts for the meta of an artifact is the line of the
  UID that the meta names. A holder's `delete` tells the list: the lines of the artifact - of its files, and of its meta -
  leave the list with its folder, inside the writer's turn (a delete that is cut is settled by what lies in the
  folder), and what somebody kept of the artifact and puts back is read by nobody; the delete of a whole repository
  takes its list with it. A folder that goes without the
  engine tells the list nothing; an artifact that is then moved, copied or written to that name, or sealed there,
  takes the folder: what the list still held under it, and does not lie there as the list names it, goes. What is no plain file under the list's name (a
  pipe, a link that leads to one or round in a circle) is not read and not waited for, on every system. Where the sealed meta of an artifact of a protected repository does not open for a call,
  which artifact its folder holds is read from the clear part of the meta: a key that opens nothing makes no folder
  count as gone. The control word `protection_keys` is a program's: a command line that spells it is refused, before
  a log keeps the line. `cmeta/protected.py` (new), `core.py`, `cli.py`, `repos.py`, `category_api_v1.py`,
  `utils/files.py`, the categories `protection`, `repo`, `cserver.browse` and `cserver.cref`; docs:
  `docs/protected-repositories.md`, `docs/using-cmeta.md`; tests:
  `test_protected_*.py`, `test_cserver_browse_protected*.py`.
- **A machine remembers the protected repositories that it opened.** The list of the repositories of a cMeta home
  keeps, in the line of a folder, that a key of this machine opened a protected repository there (its UID, and
  whether it is sealed-only): written by the engine by itself, taken away by `unprotect` and by the new
  `cx protection forget <repository>` (from a shell). From then on the folder is that repository on this machine
  whatever its clear files say later. A folder whose key file, block or line `artifact:` was taken away or
  changed - sealed-only: also its word or its sealed list - stays locked: nothing of it is read, nothing is
  written there in clear, the commands say why, and `cx protection status` says how it is put right. For a call
  that cannot open the repository, the records that the index holds of its folders stand while a folder lies at
  their path: an index run (`cx --reindex` too) and a category's `reindex`, `index`, `add`, `copy` and `move` take
  no such record away, index its folder under no other UID, and give its UID to no other folder - elsewhere, or in
  the repository itself -, also where a run only reads the repository for a category that another one changed. A
  remembered repository whose `_cmr.yaml` cannot be read stays in the index as it was while its folder is there (a
  run reads nothing of the folder then but the definitions of its own categories), and the index file of a category
  whose definition is away for a run stays where it holds a record of such a repository - a folder of the
  repository that the index had left out, because a folder elsewhere carried its UID and held the record, takes
  the record there, with its own alias: the artifact is found again as soon as the category is known. A
  folder that stays locked is locked under the UIDs that the home knows it by (a line `artifact:` with the UID of
  another repository hides nothing of that one). In a category that keeps no index, where no record can stand, an
  `update`, a `set`, a `get` that would make the artifact, a `delete`, a `move` and a `copy` that name no repository
  are refused while a protected repository that holds a folder of the category stays locked, or does not open for a
  command that asked this machine for its keys. A command that makes the artifact that it does not find (`update
  --create`, `set`, `get`) makes none under the name of an artifact of a protected repository that did not open for
  it: so for the machine's own command line, and for a call that was handed a key of that repository. A call that
  was handed its keys and none of that repository's is told nothing of it and makes its own artifact, as before -
  a reader behind a program that hands keys is such a call where the key file of the repository is gone or opens
  nothing. `cx protection status` takes the folder of a repository of the home too - the warnings of a folder
  that stays locked name it so - and says what a remembered folder is also where its `_cmr.yaml` is not there.
  `cx protection protect` refuses a repository that keeps its content in a subfolder (`subdir` in `_cmr.yaml`): the
  metas of its artifacts stayed in clear there; a protected repository that the machine remembers stays locked while
  its `_cmr.yaml`, or its line of the home's list, names one. A word `subdir` that is no text (a number, a yes,
  a no, a list) is read as the name that it is written as, in one way by the index and by what decides whether a
  protected repository opens, and said: an index run ended in a traceback there. The two also read the word at
  one time: every run of the index looks at the protected repositories again before it decides, and asks about the
  very text that it has just read - a line `subdir:` that the holder's own `cx repo pull` brought was read by the
  index run and not by the lock, which keeps its look for some seconds, and every record of the repository left
  the index. A run of the index that a program starts itself (`Repos.index`, `Repos.reindex` - the engine as a
  library, before any call through access, or after another engine object of the process answered one) looks at
  the home of its own object: the lock looked at no home there, or at the other one, and nothing of a remembered
  repository stood - and so does the rebuild that the start of the repositories makes, once, of an index that an
  engine from before the wall for links wrote. And where the folder's line of the home's list keeps the
  repository and registered no name (a home of before the names were registered, until its next index run), a
  `_cmr.yaml` that names another UID is not taken by the run: the repository stays in the index as it was, and the
  line gets the name that the machine keeps.
  In a
  process that was not started again after the engine was upgraded, the commands of a repository - and `cx repo
  reindex <folder> --take_identity` - say so and do nothing. The keys that the engine opens for a command line are
  marked as the machine's own: a program that sets the keys of its thread itself is not taken for the machine, and
  is told nothing of a repository that it holds no key of. On a machine
  whose keys open by themselves, the index run of a plug, of a first pull, of an unzip, of `cx repo reindex <folder>
  --take_identity` and of an index that the engine builds by itself is made again with the keys, and says what
  it left out. A home without a protected repository asks none of this.
- **A machine keeps the highest number of a sealed list that it saw.** The sealed list of a sealed-only repository
  carries a number that grows with every write, and a process refused a list that was older than one that it had
  seen - until it ended. The machine now keeps that number: one line per repository in the config artifact
  `protection-pins` of the home's own repository, written at the end of a command that wrote the list or saw a
  higher number (a command that saw nothing new writes nothing, and a home that opened no sealed-only repository
  is asked nothing). An OLDER state of the folder that is put back whole - a sync, a push, a restore - reads as
  locked after a restart too; the command line, `cx protection status --open` and `cx protection protect` say
  both numbers, and `cx protection forget <repository> --list_number`, from a shell, is the one command by which
  the owner of the machine takes an older state on purpose: that ONE list counts from then on (its fingerprint is
  kept beside the number), every other older list stays refused - the state that was left too -, and what is
  written next goes on above the highest number that the machine saw. A list that a holder makes anew on a
  machine goes on from the number that the machine keeps. A line that is no number is not guessed: no list of
  that repository counts until it is emptied. A machine that never saw the newer state cannot know; a call whose
  keys a program hands to it keeps none (the program keeps its own) - after the way back, let the next write be a
  command line of this machine. The line is read again and written under a lock of its own: two commands that end
  at the same moment leave the higher of their two numbers (a command that cannot take the lock within the engine's
  waiting time for a lock writes nothing, and a later one keeps the number), and a memory that cannot be read at
  that moment is not written over. The way back goes by what the machine keeps for the folder, then by what the
  home registered the folder as. `protected.py`, `core.py`, the category `protection`; tests:
  `test_protected_list_number.py`.
- **The engine's server says when its sign-ins will not outlive a restart, and a sign-in can be prolonged by use.**
  The key that signs the session cookie is kept in the file `session-secret` beside the config `cserver`, so that
  a restart keeps every browser signed in. When that key could not be kept - the config could not be read at the
  moment of the start (a busy home), the file cannot be read or written, or is empty - the server took a random key
  for that start without a word: every browser was asked for the password again, and again after the next
  restart, and nothing said why. Such a start now says it in one `cMeta warning:` line on the standard output -
  what it means for whoever signs in, the reason, what to do. A start with a kept key, a key pinned by
  `CSERVER_SESSION_SECRET` or `--param.session_secret=random` says nothing, and the key each case gets is the
  one it got before. **`session_renew_days`**, a new key of the config `cserver`, off by default: the tick "Keep
  me signed in for 7 days" counts from the sign-in, so a browser that is used every day is asked again on the
  eighth; with `cx config set cserver --meta.session_renew_days=30` each use of a sign-in made with the tick - a
  request that its cookie opens the gate for - moves its end to a week after that use (to within an hour: the
  cookie is not sent again at every request), and never past 30 days after the sign-in itself. Then the password
  is asked again whatever the use, and with `login_mfa` the code after it: the days are what keeps the second
  step from being given once and never again, and a copied cookie from being good for ever. Never prolonged: a
  sign-in without the tick (12 hours), one by a code alone (`login_days`), one that ran out, one made before the
  key was set. The key never shortens a sign-in (days not above the tick's own change nothing); a value that
  prolongs nothing - a text, a negative number, too few days - is said in one line at the start, and the server
  starts with sign-ins as without the key. With the key in force the tick says "for 7 days after the last use,
  30 days at most". Without the key nothing changes: the session cookie holds the same keys, the pages and the
  answers are the same. `app/cserver/src/app.py` (`_session_secret`, `_session_key_not_kept`, `_renew_seconds`,
  `_renewable`, `_renew`, `_keep_text`), its `_desc.yaml`, `docs/using-cmeta.md`; tests:
  `test_cserver_signin_kept.py`.
- **A fingerprint that a hand wrote without quotes is the same fingerprint.** The description of a person's key says
  the fingerprint of its public half, the description of a team's key the fingerprint of the key: twelve characters
  of 0-9 and a-f, which the engine writes in quotes where they are digits alone (about one fingerprint in three
  hundred). In a description that a hand wrote without the quotes such a value is read as a number; the number was
  not equal to the text, so a key kept on another machine under another name was not found by its fingerprint, and
  a holder's copy of a team's key was refused ("the fingerprints differ"). The engine now compares a fingerprint as
  the text that it is (`same_fingerprint`). `protection`, `protection.key`; tests:
  `test_protection_fingerprint_as_text.py`.

- **A category without an index answers for a protected repository as a category with an index does.** A lookup in
  a category that keeps no index (`no_index: true`) scans the folders, and the scan answered the clear part of each
  meta alone - to a holder of the key too - and asked no sealed list. A call that holds the key is answered the
  whole meta now (`find`, `load`), an artifact's own label in its sealed meta is weighed against the clearance of
  the call, and an artifact of a sealed-only repository whose sealed list does not vouch for it is left out - all of
  them for a call for which the list does not open. What a holder is answered there is the caller's own copy of
  the meta and of its list of tags, one level deep, as an answer of the index is: a word or a tag of the first
  level that a caller changes in memory is answered to no later lookup of the process. (A value below the first
  level - a dictionary or a list inside the meta - is shared with what the process keeps, there as in an answer of
  the index: a caller does not change it in place. The label of an artifact is a word of the first level.)
  `repos.py`; tests: `test_protected_clear_part.py`.

- **The page of one artifact in the knowledge browser answers the caller's own copy of its meta.** The page
  (`cserver.browse`, its action `artifact`) answered the dictionary that it keeps in its catalogue - for a call
  that holds the key of a protected repository, the one that the engine keeps for the sealed meta -, and the label
  of the artifact is weighed on those dictionaries. A caller in the same process, as another page of the server
  is, that changed in memory what it was answered changed what later calls of the process were answered, the
  label included. The meta of the answer is a copy now, at every level - and so is the `_desc` of the artifact,
  which the page keeps as it read the file and reads the artifact's connections from; nothing else of the page
  changes. The category
  `cserver.browse`; tests: `test_cserver_browse_answers_a_copy.py`.

- **`cx protection protect` tells git that a sealed file is bytes.** A finished `protect` makes sure that the file
  `.gitattributes` at the root of the repository holds the line `*.fpk binary`: the file is made, or the line added
  at its end - nothing else of it is changed, and a name that is no plain file, or a file that the account of
  the command may not write (read-only), is left as it is and said. Git
  guesses whether a file is text; a sealed file taken for text would have its line ends changed by a checkout where
  git is set to change them, and would not open. The answer of the command says what was done (`git_attributes`:
  `made`, `added`, `there`). `protected.py`, the category `protection`; tests: `test_protected_git_attributes.py`.

- **Two errors of the command line's parser name the flag and no longer repeat its value.** A flag with three dashes
  (`---flag=value`: "has unknown prefix") and a word below a word that holds a value (`--a=value --a.b=1`: "must
  be a dict") repeated the value in what they said - a secret too, and one read from a file that the line names.
  They name the flag now (`"---flag"`, `"a"`).

## 0.49.0
- **The index warnings of a worker reach its log at once, with their prefix.** The warnings that a run of the index
  says whatever the console - a category alias in two spellings, two categories of one UID, a repository alias
  already in the index, an artifact without its name or its category, two UIDs under one artifact alias - were
  plain prints without the `cMeta warning:` prefix. A worker process of a server runs the index too, and its
  standard output is a pipe or a log, never a terminal: the lines stayed in the worker's buffer until the worker
  ended, so a server's log got them late and a reader of the last line of an answer on that pipe got them there.
  Now each is one `cMeta warning:` line - the folders it lists below it - written at once, in one write; a line that
  cannot be written never stops the index. `repos.py` (`_index_warning`); a test plugs two look-alike categories
  and an artifact without its name through a worker whose standard output is a pipe
  (`test_core_async_workers.py`).
- **A registered repository keeps the name it was registered with.** A repository says its own name - `artifact:
  <alias>,<UID>` in its `_cmr.yaml` - and that file is content of the repository: whoever may push the repository
  writes it. `repos.json` kept the folder alone, and every run of the index - also one for another repository -
  took what each file said at that moment. So a pull of ONE repository could change what the others are: with the
  UID of another registered repository in its file (the home's own has the same UID in every home) the other
  repository's record in the index of repositories was replaced, and its artifacts - which name their repository
  by its UID - were read under the label of the repository that had taken the UID: a reader with the clearance
  `public` found the artifacts of a confidential repository, and of the home's own. With the alias of another
  repository - `local` - the name stood for the later folder of `repos.json` (the alias index keeps one repository
  per alias): `local:<name>`, and every artifact created without a repository named, was made in the repository
  that had called itself `local`; `cx repo plug` of a new folder with such a name did the same. And a new alias or
  UID took a repository out of the `hide_repos` that named it. Now the machine remembers the name each folder was
  registered with - `registered` in the `meta` of its line in `repos.json`, written by `plug`, `pull` and `get`; a
  home from before gets it at its first index run, said in one `cMeta info:` line - and every index run settles
  the names before it indexes anything (`Repos._settle_names`): **another UID in the file is said** in one `cMeta
  warning:` line per run (the folder, the registered name, the name the file says, the command) **and not
  taken**; **a new alias with the same UID is found** when no other repository has it, said in one `cMeta info:`
  line, while the scope of a call still means the repository by the registered alias - a denial (`hide_repos`)
  by either alias, a grant (`allow_repos`, `write_repos`) by the registered one alone, so that no rename takes a
  repository out of a `hide_repos` or brings one under a grant written for another name (`alias,UID` in a scope
  names a repository by its UID, as since 0.48.1: write that in a scope that is kept); **an alias stands for one
  repository and a UID names one repository** - the one registered with it, then the first that asks, and the
  home's own repository and the engine's internal one, known by their FOLDERS, before every other whatever the
  order of `repos.json`. A folder whose UID another registered folder has is left out of the index (until now the
  later folder took the record of the first), a repository whose alias another one has is called `repo-<its UID>`
  here and its artifacts are found as before; both are said in the words of the other doubles (`repo artifact
  <UID> is in two folders: ...`), listed by `cx repo duplicates` with the folders that carry one artifact UID
  (`duplicates` of an index answer, `category: repo`), never an error whatever the setting `duplicate_uids` - a
  repository that somebody else pushes must not stop the commands of a machine - and never moved or renamed by
  `--fix` or `--remove_identical`. **`cx repo reindex <folder> --take_identity`** registers the name the file says
  now, for one repository: it says what changes - the UID, the alias, what a scope that names the old ones means
  afterwards - and asks, as a deletion does (`-f` takes it without a question, `-q` takes the default answer,
  which is no, a run without a terminal gets the error that names `-f`, a call without a console takes it); it
  refuses a name that another registered repository has, the engine's own two repositories, and a call under a
  scope. To rename a repository of your own: change the alias in its `_cmr.yaml`, then `cx repo reindex <folder>
  --take_identity -f` - until then the old alias stays its registered name and is given to no other repository (an
  engine from before this rule refuses that word, and takes the new name at a plain reindex; the label, the `subdir`
  and every other key of an edited `_cmr.yaml` are taken as ever); the warning for a repository plugged under the old
  alias meanwhile names that line for the renamed one, and `cx repo reindex <newcomer>` after it. `cx repo list` says
  beside a repository what its file names when that is not its name here, and its record has `named` (`registered`,
  `file`) for `-j`. The label (`sensitivity`) stays the repository's own word, read from the file at every call: an
  index run that finds it LOWER than the index held says so in one `cMeta warning:` line, once. Nothing of a file is
  shown beyond the alias and the UID it names, and those as data (printable characters, 80 at most). An older engine
  on the same home reads and writes `repos.json` and the index as before: it keeps the `meta` of a line as it read
  it, the index of repositories has two keys of its own that no lookup reads (`left_out_repos`; `registered_alias`
  and `named` in a record that needs them), and the index it writes is built again by the next start of this one.
  `repos.py`, the category `repo`; 39 tests (`test_integration_repo_names.py`); two existing tests say the new rule
  (a twin folder of one UID is left out in the place of taking the record; the alias a repository was registered with
  still hides it after a rename).
- **What a repository brings is data, and what a module keeps for itself is the home's own.** Three things let a
  repository whose content somebody else writes run code or change settings on the machine that plugged it. (1) The
  pages of the engine's server found their own artifacts by alias alone - `cache::cserver--browse`,
  `result::cserver-browse-files`, `cache::cserver--cmeta-configs`, the two trashes -, so a repository could bring one;
  the cache of the browse page was a pickle, and loading a pickle runs what it holds: a planted
  `cache/cserver--browse/desc_index.pickle` ran in the server's process at the first search with words (on a home
  that had no cache yet, and under any reader's scope that does not read the home's own repository). (2) A file
  loaded by name (`load_files`, the `--load_files` of `read` and `find`) picked its loader by the file's ending, and
  `.pkl` / `.pickle` meant unpickling - of any artifact the caller may read. (3) An archive was unpacked as it was:
  a member named `../../x` was written outside the folder. And the settings: `config::cserver` was found by its
  alias alone too - on a home without one, a repository's `config/cserver` became the server's (its settings and,
  beside them, the file of the session secret); on a home with its own, the lookup answered "more than 1 artifact
  found" and the pages went on with their defaults, `hide_repos`, `browse_hide_categories` and `browse_edit` gone
  without a word. Now: **a module's own artifact is asked for in the home's own repository** - the folder `local`
  of the home, known by its folder and its UID, never by a name a repository can give itself - with the scope of the
  call set aside, and is made there when it is missing (`CMeta.own_artifact(category, alias)`, `Repos.own_repo`,
  `Repos.in_own_repo`); an artifact of the same name in another repository is never taken and is said once per
  process in a `cMeta warning:` line with its place. **Nothing of an artifact is unpickled**: the browse page keeps
  its index of `_desc` files as JSON (`desc_index.json`, every entry checked for its shape when it is read) - the
  pickle of before is never read again and is removed from the cache artifact at the next load, the page reads the
  `_desc` files once more -; `load_files` loads data only (JSON, YAML with the safe loader, text) and answers
  `left_out` with the reason for any other file; the file index (`files.sqlite`) takes the folder of an artifact
  from the engine's index at the time of reading, never from the database, and checks every relative path.
  **An archive is checked whole before anything is written** (`cx repo unzip`, `--zip_file`, a `.zip` by URL): it
  is refused - nothing unpacked - when a member leaves the folder (`..`, a full path, a drive, on Windows a
  backslash or a colon inside a name), when two members go to one file or to names that differ in capitals alone,
  and when what it declares to unpack is more than a bound (16 GB; `CMETA_UNZIP_MAX_GB=<n>`, 0 for none); a member
  that is a link or a device is not made and is named in `skipped` of the answer. A pull from the Hub never fetches
  a file named like its own record (`.cmeta-hf.json`) and holds the paths that record names to the folder. **The
  home's own config is the machine's setting**: when several repositories carry a config of one name, the one of
  the home's own repository is read and each other one is said once with its place; a name that several other
  repositories carry and the home does not is an error that names them (`several` in the answer) and both ways on
  (name the repository, or make the home's own); a config that one other repository alone carries is read as
  before. The engine's server makes its config in the home's own repository before it reads one, says which
  look-alike it does not use, and does not start on a home that has no config of its own while another repository
  holds one (`cx config copy "<repo>:cserver" local:cserver` takes that one over, `cx config set local:cserver
  --meta.<key>=<value>` starts an own one); a page whose settings cannot be read refuses the request rather than
  serving with its defaults. The engine's own index (`<home>/index/*.pkl`) is the home's and is as it was; `cx
  utils pickle2json` converts a file a person names, as before. `core.py`, `repos.py`, `utils/files.py`,
  `utils/net.py`, the categories `config`, `repo`, `cserver.browse`, `cserver.cmeta.configs`, `cserver.projects`,
  `app/cserver/`; 34 tests (`test_cserver_own_artifacts.py`, `test_utils_files_data_only.py`,
  `test_cserver_own_config.py`).
- **A link is not followed out of the repository it is in.** A repository whose content somebody else writes - a
  clone that is pulled, a repository people push into - can hold links, and the engine followed them: a folder
  link to an artifact, a category or the whole tree of another repository made those artifacts records of the
  repository that holds the link - with its label, its readers and its scope -, and a `_cmeta.*` or `_desc.*` that
  was a link gave any file of the machine that parses as YAML or JSON back as an artifact's meta or description. The
  scope of a call (clearance, `allow_repos`, `hide_repos`, `write_repos`) is the wall between repositories, and a
  link walked through it. Now an entry that is a link - a symbolic link, on Windows also a junction or another
  reparse point that stands for another place - whose real place lies outside the real place of its own repository
  is not followed: the folder of a category, of an artifact or on the way to them, `_cmeta.*`, `_desc.*`, the
  `_cmr.yaml` of a repository, a file loaded by name (`load_files`), a file a page lists or serves. The `subdir` of
  a `_cmr.yaml` is held to the same rule - `subdir: ../<another repository>` passed the same wall with no link at
  all, on Windows too: such a folder is not indexed, and not plugged. It is said, never silent: the index run that
  meets such entries says one `cMeta warning:` line per repository (how many, why, the first one, where it leads),
  lists them in `links_left_out` of its answer and keeps them with the repository's record, and the new `cx repo
  links [<repo>]` shows them (under a scope: the repositories the call reads, without where a link leads). An
  artifact whose folder or `_cmeta` is such a link is no artifact of that repository; one whose `_desc` is such a
  link stays, without its description (`load_files` answers `left_out` in the place of `data`, the browse page
  says it in the place of the description). Nothing is written or removed through such a link either: `update`, a
  `_desc` change, `add`, `rm`, `mv`, `cp` (a copy no longer turns such a link into plain files of the copy), `cx
  repo plug`, `cx config set`, the editor and the buttons of the pages refuse and name the path - a record of
  the index whose category folder had become a link let `rm` remove a folder of another repository. A link that
  stays inside its repository is followed as ever; a repository whose own folder is reached through a link is as it
  was (real places are compared with real places). Two repositories are not walled - the two that are this
  machine's own, which nobody pulls or pushes into: the engine's internal repository (an installer may link its
  files into a store of its own) and the home's own, `local`, where a machine keeps a state or a cache of its own
  on another disk through a link: such an artifact is indexed, read and written as ever. No command of the engine
  makes a link, and the one way a link of another repository could get into the home's own - a move, which carries
  a folder as it is - is refused for an artifact that holds a link leaving the repository it comes from, with the
  link named (a copy leaves such links out). For every other repository there is no switch: to have what a link
  names in a repository, put the files there or plug the place it leads to as a repository of its own. The file
  search of the browse page listed no symbolic link before and lists none now; a junction is listed as it was,
  unless it leaves its repository. An index that an engine from before this rule wrote may still name such folders as
  artifacts, and a record is believed until its repository is indexed again: the index of the repositories carries
  a mark of the rule from now on, and the first start that finds an index without it builds the index again,
  whole, once (one `cMeta info:` line: "... indexing it again"; several processes that start at the same moment
  wait for the one that builds). An older engine that indexes the same home afterwards writes the index without
  the mark, and the next start of this one builds it again. One function answers the question for every reader -
  `cmeta.utils.files.stays_in_repo` (with `is_link`, `kind_in_repo`, `listdir_in_repo`, `ignore_links_out`,
  `links_out`; `Repos.wall`, `wall_of`, `stays_in_repo`) - at the cost of one `lstat` in the place of the `stat` a
  reader made (none where a folder is listed); only a link is resolved. Not covered: a hard link, a file system
  mounted inside a repository, an entry replaced by a link between the look and the read; the pages' bulk readers go
  by the folders the index recorded and check the files they open. `repos.py`, `utils/files.py`, `category_api_v1.py`,
  `core.py`, the categories `repo`, `utils`, `config`, `protection.key`, `cserver.browse`, `cserver.cref`,
  `cserver.projects`, `cserver.cmeta.configs`, `app/cserver/`; 63 tests (`test_utils_files_stays_in_repo.py`,
  `test_integration_links_wall.py`, `test_cserver_browse_links.py`), with symbolic links on Linux and macOS, with
  junctions and - where the account may make them - symbolic links on Windows.
- **A file sealed for keys opens into memory, and by itself for a machine's own key: `cx protection open`.** A
  secret that a server needs - the password of a mailbox - was a plain file wherever it was copied, because a
  server has no console to type a passphrase at, and `decode` writes a file. `cx protection open <sealed file>`
  says whether a file sealed FOR keys opens here and makes no file; code of the same process hands over a
  dictionary (`into`) and finds the content there - nothing of it is in the answer. With `--unattended` the file
  is opened by itself: with a person's key of this cMeta home whose private half is kept without a passphrase (a
  machine's own key, `cx protection.key person <alias> --no_passphrase`) and that the file names. Nothing is
  asked, at a console too, and no passphrase is taken from a file or a variable; who I am plays no part, and a
  team's key opens nothing by itself. A file that names no such key is refused with the keys it is sealed for
  (names, kinds, public fingerprints) and `no_key_here` in the answer. Without `--unattended` it opens as `decode`
  does for the person I am (`--identity`, `--passphrase_file`, `--passphrase_env`, `--repeat`; `ask` for code that
  serves a person at a console). The whole sealed file is read into memory (64 MB at most) and nothing is handed
  over before all of it opened. `cx protection.key status` says how a private half is kept on this machine as a
  field too - `private_sealed`: `none`, `passphrase` or nothing - beside its words, which code no longer needs to
  read. `decode`, `encode` and `info` are what they were. `category/protection/`, `category/protection.key/`;
  twelve tests (`test_protection_open.py`).
- **The cserver's SMTP password may be a file sealed for keys.** `login_smtp_password_file` of the `cserver` config
  named a plain file - in a repository of secrets that travels between machines and into backups, the password
  travelled in clear. The file may now be one that `cx protection encode <file> <sealed file> --for=<this
  machine's key> --for+=<a team's key>` made: the server knows it by what it starts with (`CMLOCK1`), whatever its
  name, and opens it by itself in its own process at each mail (`cx protection open --unattended`). It asks
  nothing; the password is in the memory of that one mail and never in the server's environment, a log, a page or
  a file. A renewed file - sealed or plain - is used by the next code without a restart, as a plain one was. What
  does not open is said on the login page after "The code could not be sent": the file, that it is sealed, the
  keys it is sealed for, that no key of this machine opens it, the command that lists the keys - never a byte of
  the content. A plain file is read as before. `app/cserver/`; seven tests with a stand-in SMTP server on
  127.0.0.1 (`test_cserver_sealed_smtp_password.py`).

## 0.48.1
- **On Windows a passphrase, password or key typed at the console keeps every letter, `à` too.** The masked prompt
  (`cmeta.utils.sys.read_hidden`, since 0.43) read the console with `msvcrt.getwch()`, which gives `à` (U+00E0, the
  key "0" of a French keyboard) with the same code as the first half of an arrow key: `à` was dropped together with
  the key typed after it, and an `à` at the end took the Enter. It reads the console's key events now
  (`ReadConsoleInputW`, the standard library's ctypes): a key that gives a character is that character, a key that
  gives none (an arrow, Shift) is dropped, a key held down repeats, Alt with the number pad gives its character, a
  character outside the BMP comes whole; while the value is read the console gives keys, not lines (no echo, Ctrl-C a
  key, no VT sequences) and its mode is put back after. A key of `protection.key` made then with an `à` in its
  passphrase still opens with what is typed today: the passphrase is also tried as it was kept then
  (`cmeta.utils.sys.hidden_as_before`), and a warning says so. Linux and macOS read UTF-8 and were not touched.
  `utils/sys.py`; real Windows consoles fed with key events (`test_utils_sys_read_hidden_windows_console.py`, five
  tests) and one more test of the old reading.
- **A passphrase typed at the console gets three tries: `--repeat=<n>`.** A passphrase that did not open a person's
  key ended the command at once - a backup to unlock, a file to open from a file manager, all asked again from the
  start. Typed at the console it is asked again now, three times in all; `--repeat=<n>` says how many (`cx
  protection.key open`, `give`, `person`; `cx protection decode` and `encode --key`; the task `lock-file` of cMeta
  AOps passes its own `--repeat` on). A new passphrase refused at the console - the two differ, too short - is asked
  again the same way. A passphrase from `--passphrase_file` or a variable is tried once: it would say the same again.
  `category/protection.key/`, `category/protection/`; eight tests (`test_protection_repeat.py`).
- **`cx --version` no longer fails when the site that says the latest version does not answer.** The command
  printed the versions and then exited 1 with "Accessing latest version info failed" whenever cTuning.ai did not
  answer (a restart of the site, a machine without a network): a script that asks the version stopped there. It is
  a warning now ("the latest version of cMeta could not be asked for: ..."), the exit code is 0 and the answer says
  why in `last_cmeta_version_error`. `core.py`; two tests (`test_version_when_the_site_is_down.py`).
- **What a quiet run of the index at the start left out is said.** A run of the index that cMeta starts by itself
  (a home without its index, an engine moved to another folder) is quiet; an artifact it left out because a name in
  its meta file is not text - a UID of digits alone that YAML read as a number - was then only "not found" by the
  command that started it. The line with the file and its cure is printed now, as a run at the console prints it.
  The release test writes its probe UID in quotes (unquoted, it was a number about once in 2,000 runs).
  `repos.py`; one test.
- **A default key to lock for, apart from who I am: `cx protection.key lock_for <key>`.** `cx protection encode
  <file>` with no key named sealed for who I am - a person's key - so a file meant for a team's key (one's own key
  and a recovery key together) needed `--for` every time. The key `protection_lock_for` of the default config now
  names a person's or a team's key that such a file is sealed for: `lock_for <key>` writes it as `alias,UID`,
  `lock_for` shows it, `lock_for --unset` removes it, and `status` shows it under `Lock for:` (its answer gains
  `lock_for`, `lock_for_from` and, for a key renamed since, `lock_for_now`). The order with no key named:
  `--identity` on the command, then the key to lock for, then who I am (the variable `CMETA_PROTECTION_IDENTITY`,
  `protection_identity`); `--for`, `--key`, a key file, the variable `CMETA_PROTECTION_KEY`, `--key_typed` and
  `--place` come first as before. A team's key is sealed for its public half. The key is found by its UID: a key
  renamed since is the same key, another one that took its old alias is not. A key to lock for that is no key of
  this machine, or a team's key without a recorded public half, seals nothing and says so - never for who I am in
  its place. The warning line says "the key to lock for on this machine", and `default_key_from` names
  `protection_lock_for`. Without the config key everything is as before. The task `lock-file` of cMeta AOps reads
  it too. `category/protection.key/`, `category/protection/`; eight tests (`test_protection_lock_for.py`).

## 0.48.0
- **An artifact of a category renamed by hand is found where it was moved.** A category renamed by hand keeps its
  UID, and the `_cmeta` of each of its artifacts still says the old alias. Moved to another repository (Move to of
  /browse: the folder renamed, then `<category> reindex <UID>`), such an artifact was not found there - the reindex
  compared that old alias with the category's new one and answered that the artifact is indexed at its old place,
  and /browse put it back. The category's UID decides, as the comment above that comparison said: the comparison is
  gone.
- **`cx protection encode <file>` with no key named seals for my own key.** With none of `--for`, `--key`,
  `--key_file`, `--key_env` and the variable `CMETA_PROTECTION_KEY` not set, the command asked a key at the console.
  When this machine says who I am (`--identity`, the variable `CMETA_PROTECTION_IDENTITY`, or `protection_identity`
  of the default config, which `cx protection.key identity` writes), the file is now sealed FOR that person's key,
  as `--for=<my key>` seals it: nothing secret is needed, it opens here with `cx protection decode`, and one warning
  line names the key and what says that it is mine. When nothing says who I am, the key is asked as before. The
  new `--key_typed` asks a key at the console whatever says who I am. A named key, a key file, the variable and
  `--place` behave as before; who I am named by a key that is not a person's key of this machine seals nothing.
  The answer of the command gains `default_key` and `default_key_from`.
- **A file sealed for a key: `cx protection encode <file> --for=<a person's or a team's key>`.** Sealing needed a key
  at hand: a holder of the team's key had to be there and type a passphrase, so an import or a scheduled job could
  not write sealed files. With `--for` (one more reader with each `--for+=`) nothing secret is needed: the file gets
  a key of its own, and that key is kept inside the sealed file once per reader, sealed for the reader's public
  half. `cx protection decode <sealed file>` opens it for the person I am - with my own key when the file was sealed
  for it, else with a team's key I hold a copy of, also when I was given that key after the file was sealed - and
  for a team's recovery copy (`--key_file`). `cx protection info` names the readers without any key. Who cannot
  open a file is told which keys do, before a passphrase is asked. Such a file starts with `CMLOCK1`, the form the
  task `lock-file` of cMeta AOps writes: `decode` opens a file that task locked. Files sealed with a key given
  directly (`--key`, `--key_file`) are made and opened as before.
- **A team's key has a public half: `cx protection.key team <team key> --public`.** It is worked out from the key
  (BLAKE2b with a person string of its own, then libsodium's public half: `team_pair` of the category
  `protection`) and written into the key's `_desc.yaml` when the key is made; `status` shows its fingerprint.
  `--public` alone prints it; for a key made by 0.46 or 0.47 a holder opens the key once and the half is written
  down - until then `--for=<that key>` is refused with the line that records it. `cx protection.key team <alias>
  --public=<half>` keeps a team whose key is elsewhere by its public half alone: a machine that only seals.
- **A long run of the index shows its progress without `--verbose`.** `cx --reindex`, the first run of a home,
  `cx repo reindex`, `pull`, `plug`, `unplug` and `unzip` said one line at a console ("Reindexing all repos - it can
  take some time ...") and nothing more until the end, however long the run took. A run that is still going after 3
  seconds (`INDEX_PROGRESS_AFTER_SECONDS` in `repos.py`) now shows everything `--verbose` shows: the lines of its
  first seconds at once, then every repository and category as it is reached and, on a terminal, the bars of the
  artifacts and of the index files (a log or a pipe gets the lines without the bars). A shorter run says what it
  said, a call without a console (a page, Python) shows nothing, and `--verbose` shows everything from the start as
  before. The bars are written to the standard output (they were on the standard error, which is for errors). A
  line that cannot be written - a closed pipe (`cx --reindex | head -1`), an output that went away - stops the
  progress, never the index, and a character the output cannot encode is written as an escape (`\u0444`).
- **`cx <category> reindex` of a whole category writes its index file once.** It wrote one record at a time, each a
  locked read and a write of the whole index file of the category, so its time grew with the square of the
  category: on a laptop 2,000 artifacts took 103 s of writes, 8,000 about 20 minutes. The records are now written
  together, in one locked write per index file (`Repos.add_records_to_index`), each as `add_to_index` would write it -
  the same records, the same old aliases dropped, in the same order: 2,000 artifacts in 4 s, 8,000 in 15 s. A
  file's records are all written or none of them. Its scan of the folders shows its progress at a console as the
  index does (after 3 seconds, at once with `--verbose`).
- **An incremental run of the index counts the index as a full rebuild does.** `cx repo reindex`, `pull`, `plug` and
  `unplug` (with `--verbose`, or now in a long run) said as "Number of index artifacts" the artifacts they read plus
  every record of the index - 32,002 in an index of 24,002. They say the records of the index, and the artifacts the
  run read on a line of their own ("Artifacts indexed by this run").
- **An item `alias,UID` of `hide_repos`, `allow_repos` and `write_repos` names its repository by the UID.** One
  item of a list in these keys of a call (and a key of a person's record for `scope_for`) that was `alias,UID`
  named no repository at all: a `hide_repos` of `['<alias>,<UID>']` hid nothing, such a grant granted nothing and
  such a write scope refused every write. It now names the repository of that UID, before and after the repository
  is renamed. A text keeps its reading (split at its commas, each word an alias, a UID or a pattern), and the UID
  alone works as before; an item without a UID after its last comma names nothing, as before.
- **The engine's pages keep what they name by `alias,UID`: a rename loses nothing.** On /browse the favourite
  categories (`browse_favourite_categories` of the config `cserver`) are kept as `alias,UID` and found by the UID: a
  renamed category keeps its star and is shown under its new name. A bare alias kept before becomes `alias,UID` at
  the page's first read by a viewer who may write everything (one that names no category here stays as it is), and a
  list saved on /settings, which comes back split at its commas, is read whole. The answers keep `favourites` (the
  names) and add `favourite_refs` (`{ref, name, uid, here}`); a category is starred by its alias, `alias,UID` or its
  UID. The repository last used for a new artifact and for Move to is kept in the browser as `alias,UID` (`options`
  answers `repo_uids`, `create` its `repo_uid`, `move_targets` a UID per repository, `move` `from_uid` and `to_uid`).
  On /projects the pins are kept in the browser as the `alias,UID` of the page's category, and a button of the
  customized view keeps `page_category: <category>,<UID>` beside `page:`: it opens its page by the UID after a rename,
  under the page's new name. A button made before gets its `page_category` at the first read of the view by one who
  may change it (that one key is written); an older cMeta reads `page:` as before, and a `page:` it changed (or a
  hand edit) leaves `page_category` naming another page: then `page:` decides.
- **The Far button opens far2l on Linux and macOS.** far2l, the port of Far Manager to Linux and macOS, draws in a
  terminal; started by the page's server, which has none, it showed nothing. On macOS the button now opens a Terminal
  window that runs far2l at the folder (a `.command` file that removes itself - no Apple Events, so no permission is
  asked); on Linux far2l opens its own window when its window backend (far2l-wx) is there, else it runs in the first
  terminal found (`browse_terminal` of the cserver config first), each terminal with its own way to run a program
  (`gnome-terminal --`, `xfce4-terminal -x`, `-e` ...). far2l is also looked for in `/opt/homebrew/bin`,
  `/usr/local/bin` and `/usr/bin`: a server started by a service or over ssh may not have them on its PATH. A file
  the search found opens with `far2l -cd <file>`. Checked on macOS 27 (a real Terminal window) and Ubuntu 26.04.
- **`--url` links to the artifact's page.** `cx <category> find <artifact> --url` (and `cx . info --url`) printed
  and copied `<server>/far?hcref=<cRef>` - a page that no cMeta ships. Unset, it is now `<server>/cref/<cRef>`, the
  engine's own page of the artifact (`cserver_url` of the config `default`, else `http://127.0.0.1:8004`), with its
  Open folder / Shell / Far buttons for a browser on the server's own machine. `url_cserver_info` and
  `CMETA_SERVER_INFO_URL` still go first, and any prefix they name is used as it is - a link type that a program of
  the machine is registered for too.

## 0.47.0
- **A short README, and the documents it points to.** `README.md` is a page now: what cMeta is, how it is installed
  and a table of where everything is. What it held moved to `docs/quickstart.md` (the first commands),
  `docs/project-status.md` (how far the project is, how often it is released, what is stable), `docs/motivation.md`
  and `docs/history.md` (with the project's links); `SECURITY.md` says how to report a weakness privately and points
  to what cMeta protects. No code changed.
- **`--load_files` reads the files of the artifact alone.** A name given to `--load_files` of `find` and `read` (and
  `utils.files.load_files`) was joined to the artifact's folder as it came: `../...`, or a full path elsewhere, read
  any file the process could read - so a program that passed a person's `load_files` on handed out files outside
  the artifacts. Such a name is now refused for every call, before anything is read ("... leaves the folder ...");
  names of files in the folder and its sub-folders work as before.
- **A full `cx --reindex` keeps every repository when one comes back.** A registered repository that was out of
  reach at one index run (a detached drive) and is there again at a full `cx --reindex` narrowed that run to itself:
  the new index held it, and the artifacts of every other repository were left out until one more full reindex. A
  full rebuild now indexes every repository it reaches with every category, as it always meant to; an incremental
  run brings such a repository back as before.
- **A UID read as a number is never turned back into a name; one such file no longer stops the index.** A UID
  written without quotes in a `_cmeta.yaml` or `_cmr.yaml` (`artifact: 1234567890123456`) is read by YAML as a
  number. The engine turned it back into text - a different text when the number had a leading zero or an exponent
  - or stopped the index of the whole home with a Python error that named no file. Now that artifact, category or
  repository is left out of the index, the run says the file and what to write there, everything else is indexed,
  and the answers of `cx --reindex`, `cx repo reindex` and `find` name it in `not_indexed`.
- **A new UID is never one that a reader could take for a number.** About one UID in 770 was digits alone, digits
  with one "e" between them, or "0b" and ones and zeros: written without quotes by hand or by another program, in
  YAML, JSON or JavaScript, such a UID becomes a number. `generate_cmeta_uid()` now draws again in that case
  (`utils.names.uid_reads_as_number` tells the shape). Existing UIDs are valid as they are and are not judged.
- **`cx config set` and `cx config unset` ask whether the call may write.** The values of a config artifact lie in
  a file of their own that the command writes itself, and it never asked the scope of the call: a request that may
  write nowhere (`write_repos`) still changed a config artifact of any repository it could read. It now asks the
  question every other write asks and answers "changing a config refused: ..." when the scope says no. Without a
  scope nothing changes, and the code that keeps the machine's own settings for a call works as before.
- **`cx repo duplicates` lists a category that two repositories carry.** A category is an artifact too, and of two
  repositories with the same category the one that comes first in `repos.json` has always been the one whose
  commands run. Only two lines in the middle of an index run's output said so; `cx repo plug` said nothing and
  `cx repo duplicates` did not list it - so the commands that ran could be another copy than the one being edited,
  unseen. The copy that is passed over is now kept in the index beside the one that is used: `cx repo duplicates`
  lists it and compares the two copies, and every index command (`cx --reindex`, `cx repo reindex`, `pull`, `plug`)
  says it at its end and names it in `duplicates` of its answer. It is kept under a key of its own, which no lookup
  reads: a server that was started before the change, and an older cMeta on the same home, read the index as before. Nothing is refused: the same copy runs as before,
  with either word of the setting `duplicate_uids`, and no index command fails for a category (a repository may carry
  a copy of one on purpose). `--fix` asks about it and Enter skips it; `--remove_identical` leaves it where it is.
- **`cx repo pull --site=<address>`: the repositories a cMeta site lists for you, on your machine.** A site that
  answers `/repositories.json` (a site of the general cMeta web server, from 2026-12-08) lists, for the person
  whose key asks, the site's own repositories they read (with the address of the site's git door) and the
  repositories the site runs on (with where each comes from). The command clones each one - or brings a clone that is
  here up to its branch, a fast-forward only - and registers it. The key comes from `--identity` (a key file,
  `<category>::<artifact>/<file>`, or a secret's alias - as for a repository of the Hugging Face Hub) or from the
  variable `CMETA_SITE_KEY`; it goes to the site in a header and to git in git's own environment (git 2.31 or newer),
  never in an address, a command line, a file of a clone or what is printed. A clone on another branch than the
  site's, or a folder that is there and is not a clone, is left as it is and named; every repository is tried and the
  command fails at the end with the ones it could not pull. An address is `https://...` (`http://` on this machine's
  loopback alone). Nothing else of `cx repo pull` changes.
- **`cx protection encode --key=<a person's key>` says what such a key is for.** A person's key seals no file: it
  opens the copies of the team keys that were made for it. Naming one with `--key` asked for its passphrase and
  then stopped with a Python error (`KeyError: 'key'`). The command now stops before it asks anything and says
  what does seal a file: a team's key (`cx protection.key status` lists them; `cx protection.key team <alias>
  --holders+=<the person's key>` makes one that this person alone opens), or a key of one's own (`--key_file`, or
  typed when no `--key` is given). `cx protection decode` answers the same way.
- **`cx protection.key status` shows a key under the name it has today.** A key keeps its UID when it gets a new
  name, and a record keeps the name the key had when the record was written: the holders of a team's key, and the
  line "I am", were listed under names that no key of the machine had any more. The listing now shows the name
  such a key has on this machine today (with one key named, "recorded as ..." beside it). In the answer for code
  the recorded name stays where it was (`key`, `identity`) and the name of today is added beside it (`now`,
  `identity_now`) when the two differ. A key that is not on the machine is shown as recorded.
- **`cx protection.key status` reads as a list.** The listing was a `cMeta info:` line per fact, with the holders
  of a team's key on one long line. It is now the command's own answer: `Self key:` (who this machine says it is,
  and what says so), then `All keys:` (`Key:` when one key is named) with a block per key and one holder of a
  team's key per line. A holder is a person's key for which a copy of the team's key is kept: each holder opens
  the team's key with its own private half. What the command returns to code is unchanged.
- **The error page of the cMeta server follows the theme.** With the dark theme the bar was dark above a white page
  in the browser's default font: the error page had no style of its own. It now reads the theme every page shares
  (`cmeta.theme` of the browser), as the bar does, follows a change of it at once, and shows the message in a box.
  Without the bar (`page_header: no`) it does the same.
- **macOS: downloads verify against the roots macOS trusts.** Python's OpenSSL on a Mac (uv's Python, which
  `uv tool install cmeta` takes, and python.org's) verifies servers against `/etc/ssl/cert.pem`, Apple's copy of an
  old list, not what the system trusts: a download whose chain ends in a newer root failed with "self-signed
  certificate in certificate chain" where curl and Safari passed (an archive of Intel's storage, on macOS 27.2).
  At its start the engine now gives its Python, and every process it starts, a file of the roots macOS trusts
  (`SSL_CERT_FILE`): `macos-trusted-roots.pem` in the cMeta home, made from the system's two keychains of roots with
  Apple's own `security` command - each certificate kept only when the system's verifier trusts it - and made again
  when a keychain changes (a macOS update, a root an administrator adds). Nothing is kept in cMeta and nothing is
  downloaded. It acts only on macOS, only when `SSL_CERT_FILE` and `SSL_CERT_DIR` are not set and Python would read
  Apple's copy or no file; `CMETA_SYSTEM_ROOTS=off` switches it off. `cx --version` says which roots are in use
  (`cMeta TLS roots:`, and `tls_roots` with `-j`). Making the file takes a fraction of a second, once; a start after it costs two `stat` calls.
  Linux and Windows are not affected.
- **A link that is followed changes nothing (the cMeta server).** Every page asks `misc.same_origin` before an
  action with a side effect - a save, a deletion, a new artifact, a folder opened on the machine. It was true for
  any request that a browser did not mark as coming from another site, and so for a link in a mail, a chat or a
  document (a browser marks it "none", and marks nothing at all on a plain-http server reached by a name of the
  network): the address of a changing action, followed by a person whose browser the server lets in, ran that
  action with their rights. It is now true for a page's own call only: a POST as before, and a GET when the
  browser says it is the page's own (`Sec-Fetch-Site: same-origin`) or, where it says nothing, when the Referer
  names this server. The pages call their actions by POST and are not affected; a program that changed something
  through a page with a GET sends a POST.
- **Nothing is sealed with an empty key, at any level.** No command of 0.46.0 seals with an empty key or passphrase
  (an empty file, an empty line, an unset variable and an input that ended are each refused). The functions below
  the commands took any key, though, and a page or a task that calls them could have sealed a file that opens for
  whoever presses Enter. `seal_stream`, through which every way of sealing passes, now refuses an empty key and one
  of white space alone. Opening is not refused: a file sealed so elsewhere still opens, to be sealed again.
- **A new passphrase of spaces alone is refused** (`cx protection.key person`): eight spaces passed the check of
  length. A key that was made with such a passphrase still opens.
- **`cx protection.key team` asks where the recovery copy goes.** A person at the console who gives no `--out` is
  asked for a new file for the copy; Enter alone writes none, as before. Nothing is asked of code, of a page, with
  `-q`, with the input closed, or when the key comes from a vault's file (`--key_file`). The place - asked or given
  with `--out` - is refused when it is inside a repository of this cMeta home (the key in clear would be copied and
  synced with it) or when its folder is not there (said before anything is made, not after).
- **The tests of sealed files run in a cMeta home of their own.** `tests/internal_repo_tests/test_protection.py` ran
  in the home of the machine, reading it only. A home that another installation of the engine indexed keeps that
  installation's categories, so beside an older installed cMeta the category of the tree under test was "not found"
  and the file ended with 3 failed, 12 skipped and 2 errors of 17. The file now makes a home for itself, as the tests
  of keys do. The engine is not changed.

## 0.46.0
- **Files sealed with a key: the category `protection`, and the extra `cmeta[secure]`.** A file is sealed into a
  file nobody reads without the key, and opened again: `cx protection newkey --out=my.key`,
  `cx protection encode notes.txt --key_file=my.key` (it makes `notes.txt.fpk` - file protection by key; the file itself stays),
  `cx protection decode notes.txt.fpk --key_file=my.key`, `cx protection info notes.txt.fpk` (what a sealed
  file says of itself, without a key). A key is generated - 256 random bits as 43 characters - and comes from a
  file, from the variable `CMETA_PROTECTION_KEY` or from a hidden prompt, never from the command line; what may be
  said of a key is its fingerprint. A sealed file is 89 bytes longer than its content, is sealed and opened one
  chunk at a time whatever its size, and can be bound to a place (`--place`). Another key, a changed byte, a cut
  file, another place and an output that is there already are refused, and a refusal leaves what was there as it
  was. It needs libsodium, which cMeta itself does not: `pip install "cmeta[secure]"` brings PyNaCl (libsodium
  inside; no compiler, no administrator), else the system's own libsodium is used through `ctypes`
  (`CMETA_LIBSODIUM` names a library file). Where neither is there, `cx protection check` ends with 1 and says what
  gives one on that system, `info` still reads a header, and nothing else in cMeta is affected. The extra is not part
  of `cmeta[all]`: PyNaCl has no ready package for free-threaded Python 3.13 and 3.15. `cx protection selftest`
  checks the format on a machine with every libsodium it reaches. On Linux a library that Python's own search
  does not find (Alpine with a Python that is not the system's own) is asked for by its name, and a library older
  than 1.0.14 is said to be too old and passed over. The first piece of protected repositories: repositories whose
  files are sealed are not there yet.
- **Keys kept as artifacts: the category `protection.key`.** A person's key is a pair of halves
  (`cx protection.key person my-key`): the public half, no secret, in the artifact's `_desc.yaml`; the private half
  a file of the artifact, sealed by a passphrase at the cost of a typed password, or a plain file with
  `--no_passphrase` for a machine of one's own; `--public=<half>` keeps only the public half of a person whose
  private half is elsewhere. A team's key (`cx protection.key team <alias> --holders+=<person key>`) is a generated
  key written nowhere in clear: the artifact keeps its fingerprint and one copy per holder, sealed for that
  holder's public half (91 bytes); `--out=<file>` also writes the key for a vault and `--key_file=<file>` takes one
  back from there. `give` makes a copy for one more holder and needs the key of someone who holds it; `take`
  deletes a holder's copy. `cx protection encode / decode --key=<team key>` seal and open a file with it. Who I am
  is said, never guessed: `--identity`, the variable `CMETA_PROTECTION_IDENTITY`, or `protection_identity` of the
  default config. A passphrase comes from a file, a variable or a hidden prompt, never from the command line. No
  command prints a key and no answer holds one: code of the same process hands over a dictionary (`into`) and
  finds the key in it. `cx protection.key identity <person key>` (or `--default` when a person's key is made) says
  once which key is mine on a machine. `cx protection.key selftest` runs its checks in a throwaway cMeta home. The
  guide is `docs/protection.md`.
- **Python 3.15 for a machine without a Python.** `docs/installation.md` and the README name the range
  `--python ">=3.9,<3.16"`: every compiled dependency of `cmeta[server]` has ready packages for 3.15 now (PyYAML
  had none in October 2026, which is why the range stopped below it).
- **A place is for a generated key only.** The salt of a file sealed for a place is worked out from the key; with a
  typed password it would let a guess be checked at once, without the cost that guards a password. Sealing with a
  typed password and a place is now refused (`cx protection encode` never did it: it takes generated keys only).
- **A hidden prompt no longer waits when a command's input is closed (Windows).** `utils.sys.read_hidden` took the
  null device for a console, because Windows answers `isatty()` with True for it, and waited for a key that nobody
  types - a command started by a program with its input closed never ended. The new `utils.sys.console_input()`
  asks the console itself on Windows; `read_hidden` and the two protection categories use it. Linux and macOS
  behave as before.

## 0.45.7
- **One UID names one artifact, at every kind of index run.** Two folders with the same UID - a folder copied by
  hand, a file sync that brought back an artifact that had been moved to another repository, two repositories that
  ship the same artifact - were treated in two ways. The full `cx --reindex` stopped with an error ("ambiguity") at
  the first such folder and built no index, one folder per run. An incremental run (`cx repo pull`, `plug`,
  `cx repo reindex`) let the repository indexed last take the UID without a word: which copy `find` answered
  depended on what had been pulled last, and the duplicates were noticed only when a full reindex failed. Now every
  run picks the same copy: the one in the repository that comes first in `repos.json`, and inside one repository
  the folder whose name sorts first (the folders of a category are scanned in the order of their names, not in the
  file system's). The other folder is left out of the index with its alias. The run goes on, says every case in a
  `cMeta warning:` line that names both folders, ends with what to do (remove one of the two, or give one a UID of
  its own, then `cx repo reindex` for the repository of the folder that was changed), and lists the cases in
  `duplicates` of its answer (`repos.index`, `cx --reindex`, `cx repo reindex`, `pull`, `plug`). It is not an
  error: the index is whole. A record whose folder is gone or holds another artifact now (an artifact moved by
  hand) is replaced as before, without a warning, and the alias it had now leaves the index with it. The folders
  left out are kept in the index file of their category under a key of their own, `left_out` (a file without such
  folders is as it was, and an older engine reads both): when the record of their UID leaves - its folder deleted
  with `cx <category> delete` or by hand, its repository unplugged or indexed again without it - the first of them
  that still carries the UID takes its place at once, so an artifact moved from one repository to another and
  synced or pulled one repository at a time is never lost from the index. `cx <category> reindex <artifact>` keeps
  its own answer for one UID in two folders: an error that changes nothing. `_find_artifacts` leaves such a folder
  out when asked with the optional word `leave_out_duplicates`; without it a scan answers the error it always did.
  Tests: `test_integration_index_one_uid.py`.
- **One UID in two folders: strict when asked, and settled with one command.** The setting `duplicate_uids` of the
  config default (`cx config set default --meta.duplicate_uids=error`; the environment variable
  `CMETA_DUPLICATE_UIDS` goes first) says what such a UID means. `warn`, the default, is the behaviour above: the
  copy in the index is used and every index run that meets the UID says so. `error`: an artifact whose UID another
  folder carries cannot be used - a lookup of it, by alias or by UID, fails with both folders named and the cure -
  and an index command (`cx --reindex`, `cx repo reindex`, `pull`, `plug`) that met one ends with an error, while
  the index it wrote is complete and every other artifact works. The setting is read only when such a UID is met,
  so a run without one pays nothing. `cx repo duplicates` lists every such UID from the index alone, with the two
  folders and their repositories, and compares the copies file by file (identical, or which files differ and the
  newest change on each side). `--fix` asks, one UID at a time: give the copy left out a new UID (both stay, as two
  artifacts - only the UID of the `artifact` key of its meta file changes, every other byte stays), move the copy
  left out to the trash, keep the copy left out and move the one in the index to the trash, skip, or quit; the
  repositories concerned are indexed again after each answer. A copy is never deleted: it is moved, on the same
  disk, into the artifact `cmeta-duplicate-uids-trash` of the local repository, with a note of where it was.
  `--remove_identical` asks nothing and moves only the copies identical to the one in the index. `--fix` needs a
  person at a terminal and is refused with `-q`. An index command that met such a UID offers at a terminal
  `Resolve them now (cx repo duplicates --fix)? [y/N]`; with `-q`, or without a terminal, nothing is asked.
  Tests: `test_integration_duplicate_uids_strict.py`.

## 0.45.6
- **`--load_files` on a command line.** `cx <category> find <name> --load_files=_desc` (and `read`) loaded nothing: a
  word of a command line is text, and `utils.files.load_files` walked it letter by letter (`_`, `d`, `e`, `s`, `c`).
  Text is now one file name, whole - nothing is split at a comma or a `;`, which a file name may hold. Several files
  are a list, as everywhere on the command line since 0.45.3: `--load_files+=_desc --load_files+=README` (each value
  whole). A list from the Python API is unchanged. A test in tests/test_utils_files_load_files_text.py.
- **`cx <category> info <alias> --plain` names the category with its UID, and `-b` puts the reference in braces.**
  `--plain` (and `--qplain`, in double quotes) printed and copied `<category>::<alias>,<UID>`; they now give the full
  reference `<category>,<UID>::<alias>,<UID>`, which stays valid when a category is renamed or another repository
  has one of the same name. `-b` (`--braces`) gives that full reference in braces,
  `{{{<category>,<UID>::<alias>,<UID>}}}` - alone, with `--plain`, or inside the quotes of `--qplain`. Without these
  words `info` prints `{{{<category>::<alias>,<UID>}}}` as before, and `--cref` the `cRef=...` form.

## 0.45.5
- **`cache clean` refuses a word it does not take.** It removes, and a word it did not know was ignored: `cx cache
  clean --unfinished --dry_run` removed the unfinished entries (clean has no dry run). Any word other than its own
  (`--crashed`, `--failed`, `--broken`, `--unfinished`, `--all`, `--duplicates`, `--force`, `--tags`, `--match`, the
  name) now stops it before anything is removed, and the error names its words and `cx cache list` to look first.

## 0.45.4
- **Cleaning a folder goes past an entry it cannot remove.** `utils.files.remove_files_and_dirs_in_path` - what cleans
  a build folder, a download folder, a test's sandbox - stopped with the exception of the first entry it could not
  remove (a file in use on Windows, a file of another account) and left everything it had not reached yet: a sandbox
  kept more than twenty thousand files beside a few of an installer that had run as an administrator. It now removes
  every other entry and returns an error that says how many entries stayed and names the first one, with their paths
  in `left` (as they were given: no extended-length prefix, and no folder that stayed only because it holds such an
  entry). A caller that checks the result stops with that message, where it stopped with a traceback before. An entry
  that stays is tried once: the tries with pauses, meant for a short lock of an antivirus or an indexer, go to the
  first three such entries only, so a tree of files nobody here may delete takes no second for each; there is no pause
  after the last try any more. On Windows the walk goes through the extended-length prefix, so entries beyond 260
  characters are listed on a machine without long-path support too. Tests: `test_utils_files_remove_in_path.py`.
- **A removal changes no rights of what stays, and removes a tree made read-only (Linux, macOS).** Before a removal
  the engine cleared the read-only attribute by setting an entry's rights to "owner may write" - right on Windows,
  where that attribute refuses a delete; elsewhere it took every other right away, so a folder that could not be
  removed was left unreadable to its owner. There the rights of an entry do not decide whether it can be removed (its
  folder's do), and they are no longer touched: a folder its owner may not write to (a module cache, a build system's
  outputs - every folder read-only) is given that right for the removal of each entry and gets its rights back, so
  such a tree is removed where the removal stopped at its first file. On Windows a read-only file that stays (in
  use) is read-only again afterwards.

## 0.45.3
- **Lists of whole items on the command line: `--key+=value`.** An alias may hold commas and `;`, and a path may hold
  both, so a list written in one value (`--connect="a;b"`, `--key,=a,b`) cannot always say where an item ends.
  `--key+=value` appends one whole item to a list - nothing in it is split - for any key of any command, category,
  task or tool, nested keys too (`--meta.tags+=x`): `--connect+="demo.person::Kim Doe, joined Example Co; 2026"
  --connect+="demo.organization::Megacorp,<UID>"`. A value the key got before without `+` becomes the first item
  (`--key=a --key+=b` -> `['a', 'b']`), and `--key=value` alone stays a value, exactly as before (a plain value given
  twice: the last one, as before). A parameter that a category (`cli_params` of a command in its `_cmeta`) or a task
  (`cli_params` in its `_desc`) describes with `type: list` gets a list from one plain value too - `['value']`, never
  split - and its allowed values are checked item by item; nothing in the engine is declared so, so every command
  reads its words as before. An environment variable keeps its own `+`, in FRONT of its name: `--env.+PATH=<dir>`
  adds `<dir>` to `PATH` as before, and `--env.+PATH+=<d1> --env.+PATH+=<d2>` adds several, each whole;
  `--env.PATH+=<dir>` is a list, so `PATH` becomes `<dir>` alone (documented in docs/using-cmeta.md, with the shells:
  `+` needs no quotes in cmd, PowerShell, bash or sh - measured - and Windows PowerShell splits a one-dash word with a
  dot, `-env.PATH=x`, so nested keys take two dashes there). Tests: `test_cli_append_lists.py` (the parser, a
  described list end to end, `--connect+=` with aliases that hold commas and `;`).
- **A config key that only looks like a secret.** /settings and /cmeta.configs never show the value of a key whose
  name looks like a secret's (`*token*`, `*_keys`, `*secret*` ...), so `max_context_tokens` (a number),
  `browse_search_skip_keys` (a list of key names) and `browse_file_search_secrets` (yes/no) showed "(hidden)". The
  artifact that reads such a key now says `secret: false` in its configs block, and the value is shown on
  /cmeta.configs and /settings; `secret: true` from any artifact wins; a key no artifact declares, a key under
  another key and a key set here that nothing reads are judged by their names as before. The engine's
  `browse_search_skip_keys` and `browse_file_search_secrets` say so. Tests in `test_cserver_configs.py` and
  `test_cserver_settings.py`.
- **cserver: a page's request for JSON gets the error as JSON when the engine's call fails.** The home page showed
  "Could not load the page list: SyntaxError: Unexpected token '<'": the cserver answered a failed call of a page's
  own request (`?native_action=...`) with its HTML error page, and with JSON only when the query said `force_json`.
  It now answers JSON whenever the gate's own rule says a machine asks (`native_action`, `force_json`, `out=json`, an
  Accept of JSON) - for a refused api_key too - holding `return` and `error`; a page asked for in a browser still
  gets the error page (status 200, as before). /projects says what an answer that is no JSON said (an older server)
  instead of a parser's error. Tests: `test_cserver_native_action_json.py` (2 of its 3 fail without the change).
- **An alias may hold commas, everywhere.** The engine always read a name by its LAST comma - the part after it is
  the UID only when it is a valid one, otherwise the whole name is the alias (`Kim Doe, joined Example Co,
  20260922,<UID>`) - but its pages cut such an alias at a comma of their own: /browse searched for
  `demo.person::Kim Doe, joined Example Co, 20260922` as "kim doe", left a connection by such an alias
  unresolved (and its graph edge out), refused to save a `_cmeta` whose `artifact` is such an `alias,UID`, and its
  pickers (browse.js) matched the last part of a name; /cref listed an entry under the first part of its category,
  /cmeta.configs named a config, /projects found a button named by a title with a comma, and the engine's
  `_config_call` read the config category - each by the first or the last comma. All of them now read a name by
  the engine's rule, in one place: `cmeta.utils.names.split_cmeta_name` (new), which `parse_cmeta_name` now reads
  through - its answers unchanged, compared with the old code for thousands of names. The search of /browse also
  takes a pasted `{{{cRef}}}` with spaces in it as one cRef, a quoted alias after `::` (`cat::"a, b"`), and a UID
  alone after `::`.
- **The pages take a comma in a new name.** /browse's create and rename and /projects' names refused one ("a cRef
  cannot hold it"); they take it now, as `cx add` and `cx move` always did. /projects still makes a button's name
  from its title without commas, as before.
- **An alias with a UID after its last comma is refused.** By itself such a name reads as `alias,UID`, so an alias
  like `notes,0123456789abcdef` (made by writing its own UID after it) could never be named by its alias: `create`,
  `move` and `copy` refuse it (`migrate` takes no UID in the new name at all), and so do the pages. A folder made by
  hand with such a name is still indexed and found by its UID. New: `cmeta.utils.names.alias_ends_with_uid`;
  `is_valid_cmeta_alias` (a category's alias) refuses it too.
- **A meta whose category has no UID no longer stops a reindex.** A `_cmeta` with `category: <alias>` alone (a hand
  edit, or a save from /browse, which allowed it) made the reindex of its category fail with `KeyError: 'uid'`; the
  artifact is skipped with a warning, as one without a category always was. /browse refuses to save such a category,
  or its UID beside another alias - the index would drop the artifact.
- **`index` of a folder made by hand takes the UID of its meta in lower case**, as every other way does.
- Tests: `test_utils_names_comma_aliases.py` (the rule, the old answers of `parse_cmeta_name` for every combination),
  `test_integration_comma_aliases.py` (create, find by every form, update, connect both ways, `{{{cRef}}}/path`,
  move, copy, migrate, delete, `index`, reindex, the command line), `test_cserver_comma_aliases.py` (/browse search,
  connections, graph, the `_cmeta` check, create and rename, /cref, /cmeta.configs, /projects, browse.js under node);
  23 of them fail on the code of 0.45.2. 0.45.2 among the starting versions of the release tests.

## 0.45.2
- **The cserver finds its templates and static files from its own folder.** It looked for them by the relative
  name `src`, so only while its current folder was its own: a server started from another folder, or one left in
  the folder that an upgrade in place had deleted under it, answered every page with a template (`/`, `/projects`,
  every page of a category) with 500 - `TemplateNotFound`, `favicon.ico` missing - after the sign-in too. Restart a
  server after an upgrade all the same: what it starts begins in that folder.
- **Deleting an artifact whose folder is in use is refused whole on Windows.** A program with its working directory
  or a file open in the folder (a server started there, a terminal, a Far panel) made `delete` take the files and
  leave the folder and its index record ("artifact already exists" at the next `add`). Every folder is tested
  before any is deleted, as `move` does since 0.45.1, and nothing changes: "in use - nothing was deleted".
  `--ignore_in_use` deletes what can be deleted, as before. A folder under cMeta's own lock (a cache entry being
  built) is left to that lock and its "locked by another process". Linux and macOS delete such a folder whole, as
  they always did.
- **0.45.1 among the release tests' starting versions.**

## 0.45.1
- **An artifact in use is never moved, renamed or migrated.** When a program uses an artifact's folder - its
  working directory is in it (a Far or mc panel, a terminal, an AI session) or it has a file of it open - `mv` and
  `migrate` stop before anything changes and say so: on Linux and macOS with the programs named (from /proc, or
  lsof); on Windows the system refuses the rename, and every folder of a wildcard is tested before any is moved.
  Before, on Windows such a move reported an error yet left a full copy under the new name and an emptied
  original that the index still named, and on Linux and macOS the program was left in a folder that went
  elsewhere. A folder is now renamed on its own file system and copied to another one either completely (the copy
  checked, then the source removed) or not at all; a folder made for the target is removed again when nothing is
  moved. `--ignore_in_use` moves it anyway on Linux and macOS. A copy (`cp`) is not stopped. The pages' Move,
  Rename and Delete (/browse, /cref), which Windows already refused for a folder in use, now name the programs
  and refuse on Linux and macOS too. New in
  `cmeta.utils.files`: `processes_in_folders`, `move_folder`, `rename_refused`, `same_file_system`. Tests with a
  real program holding the folder (its working directory, an open file), a wildcard, another file system.
- **A rename stays in its repository, whatever the folders of its path are called.** `cx <category> move <artifact>
  <new alias>`, `cx <category> migrate` and `copy` within one repository found the artifact's category folder as
  the FIRST folder of its path named like the category: for a repository inside another one's folder of that name
  (a test home inside a `log::` artifact, a nested repository) or a repository folder named like the category, the
  wrong folder - and the renamed artifact left its repository. The category folder is now found as `create` makes
  it: the full path of the artifact's repository (its `subdir` included) joined with the category alias, the shard
  folders below it (so a shard folder named like the category is never taken for it) - no folder is guessed from
  names, and there is no second way: an artifact that does not lie in that folder is an error that moves nothing.
  A move into another repository is unchanged. Tests: a home nested under a `log` folder, a sharded category whose
  repository, category and shard folders share one name (move, migrate, copy), a repository with a `subdir`, a
  move to another repository and back, a rename into a name that exists, an artifact outside its category folder,
  a category without an index, a repository with its own sharding of a category, a migration and a copy into
  another repository, several artifacts moved at once, and `.` (the artifact of the current directory) in those
  layouts.
- **The concepts every change keeps, written down.** `docs/design-concepts.md` (in the published guides) and
  `AGENTS.md` §5.3: cMeta is a connector and an adaptor (never a replacement), backwards compatible by extension
  (a new key, command, flag or API version beside what exists), following the version of what it wraps, working
  on old and unseen systems (reduced functionality rather than a failure), and never guessing - with how things
  are found (`alias,UID`, the repository's record, an artifact's folder as `create` builds it, `.` matched
  against the records). The skills `add-plugin` and `add-cserver-plugin` end with the same check.

## 0.45.0
- **One address to change for this machine's cMeta server: `cserver_url`.** `cx <category> find <artifact> --url`
  (`cx . info --url`) printed `url_cserver_info` of the config `default`, else `http://127.0.0.1:8004/far?hcref=`,
  whatever `cserver_url` said - so a server reached by its name (a hub on its Tailscale address) had two keys to
  set. Unset, `url_cserver_info` now follows `cserver_url` (its `/far?hcref=` page), the address `cx utils view_cref`
  already used; an explicit `url_cserver_info` and `CMETA_SERVER_INFO_URL` still go first. Both keys are described
  on /settings and /cmeta.configs.
- **A page may pass a web server of its machine through (`cserver_proxy`).** A page category whose `_desc.yaml`
  declares `cserver_proxy: {sub: <word>}` has the sub-paths of its page under that word (`/<page>/<word>/...`) passed
  to the address its api answers to the command `upstream` (`{'url': 'http://127.0.0.1:3000/grafana/ui'}`, asked again
  every few seconds): every method, the query, the body and the headers - this server's own session cookie stays here
  - and the answer back as it came (Set-Cookie more than once); a redirect to the upstream is made relative, so the
  browser stays on this server; 502 when nothing answers. It runs behind this server's password gate and api keys like
  every page, so a tool of the machine that listens on 127.0.0.1 (Grafana) is reachable through the cserver - from
  another machine of the tailnet too - without being opened to the network. Pages know it from `misc.cserver_proxy`.
  Only a category that declares it is concerned: every other page and file is served as before (a request other than
  GET or HEAD to a page's file: 405 as before). No new dependency (the standard library's http.client).

## 0.44.1
- **A repository's registry record is no longer a way around a scope (`cserver.browse`).** The record of a
  repository - an artifact of the category `repo` - has the whole repository as its folder. A request with a scope
  (`hide_repos`, a clearance) could name it (`repo::<alias>`) and, on a host that opens the file browser to its
  signed-in readers (`misc.browse_files`), list and read that repository's files through it, whatever the scope
  hid. Now a registry record is served to a browser on the server's own machine, or on a personal server whose
  config says `browse_files: yes` - and never under a scope: it is not resolved, not shown by a search, and gives
  no files. Artifacts are read as before. A host with signed-in readers should upgrade.
- **`cm.packages.get` finds a package whose module is not named as its distribution.** `python-dotenv` is imported
  as `dotenv`: `get('python-dotenv')` failed the import, ran pip for nothing and answered "Installed ... but
  cannot import it". Now, in `get`, `get_async` and the settings of `get_all`: `import_name=` names the module
  outright, and without it an installed distribution's own record says what to import (`top_level.txt`, else its
  files) - no pip run for what is installed, and the version comes from the distribution when the module carries
  none (`Packages.import_names(name)` lists the modules). A name that imports as it is works as before.

## 0.44.0
- **The sensitivity scope of a call: `clearance`, `allow_repos`, `write_repos` beside `hide_repos`.** For a server
  that lets people in - a site with users, an API, an agent's key - on top of everything as it was: without any of
  these keys a call finds, reads and writes exactly as before, and no existing repository needs a change.
  **Labels.** A repository declares its sensitivity label with `sensitivity:` in its `_cmr.yaml` - `public`,
  `general`, `confidential`, `highly-confidential`, the four labels of Microsoft 365 (`internal`, `private`, `conf`,
  `conf-high` and `restricted` are read as synonyms) - or `personal`: what belongs to a person, above the four. **A
  repository without a label is public** (a server sets `default_sensitivity` for the unlabelled ones it serves:
  `general` for Microsoft 365's default marking, `personal` to show none of them); a word the engine does not know, a
  repository of secrets without a label and the machine's own `local` repository (its logs, caches and config
  artifacts) are above every clearance too, the engine's `internal` repository is public (the categories live
  there). An artifact may raise its own label with `sensitivity:` in its `_cmeta`, never lower it. A label edited in
  `_cmr.yaml` counts at the next call, without a reindex.
  **Reading.** A call with a `clearance` (a control key of `cm.access`, a flag of every command:
  `--clearance=general`) does not find, list or read the repositories and the artifacts labelled above it; a
  repository named in `allow_repos` is read whatever its label - a named grant, the way to another person's personal
  repository -, though never an artifact that raised its own label above the clearance; `hide_repos` wins over both.
  The clearance `personal` is the server owner's: it reads everything on the server (every person's personal
  repositories included) - for the owner alone; a word that is no clearance is refused, never read as everything.
  A nested call only narrows: a wider clearance, a grant or a lower default asked inside a cleared call count for
  nothing.
  **Writing.** `write_repos` names the only repositories the call may write into (`none` = no write at all), and a
  repository hidden from the call is never written into: create, update, delete, move and copy are refused before
  anything is touched. A connection is a write on both sides (`--connect` needs the other artifact's repository
  too; `--ct` writes this side only), and under a clearance a link between labels is written on the higher side
  only - the name of an artifact never lands in one labelled below it -, a move or a copy never lowers an artifact's
  label, and a call with a write scope manages no repository (`cx repo pull`, `create`, `unzip`, `unplug`, `delete`).
  **The machine's settings** are read and kept by the code that serves a call, whatever its scope: a call into the
  `config` category that carries none of these keys itself (made by a category or a page, never the request a
  server forwards for a person) runs with the scope set aside; `cm.repos.suspend_scope()` does the same for a
  server's own bookkeeping.
  **For a server.** `cmeta.repos.scope_for(record, default_sensitivity=...)` turns a person's record (`clearance`,
  `repos: {alias: none | read | write}`) and the site's default label into those keys - what a page, an API or an
  agent's key passes with every request it makes for that person; `cm.repos.scope_table(scope)` and **`cx repo
  scope --clearance=... --allow_repos=... --write_repos=...`** say for every repository its label and whether such a
  call reads it and writes into it, and why - for a page of users and their rights. `/browse` and the configs page
  follow the clearance of their request; the page's saves, new artifacts, moves, renames, deletions and links ask
  the write scope of the request beside its own grant (`browse_edit`), and its own bookkeeping in `local` (the
  trash, the file index) is done with the scope set aside.
  Measured on a home of 4,800 artifacts: no difference without a scope or with `hide_repos`; a clearance costs one
  file status per repository per request (about 0.3 ms for 18 repositories).
  The new guide **[Sensitivity and access: cMeta for organisations](docs/sensitivity.md)** says it from the
  beginning: what to label, what a server keeps per person and passes per request, what a person gets, the rules of
  writes and of organising repositories; the agent skill `.claude/skills/sensitivity-and-access` the same for AI
  agents.
- **Tags typed on a phone.** On Android the keyboard of a field of tags showed an arrow instead of Enter, and the arrow
  only moved on, so a tag typed on the artifact page or in /browse's panel never got in. Those fields now ask the
  keyboard for an Enter key (`enterkeyhint`), take an Enter a phone's keyboard reports by its key code alone, and keep
  what a field holds when it is left; the fields of the lists (connections, AI uses) read a typed `;` from the text
  itself (a phone's keyboard names no key for it).
- **The home page reads tags written as one text.** A page category whose `_cmeta` holds its tags as one text with
  commas (`tags: cserver,web,demo`) had every letter taken for a tag on its card; the text is now split at its commas.
- **The artifact page renames and deletes an artifact.** Beside "Move to ...", **Rename ...** gives an artifact a new
  name - its folder renamed in one step where it is: the same UID, files and repository, so a cRef that carries the UID
  keeps working; the dialog shows the new cRef as one types - and the page opens at its new cRef with Undo (the name it
  had). **Delete ...** asks first, in a red dialog whose button stays grey until "Yes, I am sure" is switched on; the
  artifact's folder then goes into the trash of this machine (`tmp::local:cserver-browse-trash`, or the `cache` category
  where a home has no `tmp`), one folder per deletion with a note of where it was, and its record leaves the index; the
  page is replaced by a note with Undo, which puts the folder back and indexes it again. The rules of "Move to": a
  viewer who may write to the artifact (a browser on the server's own machine, `browse_edit`, or a host's grant), a
  request from a page of this server, never keys or secrets, never the engine's own repository; a folder in use (a
  shell, Far or an AI session in it) is refused with nothing changed, and so is another disk than the trash's, a
  permanent artifact (`permanent: true`) and a name another artifact of the category has. The actions are /browse's
  (`rename`, `delete_artifact`, `undelete_artifact`) and the dialogs are in its `files/js/move.js` (`cmetaRename`,
  `cmetaDelete`) for the other pages to use.
- **`cx utils cref` takes the path inside the artifact after the cRef, exactly.** `<cRef>/<path>` and
  `{{{<cRef>}}}/<path>` - the way memories, records and docs write a place; `\` as well as `/`, after a bare name
  too - print that file or folder and return it in `path`, with `paths` holding one per artifact that has it (a cRef
  with wildcards answers with the artifacts holding the path, in the same order). Nothing is guessed: the path must
  exist as written (no part of it dropped, no extension added), `..`, another drive and a name with `:` on Windows
  are refused, and so are text around a `{{{cRef}}}`, a path inside its braces and a path of the file system in the
  place of a cRef - each with what to write instead; a path and `--search_text` / `--search_file_names` do not go
  together. A cRef alone answers as before and every option goes through; `--far` opens a folder whose name holds a
  space too. **`cx utils smart_cref`** is `smart_find_by_cid` under the same kind of name: the lenient reader of a
  cRef inside a line of text (the longest existing part of a path, a path of the file system as it is).

## 0.43.0
- **`cx repo pull hf://<owner>/<name>`: a cMeta repository kept on the Hugging Face Hub, pulled by its API.** With
  the standard library alone - no git, no git-lfs, no `hf` CLI, no package: the files of the revision
  (`hf://<owner>/<name>@<rev>`, `hf://models/...`, `hf://spaces/...`, or the page's address) fetched in parallel and
  each checked against the digest the Hub names, into `repos/hf-<owner>@<name>`; `.cmeta-hf.json` in the folder
  records what was fetched, so that `cx repo pull <alias>` takes the changes alone (what the repository dropped is
  removed - and the repository indexed again, so that a dropped artifact leaves the index -, what was added locally
  stays); `cx repo status` names the repository, revision, commit and the sync. A public repository needs no token;
  a private or gated one takes the machine's (`HF_TOKEN`, the file of `hf auth login`) or, better, `--identity`: the
  alias of a token secret (cMeta AOps: its value is opened inside `cx secret call` at the fetch and never returned or
  stored), `<category>::<artifact>/<token file>`, or a token file - kept in the clone's registration and used by
  every later pull, as the git identity of 0.42.0 (`cmeta.utils.net.hf_*`; 5 + 4 tests).
- **A masked prompt for passwords and keys: `cmeta.utils.sys.read_hidden`.** A `*` per character typed, Backspace
  takes one back, Esc (or Ctrl-U) starts over, Enter ends; with `msvcrt` on Windows and `termios` elsewhere - both
  modules of every CPython on their platform, no dependency - and `getpass`'s plain hidden prompt where neither is
  there or the input is not a terminal. `cx utils hash_password` asks with it; the `secret` category of cMeta AOps
  too (6 tests).
## 0.42.0
- **`cx repo pull` fails at the end with the repositories it could not update.** Every repository is still tried -
  a failure never stops the others -, and when one could not be updated (local changes in the way, a conflict, a
  diverged branch, no network or key) the command now fails after the reindex with their list
  (`1 of 16 repositories not updated: <alias> (git pull: exit code 1) - the other 15 went through`, exit code 1); each
  failure is also told when it happens. Until now a failed `git pull` printed one warning line among the output and
  the command answered success, so a clone stuck behind local changes could stay unseen through several updates of a
  fleet. A clone with nothing to pull from - no remote, a detached HEAD (pinned at a commit or a tag), a branch
  without an upstream, a remote without any commit yet - is not a failure: an info line says why. A failed
  `--checkout` of several repositories no longer stops the ones after it either (one repository keeps its own
  error, as before). The Python answer lists them: `failed` and `nothing_to_pull`.
- **`cx repo pull --identity=<identity>`: a clone with a git identity of its own.** The identity is the alias of a
  secret of kind git or ssh (the `secret` category of cMeta AOps: the name and e-mail, the transport key, the signing
  key - asked through `cx secret settings`), a cMeta reference `<category>::<artifact>/<key file>` to a key kept inside
  an artifact, or a path to a key file. The clone runs with that key (`GIT_SSH_COMMAND`), the settings are written into
  the clone's own git configuration (`git config --local`: `core.sshCommand` with `IdentitiesOnly`, `user.name`,
  `user.email`, the signing keys), so every later pull, fetch, push and commit in it - by cx or by the person - uses
  the identity without being told again; the identity's name is kept in the repository's registration on this machine
  (`repos.json`, never in the shared `_cmr.yaml`) and `cx repo status` prints it. On an existing clone,
  `cx repo pull <alias> --identity=...` applies the identity before the pull. An identity belongs to one repository: a
  pull of every repository, or a pattern that matches several, refuses it. A wrong identity is refused before anything
  is cloned; nothing of a key's content is printed or stored. For a person with several GitHub accounts, and for
  colleagues who clone a company's repositories with their own keys.

## 0.41.1
- **The file index of /browse: what it reads, set per machine.** `browse_file_search_repos` (only these
  repositories) and `browse_file_search_skip_repos` (never these - the private ones of a shared site, for one) choose
  the repositories whose files are indexed; their artifacts are still found by their meta wherever the pages show
  them. The repositories the server hides from every page (`hide_repos`) and the categories /browse hides
  (`browse_hide_categories`) are never read. **The keys and secrets** - the categories and folders named `*crypt*`,
  `*secret*` or `*credential*`, and the key-like files (`id_*`, `*.pem`, `*.key`, tokens, passwords ...) - are read only
  where `browse_file_search_secrets: yes` (a personal machine of one user who wants to find them; the key-like files by
  their names, never their contents); until now the categories followed `browse_hide_categories` alone, so a server
  that lists everything to its owner (`none`) had its secret categories indexed by default. Turning the setting on or
  off rebuilds the index at the next refresh; the repository lists need no rebuild (a refresh adds and drops whole
  artifacts). `cx cserver.browse files` names the repositories and the secrets setting.

## 0.41.0
- **/browse searches the files inside the artifacts: `browse_file_search: yes`.** An index of the names of every
  file inside the artifacts of the machine (every repository, every category but the keys and secrets, the
  repositories themselves and a skip list of machine output - `browse_file_search_skip_categories`: tmp, cache, log,
  state, result, website, category, config - and the folders of `browse_file_search_skip_folders`: .git, .venv,
  node_modules, site-packages ...; dot-entries and symlinks never) and of the texts of the readable kinds
  (`browse_file_search_text`: markdown, text, yaml, json, csv, mail, html, scripts, and docx / pptx / xlsx through
  their XML - the first `browse_file_search_max_kb` KB, 256 by default; `browse_file_search_depth`, 10), kept in
  the result artifact `local:cserver-browse-files` (SQLite with FTS5, in the local repository: each machine builds
  its own; never a cache artifact). Two switches beside the search box, **file names** and **file contents**: the
  plain words of a query then also match an artifact whose files hold them - a part of a word inside longer words
  (`dash` finds dashboard: the word is looked up in the index's vocabulary, the terms found searched as one query;
  measured on a home of 25,000 text files: what a substring index finds, at a fifth of its size), `*` and `?` inside
  a word, a `"phrase"` of whole words, `-word`. `file:<name or glob>` (a file or folder by a part of its name or a
  glob on its path - any kind of file, by its name) and `text:<words>` work without the switches. Each row names
  the files that matched - the files that hold every word first, and those alone when there are some (the words the
  artifact's own meta holds aside); such an artifact ranks first (a file named by the words, then a file holding them
  as whole words, then inside longer words) - with a snippet of a text hit; the row's title and each file open the
  artifact's page on that file (its text shown, the Files expanded on it, the file highlighted), and Far / Folder /
  Shell open at the file (Far's cursor on it, selected in Explorer or Finder). The page's
  **refresh** (or `cx cserver.browse files --sweep`) builds the index the first time and sweeps it afterwards (every
  folder's time, every text file's size and time: what changed outside cMeta), in the background, the page saying
  how far it is and when the index was last made; `browse_file_search_refresh` makes the server do it by itself at
  its start or every so many minutes (never, by default); an artifact added, moved or deleted through cMeta is
  followed by itself (`browse_file_search_follow`). **statistics** shows what the index holds: the categories, the repositories, the
  kinds of files, the biggest folders and files, the `!AI` parts, the depths. `cx cserver.browse files` (--sweep,
  --rebuild, --clear, --wait, --stats), `cx cserver.browse query ... --names --texts`. Off by default; `hide_repos`
  and the pickers narrow a search, never the index: on a host that signs its readers in, each searches the files of
  what they may read, and the refresh, the rebuild and the statistics are for a browser on the server's own machine,
  for those the host names (`file_index_manage` in `misc`) or for everyone with `browse_files: yes` (a personal
  server). The keys are declared for /settings and /cmeta.configs.
- **A page inside a host's shell keeps to its box in dark mode.** /browse painted its dark background out to the
  window's edges (a shadow clipped to its own height) - right on the bare engine cserver, but inside a shell (the
  cTuning.ai site, a site of one's own) that band covered the shell's menu. A host that says `hosted` (or
  `ctuning_server`) in `misc` gets a page that leaves the window to the shell and never colours the body.

## 0.40.0
- **The cserver's sign-in in two steps (MFA): `login_mfa: yes`.** With a password and `login_email` (and the SMTP keys)
  set, the password comes first - it opens a half sign-in for 15 minutes and mails a six-digit code - and only the
  code then opens the pages, for as long as the password's tick says (a week, else 12 hours). No code is mailed or
  taken before the password (nobody can make the server mail), a session from before with one way in is asked again,
  and the failures of both count against the same address (`password_max_attempts`, `password_lockout_min`). Off by
  default: the password or the code alone, as before. A value of the session cookie is compared as bytes, so that a
  doctored cookie cannot break the gate. The mail names the machine and the address that asked, and under MFA says
  that the password was typed right (a code nobody asked for means someone else knows it). `login_smtp_password_file`
  may be a `{{{secret::<alias>,<UID>}}}/files/token` - a file of a secret artifact, found at startup on whichever
  machine (a cRef split at its comma by the command line is joined back). A mail that fails no longer counts as the
  address's one code a minute.
- **A bar above every page of the cserver.** On the left a menu of all pages - the home page's own list, read when
  the menu first opens, filtered as you type (a word ending with a dot, `my.`, keeps the pages whose name starts so),
  Enter or the arrows to open one, Esc to close - then the neuron to the home page and where the page is: the parts of
  its name, then its own title (`cMeta › my › dashboard`; a part opens the menu on its sibling pages). On the
  right the light / dark switch every page shares (`cmeta.theme`: the page turns with it, and the bar with a page's own
  switch) and Settings. It scrolls with the page (a page's own sticky bars stay where they are), fits a phone, and is
  above an error page too. `page_header: no` in the cserver config (read at startup; on /settings) keeps the pages as
  they were; a page that fills the window itself can ask for none (`no_page_header` in its html_meta). The neuron
  says Home (on the home page nothing follows it). Under the menu's filter, a **Customized** switch - the same as
  the home page's, kept in the browser - groups the pages in the sections of the home page's customized view, in
  their order, then the pages none of them names. The package now carries the `*.png` and `*.svg` files of the
  internal repository (the bar's neuron was the first: a PyPI install would have shown a broken image).
- **`/browse`: favourite categories.** A ★ Favourites picker left of Categories: the categories starred in the
  Categories picker (a star beside each count; its tick stays as it is), one click browses a category alone - with
  "+ new" there for a viewer who may write - and a star again takes it out of the Favourites alone. Kept in the
  server's config, `browse_favourite_categories` (the same on every device; their order on /settings); starring is for
  a viewer who may write everything, from a page of this server.
- **`/browse`: Hot tags.** A row above the Tags of the facets with the tags of `browse_hot_tags` (the cserver config:
  the same on every device, on /settings too): one click narrows the search by a tag, again takes it out; each shows
  how many of the results have it (grey at none, still clickable - the row stays when nothing is found). A viewer who
  may write edits them there: "edit" gives each a rename (✎) and a delete (✕), "+ tag" adds (commas between several),
  each change saved at once.
- **`/browse`: "clear tags".** The tags a search narrows by (picked from the facets) show first in the Tags row, each
  with its × to take it out, and "clear tags" takes them all out - the category, the repositories, the dates and the
  other words stay.
- **Sizes 1000-based**: the file sizes of `/browse` read kB, MB, GB (1000 bytes to the kB), as every size cMeta prints.
- **Tags edited one by one** on the page of an artifact (`/cref/`) and in the detail panel of `/browse`: "edit tags"
  gives each tag a rename (✎) and a delete (✕), "+ tag" adds one (commas between several), "as text" is the field of
  before (reorder, paste a list); each change is saved at once; "done" draws the page again with what changed (Esc
  leaves a box, Enter saves it). An artifact without tags opens the box of a new one at once.
- **`/browse`: Ctrl-click opens an artifact in a new tab.** The name of an artifact in the Search list and in the
  Browse table is a real link to its page (`/cref/<cRef>`): Ctrl-click (Cmd-click on a Mac), Shift-click, the middle
  button and "Open link in new tab" work as on any link, and do the same anywhere else on the row. A plain click still
  opens the artifact in the same tab. The links of the detail panel (connections, AI uses) open the other artifact
  in the panel on a plain click, and its page in a new tab on Ctrl-click.
- **"Move to": an artifact into another repository from `/browse` and from its page.** A Move button on every row of
  the Search list and the Browse table, "Move to another repository ..." in the detail panel and "Move to ..." on the
  artifact page (`/cref/`), for a viewer who may write. One dialog (`files/js/move.js`, shared by both pages) lists
  the repositories this viewer may write to - every plugged one, empty ones included, but the artifact's own, the
  engine's and repositories of secrets - with a filter and the last one used picked; the server (`move` /
  `move_targets` of `cserver.browse`) renames the folder in one step on the same disk, so a folder in use (a shell,
  Far, an AI session in it) is refused and nothing changes, refuses another disk (that move would be a copy and a
  deletion: `cx <category> move` does it), reindexes the artifact by its UID and puts the folder back if that fails.
  The name, the UID and the files stay, so every cRef keeps working; a note at the bottom offers Undo (the same move
  back). The engine's own repository is never a source or a target.

## 0.39.1
- **The words of a search read the values of the meta, never its key names, and leave the authorship out.** A
  name found every artifact, since every `_cmeta` carries it in `copyright`, `authors` and `generator.by`; and the
  word `control` found every record with a `control` key. Now a plain word (or `-word`) searches the alias, the UID,
  the tags and the values of the meta and of the `_desc`, without the values of the keys the cserver config's
  `browse_search_skip_keys` names (in both): `copyright`, `control`, `authors`, `contributors`, `generator`,
  `last_generator` and `artifact_defaults` by default
  (patterns on the dotted key or any part in front; `none` searches every value; declared for `/cmeta.configs` and
  `/settings`; a change takes effect at the next search). The key qualifiers (`authors:lovelace`, `has:priority`,
  `generator.method:task`) read every key as before, and the snippet of a result never comes from a skipped key.
  Every page that searches through `/browse` (the dashboard, the pages on its code) follows it.
- **A round "i" beside the search of `/browse`** opens the help of the patterns, which now says what the words read
  and names the setting above, with a link to `/settings`.
- **A button of the customized view can end its line** (`newline: true` in its `_desc.yaml`, "New line after it" in
  its dialog): the next button of the section starts a line of its own, so a section can hold several lines of
  buttons. `view_save` takes `newline`; Undo and restore keep it.
- **"+ Section" of the customized view of `/projects` asks for the section's name alone** and makes an empty section;
  it opened the dialog of a new button before. The section is kept by a small record of its own, an artifact of
  `cserver.projects` whose `_desc.yaml` holds `kind: section`, its name and its order (no title, page or address):
  it stays in its place, a button put into it lands there, it moves and is renamed with its section, and the `×` of
  an empty section in Edit removes it (Undo puts it back). `?native_action=view_section` (section); the view answers
  every section in order (an empty one too) and `markers`; a record is never counted, changed or moved as a button,
  and does not stop "Make my view". Pages that draw the view with `CmetaProjects.board` get it as they are.

## 0.39.0
- **The detail panel of `/browse` (the sub-view of the graph and the lists) is the artifact page in short, and
  edits in place.** It shows the texts of the artifact as `/cref/` renders them (README.md, `_info.md`, the file its
  view names; `?native_action=artifact` carries them, `texts=0` leaves them out; the artifact page answers
  `?native_action=texts`) - a viewer who may save files there edits each where it is read, and makes a missing
  README.md or `_info.md` the same way; its lists are **Connected with**, **Connected to**, **AI uses** and
  **Connected from**, each with the same picker as the artifact page (`files/js/picker.js` of `cserver.browse`,
  inlined by `cserver.cref` as `hl.js` is) and an `×` on every entry; and **the tags are edited in both views**
  ("edit tags", or "+ tags" when there are none: a field with all of them in order - add, remove, reorder - saved
  whole by `?native_action=tags`, the category's own update with `replace_lists`), for a viewer who may write to the
  artifact, from a page of this server. What a change said is shown in the panel drawn again.
- **`cx <category> info <alias> --plain`** prints and copies the reference without the braces,
  `<category>::<alias>,<UID>` - what the search of `/browse`, a picker of a page or `cx <category> find` takes
  (`{{{...}}}` stays the default, `--cref` the old `cRef=...` form); `--qplain` gives it in double quotes - one word
  of a command line, a name with spaces too.
- **The artifact page (`/cref/`) tells its connections apart:** **Connected with** (both `_desc` name each other -
  `cserver.browse` marks such connections `mutual` and the incoming ones `conn`), **Connected to** (this artifact's
  `_desc` only) and **Connected from** (the other's only), after the text for a reader and as lists in the technical
  details. Each list's field is now a picker: what is typed is searched as one types (the most recent artifacts
  first - the date in front of a name, else the last change), a pick becomes a chip, `;` or Enter takes the next,
  a cRef pasted whole is taken as it is; **Add** writes them - "with" on both sides (`link` of `cserver.browse` with
  `both`, as `--connect` does, where the viewer may write there), "to" on this one.
- **`cx utils view_cref <cRef> | .`** opens the page of an artifact (`/cref/<cRef>`, a `{{{cRef}}}/file` opens that
  file) on this machine's cMeta server in a browser started detached, on Windows, macOS and Linux; `.` is the artifact
  of the current directory. Where the server is: `cserver_url` of the config `default` (`http://127.0.0.1:<port>` by
  default); the browser: `browser` of that config (a name `webbrowser` knows, or a command with `%s`), else the
  system's; `--print_only`, `--copy`. Both keys are declared (`/cmeta.configs`, `/settings`).
- **A new page, `/settings` (category `cserver.settings`): the settings of this machine as a browser's settings
  page.** Every config artifact and every key the plugged artifacts read from it, as `/cmeta.configs` knows them
  (what each does, its type and default, who reads it, its value here), one card per config and a row per key with a
  field or a switch: a change is saved at once as `cx config set <name> --meta.<key>=<value>` would save it (the
  value typed as the key is, a dotted key nested, the file under the engine's lock), **Reset** is `cx config unset`,
  **Undo** in the message; a secret is never shown but can be set and reset; the search box prunes the rows, the
  chips keep the keys set here or not set, the address holds both. From a browser on the server's machine or one past
  its password, from a page of this server; never through the cTuning platform. `cx cserver.settings list` in a
  terminal. Docs: `configuration.md`. Tests: `tests/internal_repo_tests/test_cserver_settings.py`.
- **One dark or light for every page of a server.** The theme switch of a page (the home page, browse, the reader,
  the configs page) writes `cmeta.theme` in the browser, every page reads it first (its own old key the first time,
  which then becomes the shared one) and follows a change made on another page at once; a page opened from a dark
  page is dark. The pages of cmeta-aops and cmeta-aops-ext2 do the same.
- **`cserver.projects`: a page that draws one's view with `CmetaProjects.board` names itself** in `misc.projects_via`
  of its `view_*` calls, and what is made records it as the place it was made.
- **The home page of cserver (`/projects`) has a view of one's own.** Its **Customized** switch (kept in the
  browser, off by default) shows the pages as sections of buttons with names of one's own instead of the cards:
  "Make my view" builds it once from this machine's pages (a section per repository, a button per page) in the
  repository chosen; **Edit** drags buttons within and between sections (a long press on a phone) and sections by
  their handles, renames sections in place, changes a button's title, page or address, section and Important (a
  filled button), deletes it,
  adds buttons ("+") and sections ("+ Section"); every change is saved at once with **Undo** in its message, and
  Alt+arrows move a focused button or section. Each button is an artifact of `cserver.projects` (its `_desc.yaml`:
  `title`, `page` or `url`, `section`, `order`, `star`, `note`), so the view lives where its buttons are - a repository that
  syncs between machines shows each of them the same view; a page a machine lacks is dimmed there, and the pages
  of a machine the view does not name are listed under it, to be dragged in. The changes: `?native_action=view`,
  `view_make`, `view_save`, `view_arrange`, `view_discard`, `view_restore`, from a browser on the server's machine or
  one past its password, from a page of the server; `cx cserver.projects view` lists the view. Both ways the search
  box now sits on the left of a bar that stays at the top, with A− / A+ for the size (kept in the browser), and the
  page is titled **Projects**. Its board is `CmetaProjects.board` of `files/js/projects.js`, so another page can draw
  one's view too (a dashboard puts the file into itself and sends the changes on to `view_*`). Tests:
  `tests/internal_repo_tests/test_cserver_projects_view.py`.
- **`cx utils cref` - `find_by_cid` under the name of what it takes.** The utils category declares `cref` as a
  command alias of `find_by_cid` (`command_aliases` in its `_cmeta.yaml`): `cx utils cref "<category>::<artifact>"`,
  a `{{{cRef}}}` as `cx info` prints it, the wildcards and every option of `find_by_cid`; `cx utils --help` lists
  "find_by_cid (cref)". The old name stays.

## 0.38.12
- **psutil is no longer a dependency: the processes and the host are read with the standard library.** psutil was
  the one dependency of the engine without a wheel for the free-threaded Python 3.15t (and for musl on the
  free-threaded builds), so `pip install cmeta` on 3.15t failed wherever no compiler could build it (the VMs,
  Alpine and Fedora images). The engine asked it two things: whether the holder of a soft lock still runs
  (`pid_exists`) and the host's cores and memory with this process's own (the memory line of a server's
  console, the debug log). Now `cmeta.utils.sys.pid_exists` answers by psutil's own rules from the standard
  library: on POSIX `kill(pid, 0)` ("no such process" = gone, "not permitted" = a process) and on Linux a
  thread's id is not a process; on Windows `OpenProcess` through ctypes, the id of the process it opened (the
  kernel ignores the two low bits of a pid, so the number 37921 opens the process 37920 - not a pid) and whether
  it has ended (`WaitForSingleObject`, never an exit code: 259 is STILL_ACTIVE) - and "gone" only when the system
  says so, so a soft lock is never taken from a live holder; `os.kill` is never used on Windows, where it ends
  the process. The host's numbers come from `GlobalMemoryStatusEx` / `GetProcessMemoryInfo` /
  `GetLogicalProcessorInformationEx` on Windows, `/proc/meminfo`, `/proc/self/statm` and the cpu topology of
  `/sys` on Linux, `sysctl` (hw.memsize, hw.physicalcpu), `vm_stat` and `ps` on macOS; a number a system does
  not give is `None` ("unknown" in the text). Tests: `tests/core_tests/test_utils_sys_without_psutil.py` -
  this process, a live child (alive after fifty checks), an exited one (also while a handle keeps its process
  object), a pid no process has, values that are not pids, PID 0 and the processes one may not look at as psutil
  answers them, a zombie, a Linux thread id, the same answers as psutil over the whole process table where it is
  installed, a stale soft lock of a dead pid taken over by the pid (not the silence) and a live holder's never,
  the host's numbers against psutil's, the process's memory growing with an allocation, eight threads at once,
  1500 checks in a few seconds, and no module of the engine importing psutil.

## 0.38.11
- **`CMetaAsync` never forks a server: its workers come by `forkserver` on Linux (`spawn` on Windows and macOS, as
  before), watch their parent and can be started before the first request.** Python's default on Linux up to 3.13 is
  `fork`, and under it the pool started every worker at the first call as a copy of the server process - with the
  client connections open at that instant and the listening socket. The copies kept a connection open after the
  server closed its end: no FIN reached the client, a proxy in front (cloudflared, nginx, a browser's keep-alive)
  reused the dead connection and its next request hung until a reload - once per start of a server that made no pool
  call before accepting clients (a site behind a proxy, at every deploy; found 2026-11-05). The copies of the listening socket
  kept the port after the server died, so a stop without a kill of the whole tree left "address already in use"
  (2026-10-27), and a lock copied while another thread held it could stop a worker for good (Python 3.12 warns on
  such a fork; 3.14 changed its default for it). Now: `ProcessPoolExecutor(..., mp_context=forkserver|spawn)` -
  the workers hold nothing of the server; `CMetaAsync(start_method=...)` or `CMETA_ASYNC_START_METHOD` names
  another method (`fork` included, with a warning); every worker runs a daemon thread that waits for its parent and
  ends the process when the parent is gone (a crash, a kill, a `TerminateProcess` - `CMETA_ASYNC_PARENT_WATCH=0`
  keeps the old behaviour), so no server leaves orphans holding memory or a port; `cm.warm()` / `await
  cm.warm_async()` start every worker with its `CMeta` made, for a server's startup before it binds its port. A
  program that builds a `CMetaAsync` needs the `if __name__ == '__main__':` guard on every platform now (the worker
  imports the main module again), as it did on Windows and macOS. Measured: a worker starts in 0.0-0.2 s; the calls
  cost the same. Tests: `tests/core_tests/test_core_async_workers.py` - the start method's rules and overrides, the
  trap itself with plain sockets (the client sees the server's close at once and the port is free; and, for the
  record, how `fork` keeps both), a server killed outright whose worker dies within seconds (and lives on with the
  watch off), `warm()` and `warm_async()`; `tests/internal_repo_tests/test_cserver_workers_die_with_the_server.py` -
  the cserver app itself, started as uvicorn starts it and killed outright: its workers gone and its port free.
- **`cx --version` says which Python it runs on:** `cMeta python version: 3.14.8` after the python path, with
  `free-threaded` when the interpreter runs without the GIL (3.13t and later) - the fact that decides how a
  server's workers start; the fleet's probe (cmeta-aops `cx host ls`, the PYTHON column) records the same.

## 0.38.10
- **`cx <category> info <artifact>` (and `cx . info`) prints and copies `{{{<category>::<alias>,<UID>}}}`.** The
  reference in the form notes, memories, records and docs use (the browse and cref pages make it a link,
  `smart_find_by_cid` and the Far plugins read it, a `/path` may follow it) - so what the clipboard brings is ready to
  paste. `--cref` gives the full `cRef=<category>,<UID>::<alias>,<UID>` printed and copied up to 0.38.9; `--name`,
  `--url` and `--clip-` as before. Nothing read the old output: no tool of cMeta, cmeta-aops or the Far plugins parses
  it, and `cRef=...` texts already written stay readable as before. Test:
  `tests/internal_repo_tests/test_integration_info_reference.py` (the default, `--cref`, `--name`, `--clip-`).
- **`meta` and `desc` refuse a text instead of ignoring it or breaking.** `cx <category> update <a> --desc=@keys.yaml`
  printed "Artifact was updated" and wrote nothing: a flag's value is never read as a file (only a whole argument
  `@keys.yaml` is), and a `desc` that was not keys was dropped without a word; `--meta=@keys.yaml` stopped with
  "AttributeError: 'str' object has no attribute 'items'" (in `cx config set` after locking the config file; in `cx
  repo get` after the clone, with `_cmr.yaml` locked). `add`, `update` and `get` (and `set` through them), the config
  category's own `set` and `repo get` now refuse such a value before anything is found, fetched, made, locked or
  changed: `"desc" takes keys, not the text '@keys.yaml' (--desc=@<file> reads no file): give --desc.<key>=<value>, or
  a whole argument @<file>.yaml (or .json) holding desc: {...} for several keys at once`
  (`cmeta.utils.cli.keys_param`). An empty value (`--desc=`) is still no keys, and None stays None. The 0.38.0 entry
  and the guide said that `--desc=@file.yaml` merged a file - it never did; the guide now shows the whole-argument
  form (`cx <category> update <a> @desc.yaml`, the file holding `desc:`). Tests: two in
  `tests/internal_repo_tests/test_integration_ai_uses_templates.py` (the texts refused by add, update, get and set
  with nothing made or written, `repo get` with nothing fetched, an empty value, keys as before; the command line end
  to end: `--desc=@keys.yaml` and `--meta=@keys.yaml` refused, the whole argument `@desc.yaml` merged).

## 0.38.9
- **`cx app run cserver` refuses a port another server listens on, and names it.** On Windows a second server that
  sets SO_REUSEADDR - uvicorn does, with `--reload` (the cserver's default) or `--workers` - bound a port another one
  listened on, and the two shared its connections unseen (two cservers started on one port - by two AI sessions at
  once, the second on another cMeta home); Linux and macOS refused it with a bare "address already in use".
  Both run scripts of the cserver app now ask `python -m cmeta.utils.net port_free <host> <port>` before uvicorn
  starts (a bind of the address, at once: about 0.3 s per start for the interpreter) and stop with "cMeta notice: port
  8004 of 127.0.0.1 is in use - process 6876 (python.exe: ... -m uvicorn ... --reload) listens there ...!" - the
  process named through PowerShell's Get-NetTCPConnection on Windows (netstat lists no user's listener on some
  builds), lsof on macOS, ss on Linux, preferring the server to the multiprocessing workers it started; an address of
  another machine is said too. `cmeta.utils.net.port_free(host, port)` is the function. Tests:
  `test_utils_net_port.py` (a listener with SO_REUSEADDR as uvicorn's, its process named, free once closed, TIME_WAIT
  is no server, the launcher's entry, both scripts ask before uvicorn); checked end to end on Windows, Linux (WSL,
  Python 3.15) and macOS (Python 3.15): a second `cx app run cserver` refused, the first one still answering.
- **The configs page describes the keys of an app's config.** `category/app/_desc.yaml` declares the config artifact
  an app names with `config_name` in its meta (`config::<config_name>`, read by `cx app run` before every run): `env`
  and `param` for the app's run script (the command line's `--env` / `--param` win) and `vars`, which `cx app run`
  reads but does not use.
- **The date in front of an alias is asked for, not added: `-dt`.** `cx work add <name>` made `20261105.<name>`
  whenever the name did not start with eight digits (`202604xx.tax` became `20261105.202604xx.tax`), `cx work get
  <name>` made `<name>` in `local`, and the two answered differently - the same for `note`, `journal`,
  `experiment`, `research` and every category whose `create` called `utils create_artifact_with_date`. Now `add`,
  `get` and `set` of every category take `-dt` (today's date in front: `20261105.<name>`; `--dt=20261001` a given
  date; the date alone names an artifact given no name) and add nothing to a name that starts with a date: a year,
  a month, a day, a day with a time, dashes or not, the unknown part written with x (`2026xxxx`, `202604xx`,
  `198xxxxx`), a range by its first date (`2020-2022`) - one rule, `cmeta.utils.names.date_in_alias`, also behind
  `after_date` / `before_date` of `cx utils find_by_cid` and the dated order of `/browse`. A category whose meta
  says `dated_aliases: true` (the engine's five above) warns about a new alias without a date (`cMeta warning: ...`
  on stdout, `warnings` in the answer, nothing under `-q`) and keeps the alias as given; their own `create` is gone.
  `get <name> -dt` reads `20261105.<name>` or makes it, the same name whether it exists or not.
  `<category>_create_repo` of the `default` config (`work_create_repo: my-repo`) is read by every create, so `add` and
  `get` make an artifact in the same repository; `<category>_create_cmd` is no longer read (it ran a command on the
  new folder). `utils create_artifact_with_date` stays for the categories of older repositories whose `create`
  calls it: the base `get` with `-dt`, the same answer as before. The "+ new" form of `/browse` has the tick
  "today's date in front of the name (-dt)", on by default for a category that names its artifacts by their date
  (`dated` in the page's `options`), and its answer carries the engine's `warnings`. Docs: `common-commands.md`,
  `using-cmeta.md`, the README's table of meta keys. Tests: `test_utils_names_dates.py` (the rule, 34 forms),
  `test_integration_dated_aliases.py` (add, get and set with `-dt`, the warning and `-q`, a given date, the
  repository of the config, the options of `_desc.yaml`, an older category's `create`, the shipped categories),
  the page's create and dated order in `test_cserver_browse.py`.

## 0.38.8
- **An engine upgraded in place indexes its internal repository again at the next start.** `pip install -U cmeta` or
  `uv tool upgrade` puts the new release into the same folder, so the home's index kept the internal repository of
  the release before: what the new one brought was not found (`category "cserver.cmeta.configs" not found` on the
  two cTuning sites after the upgrade to 0.38.7) until `cx repo reindex internal`. The start compares the version the
  index holds for this engine's internal repository with its `_cmr.yaml` (one read of a small file per process,
  ~0.3 ms) and, when they differ, indexes that repository alone, once (~0.7 s on a laptop), with an info line on
  stdout (as the first run of a new home prints one): the exit code, the answer and the JSON of `-j` are what they
  were, nothing goes to stderr. Tests: `test_an_engine_upgraded_in_place_indexes_its_repository_again`, the first
  command's output under `-j` and `--version`, eight commands starting at once on such a home. That last test found
  a race on Linux (3 of 5 hosts of the fleet round): the index of the repositories was written before the files of
  the categories, so a process that started while another one indexed the upgraded engine's repository could read
  the new repositories and an old category index - "not found", once. An incremental index now writes the index of
  the repositories last; a reader (which takes no lock) that finds it fresh finds the category files fresh too.
- **Release tests** (`tests/release_tests/`, run with `CMETA_RELEASE_TESTS=1`; a step of `docs/releasing.md`): an
  older cMeta from PyPI (0.37.3, 0.38.0, 0.38.4, 0.38.6, 0.38.7) indexes a home, the tree under test is installed
  over it with `pip` and with `uv tool install --force`, and its first command must find what the new engine brings.
  The suite of a fresh home could not see the gap above; a release is checked against the installations people
  really have from now on.
- **The configs page scans a file with a bad escape quietly.** A Python file whose text holds `"\!"` (a Windows
  path) made Python print a `SyntaxWarning` into the server's output at its first scan. Test:
  `test_cserver_configs_warnings.py`.
- **Docs:** `configuration.md`, `installation.md` and `using-cmeta.md` said `cx config set task
  --meta.check_versions`; the task engine of cMeta AOps reads `tool.check_versions`.

## 0.38.7
- **A new page, `/cmeta.configs` (category `cserver.cmeta.configs`): every key the plugged artifacts read from the
  config artifacts.** By config artifact: what each key does, its type and default, which artifacts read it (links to
  the lines of their code), its value on this machine, and the `cx config set` / `unset` lines that change it; the
  keys set here that no plugged artifact reads (a typo, a leftover, a key of an artifact not plugged here) under each
  config; a search (`config:`, `key:`, `repo:`, `cat:`, `is:set|unset|unread|secret|declared|code|docs|dynamic|
  undocumented`), a view by repository, the dark theme and the cTuning.ai site's shell. Nothing is listed that no
  plugged artifact knows - a machine with fewer repositories shows fewer configs. A key is known from a new `configs`
  block in an artifact's `_desc.yaml` (the config, then its keys with `desc`, `type`, `default`, `example`, `secret`),
  from its Python code (parsed: a call of the config category and what the code takes from the answer - through
  variables, attributes, module globals, the file's helper functions, loops over keys it spells out and helper modules
  imported from next to it; the task engine's `global.init` route of cmeta-aops through the page's
  `files/configs.yaml`), and from its docs (`cx config set ... # what it does` lines, Markdown tables of keys). The
  values of secret-like keys are never sent; the values set here only to a browser on the server's own machine or one
  past its password (`configs_values` in the `cserver` config says otherwise), never through the cTuning.ai site;
  `hide_repos` applies. The scan is kept per file in `cache::cserver--cmeta-configs` (local repository): about 10 s
  for ~1,800 files once, then 0.1-0.3 s. In a terminal: `cx cserver.cmeta.configs list ["<query>"]` and `scan
  [--force]`. The engine's own keys are declared in the `_desc.yaml` of `config`, `repo`, `utils`, `cserver.browse`,
  `cserver.projects` and the `cserver` app. Tests: `test_cserver_configs.py` (10); the counts of the home page's tests
  follow the second page. **Both ways:** a map on the left lists the artifacts that use configs (by category) beside
  the configs, a line from each artifact to each config it uses (solid: its code reads it, dashed: it declares its
  keys, dotted: its docs show them); pointing at an artifact or a config lights its lines and their ends with what
  goes between them (how many keys read, declared, shown; every key) and fades the rest; a click keeps it and shows
  only that - the artifact with the configs it uses on top of the cards, the config with who uses it, or one
  artifact's keys of one config (`?art=` and `?cfg=` in the address; Esc or the card's x let go); every artifact named
  in a card picks it the same way, a long list of users is folded; one list at a time on a narrower window. The JSON
  carries `uses` (each artifact, its configs and keys), the search `art:`, and `cx cserver.cmeta.configs artifacts
  ["<query>"]` prints each artifact with the configs it uses. A host may name the only repositories shown in its call
  (`only_repos`, never from the address): a project pointer of the cTuning.ai site with `"only_repos":
  "internal,ctuninglabs@cmeta-aops"` in `cmeta_params_for_html` shows the engine's and cMeta AOps' keys on a public
  site.
- **`cx category index` of a category folder that comes with its API code exits 0.** A category folder brought by a
  sync or a copy (its `_cmeta.yaml` and its `api/v1.py`) was indexed under the UID of its meta, and then the call
  failed with `API file "..." already exists` (exit 1); `cx category add` of a folder whose `api/v1.py` was written
  first did the same after making the meta. The API code is now kept as it is; a missing one is still made from the
  template. Tests: three in `test_integration_index_existing.py`.
- **The `add-cserver-plugin` skill** (`.claude/skills/`): a page inside the cTuning.ai site's shell (§4.3) paints
  nothing past its box (a full-bleed dark background covered the shell's menu), keeps its sticky bars under the
  shell's top bar and follows the shell's theme as it switches, with a way to check it in a copy of the shell; a line
  in the checklist; the reference implementations are the engine's own pages (`cserver.projects`, `cserver.browse`,
  `cserver.cref`).

## 0.38.6
- **The package description** (the PyPI summary) in the words of the repository's GitHub description: plain
  folders with metadata, linked by stable IDs, one CLI and one Python API - for collaborative & reproducible R&D,
  benchmarking and knowledge management that people, organizations and AI agents can share, extend and build upon.
- **A page of the cserver answers in the same time whatever happened to the index before.** An answer sometimes
  took 5-10 s on a laptop with 12,800 artifacts: the server's worker processes (0.8 of the logical processors, taken
  in turn) each read the whole index again after any change of it (a priority set, an artifact moved, any `cx`
  write), a search with words then waited for every `_desc` file to be looked at, every repository indexed again
  (a sync, a pull, a plug) rewrote every index file, and Windows ran a worker that had waited between requests on
  its efficiency cores. Four changes, each as it was for everything else:
  - the incremental index (`cx repo reindex`, pull, plug, unplug, unzip, `cx host sync`) writes an index file only
    when its records or aliases changed - 200 files were rewritten for an empty repository; the content written is
    the same, an unchanged file keeps its time (`Repos._write_index_file`);
  - `/browse` (and every page that searches through it) reads again only the categories whose index file changed
    (`_catalog`, `by_cat`), looks at the `_desc` files of those categories alone before an answer that waits for the
    connection index, then at every file in the background (`_conn_run`); a reload still reads everything; the
    search answer's `catalog.reread` says how many categories were read again (-1: all), the index status `trusted`
    how many files the last build took as they were;
  - the processes of a `CMetaAsync` pool opt out of Windows' power throttling (`utils.sys.prefer_speed`:
    SetProcessInformation with ProcessPowerThrottling, execution speed on; a worker answered ~3x slower a second
    after its last request); nothing happens on Linux and macOS; `CMETA_POWER_THROTTLING=yes` keeps the OS policy;
  - `cx app run cserver --param.workers=<N>` (CSERVER_WORKERS) sets the number of worker processes; the default
    stays 0.8 of the logical processors.
  Tests: `test_integration_index_written_when_changed.py`, two tests in `test_cserver_browse.py`,
  `test_utils_sys_prefer_speed.py`, `test_cserver_workers.py`.
- **`cx utils smart_find_by_cid` names a missing path whole when it lies under a folder with a space in its name**
  (a Windows profile such as `C:\Users\First Last\...`): the error said `path "C:\Users\First" not found`. The
  longest beginning that exists decides where the path goes on (`_missing_path`); without any existing beginning
  the first word is the path, as before. Found by the engine's own test on a machine with such a profile.
- Tests: the contention test of the path lock accepts the lock-wait notice a worker prints after 3 s (a warning by
  design; six writers on Windows with Python 3.9 wait that long) and checks the end of the cycle instead.

## 0.38.5
- **`/browse`: the order "undated first, then the newest dated".** The sort key `dated` lists the names without a date
  in front first, A to Z (the routines one runs by hand: "Answer Emails", "Sync cMeta repos"), then the dated ones
  newest first (`20261007.x`, `2017xxxx.x`); `dir=desc` gives the same list from its end. The Artifact column cycles
  through A to Z, Z to A and this order; a category declares it as its own with `browse_sort: dated` (or the server
  with `browse_category_sort`). Tests: `test_cserver_browse.py`.

## 0.38.4
- **`/browse`: a cName and a `{{{cRef}}}` in the query, and a word about hidden categories.** `<alias>,<UID>` finds
  that artifact (both must hold); `{{{<cRef>}}}` pasted from a text, with or without a path after it, counts as the
  cRef (`<cat>::<alias>`, `<cat>::<alias>,<UID>`, the full cRef and `<cat>::*pattern*` worked already). A query that
  names a category the server hides (`browse_hide_categories`; by default the categories of keys and secrets) says
  so in a notice instead of a bare "nothing matches", and so does an empty result on a server that hides some - the
  hidden categories are not listed by name, and nothing tells whether the query would match in them. The syntax
  help of the page lists the forms.
- **`/browse` and `/cref/`: text files, `_cmeta` and `_desc` edited from the page.** A text file of an artifact (Markdown,
  YAML, JSON, plain text) gets an Edit button, on the browse page and on the reader page of one artifact, for a viewer
  the server lets write: a browser on the server's own machine by
  default, `browse_edit` yes / no for everyone / no one, or - on a host that signs its readers in - what the host
  grants each per request (`misc.browse_edit`: everything they see, or a list of repositories: an admin, a write
  grant). YAML and JSON must parse (the error names the line); a `_cmeta` keeps the artifact's identity (UID, alias,
  category) and is reindexed on save; a `_desc` re-enters the connection index with a warning for a reference the
  server does not know; a file changed meanwhile (a sync, an agent) is refused by its fingerprint; the file's own
  line endings and BOM are kept. A new text file can be made anywhere inside the artifact (its folders on the way), a
  folder too, and a file or an empty folder deleted after a confirmation - never the `_cmeta` or the `_desc`. The
  guards of reading apply to all of it, and every save, folder and deletion is one line of the server's log.
- **`/browse` and `/cref/`: a new artifact from the page.** With one category open, "+ new <category>" shows one small
  form - the name, the tags, the repository - and the reader page of an artifact offers "+ Similar" (the same
  category and repository, its tags prefilled). The category's own `add` makes it (`work`, `note` and the other
  dated categories put the day in front of the name), it is indexed at once and its page opens. For the viewers who
  may write (`browse_edit`, the host's grant - the repository must be one of theirs); the categories a server hides
  are refused.

## 0.38.3
- **`--connect` and `--connect-to` (`--ct`) on `add`, `update` (and `get`).** `--connect=<names>` writes the full
  cRef of each artifact named into this artifact's `connections` and this artifact's cRef into theirs (the graph
  draws an edge declared on either side, so both say it); `--ct=<names>` writes this side only. Names are aliases,
  `category::alias`, full cRefs or `{{{cRef}}}` (";" between cRefs); entries are compared by the artifact's UID, so
  running it twice, or meeting an entry written before a rename, never doubles one. A name with "-" in front
  removes: `--connect=-<name>` from both sides, `--ct=-<name>` from this one, `-ai=-<name>` from the AI context - also
  a name whose artifact is gone, by what its entry says. A hand-written `_desc.yaml` keeps its text: the lines of
  the items that change, nothing else (a list left empty takes its key); what changed is printed as `+` / `-` lines.
- **The question of `-ai`, `--connect` and `--ct` lists what the artifact has first**, numbered `-1`, `-2`, ... -
  chosen, it is removed - then what it may add, numbered on (chosen: added), as a plain table with a line that gives
  an example from the list; numbers, aliases and cRefs mix in one answer, Enter changes nothing.
- **Fixed: `cx work add <name> -ai`** (and every category that makes dated aliases through `utils
  create_artifact_with_date`: work, example.task, ...) failed with "get_() got an unexpected keyword argument 'ai'":
  `get` takes the `_desc.yaml` options of `add` and `update` now, for an artifact it creates and one it finds.
- **/browse: the pickers hold what is ticked, and a server leaves some out by default.** Every repository and
  category is ticked unless left out: a name with "-" in front (`repos=-my-archive`), `-*` none, `*` all; unticking
  one of all keeps the rest; the picker has **all**, **none** and **only the shown**. `browse_untick_repos` in the
  cserver config (`my-archive`) unticks repositories whenever an address names none - also a link with other state,
  not a bare page only - and the address leaves that default out ("all" goes in as `repos=*`).
- **/browse: a category declares the order of its artifacts.** `browse_sort` in a category's meta - the engine's
  `work` and `note`: `-alias`, their names start with the date, so the latest first - or the server's
  `browse_category_sort` ("work,note:-alias;report:created,updated"), which goes first; a sort may be several keys,
  a `-` in front of a key turns it around, and `created` breaks its ties by `updated`.
- **/browse: every row of a list has its Folder, Shell and Far buttons** (a browser on the server's own machine,
  as in the detail of an artifact), and the Browse list hides its Tags column unless the "tags" box of its header
  is ticked (the browser remembers it), so that the list stays compact.
- **The cserver knows a browser on its own machine under another name.** A page opened by the machine's LAN or
  Tailscale name was not "on this machine" (no files, no open buttons): a connection whose peer is the address it
  arrived on is this machine now, and `local_hosts` in the cserver config names the Host names that count
  ("my-laptop"; a page under another name - DNS rebinding - never does). The password gate keeps its
  own loopback exemption.
- **Neutral examples**: the search box of /browse and three examples of this changelog named private work.
- **Fixed: `--desc.<key>=<value>` for a key that holds a list put the value in the place of the whole list**
  (`--desc.connections=<cRef>` lost every other connection); a single value is appended now, and `connections` and
  `ai_uses` are lists even when new.
- **The footer shows the version: "Powered by cMeta v<version>"** on every page of the cserver (the version was only
  in the tooltip); the browse page says it in its own footer, beside the query for a terminal (it said "cMeta
  v<version>"), and hides the server's line, so a page has one.

## 0.38.2
- **Every page of the cserver ends with "Powered by cMeta"**, a link to the cMeta project on cTuning.ai (the engine's
  version in its tooltip), from the server's own `templates/base.html`: the pages had nothing at their end.
- **AGENTS.md: the attribution of a commit or a PR made through cMeta (cxai / run-ai)** - "Orchestrated by cMeta cxai
  and generated by <harness> <model>" at the end of a commit message, "Orchestrated with cMeta cxai, written with
  <harness>" with the icons and links at the end of a PR description, in place of the harness's own lines.

## 0.38.1
- **`cx utils smart_find_by_cid` reads `{{{cRef}}}`, a path after the cRef, and plain paths.** The text may hold a
  cRef in braces - `{{{<category>::<artifact>}}}`, the form memories, records and docs name a place with - or a
  cRef / CID as before, either followed by `/<path>` (or `\<path>`) inside the artifact:
  `{{{project::demo,0123456789abcdef}}}/!AI/memory`, `cRef=project,...::demo,0123.../!AI`. That place
  is printed instead of the artifact and returned as `path` / `paths` (one per artifact found; with a file search
  the files stay the answer). The text may also hold a path to an existing file or folder (`D:\...`, `D:/...`,
  `\\server\share\...`, `~/...`, and `/...` outside Windows), printed as it is (`artifacts` empty, filters not
  applied). A path in prose may hold spaces and be followed by words, brackets or a full stop: the longest part
  that exists is taken. The order is braces, then a path, then the CID extraction as before - a text with no
  braces, no existing path and nothing after its CID gets exactly the old answer. Prose after `<alias>,<UID>` no
  longer becomes part of the artifact's name (`cRef ...::demo,<UID> is the project` was "not found"). A sub-path
  or path that does not exist is "not found" (16) and named; `--far` opens such a place quoted. For the Far editor
  plugins (Ctrl+1 opens the place in a new Far, LeftCtrl+Shift+1 in the same one). Tests:
  `test_integration_categories.py` (`asset_with_folders`, 8 tests).
- **The memory note of a server's console: one line per worker, not one per engine call.** With
  `CSERVER_CM_PRINT_HOST_INFO` set, every `access` call - the nested ones too, in every worker of the pool - printed
  its line, so one page request filled the console with dozens. Now only a top-level call prints, and of those the
  first of the process, then one when a minute passed or the process memory moved by more than a twentieth (or
  32 MB); the line names the pid (`... 0.03 GB used by pid 48996, ...`), so the workers of a pool can be told apart.
  The variable takes `1`/`yes`/`true` (a minute), a number of seconds, or `all`/`every`/`0` (every top-level call);
  the Python API's `print_host_info` the same values. Tests: `test_utils_sys_host_info_line.py`.

## 0.38.0
- **The AI context of an artifact, chosen from declared templates: `cx <category> add|update <artifact> -ai[=names]`
  and `--desc.<key>`.** An artifact declares itself a template for a purpose in its own meta -
  `template: ai_uses: {alias: mine, title: My projects context, sort: 30}` - and the index keeps every
  meta, so the list is one query. `-ai` alone lists the templates (sorted by `sort`, then title) and asks which
  (numbers or aliases, Enter for none; nothing asked with `-q`); `-ai=cmeta,mine` takes them by their alias
  without a question, else by an artifact alias in any category, else as a cRef (`cat::alias`,
  `cat,UID::alias,UID`; a list that holds cRefs is separated by `;`, as run-ai's `--context`); several artifacts
  for one name is an error that names them all, and an unknown name is an error too - both before anything
  is made or changed (`--ai_uses=` is the long form of `-ai=`). What is written into the artifact's `_desc.yaml` (the sidecar
  run-ai reads) is the full cRef, so the context survives renames and machines; `update` appends without
  duplicates. `--desc.<key>=<value>` and `--desc=@file.yaml` merge any keys into `_desc.yaml` the same way (a
  `_desc.json` found there is converted, never both). Artifacts without a declaration are untouched.
  `cx utils ai_context` prints the declared contexts (alias, cRef, title), `--names=<names>` their cRefs by the
  same rule - what run-ai's `--context` and the pages use. A `_desc.yaml` written by hand keeps its comments,
  order and quoting: the new `ai_uses` items are appended to its block as text (the file is rewritten as YAML
  only when other keys change or a `_desc.json` is converted). Tests: `test_integration_ai_uses_templates.py`.
- **The memory note of a server's console is one line**: with `print_host_info` (the cserver's
  `CSERVER_CM_PRINT_HOST_INFO=1`) every call printed a ruler and four lines (total, free, the process, the time); it
  is now one stamped line, `2026-11-02 12:40:01 memory: 0.04 GB used, 11.00 GB free of 33.84 GB (0.000 s)`
  (`utils.sys.get_min_host_info(short=True)`; the result's new `line`; the block and `string` stay for the others).
- **`--match.<key>=*` matches any value**: the key must exist, whatever it holds -
  `cx utils find_by_cid "*::*" --match.template.ai_uses.alias=*` lists every artifact that declares an AI
  context, `cx <category> find --match.<key>=*` those of a category with the key (`utils.common.value_matches`;
  a literal `*` value still matches, nothing else changes).
- **`cx app run cserver --param.host=tailscale`**: the server listens on this machine's Tailscale address alone, asked
  of Tailscale at each start (`tailscale ip -4`: the command on PATH, else where Tailscale's installers put it on
  Windows, macOS and Linux), so no address is written in a script and no LAN or public network reaches the port.
  Tailscale missing, stopped or logged out stops the start with its reason; only an address of Tailscale's range is
  taken, never another one. The lookup is `cmeta.utils.net.tailscale_ipv4()`, and `python -m cmeta.utils.net
  tailscale_ipv4` is the launchers' question (`_run.bat`, `_run.sh`). `_run.bat` has no labels: it is stored with LF
  line endings, with which cmd can miss one. Tests: `test_utils_net_tailscale.py`, including a guard that keeps
  `cmeta.utils.sys` the engine's module (a module-level `import sys` in net.py replaced it through the package's
  star import, and every call through CMetaAsync failed).
- **`cx app run cserver --param.session_secret=random`**: a new cookie key at each start, kept nowhere - for a test or
  a throwaway server, instead of a key made by hand on the command line (`$(python -c ...)`, which also failed where
  only `python3` exists and then started the server with the kept key). Every restart, and every reload of
  `--reload`, signs every browser out. Without the parameter nothing changes: the server makes a random key at its
  first start and keeps it beside its config. Test: `test_cserver_session_secret.py`.
- **`cx app run` calls the run script by an explicit path** (`call .\_run.bat`, `. ./_run.sh`). A cmd.exe that does
  not look in the current folder (`NoDefaultCurrentDirectoryInExePath` set, as in hardened setups and some agent
  shells) answered "'_run.bat' is not recognized" and no app started. An app with `skip_chdir` gets its script's
  absolute path as it is: on Linux and macOS it was turned into `.//<absolute path>`, a path inside the current
  folder. Test: `test_app_run_script_path.py` (the first fails on the old code on Windows; the second's case
  failed with 0.37.12 on Linux).

## 0.37.12
- **The pages name an artifact by its cRef, never by a bare UID.** An artifact's UID is unique only with its
  category's, so the browse page's address now says `?cref=<category UID>::<artifact UID>` (with `&file=<path>` for an
  open file) for the open artifact, and `focus=<category UID>::<artifact UID>` for a focused graph, instead of
  `?uid=<UID>` and `focus=<UID>`; the cref page's Browser, Graph and depth links do the same, and the graph's artifact
  nodes carry their category's UID. The server resolves the two-UID form (`_resolve_cref`, the graph focus), and a
  category named by its UID must be the artifact's own (`log,<another UID>::<alias>,<UID>` names nothing); a category
  named by its alias alone still lets the UID decide, so older references to a renamed category keep working. Older
  links still open: `?uid=` and `focus=<UID>` are read as before, and the page rewrites its address to the cRef.
  Test: `test_an_artifact_is_named_by_its_cref_never_by_a_bare_uid` (fails on the old code).

## 0.37.11
- **A moved cache entry keeps its tool.** After `cx cache move` (or with a repository synced or mounted elsewhere) an
  entry's recorded `tool_path` (or `git_path`) still named the folder it was saved in, so the cache category called
  the entry `broken` and the task engine installed the tool again - without `-q` it asked, had no one to answer and
  failed. The state check now looks for the same path under the entry's current folder when the result records the
  folder it was saved in (`_cmeta_entry_path`, stamped by the cmeta-aops task engine), with the rules of the task
  engine's relocation of a cached result (either separator, a path saved on Windows compared without case); an entry
  without the stamp behaves as before. Tests: `test_a_moved_entry_keeps_its_tool`,
  `test_a_path_saved_on_windows_is_relocated_on_any_os`.

## 0.37.10
- **The files the pages show are coloured.** The file viewer of the browse page, the text a `/cref/<cRef>/<file>`
  address shows, a note's front matter and the `_cmeta`/`_desc` blocks are coloured by their kind - yaml, json,
  python, markdown, shell, bat, ps1, and a generic one for js/css/html - by one dependency-free tokenizer
  (`cserver.browse/files/js/hl.js`, inlined into the cref page), with every `{{{cRef}}}/path` inside as a link; a
  plain text keeps the cRef links alone; light and dark themes; a text over 300 KB is left as it is. A 270 KB file
  colours in a few milliseconds in the browser; nothing changes on the server side.
- **cserver.browse on a server that outlived an engine upgrade:** a running cserver keeps the engine core it loaded
  while its pages reload by themselves, so after 0.37.9 a server started before the upgrade answered `/browse` with
  `TypeError: Repos.find_in_index() got an unexpected keyword argument 'scope'`. The catalogue now builds on the older
  core too (the lookup without the scope) and the page says in its status that the server runs an older core than
  its pages and asks for a restart (`catalog.stale_engine`). Test: `test_catalog_on_an_engine_core_without_scope`.
  The rule stays: restart every server after an engine upgrade (`cx host upgrade --restart`).

## 0.37.9
- **The scope of a call: `hide_repos`.** A control key of `cm.access` (and `--hide_repos=<aliases, UIDs or patterns>`
  on every command line): the artifacts of those repositories are not found, listed, searched, drawn or read by that
  call and by every call it makes - the index lookups (`Repos.find_in_index`, `find_in_file_system`) leave them out,
  a category defined only there is not found, the repositories themselves stay registered (the repo category lists
  them). A server applies it per request, for what a signed-in person may not see: the pages need no change of their
  own. `Repos.push_hidden_repos` / `pop_hidden_repos` / `repo_hidden`; the scope is per call on one CMeta object (the
  workers of CMetaAsync have one each). Tests: `tests/internal_repo_tests/test_integration_hide_repos.py`.
- **cserver.browse opens on the categories.** The Browse tab (the first one now) lists every category on the left,
  grouped by the first part of its name (`cmeta.*`, `cserver.*` ...), each with how many of its artifacts the words,
  the repositories and the dates keep; a click opens the category's artifacts on the right (sorted by name, paged,
  the tags / years / repositories as chips to prune by), nothing picked shows what the server holds and how cMeta
  organises it; the Search tab waits for words. `options` answers the category index (`categories`: name, desc,
  counts, where defined), `search` the counts per category (`toc`); the detail of an artifact links its category and
  its repository and names its **origin** (the folder on GitHub, from the clone's remote and branch, an
  `<org>@<name>` alias, or `misc.repo_origins`); `misc.browse_files` lets a host that signs its readers in open the
  file browser for them; the catalogue of the page is built unscoped and the scope of each request applied in
  `_visible()`; `CFG.cref_url` / `graph_url` from the host.
- **cserver.cref, the page of one artifact, rebuilt:** two columns - the text (README, note, or the facts of
  `_desc.ck` when there is no text) and the connections grouped by category (each a link to the category's artifacts)
  on the left; on the right the facts (the category with its definition, the repository, the origin on GitHub, the
  UID, the dates, who made it, the path on this machine), the buttons Open folder / Shell / Far (a browser on the
  server's machine), "Focus the graph here" with a depth, the host's knowledge-graph page; folded at the end the
  commands (with copy buttons), `_cmeta`, `_desc` and the **Files** as a tree of the folder (`ck/` and its `YYYYMMDD`
  days explained), each file opening in place with its own address. `cref_view.page: cserver.<name>` renders an
  artifact through a page category instead of a text (a demo, a dashboard). The tags link to the search.
- **`cx repo zip --skip_dirs=a,b`:** a comma-separated string from the command line is a list (it was read
  character by character).
- **The `[server]` extra brings `markdown`:** the pages of content repositories that render Markdown documents
  (reports, notes) get it from `uv tool install "cmeta[server]"`, `pip install "cmeta[server]"` and the website
  installers without a `--with`; the engine's own pages keep their own renderer.
- **cserver.browse:** the Search tab starts clean - the search bar and what to type - whatever the Browse tab was
  showing; a result appears for the words typed alone. The labels of the graph keep their halo on any host page
  (`--cbr-surface` with a fallback).

## 0.37.8
- **The cserver keeps its session key:** the key that signs the session cookie is made once and kept as
  `session-secret` in the folder of the cserver config artifact (owner-only), shared by every worker and every start,
  so a restart or an upgrade of the server no longer asks every browser for the password again;
  `CSERVER_SESSION_SECRET` still pins one. The password form has the tick "Keep me signed in for 7 days", on by
  default (`CSERVER_SESSION_MAX_AGE`); without it a login lasts 12 hours.
- **`CMetaAsync.access_sync()` serves re-entering commands** (KI-001): the command runs on a plain `CMeta` of the
  calling process, made at the first call with the constructor arguments of the async object, as a worker process
  does for `await cm.access()`; before, a command that called `cm.access()` itself got an un-awaited coroutine back.
  The async path is unchanged. Tests in `tests/core_tests/test_core_async_access_sync.py`.
- **Docs:** `docs/async-and-concurrency.md` (the synchronous call on the async object), `docs/known-issues.md`
  (KI-001 fixed), `docs/using-cmeta.md` (the session key and the tick), the regenerated API page of `utils.sys`.

## 0.37.7
- **pip in the tool environment:** the installers (`install.sh`, `install.ps1`, the website's) and the documented
  commands install cMeta with `uv tool install --with pip`, so the Python packages a page or a task asks for are
  installed the usual way on every platform; a tool environment without pip still works through the uv fallback above.
- **A page's HTML files are served as they are:** a `.html` under a category's `files/` was rendered as the server's
  own empty page template, so a self-contained page (a 3D map page: its own `<html>`, an import map, module
  scripts) lost everything but the shell. A real file is now served raw whatever its type; text with a UTF-8 charset.
- **A package is installed without pip too:** `Packages.install_command` uses `python -m pip` when pip is importable,
  else `uv pip install --python <this python>` when uv is on the PATH (a cMeta installed as a uv tool runs on a Python
  without pip: the first page that needed numpy or pytz failed with "No module named pip"), else pip after ensurepip.
- **No console window for a captured child on Windows:** `utils.sys.no_window_flags()` adds CREATE_NO_WINDOW to a
  child whose output is captured when this process has no console of its own (a detached cserver's ssh calls flashed
  a window each); a child that inherits the standard handles keeps them.
- **A code by e-mail beside the cserver's password:** off until `login_email` is set in the cserver config; the login
  page then shows the masked address and a "Send a code" button, then the code field; six digits, good
  `login_code_minutes` (10), one per address per minute, five tries, kept hashed with its expiry in `login-codes.json`
  of the config artifact (the workers share it); a code keeps the browser in for `login_days` (30); SMTP from
  `login_smtp_host/port/user/password[_file]/from/starttls`. The password stays a second way in; `misc['password_gate']`
  is true for either. The login's expiry is the gate's own (`auth_until`), the cookie's lifetime the longest login.
- **A page is told whether the server asks a password:** `misc['password_gate']` is true when the cserver has a
  password configured (the gate runs before any route, so a request that reached the page passed it, or was exempt as
  local or by an api key). A page that guards a secret of its own - the fleet's `cserver.screens`, a shell on the
  hosts - can then trust the gate instead of asking a token of its own from a browser elsewhere.

## 0.37.6
- **`cxai` is the short form of `cx task run run-ai`,** as `cxt` is of `cx task run`: every argument after it goes to
  run-ai unchanged (`cxai "one prompt"`, `cxai --new`, `cxai --project=work::x --on=my-host --on_screen`,
  `cxai -- <harness flags>`); `ucxai` is its `u` twin (a bare `--home` first), as `ucxt` is `cxt`'s.
- **`ucserver` starts again, and `cserver` uses the home `cx` uses:** `cli.py` defined `main_cserver` twice, so the
  second one (the `--home` twin) replaced the first and `main_ucserver`, which `pyproject.toml` names for `ucserver`,
  did not exist (`ucserver` stopped with an AttributeError). The twin is `main_ucserver` now; a new test checks that
  every entry point of `pyproject.toml` names a function of `cli.py`.
- **The browse page quotes a reference it cannot paste as it is:** the COMMANDS panel of `/browse` puts an
  `alias,UID` that holds a space or another shell character in double quotes (`cx note find "My notes,0123456789abcdef"`),
  which cmd, PowerShell, bash and zsh all accept; a reference made of plain characters stays as it was.
- **The browse page follows the references written in texts:** a location written as
  `{{{<category>::<alias>,<UID>}}}/<relative path>` in a file, the `_cmeta` or the `_desc` the page shows becomes a
  link that opens that artifact on the same page, and that file when a path follows; the new URL key `file`
  (`/browse?uid=<UID>&file=<relative path>`) opens an artifact with one of its files shown. The file reader's guards
  are unchanged (a path inside the artifact only; no key or secret categories and files).
- **The browse page opens an artifact named from outside by its cRef:** `/browse?cref=<category>::<alias>,<UID>[/<path>]`
  (the category's UID may be added, the UID or the category left out, or the `{{{...}}}/<path>` form pasted as it is)
  opens that artifact, and that file when a path follows - a stable address for links from other tools (a CRM, a
  ticket, a chat) that also works behind a host that serves the page under its own path. The UID decides when it is
  given (a renamed artifact keeps it); otherwise the category and the alias. A reference this server does not show says so.
  The short form `/cref/<category>::<alias>,<UID>[/<path>]` of the engine's cserver serves the page of that one
  artifact (the new category `cserver.cref`): the title, its README / note first, the connections, then the
  technical parts folded (`_cmeta`, `_desc`, the files, the commands) - the cRef stays in the address bar. A
  category's `_cmeta.yaml` (or an artifact's `_desc`) may carry `cref_view` (`title`, `text`, `hide`) to shape the
  page; `misc.persona` of a host hides the technical parts for a non-technical reader; `{{{cRef}}}/path` and the
  artifact's own wikilinks in the text become links. A page whose `_cmeta` says `card: false` (this one: it needs a
  cRef) gets no card on the cserver home page; `cx cserver.projects pages` still lists it.


## 0.37.5
- **Declarative website task adapters:** website descriptions can forward `run` and
  `bootstrap` to reusable task artifacts with ordinary CLI parameters. Existing
  static builds and legacy Python runners retain their behavior. Task references
  and category dependencies use rename-safe aliases/UIDs.


## 0.37.4
- **The incremental index removes records by the UID of their repository, never by path (issue #13, its first
  step).** An incremental index (`cx repo plug`, `pull`, `unzip`, `unplug`, `cx repo reindex <repository>`, a
  repository out of reach) drops the records of the repositories it touches and scans the touched ones again. It
  did so by path - every record whose path lay inside a touched folder - and needed a special case for each way a
  path misleads: a repository nested in another one, the internal repository of another installation (the two fixes
  of 0.37.3). Every record names its repository by UID (`cmeta_ref_parts.repo_uid`, since the first release), and
  that UID now decides: the records of every other repository stay as they are, by construction - also when the
  folder of a touched repository is gone (`cx repo unplug <path>` of a moved or deleted folder: its UID comes from
  the record the index had for it). The path decides in one case only: a repository whose registration and record
  both left between two runs (an `unplug` rewrites repos.json and then runs the index, and the index run of another
  process can come in between) loses the records at its path that belong to no registered repository - a nested
  registered repository keeps its own. Two registered repositories that carry one UID (a registration written by
  hand: `plug` refuses one) are one repository to the index, and the index now says so (`cMeta warning: two
  registered repositories carry the UID ...`). In the same block: an alias shared by records of two repositories keeps the record that stays when
  the other repository leaves (the whole alias entry left before, and `cx <category> find <alias>` failed until a
  full reindex), and the clean-up of the aliases after a removal is linear (it looked every alias up in a list of
  every UID). The layout of the index is unchanged (one file per category, rewritten for every category at an
  incremental run); the files per repository of issue #13 wait for the day the numbers ask for them -
  `tests/benchmarks/benchmark_engine.py` now measures an index of many repositories and categories (`--repos`,
  `--categories`): the incremental index of one repository, and whether a record of another one was lost or
  changed (none may be). Tests: `test_integration_reindex_by_uid.py`, `test_integration_parallel_repositories.py`
  (reindexes, writes, unplug/plug, full rebuilds and finds at once: the index ends as a full rebuild makes it).
- **An index run of a repository that declares categories no longer scans every repository for them.** A category
  can have artifacts in repositories plugged before it was known, so when a repository that declares a category
  arrives, every repository is scanned for that category (since 2026-06). That scan ran at EVERY incremental index
  of the declaring repository, for every category it declares: `cx repo pull cmeta-aops` (task, tool, program ...)
  cost a full reindex. Now it runs only for a category new to the index or changed (its folder or its meta) - the
  other repositories' artifacts of a category known as it was are indexed already, and a repository whose folders
  changed outside cMeta is indexed again on its own (`cx repo reindex <repository>`, as documented: before, a pull
  of the declaring repository picked such artifacts up by the way, and never their deletions). Tests:
  `test_integration_category_scan.py`.
- **An incremental index says what it does.** The reindex of one repository (and a plug, a pull, an unplug) printed
  "Reindexing all repos - it can take some time ..."; it now names the repositories it indexes again (`Indexing
  again: <path>`) or removes (`Removing from the index: <path>`). The full rebuild keeps its line.
- **The help of `--repro` names its files:** `cmeta-repro-input.json`, `cmeta-repro-input2.json` and
  `cmeta-repro-output.json`, replayed with `cx @cmeta-repro-input.json` (it named a `cmeta-reproduce-input.json`
  that the engine never wrote). And "Quietly" in the help of `-q`.


## 0.37.3
- **Fix: a repository inside another registered repository keeps its records when the outer one is indexed again.**
  An incremental index (`cx repo plug`, `pull`, `unzip`, `unplug`, `cx repo reindex <repository>`, a repository out
  of reach) removed every record whose path lay inside the folder of a repository it touched - also the records of
  another registered repository nested in that folder, and the outer repository's scan does not descend into it to
  bring them back. Where the engine's source tree (and so its internal repository) lies inside a plugged repository,
  a pull or reindex of that repository took the `cserver` app out of the index ("app cserver not found") until a full
  reindex; plugging an outer repository after an inner one lost the inner one's records the same way. A record is
  now removed only when its own repository is the one indexed again or removed. And `.` (the artifact of the
  current directory) names the deepest repository that holds the folder - it could name the outer one. Tests:
  `test_integration_reindex_nested.py` (a reindex of either repository, the plug order, unplug, an outer repository
  out of reach, the internal repository inside a plugged repository, the current directory).
- **Fix: the folder of the repositories cannot become a repository.** A bare `cx repo plug` plugs the current
  directory, and typed in `~/CMETA/repos` it wrote a `_cmr.yaml` there and registered the folder of the repositories
  itself as the repository "repos" - every other repository nested in it (a test machine, 2026-09-18). `cx repo plug`,
  `init` and `get` now refuse the folder of the repositories of the home and the home itself, with the cure; a folder
  further up is plugged as before - a project can hold its own home (`<project>/.venv/CMETA` when its virtual
  environment is active), and its index keeps the home's repositories nested in it. A folder without a descriptor
  still becomes a repository, and says so (`cMeta info: ... has no _cmr.yaml: it becomes the repository
  "<alias>,<uid>"`). Tests: `test_integration_plug_guard.py`.
- **Fix: a descriptor with a category but no artifact gets its new name written.** The name was made in memory only (a
  typo, `repo_update`), and the next index found a repository that "names no artifact" and left it out.
- **Fix: a home indexed by another installation of the engine follows this one.** Each installation has its own
  internal repository (a uv tool, a virtual environment, an editable source tree), and the index kept the records of
  the one that indexed the home until a full reindex: once that installation was gone (a tool reinstalled onto
  another Python, a virtual environment made again), `cx app find cserver` answered a folder that was not there; an
  incremental index (a plug, a pull, `cx repo reindex <repository>`) wrote this engine's internal repository into
  `repos.json` and its categories into the index, but kept the other one's apps. An incremental index now moves the
  records too, and at its start an engine whose home names an internal repository that is gone indexes its own
  (`cMeta info: the internal repository this home was indexed with is gone ...`). With both installations there, a
  start changes nothing, as before (`cx --reindex` makes the home this engine's). Tests:
  `test_integration_internal_repo_moved.py`.
- **Tests: the engine benchmark and the uid test leave the clipboard alone.** `utils uid` copies the UID to the
  clipboard by default; the benchmark timed 2000 such calls, and where Windows refuses the clipboard (a locked
  workstation, an ssh session, a service) pyperclip waits 0.5 s per copy - the benchmark test ran past its 900 s. Both
  now pass `clipboard: False`.


## 0.37.2
- **Fix: a full reindex inside a container.** The new index replaces the old one by renaming the index folder away;
  on overlayfs (a later step of a Containerfile, any container started from an image whose home already has an index)
  a folder of a lower image layer cannot be renamed, and `cx --reindex` failed with `Invalid cross-device link`;
  the entrypoint of cMeta's container templates hid it. On EXDEV the new index now replaces the old one file by file.
- **Fix: a repository in a folder this process cannot write is read without a lock file.** A read takes the lock
  of the file through its sidecar `<file>.lock`; in a read-only folder (a read-only mount, a repository mounted into
  a container under another uid, another user's folder) that file cannot be created, and the read waited the whole
  lock timeout (30 s) before failing as "locked by another process" - `cx repo plug` of such a repository failed.
  Such a lock is now refused at once (`utils.files.LockFileRefused`: EROFS; on POSIX the folder's access for this
  process; on Windows a probe file of another name refused as well, so a lock file being deleted stays a busy lock):
  a read goes on without it, a write fails at once and says that the folder is read-only for this process.
- **Executable website artifacts.** `cx website run <entry> <action> -- <options>` invokes the Python
  manager named by `website.runner` in the entry's `_desc.yaml`, using literal arguments and returning
  its exit code. `website build` delegates to that manager for executable entries; static websites keep
  the existing template builder. Runtime setup, state management and deployment actions remain in the
  entry. See `internal-repo/category/website/README.md`.


## 0.37.1
- **Fix: a process that lives on (a cserver) runs a changed task with its changed helpers.** `utils.sys.load_module`
  loads a module again when its file changes (the hot reload of a cserver), but its `from . import <helper>` got
  the helper modules loaded before: after a task and its helper were updated, a cserver failed with "module
  'task_c36be4b9314a45e0.setup.upgrade' has no attribute 'newest_allowed'" until it was restarted, and a change
  to a helper alone was never seen. Now a module loaded again first forgets the helper modules of its package,
  and a changed helper - also one imported inside a function - loads the module again; the helpers are checked at
  most once a second per module (`HELPER_CHECK_SECONDS`), the module's own file on every call as before. Measured
  with the module section new in `tests/benchmarks/benchmark_engine.py` and a cached `cx tool setup git` in one
  process (41 module calls, ~20 helpers): no change beyond the noise on Windows and Linux; checking the helpers on
  every call would have cost ~12 us per helper on Windows (+5% on that call). Tests: `test_utils_sys_load_module.py`.


## 0.37.0
- **The words of the command line are read by what a command expects.** For the parameters a command annotates
  `bool` (`sort: bool = False`, as `--help` shows), `--sort=no` now hands it `False`: yes/no, true/false, on/off
  and 1/0 in any case are booleans, and any other word is an error naming the parameter and the command.
  Before, the command got the string `'no'`, which is true - a latent bug in every such parameter. A parameter
  without the annotation gets the text as it is; the Python API is never read (it passes Python values), and
  neither is a nested call. A category can also describe the sensitive parameters of a command in its `_cmeta`
  (`cli_params`, per command: a type among bool, int, float and str, allowed `values`, a `min` and a `max`), and
  the engine converts and checks exactly those - the gradual way: describe what matters, when it matters. Two
  switches keep the words text as before: `CMETA_CLI_TYPES=off` for a process and `cli_types: false` in a
  category's `_cmeta`. The helper is `utils.cli.typed_params_from_cli`; the aops task category calls it for a
  task's `run()`, so `--x=no` and `--use.<key>.x=no` reach a task as booleans too (cmeta-aops 0.46). The cost is
  below a microsecond per call. Docs: using-cmeta.md §3.5, common-commands.md, the use-cmeta-cli skill.


## 0.36.0
- **The command line: free text with `=` stays text, a negative number is a value, a control flag takes a word,
  and `--` is refused in words.** Four small corrections of the parser, none of which changes a command that
  worked: (1) a bare `key=value` is a flag only when the part before the first `=` looks like a key (a letter or
  `_`, then letters, digits, `_`, `.`, `,`, `-`) - `cx host run h "echo a=b"`, a URL with a query string or a
  Python one-liner with `==` was cut into a parameter named by its first words ("unexpected keyword argument
  'echo a'") and is one positional argument now; every key that worked (`name=v`, `a.b=v`, `tags,=a,b`,
  `name=John Smith`, `path=C:\x\y`) works as before; (2) a negative number (`-5`, `-1.5`) is a positional
  argument, not a flag named `5` (`--delta=-5` was and is a value); (3) the engine's own control flags
  (`--quiet`, `--verbose`, `--json`, `--debug`, ...) given a word - `--quiet=yes`, `--json=no` - took the value
  converted for the flag before them or failed with "cannot access local variable 'converted_value'" (a typo);
  they read yes/no, true/false, on/off, 1/0 now and refuse any other word by name; (4) text after `--`
  reaches a command as `unparsed`, and a keyword-style command that has no such parameter says `"<category>
  <command>" takes no arguments after "--"` instead of Python's TypeError. The docs said `--key value` was a
  form: it never was (`--key value` is the flag `--key` and a positional `value`) and the docs say so now.
  Tests: `tests/core_tests/test_cli_parse_table.py` - the table of every token kind, every bool control flag
  with every word, the three command styles with text after `--`, and the command line end to end.


## 0.35.2
- **Any lock timeout is waited for as given, and it is the whole wait.** `CMETA_LOCK_TIMEOUT`,
  `CMETA_INDEX_LOCK_TIMEOUT` and the cache wait of cmeta-aops (`CMETA_CACHE_WAIT_TIMEOUT`) took `inf`, `nan` or a
  number over Python's `threading.TIMEOUT_MAX` (4,294,967 s on Windows, about 49.7 days), and a waiter that found
  the lock busy failed after its notice with Python's own error (OverflowError, ValueError) instead of waiting -
  only under contention, so it went unseen. Now `inf` waits until the lock is free ("waiting without a limit"),
  a value over `TIMEOUT_MAX` waits as long as Python can, and `nan` is no number of seconds: the default, with the
  warning a word gets. `PathLock.acquire` refuses a nan timeout by name and counts it from its start: the wait
  for another thread of the same process is part of it (before, the full timeout began again after it).
  Tests: `tests/core_tests/test_utils_files_lock_limits.py`.
- **The index keeps the newest meta of an updated artifact.** `update` wrote the meta file under its lock and
  then the record of the index under the index lock, from its own copy of the meta: two updates that crossed
  between the two steps left the older meta in the index (the file had both changes; a `find` on the other one
  missed the artifact until the next update or reindex). The record is now written from the file, read again
  under the index lock. Tests: `tests/internal_repo_tests/test_integration_concurrent_updates.py` - eight
  processes updating one artifact with the OS lock and with the soft lock, and the crossing forced in one
  process. `move`/`copy` and the reindex of one artifact have the same two steps and are left as they were.
- **A command stopped by its timeout is stopped with every process it started, and says so.** On Linux and macOS
  `utils.sys.run(timeout=...)` sent SIGTERM to the command's process group and then waited for it without a
  limit: a process that ignored SIGTERM went on running, and a call that captured the output waited for its end.
  Now whatever is left in the group after `RUN_STOP_GRACE_SECONDS` (3) gets SIGKILL, and the result has
  `timed_out: True` - the return code -1 alone also means a command that cannot be started, and on Linux and
  macOS one ended by SIGHUP. The session of the command is made with `start_new_session=True` instead of
  `preexec_fn=os.setsid` (no Python code between fork and exec, which can deadlock a program with threads).
  Windows (a Job Object) stopped the whole tree already; its helper takes an optional `timeout_info`, its return
  value is unchanged. Tests: `tests/core_tests/test_utils_sys_run_timeout.py`.
- **Durations on the monotonic clock.** A read without a lock (`safe_read_file`) retried a failing read for
  `READ_RETRY_SECONDS` on the wall clock: when the clock was set forward between the start and the first check
  (NTP, a virtual machine's clock sync - WSL2 was seen stepping it by seconds every 30 s), the file was never read
  and the call returned success with no data. Now the monotonic clock, and always one try. The tests of locks
  and timeouts measure on the monotonic clock as well; two of them set the wall clock on purpose. The timing
  prints of a reindex, of the utils category's scan and of cserver.browse moved to the monotonic clock too, and
  a test guards the rule for the whole package (`tests/core_tests/test_durations_use_the_monotonic_clock.py`:
  every `time.time()` that is subtracted, added or compared, with the two places that compare the wall clock
  with a time written into a lock file as the allowed exceptions).
- **A soft lock's heartbeat is pushed to the drive** (an fsync after each beat): another NFS client sees the line
  of a live holder change when it is written, not when the client's cache is written back (measured between two
  machines over NFS: every ~5 s without it, against 20 s of silence before a takeover). Only the heartbeat - a
  background thread, once every 2 s: at the acquisition an fsync cost 1.4 to 3 ms per lock in soft mode
  (measured on NTFS, ext4 and WSL2's 9p). New tests of the soft lock: a silent line of a live pid of this system
  (a pid given again) is taken after the silence, a holder whose threads keep every core busy keeps beating, and
  the counter of six processes stays exact with every core busy.
- Docs: seven places still said that a waiter's notice goes to the standard error (it is a `cMeta warning:` line
  on the standard output since 0.35.1).
- **`cx --print-home` prints the cMeta home and nothing else.** One line on the standard output: the absolute path
  of the home this command line uses (`--home`, `CMETA_HOME`, a virtual or conda environment, `CMETA_HOME2`,
  `~/CMETA` - the same choice as every command), without any network access or index, and a home that does not
  exist yet is not set up. For scripts, which read the home from `cx --version` until now - a report for people
  that asks cTuning.ai for the newest version and ends with an error when it cannot be reached. The flag acts on
  its own only; after a category it stays an ordinary parameter of the command. In Python:
  `config.home_path(home=None)`, the home that `CMeta(home=home)` uses. Tests: `tests/core_tests/test_config_home.py`.
- **`cx --version` names the folder of an editable or folder install as its system writes it.** The lines
  "Installed as" and "Update with" took the folder from the file URL the installer records and decoded only `%20`:
  on Windows they showed `D:/%21My_Repos/...`, and the `git -C "..." pull` they suggested failed for any folder
  with `!`, `#`, `+`, an accent and the like. Now every escape is decoded and a Windows folder keeps its drive
  letter (or server) and backslashes: `git -C "D:\!My_Repos\...\cmeta" pull`. A cMeta installed from a folder
  without `-e` is reinstalled from the URL the installer recorded: pip takes only a URL after `@` (the path it was
  shown failed with pip, and with uv when the folder name had an escape). Tests: `tests/core_tests/test_install_info.py`.


## 0.35.1
- **A new home says where it is and what chose it.** The home is chosen as before - `CMETA_HOME`, else
  `<VIRTUAL_ENV>/CMETA`, else `<CONDA_PREFIX>/CMETA`, else `CMETA_HOME2`, else `~/CMETA` - and nothing of that
  changes. What is new is that cMeta says so: the command that sets up a new home (no `repos.json` yet)
  prints one line, `cMeta info: a new cMeta home is set up in <home> (chosen by ...)`, with the folder and the
  variable that chose it, and `cx --version` has the line `cMeta home chosen by: ...` after the home path. Inside a container image that exports
  `VIRTUAL_ENV` the home is `<environment>/CMETA`, and a script that expected `~/CMETA` copied files to the
  wrong place without a hint. Through the API without the console nothing is printed (the line goes to the
  log). New in `cmeta.config`:
  `home_from_env()` (the home and the variable) and `home_choice(home)` (the same in words). The docs say
  that a script asks `cx --version` for the home and `cx repo find <alias>` for a repository's folder.
  Tests: `tests/core_tests/test_config_home.py`.
- **The standard error is for errors only: information and warnings go to the standard output.** Errors are
  printed as before, on the standard error as `cMeta notice: <error>!`. Three warnings went there too and now
  go to the standard output as `cMeta warning: ...` lines, logged as before: a wait for a lock (after 3 s,
  naming the holder), a registered repository that cannot be reached, and a reference to an artifact that was
  migrated. Tools that take any output on the standard error for a failure - Windows PowerShell 5.1 with
  `2>&1`, CI steps - no longer see one where there is none. `--json` is unchanged: the JSON follows the
  command's console output and the line of dashes. New: `utils.common.console_line(message, kind)`. Tests: the
  notices in `test_utils_files_writes.py`, `test_integration_repo_unreachable.py`, `test_integration_migrate.py`.
- **`cx cache show --duplicates` and `cx cache clean --duplicates`.** Two usable cache entries are
  duplicates when no request can tell them apart: the same name (the alias without the UID at its end), task,
  tags (the state tags aside), parameters and path - a path inside the entry's own folder, such as the
  `tool_path` of a tool installed into its entry, counts as the same in both. An entry with a name of its
  own (the build workspace of a program, `task--program--<program>`) is found by that name and is nobody's
  duplicate. Duplicates come from a run with `--new` or from identical requests that ran at once before
  cmeta-aops 0.45. `show --duplicates` lists them group by group, the newest first (the entry the
  task engine of cmeta-aops takes), and says which one stays; `clean --duplicates` keeps the newest of each
  group and removes the others, and nothing else (with a state flag such as `--failed` both are removed). An
  entry that is being built, or whose last attempt failed, is never a duplicate. New in the cache category:
  `selection_identity(artifact)` and `duplicate_groups(artifacts, states)`. Tests:
  `tests/internal_repo_tests/test_cache_states.py`.
- **A test of the soft lock passes in a virtual environment on Windows.** There `python.exe` is a launcher that
  starts the interpreter as its child, so the pid of the process a test starts is not the pid the holder writes
  into its lock file: `test_a_live_soft_holder_judged_gone_by_mistake` compared the two and failed (the CI and
  the earlier runs used a Python without a venv). The holder now prints its own pid and the test compares with
  that.


## 0.35.0
- **A registered repository that cannot be reached stays registered.** When the index was built - a full
  `cx --reindex`, or the incremental index of `pull`, `plug`, `unplug` and `cx repo reindex` - and the folder
  of a registered repository was not there (a detached USB drive, a network share that was down) or its
  `_cmr.yaml` could not be read, the repository was dropped from `repos.json` without a word and had to be
  plugged again; one transient miss was enough. Now its line stays in `repos.json`, in its place, marked
  `unreachable: true`; the repository is left out of the index (in an incremental run its records are
  removed, so that a find does not hand out artifacts whose folder is away); a notice names it and the two
  commands (on stderr with the console, always in the log). When the folder is there again, the next index
  run of any kind indexes it as if it had just been plugged and clears the mark - also `cx repo reindex
  <path>`, which now accepts the folder of a registered repository that is not in the index. `cx repo unplug
  <path>` forgets a repository by the path of its folder, reachable or not (before, `unplug` knew aliases
  only). Fixed on the way: the stored descriptor of a repository plugged with `--keep` was left out of
  `repos.json` whenever the file was rewritten while the repository was reachable, so the next time its
  drive was away it was dropped like any other; a `_cmr.yaml` without an `artifact` name ended the index with
  a `KeyError` (now: unreachable, with the reason); the pause "Fix it or press Enter to continue!" of an
  ambiguous category alias ended the index with `EOFError` when nobody could answer (now: it goes on).
  Tests: `tests/internal_repo_tests/test_integration_repo_unreachable.py`.
- **The soft lock: no clock of the drive, a heartbeat, the system in its line, a stale one taken over by
  one waiter in one step, and a way to ask for it on a shared folder.** The soft lock is the fallback of
  `PathLock` where a file system refuses OS locks (some FUSE, 9p and SMB mounts); nothing changes where OS
  locks work. (1) How long ago a soft lock was taken is now counted from the time its holder wrote into the
  file; before, it was the time the file system gave the file, compared with this machine's clock - on a
  drive that keeps another clock (a Windows drive inside WSL2 is seconds off, a network share can be more)
  a lock file made a moment ago looked old, so the grace of a holder that has just released and exited did
  not hold there. An empty lock file, which nothing dates, is a leftover once a waiter has seen it empty for
  2 seconds (or when the drive dates it more than 10 minutes back). (2) **The holder beats.** It keeps its
  lock file open and rewrites the time in its line every 2 seconds (a daemon thread; the line is rewritten
  in place, so the file is never empty or shorter); a waiter that has seen the same line for 20 seconds on
  its own monotonic clock knows the holder is gone - without comparing two machines' clocks, however long
  the lock has been held (the old rule took a lock of another host for abandoned after 10 minutes, a build
  of an hour included), and without a pid it cannot check (so a holder that crashed on ANOTHER system is
  seen as running - by `cx cache classify` too - for those 20 seconds; one of this system is known at once by
  its pid). (3) **The line names the system** (`pid host
  time system`: a short hash of the kernel's boot id and the pid namespace on Linux, of the machine id on
  Windows and macOS), so a waiter checks the pid only when it is a pid of its own system: Windows and WSL2
  share the host name and have different pids, a container shares the kernel of its host and has its own
  pids; a dead pid of the same system is still known at once, a live one keeps its lock. A lock file of
  cMeta before 0.35.0 (three words, no heartbeat) is judged as before. (4) A stale lock file was renamed
  away, checked and - when it was not the judged one - put back; between the two a third process could
  take the free path, which under load could end with two holders, a leftover `<lock file>.stale-*`, or a
  lock file carrying the line of a live process that did not hold it any more - a lock nobody could take
  for as long as that process lived. Now the waiter makes the file that replaces the stale one exclusively,
  under a name of that stale file (`<lock file>.take-<checksum>`: one waiter only), checks that the file at
  the path is still the one it judged, and puts its own in place with one rename - the path is never free
  in between, and a waiter that comes a step later finds another file there and leaves it. The file is
  closed before the rename on every platform (Windows refuses to rename a file the process has open; a
  Windows drive seen through 9p - WSL2's `/mnt/d`, a container's bind mount - shows nothing at the new path
  while the descriptor is open) and opened again at its new path to be held. (5) A single try
  (`timeout 0`: the probe behind `cx cache classify`) takes the lock of a dead process in that try; before,
  it cleared the file and still reported the lock held once. (6) A holder checks, after it took the lock,
  that the file at the path is its own (the open descriptor, or its line), and removes the file at release
  only when it still is; on Windows a held lock file cannot be replaced at all, so a live holder there is
  never taken over by mistake. (7) The empty file that a refused OS-lock attempt leaves is taken over the
  same way instead of being removed outright. (8) A forked child of a holder never releases its parent's
  lock, and starts with thread locks of its own (the ones it inherits may have been held by a thread of the
  parent that does not exist in the child). (9) **Asking for it.** A home or repository that several systems write at once through a shared
  drive - a Windows tree plugged from WSL2 or from a container, a network share - has no lock between those
  systems with the OS locks (each system's lock is invisible to the others; the exclusive create of the
  soft lock file is honoured by all). `CMETA_SOFT_LOCK_PATHS=<folder>[<os.pathsep><folder>...]` (`*` for
  everywhere) makes every lock file under those folders use the soft lock in that process, and `lock: soft`
  in a repository's `_cmr.yaml` does it for that repository on every system that plugs it (registered when
  it is plugged and at the start of every process, from the index of repositories; the API is
  `utils.files.use_soft_lock_under`). Everything else keeps the OS locks: a lock cycle costs what it did.
  (Each system still keeps its own index of such a repository in its own home: what another system created or
  changed there is seen after `cx repo reindex <alias>`; the files are always current and no update is lost.)
- **The engine's own category API is imported once.** `category_api_v1.py` - the base commands of every
  category - was loaded by its path under a name made from its folders (`cmeta.cmeta.category_api_v1`),
  and its relative imports made a second copy of the engine's modules in the process (`cmeta.cmeta.utils.
  files` next to `cmeta.utils.files`), each with a state of its own: the registries of the path lock among
  them, so the soft lock asked for a folder was unknown to the copy that wrote the artifacts, and the
  threads of one process were serialized on a path by two registries instead of one (the OS locks kept
  them apart all the same). The loader now imports a module of the engine's own package by its real name
  (`cmeta.category_api_v1`); category APIs of repositories are loaded as before.
- **A lock with a note leaves no lock file behind on exFAT under macOS.** There an empty file reports a
  placeholder inode that becomes a real one at its first write: the lock noted the identity of its (empty)
  file when it took it, the note of the holder (the index lock of a reindex, a cache entry being built)
  changed it, and at release "the file at the path is not ours" left `<path>.lock` behind. The identity is
  now asked from the open file at release.
  Tests of both: `tests/core_tests/test_utils_files_path_lock.py`.
- **Python 3.15.** The suite runs on Python 3.15 in CI, next to 3.9 and 3.14 (Linux, Windows, macOS); nothing
  in the engine needed a change. `pyproject.toml` carries the classifier.

## 0.34.2
- **The cache category knows the state of an entry, and a delete holds the folder's lock across its two
  steps.** `cx cache classify` (the API `classify`) tells for every entry whether it is `ok`, `running` (the
  folder's lock is held by another process: an attempt of the task engine), `crashed` (the `tmp` tag of an
  attempt whose process is gone), `failed` (the `failed` tag, or a result file with `return > 0`) or `broken`
  (a result file that cannot be read, a result missing from an entry the task engine made - its request
  record or the ctx file of a finished attempt is there - or the recorded `tool_path` / `git_path` gone; a
  cache artifact that never carries a result, such as a program's build workspace, is `ok`); `cx cache show` prints the state of
  each entry and takes `--state=<states>`; `cx cache clean` removes the crashed entries by default (before:
  every `tmp` entry, a running one included), `--failed`, `--broken`, `--unfinished` (the three) and `--all
  --force` the others, and never a running entry. The task engine of cmeta-aops 0.45.0 builds its resume
  rule on these states. An artifact's `delete` now takes the lock of the artifact's folder (the one
  `safe_delete_directory` takes) before it removes the index record and keeps it until the folder is gone:
  a folder in use by another process (a cache entry being built) makes the delete wait and then fail as a
  whole, instead of removing the record and leaving the folder behind (`safe_delete_directory(file_lock=...)`
  uses a lock the caller holds). `safe_write_file` takes `safe_dump` (as `write_file` does);
  `cmeta.utils.files.acquire_with_notice` is the public name of the wait-with-a-notice helper. Tests:
  `tests/internal_repo_tests/test_cache_states.py`.
- **A download cut by the network is an error, and an interrupted download can be continued.**
  `utils.net.download` now compares what arrived with the size the server announced (`Content-Length`). A
  connection that ended early - a proxy, a dropped link - used to return success with a short file, because
  Python's HTTP client returns the bytes it got and raises nothing; the caller then unpacked or installed a
  truncated archive. It is an error now (`'incomplete': True`, with `size` and `total_size`); the bytes
  received stay in the file. A body with neither a length nor chunks still ends where the connection ends.
  With the new `resume=True` (off by default: other callers are unchanged) a file left by an interrupted
  call is continued: the bytes on disk are kept and the rest is asked for with an HTTP range request under
  `If-Range`, so the server sends the rest only if the file is still the one the first bytes came from - its
  strong ETag, else its Last-Modified date, recorded with the URL and the size in `<file>.resume` next to the
  partial file. The download starts over whenever that cannot be guaranteed: no record, another URL, a server
  that names no validator (or only a weak ETag) or does not serve ranges, a file that changed, a range answer
  that does not fit; a server that fails on range requests gets one request for the whole file, and the
  partial file is replaced only when that answer has arrived. A partial file that already holds every byte
  needs no request. The result has `resumed_from` (0 for a full download), `size` is the size of the file.
  Tests: `tests/core_tests/test_utils_net_download.py`.
- **A question that nobody can answer is an error of the command, not a traceback.** Without a terminal - a
  detached job, `nohup`, a CI step, a pipe that has no more lines - `input()` raises `EOFError`, and a command
  that asked ended in a traceback. The engine's questions go through the new `utils.common.ask`: no terminal
  is an error that names the flag which makes the question unnecessary - `-f` for the deletion of an artifact
  (nothing is deleted), `-q` for a selection among several artifacts, the CID as an argument instead of
  `--ask` - and never a made-up answer; the optional name of a new dated artifact is the empty answer, as
  when Enter is pressed. A terminal and a piped answer (`echo y | cx ...`) are as before. Tests:
  `tests/internal_repo_tests/test_no_terminal_questions.py`.

## 0.34.1
- **The index lock: a full reindex no longer loses the writes made while it runs, and two rebuilds no
  longer race for the swap.** A full `cx --reindex` builds the new index in a temporary folder and swaps
  it in when it is complete; a record written to the live index meanwhile by another process (a
  create, update, delete or reindex of an artifact) was lost in the swap, and a deletion came back as a
  record whose folder was gone. The lock file `<home>/index.lock` - the sidecar of the index folder,
  which the swap leaves in place - is now held by the full reindex for its whole rebuild and swap, by
  the index of pulled or plugged repositories for its duration, and by every write of a record for a
  moment: a writer that arrives during a reindex waits for it (a notice on stderr after 3 s naming the
  reindexing process, which leaves a note in the lock file; `CMETA_INDEX_LOCK_TIMEOUT`, 600 s by
  default, bounds the wait, then the write fails with an error) and then writes into the new index; two
  reindexes run one after the other; several processes starting on a fresh home at once build one
  index, the others wait and find it; a process that starts during the swap waits instead of
  rebuilding. Under the same lock a reindex removes the `index.tmp-*` / `index.old-*` leftovers of
  killed rebuilds (before, only its own). Readers never take the lock, so lookups cost what they did; a
  write costs one more lock acquisition. `PathLock.acquire` takes a `note` and `PathLock.read_note`
  reads it. Tests: `tests/internal_repo_tests/test_integration_index_guard.py` (writers of every kind
  during a paused reindex, two reindexes at once, four first runs on a fresh home, the leftovers, the
  notice and the timeout, the note). With it, the first run creates the home and its local repository
  folder with `exist_ok`: two first runs on one home at once no longer fail each other with "cannot
  create a file when that file already exists".
- **The write side made whole: a writer waits 30 s for a busy lock and says who holds it, every
  structured file is written atomically, a create is one step under the index lock, the index of
  repositories holds the lock of `repos.json`, the reader cache keys on time, size and inode, a replace
  is retried until the lock timeout, `find` hands out copies, index files use pickle protocol 4.**
  - A writer that found the lock of a file held (an index file, a meta, `repos.json`) waited 3 s and
    failed; under load (server workers, a test matrix) a `create` had written its meta and then failed to
    index it, leaving a folder the index did not know. A writer now waits up to `CMETA_LOCK_TIMEOUT`
    seconds (30), prints a notice on stderr after 3 s naming the holder when it left a note in the lock
    file, and then fails with an error that names the holder and the variable. `timeout=None` (the new
    default of `safe_read_file`, `safe_write_file`, `safe_delete_directory`, `lock_path`) means the
    engine's timeouts; an explicit value is used as before; without a lock, a read that fails is still
    retried for 3 s. `cmeta.utils.files.lock_timeout()` reads the setting.
  - `safe_write_file` writes a JSON, YAML or pickle file atomically by default (`<file>.tmp` + one
    replace; text stays in place): a new artifact's meta, the first run's `repos.json` and local
    repository meta, a new category index file and the files of the internal categories can no longer be
    seen half-written or left broken by a crash (a broken meta made the next reindex skip the artifact).
    A failed write removes its temporary; the mode of the target is kept; a symbolic link is written
    through; a read-only target is refused as before.
  - `create` makes the folder, the meta and the record under the index lock (`Repos.lock_index`,
    `add_to_index(index_lock=...)`): a full reindex never sees a half-made artifact, several creates of
    one artifact at once end with one artifact and "already exists" errors (return code 8), and a create
    whose record cannot be written removes what it made.
  - The incremental index (`pull`, `plug`, `unplug`, `repo reindex`) reads and rewrites `repos.json`
    under its lock: a plug or unplug of another process at the same moment is neither lost nor read
    half-written.
  - The reader cache of the index (`safe_read_file_via_cache`) is keyed by the modification time in
    nanoseconds, the size and the inode instead of the modification time in seconds: two writes within
    one tick of a coarse file system (FAT, exFAT, some network mounts) no longer leave a long-running
    process with a stale index; an index file read before that is missing for a moment (a replace on a
    mount whose rename is not atomic, such as 9p, or the swap of a full reindex) is retried a few times
    (75 ms at most) before "not found" - a file never seen is still not retried; its dict is updated
    under a lock for the threads of one process; two `stat`s fewer per lookup.
  - A replace whose target is held open (Windows: a reader of an index file, a scanner) is retried with
    a delay that doubles from 1 ms to 100 ms until the lock timeout, instead of 10 times 0.1 s; a target
    that cannot be written at all fails at once.
  - `find` hands out one-level copies of the records it returns (the record, its `cmeta`, its `tags`;
    made after its tag and match filters, so only what is returned pays for it): a caller that edits
    what it gets (the aops selection adds a tag) no longer edits the cached index of its process. Deeper
    values, and the records of the lower-level `find_in_index`, are shared and must be left as they are.
  - Index files are written with pickle protocol 4, readable by every supported Python whatever the
    default of the Python that writes. Tests: `tests/core_tests/test_utils_files_writes.py`,
    `tests/internal_repo_tests/test_integration_create_guard.py`; the index guard test now checks that a
    create waits before it writes its folder.

## 0.34.0
- **The engine's own path lock replaces the `filelock` library: two processes can no longer hold one
  lock at once, and lock files are still removed after use.** The previous lock removed its file after
  releasing it; with `flock` on Linux and macOS a process waiting on the removed file and a newcomer
  that created a new one then both acquired, and one of two concurrent index writes was lost (seen with
  six `cx log reindex` at once on WSL2 and in a container). `cmeta.utils.files.PathLock` removes the
  file BEFORE releasing (after closing it on Windows, where an open file cannot be removed) and checks
  after acquiring that the file it holds is still the file at the path, trying again otherwise. It takes
  a byte-range lock (`msvcrt.locking`) on Windows, `fcntl.flock` on POSIX, POSIX record locks
  (`fcntl.lockf`) where the file system refuses `flock` (NFS and some network mounts), and a soft lock
  file (`pid host time`, created exclusively; a stale one - its process dead on this host, or older than
  ten minutes when left by another host - is removed by the waiter that finds it) where the file system
  refuses both (some FUSE, 9p and SMB mounts). The threads of one process are serialized on the path
  first, so the lock is safe for threads as well as processes in every mode. A busy lock is polled every
  1 to 25 ms instead of every 50 ms. The timeouts, the lock file names and the functions that use them
  (`safe_read_file(lock=True)`, `safe_write_file`, `safe_delete_directory`, `lock_path` / `unlock_path`)
  are unchanged; `filelock` is no longer a dependency. Tests: `tests/core_tests/test_utils_files_path_lock.py`
  (one holder at a time, the file removed on release, eight processes and sixteen threads through one
  counter, the engine's read-modify-write cycle under contention, a killed holder, the removed-file race
  replayed deterministically, a lock file that is not its own left alone, the soft lock and its stale
  files, the POSIX record-lock fallback, timeouts, `safe_delete_directory` and `safe_write_file`);
  `test_several_processes_reindex_at_once` passes on every platform (it was expected to fail on Linux).
- **`tests/benchmarks/benchmark_engine.py`: a benchmark of the engine's hot paths** - the index reads
  behind `find`, the locked writes behind `create`, `update`, `delete` and `reindex`, the full reindex, the
  reload after a change, the primitives (stat, lock, record copy, pickle, atomic write), concurrent creates
  and the `cx` command line - on a home of its own with N hand-made artifacts; `--json` writes the numbers
  and `--compare <json>` prints the ratio against an earlier run. A smoke test runs it in the suite.
- **`cx <category> reindex [<artifact>]`: the index record of one artifact (or of several) is refreshed
  from its folder, and no file is changed.** The meta file is read from the artifact's folder on disk
  and the record in the category's index is rewritten from it: the alias is the folder's name, every
  other alias that still pointed at the artifact's UID is dropped, and the path, the meta and the
  sharding depth are what a full `cx --reindex` records. Use it after a meta was edited by hand, after
  a folder was renamed, moved or copied in from another machine (bisync, a USB disk), or when a lookup
  looks stale - instead of the whole `cx --reindex`, and instead of an empty `cx <category> update`,
  which refreshes the record but also rewrites the meta file (a new timestamp and a generator record,
  which a bisynced folder then carries back). The artifact is named by its alias, UID, alias,UID or
  repo:alias, with wildcards; `--tags` prunes; nothing names every artifact of the category. A folder
  the index does not know yet (made or renamed by hand) is found on disk in the repositories; an
  artifact whose indexed folder is gone is looked for by its UID in its repository, so the new name,
  the UID or the old name all work after a rename by hand. No folder is touched, and the only record
  `reindex` ever removes is that of an artifact whose folder, still there, holds another artifact now
  (replaced by hand) - a record a `delete` would act on by removing the other artifact's folder - and
  it says so. A folder that cannot be found, a meta that cannot be read or has no valid `artifact`
  UID, a meta of another category, or one UID found in two existing folders is an error that leaves
  the index as it was (`--ignore_errors` reindexes the other artifacts and reports these). `index`,
  `update`, `move` and `migrate` keep their behaviour. Tests: `tests/internal_repo_tests/test_integration_reindex_artifact.py`
  (a hand-edited meta, YAML and JSON, the record of a full reindex, renames by hand found by the new
  name, the UID or the old name, a rename twice, a case-only rename, two spellings on a case-sensitive
  file system, a folder replaced by another artifact, a folder moved and its old name taken, one UID
  in two folders, a missing folder, an unreadable meta, an invalid UID, an upper-case UID, another
  category's folder, a non-ASCII alias, wildcards, tags, a repository, a repository with `subdir`,
  everything, a UID-named folder, a sharded category and a rename inside it, a `no_index` category, a
  category without an index file yet, the record of a category itself, the shipped internal repository,
  a migration stub, the CLI, several processes at once).
- **`cx repo reindex <repository>`: one registered repository is indexed again.** Its `_cmr.yaml` is
  re-read and its artifacts are rescanned with the incremental index that `pull`, `plug` and `unzip`
  use, and the records of the other repositories stay as they are. The repository is named by its
  alias, UID or alias,UID (wildcards allowed), by the path of its folder (or of a folder inside it),
  or by `.` for the repository of the current directory. A repository whose folder or `_cmr.yaml` is
  not there (a detached drive) is refused and nothing is changed. `cx --reindex` stays the full
  rebuild of every repository. Tests: `tests/internal_repo_tests/test_integration_repo_reindex.py`.
- **The incremental index drops the records of a category of which a repository holds no artifact
  any more.** When a repository was indexed again (`pull`, `plug`, `unzip`, now `repo reindex`), the
  records of its deleted artifacts were removed only from the index files of the categories in which
  the repository still had an artifact: when its last artifact of a category was gone, that record
  stayed and the lookup kept answering with a folder that did not exist. Every existing category
  index now takes part in the removal. The full `cx --reindex` is unchanged.
- **A wildcard search in a `no_index` category returns only the folders the pattern names.** The scan
  that finds the artifacts of such a category (and that `reindex` uses to find folders on disk)
  applied the pattern only in sharded categories; in a plain one, `cx <category> find "name-*"`
  returned every artifact. The pattern is now matched against the folder names, case-insensitively,
  as the sharded scan does; and an exact alias now finds every folder that spells it (two spellings
  can coexist on a case-sensitive file system), not only the first. The same scan no longer stops
  with a `KeyError` on a meta file that has no `category` key: the folder is skipped with a warning,
  as a folder without an `artifact` key is.
- `Repos.add_to_index` takes `clean_aliases=True` to drop, in the same locked write, every other
  alias of the alias index that still lists the UID being written; its result carries them as
  `dropped_aliases`. The default is unchanged.


## 0.33.1
- **A command's output is decoded on any machine in any language, and never fails.** `utils.sys.run`
  captured output in the text mode of `subprocess`, which decodes with the locale's encoding and
  strictly: a byte that encoding does not define (UTF-8 from git or Python on a French Windows,
  Cyrillic, a CP850 "É" from a cmd-line tool) raised inside `run()` and the command came back with exit
  code -1 and no output (seen on 2026-10-07 while probing a French Windows 11 PC). The output is now
  captured as bytes and decoded by the new `utils.sys.decode_output`: UTF-8 first (a byte-order mark
  dropped), then the machine's own code pages (on Windows the console's OEM page and the ANSI page, as
  Python's `oem` and `mbcs` codecs resolve them; elsewhere the locale's encoding when it is not UTF-8),
  each strictly so that the first that fits is taken, and UTF-8 with replacement characters as the last
  resort. Line endings are normalised to `\n` as before; `None` stays `None`. The same decoding applies
  to the timeout paths (the Job Object on Windows, the process group elsewhere) and to pip's output in
  `packages.py`. `decode_output(data, encoding=...)` lets a caller name an encoding it knows. Tests:
  `tests/core_tests/test_utils_sys_decode.py` (including stand-ins for a French Windows and a Latin-1
  Linux).


## 0.33.0
- **`cx --reindex` builds the new index completely before it replaces the old one.** The index files
  are written to a temporary sibling folder of the index (`index.tmp-<pid>`) and swapped in place of the
  previous index only when every category has been indexed; a reindex that fails or is interrupted midway
  removes that folder and leaves the previous index intact and usable. Before, the index files were
  deleted first, so an aborted reindex left an index with `repo.pkl` alone and every command failed.
- **A category UID found in two repositories is a warning, not an error that aborts the reindex.** The
  warning names the path kept (the first repository in `repos.json`) and the path skipped; the artifacts
  of both repositories resolve through the kept copy. The same holds when the second repository is
  plugged or pulled (the incremental index).
- **`ai_uses` in `_desc`:** the directed counterpart of `connections` - the list of artifacts whose memory and
  skills an artifact's AI sessions read (one list, one direction, like `uses` in tasks; an entry is a cRef string
  or a dict with `cref`). `cserver.browse` reads it into its connection index, draws it as a dashed arrow, lists
  "AI uses" in the detail and marks who reads an artifact among its incoming links; the index line and the graph
  status count it. `connections` stay the undirected links of the graph.
- **`/browse` searches the text of the `_desc` files.** Words and phrases find the description of an
  artifact as well as its meta (not its `connections`, `uses` and `ai_uses` lists, which the graph shows);
  the snippet says where (`_desc.notes: ...`). New qualifiers: `_desc:<text>` (the whole `_desc`, its links
  too), `_desc.<key>:<value>` (dotted keys, any item of a list, `*` `?` patterns) and `has:_desc` /
  `has:_desc.<key>`, each with `-` for not. The status line says how many descriptions were searched. The
  terminal command `cx cserver.browse query` searches them too.
- **`/browse` keeps what every `_desc` declares in the cache artifact `cache::cserver--browse`** (the
  `local` repository; created on first use, made again after `cx cache rm cserver--browse`), never in the
  index folder: connections, uses, ai_uses and the text, by file, mtime and size. A new worker process of
  the server, a restart or the terminal command read again only the `_desc` files that changed (11,000
  artifacts: ~0.3 s instead of 1-3 s); the file is replaced atomically, so processes never read half of
  it. The index is also checked again, in the background, on a request more than 30 s after the last
  check, so an edited `_desc` is found without a reload; only the first build, one after an index change
  and one after a reload are waited for.
- **`/browse` opens an artifact's folder on the server's machine:** **Open folder**, **Shell** and
  **Far** in the detail (the file manager; `cmd` on Windows, Terminal on macOS, the first terminal
  emulator found on Linux; Far Manager, or far2l). Only for a browser on that machine, only for a request a
  page of this server sent, only the folder of an artifact the page shows (by UID, never a path from the
  request), never a category that holds keys; a button shows only when its program is found. `browse_open:
  no` turns them off; `browse_far` / `browse_terminal` (or `CMETA_FAR` / `CMETA_TERMINAL`) name the
  programs. `?native_action=open&uid=...&what=folder|shell|far&dry=1` says what would run.
- **A company's own `/browse`:** `browse_title` in the `cserver` config titles the page, and
  `browse_default_query`, `browse_default_repos`, `browse_default_cats`, `browse_default_view` are what a
  bare `/browse` (a URL without a query) opens with.
- **The engine `cserver` tells a page more precisely where a request comes from.** `misc.client_local`
  now also needs a `Host` header that names the machine (`localhost`, `*.localhost`, a loopback address),
  so a page that reaches the server through DNS rebinding no longer counts as local; `misc.same_origin` is
  false when the browser says the request came from another site's page (`Sec-Fetch-Site`, `Origin`).
- **`CLAUDE.md` follows the one-branch rule of `AGENTS.md` §5.0:** the maintainer and the agents working for the
  maintainer commit on `dev` and only with the maintainer's go-ahead; dated `YYYYMMDD-…` branches are for other
  contributors. It still told agents to branch first. It also lists every skill in `.claude/skills/` and points to
  `docs/releasing.md`.


## 0.32.5
- **`utils.net.download`:** a download with a progress bar failed when the server sent no
  `Content-Length` (GitHub's tag archives, for example): tqdm's bar has no truth value without a total.
  A `file://` URL downloads too: the size is read from the response's `headers`, which every urllib
  response carries (a local file's response has no `getheader()`); a size that is not a number is unknown.
- **`utils.common.copy_text_to_clipboard`:** a clipboard that cannot be opened (a locked desktop, no
  display) gives an error, or a warning with `do_not_fail`, instead of a traceback; `cx utils uid` and
  the other copy commands no longer crash there.
- **`utils.common.restricted_bool_eval`:** the error of an expression that cannot be evaluated quotes
  the expression (it said `<class 'str'>`).
- **`cx <category> update` keeps a hand-written `_cmeta.yaml` as it is.** Only the top-level keys whose
  values changed are rewritten, new keys are appended and removed keys deleted; comments, blank lines,
  quoting, the order of the keys, the indentation of lists and the line endings everywhere else stay
  byte-identical. The new text is written next to the file, read back with the engine's own YAML loader
  and compared with the intended meta before it replaces the file (atomically); a text that cannot be
  edited that way (anchors or aliases, duplicate keys, a flow mapping at the top level) is dumped in full
  in a style that keeps the order of the keys and never folds a long string. `cx <category> index` no
  longer rewrites the meta of an artifact made by hand (no timestamp, no generator) and only appends
  what the file lacks; `move`/`copy` with a new UID and `cx utils convert_old_entries` edit in place too.
  New files (`cx <category> add`) are written as before. `-v` on `update` says whether the file was
  edited in place or rewritten. API: `utils.files.safe_write_file(..., preserve=True)`, `edit_yaml_text`,
  `yaml_dump_keep`.
- **A new `_cmeta.yaml` is written in the same keep style** (`cx <category> add --yaml`, a `migrate` stub, any
  command that creates one): the keys in a fixed order - identity (`artifact`, `alias`, `category`, `name`),
  what it is (`tags`, `desc`, `note`), attribution (`authors`, `copyright`, `license`), bookkeeping
  (`creation_timestamp`, `last_update_timestamp`, `generator`, `last_generator`, `migrated_*`), what the
  engine needs (`min_cmeta_version*`, `last_api_version`, `uses_*`), then every other key as given
  (`utils.files.YAML_META_KEY_ORDER`, `order_meta_keys`) - long strings on one line, multi-line strings as
  `|` blocks, list items indented under their key, unicode as it is. Before, a new file was the sorted,
  80-column `yaml.safe_dump`. An existing file keeps its own order; JSON metas stay sorted. API:
  `write_file(..., keep=True)`, `safe_write_file(..., keep=True)` (and `preserve=True` on a file that
  does not exist yet).
- **`/browse`: search, browse and graph the artifacts of every plugged repository** (category
  `cserver.browse`, a second page of the engine's `cserver`). One query in three views:
  - **Search**: a list, best matches first;
  - **Browse**: a sortable table with facets;
  - **Graph**: the results joined by their connections.

  The rest of the page:
  - **Narrowing:** pickers for repositories and categories, created-after / created-before
    dates, and the query syntax (`repo:`, `cat:`, `tag:`, `-tag:`, `after:`, `before:`,
    `has:`, `<key>:<value>`, cRefs, patterns).
  - **The detail of an artifact:** its cRef, meta, `_desc`, the `cx` commands that reach it,
    and its connections both ways: what it connects to, what it uses, what connects to it.
  - **The graph:** artifacts hang off their category nodes; connections are dashed lines on hover, on the
    selected node or all at once; `uses` are arrows; focus on an artifact with a depth (from
    the detail, or double-click); categories / cMeta / isolated / + connected switches; at
    most N nodes, sampled fairly across categories, the best connected first; names that
    never cover each other; readable when zoomed out; notices that say what was left out;
    a line of timings for every stage.
  - **A connection index:** every `_desc` is read in a background thread as the page opens
    (1.5-3 s on 11,000 artifacts and 21,000 connections), then only the files that changed.
  - **The files of an artifact** in the detail (text inline, images and PDFs), for a browser
    on the server's machine; `browse_files` in the cserver config changes that. Key-like
    files, dot-files and paths outside the artifact are never shown.
  - **Shareable state:** the state is in the URL, and a spinner shows during every wait.
  - **Speed:** it reads the index, so on ten thousand artifacts the first load takes about
    0.1-3 s and each search a few milliseconds; a graph takes about 0.1 s on the server.
  - **On a shared server:** key-bundle categories are hidden by default
    (`browse_hide_categories`), and so are the repositories in `hide_repos`; paths and files
    are shown only to a browser on the server's machine.
  - **In a terminal:** `cx cserver.browse query "..."`.
  - **Tests:** 18.
- **The engine `cserver` tells a page whether the browser runs on its machine:** `misc` now
  carries `client_local`, true for a request from a loopback address with no proxy header (the
  same rule as the password's local exemption). A page can offer more to its own user than to the
  network; `cserver.browse` shows paths and files only then.
- **`cx <category> migrate <old> [<repo>:]<new>` renames an artifact without breaking its old
  alias.** The artifact moves as with `mv`, under the same UID. A stub with a new UID stays under the
  old alias, holding `migrated_to` (the new `alias,UID`) and `migrated_when` (ISO 8601, UTC).
  - **Commands that use an artifact** follow a lookup of the old alias alone (no UID, no wildcard)
    to the artifact behind the stub, with a notice once per process. That covers `find`, `info`,
    `read`, `cx task run <old>` and everything that resolves through them.
  - **Commands that change artifacts** (`update`, `tags`, `mv`, `rm`) act on the stub itself;
    `cx <category> rm <old>` removes it.
  - **Other details:** `list` marks stubs; `--follow_migrated=no` returns a stub itself; a chain of
    migrations resolves to the last name; a category alias is not migrated.
  - **Tests:** 13 integration tests, and a task run by its old alias checked from the CLI.
- **`cx repo pull` with no name asks before it updates every repository.** It lists the git
  repositories and asks `Continue [Y/n]?`; Enter means yes. It does not ask:
  - with `--quiet` (`-q`);
  - when no terminal is attached (a script, a pipe, CI);
  - when a repository is named.

  `cx repo get` with no name does the same.
- **A repository fetched by its short name updates by it too.** `cx repo get cmeta-aops` clones into
  the alias `ctuninglabs@cmeta-aops`, so `cx repo pull cmeta-aops` and a second
  `cx repo get cmeta-aops` failed with "directory ... already exists". Both now find that clone and
  pull it. `cx repo init <name>` still creates a new local repository under exactly that name.
- **`cx <category> index <repo>:<name>` keeps the UID of the artifact's meta.** Indexing a folder
  made or copied by hand (it already has `_cmeta.yaml` with `artifact: <UID>`) put a new random UID
  in the index, so `alias,UID` and UID references to it did not resolve until `cx --reindex`. It
  now takes the UID from the meta (also from an `alias,UID` value).
- **The release procedure is written down**, for maintainers and AI agents alike:
  [`docs/releasing.md`](docs/releasing.md). It covers:
  - every file that carries the version;
  - the build check, the PR, the tag and the GitHub release;
  - the PyPI upload;
  - the `cmeta_last_version` setting behind `cx --version`.

  `AGENTS.md` §5.2 and a new skill, `release-cmeta`, point to it.
- **One working branch.** `AGENTS.md` §5.0 and `CONTRIBUTING.md`:
  - the maintainer, and the AI agents working for the maintainer, commit on `dev`, which reaches
    `main` through one pull request;
  - contributors branch from `dev` (`YYYYMMDD-<topic>`) and open their pull requests into `dev`.
- **The docs build writes LF line endings.** On Windows, every build had rewritten the tracked `.rst`
  files under `docs/en/` with CRLF, so git showed them as changed when their text was not.
- `uv.lock` includes `httpx`, which the `dev` extra needs since 0.32.4.


## 0.32.4
- **The `cserver` home page lists every page of the server.** `cx app run cserver` now opens on
  `/projects`. It shows every `cserver.*` page of every plugged repository as a card, grouped by
  repository:
  - a search box: `/` focuses it, and Enter opens the first match;
  - pins and copy-URL buttons, kept in the browser;
  - a dark theme;
  - the same list as JSON (`?native_action=projects`).

  Under the cards: the version of the server, and links to cMeta and cMeta AOps on GitHub and to
  cTuning.ai/project/cmeta.
  - **Found, not registered.** The list is read from the index (`category find cserver.*`). A page
    appears as soon as its repository is plugged in and vanishes when it is unplugged. A card is the
    category's `name` and `desc`. A `cserver.*` category without `web_` goes into a footnote, not a
    card.
  - **In a terminal:** `cx cserver.projects pages [--repo=<text>] [--all] [--as_json]`.
  - **What `/` shows** is set by `default_page` in the `cserver` config. The key appeared in one
    docs example but was never read; now it is. The default is `/projects`. It can be any other
    page, or `none` for a plain welcome page with the version and the same links.
  - **`/` never turns into an error.** When its page cannot be shown, `/` falls back to the welcome
    page. `/?out=json` answers as before.
  - **On a shared server,** `hide_repos` (aliases or patterns, read on every request) leaves
    repositories off the list. Their pages stay at their own URLs, behind the same password and
    `api_keys` as before. With `api_keys` set, `/` without a key shows the welcome page, not the
    list.
  - **Tests:** 12 new:
    - the page on a fresh home, the repository filter and hidden repositories;
    - `/` with its default page, the welcome fallback, and `api_keys`.

    The `dev` extra gains `httpx`, which FastAPI's TestClient needs.
- **`CMETA_HOME` is optional, and the docs now say so.**
  - **The default.** With nothing set, cMeta has always kept its repositories, index and caches in
    `~/CMETA` (`%USERPROFILE%\CMETA` on Windows), or in `<env>/CMETA` while a virtual or conda
    environment is active.
  - **The docs.** The README quick start and the installation guide no longer ask you to set it.
    They state the default, how to choose another folder, and the virtual-environment caveat.
  - **The installers.** `install.sh` and `install.ps1` no longer write
    `CMETA_HOME=~/CMETA` into the shell profile (or the Windows user environment). They set a home
    only when asked: `--home <path>` / `-CmetaHome <path>`, or `--home2` / `-CmetaHome2`.
    `--no-home` / `-NoHome` is still accepted and is now the default.
- **Docs.**
  - The home page is described in `using-cmeta.md` §8.2.2, `common-commands.md`, `configuration.md`,
    the README and the `add-cserver-plugin` skill.
  - `docs/en/api` lists the functions added in 0.32.2.
  - The `use-cmeta-cli` skill documents `--use.<storage key>` for the sub-tasks of a task.


## 0.32.3
- **`cx repo get|clone|checkout|pull --depth=N`: shallow git repositories.**
  - **Clone:** `git clone --depth N`. With `--checkout`, a branch or a tag is cloned directly
    (`--branch`, only that ref). A commit (full SHA) is fetched right after the clone, since
    `git clone` cannot start at a SHA.
  - **Checkout:** a checkout in a shallow clone fetches a branch, a tag or a commit it does not have
    yet, at the same depth (1 by default). A fetched branch becomes a tracking branch and is added
    to the remote's fetch list, so later pulls update it too.
  - **Pull:** `--depth` is not passed on to `git pull`. A plain pull keeps a shallow clone shallow,
    while `git pull --depth` cuts the history under local commits, and git then refuses to merge
    ("refusing to merge unrelated histories").
  - **Full clones are unchanged.**

  The use case is a large repository, or one whose old history should not land on disk (a secret
  that was committed and then removed). The docs gain a recipe for a cMeta repository inside
  another project: `--subdir=_cmr` the first time, then a committed `_cmr.yaml` and a plain
  `cx repo get` for everyone.

  Tested by 19 new integration tests on Windows and Linux: branch, tag and SHA checkouts; a
  checkout of a ref missing from a shallow clone; a pull with local commits; `--subdir`; input
  errors.
- **Tests: `test_smart_match_is_a_substring_match` no longer depends on the machine.** Its artifacts
  take their authors from `CMETA_AUTHORS`, which was set on the author's machine but not in a
  clean Linux container, so the test failed there. The fixture now sets the variable itself.


## 0.32.2
- **`cx --version` says how cMeta was installed and prints the command that updates it.** The
  newer-release warning used to say `pip install -U cmeta` whatever the install: wrong for the
  recommended `uv tool` route (its environment has no pip), and a no-op for an install from git,
  whose version number does not change between commits. cMeta now reads the dist-info next to the
  package that is actually running (`INSTALLER`, PEP 610 `direct_url.json`) and uv's
  `uv-receipt.toml`, and prints for example `Installed as: uv tool, from git (dev)` with
  `Update with: uv tool install --force "cmeta[server] @ git+https://github.com/cTuningLabs/cmeta@dev"`
  (extras taken from the receipt) - or `uv tool upgrade cmeta`, `uv pip install -U --python <exe>
  cmeta`, `<python> -m pip install -U cmeta`, a `--force-reinstall` from git, or `git pull` for an
  editable install or a checkout. `utils.sys.describe_cmeta_install()` (pure, 11 tests) and
  `cmeta_install_info()`; the result of `cx --version -j` carries it as `install`.
  `docs/installation.md` gains "Updating cMeta" (every route, pinning a version, moving between git
  and PyPI, updating content repositories with `cx repo pull`, zip-fetched repositories) and two
  troubleshooting entries (an older `cx` first on `PATH`; an update from git that seems to do
  nothing), and the README an "Updating" section.
- **A repository sets the authors, copyright and generator of its new artifacts; a running task or agent
  records how it made them.** `CMETA_AUTHORS` and `CMETA_COPYRIGHT` were the only source, and they are
  global: one machine working on repositories of different owners stamped the same copyright on all of
  them. A repository's `_cmr.yaml` can now carry `artifact_defaults` (`authors`, `copyright`,
  `generator`). The repository's copyright comes before `CMETA_COPYRIGHT`; `CMETA_AUTHORS`, the person at
  work, comes before the repository's authors. The new `CMETA_GENERATOR` (a JSON object such as
  `{"method": "task", "task": "<alias>,<UID>", "model": "...", "effort": "..."}`) is written as
  `generator` when an artifact is created and as `last_generator`, with the date, when it is updated,
  so provenance is kept without every script having to write it. Keys given in the meta are never
  overwritten, and repositories without `artifact_defaults` behave as before. Documented in
  `docs/using-cmeta.md` §7.6; tests in `tests/core_tests/test_artifact_defaults.py`.
- **Install instructions are two steps - download the file, then run it - instead of piped one-liners.**
  The headers of `install.ps1` and `install.sh`, `README.md`, and `docs/installation.md` showed the website
  installer and astral's uv installer as `curl ... | sh` and `irm ... | iex`. A downloaded file can be read
  before it runs, and Microsoft Defender's machine-learning model classifies the piped `irm ... | iex` form
  as `Trojan:Win32/Commando` and blocks it. `install.ps1` now installs uv the same way: astral's installer is
  saved to a temporary file and run with `-File` in its own PowerShell, instead of being passed to
  `Invoke-Expression`, which also keeps the `exit 1` that script uses on errors from ending ours. The engine's
  headers download the website installer under another name, so it does not overwrite the local one, and the
  README and docs add the line that puts uv on `PATH` in the current shell, so the next step no longer fails
  on a fresh machine.
- **Installers (`install.ps1`, `install.sh`): the dependency step no longer stops the install.** On Windows
  `-WithDeps` ran `winget install --id Git.Git` without `--source winget`, so on a machine where winget's
  Microsoft Store source fails - `0x8a15005e: The server certificate did not match any of the expected
  values`, certificate pinning broken by an HTTPS-inspecting antivirus or proxy - winget refused to install
  the package it had just found in the winget source, and the script exited before installing cMeta at all.
  It now names `--source winget`, skips winget when git is already there, treats winget's "already
  installed" exit codes as success, brings the PATH the Git installer wrote into the running session (the
  `-Aops` step used to find no git seconds after installing it), and turns a failure into a warning with the
  command to run once git is there. A `-CmetaHome` value written for the other shell (`%USERPROFILE%` pasted
  into PowerShell, `$HOME` or `~` into cmd) is expanded instead of becoming a directory of that name, and
  the epilogue says when Windows long paths are off. On Linux and macOS `--with-deps` installs only what is
  missing - asking for `curl` next to the `curl-minimal` of RHEL-family images (Rocky, Alma 9) failed the
  whole `dnf` transaction, and root was needed even with nothing to install; on a Mac without Homebrew it now
  starts the Command Line Tools installer instead of stopping with an error, and `/usr/bin/git` is no
  longer mistaken for a working git before those Tools are installed. uv is fetched with wget where there is
  no curl, and `doas` is accepted where there is no sudo. The same changes went into the website installer.
- **cserver: an optional shared password in front of every page.** `cx config set cserver
  --meta.password="..."` (or `--meta.password_sha256=...`) makes the server ask for one shared password
  before any page, file or AJAX call, and remember the answer in the session cookie - so a server that
  listens on a routable address is not readable by whoever finds the port. Requests from the machine itself
  are exempt by default (`password_allow_local`), a valid `api_keys` value is let through, an AJAX call gets
  a JSON `401` instead of the HTML prompt, and repeated wrong answers from one address are delayed
  (`password_max_attempts`, `password_lockout_min`). The prompt is self-contained and readable on a phone or
  a tablet, in light and dark. The config is read at startup, so the server is restarted after setting the
  key. Documented in `docs/using-cmeta.md` §8.2.1, with its limits stated: one
  shared secret, no accounts, and clear text unless the connection itself is encrypted.
- **`cx utils api_key`.** Prints random keys from `secrets.token_urlsafe` with the ready
  `cx config set ... --meta.api_keys,=` line, a count for one key per device (`cx utils api_key 3`),
  `--nbytes=` for the length, `--bare` for scripts and `--clipboard`. It also says out loud that a key travels
  in the URL and so reaches the access log and the shell history.
- **cserver: a forwarded header is no longer taken as proof of where a request came from.** A forged
  `X-Forwarded-For: 127.0.0.1` used to win the loopback exemption and open a protected server completely, and
  rotating the header gave a fresh lockout counter each time. The exemption is now granted only to a request
  that carries no proxy header at all, and every request that does carry one shares a single lockout counter
  unless the new `password_trust_proxy` says the header comes from a proxy you control. This matters because
  uvicorn itself rewrites the client address from that header when the peer is in `--forwarded-allow-ips`,
  loopback by default, so neither the header nor `request.client` could be trusted on its own.
- **cserver: `?out=json` under the password gate answers with a JSON `401`** instead of the HTML prompt, like
  the other machine-facing forms.
- **`cx utils hash_password`.** Turns a password into the SHA-256 digest a config expects, so the plain text
  never reaches disk. With no argument it asks for the password without echoing it, asks again to catch a
  typo, and prints both the digest and the ready `cx config set ...` line; `--bare` prints the digest alone,
  `--clipboard` copies it, `--config=` / `--key=` name a different target. Passing the password as an
  argument works too and says that it stays in the shell history.
- **cserver: the session cookie is no longer signed with a published key.** The secret now comes from
  `CSERVER_SESSION_SECRET` (exported by `--param.session_secret=...` or a `param:` block in the cserver
  config) and is otherwise random per start, so a session cookie can no longer be forged from the source
  code. The session lifetime became configurable through `CSERVER_SESSION_MAX_AGE` and now defaults to a
  week rather than an hour.
- **README rewritten for first-time readers.** A plain opening (what cMeta is, the two interfaces, why we
  develop it, the "second brain that runs" analogy), a two-minute try-out with the first commands, a
  where-to-go-next table (course, installer, cmeta-aops, docs, agents). The lineage paragraph moved out of
  the top: one sentence names Collective Knowledge (CK, now at MLCommons) and `docs/history.md` keeps the
  full story and the publications. The rest of the README is unchanged.
- **cserver: a busy indicator on every page.** The host template shows a thin animated bar along the top and
  a spinner in the top-right corner while any request of the page to the server (`fetch` or
  `XMLHttpRequest`) has been in flight for more than 250 ms - visible feedback when a page computes its data
  live from a large or slow repository (for example one bind-mounted into a container). Pages doing long
  work of their own can drive it with `cmetaBusy.start()` / `cmetaBusy.stop()`.

## 0.32.1
- **Documentation: the mechanism behind the aims is now stated explicitly.**
  `docs/motivation.md` gained "How: complexity becomes abstractions you can
  operate" — each toolchain, dataset, model, workflow, concept or measured number
  becomes one artifact that is *simple*, *reusable*, *live* (executable rather
  than described) and *interconnected* by `alias,UID`, so it can be operated,
  understood and built upon instead of re-derived. Because each abstraction stays
  inspectable down to its inputs, versions and provenance, a claim can be taken
  back to **first principles**. Added a matching "Complexity becomes artifacts"
  design principle, a new **"FAIR by construction"** section mapping findable /
  accessible / interoperable / reusable onto the identity, file-based access,
  uniform interface and self-description already in the design, and the same
  framing in `README.md` and `llms.txt`.
- **Documentation: the purpose of the project is now stated in one place and
  repeated consistently.** `docs/motivation.md` gained an "The aim" section naming
  the six aims cMeta serves — collaborative, reproducible, reusable, scalable,
  portable and sustainable — together with the constraint that makes them
  affordable (plain files and directories, one CLI, one Python API, minimal
  dependencies), and a "Why this matters more with AI" section explaining that an
  agent does not have to reassemble context because the context is already
  recorded and machine-readable. The README now opens with the problem this
  addresses and carries a matching summary table; `llms.txt` and the PyPI summary
  in `pyproject.toml` were updated to the same wording. Reproducibility is
  consistently described as *gradually improving*, never as a guarantee.
- **`LICENSE` is now the verbatim Apache-2.0 text.** A copyright and attribution
  preamble had been added above it and the APPENDIX was missing, which together
  left the file only 93% similar to the canonical licence, so GitHub reported the
  project as having no detectable licence. Both statements from the preamble were
  already present in [`NOTICE`](NOTICE), where they belong under Apache-2.0 §4, so
  nothing was lost. No change to the licensing of the project itself.
- **Packaging metadata for PyPI.** Added `keywords`, audience and topic
  classifiers, and `Repository` / `Documentation` / `Course` / `Issues` /
  `Changelog` project URLs.
- **`cserver`: a POST whose body is not a JSON object no longer crashes the app.**
  The `home` and `task_handler` routes returned the `{'return': 99, 'error': …}`
  dictionary of `utils.net.unify_request` as-is on an `HTMLResponse` route, so
  Starlette failed with `AttributeError: 'dict' object has no attribute 'encode'`
  and the client got a 500 with a full traceback in the server log. It happened
  every time a page was reloaded or left while a `native_action` AJAX call was
  still in flight (the browser aborts the request and the server reads a
  truncated body), and for empty or form-encoded bodies. Both routes now answer
  with the error as JSON and **HTTP 400**. `unify_request` reads the body once
  and reports precisely: an **empty POST body now means "no extra parameters"**
  (it was an error), a body that is not JSON or not a JSON object is a `return: 99`
  with a clear message (a JSON list used to crash later in the merge), and a
  client that disconnects mid-body is reported instead of raising. Valid
  requests are unchanged - same merge of query string and body, body wins.
  Unit tests: `tests/core_tests/test_utils_net_unify_request.py`.
- New **`--search_text`** and **`--search_files`** on `cx utils find_by_cid` and
  `cx utils smart_find_by_cid` — keep only artifacts that carry the given text
  inside their own files, so a content search no longer has to be a second pass
  by the caller:
  - `--search_text` takes **space-separated** words, **OR**-ed, each matched as
    a case-insensitive substring of the file content. Without it **no file is
    opened at all** and the whole stage is skipped, so `--search_files` alone
    changes nothing.
  - `--search_files` takes comma-separated glob patterns naming which files to
    read, defaulting to **`*info*.md`**. A pattern containing **`**` recurses**
    into the artifact's sub-directories (`**/*info*.md` reaches every matching
    file at any depth, top level included, since `**` also matches zero
    directories). Patterns are always relative to the artifact - a leading
    separator is stripped so a glob cannot escape it.
  - Directories are skipped, duplicates across patterns are collapsed, and a
    file that cannot be read or decoded is skipped rather than failing the
    search. Pruning everything away returns 16 ("not found").
  - **A content search answers with the files, not the directories.** When
    `--search_text` is given, the full path of every matching file is collected
    into **`files`** in the returned dictionary, and those paths are printed
    instead of the artifact directories - having searched inside files, the
    files are the answer, so a caller can open them directly. Every match is
    listed, including several files inside one artifact; a file matching the
    glob but not carrying the text is not listed. `artifacts` still holds the
    artifacts, and without `--search_text` there is no `files` key and the
    output is unchanged.
- New **`--after_date`** and **`--before_date`** on the same two commands —
  keep only artifacts dated within the range, judged from the artifact itself:
  - **Where the date comes from, in order:** a date at the **start of the
    artifact name** (naming a folder `20260503.something` is a deliberate
    statement, so it wins), then **`last_update_timestamp`** in the meta, then
    **`creation_timestamp`**. An artifact with no date at all cannot be shown
    to be in range, so it is filtered out.
  - Names are read as `YYYY`, `YYYYMM`, `YYYYMMDD`, `YYYYMMDD-HHMM` or
    `YYYY-MM-DD`, each followed by `.`, `-`, `_`, a space or the end of the
    name — matching how these artifacts are actually named
    (`20251206.far manager…`, `202512.someone…`, `20250814 - cTuning Labs`).
    Values are validated, so `20261301.something` is not read as a date.
  - The bounds accept the same forms plus a full ISO timestamp **with a
    timezone** (`2026-05-03T14:30:00+02:00`, trailing `Z` allowed), with `.`
    `-` `_` `/` `T` `:` ignored between the digits. Everything is normalized to
    naive UTC so name dates and tz-aware meta stamps compare correctly. A
    shorter form means the start of that period, and both bounds are
    **inclusive**. A bound that cannot be read is an **error** (return 1), not
    an empty result — a typo should not look like "nothing found".
  - Applied **before** any file is opened, so narrowing by date makes a content
    search cheaper rather than more expensive.
  - Implemented as `_parse_date_value()`, `_date_from_name()`, `_artifact_date()`
    and `_as_naive_utc()` in the `utils` category's own `api/common.py`, with
    33 new tests.
- New **`--search_file_names`** on the same two commands — keep only artifacts
  holding a file whose **name** contains every one of the given strings:
  - Space-separated, **AND**-ed (all parts must appear), each a
    case-insensitive substring of the **file name alone** — never of the
    directories above it, and directory names are never matched.
  - **Always recursive**: naming parts of a file name is a name-based selector
    in its own right, so it walks the whole artifact and **replaces**
    `--search_files` when both are given, rather than intersecting with it.
  - Composes with `--search_text`, which then narrows whatever the name filter
    selected. Like a text search, it fills **`files`** and prints the matching
    files instead of the artifact directories.
  - Implemented as `_files_matching_name_parts()` in the `utils` category's own
    `api/common.py`; the text filter became `_files_containing_any_text()`,
    which now takes a candidate list so either selector can feed it.
  - Twelve new integration tests covering AND semantics, recursion, case,
    directory names and parent paths not matching, composition with
    `--search_text`, and precedence over `--search_files`.
  - Twenty new integration tests covering the default pattern, non-recursive
    vs recursive globs, OR semantics, case-insensitivity, multiple globs,
    composition with the other filters, that a pattern cannot escape the
    artifact directory, and the contents of `files`.
- New **`--smart_match`** on `cx utils find_by_cid` and
  `cx utils smart_find_by_cid` — prune found artifacts down to those holding
  any of the given values **under any meta key**, without having to name the
  key. `--match.<key>=` answers *"which artifacts have this key set to that?"*;
  `--smart_match` answers *"which artifacts mention this at all?"*, which is
  what an interactive search box needs when the key is not known in advance:
  - Comma-separated (a list works too), **OR**-ed — one hit is enough, so
    adding values widens the result. Each value is matched as a
    **case-insensitive substring** of a meta value, so `cuda` finds
    `cuda-12.4`. Note the consequence: `red` also matches `shared`.
  - Every value is visited at any depth, walking into nested dicts and lists.
    **Keys are never matched** — only the values they hold — so `--smart_match=tags`
    does not match every artifact just because they all have a `tags` key.
  - Runs after `find`, over meta already in memory, so it costs no extra
    lookup. Pruning everything away returns 16 ("not found"), the same empty
    result the other filters give. An empty or whitespace-only value keeps
    everything.
  - Implemented as `_matches_any_value()` / `_iter_values()` in the `utils`
    category's own `api/common.py`, so it lives in the live-loaded internal
    repo and needs no reinstall.
  - Twelve new integration tests in
    `tests/internal_repo_tests/test_integration_categories.py`, including the
    nested-structure walk, the key-vs-value distinction, OR semantics, and the
    documented `red`-inside-`shared` substring case.
- **`cx utils find_by_cid` and `cx utils smart_find_by_cid` now take the same
  filters as `cx <category> find`** — `--tags`, `--all_tags`, `--match.<key>=`,
  `--match_empty_version` and `--match_empty_values`. `repos.find()` already
  implemented all of them; the two CID commands simply did not pass them on, so
  a caller had to fetch every match and prune the list itself:
  - `find_by_cid` accepted `tags` but forwarded nothing else. It now forwards
    `match`, `match_empty_version`, `match_empty_values` and `all_tags` too.
  - `smart_find_by_cid` accepted **no** filters at all and called
    `find_by_cid_` bare, so `--tags` failed with *"unexpected keyword argument
    'tags'"*. It now accepts and forwards the whole set.
  - Filtering happens inside the single `repos.find()` index pass, so a filtered
    lookup stays one call — no second query and no client-side pruning. Tags
    keep their usual semantics: comma-separated, whitespace-tolerant,
    case-insensitive, combined with **AND**, and `-tag` excludes. Nothing
    matching returns 16 ("not found"), an empty result rather than a failure.
  - Thirteen new integration tests in
    `tests/internal_repo_tests/test_integration_categories.py` cover single and
    multiple tags, exclusion, list-valued tags, an unknown tag, `all_tags`
    exact-set semantics, `match` on a meta key, and that `smart_find_by_cid`
    really forwards both `tags` and `match`.
- New **`cx utils detect_category`** and **`cx utils detect_repo`** commands —
  report the category and the repository of the current (or a given) directory
  using the same detection that backs `cx . <command>`
  (`utils.common.detect_cid_in_the_current_directory`), so external tools no
  longer have to re-derive the repo/category layout themselves or scrape the
  output of `cx .`:
  - `detect_category` prints the category as `alias,UID` inside an artifact
    directory, and as just the alias when standing in the category directory
    itself (where no single artifact pins the UID).
  - `detect_repo` prints the repository as `alias,UID`. It resolves in more
    places than the category does — including a repository root, which belongs
    to no category.
  - Both print nothing when there is nothing to report. **Detecting nothing is
    not an error**: they return 0 with `category` / `repo` set to `None`, so a
    caller can fall back to a wider search. Pass `--fail_if_not_found` to turn
    it into an error instead.
  - Both take an optional directory as `arg1` instead of using the current one.
    `detect_category` returns `category`, `category_alias`, `category_uid`,
    `artifact_name`, `artifact_repo_name`; `detect_repo` returns `repo`,
    `repo_alias`, `repo_uid` and `artifact_path` (the path relative to the
    repository root). Both return the inspected `path`.
  - Shared detection and directory normalization live in one private helper,
    so the two commands cannot drift apart.
  - Thirteen new integration tests in
    `tests/internal_repo_tests/test_integration_categories.py` cover detection
    inside an artifact, in a category directory, via an explicit path, outside
    any repository (not an error), `--fail_if_not_found`, a missing directory,
    and that the two commands agree on the repository.
- Fixed `KeyError: 'repo_uid'` when searching a **wildcard category with a
  repository filter** (e.g. `cx utils find_by_cid *::<repo>:<artifact>`): such a
  search also visits the built-in `repo` category, whose index entries carry no
  `repo_uid` because repositories are not themselves inside a repository.
  `Repos.find_in_index` now prunes those entries instead of crashing — a repo
  artifact can never match a repo filter.
- New integration tests for repo-filtered searches
  (`tests/internal_repo_tests/test_integration_repo_filter.py`): the `repo`
  category under a repo filter, a wildcard-category search end to end, and a
  guard that the filter really prunes rather than being ignored.


## 0.32.0
- **First pass at connecting AI agents to cMeta so they can help extend and
  improve the framework itself** — ships portable, reusable guidance that
  agents in this and downstream repos can pick up automatically:
  - New Claude Code skills under `.claude/skills/`:
    `use-cmeta-python`, `use-cmeta-cli`, `add-plugin`, `add-repo`.
  - Documented the `ctx` (context) dictionary as the standard bus for
    threading agent state (session id, trace, budget, ...) through nested
    `access()` calls. Framework keys reserved; user/agent keys namespaced
    (e.g. `ctx['agent']`).
  - Documented how to seed `ctx` from the CLI via `--ctx.<key>[.<child>]=v`
    and via `@input.yaml` / `@input.json` file inclusion.
  - Encouraged the `self.cm.utils.*` idiom in category `api/v1.py` so
    agent-written code stays reusable, debuggable, portable, and composable
    (motivation + stdlib↔helper substitution table).
  - Refreshed `AGENTS.md` (framework brief) and added `CLAUDE.md`.
- New `docs/using-cmeta.md` — end-to-end walkthrough covering mental model,
  first checks, global CLI flags, working with artifacts (Python + CLI),
  alias/UID/`alias,UID` resolution, three-tier repo model (internal / default
  local scratch / user repos), `<CMETA_HOME>` env-var resolution order and
  per-project collections, `_cmr.yaml` reference, `cx repo get`/`init`/`plug`
  workflows, `config`-driven configuration (incl. the `app` and cserver/FastAPI
  patterns), adding categories and artifacts, and the fast-index + `--reindex`.
- README refreshed: quickstart, CLI-flag cheatsheet with correct list syntax
  (`--key,=v1,v2,v3`), built-in categories table, pointers to skills and docs.
- Test suite expanded from 76 → 253 tests: added coverage for
  `utils.common`/`utils.names`/`utils.cli.parse_cmd`, `packages` helpers
  (`poetry_to_pep440`, `build_spec`, `build_pip_requirement`,
  `build_cache_key`, `try_import`, `get`), `config` env-var resolution +
  precedence, and full integration tests (temp `CMETA_HOME`) covering
  first-launch layout, base CRUD lifecycle, `ctx` propagation across nested
  calls, and shipped `utils` / `config` category commands.
- **Prepared the repository for public open-source release:**
  - Added a DCO-based contribution policy — `CONTRIBUTING.md`, the verbatim
    `DCO` (Developer Certificate of Origin 1.1), and a self-contained
    `.github/workflows/dco.yml` that checks every pull-request commit is signed
    off.
  - Added `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1) and `MAINTAINERS.md`.
  - Added `CITATION.cff` (machine-readable citation powering GitHub's "Cite this
    repository"), including a `references` list of the author's prior work the
    framework builds on (Collective Knowledge, MLCommons Collective Mind / CMX).
  - Contributor License Agreement templates (dormant individual ICLA, corporate
    CCLA) are maintained separately in the `cTuningLabs/cla` repository.
- README refreshed for the public release.
- New docs: `docs/ctuning-ai.md` (connecting to the cTuning.ai platform and
  testing the API) and `docs/configuration.md` (working with `config`
  artifacts).
- Documented the current-directory shortcut `cx .` — infers the repo and
  category, and the artifact when run inside one — in `docs/using-cmeta.md`
  and the `use-cmeta-cli` skill.
- **Documentation restructured so `docs/` is the systematic source and the
  README is a summary that links into it:**
  - `docs/README.md` is now the documentation index (guide table, suggested
    reading order, agent pointers) instead of stale Sphinx notes; its build
    instructions were corrected to the real layout (`docs/en/`,
    `docs/build_docs.py`, `docs/requirements.txt`, `_build_docs.bat`).
  - `docs/motivation.md` written up (was a `TBD` stub): the problem, the
    approach, design principles, and what cMeta is not.
  - `docs/history.md` is now the single home for the lineage (cTuning
    framework → CK → CM/CMX → cMeta), the related publications and talks, and
    the citation guidance. The duplicated copies of that prose were removed
    from `README.md` and `docs/en/home.rst`, which now link here.
  - README gained a Documentation section linking every guide; cross-links
    added between the guides; broken `README.md` anchor and a stale
    `uses_categories` cross-reference in `docs/using-cmeta.md` fixed.
  - New `docs/error-handling.md`: the return-dict contract and return codes,
    `if self.cm.catch_error(r): return r` as the recommended check (raises at
    the point of failure under `fail_on_error`) versus the simplified
    `if r['return'] > 0: return r` for prototyping, the **soft-error (code 16)
    skipping mechanism** and how to escalate it with `fail16=True`, how to
    raise errors from plugins and from low-level utils, every way to enable
    `fail_on_error`, and debugger setup for VS Code / Visual Studio / PyCharm.
    The `use-cmeta-python` skill §9 now matches this guidance.
  - `docs/error-handling.md` also documents the uniform contract as a **CI /
    AI-agent integration surface**: the `cx` / `cmeta` exit code is exactly the
    `return` value of the equivalent `access()` call, so shell callers branch
    on the same numbers (notably telling a soft 16 apart from a real failure).
    Includes worked examples for bash, `cmd.exe` batch and PowerShell, the
    `--json` vs `--json_file` distinction for machine-readable output, and the
    `if errorlevel N` ("N or greater") pitfall in batch.
  - New `docs/async-and-concurrency.md`: serial (`CMeta`) vs async
    (`CMetaAsync`) use, the `ProcessPoolExecutor` model with one persistent
    `CMeta` per worker, running calls in parallel with `asyncio.gather`, a
    FastAPI example matching the shipped `cserver` app, and the **concurrency
    safety guards** — cross-process `filelock` locks held across each
    read-modify-write cycle plus atomic temp-file+rename writes protecting
    `index/*.pkl`, `repos.json` and every `_cmeta.yaml`. Also records what is
    *not* concurrency-safe (the cached read path; sharing one `CMeta` across
    threads). `docs/installation.md` gained a serial-vs-async extras table, and
    concurrency is now stated as a design principle in `docs/motivation.md`
    and the README feature list.
  - New `docs/known-issues.md` — a tracker for understood-but-unfixed defects
    and planned improvements, with stable `KI-nnn` ids, reproductions and
    workarounds. Seeded with the `CMetaAsync.access_sync()` coroutine bug
    (KI-001), the `CMeta.error(fail_on_error=False)` override quirk (KI-002),
    and the guides-missing-from-the-published-site issue (KI-003). Linked from
    the README project-status section.
  - Documented `cx utils uid` / `cx utils uuid` (generating a 16-hex cMeta UID
    for hand-made artifacts, `--clipboard-`, reading it from `--jf` output)
    plus a table of the other `utils` helper commands — new
    `docs/using-cmeta.md` §5.6. Previously only the Python-level
    `generate_cmeta_uid()` was mentioned anywhere.
  - **The written guides are now part of the published documentation site.**
    `myst_parser` is enabled in `docs/en/conf.py`, and `docs/build_docs.py`
    gained a `copy_guides()` step that copies `docs/*.md` into
    `docs/en/guides/` on every build, rewrites their repo-relative links
    (links between guides stay relative; links outside become GitHub URLs),
    and emits a dedicated "Guides" toctree in the generated `index.rst`.
    `_build_docs.bat` / `_build_docs.ps1` need no changes — `myst-parser` was
    already in `docs/requirements.txt`. Verified with a full local build:
    11 guide pages in both the latest and the versioned (`v<version>`) output,
    zero Sphinx warnings from the guides, and all cross-document anchors
    resolving. `docs/en/guides/` is generated and gitignored — edit the
    originals in `docs/`.
  - New `docs/common-commands.md` — a practical cheatsheet: discovery, the
    `cx .` current-directory shortcut, `cx . info` and its `--clip-` / `--url`
    / `--name` / `--jf` flags, artifacts, UIDs, repos, configs, index/cache,
    scripting and debugging flags, flag syntax, and handy one-liners.
  - `docs/using-cmeta.md` §5.5 now documents what `cx . info` actually prints
    (path, cRef, artifact/category/repo alias+UID) and its flags.
- **Attribution, provenance and citation made explicit — including for AI
  agents and LLM-based tools:**
  - Added a `NOTICE` file, the vehicle Apache-2.0 §4(d) requires downstream
    redistributors to reproduce. It states the required attribution, spells out
    that the obligation covers code, `_cmeta.*` metadata, `_desc.yaml`
    pipelines and scripts regardless of whether they were copied by a person or
    produced with the help of an AI agent, and adds a clearly-labelled
    *requests* section (cite the project; cite and get in touch if reusing the
    concepts) marked as NOT conditions of the licence.
  - `NOTICE` is now shipped in the distribution via `license-files` in
    `pyproject.toml` (verified: it lands in the built wheel's `dist-info`).
  - New `AGENTS.md` §5.1 "Attribution, provenance and citation" — never strip
    copyright headers, carry them when splitting modules, the standard module
    header for new files, `authors`/`copyright` in new artifacts' `_cmeta.yaml`
    (and what to use in downstream repos), the Apache-2.0 §4 obligation when
    reusing code, and how to cite. `CLAUDE.md` points at it.
  - The `add-plugin` skill now tells agents to record provenance in the
    scaffolded `_cmeta.yaml` (the scaffold itself leaves authorship blank).
  - README gained an "Attribution & reuse" section and `docs/history.md` a
    "Reusing the code or the concepts" section, both inviting citation and
    collaboration.
  - Documented **`cx utils find_by_cid`** — cross-category search by cRef with
    wildcards on both halves (`*::*server*`, `cserver*::*`; a bare name gets an
    implicit `*::`), plus `--tags`, `--skip_non_indexed`, `--web`, `--ask`,
    `--far`. This is the way to find related artifacts across categories, which
    the per-category `find` cannot express. New `docs/using-cmeta.md` §5.7 and
    a section in the cheatsheet.
  - New `docs/using-cmeta.md` §12 "Scaling a category to very many artifacts":
    **`sharding_slices`** (slice the alias into nested sub-directories —
    `[2,2]` gives `ex/am/example`, `[4,2]` on date-prefixed aliases gives
    `2026/08/...`; underscore padding for short names; category default with a
    per-repo override keyed by category UID in `_cmr.yaml`; create/move/delete
    all apply it and prune empty shard dirs) and **`no_index: true`** (skip the
    index, find by filesystem scan, alias becomes the practical key), plus when
    to combine them. Both fields added to the `_cmeta.yaml` reference tables.
  - `docs/async-and-concurrency.md` now records who actually runs `CMetaAsync`:
    the shipped `cserver` app and the cTuning.ai platform (`ctuning.server`),
    both of which create one instance and `await cm.access(...)` throughout.
  - Added an **experimental** `llms.txt` (the proposed llmstxt.org convention):
    a curated project map for LLMs and agents, leading with the attribution and
    citation summary. Explicitly marked as a research/testing feature with
    inconsistent tool support that overrides nothing in `LICENSE`/`NOTICE`;
    referenced from `README.md` and `AGENTS.md` §5.1.
  - Added a **Use cases** section to `README.md` and a fuller "What people use
    it for" section to `docs/motivation.md`, aligned with the `cmeta-aops`
    positioning: a research assistant for open science, collaborative research
    and experimentation, reproducible benchmarking and software/hardware
    co-design, AI-agent operations, FastAPI services, and notes/journals kept
    with the automations they describe. `AGENTS.md` §1 gained a short version so
    agents can judge whether a change fits, and `llms.txt` mirrors it.
    `cmeta-aops` is now named as the reference content repository.
  - All five `.claude/skills/` now teach the same contract: the `add-plugin`
    and `use-cmeta-python` code templates use `catch_error` (they previously
    scaffolded the simplified check), `use-cmeta-cli` documents the exit-code
    mapping / soft-16 / `--json_file` conventions, and `add-repo` and
    `add-cserver-plugin` point at the guide.

## 0.30.0
- Improved handling of sharded artifacts

## 0.29.0
- Fixed various bugs and added more basic functionality for agents, tasks and contexts
- Fixed repo indexing when getting new repos

## 0.28.0
- Fixed bug and added safe dump of agents/tasks context

## 0.27.0
- Fixed bug in handling repos with mixed upper and lower case characters

## 0.26.0
- Started new clean version based on 0.25.14
- Added `last_update_timestamp`

## 0.25.0
- Changed API version handling logic (now using the last one by default)
- Many minor updates and improvements for cMeta tasks

## 0.24.0
- Simplified error and logging handling logic
- Updated `state` -> `ctx` (context)

## 0.23.0
- Many improvements and minor bug fixes

## 0.22.0
- Added state extensions for reproducibility
- Fixed and extended `load_files` in artifact read/find logic
- Improved sub-package installation
- Added `uses_categories` to cmeta
- Added advanced `match_version` to packages for tools

## 0.21.0
- Many various bug fixes and important extensions

## 0.20.0
- Many regular improvements and some serious bug fixes

## 0.19.0
- Many improvements and bug fixes

## 0.18.0
- Various improvements including `cx repo plug`/`unplug` USB repos

## 0.17.0
- Many updates
- Added `cx {category} read --load_files,=`

## 0.16.0
- Extended `cx note create`, `cx work create`, `cx experiment create`
- Extended `cx config`

## 0.15.0
- Added cms - common meta server
- Added `app run`

## 0.14.0
- Fixed bug in mixed case artifact handling

## 0.13.0
- Added `state['deps']` for python packages

## 0.12.0
- Added new categories to support CK

## 0.11.0
- Updated documentation for all functions

## 0.10.0
- Fixed more bugs; added on-the-fly package management; added common functions

## 0.9.0
- Fixed bugs in sharding schema

## 0.8.0
- Simplified sharding schema
- Changed default API handling

## 0.7.0
- Added `no_index` artifacts

## 0.6.0
- Added sharding for artifacts

## 0.4.0
- Fixed another major bug in the category module loader

## 0.3.0
- Fixed a major bug in the category module loader

## 0.2.0
- Added async support for FastAPI

## 0.1.0
- Removed explicit UID ordering from the index. Dictionary key insertion order
  (Python 3.10+) now defines the ordering
