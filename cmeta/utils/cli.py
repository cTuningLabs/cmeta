"""
Reusable functions for CLI

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import functools
import inspect
import os
import re

from typing import Dict, Any, List, Optional

from .files import safe_read_file
from .common import deep_merge, _error

# A bare key=value is a flag only when the part before the first "=" looks like a key: a letter or "_", then
# letters, digits, "_", "." (nested keys), "," (list keys) or "-". Free text that holds "=" - a command, a URL
# with a query string, an expression - stays one positional argument.
KEY_LIKE = re.compile(r'^[^\W\d][\w.,-]*$')

# A negative number is a value (a positional argument), not a flag
NEGATIVE_NUMBER = re.compile(r'^-\d+(\.\d+)?$')

def parse_cmd(
    cmd,  # Command string to parse, list of arguments, or None.
    fail_on_error: bool = False,  # If True, raise exception on error.
):
    """
        Parse command line string or argument list into a structured dictionary.

        Supports various argument formats:

        - Positional arguments: stored in the 'args' list; a negative number (-5, -1.5) is one too
        - Flags: --key=value, -key=value, key=value (a bare key=value only when the part before "=" looks like a
          key - KEY_LIKE: free text with "=", such as "echo a=b" or a URL with a query, stays positional)
        - Boolean flags: --key (True), --key- (False), --no-key (False)
        - List flags: --key,=a,b (a list split at commas); --key+=value appends one whole item to a list (its
          commas, ";" and spaces stay in it), and a value the key got before without "+" becomes the first item:
          --key=a --key+=b -> ['a', 'b']; --key=value alone stays a value, as always (cMeta 0.45.3)
        - Nested keys: --parent.child=value
        - File inclusion: @filename (loads JSON/YAML)
          Note: On Windows, wrap file paths in double quotes if they contain backslashes
          to prevent shlex.split() from interpreting them as escape characters.
        - Argument separator: -- (remaining args go to 'unparsed')

        Args:
            cmd: Command string to parse, list of arguments, or None.
            fail_on_error (bool): If True, raise exception on error.

        Returns:
            dict: Dictionary with keys:
            - 'return': 0 for success, >0 for error
            - 'params': Dictionary of parsed flags and values (may include "args" and "unparsed")
            - 'error': Error message (only present if return > 0).

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    if cmd is None:
        cmd = []
    elif isinstance(cmd, str):
        import shlex
        cmd = shlex.split(cmd)
    else:
        import copy
        cmd = copy.deepcopy(cmd)

    # Initialize 
    params = {}

    # Process each argument
    for index, argument in enumerate(cmd):
        
        # Handle argument separator
        if argument == '--':
            params['unparsed'] = cmd[index + 1:] if index < len(cmd) - 1 else []
            break

        # Handle file inclusion (@filename)
        elif argument.startswith('@'):
            filename = argument[1:]
            delete_after_read = filename.startswith('@')
            if delete_after_read:
                filename = filename[1:]  # Remove the second @

            r = safe_read_file(filename, fail_on_error=fail_on_error, retry_if_not_found=1)
            if r['return'] > 0: return r

            file_params = r['data']

            deep_merge(params, file_params, append_lists=False)
            
            # Delete file if it started with @@
            if delete_after_read:
                try:
                    import os
                    os.remove(filename)
                except Exception as e:
                    return _error(f'Failed to delete temporary file "{filename}"', 1, e, fail_on_error)

        # Handle invalid triple-dash flags (the flag is named without its value: a value may be a secret)
        elif argument.startswith('---'):
            flag = argument.split('=', 1)[0]
            return _error(f'Flag "{flag}" has unknown prefix "---"', 1, None, fail_on_error)

        # A negative number is a positional argument, not a flag
        elif NEGATIVE_NUMBER.match(argument):
            if params.get('args') is None:
                params['args'] = []
            params['args'].append(argument)

        # Handle double-dash flags (--key=value)
        elif argument.startswith('-'):
            flag_content = argument[2:] if argument.startswith('--') else argument[1:]
            
            # Handle --no-key format (sets key to False)
            if flag_content.startswith('no-') and '=' not in flag_content and not flag_content.endswith('-'):
                actual_key = flag_content[3:]  # Remove 'no-' prefix
                if actual_key:  # Make sure there's actually a key after 'no-'
                    r = split_flag(actual_key, params, False, fix_keys=True)
                    if r['return']>0: return r
                else:
                    return _error(f'Invalid flag format: "{argument}" - missing key after "no-"', 1, None, fail_on_error)
            else:
                # This will handle --key-, --key, --key=value formats
                r = split_flag(flag_content, params, fix_keys=True)
                if r['return']>0: return r

        # Handle non-flag arguments
        else:
            # A key=value pair without dashes - when the part before "=" looks like a key
            if '=' in argument and KEY_LIKE.match(argument.split('=', 1)[0]):
                r = split_flag(argument, params, fix_keys=True)
                if r['return']>0: return r
            else:
                # It's a positional argument
                if params.get('args') is None:
                    params['args'] = []
                params['args'].append(argument)

    return {
        'return': 0, 
        'params': params 
    }


def split_flag(
    *args,  # Positional arguments passed to _split_flag.
    **params,  # Keyword arguments passed to _split_flag.
):
    """
        Wrapper for _split_flag that handles exceptions.

        Args:
            *args: Positional arguments passed to _split_flag.
            **params: Keyword arguments passed to _split_flag.

        Returns:
            dict: Dictionary with 'return': 0 and 'split_flag' tuple, or 'return' > 0 and 'error'.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    try:
        key, value, updated_array = _split_flag(*args,**params)
    except Exception as e:
        return {'return': 1, 'error': f"Error parsing flags: {e}"}

    return {'return': 0, 'split_flag': (key, value, updated_array)}


def _split_flag(
    flag: str,  # Command-line flag string to parse
    array: dict,  # Dictionary to store the parsed key-value pair
    value: Optional[str] = None,  # Optional pre-determined value (for "-key value" style flags or --no-key format)
    fix_keys = False,  # If True, normalize parsed key names for downstream compatibility.
) -> tuple[str, any, dict]:
    """
        Parse a command-line flag and add it to the given dictionary.

        Supports multiple formats:

        - key=value: Sets key to value
        - key: Sets key to True
        - key-: Sets key to False (trailing dash)
        - key,: Creates a list value (trailing comma)
        - key+: Appends the value to a list (a value set before becomes its first item)
        - nested.key: Creates nested dictionary structure

        Args:
            flag: Command-line flag string to parse
            array: Dictionary to store the parsed key-value pair
            value: Optional pre-determined value (for "-key value" style flags or --no-key format)

            fix_keys: If True, normalize parsed key names for downstream compatibility.
        Returns:
            tuple: (parsed_key, parsed_value, updated_array)

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    
    # Parse key=value format
    equals_index = flag.find('=')  # Find first equals sign
    if equals_index > 0:
        key = flag[:equals_index].strip()
        parsed_value = flag[equals_index + 1:].strip()
    else:
        key = flag
        if value is None:
            # Handle boolean flags: 'key-' becomes False, 'key' becomes True
            if key.endswith('-'):
                key = key[:-1]
                parsed_value = False
            else:
                parsed_value = True
        else:
            parsed_value = value

    # An item appended to a list: --key+=value, each value whole (its commas, ";" and spaces stay in it); a value
    # the key got before without "+" becomes the first item (cMeta 0.45.3)
    append = key.endswith('+')
    if append:
        key = key[:-1]

    # Handle list creation (trailing comma)
    comma_list = key.endswith(',')
    if comma_list:
        key = key[:-1]  # Remove trailing comma
        if parsed_value in [True, False]:
            parsed_value = [parsed_value]
        elif parsed_value != '':
            parsed_value = parsed_value.split(',')
        else:
            parsed_value = []

    def put(target, name):
        if not append:
            target[name] = parsed_value
            return
        current = target.get(name)
        items = [] if current is None else (list(current) if isinstance(current, list) else [current])
        target[name] = items + (parsed_value if comma_list else [parsed_value])

    # Handle nested dictionary keys (dot notation)
    if '.' in key:
        key_parts = key.split('.')
        current_dict = array
        
        # Navigate/create nested structure
        root_key = True
        for nested_key in key_parts[:-1]:
            if root_key and fix_keys:
                nested_key = nested_key.replace('-', '_')
            if nested_key not in current_dict:
                current_dict[nested_key] = {}
            current_dict = current_dict[nested_key]
            root_key = False
        
        # Set the final value
        if not isinstance(current_dict, dict):
            # (the word is named by its key, never by its value: a value may be a secret)
            raise TypeError(f'"{".".join(key_parts[:-1])}" must be a dict, not {type(current_dict).__name__}')

        put(current_dict, key_parts[-1])
    else:
        # Simple key-value assignment
        if fix_keys:
            key = key.replace('-', '_')
        put(array, key)

    return key, parsed_value, array


def check_params(
    params,  # Input dictionary to validate
    params_description,  # List of configuration dictionaries with keys, types, etc.
    fail_on_error = False,  # If True, raise exceptions instead of returning error dictionaries.
) -> Dict[str, Any]:
    """
        Check and validate input dictionary based on input description.
        Convert aliases to keys and validate types.

        Args:
            params: Input dictionary to validate
            params_description: List of configuration dictionaries with keys, types, etc.

            fail_on_error: If True, raise exceptions instead of returning error dictionaries.
        Returns:
            Dictionary with:
            - return: 0 for success, >0 for error
            - checked_params: Dictionary with validated and converted values for the group
            - remaining_params: Dictionary with remaining keys not in the group
            - error: Error message (only present if return > 0)

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    
    # Build lookup for keys and their aliases
    key_lookup = {}  # maps alias -> config_item
    all_group_keys = set()  # all keys that belong to this group
    
    for config_item in params_description:
        if config_item is not None:
            key = config_item['key']
            all_group_keys.add(key)
            
            # Map main key
            key_lookup[key] = config_item
            
            # Map aliases
            for alias in config_item.get('aliases', []):
                key_lookup[alias] = config_item
                all_group_keys.add(alias)
    
    checked_params = {}
    remaining_params = {}
    
    # Process each input key
    for input_key, input_value in params.items():
        if input_key in key_lookup:
            # This key belongs to our group - validate and convert
            config_item = key_lookup[input_key]
            main_key = config_item['key']
            expected_type = config_item.get('type', None)
            valid_values = config_item.get('values')

            if expected_type is None:
                expected_types = config_item.get('types', [])
                if len(expected_types)>0:
                    if type(input_value) not in expected_types:
                        expected_types_str = ', '.join(t.__name__ for t in expected_types)
                        return _error(f"Invalid type of '{main_key}' - expected '[{expected_types_str}]' but got '{type(input_value).__name__}'", 1, None, fail_on_error)

                # Store using the main key name
                checked_params[main_key] = input_value
            else:
                try:
                    # Type validation and conversion
                    if expected_type == bool:
                        if isinstance(input_value, bool):
                            converted_value = input_value
                        elif isinstance(input_value, str):
                            # Convert string to bool
                            tmp_converted_value = input_value.lower().strip()

                            if tmp_converted_value in ['1', 'on', 'true', 'yes']:
                                converted_value = True
                            elif tmp_converted_value in ['0', 'off', 'false', 'no']:
                                converted_value = False
                            else:
                                return _error(f"Invalid bool value '{input_value}' for '{main_key}'", 1, None, fail_on_error)

                        else:
                            return _error(f"Invalid type of key '{main_key}' - expected 'str' but got '{type(input_value).__name__}'", 1, None, fail_on_error)
                            
                    elif expected_type == str:
                        if not isinstance(input_value, str):
                            return _error(f"Invalid type of '{main_key}' - expected 'str' but got '{type(input_value).__name__}'", 1, None, fail_on_error)

                        converted_value = input_value
                            
                    elif expected_type == int:
                        try:
                            converted_value = int(input_value)
                        except (ValueError, TypeError):
                            return _error(f"Invalid int value '{input_value}' for '{main_key}'", 1, None, fail_on_error)
                            
                    elif expected_type == float:
                        try:
                            converted_value = float(input_value)
                        except (ValueError, TypeError):
                            return _error(f"Invalid float value '{input_value}' for '{main_key}'", 1, None, fail_on_error)
                    else:
                        # Default: keep as-is
                        converted_value = input_value
                    
                    # Store using the main key name
                    checked_params[main_key] = converted_value
                    
                except Exception as e:
                    return _error(f"Error processing {main_key}", 1, e, fail_on_error)
            
        else:
            # This key doesn't belong to our group - put in remaining
            remaining_params[input_key] = input_value
    
    return {
        'return': 0,
        'checked_params': checked_params,
        'remaining_params': remaining_params
    }


###################################################################################################
# The words of the command line, read by what a command expects (cMeta 0.37). For the parameters a
# keyword-style function annotates `bool`, the words yes/no, true/false, on/off and 1/0 become booleans
# (before, `--x=no` handed the command the string 'no', which is true). A command or a task can also DESCRIBE
# its sensitive parameters in its metadata (`cli_params`: a type, allowed values, a range), checked only for
# the parameters it names. Only strings are touched: the Python API passes Python values and is left alone.

CLI_TYPES_ENV = 'CMETA_CLI_TYPES'          # off / 0 / no / false: the words stay text everywhere (as before 0.37)
CLI_TYPES_META_KEY = 'cli_types'           # false in a category's _cmeta or a task's _desc: the words stay text for it
CLI_PARAMS_META_KEY = 'cli_params'         # the described parameters: per command in a category, flat in a task

BOOL_WORDS = {'1': True, 'on': True, 'true': True, 'yes': True, '0': False, 'off': False, 'false': False, 'no': False}

CLI_TYPES = {'bool': bool, 'int': int, 'float': float, 'str': str, 'list': list}

# Python 3.14 evaluates annotations lazily: ask for the forward-reference form, which never raises
try:
    import annotationlib
    _SIGNATURE_ARGS = {'annotation_format': annotationlib.Format.FORWARDREF}
except ImportError:
    _SIGNATURE_ARGS = {}


def cli_types_enabled():
    """
        Whether the words of the command line are read by annotations and descriptions (the default) or stay
        text as before cMeta 0.37: CMETA_CLI_TYPES=off (0, no, false) turns the reading off for a process.
    """
    return os.environ.get(CLI_TYPES_ENV, '').strip().lower() not in ('0', 'off', 'no', 'false')


def _is_bool_annotation(
    annotation,  # The annotation of a parameter: a class, a typing form, or a string.
):
    """
        True for `bool`, also as the string 'bool' (`from __future__ import annotations`). A default of None is
        fine (`sort: bool = None`); a union form such as `bool | None` is not read - annotate `bool`.
    """
    return annotation is bool or (isinstance(annotation, str) and annotation.strip() == 'bool')


@functools.lru_cache(maxsize=512)
def bool_params_of(
    func,  # The function (or bound method) that will receive the parameters.
):
    """
        The names of the parameters `func` annotates `bool`, read once per function (empty without a signature).
    """
    try:
        return frozenset(name for name, p in inspect.signature(func, **_SIGNATURE_ARGS).parameters.items()
                         if _is_bool_annotation(p.annotation))
    except (TypeError, ValueError):
        return frozenset()


def _word_as(
    value,  # The string from the command line.
    kind,  # bool, int or float; str or None keep the string.
):
    """
        (the string as `kind`, None), or (None, the name of the type the string is not).
    """
    text = value.strip()

    if kind is bool:
        word = text.lower()
        return (BOOL_WORDS[word], None) if word in BOOL_WORDS else (None, 'bool')

    if kind in (int, float):
        try:
            return kind(text), None
        except ValueError:
            return None, kind.__name__

    return value, None


def typed_params_from_cli(
    func,  # The function (or bound method) that will receive the parameters.
    params,  # The parameters as the command line made them (changed in place).
    described = None,  # The described parameters of the command or task: name -> type name or dict, if any.
    where = '',  # Text naming the command or task for an error (' of "cache show"'), or a callable giving it.
    fail_on_error = False,  # If True, raise exceptions instead of returning error dictionaries.
):
    """
        Read the words of the command line by what the function expects: the strings of `params` for the
        parameters `func` annotates `bool` become booleans; the strings for the parameters `described` names
        (name -> 'bool' | 'int' | 'float' | 'str', or name -> {'type', 'values', 'min', 'max'}) become the
        described type and are checked against the allowed values and the range. Any other parameter, and
        any value that is not a string, is left as it is. A string that is not of the type is an error.

        Returns:
            dict: {'return': 0, 'converted': {name: value}} or {'return': 1, 'error': ...}.
    """
    def error(text, name, hint = ''):
        place = where() if callable(where) else where
        return _error(f"{text} for '{name}'{place}{hint}", 1, None, fail_on_error)

    bool_hint = ': use yes/no, true/false, on/off, 1/0 or the flags --{0} / --{0}-'
    converted = {}

    for name in params.keys() & bool_params_of(func):
        if isinstance(params[name], str):
            value, wrong = _word_as(params[name], bool)

            if wrong:
                return error(f"Invalid bool value '{params[name]}'", name, bool_hint.format(name))

            params[name] = converted[name] = value

    for name, desc in (described or {}).items():
        desc = {'type': desc} if isinstance(desc, str) else desc

        if name not in params or not isinstance(desc, dict):
            continue

        kind = CLI_TYPES.get(str(desc.get('type', '')).strip().lower())
        value = params[name]

        if kind in (bool, int, float) and isinstance(value, str):
            value, wrong = _word_as(value, kind)

            if wrong:
                return error(f"Invalid {wrong} value '{params[name]}'", name, bool_hint.format(name) if wrong == 'bool' else '')

            params[name] = converted[name] = value

        # A list: one value of the command line is one item, never split (its commas and ";" stay in it); more come
        # with --key+=<value> (cMeta 0.45.3)
        if kind is list and not isinstance(value, list):
            value = [value]
            params[name] = converted[name] = value

        values = desc.get('values')

        for item in (value if kind is list else [value]):
            if values is not None and item not in values:
                return error(f"Invalid value '{item}'", name, f": must be one of {', '.join(map(str, values))}")

        try:
            if desc.get('min') is not None and value < desc['min']:
                return error(f"Invalid value {value}", name, f": must be at least {desc['min']}")

            if desc.get('max') is not None and value > desc['max']:
                return error(f"Invalid value {value}", name, f": must be at most {desc['max']}")

        except TypeError:          # a value that cannot be compared with the bound: not this check's business
            pass

    return {'return': 0, 'converted': converted}


def keys_param(
    name,  # The parameter's name (meta, desc).
    value,  # What the command got for it.
    empty,  # What an empty text ("--desc=") stands for: no keys ({} or None).
):
    """
        A parameter that takes keys (meta, desc) -> (its value, None), or (None, the error) for anything else. A
        text from the command line was dropped silently (desc: "Artifact was updated", nothing written) or broke
        the command (meta: AttributeError, cMeta 0.38.9): a flag's value is never read as a file, so
        "--desc=@file.yaml" reads none - the whole argument @file.yaml holding desc: does. An empty text is
        `empty`; None stays None.
    """
    if isinstance(value, str) and not value.strip():
        return empty, None

    if value is None or isinstance(value, dict):
        return value, None

    what = f"the text '{value}'" if isinstance(value, str) else f'a {type(value).__name__}'
    file_hint = f' (--{name}=@<file> reads no file)' if isinstance(value, str) and value.startswith('@') else ''

    return None, {'return': 1, 'error': f'"{name}" takes keys, not {what}{file_hint}: give --{name}.<key>=<value>, '
                                        f'or a whole argument @<file>.yaml (or .json) holding {name}: {{...}} for '
                                        f'several keys at once'}


def print_params_help(
    params_description: list,  # List of parameter dictionaries containing 'key', 'type',
):
    """
        Generate formatted help text for command-line parameters.

        Creates a formatted string displaying parameter flags, types, and descriptions
        with proper column alignment.

        Args:
            params_description (list): List of parameter dictionaries containing 'key', 'type',
                                       'desc', 'aliases', etc.

        Returns:
            dict: Dictionary with 'return': 0 and 'params_info' containing formatted help text.

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    params_info = ''
    
    # Calculate column widths for alignment
    max_flag_width = 0
    max_type_width = 0
    
    for param in params_description:
        # Build flag string with aliases
        flag_str = f"--{param['key']}"
        aliases = param.get('aliases', [])
        if aliases:
            alias_str = ', '.join([f"-{alias}" if len(alias) == 1 else f"--{alias}" for alias in aliases])
            flag_str = f"{flag_str}, {alias_str}"
        
        max_flag_width = max(max_flag_width, len(flag_str))
        param_type = param.get('type', None)
        type_str = param_type.__name__ if hasattr(param_type, '__name__') else str(param_type)
        max_type_width = max(max_type_width, len(type_str))
    
    # Print each parameter
    for param in params_description:
        if param.get('skip_from_help', False):
            continue

        if param.get('space_before', False):
            params_info += '\n'

        # Build flag string
        flag_str = f"--{param['key']}"
        aliases = param.get('aliases', [])
        if aliases:
            alias_str = ', '.join([f"-{alias}" if len(alias) == 1 else f"--{alias}" for alias in aliases])
            flag_str = f"{flag_str}, {alias_str}"
        
        # Get type name
        param_type = param.get('type', None)
        type_str = param_type.__name__ if hasattr(param_type, '__name__') else str(param_type)
        
        # Build info parts
        info_parts = []
        
        # Add default value if present
        if 'default' in param:
            info_parts.append(f"default: {param['default']}")
        
        # Add possible values if present
        if 'values' in param and param['values']:
            values_str = ', '.join(map(str, param['values']))
            info_parts.append(f"values: [{values_str}]")
        
        # Format the line
        flag_part = flag_str.ljust(max_flag_width)
        type_part = f"({type_str})".ljust(max_type_width + 2)
        
        info_str = f" ({'; '.join(info_parts)})" if info_parts else ""
        desc = param.get('desc', '')
        
        params_info += f"   {flag_part} {type_part} {desc}{info_str}\n"

    return {'return':0, 'params_info':params_info}
