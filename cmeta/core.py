"""
СMeta core class and functions

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import json
import logging
import os
import sys
import time
import inspect
import functools

from typing import Dict, Any, List, Optional
from pathlib import Path

from . import config
from . import utils
from .repos import Repos
from .packages import Packages
from .version import __version__

control_params_desc = config.params_desc + config.params_command2_desc + config.params_command_desc + config.params_init_desc

from .repos import SCOPE_KEYS

# the calls that manage the home run "now": the date of a run is not handed to them (cmeta/protected.py)
_pr_NOW = frozenset(['config', 'repo', 'cache', 'category', 'protection', 'protection.key', 'tmp', 'log', 'index'])


def _run_date():
    from . import protected as _pr
    return _pr.as_at()


@functools.lru_cache(maxsize=512)
def _names_as_at(func):
    try:
        # (the annotations are not worked out: one that names nothing defined at run time must not stop the call)
        return 'as_at' in inspect.signature(func, **utils.cli._SIGNATURE_ARGS).parameters
    except (TypeError, ValueError):
        return False


@functools.lru_cache(maxsize=512)
def _names_known_at(func):
    try:
        return 'known_at' in inspect.signature(func, **utils.cli._SIGNATURE_ARGS).parameters
    except (TypeError, ValueError):
        return False


@functools.lru_cache(maxsize=512)
def _has_any_word(func):
    try:
        # (asked of the function that is CALLED: behind functools.wraps the wrapper answers for itself)
        return any(p.kind is inspect.Parameter.VAR_KEYWORD
                   for p in inspect.signature(func, follow_wrapped=False, **utils.cli._SIGNATURE_ARGS).parameters.values())
    except (TypeError, ValueError):
        return False


def _run_known():
    from . import protected as _pr
    return _pr.run_known()


def _keys_as_text(data):
    from . import protected as _pr
    return _pr.keys_as_text(data)


def _set_handed(value):
    """Says, for the command about to run in this thread, whether its `as_at` is the date of the run handed on by the
    engine (True) or a word of its caller -> what was said before, to put back."""
    from . import protected as _pr
    return _pr.set_handed(value)


_before_first = {}                                      # the categories whose first code version is later than the date of a run: said once per process


def _takes_as_at(func):
    """Whether a command function names a parameter as_at (kept for the last 512 functions asked)."""
    try:
        return _names_as_at(getattr(func, '__func__', func))
    except TypeError:
        return False       # (a callable that cannot be kept: it has no signature to read either)


def _takes_known_at(func):
    """Whether a command function names a parameter known_at (kept for the last 512 functions asked)."""
    try:
        return _names_known_at(getattr(func, '__func__', func))
    except TypeError:
        return False


def _takes_any_word(func):
    """Whether a command function takes any word (**kwargs) (kept for the last 512 functions asked)."""
    try:
        return _has_any_word(getattr(func, '__func__', func))
    except TypeError:
        return False


def _typed_date():
    from . import protected as _pr
    return _pr.typed_here()


def _word_back(words, word):
    """The word `as_at` of the outermost call put back among `words` at the place where its caller wrote it: before
    the first of the words that followed it in the request and that is still among them (the context that the engine
    adds counts as one that followed) - else at their end."""
    from . import protected as _pr
    at = next((name for name in _pr.typed_after() if name in words), None)
    if at is None:
        words['as_at'] = word
        return
    rest = list(words.items())
    words.clear()
    for name, value in rest:
        if name == at:
            words['as_at'] = word
        words[name] = value

class CMeta:
    """A common meta system to manage and reuse common artifacts and their automations."""
    
    ###################################################################################################
    def __init__(
        self,
        home: Optional[str] = None,  # Path to cMeta home directory.
        debug: Optional[bool] = None,  # If True, sets log_level to "DEBUG" (overrides log_level parameter).
        fail_on_error: Optional[bool] = None,  # If True, raise error instead of returning dictionary with error
        log_level: Optional[str] = None,  # Logging level as string (case-insensitive).
        log_file: Optional[str] = None,  # Path to log file. If provided and not empty, logs will be written to this file.
        log_format: Optional[str] = None,  # Logging format string.
        pause_if_error: Optional[bool] = None,  # If True, pause before exiting after errors.
        package_allow_install: Optional[bool] = True,  # If True, allow automatic Python package installation.
        package_timeout: Optional[float] = None,  # Default timeout for package installation and checks, in seconds.
        print_host_info: Optional[bool] = False,  # A stamped memory line on the console for top-level access calls: True = at most one a minute per process (or when its memory moves), a number = that interval in seconds, 0 = every top-level call.
    ):

        """
            Initialize CMeta with repositories

            Args:
                home (Optional[str]): Path to cMeta home directory.
                debug (Optional[bool]): If True, sets log_level to "DEBUG" (overrides log_level parameter).
                fail_on_error (Optional[bool]): If True, raise error instead of returning dictionary with error
                log_level (Optional[str]): Logging level as string (case-insensitive).
                log_file (Optional[str]): Path to log file. If provided and not empty, logs will be written to this file.
                log_format (Optional[str]): Logging format string.
                pause_if_error (Optional[bool]): If True, pause before exiting after errors.
                package_allow_install (Optional[bool]): If True, allow automatic Python package installation.
                package_timeout (Optional[float]): Default timeout for package installation and checks, in seconds.
                print_host_info (Optional[bool]): If True, print host system information during access calls.
            Returns:
                None: This is a constructor that initializes the CMeta instance.

            Raises:
                FileExistsError: If there's a race condition when creating the home directory.
                OSError: If there's an error creating the home directory due to permissions or other OS-level issues.
                PermissionError: If the process lacks permissions to create the home directory.
                Exception: For any other unexpected errors during directory creation or initialization.
        """

        ###################################################################################################
        # Initialize logging
        self.config = config
        self.cfg = self.config.cfg
        cfg = self.cfg

        self.__version__ = __version__

        r = config.check_init_vars_from_env()
        if r['return'] > 0: 
            raise Exception(f"cMeta init failed: {r['error']}")

        cmeta_init = r['init']

        # Setup logger and vars from environment if not explicitly set
        cmeta_init_forced = {}

        if home is not None: cmeta_init_forced['home'] = home
        if debug is not None: cmeta_init_forced['debug'] = debug
        if fail_on_error is not None: cmeta_init_forced['fail_on_error'] = fail_on_error
        if log_level is not None: cmeta_init_forced['log_level'] = log_level
        if log_file is not None: cmeta_init_forced['log_file'] = log_file
        if log_format is not None: cmeta_init_forced['log_format'] = log_format
        if pause_if_error is not None: cmeta_init_forced['pause_if_error'] = pause_if_error

        r = self.config.update_init_and_setup_logger(__name__, cmeta_init, cmeta_init_forced)
        if r['return'] > 0: 
            raise Exception(f"cMeta init failed: {r['error']}")

        self.logger = r['logger']
        init = r['init']

        self.debug = init['debug']
        self.fail_on_error = init['fail_on_error']
        self.pause_if_error = init.get('pause_if_error', False)

        self.logger.debug("Initializing CMeta class ...")

        self.home_path = Path(init['home'])
        self.repos_path = self.home_path / cfg["repos_dir"]
        self.repos_config_path = self.home_path / cfg["repos_config_filename"]
        self.index_path = self.home_path / cfg["index_dir"]
        
        self.path = os.path.dirname(__file__)

        paths_list = _list_paths(self)
        for log_path in paths_list:
            self.logger.info(log_path)

        self._error = utils.common._error
        self.check_params = utils.common.check_params

        self.module_cache = {}

        # Some debug functions
        self.j = utils.common.safe_print_json
        self.jj = utils.common.safe_print_json_with_enter
        self.jv = utils.common.print_module_vars
        self.js = utils.common.safe_print_json_to_str
        self.q = utils.files.quote_path
        self.qq = utils.files.quote_path2
        self.utils = utils


        self.print_host_info = print_host_info

        #################################################################################
        # Create directory if it doesn't exist (thread/process safe)
        for path in [self.home_path]: #, self.repos_path, self.index_path]:
            try:
                path.mkdir(parents=True, exist_ok=True)
            except FileExistsError:
                # Another process created it, that's fine
                pass
            except Exception as e:
                self.logger.error(f"Error creating home directory: {e}")
                raise

        #################################################################################
        # On a Mac: Python's OpenSSL verifies servers against Apple's old copy of a list of roots, not against what
        # the system trusts. Before any request, cMeta gives its Python - and every process it starts - a file of the
        # roots macOS trusts, made in the home from the system's own keychains (utils.net.use_macos_trusted_roots).
        # Elsewhere, or when the person set SSL_CERT_FILE / SSL_CERT_DIR or CMETA_SYSTEM_ROOTS=off, nothing changes.
        try:
            self.tls_roots = utils.net.use_macos_trusted_roots(self.home_path,
                                                               switch=os.environ.get(cfg['env_var_system_roots']),
                                                               logger=self.logger)
        except Exception as e:
            self.logger.info(f'the roots macOS trusts were not used: {e}')
            self.tls_roots = {'return': 0, 'used': False, 'path': None, 'made': False,
                              'text': f"Python's own - the roots macOS trusts were not used: {e}"}

        #################################################################################
        # Initialize package manager
        self.packages = Packages(
            cfg=self.cfg,
            logger=self.logger,
            fail_on_error=self.fail_on_error,
            allow_install=package_allow_install,
            timeout=package_timeout,
            add_install_args=os.environ.get(cfg['env_var_pip_install_args']), 
        )

        #################################################################################
        # Initialize repositories manager
        self.repos = Repos(
            cfg=self.cfg,
            home_path=self.repos_path,
            index_path=self.index_path,
            repos_config_path=self.repos_config_path,
            logger=self.logger,
            fail_on_error=self.fail_on_error,
            match_version_func=self.packages.match_version
        )

        # The setting duplicate_uids (an artifact whose UID is in two folders, at a lookup: see Repos.find_in_index),
        # read when such a UID is met first
        self.repos.duplicate_uids_reader = self._duplicate_uids_setting

        # What this machine remembers of protected repositories, for a lookup that meets one UID in two folders
        # (Repos.pair_counts): read through THIS engine object - the one of the lookup that asks
        self.repos.machine_memory_reader = self._machine_memory_for_a_lookup

    ###################################################################################################
    def _machine_memory_for_a_lookup(
        self,
    ):
        """
            What this machine remembers of protected repositories (cmeta/protected.py: memory_now), read through
            this engine object, whatever the scope of its call hides and with nothing of that call set aside; None
            when it cannot be read.
        """
        from . import protected as _pr

        return _pr.memory_now(self)

    ###################################################################################################
    def _duplicate_uids_setting(
        self,
    ):
        """
            The setting duplicate_uids: the environment variable CMETA_DUPLICATE_UIDS when it is set, else the key
            duplicate_uids of the config default (never created by this read), else '' (warn).
        """
        value = os.environ.get(self.cfg['env_var_duplicate_uids'], '').strip()
        if value != '':
            return value

        try:
            r = self.access({'category': 'config,' + self.cfg['category_config_uid'], 'command': 'read', 'arg1': 'default',
                             'con': False, 'quiet': True})
        except Exception:
            return ''

        if r.get('return', 1) > 0:
            return ''

        return str((r.get('config_cmeta') or {}).get('duplicate_uids') or '')

    ###################################################################################################
    def _new_home_notice(
        self,
        con: bool = False,  # If True, the line goes to the console (stdout); it is logged in any case.
    ):
        """
            One line when cMeta sets up a new home: the folder and what chose it (`config.home_choice`).

            Nothing changes in how the home is chosen. The line is for whoever expects the home somewhere
            else: inside a virtual or conda environment it is `<environment>/CMETA`, not `~/CMETA`.

            Args:
                con (bool): If True, print the line ("cMeta info: ...", on the standard output).
        """
        choice = config.home_choice(self.home_path)

        chosen = 'the default' if choice['source'] == 'default' else f'chosen by {choice["text"]}'
        message = f'a new cMeta home is set up in {self.home_path} ({chosen}); '

        if choice['source'] != self.cfg['env_var_home']:
            message += f'set {self.cfg["env_var_home"]} to keep the home elsewhere, '

        message += '"cx --version" shows the home in use'

        utils.common.console_line(message, 'info', logger=self.logger, con=con)

    ###################################################################################################
    def error(
        self,
        error_msg,  # Error message text.
        return_code = 1,  # Numeric return code.
        exception = None,  # Exception object associated with the error.
        fail16 = False,  # If True, treat return code 16 as a fatal error.
        fail_on_error = None,  # If True, raise exceptions instead of returning error dictionaries.
        extra = {},
    ):
        """
            Create or raise a cMeta error using framework-level defaults.

            Args:
                error_msg: Error message text.
                return_code: Numeric return code.
                exception: Exception object associated with the error.
                fail16: If True, treat return code 16 as a fatal error.
                fail_on_error: If True, raise exceptions instead of returning error dictionaries.
                extra (dict): Additional fields to include in the returned error dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        if not fail_on_error: 
            fail_on_error = self.fail_on_error

        return utils.common._error(error_msg, return_code, exception, fail_on_error=fail_on_error, fail_on_16 = fail16, extra = extra)

    ###################################################################################################
    def catch_error(
        self,
        r,  # cMeta access return dict
        fail16 = False,  # If True, treat return code 16 as a fatal error.
    ):
        """
            Catches error and creates return dictionary or raise exception based on fail_on_error flag.

            Args:
                r: cMeta access return dict
                fail16: If True, treat return code 16 as a fatal error.
            Returns:
                dict: Dictionary with 'return' and 'error' keys.

            Raises:
                Exception: If fail_on_error is True and return_code != 16.

            Example:
                if self.cm.catch_error(r): return r
        """

        ret = r['return']

        if r.get('return',0)>0:
            rr = self._error(r.get('error'), ret, exception = None, fail_on_error = self.fail_on_error, fail_on_16 = fail16)

            r['error'] = rr['error']
        
        return ret != 0 and (ret !=16 or fail16)

    ###################################################################################################
    def catch_error_and_halt(
        self,
        r,  # cMeta return dictionary.
        fail16 = False,  # If True, treat return code 16 as a fatal error.
    ):
        """
            Raise or print an error and terminate execution when needed.

            Args:
                r (dict): cMeta return dictionary.
                fail16 (bool): If True, treat return code 16 as a fatal error.
            Returns:
                dict: Original input dictionary.

            Raises:
                Exception: Propagated runtime errors, if any.
        """
        if self.catch_error(r, fail16):
            self.halt(r)
        return r


    ############################################################
    def halt(
        self,
        r,  # output from CM function with "return" and "error"
    ):
        """
            If r['return']>0: print error and halt

            Args:
                r (dict): output from CM function with "return" and "error"
            Returns:
               (dict): r

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        import sys

        if r['return']>0:
            error_text = self.cfg['con_error_prefix'] + r['error'] + '!'

            sys.stderr.write('\n' + error_text)

        sys.exit(r['return'])

    ############################################################
    def dump(
        self,
        filename,  # File name or path string.
        meta,  # Metadata dictionary to persist.
        wait = False,  # If True, wait for interactive confirmation after writing data.
    ):
        """
            Write metadata to a file and optionally wait for user confirmation.

            Args:
                filename: File name or path string.
                meta: Metadata dictionary to persist.
                wait: If True, wait for interactive confirmation after writing data.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        r = utils.files.write_file(filename, meta)
        if self.catch_error(r): return r

        if wait:
            print ('')
            print (f'Data was dumped to "{filename}"')
            print ('')
            input ('Press Enter to continue:')

        return r



    ###################################################################################################
    def outdated(
        self,
        path, 
        meta
    ):
        """Print a warning when a category API version is outdated.

        Args:
            path: Path to the category API being loaded.
            meta (dict): Category metadata, optionally containing ``last_api_version``.

        Returns:
            dict: A successful cMeta return dictionary.
        """

        msg = f'WARNING: API version 1 is outdated in {path}.'

        last_api_ver = meta.get('last_api_version')
        if last_api_ver:
            msg += f' The last one is {last_api_ver}.'

        print ('*'*80)
        print (msg)

        return {'return':0}

    ###################################################################################################
    def _before_first_version(
        self,
        category_artifact,  # The category whose code is chosen by the date of the run.
        date,  # The date of the run (YYYYMMDD).
        version,  # The version that runs.
    ):
        """
            One warning line on the standard output, once per process and category: the date of the run is before
            the first day of every code version that the category declares (`api_versions` of its _cmeta, each with
            `from`), and its first one listed runs. Nothing is said for a category that declares no first day. The
            answer of the command is not touched.
        """
        versions = category_artifact['cmeta'].get('api_versions') or []
        days = [str(v['from']) for v in versions if isinstance(v, dict) and v.get('from')]
        if not days:
            return

        parts = category_artifact.get('cmeta_ref_parts') or {}
        mine = object()
        if _before_first.setdefault(parts.get('artifact_uid') or category_artifact.get('path'), mine) is not mine:
            return

        utils.common.console_line(f'the category {parts.get("artifact_alias") or parts.get("artifact_uid")} has no code version in force on '
                                  f'{date}: its first one holds from {min(days)} - version {version} runs'
                                  + (' (the first one that it lists)' if isinstance(versions[0], dict) else ''), 'warning', logger=self.logger)

    ###################################################################################################
    def own_artifact(
        self,
        category,  # The category of the artifact: alias,UID.
        alias,  # Its alias.
        tags = None,  # The tags it gets when it is made.
        meta = None,  # The meta it gets when it is made.
        create = True,  # Make it when the home's own repository has none.
    ):
        """
            An artifact a module keeps for this machine alone - its cache, its state, its trash - in the home's
            own repository (`Repos.own_repo`): found there by its alias, made there when it is missing. The scope
            of the call that asks is set aside: a reader's scope hides the machine's own repository, and the
            module reads and writes its own files there, never what the reader asked for.

            An artifact of that alias in ANY other repository is never taken, whatever the scope shows. A
            repository whose content somebody else writes can bring one, and a lookup by the alias alone took it
            where the home had none yet, or where the scope of the call showed that repository and not the
            home's own - the module then read another's files as its own cache (2026-12-15). They are listed in
            `look_alikes` for the module to say: such an artifact is an accident or an attack.

            Args:
                category (str): The category, alias,UID.
                alias (str): The alias of the artifact.
                tags (list | None): Its tags, when it is made.
                meta (dict | None): Its meta, when it is made.
                create (bool): Make it when it is missing.

            Returns:
                dict: {'return': 0, 'artifact': its record, 'path': its folder, 'created': bool,
                       'look_alikes': [{'repo', 'repo_uid', 'path'}]} - or 'return' > 0 and 'error' (16: the
                       home's own repository has none and `create` is off; `look_alikes` is there too).
        """
        repos = self.repos
        saved = repos.suspend_scope()

        try:
            own = {}

            def look():
                r = self.access({'category': category, 'command': 'find', 'arg1': alias, 'con': False})
                if r['return']>0 and r['return']!=16: return r, [], []

                # (after the first call: a home that was never used has its index now)
                own.update(repos.own_repo() or {})
                if not own:
                    return {'return':1, 'error':'the home\'s own repository (its folder "local") is not in the index'}, [], []

                named = [a for a in r.get('artifacts') or []
                         if str((a.get('cmeta_ref_parts') or {}).get('artifact_alias') or '').lower() == str(alias).lower()]

                return None, [a for a in named if repos.in_own_repo(a, own)], [a for a in named if not repos.in_own_repo(a, own)]

            error, mine, others = look()
            if error is not None: return error

            created = False

            def alikes():
                return [{'repo': (a.get('cmeta_ref_parts') or {}).get('repo_alias') or (a.get('cmeta_ref_parts') or {}).get('repo_uid', ''),
                         'repo_uid': (a.get('cmeta_ref_parts') or {}).get('repo_uid', ''), 'path': a.get('path', '')} for a in others]

            if len(mine) == 0:
                if not create:
                    return {'return':16, 'error':f'the home\'s own repository holds no "{alias}" of the category {category}',
                            'look_alikes': alikes()}

                request = {'category': category, 'command': 'create', 'arg1': f'{own["alias"]},{own["uid"]}:{alias}', 'con': False}
                if tags: request['tags'] = list(tags)
                if meta: request['meta'] = dict(meta)

                rc = self.access(request)

                # (made by another process at the same moment: it is there now)
                error, mine, others = look()
                if error is not None: return error

                if len(mine) == 0:
                    return rc if rc['return']>0 else {'return':1, 'error':f'"{alias}" was not made in the home\'s own repository'}

                created = rc['return'] == 0

            artifact = mine[0]

            return {'return':0, 'artifact': artifact, 'path': artifact.get('path', ''), 'created': created, 'look_alikes': alikes()}

        finally:
            repos.pop_scope(saved)

    ###################################################################################################
    def _config_call(
        self,
        request,  # The request of a call.
    ):
        """Whether a request is a call into the engine's config category (by its alias or its UID)."""
        category = request.get('category') if isinstance(request, dict) else None
        if not isinstance(category, str):
            return False

        alias, uid = utils.names.split_cmeta_name(category)
        alias = alias.lower()
        config_uid = self.cfg['category_config_uid']

        return uid == config_uid if uid else alias in ('config', config_uid)

    def access(
        self,
        request: Dict[str, Any],  # Dictionary containing the request data
    ) -> Dict[str, Any]:
        """
            Access common meta framework in a unified way

            Args:
                request (Dict[str, Any]): Dictionary containing the request data. The control keys of the scope
                    narrow this call and every call it makes, until it returns - a server applies them per
                    request, for what a signed-in person may see and do:
                    `hide_repos` (aliases, UIDs or patterns of repositories, comma-separated or a list): the
                    artifacts of those repositories are not found, listed or read (the repositories stay
                    registered; only their contents are hidden);
                    `clearance` (public, general, confidential, highly-confidential; personal - the server
                    owner's - reads everything): the repositories labelled
                    above it (sensitivity in their _cmr.yaml; none = public, or `default_sensitivity`) and the
                    artifacts labelled above it themselves (sensitivity in their _cmeta) are hidden the same way -
                    a nested call never widens it;
                    `allow_repos`: repositories read whatever their label (a named grant);
                    `write_repos`: the only repositories the call may write into (create, update, delete, move;
                    'none' = no write at all) - a hidden repository is never written into.
                    The scope applies to what a call asks for. The machine's settings are read and kept by the
                    code that serves it: a call into the config category that carries none of these keys itself
                    (made by the code of a category or of a page, never the request a server forwards for a
                    person) runs with the scope set aside, where a clearance or a write scope holds.
                    The scope is per call on this CMeta object: a process that serves several callers at once
                    gives each its own CMeta (the workers of CMetaAsync have one each). Threads that work for ONE
                    call through one CMeta share its scope, and what sets it aside for a moment (a call into the
                    config category, as above) sets it aside for all of them (cmeta/protected.py, carry): such
                    threads call the engine one at a time, or have a CMeta each.
            Returns:
                Dictionary with {"return": 0, ...} for success or {"return": >0, "error": "error text"} for errors

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        # The keys of a call and the date of a run (cmeta/protected.py): taken here, before anything else sees the
        # request - the keys never reach a log, ctx, --repro or an error
        from . import protected as _pr
        home = _pr.home_of(self)
        keys_set = date_set = known_set = False
        saved_moment = None
        if not isinstance(request, dict) and hasattr(request, 'keys'):
            # A request that is no dictionary and holds its words as one does - a mapping of another kind
            # (collections.UserDict, a ChainMap, a mapping proxy, a class of its own), or any class that has
            # keys() - is read as a dictionary from here on: the word of the keys, the date word (below) and the
            # scope of the call (hide_repos, clearance, allow_repos, write_repos, default_sensitivity:
            # _access_scoped) are taken out of a dictionary alone. The word of the keys must never reach a command
            # as an ordinary word, and a call that names a scope must never run without it. A request that has
            # keys() and cannot be read as a dictionary raises here, before anything is set - as a request that is
            # no mapping at all does further down.
            request = dict(request)
        if not isinstance(request, dict):
            # A request is a dictionary (or a mapping, read as one just above). Anything else - a list, a text, None,
            # an object that has no keys() and still answers what a command asks of it - is refused here with one
            # clear error, before any word of it is read: such a request would run without the scope and the keys
            # that it names, which are taken out of a dictionary alone. (Before, each kind failed further down with
            # an error of its own, or ran.)
            return {'return': 1, 'error': 'a request to cMeta is a dictionary - this one is %s: nothing was done'
                                          % ('None' if request is None else 'of the type %s, with no keys()' % type(request).__name__)}
        if isinstance(request, dict):
            # The date word of the outermost call is READ first - a word of a request is one of its keys - and its
            # place among the words is worked out: what can raise here (a word whose comparison or text raises, a
            # request of a class of its own) raises before a key of the call is set. From the first key that a
            # request HANDS on, nothing between "set" and the `try` below raises: neither a handed key nor a date
            # outlives its call. (The keys of the machine are opened after an EMPTY set was put in place: a failure
            # there leaves that empty set, which opens nothing.)
            d = request[_pr.DATE_WORD] if _pr.outermost() and _pr.DATE_WORD in request else None
            w = request[_pr.KNOWN_WORD] if _pr.outermost() and _pr.KNOWN_WORD in request else None
            nd = date_error = after = fine = None
            if d is not None and d != '':
                try:
                    if _pr.with_time(d):
                        # a date with a time: the run's date is its day, the moment is kept for what reads finer
                        fine = _pr.moment(d)
                        nd = fine[:8]
                    else:
                        nd = _pr.norm_date(d)
                except ValueError as e:
                    try:
                        _pr.moment(d)                   # (the same error, with the forms that are taken)
                    except ValueError as said:
                        e = said
                    date_error = '--%s=%s: %s' % (_pr.DATE_WORD, d, e)
                else:
                    # (its place among the words: the ones that followed it - and the context, which the engine
                    # puts behind the words of a request that hands none; the word of the keys is no word of a
                    # command)
                    names = [n for n in request if n != _pr.WORD]
                    at = names.index(_pr.DATE_WORD) if _pr.DATE_WORD in names else len(names)
                    after = names[at + 1:] + ([] if 'ctx' in names else ['ctx'])
                    request = dict(request)
                    request.pop(_pr.DATE_WORD, None)
            if w is not None and w != '':
                try:
                    if str(w).strip().lower() != _pr.AS_AT:
                        _pr.moment(w)
                    request = dict(request)
                    request.pop(_pr.KNOWN_WORD, None)
                except ValueError as e:
                    date_error = date_error or '--%s=%s: %s - or the word %s (what was known at the moment asked)' \
                                               % (_pr.KNOWN_WORD, w, e, _pr.AS_AT)
            if _pr.WORD in request:
                request = dict(request)
                given = request.pop(_pr.WORD)
                try:
                    k = _pr.valid_keys(given)
                except _pr.Refused as e:
                    return {'return': 1, 'error': str(e)}
                if k and not _pr.sodium_ok():
                    # nothing here opens a sealed file: the repositories stay locked (hidden), as without keys
                    _pr.say_no_sodium()
                    k = {}
                cur = _pr.keys()
                if cur is not None:
                    # a nested call only drops keys
                    k = {u: v for u, v in k.items() if cur.get(u) == v}
                # (handed: told from the machine's own keys - what a shell alone may do asks which they are)
                saved_keys, keys_set = _pr.set_keys(_pr.handed(k)), True
            elif _pr.keys() is None and not _pr.opening() and \
                    os.environ.get(_pr.AUTO_ENV, '').strip().lower() in ('yes', 'on', 'true', '1') and home.look():
                # the owner's machine (a command line only): what opens with a key of this machine by itself
                # (marked as the machine's own: what a command line alone is told asks which keys they are)
                saved_keys, keys_set = _pr.set_keys(_pr.of_the_machine({})), True
                _pr.indexed_while_opening()
                _pr.set_keys(_pr.of_the_machine(_pr.machine_keys(self)))
                if _pr.indexed_while_opening():
                    # the engine built or mended its index by itself while the keys were being opened - a run that
                    # held no key: the protected repositories that opened are indexed again, with their keys
                    again = _pr.open_roots()
                    if again:
                        r_again = self.repos.index(clean=False, con=False, add_repo_paths=again)
                        if r_again.get('return', 0) > 0:
                            print('cMeta warning: the protected repositories of this home were indexed without their keys by '
                                  'a run that the engine made by itself, and could not be indexed again with them (%s): '
                                  'cx --reindex' % r_again.get('error', ''), flush=True)
                        else:
                            # (what that run left out because another folder carries its UID is said, as an index
                            # run says it: the run that the engine made by itself held no key, and said nothing)
                            self.repos.say_left_out(r_again.get('duplicates'))

            # the date of a RUN: the `as_at` of the outermost call of a process's main thread (a command line, a
            # server's call for a page) - a nested call's own as_at stays that command's parameter, as before; the
            # date reaches a nested command that takes as_at where the engine calls it. (The word was read above,
            # before the keys; a word that is refused is said here, after them, as before)
            if date_error is not None:
                if keys_set:
                    _pr.set_keys(saved_keys)
                return {'return': 1, 'error': date_error}
            if nd is not None:
                saved_date, date_set = _pr.set_date(nd), True
                saved_moment = _pr.set_moment(fine)
                saved_today = _pr.set_today(str(d).strip().lower() in ('today', 'now'))

            # "as known then" for a RUN: the `known_at` of the same outermost call (read above, with the date) - a
            # moment, or the word as_at (each read's own moment) - is carried like the date: a nested read of dated
            # records that names none takes it, one that names its own keeps its own
            if w is not None and w != '':
                saved_known, known_set = _pr.set_known(w), True

        depth = _pr.enter()
        if depth == 0:
            # (the open values that this call meets are said in its own answer: nothing of a call before stays)
            open_before = _pr.set_open(None)
        if date_set:
            # (the word as the caller wrote it, for the command of THIS call: it gets it back where it can take it)
            saved_typed = _pr.set_typed((depth + 1, d, after))
        try:
            return self._access_scoped(request)
        finally:
            try:
                if depth == 0:
                    # (the outermost call of this thread ends: the highest number of a sealed list that it saw is
                    # kept by the machine - nothing where no number grew, nothing in a home that opened no
                    # sealed-only repository; cmeta/protected.py, keep_list_numbers)
                    _pr.keep_list_numbers(self)
            finally:
                _pr.leave(depth)
                if depth == 0:
                    _pr.set_open(open_before)
                if keys_set:
                    _pr.set_keys(saved_keys)
                if date_set:
                    _pr.set_typed(saved_typed)
                    _pr.set_date(saved_date)
                    _pr.set_moment(saved_moment)
                    _pr.set_today(saved_today)
                if known_set:
                    _pr.set_known(saved_known)

    def _access_scoped(
        self,
        request,
    ):
        """access() after the keys of the call and the date of the run were taken (the scope of the call next)."""
        scope = {}
        if isinstance(request, dict):
            for key in SCOPE_KEYS:
                value = request.get(key, None)
                if value is not None and value != '' and value != []:
                    scope[key] = value

        if not scope:
            # The machine's settings under a clearance or a write scope: read (and a missing config artifact
            # made) by the code that serves the call, whatever the scope of the call
            repos = self.repos
            if (repos.clearance is not None or repos.write_scoped) and self._config_call(request):
                saved = repos.suspend_scope()
                try:
                    return self._access(request)
                finally:
                    repos.pop_scope(saved)

            return self._access(request)

        try:
            saved = self.repos.push_scope(**scope)
        except ValueError as e:
            return {'return':1, 'error':str(e)}

        try:
            return self._access(request)
        finally:
            self.repos.pop_scope(saved)

    ###################################################################################################
    def _note_host_memory(self):
        """
            One stamped memory line on the console for a top-level access call of this process (print_host_info):
            the first call, then a call after the interval passed or the memory of the process moved by more than
            a twentieth (or 32 MB). The interval: 60 s when print_host_info is True, a number = that many seconds,
            0 = every top-level call. Each process of a server's pool keeps its own last line (the pid is in it).
        """
        every = self.print_host_info
        try:
            interval = 60.0 if every is True else float(every)
        except (TypeError, ValueError):
            interval = 60.0
        r = utils.sys.get_min_host_info(only_memory=True, short=True)
        if r['return']>0: return
        now = time.monotonic()
        used = r.get('memory_used') or 0
        last = getattr(self, '_host_memory_last', None)
        if last is None or interval <= 0 or now - last[0] >= interval or abs(used - last[1]) > max(last[1] * 0.05, 32 * 1024 * 1024):
            print (r['line'])
            self._host_memory_last = (now, used)

    ###################################################################################################
    def _access(
        self,
        request: Dict[str, Any],  # Dictionary containing the request data
    ) -> Dict[str, Any]:
        """The body of access(): the scope of the call (hide_repos) is set and restored around it."""

        self_time_start = time.perf_counter()

        # Manual override of global self.debug and self.fail_on_error
        self_fail_on_error = self.fail_on_error
        self_debug = self.debug

        # Log where this call is coming from if debug
        if self_debug:
            self.logger.debug(60*'=')
            self.logger.debug(f'ACCESS({self.js(request, indent=2)})')

            stack = inspect.stack()
            if len(stack) > 1:
                caller_frame = stack[1]
                caller_filename = caller_frame.filename
                abs_path = os.path.abspath(caller_filename)
                self.logger.debug(f'ACCESS is from "{abs_path}"')

            r = utils.sys.get_min_host_info()
            if r['return'] == 0:
                self.logger.debug(r['string'])

        # Make shallow copy of top keys to avoid altering original input keys
        # It's relatively fast in comparison with deep copy 
        # particularly for nested calls with a large "ctx" ...
        params = request.copy()

        # Prepare context and origin if first run ...
        if 'ctx' not in params:
            params['ctx'] = {}
        ctx = params.get('ctx', {})

        cur_dir = os.getcwd()

        # If origin(al) call is not in the context, add it for further
        # reuse, debugging and reproducibility
        if 'origin' not in ctx:
            origin = {}

            # This helps deep scripts get original directory 
            # (useful for various automations)
            origin['pwd'] = cur_dir

            if '_cli' in params:
                origin['cli'] = params['_cli']
                del(params['_cli'])

            origin['params'] = request

            # (the word `as_at` of a dated call left the request: what the call WAS is kept with the word - a replay
            # that is made from it holds the same word)
            typed_word = _typed_date()
            if typed_word is not None and 'as_at' not in request:
                origin['params'] = dict(request)
                _word_back(origin['params'], typed_word)

            ctx['origin'] = origin

        inside_cli = 'cli' in ctx.get('origin',{})

        # Check nested call
        if 'nested_call' not in ctx:
            nested_call = 0
        else:
            nested_call = ctx['nested_call'] + 1

        self.logger.debug(f'ACCESS nested call: {nested_call}')
        ctx['nested_call'] = nested_call

        # The memory note of a server's console (CSERVER_CM_PRINT_HOST_INFO): top-level calls only, and of those
        # the first of this process, then one when the interval passed or the process memory moved
        if self.print_host_info is not False and self.print_host_info is not None and nested_call == 0:   # 0 = every top-level call
            self._note_host_memory()

        # Check and extract control params
        r = utils.check_params(params, control_params_desc, fail_on_error=self_fail_on_error)
        if self.catch_error(r): return r

        # remaining params are command params
        command_params = r['remaining_params']

        control_params = r['checked_params']

        saved_control = ctx.get('control')
        ctx['control'] = control_params

        # Continue processing request
        con = control_params.get('con', False)

        # Force con in control_params to simplify APIs
        control_params['con'] = con

        repro = control_params.get('repro', False)

        result = {'return':0}

        ###########################################################################################
        if repro:
            for x in ['repro_input_file', 'repro_input_file_rt', 'repro_output_file']:
                if os.path.isfile(self.cfg[x]):
                    r = utils.files.remove_files_and_dirs_in_path(self.cfg[x])
                    if self.catch_error(r): return r

            request_copy = request.copy()

            typed_word = _typed_date()
            if typed_word is not None and 'as_at' not in request_copy:
                _word_back(request_copy, typed_word)            # (the replay of a dated call holds the same word)

            # Clean repro request to avoid overwriting reproducibility files
            x_cmd = request_copy.get('_cli', {}).get('cmd',{})
            if x_cmd:
                for x in ['r', 'repro']:
                    if x in request_copy:
                        del(request_copy[x])
                    for x1 in ['-', '--']:
                        x2 = x1 + x
                        if x2 in x_cmd:
                            x_cmd.remove(x2)

            r = utils.files.write_file(self.cfg['repro_input_file'], request_copy)
            if self.catch_error(r): return r

            ctx_repro = ctx.setdefault('repro', {})


        ###########################################################################################
        category_obj = control_params.get('category')

        # Check if runs for the first time (there is no repos.json and index)
        if 'verbose' not in control_params and config.is_on(os.environ.get(self.cfg['env_var_cmeta_verbose'])):
            control_params['verbose'] = True
        verbose = control_params.get('verbose', False)

        if 'control' not in ctx['origin']:
            ctx['origin']['control'] = control_params

        # A home that this call sets up (no repos.json yet): one line says where it is and what chose it.
        # A virtual environment keeps a home of its own, and whoever expected ~/CMETA looks in the wrong place.
        if not os.path.isfile(self.repos_config_path):
            self._new_home_notice(con)

        r = self.repos.init(con=con, verbose=verbose)
        if self.catch_error(r): return r

        if category_obj is None:
            if params.get('version', False) or params.get('V', False):
                from .version import __version__
                result['version'] = __version__

                if con:
                    print (self.cfg['name'] + f' version {__version__}')

                    print ('')
                    print (self.cfg['copyright'])

                if con:
                    print ('')

                    paths_list = _list_paths(self)
                    for log_path in paths_list:
                        print (log_path)

                # Which roots of trust this cMeta's Python verifies servers against (on a Mac: the roots macOS trusts)
                tls_roots = getattr(self, 'tls_roots', None) or {}
                result['tls_roots'] = {k: tls_roots.get(k) for k in ('used', 'path', 'text')}
                if con:
                    print (f'cMeta TLS roots:           {tls_roots.get("text", "")}')

                # How this cMeta was installed decides how it is updated: `uv tool`,
                # uv or pip in an environment, from PyPI or from git, or a checkout
                install = utils.sys.cmeta_install_info()
                result['install'] = install

                if con:
                    print ('')
                    print (f'Installed as: {install["label"]}')
                    for c in install['update']:
                        print (f'Update with:  {c}')
                    if install.get('note'):
                        print (f'              ({install["note"]})')

                # Check latest version
                r = utils.net.access_api(url = self.cfg['default_ctuning_api'],
                                         params = {'command':'get-last-cmeta-version'},
                                         timeout = 3)

                if r['return'] == 0:
                    rr = r['response']
                    if rr['return'] == 0:
                        last_cmeta_version = rr['last_cmeta_version']
                        result['last_cmeta_version'] = last_cmeta_version

                        r = utils.common.compare_versions(last_cmeta_version, __version__)
                        if r['return'] == 0:
                            if r['comparison'] == '>':
                                result['requires_update'] = True
                                if con:
                                    print ('')
                                    print (f'WARNING: Your cMeta version ({__version__}) is outdated.')
                                    print (f'         Latest version: {last_cmeta_version}')
                                    for c in install['update'] or ['see docs/installation.md, "Updating cMeta"']:
                                        print (f'         Update with: {c}')
                            else:
                                if con:
                                    print ('')
                                    print (f'Your cMeta version is up-to-date!')
                else:
                    # The site that says the latest version did not answer (it is down, or this machine is offline):
                    # what is printed above holds, so this is a warning in the answer, never a failure of the command
                    # (2026-12-14: "cx --version" exited 1 for the minute cTuning.ai restarted). One line for
                    # everybody; the reason, which may be a long text of the network library, with -v, in the answer
                    # and in the log
                    result['last_cmeta_version_error'] = r['error']
                    line = 'the latest version of cMeta could not be asked for'
                    self.logger.warning(f'{line}: {r["error"]}')
                    utils.common.console_line(line if verbose else f'{line} - use -v to see more info', 'warning', con=con)
                    if con and verbose:
                        print (f'  {r["error"]}')

            elif control_params.get('reindex', False):
                r = self.repos.reindex(con=con, verbose=verbose)
                if self.catch_error(r): return r

                # The folders the index left out because a name in their meta file is not text (said by the index,
                # with each file and its cure): listed in the answer - no error, everything else is indexed
                if r.get('not_indexed'):
                    result['not_indexed'] = r['not_indexed']

                # What the index left out because it is a link that leaves its repository (said by the index, one
                # line per repository; "cx repo links" lists them): listed in the answer - no error
                if r.get('links_left_out'):
                    result['links_left_out'] = r['links_left_out']

                # The folders the index left out because their UID is there at another folder (said by the index):
                # what an index command does after it met them - at a terminal the offer to settle them now, with the
                # setting duplicate_uids "error" an error while they remain (the index is complete)
                if r.get('duplicates'):
                    result['duplicates'] = r['duplicates']

                    rr = self.access({'category': 'repo,' + self.cfg['category_repo_uid'], 'command': 'duplicates',
                                      'after_index': True, 'con': con, 'quiet': control_params.get('quiet', False)})
                    if rr.get('return', 0) > 0:
                        rr.setdefault('duplicates', r['duplicates'])
                        if self.catch_error(rr): return rr

            else:
                return self.error('"category" is not defined')

        else:
            # Prepare to search for category record as artifact (category_name -> artifact_name, category_name = "category")!
            r = utils.names.parse_cmeta_obj(category_obj, key = "artifact", fail_on_error = self_fail_on_error)
            if self.catch_error(r): return r

            cmeta_ref_parts = r['obj_parts']
            cmeta_ref_parts['category_alias'] = 'category'
            cmeta_ref_parts['category_uid'] = 'dd9ea50e7f76467f'

            r = self.repos.find(cmeta_ref_parts)
            if self.catch_error(r, fail16=True): return r

            category_artifacts = r['artifacts']

            if len(category_artifacts) == 0 or len(category_artifacts)>1:
                if len(category_artifacts) == 0:
                    return self.error(f'category "{category_obj}" not found', 8)
                else:
                    err = f'Ambiguity for category "{category_obj}" - please specify the full name:'
                    for c in category_artifacts:
                        r = utils.names.restore_cmeta_obj(c['cmeta_ref_parts'], key='artifact', fail_on_error = self_fail_on_error)
                        if r['return']>0: return r
                        category_str = r['obj']
                        err += f"\n* {category_str} ({c['path']})"
                    return self.error(err, 8)


            # Prepare command
            command = control_params.get('command', None)

            if command is None:
                command = ''
            else:
                command = command.strip().lower().replace('-', '_')

            if command.endswith('_'):
                return self.error(f"command shouldn't end with _ ({command})")

            ctx['command'] = command

            # Unique category found - check meta and code
            category_artifact = category_artifacts[0]
            category_meta = category_artifact['cmeta']
            category_uid = category_artifact['cmeta_ref_parts']['artifact_uid']

            # A category of a sealed-only protected repository (cmeta/protected.py, code_reader - None for every
            # other category, at once where the home has no protected repository): its meta and its code count as
            # the repository's sealed list names them, after a holder of the key gave their word for the code. The
            # meta that the call goes by is the one that the list names - not the one of the index, which was read
            # from a clear file -; a call that cannot open the list runs nothing of the category.
            from . import protected as _pr
            category_code_reader = _pr.code_reader(category_artifact['path'])
            if category_code_reader is not None:
                why = category_code_reader.open_for_this_call()
                if why is None:
                    try:
                        category_meta = _pr.vouched_meta(category_code_reader, category_artifact['path'])
                    except (_pr.Refused, OSError) as e:
                        why = str(e)
                if why is not None:
                    return self.error(f'category "{category_obj}" is not run: {why}')
                category_artifact = dict(category_artifact, cmeta = category_meta)

            # Update context with some duplication for simplicity of further use ...
            ctx['category_artifact'] = category_artifact
            ctx['category_cmeta'] = category_meta
            ctx['category'] = category_artifact['cmeta_ref_parts']

            ###################################################################################################
            # Initialize main and base categories for API unless already in cache
            base_command = control_params.get('base', False)
            category_api_ver = control_params.get('api', None)

            category_api_module_ver = '1'
            base_category_api_module_ver = '1'

            str_category_api_ver = None if category_api_ver is None else str(category_api_ver)

            if base_command:
                if category_meta.get('skip_base_category_commands', False):
                    return self.error('this category doesn\'t use base commands')

                if str_category_api_ver is not None:
                    base_category_api_module_ver = str_category_api_ver
                elif 'base_category_last_api_version' in self.cfg:
                    base_category_api_module_ver = self.cfg['base_category_last_api_version']

            else:
                if category_api_ver is not None:
                    category_api_module_ver = str_category_api_ver
                elif category_meta.get('api_versions') and _run_date() is not None:
                    # the code in force on the date of the run (cmeta/protected.py): the newest version whose
                    # `from` is not later than it; a date before every `from` runs the first one listed
                    chosen = None
                    for v in category_meta['api_versions']:
                        if isinstance(v, dict) and str(v.get('from') or '0') <= _run_date():
                            chosen = v
                    before_first = chosen is None
                    chosen = chosen or (category_meta['api_versions'][0] if isinstance(category_meta['api_versions'][0], dict) else None)
                    if chosen is not None:
                        category_api_module_ver = str(chosen.get('version'))
                    elif 'last_api_version' in category_meta:
                        category_api_module_ver = str(category_meta['last_api_version'])

                    if before_first:
                        # no version was in force yet on that date: the choice above stays as it was, and is said
                        self._before_first_version(category_artifact, _run_date(), category_api_module_ver)
                elif 'last_api_version' in category_meta:
                    category_api_module_ver = str(category_meta['last_api_version'])

                if not category_meta.get('skip_base_category_commands', False):
                    if category_meta.get('base_category_default_api_versions', {}).get(category_api_module_ver) is not None:
                        base_category_api_module_ver = str(category_meta['base_category_default_api_versions'][category_api_module_ver])
                    elif category_meta.get('base_category_default_api_version') is not None:
                        base_category_api_module_ver = str(category_meta['base_category_default_api_version'])

            # Check min cMeta versions
            category_min_cmeta_version = category_meta.get('min_cmeta_version_api')

            if category_min_cmeta_version is None and category_api_module_ver is not None:
                category_min_cmeta_version = category_meta.get('min_cmeta_version',{}).get(str(category_api_module_ver))

            if category_min_cmeta_version is not None:
                from .version import __version__
                r = utils.common.compare_versions(category_min_cmeta_version, __version__)
                if self.catch_error(r): return r
                if r['comparison'] == '>':
                    return self.error(f'this category requires min cMeta version "{category_min_cmeta_version}" but "{__version__}" is installed')

            if repro: 
                ctx_repro['api'] = str(category_api_module_ver)
                if _run_date() is not None:
                    ctx_repro['as_at'] = _run_date()
                if _run_known() is not None:
                    ctx_repro['known_at'] = _run_known()

            # Prepare paths to APIs
            category_apis = []

            if not base_command and category_api_module_ver is not None:
                category_api_path = os.path.join(category_artifact['path'], 'api', f'v{category_api_module_ver}.py')
                category_api_dated = None

                if _pr.code_in_time(category_meta):
                    # A category that keeps its code in dated entries (`api_dated: yes` in its _cmeta; cmeta/protected.py,
                    # code_at): the code of the version chosen above that was in force on the date of the run - today
                    # without one -, from `ck/<day>[-tag]/api/v<N>.py`. Before its first dated entry the code of the
                    # folder `api` is in force, as for a category that says nothing; where there is none, nothing was
                    # in force then, and no later code is run in its place.
                    code_then = _pr.code_at(category_artifact['path'], category_api_module_ver, _pr.today(), reader = category_code_reader)

                    if code_then['entry'] is not None:
                        category_api_dated = code_then['entry']
                        category_api_path = category_api_dated['path']
                    elif code_then['first'] is not None and not (category_code_reader.isfile(category_api_path) if category_code_reader is not None
                                                                else os.path.isfile(category_api_path)):
                        return self.error(f'no code of category "{category_obj}" (API v{category_api_module_ver}) was in force on '
                                          f'{code_then["day"]}: its first dated code is of {code_then["first"]["day"]} '
                                          f'("{code_then["first"]["path"]}") - nothing was run (the common commands alone: "base")')

                if category_code_reader.isfile(category_api_path) if category_code_reader is not None else os.path.isfile(category_api_path):
                    category_api = {'path':category_api_path, 'suffix': category_uid, 'api_version': category_api_module_ver}
                    if category_code_reader is not None:
                        category_api['reader'] = category_code_reader
                    if category_api_dated is not None:
                        category_api['dated'] = {'category_dir': category_artifact['path'], 'entry': category_api_dated['name']}
                        if repro:
                            ctx_repro['api_code'] = category_api_dated['name']
                    category_apis.append(category_api)
                elif category_api_ver is not None or category_api_module_ver != '1':
                    return self.error(f'couldn\'t find category API "{category_api_path}"')

            # Either base command or API file doesn't 
            if base_category_api_module_ver is not None and not category_meta.get('skip_base_category_commands', False):
                category_api_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f'category_api_v{base_category_api_module_ver}.py')
                if not os.path.isfile(category_api_path):
                    return self.error(f'couldn\'t find category API "{category_api_path}"')

                category_apis.append({'path':category_api_path, 'base':True, 'api_version': base_category_api_module_ver})

            # Load categories
            for category_api in category_apis:
                # category api path should be resolved by now
                suffix = category_api.get('suffix')

                r = utils.sys.load_module(category_api['path'], 
                                          self.module_cache, 
                                          fail_on_error = self_fail_on_error, 
                                          init_class = "Category", 
                                          cmeta = self, 
                                          suffix = suffix, 
                                          self_meta = category_meta,
                                          dated = category_api.get('dated'),
                                          reader = category_api.get('reader'),
                )
                if self.catch_error(r): return r

                category_api['code'] = r['cache']['initialized_class']
                category_api['code'].api_version = category_api['api_version']
                category_api['full_module_name'] = r['cache']['full_module_name']

            ###################################################################################################
            # If empty command, print help
            if command == '':
                if params.get('version', False) or params.get('V', False):
                    if con:
                        category_version = category_meta.get('version', None)
                        result['version'] = category_version
                        print (f'Category version: {category_version}')

                        category_copyright = category_meta.get('copyright', None)
                        result['copyright'] = category_copyright
                        print (f'Category copyright: {category_copyright}')

                        print ('')
                        from .version import __version__
                        result['cmeta_version'] = __version__

                        print (self.cfg['name'] + f' version: {__version__}')
                        print (self.cfg['name'] + ' copyright: ' + self.cfg['copyright'])

                else:

                    caller = params.get('_cli', {}).get('caller')
                    if caller is None:
                        caller = os.path.basename(sys.executable) + f" -m {__package__}"

                    if not con:
                        # (the request as its caller wrote it: with the word `as_at` of a dated call)
                        shown, typed_word = request, _typed_date()
                        if typed_word is not None and 'as_at' not in shown:
                            # (a copy only where the word is put back: any other request is shown as it is)
                            shown = dict(request)
                            _word_back(shown, typed_word)
                        return self.error(f'"command" key is missing in the request {shown}')

                    else:
                        if not control_params.get('help', False):
                            print(self.cfg['con_error_prefix'] + '<command> is missing after <category>!')
                            print('')

                        print(f'{caller} {category_obj} <command> --help | <flags>')

                        for category_api in category_apis:
                            names = []

                            category_api_code = category_api['code']

                            x1 = ''
                            x2 = ''
                            if category_api.get('base', False):
                                x1 = ' base (common)'
                                x2 = ' for all categories'

                            for name in sorted(dir(category_api_code)):
                                if callable(getattr(category_api_code, name)) and not name.startswith('_'):
                                    nname = name

                                    if name.endswith('___'):
                                        nname = name[:-3]
                                    elif name.endswith('__'):
                                        nname = name[:-2]
                                    elif name.endswith('_'):
                                        nname = name[:-1]

                                    r = utils.sys.find_func_definition(category_api_code, name)
                                    if self.catch_error(r): return r

                                    filename = r['filename']
                                    start_line = r['start_line']
                                    end_line = r['end_line']
                                    short_func_desc = r['short_func_desc']

                                    short_func_desc += f'    ({filename}:{start_line}-{end_line})'

                                    # Check aliases
                                    nname_aliases = []
                                    for where in [category_artifact['cmeta'], self.cfg]:
                                        command_aliases = where.get('command_aliases',{})
                                        for command_alias in command_aliases:
                                            real_command = command_aliases[command_alias]
                                            if real_command == nname:
                                                nname_aliases.append(command_alias)

                                    if len(nname_aliases)>0:
                                        nname += ' (' + '|'.join(nname_aliases) + ')'

                                    names.append((f'{nname}', short_func_desc))

                            if len(names)>0:
                                longest_name = max((len(item[0]) for item in names), default=0)

                                print ('')
                                print(f"Available{x1} commands{x2}:")

                                for name in names:
                                    print(f'   {name[0]:<{longest_name}}    {name[1]}')

            ###################################################################################################
            else:
                func = None
                command_func_name = None

                # Check command aliases:
                command_alias = command

                #   First in meta
                for where in [category_artifact['cmeta'], self.cfg]:
                    tmp_command_alias = where.get('command_aliases',{}).get(command)
                    if tmp_command_alias != None and tmp_command_alias != '':
                        command_alias = tmp_command_alias
                        break

                if self_debug:
                    self.logger.debug(f'Resolved command alias: {command_alias}')

                for category_api in category_apis:
                    category_api_code = category_api['code']

                    # Select which function to use (we check names with __ to differentiate from internal Python names if needed)
                    r = utils.sys.find_command_func(category_api_code, command_alias)
                    if self.catch_error(r): return r

                    func = r['func']

                    if func is not None:
                        command_func_name = r['func_name']
                        break

                if func is None:
                    x = command
                    if command_alias != command:
                        x += f' ({command_alias})'

                    # Shouldn't fail in debug since it's used to check multiple functions ...
                    return self.error(f'command "{x}" doesn\'t exist in category API "{category_api_path}"', 32, fail_on_error=False)

                if control_params.get('help', False):
                    r = utils.names.restore_cmeta_obj(cmeta_ref_parts, key='artifact', fail_on_error = self_fail_on_error)
                    if self.catch_error(r): return r
                    category_str = r['obj']

                    r = utils.sys.get_api_info(category_api_code, command_func_name, f'{category_str} {command}', control_params_desc, category_apis=category_apis)
                    if self.catch_error(r): return r

                    help_text = r['api_info']

                    if con:
                        print (help_text)

                    result['help'] = help_text

                else:
                    keyword_style = command_func_name.endswith('_') and not command_func_name.endswith('__')

                    # The word `as_at` of the OUTERMOST call became the date of the run (cmeta/protected.py) and left
                    # the request. The command of that call gets it back as its caller wrote it - the same value, at
                    # the same place among its words - where it can take it: it names `as_at`, or takes any word
                    # (**kwargs), or takes one dictionary, as before there was a date of a run; a command that takes
                    # no such word gets nothing. It is back before the words are logged, and before the words of a
                    # command line are read by what the command's category describes
                    typed = _typed_date()
                    if typed is not None and 'as_at' not in command_params \
                            and (not keyword_style or _takes_as_at(func) or _takes_any_word(func)):
                        _word_back(command_params, typed)

                    if self_debug:
                        r = utils.sys.find_func_definition(category_api_code, command_func_name)
                        if self.catch_error(r): return r

                        filename = r['filename']
                        start_line = r['start_line']
                        end_line = r['end_line']

                        self.logger.debug(f'Calling {command_func_name}() @ {filename}:{start_line}-{end_line}')
                        self.logger.debug(f'  with parameters {command_params} ...')

                    # The text after "--" reaches a command as "unparsed": a keyword-style function without such a
                    # parameter (and without **kwargs) cannot take it - say so in words, not with Python's TypeError
                    if keyword_style and 'unparsed' in command_params:
                        try:
                            takes_unparsed = any(p.name == 'unparsed' or p.kind == inspect.Parameter.VAR_KEYWORD
                                                 for p in inspect.signature(func).parameters.values())
                        except (TypeError, ValueError):
                            takes_unparsed = True      # no signature to read: the call itself will tell

                        if not takes_unparsed:
                            r = utils.names.restore_cmeta_obj(cmeta_ref_parts, key='artifact', fail_on_error = self_fail_on_error)
                            if self.catch_error(r): return r
                            category_str = r['obj']

                            extra_flags_help = category_meta.get('extra_flags_help', '')

                            return self.error(f'"{category_str} {command}" takes no arguments after "--" (the text after "--" '
                                              f'is passed to the command unparsed, and this command does not read it).\n\n'
                                              f'Rerun with {extra_flags_help}--help to view API usage and options')

                    # The words of the command line, read by what the command expects (cMeta 0.37): for the request
                    # the command line made (a nested call passes Python values), a keyword-style function gets
                    # booleans for the parameters it annotates bool, and the parameters its category describes
                    # (`cli_params` in the category's _cmeta, per command) their described type, values and range
                    if keyword_style and inside_cli and nested_call == 0 and utils.cli.cli_types_enabled() \
                            and category_meta.get(utils.cli.CLI_TYPES_META_KEY, True):
                        described = category_meta.get(utils.cli.CLI_PARAMS_META_KEY) or {}

                        def where():
                            r = utils.names.restore_cmeta_obj(cmeta_ref_parts, key='artifact', fail_on_error=False)
                            return f' of "{r["obj"]} {command}"' if 'obj' in r else f' of "{command}"'

                        r = utils.cli.typed_params_from_cli(func, command_params, described.get(command), where=where)

                        if r['return'] > 0:
                            extra_flags_help = category_meta.get('extra_flags_help', '')

                            return self.error(f"{r['error']}\n\nRerun with {extra_flags_help}--help to view API usage and options")

                    # The date of the run reaches a NESTED command that takes `as_at` and names none (and the calls
                    # that manage the home run now)
                    runs_now = str(category_obj or '').split(',')[0].split('::')[-1].strip().lower() in _pr_NOW

                    date_handed = False
                    if typed is None and keyword_style and 'as_at' not in command_params and _run_date() is not None \
                            and not runs_now and _takes_as_at(func):
                        command_params['as_at'] = _run_date()
                        date_handed = True

                    # ... and so does the known_at of the run ("as known then"), as the outermost call gave it. The
                    # command of the outermost call itself gets it back also where it takes any word
                    takes_known = keyword_style and _takes_known_at(func)
                    if nested_call == 0 and (not keyword_style or _takes_any_word(func)):
                        takes_known = True
                    if takes_known and 'known_at' not in command_params and _run_known() is not None and not runs_now:
                        command_params['known_at'] = _run_known()

                    # (a command may ask whether its as_at is the run's, or a day that its caller named: date_handed)
                    was_handed = _set_handed(date_handed)
                    try:
                        command_params['ctx'] = ctx
                        try:
                            if keyword_style:
                                result = func(**command_params)
                            else:
                                result = func(command_params)
                        finally:
                            _set_handed(was_handed)

                    except TypeError as te:
                        if self_fail_on_error:
                            raise

                        ste = str(te)

#                        j = ste.find('unexpected ')
#                        if j>0:
#                            ste = ste[j:]

                        r = utils.names.restore_cmeta_obj(cmeta_ref_parts, key='artifact', fail_on_error = self_fail_on_error)
                        if self.catch_error(r): return r
                        category_str = r['obj']

                        extra_flags_help = category_meta.get('extra_flags_help', '')

                        err = f'API call "{category_str} {command}" failed - {ste}.\n\nRerun with {extra_flags_help}--help to view API usage and options'

#                        if '() got an unexpected keyword argument' in ste:
#                            r = utils.sys.get_api_info(category_api_code, command_func_name, f'{category_str} {command}', control_params_desc)
#                            if r['return'] > 0: return r
#
#                            err += '\n\nSee ' + r['api_info']

                        return self.error(err)

        # Get self timing
        self_time = time.perf_counter() - self_time_start
        ctx['last_self_time'] = self_time

        ctx['nested_call'] -= 1

        if saved_control:
            ctx['control'] = saved_control
        else:
            del(ctx['control'])

        # Timer for debugging
        if self_debug:
            self.logger.debug('')
            self.logger.debug(f'SELF TIME: {self_time:.3f} sec.')
            self.logger.debug('')

        # Save reproducibility info (similar to json_file but with fixed file)
        if repro:
            r = utils.files.write_file(self.cfg['repro_input_file_rt'], ctx_repro)
            if self.catch_error(r): return r

            r = utils.files.write_file(self.cfg['repro_output_file'], result)
            if self.catch_error(r): return r

        # Values of dated records that this call used while others stand beside them, and nobody has decided: the
        # result of the outermost call names them (nothing is added where there are none)
        from . import protected as _pr
        if isinstance(result, dict) and _pr.in_outermost():
            met = _pr.open_values(clear=True)
            if met:
                result['open_values'] = met
                if con and not control_params.get('quiet', False):
                    _pr.say_open(met)

        # Finalize call
        if control_params.get('json', False):
            print (60*'-')
            try:
                utils.common.safe_print_json(result)
            except TypeError:
                # keys of several kinds side by side (a year, yes / no beside words) have no order: printed with
                # every key as text
                utils.common.safe_print_json(_keys_as_text(result))

            if result['return']>0:
                result['skip_print_error'] = True

        json_file = control_params.get('json_file')
        if json_file is not None and json_file!='':
            r = utils.files.write_file(json_file, result)
            if self.catch_error(r): return r

        if control_params.get('dump', False):
            cur_dir2 = os.getcwd()
            os.chdir(cur_dir)

            r = utils.files.write_file(self.cfg['dump_ctx_output_file'], ctx)
            if self.catch_error(r): return r

            os.chdir(cur_dir2)

        if control_params.get('pause_at_the_end', False):
            print ('')
            input ('Press Enter to finish the command!')

        return result

def _list_paths(
    cmeta,  # CMeta instance.
):
    """
        Generate a list of formatted path strings for CMeta configuration.

        Args:
            cmeta: CMeta instance.
        Returns:
            list: List of formatted path strings for logging/display.

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    import sys

    paths_list = []

    paths_list.append(f"cMeta home path:           {cmeta.home_path}")
    paths_list.append(f"cMeta home chosen by:      {config.home_choice(cmeta.home_path)['text']}")
    paths_list.append(f"cMeta repositories path:   {cmeta.repos_path}")
    paths_list.append(f"cMeta repositories config: {cmeta.repos_config_path}")
    paths_list.append(f"cMeta index path:          {cmeta.index_path}")
    paths_list.append("")
    # the version of the interpreter cMeta runs on, "free-threaded" when it runs without the GIL (3.13t+): what decides
    # how a server's workers start, and what the fleet's probe records (cx host ls, 2026-11-06)
    gil = getattr(sys, '_is_gil_enabled', None)
    python_version = '.'.join(str(x) for x in sys.version_info[:3]) + ('' if gil is None or gil() else ' free-threaded')
    paths_list.append(f"cMeta python path:         {sys.executable}")
    paths_list.append(f"cMeta python version:      {python_version}")
    paths_list.append(f"cMeta package path:        {cmeta.path}")

    return paths_list
