"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The knowledge browser (cserver.browse) writes nothing into a protected repository. Its editor writes plain files: a
sealed file that a reader with the key opened in the page, changed and saved lay in clear beside its sealed twin -
the whole text that was sealed, on the disk - while every reader went on getting the sealed text, so the edit was
lost without a word. Now every action of the page that writes - save, a new file, a new folder, delete, the tags, a
new artifact, move into it and out of it, rename, delete an artifact - is refused there, whatever the grant and with
the key or without it; a file of a sealed artifact is shown as not editable. Another repository is written as before.

And the engine's load_files gives a sealed file of an artifact to a call that holds the key (it looked for the plain
name on the disk alone and answered a path without data).

Throwaway keys and made-up names only. The story runs once, in a cMeta home of its own under pytest's temporary
folder; every step is a process of its own.

    python -m pytest test_cserver_browse_protected_writes.py -q -p no:cacheprovider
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

# the page asked by this process as a reader who may write everywhere (the host's grant) and whose call holds the
# machine's own keys: every action that writes, on an artifact of the protected repository and of the open one
PROBE = '''
import json, sys
from cmeta import CMeta
from cmeta import protected as pr
cm = CMeta()
pr.home_of(cm)
keys = pr.machine_keys(cm)
URLS = {'url': 'http://127.0.0.1:8004/browse?', 'url_files': 'http://127.0.0.1:8004/browse/', 'url_server': 'http://127.0.0.1:8004/'}
MISC = {'browse_edit': True, 'browse_files': True, 'same_origin': True, 'user': 'a made-up reader'}

def web(**query):
    q = {'category': 'cserver.browse', 'command': 'web', 'con': False, 'urls': dict(URLS), 'query': query, 'misc': dict(MISC),
         'protection_keys': keys}
    r = cm.access(q)
    assert r['return'] == 0, r
    return r['json']

web(native_action = 'reload')
rows = web(native_action = 'search', cats = 'demo.gpu').get('rows', [])
uid = {r['alias']: r['uid'] for r in rows}
out = {'found': sorted(uid), 'keys': len(keys)}
for alias in ('deal-1', 'pub-a'):
    u = uid[alias]
    files = web(native_action = 'files', uid = u)
    one = web(native_action = 'file', uid = u, rel = '_desc.yaml')
    a = {'files': sorted(f['rel'] for f in files.get('files', [])), 'edit': files.get('edit'), 'can_add': files.get('can_add'),
         'text': one.get('text'), 'editable': one.get('editable')}
    a['save'] = web(native_action = 'save', uid = u, rel = '_desc.yaml', text = (one.get('text') or '') + 'added: by the page\\n', stamp = one.get('stamp'))
    a['new'] = web(native_action = 'save', uid = u, rel = 'notes.md', text = 'a note written by the page\\n')
    a['mkdir'] = web(native_action = 'mkdir', uid = u, rel = 'more')
    a['delete'] = web(native_action = 'delete', uid = u, rel = 'text.md')
    a['tags'] = web(native_action = 'tags', uid = u, tags = 'demo,changed')
    a['targets'] = web(native_action = 'move_targets', uid = u)
    a['rename'] = web(native_action = 'rename', uid = u, alias = alias + '-renamed')
    out[alias] = a
out['create'] = web(native_action = 'create', cat = 'demo.gpu', repo = 'r-team', alias = 'made-by-the-page', tags = 'demo')
out['create_open'] = web(native_action = 'create', cat = 'demo.gpu', repo = 'r-open', alias = 'made-by-the-page', tags = 'demo')
out['move_in'] = web(native_action = 'move', uid = uid['pub-b'], repo = 'r-team')
out['move_out'] = web(native_action = 'move', uid = uid['deal-2'], repo = 'r-open')
out['delete_artifact'] = web(native_action = 'delete_artifact', uid = uid['deal-2'])
print('ANSWER ' + json.dumps(out))
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self, auto = False):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        return e

    def run(self, words, **kw):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(**kw), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, **kw):
        return self.run(['-m', 'cmeta'] + list(args), **kw)

    def answer(self, *args, **kw):
        rc, out = self.cx(*(list(args) + ['-j']), **kw)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return rc, json.loads(tail[tail.index('{'):])
        except ValueError:
            return rc, {}


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def tree(root):
    """Every file of a repository's artifacts, as the disk has it (the key file and git's are not of them)."""
    return sorted(str(p.relative_to(root)).replace(os.sep, '/') for p in root.rglob('*')
                  if p.is_file() and not p.name.startswith('_cmr.') and '.git' not in p.parts)


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    box = tmp_path_factory.mktemp('browse-protected-writes')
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

    for repo, root, alias in (('r-open', pub, 'pub-a'), ('r-open', pub, 'pub-b'), ('r-team', team, 'deal-1'), ('r-team', team, 'deal-2')):
        rc, out = home.cx('demo.gpu', 'add', '%s:%s' % (repo, alias), '--tags=demo', '-q')
        assert rc == 0, out
        write(root / 'demo.gpu' / alias / '_desc.yaml', 'about: what %s is about\n' % alias)
        write(root / 'demo.gpu' / alias / 'text.md', '# %s\n' % alias)

    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]
    rc, out = home.cx('protection', 'protect', 'r-team', '--for=t-machine', '-q')
    assert rc == 0, out[-400:]

    s = {'home': home, 'team': team, 'pub': pub, 'team_before': tree(team)}
    s['desc_sealed_before'] = (team / 'demo.gpu' / 'deal-1' / '_desc.yaml.fpk').read_bytes()
    rc, out = home.run(['-c', PROBE])
    assert rc == 0 and 'ANSWER ' in out, out[-2000:]
    s['page'] = json.loads(out.rsplit('ANSWER ', 1)[1].splitlines()[0])
    s['team_after'] = tree(team)
    s['desc_sealed_after'] = (team / 'demo.gpu' / 'deal-1' / '_desc.yaml.fpk').read_bytes()
    s['pub_after'] = tree(pub)
    s['status'] = home.answer('protection', 'status', 'r-team', '--unattended')[1].get('status') or {}

    # load_files: a sealed file of an artifact, with the key and without it; a plain one as ever
    s['load_key'] = home.answer('demo.gpu', 'load', 'r-team:deal-1', '--load_files=_desc', auto = True)
    s['load_key_named'] = home.answer('demo.gpu', 'load', 'r-team:deal-1', '--load_files=text.md', auto = True)
    s['load_none'] = home.answer('demo.gpu', 'load', 'r-team:deal-1', '--load_files=_desc')
    s['load_open'] = home.answer('demo.gpu', 'load', 'r-open:pub-b', '--load_files=_desc')
    return s


def refused(answer):
    return 'protected repository' in str((answer or {}).get('error') or '')


def test_the_reader_with_the_key_sees_the_sealed_artifact_and_reads_its_file(story):
    p = story['page']
    assert p['keys'] == 1 and p['found'] == ['deal-1', 'deal-2', 'pub-a', 'pub-b']
    assert p['deal-1']['text'] == 'about: what deal-1 is about\n'
    assert '_desc.yaml' in p['deal-1']['files'] and 'text.md' in p['deal-1']['files']


def test_a_file_of_a_sealed_artifact_is_not_offered_for_editing(story):
    d = story['page']['deal-1']
    assert d['edit'] is False and d['editable'] is False and d['can_add'] == []
    o = story['page']['pub-a']
    assert o['edit'] is True and o['editable'] is True


@pytest.mark.parametrize('action', ['save', 'new', 'mkdir', 'delete', 'tags', 'targets', 'rename'])
def test_no_action_of_the_page_writes_into_the_protected_repository(story, action):
    assert refused(story['page']['deal-1'][action]), story['page']['deal-1'][action]


@pytest.mark.parametrize('action', ['create', 'move_in', 'move_out', 'delete_artifact'])
def test_no_artifact_is_made_moved_or_deleted_there_by_the_page(story, action):
    assert refused(story['page'][action]), story['page'][action]


def test_the_disk_of_the_protected_repository_is_as_it_was(story):
    assert story['team_after'] == story['team_before']
    assert not [f for f in story['team_after'] if f.endswith(('notes.md', '/_desc.yaml', 'text.md'))]
    assert story['desc_sealed_after'] == story['desc_sealed_before']
    st = story['status']
    assert not st.get('waiting') and not st.get('clear_beside_sealed') and not st.get('meta_waiting')


def test_another_repository_is_written_as_before(story):
    o = story['page']['pub-a']
    assert o['save'].get('saved') == '_desc.yaml' and o['new'].get('created') is True
    assert o['mkdir'].get('made') == 'more' and o['delete'].get('deleted') == 'text.md'
    assert o['tags'].get('changed') is True
    # where it may be moved to: never the protected repository
    assert o['targets'].get('error') is None and 'r-team' not in [r[0] for r in o['targets'].get('repos', [])], o['targets']
    assert o['rename'].get('error') is None, o['rename']
    assert story['page']['create_open'].get('error') is None, story['page']['create_open']
    assert 'demo.gpu/pub-a-renamed/notes.md' in story['pub_after']
    assert 'demo.gpu/made-by-the-page/_cmeta.json' in story['pub_after'] or 'demo.gpu/made-by-the-page/_cmeta.yaml' in story['pub_after']


def test_load_files_gives_a_sealed_file_to_a_call_that_holds_the_key(story):
    rc, r = story['load_key']
    assert rc == 0, r
    got = (r.get('loaded_files') or {}).get('_desc') or {}
    assert got.get('data') == {'about': 'what deal-1 is about'}
    assert str(got.get('path') or '').endswith('_desc.yaml')
    rc, r = story['load_key_named']
    assert rc == 0 and ((r.get('loaded_files') or {}).get('text.md') or {}).get('data') == '# deal-1\n', r


def test_load_files_gives_nothing_of_it_to_a_call_without_the_key(story):
    rc, r = story['load_none']
    assert 'what deal-1 is about' not in json.dumps(r)
    assert not ((r.get('loaded_files') or {}).get('_desc') or {}).get('data')


AGAIN = '''
import importlib.util, os
spec = importlib.util.spec_from_file_location('the_page', os.path.join(os.environ['CMETA_INTERNAL_REPO_PATH'], 'category', 'cserver.browse', 'api', 'v1.py'))
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)
web(native_action = 'reload')
print('ANSWER ' + json.dumps({'keys': len(keys),
                              'guard': [bool(page._protected_refused(None, u)) for u in ('1b2c3d4e5f607182', 'c3d4e5f607182930', '2c3d4e5f60718293')],
                              'create': web(native_action = 'create', cat = 'demo.gpu', repo = 'r-team', alias = 'made-by-the-page-2', tags = 'demo')}))
'''


def test_the_page_writes_nothing_there_when_somebody_changed_the_line_that_names_the_repository(story):
    """A folder is the repository that the home registered it as: the page knows a repository by the UID of an
    index record - the registered one -, whatever the line `artifact:` of its _cmr.yaml says now. (Such a folder is
    locked for every call, so the page does not show it at all; its guard of protected repositories knows it too.)"""
    home, team = story['home'], story['team']
    cmr = team / '_cmr.yaml'
    was = cmr.read_bytes()
    assert was.count(b'r-team,1b2c3d4e5f607182') == 1
    try:
        cmr.write_bytes(was.replace(b'r-team,1b2c3d4e5f607182', b'r-team,c3d4e5f607182930'))      # somebody who writes the folder
        rc, out = home.run(['-c', PROBE.split("web(native_action = 'reload')")[0] + AGAIN])
        assert rc == 0 and 'ANSWER ' in out, out[-2000:]
        a = json.loads(out.rsplit('ANSWER ', 1)[1].splitlines()[0])
        assert a['keys'] == 0 and (a['create'] or {}).get('error'), a
        assert not (team / 'demo.gpu' / 'made-by-the-page-2').exists()
        # the guard: by the UID that the home registered the folder with, by the one its file names; not for another repository
        assert a['guard'] == [True, True, False], a
    finally:
        cmr.write_bytes(was)


def test_load_files_reads_a_plain_file_as_ever(story):
    rc, r = story['load_open']
    assert rc == 0 and ((r.get('loaded_files') or {}).get('_desc') or {}).get('data') == {'about': 'what pub-b is about'}, r
