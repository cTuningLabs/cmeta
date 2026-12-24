"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The knowledge browser (cserver.browse) on a protected repository: what its artifacts connect to is in their sealed
_desc, which the connection index of every viewer never reads. A call that holds the repository's key sees the graph
and an artifact's "connected" lists as they were before the sealing; a call without it sees nothing of the sealed
artifacts - not from the index, and not from the browser's cache of the time the files were clear.

Throwaway keys and made-up names only. The story runs once, in a cMeta home of its own under pytest's temporary
folder; every step is a process of its own.

    python -m pytest test_cserver_browse_protected.py -q -p no:cacheprovider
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
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''

# the browser asked by this process, with the machine's own keys or with none: the graph of everything, the graph
# around one artifact, a search by a word of a sealed _desc, and who connects to each artifact
PROBE = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm) if sys.argv[1] == 'key' else {}
URLS = {'url': 'http://127.0.0.1:8004/browse?', 'url_files': 'http://127.0.0.1:8004/browse/', 'url_server': 'http://127.0.0.1:8004/'}

def web(**query):
    q = {'category': 'cserver.browse', 'command': 'web', 'con': False, 'urls': dict(URLS), 'query': query, 'misc': {}}
    if keys:
        q['protection_keys'] = keys
    r = cm.access(q)
    assert r['return'] == 0, r
    return r['json']

def picture(g):
    names = {n['id']: n['label'] for n in g.get('nodes', [])}
    return {'arts': sorted(n['label'] for n in g.get('nodes', []) if n['kind'] == 'artifact'),
            'edges': sorted([x['k'], names[x['s']], names[x['t']]] for x in g.get('links', []) if x['k'] in ('link', 'uses', 'ai')),
            'error': g.get('error', '')}

web(native_action = 'reload')
out = {'all': picture(web(native_action = 'graph', cats = 'demo.gpu', isolated = '1', categories = '0')),
       'word': sorted(r['alias'] for r in web(native_action = 'search', q = 'zebrafish').get('rows', []))}
rows = web(native_action = 'search', cats = 'demo.gpu').get('rows', [])
uid = {r['alias']: r['uid'] for r in rows}
out['found'] = sorted(uid)
out['around'] = picture(web(native_action = 'graph', focus = uid['pub-a'], depth = '2', categories = '0')) if 'pub-a' in uid else None
out['incoming'] = {}
for alias in sorted(uid):
    d = web(native_action = 'artifact', uid = uid[alias])
    out['incoming'][alias] = sorted((x['alias'], bool(x.get('conn')), bool(x.get('mutual'))) for x in d.get('incoming', []))
print('ANSWER ' + json.dumps(out))
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        return e

    def run(self, words):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args):
        return self.run(['-m', 'cmeta'] + list(args))

    def browser(self, key):
        rc, out = self.run(['-c', PROBE, 'key' if key else 'none'])
        assert rc == 0 and 'ANSWER ' in out, out[-1500:]
        return json.loads(out.rsplit('ANSWER ', 1)[1].splitlines()[0])


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('browse-protected')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    defs, pub, team = box / 'r-defs', box / 'r-open', box / 'r-team'
    write(defs / '_cmr.yaml', 'artifact: r-defs,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(pub / '_cmr.yaml', 'artifact: r-open,2c3d4e5f60718293\ncategory: %s\n' % REPO_CATEGORY)
    write(team / '_cmr.yaml', 'artifact: r-team,1b2c3d4e5f607182\ncategory: %s\n' % REPO_CATEGORY)
    write(defs / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (GPU, CATEGORY_CATEGORY))
    write(defs / 'category' / 'demo.gpu' / 'api' / 'v1.py', CATEGORY_CODE)
    for repo in (defs, pub, team):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0

    for repo, alias in (('r-open', 'pub-a'), ('r-open', 'pub-b'), ('r-team', 'deal-1'), ('r-team', 'deal-2'), ('r-team', 'deal-3')):
        rc, out = home.cx('demo.gpu', 'add', '%s:%s' % (repo, alias), '--tags=demo', '-q')
        assert rc == 0, out

    # deal-1 names pub-a and deal-2, and uses pub-b; the public pub-b names the sealed deal-2; deal-3 names deal-1 in its
    # meta (the layout before the _desc); deal-2 holds a word only its _desc has
    def uid(repo, alias):
        return json.loads((repo / 'demo.gpu' / alias / '_cmeta.json').read_text(encoding = 'utf-8'))['artifact'].split(',')[-1]

    write(team / 'demo.gpu' / 'deal-1' / '_desc.yaml',
          'connections:\n- %s::pub-a\n- %s::deal-2\nuses:\n- demo.gpu: pub-b,%s\n' % (GPU, GPU, uid(pub, 'pub-b')))
    write(team / 'demo.gpu' / 'deal-2' / '_desc.yaml', 'note: a made-up zebrafish\n')
    write(pub / 'demo.gpu' / 'pub-b' / '_desc.yaml', 'connections:\n- %s::deal-2\n' % GPU)
    meta3 = team / 'demo.gpu' / 'deal-3' / '_cmeta.json'
    m = json.loads(meta3.read_text(encoding = 'utf-8'))
    m['connections'] = ['%s::deal-1' % GPU]
    write(meta3, json.dumps(m, indent = 2))
    assert home.cx('--reindex', '-q')[0] == 0
    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]

    s = {'plain': home.browser(False)}
    rc, out = home.cx('protection', 'protect', 'r-team', '--for=t-machine', '-q')
    assert rc == 0, out[-300:]
    s['sealed_desc'] = (team / 'demo.gpu' / 'deal-1' / '_desc.yaml.fpk').is_file() and not (team / 'demo.gpu' / 'deal-1' / '_desc.yaml').exists()
    s['locked'] = home.browser(False)
    s['open'] = home.browser(True)
    s['locked_again'] = home.browser(False)
    return s


def test_the_plain_repository_draws_every_connection(story):
    p = story['plain']
    assert p['found'] == ['deal-1', 'deal-2', 'deal-3', 'pub-a', 'pub-b']
    assert ['link', 'deal-1', 'pub-a'] in p['all']['edges'] and ['uses', 'deal-1', 'pub-b'] in p['all']['edges']
    assert any(e[0] == 'link' and set(e[1:]) == {'deal-1', 'deal-2'} for e in p['all']['edges'])
    assert any(e[0] == 'link' and set(e[1:]) == {'deal-1', 'deal-3'} for e in p['all']['edges'])
    assert any(e[0] == 'link' and set(e[1:]) == {'pub-b', 'deal-2'} for e in p['all']['edges'])
    assert p['word'] == ['deal-2']


def test_the_files_are_sealed(story):
    assert story['sealed_desc']


def test_without_the_key_nothing_of_the_sealed_artifacts_is_drawn(story):
    for mode in ('locked', 'locked_again'):
        g = story[mode]
        assert g['found'] == ['pub-a', 'pub-b'], mode
        assert g['all']['arts'] == ['pub-a', 'pub-b'] and g['all']['edges'] == [], mode
        assert g['around']['arts'] == ['pub-a'] and g['around']['edges'] == [], mode
        assert g['word'] == [], mode
        assert g['incoming'] == {'pub-a': [], 'pub-b': []}, mode


def test_with_the_key_the_graph_is_the_plain_one(story):
    assert story['open']['found'] == story['plain']['found']
    assert story['open']['all'] == story['plain']['all']
    assert story['open']['around'] == story['plain']['around']


def test_with_the_key_the_connected_lists_are_the_plain_ones(story):
    assert story['open']['incoming'] == story['plain']['incoming']
    assert ('deal-1', True, False) in [tuple(x) for x in story['open']['incoming']['pub-a']]


def test_with_the_key_a_word_of_a_sealed_desc_is_found(story):
    assert story['open']['word'] == ['deal-2']
