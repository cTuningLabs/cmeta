"""
cMeta config functions

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import os

from cmeta import utils
from cmeta.category import InitCategory

_look_alikes_said = set()   # the folders of configs named like one of the home's own, in other repositories: said once per process

class Category(InitCategory):
    """
    """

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


    ############################################################
    def _the_home_s_own(
        self,
        p,  # The request of the base command that answered `r`.
        r,  # Its answer.
    ):
        """
            A setting of this machine asked by its name alone, when several repositories carry a config of that
            name: the one of the home's own repository (`Repos.own_repo`) is the machine's, and the base command
            is asked again for that one, by its repository and its UID. The others are said once per process: a
            repository whose content somebody else writes can bring a config of the name of the machine's own -
            `cserver`, `default` - and a lookup by the name alone then answered "more than 1 artifact found", for
            the server that reads its config too (2026-12-15).

            Nothing changes when one repository alone carries the name or when the name says its repository
            (`<repository>:<name>`). When several carry it and none is the home's own, the error stands as before
            and lists them in `several`.

            Returns:
                dict: the answer for the home's own config, or `r` as it came (with `several` in that last case).
        """
        arg1 = p.get('arg1')

        if r.get('return', 0) == 0 or r.get('return') == 16 or not isinstance(arg1, str) or arg1 == '' or ':' in arg1:
            return r

        # (this file is loaded again by a server that was not restarted since an upgrade, and keeps its core)
        own_repo = getattr(self.cm.repos, 'own_repo', None)
        if own_repo is None:
            return r

        rr = self.cm.access({'category': p['category'], 'command': 'find', 'arg1': arg1, 'base': True, 'con': False})
        found = rr.get('artifacts') or [] if rr.get('return', 1) == 0 else []
        if len(found) < 2:
            return r

        own = own_repo()
        mine = [a for a in found if self.cm.repos.in_own_repo(a, own)]
        if len(mine) != 1:
            # Several repositories carry the name and none of them is the home's own: nobody can say which one
            # is meant. The error stands, and names them (`several`) for a reader that must not go on with its
            # defaults when its settings cannot be read (a server: its pages refuse, see their _cserver_config)
            r = dict(r)
            r['several'] = [{'repo': (a.get('cmeta_ref_parts') or {}).get('repo_alias') or (a.get('cmeta_ref_parts') or {}).get('repo_uid', ''),
                             'path': a.get('path', '')} for a in found]
            r['error'] = (f'the config "{arg1}" is in {len(found)} repositories and none of them is the home\'s own: '
                          + '; '.join(f'"{d["repo"]}" ({d["path"]})' for d in r['several'])
                          + f' - ask for one with its repository in front ("<repository>:{arg1}"), or keep the machine\'s setting in the '
                            f'home\'s own repository ("cx config set {own["alias"] if own else "local"}:{arg1} ...")')
            return r

        for a in found:
            if a is not mine[0] and a.get('path') not in _look_alikes_said:
                _look_alikes_said.add(a.get('path'))

                parts = a.get('cmeta_ref_parts') or {}
                utils.common.console_line(f'the config "{arg1}" is also in the repository "{parts.get("repo_alias") or parts.get("repo_uid", "")}" '
                                          f'({a.get("path", "")}): the one of the home\'s own repository is this machine\'s setting and is '
                                          f'the one read. A config of that name elsewhere is an accident or an attack: look at it, then '
                                          f'remove it - or ask for it with its repository in front',
                                          'warning', logger=self.logger, con=True)

        parts = mine[0]['cmeta_ref_parts']
        name = f'{parts["artifact_alias"]},{parts["artifact_uid"]}' if parts.get('artifact_alias') else parts['artifact_uid']

        p2 = dict(p)
        p2['arg1'] = f'{own["alias"]},{own["uid"]}:{name}'

        return self.cm.access(p2)

    ############################################################
    def test_(
        self,
        ctx: dict,  # cMeta context.
        arg1: str = None,  # Test argument 1.
        flag1: bool = False,  # Test flag 1.
    ):
        """
            Test function.

            Args:
                ctx (dict): cMeta context.
                arg1 (str | None): Test argument 1.
                flag1 (bool): Test flag 1.

            Returns:
                dict: Dictionary with 'return': 0.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        self.logger.debug("RUNNING API v1 test_")

        print (f'arg1={arg1}')
        print (f'flag1={flag1}')

        return {'return':0}

    ############################################################
    def test2(
        self,
        params: dict,  # cMeta parameters.
    ):
        """
            Test function 2.

            Args:
                params (dict): cMeta parameters.

            Returns:
                dict: Dictionary with 'return': 0.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        self.logger.debug("RUNNING API v1 test2")

        import json
        print (json.dumps(params, indent=2))

        return {'return':0}

    ############################################################
    def read(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Read config with default ['data.json']

            @base.read_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = params['ctx']['control'].get('con', False)

        p = self._prepare_input_from_params(params, base = True)

        if 'load_files' not in p:
            p['load_files'] = ['data.json']

        r = self._the_home_s_own(p, self.cm.access(p))

        r['config_cmeta'] = r.get('loaded_files',{}).get('data.json',{}).get('data', {})

        return r

    ############################################################
    def get(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Get config with default ['data.json']

            @base.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = params['ctx']['control'].get('con', False)

        p = self._prepare_input_from_params(params, base = True)

        if 'load_files' not in p:
            p['load_files'] = ['data.json']

        r = self._the_home_s_own(p, self.cm.access(p))

        r['config_cmeta'] = r.get('loaded_files',{}).get('data.json',{}).get('data', {})

        return r

    ############################################################
    def show_(
        self,
        ctx,  # Execution context dictionary with category, command, and control data.
        arg1,  # First positional argument from command input.
    ):
        """
            Show configuration

            @base.create_

            Args:
                ctx: Execution context dictionary with category, command, and control data.
                arg1: First positional argument from command input.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = ctx['control'].get('con', False)

        p = self._prepare_input_from_ctx(ctx)

        p['command'] = 'get'
        p['arg1'] = arg1
        p['con'] = False

        r = self.cm.access(p)
        if r['return']>0: return r

        loaded_files = r['loaded_files']

        config_file_dict = loaded_files.get('data.json',{})
        config_cmeta = config_file_dict.get('data',{})
        r['config_cmeta'] = config_cmeta

        path = config_file_dict['path']

        if con:
            print (f'Configuration "{arg1}" ({path}):')

            print ('')
            flat_cmeta = self.cm.utils.common.flatten_dict(config_cmeta)
            for k in sorted(flat_cmeta):
                v = flat_cmeta[k]
                print (f'--meta.{k}={v}')

        return r

    ############################################################
    def set_(
        self,
        ctx,  # Execution context dictionary with category, command, and control data.
        arg1 = None,  # First positional argument from command input.
        meta = {},  # Input parameter used by this function.
        load_files = None,  # Input parameter used by this function.
        unset = False,  # Input parameter used by this function.
    ):
        """
            Set keys in configuration artifacts

            @base.get_

            Args:
                ctx: Execution context dictionary with category, command, and control data.
                arg1: First positional argument from command input.
                meta: Input parameter used by this function.
                load_files: Input parameter used by this function.
                unset: Input parameter used by this function.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        import copy

        # meta takes keys: a text ("--meta=@file.yaml" reads no file) is refused before the config file is locked
        meta, r = utils.cli.keys_param('meta', meta, {})
        if r: return r

        con = ctx['control'].get('con', False)

        p = {
           'category':ctx['category'],
           'arg1':arg1
        }

        if load_files is not None:
            p['load_files'] = load_files

        if len(meta) == 0:
            p['command'] = 'show'
            p['con'] = con
        else:
            p['command'] = 'get'

        r = self.cm.access(p)
        if r['return']>0: return r

        if len(meta)>0:
            # The values of a config artifact lie in a file of their own (data.json), written below without the base
            # update: the question every other write asks is asked here - may this call write into the repository
            # of the artifact? (The machine's settings kept by the code that serves a call: no scope holds here, see
            # CMeta.access. Without any scope every write goes through, as ever.)
            parts = (r.get('artifact') or {}).get('cmeta_ref_parts') or {}
            why = self.cm.repos.write_refused(parts.get('repo_alias'), parts.get('repo_uid'))
            if why is not None:
                return {'return':1, 'error':f'changing a config refused: {why}'}

            loaded_files = r['loaded_files']

            config_file_dict = loaded_files.get('data.json',{})

            # A data.json that is a link leaving its repository was not read - and is not written through
            if config_file_dict.get('left_out'):
                return {'return':1, 'error':f'changing a config refused: "{config_file_dict.get("path", "")}" is {config_file_dict["left_out"]}'}

            path = config_file_dict['path']

            # Load with lock
            r = utils.files.safe_read_file(path, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
            if r['return']>0: 
                if r['return']!=16: return r

                config_data = {}
                config_file_lock = None
            else:
                config_data = r['data']
                config_file_lock = r['file_lock']
            
            # Update with update_meta
            if unset:
                config_data = self.cm.utils.common.deep_remove(config_data, meta)
            else:
                config_data = self.cm.utils.common.deep_merge(config_data, meta, append_lists=False)

            # Save and release lock
            r = utils.files.safe_write_file(path, config_data, file_lock=config_file_lock, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
            if r['return']>0: return r

            rx = self.cm.access({'category':ctx['category'], 'command':'show', 'arg1':arg1, 'con':con})
            if rx['return']>0: return rx

        return r

    ############################################################
    def unset(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Unset (delete) keys in configuration artifacts

            @self.set_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.set_(**params, unset=True)
