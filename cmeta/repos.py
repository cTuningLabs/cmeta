"""
cMeta repositories manager

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import errno
import json
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path
import os
import sys
import fnmatch
import time

from . import utils

from .utils.common import _error

# The sensitivity labels of information: a repository declares its own with "sensitivity:" in its _cmr.yaml, an
# artifact may raise its own with "sensitivity:" in its _cmeta (never lower it), and a door (a server's page, an API,
# an agent's key) gives a call a clearance - the repositories and artifacts labelled above it are not found, listed
# or read by that call and every call it makes.
#
# The clearances are the four labels of Microsoft 365, which most organisations use under these or similar words
# (internal for general, restricted for highly-confidential). "personal" is above them: what belongs to a person,
# read through a door by the people it is granted to by name (allow_repos) - and by the clearance personal, the
# server owner's, which reads everything on the server (every person's personal repositories too: give it to the
# owner alone). A word the engine does not know is ranked with personal ("if unsure, the more protective one": a
# label a newer engine adds is never read by mistake by an older one), and so is a repository of secrets (secrets:
# true) or the machine's local repository that declares no label.
#
# A repository without a label is PUBLIC: the labels are an extra layer an organisation adds, repository by
# repository, and nothing changes for the repositories that carry none, whatever clearance a call has (a server sets
# default_sensitivity: general when it wants Microsoft 365's default marking for its unlabelled repositories). A
# person's record without a clearance reads general - a member of the organisation.
SENSITIVITY_LEVELS = ('public', 'general', 'confidential', 'highly-confidential')
SENSITIVITY_SYNONYMS = {'internal': 'general', 'private': 'general', 'conf': 'confidential',
                        'conf-high': 'highly-confidential', 'conf_high': 'highly-confidential',
                        'highly_confidential': 'highly-confidential', 'highly confidential': 'highly-confidential',
                        'restricted': 'highly-confidential'}
SENSITIVITY_PERSONAL = 'personal'
SENSITIVITY_TOP = len(SENSITIVITY_LEVELS)          # the rank of personal and of any word that is no label
SENSITIVITY_DEFAULT = 'public'
CLEARANCE_DEFAULT = 'general'

# The keys of a request that set the scope of a call (CMeta.access): hide_repos and the sensitivity scope
SCOPE_KEYS = ('hide_repos', 'clearance', 'allow_repos', 'write_repos', 'default_sensitivity')


def sensitivity_rank(
    label,  # A label as written in a _cmr.yaml or a _cmeta, any case; None or '' for no label.
):
    """
        The rank of a sensitivity label: 0 public, 1 general, 2 confidential, 3 highly-confidential (a synonym -
        internal, private, conf, conf-high, restricted - is read too), 4 personal and any other word: above every
        clearance.

        Args:
            label: the label as written.
        Returns:
            int or None: the rank; None for no label.
    """
    word = str(label or '').strip().lower()
    if word == '':
        return None

    word = SENSITIVITY_SYNONYMS.get(word, word)

    return SENSITIVITY_LEVELS.index(word) if word in SENSITIVITY_LEVELS else SENSITIVITY_TOP


def sensitivity_label(
    rank,  # A rank (sensitivity_rank).
):
    """The label of a rank, for a message: one of SENSITIVITY_LEVELS, or personal above them."""
    return SENSITIVITY_LEVELS[rank] if 0 <= rank < SENSITIVITY_TOP else SENSITIVITY_PERSONAL


def clearance_rank(
    value,  # A clearance: one of SENSITIVITY_LEVELS or a synonym, any case.
):
    """
        The rank of a clearance: one of the four labels, or personal - the server owner's, which reads
        everything (every person's personal repositories and any word that is no label included). A word that is
        no clearance is refused, never read as "everything".

        Args:
            value: the clearance as given.
        Returns:
            int: the rank.
        Raises:
            ValueError: a word that is no clearance.
    """
    word = str(value or '').strip().lower()
    word = SENSITIVITY_SYNONYMS.get(word, word)

    if word == SENSITIVITY_PERSONAL:
        return SENSITIVITY_TOP

    if word not in SENSITIVITY_LEVELS:
        raise ValueError(f'unknown clearance "{value}": one of {", ".join(SENSITIVITY_LEVELS + (SENSITIVITY_PERSONAL,))}')

    return SENSITIVITY_LEVELS.index(word)


def _scope_words(
    value,  # Repositories: a comma-separated string or a list of aliases, UIDs, alias,UID items and fnmatch patterns.
):
    """
        The words of a list of repositories, lower-cased: a text is split at its commas; an item of a list that is
        alias,UID names its repository by the UID (2026-12-14: names change, UIDs stay - until then such an item
        named nothing, so a hide_repos of ['<alias>,<UID>'] hid nothing). A pattern stays as it is.
    """
    if isinstance(value, str):
        value = value.split(',')

    words = []
    for n in (value or []):
        w = str(n).strip().lower()
        if not w:
            continue
        if ',' in w and not any(c in w for c in '*?['):
            uid = utils.names.split_cmeta_name(w)[1]
            if uid:
                w = uid
        words.append(w)

    return words


def names_and_patterns(
    value,  # Repositories: a comma-separated string or a list of aliases, UIDs, alias,UID items and fnmatch patterns; None for none.
):
    """
        The names (aliases, UIDs) and the fnmatch patterns of a list of repositories, lower-cased; an item of a
        list that is alias,UID is its UID.

        Args:
            value: a comma-separated string or a list.
        Returns:
            tuple: (frozenset of names, tuple of patterns).
    """
    words = _scope_words(value)

    return (frozenset(w for w in words if not any(c in w for c in '*?[')),
            tuple(w for w in words if any(c in w for c in '*?[')))


def _matches(
    alias,  # A repository alias (lower-cased), or ''.
    uid,  # A repository UID (lower-cased), or ''.
    names,  # A set of names.
    patterns,  # A tuple of fnmatch patterns.
):
    """Whether a repository is named by a set of names or one of the patterns (its alias or its UID)."""
    if (alias and alias in names) or (uid and uid in names):
        return True

    for p in patterns:
        if (alias and fnmatch.fnmatchcase(alias, p)) or (uid and fnmatch.fnmatchcase(uid, p)):
            return True

    return False


def scope_for(
    record,  # A person's record: {'clearance': <label>, 'repos': {<repository alias or UID>: 'none' | 'read' | 'write'}}.
    default_sensitivity = None,  # The site's label for the repositories that declare none (general on a site of an organisation), or None: public.
):
    """
        The scope keys of a cm.access call for a person's record - what a door (a server's page, an API, an
        agent's key) adds to every request it makes for that person: the clearance (general without one;
        personal for the server's owner alone: it reads everything), the repositories denied whatever their
        label (hide_repos), the ones granted whatever their label (allow_repos: read or write - the way to
        another person's personal repository), the ones the person may write into (write_repos; 'none' when
        none), and the site's default label of the repositories that declare none. Name the repositories by
        their UIDs where they may be renamed: a denial by an alias that changed no longer denies.

        A door that renders the server's own pages adds the machine's local repository to write_repos when those
        pages keep their state there (and stops a person's own writes into it by its own rules); a door built for
        this engine imports this function, so that an older engine without it fails at the door's start, never open.

        Args:
            record: the person's record.
        Returns:
            dict: the keys to merge into a request.
    """
    record = record or {}
    denied, allowed, writable = [], [], []

    for name, permission in (record.get('repos') or {}).items():
        p = str(permission or 'none').strip().lower()
        if p in ('none', 'no', 'false', '0', ''):
            denied.append(str(name))
        else:
            allowed.append(str(name))
            if p in ('write', 'admin'):
                writable.append(str(name))

    scope = {'clearance': str(record.get('clearance') or CLEARANCE_DEFAULT)}

    if denied:
        scope['hide_repos'] = denied
    if allowed:
        scope['allow_repos'] = allowed

    scope['write_repos'] = writable if writable else 'none'

    if default_sensitivity is not None and str(default_sensitivity).strip() != '':
        scope['default_sensitivity'] = str(default_sensitivity).strip()

    return scope


# Migration stubs followed in this process, so that each notice is printed once
_migrated_notices = set()

# How many stubs in a row a lookup follows before it gives up (a stub pointing to a stub)
MAX_MIGRATED_HOPS = 8

# The index lock (`<home>/index.lock`): a full reindex holds it for its whole rebuild and swap, the index of
# pulled or plugged repositories for its duration, every write of a record for a moment. A writer that finds
# it held waits (saying so after INDEX_LOCK_NOTICE_SECONDS) up to INDEX_LOCK_TIMEOUT seconds, which the
# environment variable changes.
INDEX_LOCK_TIMEOUT_ENV = 'CMETA_INDEX_LOCK_TIMEOUT'
INDEX_LOCK_TIMEOUT = 600
INDEX_LOCK_NOTICE_SECONDS = 3

# A run of the index at a console without --verbose shows nothing of its progress for this long; a run that takes
# longer shows it from then on as --verbose does, the lines of its first seconds first (see _IndexProgress)
INDEX_PROGRESS_AFTER_SECONDS = 3

# A link is not followed out of the repository it is in (utils.files.stays_in_repo). What a run of the index left
# out for that reason is said in one line per repository and kept with the repository's record in the index of the
# repositories, under a key of its own that no code from before reads: {'count': <how many>, 'entries': [{'path':
# <the link>, 'what': <what it is there>, 'to': <its real place>, 'category': <for an entry among the artifacts of
# a category>}]} - the first LINKS_KEPT of them (a repository full of links must not fill the index that every
# process loads). "cx repo links" lists them.
KEY_LINKS_LEFT_OUT = 'links_left_out'
LINKS_KEPT = 100

# The mark of the wall in the index of the repositories - a key at its top that no code from before reads. Every
# index that a walled engine built whole carries it. An index without it was last written by an engine that followed
# links out of a repository: it may name, as artifacts of a repository, folders that a link brought there, and a
# record is believed until its repository is indexed again. The first start that finds no mark builds the index
# again, whole, once (Repos.init); an older engine that indexes the same home afterwards writes the index without
# the mark, and the next start of a walled one builds it again. A later change of the rule that the records of
# before must not survive raises the number.
KEY_INDEX_WALL = 'links_wall'
INDEX_WALL = 1

# The name of a repository on this machine. A repository says its own name - `artifact: <alias>,<UID>` in its
# _cmr.yaml - and that file is content of the repository: whoever may push the repository writes it. The machine
# remembers the name each folder was registered with, in the registration of the folder (repos.json, under its
# `meta`, which every engine since the registration file exists writes back as it read it): a name that a file
# gives itself later is said and is not taken by itself (Repos._settle_names). In a record of the index of the
# repositories: the alias a repository was registered with, while it is found by a newer one (a rename that was
# not registered yet; the scope of a call means both, see Repos._scope_aliases), and what differs between the
# name it has here and the name its file says (for "cx repo list"). In the index of the repositories, under a
# key of its own that no lookup reads: the registered folders left out of the index because another folder is
# the repository of their UID, and the ones called "repo-<UID>" because another repository has their alias.
KEY_REPO_REGISTERED = 'registered'
KEY_REPO_REGISTERED_ALIAS = 'registered_alias'
KEY_REPO_NAMED = 'named'
KEY_INDEX_LEFT_OUT_REPOS = 'left_out_repos'
KEY_PAIRS_NOT_ANSWERED = 'pairs_not_answered'       # of an answer: the pairs (one UID in two folders, a protected repository concerned) that it leaves out

_pairs_said = set()                                 # the pairs that a lookup of many said it leaves out (one line per process)
NAME_SHOWN = 80                 # what a line shows of a name that a file gives (a file's words are data)

LINK_DESCRIPTOR = 'the descriptor of the repository'
LINK_SUBDIR = 'the folder of its content (the subdir of its descriptor: by its name or through a link)'
LINK_CATEGORIES = 'the folder of its categories'
LINK_CATEGORY = 'the folder of a category'
LINK_CATEGORY_META = 'the meta file of a category'
LINK_ARTIFACTS = 'the folder of the artifacts of a category'
LINK_SHARD = 'a shard folder'
LINK_ARTIFACT = 'the folder of an artifact'
LINK_META = 'the meta file of an artifact'


def _shown(
    name,  # A name as a file gives it.
):
    """A name that a file gives, as a line may show it: printable characters only, and not without end."""
    text = ''.join(c if c.isprintable() else '?' for c in str(name or ''))

    return text if len(text) <= NAME_SHOWN else text[:NAME_SHOWN] + '...'


def _index_warning(
    *lines,  # The first line of the warning (after its prefix), then the lines that list what it names.
    blank = False,  # An empty line before it (it ends a bar of --verbose that stands on the line).
):
    """
        A warning of a run of the index that is said whatever the console: on the standard output with the prefix
        "cMeta warning: ", written at once, in one write.

        A worker process of a server runs the index too, and its standard output is a pipe or a log, never a
        terminal: a plain print stayed in the worker's buffer until the worker ended, so a server's log got the
        lines late and a reader of the last line of an answer on that pipe got them there. A line that cannot be
        written - a closed pipe, an output that went away - is dropped and never stops the index; a character
        the output cannot encode is written as an escape (\\u0444).
    """
    text = ('\n' if blank else '') + 'cMeta warning: ' + '\n'.join(lines)

    try:
        print (text, flush=True)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, 'encoding', None) or 'ascii'
        try:
            print (text.encode(encoding, 'backslashreplace').decode(encoding, 'replace'), flush=True)
        except (OSError, ValueError):
            pass
    except (OSError, ValueError):
        pass


class _IndexProgress:
    """
        The progress of one run of the index (`Repos._index`): the lines and the bars that --verbose shows.

        With `verbose` every line is printed at once and a bar is drawn for each long loop at a console, as before.
        Without it, at a console (`con`), the lines are kept: once the run is INDEX_PROGRESS_AFTER_SECONDS old, the
        next line or step of a loop prints the kept lines and from then on everything as --verbose would - the
        author, 2026-12-14: "if we are not verbose but for indexing, if it takes more than 3 secs, we start showing
        full progress status as if verbose". Its bars are drawn on a terminal only: a log or a pipe gets the lines.
        A shorter run says nothing more than before, and without a console nothing is shown.

        The bars are written to the standard output: it is not an error (the standard error is for errors only). A
        line that cannot be written - a closed pipe (`cx --reindex | head -1`), an output that went away - stops the
        progress, never the index; a character the output cannot encode is written as an escape (\\u0444).
    """

    def __init__(
        self,
        con = False,  # A console: the progress may be shown.
        verbose = False,  # Show everything at once (--verbose).
        after = None,  # Seconds of silence of a run without --verbose (None: INDEX_PROGRESS_AFTER_SECONDS).
        now = None,  # The clock (time.monotonic; a test passes its own).
        bars = None,  # Draw bars in a run without --verbose (None: when the standard output is a terminal).
    ):
        self.con = bool(con)
        self.verbose = bool(verbose)
        self.late = self.con and not self.verbose
        self.after = INDEX_PROGRESS_AFTER_SECONDS if after is None else after
        self.now = now if now is not None else time.monotonic
        self.started = self.now()
        self.shown = self.verbose
        self.kept = []
        self.broken = False       # the output cannot be written any more: nothing more is shown

        # (asked only when the progress may come late: a scan without a console - every find in a category that is
        # not indexed - never asks)
        if bars is None and self.late:
            try:
                bars = sys.stdout.isatty()
            except (AttributeError, ValueError, OSError):
                bars = False
        self.bars = bool(bars)

    def _print(
        self,
        line,  # A line of the progress.
    ):
        """One line on the standard output: a line that cannot be written stops the progress, never the index."""
        if self.broken:
            return

        try:
            print (line, flush=True)
        except UnicodeEncodeError:
            # (a pipe on a Windows whose code page is not UTF-8, and a path with a character it does not have)
            encoding = getattr(sys.stdout, 'encoding', None) or 'ascii'
            try:
                print (line.encode(encoding, 'backslashreplace').decode(encoding, 'replace'), flush=True)
            except (OSError, ValueError):
                self.broken = True
        except (OSError, ValueError):
            self.broken = True

    def check(self):
        """
            In a run without --verbose: once the run is long, prints the kept lines and shows everything from then on.
            Returns True when the progress is shown.
        """
        if self.shown or not self.late:
            return self.shown

        if self.now() - self.started < self.after:
            return False

        self.shown = True

        for line in self.kept:
            self._print(line)
        self.kept = []

        return True

    def say(
        self,
        line = '',  # A line of the progress.
        final = False,  # A closing line: printed when the progress is shown, never the reason to show it.
    ):
        """A line that --verbose prints: printed, kept for later, or dropped (without a console)."""
        if self.shown:
            self._print(line)
        elif self.late and not final:
            self.kept.append(line)
            self.check()

    def steps(
        self,
        items,  # The steps of a loop (a list).
        desc,  # The words before the bar.
    ):
        """
            The steps of a long loop with the bar that --verbose draws (at a console). In a run without --verbose
            the bar starts at the step where the progress is shown, with the steps done before it counted.
        """
        from tqdm import tqdm

        if self.verbose:
            yield from tqdm(items, disable = not self.con, desc = desc, file = sys.stdout)
            return

        if not self.late:
            yield from items
            return

        total = len(items)
        bar = None

        try:
            for i, item in enumerate(items):
                if bar is None and self.check() and self.bars and not self.broken:
                    bar = tqdm(total = total, initial = i, desc = desc, file = sys.stdout)

                yield item

                if bar is not None:
                    bar.update(1)
        finally:
            if bar is not None:
                bar.close()

class Repos:
    """
    cMeta repositories manager.
    """
    
    ###################################################################################################
    def __init__(
        self,
        cfg: Dict[str, Any],  # Configuration dictionary.
        home_path: Path,  # Path to repositories directory.
        index_path: Path,  # Path to index directory.
        repos_config_path: Path,  # Path to repositories config file.
        logger: logging.Logger = None,  # Logger instance (optional).
        index_extension: str = '.pkl',  # Index file extension.
        fail_on_error: bool = False,  # If True, raise exception on error.
        match_version_func = None,  # Callback used to evaluate version matching rules.
    ):
        """
            Initialize Repos manager.

            Args:
                cfg (Dict[str, Any]): Configuration dictionary.
                home_path (Path): Path to repositories directory.
                index_path (Path): Path to index directory.
                repos_config_path (Path): Path to repositories config file.
                logger (logging.Logger | None): Logger instance (optional).
                index_extension (str): Index file extension.
                fail_on_error (bool): If True, raise exception on error.
                match_version_func: Callback used to evaluate version matching rules.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """
        self.cfg = cfg
        self.home_path = home_path
 
        self.index_path = index_path
        self.file_cache = {}

        self.index_extension = index_extension

        self.repos_config_path = repos_config_path
        self._repositories = []
        self.fail_on_error = fail_on_error
        self.match_version_func = match_version_func

        # Create a child logger that inherits CMeta's configuration
        self.logger = logging.getLogger(__name__) if logger is None else logger.getChild("repos")
        self.logger.debug("Initializing Repos class ...")

        self.KEY_INDEX_UIDS = 'uids'
        self.KEY_INDEX_LOWERCASE_ALIASES = 'lowercase_aliases'

        # In the index of a category that has such folders: UID -> the records of the folders left out of the
        # index because another folder carries their UID (one UID names one artifact, see `index`), in the order
        # in which they would take its place
        self.KEY_INDEX_LEFT_OUT = 'left_out'

        # In the index of the categories: UID -> the records of the copies of a category that an index run passed
        # over because a repository before theirs carries that category (see `index`). A key of its own, on
        # purpose: a lookup never reads it, so a category that two repositories carry is listed and said, and is
        # used as it always was - also by a process that loaded an engine from before this key (2026-12-08), and by
        # an older engine on the same home. Under KEY_INDEX_LEFT_OUT such a process, with the setting duplicate_uids
        # "error", refused the category and every command of it
        self.KEY_INDEX_LEFT_OUT_CATEGORIES = 'left_out_categories'

        # One UID in two folders, at a lookup: what the setting duplicate_uids says ('warn': the record that is in
        # the index is answered, as since 2026-11-28; 'error': the lookup fails until one of the folders is
        # settled - cx repo duplicates --fix). Resolved once per process, and only when such a UID is met, by
        # duplicate_uids_reader (CMeta sets it: the environment variable, then the key of the config default)
        self.duplicate_uids = None
        self.duplicate_uids_reader = None
        self._duplicate_uids_reading = False

        # One UID in two folders where a protected repository is concerned (pair_counts): what this machine
        # remembers of protected repositories is read by machine_memory_reader (CMeta sets it: through its own
        # engine object - the one of the lookup that asks, never another caller's; cmeta/protected.py, memory_now).
        # Without one, what the machine remembers counts as "cannot be read"
        self.machine_memory_reader = None

        # In repos.json: a registered repository whose folder could not be reached when the index was last built
        # (a detached drive, a share that is down). It stays registered and is indexed again when it is back.
        self.KEY_REPO_UNREACHABLE = 'unreachable'

        self._soft_lock_registered = False   # the repositories that ask for the soft lock were read once (init)

        # The scope of the current call (CMeta.access with hide_repos): the repositories whose artifacts are not
        # found, listed or read - names (aliases, UIDs) in a set, patterns (with * ? [) in a list, lower-cased.
        # Empty = everything. The repositories themselves stay listed by the repo category: only their contents hide.
        self.hidden_repos = ()
        self._hidden_names = frozenset()
        self._hidden_patterns = ()

        # The sensitivity scope of the current call (CMeta.access with clearance / allow_repos / write_repos):
        # the clearance = the rank up to which the repositories' labels (sensitivity in _cmr.yaml) and the
        # artifacts' own (sensitivity in _cmeta) are read - None = no clearance, everything as before; the
        # repositories read whatever their label (a named grant); the write scopes = the repositories the call
        # may write into, one (names, patterns) per nested scope, every one of them must allow a write - () = no
        # write scope, every write goes through as before. The labels of the registered repositories and the
        # verdict on each repository are kept per scope (the caches); what each _cmr.yaml said when it was last
        # read is kept per process, by its time and size.
        self.clearance = None
        self._allow_names = frozenset()
        self._allow_patterns = ()
        self._write_scopes = ()
        self._default_rank = SENSITIVITY_LEVELS.index(SENSITIVITY_DEFAULT)
        self._label_cache = None
        self._verdicts = {}
        self._cmr_seen = {}

        # The aliases of the indexed repositories for the scope of a call (_scope_aliases): by UID, the alias a
        # repository is found by and the one it was registered with - kept for the index of the repositories as
        # it was last read
        self._names_cache = None

    ###################################################################################################
    def push_hidden_repos(
        self,
        names,  # Repositories to hide: a comma-separated string, a list, or None / '' for no change.
    ):
        """
            Hide the artifacts of more repositories for the calls that follow, until pop_hidden_repos(saved).

            Args:
                names: aliases, UIDs or fnmatch patterns, as a comma-separated string or a list (an item of a list
                    that is alias,UID: its UID).
            Returns:
                tuple: what to hand back to pop_hidden_repos() to restore the previous scope.
        """
        saved = (self.hidden_repos, self._hidden_names, self._hidden_patterns)

        words = _scope_words(names)
        if not words:
            return saved

        hidden = tuple(sorted(set(self.hidden_repos) | set(words)))
        self.hidden_repos = hidden
        self._hidden_names = frozenset(w for w in hidden if not any(c in w for c in '*?['))
        self._hidden_patterns = tuple(w for w in hidden if any(c in w for c in '*?['))

        return saved

    def pop_hidden_repos(
        self,
        saved,  # What push_hidden_repos() returned.
    ):
        """Restore the scope that push_hidden_repos() replaced."""
        self.hidden_repos, self._hidden_names, self._hidden_patterns = saved

    ###################################################################################################
    def push_scope(
        self,
        hide_repos = None,  # Repositories whose artifacts are hidden (as push_hidden_repos).
        clearance = None,  # The highest sensitivity label read: public, general, confidential, highly-confidential (or a synonym), personal (everything).
        allow_repos = None,  # Repositories read whatever their label (aliases, UIDs, patterns) - a named grant.
        write_repos = None,  # The only repositories the call may write into (aliases, UIDs, patterns); 'none' = no write at all.
        default_sensitivity = None,  # The label of a repository that declares none, when a clearance applies (public).
    ):
        """
            Narrow the scope of the calls that follow, until pop_scope(saved). A nested scope only narrows: hidden
            repositories are added, the lower clearance holds, a write scope is added (every one of them must
            allow a write); a named grant (allow_repos) and the default label count only where no clearance
            holds yet - a call made inside a cleared one never reads or writes more than it.

            Args:
                hide_repos, clearance, allow_repos, write_repos, default_sensitivity: the keys of the request.
            Returns:
                tuple: what to hand back to pop_scope() to restore the previous scope.
            Raises:
                ValueError: a clearance that is none of the four labels, a default label that is empty.
        """
        saved = (self.push_hidden_repos(hide_repos), self.clearance, self._allow_names, self._allow_patterns,
                 self._write_scopes, self._default_rank, self._label_cache, self._verdicts)

        try:
            cleared = self.clearance is not None

            if clearance is not None and str(clearance).strip() != '':
                rank = clearance_rank(clearance)
                self.clearance = rank if self.clearance is None else min(self.clearance, rank)

            if default_sensitivity is not None and str(default_sensitivity).strip() != '':
                rank = sensitivity_rank(default_sensitivity)
                # inside a cleared call the default only rises
                self._default_rank = max(self._default_rank, rank) if cleared else rank

            if not cleared:
                names, patterns = names_and_patterns(allow_repos)
                if names or patterns:
                    self._allow_names = self._allow_names | names
                    self._allow_patterns = self._allow_patterns + patterns

            if write_repos is not None and write_repos != '' and write_repos != []:
                names, patterns = names_and_patterns(write_repos)
                if names == frozenset(['none']) and not patterns:
                    names = frozenset()
                self._write_scopes = self._write_scopes + ((names, patterns),)

            # the labels and the verdicts are worked out again for this scope
            self._label_cache = None
            self._verdicts = {}
        except ValueError:
            self.pop_scope(saved)
            raise

        return saved

    def pop_scope(
        self,
        saved,  # What push_scope() or suspend_scope() returned.
    ):
        """Restore the scope that push_scope() or suspend_scope() replaced."""
        self.pop_hidden_repos(saved[0])
        (self.clearance, self._allow_names, self._allow_patterns, self._write_scopes,
         self._default_rank, self._label_cache, self._verdicts) = saved[1:8]
        if len(saved) > 8 and saved[8] is True:
            from . import protected as _pr
            _pr.suspend(False)

    def suspend_scope(self):
        """
            No scope at all for the calls that follow, until pop_scope(saved): for what a server does for itself
            inside a request it serves for a person - a model built once per process for every viewer (the scope
            is applied to what is shown), its own state kept in the machine's local repository. Never around
            what the person asked to read or write.

            The scope of a call lives on this object, not in a thread: threads that work for ONE call through ONE
            engine object share it. A thread that acts through the object while another has set the scope aside
            acts without it; and each caller puts back what IT saved, so two threads that set the scope aside, or
            narrow it, in moments that cross can leave the object with what the other had set - no scope, or a
            narrower one - until the call ends (cmeta/protected.py, carry: what a page with threads does about
            it).

            Returns:
                tuple: what to hand back to pop_scope() to restore the scope.
        """
        saved = (self.push_hidden_repos(None), self.clearance, self._allow_names, self._allow_patterns,
                 self._write_scopes, self._default_rank, self._label_cache, self._verdicts, True)

        # the lock of protected repositories is set aside with the scope: their NAMES may be listed for a model of
        # every viewer; nothing of them opens without the keys of a call (cmeta/protected.py)
        from . import protected as _pr
        _pr.suspend(True)

        self.hidden_repos, self._hidden_names, self._hidden_patterns = (), frozenset(), ()
        self.clearance = None
        self._allow_names, self._allow_patterns = frozenset(), ()
        self._write_scopes = ()
        self._default_rank = SENSITIVITY_LEVELS.index(SENSITIVITY_DEFAULT)
        self._label_cache = None
        self._verdicts = {}

        return saved

    @property
    def given(self):
        """Whether somebody GAVE the current call a scope: hidden repositories, a clearance, a named grant, a write
        scope, a default label of its own - what a shell never has. (`scoped` asks what is hidden for the call, and
        counts a locked protected repository in, which a shell has too.)"""
        return bool(self.hidden_repos or self.clearance is not None or self._allow_names or self._allow_patterns or
                    self._write_scopes or self._default_rank != SENSITIVITY_LEVELS.index(SENSITIVITY_DEFAULT))

    @property
    def scoped(self):
        """Whether the current call has a scope that hides something: hidden repositories, a clearance, or a
        protected repository whose key the call does not hold (cmeta/protected.py: locked = hidden)."""
        if self.hidden_repos or self.clearance is not None:
            return True
        from . import protected as _pr
        return bool(_pr.locked_uids()) or _pr.any_strict()

    @property
    def write_scoped(self):
        """Whether the current call may write into some repositories only (write_repos)."""
        return bool(self._write_scopes)

    def _repo_label(
        self,
        path,  # The folder of a registered repository (where its _cmr.yaml is), or None.
        meta,  # Its meta as the index holds it.
    ):
        """
            What decides a repository's label - (sensitivity, secrets, permanent) - as its _cmr.yaml says NOW: a
            label edited by hand counts at once, without a reindex (the index is asked when the file cannot be
            read: a detached drive). The file is read again only when its time or size changed.
        """
        from_index = (meta.get('sensitivity'), bool(meta.get('secrets')), bool(meta.get('permanent')))

        if not path:
            return from_index

        filename = os.path.join(path, self.cfg['repo_meta_desc'])

        try:
            st = os.lstat(filename)

            # (a descriptor that became a link since the index read it is followed inside its repository only:
            # one that leaves it is another file's content and says nothing of this repository - the index is asked)
            if utils.files.is_link(st = st):
                if not utils.files.stays_in_repo(self.wall(path), filename, st = st):
                    return from_index

                st = os.stat(filename)
        except OSError:
            return from_index

        stamp = (st.st_mtime_ns, st.st_size)
        seen = self._cmr_seen.get(filename)
        if seen is not None and seen[0] == stamp:
            return seen[1]

        r = utils.files.safe_read_file(filename, timeout = 0, fail_on_error = False, logger = self.logger)
        data = r.get('data') if r.get('return', 1) == 0 else None
        if not isinstance(data, dict):
            return from_index

        # "permanent" is the engine's own word for its internal and local repositories: taken from the index too
        label = (data.get('sensitivity'), bool(data.get('secrets')), bool(data.get('permanent')) or from_index[2])
        self._cmr_seen[filename] = (stamp, label)

        return label

    def _rank_of(
        self,
        uid,  # The UID of a registered repository.
        label,  # The label its _cmr.yaml declares (sensitivity), or None.
        secrets,  # Whether it is a repository of secrets.
        permanent,  # Whether it is one of the engine's own (internal, local).
    ):
        """
            The sensitivity rank of a repository and what decided it: ('label') its own label - a synonym read
            too, personal and any word that is no label above every clearance -, else ('secrets') a repository of
            secrets and ('local') the machine's own repository - its logs, caches and config artifacts are no
            public data - are above every clearance: read under one by a named grant only; ('engine') the
            engine's internal repository is public whatever the default, so that the categories are found by any
            clearance; ('default') any other takes the default of the scope (public, unless default_sensitivity).

            Returns:
                tuple: (rank, 'label' | 'secrets' | 'local' | 'engine' | 'default').
        """
        rank = sensitivity_rank(label)
        if rank is not None:
            return rank, 'label'

        if secrets:
            return SENSITIVITY_TOP, 'secrets'

        local_uid = str((self.cfg.get('repo_local_meta') or {}).get('artifact') or '').split(',')[-1].strip().lower()
        if local_uid and str(uid or '').lower() == local_uid:
            return SENSITIVITY_TOP, 'local'

        if permanent:
            return 0, 'engine'

        return self._default_rank, 'default'

    def scope_table(
        self,
        scope = None,  # The keys of a scope to report on (as scope_for() gives them), or None: the scope of the current call.
    ):
        """
            What a scope means for every registered repository: its label and whether the calls of that scope
            read it and write into it, and why - for a page of users and their rights, for `cx repo scope`. It
            says what the engine enforces (the same functions decide), reads nothing of a repository but its
            _cmr.yaml, and names every repository: for administrators - a door shows a person their own rows only.
            With a scope given, the scope of the current call is set aside for the report (an administrator's page
            reports on another person's record).

            Args:
                scope (dict): hide_repos, clearance, allow_repos, write_repos, default_sensitivity - or None.
            Returns:
                list of dict, by alias: {'alias', 'uid', 'path', 'label' (as written in _cmr.yaml, or None),
                'sensitivity' (the label that counts), 'rank', 'from' ('label', 'secrets', 'local', 'engine',
                'default'), 'read' (bool), 'write' (bool), 'why' ('open': no clearance; 'clearance': within it;
                'granted': above it, granted by name; 'label': above it; 'denied': hidden by name)}.
            Raises:
                ValueError: a clearance of the scope that is none of the four labels.
        """
        outer = inner = None
        if scope is not None:
            outer = self.suspend_scope()
            try:
                inner = self.push_scope(**{key: scope.get(key) for key in SCOPE_KEYS})
            except ValueError:
                self.pop_scope(outer)
                raise

        try:
            rows = []

            r = self.find_in_index('repo', self.cfg['category_repo_uid'], scope = False)
            for a in (r.get('artifacts') or []) if r.get('return', 1) == 0 else []:
                parts = a.get('cmeta_ref_parts') or {}
                alias, uid = parts.get('artifact_alias'), parts.get('artifact_uid')
                al, ul = str(alias or '').lower(), str(uid or '').lower()

                label, secrets, permanent = self._repo_label(a.get('path'), a.get('cmeta') or {})
                rank, source = self._rank_of(uid, label, secrets, permanent)

                denied, granted, ul = self._scope_aliases(al, ul)

                if any(_matches(x, ul, self._hidden_names, self._hidden_patterns) for x in denied):
                    why = 'denied'
                elif self.clearance is None:
                    why = 'open'
                elif rank <= self.clearance:
                    why = 'clearance'
                elif _matches(granted, ul, self._allow_names, self._allow_patterns):
                    why = 'granted'
                else:
                    why = 'label'

                rows.append({'alias': alias, 'uid': uid, 'path': a.get('path'),
                             'label': None if label is None or str(label).strip() == '' else str(label),
                             'sensitivity': sensitivity_label(rank), 'rank': rank, 'from': source,
                             'read': not self.repo_hidden(None, alias = alias, uid = uid),
                             'write': self.write_refused(alias, uid) is None, 'why': why})

            rows.sort(key = lambda row: str(row['alias'] or row['uid'] or '').lower())

            return rows
        finally:
            if scope is not None:
                self.pop_scope(inner)
                self.pop_scope(outer)

    def repo_rank(
        self,
        alias = None,  # The repository alias.
        uid = None,  # The repository UID.
    ):
        """
            The sensitivity rank of a registered repository (see _rank_of): its label in _cmr.yaml, else what it
            is - a repository of secrets and the machine's local one above every clearance, the engine's internal
            one public - or the default of the scope (public, unless default_sensitivity).

            Args:
                alias, uid: the repository.
            Returns:
                int: the rank.
        """
        if self._label_cache is None:
            cache = {}

            r = self.find_in_index('repo', self.cfg['category_repo_uid'], scope = False)
            for a in (r.get('artifacts') or []) if r.get('return', 1) == 0 else []:
                parts = a.get('cmeta_ref_parts') or {}
                label, secrets, permanent = self._repo_label(a.get('path'), a.get('cmeta') or {})
                rank = self._rank_of(parts.get('artifact_uid'), label, secrets, permanent)[0]
                for key in (parts.get('artifact_alias'), parts.get('artifact_uid')):
                    if key:
                        cache[str(key).lower()] = rank

            self._label_cache = cache

        a, u = str(alias or '').lower(), str(uid or '').lower()

        rank = self._label_cache.get(u) if u else None
        if rank is None and a:
            rank = self._label_cache.get(a)

        return self._default_rank if rank is None else rank

    def effective_rank(
        self,
        cmeta_ref_parts,  # The cmeta_ref_parts of an artifact (repo_alias, repo_uid), or None.
        cmeta = None,  # Its _cmeta (its own label), or None.
    ):
        """
            The sensitivity rank an artifact has where it is: its repository's, or its own label when that is
            higher (an artifact raises its label, never lowers it).

            Args:
                cmeta_ref_parts, cmeta: the artifact.
            Returns:
                int: the rank.
        """
        parts = cmeta_ref_parts or {}
        rank = self.repo_rank(parts.get('repo_alias'), parts.get('repo_uid'))

        own = sensitivity_rank(cmeta.get('sensitivity')) if isinstance(cmeta, dict) else None

        return rank if own is None else max(rank, own)

    def artifact_hidden(
        self,
        cmeta,  # The _cmeta of an artifact (an index record's 'cmeta').
        alias = None,  # The alias of its repository.
        uid = None,  # The UID of its repository.
    ):
        """
            Whether an artifact's own label (sensitivity in its _cmeta) hides it from the current call: a label
            above the clearance AND above its repository's - a label that only repeats the repository's, or is
            below it, adds nothing (the repository decides: its label, or a named grant). A named grant lifts a
            repository's label, never an artifact's own.
        """
        if self.clearance is None or not isinstance(cmeta, dict):
            return False

        own = cmeta.get('sensitivity')
        if own is None or own == '':
            return False

        own = sensitivity_rank(own)

        return own is not None and own > self.clearance and own > self.repo_rank(alias, uid)

    def write_refused(
        self,
        alias = None,  # The repository alias.
        uid = None,  # The repository UID.
    ):
        """
            Why the scope of the current call does not allow a write into this repository: a repository hidden
            from the call (by name, by pattern or by its label above the clearance) is never written into, and
            every write scope of the call (write_repos) must name it. None when the write may go on - without any
            scope every write goes through, as before.

            Args:
                alias, uid: the repository.
            Returns:
                str or None: the reason, or None.
        """
        if not self.scoped and not self._write_scopes:
            return None

        name = alias or uid or '?'

        if self.scoped and self.repo_hidden(None, alias = alias, uid = uid):
            return f'the repository "{name}" is out of the scope of this call'

        a, u = str(alias or '').lower(), str(uid or '').lower()

        # (a write grant by an alias means the repository that was registered with it: see _scope_aliases)
        denied, granted, u = self._scope_aliases(a, u)

        for names, patterns in self._write_scopes:
            if not _matches(granted, u, names, patterns):
                return (f'this call may not write into the repository "{name}"' if (names or patterns)
                        else 'this call may write into no repository')

        return None

    def _scope_aliases(
        self,
        alias,  # The alias a caller knows a repository by (lower-case), or ''.
        uid,  # Its UID (lower-case), or ''.
    ):
        """
            The aliases by which the scope of a call means a repository - what `hide_repos`, `allow_repos` and
            `write_repos` are matched against when they name a repository by a bare alias (an item written
            alias,UID names it by its UID alone, and a UID never changes here: _settle_names).

            A repository says its own alias, and a file can say another one tomorrow. So a DENIAL means the
            repository by every alias it has or had on this machine - the one it is found by, the one it was
            registered with, the one a record still carries: no rename takes a repository out of a `hide_repos`. A
            GRANT means it by the alias it was registered with alone: no rename brings a repository under an
            `allow_repos` or a `write_repos` written for another name, and none loses the grant it had. A
            repository that is not in the index is known by what the caller says.

            Returns:
                tuple: (the aliases a denial is matched against, the alias a grant is matched against, the UID).
        """
        index_file = os.path.join(str(self.index_path), 'repo' + self.index_extension)

        r = utils.files.safe_read_file_via_cache(index_file, cache=self.file_cache, fail_on_error=False, logger=self.logger)
        index = r.get('data') if r.get('return', 1) == 0 and isinstance(r.get('data'), dict) else None

        if index is None:
            return (alias,), alias, uid

        if self._names_cache is None or self._names_cache[0] is not index:
            by_uid, by_alias = {}, {}

            for repo_uid, record in (index.get(self.KEY_INDEX_UIDS) or {}).items():
                found_by = str((record.get('cmeta_ref_parts') or {}).get('artifact_alias') or '').lower()
                registered = str(record.get(KEY_REPO_REGISTERED_ALIAS) or '').lower() or found_by

                by_uid[str(repo_uid).lower()] = (found_by, registered)
                if found_by:
                    by_alias[found_by] = str(repo_uid).lower()

            self._names_cache = (index, by_uid, by_alias)

        by_uid, by_alias = self._names_cache[1], self._names_cache[2]

        if not uid and alias:
            uid = by_alias.get(alias, '')

        known = by_uid.get(uid) if uid else None
        if known is None:
            return (alias,), alias, uid

        found_by, registered = known

        return tuple(x for x in dict.fromkeys((found_by, registered, alias)) if x) or ('',), registered, uid

    def managing_refused(self):
        """
            Why the scope of the current call does not allow it to manage repositories (make, clone, pull, unzip,
            unplug or delete one): a call that may write into some repositories only manages none. None without
            a write scope.
        """
        if not self._write_scopes:
            return None

        return 'this call may write into some repositories only: it manages none (done from a shell, or by a call without a write scope)'

    def repo_hidden(
        self,
        cmeta_ref_parts,  # The cmeta_ref_parts of an index record (repo_alias, repo_uid) or of a repo artifact.
        alias = None,  # The repository alias, when the parts do not carry it.
        uid = None,  # The repository UID, when the parts do not carry it.
    ):
        """
            Whether a repository is hidden by the scope of the current call: named in hide_repos, or labelled
            above the clearance and not granted by name (allow_repos). The verdict is kept per repository for the
            scope: a search asks it once per record.

            Args:
                cmeta_ref_parts: an index record's parts (its repo_alias / repo_uid) - or None with alias / uid given.
            Returns:
                bool: True when the repository (its alias or its UID) is hidden; False without a scope.
        """
        # a protected repository whose key the call does not hold: hidden (cmeta/protected.py) - asked first, and
        # never kept among the verdicts of the scope (the keys of a call are not its scope)
        from . import protected as _pr
        locked = _pr.locked_uids()
        if locked:
            u0 = uid if uid is not None else (cmeta_ref_parts or {}).get('repo_uid')
            if str(u0 or '').lower() in locked:
                return True

        if not self.hidden_repos and self.clearance is None:
            return False

        if cmeta_ref_parts is not None:
            alias = cmeta_ref_parts.get('repo_alias') if alias is None else alias
            uid = cmeta_ref_parts.get('repo_uid') if uid is None else uid

        key = (alias, uid)
        verdict = self._verdicts.get(key)
        if verdict is not None:
            return verdict

        a = str(alias or '').lower()
        u = str(uid or '').lower()

        # (a denial means the repository by any alias it has or had here, a grant by the one it was registered
        # with: see _scope_aliases)
        denied, granted, u = self._scope_aliases(a, u)

        if any(_matches(x, u, self._hidden_names, self._hidden_patterns) for x in denied):
            verdict = True
        elif self.clearance is not None and not _matches(granted, u, self._allow_names, self._allow_patterns) \
                and self.repo_rank(a, u) > self.clearance:
            # the clearance: a repository labelled above it is hidden, unless it is granted by name
            verdict = True
        else:
            verdict = False

        self._verdicts[key] = verdict

        return verdict

    ###################################################################################################
    def init(
        self,
        con: bool = False,  # Console mode flag (for compatibility).
        verbose: bool = False,  # Enable verbose output (for compatibility).
    ):
        """
            Initialize repositories and index if running for the first time.

            Creates repos directory, local repository, and triggers reindexing if needed.

            Args:
                con (bool): Console mode flag (for compatibility).
                verbose (bool): Enable verbose output (for compatibility).
            Returns:
                dict: Dictionary with 'return': 0 on success, or 'return' > 0 and 'error' on failure.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        trigger_reindex = False

        home_path_local = os.path.join(self.home_path, 'local')

        # Check if repos do not exist (exist_ok: several first runs on one home at once)
        if not os.path.isdir(self.home_path):
            self.logger.debug(f"Creating repos directory in {self.home_path} ...")

            os.makedirs(self.home_path, exist_ok=True)

        # Check local repo there
        if not os.path.isdir(home_path_local):
            self.logger.debug(f"Creating local repo directory in {home_path_local} ...")

            os.makedirs(home_path_local, exist_ok=True)

        repo_local_meta_file = os.path.join(home_path_local, self.cfg['repo_meta_desc'])

        if not os.path.isfile(repo_local_meta_file):
            repo_local_meta = self.cfg['repo_local_meta'].copy()
            repo_local_meta['category'] = 'repo,' + self.cfg['category_repo_uid']

            r = utils.files.safe_write_file(repo_local_meta_file, repo_local_meta, fail_on_error=self.fail_on_error, logger=self.logger)
            if r['return']>0: return r

        # Check if repo file exists
        if not os.path.isfile(self.repos_config_path):
            trigger_reindex = True

            # Need ordered dict (Python >= 3.7)
            repos_paths = {}

            # First local
            repos_paths[home_path_local]={}

            # Then internal repo
            this_module_path = os.path.dirname(os.path.abspath(__file__))
            internal_repo_path = os.path.join(this_module_path, 'internal-repo')
            repos_paths[internal_repo_path]={}

            # Do not sort keys!
            r = utils.files.safe_write_file(self.repos_config_path, repos_paths, fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
            if r['return']>0: return r

        if trigger_reindex or not os.path.isdir(self.index_path):
            # Under the index lock: a process that arrives while another one builds or swaps the index
            # waits for it and then finds the index there, instead of building its own (several first
            # runs on one home at once, or a start during the swap of a full reindex)
            r = self._lock_index('the first run')
            if r['return']>0: return r
            index_lock = r['lock']
            try:
                if trigger_reindex or not os.path.isdir(self.index_path):
                    r = self._index_full(con=con, verbose=verbose)
                    if r['return'] >0: return r
            finally:
                index_lock.release()

        # The repositories that ask for the soft lock (`lock: soft` in their descriptor) are known to the path
        # lock of this process from the start (once per instance: init runs with every access)
        if not self._soft_lock_registered:
            r = self._register_soft_lock_repos()
            if r['return']>0: return r
            self._soft_lock_registered = True

            # The index was last written by an engine from before the wall for links (KEY_INDEX_WALL): it is built
            # again, whole, once - a record of a folder that a link brought into a repository must not be answered
            # by the engine that no longer follows such a link. The rebuild reads this engine's internal repository
            # too, so the two cases below are looked at again after it
            if r.get('before_the_wall'):
                utils.common.console_line('this home was indexed by an engine that followed links out of a repository '
                                          '(a link is not followed out of the repository it is in): indexing it again, whole, once',
                                          'info', logger=self.logger, con=con)
                rr = self._index_behind_the_wall(verbose)
                if rr['return']>0:
                    # (a home this process cannot write: it goes on as before, "cx --reindex" heals it)
                    utils.common.console_line(f'could not index this home again: {rr.get("error", "")} - until "cx --reindex" its index may '
                                              f'name, as artifacts of a repository, folders that a link brought there',
                                              'warning', logger=self.logger, con=con)
                else:
                    self._say_not_indexed(rr, con)

                    r = self._register_soft_lock_repos()
                    if r['return']>0: return r

            # The internal repository the index names is gone: the home was indexed by an installation of the engine
            # that is not there any more (a tool reinstalled onto another Python, a virtual environment made again).
            # Its records named files that are gone ("cx app find cserver" answered a folder that is not there) until
            # a full reindex: the index takes the internal repository of this engine at once
            gone = r.get('internal_repo_gone')
            if gone:
                utils.common.console_line(f'the internal repository this home was indexed with is gone ({gone}): '
                                          f'indexing the one of this engine ({self._this_internal_repo_path()})',
                                          'info', logger=self.logger, con=con)
                r = self.index(con=False, verbose=verbose)
                if r['return']>0:
                    # (a home this process cannot write: it goes on as before, "cx --reindex" heals it)
                    utils.common.console_line(f'could not index the internal repository of this engine: {r.get("error", "")}',
                                              'warning', logger=self.logger, con=con)
                else:
                    self._say_not_indexed(r, con)

            # The engine was upgraded in place: its internal repository is read again, alone (as "cx repo reindex
            # internal" would), so that what the new release brought - a category, an app - is found at once
            stale = r.get('internal_repo_stale') if not gone else None
            if stale:
                utils.common.console_line(f'this engine is {stale[2]}; its internal repository was indexed '
                                          f'at {stale[1] or "an older release"}: indexing it again', 'info',
                                          logger=self.logger, con=con)
                r = self.index(con=False, verbose=verbose, add_repo_paths=[stale[0]])
                if r['return']>0:
                    utils.common.console_line(f'could not index the internal repository of this engine: {r.get("error", "")}',
                                              'warning', logger=self.logger, con=con)
                else:
                    self._say_not_indexed(r, con)

        return {'return':0}

    def _say_not_indexed(
        self,
        r,  # The answer of the quiet run of the index that init made.
        con,  # Console mode flag of init.
    ):
        """
            What a quiet run of the index at the start left out because a name in its meta file is not text (its
            'not_indexed', see `index`): each line with its file and its cure, as a run at the console says it. The
            run is quiet, but the artifact it left out is "not found" by the command that started it, and that
            alone did not say why - a probe UID that YAML read as a number looked like a race of the index under
            load (2026-12-14).
        """
        for d in r.get('not_indexed') or []:
            # (logged by the run already)
            utils.common.console_line(d['why'], 'warning', logger=None, con=con)

        # ... and what it left out because it is a link that leaves its repository, one line per repository
        for d in r.get('links_left_out') or []:
            if not d.get('unreachable'):
                utils.common.console_line(self.links_left_out_line(d), 'warning', logger=None, con=con)

        # ... and what it found about the names and the labels of the repositories (_settle_names)
        for kind, text in r.get('names_said') or []:
            utils.common.console_line(text, kind, logger=None, con=con)

    def _index_behind_the_wall(
        self,
        verbose = False,  # If True, enable verbose output.
    ):
        """
            The full rebuild of an index that an engine from before the wall for links wrote (see KEY_INDEX_WALL),
            under the index lock: several processes that start at once on such a home - a script, the workers of a
            server - wait for the first one and then find the mark; only that one builds.

            Returns:
                dict: the answer of the rebuild ('duplicates', 'not_indexed', 'links_left_out') - or {'return': 0}
                      alone when another process built it meanwhile; 'return' > 0 and 'error' when it cannot be built.
        """
        index_repo_file = os.path.join(self.index_path, 'repo' + self.index_extension)

        what = 'the rebuild of an index from before the wall for links'
        note = f'{what} by pid {os.getpid()} on {utils.files._lock_host_name()} since {time.strftime("%Y-%m-%d %H:%M:%S")}'

        r = self._lock_index(what, note=note)
        if r['return']>0: return r
        index_lock = r['lock']
        try:
            before = self._read_index_file(index_repo_file)
            if before is not None and before.get(KEY_INDEX_WALL) == INDEX_WALL:
                return {'return':0}

            # The rebuild looks at the home of THIS object, and at its protected repositories as they are now, as
            # every run of the index does (see index): it is made by the start of the repositories, where a program
            # that uses the engine as a library has made no call through access yet - the lock looked at no home
            # there, or kept the look of a moment ago, and nothing of a repository that this machine remembers
            # stood.
            from . import protected as _pr

            _pr.home_at(self.repos_config_path)
            _pr.refresh()

            return self._index_full(con=False, verbose=verbose)
        finally:
            index_lock.release()

    @staticmethod
    def links_left_out_line(
        d,  # What a run of the index left out of one repository: {'repo', 'repo_path', 'count', 'entries'}.
    ):
        """
            The one line a run of the index says of a repository that holds links leaving it: how many entries
            were left out, why, the first of them, and the command that lists them.
        """
        count = d.get('count', 0)
        first = (d.get('entries') or [{}])[0]

        return (f'repository "{d.get("repo", "")}" ({d.get("repo_path", "")}): {count} entr{"y" if count == 1 else "ies"} left out - '
                f'a link is not followed out of the repository it is in (the first: "{first.get("path", "")}", '
                f'{first.get("what", "")}, leads to "{first.get("to", "")}"). "cx repo links {d.get("repo", "")}" lists them')

    def links_left_out_in_index(
        self,
        repos = None,  # The UIDs of the repositories to list (None: all of them).
    ):
        """
            What the last run of the index left out of each repository because it is a link that leaves it, from
            the index of the repositories alone (no scan): see KEY_LINKS_LEFT_OUT.

            Returns:
                dict: {'return': 0, 'links_left_out': [{'repo', 'repo_uid', 'repo_path', 'count', 'entries'}]},
                      the repositories in the order of their names.
        """
        out = []

        r = self.find_in_index('repo', self.cfg['category_repo_uid'], scope = False)
        if r['return']>0 and r['return']!=16: return r

        for record in r.get('artifacts') or []:
            parts = record.get('cmeta_ref_parts') or {}
            kept = record.get(KEY_LINKS_LEFT_OUT)

            if not isinstance(kept, dict) or not kept.get('entries'):
                continue

            if repos is not None and parts.get('artifact_uid') not in repos:
                continue

            out.append({'repo': parts.get('artifact_alias') or parts.get('artifact_uid', ''), 'repo_uid': parts.get('artifact_uid', ''),
                        'repo_path': record.get('path', ''), 'count': kept.get('count', len(kept['entries'])),
                        'entries': list(kept['entries'])})

        out.sort(key = lambda d: str(d['repo']).lower())

        return {'return':0, 'links_left_out':out}


    ###################################################################################################
    def _this_internal_repo_path(self):
        """
            The internal repository of this engine: the folder that CMETA_INTERNAL_REPO_PATH names, or the
            `internal-repo` folder next to this module.
        """
        force_internal_repo_path = os.environ.get(self.cfg['env_var_internal_repo_path'], '').strip()
        if force_internal_repo_path != '':
            return os.path.normpath(force_internal_repo_path)

        return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'internal-repo')

    @staticmethod
    def _same_path(path1, path2):
        return os.path.normcase(os.path.normpath(path1)) == os.path.normcase(os.path.normpath(path2))

    ###################################################################################################
    def own_repo(self):
        """
            The home's own repository - the folder `local` of the home, made with it: where the engine and its
            modules keep what is this machine's alone (a cache, a state, a trash, the machine's settings). It is
            known by its folder, never by a name: another repository can call itself `local`, and its UID is the
            same in every home.

            Returns:
                dict or None: {'path', 'alias', 'uid'} from the index of the repositories; None when the index
                              does not hold it (a home that is being set up).
        """
        path = os.path.join(self.home_path, 'local')
        index_file = os.path.join(self.index_path, 'repo' + self.index_extension)

        r = utils.files.safe_read_file_via_cache(index_file, cache=self.file_cache, fail_on_error=False, logger=self.logger)
        index = r.get('data') if r.get('return', 1) == 0 and isinstance(r.get('data'), dict) else {}

        for uid, record in (index.get(self.KEY_INDEX_UIDS) or {}).items():
            if self._same_path(record.get('path') or '', path):
                return {'path': record['path'], 'uid': uid, 'alias': (record.get('cmeta_ref_parts') or {}).get('artifact_alias') or ''}

        return None

    def in_own_repo(
        self,
        artifact,  # A record of the index (its cmeta_ref_parts and its path).
        own = None,  # What own_repo() answered, when the caller has it.
    ):
        """
            Whether an artifact is one of the home's own repository (`own_repo`): its record names that repository,
            and its folder lies in the repository's folder and is reached through no link that leaves it.
        """
        own = own or self.own_repo()
        if own is None or not isinstance(artifact, dict):
            return False

        path = artifact.get('path') or ''

        return (artifact.get('cmeta_ref_parts') or {}).get('repo_uid') == own['uid'] and path != '' and \
               utils.files.is_path_within(own['path'], path) and utils.files.stays_in_repo(self.wall(own['path']), path)

    ###################################################################################################
    def keep_in_line(
        self,
        path,  # The folder of a registered repository.
        word,  # A word of the `meta` of its line in the home's list of repositories (repos.json).
        value,  # What is kept under it; None: the word is taken away.
    ):
        """
            One word of what the home's list of repositories keeps for a folder, written or taken away under the
            lock of the list - in every line that names the folder, however its path is written there. Every engine
            writes the `meta` of a line back as it read it, so a word that an older engine does not know stays.

            Returns:
                dict: 'return' 0 and 'changed' (whether the list was written), 'lines' (how many lines name the
                      folder: with 0 nothing is kept - a folder that the list does not name is no repository of
                      the home); or the error of the read or the write, with nothing changed.
        """
        from . import protected as _pr

        r = utils.files.safe_read_file(self.repos_config_path, lock=True, keep_locked=True, retry_if_not_found=3, fail_on_error=False, logger=self.logger)
        if r['return']>0: return r

        lock, listed = r['file_lock'], r.get('data')

        changed, lines = False, 0

        if isinstance(listed, dict):
            here = _pr._folder_id(path)

            for p, entry in listed.items():
                if not isinstance(entry, dict) or _pr._folder_id(p) != here:
                    continue

                lines += 1
                meta = entry.get('meta')

                if value is None:
                    if isinstance(meta, dict) and word in meta:
                        del meta[word]
                        changed = True

                elif not isinstance(meta, dict) or meta.get(word) != value:
                    if not isinstance(meta, dict):
                        meta = entry['meta'] = {}

                    meta[word] = value
                    changed = True

        if changed:
            # Do not sort keys - preserve order!
            r = utils.files.safe_write_file(self.repos_config_path, listed, file_lock=lock, atomic=True, fail_on_error=False, logger=self.logger, sort_keys=False)
        else:
            r = utils.files.unlock_path(self.repos_config_path, lock, fail_on_error=False, logger=self.logger)

        if r['return']>0: return r

        return {'return': 0, 'changed': changed, 'lines': lines}

    ###################################################################################################
    # The wall of a repository (utils.files.stays_in_repo): a link is not followed out of the repository it is in


    def wall(
        self,
        repo_path,  # The registered folder of a repository (where its _cmr.yaml is).
    ):
        """
            The folder the entries of a repository must stay in - what `utils.files.stays_in_repo` and
            `kind_in_repo` take as their `repo_path`: the repository's own folder, or None (no wall) for the two
            repositories that are this machine's own and that nobody else writes. The engine's internal
            repository is the engine's code (an installer may link each of its files into a store of its own).
            The home's own repository - the folder `local` of the home, known by its folder as in `own_repo` -
            is written by the engine and by the owner of the machine, never by a pull or a push: a link in it
            is the machine's own (a state or a cache kept on another disk), and it is followed as ever.
        """
        if not repo_path:
            return None

        if self._same_path(repo_path, self._this_internal_repo_path()) or \
           self._same_path(repo_path, os.path.join(self.home_path, 'local')):
            return None

        return repo_path

    def wall_of(
        self,
        cmeta_ref_parts = None,  # The cmeta_ref_parts of an artifact (its repo_uid, else its repo_alias), or None.
        path = None,  # A path inside a repository, when the parts name none: the deepest registered repository that holds it.
    ):
        """
            The wall (see `wall`) of the repository an artifact is in: the repository its record names by UID
            (else by alias); for a path alone, the deepest registered repository that holds it - the lookup of "."
            on a command line. None when there is no wall: the engine's own repository, or no registered
            repository found.

            Args:
                cmeta_ref_parts (dict | None): The parts of an index record.
                path (str | None): A path inside a repository.
            Returns:
                str or None: The folder of the repository, or None.
        """
        index_file = os.path.join(self.index_path, 'repo' + self.index_extension)

        r = utils.files.safe_read_file_via_cache(index_file, cache=self.file_cache, fail_on_error=False, logger=self.logger)
        index = r.get('data') if r.get('return', 1) == 0 and isinstance(r.get('data'), dict) else {}
        records = index.get(self.KEY_INDEX_UIDS) or {}

        record = None
        parts = cmeta_ref_parts or {}

        uid = parts.get('repo_uid')
        if uid:
            record = records.get(uid)
        elif parts.get('repo_alias'):
            uids = (index.get(self.KEY_INDEX_LOWERCASE_ALIASES) or {}).get(str(parts['repo_alias']).lower()) or []
            record = records.get(uids[0]) if len(uids) == 1 else None

        if record is None and path:
            best = ''
            for candidate in records.values():
                repo_path = candidate.get('path') or ''
                if repo_path and len(repo_path) > len(best) and utils.files.is_path_within(repo_path, path):
                    record, best = candidate, repo_path

        return self.wall(record.get('path')) if record is not None else None

    def stays_in_repo(
        self,
        path,  # A file or a folder of an artifact, as the engine joins it.
        cmeta_ref_parts = None,  # The cmeta_ref_parts of the artifact (its repository), or None: the repository is found by the path.
        below = None,  # A folder on the way that was asked about already.
    ):
        """
            Does this path stay in its repository (`utils.files.stays_in_repo` with the wall of `wall_of`)? For a
            reader that has the record of an artifact, or its path alone: every folder from the repository down
            to the path, and the path itself, is looked at - a record of the index may be older than the folder.

            Returns:
                bool: False when the path leaves its repository through a link.
        """
        return utils.files.stays_in_repo(self.wall_of(cmeta_ref_parts, path), path, below = below)

    def _meta_file_in(
        self,
        wall,  # The wall of the repository (`wall`).
        folder,  # The folder of an artifact, a category or a repository, which the caller has asked about.
        base,  # The name of the meta file without its extension (_cmeta).
        out = None,  # Collects the meta files that are links leaving the repository, when given.
    ):
        """
            The meta file of a folder - <base>.yaml, else <base>.json, as the index takes them - or None. A meta
            file that is a link leaving the repository is not one (it is another file's content): it is handed to
            `out`, and the other format is looked for. One lstat for each name looked at.
        """
        for ext in ('.yaml', '.json'):
            meta_file = os.path.join(folder, base + ext)
            kind = utils.files.kind_in_repo(wall, meta_file)

            if kind == 'file':
                return meta_file

            if kind == 'out' and out is not None:
                out.append(meta_file)

        return None

    @staticmethod
    def _link_left_out(
        path,  # The link.
        what,  # What it is in its repository (LINK_KINDS).
        category = None,  # For an entry of the artifacts of a category: that category (its folder name).
    ):
        """One entry a run of the index left out because it is a link that leaves its repository."""
        entry = {'path': path, 'what': what, 'to': os.path.realpath(path)}

        if category is not None:
            entry['category'] = category

        return entry


    ###################################################################################################
    def _uid_in_folder(
        self,
        path,  # The folder of an artifact.
        cmeta_ref_parts = None,  # The parts of its record (its repository), or None: the repository is found by the path.
        wall_of = None,  # In a run of the index: record parts -> the wall of their repository as that run knows it (None: `wall_of`, from the index).
    ):
        """
            The UID that the meta file of a folder names, or None (no folder, no meta file, no valid UID - or a
            folder or a meta file reached through a link that leaves its repository: it is not the artifact's).
        """
        if not path or not os.path.isdir(path):
            return None

        wall = self.wall_of(cmeta_ref_parts, path) if wall_of is None else wall_of(cmeta_ref_parts)

        if not utils.files.stays_in_repo(wall, path):
            return None

        meta_file = self._meta_file_in(wall, path, self.cfg['meta_filename_base'])
        if meta_file is None:
            return None

        r = utils.files.safe_read_file(meta_file, fail_on_error=False, logger=self.logger)
        data = r.get('data') if r['return'] == 0 else None

        if not isinstance(data, dict):
            # (the meta of an artifact of a protected repository that does not open for this call - a key handed
            # under the repository's UID that is not its key: WHICH artifact the folder holds is in the clear part,
            # read as it lies on the disk. Such a folder is never taken for one that no longer holds its UID)
            from . import protected as _pr
            data = _pr.clear_meta_on_disk(meta_file)

            if not isinstance(data, dict):
                return None

        r = utils.names.parse_cmeta_name(data.get('artifact'))
        if r['return']>0:
            return None

        uid = r['name'].get('uid')

        return uid if uid is not None and utils.names.is_valid_cmeta_uid(uid) else None

    def _carries(
        self,
        record,  # An index record (one that the index keeps, or one left out).
        uid,  # The UID that the index holds it under.
        wall_of = None,  # In a run of the index: record parts -> the wall of their repository (see `_uid_in_folder`).
    ):
        """
            Whether the folder of a record still carries the UID that the index holds it under: its meta file
            names it (`_uid_in_folder`) - or the record STANDS: its folder is there, in a protected repository that
            this machine remembers and that the current call cannot open (cmeta/protected.py, cannot_open_at).
            What the clear files of such a folder say by now - another UID, or no meta at all - is the word of
            whoever wrote them, and decides nothing for a call that cannot ask the repository itself. A folder
            that is GONE carries nothing, for every call: a place where nothing lies is empty.
        """
        path = record.get('path', '')

        if self._uid_in_folder(path, record.get('cmeta_ref_parts'), wall_of) == uid:
            return True

        from . import protected as _pr

        return bool(path) and os.path.isdir(path) and _pr.cannot_open_at(path)

    def duplicate_uids_mode(
        self,
    ):
        """
            What the setting duplicate_uids says: 'warn' (the default) or 'error' - read once per process by
            `duplicate_uids_reader`, and 'warn' while it is being read (reading the config is itself a lookup).
        """
        if self.duplicate_uids is None:
            if self._duplicate_uids_reading or self.duplicate_uids_reader is None:
                return 'warn'

            self._duplicate_uids_reading = True
            try:
                value = self.duplicate_uids_reader()
            finally:
                self._duplicate_uids_reading = False

            self.duplicate_uids = 'error' if str(value or '').strip().lower() == 'error' else 'warn'

        return self.duplicate_uids

    def duplicates_in_index(
        self,
    ):
        """
            Every artifact UID that two or more folders carry, from the index files alone (no scan): the record
            in the index and the folders left out of it (one UID names one artifact, see `index`). A left-out
            folder is listed only while it still carries the UID; the categories in the order of their names.
            A category that two repositories carry is one of them (`category`: 'category'), since 2026-12-08, and
            so is a registered folder whose UID - or whose alias: its record says `what` - another registered
            repository has (`category`: 'repo', see `_settle_names`), since 2026-12-15.

            Returns:
                dict: {'return': 0, 'duplicates': [{'category', 'uid', 'kept': <record>, 'left_out': [<record>, ...]}]}
        """
        out = []

        names = sorted(os.listdir(self.index_path)) if os.path.isdir(self.index_path) else []

        for name in names:
            if not name.endswith(self.index_extension):
                continue

            path = os.path.join(self.index_path, name)
            if not os.path.isfile(path):
                continue

            r = utils.files.safe_read_file_via_cache(path, cache=self.file_cache, fail_on_error=self.fail_on_error, logger=self.logger)
            if r['return']>0: return r

            index = r['data'] if isinstance(r.get('data'), dict) else {}

            if name == 'repo' + self.index_extension:
                # A registered folder whose UID another registered folder has, and a repository called
                # "repo-<UID>" because another one has its alias (_settle_names): as the last run of the index left them
                for uid, records in sorted((index.get(KEY_INDEX_LEFT_OUT_REPOS) or {}).items()):
                    kept = (index.get(self.KEY_INDEX_UIDS) or {}).get(uid)

                    if len(records) > 0:
                        out.append({'category': 'repo', 'uid': uid, 'left_out': list(records),
                                    'kept': kept if kept is not None else {'path': records[0].get('kept', ''), 'cmeta_ref_parts': {'artifact_uid': uid}}})

                continue

            # (the index of the categories keeps the copies it passed over under a key of its own: see __init__)
            for key in (self.KEY_INDEX_LEFT_OUT, self.KEY_INDEX_LEFT_OUT_CATEGORIES):
                for uid, records in sorted((index.get(key) or {}).items()):
                    kept = (index.get(self.KEY_INDEX_UIDS) or {}).get(uid)
                    left_out = [x for x in records if self._carries(x, uid)]

                    if kept is not None and len(left_out) > 0:
                        out.append({'category': name[:-len(self.index_extension)], 'uid': uid, 'kept': kept, 'left_out': left_out})

        return {'return':0, 'duplicates':out}

    @staticmethod
    def _duplicate_record(
        category,  # The category (its folder name).
        kept,  # The record that is in the index.
        left_out,  # The record of the folder left out of it.
    ):
        """
            One UID found in two folders, as an index run lists it (`duplicates` of its answer): the category,
            the UID, the folder that is in the index and the one left out, each with its repository.
        """
        def repo(record):
            parts = record.get('cmeta_ref_parts', {})
            return parts.get('repo_alias') or parts.get('repo_uid', '')

        return {'category': category, 'uid': kept['cmeta_ref_parts']['artifact_uid'],
                'kept': kept['path'], 'kept_repo': repo(kept),
                'left_out': left_out['path'], 'left_out_repo': repo(left_out)}

    @staticmethod
    def _alias_of(
        record,  # An index record.
    ):
        """
            The alias of a record, in small letters ('' without one).
        """
        parts = record.get('cmeta_ref_parts') or {}

        return str(parts.get('artifact_alias_lowercase') or parts.get('artifact_alias') or '').lower()

    @staticmethod
    def name_said(
        name,  # A name, or a folder, that somebody else may have chosen.
    ):
        """
            A name or a folder as a sentence says it: in double quotes - or, where it holds a double quote or a
            character that does not print (a line break), as Python writes it (repr). The name of a folder is the
            word of whoever writes the folder, and must not read as words of the sentence that carries it.
        """
        text = str(name or '')

        return '"%s"' % text if text.isprintable() and '"' not in text else repr(text)

    def _record_hidden(
        self,
        record,  # An index record (one that the index keeps, or one left out).
        hidden = False,  # Whether the call has a scope that hides repositories.
    ):
        """
            Whether the scope of the call hides the artifact of a record: its repository - or, for a call with a
            clearance, the artifact's own label. The label of an artifact of a protected repository is in its
            sealed meta (the index keeps the clear part): where the call holds the key it is asked of the whole
            meta, opened in memory, as a find asks it; a meta that does not open says what the index says.
        """
        parts = record.get('cmeta_ref_parts') or {}

        if not hidden or not parts.get('repo_uid'):
            return False

        if self.repo_hidden(parts):
            return True

        if self.clearance is None:
            return False

        from . import protected as _pr

        cmeta = _pr.with_full_meta([record])[0].get('cmeta')

        return bool(self.artifact_hidden(cmeta, parts.get('repo_alias'), parts.get('repo_uid')))

    def _folder_said(
        self,
        record,  # An index record.
        hidden = False,  # Whether the call has a scope that hides repositories.
    ):
        """
            The folder of a record as a sentence names it: in quotes (name_said) - or, for a folder that the scope
            of the call hides (_record_hidden), a few words that name nothing.
        """
        if self._record_hidden(record, hidden):
            return 'a folder that this call may not see'

        return self.name_said(record.get('path', ''))

    def pair_counts(
        self,
        kept_path,  # The folder of the copy that the index keeps.
        left_out_path,  # The folder of a copy that the index left out.
    ):
        """
            One UID in two folders: whether a protected repository is CONCERNED - the folder left out lies in a
            protected repository that this home knows as one by more than the word of its folder
            (cmeta/protected.py, how_known: the call holds its key, or this machine kept a pin of its key - what
            the machine remembers is read by machine_memory_reader, through this object's own engine object), and
            the folder that the index keeps does not lie in that repository. Such a pair answers to no lookup by
            its name alone until it is settled (a caller that names the repository of the copy in the index means
            that copy, and is answered as the setting says): the folder in the index would answer in the place of
            the protected repository's own artifact, and what a holder writes for that artifact would land there
            in clear.

            A folder that only calls itself protected - a file named as a key file and a block in _cmr.yaml, which
            whoever writes the folder writes - makes no pair count; nor does a folder left out anywhere else (the
            index keeps the protected repository's own artifact then, or no protected repository holds the UID):
            those are answered as the setting duplicate_uids says.
        """
        from . import protected as _pr

        row = _pr.row_of(left_out_path) if left_out_path and _pr.rows() else None

        if row is None:
            return False

        kept_row = _pr.row_of(kept_path) if kept_path else None

        if kept_row is not None and kept_row['cmp'] == row['cmp']:
            return False

        return _pr.known(row, self.machine_memory_reader)

    def _pairs_concerned(
        self,
        index,  # The index of a category.
        repos,  # The UIDs of the repositories that the caller named, if any.
        hidden = False,  # Whether the call has a scope that hides repositories.
    ):
        """
            The pairs of the index that count for this call (see pair_counts): {UID: [the records left out that
            count]}. Not for a caller that names the repository of the copy in the index and of no copy that
            counts (it means that copy: as the setting says), nor for one that names neither; and nothing of a
            pair whose folders the scope of the call hides, all of them. The cheap questions first: a home without
            a protected repository reads no folder here, and asks nothing of what the machine remembers.
        """
        from . import protected as _pr

        out = {}

        if not _pr.rows() or _pr.remembering():
            return out

        uids = index.get(self.KEY_INDEX_UIDS) or {}

        for uid, records in (index.get(self.KEY_INDEX_LEFT_OUT) or {}).items():
            kept = uids.get(uid)

            if kept is None or not records:
                continue

            counted = [x for x in records
                       if self.pair_counts(kept.get('path', ''), x.get('path', '')) and self._carries(x, uid)]

            if not counted:
                continue

            # (a caller that names repositories: the pair is its business where it names the repository of a copy
            # that counts - one that it may see; naming only the repository of the copy in the index, it means
            # that copy, and naming a repository that its scope hides, it finds nothing there, as always)
            if repos and not [x for x in counted
                              if (x.get('cmeta_ref_parts') or {}).get('repo_uid') in repos and not self._record_hidden(x, hidden)]:
                continue

            if hidden and not [x for x in [kept] + counted if not self._record_hidden(x, hidden)]:
                continue

            out[uid] = counted

        return out

    def _pair_named(
        self,
        index,  # The index of a category.
        pairs,  # _pairs_concerned of it.
        repos,  # The UIDs of the repositories that the caller named, if any.
        asked_uid = None,  # The UID that the caller asked for, if any.
        asked_alias = None,  # Else the alias, in small letters (it may be a pattern), if any.
        hidden = False,  # Whether the call has a scope that hides repositories.
    ):
        """
            The UID of the pair that a lookup NAMES - by the UID, or by an alias with no wildcard that the copy in
            the index or a copy that counts carries -, else None (a pattern, a lookup of everything). The alias of
            a folder that the scope of the call hides names nothing for that call: the alias of an artifact is the
            name of its folder, and such a lookup is answered as if the folder were not there.
        """
        if asked_uid is not None:
            return asked_uid if asked_uid in pairs else None

        if asked_alias is None or '*' in asked_alias or '?' in asked_alias:
            return None

        uids = index.get(self.KEY_INDEX_UIDS) or {}

        for uid in sorted(pairs):
            # (a caller that names repositories asks for the alias of a folder THERE)
            if asked_alias in [self._alias_of(x) for x in [uids[uid]] + pairs[uid]
                               if (not repos or (x.get('cmeta_ref_parts') or {}).get('repo_uid') in repos) and
                               not self._record_hidden(x, hidden)]:
                return uid

        return None

    def _pair_said(
        self,
        category_alias,  # The category.
        uid,  # The UID of a pair.
        kept,  # The record that the index keeps.
        counted,  # The records left out that count.
        hidden = False,  # Whether the call has a scope that hides repositories.
    ):
        """
            The two folders of a pair that counts, as a sentence says them.
        """
        alias = self._alias_said(kept, counted[0], hidden)
        name = f'{alias},{uid}' if alias else uid

        return (f'{category_alias} artifact {self.name_said(name)} is in two folders: {self._folder_said(kept, hidden)} (the one that the index '
                f'keeps) and {self._folder_said(counted[0], hidden)} (left out of the index; it lies in a protected repository '
                f'of this home)')

    def _alias_said(
        self,
        kept,  # The record that the index keeps.
        left_out,  # The first record left out that counts.
        hidden = False,  # Whether the call has a scope that hides repositories.
        lower = False,  # In small letters, as an answer gives it.
    ):
        """
            The alias that a pair is said with: of the copy that the index keeps, else of the copy left out -
            never of a folder that the scope of the call hides (_record_hidden): the alias of an artifact is the
            name of its folder. '' where neither may be said, or neither has one.
        """
        for record in (kept, left_out):
            if self._record_hidden(record, hidden):
                continue

            alias = self._alias_of(record) if lower else (record.get('cmeta_ref_parts') or {}).get('artifact_alias', '')

            if alias:
                return alias

        return ''

    def left_out_in_protected(
        self,
        category_alias,  # The alias of a category.
        path,  # A folder.
    ):
        """
            One UID in two folders: the folder that the index of the category LEFT OUT and that holds `path`, where
            that folder lies in a protected repository of this home (cmeta/protected.py: a folder with a key file
            and the block) - as {'uid', 'alias'}; else None. For the "." of a command line: a current directory
            there names that artifact, which no lookup of many answers (the index keeps another folder under the
            UID). It is asked without a key: it reads the index and the two clear files of the folder, nothing sealed.
        """
        from . import protected as _pr

        if not _pr.rows():
            return None

        r = self.find_in_index('category', 'dd9ea50e7f76467f', category_alias, None)
        if r['return'] >0:
            return None

        for category in r['artifacts']:
            if (category.get('cmeta') or {}).get('no_index', False):
                continue

            r = self.find_in_index(category_alias, category['cmeta_ref_parts']['artifact_uid'], None, None, only_uids = True, scope = False)
            if r['return'] >0:
                continue

            for uid, records in ((r.get('index') or {}).get(self.KEY_INDEX_LEFT_OUT) or {}).items():
                for record in records:
                    folder = record.get('path', '')

                    if folder and utils.files.is_path_within(folder, path) and _pr.row_of(folder) is not None:
                        return {'uid': uid, 'alias': self._alias_of(record)}

        return None

    def _promote_left_out(
        self,
        index_data,  # The index of a category, changed in place.
        uid,  # A UID whose record has just left it.
        wall_of = None,  # In a run of the index: record parts -> the wall of their repository (see `_uid_in_folder`).
    ):
        """
            The record of a UID left the index of a category - its folder was deleted, its repository was unplugged
            or indexed again without it - while folders left out of the index carry that UID (one UID names one
            artifact, see `index`): the first of them that still carries it takes the record, with its alias, so
            that the copy that stays is found at once and not at a later reindex of its repository. The folders
            before it that do not carry the UID any more are forgotten, the ones after it stay left out.

            Returns the record that came in, or None.
        """
        left_out = index_data.get(self.KEY_INDEX_LEFT_OUT) or {}
        records = left_out.pop(uid, [])

        promoted = None

        while promoted is None and len(records) > 0:
            record = records.pop(0)

            if self._carries(record, uid, wall_of):
                promoted = record

        if promoted is None:
            return None

        index_data.setdefault(self.KEY_INDEX_UIDS, {})[uid] = promoted

        alias = str(promoted.get('cmeta_ref_parts', {}).get('artifact_alias', '')).lower()

        if alias != '':
            alias_uids = index_data.setdefault(self.KEY_INDEX_LOWERCASE_ALIASES, {}).setdefault(alias, [])

            if uid not in alias_uids:
                alias_uids.append(uid)

        if len(records) > 0:
            left_out[uid] = records

        return promoted

    ###################################################################################################
    def _write_index_file(
        self,
        index_file,  # The index file (repo.pkl, category.pkl, <category>.pkl).
        data,  # Its new content.
        old = None,  # What it holds now (None: not known, or a new file - written whatever `data` is).
        file_lock = None,  # Its lock when the caller holds it: used by the write, released by a skipped one.
    ):
        """
            An index file written atomically - only when its content changed. The incremental index (a repository
            indexed again, plugged, pulled, unplugged) rewrote EVERY index file at every run until 2026-11-04 (200
            files for an empty repository on the author's home), and every reader - each worker process of a server
            with its own copy of the index - loaded them all again, scanned by the antivirus at their first open.
            A file whose records and aliases are as they were keeps its time; nothing else is different.
        """
        if old is not None and data == old:
            if file_lock is not None:
                utils.files.unlock_path(index_file, file_lock, logger=self.logger)
            self.logger.debug(f'index file {index_file} unchanged: not written')
            return {'return': 0, 'written': False}

        # Use atomic write to avoid corrupting large index files
        r = utils.files.safe_write_file(index_file, data, file_lock=file_lock, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
        if r['return']>0: return r

        return {'return': 0, 'written': True}

    def _read_index_file(
        self,
        index_file,  # The index file.
    ):
        """
            What an index file holds, for the comparison in _write_index_file: None when there is no such file or
            it cannot be read (it is then written).
        """
        if not os.path.isfile(index_file):
            return None

        r = utils.files.safe_read_file(index_file, fail_on_error=False, logger=self.logger)

        return r['data'] if r['return']==0 and isinstance(r.get('data'), dict) else None

    ###################################################################################################
    def _register_soft_lock(
        self,
        path,  # The registered folder of the repository.
        repo_meta,  # Its descriptor (_cmr.yaml, with the extra meta of the registration).
    ):
        """
            A repository whose descriptor says `lock: soft` - one that several systems write at once through
            a shared drive (a Windows tree plugged from WSL2 or a container, a network share), where the OS
            locks of the systems do not see each other - asks the path lock for the soft lock under its folder
            (`utils.files.use_soft_lock_under`), for this process.
        """
        if path and str(repo_meta.get('lock', '')).strip().lower() == 'soft':
            utils.files.use_soft_lock_under(path)
            self.logger.debug(f"repository {path} asks for the soft lock (lock: soft)")

    def _register_soft_lock_repos(self):
        """
            At the start of a process: the repositories of the index that ask for the soft lock (see
            `_register_soft_lock`). The index of repositories is small and read through the cache.

            Returns 'internal_repo_gone': the internal repository the index names when it is another one than
            this engine's and is not there any more, and 'internal_repo_stale': (path, the version indexed, the
            version there) when it is this engine's folder holding another release than the index read - the
            engine upgraded in place (see `init`); 'before_the_wall': the index does not carry the mark of the
            wall for links (KEY_INDEX_WALL) - an engine from before it wrote it last.
        """
        index_repo_file = os.path.join(self.index_path, 'repo' + self.index_extension)
        if not os.path.isfile(index_repo_file):
            return {'return':0}

        r = utils.files.safe_read_file_via_cache(index_repo_file, self.file_cache, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: return r

        internal_repo_gone = None
        internal_repo_stale = None
        this_internal_repo_path = None

        for entry in (r['data'].get(self.KEY_INDEX_UIDS) or {}).values():
            path = entry.get('path')
            meta = entry.get('_cmr') or entry.get('cmeta') or {}
            self._register_soft_lock(path, meta)

            # (the internal repository is known by the name of its folder, as in _index)
            if path and os.path.normpath(path).endswith('internal-repo'):
                if this_internal_repo_path is None:
                    this_internal_repo_path = self._this_internal_repo_path()
                if not self._same_path(path, this_internal_repo_path):
                    if not os.path.isfile(os.path.join(path, self.cfg['repo_meta_desc'])):
                        internal_repo_gone = path
                else:
                    # the same folder with another release in it (pip or uv upgraded the engine in place): the index
                    # is of the release before, so a category the new one brought was not found until a reindex
                    rr = utils.files.safe_read_file(os.path.join(path, self.cfg['repo_meta_desc']),
                                                    fail_on_error=False, logger=self.logger)
                    there = str((rr.get('data') or {}).get('version') or '') if rr['return'] == 0 else ''
                    indexed = str(meta.get('version') or '')
                    if there and there != indexed:
                        internal_repo_stale = (path, indexed, there)

        return {'return':0, 'internal_repo_gone': internal_repo_gone, 'internal_repo_stale': internal_repo_stale,
                'before_the_wall': r['data'].get(KEY_INDEX_WALL) != INDEX_WALL}

    ###################################################################################################
    def _stands_under(
        self,
        index_data,  # The data of the category index file.
        path,  # The folder of the record that is about to be written.
        uid,  # The UID that it is about to be written under.
        at = None,  # A dict kept by a caller that asks for many records of one file: the folders of the file's records are listed once.
    ):
        """
            For the write of ONE record (`add_to_index`, `add_records_to_index`): the UID that the index holds the
            folder `path` under, where that record STANDS for the current call - the folder lies in a protected
            repository that this machine remembers and that the call cannot open (cmeta/protected.py,
            cannot_open_at) - and is another UID than `uid`; None in every other case. Such a folder is indexed
            under no other UID, as in a run of the index (`_index`): its clear files are the word of whoever
            wrote them. A home without a protected repository asks nothing here.
        """
        from . import protected as _pr

        if not path or not _pr.rows() or not _pr.cannot_open_at(path):
            return None

        if at is None:
            at = {}

        if 'folders' not in at:
            at['folders'] = {os.path.normcase(os.path.normpath(record.get('path', ''))): xuid
                             for xuid, record in (index_data.get(self.KEY_INDEX_UIDS) or {}).items()
                             if isinstance(record, dict) and record.get('path')}

        held = at['folders'].get(os.path.normcase(os.path.normpath(path)))

        return held if held is not None and held != uid else None

    def _held_where_it_stands(
        self,
        index_data,  # The data of the category index file.
        path,  # The folder of the record that is about to be written.
        uid,  # The UID that it is about to be written under.
    ):
        """
            For the write of ONE record (`add_to_index`, `add_records_to_index`): whether the index keeps `uid` for
            ANOTHER folder than `path` whose record STANDS for the current call - a folder is there, in a protected
            repository that this machine remembers and that the call cannot open (cmeta/protected.py,
            cannot_open_at). The UID of such a record is given to no other folder, as in a run of the index
            (`_index`): what the clear files of its folder say by now is the word of whoever wrote them. The
            commands of a category ask before they write (`_carries`); this is what holds below them. A home
            without a protected repository asks nothing here.
        """
        from . import protected as _pr

        if not uid or not _pr.rows():
            return False

        record = (index_data.get(self.KEY_INDEX_UIDS) or {}).get(uid)
        old = record.get('path', '') if isinstance(record, dict) else ''

        if not old or (path and self._same_path(old, path)):
            return False

        return os.path.isdir(old) and _pr.cannot_open_at(old)

    def _held_said(
        self,
        category_alias,  # The category of the record.
        uid,  # The UID that it was about to be written under.
        path,  # Its folder.
    ):
        """The error of the write of ONE record whose UID the index keeps for a record that STANDS elsewhere
        (`_held_where_it_stands`)."""
        return (f'nothing is written into the index for "{path}": the index keeps the UID "{uid}" ({category_alias}) for a '
                f'folder of a protected repository that this machine remembers, and this call does not open that '
                f'repository (it holds no key of it, or the repository stays locked). What the clear files of that '
                f'folder say by now is the word of whoever wrote them, and one UID names one artifact. A call that '
                f'holds the key says what the folder is: "cx repo reindex <repository>" with the key')

    def _two_folders_said(
        self,
        d,  # One of the 'duplicates' of an index run.
    ):
        """What an index run says of ONE folder that it left out because another folder carries its UID."""
        return (f'{d["category"]} artifact {d["uid"]} is in two folders: "{d["kept"]}" is in the index, '
                f'"{d["left_out"]}" is left out of it')

    def _left_out_said(
        self,
        count,  # How many folders of artifacts a run left out.
    ):
        """What an index run says, once, of the folders of artifacts that it left out because another folder carries
        their UID."""
        return (f'{count} folder(s) left out of the index: one UID names one artifact. The copy in the repository '
                f'that comes first in {self.repos_config_path} is indexed (in one repository: the folder whose name sorts first). '
                f'Remove one of the two folders or give one a UID of its own (the "artifact" key of its meta file), '
                f'then run "cx repo reindex <repository>" for the repository of the folder you changed')

    def say_left_out(
        self,
        duplicates,  # The 'duplicates' of the answer of an index run.
        con = True,  # If False, the lines are logged only.
    ):
        """
            The folders of artifacts that an index run left out because another folder carries their UID, said in
            the words of an index run: one line per folder, then what to do about them. For a command that made
            a SECOND run without a word - with the keys of the protected repositories that opened meanwhile
            (cmeta/protected.py, index_with_what_opens_now), or after the engine built its index by itself while
            the keys of the machine were opened (cmeta/core.py) - and says what that run left out. (A registered
            folder and a category that two repositories carry are said by every run in words of their own: not
            here.)

            Returns:
                int: How many folders were said.
        """
        folders = [d for d in duplicates or [] if isinstance(d, dict) and d.get('category') not in ('repo', 'category')]

        for d in folders:
            utils.common.console_line(self._two_folders_said(d), 'warning', logger=self.logger, con=con)

        if folders:
            utils.common.console_line(self._left_out_said(len(folders)), 'warning', logger=self.logger, con=con)

        return len(folders)

    def _stood_said(
        self,
        stood,  # The folders whose record stands (dicts with 'path').
    ):
        """What a command says of the folders whose record STANDS (the 'stood' of a run of the index and of the write
        of single records)."""
        return (f'{len(stood)} folder(s) of a protected repository that this machine remembers stay in the index as they '
                f'were: their clear files name another UID than the index holds them under, and this run does not '
                f'open the repository (it holds no key of it, or the repository stays locked) - the clear files '
                f'of a protected repository are the word of whoever wrote them. A run that holds its key says '
                f'what they are: "cx repo reindex <repository>" with the key ({stood[0]["path"]})')

    def add_to_index(
        self,
        cmeta,  # Artifact metadata dictionary.
        cmeta_ref_parts,  # Parsed cMeta reference components.
        path,  # Filesystem path.
        original_alias = None,  # Previous artifact alias before update.
        original_uid = None,  # Previous artifact UID before update.
        sharding_slices_num = 0, # Number of sharding slices
        clean_aliases = False,  # If True, drop every other alias of this UID from the alias index (a folder renamed by hand), in the same locked write.
        index_lock = None,  # The index lock when the caller holds it already (lock_index): the record is written under it, without taking it again.
    ):
        """
            Insert or update an artifact record in the category index (under the index lock, see `_lock_index`).

            Args:
                cmeta: Artifact metadata dictionary.
                cmeta_ref_parts: Parsed cMeta reference components.
                path: Filesystem path.
                original_alias: Previous artifact alias before update.
                original_uid: Previous artifact UID before update.
                sharding_slices_num (int): Number of UID slices used to shard artifact paths.
                clean_aliases (bool): If True, every alias of the alias index that still lists this UID
                    and is not the alias of the record is dropped (the stale aliases a folder renamed by
                    hand leaves behind), in the same locked write. Aliases of other UIDs are not touched.
                index_lock: The index lock when the caller holds it already (`lock_index`): the record is
                    written under it, without taking it again (the lock is not re-entrant).
            Returns:
                dict: Operation result, with 'dropped_aliases': the (lowercase) aliases dropped by `clean_aliases`;
                      and 'stood' (only then) where nothing was written because the folder's record STANDS under
                      another UID for this call (`_stands_under`): a list of one dict with `category`, `path`,
                      `uid` - the UID that the index holds the folder under.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        # Under the index lock: never into an index that a running full reindex is about to replace
        if index_lock is not None:
            return self._add_to_index(cmeta, cmeta_ref_parts, path, original_alias, original_uid, sharding_slices_num, clean_aliases)

        r = self._lock_index('the write of a record')
        if r['return']>0: return r
        index_lock = r['lock']
        try:
            return self._add_to_index(cmeta, cmeta_ref_parts, path, original_alias, original_uid, sharding_slices_num, clean_aliases)
        finally:
            index_lock.release()

    def _add_to_index(self, cmeta, cmeta_ref_parts, path, original_alias, original_uid, sharding_slices_num, clean_aliases):
        # A protected repository (cmeta/protected.py): the index keeps the clear part of its meta alone
        from . import protected as _pr
        if isinstance(cmeta, dict) and _pr.rows() and _pr.row_of(path) is not None:
            cmeta = _pr.clear_meta(cmeta)
        """`add_to_index` with the index lock held by the caller."""

        category_alias = cmeta_ref_parts['category_alias'].lower()

        # Data is taken directly from cache to be fast - it should not be changed externally
        index_file = os.path.join(self.index_path, category_alias + self.index_extension)

        r = self._read_index_file_locked(index_file)
        if r['return']>0: return r

        index_data = r['data']
        index_file_lock = r['file_lock']

        # (a folder whose record STANDS for this call is indexed under no other UID: nothing is written)
        held = self._stands_under(index_data, path, cmeta_ref_parts.get('artifact_uid'))

        if held is not None:
            if index_file_lock is not None:
                index_file_lock.release()

            return {'return':0, 'dropped_aliases': [], 'stood': [{'category': category_alias, 'path': path, 'uid': held}]}

        # (and the UID of a record that STANDS for this call at another folder is given to no folder: an error,
        # nothing is written)
        if self._held_where_it_stands(index_data, path, cmeta_ref_parts.get('artifact_uid')):
            if index_file_lock is not None:
                index_file_lock.release()

            return {'return':1, 'error': self._held_said(category_alias, cmeta_ref_parts.get('artifact_uid'), path)}

        dropped_aliases = self._put_record(index_data, cmeta, cmeta_ref_parts, path, original_alias, original_uid, sharding_slices_num, clean_aliases)

        # Use atomic write to avoid corrupting large index files
        r = utils.files.safe_write_file(index_file, index_data, file_lock=index_file_lock, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
        if r['return']>0: return r

#        r = utils.files.safe_write_file(os.path.splitext(index_file)[0] + ".json", index_data, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger)
#        if r['return']>0: return r

        return {'return':0, 'dropped_aliases': dropped_aliases}


    def add_records_to_index(
        self,
        records,  # The records: dicts with cmeta, cmeta_ref_parts, path and, as add_to_index takes them, original_alias, original_uid, sharding_slices_num.
        clean_aliases = False,  # As add_to_index: drop every other alias of each record's UID.
    ):
        """
            Insert or update the records of several artifacts: each as `add_to_index` would, in the order given,
            under ONE index lock and with ONE read and ONE write of each category index file they belong to.

            One `add_to_index` per artifact reads and rewrites the whole index file of the category each time:
            the reindex of a whole category of N artifacts (`cx <category> reindex`) took N full writes, a time
            that grows with the square of the category (until 2026-12-14). A file's records are all written or none
            of them. No record is written under a UID that the index keeps for another folder whose record STANDS
            for this call (`_held_where_it_stands`): an error, and nothing of that file is written.

            Returns:
                dict: Operation result, with 'dropped_aliases': per UID, the (lowercase) aliases dropped by
                      `clean_aliases`; and 'stood' (only then): the records that were NOT written because their
                      folder's record STANDS under another UID for this call (`_stands_under`) - dicts with
                      `category`, `path`, `uid` (the UID that the index holds the folder under).
        """

        # The records of each index file, in the order given
        by_file = {}

        for record in records:
            category_alias = record['cmeta_ref_parts']['category_alias'].lower()
            index_file = os.path.join(self.index_path, category_alias + self.index_extension)
            by_file.setdefault(index_file, []).append(record)

        dropped = {}
        stood = []

        r = self._lock_index('the write of records')
        if r['return']>0: return r
        index_lock = r['lock']
        try:
            for index_file, file_records in by_file.items():
                r = self._read_index_file_locked(index_file)
                if r['return']>0: return r

                index_data = r['data']
                index_file_lock = r['file_lock']

                # The aliases that list each UID, made once: `clean_aliases` looks at those of the record's UID
                # instead of at every alias of the file for every record
                aliases_of_uid = None

                if clean_aliases:
                    aliases_of_uid = {}
                    for lowercase_alias, alias_uids in index_data.get(self.KEY_INDEX_LOWERCASE_ALIASES, {}).items():
                        for uid in alias_uids:
                            aliases_of_uid.setdefault(uid, []).append(lowercase_alias)

                # (the UID of a record that STANDS for this call at another folder is given to no folder: an error,
                # nothing of this file is written)
                for record in file_records:
                    if self._held_where_it_stands(index_data, record['path'], record['cmeta_ref_parts'].get('artifact_uid')):
                        if index_file_lock is not None:
                            index_file_lock.release()

                        return {'return':1, 'error': self._held_said(record['cmeta_ref_parts']['category_alias'].lower(),
                                                                     record['cmeta_ref_parts'].get('artifact_uid'), record['path'])}

                folders_of_file = {}
                written = 0

                for record in file_records:
                    # (a folder whose record STANDS for this call is indexed under no other UID)
                    held = self._stands_under(index_data, record['path'], record['cmeta_ref_parts'].get('artifact_uid'), folders_of_file)

                    if held is not None:
                        stood.append({'category': record['cmeta_ref_parts']['category_alias'].lower(), 'path': record['path'], 'uid': held})
                        continue

                    written += 1

                    dropped_aliases = self._put_record(index_data, record['cmeta'], record['cmeta_ref_parts'], record['path'],
                                                       record.get('original_alias'), record.get('original_uid'),
                                                       record.get('sharding_slices_num', 0), clean_aliases, aliases_of_uid)

                    if len(dropped_aliases) > 0:
                        dropped.setdefault(record['cmeta_ref_parts']['artifact_uid'], []).extend(dropped_aliases)

                if written == 0:
                    # (every record of this file stands: the file is as it was)
                    if index_file_lock is not None:
                        index_file_lock.release()

                    continue

                r = utils.files.safe_write_file(index_file, index_data, file_lock=index_file_lock, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
                if r['return']>0: return r
        finally:
            index_lock.release()

        out = {'return':0, 'dropped_aliases': dropped}

        if len(stood) > 0:
            out['stood'] = stood

        return out


    def _read_index_file_locked(
        self,
        index_file,  # The index file of a category.
    ):
        """The data of an index file read under its file lock, kept for its write: {'return': 0, 'data', 'file_lock'};
        a file that is not there gives empty data and no lock."""

        r = utils.files.safe_read_file(index_file, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0:
            if r['return']!=16: return r

            return {'return':0, 'data': {}, 'file_lock': None}

        return {'return':0, 'data': r['data'], 'file_lock': r['file_lock']}


    def _put_record(
        self,
        index_data,  # The data of the category index file, changed in place.
        cmeta,  # Artifact metadata dictionary.
        cmeta_ref_parts,  # Parsed cMeta reference components.
        path,  # Filesystem path.
        original_alias,  # Previous artifact alias before update.
        original_uid,  # Previous artifact UID before update.
        sharding_slices_num,  # Number of sharding slices.
        clean_aliases,  # Drop every other alias of this UID.
        aliases_of_uid = None,  # The aliases that list each UID (made once by add_records_to_index, kept up to date here); None: every alias is looked at.
    ):
        """
            The record of one artifact put into the data of its category index (see `add_to_index`).

            Returns:
                list: The (lowercase) aliases dropped by `clean_aliases`.
        """

        artifact_uid = cmeta_ref_parts['artifact_uid']
        artifact_alias = cmeta_ref_parts.get('artifact_alias')

        uids = index_data.setdefault(self.KEY_INDEX_UIDS, {})
        lowercase_aliases = index_data.setdefault(self.KEY_INDEX_LOWERCASE_ALIASES, {})

        # If needed, delete the original one before adding the new/updated one
        if original_alias is not None:
            artifact_alias_lowercase = original_alias.lower()
            lowercase_alias_uids = lowercase_aliases.get(artifact_alias_lowercase, [])
            if original_uid in lowercase_alias_uids:
                lowercase_alias_uids.remove(original_uid)
                if len(lowercase_alias_uids) == 0:
                    del(lowercase_aliases[artifact_alias_lowercase])

        if original_uid is not None and original_uid in uids:
            del(uids[original_uid])

            # The artifact was given ANOTHER UID (a move that names its target with one) while a folder left out of
            # the index carries the old one and lies in a PROTECTED repository (one UID in two folders, see `index`):
            # the first folder left out that still carries the UID takes the record, as where a record leaves the
            # index by a delete (_remove_from_index). The protected repository's own artifact would answer to no
            # lookup otherwise, with no word of it, until an index run. (Two plain folders are as they always were:
            # the folder left out comes in at the next index run of its repository.)
            left_out = index_data.get(self.KEY_INDEX_LEFT_OUT) or {}

            if original_uid != artifact_uid and original_uid in left_out:
                from . import protected as _pr

                if _pr.rows() and [x for x in left_out[original_uid] if _pr.row_of(x.get('path') or '') is not None]:
                    promoted = self._promote_left_out(index_data, original_uid)

                    if len(left_out) == 0:
                        del(index_data[self.KEY_INDEX_LEFT_OUT])

                    if promoted is not None and aliases_of_uid is not None:
                        promoted_alias = str((promoted.get('cmeta_ref_parts') or {}).get('artifact_alias') or '').lower()

                        if promoted_alias != '':
                            aliases_of_uid.setdefault(original_uid, []).append(promoted_alias)

        # Prepare new record
        record = {'cmeta': cmeta, 'cmeta_ref_parts': cmeta_ref_parts, 'path': path}

        if sharding_slices_num is not None and sharding_slices_num != 0:
            record['sharding_slices_num'] = sharding_slices_num

        uids[artifact_uid] = record

        artifact_alias_lowercase = None

        if artifact_alias is not None:
            artifact_alias_lowercase = artifact_alias.lower()

            lowercase_alias_uids = lowercase_aliases.get(artifact_alias_lowercase, [])

            if artifact_uid not in lowercase_alias_uids:
                lowercase_alias_uids.append(artifact_uid)
                lowercase_aliases[artifact_alias_lowercase] = lowercase_alias_uids

                if aliases_of_uid is not None:
                    aliases_of_uid.setdefault(artifact_uid, []).append(artifact_alias_lowercase)

        # The other aliases that still point at this UID (a folder renamed by hand keeps its old
        # alias in the index): only this UID is removed from them, other UIDs under the same alias stay
        dropped_aliases = []

        if clean_aliases:
            # (each alias once, as when every alias is looked at: a damaged list that names the UID twice loses one)
            candidates = list(lowercase_aliases.keys()) if aliases_of_uid is None else list(dict.fromkeys(aliases_of_uid.get(artifact_uid, [])))

            for lowercase_alias in candidates:
                if lowercase_alias == artifact_alias_lowercase or lowercase_alias not in lowercase_aliases:
                    continue

                lowercase_alias_uids = lowercase_aliases[lowercase_alias]

                if artifact_uid in lowercase_alias_uids:
                    lowercase_alias_uids.remove(artifact_uid)
                    dropped_aliases.append(lowercase_alias)

                    if len(lowercase_alias_uids) == 0:
                        del(lowercase_aliases[lowercase_alias])

        return dropped_aliases



    ###################################################################################################
    def remove_from_index(
        self,
        index_file,  # Path to index file.
        artifact_uid,  # UID of artifact to remove.
        artifact_alias_lowercase,  # Lowercase alias of artifact to remove from alias index.
    ):
        """
            Remove an artifact from the repository index.

            Args:
                index_file: Path to index file.
                artifact_uid: UID of artifact to remove.
                artifact_alias_lowercase: Lowercase alias of artifact to remove from alias index.
            Returns:
                dict: Dictionary with 'return': 0 on success, or 'return' > 0 and 'error' on failure; with 'stood'
                      (only then) where the record was NOT removed because it STANDS for this call - its folder
                      lies in a protected repository that this machine remembers and that the call cannot open
                      (cmeta/protected.py, cannot_open_at): a list of one dict with `path` and `uid`.

            Raises:
                Exception: Propagated runtime errors, if any.
        """
        r = self._lock_index('the removal of a record')
        if r['return']>0: return r
        index_lock = r['lock']
        try:
            return self._remove_from_index(index_file, artifact_uid, artifact_alias_lowercase)
        finally:
            index_lock.release()

    def _remove_from_index(self, index_file, artifact_uid, artifact_alias_lowercase):
        """`remove_from_index` with the index lock held by the caller."""
        r = utils.files.safe_read_file(index_file, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0:
            if r['return']!=16: return r

            index_data = {}
            index_file_lock = None
        else:
            index_data = r['data']
            index_file_lock = r['file_lock']

        # A record that STANDS for this call - a folder lies at its path - is not taken out of the index, whatever
        # the clear files of its folder say by now (as in a run of the index); a home without a protected
        # repository asks nothing here
        from . import protected as _pr_stands

        standing = (index_data.get(self.KEY_INDEX_UIDS) or {}).get(artifact_uid)

        if isinstance(standing, dict) and standing.get('path') and _pr_stands.rows() and os.path.isdir(standing['path']) and \
           _pr_stands.cannot_open_at(standing['path']):
            if index_file_lock is not None:
                index_file_lock.release()

            return {'return':0, 'stood': [{'path': standing['path'], 'uid': artifact_uid}]}

        if artifact_alias_lowercase is not None:
            lowercase_aliases = index_data.setdefault(self.KEY_INDEX_LOWERCASE_ALIASES, {})
            lowercase_alias_uids = lowercase_aliases.get(artifact_alias_lowercase, [])
            if artifact_uid in lowercase_alias_uids:
                lowercase_alias_uids.remove(artifact_uid)
                if len(lowercase_alias_uids) == 0:
                    del(lowercase_aliases[artifact_alias_lowercase])

        uids = index_data.setdefault(self.KEY_INDEX_UIDS, {})

        if artifact_uid in uids:
            del(uids[artifact_uid])

        # A folder left out of the index because it carries this UID too (see `index`) takes the place
        left_out = index_data.get(self.KEY_INDEX_LEFT_OUT) or {}

        if artifact_uid in left_out:
            self._promote_left_out(index_data, artifact_uid)

            if len(left_out) == 0:
                del(index_data[self.KEY_INDEX_LEFT_OUT])

        r = utils.files.safe_write_file(index_file, index_data, file_lock=index_file_lock, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: return r

#        r = utils.files.safe_write_file(os.path.splitext(index_file)[0] + ".json", index_data, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger)
#        if r['return']>0: return r

        return {'return':0}

    ###################################################################################################
    def find_in_index(
        self,
        category_alias,  # Lowercase category alias.
        category_uid,  # Category UID.
        artifact_alias = None,  # Artifact alias to search for.
        artifact_uid = None,  # Artifact UID to search for.
        repos = [],  # List of repository names to search in.
        only_uids = False,  # If True, return only UIDs without full metadata.
        add_index_file = False,  # If True, include index_file path in result.
        skip_uids = False,  # If True, skip UID validation.
        scope = True,  # If True, the hidden repositories of the current call (hide_repos) are left out.
    ):
        """
            Find artifacts in the repository index.

            Args:
                category_alias: Lowercase category alias.
                category_uid: Category UID.
                artifact_alias: Artifact alias to search for.
                artifact_uid: Artifact UID to search for.
                repos: List of repository names to search in.
                only_uids: If True, return only UIDs without full metadata.
                add_index_file: If True, include index_file path in result.
                skip_uids: If True, skip UID validation.
                scope: If True (the default), the artifacts of the repositories hidden for the current call
                    (CMeta.access with hide_repos) are left out; a catalogue that filters per viewer itself
                    passes False.
            Returns:
                dict: Dictionary with 'return': 0 and 'lst' containing found artifacts,
                      or 'return' > 0 and 'error' on failure. KEY_PAIRS_NOT_ANSWERED: the pairs that a
                      lookup of many leaves out (see pair_counts), [{'uid', 'alias', 'kept', 'left_out'}] -
                      a folder that the scope of the call hides is '', and the alias is never such a folder's.

            Raises:
                Exception: Propagated runtime errors, if any.
        """
        category_alias = category_alias.lower()

        # (what the caller asked for: the names of the two arguments are used again below, for each record)
        asked_uid = artifact_uid if artifact_uid is not None and artifact_uid != '' else None
        asked_alias = artifact_alias.lower() if asked_uid is None and artifact_alias is not None and artifact_alias != '' else None

        # Data is taken directly from cache to be fast - it should not be changed externally
        index_file = os.path.join(self.index_path, category_alias + self.index_extension)

        r = utils.files.safe_read_file_via_cache(index_file, cache=self.file_cache, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: 
            if r['return']!=16: return r
            index = {}
        else:
            # Data from cache - do not change!
            index = r['data']

        # One UID in two folders where a protected repository is concerned (pair_counts): the pair answers to no
        # lookup by its name alone until the two are settled. A lookup that NAMES it - the UID, the alias of a
        # folder that the call may see - is refused and says the folders that the call may see; a lookup of many
        # (a pattern, everything) goes on without the pair, below
        pairs = {}

        if not only_uids and index.get(self.KEY_INDEX_LEFT_OUT):
            pairs = self._pairs_concerned(index, repos, bool(scope and self.scoped))

            named = self._pair_named(index, pairs, repos, asked_uid, asked_alias, bool(scope and self.scoped)) if pairs else None

            if named is not None:
                return _error(self._pair_said(category_alias, named, index[self.KEY_INDEX_UIDS][named], pairs[named], bool(scope and self.scoped)) +
                              '. One UID names one artifact, and the folder that the index keeps is not answered in the place of '
                              'an artifact of a protected repository: this lookup is refused, and nothing is read or written, '
                              'until the two are settled. "cx repo duplicates" lists both folders and says what is known of each',
                              1, None, self.fail_on_error)

        artifact_uids = []

        if artifact_uid is not None and artifact_uid != "":
            if artifact_uid not in index.get(self.KEY_INDEX_UIDS, {}):
                x = f'"{artifact_alias}" ({artifact_uid})' if artifact_alias is not None and artifact_alias != '' else f'{artifact_uid}'
                err = f'{category_alias} artifact {x} not found'
                return _error(err, 16, None, self.fail_on_error)

            artifact_uids.append(artifact_uid)

        elif artifact_alias is not None and artifact_alias != "":
            artifact_alias_lowercase = artifact_alias.lower()
            if '*' in artifact_alias or '?' in artifact_alias:
                check_artifact_uids = list(index.get(self.KEY_INDEX_UIDS, {}).keys())

                for artifact_uid in check_artifact_uids:
                    if artifact_uid not in index[self.KEY_INDEX_UIDS]:
                        return _error(f'corrupted {category_alias} UID "{artifact_uid}" not found in the index"', 1, None, self.fail_on_error)

                    record = index[self.KEY_INDEX_UIDS][artifact_uid]

                    lowercase_alias = record['cmeta_ref_parts'].get('artifact_alias_lowercase', None)
                    if lowercase_alias is None:
                        lowercase_alias = record['cmeta_ref_parts'].get('artifact_alias', '') 
                        if not skip_uids and lowercase_alias == '':
                            lowercase_alias = artifact_uid

                    if fnmatch.fnmatch(lowercase_alias, artifact_alias_lowercase):
                        artifact_uids.append(artifact_uid)
            else:
                if artifact_alias_lowercase not in index.get(self.KEY_INDEX_LOWERCASE_ALIASES, {}):
                    # We should not be failing below even on debug to handle multiple-search - we need to handle aggregated search results
                    x_artifact_alias = "artifacts" if artifact_alias == '' or artifact_alias == None or artifact_alias == '*' else f'"{artifact_alias}"'
                    return _error(f'{category_alias} {x_artifact_alias} not found', 16, None, False) #self.fail_on_error)

                artifact_uids.extend(index[self.KEY_INDEX_LOWERCASE_ALIASES][artifact_alias_lowercase])

        else:
            artifact_uids = list(index.get(self.KEY_INDEX_UIDS, {}).keys())

        result = {'return':0, 'index_file': index_file, 'index': index}

        # A lookup of many (a pattern, everything): the pairs that count are left out of it - the copy in the index
        # too - and it says so. (A lookup that names ONE artifact and no pair has nothing of a pair in it.)
        if pairs and asked_uid is None and (asked_alias is None or '*' in asked_alias or '?' in asked_alias):
            hidden_now = bool(scope and self.scoped)
            there = lambda x: not repos or (x.get('cmeta_ref_parts') or {}).get('repo_uid') in repos
            # (a pair that this lookup would have met: the copy in the index is among what it found - in a
            # repository that the caller named, if it named any -, or a copy that counts would have been. A copy
            # that the scope of the call hides meets nothing: a pattern would spell the name of its folder)
            shown = lambda x: there(x) and not self._record_hidden(x, hidden_now)
            met = [uid for uid in sorted(pairs)
                   if (uid in artifact_uids and shown(index[self.KEY_INDEX_UIDS][uid])) or
                   [x for x in pairs[uid] if shown(x) and (asked_alias is None or
                                                           fnmatch.fnmatch(self._alias_of(x) or ('' if skip_uids else uid), asked_alias))]]
            artifact_uids = [uid for uid in artifact_uids if uid not in pairs]

            if met:
                result[KEY_PAIRS_NOT_ANSWERED] = []

                for uid in met:
                    kept, counted = index[self.KEY_INDEX_UIDS][uid], pairs[uid]
                    seen = [not self._record_hidden(x, hidden_now) for x in (kept, counted[0])]

                    result[KEY_PAIRS_NOT_ANSWERED].append({'uid': uid, 'alias': self._alias_said(kept, counted[0], hidden_now, lower = True),
                                                           'kept': kept.get('path', '') if seen[0] else '',
                                                           'left_out': counted[0].get('path', '') if seen[1] else ''})

                    if (category_alias, uid) not in _pairs_said:
                        _pairs_said.add((category_alias, uid))
                        utils.common.console_line(self._pair_said(category_alias, uid, kept, counted, hidden_now) +
                                                  ': neither is in the answer of a lookup until the two are settled ("cx repo duplicates" '
                                                  'lists them)', 'warning', logger=self.logger)

        # The scope of the current call: the artifacts of the hidden repositories are left out (the repositories
        # themselves - the records of the repo category, which are inside no repository - stay listed)
        hidden = bool(scope and self.scoped)

        # Check if prune by repos
        if repos or category_uid is not None or hidden:
            pruned_artifact_uids = []
            from .protected import unlisted as _pr_unlisted

            for artifact_uid in artifact_uids:
                if artifact_uid not in index[self.KEY_INDEX_UIDS]:
                    return _error(f'corrupted index for {category_alias} UID "{artifact_uid}"', 1, None, self.fail_on_error)

                artifact_cmeta_ref_parts = index[self.KEY_INDEX_UIDS][artifact_uid]['cmeta_ref_parts']

                # Note that "repo" artifacts are not inside any repo, i.e. their index entries
                # have no "repo_uid" - they can never match a repo filter
                if repos and artifact_cmeta_ref_parts.get('repo_uid') not in repos:
                    continue

                if category_uid is not None and artifact_cmeta_ref_parts['category_uid'] != category_uid:
                    continue

                if hidden and artifact_cmeta_ref_parts.get('repo_uid') and self.repo_hidden(artifact_cmeta_ref_parts):
                    continue

                # an artifact of a sealed-only protected repository whose sealed list does not vouch for it (its UID not
                # named, its _cmeta changed or moved since): left out (cmeta/protected.py)
                if hidden and artifact_cmeta_ref_parts.get('repo_uid') and \
                        _pr_unlisted(artifact_cmeta_ref_parts, index[self.KEY_INDEX_UIDS][artifact_uid].get('path')):
                    continue

                # an artifact's own label above the clearance of the call (a repository's record - its _cmr.yaml -
                # is not an artifact's: the repositories stay listed, their label hides their contents above)
                if hidden and self.clearance is not None and artifact_cmeta_ref_parts.get('repo_uid') and \
                        self.artifact_hidden(index[self.KEY_INDEX_UIDS][artifact_uid].get('cmeta'),
                                             artifact_cmeta_ref_parts.get('repo_alias'), artifact_cmeta_ref_parts.get('repo_uid')):
                    continue

                pruned_artifact_uids.append(artifact_uid)

            artifact_uids = pruned_artifact_uids

        if only_uids:
            result['artifact_uids'] = artifact_uids
        else:
            artifacts = []

            for artifact_uid in artifact_uids:
                if artifact_uid not in index[self.KEY_INDEX_UIDS]:
                    return _error(f'corrupted index for {category_alias} UID "{artifact_uid}"', 1, None, self.fail_on_error)

                # One UID in two folders (see `index`): with the setting duplicate_uids "error" the artifact is not
                # used until one of them is settled; "warn" answers the record that is in the index (the setting
                # is read only here, when such a UID is met; a left-out folder that no longer carries it is no case)
                left_out = (index.get(self.KEY_INDEX_LEFT_OUT) or {}).get(artifact_uid)

                if left_out:
                    others = [x.get('path', '') for x in left_out if self._carries(x, artifact_uid)]

                    if others and self.duplicate_uids_mode() == 'error':
                        record = index[self.KEY_INDEX_UIDS][artifact_uid]
                        alias = record.get('cmeta_ref_parts', {}).get('artifact_alias', '')
                        name = f'{alias},{artifact_uid}' if alias else artifact_uid
                        return _error(f'{category_alias} artifact "{name}" is in two folders, "{record.get("path", "")}" and '
                                      f'"{others[0]}": one UID names one artifact and the setting duplicate_uids is "error" - '
                                      f'settle it with "cx repo duplicates --fix" (or give the config default duplicate_uids: warn)',
                                      1, None, self.fail_on_error)

                # A shallow copy of the record: its 'cmeta' is the cached object itself - do not change
                # it (`find` copies it for the records it returns)
                artifact = index[self.KEY_INDEX_UIDS][artifact_uid].copy()

                if add_index_file:
                    artifact['index_file'] = index_file

                artifacts.append(artifact)

            result['artifacts'] = artifacts

        return result

    ###################################################################################################
    def find_in_file_system(
        self,
        category_meta,  # Category metadata dictionary used for file-system search.
        category_alias,  # Category alias (lowercase)
        category_uid,  # Category UID
        artifact_alias = None,  # Optional artifact alias (supports wildcards)
        artifact_uid = None,  # Optional artifact UID
        repo_uids = [],  # List of repository UIDs to limit file-system search.
        con = False,  # A console: the progress of the scan is shown as the index shows it (see _IndexProgress).
        verbose = False,  # With con: show the progress at once (else after INDEX_PROGRESS_AFTER_SECONDS).
    ):
        """
            Find artifacts by scanning directories instead of using index.
            Used for categories with no_index flag.

            Args:
                category_meta: Category metadata dictionary used for file-system search.
                category_alias: Category alias (lowercase)
                category_uid: Category UID
                artifact_alias: Optional artifact alias (supports wildcards)
                artifact_uid: Optional artifact UID
                repo_uids: List of repository UIDs to limit file-system search.
                con: A console: the progress of the scan is shown as the index shows it - a long scan
                    (`cx <category> reindex` of a whole category) after INDEX_PROGRESS_AFTER_SECONDS.
                verbose: With con, the progress at once.
            Returns:
                dict: {'return': 0, 'artifacts': [...], 'not_indexed': [the folders left out because a name
                      in their meta file is not text: {'category', 'path', 'file', 'why'}], 'links_left_out':
                      [the entries left out because they are links that leave their repository: {'path',
                      'what', 'to', 'category'}]} or error

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        # (the lines and the bars of the scan: see _IndexProgress; nothing without a console)
        progress = _IndexProgress(con=con, verbose=verbose and con)

        # Get repo artifacts
        repo_artifacts = []

        if repo_uids == None:
            repo_uids = ['*']

        for repo_uid in repo_uids:
            repo_alias = None
            if repo_uid == '*':
                repo_alias = '*'
                repo_uid = None

            r = self.find_in_index('repo', self.cfg['category_repo_uid'], repo_alias, repo_uid)
            if r['return'] >0: return r
            repo_artifacts += r['artifacts']

        # Iterate over repos:
        artifacts = []

        # (the folders left out because a name in their meta file is not text: see _find_artifacts)
        not_indexed = []

        # (the entries left out because they are links that leave their repository: see _find_artifacts)
        links_left_out = []

        for repo_artifact in repo_artifacts:
            repo_meta = repo_artifact['cmeta']
            repo_path = repo_artifact['path']

            # Take into account subdir if exists
            full_repo_path = _get_full_path(repo_path, repo_meta)

            # A link is not followed out of the repository it is in (utils.files.stays_in_repo): the folder of its
            # content first, then what _find_artifacts meets
            wall = self.wall(repo_path)

            if full_repo_path != repo_path and not utils.files.stays_in_repo(wall, full_repo_path):
                links_left_out.append(self._link_left_out(full_repo_path, LINK_SUBDIR))
                continue

            repo_cmeta_ref_parts = repo_artifact['cmeta_ref_parts']

            repo_alias = repo_cmeta_ref_parts.get('artifact_alias')
            repo_uid = repo_cmeta_ref_parts['artifact_uid']

            # The scope of the current call (hide_repos): a hidden repository is not scanned
            if self.scoped and self.repo_hidden(None, alias = repo_alias, uid = repo_uid):
                continue

            if category_uid in repo_meta.get('sharding_slices', {}):
                sharding_slices = repo_meta['sharding_slices'][category_uid]
            else:
                sharding_slices = category_meta.get('sharding_slices')

            # Get category path
            path_to_category = os.path.join(full_repo_path, category_alias)
            if os.path.isdir(path_to_category):
                progress.say(f'  Processing repo in {full_repo_path} ...')

                # Look for artifacts
                r = self._find_artifacts(repo_meta, repo_alias, repo_uid, category_meta, category_alias, category_uid, path_to_category, 
                                         False, False, None, 0, 
                                         artifact_alias = artifact_alias, artifact_uid = artifact_uid, progress = progress,
                                         wall = wall)
                if r['return'] >0: return r

                not_indexed.extend(r.get('not_indexed', []))
                links_left_out.extend(r.get('links_left_out', []))

                for a in r['artifacts']:
                    # an artifact's own label above the clearance of the call
                    if self.clearance is not None and self.artifact_hidden(a.get('cmeta'), repo_alias, repo_uid):
                        continue

                    if sharding_slices:
                        a['sharding_slices_num'] = len(sharding_slices)

                    artifacts.append(a)

        return {'return': 0, 'artifacts': artifacts, 'not_indexed': not_indexed, 'links_left_out': links_left_out}

    ###################################################################################################
    def find(
        self,
        cmeta_ref: str,  # cMeta reference string or parsed dictionary.
        add_index_file: bool = False,  # If True, include index_file path in result.
        tags: str = None,  # Optional tags to filter results.
        skip_uids: bool = False,  # If True, skip UID validation.
        skip_non_indexed: bool = False,  # Value for skip non indexed.
        match: bool = None,  # Optional match dictionary to filter results (key that ends with - is supported)
        match_empty_version: bool = False,  # Value for match empty version.
        match_empty_values: bool = False,
        all_tags: str = None,  # match all tags in cmeta
        follow_migrated: bool = True,  # Follow a migration stub found by its alias alone to its artifact.
    ):
        """
            Find artifacts by cMeta reference.

            Args:
                cmeta_ref (str): cMeta reference string or parsed dictionary.
                add_index_file (bool): If True, include index_file path in result.
                tags (str): Optional tags to filter results.
                skip_uids (bool): If True, skip UID validation.
                skip_non_indexed (bool): Value for skip non indexed.
                match (bool): Optional match dictionary to filter results (key that ends with - is supported)
                match_empty_version (bool): Value for match empty version.
                match_empty_values (bool): Match when queried values or key components are empty.
                all_tags (str): match all tags in cmeta
                follow_migrated (bool): When an artifact is looked up by its alias alone (no UID, no
                    wildcards) and the alias is a migration stub (meta key `migrated_to`, see the
                    `migrate` command), return the artifact the stub points to instead, with a notice
                    on stdout. A lookup with a UID always returns exactly what it names.
            Returns:
                dict: Dictionary with 'return': 0 and 'artifacts' list on success,
                      or 'return' > 0 and 'error' on failure.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        # Parse cMeta ref
        if isinstance(cmeta_ref, str):
            r = utils.names.parse_cmeta_ref(cmeta_ref, fail_on_error = self.fail_on_error)
            if r['return'] >0: return r
            cmeta_ref_parts = r['ref_parts']
        else:
            cmeta_ref_parts = cmeta_ref

        # Check tags
        if tags != None:
            r = utils.common.normalize_tags(tags, fail_on_error = self.fail_on_error)
            if r['return'] >0: return r

            tags = r['tags']

        # Check all tags
        if all_tags != None:
            r = utils.common.normalize_tags(all_tags, fail_on_error = self.fail_on_error)
            if r['return'] >0: return r

            all_tags = r['tags']

        # Unpack to search
        category_alias = cmeta_ref_parts.get('category_alias')
        category_uid = cmeta_ref_parts.get('category_uid')

        category_repo_alias = cmeta_ref_parts.get('category_repo_alias')
        category_repo_uid = cmeta_ref_parts.get('category_repo_uid')

        artifact_alias = cmeta_ref_parts.get('artifact_alias')
        artifact_uid = cmeta_ref_parts.get('artifact_uid')

        artifact_repo_alias = cmeta_ref_parts.get('artifact_repo_alias')
        artifact_repo_uid = cmeta_ref_parts.get('artifact_repo_uid')

        # Disambiguate repos
        category_repo_artifacts = None
        if (category_repo_uid is not None and category_repo_uid != '') or (category_repo_alias is not None and category_repo_alias != ''):
            r = self.find_in_index('repo', self.cfg['category_repo_uid'], category_repo_alias, category_repo_uid, only_uids=True, skip_uids=skip_uids)
            if r['return'] >0: return r
            category_repo_artifacts = r['artifact_uids']

        # Disambiguate categories (need UID and alias)
        r = self.find_in_index('category', 'dd9ea50e7f76467f', category_alias, category_uid, repos = category_repo_artifacts, skip_uids=skip_uids)
        if r['return'] >0: return r

        category_artifacts = r['artifacts']

        artifacts = []
        pairs_not_answered = []

        if category_artifacts:

            artifact_repo_artifacts = None
            if (artifact_repo_uid is not None and artifact_repo_uid != '') or (artifact_repo_alias is not None and artifact_repo_alias != ''):
                r = self.find_in_index('repo', self.cfg['category_repo_uid'], artifact_repo_alias, artifact_repo_uid, only_uids=True, skip_uids=skip_uids)
                if r['return'] >0: return r
                artifact_repo_artifacts = r['artifact_uids']

            # Find artifacts
            for category in category_artifacts:
                # category_alias should always exist until we, by accident, add non-aliased category (UID)
                category_alias = category['cmeta_ref_parts'].get('artifact_alias')

                if category_alias is None or category_alias=="": # or category_alias=='repo':
                    continue

                category_uid = category['cmeta_ref_parts']['artifact_uid']

                category_cmeta = category['cmeta']

                from_index = False

                if category_cmeta.get('no_index', False) and not skip_non_indexed:
                    r = self.find_in_file_system(category_cmeta, category_alias, category_uid, artifact_alias, artifact_uid, repo_uids = artifact_repo_artifacts)
                    if r['return'] >0:
                        if r['return'] == 16:
                            # If index not found
                            continue
                        return r

                    # A protected repository (cmeta/protected.py): what the scan of a category without an index
                    # found there is answered as a record of an index is - an artifact of a sealed-only repository
                    # whose sealed list does not vouch for it is left out (all of them for a call for which the
                    # list does not open), as find_in_index leaves it out
                    from .protected import unlisted as _pr_unlisted
                    r['artifacts'] = [a for a in r['artifacts'] if not (a['cmeta_ref_parts'].get('repo_uid') and
                                                                          _pr_unlisted(a['cmeta_ref_parts'], a.get('path')))]

                else:
                    from_index = True

                    r = self.find_in_index(category_alias, category_uid, artifact_alias, artifact_uid, repos = artifact_repo_artifacts, add_index_file = add_index_file, skip_uids=skip_uids)
                    if r['return'] >0:
                        if r['return'] == 16:
                            # If index not found
                            continue

                        return r

                    pairs_not_answered.extend(r.get(KEY_PAIRS_NOT_ANSWERED) or [])

                # An old alias left behind by "migrate" stands for the artifact it points to
                if follow_migrated and (artifact_uid is None or artifact_uid == '') and \
                   artifact_alias and '*' not in artifact_alias and '?' not in artifact_alias:
                    rr = self._follow_migrated(r['artifacts'], category_cmeta, category_alias, category_uid,
                                               add_index_file = add_index_file)
                    if rr['return'] > 0: return rr

                    r['artifacts'] = rr['artifacts']

                # Check conditions
                add_artifacts = []

                if all_tags is not None and len(all_tags)>0:
                    tmp_artifacts = []
                    for a in r['artifacts']:
                        if set(a['cmeta'].get('tags',[])) == set(all_tags):
                            tmp_artifacts.append(a)
                else:
                    tmp_artifacts = r['artifacts']

                if tags != None and len(tags)>0:
                    # Split tags into inclusion and exclusion sets
                    inclusion_tags = []
                    exclusion_tags = []
                    
                    for tag in tags:
                        tag_str = str(tag)
                        if tag_str.startswith('-'):
                            # Remove the '-' prefix and add to exclusion list
                            exclusion_tags.append(tag_str[1:].lower())
                        else:
                            inclusion_tags.append(tag_str.lower())
                    
                    for a in tmp_artifacts:
                        cmeta = a['cmeta']
                        ctags = cmeta.get('tags', [])

                        if type(ctags) != list:
                            cmeta_ref_parts = a['cmeta_ref_parts']
                            cmeta_ref_parts_artifact_alias = cmeta_ref_parts['artifact_alias']
                            cmeta_ref_parts_artifact_uid = cmeta_ref_parts['artifact_uid']
                            return {'return':1, 'error':f'tags are corrupted for artifact "{cmeta_ref_parts_artifact_alias},{cmeta_ref_parts_artifact_uid}"'}

                        # Convert artifact tags to lowercase for comparison
                        ctags_lower = [str(ctag).lower() for ctag in ctags]
                        
                        # Check if all inclusion tags are present
                        has_all_inclusion = all(tag in ctags_lower for tag in inclusion_tags)
                        if not has_all_inclusion:
                            continue

                        # Check if none of the exclusion tags are present
                        has_no_exclusion = not any(tag in ctags_lower for tag in exclusion_tags)
                        
                        if has_no_exclusion:
                            add_artifacts.append(a)

                else:
                    add_artifacts = tmp_artifacts

                # A protected repository whose key this call holds (cmeta/protected.py): what passed the tags (in
                # clear in the index, and in what the scan of a category without an index answers) gets its whole
                # meta, opened in memory, before the match on other values
                from . import protected as _pr
                opened = bool(_pr.keys() and _pr.rows())
                if opened:
                    add_artifacts = _pr.with_full_meta(add_artifacts)
                    # an artifact's own label is in its sealed meta: looked at here, as find_in_index does
                    # for the meta of the index
                    if self.scoped and self.clearance is not None:
                        add_artifacts = [a for a in add_artifacts if not (a['cmeta_ref_parts'].get('repo_uid') and
                                         self.artifact_hidden(a.get('cmeta'), a['cmeta_ref_parts'].get('repo_alias'),
                                                              a['cmeta_ref_parts'].get('repo_uid')))]

                if match is not None and len(match)>0:
                    add_artifacts2 = []

                    for a in add_artifacts:
                        if utils.common.matches_query(a['cmeta'], 
                                                      match, 
                                                      match_version_func = self.match_version_func, 
                                                      match_empty_version = match_empty_version,
                                                      match_empty_values = match_empty_values,
                                                     ):
                            add_artifacts2.append(a)

                    add_artifacts = add_artifacts2

                # Adding artifacts: those from the index get their own copy of the meta and of its tags
                # (one level: a caller that edits them - the aops selection adds a tag - edits its copy,
                # not the cached index of this process; deeper values are shared and must be left as
                # they are). Only the records returned pay for it, after the filters above. The same for what a
                # call that holds a key is answered where no index is kept: the whole meta of such an answer is the
                # dictionary that the process keeps for the sealed file (protected.with_full_meta) - the label of
                # the artifact is weighed on it -, and a caller gets a copy of it, never the dictionary itself.
                if from_index or opened:
                    for a in add_artifacts:
                        cmeta = a['cmeta']
                        if type(cmeta) is dict:
                            cmeta = dict(cmeta)
                            ctags = cmeta.get('tags')
                            if type(ctags) is list:
                                cmeta['tags'] = ctags[:]
                            a['cmeta'] = cmeta
                        artifacts.append(a)
                else:
                    artifacts.extend(add_artifacts)

        if len(artifacts) == 0:
            x_artifact_alias = "artifacts" if artifact_alias == '' or artifact_alias == None else f'"{artifact_alias}"'
            r = _error(f'{category_alias} {x_artifact_alias} not found', 16, None, False) #self.fail_on_error)
            if pairs_not_answered:
                r[KEY_PAIRS_NOT_ANSWERED] = pairs_not_answered
            return r

        r = {'return':0, 'artifacts':artifacts}

        # (one UID in two folders where a protected repository is concerned: what a lookup of many left out)
        if pairs_not_answered:
            r[KEY_PAIRS_NOT_ANSWERED] = pairs_not_answered

        return r

    ###################################################################################################
    def _follow_migrated(
        self,
        artifacts,  # Artifacts found by alias in one category.
        category_meta,  # Metadata of that category.
        category_alias,  # Category alias.
        category_uid,  # Category UID.
        add_index_file = False,  # If True, include index_file path in the result.
    ):
        """
            Replace the migration stubs among artifacts by the artifacts they point to.

            A stub is what `migrate` leaves under an old alias: an artifact whose meta has
            `migrated_to` (the new "alias,UID") and `migrated_when`. The target is found by its UID,
            in any repository; a stub pointing to a stub is followed too, up to MAX_MIGRATED_HOPS.
            Each stub followed prints one notice per process on stdout.

            Args:
                artifacts: Artifacts found by alias in one category.
                category_meta: Metadata of that category.
                category_alias: Category alias.
                category_uid: Category UID.
                add_index_file: If True, include index_file path in the result.
            Returns:
                dict: {'return': 0, 'artifacts': [...]} with the stubs replaced (and no artifact
                      twice), or an error if a stub points to an artifact that does not exist.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        result = []
        seen = set()

        for artifact in artifacts:
            current = artifact
            hops = 0

            while (current.get('cmeta') or {}).get('migrated_to'):
                stub_meta = current['cmeta']
                stub_alias = current['cmeta_ref_parts'].get('artifact_alias', current['cmeta_ref_parts'].get('artifact_uid'))
                migrated_to = str(stub_meta['migrated_to'])

                hops += 1
                if hops > MAX_MIGRATED_HOPS:
                    return _error(f'{category_alias} "{stub_alias}": more than {MAX_MIGRATED_HOPS} migration stubs in a row', 1, None, self.fail_on_error)

                r = utils.names.parse_cmeta_name(migrated_to)
                if r['return'] > 0: return r

                target_uid = r['name'].get('uid')
                if not target_uid:
                    return _error(f'{category_alias} "{stub_alias}" was migrated to "{migrated_to}", which has no UID', 1, None, self.fail_on_error)

                if category_meta.get('no_index', False):
                    r = self.find_in_file_system(category_meta, category_alias, category_uid, None, target_uid)
                else:
                    r = self.find_in_index(category_alias, category_uid, None, target_uid, add_index_file = add_index_file)

                if r['return'] > 0 or len(r.get('artifacts', [])) == 0:
                    if r['return'] > 0 and r['return'] != 16: return r
                    return _error(f'{category_alias} "{stub_alias}" was migrated to "{migrated_to}", which is not found', 16, None, False)

                key = (category_alias, stub_alias, migrated_to)
                if key not in _migrated_notices:
                    _migrated_notices.add(key)
                    when = str(stub_meta.get('migrated_when', ''))[:10]
                    x = f' on {when}' if when else ''
                    utils.common.console_line(f'{category_alias} "{stub_alias}" was migrated to "{migrated_to}"{x}; '
                                              f'using it - please update the reference', 'warning', logger=self.logger)

                current = r['artifacts'][0]

            uid = current['cmeta_ref_parts'].get('artifact_uid')
            if uid not in seen:
                seen.add(uid)
                result.append(current)

        return {'return': 0, 'artifacts': result}




    ######################################################################################################################
    def reindex(
        self,
        con = False,  # If True, print console messages during reindexing.
        verbose = False,  # If True, print detailed progress information.
    ):
        """
            Clean index and reindex all repositories.

            Rebuilds the index from scratch by scanning all repositories; the previous index
            is replaced only when the new one is complete (see `index`).

            Args:
                con: If True, print console messages during reindexing.
                verbose: If True, print detailed progress information.
            Returns:
                dict: Dictionary with 'return': 0 on success, or 'return' > 0 and 'error' on failure.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.index(clean=True, con=con, verbose=verbose)
    

    def index(
        self,
        clean = False,  # If True, clear and rebuild index artifacts from scratch.
        con = False,  # If True, print output to console.
        verbose = False,  # If True, enable verbose output.
        add_repo_paths = [],  # Repository paths to add before indexing.
        delete_repo_paths = [],  # Repository paths to remove before indexing.
    ):
        """
            Index repos

            With `clean`, the new index is built completely in a temporary sibling folder of the index
            (`index.tmp-<pid>`) and swapped in place of the old one only when it is complete, so that
            an aborted reindex leaves the previous index intact and usable.

            One UID names one artifact, and every run answers the same for the same files: of two folders
            with one UID, the one in the repository that comes first in `repos.json` is indexed (in one
            repository: the folder whose name sorts first). The other folder is left out of the index,
            said in a `cMeta warning` line and listed in `duplicates` - it is not an error, the index is
            whole. An incremental run takes a UID from a repository it did not scan only when that rule
            says so, or when the folder the index names for it is gone or holds another artifact now. The
            folders left out are kept in the index of their category (the key `left_out`), and when the
            record of their UID leaves - its folder deleted, its repository unplugged or indexed again
            without it - the first of them that still carries the UID takes its place.

            Args:
                clean: If True, clear and rebuild index artifacts from scratch.
                con: If True, print output to console.
                verbose: If True, enable verbose output.
                add_repo_paths: Repository paths to add before indexing.
                delete_repo_paths: Repository paths to remove before indexing.
            Returns:
                dict: Operation result; `duplicates` lists the folders left out of the index because another
                      folder carries their UID (each a dict: `category`, `uid`, `kept`, `kept_repo`,
                      `left_out`, `left_out_repo`) - all of them after a full rebuild, those of the
                      repositories it indexed after an incremental run. `not_indexed` lists the folders it
                      left out because a name in their meta file is not text - a UID written without quotes
                      that YAML or JSON read as a number (each a dict: `category`, `path`, `file`, `why`).
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        what = 'the full reindex' if clean else 'the index of the repositories'
        note = f'{what} by pid {os.getpid()} on {utils.files._lock_host_name()} since {time.strftime("%Y-%m-%d %H:%M:%S")}'

        r = self._lock_index(what, note=note)
        if r['return']>0: return r
        index_lock = r['lock']
        try:
            # Every run of the index LOOKS AGAIN at the protected repositories of the home before it decides
            # anything (protected.refresh): a look is kept for some seconds, and the command that makes this run
            # may have changed the files itself since its last look - a pull brings them and indexes at once. A
            # run that decided by the look of before read a line `subdir:` that had just arrived while the lock
            # still said "opens": every record of a repository that this machine remembers left the index, and a
            # folder elsewhere took their UIDs. (In a home without a protected repository the look asks for the
            # time of each descriptor, as it does every few seconds anyway.)
            # And it looks at the home of THIS object (protected.home_at): a program that starts the run itself -
            # the engine as a library - made no call through access yet, or its process asked another home last,
            # and the lock then looked at no home, or at the other one: nothing of a remembered repository stood.
            from . import protected as _pr

            _pr.home_at(self.repos_config_path)
            _pr.refresh()

            if not clean:
                # A repository that stays locked on this machine - its folder no longer says what the machine
                # remembers of it (protected.stays_locked_at) - is not indexed again by a run that names it: its
                # records stay as they are, and the run says so. (Nothing of such a folder opens for the run, and
                # what its clear files say by now is the word of whoever wrote them.)
                held = [path for path in add_repo_paths if _pr.stays_locked_at(path)]

                for path in held:
                    print (f'cMeta warning: the repository in "{path}" is not indexed again, and its records stay as they are: it stays locked - {_pr.stays_locked_at(path)}', flush=True)

                if held:
                    add_repo_paths = [path for path in add_repo_paths if path not in held]

                    if len(add_repo_paths) == 0 and len(delete_repo_paths) == 0:
                        return {'return':0, 'duplicates':[], 'not_indexed':[], 'stays_locked':held}

                r = self._index(self.index_path, clean, con, verbose, add_repo_paths, delete_repo_paths)

                if held and r.get('return') == 0:
                    r['stays_locked'] = held

                return r
            return self._index_full(con, verbose, add_repo_paths, delete_repo_paths)
        finally:
            index_lock.release()


    def _index_lock_file(self):
        """The lock file of the index: `<home>/index.lock`, the sidecar of the index folder (the swap of a
        full reindex leaves it in place)."""
        return utils.files._get_lockfile_path(os.path.normpath(str(self.index_path)))


    def _lock_index(
        self,
        why,  # What waits, for the notice of a waiter ("the write of a record", "the full reindex" ...).
        note = None,  # A note left in the lock file for the waiters (who holds it and why).
    ):
        """
            Take the index lock (`<home>/index.lock`, see INDEX_LOCK_TIMEOUT): a full reindex holds it for
            its whole rebuild and swap, the index of pulled or plugged repositories for its duration and
            every write of a record for a moment, so that a write never lands in an index that is about
            to be replaced and two rebuilds never race for the swap. Readers do not take it. A waiter
            says so on stdout after INDEX_LOCK_NOTICE_SECONDS, naming the holder when it left a note, and
            gives up after INDEX_LOCK_TIMEOUT seconds (the environment variable INDEX_LOCK_TIMEOUT_ENV
            changes that).

            Returns:
                dict: {'return': 0, 'lock': <PathLock>} - the caller releases the lock in a `finally` -
                      or 'return' > 0 and 'error'.
        """
        lock_file = self._index_lock_file()
        limit = utils.files.lock_timeout(INDEX_LOCK_TIMEOUT, INDEX_LOCK_TIMEOUT_ENV, logger=self.logger)
        lock = utils.files.PathLock(lock_file, logger=self.logger)

        try:
            utils.files._acquire_with_notice(lock, limit, f'the index in {self.index_path}', why, INDEX_LOCK_TIMEOUT_ENV, note=note, logger=self.logger)
        except TimeoutError as e:
            return {'return':1, 'error': str(e)}
        except Exception as e:
            return {'return':1, 'error': f'cannot lock the index in {self.index_path}: {e}'}

        return {'return':0, 'lock':lock}


    def lock_index(
        self,
        why,  # What waits, for the notice of a waiter ("the creation of an artifact" ...).
        note = None,  # A note left in the lock file for the waiters (who holds it and why).
    ):
        """
            Take the index lock for an operation of several steps that must not interleave with a full
            reindex or with the same operation of another process (see `_lock_index`): the folder, the meta
            and the record of a new artifact are made under it. Pass the lock to `add_to_index(index_lock=...)`
            and release it in a `finally`.

            Returns:
                dict: {'return': 0, 'lock': <PathLock>} or 'return' > 0 and 'error'.
        """
        return self._lock_index(why, note)


    def _remove_index_leftovers(
        self,
        index_path,  # The index folder (normalized).
    ):
        """Remove every `index.tmp-*` / `index.old-*` sibling of the index folder: with the index lock held
        no other rebuild is running, so they are the leftovers of killed or crashed rebuilds."""
        import shutil

        folder = os.path.dirname(index_path) or '.'
        base = os.path.basename(index_path)

        try:
            names = os.listdir(folder)
        except OSError:
            return

        for name in names:
            if name.startswith(base + '.tmp-') or name.startswith(base + '.old-'):
                path = os.path.join(folder, name)
                if os.path.isdir(path):
                    self.logger.debug(f'removing the leftover of an earlier rebuild of the index: {path}')
                    shutil.rmtree(path, ignore_errors=True)


    def _index_full(
        self,
        con = False,  # If True, print output to console.
        verbose = False,  # If True, enable verbose output.
        add_repo_paths = [],  # Repository paths to add before indexing.
        delete_repo_paths = [],  # Repository paths to remove before indexing.
    ):
        """
            The full rebuild of `index` with the index lock held by the caller: the new index is built in
            `index.tmp-<pid>` and swapped in place of the old one when it is complete; the leftovers of
            earlier rebuilds are removed first.
        """

        import shutil

        index_path = os.path.normpath(str(self.index_path))
        index_tmp_path = f'{index_path}.tmp-{os.getpid()}'
        index_old_path = f'{index_path}.old-{os.getpid()}'

        self._remove_index_leftovers(index_path)

        os.makedirs(index_tmp_path)

        try:
            r = self._index(index_tmp_path, True, con, verbose, add_repo_paths, delete_repo_paths)
        except BaseException:
            shutil.rmtree(index_tmp_path, ignore_errors=True)
            raise

        if r['return']>0:
            shutil.rmtree(index_tmp_path, ignore_errors=True)
            return r

        # The new index is complete: move the old one away, put the new one in its place, remove the old one
        # (os.replace with the retries that Windows needs when another process still reads a file)
        try:
            if os.path.isdir(index_path):
                try:
                    utils.files._replace_file(index_path, index_old_path, self.logger)
                except OSError as e:
                    if getattr(e, 'errno', None) != errno.EXDEV:
                        raise
                    # overlayfs (a later step of a Containerfile, a container's entrypoint): a folder made in a
                    # lower layer of the image cannot be renamed (EXDEV), its files can - the new index replaces
                    # them one by one (seen 2026-10-16 building an app image on cmeta/ubuntu)
                    self._replace_index_files(index_tmp_path, index_path)
                    shutil.rmtree(index_tmp_path, ignore_errors=True)
                    return r
            utils.files._replace_file(index_tmp_path, index_path, self.logger)
        except Exception as e:
            if not os.path.isdir(index_path) and os.path.isdir(index_old_path):
                os.rename(index_old_path, index_path)
            shutil.rmtree(index_tmp_path, ignore_errors=True)
            return {'return':1, 'error': f'failed to replace the index in {index_path} ({e}) - the previous index is kept'}

        shutil.rmtree(index_old_path, ignore_errors=True)

        return r


    def _replace_index_files(
        self,
        new_path,  # The complete new index (a temporary folder).
        index_path,  # The index folder, which cannot be renamed.
    ):
        """
            The files of the new index replace those of the index one by one (os.replace of each file, each one
            atomic), then the files the new index does not have are removed - for a file system that refuses to
            rename the index folder itself (EXDEV on overlayfs). The index lock is held by the caller.
        """
        import shutil

        new_names = set(os.listdir(new_path))
        for name in sorted(new_names):
            src = os.path.join(new_path, name)
            dst = os.path.join(index_path, name)
            if os.path.isdir(src):
                if os.path.isdir(dst):
                    shutil.rmtree(dst)
                shutil.copytree(src, dst)
            else:
                utils.files._replace_file(src, dst, self.logger)

        for name in os.listdir(index_path):
            if name in new_names:
                continue
            path = os.path.join(index_path, name)
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
            else:
                try:
                    os.remove(path)
                except OSError:
                    pass


    def _stays_as_remembered(
        self,
        path,  # A registered folder that cannot be read as a repository at this moment.
        local_meta,  # Its line of repos.json.
        live_repo_records,  # The records of the index of the repositories as it is now (by UID).
    ):
        """
            The descriptor of the repository in `path` as the index of the repositories holds it - for a folder
            that the home's list keeps as a PROTECTED repository of this machine (cmeta/protected.py: kept_in_line)
            and that is there, while its descriptor cannot be read as one. Such a folder IS that repository here
            whatever its files say by now, and a run of the index carries its record over (`_index`).

            None where the line keeps nothing of one - every folder of a home that has no protected repository:
            nothing more is asked -; where the folder itself is not there (a repository out of reach, as every
            other one); and where the index holds no record of that repository at that folder (nothing to carry:
            an index that is built where none was).
        """
        from . import protected as _pr

        uid = _pr.kept_in_line(local_meta)

        if not uid or not os.path.isdir(path):
            return None

        import copy

        for record in live_repo_records.values():
            if not isinstance(record, dict) or not isinstance(record.get('_cmr'), dict):
                continue

            if str((record.get('cmeta_ref_parts') or {}).get('artifact_uid') or '').lower() != uid or \
               not self._same_path(record.get('path') or '', path):
                continue

            return copy.deepcopy(record['_cmr'])

        return None

    def _settle_names(
        self,
        paths_to_repos,  # path -> the entry of repos.json of every repository this run reaches, in the order of repos.json.
        repos_meta,  # path -> its descriptor as read (changed here: 'artifact' becomes the name it has on this machine).
        this_internal_repo_path,  # The folder of this engine's internal repository.
    ):
        """
            The name each registered repository has on this machine, settled before anything is indexed.

            A repository says its own name - `artifact: <alias>,<UID>` in its _cmr.yaml - and that file is content of
            the repository: whoever may push the repository writes it. Until 2026-12-15 every run of the index took
            what each file said at that moment. A pull could then give one repository the UID of another one - the
            other one's artifacts, which name their repository by its UID, were read under the label of the first -,
            or its alias: the alias index keeps one repository per alias and the later one of repos.json won, so
            `local:<name>` and every artifact created without a repository named went into the repository that had
            called itself `local`. And a new alias or UID took a repository out of the `hide_repos` that named it.

            The rules (KEY_REPO_REGISTERED and its neighbours):

            1. A registered folder is the repository with the UID it was registered with. A file that names
               another UID is said and is not taken: the repository goes on under its registered name until
               `cx repo reindex <folder> --take_identity`.
            2. A folder without a registered name - a home from before this rule, a folder written into repos.json
               by hand - is seen first now: the name its file says is the one it is registered with from this run
               on (said in one line per run).
            3. One UID names one repository, as one UID names one artifact: of two folders with one UID the one
               that comes first in repos.json is the repository, the other one is left out of the index and
               listed (`left_out`), like a folder whose artifact UID another folder carries.
            4. An alias stands for one repository: for the one that was registered with it, first; then for the
               one that asks for it first - a folder seen first now, or a repository whose file calls it by
               another alias than the registered one (a rename: found by the new alias when that is free, and
               still meant by a scope of a call that names the registered one). A repository whose alias another
               one has is called `repo-<its UID>` here (`aliases`).
            5. The home's own repository and this engine's internal one are known by their FOLDERS and come before
               every other one, whatever the order of repos.json: no registered repository stands for their
               alias or their UID. They need no registered name.

            Returns:
                dict: 'registered': {path: name} to write into repos.json (rule 2); 'left_out': [{'path', 'uid',
                      'alias', 'kept'}] (rule 3, not indexed); 'aliases': [{'path', 'uid', 'alias', 'kept'}] (rule
                      4, called repo-<UID>); 'changed': [{'path', 'registered', 'file', 'taken'}] (rules 1
                      and 4); 'extra': {path: the keys its record of the index gets}; 'lines': [(kind, text)].
        """
        same = self._same_path
        split = utils.names.split_cmeta_name
        cmr = self.cfg['repo_meta_desc']

        own_path = os.path.join(self.home_path, 'local')

        def place(path):
            return 0 if same(path, own_path) else 1 if same(path, this_internal_repo_path) else 2

        order = sorted(paths_to_repos, key=place)          # (stable: the order of repos.json among the others)

        def whose(path):
            return {0: 'the home\'s own repository', 1: 'the internal repository of this engine'}.get(place(path), 'it comes first in repos.json')

        def name_of(alias, uid):
            return f'{alias},{uid}' if alias else uid

        result = {'registered': {}, 'left_out': [], 'aliases': [], 'changed': [], 'extra': {}, 'lines': []}

        uid_of = {}        # UID -> the folder that is the repository of that UID
        alias_of = {}      # alias, lower-case -> the folder that the alias stands for

        # (the name of the home's own repository is the engine's, also in a run that cannot read its folder)
        local_alias, local_uid = split(str((self.cfg.get('repo_local_meta') or {}).get('artifact') or ''))
        if local_uid:
            uid_of[local_uid] = own_path
        if local_alias:
            alias_of[local_alias.lower()] = own_path

        # One UID, one repository: the engine's own two, then the folders by the UID each was registered with, then
        # the folders seen first now - a folder that is registered is never left out for one that only arrives
        known = {}

        for path in order:
            file_alias, file_uid = split(repos_meta[path].get('artifact'))
            engine_s = place(path) < 2

            registered = (paths_to_repos[path].get('meta') or {}).get(KEY_REPO_REGISTERED)
            reg_alias, reg_uid = ('', '') if engine_s else split(registered)

            first = not engine_s and reg_uid == ''

            known[path] = {'file_alias': file_alias, 'file_uid': file_uid, 'reg_alias': reg_alias,
                           'uid': file_uid if engine_s or first else reg_uid,
                           'engine_s': engine_s, 'first': first, 'alias': '', 'held': ''}

        state = {}

        for turn in ('engine_s', 'registered', 'first'):
            for path in order:
                s = known[path]

                if ('engine_s' if s['engine_s'] else 'first' if s['first'] else 'registered') != turn:
                    continue

                holder = uid_of.get(s['uid'])
                if holder is not None and not same(holder, path):
                    result['left_out'].append({'path': path, 'uid': s['uid'], 'kept': holder,
                                               'alias': s['file_alias'] if s['first'] else s['reg_alias']})
                    continue

                uid_of[s['uid']] = path
                state[path] = s

        # An alias stands for the repository that was registered with it ...
        for path in order:
            s = state.get(path)
            if s is None:
                continue

            alias = s['file_alias'] if s['engine_s'] else s['reg_alias']
            if not alias:
                continue

            holder = alias_of.get(alias.lower())
            if holder is None or same(holder, path):
                alias_of[alias.lower()] = path
                # (the same alias in other capitals is no other name: written as its file writes it)
                s['alias'] = s['held'] = s['file_alias'] if s['file_alias'].lower() == alias.lower() else alias
            else:
                s['lost_registered'] = (alias, holder)

        # ... then for the one that asks for it first: a folder seen first now, a repository that was renamed
        for path in order:
            s = state.get(path)
            if s is None or s['engine_s']:
                continue

            renamed = not s['first'] and s['file_uid'] == s['uid'] and s['file_alias'].lower() != s['reg_alias'].lower()

            if (s['first'] or renamed) and s['file_alias']:
                holder = alias_of.get(s['file_alias'].lower())
                if holder is None or same(holder, path):
                    alias_of[s['file_alias'].lower()] = path
                    s['alias'] = s['file_alias']
                    if s['first']:
                        s['held'] = s['file_alias']
                else:
                    s['lost_asked'] = (s['file_alias'], holder)

        # What each repository is called from here on, and what is said
        first_seen = []

        for path in order:
            s = state.get(path)
            if s is None:
                continue

            uid = s['uid']

            # (a repository whose alias another one has is called "repo-<its UID>" here: a record of the index has
            # both parts of a name, as every reader of the index - the code of before too - expects, and the
            # stand-in holds nothing of the alias that is another repository's)
            alias = s['alias']

            if not alias:
                alias = f'repo-{uid}'
                while alias_of.get(alias.lower()) is not None and not same(alias_of[alias.lower()], path):
                    alias += '-'
                alias_of[alias.lower()] = path

            # (a copy: the descriptor that a kept repository left in repos.json is written back as it was)
            repos_meta[path] = dict(repos_meta[path])
            repos_meta[path]['artifact'] = name_of(alias, uid)

            if s['engine_s']:
                continue

            file_name = name_of(s['file_alias'], s['file_uid'])
            reg_name = file_name if s['first'] else name_of(s['reg_alias'], uid)
            shown = alias
            extra = {}

            if s['first']:
                result['registered'][path] = file_name
                first_seen.append(shown)

            if s['file_uid'] != uid:
                other = uid_of.get(s['file_uid'])
                result['changed'].append({'path': path, 'registered': reg_name, 'file': file_name, 'taken': False})
                result['lines'].append(('warning',
                    f'repository "{shown}" ({path}): its {cmr} names another repository now - "{_shown(file_name)}"'
                    + (f', the UID of the repository in "{other}"' if other is not None and not same(other, path) else '')
                    + f' - and this folder is registered as "{reg_name}": it stays that repository (a name is not taken from a '
                      f'file that changed). If the change is yours, take it with: cx repo reindex "{path}" --take_identity'))
                extra[KEY_REPO_NAMED] = {'registered': reg_name, 'file': file_name}

            elif not s['first'] and s['file_alias'].lower() != s['reg_alias'].lower():
                taken = s['alias'].lower() == s['file_alias'].lower()
                result['changed'].append({'path': path, 'registered': reg_name, 'file': file_name, 'taken': taken})
                extra[KEY_REPO_NAMED] = {'registered': reg_name, 'file': file_name}

                if taken:
                    if s['held'] and s['held'].lower() != alias.lower():
                        extra[KEY_REPO_REGISTERED_ALIAS] = s['held']
                    result['lines'].append(('info',
                        f'repository "{_shown(alias)}" ({path}) was registered as "{s["reg_alias"] or uid}" and its {cmr} calls it '
                        f'"{_shown(alias)}" now: it is found by the new name. A scope of a call that names "{s["reg_alias"] or uid}" '
                        f'still means it, and one that names the new alias grants nothing until that name is registered: '
                        f'cx repo reindex "{path}" --take_identity'))
                else:
                    result['lines'].append(('warning',
                        f'repository "{shown}" ({path}): its {cmr} calls it "{_shown(s["file_alias"])}" now, the name of the repository '
                        f'in "{s["lost_asked"][1]}" ({whose(s["lost_asked"][1])}): not taken - it stays "{shown}"'))

            if not s['alias'] and ('lost_registered' in s or 'lost_asked' in s):
                lost, holder = s.get('lost_registered') or s['lost_asked']
                result['aliases'].append({'path': path, 'uid': uid, 'alias': lost, 'kept': holder})
                extra.setdefault(KEY_REPO_NAMED, {'registered': reg_name, 'file': file_name})['alias_of'] = holder

                # (the one that has the name was renamed and the rename is not finished: its file calls it by another
                # alias now, it is found by that one, and it holds this name only as the one it was registered with -
                # taking the new name frees this one)
                theirs = state.get(holder)
                renamed = (theirs is not None and not theirs['engine_s'] and not theirs['first'] and theirs['file_uid'] == theirs['uid']
                           and theirs['file_alias'] != '' and theirs['file_alias'].lower() != lost.lower()
                           and theirs['alias'].lower() == theirs['file_alias'].lower())

                if renamed:
                    result['lines'].append(('warning',
                        f'two registered repositories are called "{_shown(lost)}": the name stands for the one in "{holder}" '
                        f'({whose(holder)}), which was registered with it and whose {cmr} calls it "{_shown(theirs["file_alias"])}" '
                        f'now - a rename that is finished by: cx repo reindex "{holder}" --take_identity -f; the one in "{path}" '
                        f'is called "{alias}" here until then (then: cx repo reindex "{path}"), or give it an alias of its own '
                        f'in its {cmr}, then: cx repo reindex "{path}"'))
                else:
                    result['lines'].append(('warning',
                        f'two registered repositories are called "{_shown(lost)}": the name stands for the one in "{holder}" '
                        f'({whose(holder)}); the one in "{path}" is called "{alias}" here - give it an alias of its own in its '
                        f'{cmr}, then: cx repo reindex "{path}"'))

            if extra:
                result['extra'][path] = extra

        if first_seen:
            n = len(first_seen)
            result['lines'].append(('info',
                f'{n} repositor{"y is" if n == 1 else "ies are"} registered by {"its name" if n == 1 else "their names"} from now on '
                f'({", ".join(_shown(x) for x in first_seen[:3])}{", ..." if n > 3 else ""}): a name that a {cmr} gives its '
                f'repository later is said and is not taken by itself (cx repo reindex <repository> --take_identity)'))

        return result

    def _index(
        self,
        index_path,  # Folder for the index files: the index itself, or an empty temporary folder for a full rebuild.
        clean = False,  # If True, build the index from scratch (index_path must be empty).
        con = False,  # If True, print output to console.
        verbose = False,  # If True, enable verbose output.
        add_repo_paths = [],  # Repository paths to add before indexing.
        delete_repo_paths = [],  # Repository paths to remove before indexing.
    ):
        """
            Index repos into `index_path` (see `index`).
        """

        import time
        time_start = time.monotonic()

        # (a run that is made while the keys of the machine are being opened holds none: noted for the call that
        # opens them, which makes it again with the keys - every index run passes here, the one of a start too)
        from . import protected as _pr_noted
        _pr_noted.index_run_noted()

        conx = True if verbose else False

        # The lines and the bars of --verbose: at once with it; without it, at a console, from the moment the run
        # is INDEX_PROGRESS_AFTER_SECONDS old, the lines of its first seconds first (a long run said nothing more
        # than the line below until it ended)
        progress = _IndexProgress(con=con, verbose=verbose)

        progress.say('='*40)
        if con:
            # What this run does: a full rebuild, or the repositories it indexes again or removes (it said "all repos"
            # for the reindex of one repository too)
            if clean:
                print ('Reindexing all repos - it can take some time ...')
            elif len(add_repo_paths) > 0:
                print ('Indexing again: ' + ', '.join(add_repo_paths))
            elif len(delete_repo_paths) > 0:
                print ('Removing from the index: ' + ', '.join(delete_repo_paths))
            else:
                print ('Updating the index of the repositories ...')
        progress.say('')
        progress.say(f'Index path:     {index_path}')


        ######################################################################################################################
        # Re-reading repo paths file and checking paths

        repos_meta = {}
        repos_config_path = self.repos_config_path

        # Then checking internal repo path
        this_internal_repo_path = self._this_internal_repo_path()

        # The internal repository of another installation of the engine that repos.json named (see below)
        other_internal_repo_paths = []

        progress.say(f'Repo file path: {repos_config_path}')


        # Under the lock of repos.json, held until it is rewritten or left as it is: a plug or unplug of
        # another process at the same moment is neither lost nor read half-written
        r = utils.files.safe_read_file(repos_config_path, lock=True, keep_locked=True, retry_if_not_found=3, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: return r

        repos_config_lock = r['file_lock']

        paths_to_repos = {}           # the repositories indexed by this run
        walls = {}                    # path -> the folder the entries of that repository must stay in (see `wall`)
        links_out = {}                # path -> what this run left out of that repository because it is a link that
                                      # leaves it (see KEY_LINKS_LEFT_OUT)
        content_out = set()           # the repositories whose whole content is left out (a subdir that leaves them)
        scanned = {}                  # path -> the categories whose artifacts this run read in that repository
        repos_to_write = {}           # what repos.json lists after it: those, and - in their places - the registered
                                      # repositories that cannot be reached now
        unreachable = {}              # path -> why
        kept_out_of_reach = {}        # path -> why, for those of them that stay in the index as they were: a protected
                                      # repository that this machine remembers, in a folder that is there (see below)
        named_elsewhere = set()       # those of them whose descriptor can be read and names a subfolder for the content
        newly_unreachable = []        # those of them that were reachable at the run before
        back = []                     # paths that could not be reached at an earlier run and can now
        original_paths_to_repos = r['data']

        to_update = False

        # (the index of the repositories as it is now: what it holds of a folder that is left out from this run on
        # leaves with this run, as the records of a repository out of reach do; the labels it held are compared
        # below; and the record of a protected repository that this machine remembers is carried over from it while
        # its descriptor cannot be read - see `kept_out_of_reach`)
        live_repo_records = {}

        live_index_repo_file = os.path.join(str(self.index_path), 'repo' + self.index_extension)
        if os.path.isfile(live_index_repo_file):
            r = utils.files.safe_read_file(live_index_repo_file, fail_on_error=False, logger=self.logger)
            if r['return']==0 and isinstance(r.get('data'), dict):
                live_repo_records = r['data'].get(self.KEY_INDEX_UIDS) or {}

        for path in original_paths_to_repos:
            local_meta = original_paths_to_repos[path]

            extra_meta = local_meta.get('meta', {})

            if path.endswith('internal-repo') and not self._same_path(path, this_internal_repo_path):
                other_internal_repo_paths.append(path)
                path = this_internal_repo_path
                to_update = True

            path_to_repo_desc = os.path.join(path, self.cfg['repo_meta_desc'])

            why_not = ''

            # The wall of this repository (None for the engine's own and the home's own, see `wall`). A descriptor
            # that is a link out of its repository is the content of another file - another repository's
            # descriptor, any file that reads as one: it is not read, and the repository is left out as one that
            # cannot be reached (said below, with the others)
            walls[path] = self.wall(path)

            if utils.files.kind_in_repo(walls[path], path_to_repo_desc) == 'out':
                why_not = ('its ' + self.cfg['repo_meta_desc'] + ' is a link that leaves the repository - a link is not followed '
                           'out of the repository it is in')
                links_out[path] = [self._link_left_out(path_to_repo_desc, LINK_DESCRIPTOR)]

            elif not os.path.isfile(path_to_repo_desc):
                if extra_meta.get('keep') and 'keep_repo_meta' in local_meta:
                    repo_meta = local_meta['keep_repo_meta']

                    repos_meta[path] = repo_meta

                    paths_to_repos[path]={'meta': extra_meta,
                                          'keep_repo_meta': repo_meta}
                    repos_to_write[path] = paths_to_repos[path]

                    continue

                why_not = 'its folder or its ' + self.cfg['repo_meta_desc'] + ' is not there'

            else:
                r = utils.files.safe_read_file(path_to_repo_desc, retry_if_not_found=3, fail_on_error=self.fail_on_error, logger=self.logger)
                # (the name of the repository must be text, and both its alias and its UID - <alias>,<UID> -: a UID
                # written without quotes that YAML read as a number is never turned back into a name, and a name
                # without one of its two parts names no repository for the index - such a repository is left out,
                # with the file and the cure, see below. Each ended in a Python error that named no file)
                not_text = None

                if r['return']==0 and isinstance(r.get('data'), dict) and r['data'].get('artifact'):
                    not_text = utils.names.name_not_text(r['data']['artifact'], 'artifact', path_to_repo_desc)

                    if not_text is None:
                        rn = utils.names.parse_cmeta_name(r['data']['artifact'])
                        if rn['return']>0 or not rn['name'].get('alias') or not rn['name'].get('uid'):
                            not_text = f'the "artifact" key of {path_to_repo_desc} does not name the repository'

                    if not_text is not None:
                        not_text += ' (a repository is named there by its alias and its UID: artifact: <alias>,<UID>)'

                if r['return']==0 and isinstance(r.get('data'), dict) and r['data'].get('artifact') and not_text is None:
                    repo_meta = r['data']

                    if len(extra_meta)>0:
                        # (what the list keeps of a protected repository that this machine opened in the folder -
                        # protected.KEPT, a word of the list's own that has the name of the descriptor's block -
                        # is this machine's word about the folder, like the name it was registered with: it does
                        # not take the place of the block in the descriptor as the index holds it)
                        from . import protected as _pr_kept

                        repo_meta.update({k: v for k, v in extra_meta.items() if k != _pr_kept.KEPT})

                    # (the name the folder was registered with is this machine's word about it, kept with the
                    # registration: no part of the descriptor as the index holds it - see _settle_names)
                    repo_meta.pop(KEY_REPO_REGISTERED, None)

                    # ONE READING AT ONE TIME. A folder that the home's list keeps as a PROTECTED repository of this
                    # machine keeps its content in its own folder (protect refuses another one). Where the text that
                    # this run has just read - the descriptor with the folder's line laid over it: what the run
                    # looks for the content by - names a subfolder, the folder no longer says what the machine
                    # remembers, WHATEVER A LOOK OF A MOMENT AGO SAID of it (protected.read_elsewhere): the line may
                    # have arrived between that look and this reading. The same where the folder's line registered
                    # no name and the text names another UID than the one that the line keeps: the run has no
                    # registered name to hold against the file's. The repository then stays in the index as it
                    # was, like one whose descriptor cannot be read (below): its record is carried over, and nothing
                    # of its folder is read by this run but the definitions of its own categories. (Decided by the
                    # look alone, such a run read the content in the subfolder, found nothing there, and every
                    # record of the repository left the index.) Not for a repository that this run is to remove;
                    # and where the index holds no record of the repository to carry, the run goes on as before.
                    from . import protected as _pr_read

                    elsewhere = _pr_read.read_elsewhere(local_meta, repo_meta)
                    carried_over = None

                    if elsewhere and not any(self._same_path(path, p) for p in delete_repo_paths):
                        carried_over = self._stays_as_remembered(path, local_meta, live_repo_records)

                    if carried_over is not None:
                        repos_meta[path] = carried_over

                        paths_to_repos[path] = {}
                        if len(extra_meta)>0:
                            paths_to_repos[path]['meta'] = extra_meta
                        if 'keep_repo_meta' in local_meta:
                            paths_to_repos[path]['keep_repo_meta'] = local_meta['keep_repo_meta']
                        repos_to_write[path] = paths_to_repos[path]

                        if local_meta.get(self.KEY_REPO_UNREACHABLE):
                            to_update = True

                        kept_out_of_reach[path] = _pr_read.GONE[elsewhere]
                        named_elsewhere.add(path)
                        content_out.add(path)

                        # (a word that is no text is said, as a run said it that read the content by it)
                        _get_full_path(path, repo_meta)

                        continue

                    repos_meta[path] = repo_meta

                    paths_to_repos[path] = {}
                    if len(extra_meta)>0:
                        paths_to_repos[path]['meta'] = extra_meta
                    if 'keep_repo_meta' in local_meta:
                        # the stored copy of a kept repository stays with its registration (it was left out
                        # of the file whenever the file was rewritten while the repository was reachable)
                        paths_to_repos[path]['keep_repo_meta'] = local_meta['keep_repo_meta']
                    repos_to_write[path] = paths_to_repos[path]

                    if local_meta.get(self.KEY_REPO_UNREACHABLE):
                        back.append(path)
                        to_update = True

                    continue

                if not_text is not None:
                    why_not = not_text
                elif r['return']==0:
                    why_not = 'its ' + self.cfg['repo_meta_desc'] + ' names no artifact'
                else:
                    why_not = 'its ' + self.cfg['repo_meta_desc'] + ' cannot be read' + (f" ({r.get('error')})" if r.get('error') else '')

            # A PROTECTED repository that this machine remembers in this folder (the home's list keeps it:
            # protected.kept_in_line) IS that repository here whatever its folder says by now - also where its
            # descriptor is away, is no descriptor, or names nothing. While the folder is there, the repository
            # STAYS IN THE INDEX AS IT WAS: its record of the index of the repositories is carried over, at its
            # place in the order of repos.json; nothing of its folder is read by this run but the definitions of
            # the categories that it defines itself (code, clear in every state: further down); and every record of
            # its artifacts stands (`stands` below). Its records left with the run until here: a descriptor that
            # was away for ONE run of another repository took them all out of the index, a folder elsewhere
            # took their UIDs, and the descriptor was put back. Not for a repository that this run is to
            # remove; a folder that is not there at all is a repository out of reach, as every other one
            stays = None

            if not any(self._same_path(path, p) for p in delete_repo_paths):
                stays = self._stays_as_remembered(path, local_meta, live_repo_records)

            if stays is not None:
                repos_meta[path] = stays

                paths_to_repos[path] = {}
                if len(extra_meta)>0:
                    paths_to_repos[path]['meta'] = extra_meta
                if 'keep_repo_meta' in local_meta:
                    paths_to_repos[path]['keep_repo_meta'] = local_meta['keep_repo_meta']
                repos_to_write[path] = paths_to_repos[path]

                if local_meta.get(self.KEY_REPO_UNREACHABLE):
                    to_update = True

                kept_out_of_reach[path] = why_not
                content_out.add(path)

                continue

            # A registered repository that cannot be reached - a detached drive, a share that is down, a
            # descriptor that is being edited - stays registered (it was dropped from repos.json without a
            # word, and had to be plugged again) and is left out of this index
            unreachable[path] = why_not

            entry = dict(local_meta)
            if not entry.get(self.KEY_REPO_UNREACHABLE):
                entry[self.KEY_REPO_UNREACHABLE] = True
                to_update = True
                newly_unreachable.append(path)
            repos_to_write[path] = entry

        # The name each repository has on this machine (_settle_names), settled before repos.json is written - a
        # folder seen first now is registered there by the name its file says - and before anything is indexed. A
        # folder whose UID is the one of another registered folder is left out of this index and stays registered
        names = self._settle_names(paths_to_repos, repos_meta, this_internal_repo_path)

        for path, name in names['registered'].items():
            paths_to_repos[path].setdefault('meta', {})[KEY_REPO_REGISTERED] = name
            to_update = True

        for d in names['left_out']:
            del paths_to_repos[d['path']]
            del repos_meta[d['path']]

            if not clean and d['path'] not in delete_repo_paths and \
               any(self._same_path(record.get('path') or '', d['path']) for record in live_repo_records.values()):
                delete_repo_paths = list(delete_repo_paths) + [d['path']]

        if to_update:
            # Do not sort keys - preserve order!
            r = utils.files.safe_write_file(repos_config_path, repos_to_write, file_lock=repos_config_lock, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
            if r['return']>0: return r
        else:
            r = utils.files.unlock_path(repos_config_path, repos_config_lock, fail_on_error=self.fail_on_error, logger=self.logger)
            if r['return']>0: return r

        for path in unreachable:
            message = (f'repository "{path}" cannot be reached ({unreachable[path]}): it stays registered and is left out of the index - '
                       f'"cx repo reindex {path}" or "cx --reindex" brings it back when it is there again, "cx repo unplug {path}" forgets it')
            utils.common.console_line(message, 'warning', logger=self.logger, con=con)

        for path in kept_out_of_reach:
            # (said in two ways: a descriptor that cannot be read; one that can, and names a subfolder for the content)
            what = 'is not read as its descriptor is now' if path in named_elsewhere else 'cannot be read as a repository'
            message = (f'repository "{path}" {what} ({kept_out_of_reach[path]}): this machine remembers a protected '
                       f'repository in this folder - it stays in the index as it was, with every record, and nothing of the folder is read '
                       f'by this run but the definitions of its own categories (cx protection status "{path}" says how it is put right; '
                       f'"cx repo unplug {path}" forgets it)')
            utils.common.console_line(message, 'warning', logger=self.logger, con=con)

        if len(back) > 0 and not clean:
            # Reachable again: indexed with this run, as if it had just been plugged. (A full rebuild indexes every
            # repository it reaches anyway: naming one there narrowed the run to it, and every other repository's
            # artifacts were left out of the new index until one more full reindex - 2026-12-11)
            add_repo_paths = list(add_repo_paths) + [path for path in back if path not in add_repo_paths]

        if len(newly_unreachable) > 0:
            # Out of reach since the run before: its records leave the index with this run (an incremental run
            # keeps the records of the repositories it does not scan; a full rebuild has none of them anyway)
            delete_repo_paths = list(delete_repo_paths) + [path for path in newly_unreachable if path not in delete_repo_paths]

        if len(other_internal_repo_paths) > 0 and not clean:
            # repos.json named the internal repository of another installation of the engine (the home was indexed by
            # it) and names this engine's from now on: so do the records. An incremental run (a plug, a pull, the
            # reindex of one repository) kept those of the other one - also when it was gone - and the categories
            # and the apps of the two engines were mixed until a full reindex
            if this_internal_repo_path not in add_repo_paths:
                add_repo_paths = list(add_repo_paths) + [this_internal_repo_path]
            delete_repo_paths = list(delete_repo_paths) + [path for path in other_internal_repo_paths if path not in delete_repo_paths]

        if len(paths_to_repos) == 0:
            return {'return':1, 'error':f'could not find any repository in {repos_config_path}'}

        ######################################################################################################################
        # Indexing repos ...
        index_repo_file = os.path.join(index_path, 'repo' + self.index_extension)

        index_repos = {self.KEY_INDEX_UIDS:{}, self.KEY_INDEX_LOWERCASE_ALIASES:{}}
        repo_uids_to_use = []

        progress.say('')
        progress.say('Indexing repositories ...')
        progress.say('')

        for path in paths_to_repos.keys():
            repo_meta = repos_meta[path]

            full_path = _get_full_path(path, repo_meta)
                  
            progress.say(f'  Analyzing repository in {full_path} ...')

            # The folder of its content (the `subdir` of its descriptor) is a folder of the repository: one that
            # leaves it - by its name ("..", a full path elsewhere) or through a link - would make another place
            # the content of this repository. Nothing of it is indexed then; the repository stays listed
            if full_path != path and path not in kept_out_of_reach and not utils.files.stays_in_repo(walls[path], full_path):
                content_out.add(path)
                links_out.setdefault(path, []).append(self._link_left_out(full_path, LINK_SUBDIR))

            artifact_name = repo_meta['artifact']

            r = utils.names.parse_cmeta_name(artifact_name)
            if r['return']>0: return r
            cmeta_name_parts = r['name']

            # (the name the repository has on this machine: _settle_names)
            uid = cmeta_name_parts.get('uid')
            alias = cmeta_name_parts.get('alias')
            lowercase_alias = alias.lower()

#                # Change to proper artifact and category
#                if 'artifact' not in repo_meta:
#                    repo_meta['artifact'] = alias + ','+uid
            if 'category' not in repo_meta:
                repo_meta['category'] = 'repo,' + self.cfg['category_repo_uid']

            progress.say(f"    CID = {lowercase_alias},{uid}")

            repo_uids_to_use.append(uid.lower())

            if lowercase_alias in index_repos[self.KEY_INDEX_LOWERCASE_ALIASES]:
                _index_warning(f'repo "{alias}" is already in index!')

                if uid is not None and uid in index_repos[self.KEY_INDEX_LOWERCASE_ALIASES][lowercase_alias]:
                    return {'return':1, 'error': f'ambiguity - repo "{alias}" with the same UID "{uid}" alredy exists in the index - please fix it!'}

            index_repos[self.KEY_INDEX_LOWERCASE_ALIASES][lowercase_alias] = [uid]

            entry = {'path': path, 'full_path':full_path}

            cmeta_ref_parts = {'category_alias':'repo', 'category_uid':self.cfg['category_repo_uid'], 'artifact_alias':alias, 'artifact_uid':uid}

            if alias != alias.lower():
                cmeta_ref_parts['artifact_alias_lowercase'] = alias.lower()

            entry['cmeta_ref_parts'] = cmeta_ref_parts

            # (the alias it was registered with while it is found by a newer one; what its file says when that
            # is not the name it has here)
            entry.update(names['extra'].get(path, {}))

            method = ''
            path_git = os.path.join(path, '.git')
            if os.path.isdir(path_git):
                method = 'git'

            entry['cmeta'] = repo_meta.copy()
            entry['cmeta']['method'] = method

            # Keep clean copy just in case
            entry['_cmr'] = repo_meta

            if uid in index_repos[self.KEY_INDEX_UIDS]:
                # (the records of both name one repository by this UID, and so does the removal of records below)
                utils.common.console_line(f'two registered repositories carry the UID {uid}: "{index_repos[self.KEY_INDEX_UIDS][uid]["path"]}" and "{path}" - '
                                          f'the index knows one repository by its UID; give the copy a UID of its own in its {self.cfg["repo_meta_desc"]}',
                                          'warning', logger=self.logger, con=con)

            index_repos[self.KEY_INDEX_UIDS][uid] = entry

        # The repositories whose records leave every category index with this run (below), by UID: from the
        # descriptor of a repository that is reachable now, else from the record this index had for it (an
        # unplugged repository, one out of reach) - read before the index of repositories is rewritten here.
        # A touched repository of no known UID was never indexed, left the index when it went out of reach, or
        # lost its registration and its record between two runs (an unplug rewrites repos.json, then runs the
        # index; another process's run can rebuild the index of repositories in between): its records, if any,
        # are the ones at its path that belong to no registered repository
        touched_uids = set()
        touched_paths_without_uid = []
        registered_uids = set()

        if not clean and (len(add_repo_paths)>0 or len(delete_repo_paths)>0):
            old_repo_records = {}

            if os.path.isfile(index_repo_file):
                r = utils.files.safe_read_file(index_repo_file, fail_on_error=False, logger=self.logger)
                if r['return']==0:
                    old_repo_records = r['data'].get(self.KEY_INDEX_UIDS, {})

            for path in repos_meta:
                uid = utils.names.parse_cmeta_name(repos_meta[path].get('artifact')).get('name', {}).get('uid')
                if uid is not None:
                    registered_uids.add(uid.lower())

            for touched_path in list(add_repo_paths) + list(delete_repo_paths):
                uid = None

                for path in repos_meta:
                    if self._same_path(path, touched_path):
                        uid = utils.names.parse_cmeta_name(repos_meta[path].get('artifact')).get('name', {}).get('uid')
                        break

                if uid is None:
                    for record in old_repo_records.values():
                        if self._same_path(record.get('path', ''), touched_path):
                            uid = record.get('cmeta_ref_parts', {}).get('artifact_uid')
                            break

                if uid is None:
                    self.logger.debug(f'no UID is known for the repository at {touched_path}: its records are found by their path')
                    touched_paths_without_uid.append(touched_path)
                    continue

                touched_uids.add(uid.lower())

                # (a folder that took another name - cx repo reindex --take_identity - leaves the records of the
                # name it had too)
                for record in old_repo_records.values():
                    had = str(record.get('cmeta_ref_parts', {}).get('artifact_uid') or '').lower()
                    if had and had != uid.lower() and self._same_path(record.get('path', ''), touched_path):
                        touched_uids.add(had)

        # A label that is LOWER than the one the index held for the same folder is said, once (the next run finds
        # the new one in the index): the label is the repository's own word (sensitivity in its _cmr.yaml, read at
        # every call), so whoever may push the repository can lower it - more callers read it than before, and
        # the machine's owner should hear of it. A label that rises, or one given where there was none, is not said
        lowered = []

        def label_rank(meta):
            rank = sensitivity_rank(meta.get('sensitivity'))
            return SENSITIVITY_TOP if rank is None and meta.get('secrets') else rank

        for uid, record in index_repos[self.KEY_INDEX_UIDS].items():
            before = live_repo_records.get(uid)
            if not isinstance(before, dict) or not self._same_path(before.get('path') or '', record['path']):
                continue

            was, now = label_rank(before.get('cmeta') or {}), label_rank(record.get('cmeta') or {})

            if was is not None and (now is None or now < was):
                lowered.append(('warning',
                    f'repository "{record["cmeta_ref_parts"].get("artifact_alias") or uid}" ({record["path"]}) is labelled '
                    f'"{sensitivity_label(now) if now is not None else "nothing (the default of a call)"}" now - the index held '
                    f'"{sensitivity_label(was)}": more callers read it than before. A label is the repository\'s own word '
                    f'(sensitivity in its {self.cfg["repo_meta_desc"]}); if this change is not yours, look at who pushed it'))

        # (the index of the repositories is written at the end of this run, after the files of the categories)

        # A repository that asks for the soft lock is known to the path lock of this process at once (the
        # processes that start later read it from this index: see init)
        for path in paths_to_repos.keys():
            self._register_soft_lock(path, repos_meta[path])

        ######################################################################################################################
        # Indexing categories
        index_categories = {self.KEY_INDEX_UIDS:{}, self.KEY_INDEX_LOWERCASE_ALIASES:{}}

        progress.say('')
        progress.say('Indexing categories ...')
        progress.say('')

        categories = []
        categories_to_index = []

        # What this run leaves out of the index because its own name is not text - a UID written without quotes that
        # YAML or JSON read as a number, above all: {'category', 'path', 'file', 'why'}. Each is said where it is met
        # and once more at the end of the run; everything else is indexed. Until 2026-12-10 one such file stopped
        # the index of a whole home with a Python error that named no file
        not_indexed = []

        # The categories as this index knew them, for the rule below (read before the index of categories is rewritten)
        old_category_records = {}

        if not clean and len(add_repo_paths)>0:
            old_index_category_file = os.path.join(index_path, 'category' + self.index_extension)

            if os.path.isfile(old_index_category_file):
                r = utils.files.safe_read_file(old_index_category_file, fail_on_error=False, logger=self.logger)
                if r['return']==0:
                    old_category_records = r['data'].get(self.KEY_INDEX_UIDS, {})

        for path in paths_to_repos:
            repo_meta = repos_meta[path]

            repo_full_path = _get_full_path(path, repo_meta)
            category_full_path = os.path.join(repo_full_path, 'category')

            # (a link is not followed out of the repository it is in: its content, then the folder of its
            # categories, each category's folder and its meta file - see utils.files.stays_in_repo)
            wall = walls[path]

            # (the definitions of a repository that this run CARRIES OVER - a protected one that this machine
            # remembers, whose descriptor cannot be read: `kept_out_of_reach` - are read as in every other run. They
            # are code, clear in every state; a category that such a repository defines itself stays known to the
            # run, and keeps its index file)
            if path in content_out and path not in kept_out_of_reach:
                continue

            kind = utils.files.kind_in_repo(wall, category_full_path)

            if kind == 'out':
                links_out.setdefault(path, []).append(self._link_left_out(category_full_path, LINK_CATEGORIES))

            if kind == 'dir':
                progress.say(f'  Processing categories in {category_full_path} ...')

                category_dirs, links = utils.files.listdir_in_repo(wall, category_full_path)

                for category in sorted(links):
                    links_out.setdefault(path, []).append(self._link_left_out(os.path.join(category_full_path, category), LINK_CATEGORY))

                for category in sorted(category_dirs):
                    category_path = os.path.join(category_full_path, category)

                    category_meta = {}

                    links = []
                    category_meta_file = self._meta_file_in(wall, category_path, self.cfg['meta_filename_base'], links)

                    if category_meta_file is not None:
                        r = utils.files.safe_read_file(category_meta_file, retry_if_not_found=3, fail_on_error=self.fail_on_error, logger=self.logger)
                        if r['return']==0:
                            category_meta = r['data']
                    elif len(links) == 0:
                        # Checking older format (never beside a meta file that was left out as a link: the new
                        # format would be written through that link)
                        category_meta_file = self._meta_file_in(wall, category_path, '_cm', links)

                        if category_meta_file is not None:
                            r = utils.files.safe_read_file(category_meta_file, retry_if_not_found=3, fail_on_error=self.fail_on_error, logger=self.logger)
                            if r['return']==0:
                                category_meta = r['data']

                        if category_meta:
                            # Update to new format
                            uid = category_meta['uid']
                            alias = category_meta.get('alias')

                            category_meta['artifact'] = uid
                            category_meta['category'] = 'category,dd9ea50e7f76467f'

                            for key in ['uid', 'alias', 'automation_uid', 'automation_alias']:
                                if key in category_meta:
                                    del(category_meta[key])

                            category_meta_file = os.path.join(category_path, self.cfg['meta_filename_base'] + '.yaml')

                            r = utils.files.safe_write_file(category_meta_file, category_meta, fail_on_error=self.fail_on_error, logger=self.logger, preserve=True)
                            if r['return']>0: return r

                    for link in links:
                        links_out.setdefault(path, []).append(self._link_left_out(link, LINK_CATEGORY_META))

                    if category_meta:
                        # The category's own name must be there and be text: one whose UID was read as a number is
                        # never turned back into a name - that category is left out (and with it its artifacts,
                        # which are found through it), said with the file and the cure; the run goes on
                        if not isinstance(category_meta, dict):
                            why = f'{category_meta_file} holds no keys (it is not a mapping)'
                        elif not category_meta.get('artifact'):
                            why = f'{category_meta_file} has no "artifact" key'
                        else:
                            why = utils.names.name_not_text(category_meta['artifact'], 'artifact', category_meta_file)

                        if why is not None:
                            why += ' - the category is left out of the index, and its artifacts with it'
                            utils.common.console_line(why, 'warning', logger=self.logger, con=con)
                            not_indexed.append({'category': 'category', 'path': category_path, 'file': category_meta_file, 'why': why})
                            continue

                        category_name = category_meta['artifact']
#                        if conx:
#                            print (f'    Found category "{category}"')

                        r = utils.names.parse_cmeta_name(category_name)
                        if r['return']>0: return r
                        cmeta_name_parts = r['name']

                        uid = cmeta_name_parts.get('uid')
                        alias = cmeta_name_parts.get('alias')
                        if alias == None:
                            alias = category
                        if alias != None:
                            lowercase_alias = alias.lower()

                        if uid is not None and uid in index_categories[self.KEY_INDEX_UIDS]:
                            # The same category UID in two repositories: the first copy stays in the index, this one is skipped
                            xpath = index_categories[self.KEY_INDEX_UIDS][uid]['path']
                            _index_warning(f'category "{alias}" with the same UID "{uid}" is already in the index - keeping the first copy and skipping this one:',
                                           f'  * kept:    {xpath}',
                                           f'  * skipped: {category_path}')
                            self.logger.warning(f'duplicate category UID "{uid}": kept "{xpath}", skipped "{category_path}"')

                            # The copy that is skipped is kept beside the records, under a key of its own that no
                            # lookup reads (KEY_INDEX_LEFT_OUT_CATEGORIES): "cx repo duplicates" lists it from the
                            # index and the run says it at its end. Until 2026-12-08 only the lines above said it,
                            # in the middle of a run's output, and a plug said nothing
                            r = utils.names.parse_cmeta_name(repo_meta['artifact'])
                            if r['return']>0: return r

                            left_out_parts = {'category_alias':'category', 'category_uid':'dd9ea50e7f76467f', 'artifact_uid':uid}

                            if alias is not None and alias != '':
                                left_out_parts['artifact_alias'] = alias
                            if r['name'].get('alias'):
                                left_out_parts['repo_alias'] = r['name']['alias']
                            if r['name'].get('uid'):
                                left_out_parts['repo_uid'] = r['name']['uid']

                            left_out_categories = index_categories.setdefault(self.KEY_INDEX_LEFT_OUT_CATEGORIES, {}).setdefault(uid, [])

                            if not any(self._same_path(x.get('path', ''), category_path) for x in left_out_categories):
                                left_out_categories.append({'path': category_path, 'cmeta_ref_parts': left_out_parts, 'cmeta': category_meta})

                            continue

                        if alias is not None and lowercase_alias in index_categories[self.KEY_INDEX_LOWERCASE_ALIASES]:
                            _index_warning(f'category "{alias}" already exists in the index!')

                        category_entry = {'category':category, 'meta':category_meta}

                        categories.append(category_entry)

                        if path in add_repo_paths:
                            # The other repositories are scanned below for a category of a repository indexed again
                            # only when the category is new to the index or changed (its folder or its meta): a
                            # category can have artifacts in repositories plugged before it was known (the reason
                            # for the scan, 2026-06-11), but their artifacts of a category known as it was are
                            # indexed already, and a repository whose folders changed is indexed again on its own.
                            # Before, every repository was scanned for every category the touched one declares:
                            # `cx repo pull cmeta-aops` cost a full reindex (2026-10-17)
                            old = old_category_records.get(uid)

                            if old is None or old.get('cmeta') != category_meta or not self._same_path(old.get('path', ''), category_path):
                                categories_to_index.append(category_entry)

                        cmeta_ref_parts = {'category_alias':'category', 'category_uid':'dd9ea50e7f76467f', 'artifact_uid':uid}

                        if alias is not None and alias != '':
                            uids = index_categories[self.KEY_INDEX_LOWERCASE_ALIASES].get(lowercase_alias, [])
                            if uid not in uids:
                                uids.append(uid)
                            index_categories[self.KEY_INDEX_LOWERCASE_ALIASES][lowercase_alias] = uids

                            if len(uids)>1:
                                ambiguity = [f'AMBIGUITY for category "{alias}": more than 1 UID found in paths:']
                                for uid in uids:
                                     if uid in index_categories[self.KEY_INDEX_UIDS]:
                                         ambiguity.append('  * ' + index_categories[self.KEY_INDEX_UIDS][uid]['path'])
                                ambiguity.append('  * ' + category_path)
                                _index_warning(*ambiguity)
                                if con:
                                    # A pause for the person at the terminal; with nobody there (a detached
                                    # job, a pipe at its end) the index goes on instead of ending in EOFError
                                    utils.common.ask('               Fix it or press Enter to continue!', optional=True)

                            cmeta_ref_parts['artifact_alias'] = alias
                            if alias != alias.lower():
                                cmeta_ref_parts['artifact_alias_lowercase'] = lowercase_alias

                        repo_name = repo_meta['artifact']
                        r = utils.names.parse_cmeta_name(repo_name)
                        if r['return']>0: return r
                        repo_name_parts = r['name']

                        repo_alias = repo_name_parts.get('alias')
                        repo_uid = repo_name_parts.get('uid')   

                        if repo_alias is not None and repo_alias != '':
                            cmeta_ref_parts['repo_alias'] = repo_alias

                        if repo_uid is not None and repo_uid != '':
                            cmeta_ref_parts['repo_uid'] = repo_uid

                        entry = {'path': category_path}

                        entry['cmeta_ref_parts'] = cmeta_ref_parts

                        entry['cmeta'] = category_meta

                        index_categories[self.KEY_INDEX_UIDS][uid] = entry

        if index_categories[self.KEY_INDEX_UIDS]:
            index_category_file = os.path.join(index_path, 'category' + self.index_extension)
            progress.say('')
            progress.say(f'  Recording category index file ({len(index_categories[self.KEY_INDEX_UIDS])} categories found): {index_category_file}')

            # Written only when a category changed (an incremental run; a full rebuild writes into a new folder)
            r = self._write_index_file(index_category_file, index_categories, old=None if clean else self._read_index_file(index_category_file))
            if r['return']>0: return r


        # Clean removed category indexes
        progress.say('')
        progress.say(f'Cleaning unused category files in {index_path} ...')

        all_category_filenames = ['category' + self.index_extension, 
                                  'repo' + self.index_extension]
        for category_mix in categories:
            all_category_filenames.append(category_mix['category'] + self.index_extension)
        
        # (in a home with a protected repository the index file of a category that this run does not know is looked
        # at further down - `orphans`: it stays while it holds a record of a protected repository that this machine
        # remembers. In every other home it is removed here, as before, unread)
        from . import protected as _pr_orphans

        orphans = []

        try:
            for filename in os.listdir(index_path):
                if filename.endswith(self.index_extension):
                    if filename not in all_category_filenames:
                        file_path = os.path.join(index_path, filename)
                        if os.path.isfile(file_path):
                            if _pr_orphans.rows():
                                orphans.append(filename)
                            else:
                                os.remove(file_path)

        except Exception as e:
            if self.fail_on_error:
                return {'return': 1, 'error': f'Failed to clean index files: {str(e)}'}
            else:
                self.logger.warning(f'Failed to clean some index files: {str(e)}')

        ######################################################################################################################
        # Indexing artifacts
        index_artifacts = {}

        # The folders left out of the index because another folder carries their UID (see the end of this run)
        duplicates = []

        # The folders whose record STANDS though their clear files name another UID by now (see `stands` below):
        # {'category', 'path', 'uid'} - said at the end of the run, and listed in its answer
        stood = []

        # A category that two repositories carry is said by every run: the index of the categories is built whole
        # by every run (see above), so every run meets it
        for uid, records in sorted(index_categories.get(self.KEY_INDEX_LEFT_OUT_CATEGORIES, {}).items()):
            for record in records:
                duplicates.append(self._duplicate_record('category', index_categories[self.KEY_INDEX_UIDS][uid], record))

        # ... and so is a registered folder whose UID another registered folder has (one UID names one repository,
        # _settle_names): the index of the repositories is built whole by every run too. It is kept there under a
        # key of its own that no lookup reads (KEY_INDEX_LEFT_OUT_REPOS), with the repositories called
        # "repo-<UID>" because another one has their alias - "cx repo duplicates" lists both
        path_uids = {os.path.normcase(os.path.normpath(record['path'])): uid for uid, record in index_repos[self.KEY_INDEX_UIDS].items()}

        for what, doubles in (('uid', names['left_out']), ('alias', names['aliases'])):
            for d in doubles:
                kept_uid = path_uids.get(os.path.normcase(os.path.normpath(d['kept'])))
                kept = index_repos[self.KEY_INDEX_UIDS].get(kept_uid)

                parts = {'category_alias':'repo', 'category_uid':self.cfg['category_repo_uid'], 'artifact_uid':d['uid']}
                if d['alias']:
                    parts['artifact_alias'] = d['alias']

                record = {'path': d['path'], 'cmeta_ref_parts': parts, 'what': what, 'kept': d['kept']}

                index_repos.setdefault(KEY_INDEX_LEFT_OUT_REPOS, {}).setdefault(kept_uid or d['uid'], []).append(record)

                if what == 'uid':
                    duplicates.append({'category': 'repo', 'uid': d['uid'],
                                       'kept': d['kept'], 'kept_repo': ((kept or {}).get('cmeta_ref_parts') or {}).get('artifact_alias') or d['uid'],
                                       'left_out': d['path'], 'left_out_repo': d['alias'] or d['uid']})

        artifact_num = 0          # the artifacts this run indexed (read from their folders)
        index_num = 0             # an incremental run: the records of the index after it (it rewrites every category file)
        if clean or len(add_repo_paths)>0:

            progress.say('')
            progress.say('Indexing artifacts ...')
            progress.say('')

#            selected_paths_to_repos = add_repo_paths if len(add_repo_paths)>0 else paths_to_repos
            # We go through all repos but check all or selected categories only
#            selected_paths_to_repos = paths_to_repos

            for path in paths_to_repos: #selected_paths_to_repos:
                repo_meta = repos_meta[path]

                repo_name = repo_meta['artifact']

                r = utils.names.parse_cmeta_name(repo_name)
                if r['return']>0: return r
                cmeta_name_parts = r['name']

                repo_uid = cmeta_name_parts.get('uid')
                repo_alias = cmeta_name_parts.get('alias')

                repo_full_path = _get_full_path(path, repo_meta)

                # (the folder of its content leaves the repository: nothing of it is indexed, see above)
                if path in content_out:
                    continue

                progress.say(f'  Processing repo in {repo_full_path} ...')

                # (an incremental run alone narrows the other repositories to the categories it found new or changed:
                # a full rebuild starts from nothing, so every repository is indexed with every category)
                selected_categories = categories_to_index if not clean and len(add_repo_paths)>0 and path not in add_repo_paths else categories
#                selected_categories = categories_to_index if len(add_repo_paths)>0 else categories

                for category_mix in selected_categories:

                    category = category_mix['category']

                    # Skip already index categories (repo and category)
                    if category in ['category', 'repo']:
                        continue

                    category_meta = category_mix['meta']

                    if category_meta.get('no_index', False):
                        continue

                    category_name = category_meta['artifact']

                    r = utils.names.parse_cmeta_name(category_name)
                    if r['return']>0: return r
                    cmeta_name_parts = r['name']

                    category_uid = cmeta_name_parts.get('uid')
                    category_alias = category

                    full_category_name = f'{category},' + category_uid

                    path_to_category = os.path.join(repo_full_path, category)

                    r = self._find_artifacts(repo_meta, repo_alias, repo_uid, category_meta, category_alias, category_uid, path_to_category,
                                             con, conx, index_artifacts, artifact_num, leave_out_duplicates=True, progress=progress,
                                             wall=walls[path])
                    if r['return'] >0: return r

                    # (the links that leave this repository among the artifacts of the category: left out, said at
                    # the end of the run; the categories whose artifacts this run read are noted, for those links)
                    scanned.setdefault(path, set()).add(category)

                    if r['links_left_out']:
                        links_out.setdefault(path, []).extend(r['links_left_out'])

                    an = r['artifact_num']
                    artifact_num = an

                    not_indexed.extend(r.get('not_indexed', []))

            if not clean:
                # The records of the repositories being indexed again are removed from every existing
                # category index below, also from the index of a category of which such a repository
                # holds no artifact any more (otherwise the records of its deleted artifacts would stay)
                for category_mix in categories:
                    category = category_mix['category']

                    if category in ['category', 'repo'] or category_mix['meta'].get('no_index', False):
                        continue

                    if category not in index_artifacts and os.path.isfile(os.path.join(index_path, category + self.index_extension)):
                        index_artifacts[category] = {self.KEY_INDEX_UIDS:{}, self.KEY_INDEX_LOWERCASE_ALIASES:{}}

        else:
            # (a removal only: the records of the removed repositories leave every category index below; the
            # indexes of the repositories and of the categories were rebuilt whole above)
            for category_mix in categories:
                if category_mix['category'] in ['category', 'repo']:
                    continue

                index_artifacts[category_mix['category']] = {}

        # One UID names one artifact. Of two folders with one UID the repository that comes first in repos.json
        # keeps the record (the order in which a full rebuild scans them), in one repository the folder whose name
        # sorts first: the same answer at every kind of run. The other folders are left out and kept beside the
        # records, in that order
        def repo_rank(record):
            repo_uid = str(record.get('cmeta_ref_parts', {}).get('repo_uid', '')).lower()
            return repo_uids_to_use.index(repo_uid) if repo_uid in repo_uids_to_use else len(repo_uids_to_use)

        def alias_of(record):
            return str(record.get('cmeta_ref_parts', {}).get('artifact_alias', '')).lower()

        def leave_out(left_out, uid, record):
            records = [x for x in left_out.get(uid, []) if not self._same_path(x.get('path', ''), record['path'])]
            records.append(record)
            left_out[uid] = sorted(records, key=lambda x: (repo_rank(x), x.get('path', '')))

        # A record that leaves with a repository indexed again or removed: it names its repository by UID
        # (cmeta_ref_parts.repo_uid) and the UID decides - not the path, which took the records of a repository
        # nested in a touched one and of another installation's internal repository with it (issue #13; the two
        # fixes of 0.37.3 were cases of it). The path decides only for a touched repository whose UID is known
        # nowhere (see above), and a record of a registered repository stays wherever it lies
        def wall_of_record(parts):
            # (the wall of the repository a record names, as this run read the repositories: the index of the
            # repositories is written at its end)
            repo = index_repos[self.KEY_INDEX_UIDS].get((parts or {}).get('repo_uid'))
            return walls.get(repo['path']) if repo is not None else None

        def leaves(record):
            record_repo_uid = str(record.get('cmeta_ref_parts', {}).get('repo_uid', '')).lower()

            return record_repo_uid in touched_uids or \
                   (len(touched_paths_without_uid) > 0 and record_repo_uid not in registered_uids and
                    any(utils.files.is_path_within(p, record.get('path', '')) for p in touched_paths_without_uid))

        # A record that STANDS: of a repository that this run indexes (one that is removed leaves whole) and cannot
        # open - a protected repository that this machine remembers, whose key the run does not hold or whose
        # folder stays locked (protected.cannot_open_at) - while a folder lies at its path. Such a record does not
        # leave with the run, whatever the clear files of its folder say by now, and the folder is indexed under no
        # other UID; what is NEW in the repository comes in as always. A record whose folder is GONE leaves, as in
        # every repository: nothing lies there, and that is so for every call (a record that an earlier run made
        # where no folder is any more would otherwise keep the UID from the folder that carries it). A home
        # without a protected repository asks nothing here.
        from . import protected as _pr_stands

        stands_asked = {}

        # (the repositories whose records can stand at all: the protected ones that this machine remembers - the
        # home's list keeps them - and those of them that this run carried over, `kept_out_of_reach`; by UID. Asked
        # of a record before anything is asked of its folder: a home has many repositories and few of these)
        remembered = {}

        def of_a_remembered_repository(record):
            if 'uids' not in remembered:
                remembered['carried'] = set(str(uid).lower() for uid, entry in index_repos[self.KEY_INDEX_UIDS].items()
                                            if entry['path'] in kept_out_of_reach)
                remembered['uids'] = remembered['carried'] | set(str(uid).lower() for uid, entry in index_repos[self.KEY_INDEX_UIDS].items()
                                                                 if _pr_stands.kept_at(entry['path']) is not None)

            return str(record.get('cmeta_ref_parts', {}).get('repo_uid', '')).lower() in remembered['uids']

        def stands(record):
            path = record.get('path', '')

            if not path or not _pr_stands.rows() or repo_rank(record) >= len(repo_uids_to_use) or not of_a_remembered_repository(record):
                return False

            if path not in stands_asked:
                # (while a folder lies at its path: a place where nothing lies is empty for every call. A record of
                # a repository that this run CARRIED OVER stands for every run, a holder's too: nothing of that
                # folder is read by the run, so nothing that it read could take the record's place)
                stands_asked[path] = os.path.isdir(path) and (
                    str(record.get('cmeta_ref_parts', {}).get('repo_uid', '')).lower() in remembered['carried'] or _pr_stands.cannot_open_at(path))

            return stands_asked[path]

        def clear_only(record):
            # (a record that stands keeps no more than the clear part of the artifact's meta: what the index held of
            # the repository before it was sealed - the whole meta - does not stay in it for a run without the key)
            meta = record.get('cmeta')
            clear = _pr_stands.clear_meta(meta)

            return record if clear == meta else dict(record, cmeta=clear)

        # THE INDEX FILE OF A CATEGORY THAT THIS RUN DOES NOT KNOW - its definition is away: taken out of the
        # repository that defines it, for this one run perhaps - went with the run until here, and with it every
        # record of the category in a protected repository that this machine remembers: when the definition was
        # back, a folder elsewhere took their UIDs (the run that met the category again had no record to weigh what
        # it read against). Such a file STAYS, reduced to the records of those repositories while a folder lies at
        # their path - the clear part alone where this run cannot open the repository; a full rebuild carries it
        # over from the index of before. A file that holds no such record is removed, as before. Whether the run
        # holds a key does not matter for this: a holder's run would leave the same gap for the next run without
        # one. (No lookup reads such a file: the category is not known until its definition is back.)
        def remembered_there(record):
            path = record.get('path', '')

            return bool(path) and repo_rank(record) < len(repo_uids_to_use) and of_a_remembered_repository(record) and os.path.isdir(path)

        def kept_of_an_orphan(before):
            as_kept = lambda record: clear_only(record) if stands(record) else record
            kept_uids = {uid: as_kept(record) for uid, record in (before.get(self.KEY_INDEX_UIDS) or {}).items()
                         if isinstance(record, dict) and remembered_there(record)}
            kept_left_out = {}

            for uid, records in (before.get(self.KEY_INDEX_LEFT_OUT) or {}).items():
                ones = [as_kept(record) for record in records or [] if isinstance(record, dict) and remembered_there(record)]

                if ones:
                    kept_left_out[uid] = ones

            if not kept_uids and not kept_left_out:
                return None

            # A UID that the file would hold only as LEFT OUT - the record that the index kept under it was of a
            # folder of another repository and goes with the file, or there was none: the first of its folders left
            # out that still carries the UID takes the record, with its own alias, as in a run of the index
            # (`_promote_left_out`). Otherwise the artifact is found under no name once the category is known again
            # and before a run reads it - by a holder too -, and a command that makes the artifact that it does not
            # find makes one in its place, in another repository. (A folder left out that does not carry the UID
            # stays as it is: this file forgets nothing of a remembered repository.)
            came_in = set()

            for uid in list(kept_left_out):
                if uid in kept_uids:
                    continue

                for at, record in enumerate(kept_left_out[uid]):
                    if stands(record) or self._carries(record, uid, wall_of_record):
                        kept_uids[uid] = record
                        came_in.add(uid)
                        del kept_left_out[uid][at]
                        break

                if not kept_left_out[uid]:
                    del kept_left_out[uid]

            part = {self.KEY_INDEX_UIDS: kept_uids, self.KEY_INDEX_LOWERCASE_ALIASES: {}}

            for lowercase_alias, xuids in (before.get(self.KEY_INDEX_LOWERCASE_ALIASES) or {}).items():
                # (an alias of before under a UID whose record has just come in was the alias of the folder that left)
                of_kept = [xuid for xuid in xuids or [] if xuid in kept_uids and xuid not in came_in]

                if of_kept:
                    part[self.KEY_INDEX_LOWERCASE_ALIASES][lowercase_alias] = of_kept

            for uid in sorted(came_in):
                lowercase_alias = str((kept_uids[uid].get('cmeta_ref_parts') or {}).get('artifact_alias') or '').lower()

                if lowercase_alias != '' and uid not in part[self.KEY_INDEX_LOWERCASE_ALIASES].setdefault(lowercase_alias, []):
                    part[self.KEY_INDEX_LOWERCASE_ALIASES][lowercase_alias].append(uid)

            if kept_left_out:
                part[self.KEY_INDEX_LEFT_OUT] = kept_left_out

            return part

        orphans_from = index_path

        if clean and _pr_orphans.rows() and os.path.isdir(str(self.index_path)) and not self._same_path(index_path, str(self.index_path)):
            # (a full rebuild writes into a new folder: the files of the index of before are looked at)
            orphans_from = str(self.index_path)

            try:
                orphans = [filename for filename in os.listdir(orphans_from)
                           if filename.endswith(self.index_extension) and filename not in all_category_filenames and
                           os.path.isfile(os.path.join(orphans_from, filename))]
            except OSError:
                orphans = []

        for filename in sorted(orphans):
            before = self._read_index_file(os.path.join(orphans_from, filename))
            part = kept_of_an_orphan(before) if isinstance(before, dict) else None
            file_path = os.path.join(index_path, filename)

            if part is not None:
                r = self._write_index_file(file_path, part, old=None if clean else before)
                if r['return']>0: return r
            elif not clean:
                try:
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                except Exception as e:
                    if self.fail_on_error:
                        return {'return': 1, 'error': f'Failed to clean index files: {str(e)}'}
                    else:
                        self.logger.warning(f'Failed to clean some index files: {str(e)}')

        # A full rebuild builds the index anew from the folders, and the index of before is still in its place
        # while it does (`_index_full`): the records that STAND are carried over from it, and merged below with
        # what the scan read as a run over one repository merges them. Asked only where this run cannot open a
        # protected repository that this machine remembers: no file of the index of before is read in any other
        # home, nor by a run that holds the keys
        carried = {}

        if clean and os.path.isdir(str(self.index_path)) and not self._same_path(index_path, str(self.index_path)) and \
           (kept_out_of_reach or any(_pr_stands.cannot_open_at(row['root']) for row in _pr_stands.rows() if row.get('kept') or row.get('gone'))):
            for category_mix in categories:
                category = category_mix['category']

                if category in ['category', 'repo'] or category_mix['meta'].get('no_index', False):
                    continue

                before = self._read_index_file(os.path.join(str(self.index_path), category + self.index_extension))

                if not before:
                    continue

                seed_uids = {uid: clear_only(record) for uid, record in (before.get(self.KEY_INDEX_UIDS) or {}).items()
                             if isinstance(record, dict) and stands(record)}
                seed_left_out = {}

                for uid, records in (before.get(self.KEY_INDEX_LEFT_OUT) or {}).items():
                    standing_ones = [clear_only(record) for record in records or [] if isinstance(record, dict) and stands(record)]

                    if standing_ones:
                        seed_left_out[uid] = standing_ones

                if not seed_uids and not seed_left_out:
                    continue

                seed = {self.KEY_INDEX_UIDS: seed_uids, self.KEY_INDEX_LOWERCASE_ALIASES: {}}

                for lowercase_alias, xuids in (before.get(self.KEY_INDEX_LOWERCASE_ALIASES) or {}).items():
                    of_seed = [xuid for xuid in xuids or [] if xuid in seed_uids]

                    if of_seed:
                        seed[self.KEY_INDEX_LOWERCASE_ALIASES][lowercase_alias] = of_seed

                if seed_left_out:
                    seed[self.KEY_INDEX_LEFT_OUT] = seed_left_out

                carried[category] = seed

                if category not in index_artifacts:
                    index_artifacts[category] = {self.KEY_INDEX_UIDS:{}, self.KEY_INDEX_LOWERCASE_ALIASES:{}}

        if index_artifacts:
            progress.say('')
            progress.say(f'Recording index files for artifacts in {index_path} ...')

            for category in progress.steps(sorted(index_artifacts), desc="  Recording index file: "):
                category_index = index_artifacts[category]

                index_artifact_file = os.path.join(index_path, category + self.index_extension)

#                if conx:
#                    print(f'  Recording {category} index file: {index_artifact_file}')

                existing_category_index = {}
                index_file_lock = None
                index_before = None       # what the file holds, for a write only when something changed (None: a new file)

                # (a full rebuild: what the index of before holds of a repository that this run cannot open - see
                # `carried` above; None in every category of a home without such a repository)
                seed = carried.get(category) if clean else None

                if clean and seed is None:
                    existing_category_index = category_index

                    for uid, records in category_index.get(self.KEY_INDEX_LEFT_OUT, {}).items():
                        for record in records:
                            duplicates.append(self._duplicate_record(category, category_index[self.KEY_INDEX_UIDS][uid], record))

                else:
                    if seed is not None:
                        existing_category_index = seed

                    elif os.path.isfile(index_artifact_file):
                        r = utils.files.safe_read_file(index_artifact_file, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
                        if r['return']>0: return r

                        existing_category_index = r['data']
                        index_file_lock = r['file_lock']

                    # (of the carried records every one "leaves" - the scan read all the repositories anew - and
                    # every one stands)
                    leaving = (lambda record: True) if seed is not None else leaves

                    if seed is not None or len(add_repo_paths)>0 or len(delete_repo_paths)>0:
                        uids = existing_category_index.setdefault(self.KEY_INDEX_UIDS, {})
                        lowercase_aliases = existing_category_index.setdefault(self.KEY_INDEX_LOWERCASE_ALIASES, {})

                        # The records and aliases as the file holds them (the records of a repository indexed again
                        # leave and come back below: a record that came back as it was is no change, so a run that
                        # changes nothing in a category leaves its file alone - every file was rewritten until 2026-11-04)
                        if index_file_lock is not None or os.path.isfile(index_artifact_file):
                            index_before = dict(existing_category_index)
                            index_before[self.KEY_INDEX_UIDS] = dict(uids)
                            index_before[self.KEY_INDEX_LOWERCASE_ALIASES] = {alias: list(xuids) for alias, xuids in lowercase_aliases.items()}

                            if self.KEY_INDEX_LEFT_OUT in existing_category_index:
                                index_before[self.KEY_INDEX_LEFT_OUT] = {uid: list(records) for uid, records in existing_category_index[self.KEY_INDEX_LEFT_OUT].items()}

                        # The folders left out of this index because another folder carries their UID (the key is
                        # in the file only when there are some: see the end of this block)
                        left_out = existing_category_index.setdefault(self.KEY_INDEX_LEFT_OUT, {})

                        # The records of the repositories indexed again or removed leave (see `leaves` above), and
                        # so do their folders that were left out: the scan brought back those that still are
                        standing = {}         # the folders whose record stands -> the UID that the index holds them under

                        for uid in list(uids.keys()):
                            if leaving(uids[uid]):
                                if stands(uids[uid]):
                                    standing[os.path.normcase(os.path.normpath(uids[uid].get('path', '')))] = uid
                                    uids[uid] = clear_only(uids[uid])
                                    continue

                                del(uids[uid])

                        for uid in list(left_out.keys()):
                            for record in left_out[uid]:
                                if leaving(record) and stands(record):
                                    standing[os.path.normcase(os.path.normpath(record.get('path', '')))] = uid

                            left_out[uid] = [clear_only(record) if leaving(record) and stands(record) else record
                                             for record in left_out[uid] if (not leaving(record) or stands(record)) and repo_rank(record) < len(repo_uids_to_use)]

                        # (a record that does NOT leave - of a repository that this run does not index again -
                        # stands as well where this run cannot open its repository: a run READS the other
                        # repositories too, for a category that a touched one brought or changed, and what it
                        # reads in such a folder is the word of whoever wrote its clear files
                        # - asked only where this run READ a folder of such a repository in this category)
                        if _pr_stands.rows():
                            read_here = list(category_index.get(self.KEY_INDEX_UIDS, {}).values()) + \
                                        [record for records in category_index.get(self.KEY_INDEX_LEFT_OUT, {}).values() for record in records]

                            if any(not leaving(record) and of_a_remembered_repository(record) for record in read_here):
                                for uid, record in uids.items():
                                    if not leaving(record) and stands(record):
                                        standing[os.path.normcase(os.path.normpath(record.get('path', '')))] = uid

                                for uid, records in left_out.items():
                                    for record in records:
                                        if not leaving(record) and stands(record):
                                            standing[os.path.normcase(os.path.normpath(record.get('path', '')))] = uid

                        # The aliases of the records that left; an alias shared by records of two repositories
                        # keeps the one that stays (a dict lookup: the list of every UID made this quadratic)
                        for lowercase_alias in list(lowercase_aliases.keys()):
                            kept = [xuid for xuid in lowercase_aliases[lowercase_alias] if xuid in uids]

                            if len(kept) == 0:
                                del(lowercase_aliases[lowercase_alias])
                            elif len(kept) != len(lowercase_aliases[lowercase_alias]):
                                lowercase_aliases[lowercase_alias] = kept

                        new_uids = {}

                        if seed is not None or len(add_repo_paths)>0:
                            # Merge new ones
                            new_uids = category_index.get(self.KEY_INDEX_UIDS, {})
                            new_lowercase_aliases = category_index.get(self.KEY_INDEX_LOWERCASE_ALIASES, {})

                            # A UID that this run found, and that the index holds for a folder of a repository this
                            # run did not scan. When that folder still carries the UID, the repository that comes
                            # first keeps the record (see `repo_rank` above) and the other folder is left out. The
                            # repository indexed last took the UID without a word until 2026-11-28, and the full
                            # reindex then stopped. A record whose folder is gone or holds another artifact now (it
                            # was moved by hand) is replaced, as before, and so is one of a repository that is not
                            # registered
                            lost = set()
                            not_taken = set()         # the UIDs that the scan read in a folder whose record stands under another UID

                            for uid in new_uids:
                                new = new_uids[uid]
                                old = uids.get(uid)

                                if standing and standing.get(os.path.normcase(os.path.normpath(new['path'])), uid) != uid:
                                    # (the clear files of the folder name another UID than the index holds it under,
                                    # and this run cannot open its repository: the record stands)
                                    not_taken.add(uid)
                                    stood.append({'category': category, 'path': new['path'], 'uid': standing[os.path.normcase(os.path.normpath(new['path']))]})
                                    continue

                                if old is not None and not self._same_path(old.get('path', ''), new['path']) and \
                                   standing.get(os.path.normcase(os.path.normpath(old.get('path', '')))) == uid and repo_rank(old) == repo_rank(new):
                                    # (the record of this UID STANDS, and the scan read the UID in ANOTHER folder of
                                    # the same repository. A run that cannot open the repository reads its clear
                                    # files, the word of whoever wrote them: the record goes to no such folder -
                                    # it is left out, and said, as the second folder of a UID always is)
                                    leave_out(left_out, uid, new)
                                    lost.add(uid)
                                    continue

                                if old is not None and not self._same_path(old.get('path', ''), new['path']):
                                    old_rank = repo_rank(old)
                                    new_rank = repo_rank(new)

                                    # (the folder of the other record is read only for a UID met at two places; a
                                    # record that stands carries its UID whatever its folder says)
                                    if old_rank != new_rank and old_rank < len(repo_uids_to_use) and (stands(old) or self._carries(old, uid, wall_of_record)):
                                        if old_rank < new_rank:
                                            leave_out(left_out, uid, new)
                                            lost.add(uid)
                                            continue

                                        leave_out(left_out, uid, old)

                                    # The alias of the record that leaves goes with it, unless the new one has it too
                                    old_alias = alias_of(old)

                                    if old_alias != alias_of(new) and uid in lowercase_aliases.get(old_alias, []):
                                        lowercase_aliases[old_alias].remove(uid)

                                        if len(lowercase_aliases[old_alias]) == 0:
                                            del(lowercase_aliases[old_alias])

                                uids[uid] = new

                            # The folders that the scan itself left out (two folders of the repositories it read)
                            for uid, records in category_index.get(self.KEY_INDEX_LEFT_OUT, {}).items():
                                for record in records:
                                    if standing and standing.get(os.path.normcase(os.path.normpath(record.get('path', ''))), uid) != uid:
                                        continue

                                    leave_out(left_out, uid, record)

                            for lowercase_alias in new_lowercase_aliases:
                                for xuid in new_lowercase_aliases[lowercase_alias]:
                                    if xuid in not_taken:
                                        continue

                                    # (the alias of a folder left out is not an alias of the record that stayed)
                                    if xuid in lost and alias_of(uids[xuid]) != lowercase_alias:
                                        continue

                                    if xuid not in lowercase_aliases.setdefault(lowercase_alias, []):
                                        lowercase_aliases[lowercase_alias].append(xuid)

                        # A UID whose record left with this run while a folder left out carries it: that folder
                        # takes its place. Then the folders left out for the UIDs this run met are listed, each
                        # read again first: one that was removed or given another UID by hand since is forgotten,
                        # not said, and the folder that holds the record now is not one of them
                        for uid in list(left_out.keys()):
                            met = uid in new_uids

                            if uid not in uids and len(left_out[uid]) > 0:
                                met = self._promote_left_out(existing_category_index, uid, wall_of_record) is not None

                            if met and uid in left_out:
                                left_out[uid] = [record for record in left_out[uid]
                                                 if not self._same_path(record.get('path', ''), uids[uid]['path']) and
                                                    (stands(record) or self._carries(record, uid, wall_of_record))]

                                for record in left_out[uid]:
                                    duplicates.append(self._duplicate_record(category, uids[uid], record))

                            if len(left_out.get(uid, [])) == 0:
                                left_out.pop(uid, None)

                        if len(left_out) == 0:
                            del(existing_category_index[self.KEY_INDEX_LEFT_OUT])

                    else:
                        # nothing added or removed: a file that is there is left as it is
                        index_before = existing_category_index if index_file_lock is not None else None

                    index_num += len(existing_category_index.get(self.KEY_INDEX_UIDS, {}))

                # Atomic for a new index file too: a reader never sees it half-written; a file whose content did
                # not change is not written (its lock released)
                r = self._write_index_file(index_artifact_file, existing_category_index, old=index_before, file_lock=index_file_lock)
                if r['return']>0: return r

        progress.say('')
        progress.say(f'  Recording repo index file: {index_repo_file}')

        # The index of the repositories is written LAST, after the files of the categories, and only when a repository
        # changed (an incremental run; a full rebuild writes into a new folder). A reader takes no lock: one that
        # finds this file fresh (init: the version of this engine's internal repository) then finds the files of the
        # categories fresh too. Written first, it let a process that started while another one indexed the upgraded
        # engine's repository read the new repositories and the old categories - "not found", once (2026-11-05)
        index_repos_before = None if clean else self._read_index_file(index_repo_file)

        # What this run left out of each repository because it is a link that leaves it (utils.files.stays_in_repo)
        # is kept with the record of the repository, under a key of its own (KEY_LINKS_LEFT_OUT), and said below.
        # A run reads the artifacts of the repositories it indexes (all of them in a full rebuild): for the
        # categories it did not read in a repository, what the run before left out there still stands (a list cut
        # at LINKS_KEPT keeps its count)
        links_left_out = []
        known_categories = set(category_mix['category'] for category_mix in categories)

        for uid, record in index_repos[self.KEY_INDEX_UIDS].items():
            path = record['path']
            entries = list(links_out.get(path, []))
            more = 0

            before = ((index_repos_before or {}).get(self.KEY_INDEX_UIDS) or {}).get(uid) or {}

            if path not in add_repo_paths and self._same_path(before.get('path', ''), path) and isinstance(before.get(KEY_LINKS_LEFT_OUT), dict):
                old = before[KEY_LINKS_LEFT_OUT]
                old_entries = [e for e in old.get('entries') or [] if isinstance(e, dict)]
                read = scanned.get(path, ())

                entries += [e for e in old_entries if e.get('category') in known_categories and e['category'] not in read]
                more = max(0, int(old.get('count') or 0) - len(old_entries))

            if len(entries) > 0:
                entries.sort(key=lambda e: str(e.get('path', '')))

                record[KEY_LINKS_LEFT_OUT] = {'count': len(entries) + more, 'entries': entries[:LINKS_KEPT]}

                # (said, and listed in the answer, by the run that found them: a run that only carries what an
                # earlier one left out of a repository it did not read says nothing of that repository again)
                if path in links_out:
                    parts = record.get('cmeta_ref_parts', {})
                    links_left_out.append({'repo': parts.get('artifact_alias') or uid, 'repo_uid': uid, 'repo_path': path,
                                           'count': len(entries) + more, 'entries': entries[:LINKS_KEPT]})

        # (a repository whose own descriptor is such a link has no record: it is said above, as one that cannot be
        # reached, and listed in the answer)
        for path in unreachable:
            if path in links_out:
                links_left_out.append({'repo': path, 'repo_uid': '', 'repo_path': path, 'unreachable': True,
                                       'count': len(links_out[path]), 'entries': links_out[path][:LINKS_KEPT]})

        # The mark of the wall (KEY_INDEX_WALL): a full rebuild is behind the wall whole, and an incremental run
        # keeps the mark its index had - it gives none to an index that an engine from before the wall wrote, whose
        # other repositories it did not read
        if clean or (index_repos_before or {}).get(KEY_INDEX_WALL) == INDEX_WALL:
            index_repos[KEY_INDEX_WALL] = INDEX_WALL

        r = self._write_index_file(index_repo_file, index_repos, old=index_repos_before)
        if r['return']>0: return r

        time_end = time.monotonic()
        elapsed = time_end - time_start

        # (the closing lines: in a run without --verbose, only when its progress is shown - a run that ends now is
        # not the reason to show it)
        # (the number of artifacts in the index, as a full rebuild says it; an incremental run said the artifacts it read
        # plus every record of the index until 2026-12-14 - 32,002 in an index of 24,002 - and says the first apart now)
        progress.say('', final=True)
        if not clean and len(add_repo_paths)>0:
            progress.say(f'Artifacts indexed by this run: {artifact_num}', final=True)
        progress.say(f'Number of index artifacts: {artifact_num if clean else index_num}', final=True)
        progress.say(f'Indexing time: {elapsed:.2f} sec.', final=True)
        progress.say('='*40, final=True)

        # One UID in two folders: every case is said, once per run, with what to do about it, and the list is in
        # the answer. No error: the index is whole, and it is the same one for the same files at every run
        for d in duplicates:
            utils.common.console_line(self._two_folders_said(d), 'warning', logger=self.logger, con=con)

        # (a category that two repositories carry is said in its own words: it is used as it always was, and a
        # repository may carry a copy of one on purpose; a registered folder left out for its UID in its own too)
        of_repos = len([d for d in duplicates if d['category'] == 'repo'])

        if of_repos > 0:
            utils.common.console_line(f'{of_repos} registered folder{"" if of_repos == 1 else "s"} left out of the index: one UID names one '
                                      f'repository. The folder that comes first in {repos_config_path} is the repository - the home\'s own '
                                      f'and this engine\'s before every other - and nothing of the other folder is indexed. Give that one a '
                                      f'UID of its own in its {self.cfg["repo_meta_desc"]}, then "cx repo reindex <its folder>", or unplug it. '
                                      f'"cx repo duplicates" lists them',
                                      'warning', logger=self.logger, con=con)

        of_categories = of_repos + len([d for d in duplicates if d['category'] == 'category'])

        if of_categories > of_repos:
            utils.common.console_line(f'{of_categories - of_repos} categor{"y is" if of_categories - of_repos == 1 else "ies are"} carried by two repositories: the '
                                      f'commands of the copy in the repository that comes first in {repos_config_path} are the ones that run. '
                                      f'"cx repo duplicates" lists them and says whether the copies differ',
                                      'warning', logger=self.logger, con=con)

        if len(stood) > 0:
            utils.common.console_line(self._stood_said(stood), 'warning', logger=self.logger, con=con)

        if len(duplicates) > of_categories:
            utils.common.console_line(self._left_out_said(len(duplicates) - of_categories), 'warning', logger=self.logger, con=con)

        # A link that leaves its repository is not followed: what this run left out for that reason, one line per
        # repository (never silent: an artifact that is "not found" must be said somewhere), and the list in the
        # answer. No error: the index is whole without them
        for d in links_left_out:
            if not d.get('unreachable'):
                utils.common.console_line(self.links_left_out_line(d), 'warning', logger=self.logger, con=con)

        # A name that is not text: every case is said once more here, after the progress lines, with its file and
        # its cure, and the list is in the answer. No error: one line written by hand must not stop a home or a site
        for d in not_indexed:
            utils.common.console_line(d['why'], 'warning', logger=None, con=con)

        if len(not_indexed) > 0:
            utils.common.console_line(f'{len(not_indexed)} artifact(s) left out of the index: a name of theirs is not text (the lines above name '
                                      f'each file and what to write there). Everything else is indexed. After the cure, run '
                                      f'"cx repo reindex <repository>" for the repository of the file you changed',
                                      'warning', logger=self.logger, con=con)

        # The names (_settle_names) and the labels: what this run found changed, once per run and never per call -
        # a name that a file gives itself and that was not taken, a rename, the folders registered by their names
        # from this run on, an alias that two repositories carry; a label that is lower than the one the index held
        said = list(names['lines']) + lowered

        for kind, text in said:
            utils.common.console_line(text, kind, logger=self.logger, con=con)

        r = {'return':0, 'elapsed_time':elapsed, 'duplicates':duplicates, 'not_indexed':not_indexed, 'links_left_out':links_left_out,
             'names_changed':names['changed'], 'names_said':said}

        if len(stood) > 0:
            r['stood'] = stood

        return r


    ################################################################################
    def _find_artifacts(
        self,
        repo_meta,  # Repository metadata dictionary.
        repo_alias,  # Repository alias.
        repo_uid,  # Repository UID.
        category_meta,  # Category metadata dictionary.
        category_alias,  # Category alias.
        category_uid,  # Category UID.
        path_to_category,  # Path to category directory.
        con,  # If True, enable console output.
        conx,  # If True, enable extended console output.
        index_artifacts,  # Dictionary to populate with found artifacts (None for searching without indexing).
        artifact_num,  # Current artifact count.
        artifact_alias = None,  # Optional artifact alias to filter results (supports wildcards).
        artifact_uid = None,  # Optional artifact UID to filter results.
        leave_out_duplicates = False,  # When indexing: a folder whose UID is in the index already at another folder is left out and kept under KEY_INDEX_LEFT_OUT (False: it is an error).
        progress = None,  # The progress of the run of the index (_IndexProgress); None: one made of con and conx.
        wall = None,  # The folder of the repository, which no entry is followed out of through a link (`wall`); None: no wall.
    ):
        """
            Find and index artifacts in a category directory.

            A link is not followed out of the repository it is in (`utils.files.stays_in_repo`): the folder of
            the category's artifacts, a shard folder, the folder of an artifact or its meta file that is a link
            whose real place lies outside `wall` is left out and handed back in 'links_left_out'. The caller has
            asked about the folders above `path_to_category`.

            When indexing, the folders of the category are taken in the order of their names, so that the
            same files always give the same index. One UID names one artifact: with `leave_out_duplicates`,
            a folder whose UID is in `index_artifacts` already at another folder is left out of the index -
            the copy met first stays - and its record is kept in `index_artifacts[category]` under
            KEY_INDEX_LEFT_OUT, by UID. Without that word such a folder is the error it always was.

            Args:
                repo_meta: Repository metadata dictionary.
                repo_alias: Repository alias.
                repo_uid: Repository UID.
                category_meta: Category metadata dictionary.
                category_alias: Category alias.
                category_uid: Category UID.
                path_to_category: Path to category directory.
                con: If True, enable console output.
                conx: If True, enable extended console output.
                index_artifacts: Dictionary to populate with found artifacts (None for searching without indexing).
                artifact_num: Current artifact count.
                artifact_alias: Optional artifact alias to filter results (supports wildcards).
                artifact_uid: Optional artifact UID to filter results.
                leave_out_duplicates: When indexing, a folder whose UID is in the index already at another
                    folder is left out and kept under KEY_INDEX_LEFT_OUT (False: it is an error).
                progress: The progress of the run of the index that calls it (see _IndexProgress); None: the
                    lines and the bar are shown as `con` and `conx` say.
                wall: The folder of the repository (see `wall`); None: no wall.
            Returns:
                dict: Dictionary with 'return': 0, 'artifacts' list, 'artifact_num' and 'links_left_out' (the
                      entries left out as links that leave the repository: see `_link_left_out`) on success,
                      or 'return' > 0 and 'error' on failure.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        if progress is None:
            # (as before: the lines with conx, the bar with con and conx)
            progress = _IndexProgress(con=con and conx, verbose=conx)

        artifacts = []

        # The folders left out because a name in their meta file is not text (see _index): {'category', 'path',
        # 'file', 'why'} - said here, where each is met, and handed back as 'not_indexed'
        not_indexed = []

        category = category_alias

        # The entries left out because they are links that leave the repository (see `_link_left_out`)
        links_left_out = []

        if category_uid in repo_meta.get('sharding_slices', {}):
            sharding_slices = repo_meta['sharding_slices'][category_uid]
        else:
            sharding_slices = category_meta.get('sharding_slices')

        # (one lstat in the place of os.path.isdir: the folder of the artifacts of this category, never followed
        # out of the repository)
        kind = utils.files.kind_in_repo(wall, path_to_category)

        if kind == 'out':
            links_left_out.append(self._link_left_out(path_to_category, LINK_ARTIFACTS, category))

        if kind == 'dir':
            progress.say(f'    Processing category {category} ...')

            # (the folders of the artifacts come from a listing that looks at every entry: it tells a link for free)
            if index_artifacts is not None:
                # TBD sharding
                if sharding_slices is not None:
                    # Pass artifact_alias for smart shard pruning when not indexing
                    search_alias = artifact_alias if index_artifacts is None else None
                    artifact_dirs = _get_artifacts_from_sharded_path(path_to_category, sharding_slices, artifact_alias=search_alias,
                                                                     wall=wall, links=links_left_out, category=category)
                else:
                    artifact_dirs, links = utils.files.listdir_in_repo(wall, path_to_category)

                    for link in sorted(links):
                        links_left_out.append(self._link_left_out(os.path.join(path_to_category, link), LINK_ARTIFACT, category))

                # In the order of the names (the order of a listing is the file system's own): of two folders
                # with one UID the same one is indexed on every machine and at every run
                artifact_dirs = sorted(artifact_dirs)

                tmp_artifact_dirs = progress.steps(artifact_dirs, desc="      Indexing artifacts: ")

            else:
                # Filter artifact_dirs if searching without index
                tmp_artifact_dirs = []

                if artifact_alias is None or artifact_alias == '':
                    artifact_alias = '*'

                artifact_alias_lowercase = artifact_alias.lower()

                # (the links that leave the repository among the names asked for: left out, and said)
                links = []

                if '*' in artifact_alias or '?' in artifact_alias:
                    if sharding_slices is not None:
                        tmp_artifact_dirs = _get_artifacts_from_sharded_path(path_to_category, sharding_slices, artifact_alias=artifact_alias,
                                                                             wall=wall, links=links_left_out, category=category)
                    else:
                        # Only the folders the pattern names (case-insensitively, as the sharded search does)
                        names, links = utils.files.listdir_in_repo(wall, path_to_category)

                        tmp_artifact_dirs = [d for d in names if fnmatch.fnmatch(d.lower(), artifact_alias_lowercase)]
                        links = [os.path.join(path_to_category, d) for d in links if fnmatch.fnmatch(d.lower(), artifact_alias_lowercase)]

                else:
                    last_artifact_dirs_parent = None
                    path_to_category_with_shard = path_to_category

                    if sharding_slices is not None:
                        r = utils.files.apply_sharding_to_path(None, artifact_alias, sharding_slices)
                        if r['return']>0: return r

                        last_artifact_dirs = r['sharded_parts']
                        if len(last_artifact_dirs)>0:
                            last_artifact_dirs_parent = os.path.join(*(last_artifact_dirs[:-1]))
                            path_to_category_with_shard = os.path.join(path_to_category, last_artifact_dirs_parent)

                    if not utils.files.stays_in_repo(wall, path_to_category_with_shard, below=path_to_category):
                        # (a shard folder on the way to the alias is a link that leaves the repository)
                        links_left_out.append(self._link_left_out(path_to_category_with_shard, LINK_SHARD, category))

                    elif os.path.isdir(path_to_category_with_shard):
                        # Every folder that spells the alias (two spellings can coexist on a case-sensitive file system)
                        names, links = utils.files.listdir_in_repo(wall, path_to_category_with_shard)

                        for artifact_dir in names:
                            if artifact_dir.lower() == artifact_alias_lowercase:
                                tmp_dir = artifact_dir if last_artifact_dirs_parent is None else os.path.join(last_artifact_dirs_parent, artifact_dir)
                                tmp_artifact_dirs.append(tmp_dir)

                        links = [os.path.join(path_to_category_with_shard, d) for d in links if d.lower() == artifact_alias_lowercase]

                for link in sorted(links):
                    links_left_out.append(self._link_left_out(link, LINK_ARTIFACT, category))

                # (a long scan at a console shows its progress, as the index does: cx <category> reindex)
                tmp_artifact_dirs = progress.steps(list(tmp_artifact_dirs), desc="      Reading artifacts: ")

            for long_artifact in tmp_artifact_dirs:
                artifact = os.path.basename(long_artifact)

                path_to_artifact = os.path.join(path_to_category, long_artifact)

                tt1 = time.perf_counter()

                artifact_meta = {}

                # The meta file: _cmeta.yaml, else _cmeta.json - one lstat each, in the place of os.path.isfile; one
                # that is a link leaving the repository is not read (it is another file's content) and is said
                links = []
                artifact_meta_file = self._meta_file_in(wall, path_to_artifact, self.cfg['meta_filename_base'], links)

                for link in links:
                    links_left_out.append(self._link_left_out(link, LINK_META, category))

                if artifact_meta_file is not None:
                    r = utils.files.safe_read_file(artifact_meta_file, retry_if_not_found=3, fail_on_error=self.fail_on_error, logger=self.logger)
                    if r['return']==0:
                        artifact_meta = r['data']
                        # a protected repository (cmeta/protected.py): the index keeps the clear part of its
                        # meta alone, whatever keys the call that reindexes holds
                        if isinstance(artifact_meta, dict):
                            from . import protected as _pr
                            if _pr.rows() and _pr.row_of(path_to_artifact) is not None:
                                artifact_meta = _pr.clear_meta(artifact_meta)
                    else:
                        # ... and where the sealed whole does not open for that call - a key handed under the
                        # repository's UID that is not its key -, the clear part is read as it lies on the disk:
                        # no artifact is left out of the index for the key of who runs it
                        from . import protected as _pr
                        clear = _pr.clear_meta_on_disk(artifact_meta_file)
                        if isinstance(clear, dict):
                            artifact_meta = clear

                tt2 = time.perf_counter()

                if artifact_meta:
                    # A name that is not text - a UID written without quotes that YAML or JSON read as a number, above
                    # all - is never turned back into a name: this one folder is left out, said with its file and
                    # the cure, and the scan goes on (it ended in a Python error that named no file until 2026-12-10)
                    if not isinstance(artifact_meta, dict):
                        why = f'{artifact_meta_file} holds no keys (it is not a mapping)'
                    else:
                        why = utils.names.name_not_text(artifact_meta.get('artifact'), 'artifact', artifact_meta_file)
                        if why is None:
                            why = utils.names.name_not_text(artifact_meta.get('category'), 'category', artifact_meta_file)

                    if why is not None:
                        why += ' - the artifact is left out'
                        utils.common.console_line(why, 'warning', logger=self.logger, con=con)
                        not_indexed.append({'category': category, 'path': path_to_artifact, 'file': artifact_meta_file, 'why': why})
                        continue

                    if index_artifacts is None:
                        # A meta without a category (or with one that does not parse) is not an artifact of this category
                        if 'category' not in artifact_meta:
                            _index_warning(f"{artifact} doesn't have 'category' key in {path_to_artifact}", blank=True)
                            self.logger.error (f"           Warning: {artifact} doesn't have proper 'category' key in {path_to_artifact}")
                            continue

                        r = utils.names.parse_cmeta_name(artifact_meta['category'])
                        if r['return']>0: return r

                        cmeta_category_name_parts = r['name']

                        # The category's UID decides; a category named without its UID is not read as this one
                        if cmeta_category_name_parts.get('uid') is None:
                            _index_warning(f"{artifact} has no category UID in its 'category' key in {path_to_artifact}", blank=True)
                            self.logger.error (f"           Warning: {artifact} has no category UID in its 'category' key in {path_to_artifact}")
                            continue

                        # (the alias an artifact's _cmeta says is not compared: a category renamed by hand keeps its
                        # UID, and its artifacts still say the old alias - until 2026-12-14 such an artifact, moved
                        # to another repository, was not found by `<category> reindex <UID>`)
                        if cmeta_category_name_parts['uid'] != category_uid:
                            continue

                    if 'artifact' not in artifact_meta:
                        _index_warning(f"{artifact} doesn't have 'artifact' key in {path_to_artifact}", blank=True)
                        self.logger.error (f"           Warning: {artifact} doesn't have proper 'artifact' key in {path_to_artifact}")

                        # TBD - better handling?
                        continue

                    artifact_name = artifact_meta['artifact']

                    r = utils.names.parse_cmeta_name(artifact_name)
                    if r['return']>0: return r
                    cmeta_name_parts = r['name']

                    uid = cmeta_name_parts.get('uid')
                    if uid is None or not utils.names.is_valid_cmeta_uid(uid):
                        _index_warning(f"{artifact} doesn't have proper {uid}", blank=True)
                        self.logger.error (f"           Warning: {artifact} doesn't have proper {uid}")

                        # TBD - better handling?
                        continue

                    if artifact_uid is not None and artifact_uid != uid:
                        continue

                    alias = artifact
                    lowercase_alias = alias.lower()

                    entry = {'path':path_to_artifact, 'cmeta':artifact_meta}

                    cmeta_ref_parts = {'artifact_uid':uid, 'category_uid':category_uid, 'repo_uid':repo_uid}
                    if alias is not None and alias != "": 
                        cmeta_ref_parts['artifact_alias'] = alias
                        if alias != alias.lower():
                            cmeta_ref_parts['artifact_alias_lowercase'] = alias.lower()
                    if category_alias is not None and category_alias!="": 
                        cmeta_ref_parts['category_alias'] = category_alias
                    if repo_alias is not None and repo_alias!="": 
                        cmeta_ref_parts['repo_alias'] = repo_alias
                    entry['cmeta_ref_parts'] = cmeta_ref_parts

                    if sharding_slices:
                        entry['sharding_slices_num'] = len(sharding_slices)

                    if index_artifacts is None:
                        artifacts.append(entry)

                    else:
                        artifact_num += 1

                        if category not in index_artifacts:
                            index_artifacts[category] = {self.KEY_INDEX_UIDS:{}, self.KEY_INDEX_LOWERCASE_ALIASES:{}}

                        uids = index_artifacts[category][self.KEY_INDEX_UIDS]
                        aliases_lower_case = index_artifacts[category][self.KEY_INDEX_LOWERCASE_ALIASES]

                        if uid in uids:
                            xpath = uids[uid]['path']
                            if xpath != path_to_artifact:
                                if not leave_out_duplicates:
                                    return {'return':1, 'error': f'ambiguity -  artifact "{artifact}" with the same UID "{uid}" and path "{path_to_artifact}" alredy exists in the index in path "{xpath}"- please fix it!'}

                                # One UID in two folders: the copy met first stays (the repositories are scanned in
                                # the order of repos.json, the folders of a category in the order of their names),
                                # this one is left out with its alias and kept beside the records. It stopped a
                                # full reindex at the first such folder, one per run, until 2026-11-28
                                left_out = index_artifacts[category].setdefault(self.KEY_INDEX_LEFT_OUT, {}).setdefault(uid, [])

                                if not any(x['path'] == path_to_artifact for x in left_out):
                                    left_out.append(entry)

                                artifact_num -= 1
                                continue

                        else:
                            uids[uid] = entry

                        if alias is not None and alias != '':
                            alias_lower_case = alias.lower()
                            if alias_lower_case not in aliases_lower_case:
                                aliases_lower_case[alias_lower_case] = []
                            name_uids = aliases_lower_case[alias_lower_case]
                            if uid not in name_uids:
                                name_uids.append(uid)

                            if len(name_uids)>1:
                                _index_warning(f'Conflict for {category_alias}:{alias} - multiple UIDs: "{name_uids} ..."', blank=True)

                tt3 = time.perf_counter()

#                print (f'  time1 = {tt2-tt1:.4f} ; time2 = {tt3-tt2:.4f}')

        return {'return':0, 'artifact_num': artifact_num, 'artifacts': artifacts, 'not_indexed': not_indexed,
                'links_left_out': links_left_out}

################################################################################
_SUBDIR_SAID = set()             # (the folders whose word `subdir` was said to be no text - once a process)

def _get_full_path(
    path,  # Base repository path
    repo_meta,  # Repository metadata dictionary
):
    """
        Get path with prefix if specified in repo metadata

        Args:
            path: Base repository path
            repo_meta: Repository metadata dictionary
        Returns:
            str: Path with prefix applied if exists, otherwise original path

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    full_path = path
    
    word = repo_meta.get('subdir')

    if word is not None:
        # (ONE reading of the word, for the index here and for what decides whether a protected repository opens:
        # protected.subdir_word)
        from . import protected as _pr

        subdir = _pr.subdir_word(word)

        if not isinstance(word, str):
            # (a word that is no text - a number, a yes or a no that a hand or a reader of the file left there: it
            # is the name that it is written as, never "no subfolder", and it is said, once for a folder)
            if (path, subdir) not in _SUBDIR_SAID:
                _SUBDIR_SAID.add((path, subdir))
                print(f'cMeta warning: the word "subdir" of the repository in {path} is no text ({subdir}): it is read '
                      f'as the folder of that name, and nothing of the repository is read where no such folder is '
                      f'there - write the name as a text, or take the word out (cx repo unplug and cx repo plug of '
                      f'the folder make a line of the home\'s list without it)', flush=True)

        if subdir != '':
            full_path = os.path.join(path, subdir)
    
    return full_path

################################################################################
def _get_artifacts_from_sharded_path(
    base_path,  # Base path to search
    slices,  # List of slice lengths (e.g. [2] or [3,2])
    artifact_alias = None,  # Optional alias to filter (supports wildcards)
    wall = None,  # The folder of the repository, which no folder is followed out of through a link (Repos.wall); None: no wall.
    links = None,  # Collects the folders left out as links that leave the repository (Repos._link_left_out), when given.
    category = None,  # The category, for those entries.
):
    """
        Get list of artifact directories from sharded path structure.

        Args:
            base_path: Base path to search
            slices: List of slice lengths (e.g. [2] or [3,2])
            artifact_alias: Optional alias to filter (supports wildcards)
            wall: The folder of the repository: a shard folder or the folder of an artifact that is a link
                leaving it is not followed (utils.files.kind_in_repo); None: no wall.
            links: Collects those folders, when given.
            category: The category, for those entries.
        Returns:
            list: List of relative paths to artifact directories

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    if not os.path.isdir(base_path):
        return []
    
    # Normalize artifact_alias for case-insensitive matching
    artifact_alias_lowercase = None
    use_wildcard = False
    if artifact_alias is not None:
        artifact_alias_lowercase = artifact_alias.lower()
        use_wildcard = '*' in artifact_alias or '?' in artifact_alias
    
    # Calculate total depth from slices
    total_depth = sum(slices)
    
    def _recursive_traverse(
        current_path,  # Current directory path
        current_depth,  # Current depth in the shard structure
        rel_path_parts,  # List of path components for building relative path
    ):
        """
            Recursively traverse sharded structure and collect matching artifacts.

            Args:
                current_path: Current directory path
                current_depth: Current depth in the shard structure
                rel_path_parts: List of path components for building relative path
            Returns:
                list: Matched artifact paths

            Raises:
                Exception: Propagated runtime errors, if any.
        """
        matches = []
        
        try:
            with os.scandir(current_path) as listing:
                entries = list(listing)
        except (OSError, PermissionError):
            return matches

        # At target depth - check for matching artifact directories
        if current_depth == total_depth:
            for entry in entries:
                dirname = entry.name
                final_name = dirname.lower()

                # Filter by artifact_alias if provided
                if artifact_alias_lowercase is not None:
                    if use_wildcard:
                        if not fnmatch.fnmatch(final_name, artifact_alias_lowercase):
                            continue
                    else:
                        if final_name != artifact_alias_lowercase:
                            continue

                # (a folder, never followed out of the repository: what the listing gave says it, no stat)
                dir_path = os.path.join(current_path, dirname)
                kind = utils.files.kind_in_repo(wall, dir_path, entry = entry)

                if kind == 'out' and links is not None:
                    links.append(Repos._link_left_out(dir_path, LINK_ARTIFACT, category))

                if kind != 'dir':
                    continue

                # Build relative path
                artifact_path = os.path.join(*(rel_path_parts + [dirname]))
                matches.append(artifact_path)
        
        # Not at target depth yet - continue traversing
        elif current_depth < total_depth:
            for entry in entries:
                dirname = entry.name
                dir_path = os.path.join(current_path, dirname)
                kind = utils.files.kind_in_repo(wall, dir_path, entry = entry)

                if kind == 'out' and links is not None:
                    links.append(Repos._link_left_out(dir_path, LINK_SHARD, category))

                if kind == 'dir':
                    # Recursively traverse subdirectory
                    matches.extend(_recursive_traverse(
                        dir_path,
                        current_depth + len(dirname),
                        rel_path_parts + [dirname]
                    ))
        
        return matches
    
    # Start recursive traversal from base_path
    return _recursive_traverse(base_path, 0, [])
