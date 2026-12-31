"""
cMeta repo functions

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from cmeta.category import InitCategory

from cmeta import utils
from datetime import datetime

from . import common

# One artifact UID in two folders (`Repos.index`): the trash a folder settled by "cx repo duplicates" goes to - an
# artifact of this machine's local repository, in the tmp category (cmeta-aops) or else the engine's cache category
TRASH_CATEGORIES = ('tmp,a2551f6124a34cf3', 'cache,1ebdcc1cc30c4022')
TRASH_ALIAS = 'cmeta-duplicate-uids-trash'
TRASH_NAME = 'cx repo duplicates: the copies of artifacts settled there, one folder per copy'
TRASH_GENERATOR = {'method': 'script', 'script': 'cx repo duplicates (the cMeta engine)'}

# ... and where "cx repo exchange" puts what it replaces or removes in one of the two copies
KEEP_CATEGORY = 'result,6567e4df4d04488a'                # (the cache and tmp are there to be cleaned: this is not)
KEEP_NAME = 'cx repo exchange: the versions of files that it replaced or removed, one folder per run'
KEEP_GENERATOR = {'method': 'script', 'script': 'cx repo exchange (the cMeta engine)'}


def _leaves(cm, repo_path, path, entry_only = False):
    """
        Whether a path of the repository in repo_path leaves it - through a link, or by its name ("..") - see
        utils.files.stays_in_repo: a link is not followed out of the repository it is in. entry_only: `path` is an
        entry of the repository's own folder (its descriptor), looked at alone. On an engine core from before that
        check (a server that was not restarted after an upgrade loads this file again and keeps its core): False,
        as it was.
    """
    stays = getattr(utils.files, 'stays_in_repo', None)
    wall = getattr(cm.repos, 'wall', None)

    if stays is None or wall is None:
        return False

    return not stays(wall(repo_path), path, below = repo_path if entry_only else None)


def _registered_key():
    """
        The key, in the `meta` of a folder's registration (repos.json), of the name the folder was registered with
        (Repos._settle_names: a name that a _cmr.yaml gives itself later is said and not taken by itself). None on an
        engine core from before it (a server that was not restarted after an upgrade loads this file again).
    """
    import cmeta.repos as engine_repos

    return getattr(engine_repos, 'KEY_REPO_REGISTERED', None)


def _files_of(folder):
    """The files of a folder: their paths relative to it (with "/") -> their full paths."""
    out = {}
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for name in files:
            full = os.path.join(root, name)
            out[os.path.relpath(full, folder).replace(os.sep, '/')] = full
    return out


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def compare_copies(kept, left_out):
    """
        Two folders of one artifact UID compared file by file: the same relative names and the same SHA-256
        make them identical. -> {'identical', 'only_in_kept', 'only_in_left_out', 'changed', 'newest_kept',
        'newest_left_out'} (the newest modification of each, "YYYY-MM-DD HH:MM", '' for an empty folder).
    """
    a, b = _files_of(kept), _files_of(left_out)

    changed = sorted(n for n in set(a) & set(b)
                     if os.path.getsize(a[n]) != os.path.getsize(b[n]) or _sha256(a[n]) != _sha256(b[n]))

    def newest(files):
        times = [os.path.getmtime(p) for p in files.values()]
        return datetime.fromtimestamp(max(times)).strftime('%Y-%m-%d %H:%M') if times else ''

    out = {'only_in_kept': sorted(set(a) - set(b)), 'only_in_left_out': sorted(set(b) - set(a)), 'changed': changed,
           'newest_kept': newest(a), 'newest_left_out': newest(b)}
    out['identical'] = not (out['only_in_kept'] or out['only_in_left_out'] or changed)

    return out


def give_new_uid(folder, uid, meta_base):
    """
        The meta file of a folder names a new UID instead of `uid` in its "artifact" key - the alias, the file's
        format, its key order and every other byte as they were (written whole, in one step). -> (new UID, None)
        or (None, why not).
    """
    path = next((os.path.join(folder, meta_base + ext) for ext in ('.yaml', '.yml', '.json')
                 if os.path.isfile(os.path.join(folder, meta_base + ext))), None)
    if path is None:
        return None, f'no {meta_base}.yaml or .json in {folder}'

    with open(path, 'rb') as f:
        raw = f.read()

    bom = b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b''
    text = raw[len(bom):].decode('utf-8')

    # the value of "artifact": an optional alias (commas allowed: the UID is the last part), then the UID
    pattern = re.compile(r'^(\s*["\']?artifact["\']?\s*:\s*["\']?(?:[^"\'\r\n]*,)?)' + re.escape(uid) +
                         r'(?=["\']?\s*,?\s*(?:#.*)?\r?$)', re.MULTILINE)
    if len(pattern.findall(text)) != 1:
        return None, f'the UID {uid} is not the value of the "artifact" key of {path} (once): nothing was changed'

    new = utils.names.generate_cmeta_uid()
    tmp = path + '.cmeta-new-uid'

    with open(tmp, 'wb') as f:
        f.write(bom + pattern.sub(lambda m: m.group(1) + new, text).encode('utf-8'))
    os.replace(tmp, path)

    return new, None

class Category(InitCategory):
    """
    Various Utils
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


    ###############################################################################################
    def get_(
        self,
        ctx: dict,  # cMeta context.
        arg1: str = None,  # Repo alias or UID.
        url: str = None,  # Source URL for git or zip repositories.
        path: str = None,  # Target path for repository checkout.
        folder: str = None,  # Folder name under repos root when `path` is not set.
        subdir: str = None,  # Optional repository subdirectory to use.
        method: str = None,  # Retrieval method (`git`, `zip`, or `local`).
        local: bool = False,  # If True, force local method.
        meta: dict = None,  # Metadata to merge into repository cmeta.
        update: bool = False,  # If True, update existing repository.
        status: bool = False,  # If True, only query git status.
        checkout: str = None,  # Branch, tag, or commit to checkout.
        depth: int = None,  # Shallow git clone: fetch only the last N commits (a branch, a tag or a full SHA with --checkout).
        keep: bool = False,  # If True, keep existing repo metadata on reindex.
        pre: str = '',  # Command to run before repository retrieval.
        post: str = '',  # Command to run after repository retrieval.
        hide: bool = False,  # If True, hide sensitive command output.
        skip_parent_dir_in_zip: bool = False,  # If True, skip parent directory in zip extraction.
        zip_file: str = None,  # Path to a local zip file to import.
        identity: str = None,  # The identity of the clone: a secret alias (cx secret: kind git or ssh for a git clone, a token for hf://), <category>::<artifact>/<key or token file>, or the file's path.
        site: str = None,  # A cMeta site (https://...): clone or update every repository it lists for the person whose key it is (its /repositories.json); --identity names where that key comes from, else CMETA_SITE_KEY.
    ):
        """
            Clone or pull CM repository.

            Args:
                                ctx (dict): cMeta context.
                                arg1 (str): Repo alias or UID.
                                url (str): Source URL for git or zip repositories.
                                path (str): Target path for repository checkout.
                                folder (str): Folder name under repos root when `path` is not set.
                                subdir (str): Optional repository subdirectory to use.
                                method (str): Retrieval method (`git`, `zip`, or `local`).
                                local (bool): If True, force local method.
                                meta (dict): Metadata to merge into repository cmeta.
                                update (bool): If True, update existing repository.
                                status (bool): If True, only query git status.
                                checkout (str): Branch, tag, or commit to checkout.
                                depth (int): Shallow git clone with only the last N commits - no older history is
                                    downloaded. With --checkout, a branch or a tag is cloned directly and a commit
                                    (full SHA) is fetched after the clone. A later pull keeps a shallow clone shallow,
                                    and a checkout of a ref that is not there yet fetches it at the same depth.
                                keep (bool): If True, keep existing repo metadata on reindex.
                                pre (str): Command to run before repository retrieval.
                                post (str): Command to run after repository retrieval.
                                hide (bool): If True, hide sensitive command output.
                                skip_parent_dir_in_zip (bool): If True, skip parent directory in zip extraction.
                                zip_file (str): Path to a local zip file to import.
                                identity (str): The git identity the clone is given and keeps: the alias of a
                                    secret of kind git or ssh (the secret category of cmeta-aops: name, e-mail,
                                    the transport key, the signing key), a cMeta reference
                                    <category>::<artifact>/<file> to a key file inside an artifact, or a path to
                                    a key file. The clone runs with that key (GIT_SSH_COMMAND), the settings are
                                    written into the clone's own git configuration (git config --local), and the
                                    identity's name is kept in the repository's registration on this machine
                                    (never in the shared _cmr.yaml). On an existing clone the identity is
                                    (re)applied before the pull. Nothing of a key's content is printed or stored.
                                    For a repository of the Hugging Face Hub (hf://<owner>/<name>, or a clone
                                    pulled from it), the identity is where its access token comes from: the alias
                                    of a token secret (its value opened by cx secret call at the fetch, never
                                    returned), <category>::<artifact>/<token file>, or a token file; without it,
                                    the token of this machine (HF_TOKEN, the hf login) when there is one. The
                                    name is kept the same way and used by every later pull of that clone.
                                    With --site, where the person's key of that site comes from (the same three
                                    forms); without it, the variable CMETA_SITE_KEY.
                                site (str): The address of a cMeta site (https://...; http:// on this machine's
                                    loopback alone): every repository the site lists for the person whose key it is
                                    (its /repositories.json) is cloned - the site's own from its git door with that
                                    key, the ones it runs on from where each comes from - or brought up to its
                                    branch when it is here already, and registered. The key goes to the site in a
                                    header and to git in git's own environment (git 2.31 or newer), never in an
                                    address, a command line or a file. Every repository is tried; the command fails
                                    at the end with the ones it could not pull.

            Returns:
              (CM return dict):

              * return (int): return code == 0 if no error and >0 if error
              * (error) (str): error string if return>0
              * (failed) (list): the repositories an update could not update ({repo, path, error}): every
                    repository is tried, and the command fails at the end, after the reindex, when this is not empty
              * (nothing_to_pull) (list): the clones a pull found nothing to pull from ({repo, path, why}: no
                    remote, a detached HEAD, a branch without an upstream, a remote without any commit yet)

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = ctx.get('control',{}).get('con', False)
        verbose = ctx.get('control',{}).get('verbose', False)

        # meta takes keys: a text ("--meta=@file.yaml" reads no file) is refused before anything is fetched or locked
        meta, r = utils.cli.keys_param('meta', meta, None)
        if r: return r

        if depth is not None and depth != '':
            try:
                depth = int(depth)
            except (TypeError, ValueError):
                depth = 0
            if depth < 1:
                return {'return':1, 'error':'--depth must be a positive number of commits'}
        else:
            depth = None

        # The scope of this call: one that may write into some repositories only manages none (a status reads)
        if not status:
            why = self.cm.repos.managing_refused()
            if why: return {'return':1, 'error':why}

        # --site: the set of repositories a cMeta site lists for the person whose key it is (2026-12-08)
        if site is not None and str(site).strip() != '':
            if url or zip_file or (arg1 is not None and str(arg1).strip() != ''):
                return {'return':1, 'error':'--site pulls what the site lists: name no repository, address or file with it'}
            return self._site_pull(ctx, str(site).strip(), identity)

        # --identity: resolved below, once the repository is known - as a git identity, or as the token of a
        # repository of the Hugging Face Hub - and before anything is cloned or pulled, so that a wrong name
        # leaves nothing behind
        ident_pairs, ident_env, ident_name, ident_hf = [], {}, '', None

        repos_path = self.cm.repos_path
        repos_config_path = self.cm.repos_config_path

        command = ctx['command']

        cur_dir = os.getcwd()

        # Get default config
        r = self.cm.access({'category': self.cmeta['uses_categories']['config'],
                            'command': 'get',
                            'arg1': self.cm.cfg['default_config_name']})
        if r['return'] > 0: return r

        config_cmeta = r['config_cmeta']

        # Process arg1 and URL to extract repo name and understand what to do with repositories ...
        repo_name = None
        repo_alias = None
        repo_uid = None

        if (url is not None and url != ''):
            repo_name = arg1
        else:
            if arg1 and arg1.startswith('cmeta://'):
                default_cmeta_repo_url = config_cmeta.get('default_cmeta_repo_url')
                if not default_cmeta_repo_url:
                    default_cmeta_repo_url = self.cm.cfg['default_cmeta_repo_url']

                if not repo_name:
                    repo_name = arg1[8:]

                url = default_cmeta_repo_url + repo_name + '-'

                if checkout:
                    url += checkout
                else:
                    url += 'last'

                url += '.zip'

            elif arg1 is not None and not (arg1.startswith('https://') or arg1.startswith('git@') or arg1.startswith('hf://')):
                repo_name = arg1
            else:
                url = arg1

        if local:
            method = 'local'

        if zip_file is not None:
            if not os.path.isfile(zip_file):
                return {'return':1, 'error':f'zip file {zip_file} not found'}

            method = 'local_zip'

        # Search for an artifact
        repo_artifacts = []

        search = False

        reindex = False
        duplicates = []
        not_indexed = []

        add_repo_paths_to_index = []

        # Each repository is tried - a failure never stops the others -, and the command fails at the end, after
        # the reindex, naming the ones it could not update; a clone with nothing to pull from is not a failure
        failed = []
        nothing_to_pull = []
        tried = 0


        ######################################################################################################################
        if repo_name is None and url is not None and url!='':
            if path is None or path == '':
                # Try to check if repo with this url is already registered
                r = self.get_alias_from_url_(ctx, url)
                if r['return']>0: return r

                xalias = r['alias']
                xpath = os.path.join(repos_path, xalias)
            else:
                xpath = path

            if os.path.isdir(xpath):
                xpath_to_repo_desc = os.path.join(xpath, self.cm.cfg['repo_meta_desc'])

                # (a descriptor that is a link out of its folder is another file's content: not read)
                if os.path.isfile(xpath_to_repo_desc) and not _leaves(self.cm, xpath, xpath_to_repo_desc, True):
                    r = utils.files.safe_read_file(xpath_to_repo_desc, retry_if_not_found=3, fail_on_error=self.fail_on_error, logger=self.logger)
                    if r['return']==0: 
                        xrepo_meta = r['data']
                        repo_name = xrepo_meta.get('artifact', '')

        ######################################################################################################################
        if (repo_name is not None and repo_name != '') or (path is None and url is None and zip_file is None):
            # Call base find function to find an artifact
            p = {'category':ctx['category'], 
                 'command':'find',
                 'sort':False,
                 'base':True}

            if repo_name is not None:
                p['arg1'] = repo_name

            r = self.cm.access(p)
            if r['return']>0 and r['return']!=16: return r

            repo_artifacts = r.get('artifacts',[])

            # A short name ("cmeta-aops") becomes the alias "<default_git_repo>@<name>" when it is
            # cloned (below). Look that alias up too, so that "cx repo pull <name>" and a second
            # "cx repo get <name>" update the clone instead of trying to clone it again
            if len(repo_artifacts) == 0 and command != 'init' and repo_name and \
               (url is None or url == '') and zip_file is None and method != 'local' and \
               not any(c in repo_name for c in '@*?,:'):
                default_git_repo = config_cmeta.get('default_git_repo')
                if not default_git_repo:
                    default_git_repo = self.cm.cfg['default_git_repo']

                p['arg1'] = default_git_repo + '@' + repo_name

                r = self.cm.access(p)
                if r['return']>0 and r['return']!=16: return r

                repo_artifacts = r.get('artifacts',[])

        ######################################################################################################################
        # --identity, resolved before anything is cloned or pulled (a wrong name leaves nothing behind): the token
        # of a repository of the Hugging Face Hub (an hf:// URL, or a clone pulled from the Hub), else a git identity
        if identity is not None and str(identity).strip() != '':
            hub = bool(url and utils.net.hf_repo(url))
            if not hub and len(repo_artifacts) == 1:
                a = repo_artifacts[0]
                hub = (a.get('cmeta') or {}).get('method') == 'hf' or \
                      os.path.isfile(os.path.join(a.get('path', ''), utils.net.HF_RECORD))
            if hub:
                r = self._hf_identity(identity)
                if r['return']>0: return r

                ident_hf, ident_name = r['source'], r['name']
            else:
                r = self._git_identity(identity)
                if r['return']>0: return r

                ident_pairs, ident_env, ident_name = r['pairs'], r['env'], r['name']

        ######################################################################################################################
        if len(repo_artifacts)>0:
            # If some rep   os are already registered
            # try to update them (pull/checkout/branch if git)

            if command in ['init']:
                return {'return':1, 'error':f'repository {arg1} already exists'}

            # --identity belongs to ONE repository: never written into every clone a pull-all or a pattern finds
            if ident_name and len(repo_artifacts) > 1:
                return {'return':1, 'error':f'--identity is given to one repository: name it ({len(repo_artifacts)} match'
                                            f'{"" if repo_name else " a pull of every repository"})'}

            # No name: every git repository is about to be updated. Ask first in a terminal
            # (Enter means yes); --quiet (-q), a script or a pipe goes ahead without asking
            if (repo_name is None or repo_name == '') and not status and con and \
               not ctx['control'].get('quiet', False) and sys.stdin is not None and sys.stdin.isatty():
                git_repos = [a['cmeta_ref_parts'].get('artifact_alias', a['cmeta_ref_parts'].get('artifact_uid'))
                             for a in repo_artifacts if (a.get('cmeta') or {}).get('method') == 'git']

                if len(git_repos) > 0:
                    print (f'This updates all {len(git_repos)} git repositories: {", ".join(git_repos)}')
                    x = input('Continue [Y/n]? ').strip().lower()

                    if x not in ['', 'y', 'yes']:
                        print ('Nothing updated.')
                        return {'return':0, 'skipped': True}

            r = utils.files.safe_read_file(repos_config_path, lock=False, fail_on_error=self.fail_on_error, logger=self.logger)
            if r['return']>0: return r

            repos_paths = r['data']

            for repo in repo_artifacts:
                repo_path = repo['path']
                repo_meta = repo['cmeta']

                repo_cmeta_ref_parts = repo['cmeta_ref_parts']
                repo_alias = repo_cmeta_ref_parts.get('artifact_alias')
                repo_uid= repo_cmeta_ref_parts['artifact_uid']

                xmethod = repo_meta.get('method')
                if not xmethod and os.path.isfile(os.path.join(repo_path, utils.net.HF_RECORD)):
                    xmethod = 'hf'              # pulled from the Hugging Face Hub (the index tells git clones alone)

                if repo_path not in repos_paths:
                    caller = ctx.get('origin',{}).get('cli',{}).get('caller','')
                    return {'return':1, 'error':f'File {repos_config_path} may be corrupted - it doesn\'t contain {repo_path}! Try "{caller} --reindex"'}

                if os.path.isdir(repo_path):
                    if con:
                        print ('='*80)
                        print (f'{repo_alias} ({repo_uid}): {repo_path}')

                    if xmethod == 'hf':
                        # A repository of the Hugging Face Hub: brought up to date by its API from the record the
                        # first pull left in the folder (.cmeta-hf.json); --checkout takes another revision
                        tried += 1
                        hf_record = {}
                        try:
                            with open(os.path.join(repo_path, utils.net.HF_RECORD), encoding = 'utf-8') as f:
                                hf_record = json.load(f)
                        except (OSError, ValueError):
                            pass
                        if not hf_record.get('repo'):
                            failed.append({'repo':repo_alias, 'path':repo_path, 'error':f'no {utils.net.HF_RECORD} in the folder: which repository of the Hub it came from is not known - pull it again with its hf:// name into a new folder'})
                            continue
                        if status:
                            print ('')
                            print (f'Hugging Face: {hf_record.get("type", "dataset")} {hf_record["repo"]}, revision {hf_record.get("revision", "main")}, commit {str(hf_record.get("commit") or "")[:8]}, synced {hf_record.get("synced", "?")}')
                            if repo_meta.get('identity'):
                                print (f'Identity: {repo_meta["identity"]} (given with cx repo pull --identity)')
                            continue

                        # --identity on an existing clone: remembered in its registration, used by this pull and the
                        # next ones; without it, the identity the clone was given before
                        source = ident_hf
                        if ident_name:
                            r = self._record_identity(repos_config_path, repo_path, ident_name)
                            if r['return']>0: return r
                        elif repo_meta.get('identity'):
                            r = self._hf_identity(repo_meta['identity'])
                            if r['return']>0:
                                failed.append({'repo':repo_alias, 'path':repo_path, 'error':r.get('error', '')})
                                continue
                            source = r['source']

                        r = self._hf_pull(ctx, source, hf_record['repo'], hf_record.get('type', 'dataset'),
                                          checkout or hf_record.get('revision', 'main'), repo_path, con)
                        if r['return'] > 0:
                            failed.append({'repo':repo_alias, 'path':repo_path, 'error':r.get('error', '')})
                            continue
                        if r['downloaded'] == 0 and r['removed'] == 0:
                            nothing_to_pull.append({'repo':repo_alias, 'path':repo_path, 'why':'up to date'})
                        if con:
                            print (f'cMeta info: {hf_record["repo"]}: {r["files"]} files, {r["downloaded"]} downloaded, {r["removed"]} removed (commit {str(r.get("commit") or "")[:8]})')
                        if r['removed'] > 0:
                            # An artifact the repository dropped keeps its record in an incremental index: the
                            # repository is indexed again from its folder
                            rr = self.cm.access({'category':'repo', 'command':'reindex', 'arg1':repo_path, 'con':False})
                            if rr['return']>0: return rr
                        else:
                            add_repo_paths_to_index.append(repo_path)
                            reindex = True
                        continue

                    if xmethod == 'git':

                        if status:
                            print ('')
                            print ('Checking repository status ...')

                            if repo_meta.get('identity'):
                                print (f'Identity: {repo_meta["identity"]} (given with cx repo pull --identity)')

                            cmds = ['git remote get-url origin', 'git status']

                            for cmd in cmds:

                                r = utils.sys.run(cmd, work_dir=repo_path, con=con, verbose=True)
                                if r['return']>0: return r

                                rc = r['returncode']
                                if rc != 0:
                                    return {'return':1, 'error':f'System command "{cmd}" failed with exit code {rc}'}


                        else:
                            # --identity on an existing clone: written into its configuration before the pull
                            # or the checkout, and remembered in its registration
                            if ident_pairs:
                                if con:
                                    print ('')
                                    print (f'Setting the git identity {ident_name} in {repo_path} ...')

                                r = self._git_config(repo_path, ident_pairs, con)
                                if r['return']>0: return r

                                r = self._record_identity(repos_config_path, repo_path, ident_name)
                                if r['return']>0: return r

                            tried += 1

                            if checkout is not None and checkout != '':
                                if con:
                                    print ('')
                                    print (f'Checking out repository in {repo_path} ...')

                                r = self._git_checkout(repo_path, checkout, depth, con)
                                if r['return']>0:
                                    # one repository: its own error at once, as always; several: the others go on
                                    if len(repo_artifacts) == 1: return r

                                    failed.append({'repo':repo_alias, 'path':repo_path, 'error':r.get('error', '')})

                                    if con:
                                        print (f'cMeta warning: the checkout failed in {repo_alias} - the other repositories go on')

                            else:
                                print ('')
                                print ('Updating git repository ...')

                                # No --depth here even when it is given: a plain "git pull" keeps a shallow
                                # clone shallow (only the new commits are fetched), while "git pull --depth N"
                                # moves the shallow boundary past local commits and git then refuses to merge
                                # them ("refusing to merge unrelated histories")
                                cmd = 'git pull'

                                r = utils.sys.run(cmd, work_dir=repo_path, con=con, env=ident_env)
                                if r['return']>0: return r

                                # A failed pull never stops the others: the command fails at the end with the list.
                                # A clone with nothing to pull from (no remote, a detached HEAD, a branch without an
                                # upstream, a remote without any commit yet) is not a failure
                                rc = r['returncode']
                                if rc != 0:
                                    why = self._nothing_to_pull(repo_path, ident_env)

                                    if why:
                                        nothing_to_pull.append({'repo':repo_alias, 'path':repo_path, 'why':why})

                                        if con:
                                            print (f'cMeta info: nothing to pull in {repo_alias}: {why}')
                                    else:
                                        failed.append({'repo':repo_alias, 'path':repo_path, 'error':f'git pull: exit code {rc}'})

                                        if con:
                                            print (f'cMeta warning: "{cmd}" failed in {repo_alias} with exit code {rc} - the other repositories go on')


                            add_repo_paths_to_index.append(repo_path)

                            reindex= True

                    if con:
                        r = self.cm.utils.sys.get_disk_space(path=repo_path, nice=True, unit='GB')
                        if r['return']>0: return r

                        nice_free = r['nice_free']

                        print ('')
                        print (f'Free space in this repo: {nice_free}')

        ######################################################################################################################
        elif update or status:
            if con:
                print ('No repositories found ...')

            return {'return':0}

        ######################################################################################################################
        else:
            # It's a new repo
            if zip_file is not None:
                repo_name = zip_file

            if repo_name is not None and repo_name != '':
                # Spread into alias and UID
                r = utils.names.parse_cmeta_name(repo_name)
                if r['return']>0: return r

                repo_alias = r.get('name',{}).get('alias')
                repo_uid = r.get('name',{}).get('uid')


            if path is None or path == '':
                # Need to figure out path

                if repo_name is not None and repo_name != '':
                    if method != 'local':
                        if url is None or url == '':
                            if '@' not in repo_alias:
                                default_git_repo = config_cmeta.get('default_git_repo')
                                if not default_git_repo:
                                    default_git_repo = self.cm.cfg['default_git_repo']

                                repo_alias = default_git_repo + '@' + repo_alias

                            default_git = config_cmeta.get('default_git')
                            if not default_git:
                                default_git = self.cm.cfg['default_git']

                            url = default_git + repo_alias.replace('@','/')

                    if folder is None or folder == '':
                        folder = repo_alias if repo_alias is not None else repo_uid

                elif folder is None or folder == '':
                    r = self.get_alias_from_url_(ctx, url)
                    if r['return']>0: return r

                    repo_alias = r['alias']
                    folder = repo_alias
                else:
                    if repo_alias is None or repo_alias == '':
                        repo_alias = folder

                path = os.path.join(repos_path, folder)

            # Never the folder of the repositories of this home, nor the home itself: a repository there holds every
            # other one. A bare "cx repo plug" typed in ~/CMETA/repos registered that folder as the repository "repos"
            # (a Linux laptop, 2026-09-18), and every incremental index of it could take the records of the other
            # repositories out of the index. A folder further up can be a repository of its own that holds the home:
            # a project with its virtual environment inside it (the home <project>/.venv/CMETA)
            if path:
                xpath = os.path.normcase(os.path.abspath(os.path.normpath(str(path))))
                xrepos = os.path.normcase(os.path.abspath(os.path.normpath(str(repos_path))))
                if xpath in (xrepos, os.path.dirname(xrepos)):
                    what = 'the folder of the repositories of this cMeta home' if xpath == xrepos else 'this cMeta home (it holds the folder of the repositories)'
                    return {'return':1, 'error':f'{path} is {what}: a repository there would hold every other one - plug the folder '
                                               f'of one repository ("cx repo plug <folder>"), or make a new one with "cx repo init <name>"'}

            # Check method
            if not method and url:
                if url.endswith('.zip'):
                    method = 'zip'
                elif utils.net.hf_repo(url):
                    method = 'hf'               # a repository of the Hugging Face Hub, by its API (no git, no git-lfs)
                else:
                    method = 'git'

            ######################################################################################################################
            # Check what to do depending on whether the path exists or not
            if os.path.isdir(path) and method != 'local':
                if not self.cm.utils.files.is_dir_empty(path, clean=True):
                    return {'return':1, 'error':f'directory {path} already exists'}

            if not os.path.isdir(path):
                if method == 'git':
                    xpre = '' if pre == '' else ' ' + pre
                    xpost = '' if post == '' else ' ' + post

                    # --depth: a branch or a tag is cloned directly (only that ref, no older history);
                    # a commit is fetched after the clone, since git clone cannot start at a SHA
                    xdepth = ''
                    checkout_after_clone = checkout is not None and checkout != ''
                    if depth:
                        xdepth = f' --depth {depth}'
                        if checkout_after_clone and not self._is_commit_sha(checkout):
                            xdepth += f' --branch {checkout}'
                            checkout_after_clone = False

                    cmd = f'git clone{xdepth}{xpre} "{url}" "{path}"{xpost}'

                    if con:
                        print ('')
                        print (f'Cloning repository in {path} ...')

                    xcon = False if hide else con
                    r = utils.sys.run(cmd, con=xcon, env=ident_env)
                    if r['return']>0: return r

                    rc = r['returncode']
                    if rc != 0:
                        return {'return':1, 'error':f'System command "{cmd}" failed with exit code {rc}'}

                    # --identity: kept by the clone itself (git config --local), so that every later pull, fetch
                    # and commit in it uses it without being told again
                    if ident_pairs:
                        if con:
                            print ('')
                            print (f'Setting the git identity {ident_name} in {path} ...')

                        r = self._git_config(path, ident_pairs, con)
                        if r['return']>0: return r

                    if checkout_after_clone:
                        if con:
                            print ('')
                            print (f'Checking out repository in {path} ...')

                        r = self._git_checkout(path, checkout, depth, con)
                        if r['return']>0: return r
                    

                elif method == 'local_zip':
                    # Unzip with cleaning
                    r = utils.files.unzip(zip_file, path=path, overwrite=False, clean=False, fail_on_error = self.fail_on_error)
                    if r['return'] >0: return r

                elif method == 'zip':

                    # Get default params
                    r = self.cm.access({'category': self.cmeta['uses_categories']['config'],
                                        'command': 'get',
                                        'arg1': 'ctuning_server'})
                    if r['return'] > 0: return r

                    ctuning_server_config_cmeta = r['config_cmeta']

                    api_key = ctuning_server_config_cmeta.get('api_key')
                    skip_ssl_certificate = ctuning_server_config_cmeta.get('skip_ssl_certificate', False)

                    # Download zip
                    r = utils.net.download(url, path = path, show_progress = con, fail_on_error = self.fail_on_error, 
                                           skip_ssl_certificate = skip_ssl_certificate, api_key = api_key)
                    if r['return'] >0: 
                        # Clean path if empty
                        self.cm.utils.files.is_dir_empty(path, clean=True)
                        return r

                    full_path_to_zip_file = r['path']

                    # Unzip with cleaning
                    r = utils.files.unzip(full_path_to_zip_file, path=path, overwrite=False, clean=True, fail_on_error = self.fail_on_error)
                    if r['return'] >0: return r

                elif method == 'hf':
                    # A repository of the Hugging Face Hub: its files at the revision (--checkout) by the Hub's API,
                    # each checked against the digest the Hub names; the record .cmeta-hf.json in the folder keeps
                    # what was fetched, so that the next pull takes the changes alone
                    hf = utils.net.hf_repo(url)
                    r = self._hf_pull(ctx, ident_hf, hf['id'], hf['type'], checkout or hf['revision'], path, con)
                    if r['return'] > 0:
                        self.cm.utils.files.is_dir_empty(path, clean=True)
                        return r
                    if con:
                        print (f'cMeta info: {hf["id"]} ({hf["type"]}, {checkout or hf["revision"]}, commit {str(r.get("commit") or "")[:8]}): '
                               f'{r["files"]} files, {r["downloaded"]} downloaded ({r["bytes"] / 1e6:.1f} MB) in {r["seconds"]:.0f} s')

                elif method == 'local':
                    if con:
                        print ('')
                        print (f'Creating local repository in {path} ...')

                    try:
                        os.makedirs(path)
                    except Exception as e:
                        return {'return':1, 'error':f'Failed to create directory: {e}'}

                else:
                    return {'return':1, 'error':f'unsupported method {method}'}

            ######################################################################################################################
            # Check if repository was created
            if os.path.isdir(path):
                path = os.path.abspath(os.path.normpath(path))

                # Try to read _cmr.yaml or create it (if already exists, to get correct artifact name and UID)
                repo_meta_desc_path = os.path.join(path, self.cm.cfg['repo_meta_desc'])

                repo_meta = {}
                repo_meta_file_lock = None
                repo_updated = False

                repo_meta_to_index = {'method':method}

                # the identity's name travels with the registration of this machine, never with _cmr.yaml
                if ident_name and method in ('git', 'hf'):
                    repo_meta_to_index['identity'] = ident_name

                # A descriptor that is a link out of the folder - what a clone or an archive somebody else made can
                # hold - is neither read (it is another file's content) nor written through (the write would land
                # in that other file): the folder is not registered as it is
                if _leaves(self.cm, path, repo_meta_desc_path, True):
                    return {'return':1, 'error':f'the {self.cm.cfg["repo_meta_desc"]} of "{path}" is a link that leaves that folder - a link is not followed '
                                                f'out of the repository it is in: put the file itself there, then plug the folder again'}

                if os.path.isfile(repo_meta_desc_path):
                    r = utils.files.safe_read_file(repo_meta_desc_path, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
                    if r['return']>0: return r

                    repo_meta = r['data']
                    repo_meta_file_lock = r['file_lock']

                if meta is not None and len(meta)>0:
                    repo_meta = utils.common.deep_merge(repo_meta, meta, append_lists=True)
                    repo_updated = True

                if 'category' not in repo_meta:
                    r = utils.names.restore_cmeta_name(ctx['category'], key='artifact')
                    if r['return']>0: return r
                    repo_meta['category'] = r['name']
                    repo_updated = True

                if repo_alias is None:
                    repo_alias = os.path.basename(path)

                final_repo_name = repo_meta.get('artifact')
                if final_repo_name is None or final_repo_name == '':
                    final_repo_name = ''
                    if repo_alias != '': 
                        final_repo_name = repo_alias + ','
                    if repo_uid == None or repo_uid == '':
                        repo_uid = utils.names.generate_cmeta_uid()
                    final_repo_name += repo_uid

                    repo_meta['artifact'] = final_repo_name

                    if subdir is not None:
                        repo_meta_to_index['subdir'] = subdir
                        repo_meta['subdir'] = subdir
#                    repo_meta.update(repo_meta_to_index)

                    # (was "repo_update", a typo: a descriptor with a category but no artifact got its new name in
                    # memory only, and the next index found a repository that "names no artifact")
                    repo_updated = True

                if keep:
                    repo_meta['keep'] = True
                    repo_meta_to_index['keep'] = True

                # The folder of the content (the subdir of the descriptor: the one that was there, or the one of
                # this command) is a folder of the repository: the index reads none that leaves it - "..", a full
                # path elsewhere, a link out - so a folder with such a descriptor is not registered as it is
                subdir_named = str(repo_meta.get('subdir') or '')
                if subdir_named != '' and _leaves(self.cm, path, os.path.join(path, subdir_named)):
                    if repo_meta_file_lock is not None:
                        utils.files.unlock_path(repo_meta_desc_path, file_lock=repo_meta_file_lock, fail_on_error=False, logger=self.logger)

                    return {'return':1, 'error':f'the subdir "{subdir_named}" leaves the repository in "{path}": the folder of its content is a '
                                                f'folder inside it (a link is not followed out of the repository it is in)'}

                if repo_updated:
                    if con and not os.path.isfile(repo_meta_desc_path):
                        # A folder without a descriptor becomes a repository: said, not done silently
                        print (f'cMeta info: {path} has no {self.cm.cfg["repo_meta_desc"]}: it becomes the repository "{repo_meta.get("artifact", "")}"')

                    r = utils.files.safe_write_file(repo_meta_desc_path, repo_meta, file_lock=repo_meta_file_lock, atomic=True, fail_on_error=self.fail_on_error, logger=self.logger)
                    if r['return']>0: return r
                elif repo_meta_file_lock is not None:
                    r = utils.files.unlock_path(repo_meta_desc_path, file_lock=repo_meta_file_lock, fail_on_error=self.fail_on_error, logger=self.logger)
                    if r['return']>0: return r

                # Check if repo already registered
                repo_name2 = repo_meta.get('artifact')

                if repo_name2 is not None and repo_name2 != '':
                    # Call base find function to find an artifact with a website
                    p = {'category':ctx['category'], 
                         'command':'find',
                         'arg1':repo_name2,
                         'sort':False,
                         'base':True}
                    r = self.cm.access(p)
                    if r['return']>0 and r['return']!=16: return r

                    if len(r.get('artifacts',[]))>0:
                        return {'return':1, 'error':f'repository {repo_name2} already registered'}


                # Append to the list of repos
                r = utils.files.safe_read_file(repos_config_path, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
                if r['return']>0: return r

                repos_paths = r['data']
                repos_paths_file_lock = r['file_lock']
                
                if path not in repos_paths:
                    # The name this folder is registered with is the one its descriptor says now - the person who
                    # plugs it sees it. A name that the file gives itself later (a pull) is said by the index and
                    # is not taken by itself (Repos._settle_names; cx repo reindex <folder> --take_identity)
                    registered_key = _registered_key()
                    if registered_key and isinstance(repo_meta.get('artifact'), str) and repo_meta['artifact'].strip() != '':
                        repo_meta_to_index[registered_key] = repo_meta['artifact'].strip()

                    # I decided not to add params to avoid exposing sensitite info such as PAT in URL, 'params':ctx['origin']['params']}}
                    # Unless "keep" is used for USB-like or network drives
                    repos_paths[path] = {'meta':repo_meta_to_index}

                    if keep:
                        repos_paths[path]['keep_repo_meta'] = repo_meta

                # Do not sort keys - preserve order!
                r = utils.files.safe_write_file(repos_config_path, repos_paths, file_lock=repos_paths_file_lock, atomic=True, 
                                                fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
                if r['return']>0: return r

                # Check subdir
                if repo_meta_to_index.get('subdir','') != '':
                    full_path = os.path.join(path, repo_meta_to_index['subdir'])

                    if not os.path.isdir(full_path):
                        try:
                            os.makedirs(full_path)
                        except Exception as e:
                            return {'return':1, 'error':f'Failed to create directory: {e}'}

                # Reindex
                add_repo_paths_to_index.append(path)

                reindex = True

#                    # Add to index
#                    p = {'category': ctx['category'], 
#                         'command': 'create',
#                         'arg1': final_repo_name,
#                         'meta': {'method':method, '_cmr':repo_meta},
#                         'virtual': True,
#                         'path': path,
#                         'con': con}
#
#                    r = self.cm.access(p)
#                    if r['return']>0: return r



            if con:
                r = self.cm.utils.sys.get_disk_space(path=path, nice=True, unit='GB')
                if r['return']>0: return r

                nice_free = r['nice_free']

                print ('')
                print (f'Free disk space for this repo: {nice_free}')

        ######################################################################################################################
        if reindex:
            # Reindex
            if con:
                print('')

            r = self.cm.repos.index(clean=False, con=con, verbose=verbose, add_repo_paths = add_repo_paths_to_index)
            if r['return']>0: return r

            r = self._with_what_opens_now(r, con)
            if r['return']>0: return r

            # The folders the index left out because their UID is there at another folder (said by the index)
            duplicates = r.get('duplicates', [])

            # ... and the ones it left out because a name in their meta file is not text (said by the index too)
            not_indexed = r.get('not_indexed', [])

        # Every repository was tried: the command fails now if any of them could not be updated, naming each
        if len(failed) > 0:
            names = ', '.join(f"{x['repo']} ({x['error']})" for x in failed)

            error = f'{len(failed)} of {tried} repositories not updated: {names}'
            if tried > len(failed):
                error += f' - the other {tried - len(failed)} went through'

            return {'return':1, 'error':error, 'failed':failed, 'nothing_to_pull':nothing_to_pull}

        # Duplicates met: the offer at a terminal, the error of the setting duplicate_uids "error" (see duplicates_)
        r = self._after_index(ctx, duplicates)
        if r['return']>0: return r

        result = {'return':0}

        if len(nothing_to_pull) > 0:
            result['nothing_to_pull'] = nothing_to_pull

        if len(duplicates) > 0:
            result['duplicates'] = duplicates

        if len(not_indexed) > 0:
            result['not_indexed'] = not_indexed

        return result


    ###############################################################################################
    def _nothing_to_pull(
        self,
        repo_path: str,  # The clone whose "git pull" failed.
        env: dict = None,  # The environment of the clone's identity (GIT_SSH_COMMAND), if any.
    ):
        """
            Why a clone whose "git pull" failed had nothing to pull from - it has no remote, its HEAD is detached (a
            clone pinned at a commit or a tag), its branch has no upstream, or its remote has no commit yet (an
            empty repository just made) -, or '' when the failure is a real one: local changes in the way, a
            conflict, a diverged branch, no network or no key. Asked only after a failed pull, so a pull that
            works costs nothing more; the remote is asked (git ls-remote) only for a clone without any commit.

            Args:
                repo_path (str): The clone.
                env (dict): The environment of the clone's identity (GIT_SSH_COMMAND), if any.

            Returns:
                str: The reason, or '' for a real failure.
        """

        run_env = dict(os.environ, **env) if env else None

        def git(*args):
            try:
                p = subprocess.run(['git', *args], cwd=repo_path, capture_output=True, stdin=subprocess.DEVNULL,
                                   env=run_env, timeout=60)
            except (OSError, subprocess.SubprocessError):
                return 1, ''

            return p.returncode, p.stdout.decode('utf-8', 'replace').strip()

        rc, remotes = git('remote')
        if rc == 0 and remotes == '':
            return 'it has no remote'

        rc, branch = git('symbolic-ref', '-q', '--short', 'HEAD')
        if rc != 0 or branch == '':
            return 'its HEAD is detached (pinned at a commit or a tag)'

        rc, remote = git('config', '--get', f'branch.{branch}.remote')
        if rc != 0 or remote == '':
            return f'its branch {branch} has no upstream'

        rc, _ = git('rev-parse', '-q', '--verify', 'HEAD')
        if rc != 0:
            rc, heads = git('ls-remote', '--heads', remote)
            if rc == 0 and heads == '':
                return 'its remote has no commits yet'

        return ''


    ###############################################################################################
    @staticmethod
    def _is_commit_sha(
        ref: str,  # Branch, tag or commit.
    ):
        """
            Tell whether a checkout reference looks like a commit SHA (7 to 40 hex digits).

            Args:
                ref (str): Branch, tag or commit.

            Returns:
                bool: True for a SHA, False for anything else.
        """

        import re

        return re.fullmatch(r'[0-9a-fA-F]{7,40}', ref or '') is not None


    ###############################################################################################
    def _hf_identity(
        self,
        identity: str,  # A secret alias, <category>::<artifact>/<token file>, or a token file path.
    ):
        """
            Resolve the identity given with --identity for a repository of the Hugging Face Hub: where its access
            token comes from. Three forms, as for a git identity: the alias of a token secret (the secret category
            of cmeta-aops, when it is plugged: the value is opened by "cx secret call" at the fetch, inside that
            call, and never kept or returned), a cMeta reference <category>::<artifact>/<file> to a file that holds
            the token inside an artifact, or a path to such a file (~ and environment variables expanded; its first
            non-empty line is the token). Resolved before anything is fetched, so that a wrong name leaves nothing
            behind; the token itself is read when the repository is fetched.

            Args:
                identity (str): The identity as given (None or '' = none).

            Returns:
                dict: return (int), error (str), source (dict: {'file': path} or {'secret': alias}, None for
                    no identity), name (str).
        """

        identity = str(identity or '').strip()

        if identity == '':
            return {'return':0, 'source':None, 'name':''}

        if '::' in identity:
            # A token file inside an artifact: <category>::<artifact>/<file>
            i = identity.find('::')
            j = identity.find('/', i)
            if j < 0:
                return {'return':1, 'error':f'--identity "{identity}" must be <category>::<artifact>/<token file in the artifact>, a secret alias or a token file'}

            cref, rel = identity[:j], identity[j+1:]

            r = self.cm.access({'category':'utils', 'command':'find_by_cid', 'arg1':cref, 'con':False})
            arts = r.get('artifacts', []) if r.get('return', 1) == 0 else []
            if len(arts) != 1:
                return {'return':1, 'error':f'--identity "{identity}": the artifact "{cref}" ' +
                                            ('is not on this machine' if len(arts) == 0 else f'resolves to {len(arts)} artifacts')}

            token_path = os.path.join(arts[0]['path'], *rel.split('/'))
            if not os.path.isfile(token_path):
                return {'return':1, 'error':f'--identity "{identity}": the token file {token_path} does not exist'}

            return {'return':0, 'source':{'file':token_path}, 'name':identity}

        token_path = os.path.expanduser(os.path.expandvars(identity))

        if os.path.isfile(token_path):
            # A token file
            return {'return':0, 'source':{'file':token_path}, 'name':identity}

        # The alias of a token secret (cmeta-aops): it must be there - its value is opened at the fetch
        r = self.cm.access({'category':'secret', 'command':'find', 'arg1':identity, 'con':False})
        arts = r.get('artifacts', []) if r.get('return', 1) == 0 else []
        if len(arts) == 0:
            why = str(r.get('error', '') or '')
            if 'category "secret" not found' in why:
                why = ('a secret alias needs the secret category of cMeta AOps: cx repo pull cmeta-aops; a token file '
                       'or <category>::<artifact>/<token file> works without it')
            return {'return':1, 'error':f'--identity "{identity}" is neither a token file nor a secret of that name' + (f' ({why})' if why else '')}
        if len(arts) > 1:
            return {'return':1, 'error':f'--identity "{identity}" matches {len(arts)} secrets: name one'}

        return {'return':0, 'source':{'secret':identity}, 'name':identity}


    ###############################################################################################
    def _hf_pull(
        self,
        ctx: dict,  # cMeta context.
        source: dict,  # Where the token comes from ({'file': path} or {'secret': alias}), or None.
        repo_id: str,  # The repository of the Hub (<owner>/<name>).
        repo_type: str,  # dataset, model or space.
        revision: str,  # The branch, tag or commit.
        folder: str,  # The folder of the clone.
        con: bool = False,  # If True, print the progress.
    ):
        """
            Bring a folder in step with a repository of the Hugging Face Hub (utils.net.hf_sync) with the token
            of the identity: read from its token file, or opened by the secret category - "cx secret call" runs
            the fetch inside the call that holds the value, which is never returned - and, without an identity,
            the token of this machine (HF_TOKEN, the hf login), if any.

            Returns:
                dict: what hf_sync returns (return, error, downloaded, removed, files, commit, bytes, seconds).
        """

        def sync(token):
            return utils.net.hf_sync(repo_id, repo_type, revision, folder, token = token, con = con)

        if not source:
            return sync(utils.net.hf_token())

        if source.get('file'):
            try:
                with open(source['file'], encoding = 'utf-8') as f:
                    token = next((line.strip() for line in f if line.strip()), '')
            except OSError as e:
                return {'return':1, 'error':f'the token file {source["file"]} cannot be read: {e}'}
            if token == '':
                return {'return':1, 'error':f'the token file {source["file"]} is empty'}
            return sync(token)

        return self.cm.access({'category':'secret', 'command':'call', 'arg1':source['secret'], 'func':sync,
                               'con':con, 'quiet':ctx.get('control', {}).get('quiet', False)})


    ###############################################################################################
    def _site_pull(
        self,
        ctx: dict,  # cMeta context.
        site: str,  # The address of a cMeta site (https://..., http:// on this machine's loopback alone).
        identity: str,  # Where the person's key of the site comes from (as --identity of a Hub repository), or None.
    ):
        """
            cx repo pull --site=<address>: make on this machine the set of repositories a cMeta site lists for the
            person whose key it is (the site's /repositories.json): the site's own repositories they read, cloned
            from the site's git door with their key, and the repositories the site runs on, cloned from where each
            comes from. A repository already here is brought up to its branch (a fast-forward only: a clone with
            changes of its own is left as it is and named). Every repository is tried; the command fails at the end
            with the list of the ones it could not clone or update.

            The key: the first non-empty line of a key file, a file inside an artifact (<category>::<artifact>/<file>)
            or the value of a secret (cx secret, cmeta-aops) named with --identity - else the variable
            CMETA_SITE_KEY. It goes to the site in a header and to git in git's own environment
            (GIT_CONFIG_COUNT, git 2.31 or newer), for the site's address alone: never in an address, a command
            line, a file of a clone or what is printed.

            Returns:
                dict: return (int), error (str), pulled (list of {repo, path, how}), failed (list of {repo, error}).
        """

        import base64
        import urllib.error
        import urllib.parse
        import urllib.request

        con = ctx.get('control', {}).get('con', False)

        site = site.rstrip('/')
        parts = urllib.parse.urlsplit(site)
        loopback = parts.hostname in ('127.0.0.1', 'localhost', '::1')
        if parts.scheme not in ('https', 'http') or not parts.hostname or (parts.scheme == 'http' and not loopback) \
           or parts.query or parts.fragment or parts.username or parts.password:
            return {'return':1, 'error':f'--site "{site}" is the address of a cMeta site: https://<name>[:port][/path] '
                                        '(http:// only on this machine\'s loopback)'}

        # git that takes its settings from the environment: the key reaches it nowhere else
        r = subprocess.run(['git', '--version'], stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.PIPE)
        m = re.search(r'(\d+)\.(\d+)', r.stdout.decode('utf-8', 'replace')) if r.returncode == 0 else None
        if not m:
            return {'return':1, 'error':'--site clones with git, and git is not on this machine'}
        if (int(m.group(1)), int(m.group(2))) < (2, 31):
            return {'return':1, 'error':f'--site needs git 2.31 or newer (this one is {m.group(1)}.{m.group(2)}): the key is '
                                        'given to git in its environment, never on a command line'}

        source = None
        if identity is not None and str(identity).strip() != '':
            r = self._hf_identity(identity)
            if r['return']>0: return r
            source = r['source']
        elif not os.environ.get('CMETA_SITE_KEY', '').strip():
            return {'return':1, 'error':'--site needs your key of the site: --identity=<key file | <category>::<artifact>/<file> | '
                                        'secret alias>, or the variable CMETA_SITE_KEY (the key is made on the site: Settings > API)'}

        repos_path = self.cm.repos_path

        def say(text):
            if con:
                print(text)

        def git(args, env = None, cwd = None, timeout = 1800):
            # the key never in what is printed: git's own output only, never the environment
            run_env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('GIT_TRACE', 'GIT_CURL'))}
            run_env.update(env or {})
            run_env['GIT_TERMINAL_PROMPT'] = '0'
            p = subprocess.run(['git'] + args, cwd = cwd, env = run_env, stdin = subprocess.DEVNULL,
                               stdout = subprocess.PIPE, stderr = subprocess.PIPE, timeout = timeout)
            return p.returncode, (p.stdout + p.stderr).decode('utf-8', 'replace').strip()

        def work(key):
            key = str(key or '').strip()
            if key == '':
                return {'return':1, 'error':'the key of the site is empty'}

            request = urllib.request.Request(site + '/repositories.json',
                                             headers = {'Authorization': 'Bearer ' + key, 'Accept': 'application/json'})
            try:
                with urllib.request.urlopen(request, timeout = 60) as f:
                    listed = json.loads(f.read().decode('utf-8'))
            except urllib.error.HTTPError as e:
                why = {401: 'the site wants a sign-in', 403: 'the site refused the key', 404: 'the site has no /repositories.json '
                       '(a cMeta site from 2026-12-08 on)'}.get(e.code, f'HTTP {e.code}')
                return {'return':1, 'error':f'{site}: {why}'}
            except Exception as e:
                return {'return':1, 'error':f'{site}: {type(e).__name__}: {e}'}

            if not isinstance(listed, dict) or listed.get('return', 1) != 0 or not isinstance(listed.get('repositories'), list):
                return {'return':1, 'error':f'{site}: /repositories.json did not answer a list of repositories'}

            # git's Basic sign-in of the site's git door: the person's address and their key, for that address alone
            user = str(listed.get('git_user') or listed.get('email') or 'x')
            basic = base64.b64encode((user + ':' + key).encode('utf-8')).decode('ascii')
            site_env = {'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'http.' + site + '/git/.extraHeader',
                        'GIT_CONFIG_VALUE_0': 'Authorization: Basic ' + basic}

            say(f'{site}: {len(listed["repositories"])} repositor{"y" if len(listed["repositories"]) == 1 else "ies"} for {listed.get("email", "")}')

            pulled, failed = [], []
            for item in listed['repositories']:
                alias = str(item.get('repo') or '').strip()
                kind = str(item.get('kind') or '')
                branch = str(item.get('branch') or '').strip()
                url = str(item.get('git') or '') if kind in ('site', 'git') else str(item.get('source') or '')
                if not alias or not url or any(c in alias for c in '/\\:') or alias in ('.', '..'):
                    failed.append({'repo': alias or '?', 'error': 'the site lists it without a name or an address'})
                    continue
                if branch.startswith('-') or url.startswith('-'):
                    failed.append({'repo': alias, 'error': 'the site lists a branch or an address that is not one'})
                    continue
                env = site_env if url.startswith(site + '/git/') else {}

                # where it is: the folder this machine has it in, else the repositories' folder
                r = self.cm.access({'category':'repo', 'command':'find', 'arg1':alias, 'con':False})
                found = r.get('artifacts', []) if r.get('return', 1) == 0 else []
                if len(found) > 1:
                    failed.append({'repo': alias, 'error': f'{len(found)} repositories have that name here'})
                    continue
                target = found[0]['path'] if found else os.path.join(repos_path, alias)

                # a repository from elsewhere: the engine's own pull, as for any git repository (it then follows
                # cx repo pull like the others)
                if kind == 'source':
                    if found:
                        r = self.cm.access({'category':'repo', 'command':'pull', 'arg1':alias, 'con':False})
                    elif os.path.exists(target):
                        failed.append({'repo': alias, 'error': f'{target} is there and is not that repository: nothing was changed'})
                        continue
                    else:
                        p = {'category':'repo', 'command':'pull', 'url':url, 'path':target, 'con':False}
                        if branch:
                            p['checkout'] = branch
                        r = self.cm.access(p)
                    if r['return']>0:
                        failed.append({'repo': alias, 'error': str(r.get('error', ''))[:300]})
                        say(f'  {alias}: FAILED - {failed[-1]["error"]}')
                    else:
                        pulled.append({'repo': alias, 'path': target, 'how': 'updated' if found else 'cloned'})
                        say(f'  {alias}: {pulled[-1]["how"]} from {url}' + (f' (branch {branch})' if branch else ''))
                    continue

                if os.path.isdir(os.path.join(target, '.git')):
                    # only on the site's branch, and a fast-forward only: a clone with changes of its own is left
                    code, out = git(['-C', target, 'rev-parse', '--abbrev-ref', 'HEAD'])
                    if code == 0 and branch and out.strip() != branch:
                        code, out = 1, f'{target} is on the branch {out.strip()}, the site\'s is {branch}: left as it is'
                    elif code == 0:
                        code, out = git(['-C', target, 'pull', '--ff-only', '--quiet', 'origin'] + ([branch] if branch else []), env)
                    how = 'updated'
                elif os.path.exists(target):
                    failed.append({'repo': alias, 'error': f'{target} is there and is not a git clone: nothing was changed'})
                    continue
                else:
                    code, out = git(['clone', '--quiet'] + (['--branch', branch] if branch else []) + [url, target], env)
                    how = 'cloned'
                if code != 0:
                    failed.append({'repo': alias, 'error': (out.splitlines() or ['git failed'])[-1][:300]})
                    say(f'  {alias}: FAILED - {failed[-1]["error"]}')
                    continue

                if not found:
                    r = self.cm.access({'category':'repo', 'command':'plug', 'arg1':target, 'con':False})
                    if r['return']>0:
                        failed.append({'repo': alias, 'error': 'cloned into ' + target + ', not registered: ' + str(r.get('error', ''))[:200]})
                        continue
                else:
                    self.cm.access({'category':'repo', 'command':'reindex', 'arg1':alias, 'con':False})

                pulled.append({'repo': alias, 'path': target, 'how': how})
                say(f'  {alias}: {how}{(" (branch " + branch + ")") if branch else ""} - {target}')

            out = {'return':0, 'pulled':pulled, 'failed':failed}
            if failed:
                out.update({'return':1, 'error':f'{len(failed)} of {len(listed["repositories"])} could not be pulled: ' +
                                                ', '.join(f['repo'] for f in failed)})
            return out

        if source is None:
            return work(os.environ.get('CMETA_SITE_KEY', ''))

        if source.get('file'):
            try:
                with open(source['file'], encoding = 'utf-8') as f:
                    key = next((line.strip() for line in f if line.strip()), '')
            except OSError as e:
                return {'return':1, 'error':f'the key file {source["file"]} cannot be read: {e}'}
            return work(key)

        return self.cm.access({'category':'secret', 'command':'call', 'arg1':source['secret'], 'func':work,
                               'con':con, 'quiet':ctx.get('control', {}).get('quiet', False)})

    ###############################################################################################
    def _git_identity(
        self,
        identity: str,  # A secret alias, <category>::<artifact>/<key file>, or a key file path.
    ):
        """
            Resolve the git identity given with --identity: the git settings as (key, value) pairs - user.name,
            user.email, core.sshCommand, the signing keys: paths and names, never a key's content -, the
            environment of the clone (GIT_SSH_COMMAND from the transport key) and the name kept for the
            repository. Three forms: the alias of a secret of kind git or ssh (the secret category of cmeta-aops,
            when it is plugged), a cMeta reference <category>::<artifact>/<file> to a key file inside an artifact,
            or a path to a key file (~ and environment variables expanded). Resolved before anything is cloned,
            so that a wrong name leaves nothing behind.

            Args:
                identity (str): The identity as given (None or '' = none).

            Returns:
                dict: return (int), error (str), pairs (list of [key, value]), env (dict), name (str).
        """

        identity = str(identity or '').strip()

        if identity == '':
            return {'return':0, 'pairs':[], 'env':{}, 'name':''}

        def ssh_command(key_path):
            return f'ssh -i "{os.path.abspath(key_path).replace(os.sep, "/")}" -o IdentitiesOnly=yes'

        pairs = []

        if '::' in identity:
            # A key file inside an artifact: <category>::<artifact>/<file>
            i = identity.find('::')
            j = identity.find('/', i)
            if j < 0:
                return {'return':1, 'error':f'--identity "{identity}" must be <category>::<artifact>/<key file in the artifact>, a secret alias or a key file'}

            cref, rel = identity[:j], identity[j+1:]

            r = self.cm.access({'category':'utils', 'command':'find_by_cid', 'arg1':cref, 'con':False})
            arts = r.get('artifacts', []) if r.get('return', 1) == 0 else []
            if len(arts) != 1:
                return {'return':1, 'error':f'--identity "{identity}": the artifact "{cref}" ' +
                                            ('is not on this machine' if len(arts) == 0 else f'resolves to {len(arts)} artifacts')}

            key_path = os.path.join(arts[0]['path'], *rel.split('/'))
            if not os.path.isfile(key_path):
                return {'return':1, 'error':f'--identity "{identity}": the key file {key_path} does not exist'}

            pairs = [['core.sshCommand', ssh_command(key_path)]]

        else:
            key_path = os.path.expanduser(os.path.expandvars(identity))

            if os.path.isfile(key_path):
                # A key file
                pairs = [['core.sshCommand', ssh_command(key_path)]]

            else:
                # The alias of a secret (cmeta-aops): its git settings - paths and names only
                r = self.cm.access({'category':'secret', 'command':'settings', 'arg1':identity, 'con':False})
                if r.get('return', 1) > 0:
                    why = str(r.get('error', '') or '')
                    if 'category "secret" not found' in why:
                        why = ('a secret alias needs the secret category of cMeta AOps: cx repo pull cmeta-aops; a key file '
                               'or <category>::<artifact>/<key file> works without it')
                    return {'return':1, 'error':f'--identity "{identity}" is neither a key file nor a secret of that name' + (f' ({why})' if why else '')}

                pairs = [list(p) for p in (r.get('pairs') or [])]
                if len(pairs) == 0:
                    return {'return':1, 'error':f'--identity "{identity}": the secret gives no git settings'}

        env = {}
        for k, v in pairs:
            if k == 'core.sshCommand':
                env['GIT_SSH_COMMAND'] = v

        return {'return':0, 'pairs':pairs, 'env':env, 'name':identity}


    ###############################################################################################
    def _git_config(
        self,
        repo_path: str,  # Path to the git clone.
        pairs: list,  # The (key, value) pairs of the identity.
        con: bool = False,  # If True, print what is set.
    ):
        """
            Write a git identity into a clone's own configuration (git config --local), so that every later pull,
            fetch, push and commit in it - by cx or by the person - uses it without being told again. Prints keys,
            names and paths, never a key's content.

            Args:
                repo_path (str): Path to the git clone.
                pairs (list): The (key, value) pairs.
                con (bool): If True, print what is set.

            Returns:
                dict: return (int), error (str).
        """

        git = shutil.which('git')
        if not git:
            return {'return':1, 'error':'git is not found'}

        for k, v in pairs:
            p = subprocess.run([git, '-C', repo_path, 'config', '--local', str(k), str(v)], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            if p.returncode != 0:
                return {'return':1, 'error':f'git config {k} failed in {repo_path}: {p.stderr.decode("utf-8", "replace").strip()}'}

            if con:
                print (f'  {k} = {v}')

        return {'return':0}


    ###############################################################################################
    def _record_identity(
        self,
        repos_config_path: str,  # The registration file of the repositories (repos.json).
        repo_path: str,  # The registered path of the repository.
        name: str,  # The identity as given.
    ):
        """
            Keep the identity's name in the repository's registration (repos.json - this machine's, never the
            shared _cmr.yaml), so that the index and "cx repo status" say which identity a clone uses.

            Args:
                repos_config_path (str): The registration file.
                repo_path (str): The registered path.
                name (str): The identity's name.

            Returns:
                dict: return (int), error (str).
        """

        r = utils.files.safe_read_file(repos_config_path, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: return r

        repos_paths = r['data']
        file_lock = r['file_lock']

        entry = repos_paths.get(repo_path)
        if entry is None:
            return utils.files.unlock_path(repos_config_path, file_lock=file_lock, fail_on_error=self.fail_on_error, logger=self.logger)

        entry.setdefault('meta', {})['identity'] = name

        return utils.files.safe_write_file(repos_config_path, repos_paths, file_lock=file_lock, atomic=True,
                                           fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)


    ###############################################################################################
    def _git_checkout(
        self,
        repo_path: str,  # Path to the git repository.
        checkout: str,  # Branch, tag, or commit to checkout.
        depth: int = None,  # Depth to fetch a missing ref at in a shallow clone (default: 1).
        con: bool = False,  # If True, print progress.
    ):
        """
            Run "git checkout <ref>", fetching the ref first when a shallow clone does not have it.

            A full clone behaves exactly as before: just "git checkout <ref>". A shallow clone
            only holds what was fetched, so a branch, a tag or a commit that is not there yet is
            fetched at the given depth (1 by default) - as a branch, then as a tag, then as a
            commit (a full SHA) - and then checked out.

            Args:
                repo_path (str): Path to the git repository.
                checkout (str): Branch, tag, or commit to checkout.
                depth (int): Depth to fetch a missing ref at in a shallow clone (default: 1).
                con (bool): If True, print progress.

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error.
                    - **error** (str): Error message if `return > 0`.
        """

        def quiet_run(cmd):
            r = utils.sys.run(cmd, work_dir=repo_path, con=False, capture_output=True)
            return r['return'] == 0 and r.get('returncode') == 0, r

        ok, r = quiet_run('git rev-parse --is-shallow-repository')
        shallow = ok and (r.get('stdout') or '').strip() == 'true'

        cmd = f'git checkout {checkout}'

        if shallow:
            local_ref, _ = quiet_run(f'git rev-parse --verify --quiet "{checkout}^{{commit}}"')
            remote_branch = False
            if not local_ref:
                remote_branch, _ = quiet_run(f'git rev-parse --verify --quiet "refs/remotes/origin/{checkout}^{{commit}}"')

            if not local_ref and not remote_branch:
                xdepth = depth if depth else 1

                fetches = [('branch', f'git fetch --depth {xdepth} origin +refs/heads/{checkout}:refs/remotes/origin/{checkout}'),
                           ('tag', f'git fetch --depth {xdepth} origin +refs/tags/{checkout}:refs/tags/{checkout}'),
                           ('commit', f'git fetch --depth {xdepth} origin {checkout}')]

                fetched = None
                for kind, xcmd in fetches:
                    ok, _ = quiet_run(xcmd)
                    if ok:
                        fetched = kind
                        if con:
                            print (f'Fetched {kind} "{checkout}" into the shallow clone: {xcmd}')
                        break

                if fetched is None:
                    return {'return':1, 'error':f'"{checkout}" is not in this shallow clone and could not be fetched '
                                                f'as a branch, a tag or a commit (a commit needs its full SHA)'}

                if fetched == 'branch':
                    # A shallow clone is also a single-branch clone: its fetch refspec maps only the
                    # branch it was cloned at, so later fetches and pulls would ignore this one
                    quiet_run(f'git remote set-branches --add origin {checkout}')
                    remote_branch = True

            if remote_branch:
                # "git checkout <branch>" guesses the remote branch only through the remote's
                # fetch refspec - create the tracking branch explicitly instead
                cmd = f'git checkout -b {checkout} --track origin/{checkout}'

        r = utils.sys.run(cmd, work_dir=repo_path, con=con)
        if r['return']>0: return r

        rc = r['returncode']
        if rc != 0:
            return {'return':1, 'error':f'System command "{cmd}" failed with exit code {rc}'}

        return {'return':0}


    ###############################################################################################
    def list__(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            List cMeta repositories

            @base.list_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        # p will be deep copied from params
        p = self._prepare_input_from_params(params, base = True)

        p['sort'] = False

        con = (params.get('ctx') or {}).get('control', {}).get('con', False)
        p['con'] = False

        result = self.cm.access(p)
        if result['return']>0: return result

        if con:
            for a in result.get('artifacts', []):
                parts = a['cmeta_ref_parts']
                print (parts.get('artifact_alias', parts.get('artifact_uid')) + self._named_note(a))

        return result

    def _named_note(
        self,
        repo,  # A record of a repository.
    ):
        """
            What a list says beside a repository whose _cmr.yaml does not say the name the repository has on this
            machine (the record's `named`, see Repos._settle_names): '' for every other one.
        """
        named = repo.get('named')
        if not isinstance(named, dict):
            return ''

        cmr = self.cm.cfg['repo_meta_desc']
        said = ''.join(c if c.isprintable() else '?' for c in str(named.get('file', '')))[:80]

        if named.get('alias_of'):
            return f'  (its {cmr} names "{said}": that alias is the name of the repository in "{named["alias_of"]}")'

        parts = repo.get('cmeta_ref_parts', {})
        here = f'{parts.get("artifact_alias", "")},{parts.get("artifact_uid", "")}'

        if here.lower() == str(named.get('registered', '')).lower():
            return f'  (its {cmr} names "{said}": not taken - cx repo reindex "{repo.get("path", "")}" --take_identity)'

        return (f'  (registered as "{named.get("registered", "")}"; cx repo reindex "{repo.get("path", "")}" --take_identity '
                f'registers the new name)')

    ###############################################################################################
    def create(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Create local cMeta repository

            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.get_(**params, local=True)


    ###############################################################################################
    def update__(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Update cMeta Git repositories

            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.get_(**params, update=True)


    ###############################################################################################
    def find(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Find cMeta repositories

            @base.find_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        # p will be deep copied from params
        p = self._prepare_input_from_params(params, base = True)

        p['sort'] = False

        result = self.cm.access(p)

        return result

    ###############################################################################################
    def delete(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Delete cMeta repositories

            @base.delete_

            Args:
                params (dict): Input parameters dictionary.
                (unplug) (bool): if True, only unregister repository but don't delete!

            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        ctx = params['ctx']
        con = ctx.get('control',{}).get('con', False)
        verbose = ctx.get('control',{}).get('verbose', False)

        # The scope of this call: one that may write into some repositories only unplugs or deletes none
        why = self.cm.repos.managing_refused()
        if why: return {'return':1, 'error':why}

        unplug = params.get('unplug', False)

        # Check if some repos exists
        p = self._prepare_input_from_ctx(ctx, base = True)

        p['command'] = 'find'
        p['con'] = False

        if 'arg1' in params:
            p['arg1'] = params['arg1']

        result = self.cm.access(p)
        if result['return']>0:
            if unplug and result['return'] == 16:
                # Not in the index by that name: a registered FOLDER - a repository that is out of reach (a
                # detached drive: registered, not indexed) or simply named by its path - is forgotten by its path
                path = self._registered_path(params.get('arg1'))
                if path is not None:
                    return self._forget_registered_path(path, con, verbose)

            return result

        if unplug:
            result['deleted_artifacts'] = result.pop('artifacts', [])

        else:
            # Attempt to delete allowed ones
            p = self._prepare_input_from_params(params, base = True)

            result = self.cm.access(p)
            if result['return']>0: return result

        deleted_artifacts = result.get('deleted_artifacts', [])

        if len(deleted_artifacts)>0:
            # Delete from the list of repos
            repos_config_path = self.cm.repos_config_path

            delete_repo_paths_from_index = []

            r = utils.files.safe_read_file(repos_config_path, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
            if r['return']>0: return r

            repos_paths = r['data']
            repos_paths_file_lock = r['file_lock']
            
            for deleted_artifact in deleted_artifacts:
                path = deleted_artifact['path']
                if path in repos_paths:
                    del(repos_paths[path])

                delete_repo_paths_from_index.append(path)

            # Do not sort keys - preserve order
            r = utils.files.safe_write_file(repos_config_path, repos_paths, file_lock=repos_paths_file_lock, atomic=True, 
                                            fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
            if r['return']>0: return r

            # Reindex
            if con:
                print('')

            r = self.cm.repos.index(clean=False, con=con, verbose=verbose, delete_repo_paths = delete_repo_paths_from_index)
            if r['return']>0: return r

        return result


    ###############################################################################################
    def _registered_path(
        self,
        name,  # A folder: the path of a registered repository (or, with inside=True, a folder inside one).
        inside = False,  # If True, a folder inside a registered repository names that repository too (the deepest one).
    ):
        """
            The path, as repos.json has it, of the registered repository that `name` is (or, with
            inside=True, lies in) - whether that repository is in the index or not. None when `name` is no
            such folder.
        """

        if name is None or str(name).strip() == '':
            return None

        wanted = os.path.abspath(os.path.normpath(str(name).strip()))

        r = utils.files.safe_read_file(self.cm.repos_config_path, lock=False, fail_on_error=False, logger=self.logger)
        if r['return']>0 or not isinstance(r.get('data'), dict):
            return None

        best = None
        best_full = None

        for path in r['data']:
            full = os.path.abspath(os.path.normpath(path))

            if os.path.normcase(full) == os.path.normcase(wanted) or (inside and utils.files.is_path_within(full, wanted)):
                if best is None or len(full) > len(best_full):
                    best = path
                    best_full = full

        return best


    ###############################################################################################
    def _forget_registered_path(
        self,
        path,  # The path of the repository as repos.json has it.
        con = False,  # If True, print output to console.
        verbose = False,  # If True, enable verbose output.
    ):
        """
            Unregister a repository by its path: its line leaves repos.json and its records leave the
            index; its folder, reachable or not, is left as it is.
        """

        repos_config_path = self.cm.repos_config_path

        r = utils.files.safe_read_file(repos_config_path, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: return r

        repos_paths = r['data']
        repos_paths_file_lock = r['file_lock']

        repos_paths.pop(path, None)

        # Do not sort keys - preserve order
        r = utils.files.safe_write_file(repos_config_path, repos_paths, file_lock=repos_paths_file_lock, atomic=True,
                                        fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
        if r['return']>0: return r

        if con:
            print('')

        r = self.cm.repos.index(clean=False, con=con, verbose=verbose, delete_repo_paths = [path])
        if r['return']>0: return r

        if con:
            print (f'Unregistered the repository in "{path}" (its folder is left as it is)')

        return {'return':0, 'deleted_artifacts':[], 'unregistered_paths':[path]}


    ###############################################################################################
    def move(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Move cMeta repositories - not supported

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return {'return':1, 'error':'moving/renaming repositories is not supported'}


    ###############################################################################################
    def get_alias_from_url_(
        self,
        ctx,  # Execution context dictionary with category, command, and control data.
        arg1,  # First positional argument from command input.
    ):
        """
            Get alias from URL

            Args:
                ctx: Execution context dictionary with category, command, and control data.
                arg1: First positional argument from command input.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        url = arg1

        # A repository of the Hugging Face Hub: hf-<owner>@<name>, as the aops datasets that point at the Hub are named
        hf = utils.net.hf_repo(url)
        if hf:
            return {'return': 0, 'alias': 'hf-' + hf['id'].replace('/', '@')}

        # Get alias from URL
        alias = url

        # Check if zip file
        j = alias.find('.zip')
        if j > 0:
            j1 = alias.rfind('/')
            if j1>0:
                alias = alias[j1+1:j]
            else:
                alias = alias[:-4]
        else:
            if alias.endswith('.git'):
                alias = alias[:-4]

            if alias.startswith('git@'):
                j = alias.find(':')
                if j >= 0:
                    alias = alias[j+1:].replace('/', '@')
            else:
                j = alias.find('//')
                if j >= 0:
                    j1 = alias.find('/', j+2)
                    if j1 >= 0:
                        alias = alias[j1+1:].replace('/', '@')

        if alias == url:
            return {'return':1, 'error':f'Couldn\'t detect repo name in "{url}"'}

        return {'return':0, 'alias':alias}


    ###############################################################################################
    def status(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Update cMeta Git repositories

            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.get_(**params, status=True)

    ###############################################################################################
    def pull(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Pull cMeta Git repositories

            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.get_(**params)

    ###############################################################################################
    def clone(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Clone cMeta Git repositories

            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.get_(**params)

    ###############################################################################################
    def checkout(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Checkout cMeta Git repositories

            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        if 'arg2' not in params:
            return {'return':1, 'error': 'checkout name is not specified in arg2'}

        import copy
        copy_params = params.copy()

        checkout = copy_params.pop('arg2')

        return self.get_(**copy_params, update=True, checkout = checkout)

    ###############################################################################################
    def clone(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Clone cMeta Git repositories

            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.get_(**params, method='git')

    ###############################################################################################
    def init(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Init local cMeta repository

            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        return self.get_(**params, method='local')

    ###############################################################################################
    def unzip(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Install or update a cMeta repository from a local .zip archive.

                cx repo unzip <file.zip>              # first time: extract + register (plug) + index
                cx repo unzip <file.zip>              # again later: extract over + reindex (an update)
                cx repo unzip <file.zip> --path=<dir> # extract to a specific folder

            The repository's own alias is read from the `_cmr.yaml` (or `_cmr.json`) inside the
            archive - at its root, or one directory down - so the destination is `<repos>/<alias>`
            whatever the zip file is called. If that repository is not registered yet, it is plugged
            (registered and indexed); if it already is, its index is refreshed. So one command both
            installs a repository the first time and updates it afterwards, with no separate plug or
            reindex step.

            Note: an update replaces the files carried in the archive; a file you added locally is
            kept, and a file deleted upstream is not removed (unplug + delete the folder + unzip for an
            exact copy). Use `cx repo zip <alias>` to produce a compatible archive.

            Args:
                params: Input parameters dictionary (arg1 = path to the .zip file; path = optional target).
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        import json
        import re
        import zipfile

        ctx = params.get('ctx', {}) or {}
        con = ctx.get('control', {}).get('con', False)

        # The scope of this call: one that may write into some repositories only unzips none
        why = self.cm.repos.managing_refused()
        if why: return {'return':1, 'error':why}

        zip_file = params.get('arg1')
        if zip_file is None or zip_file == '':
            return {'return': 1, 'error': 'path to a .zip archive is required: cx repo unzip <file.zip>'}

        zip_file = os.path.abspath(os.path.normpath(zip_file))
        if not os.path.isfile(zip_file):
            return {'return': 1, 'error': f'zip file {zip_file} not found'}

        # Read the repository descriptor (_cmr.yaml / _cmr.json) nearest the archive root to learn the
        # repository's own name - never the name of the zip file (which is what the old code used).
        desc_basenames = ('_cmr.yaml', '_cmr.json')
        desc_member = None
        desc_raw = ''
        try:
            with zipfile.ZipFile(zip_file) as zf:
                files_in_zip = [m.filename.replace('\\', '/') for m in zf.infolist() if not m.is_dir()]

                # the descriptor closest to the root (fewest path separators) wins
                for member in sorted(files_in_zip, key=lambda x: (x.count('/'), len(x))):
                    if member.rsplit('/', 1)[-1] in desc_basenames:
                        desc_member = member
                        break
                if desc_member is not None:
                    desc_raw = zf.read(desc_member).decode('utf-8', 'ignore')
        except Exception as e:
            return {'return': 1, 'error': f'cannot read archive {zip_file}: {e}'}

        if desc_member is None:
            return {'return': 1, 'error': f'{zip_file} is not a cMeta repository archive '
                                          f'(no _cmr.yaml / _cmr.json at or near its root)'}

        # the repository name from the descriptor's `artifact:` field
        repo_name = ''
        if desc_member.endswith('.json'):
            try:
                repo_name = (json.loads(desc_raw) or {}).get('artifact', '')
            except Exception:
                repo_name = ''
        else:
            m = re.search(r'(?m)^[ \t]*artifact[ \t]*:[ \t]*(.+?)[ \t]*$', desc_raw)
            if m:
                repo_name = m.group(1).strip().strip('"\'')
        if repo_name is None or repo_name == '':
            return {'return': 1, 'error': f'the descriptor {desc_member} in {zip_file} has no "artifact" name'}

        r = utils.names.parse_cmeta_name(repo_name)
        if r['return'] > 0:
            return r
        repo_alias = r.get('name', {}).get('alias') or r.get('name', {}).get('uid')
        if not repo_alias:
            return {'return': 1, 'error': f'could not read a repository alias from "{repo_name}"'}

        # how many leading directories to strip so the descriptor lands at the extraction root
        remove_directories = desc_member.count('/')

        # the destination folder: an explicit --path, else <repos>/<alias>
        path = params.get('path')
        if path is None or path == '':
            path = os.path.join(self.cm.repos_path, repo_alias)
        path = os.path.abspath(os.path.normpath(path))

        # is a repository at this path already registered?
        already_registered = False
        r = utils.files.safe_read_file(self.cm.repos_config_path, lock=False,
                                       fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return'] == 0:
            already_registered = path in (r['data'] or {})

        if con:
            print('')
            print(f'Repository "{repo_alias}" from {zip_file}')
            print(f'{"Updating" if already_registered else "Installing"} in {path} ...')

        # extract; overwrite so an update replaces changed files
        r = utils.files.unzip(zip_file, path=path, remove_directories=remove_directories,
                              overwrite=True, clean=False, fail_on_error=self.fail_on_error)
        if r['return'] > 0:
            return r

        if already_registered:
            # an update: refresh the index (re-scans the repo, so new artifacts are picked up too)
            if con:
                print('')
                print('Reindexing ...')
            r = self.cm.repos.index(clean=False, con=con, add_repo_paths=[path])
            if r['return'] > 0:
                return r

            # (a protected repository that opens with a key of this machine by now is indexed again with its key, as
            # after a pull)
            return self._with_what_opens_now(r, con)

        # first time: register and index in one step (reuses the tested `plug` path)
        if con:
            print('')
            print('Registering (plug) and indexing ...')
        return self.plug({'ctx': ctx, 'arg1': path})


    ###############################################################################################
    def zip_(
        self,
        ctx: dict,  # cMeta context
        arg1: str,  # repository name (alias and/or UID)
        skip_date: bool = False,  # if True, skip date and time from filename
        skip_dirs: list = None,  # directories to skip from zipping
        skip_files: list = None,  # files to skip from zipping
        output_path: str = None,  # output path for zip file
        zip_name: str = None,  # explicit output zip filename
        force: bool = False,  # if True, overwrite existing zip file
    ):
        """
            Zip cMeta repository.

            Args:
              ctx (dict): cMeta context
              arg1 (str): repository name (alias and/or UID)
              skip_date (bool): if True, skip date and time from filename
              skip_dirs (list): directories to skip from zipping
                            skip_files (list): files to skip from zipping
              output_path (str): output path for zip file
                            zip_name (str): explicit output zip filename
                            force (bool): if True, overwrite existing zip file

            Returns:
              (CM return dict):

              * return (int): return code == 0 if no error and >0 if error
              * (error) (str): error string if return>0
              * (zip_path) (str): path to created zip file

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = ctx.get('control',{}).get('con', False)
        
        # from the command line the lists arrive as comma-separated strings
        if isinstance(skip_dirs, str):
            skip_dirs = [x.strip() for x in skip_dirs.split(',') if x.strip()]
        if isinstance(skip_files, str):
            skip_files = [x.strip() for x in skip_files.split(',') if x.strip()]
        if not skip_dirs:
            skip_dirs = ['.venv', '__pycache__', 'tmp*']

        if not skip_files:
            skip_files = []

        # Find the repository
        p = {'category': ctx['category'], 
             'command': 'find',
             'arg1': arg1,
             'sort': False,
             'base': True}

        r = self.cm.access(p)
        if r['return']>0: return r

        repo_artifacts = r.get('artifacts',[])
        
        if len(repo_artifacts) == 0:
            return {'return':1, 'error':f'repository {arg1} not found'}
        
        if len(repo_artifacts) > 1:
            return {'return':1, 'error':f'multiple repositories found for {arg1}, please specify exact name'}

        repo = repo_artifacts[0]
        repo_path = repo['path']
        repo_meta = repo['cmeta']
        repo_cmeta_ref_parts = repo['cmeta_ref_parts']
        repo_alias = repo_cmeta_ref_parts.get('artifact_alias', '')
        repo_uid = repo_cmeta_ref_parts['artifact_uid']

        # Generate repo name for filename
        repo_name = repo_alias if repo_alias else repo_uid

        # Generate filename
        if zip_name:
            zip_filename = zip_name
        else:
            if skip_date:
                zip_filename = f'cmr-{repo_name}.zip'
            else:
                now = datetime.now()
                date_str = now.strftime('%Y%m%d')
                time_str = now.strftime('%H%M%S')
                zip_filename = f'cmr-{repo_name}-{date_str}-{time_str}.zip'

        # Determine output path
        if output_path is None:
            output_path = os.getcwd()
        
        zip_path = os.path.join(output_path, zip_filename)

        if con:
            print('')
            print(f'Zipping repository {repo_name} from {repo_path}')
            print(f'Output file: {zip_path}')
            if skip_dirs:
                print(f'Skipping directories: {", ".join(skip_dirs)}')
            if skip_files:
                print(f'Skipping files: {", ".join(skip_files)}')

        if os.path.isfile(zip_path):
            r = utils.files.ask_to_delete(con, force, output_path, name=zip_filename, space=True)

            if con:
                print ('')

            if r['return']>0: return r

            if not r['confirmed']:
                return {'return':1, 'error':f'zip file already exists: {zip_path}'}

            os.remove(zip_path)

        # Zip the directory
        r = utils.files.zip_directory(
            repo_path,
            zip_path,
            skip_directories=skip_dirs,
            fail_on_error=self.fail_on_error,
            skip_files=skip_files,
        )
        if r['return']>0: return r

        if con:
            print(f'Repository successfully zipped to: {zip_path}')

        return {'return':0, 'zip_path': zip_path}

    ###############################################################################################
    def plug(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Plug local cMeta repository
            If arg1 is None, use current directory
            If arg1 is not None:
               If existing path -> use that path
               If path does't exist, use as alias


            @self.get_

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        arg1 = params.get('arg1', None)

        if arg1 is None or arg1 == '' or arg1 == '.':
            arg1 = os.getcwd()
        else:
            arg1 = os.path.abspath(os.path.normpath(arg1))

        p = params.copy()
        p['arg1'] = None
        p['local'] = True
        p['path'] = arg1

        return self.get_(**p)

    ###############################################################################################
    def unplug(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            UnPlug local cMeta repository
            If arg1 is None, use current directory
            If arg1 is not None:
               If existing path -> use that path
               If path does't exist, use as alias

            @self.delete

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        arg1 = params.get('arg1', None)

        if arg1 is None or arg1 == '' or arg1 == '.':
            # Attempt to detect in current
            r = utils.common.detect_cid_in_the_current_directory(self.cm, debug = self.cm.debug, logger = self.cm.logger)
            if r['return'] >0: return r

            artifact_repo_alias = r['artifact_repo_alias']

            if artifact_repo_alias is None or artifact_repo_alias == '':
                return {'return':1, 'error':'couldn\'t detect repo in the current path'}

            arg1 = artifact_repo_alias

        p = params.copy()
        p['arg1'] = arg1
        p['unplug'] = True

        return self.delete(p)

    ###############################################################################################
    def reindex_(
        self,
        ctx: dict,  # cMeta context.
        arg1: str = None,  # The repository: alias, UID or alias,UID (wildcards allowed), the path of its folder, or "." for the repository of the current directory.
        take_identity: bool = False,  # Register the name its _cmr.yaml says now as the name of this folder (one repository; said first, then asked).
        force: bool = False,  # With take_identity: take the name without a question.
        f: bool = False,  # Shorthand for force.
    ):
        """
            Reindex registered repositories: re-read their `_cmr.yaml` and index their artifacts again,
            as `pull`, `plug` and `unzip` do when they bring a repository in, leaving the records of the
            other repositories as they are. Use it after files were copied or pulled into a repository by
            other means, after its `_cmr.yaml` was edited, or when its artifacts look stale - instead of
            `cx --reindex`, which rebuilds the index of every repository.

            A repository whose folder is not there (a detached drive) is refused and nothing is changed.

            One UID names one artifact. A folder whose UID another registered repository holds is indexed
            only when its repository comes first in `repos.json` - the answer of a full `cx --reindex`
            for the same files; the other folder is left out of the index, said in a warning and listed
            in `duplicates`.

            A registered folder keeps the name it was registered with: a `_cmr.yaml` that names another UID
            is said by the index and is not taken, and a new alias is found without being registered
            (`Repos._settle_names`). `--take_identity` registers the name the file says now, for one
            repository: it says what changes - the UID, the alias, what a scope of a call that names the old
            ones means from then on - and asks (`-f` takes it without a question; `-q` takes the default
            answer, which is no; a call without a console takes it). It refuses a name that another
            registered repository has, and a call under a scope.

            Args:
                ctx (dict): cMeta context.
                arg1 (str): The repository: alias, UID or alias,UID (wildcards allowed), the path of its
                    folder, or "." for the repository of the current directory. Required.
                take_identity (bool): Register the name its `_cmr.yaml` says now as the name of this folder.
                force (bool): With take_identity: without a question.
                f (bool): Shorthand for force.

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error (16: no such repository).
                    - **error** (str): Error message if `return > 0`.
                    - **artifacts** (list): The repositories reindexed (their records as they were before).
                    - **paths** (list): Their registered paths.
                    - **duplicates** (list): The folders left out of the index because their UID is there at
                      another folder (`category`, `uid`, `kept`, `kept_repo`, `left_out`, `left_out_repo`).
                    - **identity** (dict): With take_identity: `path`, `registered` (the name before), `file`
                      (the name its file says) and `taken` (False: they were the same, or the answer was no).

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = ctx.get('control',{}).get('con', False)
        verbose = ctx.get('control',{}).get('verbose', False)

        if arg1 is None or str(arg1).strip() == '':
            return {'return':1, 'error':'name the repository to reindex: its alias, UID or path, or "." for the repository of the current directory '
                                        '(to rebuild the index of every repository, run "cx --reindex")'}

        arg1 = str(arg1).strip()

        repo_artifacts = []
        unindexed_path = None

        if arg1 == '.' or os.path.isdir(arg1):
            # A folder: the registered repository that holds it (the deepest one, for nested repositories)
            path = os.path.abspath(os.path.normpath(os.getcwd() if arg1 == '.' else arg1))

            r = self.cm.repos.find_in_index('repo', self.cm.cfg['category_repo_uid'])
            if r['return']>0: return r

            best = None
            best_path = None

            for repo in r['artifacts']:
                repo_path = os.path.abspath(os.path.normpath(repo['path']))

                if utils.files.is_path_within(repo_path, path):
                    if best is None or len(repo_path) > len(best_path):
                        best = repo
                        best_path = repo_path

            if best is None:
                # Registered but not in the index: a repository that was out of reach when the index was last
                # built (it stays registered) and is there again
                unindexed_path = self._registered_path(path, inside=True)

                if unindexed_path is None:
                    return {'return':16, 'error':f'no registered repository holds "{path}" - register it first with "cx repo plug <path>"'}

            else:
                repo_artifacts = [best]

        else:
            p = {'category': ctx['category'],
                 'command': 'find',
                 'arg1': arg1,
                 'sort': False,
                 'base': True,
                 'con': False}

            r = self.cm.access(p)
            if r['return']>0: return r

            repo_artifacts = r['artifacts']

        # Only a registered path can be reindexed, and only one whose folder is there: the incremental
        # index drops a repository whose descriptor it cannot read (unless the repository is kept)
        repos_config_path = self.cm.repos_config_path

        r = utils.files.safe_read_file(repos_config_path, lock=False, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: return r

        repos_paths = r['data']

        paths = []

        for repo in repo_artifacts:
            repo_cmeta_ref_parts = repo['cmeta_ref_parts']
            repo_alias = repo_cmeta_ref_parts.get('artifact_alias', repo_cmeta_ref_parts['artifact_uid'])

            path = repo['path']

            if path not in repos_paths:
                caller = ctx.get('origin',{}).get('cli',{}).get('caller','')
                return {'return':1, 'error':f'repository "{repo_alias}" is indexed with the path "{path}" that is not in {repos_config_path} - try "{caller} --reindex"'}

            if not os.path.isdir(path) or not os.path.isfile(os.path.join(path, self.cm.cfg['repo_meta_desc'])):
                return {'return':1, 'error':f'the folder of repository "{repo_alias}" or its {self.cm.cfg["repo_meta_desc"]} is not there: {path} (a detached drive?) - nothing was reindexed'}

            paths.append(path)

        if unindexed_path is not None:
            if not os.path.isdir(unindexed_path) or not os.path.isfile(os.path.join(unindexed_path, self.cm.cfg['repo_meta_desc'])):
                return {'return':1, 'error':f'the folder of the repository registered as "{unindexed_path}" or its {self.cm.cfg["repo_meta_desc"]} is not there (a detached drive?) - nothing was reindexed'}

            paths.append(unindexed_path)

        # A descriptor that is a link out of its repository is another file's content: the index does not read it
        # and would leave the repository out as one that cannot be reached - said here, before anything changes
        for path in paths:
            if _leaves(self.cm, path, os.path.join(path, self.cm.cfg['repo_meta_desc']), True):
                return {'return':1, 'error':f'the {self.cm.cfg["repo_meta_desc"]} of the repository in "{path}" is a link that leaves the repository - a link is not '
                                            f'followed out of the repository it is in: put the file itself there, then reindex. Nothing was reindexed'}

        # The name its file says now, registered as the name of this folder - asked for, said, confirmed
        identity = None

        if take_identity:
            r = self._take_identity(ctx, paths, force or f)
            if r['return']>0: return r

            identity = r['identity']

        if con:
            print ('')

        r = self.cm.repos.index(clean=False, con=con, verbose=verbose, add_repo_paths=paths)
        if r['return']>0: return r

        r = self._with_what_opens_now(r, con)
        if r['return']>0: return r

        # The folders the index left out because their UID is there at another folder (said by the index)
        duplicates = r.get('duplicates', [])

        # ... and the ones it left out because a name in their meta file is not text (said by the index too)
        not_indexed = r.get('not_indexed', [])

        if con and identity is not None and identity['taken']:
            # (the records of before name the repository as it was called)
            print (f'Reindexed the repository in "{identity["path"]}" as "{identity["file"]}"')

        elif con:
            for repo, path in zip(repo_artifacts, paths):
                repo_cmeta_ref_parts = repo['cmeta_ref_parts']
                repo_alias = repo_cmeta_ref_parts.get('artifact_alias', '')
                repo_uid = repo_cmeta_ref_parts['artifact_uid']

                if path in (r.get('stays_locked') or []):
                    # (said by the index, with the reason: its records stay as they are)
                    print (f'Not indexed again - it stays locked: repository "{repo_alias}" ({repo_uid}): {path}')
                    continue

                print (f'Reindexed repository "{repo_alias}" ({repo_uid}): {path}')

            if unindexed_path is not None:
                print (f'Reindexed the repository in "{unindexed_path}" (it was registered and not in the index)')

        # ... and what it left out because it is a link that leaves its repository (said by the index, one line
        # per repository; "cx repo links" lists them)
        links_left_out = r.get('links_left_out', [])

        # ... and the repositories whose file does not say the name they have here (said by the index too)
        names_changed = r.get('names_changed', [])

        # Duplicates met: the offer at a terminal, the error of the setting duplicate_uids "error" (see duplicates_)
        r = self._after_index(ctx, duplicates)
        if r['return']>0: return r

        result = {'return':0, 'artifacts': repo_artifacts, 'paths': paths, 'duplicates': duplicates, 'not_indexed': not_indexed,
                  'links_left_out': links_left_out, 'names_changed': names_changed}

        if identity is not None:
            result['identity'] = identity

        return result

    def _take_identity(
        self,
        ctx: dict,  # cMeta context.
        paths: list,  # The registered folders the command names.
        force: bool = False,  # Without a question.
    ):
        """
            `cx repo reindex <repository> --take_identity`: the name the _cmr.yaml of ONE registered folder says now
            becomes the name the folder is registered with (repos.json; Repos._settle_names keeps a registered name
            against a file that changed). Said before it is done - what changes, and what a scope of a call that
            names the old UID or alias means afterwards - and asked at a console, as a deletion is: -f takes it
            without a question, -q takes the default answer (no), a run without a terminal gets the error that
            names -f, a call without a console takes it. Refused: for a call that was given a scope or handed keys,
            for the home's own repository and the engine's (known by their folders), and for a name that another
            registered repository has.

            Returns:
                dict: {'return': 0, 'identity': {'path', 'registered', 'file', 'taken'}} - nothing is indexed here.
        """
        con = ctx.get('control', {}).get('con', False)
        quiet = ctx.get('control', {}).get('quiet', False)

        repos = self.cm.repos
        cmr = self.cm.cfg['repo_meta_desc']
        split = utils.names.split_cmeta_name

        key = _registered_key()
        if key is None:
            return {'return':1, 'error':'this server runs an engine core older than this command: restart it'}

        why = repos.managing_refused()
        if why: return {'return':1, 'error':why}

        # (what somebody GAVE the call: a scope - hide_repos, a clearance, a named grant, a default label
        # (Repos.given) - or keys (a server's call for a person; a shell has none, or the machine's own). The
        # registered name decides what opens in a folder: it is changed by the machine's own hands. Repos.scoped
        # also counts a protected repository that is locked for the call, or sealed-only - records are hidden
        # there too -, which a shell has as well: that is no scope of a call, and it does not keep a holder from
        # giving a folder its new name)
        from cmeta import protected as _pr

        # (every name that this command asks the core for: a core that lacks one says so before anything is asked)
        if not hasattr(repos, 'given') or [name for name in ('keys_handed', 'kept_at', 'KEPT', 'refresh') if not hasattr(_pr, name)]:
            return {'return':1, 'error':'this server runs an engine core older than this command: restart it'}

        if repos.given or _pr.keys_handed():
            return {'return':1, 'error':'the name a folder is registered with is changed from a shell, or by a call without a scope and with no keys handed to it'}

        if len(paths) != 1:
            return {'return':1, 'error':f'--take_identity is for one repository: name it ({len(paths)} match)'}

        path = paths[0]

        own_path = os.path.join(repos.home_path, 'local')
        internal_path = repos._this_internal_repo_path()

        if repos._same_path(path, own_path) or repos._same_path(path, internal_path):
            return {'return':1, 'error':'the home\'s own repository and the engine\'s internal one are known by their folders: they have no registered name to change'}

        # What the file says now: a name that is text and has both its parts, as the index asks
        r = utils.files.safe_read_file(os.path.join(path, cmr), retry_if_not_found=3, fail_on_error=False, logger=self.logger)
        if r['return']>0: return r

        said = r['data'].get('artifact') if isinstance(r.get('data'), dict) else None
        file_alias, file_uid = split(said)

        if not isinstance(said, str) or not file_alias or not file_uid:
            return {'return':1, 'error':f'the {cmr} of "{path}" does not name the repository (artifact: <alias>,<UID>): nothing was changed'}

        file_name = f'{file_alias},{file_uid}'

        r = utils.files.safe_read_file(self.cm.repos_config_path, lock=False, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: return r

        repos_paths = r['data']

        if path not in repos_paths:
            return {'return':1, 'error':f'"{path}" is not in {self.cm.repos_config_path}'}

        registered = (repos_paths[path].get('meta') or {}).get(key)
        reg_alias, reg_uid = split(registered)
        reg_name = f'{reg_alias},{reg_uid}' if reg_alias else reg_uid

        identity = {'path': path, 'registered': reg_name, 'file': file_name, 'taken': False}

        if not reg_uid or (reg_uid == file_uid and reg_alias == file_alias):
            # (no registered name yet: the index registers the folder by the name its file says, at this run)
            if con:
                print (f'Nothing to take: "{path}" is registered as its {cmr} names it ("{file_name}")')
            return {'return':0, 'identity':identity}

        # One name, one repository: the names of the other registered folders - the one each was registered with,
        # the one it has in the index - and the engine's own
        taken_uids, taken_aliases = {}, {}

        local_alias, local_uid = split(str((self.cm.cfg.get('repo_local_meta') or {}).get('artifact') or ''))
        taken_uids[local_uid] = own_path
        taken_aliases[local_alias.lower()] = own_path

        r = repos.find_in_index('repo', self.cm.cfg['category_repo_uid'], scope = False)
        if r['return']>0 and r['return']!=16: return r

        for a in r.get('artifacts') or []:
            if repos._same_path(a.get('path') or '', path):
                continue
            parts = a.get('cmeta_ref_parts') or {}
            if parts.get('artifact_uid'):
                taken_uids.setdefault(str(parts['artifact_uid']).lower(), a.get('path', ''))
            for alias in (parts.get('artifact_alias'), a.get('registered_alias')):
                if alias:
                    taken_aliases.setdefault(str(alias).lower(), a.get('path', ''))

        for other, entry in repos_paths.items():
            if repos._same_path(other, path) or not isinstance(entry, dict):
                continue
            alias, uid = split((entry.get('meta') or {}).get(key))
            if uid:
                taken_uids.setdefault(uid, other)
            if alias:
                taken_aliases.setdefault(alias.lower(), other)

        if file_uid != reg_uid and file_uid in taken_uids:
            return {'return':1, 'error':f'the UID {file_uid} that the {cmr} of "{path}" names is the UID of the repository in '
                                        f'"{taken_uids[file_uid]}": one UID names one repository - nothing was changed'}

        if file_alias.lower() != reg_alias.lower() and file_alias.lower() in taken_aliases:
            return {'return':1, 'error':f'the alias "{file_alias}" that the {cmr} of "{path}" names is the name of the repository in '
                                        f'"{taken_aliases[file_alias.lower()]}": an alias stands for one repository - nothing was changed'}

        if con:
            print (f'The repository in "{path}" is registered as "{reg_name}"; its {cmr} names "{file_name}".')
            print ('Taking that name changes, on this machine:')

            if file_uid != reg_uid:
                print (f'  - its UID: {reg_uid} -> {file_uid}. Its artifacts are the records of {file_uid} from now on, and a scope '
                       f'of a call or a person\'s record that names {reg_uid} (hide_repos, allow_repos, write_repos) no longer means it')

            if file_alias.lower() != reg_alias.lower():
                print (f'  - its alias: "{reg_alias}" -> "{file_alias}". A scope that names "{reg_alias}" no longer means it; '
                       f'one that names "{file_alias}" does')

            print (f'  - nothing of its content, and not its label: the label is read from its {cmr} at every call, taken or not')

            if file_uid != reg_uid and _pr.kept_at(path) not in (None, file_uid):
                print (f'  - what this machine remembers of the folder: it opened the protected repository {_pr.kept_at(path)} there, '
                       f'and that is taken away with the name - the folder is what its files say, and the next command that '
                       f'opens a key of it keeps it anew')

            if not force:
                if quiet:
                    print ('  Not taken: -q takes the default answer, which is no - add -f (--force) to take the name without a question')
                    return {'return':0, 'identity':identity}

                r = utils.common.ask('  Proceed (y/N)? ', how='-f (--force) to take the name without a question')
                if r['return']>0: return r

                if r['answer'].strip().lower() not in ['y', 'yes']:
                    print ('    Skipped!')
                    return {'return':0, 'identity':identity}

        r = utils.files.safe_read_file(self.cm.repos_config_path, lock=True, keep_locked=True, fail_on_error=self.fail_on_error, logger=self.logger)
        if r['return']>0: return r

        repos_paths = r['data']
        file_lock = r['file_lock']

        entry = repos_paths.get(path)
        if not isinstance(entry, dict):
            utils.files.unlock_path(self.cm.repos_config_path, file_lock=file_lock, fail_on_error=False, logger=self.logger)
            return {'return':1, 'error':f'"{path}" is not in {self.cm.repos_config_path} any more: nothing was changed'}

        entry.setdefault('meta', {})[key] = file_name

        # The folder is another repository from now on, on the holder's own word: what the machine remembered of
        # it under the UID of before (a protected repository that it opened there) goes with that name
        kept = entry['meta'].get(_pr.KEPT)

        if file_uid != reg_uid and isinstance(kept, dict) and kept.get('uid') != file_uid:
            del entry['meta'][_pr.KEPT]
            identity['forgot_protected'] = str(kept.get('uid') or '')

        r = utils.files.safe_write_file(self.cm.repos_config_path, repos_paths, file_lock=file_lock, atomic=True,
                                        fail_on_error=self.fail_on_error, logger=self.logger, sort_keys=False)
        if r['return']>0: return r

        identity['taken'] = True

        if 'forgot_protected' in identity:
            _pr.refresh()

        return {'return':0, 'identity':identity}

    ###############################################################################################
    def links_(
        self,
        ctx: dict,  # cMeta context.
        arg1: str = None,  # The repository: alias, UID or alias,UID (wildcards allowed); nothing: every repository.
    ):
        """
            What the index left out of a repository because it is a link that leaves it.

            A link - a symbolic link, on Windows also a junction - is not followed out of the repository it is
            in: a folder of a category or of an artifact, a folder on the way to them or a meta file whose real
            place lies outside the repository is not read (it would make another repository's artifacts, or any
            file, a part of this one, with this one's label and readers). A link that stays inside its
            repository is followed as ever.

                cx repo links                  # every repository that holds such links
                cx repo links <repository>     # one repository

            The list is what the last run of the index over each repository met - `cx repo reindex <repository>`
            reads it again; the index keeps the first 100 of a repository and the count of all. To have what a
            link names in the repository, put the files themselves there (or plug the place it leads to as a
            repository of its own), then reindex.

            Args:
                ctx (dict): cMeta context.
                arg1 (str | None): The repository: alias, UID or alias,UID (wildcards allowed); nothing: all.

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error (16: no such repository).
                    - **error** (str): Error message if `return > 0`.
                    - **links_left_out** (list): One entry per repository that holds such links: `repo`,
                      `repo_uid`, `repo_path`, `count`, `entries` (each: `path`, `what`, `to` - where it leads -,
                      and `category` for an entry among the artifacts of a category). A call with a scope
                      (clearance, hide_repos) gets the repositories it reads, without `to`.

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = ctx.get('control', {}).get('con', False)

        repos = None

        if arg1 is not None and str(arg1).strip() != '':
            r = self.cm.access({'category': ctx['category'], 'command': 'find', 'arg1': str(arg1).strip(), 'sort': False,
                                'base': True, 'con': False})
            if r['return']>0: return r

            repos = [a['cmeta_ref_parts']['artifact_uid'] for a in r['artifacts']]

        # (a server that was not restarted after the engine was upgraded runs this file on its older core)
        if getattr(self.cm.repos, 'links_left_out_in_index', None) is None:
            return {'return':1, 'error':'this process runs an engine core from before links were left out: restart it'}

        r = self.cm.repos.links_left_out_in_index(repos)
        if r['return']>0: return r

        links_left_out = r['links_left_out']

        # The scope of this call: the repositories it reads, and never where a link leads (a place outside them)
        if self.cm.repos.scoped:
            links_left_out = [dict(d, entries = [{k: v for k, v in e.items() if k != 'to'} for e in d['entries']])
                              for d in links_left_out if not self.cm.repos.repo_hidden(None, alias = d['repo'], uid = d['repo_uid'])]

        if con:
            if len(links_left_out) == 0:
                print ('No link that leaves its repository was left out of the index')

            for d in links_left_out:
                print (f'{d["repo"]} ({d["repo_path"]}): {d["count"]} entr{"y" if d["count"] == 1 else "ies"} left out - a link is not followed out of the repository it is in')

                for e in d['entries']:
                    print (f'  {e["path"]}')
                    print (f'    {e["what"]}' + (f' -> {e["to"]}' if e.get('to') else ''))

                if d['count'] > len(d['entries']):
                    print (f'  ... and {d["count"] - len(d["entries"])} more (the index keeps the first {len(d["entries"])})')

        return {'return':0, 'links_left_out':links_left_out}


    ###############################################################################################
    def duplicates_(
        self,
        ctx: dict,  # cMeta context.
        fix: bool = False,  # Settle them one by one, a question per UID (a person at a terminal: never with -q).
        remove_identical: bool = False,  # Move to the trash every left-out copy that is identical to the copy in the index - no question (scripts, -q).
        after_index: bool = False,  # What an index command does after it met them (cx --reindex uses it): the offer at a terminal, the error of the setting duplicate_uids "error".
    ):
        """
            The artifact UIDs that two folders carry. One UID names one artifact: the index holds the copy of the
            repository that comes first in repos.json and leaves the other folder out (see `cx repo reindex`). The
            list comes from the index alone; each pair of copies is compared file by file (identical, or what
            differs).

                cx repo duplicates                      # the list
                cx repo duplicates --fix                # one question per UID: a new UID for the copy left out
                                                        # (n), the copy left out to the trash (r), the copy in the
                                                        # index to the trash (k), skip (s), quit (q)
                cx repo duplicates --remove_identical   # every left-out copy identical to the one in the index
                                                        # goes to the trash - no question

            A copy "removed" is moved, never deleted: into the trash of this machine (the artifact
            cmeta-duplicate-uids-trash of the local repository), with a note of where it was. After each change the
            repositories concerned are indexed again.

            The setting duplicate_uids of the config default (or the environment variable CMETA_DUPLICATE_UIDS):
            "warn" (the default) - the copy in the index is used, every index run that meets such a UID says so;
            "error" - such an artifact cannot be used (a lookup of it fails) and an index command that met one ends
            with an error, until it is settled. Every other artifact works in both.

            A category is an artifact too: one that two repositories carry is listed here (category "category")
            and said by every index run. It is never refused: the copy of the repository that comes first is the
            one whose commands run, with either word of the setting. --fix asks about it (Enter skips it);
            --remove_identical leaves it where it is - a copy of a category is code that a repository may carry
            on purpose.

            Where a PROTECTED repository is concerned, the setting is not asked: the folder left out lies in a
            protected repository that this home knows as one by more than the word of its folder (this call
            holds its key, or this machine kept a pin of its key when it opened it), and the folder in the index
            does not lie in that repository. Such a pair answers to no lookup by its name alone until it is
            settled: a lookup that names it (the UID, the alias of either folder) is refused, a lookup of many
            leaves it out and says so; a caller that names the repository of the copy in the index means that
            copy, and is answered as the setting says. The list says of each copy what is known of its
            repository and, where this call opened the sealed list of a sealed-only one, whether that list names
            the artifact as it is. --fix offers every answer
            but the one that takes away, or gives another UID to, a copy that such a list names (Enter skips
            where a protected repository is involved); --remove_identical moves nothing of a pair with a copy in
            a protected repository.

            Args:
                ctx (dict): cMeta context.
                fix (bool): Settle them one by one, a question per UID (a person at a terminal: never with -q).
                remove_identical (bool): Move to the trash every left-out copy identical to the copy in the index.
                after_index (bool): What an index command does after it met them: the offer at a terminal, the
                    error of the setting duplicate_uids "error".

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error.
                    - **error** (str): Error message if `return > 0`.
                    - **duplicates** (list): One entry per left-out folder: `category`, `uid`, `alias`, `kept`,
                      `kept_repo`, `left_out`, `left_out_repo` and, from the comparison, `identical`,
                      `only_in_kept`, `only_in_left_out`, `changed`, `newest_kept`, `newest_left_out` (what is
                      there after --fix / --remove_identical); for each of `kept` and `left_out`:
                      `<side>_protected` (the folder lies in a protected repository of the home: the word of
                      that repository's folder), `<side>_known` ('key': this call holds its key; 'locked':
                      this machine opened a protected repository in the folder, which no longer says so and
                      stays locked; 'pin': this machine opened it before; 'unread': what the machine remembers
                      cannot be read; '': the folder's word alone), `<side>_vouched` (True / False where this call opened the
                      sealed list of a sealed-only repository: the list names the artifact as it is, or does
                      not; None where that cannot be asked) and `<side>_list` (why it cannot: 'none' - no
                      sealed-only repository, 'key' - the key is not held, 'gone' - no list that opens,
                      'locked' - a folder that stays locked, 'strange' - a folder that is not as registered,
                      'code' - a category); `concerned` (the
                      pair answers to no lookup by its name alone until it is settled).
                    - **settled** (list): What --fix / --remove_identical did (`uid`, `action`, `folder`, `to`).

            Raises:
                Exception: Propagated runtime errors, if any.
        """

        con = ctx.get('control', {}).get('con', False)

        if after_index:
            r = self._duplicates(compare=False)
            if r['return']>0: return r
            return self._after_index(ctx, r['duplicates'])

        if fix and remove_identical:
            return {'return':1, 'error':'--fix or --remove_identical: one of them'}

        if fix:
            if not self._interactive(ctx):
                return {'return':1, 'error':'cx repo duplicates --fix asks a question per UID: run it in a terminal, without -q '
                                            '(--remove_identical asks nothing and moves only the copies identical to the one in the index)'}
            return self._fix(ctx)

        r = self._duplicates(compare=True)
        if r['return']>0: return r

        duplicates = r['duplicates']
        settled = []

        if remove_identical:
            for d in duplicates:
                # (a copy of a category is never moved without a question: see the text above; a repository never)
                if not d.get('identical') or d['category'] in ('category', 'repo'):
                    continue

                # (never for a copy in a folder that is not the repository this home registered it as: what lies
                # there may be a copy that somebody put into the folder, and the left-out one the other
                # repository's own artifact; and never where one of the two lies in a protected repository:
                # which of the two stays is a person's to say - --fix)
                why = self._kept_in_a_strange_folder(d)
                if not why and (d.get('kept_protected') or d.get('left_out_protected')):
                    why = 'one of the two lies in a protected repository: "cx repo duplicates --fix" asks which one stays'
                if why:
                    settled.append({'uid': d['uid'], 'action': 'left where it is: ' + why, 'folder': d['left_out'], 'to': ''})
                    if con:
                        print (f'{d["left_out"]}: left where it is - {why}')
                    continue

                rr = self._to_trash(d['left_out'], d, con)
                if rr['return']>0: return rr

                settled.append({'uid': d['uid'], 'action': 'removed the left-out copy', 'folder': d['left_out'], 'to': rr['to']})

                rr = self._reindex_repo(d['left_out_repo_uid'])
                if rr['return']>0: return rr

            r = self._duplicates(compare=True)
            if r['return']>0: return r

            duplicates = r['duplicates']

            if con:
                moved = len([s for s in settled if s['to']])
                print (f'{moved} identical left-out cop{"y" if moved == 1 else "ies"} moved to the trash')

        if con:
            by_alias = len([d for d in duplicates if d.get('what') == 'alias'])

            if len(duplicates) == 0:
                print ('No artifact UID is in two folders')
            else:
                if len(duplicates) > by_alias:
                    print (f'{len(duplicates) - by_alias} folder(s) carry an artifact UID that another folder carries (one UID names one artifact)' +
                           (':' if by_alias == 0 else ','))
                if by_alias > 0:
                    print (f'{by_alias} registered repositor{"y carries" if by_alias == 1 else "ies carry"} an alias that another one has '
                           f'(an alias stands for one repository):')
                for i, d in enumerate(duplicates):
                    print ('')
                    print ('\n'.join(self._describe(d, f'{i + 1}.')))
                print ('')
                # (a repository is settled by hand, as its lines say: nothing here moves or renames one)
                if any(d['category'] not in ('category', 'repo') for d in duplicates):
                    print ('Settle them with "cx repo duplicates --fix" (a question per UID), or "cx repo duplicates --remove_identical" '
                           '(the left-out copies identical to the one in the index go to the trash)')
                elif any(d['category'] == 'category' for d in duplicates):
                    print ('Settle them with "cx repo duplicates --fix" (a question per UID), or leave them: a repository may carry '
                           'a copy of a category on purpose')

        return {'return':0, 'duplicates':duplicates, 'settled':settled}

    def _duplicates(self, compare=True):
        """The folders that carry a UID another folder carries, one entry per left-out folder (see `duplicates_`)."""
        r = self.cm.repos.duplicates_in_index()
        if r['return']>0: return r

        out = []

        for d in r['duplicates']:
            kept = d['kept']

            for x in d['left_out']:
                kept_parts, x_parts = kept.get('cmeta_ref_parts', {}), x.get('cmeta_ref_parts', {})

                if d['category'] == 'repo':
                    # A registered folder whose UID - or whose alias (`what`) - another registered repository has
                    # (Repos._settle_names): listed with the others; two whole repositories are not compared
                    out.append({'category': 'repo', 'uid': d['uid'], 'what': x.get('what', 'uid'),
                                'alias': kept_parts.get('artifact_alias', ''), 'left_out_alias': x_parts.get('artifact_alias', ''),
                                'kept': kept['path'], 'kept_repo': kept_parts.get('artifact_alias') or kept_parts.get('artifact_uid', ''),
                                'kept_repo_uid': kept_parts.get('artifact_uid', ''),
                                'left_out': x['path'], 'left_out_repo': x_parts.get('artifact_alias') or x_parts.get('artifact_uid', ''),
                                'left_out_repo_uid': x_parts.get('artifact_uid', '')})
                    continue

                entry = {'category': d['category'], 'uid': d['uid'],
                         'alias': kept_parts.get('artifact_alias', ''), 'left_out_alias': x_parts.get('artifact_alias', ''),
                         'kept': kept['path'], 'kept_repo': kept_parts.get('repo_alias') or kept_parts.get('repo_uid', ''),
                         'kept_repo_uid': kept_parts.get('repo_uid', ''),
                         'left_out': x['path'], 'left_out_repo': x_parts.get('repo_alias') or x_parts.get('repo_uid', ''),
                         'left_out_repo_uid': x_parts.get('repo_uid', '')}

                # (what is known of the repository that each copy lies in: cmeta/protected.py, said_of_copy)
                from cmeta import protected as _pr

                for side in ('kept', 'left_out'):
                    said = _pr.said_of_copy(entry[side], d['uid'], d['category'], self.cm.repos.machine_memory_reader)
                    for name in ('protected', 'known', 'vouched', 'list'):
                        entry[side + '_' + name] = said[name]

                entry['concerned'] = d['category'] != 'category' and self.cm.repos.pair_counts(entry['kept'], entry['left_out'])

                if compare:
                    entry.update(compare_copies(entry['kept'], entry['left_out']))

                out.append(entry)

        return {'return':0, 'duplicates':out}

    @staticmethod
    def _copy_said(d, side):
        """'' or the line that says what is known of the protected repository that one copy of a pair lies in."""
        if not d.get(side + '_protected'):
            return ''

        known, vouched, why = d.get(side + '_known'), d.get(side + '_vouched'), d.get(side + '_list')

        how = {'key': 'this call holds its key',
               'locked': 'this machine opened a protected repository in its folder, and the folder no longer says what the '
                         'machine remembers of it: it stays locked for every call (cx protection status says how it is put right)',
               'pin': 'this machine has opened it before (it keeps that it did), and this call does not hold its key',
               'unread': 'what this machine remembers of it cannot be read at this moment, and this call does not hold its key'}.get(
                   known, 'only its folder says so (a file named as a key file and a block in _cmr.yaml, which whoever writes '
                          'the folder writes): no key of this call opens it, and this machine keeps no pin of its key')

        if why == 'strange':
            how = ('the folder is not the repository that this home registered it as, and nothing of it is opened' +
                   {'pin': '; this machine has opened the repository that it registered there before',
                    'locked': '; this machine opened a protected repository there, and the folder stays locked'}.get(known, ''))

        more = {True: '; its sealed list names this artifact with its meta as it is',
                False: '; its sealed list does NOT name this artifact with its meta as it is'}.get(vouched, '')

        if vouched is None:
            more = {'none': '; it is not sealed-only, and has no sealed list',
                    'gone': '; it is sealed-only, and no sealed list of it opens for this call (none in the folder, or one '
                            'that does not open)'}.get(why, '')

        return f'   the copy {"in the index" if side == "kept" else "left out"} lies in a protected repository: {how}{more}'

    def _describe(self, d, head):
        """The lines that show one entry (see `duplicates_`)."""
        if d['category'] == 'repo':
            cmr = self.cm.cfg['repo_meta_desc']

            if d.get('what') == 'alias':
                return [f'{head} repo alias "{d["left_out_alias"]}" (two registered repositories are called so)',
                        f'   the name stands for: {d["kept"]}  (repository {d["kept_repo"]}, {d["kept_repo_uid"]})',
                        f'   under a stand-in:    {d["left_out"]}  (repo-{d["left_out_repo_uid"]}, found by its UID too)',
                        f'   a repository: give the second one an alias of its own in its {cmr}, then cx repo reindex "{d["left_out"]}"']

            return [f'{head} repo artifact {d["uid"]}' + (f' ("{d["alias"]}")' if d['alias'] else ''),
                    f'   in the index: {d["kept"]}',
                    f'   left out:     {d["left_out"]}',
                    f'   a repository: nothing of the folder left out is indexed (never an error, whatever the setting duplicate_uids). '
                    f'Give it a UID of its own in its {cmr}, then cx repo reindex "{d["left_out"]}" - or unplug it']

        names = d['alias'] if d['alias'] == d['left_out_alias'] or not d['left_out_alias'] else f'{d["alias"]} / {d["left_out_alias"]}'
        lines = [f'{head} {d["category"]} artifact {d["uid"]}' + (f' ("{names}")' if names else ''),
                 f'   in the index: {d["kept"]}  (repository {d["kept_repo"]})',
                 f'   left out:     {d["left_out"]}  (repository {d["left_out_repo"]})']

        if d['category'] == 'category':
            lines.append('   a category: the commands of the copy in the index are the ones that run (never refused, '
                         'whatever the setting duplicate_uids)')

        lines.extend(x for x in (self._copy_said(d, 'kept'), self._copy_said(d, 'left_out')) if x)

        if d.get('concerned'):
            lines.append('   a protected repository is concerned: the copy left out lies in one that this home knows, and the '
                         'copy in the index does not lie in it. Neither answers by its name alone until the two are settled - a '
                         'lookup that names the UID or the alias is refused, a lookup of many leaves them out (whatever the '
                         'setting duplicate_uids); a caller that names the repository of the copy in the index means that copy, '
                         'and is answered as the setting says')

        if 'identical' in d:
            if d['identical']:
                lines.append('   the two copies are identical')
            else:
                what = []
                if d['only_in_kept']: what.append(f'{len(d["only_in_kept"])} file(s) only in the copy in the index')
                if d['only_in_left_out']: what.append(f'{len(d["only_in_left_out"])} only in the copy left out')
                if d['changed']: what.append(f'{len(d["changed"])} changed')
                lines.append('   the copies differ: ' + ', '.join(what) +
                             f' (newest change: {d["newest_kept"] or "-"} in the index, {d["newest_left_out"] or "-"} left out)')

        return lines

    def _kept_in_a_strange_folder(self, d):
        """'' or why a pair of `duplicates` is not settled unasked: the copy in the index lies in a folder that is not
        the repository this home registered it as (cmeta/protected.py: the line `artifact:` of its _cmr.yaml names
        another UID now, or the home's list names the folder twice) - or that could not be read at this moment."""
        from cmeta import protected as _pr

        asked, own = getattr(_pr, 'not_as_registered_at', None), getattr(_pr, 'list_of', None)
        # (asked of the list of THIS home; a core that cannot say is taken as "could not be read": left alone)
        v = None if asked is None else asked(d['kept'], own(self.cm)) if own is not None else asked(d['kept'])

        if v is None:
            return 'whether the folder of the copy in the index is the repository this home registered it as could not be read at this moment'

        if v:
            return ('the copy in the index lies in a folder that is not the repository this home registered it as (the line '
                    '"artifact:" of its _cmr.yaml names another UID now, or the home\'s list names the folder twice): look '
                    'at that folder first - cx protection status, cx repo list')

        return ''

    def _fix(self, ctx):
        """--fix: a question per UID, the answer done at once, the repositories concerned indexed again (see `duplicates_`)."""
        settled, skipped, asked, stopped = [], [], set(), False

        while True:
            r = self._duplicates(compare=False)
            if r['return']>0: return r

            # (a repository is not settled here: nothing of this command moves or renames one - its lines in
            # "cx repo duplicates" say what to do)
            todo = [d for d in r['duplicates'] if d['category'] != 'repo' and (d['uid'], os.path.normcase(d['left_out'])) not in asked]
            if len(todo) == 0:
                if len(asked) == 0:
                    print ('No artifact UID is in two folders' if len(r['duplicates']) == 0 else
                           'Nothing to settle here: what remains are repositories ("cx repo duplicates" lists them and says what to do)')
                break

            d = todo[0]
            asked.add((d['uid'], os.path.normcase(d['left_out'])))
            d.update(compare_copies(d['kept'], d['left_out']))

            default = 'r' if d['identical'] else 'n'

            # A category: Enter skips it (a copy of a category is code that a repository may carry on purpose,
            # and a new UID would make two categories of one name)
            if d['category'] == 'category':
                default = 's'

            # (the copy in the index lies in a folder that is not as this home registered it: Enter skips it too)
            why = self._kept_in_a_strange_folder(d)
            if why:
                default = 's'

            # One thing is not offered: to take away, or to give another UID to, a copy that the sealed list of
            # its repository - opened by THIS call - names with its meta as it is (a holder of the key wrote it
            # there). Everything else is offered, and what is known of each copy is said above; where one of the
            # two lies in a protected repository, Enter skips
            offered = ['n', 'r', 'k', 's', 'q']
            if d.get('left_out_vouched') is True:
                offered = [x for x in offered if x not in ('n', 'r')]
            if d.get('kept_vouched') is True:
                offered = [x for x in offered if x != 'k']
            named = len(offered) < 5

            # Nor anything that writes into a folder that STAYS LOCKED on this machine, or takes something out of it:
            # nothing of such a folder is changed until it is put right (the other copy may still go)
            locked = [side for side in ('left_out', 'kept') if d.get(side + '_known') == 'locked']
            if 'left_out' in locked:
                offered = [x for x in offered if x not in ('n', 'r')]
            if 'kept' in locked:
                offered = [x for x in offered if x != 'k']
            involved = bool(d.get('kept_protected') or d.get('left_out_protected'))
            if involved or default not in offered:
                default = 's'

            print ('')
            print ('\n'.join(self._describe(d, f'{len(asked)}.')))
            if why:
                print (f'   NOTE: {why}')
            if named:
                print ('   NOTE: not offered here: to take away, or to give another UID to, the copy that the sealed list of its '
                       'repository names')
            if locked:
                print ('   NOTE: not offered here: to take away, or to give another UID to, the copy in the folder that stays '
                       'locked - nothing is written into that folder and nothing is taken out of it until it is put right '
                       '(cx protection status says how)')
            if involved:
                print ('   NOTE: one of the two lies in a protected repository: Enter skips. (cx repo unplug <repository> takes a '
                       'whole repository out of this home, with every folder of it.)')
            if 'n' in offered:
                print ('   n  give the copy left out a new UID: both stay, as two artifacts' +
                       (' (two categories of one name: an ambiguity at every use of the name)' if d['category'] == 'category' else ''))
            if 'r' in offered:
                print ('   r  move the copy left out to the trash of this machine')
            if 'k' in offered:
                print ('   k  keep the copy left out: the copy in the index goes to the trash')
            print ('   s  skip     q  quit')

            answer = ''
            while answer not in offered:
                answer = self._ask(f'Your choice [{default}]: ', default)

            if answer == 'q':
                stopped = True
                break

            if answer == 's':
                skipped.append(d['uid'])
                continue

            if answer == 'n':
                new, error = give_new_uid(d['left_out'], d['uid'], self.cm.cfg['meta_filename_base'])
                if error:
                    return {'return':1, 'error':error}

                print (f'   {d["left_out"]} is the artifact {new} now')
                settled.append({'uid': d['uid'], 'action': 'a new UID for the left-out copy', 'folder': d['left_out'], 'to': new})
                repo_uid = d['left_out_repo_uid']

            else:
                folder = d['left_out'] if answer == 'r' else d['kept']

                rr = self._to_trash(folder, d, True)
                if rr['return']>0: return rr

                settled.append({'uid': d['uid'], 'action': 'removed the left-out copy' if answer == 'r' else 'removed the copy in the index',
                                'folder': folder, 'to': rr['to']})
                repo_uid = d['left_out_repo_uid'] if answer == 'r' else d['kept_repo_uid']

            rr = self._reindex_repo(repo_uid)
            if rr['return']>0: return rr

        if len(asked) > 0:
            print ('')
            print (f'Settled: {len(settled)}, skipped: {len(skipped)}' +
                   (' (stopped: "cx repo duplicates --fix" goes on with the rest)' if stopped else ''))

        r = self._duplicates(compare=False)
        if r['return']>0: return r

        return {'return':0, 'duplicates':r['duplicates'], 'settled':settled, 'skipped':skipped}

    def _after_index(self, ctx, met):
        """
            What an index command (cx repo reindex / pull / plug, cx --reindex) does after it met folders left out of
            the index for their UID (`met`, the index's `duplicates`): at a terminal (not -q) the offer to settle them
            now; with the setting duplicate_uids "error" an error while they remain - the index is complete.
        """
        if not met:
            return {'return':0}

        con = ctx.get('control', {}).get('con', False)

        # (a registered folder left out for its UID is said by the index and listed, never offered and never an
        # error: a repository that somebody else pushes must not be able to stop the commands of this machine)
        met = [d for d in met if d['category'] != 'repo']
        if not met:
            return {'return':0}

        if con and self._interactive(ctx):
            print ('')
            if self._ask('Resolve them now (cx repo duplicates --fix)? [y/N] ', 'n') in ('y', 'yes'):
                r = self._fix(ctx)
                if r['return']>0: return r

        # (a category that two repositories carry is said and offered, never an error: see duplicates_)
        uid_in = self.cm.repos._uid_in_folder
        remaining = [d for d in met if d['category'] != 'category' and uid_in(d['left_out']) == d['uid'] and uid_in(d['kept']) == d['uid']]

        if remaining and self.cm.repos.duplicate_uids_mode() == 'error':
            return {'return':1, 'duplicates':remaining,
                    'error':f'{len(remaining)} folder(s) carry an artifact UID that another folder carries and the setting duplicate_uids '
                            f'is "error" - the index is complete and every other artifact works; settle them with "cx repo duplicates --fix"'}

        return {'return':0}

    def _interactive(self, ctx):
        """
            A person can answer here: not -q (a quiet run never answers a question), and a terminal - on Windows a
            real console (the NUL device says isatty too, and an agent's shell with "< NUL" would wait for nobody).
        """
        if ctx.get('control', {}).get('quiet', False):
            return False
        try:
            if not (sys.stdin and sys.stdin.isatty() and sys.stdout and sys.stdout.isatty()):
                return False
        except Exception:
            return False
        if os.name != 'nt':
            return True
        try:
            import ctypes
            import msvcrt
            handle = msvcrt.get_osfhandle(sys.stdin.fileno())
        except (AttributeError, OSError, ValueError):
            # a stand-in for the standard input (a test, an embedding): its own isatty answers
            return True
        mode = ctypes.c_ulong()
        return bool(ctypes.windll.kernel32.GetConsoleMode(ctypes.c_void_p(handle), ctypes.byref(mode)))

    def _ask(self, prompt, default):
        """One answer, lowercase; Enter = the default; the end of the input = quit."""
        try:
            answer = input(prompt).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print ('')
            return 'q'
        return answer or default

    def _to_trash(self, folder, d, con):
        """A copy of an artifact moved (renamed, on the same disk) into the trash of this machine, with a note of where it
        was: {'return': 0, 'to': <its folder in the trash>}; nothing changes when it cannot be moved."""
        trash, last = None, ''

        # The trash is the home's own (CMeta.own_artifact: in the home's own repository, never an artifact of that
        # name in another one - a repository can call itself "local"); an engine core from before that lookup
        # (this file loaded again by a server that was not restarted) asks as it did
        own = getattr(self.cm, 'own_artifact', None)

        for category in TRASH_CATEGORIES:
            if own is not None:
                r = own(category, TRASH_ALIAS, meta = {'name': TRASH_NAME, 'generator': dict(TRASH_GENERATOR)})
                path = r.get('path') or ''
            else:
                r = self.cm.access({'category': category, 'command': 'get', 'arg1': 'local:' + TRASH_ALIAS, 'con': False,
                                    'meta': {'name': TRASH_NAME, 'generator': dict(TRASH_GENERATOR)}})
                path = (r.get('artifact') or {}).get('path') or ''

            if r.get('return', 1) == 0 and os.path.isdir(path):
                trash = path
                break
            last = r.get('error', '')

        if trash is None:
            return {'return':1, 'error':f'no trash on this machine for the copy {folder} ({last}): nothing was moved'}

        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        target = os.path.join(trash, f'{stamp}-{d["category"]}-{os.path.basename(os.path.normpath(folder))}')
        n = 1
        while os.path.exists(target):
            n += 1
            target = os.path.join(trash, f'{stamp}-{d["category"]}-{os.path.basename(os.path.normpath(folder))}-{n}')

        try:
            os.rename(folder, target)
        except OSError as e:
            return {'return':1, 'error':f'{folder} could not be moved to the trash {trash} ({e}): nothing was moved - a program may '
                                        f'use it, or the trash is on another disk'}

        other = d['kept'] if os.path.normcase(folder) == os.path.normcase(d['left_out']) else d['left_out']
        with open(target + '.moved-from.txt', 'w', encoding='utf-8', newline='\n') as f:
            f.write(f'{folder}\n\nmoved here by "cx repo duplicates" on {datetime.now().isoformat(timespec="seconds")}: the {d["category"]} '
                    f'artifact {d["uid"]} was also in {other}\n')

        if con:
            print (f'   {folder} -> {target}')

        return {'return':0, 'to':target}

    def _with_what_opens_now(self, r, con = False):
        """The answer `r` of an index run of this command, after the protected repositories that open with a key of
        this machine by now - one that this command brought into the home, a folder that took its new name - were
        indexed again with their keys (protected.index_with_what_opens_now; nothing on a machine whose keys do not
        open by themselves, and nothing for a call whose keys were handed to it). What the second run left out is
        added to what the first one left out - and, where the first one did not leave it out (it held no key, read
        the clear files alone and met no second folder there), said as an index run says it (`con`: at a console)."""
        from cmeta import protected as _pr

        # (a server that was not restarted after the engine was upgraded runs this file on its older core)
        index_again = getattr(_pr, 'index_with_what_opens_now', None)

        again = index_again(self.cm) if index_again is not None else None

        if again is None:
            return r

        if again['return'] > 0:
            # (the first run is in the index, made without the keys of the repositories that open by now: said, with
            # the command that makes it again)
            return dict(again, error = f'{again.get("error")} (the index run before this one is in the index: it was made without the '
                                       f'keys of the protected repositories that open by now - "cx repo reindex <repository>" makes '
                                       f'it again with them)')

        mark_of = lambda d: repr(sorted(d.items())) if isinstance(d, dict) else repr(d)
        first = set(mark_of(d) for d in r.get('duplicates') or [])

        self.cm.repos.say_left_out([d for d in again.get('duplicates') or [] if mark_of(d) not in first], con = con)

        out = dict(r)

        for word in ('duplicates', 'not_indexed'):
            seen, both = set(), []

            for d in list(again.get(word) or []) + list(r.get(word) or []):
                mark = repr(sorted(d.items())) if isinstance(d, dict) else repr(d)

                if mark not in seen:
                    seen.add(mark)
                    both.append(d)

            out[word] = both

        return out

    def _reindex_repo(self, repo_uid):
        """The repository of that UID indexed again (incrementally), without a word: the duplicates it meets are in the index."""
        r = self.cm.repos.find_in_index('repo', self.cm.cfg['category_repo_uid'], artifact_uid=repo_uid, scope=False)
        if r['return']>0: return r

        paths = [a['path'] for a in r.get('artifacts', [])]
        if len(paths) == 0:
            return {'return':0}

        return self.cm.repos.index(clean=False, con=False, add_repo_paths=paths)

    ###############################################################################################
    def exchange(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Two copies of ONE repository, in two folders of this machine, give each other what each lacks - without
            git, and nothing is written over.

                cx repo exchange <repository> --with=<the folder of its other copy> --dry_run    # what would move
                cx repo exchange <repository> --with=<the folder of its other copy>              # both directions

            A file that one side lacks is copied to it. A file that differs is taken only where the lists of the two
            copies prove which version follows the other one; else it is a conflict, said and left as it is. Of a data
            file of a dated entry (ck/<day>/) both versions are kept then, on both sides: one at its path, the other one
            beside it (facts~<when it was written>-<12 digits of its content>.yaml). A file that went on one side is said
            and stays on the other. What is not known as plain data - the folder of a category, a file of code, settings
            of a tool or of the engine, lines that say what runs - is said and stays where it is.
            Links, names that not every system holds and names that differ in capitals alone are refused. What is
            replaced or removed is kept in this home first (the artifact cmeta-exchange-kept of its own repository).
            Each copy has its list (cx repo entries): make the first exchange right after the folder was copied.

            A protected repository travels sealed, its key is not needed; a sealed-only one moves without its key
            only where one side follows the other whole. Where the key opens (CMETA_PROTECTION_AUTO=yes, or keys
            that a program hands) also what both sides sealed is brought together, and what a sealed file says is
            looked at before it moves. Without the key it moves unseen (`not_looked_into`): to look before, run the same
            command with --dry_run where the key opens.

            Words:
                --with=<folder>     the other copy (its _cmr.yaml names the same UID)
                --dry_run           say it, write nothing
                --one_way=to|from   only towards the other copy, only from it
                --only=<pattern>    only these paths (a folder, or a pattern with *; several with commas)
                --take_code         what is not known as plain data moves too (after a look at it)
                --take_removals     a file that was removed on one side is removed on the other
                --bring_back        a file that was removed on one side is copied back to it
                --first             two copies of a sealed-only repository that never exchanged anything, and are
                                    both what they should be

            Args:
                params: Input parameters dictionary.

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error.
                    - **error** (str): Error message if `return > 0`. A conflict is no error: a program looks for
                      records of `left` whose `kind` is 'conflict'.
                    - **moved** (list): What moved (with dry_run: what would): `path`, `to` ('here' or 'there'),
                      `kind` ('new', 'newer', 'twice': the same content, sealed twice, 'both': one of two versions of a
                      dated file, 'told': _versions.yaml beside it, the values that somebody wrote over, 'back',
                      'remove'), `why`.
                    - **both** (list): The dated files that both sides changed, each once: `path`, `beside` (the path of
                      the second version), `stays` (whose version lies at the path: 'here' or 'there').
                    - **left** (list): What was said and left: the same, `kind` 'conflict', 'removed', 'code', 'refused',
                      'waits' (in clear in a protected repository), 'left' (not asked for, or it waits for another file).
                    - **failed** (list): What could not be moved, and why (the same command goes on with it): then
                      `return` is 1.
                    - **stopped** (str | None): Why the run ended before its end, with files moved (a full drive).
                    - **not_looked_into** (list): Sealed files that moved unseen, as the key does not open: they may
                      hold lines that say what runs.
                    - **first** (bool): The two lists know of no exchange of these copies before this one.
                    - **kept_in** (str | None): The folder with what was replaced or removed.
                    - **notes** (list), **odd_lines** (dict): What else a person should know; the lines of each list
                      that cannot be read.
                    - **here**, **there**, **uid**, **same**, **indexed**, **run**.

            Raises:
                Exception: Propagated runtime errors, if any.
        """
        from cmeta import exchange as ex
        from cmeta import protected as pr

        con = params['ctx'].get('control', {}).get('con', False)
        words = ('with', 'dry_run', 'one_way', 'only', 'take_code', 'take_removals', 'bring_back', 'first')

        root, uid, error = self._one_copy(params, words)
        if error is not None: return error

        other, one_way, only = params.get('with'), params.get('one_way'), params.get('only') or []

        if not isinstance(other, str) or not other.strip():
            return {'return':1, 'error':'--with=<folder>: the folder of the other copy of this repository, on this machine'}
        if not os.path.isdir(other):
            return {'return':1, 'error':f'--with: {"no folder" if os.path.lexists(other) else "there is nothing at"} {os.path.abspath(other)} - it names the folder '
                                        'of the other copy of this repository, on this machine'}
        if one_way not in (None, '', 'to', 'from'):
            return {'return':1, 'error':'--one_way=to (only towards the other copy) or --one_way=from (only from it)'}
        if params.get('take_removals') and params.get('bring_back'):
            return {'return':1, 'error':'--take_removals or --bring_back: one of them (--only=<pattern> says for which files)'}

        only = [x.strip() for x in only.split(',')] if isinstance(only, str) else [str(x) for x in only]

        # The key that the call holds (never asked for), and whether the key file of the other copy holds the same one
        row = pr.row_of(root)
        if row is not None and (row.get('gone') or row.get('strange')):
            return {'return':1, 'error':f'the protected repository in {root} stays locked on this machine ("cx protection status" says why): nothing is moved'}

        key = pr.key_of(row) if row is not None else None

        def same_key(folder):
            got = {}
            r = self.cm.access({'category':'protection', 'command':'open', 'arg1': os.path.join(folder, pr.KEY_FILE),
                                'unattended': True, 'into': got, 'con': False})
            if r['return']>0: return None
            try:
                return pr.key_in_file(got.pop('content', b'') or b'', uid) == key
            except pr.Refused:
                return False

        try:
            report = ex.exchange(root, other, uid=uid, key=key, same_key=same_key, dry_run=bool(params.get('dry_run')),
                                 one_way={'to': ex.THERE, 'from': ex.HERE}.get(one_way), only=[x for x in only if x],
                                 take_code=bool(params.get('take_code')), take_removals=bool(params.get('take_removals')),
                                 bring_back=bool(params.get('bring_back')), first=bool(params.get('first')), keep=self._exchange_keep)
        except (ex.Refused, pr.Refused, OSError) as e:
            return {'return':1, 'error':f'{e}'}

        report['indexed'] = False

        if not report['dry_run'] and (report['unfinished_before'] or any(x['to'] == ex.HERE for x in report['moved'])):
            pr.refresh()
            r = self.cm.access({'category': params['ctx']['category'], 'command': 'reindex', 'arg1': root, 'con': False})
            if r['return']>0:
                if con: self._say_exchange(report)
                return dict(report, **{'return':1, 'error':f'the files are there, and the repository was not indexed again ({r.get("error")}): cx repo reindex {root}'})
            report['indexed'], report['duplicates'] = True, r.get('duplicates') or []

        if con:
            self._say_exchange(report)

        if report['failed'] or report['stopped']:
            some = '; '.join(f'{x["path"]}: {x["why"]}' for x in report['failed'][:20])
            if len(report['failed']) > 20: some += f'; ... and {len(report["failed"]) - 20} more'
            error = (f'{some} - ' if some else '') + f'{len(report["failed"])} file(s) could not be moved'
            if report['stopped']:
                error = f'the run stopped ({report["stopped"]}) after {len(report["moved"])} file(s) were moved: {error}'
            return dict(report, **{'return':1, 'error':f'{error}: the same command goes on with it'})

        return dict(report, **{'return':0})

    def entries(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            The list of what a repository held: `.cmeta-entries.jsonl` in its folder, only ever added to - one line
            per version of a file (path, sha256, size, when and on which machine it was first seen), one for a file
            that went. "cx repo exchange" goes by it.

                cx repo entries <repository>            # bring it up to date (it is begun where there is none)
                cx repo entries <repository> --check    # what changed since, behind its back - nothing is written
                cx repo entries <repository> --anew     # the list of before goes to this home's keep, a new one is begun

            A list that is lost costs no file: a new one is begun with what lies there. Nothing is known of before
            then - a file that was removed on purpose comes back from the other copy, and one that differs is a
            conflict.

            Args:
                params: Input parameters dictionary.

            Returns:
                dict: A cMeta dictionary with the following keys:
                    - **return** (int): 0 if success, >0 if error.
                    - **error** (str): Error message if `return > 0`.
                    - **list** (str): The path of the list; **there** (bool): whether there is one.
                    - **files** (int): The files that lie there now.
                    - **new**, **changed**, **gone** (list): Paths, against the list as it was.
                    - **left_out** (list): What is not listed, and why.
                    - **odd_lines** (int): Lines of the list that cannot be read; **unfinished** (bool): an exchange
                      was cut; **of_clear_files** (int): lines from before the repository was protected.

            Raises:
                Exception: Propagated runtime errors, if any.
        """
        from cmeta import exchange as ex
        from cmeta import protected as pr

        con = params['ctx'].get('control', {}).get('con', False)

        root, uid, error = self._one_copy(params, ('check', 'anew'))
        if error is not None: return error

        check = bool(params.get('check'))
        if check and params.get('anew'):
            return {'return':1, 'error':'--check or --anew: one of them'}

        try:
            row = pr.row_of(root)
            r = ex.entries(root, check=check, anew=self._exchange_keep if params.get('anew') else None, key=pr.key_of(row) if row else None)
        except (ex.Refused, OSError) as e:
            return {'return':1, 'error':f'{e}'}

        if con:
            if check and not r['there']:
                print (f'No list yet: "cx repo entries" begins it ({r["list"]})')
            else:
                since = 'changed behind the list' if check else 'added to the list'
                for word in ('new', 'changed', 'gone'):
                    for path in r[word]:
                        print (f'  {word:<8}{path}')
                print (f'{r["files"]} file(s); {since}: {len(r["new"])} new, {len(r["changed"])} changed, {len(r["gone"])} gone ({r["list"]})')
            for x in r['left_out']:
                print (f'  not listed: {x["path"]} - {x["why"]}')
            if r['odd_lines']:
                print (f'cMeta warning: {r["odd_lines"]} line(s) of the list cannot be read: what they said is not known')
            if r['unfinished']:
                print ('cMeta warning: an exchange was cut before its end: the same command goes on with it')
            if r['of_clear_files']:
                print (f'cMeta warning: the list holds {r["of_clear_files"]} hash(es) of files from before the repository was protected - who '
                       f'can guess such a file can confirm it by its hash: "cx repo entries <repository> --anew" begins a new list')

        return dict(r, **{'return':0})

    def _one_copy(self, params, words):
        """The folder and the registered UID of the repository that `exchange` and `entries` are asked about: (root, UID,
        None), or (None, None, the error). For a shell, or a call with no scope: the two commands read and write a
        whole repository, and a folder that the caller names."""
        from cmeta import protected as pr

        def refused(why):
            return None, None, {'return':1, 'error':why}

        unknown = sorted(x for x in params if x not in words and x not in ('ctx', 'arg1') and not str(x).startswith('_'))
        if unknown:
            return refused(f'unknown: {", ".join(unknown)} (the words: {", ".join(words)})')

        why = self.cm.repos.managing_refused()
        if why: return refused(why)

        if self.cm.repos.given:
            return refused('done from a shell, or by a call without a scope')

        name = params.get('arg1')
        if not isinstance(name, str) or not name.strip():
            return refused('name the repository: its alias, UID or alias,UID')

        # (found with the lock set aside, as the commands of the category protection find it: a protected repository
        # whose key is not here is hidden from every reading, and is carried all the same)
        pr.home_of(self.cm)
        pr.suspend(True)
        try:
            r = self.cm.access({'category': params['ctx']['category'], 'command': 'find', 'arg1': name, 'con': False})
        finally:
            pr.suspend(False)
        if r['return']>0: return None, None, r

        found = r.get('artifacts') or []
        if len(found) != 1:
            return refused(f'"{name}" names {len(found)} repositories: name one by alias,UID')

        root = found[0]['path']
        if self.cm.repos._same_path(root, self.cm.repos._this_internal_repo_path() or ''):
            return refused('the engine\'s own repository comes with the engine')

        return root, str(found[0]['cmeta_ref_parts']['artifact_uid']).lower(), None

    def _exchange_keep(self):
        """The folder of this home that takes what an exchange replaces or removes: an artifact of the home's own repository,
        marked permanent - no clean-up of the cache and no delete takes it. A person empties it by hand."""
        from cmeta import exchange as ex

        for again in (False, True):
            r = self.cm.own_artifact(KEEP_CATEGORY, ex.KEEP_ALIAS, meta = {'name': KEEP_NAME, 'permanent': True, 'generator': dict(KEEP_GENERATOR)})
            if r['return'] == 0 and os.path.isdir(r['path']):
                return r['path']
            if r['return'] == 0 and not again:
                # (a person removed the whole folder: the index still names it)
                self.cm.access({'category': 'repo,f4f792ab40c7498f', 'command': 'reindex', 'arg1': (self.cm.repos.own_repo() or {}).get('path', ''), 'con': False})

        raise OSError(f'no place in this home for what is replaced or removed ({r.get("error", "")}): nothing was moved')

    def _say_exchange(self, report):
        """The report of an exchange at a console."""
        from cmeta import exchange as ex
        from cmeta import protected as pr

        dry = report['dry_run']
        print (f'here:  {report["here"]}')
        print (f'there: {report["there"]}')
        print ('')

        if report['unfinished_before']:
            print ('The exchange before this one was cut: this one goes on with it')
        if report['first']:
            print ('The first exchange that the lists of these two copies know of: what differs is a conflict (of a dated file both versions are kept), unless they prove which one is newer')

        words = {'new': '', 'newer': 'the newer version', 'twice': 'the same content, sealed twice', 'both': 'both versions are kept',
                 'told': 'which values somebody wrote over', 'back': 'brought back', 'remove': 'removed'}
        for x in report['moved']:
            arrow = {'here': '<-', 'there': '->'}[x['to']]
            print (f'  {arrow} {x["path"]}' + (f'  ({words[x["kind"]]})' if words[x['kind']] else ''))

        if report['both']:
            print ('')
            print (f'BOTH VERSIONS {"WOULD BE" if dry else "ARE"} KEPT - dated files that both sides changed: {len(report["both"])} ({ex.WHAT_DIFFERS})')
            for x in report['both']:
                print (f'  {x["path"]} (as it was {x["stays"]}), and beside it {x["beside"].rpartition("/")[2]}')

        kinds = (('conflict', 'CONFLICT - left as it is on both sides'), ('removed', 'REMOVED ON ONE SIDE - stays (--take_removals, --bring_back)'),
                 ('code', 'CODE, OR NOT KNOWN AS PLAIN DATA - not taken (--take_code, after a look at it)'), ('refused', 'REFUSED'),
                 ('waits', 'WAITS IN CLEAR - not carried'), ('left', 'NOT MOVED THIS TIME'))
        for kind, title in kinds:
            some = [x for x in report['left'] if x['kind'] == kind]
            if some:
                print ('')
                print (f'{title}: {len(some)}')
                for x in some:
                    print (f'  {x["path"]}' + (f' - {x["why"]}' if x.get('why') else ''))
                if kind == 'conflict':
                    print (f'  To settle one: {ex.TO_SETTLE}')
                    if any(x['path'].endswith(pr.SUFFIX) for x in some):
                        print (f'  Of {ex.SEALED_TOO}')

        if report['not_looked_into']:
            some = report['not_looked_into']
            print ('')
            print (f'SEALED, NOT LOOKED INTO - {"would move" if dry else "moved"} unseen, and may hold lines that say what runs: {len(some)}')
            for path in some[:10]:
                print (f'  {path}')
            if len(some) > 10:
                print (f'  ... and {len(some) - 10} more (all of them: -j)')
            print ('  To look before anything moves: the same command with --dry_run where the key opens')

        if report['failed']:
            print ('')
            print (f'FAILED - the same command goes on with them: {len(report["failed"])}')
            for x in report['failed']:
                print (f'  {x["path"]} ({x["to"]}) - {x["why"]}')

        to = {side: len([x for x in report['moved'] if x['to'] == side]) for side in ('here', 'there')}
        print ('')
        print (f'{"Would move" if dry else "Moved"}: {to["there"]} there, {to["here"]} here; {report["same"]} the same')
        if report['kept_in']:
            print (f'What was replaced or removed is kept in {report["kept_in"]}')
        for note in report['notes']:
            print (f'cMeta warning: {note}')
        for side in ('here', 'there'):
            if report['odd_lines'][side]:
                print (f'cMeta warning: {report["odd_lines"][side]} line(s) of the list of the copy in {report[side]} cannot be read: what they said is not known')
        if report.get('duplicates'):
            print (f'cMeta warning: {len(report["duplicates"])} folder(s) carry a UID that another folder of this home carries: cx repo duplicates')
        if to['there'] and not dry:
            print ('The home that uses the other copy indexes it again: cx repo reindex <repository>')

    ###############################################################################################
    def scope(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            What the scope of a call means for every repository: its sensitivity label, and whether a call with
            this clearance and these named grants reads it and writes into it - cx repo scope --clearance=general
            --allow_repos=... --write_repos=... shows what a person with such a record gets; without the keys:
            the labels of the repositories. It names every repository - a server shows it to administrators.

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: {'return': 0, 'repos': [...]} - one record per repository (Repos.scope_table).
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        ctx = params['ctx']
        con = ctx.get('control',{}).get('con', False)

        repos = self.cm.repos
        rows = repos.scope_table()

        if con:
            words = {'open': '', 'clearance': 'within the clearance', 'granted': 'above the clearance, granted by name',
                     'label': 'above the clearance', 'denied': 'hidden by name'}
            sources = {'label': '', 'secrets': ' (secrets)', 'local': ' (this machine)', 'engine': ' (the engine)',
                       'default': ' (no label)'}

            table = [('REPOSITORY', 'SENSITIVITY', 'READ', 'WRITE', '')]
            for row in rows:
                table.append((str(row['alias'] or row['uid']), row['sensitivity'] + sources.get(row['from'], ''),
                              'yes' if row['read'] else '-', 'yes' if row['write'] else '-', words.get(row['why'], '')))

            widths = [max(len(line[i]) for line in table) for i in range(4)]
            for line in table:
                print (('  '.join(line[i].ljust(widths[i]) for i in range(4)) + ('  ' + line[4] if line[4] else '')).rstrip())

            if not repos.scoped and not repos.write_scoped:
                print ('')
                print ('No scope: every repository is read and written, as from a shell (add --clearance=..., '
                       '--allow_repos=..., --write_repos=... to see what such a call gets).')

        return {'return':0, 'repos': rows}

    ###############################################################################################
    def space(
        self,
        params,  # Input parameters dictionary.
    ):
        """
            Get space of a give repo
            @self.find

            Args:
                params: Input parameters dictionary.
            Returns:
                dict: Operation result.
            Raises:
                Exception: Propagated runtime errors, if any.
        """

        ctx = params['ctx']
        con = ctx.get('control',{}).get('con', False)

        # Check if some repos exists
        p = self._prepare_input_from_ctx(ctx, base = True)

        p['command'] = 'find'
        p['con'] = False

        if 'arg1' in params:
            p['arg1'] = params['arg1']

        result = self.cm.access(p)
        if result['return']>0: return result

        artifacts = result['artifacts']

        if len(artifacts)>0 and con:
            print ('Free disk space for cMeta repositories:')
            print ('')

        for artifact in artifacts:
            repo_path = artifact['path']

            if os.path.isdir(repo_path):
                cmeta_ref_parts = artifact['cmeta_ref_parts']

                repo_alias = cmeta_ref_parts['artifact_alias']

                r = self.cm.utils.sys.get_disk_space(path=repo_path, nice=True, unit='GB')
                if r['return']>0: return r

                artifact['space_info'] = r

                nice_free = r['nice_free']

                if con:
                    x = f'{repo_alias} ({repo_path}): {nice_free}'
                    print (x)


        return result
