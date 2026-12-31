"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

A request to cMeta is a dictionary. A mapping of another kind (collections.UserDict, a ChainMap, a class with keys())
is read as one at the door of access(), as before. Anything else - a list, a text, None, a number, an object without
keys() that still answers what a command asks of it - is refused there with one clear error, and nothing runs: such
a request would run without the scope and the keys that it names, which are taken out of a dictionary alone.

A home without protected repositories: none of this needs one. The calls run in a process of their own.

    python -m pytest test_request_is_a_dictionary.py -q -p no:cacheprovider
"""

import json
import os
import subprocess
import sys

import pytest


CODE = r'''
import collections, json, sys
from cmeta import CMeta

cm = CMeta(home = sys.argv[1])
cm.access({'category': 'repo', 'command': 'list', 'con': False})


class Answers:
    """No keys(): it holds the words of a request and answers get(), [], in and iteration - what a command asks of a
    request - and it names a scope that hides every repository."""
    def __init__(self, d):
        self.d = d
    def get(self, k, default = None):
        return self.d.get(k, default)
    def __getitem__(self, k):
        return self.d[k]
    def __contains__(self, k):
        return k in self.d
    def __iter__(self):
        return iter(self.d)
    def __len__(self):
        return len(self.d)
    def copy(self):
        return dict(self.d)
    def pop(self, k, *a):
        return self.d.pop(k, *a)
    def items(self):
        return self.d.items()


WORDS = {'category': 'repo', 'command': 'list', 'con': False}
out = {}
for kind, request in (('a dictionary', dict(WORDS)),
                      ('a UserDict', collections.UserDict(WORDS)),
                      ('a ChainMap', collections.ChainMap({}, dict(WORDS))),
                      ('a list', ['category', 'repo', 'command', 'list']),
                      ('a list of pairs', list(WORDS.items())),
                      ('a tuple', tuple(WORDS.items())),
                      ('a text', 'repo list'),
                      ('None', None),
                      ('a number', 42),
                      ('an object without keys()', Answers(dict(WORDS, hide_repos = '*')))):
    try:
        r = cm.access(request)
        out[kind] = {'return': r.get('return'), 'error': r.get('error'), 'listed': 'lst' in r or 'repos' in r}
    except Exception as e:
        out[kind] = {'raised': type(e).__name__}

# (a nested call made by a command is refused the same way: the next call of the same object still works)
r = cm.access({'category': 'repo', 'command': 'list', 'con': False})
out['a dictionary after them'] = {'return': r.get('return')}
print('RESULT ' + json.dumps(out))
'''


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    home = tmp_path_factory.mktemp('home')
    env = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') or k in ('CMETA_INTERNAL_REPO_PATH',)}
    env.update({'CMETA_HOME': str(home), 'PYTHONIOENCODING': 'utf-8'})
    q = subprocess.run([sys.executable, '-B', '-c', CODE, str(home)], capture_output = True, env = env,
                       stdin = subprocess.DEVNULL, timeout = 300)
    text = (q.stdout + q.stderr).decode('utf-8', 'replace')
    lines = [line for line in text.splitlines() if line.startswith('RESULT ')]
    assert lines, text[-2000:]
    return json.loads(lines[-1][len('RESULT '):])


@pytest.mark.parametrize('kind', ['a dictionary', 'a UserDict', 'a ChainMap', 'a dictionary after them'])
def test_a_dictionary_and_a_mapping_of_another_kind_are_answered_as_before(story, kind):
    assert story[kind]['return'] == 0, story[kind]


@pytest.mark.parametrize('kind', ['a list', 'a list of pairs', 'a tuple', 'a text', 'None', 'a number', 'an object without keys()'])
def test_a_request_that_is_no_dictionary_is_refused_with_one_clear_error(story, kind):
    got = story[kind]
    assert 'raised' not in got, got
    assert got['return'] == 1, got
    assert got['error'].startswith('a request to cMeta is a dictionary - this one is '), got
    assert got['error'].endswith('nothing was done'), got
    assert not got['listed'], got


def test_the_error_says_what_was_handed(story):
    assert 'this one is of the type list, with no keys()' in story['a list']['error']
    assert 'this one is None:' in story['None']['error']
    assert 'this one is of the type str, with no keys()' in story['a text']['error']
    assert 'this one is of the type Answers, with no keys()' in story['an object without keys()']['error']
