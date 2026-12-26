"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The word `as_at` of a call, for the shapes of commands beside the plain ones (test_date_word_of_a_call.py has
those). The word of the outermost call sets the date of the run and leaves the request; its command still receives
it as its caller wrote it - the same value, at the same place among its words:

- a command whose annotation names nothing that is defined at run time (Python 3.14 works an annotation out when
  it is asked for): the call is not stopped, on its own call and nested;
- a command behind a decorator made with functools.wraps: a wrapper that takes any word receives it;
- a command line whose category describes the word (cli_params): typed and checked, as every described word;
- a command of one dictionary whose name has no underscore at its end;
- a word that is a number arrives as a number.

And what a dated call leaves: nothing for the next call - also after a command that raised -, nothing for a thread
that the command starts, nothing in the origin or the replay file of a command that the dated call calls - also
after a request whose get() answers for a word that it does not hold; the word in what is kept of the call for a
replay (--repro, the origin of the context), and a replay that is of the same date.

A home without protected repositories: none of this needs one. Every command is a process of its own.

    python -m pytest test_date_word_shapes.py -q -p no:cacheprovider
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
WAYS = pytest.mark.parametrize('way', ['command line', 'python'])

# (an annotation that names nothing at run time: before Python 3.14 it can only be written as text)
ANNOTATION = 'NotDefinedAnywhere' if sys.version_info >= (3, 14) else "'NotDefinedAnywhere'"

CODE = '''import functools
import threading

from cmeta.category import InitCategory
from cmeta import protected as pr


def passes_on(f):
    """A decorator made with functools.wraps: its wrapper takes any word and hands all of them on."""
    @functools.wraps(f)
    def wrapper(self, *a, **kw):
        return f(self, *a, **kw)
    return wrapper


def takes_the_word_out(f):
    """A decorator made with functools.wraps: its wrapper takes the word out itself - the command under it names no date."""
    @functools.wraps(f)
    def wrapper(self, *a, **kw):
        word = kw.pop('as_at', None)
        r = f(self, *a, **kw)
        r['the wrapper got'] = word
        return r
    return wrapper


class HasKeys:
    """A request of a class that has what a dictionary has - it hands everything on to the dictionary that it holds -
    and is no mapping by its class."""
    def __init__(self, words):
        self.words = dict(words)
    def __getattr__(self, name):
        if name == 'words':
            raise AttributeError(name)
        return getattr(self.words, name)
    def __getitem__(self, k):
        return self.words[k]
    def __setitem__(self, k, v):
        self.words[k] = v
    def __delitem__(self, k):
        del self.words[k]
    def __contains__(self, k):
        return k in self.words
    def __iter__(self):
        return iter(self.words)
    def __len__(self):
        return len(self.words)


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def anyword_(self, ctx, arg1 = None, **q):
        return {'return': 0, 'got': q.get('as_at'), 'type': type(q.get('as_at')).__name__, 'order': list(q), 'today': pr.today()}

    def named_(self, ctx, arg1 = None, as_at = None):
        return {'return': 0, 'got': as_at, 'today': pr.today()}

    def onedict__(self, params):
        return {'return': 0, 'got': params.get('as_at'), 'order': list(params)}

    def plain(self, params):
        return {'return': 0, 'got': params.get('as_at')}

    def annotany_(self, ctx, arg1: @ANNOTATION@ = None, **q):
        return {'return': 0, 'got': q.get('as_at'), 'today': pr.today()}

    def annotnamed_(self, ctx, arg1: @ANNOTATION@ = None, as_at = None):
        return {'return': 0, 'got': as_at, 'today': pr.today()}

    def callsannot_(self, ctx, arg1 = None, **q):
        r = self.cm.access({'category': 'demo.shape', 'command': 'annotany', 'con': False})
        r2 = self.cm.access({'category': 'demo.shape', 'command': 'annotnamed', 'con': False})
        return {'return': 0, 'got': q.get('as_at'), 'nested any word got': r.get('got'), 'nested named got': r2.get('got'),
                'nested errors': [str(x.get('error') or '') for x in (r, r2) if x.get('return')]}

    @takes_the_word_out
    def wrapped_(self, ctx, arg1 = None):
        return {'return': 0, 'today': pr.today()}

    @passes_on
    def wrappednamed_(self, ctx, arg1 = None, as_at = None):
        return {'return': 0, 'got': as_at, 'today': pr.today()}

    def described_(self, ctx, arg1 = None, as_at = None):
        return {'return': 0, 'got': as_at, 'type': type(as_at).__name__}

    def choice_(self, ctx, arg1 = None, as_at = None):
        return {'return': 0, 'got': as_at}

    def raises_(self, ctx, arg1 = None, **q):
        raise RuntimeError('a made-up failure of a command')

    def threadinside_(self, ctx, arg1 = None, **q):
        got = {}

        def work():
            r = self.cm.access({'category': 'demo.shape', 'command': 'anyword', 'con': False})
            got['the thread ran'] = r.get('return') == 0
            got['the thread got'] = r.get('got')
            got['the thread today'] = r.get('today')
            # (a word of its own that is no day: in a thread it is an ordinary word of its request)
            r = self.cm.access({'category': 'demo.shape', 'command': 'anyword', 'as_at': 'whenever', 'con': False})
            got['the thread own word ran'] = r.get('return') == 0
            got['the thread own word got'] = r.get('got')
            got['the thread own word today'] = r.get('today')
            # (a word of its own that IS a day: an ordinary word there too - it dates nothing)
            r = self.cm.access({'category': 'demo.shape', 'command': 'anyword', 'as_at': '2019-01-01', 'con': False})
            got['the thread own day got'] = r.get('got')
            got['the thread own day today'] = r.get('today')
            # (a request that is a mapping and no dictionary, with an EMPTY set of keys: read as a dictionary there too)
            import collections
            r = self.cm.access(collections.UserDict({'category': 'demo.shape', 'command': 'anyword', 'first': 1, pr.WORD: {}, 'con': False}))
            got['the thread mapping ran'] = r.get('return') == 0
            got['the thread mapping order'] = r.get('order')
            # (... and a request of a class that only has what a dictionary has)
            try:
                r = self.cm.access(HasKeys({'category': 'demo.shape', 'command': 'anyword', 'first': 1, pr.WORD: {}, 'con': False}))
                got['the thread class ran'] = r.get('return') == 0
                got['the thread class order'] = r.get('order')
            except Exception as e:
                got['the thread class ran'] = 'raised ' + type(e).__name__

        t = threading.Thread(target = work)
        t.start()
        t.join()
        return dict(got, **{'return': 0, 'got': q.get('as_at')})

    def origin_(self, ctx, arg1 = None, **q):
        return {'return': 0, 'got': q.get('as_at'), 'the origin holds': ((ctx.get('origin') or {}).get('params') or {}).get('as_at')}

    def callsothers_(self, ctx, arg1 = None, **q):
        """Calls other commands without a word: one that says its origin, one behind functools.wraps that names the
        word, one whose call is kept for a replay (the file is read and removed here)."""
        import json
        import os
        o = self.cm.access({'category': 'demo.shape', 'command': 'origin', 'con': False})
        w = self.cm.access({'category': 'demo.shape', 'command': 'wrappednamed', 'con': False})
        self.cm.access({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'repro': True, 'con': False})
        e = self.cm.access({'category': 'demo.shape', 'first': 1, 'con': False})
        # (nested requests with a word of their own: an ordinary word there - one that is no day is not refused, one
        # that is a day dates nothing)
        n = self.cm.access({'category': 'demo.shape', 'command': 'anyword', 'as_at': 'whenever', 'con': False})
        d = self.cm.access({'category': 'demo.shape', 'command': 'anyword', 'as_at': '2019-01-01', 'con': False})
        # (a nested request that is a mapping and no dictionary, with an EMPTY set of keys: read as a dictionary)
        import collections
        m = self.cm.access(collections.UserDict({'category': 'demo.shape', 'command': 'anyword', 'first': 1, pr.WORD: {}, 'con': False}))
        # (... and one of a class that only has what a dictionary has)
        try:
            k = self.cm.access(HasKeys({'category': 'demo.shape', 'command': 'anyword', 'first': 1, pr.WORD: {}, 'con': False}))
        except Exception as e:
            k = {'return': 'raised ' + type(e).__name__}
        kept = None
        if os.path.isfile('cmeta-repro-input.json'):
            with open('cmeta-repro-input.json', encoding = 'utf-8') as f:
                kept = json.load(f)
            for name in ('cmeta-repro-input.json', 'cmeta-repro-input2.json', 'cmeta-repro-output.json'):
                if os.path.isfile(name):
                    os.remove(name)
        return {'return': 0, 'got': q.get('as_at'), 'nested origin got': o.get('got'), 'nested origin holds': o.get('the origin holds'),
                'nested wrapped named got': w.get('got'), 'nested file is there': kept is not None,
                'nested file holds': (kept or {}).get('as_at'), 'nested file first': (kept or {}).get('first'),
                'nested no command says': str(e.get('error')),
                'nested own word ran': n.get('return') == 0, 'nested own word got': n.get('got'), 'nested own word today': n.get('today'),
                'nested own day got': d.get('got'), 'nested own day today': d.get('today'),
                'nested mapping ran': m.get('return') == 0, 'nested mapping order': m.get('order'),
                'nested class ran': k.get('return') == 0, 'nested class order': k.get('order')}
'''.replace('@ANNOTATION@', ANNOTATION)

META = '''artifact: demo.shape,3d4e5f6071829304
category: %s
last_api_version: 1
base_category_default_api_versions:
  '1': 1
cli_params:
  described:
    as_at: int
  choice:
    as_at:
      values: ['2020-06-20', '2020-06-21']
''' % CATEGORY_CATEGORY

COMMANDS = ('annotany', 'annotnamed', 'callsannot', 'wrapped', 'wrappednamed', 'plain', 'threadinside', 'origin', 'callsothers')

CALL = '''
import json, sys
from cmeta import CMeta
from cmeta import core
from cmeta import protected as pr
cm = CMeta()


def call(**words):
    # (a call that raises is one answer of the story, not the end of it)
    try:
        return cm.access(dict(words, category = 'demo.shape', con = False))
    except Exception as e:
        return {'return': 99, 'error': 'the call raised %%s: %%s' %% (type(e).__name__, e)}


out = {'with the word': {}}
for command in %r:
    out['with the word'][command] = call(command = command, as_at = %r)

out['a number'] = call(command = 'anyword', as_at = 20200620)
out['among other words'] = {command: cm.access({'category': 'demo.shape', 'command': command, 'first': 1, 'as_at': %r, 'last': 2, 'con': False})
                            for command in ('anyword', 'onedict')}
out['among other words']['onedict, the word last'] = cm.access({'category': 'demo.shape', 'command': 'onedict', 'first': 1, 'as_at': %r, 'con': False})
out['among other words']['onedict, a context handed in before the word'] = cm.access({'category': 'demo.shape', 'command': 'onedict', 'ctx': {}, 'first': 1,
                                                                                        'as_at': %r, 'con': False})
out['no command'] = cm.access({'category': 'demo.shape', 'first': 1, 'as_at': %r, 'con': False})
try:
    r = cm.access({'category': 'demo.shape', 'command': 'raises', 'as_at': %r, 'con': False})
    out['a command that raises'] = 'answered %%s' %% r.get('return')
except RuntimeError as e:
    out['a command that raises'] = 'raised: %%s' %% e
out['after it, the date of the run'] = pr.as_at()
out['after it, a call without the word'] = cm.access({'category': 'demo.shape', 'command': 'anyword', 'con': False})
out['kept'] = [core._names_as_at.cache_info().maxsize, core._names_as_at.cache_info().currsize,
               core._has_any_word.cache_info().maxsize, core._has_any_word.cache_info().currsize]


class Odd(dict):
    """A request whose get() answers for a word that is not among its keys."""
    def get(self, k, d = None):
        return %r if k == 'as_at' else super().get(k, d)


try:
    r = cm.access(Odd({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'con': False}))
    out['an odd request'] = 'answered %%s, got %%s, order %%s, dated %%s' %% (r.get('return'), r.get('got'), r.get('order'), r.get('today') == %r)
except Exception as e:
    out['an odd request'] = 'raised %%s' %% type(e).__name__
out['after the odd request, the date of the run'] = pr.as_at()
out['after the odd request, a call without the word'] = cm.access({'category': 'demo.shape', 'command': 'named', 'con': False})

import collections
out['no command, a request of another class'] = cm.access(collections.OrderedDict([('category', 'demo.shape'), ('first', 1), ('con', False)]))


class Raises:
    """A word whose comparison raises."""
    def __eq__(self, other):
        raise RuntimeError('made up: this word cannot be compared')


# (an EMPTY set of keys is handed: no key is made, read or printed)
try:
    r = cm.access({'category': 'demo.shape', 'command': 'anyword', pr.WORD: {}, 'as_at': Raises(), 'con': False})
    out['a word that raises'] = 'answered %%s' %% r.get('return')
except RuntimeError as e:
    out['a word that raises'] = 'raised: %%s' %% e
out['after a word that raises'] = [pr.keys() is None, pr.as_at() is None]


class RaisesAsText:
    """A word whose text raises (its comparison works)."""
    def __str__(self):
        raise RuntimeError('made up: this word has no text')


try:
    r = cm.access({'category': 'demo.shape', 'command': 'anyword', pr.WORD: {}, 'as_at': RaisesAsText(), 'con': False})
    out['a word whose text raises'] = 'answered %%s' %% r.get('return')
except RuntimeError as e:
    out['a word whose text raises'] = 'raised: %%s' %% e
out['after a word whose text raises'] = [pr.keys() is None, pr.as_at() is None]

# an empty word: an ordinary word of its request, and no date
r = cm.access({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'as_at': '', 'con': False})
out['an empty word'] = [r.get('return'), r.get('got'), r.get('order'), r.get('today')]
out['after an empty word'] = pr.as_at()

# a request that is a mapping and no dictionary: read as a dictionary - with the word of the keys, with the date
# word, with neither (an EMPTY set of keys is handed: no key is made, read or printed). The day is the story's TYPED.
import collections.abc
import types


class OwnMapping(collections.abc.Mapping):
    """A mapping of a class of its own: no dictionary, no UserDict."""
    def __init__(self, words):
        self.words = dict(words)
    def __getitem__(self, k):
        return self.words[k]
    def __iter__(self):
        return iter(self.words)
    def __len__(self):
        return len(self.words)


class LikeOne:
    """A class that can do what a dictionary can - keys(), copy(), get(), [], in: it hands everything on to the
    dictionary that it holds - and is no mapping by its class."""
    def __init__(self, words):
        self.words = dict(words)
    def __getattr__(self, name):
        if name == 'words':
            raise AttributeError(name)
        return getattr(self.words, name)
    def __getitem__(self, k):
        return self.words[k]
    def __setitem__(self, k, v):
        self.words[k] = v
    def __delitem__(self, k):
        del self.words[k]
    def __contains__(self, k):
        return k in self.words
    def __iter__(self):
        return iter(self.words)
    def __len__(self):
        return len(self.words)


OTHER_KINDS = (('UserDict', collections.UserDict), ('mapping proxy', types.MappingProxyType),
               ('a mapping of a class of its own', OwnMapping), ('a class with keys() that is no mapping', LikeOne))
out['a mapping'] = []
for kind, make in OTHER_KINDS:
    seen = [kind]
    try:
        r = cm.access(make({'category': 'demo.shape', 'command': 'anyword', 'first': 1, pr.WORD: {}, 'con': False}))
        seen += [r.get('return'), r.get('order'), pr.keys() is None]
        r = cm.access(make({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'as_at': '2020-06-20', 'last': 2, 'con': False}))
        seen += [r.get('got'), r.get('order'), r.get('today'), pr.as_at() is None]
        r = cm.access(make({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'con': False}))
        seen += [r.get('return'), r.get('order')]
    except Exception as e:
        seen += ['raised ' + type(e).__name__]
    out['a mapping'].append(seen)


class CannotSay(collections.UserDict):
    """A mapping that cannot say which words it holds."""
    def __contains__(self, k):
        raise RuntimeError('made up: this request cannot say what it holds')


try:
    r = cm.access(CannotSay({'category': 'demo.shape', 'command': 'anyword', 'first': 1, pr.WORD: {}, 'con': False}))
    out['a mapping that cannot say'] = [r.get('return'), r.get('order'), pr.keys() is None]
except Exception as e:
    out['a mapping that cannot say'] = ['raised %%s' %% type(e).__name__, None, pr.keys() is None]

class CannotBeRead(collections.UserDict):
    """A mapping that cannot be read as a dictionary - its keys() raises; whatever else is asked of it works (a
    request that went on as this object would be answered, with the word of the keys among its words)."""
    def keys(self):
        raise RuntimeError('made up: this request cannot be read')


try:
    r = cm.access(CannotBeRead({'category': 'demo.shape', 'command': 'anyword', 'first': 1, pr.WORD: {}, 'con': False}))
    out['a mapping that cannot be read'] = ['answered %%s' %% r.get('return'), r.get('order'), pr.keys() is None, pr.as_at() is None]
except RuntimeError as e:
    out['a mapping that cannot be read'] = ['raised: %%s' %% e, None, pr.keys() is None, pr.as_at() is None]


class KeysIsNoMethod(collections.UserDict):
    """A request whose `keys` is a list and no method: nothing reads it as a dictionary; whatever else is asked of
    it works."""
    keys = ['category', 'command']


try:
    r = cm.access(KeysIsNoMethod({'category': 'demo.shape', 'command': 'anyword', 'first': 1, pr.WORD: {}, 'con': False}))
    out['keys that is no method'] = ['answered ' + str(r.get('return')), r.get('order'), pr.keys() is None, pr.as_at() is None]
except Exception as e:
    out['keys that is no method'] = ['raised ' + type(e).__name__, None, pr.keys() is None, pr.as_at() is None]
r = cm.access({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'con': False})
out['after keys that is no method'] = [r.get('return'), r.get('order')]

# the scope of a call: read out of a request that is a mapping as out of a dictionary. The repository of the made-up
# category is hidden for the call - the category is not found -, and the next call, with no scope, finds it again
out['a scope'] = []
for kind, make in (('dictionary', dict), ('ChainMap', lambda d: collections.ChainMap({}, d))) + OTHER_KINDS:
    seen = [kind]
    try:
        r = cm.access(make({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'hide_repos': 'r-pub', 'con': False}))
        seen += [r.get('return'), str(r.get('error'))[:200]]
        r = cm.access(make({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'con': False}))
        seen += [r.get('return'), r.get('order')]
        # (a clearance that is none is refused - whatever kind of request names it -, and the next call runs)
        r = cm.access(make({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'clearance': 'no such clearance', 'con': False}))
        seen += [r.get('return'), str(r.get('error'))[:200]]
        r = cm.access(make({'category': 'demo.shape', 'command': 'anyword', 'first': 1, 'con': False}))
        seen += [r.get('return'), r.get('order')]
    except Exception as e:
        seen += ['raised ' + type(e).__name__]
    out['a scope'].append(seen)

# a date word that is refused, alone and beside (an empty set of) keys; a word of keys that is refused, alone and
# beside such a date word (no key is made, read or printed)
r = cm.access({'category': 'demo.shape', 'command': 'anyword', 'as_at': 'not a day', 'con': False})
out['a refused word alone'] = [r.get('return'), str(r.get('error'))[:300]]
r = cm.access({'category': 'demo.shape', 'command': 'anyword', pr.WORD: {}, 'as_at': 'not a day', 'con': False})
out['a refused word beside keys'] = [r.get('return'), str(r.get('error'))[:300]]
out['after a refused word beside keys'] = [pr.keys() is None, pr.as_at() is None]
r = cm.access({'category': 'demo.shape', 'command': 'anyword', pr.WORD: 'no keys', 'con': False})
out['refused keys alone'] = [r.get('return'), str(r.get('error'))[:300]]
r = cm.access({'category': 'demo.shape', 'command': 'anyword', pr.WORD: 'no keys', 'as_at': 'not a day', 'con': False})
out['two refused words'] = [r.get('return'), str(r.get('error'))[:300]]
out['after two refused words'] = [pr.keys() is None, pr.as_at() is None]
sys.stdout.write('ANSWER ' + json.dumps(out, default = str))
''' % (COMMANDS, TYPED, TYPED, TYPED, TYPED, TYPED, TYPED, TYPED, RUN)

SHOWN = ('got', 'type', 'order', 'today', 'the wrapper got', 'nested any word got', 'nested named got', 'nested errors', 'the thread ran',
         'the thread got', 'the origin holds', 'nested origin got', 'nested origin holds', 'nested wrapped named got', 'nested file is there',
         'nested file holds', 'nested file first', 'nested no command says', 'error',
         'the thread today', 'the thread own word ran', 'the thread own word got', 'the thread own word today',
         'nested own word ran', 'nested own word got', 'nested own word today', 'nested own day got', 'nested own day today',
         'the thread own day got', 'the thread own day today', 'the thread mapping ran', 'the thread mapping order',
         'nested mapping ran', 'nested mapping order', 'nested class ran', 'nested class order', 'the thread class ran',
         'the thread class order')


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.lstrip('\n').encode('utf-8'))


def shown(r):
    return {k: r[k] for k in SHOWN if k in r} if isinstance(r, dict) else r


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each command answered."""
    box = tmp_path_factory.mktemp('date-shapes')
    home = box / 'home'
    home.mkdir()
    pub = box / 'r-pub'
    write(pub / '_cmr.yaml', 'artifact: r-pub,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(pub / 'category' / 'demo.shape' / '_cmeta.yaml', META)
    write(pub / 'category' / 'demo.shape' / 'api' / 'v1.py', CODE)
    env = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
    env.update({'CMETA_HOME': str(home), 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})

    def run(words, cwd = None):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = env,
                           cwd = None if cwd is None else str(cwd), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def answer(*args, cwd = None):
        rc, out = run(['-m', 'cmeta'] + list(args) + ['-j'], cwd)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):])
        except ValueError:
            return rc, {'error': out[-400:]}

    plugged = run(['-m', 'cmeta', 'repo', 'plug', str(pub), '-q'])
    assert plugged[0] == 0, plugged[1][-300:]
    indexed = run(['-m', 'cmeta', '--reindex', '-q'])
    assert indexed[0] == 0, indexed[1][-300:]

    here = box / 'here'                                     # (where a command that keeps a call for a replay writes its file)
    here.mkdir()
    s = {'command line': {}}
    for command in COMMANDS:
        rc, r = answer('demo.shape', command, '--as_at=' + TYPED, cwd = here)
        s['command line'][command] = dict(shown(r), rc = rc)

    s['command line, among other words'] = {}
    for command in ('anyword', 'onedict'):
        rc, r = answer('demo.shape', command, '--first=1', '--as_at=' + TYPED, '--last=2')
        s['command line, among other words'][command] = dict(shown(r), rc = rc)

    rc, r = answer('demo.shape', 'onedict', '--first=1', '--as_at=' + TYPED)
    s['command line, among other words']['onedict, the word last'] = dict(shown(r), rc = rc)

    s['described'] = {}
    for name, command, word in (('a number', 'described', RUN), ('no number', 'described', TYPED), ('one of the values', 'choice', TYPED),
                                ('none of the values', 'choice', '2020-06-22')):
        rc, r = answer('demo.shape', command, '--as_at=' + word)
        s['described'][name] = dict(shown(r), rc = rc)

    rc, out = run(['-m', 'cmeta', 'log', 'test2', '--as_at=' + TYPED])
    # (the command prints its words as JSON: the word is asked among its OWN words - the first level -, not in the
    # origin that its context keeps)
    s['a category that manages the home'] = {'rc': rc, 'prints the word among its own words':
                                             any(l.startswith('  "as_at": "%s"' % TYPED) for l in out.splitlines())}

    rc, out = run(['-m', 'cmeta', 'demo.shape', 'anyword', '--first=1', '--as_at=' + TYPED, '--debug'])
    lines = [l for l in out.splitlines() if 'with parameters' in l]
    # (the words of the command stand in front of its context, which keeps the origin of the call: only they are asked)
    s['the debug log'] = {'rc': rc, 'lines': len(lines), 'show the word': [("'as_at': '%s'" % TYPED) in l.split("'ctx':")[0] for l in lines]}

    again = box / 'again'
    again.mkdir()
    rc, r = answer('demo.shape', 'anyword', '--as_at=' + TYPED, '--repro', cwd = again)
    kept = again / 'cmeta-repro-input.json'
    s['kept for a replay'] = {'rc': rc, 'got': r.get('got'), 'the file is there': kept.is_file(),
                              'the file holds': json.loads(kept.read_text(encoding = 'utf-8')).get('as_at') if kept.is_file() else None}
    rc, r = answer('@' + str(kept), cwd = again)
    s['the replay'] = dict(shown(r), rc = rc)

    script = box / 'call.py'
    write(script, CALL)
    rc, out = run([str(script)], cwd = here)
    assert rc == 0 and 'ANSWER ' in out, out[-900:]
    py = json.loads(out[out.index('ANSWER ') + 7:])
    s['python'] = {k: shown(v) for k, v in py['with the word'].items()}
    s['python, among other words'] = {k: shown(v) for k, v in py['among other words'].items()}
    for name in ('a number', 'a command that raises', 'after it, the date of the run', 'after it, a call without the word', 'kept',
                 'an odd request', 'after the odd request, the date of the run', 'after the odd request, a call without the word', 'no command',
                 'no command, a request of another class', 'a word that raises', 'after a word that raises',
                 'a refused word alone', 'a refused word beside keys', 'after a refused word beside keys', 'refused keys alone',
                 'two refused words', 'after two refused words',
                 'a word whose text raises', 'after a word whose text raises', 'an empty word', 'after an empty word',
                 'a mapping', 'a mapping that cannot say', 'a mapping that cannot be read', 'a scope',
                 'keys that is no method', 'after keys that is no method'):
        s[name] = shown(py[name])
    return s


@WAYS
def test_an_annotation_that_names_nothing_at_run_time_does_not_stop_a_dated_call(story, way):
    for command in ('annotany', 'annotnamed'):
        r = story[way][command]
        assert r.get('got') == TYPED and r.get('today') == RUN and 'error' not in r, (command, r)


@WAYS
def test_nor_does_it_stop_a_command_that_a_dated_call_calls(story, way):
    r = story[way]['callsannot']
    assert r.get('nested errors') == [] and r.get('nested any word got') is None and r.get('nested named got') == RUN, r


@WAYS
def test_behind_functools_wraps_a_wrapper_that_takes_any_word_receives_the_word(story, way):
    r = story[way]['wrapped']
    assert r.get('the wrapper got') == TYPED and r.get('today') == RUN and 'error' not in r, r


@WAYS
def test_behind_functools_wraps_a_command_that_names_the_word_receives_it(story, way):
    r = story[way]['wrappednamed']
    assert r.get('got') == TYPED and r.get('today') == RUN, r


@WAYS
def test_a_command_of_one_dictionary_whose_name_has_no_underscore_receives_the_word(story, way):
    r = story[way]['plain']
    assert r.get('got') == TYPED, r


@pytest.mark.parametrize('way', ['command line, among other words', 'python, among other words'])
def test_the_word_stands_among_the_words_where_its_caller_wrote_it(story, way):
    r = story[way]['anyword']
    assert r.get('order') == ['first', 'as_at', 'last'], r
    r = story[way]['onedict']
    assert [k for k in r.get('order') if k in ('first', 'as_at', 'last', 'ctx')] == ['first', 'as_at', 'last', 'ctx'], r
    # (the context, which the engine adds behind the words of a request, stays behind a word that was the last of them)
    r = story[way]['onedict, the word last']
    assert [k for k in r.get('order') if k in ('first', 'as_at', 'ctx')] == ['first', 'as_at', 'ctx'], r


def test_a_context_that_the_caller_handed_in_before_the_word_stays_before_it(story):
    r = story['python, among other words']['onedict, a context handed in before the word']
    assert [k for k in r.get('order') if k in ('first', 'as_at', 'ctx')] == ['ctx', 'first', 'as_at'], r


def test_a_word_that_is_a_number_arrives_as_a_number(story):
    r = story['a number']
    assert r.get('got') == 20200620 and r.get('type') == 'int' and r.get('today') == RUN, r


def test_on_a_command_line_a_word_that_the_category_describes_is_typed_and_checked(story):
    d = story['described']
    assert d['a number'].get('got') == 20200620 and d['a number'].get('type') == 'int' and d['a number']['rc'] == 0, d['a number']
    assert d['no number']['rc'] != 0 and "Invalid int value '%s' for 'as_at'" % TYPED in str(d['no number'].get('error')), d['no number']
    assert d['one of the values'].get('got') == TYPED and d['one of the values']['rc'] == 0, d['one of the values']
    assert d['none of the values']['rc'] != 0 and "Invalid value '2020-06-22' for 'as_at'" in str(d['none of the values'].get('error')), d['none of the values']


def test_a_category_that_manages_the_home_receives_the_word_of_its_own_call(story):
    assert story['a category that manages the home'] == {'rc': 0, 'prints the word among its own words': True}


def test_the_debug_log_shows_the_words_that_the_command_receives(story):
    d = story['the debug log']
    assert d['rc'] == 0 and d['lines'] >= 1 and all(d['show the word']), d


def test_after_a_command_that_raised_the_next_call_receives_no_word_and_no_date(story):
    assert story['a command that raises'].startswith('raised: a made-up failure'), story['a command that raises']
    r = story['after it, a call without the word']
    assert story['after it, the date of the run'] is None and r.get('got') is None and r.get('order') == [] and r.get('today') != RUN, r


@WAYS
def test_a_thread_that_a_dated_command_starts_receives_no_word(story, way):
    r = story[way]['threadinside']
    assert r.get('got') == TYPED and r.get('the thread ran') is True and r.get('the thread got') is None, r


@WAYS
def test_only_the_outermost_call_reads_a_date_word_a_nested_request_keeps_its_word_as_an_ordinary_word(story, way):
    # (a word of a nested request is never read as a date: one that is no day is not refused, one that is a day
    # arrives as it was written and dates nothing - the date of the run stays the outer call's)
    r = story[way]['callsothers']
    assert r.get('nested own word ran') is True and r.get('nested own word got') == 'whenever', r
    assert r.get('nested own word today') == RUN, r
    assert r.get('nested own day got') == '2019-01-01' and r.get('nested own day today') == RUN, r


@WAYS
def test_in_a_thread_a_word_stays_an_ordinary_word_and_no_date_is_set(story, way):
    # (the date of a run is the main thread's: a thread that a dated command starts has none, and a word of a
    # request made there - a day or not - is an ordinary word)
    r = story[way]['threadinside']
    assert r.get('the thread today') not in (None, RUN), r
    assert r.get('the thread own word ran') is True and r.get('the thread own word got') == 'whenever', r
    assert r.get('the thread own word today') == r.get('the thread today'), r
    assert r.get('the thread own day got') == '2019-01-01' and r.get('the thread own day today') == r.get('the thread today'), r


@WAYS
def test_the_origin_of_the_context_holds_the_word_of_a_dated_call(story, way):
    r = story[way]['origin']
    assert r.get('got') == TYPED and r.get('the origin holds') == TYPED, r


@WAYS
def test_a_command_that_a_dated_call_calls_has_an_origin_and_a_replay_file_without_the_word(story, way):
    r = story[way]['callsothers']
    assert r.get('got') == TYPED and r.get('nested origin got') is None and r.get('nested origin holds') is None, r
    assert r.get('nested file is there') is True and r.get('nested file holds') is None and r.get('nested file first') == 1, r


@WAYS
def test_behind_functools_wraps_a_command_that_names_the_word_gets_the_date_of_the_run_from_a_dated_call(story, way):
    r = story[way]['callsothers']
    assert r.get('nested wrapped named got') == RUN, r


def test_a_request_whose_get_answers_for_a_word_that_it_does_not_hold_is_not_dated(story):
    # (a word of a request is one of its keys: the command receives its own words alone, and runs as of today)
    assert story['an odd request'] == "answered 0, got None, order ['first'], dated False", story['an odd request']
    r = story['after the odd request, a call without the word']
    assert story['after the odd request, the date of the run'] is None and r.get('got') is None and r.get('today') != RUN, r


def test_the_error_of_a_request_without_a_command_shows_the_request_with_its_word(story):
    said = str(story['no command'].get('error'))
    assert '"command" key is missing' in said and "'as_at': '%s'" % TYPED in said and said.index("'first'") < said.index("'as_at'"), said


@WAYS
def test_the_error_of_a_nested_request_without_a_command_shows_no_word(story, way):
    # (the word of the outermost call is no word of a request that its command makes)
    said = story[way]['callsothers'].get('nested no command says')
    assert '"command" key is missing' in said and "'first': 1" in said and 'as_at' not in said, said


def test_the_error_shows_a_request_of_another_class_as_it_is(story):
    said = str(story['no command, a request of another class'].get('error'))
    assert '"command" key is missing in the request OrderedDict(' in said and 'as_at' not in said, said


def test_a_word_that_raises_while_it_is_read_leaves_no_key_and_no_date_behind(story):
    # (the word is read before the keys of the call are set: a call that raises there set nothing)
    assert story['a word that raises'].startswith('raised: made up'), story['a word that raises']
    assert story['after a word that raises'] == [True, True], story['after a word that raises']
    # (a word whose comparison works and whose TEXT raises: the text is asked before the keys are set too)
    assert story['a word whose text raises'].startswith('raised: made up'), story['a word whose text raises']
    assert story['after a word whose text raises'] == [True, True], story['after a word whose text raises']


def test_an_empty_word_arrives_as_it_is_and_no_date_is_set(story):
    r = story['an empty word']
    assert r[:3] == [0, '', ['first', 'as_at']] and r[3] not in (None, RUN), r
    assert story['after an empty word'] is None, story['after an empty word']


def test_a_request_that_is_a_mapping_and_no_dictionary_is_read_as_a_dictionary(story):
    # (the word of the keys never reaches a command as an ordinary word, and no key outlives the call; the date word
    # dates the call as it does in a dictionary; a mapping that names neither runs as a dictionary does. A mapping
    # of the standard library, one of a class of its own, and a class that only has what a dictionary has)
    assert [seen[0] for seen in story['a mapping']] == ['UserDict', 'mapping proxy', 'a mapping of a class of its own',
                                                        'a class with keys() that is no mapping'], story['a mapping']
    for seen in story['a mapping']:
        assert seen[1:4] == [0, ['first'], True], seen
        assert seen[4:8] == [TYPED, ['first', 'as_at', 'last'], RUN, True], seen
        assert seen[8:] == [0, ['first']], seen


def test_a_mapping_that_cannot_say_which_words_it_holds_is_read_as_a_dictionary_too(story):
    assert story['a mapping that cannot say'] == [0, ['first'], True], story['a mapping that cannot say']


def test_a_mapping_that_cannot_be_read_as_a_dictionary_raises_at_the_door_and_leaves_nothing_behind(story):
    # (it does not go on as the object that it is, with the word of the keys among the words of the command)
    seen = story['a mapping that cannot be read']
    assert seen[0] == 'raised: made up: this request cannot be read' and seen[2:] == [True, True], seen


def test_a_request_whose_keys_is_no_method_raises_at_the_door_leaves_nothing_behind_and_the_next_call_runs(story):
    # (it has `keys` and cannot be read as a dictionary: it does not pass the door as the object that it is)
    assert story['keys that is no method'] == ['raised TypeError', None, True, True], story['keys that is no method']
    assert story['after keys that is no method'] == [0, ['first']], story['after keys that is no method']


def test_the_scope_of_a_call_is_read_out_of_a_request_that_is_a_mapping_as_out_of_a_dictionary(story):
    # (a call that names a scope never runs without it: hide_repos, and with it the clearance, the repositories that
    # a call may read or write and the label of what has none are read where the keys and the date word are)
    assert [seen[0] for seen in story['a scope']] == ['dictionary', 'ChainMap', 'UserDict', 'mapping proxy', 'a mapping of a class of its own',
                                                      'a class with keys() that is no mapping'], story['a scope']
    said = story['a scope'][0]
    assert said[5] not in (0, None) and 'unknown clearance "no such clearance"' in said[6], said
    for seen in story['a scope']:
        assert seen[1] not in (0, None) and 'demo.shape' in seen[2] and 'not found' in seen[2], seen
        assert seen[3:5] == [0, ['first']], seen
        assert seen[5:7] == said[5:7] and seen[7:] == [0, ['first']], seen


@WAYS
def test_a_mapping_in_a_nested_call_and_in_a_thread_is_read_as_a_dictionary_too(story, way):
    # (the door is the door of every call - the outermost one, one that a command makes, one of another thread)
    # (for a mapping of the standard library, and for a class that only has what a dictionary has)
    r = story[way]['callsothers']
    assert r.get('nested mapping ran') is True and r.get('nested mapping order') == ['first'], r
    assert r.get('nested class ran') is True and r.get('nested class order') == ['first'], r
    r = story[way]['threadinside']
    assert r.get('the thread mapping ran') is True and r.get('the thread mapping order') == ['first'], r
    assert r.get('the thread class ran') is True and r.get('the thread class order') == ['first'], r


def test_a_word_that_is_refused_beside_keys_leaves_no_key_and_no_date_behind(story):
    # (the refusal of the date word is said after the keys of the call are set: they are put back before it)
    assert story['a refused word alone'][0] > 0 and story['a refused word beside keys'] == story['a refused word alone'], story['a refused word beside keys']
    assert story['after a refused word beside keys'] == [True, True], story['after a refused word beside keys']


def test_where_the_keys_and_the_date_word_are_both_refused_the_keys_are_said_first(story):
    # (as released: the word of the keys is looked at before a date word is refused)
    assert story['refused keys alone'][0] > 0 and story['two refused words'] == story['refused keys alone'], story['two refused words']
    assert story['two refused words'][1] != story['a refused word alone'][1], story['two refused words']
    assert story['after two refused words'] == [True, True], story['after two refused words']


def test_what_is_kept_for_a_replay_holds_the_word_and_the_replay_is_of_the_same_date(story):
    k = story['kept for a replay']
    assert k == {'rc': 0, 'got': TYPED, 'the file is there': True, 'the file holds': TYPED}, k
    r = story['the replay']
    assert r.get('rc') == 0 and r.get('got') == TYPED and r.get('today') == RUN, r


def test_what_the_engine_keeps_of_the_functions_it_asked_is_bounded(story):
    a_max, a_now, b_max, b_now = story['kept']
    assert a_max == 512 and b_max == 512 and 1 <= a_now <= 512 and 1 <= b_now <= 512, story['kept']
