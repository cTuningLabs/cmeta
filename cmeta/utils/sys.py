"""
Common reusable functions

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import os
import locale
from .common import _error
from .cli import print_params_help
from . import files

# How often a loaded module's helper files are checked for changes (load_module): a changed helper is seen
# within this time, the module's own file on every call
HELPER_CHECK_SECONDS = 1.0

###################################################################################################
def system_code_pages():
    """
        The encodings of this machine that a command may print in besides UTF-8, in the order to try
        them: on Windows the console's OEM code page (what cmd-line tools print: CP850 on a French PC,
        CP437 on an English one) and then the ANSI page (CP1252, ...), both as Python's "oem" and
        "mbcs" codecs resolve them at call time; elsewhere the locale's encoding when it is not UTF-8
        or ASCII (a Latin-1 locale, for instance). Separate so that a test can stand in for another
        machine.

        Returns:
            list: Codec names.
    """
    if os.name == 'nt':
        return ['oem', 'mbcs']
    preferred = locale.getpreferredencoding(False) or ''
    if preferred.lower().replace('-', '').replace('_', '') in ('', 'utf8', 'ascii', 'usascii', 'ansix3.41968', '646'):
        return []
    return [preferred]       # as the locale names it ("ISO8859-1"): Python knows that spelling, not a flattened one

###################################################################################################
def decode_output(
    data,  # What a command printed: bytes (a str or None comes back as it is).
    encoding: str = None,  # An encoding the caller knows the command uses (tried first).
):
    """
        Turn the bytes a command printed into text without ever failing, whatever the language of
        the machine: UTF-8 first (a byte-order mark dropped), then the system's own code pages on
        Windows (the console's OEM page, e.g. CP850 on a French PC, then the ANSI page), then the
        locale's encoding elsewhere, each strictly - the first that fits is taken - and UTF-8 with
        replacement characters as the last resort. Line endings are normalised to "\\n", as the
        text mode of subprocess did.

        Args:
            data (bytes | str | None): The captured output.
            encoding (str): An encoding to try before the others.

        Returns:
            str | None: The text (None stays None).
    """
    if data is None or isinstance(data, str):
        return data

    candidates = []
    for enc in ([encoding] if encoding else []) + ['utf-8-sig'] + system_code_pages():
        if enc and enc.lower() not in [c.lower() for c in candidates]:
            candidates.append(enc)

    def piece(line):
        for enc in candidates:
            try:
                return line.decode(enc)
            except (UnicodeDecodeError, LookupError):
                continue
        return line.decode('utf-8', errors = 'replace')

    try:
        # the usual case: the whole output is UTF-8 (or the encoding the caller named)
        text = data.decode(candidates[0])
    except (UnicodeDecodeError, LookupError):
        # otherwise line by line, so that one tool printing in the console's code page does not turn
        # the UTF-8 lines of another into mojibake (a legacy code page accepts every byte, so it would
        # win for the whole output); a newline never falls inside a multi-byte UTF-8 sequence
        text = '\n'.join(piece(line) for line in data.split(b'\n'))

    return text.replace('\r\n', '\n').replace('\r', '\n')

###################################################################################################
def _package_helpers(
    package_name: str,  # The package of a loaded module ("task_c36be4b9314a45e0.setup").
    module_path: str,  # The module itself, left out.
):
    """
        The files of the helper modules a loaded package holds: the modules of its folder that its modules
        imported ("from . import upgrade"), when they were loaded or later inside a function.

        Args:
            package_name (str): The package of a loaded module.
            module_path (str): The module itself, left out.
        Returns:
            list: The files of the helper modules.
    """
    import sys, types

    package = sys.modules.get(package_name)
    if package is None:
        return []

    files = []
    for value in list(vars(package).values()):
        if isinstance(value, types.ModuleType):
            path = getattr(value, '__file__', None)
            if path and path != module_path:
                files.append(path)

    return files

###################################################################################################
def _helper_times(
    package_name: str,  # The package of a loaded module.
    module_path: str,  # The module itself, left out.
    reader = None,  # What read its code (load_module), if anything did.
):
    """
        The helper modules of a module just loaded, each with the time its file was changed.

        Args:
            package_name (str): The package of a loaded module.
            module_path (str): The module itself, left out.
            reader: What read its code (load_module): each file then comes with what its reader says of it.
        Returns:
            dict: file -> modification time.
    """
    import os

    times = {}
    for path in _package_helpers(package_name, module_path) if reader is None else _read_code_files(package_name, module_path):
        try:
            times[path] = os.path.getmtime(path) if reader is None else reader.mark(path)
        except OSError:
            pass

    return times

###################################################################################################
def _helpers_changed(
    cached: dict,  # The cache entry of a loaded module (its "helpers": file -> time).
    package_name: str,  # Its package.
    module_path: str,  # The module itself.
    reader = None,  # What reads its code (load_module), if anything does.
):
    """
        True when a helper module of a loaded module changed on disk since it was seen, or is gone. A helper
        imported after the module was loaded (inside a function) is recorded as it is now. The helpers are
        checked at most every HELPER_CHECK_SECONDS.

        Args:
            cached (dict): The cache entry of a loaded module.
            package_name (str): Its package.
            module_path (str): The module itself.
            reader: What reads its code (load_module): what it says of a file is weighed with the file's time.
        Returns:
            bool: True when the module must be loaded again.
    """
    import os, time

    # At most once a second per module: a file check costs ~12 us on Windows, and a cached "cx tool setup" makes
    # ~40 module calls with ~20 helpers (2026-10-14); the module's own file is still checked on every call
    now = time.monotonic()
    if now - cached.get('helpers_checked', now) < HELPER_CHECK_SECONDS:
        return False
    cached['helpers_checked'] = now

    seen = cached.setdefault('helpers', {})
    for path in _package_helpers(package_name, module_path) if reader is None else _read_code_files(package_name, module_path):
        try:
            mtime = os.path.getmtime(path) if reader is None else reader.mark(path)
        except OSError:
            return True

        if path not in seen:
            seen[path] = mtime
        elif seen[path] != mtime:
            return True

    return False

###################################################################################################
def _forget_helpers(
    package_name: str,  # The package of a module about to be loaded again.
    module_name: str,  # The module itself, kept.
):
    """
        Before a module is loaded again: the other modules of its package leave sys.modules and the package,
        so that its imports read them again from their files. The objects already handed out keep working.

        Args:
            package_name (str): The package of a module about to be loaded again.
            module_name (str): The module itself, kept.
    """
    import sys

    package = sys.modules.get(package_name)
    prefix = package_name + '.'

    for name in [n for n in list(sys.modules) if n.startswith(prefix) and n != module_name]:
        sys.modules.pop(name, None)

        short = name[len(prefix):]
        if package is not None and '.' not in short and short in vars(package):
            delattr(package, short)

###################################################################################################
# Code that is read through a READER (the code of a protected repository whose sealed list vouches for it: cmeta/
# protected.py, VouchedCode): the packages whose modules are made from the bytes that their reader hands - never
# from a file as it lies in its folder, and never from a compiled copy beside it (__pycache__ is neither read nor
# written for them). package name -> {'dir': its folder, 'reader': what reads a file of it}. What a reader is asked:
# isfile(path), names(folder), read(path) -> bytes (it raises where the file is no code that counts), mark(path) (what
# changes when the file, or what the reader says of it, changes) and open_for_this_call() (None, or why it is closed).
_READ_CODE = {}
_read_code_finder = None

def _read_code_modules(
    package_name: str,  # The package of code that is read through a reader.
):
    """
        The loaded modules that code read through a reader is made of: the modules of its own package, whatever
        their depth, and those of the category's package that lie outside every folder of code (`from .. import
        <module>`), which all the code of the category shares.

        Args:
            package_name (str): The package (`<category>.<folder of the code>`).
        Returns:
            list: Their names.
    """
    import sys

    category, _, own = package_name.partition('.')
    names = []
    for name in list(sys.modules):
        if name.startswith(category + '.'):
            part, _, below = name[len(category) + 1:].partition('.')
            if (part == own and below) or (part != own and category + '.' + part not in _READ_CODE_OF_API):
                names.append(name)

    return names

# The packages that load_module made for a folder of code (`api`, a dated entry's) read through a reader
_READ_CODE_OF_API = set()

def _read_code_files(
    package_name: str,  # The package of code that is read through a reader.
    module_path: str,  # Its module that load_module loaded, left out.
):
    """
        The files of the modules that code read through a reader is made of (_read_code_modules).

        Args:
            package_name (str): The package.
            module_path (str): The module that load_module loaded, left out.
        Returns:
            list: The files.
    """
    import sys

    files = []
    for name in _read_code_modules(package_name):
        path = getattr(sys.modules.get(name), '__file__', None)
        if path and path != module_path:
            files.append(path)

    return files

def _forget_read_code(
    package_name: str,  # The package of code that is read through a reader.
    module_name: str,  # Its module that load_module loads, kept.
):
    """
        Before code that is read through a reader is loaded again: the modules that it is made of
        (_read_code_modules) leave sys.modules and the packages that hold them, and are read again.

        Args:
            package_name (str): The package.
            module_name (str): The module that load_module loads, kept.
    """
    import sys

    for name in _read_code_modules(package_name):
        if name != module_name:
            sys.modules.pop(name, None)

            parent, _, short = name.rpartition('.')
            if short in vars(sys.modules.get(parent, object)):
                delattr(sys.modules[parent], short)

def _read_code(
    package_name: str,  # The package.
    folder: str,  # Its folder.
    reader,  # What reads a file of it.
):
    """
        A package whose modules are read through `reader` from now on: its own search path is emptied (nothing
        of it is found by the ordinary import), and one finder of the process serves the names below it.

        Args:
            package_name (str): The package.
            folder (str): Its folder.
            reader: What reads a file of it.
    """
    import sys, importlib.abc, importlib.machinery, linecache

    global _read_code_finder

    if _read_code_finder is None:
        class Loader(importlib.abc.Loader):
            def __init__(self, file, reader, data = None):
                self.file, self.reader, self.data = file, reader, data

            def create_module(self, spec):
                return None

            def exec_module(self, module):
                if self.file is None:
                    return                              # (a folder without code of its own: a package for what is in it)
                data, self.data = (self.reader.read(self.file) if self.data is None else self.data), None
                module.__file__ = self.file
                # (the lines that were kept of this file for errors and for --help are of the code of before)
                linecache.cache.pop(self.file, None)
                exec(compile(data, self.file, 'exec', dont_inherit = True), module.__dict__)

            def get_source(self, fullname):
                # (the lines of a failure are shown from what the reader hands, where the file itself is not there)
                try:
                    return None if self.file is None else self.reader.read(self.file).decode('utf-8', 'replace')
                except Exception:
                    return None

        class Finder(importlib.abc.MetaPathFinder):
            loader = Loader

            def find_spec(self, fullname, path = None, target = None):
                parent, _, name = fullname.rpartition('.')
                held = _READ_CODE.get(parent)
                if held is None or not name:
                    return None

                reader = held['reader']
                why = reader.open_for_this_call()
                if why is not None:
                    raise ImportError(f'"{fullname}" is not imported: {why}', name = fullname)

                # In the order of the ordinary import: a package, a module, a folder of modules
                file, folder = os.path.join(held['dir'], name + '.py'), os.path.join(held['dir'], name)
                init = os.path.join(folder, '__init__.py')
                if not reader.isfile(init):
                    init = None
                    if reader.isfile(file):
                        return importlib.machinery.ModuleSpec(fullname, Loader(file, reader), origin = file)
                    if not reader.names(folder):
                        return None                     # (not there for its reader: the ordinary import finds nothing either - the search path is empty)

                _READ_CODE[fullname] = {'dir': folder, 'reader': reader}
                spec = importlib.machinery.ModuleSpec(fullname, Loader(init, reader), origin = init or folder, is_package = True)
                spec.submodule_search_locations = []
                return spec

        _read_code_finder = Finder()
        sys.meta_path.insert(0, _read_code_finder)

    _READ_CODE[package_name] = {'dir': folder, 'reader': reader}

    package = sys.modules.get(package_name)
    if package is not None:
        package.__path__ = []

###################################################################################################
# The code files that the engine loaded from a DATED entry of a category (`<category>/ck/<entry>/api/v<N>.py`): what
# each belongs to. Written by load_module alone, for the file that the engine itself chose; asked by the class that
# such a module makes (cmeta/category.py), which keeps the category's own folder as its place.
_DATED_CODE = {}

def dated_code(
    module_file_path: str,  # The file of a loaded module.
):
    """
        What a code file belongs to when the engine loaded it from a dated entry of a category.

        Args:
            module_file_path (str): The file of a loaded module.
        Returns:
            dict | None: {'category_dir': the category's folder, 'entry': the name of the dated entry,
                          'folder': the entry's folder} - None for any other file.
    """
    import os

    try:
        return _DATED_CODE.get(os.path.normcase(os.path.abspath(module_file_path)))
    except (TypeError, ValueError):
        return None

###################################################################################################
def load_module(
    module_path: str,  # Absolute path to the Python module file.
    module_cache: dict,  # Dictionary to store cached module information.
    fail_on_error: bool = False,  # If True, raises exception on error instead of returning error dict.
    init_class: str = None,  # Class name to instantiate from the loaded module, if provided.
    cmeta = None,  # CMeta instance to pass to Category initialization.
    suffix: str = None,  # Optional suffix for module name sanitization.
    self_meta: dict = None,  # Optional metadata dictionary to attach to the initialized object.
    dated: dict = None,  # The code of a dated entry: {'category_dir': the category's folder, 'entry': its name}.
    reader = None,  # What reads this code where its bytes must be the ones that a holder vouched for (see _READ_CODE).
):
    """
        Dynamically load a Python module from file path with caching support.

        Loads category API modules and manages them in a cache. Handles module naming
        sanitization and creates proper package structures for category modules.

        Args:
            module_path (str): Absolute path to the Python module file.
            module_cache (dict): Dictionary to store cached module information.
            fail_on_error (bool): If True, raises exception on error instead of returning error dict.
            category (bool): If True, initializes the Category class from the module.
            cmeta: CMeta instance to pass to Category initialization.
            suffix (str | None): Optional suffix for module name sanitization.

            init_class (str): Class name to instantiate from the loaded module, if provided.
            self_meta (dict): Optional metadata dictionary to attach to the initialized object.
            dated (dict | None): The module is the code of a category's DATED entry
                  (`<category>/ck/<entry>/api/v<N>.py`): it is loaded as a package of its own under the
                  category's package (`<category>_<uid>.api_at_<entry>`), beside the code of every other entry
                  and of the folder `api`, so that one process runs the code of several dates.
            reader: What reads the module and its helper modules (cmeta/protected.py, VouchedCode): they are made
                  from the bytes that it hands, a file for which it raises is not run, and no compiled copy is read
                  or written. Without one, the files are imported as always.
        Returns:
            dict: Dictionary with 'return': 0 and 'cache' containing module info,
                  or 'return' > 0 and 'error' on failure.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    import os, sys, importlib.util, importlib.machinery, re, hashlib, time

    def sanitize(
        name,  # Object or artifact name.
        suffix = None,  # Value for suffix.
    ):
        """
            Sanitize dynamic module/package names for safe Python imports.

            Args:
                name: Object or artifact name.
                suffix: Value for suffix.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """
        cleaned = re.sub(r'[^0-9a-zA-Z_]', '_', name)

        if re.match(r'^\d', cleaned):
            cleaned = "_" + cleaned

        if cleaned != name or cleaned.strip("_") == "":
            if suffix is None or suffix == '':
                suffix = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]

        if suffix is not None and suffix != '':
            cleaned = f"{cleaned}_{suffix}"

        return cleaned

    if not (reader.isfile(module_path) if reader is not None else os.path.isfile(module_path)):
        return _error(f'Module file not found: {module_path}', 16, None, fail_on_error)

    module_path = os.path.abspath(module_path)

    # A clear file of an artifact in a sealed-only repository counts for nobody (cmeta/protected.py), so it is not run
    # either: whoever may write the folder could put code there that then ran with the rights of a holder of the key.
    # Asked before the cache of modules: the repository may have become one since the module was loaded
    from .. import protected as _pr
    if not _pr.may_run(module_path):
        return _error(f'Module file not found: {module_path} - a clear file lies there, which its sealed-only repository '
                      f'does not count', 16, None, fail_on_error)

    module_dir = os.path.dirname(module_path)
    module_name = os.path.splitext(os.path.basename(module_path))[0]

    category_dir = os.path.dirname(module_dir)
    raw_cat = os.path.basename(category_dir)
    raw_pkg = os.path.basename(module_dir)

    cat_name = sanitize(raw_cat, suffix)
    pkg_name = sanitize(raw_pkg)

    if dated:
        # The code of a dated entry: the category's own package stays the one of its folder (what other code
        # imports from it by that name is found as before), and the entry's code is a package of its own inside
        # it - named by the entry, with a short hash of the name (two names that differ in a sign alone make two
        # packages). Its relative imports read the helper modules of the entry's own folder.
        category_dir = os.path.abspath(dated['category_dir'])
        entry = str(dated['entry'])
        cat_name = sanitize(os.path.basename(category_dir), suffix)
        pkg_name = 'api_at_' + re.sub(r'[^0-9a-zA-Z_]', '_', entry) + '_' + hashlib.sha1(entry.encode('utf-8')).hexdigest()[:8]

    full_package_name = f"{cat_name}.{pkg_name}"
    full_module_name = f"{full_package_name}.{module_name}"

    # A module of the engine's own package (category_api_v1.py: the base commands of every category) is
    # imported by its real name, once. Loaded by its path under a name made from its folders ("cmeta.cmeta.
    # category_api_v1"), its relative imports made a SECOND copy of the engine's modules in the process -
    # with a state of their own: the path lock's registries among them, so a soft lock asked for a folder
    # was unknown to the copy that wrote the artifacts
    engine_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    engine_module = os.path.normcase(module_dir) == os.path.normcase(engine_dir)
    if engine_module:
        full_package_name = __name__.rsplit('.', 2)[0]
        full_module_name = f"{full_package_name}.{module_name}"

    module_data = None
    if reader is not None and not engine_module:
        # Read through its reader on EVERY call - what lies in the folder now is weighed, not what lay there when
        # the module was loaded -, and loaded again where its bytes are other ones than the loaded module's
        try:
            module_data = reader.read(module_path)
        except Exception as e:
            return _error(f'the code at "{module_path}" is not run', 1, e, fail_on_error)
        timestamp = hashlib.sha256(module_data).hexdigest()
    else:
        timestamp = os.path.getmtime(module_path)

    if module_path in module_cache:
        cached = module_cache[module_path]
        if cached.get("timestamp") == timestamp and (engine_module or not _helpers_changed(cached, full_package_name, module_path, reader)):
            if reader is not None and init_class and type(self_meta) == dict:
                cached["initialized_class"].cmeta = self_meta       # (the meta counts as its reader hands it to THIS call)
            return {"return": 0, "cache": cached}

        # Loaded again (the module or one of its helpers changed on disk): the helper modules of its package are
        # forgotten first, so that its "from . import <helper>" reads them again from their files - else a running
        # process (a cserver) ran the new module with the helpers of before: "module ... has no attribute ..."
        if not engine_module:
            _forget_helpers(full_package_name, full_module_name)
            if reader is not None:
                _forget_read_code(full_package_name, full_module_name)

    try:
        if engine_module:
            module = importlib.import_module(full_module_name)

        else:
            # Ensure category package exists
            if cat_name not in sys.modules:
                spec = importlib.machinery.ModuleSpec(cat_name, loader=None, is_package=True)
                pkg = importlib.util.module_from_spec(spec)
                pkg.__path__ = [category_dir]
                sys.modules[cat_name] = pkg

            # Ensure api subpackage exists
            if full_package_name not in sys.modules:
                spec = importlib.machinery.ModuleSpec(full_package_name, loader=None, is_package=True)
                pkg = importlib.util.module_from_spec(spec)
                pkg.__path__ = [module_dir]
                sys.modules[full_package_name] = pkg

            if reader is not None:
                # Code that is read through a reader: the category's package and the package of this code find
                # their modules through it alone (a helper module, and what other code imports from the category
                # by the name of its package)
                _READ_CODE_OF_API.add(full_package_name)
                _read_code(cat_name, category_dir, reader)
                _read_code(full_package_name, module_dir, reader)
            elif _READ_CODE:
                # (a package that WAS read through a reader and is so no more - its repository vouches for no code
                # any longer - is an ordinary package again)
                for name, folder in ((cat_name, category_dir), (full_package_name, module_dir)):
                    if _READ_CODE.pop(name, None) is not None:
                        sys.modules[name].__path__ = [folder]

            if dated:
                # (said before the module runs: the class that it makes asks what its file belongs to)
                _DATED_CODE[os.path.normcase(module_path)] = {'category_dir': category_dir, 'entry': entry,
                                                              'folder': os.path.dirname(module_dir)}

            # Load the plugin module
            if reader is not None:
                spec = importlib.machinery.ModuleSpec(full_module_name, _read_code_finder.loader(module_path, reader, module_data),
                                                      origin = module_path)
            else:
                spec = importlib.util.spec_from_file_location(full_module_name, module_path)
            module = importlib.util.module_from_spec(spec)

            module.__package__ = full_package_name
            module.__file__ = module_path

            sys.modules[full_module_name] = module
            spec.loader.exec_module(module)

        cache_data = {
            "python_module": module,
            "timestamp": timestamp,
            "full_module_name": full_module_name,
            # the files of the helpers it imported, with their times: a changed helper loads it again
            "helpers": {} if engine_module else _helper_times(full_package_name, module_path, reader),
            "helpers_checked": time.monotonic(),
        }

        if init_class:
            cls = getattr(module, init_class)

            obj = cls(cm=cmeta)

            if self_meta is not None and type(self_meta) == dict:
                obj.cmeta = self_meta

            cache_data["initialized_class"] = obj

        module_cache[module_path] = cache_data
        return {"return": 0, "cache": cache_data}

    except Exception as e:
        if (dated or reader is not None) and not engine_module:
            # Nothing of a load that failed stays (a helper module with an error in it, or one that its reader
            # refused): the next call loads this code anew, and fails again until the file is mended - never the
            # code of before in its place
            module_cache.pop(module_path, None)
            _forget_helpers(full_package_name, full_module_name)
            sys.modules.pop(full_module_name, None)
            if reader is not None:
                _forget_read_code(full_package_name, full_module_name)

        return _error(f'Failed to import module {full_module_name} at "{module_path}"', 1, e, fail_on_error)

###################################################################################################
def find_command_func(
    category_api,  # Category API object instance.
    command: str,  # Command name string to search for.
):
    """
        Find command function in category API object.

        Searches for the command function using standard naming conventions:
        command_, command__, or command (in that order).

        Args:
            category_api: Category API object instance.
            command (str): Command name string to search for.

        Returns:
            dict: Dictionary with 'return': 0, 'func' (function object or None),
                  and 'func_name' (actual function name if found).

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    func = None

    for find_command in [command + '_', command + '__', command]:
        if hasattr(category_api, find_command):
           available_func = getattr(category_api, find_command)
           if callable(available_func):
               func = available_func
               break

    result = {'return':0, 'func': func}

    if func is not None:
        result['func_name'] = find_command

    return result

###################################################################################################
def get_func_properties(
    f,  # Function object to inspect.
):
    """
        Extract source code properties from a function object.

        Gets the source file path, line numbers, and API documentation text
        for a given function.

        Args:
            f: Function object to inspect.

        Returns:
            dict: Dictionary with 'return': 0 and properties including 'filename',
                  'start_line', 'end_line', and 'api_text'.

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    import inspect

    filename = inspect.getsourcefile(f) or inspect.getfile(f)
    lines, start_line = inspect.getsourcelines(f)
    end_line = start_line + len(lines) - 1

    r = get_api_text(lines, start_line)
    if r['return']>0: return r

    api_info = r['api_info']

    short_func_desc = ''
    j = api_info.find('"""')
    if j>0:
        x = api_info[j+3:].strip()
        if x.endswith('"""'):
            x = x[:-3]
        if len(x)>0:
            j = x.find('\n')
            short_func_desc = x[:j] if j>0 else x
            if short_func_desc.endswith('"""'):
                short_func_desc = short_func_desc[:-3]

    return {'return':0, 'func': f, 
                        'filename':filename, 
                        'lines': lines, 
                        'start_line':start_line, 
                        'end_line':end_line, 
                        'api_info':api_info, 
                        'short_func_desc': short_func_desc}
    

###################################################################################################
def find_func_definition(
    obj,  # Object instance to search for the function.
    name: str,  # Name of the function to find.
):
    """
        Find function definition in an object by name.

        Locates a function by name in an object's class, unwraps decorators,
        and extracts its source code properties.

        Args:
            obj: Object instance to search for the function.
            name (str): Name of the function to find.

        Returns:
            dict: Dictionary with 'return': 0 and function properties on success,
                  or 'return': 1 and 'error' if function not found.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    import inspect

    func = getattr(obj.__class__, name, None)
    if func is None:
        return {'return':1, 'error':f'function "{name}" not found in {obj.__class__.__name__}'}

    # Unwrap in case it's decorated
    func = inspect.unwrap(func)

    return get_func_properties(func)



###################################################################################################
def get_api_info(
    category_api,  # The category API object.
    command: str,  # The command name.
    full_command: str,  # Full command string.
    control_params_desc = None,  # Control parameters description.
    category_apis: list = [],  # List of category APIs.
):
    """
        Extract function definition and docstring for API information.

        Args:
            category_api: The category API object.
            command (str): The command name.
            full_command (str): Full command string.
            control_params_desc: Control parameters description.
            category_apis (list): List of category APIs.

        Returns:
            dict: Dictionary with 'return': 0 and 'api_info' string for success,
                  or 'return' > 0 and 'error' for errors.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    
    r = find_func_definition(category_api, command)
    if r['return'] > 0: 
        return r

    lines = r['lines']
    start_line = r['start_line']
    end_line = r['end_line']
    filename = r['filename']

    x = f'for "{full_command}" ' if full_command != '' else ''

    api_info = f'Python API {x}({filename}:{start_line}-{end_line}):\n'

    r = get_api_text(lines, start_line)
    if r['return']>0: return r

    api_info += r['api_info']

    # Extract redirects
    for line in api_info.split('\n'):
        linex = line.strip()

        func = ''

        xcategory_api = category_api

        if linex.startswith('@base.'):
            func = linex[6:]
            xcategory_api = category_apis[-1]['code']

        elif linex.startswith('@self.'):
            func = linex[6:]
            if func == command:
                func = ''

        if func!='':
            j = func.find('(')
            if j>0:
                func = func[:j]

            r = get_api_info(xcategory_api, func, '', category_apis = category_apis)
            if r['return']>0: return r

            api_info += '\n' + r['api_info']

    if control_params_desc is not None:
        r = print_params_help(control_params_desc)
        if r['return']>0: return r

        api_info += '\nCommon CLI flags (remove -- from keys for the Python API):\n'
        api_info += '\n' + r['params_info']

    return {'return':0, 'api_info': api_info}

###################################################################################################
def get_api_text(
    lines: list,  # List of source code lines.
    start_line: int,  # Starting line number.
):
    """
        Extract API text from function source lines.

        Parses function definition and docstring from source code lines.

        Args:
            lines (list): List of source code lines.
            start_line (int): Starting line number.

        Returns:
            dict: Dictionary with 'return': 0 and 'api_info' containing formatted text.

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    api_info = ''

    # Add function definition lines
    func_def_lines = []
    docstring_lines = []
    found_def = False
    found_docstring = False

    for line in lines:
        stripped = line.strip()

        if not found_def and (stripped.startswith('def ') or stripped.startswith('async def ')):
            found_def = True
            func_def_lines.append(line)
            continue

        if found_def and not found_docstring:
            # Check for docstring immediately after function definition
            if stripped.startswith('"""'):
                found_docstring = True
                docstring_lines.append(line)
                if len(stripped)>3 and stripped.endswith('"""'):
                    break
                continue

            func_def_lines.append(line)
              
        if found_docstring:
            docstring_lines.append(line)
            if stripped.endswith('"""') and len(stripped) > 3:
                break
            elif stripped == '"""':
                break
#        elif found_def and not found_docstring:
#            # If not a docstring, break after function definition line
#            break

    if func_def_lines:
        api_info += "\n"
        for l in func_def_lines:
            api_info += l
    if docstring_lines:
        api_info += "\n"
        for l in docstring_lines:
            api_info += l

    return {'return': 0, 'api_info': api_info}

###################################################################################################
def flush_input():
    """
        Flush stdin buffer on Unix/Linux/Mac and Windows.

        Clears any pending keyboard input from the stdin buffer.

        Args:
            None.
        Returns:
            dict: Operation result.
        Raises:
            Exception: Propagated runtime errors, if any.
    """
    import os, sys

    if os.name == 'posix':  # Unix/Linux/Mac
        import termios
        termios.tcflush(sys.stdin, termios.TCIFLUSH)
    elif os.name == 'nt':  # Windows
        import msvcrt
        while msvcrt.kbhit():
            msvcrt.getch()

    return

###################################################################################################
def read_hidden(
        prompt: str = 'Password: ',  # The text before the input.
        mask: str = '*',             # What is shown for each character ('' shows nothing).
        stream = None,               # Where the prompt and the mask go (default: the standard output).
        getch = None,                # A function that returns the next character (for tests; default: the console's).
    ):
    """
        Read a password, a token or a key from the console, showing a mask character for every character
        typed or pasted (getpass shows nothing): Backspace takes the last character away, Escape or Ctrl-U
        takes everything away to start again, Enter ends, Ctrl-C stops. Without a console (the input is a
        pipe or a file) the value is read as a line and nothing is shown, as getpass does. The standard
        library alone: msvcrt on Windows, termios on Linux and macOS.

        Args:
            prompt (str): The text before the input.
            mask (str): What is shown for each character; '' shows nothing.
            stream: Where the prompt and the mask go; the standard output when None.
            getch: A function that returns the next character; the console's when None (tests give one).
        Returns:
            str: What was typed, without the final newline.
        Raises:
            KeyboardInterrupt: Ctrl-C.
            EOFError: The input ended before a line (Ctrl-D on an empty input, a pipe at its end).
    """
    import sys

    out = stream if stream is not None else sys.stdout

    def show(text):
        out.write(text)
        out.flush()

    if getch is None:
        if not console_input():
            # No console (a pipe, a file, the null device): a line, nothing shown
            show(prompt)
            line = sys.stdin.readline() if sys.stdin is not None else ''
            if line == '':
                show('\n')
                raise EOFError('the input ended before a line')
            show('\n')
            return line.rstrip('\r\n')
        reader = _console_reader()
        if reader is None:
            # A Python without msvcrt / termios (the modules getpass itself is built on): getpass's prompt,
            # nothing shown, every character kept
            import getpass
            return getpass.getpass(prompt, stream = stream)
        getch, console = reader
    else:
        import contextlib
        console = contextlib.nullcontext()

    chars = []
    show(prompt)
    with console:
        while True:
            ch = getch()
            if ch in ('\r', '\n'):
                break
            if ch == '\x03':
                show('\n')
                raise KeyboardInterrupt
            if ch == '' or (ch == '\x04' and not chars):
                show('\n')
                raise EOFError('the input ended before a line')
            if ch in ('\x08', '\x7f'):                     # Backspace: the last character away
                if chars:
                    chars.pop()
                    if mask:
                        show('\b \b' * len(mask))
                continue
            if ch in ('\x1b', '\x15'):                     # Escape or Ctrl-U: everything away
                if mask and chars:
                    show('\b \b' * (len(mask) * len(chars)))
                chars.clear()
                continue
            if ch == '\x00' or ch < ' ':                   # a special key or another control character: dropped
                continue
            chars.append(ch)
            if mask:
                show(mask)
    show('\n')
    return ''.join(chars)


def console_input():
    """
        Whether a person can be asked at the console: the standard input is a console - not a pipe, a file or
        the null device. On Windows the null device answers isatty() with True (it is a character device), so
        there the console itself is asked (GetConsoleMode): a command started with its input closed is never
        left waiting for a key that nobody types.

        Returns:
            bool: True when the standard input is a console.
    """
    import sys

    try:
        if sys.stdin is None or not sys.stdin.isatty():
            return False
        if os.name != 'nt':
            return True

        import ctypes
        import msvcrt

        mode = ctypes.c_ulong()
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))
        return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))

    except (OSError, ValueError, AttributeError, ImportError):
        return False


def _console_reader():
    """
        The console's next-character function and the context that puts the console in the mode it needs:
        on Windows the console's key events (_windows_key_events: à is a letter, a key without a character
        '\x00'), else getwch (a special key's two codes dropped); on Linux and macOS cbreak mode on the standard
        input (no echo, no line buffering, Ctrl-C still a signal), one UTF-8 character per call, an escape
        sequence (an arrow key) dropped as a whole - a lone Escape stays Escape.
    """
    import contextlib
    import sys

    if os.name == 'nt':
        reader = _windows_key_events()
        if reader is not None:
            return reader

        try:
            import msvcrt                                  # part of every Python on Windows
        except ImportError:
            return None

        # Only when the console's key events cannot be read (they always can when console_input() says yes): getwch
        # gives a special key as '\x00' or '\xe0' and its code, and the letter à (U+00E0) as '\xe0' too - it is
        # taken here as a special key, and the key after it is lost (cMeta from 0.43 until 2026-12-15 always read this way).
        def getch():
            ch = msvcrt.getwch()
            if ch in ('\x00', '\xe0'):                     # a special key: its code follows
                msvcrt.getwch()
                return '\x00'
            return ch

        return getch, contextlib.nullcontext()

    try:
        import select
        import termios                                     # part of every Python on Linux and macOS
        import tty
    except ImportError:                                    # a Python built without them: no masked reading
        return None

    fd = sys.stdin.fileno()

    @contextlib.contextmanager
    def cbreak():
        old = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            yield
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

    def pending(seconds):
        return bool(select.select([fd], [], [], seconds)[0])

    def getch():
        first = os.read(fd, 1)
        if first == b'':
            return ''
        b = first[0]
        more = 0 if b < 0x80 else 1 if b < 0xE0 else 2 if b < 0xF0 else 3
        data = first + b''.join(os.read(fd, 1) for _ in range(more))
        ch = data.decode('utf-8', 'replace')
        if ch == '\x1b' and pending(0.05):                 # an escape sequence: dropped as a whole
            while pending(0.02):
                os.read(fd, 1)
            return '\x00'
        return ch

    return getch, cbreak()

############################################################
def _windows_key_events():
    """
        The console's keys on Windows read as key events (ReadConsoleInputW), each with the character it gives:
        the letter à (U+00E0, the key "0" of a French keyboard) is a letter, where msvcrt.getwch() gives it as
        '\xe0' - the same code as the first half of an arrow key - and cMeta before 2026-12-15 lost it with the key
        after it. A key that gives no character (an arrow, Shift, F1) is '\x00'; a key held down gives its
        character as often as it repeats; a character typed with Alt on the number pad comes when Alt is let go;
        a character outside the BMP (two UTF-16 halves, an emoji) comes whole. While the value is read the
        console gives keys, not lines: no echo, Ctrl-C a key ('\x03'), no VT sequences (an arrow would come as
        Escape and letters); its mode is put back after. The standard library alone (ctypes).

        Returns:
            tuple or None: (getch, the context that sets the console's mode), or None when the standard input
            is not a console that can be read that way.
    """
    import contextlib
    import ctypes
    import sys
    from ctypes import wintypes

    try:
        import msvcrt
        k32 = ctypes.WinDLL('kernel32', use_last_error = True)
        handle = wintypes.HANDLE(msvcrt.get_osfhandle(sys.stdin.fileno()))
        mode = wintypes.DWORD()
        if not k32.GetConsoleMode(handle, ctypes.byref(mode)):
            return None
    except Exception:
        return None

    class KEY_EVENT_RECORD(ctypes.Structure):
        _fields_ = [('bKeyDown', wintypes.BOOL), ('wRepeatCount', wintypes.WORD), ('wVirtualKeyCode', wintypes.WORD),
                    ('wVirtualScanCode', wintypes.WORD), ('UnicodeChar', wintypes.WCHAR),
                    ('dwControlKeyState', wintypes.DWORD)]

    class EVENT(ctypes.Union):
        _fields_ = [('KeyEvent', KEY_EVENT_RECORD), ('_size', ctypes.c_byte * 16)]

    class INPUT_RECORD(ctypes.Structure):
        _fields_ = [('EventType', wintypes.WORD), ('Event', EVENT)]

    KEY_EVENT, VK_MENU = 0x0001, 0x12
    # processed input (Ctrl-C a signal), line input, echo, virtual terminal input: all off while a value is read
    OFF = 0x0001 | 0x0002 | 0x0004 | 0x0200

    waiting = []

    def unit():
        """The next UTF-16 unit a key gives ('\x00' for a key without a character; '' when the console ends)."""
        while True:
            if waiting:
                return waiting.pop(0)
            record = INPUT_RECORD()
            read = wintypes.DWORD()
            if not k32.ReadConsoleInputW(handle, ctypes.byref(record), 1, ctypes.byref(read)):
                return ''
            if read.value != 1 or record.EventType != KEY_EVENT:
                continue                                   # the mouse, a resize, the focus: not keys
            key = record.Event.KeyEvent
            ch = key.UnicodeChar or '\x00'
            if key.bKeyDown:
                if ch != '\x00':
                    waiting.extend([ch] * (max(1, key.wRepeatCount) - 1))
                return ch
            if key.wVirtualKeyCode == VK_MENU and ch != '\x00':
                return ch                                  # Alt let go after a number on the pad: its character

    def getch():
        ch = unit()
        if '\ud800' <= ch <= '\udbff':                     # the first half of a character outside the BMP
            low = unit()
            if '\udc00' <= low <= '\udfff':
                return (ch + low).encode('utf-16-le', 'surrogatepass').decode('utf-16-le')
            waiting.insert(0, low)
            return '\x00'                                 # a half alone is no character
        if '\udc00' <= ch <= '\udfff':
            return '\x00'
        return ch

    @contextlib.contextmanager
    def keys_not_lines():
        old = mode.value
        k32.SetConsoleMode(handle, old & ~OFF)
        try:
            yield
        finally:
            k32.SetConsoleMode(handle, old)

    return getch, keys_not_lines()


def hidden_as_before(value):
    """
        A value typed at read_hidden() as cMeta 0.43 until 2026-12-15 kept it on Windows: every letter à (U+00E0) left
        out together with the character typed after it (msvcrt.getwch() gives à with the code of an arrow key's
        first half). A passphrase made at that time with an à opens with this; the one typed today is whole.

        Args:
            value (str): What was typed, whole.
        Returns:
            str or None: The value as it was kept then, or None when it has no à (it was kept the same).
    """
    if not value or '\xe0' not in value:
        return None
    kept = []
    skip = 0
    for ch in value:
        if skip:
            skip -= 1
            continue
        if ch == '\xe0':
            skip = 1
            continue
        kept.append(ch)
    return ''.join(kept)

############################################################
def no_window_flags():
    """
        On Windows, the creation flag that keeps a child from opening a console window when this process has no
        console of its own (a server started detached, a service): without it every ssh or shell a page runs
        flashes a window on the desktop (the cserver's /screens page, 2026-10-26). 0 elsewhere, and 0 when this
        process has a console (the child shares it, as before). Only for a child whose output is captured: a child
        that inherits the standard handles must keep them (with the flag it prints into its hidden console and the
        output is lost - `cx host run` printed nothing, 2026-10-26).

        Returns:
            int: The creationflags value to add.
    """
    if os.name != 'nt':
        return 0
    try:
        import ctypes
        if ctypes.windll.kernel32.GetConsoleWindow():
            return 0
    except Exception:
        return 0
    import subprocess
    return getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)


############################################################
def prefer_speed():
    """
        On Windows, this process out of the power throttling (EcoQoS) Windows applies to a process it takes for
        background work: a server's worker process that waits between requests ran on the efficiency cores at a
        low clock and answered ~3x slower than back to back (the same answer 55 ms, then 182 ms a second apart;
        63 ms once opted out - a Core Ultra laptop on the Balanced plan, 2026-11-04). SetProcessInformation with
        ProcessPowerThrottling: the execution-speed bit under the process's control and off - Microsoft's way for a
        process to say it needs speed; it still sleeps when idle. Nothing happens elsewhere (Linux has no such
        policy; macOS has QoS classes for launchd jobs), nor on a Windows without the call, nor when
        CMETA_POWER_THROTTLING=yes asks to leave the OS policy in place.

        Returns:
            bool: True when the setting was applied.
    """
    if os.name != 'nt' or os.environ.get('CMETA_POWER_THROTTLING', '').strip().lower() in ('yes', 'on', 'true', '1'):
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESS_POWER_THROTTLING_STATE(ctypes.Structure):
            _fields_ = [('Version', wintypes.ULONG), ('ControlMask', wintypes.ULONG), ('StateMask', wintypes.ULONG)]

        # version 1; PROCESS_POWER_THROTTLING_EXECUTION_SPEED (0x1) controlled here, and off
        state = PROCESS_POWER_THROTTLING_STATE(1, 0x1, 0)
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel32.SetProcessInformation.restype = wintypes.BOOL
        # 4 = ProcessPowerThrottling (PROCESS_INFORMATION_CLASS)
        return bool(kernel32.SetProcessInformation(kernel32.GetCurrentProcess(), 4, ctypes.byref(state), ctypes.sizeof(state)))
    except Exception:
        return False


def script_env_line(
    name: str,  # The variable.
    value: str,  # Its value; with packed, the part in front of the variable's own value before.
    packed: bool = False,  # The value ends with the variable's own value before (written %NAME% / ${NAME}).
    windows: bool = None,  # A .bat (True) or a .sh (False); None: this system's kind.
):
    """
        The line of a script that sets a variable, its value quoted for the script's shell so that it keeps its
        text: set "NAME=VALUE" with each "%" doubled in a .bat (the quotes protect & | < > ^); export NAME='VALUE'
        in a .sh (nothing in single quotes is expanded: $, `, \\, " stay as they are).

        Returns:
            str: The line, without its end of line.
    """

    if windows is None:
        windows = os.name == 'nt'

    value = '' if value is None else str(value)

    if windows:
        text = value.replace('%', '%%')
        if packed:
            text += f'%{name}%'
        return f'set "{name}={text}"'

    import shlex

    text = shlex.quote(value) if value != '' or not packed else ''
    if packed:
        text += '"${' + name + '}"'
    return f'export {name}={text}'


def open_interactive_shell(
    env: dict,  # The variables of the shell.
    prompt: str = '',  # A mark in front of its prompt ("cmeta" gives "(cmeta) "); empty: the shell as it is.
    with_error: bool = False,  # Return (exit code, error text) instead of the exit code alone.
):
    """
        An interactive shell of this system in the current folder with these variables: cmd.exe on Windows, $SHELL
        (else /bin/sh) elsewhere. With a prompt mark: cmd.exe gets PROMPT, bash a start-up file that reads
        ~/.bashrc first, zsh a ZDOTDIR whose files read the user's own first, another shell PS1; and CMETA_SHELL. A
        POSIX shell is then started with -i: interactive (its start-up files, its prompt) even when its input is not a
        terminal.

        Returns:
            int: The shell's exit code (-1 when it could not be started); with with_error, (code, error text).
    """

    import subprocess
    import tempfile
    import shutil

    env = dict(env or {})
    folder = None

    if os.name == 'nt':
        shell_cmd = ['cmd.exe']
        if prompt:
            env['CMETA_SHELL'] = prompt
            env['PROMPT'] = '(' + prompt.replace('$', '$$') + ') ' + env.get('PROMPT', '$P$G')
    else:
        shell = os.environ.get('SHELL', '/bin/sh')
        shell_cmd = [shell]
        if prompt:
            env['CMETA_SHELL'] = prompt
            mark = '(' + prompt + ') '
            quoted = mark.replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$').replace('`', '\\`')
            name = os.path.basename(shell)
            try:
                if name == 'bash':
                    folder = tempfile.mkdtemp(prefix = 'cmeta-shell-')
                    rc = os.path.join(folder, 'bashrc')
                    with open(rc, 'w', encoding = 'utf-8', newline = '\n') as f:
                        # what an interactive bash reads by itself (--rcfile replaces both)
                        f.write('[ -f /etc/bash.bashrc ] && . /etc/bash.bashrc\n')
                        f.write('[ -f "$HOME/.bashrc" ] && . "$HOME/.bashrc"\n')
                        f.write(f'PS1="{quoted}${{PS1}}"\n')
                    shell_cmd = [shell, '--rcfile', rc, '-i']
                elif name == 'zsh':
                    folder = tempfile.mkdtemp(prefix = 'cmeta-shell-')
                    with open(os.path.join(folder, '.zshenv'), 'w', encoding = 'utf-8', newline = '\n') as f:
                        f.write('[ -f "$HOME/.zshenv" ] && . "$HOME/.zshenv"\n')
                    with open(os.path.join(folder, '.zshrc'), 'w', encoding = 'utf-8', newline = '\n') as f:
                        f.write('ZDOTDIR="$HOME"\n[ -f "$HOME/.zshrc" ] && . "$HOME/.zshrc"\n')
                        f.write(f'PROMPT="{quoted}${{PROMPT}}"\n')
                    env['ZDOTDIR'] = folder
                    shell_cmd = [shell, '-i']
                else:
                    env['PS1'] = mark + env.get('PS1', '$ ')
                    shell_cmd = [shell, '-i']
            except OSError:
                env['PS1'] = mark + env.get('PS1', '$ ')

    import sys

    # what this process printed comes before what the shell prints
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except Exception:
            pass

    code, error = -1, ''
    try:
        code = subprocess.run(shell_cmd, env = env).returncode
    except OSError as e:
        error = f'the shell {shell_cmd[0]} could not be started: {e}'
    finally:
        if folder:
            shutil.rmtree(folder, ignore_errors = True)

    return (code, error) if with_error else code


def run(
    cmd: str,  # Command to execute.
    cmds: list = None,  # Command to execute.
    work_dir: str = None,  # Working directory.
    env: dict = None,  # 2nd (current) env to update global ENV.
    envs: dict = None,  # 1st level of env to update global ENV.
    genv: dict = None,  # Global ENV (force in the end).
    os_env: dict = os.environ,  # Environment variables to inject into the subprocess.
    capture_output: bool = False,  # False by default.
    text_cmd: str = 'RUN',  # Text prefix for command display.
    timeout: int = None,  # None by default. A command that runs longer is stopped with every process it started (returncode -1).
    verbose: bool = False,  # If True, print extra info.
    hide_in_cmd: list = None,  # List of keys in CMD to hide (for secrets).
    hide_in_env: list = None,  # List of keys in ENV to hide (for secrets).
    save_script: str = '',  # Save script for reproducibility.
    run_script: bool = False,  # Run created script (useful for pipes).
    script_prefix: str = '',  # Add prefix string to script.
    skip_run: bool = False,  # If True, skip run.
    print_cmd: bool = False,  # If True, force print CMD.
    con: bool = False,  # If True, enable console output.
    fail_on_error: bool = False,  # If True, raise exception on error.
    logger = None,  # Optional logger for debug messages.
    space = '',  # Optional indentation prefix for console output formatting.
    capture_env: bool = False,  # If True, capture and return environment changes produced by the command.
    print_env_keys: list = None,  # Environment variable keys to print after execution.
    print_extra_line: bool = False,  # If True, print an extra blank line in console output.
    print_cur_dir: bool = False, # If True, print current directory before running command.
    open_shell: bool = False, # Open shell instead of running a command.
    open_shell_after: bool = False, # Open shell after running a command.
    pack_existing_env_values: bool = False, # If part of new value is the same as value in existing env, 
                                            # substitute it with new:${key}
    print_env_with_os_sep_on_new_lines: bool = True, # If True, separate env print with os sep on new lines
    skip_print_env: bool = False, # If True, skip printing ENV even in verbose
    open_shell_instead: bool = False, # Open an interactive shell INSTEAD of running the commands (they are printed).
    shell_prompt: str = '', # A mark in front of the prompt of a shell opened by open_shell* (e.g. "cmeta").
):
    """
        Run CMD with environment.

        Args:
            cmd (str): Command to execute.
            cmds (list | None): Sequence of commands to execute instead of ``cmd``.
            work_dir (str | None): Working directory.
            env (dict | None): 2nd (current) env to update global ENV.
            envs (dict | None): 1st level of env to update global ENV.
            genv (dict | None): Global ENV (force in the end).
            capture_output (bool): False by default.
            text_cmd (str): Text prefix for command display.
            timeout (int | None): None by default. A command that runs longer is stopped with every process
                it started (returncode -1, 'timed_out': True): its process group on Linux and macOS (SIGTERM,
                then SIGKILL after RUN_STOP_GRACE_SECONDS), its Job Object on Windows.
            verbose (bool): If True, print extra info.
            hide_in_cmd (list | None): List of keys in CMD to hide (for secrets).
            hide_in_env (list | None): List of keys in ENV to hide (for secrets).
            save_script (str): Save script for reproducibility.
            run_script (bool): Run created script (useful for pipes).
            script_prefix (str): Add prefix string to script.
            skip_run (bool): If True, skip run.
            print_cmd (bool): If True, force print CMD.
            con (bool): If True, enable console output.
            fail_on_error (bool): If True, raise exception on error.
            logger: Optional logger for debug messages.

            os_env (dict): Environment variables to inject into the subprocess.
            space: Optional indentation prefix for console output formatting.
            capture_env (bool): If True, capture and return environment changes produced by the command.
            print_env_keys (list): Environment variable keys to print after execution.
            print_extra_line (bool): If True, print an extra blank line in console output.
            print_cur_dir (bool): If True, print current directory before running command.
            open_shell (bool): Open an interactive shell with the command's variables, in its folder, BEFORE the
                command; when the shell exits, the command runs as usual (unless skip_run).
            open_shell_after (bool): Open an interactive shell after the command finishes.
            pack_existing_env_values (bool): Replace repeated existing environment values with variable references.
            print_env_with_os_sep_on_new_lines (bool): Print path-like environment values one entry per line.
            skip_print_env (bool): Suppress environment output even in verbose mode.
            open_shell_instead (bool): Open an interactive shell with the command's variables, in its folder,
                INSTEAD of running the commands: they are printed first, nothing else runs. The returncode is
                the shell's exit code ('shell': True in the result).
            shell_prompt (str): A mark put in front of the prompt of a shell that open_shell, open_shell_after or
                open_shell_instead opens: "(<mark>) " (cmd.exe: PROMPT; bash and zsh: after their own start-up
                files; another shell: PS1). The shell also gets CMETA_SHELL=<mark>. Empty: the shell as it is.

            A script that save_script writes sets each variable with its value quoted for its shell
            (set "K=V" with "%" doubled in a .bat; export K='V' in a .sh), so that a value with a space, a
            quote, "&", "|", "<", ">", "^", "%" or "$" keeps its text.

        Returns:
            dict: Unified output with 'return', 'returncode', 'stdout', 'stderr'; with a timeout also
                'timed_out' (True when the timeout stopped the command - the returncode -1 alone does not
                say so: it is also the code of a command that cannot be started, and of SIGHUP).

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    import subprocess
    import os
    import platform

    if not con: verbose = False

    cur_dir = os.getcwd()

    if work_dir is not None:
        if not os.path.isdir(work_dir):
            return {'return':1, 'error':f'Directory doesn\'t exist: {work_dir}'}
        os.chdir(work_dir)

    cur_dir2 = os.getcwd()

    # Initialize mutable defaults
    if env is None:
        env = {}
    if envs is None:
        envs = {}
    if genv is None:
        genv = {}
    if hide_in_cmd is None:
        hide_in_cmd = []
    if hide_in_env is None:
        hide_in_env = []

    # Just in case, check if input comes from CMD
    if timeout is not None:
        timeout = int(timeout)

    bat_ext = '.bat' if os.name == 'nt' else '.sh'

    if run_script:
        if save_script == '':
            save_script = 'cmeta-run' + bat_ext

    if save_script and save_script.endswith('{{file_ext_bat}}'):
        save_script = save_script.replace('{{file_ext_bat}}', bat_ext)

    cur_env = {} if not os_env else os_env.copy()

    for e in [envs, env, genv]:
        for k in e:
            v = e[k]

            if type(v) == list:
                v = os.pathsep.join(v)
            elif v is not None:
                v = str(v)

            if k.startswith('+'):
                if v != '' and v is not None:
                    k = k[1:].strip()
                    v1 = cur_env.get(k, '')
                    if v1 != '':
                        if not v.endswith(os.pathsep):
                            v += os.pathsep
                        v += v1
                else:
                    v = None

            if v is not None:
                cur_env[k] = v

    temp_file_to_collect_env = None
    if capture_env and cmds:
        return {'return':1, 'error': 'capture env doesn\'t work with CMDs'}

    if capture_env and cmd:
        r = files.gen_temp_filepath()
        if r['return']>0: return r
        temp_file_to_collect_env_before = r['filepath']

        r = files.gen_temp_filepath()
        if r['return']>0: return r

        temp_file_to_collect_env_after = r['filepath']

        x = 'set' if os.name == 'nt' else 'env'

        xcmd = f'{x} > {temp_file_to_collect_env_before} && '

        if cmd != '':
            xcmd += cmd + ' && '

        xcmd += f'{x} > {temp_file_to_collect_env_after}'

        cmd = xcmd

    if not cmds and cmd:
        cmds = [cmd]

    env1 = '%' if platform.system() == "Windows" else '${'
    env2 = '%' if platform.system() == "Windows" else '}'

    print_env = {}
    # What a saved script sets: the value, and whether its end is the variable's own value before (packed)
    script_env = {}
    if print_env_keys is None:
        print_env_keys = cur_env.keys()

    for k in print_env_keys:
        if k in cur_env:
            v = str(cur_env[k])
            if k not in os_env or str(os_env[k]) != str(v):
               script_env[k] = (v, False)
               if pack_existing_env_values and k in os_env:
                  vv = str(os_env[k])
                  j = v.find(vv)
                  if j>=0:
                     script_env[k] = (v[:j], True)
                     v = v[:j] + env1 + k + env2
               print_env[k] = v

    script = ''
    if save_script != '':
        script = '@echo off\n' if os.name == 'nt' else '#!/bin/bash\n'


        cur_dir2 = files.quote_path(cur_dir2)
        x = '/d ' if os.name == 'nt' else ''
        script += f'\ncd {x}{cur_dir2}\n'

        if script_prefix != '':
            script += '\n' + script_prefix

    if len(print_env) > 0:
        if verbose and not skip_print_env:
            print('')

        if save_script != '':
            script += '\n'

        for k in sorted(print_env):
            v = print_env[k]

            if verbose and not skip_print_env:
                vx = v if k not in hide_in_env else '***'

                if print_env_with_os_sep_on_new_lines and os.pathsep in vx:
                    print(f'{space}ENV {k}:')

                    for x in vx.split(os.pathsep):
                        if x:
                            print (f'{space}      - {x}')

                else:
                    print(f'{space}ENV {k}={vx}')

            if save_script != '':
                value, packed = script_env.get(k, (v, False))
                script += script_env_line(k, value, packed) + '\n'

        if save_script != '':
            script += '\n'

    returncode = 0
    stdout = ''
    stderr = ''

    # Hide secrets from CMD
    _cmds = []
    for xcmd in cmds:
        for h in hide_in_cmd:
            j = xcmd.find(h)
            if j >= 0:
                j1 = xcmd.find(' ', j + len(h))
                if j1 < 0:
                    j1 = len(xcmd)
                if j1 >= 0:
                    xcmd = xcmd[:j+len(h)] + '***' + xcmd[j1:]

        _cmds.append(xcmd)

    cmds = _cmds


    if verbose and print_cur_dir:
        print('')
        print (f'{space}PWD: {cur_dir}')


    if verbose or print_cmd:
        print('')

        if skip_run:
            for _cmd in cmds:
                print (f'{space}SKIP {_cmd}')


    if save_script is not None and save_script != '':
        for _cmd in cmds:
            script += _cmd + '\n'

        # Note: This assumes utils.save_txt exists in your codebase
        # You may need to import or implement this function
        r=files.write_file(save_script, script, fail_on_error=fail_on_error, logger=logger, file_format="text")
        if r['return'] > 0:
            return r

    if run_script:
        if os.name == 'nt':
            cmd = f'call {save_script}'
        else:
            x = '' if save_script.startswith('.') or save_script.startswith('/') else '. ./'
            cmd = f'bash -c "{x}{save_script}"'

        if verbose:
            x = 'SKIP ' if skip_run else ''
            print('')
            print(f'{space}{x}{text_cmd} {cmd}')

    is_windows = os.name == 'nt'

    if open_shell:
        if con:
            print ('')
            print (f'{space}INFO: Opening shell for testing and debugging. Exiting shell will resume cMeta workflow execution:')
            print ('')

        open_interactive_shell(cur_env, shell_prompt)

        if con:
            print ('')
            print (f'{space}INFO: Returned to cMeta workflow. Continue executing ...')
            print ('')

    _result = {'return':0}

    returncode = 0

    if open_shell_instead:
        # A shell INSTEAD of the commands: they are printed, the person runs them (or anything else) and the
        # shell's exit code is the returncode
        if con:
            print ('')
            print (f'{space}INFO: a shell instead of the command(s) below, with their variables, in {cur_dir2}:')
            for _cmd in cmds:
                print (f'{space}  {_cmd}')
            print (f'{space}INFO: exit the shell to go on (its exit code is taken as the return code)')
            print ('')

        returncode, error = open_interactive_shell(cur_env, shell_prompt, with_error = True)

        if con:
            print ('')
            print (f'{space}INFO: back from the shell (exit code {returncode})')
            print ('')

        _result['returncode'] = returncode
        _result['stdout'] = ''
        _result['stderr'] = error
        _result['cur_env'] = cur_env
        _result['cmd'] = cmds[-1] if cmds else ''
        _result['shell'] = True

    elif not skip_run:
        for _cmd in cmds:
            if con and (verbose or print_cmd):
                print (f'{space}{text_cmd} {_cmd}')

            if con and print_extra_line:
                print ('')

            # Whether this command was stopped by the timeout: said explicitly - the return code -1 is also the
            # code of a command that cannot be started, and on Linux and macOS of one ended by SIGHUP
            timed_out = False

            try:
                use_popen = (timeout is not None and not is_windows)

                if use_popen:
                    # ----- UNIX: custom Popen + process group handling -----
                    import signal
                    # A session of its own (setsid in the child, as preexec_fn=os.setsid did - without
                    # running Python code between fork and exec, which can deadlock a program with threads)
                    process = subprocess.Popen(
                        _cmd,
                        stdout=subprocess.PIPE if capture_output else None,
                        stderr=subprocess.PIPE if capture_output else None,
                        shell=True,
                        env=cur_env,
                        start_new_session=True
                    )

                    try:
                        stdout, stderr = process.communicate(timeout=timeout)
                        returncode = process.returncode

                    except subprocess.TimeoutExpired:
                        _stop_process_group(process.pid, process)
                        stdout, stderr = process.communicate()
                        returncode = -1
                        timed_out = True

                    # bytes in, text out: never a decode error, whatever the machine's language
                    stdout, stderr = decode_output(stdout), decode_output(stderr)

                else:
                    # ----- Windows with timeout: delegate to your wrapper -----
                    if timeout is not None and is_windows:
                        timeout_info = {}
                        returncode, stdout, stderr = run_command_with_timeout_tree_kill_on_windows(
                            cmd=_cmd,
                            capture_output=capture_output,
                            cur_env=cur_env,
                            timeout=timeout,
                            shell=True,
                            text=False,
                            timeout_info=timeout_info,
                        )
                        timed_out = timeout_info.get('timed_out', False)
                        stdout, stderr = decode_output(stdout), decode_output(stderr)

                    # ----- Normal subprocess.run (any OS) -----
                    else:
                        result = subprocess.run(
                            _cmd,
                            capture_output=capture_output,
                            shell=True,
                            env=cur_env,
                            timeout=timeout,
                            creationflags=no_window_flags() if capture_output else 0,
                        )
                        returncode = result.returncode
                        stdout = decode_output(result.stdout) if capture_output else ''
                        stderr = decode_output(result.stderr) if capture_output else ''

            except Exception as e:
                stdout = ''
                stderr = format(e)
                returncode = -1
                                   
            if returncode != 0 and stderr != '' and verbose:
                 print ('')
                 print (f'{space}WARNING: Command failed: {stderr}')

            _result['returncode'] = returncode
            _result['stdout'] = stdout
            _result['stderr'] = stderr
            _result['cur_env'] = cur_env
            _result['cmd'] = _cmd

            if timeout is not None:
                _result['timed_out'] = timed_out

            if returncode != 0:
                break

    if open_shell_after:
        if con:
            print ('')
            print (f'{space}INFO: Opening shell for testing and debugging. Exiting shell will resume cMeta workflow execution:')
            print ('')

        open_interactive_shell(cur_env, shell_prompt)

        if con:
            print ('')
            print (f'{space}INFO: Returned to cMeta workflow. Continue executing ...')
            print ('')

    if work_dir is not None:
        os.chdir(cur_dir)

    # Check if collect env
    if capture_env and cmd:
        r = files.read_file(temp_file_to_collect_env_before, fail_on_error = fail_on_error, logger = logger)
        if r['return']>0: 
            return _error(f'Capture env output file not found (before): {temp_file_to_collect_env_before}', 1, None, fail_on_error)

        try:
            os.remove(temp_file_to_collect_env_before)
        except Exception as e:
            pass

        r = files.parse_env_dump(r['data'])
        if r['return']>0: return r

        collected_env_before = r['env']

        r = files.read_file(temp_file_to_collect_env_after, fail_on_error = fail_on_error, logger = logger)
        if r['return']>0: 
            return _error(f'Capture env output file not found (after): {temp_file_to_collect_env_after}', 1, None, fail_on_error)

        try:
            os.remove(temp_file_to_collect_env_after)
        except Exception as e:
            pass

        r = files.parse_env_dump(r['data'])
        if r['return']>0: return r

        collected_env_after = r['env']

        _result['collected_env_before'] = collected_env_before
        _result['collected_env_after'] = collected_env_after

        r = files.diff_env(collected_env_before, collected_env_after)
        if r['return']>0: return r

        _result['env_added'] = r['env_added']
        _result['env_removed'] = r['env_removed']

    return _result

###################################################################################################
RUN_STOP_GRACE_SECONDS = 3      # after SIGTERM, how long the processes of a timed-out command may take to end before SIGKILL

def _stop_process_group(
    pgid: int,  # The process group of the command (its first process, started with os.setsid).
    process = None,  # The Popen object of that first process: reaped here as soon as it ends.
    grace: float = None,  # Seconds between SIGTERM and SIGKILL (None: RUN_STOP_GRACE_SECONDS).
):
    """
        Stop a timed-out command on Linux and macOS with every process it started: SIGTERM to its process
        group, then SIGKILL to whatever is still in the group after `grace` seconds - a process that ignores
        SIGTERM or is slow to end (before, such a process went on running, and a call that captured the
        output waited for it). A process that left the group (a session of its own) is not reached.
    """
    import signal
    import time

    if grace is None:
        grace = RUN_STOP_GRACE_SECONDS

    try:
        os.killpg(pgid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        return

    deadline = time.monotonic() + grace

    while time.monotonic() < deadline:
        # The first process is reaped as soon as it ends: only the living members of the group answer then
        if process is not None:
            process.poll()

        try:
            os.killpg(pgid, 0)
        except (ProcessLookupError, PermissionError):
            return                          # nobody left: everything ended on SIGTERM

        time.sleep(0.05)

    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass

###################################################################################################
def run_command_with_timeout_tree_kill_on_windows(
    cmd: str,  # Command string to execute.
    capture_output: bool,  # If True, capture stdout and stderr.
    cur_env: dict,  # Environment variables dictionary.
    timeout: float,  # Timeout in seconds.
    shell: bool = True,  # If True, run command through shell.
    text: bool = True,  # If True, decode output as text (the locale's encoding, strictly); run() passes False and decodes with decode_output().
    timeout_info: dict = None,  # Optional: gets 'timed_out': True when the timeout stopped the command (the return value stays as it was).
):
    """
        Run command on Windows with timeout and process tree termination.

        Uses Windows Job Objects to ensure entire process tree is killed on timeout.

        Args:
            cmd (str): Command string to execute.
            capture_output (bool): If True, capture stdout and stderr.
            cur_env (dict): Environment variables dictionary.
            timeout (float): Timeout in seconds.
            shell (bool): If True, run command through shell.
            text (bool): If True, decode output as text.

        Returns:
            tuple: (returncode, stdout, stderr).

        Raises:
            OSError: If Windows API calls fail.
    """
    import subprocess
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.windll.kernel32

    # Constants
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    JobObjectExtendedLimitInformation = 9

    class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
            ("PerJobUserTimeLimit",     wintypes.LARGE_INTEGER),
            ("LimitFlags",              wintypes.DWORD),
            ("MinimumWorkingSetSize",   ctypes.c_size_t),
            ("MaximumWorkingSetSize",   ctypes.c_size_t),
            ("ActiveProcessLimit",      wintypes.DWORD),
            ("Affinity",                ctypes.c_size_t),
            ("PriorityClass",           wintypes.DWORD),
            ("SchedulingClass",         wintypes.DWORD),
        ]

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount",   ctypes.c_ulonglong),
            ("WriteOperationCount",  ctypes.c_ulonglong),
            ("OtherOperationCount",  ctypes.c_ulonglong),
            ("ReadTransferCount",    ctypes.c_ulonglong),
            ("WriteTransferCount",   ctypes.c_ulonglong),
            ("OtherTransferCount",   ctypes.c_ulonglong),
        ]

    class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo",                IO_COUNTERS),
            ("ProcessMemoryLimit",    ctypes.c_size_t),
            ("JobMemoryLimit",        ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed",     ctypes.c_size_t),
        ]

    # (Optional but nice) declare arg/return types
    kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel32.CreateJobObjectW.restype  = wintypes.HANDLE

    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, wintypes.INT, wintypes.LPVOID, wintypes.DWORD
    ]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL

    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype  = wintypes.BOOL

    kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel32.TerminateJobObject.restype  = wintypes.BOOL

    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype  = wintypes.BOOL

     # --- Windows + timeout: use a Job Object ---
    # Create job object
    hjob = kernel32.CreateJobObjectW(None, None)
    if not hjob:
        raise OSError("CreateJobObjectW failed")

    try:
        # Configure "kill on job close"
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE

        ok = kernel32.SetInformationJobObject(
            hjob,
            JobObjectExtendedLimitInformation,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if not ok:
            raise OSError("SetInformationJobObject failed")

        # Start the process
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE if capture_output else None,
            stderr=subprocess.PIPE if capture_output else None,
            text=text,
            shell=shell,
            env=cur_env,
            creationflags=no_window_flags() if capture_output else 0,
        )

        # Assign to job object so all its children are part of the job
        ok = kernel32.AssignProcessToJobObject(hjob, wintypes.HANDLE(process._handle))
        if not ok:
            # Clean up process if we can't track it via job
            process.kill()
            raise OSError("AssignProcessToJobObject failed")

        try:
            stdout, stderr = process.communicate(timeout=timeout)
            returncode = process.returncode
        except subprocess.TimeoutExpired:
            # Kill whole tree
            kernel32.TerminateJobObject(hjob, 1)

            # Drain pipes after kill
            stdout, stderr = process.communicate()
            returncode = -1  # or choose a sentinel you like
            if timeout_info is not None:
                timeout_info['timed_out'] = True
    finally:
        kernel32.CloseHandle(hjob)

    if not capture_output:
        stdout = ""
        stderr = ""

    return returncode, stdout, stderr

###################################################################################################
def format_size(
    size: int,  # Size in bytes to format.
    binary: bool = True,  # If True, use 1024 base with IEC units (KiB, MiB, GiB).
    unit: str = None,  # Force specific unit (e.g., 'MB', 'MiB'). If None, auto-select.
):
    """
        Convert size in bytes to a human-readable string.

        Args:
            size (int): Size in bytes to format.
            binary (bool): If True, use 1024 base with IEC units (KiB, MiB, GiB).
                           If False, use 1000 base with SI units (KB, MB, GB).
            unit (str | None): Force specific unit (e.g., 'MB', 'MiB'). If None, auto-select.

        Returns:
            dict: Dictionary with 'return': 0 and 'nice_size' containing formatted string.

        Raises:
            ValueError: If unit is not valid.
    """

    # Choose base and unit list
    if binary:
        base = 1024
        units = ['B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB', 'EiB']
    else:
        base = 1000
        units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB', 'EB']

    nice_size = None  # final output string

    # ---------------------------------------------------------
    # Forced unit mode
    # ---------------------------------------------------------
    if unit is not None:
        if unit not in units:
            raise ValueError(f"Invalid unit '{unit}'. Must be one of: {units}")

        # Convert based on unit index
        power = units.index(unit)
        value = size / (base ** power)
        nice_size = f"{value:.2f} {unit}"

    else:
        # -----------------------------------------------------
        # Automatic unit selection mode
        # -----------------------------------------------------
        working_size = size  # avoid modifying input
        for current_unit in units:
            if working_size < base:
                nice_size = f"{working_size:.2f} {current_unit}"
                break
            working_size /= base

        # Extremely large values fallback
        if nice_size is None:
            nice_size = f"{working_size:.2f} {units[-1]}"

    return {'return': 0, 'nice_size': nice_size}

###################################################################################################
def get_dir_size(
    path: str,  # Directory path to measure.
    binary: bool = False,  # If True, use binary (1024) units, else decimal (1000).
    unit: str = None,  # Force specific unit for size formatting.
    skip_datetime: bool = False,  # If True, skip datetime conversion fields in the result.
):
    """
        Calculate total size of a directory recursively.

        Walks through directory tree and sums file sizes.

        Args:
            path (str): Directory path to measure.
            binary (bool): If True, use binary (1024) units, else decimal (1000).
            unit (str | None): Force specific unit for size formatting.

            skip_datetime (bool): If True, skip datetime conversion fields in the result.
        Returns:
            dict: Dictionary with 'return': 0, 'size' in bytes, 'nice_size' formatted,
                  'total_dirs' count, 'total_files' count, 'latest_modification_dt',
                  and 'weird_dates' list of files with future modification dates.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    from datetime import datetime
    
    total = 0
    total_dirs = 0
    total_files = 0

    if not skip_datetime:
        latest_mtime = None
        weird_dates = []
        current_time = datetime.now().timestamp()

    for root, dirs, files in os.walk(path):
        # Count subdirectories at this level
        total_dirs += len(dirs)
        
        # Check modification time of the current directory
        if not skip_datetime:
            try:
                dir_mtime = os.path.getmtime(root)
                if latest_mtime is None or dir_mtime > latest_mtime:
                    latest_mtime = dir_mtime
            except (OSError, PermissionError):
                pass  # Skip directories we can't access

        for f in files:
            fp = os.path.join(root, f)
            if os.path.isfile(fp):  # avoid broken symlinks
                try:
                    total += os.path.getsize(fp)
                    total_files += 1
                    
                    # Check file modification time
                    if not skip_datetime:
                        file_mtime = os.path.getmtime(fp)
                        
                        # Detect files with future modification dates
                        if file_mtime > current_time:
                            weird_dates.append({
                                'path': fp,
                                'mtime': file_mtime,
                                'mtime_dt': datetime.fromtimestamp(file_mtime).isoformat()
                            })
                        
                        if latest_mtime is None or file_mtime > latest_mtime:
                            latest_mtime = file_mtime
                except (OSError, PermissionError):
                    pass  # Skip files we can't access

    r = format_size(total, binary, unit)
    if r['return'] > 0:
        return r

    nice_size = r['nice_size']
    
    result = {
        'return': 0,
        'size': total,
        'nice_size': nice_size,
        'total_dirs': total_dirs,
        'total_files': total_files,
    }

    # Convert timestamp to datetime
    if not skip_datetime:
        result['latest_modification_dt'] = datetime.fromtimestamp(latest_mtime) if latest_mtime is not None else None
        result['weird_dates'] = weird_dates

    return result

###################################################################################################
def get_min_arch_host_info():
    """
        Collect lightweight OS and architecture metadata.

        Args:
            None.
        Returns:
            dict: Operation result.
        Raises:
            Exception: Propagated runtime errors, if any.
    """
    import os
    import platform
    import struct

    python_bits = struct.calcsize("P") * 8
    system = platform.system()
    system_lower = system.lower()

    cpu_arch = platform.machine()

    if system_lower == "windows":
        os_bits = 64 if os.environ.get("PROCESSOR_ARCHITEW6432") else python_bits
    elif system_lower == "darwin":
        os_bits = 64
    else:  # Linux / Unix
        os_bits = 64 if cpu_arch.endswith("64") else 32

    return {
        "return": 0,
        "os": system,                       # Windows, Linux, Darwin
        "os_lower": system.lower(),
        "os_release": platform.release(),   # OS version
        "os_version": platform.version(),   # Detailed version
        "python_bits": python_bits,
        "os_bits": os_bits,
        "cpu_arch": cpu_arch,               # x86_64, AMD64, arm64, aarch64, etc.
        "cpu_arch_lower": cpu_arch.lower(),
    }


###################################################################################################
# The processes and the host from the standard library (2026-11-09): psutil, the one dependency without a wheel for
# the free-threaded Python 3.15t (cMeta did not install there without a compiler), is not needed any more. The rules
# are psutil's own. A process is gone only when the system says so: on POSIX kill(pid, 0) answers "no such
# process" (and on Linux a thread's ID is not a process); on Windows OpenProcess answers "invalid parameter", or the
# process it opens has ended. Anything else - no permission, an error - is a process that exists, so that a caller
# deciding on it (a soft lock taken over from a holder that is gone) never takes it from a live one. Never os.kill on
# Windows: there it ends the process.

def pid_exists(
    pid,  # A process ID of this system.
):
    """
        Whether a process with this ID exists on this system - psutil.pid_exists' rules, without psutil.

        Args:
            pid (int): A process ID.
        Returns:
            bool: False only when the system says that there is no such process (a negative or impossible ID too);
                True for a process that exists, one this process may not look at, and when the system does not say.
    """
    import sys
    # a pid is a whole number (an int, or the digits of a lock file's line - a word of it, no spaces): 3.5 is not the
    # pid 3 and ' 7 ' is not the pid 7 (on Linux kernel threads have those pids - the VMs of the matrix of 2026-11-09
    # said so), True is not the pid 1
    if isinstance(pid, str):
        if not (pid.isascii() and pid.isdigit()):       # isdigit alone takes the digits of every script
            return False
        pid = int(pid)
    if isinstance(pid, bool) or not isinstance(pid, int):
        return False
    if pid < 0:
        return False
    if os.name == 'nt':
        return _pid_exists_windows(pid)
    if pid == 0:
        # kill(0, 0) would signal the caller's own process group: PID 0 is the kernel's own task on macOS and BSD,
        # none on Linux (psutil asks its list of processes)
        return not sys.platform.startswith('linux')
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (OverflowError, ValueError):
        return False                      # no process can have it
    except PermissionError:
        pass                              # EPERM: a process we may not signal - it exists (on Linux: unless it is a thread)
    except OSError:
        return True                       # the system does not say
    if sys.platform.startswith('linux'):
        # Linux takes a thread's id too, of our own processes and of other users' alike (kill says EPERM for a thread
        # of rsyslogd as for the process: the WSL distribution of the matrix of 2026-11-09): an id is a process when
        # it leads its thread group (psutil issue 687); a status that cannot be read: what the process table lists
        # (a thread's id is never among /proc's entries, though /proc/<tid> opens)
        try:
            with open('/proc/%d/status' % pid, 'rb') as f:
                for line in f:
                    if line.startswith(b'Tgid:'):
                        return int(line.split()[1]) == pid
        except (OSError, ValueError, IndexError):
            try:
                return str(pid) in os.listdir('/proc')
            except OSError:
                pass
    return True


_kernel32 = None


def _pid_exists_windows(pid):
    """pid_exists on Windows: OpenProcess, the id of the process it opened (the kernel ignores the two low bits of a
    process id - a pid is a multiple of 4 -, so OpenProcess(9603) opens the process 9600), then whether that process
    has ended (its object can outlive it while a handle holds it) - WaitForSingleObject at once, no exit code to
    misread (an exit code of 259 is STILL_ACTIVE's)."""
    global _kernel32
    if pid == 0:
        return True                       # the System Idle Process
    if pid > 0xFFFFFFFF or pid % 4:
        return False
    import ctypes
    from ctypes import wintypes
    if _kernel32 is None:
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.GetProcessId.restype = wintypes.DWORD
        k.GetProcessId.argtypes = [wintypes.HANDLE]
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        _kernel32 = k
    kernel32 = _kernel32
    SYNCHRONIZE, PROCESS_QUERY_LIMITED_INFORMATION = 0x00100000, 0x1000
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, False, pid)
    if not handle:
        # ERROR_INVALID_PARAMETER: no such process; ERROR_ACCESS_DENIED (a protected or another user's process) or
        # anything else: it is not known to be gone
        return ctypes.get_last_error() != 87
    try:
        if kernel32.GetProcessId(handle) != pid:
            return False                  # another process answered to this number
        return kernel32.WaitForSingleObject(handle, 0) != 0     # WAIT_OBJECT_0: it has ended; WAIT_TIMEOUT: it runs
    finally:
        kernel32.CloseHandle(handle)


def _host_memory():
    """(total, available) bytes of this host's memory, as psutil.virtual_memory() gives them: Windows the physical
    memory and what is free of it (GlobalMemoryStatusEx), Linux MemTotal and MemAvailable (/proc/meminfo; a kernel
    before 3.14 has no MemAvailable: free + buffers + page cache), macOS hw.memsize and the free + inactive pages."""
    import sys
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [('dwLength', wintypes.DWORD), ('dwMemoryLoad', wintypes.DWORD), ('ullTotalPhys', ctypes.c_uint64),
                        ('ullAvailPhys', ctypes.c_uint64), ('ullTotalPageFile', ctypes.c_uint64), ('ullAvailPageFile', ctypes.c_uint64),
                        ('ullTotalVirtual', ctypes.c_uint64), ('ullAvailVirtual', ctypes.c_uint64),
                        ('ullAvailExtendedVirtual', ctypes.c_uint64)]
        m = MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not ctypes.WinDLL('kernel32').GlobalMemoryStatusEx(ctypes.byref(m)):
            return None, None
        return m.ullTotalPhys, m.ullAvailPhys
    if sys.platform == 'darwin':
        total = _sysctl_int('hw.memsize')
        pages, size = {}, 4096
        try:
            import subprocess
            out = subprocess.run(['/usr/bin/vm_stat'], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            return total, None
        for line in out.splitlines():
            try:
                if 'page size of' in line:
                    size = int(line.split('page size of')[1].split()[0])
                elif ':' in line:
                    key, _, value = line.partition(':')
                    pages[key.strip()] = int(value.strip().rstrip('.'))
            except (ValueError, IndexError):
                continue
        if 'Pages free' not in pages:
            return total, None
        return total, (pages['Pages free'] + pages.get('Pages inactive', 0)) * size
    info = {}
    try:
        with open('/proc/meminfo', encoding='ascii', errors='replace') as f:
            for line in f:
                key, _, value = line.partition(':')
                parts = value.split()
                if parts and parts[0].isdigit():
                    info[key.strip()] = int(parts[0]) * 1024
    except OSError:
        return None, None
    available = info.get('MemAvailable')
    if available is None and 'MemFree' in info:
        available = info['MemFree'] + info.get('Buffers', 0) + info.get('Cached', 0)
    return info.get('MemTotal'), available


def _process_rss():
    """The resident memory of this process in bytes (psutil's memory_info().rss): Windows its working set
    (GetProcessMemoryInfo), Linux /proc/self/statm, macOS what ps says of it."""
    import sys
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + \
                       [(n, ctypes.c_size_t) for n in ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage',
                                                       'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
                                                       'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]
        kernel32 = ctypes.WinDLL('kernel32')
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        c = PROCESS_MEMORY_COUNTERS()
        c.cb = ctypes.sizeof(c)
        if not kernel32.K32GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return None
        return c.WorkingSetSize
    if sys.platform == 'darwin':
        try:
            import subprocess
            out = subprocess.run(['/bin/ps', '-o', 'rss=', '-p', str(os.getpid())], capture_output=True, text=True, timeout=10).stdout
            return int(out.split()[0]) * 1024
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            return None
    try:
        with open('/proc/self/statm', encoding='ascii') as f:
            return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE')
    except (OSError, ValueError, IndexError):
        return None


def _physical_cores():
    """The physical cores of this host (psutil's cpu_count(logical=False)), or None when the system does not say:
    Windows the processor cores of GetLogicalProcessorInformationEx, Linux the distinct core sibling lists of
    /sys (else the physical id and core id pairs of /proc/cpuinfo), macOS hw.physicalcpu."""
    import sys
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        fn = kernel32.GetLogicalProcessorInformationEx
        fn.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
        length = wintypes.DWORD(0)
        fn(0, None, ctypes.byref(length))                  # RelationProcessorCore: how much room the answer needs
        if not length.value:
            return None
        buf = ctypes.create_string_buffer(length.value)
        if not fn(0, buf, ctypes.byref(length)):
            return None
        cores, offset = 0, 0
        while offset + 8 <= length.value:                  # entries of their own sizes: Relationship, Size, ...
            relation, size = ctypes.cast(ctypes.byref(buf, offset), ctypes.POINTER(wintypes.DWORD * 2)).contents
            if size <= 0:
                break
            cores += relation == 0
            offset += size
        return cores or None
    if sys.platform == 'darwin':
        return _sysctl_int('hw.physicalcpu')
    import glob
    seen = set()
    for name in ('core_cpus_list', 'thread_siblings_list'):
        for p in glob.glob('/sys/devices/system/cpu/cpu[0-9]*/topology/' + name):
            try:
                with open(p, encoding='ascii') as f:
                    seen.add(f.read().strip())
            except OSError:
                pass
        if seen:
            return len(seen)
    pairs, physical = set(), None
    try:
        with open('/proc/cpuinfo', encoding='ascii', errors='replace') as f:
            for line in f:
                key, _, value = line.partition(':')
                key = key.strip()
                if key == 'physical id':
                    physical = value.strip()
                elif key == 'core id':
                    pairs.add((physical, value.strip()))
    except OSError:
        return None
    return len(pairs) or None


def _sysctl_int(name):
    """An integer of macOS's sysctl (hw.memsize, hw.physicalcpu) through libc's sysctlbyname, or None."""
    import ctypes
    import ctypes.util
    try:
        libc = ctypes.CDLL(ctypes.util.find_library('c'), use_errno=True)
        value, size = ctypes.c_uint64(0), ctypes.c_size_t(8)
        if libc.sysctlbyname(name.encode('ascii'), ctypes.byref(value), ctypes.byref(size), None, ctypes.c_size_t(0)) != 0:
            return None
        return value.value if size.value == 8 else value.value & 0xFFFFFFFF
    except (OSError, AttributeError):
        return None


###################################################################################################
def get_min_raw_host_info():
    """
        Collect minimal host hardware information including CPU and memory (the standard library only since
        2026-11-09: psutil's numbers by psutil's rules).

        Args:
            None.
        Returns:
            dict: Operation result.
        Raises:
            Exception: Propagated runtime errors, if any.
    """
    result = get_min_arch_host_info()
    if result['return']>0: return result

    # --- Number of CPU cores ---
    physical_cores = _physical_cores()
    logical_cores = os.cpu_count()

    total_memory, free_memory = _host_memory()

    # --- Memory used by the current Python process ---
    memory_used = _process_rss()  # bytes

    result.update({
      'physical_cores': physical_cores,
      'logical_cores': logical_cores,
      'total_memory': total_memory,
      'free_memory': free_memory,
      'memory_used': memory_used,
    })

    return result

###################################################################################################
def get_min_host_info(
    only_memory: bool = False,  # If True, only return memory information.
    binary: bool = False,  # If True, use binary (1024) units for memory sizes.
    unit: str = 'GB',  # Unit for memory size formatting (default: 'GB').
    con: bool = False,  # If True, print information to console.
    line: int = 0,  # Prefix line index used for structured console output.
    self_time: bool = False,  # If True, include self-timing information in console output.
    space = '',  # Optional indentation prefix for console output formatting.
    short: bool = False,  # If True, the console gets one stamped line (the 'line' of the result) instead of the block.
):
    """
        Get minimal host system information including CPU and memory.

        Retrieves system information including CPU core counts, total memory,
        free memory, and current process memory usage.

        Args:
            only_memory (bool): If True, only return memory information.
            binary (bool): If True, use binary (1024) units for memory sizes.
            unit (str): Unit for memory size formatting (default: 'GB').
            con (bool): If True, print information to console.

            line (int): Prefix line index used for structured console output.
            self_time (bool): If True, include self-timing information in console output.
            space: Optional indentation prefix for console output formatting.
        Returns:
            dict: Dictionary with 'return': 0 and host information including:
                  'physical_cores' (int): Number of physical CPU cores.
                  'logical_cores' (int): Number of logical CPU cores.
                  'total_memory' (int): Total system memory in bytes.
                  'nice_total_memory' (str): Formatted total memory string.
                  'free_memory' (int): Free system memory in bytes.
                  'nice_free_memory' (str): Formatted free memory string.
                  'memory_used' (int): Memory used by current process in bytes.
                  'nice_memory_used' (str): Formatted process memory string.
                  'self_time' (float): Execution time in seconds.
                  'nice_self_time' (str): Formatted execution time.
                  'string' (str): Formatted output for display.

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    import time

    start_time = time.time()

    result = get_min_raw_host_info()
    if result['return']>0: return result

    # --- Total system memory ---
    total_memory = result['total_memory']
    free_memory = result['free_memory']

    # --- Number of CPU cores ---
    physical_cores = result['physical_cores']
    logical_cores = result['logical_cores']

    # --- Memory used by the current Python process ---
    memory_used = result['memory_used']

    # a number the system did not give (None) is shown as such
    nice = {}
    for key, value in (('total', total_memory), ('free', free_memory), ('used', memory_used)):
        if value is None:
            nice[key] = 'unknown'
            continue
        r = format_size(value, binary=binary, unit=unit)
        if r['return']>0: return r
        nice[key] = r['nice_size']
    nice_total_memory, nice_free_memory, nice_memory_used = nice['total'], nice['free'], nice['used']

    x = ''

    if line>0:
        x += '='*line + '\n'

    if not only_memory:
        x += (f"{space}Host physical cores: {physical_cores}\n"
              f"{space}Host logical cores: {logical_cores}\n")

    x += (f"{space}Host total memory: {nice_total_memory}\n"
        f"{space}Host free memory: {nice_free_memory}\n"
        f"{space}Memory used by current process: {nice_memory_used}\n")

    end_time = time.time()
    self_time = end_time - start_time
    nice_self_time = f"{self_time:.3f} sec."

    if self_time:
        x += f"{space}Time to obtain system info: {nice_self_time}\n"

    # the same as one stamped line, for a server's console (2026-11-02): the process, the free and the total memory
    one = (f"{time.strftime('%Y-%m-%d %H:%M:%S')} memory: {nice_memory_used} used by pid {os.getpid()}, "
           f"{nice_free_memory} free of {nice_total_memory} ({self_time:.3f} s)")

    if con:
        print (one if short else x)

    result.update({
      'nice_total_memory': nice_total_memory,
      'nice_free_memory': nice_free_memory,
      'nice_memory_used': nice_memory_used,
      'string': x,
      'line': one,
      'self_time': self_time,
      'nice_self_time': nice_self_time
    })
    
    return result

##########################################################################################
def get_disk_space(
    path: str,  # Path to check disk space for.
    nice: bool = False,  # If True, return human-readable sizes with 'nice_*' keys.
    binary: bool = False,  # If True, use binary (1024) units, else decimal (1000).
    unit: str = None,  # Force specific unit for size formatting (e.g., 'GB', 'GiB').
    line: int = 0,  # Prefix line index used for structured console output.
    self_time: bool = False,  # If True, include self-timing information in console output.
    space = '',  # Optional indentation prefix for console output formatting.
):
    """
        Get disk space information for a given path.

        Retrieves total, used, and free disk space for the filesystem containing
        the specified path.

        Args:
            path (str): Path to check disk space for.
            nice (bool): If True, return human-readable sizes with 'nice_*' keys.
            binary (bool): If True, use binary (1024) units, else decimal (1000).
            unit (str | None): Force specific unit for size formatting (e.g., 'GB', 'GiB').

            line (int): Prefix line index used for structured console output.
            self_time (bool): If True, include self-timing information in console output.
            space: Optional indentation prefix for console output formatting.
        Returns:
            dict: Dictionary with 'return': 0 and:
                  'total' (int): Total disk space in bytes.
                  'used' (int): Used disk space in bytes.
                  'free' (int): Free disk space in bytes.
                  'self_time' (float): Execution time in seconds.
                  'nice_self_time' (str): Formatted execution time.
                  If nice=True, also includes:
                  'nice_total' (str): Formatted total size.
                  'nice_used' (str): Formatted used size.
                  'nice_free' (str): Formatted free size.

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    from shutil import disk_usage
    import time

    start_time = time.time()

    usage = disk_usage(path)

    result = {
        'return':0, 
        'total': usage.total,
        'used': usage.used,
        'free': usage.free
    }

    if nice:
        x = ''

        if line>0:
            x += space + '='*line + '\n'

        x += f'{space}Path: {path}\n'
        for key in ['total', 'used', 'free']:
            size = result[key]

            r = format_size(size, binary, unit)
            if r['return']>0: return r

            nice_size = r['nice_size']

            result['nice_'+key] = nice_size

            x += space + key.capitalize() + f' size: {nice_size}\n'

        end_time = time.time()
        self_time = end_time - start_time
        nice_self_time = f"{self_time:.3f} sec."

        if self_time:
            x += f"{space}Time to obtain disk space: {nice_self_time}\n"

        result['string'] = x

    end_time = time.time()
    self_time = end_time - start_time
    nice_self_time = f"{self_time:.3f} sec."

    if nice:
        x += f"{space}Self time: {nice_self_time}\n"

    result['self_time'] = self_time
    result['nice_self_time'] = nice_self_time

    return result

##########################################################################################
def plus_env(
    env,  # Environment variable mapping.
):
    """
        If key starts with + and value is not list, convert to list as path

        Args:
            env: Environment variable mapping.
        Returns:
            dict: Operation result.
        Raises:
            Exception: Propagated runtime errors, if any.
    """

    for k in list(env.keys()):
        if k.startswith('+'):
            v = env[k]
            if type(v) != list:
                env[k] = v.split(os.pathsep)

    return {'return':0}

##########################################################################################
def describe_cmeta_install(
    installer: str = '',      # INSTALLER of the cmeta dist-info: "uv", "pip", or ''.
    direct_url: dict = None,  # Parsed direct_url.json of that dist-info (PEP 610), or None.
    receipt: str = '',        # Text of uv-receipt.toml in the environment root ('' when absent).
    executable: str = '',     # The Python running cMeta (sys.executable).
    frozen: bool = False,     # True for a standalone executable (PyInstaller).
    source_dir: str = '',     # A git checkout cMeta runs from without being installed from it.
):
    """
        How this cMeta was installed, and the command that updates it. Pure: every input is
        passed in, so it can be tested; cmeta_install_info() gathers them from the running
        interpreter.

        Returns:
            dict: {'return': 0, 'method': 'uv tool' | 'uv' | 'pip' | 'editable' | 'source' |
                   'frozen', 'source': 'pypi' | 'git' | 'local', 'label': str,
                   'update': [commands], 'note': str}
    """

    import re
    import urllib.parse

    exe = executable or 'python'
    direct_url = direct_url or {}
    url = str(direct_url.get('url') or '')
    vcs = direct_url.get('vcs_info') or {}
    editable = bool((direct_url.get('dir_info') or {}).get('editable'))

    # The folder of a file URL (PEP 610 records file:///D:/%21work/cmeta) as its system writes it: every percent
    # escape decoded (%21 is "!", %20 a space) and a Windows folder with its drive letter or server and backslashes
    def local_path(u):
        host, path = '', u
        if u.startswith('file:'):
            parts = urllib.parse.urlsplit(u)
            host, path = parts.netloc, parts.path

        path = urllib.parse.unquote(path)

        if re.match(r'^/[A-Za-z]:([/\\]|$)', path):          # file:///C:/...
            return path[1:].replace('/', '\\')

        if host and host.lower() != 'localhost':            # file://server/share/... (a UNC path)
            return '\\\\' + host + path.replace('/', '\\')

        return path

    info = {'return': 0, 'note': ''}

    if frozen:
        info.update({'method': 'frozen', 'source': 'local', 'label': 'a standalone executable',
                     'update': [], 'note': 'download the executable of the new release'})
        return info

    if editable or source_dir:
        path = source_dir or local_path(url)
        info.update({'method': 'editable' if editable else 'source', 'source': 'local',
                     'label': ('an editable install of ' if editable else 'a git checkout at ') + path,
                     'update': ['git -C "%s" pull' % path],
                     'note': 'the code in that directory is what runs; reinstall only if the '
                             'dependencies in pyproject.toml changed'})
        return info

    # Where the package came from: a git repository, a local directory, or PyPI. A local directory is named as
    # a folder for people, and reinstalled from the URL the installer recorded (what pip and uv take after "@")
    folder = ''
    if vcs.get('vcs') == 'git' and url:
        source, rev = 'git', vcs.get('requested_revision') or ''
        target = 'git+%s%s' % (url, '@' + rev if rev else '')
    elif url.startswith('file:'):
        source, rev = 'local', ''
        target, folder = url, local_path(url)
    else:
        source, rev, target = 'pypi', '', ''

    # Which tool installed it. uv writes uv-receipt.toml into a `uv tool` environment,
    # with the requirement (and its extras) the tool was installed from.
    extras = ''
    if receipt:
        method = 'uv tool'
        m = re.search(r'name\s*=\s*"cmeta"[^}]*?extras\s*=\s*\[([^\]]*)\]', receipt)
        if m:
            names = [x.strip().strip('"\'') for x in m.group(1).split(',') if x.strip()]
            extras = '[%s]' % ','.join(names) if names else ''
    elif installer.strip().lower() == 'uv':
        method = 'uv'
    else:
        method = 'pip'

    where = {'pypi': 'from PyPI', 'git': 'from git' + (' (%s)' % rev if rev else ''),
             'local': 'from ' + folder}[source]
    spec = 'cmeta%s @ %s' % (extras, target) if target else 'cmeta' + extras

    if method == 'uv tool':
        update = ['uv tool upgrade cmeta'] if source == 'pypi' else \
                 ['uv tool install --force "%s"' % spec]
    elif method == 'uv':
        update = ['uv pip install -U --python "%s" cmeta' % exe] if source == 'pypi' else \
                 ['uv pip install --force-reinstall --python "%s" "%s"' % (exe, spec)]
    else:
        update = ['"%s" -m pip install -U cmeta' % exe] if source == 'pypi' else \
                 ['"%s" -m pip install --force-reinstall "%s"' % (exe, spec)]

    info.update({'method': method, 'source': source, 'label': '%s, %s' % (method, where),
                 'update': update})
    if source == 'git' and rev:
        info['note'] = 'reinstalls the same revision (%s); change it after "@" to follow another' % rev
    elif source == 'local':
        info['note'] = 'update that directory first'
    return info

##########################################################################################
def cmeta_install_info():
    """
        How the running cMeta was installed, and the command that updates it - read from the
        dist-info next to the imported package (the copy that is actually running), uv's
        receipt in the environment root, and the interpreter. See describe_cmeta_install().

        Returns:
            dict: As describe_cmeta_install().
    """

    import glob
    import json
    import sys

    package_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    site = os.path.dirname(package_dir)

    installer, direct_url, source_dir = '', None, ''

    dists = sorted(glob.glob(os.path.join(site, 'cmeta-*.dist-info')))
    if dists:
        def read(name):
            p = os.path.join(dists[-1], name)
            if os.path.isfile(p):
                with open(p, encoding='utf-8') as f:
                    return f.read()
            return ''
        installer = read('INSTALLER')
        try:
            direct_url = json.loads(read('direct_url.json') or 'null')
        except ValueError:
            direct_url = None
    elif os.path.isdir(os.path.join(site, '.git')):
        # Running from a checkout: an editable install keeps its dist-info in
        # site-packages, not here - read it through importlib then.
        try:
            from importlib import metadata
            dist = metadata.distribution('cmeta')
            installer = dist.read_text('INSTALLER') or ''
            direct_url = json.loads(dist.read_text('direct_url.json') or 'null')
        except Exception:
            direct_url = None
        if not ((direct_url or {}).get('dir_info') or {}).get('editable'):
            source_dir = site

    receipt = ''
    p = os.path.join(sys.prefix, 'uv-receipt.toml')
    if os.path.isfile(p):
        try:
            with open(p, encoding='utf-8') as f:
                receipt = f.read()
        except OSError:
            receipt = ''

    return describe_cmeta_install(installer=installer, direct_url=direct_url, receipt=receipt,
                                  executable=sys.executable, frozen=bool(getattr(sys, 'frozen', False)),
                                  source_dir=source_dir)
