"""
tests/share_out.py: the core tests shared out over the machines of GitHub's workflow test-core.yml.

Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.
"""

import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, 'tests', 'share_out.py')


def ask(*words):
    q = subprocess.run([sys.executable, SCRIPT] + list(words), stdout = subprocess.PIPE, stderr = subprocess.PIPE, stdin = subprocess.DEVNULL)
    return q.returncode, q.stdout.decode('utf-8')


@pytest.mark.parametrize('parts', [1, 4])
def test_every_test_file_is_in_exactly_one_part(parts):
    wanted = []
    for folder, _, names in os.walk(os.path.join(ROOT, 'tests')):
        for name in names:
            rel = os.path.relpath(os.path.join(folder, name), ROOT).replace(os.sep, '/')
            if re.search(r'/test_[^/]*\.py$', rel) and '/test_protected_' not in rel and '/release_tests/' not in rel:
                wanted.append(rel)

    found = []
    for part in range(1, parts + 1):
        code, text = ask('%d/%d' % (part, parts))
        assert code == 0 and text.split() and '\n' not in text and '\r' not in text
        found += text.split()

    assert sorted(found) == sorted(wanted)
    assert 'tests/core_tests/test_share_out.py' in found


@pytest.mark.parametrize('words', [[], ['5/4'], ['0/4'], ['4'], ['a/b'], ['1/4', '2/4'], ['9999/9999']])
def test_a_part_that_does_not_exist_is_an_error(words):
    # (an empty answer would let pytest run everything, or nothing, and say that it passed)
    assert ask(*words) == (1, '')


def test_the_workflow_runs_every_part():
    with open(os.path.join(ROOT, '.github', 'workflows', 'test-core.yml'), encoding = 'utf-8') as f:
        text = f.read()
    parts = re.search(r'^ *part: \[([0-9, ]+)\]$', text, re.M).group(1).split(',')
    of = re.search(r'share_out\.py \$\{\{ matrix\.part \}\}/(\d+)', text).group(1)
    assert [int(p) for p in parts] == list(range(1, int(of) + 1))
