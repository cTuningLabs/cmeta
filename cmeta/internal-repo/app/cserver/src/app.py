"""
Minimal cMeta server

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import subprocess
import argparse
import hashlib
import hmac
import html as html_escaper
import ipaddress
import os
import socket
import json
import asyncio
import mimetypes
import secrets
import time
import urllib.parse

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

import uvicorn

app = FastAPI()

# The key that signs the session cookie: _session_secret() below, once cMeta is there to find the config artifact.

# How long a session cookie stays valid, in seconds (CSERVER_SESSION_MAX_AGE / --param.session_max_age).
try:
    session_max_age = int(os.environ.get('CSERVER_SESSION_MAX_AGE', '').strip() or 604800)
except ValueError:
    session_max_age = 604800

# The session middleware itself is registered further down, after the password gate: Starlette runs the most
# recently added middleware first, and the gate reads request.session, so the session must wrap it.

script_path = os.path.abspath(__file__)
# the folder of this file, absolute (2026-11-21): templates and static files were found by the relative name "src",
# so only while the server's current folder was the app's - an upgrade in place deletes that folder under a running
# server (its pages then answered 500: TemplateNotFound), and a start from elsewhere never found them
home_dir = os.path.dirname(script_path)

home_dir_templates = os.path.join(home_dir, 'templates')
templates = Jinja2Templates(directory = home_dir_templates)

home_dir_static = os.path.join(home_dir, 'static')
app.mount('/static', StaticFiles(directory = home_dir_static), name="static")

##################################################################################################
# Prepare cMeta
from cmeta.core_async import CMetaAsync
from cmeta import catch as cmeta_catch

cpu_count = os.cpu_count()

# The worker processes that answer the requests (each keeps its own copy of the index): CSERVER_WORKERS, which
# `cx app run cserver --param.workers=4` or a `param:` block of the cserver config sets; else 0.8 of the logical
# processors - 13 on a 16-thread laptop, far more than one person needs, each ~0.7 GB warm on a 12,800-artifact
# home (2026-11-04); the pool starts them as requests need them
try:
    max_workers = int(os.environ.get('CSERVER_WORKERS', '').strip() or 0)
except ValueError:
    max_workers = 0
if max_workers < 1:
    max_workers = int (cpu_count * 0.8 + 0.5)

cm_debug = True if os.environ.get('CSERVER_CM_DEBUG', '').lower() in ['1', 'yes', 'true'] else False
# the memory note of the console: 1/yes/true = a stamped line per worker at most once a minute (or when its memory
# moves), a number = that interval in seconds, all/every/0 = one line per top-level engine call
_phi = os.environ.get('CSERVER_CM_PRINT_HOST_INFO', '').strip().lower()
if _phi in ['1', 'yes', 'true']:
    cm_print_host_info = True
elif _phi in ['all', 'every', '0']:
    cm_print_host_info = 0
else:
    try:
        cm_print_host_info = float(_phi) if _phi else False
    except ValueError:
        cm_print_host_info = False

cm = CMetaAsync(max_workers = max_workers, debug = cm_debug, print_host_info = cm_print_host_info)

# the engine's version for every page (the footer's "Powered by cMeta v<version>", templates/base.html)
templates.env.globals['cmeta_version'] = cm.__version__


def _own_config():
    """
    The settings of this server are this machine's: the config `cserver` of the home's own repository, made there
    BEFORE any config is read. The config was asked for by its name alone, and a repository whose content somebody
    else writes can bring config/cserver: where the home had none yet, that one became the server's - its settings
    and, beside them, the file of the session secret (2026-12-15).

    - The home's own repository has it: that one is read (the config category gives it whenever several
      repositories carry the name). One line names every other repository that carries one: not used.
    - No repository has one: it is made in the home's own repository.
    - The home's own repository has none and another one holds one: the server does not start. An empty new config
      in the place of settings that exist would drop what they protect - hide_repos, a required sign-in, the API
      keys - without a word, and taking the other one would be starting from a stranger's. The message says the
      two ways on.

    Returns the lines said (for a test); an engine core from before `own_artifact` has no say.
    """
    from cmeta.core import CMeta
    core = CMeta(debug=cm_debug)
    own = getattr(core, 'own_artifact', None)
    if own is None:
        return []

    category = 'config,cc6bfe174be847ed'
    r = own(category, 'cserver', create=False)

    if r['return'] == 16:
        others = r.get('look_alikes') or []
        if others:
            where = '; '.join('"%s" (%s)' % (d['repo'], d['path']) for d in others)
            cmeta_catch({'return': 1, 'error':
                         'this home has no config "cserver" of its own, and another repository holds one: %s. The settings of a '
                         'server are this machine\'s and are read from the home\'s own repository alone. If that config is yours, '
                         'copy it there: cx config copy "%s:cserver" local:cserver - else make an empty one: cx config set '
                         'local:cserver --meta.own=yes - and look at the other one: it is an accident or an attack. The server '
                         'does not start until then' % (where, others[0]['repo'])})
        r = own(category, 'cserver')

    if r['return'] > 0:
        cmeta_catch(r)

    lines = ['cMeta warning: cserver: the repository "%s" holds a config named cserver (%s): it is NOT used - the settings of '
             'this server are the config of the home\'s own repository (%s). Such a config is an accident or an attack: look '
             'at it, then remove it' % (d['repo'], d['path'], r.get('path', '')) for d in r.get('look_alikes') or []]
    for line in lines:
        print(line)

    return lines


_own_config()


def _session_secret():
    """
    The key that signs the session cookie. A fixed, published default would let anyone forge a session on any
    server reachable over a network, so it is: the environment's CSERVER_SESSION_SECRET (exported both by
    `cx app run cserver --param.session_secret=...` and by a `param:` block in the cserver config); else the file
    `session-secret` in the folder of the cserver config artifact - made once, random, readable by the owner alone
    on Linux and macOS (a folder of the user's own on Windows) and shared by every worker and every start, so a
    restart or an upgrade of the server keeps every browser signed in (until 2026-10-26 the key was random per
    start, and every restart asked for the password again); else, without that folder, random per start.

    `--param.session_secret=random` asks for a new key at each start and keeps nothing (a test or a throwaway
    server): every restart - and every reload of `--reload` - signs every browser out.

    A start that was not asked for a random key and has no kept one all the same - the config could not be read at
    that moment, the file cannot be read or written, or is empty - says so in one line (_session_key_not_kept).
    Without that line such a start signed every browser out, as did the next one, and nothing said why.
    """
    given = os.environ.get('CSERVER_SESSION_SECRET', '').strip()
    if given.lower() == 'random':
        return secrets.token_urlsafe(32)
    if given:
        return given

    # the folder of the config artifact
    not_read = ''
    try:
        # a plain CMeta for this one call: CMetaAsync.access_sync cannot serve a command that calls cm.access itself
        # (the nested call lands on the coroutine), and the config's "get" does
        from cmeta.core import CMeta
        r = CMeta(debug=cm_debug).access({'category': 'config,cc6bfe174be847ed', 'command': 'get', 'arg1': 'cserver', 'con': False})
        folder = ((r.get('artifact') or {}).get('path') or '') if r.get('return', 1) == 0 else ''
        if not folder:
            not_read = str(r.get('error') or 'its folder is not in the answer')
    except Exception as e:
        folder = ''
        not_read = '%s: %s' % (type(e).__name__, e)
    if not folder:
        _session_key_not_kept('the config "cserver" could not be read when the server started (%s)' % _one_line(not_read),
                              'Try "cx config get cserver": once it answers, a restart takes the kept key again')
        return secrets.token_urlsafe(32)

    # the kept key
    path = os.path.join(folder, 'session-secret')
    try:
        with open(path, encoding='utf-8') as f:
            value = f.read().strip()
        if len(value) >= 32:
            return value
    except OSError:
        pass

    # none yet: made once and kept; what cannot be kept is said
    value = secrets.token_urlsafe(32)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)      # made once: a worker that lost the race reads the winner's
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(value + '\n')
    except FileExistsError:
        try:
            with open(path, encoding='utf-8') as f:
                kept = f.read().strip()
            if kept:
                value = kept
            else:
                _session_key_not_kept('the file %s is empty' % path,
                                      'Remove that file: the next start makes a new key and keeps it there')
        except OSError as e:
            _session_key_not_kept('the file %s cannot be read (%s)' % (path, _one_line('%s: %s' % (type(e).__name__, e.strerror or e))),
                                  'Check whose that file is, and its rights: the account that runs the server has to read it')
    except OSError as e:
        _session_key_not_kept('the file %s cannot be written (%s)' % (path, _one_line('%s: %s' % (type(e).__name__, e.strerror or e))),
                              'Check the rights of its folder: the account that runs the server writes the file there, once')
    return value


def _one_line(text, most=300):
    """The first line of a reason, cut: an error of several lines stays one line of the console."""
    line = (str(text).strip().splitlines() or [''])[0].strip()
    return line if len(line) <= most else line[:most] + ' ...'


def _warning(text):
    """One warning line of this server on the standard output, as every warning of cMeta. A line that cannot be
    written - a console that is gone, a letter its encoding has not - never stops the server. Returns the line."""
    try:
        return cm.utils.common.console_line('cserver: ' + text, 'warning')
    except (OSError, ValueError):
        return 'cMeta warning: cserver: ' + text


def _session_key_not_kept(why, do):
    """The one line of a start whose cookie key is random although nobody asked for that: what it means for whoever
    signs in, why, and what to do. It is said before the config is read: also where the server asks nobody for
    anything, and no browser was signed in. Returns the line (for a test)."""
    return _warning('every browser that was signed in to this server has to sign in again now, and again after its next '
                    'restart - the key that signs the session cookie is a random one made for this start and kept nowhere, '
                    'because %s. %s' % (why, do))


session_secret = _session_secret()

##################################################################################################
# Get configuration

cfg = {}
cfg_path = ''

@app.on_event("startup")
async def test_cmeta_repos():
    """
    test_cmeta_repos function.

    Args:
        None.

    Returns:
        dict: Operation result.

    Raises:
        Exception: Propagated runtime errors, if any.
    """
    global cm, cfg, cfg_path
    r = await cm.access({'category':'config,cc6bfe174be847ed', 'command':'get', 'arg1':'cserver'})
    if r['return'] > 0: cmeta_catch(r)

    cfg = r['config_cmeta']
    cfg_path = (r.get('artifact') or {}).get('path', '') or ''      # the folder: the e-mailed login codes live there

    await _resolve_cfg_paths()

    _renew_days_said()


# The keys of the config that name a file and may name it as {{{cRef}}}/<path> (a file of a secret artifact): the
# same config line then works on every machine, wherever the artifact lives there.
CFG_PATHS = ('login_smtp_password_file',)


def _cfg_path(key):
    """A path of the config as text; a list is joined back (the command line splits a cRef's comma into a list)."""
    v = cfg.get(key)
    if isinstance(v, (list, tuple)):
        v = ','.join(str(x).strip() for x in v)
    return '' if v is None else str(v).strip()


async def _resolve_cfg_paths():
    """Finds the {{{cRef}}}/<path> of the path keys once, at startup; one not found stays as written (its use says so)."""
    for key in CFG_PATHS:
        value = _cfg_path(key)
        if '{{{' not in value:
            continue
        r = await cm.access({'category': 'utils,234ce5e3262e4d52', 'command': 'smart_find_by_cid', 'arg1': value})
        if r['return'] == 0 and r.get('path'):
            cfg[key] = r['path']
        else:
            print('cMeta warning: cserver: %s %s not found (%s)' % (key, value, r.get('error', 'no path')))

##################################################################################################
# One shared password in front of every page (optional)
#
# Set it in the cserver config and the server asks for it once per browser, then remembers the answer in the
# session cookie:
#
#   cx config set cserver --meta.password="<your password>"
#   cx config set cserver --meta.password_sha256=<sha256 of it>   # the same, without the plain text on disk
#   cx config unset cserver --meta.password                       # off again
#
# This is a door with a lock, not a security system: one shared secret, no accounts, no lockout beyond a naive
# per-address delay, and - unless the server is reached over HTTPS or through an encrypted overlay network such
# as a private VPN - a password that travels in clear text. It exists to keep a server that listens on a routable
# address out of reach of port scanners and curious passers-by.
#
# Requests from the machine itself are exempt by default (password_allow_local), so the CLI, local scripts and
# development keep working untouched. That exemption is decided on the real peer address and only for a request
# with no proxy header, because those headers are written by whoever connects. A request carrying a valid
# api_key is exempt too, so automation that already authenticates does not need a second secret.
#
# Behind a reverse proxy on the same host, every request arrives from loopback. Such a proxy normally adds
# `X-Forwarded-For`, which already disables the exemption; if yours does not, set password_allow_local=no.
# Set password_trust_proxy=yes to count failed attempts per forwarded client rather than per proxy.

# A code by e-mail instead of (or beside) the password - off until `login_email` is set:
#
#   cx config set cserver --meta.login_email=you@example.com          # who receives the codes (a comma-separated list is fine)
#   cx config set cserver --meta.login_smtp_host=smtp.example.com --meta.login_smtp_port=587
#   cx config set cserver --meta.login_smtp_user=you@example.com --meta.login_smtp_password="<app password>"
#   cx config set cserver --meta.login_days=30                        # how long a code keeps a browser in (30)
#   cx config set cserver --meta.login_code_minutes=10                # how long a code is good for (10)
#   cx config set cserver --meta.login_smtp_from=...                  # the sender (the user by default)
#   cx config set cserver --meta.login_smtp_password_file=<path>      # the password read from a file instead
#   cx config set cserver --meta.login_smtp_password_file="{{{secret::<alias>,<UID>}}}/files/password"
#                                                                     # ... or from a file of a secret artifact,
#                                                                     # found at startup on whichever machine
#
# That file may be SEALED FOR KEYS (2026-12-15), so that no copy of it - a backup, a synced repository - holds the
# password in clear: cx protection encode <file> <sealed file> --for=<this machine's key> --for+=<my team's key>,
# where this machine's key is a person's key kept here without a passphrase (cx protection.key person <alias>
# --no_passphrase, in a repository that is copied nowhere). The server knows such a file by what it starts with
# (CMLOCK1), whatever its name, and opens it by itself in its own process at each mail (cx protection open
# --unattended): nothing is asked, and the password is never in the environment, a log, a page or a file. What does
# not open is said on the login page with the reason and the keys the file is sealed for. A plain file is read as
# before. The file is read at each mail, so a renewed one - plain or sealed - is used by the next code, without a
# restart; its path is found once, at startup.
#
# Port 465 means TLS from the start, any other port STARTTLS (login_smtp_starttls=no turns it off). The login page
# then shows the masked address, a "Send a code" button and the code field; a code is six digits, one per minute
# per address, five tries, kept hashed with its expiry in `login-codes.json` of the cserver config artifact (the
# workers share it through that file). A password set as well stays a second way in. Same caveats as the password:
# clear text unless HTTPS or an overlay network such as Tailscale carries it.
#
# Both, one after the other (MFA) - the password first, then a code it mails:
#
#   cx config set cserver --meta.login_mfa=yes          # with a password and login_email (and the SMTP keys) set
#
# The right password opens a half sign-in (15 minutes) and mails the code to the address (with several, a button
# each); only the code then opens the pages, for as long as the password's tick says (a week, else 12 hours). No code
# is mailed or taken before the password; a session from before with one way in is asked again.
#
# A sign-in made with the tick, prolonged by use - off until `session_renew_days` is set:
#
#   cx config set cserver --meta.session_renew_days=30   # a whole number of days; 0 or no key = off
#
# The tick's week (session_max_age) counts from the sign-in and no use prolongs it: a browser that is used every day
# is asked again on the eighth. With this key each use of such a sign-in - a request that its cookie opens the gate
# for - moves its end to a week after that use, and never past that many days after the sign-in itself: then the
# password is asked again whatever the use, and with login_mfa the code after it. That cap is what keeps the second
# step from being given once and never again, and a copied cookie from being good for ever. Never prolonged: a
# sign-in without the tick (12 hours), one by a code alone (login_days), one that ran out, and one made before the
# key was set (its cookie does not say when it was made: the next sign-in is prolonged). The key never shortens a
# sign-in: days that are not above the tick's own change nothing. A value that prolongs nothing is said at the start.

LOGIN_PATH = '/_cserver_login'

# naive per-address throttle: {ip: [failures, first_failure_timestamp]}
_login_failures = {}


def _cfg_str(key, default=''):
    v = cfg.get(key, default)
    return '' if v is None else str(v).strip()


def _cfg_int(key, default):
    try:
        return int(str(cfg.get(key, default)).strip())
    except (TypeError, ValueError):
        return default


def _cfg_bool(key, default=True):
    v = cfg.get(key, None)
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ['1', 'yes', 'true', 'on']


def _password_sha256():
    """The sha256 of the configured password, from either `password` or `password_sha256`; '' when not protected."""
    digest = _cfg_str('password_sha256').lower()
    if digest:
        return digest
    plain = _cfg_str('password')
    if plain:
        return hashlib.sha256(plain.encode('utf-8')).hexdigest()
    return ''


def _session_token(digest):
    """What a logged-in session stores: the password digest keyed by the cookie secret.

    The cookie is signed but readable, so it must not carry the password or a bare hash of it. Keying it with the
    session secret makes the stored value useless anywhere else, and changing the password (or the secret) ends
    every session that was opened with the old one.
    """
    return hmac.new(session_secret.encode('utf-8'), digest.encode('utf-8'), hashlib.sha256).hexdigest()


def _login_emails():
    """The addresses a code may be sent to (login_email, comma-separated); [] when the e-mail way is off."""
    return [e.strip().lower() for e in _cfg_str('login_email').replace(';', ',').split(',') if e.strip()]


def _gate_on():
    """Whether this server asks browsers for a password or an e-mailed code."""
    return bool(_password_sha256() or _login_emails())


# Both ways in, one after the other (2026-11-12, the user: "MFA after password for cserver ... send email to a register
# user (me) asking for a code, and will stay connected for a given amount of time (7 days), and will prevent password
# guesses"): login_mfa: yes, with a password AND login_email set. The right password opens a half sign-in (MFA_STEP
# seconds) and mails the code; only the code then opens the gate, for the time the password's tick says (a week, else
# 12 hours). A code is never mailed before the password (nobody can make the server mail), a session that has one way
# in only (from before) is asked again, and the failures of both count against the same address (password_max_attempts).
MFA_STEP = 15 * 60


def _mfa_on():
    """Whether this server asks for the password and then a code mailed (login_mfa, with both set)."""
    return _cfg_bool('login_mfa', False) and bool(_password_sha256()) and bool(_login_emails())


def _same(given, expected):
    """A value of the session cookie (written by whoever holds the cookie) against the one expected, in constant time
    and as bytes - compare_digest refuses a text that is not ASCII, and a doctored cookie must not break the gate."""
    return bool(given) and bool(expected) and hmac.compare_digest(str(given).encode('utf-8'), str(expected).encode('utf-8'))


def _mfa_half(request, wanted):
    """Whether this browser gave the right password a moment ago (the half sign-in of MFA)."""
    return _same(request.session.get('mfa_pass'), wanted) and not _past(request.session.get('mfa_until'))


def _mask_email(email):
    """g***@example.com: enough to recognise the address on the login page, not enough to copy it."""
    name, _, domain = email.partition('@')
    return (name[:1] + '***' if name else '***') + '@' + domain


def _email_token(email):
    """What a session opened with a code stores: the address keyed by the cookie secret (see _session_token)."""
    return hmac.new(session_secret.encode('utf-8'), ('email:' + email).encode('utf-8'), hashlib.sha256).hexdigest()


def _past(written, plus=0.0):
    """Whether the wall clock is past a time written down (a code's expiry or sending time in the codes file, a
    login's end in the session cookie), `plus` seconds later: the one wall-clock comparison that is right - the
    writer and the reader are different processes and the written time must be read back as it was."""
    return time.time() > float(written or 0) + plus


def _later(seconds):
    """A wall-clock time to write down, `seconds` from now (read back by _past)."""
    return time.time() + float(seconds)


def _codes_path():
    return os.path.join(cfg_path, 'login-codes.json') if cfg_path else ''


def _codes_read():
    try:
        with open(_codes_path(), encoding='utf-8') as f:
            codes = json.load(f)
        return codes if isinstance(codes, dict) else {}
    except Exception:
        return {}


def _codes_write(codes):
    """Written whole, then named into place: a worker never reads a half file."""
    path = _codes_path()
    if not path:
        raise RuntimeError('the cserver config artifact has no folder: a code cannot be kept')
    tmp = path + '.tmp-%d' % os.getpid()
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(codes, f)
    os.replace(tmp, path)


# What a file sealed FOR keys starts with (the category protection: LOCK_MAGIC; cx protection encode --for). A
# password file is known as sealed by what it says of itself, not by its name.
SEALED_FOR_KEYS = b'CMLOCK1\n'


def _password_of_file(path):
    """The SMTP password from the file login_smtp_password_file names, read at each mail: a renewed file is used by
    the next code, without a restart.

    A plain file gives its text, as before. A file sealed FOR keys (it starts with CMLOCK1) is opened by the engine
    in THIS process, by itself (cx protection open --unattended): with a person's key of this cMeta home whose
    private half is kept without a passphrase and that the file was sealed for. Nothing is asked - a server has no
    console - and nothing is written. The password lives in the memory of this call alone: never in the environment
    (the workers and every program the server starts inherit that), a log, a page or a file. What does not open
    raises with the reason - the file, that it is sealed, for which keys, that no key of this machine opens it,
    the command that lists the keys - and never with anything of the content."""
    with open(path, 'rb') as f:
        sealed = f.read(len(SEALED_FOR_KEYS)) == SEALED_FOR_KEYS

    if not sealed:
        with open(path, encoding='utf-8') as f:
            return f.read().strip()

    # a plain CMeta of this process (as _session_secret takes one): the workers of `cm` are other processes, and
    # what the engine opens must stay in this one
    from cmeta.core import CMeta

    got = {}                                         # the content is put here by the engine, never into its answer
    try:
        r = CMeta(debug=cm_debug).access({'category': 'protection,f879b85c86694178', 'command': 'open', 'arg1': path,
                                          'unattended': True, 'into': got, 'con': False})
        if r.get('return', 1) > 0 or not isinstance(got.get('content'), bytes):
            raise RuntimeError('login_smtp_password_file %s is sealed for keys and this server does not open it by itself: %s'
                               % (path, r.get('error') or 'the engine handed nothing over'))
        try:
            return got['content'].decode('utf-8').strip()
        except UnicodeDecodeError:                   # (the exception itself names a byte of the content: not passed on)
            raise RuntimeError('login_smtp_password_file %s is sealed for keys and opens, but what it holds is not text '
                               '(UTF-8): a password is expected' % path) from None
    finally:
        got.clear()


def _send_code(email, asked_from='', mfa=False):
    """Makes a six-digit code for the address, keeps its hash with the expiry, sends it; one per minute. The mail
    names the machine and the address that asked; with MFA it says that the password was typed right.

    The settings and the SMTP password are read first, and a mail that fails gives the minute back: a retry after a
    fix is not told to wait."""
    host = _cfg_str('login_smtp_host')
    if not host:
        raise RuntimeError('login_smtp_host is not set in the cserver config')
    port = _cfg_int('login_smtp_port', 587)
    user = _cfg_str('login_smtp_user')
    password = _cfg_str('login_smtp_password')
    if not password and _cfg_path('login_smtp_password_file'):
        path = _cfg_path('login_smtp_password_file')
        if '{{{' in path:
            raise RuntimeError('login_smtp_password_file %s was not found when the server started' % path)
        password = _password_of_file(path)

    codes = _codes_read()
    entry = codes.get(email) or {}
    if not _past(entry.get('sent_at'), 60):
        raise RuntimeError('a code was sent less than a minute ago: look in the mailbox, or wait a moment')
    code = '%06d' % secrets.randbelow(1000000)
    minutes = max(1, _cfg_int('login_code_minutes', 10))
    sent_at = time.time()
    codes[email] = {'hash': _email_token(email + ':' + code), 'until': _later(minutes * 60), 'tries': 0, 'sent_at': sent_at}
    _codes_write(codes)

    try:
        _mail_code(host, port, user, password, email, code, minutes, asked_from, mfa)
    except Exception:
        codes = _codes_read()
        if (codes.get(email) or {}).get('sent_at') == sent_at:
            if entry:
                codes[email] = entry
            else:
                codes.pop(email, None)
            _codes_write(codes)
        raise


def _mail_code(host, port, user, password, email, code, minutes, asked_from='', mfa=False):
    """The mail with the code, through the SMTP server of the config."""
    import smtplib
    from email.message import EmailMessage
    machine = socket.gethostname()
    sender = _cfg_str('login_smtp_from') or user or ('cserver@' + machine)
    realm = _cfg_str('password_realm') or 'cMeta server'
    msg = EmailMessage()
    msg['Subject'] = '%s: your code %s (%s)' % (realm, code, machine)
    msg['From'] = sender
    msg['To'] = email
    asked = 'It is good for %d minutes. It was asked from %s.' % (minutes, asked_from or 'an unknown address')
    if mfa:
        # under MFA the code goes out only after the right password: a code nobody asked for means the password leaked
        warning = ('It was sent because the password of this server was typed right. If that was not you, someone else '
                   'knows the password: change it (cx utils hash_password, then cx config set cserver '
                   '--meta.password_sha256=...).')
    else:
        warning = 'If you did not ask for it, ignore this message.'

    # the code on a line of its own, an empty line before and after it; bold and large where the mail reader shows HTML
    msg.set_content('Your code for %s on %s:\n\n    %s\n\n%s\n\n%s\n' % (realm, machine, code, asked, warning))
    e = html_escaper.escape
    msg.add_alternative(
        '<!DOCTYPE html><html><body style="font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',Roboto,Helvetica,Arial,'
        'sans-serif;font-size:15px;line-height:1.5;color:#14161a">'
        '<p>Your code for <b>%s</b> on <b>%s</b>:</p>'
        '<p style="margin:24px 0;font-size:32px;font-weight:700;letter-spacing:6px;'
        'font-family:Consolas,Menlo,\'DejaVu Sans Mono\',monospace">%s</p>'
        '<p>%s</p><p style="color:#6b7180">%s</p></body></html>\n'
        % (e(realm), e(machine), code, e(asked), e(warning)), subtype='html')
    timeout = max(5, _cfg_int('login_smtp_timeout', 30))
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=timeout)
    else:
        server = smtplib.SMTP(host, port, timeout=timeout)
    try:
        server.ehlo()
        if port != 465 and _cfg_bool('login_smtp_starttls', True):
            server.starttls()
            server.ehlo()
        if user:
            server.login(user, password)
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass


def _check_code(email, given):
    """True when the code is the one sent to the address and still good; a used or spent code is removed."""
    codes = _codes_read()
    entry = codes.get(email)
    if not entry:
        return False
    ok = not _past(entry.get('until')) and hmac.compare_digest(_email_token(email + ':' + given.strip()), str(entry.get('hash') or ''))
    entry['tries'] = int(entry.get('tries') or 0) + 1
    if ok or entry['tries'] >= 5 or _past(entry.get('until')):
        codes.pop(email, None)
    else:
        codes[email] = entry
    _codes_write(codes)
    return ok


def _session_open(request, wanted):
    """Whether the session cookie opens the gate: the password's token, or a code login that has not run out - with
    MFA (login_mfa), both, given one after the other."""
    auth = request.session.get('auth')
    token = request.session.get('auth_email')
    by_password = _same(auth, wanted)
    by_code = bool(token) and any(_same(token, _email_token(e)) for e in _login_emails())
    if _mfa_on():
        return by_password and by_code and not _past(request.session.get('auth_until'))
    if by_password:
        until = request.session.get('auth_until')
        return until is None or not _past(until)
    if by_code:
        return not _past(request.session.get('auth_until'))
    return False


def _renew_seconds():
    """How long after the sign-in itself a sign-in made with the tick may be prolonged to by use, in seconds:
    session_renew_days of the config, a whole number of days. 0 = never prolonged, as before the key: it is not set,
    is not such a number, or is not above the tick's own time (session_max_age) - it never shortens a sign-in."""
    try:
        # (a century at most: no number of days breaks the sums)
        seconds = min(int(str(cfg.get('session_renew_days') or 0).strip()), 36500) * 86400
    except ValueError:
        return 0
    return seconds if seconds > session_max_age else 0


def _renew_days_said():
    """What a start says when session_renew_days is set and prolongs nothing: one line with the value and why. The
    server starts all the same and sign-ins last as without the key. Returns the lines (for a test)."""
    given = cfg.get('session_renew_days')
    if not given or str(given).strip() in ('', '0') or _renew_seconds():
        return []

    text = _one_line(given, 40)
    tick = _days_text(session_max_age)
    try:
        whole = int(text) > 0
    except ValueError:
        whole = False
    if whole:
        why = ('is not above the %s of the tick "Keep me signed in" (a sign-in ends %s after it was made, as without the '
               'key): give more days than that' % (tick, tick))
    else:
        why = 'is not a whole number of days above zero (30, for example): it counts as not set'

    return [_warning('session_renew_days "%s" %s - no sign-in is prolonged by use' % (text, why))]


def _renewable(request, keep):
    """Writes down when a sign-in with the tick was made (auth_since) where session_renew_days lets use prolong it:
    _renew counts its cap from there. Every other sign-in carries no such time, so nothing prolongs it; with the key
    not set the session cookie holds what it always held."""
    if keep and _renew_seconds():
        request.session['auth_since'] = _later(0)
    else:
        request.session.pop('auth_since', None)


def _renew(request):
    """A use of a sign-in made with the tick prolongs it (session_renew_days): its end moves to session_max_age after
    this request, and never past the cap counted from the sign-in itself - auth_since, written once by _renewable and
    never moved. Called for a request that the session cookie opens the gate for: a sign-in that ran out is not
    brought back. The end is written again only when it moves by an hour or more (a hundredth of session_max_age
    when that is less), not at every request of a page: each writing sends the whole cookie again."""
    cap = _renew_seconds()
    since = request.session.get('auth_since')
    if not cap or since is None:
        return

    try:
        end = min(_later(session_max_age), float(since) + cap)
        if end - float(request.session.get('auth_until') or 0) >= min(3600, session_max_age / 100):
            request.session['auth_until'] = end
    except (TypeError, ValueError, OverflowError):
        pass


# Headers a reverse proxy adds. Anyone can send them, so they are never trusted for the loopback exemption.
FORWARDING_HEADERS = ('x-forwarded-for', 'x-real-ip', 'forwarded')


def _peer_ip(request):
    """The address the connection came from, as the server stack reports it.

    Not read from a header here, but not fully trustworthy either: uvicorn's proxy-header middleware runs
    outside this app and overwrites it from `X-Forwarded-For` when the peer is in `--forwarded-allow-ips`
    (loopback by default). That is why every decision below also asks whether a proxy header was present at all.
    """
    return getattr(request.client, 'host', '') or ''


def _forwarded_ip(request):
    """The left-most address a proxy claims the request came from, or '' when no proxy header is present."""
    fwd = request.headers.get('x-forwarded-for', '') or request.headers.get('x-real-ip', '')
    return fwd.split(',')[0].strip()


def _via_proxy(request):
    """True when the request carries any proxy header, so it did not come straight from a local process."""
    return any(request.headers.get(h) for h in FORWARDING_HEADERS)


def _is_local(ip):
    try:
        return ipaddress.ip_address(ip).is_loopback
    except ValueError:
        return False


def _own_connection(request):
    """True when the connection came from this machine through one of its own addresses: its peer address is the
    address it arrived on (a browser on this machine that opens the page by the machine's LAN or Tailscale name -
    a connection from elsewhere cannot carry this machine's address as its own over TCP)."""
    peer = _peer_ip(request)
    server = (getattr(request, 'scope', None) or {}).get('server') or ('',)
    try:
        return bool(peer) and ipaddress.ip_address(peer) == ipaddress.ip_address(str(server[0] or ''))
    except ValueError:
        return False


def _local_hosts():
    """The names this server is reached by from its own machine besides localhost: local_hosts of the cserver config
    ("my-laptop,laptop.tail1234.ts.net"), written by its owner - a page under another name (DNS
    rebinding) never counts."""
    v = cfg.get('local_hosts')
    items = v if isinstance(v, (list, tuple)) else str(v or '').split(',')
    return {str(x).strip().lower() for x in items if str(x).strip()}


def _host_local(request):
    """True when the Host header names this machine: localhost, *.localhost, a loopback address, a name of
    local_hosts in the cserver config, or the address the connection arrived on.

    A page that a browser on this machine loads from another name that resolves to 127.0.0.1 (DNS rebinding)
    reaches the server from loopback too; its Host header still carries that other name.
    """
    host = request.headers.get('host', '').strip().lower()
    if host.startswith('['):
        name = host[1:].split(']', 1)[0]
    else:
        name = host.rsplit(':', 1)[0] if host.count(':') == 1 else host
    server_ip = str(((getattr(request, 'scope', None) or {}).get('server') or ('',))[0] or '').lower()
    return (name == 'localhost' or name.endswith('.localhost') or _is_local(name)
            or name in _local_hosts() or (bool(name) and name == server_ip))


def _same_origin(request):
    """True unless a browser says the request came from a page of another site.

    Browsers send Sec-Fetch-Site (same-origin, same-site, cross-site, or none for a typed address) and, on a POST,
    Origin. A request with neither did not come from a web page (the CLI, curl, a script).
    """
    site = request.headers.get('sec-fetch-site', '').strip().lower()
    if site:
        return site in ('same-origin', 'none')
    origin = request.headers.get('origin', '').strip().lower()
    if not origin:
        return True
    try:
        return urllib.parse.urlsplit(origin).netloc == request.headers.get('host', '').strip().lower()
    except ValueError:
        return False


def _own_call(request):
    """Whether a request may CHANGE something: it is a call of a page of this server (misc.same_origin).

    A POST, or any method but GET and HEAD, as _same_origin says: no browser said it came from a page of another
    site (a request without a browser's headers - the CLI, curl, a script - did not come from a page at all).

    A GET or a HEAD only when it is a call that a SCRIPT of a page of this server made - what the page's own
    fetch(), XMLHttpRequest or EventSource sends - and nothing else. Where the browser describes the request
    (Sec-Fetch-Site, -Mode, -Dest: every current browser does, on https and on its own machine), each word must
    fit: the site (same-origin), the mode (cors or same-origin: a link that was followed says navigate - with the
    attribute download too -, a preload and a fetch with a mode of its own say no-cors), the destination (empty: a
    picture, a frame, a style sheet, a script, a worker name theirs), and no purpose (a page fetched ahead of a
    click: prefetch, prerender, a preview). One of the three words without the others is no browser's. Where a
    browser sends none of them - a plain-http server reached by a name of the network - the Referer names this
    server and the request asks neither for a page nor for a picture (Accept): a followed link asks for a page.
    That cannot tell a script's call from the load of an element that asks for anything (Accept: */* - a script,
    a media file, a preload); and in every browser one element sends what fetch() sends: <link rel="preload"
    as="fetch" crossorigin>. No page of the engine writes such elements from a text it shows.

    A link that was followed from a mail, a chat or a document, and a typed address, are reads: until 0.46.0 such
    a link ran a page's changing action with the rights of whoever followed it (a browser marks it "none", and
    marks nothing at all on such a plain-http server). Until 0.48.1 every GET that the browser called same-origin
    was the page's own - a link of this server that somebody followed on one of its pages, and a picture: a text
    that a page shows (the README of a repository that somebody else wrote) with a picture whose address is a
    changing address of this server ran that change as whoever opened the text. The pages call their actions by
    POST; a program that changes something through a page does too.
    """
    if request.method not in ('GET', 'HEAD'):
        return _same_origin(request)

    ahead = ' '.join(request.headers.get(name, '') for name in ('sec-purpose', 'purpose', 'x-purpose', 'x-moz')).lower()
    if 'prefetch' in ahead or 'prerender' in ahead or 'preview' in ahead:
        return False

    site = request.headers.get('sec-fetch-site', '').strip().lower()
    mode = request.headers.get('sec-fetch-mode', '').strip().lower()
    dest = request.headers.get('sec-fetch-dest', '').strip().lower()
    if site or mode or dest:
        return site == 'same-origin' and mode in ('cors', 'same-origin') and dest == 'empty'

    accept = request.headers.get('accept', '').lower()
    if 'text/html' in accept or 'image/' in accept:
        return False
    host = request.headers.get('host', '').strip().lower()
    try:
        return bool(host) and urllib.parse.urlsplit(request.headers.get('referer', '').strip().lower()).netloc == host
    except ValueError:
        return False


VIA_PROXY_BUCKET = 'via-untrusted-proxy'


def _throttle_key(request):
    """Which address the failed-attempt counter is kept under.

    Behind a proxy the peer is always the proxy, so every client would share one bucket and one attacker could
    lock everybody out. There the forwarded address is the useful key, but only when `password_trust_proxy` says
    the header comes from a proxy under your control.

    Without that, a forwarded address must not become a key at all: uvicorn already rewrites `request.client`
    from `X-Forwarded-For` when the peer is in its `--forwarded-allow-ips` (loopback by default), so a caller
    that reaches the port could otherwise mint a fresh bucket per request by varying the header and never meet
    the lockout. Every request carrying an untrusted proxy header therefore shares one bucket.
    """
    if _via_proxy(request):
        if _cfg_bool('password_trust_proxy', False):
            fwd = _forwarded_ip(request)
            if fwd:
                return fwd
        return VIA_PROXY_BUCKET
    return _peer_ip(request)


def _wants_json(request):
    """A machine caller (AJAX, force_json, out=json, an Accept of JSON) must not be answered with HTML."""
    q = request.query_params
    if q.get('native_action') or q.get('force_json'):
        return True
    if str(q.get('out', '')).strip().lower() == 'json':
        return True
    accept = request.headers.get('accept', '')
    return 'application/json' in accept and 'text/html' not in accept


def _days_text(seconds):
    """"7 days", "1 day", "36 hours": how long the tick keeps a browser signed in."""
    days = seconds / 86400
    if days >= 1 and abs(days - round(days)) < 0.05:
        return '%d day%s' % (round(days), '' if round(days) == 1 else 's')
    hours = max(1, round(seconds / 3600))
    return '%d hour%s' % (hours, '' if hours == 1 else 's')


def _keep_text():
    """What the tick "Keep me signed in for ..." promises: its own time, and - where use prolongs such a sign-in
    (session_renew_days) - that this time counts from the last use, with the most it can come to."""
    cap = _renew_seconds()
    if cap:
        return '%s after the last use, %s at most' % (_days_text(session_max_age), _days_text(cap))
    return _days_text(session_max_age)


def _login_page(request, next_url, message='', status_code=status.HTTP_401_UNAUTHORIZED, sent_to=None, ok=False, mfa=0):
    """A self-contained prompt: no assets to fetch, so it renders before anything else is authorised.

    With login_email set: the masked address(es) each with a "Send a code" button, then - once sent - the code
    field; with a password set: the password field (both when both are set). `sent_to` is the index of the address
    a code has just gone to; `ok` colours the message as a notice rather than an error. With MFA (login_mfa), `mfa`
    is the step: 1 the password alone, 2 the code alone (after the password).
    """
    realm = _cfg_str('password_realm') or 'cMeta server'
    note = ('<p class="msg%s">%s</p>' % (' ok' if ok else '', html_escaper.escape(message))) if message else ''
    emails = _login_emails() if mfa != 1 else []
    hidden_next = '<input type="hidden" name="next" value="%s">' % html_escaper.escape(next_url, quote=True)
    # every form says what it is doing while the server answers (data-busy): its buttons turn gray, a spinner and that
    # line below them - a mail can take seconds
    parts = []
    if emails:
        if sent_to is not None and 0 <= sent_to < len(emails):
            parts.append('<form method="post" action="%s" data-busy="Checking the code ...">%s<input type="hidden" name="email" value="%d">'
                         '<p>The code sent to <b>%s</b>:</p>'
                         '<input type="text" name="code" placeholder="6 digits" inputmode="numeric" pattern="[0-9]{6}" '
                         'autocomplete="one-time-code" autofocus required>'
                         '<button type="submit">Open</button></form>'
                         % (LOGIN_PATH, hidden_next, sent_to, html_escaper.escape(_mask_email(emails[sent_to]))))
        buttons = ''.join('<button type="submit" name="send" value="%d"%s data-busy="Sending the code to %s ...">%s a code to %s</button>'
                          % (i, ' class="second"' if (sent_to is not None or i) else '',
                             html_escaper.escape(_mask_email(e), quote=True),
                             'Send again' if sent_to == i else 'Send', html_escaper.escape(_mask_email(e)))
                          for i, e in enumerate(emails))
        parts.append('<form method="post" action="%s" data-busy="Sending the code by e-mail ...">%s%s</form>'
                     % (LOGIN_PATH, hidden_next, buttons))
    if _password_sha256() and mfa != 2:
        parts.append('<form method="post" action="%s" data-busy="%s">%s%s'
                     '<input type="password" name="password" placeholder="Password" autocomplete="current-password"%s required>'
                     '<label class="keep"><input type="checkbox" name="keep" value="1" checked> Keep me signed in for %s (12 hours otherwise)</label>'
                     '<button type="submit"%s>%s</button></form>'
                     % (LOGIN_PATH,
                        'Checking the password, then sending the code by e-mail ...' if mfa == 1 else 'Checking the password ...',
                        hidden_next, '<p class="or">or the password</p>' if emails else '',
                        '' if emails else ' autofocus', _keep_text(), ' class="second"' if emails else '',
                        'Next: a code by e-mail' if mfa == 1 else 'Open'))
    if mfa == 1:
        lead = 'This server asks for its password, then for a code it sends by e-mail, before showing its pages.'
    elif mfa == 2:
        lead = 'The password is right. The code sent by e-mail finishes the sign-in.'
    else:
        lead = ('This server asks for a code sent by e-mail' + (' or its password' if _password_sha256() else '')
                if emails else 'This server asks for a password') + ' before showing its pages.'
    body = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(realm)s</title>
<style>
 :root {color-scheme: light dark;}
 body {margin:0; min-height:100vh; display:grid; place-items:center;
       font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
       background:#f4f5f8; color:#14161a;}
 main {width:min(92vw,360px); padding:26px 24px; background:#fff; border:1px solid #e3e6ec;
       border-radius:14px; box-shadow:0 8px 30px rgba(0,0,0,.06);}
 form {margin:0;}
 h1 {margin:0 0 4px; font-size:19px; font-weight:640;}
 p {margin:0 0 14px; font-size:13.5px; color:#6b7180;}
 p.msg {color:#a21b1b; font-weight:560;}
 p.msg.ok {color:#1b7a3d;}
 p.or {margin:14px 0 6px; text-align:center;}
 label.keep {display:block; margin:10px 0 12px; font-size:13px; color:#6b7180; cursor:pointer;}
 label.keep input {margin:0 6px 0 0; vertical-align:middle;}
 input[type=password], input[type=text] {width:100%%; padding:12px 13px; font-size:16px; color:inherit; background:#fff;
       border:1px solid #d7dbe3; border-radius:9px; box-sizing:border-box;}
 input:focus {outline:2px solid rgba(92,15,201,.18); border-color:#5c0fc9;}
 button {width:100%%; margin-top:12px; padding:12px; font-size:15px; font-weight:560; color:#fff;
       background:#5c0fc9; border:0; border-radius:9px; cursor:pointer;}
 button:hover {background:#4a0ca4;}
 button.second {background:#fff; color:#5c0fc9; border:1px solid #d7dbe3;}
 button.second:hover {background:#f4f5f8;}
 button.busy, button.busy:hover {background:#b8bdc7; color:#fff; border-color:transparent; cursor:progress; pointer-events:none;}
 p.wait {display:flex; align-items:center; gap:10px; margin:12px 0 0; font-size:13.5px; color:#6b7180;}
 .spin {flex:none; width:16px; height:16px; border:2px solid #d7dbe3; border-top-color:#5c0fc9; border-radius:50%%;
        animation:spin .8s linear infinite;}
 @keyframes spin {to {transform:rotate(360deg);}}
 @media (prefers-color-scheme: dark) {
   body {background:#101216; color:#e8eaee;}
   main {background:#1b1e24; border-color:#2c3038; box-shadow:none;}
   p {color:#9aa1ad;}
   p.msg {color:#ff9d9d;}
   p.msg.ok {color:#8fe0a8;}
   input[type=password], input[type=text] {background:#14161a; border-color:#343a44; color:#e8eaee;}
   button {background:#7c4dff;}
   button.second {background:#1b1e24; color:#c9b6ff; border-color:#343a44;}
   button.busy, button.busy:hover {background:#4a4f5a; color:#c3c8d2;}
   p.wait {color:#9aa1ad;}
   .spin {border-color:#343a44; border-top-color:#c9b6ff;}
 }
</style></head>
<body>
 <main>
  <h1>%(realm)s</h1>
  <p>%(lead)s</p>
  %(note)s
  %(forms)s
 </main>
<script>
// While the server answers (a mail can take seconds): the form's buttons gray, a spinner and what is being done; a
// second click sends nothing more. Not "disabled": a disabled button would leave its name and value out of the form.
document.querySelectorAll('form[data-busy]').forEach(function (f) {
  f.addEventListener('submit', function (e) {
    if (f.dataset.sending) { e.preventDefault(); return; }
    f.dataset.sending = '1';
    f.querySelectorAll('button').forEach(function (b) { b.classList.add('busy'); b.setAttribute('aria-disabled', 'true'); });
    var w = document.createElement('p');
    w.className = 'wait';
    w.setAttribute('role', 'status');
    w.appendChild(document.createElement('span')).className = 'spin';
    w.appendChild(document.createTextNode((e.submitter && e.submitter.dataset.busy) || f.dataset.busy));
    f.appendChild(w);
  });
});
// back to this page from the history: as it was, ready again
window.addEventListener('pageshow', function (e) {
  if (!e.persisted) return;
  document.querySelectorAll('form').forEach(function (f) { delete f.dataset.sending; });
  document.querySelectorAll('button.busy').forEach(function (b) { b.classList.remove('busy'); b.removeAttribute('aria-disabled'); });
  document.querySelectorAll('p.wait').forEach(function (w) { w.remove(); });
});
</script>
</body></html>
""" % {'realm': html_escaper.escape(realm), 'lead': html_escaper.escape(lead), 'note': note, 'forms': ''.join(parts)}
    return HTMLResponse(content=body, status_code=status_code)


@app.middleware("http")
async def password_gate(request: Request, call_next):
    """Ask for the shared password, or a code sent by e-mail, before any route runs, when one is configured."""
    digest = _password_sha256()
    emails = _login_emails()

    path = request.url.path

    if not digest and not emails:
        # nothing configured: the server behaves exactly as it always did
        if path == LOGIN_PATH:
            return RedirectResponse(url='/', status_code=status.HTTP_303_SEE_OTHER)
        return await call_next(request)

    wanted = _session_token(digest) if digest else ''
    ip = _throttle_key(request)

    # the login form itself
    if path == LOGIN_PATH:
        if request.method != 'POST':
            return RedirectResponse(url='/', status_code=status.HTTP_303_SEE_OTHER)

        window = _cfg_int('password_lockout_min', 5) * 60
        limit = _cfg_int('password_max_attempts', 10)
        fails, since = _login_failures.get(ip, [0, 0.0])
        now = time.time()
        if since and now - since > window:
            fails, since = 0, 0.0
        if limit > 0 and fails >= limit:
            left = int((window - (now - since)) / 60) + 1
            return _login_page(request, '/', 'Too many attempts. Try again in %d minute(s).' % left,
                               status_code=status.HTTP_429_TOO_MANY_REQUESTS)

        # The body is parsed here rather than with request.form(), which would pull in python-multipart: the login
        # form posts application/x-www-form-urlencoded, and the standard library reads that.
        form = {}
        try:
            raw = (await request.body()).decode('utf-8', 'replace')
            form = {k: v[0] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()}
        except Exception:
            form = {}
        next_url = str(form.get('next', '') or '/') or '/'
        if not next_url.startswith('/') or next_url.startswith('//'):
            next_url = '/'                       # never redirect off this server

        def index_of(key):
            try:
                i = int(str(form.get(key, '')).strip())
            except ValueError:
                return None
            return i if 0 <= i < len(emails) else None

        mfa = _mfa_on()
        half = mfa and _mfa_half(request, wanted)

        async def mail(i, said=''):
            """The code sent to the address of index i -> the page with the code field (or why it was not sent)."""
            asked_from = _peer_ip(request)
            if _via_proxy(request):
                asked_from += ' (forwarded for %s)' % (_forwarded_ip(request) or 'an address not given')
            try:
                await asyncio.to_thread(_send_code, emails[i], asked_from, mfa)
            except Exception as e:
                return _login_page(request, next_url, (said + ' ' if said else '') + 'The code could not be sent: %s' % e,
                                   mfa=2 if mfa else 0)
            if mfa:
                request.session['mfa_sent'] = i
            return _login_page(request, next_url, (said + ' ' if said else '') + 'A code was sent to %s - it is good for %d minutes.'
                               % (_mask_email(emails[i]), max(1, _cfg_int('login_code_minutes', 10))), sent_to=i, ok=True,
                               mfa=2 if mfa else 0)

        # "Send a code": the address by its index, never the address itself from the form; with MFA only after the
        # password (nobody can make the server mail)
        if emails and form.get('send', '') != '':
            if mfa and not half:
                return _login_page(request, next_url, 'The password first.', mfa=1)
            i = index_of('send')
            if i is None:
                return _login_page(request, next_url, 'No such address.', mfa=2 if mfa else 0)
            return await mail(i)

        # the code; with MFA it finishes the sign-in the password began
        if emails and form.get('code', '') != '':
            if mfa and not half:
                return _login_page(request, next_url, 'The password first - the code comes after it.', mfa=1)
            i = index_of('email')
            given = str(form.get('code', '') or '')
            if i is not None and given.strip().isdigit() and _check_code(emails[i], given):
                _login_failures.pop(ip, None)
                request.session['auth_email'] = _email_token(emails[i])
                if mfa:
                    keep = bool(request.session.get('mfa_keep'))
                    request.session['auth'] = wanted
                    request.session['auth_until'] = _later(session_max_age if keep else min(session_max_age, 12 * 3600))
                    _renewable(request, keep)
                    for k in ('mfa_pass', 'mfa_until', 'mfa_keep', 'mfa_sent'):
                        request.session.pop(k, None)
                else:
                    request.session.pop('auth', None)
                    request.session['auth_until'] = _later(max(1, _cfg_int('login_days', 30)) * 86400)
                    _renewable(request, False)
                return RedirectResponse(url=next_url, status_code=status.HTTP_303_SEE_OTHER)
            _login_failures[ip] = [fails + 1, since or now]
            return _login_page(request, next_url, 'Wrong or expired code.', sent_to=i, mfa=2 if mfa else 0)

        # the password; with MFA it opens the half sign-in and mails the code
        given = str(form.get('password', '') or '')
        if digest and hmac.compare_digest(hashlib.sha256(given.encode('utf-8')).hexdigest(), digest):
            _login_failures.pop(ip, None)
            keep = str(form.get('keep', '') or '') != ''              # the tick "Keep me signed in": a week (session_max_age), else 12 hours
            if mfa:
                for k in ('auth', 'auth_email', 'auth_until', 'auth_since'):
                    request.session.pop(k, None)
                request.session['mfa_pass'] = wanted
                request.session['mfa_until'] = _later(MFA_STEP)
                request.session['mfa_keep'] = keep
                if len(emails) == 1:
                    return await mail(0, 'The password is right.')
                return _login_page(request, next_url, 'The password is right - now a code by e-mail.', ok=True, mfa=2)
            request.session.pop('auth_email', None)
            request.session['auth'] = wanted
            request.session['auth_until'] = _later(session_max_age if keep else min(session_max_age, 12 * 3600))
            _renewable(request, keep)
            return RedirectResponse(url=next_url, status_code=status.HTTP_303_SEE_OTHER)

        _login_failures[ip] = [fails + 1, since or now]
        return _login_page(request, next_url, 'Wrong password.' if digest else 'Ask for a code first.', mfa=1 if mfa else 0)

    # already in (a use of the sign-in: it may prolong one made with the tick), or exempt
    if _session_open(request, wanted):
        _renew(request)
        return await call_next(request)
    if path == '/favicon.ico':
        return await call_next(request)

    # The loopback exemption is decided on the address the connection really came from, and only for a request
    # that carries no proxy header at all. A local browser or a local script sends none; a request that arrived
    # through a proxy does, and so does an attacker hoping that `X-Forwarded-For: 127.0.0.1` will be taken at
    # face value. Reading the header here would hand that attacker the whole server.
    if _cfg_bool('password_allow_local', True) and _is_local(_peer_ip(request)) and not _via_proxy(request):
        return await call_next(request)

    api_keys = cfg.get('api_keys', [])
    if len(api_keys) > 0:
        key = request.query_params.get('api_key') or request.session.get('api_key') or ''
        if key in api_keys:
            return await call_next(request)

    if _wants_json(request):
        return JSONResponse(content={'return': 1, 'error': 'this cMeta server asks for a password'},
                            status_code=status.HTTP_401_UNAUTHORIZED)

    next_url = request.url.path
    if request.url.query:
        next_url += '?' + request.url.query
    if _mfa_on():
        # the password first; a browser that gave it a moment ago is at the code (the address it went to)
        if _mfa_half(request, wanted):
            sent = request.session.get('mfa_sent')
            return _login_page(request, next_url, mfa=2, sent_to=sent if isinstance(sent, int) else None)
        return _login_page(request, next_url, mfa=1)
    return _login_page(request, next_url)


# Added last on purpose: Starlette runs the most recently added middleware first, so this wraps the password gate
# above and request.session is already loaded when the gate reads and writes it.
app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    session_cookie="cserver_session",
    max_age=max(session_max_age, 31 * 86400),  # the gate keeps its own expiry per login (auth_until): a week for the password, login_days for a code
    same_site="lax",
    https_only=False  # Set to True in production with HTTPS
)

##################################################################################################
# The home page
#
# "/" shows the page named by `default_page` in the cserver config. By default that is /projects: the cards of
# every cserver.* page plugged into this machine, with the version of this server and where cMeta lives under
# them.
#
#   cx config set cserver --meta.default_page=/projects     # the default
#   cx config set cserver --meta.default_page=/<page>       # any other cserver.<page>
#   cx config set cserver --meta.default_page=none          # the plain welcome page
#
# When that page cannot be shown (its category is not plugged in, it fails, or it refuses the api_key), "/"
# shows the plain welcome page instead, so the home page never turns into an error. `/?out=json` answers as
# it always did.

def _default_page():
    """The page "/" shows, without slashes ('' for the plain welcome page)."""
    page = _cfg_str('default_page', '/projects').strip('/')
    return '' if page.lower() in ('', 'none', 'off', 'no', 'false') else page


def _page_header(request, task, title=''):
    """The bar above every page (2026-11-12, the user: "a simple header similar to what I see on labs.ctuning.ai ...
    collapsed menu on the left ... Neuron that will let me go home ... the current project title (maybe with
    hierarchy x.y.z) and on the right the background switch and settings ... configurable ... on by default"): what
    templates/header.html draws - None when page_header of the config says no (read at startup, as the other keys).
    The page's place: the parts of its name before the last (my.dashboard -> my), then its own title."""
    if not _cfg_bool('page_header', True):
        return None
    home = str(request.url_for('home'))
    static_dir = os.path.join(os.path.dirname(script_path), 'static')

    def asset(rel):
        # a new URL for each edit of the file: no browser keeps an old copy
        try:
            return '%sstatic/%s?v=%d' % (home, rel, int(os.path.getmtime(os.path.join(static_dir, *rel.split('/')))))
        except OSError:
            return '%sstatic/%s' % (home, rel)

    task = str(task or '').strip('/')
    is_home = not task or task == _default_page()
    parts = [] if is_home else [x for x in task.split('.') if x]
    crumbs = [{'name': x, 'prefix': '.'.join(parts[:i + 1]) + '.'} for i, x in enumerate(parts[:-1])]
    return {'home': home, 'page': '' if is_home else task, 'is_home': is_home,
            'title': 'Home' if is_home else (str(title or '').strip() or (parts[-1] if parts else task)),
            'crumbs': crumbs, 'settings': home + 'settings', 'projects': home + 'projects/?native_action=projects',
            'view': home + 'projects/?native_action=view',          # the home page's customized view: its sections
            'neuron': asset('images/neuron.png'), 'css': asset('css/cmeta_header.css'), 'js': asset('js/cmeta_header.js')}


def _welcome(request):
    """The plain welcome page: the version of this server and where cMeta lives."""
    html_meta = {'request': request, 'page_title': 'cMeta server', 'version': cm.__version__}
    return templates.TemplateResponse(request, 'welcome.html', html_meta, status_code = 200)


@app.get("/")
async def home(
    request: Request,  # Input dictionary used by this function.
):
    """
    home function: the page named by `default_page` (by default /projects), else the plain welcome page.

    Args:
        request (Request): Input dictionary used by this function.

    Returns:
        Response: the page, the welcome page, or {'return': 0, 'text': ...} for ?out=json.

    Raises:
        Exception: Propagated runtime errors, if any.
    """
    r = await cm.utils.net.unify_request(request)
    if r['return']>0:
        # A POST whose body could not be read as a JSON object (an aborted request whose
        # body arrived truncated, a form-encoded body, ...): answer with the error instead
        # of handing a dict to an HTMLResponse route, which crashed with
        # "'dict' object has no attribute 'encode'" and a 500.
        return JSONResponse(content = r, status_code = 400)

    query = r['query']

    txt = f'Welcome to the cMeta server v{cm.__version__}!'

    out = query.get('out', '')
    if out == 'json':
        return JSONResponse(content = {'return': 0, 'text': txt})

    page = _default_page()
    if page:
        response = await _serve_page(request, page, query, quiet = True)
        if response is not None:
            return response

    return _welcome(request)


##################################################################################################
@app.get("/favicon.ico")
async def favicon():
    """
    favicon function.

    Args:
        None.

    Returns:
        dict: Operation result.

    Raises:
        Exception: Propagated runtime errors, if any.
    """
    return FileResponse(os.path.join(home_dir_static, "images", "favicon.ico"))

##################################################################################################
@app.get("/cref/{ref:path}")
async def cref_shortcut(
    request: Request,  # Input dictionary used by this function.
    ref: str,  # <category>::<alias>,<UID>[/<relative path>] - any form the browse page's cref= takes.
):
    """
    The page of an artifact: /cref/<category>::<alias>,<UID>[/<relative path>] is served by cserver.cref as it is -
    the cRef stays in the address bar - which resolves the reference through cserver.browse and applies this
    server's rules.

    Returns:
        Response: the page of cserver.cref.
    """
    r = await cm.utils.net.unify_request(request)
    if r['return'] > 0:
        return JSONResponse(content = r, status_code = 400)
    query = r['query']
    query['cref'] = ref
    return await _serve_page(request, 'cref', query)

##################################################################################################
##################################################################################################
@app.api_route("/{task}", methods=["GET", "POST"], response_class=HTMLResponse)
@app.api_route("/{task}/", methods=["GET", "POST"], response_class=HTMLResponse)
async def task_handler(
    request: Request,  # Input dictionary used by this function.
    task: str,  # Value for task.
):

    """
    task_handler function.

    Args:
        request (Request): Input dictionary used by this function.
        task (str): Value for task.

    Returns:
        dict: Operation result.

    Raises:
        Exception: Propagated runtime errors, if any.
    """
    r = await cm.utils.net.unify_request(request)
    if r['return']>0:
        # A POST whose body could not be read as a JSON object (an aborted request whose
        # body arrived truncated, a form-encoded body, ...): answer with the error instead
        # of handing a dict to an HTMLResponse route, which crashed with
        # "'dict' object has no attribute 'encode'" and a 500.
        return JSONResponse(content = r, status_code = 400)

    return await _serve_page(request, task, r['query'])


async def _serve_page(
    request: Request,  # Input dictionary used by this function.
    task: str,  # The page: category cserver.<task>.
    query: dict,  # The unified query (GET parameters and the POST JSON body).
    quiet: bool = False,  # The home page: None instead of an error page, so "/" can fall back to the welcome.
):
    """
    Render the page of category cserver.<task> (command `web` unless ?command= says otherwise) or answer its
    AJAX call with JSON. Shared by /<task> and by "/" (the default page).

    Returns:
        Response, or None when `quiet` and the page cannot be shown.
    """
    force_json = query.get('force_json', False)
    # a page's own request for its data (?native_action=..., an Accept of JSON) is answered with JSON when the call
    # fails too - an HTML error page there reached the page as "Unexpected token '<'" (2026-11-23)
    wants_json = force_json or _wants_json(request)

    # Check if API KEYS (very basic, native and insecure implementation just for testing)
    api_keys = cfg.get('api_keys', [])
    validated_api_key = None
    if len(api_keys)>0:
        err = ''
        api_key = query.get('api_key')
        if api_key is None or api_key == '':
            api_key = request.session.get('api_key')

        if api_key is None or api_key == '':
            err = 'api_key must be present in the query'
        else:
            if api_key not in api_keys:
                err = 'this api_key is not authorized'
            else:
                validated_api_key = api_key

        if err != '':
            if quiet:
                return None

            r = {'return':1, 'error': err}

            if wants_json:
               return JSONResponse(content = r)

            html_meta = {"message": r['error'], 'request': request}
            return templates.TemplateResponse(request, 'error.html', html_meta, status_code = 200)
        
        # Store validated API key in session
        request.session['api_key'] = validated_api_key

    url = str(request.url_for("task_handler", task=task)) + '?'
    url2 = str(request.url_for("home"))
    url_server = str(request.url_for("home"))
    url_server_js_script = url_server + 'static/js/cmeta_server.js'
    url_files = str(request.url_for("task_handler", task=task))
    if not url_files.endswith('/'): url_files += '/'

    command = query.get('command', '')
    if command is None or command.strip() == '':
        command = 'web'

    cmeta_params = {'category':f'cserver.{task}',
                    'command':command}

    cmeta_params['urls'] = {
        'url': url,
        'url2': url2,
        'url_files': url_files,
        'url_server': url_server,
        'url_server_js_script': url_server_js_script,
    }

    cmeta_params['query'] = query

    # Whether the browser runs on this machine: the real peer address (loopback, or this machine's own address the
    # connection arrived on - the page opened by the machine's LAN or Tailscale name), no proxy header, and a Host
    # header that names this machine (a loopback peer alone could be a page reached by DNS rebinding; local_hosts of
    # the config adds names). A page may then offer more than to the network - cserver.browse shows the files of an
    # artifact and opens its folder. (The password gate keeps its own loopback exemption.)
    # same_origin: the request is a page's own call (_own_call) - for actions with side effects. A followed link
    # and a typed address are reads.
    # password_gate: this server asks browsers for its password (the gate runs before any route), so a request that
    # reached the page passed it, or was exempt as local or by an api key - a page with a secret of its own may trust it.
    cmeta_params['misc'] = {'client_local': ((_is_local(_peer_ip(request)) or _own_connection(request))
                                             and not _via_proxy(request) and _host_local(request)),
                            'same_origin': _own_call(request),
                            'password_gate': _gate_on(),
                            'cserver_proxy': True}

    r = await cm.access(cmeta_params)
    if r['return']>0:
        if quiet:
            return None

        if wants_json:
            return JSONResponse(content = {'return': r['return'], 'error': str(r.get('error') or 'the call failed')})

        # the bar above an error page too: a way back home and to the other pages
        html_meta = {"message": r['error'], 'request': request, 'cmeta_header': _page_header(request, task, 'error')}
        return templates.TemplateResponse(request, 'error.html', html_meta, status_code = 200)

    if 'json' in r:
        return JSONResponse(content = r['json'])

    html_meta = r.get('html_meta',{})

    html_meta['request'] = request
    # the bar above the page, unless the page asks for none (no_page_header: a page that fills the window itself)
    if not html_meta.get('no_page_header'):
        html_meta['cmeta_header'] = _page_header(request, task, html_meta.get('page_title', ''))

    if force_json:
        return JSONResponse(content = cm.utils.common.safe_serialize_json(r))

    return templates.TemplateResponse(request, 'task.html', html_meta, status_code = 200)

##################################################################################################
# A page that passes a web server of this machine through: its category's _desc.yaml says `cserver_proxy: {sub: ui}`,
# and the sub-paths of the page under "ui" go to the address its api answers to the command "upstream" (cached for a
# few seconds) - every method, behind this server's password gate. E.g. cserver.grafana: /grafana/ui/... -> Grafana
# served under /grafana/ui on 127.0.0.1. Read once per change of the _desc.yaml file.

_PROXY_DECLARATIONS = {}
_PROXY_UPSTREAMS = {}
PROXY_HOP_HEADERS = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailers',
                     'transfer-encoding', 'upgrade', 'host', 'content-length'}


def _proxy_declaration(category_path):
    """{'sub': <word>} when the page category declares cserver_proxy in its _desc.yaml, else None."""
    fp = os.path.join(category_path, '_desc.yaml')
    try:
        mtime = os.path.getmtime(fp)
    except OSError:
        return None
    hit = _PROXY_DECLARATIONS.get(fp)
    if hit and hit[0] == mtime:
        return hit[1]
    decl = None
    try:
        import yaml
        with open(fp, encoding='utf-8') as f:
            p = (yaml.safe_load(f) or {}).get('cserver_proxy')
        if isinstance(p, dict) and str(p.get('sub') or '').strip('/'):
            decl = {'sub': str(p['sub']).strip('/')}
    except Exception:
        decl = None
    _PROXY_DECLARATIONS[fp] = (mtime, decl)
    return decl


async def _proxy(request, task_name, decl, file_path):
    """The request passed on to the page's upstream server, its answer passed back."""
    import http.client
    hit = _PROXY_UPSTREAMS.get(task_name)
    if hit and time.monotonic() - hit[0] < 5:
        base = hit[1]
    else:
        r = await cm.access({'category': task_name, 'command': 'upstream', 'con': False})
        base = str(r.get('url') or '') if r.get('return', 1) == 0 else ''
        _PROXY_UPSTREAMS[task_name] = (time.monotonic(), base)
    page = '/' + task_name.split('.', 1)[-1]
    if not base:
        return HTMLResponse(content='<p>The server this page passes through is not running. <a href="%s">%s</a> says '
                                    'more and starts it.</p>' % (page, page), status_code=502)
    u = urllib.parse.urlsplit(base)
    rest = file_path[len(decl['sub']):]
    path = u.path.rstrip('/') + (rest or '/')
    if request.url.query:
        path += '?' + request.url.query
    body = await request.body()
    headers = []
    for k, v in request.headers.items():
        lk = k.lower()
        if lk in PROXY_HOP_HEADERS:
            continue
        if lk == 'cookie':
            # this server's own session stays here
            v = '; '.join(c for c in v.split(';') if c.strip() and not c.strip().startswith('cserver_session='))
            if not v:
                continue
        headers.append((k, v))

    def fetch():
        cls = http.client.HTTPSConnection if u.scheme == 'https' else http.client.HTTPConnection
        conn = cls(u.hostname, u.port, timeout=120)
        try:
            conn.putrequest(request.method, path, skip_host=True, skip_accept_encoding=True)
            conn.putheader('Host', u.netloc)
            for k, v in headers:
                conn.putheader(k, v)
            if body or request.method in ('POST', 'PUT', 'PATCH'):
                conn.putheader('Content-Length', str(len(body)))
            conn.endheaders(body or None)
            resp = conn.getresponse()
            return resp.status, resp.getheaders(), resp.read()
        finally:
            conn.close()

    try:
        code, answer_headers, data = await asyncio.to_thread(fetch)
    except Exception as e:
        _PROXY_UPSTREAMS.pop(task_name, None)
        return HTMLResponse(content='<p>The server this page passes through does not answer (%s). <a href="%s">%s</a> '
                                    'says more.</p>' % (html_escaper.escape(str(e)), page, page), status_code=502)
    out = Response(content=data, status_code=code)
    origin = '%s://%s' % (u.scheme, u.netloc)
    for k, v in answer_headers:
        lk = k.lower()
        if lk in PROXY_HOP_HEADERS:
            continue
        if lk == 'location' and v.startswith(origin):
            v = v[len(origin):] or '/'
        out.headers.append(k, v)
    return out


##################################################################################################
@app.api_route("/{task}/{file_path:path}", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"])
async def task_files(
    request: Request,  # Input dictionary used by this function.
    task: str,  # Value for task.
    file_path: str,  # Filesystem path.
):

    # Forbid relative paths
    """
    task_files function.

    Args:
        request (Request): Input dictionary used by this function.
        task (str): Value for task.
        file_path (str): Filesystem path.

    Returns:
        dict: Operation result.

    Raises:
        Exception: Propagated runtime errors, if any.
    """
    if '..' in file_path or file_path.startswith('/') or file_path.startswith('\\'):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Relative paths are not allowed")

    api_keys = cfg.get('api_keys', [])
    if len(api_keys)>0:
        # Check if API key exists in session
        api_key = request.session.get('api_key')
        
        # If not in session, check query parameter as fallback
        if api_key is None:
            api_key = request.query_params.get('api_key')
            if api_key is not None and api_key in api_keys:
                # Store in session for future requests
                request.session['api_key'] = api_key
        
        # Validate API key
        if api_key is None or api_key not in api_keys:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized access - invalid or missing API key")

    task_name = f'cserver.{task}'

    r = await cm.access({'category': 'category',
                         'command': 'find',
                         'arg1': task_name})
    if r['return'] > 0:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to find category {task_name}")  

    artifacts = r['artifacts']

    if len(artifacts) == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cmeta artifact for files not found")
    elif len(artifacts) > 1:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Multiple cmeta artifacts found for files")   

    artifact = artifacts[0]

    # a page that passes a server of this machine through (cserver_proxy in its _desc.yaml): its sub-paths under "sub"
    decl = _proxy_declaration(artifact['path'])
    if decl and (file_path == decl['sub'] or file_path.startswith(decl['sub'] + '/')):
        return await _proxy(request, task_name, decl, file_path)
    if request.method not in ('GET', 'HEAD'):
        raise HTTPException(status_code=status.HTTP_405_METHOD_NOT_ALLOWED, detail="Method Not Allowed")

    project_files_path = artifact['path']
    project_files_path = os.path.join(project_files_path, 'files')

    full_file_path = os.path.join(project_files_path, file_path)

    # Prevent directory traversal
    try:
        full_file_path = os.path.abspath(full_file_path)
        project_files_path = os.path.abspath(project_files_path)
        if not full_file_path.startswith(project_files_path):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid file path")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file path")

    # Check if file exists
    if os.path.isdir(full_file_path):
        full_file_path_to_index = os.path.join(full_file_path, 'index.html')
        if os.path.isfile(full_file_path_to_index):
            full_file_path = full_file_path_to_index

    if not os.path.isfile(full_file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")

    # A file reached through a link that leaves the repository of the page is another place's file: not served (an
    # engine core from before that wall - a server not restarted since its upgrade - has no say)
    stays = getattr(cm.repos, 'stays_in_repo', None)
    if stays is not None and not stays(full_file_path, artifact.get('cmeta_ref_parts')):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")

    # Determine media type
    media_type, _ = mimetypes.guess_type(full_file_path)
    if media_type is None:
        media_type = 'application/octet-stream'

    # A real file under files/ is served as it is - an HTML asset too (a self-contained page such as a 3D view with
    # its own <html>, import map and module scripts): wrapping it in the server's template left only the shell, so
    # the page loaded without its scripts (a self-contained 3D page was blank, 2026-10-26). Text keeps a UTF-8 charset.
    if media_type and media_type.startswith('text/'):
        return FileResponse(full_file_path, media_type=media_type + '; charset=utf-8')

    return FileResponse(full_file_path, media_type=media_type)
