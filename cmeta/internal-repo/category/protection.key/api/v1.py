"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

protection.key - the keys of protected files, kept as artifacts (README.md). The second piece (2026-12-02).

    cx protection.key person <alias>                           a person's key: a public half and a private half
    cx protection.key team <alias> --holders+=<person key>     a team's key, kept once per holder, sealed for that holder
    cx protection.key team <team key> --public                 the public half of a team's key: what files are sealed FOR
    cx protection.key team <alias> --public=<half>             a team whose key is elsewhere: its public half alone
    cx protection.key give <team key> <person key>             one more holder (asks the key of someone who holds it)
    cx protection.key take <team key> <person key>             a holder's copy removed
    cx protection.key open <key>                               does it open here? The key itself is never shown
    cx protection.key status [<key>]                           what a key is, who holds it, which person I am here
    cx protection.key identity [<person key>]                  say which person's key is mine on this machine
    cx protection.key lock_for [<key>] [--unset]               the key a file is locked FOR when no key is named
    cx protection.key selftest                                 the checks, with throwaway keys in a throwaway cMeta home

    cx protection encode <file> --key=<team key>               a file sealed with a team's key
    cx protection decode <sealed file> --key=<team key>        and opened by whoever holds a copy of it
    cx protection encode <file> --for=<a person's or a team's key>   a file sealed FOR a key: no secret is needed
    cx protection decode <sealed file>                         and opened by the person I am, with that key

A PERSON'S KEY is a pair of halves. The public half is in the artifact's _desc.yaml and is no secret: anyone seals
something FOR that person with it. The private half opens what was sealed for them. It is a file of the artifact:
sealed by a passphrase at the cost of a typed password (3 passes over 256 MB), or - with --no_passphrase - a plain
file for a machine of one's own, as an ssh key without a passphrase is. A machine may keep only the public half of a
person (--public): enough to give that person a key.

A TEAM'S KEY is a generated key, the kind `cx protection newkey` makes. It is written nowhere in clear: the artifact
keeps its fingerprint and, under copies/, one copy per holder, sealed for that holder's public half (91 bytes).
Making a team's key and giving it to more people need public halves only; opening it needs one holder's private
half. A team's key has a public half too, worked out from the key (the category protection: team_pair) and written
into the artifact's _desc.yaml: anyone seals a file FOR the team with it - an import, a machine that holds no key -
and only who holds the team's key opens it. A machine may keep only the public half of a team (--public=<half>).

WHO I AM: a command that opens a team's key is told which person's key opens it: --identity=<person key>, else the
variable CMETA_PROTECTION_IDENTITY, else the key protection_identity of the default config. Nothing is guessed: with
none of them the command stops and lists the person's keys whose private half is on this machine.

THE KEY TO LOCK FOR (2026-12-14): a person's or a team's key that a file is sealed FOR when no key is named (cx
protection encode <file>, the task lock-file of cMeta AOps), apart from who I am - say a team's key held by my own
key and a recovery key. The key protection_lock_for of the default config, written as alias,UID by `cx
protection.key lock_for <key>` and found again by its UID. Without it, such a file is sealed for who I am, as before.

THE PASSPHRASE of a person's key: --passphrase_file=<file> (its first line), else the variable
CMETA_PROTECTION_PASSPHRASE (--passphrase_env=<NAME> names another one), else asked at the console and not shown.
Never a word of the command line. Typed at the console it is asked again when it does not open the key: --repeat
times in all, 3 by default (2026-12-15). A key whose passphrase was typed with the letter à on Windows before then
(à and the key after it were left out) opens with what is typed today, with a warning.

A KEY NEVER LEAVES IN AN ANSWER. `open` says that a key opens and gives its fingerprint. Code of the same process
that needs the key hands over a dictionary (into = {}) and finds the key in it; what a command answers can be
printed, logged or sent anywhere.
"""

import base64
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time

from cmeta.category import InitCategory

CATEGORY = 'protection.key,26da69567c10456c'
PROTECTION = 'protection,f879b85c86694178'
CATEGORIES = 'category,dd9ea50e7f76467f'

IDENTITY_ENV = 'CMETA_PROTECTION_IDENTITY'
IDENTITY_KEY = 'protection_identity'             # of the default config
LOCK_FOR_KEY = 'protection_lock_for'             # of the default config: the key a file is sealed FOR when no key is named
PASSPHRASE_ENV = 'CMETA_PROTECTION_PASSPHRASE'
PASSPHRASE_MIN = 8                               # characters of a new passphrase, at least
REPEAT = 3                                       # tries of a passphrase typed at the console (--repeat)

PERSON, TEAM = 'person', 'team'
SEALED, PLAIN = 'passphrase', 'none'             # how the private half of a person's key is kept
PLAIN_FILE = 'private.open'
SEALED_FILE = 'private.locked'                   # not the extension of sealed files: that one says "by a generated key"


############################################################################################################
# small helpers

def _err(text, code = 1):
    return {'return': code, 'error': text}


def _control(ctx):
    return (ctx or {}).get('control') or {}


def _tries(repeat):
    """How many times a passphrase typed at the console is asked (--repeat): (n, None) or (None, the error)."""
    if repeat is None or repeat == '':
        return REPEAT, None
    try:
        n = int(str(repeat).strip())
    except ValueError:
        n = 0
    if n < 1:
        return None, _err('--repeat takes how many times a passphrase typed at the console is asked: 1 or more (not %s)' % repeat)
    return n, None


def _read_yaml(path):
    import yaml
    try:
        with open(path, 'r', encoding = 'utf-8') as f:
            return yaml.safe_load(f) or {}
    except (OSError, ValueError):
        return {}


def _today():
    return time.strftime('%Y%m%d')


def _b64(data):
    return base64.b64encode(data).decode()


def _unb64(text):
    try:
        return base64.b64decode(str(text or '').strip().encode(), validate = True)
    except (ValueError, TypeError):
        return b''


def public_fingerprint(public):
    """What is said of a public half in a list: 12 characters of its SHA-256."""
    return hashlib.sha256(public).hexdigest()[:12]


def _put(path, data):
    """A small file of a key: written beside its place, readable by its owner only (on Windows: with the rights of
    its folder), then put in place at once."""
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok = True)
    fd, tmp = tempfile.mkstemp(dir = folder, prefix = '.new-')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _first_line(path):
    with open(path, 'r', encoding = 'utf-8') as f:
        return f.readline().rstrip('\r\n')


def _inside(folder, name):
    """A file of an artifact by the name its description gives: never outside the artifact's folder (no path from
    the root, no drive, no step up) - a description that was changed must not make a command read or delete a file
    somewhere else."""
    text = str(name or '').replace('\\', '/')
    parts = text.split('/')
    if not text or ':' in text or '' in parts or '.' in parts or '..' in parts:
        return None
    return os.path.join(folder, *parts)


############################################################################################################
class Category(InitCategory):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    ########################################################################################################
    # the category protection (the form of a sealed file, libsodium), and this category's artifacts

    def _protection(self):
        """The code of the category protection, loaded as the engine loads it: (module, None) or (None, the error)."""
        r = self.cm.access({'category': CATEGORIES, 'command': 'find', 'arg1': PROTECTION, 'con': False})
        found = r.get('artifacts') or [] if r['return'] == 0 else []
        if len(found) != 1:
            return None, _err('the category protection is not found in this cMeta: keys have nothing to seal with')

        # with the words the engine's own call uses (core.py), so that the one entry of its cache serves both
        r = self.cm.utils.sys.load_module(os.path.join(found[0]['path'], 'api', 'v1.py'), self.cm.module_cache,
                                          init_class = 'Category', cmeta = self.cm, suffix = PROTECTION.split(',')[1],
                                          self_meta = found[0]['cmeta'])
        if r['return'] > 0:
            return None, r
        return r['cache']['python_module'], None

    def _sodium(self, ctx):
        """(the code of protection, a libsodium, None), or (None, None, the error): without a libsodium, the ways to
        get one are printed as `cx protection check` prints them."""
        P, e = self._protection()
        if e:
            return None, None, e
        try:
            return P, P.provider(), None
        except P.Refused as x:
            return None, None, _err('%s' % x)
        except ImportError:
            r = self.cm.access({'category': PROTECTION, 'command': 'check', 'con': _control(ctx).get('con', False)})
            return None, None, _err(r.get('error') or 'protected files need libsodium and this Python reaches none')

    def _name(self, alias, uid):
        return '%s,%s' % (alias, uid) if alias else uid

    def _find(self, name, kind = None):
        """One key by its name (alias, UID or alias,UID; a repository in front as everywhere): (key, None) or
        (None, the error). A key is {path, alias, uid, name, kind, desc}."""
        if not name:
            return None, _err('which key? Its alias, its UID or alias,UID')

        r = self.cm.access({'category': CATEGORY, 'command': 'find', 'arg1': name, 'con': False})
        if r['return'] > 0 and r['return'] != 16:
            return None, r

        found = (r.get('artifacts') or []) if r['return'] == 0 else []
        if not found:
            return None, _err('no key "%s" is here (cx protection.key status lists the keys of this machine)' % name, 16)
        if len(found) > 1:
            names = sorted(self._name(a['cmeta_ref_parts'].get('artifact_alias'), a['cmeta_ref_parts']['artifact_uid']) for a in found)
            return None, _err('"%s" names %d keys (%s): say which by alias,UID' % (name, len(found), '; '.join(names)))

        parts = found[0]['cmeta_ref_parts']
        key = {'path': found[0]['path'], 'alias': parts.get('artifact_alias') or '', 'uid': parts['artifact_uid'],
               'desc': self._desc(found[0]['path'])}
        key['name'] = self._name(key['alias'], key['uid'])
        key['kind'] = key['desc'].get('kind')

        if key['kind'] not in (PERSON, TEAM):
            return None, _err('%s is not a finished key: its _desc.yaml names no kind (person or team)' % key['name'])
        if kind and key['kind'] != kind:
            return None, _err('%s is a %s\'s key; a %s\'s key is needed here' % (key['name'], key['kind'], kind))
        return key, None

    def _all(self):
        """Every key of this machine, by name: [key]."""
        r = self.cm.access({'category': CATEGORY, 'command': 'find', 'arg1': '*', 'con': False})
        keys = []
        for a in (r.get('artifacts') or []) if r['return'] == 0 else []:
            parts = a['cmeta_ref_parts']
            desc = self._desc(a['path'])
            alias = parts.get('artifact_alias') or ''
            keys.append({'path': a['path'], 'alias': alias, 'uid': parts['artifact_uid'], 'desc': desc,
                         'name': self._name(alias, parts['artifact_uid']), 'kind': desc.get('kind')})
        return sorted(keys, key = lambda k: (str(k['kind']), k['name']))

    def _stays(self, path):
        """Whether a file of a key stays in the key's repository: a link is not followed out of the repository it is
        in (Repos.stays_in_repo; an engine core from before that wall has no say)."""
        stays = getattr(self.cm.repos, 'stays_in_repo', None)
        return stays is None or stays(path)

    def _desc(self, path):
        """The _desc.yaml of a key's folder: {} when there is none - and when it is reached through a link that
        leaves the key's repository (another place's file is not this key)."""
        desc_file = os.path.join(path, '_desc.yaml')
        return _read_yaml(desc_file) if self._stays(desc_file) else {}

    def _save(self, key):
        desc_file = os.path.join(key['path'], '_desc.yaml')
        if not self._stays(desc_file):
            return _err('%s: its _desc.yaml is reached through a link that leaves its repository - a link is not '
                        'followed out of the repository it is in; nothing was written' % key['name'])
        r = self.cm.utils.files.safe_write_file(desc_file, key['desc'], sort_keys = False)
        return r if r['return'] > 0 else None

    def _public(self, person):
        """The public half of a person's key: (32 bytes, None) or (None, the error)."""
        public = _unb64(person['desc'].get('public'))
        if len(public) != 32:
            return None, _err('%s has no public half in its _desc.yaml (32 bytes as base64)' % person['name'])
        return public, None

    def _private_state(self, person):
        """How the private half of a person's key is on this machine: (words, the file or None)."""
        desc = person['desc']
        path = _inside(person['path'], desc.get('private'))
        if not path:
            return 'not on this machine (the public half only)', None
        if not os.path.isfile(path):
            return 'named by the description but its file is not there', None
        how = desc.get('private_sealed')
        if how == SEALED:
            return 'sealed by a passphrase', path
        if how == PLAIN:
            return 'a plain file (no passphrase)', path
        return 'kept in a way this code does not know (%s)' % how, None

    def _repository_of(self, path):
        """(the folder of the repository that holds this path or '', None) - or (None, the error) when the
        repositories cannot be listed: a key in clear is not written where nobody can say what copies it."""
        r = self.cm.access({'category': 'repo,%s' % self.cm.cfg['category_repo_uid'], 'command': 'find', 'con': False})
        if r['return'] > 0:
            return None, _err('the repositories of this cMeta home were not listed (%s): nothing was made' % r.get('error', ''))
        me = os.path.normcase(os.path.realpath(path))
        for a in r.get('artifacts') or []:
            if not a.get('path'):
                continue
            folder = os.path.normcase(os.path.realpath(a['path']))
            try:
                if os.path.commonpath([me, folder]) == folder:
                    return a['path'], None
            except ValueError:                       # another drive: not inside
                continue
        return '', None

    def _holder(self, team, person):
        """The entry of a person's key among a team key's holders, or None."""
        for h in team['desc'].get('holders') or []:
            if self.cm.utils.names.split_cmeta_name(h.get('key'))[1] == person['uid']:
                return h
        return None

    ########################################################################################################
    # who I am, the passphrase, the private half

    def _asking(self, ctx, ask = False):
        """Whether a passphrase may be asked at the console: the caller says so, or this is a person's own command."""
        control = _control(ctx)
        return bool(ask) or bool(control.get('con') and not control.get('quiet') and self.cm.utils.sys.console_input())

    def _config_value(self, name):
        """A key of the default config of this cMeta home, as a text ('' when it is not set)."""
        r = self.cm.access({'category': 'config,%s' % self.cm.cfg['category_config_uid'], 'command': 'read',
                            'arg1': self.cm.cfg['default_config_name'], 'con': False})
        if r['return'] > 0:
            return ''
        return str((r.get('config_cmeta') or {}).get(name) or '').strip()

    def _config_identity(self):
        return self._config_value(IDENTITY_KEY)

    def _lock_for_name(self):
        """(the key a file is sealed FOR when no key is named, where that is said) - ('', '') when nothing says it.
        Only the default config says it: --for on a command names a key, --identity says who I am."""
        name = self._config_value(LOCK_FOR_KEY)
        return (name, 'the key %s of the default config' % LOCK_FOR_KEY) if name else ('', '')

    def _lock_for(self):
        """The key to lock for, as it is said and as it is today: (what is said, where, the key or None, the error
        or None). Found by its UID when it is said as alias,UID: a key renamed since is the same key, and another
        key that took its old alias is not. ('', '', None, None) when nothing says it."""
        said, where = self._lock_for_name()
        if not said:
            return '', '', None, None
        key, e = self._find(said)
        return said, where, key, e

    def _identity_name(self, identity = None):
        """(the person's key that says who I am, where that was said) - ('', '') when nothing says it."""
        if identity:
            return str(identity).strip(), '--identity'
        name = (os.environ.get(IDENTITY_ENV) or '').strip()
        if name:
            return name, 'the variable %s' % IDENTITY_ENV
        name = self._config_identity()
        if name:
            return name, 'the key %s of the default config' % IDENTITY_KEY
        return '', ''

    def _identity(self, identity = None):
        """The person's key that opens things here: (key, None) or (None, the error with what to do)."""
        name, where = self._identity_name(identity)
        if not name:
            mine = [k['name'] for k in self._all() if k['kind'] == PERSON and self._private_state(k)[1]]
            return None, _err('which person\'s key opens it? --identity=<person key>, or the variable %s, or '
                              '"cx config set default --meta.%s=<person key>". %s'
                              % (IDENTITY_ENV, IDENTITY_KEY,
                                 ('With a private half on this machine: ' + '; '.join(mine)) if mine else
                                 'No person\'s key with a private half is on this machine: cx protection.key person <alias> makes one.'))
        me, e = self._find(name, PERSON)
        if e:
            return None, _err('%s (the identity from %s)' % (e['error'], where), e['return'])
        me['said_by'] = where
        return me, None

    def _passphrase(self, ctx, passphrase_file, passphrase_env, ask, whose, new = False, said = None, tries = 1):
        """A passphrase: (text, None) or (None, the error). Its file, else the variable, else asked at the console
        (twice for a new one; a new one refused there - the two differ, too short - is asked again, `tries` times
        in all). Never the command line. `said` (a dict) gets console: True when it was typed at the console."""
        text, where = None, ''

        if passphrase_file:
            try:
                text, where = _first_line(passphrase_file), 'the file %s' % passphrase_file
            except (OSError, ValueError) as e:
                return None, _err('the passphrase file is not read: %s' % e)
        else:
            name = passphrase_env or PASSPHRASE_ENV
            text, where = os.environ.get(name) or None, 'the variable %s' % name
            if text is None and passphrase_env:
                return None, _err('the variable %s is not set (or empty)' % name)

        if text is None:
            if not self._asking(ctx, ask):
                return None, _err('the passphrase of %s is needed: --passphrase_file=<file>, or the variable %s' % (whose, PASSPHRASE_ENV))
            hidden = self.cm.utils.sys.read_hidden
            where = 'the console'
            if isinstance(said, dict):
                said['console'] = True
            tries = max(1, int(tries or 1))
            for n in range(1, tries + 1):
                try:
                    text = hidden('%s of %s: ' % ('A new passphrase' if new else 'Passphrase', whose))
                    if new and hidden('Once more: ') != text:
                        e = _err('the two passphrases differ: nothing was made')
                    else:
                        text, e = self._fits(text, where, new)
                except (KeyboardInterrupt, EOFError):
                    return None, _err('no passphrase was typed')
                if not e:
                    return text, None
                if n == tries:
                    return None, e
                print('cMeta warning: %s - type it again (try %d of %d)' % (e['error'].replace(': nothing was made', ''), n + 1, tries))

        return self._fits(text, where, new)

    def _fits(self, text, where, new):
        """A passphrase that may be used: (text, None) or (None, why not)."""
        if not text:
            return None, _err('the passphrase from %s is empty' % where)
        if new and not text.strip():
            # opening is not refused: a key made before this check may have such a passphrase, and must still open
            return None, _err('a new passphrase of spaces alone protects nothing (the one from %s): nothing was made' % where)
        if new and len(text) < PASSPHRASE_MIN:
            return None, _err('a new passphrase has %d characters at least (the one from %s has %d)' % (PASSPHRASE_MIN, where, len(text)))
        return text, None

    def _unseal(self, P, raw, phrase, sodium):
        """The private half opened by a passphrase: (bytes, False), (bytes, True) when it opened only with the passphrase
        as cMeta 0.43 until 2026-12-15 kept a typed à on Windows (left out with the key after it), or (None, False)."""
        try:
            return P.unseal(raw, phrase, sodium = sodium), False
        except P.Refused:
            pass
        before = getattr(self.cm.utils.sys, 'hidden_as_before', None)
        old = before(phrase) if before else None
        if old:
            try:
                return P.unseal(raw, old, sodium = sodium), True
            except P.Refused:
                pass
        return None, False

    def _private(self, ctx, P, sodium, person, passphrase_file = None, passphrase_env = None, ask = False, repeat = None):
        """The private half of a person's key that is on this machine: (32 bytes, None) or (None, the error). A
        passphrase typed at the console is asked again when it does not open it (`repeat` times in all, 3 by
        default); one from a file or a variable is tried once."""
        public, e = self._public(person)
        if e:
            return None, e

        words, path = self._private_state(person)
        if not path:
            return None, _err('the private half of %s is %s' % (person['name'], words))

        with open(path, 'rb') as f:
            raw = f.read()

        if person['desc'].get('private_sealed') == PLAIN:
            private = _unb64(raw.decode('ascii', 'replace'))
        else:
            tries, e = _tries(repeat)
            if e:
                return None, e
            for n in range(1, tries + 1):
                said = {}
                phrase, e = self._passphrase(ctx, passphrase_file, passphrase_env, ask, person['name'], said = said)
                if e:
                    return None, e
                private, old = self._unseal(P, raw, phrase, sodium)
                if private is not None:
                    if old and not _control(ctx).get('quiet'):
                        print('cMeta warning: %s opened with its passphrase as cMeta kept it on Windows before 2026-12-15: '
                              'every letter \u00e0 left out with the key typed after it. It goes on opening so, with what you '
                              'type; a key made today keeps every letter.' % person['name'])
                    break
                if not said.get('console'):
                    return None, _err('the private half of %s does not open: a wrong passphrase, or its file was changed' % person['name'])
                if n == tries:
                    return None, _err('the private half of %s does not open%s: a wrong passphrase, or its file was changed'
                                      % (person['name'], ' (%d tries)' % tries if tries > 1 else ''))
                print('cMeta warning: this passphrase does not open %s - try %d of %d' % (person['name'], n + 1, tries))

        try:
            fits = len(private) == 32 and sodium.box_public(private) == public
        except P.Refused:
            fits = False
        if not fits:
            return None, _err('the private half of %s is not the other half of the public one in its _desc.yaml' % person['name'])
        return private, None

    def _team_key(self, ctx, P, sodium, team, identity = None, passphrase_file = None, passphrase_env = None, ask = False, private = None,
                  repeat = None):
        """A team's key opened by the person I am: (the key, my person's key, None) or (None, None, the error)."""
        me, e = self._identity(identity)
        if e:
            return None, None, e

        mine = self._holder(team, me)
        if not mine and not team['desc'].get('fingerprint') and not team['desc'].get('holders'):
            return None, None, _err('%s holds no copy of %s: only the public half of that team is kept on this machine - files are '
                                    'sealed FOR it here (cx protection encode <file> --for="%s"), and opened where the team\'s key is'
                                    % (me['name'], team['name'], team['name']))
        if not mine:
            return None, None, _err('%s holds no copy of %s: someone who holds it gives one (cx protection.key give "%s" "%s")'
                                    % (me['name'], team['name'], team['name'], me['name']))

        path = _inside(team['path'], mine.get('copy'))
        if not path or not os.path.isfile(path):
            return None, None, _err('the copy of %s kept for %s is not in its place (%s)' % (team['name'], me['name'], mine.get('copy')))
        with open(path, 'rb') as f:
            box = f.read()

        public, e = self._public(me)
        if e:
            return None, None, e

        if private is not None:                               # a private half opened before, by the same process
            try:
                if len(private) != 32 or sodium.box_public(private) != public:
                    private = None
            except P.Refused:
                private = None
            if private is None:
                return None, None, _err('the private half handed over is not the one of %s' % me['name'])
        else:
            private, e = self._private(ctx, P, sodium, me, passphrase_file, passphrase_env, ask, repeat)
            if e:
                return None, None, e

        try:
            key = sodium.box_open(box, public, private).decode('ascii', 'replace')
        except P.Refused as x:
            return None, None, _err('the copy of %s kept for %s does not open: %s' % (team['name'], me['name'], x))

        if not P.GENERATED.match(key) or not P.same_fingerprint(P.fingerprint(key), team['desc'].get('fingerprint')):
            return None, None, _err('the copy kept for %s is not the key of %s: the fingerprints differ (a copy of another key was put in its place?)'
                                    % (me['name'], team['name']))
        return key, me, None

    ########################################################################################################
    def person_(self, ctx, arg1 = None, who = None, no_passphrase = False, public = None, passphrase_file = None, passphrase_env = None,
                tags = None, default = False, repeat = None):
        """A person's key: a new pair of halves, kept as an artifact.

        The public half goes into the artifact's _desc.yaml and is no secret. The private half is sealed by a
        passphrase (asked twice at the console; or its file, or its variable), or kept as a plain file with
        --no_passphrase - for a machine of one's own. A forgotten passphrase cannot be recovered by anyone: the
        person then makes a new key and is given their teams' keys again.

        With --public no pair is made: the artifact keeps the public half of a person whose private half is
        elsewhere, which is enough to give that person a team's key on this machine.

        Args:
            arg1 (str): The new key: <alias>, or <repository>:<alias> (without a repository: `local`).
            who (str): Whose key it is, in words (a name, an address, an account).
            no_passphrase (bool): Keep the private half as a plain file that only its owner should read.
            public (str): Someone's public half, as their own `cx protection.key status <key>` prints it.
            passphrase_file (str): A file whose first line is the new passphrase.
            passphrase_env (str): The environment variable that holds it, when it is not CMETA_PROTECTION_PASSPHRASE.
            tags (str): More tags for the artifact.
            default (bool): Also make it the key that says who I am on this machine (cx protection.key identity).
            repeat (int): How many times a new passphrase typed at the console is asked when it is refused (the two
                differ, too short): 3 by default.
        """
        con = _control(ctx).get('con', False)
        if not arg1:
            return _err('which name? cx protection.key person <alias>')
        if default and public:
            return _err('--default is for a key whose private half is on this machine; --public keeps the public half only')

        P, sodium, e = self._sodium(ctx)
        if e:
            return e

        desc = {'kind': PERSON}
        if who:
            desc['who'] = str(who)
        desc['made'] = _today()

        secret, secret_name = None, None
        if public:
            half = _unb64(public)
            if len(half) != 32:
                return _err('--public takes a public half: 32 bytes as base64, the line "public:" of the person\'s own status')
        else:
            half, private = sodium.box_pair()
            if no_passphrase:
                secret, secret_name, desc_sealed = (_b64(private) + '\n').encode(), PLAIN_FILE, PLAIN
            else:
                tries, e = _tries(repeat)
                if e:
                    return e
                phrase, e = self._passphrase(ctx, passphrase_file, passphrase_env, False, 'the new key %s' % arg1, new = True, tries = tries)
                if e:
                    return e
                # no place here: the salt of a place is worked out from the key, and a passphrase must not be checkable by it
                secret = P.seal(private, phrase, sodium = sodium, cost = (P.OPS_MODERATE, P.MEM_MODERATE))
                secret_name, desc_sealed = SEALED_FILE, SEALED

        desc['public'] = _b64(half)
        desc['public_fingerprint'] = public_fingerprint(half)
        if secret_name:
            desc['private'] = secret_name
            desc['private_sealed'] = desc_sealed

        r = self.cm.access({'category': CATEGORY, 'command': 'create', 'arg1': arg1, 'yaml': True, 'desc': desc,
                            'tags': ['person'] + ([t for t in str(tags).split(',') if t] if tags else []), 'con': False})
        if r['return'] > 0:
            return r
        path = r['path']
        name = self._name(os.path.basename(path.rstrip('\\/')), r['meta']['artifact'])

        if secret_name:
            try:
                _put(os.path.join(path, secret_name), secret)
            except OSError as x:
                return _err('the artifact %s was made but its private half was not written (%s): remove it with "cx protection.key rm" and make the key again' % (name, x))

        if con:
            print('cMeta info: a person\'s key %s is in %s' % (name, path))
            print('cMeta info:   public half: %s (fingerprint %s) - no secret: with it anyone gives this person a key' % (desc['public'], desc['public_fingerprint']))
            if not secret_name:
                print('cMeta info:   private half: not on this machine')
            elif desc_sealed == SEALED:
                print('cMeta info:   private half: %s, sealed by the passphrase. Nobody can recover a forgotten passphrase.' % secret_name)
            else:
                print('cMeta info:   private half: %s, a plain file - whoever reads it opens what this person may open.' % secret_name)
                print('cMeta info:   Keep it on a machine of your own, in a repository that is copied nowhere.')

        mine = False
        if default:
            r = self.identity_(ctx, name)
            if r['return'] > 0:
                return r
            mine = True
        elif con and secret_name and not self._identity_name()[0]:
            print('cMeta info:   To make it the key that says who you are on this machine: cx protection.key identity "%s"' % name)
        return {'return': 0, 'name': name, 'path': path, 'kind': PERSON, 'public': desc['public'],
                'public_fingerprint': desc['public_fingerprint'], 'private_sealed': desc.get('private_sealed'), 'identity': mine}

    ########################################################################################################
    def _team_public(self, ctx, arg1, identity, passphrase_file, passphrase_env):
        """cx protection.key team <team key> --public: the public half of a team's key that is here."""
        con = _control(ctx).get('con', False)
        key, e = self._find(arg1, TEAM)
        if e:
            if e['return'] == 16:
                e = _err('%s. --public alone shows the public half of a team\'s key that is here; the public half of a team '
                         'whose key is elsewhere is recorded with --public=<half>' % e['error'], 16)
            return e

        public, recorded = _unb64(key['desc'].get('public')), False
        if len(public) != 32:
            # a key made before a team had a public half: a holder opens it once, and the half is written down
            P, sodium, e = self._sodium(ctx)
            if e:
                return e
            value, me, e = self._team_key(ctx, P, sodium, key, identity, passphrase_file, passphrase_env)
            if e:
                return e
            public, value = P.team_pair(sodium, value)[0], None
            key['desc']['public'] = _b64(public)
            key['desc']['public_fingerprint'] = public_fingerprint(public)
            e = self._save(key)
            if e:
                return e
            recorded = True

        if con:
            if recorded:
                print('cMeta info: the public half of %s is written into its description (worked out from the key, which was opened for it)' % key['name'])
            print('cMeta info: the public half of %s (fingerprint %s) - no secret:' % (key['name'], public_fingerprint(public)))
            print(_b64(public))
            print('cMeta info: with it anyone seals a file FOR this team: cx protection encode <file> --for="%s"' % key['name'])
            print('cMeta info: another machine records it with: cx protection.key team "%s" --public=%s' % (key['name'], _b64(public)))
        return {'return': 0, 'name': key['name'], 'kind': TEAM, 'public': _b64(public), 'public_fingerprint': public_fingerprint(public),
                'recorded': recorded}

    ########################################################################################################
    def team_(self, ctx, arg1 = None, holders = None, team = None, key_file = None, out = None, tags = None, public = None,
              identity = None, passphrase_file = None, passphrase_env = None):
        """A team's key: a new generated key, kept once per holder, sealed for that holder's public half.

        No private half and no passphrase are needed to make it: only the public halves of the holders. The key
        itself is written nowhere in clear - unless --out names a new file for the copy that goes into a vault
        (the recovery copy: it opens every copy of the data, without this machine).

        With --key_file the key is not made but taken from that file: a key from a vault after a loss, or a key
        that sealed files before it was kept here.

        A team's key has a public half, worked out from the key and written into the artifact: with it anyone
        seals a file FOR the team (cx protection encode <file> --for=<team key>) without holding the key.
        --public alone, with a team's key that is here, prints that half (for a key made before teams had one, a
        holder opens the key once and the half is written down). --public=<half> with a new name makes no key:
        the artifact keeps the public half of a team whose key is elsewhere, which is enough to seal for it.

        Args:
            arg1 (str): The new key: <alias>, or <repository>:<alias> (without a repository: `local`).
            holders (list): The person's keys that get a copy: --holders+=<person key>, once per holder.
            team (str): What the key is for, in words.
            key_file (str): Take the key from the first line of this file instead of making one.
            out (str): Also write the key into this new file, readable by its owner only.
            tags (str): More tags for the artifact.
            public (str): Alone: show the public half of the team's key named. With a value: a team's public half, as that line prints it.
            identity (str): With --public alone, for a key made before: the person's key that opens it.
            passphrase_file (str): With --public alone, for a key made before: a file whose first line is that person's passphrase.
            passphrase_env (str): With --public alone, for a key made before: the environment variable that holds it.
        """
        con = _control(ctx).get('con', False)
        if not arg1:
            return _err('which name? cx protection.key team <alias> --holders+=<person key>')

        if public is True or (isinstance(public, str) and not public.strip()):
            if holders or key_file or out or team or tags:
                return _err('--public alone shows the public half of a team\'s key that is here: it takes the key\'s name and nothing '
                            'that makes a key (--holders, --team, --key_file, --out, --tags)')
            return self._team_public(ctx, arg1, identity, passphrase_file, passphrase_env)

        P, sodium, e = self._sodium(ctx)
        if e:
            return e

        if public:
            # a team whose key is elsewhere: its public half alone - no key is made, nobody holds a copy here
            if holders or key_file or out:
                return _err('--public=<half> keeps the public half of a team whose key is elsewhere: nobody gets a copy of that key '
                            'here (--holders), and there is no key to take or to write (--key_file, --out)')
            half = _unb64(public)
            if len(half) != 32:
                return _err('--public takes a team\'s public half: 32 bytes as base64, the line that "cx protection.key team <team key> --public" prints')
            desc = {'kind': TEAM}
            if team:
                desc['team'] = str(team)
            desc.update({'made': _today(), 'state': 'public half only', 'public': _b64(half), 'public_fingerprint': public_fingerprint(half),
                         'holders': []})
            r = self.cm.access({'category': CATEGORY, 'command': 'create', 'arg1': arg1, 'yaml': True, 'desc': desc,
                                'tags': ['team'] + ([t for t in str(tags).split(',') if t] if tags else []), 'con': False})
            if r['return'] > 0:
                return r
            name = self._name(os.path.basename(r['path'].rstrip('\\/')), r['meta']['artifact'])
            if con:
                print('cMeta info: the public half of a team\'s key is kept as %s in %s' % (name, r['path']))
                print('cMeta info:   public fingerprint %s; the key itself is not on this machine' % desc['public_fingerprint'])
                print('cMeta info:   a file is sealed FOR this team with: cx protection encode <file> --for="%s"' % name)
            return {'return': 0, 'name': name, 'path': r['path'], 'kind': TEAM, 'public': desc['public'],
                    'public_fingerprint': desc['public_fingerprint'], 'holders': [], 'out': None}

        wanted = [holders] if isinstance(holders, str) else list(holders or [])
        people, seen = [], set()
        for h in wanted:
            person, e = self._find(h, PERSON)
            if e:
                return e
            if person['uid'] in seen:
                continue
            public, e = self._public(person)
            if e:
                return e
            seen.add(person['uid'])
            people.append((person, public))

        # The recovery copy. A person at the console who did not say --out is asked for its place (a key from a
        # vault's file has its copy already: nothing is asked then). Code, a page, -q and a closed input are not asked.
        if not out and not key_file and self._asking(ctx):
            print('cMeta info: a recovery copy is this key itself in a file, for your own safe place: with it the files sealed')
            print('cMeta info: with this key open without any person\'s key. It can be written now, once, into a new file')
            print('cMeta info: outside every repository and every sync.')
            try:
                typed = input('A new file for the recovery copy (Enter alone: none is written): ').strip().strip('"').strip()
            except (KeyboardInterrupt, EOFError):
                return _err('no place was given for the recovery copy: nothing was made')
            out = typed or None

        if not people and not out:
            return _err('a key that nobody holds is lost at once: name a holder (--holders+=<person key>) or a file for the vault\'s copy (--out=<file>)')
        if out:
            out = os.path.abspath(os.path.expanduser(str(out)))
            if os.path.exists(out):
                return _err('%s is there already: a key file is never replaced' % out)
            if not os.path.isdir(os.path.dirname(out)):
                return _err('the folder of %s is not there: nothing was made' % out)
            inside, e = self._repository_of(out)
            if e:
                return e
            if inside:
                return _err('%s is inside the repository %s: the key itself would be copied and synced with it. Name a file outside every repository'
                            % (out, inside))

        if key_file:
            try:
                key = _first_line(key_file).strip()
            except (OSError, ValueError) as x:
                return _err('the key file is not read: %s' % x)
            if not P.GENERATED.match(key):
                return _err('the first line of %s is not a generated key (43 characters, as "cx protection newkey" makes)' % key_file)
        else:
            key = P.new_key()

        day, copies, entries = _today(), [], []
        for person, public in people:
            copy = 'copies/%s.box' % (('%s--%s' % (person['alias'], person['uid'])) if person['alias'] and len(person['alias']) < 180 else person['uid'])
            copies.append((copy, sodium.box_seal(key.encode(), public)))
            entry = {'key': person['name']}
            if person['desc'].get('who'):
                entry['who'] = person['desc']['who']
            entry.update({'added': day, 'copy': copy})
            entries.append(entry)

        desc = {'kind': TEAM}
        if team:
            desc['team'] = str(team)
        half = P.team_pair(sodium, key)[0]                    # what files are sealed FOR: no secret
        desc.update({'fingerprint': P.fingerprint(key), 'made': day, 'state': 'current', 'public': _b64(half),
                     'public_fingerprint': public_fingerprint(half), 'holders': entries})

        r = self.cm.access({'category': CATEGORY, 'command': 'create', 'arg1': arg1, 'yaml': True, 'desc': desc,
                            'tags': ['team'] + ([t for t in str(tags).split(',') if t] if tags else []), 'con': False})
        if r['return'] > 0:
            return r
        path = r['path']
        name = self._name(os.path.basename(path.rstrip('\\/')), r['meta']['artifact'])

        try:
            for copy, box in copies:
                _put(_inside(path, copy), box)
            if out:
                fd = os.open(os.path.abspath(out), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, 'w', encoding = 'utf-8', newline = '\n') as f:
                    f.write(key + '\n')
        except OSError as x:
            return _err('the artifact %s was made but not all its files were written (%s): remove it with "cx protection.key rm" and make the key again' % (name, x))

        if con:
            print('cMeta info: a team\'s key %s is in %s' % (name, path))
            print('cMeta info:   fingerprint %s; %d holder(s): %s' % (desc['fingerprint'], len(entries), '; '.join(h['key'] for h in entries) or 'none'))
            print('cMeta info:   public half: %s (fingerprint %s) - no secret: with it anyone seals a file FOR this team' % (desc['public'], desc['public_fingerprint']))
            if out:
                print('cMeta info:   the key itself is in %s - for a vault. Whoever reads that file opens everything sealed with it.' % os.path.abspath(out))
            else:
                print('cMeta info:   the key itself is written nowhere: only a holder opens it. Without a holder and without a vault\'s copy it is lost.')
        return {'return': 0, 'name': name, 'path': path, 'kind': TEAM, 'fingerprint': desc['fingerprint'],
                'public': desc['public'], 'public_fingerprint': desc['public_fingerprint'],
                'holders': [h['key'] for h in entries], 'out': os.path.abspath(out) if out else None}

    ########################################################################################################
    def give_(self, ctx, arg1 = None, arg2 = None, identity = None, passphrase_file = None, passphrase_env = None, ask = False, into = None,
              repeat = None):
        """Give a team's key to one more person: a copy sealed for that person's public half.

        Only someone who holds the key can give it: the command opens it with the person's key that says who I
        am (--identity, the variable CMETA_PROTECTION_IDENTITY or protection_identity of the default config) and
        asks that key's passphrase. Nothing is asked of the new holder and nothing is sent to anyone.

        Args:
            arg1 (str): The team's key.
            arg2 (str): The person's key that gets a copy.
            identity (str): The person's key of the one who gives.
            passphrase_file (str): A file whose first line is the giver's passphrase.
            passphrase_env (str): The environment variable that holds it, when it is not CMETA_PROTECTION_PASSPHRASE.
            repeat (int): How many times the passphrase typed at the console is asked when it does not open: 3 by default.
        """
        con = _control(ctx).get('con', False)
        team, e = self._find(arg1, TEAM)
        if e:
            return e
        person, e = self._find(arg2, PERSON)
        if e:
            return e

        there = self._holder(team, person)
        if there and os.path.isfile(_inside(team['path'], there.get('copy')) or ''):
            if con:
                print('cMeta info: %s holds a copy of %s already (since %s): nothing to do' % (person['name'], team['name'], there.get('added')))
            return {'return': 0, 'name': team['name'], 'holder': person['name'], 'given': False}

        P, sodium, e = self._sodium(ctx)
        if e:
            return e
        public, e = self._public(person)
        if e:
            return e

        key, me, e = self._team_key(ctx, P, sodium, team, identity, passphrase_file, passphrase_env, ask,
                                    into.get('private') if isinstance(into, dict) else None, repeat)
        if e:
            return e

        copy = 'copies/%s.box' % (('%s--%s' % (person['alias'], person['uid'])) if person['alias'] and len(person['alias']) < 180 else person['uid'])
        _put(_inside(team['path'], copy), sodium.box_seal(key.encode(), public))

        entry = {'key': person['name']}
        if person['desc'].get('who'):
            entry['who'] = person['desc']['who']
        entry.update({'added': _today(), 'by': me['name'], 'copy': copy})
        team['desc']['holders'] = [h for h in (team['desc'].get('holders') or []) if h is not there] + [entry]
        e = self._save(team)
        if e:
            return e

        if con:
            print('cMeta info: %s now holds a copy of %s (given by %s; fingerprint %s)' % (person['name'], team['name'], me['name'], team['desc']['fingerprint']))
        return {'return': 0, 'name': team['name'], 'holder': person['name'], 'by': me['name'], 'given': True}

    ########################################################################################################
    def take_(self, ctx, arg1 = None, arg2 = None, force = False, f = False):
        """Take a team's key away from a person: their copy is deleted.

        No key is needed for it. From then on that person's key opens nothing sealed with the team's key on this
        machine. What they opened before they may have kept, and an older copy of this artifact still holds their
        copy: where that matters, the team gets a new key and its files are sealed again (a later piece).

        Args:
            arg1 (str): The team's key.
            arg2 (str): The person's key that loses its copy.
            force (bool): Take the last copy too (-f too): then only a vault's copy opens the team's files.
        """
        con = _control(ctx).get('con', False)
        team, e = self._find(arg1, TEAM)
        if e:
            return e
        person, e = self._find(arg2, PERSON)
        if e:
            return e

        there = self._holder(team, person)
        if not there:
            return _err('%s holds no copy of %s' % (person['name'], team['name']), 16)

        holders = team['desc'].get('holders') or []
        if len(holders) == 1 and not (force or f):
            return _err('%s holds the last copy of %s: without a copy in a vault the key is lost with it (--force takes it all the same)'
                        % (person['name'], team['name']))

        path = _inside(team['path'], there.get('copy'))
        if path and os.path.isfile(path):
            os.remove(path)
        team['desc']['holders'] = [h for h in holders if h is not there]
        e = self._save(team)
        if e:
            return e

        if con:
            print('cMeta info: the copy of %s kept for %s is deleted; %d holder(s) left' % (team['name'], person['name'], len(team['desc']['holders'])))
            print('cMeta info: what that person opened before, they may have kept: a new key seals the files again for the others')
        return {'return': 0, 'name': team['name'], 'holder': person['name'], 'holders_left': len(team['desc']['holders'])}

    ########################################################################################################
    def open_(self, ctx, arg1 = None, identity = None, passphrase_file = None, passphrase_env = None, ask = False, into = None,
              repeat = None):
        """Does a key open here? It says yes with the key's fingerprint, or why not. The key is never shown.

        A team's key is opened by the person's key that says who I am; a person's key by its passphrase. Code of
        the same process hands over a dictionary (into) and finds there the team's key ("key"), or the private
        half of a person's key ("private") - which a later call takes back in the same dictionary instead of
        asking the passphrase again. Nothing of that is in the answer.

        Args:
            arg1 (str): The key: a team's or a person's.
            identity (str): For a team's key: the person's key that opens it.
            passphrase_file (str): A file whose first line is the passphrase of the person's key.
            passphrase_env (str): The environment variable that holds it, when it is not CMETA_PROTECTION_PASSPHRASE.
            ask (bool): The passphrase may be asked at the console (a command typed by a person asks by itself).
            repeat (int): How many times the passphrase typed at the console is asked when it does not open: 3 by default.
        """
        con = _control(ctx).get('con', False)
        key, e = self._find(arg1)
        if e:
            return e
        P, sodium, e = self._sodium(ctx)
        if e:
            return e
        handed = into if isinstance(into, dict) else None

        if key['kind'] == PERSON:
            private, e = self._private(ctx, P, sodium, key, passphrase_file, passphrase_env, ask, repeat)
            if e:
                return e
            if handed is not None:
                handed['private'] = private
            if con:
                print('cMeta info: the private half of %s opens here (public fingerprint %s)' % (key['name'], key['desc'].get('public_fingerprint')))
            return {'return': 0, 'name': key['name'], 'kind': PERSON, 'opens': True, 'public_fingerprint': key['desc'].get('public_fingerprint')}

        value, me, e = self._team_key(ctx, P, sodium, key, identity, passphrase_file, passphrase_env, ask,
                                      handed.get('private') if handed is not None else None, repeat)
        if e:
            return e
        if handed is not None:
            handed['key'] = value
        if con:
            print('cMeta info: %s opens here with %s (fingerprint %s)' % (key['name'], me['name'], key['desc']['fingerprint']))
        return {'return': 0, 'name': key['name'], 'kind': TEAM, 'opens': True, 'fingerprint': key['desc']['fingerprint'], 'identity': me['name']}

    ########################################################################################################
    def identity_(self, ctx, arg1 = None):
        """Say which person's key is mine on this machine, or show what is said now.

        With a person's key whose private half is here, it is written as protection_identity into the default
        config of this cMeta home (cx config set default --meta.protection_identity=<key>): commands that open a
        team's key then need no --identity. The variable CMETA_PROTECTION_IDENTITY and --identity on a command
        still come first. Without a key, it prints who I am and where that is said.

        Args:
            arg1 (str): The person's key to make mine (default: only show).
        """
        con = _control(ctx).get('con', False)

        if not arg1:
            said, where = self._identity_name()
            if con:
                print('cMeta info: I am %s' % (('%s (said by %s)' % (said, where)) if said else
                                               'nobody yet: cx protection.key identity <person key> says it for this machine'))
            return {'return': 0, 'identity': said or None, 'identity_from': where or None}

        person, e = self._find(arg1, PERSON)
        if e:
            return e
        words, path = self._private_state(person)
        if not path:
            return _err('the private half of %s is %s: it cannot say who I am here' % (person['name'], words))

        r = self.cm.access({'category': 'config,%s' % self.cm.cfg['category_config_uid'], 'command': 'set',
                            'arg1': self.cm.cfg['default_config_name'], 'meta': {IDENTITY_KEY: person['name']}, 'con': False})
        if r['return'] > 0:
            return r

        if con:
            print('cMeta info: on this machine I am %s (protection_identity of the default config)' % person['name'])
            if (os.environ.get(IDENTITY_ENV) or '').strip():
                print('cMeta warning: the variable %s is set in this shell and comes first' % IDENTITY_ENV)
        return {'return': 0, 'identity': person['name'], 'identity_from': 'the key %s of the default config' % IDENTITY_KEY}

    ########################################################################################################
    def lock_for_(self, ctx, arg1 = None, unset = False):
        """Say which key a file is locked FOR on this machine when no key is named, show it, or remove it.

        A person's or a team's key - one whose private half or key is elsewhere too: a file is sealed for its
        public half (a team's key without a public half yet: for its holders by the task lock-file; cx protection
        encode refuses it until a holder records the half). It is written as alias,UID into the default config of
        this cMeta home, as protection_lock_for (cx config set default --meta.protection_lock_for=<key>), and found
        again by its UID: a key renamed since is the same key. `cx protection encode <file>` and the task lock-file
        of cMeta AOps then seal for it when no key is named; --for, --key, a key file and --identity on a command
        still come first. Without it they seal for who I am, as before. Who I am (cx protection.key identity) is not
        changed by it: that key still opens files and teams' keys.

        Args:
            arg1 (str): The person's or team's key to lock for (default: only show).
            unset (bool): Remove it: a file is sealed for who I am again when no key is named.
        """
        con = _control(ctx).get('con', False)
        config = 'config,%s' % self.cm.cfg['category_config_uid']
        said, where, key, e = self._lock_for()
        answer = {'return': 0, 'lock_for': said or None, 'lock_for_from': where or None}
        if key and key['name'] != said:
            answer['lock_for_now'] = key['name']

        if unset:
            if arg1:
                return _err('--unset removes the key to lock for: it takes no key (cx protection.key lock_for <key> says another one)')
            if not said:
                if con:
                    print('cMeta info: no key to lock for is said on this machine: nothing to remove')
                return dict(answer, removed = None)
            r = self.cm.access({'category': config, 'command': 'unset', 'arg1': self.cm.cfg['default_config_name'],
                                'meta': {LOCK_FOR_KEY: True}, 'con': False})
            if r['return'] > 0:
                return r
            if con:
                me = self._identity_name()[0]
                print('cMeta info: the key to lock for, %s, is removed from the default config: with no key named, a file is sealed '
                      'for who I am again (%s)' % ((key or {}).get('name') or said, me or 'nobody yet: cx protection.key identity <person key> says it'))
            return {'return': 0, 'lock_for': None, 'lock_for_from': None, 'removed': said}

        if not arg1:
            if con:
                if not said:
                    me = self._identity_name()[0]
                    print('cMeta info: no key to lock for is said on this machine: with no key named, a file is sealed for who I am (%s). '
                          'cx protection.key lock_for <key> says another one' % (me or 'nobody yet'))
                elif e:
                    print('cMeta info: with no key named, a file is locked FOR %s (said by %s)' % (said, where))
                    print('cMeta warning: %s: nothing is sealed by default until it is a key here, or "cx protection.key lock_for --unset" '
                          'removes it' % e['error'])
                else:
                    print('cMeta info: with no key named, a file is locked FOR %s (said by %s%s)'
                          % (key['name'], where, ('; recorded there as %s' % said) if key['name'] != said else ''))
            return dict(answer, kind = key['kind'] if key else None, found = bool(key))

        key, e = self._find(arg1)
        if e:
            return e
        if key['kind'] == PERSON:
            _, e = self._public(key)
            if e:
                return _err('%s: nothing can be sealed for it' % e['error'])
        elif len(_unb64(key['desc'].get('public'))) != 32 and not key['desc'].get('holders'):
            return _err('%s has neither a public half nor a holder here: nothing can be sealed for it' % key['name'])

        r = self.cm.access({'category': config, 'command': 'set', 'arg1': self.cm.cfg['default_config_name'],
                            'meta': {LOCK_FOR_KEY: key['name']}, 'con': False})
        if r['return'] > 0:
            return r

        if con:
            print('cMeta info: with no key named, a file is locked FOR %s on this machine (%s of the default config): cx protection encode '
                  '<file>, cxt lock-file <file>' % (key['name'], LOCK_FOR_KEY))
            if key['kind'] == TEAM and len(_unb64(key['desc'].get('public'))) != 32:
                print('cMeta warning: %s has no public half recorded yet: cx protection encode seals nothing for it until a holder records '
                      'it (cx protection.key team "%s" --public); the task lock-file locks for its holders' % (key['name'], key['name']))
            elif key['kind'] == PERSON and not self._private_state(key)[1]:
                print('cMeta info: its private half is not on this machine: what is sealed for it by default does not open here')
        return {'return': 0, 'lock_for': key['name'], 'lock_for_from': 'the key %s of the default config' % LOCK_FOR_KEY, 'kind': key['kind']}

    ########################################################################################################
    def status_(self, ctx, arg1 = None):
        """What the keys of this machine are: their kind, who holds a team's key, which person I am here, and the
        key a file is locked FOR when no key is named, when one is said (cx protection.key lock_for).

        Nothing secret is printed and no passphrase is asked. With a key, its details: for a person's key the
        public half to hand to whoever gives them a team's key; for a team's key its holders.

        The answer says of each person's key how its private half is kept on this machine, in words ("private")
        and as a field ("private_sealed": none - a plain file, it opens with no passphrase -, passphrase, or
        nothing when it is not here): code reads the field, never the words.

        Args:
            arg1 (str): One key (default: all of them).
        """
        con = _control(ctx).get('con', False)

        said, where = self._identity_name()
        if arg1:
            key, e = self._find(arg1)
            if e:
                return e
            keys = [key]
        else:
            keys = [k for k in self._all() if k['kind'] in (PERSON, TEAM)]

        # A key that got a new name keeps its UID, and a record keeps the name the key had when the record was
        # written (a holder of a team's key, who gave it, who I am). The listing shows the name such a key has on
        # this machine today; the recorded name stays in the answer ("key", "identity") and the name of today is
        # added beside it ("now", "identity_now") when the two differ. A key that is not on this machine is shown
        # as recorded: nothing here says what it is called elsewhere.
        present = {k['uid']: k['name'] for k in self._all() if k['kind'] == PERSON}

        def today(name):
            other = present.get(self.cm.utils.names.split_cmeta_name(name)[1]) if name else None
            return other if other and other != name else None

        rows = []
        for k in keys:
            d = k['desc']
            if k['kind'] == PERSON:
                # private_sealed (2026-12-15): how the private half is kept ON THIS MACHINE, as a field - `none` (a
                # plain file: it opens with no passphrase, a machine's own key), `passphrase`, or nothing (it is not
                # here, or kept in a way this code does not know). The words of "private" are for a person to read
                words, here = self._private_state(k)
                rows.append({'name': k['name'], 'kind': PERSON, 'who': d.get('who'), 'made': d.get('made'), 'public': d.get('public'),
                             'public_fingerprint': d.get('public_fingerprint'), 'private': words,
                             'private_sealed': d.get('private_sealed') if here else None, 'path': k['path']})
            else:
                rows.append({'name': k['name'], 'kind': TEAM, 'team': d.get('team'), 'made': d.get('made'), 'state': d.get('state'),
                             'fingerprint': d.get('fingerprint'), 'path': k['path'],
                             'public': d.get('public'), 'public_fingerprint': d.get('public_fingerprint'),
                             'holders': [{'key': h.get('key'), 'now': today(h.get('key')), 'who': h.get('who'), 'added': h.get('added'),
                                          'by': h.get('by')} for h in d.get('holders') or []]})

        said_now = today(said)

        # the key to lock for: found by its UID, shown under its name of today ("lock_for_now" beside the recorded
        # one when they differ); one that is no key here is shown as recorded, and said to be none
        lock_said, lock_where, lock_key, _ = self._lock_for()
        lock_now = lock_key['name'] if lock_key and lock_key['name'] != lock_said else None

        if con:
            # The listing is the command's own answer: plain lines under two headings, a holder per line (it was a
            # "cMeta info:" before every line, and the holders of a team's key on one long line).
            print('Self key:')
            print('  I am %s' % (('%s (said by %s%s)' % (said_now or said, where, ('; recorded there as %s' % said) if said_now else '')) if said else
                                 'nobody yet: --identity=<person key>, the variable %s or the key %s of the default config says it' % (IDENTITY_ENV, IDENTITY_KEY)))
            print('')
            if lock_said:
                # only when one is said: without it the listing is the one of before
                print('Lock for:')
                if lock_key:
                    print('  %s (said by %s%s): with no key named, a file is sealed FOR it' % (lock_key['name'], lock_where,
                                                                                               ('; recorded there as %s' % lock_said) if lock_now else ''))
                    if lock_key['kind'] == TEAM and len(_unb64(lock_key['desc'].get('public'))) != 32:
                        print('  its public half is not recorded yet: cx protection encode refuses it until a holder records it '
                              '(cx protection.key team "%s" --public); the task lock-file locks for its holders' % lock_key['name'])
                else:
                    print('  %s (said by %s): NOT a key of this machine - nothing is sealed by default until it is '
                          '(cx protection.key lock_for --unset removes it)' % (lock_said, lock_where))
                print('')
            print('Key:' if arg1 else 'All keys:')
            if not rows:
                print('  no key is kept on this machine (cx protection.key person <alias> makes a person\'s key)')
            for row in rows:
                if row['kind'] == PERSON:
                    print('  person  %s%s' % (row['name'], ('  - ' + row['who']) if row['who'] else ''))
                    print('            public fingerprint %s; private half: %s' % (row['public_fingerprint'], row['private']))
                    if arg1:
                        print('            public: %s' % row['public'])
                        print('            in %s' % row['path'])
                else:
                    print('  team    %s%s' % (row['name'], ('  - ' + row['team']) if row['team'] else ''))
                    if row['fingerprint']:
                        print('            fingerprint %s' % row['fingerprint'])
                    else:
                        print('            the key itself is not on this machine: its public half alone')
                    # the public half: what a file is sealed FOR (cx protection encode --for); a key made before has none yet
                    if row['public_fingerprint']:
                        print('            public fingerprint %s: files are sealed FOR this team with it' % row['public_fingerprint'])
                    else:
                        print('            public half: not recorded yet (cx protection.key team "%s" --public records it)' % row['name'])
                    if arg1 and row['public']:
                        print('            public: %s' % row['public'])
                    # a holder is a person's key for which a copy of this key is kept: its private half opens that copy
                    print('            %d holder(s)%s' % (len(row['holders']), ' - each opens this key with its own private half:' if row['holders'] else ''))
                    for h in row['holders']:
                        print('              - %s%s' % (h['now'] or h['key'],
                                                        ('%s, since %s%s%s' % ((' (%s)' % h['who']) if h['who'] else '', h['added'],
                                                                               (', given by %s' % (today(h['by']) or h['by'])) if h['by'] else '',
                                                                               (', recorded as %s' % h['key']) if h['now'] else '')) if arg1 else ''))
                    if arg1:
                        print('            in %s' % row['path'])

        answer = {'return': 0, 'identity': said or None, 'identity_from': where or None, 'keys': rows,
                  'lock_for': lock_said or None, 'lock_for_from': lock_where or None}
        if said_now:
            answer['identity_now'] = said_now
        if lock_now:
            answer['lock_for_now'] = lock_now
        return answer

    ########################################################################################################
    def selftest_(self, ctx, work = None, inside = None):
        """The checks of keys kept as artifacts, on this machine, with every libsodium this Python reaches.

        Everything happens in a throwaway cMeta home made for it (a new temporary folder, removed after; or
        --work=<folder>, which is kept for a look at the files): persons' keys with and without a passphrase, a
        team's key, give and take, who opens what, changed and exchanged copies, a file sealed with a team's key,
        files sealed FOR a team and FOR a person with public halves alone (who opens them, a later member, the
        vault's copy, a team known by its public half), and that no command prints a key. Throwaway keys and
        made-up names only; the cMeta home in use is not touched.

        Args:
            work (str): The folder for the throwaway home; it is kept.
            inside (str): Used by the command itself: the throwaway home it runs in.
        """
        if not inside:
            own = not work
            work = os.path.abspath(work) if work else tempfile.mkdtemp(prefix = 'cmeta-protection-key-')
            home = os.path.join(work, 'home')
            if os.path.exists(home):
                return _err('%s is there already: name a folder without a "home" in it' % home)
            os.makedirs(home)

            env = dict(os.environ)
            for name in ('CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', IDENTITY_ENV, PASSPHRASE_ENV, 'CMETA_PROTECTION_KEY'):
                env.pop(name, None)
            env['CMETA_HOME'] = home
            try:
                rc = subprocess.run([sys.executable, '-m', 'cmeta', 'protection.key', 'selftest', '--inside=' + home],
                                    env = env, stdin = subprocess.DEVNULL).returncode
            finally:
                if own:
                    shutil.rmtree(work, ignore_errors = True)
            if not own:
                print('cMeta info: the throwaway home is kept in %s' % home)
            if rc:
                return _err('the checks of keys failed on this machine (the lines above say which)')
            return {'return': 0}

        home = os.path.abspath(inside)
        if os.path.normcase(os.path.abspath(str(self.cm.home_path))) != os.path.normcase(home):
            return _err('--inside is the command\'s own: this cMeta home is %s, not the throwaway one' % self.cm.home_path)

        P, e = self._protection()
        if e:
            return e
        results = []

        def say(ok, text, detail = ''):
            results.append(bool(ok))
            print('%s  %s%s' % ('PASS' if ok else 'FAIL', text, ('  - ' + detail) if detail else ''), flush = True)

        def call(category, command, arg1 = None, arg2 = None, **params):
            request = dict(params, category = category, command = command, con = False)
            if arg1 is not None:
                request['arg1'] = arg1
            if arg2 is not None:
                request['arg2'] = arg2
            return self.cm.access(request)

        def keys(command, arg1 = None, arg2 = None, **params):
            return call(CATEGORY, command, arg1, arg2, **params)

        def ok(r):
            return r.get('return') == 0

        def why(*answers):
            return '; '.join(str(r.get('error')) for r in answers if r.get('return'))

        def cx(*words, env = None):
            e2 = dict(os.environ)
            e2.update(env or {})
            try:
                p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(words), env = e2, stdin = subprocess.DEVNULL,
                                   stdout = subprocess.PIPE, stderr = subprocess.STDOUT, timeout = 300)
            except subprocess.TimeoutExpired:                 # a command that waits for someone: a failure, not a wait
                return 124, 'FAILED: cx %s did not end in 300 s' % ' '.join(words)
            return p.returncode, p.stdout.decode('utf-8', 'replace')

        try:
            found, rows = P.providers()
        except P.Refused as x:
            return _err('%s' % x)
        import platform
        print('system: %s, Python %s, %s' % (sys.platform, platform.python_version(), platform.machine()))
        for r in rows:
            if not r['works']:
                print('note  %s is not here: %s' % (r['name'], r['detail'][:160]))
        say(bool(found), 'a libsodium is found', '; '.join('%s = %s' % (s.name, s.detail) for s in found))
        if not found:
            self.cm.access({'category': PROTECTION, 'command': 'check', 'con': True})
            return _err('keys need libsodium and this Python reaches none')

        files = os.path.join(home, 'files')
        os.makedirs(files, exist_ok = True)

        def text_file(name, text):
            p = os.path.join(files, name)
            with open(p, 'w', encoding = 'utf-8', newline = '\n') as fh:
                fh.write(text + '\n')
            return p

        forced = os.environ.get('CMETA_PROTECT_PROVIDER')
        made_by_first = None
        try:
            for n, s in enumerate(found):
                os.environ['CMETA_PROTECT_PROVIDER'] = s.name
                t = '%s-' % s.name
                ana, ben, guest, hr, hr2 = t + 'ana-key', t + 'ben-key', t + 'guest-key', t + 'team-hr-key', t + 'team-hr-again'
                phrase = text_file(t + 'ana.phrase', 'a made-up phrase of %s' % s.name)
                wrong = text_file(t + 'wrong.phrase', 'another made-up phrase')
                vault = os.path.join(files, t + 'hr.vault')

                # persons' keys
                t0 = time.perf_counter()
                r1 = keys('person', ana, who = 'Ana (made up)', passphrase_file = phrase)
                d = _read_yaml(os.path.join(r1.get('path', ''), '_desc.yaml'))
                private = os.path.join(r1.get('path', ''), str(d.get('private')))
                say(ok(r1) and d.get('kind') == PERSON and d.get('private_sealed') == SEALED and os.path.isfile(private) and os.path.getsize(private) == 32 + 89 and
                    len(_unb64(d.get('public'))) == 32,
                    '%s: a person\'s key with a passphrase: a public half in clear, a private half of 121 sealed bytes' % s.name, why(r1) or '%.2f s' % (time.perf_counter() - t0))

                r2 = keys('person', ben, who = 'Ben (made up)', no_passphrase = True)
                d2 = _read_yaml(os.path.join(r2.get('path', ''), '_desc.yaml'))
                say(ok(r2) and d2.get('private') == PLAIN_FILE and d2.get('private_sealed') == PLAIN, '%s: a person\'s key without a passphrase: a plain private half' % s.name, why(r2))

                r3 = keys('person', guest, public = _b64(s.box_pair()[0]))
                d3 = _read_yaml(os.path.join(r3.get('path', ''), '_desc.yaml'))
                say(ok(r3) and 'private' not in d3 and len(os.listdir(r3.get('path', '.'))) == 2, '%s: a person known by the public half only' % s.name, why(r3))

                r = keys('person', t + 'short', passphrase_file = text_file(t + 'short.phrase', 'short'))
                left = keys('find', t + 'short').get('artifacts') or []
                say(not ok(r) and not left, '%s: a new passphrase of 5 characters is refused and no artifact is left' % s.name)

                # a team's key
                r = keys('team', t + 'nobody')
                say(not ok(r), '%s: a team\'s key that nobody would hold is refused' % s.name)

                r4 = keys('team', hr, holders = [ana], team = 'HR (made up)', out = vault)
                key = _first_line(vault) if os.path.isfile(vault) else ''
                d4 = _read_yaml(os.path.join(r4.get('path', ''), '_desc.yaml'))
                copy = _inside(r4.get('path', ''), (d4.get('holders') or [{}])[0].get('copy'))
                say(ok(r4) and P.GENERATED.match(key) and d4.get('fingerprint') == P.fingerprint(key) and copy and os.path.getsize(copy) == 43 + 48,
                    '%s: a team\'s key: a fingerprint, one copy of 91 bytes for its holder, the key itself in the vault\'s file' % s.name, why(r4))

                everywhere = []
                for root, _, names in os.walk(home):
                    for name in names:
                        p = os.path.join(root, name)
                        if os.path.getsize(p) < 4000000:
                            with open(p, 'rb') as fh:
                                if key and key.encode() in fh.read():
                                    everywhere.append(os.path.relpath(p, home))
                say(everywhere == [os.path.relpath(vault, home)], '%s: the key is in no file of the home but the vault\'s' % s.name, '; '.join(everywhere))

                # who opens it
                got = {}
                r5 = keys('open', hr, identity = ana, passphrase_file = phrase, into = got)
                say(ok(r5) and got.get('key') == key and 'key' not in r5 and r5.get('fingerprint') == P.fingerprint(key),
                    '%s: its holder opens it with their passphrase; the answer holds the fingerprint, not the key' % s.name, why(r5))
                r = keys('open', hr, identity = ana, passphrase_file = wrong, into = {})
                say(not ok(r), '%s: another passphrase is refused' % s.name)
                r = keys('open', hr, identity = ben, into = {})
                say(not ok(r) and 'holds no copy' in str(r.get('error')), '%s: a person who holds no copy is refused' % s.name)
                r = keys('open', hr, into = {})
                say(not ok(r) and ana in str(r.get('error')), '%s: without an identity nothing is guessed: the answer lists the keys to choose from' % s.name)
                r = keys('open', hr, identity = ana)
                say(not ok(r) and 'passphrase' in str(r.get('error')), '%s: without a console the passphrase is asked for by name, not waited for' % s.name)

                os.environ[IDENTITY_ENV] = ana
                r6 = keys('open', hr, passphrase_file = phrase, into = {})
                del os.environ[IDENTITY_ENV]
                rc = call('config', 'set', 'default', meta = {IDENTITY_KEY: ana})
                r7 = keys('open', hr, passphrase_file = phrase, into = {})
                st = keys('status')
                call('config', 'set', 'default', meta = {IDENTITY_KEY: ''})
                say(ok(r6) and ok(rc) and ok(r7) and st.get('identity') == ana, '%s: the identity from the variable, and from the default config' % s.name, why(r6, rc, r7))

                ri = keys('identity', ben)
                rj = keys('open', hr, into = {})
                rk = keys('identity', guest)
                rl = keys('identity')
                call('config', 'set', 'default', meta = {IDENTITY_KEY: ''})
                say(ok(ri) and not ok(rj) and 'holds no copy' in str(rj.get('error')) and not ok(rk) and rl.get('identity', '').startswith(ben),
                    '%s: identity makes a key mine for this home; a key without its private half is refused for it' % s.name, why(ri, rl))

                # one passphrase, then no more: the private half handed back by the same process
                got = {}
                r8 = keys('open', ana, passphrase_file = phrase, into = got)
                r9 = keys('open', hr, identity = ana, into = got)
                say(ok(r8) and ok(r9) and got.get('key') == key and len(got.get('private') or b'') == 32,
                    '%s: a private half opened once opens the team\'s key without the passphrase again' % s.name, why(r8, r9))
                r = keys('open', hr, identity = ana, into = {'private': s.box_pair()[1]})
                say(not ok(r), '%s: a private half of someone else, handed over, is refused' % s.name)

                # give and take
                r10 = keys('give', hr, ben, identity = ana, passphrase_file = phrase)
                got = {}
                r11 = keys('open', hr, identity = ben, into = got)
                say(ok(r10) and ok(r11) and got.get('key') == key, '%s: given by its holder, the key opens for the new holder, who was asked nothing' % s.name, why(r10, r11))
                r = keys('give', hr, guest, identity = guest)
                say(not ok(r), '%s: a person who holds no copy cannot give the key' % s.name)
                r12 = keys('give', hr, guest, identity = ben)
                say(ok(r12) and len(_read_yaml(os.path.join(r4['path'], '_desc.yaml')).get('holders') or []) == 3,
                    '%s: a copy for a person whose private half is elsewhere' % s.name, why(r12))

                r13 = keys('take', hr, ben)
                r = keys('open', hr, identity = ben, into = {})
                r14 = keys('open', hr, identity = ana, passphrase_file = phrase, into = {})
                say(ok(r13) and not ok(r) and ok(r14), '%s: taken away, the key no longer opens for that person; the others are not touched' % s.name, why(r13, r14))
                keys('take', hr, guest)
                r = keys('take', hr, ana)
                r15 = keys('open', hr, identity = ana, passphrase_file = phrase, into = {})
                say(not ok(r) and ok(r15), '%s: the last copy is not taken without --force' % s.name, why(r15))

                # a file sealed with the team's key
                plain = os.urandom(70000)
                src, sealed, back = os.path.join(files, t + 'plain.bin'), os.path.join(files, t + 'plain.sealed'), os.path.join(files, t + 'plain.back')
                with open(src, 'wb') as fh:
                    fh.write(plain)
                r16 = call(PROTECTION, 'encode', src, sealed, key = hr, identity = ana, passphrase_file = phrase)
                r17 = call(PROTECTION, 'decode', sealed, back, key = hr, identity = ana, passphrase_file = phrase)
                r = call(PROTECTION, 'decode', sealed, back + '2', key = hr, identity = ben)
                with open(back, 'rb') as fh:
                    same = fh.read() == plain
                say(ok(r16) and ok(r17) and same and r16.get('fingerprint') == P.fingerprint(key) and not ok(r) and not os.path.exists(back + '2'),
                    '%s: a file sealed with --key=<team key> opens for a holder and for nobody else' % s.name, why(r16, r17))
                r18 = call(PROTECTION, 'decode', sealed, back + '3', key_file = vault)
                say(ok(r18), '%s: the vault\'s copy of the key opens the same file without any person\'s key' % s.name, why(r18))

                # copies that were changed or exchanged
                other_vault = os.path.join(files, t + 'other.vault')
                r19 = keys('team', t + 'team-other', holders = [ana], out = other_vault)
                d19 = _read_yaml(os.path.join(r19.get('path', ''), '_desc.yaml'))
                theirs = _inside(r19.get('path', ''), (d19.get('holders') or [{}])[0].get('copy'))
                with open(copy, 'rb') as fh:
                    kept = fh.read()
                shutil.copyfile(theirs, copy)
                r = keys('open', hr, identity = ana, passphrase_file = phrase, into = {})
                swapped = not ok(r) and 'fingerprints differ' in str(r.get('error'))
                with open(copy, 'wb') as fh:
                    fh.write(kept[:-1] + bytes([kept[-1] ^ 1]))
                r = keys('open', hr, identity = ana, passphrase_file = phrase, into = {})
                changed = not ok(r)
                with open(copy, 'wb') as fh:
                    fh.write(kept)
                say(swapped and changed and ok(keys('open', hr, identity = ana, passphrase_file = phrase, into = {})),
                    '%s: a copy of another key in its place, and a changed copy, are noticed' % s.name)

                # a key from a vault kept here again
                r20 = keys('team', hr2, holders = [ben], key_file = vault)
                got = {}
                r21 = keys('open', hr2, identity = ben, into = got)
                say(ok(r20) and ok(r21) and got.get('key') == key and r20.get('fingerprint') == P.fingerprint(key),
                    '%s: a key taken from the vault\'s file is kept again, for other holders, with the same fingerprint' % s.name, why(r20, r21))

                # a file sealed FOR keys: public halves alone seal it, the readers are named inside it
                def same_as(path, data):
                    with open(path, 'rb') as fh:
                        return fh.read() == data

                eva = t + 'eva-key'
                keys('person', eva, who = 'Eva (made up)', no_passphrase = True)
                d4 = _read_yaml(os.path.join(r4['path'], '_desc.yaml'))
                say(len(_unb64(d4.get('public'))) == 32 and _unb64(d4.get('public')) == P.team_pair(s, key)[0] and r20.get('public') == d4.get('public') and
                    d4.get('public_fingerprint') == public_fingerprint(_unb64(d4.get('public'))),
                    '%s: a team\'s key has a public half, worked out from the key: the same key kept again has the same one' % s.name)

                for_team = os.path.join(files, t + 'for-team.fpk')
                r22 = call(PROTECTION, 'encode', src, for_team, **{'for': hr})
                with open(for_team, 'rb') as fh:
                    whole = fh.read()
                say(ok(r22) and whole.startswith(P.LOCK_MAGIC) and key.encode() not in whole and r22.get('for') == [r4['name']] and
                    not any(isinstance(v, str) and P.GENERATED.match(v) for v in r22.values()),
                    '%s: a file sealed with --for=<team key>: no identity, no passphrase, and no key in the answer' % s.name, why(r22))

                r23 = call(PROTECTION, 'decode', for_team, back + '4', identity = ana, passphrase_file = phrase)
                r = call(PROTECTION, 'decode', for_team, back + '5', identity = eva)
                r24 = call(PROTECTION, 'decode', for_team, back + '5', identity = ben)
                say(ok(r23) and same_as(back + '4', plain) and not ok(r) and 'not sealed for' in str(r.get('error')) and ok(r24) and same_as(back + '5', plain),
                    '%s: it opens for a holder of the team\'s key - also one who holds it under another name - and not for another person' % s.name,
                    why(r23, r24))

                r25 = call(PROTECTION, 'decode', for_team, back + '6', key_file = vault)
                r = call(PROTECTION, 'decode', for_team, back + '7', key_file = other_vault)
                say(ok(r25) and same_as(back + '6', plain) and not ok(r) and not os.path.exists(back + '7'),
                    '%s: the vault\'s copy of the team\'s key opens it; the key of another team does not' % s.name, why(r25))

                for_two = os.path.join(files, t + 'for-two.fpk')
                r26 = call(PROTECTION, 'encode', src, for_two, **{'for': [t + 'team-other', eva]})
                r27 = call(PROTECTION, 'decode', for_two, back + '8', identity = eva)
                r = call(PROTECTION, 'decode', for_two, back + '9', identity = ben)
                r28 = keys('give', t + 'team-other', ben, identity = ana, passphrase_file = phrase)
                r29 = call(PROTECTION, 'decode', for_two, back + '9', identity = ben)
                say(ok(r26) and len(r26.get('for') or []) == 2 and ok(r27) and same_as(back + '8', plain) and not ok(r) and ok(r28) and ok(r29) and
                    same_as(back + '9', plain),
                    '%s: sealed for a team and a person: the person opens it with their own key, and a member who joined the team later opens it too' % s.name,
                    why(r26, r27, r28, r29))

                seen = t + 'team-seen-from-here'
                r30 = keys('team', seen, public = d4.get('public'), team = 'HR, its key elsewhere (made up)')
                for_seen = os.path.join(files, t + 'for-seen.fpk')
                r31 = call(PROTECTION, 'encode', src, for_seen, **{'for': seen})
                r32 = call(PROTECTION, 'decode', for_seen, back + '10', identity = ana, passphrase_file = phrase)
                r = keys('open', seen, identity = ana, passphrase_file = phrase, into = {})
                say(ok(r30) and ok(r31) and ok(r32) and same_as(back + '10', plain) and not ok(r) and 'public half' in str(r.get('error')),
                    '%s: a team known by its public half alone: files are sealed for it, and open where the team\'s key is' % s.name, why(r30, r31, r32))

                # a team's key made before teams had a public half: said, then recorded once by a holder
                older = dict(_read_yaml(os.path.join(r20['path'], '_desc.yaml')))
                older.pop('public', None)
                older.pop('public_fingerprint', None)
                self.cm.utils.files.safe_write_file(os.path.join(r20['path'], '_desc.yaml'), older, sort_keys = False)
                r = call(PROTECTION, 'encode', src, for_seen + '2', **{'for': hr2})
                nothing = not os.path.exists(for_seen + '2')
                r33 = keys('team', hr2, public = True, identity = ben)
                r34 = call(PROTECTION, 'encode', src, for_seen + '2', **{'for': hr2})
                say(not ok(r) and '--public' in str(r.get('error')) and nothing and ok(r33) and r33.get('recorded') and
                    r33.get('public') == d4.get('public') and ok(r34),
                    '%s: a team\'s key without a recorded public half seals nothing until a holder records it (team <key> --public)' % s.name, why(r33, r34))

                # refusals: a key with --for, an output that is there, a changed and a cut file
                r = call(PROTECTION, 'encode', src, for_seen + '3', key_file = vault, **{'for': hr})
                r35 = call(PROTECTION, 'encode', src, for_team, **{'for': hr})
                r36 = call(PROTECTION, 'decode', for_team, back + '4', identity = ana, passphrase_file = phrase)
                with open(for_team, 'wb') as fh:
                    fh.write(whole[:-200] + bytes([whole[-200] ^ 1]) + whole[-199:])
                r37 = call(PROTECTION, 'decode', for_team, back + '11', identity = ana, passphrase_file = phrase)
                with open(for_team, 'wb') as fh:
                    fh.write(whole[:len(whole) // 2])
                r38 = call(PROTECTION, 'decode', for_team, back + '11', identity = ana, passphrase_file = phrase)
                with open(for_team, 'wb') as fh:
                    fh.write(whole[:60])
                r39 = call(PROTECTION, 'decode', for_team, back + '11', identity = ana, passphrase_file = phrase)
                with open(for_team, 'wb') as fh:
                    fh.write(whole)
                say(not ok(r) and not os.path.exists(for_seen + '3') and not ok(r35) and 'there already' in str(r35.get('error')) and
                    not ok(r36) and 'there already' in str(r36.get('error')) and not ok(r37) and not ok(r38) and not ok(r39) and
                    not os.path.exists(back + '11') and same_as(back + '4', plain) and not [n for n in os.listdir(files) if '.tmp-' in n],
                    '%s: refused - a key given with --for, an output that is there, a changed byte, a cut file: nothing is made or replaced' % s.name)

                if made_by_first and made_by_first[0] != s.name:
                    got = {}
                    r = keys('open', made_by_first[1], identity = made_by_first[2], passphrase_file = made_by_first[3], into = got)
                    say(ok(r) and got.get('key') == made_by_first[4], 'keys made through %s open through %s' % (made_by_first[0], s.name), why(r))
                if made_by_first is None:
                    made_by_first = (s.name, hr, ana, phrase, key)

            # the commands as a person types them: nothing they print holds a key
            os.environ.pop('CMETA_PROTECT_PROVIDER', None)
            name, hr, ana, phrase, key = made_by_first
            public = self._find(ana)[0]['desc']['public']
            printed = ''
            for words in (['protection.key', 'status'], ['protection.key', 'status', hr], ['protection.key', 'status', ana],
                          ['protection.key', 'open', hr, '--identity=' + ana, '--passphrase_file=' + phrase],
                          ['protection.key', 'open', hr, '--identity=' + ana, '--passphrase_file=' + phrase, '-j'],
                          ['protection.key', 'open', ana, '--passphrase_file=' + phrase, '-j'],
                          ['protection.key', 'team', hr, '--public'], ['protection.key', 'team', hr, '--public', '-j'],
                          ['protection', 'encode', os.path.join(files, name + '-plain.bin'), os.path.join(files, 'typed-for.fpk'), '--for=' + hr],
                          ['protection', 'info', os.path.join(files, 'typed-for.fpk')],
                          ['protection', 'decode', os.path.join(files, 'typed-for.fpk'), os.path.join(files, 'typed-for.back'),
                           '--identity=' + ana, '--passphrase_file=' + phrase],
                          ['protection.key', 'list'], ['protection.key', 'find', hr]):
                rc, out = cx(*words)
                printed += out
                if rc:
                    printed += '\nFAILED: cx %s (exit %d)' % (' '.join(words), rc)
            say('FAILED' not in printed and 'Traceback' not in printed and key not in printed and public in printed and
                'opens here with' in printed and P.fingerprint(key) in printed,
                'the commands typed by a person (status, open, team --public, encode --for, info, decode, list, find) print fingerprints and public halves, never a key',
                printed[-300:] if 'FAILED' in printed or 'Traceback' in printed else '')

            rc, out = cx('protection.key', 'open', hr, '--identity=' + ana)
            say(rc != 0 and 'passphrase' in out and 'Traceback' not in out, 'a typed command without a console does not wait for a passphrase: it says how to give one')

            fake = text_file('not-a-library.bin', 'this is not a library')
            rc, out = cx('protection.key', 'person', 'nobody-key', '--no_passphrase', env = {'CMETA_PROTECT_PROVIDER': 'ctypes', 'CMETA_LIBSODIUM': fake})
            say(rc != 0 and 'Traceback' not in out and 'libsodium' in out and not (keys('find', 'nobody-key').get('artifacts') or []),
                'without a libsodium a command says what gives one, makes nothing and does not crash')
        finally:
            if forced is None:
                os.environ.pop('CMETA_PROTECT_PROVIDER', None)
            else:
                os.environ['CMETA_PROTECT_PROVIDER'] = forced
            os.environ.pop(IDENTITY_ENV, None)

        failed = results.count(False)
        print('\n%d checks, %d failed (%s, through %s)' % (len(results), failed, sys.platform, ' and '.join(s.name for s in found)))
        r = {'return': 0, 'checks': len(results), 'failed': failed, 'through': [s.name for s in found]}
        if failed:
            r.update({'return': 1, 'error': '%d of %d checks of keys failed on this machine' % (failed, len(results))})
        return r
