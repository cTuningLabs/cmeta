"""
The core tests of cMeta shared out into parts of about the same size, for machines that run side by side:

    python tests/share_out.py 2/4        the test files of part 2 of 4, on one line

Every test file is in exactly one part. Left out: the tests of protected repositories (they take hours and need the
extra `secure`) and the release tests (they need a built package). Only the standard library is used.

Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def core_tests(root = ROOT):
    """The test files, relative to the root with "/"."""
    found = []
    for folder, dirs, names in os.walk(os.path.join(root, 'tests')):
        dirs[:] = sorted(d for d in dirs if d not in ('__pycache__', 'release_tests'))
        for name in sorted(names):
            if name.startswith('test_') and name.endswith('.py') and not name.startswith('test_protected_'):
                found.append(os.path.relpath(os.path.join(folder, name), root).replace(os.sep, '/'))
    return found


def share_out(files, parts, root = ROOT):
    """The largest file first, each to the part that is the smallest so far."""
    lists = [[0, []] for _ in range(parts)]
    sizes = {f: os.path.getsize(os.path.join(root, *f.split('/'))) for f in files}
    for f in sorted(files, key = lambda f: (-sizes[f], f)):
        smallest = min(lists, key = lambda one: one[0])
        smallest[0] += sizes[f]
        smallest[1].append(f)
    return [sorted(one[1]) for one in lists]


def main(words):
    part, _, parts = (words[0] if len(words) == 1 else '').partition('/')
    if not (part.isdigit() and parts.isdigit() and 1 <= int(part) <= int(parts)):
        print('usage: python tests/share_out.py <part>/<parts>, for example 2/4', file = sys.stderr)
        return 1
    names = share_out(core_tests(), int(parts))[int(part) - 1]
    if not names:
        print('part %s of %s has no test file' % (part, parts), file = sys.stderr)
        return 1
    sys.stdout.write(' '.join(names))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
