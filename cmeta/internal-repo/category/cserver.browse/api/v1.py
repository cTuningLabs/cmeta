"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

cserver.browse - search, browse and graph the artifacts of every plugged repository.

    cx app run cserver      ->  http://127.0.0.1:8004/browse

Three views of one query:
    Search   the results as a list, best matches first
    Browse   a sortable table with facets: repositories, categories, tags, years, generators
    Graph    the results as nodes, joined by the connections in their _desc

The meta of every artifact comes from the index (its _cmeta with its repository and category), so a search over
ten thousand artifacts takes milliseconds. The _desc files are read by a background thread into the connection
index (what each artifact connects to, runs and reads) together with their text, so that words find the
descriptions too. What each _desc declared is kept in the cache artifact cache::cserver--browse (local
repository), by file, mtime and size: a new server process, a restart or the terminal command then re-reads only
the _desc files that changed. The artifact is created on first use; removing it (cx cache rm cserver--browse)
only costs one full read.

Query syntax (one box; everything must hold):
    word  "a phrase"       in the alias, UID, tags, the values of the meta (never its key names; not the values of
                           the keys browse_search_skip_keys leaves out - copyright, control, authors, contributors,
                           generator, last_generator and artifact_defaults by default: the authorship every artifact
                           carries) or the values of the _desc (the same keys left out) - not in its link lists:
                           connections, uses, ai_uses (case-insensitive)
    -word                  in none of them
    repo:<name>            repository alias or UID; the part after "@" is enough (several repo: = any of them)
    cat:<name>             category alias or UID (also category:); several cat: = any of them
    tag:<tag>              has this tag (each tag: must hold); -tag:<tag> has not
    uid:<prefix>           the UID starts with it
    after:YYYY-MM-DD       created on or after (a year or a year-month works too); before: created before
    has:<key>              the meta has the key (dotted: generator.method); -has:<key> has not
    <key>:<value>          a meta value contains it (dotted keys; any item of a list)
    _desc:<text>           the _desc contains it (keys and values, the link lists too); -_desc:<text> does not
    _desc.<key>:<value>    a value at that key of the _desc contains it (dotted keys; any item of a list)
    has:_desc              the artifact has a _desc; has:_desc.<key> its _desc has the key
    <cat>::<artifact>      a cRef: that category, and the artifact's alias or UID (<alias>,<UID> after :: too)
    <alias>,<UID>          a cName: that artifact (the alias and the UID must both hold)
    {{{<cRef>}}}[/<path>]  the cRef inside the braces (a path after them is left aside)
    Values with * or ? are fnmatch patterns: repo:ctuninglabs@*, tag:sla*.
    A query that names a category this server hides (browse_hide_categories) says so in its notices, and so
    does an empty result on a server that hides some.

    cx cserver.browse query "sla tag:report after:2026-09-01"      the same in a terminal (--as_json for JSON)
    ?native_action=search&q=...                                    the JSON the page renders (GET or POST)

The page keeps its state in its address. An open artifact and a focus are named there by cRef, never by a bare
UID (an artifact's UID is unique only with its category's): ?cref=<category UID>::<artifact UID>&file=<path> and
focus=<category UID>::<artifact UID>. Any cRef form opens an artifact from outside (cref=tool::git, a whole
{{{<cRef>}}}/<path>); the ?uid= and focus=<UID> of older links still open.

The graph (?native_action=graph, the Graph tab) draws the results of the query, or - with focus=<artifact> and
depth=N - everything within N connections of one artifact (the query words are then not applied; the
repository and category pickers still are, as a scope):
    categories=1          each artifact hangs off its category node (that is the layout); 0 = artifacts only
    core=1                the cMeta node in the middle, joined to every category
    isolated=1            with categories off, also draw the artifacts that connect to nothing drawn
    neighbors=1           add what the results connect to, and what connects to them (one hop, in the scope)
    max_nodes=300         a cap; over it, a sample spread evenly across categories, best connected first; "all" =
                          every one of them (GRAPH_MAX at most: the page draws more than a thousand on a canvas)
    around=linked | all   what stands around the results (or around the artifact in focus). linked: what they connect
                          to and what connects to them, of any category (a focus: within its depth, as without the
                          word); all: the whole cloud - everything in the repositories of this page, the words, the
                          categories and the dates aside -, each result marked (m): the page lights those up and
                          shows the rest pale; without a number of nodes all of it is drawn. only: a focus without
                          anything around it (the results of a query stand alone without the word)
"Focus graph" - the one action beside a list, in the detail and on the page of an artifact - opens this tab on exactly
those artifacts in the full window (full=1; Esc or the button goes back), where that choice is one click away.
Connections come from each _desc's `connections` (both ways), `uses` (one way: a task and the tasks it runs) and
`ai_uses` (one way: whose memory an artifact's AI sessions read). A background thread reads every _desc into a
connection index as the page opens (about a second on ten thousand artifacts, a fraction of it from the cache
artifact); after an index change, a reload, or on a request more than REFRESH_AFTER seconds after the last build,
it re-reads only the _desc files that changed. The graph and a search with words wait for the first build and
for one after an index change or a reload, never for a routine refresh; the detail lists what connects INTO an
artifact from it. Every graph carries its timings: catalog, connections, selection, graph.

The detail of an artifact can list its files and show one (text inline, images and PDFs as they are): only to
a browser on the server's own machine, unless browse_files says otherwise; never key-like files, never
dot-files, never outside the artifact's own folder. The same browser can open the artifact's folder in the file
manager, a shell or Far Manager on that machine (?native_action=open&uid=...&what=folder|shell|far): only the
folder of an artifact the page shows, never a path from the request, and only for a request a page of this
server sent (the engine cserver checks Sec-Fetch-Site / Origin), so another web site cannot start programs.

A text file can be edited and saved from the page (?native_action=save: uid, rel, text, stamp) by a viewer the
server lets write: a browser on the server's own machine by default, browse_edit yes / no for everyone / no one,
or - on a host that signs its readers in - what the host says of each per request (misc.browse_edit: True = all
they see, a list = those repositories; an admin, or a person's write grant on a repository). The editor gets
each file with a fingerprint and hands it back: a file changed meanwhile (a sync, an agent, another person) is
not overwritten. YAML and JSON must parse; a _cmeta keeps the artifact's identity (UID, alias, category) and is
reindexed on save; a _desc re-enters the connection index; the file's own line endings and BOM are kept. A new
text file can be made anywhere inside the artifact (its folders on the way), a folder too (?native_action=mkdir),
and a file or an empty folder deleted (?native_action=delete) - never the _cmeta or the _desc; the guards of
reading apply to all of it (never a key-like file, a dot-file, a path outside the folder, an artifact of a
category of keys or secrets). A new artifact is made from the page too (?native_action=create: cat, repo, alias,
tags) by the category's own "add" - a dated category puts the day in front of the name - for a viewer who may
write to that repository; the page then opens it. The two lists of a _desc that name other artifacts, connections
and ai_uses, change through ?native_action=link (uid, key, add: names or cRefs, ";" between them, remove: one) - the
artifact page's lists: by the category's own update (--ct, -ai), the names those the page shows; a connection is
added on this side and removed from both sides where the viewer may write; ?native_action=templates lists the
AI-context templates (what -ai offers). Every save, folder, deletion, creation and list change is one line of the
server's log.

The detail of an artifact (the panel of a row, of a node of the graph) is the artifact page in short (2026-11-10):
?native_action=artifact carries the texts as cserver.cref renders them (README.md, _info.md, the file the view
names; texts=0 leaves them out - the artifact page itself asks so) and a viewer who may save files edits each
where it is read, or makes a missing one; the lists Connected with (both _desc name each other: `mutual`),
Connected to (this _desc only), AI uses and Connected from (the other's only) change in place through link - the
picker of the artifact page (files/js/picker.js, one source for both pages) adds, an x removes; and the tags are set
whole through ?native_action=tags (uid, tags: a list, or a text with commas or spaces between them - in that order:
add, remove, reorder) by the category's own update with replace_lists, for a viewer who may write to the artifact,
from a page of this server - the artifact page edits them the same way.

"Move to" (2026-11-11): ?native_action=move_targets (uid) lists the repositories a viewer may move an artifact to
(every plugged one this viewer may write to, empty ones included - not its own, not the engine's, not a repository
of secrets) and ?native_action=move (uid, repo) moves it there as it is: its folder renamed in one step on the same
disk (a folder in use is refused, nothing changes; another disk is refused), reindexed by its UID, put back if that
fails. The dialog of files/js/move.js serves the rows and the panel of this page and the artifact page; Undo is the
same move back.

Rename and Delete (2026-11-15, the artifact page; the same rules as Move): ?native_action=rename (uid, alias) gives an
artifact a new name - its folder renamed in one step where it is (same UID, files and repository; a folder in use is
refused, nothing changes), reindexed by its UID, put back if that fails; not a name another artifact of the category
has. ?native_action=delete_artifact (uid) puts its folder into the trash of this machine (tmp::local:
cserver-browse-trash, or cache:: where a home has no tmp category) in one step on the same disk and takes its record
out of the index - never a permanent artifact - and ?native_action=undelete_artifact (trash: the slot it answered)
puts it back and indexes it again. The dialogs are files/js/move.js's (cmetaRename, cmetaDelete: a red question,
"Yes, I am sure", first); Undo is the name it had, or the deletion undone.

As at (the date control under the search bar; as_at=YYYY-MM-DD in the address, --as_at in a terminal): the three
views and the detail of an artifact as they were known on that day. Any artifact may keep dated records -
ck/<YYYYMMDD>[-<tag>|.<source>]/ folders of its own, read by the engine as of a date (cx <category> ck <artifact>
--as_at=...). The connection index lists the days of each artifact's dated records beside its links; an answer of
search and of graph carries, as "as_at", the days of the artifacts in view (the slider's stops, AS_AT_STOPS at most),
and the control shows only when there are some - a home without dated records sees nothing new. With a day set, an
artifact is in view when it was known then: from the first day of its dated records, or from the day it was created
when that is earlier or it has none; an artifact that says neither stays. A row says how many days of an artifact
hold dated records; the detail lists the entries up to the day (their files, and which entry holds the copy of each
file in force then, where the file browser is allowed) and how many came later. Connections carry no date: one is
drawn when both its ends are known, and the lists of the detail - what is declared today - mark what they name that
was not yet known then. The page of an artifact (cserver.cref) reads the same as_at.

Ways in (ways=1, a switch of the Graph): how people and programs reach the knowledge, around the artifacts - on the
engine's own server its pages (the cards of cserver.projects: what this request may see), the command line, Python, the
JSON of this page and an AI agent that uses them; on a site that hosts this page this page alone, and in both the ways
browse_ways_in or the host's call names (below). A way is joined to the categories it reads where that is known: what
its category declares in uses_categories, or what the configuration says; one that reads every category shows its
lines under the pointer; where nothing says it, the card of the way does, and no line is drawn - nothing is guessed.

Flow (flow=1, a switch of the Graph): small dots move from the artifacts to their category, from there to the ways in
that read it, and along the connections that have a direction (uses, ai_uses; a connection has none). Drawn by the page
alone (files/js/flow.js), never while the tab is hidden, never for a reader who asked the system for less motion.

Slides: a slide is a view of this page - the words of its address - with a title and a few words. An artifact holds a
list of them in its _desc: slides: [{title, text, view: "view=graph&group=category"}]. slides=<cRef> shows them in the
full window (slide=<n>: the n-th; the arrow keys and Page Up / Page Down go on and back, Esc leaves); the page of such
an artifact and its detail offer it. "Copy this view as a slide" gives the entry of the view on the screen. A view
shows what its reader may see, as any address does (?native_action=slides&cref=... answers the list, checked).

Play (the button beside the slider) grows the view from its first day to today: the Graph of today says for each node
the day it is known from (d) - and with timeline=1 for a group and for a line between groups how many artifacts or
pairs are known from each day on (ds, ws) -, so the page draws every step from the one answer it has. Browse and Search
are asked day by day, less often where the answers are slow.

Groups on the Graph (group=category | repo | tag | sensitivity | key:<key> in the address): every result in one node per
category, repository or tag (by tag: the tag of its own that most of the results carry), per value of a key of its meta -
the keys are those browse_group_keys names (below), never one of the request's choosing -, or, where browse_group_sensitivity
switches it on, per sensitivity label (its repository's, or its own where that is higher: what the engine weighs a
clearance against; "(no label)" behind it where neither says one), with its count; a line between two groups says
how many pairs of their artifacts connect. open=<keys> names the groups whose artifacts are drawn (a click on a group
opens or closes it): an artifact drawn has a line of its own to every other group it connects into. GROUPS_MAX groups
are drawn at most, the smallest beyond fold into one node.

These keys of the cserver config apply (cx config set cserver --meta.<key>=<value>):
    hide_repos                repositories left out (aliases or fnmatch patterns) - the same key as /projects
    browse_hide_categories    categories left out; by default anything matching *crypt*, *secret* or
                              *credential*, so that key bundles never show; "none" shows every category
    browse_search_skip_keys   the keys of the meta whose values plain words do not search (patterns on the
                              dotted key or any part in front: generator skips generator.by); by default
                              copyright, control, authors, contributors, generator, last_generator,
                              artifact_defaults - the authorship every artifact carries, in its meta and its _desc,
                              so that a name finds the artifacts about it, not all of them;
                              "none" searches every value; the key qualifiers (authors:x, has:x) read every key
    browse_files              yes = the file browser for everyone; no = for no one; default: a browser on the
                              server's own machine only (the real peer address, no proxy header, a loopback Host)
    browse_edit               yes = the editor for everyone the host lets in; no = for no one; default: a browser on
                              the server's own machine, or what the host grants a signed-in reader per request
    browse_open               no = no Open folder / Shell / Far buttons; default: a browser on the server's machine
    browse_far                Far Manager (or far2l) to run, when it is not found on PATH or in its usual folder
    browse_terminal           the terminal for "Shell" (default: COMSPEC on Windows, Terminal on macOS, the first
                              terminal emulator found on Linux)
    browse_title              the heading and title of the page (default "cMeta browse")
    browse_default_query      what a bare /browse opens with (a URL that carries a query keeps its own):
    browse_default_repos        the query, the repository and category pickers (comma-separated) and the tab
    browse_default_cats         (search, browse or graph) - a company's own view of a shared workspace
    browse_default_view
    browse_untick_repos       repositories unticked in the picker whenever an address names none (comma-separated
                              aliases or patterns, "my-archive"): an archive left out of every view until ticked
    browse_group_keys         keys of the artifacts' own meta the Graph also groups by, each with the name the page shows:
                              [{key: source, name: source}, {key: generator.method, name: made by}] (dotted keys), or
                              the text "source, generator.method: made by"; none by default. A host names them for its
                              page alone in the call (the parameter group_keys of web, or misc "group_keys")
    browse_group_sensitivity  yes = the Graph also groups by sensitivity label; default: no - not every host shows its
                              readers how it labels. A host says it for its page alone (misc "group_sensitivity")
    browse_ways_in            more ways in for the Graph: [{name, kind: page | cli | python | api | ai, url, text, reads:
                              [<category>, ...] or "*", through: [<name of another way>, ...]}] - one with the name of a
                              way the page knows takes its place. A host names its own in the call (the parameter
                              ways_in of web, or misc "ways_in"): those its reader may use
    browse_category_sort      the order of a category's artifacts when nothing else is asked: "work,note:-alias;
                              report:created,updated" (categories, a colon, the sort keys - "-" turns a key
                              around; ";" between such pairs) or a dict; it goes before the category's own meta
                              (browse_sort), the default is by name. The key "dated" lists the names without a
                              date in front first (A to Z: the routines one runs by hand), then the dated ones
                              newest first - for a category that mixes both (my.routines)

The pickers of repositories and categories hold what is ticked: names (none = all), a name with "-" in front left
out ("-my-archive": all but my-archive, "-*": none at all), "*" = all. A sort may be several keys, "created,updated": by
created, then by updated; "-alias": by name from the end (dated names: the latest first).

A host that lets the page search only some repositories (or categories) for a viewer - and reads an address that
names none of them as all of them - says them in misc "allowed": {"repos": [names], "cats": [names]} (a list, or a
text with commas). The page's config carries them as "offered": a picker then offers those alone and says how many
of them are ticked ("9 of 10"), the whole list stays out of the address (a reload, a bookmark or a link asks the host
again, and a repository it adds later comes in by itself), a choice is written by the names ticked, and a line under
the bar names the repositories of the list that are not ticked, with one click to search them all.
"""

import base64
import copy
import datetime
import errno
import fnmatch
import hashlib
import html
import itertools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qsl

import yaml

from cmeta.category import InitCategory
from cmeta.utils import names
from cmeta.utils.names import alias_ends_with_uid, split_cmeta_name

# the wall of a repository (2026-12-15): a link is not followed out of the repository it is in. A server started
# before an engine upgrade keeps the core it loaded while this page reloads by itself: an older core has no wall,
# and the page reads as it did until the server is restarted
try:
    from cmeta.utils.files import is_link as _is_link, stays_in_repo as _stays_in_repo
except ImportError:
    _is_link = _stays_in_repo = None


# the file search (2026-11-12): the index of the files' names and texts, the module beside this file
try:
    from . import files_index as _fx
except ImportError:                                  # this file loaded by itself, outside the engine's package
    import importlib.util as _ilu
    _spec = _ilu.spec_from_file_location('files_index', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'files_index.py'))
    _fx = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_fx)

CATEGORY_UID = 'dd9ea50e7f76467f'
SECRET_CATEGORIES = ['*crypt*', '*secret*', '*credential*']
PAGE_DEFAULT = 50
LIMIT_MAX = 1000
GRAPH_DEFAULT = 300              # the artifacts a graph draws when nobody asks for a number
GRAPH_MAX = 20000                # ... and at most, also with max_nodes=all
DEPTH_MAX = 12
DESC_MAX_BYTES = 400000          # a larger _desc is summarised, not sent

# Dated records - ck/<YYYYMMDD>[-<tag>|.<source>]/ inside any artifact - and "as at": the day a view is read as of
DATED_FOLDER = 'ck'
DAY_RE = re.compile(r'^(\d{4})(\d{2})(\d{2})(?:[-.].+)?$')
AS_AT_STOPS = 240                # the days the page's slider is sent at most (beyond: spread evenly, both ends kept)
DAYS_WAIT = 1.5                  # seconds a page's search without a day waits for the first index to say the days
WAITING_MAX = 200                # the values that wait for a word one list shows
READ_MOST = 3.0                  # seconds one request reads records for that list
LOOK_WAIT = 1.0                  # seconds a request waits for the first look over the dated records (_look_start)
DATED_ENTRIES_MAX = 400          # the entries the detail of one artifact lists (the newest)
DATED_FILES_MAX = 50             # ... and the file names of each

# The Graph's groups: every result in one node per category, repository or tag - or per value of a key of the meta that
# the configuration names (key:<key>), or per sensitivity label where it switches that on
GROUP_BY = (('category', 'category'), ('repo', 'repository'), ('tag', 'tag'))
GROUP_LABELS = ('sensitivity', 'sensitivity')
NO_LABEL = ' (no label)'         # behind the label that counts for an artifact of a repository that declares none
GROUP_KEYS_MAX = 12
WAY_KINDS = ('page', 'cli', 'python', 'api', 'ai')      # the ways in around the Graph
WAYS_MAX = 60
GROUP_LABEL_MAX = 80             # a longer value of a key is cut on its node
GROUPS_MAX = 60                  # group nodes drawn at most: the smallest beyond fold into one
GROUP_REST = '~rest'

# What the URL of the page keeps: the query, the view, the open artifact and the graph controls
STATE_KEYS = ('q', 'repos', 'cats', 'after', 'before', 'view', 'sort', 'dir', 'uid', 'file', 'names', 'texts',
              'focus','depth', 'max_nodes', 'categories', 'core', 'isolated', 'neighbors', 'labels', 'links',
              'as_at', 'group', 'open', 'around', 'full', 'ways', 'flow', 'slides', 'slide')
VIEWS = ('browse', 'search', 'graph')
SLIDES_MAX = 200                 # the slides of one list, and how long their texts are
SLIDE_WORDS = tuple(k for k in STATE_KEYS if k not in ('uid', 'file', 'neighbors', 'full', 'slides', 'slide'))

# the file search: the result artifact that keeps the index (files_index.py), in the local repository
FILES_RESULT_CATEGORY = 'result,6567e4df4d04488a'

UID_RE = re.compile(r'^[0-9a-fA-F]{16}$')
KEY_RE = re.compile(r'^[A-Za-z_][\w.\-]*$')
TOKEN_RE = re.compile(r'-?\{\{\{[^{}]*\}\}\}\S*|-?[^\s"]*"[^"]*"|\S+')   # a {{{cRef}}} is one token, spaces in it too
USES_RE = re.compile(r'^(.+),([0-9a-fA-F]{16})$')      # a `uses:` value: <alias>,<UID>
BRACES_RE = re.compile(r'^\{\{\{(.+?)\}\}\}(?:/.*)?$')   # {{{<cRef>}}} as written in a text, a path after it or not
EDIT_NEW = ('_desc.yaml', 'README.md')               # the files the editor may create at the top of an artifact without one

# The engine's own repository (internal-repo, three folders up from this file): Move takes nothing into or out of it
INTERNAL_ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))


def _programs_in(folder):
    """The programs that use an artifact's folder as the engine's move names them (2026-11-20): '' when none, else
    'in use: bash (pid 4321) has its working directory in it; ...'. Linux and macOS list them; on Windows the rename
    below is refused by the system itself (its message says so), so nothing is listed here."""
    from cmeta.utils.files import processes_in_folders
    used = processes_in_folders([folder])['processes']
    return ('in use: ' + '; '.join('%s (pid %s) has %s' % (p['name'], p['pid'], 'its working directory in it'
                                   if p['what'] == 'working directory' else 'a file open in it') for p in used)) if used else ''


def _in_engine(path):
    """Whether a folder is the engine's own repository or inside it."""
    p = os.path.normcase(os.path.realpath(path or ''))
    root = os.path.normcase(INTERNAL_ROOT)
    return p == root or p.startswith(root.rstrip('\\/') + os.sep)

# The file browser: what it never shows - folders named like a key store, files that look like key material
SECRET_DIR_RE = re.compile(r'crypt|secret|credential', re.I)
SECRET_FILE_RE = re.compile(
    r'^id_|_(rsa|dsa|ecdsa|ed25519)$'                                      # SSH key pairs
    r'|\.(pem|key|p12|pfx|ppk|jks|keystore|kdbx|gpg|pgp|asc|ovpn)$'       # keys, keystores, vaults
    r'|^(known_hosts|authorized_keys)'
    r'|(^|[._-])(tokens?|secrets?)(\.[a-z0-9]+)?$|passw(or)?d|credential',  # api_token.txt, not tokenizer.json
    re.I)
TEXT_EXT = {'.md', '.txt', '.yaml', '.yml', '.json', '.py', '.js', '.html', '.htm', '.css', '.csv', '.tsv', '.log',
            '.toml', '.ini', '.cfg', '.sh', '.bat', '.ps1', '.xml', '.rst', '.tex', '.bib', '.svg', '.sql', '.r',
            '.c', '.h', '.cpp', '.java', '.ts', '.tsx', '.jsx', '.go', '.rs', '.jsonl'}
BINARY_MIME = {'.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
               '.gif': 'image/gif', '.webp': 'image/webp'}
META_FILES = ('_cmeta.yaml', '_cmeta.json', '_desc.yaml', '_desc.json')
TEXT_CAP = 512 * 1024
BINARY_CAP = 12 * 1024 * 1024
FILES_DEFAULT = 200
FILES_SCAN_MAX = 20000           # a listing stops counting there (a dataset can hold millions of files)
INDEX_WAIT = 120                 # seconds the graph and a search with words wait for the first connection index
REFRESH_AFTER = 30               # seconds: an older connection index is checked again (in the background) on the
                                 # next request, so that an edited _desc is found without a reload
ARTIFACT_WAIT = 10               # ... and the detail of one artifact, when there is no index yet
INCOMING_MAX = 300               # incoming connections listed in the detail of one artifact
DESC_TEXT_MAX = 65536            # the text of a _desc kept for search (characters; the rest is not searched)
LINK_KEYS = ('connections', 'uses', 'ai_uses')   # the link lists of a _desc: not searched by plain words
CREF_UID = 'a24a8d9cf3164903'    # the artifact page (cserver.cref): it renders the texts the detail panel shows
# The keys of the meta whose values plain words do not search (2026-11-11, the user: "when I search for my name, it
# finds all entries since they have my copyright"): the authorship and the provenance every artifact carries. The
# cserver config's browse_search_skip_keys replaces the list (patterns on the dotted key or any part of it in front;
# "none" = every value searched); the key qualifiers (authors:lovelace, has:copyright) read every key as before.
SEARCH_SKIP_KEYS = ('copyright', 'control', 'authors', 'contributors', 'generator', 'last_generator',
                    'artifact_defaults')

# The cache artifact of this page: cache::cserver--browse in the home's own repository (CMeta.own_artifact: found
# there and nowhere else, whatever the scope of the request shows), created on first use. Its file is plain data
# (JSON), each value checked as it is read. Until 2026-12-15 it was a pickle in an artifact found by its alias
# alone: a repository somebody else writes could bring cache/cserver--browse with a file of that name, and loading
# it ran what it held in the process of the server. Nothing an artifact holds is unpickled; the file of before
# (CACHE_FILE_BEFORE) is never read again and is removed from the cache artifact when the new one is written
CACHE_CATEGORY = 'cache,1ebdcc1cc30c4022'
CACHE_ALIAS = 'cserver--browse'
CACHE_TAGS = ['cserver.browse', '14b2334988864507']
CACHE_NAME = 'cserver.browse: what every _desc declares (connections, uses, ai_uses) and its text, by file'
CACHE_GENERATOR = {'method': 'script', 'script': 'cserver.browse (the /browse page of the cMeta engine)'}
CACHE_FILE = 'desc_index.json'
CACHE_FILE_BEFORE = 'desc_index.pickle'
CACHE_FORMAT = 2                 # a file of another format is ignored and rewritten

# Delete and Rename of an artifact (2026-11-15): a deleted artifact's folder goes into the trash of this machine,
# tmp::local:cserver-browse-trash (the tmp category of cmeta-aops; cache::local:cserver-browse-trash where a home has
# none), one folder per deletion - <YYYYMMDD-HHMMSS>-<UID>/: the artifact's folder and deleted.json, where it was;
# Undo puts it back. A new name never holds what a folder name or a cRef cannot
TMP_CATEGORY = 'tmp,a2551f6124a34cf3'
TRASH_ALIAS = 'cserver-browse-trash'
TRASH_NAME = 'cserver.browse: the artifacts deleted on the pages of this server (the artifact page, /browse), one folder per deletion'
TRASH_SLOT_RE = re.compile(r'^\d{8}-\d{6}-[0-9a-f]{16}$')
RENAME_BAD_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')      # commas are fine, but not a UID after the last one

# Open an artifact's folder on the server's own machine
OPEN_WHAT = ('folder', 'shell', 'far')
WIN_FAR_DIRS = ('C:\\Program Files\\Far Manager', 'C:\\Program Files (x86)\\Far Manager',
                'C:\\Program Files\\Far', 'C:\\Program Files (x86)\\Far')
LINUX_TERMINALS = (              # (program, the flag that sets the working directory, when cwd is not enough)
    ('x-terminal-emulator', None), ('gnome-terminal', '--working-directory='), ('konsole', '--workdir='),
    ('xfce4-terminal', '--working-directory='), ('mate-terminal', '--working-directory='),
    ('tilix', '--working-directory='), ('terminator', '--working-directory='),
    ('alacritty', '--working-directory='), ('kitty', '--directory='), ('foot', '--working-directory='),
    ('xterm', None))
# How each terminal runs a program with its arguments (far2l, a terminal program, needs a terminal to draw in);
# a terminal not named here takes -e
TERMINAL_RUN = {'gnome-terminal': ['--'], 'xfce4-terminal': ['-x'], 'mate-terminal': ['-x'], 'terminator': ['-x'],
                'kitty': [], 'foot': []}
POSIX_FAR_DIRS = ('/opt/homebrew/bin', '/usr/local/bin', '/usr/bin', '/home/linuxbrew/.linuxbrew/bin')

# What a bare /browse opens with: page state key -> cserver config key
DEFAULT_KEYS = (('q', 'browse_default_query'), ('repos', 'browse_default_repos'),
                ('cats', 'browse_default_cats'), ('view', 'browse_default_view'))
PAGE_TITLE = 'cMeta browse'

# One catalog per process: when the index changes (a file's time or size), only the categories whose index file
# changed are read again (by_cat keeps the items of every category; dirty = the categories read again since the
# connection index was last built, None = every one: the first build, a reload)
_lock = threading.Lock()
_catalog = {'stamp': None, 'items': [], 'by_uid': {}, 'by_key': {}, 'by_cat': {}, 'built': '', 'ms': 0,
            'reread': 0, 'dirty': None}
_desc_cache = {}                 # path of _desc -> (mtime, data)
_desc_words_cache = {}           # uid -> (skip signature, the _desc text it was made of, what plain words read)

# The connection index: what every artifact connects to (`connections`, both ways), runs (`uses`, one way) and
# reads (`ai_uses`, one way), and the text of its _desc, read from all _desc files in a background thread; kept per
# process, rebuilt when the catalog changes or a reload asks for it. _links_cache keeps what each _desc declared,
# by mtime and size, so a rebuild re-reads only edits; the cache artifact keeps it across processes (_disk).
# After a change of the index only the _desc files of the categories read again are looked at before the answer
# (desc_of: the _desc file of every artifact as of the last build; `all` asks the next build to look at every one:
# a reload, the routine refresh), and the build then goes on with every file in the background (2026-11-04).
_conn_lock = threading.Lock()
_look_lock = threading.Lock()
_look = {'key': None, 'thread': None, 'done': False}    # the first look for values that need a decision (_look_start), per workspace
_conn = {'stamp': None, 'want': 0, 'ready': False, 'building': False, 'thread': None, 'done': 0, 'total': 0,
         'ms': 0, 'built': '', 'error': '', 'out': {}, 'uses': {}, 'inn': {}, 'adj': {}, 'links': 0, 'uses_n': 0,
         'text': {}, 'reread': 0, 'desc_of': {}, 'all': False, 'trusted': 0, 'days': {}}
_links_cache = {}                # path of _desc -> ((mtime, size), connections, uses, ai_uses, text)
_disk = {'key': None, 'dir': '', 'loaded': '', 'files': frozenset(), 'load_ms': 0, 'saved': '', 'error': ''}
_look_alikes_said = set()        # the folders of artifacts named like this page's own, in other repositories: said once

# the file search (2026-11-12): the folder of its result artifact, and the catalog stamp the index last followed
_fdisk = {'key': None, 'dir': '', 'error': ''}
_fstate = {'catalog_stamp': None}


def _size(n):
    """Bytes for a person, 1000-based (as everywhere since 2026-11-12): 812 B, 3.4 GB."""
    n = float(n or 0)
    for unit in ('B', 'kB', 'MB', 'GB', 'TB'):
        if n < 1000 or unit == 'TB':
            return '%d %s' % (n, unit) if unit in ('B', 'kB') else '%.1f %s' % (n, unit)
        n /= 1000
    return '%.1f TB' % n
_launchers = {}                  # what the open buttons can start here, found once per process
_origins = {}                    # repository UID -> (its remote URL, its branch, its path): the origin of its artifacts


# ---------------------------------------------------------------------- helpers
def urllib_quote(s):
    from urllib.parse import quote
    return quote(s, safe='')


def _git_remote(repo_path):
    """The web address of a clone's origin remote and its branch, read from .git/config and .git/HEAD (no git
    process): ('https://github.com/org/name', 'main') or ('', '')."""
    url, branch = '', ''
    try:
        with open(os.path.join(repo_path, '.git', 'config'), encoding='utf-8', errors='replace') as f:
            section = ''
            for line in f:
                s = line.strip()
                if s.startswith('['):
                    section = s.lower()
                elif section == '[remote "origin"]' and s.startswith('url'):
                    url = s.split('=', 1)[1].strip()
                    break
        with open(os.path.join(repo_path, '.git', 'HEAD'), encoding='utf-8', errors='replace') as f:
            head = f.read().strip()
        if head.startswith('ref: refs/heads/'):
            branch = head[len('ref: refs/heads/'):]
    except OSError:
        return '', ''
    if not url:
        return '', ''
    # git@github.com:org/name.git | ssh://git@github.com/org/name.git | https://github.com/org/name.git -> https
    m = re.match(r'^(?:ssh://)?git@([^:/]+)[:/](.+?)(?:\.git)?/?$', url)
    if m:
        url = 'https://%s/%s' % (m.group(1), m.group(2))
    else:
        url = re.sub(r'\.git/?$', '', url)
        url = re.sub(r'^https?://[^@/]+@', lambda mm: mm.group(0).split('//')[0] + '//', url)   # a token in the URL is dropped
    return url, branch
def _asset(path_to_files, url_files, rel):
    """A versioned URL for a file under files/ (mtime -> a new URL per edit, so no host serves a stale copy)."""
    url = url_files + rel
    try:
        return '%s?v=%d' % (url, int(os.path.getmtime(os.path.join(path_to_files, *rel.split('/')))))
    except Exception:
        return url


def _esc(s):
    return html.escape('' if s is None else str(s), quote=True)


def _js(obj):
    """A JSON literal safe to embed inside a <script> tag."""
    return json.dumps(obj, ensure_ascii=False).replace('</', '<\\/')


def _patterns(value):
    """Aliases or fnmatch patterns, from a list or a comma-separated string, lower-cased."""
    if not value:
        return []
    if isinstance(value, str):
        value = value.split(',')
    return [str(v).strip().lower() for v in value if str(v).strip()]


def _matches_any(text, patterns):
    text = (text or '').lower()
    return any(fnmatch.fnmatchcase(text, p) for p in patterns)


def _skip_keys(cfg):
    """The keys of the meta plain words leave out, from the cserver config (browse_search_skip_keys: patterns,
    comma-separated; "none" = nothing left out; unset = SEARCH_SKIP_KEYS) -> (the patterns, their signature)."""
    v = cfg.get('browse_search_skip_keys')
    if v is None or (isinstance(v, str) and not v.strip()):
        pats = list(SEARCH_SKIP_KEYS)
    else:
        pats = _patterns(v)
        if pats == ['none']:
            pats = []
    return pats, ','.join(pats)


def _key_skipped(key, pats):
    """A dotted key of the meta, or any part of it in front (generator.by: generator), matches a pattern."""
    parts = key.lower().split('.')
    return any(fnmatch.fnmatchcase('.'.join(parts[:i + 1]), p) for i in range(len(parts)) for p in pats)


def _hay(it, pats, sig):
    """The text plain words search in an artifact, lower-cased: its alias, UID, category and repository, then the
    VALUES of its meta - never the key names, never the values of the keys skipped (pats; the result is kept on the
    item under the signature of the patterns, so a changed config takes effect at the next search)."""
    if it.get('hay_sig') == sig:
        return it['hay']
    kept = [text for key, text in it['hay_parts'] if not _key_skipped(key, pats)]
    it['hay'] = ' '.join([it['hay_head']] + kept)
    it['hay_sig'], it['hay_skip'] = sig, pats
    return it['hay']


def _wild(v):
    return '*' in v or '?' in v or '[' in v


def _list(value):
    """A list from a list, or a comma-separated string ('' -> [])."""
    if value is None or value == '':
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    return [v.strip() for v in str(value).split(',') if v.strip()]


def _ref_list(value):
    """Kept references (2026-12-14, names change - UIDs stay): alias,UID each, a bare alias kept before that, or a UID
    alone - from a list or a comma-separated text. A UID right after an alias is that alias's own: a list saved on
    /settings comes back split at its commas ([note, 0123456789abcdef, work] -> ['note,0123456789abcdef', 'work'])."""
    out = []
    for x in _list(value):
        if UID_RE.match(x) and out and not UID_RE.match(out[-1]) and not split_cmeta_name(out[-1])[1]:
            out[-1] = '%s,%s' % (out[-1], x.lower())
        else:
            out.append(x)
    return out


def _picked(alias, uid, wants):
    """What a picker holds (2026-11-03): the names ticked (none = all, "*" = all), a name with "-" in front left out
    ("-my-archive": all but my-archive; "-*": none at all) - True when the repository or category passes."""
    keep = [w for w in wants if not w.startswith('-')]
    drop = [w[1:] for w in wants if w.startswith('-') and len(w) > 1]
    if keep and not any(_name_matches(alias, uid, w) for w in keep):
        return False
    return not any(_name_matches(alias, uid, w) for w in drop)


# The sort keys of a list (_sort), several in one sort: "created,updated" = by created, then by updated; a "-" in
# front of a key turns it around ("-alias": names from the end - dated names, the newest first)
SORT_KEYS = ('relevance', 'alias', 'dated', 'cat', 'repo', 'created', 'updated', 'uid')
SORT_UP = ('alias', 'dated', 'cat', 'repo', 'uid')   # the keys that go up by default (names); the dates go down


def _dated(it):
    """A name with a date in front (20261104.x, 2017xxxx.x, 202702xx.x, 2020-2022.x): the engine's rule for dated
    aliases (names.date_in_alias, the rule of -dt)."""
    return names.date_in_alias(it['alias']) is not None


def _sort_keys(value):
    """A sort as one key or several, comma-separated -> the known keys in order, each with its "-" if it has one."""
    out = []
    for x in _list(value):
        k = x.strip().lower()
        if k.lstrip('-') in SORT_KEYS:
            out.append(k if not k.startswith('--') else k[1:])
    return out


def _key_desc(key):
    """Whether a sort key goes down: "-" in front, else by its kind (dates down, names up)."""
    return key.startswith('-') or key not in SORT_UP


def _category_sorts(value, prefix=''):
    """browse_category_sort of the cserver config -> {category alias (lower case): [sort keys]}: a text
    "work,note,example.task: created,updated; other: alias" (categories, a colon, the keys; ";" between pairs) or a dict
    (category: keys; a dotted alias set from the command line comes as nested dicts: example -> task -> keys)."""
    out = {}
    if isinstance(value, dict):
        for k, v in value.items():
            if isinstance(v, dict):
                out.update(_category_sorts(v, prefix + str(k) + '.'))
            elif _sort_keys(v):
                out[(prefix + str(k)).strip().lower()] = _sort_keys(v)
        return out
    for part in str(value or '').split(';'):
        if ':' in part:
            cats, keys = part.split(':', 1)
            for c in _list(cats):
                if _sort_keys(keys):
                    out[c.lower()] = _sort_keys(keys)
    return out


def _int(value, default, low=1, high=None):
    try:
        v = int(value)
    except Exception:
        return default
    v = max(low, v)
    return min(v, high) if high else v


def _stamp(ts):
    """'2026-10-02T09:12:11.39+00:00' -> '2026-10-02 09:12' ('' when missing or unreadable)."""
    if not ts or not isinstance(ts, str) or len(ts) < 10:
        return ''
    return ts[:16].replace('T', ' ')


def _day_ok(y, m, d):
    try:
        datetime.date(int(y), int(m), int(d))
        return True
    except ValueError:
        return False


def _iso(day):
    """'20270301' -> '2027-03-01' ('' stays '')."""
    return '%s-%s-%s' % (day[:4], day[4:6], day[6:8]) if day else ''


def _as_at(value):
    """The day a view is read as of, 'YYYYMMDD' - '' when none is asked ('today' too: everything known). A date as
    people write it and the engine reads it: 2027-03-01, 20270301, 2027-03 or 2027 (the end of that month or year).
    ValueError: not a date."""
    s = str(value or '').strip().lower()
    if not s or s in ('today', 'now'):
        return ''
    try:
        from cmeta import protected as _pr
        norm = _pr.norm_date
    except (ImportError, AttributeError):          # an engine core from before dated records
        norm = None
    if norm is not None:
        return norm(s) or ''
    d = re.sub(r'[^0-9]', '', s)
    if len(d) == 8 and _day_ok(d[:4], d[4:6], d[6:]):
        return d
    raise ValueError('not a date: %r (YYYY-MM-DD)' % (value,))


def _days_of(path, wall=None):
    """The days of an artifact's dated records - its ck/<YYYYMMDD>[-<tag>|.<source>]/ folders - ascending, each
    once: a tuple of 'YYYYMMDD', () for an artifact that has none. A `ck` that is a link leaving the artifact's
    repository (wall) is another place's folder: it is not listed."""
    base = os.path.join(path, DATED_FOLDER)
    if not os.path.isdir(base) or not _stays(wall, base):
        return ()
    days = set()
    with os.scandir(base) as found:
        for e in found:
            m = DAY_RE.match(e.name)
            if m and _day_ok(*m.groups()) and e.is_dir():
                days.add(m.group(1) + m.group(2) + m.group(3))
    return tuple(sorted(days))


def _known_from(it, days):
    """The day from which an artifact is known, 'YYYYMMDD': the first day of its dated records, or the day it was
    created when that is earlier or it has no dated record - '' for an artifact that says neither (known on any
    day). days: {UID: its days, ascending}."""
    c = (it.get('created') or '').replace('-', '')
    if len(c) != 8 or not c.isdigit():
        c = ''
    d = days.get(it['uid']) if days else None
    first = d[0] if d else ''
    return min(c, first) if c and first else (c or first)


def _known(it, days, as_at):
    kf = _known_from(it, days)
    return not kf or kf <= as_at


def _dated_line(d, as_at=''):
    """What a row says of an artifact's dated records: how many of its days hold some (as at a day: those up to
    it, `of` all of them), the first and the last of them."""
    upto = [x for x in d if x <= as_at] if as_at else list(d)
    out = {'n': len(upto), 'first': _iso(upto[0]) if upto else '', 'last': _iso(upto[-1]) if upto else ''}
    if len(upto) != len(d):
        out['of'] = len(d)
    return out


def _stops(days):
    """The days the page's slider stops at, ISO, ascending: every one of them, or AS_AT_STOPS spread evenly with
    the first and the last."""
    all_ = sorted(days)
    if len(all_) > AS_AT_STOPS:
        step = (len(all_) - 1) / float(AS_AT_STOPS - 1)
        all_ = sorted(set(all_[int(round(i * step))] for i in range(AS_AT_STOPS)))
    return [_iso(d) for d in all_]


def _upto(per_day):
    """How many there are up to each day, ascending: {'20270101': 2, '20270301': 1} -> [['20270101', 2], ['20270301', 3]]."""
    out, n = [], 0
    for day in sorted(per_day):
        n += per_day[day]
        out.append([day, n])
    return out


def _group_keys(value):
    """The keys of the meta the Graph groups by, from the configuration: [{key, name}], or a text "key: name, key" -
    [(key, name)], each key once, GROUP_KEYS_MAX at most. What is no key is left out."""
    rows = []
    for x in value if isinstance(value, (list, tuple)) else re.split(r'[,;\n]', value) if isinstance(value, str) else [value]:
        if isinstance(x, str):
            x = dict(zip(('key', 'name'), (y.strip() for y in x.split(':', 1))))
        if not isinstance(x, dict) or not isinstance(x.get('key'), str) or not KEY_RE.match(x['key'].strip()):
            continue
        key = x['key'].strip()
        name = x.get('name') if isinstance(x.get('name'), str) and x['name'].strip() else key
        if key not in [r[0] for r in rows]:
            rows.append((key, name.strip()[:40]))
    return rows[:GROUP_KEYS_MAX]


def _ways_given(value):
    """The ways in a configuration names, checked: [{name, kind, url, text, reads: '*' | [categories] | None (not said),
    through: [names]}]. An address is a web address or a path of this server; what has no name is left out."""
    rows = []
    for x in value if isinstance(value, (list, tuple)) else [value]:
        if not isinstance(x, dict) or not str(x.get('name') or '').strip():
            continue
        url = str(x.get('url') or '').strip()
        reads = x.get('reads')
        if reads is not None:
            reads = '*' if reads == '*' or (isinstance(reads, (list, tuple)) and '*' in reads) else _ref_list(reads)
        rows.append({'name': ' '.join(str(x['name']).split())[:60],
                     'kind': x.get('kind') if x.get('kind') in WAY_KINDS else 'page',
                     'url': url if re.match(r'^(https?://|/(?!/))', url, re.I) else '',
                     'text': ' '.join(str(x.get('text') or '').split())[:500], 'reads': reads,
                     'through': [y.strip() for y in (x.get('through') if isinstance(x.get('through'), (list, tuple)) else
                                                     str(x.get('through') or '').split(',')) if isinstance(y, str) and y.strip()]})
    return rows[:WAYS_MAX]


def _slides_of(desc):
    """The slides a _desc holds: [{title, text, view: {word of the address: value}}] - what is no slide is left out. The
    view may be a whole address of this page: what is before the ? is dropped, and so is any word but SLIDE_WORDS."""
    out = []
    rows = desc.get('slides') if isinstance(desc, dict) else None
    for x in rows if isinstance(rows, list) else ():
        if not isinstance(x, dict) or not (x.get('view') or x.get('title') or x.get('text')):
            continue
        words = re.sub(r'^(https?://[^?]*|/[^?]*)?\?', '', str(x.get('view') or '').strip())
        words = {k: v[:2000] for k, v in parse_qsl(words) if k in SLIDE_WORDS}
        if words.get('view') not in VIEWS:
            words['view'] = 'graph'
        out.append({'title': str(x.get('title') or '')[:200], 'text': str(x.get('text') or '').strip()[:4000], 'view': words})
    return out[:SLIDES_MAX]


def _group_id(kind, text):
    """The key of a group in the address: open= names several with commas between them."""
    return kind + ':' + text.lower().replace('%', '%25').replace(',', '%2c')


def _groups_of(it, by, label_of=None):
    """The groups an artifact may stand in on the Graph, [(key, label)]: its category, its repository, its sensitivity
    label (label_of: what the engine says of it) - one each -, its tags, or the values of a key of its meta (by =
    key:<key>: a text, a number, a yes or no, or a list of them); [] for an artifact that has none."""
    if by == 'category':
        return [(it['cat_uid'].lower(), it['cat'])]
    if by == 'repo':
        return [(str(it['repo_uid'] or '').lower() or (('r:' + it['repo'].lower()) if it['repo'] else '-'),
                 it['repo'] or '(registry)')]
    if by == 'sensitivity':
        s = label_of(it)
        return [(_group_id('s', s), s)]
    if by == 'tag':
        return [(_group_id('t', t), t) for t in it['tags_l']]
    v = _dotted(it['meta'], by[4:])
    out = []
    for x in v if isinstance(v, (list, tuple)) else [v]:
        if isinstance(x, (str, int, float)) and str(x).strip():         # (a yes or no is a number too)
            s = ' '.join(str(x).split())
            s = s.lower() if isinstance(x, bool) else s
            out.append((_group_id('v', s), s if len(s) <= GROUP_LABEL_MAX else s[:GROUP_LABEL_MAX - 3] + '...'))
    return out


def _dotted(meta, key):
    """The value at a dotted key of the meta (None when missing)."""
    cur = meta
    for part in key.split('.'):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _value_matches(value, want):
    """A meta value against a wanted text: fnmatch with wildcards, else a case-insensitive substring;
    a list matches when any item does; a dict is matched on its JSON."""
    if value is None:
        return False
    if isinstance(value, (list, tuple)):
        return any(_value_matches(v, want) for v in value)
    text = json.dumps(value, ensure_ascii=False, default=str) if isinstance(value, dict) else str(value)
    text = text.lower()
    return fnmatch.fnmatchcase(text, want) if _wild(want) else want in text


def _name_matches(alias, uid, want):
    """A repository or category given as alias, UID, alias,UID, the part after "@", or a pattern."""
    want = want.lower()
    if want == '(registry)':                       # the repo artifacts themselves belong to no repository
        return not alias
    if ',' in want:                                # alias,UID: the UID; an alias may hold commas (no UID after them)
        a, u = split_cmeta_name(want)
        want = u or a
    alias = (alias or '').lower()
    uid = (uid or '').lower()
    if _wild(want):
        return fnmatch.fnmatchcase(alias, want) or fnmatch.fnmatchcase(uid, want)
    return want in (alias, uid) or ('@' in alias and alias.split('@', 1)[1] == want)


_opened = {}                     # uid -> (the whole meta opened, the item made with it) - this process alone


def _with_meta(it, meta):
    """A catalog item with another meta (the whole one of a sealed meta): what search reads made again from it."""
    x = dict(it)
    tags = [str(t) for t in (meta.get('tags') or []) if t is not None] if isinstance(meta.get('tags'), list) else []
    created = meta.get('creation_timestamp') or ''
    updated = meta.get('last_update_timestamp') or ''
    name = meta.get('name') if isinstance(meta.get('name'), str) else ''
    x.update({'name': name, 'name_l': name.lower(), 'meta': meta, 'tags': tags, 'tags_l': [t.lower() for t in tags],
              'created': created[:10] if isinstance(created, str) else '',
              'created_full': created if isinstance(created, str) else '',
              'updated_full': updated if isinstance(updated, str) else ''})
    leaves = []
    _flatten(meta, leaves)
    x['hay_parts'] = [(l.split(': ', 1)[0], l.split(': ', 1)[1].lower()) for l in leaves if ': ' in l]
    x['hay'], x['hay_sig'] = '', None
    return x


def _offered(misc):
    """What a host lets this page search for this viewer, from its word misc["allowed"]: {"repos": [names], "cats":
    [names]} - each a list, or a text with commas. A host that narrows the page to a list of its own (and reads an
    address that names none of them as all of them) says it here, so that a picker offers those alone, keeps the
    whole list out of the address and says which of them are not ticked. Nothing said: {} (the page as before)."""
    a = (misc or {}).get('allowed')
    out = {}
    if isinstance(a, dict):
        for kind in ('repos', 'cats'):
            v = a.get(kind)
            if isinstance(v, str):
                v = v.split(',')
            if isinstance(v, (list, tuple)):
                names = [x.strip() for x in v if isinstance(x, str) and x.strip()]
                if names:
                    out[kind] = names
    return out


def _opened_items(items):
    """The catalog's items, those of a protected repository the keys of this request open with their whole meta
    (the index keeps the clear part of a sealed meta alone). Without such keys - or with an engine that has no
    sealed metas - the items as they are."""
    try:
        from cmeta import protected as _pr
    except ImportError:
        return items
    if not hasattr(_pr, '_full_meta'):
        return items
    k = _pr.keys()
    if not k or not _pr.rows():
        return items
    out = []
    for it in items:
        if it.get('cat') != 'repo' and it.get('repo_uid') and it.get('path'):
            row = _pr.row_of(it['path'])
            key = _pr.key_of(row) if row is not None else None      # (none in a folder that is not as the home registered it)
            if key:
                try:
                    m = _pr._full_meta(row, key, it['path'])
                except Exception:
                    m = None
                if isinstance(m, dict):
                    hit = _opened.get(it['uid'])
                    if hit is None or hit[0] is not m:
                        hit = (m, _with_meta(it, m))
                        _opened[it['uid']] = hit
                    it = hit[1]
        out.append(it)
    return out


def _flatten(data, out, prefix=''):
    if isinstance(data, dict):
        for k, v in data.items():
            _flatten(v, out, '%s.%s' % (prefix, k) if prefix else str(k))
    elif isinstance(data, (list, tuple)):
        for v in data:
            _flatten(v, out, prefix)
    elif data is not None:
        out.append('%s: %s' % (prefix, ' '.join(str(data).split())))


def _desc_text(data):
    """The text of a _desc that search reads -> (text, cut): one line per value, 'dotted.key: value' (an item of a
    list under the key of the list, whitespace collapsed), at most DESC_TEXT_MAX characters. The lines of the link
    lists (connections, uses, ai_uses) come after cut: words skip them, so that an artifact is not found by what it
    links to (the graph shows that); the _desc: qualifiers read everything."""
    out, links = [], []
    if isinstance(data, dict):
        for k, v in data.items():
            _flatten(v, links if k in LINK_KEYS else out, str(k))
    else:
        _flatten(data, out)
    text = '\n'.join(out)
    cut = len(text)
    if links:
        text += ('\n' if text else '') + '\n'.join(links)
    return text[:DESC_TEXT_MAX], min(cut, DESC_TEXT_MAX)


def _desc_key(key):
    """A query key that names the _desc: '_desc' -> '', '_desc.<key>' -> '<key>'; any other key -> None."""
    if key == '_desc':
        return ''
    if key.startswith('_desc.') and len(key) > 6:
        return key[6:]
    return None


def _desc_values(text_l, key):
    """The values at a dotted key of a _desc (and under it), from its lower-cased text."""
    for line in text_l.split('\n'):
        k, sep, v = line.partition(': ')
        if sep and (k == key or k.startswith(key + '.')):
            yield v


def _desc_match(text_l, key, want):
    """The lower-cased text of a _desc against a wanted text. With a key: a value at that key (or under it) contains
    it; without: the text does, keys and values. With * or ?, a whole value matches the pattern instead."""
    if key:
        return any(fnmatch.fnmatchcase(v, want) if _wild(want) else want in v for v in _desc_values(text_l, key))
    if _wild(want):
        return any(fnmatch.fnmatchcase(line.partition(': ')[2], want) for line in text_l.split('\n'))
    return want in text_l


def _desc_snippet(t, w, pats=()):
    """Where a word is in the text of a _desc (before its link lists), in a value - never a key's name, never a key
    plain words skip (pats): '_desc.<key>: ...text...' ('' when it is not there)."""
    text, low, cut = t
    i = low.find(w, 0, cut)
    while i >= 0:
        ls = low.rfind('\n', 0, i) + 1
        le = low.find('\n', i)
        key, sep, val = text[ls:le if le >= 0 else len(text)].partition(': ')
        j = i - ls - len(key) - len(sep)            # where the word starts in the value (< 0: in the key)
        if j >= 0 and not (pats and _key_skipped(key, pats)):
            start = max(0, j - 40)
            return '_desc.%s: %s%s%s' % (key, '...' if start else '', val[start:j + len(w) + 60],
                                         '...' if j + len(w) + 60 < len(val) else '')
        i = low.find(w, i + 1, cut)
    return ''


def _desc_words(uid, t, pats, sig):
    """What plain words read in the text of a _desc (lower-cased): the values of its lines before the link lists -
    never the key names, never the keys skipped (pats) - kept per artifact while its text and the skip list are the
    same."""
    if not t:
        return ''
    low, cut = t[1], t[2]
    c = _desc_words_cache.get(uid)
    if c is not None and c[0] == sig and c[1] is low:
        return c[2]
    out = []
    for line in low[:cut].split('\n'):
        key, sep, val = line.partition(': ')
        if not sep or (pats and _key_skipped(key, pats)):
            continue
        out.append(val)
    words = '\n'.join(out)
    _desc_words_cache[uid] = (sig, low, words)
    return words


def parse_query(q):
    """The query text -> {'words', 'not_words', 'repos', 'cats', 'tags', 'not_tags', 'uids', 'after', 'before',
    'has', 'not_has', 'fields': [(key, value, negated)], 'aliases', 'desc': [(key in the _desc or '', value,
    negated)], 'desc_has': [(key in the _desc or '', negated)]}."""
    out = {'words': [], 'not_words': [], 'repos': [], 'cats': [], 'tags': [], 'not_tags': [], 'uids': [],
           'after': '', 'before': '', 'has': [], 'not_has': [], 'fields': [], 'aliases': [], 'desc': [],
           'desc_has': [], 'files': [], 'not_files': [], 'texts': [], 'not_texts': []}
    for tok in TOKEN_RE.findall(q or ''):
        neg = tok.startswith('-') and len(tok) > 1
        t = tok[1:] if neg else tok

        m = BRACES_RE.match(t)                             # {{{<cRef>}}}/<path> as pasted from a text: the cRef
        if m:
            t = m.group(1)

        if '::' in t and not t.startswith('"'):            # a cRef: category::artifact
            cat, art = t.split('::', 1)
            if cat:
                out['cats'].append(cat)
            # the artifact: its UID when the part after the last comma is one, else the whole alias (an alias may
            # hold commas, and spaces when quoted: cat::"a, b")
            art = art.strip()
            if len(art) >= 2 and art[0] == '"' and art[-1] == '"':
                art = art[1:-1].strip()
            if art:
                alias, uid = split_cmeta_name(art)
                if uid:
                    out['uids'].append(uid)
                else:
                    out['aliases'].append(alias.lower())
            continue

        m = USES_RE.match(t)                               # a cName: <alias>,<UID> - both must hold
        if m and ':' not in t and not t.startswith('"'):
            out['aliases'].append(m.group(1).strip().lower())
            out['uids'].append(m.group(2).lower())
            continue

        key, sep, value = t.partition(':')
        if sep and KEY_RE.match(key) and not t.startswith('"'):
            key = key.lower()
            value = value.strip()
            if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
                value = value[1:-1]
            if value == '':
                continue
            if key == 'repo':
                out['repos'].append(value)
            elif key in ('cat', 'category'):
                out['cats'].append(value)
            elif key == 'tag':
                out['not_tags' if neg else 'tags'].append(value.lower())
            elif key == 'uid':
                out['uids'].append(value.lower())
            elif key in ('after', 'since'):
                out['after'] = value
            elif key in ('before', 'until'):
                out['before'] = value
            elif key == 'has' and _desc_key(value.lower()) is not None:
                out['desc_has'].append((_desc_key(value.lower()), neg))
            elif key == 'has':
                out['not_has' if neg else 'has'].append(value)
            elif key == 'file':                        # a file by its name or path inside the artifact (a glob too)
                out['not_files' if neg else 'files'].append(value.lower())
            elif key == 'text':                        # a word (a part of one, a "phrase") in the files' texts
                out['not_texts' if neg else 'texts'].append(value.lower())
            elif _desc_key(key) is not None:
                out['desc'].append((_desc_key(key), value.lower(), neg))
            else:
                out['fields'].append((key, value.lower(), neg))
            continue

        word = t[1:-1] if len(t) >= 2 and t[0] == '"' and t[-1] == '"' else t
        word = word.lower().strip()
        if word:
            out['not_words' if neg else 'words'].append(word)
    return out


def _item_matches(it, pq, ui_repos, ui_cats, after, before, texts=None, skip=None, fx=None):
    """True when the catalog item holds everything the parsed query and the pickers ask for. texts: the text of
    every _desc by UID, (text, lower-cased, where its link lists start) - None when the _desc files have not been
    read (then words search the meta alone, and nothing passes a _desc qualifier). skip: (patterns, signature) of
    browse_search_skip_keys - the words then read the values of the _desc without those keys, as in the meta.
    fx: what the file index found for this search ({'words': {word: {uid: files}}, 'files': {pattern: ...},
    'texts': {word: ...}}) - a word then also matches an artifact whose files hold it; None: no file search."""
    if ui_repos and not _picked(it['repo'], it['repo_uid'], ui_repos):
        return False
    if ui_cats and not _picked(it['cat'], it['cat_uid'], ui_cats):
        return False
    if pq['repos'] and not any(_name_matches(it['repo'], it['repo_uid'], w) for w in pq['repos']):
        return False
    if pq['cats'] and not any(_name_matches(it['cat'], it['cat_uid'], w) for w in pq['cats']):
        return False
    if pq['uids'] and not any(it['uid'].startswith(u) for u in pq['uids']):
        return False
    if pq['aliases'] and not any(fnmatch.fnmatchcase(it['alias_l'], a) if _wild(a) else it['alias_l'] == a
                                 for a in pq['aliases']):
        return False
    tags = it['tags_l']
    for t in pq['tags']:
        if not any(fnmatch.fnmatchcase(x, t) for x in tags) if _wild(t) else t not in tags:
            return False
    for t in pq['not_tags']:
        if any(fnmatch.fnmatchcase(x, t) for x in tags) if _wild(t) else t in tags:
            return False
    if after or before:
        c = it['created']
        if not c or (after and c < after) or (before and c >= before):
            return False
    for k in pq['has']:
        if _dotted(it['meta'], k) is None:
            return False
    for k in pq['not_has']:
        if _dotted(it['meta'], k) is not None:
            return False
    for key, value, neg in pq['fields']:
        if _value_matches(_dotted(it['meta'], key), value) == neg:
            return False
    hay = it['hay']
    t = texts.get(it['uid']) if texts is not None else None
    tl, cut = (t[1], t[2]) if t else ('', 0)
    dw = _desc_words(it['uid'], t, skip[0], skip[1]) if skip is not None and t else None
    uid = it['uid']
    for w in pq['words']:
        if w not in hay and (w not in dw if dw is not None else tl.find(w, 0, cut) < 0) \
                and not (fx is not None and uid in fx['words'].get(w, ())):
            return False
    for w in pq['not_words']:
        if w in hay or (w in dw if dw is not None else tl.find(w, 0, cut) >= 0) \
                or (fx is not None and uid in fx['words'].get(w, ())):
            return False
    # file: and text: - the files alone (nothing passes them without the file index)
    for p in pq['files']:
        if fx is None or uid not in fx['files'].get(p, ()):
            return False
    for p in pq['not_files']:
        if fx is not None and uid in fx['files'].get(p, ()):
            return False
    for w in pq['texts']:
        if fx is None or uid not in fx['texts'].get(w, ()):
            return False
    for w in pq['not_texts']:
        if fx is not None and uid in fx['texts'].get(w, ()):
            return False
    if pq['desc'] or pq['desc_has']:
        if texts is None:
            return False
        for key, want, neg in pq['desc']:
            if (t is not None and _desc_match(tl, key, want)) == neg:
                return False
        for key, neg in pq['desc_has']:
            if (t is not None and (not key or any(True for _ in _desc_values(tl, key)))) == neg:
                return False
    return True


def _score(it, words):
    s = 0
    alias = it['alias_l']
    for w in words:
        if w == alias or w == it['uid']:
            s += 8
        elif w in alias:
            s += 4
        elif any(w in t for t in it['tags_l']):
            s += 2
        elif w in (it['name_l'] or ''):
            s += 2
        else:
            s += 1 if w in it['hay'] else 0.5         # elsewhere in the meta, or only in the _desc
    return s


def _snippet(it, words, texts=None):
    """Where the first word that is not in the alias was found: 'key: ...text...' from the meta, else
    '_desc.key: ...text...' from the _desc (or '')."""
    for w in words:
        if w in it['alias_l']:
            continue
        found = _meta_snippet(it, w)
        if not found and texts:
            t = texts.get(it['uid'])
            found = _desc_snippet(t, w, it.get('hay_skip') or ()) if t else ''
        if found:
            return found
    return ''


def _meta_snippet(it, w):
    """Where a word is in the meta: 'key: ...text...' (or '') - never in a key plain words skip (hay_skip)."""
    stack = [('', it['meta'])]
    pats = it.get('hay_skip') or []
    while stack:
        prefix, cur = stack.pop()
        if isinstance(cur, dict):
            for k, v in cur.items():
                stack.append(((prefix + '.' if prefix else '') + str(k), v))
        elif isinstance(cur, (list, tuple)):
            for v in cur:
                stack.append((prefix, v))
        elif pats and _key_skipped(prefix, pats):
            continue
        else:
            text = str(cur)
            i = text.lower().find(w)
            if i >= 0:
                start = max(0, i - 40)
                return '%s: %s%s%s' % (prefix, '...' if start else '', text[start:i + len(w) + 60],
                                       '...' if i + len(w) + 60 < len(text) else '')
    return ''


def _row(it, words=None, texts=None, fx=None, pq=None, held=()):
    """What the page shows of an item (no meta, no haystack). With the file search (fx): the files of the artifact
    that matched - 'files': [{'rel', 'kind': 'name' | 'text', 'best', 'snip'}], a few, ranked by how many of the
    words each holds (the words the artifact's own meta and _desc hold - held - aside: a file need not hold those);
    'best' = the file holds every other word: the reason the artifact was found (the page opens the artifact on it);
    the snippet of a text hit read from the file now (the words marked by the page)."""
    r = {'uid': it['uid'], 'alias': it['alias'], 'name': it['name'], 'cat': it['cat'], 'cat_uid': it['cat_uid'],
         'repo': it['repo'], 'created': _stamp(it['created_full']), 'updated': _stamp(it['updated_full']),
         'tags': it['tags'][:12], 'migrated_to': it['meta'].get('migrated_to') or ''}
    if words:
        r['snippet'] = _snippet(it, words, texts)
    if fx is not None and pq is not None:
        uid = it['uid']
        hits, seen = [], set()
        more = False

        def add(rel, kind, found, best=False):
            nonlocal more
            if not rel or rel in seen:
                return
            if len(hits) >= _fx.PER_ARTIFACT:
                more = True
                return
            seen.add(rel)
            h = {'rel': rel, 'kind': kind, 'words': found}
            if best:
                h['best'] = True
            hits.append(h)

        ws = [w for w in pq['words'] if w in fx['words']]
        if ws:
            need = [w for w in ws if w not in held]
            scope = need or ws
            # a file's rank: the words it holds - a whole word in its name above one in its text, either above a part
            # of a longer word
            count, score = {}, {}
            for w in scope:
                in_name, in_text = fx.get('exact', {}).get(w, ((), ()))
                for i in fx['words'][w].get(uid, ()):
                    count[i] = count.get(i, 0) + 1
                    score[i] = score.get(i, 0) + (3 if i in in_name else 2 if i in in_text else 1)
            ranked = sorted(score, key=lambda i: (-count[i], -score[i], fx['loc'][i][1].lower()))
            # the files that hold every word, when there are some: those alone (a file that holds one of the words
            # says little next to the one that holds them all)
            if len(scope) > 1 and ranked and count[ranked[0]] == len(scope):
                ranked = [i for i in ranked if count[i] == len(scope)]
            for i in ranked:
                found = [w for w in scope if i in fx['per'][w]]
                kind = 'name' if all(fx['per'][w][i] == 'n' for w in found) else 'text'
                add(fx['loc'][i][1], kind, found, best=bool(need) and count[i] == len(scope))
        for p in pq['files']:
            for rel, kind in fx['files'].get(p, {}).get(uid, []):
                if kind == 'more':
                    more = True
                else:
                    add(rel, 'name', [p], best=True)
        for w in pq['texts']:
            for rel, kind in fx['texts'].get(w, {}).get(uid, []):
                if kind == 'more':
                    more = True
                else:
                    add(rel, 'text', [w], best=not ws)
        snipped = False
        for h in hits:
            found = h.pop('words')
            # one snippet a row, of its first text hit: a file read now (on Windows the antivirus makes each read
            # cost several ms - a page of 50 rows reads 50 files at most)
            if h['kind'] == 'text' and it.get('path') and not snipped:
                snipped = True
                try:
                    h['snip'] = _fx.snippet(it['path'], h['rel'], found + [w for w in pq['words'] + pq['texts'] if w not in found])
                except Exception:
                    h['snip'] = ''
        if hits:
            r['files'] = hits
            if more:
                r['files_more'] = True
    return r


def _sort(items, sort, desc, words, boost=None):
    """The items in the order of one sort key or several ("created,updated": by created, then by updated; "-alias":
    names from the end): `desc` for the first key (what a reader clicked), each other key by its own direction.
    boost: {uid: 3 (a file named by every word as a whole word), 2 (a file's name or text holds every word as a whole
    word), 1 (every word, some inside longer ones)} - the file search: those artifacts first by relevance."""
    order = _sort_keys(sort) or ['updated']
    if order[0].lstrip('-') == 'relevance' and words:
        return sorted(items, key=lambda it: ((boost or {}).get(it['uid'], 0), _score(it, words),
                                             it['updated_full'] or it['created_full']), reverse=True)
    keys = {
        'alias': lambda it: it['alias_l'],
        'cat': lambda it: (it['cat'].lower(), it['alias_l']),
        'repo': lambda it: (it['repo'].lower(), it['cat'].lower(), it['alias_l']),
        'created': lambda it: (it['created_full'] or '', it['updated_full'] or ''),
        'updated': lambda it: it['updated_full'] or it['created_full'] or '',
        'uid': lambda it: it['uid'],
    }
    out = list(items)
    for n in range(len(order) - 1, -1, -1):              # the last key first: a stable sort keeps its order in ties
        k = order[n].lstrip('-')
        down = desc if n == 0 else _key_desc(order[n])
        if k == 'dated':
            # the names without a date first, A to Z (the routines run by hand), then the dated ones newest first;
            # turned around it is the same list from its end
            out = sorted((it for it in out if not _dated(it)), key=keys['alias']) + \
                sorted((it for it in out if _dated(it)), key=keys['alias'], reverse=True)
            if down:
                out.reverse()
        elif k in keys:
            out.sort(key=keys[k], reverse=down)
    return out


def _facets(items):
    repos, cats, tags, years, gens = Counter(), Counter(), Counter(), Counter(), Counter()
    for it in items:
        repos[it['repo'] or '(registry)'] += 1
        cats[it['cat']] += 1
        tags.update(it['tags'])
        years[it['created'][:4] or '(no date)'] += 1
        g = it['meta'].get('generator')
        gens[(g.get('method') if isinstance(g, dict) else None) or '(none)'] += 1
    return {'repo': repos.most_common(), 'cat': cats.most_common(), 'tag': tags.most_common(30),
            'year': sorted(years.items(), reverse=True), 'generator': gens.most_common()}


def _flag(value, default):
    """A switch from the query: '' or absent -> the default; 0, false, no, off -> False; anything else -> True."""
    if value is None or str(value).strip() == '':
        return default
    return str(value).strip().lower() not in ('0', 'false', 'no', 'off')


def _load(f):
    """A JSON or YAML file (the C YAML loader when there is one: thousands of _desc files are read)."""
    with open(f, encoding='utf-8') as fh:
        if f.endswith('.json'):
            return json.load(fh)
        import yaml
        return yaml.load(fh, Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader))


def _stays(wall, path, below=None):
    """Whether a path of an artifact stays in the artifact's repository (wall: that repository's folder, None for no
    wall): every folder from the repository - or from `below`, a folder asked about already - down to the path is
    looked at (cmeta.utils.files.stays_in_repo)."""
    return _stays_in_repo is None or _stays_in_repo(wall, path, below=below)


def _desc_file(path, wall=None):
    """The _desc file of an artifact folder and its stat: (file, stat) or ('', None). A _desc that is a link leaving
    the artifact's repository (wall: that repository's folder) is another place's file, not this artifact's
    description, and is not followed: (file, None). One lstat in the place of the stat for a file that is no link."""
    for fn in ('_desc.json', '_desc.yaml'):
        f = os.path.join(path, fn)
        try:
            if _is_link is None:
                return f, os.stat(f)
            st = os.lstat(f)
            if _is_link(st=st):
                if not _stays_in_repo(wall, f, st=st):
                    return f, None
                st = os.stat(f)
            return f, st
        except OSError:
            continue
    return '', None


def _sealed_desc(path):
    """The _desc of an artifact of a protected repository whose key this call holds, when it lies there as a sealed
    file: (data, file name, size), opened in memory and kept nowhere. None in every other case - the plain file of any
    other artifact, no key, an engine from before protected repositories."""
    try:
        from cmeta import protected as _pr
    except ImportError:
        return None
    if not _pr.keys() or not _pr.rows():
        return None
    row = _pr.row_of(path)
    if row is None or not _pr.key_of(row):                  # (none in a folder that is not as the home registered it)
        return None
    for fn in ('_desc.json', '_desc.yaml'):
        f = os.path.join(path, fn)
        if not os.path.lexists(f) and _pr.isfile(f):
            try:
                data, size = _pr.load(f), _pr.getsize(f)
            except Exception as e:
                return {'_error': '%s: %s' % (type(e).__name__, e)}, fn, 0
            return (data if isinstance(data, dict) else {'_value': data}), fn, size
    return None


def _read_desc(path, wall=None):
    """The _desc of an artifact folder, cached by mtime: (data, file name, size) or (None, '', 0). A _desc that is a
    link leaving the artifact's repository is not read: its data says so (_error), as for a file that does not parse.
    The sealed _desc of a protected repository is read for a call that holds its key, and not cached."""
    sealed = _sealed_desc(path)
    if sealed is not None:
        return sealed
    f, st = _desc_file(path, wall)
    if not f:
        return None, '', 0
    fn = os.path.basename(f)
    if st is None:
        return {'_error': '%s is a link that leaves its repository: not followed, not read' % fn}, fn, 0
    hit = _desc_cache.get(f)
    if hit and hit[0] == st.st_mtime:
        return hit[1], fn, st.st_size
    try:
        data = _load(f)
    except Exception as e:
        data = {'_error': '%s: %s' % (type(e).__name__, e)}
    if not isinstance(data, dict):
        data = {'_value': data}
    _desc_cache[f] = (st.st_mtime, data)
    return data, fn, st.st_size


# The _desc texts of the protected repositories a call holds the key of (cmeta/protected.py):
# opened in memory by the call's own thread, kept here per repository and key for two minutes - served only to a call
# that holds that key (the index of every viewer and its file on disk never see them)
_protected_kept = {}


def _protected_read(items):
    """What the _desc of each artifact of the protected repositories this call holds the key of says: ({UID: its text
    as the index keeps it}, {UID: (connections, uses, ai_uses) as declared, unresolved}, the UIDs of their artifacts
    among the items handed in) - None without such keys."""
    try:
        from cmeta import protected as _pr
    except ImportError:
        return None
    k = _pr.keys()
    if not k or not _pr.rows():
        return None
    by_repo = {}
    for it in items:
        r = _pr.row_of(it['path'])
        if r is not None and _pr.key_of(r):                 # (none in a folder that is not as the home registered it)
            by_repo.setdefault(r['uid'], []).append(it)
    out, raw, mine = {}, {}, set()
    for ruid, its in by_repo.items():
        mine.update(it['uid'] for it in its)
        ck = (ruid, _pr.fingerprint(k[ruid]))
        hit = _protected_kept.get(ck)
        if hit is not None and time.monotonic() - hit[0] < 120 and hit[2] == len(its):
            out.update(hit[1])
            raw.update(hit[3])
            continue
        texts, links = {}, {}
        for it in its:
            for fn in ('_desc.json', '_desc.yaml'):
                f = os.path.join(it['path'], fn)
                if _pr.isfile(f):
                    try:
                        data = _pr.load(f)
                    except Exception:
                        data = None
                    text, cut = _desc_text(data) if data is not None else ('', 0)
                    texts[it['uid']] = (text, text.lower(), cut)
                    if isinstance(data, dict):
                        links[it['uid']] = ([_parse_cref(c) for c in _connections(data, None)], _uses_refs(data),
                                            _ai_uses_refs(data))
                    break
        _protected_kept[ck] = (time.monotonic(), texts, len(its), links)
        out.update(texts)
        raw.update(links)
    return out, raw, mine


def _protected_texts(items):
    r = _protected_read(items)
    return r[0] if r else None


def _protected_links(items, by_uid, by_key):
    """What the artifacts of the opened protected repositories connect to, use and read (their _desc, and the
    connections of their whole meta), resolved to the catalog as the connection index does it: {'out', 'uses', 'ai':
    {UID: [UIDs]}} - None when the call opened none, or they declare nothing. Only for the items handed in (what this
    call sees)."""
    r = _protected_read(items)
    if not r or not r[2]:
        return None
    raw, mine = r[1], r[2]
    out, uses, ai = {}, {}, {}
    for it in items:
        src = it['uid']
        if src not in mine:
            continue
        conns, us, ais = raw.get(src) or ((), (), ())
        legacy = [_parse_cref(c) for c in _connections(None, it['meta'])]
        o, u, a = [], [], []
        for ref in list(conns) + legacy:
            t = _resolve(ref, by_uid, by_key)
            if t and t != src and t not in o:
                o.append(t)
        for c, al, uid in us:
            t = _resolve((c, '', al, uid), by_uid, by_key)
            if t and t != src and t not in u:
                u.append(t)
        for ref in ais:
            t = _resolve(ref, by_uid, by_key)
            if t and t != src and t not in a:
                a.append(t)
        if o:
            out[src] = o
        if u:
            uses[src] = u
        if a:
            ai[src] = a
    return {'out': out, 'uses': uses, 'ai': ai} if (out or uses or ai) else None


def _with_protected_links(out, uses, ai, adj, inn, extra):
    """The connection index as this call sees it: copies of its tables with what _protected_links() found added (the
    tables of every viewer are not touched). -> (out, uses, ai, adj, inn)"""
    out, uses, ai, adj, inn = dict(out), dict(uses), dict(ai), dict(adj), dict(inn)
    own = (set(), set())

    def add(table, mine, key, value):
        if key not in mine:
            table[key] = set(table.get(key, ()))
            mine.add(key)
        table[key].add(value)

    for kind, table in (('out', out), ('uses', uses), ('ai', ai)):
        for src, targets in extra[kind].items():
            now = list(table.get(src, ()))
            for t in targets:
                if t not in now:
                    now.append(t)
                add(inn, own[0], t, src)
                add(adj, own[1], t, src)
                add(adj, own[1], src, t)
            table[src] = now
    return out, uses, ai, adj, inn


def _prw():
    """The reader of protected repositories: cmeta.protected, else os / builtins."""
    try:
        from cmeta import protected
        return protected
    except ImportError:
        import types
        return types.SimpleNamespace(walk=os.walk, stat=os.stat, isfile=os.path.isfile, getsize=os.path.getsize, open=open)


def _category_fits(it, cat_alias, cat_uid):
    """Whether a catalogue item is of the category a cRef names. An artifact's UID is unique only with its
    category's: a category named by its UID (<category UID>::<artifact UID>, or alias,UID) must be the item's own; a
    category named by its alias alone does not stop a UID that is there (a renamed category keeps old references)."""
    want = (cat_uid or (cat_alias if UID_RE.match(cat_alias or '') else '')).strip().lower()
    return not want or it['cat_uid'].lower() == want


def _cref_uid(cref):
    """The artifact of a cRef like 'cat,UID::alias,UID' -> (its UID or '', its alias or '')."""
    _cat, _cat_uid, alias, uid = _parse_cref(cref)
    return uid, alias


def _parse_cref(cref):
    """'cat,UID::alias,UID' (or 'cat::alias', 'alias,UID', a bare alias or UID) -> (cat, cat UID, alias, UID);
    the UIDs lower-cased, '' for what is missing."""
    s = str(cref or '').strip()
    left, sep, right = s.partition('::')
    if not sep:
        left, right = '', s

    # each side: the part after its last comma is the UID only when it is one - an alias may hold commas
    cat, cat_uid = split_cmeta_name(left)
    alias, uid = split_cmeta_name(right)
    return cat, cat_uid, alias, uid


def _connections(desc, meta):
    """The cRefs an artifact connects to: _desc connections (or legacy meta connections)."""
    out = []
    for src in ((desc or {}).get('connections'), (meta or {}).get('connections')):
        if isinstance(src, list):
            out.extend(str(x) for x in src if x)
    return out


def _uses_refs(desc):
    """What an artifact runs, from the `uses:` list of its _desc: [(category, alias, UID)]. An entry mixes one
    reference (the value shaped <alias>,<UID>) with parameters: `- task: setup,a2f9b61079ce4333`."""
    out = []
    for entry in (desc or {}).get('uses') or []:
        if isinstance(entry, dict):
            for k, v in entry.items():
                m = USES_RE.match(v.strip()) if isinstance(v, str) else None
                if m:
                    out.append((str(k).strip(), m.group(1).strip(), m.group(2).lower()))
    return out


def _ai_uses_refs(desc):
    """Whose memory and skills an artifact's AI sessions read, from the `ai_uses:` list of its _desc - the directed
    counterpart of `connections`, in the spirit of `uses`: parsed cRefs. An entry is a cRef string
    "category,UID::artifact,UID" or a dict with "cref"."""
    out = []
    for entry in (desc or {}).get('ai_uses') or []:
        c = entry.get('cref') if isinstance(entry, dict) else entry
        if isinstance(c, str) and '::' in c:
            out.append(_parse_cref(c))
    return out


def _ai_template(it):
    """An artifact's declaration as an AI-context template - `template: ai_uses: {alias, title, sort}` in its meta,
    the short names -ai takes - or None."""
    t = (it.get('meta') or {}).get('template')
    d = t.get('ai_uses') if isinstance(t, dict) else None
    return d if isinstance(d, dict) and str(d.get('alias') or '').strip() else None


def _is_registry(it):
    """Whether a catalog item is the registry record of a repository - an artifact of the category repo. Its folder
    is the whole repository, so it is never served as an ordinary artifact to a request that may not read
    everything (see _visible and _registry_open)."""
    return it.get('cat') == 'repo'


def _scoped(repos):
    """Whether the request this page serves has a scope that hides something: hidden repositories or a clearance
    (the engine's Repos.scoped; an engine from before the sensitivity labels has hidden repositories only)."""
    scoped = getattr(repos, 'scoped', None)
    return bool(getattr(repos, 'hidden_repos', ())) if scoped is None else bool(scoped)


def _protected_refused(alias, uid=None, sealed=False):
    """Why this page writes nothing into a repository: it is protected (cmeta/protected.py). The page writes plain
    files - a file saved there would lie in clear beside the sealed one, and readers would go on getting the sealed
    text. Whatever the grant and whether or not the call holds the key; '' for any other repository. A UID decides
    when there is one, else the alias. sealed: asked for what the engine itself writes there, sealed (a word about a
    value) - then a call that holds the key is not refused."""
    try:
        from cmeta import protected as _pr
    except ImportError:
        return ''
    u, a = str(uid or '').strip().lower(), str(alias or '').strip().lower()
    for r in _pr.rows():
        # (the UID that the folder's file names, or the one that the home registered the folder with - the one an
        # index record carries: a line "artifact:" that somebody changed does not make the page write there)
        if (u in (r['uid'], r.get('registered'))) if u else (bool(a) and str(r.get('alias') or '').lower() == a):
            if sealed:
                return '' if _pr.key_of(r) else 'a protected repository, and it is locked here: unlock it first'
            return 'a protected repository: this page writes plain files, and nothing in clear goes there - change it ' \
                   'on a machine that holds its key'
    return ''


def _write_scope_refused(repos, alias, uid=None, sealed=False):
    """Why the engine's scope of the request does not let it write into a repository (write_repos, a repository
    hidden from it), or '' - the page's own grant (browse_edit) is asked beside it. An engine from before the write
    scope: ''. A protected repository is refused first (_protected_refused): every action of the page that writes -
    save, a new file or folder, delete, a new artifact, move, rename, put back - asks here."""
    why = _protected_refused(alias, uid, sealed)
    if why:
        return why
    refused = getattr(repos, 'write_refused', None)
    return (refused(alias or None, uid or None) or '') if refused else ''



def _resolve(ref, by_uid, by_key):
    """A parsed reference (cat, cat UID, alias, UID) -> the UID of a catalog artifact, or ''. The UID decides when
    there is one; a reference by alias alone needs its category."""
    cat, cat_uid, alias, uid = ref
    if uid:
        return uid if uid in by_uid else ''
    if alias and (cat or cat_uid):
        a = alias.lower()
        return by_key.get((cat_uid, a)) or by_key.get((cat.lower(), a)) or ''
    return ''


def _links_raw(path, fresh=None, wall=None):
    """What the _desc of an artifact folder declares, unresolved: (its file or '', connections as parsed cRefs,
    uses, ai_uses, (its text, where its link lists start)). Cached by the file's mtime and size, so a rebuild of the
    index re-reads only the _desc files that changed; fresh (a list) collects the files that were read now. A _desc
    that is a link leaving the artifact's repository (wall) declares nothing here: it is not read."""
    f, st = _desc_file(path, wall)
    if not f or st is None:
        return '', [], [], [], None
    key = (st.st_mtime, st.st_size)
    hit = _links_cache.get(f)
    if hit and hit[0] == key:
        return f, hit[1], hit[2], hit[3], hit[4]
    try:
        data = _load(f)
    except Exception:
        data = None
    doc = _desc_text(data) if data is not None else ('', 0)
    if not isinstance(data, dict):
        data = {}
    conns = [_parse_cref(c) for c in _connections(data, None)]
    uses = _uses_refs(data)
    ai = _ai_uses_refs(data)
    _links_cache[f] = (key, conns, uses, ai, doc)
    if fresh is not None:
        fresh.append(f)
    return f, conns, uses, ai, doc


# ---------------------------------------------------------------------- the cache artifact (cache::cserver--browse)
def _cache_load():
    """What the cache artifact holds, into _links_cache: once per process and cache folder. Entries are checked
    against each file's mtime and size when they are used, so a stale entry is simply read again."""
    d = _disk['dir']
    if not d or _disk['loaded'] == d:
        return
    t0 = time.monotonic()
    _disk['loaded'] = d
    try:
        os.remove(os.path.join(d, CACHE_FILE_BEFORE))          # the pickle of before: never read again, not kept
    except OSError:
        pass
    try:
        with open(os.path.join(d, CACHE_FILE), encoding='utf-8') as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data.get('format') == CACHE_FORMAT and isinstance(data.get('files'), dict):
            kept = set()
            for f, entry in data['files'].items():
                entry = _cache_entry(entry)
                if entry is not None:
                    _links_cache.setdefault(f, entry)
                    kept.add(f)
            _disk['files'] = frozenset(kept)
    except FileNotFoundError:
        pass
    except Exception as e:                       # unreadable: read the files again
        _disk['error'] = 'the cache could not be read (%s: %s); the _desc files were read again' % (
            type(e).__name__, e)
    _disk['load_ms'] = int((time.monotonic() - t0) * 1000)


def _cache_entry(entry):
    """An entry of the cache file as _links_cache holds it - ((mtime, size), connections, uses, ai_uses, (text, where
    its link lists start)) - or None when it is not shaped so. What a file holds is data to check, whoever wrote
    it: numbers, texts and lists of texts, nothing else."""
    def refs(rows, n):
        if not isinstance(rows, list):
            raise ValueError
        for row in rows:
            if not (isinstance(row, list) and len(row) == n and all(isinstance(x, str) for x in row)):
                raise ValueError
        return [tuple(row) for row in rows]

    try:
        key, conns, uses, ai, doc = entry
        if not (isinstance(key, list) and len(key) == 2 and all(type(x) in (int, float) for x in key)):
            return None
        if not (isinstance(doc, list) and len(doc) == 2 and isinstance(doc[0], str) and type(doc[1]) is int):
            return None
        return (tuple(key), refs(conns, 4), refs(uses, 3), refs(ai, 4), (doc[0], doc[1]))
    except (TypeError, ValueError):
        return None


def _cache_save(files):
    """Write what the _desc files of the catalog declare into the cache artifact, when it changed: atomically, so
    another server process never reads half a file. A cache folder removed meanwhile is left alone (the next
    request asks for the artifact again, which creates it properly)."""
    d = _disk['dir']
    if not d:
        return
    if not os.path.isdir(d):
        _disk['dir'] = ''
        return
    keep = {f: _links_cache[f] for f in files if f in _links_cache}
    tmp = os.path.join(d, '%s.tmp-%d-%d' % (CACHE_FILE, os.getpid(), threading.get_ident()))
    try:
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump({'format': CACHE_FORMAT, 'files': keep,
                       'written': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}, fh, separators=(',', ':'))
        for attempt in range(10):               # Windows: another process may be reading it right now
            try:
                os.replace(tmp, os.path.join(d, CACHE_FILE))
                break
            except PermissionError:
                time.sleep(0.05)
        else:
            raise PermissionError('the cache file stayed locked')
        try:
            os.remove(os.path.join(d, CACHE_FILE_BEFORE))      # the pickle of before: never read again, not kept
        except OSError:
            pass
        _disk['files'] = frozenset(keep)
        _disk['saved'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        _disk['error'] = ''
    except Exception as e:
        _disk['error'] = 'the cache could not be written (%s: %s)' % (type(e).__name__, e)
        try:
            os.remove(tmp)
        except OSError:
            pass


def _conn_compute(items, by_uid, by_key, trusted=None):
    """The connection index of the catalog items: out (connections, as declared), uses (what each runs), ai (whose
    memory each reads: `ai_uses`), inn (who connects to, uses or reads each), adj (every neighbour, either way),
    text (the text of each _desc, lower-cased, and where its link lists start), files (every _desc read), desc_of
    (the _desc file of each artifact, '' for none), reread (how many were read now, the rest came from the cache)
    and trusted (how many files were not looked at). `trusted`: the UIDs whose _desc file is taken as it was at
    the last build (what _links_cache holds for the file desc_of names - no stat, no read: the artifacts of the
    categories the index change did not touch); None: every file is looked at."""
    counter = itertools.count(1)
    fresh = []
    known = _conn['desc_of'] if trusted else {}
    known_days = (_conn.get('days') or {}) if trusted else {}
    days = {}                                    # UID -> the days of its dated records (ck/<YYYYMMDD>...), ascending
    kept = [0]

    def read(it):
        if trusted and it['uid'] in trusted:
            f = known.get(it['uid'])
            hit = _links_cache.get(f) if f else None
            if f == '' or hit is not None:
                kept[0] += 1
                _conn['done'] = next(counter)
                if known_days.get(it['uid']):
                    days[it['uid']] = known_days[it['uid']]
                return (f, hit[1], hit[2], hit[3], hit[4]) if hit is not None else ('', [], [], [], None)
        try:
            d = _days_of(it['path'], it.get('wall')) if it.get('path') else ()
        except Exception:
            d = ()
        if d:
            days[it['uid']] = d
        try:
            r = _links_raw(it['path'], fresh, it.get('wall'))
        except Exception:
            r = ('', [], [], [], None)
        _conn['done'] = next(counter)
        return r

    with ThreadPoolExecutor(max_workers=16) as ex:
        raw = list(ex.map(read, items))
    out, uses, ai, inn, adj, texts, files, desc_of = {}, {}, {}, {}, {}, {}, [], {}
    n_links = n_uses = n_ai = 0
    for it, (f, conns, us, ais, doc) in zip(items, raw):
        src = it['uid']
        desc_of[src] = f
        if f:
            text, cut = doc or ('', 0)
            files.append(f)
            texts[src] = (text, text.lower(), cut)
        legacy = [_parse_cref(c) for c in _connections(None, it['meta'])]
        o, u, a = [], [], []
        for ref in conns + legacy:
            t = _resolve(ref, by_uid, by_key)
            if t and t != src and t not in o:
                o.append(t)
        for c, al, uid in us:
            t = _resolve((c, '', al, uid), by_uid, by_key)
            if t and t != src and t not in u:
                u.append(t)
        for ref in ais:
            t = _resolve(ref, by_uid, by_key)
            if t and t != src and t not in a:
                a.append(t)
        if o:
            out[src] = o
            n_links += len(o)
        if u:
            uses[src] = u
            n_uses += len(u)
        if a:
            ai[src] = a
            n_ai += len(a)
        for t in o + u + a:
            inn.setdefault(t, set()).add(src)
            adj.setdefault(t, set()).add(src)
            adj.setdefault(src, set()).add(t)
    return {'out': out, 'uses': uses, 'ai': ai, 'inn': inn, 'adj': adj, 'links': n_links, 'uses_n': n_uses,
            'ai_n': n_ai, 'text': texts, 'files': files, 'desc_of': desc_of, 'reread': len(fresh),
            'trusted': kept[0], 'days': days}


def _conn_run():
    """The background build of the connection index; it runs again while the catalog changed or a reload asked
    for a newer one during the build. The first build of a process starts from the cache artifact; a build that
    read anything new, or found files gone, writes it back. After a change of the index the build looks only at
    the _desc files of the categories read again (the answer that waits for it comes soon), then goes on with
    every file in the background, so a _desc edited elsewhere is found as before."""
    every = False
    while True:
        with _lock:
            items, by_uid, by_key, stamp = (_catalog['items'], _catalog['by_uid'], _catalog['by_key'],
                                            _catalog['stamp'])
            dirty = _catalog['dirty']
            _catalog['dirty'] = set()
        with _conn_lock:
            want = _conn['want']
            every = every or _conn['all'] or not _conn['ready'] or dirty is None
            _conn['all'] = False
            _conn.update(done=0, total=len(items))
        trusted = None if every else {it['uid'] for it in items if it['cat'] not in dirty}
        t0 = time.monotonic()
        try:
            _cache_load()
            res, err = _conn_compute(items, by_uid, by_key, trusted), ''
            if res['reread'] or frozenset(res['files']) != _disk['files']:
                _cache_save(res['files'])
            res.pop('files')
        except Exception as e:
            res, err = None, '%s: %s' % (type(e).__name__, e)
            with _lock:
                _catalog['dirty'] = None             # the next build looks at every file
        with _conn_lock:
            if res is not None:
                _conn.update(res)
                _conn.update(ready=True, stamp=stamp, want_built=want, t=time.monotonic(),
                             ms=int((time.monotonic() - t0) * 1000),
                             built=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            _conn['error'] = err
            if res is None or (_conn['want'] == want and _catalog['stamp'] == stamp and not res['trusted']):
                _conn['building'] = False
                return
            # files were trusted: once more with every one, in the background (nobody waits: the index is ready)
            every = bool(res['trusted'])


def _conn_request(force=False):
    """Start a build of the connection index when the catalog changed, when the last build is older than
    REFRESH_AFTER (it re-reads only the _desc files that changed), or on force (a reload) - unless one runs; a
    running build picks the request up when it ends. Returns the building thread (None when none runs)."""
    with _conn_lock:
        if force:
            _conn['want'] += 1
        due = _conn['ready'] and time.monotonic() - _conn.get('t', 0) > REFRESH_AFTER
        if (force or due or _conn['stamp'] != _catalog['stamp']) and not _conn['building']:
            if force or due:
                _conn['all'] = True                  # every _desc looked at: a reload, the routine refresh
            _conn['building'] = True
            t = threading.Thread(target=_conn_run, name='cserver.browse connection index', daemon=True)
            _conn['thread'] = t
            t.start()
        return _conn['thread'] if _conn['building'] else None


def _conn_behind():
    """True when an answer should wait for the build that runs: there is no index yet, the index changed since the
    last build (new or removed artifacts), or a reload asked for one. A routine refresh is not waited for."""
    return (not _conn['ready'] or _conn['stamp'] != _catalog['stamp']
            or _conn['want'] != _conn.get('want_built', 0))


def _conn_status():
    return {'ready': _conn['ready'], 'building': _conn['building'], 'done': _conn['done'], 'total': _conn['total'],
            'ms': _conn['ms'], 'built': _conn['built'], 'error': _conn['error'], 'links': _conn['links'],
            'uses': _conn['uses_n'], 'ai_uses': _conn.get('ai_n', 0), 'descs': len(_conn['text']),
            'reread': _conn['reread'], 'trusted': _conn.get('trusted', 0), 'dated': len(_conn.get('days') or {}),
            'stale': bool(_conn['ready'] and _conn['stamp'] != _catalog['stamp']),
            'cache': {'artifact': 'cache::' + CACHE_ALIAS if _disk['dir'] else '', 'load_ms': _disk['load_ms'],
                      'saved': _disk['saved'], 'error': _disk['error']}}


def _fair_sample(uids, items, layer, deg, gdeg, rank, cap):
    """At most cap of the uids, taken layer by layer (the hops from a focus; 0 = the results, 1 = what was added),
    and within a layer round-robin across categories - the best connected first in each - so that one large
    category cannot take the whole budget and leave the others looking empty."""
    layers = {}
    for u in uids:
        layers.setdefault(layer.get(u, 0), []).append(u)
    picked = []
    for d in sorted(layers):
        by_cat = {}
        for u in layers[d]:
            by_cat.setdefault(items[u]['cat'], []).append(u)
        for c in by_cat:
            by_cat[c].sort(key=lambda u: (-deg.get(u, 0), -gdeg.get(u, 0), rank.get(u, 0)))
        order = sorted(by_cat, key=lambda c: (-deg.get(by_cat[c][0], 0), -len(by_cat[c]), c))
        i = 0
        while len(picked) < cap:
            took = False
            for c in order:
                if i < len(by_cat[c]):
                    picked.append(by_cat[c][i])
                    took = True
                    if len(picked) >= cap:
                        break
            if not took:
                break
            i += 1
        if len(picked) >= cap:
            break
    return picked


def _secret_dir(name):
    """A folder the file browser never enters: a dot-folder or one named like a key store."""
    return name.startswith('.') or bool(SECRET_DIR_RE.search(name)) or name in ('__pycache__', 'node_modules')


def _secret_file(name):
    """A file the file browser never lists or shows: a dot-file or one that looks like key material."""
    return name.startswith('.') or bool(SECRET_FILE_RE.search(name))


def _file_kind(name):
    ext = os.path.splitext(name)[1].lower()
    if ext in TEXT_EXT or name in META_FILES or name.upper().startswith('README'):
        return 'text'
    return 'binary' if ext in BINARY_MIME else 'other'


# ---------------------------------------------------------------------- the editor
def _text_name(name):
    """A file the editor may create, by its name: a text extension, no extension, a meta file, a README."""
    ext = os.path.splitext(name)[1].lower()
    return ext == '' or ext in TEXT_EXT or name in META_FILES or name.upper().startswith('README')


def _fingerprint(raw):
    """What the editor gets with a file's text and hands back with its edit: a file changed meanwhile is not
    overwritten."""
    return hashlib.sha256(raw).hexdigest()[:24]


def _yaml_error(e):
    mark = getattr(e, 'problem_mark', None)
    where = ' at line %d' % (mark.line + 1) if mark is not None else ''
    return '%s%s' % (getattr(e, 'problem', None) or str(e).split('\n')[0], where)


def _check_edit(name, text, it):
    """The checks of a saved file, by its name: YAML and JSON must parse, a _cmeta and a _desc must be mappings,
    and a _cmeta keeps the artifact's identity - its UID, its alias (a rename is a move) and its category - with
    tags as a list of words. Returns ('', the parsed data or None) or (why not, None)."""
    low = name.lower()
    ext = os.path.splitext(low)[1]
    data = None
    if ext in ('.yaml', '.yml'):
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as e:
            return 'not valid YAML: %s' % _yaml_error(e), None
    elif ext == '.json':
        try:
            data = json.loads(text)
        except ValueError as e:
            return 'not valid JSON: %s' % e, None
    if low in META_FILES and not (data is None and low.startswith('_desc.')) and not isinstance(data, dict):
        return '%s must be a mapping (key: value lines)' % name, None
    if low.startswith('_cmeta.'):
        # UID or alias,UID - an alias may hold commas, so the UID is the part after the last comma
        a_alias, a_uid = split_cmeta_name(data.get('artifact'))
        if a_uid != it['uid']:
            return 'artifact must keep the UID %s: it is the identity of the artifact' % it['uid'], None
        if a_alias and a_alias != it['alias']:
            return 'the alias must stay %s: a rename is a move (cx %s move)' % (it['alias'], it['cat']), None

        # the category as the index reads it: its UID, and its alias when one is given (else the artifact drops out)
        c_alias, c_uid = split_cmeta_name(data.get('category'))
        if c_uid != it['cat_uid'].lower() or (c_alias and c_alias != it['cat']):
            return 'category must stay %s,%s' % (it['cat'], it['cat_uid']), None
        tags = data.get('tags')
        if tags is not None and not (isinstance(tags, list) and all(isinstance(t, str) for t in tags)):
            return 'tags must be a list of words', None
    return '', data


# ---------------------------------------------------------------------- open a folder on this machine
def _find_far(cfg):
    """Far Manager (far2l on macOS and Linux): browse_far in the config, CMETA_FAR, PATH, its usual folders on
    Windows. A .bat / .cmd wrapper on PATH comes last: cmd re-parses its arguments. -> (program, is a wrapper)."""
    for cand in (cfg.get('browse_far'), os.environ.get('CMETA_FAR')):
        cand = str(cand or '').strip()
        if cand:
            found = cand if os.path.isfile(cand) else shutil.which(cand)
            if found:
                return found, os.path.splitext(found)[1].lower() in ('.bat', '.cmd')
    wrapper = ''
    for name in ('far2l', 'far'):
        found = shutil.which(name)
        if found and os.path.splitext(found)[1].lower() in ('.bat', '.cmd'):
            wrapper = wrapper or found
        elif found:
            return found, False
    if os.name == 'nt':
        for d in WIN_FAR_DIRS:
            f = os.path.join(d, 'Far.exe')
            if os.path.isfile(f):
                return f, False
    else:
        # a server started by a service or over ssh may have no Homebrew or /usr/local on its PATH
        for d in POSIX_FAR_DIRS:
            f = os.path.join(d, 'far2l')
            if os.path.isfile(f) and os.access(f, os.X_OK):
                return f, False
    return wrapper, bool(wrapper)


class _TerminalScript(str):
    """The last word of a command that runs in Terminal.app: a .command file that _launch writes when the command
    really runs (a dry run writes nothing). As text it says what the file runs."""
    def __new__(cls, command):
        obj = super().__new__(cls, '<a .command file that runs: %s>' % command)
        obj.command = command
        return obj


def _far2l_gui(far):
    """True when far2l has its window backend beside it (far2l-wx: <prefix>/lib/far2l/far2l_gui.so): started with
    no terminal, it then opens a window of its own."""
    prefix = os.path.dirname(os.path.dirname(os.path.realpath(far)))
    return os.path.isfile(os.path.join(prefix, 'lib', 'far2l', 'far2l_gui.so'))


def _far_posix(far, target, term):
    """far2l on Linux or macOS, at target (a folder, or a file: its folder with the cursor on it) -> (argv, error).
    far2l draws in a terminal: macOS - a Terminal window (a .command file: no Apple Events, so no permission to ask
    for); Linux - its own window when it has one (far2l-wx), else the first terminal found."""
    run = [far, '-cd', target]
    if sys.platform == 'darwin':
        folder = target if os.path.isdir(target) else os.path.dirname(target)
        command = 'cd %s && exec %s' % (shlex.quote(folder), ' '.join(shlex.quote(a) for a in run))
        return ['open', '-a', term or 'Terminal', _TerminalScript(command)], ''
    if _far2l_gui(far):
        return run, ''
    for name, _flag in ([(term, None)] if term else []) + list(LINUX_TERMINALS):
        exe = shutil.which(name)
        if exe:
            return [exe] + TERMINAL_RUN.get(os.path.basename(exe), ['-e']) + run, ''
    return None, 'far2l needs a terminal to draw in, and none was found: set browse_terminal in the cserver config'


def _desktop():
    """True when programs started here can show a window: always on Windows and macOS; on Linux, a display."""
    return os.name == 'nt' or sys.platform == 'darwin' or bool(os.environ.get('DISPLAY') or
                                                               os.environ.get('WAYLAND_DISPLAY'))


def _open_cmd(what, path, cfg, file=None):
    """The command that opens path in the file manager, a shell or Far -> (argv, error). The folder is also the
    working directory of the program, so a program that takes no folder argument still starts there. file: a file
    inside path the window opens on (2026-11-12, a file the search found) - Far with its cursor on it, Explorer and
    Finder with it selected; path is then the file's folder."""
    if not _desktop():
        return None, 'this server has no desktop to open a window on (no DISPLAY)'
    term = str(cfg.get('browse_terminal') or os.environ.get('CMETA_TERMINAL') or '').strip()
    if what == 'far':
        far, wrapper = _find_far(cfg)
        if not far:
            return None, ('Far Manager was not found: put it on PATH, or set browse_far in the cserver config '
                          '(far2l on macOS and Linux)')
        # Far given a file opens its folder with the cursor on it; a wrapper starts in the folder, without arguments
        if wrapper:
            return [far], ''
        if os.name == 'nt':
            return [far, file or path], ''
        return _far_posix(far, file or path, term)
    if os.name == 'nt':
        if what == 'folder':
            return (['explorer', '/select,', file] if file else ['explorer', path]), ''
        return [term or os.environ.get('COMSPEC') or 'cmd.exe'], ''
    if sys.platform == 'darwin':
        if what == 'folder':
            return (['open', '-R', file] if file else ['open', path]), ''
        return ['open', '-a', term or 'Terminal', path], ''
    if what == 'folder':
        x = shutil.which('xdg-open') or shutil.which('gio')
        if not x:
            return None, 'no file manager found (xdg-open or gio)'
        return ([x, 'open', path] if os.path.basename(x) == 'gio' else [x, path]), ''
    for name, flag in ([(term, None)] if term else []) + list(LINUX_TERMINALS):
        exe = shutil.which(name)
        if exe:
            return ([exe, flag + path] if flag else [exe]), ''
    return None, 'no terminal found: set browse_terminal in the cserver config'


def _launch(argv, cwd):
    """Start a program in cwd and do not wait: a console of its own on Windows (cmd and Far draw there), a session
    of its own elsewhere, so it outlives the server and never shares its input and output."""
    if os.name == 'nt':
        if argv[0] == 'explorer' and len(argv) == 3:
            # a file selected in its folder: explorer reads /select,"<path>" from its own command line - one string,
            # the path quoted after the comma (a list would quote the comma with it)
            subprocess.Popen('explorer /select,"%s"' % argv[2], cwd=cwd, close_fds=True)
            return
        if argv[0] == 'explorer':
            os.startfile(argv[1])
            return
        flags = subprocess.CREATE_NEW_CONSOLE | getattr(subprocess, 'CREATE_BREAKAWAY_FROM_JOB', 0)
        try:
            subprocess.Popen(argv, cwd=cwd, creationflags=flags, close_fds=True)
        except OSError:                            # a job object that forbids breaking away
            subprocess.Popen(argv, cwd=cwd, creationflags=subprocess.CREATE_NEW_CONSOLE, close_fds=True)
        return
    if argv and isinstance(argv[-1], _TerminalScript):
        # Terminal.app runs a .command file in a new window; the file removes itself first
        fd, script = tempfile.mkstemp(prefix='cmeta-open-', suffix='.command')
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            f.write('#!/bin/sh\nrm -f "$0"\n%s\n' % argv[-1].command)
        os.chmod(script, 0o700)
        argv = list(argv[:-1]) + [script]
    subprocess.Popen(argv, cwd=cwd, start_new_session=True, close_fds=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _open_buttons(cfg):
    """Which open buttons work on this machine: {'folder', 'shell', 'far'} -> True/False (found once)."""
    key = (cfg.get('browse_far'), cfg.get('browse_terminal'))
    if _launchers.get('key') != key:
        _launchers.clear()
        _launchers['key'] = key
        _launchers['buttons'] = {w: _open_cmd(w, os.getcwd(), cfg)[0] is not None for w in OPEN_WHAT}
    return dict(_launchers['buttons'])


# ---------------------------------------------------------------------- the category
class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path=__file__, **kwargs)

    def _uses(self, key, default):
        return ((self.cmeta or {}).get('uses_categories', {}) or {}).get(key, default)

    def _cserver_config(self):
        """The cserver config, read on every request ({} when it cannot be read). Settings that several repositories
        carry while the home's own carries none (the config category says `several`) are nobody's to choose: the
        request is refused with that word - a page never goes on with its defaults in the place of settings that
        exist (hide_repos, browse_hide_categories, browse_edit would be gone without a word)."""
        r = self.cm.access({'category': self._uses('config', 'config,cc6bfe174be847ed'), 'command': 'get',
                            'arg1': 'cserver', 'con': False})
        if r.get('return', 1) > 0:
            if r.get('several'):
                raise RuntimeError('the settings of this server cannot be read: ' + str(r.get('error', '')))
            return {}
        return r.get('config_cmeta') or {}

    # ------------------------------------------------------------ the catalog
    def _index_stamp(self):
        """The index files by name, each with its time and size: changes whenever the index does, and says which
        files changed (the catalog is then read again for those categories alone)."""
        path = getattr(self.cm.repos, 'index_path', '')
        files = {}
        try:
            with os.scandir(path) as it:
                for e in it:
                    if e.is_file():
                        st = e.stat()
                        files[e.name] = (st.st_mtime_ns, st.st_size)
        except OSError:
            pass
        return (path, files)

    def _catalog(self, force=False):
        """Every artifact of every indexed category, with what search needs precomputed. Cached per process; after
        a change of the index only the categories whose index file changed are read again - until 2026-11-04 any
        change (a priority set, an artifact moved, any cx write) made every worker process of a server read the
        whole index again, and a search with words wait for every _desc file to be looked at."""
        stamp = self._index_stamp()
        if not force and _catalog['stamp'] == stamp:
            return _catalog
        with _lock:
            if not force and _catalog['stamp'] == stamp:
                return _catalog
            t0 = time.monotonic()
            # the index files that changed since this catalog was built (None: everything is read)
            old = _catalog['stamp']
            changed = None
            if not force and old and old[0] == stamp[0]:
                changed = {n for n in set(old[1]) | set(stamp[1]) if old[1].get(n) != stamp[1].get(n)}
            ext = getattr(self.cm.repos, 'index_extension', '.pkl')
            kept = _catalog['by_cat'] if changed is not None else {}
            by_cat, by_uid, by_key, reread = {}, {}, {}, []
            stale = [False]

            def lookup(alias, uid):
                # the whole index, whatever the scope of the request that builds it (scope=False): the catalog is
                # kept per process and serves every viewer; _visible() applies the scope of each request. A server
                # started before an engine upgrade keeps the core it loaded while its pages reload by themselves: an
                # older Repos has no `scope` - the lookup goes without it and the page says "restart" (stale_engine)
                try:
                    return self.cm.repos.find_in_index(alias, uid, scope=False)
                except TypeError as e:
                    if 'scope' not in str(e):
                        raise
                    stale[0] = True
                    return self.cm.repos.find_in_index(alias, uid)

            r = lookup('category', CATEGORY_UID)
            cats = r.get('artifacts', []) if r.get('return', 1) == 0 else []
            skipped = []
            for c in cats:
                cp = c['cmeta_ref_parts']
                if (c.get('cmeta') or {}).get('no_index'):
                    skipped.append(cp.get('artifact_alias', ''))
                    continue
                cat = cp.get('artifact_alias', '')
                # a category whose index file is as it was keeps its items
                if changed is not None and cat in kept and cat + ext not in changed:
                    by_cat[cat] = kept[cat]
                    continue
                rr = lookup(cat, cp['artifact_uid'])
                if rr.get('return', 1) > 0:
                    continue
                reread.append(cat)
                mine = []
                for a in rr.get('artifacts', []):
                    p = a['cmeta_ref_parts']
                    meta = a.get('cmeta') or {}
                    alias = p.get('artifact_alias') or p['artifact_uid']
                    tags = [str(t) for t in (meta.get('tags') or []) if t is not None] \
                        if isinstance(meta.get('tags'), list) else []
                    created = meta.get('creation_timestamp') or ''
                    updated = meta.get('last_update_timestamp') or ''
                    name = meta.get('name') if isinstance(meta.get('name'), str) else ''
                    it = {'uid': p['artifact_uid'].lower(), 'alias': alias, 'alias_l': alias.lower(),
                          'name': name, 'name_l': name.lower(),
                          'cat': cat, 'cat_uid': cp['artifact_uid'],
                          'repo': p.get('repo_alias') or '', 'repo_uid': p.get('repo_uid') or '',
                          'path': a.get('path', ''), 'meta': meta, 'tags': tags,
                          'tags_l': [t.lower() for t in tags],
                          'created': created[:10] if isinstance(created, str) else '',
                          'created_full': created if isinstance(created, str) else '',
                          'updated_full': updated if isinstance(updated, str) else ''}
                    # what plain words search: the names first, then the values of the meta by their dotted key
                    # (_hay joins them per request, without the keys the config skips)
                    leaves = []
                    _flatten(meta, leaves)
                    it['hay_head'] = ' '.join([alias, it['uid'], it['cat'], it['repo']]).lower()
                    it['hay_parts'] = [(l.split(': ', 1)[0], l.split(': ', 1)[1].lower()) for l in leaves if ': ' in l]
                    it['hay'], it['hay_sig'] = '', None
                    mine.append(it)
                by_cat[cat] = mine
            items = [it for mine in by_cat.values() for it in mine]
            # the wall of each item: the folder of its repository, which its files are not followed out of (a
            # repository is its own; None: no wall - the engine's own repository, an engine core from before the wall)
            wall = getattr(self.cm.repos, 'wall', None)
            walls = {x['uid']: wall(x['path']) for x in by_cat.get('repo') or [] if x.get('path')} if wall else {}
            for it in items:
                it['wall'] = walls.get(it['uid'] if it['cat'] == 'repo' else str(it['repo_uid']).lower())
            for it in items:
                by_uid[it['uid']] = it
                by_key[(it['cat'].lower(), it['alias_l'])] = it['uid']          # cat::alias references
                by_key[(it['cat_uid'].lower(), it['alias_l'])] = it['uid']
            # the categories read again since the connection index was last built (None: every one)
            dirty = None if changed is None or _catalog['dirty'] is None else _catalog['dirty'] | set(reread)
            _catalog.update({'stamp': stamp, 'items': items, 'by_uid': by_uid, 'by_key': by_key, 'by_cat': by_cat,
                             'skipped': skipped, 'built': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                             'ms': int((time.monotonic() - t0) * 1000), 'categories': len(cats),
                             'stale_engine': stale[0], 'reread': len(reread) if changed is not None else -1,
                             'dirty': dirty})
            if stale[0]:
                print('cMeta warning: cserver.browse runs on an engine core older than its page (Repos.find_in_index without scope): '
                      'restart this server so that it loads the engine it was upgraded to')
            return _catalog

    def _visible(self, cfg=None):
        """The catalog items a viewer may see: the server's hide_repos and browse_hide_categories applied, and the
        scope of this request (the hide_repos of the access call that serves it - what a host hides from one
        signed-in person: the artifacts of those repositories are left out, the repositories stay named)."""
        cat = self._catalog()
        cfg = self._cserver_config() if cfg is None else cfg
        items = _opened_items(cat['items'])            # the whole metas of what this request opened
        hide_repos = _patterns(cfg.get('hide_repos'))
        hide_cats = self._hidden_categories(cfg)
        repos = self.cm.repos
        scoped = _scoped(repos)
        if not hide_repos and not hide_cats and not scoped:
            return items
        # an artifact's own sensitivity label above the clearance of the request (an engine that has labels)
        own = getattr(repos, 'artifact_hidden', None) if scoped and getattr(repos, 'clearance', None) is not None else None
        # the registry record of a repository (its folder is the whole repository) is not an artifact of it, so the
        # rules below would let it through: under a scope none is shown - a request that may not read everything
        # reads a repository through its artifacts, each with its own category, label and guards - and neither is
        # the record of a repository this server hides
        return [it for it in items
                if not (_is_registry(it) and (scoped or (hide_repos and _matches_any(it['alias'], hide_repos))))
                and not (hide_repos and it['repo'] and _matches_any(it['repo'], hide_repos))
                and not (hide_cats and _matches_any(it['cat'], hide_cats))
                and not (scoped and it['repo_uid'] and repos.repo_hidden(None, alias=it['repo'], uid=it['repo_uid']))
                and not (own and it['repo_uid'] and own(it['meta'], it['repo'], it['repo_uid']))]

    def _hidden_categories(self, cfg):
        """The category patterns browse_hide_categories leaves out: unset = the categories of keys and secrets
        (SECRET_CATEGORIES), none = nothing, else its own list."""
        raw = cfg.get('browse_hide_categories')
        if raw is None or str(raw).strip() == '':
            return list(SECRET_CATEGORIES)                 # the default: key bundles never show
        if str(raw).strip().lower() in ('none', 'off', 'no'):
            return []
        return _patterns(raw)

    def _hidden_notices(self, pq, found, cfg):
        """What a reader should know about the categories this server hides: the ones the query names (cat:, a
        cRef) are said by name; an empty result on a server that hides some gets a general word. The hidden
        categories are never listed by name otherwise, and nothing says whether the query would match in them."""
        hide = self._hidden_categories(cfg)
        if not hide:
            return []
        hidden = [it for it in self._catalog()['items'] if _matches_any(it['cat'], hide)]
        if not hidden:
            return []
        named = sorted({it['cat'] for it in hidden if any(_name_matches(it['cat'], it['cat_uid'], w) for w in pq['cats'])})
        if named:
            return ['%s: a category this server hides (browse_hide_categories) - its artifacts are not listed and '
                    'their files never shown.' % ', '.join(named)]
        if not found:
            return ['Nothing matches among what this server shows; it hides the categories of keys and secrets '
                    '(browse_hide_categories).']
        return []

    # ------------------------------------------------------------ what this page keeps for itself
    def _own(self, category, alias, tags, meta):
        """An artifact this page keeps for itself on this machine - its cache, the index of the files, its trash - in
        the home's own repository (CMeta.own_artifact): found there by its name and made there when missing, with
        the scope of the request set aside; an artifact of that name in another repository is never taken, and is
        said once per process (an accident or an attack). -> {'return': 0, 'path': its folder} or 'return' > 0 and
        'error'. An engine core from before that (a server not restarted since its upgrade) has no such lookup: the
        page goes without until the restart."""
        own = getattr(self.cm, 'own_artifact', None)
        if own is None:
            return {'return': 1, 'error': 'this server runs an engine core older than its page: restart it'}
        r = own(category, alias, tags=tags, meta=meta)
        for d in r.get('look_alikes') or []:
            if d['path'] not in _look_alikes_said:
                _look_alikes_said.add(d['path'])
                print('cMeta warning: cserver.browse: the repository "%s" holds an artifact named like this page\'s own '
                      '%s::%s (%s): it is NOT used - the page keeps its own in the home\'s repository. Such an artifact '
                      'is an accident or an attack: look at it, then remove it'
                      % (d['repo'], str(category).split(',')[0], alias, d['path']))
        return r

    # ------------------------------------------------------------ the connection index and its cache
    def _cache_dir(self):
        """The folder of cache::cserver--browse (local repository), created on first use: '' when it cannot be
        had. Asked once per process and workspace, and again after the folder was removed."""
        key = getattr(self.cm.repos, 'index_path', '')
        if _disk['key'] != key:
            _disk.update(key=key, dir='', loaded='', files=frozenset(), load_ms=0, saved='', error='')
        if _disk['dir'] and os.path.isdir(_disk['dir']):
            return _disk['dir']
        try:
            r = self._own(self._uses('cache', CACHE_CATEGORY), CACHE_ALIAS, list(CACHE_TAGS),
                          {'name': CACHE_NAME, 'generator': dict(CACHE_GENERATOR)})
            path = r.get('path', '') if r.get('return', 1) == 0 else ''
            _disk['error'] = '' if path else 'cache::%s: %s' % (CACHE_ALIAS, r.get('error', 'not available'))
        except Exception as e:
            path = ''
            _disk['error'] = 'cache::%s: %s: %s' % (CACHE_ALIAS, type(e).__name__, e)
        _disk['dir'] = path if path and os.path.isdir(path) else ''
        return _disk['dir']

    def _conn_start(self, force=False):
        """Start (or join) the build of the connection index: the cache artifact first - creating it changes the
        index, so the catalog is looked at after it. Returns the building thread, or None."""
        self._cache_dir()
        self._catalog()
        return _conn_request(force)

    def _desc_texts(self):
        """The text of every _desc by UID for a search, or None when they cannot be had. A build is waited for when
        the answer depends on it (the first one, after an index change, after a reload); a routine refresh is not:
        the last texts serve meanwhile."""
        th = self._conn_start()
        if th is not None and _conn_behind():
            th.join(INDEX_WAIT)
        return _conn['text'] if _conn['ready'] else None

    def _days(self, wait):
        """The days of every artifact's dated records by UID, from the connection index - None while it is not
        built. wait: the seconds to wait for a build the answer depends on (the first one, one after an index
        change or a reload); a routine refresh is not waited for, the last days serve meanwhile."""
        th = self._conn_start()
        if th is not None and _conn_behind():
            th.join(wait)
        return (_conn.get('days') or {}) if _conn['ready'] else None

    def _as_at_info(self, before, as_at, kept):
        """What the page's date control needs of an answer: ready (whether the days are read yet), date (the day
        asked, ISO; '' = today), and of the artifacts in view before the day cut them (before) - days (the days of
        their dated records: the slider's stops), n of them, min and max, dated (how many artifacts have some) -
        and, as at a day, hidden: how many artifacts of the view were not yet known then (kept: how many were)."""
        days = self._days(0 if as_at else DAYS_WAIT)
        if days is None:
            return {'ready': False, 'date': _iso(as_at)}
        seen, dated = set(), 0
        for it in before:
            d = days.get(it['uid'])
            if d:
                dated += 1
                seen.update(d)
        info = {'ready': True, 'date': _iso(as_at), 'n': len(seen), 'dated': dated, 'days': _stops(seen)}
        if seen:
            info['min'], info['max'] = _iso(min(seen)), _iso(max(seen))
        if as_at:
            info['hidden'] = max(0, len(before) - kept)
        return info

    def _dated_of(self, it, as_at='', files_on=False):
        """The dated records of one artifact, for its detail: its entries (ck/<YYYYMMDD>[-<tag>|.<source>]/), oldest
        first - as at a day those not later than it, and how many came later. Where the file browser is allowed
        (files_on) each entry names its files, and in_force says for each file name the entry that holds its newest
        copy: the one in force on that day. Names alone - what a file holds is read through the file browser, under
        its rules. None for an artifact without dated records. The engine's own reader lists them (sealed files
        under their plain names, for a call that holds the key)."""
        base = os.path.join(it['path'], DATED_FOLDER) if it.get('path') else ''
        if not base or SECRET_DIR_RE.search(it['cat']) or not os.path.isdir(base) or not _stays(it.get('wall'), base):
            return None
        rows = None
        if files_on:
            try:
                from cmeta import protected as _pr
                rows = _pr.entries(it['path'])
            except (ImportError, AttributeError):      # an engine core from before dated records: the folders alone
                rows = None
        if rows is None:                               # the entries by their folders: no file of them is looked at
            rows = []
            for name in sorted(os.listdir(base)):
                m = DAY_RE.match(name)
                if m and os.path.isdir(os.path.join(base, name)):
                    rows.append({'name': name, 'day': ''.join(m.groups()), 'tag': name[9:], 'path': os.path.join(base, name)})
            rows.sort(key=lambda e: (e['day'], e['name']))
        ents = []
        for e in rows:
            if not DAY_RE.match(e['name']) or not _day_ok(e['day'][:4], e['day'][4:6], e['day'][6:8]):
                continue
            if not _stays(it.get('wall'), e['path'], below=base):       # an entry that is a link out of the repository
                continue
            ent = {'name': e['name'], 'day': _iso(e['day']), 'tag': e.get('tag') or ''}
            if 'files' in e:
                files = [f for f in e['files'] if not f.rsplit('/', 1)[-1].startswith('.')
                         and not SECRET_FILE_RE.search(f.rsplit('/', 1)[-1])]
                ent['n_files'], ent['files'] = len(files), files[:DATED_FILES_MAX]
            ents.append(ent)
        if not ents:
            return None
        shown = [e for e in ents if not as_at or e['day'].replace('-', '') <= as_at]
        out = {'as_at': _iso(as_at), 'total': len(ents), 'shown': len(shown), 'later': len(ents) - len(shown),
               'first': ents[0]['day'], 'last': ents[-1]['day'], 'entries': shown[-DATED_ENTRIES_MAX:]}
        if any('files' in e for e in shown):
            in_force = {}
            for e in shown:                              # oldest first: the newest copy of a name wins
                for f in e.get('files') or ():
                    if '/' not in f:
                        in_force[f] = e['name']
            out['in_force'] = sorted(in_force.items())
        return out

    # ------------------------------------------------------------ values that wait for a person's word
    def _waiting_of(self, it, misc, cfg, files_on=None):
        """The values of one artifact that wait for a word (two people wrote about one variable, and neither had seen
        the other's value): [{uid, cat, alias, record, may, used, others}] - for a viewer who sees its files here or
        may write to it; [] for everybody else, and on an engine that does not know them."""
        if not it.get('path') or SECRET_DIR_RE.search(it['cat']):
            return []
        base = os.path.join(it['path'], DATED_FOLDER)
        if not os.path.isdir(base) or not _stays(it.get('wall'), base):
            return []
        may = self._edit_refused(it, misc, cfg, word=True) == ''
        if not may and not (self._files_on(misc, cfg) if files_on is None else files_on):
            return []
        try:
            from cmeta import protected as _pr
            rows = _pr.open_of(it['path']) if _pr.may_wait(it['path']) else []
        except (ImportError, AttributeError):
            return []
        except Exception:                              # locked for this viewer, or a file that does not parse: the others go on
            return []
        return [dict({'uid': it['uid'], 'cat': it['cat'], 'alias': it['alias'], 'may': may, 'record': r['record']},
                     used=r['used'], others=r['others']) for r in rows]

    def _look_start(self):
        """The first look of this process over the dated records of every artifact (a minute on a large home whose files
        were not read lately): in the background, its result kept in the cache artifact of this page. -> the thread,
        or None once it is done."""
        key = getattr(self.cm.repos, 'index_path', '')
        with _look_lock:
            if _look['key'] != key:                    # another workspace in this process
                _look.update(key=key, thread=None, done=False)
            if _look['done']:
                return None
            th = _look['thread']
            if th is None:
                from cmeta import protected as _pr
                if not hasattr(_pr, 'look_over'):      # an engine core from before: nothing to look for
                    _look['done'] = True
                    return None
                paths = [it['path'] for it in self._catalog()['items'] if it.get('path') and not SECRET_DIR_RE.search(it['cat'])]
                kept = os.path.join(self._cache_dir(), 'decisions_index.json') if self._cache_dir() else None

                def look():
                    try:
                        _pr.look_over(paths, kept)
                    finally:
                        if _look['key'] == key:
                            _look['done'] = True
                th = _look['thread'] = threading.Thread(target=look, daemon=True)
                th.start()
        return th

    def _waiting(self, misc, cfg):
        """The same over every artifact this viewer sees; the ones where they wrote one of the values first. ready:
        False while the first look runs in the background, or where the sealed files that this viewer opens take longer
        than one request should: what was read is remembered, and the page asks again."""
        th = self._look_start()
        if th is not None:
            th.join(LOOK_WAIT)
            if not _look['done']:
                return {'ready': False, 'waiting': [], 'total': 0, 'mine': 0}
        files_on, me = self._files_on(misc, cfg), self._person(misc).rpartition(',')[2]
        rows, until = [], time.monotonic() + READ_MOST
        for it in self._visible(cfg):
            rows += self._waiting_of(it, misc, cfg, files_on)
            if time.monotonic() > until:
                if len(rows) >= WAITING_MAX:           # more than a list shows: these first
                    break
                return {'ready': False, 'waiting': [], 'total': 0, 'mine': 0}
        for r in rows:
            r['mine'] = bool(me) and any(str(x.get('by') or '').rpartition(',')[2] == me for x in [r['used']] + r['others'])
        rows.sort(key=lambda r: (not r['mine'], r['cat'], r['alias'], r['record']))
        return {'ready': True, 'waiting': rows[:WAITING_MAX], 'total': len(rows), 'mine': sum(r['mine'] for r in rows)}

    def _person(self, misc):
        """Who this viewer is, as <alias>,<UID> of a person: said by a host that signs its readers in (misc.person); a
        browser on the server's own machine is the person of this cMeta home (config default, `person`). Never a name
        that came with the request."""
        if (misc or {}).get('person'):
            return str(misc['person'])
        if not self._client_local(misc) or (misc or {}).get('hosted') or (misc or {}).get('ctuning_server'):
            return ''
        r = self.cm.access({'category': 'config,%s' % self.cm.cfg['category_config_uid'], 'command': 'read',
                            'arg1': self.cm.cfg['default_config_name'], 'con': False})
        return str((r.get('config_cmeta') or {}).get('person') or '').strip() if r['return'] == 0 else ''

    def _word(self, uid, rid, say, reason, misc, cfg):
        """A person's word about one value (say: right, wrong or undecided), written by the engine's ck_mark as a new
        dated entry - for a viewer who may write to the artifact, from a page of this server -> {'said', 'entry',
        'waiting': what still waits there}, {'why', 'waiting'} where the engine wrote nothing (somebody else was faster:
        the page shows what stands there now), or {'error'}."""
        t = self._target(uid, DATED_FOLDER, misc, cfg, folder=True, word=True)
        if 'error' in t:
            return t
        say = str(say or '').strip().lower()
        if say not in ('right', 'wrong', 'undecided') or not re.match(r'^[0-9a-f]{16}\Z', str(rid or '')):
            return {'error': 'which value, and is it right or wrong?'}
        it = t['it']
        words = {'category': '%s,%s' % (it['cat'], it['cat_uid']), 'command': 'ck_mark', 'arg1': it['uid'], 'id': str(rid), say: True,
                 'by': self._person(misc) or '-', 'con': False, 'quiet': True}
        if str(reason or '').strip():
            words['reason'] = ' '.join(str(reason).split())[:300]
        r = self.cm.access(words)
        if r.get('return', 1) > 0:
            why = str(r.get('error') or 'the word about %s::%s did not go through' % (it['cat'], it['alias']))
            return {'said': '', 'why': why.replace('marking a dated entry: ', '', 1), 'waiting': self._waiting_of(it, misc, cfg)}
        print('cMeta info: cserver.browse: %s said %s about a value of %s::%s' % (self._who(misc), say, it['cat'], it['alias']))
        return {'said': say, 'entry': r['entry'], 'waiting': self._waiting_of(it, misc, cfg)}

    # ------------------------------------------------------------ actions
    def _category_sort(self, items, cats):
        """The order the categories asked for declare (2026-11-03): the server's browse_category_sort, else the
        category's own meta (browse_sort: "created,updated") - when every category asked for declares the same one;
        '' when one declares none, they differ, or a pattern or "-name" leaves it open which categories they are."""
        names = [c.strip() for c in cats or [] if c and c.strip()]
        if not names or any(c.startswith('-') or _wild(c) for c in names):
            return ''
        conf = _category_sorts(self._cserver_config().get('browse_category_sort'))
        metas = {}
        for it in items:
            if it['cat'] == 'category':
                metas[it['alias_l']] = metas[it['uid'].lower()] = it['meta']
        found = set()
        for name in names:
            alias, uid = split_cmeta_name(name)
            key = (alias or uid).lower()
            meta = metas.get(key) or metas.get(uid) or {}
            keys = conf.get(key) or _sort_keys(meta.get('browse_sort'))
            found.add(','.join(keys))
        return found.pop() if len(found) == 1 else ''

    def _search(self, params, items=None):
        """The query, the pickers and the dates -> one page of rows, the total, the facets and the timing. Words
        and _desc qualifiers read the text of the _desc files too (the first search of a process waits for it)."""
        t0 = time.monotonic()
        params = params or {}
        cfg = self._cserver_config()
        items = self._visible(cfg) if items is None else items
        pq = parse_query(params.get('q', ''))
        asked = bool(pq['words'] or pq['not_words'] or pq['desc'] or pq['desc_has'])
        texts = self._desc_texts() if asked else None
        if asked and texts is not None:
            # the protected repositories this call holds the key of: their _desc texts, opened in memory (never in the
            # index of every viewer, never on a disk)
            extra = _protected_texts(items)
            if extra:
                texts = dict(texts)
                texts.update(extra)
        skip = None
        if pq['words'] or pq['not_words']:
            pats, sig = _skip_keys(cfg)
            skip = (pats, sig)
            for it in items:
                _hay(it, pats, sig)
        ui_repos = _list(params.get('repos'))
        ui_cats = _list(params.get('cats'))
        after = str(params.get('after') or pq['after'] or '').strip()
        before = str(params.get('before') or pq['before'] or '').strip()
        # as at a day (the page's date control, --as_at): what was known then - an artifact from the first day of
        # its dated records, or from the day it was created when that is earlier or it has none; one that says
        # neither stays. The days come from the connection index: this answer waits for it, as one with words does
        as_at = _as_at(params.get('as_at'))
        days = self._days(INDEX_WAIT) if as_at else None
        unread = bool(as_at) and days is None
        # the file search (2026-11-12): with the switches, the plain words also look into the files' names and
        # texts; file: and text: always do - what the index found for each word, once per search
        fx, fsearch = self._file_search(pq, params, cfg)
        # what the category picker does not narrow: the Browse view lists every category with how many of its
        # artifacts the rest of the query keeps (words, repositories, dates), so a reader prunes by picking one
        wide = [it for it in items if _item_matches(it, pq, ui_repos, [], after, before, texts, skip, fx)] if ui_cats else None
        found = [it for it in (wide if wide is not None else items)
                 if _item_matches(it, pq, [], ui_cats, '', '', texts, skip, fx)] if ui_cats else \
            [it for it in items if _item_matches(it, pq, ui_repos, ui_cats, after, before, texts, skip, fx)]
        whole = found                                  # the view before the day cuts it: its days are the slider's stops
        if as_at:
            found = [it for it in found if _known(it, days, as_at)]
            if wide is not None:
                wide = [it for it in wide if _known(it, days, as_at)]
        # a bare query lists by name (a reader browsing a category expects its artifacts in order), words by
        # relevance; a category may declare its own order (work items: the newest first) - the server's
        # browse_category_sort, else the category's meta (browse_sort)
        sort = str(params.get('sort') or '')
        if not sort and not pq['words']:
            sort = self._category_sort(items, ui_cats + pq['cats'])
        if not sort:
            sort = 'relevance' if pq['words'] else ('alias' if not (ui_cats or after or before) or ui_cats else 'updated')
        spec = _sort_keys(sort) or ['updated']
        first = spec[0].lstrip('-')
        desc = str(params.get('dir') or ('desc' if _key_desc(spec[0]) else 'asc')) == 'desc'
        # the artifacts with a file that holds every word come first by relevance (the note one searched for): a file
        # named by all the words as whole words, then a file whose name or text holds them all as whole words, then a
        # file that holds them all, some inside longer words
        boost = None
        if fx is not None and fx.get('per') and len(pq['words']) > 1:
            common = exact = named = None
            for w in pq['words']:
                ids = set(fx['per'].get(w, {}))
                in_name, in_text = fx['exact'].get(w, (set(), set()))
                common = ids if common is None else common & ids
                exact = (in_name | in_text) if exact is None else exact & (in_name | in_text)
                named = set(in_name) if named is None else named & in_name
            boost = {}
            for tier, ids in ((1, common), (2, exact), (3, named)):
                boost.update({fx['loc'][i][0]: tier for i in (ids or ()) if i in fx['loc']})
        found = _sort(found, sort, desc, pq['words'], boost)
        limit = _int(params.get('limit'), PAGE_DEFAULT, 1, LIMIT_MAX)
        offset = _int(params.get('offset'), 0, 0)
        page = found[offset:offset + limit]
        rows = []
        for it in page:
            # the words the artifact's own meta and _desc hold: its files need not hold them (_row ranks the files)
            held = ()
            if fx is not None and pq['words']:
                t = texts.get(it['uid']) if texts is not None else None
                tl, cut = (t[1], t[2]) if t else ('', 0)
                dw = _desc_words(it['uid'], t, skip[0], skip[1]) if skip is not None and t else None
                held = {w for w in pq['words'] if w in it['hay'] or (w in dw if dw is not None else tl.find(w, 0, cut) >= 0)}
            rows.append(_row(it, pq['words'], texts, fx, pq, held))
        # the dated records of each row, when the index that lists them is there (never waited for here)
        row_days = days if days is not None else ((_conn.get('days') or None) if _conn['ready'] else None)
        if row_days:
            for row, it in zip(rows, page):
                if row_days.get(it['uid']):
                    row['dated'] = _dated_line(row_days[it['uid']], as_at)
        out = {'total': len(found), 'offset': offset, 'limit': limit, 'sort': first, 'sort_keys': _sort_keys(sort),
               'dir': 'desc' if desc else 'asc', 'rows': rows,
               'of': len(items), 'ms': int((time.monotonic() - t0) * 1000), 'catalog': self._catalog_info(),
               'descs': {'asked': asked, 'searched': texts is not None, 'count': len(texts or {})},
               'file_search': fsearch}
        if str(params.get('facets', '1')).lower() not in ('0', 'no', 'false'):
            out['facets'] = _facets(found)
            toc = Counter(it['cat'] for it in (wide if wide is not None else found))
            out['toc'] = sorted(toc.items(), key=lambda x: x[0].lower())
        notices = self._hidden_notices(pq, found, cfg) + list(fsearch.get('notices') or [])
        if unread:
            notices.append('The dated records are still being read: as at %s counts the day each artifact was '
                           'created alone - search again in a moment.' % _iso(as_at))
        if notices:
            out['notices'] = notices
        out['_found'] = found
        out['_whole'] = whole
        out['_as_at'] = as_at
        return out

    # ------------------------------------------------------------ the file search (2026-11-12)
    def _files_dir(self):
        """The folder of result::local:cserver-browse-files (the index of the files; permanent, as the state of the
        named syncs), created on first use: '' when it cannot be had. Asked once per process and workspace."""
        key = getattr(self.cm.repos, 'index_path', '')
        if _fdisk['key'] != key:
            _fdisk.update(key=key, dir='', error='')
        if _fdisk['dir'] and os.path.isdir(_fdisk['dir']):
            return _fdisk['dir']
        try:
            r = self._own(self._uses('result', FILES_RESULT_CATEGORY), _fx.RESULT_ALIAS, list(_fx.RESULT_TAGS),
                          {'name': _fx.RESULT_NAME, 'permanent': True, 'tags': list(_fx.RESULT_TAGS),
                           'generator': dict(CACHE_GENERATOR)})
            path = r.get('path', '') if r.get('return', 1) == 0 else ''
            _fdisk['error'] = '' if path else 'result::%s: %s' % (_fx.RESULT_ALIAS, r.get('error', 'not available'))
        except Exception as e:
            path = ''
            _fdisk['error'] = 'result::%s: %s: %s' % (_fx.RESULT_ALIAS, type(e).__name__, e)
        _fdisk['dir'] = path if path and os.path.isdir(path) else ''
        return _fdisk['dir']

    def _file_index_items(self, cfg, fs):
        """The artifacts the file index covers: what the pages may show, narrowed by the index's own lists - never the
        repositories the server hides (hide_repos) or the categories /browse hides (browse_hide_categories); never the
        categories of keys and secrets unless browse_file_search_secrets says yes (whatever /browse lists: a personal
        server's browse_hide_categories none let the secret category in, 2026-11-13); then only the repositories of
        browse_file_search_repos when it names some, never those of browse_file_search_skip_repos, never the
        categories of browse_file_search_skip_categories. The scope of one request (a signed-in reader's repositories)
        narrows a search, never the index."""
        cat = self._catalog()
        hidden = list(self._hidden_categories(cfg))
        if not fs.get('secrets'):
            hidden += list(SECRET_CATEGORIES)
        hide_repos = _patterns(cfg.get('hide_repos')) + list(fs.get('skip_repos') or [])
        only_repos = list(fs.get('repos') or [])
        skip = set(fs['skip_cats']) | set(_fx.NEVER_CATEGORIES)
        out = []
        for it in cat['items']:
            c = it['cat'].lower()
            if c in skip or _matches_any(c, hidden) or _matches_any(it['cat_uid'].lower(), hidden):
                continue
            repo = it.get('repo') or ''
            if (hide_repos and repo and _matches_any(repo, hide_repos)) or \
                    (only_repos and not (repo and _matches_any(repo, only_repos))):
                continue
            if not it.get('path') or _in_engine(it['path']):      # the engine's own repository: code, not the user's files
                continue
            out.append({'uid': it['uid'], 'cat': it['cat'], 'repo': it['repo'], 'path': it['path']})
        return out

    def _file_index_start(self, cfg=None, mode=None, dirty_uids=None):
        """The file index built, swept or refreshed in the background, as the settings say: the server's start
        (once per process: a sweep, the whole build when there is none), a change of cMeta's own index (follow: the
        artifacts of the categories read again), a routine sweep (the refresh setting in minutes), or what the
        caller asks (mode). -> (the settings or None when off, the thread or None)."""
        cfg = self._cserver_config() if cfg is None else cfg
        fs = _fx.settings(cfg)
        if fs is None:
            return None, None
        folder = self._files_dir()
        if not folder:
            return fs, None
        cat = self._catalog()
        want = mode
        if want is None:
            # by itself, as the settings say - and never a build from nothing (the user, 2026-11-12: the Refresh
            # button or the command line builds the first index; `start` or a number of minutes do it too)
            usable = _fx.usable(_fx.db_path(folder), fs['sig'])
            if fs['refresh'] == 'start' and not _fx.started_once():
                want = 'sweep'                             # a missing index is built whole by the sweep
            elif _fx.due(fs):
                want = 'sweep'
            elif fs['follow'] and usable and _fstate['catalog_stamp'] not in (None, cat['stamp']):
                # cMeta's index changed since the last look: the artifacts of the categories it read again
                reread = _catalog.get('dirty')
                dirty_uids = [it['uid'] for it in cat['items'] if reread is None or it['cat'] in reread]
                want = 'partial'
        _fstate['catalog_stamp'] = cat['stamp']
        if want is None:
            return fs, None
        return fs, _fx.request(folder, self._file_index_items(cfg, fs), fs, mode=want, dirty_uids=dirty_uids)

    def _file_search(self, pq, params, cfg):
        """What the file index found for this search: {'words', 'files', 'texts'} of {word: {uid: [(rel, kind)]}},
        or None when nothing was asked of it; and what the page says of the file search (its switches, its state,
        the notices)."""
        fs = _fx.settings(cfg)
        names_on = _flag(params.get('names'), False)
        texts_on = _flag(params.get('texts'), False)
        terms = bool(pq['files'] or pq['not_files'] or pq['texts'] or pq['not_texts'])
        need = terms or ((names_on or texts_on) and bool(pq['words'] or pq['not_words']))
        info = {'on': fs is not None, 'names': names_on, 'texts': texts_on, 'used': False, 'ms': 0, 'notices': []}
        if not need:
            return None, info
        if fs is None:
            info['notices'].append('file names and contents are not searched here: browse_file_search in the cserver '
                                   'config turns the file index on (the Settings page has it)')
            return None, info
        self._file_index_start(cfg)
        q = _fx.Query(self._files_dir())
        if not q.ready:
            st = _fx.status(self._files_dir(), fs)
            info['notices'].append(self._file_index_notice(st, building=True))
            return None, info
        # words: {word: {uid: [file ids]}} - which artifacts' files hold each plain word (the match), per: {word: {file
        # id: 'n' | 't'}}, loc: {file id: (uid, rel)} - which files, for the rows (_row ranks an artifact's files by how
        # many of the words each holds: the file that holds them all first)
        fx = {'words': {}, 'files': {}, 'texts': {}, 'per': {}, 'loc': {}, 'exact': {}}
        try:
            if names_on or texts_on:
                per = {w: q.ids_with(w, names=names_on, texts=texts_on) for w in pq['words'] + pq['not_words']}
                # the files that hold a word as a whole word rank above those that hold it inside a longer one
                fx['exact'] = {w: q.exact_ids(w, names=names_on, texts=texts_on) for w in pq['words']}
                every = set()
                for d in per.values():
                    every |= set(d)
                loc = q.locate(every)
                for w, d in per.items():
                    by = {}
                    for i in d:
                        if i in loc:
                            by.setdefault(loc[i][0], []).append(i)
                    fx['words'][w] = by
                fx['per'], fx['loc'] = per, loc
            for p in pq['files'] + pq['not_files']:
                fx['files'][p] = q.uids_with_file(p)
            for w in pq['texts'] + pq['not_texts']:
                fx['texts'][w] = q.uids_with(w, names=False, texts=True)
            info.update(used=True, ms=q.ms, capped=list(q.terms_capped))
            if q.terms_capped:
                info['notices'].append('a part of a word stands for too many words (%s: the %d most frequent were searched) - '
                                       'a longer part finds the rest' % (', '.join(q.terms_capped[:3]), _fx.VOCAB_MAX))
        finally:
            q.close()
        st = _fx.status(self._files_dir(), fs)
        if st.get('building') or not st.get('ready'):
            info['notices'].append(self._file_index_notice(st, building=True))
        return fx, info

    @staticmethod
    def _file_index_notice(st, building=False):
        if st.get('error') and not st.get('building'):
            return 'the file index: ' + str(st['error'])
        if st.get('building'):
            phase = st.get('phase') or st.get('db_phase') or ''
            what = {'names': 'listing the files', 'texts': 'reading the texts', 'sweep': 'looking for changes'}.get(phase, 'building')
            n, t = st.get('done') or 0, st.get('total') or 0
            return 'the file index is %s (%s of %s)%s' % (what, '{:,}'.format(n), '{:,}'.format(t),
                                                         ' - the files indexed so far answer' if st.get('ready') else ' - nothing of the files answers yet')
        if not st.get('ready'):
            return ('the file index is not built yet' + (' (its settings changed)' if st.get('settings_changed') else '')
                    + ' - refresh builds it (minutes the first time; the files are listed first, then their texts read)')
        return ''

    def _file_index_status(self, cfg=None):
        cfg = self._cserver_config() if cfg is None else cfg
        fs = _fx.settings(cfg)
        folder = self._files_dir() if fs is not None else ''
        st = _fx.status(folder, fs) if folder else {'on': fs is not None, 'ready': False, 'error': _fdisk.get('error', '')}
        st['on'] = fs is not None
        st['notice'] = self._file_index_notice(st, building=True) if fs is not None else \
            'file names and contents are not searched here (browse_file_search in the cserver config turns the index on)'
        if fs is not None:
            st['settings'] = {k: fs[k] for k in ('repos', 'skip_repos', 'secrets', 'skip_cats', 'skip_dirs', 'text', 'max_kb',
                                                 'depth', 'refresh', 'minutes', 'follow')}
        return st

    def _catalog_info(self):
        # reread: the categories read again at the last build (-1: every one - the first build, a reload)
        return {'artifacts': len(_catalog['items']), 'built': _catalog['built'], 'ms': _catalog['ms'],
                'categories': _catalog.get('categories', 0), 'stale_engine': bool(_catalog.get('stale_engine')),
                'reread': _catalog.get('reread', -1)}

    def _options(self):
        """The repositories and categories for the pickers, with counts (visible items only), and the index of the
        categories for the Browse view: each with its artifacts' count, the repositories they are in, and what
        the category's own artifact says it is (name, desc)."""
        items = self._visible()
        repos, cats, per_repo = Counter(), Counter(), {}
        meta_of, repo_uids = {}, {}
        for it in items:
            repos[it['repo'] or '(registry)'] += 1
            if it['repo'] and it['repo_uid']:
                repo_uids[it['repo']] = it['repo_uid']
            cats[it['cat']] += 1
            per_repo.setdefault(it['cat'], Counter())[it['repo'] or '(registry)'] += 1
            if it['cat'] == 'category':
                meta_of[it['alias_l']] = it
        categories = []
        for cat, n in sorted(cats.items(), key=lambda x: x[0].lower()):
            m = meta_of.get(cat.lower())
            meta = m['meta'] if m else {}
            categories.append({'alias': cat, 'uid': (m['uid'] if m else ''), 'n': n,
                               'repos': sorted(per_repo[cat].items(), key=lambda x: -x[1]),
                               'name': str(meta.get('name') or ''), 'desc': str(meta.get('desc') or ''),
                               'defined_in': (m['repo'] if m else ''), 'no_index': bool(meta.get('no_index')),
                               'dated': bool(meta.get('dated_aliases'))})      # names its artifacts by their date
        # repo_uids: the UID of each repository by its alias of today - what the page keeps of one is alias,UID (2026-12-14)
        return {'repos': sorted(repos.items(), key=lambda x: x[0].lower()), 'repo_uids': repo_uids,
                'cats': sorted(cats.items(), key=lambda x: x[0].lower()), 'categories': categories,
                'total': len(items), 'catalog': self._catalog_info()}

    # ------------------------------------------------------------ where an artifact lives elsewhere (its origin)
    def _origin(self, it, misc):
        """Where the artifact's folder can be seen outside this server, from its repository: a host's word first
        (misc.repo_origins: alias -> URL, or "none"), else the clone's git remote (origin) and branch, else an alias
        of the form <org>@<name> (how cx names a GitHub clone) -> {'kind': 'github' | 'url' | 'none', 'url', 'label',
        'repo'}. Read once per repository and process."""
        repo, repo_uid = it['repo'] or '', it['repo_uid'] or ''
        if not repo_uid:
            return {'kind': 'none', 'repo': repo}
        given = (misc or {}).get('repo_origins') or {}
        word = str(given.get(repo) or given.get(repo_uid) or '').strip()
        if word.lower() in ('none', 'no', 'off', '-'):
            return {'kind': 'none', 'repo': repo, 'url': '', 'label': 'nowhere else (%s is local)' % repo}
        base = _origins.get(repo_uid)
        if base is None:
            base = ('', '')
            repo_path = next((x['path'] for x in self._catalog()['items'] if x['cat'] == 'repo' and x['uid'] == repo_uid.lower()), '')
            url, branch = _git_remote(repo_path) if repo_path else ('', '')
            if not url and '@' in repo and '/' not in repo:
                org, _, name = repo.partition('@')
                url = 'https://github.com/%s/%s' % (org, name)
            base = (url, branch or 'main', repo_path)
            _origins[repo_uid] = base
        url, branch = base[0], base[1]
        if word:
            url = word.rstrip('/')
        if not url:
            return {'kind': 'none', 'repo': repo, 'url': '', 'label': 'no origin known for %s' % repo}
        rel = ''
        repo_path = base[2] if len(base) > 2 else ''
        if repo_path and it['path']:
            try:
                rel = os.path.relpath(os.path.realpath(it['path']), os.path.realpath(repo_path)).replace(os.sep, '/')
                if rel.startswith('..'):
                    rel = ''
            except ValueError:
                rel = ''
        kind = 'github' if 'github.com' in url else 'url'
        full = url
        if rel and kind == 'github':
            full = '%s/tree/%s/%s' % (url, branch, '/'.join(urllib_quote(p) for p in rel.split('/')))
        label = url.split('://', 1)[-1]
        return {'kind': kind, 'repo': repo, 'url': full, 'repo_url': url, 'branch': branch, 'rel': rel, 'label': label}

    def _item(self, uid):
        """A catalog item this server shows, by UID (None when it is unknown or hidden - or when its folder is by now
        reached through a link that leaves its repository: the index's record may be older than the folder, and
        everything below - the detail, the files, the editor, the buttons - goes by this folder)."""
        it = self._catalog()['by_uid'].get(str(uid or '').strip().lower())
        if it is None or not _stays(it.get('wall'), it['path']):
            return None
        # by its UID: the item of an opened protected repository is a copy with its whole meta
        return next((x for x in self._visible() if x['uid'] == it['uid']), None)

    def _resolve_cref(self, text):
        """(UID, relative path, notice) for an artifact named from outside: `cref=<category>::<alias>,<UID>[/<path>]`,
        with or without the category's UID, the artifact's UID or the category, as the two UIDs alone
        (`cref=<category UID>::<artifact UID>`, what this page writes in its own address), or as {{{<cRef>}}}/<path> -
        the UID decides when it is there (a renamed artifact keeps it) and its category fits, else the category and
        the alias."""
        s = str(text or '').strip()
        m = re.match(r'^\{\{\{(.+?)\}\}\}(/.*)?$', s)
        if m:
            ref, rel = m.group(1), m.group(2) or ''
        else:
            # the path starts at the first '/' after the artifact part (an alias never holds a '/')
            i = s.find('::')
            j = s.find('/', i + 2 if i >= 0 else 0)
            ref, rel = (s[:j], s[j:]) if j >= 0 else (s, '')
        rel = rel.strip().strip('/')
        cat_part, art_part = ref.split('::', 1) if '::' in ref else ('', ref)
        cat_alias, cat_uid = split_cmeta_name(cat_part)
        alias, uid = art_part.strip(), ''
        if ',' in art_part:
            a, u = art_part.rsplit(',', 1)
            if UID_RE.match(u.strip()):
                alias, uid = a.strip(), u.strip().lower()
        elif cat_part and UID_RE.match(alias):        # <category UID>::<artifact UID>
            uid = alias.lower()
        it = self._item(uid) if uid else None
        if it is not None and _category_fits(it, cat_alias, cat_uid):
            return uid, rel, ''
        by_key = self._catalog()['by_key']
        # a category's UID, when the cRef carries one, decides alone (its alias beside it is a label)
        for key in ((cat_uid.strip().lower(),) if cat_uid.strip() else (cat_alias.strip().lower(),)):
            u = by_key.get((key, alias.lower())) if key else None
            if u and self._item(u) is not None:
                return u, rel, ''
        if not cat_part and alias:
            hits = [it['uid'] for it in self._visible() if it['alias_l'] == alias.lower()]
            if len(hits) == 1:
                return hits[0], rel, ''
        return '', rel, 'cref %s: no such artifact on this server (or it is hidden here)' % s

    def _artifact(self, uid, local, files_on, misc=None, as_at=''):
        """One artifact: its meta, its _desc, what it connects to and what it uses (resolved to the catalog), what
        connects to it (from the connection index), its commands, and where it lives elsewhere (its origin)."""
        cat = self._catalog()
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        by_uid, by_key = cat['by_uid'], cat['by_key']
        vis = self._visible()
        shown = set(x['uid'] for x in vis)
        desc, desc_file, size = _read_desc(it['path'], it.get('wall'))
        desc_out = desc
        if desc is not None and size > DESC_MAX_BYTES:
            desc_out = {'_note': '%s is %d bytes; only its keys are shown' % (desc_file, size),
                        '_keys': sorted(desc.keys())}
        # each entry with the category's UID of what it names (the page copies the full cRef); a connection declared
        # in the _cmeta (the layout before the _desc) says so: it is not changed through the _desc
        links = []
        for in_meta, src in ((False, (desc or {}).get('connections')), (True, it['meta'].get('connections'))):
            for cref in (str(x) for x in src if x) if isinstance(src, list) else ():
                ref = _parse_cref(cref)
                tuid = _resolve(ref, by_uid, by_key)
                t = by_uid.get(tuid) if tuid in shown else None
                links.append(dict({'cref': cref, 'uid': tuid if t else ref[3], 'alias': t['alias'] if t else ref[2],
                                   'cat': t['cat'] if t else '', 'cat_uid': t['cat_uid'] if t else ref[1],
                                   'found': t is not None}, **({'meta': True} if in_meta else {})))
        uses, seen = [], set()
        for c, a, u in _uses_refs(desc):
            if u in seen:
                continue
            seen.add(u)
            t = by_uid.get(u) if u in shown else None
            uses.append({'ref': '%s: %s,%s' % (c, a, u), 'uid': u, 'alias': t['alias'] if t else a,
                         'cat': t['cat'] if t else c, 'cat_uid': t['cat_uid'] if t else '', 'found': t is not None})
        ai_uses = []
        for ref in _ai_uses_refs(desc):
            tuid = _resolve(ref, by_uid, by_key)
            t = by_uid.get(tuid) if tuid in shown else None
            ai_uses.append({'cref': '%s,%s::%s,%s' % ref, 'uid': tuid if t else ref[3], 'alias': t['alias'] if t else ref[2],
                            'cat': t['cat'] if t else ref[0], 'cat_uid': t['cat_uid'] if t else ref[1], 'found': t is not None})
        incoming, n_in = [], 0
        if _conn['ready']:
            with _conn_lock:
                inn, used_by, read_by, outs = _conn['inn'], _conn['uses'], _conn.get('ai', {}), _conn.get('out', {})
            # what the artifacts of a protected repository this call opened declare (their _desc is sealed: the index
            # of every viewer does not hold it)
            extra = _protected_links(vis, by_uid, by_key)
            if extra:
                outs, used_by, read_by, _, inn = _with_protected_links(outs, used_by, read_by, {}, inn, extra)
            srcs = inn.get(it['uid'], ())
            # (2026-11-10, the user: "Connected with" and "Connected to" apart) conn: the source names this one in
            # its connections; mutual: both name each other - a connection of this artifact the other declares too
            rows = [{'uid': s, 'alias': by_uid[s]['alias'], 'cat': by_uid[s]['cat'], 'cat_uid': by_uid[s]['cat_uid'],
                     'uses': it['uid'] in used_by.get(s, ()), 'ai': it['uid'] in read_by.get(s, ()),
                     'conn': it['uid'] in outs.get(s, ())} for s in srcs if s in shown]
            mine = {l['uid'] for l in links if l.get('found')}
            for r in rows:
                r['mutual'] = r['conn'] and r['uid'] in mine
            back = {l['uid'] for l in links if l.get('found') and it['uid'] in outs.get(l['uid'], ())}
            for l in links:
                l['mutual'] = l['uid'] in back
            rows.sort(key=lambda x: (x['cat'].lower(), x['alias'].lower()))
            n_in, incoming = len(rows), rows[:INCOMING_MAX]
        mig = it['meta'].get('migrated_to')
        mig_uid = _cref_uid(mig)[0] if mig else ''
        ref = '%s,%s' % (it['alias'], it['uid'])
        cmd_cat = it['cat'] or 'category'
        # the commands are pasted into a shell: an alias with a space or another shell character is quoted
        # (double quotes work in cmd, PowerShell, bash and zsh)
        shell_ref = ref if re.fullmatch(r'[A-Za-z0-9._,@:+=/-]+', ref) else '"%s"' % ref
        # the category's own artifact (its definition), when this server shows it: the page of the category
        cat_item = by_uid.get(it['cat_uid'].lower())
        cat_def = {'uid': cat_item['uid'], 'alias': cat_item['alias'], 'repo': cat_item['repo'],
                   'name': str(cat_item['meta'].get('name') or ''), 'desc': str(cat_item['meta'].get('desc') or '')} \
            if cat_item and cat_item['uid'] in shown else None
        # The meta that is answered is the caller's own, at every level: `it['meta']` is the dictionary that the
        # catalogue keeps - for a call that holds the key of a protected repository, the one that the engine keeps
        # for the sealed meta -, and the label of the artifact is weighed on it. A caller in this process (another
        # page of the server) that changes what it was answered changes nothing of what is kept. The _desc of the
        # artifact is answered as a copy for the same reason: `desc_out` is the dictionary that this page keeps of
        # the file (_desc_cache), and the connections of the next answers are read from it.
        out = {'row': _row(it), 'repo_uid': it['repo_uid'], 'meta': copy.deepcopy(it['meta']), 'desc': copy.deepcopy(desc_out),
               'desc_file': desc_file, 'connections': links, 'uses': uses, 'ai_uses': ai_uses, 'incoming': incoming,
               'incoming_total': n_in, 'index': _conn_status(),
               'files': bool(files_on) and not SECRET_DIR_RE.search(it['cat']),
               # the editor: whether this viewer may save files here, and the name of the _cmeta file to edit
               'edit': bool(files_on) and self._edit_refused(it, misc, self._cserver_config()) == '',
               'can_create': self._edit_on(misc, self._cserver_config()) is not False,    # "+ Similar" on its page
               'meta_file': next((n for n in ('_cmeta.yaml', '_cmeta.json') if os.path.isfile(os.path.join(it['path'], n))), ''),
               'cref': '%s,%s::%s' % (it['cat'], it['cat_uid'], ref),
               'migrated_to_uid': mig_uid if mig_uid in shown else '',
               'origin': self._origin(it, misc), 'category': cat_def,
               'commands': ['cx %s find %s' % (cmd_cat, shell_ref),
                            'cx %s info %s' % (cmd_cat, shell_ref),
                            'cx %s read %s' % (cmd_cat, shell_ref),
                            'cx %s tags %s --add=<tag> --remove=<tag>' % (cmd_cat, shell_ref),
                            'cx %s update %s --meta.<key>=<value>' % (cmd_cat, shell_ref)]}
        # its dated records (as at the day the page reads: the entries up to it)
        dated = self._dated_of(it, as_at, out['files'])
        if dated:
            out['dated'] = dated
            # the values of it that wait for a person's word: a question of today, not of the day it is read as at
            waiting = [] if as_at else self._waiting_of(it, misc, self._cserver_config(), out['files'])
            if waiting:
                out['waiting'] = waiting
        # as at a day: the day, the day from which this artifact is known, and - its lists say what is declared
        # today - a mark on what they name that was not yet known then
        if as_at:
            days = (_conn.get('days') or {}) if _conn['ready'] else {}
            out['as_at'], out['known_from'], out['later'] = _iso(as_at), _iso(_known_from(it, days)), 0
            for entry in links + uses + ai_uses + incoming:
                t = by_uid.get(entry['uid']) if entry.get('uid') and entry.get('found', True) else None
                if t is not None and not _known(t, days, as_at):
                    entry['later'] = True
                    out['later'] += 1
        n_slides = len(_slides_of(desc))
        if n_slides:                                   # it holds slides of this page: its page and its detail offer them
            out['slides'] = n_slides
        if local:
            out['path'] = it['path']
        return out

    def _slides(self, ref, misc):
        """The slides of the artifact a cRef names: {cref, title, slides} - or the error a reader sees."""
        uid, _rel, notice = self._resolve_cref(ref)
        it = self._item(uid) if uid else None
        if it is None or (_is_registry(it) and not self._registry_open(misc, self._cserver_config())):
            return {'error': notice or 'slides: no such artifact on this server (or it is hidden here): %s' % str(ref or '').strip()}
        slides = _slides_of(_read_desc(it['path'], it.get('wall'))[0])
        if not slides:
            return {'error': '%s::%s holds no slides: its _desc has no list "slides" of {title, text, view}' % (it['cat'], it['alias'])}
        return {'cref': '%s::%s' % (it['cat_uid'].lower(), it['uid']), 'title': it['name'] or it['alias'], 'slides': slides}

    def _whole_cloud(self, params, repos, vis, these):
        """Everything in these repositories in the order of a graph without words (so that the page draws the same map
        whatever is lit on it), and `these` in any case: (the UIDs, the items before the day cut them)."""
        r = self._search(dict(params, q='', cats='', after='', before='', repos=','.join(repos), limit=1, offset=0, facets='0'), items=vis)
        found = [it['uid'] for it in r['_found']]
        have = set(found)
        return found + [u for u in these if u not in have], r['_whole']

    @staticmethod
    def _find_one(ref, scope):
        """The UID of the artifact a focus names - a cRef (<category UID>::<artifact UID>, what the pages write), a
        UID, alias,UID, or an alias (the first one in the scope) - or '' when the scope has no such artifact."""
        cat, cat_uid, alias, uid = _parse_cref(ref)
        if uid:
            return uid if uid in scope and _category_fits(scope[uid], cat, cat_uid) else ''
        a = alias.lower()
        for u, it in scope.items():
            if it['alias_l'] == a and (not (cat or cat_uid) or _name_matches(it['cat'], it['cat_uid'],
                                                                               cat_uid or cat)):
                return u
        return ''

    def _group_by(self, cfg, misc=None, group_keys=None):
        """What the Graph groups by here, [(word of the address, name)]: the category, the repository, the tag, the
        sensitivity label where the host's misc (group_sensitivity), else browse_group_sensitivity of the cserver
        config, switches it on (and the engine has labels), and the keys of the meta that the host's call names
        (group_keys), else its misc, else browse_group_keys of the config. Never what a request names."""
        labels = _flag((misc or {}).get('group_sensitivity'), _flag((cfg or {}).get('browse_group_sensitivity'), False))
        given = next((x for x in (group_keys, (misc or {}).get('group_keys'), (cfg or {}).get('browse_group_keys')) if x), None)
        by = list(GROUP_BY) + ([GROUP_LABELS] if labels and hasattr(self.cm.repos, 'effective_rank') else [])
        return by + [('key:' + k, name) for k, name in _group_keys(given)]

    def _ways(self, urls, misc, cfg, given=None):
        """The ways in this page draws for this viewer: [{id, name, kind, url, text, reads: '*' | [[alias, UID], ...] |
        None (nothing says it), through: [ids]}] - see "Ways in" above."""
        misc = misc or {}
        vis = self._visible(cfg)
        by_uid = {it['uid']: it for it in vis if it['cat_uid'].lower() == CATEGORY_UID}
        by_alias = {it['alias_l']: it for it in by_uid.values()}
        url_server = urls.get('url_server') or '/'
        page = str(urls.get('url') or '').rstrip('?&')
        own = not (misc.get('hosted') or misc.get('ctuning_server'))      # the engine's own server: what it offers is known
        me = {'name': 'browse' if own else str(cfg.get('browse_title') or '').strip() or PAGE_TITLE, 'kind': 'page', 'url': page, 'reads': '*',
              'text': 'This page: search, browse and graph every artifact its reader may see.', 'through': []}
        ways = [me]
        if own:
            r = self.cm.access({'category': 'cserver.projects', 'command': 'web', 'con': False, 'urls': dict(urls), 'misc': dict(misc),
                                'query': {'native_action': 'projects'}})
            for p in ((r.get('json') or {}).get('pages') or []) if r.get('return', 1) == 0 else []:
                it = by_uid.get(str(p.get('uid') or '').lower())
                if it is None or it['alias'] == 'cserver.browse':
                    continue
                uses = it['meta'].get('uses_categories')
                ways.append({'name': p['page'], 'kind': 'page', 'url': url_server + p['page'], 'through': [],
                             'text': str(p.get('name') or p.get('desc') or '')[:500],
                             'reads': list(uses.values()) if isinstance(uses, dict) and uses else None})
            ways += [{'name': 'Command line', 'kind': 'cli', 'url': '', 'reads': '*', 'through': [],
                      'text': 'cx <category> <command> ... in a terminal of this machine: any category, its artifacts and their files.'},
                     {'name': 'AI agent', 'kind': 'ai', 'url': '', 'reads': None, 'through': ['Command line', 'Python'],
                      'text': 'An AI agent on this machine works through the command line and Python: what they reach, it reaches.'},
                     {'name': 'Python', 'kind': 'python', 'url': '', 'reads': '*', 'through': [],
                      'text': 'CMeta().access({"category": ..., "command": ...}): the same commands from a program.'},
                     {'name': 'HTTP (JSON)', 'kind': 'api', 'url': page + '?native_action=options', 'reads': '*', 'through': [],
                      'text': 'What this page shows, as JSON: ?native_action=search, artifact or graph with the words of its address.'}]
        for w in _ways_given(next((x for x in (given, misc.get('ways_in'), cfg.get('browse_ways_in')) if x), None)):
            same = [i for i, x in enumerate(ways) if x['name'].lower() == w['name'].lower()]
            if same:
                ways[same[0]] = w
            else:
                ways.append(w)
        ids, out = {}, []
        for w in ways[:WAYS_MAX]:
            ids[w['name'].lower()] = '__way__' + w['name'].lower()
        for w in ways[:WAYS_MAX]:
            reads = w['reads']
            if isinstance(reads, list):                    # the categories by their UIDs, else names - those this viewer sees
                found = []
                for ref in reads:
                    alias, uid = split_cmeta_name(str(ref))
                    it = by_uid.get(str(uid or '').lower()) or by_alias.get(str(alias or '').lower())
                    if it is not None and [it['alias'], it['uid']] not in found:
                        found.append([it['alias'], it['uid']])
                reads = found
            out.append(dict(w, id=ids[w['name'].lower()], reads=reads,
                            through=[ids[t.lower()] for t in w['through'] if t.lower() in ids and t.lower() != w['name'].lower()]))
        return out

    def _labels(self):
        """What says the sensitivity label of an artifact, as the engine weighs it: its repository's, or its own where
        that is higher (the record of a repository: that repository's). Where neither declares one, the default counts -
        and the label says that nobody chose it: "public (no label)"."""
        from cmeta.repos import sensitivity_label, sensitivity_rank
        repos = self.cm.repos
        silent = {str(x['uid'] or '').lower() for x in repos.scope_table() if x['from'] == 'default'}

        def label_of(it):
            parts = {'repo_alias': it['repo'], 'repo_uid': it['repo_uid']}
            if _is_registry(it):
                parts = {'repo_alias': it['alias'], 'repo_uid': it['uid']}
            rank = repos.effective_rank(parts, it['meta'])
            said = sensitivity_rank(it['meta'].get('sensitivity'))
            chosen = str(parts['repo_uid'] or '').lower() not in silent or (said is not None and said >= rank)
            return sensitivity_label(rank) + ('' if chosen else NO_LABEL)

        return label_of

    def _cloud(self, asked, offered, cfg):
        """The repositories (values of a picker) of what may stand around the results of a graph: those the host lets the
        page search, else those asked for when they are "all but some", else all but the ones unticked here by default
        that the address does not name."""
        if offered:
            return list(offered)
        if all(x.startswith('-') or x == '*' for x in asked):
            return list(asked)
        named = {x.lower() for x in asked}
        return ['-' + x for x in _list(cfg.get('browse_untick_repos')) if x.lower() not in named]

    def _graph(self, params, group_by=None, offered=None, ways=None):
        """The graph of the query, or of everything within depth hops of a focus: the artifacts (a fair sample
        when there are more than max_nodes), their categories, the cMeta node, and the connections and uses
        between what is drawn - with the notices and the timings of every stage."""
        T, t0 = {}, time.monotonic()
        cat = self._catalog()
        T['catalog'] = int((time.monotonic() - t0) * 1000)

        t1 = time.monotonic()
        th = self._conn_start()
        if th is not None and _conn_behind():        # the first build, or one after an index change or a reload:
            th.join(INDEX_WAIT)                      # wait for it (a routine refresh is not waited for)
        T['index'] = int((time.monotonic() - t1) * 1000)
        if not _conn['ready']:
            return {'error': 'the connections are still being read (%d of %d artifacts) - try again in a moment'
                             % (_conn['done'], _conn['total']), 'index': _conn_status()}
        with _conn_lock:
            out, uses, ai, adj = _conn['out'], _conn['uses'], _conn.get('ai', {}), _conn['adj']

        t2 = time.monotonic()
        by_uid = cat['by_uid']
        vis = self._visible()
        extra = _protected_links(vis, by_uid, cat['by_key'])
        if extra:                                    # a protected repository this call opened: its own connections
            out, uses, ai, adj, _ = _with_protected_links(out, uses, ai, adj, {}, extra)
        ui_repos, ui_cats = _list(params.get('repos')), _list(params.get('cats'))
        scope = {it['uid']: it for it in vis
                 if (not ui_repos or _picked(it['repo'], it['repo_uid'], ui_repos))
                 and (not ui_cats or _picked(it['cat'], it['cat_uid'], ui_cats))}
        # as at a day: the scope is what was known then - a focus follows the connections through those alone
        as_at = _as_at(params.get('as_at'))
        days = _conn.get('days') or {}
        whole_scope = scope
        if as_at:
            scope = {u: it for u, it in scope.items() if _known(it, days, as_at)}
        show_cats = _flag(params.get('categories'), True)
        show_core = show_cats and _flag(params.get('core'), False)
        show_iso = _flag(params.get('isolated'), False)
        # groups: every result in one node per category, repository or tag - the artifacts of the opened ones drawn
        group = str(params.get('group') or '').strip()
        group = group if group.startswith('key:') else group.lower()
        group_name = dict(group_by or GROUP_BY).get(group, '')
        group = group if group_name else ''
        if group:
            show_cats = show_core = False
            show_iso = True                              # a group holds what connects to nothing too
        grow = _flag(params.get('neighbors'), False)
        # what stands around the results: nothing, what connects to them, or the whole cloud with the results marked
        around = str(params.get('around') or '').strip().lower()
        around = around if around in ('only', 'linked', 'all') else ''
        lit, hits, cloud = around == 'all', set(), scope
        cloud_repos = self._cloud(ui_repos, _list((offered or {}).get('repos')), self._cserver_config()) if around else []
        if around in ('linked', 'all'):
            cloud = {it['uid']: it for it in vis if (not cloud_repos or _picked(it['repo'], it['repo_uid'], cloud_repos))
                     and (not as_at or _known(it, days, as_at))}
        everything = str(params.get('max_nodes') or '').strip().lower() == 'all'
        max_nodes = GRAPH_MAX if everything else _int(params.get('max_nodes'), GRAPH_MAX if lit else GRAPH_DEFAULT, 10, GRAPH_MAX)
        depth = _int(params.get('depth'), 2, 1, DEPTH_MAX)
        focus = str(params.get('focus') or '').strip()

        layer, rank, notices = {}, {}, []
        start, focus_next, grown, left_out = '', 0, 0, ''
        view = None                                    # the view before the day cut it: the items whose days the slider stops at
        if focus:
            start = self._find_one(focus, scope)
            if as_at:                                  # what the focus reaches on any day
                first = start or self._find_one(focus, whole_scope)
                reach, front = ({first} if first else set()), ([first] if first else [])
                for d in range(depth):
                    nxt = []
                    for u in front:
                        for v in adj.get(u, ()):
                            if v in whole_scope and v not in reach:
                                reach.add(v)
                                nxt.append(v)
                    front = nxt
                view = [whole_scope[u] for u in reach]
            if start:
                layer[start] = 0
                frontier = [start]
                for d in range(1, (0 if around in ('only', 'all') else depth) + 1):
                    nxt = []
                    for u in frontier:
                        for v in adj.get(u, ()):
                            if v in scope and v not in layer:
                                layer[v] = d
                                nxt.append(v)
                    frontier = nxt
                    if not nxt:
                        break
                focus_next = len({v for u in frontier for v in adj.get(u, ()) if v in scope and v not in layer})
                # what the pickers leave out within reach (2026-11-09: an archive unticked by default hid an artifact's
                # own connection, and the graph said nothing of it)
                shown = set(it['uid'] for it in vis)
                left = {v for u in layer if layer[u] < depth for v in adj.get(u, ()) if v not in scope and v in shown} \
                    if around in ('', 'linked') else ()
                if left:
                    why = Counter(('the repository ' + by_uid[v]['repo']) if ui_repos and not _picked(by_uid[v]['repo'], by_uid[v]['repo_uid'], ui_repos)
                                  else ('the category ' + by_uid[v]['cat']) for v in left)
                    left_out = ('Left out by the pickers: %d more artifact%s within %d hop%s (%s) - tick %s to see %s.'
                                % (len(left), '' if len(left) == 1 else 's', depth, '' if depth == 1 else 's',
                                   ', '.join('%s: %d' % kv for kv in why.most_common()), 'it' if len(why) == 1 else 'them',
                                   'it' if len(left) == 1 else 'them'))
            cand = sorted(layer, key=lambda u: layer[u])
            if lit and start:                              # the artifact in the whole cloud
                hits, (cand, view) = {start}, self._whole_cloud(params, cloud_repos, vis, [start])
                scope = dict(cloud, **scope)
            if view is None:
                view = [scope[u] for u in cand]
        else:
            r = self._search(dict(params, limit=1, offset=0, facets='0'), items=vis)
            cand = [it['uid'] for it in r['_found']]
            view = r['_whole']
            scope = dict(cloud, **scope) if around else scope
            if lit:
                hits, (cand, view) = set(cand), self._whole_cloud(params, cloud_repos, vis, cand)
                lit = len(hits) < len(cand)                # (everything matches: nothing to light up)
            rank = {u: i for i, u in enumerate(cand)}
            if around == 'linked' or (grow and not around and len(cand) < len(scope)):
                chosen = set(cand)
                for u in list(cand):
                    for v in adj.get(u, ()):
                        if v in cloud and v not in chosen:
                            chosen.add(v)
                            layer[v] = 1                   # sampled after the results themselves
                            cand.append(v)
                            grown += 1
        matched = len(cand) - grown
        # the groups of the results; the artifacts drawn are those of the opened ones
        gof, glabel, gsize, gorder, gopen, cand_all = {}, {}, Counter(), [], [], cand
        if group:
            label_of = self._labels() if group == 'sensitivity' else None
            may = {u: _groups_of(scope[u], group, label_of) for u in cand}
            carried = Counter(k for u in cand for k in {x[0] for x in may[u]})
            for u in cand:                               # of several tags or values: the one most of the results carry
                gof[u], label = min(may[u], key=lambda x: (-carried[x[0]], x[0])) if may[u] else ('-', '(no %s)' % group_name)
                glabel.setdefault(gof[u], label)
            gsize = Counter(gof.values())
            gorder = sorted(gsize, key=lambda k: (-gsize[k], glabel[k].lower(), k))
            if len(gorder) > GROUPS_MAX:                 # the smallest groups fold into one node
                rest = set(gorder[GROUPS_MAX - 1:])
                for u in cand:
                    if gof[u] in rest:
                        gof[u] = GROUP_REST
                glabel[GROUP_REST] = '%d smaller groups' % len(rest)
                gsize = Counter(gof.values())
                gorder = gorder[:GROUPS_MAX - 1] + [GROUP_REST]
            if group == 'sensitivity':                   # the labels in their own order, the most open first
                from cmeta.repos import SENSITIVITY_LEVELS
                level = {x + end: (i, end) for i, x in enumerate(SENSITIVITY_LEVELS) for end in ('', NO_LABEL)}
                gorder.sort(key=lambda k: level.get(glabel[k], (99, '')))
            asked = [str(x).lower() for x in _list(params.get('open'))]
            gopen = [k for k in dict.fromkeys(asked) if k in gsize and k != GROUP_REST]
            cand = [u for u in cand if gof[u] in gopen]
        T['select'] = int((time.monotonic() - t2) * 1000)

        t3 = time.monotonic()
        cset = set(cand)
        deg = {u: sum(1 for v in adj.get(u, ()) if v in cset) for u in cand}
        iso_hidden = 0
        if not show_cats and not show_iso:                 # nothing to hang an unconnected artifact on
            keep = [u for u in cand if deg[u] or u == start]
            iso_hidden, cand = len(cand) - len(keep), keep
        capped = 0
        if len(cand) > max_nodes:
            gdeg = {u: len(adj.get(u, ())) for u in cand}
            tier = {u: 0 if u in hits else 1 for u in cand} if lit else layer      # lit: the results first
            picked = _fair_sample(cand, by_uid, tier, deg, gdeg, rank, max_nodes)
            capped = len(cand) - len(picked)
        else:
            picked = cand

        drawn = set(picked)
        links, pairs = [], set()
        for u in picked:                                   # uses: directed, drawn once with an arrow
            for v in uses.get(u, ()):
                if v in drawn:
                    links.append({'s': u, 't': v, 'k': 'uses'})
                    pairs.add((u, v) if u < v else (v, u))
        for u in picked:                                   # ai_uses: directed too (whose memory an artifact reads)
            for v in ai.get(u, ()):
                if v in drawn:
                    links.append({'s': u, 't': v, 'k': 'ai'})
                    pairs.add((u, v) if u < v else (v, u))
        for u in picked:
            for v in out.get(u, ()):
                p = (u, v) if u < v else (v, u)
                if v in drawn and p not in pairs:
                    pairs.add(p)
                    links.append({'s': u, 't': v, 'k': 'link'})
        n_uses = sum(1 for x in links if x['k'] == 'uses')
        n_ai = sum(1 for x in links if x['k'] == 'ai')
        n_links = len(links) - n_uses - n_ai
        ddeg = Counter()
        for x in links:
            ddeg[x['s']] += 1
            ddeg[x['t']] += 1

        nodes = []
        if show_core:
            nodes.append({'id': '__cmeta__', 'kind': 'core', 'label': 'cMeta'})
        per_cat, cat_alias = Counter(), {}
        for u in picked:
            cuid = by_uid[u]['cat_uid'].lower()
            per_cat[cuid] += 1
            cat_alias[cuid] = by_uid[u]['cat']
        if show_cats:
            in_scope = Counter(it['cat_uid'].lower() for it in scope.values())
            shown = set(it['uid'] for it in vis)           # a category node opens the category artifact
            for cuid, n in per_cat.most_common():
                nodes.append({'id': '__cat__' + cuid, 'kind': 'category', 'label': cat_alias[cuid],
                              'cat': cat_alias[cuid], 'uid': cuid if cuid in shown else '',
                              'n': n, 'total': in_scope[cuid]})
                if lit:                                    # how many of its artifacts drawn are results
                    nodes[-1]['m'] = sum(1 for u in picked if u in hits and by_uid[u]['cat_uid'].lower() == cuid)
                if show_core:
                    links.append({'s': '__cmeta__', 't': '__cat__' + cuid, 'k': 'core'})
        seen = {it['uid']: it for it in vis}         # (with the whole meta of what this call opened: a node's name)
        for u in picked:
            it = seen.get(u) or by_uid[u]
            n = {'id': u, 'kind': 'artifact', 'label': it['alias'], 'cat': it['cat'], 'cat_uid': it['cat_uid'].lower(),
                 'repo': it['repo'], 'deg': ddeg[u]}
            if it['name'] and it['name'] != it['alias']:
                n['name'] = it['name']
            if u in hits:
                n['m'] = 1
            if focus and u in layer and not (lit and u != start):
                n['hop'] = layer[u]
            elif u in layer:
                n['added'] = 1
            nodes.append(n)
            if show_cats:
                links.append({'s': '__cat__' + it['cat_uid'].lower(), 't': u, 'k': 'member'})
        n_glinks = 0
        if group:
            # a group node for every group, the opened ones joined to their artifacts. A line between two groups
            # says how many pairs of their artifacts connect (each pair once), whether a group is opened or not; an
            # artifact drawn has a line of its own to each other group it connects into (what it connects to there
            # is not drawn) - between two artifacts drawn, their own line is there already
            inner, between, own, met = Counter(), Counter(), Counter(), set()
            timeline = _flag(params.get('timeline'), False)       # for Play: what is known from each day on
            from_day = {u: _known_from(scope[u], days) or '00000000' for u in cand_all} if timeline else {}
            since = {}                                            # a line -> how many pairs are known from each day on
            for u in cand_all:
                for table in (uses, ai, out):
                    for v in table.get(u, ()):
                        if v == u or v not in gof:
                            continue
                        pair = (u, v) if u < v else (v, u)
                        if pair in met:
                            continue
                        met.add(pair)
                        a, b = '__grp__' + gof[u], '__grp__' + gof[v]
                        if a == b:
                            inner[a] += 1                # inside one group
                            continue
                        pair_of = [(a, b) if a < b else (b, a)]
                        between[pair_of[0]] += 1
                        if (u in drawn) != (v in drawn):
                            pair_of.append((u, b) if u in drawn else (v, a))
                            own[pair_of[1]] += 1
                        for p in pair_of if timeline else ():
                            since.setdefault(p, Counter())[max(from_day[u], from_day[v])] += 1
            for (a, b), w in sorted(between.items()) + sorted(own.items()):
                links.append(dict({'s': a, 't': b, 'k': 'glink', 'w': w}, **({'ws': _upto(since[(a, b)])} if timeline else {})))
            n_glinks = len(between)
            gnodes = []
            ghits = Counter(gof[u] for u in hits if u in gof)
            gdays = {}
            for u in cand_all if timeline else ():
                gdays.setdefault(gof[u], Counter())[from_day[u]] += 1
            for key in gorder:
                gid = '__grp__' + key
                gn = {'id': gid, 'kind': 'group', 'label': glabel[key], 'cat': glabel[key], 'n': gsize[key],
                      'key': key, 'by': group}
                if lit:
                    gn['m'] = ghits[key]
                if timeline:
                    gn['ds'] = _upto(gdays[key])
                if key in gopen:
                    gn['open'] = 1
                if inner[gid]:
                    gn['inner'] = inner[gid]
                if key == GROUP_REST:
                    gn['rest'] = 1
                gnodes.append(gn)
            nodes[0:0] = gnodes
            for u in picked:
                links.append({'s': '__grp__' + gof[u], 't': u, 'k': 'member'})
        # the ways in, after everything else: each joined to the categories it reads among those drawn (grouped by
        # category: to their groups), and to the ways it works through
        if ways:
            at = {'__cat__' + c: '__cat__' + c for c in per_cat} if show_cats else \
                {'__cat__' + k: '__grp__' + k for k in gorder if k != GROUP_REST} if group == 'category' else {}
            for w in ways:
                nodes.append({'id': w['id'], 'kind': 'way', 'label': w['name'], 'cat': 'ways in', 'way': w['kind'], 'url': w['url'],
                              'text': w['text'], 'reads': w['reads']})
                every = w['reads'] == '*'
                for c in list(at) if every else ['__cat__' + x[1] for x in w['reads'] or []]:
                    if c in at:
                        links.append(dict({'s': w['id'], 't': at[c], 'k': 'reads'}, **({'all': 1} if every else {})))
                links += [{'s': w['id'], 't': t, 'k': 'reads'} for t in w['through']]
        # the days of the view (the slider's stops), and - where there are some, or a day is set - the day from
        # which each node drawn is known and how many days of dated records it has up to the day
        info = self._as_at_info(view or [], as_at, matched)
        if info.get('n') or as_at:
            for n in nodes:
                if n['kind'] != 'artifact':
                    continue
                kf = _known_from(scope[n['id']], days)
                if kf:
                    n['d'] = kf
                if days.get(n['id']):
                    n['dn'] = len([x for x in days[n['id']] if x <= as_at]) if as_at else len(days[n['id']])
        T['graph'] = int((time.monotonic() - t3) * 1000)

        n_drawn = len(picked)
        if focus and not start and as_at and self._find_one(focus, whole_scope):
            notices.append('Nothing to focus on as at %s: "%s" was not yet known that day.' % (_iso(as_at), focus))
        elif focus and not start:
            notices.append('Nothing to focus on: "%s" is not an artifact this page shows (hidden, outside the '
                           'pickers, or not in the index).' % focus)
        elif start:
            if around in ('only', 'all'):
                notices.append('%s%s: %d artifact%s connect%s to it.' % (
                    by_uid[start]['alias'], ' in the whole cloud' if lit else ' alone', focus_next, '' if focus_next == 1 else 's',
                    's' if focus_next == 1 else ''))
            else:
                notices.append('Focused on %s: %d artifact%s within %d hop%s. %s The query words are not applied '
                               'while focused; the pickers are.' %
                               (by_uid[start]['alias'], len(layer), '' if len(layer) == 1 else 's', depth,
                                '' if depth == 1 else 's',
                                ('One more hop would add %d.' % focus_next) if focus_next else
                                'Nothing further is reachable.'))
            if left_out:
                notices.append(left_out)
        elif not matched or (lit and not hits):
            notices.append('Nothing matches the query.')
        if capped:
            notices.append('Showing %d of %d artifacts: "nodes" is %d. The sample is spread evenly across '
                           'categories, the best connected first%s - %s narrow the query.'
                           % (n_drawn, n_drawn + capped, max_nodes, ' (what matches before the rest)' if lit else '',
                              'this page draws no more:' if max_nodes >= GRAPH_MAX else 'raise "nodes", tick "all", or'))
        if iso_hidden and not n_drawn:
            notices.append('Nothing to draw: categories are off and none of the %d artifacts connects to '
                           'another one here. Tick "categories" to group them, or "isolated" to show them as '
                           'dots.' % iso_hidden)
        elif iso_hidden:
            notices.append('%d artifact%s that connect%s to nothing drawn %s hidden - tick "isolated" to show '
                           'them.' % (iso_hidden, '' if iso_hidden == 1 else 's', 's' if iso_hidden == 1 else '',
                                      'is' if iso_hidden == 1 else 'are'))
        status = _conn_status()
        if status['stale']:
            notices.append('The connections are being read again after an index change; these are as of %s.'
                           % status['built'])
        if status['error']:
            notices.append('The connections could not all be read: %s' % status['error'])
        T['server'] = int((time.monotonic() - t0) * 1000)
        return {'nodes': nodes, 'links': links,
                'cats': [[cat_alias[c], n, c] for c, n in per_cat.most_common()],
                'stats': dict({'matched': matched, 'drawn': n_drawn, 'capped': capped, 'grown': grown,
                               'isolated_hidden': iso_hidden, 'links': n_links, 'uses': n_uses, 'ai_uses': n_ai,
                               'categories': len(per_cat), 'scope': len(scope)},
                              **dict({'groups': len(gorder), 'opened': len(gopen), 'glinks': n_glinks} if group else {},
                                     **dict({'hits': len(hits)} if lit else {}, **({'ways': len(ways)} if ways else {})))),
                'lit': lit,
                'groups': [[glabel[k], gsize[k], k, 1 if k in gopen else 0] for k in gorder],
                'as_at': info,
                'focus': ({'uid': start, 'alias': by_uid[start]['alias'], 'cat': by_uid[start]['cat'],
                           'depth': depth, 'next': focus_next} if start else None),
                'notices': notices, 'timing': T, 'index': status,
                'options': dict({'categories': show_cats, 'core': show_core, 'isolated': show_iso,
                                 'neighbors': grow, 'max_nodes': max_nodes, 'depth': depth},
                                **dict({'group': group, 'group_name': group_name, 'open': gopen} if group else {},
                                       **({'around': around} if around else {})))}

    # ------------------------------------------------------------ the file browser
    def _files(self, uid, limit):
        """The files of an artifact folder: _cmeta and _desc first, then READMEs, the top level, the rest."""
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        if SECRET_DIR_RE.search(it['cat']):
            return {'error': 'not shown: this artifact is in a category that holds keys or secrets'}
        root = os.path.realpath(it['path'])
        if not os.path.isdir(root):
            return {'error': 'the folder of this artifact is missing'}
        limit = _int(limit, FILES_DEFAULT, 5, 2000)
        rels, dirs, more = [], [], False
        wall, left = it.get('wall'), 0
        for dp, dns, fns in _prw().walk(root):
            # a folder that is a link leaving the repository is neither listed nor entered (a junction was entered)
            inside = [d for d in dns if _stays(wall, os.path.join(dp, d), below=dp)]
            left += len(dns) - len(inside)
            dns[:] = sorted(d for d in inside if not _secret_dir(d))
            for d in dns:                        # the folders too (empty ones as well): the tree, and "delete"
                dirs.append(os.path.relpath(os.path.join(dp, d), root).replace(os.sep, '/'))
            for fn in sorted(fns):
                if not _secret_file(fn):
                    rels.append(os.path.relpath(os.path.join(dp, fn), root).replace(os.sep, '/'))
            if len(rels) >= FILES_SCAN_MAX:
                more = True
                break

        def order(rel):
            name = rel.rsplit('/', 1)[-1]
            top = '/' not in rel
            return (0 if top and name in META_FILES else 1 if name.upper().startswith('README') else
                    2 if top else 3, rel.lower())

        rels.sort(key=order)
        files = []
        for rel in rels[:limit]:
            full = os.path.join(root, *rel.split('/'))
            try:
                # a file that is a link leaving the repository is not listed: its size and time are another place's
                # (the file itself was never given: _file takes nothing from outside the artifact's folder)
                st = _prw().stat(full) if (_is_link is None or not os.path.lexists(full)) else os.lstat(full)
                if _is_link is not None and _is_link(st=st):
                    if not _stays_in_repo(wall, full, st=st):
                        left += 1
                        continue
                    st = os.stat(full)
            except OSError:
                continue
            files.append({'rel': rel, 'size': st.st_size, 'kind': _file_kind(rel.rsplit('/', 1)[-1]),
                          'mtime': time.strftime('%Y-%m-%d %H:%M', time.localtime(st.st_mtime))})
        out = {'uid': it['uid'], 'total': len(rels) - left, 'more': more, 'limit': limit, 'files': files, 'dirs': dirs[:limit]}
        if left:
            out['links_left_out'] = left         # links that leave the repository: not followed, not listed
        return out

    def _file(self, uid, rel):
        """One file of an artifact folder: text inline (the first 512 KB), a PDF or an image as base64."""
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        if SECRET_DIR_RE.search(it['cat']):
            return {'error': 'not shown: this artifact is in a category that holds keys or secrets'}
        rel = str(rel or '').replace('\\', '/')
        parts = rel.split('/')
        if not rel or rel.startswith('/') or ':' in rel or any(p in ('', '.', '..') for p in parts):
            return {'error': 'rel must be a path inside the folder of the artifact'}
        if any(_secret_dir(p) for p in parts[:-1]) or _secret_file(parts[-1]):
            return {'error': 'not shown: the file looks like a key or a secret'}
        root = os.path.realpath(it['path'])
        full = os.path.realpath(os.path.join(root, *parts))
        if not os.path.normcase(full).startswith(os.path.normcase(root.rstrip('\\/') + os.sep)) \
                or not _prw().isfile(full):
            return {'error': 'no such file in this artifact'}
        size = _prw().getsize(full)
        ext = os.path.splitext(full)[1].lower()
        if ext in BINARY_MIME:
            if size > BINARY_CAP:
                return {'rel': rel, 'kind': 'other', 'size': size,
                        'note': 'over %d MB - open it on the machine itself' % (BINARY_CAP // (1024 * 1024))}
            with _prw().open(full, 'rb') as f:
                data = f.read()
            return {'rel': rel, 'kind': 'binary', 'mime': BINARY_MIME[ext], 'size': size,
                    'b64': base64.b64encode(data).decode('ascii')}
        with _prw().open(full, 'rb') as f:
            raw = f.read(TEXT_CAP + 1)
        truncated, raw = len(raw) > TEXT_CAP, raw[:TEXT_CAP]
        if b'\x00' in raw[:4096] and ext not in TEXT_EXT:
            return {'rel': rel, 'kind': 'other', 'size': size,
                    'note': 'a binary file (%s); not shown' % (ext or 'no extension')}
        try:
            text = raw.decode('utf-8')
            utf8 = True
        except UnicodeDecodeError:
            text = raw.decode('latin-1')
            utf8 = False
        out = {'rel': rel, 'kind': 'text', 'size': size, 'truncated': truncated, 'text': text}
        if utf8 and not truncated:
            out['stamp'] = _fingerprint(raw)           # for the editor: the file as it was read, whole
        return out

    @staticmethod
    def _client_local(misc):
        """True when the request came straight from the server's own machine: the engine cserver says so in
        misc (the real peer address, no proxy header, and a Host that names this machine)."""
        return bool((misc or {}).get('client_local'))

    def _file_index_manage(self, misc, cfg):
        """Who may refresh, rebuild or clear the file index and read its statistics (which name the files and folders
        of every repository): a browser on the server's own machine; a person a host names (misc.file_index_manage:
        the owners and admins of a site that signs its readers in - every other reader searches the index without
        seeing beyond the repositories they may read); or everyone the server lets in when the cserver config opens
        the file browser to them (browse_files: yes - a personal server)."""
        if self._client_local(misc) or (misc or {}).get('file_index_manage') is True:
            return True
        return str(cfg.get('browse_files') or '').strip().lower() in ('yes', 'on', 'true', '1', 'all')

    def _registry_open(self, misc, cfg):
        """Whether the registry records of the repositories (the artifacts of the category repo: the folder of one
        is the whole repository, so its files are every file of that repository) are served to this request: to a
        browser on the server's own machine, or on a personal server whose config opens the file browser to
        everyone it lets in (browse_files: yes) - and never under a scope. A host that opens the file browser to
        its signed-in readers (misc.browse_files) does not open the registry with it."""
        if _scoped(self.cm.repos):
            return False
        return self._client_local(misc) or str(cfg.get('browse_files') or '').strip().lower() in ('yes', 'on', 'true', '1', 'all')

    def _files_on(self, misc, cfg):
        """The file browser: the cserver config decides (browse_files yes / no); without a word from it, a host that
        signs its readers in may open it for them (misc.browse_files, with the scope of each request hiding what
        they may not read); else a browser on the server's own machine only."""
        v = str(cfg.get('browse_files') or '').strip().lower()
        if v in ('yes', 'on', 'true', '1', 'all'):
            return True
        if v in ('no', 'off', 'false', '0', 'none'):
            return False
        if (misc or {}).get('browse_files') is True:
            return True
        return self._client_local(misc)

    def _open_on(self, misc, cfg):
        """The open buttons: only for a browser on the server's own machine (there is no setting that offers them
        to the network: they start programs on this machine), unless browse_open turns them off."""
        if str(cfg.get('browse_open') or '').strip().lower() in ('no', 'off', 'false', '0', 'none'):
            return False
        return self._client_local(misc)

    def _open(self, uid, what, misc, cfg, dry=False, rel=None):
        """Open the folder of an artifact this page shows in the file manager, a shell or Far, on this machine - at a
        file inside it when rel names one (the file a search found: Far's cursor on it, selected in Explorer / Finder,
        a shell in its folder)."""
        if not self._open_on(misc, cfg):
            return {'error': 'opening folders is for a browser on the server\'s own machine (browse_open in the '
                             'cserver config can turn it off there too)'}
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        what = str(what or 'folder').strip().lower()
        if what not in OPEN_WHAT:
            return {'error': 'what must be one of %s' % ', '.join(OPEN_WHAT)}
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        if SECRET_DIR_RE.search(it['cat']):
            return {'error': 'not opened: this artifact is in a category that holds keys or secrets'}
        path = os.path.realpath(it['path'])
        if not os.path.isdir(path):
            return {'error': 'the folder of this artifact is missing'}
        file = None
        rel = str(rel or '').replace('\\', '/').strip('/')
        if rel:
            parts = rel.split('/')
            full = os.path.realpath(os.path.join(path, *parts))
            # a file inside the artifact, not a key, not in a folder of keys: else the artifact's folder, as before
            if (not any(p in ('', '.', '..') for p in parts) and full.startswith(path.rstrip('\\/') + os.sep)
                    and os.path.isfile(full) and not SECRET_FILE_RE.search(parts[-1])
                    and not any(SECRET_DIR_RE.search(p) for p in parts[:-1])):
                file, path = full, os.path.dirname(full)
        argv, err = _open_cmd(what, path, cfg, file)
        if argv is None:
            return {'error': err}
        if not dry:
            _launch(argv, path)
        return {'opened': what, 'path': path, 'file': file or '', 'cmd': argv, 'dry': bool(dry)}

    # ------------------------------------------------------------ the editor
    def _edit_on(self, misc, cfg):
        """Who may save: the cserver config decides (browse_edit yes / no); without a word from it, a host that
        signs its readers in says per request what each may write (misc.browse_edit: True = everything they see,
        a list = those repositories - aliases, UIDs or patterns: an admin, a write grant); else a browser on the
        server's own machine only. True, False, or the list of repository patterns."""
        v = str(cfg.get('browse_edit') or '').strip().lower()
        if v in ('no', 'off', 'false', '0', 'none'):
            return False
        if v in ('yes', 'on', 'true', '1', 'all'):
            return True
        grant = (misc or {}).get('browse_edit')
        if grant is True:
            return True
        if grant:
            return _patterns(grant)
        return self._client_local(misc)

    def _edit_refused(self, it, misc, cfg, word=False):
        """'' when this viewer may save files of this artifact, else why not. word: may say which value of it is right -
        the same people, and in a protected repository those who hold its key."""
        on = self._edit_on(misc, cfg)
        if on is False:
            return ('editing is off here: it is for a browser on the server\'s own machine, or a reader the host '
                    'lets write (browse_edit in the cserver config changes that)')
        if on is not True and not (_matches_any(it['repo'], on) or _matches_any(it['repo_uid'], on)):
            return 'you may not write to the repository %s' % (it['repo'] or '(registry)')
        if it['repo'] or it['repo_uid']:
            why = _write_scope_refused(self.cm.repos, it['repo'], it['repo_uid'], word)
            if why:
                return 'you may not write to the repository %s (%s)' % (it['repo'] or it['repo_uid'], why)
        if SECRET_DIR_RE.search(it['cat']):
            return 'not editable: this artifact is in a category that holds keys or secrets'
        return ''

    def _edit_fields(self, out, uid, misc, cfg):
        """What the editor needs with a listing or a file: whether this viewer may save here, which files the
        editor may add (none of that name yet), and for a file whether it is editable (text, whole, UTF-8)."""
        it = self._item(uid)
        if 'error' in out or it is None:
            return
        may = self._edit_refused(it, misc, cfg) == ''
        out['edit'] = may
        if 'files' in out:
            have = {f['rel'].lower() for f in out['files']}
            has_desc = '_desc.yaml' in have or '_desc.json' in have
            out['can_add'] = [x for x in EDIT_NEW if may and x.lower() not in have and not (x == '_desc.yaml' and has_desc)]
        if 'stamp' in out:
            out['editable'] = may

    def _target(self, uid, rel, misc, cfg, folder=False, word=False):
        """What save, mkdir and delete share: the request came from a page of this server, the artifact is shown
        here, the viewer may write to it, and rel is a path inside its folder that the page would show (no key-like
        file, no secret or dot folder). {'it', 'root', 'full', 'parts', 'rel'}, or {'error': why}."""
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        why = self._edit_refused(it, misc, cfg, word)
        if why:
            return {'error': why}
        rel = str(rel or '').replace('\\', '/').strip().strip('/')
        parts = rel.split('/')
        if not rel or ':' in rel or any(p in ('', '.', '..') for p in parts):
            return {'error': 'rel must be a path inside the folder of the artifact'}
        if any(_secret_dir(p) for p in parts[:-1]) or (_secret_dir(parts[-1]) if folder else _secret_file(parts[-1])):
            return {'error': 'refused: a name the page never shows (a key, a secret, a dot-file or dot-folder)'}
        root = os.path.realpath(it['path'])
        full = os.path.realpath(os.path.join(root, *parts))
        if not os.path.normcase(full).startswith(os.path.normcase(root.rstrip('\\/') + os.sep)):
            return {'error': 'rel must be a path inside the folder of the artifact'}
        return {'it': it, 'root': root, 'full': full, 'parts': parts, 'rel': rel}

    def _who(self, misc):
        return str((misc or {}).get('user') or ('the local browser' if self._client_local(misc) else 'a signed-in reader'))

    def _mkdir(self, uid, rel, misc, cfg):
        """A new folder inside an artifact the page shows (the folders on the way too), for a viewer who may write."""
        t = self._target(uid, rel, misc, cfg, folder=True)
        if 'error' in t:
            return t
        if os.path.exists(t['full']):
            return {'error': '%s exists already' % t['rel']}
        os.makedirs(t['full'])
        print('cMeta info: cserver.browse: %s made the folder %s of %s::%s' % (self._who(misc), t['rel'], t['it']['cat'], t['it']['alias']))
        return {'made': t['rel']}

    def _delete(self, uid, rel, misc, cfg):
        """Delete a file, or an empty folder, of an artifact the page shows - never its _cmeta or _desc - for a
        viewer who may write (the page asks the person first)."""
        t = self._target(uid, rel, misc, cfg)
        if 'error' in t:
            return t
        low = t['parts'][-1].lower()
        if low.startswith('_cmeta.') or low.startswith('_desc.'):
            return {'error': 'the _cmeta and the _desc of an artifact are not deleted here'}
        full = t['full']
        if os.path.isdir(full):
            if os.listdir(full):
                return {'error': '%s is not empty: delete what is in it first' % t['rel']}
            os.rmdir(full)
            kind = 'folder'
        elif os.path.isfile(full):
            os.remove(full)
            kind = 'file'
        else:
            return {'error': 'no such file or folder in this artifact'}
        print('cMeta info: cserver.browse: %s deleted the %s %s of %s::%s' % (self._who(misc), kind, t['rel'], t['it']['cat'], t['it']['alias']))
        return {'deleted': t['rel'], 'kind': kind}

    def _create(self, cat, repo, alias, tags, misc, cfg, dt=None):
        """A new artifact from the page: a category the page shows, a repository this viewer may write to, a name
        and tags - made by the category's own "add" (`dt`: today's date in front of the name, the form's tick, on by
        default for a category that names its artifacts by their date), indexed, and answered with its cRef so that
        the page can open it, and with the engine's warnings (a dated category given a name without its date). One
        line of the server's log."""
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        on = self._edit_on(misc, cfg)
        if on is False:
            return {'error': 'creating artifacts is off here (browse_edit in the cserver config, or the host\'s grant)'}
        alias = str(alias or '').strip()
        if not alias or alias.startswith('.') or any(c in alias for c in '/\\:*?"<>|'):
            return {'error': 'a name is needed, without / \\ : * ? " < > |, and not starting with a dot'}
        if alias_ends_with_uid(alias):
            return {'error': '%s: the part after its last comma is a UID, so the name would read as alias,UID' % alias}
        repo = str(repo or '').strip()
        if not repo or repo == '(registry)':
            return {'error': 'name the repository the artifact goes to'}
        if on is not True and not _matches_any(repo, on):
            return {'error': 'you may not write to the repository %s' % repo}

        def exact(r, name):
            name = str(name or '').strip().lower()
            for a in (r.get('artifacts') or []) if r.get('return', 1) == 0 else []:
                p = a['cmeta_ref_parts']
                if name in (str(p.get('artifact_alias') or '').lower(), str(p.get('artifact_uid') or '').lower()):
                    return p
            return None

        rp = exact(self.cm.access({'category': 'repo', 'command': 'find', 'arg1': repo, 'con': False}), repo)
        if rp is None:
            return {'error': 'no repository %s on this server' % repo}
        repo_alias, repo_uid = str(rp.get('artifact_alias') or repo), str(rp.get('artifact_uid') or '')
        repos = self.cm.repos
        if _matches_any(repo_alias, _patterns(cfg.get('hide_repos'))) or \
                (_scoped(repos) and repos.repo_hidden(None, alias=repo_alias, uid=repo_uid)):
            return {'error': 'the repository %s is not one this page shows' % repo_alias}
        why = _write_scope_refused(repos, repo_alias, repo_uid)
        if why:
            return {'error': 'you may not write to the repository %s (%s)' % (repo_alias, why)}
        cp = exact(self.cm.access({'category': 'category', 'command': 'find', 'arg1': str(cat or '').strip(), 'con': False}), cat)
        if cp is None:
            return {'error': 'no category %s on this server' % cat}
        cat_alias, cat_uid = str(cp.get('artifact_alias') or ''), str(cp.get('artifact_uid') or '')
        if _matches_any(cat_alias, self._hidden_categories(cfg)):
            return {'error': '%s: a category this server hides' % cat_alias}
        tags = [str(t).strip() for t in (tags.split(',') if isinstance(tags, str) else (tags or [])) if str(t).strip()]

        ii = {'category': '%s,%s' % (cat_alias, cat_uid), 'command': 'add', 'arg1': '%s:%s' % (repo_alias, alias),
              'tags': ','.join(tags), 'yaml': True, 'con': False}
        if _flag(dt, False):
            ii['dt'] = True                                    # only when asked: a category's own create may not take it
        r = self.cm.access(ii)
        if r.get('return', 1) > 0:
            return {'error': r.get('error') or 'the category did not create it'}
        # the base create answers with path, meta and warnings (a dated category: a name without its date); a category
        # of an older repository creates through utils create_artifact_with_date and answers with the artifact
        a = r.get('artifact') if isinstance(r.get('artifact'), dict) else {}
        path = str(r.get('path') or a.get('path') or '')
        uid = str((a.get('cmeta_ref_parts') or {}).get('artifact_uid') or (r.get('meta') or a.get('cmeta') or {}).get('artifact') or '')
        uid = uid.split(',')[-1].strip().lower()
        final = os.path.basename(path.rstrip('\\/')) if path else alias
        warnings = [str(w) for w in (r.get('warnings') or [])]
        self._catalog(force=True)
        print('cMeta info: cserver.browse: %s created %s::%s in %s' % (self._who(misc), cat_alias, final, repo_alias))
        for w in warnings:
            print(w)
        return {'created': final, 'uid': uid, 'cat': cat_alias, 'cat_uid': cat_uid, 'repo': repo_alias,
                'repo_uid': repo_uid.lower(), 'cref': '%s,%s::%s,%s' % (cat_alias, cat_uid, final, uid), 'warnings': warnings}

    def _move_targets(self, uid, misc, cfg):
        """Where an artifact may be moved by this viewer (the dialog of "Move to"): the repositories this page shows
        and the viewer may write to, with how many artifacts each holds - not the artifact's own, not the engine's."""
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        why = self._edit_refused(it, misc, cfg)
        if why:
            return {'error': why}
        on = self._edit_on(misc, cfg)
        hidden = _patterns(cfg.get('hide_repos'))
        counts = dict(self._options().get('repos') or [])
        r = self.cm.access({'category': 'repo', 'command': 'find', 'arg1': '*', 'con': False})
        repos = []
        for a in (r.get('artifacts') or []) if r.get('return', 1) == 0 else []:
            alias = str(a['cmeta_ref_parts'].get('artifact_alias') or '')
            uid = str(a['cmeta_ref_parts'].get('artifact_uid') or '')
            if not alias or alias == it['repo'] or (a.get('cmeta') or {}).get('secrets') or _matches_any(alias, hidden) \
                    or _in_engine(a.get('path')) or _protected_refused(alias, uid):
                continue
            if on is not True and not (_matches_any(alias, on) or _matches_any(uid, on)):
                continue
            repos.append([alias, counts.get(alias, 0), uid.lower()])      # its UID: the dialog keeps alias,UID (2026-12-14)
        repos.sort(key=lambda x: x[0].lower())
        return {'repos': repos, 'from': it['repo'], 'name': '%s::%s' % (it['cat'], it['alias'])}

    def _move(self, uid, repo, misc, cfg):
        """An artifact moved into another repository as it is - its folder, alias, UID and files (2026-11-11, the user:
        "add a 'move to' button to move it to another repo ... and when I click on cref too ... in a user-friendly
        way"). The folder is renamed in one step on the same disk: on Windows a folder in use (a shell, Far, an AI
        session in it) cannot be renamed, and then nothing at all changes; another disk is refused (the move would be
        a copy and a deletion - cx <category> move does that). Then the artifact is reindexed by its UID, so the index
        follows the folder; if that fails, the folder goes back. For a viewer who may write to both repositories; the
        page offers Undo (the same move back). One line of the server's log."""
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        why = self._edit_refused(it, misc, cfg)
        if why:
            return {'error': why}
        name = '%s::%s' % (it['cat'], it['alias'])
        repo = str(repo or '').strip()
        if not repo or repo == '(registry)':
            return {'error': 'name the repository to move %s to' % name}

        r = self.cm.access({'category': 'repo', 'command': 'find', 'arg1': repo, 'con': False})
        found = [a for a in ((r.get('artifacts') or []) if r.get('return', 1) == 0 else [])
                 if repo.lower() in (str(a['cmeta_ref_parts'].get('artifact_alias') or '').lower(),
                                     str(a['cmeta_ref_parts'].get('artifact_uid') or '').lower())]
        if len(found) != 1:
            return {'error': 'no repository %s on this server' % repo if not found else
                             '%d repositories are called %s: name one by its UID' % (len(found), repo)}
        t = found[0]
        to_alias = str(t['cmeta_ref_parts'].get('artifact_alias') or repo)
        to_uid = str(t['cmeta_ref_parts'].get('artifact_uid') or '').lower()
        sub = str((t.get('cmeta') or {}).get('subdir') or '').strip()
        root = os.path.normpath(os.path.join(t.get('path') or '', sub) if sub else (t.get('path') or ''))
        if to_uid and to_uid == str(it.get('repo_uid') or '').lower():
            return {'error': '%s is in %s already' % (name, to_alias)}
        on = self._edit_on(misc, cfg)
        if on is not True and not (_matches_any(to_alias, on) or _matches_any(to_uid, on)):
            return {'error': 'you may not write to the repository %s' % to_alias}
        repos = self.cm.repos
        if _matches_any(to_alias, _patterns(cfg.get('hide_repos'))) or \
                (_scoped(repos) and repos.repo_hidden(None, alias=to_alias, uid=to_uid)):
            return {'error': 'the repository %s is not one this page shows' % to_alias}
        why = _write_scope_refused(repos, to_alias, to_uid)
        if why:
            return {'error': 'you may not write to the repository %s (%s)' % (to_alias, why)}
        src = os.path.normpath(it['path'] or '')
        if _in_engine(root) or _in_engine(src) or _in_engine(t.get('path')):
            return {'error': 'the engine\'s own repository: nothing is moved into or out of it'}

        # the folder as cMeta lays an artifact out: <repository>/<category>/<folder> (another layout: cx moves it)
        cat = it['cat']
        if not os.path.isdir(src) or os.path.basename(os.path.dirname(src)).lower() != cat.lower():
            return {'error': '%s: its folder is not <repository>/%s/<name> - move it with cx %s move' % (name, cat, cat)}
        dst_dir = os.path.join(root, cat)
        dst = os.path.join(dst_dir, os.path.basename(src))
        # the place it goes to is in that repository, not behind a link that leaves it (its category folder, its subdir)
        wall = getattr(repos, 'wall', None)
        if wall is not None and not _stays(wall(t.get('path')), dst):
            return {'error': '%s: its place in %s (%s) is reached through a link that leaves that repository - a link is '
                             'not followed out of the repository it is in; nothing was moved' % (name, to_alias, dst_dir)}
        if os.path.exists(dst):
            return {'error': '%s: %s holds a folder of that name already' % (name, to_alias)}
        try:
            same_disk = os.stat(src).st_dev == os.stat(root).st_dev
        except OSError as e:
            return {'error': '%s: %s' % (name, e)}
        if not same_disk:
            return {'error': '%s: %s is on another disk - the move would be a copy and a deletion: use cx %s move %s %s:' %
                             (name, to_alias, cat, it['alias'], to_alias)}

        busy = _programs_in(src)
        if busy:
            return {'error': '%s: %s - nothing was moved' % (name, busy)}

        made_dir = not os.path.isdir(dst_dir)
        try:
            os.makedirs(dst_dir, exist_ok=True)
            os.rename(src, dst)
        except OSError as e:
            if made_dir:
                try:
                    os.rmdir(dst_dir)
                except OSError:
                    pass
            busy = isinstance(e, PermissionError) or getattr(e, 'errno', None) in (errno.EACCES, errno.EBUSY)
            return {'error': '%s: %s - nothing was moved' % (name, 'its folder is in use (a shell, Far or an AI session '
                                                                   'in it?)' if busy else e)}

        where = '%s,%s' % (cat, it['cat_uid'])
        r = self.cm.access({'category': where, 'command': 'reindex', 'arg1': it['uid'], 'con': False})
        if r.get('return', 1) > 0:
            try:
                os.rename(dst, src)
                self.cm.access({'category': where, 'command': 'reindex', 'arg1': it['uid'], 'con': False})
                back = 'the folder was put back'
            except OSError as e:
                back = 'the folder is in %s now (%s)' % (dst, e)
            return {'error': '%s: the index could not follow the move (%s): %s' % (name, r.get('error', ''), back)}

        from_alias = it['repo']
        self._catalog(force=True)
        _desc_cache.clear()
        print('cMeta info: cserver.browse: %s moved %s from %s to %s' % (self._who(misc), name, from_alias, to_alias))
        return {'moved': it['alias'], 'uid': it['uid'], 'cat': cat, 'from': from_alias, 'to': to_alias,
                'from_uid': str(it.get('repo_uid') or '').lower(), 'to_uid': to_uid,
                'cref': '%s,%s::%s,%s' % (cat, it['cat_uid'], it['alias'], it['uid'])}

    def _rename(self, uid, alias, misc, cfg):
        """A new name for an artifact (2026-11-15, the user, on the artifact page: "I also don't see delete or rename -
        can we add it there too for all (if allowed)?"): its folder renamed in one step where it is - same UID, same
        files, same repository; on Windows a folder in use (a shell, Far, an AI session in it) cannot be renamed, and
        then nothing at all changes -, then the artifact reindexed by its UID, the folder put back if that fails. Not
        a name another artifact of the category has (in any repository, a case apart), not a name a folder or a cRef
        cannot hold, not an artifact whose _cmeta holds its name (artifact: <alias>,<UID>), not in the engine's own
        repository; for a viewer who may write to it, from a page of this server. The page offers Undo (the name it
        had). One line of the server's log."""
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        why = self._edit_refused(it, misc, cfg)
        if why:
            return {'error': why}
        cat, old = it['cat'], it['alias']
        name = '%s::%s' % (cat, old)
        new = str(alias or '').strip()
        if not new or new != str(alias) or new.startswith('.') or new.endswith('.') or RENAME_BAD_RE.search(new):
            return {'error': 'a name is needed that a folder and a cRef can hold: no / \\ : * ? " < > |, no space at '
                             'either end, no dot in front or at the end'}
        if UID_RE.match(new):
            return {'error': '%s: a name of 16 hexadecimal digits reads as a UID' % new}
        if alias_ends_with_uid(new):
            return {'error': '%s: the part after its last comma is a UID, so the name would read as alias,UID' % new}
        out = {'renamed': new, 'from': old, 'to': new, 'uid': it['uid'], 'cat': cat, 'repo': it['repo'],
               'cref': '%s,%s::%s,%s' % (cat, it['cat_uid'], new, it['uid']), 'changed': new != old}
        if new == old:
            return out
        if ',' in str((it.get('meta') or {}).get('artifact') or ''):
            return {'error': '%s: its _cmeta holds its name (artifact: <alias>,<UID>) - rename it with cx %s move' % (name, cat)}
        src = os.path.normpath(it['path'] or '')
        if _in_engine(src):
            return {'error': 'the engine\'s own repository: nothing is renamed in it'}
        # the folder as cMeta lays an artifact out: <repository>/<category>/<name> (another layout: cx renames it)
        if not os.path.isdir(src) or os.path.basename(src) != old or os.path.basename(os.path.dirname(src)).lower() != cat.lower():
            return {'error': '%s: its folder is not <repository>/%s/%s - rename it with cx %s move' % (name, cat, old, cat)}

        # a name another artifact of the category has, in any repository (a case apart: one folder on Windows and macOS)
        where = '%s,%s' % (cat, it['cat_uid'])
        r = self.cm.access({'category': where, 'command': 'find', 'arg1': new, 'con': False})
        for a in (r.get('artifacts') or []) if r.get('return', 1) == 0 else []:
            p = a.get('cmeta_ref_parts') or {}
            if str(p.get('artifact_uid') or '').lower() != it['uid'] and str(p.get('artifact_alias') or '').lower() == new.lower():
                return {'error': '%s::%s is in %s already' % (cat, p.get('artifact_alias'), p.get('repo_alias') or '?')}
        dst = os.path.join(os.path.dirname(src), new)
        try:
            same = os.path.exists(dst) and os.path.samefile(src, dst)    # a change of case only, on a disk that ignores case
        except OSError:
            same = False
        if os.path.exists(dst) and not same:
            return {'error': '%s: there is a folder %s beside it already' % (name, new)}

        busy = _programs_in(src)
        if busy:
            return {'error': '%s: %s - nothing was renamed' % (name, busy)}

        try:
            os.rename(src, dst)
        except OSError as e:
            busy = isinstance(e, PermissionError) or getattr(e, 'errno', None) in (errno.EACCES, errno.EBUSY)
            return {'error': '%s: %s - nothing was renamed' % (name, 'its folder is in use (a shell, Far or an AI session '
                                                                     'in it?)' if busy else e)}
        r = self.cm.access({'category': where, 'command': 'reindex', 'arg1': it['uid'], 'con': False})
        if r.get('return', 1) > 0:
            try:
                os.rename(dst, src)
                self.cm.access({'category': where, 'command': 'reindex', 'arg1': it['uid'], 'con': False})
                back = 'the folder has its old name again'
            except OSError as e:
                back = 'the folder is %s now (%s)' % (dst, e)
            return {'error': '%s: the index could not follow the new name (%s): %s' % (name, r.get('error', ''), back)}

        self._catalog(force=True)
        _desc_cache.clear()
        print('cMeta info: cserver.browse: %s renamed %s to %s' % (self._who(misc), name, new))
        return out

    def _trash_root(self):
        """The folder of this page's trash (TRASH_ALIAS of the tmp category - the one of cmeta-aops -, else of the
        engine's own cache category: a home without cmeta-aops), made at the first deletion."""
        last = ''
        for cat in (TMP_CATEGORY, self._uses('cache', CACHE_CATEGORY)):
            r = self._own(cat, TRASH_ALIAS, None, {'name': TRASH_NAME, 'generator': dict(CACHE_GENERATOR)})
            if r.get('return', 1) == 0 and os.path.isdir(r.get('path') or ''):
                return r['path']
            last = r.get('error', '')
        raise RuntimeError('no trash for the deletions here (%s)' % last)

    def _delete_artifact(self, uid, misc, cfg):
        """An artifact deleted so that Undo can bring it back (2026-11-15, the user: "delete or rename ... for all (if
        allowed)" - the page asks first, a red question): its folder renamed into the trash of this machine in one
        step on the same disk (on Windows a folder in use cannot be, and then nothing at all changes; another disk is
        refused: that would be a copy and a deletion - cx <category> delete does it), where it was written beside it
        (deleted.json), then its record removed from the index by the engine's delete of a record whose folder has
        gone; if that fails, the folder goes back. Not a permanent artifact (permanent: true), not one of the engine's
        own repository, never keys or secrets; for a viewer who may write to it, from a page of this server -> {'deleted',
        'uid', 'cat', 'repo', 'trash': the slot Undo names}. One line of the server's log."""
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        it = self._item(uid)
        if it is None:
            return {'error': 'artifact %s is not in the index of this server' % uid}
        why = self._edit_refused(it, misc, cfg)
        if why:
            return {'error': why}
        cat = it['cat']
        name = '%s::%s' % (cat, it['alias'])
        src = os.path.normpath(it['path'] or '')
        if (it.get('meta') or {}).get('permanent'):
            return {'error': '%s is permanent (permanent: true in its _cmeta): not deleted here' % name}
        if _in_engine(src):
            return {'error': 'the engine\'s own repository: nothing is deleted from it'}
        if not os.path.isdir(src) or os.path.basename(os.path.dirname(src)).lower() != cat.lower():
            return {'error': '%s: its folder is not <repository>/%s/<name> - delete it with cx %s delete' % (name, cat, cat)}
        try:
            trash = self._trash_root()
            same_disk = os.stat(src).st_dev == os.stat(trash).st_dev
        except (OSError, RuntimeError) as e:
            return {'error': '%s: %s - nothing was deleted' % (name, e)}
        if not same_disk:
            return {'error': '%s is on another disk than the trash - the deletion would be a copy: use cx %s delete %s' %
                             (name, cat, it['uid'])}

        slot = os.path.join(trash, time.strftime('%Y%m%d-%H%M%S') + '-' + it['uid'])
        if os.path.exists(slot):
            return {'error': '%s: deleted a moment ago already' % name}
        held = os.path.join(slot, os.path.basename(src))
        busy = _programs_in(src)
        if busy:
            return {'error': '%s: %s - nothing was deleted' % (name, busy)}
        try:
            os.makedirs(slot)
            os.rename(src, held)
        except OSError as e:
            try:
                os.rmdir(slot)
            except OSError:
                pass
            busy = isinstance(e, PermissionError) or getattr(e, 'errno', None) in (errno.EACCES, errno.EBUSY)
            return {'error': '%s: %s - nothing was deleted' % (name, 'its folder is in use (a shell, Far or an AI session '
                                                                    'in it?)' if busy else e)}
        record = {'uid': it['uid'], 'name': name, 'cat': cat, 'cat_uid': it['cat_uid'], 'repo': it['repo'],
                  'repo_uid': it['repo_uid'], 'path': src, 'folder': os.path.basename(src), 'by': self._who(misc),
                  'deleted': datetime.datetime.now().astimezone().isoformat(timespec='seconds')}
        with open(os.path.join(slot, 'deleted.json'), 'w', encoding='utf-8') as f:
            json.dump(record, f, indent=1)

        where = '%s,%s' % (cat, it['cat_uid'])
        r = self.cm.access({'category': where, 'command': 'delete', 'arg1': it['uid'], 'force': True, 'con': False})
        if r.get('return', 1) > 0:
            try:
                os.rename(held, src)
                os.remove(os.path.join(slot, 'deleted.json'))
                os.rmdir(slot)
                back = 'the folder was put back'
            except OSError as e:
                back = 'the folder is in %s now (%s)' % (held, e)
            return {'error': '%s: its record could not leave the index (%s): %s' % (name, r.get('error', ''), back)}

        self._catalog(force=True)
        _desc_cache.clear()
        print('cMeta info: cserver.browse: %s deleted %s from %s (in the trash: %s)' % (self._who(misc), name, it['repo'], slot))
        return {'deleted': it['alias'], 'uid': it['uid'], 'cat': cat, 'repo': it['repo'], 'trash': os.path.basename(slot)}

    def _undelete_artifact(self, slot_name, misc, cfg):
        """A deletion of this page undone: the folder back where it was (refused when a folder of that name is there
        again), indexed again with its own UID by the engine (index), the trash's slot removed; if the index cannot take
        it, the folder goes back into the trash. For a viewer who may write to its repository, from a page of this
        server -> {'uid', 'name', 'cat', 'repo', 'cref'} or {'error'}."""
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        slot_name = str(slot_name or '').strip()
        if not TRASH_SLOT_RE.match(slot_name):
            return {'error': 'trash: the deletion to undo (<YYYYMMDD-HHMMSS>-<UID>) is expected'}
        try:
            slot = os.path.join(self._trash_root(), slot_name)
            with open(os.path.join(slot, 'deleted.json'), encoding='utf-8') as f:
                record = json.load(f)
        except (OSError, ValueError, RuntimeError) as e:
            return {'error': 'that deletion is not in the trash (%s)' % e}
        name, dst = record.get('name') or slot_name, record.get('path') or ''
        on = self._edit_on(misc, cfg)
        if on is False or (on is not True and not (_matches_any(record.get('repo'), on) or _matches_any(record.get('repo_uid'), on))):
            return {'error': 'you may not write to the repository %s' % (record.get('repo') or '?')}
        why = _write_scope_refused(self.cm.repos, record.get('repo'), record.get('repo_uid'))
        if why:
            return {'error': 'you may not write to the repository %s (%s)' % (record.get('repo') or '?', why)}
        held = os.path.join(slot, record.get('folder') or '')
        if not record.get('folder') or not os.path.isdir(held):
            return {'error': '%s: its folder is not in the trash any more' % name}
        if not dst or os.path.exists(dst):
            return {'error': '%s: a folder of that name is where it was again (%s) - nothing was put back' % (name, dst)}
        stays = getattr(self.cm.repos, 'stays_in_repo', None)
        if stays is not None and not stays(dst):
            return {'error': '%s: the place it was in (%s) is reached through a link that leaves its repository by now - '
                             'a link is not followed out of the repository it is in; nothing was put back' % (name, dst)}
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.rename(held, dst)
        except OSError as e:
            return {'error': '%s: %s - nothing was put back' % (name, e)}
        where = '%s,%s' % (record.get('cat'), record.get('cat_uid')) if record.get('cat_uid') else record.get('cat')
        r = self.cm.access({'category': where, 'command': 'index', 'con': False,
                            'arg1': '%s:%s' % (record.get('repo_uid') or record.get('repo'), record['folder'])})
        if r.get('return', 1) > 0:
            try:
                os.rename(dst, held)
                back = 'it is in the trash again'
            except OSError as e:
                back = 'its folder is back at %s, not indexed (%s)' % (dst, e)
            return {'error': '%s: the index could not take it back (%s): %s' % (name, r.get('error', ''), back)}
        try:
            os.remove(os.path.join(slot, 'deleted.json'))
            os.rmdir(slot)
        except OSError:
            pass
        self._catalog(force=True)
        _desc_cache.clear()
        print('cMeta info: cserver.browse: %s put back %s in %s' % (self._who(misc), name, record.get('repo')))
        return {'uid': record.get('uid'), 'name': name, 'cat': record.get('cat'), 'repo': record.get('repo'),
                'cref': '%s,%s::%s,%s' % (record.get('cat'), record.get('cat_uid'), record.get('folder'), record.get('uid'))}

    def _save(self, uid, rel, text, stamp, misc, cfg):
        """Write a text file of an artifact the page shows with the editor's text, checked by the file's name,
        when the viewer may (browse_edit, the host's grant), the request came from a page of this server, and
        the file is as the editor loaded it (its fingerprint). A _cmeta keeps the artifact's identity and the
        artifact is reindexed; a _desc re-enters the connection index, with a warning for a reference that
        resolves to nothing. The file's own line endings and BOM are kept; a new file (a text name, anywhere
        inside, its folders made on the way) starts from nothing. One line of the server's log says who saved
        what."""
        t = self._target(uid, rel, misc, cfg)
        if 'error' in t:
            return t
        it, root, full, parts, rel = t['it'], t['root'], t['full'], t['parts'], t['rel']
        name = parts[-1]
        low = name.lower()
        ext = os.path.splitext(low)[1]
        exists = os.path.isfile(full)
        if not exists:
            if os.path.isdir(full):
                return {'error': '%s is a folder' % rel}
            if low.startswith('_cmeta.') or low == '_desc.json':
                return {'error': 'a _cmeta is made with "cx <category> add"; a new description is _desc.yaml'}
            if low == '_desc.yaml' and os.path.isfile(os.path.join(root, '_desc.json')):
                return {'error': 'this artifact has a _desc.json already: edit that one'}
            if not _text_name(name):
                return {'error': 'a new file needs a text name (.md, .txt, .yaml, .json, ..., or no extension)'}
            raw = b''
        else:
            if os.path.getsize(full) > TEXT_CAP:
                return {'error': 'over %d KB: edit it on the machine itself' % (TEXT_CAP // 1024)}
            with open(full, 'rb') as f:
                raw = f.read()
            if ext in BINARY_MIME or (b'\x00' in raw[:4096] and ext not in TEXT_EXT):
                return {'error': 'not a text file'}
            try:
                raw.decode('utf-8')
            except UnicodeDecodeError:
                return {'error': 'not UTF-8 text: edit it on the machine itself'}
            if not str(stamp or ''):
                return {'error': '%s exists already: open it and edit that one' % rel}
            if str(stamp or '') != _fingerprint(raw):
                return {'error': 'not saved: the file changed since the editor loaded it (another program, a sync, '
                                 'an agent) - reload it and edit again'}
        text = str(text if text is not None else '')
        if text.startswith('﻿'):
            text = text[1:]
        if len(text.encode('utf-8')) > TEXT_CAP:
            return {'error': 'over %d KB: edit it on the machine itself' % (TEXT_CAP // 1024)}
        err, data = _check_edit(name, text, it)
        if err:
            return {'error': 'not saved: ' + err}

        body = text.replace('\r\n', '\n').replace('\r', '\n')
        if b'\r\n' in raw:
            body = body.replace('\n', '\r\n')
        out_bytes = (b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + body.encode('utf-8')
        if not exists:
            os.makedirs(os.path.dirname(full), exist_ok=True)     # the folders on the way (inside the artifact, checked)
        tmp = full + '.cbr-edit'
        with open(tmp, 'wb') as f:
            f.write(out_bytes)
        if exists:
            try:
                shutil.copymode(full, tmp)
            except OSError:
                pass
        os.replace(tmp, full)

        out = {'saved': rel, 'size': len(out_bytes), 'stamp': _fingerprint(out_bytes), 'created': not exists, 'warnings': []}
        print('cMeta info: cserver.browse: %s saved %s of %s::%s (%d -> %d bytes)'
              % (self._who(misc), rel, it['cat'], it['alias'], len(raw), len(out_bytes)))
        low = name.lower()
        if low.startswith('_cmeta.'):
            r = self.cm.access({'category': '%s,%s' % (it['cat'], it['cat_uid']), 'command': 'reindex', 'arg1': it['uid'], 'con': False})
            out['reindexed'] = r.get('return', 1) == 0
            if not out['reindexed']:
                out['warnings'].append('saved, but the index was not refreshed: %s' % r.get('error', ''))
            self._catalog(force=True)
        elif low.startswith('_desc.'):
            cat = self._catalog()
            desc = data if isinstance(data, dict) else {}
            for cref in _connections(desc, it['meta']):
                if not _resolve(_parse_cref(cref), cat['by_uid'], cat['by_key']):
                    out['warnings'].append('connections: %s is not an artifact this server knows' % cref)
            for ref in _ai_uses_refs(desc):
                if not _resolve(ref, cat['by_uid'], cat['by_key']):
                    out['warnings'].append('ai_uses: %s,%s::%s,%s is not an artifact this server knows' % ref)
            for c, a, u in _uses_refs(desc):
                if u not in cat['by_uid']:
                    out['warnings'].append('uses: %s,%s is not an artifact this server knows' % (a, u))
            self._conn_start(force=True)               # the connection index re-reads what changed
        return out

    # ------------------------------------------------------------ the lists of a _desc that name other artifacts
    def _named(self, name, key=''):
        """The artifact a name names among those this page shows: a cRef in any form ({{{...}}} with a path after it
        too), category::alias, an alias that one shown artifact alone has, a UID - and for ai_uses first the alias of
        a declared AI-context template, as -ai takes it. -> (the item, '') or (None, why not)."""
        s = str(name or '').strip()
        m = BRACES_RE.match(s)
        if m:
            s = m.group(1).strip()
        if not s:
            return None, 'a name is needed'
        if UID_RE.match(s) and self._item(s) is not None:
            return self._item(s), ''
        if key == 'ai_uses' and '::' not in s and ',' not in s:
            hits = [it for it in self._visible() if str((_ai_template(it) or {}).get('alias') or '').strip() == s]
            if len(hits) == 1:
                return hits[0], ''
        uid, _rel, _notice = self._resolve_cref(s)
        if uid:
            return self._item(uid), ''
        if '::' not in s:
            hits = [it for it in self._visible() if it['alias_l'] == s.lower()]
            if len(hits) > 1:
                return None, '%s names %d artifacts here (%s): name one by its cRef' % (
                    s, len(hits), ', '.join('%s::%s' % (x['cat'], x['alias']) for x in hits[:5]) + (' ...' if len(hits) > 5 else ''))
        return None, '%s: no such artifact on this server (or it is hidden here)' % s

    def _templates(self):
        """The AI-context templates this page shows - what the AI uses field of an artifact page offers first, as -ai
        offers them: [{alias, title, cref, cat, name}] by their sort, then their title."""
        out = []
        for it in self._visible():
            d = _ai_template(it)
            if d:
                try:
                    sort = float(d.get('sort', 0) or 0)
                except (TypeError, ValueError):
                    sort = 0.0
                out.append({'alias': str(d['alias']).strip(), 'title': str(d.get('title') or '').strip(), 'sort': sort,
                            'cref': '%s,%s::%s,%s' % (it['cat'], it['cat_uid'], it['alias'], it['uid']),
                            'cat': it['cat'], 'name': it['alias']})
        out.sort(key=lambda e: (e['sort'], e['title'].lower(), e['cref']))
        return {'templates': out}

    def _update_list(self, it, key, changes):
        """The category's own update of one artifact's list - connections through --ct, ai_uses through -ai, "-" in
        front removes -> {'changes': ['+ <cRef>', '- <cRef>']} or {'error'}."""
        r = self.cm.access({'category': '%s,%s' % (it['cat'], it['cat_uid']), 'command': 'update', 'arg1': it['uid'],
                            'ct' if key == 'connections' else 'ai': list(changes), 'con': False, 'quiet': True})
        if r.get('return', 1) > 0:
            return {'error': r.get('error') or 'the update of %s::%s did not go through' % (it['cat'], it['alias'])}
        return {'changes': [x.strip() for x in r.get('desc_changes') or [] if x.startswith('  ')]}

    def _texts_of(self, uid, urls, misc):
        """The texts of an artifact as the artifact page (cserver.cref) renders them - README.md, _info.md, the file
        its view names -, for the detail panel: [{rel, html, note}]; [] when that page is not here or has none."""
        try:
            r = self.cm.access({'category': 'cserver.cref,%s' % CREF_UID, 'command': 'web', 'con': False, 'urls': dict(urls or {}),
                                'misc': dict(misc or {}), 'query': {'native_action': 'texts', 'uid': uid}})
        except Exception as e:
            print('cMeta warning: cserver.browse: the artifact page did not give the texts: %s: %s' % (type(e).__name__, e))
            return []
        j = (r.get('json') or {}) if r.get('return', 1) == 0 else {}
        return list(j.get('texts') or [])

    def _categories_here(self, cfg):
        """The categories this page shows by their own artifacts -> ({UID: today's alias}, {alias in lower case: {UIDs}})."""
        by_uid, by_alias = {}, {}
        for it in self._visible(cfg):
            if it['cat'] == 'category' and it['uid']:
                by_uid[it['uid']] = it['alias']
                by_alias.setdefault(it['alias_l'], set()).add(it['uid'])
        return by_uid, by_alias

    def _favourites(self, cfg):
        """The favourite categories (browse_favourite_categories) found by their UIDs (2026-12-14, the user: "make sure
        ... everything underneath is using UIDs to make sure that we can change names"): kept as alias,UID - a category
        renamed keeps its UID, so its star stays and the page shows its name of today; a bare alias kept before is its
        category's alias,UID from the first read (one category of that name here; else it stays as it is: nothing is
        lost) -> [{ref: what is kept from now on, name: the name to show, uid, here: a category this page shows}]."""
        by_uid, by_alias = self._categories_here(cfg)
        out, seen = [], set()
        for ref in _ref_list(cfg.get('browse_favourite_categories')):
            alias, uid = split_cmeta_name(ref)
            if not uid:
                uids = by_alias.get(alias.lower(), set())
                uid = next(iter(uids)) if len(uids) == 1 else ''
            if (uid or ref) in seen:                   # the same category twice (an old name and the new one): once
                continue
            seen.add(uid or ref)
            name = by_uid.get(uid) if uid else None
            if uid:
                out.append({'ref': '%s,%s' % (name or alias, uid) if (name or alias) else uid, 'name': name or alias or uid,
                            'uid': uid, 'here': name is not None})
            else:
                out.append({'ref': ref, 'name': ref, 'uid': '', 'here': False})
        return out

    def _favourites_kept(self, misc, cfg):
        """The favourites as the page reads them (the answer of options): found by their UIDs, and - for a viewer who may
        write everything, from a page of this server - kept so in the config from this first read on, when what it holds
        is not that already (a bare alias of before, a name of before the category was renamed)."""
        favs = self._favourites(cfg)
        refs = [f['ref'] for f in favs]
        held = cfg.get('browse_favourite_categories')
        if refs != (held if isinstance(held, list) else None) and (refs or _list(held)) and \
                (misc or {}).get('same_origin') and self._edit_on(misc, cfg) is True:
            r = self.cm.access({'category': self._uses('config', 'config,cc6bfe174be847ed'), 'command': 'set',
                                'arg1': 'cserver', 'con': False, 'meta': {'browse_favourite_categories': refs}})
            if r.get('return', 1) > 0:
                print('cMeta warning: cserver.browse: the favourite categories could not be kept as alias,UID: %s'
                      % r.get('error', '?'))
            else:
                print('cMeta info: cserver.browse: the favourite categories kept as alias,UID: %s' % ', '.join(refs))
        return favs

    def _favourite(self, cat, on, misc, cfg):
        """A category added to or taken out of the favourites (2026-11-12, the user: "Favourite categories ... just list
        hot categories that we will star in Categories ... if we click on any in Favourite category, it will start
        browsing just that category and allow to add a new artifact there"): browse_favourite_categories of the cserver
        config, in the order starred (the same on every device; reordered on /settings) - for a viewer who may write
        everything here, from a page of this server. The category is named by alias,UID (its alias or its UID alone
        work too), kept as alias,UID and found by the UID (2026-12-14: a renamed category keeps its star) ->
        {'favourites': [the names to show, as before], 'favourite_refs': [{ref, name, uid, here}], 'changed'} or
        {'error'}."""
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        if self._edit_on(misc, cfg) is not True:
            return {'error': 'the favourites are kept in the server\'s config: for a viewer who may write everything here '
                             '(browse_edit in the cserver config)'}
        alias, uid = split_cmeta_name(str(cat or '').strip())
        if (alias and not re.match(r'^[A-Za-z0-9_][A-Za-z0-9_.@-]*$', alias)) or not (alias or uid):
            return {'error': 'cat: the name of a category is expected (alias, alias,UID or its UID)'}
        by_uid, by_alias = self._categories_here(cfg)
        if not uid:
            uids = by_alias.get(alias.lower(), set())
            uid = next(iter(uids)) if len(uids) == 1 else ''
        if uid and uid in by_uid:
            alias = by_uid[uid]                        # its name of today
        elif not alias:
            return {'error': 'cat: no category %s on this page' % uid}
        favs = self._favourites(cfg)
        refs = [f['ref'] for f in favs]

        def same(f):
            return f['uid'] == uid if uid else (not f['uid'] and f['ref'] == alias)

        if on:
            new = refs if any(same(f) for f in favs) else refs + ['%s,%s' % (alias, uid) if alias and uid else alias or uid]
        else:
            new = [f['ref'] for f in favs if not same(f)]
        if new == refs and new == _ref_list(cfg.get('browse_favourite_categories')):
            return {'favourites': [f['name'] for f in favs], 'favourite_refs': favs, 'changed': False}
        r = self.cm.access({'category': self._uses('config', 'config,cc6bfe174be847ed'), 'command': 'set', 'arg1': 'cserver',
                            'con': False, 'meta': {'browse_favourite_categories': new}})
        if r.get('return', 1) > 0:
            return {'error': 'the favourites could not be saved: %s' % r.get('error', '?')}
        cfg = self._cserver_config()
        saved = _ref_list(cfg.get('browse_favourite_categories'))
        if saved != new:
            return {'error': 'the favourites were not saved as given (the config holds %s)' % ', '.join(saved)}
        if new != refs:
            print('cMeta info: cserver.browse: %s %s the favourite categories' % (alias or uid, 'added to' if on else 'taken out of'))
        favs = self._favourites(cfg)
        return {'favourites': [f['name'] for f in favs], 'favourite_refs': favs, 'changed': new != refs}

    def _hot_tags(self, tags, misc, cfg):
        """The hot tags written, in their order (2026-11-12, the user: "add Hot tags to cserver.browse on top of tags ...
        add/edit/remove them there ... a set of hot tags to search"): browse_hot_tags of the cserver config (the same on
        every device; on /settings too) - for a viewer who may write everything here, from a page of this server ->
        {'hot_tags', 'changed'} or {'error'}."""
        if not (misc or {}).get('same_origin'):
            return {'error': 'refused: the request did not come from a page of this server'}
        if self._edit_on(misc, cfg) is not True:
            return {'error': 'the hot tags are kept in the server\'s config: for a viewer who may write everything here '
                             '(browse_edit in the cserver config)'}
        raw = [str(x) for x in tags] if isinstance(tags, (list, tuple)) else str(tags or '').split(',')
        new = []
        for x in raw:
            x = x.strip()
            if not x:
                continue
            if len(x) > 80 or re.search(r'[,\x00-\x1f]', x):
                return {'error': 'a hot tag is a tag: no comma, at most 80 characters (%r)' % x[:40]}
            if x not in new:
                new.append(x)
        old = _list(cfg.get('browse_hot_tags'))
        if new == old:
            return {'hot_tags': old, 'changed': False}
        r = self.cm.access({'category': self._uses('config', 'config,cc6bfe174be847ed'), 'command': 'set', 'arg1': 'cserver',
                            'con': False, 'meta': {'browse_hot_tags': new}})
        if r.get('return', 1) > 0:
            return {'error': 'the hot tags could not be saved: %s' % r.get('error', '?')}
        saved = _list(self._cserver_config().get('browse_hot_tags'))
        if saved != new:
            return {'error': 'the hot tags were not saved as given (the config holds %s)' % ', '.join(saved)}
        print('cMeta info: cserver.browse: the hot tags are %s' % (', '.join(saved) or 'none'))
        return {'hot_tags': saved, 'changed': True}

    def _set_tags(self, uid, tags, misc, cfg):
        """The tags of an artifact set, as given (2026-11-10, the user: "edit/update/move/delete tags in both full and
        sub-view"): a list, or a text with commas or spaces between them, in that order - the whole list replaces the
        _cmeta's (the category's own update, replace_lists) - for a viewer who may write to it, from a page of this
        server -> {'tags', 'changed'} or {'error'}."""
        t = self._target(uid, '_cmeta.yaml', misc, cfg)
        if 'error' in t:
            return t
        it = t['it']
        raw = [str(x) for x in tags] if isinstance(tags, (list, tuple)) else re.split(r'[,\s]+', str(tags or ''))
        new = []
        for x in raw:
            x = x.strip().strip(',')
            if x and x not in new:
                new.append(x)
        old = [str(x) for x in (it['meta'].get('tags') or [])] if isinstance(it['meta'].get('tags'), list) else []
        if new == old:
            return {'tags': old, 'changed': False}
        r = self.cm.access({'category': '%s,%s' % (it['cat'], it['cat_uid']), 'command': 'update', 'arg1': it['uid'],
                            'meta': {'tags': new}, 'replace_lists': True, 'con': False, 'quiet': True})
        if r.get('return', 1) > 0:
            return {'error': r.get('error') or 'the update of %s::%s did not go through' % (it['cat'], it['alias'])}
        self._catalog(force=True)                      # the panel drawn again shows the new tags at once
        print('cMeta info: cserver.browse: %s changed the tags of %s::%s: %s -> %s'
              % (self._who(misc), it['cat'], it['alias'], ', '.join(old) or '-', ', '.join(new) or '-'))
        return {'tags': new, 'changed': True, 'old': old}

    def _link(self, uid, key, add, remove, misc, cfg, both=False):
        """Add artifacts to, or remove one from, a list of an artifact's _desc that names other artifacts -
        connections (what it connects to) or ai_uses (whose memory and skills its AI sessions read) - for a viewer
        who may write to it, from a page of this server (2026-11-09: the lists of the artifact page). Made by the
        category's own update (--ct, -ai): the full cRef of each artifact, a hand-written _desc.yaml keeping its text
        around the list, the artifact stamped as updated; nothing is written when nothing changes. The names are
        those the page shows (_named; several: a list, or ";" between them). Adding writes this artifact only ("Connected
        to": the graph draws a connection declared on either side, and the other's page lists it under "Connected
        from") - or, with `both` (2026-11-10, "Connected with"), the other artifact's _desc names this one too, as
        --connect does, where this viewer may write there (else the answer says so and the connection stays one-way);
        removing a connection removes it from both sides, as --connect=-<name> does, where this viewer may write -
        else the answer says that the other still declares it. One line of the server's log."""
        from cmeta.category_api_v1 import cref_matches
        if key not in ('connections', 'ai_uses'):
            return {'error': 'key must be connections or ai_uses'}
        t = self._target(uid, '_desc.yaml', misc, cfg)
        if 'error' in t:
            return t
        it = t['it']
        me = '%s,%s::%s,%s' % (it['cat'], it['cat_uid'], it['alias'], it['uid'])
        names_ = add if isinstance(add, list) else re.split(r'[;\r\n]+', str(add or ''))
        names_ = [str(n).strip() for n in names_ if str(n).strip()]
        drop = str(remove or '').strip()
        if not names_ and not drop:
            return {'error': 'name the artifacts to add, or the one to remove'}
        desc = _read_desc(it['path'], it.get('wall'))[0] or {}
        value = desc.get(key)
        entries = list(value) if isinstance(value, list) else ([value] if value else [])
        adds, errors, there, others = [], [], [], []
        for n in names_:
            o, why = self._named(n, key)
            if o is None:
                errors.append(why)
                continue
            full = '%s,%s::%s,%s' % (o['cat'], o['cat_uid'], o['alias'], o['uid'])
            if key == 'connections' and o['uid'] == it['uid']:
                errors.append('%s is this artifact: an artifact is not connected to itself' % n)
            elif any(cref_matches(e, full) for e in entries + adds):
                there.append('%s::%s' % (o['cat'], o['alias']))
                if both and key == 'connections':
                    others.append(o)                # there already on this side: the other side may still lack it
            else:
                adds.append(full)
                others.append(o)
        if errors:
            return {'error': '; '.join(errors)}
        gone = [e for e in entries if drop and cref_matches(e, drop)]
        out = {'key': key, 'changes': [], 'warnings': ['%s: there already' % x for x in there]}
        if adds or gone:
            r = self._update_list(it, key, adds + (['-' + drop] if gone else []))
            if 'error' in r:
                return r
            out['changes'] += r['changes']

        if both and key == 'connections' and others:
            # "Connected with": the other side names this artifact too - where this viewer may write there
            cat = self._catalog()
            for o in others:
                theirs = (_read_desc(o['path'], o.get('wall'))[0] or {}).get('connections')
                if isinstance(theirs, list) and any(_resolve(_parse_cref(str(c)), cat['by_uid'], cat['by_key']) == it['uid']
                                                    for c in theirs if c):
                    continue
                why = self._edit_refused(o, misc, cfg)
                r = {'error': why} if why else self._update_list(o, key, [me])
                if 'error' in r:
                    out['warnings'].append('%s::%s does not name this artifact back (%s): connected to it, not with it'
                                           % (o['cat'], o['alias'], r['error']))
                else:
                    out['changes'] += ['%s (in %s::%s)' % (x, o['cat'], o['alias']) for x in r['changes']]

        if key == 'connections' and drop:
            o, _why = self._named(drop, key)
            if o is not None and o['uid'] != it['uid']:
                cat = self._catalog()

                def names_me(src):
                    return isinstance(src, list) and any(_resolve(_parse_cref(str(c)), cat['by_uid'], cat['by_key']) == it['uid']
                                                         for c in src if c)
                # the other side: an edge declared there stays in the graph
                if names_me((_read_desc(o['path'], o.get('wall'))[0] or {}).get('connections')):
                    why = self._edit_refused(o, misc, cfg)
                    r = {'error': why} if why else self._update_list(o, key, ['-' + me])
                    if 'error' in r:
                        out['warnings'].append('%s::%s still declares this connection (%s): the graph keeps it'
                                               % (o['cat'], o['alias'], r['error']))
                    else:
                        out['changes'] += ['%s (in %s::%s)' % (x, o['cat'], o['alias']) for x in r['changes']]
                # a _cmeta that declares it (the layout before the _desc) is not changed here
                if names_me(o['meta'].get('connections')):
                    out['warnings'].append('%s::%s declares this connection in its _cmeta (the layout before the '
                                           '_desc): edit that _cmeta to remove it' % (o['cat'], o['alias']))
                mine = it['meta'].get('connections')
                if isinstance(mine, list) and any(_resolve(_parse_cref(str(c)), cat['by_uid'], cat['by_key']) == o['uid']
                                                  for c in mine if c):
                    out['warnings'].append('this artifact declares it in its _cmeta as well (the layout before the '
                                           '_desc): edit the _cmeta to remove it')
        if out['changes']:
            self._conn_start(force=True)               # the connection index re-reads what changed
            print('cMeta info: cserver.browse: %s changed the %s of %s::%s: %s'
                  % (self._who(misc), key, it['cat'], it['alias'], '; '.join(out['changes'])))
        return out

    # ------------------------------------------------------------ web
    def web_(self, ctx, urls, query={}, misc={}, group_keys=None, ways_in=None):
        """Render the page (command web) or answer ?native_action=... with JSON. group_keys: the keys of the meta the
        Graph of this page also groups by, in the words of browse_group_keys; ways_in: the ways in it draws, in those of
        browse_ways_in (a host says them for its page, the ways its reader may use alone)."""
        query = query or {}
        local = self._client_local(misc)
        na = query.get('native_action', '')
        if na and str(query.get('as_at') or '').strip():
            try:                                       # a day that is no date: said, nothing searched
                _as_at(query.get('as_at'))
            except ValueError as e:
                return {'return': 0, 'json': {'error': 'as at: %s' % e}}
        if na:
            try:
                # a registry record named by its UID where the registry is not served: as if it were not there
                if query.get('uid') and na != 'resolve':
                    reg = self._catalog()['by_uid'].get(str(query.get('uid') or '').strip().lower())
                    if reg is not None and _is_registry(reg) and not self._registry_open(misc, self._cserver_config()):
                        return {'return': 0, 'json': {'error': 'artifact %s is not in the index of this server' % query.get('uid')}}
                if na == 'search':
                    out = self._search(query)
                    out.pop('_found', None)
                    # what the date control shows: the days of the dated records in view - for a page that asks for
                    # them (dated=1: this page) or names a day; any other caller's answer is as it was
                    whole, day = out.pop('_whole', []), out.pop('_as_at', '')
                    if day or _flag(query.get('dated'), False):
                        out['as_at'] = self._as_at_info(whole, day, out['total'])
                elif na == 'options':
                    out = self._options()
                    # the favourite categories found by their UIDs, kept as alias,UID from this first read on (2026-12-14)
                    out['favourite_refs'] = self._favourites_kept(misc, self._cserver_config())
                    self._conn_start()                 # start reading the connections as the page opens
                    out['index'] = _conn_status()
                    self._file_index_start()           # and the file index: its sweep at the server's start, what cMeta changed
                    out['file_index'] = self._file_index_status()
                elif na == 'reload':
                    self._catalog(force=True)
                    _desc_cache.clear()
                    out = self._options()
                    out['favourite_refs'] = self._favourites_kept(misc, self._cserver_config())
                    self._conn_start(force=True)       # re-reads only the _desc files that changed
                    out['index'] = _conn_status()
                    self._file_index_start()           # the file index follows cMeta's own changes (a sweep is the Refresh button's)
                    out['file_index'] = self._file_index_status()
                elif na == 'file_index':               # the file search (2026-11-12): its state; Refresh / rebuild / clear
                    cfg = self._cserver_config()
                    what = str(query.get('do') or '').strip().lower()
                    if what in ('sweep', 'rebuild', 'clear') and not self._file_index_manage(misc, cfg):
                        out = {'error': 'the file index is refreshed by the owners of this server (or from a browser on '
                                        'its own machine)'}
                    elif what == 'clear':
                        n = _fx.clear(self._files_dir()) if _fx.settings(cfg) is not None else 0
                        out = self._file_index_status(cfg)
                        out['cleared'] = n
                    else:
                        if what in ('sweep', 'rebuild'):
                            self._file_index_start(cfg, mode=what)
                        else:
                            self._file_index_start(cfg)
                        out = self._file_index_status(cfg)
                elif na == 'file_stats':               # the Statistics dialog: what the index holds, from the database alone
                    cfg = self._cserver_config()
                    fs = _fx.settings(cfg)
                    if not self._file_index_manage(misc, cfg):
                        # they name the files and folders of every repository, the hidden ones too
                        out = {'error': 'the statistics of the file index are for the owners of this server'}
                    else:
                        out = _fx.stats(self._files_dir()) if fs is not None and self._files_dir() else {'ready': False}
                        out['on'] = fs is not None
                elif na == 'index':
                    self._conn_start()
                    out = _conn_status()
                elif na == 'resolve':              # a cRef (any form the page's cref= takes) -> uid, file, notice
                    uid, rel, notice = self._resolve_cref(query.get('cref'))
                    reg = self._catalog()['by_uid'].get(str(uid or '').lower()) if uid else None
                    if reg is not None and _is_registry(reg) and not self._registry_open(misc, self._cserver_config()):
                        uid, rel = '', ''
                        notice = 'cref %s: no such artifact on this server (or it is hidden here)' % str(query.get('cref') or '').strip()
                    out = {'uid': uid, 'rel': rel, 'notice': notice}
                elif na == 'artifact':
                    th = self._conn_start()
                    if th is not None and not _conn['ready']:
                        th.join(ARTIFACT_WAIT)         # a fresh worker process: what connects to it comes soon
                    out = self._artifact(query.get('uid'), local, self._files_on(misc, self._cserver_config()), misc,
                                         as_at=_as_at(query.get('as_at')))
                    # the texts of the artifact (README.md, _info.md, the file its view names) as the artifact page
                    # renders them, for the detail panel (2026-11-10); texts=0: without (the artifact page itself asks so)
                    if 'error' not in out and _flag(query.get('texts'), True):
                        out['texts'] = self._texts_of(query.get('uid'), urls, misc)
                elif na == 'slides':               # the views an artifact holds as slides
                    out = self._slides(query.get('cref'), misc)
                elif na == 'tags':                 # the tags of an artifact set (2026-11-10: the panel and the artifact page)
                    out = self._set_tags(query.get('uid'), query.get('tags'), misc, self._cserver_config())
                elif na == 'waiting':              # the values that wait for a person's word, over what this viewer sees
                    out = self._waiting(misc, self._cserver_config())
                elif na == 'word':                 # ... and the word: right, wrong, undecided
                    out = self._word(query.get('uid'), query.get('id'), query.get('say'), query.get('reason'), misc, self._cserver_config())
                elif na == 'favourite':            # a category starred or not (2026-11-12): the Favourites picker
                    out = self._favourite(query.get('cat'), _flag(query.get('on'), True), misc, self._cserver_config())
                elif na == 'hot_tags':             # the hot tags written (2026-11-12): the row above the Tags
                    out = self._hot_tags(query.get('tags'), misc, self._cserver_config())
                elif na == 'graph':
                    cfg = self._cserver_config()
                    out = self._graph(query, self._group_by(cfg, misc, group_keys), _offered(misc),
                                      ways=self._ways(urls, misc, cfg, ways_in) if _flag(query.get('ways'), False) else None)
                elif na in ('files', 'file'):
                    cfg = self._cserver_config()
                    if not self._files_on(misc, cfg):
                        out = {'error': 'the file browser is off here: it is for a browser on the server\'s own '
                                        'machine (browse_files in the cserver config changes that)'}
                    elif na == 'files':
                        out = self._files(query.get('uid'), query.get('limit'))
                        self._edit_fields(out, query.get('uid'), misc, cfg)
                    else:
                        out = self._file(query.get('uid'), query.get('rel'))
                        self._edit_fields(out, query.get('uid'), misc, cfg)
                elif na == 'save':
                    out = self._save(query.get('uid'), query.get('rel'), query.get('text'), query.get('stamp'),
                                     misc, self._cserver_config())
                elif na in ('mkdir', 'delete'):
                    out = (self._mkdir if na == 'mkdir' else self._delete)(query.get('uid'), query.get('rel'), misc,
                                                                            self._cserver_config())
                elif na == 'create':
                    out = self._create(query.get('cat'), query.get('repo'), query.get('alias'), query.get('tags'),
                                       misc, self._cserver_config(), dt=query.get('dt'))
                elif na == 'move':                 # an artifact into another repository (2026-11-11; Undo: the move back)
                    out = self._move(query.get('uid'), query.get('repo'), misc, self._cserver_config())
                elif na == 'move_targets':         # the repositories the dialog of "Move to" offers
                    out = self._move_targets(query.get('uid'), misc, self._cserver_config())
                elif na == 'rename':               # a new name for an artifact (2026-11-15; Undo: the name it had)
                    out = self._rename(query.get('uid'), query.get('alias'), misc, self._cserver_config())
                elif na == 'delete_artifact':      # an artifact into the trash of this machine (2026-11-15; Undo: undelete_artifact)
                    out = self._delete_artifact(query.get('uid'), misc, self._cserver_config())
                elif na == 'undelete_artifact':    # a deletion undone
                    out = self._undelete_artifact(query.get('trash'), misc, self._cserver_config())
                elif na == 'link':                 # connections / ai_uses of an artifact: add names, remove one
                    out = self._link(query.get('uid'), query.get('key'), query.get('add'), query.get('remove'), misc,
                                     self._cserver_config(), both=_flag(query.get('both'), False))
                elif na == 'templates':            # the declared AI-context templates (what -ai offers)
                    out = self._templates()
                elif na == 'open':
                    out = self._open(query.get('uid'), query.get('what'), misc, self._cserver_config(),
                                     dry=_flag(query.get('dry'), False), rel=query.get('rel'))
                else:
                    out = {'error': 'unknown native_action %r' % na}
                return {'return': 0, 'json': out}
            except Exception as e:
                print('cserver.browse: native_action %r failed: %s\n%s' % (na, e, traceback.format_exc()))
                return {'return': 0, 'json': {'error': '%s: %s' % (type(e).__name__, e)}}

        try:
            cfg = self._cserver_config()
            path_to_files = os.path.join(self.path, 'files')
            url_files = urls.get('url_files') or ''
            theme = (misc or {}).get('theme', '')
            dark = theme == 'dark' or str(query.get('dark', '')).lower() in ('1', 'true', 'yes')
            version = getattr(self.cm, '__version__', '')
            state = {k: str(query.get(k) or '') for k in STATE_KEYS}
            notice = ''
            try:                                       # the day of the address as the page writes it; one that is no date is said
                state['as_at'] = _iso(_as_at(state['as_at']))
            except ValueError as e:
                state['as_at'], notice = '', 'as at: %s' % e
            group_by = self._group_by(cfg, misc, group_keys)
            if state['group'] not in dict(group_by):
                state['group'] = ''
            # the open artifact (and a file of it) named by its cRef - from outside, or the page's own address
            # (?cref=<category UID>::<artifact UID>&file=<path>); ?uid= alone is what older links say
            if str(query.get('cref') or '').strip():
                uid, rel, said = self._resolve_cref(query.get('cref'))
                notice = said or notice
                if uid:
                    state['uid'], state['file'] = uid, rel or state['file']
            if not any(state.values()):                # a bare /browse: what this server opens with
                for k, key in DEFAULT_KEYS:
                    v = cfg.get(key)
                    if v:
                        state[k] = ','.join(str(x) for x in v) if isinstance(v, (list, tuple)) else str(v).strip()
            # the repositories unticked by default: whenever the address names none ("repos=*" asks for all of them)
            untick = _list(cfg.get('browse_untick_repos'))
            if untick and 'repos' not in (query or {}):
                state['repos'] = ','.join(_list(state['repos']) + ['-' + x for x in untick])
            title = str(cfg.get('browse_title') or '').strip() or PAGE_TITLE
            open_on = self._open_on(misc, cfg)
            config = {'api_url': urls.get('url', '?'), 'url_server': urls.get('url_server') or '/',
                      'dark_mode': bool(dark), 'version': version, 'local': local, 'title': title,
                      # inside a host's shell (the cTuning.ai site, a site of one's own): the shell paints the window - the
                      # page keeps to its box in dark mode (its band over the window painted over the shell's menu,
                      # 2026-11-12) and never colours the body
                      'hosted': bool((misc or {}).get('ctuning_server') or (misc or {}).get('hosted')),
                      'files': self._files_on(misc, cfg),
                      # who may write here: True, False, or the repositories (patterns) of the viewer's grant
                      'edit': self._edit_on(misc, cfg),
                      # the favourite categories (2026-11-12): the Favourites picker; star them: a viewer who may write all -
                      # their names, and as the config keeps them (alias,UID; 2026-12-14) - the answer of options has them
                      # found by their UIDs (favourite_refs)
                      'favourites': [split_cmeta_name(x)[0] or x for x in _ref_list(cfg.get('browse_favourite_categories'))],
                      'favourite_refs': _ref_list(cfg.get('browse_favourite_categories')),
                      # the hot tags (2026-11-12): the row above the Tags; written by the same viewer
                      'hot_tags': _list(cfg.get('browse_hot_tags')),
                      'star': self._edit_on(misc, cfg) is True,
                      'open': _open_buttons(cfg) if open_on else {},
                      'graph': {'max_nodes': GRAPH_DEFAULT, 'max': GRAPH_MAX, 'depth_max': DEPTH_MAX},
                      'group_by': [list(x) for x in group_by],     # [word of the address, name]
                      # where the page of one artifact is served (a host's /cref/, else this server's), and the
                      # knowledge-graph page a host offers besides this page's own Graph tab
                      'cref_url': str((misc or {}).get('cref_url') or ((urls.get('url_server') or '/') + 'cref/')),
                      'graph_url': str((misc or {}).get('graph_url') or ''),
                      # what the pickers go back to (Clear) and leave out of the address: the unticked repositories
                      'untick': {'repos': untick},
                      # what a host lets this page search for this viewer (misc "allowed": a site that narrows a
                      # page to a list of its own) - the pickers offer those alone
                      'offered': _offered(misc),
                      # the file search (2026-11-12): the two switches beside the search box, the Refresh and
                      # Statistics buttons; refresh / rebuild from a browser on the server's own machine
                      'file_search': {'on': _fx.settings(cfg) is not None, 'manage': self._file_index_manage(misc, cfg)},
                      'state': state, 'notice': notice}
            with open(os.path.join(path_to_files, 'index.html'), encoding='utf-8') as f:
                body = f.read()
            body = (body.replace('%%CONFIG%%', _js(config)).replace('%%VERSION%%', _esc(version))
                    .replace('%%TITLE%%', _esc(title)))
            head = (
                '<meta name="viewport" content="width=device-width, initial-scale=1">\n' +   # phones: no 980px page
                '<link rel="stylesheet" href="%s">\n' % _asset(path_to_files, url_files, 'css/browse.css') +
                '<script src="%s" defer></script>\n' % _asset(path_to_files, url_files, 'js/graph.js') +
                '<script src="%s" defer></script>\n' % _asset(path_to_files, url_files, 'js/graph_large.js') +   # thousands of nodes
                '<script src="%s" defer></script>\n' % _asset(path_to_files, url_files, 'js/flow.js') +          # the dots of "flow"
                '<script src="%s" defer></script>\n' % _asset(path_to_files, url_files, 'js/hl.js') +      # the file viewer's colouring
                '<script src="%s" defer></script>\n' % _asset(path_to_files, url_files, 'js/picker.js') +  # the picker of the lists
                '<script src="%s" defer></script>\n' % _asset(path_to_files, url_files, 'js/move.js') +    # the dialog of Move to
                '<script src="%s" defer></script>\n' % _asset(path_to_files, url_files, 'js/words.js') +   # right / wrong: the values that wait
                '<script src="%s" defer></script>\n' % _asset(path_to_files, url_files, 'js/browse.js')
            )
            return {'return': 0, 'html_meta': {'html': body, 'page_title': title,
                                                'page_extra_style': head}}
        except Exception as e:
            return self.cm.error('cserver.browse: %s: %s' % (type(e).__name__, e))

    # ------------------------------------------------------------ cli
    def files_(self, ctx, sweep=False, rebuild=False, clear=False, wait=False, as_json=False, stats=False):
        """The file search of /browse (2026-11-12): the state of the index of the files' names and texts, and its
        upkeep - a sweep (every folder's time, every text file's size and time: what changed outside cMeta), a
        rebuild from nothing, the index removed; --wait waits for the pass to end (a script, a test). --stats: what
        the index holds (the categories, the kinds of files, the biggest folders), as the page's Statistics shows.

            cx cserver.browse files
            cx cserver.browse files --sweep --wait
            cx cserver.browse files --rebuild
            cx cserver.browse files --clear
            cx cserver.browse files --stats
        """
        cfg = self._cserver_config()
        fs = _fx.settings(cfg)
        if fs is None:
            print('the file search is off here: browse_file_search: yes in the cserver config turns it on '
                  '(cx config set cserver --meta.browse_file_search=yes; the Settings page has it)')
            return {'return': 0, 'on': False}
        if clear:
            n = _fx.clear(self._files_dir())
            print('the file index removed (%d file(s)); the next start of the server builds it anew' % n)
            return {'return': 0, 'cleared': n}
        th = None
        if sweep or rebuild:
            fs, th = self._file_index_start(cfg, mode='rebuild' if rebuild else 'sweep')
        elif wait:                                  # a pass running (started by a page) is waited for; none is started
            fs, th = self._file_index_start(cfg)
            th = th or _fx.running()
        if wait and th is not None:
            while th.is_alive():
                th.join(1)
                st = self._file_index_status(cfg)
                if ctx['control'].get('con') and st.get('building'):
                    print('  %s' % st.get('notice', ''), flush=True)
        st = self._file_index_status(cfg)
        if stats:
            st['stats'] = _fx.stats(self._files_dir())
        if as_json:
            print(json.dumps(st, indent=2, ensure_ascii=False, default=str))
            return {'return': 0, 'status': st}
        print('file index: %s' % ('ready' if st.get('ready') else 'not ready'))
        print('  %s' % st['db'])
        print('  %s files in %s folders of %s artifacts; %s texts; %s on disk; built %s%s' % (
            '{:,}'.format(st.get('files', 0)), '{:,}'.format(st.get('dirs', 0)), '{:,}'.format(st.get('arts', 0)),
            '{:,}'.format(st.get('texts', 0)), _size(st.get('size', 0)), st.get('built') or '-',
            ' (the last pass: %s s for the names, %s s for the texts)' % (st.get('names_s'), st.get('texts_s')) if st.get('names_s') else ''))
        if st.get('building'):
            print('  ' + st.get('notice', ''))
        if st.get('error'):
            print('  error: %s' % st['error'])
        s = st.get('settings') or {}
        print('  settings: refresh %s%s, follow cMeta changes %s; repositories %s%s (and none the server hides); keys and '
              'secrets %s; skipped categories %s; skipped folders %s; texts of %s; %s KB; depth %s' % (
            s.get('refresh'), (' (%s min)' % s.get('minutes')) if s.get('refresh') == 'minutes' else '',
            'yes' if s.get('follow') else 'no', ', '.join(s.get('repos') or []) or 'all',
            ('; skipped repositories ' + ', '.join(s.get('skip_repos'))) if s.get('skip_repos') else '',
            'read (names only for key-like files)' if s.get('secrets') else 'never read',
            ', '.join(s.get('skip_cats') or []) or 'none',
            ', '.join(s.get('skip_dirs') or []) or 'none', ', '.join(s.get('text') or []), s.get('max_kb'), s.get('depth')))
        if stats and st['stats'].get('ready'):
            x = st['stats']
            print('\n  %-34s %6s %8s %9s %7s' % ('category', 'arts', 'files', 'size', 'texts'))
            for c in x['categories'][:40]:
                print('  %-34s %6d %8d %9s %7d' % (c['cat'][:34], c['arts'], c['files'], _size(c['bytes']), c['texts']))
            print('\n  extensions: ' + ', '.join('%s %d' % (e['ext'], e['files']) for e in x['exts'][:30]))
            print('  !AI: ' + ', '.join('%s %d' % (a['part'], a['files']) for a in x['ai']))
        return {'return': 0, 'status': st}

    def query_(self, ctx, arg1='', q='', repos='', cats='', after='', before='', sort='', dir='', limit=20,
               as_json=False, names=False, texts=False, as_at=''):
        """Search the artifacts of every plugged repository, as the /browse page does ("search" itself is
        a global alias of find, so this command is called query).

        Args:
            arg1: the query (the first word after the command; or --q=...)
            q: the query: words, "phrases", repo:, cat:, tag:, -tag:, uid:, after:, before:, has:, <key>:<value>,
                _desc:<text>, _desc.<key>:<value>, has:_desc (words search the meta and the text of the _desc)
            repos: repositories, comma-separated (aliases, UIDs or patterns)
            cats: categories, comma-separated (aliases, UIDs or patterns)
            after: created on or after YYYY-MM-DD
            before: created before YYYY-MM-DD
            sort: relevance, updated, created, alias, cat, repo or uid
            dir: asc or desc
            limit: how many rows to print (default 20)
            as_json: print the JSON the page reads instead of a table
            names: the plain words also search the names of the files inside the artifacts (the file index)
            texts: ... and their texts (file:<name or glob> and text:<words> do without the switches)
            as_at: what was known on that day (YYYY-MM-DD, YYYY-MM, YYYY): an artifact from the first day of its
                dated records (ck/<YYYYMMDD>...), or from the day it was created when that is earlier or it has none
        """
        try:
            day = _as_at(as_at)
        except ValueError as e:
            return {'return': 1, 'error': 'as at: %s' % e}
        r = self._search({'q': q or arg1 or '', 'repos': repos, 'cats': cats, 'after': after, 'before': before,
                          'sort': sort, 'dir': dir, 'limit': limit, 'facets': '1' if as_json else '0',
                          'names': '1' if names else '', 'texts': '1' if texts else '', 'as_at': day})
        r.pop('_found', None)
        whole = r.pop('_whole', [])
        r.pop('_as_at', None)
        if day:
            r['as_at'] = {'date': _iso(day), 'hidden': max(0, len(whole) - r['total'])}
        if as_json:
            print(json.dumps(r, indent=2, ensure_ascii=False))
            return {'return': 0, 'result': r}
        rows = r['rows']
        if rows:
            w_alias = min(48, max(len(x['alias']) for x in rows))
            w_cat = min(30, max(len(x['cat']) for x in rows))
            for x in rows:
                print('%-*s  %-*s  %-16s  %s' % (w_alias, x['alias'][:w_alias], w_cat, x['cat'][:w_cat],
                                                 x['updated'] or x['created'], x['repo']))
                for f in x.get('files') or []:          # the files that matched (the file search)
                    print('%*s  in %s%s' % (w_alias, '', f['rel'], (': ' + f['snip'][:120]) if f.get('snip') else ''))
        print('\n%d of %d artifacts match (%d ms); %d shown, sorted by %s' %
              (r['total'], r['of'], r['ms'], len(rows), r['sort']))
        if day:
            print('as at %s: %d more not yet known that day' % (_iso(day), r['as_at']['hidden']))
        for n in r.get('notices') or []:
            print('note: ' + n)
        return {'return': 0, 'total': r['total'], 'rows': rows}
