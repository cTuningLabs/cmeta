"""
Unit tests for the wall of a repository in cmeta.utils.files: `is_link`, `stays_in_repo` (the one question every
reader of the engine asks - does this path stay in this repository?), `kind_in_repo`, `listdir_in_repo`,
`ignore_links_out` and the `repo_path` of `load_files`.

A link is a symbolic link everywhere and, on Windows, also a junction (made here with `_winapi.CreateJunction`,
which needs no special right). A symbolic link on Windows needs Developer Mode or an elevated process: the tests
that need one are skipped with that reason where the account may not make it.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import os
import shutil

import pytest

from cmeta.utils import files

DIR_LINKS = ['symlink', 'junction'] if os.name == 'nt' else ['symlink']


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


@pytest.fixture()
def place(tmp_path):
    """<tmp>/repo (a repository with a folder and a file in it) and <tmp>/other (another place)."""
    repo, other = tmp_path / 'repo', tmp_path / 'other'
    (repo / 'cat' / 'art').mkdir(parents=True)
    (repo / 'cat' / 'art' / 'file.yaml').write_text('a: 1\n', encoding='utf-8')
    (other / 'cat' / 'secret').mkdir(parents=True)
    (other / 'cat' / 'secret' / 'file.yaml').write_text('secret: 1\n', encoding='utf-8')
    return repo, other


##########################################################################################
# is_link

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_folder_link_is_a_link_by_its_path_its_stat_and_its_listing(place, kind):
    repo, other = place
    at = repo / 'cat' / 'link'
    dir_link(other / 'cat' / 'secret', at, kind)

    assert files.is_link(str(at))
    assert files.is_link(st=os.lstat(at))

    with os.scandir(repo / 'cat') as listing:
        by_name = {entry.name: files.is_link(entry=entry) for entry in listing}

    assert by_name == {'art': False, 'link': True}


def test_a_file_link_is_a_link_and_a_plain_entry_or_a_missing_one_is_not(place):
    repo, other = place
    at = repo / 'cat' / 'art' / 'link.yaml'
    symlink(other / 'cat' / 'secret' / 'file.yaml', at)

    assert files.is_link(str(at))
    assert not files.is_link(str(repo / 'cat' / 'art' / 'file.yaml'))
    assert not files.is_link(str(repo / 'cat' / 'art'))
    assert not files.is_link(str(repo / 'cat' / 'not-there'))


def test_a_hard_link_is_the_file_itself(place):
    repo, other = place
    at = repo / 'cat' / 'art' / 'hard.yaml'
    try:
        os.link(other / 'cat' / 'secret' / 'file.yaml', at)
    except (OSError, NotImplementedError, AttributeError) as e:
        pytest.skip(f'no hard link here ({e})')

    # (it has no other place to compare: the wall does not cover it, and says so in its notes)
    assert not files.is_link(str(at))
    assert files.stays_in_repo(str(repo), str(at))


##########################################################################################
# stays_in_repo

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_folder_link_that_leaves_the_repository_does_not_stay_and_neither_does_what_lies_behind_it(place, kind):
    repo, other = place
    at = repo / 'cat' / 'link'
    dir_link(other / 'cat' / 'secret', at, kind)

    assert not files.stays_in_repo(str(repo), str(at))
    assert not files.stays_in_repo(str(repo), str(at / 'file.yaml'))            # a folder on the way
    assert not files.stays_in_repo(str(repo), str(at), st=os.lstat(at))

    with os.scandir(repo / 'cat') as listing:
        by_name = {entry.name: files.stays_in_repo(str(repo), entry.path, entry=entry) for entry in listing}

    assert by_name == {'art': True, 'link': False}

    # what was asked about already is not asked again: below the link, the file itself is no link
    assert files.stays_in_repo(str(repo), str(at / 'file.yaml'), below=str(at))


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_folder_link_inside_the_repository_stays(place, kind):
    repo, _ = place
    at = repo / 'cat' / 'twin'
    dir_link(repo / 'cat' / 'art', at, kind)

    assert files.stays_in_repo(str(repo), str(at))
    assert files.stays_in_repo(str(repo), str(at / 'file.yaml'))
    assert files.kind_in_repo(str(repo), str(at)) == 'dir'


def test_a_file_link_stays_inside_and_leaves_outside(place):
    repo, other = place
    inside, outside = repo / 'cat' / 'art' / 'in.yaml', repo / 'cat' / 'art' / 'out.yaml'
    symlink(repo / 'cat' / 'art' / 'file.yaml', inside)
    symlink(other / 'cat' / 'secret' / 'file.yaml', outside)

    assert files.stays_in_repo(str(repo), str(inside))
    assert not files.stays_in_repo(str(repo), str(outside))
    assert files.kind_in_repo(str(repo), str(inside)) == 'file'
    assert files.kind_in_repo(str(repo), str(outside)) == 'out'


def test_a_dangling_link_leaves_when_it_points_outside(place):
    repo, other = place
    at = repo / 'cat' / 'art' / 'gone.yaml'
    symlink(other / 'cat' / 'not-there.yaml', at)

    assert not files.stays_in_repo(str(repo), str(at))
    assert files.kind_in_repo(str(repo), str(at)) == 'out'


def test_plain_entries_missing_entries_and_no_wall_all_stay(place):
    repo, other = place

    assert files.stays_in_repo(str(repo), str(repo))
    assert files.stays_in_repo(str(repo), str(repo / 'cat' / 'art' / 'file.yaml'))
    assert files.stays_in_repo(str(repo), str(repo / 'cat' / 'not-there' / 'file.yaml'))
    assert files.stays_in_repo(None, str(other / 'cat' / 'secret' / 'file.yaml'))     # no wall: the engine's own repository


def test_a_name_that_leaves_the_repository_does_not_stay(place):
    repo, other = place

    assert not files.stays_in_repo(str(repo), str(repo / '..' / 'other' / 'cat'))
    assert not files.stays_in_repo(str(repo), str(other / 'cat' / 'secret'))


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_repository_reached_through_a_link_is_as_it_was(place, tmp_path, kind):
    repo, other = place
    root = tmp_path / 'root-link'
    dir_link(repo, root, kind)                                    # the repository's own folder, registered by this name
    out = repo / 'cat' / 'out'
    dir_link(other / 'cat' / 'secret', out, kind)

    # real places are compared with real places
    assert files.stays_in_repo(str(root), str(root / 'cat' / 'art' / 'file.yaml'))
    assert files.kind_in_repo(str(root), str(root / 'cat' / 'art')) == 'dir'
    assert not files.stays_in_repo(str(root), str(root / 'cat' / 'out'))

    # ... and a link inside it that names the real folder of the repository stays inside
    twin = repo / 'cat' / 'twin'
    dir_link(repo / 'cat' / 'art', twin, kind)
    assert files.stays_in_repo(str(root), str(root / 'cat' / 'twin'))


##########################################################################################
# kind_in_repo, listdir_in_repo, ignore_links_out

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_kind_and_listing_of_a_folder_with_a_link_that_leaves(place, kind):
    repo, other = place
    dir_link(other / 'cat' / 'secret', repo / 'cat' / 'link', kind)

    assert files.kind_in_repo(str(repo), str(repo / 'cat' / 'art')) == 'dir'
    assert files.kind_in_repo(str(repo), str(repo / 'cat' / 'art' / 'file.yaml')) == 'file'
    assert files.kind_in_repo(str(repo), str(repo / 'cat' / 'not-there')) == ''
    assert files.kind_in_repo(str(repo), str(repo / 'cat' / 'link')) == 'out'
    assert files.kind_in_repo(None, str(repo / 'cat' / 'link')) == 'dir'          # no wall: followed, as ever

    with os.scandir(repo / 'cat') as listing:
        kinds = {entry.name: files.kind_in_repo(str(repo), entry.path, entry=entry) for entry in listing}

    assert kinds == {'art': 'dir', 'link': 'out'}

    names, out = files.listdir_in_repo(str(repo), str(repo / 'cat'))
    assert (sorted(names), out) == (['art'], ['link'])

    names, out = files.listdir_in_repo(None, str(repo / 'cat'))
    assert (sorted(names), out) == (['art', 'link'], [])


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_copy_leaves_the_links_that_leave_out_and_keeps_the_rest(place, tmp_path, kind):
    repo, other = place
    dir_link(other / 'cat' / 'secret', repo / 'cat' / 'art' / 'link', kind)
    (repo / 'cat' / 'art' / 'sub').mkdir()
    (repo / 'cat' / 'art' / 'sub' / 'own.txt').write_text('own\n', encoding='utf-8')

    left = []
    target = tmp_path / 'copy'
    shutil.copytree(repo / 'cat' / 'art', target, ignore=files.ignore_links_out(str(repo), left))

    assert sorted(os.listdir(target)) == ['file.yaml', 'sub']
    assert (target / 'sub' / 'own.txt').read_text(encoding='utf-8') == 'own\n'
    assert [os.path.basename(p) for p in left] == ['link']


##########################################################################################
# load_files

def test_load_files_does_not_read_a_link_that_leaves_its_repository_and_says_so(place):
    repo, other = place
    art = repo / 'cat' / 'art'
    symlink(other / 'cat' / 'secret' / 'file.yaml', art / '_desc.yaml')
    symlink(art / 'file.yaml', art / 'inside.yaml')

    r = files.load_files(str(art), ['_desc', '_desc.yaml', 'inside.yaml', 'file.yaml'], repo_path=str(repo))
    assert r['return'] == 0, r
    loaded = r['loaded_files']

    for name in ('_desc', '_desc.yaml'):
        assert 'data' not in loaded[name], loaded[name]
        assert loaded[name]['left_out'] == files.LINK_LEAVES

    assert loaded['inside.yaml']['data'] == {'a': 1}                # a link inside the repository: as before
    assert loaded['file.yaml']['data'] == {'a': 1}

    # without a repository (the engine's own, a caller of before): as before
    r = files.load_files(str(art), ['_desc'])
    assert r['loaded_files']['_desc']['data'] == {'secret': 1}


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_load_files_does_not_read_through_a_folder_link_that_leaves(place, kind):
    repo, other = place
    dir_link(other / 'cat' / 'secret', repo / 'cat' / 'art' / 'sub', kind)
    dir_link(other / 'cat' / 'secret', repo / 'cat' / 'whole', kind)

    r = files.load_files(str(repo / 'cat' / 'art'), ['sub/file.yaml'], repo_path=str(repo))
    assert r['return'] == 0 and 'data' not in r['loaded_files']['sub/file.yaml'], r

    # the folder itself reached through a link (a record of the index older than the folder)
    r = files.load_files(str(repo / 'cat' / 'whole'), ['file.yaml'], repo_path=str(repo))
    assert r['return'] == 0 and r['loaded_files']['file.yaml'].get('left_out') == files.LINK_LEAVES, r
