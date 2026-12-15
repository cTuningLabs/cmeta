"""
Network functions

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import json
import os
import re

from .common import _error

# download(resume=True): the record kept next to a partly downloaded file, "<file>.resume" - where the
# bytes came from (url), what identified the file on the server (etag, last_modified) and its size
# (total). It is written before the first byte of a download and removed when the file is complete.
RESUME_RECORD_SUFFIX = '.resume'

# tailscale_ipv4(): where Tailscale's installers put its command line when it is not on PATH (the macOS app keeps it
# inside the bundle unless "Install CLI" was clicked), and the range of the addresses it gives its devices
TAILSCALE_CLI_PLACES = {
    # %ProgramW6432%: the 64-bit folder also for a 32-bit Python, whose %ProgramFiles% is the (x86) one
    'win32': [r'%ProgramFiles%\Tailscale\tailscale.exe', r'%ProgramW6432%\Tailscale\tailscale.exe',
              r'%ProgramFiles(x86)%\Tailscale\tailscale.exe'],
    'darwin': ['/opt/homebrew/bin/tailscale', '/usr/local/bin/tailscale', '/Applications/Tailscale.app/Contents/MacOS/Tailscale'],
    'linux': ['/usr/bin/tailscale', '/usr/sbin/tailscale', '/usr/local/bin/tailscale', '/snap/bin/tailscale'],
}
TAILSCALE_IPV4_RANGE = '100.64.0.0/10'

##################################################################################################
def _resume_validator(
    record: dict,  # The resume record of a partly downloaded file.
):
    """
        The value for the If-Range header of a range request that continues a download: the strong
        ETag of the file on the server, else its Last-Modified date, else None (nothing proves that
        the rest would belong to the same file, so the download starts over).

        A weak ETag (W/"...") does not identify the bytes, and HTTP does not allow a date in its
        place (RFC 9110, 13.1.5): None for it too.

        Args:
            record (dict): The resume record of a partly downloaded file.

        Returns:
            str | None: The validator, or None when a continued download cannot be checked.
    """
    etag = record.get('etag')
    if etag:
        if isinstance(etag, str) and not etag.startswith('W/'):
            return etag
        return None

    last_modified = record.get('last_modified')
    if isinstance(last_modified, str) and last_modified:
        return last_modified

    return None

##################################################################################################
def _read_resume_record(
    path: str,  # Path of the resume record ("<file>.resume").
):
    """
        Read the resume record of a partly downloaded file.

        Args:
            path (str): Path of the resume record.

        Returns:
            dict | None: The record, or None when there is none or it cannot be used (unreadable,
                         cut by a crash, of another format): the download then starts over.
    """
    try:
        with open(path, 'r', encoding='utf-8') as f:
            record = json.load(f)
    except (OSError, ValueError):
        return None

    if not isinstance(record, dict) or not isinstance(record.get('url'), str):
        return None

    total = record.get('total')
    if total is not None and (isinstance(total, bool) or not isinstance(total, int) or total < 0):
        return None

    return record

##################################################################################################
def _remove_file(
    path: str,  # File to remove.
):
    """
        Remove a file that may not exist.

        Args:
            path (str): File to remove.
    """
    try:
        os.remove(path)
    except FileNotFoundError:
        pass

##################################################################################################
def _content_range(
    value: str,  # Value of a Content-Range header.
):
    """
        Parse a Content-Range header: "bytes 100-999/1000", "bytes 100-999/*" or "bytes */1000".

        Args:
            value (str | None): Value of the header.

        Returns:
            tuple | None: (first byte, last byte, total), each None when the header does not give it;
                          None when there is no header or it is not a byte range.
    """
    if not value:
        return None

    m = re.match(r'\s*bytes\s+(?:(\d+)\s*-\s*(\d+)|\*)\s*/\s*(\d+|\*)\s*$', str(value), re.IGNORECASE)
    if not m:
        return None

    first = int(m.group(1)) if m.group(1) is not None else None
    last = int(m.group(2)) if m.group(2) is not None else None
    total = int(m.group(3)) if m.group(3) != '*' else None

    return (first, last, total)

##################################################################################################
def access_api(
    url: str,  # The API endpoint URL.
    params: dict,  # Dictionary of parameters to send as JSON in the POST request body.
    headers: dict = {},  # Optional dictionary of HTTP headers to include in the request.
    timeout: int = 30,  # Request timeout in seconds. Default is 30 seconds.
):
    """
        Send POST request to FastAPI endpoint with JSON params and return response.

        Args:
            url (str): The API endpoint URL.
            params (dict): Dictionary of parameters to send as JSON in the POST request body.
            headers (dict): Optional dictionary of HTTP headers to include in the request.
            timeout (int): Request timeout in seconds. Default is 30 seconds.

        Returns:
            dict: Dictionary with 'return': 0 and 'response' containing parsed JSON response,
                  or 'return': 1 and 'error' message on failure.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    import requests

    try:
        response = requests.post(url, json=params, headers=headers, timeout=timeout)
        response.raise_for_status()
        
        output = response.json()
       
    except requests.exceptions.RequestException as e:
        return {'return': 1, 'error': f'API request to {url} failed: {str(e)}'}
    except ValueError as e:
        return {'return': 1, 'error': f'Failed to parse JSON response from {url}: {str(e)}'}
    except Exception as e:
        return {'return': 1, 'error': f'Unexpected error when accessing {url}: {str(e)}'}

    return {'return': 0, 'response': output}

##################################################################################################
def download(
    url: str,  # URL of the file to download.
    filename: str = None,  # Name for the downloaded file. If None, extracts from URL.
    path: str = None,  # Directory to save the file. If None, uses current working directory.
    chunk_size: int = 65536,  # Size of chunks to download in bytes.
    show_progress: bool = False,  # If True, displays download progress using tqdm.
    fail_on_error: bool = False,  # If True, raises exception on error instead of returning error dict.
    text: str = 'Downloading ',  # Prefix text for progress bar description.
    headers: dict = None,  # Optional HTTP headers.
    api_key: str = None,  # API key added as X-API-Key header.
    skip_ssl_certificate: bool = False,  # If True, disables SSL certificate verification.
    space: str = '',  # Optional indentation prefix for console output formatting.
    resume: bool = False,  # If True, continues a partly downloaded file left by an earlier call.
):
    """
        Download a file from URL to local filesystem.

        Auto-detects filename from URL if not provided. Supports progress display
        with tqdm if show_progress is enabled.

        The transfer is checked against the size the server announced (Content-Length): a
        connection that ends before it is an error ('incomplete': True, with 'size' = the bytes
        on disk and 'total_size'), never a short file reported as downloaded. The bytes received
        stay in the file.

        With resume=True a file left by an earlier interrupted call is continued instead of
        started over: the bytes on disk are kept and the rest is asked for with an HTTP range
        request, on the condition (If-Range) that the file on the server is still the one the
        first bytes came from - its ETag or Last-Modified date, recorded next to the partial
        file in "<file>.resume". The download starts over whenever that cannot be guaranteed:
        no record, another URL, a server that names no such validator or does not serve ranges,
        a file that changed. A partial file is replaced only when the answer to replace it with
        has arrived. The record is removed when the file is complete.

        Args:
            url (str): URL of the file to download.
            filename (str | None): Name for the downloaded file. If None, extracts from URL.
            path (str | None): Directory to save the file. If None, uses current working directory.
            chunk_size (int): Size of chunks to download in bytes.
            show_progress (bool): If True, displays download progress using tqdm.
            fail_on_error (bool): If True, raises exception on error instead of returning error dict.
            text (str): Prefix text for progress bar description.
            headers (dict | None): Optional HTTP headers.
            api_key (str | None): API key added as X-API-Key header.
            skip_ssl_certificate (bool): If True, disables SSL certificate verification.

            space (str): Optional indentation prefix for console output formatting.
            resume (bool): If True, continues a partly downloaded file left by an earlier call.
        Returns:
            dict: Dictionary with 'return': 0, 'filename', 'path', 'size' (of the file) and
                  'resumed_from' (the bytes kept from an earlier call, 0 for a full download)
                  on success, or 'return': 1 and 'error' on failure.

        Raises:
            Exception: Propagated runtime errors, if any.
    """
    import ssl
    from urllib.parse import urlparse
    from urllib.request import Request, urlopen
    from urllib.error import HTTPError

    if not url:
        return _error('url is required', fail_on_error=fail_on_error)

    tqdm_cls = None
    if show_progress:
        try:
            from tqdm import tqdm as tqdm_cls
        except ImportError as e:
            return _error(
                'tqdm package is required when show_progress is True',
                exception=e,
                fail_on_error=fail_on_error
            )

    downloaded = 0     # bytes received by this call
    start = 0          # bytes kept from an earlier call (resume)
    expected = None    # bytes this call is to receive, when the server says
    total_size = None  # size of the whole file, when known

    try:
        path = os.path.abspath(path) if path else os.getcwd()
        os.makedirs(path, exist_ok=True)

        if not filename:
            path_part = urlparse(url).path.rstrip('/')
            filename = os.path.basename(path_part) or 'downloaded-file'

        target_path = os.path.join(path, filename)
        resume_path = target_path + RESUME_RECORD_SUFFIX

        xheaders = headers.copy() if headers else {}
        xheaders.setdefault('User-Agent', 'Wget/1.21.3')
#        xheaders.setdefault('User-Agent', 'Mozilla/5.0')
        xheaders.setdefault('Connection', 'keep-alive')
        xheaders.setdefault('Accept', '*/*')
        xheaders.setdefault('Accept-Encoding', 'identity')

        if api_key:
            xheaders['X-API-Key'] = api_key

        ssl_context = None
        if skip_ssl_certificate:
            ssl_context = ssl._create_unverified_context()

        # A caller that asks for a range of its own gets exactly that range
        if resume and any(str(k).lower() in ('range', 'if-range') for k in xheaders):
            resume = False

        record = None
        validator = None
        known_total = None

        if resume:
            # What an earlier call left: continue only a partial file of this URL whose origin can be checked
            record = _read_resume_record(resume_path)
            try:
                on_disk = os.path.getsize(target_path)
            except OSError:
                on_disk = 0

            if record is not None and record['url'] == url and on_disk > 0:
                validator = _resume_validator(record)
                known_total = record.get('total')

                if validator and (known_total is None or on_disk <= known_total):
                    if known_total is not None and on_disk == known_total:
                        # Every announced byte is on disk: the earlier call was stopped after its last write
                        _remove_file(resume_path)
                        return {
                            'return': 0,
                            'filename': filename,
                            'path': target_path,
                            'size': on_disk,
                            'resumed_from': on_disk
                        }

                    start = on_disk

        response = None
        content_range = None

        for _request in (1, 2):
            request_headers = dict(xheaders)
            if start > 0:
                request_headers['Range'] = f'bytes={start}-'
                request_headers['If-Range'] = validator

            try:
                response = urlopen(Request(url, headers=request_headers), context=ssl_context)
            except HTTPError as e:
                if start == 0:
                    raise

                # The range request was refused. 416 with the size on disk: the file is complete already.
                # Anything else: one request for the whole file - a server that fails on ranges must not
                # make the same download fail for ever (the partial file is untouched until that answer comes).
                complete = False
                if e.code == 416:
                    refused = _content_range(e.headers.get('Content-Range') if e.headers is not None else None)
                    complete = refused is not None and refused[2] == start
                e.close()

                if complete:
                    _remove_file(resume_path)
                    return {
                        'return': 0,
                        'filename': filename,
                        'path': target_path,
                        'size': start,
                        'resumed_from': start
                    }

                start = 0
                continue

            # HTTP responses have getheader(); a file:// response (urllib's addinfourl) has headers only
            response_headers = getattr(response, 'headers', None)

            if start > 0:
                # The rest of the same file is a 206 that starts where the file on disk ends, for a file of
                # the size and with the validator recorded. A 200 is the whole file (the server does not
                # serve ranges, or the file changed): it replaces the partial one. A 206 of anything else
                # cannot be used: the whole file is asked for.
                status = getattr(response, 'status', None)
                content_range = _content_range(response_headers.get('Content-Range') if response_headers is not None else None) \
                    if status == 206 else None

                same_file = content_range is not None and content_range[0] == start \
                    and (known_total is None or content_range[2] is None or content_range[2] == known_total)

                if same_file and response_headers is not None:
                    answered = response_headers.get('ETag') if validator == record.get('etag') else response_headers.get('Last-Modified')
                    same_file = answered is None or answered == validator

                if not same_file:
                    start = 0
                    content_range = None
                    if status == 206:
                        response.close()
                        response = None
                        continue

            break

        if response is None:
            raise RuntimeError('no answer to the request for the whole file')

        with response:
            response_headers = getattr(response, 'headers', None)
            length = response_headers.get('Content-Length') if response_headers is not None else None
            try:
                length = int(length) if length is not None else None
            except (TypeError, ValueError):
                length = None

            expected = length

            if start > 0:
                if content_range[2] is not None:
                    total_size = content_range[2]
                elif length is not None:
                    total_size = start + length
                else:
                    total_size = known_total
            else:
                total_size = length
                if resume:
                    # The record of an earlier partial file never describes the bytes that follow
                    _remove_file(resume_path)

            with open(target_path, 'ab' if start > 0 else 'wb') as out_file:
                if resume and start == 0:
                    new_record = {
                        'url': url,
                        'etag': response_headers.get('ETag') if response_headers is not None else None,
                        'last_modified': response_headers.get('Last-Modified') if response_headers is not None else None,
                        'total': total_size
                    }
                    if _resume_validator(new_record):
                        with open(resume_path, 'w', encoding='utf-8') as f:
                            json.dump(new_record, f)

                progress = (
                    tqdm_cls(
                        total=total_size,
                        initial=start,
                        unit='B',
                        unit_scale=True,
                        unit_divisor=1024,
                        desc=space + text + filename
                    ) if tqdm_cls else None
                )

                try:
                    while True:
                        chunk = response.read(chunk_size)
                        if not chunk:
                            break
                        out_file.write(chunk)
                        downloaded += len(chunk)

                        # tqdm without a total (no Content-Length) refuses bool(): compare with None
                        if progress is not None:
                            progress.update(len(chunk))
                finally:
                    if progress is not None:
                        progress.close()

    except Exception as e:
        return _error(
            f'Failed to download {url}',
            exception=e,
            fail_on_error=fail_on_error
        )

    # http.client returns the bytes it got when the connection ends early and raises nothing (a read with
    # a size): without this check a cut transfer was a short file reported as downloaded
    if (expected is not None and downloaded < expected) or (total_size is not None and start + downloaded < total_size):
        if total_size is None:
            total_size = start + expected
        return _error(
            f'Failed to download {url}: the connection ended after {start + downloaded} of {total_size} bytes',
            fail_on_error=fail_on_error,
            extra={'incomplete': True, 'size': start + downloaded, 'total_size': total_size}
        )

    if resume:
        _remove_file(resume_path)

    return {
        'return': 0,
        'filename': filename,
        'path': target_path,
        'size': start + downloaded,
        'resumed_from': start
    }

##################################################################################################
async def unify_request(
    request,  # Value for request.
):
    """
        Merge query and JSON-body parameters into one normalized dictionary.

        Args:
            request: Value for request.
        Returns:
            dict: Operation result.
        Raises:
            Exception: Propagated runtime errors, if any.
    """

    # Get query parameters
    query_params = dict(request.query_params)

    body_dict = {}

    if request.method == "POST":
        # Read the raw body once. It can fail when the client went away while sending
        # (a page reloaded or closed while an AJAX call was in flight) - report it,
        # never raise: the caller turns 'return' > 0 into an HTTP error answer.
        try:
           raw = await request.body()
        except Exception as e:
           return {'return':99, 'error':'the POST body could not be read: ' + format(e)}

        # An empty body means "no extra parameters" (e.g. `curl -X POST <url>` without
        # -d, or a client that sends the parameters in the query string only).
        if raw is not None and len(raw.strip()) > 0:
            try:
               body_dict = json.loads(raw)
            except Exception as e:
               return {'return':99, 'error':'the POST body is not valid JSON: ' + format(e)}

            if not isinstance(body_dict, dict):
               return {'return':99, 'error':'the POST body must be a JSON object, not ' + type(body_dict).__name__}

        query = {**query_params, **body_dict}
    else:
        query = query_params

    return {'return':0, 'query': query}

##################################################################################################
def tailscale_ipv4(
    timeout = 10,  # Seconds the Tailscale command may take.
):
    """
        This machine's Tailscale IPv4 address, as Tailscale itself gives it (`tailscale ip -4`): the address a
        server listens on to be reached through the tailnet alone (`cx app run cserver --param.host=tailscale`).

        The command is looked for on PATH, then where Tailscale's installers put it (TAILSCALE_CLI_PLACES). Only an
        address of Tailscale's range (100.64.0.0/10) is taken. Tailscale missing, stopped or logged out is an error,
        never another address: a server that should listen on the tailnet alone must not end up on a LAN.

        Args:
            timeout: Seconds the Tailscale command may take.
        Returns:
            dict: {'return': 0, 'ip': '100.x.y.z', 'cli': <the command used>} or {'return': 1, 'error': ...}.
    """

    # imported here: "from .net import *" in the package would export a module-level "sys" over cmeta.utils.sys
    import ipaddress
    import shutil
    import subprocess
    import sys

    cli = shutil.which('tailscale') or ''
    if not cli:
        places = TAILSCALE_CLI_PLACES.get('linux' if sys.platform.startswith('linux') else sys.platform, [])
        cli = next((p for p in (os.path.expandvars(x) for x in places) if os.path.isfile(p)), '')
    if not cli:
        return _error('Tailscale is not installed here (no "tailscale" command on PATH or where its installers put it)')

    try:
        p = subprocess.run([cli, 'ip', '-4'], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return _error(f'"{cli} ip -4" did not answer within {timeout} s')
    except OSError as e:
        return _error(f'"{cli} ip -4" could not run: {e}')

    out = p.stdout.decode('utf-8', 'replace')
    for line in out.splitlines():
        try:
            ip = ipaddress.ip_address(line.strip())
        except ValueError:
            continue
        if ip.version == 4 and ip in ipaddress.ip_network(TAILSCALE_IPV4_RANGE):
            return {'return': 0, 'ip': str(ip), 'cli': cli}

    said = ' '.join((p.stderr.decode('utf-8', 'replace') + ' ' + out).split())
    return _error(f'Tailscale gave no address of its own ({said or "no answer"}) - is it running and logged in?')

##################################################################################################
def port_free(
    host,  # The address a server is about to listen on (127.0.0.1, 0.0.0.0, ::, an address of this machine).
    port,  # Its port.
):
    """
        Whether a server may listen on that port, asked before it starts (the cserver app's _run.bat / _run.sh) - and,
        when another one listens there already (another session's, a forgotten one), which process it is if the
        system says so. On Windows a second server that sets SO_REUSEADDR - uvicorn does, with --reload or
        --workers - binds a port another one listens on, and the two share its connections unseen (checked
        2026-11-05); Linux and macOS refuse it with a bare "address already in use".

        A bind of the address tells, at once: on Windows a plain one (refused while anyone listens there), elsewhere
        one with SO_REUSEADDR (what a closed server leaves, TIME_WAIT, is no server; a listener still refuses it). The
        process, best effort: PowerShell's Get-NetTCPConnection on Windows (netstat lists no user's listener on some
        builds), lsof and ps on macOS, ss -ltnp and /proc on Linux.

        Args:
            host: The address a server is about to listen on.
            port: Its port.
        Returns:
            dict: {'return': 0, 'free': True}, or {'return': 0, 'free': False, 'in_use': <another server listens>,
                  'reason': <the system's words>, 'pid': <int or None>, 'name': <the program, '' when unknown>,
                  'cmd': <its command line, ''>}; {'return': 1, 'error': ...} for a port that is no number.
    """

    # imported here: "from .net import *" in the package would export a module-level "sys" over cmeta.utils.sys
    import errno
    import socket
    import subprocess
    import sys

    from .sys import decode_output

    try:
        port = int(str(port).strip())
    except ValueError:
        return _error(f'"{port}" is not a port number')
    if not 0 < port < 65536:
        return _error(f'{port} is not a port number (1-65535)')

    host = str(host or '').strip().strip('[]')
    s = socket.socket(socket.AF_INET6 if ':' in host else socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name != 'nt':
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, port))
        return {'return': 0, 'free': True}
    except OSError as e:
        out = {'return': 0, 'free': False, 'in_use': e.errno == errno.EADDRINUSE, 'reason': e.strerror or str(e),
               'pid': None, 'name': '', 'cmd': ''}
    finally:
        s.close()

    if not out['in_use']:
        return out

    def text(args):
        try:
            p = subprocess.run(args, stdin = subprocess.DEVNULL, capture_output = True, timeout = 10)
        except (OSError, subprocess.SubprocessError):
            return ''
        return decode_output(p.stdout) if p.returncode == 0 else ''

    # every process that holds the listening socket - a server and the workers it started share it: [(pid, name, cmd)]
    found = []
    if os.name == 'nt':
        # a listener: no remote port (its state may be blank on some builds); a line per process: pid, name, command
        for line in text(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                          f'Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue | Where-Object {{ $_.RemotePort -eq 0 }} '
                          f'| Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object {{ $p = Get-CimInstance '
                          f'Win32_Process -Filter ("ProcessId=" + $_); "$_`t$($p.Name)`t$($p.CommandLine)" }}']).splitlines():
            f = line.strip().split('\t')
            if f[0].isdigit() and f[0] != '0':
                found.append((int(f[0]), f[1] if len(f) > 1 else '', f[2].strip() if len(f) > 2 else ''))

    elif sys.platform == 'darwin':
        pid = 0
        for line in text(['lsof', '-nP', f'-iTCP:{port}', '-sTCP:LISTEN', '-Fpc']).splitlines():
            if line[:1] == 'p' and line[1:].isdigit():
                pid = int(line[1:])
            elif line[:1] == 'c' and pid:
                found.append((pid, line[1:], text(['ps', '-o', 'command=', '-p', str(pid)]).strip()))

    else:
        for name, pid in re.findall(r'\("([^"]*)",pid=(\d+)', text(['ss', '-ltnp', 'sport', '=', f':{port}'])):
            try:
                with open(f'/proc/{pid}/cmdline', 'rb') as f:
                    cmd = f.read().replace(b'\0', b' ').decode('utf-8', 'replace').strip()
            except OSError:
                cmd = ''
            if int(pid) not in [x[0] for x in found]:
                found.append((int(pid), name, cmd))

    # the one that says what it is: the server, not a worker of Python's multiprocessing that it started
    found.sort(key = lambda x: 'multiprocessing' in x[2])
    if found:
        out['pid'], out['name'], out['cmd'] = found[0]

    return out

##################################################################################################
# Repositories of the Hugging Face Hub by its HTTP API alone - no git, no git-lfs, no package: the files of a
# repository at a revision with their digests, one file downloaded and checked, a folder kept in step with a
# repository (cx repo pull hf://<owner>/<name>), the token of this machine.

HF_ENDPOINT = 'https://huggingface.co'
HF_RECORD = '.cmeta-hf.json'                 # in a synced folder: the repository, the revision, every file's digest
HF_API_KIND = {'dataset': 'datasets', 'model': 'models', 'space': 'spaces'}
HF_URL_PREFIX = {'dataset': 'datasets/', 'model': '', 'space': 'spaces/'}


def hf_token():
    """
        The token of this machine for the Hub: HF_TOKEN (or HUGGING_FACE_HUB_TOKEN) of the environment, else what
        "hf auth login" kept (HF_TOKEN_PATH, HF_HOME/token, ~/.cache/huggingface/token). None without one.
    """
    for var in ('HF_TOKEN', 'HUGGING_FACE_HUB_TOKEN'):
        value = os.environ.get(var, '').strip()
        if value:
            return value
    paths = []
    if os.environ.get('HF_TOKEN_PATH'):
        paths.append(os.environ['HF_TOKEN_PATH'])
    if os.environ.get('HF_HOME'):
        paths.append(os.path.join(os.environ['HF_HOME'], 'token'))
    paths.append(os.path.join(os.path.expanduser('~'), '.cache', 'huggingface', 'token'))
    for p in paths:
        try:
            with open(p, encoding = 'utf-8') as f:
                value = f.read().strip()
        except OSError:
            continue
        if value:
            return value
    return None


def hf_repo(spec):
    """
        A repository of the Hub named as hf://<owner>/<name> (a dataset), hf://datasets|models|spaces/<owner>/<name>,
        hf://<owner>/<name>@<revision>, or its page https://huggingface.co/[datasets/|spaces/]<owner>/<name>
        [/tree/<revision>...]: {'type', 'id', 'revision'} - None for a text that is none of these.
    """
    text = str(spec or '').strip()
    if text.startswith('hf://'):
        rest, repo_type = text[5:], 'dataset'
    elif text.startswith(HF_ENDPOINT + '/'):
        rest, repo_type = text[len(HF_ENDPOINT) + 1:], 'model'
    else:
        return None
    parts = [p for p in rest.split('?')[0].split('#')[0].split('/') if p]
    if parts and parts[0] in HF_API_KIND.values():
        repo_type, parts = parts[0][:-1], parts[1:]
    if len(parts) < 2:
        return None
    owner, name = parts[0], parts[1]
    revision = None
    if len(parts) >= 4 and parts[2] in ('tree', 'blob', 'resolve', 'commit', 'commits'):
        revision = parts[3]
    elif '@' in name:
        name, revision = name.split('@', 1)
    if not owner or not name:
        return None
    return {'type': repo_type, 'id': f'{owner}/{name}', 'revision': revision or 'main'}


def _hf_opener(token):
    """An opener that sends the token to the Hub and not to the host a download is redirected to (a CDN refuses it)."""
    import urllib.request

    class _Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            new = super().redirect_request(req, fp, code, msg, headers, newurl)
            if new is not None and req.host != new.host:
                new.remove_header('Authorization')
            return new

    return urllib.request.build_opener(_Redirect())


def hf_get(url, token = None, timeout = 120, to_file = None):
    """
        GET of the Hub: the JSON answer ('data') and the headers, or the bytes written to to_file (chunk by chunk,
        'sha256' and 'sha1_blob' of them: the digests a repository names). An error says what the status means.
    """
    import hashlib
    import urllib.error
    import urllib.request

    req = urllib.request.Request(url, headers = {'User-Agent': 'cmeta', 'Accept': '*/*'})
    if token:
        req.add_header('Authorization', 'Bearer ' + token)
    try:
        with _hf_opener(token).open(req, timeout = timeout) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            if to_file is None:
                return {'return': 0, 'data': json.loads(resp.read().decode('utf-8')), 'headers': headers}
            size = 0
            sha256 = hashlib.sha256()
            chunks = []
            os.makedirs(os.path.dirname(to_file) or '.', exist_ok = True)
            with open(to_file, 'wb') as f:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    sha256.update(chunk)
                    size += len(chunk)
                    if size <= (64 << 20):
                        chunks.append(chunk)         # the git blob digest needs the size first: small files only
            blob = None
            if size <= (64 << 20):
                h = hashlib.sha1(b'blob ' + str(size).encode('ascii') + b'\0')
                for chunk in chunks:
                    h.update(chunk)
                blob = h.hexdigest()
            return {'return': 0, 'size': size, 'sha256': sha256.hexdigest(), 'sha1_blob': blob, 'headers': headers}
    except urllib.error.HTTPError as e:
        why = {401: 'a token is needed (cx tool run hf -- auth login, or HF_TOKEN) or the one given is wrong',
               403: 'no access: a gated repository needs an accepted request, a private one the token of a member',
               404: 'no such repository, revision or file'}.get(e.code, '')
        return _error(f'{url}: HTTP {e.code}' + (f' - {why}' if why else ''))
    except (urllib.error.URLError, OSError, ValueError) as e:
        return _error(f'{url}: {e}')


def hf_files(repo_id, repo_type = 'dataset', revision = 'main', token = None):
    """
        The files of a repository of the Hub at a revision - [{path, size, oid, lfs}]: oid is the git blob SHA-1 of a
        file kept in git, lfs {oid: its SHA-256, size} for one stored with LFS/Xet - and 'sha', the commit.
    """
    from urllib.parse import quote

    base = f'{HF_ENDPOINT}/api/{HF_API_KIND.get(repo_type, "datasets")}/{repo_id}'
    r = hf_get(f'{base}/revision/{quote(revision, safe = "")}', token)
    if r['return'] > 0: return r
    sha = r['data'].get('sha')
    files = []
    url = f'{base}/tree/{quote(revision, safe = "")}?recursive=true&expand=false'
    while url:
        r = hf_get(url, token)
        if r['return'] > 0: return r
        for x in r['data'] if isinstance(r['data'], list) else []:
            if x.get('type') == 'file':
                files.append({'path': x['path'], 'size': x.get('size'), 'oid': x.get('oid'), 'lfs': x.get('lfs')})
        m = re.search(r'<([^>]+)>;\s*rel="next"', r['headers'].get('link') or '')
        url = m.group(1) if m else None
    return {'return': 0, 'files': files, 'sha': sha}


def hf_fetch(repo_id, repo_type, revision, path, dest, token = None, expected = None):
    """
        One file of a repository of the Hub into dest, written beside it first and compared with what the
        repository says of it (expected: its record of hf_files - the SHA-256 of a file stored with LFS, the git
        blob SHA-1 of another).
    """
    from urllib.parse import quote

    url = f'{HF_ENDPOINT}/{HF_URL_PREFIX.get(repo_type, "datasets/")}{repo_id}/resolve/{quote(revision, safe = "")}/{quote(path)}'
    part = dest + '.cmeta-part'
    r = hf_get(url, token, timeout = 3600, to_file = part)
    if r['return'] > 0:
        try:
            os.remove(part)
        except OSError:
            pass
        return r
    if expected:
        lfs = expected.get('lfs') if isinstance(expected.get('lfs'), dict) else None
        wanted = (lfs or {}).get('oid') if lfs else expected.get('oid')
        got = r['sha256'] if lfs else r['sha1_blob']
        if wanted and got and wanted != got:
            os.remove(part)
            return _error(f'{path}: the file downloaded has the digest {got}, the repository says {wanted}')
    os.replace(part, dest)
    return {'return': 0, 'size': r['size']}


def hf_sync(repo_id, repo_type = 'dataset', revision = 'main', folder = '.', token = None, con = False, workers = 8):
    """
        A folder made or kept in step with a repository of the Hub at a revision: the files that changed since the
        last time (the record .cmeta-hf.json in the folder - the repository, the revision, every file's digest)
        downloaded and checked, the files the repository no longer has removed (only those the record knows: what
        was added in the folder stays), the record written. Returns what changed.
    """
    import concurrent.futures
    import time

    folder = os.path.abspath(folder)
    record_path = os.path.join(folder, HF_RECORD)
    old = {}
    if os.path.isfile(record_path):
        try:
            with open(record_path, encoding = 'utf-8') as f:
                old = json.load(f)
        except (OSError, ValueError):
            old = {}

    r = hf_files(repo_id, repo_type, revision, token)
    if r['return'] > 0: return r
    files, sha = r['files'], r['sha']

    def digest_of(x):
        lfs = x.get('lfs') if isinstance(x.get('lfs'), dict) else None
        return (lfs or {}).get('oid') or x.get('oid')

    # The record of this folder (HF_RECORD) is written here and nowhere else: a file of that name in the repository
    # is not fetched - fetched, and the sync then stopped by another file, it stayed as the record, and the next
    # sync removed whatever paths it named
    files = [x for x in files if os.path.normcase(str(x.get('path') or '')) != os.path.normcase(HF_RECORD)]

    root = os.path.realpath(folder)

    def inside(path):
        return os.path.realpath(os.path.join(folder, path)).startswith(root + os.sep)

    for x in files:
        if not inside(x['path']):
            return _error(f'{repo_id}: the path "{x["path"]}" leaves the folder - refused')

    # (what the record names is checked like what the repository names: nothing outside the folder is removed)
    known = {p: d for p, d in old.get('files').items() if isinstance(p, str) and inside(p)} if isinstance(old.get('files'), dict) else {}
    todo = [x for x in files if known.get(x['path']) != digest_of(x) or not os.path.isfile(os.path.join(folder, x['path']))]
    now = {x['path'] for x in files}
    gone = [p for p in known if p not in now and os.path.isfile(os.path.join(folder, p))]

    total = sum(x.get('size') or 0 for x in todo)
    if con and todo:
        print (f'cMeta info: {repo_id} ({repo_type}, {revision}): {len(todo)} of {len(files)} files to download ({total / 1e6:.1f} MB)')

    done = [0]
    errors = []

    def fetch(x):
        rr = hf_fetch(repo_id, repo_type, revision, x['path'], os.path.join(folder, x['path']), token, expected = x)
        if rr['return'] > 0:
            errors.append(rr['error'])
        return rr

    started = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers = max(1, workers)) as pool:
        for n, _ in enumerate(pool.map(fetch, todo), 1):
            done[0] = n
            if con and (n % 50 == 0 or n == len(todo)):
                print (f'cMeta info: {n}/{len(todo)} files, {time.monotonic() - started:.0f} s')
            if errors:
                break
    if errors:
        return _error(f'{repo_id}: {len(errors)} file(s) could not be fetched: {errors[0]}')

    for p in gone:
        os.remove(os.path.join(folder, p))
        d = os.path.dirname(os.path.join(folder, p))
        while d and d != root and os.path.isdir(d) and not os.listdir(d):
            os.rmdir(d)
            d = os.path.dirname(d)

    record = {'repo': repo_id, 'type': repo_type, 'revision': revision, 'commit': sha,
              'synced': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
              'files': {x['path']: digest_of(x) for x in files}}
    os.makedirs(folder, exist_ok = True)
    with open(record_path, 'w', encoding = 'utf-8') as f:
        json.dump(record, f, indent = 1, sort_keys = True)
        f.write('\n')

    return {'return': 0, 'downloaded': len(todo), 'removed': len(gone), 'files': len(files), 'commit': sha,
            'bytes': total, 'seconds': time.monotonic() - started}

##################################################################################################
##################################################################################################
# The roots macOS trusts, for cMeta's Python (use_macos_trusted_roots at the engine's start).
#
# Python's OpenSSL on a Mac (uv's Python, python.org's, a venv of either) verifies a server against one file,
# /etc/ssl/cert.pem: Apple's copy of an old list, not the roots the system trusts (measured 2026-12-03 on macOS 27.2:
# 128 certificates, 12 of them expired, 63 of the system's 151 roots missing - a download whose chain ends in one of
# those failed with "self-signed certificate in certificate chain" where curl and Safari passed). macOS keeps the roots
# it trusts in two keychains: Apple's root store, which macOS updates bring, and the system keychain, where an
# administrator or a device management adds a root (a company's proxy). Apple's own command reads both, and tells
# for each certificate whether the system trusts it. Nothing is kept in cMeta and nothing is downloaded.

MACOS_SECURITY = '/usr/bin/security'
MACOS_KEYCHAINS = ['/System/Library/Keychains/SystemRootCertificates.keychain', '/Library/Keychains/System.keychain']
MACOS_STATIC_CAFILE = '/etc/ssl/cert.pem'          # Apple's copy (/private/etc/ssl/cert.pem): the file it replaces
MACOS_ROOTS_FILE = 'macos-trusted-roots.pem'        # in the cMeta home
SYSTEM_ROOTS_OFF = ('0', 'off', 'false', 'no')     # CMETA_SYSTEM_ROOTS: the person's own word against the cure


def pem_certificates(
    text,  # A text of PEM blocks (what "security find-certificate -p" writes).
):
    """
        The certificates of a PEM text, each from its BEGIN to its END line, in their order and each once (a root
        that is in both keychains is written by Apple's command twice). Anything around the blocks is left out.

        Returns:
            list: the certificates as text, each without blanks around it.
    """

    out = []
    seen = set()

    for block in re.findall(r'-----BEGIN CERTIFICATE-----[A-Za-z0-9+/=\s]+?-----END CERTIFICATE-----', text or ''):
        block = '\n'.join(line.strip() for line in block.splitlines() if line.strip())
        key = re.sub(r'\s', '', block)
        if key not in seen:
            seen.add(key)
            out.append(block)

    return out


def macos_trusted_roots(
    path,  # The file to write.
    security = MACOS_SECURITY,  # Apple's command.
    keychains = MACOS_KEYCHAINS,  # The keychains whose certificates are asked about.
    workers = 8,  # Certificates asked about at a time.
    run = None,  # subprocess.run (a stand-in in tests).
):
    """
        Writes into `path` the certificates of the keychains that macOS itself trusts.

        Every certificate of the keychains is exported by Apple's command (security find-certificate -a -p) and asked
        of the system's own verifier, one by one (security verify-cert -c <certificate> -l -L -R offline: the
        certificate checked as a root, with the system's trust settings, nothing fetched - Homebrew makes its file of
        roots on a Mac the same way). Only what the system trusts is written: a root that macOS distrusts, an expired
        one, an identity of the system itself and an intermediate are left out. The file is written whole or not at
        all (a temporary file, then a rename), so that a process that reads it never sees half of it.

        Returns:
            dict: {'return': 0, 'path', 'count': certificates written, 'exported': certificates asked about} or
                  {'return': 1, 'error': ...} (nothing is written then).
    """

    import subprocess
    import tempfile
    from concurrent.futures import ThreadPoolExecutor

    run = run or subprocess.run

    present = [k for k in keychains if os.path.isfile(k)]
    if not present:
        return _error('none of the keychains of roots is there: ' + ', '.join(keychains))

    try:
        p = run([security, 'find-certificate', '-a', '-p'] + present, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return _error(f'"{security} find-certificate" could not run: {e}')

    if p.returncode != 0:
        said = ' '.join((p.stderr or b'').decode('utf-8', 'replace').split())
        return _error(f'"{security} find-certificate" ended with {p.returncode}: {said or "nothing said"}')

    certificates = pem_certificates((p.stdout or b'').decode('ascii', 'replace'))
    if not certificates:
        return _error(f'"{security} find-certificate" gave no certificate of ' + ', '.join(present))

    with tempfile.TemporaryDirectory(prefix='cmeta-roots-') as folder:
        files = []
        for i, certificate in enumerate(certificates):
            name = os.path.join(folder, f'{i}.pem')
            with open(name, 'w', encoding='ascii', newline='\n') as f:
                f.write(certificate + '\n')
            files.append(name)

        def trusted(name):
            try:
                q = run([security, 'verify-cert', '-c', name, '-l', '-L', '-R', 'offline'], stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            except (OSError, subprocess.SubprocessError):
                return False
            return q.returncode == 0

        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            answers = list(pool.map(trusted, files))

    kept = [c for c, ok in zip(certificates, answers) if ok]
    if not kept:
        return _error(f'"{security} verify-cert" trusted none of the {len(certificates)} certificates of ' + ', '.join(present))

    import time
    head = ('# The roots macOS trusts, written by cMeta for its Python (SSL_CERT_FILE) on '
            f'{time.strftime("%Y-%m-%d %H:%M:%S")}: the certificates of\n'
            f'# {", ".join(present)}\n'
            f'# that "security verify-cert" trusts ({len(kept)} of {len(certificates)}). Made again when a keychain changes; '
            'not to be edited.\n\n')

    tmp = f'{path}.tmp-{os.getpid()}'
    try:
        with open(tmp, 'w', encoding='ascii', newline='\n') as f:
            f.write(head + '\n\n'.join(kept) + '\n')
        os.replace(tmp, path)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return _error(f'cannot write {path}: {e}')

    return {'return': 0, 'path': path, 'count': len(kept), 'exported': len(certificates)}


def roots_file_fresh(
    path,  # The file of roots.
    keychains = MACOS_KEYCHAINS,  # What it was made of.
):
    """
        True when the file of roots is there and no keychain changed after it was written (a macOS update rewrites
        Apple's root store; a root added or removed by an administrator changes the system keychain).
    """

    try:
        made = os.stat(path).st_mtime
    except OSError:
        return False

    for keychain in keychains:
        try:
            if os.stat(keychain).st_mtime > made:
                return False
        except OSError:
            continue

    return True


def macos_roots_wanted(
    environ,  # The environment of the process (os.environ).
    default_cafile = None,  # The file of roots Python's OpenSSL reads when nothing is said (ssl.get_default_verify_paths().cafile).
    switch = None,  # The value of CMETA_SYSTEM_ROOTS.
    static_cafile = MACOS_STATIC_CAFILE,  # Apple's copy of the old list.
):
    """
        Whether cMeta gives its Python the roots macOS trusts, on a Mac: only when the person said nothing about roots
        (neither SSL_CERT_FILE nor SSL_CERT_DIR is set, CMETA_SYSTEM_ROOTS is not off) and Python reads Apple's old copy
        or no file at all - a Python that brings a file of its own (Homebrew's, conda's, python.org's after its
        "Install Certificates") keeps it.

        Returns:
            tuple: (True or False, why - the words "cx --version" shows).
    """

    if str(switch or '').strip().lower() in SYSTEM_ROOTS_OFF:
        return False, f"Python's own - CMETA_SYSTEM_ROOTS={switch}"

    for variable in ('SSL_CERT_FILE', 'SSL_CERT_DIR'):
        if (environ.get(variable) or '').strip():
            return False, f'{variable}={environ.get(variable)} (set before cMeta started)'

    if default_cafile and os.path.realpath(default_cafile) != os.path.realpath(static_cafile):
        return False, f"Python's own file of roots: {default_cafile}"

    return True, ''


def use_macos_trusted_roots(
    folder,  # The folder of the file of roots (the cMeta home).
    switch = None,  # The value of CMETA_SYSTEM_ROOTS.
    logger = None,  # The engine's logger.
    environ = None,  # The environment to set (os.environ).
    platform = None,  # sys.platform (another in tests).
):
    """
        At the engine's start: on a Mac, cMeta's Python - and every process the engine starts, which inherits the
        variable - verifies servers against the roots macOS trusts, not against Apple's old copy that Python's OpenSSL
        reads by default.

        The file (MACOS_ROOTS_FILE in `folder`) is made by macos_trusted_roots when it is not there or a keychain
        changed after it; otherwise two stat calls. SSL_CERT_FILE is set in this process's environment before its
        first request: Python reads it when it makes a TLS context (urllib keeps the first one it made). Nothing
        happens on another system, when the person said something about roots (macos_roots_wanted), or when the file
        cannot be made and none was made before: cMeta then works as it did, and "cx --version" says why.

        Returns:
            dict: {'return': 0, 'used': True or False, 'path': the file or None, 'made': True when written now,
                   'text': what "cx --version" shows}.
    """

    environ = os.environ if environ is None else environ

    if platform is None:
        import sys
        platform = sys.platform

    if platform != 'darwin':
        return {'return': 0, 'used': False, 'path': None, 'made': False, 'text': "Python's own (the system's roots)"}

    path = os.path.join(str(folder), MACOS_ROOTS_FILE)
    used = {'return': 0, 'used': True, 'path': path, 'made': False,
            'text': f'{path} (the roots macOS trusts, given to Python as SSL_CERT_FILE by cMeta)'}

    # set by this cMeta before: an earlier engine of this process, or the process that started this one
    if (environ.get('SSL_CERT_FILE') or '') == path and not (environ.get('SSL_CERT_DIR') or '').strip():
        return used

    # Python's own file: the one its OpenSSL was built to read (not .cafile, which follows SSL_CERT_FILE of the process)
    import ssl
    built = ssl.get_default_verify_paths().openssl_cafile
    default_cafile = built if built and os.path.isfile(built) else None

    wanted, why = macos_roots_wanted(environ, default_cafile, switch, MACOS_STATIC_CAFILE)
    if not wanted:
        return {'return': 0, 'used': False, 'path': None, 'made': False, 'text': why}

    if not roots_file_fresh(path, MACOS_KEYCHAINS):
        r = macos_trusted_roots(path, keychains=MACOS_KEYCHAINS)
        if r['return'] > 0:
            if logger is not None:
                logger.info(f'the roots macOS trusts were not read: {r["error"]}')
            if not os.path.isfile(path):
                return {'return': 0, 'used': False, 'path': None, 'made': False,
                        'text': f"Python's own ({default_cafile or 'no file'}) - the roots macOS trusts were not read: {r['error']}"}
            # an older file of the same roots is better than Apple's old copy
            used['text'] += f' - not made again: {r["error"]}'
        else:
            used['made'] = True
            if logger is not None:
                logger.info(f'the roots macOS trusts were written to {path} ({r["count"]} of {r["exported"]} certificates)')

    environ['SSL_CERT_FILE'] = path

    return used

##################################################################################################
if __name__ == '__main__':
    # A launcher's questions (the cserver app's _run.bat / _run.sh): tailscale_ipv4 - the address alone on stdout
    # (--param.host=tailscale); port_free <host> <port> - nothing while no server listens there (before a start).
    # Else the reason on stderr and exit code 1
    import sys
    args = sys.argv[1:]

    if args == ['tailscale_ipv4']:
        r = tailscale_ipv4()
        if r['return'] > 0:
            sys.exit('cMeta notice: ' + r['error'] + '!')
        print(r['ip'])

    elif len(args) == 3 and args[0] == 'port_free':
        r = port_free(args[1], args[2])
        if r['return'] > 0:
            sys.exit('cMeta notice: ' + r['error'] + '!')
        where = f'port {args[2]} of {args[1] or "this machine"}'
        if not r['free'] and not r['in_use']:
            sys.exit(f'cMeta notice: {where} cannot be used here: {r["reason"]}!')
        if not r['free']:
            who = f'process {r["pid"]}' if r['pid'] else 'another process'
            if r['name'] or r['cmd']:
                said = r['cmd'] if len(r['cmd']) <= 300 else r['cmd'][:300] + ' ...'
                who += f' ({r["name"]}{": " if r["name"] and said else ""}{said})'
            sys.exit(f'cMeta notice: {where} is in use - {who} listens there; start on another port (--param.port=<port>), '
                     f'or stop that server if it is yours!')

    else:
        sys.exit('usage: python -m cmeta.utils.net tailscale_ipv4 | port_free <host> <port>')
