"""
cMeta category functions

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import os
from cmeta.category import InitCategory

from cmeta.utils import names

# What is said where code was written into a sealed-only repository
WAITS = ('The category is of a sealed-only repository: its code counts after a holder of the key looked at it and gave '
         'their word (cx protection vouch <repository>).')

class Category(InitCategory):
    """
    Various Utils
    """

    ###############################################################################################
    def __init__(
        self,
        *args,  # Positional argument value.
        **kwargs,  # Value for kwargs.
    ):
        """
        __init__ function.

        Args:
            *args: Positional argument value.
            **kwargs: Value for kwargs.

        Returns:
            dict: Operation result.

        Raises:
            Exception: Propagated runtime errors, if any.
        """
        super().__init__(*args, module_file_path = __file__, **kwargs)


    ###############################################################################################
    def delete(
        self,
        params: dict,  # cMeta parameters.
    ):
        """
            Delete category.

            @base.delete_

            Args:
                params (dict): cMeta parameters.

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error.
                    - **error** (str): Error message if `return > 0`.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        control = params.get('ctx',{}).get('control',{})

        con = control.get('con', False)
        verbose = control.get('verbose', False)

        p = self._prepare_input_from_params(params, base = True)

        r = self.cm.access(p)
        if r['return']>0: return r

        deleted_artifacts = r.get('deleted_artifacts', [])
        reindex = False

        for artifact in deleted_artifacts:
            cmeta = artifact['cmeta']
            if not cmeta.get('no_index', False):
                reindex = True
                break
 
        if reindex:
            if con:
                print('')

            rx = self.cm.repos.index(clean=True, con=con, verbose=verbose)
            if rx['return']>0: return rx

        return r


    ###############################################################################################
    def create(
        self,
        params: dict,  # cMeta parameters.
    ):
        """
            Create new category with commands.

            @base.create_

            Args:
                params (dict): cMeta parameters.

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error.
                    - **error** (str): Error message if `return > 0`.
                    - **path** (str): Path to the created category.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = params.get('ctx',{}).get('control',{}).get('con', False)

        arg1 = params.get('arg1')

        if arg1 is not None and arg1.strip() != '':
            r = names.parse_cmeta_obj(arg1, fail_on_error = self.fail_on_error)
            if r['return'] >0: return r
            arg1_obj_parts = r['obj_parts']
            arg1_alias = arg1_obj_parts.get('alias')
            if arg1_alias is not None:
                arg1_alias = arg1_alias.strip()
                r = names.is_valid_category_alias(arg1_alias)
                if r['return'] >0: return r         

        # Will create deep copy of params
        p = self._prepare_input_from_params(params, base = True)

        meta = p.setdefault('meta', {})
        if 'last_api_version' not in meta: 
            meta['last_api_version'] = 1

        if 'base_category_default_api_versions' not in meta:
            meta['base_category_default_api_versions'] = {'1': 1}

        if 'yaml' not in p:
            p['yaml'] = True

        result = self.cm.access(p)
        if result['return']>0: return result

        path = result['path']

        api_path = os.path.join(path, 'api')
        if not os.path.isdir(api_path):
            os.makedirs(api_path)

        api_filepath = os.path.join(api_path, 'v1.py')

        # A category that comes with its API code - indexed as it is ("cx category index" of a folder a sync
        # or a copy brought) or written before "cx category add" - keeps it; only a missing one is made from
        # the template. Before, the call failed here although the category was made and indexed.
        if os.path.exists(api_filepath):
            return result

        api_template_filepath=os.path.join(self.path, 'v1-template.py')

        import shutil

        shutil.copyfile(api_template_filepath, api_filepath)

        print (f'API code was created in "{api_filepath}"')

        if self._waits_for_vouch(path):
            result['waits_for_vouch'] = True
            if con:
                print(WAITS)

        return result

    ###############################################################################################
    def move(
        self,
        params: dict,  # cMeta parameters.
    ):
        """
            Move/rename category.

            @base.move_

            Args:
                params (dict): cMeta parameters.

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error.
                    - **error** (str): Error message if `return > 0`.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = params.get('ctx',{}).get('control',{}).get('con', False)

        # Check that move and not rename!
        arg1 = params.get('arg1', None)
        arg2 = params.get('arg2', None)

        copy = params.get('copy', False)

        arg1_obj_parts = {}
        if arg1 is not None:
            r = names.parse_cmeta_obj(arg1, fail_on_error = self.fail_on_error)
            if r['return'] >0: return r
            arg1_obj_parts = r['obj_parts']

        arg2_obj_parts = {}
        if arg2 is not None:
            r = names.parse_cmeta_obj(arg2, fail_on_error = self.fail_on_error)
            if r['return'] >0: return r
            arg2_obj_parts = r['obj_parts']

        arg1_alias = arg1_obj_parts.get('alias')
        arg2_alias = arg2_obj_parts.get('alias')

        if not copy and arg1_alias is not None and arg2_alias is not None and arg1_alias != arg2_alias:
            return {'return':1, 'error':'renaming a category is not allowed for backward compatibility reasons. Please create a new category instead.'}

        # p will be deep copied from params
        p = self._prepare_input_from_params(params, base = True)

        result = self.cm.access(p)

        return result

    ###############################################################################################
    def _waits_for_vouch(
        self,
        path,  # The folder of a category.
    ):
        """
            Whether the code of a category counts only after a holder of a key gave their word for it: it lies in a
            sealed-only repository (cmeta/protected.py, code_reader - an engine core from before that has none).
        """

        from cmeta import protected as pr

        return getattr(pr, 'code_reader', lambda _path: None)(path) is not None

    ###############################################################################################
    def _one_category(
        self,
        arg1,  # The category as its caller named it.
    ):
        """
            The one category that a name means: (the artifact as `find` gives it, None) or (None, the error).
        """

        from cmeta import protected as pr

        if not hasattr(pr, 'code_reader'):
            return None, {'return': 1, 'error': 'this process runs the engine of before this command - it was not started again '
                                                'after the engine was upgraded: nothing is done (start it again, or ask from a shell)'}

        if arg1 is None or str(arg1).strip() == '':
            return None, {'return': 1, 'error': 'which category? (its alias, its UID or alias,UID)'}

        r = self.cm.access({'category': 'category,dd9ea50e7f76467f', 'command': 'find', 'arg1': arg1, 'con': False})
        if r['return'] > 0: return None, r

        found = r.get('artifacts') or []
        if len(found) != 1:
            return None, {'return': 1, 'error': f'category "{arg1}" not found' if not found else
                                               f'more than 1 category found for "{arg1}": name it with its UID'}

        return found[0], None

    ###############################################################################################
    def code_(
        self,
        ctx: dict,  # cMeta context.
        arg1: str = None,  # The category (alias, UID or alias,UID).
        as_at: str = None,  # The day to look at (YYYY, YYYYMM, YYYYMMDD, YYYY-MM-DD; a partial date is its end). Today without one.
        api_version: str = None,  # One API version alone.
    ):
        """
            The code of a category over time: for each API version, the code that is in force on a day - a dated
            entry `ck/<day>[-<tag>]/api/v<N>.py` of a category that says `api_dated: yes`, else the folder `api` -
            and the dated entries that there are. It reads; nothing is changed.

            Args:
                ctx (dict): cMeta context.
                arg1 (str): The category (alias, UID or alias,UID).
                as_at (str | None): The day to look at; today without one.
                api_version (str | None): One API version alone.

            Returns:
                dict: return, category, path, api_dated, as_at, versions ([{version, in_force: {entry, path} |
                      None, entries: [{name, day, path, state}]}] - `entry` None: the folder `api`; `state`:
                      "earlier", "in force" or "later").
        """
        import re

        from cmeta import protected as pr

        con = ctx.get('control', {}).get('con', False)

        category, r = self._one_category(arg1)
        if r is not None: return r

        try:
            day = pr.norm_date(as_at) if as_at not in (None, '') else pr.today()
        except ValueError as e:
            return {'return': 1, 'error': str(e)}

        path, meta = category['path'], category['cmeta']

        # (a category of a sealed-only repository: its code is what the repository's sealed list names - what lies
        # in the folder beside that is no code, and is not shown as code)
        reader = pr.code_reader(path)
        if reader is not None:
            why = reader.open_for_this_call()
            if why is None:
                try:
                    meta = pr.vouched_meta(reader, path)
                except (pr.Refused, OSError) as e:
                    why = str(e)
            if why is not None:
                return {'return': 1, 'error': f'the code of category "{arg1}" is not looked at: {why}'}
        isfile = reader.isfile if reader is not None else os.path.isfile
        names = reader.names if reader is not None else (lambda folder: sorted(os.listdir(folder)) if os.path.isdir(folder) else [])

        dated = pr.code_in_time(meta)

        # the versions that there is code of: in the folder `api`, and in the dated entries
        versions = set()
        places = [os.path.join(path, 'api')]
        ck = os.path.join(path, 'ck')
        places += [os.path.join(ck, name, 'api') for name in names(ck) if pr.RE_DAY.match(name)]
        for place in places:
            for f in names(place):
                m = re.match(r'^v([0-9]+)\.py$', f)
                if m:
                    versions.add(m.group(1))
        if api_version not in (None, ''):
            versions &= {str(api_version)}

        out = []
        for version in sorted(versions, key = int):
            entries = pr.code_entries(path, version, reader = reader)
            then = pr.code_at(path, version, day, reader = reader)
            folder_file = os.path.join(path, 'api', f'v{version}.py')

            in_force = None
            if dated and then['entry'] is not None:
                in_force = {'entry': then['entry']['name'], 'path': then['entry']['path']}
            elif isfile(folder_file):
                in_force = {'entry': None, 'path': folder_file}

            rows = []
            for e in entries:
                state = 'later' if e['day'] > day else 'in force' if dated and then['entry'] is not None and e['name'] == then['entry']['name'] else 'earlier'
                rows.append({'name': e['name'], 'day': e['day'], 'path': e['path'], 'state': state})

            out.append({'version': version, 'in_force': in_force, 'entries': rows})

        if con:
            name = category['cmeta_ref_parts'].get('artifact_alias') or arg1
            print(f'Category {name}: its code as at {day}' + ('' if dated else ' (it does not say api_dated: yes - the folder api alone is run)'))
            if reader is not None:
                print('  (a category of a sealed-only repository: its code is what the sealed list of the repository names)')
            for v in out:
                print('')
                where = 'nothing' if v['in_force'] is None else os.path.relpath(v['in_force']['path'], path).replace(os.sep, '/')
                print(f'  API v{v["version"]}: in force: {where}')
                if isfile(os.path.join(path, 'api', f'v{v["version"]}.py')):
                    print(f'    {"api":<24} {"before the first dated entry" if v["entries"] else "its only code"}')
                for e in v['entries']:
                    print(f'    {e["name"]:<24} {e["state"] if dated else "not run"}')

        out = {'return': 0, 'category': category['cmeta'].get('artifact'), 'path': path, 'api_dated': dated, 'as_at': day, 'versions': out}
        if reader is not None:
            out['vouched'] = True

        return out

    ###############################################################################################
    def code_add_(
        self,
        ctx: dict,  # cMeta context.
        arg1: str = None,  # The category (alias, UID or alias,UID).
        day: str = None,  # The day from which the new code counts (YYYYMMDD or YYYY-MM-DD). Today without one.
        tag: str = None,  # A word after the day (`<day>-<tag>`): a second entry of one day, such as a correction.
    ):
        """
            A new dated entry of a category's code, to change: `ck/<day>[-<tag>]/api/` is made as a copy of the code
            that is in force on that day (the newest dated entry not later than it, else the folder `api`), and the
            category says `api_dated: yes` from then on. The code of the entry counts from its day: one of a later
            day is run by a call `as_at` that day alone until the day comes. An entry that is there is never
            written over - a correction is a new entry.

            Args:
                ctx (dict): cMeta context.
                arg1 (str): The category (alias, UID or alias,UID).
                day (str | None): The day from which the new code counts; today without one.
                tag (str | None): A word after the day.

            Returns:
                dict: return, entry (its name), path (its folder `api`), files (how many were copied), copied_from
                      (the entry that was copied - None: the folder `api`), declared (the word was written now).
        """
        import datetime
        import re
        import shutil

        from cmeta import protected as pr

        con = ctx.get('control', {}).get('con', False)

        category, r = self._one_category(arg1)
        if r is not None: return r

        path, meta = category['path'], category['cmeta']

        # the day, whole: a part of a date would stand for the END of its period, which is no day to begin at
        if day in (None, ''):
            day = datetime.date.today().strftime('%Y%m%d')
        else:
            digits = re.sub(r'[^0-9]', '', str(day))
            try:
                if len(digits) != 8:
                    raise ValueError
                datetime.date(int(digits[:4]), int(digits[4:6]), int(digits[6:]))
            except ValueError:
                return {'return': 1, 'error': f'"{day}" is no day (YYYYMMDD or YYYY-MM-DD): nothing was made'}
            day = digits

        if tag not in (None, '') and not re.match(r'^[A-Za-z0-9][A-Za-z0-9_-]*$', str(tag)):
            return {'return': 1, 'error': f'the tag "{tag}" holds more than letters, digits, - and _: nothing was made'}

        entry = day if tag in (None, '') else f'{day}-{tag}'
        target = os.path.join(path, 'ck', entry, 'api')

        # the scope of the call, as for every write into a repository: one that it hides, or may not write into, gets
        # no code either; neither does a protected repository that stays locked on this machine
        parts = category.get('cmeta_ref_parts') or {}
        why = self.cm.repos.write_refused(parts.get('repo_alias'), parts.get('repo_uid'))
        if why is not None:
            return {'return': 1, 'error': f'adding code to a category refused: {why}'}

        row = pr.row_of(path)
        if row is not None and (row.get('gone') or row.get('strange')):
            return {'return': 1, 'error': 'adding code to a category refused: its repository is a protected one that stays locked on this '
                                          'machine (cx protection status says why): nothing was made'}

        # a link under the name of the entries' folder, or of the entry, would lead the copy elsewhere
        for step in (os.path.join(path, 'ck'), os.path.join(path, 'ck', entry)):
            if os.path.islink(step):
                return {'return': 1, 'error': f'"{step}" is a link: the code of a category is kept in its own folders - nothing was made'}

        if os.path.lexists(target):
            return {'return': 1, 'error': f'the dated entry "{entry}" of this category holds code already ("{target}"): '
                                          'it is never written over - a correction is a new entry (--tag=...)'}

        # (the code of a sealed-only repository may be sealed: `cx protection vouch <repository> --sealed`)
        sealed = pr.SUFFIX if self._waits_for_vouch(path) else ''
        is_api = lambda name: re.match(r'^v[0-9]+\.py$', name[:-len(sealed)] if sealed and name.endswith(sealed) else name) is not None

        # what is copied: the code in force on that day - the newest dated entry not later than it that holds code of
        # any version, else the folder `api`
        source, copied_from = None, None
        ck = os.path.join(path, 'ck')
        if os.path.isdir(ck):
            for name in sorted((n for n in os.listdir(ck) if pr.RE_DAY.match(n)), key = lambda n: (pr.RE_DAY.match(n).group(1), n)):
                api = os.path.join(ck, name, 'api')
                if pr.RE_DAY.match(name).group(1) <= day and os.path.isdir(api) and any(is_api(f) for f in os.listdir(api)):
                    source, copied_from = api, name

        # of the entries of one day the one whose name sorts last is in force: a new one that sorts before it would
        # never run
        if copied_from is not None and pr.RE_DAY.match(copied_from).group(1) == day and entry < copied_from:
            return {'return': 1, 'error': f'the entry "{copied_from}" of the same day sorts after "{entry}", and of the entries of one day the '
                                          'last one is in force: the new code would never run - choose a tag that sorts after it '
                                          '(--tag=...); nothing was made'}
        if source is None:
            source = os.path.join(path, 'api')

        if not os.path.isdir(source) or not any(is_api(f) for f in os.listdir(source)):
            return {'return': 1, 'error': f'this category has no code to begin from (no "{os.path.join(path, "api")}" with v<N>.py): nothing was made'}

        # made beside its place and put there by one rename: a half-made entry is never found as code
        aside = target + '.tmp-' + os.urandom(4).hex()
        os.makedirs(os.path.dirname(target), exist_ok = True)
        def copy_file(src, dst):
            """One file: a sealed one is bound to its place, and is sealed again for the place that it gets."""
            if not (sealed and src.endswith('.py' + sealed)):
                return shutil.copy2(src, dst)

            plain, to = src[:-len(sealed)], os.path.join(target, os.path.relpath(dst, aside))[:-len(sealed)]
            with open(dst, 'xb') as h:
                h.write(pr.resealed_code(row, pr.key_of(row), plain, to))
            return dst

        try:
            shutil.copytree(source, aside, ignore = shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'), copy_function = copy_file)
            os.rename(aside, target)
        except BaseException:
            shutil.rmtree(aside, ignore_errors = True)
            raise

        files = sum(len(fs) for _r, _d, fs in os.walk(target))

        # (in a sealed-only repository code counts as the sealed list names it: a new entry waits for a holder's word)
        waits = self._waits_for_vouch(path)

        declared = False
        if not pr.code_in_time(meta):
            r = self.cm.access({'category': 'category,dd9ea50e7f76467f', 'command': 'update', 'arg1': category['cmeta'].get('artifact'),
                                'meta': {pr.CODE_IN_TIME: True}, 'con': False})
            if r['return'] > 0:
                r['error'] = f'the entry "{entry}" was made ("{target}"), and the word api_dated could not be written into the category: ' + str(r.get('error'))
                return r
            declared = True

        if con:
            print(f'The dated entry "{entry}" was made: "{target}" ({files} file(s), a copy of '
                  + ('the folder api' if copied_from is None else f'the entry "{copied_from}"') + ').')
            if day > datetime.date.today().strftime('%Y%m%d'):
                print(f'Its code counts from {day}: until that day a call with --as_at={day} runs it.')
            else:
                print(f'Its code counts from {day}.')
            if declared:
                print('The category says "api_dated: yes" from now on.')
            if waits:
                print(WAITS + (' Until then the category is not found: its _cmeta was changed.' if declared else ''))

        out = {'return': 0, 'entry': entry, 'path': target, 'files': files, 'copied_from': copied_from, 'declared': declared}
        if waits:
            out['waits_for_vouch'] = True

        return out
