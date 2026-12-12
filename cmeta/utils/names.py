"""
Reusable functions to handle cMeta objects

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.

-------------------------------------------------------
Conventions:

  cMeta UID = 16 hex characters
  cMeta alias = any adopted filename in Linux, Windows and MacOS (since we keep them as directories i repositories)

  cMeta name = alias | UID | alias,UID

  repo_name = repo_alias | repo_uid | repo_alias,repo_uid
  repo == repo_name

  artifact_name = artifact_alias | artifact_uid | artifact_alias,artifact_uid
  artifact_name_dict = {'artifact_alias', 'artifact_uid'}

  artifact_obj = (artifact_repo_name:)artifact_name
  artifact_obj_dict = {artifact_repo_alias, artifact_repo_uid, artifact_alias, artifact_uid}
  artifact == artifact_obj

  category_name = category_alias | category_uid | category_alias,category_uid
  category_name_dict = {category_alias, category_uid}

  category_obj = (category_repo_name:)category_name
  category_obj_dict = {category_repo_alias, category_repo_uid, category_alias, category_uid}
  category == category_obj

  cmeta_ref = category_obj::artifact_obj
  cmeta_ref_dict = {category_repo_alias, category_repo_uid, category_alias, category_uid,
                    artifact_repo_alias, artifact_repo_uid, artifact_alias, artifact_uid}
  cRef == cmeta_ref
  
Find in Fast index:

  records = list of artifacts following search criteria
  record = {'path',
            'cmeta_ref_parts',
            'cmeta'}


"""

from typing import Optional, Tuple, Dict, Union, List, Any
import re
import uuid

from .common import _error

# A UID that some reader takes for a number when it stands in a file without quotes: digits alone (YAML and JSON;
# with a leading 0 and no 8 or 9 an octal number for YAML 1.1), digits with one "e" between them (a number with an
# exponent for JSON and for the YAML libraries of other languages), "0b" and then only 0 and 1 (a binary number for
# YAML 1.1). About one UID in 770 of the 16 hexadecimal characters has such a shape.
_UID_READ_AS_NUMBER = re.compile(r'[0-9]+|[0-9]+e[0-9]+|0b[01]+', re.IGNORECASE)

def uid_reads_as_number(
    uid: str,  # A UID (or any text).
) -> bool:
    """
        Whether a UID has a shape that some reader of YAML or JSON takes for a number when it is written without
        quotes (see _UID_READ_AS_NUMBER). Such a UID is valid - cMeta writes it in quotes -, but a new one is never
        made with that shape (generate_cmeta_uid).

        Args:
            uid (str): A UID (or any text).

        Returns:
            bool: True for digits alone, digits with one "e" between them, "0b" and then only 0 and 1.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    return isinstance(uid, str) and _UID_READ_AS_NUMBER.fullmatch(uid) is not None

def generate_cmeta_uid() -> str:
    """
        Generate a new 16-character UID (from UUID4). It is never one that a reader could take for a number
        (uid_reads_as_number): such a draw is made again, so that a UID written by hand or by another program
        without quotes - in YAML, in JSON, in JavaScript - stays the text it was.

        Returns:
            str: A new 16-character hexadecimal UID string.

        Args:
            None.
        Raises:
            Exception: Propagated runtime errors, if any.
    """
    while True:
        uid = uuid.uuid4().hex[:16]
        if not uid_reads_as_number(uid):
            return uid

def is_valid_cmeta_uid(
    text: str,  # The string to validate as a UID.
) -> bool:
    """
        Validate if UID is a valid 16-character hex string (case-insensitive).

        Args:
            text (str): The string to validate as a UID.

        Returns:
            bool: True if the text is a valid 16-character hex string, False otherwise.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    return len(text)==16 and all(c in set("0123456789abcdefABCDEF") for c in text)

def name_not_text(
    value,  # What a file or a caller gave as a name.
    key: Optional[str] = None,  # The key it stands under in a meta file ('artifact', 'category'), or None.
    filename: Optional[str] = None,  # That meta file, or None: a value handed to a function.
) -> Optional[str]:
    """
        Why a value is not taken as a cMeta name: it is not text. A UID or a name that stands in a YAML or JSON
        file without quotes is read by those readers as what it looks like - digits as a number (with a leading 0
        an octal one, "0b..." a binary one), yes / no / on / off as a truth value, 2026-01-31 as a date - and what
        was written cannot always be told from what was read ("0123456701234567" is handed over as 5744368105847).
        So such a value is never turned back into a name: it is refused, with the file and the cure.

        Args:
            value: What a file or a caller gave as a name.
            key (str | None): The key it stands under in a meta file.
            filename (str | None): That meta file.

        Returns:
            str | None: The reason, or None for text (and for None: no name at all).

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    if value is None or isinstance(value, str):
        return None

    if isinstance(value, bool):
        read = f'the truth value {value}'
    elif isinstance(value, (int, float)):
        read = f'the number {value}'
    elif isinstance(value, (list, tuple)):
        read = 'a list'
    elif isinstance(value, dict):
        read = 'a mapping'
    else:
        read = f'a value of the type {type(value).__name__} ({value})'

    if key is None or filename is None:
        return (f'a cMeta name is text (alias, UID or alias,UID): {read} is not taken as one - in YAML or JSON a name '
                f'written without quotes can be read as something else than what was written, so write it in quotes')

    if isinstance(value, (bool, int, float)):
        # 16 digits read as a whole number are the 16 characters that were written (an octal or a binary reading
        # gives fewer digits): the cure can show them
        digits = str(value)
        if isinstance(value, int) and not isinstance(value, bool) and len(digits) == 16 and digits.isdigit():
            return (f'the "{key}" key of {filename} is written without quotes and was read as a number - '
                    f"write it in quotes: {key}: '{digits}'")

        return (f'the "{key}" key of {filename} is written without quotes and was read as {read}, which is not '
                f'what was written - write it in quotes there')

    return f'the "{key}" key of {filename} must be text (alias, UID or alias,UID): it is {read}'

def split_cmeta_name(
    name: Optional[str],  # alias | UID | alias,UID.
) -> tuple:
    """
        Split a cMeta name into its alias and its UID: the part after the LAST comma is the UID only when it is a
        valid UID, otherwise the whole name is the alias - an alias may hold commas
        ("Kim Doe, joined Example Co, 20260922,5ca1ab1e5ca1ab1e" -> the alias before the last comma and the UID).

        Args:
            name (str | None): alias | UID | alias,UID.

        Returns:
            tuple: (alias, uid) - '' for what the name does not hold, the UID lower-cased. A value that is not
            text holds neither: it is never turned into a name (see name_not_text).

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    if name is not None and not isinstance(name, str):
        return '', ''

    name = str(name or '').strip()

    if is_valid_cmeta_uid(name):
        return '', name.lower()

    left, sep, right = name.rpartition(',')
    if sep and is_valid_cmeta_uid(right.strip()):
        return left.strip(), right.strip().lower()

    return name, ''

def alias_ends_with_uid(
    alias: Optional[str],  # The alias to check.
) -> bool:
    """
        Whether the part after the last comma of an alias is a valid UID: such an alias reads as alias,UID, so it
        could never be named by itself - a new alias is refused for it (an existing one still resolves by its UID).

        Args:
            alias (str | None): The alias to check.

        Returns:
            bool: True when the alias ends with "," and a valid UID.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    _, sep, right = str(alias or '').rpartition(',')

    return bool(sep) and is_valid_cmeta_uid(right.strip())

def is_valid_category_alias(
    alias: str,  # The string to validate as category alias.
):
    """
        Validate if category alias is valid (Windows, Linux, MacOS)

        Args:
            alias (str): The string to validate as category alias.

        Returns:
            dict: Dictionary with 'return': 0 if valid, or 'return': 1 and 'error' if invalid.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    
    r = is_valid_cmeta_alias(alias)
    if r['return']>0: return r

    if ' ' in alias:
        return {'return': 1, 'error': f'Invalid alias "{alias}". Cannot contain spaces'}

    if alias.startswith('.'):
        return {'return': 1, 'error': f'Invalid alias "{alias}". Cannot start with a dot'}
    
    if alias.endswith('.'):
        return {'return': 1, 'error': f'Invalid alias "{alias}". Cannot end with a dot'}

    if alias != alias.lower():
        return {'return': 1, 'error': f'Invalid alias "{alias}". Cannot have capital letters'}

    # Check for reserved names on Windows (case-insensitive)
    reserved_names = {'CON', 'PRN', 'AUX', 'NUL', 'COM1', 'COM2', 'COM3', 'COM4', 
                      'COM5', 'COM6', 'COM7', 'COM8', 'COM9', 'LPT1', 'LPT2', 
                      'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'}

    base_name = alias.split('.')[0].upper()
    if base_name in reserved_names:
        return {'return': 1, 'error': f'Invalid alias "{alias}". Reserved name on Windows'}
    
    return {'return':0}

def is_valid_cmeta_alias(
    alias: str,  # The string to validate as a CMeta alias.
):
    """
        Validate if alias is valid for Windows, Linux, and MacOS filesystems.

        Checks for invalid characters and problematic patterns that would cause
        issues when used as directory names across different operating systems.

        Args:
            alias (str): The string to validate as a CMeta alias.

        Returns:
            dict: Dictionary with 'return': 0 if valid, or 'return': 1 and 'error' if invalid.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    invalid_chars = '<>:"/\\|?*'

    if any(char in alias for char in invalid_chars):
        return {'return': 1, 'error': f'Invalid characters in alias "{alias}" - it cannot contain: {invalid_chars}'}
    
    # Check for leading/trailing spaces or dots (problematic on Windows)
    if alias != alias.strip():
        return {'return': 1, 'error': f'Invalid alias "{alias}". Cannot have leading/trailing spaces'}

    # Commas are fine, but not a UID after the last one: the alias would read as alias,UID
    if alias_ends_with_uid(alias):
        return {'return': 1, 'error': f'Invalid alias "{alias}". The part after its last comma is a UID, so it would read as alias,UID'}

    return {'return':0}

def parse_cmeta_name(
    name: Optional[Union[str, Dict[str, Any]]],  # The name string or dict to parse. Can be None.
    key: Optional[str] = None,  # If provided, keys will be '{key}_alias' and '{key}_uid'.
) -> Dict[str, Any]:
    """
        Parse cMeta name (alias | uid | alias,uid), returning a dict.

        Args:
            name (Optional[str|dict]): The name string or dict to parse. Can be None.
            key (Optional[str]): If provided, keys will be '{key}_alias' and '{key}_uid'.

        Returns:
            Dict[str, Any]: {'return': 0, 'name': {keyed alias/uid or just alias/uid}}.
                            If error, returns {'return': 1, 'error': ...}
                            If input is dict, returns it unchanged as {'return': 0, 'name': name}
                            A value that is neither text nor a dict (a number that YAML or JSON made of a
                            name written without quotes) is an error: it is never turned into a name.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    if isinstance(name, dict):
        return {'return': 0, 'name': name}

    if name is None:
        alias, uid = None, None
    elif not isinstance(name, str):
        return {'return': 1, 'error': name_not_text(name)}
    else:
        # One rule for every name: the part after the last comma is the UID only when it is one (split_cmeta_name)
        name = name.strip()
        alias, uid = split_cmeta_name(name)
        alias, uid = alias or None, uid or None

    result = {}
    
    if alias is not None and is_valid_cmeta_uid(alias):
        return {'return':1, 'error':f"alias can't be a UID in {name}"}

    if key is not None:
        if alias is not None:
            result[f"{key}_alias"] = alias
        if uid is not None:
            result[f"{key}_uid"] = uid
    else:
        if alias is not None:
            result["alias"] = alias
        if uid is not None:
            result["uid"] = uid
    
    return {'return': 0, 'name': result}


def restore_cmeta_name(
    name: Dict[str, Any],  # Dict containing alias/uid or {key}_alias/{key}_uid.
    key: Optional[str] = None,  # Optional key to use for lookup.
    fail_on_error: bool = False,  # If True, raise error on failure.
) -> Dict[str, Any]:
    """
        Restore cMeta name string from canonicalized dict.

        Args:
            name (Dict[str, Any]): Dict containing alias/uid or {key}_alias/{key}_uid.
            key (Optional[str]): Optional key to use for lookup.
            fail_on_error (bool): If True, raise error on failure.

        Returns:
            Dict[str, Any]: {'return': 0, 'name': restored_string}.
                            If error, returns {'return': 1, 'error': ...}

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    if key is not None:
        alias = name.get(f"{key}_alias")
        uid = name.get(f"{key}_uid")
    else:
        alias = name.get("alias")
        uid = name.get("uid")

    if alias is not None and uid is not None:
        restored = f"{alias},{uid}"
    elif alias is not None:
        restored = alias
    elif uid is not None:
        restored = uid
    else:
        restored = None

    return {'return': 0, 'name': restored}



def parse_cmeta_obj(
    obj: Optional[Union[str, Dict[str, Any]]],  # Object string or dict to parse.
    key: Optional[str] = None,  # Optional key prefix for dict keys.
    fail_on_error: bool = False,  # If True, raise error on failure.
) -> Dict[str, Any]:
    """
        Parse cMeta object string (repo_name:cmeta_name or cmeta_name) into dict.

        Args:
            obj (Optional[str|dict]): Object string or dict to parse.
            key (Optional[str]): Optional key prefix for dict keys.
            fail_on_error (bool): If True, raise error on failure.

        Returns:
            Dict[str, Any]: {'return': 0, 'obj_parts': {repo/name parts}}.
                            If error, returns {'return': 1, 'error': ...}
                            If input is dict, returns it unchanged as {'return': 0, 'obj_parts': obj}

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    if isinstance(obj, dict):
        return {'return': 0, 'obj_parts': obj}

    if obj is None:
        repo = None
        name = None
    elif not isinstance(obj, str):
        # (a number that YAML or JSON made of a name written without quotes: never turned into a name)
        return _error(name_not_text(obj), 1, None, fail_on_error)
    else:
        obj = obj.strip()
        if not obj:
            repo = None
            name = None
        else:
            if '::' in obj:
                return _error(f'cMeta obj must not have :: in "{obj}"', 1, None, fail_on_error)             
            elif ':' in obj:
                repo, name = obj.split(':', 1)
                repo = repo.strip() or None
                name = name.strip() or None
            else:
                repo = None
                name = obj

    if repo:
        r = parse_cmeta_name(repo, key + '_repo' if key else 'repo')
        if r['return'] > 0:
            return r
        repo_dict = r['name']
    else:
        repo_dict = {}

    if name:
        r = parse_cmeta_name(name, key)
        if r['return'] > 0:
            return r
        name_dict = r['name']
    else:
        name_dict = {}

    result = {**repo_dict, **name_dict}
    
    return {'return': 0, 'obj_parts': result}

def restore_cmeta_obj(
    obj_parts: Dict[str, Any],  # Dict with repo/name parts.
    key: Optional[str] = None,  # Optional key prefix.
    fail_on_error: bool = False,  # If True, raise error on failure.
) -> Dict[str, Any]:
    """
        Restore cMeta object string from canonicalized dict.

        Args:
            obj_parts (Dict[str, Any]): Dict with repo/name parts.
            key (Optional[str]): Optional key prefix.
            fail_on_error (bool): If True, raise error on failure.

        Returns:
            Dict[str, Any]: {'return': 0, 'obj': restored_string}.
                            If error, returns {'return': 1, 'error': ...}

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    r = restore_cmeta_name(obj_parts, key + '_repo' if key else 'repo', fail_on_error=fail_on_error)
    if r['return']>0: return r
    repo = r['name']

    r = restore_cmeta_name(obj_parts, key, fail_on_error=fail_on_error)
    if r['return']>0: return r
    name = r['name']
    
    if repo and name:
        obj = f"{repo}:{name}"
    elif name:
        obj = name
    else:
        obj = None

    return {'return':0, 'obj':obj}

def parse_cmeta_ref(
    ref: Optional[Union[str, Dict[str, Any]]],  # Ref string or dict to parse.
    fail_on_error: bool = False,  # If True, raise error on failure.
    do_not_fail_if_no_sep: bool = False, # If True, do not fail if no :: and just return as artifact
) -> Dict[str, Any]:
    """
        Parse cMeta ref string (category_obj::artifact_obj) into dict.

        Args:
            ref (Optional[str|dict]): Ref string or dict to parse.
            fail_on_error (bool): If True, raise error on failure.
            do_not_fail_if_no_sep (bool): Treat a reference without ``::`` as an artifact reference.

        Returns:
            Dict[str, Any]: {'return': 0, 'ref_parts': {category/artifact parts}}.
                            If error, returns {'return': 1, 'error': ...}
                            If input is dict, returns it unchanged as {'return': 0, 'ref_parts': ref}

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    if isinstance(ref, dict):
        return {'return': 0, 'ref_parts': ref}

    if ref is None:
        result = {}
    elif not isinstance(ref, str):
        return _error(name_not_text(ref), 1, None, fail_on_error)
    else:
        category_parts = {}

        ref = ref.strip()
        if "::" in ref:
            category_part, artifact_part = ref.split("::", 1)
            category_part = category_part.strip() or None
            artifact_part = artifact_part.strip() or None
        else:
            if do_not_fail_if_no_sep:
                category_part = None
                category_parts = {}
                artifact_part = ref
            else:
                return _error(f'cMeta ref must have :: in "{ref}"', 1, None, fail_on_error)

        if category_part:
            r = parse_cmeta_obj(category_part, key="category", fail_on_error=fail_on_error)
            if r['return']>0: return r
            category_parts = r['obj_parts']
        
        if not category_parts and not do_not_fail_if_no_sep:
            return _error(f'category is not defined in cMeta ref "{ref}"', 1, None, fail_on_error)

        r = parse_cmeta_obj(artifact_part, key="artifact", fail_on_error=fail_on_error)
        if r['return']>0: return r
        artifact_parts = r['obj_parts']
    
        result = {**category_parts, **artifact_parts}
    
    return {'return': 0, 'ref_parts': result}


def parse_cmeta_ref_with_path(
    ref,  # Ref string or dict to parse.
    fail_on_error: bool = False,  # If True, raise error on failure.
) -> Dict[str, Any]:
    """
        Parse cMeta ref string (category_obj::artifact_obj) with possible extra path / into dict.

        Args:
            ref (Optional[str|dict]): Ref string or dict to parse.
            fail_on_error (bool): If True, raise error on failure.

        Returns:
            Dict[str, Any]: {'return': 0, 'ref_parts': {category/artifact parts}}.
                            If error, returns {'return': 1, 'error': ...}
                            If input is dict, returns it unchanged as {'return': 0, 'ref_parts': ref}

        Raises:
            Exception: Propagated runtime errors, if any.
    """

    ref_path = None

    if isinstance(ref, dict):
        return {'return': 0, 'ref_parts': ref}

    if not isinstance(ref, str):
        # (None, or a number that YAML or JSON made of a name written without quotes: a plain error, as documented)
        return _error(name_not_text(ref) or 'a cMeta ref is text (category::artifact): none was given', 1, None, fail_on_error)

    ref = ref.strip()

    j = ref.find('::')
    if j<0:
        return _error(f'cMeta ref must have :: in "{ref}"', 1, None, fail_on_error)

    j1 = ref.find('/', j)
    if j1>0:
        ref_path = ref[j1+1:]
        ref = ref[:j1]

    result = parse_cmeta_ref(ref, fail_on_error)
    if result['return']>0: return result

    if ref_path:
        result['path'] = ref_path

    return result


def restore_cmeta_ref(
    ref_parts: Dict[str, Any],  # Dict with category/artifact parts.
    fail_on_error: bool = False,  # If True, raise error on failure.
) -> Dict[str, Any]:
    """
        Restore cMeta ref string from canonicalized dict.

        Args:
            ref_parts (Dict[str, Any]): Dict with category/artifact parts.
            fail_on_error (bool): If True, raise error on failure.

        Returns:
            Dict[str, Any]: {'return': 0, 'ref': restored_string}.
                            If error, returns {'return': 1, 'error': ...}

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    r = restore_cmeta_obj(ref_parts, key="category", fail_on_error=fail_on_error)
    if r['return']>0: return r
    category = r['obj']

    r = restore_cmeta_obj(ref_parts, key="artifact", fail_on_error=fail_on_error)
    if r['return']>0: return r
    artifact = r['obj']

    if category and artifact:
        ref = f"{category}::{artifact}"
    elif artifact:
        return _error(f"category is not present in cMeta ref {ref_parts} ", 1, None, fail_on_error)
    elif category:
        ref = f"{category}::"
    else:
        ref = None

    return {'return':0, 'ref':ref}

def get_sort_key_cmeta_obj_alias_or_uid(
    item: dict,  # Dictionary containing 'cmeta_ref_parts' with artifact identifiers.
):
    """
        Get a sort key from a CMeta object for sorting by alias or UID.

        Extracts the artifact identifier for sorting, prioritizing lowercase alias,
        then regular alias, then UID.

        Args:
            item (dict): Dictionary containing 'cmeta_ref_parts' with artifact identifiers.

        Returns:
            str or None: The artifact's lowercase alias, alias, or UID for sorting.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    cmeta_ref_parts = item.get("cmeta_ref_parts", {})
    return (
        cmeta_ref_parts.get("artifact_alias_lowercase")
        or cmeta_ref_parts.get("artifact_alias")
        or cmeta_ref_parts.get("artifact_uid")
    )

# The forms of a date at the start of an alias (date_in_alias), the most precise first; each is followed by a
# separator or the end of the alias (_ALIAS_DATE_END)
_ALIAS_DATE_FORMS = (
    (r'(\d{4})(\d{2})(\d{2})[.\-_](\d{2})(\d{2})(\d{2})', '%Y%m%d%H%M%S'),   # 20261105-143000
    (r'(\d{4})(\d{2})(\d{2})[.\-_](\d{2})(\d{2})',        '%Y%m%d%H%M'),     # 20261105-1430
    (r'(\d{4})-(\d{2})-(\d{2})',                           '%Y%m%d'),         # 2026-11-05
    (r'(\d{4})(\d{2})(\d{2})',                             '%Y%m%d'),         # 20261105
    (r'(\d{4})(\d{2})',                                    '%Y%m'),           # 202611
    (r'(\d{4})',                                           '%Y'),             # 2026
)

# The unknown part of a date written with x, eight characters, the digits first: a month, a year, a decade, a century
_ALIAS_DATE_WITH_X = r'(\d{6}x{2}|\d{4}x{4}|\d{3}x{5}|\d{2}x{6})'

_ALIAS_DATE_END = r'(?=[.\-_ ]|$)'

def date_in_alias(
    alias,  # The alias (or any text) that may start with a date.
) -> Optional[dict]:
    """
        The date an alias starts with, as the dated categories name their artifacts (20261105.a note).

        Read, each followed by ".", "-", "_", a space or the end of the alias: a day (20261105, 2026-11-05),
        a day with a time (20261105-1430, 20261105-143000), a month (202611), a year (2026), and a date whose
        unknown part is written with x (2026xxxx, 202604xx, 198xxxxx: eight characters, the digits first).
        A range starts with its first date (2020-2022, 20260101-20260131). What follows the date is not read,
        and digits that make no date (20261301) are not one.

        Args:
            alias (str): The alias (or any text) that may start with a date.

        Returns:
            dict or None: {'text': the date as written, 'date': datetime - the start of the period (2026 is
                2026-01-01 00:00, 202604xx is 2026-04-01)}, or None when the alias starts with no date.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    import re
    from datetime import datetime

    text = str(alias or '').strip()

    for pattern, date_format in _ALIAS_DATE_FORMS:
        match = re.match(pattern + _ALIAS_DATE_END, text)
        if match:
            try:
                return {'text': match.group(0), 'date': datetime.strptime(''.join(match.groups()), date_format)}
            except ValueError:
                continue    # looked like a date but is not a real one - try a shorter reading

    match = re.match(_ALIAS_DATE_WITH_X + _ALIAS_DATE_END, text, re.IGNORECASE)
    if match:
        # the digits give the start of what is known (198xxxxx: 1980-01-01)
        digits = match.group(0).lower().rstrip('x')
        known = digits[:4].ljust(4, '0') + (digits[4:6] or '01') + '01'
        try:
            return {'text': match.group(0), 'date': datetime.strptime(known, '%Y%m%d')}
        except ValueError:
            pass

    return None
