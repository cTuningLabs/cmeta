"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

utils.sys.run: the script that save_script writes sets each variable with its value quoted for its shell, so that a
value with a space, a quote, & | < > ^ % $ or a backquote keeps its text when the script runs; a shell opened by
open_shell_instead replaces the commands (they do not run) and its exit code is the returncode; shell_prompt marks the
prompt and sets CMETA_SHELL; open_shell without a mark opens the shell as before.
"""

import os
import subprocess
import sys

import pytest

from cmeta.utils import sys as csys

WINDOWS = os.name == 'nt'


def test_env_line_of_a_bat():
    assert csys.script_env_line('A', 'x y&z|<>^', windows = True) == 'set "A=x y&z|<>^"'
    assert csys.script_env_line('A', '50%', windows = True) == 'set "A=50%%"'
    assert csys.script_env_line('PATH', 'C:\\a;', packed = True, windows = True) == 'set "PATH=C:\\a;%PATH%"'


def test_env_line_of_a_sh():
    assert csys.script_env_line('A', 'plain', windows = False) == 'export A=plain'
    assert csys.script_env_line('A', "it's $HOME", windows = False) == "export A='it'\"'\"'s $HOME'"
    assert csys.script_env_line('A', '', windows = False) == "export A=''"
    assert csys.script_env_line('PATH', '/a:', packed = True, windows = False) == 'export PATH=/a:"${PATH}"'
    assert csys.script_env_line('PATH', '', packed = True, windows = False) == 'export PATH="${PATH}"'


VALUES = {'CM_T1': 'a b', 'CM_T2': 'x&y|z<w>v^u', 'CM_T3': '50%done %PATH%', 'CM_T4': "q'uo\"te $HOME `id` \\z"}


def test_saved_script_keeps_every_value(tmp_path):
    values = dict(VALUES)
    if WINDOWS:
        # an unbalanced double quote ends the protection of set "K=V" in cmd.exe: not a value cMeta writes
        values.pop('CM_T4')
    script = str(tmp_path / ('saved' + ('.bat' if WINDOWS else '.sh')))
    r = csys.run('echo not run', work_dir = str(tmp_path), env = values, os_env = dict(os.environ),
                 save_script = script, skip_run = True)
    assert r['return'] == 0, r

    text = open(script, encoding = 'utf-8').read()
    check = tmp_path / ('check' + ('.bat' if WINDOWS else '.sh'))
    lines = ['@echo off', 'setlocal EnableDelayedExpansion'] if WINDOWS else []
    lines += [line for line in text.splitlines() if line.startswith('set "' if WINDOWS else 'export ')]
    # each value printed as it is, never parsed again
    lines += [f'echo {k}=[!{k}!]' if WINDOWS else f'printf "%s\\n" "{k}=[${k}]"' for k in values]
    check.write_text('\n'.join(lines) + '\n', encoding = 'utf-8')

    out = subprocess.run(['cmd.exe', '/c', str(check)] if WINDOWS else ['bash', str(check)],
                         capture_output = True, text = True, stdin = subprocess.DEVNULL).stdout
    for k, v in values.items():
        assert f'{k}=[{v}]' in out, (k, out)


def child(tmp_path, code, stdin_text):
    """A Python of its own that runs code with this engine, its input from a pipe (the shell reads it)."""
    path = tmp_path / 'child.py'
    path.write_text('import sys\nsys.path.insert(0, %r)\n' % os.path.dirname(os.path.dirname(csys.__file__)) + code,
                    encoding = 'utf-8')
    env = dict(os.environ)
    if not WINDOWS:
        # a known shell: bash where it is (the prompt mark goes in after ~/.bashrc), else sh
        env['SHELL'] = '/bin/bash' if os.path.isfile('/bin/bash') else '/bin/sh'
    return subprocess.run([sys.executable, str(path)], input = stdin_text, capture_output = True, text = True,
                          env = env, cwd = str(tmp_path), timeout = 120)


def test_shell_instead_of_the_commands(tmp_path):
    marker = tmp_path / 'ran.txt'
    # the marker's path is written with forward slashes: it stands inside a plain string of the child's code, where a
    # backslash of a Windows path would be read as an escape (a temp folder below C:\Users is a syntax error there)
    code = ('from cmeta.utils import sys as csys\n'
            f'r = csys.run(sys.executable + " -c \\"open(r\'{marker.as_posix()}\', \'w\').write(\'x\')\\"", work_dir = {str(tmp_path)!r}, '
            'env = {"CM_SHELL_TEST": "v1"}, open_shell_instead = True, shell_prompt = "cmeta", con = True)\n'
            'print("RESULT", r["returncode"], r.get("shell"))\n')
    nl = '\r\n' if WINDOWS else '\n'
    say = 'echo [%CM_SHELL_TEST%] [%CMETA_SHELL%] [%PROMPT%]' if WINDOWS else 'echo "[$CM_SHELL_TEST] [$CMETA_SHELL] [$PS1]"'
    p = child(tmp_path, code, say + nl + 'exit 7' + nl)
    assert 'RESULT 7 True' in p.stdout, p.stdout + p.stderr
    assert not marker.exists(), 'the command ran'
    assert '[v1] [cmeta]' in p.stdout, p.stdout
    assert '(cmeta) ' in p.stdout, p.stdout


def test_open_shell_without_a_mark_is_as_before(tmp_path):
    code = ('from cmeta.utils import sys as csys\n'
            'from cmeta.utils.files import quote_path\n'
            f'r = csys.run(quote_path(sys.executable) + " -c \\"print(42)\\"", work_dir = {str(tmp_path)!r}, open_shell = True, '
            'capture_output = True)\n'
            'print("RESULT", r["returncode"], r["stdout"].strip())\n')
    nl = '\r\n' if WINDOWS else '\n'
    say = 'echo [%CMETA_SHELL%]' if WINDOWS else 'echo "[${CMETA_SHELL-unset}]"'
    p = child(tmp_path, code, say + nl + 'exit 0' + nl)
    # the shell first, then the command runs as it did
    assert 'RESULT 0 42' in p.stdout, p.stdout + p.stderr
    assert '[cmeta]' not in p.stdout
