"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The word `as_at` of a call. The outermost call of a process's main thread that names `as_at` sets the date of the
run (cmeta/protected.py); the word leaves the request. Its command still receives it, as its caller wrote it, where
it can take it: a command that names `as_at`, one that takes any word (**kwargs), one that takes one dictionary -
as each did before there was a date of a run. A command that takes no such word runs without an error. A NESTED
command receives the date of the run only where it names `as_at` and its caller named none: a command that takes any
word gets what its caller hands on, and nothing else.

A home without protected repositories: none of this needs one. Every command is a process of its own.

    python -m pytest test_date_word_of_a_call.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import subprocess
import sys

import pytest

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
TYPED = '2020-06-20'
RUN = '20200620'
SHOWN = ('got', 'words', 'nested got', 'nested any word got', 'nested named got', 'today', 'error')

CODE = '''from cmeta.category import InitCategory
from cmeta import protected as pr


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def named_(self, ctx, arg1 = None, as_at = None):
        """Names the word."""
        return {'return': 0, 'got': as_at, 'today': pr.today()}

    def anyword_(self, ctx, arg1 = None, **q):
        """Takes any word."""
        return {'return': 0, 'got': q.get('as_at'), 'words': sorted(q), 'today': pr.today()}

    def onedict__(self, params):
        """Takes one dictionary."""
        return {'return': 0, 'got': params.get('as_at')}

    def nodate_(self, ctx, arg1 = None):
        """Takes no date."""
        return {'return': 0, 'got': 'takes no date', 'today': pr.today()}

    def handson_(self, ctx, arg1 = None, **q):
        """Hands its own word on by name to a command that takes any word - as a model does that calls another."""
        r = self.cm.access({'category': 'demo.word', 'command': 'anyword', 'con': False, **{k: v for k, v in q.items() if k == 'as_at'}})
        return {'return': 0, 'got': q.get('as_at'), 'nested got': r.get('got')}

    def handsnothing_(self, ctx, arg1 = None, **q):
        """Calls a command that takes any word and one that names the word, and hands nothing on."""
        r = self.cm.access({'category': 'demo.word', 'command': 'anyword', 'con': False})
        r2 = self.cm.access({'category': 'demo.word', 'command': 'named', 'con': False})
        return {'return': 0, 'got': q.get('as_at'), 'nested any word got': r.get('got'), 'nested named got': r2.get('got')}
'''

COMMANDS = ('named', 'anyword', 'onedict', 'nodate', 'handson', 'handsnothing')

CALL = '''
import json, sys, threading
from cmeta import CMeta
cm = CMeta()
out = {'with the word': {}, 'without': {}, 'in a thread': {}}
for command in %r:
    out['with the word'][command] = cm.access({'category': 'demo.word', 'command': command, 'as_at': %r, 'con': False})
    out['without'][command] = cm.access({'category': 'demo.word', 'command': command, 'con': False})

def work():
    for command in ('named', 'anyword'):
        out['in a thread'][command] = cm.access({'category': 'demo.word', 'command': command, 'as_at': %r, 'con': False})

t = threading.Thread(target = work)
t.start()
t.join()
out['after every call the date of the run'] = __import__('cmeta').protected.as_at()
sys.stdout.write('ANSWER ' + json.dumps(out, default = str))
''' % (COMMANDS, TYPED, TYPED)


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.lstrip('\n').encode('utf-8'))


def shown(r):
    return {k: r[k] for k in SHOWN if k in r}


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each command answered."""
    box = tmp_path_factory.mktemp('date-word')
    home = box / 'home'
    home.mkdir()
    pub = box / 'r-pub'
    write(pub / '_cmr.yaml', 'artifact: r-pub,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(pub / 'category' / 'demo.word' / '_cmeta.yaml',
          "artifact: demo.word,2c3d4e5f60718293\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % CATEGORY_CATEGORY)
    write(pub / 'category' / 'demo.word' / 'api' / 'v1.py', CODE)
    env = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
    env.update({'CMETA_HOME': str(home), 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})

    def run(words):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = env, timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def answer(*args):
        rc, out = run(['-m', 'cmeta'] + list(args) + ['-j'])
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):])
        except ValueError:
            return rc, {'error': out[-300:]}

    plugged = run(['-m', 'cmeta', 'repo', 'plug', str(pub), '-q'])
    assert plugged[0] == 0, plugged[1][-300:]
    indexed = run(['-m', 'cmeta', '--reindex', '-q'])
    assert indexed[0] == 0, indexed[1][-300:]

    s = {'command line': {}, 'command line, no word': {}}
    for command in COMMANDS:
        rc, r = answer('demo.word', command, '--as_at=' + TYPED)
        s['command line'][command] = dict(shown(r), rc = rc)
        rc, r = answer('demo.word', command)
        s['command line, no word'][command] = dict(shown(r), rc = rc)

    rc, r = answer('demo.word', 'anyword', '--as_at=no-date-at-all')
    s['a wrong date'] = dict(shown(r), rc = rc)

    script = box / 'call.py'
    write(script, CALL)
    rc, out = run([str(script)])
    assert rc == 0 and 'ANSWER ' in out, out[-600:]
    py = json.loads(out[out.index('ANSWER ') + 7:])
    s['python'] = {k: shown(v) for k, v in py['with the word'].items()}
    s['python, no word'] = {k: shown(v) for k, v in py['without'].items()}
    s['python, in a thread'] = {k: shown(v) for k, v in py['in a thread'].items()}
    s['python, the date of the run after every call'] = py['after every call the date of the run']
    return s


@pytest.mark.parametrize('way', ['command line', 'python'])
def test_a_command_that_names_the_word_receives_it_as_its_caller_wrote_it(story, way):
    r = story[way]['named']
    assert r.get('got') == TYPED and r.get('today') == RUN, r


@pytest.mark.parametrize('way', ['command line', 'python'])
def test_a_command_that_takes_any_word_receives_it_and_runs_as_of_that_date(story, way):
    r = story[way]['anyword']
    assert r.get('got') == TYPED and r.get('words') == ['as_at'] and r.get('today') == RUN, r


@pytest.mark.parametrize('way', ['command line', 'python'])
def test_a_command_that_takes_one_dictionary_receives_it(story, way):
    r = story[way]['onedict']
    assert r.get('got') == TYPED, r


@pytest.mark.parametrize('way', ['command line', 'python'])
def test_a_command_that_takes_no_date_runs_as_of_that_date_without_an_error(story, way):
    r = story[way]['nodate']
    assert r.get('got') == 'takes no date' and r.get('today') == RUN and 'error' not in r, r


@pytest.mark.parametrize('way', ['command line', 'python'])
def test_a_word_handed_on_by_name_reaches_the_nested_command(story, way):
    r = story[way]['handson']
    assert r.get('got') == TYPED and r.get('nested got') == TYPED, r


@pytest.mark.parametrize('way', ['command line', 'python'])
def test_a_nested_command_gets_the_date_of_the_run_only_where_it_names_the_word(story, way):
    r = story[way]['handsnothing']
    assert r.get('got') == TYPED and r.get('nested any word got') is None and r.get('nested named got') == RUN, r


@pytest.mark.parametrize('way', ['command line, no word', 'python, no word'])
@pytest.mark.parametrize('command', COMMANDS)
def test_without_the_word_no_command_receives_a_date(story, way, command):
    r = story[way][command]
    dates = {k: v for k, v in r.items() if k in ('got', 'nested got', 'nested any word got', 'nested named got') and v not in (None, 'takes no date')}
    assert dates == {} and r.get('words', []) == [] and 'error' not in r, r


def test_a_wrong_date_is_said_before_the_command_runs(story):
    r = story['a wrong date']
    assert r.get('rc') != 0 and 'not a date' in str(r.get('error')), r


def test_a_call_of_another_thread_keeps_the_word_in_its_request(story):
    # (the date of a run is of the process's main thread: in another thread the word stays what it was - a word of the request)
    r = story['python, in a thread']
    assert r['named'].get('got') == TYPED and r['anyword'].get('got') == TYPED, r


def test_nothing_of_the_date_is_left_after_the_calls(story):
    assert story['python, the date of the run after every call'] is None
