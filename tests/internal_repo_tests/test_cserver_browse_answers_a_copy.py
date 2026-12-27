"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The knowledge browser (cserver.browse) answers the meta of ONE artifact (its action `artifact`) as the caller's own
copy. The page keeps the metas of its catalogue in memory and - for a call that holds the key of a protected
repository - shows the whole meta that the engine keeps for a sealed file; the label of an artifact is weighed on
those kept dictionaries. A caller in the same process (another page of the server asks this one so) that changed,
in memory, what it was answered changed what the page - and, for a sealed meta, the engine - answered afterwards:
a word, a tag, and the label itself, without a file written. The _desc of the artifact is answered as a copy too:
the page keeps what it read of that file, and reads the connections of an artifact from it.

Throwaway keys and made-up names only. The story runs in a cMeta home of its own under pytest's temporary folder;
the page is asked by one process that runs on, as a server does.

    python -m pytest test_cserver_browse_answers_a_copy.py -q -p no:cacheprovider
"""

import importlib.util
import json
import pathlib


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).parent.parent / 'core_tests' / file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


U = _load('protected_one_uid_helpers_page', 'test_protected_one_uid_two_folders.py')

NAME = 'A made-up labelled one'

# One process, the machine's own keys opened for each call. For a labelled artifact of the protected repository
# (s1) and one of the plain repository (v2): the page of the artifact, what the caller was answered changed in
# memory, the page again - also for a call with a clearance below the label -, and a find of the engine.
PAGE = '''
import json, time
from cmeta import CMeta
from cmeta import protected as pr

cm = CMeta()
URLS = {'url': 'http://127.0.0.1:8004/browse?', 'url_files': 'http://127.0.0.1:8004/browse/', 'url_server': 'http://127.0.0.1:8004/'}
out = {}


def find(alias, **more):
    r = cm.access(dict(more, category = 'demo.person', command = 'find', arg1 = alias, con = False))
    return r.get('artifacts') or []


def page(uid, **more):
    r = cm.access(dict(more, category = 'cserver.browse', command = 'web', con = False, urls = dict(URLS), misc = {},
                       query = {'native_action': 'artifact', 'uid': uid, 'texts': '0'}))
    assert r['return'] == 0, r
    return r['json']


def shown(meta):
    return [meta.get('name'), meta.get('sensitivity'), sorted(meta.get('tags') or []), (meta.get('box') or {}).get('inner'),
            'a word of the caller' in meta]


def described(answer):
    desc = answer.get('desc')
    return None if desc is None else [desc.get('about'), (desc.get('box') or {}).get('inner'), list(desc.get('connections') or []),
                                      'a word of the caller' in desc, len(answer.get('connections') or [])]


for alias in ('s1', 'v2'):
    uid = find(alias)[0]['cmeta_ref_parts']['artifact_uid']
    a = {'below the label, before': ['meta' in page(uid, clearance = 'public'), bool(find(alias, clearance = 'public'))]}
    first = page(uid)
    meta, desc = first['meta'], first.get('desc')
    a['the page'] = shown(meta)
    a['the desc'] = described(first)
    if desc is not None:
        # ... and the _desc that it was answered: a word, a value below the first level, one more connection
        desc['about'] = 'changed in memory'
        desc['box']['inner'] = 'changed below the first level'
        desc['connections'].append('demo.person::s1')
        desc['a word of the caller'] = 'in no file'
    # the caller changes what it was answered - in memory, as a page does that prepares a meta for showing
    meta.pop('sensitivity', None)
    meta['name'] = 'changed in memory'
    meta['tags'].append('added-in-memory')
    meta['box']['inner'] = 'changed below the first level'
    meta['a word of the caller'] = 'in no file'
    second = page(uid)
    again = second['meta']
    a['the page again'] = shown(again)
    a['the page again answers the object of before'] = again is meta
    a['the desc again'] = described(second)
    a['the desc again is the object of before'] = desc is not None and second.get('desc') is desc
    a['below the label, after'] = ['meta' in page(uid, clearance = 'public'), bool(find(alias, clearance = 'public'))]
    a['a find of the holder'] = shown(find(alias)[0]['cmeta'])
    time.sleep(pr.REFRESH + 0.6)                  # (what the engine keeps of its look at the home is looked at again after this long)
    a['a moment later'] = ['meta' in page(uid, clearance = 'public'), bool(find(alias, clearance = 'public')), shown(page(uid)['meta'])]
    out[alias] = a
print('PAGE ' + json.dumps(out))
'''


@U.KINDS
def test_the_page_of_one_artifact_answers_the_callers_own_copy_of_its_meta(tmp_path, strict):
    """A caller in the process of the page changes, IN MEMORY, the meta that the page of one artifact answered it -
    the label taken out, a word, a tag, a value below the first level - and writes nothing. The page then answers
    the artifact as its files say it, a call with a clearance below the label is answered the artifact neither by
    the page nor by a find, and a holder's find answers the label as before: for an artifact of a protected
    repository, whose whole meta the engine keeps for the sealed file, and for one of a plain repository, whose
    meta the page keeps in its catalogue. The same for the _desc of an artifact, which the page keeps as it read
    the file: a word, a value below the first level and a connection changed in memory are in no later answer."""
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    for name in ('r-team:s1', 'r-open:v2'):
        rc, said = holder.cx('demo.person', 'add', name, '--meta.name=' + NAME, '--meta.sensitivity=confidential', '--meta.box.inner=as written',
                             '--tags=real', '-q')
        assert rc == 0, said[-600:]
    # (a _desc of the plain repository's artifact, in clear: a word, a dictionary, one connection)
    U.A.write(folders['r-open'] / 'demo.person' / 'v2' / '_desc.yaml',
              'about: a made-up text\nbox:\n  inner: as written\nconnections:\n- demo.person::v1\n')

    rc, said = holder.run(['-c', PAGE])
    lines = [l for l in said.splitlines() if l.startswith('PAGE ')]
    assert rc == 0 and lines, said[-1500:]
    o = json.loads(lines[-1][5:])
    as_written = [NAME, 'confidential', ['real'], 'as written', False]
    for alias in ('s1', 'v2'):
        a = o[alias]
        assert a['below the label, before'] == [False, False], (alias, a)
        assert a['the page'] == as_written, (alias, a)
        assert a['the page again'] == as_written and a['the page again answers the object of before'] is False, (alias, a)
        assert a['below the label, after'] == [False, False], (alias, a)
        assert a['a find of the holder'] == as_written, (alias, a)
        assert a['a moment later'] == [False, False, as_written], (alias, a)
    # the _desc: the artifact of the protected repository has none; the one of the plain repository is answered as
    # its file says it, with its one connection, also after the caller changed what it was answered
    assert o['s1']['the desc'] is None and o['s1']['the desc again'] is None, o['s1']
    a = o['v2']
    assert a['the desc'] is not None and a['the desc'][:4] == ['a made-up text', 'as written', ['demo.person::v1'], False], a
    assert a['the desc again'] == a['the desc'] and a['the desc again is the object of before'] is False, a
