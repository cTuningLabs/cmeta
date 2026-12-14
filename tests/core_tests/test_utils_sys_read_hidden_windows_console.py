"""
cmeta.utils.sys.read_hidden on a REAL Windows console (2026-12-15): the keys are written into a console's input as
key events (WriteConsoleInputW) - what a keyboard, a paste or Alt with the number pad gives - and read the way a
passphrase is read. Before this, msvcrt.getwch() gave the letter à (U+00E0, the key "0" of a French keyboard) with
the code of an arrow key's first half: à was dropped together with the key typed after it. Each case runs in a
process of its own with a new console that has no window (CREATE_NO_WINDOW), so nothing shows on the desktop and the
console of the test run is not touched. Windows only.

    python -m pytest test_utils_sys_read_hidden_windows_console.py -q -p no:cacheprovider
"""

import json
import os
import subprocess
import sys

import pytest

import cmeta

pytestmark = pytest.mark.skipif(os.name != 'nt', reason = 'a Windows console')

ENGINE = os.path.dirname(os.path.dirname(os.path.abspath(cmeta.__file__)))

# (character, virtual key, scan code, control key state, key down, repeat)
CHILD = r'''
import ctypes, io, json, sys
from ctypes import wintypes
sys.path.insert(0, sys.argv[1])
spec = json.loads(open(sys.argv[2], encoding = 'utf-8').read())


class KEY_EVENT_RECORD(ctypes.Structure):
    _fields_ = [('bKeyDown', wintypes.BOOL), ('wRepeatCount', wintypes.WORD), ('wVirtualKeyCode', wintypes.WORD),
                ('wVirtualScanCode', wintypes.WORD), ('UnicodeChar', wintypes.WCHAR), ('dwControlKeyState', wintypes.DWORD)]


class EVENT(ctypes.Union):
    _fields_ = [('KeyEvent', KEY_EVENT_RECORD), ('_size', ctypes.c_byte * 16)]


class INPUT_RECORD(ctypes.Structure):
    _fields_ = [('EventType', wintypes.WORD), ('Event', EVENT)]


k32 = ctypes.WinDLL('kernel32', use_last_error = True)
k32.CreateFileW.restype = wintypes.HANDLE
conin = wintypes.HANDLE(k32.CreateFileW('CONIN$', 0x80000000 | 0x40000000, 1 | 2, None, 3, 0, None))
sys.stdin = open('CONIN$', 'r')

import cmeta.utils.sys as usys

out = {'engine': usys.__file__, 'cases': []}
for case in spec:
    recs = []
    for ch, vk, sc, state, down, repeat in case['events']:
        r = INPUT_RECORD()
        r.EventType = 1
        k = r.Event.KeyEvent
        k.bKeyDown, k.wRepeatCount, k.wVirtualKeyCode, k.wVirtualScanCode = down, repeat, vk, sc
        k.UnicodeChar, k.dwControlKeyState = ch, state
        recs.append(r)
    mode = wintypes.DWORD()
    k32.GetConsoleMode(conin, ctypes.byref(mode))
    if case.get('mode_add') or case.get('mode_remove'):
        k32.SetConsoleMode(conin, (mode.value | case.get('mode_add', 0)) & ~case.get('mode_remove', 0))
        k32.GetConsoleMode(conin, ctypes.byref(mode))
    before = mode.value
    n = wintypes.DWORD()
    arr = (INPUT_RECORD * len(recs))(*recs)

    def write():
        k32.WriteConsoleInputW(conin, arr, len(recs), ctypes.byref(n))

    if case.get('late'):
        # typed while the value is read: the console turns a key into what its mode of THAT moment says
        import threading
        threading.Timer(0.5, write).start()
    else:
        write()
    shown = io.StringIO()
    got = {}
    try:
        got['value'] = usys.read_hidden('P: ', stream = shown)
    except KeyboardInterrupt:
        got['interrupted'] = True
    except EOFError as e:
        got['eof'] = str(e)
    k32.GetConsoleMode(conin, ctypes.byref(mode))
    got['mode_kept'] = mode.value == before
    got['shown'] = shown.getvalue()
    out['cases'].append(got)
    k32.FlushConsoleInputBuffer(conin)
print(json.dumps(out, ensure_ascii = True))
'''


def key(ch, vk, sc = 0, state = 0):
    """A key pressed and let go: its two events."""
    return [[ch, vk, sc, state, 1, 1], [ch, vk, sc, state, 0, 1]]


ENTER = key('\r', 0x0D, 0x1C)
LEFT = key('\x00', 0x25, 0x4B, 0x0100)


def letters(text):
    events = []
    for ch in text:
        events += key(ch, 0x41, 0x1E)
    return events


def run(tmp_path, cases):
    spec = tmp_path / 'spec.json'
    spec.write_text(json.dumps(cases), encoding = 'utf-8')
    child = tmp_path / 'child.py'
    child.write_text(CHILD, encoding = 'utf-8')
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'CMETA_HOME')}
    p = subprocess.run([sys.executable, '-I', str(child), ENGINE, str(spec)], env = env, stdin = subprocess.DEVNULL,
                       capture_output = True, timeout = 120, creationflags = 0x08000000)       # CREATE_NO_WINDOW
    assert p.returncode == 0, (p.stdout + p.stderr).decode('utf-8', 'replace')
    out = json.loads(p.stdout.decode('utf-8'))
    assert os.path.normcase(out['engine']).startswith(os.path.normcase(ENGINE)), out['engine']
    return out['cases']


def test_a_grave_is_a_letter_and_the_key_after_it_stays(tmp_path):
    # p, à (the French "0" key), q, Left, r, é, Enter: before the fix "pré" came back
    events = key('p', 0x50, 0x19) + key('à', 0x30, 0x0B) + key('q', 0x51, 0x10) + LEFT + key('r', 0x52, 0x13) \
        + key('é', 0x32, 0x03) + ENTER
    (got,) = run(tmp_path, [{'events': events}])
    assert got['value'] == 'pàqré'
    assert got['shown'] == 'P: *****\n'
    assert got['mode_kept']


def test_a_grave_at_the_end_does_not_swallow_enter(tmp_path):
    (got,) = run(tmp_path, [{'events': letters('abc') + key('à', 0x30, 0x0B) + ENTER}])
    assert got['value'] == 'abcà'


def test_backspace_and_escape_still_work_on_every_letter(tmp_path):
    bs = key('\x08', 0x08, 0x0E)
    esc = key('\x1b', 0x1B, 0x01)
    a1, a2 = run(tmp_path, [{'events': letters('a') + key('à', 0x30, 0x0B) + bs + letters('b') + ENTER},
                            {'events': letters('xy') + key('à', 0x30, 0x0B) + esc + key('à', 0x30, 0x0B) + ENTER}])
    assert a1['value'] == 'ab'
    assert a2['value'] == 'à'


def test_a_key_held_down_alt_with_the_number_pad_and_a_character_outside_the_bmp(tmp_path):
    held = [['x', 0x58, 0x2D, 0, 1, 3], ['x', 0x58, 0x2D, 0, 0, 1]]
    # Alt down, 1 3 5 on the pad (no character), Alt let go: the character comes with Alt's release
    alt = [['\x00', 0x12, 0x38, 0x02, 1, 1]] + key('\x00', 0x61, 0x4F, 0x02) + key('\x00', 0x63, 0x51, 0x02) \
        + key('\x00', 0x65, 0x4C, 0x02) + [['ç', 0x12, 0x38, 0, 0, 1]]
    smile = [['\ud83d', 0, 0, 0, 1, 1], ['\ude00', 0, 0, 0, 1, 1]]           # as a paste gives an emoji: two halves
    h, a, s = run(tmp_path, [{'events': held + ENTER}, {'events': alt + ENTER}, {'events': smile + letters('z') + ENTER}])
    assert h['value'] == 'xxx' and h['shown'] == 'P: ***\n'
    assert a['value'] == 'ç'
    assert s['value'] == '\U0001F600z' and s['shown'] == 'P: **\n'


def test_ctrl_c_stops_and_the_console_mode_is_put_back_even_with_vt_input(tmp_path):
    ctrl_c = key('\x03', 0x43, 0x2E, 0x08)
    # (processed input off while the made-up Ctrl-C is written: written into a processed console it would be a signal)
    # ENABLE_VIRTUAL_TERMINAL_INPUT on before the read (as a program may leave it), the keys typed during the read: an
    # arrow is still no character - with that mode it would come as Escape [ D, and Escape takes everything away
    c, v = run(tmp_path, [{'events': letters('ab') + ctrl_c, 'mode_remove': 0x0001},
                          {'events': letters('a') + LEFT + key('à', 0x30, 0x0B) + ENTER, 'mode_add': 0x0200, 'late': True}])
    assert c.get('interrupted') and c['mode_kept']
    assert v['value'] == 'aà' and v['mode_kept']
