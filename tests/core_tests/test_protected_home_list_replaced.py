"""
The home's list of repositories is read while the engine writes it.

Which repository a folder is - the name that the cMeta home registered it with - is read from the home's own list
of repositories (repos.json) each time it is asked. The engine writes that list as a new file put in the place of
the old one. On Windows the file cannot be opened for an instant while that happens: a reader that gives up at
once answers "cannot be read", and the protection commands refuse on that answer. So the list is read with a moment
of patience (an eighth of a second in all).

Here a process replaces a list of some length again and again, as the engine writes it, while the question is asked
many times: never another name than the registered one, and the answer "cannot be read" stays rare. A list that is
not there, or is no list, is not waited for.

No cMeta home and no key: two made-up folders with made-up UIDs, and a list of the test's own that is named to the
functions (as a command names the list of its own home).

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import json
import subprocess
import sys
import time

from cmeta import protected as pr

UID_A, UID_B, MADE_UP = '1a2b3c4d5e6f7081', '2b3c4d5e6f708192', 'd4e5f60718293a4b'

# a process of the test's own: the list written again and again as the engine writes it - a new file beside it,
# then put in its place
WRITER = r'''
import os
import sys
import time

path, seconds, pause = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])

with open(path, 'rb') as f:
    data = f.read()

end, replaced = time.monotonic() + seconds, 0
sys.stdout.write('GOING\n')
sys.stdout.flush()

while time.monotonic() < end:
    new = path + '.new%d' % (replaced % 5)
    with open(new, 'wb') as f:
        f.write(data)
    while True:
        try:
            os.replace(new, path)
            break
        except PermissionError:                     # (a reader has the file open at this instant: again)
            time.sleep(0.0005)
    replaced += 1
    time.sleep(pause)

sys.stdout.write('REPLACED %d\n' % replaced)
'''


def made(box):
    """Two folders and the list that names them: r-a is what it was registered as; the file of r-b names a made-up
    UID (not as registered). Sixty more lines, as a home with many repositories has."""
    a, b = box / 'r-a', box / 'r-b'
    for folder, name, uid in ((a, 'r-a', UID_A), (b, 'r-b', MADE_UP)):
        folder.mkdir(parents = True)
        (folder / '_cmr.yaml').write_text('artifact: %s,%s\n' % (name, uid), encoding = 'utf-8')

    listed = {str(a): {'meta': {'registered': 'r-a,' + UID_A}}, str(b): {'meta': {'registered': 'r-b,' + UID_B}}}
    for i in range(60):
        listed[str(box / ('r-%02d' % i))] = {'meta': {'registered': 'r-%02d,%016x' % (i, 0x3000000000000000 + i)}}

    lst = box / 'repos.json'
    lst.write_text(json.dumps(listed, indent = 2), encoding = 'utf-8')
    return a, b, lst


def asked_while_replaced(box, pause, seconds):
    a, b, lst = made(box)
    n = {'asked': 0, 'not_read': 0, 'as_registered': 0, 'other': 0, 'at_not_read': 0, 'at_true': 0, 'at_other': 0}
    writer = subprocess.Popen([sys.executable, '-B', '-c', WRITER, str(lst), str(seconds), str(pause)],
                              stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, text = True, cwd = str(box))
    try:
        assert writer.stdout.readline().strip() == 'GOING'
        end = time.monotonic() + seconds - 1.0
        while time.monotonic() < end:
            r = pr.registered_as(str(a), str(lst))
            n['asked'] += 1
            n['not_read' if r is None else 'as_registered' if r == UID_A else 'other'] += 1
            v = pr.not_as_registered_at(str(b / 'demo.person' / 'x'), str(lst))
            n['at_not_read' if v is None else 'at_true' if v is True else 'at_other'] += 1
        said = writer.communicate(timeout = 60)[0]
    finally:
        if writer.poll() is None:
            writer.kill()                               # (a process of this test's own)
    n['replaced'] = int(said.split()[1])
    return n


def test_the_homes_list_is_read_while_it_is_replaced(tmp_path):
    n = asked_while_replaced(tmp_path, 0.003, 5.0)
    # the story happened: the list was replaced many times while it was asked many times
    assert n['replaced'] > 50 and n['asked'] >= 20, n
    # never another answer than the registered name (or "cannot be read"), for either question
    assert n['other'] == 0 and n['at_other'] == 0, n
    # ... and "cannot be read" stays rare: without the moment of patience about every second question fails on
    # Windows while a list is replaced every few milliseconds
    assert n['not_read'] * 10 <= n['asked'] and n['at_not_read'] * 10 <= n['asked'], \
        'the list could not be read while it was replaced: %s' % n


def test_a_list_that_is_not_there_or_is_no_list_is_not_read_and_not_waited_for(tmp_path):
    a, b, lst = made(tmp_path)
    assert pr.registered_as(str(a), str(lst)) == UID_A and pr.registered_as(str(b), str(lst)) == UID_B
    assert pr.not_as_registered_at(str(a / 'x'), str(lst)) is False and pr.not_as_registered_at(str(b / 'x'), str(lst)) is True
    assert pr.not_as_registered_at(str(tmp_path / 'elsewhere' / 'x'), str(lst)) is False

    # a list that is not there: "cannot be read", at once (the patience is for a file that is being replaced)
    t = time.monotonic()
    for i in range(20):
        assert pr.registered_as(str(a), str(lst) + '.not-there') is None
        assert pr.not_as_registered_at(str(a / 'x'), str(lst) + '.not-there') is None
    took = time.monotonic() - t
    assert took < 1.0, 'a list that is not there is waited for: %.3f s for 40 questions' % took

    # half a list, and what is no list
    lst.write_text('{"half a list', encoding = 'utf-8')
    assert pr.registered_as(str(a), str(lst)) is None and pr.not_as_registered_at(str(a / 'x'), str(lst)) is None
    lst.write_text('[]', encoding = 'utf-8')
    assert pr.registered_as(str(a), str(lst)) is None
