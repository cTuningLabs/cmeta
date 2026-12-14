"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

What `info` prints and copies (2026-11-05): the reference {{{<category>::<alias>,<UID>}}} - how notes, memories and
docs name an artifact - and with --cref the full cRef=<category>,<UID>::<alias>,<UID> it printed up to 0.38.9; --plain
and --qplain the full reference without the braces, -b the full one in braces (2026-11-27); --name and --url as before. Each test runs in a fresh CMETA_HOME; the clipboard is replaced by a list.
"""

import pytest

from cmeta import CMeta
import cmeta.utils.common


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    """A fresh CMeta bound to a temp CMETA_HOME, and what info copies collected instead of the clipboard."""
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path))
    copied = []
    monkeypatch.setattr(cmeta.utils.common, 'copy_text_to_clipboard',
                        lambda text, **kwargs: copied.append(text) or {'return': 0})
    c = CMeta(home=str(tmp_path))
    c.copied = copied
    return c


def info(cm, capsys, **params):
    r = cm.access({'category': 'config', 'command': 'info', 'arg1': 'local:my-notes', 'con': True, **params})
    assert r['return'] == 0, r
    return capsys.readouterr().out


def test_info_prints_and_copies_the_braces_reference_and_cref_the_old_form(cm, capsys):
    r = cm.access({'category': 'config', 'command': 'add', 'arg1': 'local:my-notes', 'con': False})
    assert r['return'] == 0, r
    uid = r['meta']['artifact']
    cat_uid = r['meta']['category'].split(',')[-1]
    capsys.readouterr()

    # the default: {{{<category alias>::<alias>,<UID>}}}, printed on its own line and copied
    out = info(cm, capsys)
    braces = '{{{config::my-notes,' + uid + '}}}'
    assert braces in out.splitlines() and 'cRef=' not in out, out
    assert cm.copied[-1] == braces

    # --cref: the full cRef of before, printed and copied
    out = info(cm, capsys, cref=True)
    old = 'cRef=config,' + cat_uid + '::my-notes,' + uid
    assert old in out.splitlines() and '{{{' not in out, out
    assert cm.copied[-1] == old

    # --plain (2026-11-10): the reference without the braces, printed and copied - the full one, the category with
    # its UID (2026-11-27)
    out = info(cm, capsys, plain=True)
    plain = 'config,' + cat_uid + '::my-notes,' + uid
    assert plain in out.splitlines() and '{{{' not in out and 'cRef=' not in out, out
    assert cm.copied[-1] == plain
    # --qplain: the same in double quotes - one word of a command line
    out = info(cm, capsys, qplain=True)
    assert '"' + plain + '"' in out.splitlines() and cm.copied[-1] == '"' + plain + '"', out

    # -b / --braces (2026-11-27): the full reference in braces - alone, with --plain, and inside the quotes of --qplain
    full = '{{{' + plain + '}}}'
    for words in ({'b': True}, {'braces': True}, {'plain': True, 'b': True}):
        out = info(cm, capsys, **words)
        assert full in out.splitlines() and 'cRef=' not in out, (words, out)
        assert cm.copied[-1] == full
    out = info(cm, capsys, qplain=True, b=True)
    assert '"' + full + '"' in out.splitlines() and cm.copied[-1] == '"' + full + '"', out

    # what --plain and -b give is found again: the name of the artifact for find_by_cid, in braces too
    for text in (plain, full):
        r = cm.access({'category': 'utils', 'command': 'find_by_cid', 'arg1': text, 'con': False})
        assert r['return'] == 0 and [a['cmeta']['artifact'] for a in r['artifacts']] == [uid], r

    # --name copies the name, --clip- copies nothing; the parts are printed as before
    info(cm, capsys, name=True)
    assert cm.copied[-1] == 'my-notes,' + uid
    n = len(cm.copied)
    out = info(cm, capsys, clip=False)
    assert len(cm.copied) == n and braces in out.splitlines()
    assert 'artifact_uid: ' + uid in out.splitlines()


def test_url_follows_cserver_url_unless_its_own_key_or_the_variable_says_otherwise(cm, capsys, monkeypatch):
    """--url (2026-11-19): CMETA_SERVER_INFO_URL, else url_cserver_info of the config "default", else cserver_url of
    that config - this machine's cMeta server as a browser reaches it, the address view_cref opens - with
    /cref/ (the artifact's page; /far?hcref= before 2026-12-13, a page no cMeta ships), else
    http://127.0.0.1:8004/cref/. One key to change for a server reached by its name; any prefix of the key or the
    variable is used as it is (a link type of the machine's own too)."""
    monkeypatch.delenv('CMETA_SERVER_INFO_URL', raising=False)
    assert cm.access({'category': 'config', 'command': 'add', 'arg1': 'local:my-notes', 'con': False})['return'] == 0
    capsys.readouterr()

    def url():
        out = info(cm, capsys, url=True)
        printed = next(line for line in out.splitlines() if line.startswith('cRef URL: '))[len('cRef URL: '):]
        assert cm.copied[-1] == printed
        return printed

    def config(**keys):
        assert cm.access({'category': 'config', 'command': 'set', 'arg1': 'default', 'meta': keys, 'con': False})['return'] == 0

    assert url().startswith('http://127.0.0.1:8004/cref/config%2C')
    config(cserver_url='brain.example:8004/')                      # a bare name:port, a trailing / taken off
    assert url().startswith('http://brain.example:8004/cref/config%2C')
    config(cserver_url='https://hub.example')
    assert url().startswith('https://hub.example/cref/config%2C')
    config(url_cserver_info='my-scheme:')                         # a link type of the machine's own, as it is
    assert url().startswith('my-scheme:config%2C')
    config(url_cserver_info='http://own.example:1/far?hcref=')    # its own key goes first
    assert url().startswith('http://own.example:1/far?hcref=config%2C')
    monkeypatch.setenv('CMETA_SERVER_INFO_URL', 'http://env.example:2/far?hcref=')
    assert url().startswith('http://env.example:2/far?hcref=config%2C')
