"""
The wall of a repository on the pages of the engine's server (cserver.browse, and through it the artifact page): a
link is not followed out of the repository it is in.

On a throwaway home with two repositories - `first`, whose content somebody else writes, and `second`,
confidential: a `_desc` of `first` that is a link to a description of `second` is shown as not read and is not
searched; a file or a folder of an artifact that is such a link is not listed (the file itself was never given: the
file browser takes nothing from outside the artifact's folder); and an artifact whose folder became such a link
since the index was built is not an artifact of this server any more - its detail, its files and its editor are
refused. A link that stays inside its repository is as it was.

A link is a symbolic link everywhere and, on Windows, also a junction (`_winapi.CreateJunction`). A symbolic link on
Windows needs Developer Mode or an elevated process: the tests that need one are skipped with that reason where the
account may not make it.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import os

import pytest

import cmeta
from cmeta import CMeta

URLS = {'url': 'http://t/browse/?', 'url_files': 'http://t/browse/', 'url_server': 'http://t/',
        'url_server_js_script': 'http://t/static/js/cmeta_server.js'}
LOCAL = {'client_local': True, 'same_origin': True}
LOG = 'log,487a7639093a4685'
DIR_LINKS = ['symlink', 'junction'] if os.name == 'nt' else ['symlink']

UID_A = 'a1a1a1a1a1a1a1a1'
UID_B = 'b1b1b1b1b1b1b1b1'
UID_C = 'c1c1c1c1c1c1c1c1'
UID_D = 'd1d1d1d1d1d1d1d1'


def symlink(target, at, folder=False):
    try:
        os.symlink(str(target), str(at), target_is_directory=folder)
    except (OSError, NotImplementedError) as e:
        pytest.skip(f'this account may not make a symbolic link here ({e}); on Windows that takes Developer Mode '
                    f'or an elevated process')


def dir_link(target, at, kind):
    if kind == 'junction':
        import _winapi
        _winapi.CreateJunction(str(target), str(at))
    else:
        symlink(target, at, folder=True)


def hand_made(repo, alias, uid, desc=None):
    folder = repo / 'log' / alias
    folder.mkdir(parents=True)
    (folder / '_cmeta.yaml').write_text(f'artifact: {alias},{uid}\ncategory: {LOG}\n', encoding='utf-8')
    if desc is not None:
        (folder / '_desc.yaml').write_text(desc, encoding='utf-8')
    return folder


@pytest.fixture()
def home(tmp_path, monkeypatch):
    """(cm, first, second): the two repositories plugged into a throwaway home, each with an artifact of its own."""
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    root = tmp_path / 'home'
    root.mkdir()
    monkeypatch.setenv('CMETA_HOME', str(root))
    cm = CMeta(home=str(root))

    repos = []
    for name, uid, extra in (('first', '1111111111111111', ''), ('second', '2222222222222222', 'sensitivity: confidential\n')):
        repo = tmp_path / 'extra' / name
        repo.mkdir(parents=True)
        (repo / '_cmr.yaml').write_text(f'artifact: {name},{uid}\ncategory: repo,f4f792ab40c7498f\n{extra}', encoding='utf-8')
        repos.append(repo)

    first, second = repos
    hand_made(first, 'a-own', UID_A, desc='name: zqownword of first\n')
    hand_made(second, 'b-secret', UID_B, desc='name: zqsecretword of second\n')
    (second / 'log' / 'b-secret' / 'body.txt').write_text('ZQBODY\n', encoding='utf-8')

    for repo in repos:
        r = cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(repo), 'con': False})
        assert r['return'] == 0, r

    return cm, first, second


def reindex(cm, name='first'):
    r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': name, 'con': False})
    assert r['return'] == 0, r


def web(cm, **query):
    r = cm.access({'category': 'cserver.browse', 'command': 'web', 'con': False,
                   'urls': dict(URLS), 'query': query, 'misc': dict(LOCAL)})
    assert r['return'] == 0, r
    return r['json']


def found(cm, q):
    out = web(cm, native_action='search', q=q, cats='log')
    assert 'error' not in out, out
    return sorted((r['repo'], r['alias']) for r in out['rows'])


##########################################################################################

def test_a_description_that_is_a_link_out_of_the_repository_is_neither_shown_nor_searched(home):
    cm, first, second = home
    to_other = hand_made(first, 'to-other', UID_C)
    inside = hand_made(first, 'inside', UID_D)
    symlink(second / 'log' / 'b-secret' / '_desc.yaml', to_other / '_desc.yaml')
    symlink(first / 'log' / 'a-own' / '_desc.yaml', inside / '_desc.yaml')
    reindex(cm)

    # the detail: the artifact is there, its description is said to be a link that was not read
    out = web(cm, native_action='artifact', uid=UID_C, texts='0')
    assert out['row']['alias'] == 'to-other' and out['desc_file'] == '_desc.yaml', out
    assert list(out['desc']) == ['_error'] and 'leaves its repository' in out['desc']['_error'], out['desc']
    assert 'zqsecretword' not in str(out)

    # ... one that stays inside the repository is shown as before
    out = web(cm, native_action='artifact', uid=UID_D, texts='0')
    assert out['desc'] == {'name': 'zqownword of first'}, out['desc']

    # the words of a search look into the descriptions: the one of `second` is found in `second` alone
    assert found(cm, 'zqsecretword') == [('second', 'b-secret')]
    assert found(cm, 'zqownword') == [('first', 'a-own'), ('first', 'inside')]


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_file_or_a_folder_of_an_artifact_that_leaves_the_repository_is_not_listed(home, kind):
    cm, first, second = home
    own = first / 'log' / 'a-own'
    (own / 'own.txt').write_text('own\n', encoding='utf-8')
    (own / 'sub').mkdir()
    (own / 'sub' / 'deep.txt').write_text('deep\n', encoding='utf-8')
    dir_link(second / 'log' / 'b-secret', own / 'borrowed', kind)
    dir_link(own / 'sub', own / 'twin', kind)                           # stays inside
    reindex(cm)

    out = web(cm, native_action='files', uid=UID_A)
    rels = sorted(f['rel'] for f in out['files'])

    assert 'own.txt' in rels and 'sub/deep.txt' in rels, out
    assert not any(rel.startswith('borrowed') for rel in rels), rels
    assert 'borrowed' not in out['dirs'] and 'sub' in out['dirs'], out['dirs']
    assert out.get('links_left_out') == 1, out

    # (what lies behind it was never given, and is not now)
    out = web(cm, native_action='file', uid=UID_A, rel='borrowed/body.txt')
    assert 'error' in out and 'ZQBODY' not in str(out), out


def test_a_file_link_out_of_the_repository_is_not_listed_with_the_size_of_what_it_names(home):
    cm, first, second = home
    own = first / 'log' / 'a-own'
    (own / 'own.txt').write_text('own\n', encoding='utf-8')
    symlink(second / 'log' / 'b-secret' / 'body.txt', own / 'borrowed.txt')
    symlink(own / 'own.txt', own / 'twin.txt')                          # stays inside
    reindex(cm)

    out = web(cm, native_action='files', uid=UID_A)
    rels = sorted(f['rel'] for f in out['files'])

    assert 'borrowed.txt' not in rels and 'own.txt' in rels and 'twin.txt' in rels, rels
    assert out.get('links_left_out') == 1 and out['total'] == len(rels), out

    out = web(cm, native_action='file', uid=UID_A, rel='borrowed.txt')
    assert 'error' in out and 'ZQBODY' not in str(out), out


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_an_artifact_whose_folder_became_a_link_out_of_the_repository_is_not_served(home, kind):
    cm, first, second = home
    out = web(cm, native_action='artifact', uid=UID_A, texts='0')
    assert out['row']['alias'] == 'a-own', out                           # the catalogue holds it

    # ... and then its folder is another repository's (a pull, before any index run)
    os.rename(first / 'log' / 'a-own', first / 'a-own.aside')
    dir_link(second / 'log' / 'b-secret', first / 'log' / 'a-own', kind)

    for action, more in (('artifact', {'texts': '0'}), ('files', {}), ('file', {'rel': 'body.txt'}),
                         ('save', {'rel': 'new.txt', 'text': 'x', 'stamp': ''}), ('mkdir', {'rel': 'made'}),
                         ('delete', {'rel': 'body.txt'})):
        out = web(cm, native_action=action, uid=UID_A, **more)
        assert 'error' in out and 'not in the index of this server' in out['error'], (action, out)
        assert 'ZQBODY' not in str(out) and 'zqsecretword' not in str(out), (action, out)

    assert (second / 'log' / 'b-secret' / 'body.txt').read_text(encoding='utf-8') == 'ZQBODY\n'
    assert not (second / 'log' / 'b-secret' / 'new.txt').exists() and not (second / 'log' / 'b-secret' / 'made').exists()


def test_an_artifact_of_the_home_s_own_repository_kept_elsewhere_is_served_as_ever(home, tmp_path):
    """The home's own repository is written by this machine alone and is not walled: an artifact of it whose folder
    was moved to another disk, with a link left in its place, is shown with its description and its files."""
    cm, first, second = home
    own = tmp_path / 'home' / 'repos' / 'local'
    kept = hand_made(own, 'kept-elsewhere', UID_C, desc='name: zqstateword of this machine\n')
    (kept / 'data.txt').write_text('the state\n', encoding='utf-8')
    disk = tmp_path / 'another-disk'
    disk.mkdir()
    os.rename(kept, disk / 'state')
    dir_link(disk / 'state', kept, DIR_LINKS[-1])
    reindex(cm, 'local')

    out = web(cm, native_action='artifact', uid=UID_C, texts='0')
    assert out['row']['alias'] == 'kept-elsewhere' and out['desc'] == {'name': 'zqstateword of this machine'}, out

    out = web(cm, native_action='files', uid=UID_C)
    assert 'data.txt' in [f['rel'] for f in out['files']] and not out.get('links_left_out'), out


def _files_index():
    path = os.path.join(os.path.dirname(os.path.abspath(cmeta.__file__)), 'internal-repo', 'category',
                        'cserver.browse', 'api', 'files_index.py')
    spec = importlib.util.spec_from_file_location('files_index_links_under_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _artifact_with_links(tmp_path, kind):
    """An artifact folder with a folder of its own, a link to it (stays inside) and a link to another place."""
    repo = tmp_path / 'repo'
    artifact = repo / 'log' / 'a'
    (artifact / 'sub').mkdir(parents=True)
    other = tmp_path / 'other'
    other.mkdir()
    dir_link(artifact / 'sub', artifact / 'twin', kind)
    dir_link(other, artifact / 'out', kind)
    return repo, artifact


@pytest.mark.skipif(os.name != 'nt', reason='a junction is a Windows thing')
def test_the_file_index_lists_a_junction_as_it_did_but_not_out_of_its_repository(tmp_path):
    fx = _files_index()
    repo, artifact = _artifact_with_links(tmp_path, 'junction')

    def folders(wall):
        return sorted(fx._list_dir(str(artifact), set(), wall=wall)[1])

    assert folders(str(repo)) == ['sub', 'twin']           # the one that leaves is another place's content
    assert folders(None) == ['out', 'sub', 'twin']         # no wall (the home's own repository): as it was


def test_the_file_index_lists_no_symbolic_link_as_ever(tmp_path):
    fx = _files_index()
    repo, artifact = _artifact_with_links(tmp_path, 'symlink')

    for wall in (str(repo), None):
        assert sorted(fx._list_dir(str(artifact), set(), wall=wall)[1]) == ['sub']
