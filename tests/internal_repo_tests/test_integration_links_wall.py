"""
Integration tests for the wall of a repository: a link is not followed out of the repository it is in.

A repository whose content somebody else writes - a clone that is pulled, a repository people push into - can hold
links. Followed, a folder link to an artifact, a category or the whole tree of another repository made those
artifacts records of the repository that holds the link - with its label, its readers and its scope -, and a meta
file that is a link gave the content of any file that parses back as an artifact's meta or description. Here: the
index (the full `cx --reindex`, `cx repo reindex`, a plug) leaves such an entry out, says so in one `cMeta warning`
line per repository and lists it in `links_left_out` of the answer and in `cx repo links`; a `_desc` that is such a
link is not read (the artifact is shown without its description); a link that stays inside its repository, and a
repository whose own folder is reached through a link, are as they were; and nothing is written or removed through
such a link (update, a `_desc` change, create, delete, copy, plug, a config). An index that an engine from before
this rule wrote is built again, whole, by the first start that finds it - once, also when several processes start
at the same moment.

A link is a symbolic link everywhere and, on Windows, also a junction (`_winapi.CreateJunction`, no special right
needed). A symbolic link on Windows needs Developer Mode or an elevated process: where the account may not make
one, the tests that need it are skipped with that reason.

Each test runs against a fresh <CMETA_HOME> in tmp_path so it does not touch the user's real cMeta state.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import json
import os
import pickle
import subprocess
import sys

import pytest

from cmeta import CMeta
from cmeta.utils import files as engine_files

UID_A = 'a1a1a1a1a1a1a1a1'
UID_A2 = 'a2a2a2a2a2a2a2a2'
UID_B = 'b1b1b1b1b1b1b1b1'
UID_N = 'c1c1c1c1c1c1c1c1'

LOG = 'log,487a7639093a4685'
DIR_LINKS = ['symlink', 'junction'] if os.name == 'nt' else ['symlink']
WARNING = 'cMeta warning: repository "first"'
SUBDIR = 'the folder of its content (the subdir of its descriptor: by its name or through a link)'


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX',
                'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_FAIL_ON_ERROR'):
        monkeypatch.delenv(var, raising=False)
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('CMETA_HOME', str(home))
    return CMeta(home=str(home))


def access(cm, **params):
    params.setdefault('con', False)
    return cm.access(params)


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


def drop_link(at, kind):
    os.rmdir(at) if kind == 'junction' or os.name == 'nt' else os.unlink(at)


def make_repo(tmp_path, name, repo_uid, extra=''):
    repo = tmp_path / 'extra' / name
    repo.mkdir(parents=True)
    (repo / '_cmr.yaml').write_text(f'artifact: {name},{repo_uid}\ncategory: repo,f4f792ab40c7498f\n{extra}', encoding='utf-8')
    return repo


def plug(cm, repo):
    r = access(cm, category='repo', command='plug', arg1=str(repo))
    assert r['return'] == 0, r.get('error')
    return r


def hand_made(repo, alias, uid, desc=None, where='log'):
    """An artifact folder made behind cMeta's back: the index does not know it until a run finds it."""
    folder = repo / where / alias
    folder.mkdir(parents=True)
    (folder / '_cmeta.yaml').write_text(f'artifact: {alias},{uid}\ncategory: {LOG}\n', encoding='utf-8')
    if desc is not None:
        (folder / '_desc.yaml').write_text(desc, encoding='utf-8')
    return folder


@pytest.fixture()
def two(cm, tmp_path):
    """Two plugged repositories: `first` (what somebody else writes) and `second` (confidential), each with an
    artifact of its own; `second` holds what must never become a record of `first`."""
    access(cm, category='repo', command='list')          # the layout and the first index
    first = make_repo(tmp_path, 'first', '1111111111111111')
    second = make_repo(tmp_path, 'second', '2222222222222222', 'sensitivity: confidential\n')
    hand_made(first, 'a-own', UID_A, desc='name: own of first\n')
    hand_made(second, 'b-secret', UID_B, desc='name: ZQDESC of second\n')
    plug(cm, first)
    plug(cm, second)
    return first, second


def full_reindex(cm, **params):
    r = access(cm, reindex=True, **params)
    assert r['return'] == 0, r.get('error')
    return r


def repo_reindex(cm, name, **params):
    r = access(cm, category='repo', command='reindex', arg1=name, **params)
    assert r['return'] == 0, r.get('error')
    return r


def same(path):
    return os.path.normcase(os.path.normpath(str(path)))


def real(path):
    return os.path.normcase(os.path.realpath(str(path)))


def records(tmp_path, category='log'):
    """What the index of a category holds: UID -> (the repository of the record, its folder)."""
    index_file = tmp_path / 'home' / 'index' / (category + '.pkl')
    if not index_file.is_file():
        return {}
    with open(index_file, 'rb') as f:
        data = pickle.load(f)
    return {uid: (record['cmeta_ref_parts'].get('repo_alias'), same(record['path'])) for uid, record in data['uids'].items()}


def left_out(r, repo='first'):
    """The entries an answer lists for a repository: [(what, the link, where it leads)], in the order of the links."""
    for d in r.get('links_left_out') or []:
        if d['repo'] == repo:
            assert d['count'] == len(d['entries'])
            return sorted((e['what'], same(e['path']), real(e['to'])) for e in d['entries'])
    return []


def links(cm, repo=None, **params):
    r = access(cm, category='repo', command='links', arg1=repo, **params)
    assert r['return'] == 0, r.get('error')
    return r


def seen_by_a_reader_of(cm, repo='first'):
    """The aliases a caller finds in the category who reads what is public or general and, above that, one
    repository (`second` is confidential: nothing of it is for this caller)."""
    r = access(cm, category='log', command='find', allow_repos=[repo], clearance='general')
    return sorted(a['cmeta_ref_parts'].get('artifact_alias') for a in r.get('artifacts', [])) if r['return'] == 0 else []


def warning_lines(text, start=WARNING):
    return [line for line in text.splitlines() if line.startswith(start)]


##########################################################################################
# A folder link: an artifact, a category, the whole tree of another repository

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_folder_link_to_an_artifact_of_another_repository_is_no_record_of_this_one(cm, tmp_path, two, capsys, kind):
    first, second = two
    dir_link(second / 'log' / 'b-secret', first / 'log' / 'b-link', kind)
    capsys.readouterr()

    r = repo_reindex(cm, 'first', con=True)
    said = warning_lines(capsys.readouterr().out)

    # The artifact of `second` is a record of `second` alone (`first` comes first in repos.json: followed, the
    # link made it a record of `first`, and the copy in `second` the one left out)
    assert records(tmp_path) == {UID_A: ('first', same(first / 'log' / 'a-own')),
                                 UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert seen_by_a_reader_of(cm) == ['a-own']
    assert access(cm, category='log', command='find', arg1='first:b-link')['return'] == 16
    assert access(cm, category='log', command='find', arg1='first:b-secret')['return'] == 16

    # ... and it is said: one line for the repository, the entry in the answer and in "cx repo links"
    assert left_out(r) == [('the folder of an artifact', same(first / 'log' / 'b-link'), real(second / 'log' / 'b-secret'))]
    assert len(said) == 1 and '1 entry left out' in said[0] and 'cx repo links first' in said[0], said
    assert left_out(links(cm, 'first')) == left_out(r)
    assert left_out(links(cm)) == left_out(r)
    assert links(cm, 'second')['links_left_out'] == []

    # The full reindex: the same index, the same line, once
    capsys.readouterr()
    r = full_reindex(cm, con=True)
    said = warning_lines(capsys.readouterr().out)

    assert records(tmp_path)[UID_B] == ('second', same(second / 'log' / 'b-secret'))
    assert left_out(r) == left_out(links(cm, 'first')) and len(left_out(r)) == 1
    assert len(said) == 1, said
    assert seen_by_a_reader_of(cm) == ['a-own']


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_folder_link_to_a_category_of_another_repository_brings_none_of_its_artifacts(cm, tmp_path, two, capsys, kind):
    first, second = two
    # The folder of the logs of a third repository is a link to the one of `second`
    third = make_repo(tmp_path, 'third', '3333333333333333')
    plug(cm, third)
    dir_link(second / 'log', third / 'log', kind)
    capsys.readouterr()

    r = full_reindex(cm, con=True)
    out = capsys.readouterr().out

    assert records(tmp_path) == {UID_A: ('first', same(first / 'log' / 'a-own')),
                                 UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert left_out(r, 'third') == [('the folder of the artifacts of a category', same(third / 'log'), real(second / 'log'))]
    assert warning_lines(out) == [] and len(warning_lines(out, 'cMeta warning: repository "third"')) == 1, out
    assert access(cm, category='log', command='find', hide_repos=['first', 'second']).get('artifacts', []) == []
    assert access(cm, category='log', command='find', arg1='third:b-secret')['return'] == 16


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_the_whole_tree_of_another_repository_as_the_content_of_this_one(cm, tmp_path, two, capsys, kind):
    first, second = two
    # What a pull brings: the descriptor of `first` names a folder of its content, and that folder is a link
    (first / '_cmr.yaml').write_text('artifact: first,1111111111111111\ncategory: repo,f4f792ab40c7498f\nsubdir: content\n', encoding='utf-8')
    dir_link(second, first / 'content', kind)
    capsys.readouterr()

    r = repo_reindex(cm, 'first', con=True)
    said = warning_lines(capsys.readouterr().out)

    assert records(tmp_path) == {UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert seen_by_a_reader_of(cm) == []
    assert [e[0] for e in left_out(r)] == [SUBDIR]
    assert len(said) == 1, said

    # the repository itself stays listed, and nothing is created through that folder
    assert access(cm, category='repo', command='find', arg1='first')['return'] == 0
    r = access(cm, category='log', command='create', arg1='first:new-one')
    assert r['return'] > 0 and 'leaves its repository' in r['error'], r
    assert not (second / 'log' / 'new-one').exists()


def test_a_subdir_that_names_a_folder_outside_the_repository_needs_no_link(cm, tmp_path, two, capsys):
    first, second = two
    (first / '_cmr.yaml').write_text('artifact: first,1111111111111111\ncategory: repo,f4f792ab40c7498f\nsubdir: ../second\n', encoding='utf-8')
    capsys.readouterr()

    r = repo_reindex(cm, 'first', con=True)
    said = warning_lines(capsys.readouterr().out)

    assert records(tmp_path) == {UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert seen_by_a_reader_of(cm) == []
    assert [e[0] for e in left_out(r)] == [SUBDIR] and len(said) == 1, (r.get('links_left_out'), said)

    # ... and a folder with such a descriptor is not plugged at all
    fourth = make_repo(tmp_path, 'fourth', '4444444444444444', 'subdir: ../second\n')
    r = access(cm, category='repo', command='plug', arg1=str(fourth))
    assert r['return'] > 0 and 'subdir' in r['error'], r


##########################################################################################
# A link that stays inside its repository, and a repository reached through a link: as before

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_links_inside_a_repository_are_followed_as_before(cm, tmp_path, two, capsys, kind):
    first, second = two
    # an artifact whose folder lies elsewhere in the repository, and a whole category kept elsewhere in it
    kept = hand_made(first, 'x-real', UID_A2, where='_kept')
    dir_link(kept, first / 'log' / 'x', kind)
    third = make_repo(tmp_path, 'third', '3333333333333333')
    hand_made(third, 't-own', UID_N, where=os.path.join('_store', 'log'))
    dir_link(third / '_store' / 'log', third / 'log', kind)
    plug(cm, third)
    capsys.readouterr()

    r = full_reindex(cm, con=True)
    out = capsys.readouterr().out

    assert records(tmp_path) == {UID_A: ('first', same(first / 'log' / 'a-own')),
                                 UID_A2: ('first', same(first / 'log' / 'x')),
                                 UID_B: ('second', same(second / 'log' / 'b-secret')),
                                 UID_N: ('third', same(third / 'log' / 't-own'))}
    assert r.get('links_left_out', []) == [] and 'left out' not in out, (r.get('links_left_out'), out)
    assert links(cm)['links_left_out'] == []


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_repository_whose_own_folder_is_reached_through_a_link_is_as_it_was(cm, tmp_path, capsys, kind):
    access(cm, category='repo', command='list')
    place = make_repo(tmp_path, 'place', '5555555555555555')
    hand_made(place, 'p-own', UID_A, desc='name: own\n')
    other = make_repo(tmp_path, 'other', '6666666666666666')
    hand_made(other, 'o-own', UID_B)
    by_link = tmp_path / 'extra' / 'place-by-link'
    dir_link(place, by_link, kind)
    plug(cm, by_link)                                   # registered by the name of the link
    plug(cm, other)
    dir_link(other / 'log' / 'o-own', place / 'log' / 'o-link', kind)
    capsys.readouterr()

    r = repo_reindex(cm, 'place', con=True)
    said = warning_lines(capsys.readouterr().out, 'cMeta warning: repository "place"')

    # its own artifacts are indexed, by the registered name of the folder; the link that leaves it is left out
    assert records(tmp_path) == {UID_A: ('place', same(by_link / 'log' / 'p-own')),
                                 UID_B: ('other', same(other / 'log' / 'o-own'))}
    assert [e[0] for e in left_out(r, 'place')] == ['the folder of an artifact'] and len(said) == 1

    r = access(cm, category='log', command='read', arg1='place:p-own', load_files=['_desc'])
    assert r['return'] == 0 and r['loaded_files']['_desc']['data'] == {'name': 'own'}, r


##########################################################################################
# A meta file that is a link

def test_a_description_that_is_a_link_out_of_the_repository_is_not_read(cm, tmp_path, two):
    first, second = two
    state = tmp_path / 'state' / 'settings.yaml'
    state.parent.mkdir()
    state.write_text('password: ZQSECRETWORD\n', encoding='utf-8')
    to_other = hand_made(first, 'to-other', 'd1d1d1d1d1d1d1d1')
    to_file = hand_made(first, 'to-file', 'd2d2d2d2d2d2d2d2')
    inside = hand_made(first, 'inside', 'd3d3d3d3d3d3d3d3')
    symlink(second / 'log' / 'b-secret' / '_desc.yaml', to_other / '_desc.yaml')
    symlink(state, to_file / '_desc.yaml')
    symlink(first / 'log' / 'a-own' / '_desc.yaml', inside / '_desc.yaml')

    r = repo_reindex(cm, 'first')

    # The artifacts themselves are records of `first` (their meta is their own) - shown without a description
    assert seen_by_a_reader_of(cm) == ['a-own', 'inside', 'to-file', 'to-other']
    assert r['links_left_out'] == []

    for alias in ('to-other', 'to-file'):
        for name in ('_desc', '_desc.yaml'):
            r = access(cm, category='log', command='read', arg1='first:' + alias, load_files=[name])
            assert r['return'] == 0, r
            assert 'data' not in r['loaded_files'][name] and 'leaves its repository' in r['loaded_files'][name]['left_out'], r

        r = access(cm, category='log', command='find', arg1='first:' + alias, load_files=['_desc'])
        assert r['return'] == 0 and 'data' not in r['artifacts'][0]['loaded_files']['_desc'], r

    # ... and a description that is a link inside the repository is read as before
    r = access(cm, category='log', command='read', arg1='first:inside', load_files=['_desc'])
    assert r['loaded_files']['_desc']['data'] == {'name': 'own of first'}, r

    # A change of the description is not written through the link either
    r = access(cm, category='log', command='update', arg1='first:to-other', desc={'note': 'mine'})
    assert r['return'] > 0 and 'leaves its repository' in r['error'], r
    assert (second / 'log' / 'b-secret' / '_desc.yaml').read_text(encoding='utf-8') == 'name: ZQDESC of second\n'
    assert state.read_text(encoding='utf-8') == 'password: ZQSECRETWORD\n'


def test_a_meta_file_that_is_a_link_out_of_the_repository_makes_no_artifact(cm, tmp_path, two, capsys):
    first, second = two
    (first / 'log' / 'm-out').mkdir()
    symlink(second / 'log' / 'b-secret' / '_cmeta.yaml', first / 'log' / 'm-out' / '_cmeta.yaml')
    (first / '_kept').mkdir()
    (first / '_kept' / 'meta-of-m.yaml').write_text(f'artifact: m-in,{UID_A2}\ncategory: {LOG}\n', encoding='utf-8')
    (first / 'log' / 'm-in').mkdir()
    symlink(first / '_kept' / 'meta-of-m.yaml', first / 'log' / 'm-in' / '_cmeta.yaml')
    capsys.readouterr()

    r = repo_reindex(cm, 'first', con=True)
    said = warning_lines(capsys.readouterr().out)

    assert records(tmp_path) == {UID_A: ('first', same(first / 'log' / 'a-own')),
                                 UID_A2: ('first', same(first / 'log' / 'm-in')),            # inside: as before
                                 UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert left_out(r) == [('the meta file of an artifact', same(first / 'log' / 'm-out' / '_cmeta.yaml'),
                            real(second / 'log' / 'b-secret' / '_cmeta.yaml'))]
    assert len(said) == 1, said
    assert seen_by_a_reader_of(cm) == ['a-own', 'm-in']

    # by its folder too ("cx log reindex <path>", a path on the command line): no artifact
    r = access(cm, category='log', command='reindex', arg1=str(first / 'log' / 'm-out'))
    assert r['return'] > 0, r
    assert records(tmp_path)[UID_B] == ('second', same(second / 'log' / 'b-secret'))


##########################################################################################
# The incremental index: a link appears, and goes

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_the_index_follows_a_link_that_appears_and_one_that_goes(cm, tmp_path, two, capsys, kind):
    first, second = two
    assert links(cm)['links_left_out'] == []

    # It appears (a pull): the next run over the repository leaves it out and says so
    dir_link(second / 'log' / 'b-secret', first / 'log' / 'b-link', kind)
    capsys.readouterr()
    r = repo_reindex(cm, 'first', con=True)
    assert len(warning_lines(capsys.readouterr().out)) == 1
    assert len(left_out(r)) == 1 and left_out(links(cm, 'first')) == left_out(r)

    # A run over another repository neither says it again nor forgets it
    capsys.readouterr()
    r = repo_reindex(cm, 'second', con=True)
    assert warning_lines(capsys.readouterr().out) == [] and r['links_left_out'] == []
    assert len(left_out(links(cm, 'first'))) == 1

    # In the place of an artifact that was indexed: its record goes with it
    os.rename(first / 'log' / 'a-own', first / 'a-own.aside')
    dir_link(second / 'log' / 'b-secret', first / 'log' / 'a-own', kind)
    r = repo_reindex(cm, 'first')
    assert [e[1] for e in left_out(r)] == [same(first / 'log' / 'a-own'), same(first / 'log' / 'b-link')]
    assert records(tmp_path) == {UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert seen_by_a_reader_of(cm) == []

    # It goes: the artifact is back, nothing is left out, nothing is said
    for name in ('a-own', 'b-link'):
        drop_link(first / 'log' / name, kind)
    os.rename(first / 'a-own.aside', first / 'log' / 'a-own')
    capsys.readouterr()
    r = repo_reindex(cm, 'first', con=True)

    assert warning_lines(capsys.readouterr().out) == [] and r['links_left_out'] == []
    assert links(cm)['links_left_out'] == []
    assert records(tmp_path) == {UID_A: ('first', same(first / 'log' / 'a-own')),
                                 UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert (second / 'log' / 'b-secret' / '_cmeta.yaml').is_file()


def test_a_reader_under_a_scope_sees_the_links_of_its_repositories_without_where_they_lead(cm, tmp_path, two):
    first, second = two
    dir_link(second / 'log' / 'b-secret', first / 'log' / 'b-link', DIR_LINKS[-1])
    repo_reindex(cm, 'first')

    r = links(cm, allow_repos=['first'], clearance='general')
    assert [d['repo'] for d in r['links_left_out']] == ['first']
    assert all('to' not in e for d in r['links_left_out'] for e in d['entries'])

    # ... and nothing of a repository its scope hides
    r = links(cm, hide_repos=['first'])
    assert r['links_left_out'] == []


##########################################################################################
# A nested repository

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_nested_repository_is_walled_by_its_own_folder(cm, tmp_path, two, capsys, kind):
    first, second = two
    inner = first / '_nested' / 'inner'
    inner.mkdir(parents=True)
    (inner / '_cmr.yaml').write_text('artifact: inner,7777777777777777\ncategory: repo,f4f792ab40c7498f\n', encoding='utf-8')
    hand_made(inner, 'n-own', UID_N, desc='name: own of inner\n')
    plug(cm, inner)
    # out of the nested repository, into the one around it: another repository's artifact
    dir_link(first / 'log' / 'a-own', inner / 'log' / 'a-link', kind)
    capsys.readouterr()

    r = repo_reindex(cm, 'inner', con=True)
    said = warning_lines(capsys.readouterr().out, 'cMeta warning: repository "inner"')

    assert records(tmp_path) == {UID_A: ('first', same(first / 'log' / 'a-own')),
                                 UID_B: ('second', same(second / 'log' / 'b-secret')),
                                 UID_N: ('inner', same(inner / 'log' / 'n-own'))}
    assert left_out(r, 'inner') == [('the folder of an artifact', same(inner / 'log' / 'a-link'), real(first / 'log' / 'a-own'))]
    assert len(said) == 1, said

    r = access(cm, category='log', command='find', hide_repos=['first', 'second'])
    assert sorted(a['cmeta_ref_parts'].get('artifact_alias') for a in r.get('artifacts', [])) == ['n-own']


##########################################################################################
# Nothing is written or removed through a link that leaves

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_nothing_is_created_changed_or_deleted_through_a_category_folder_that_became_a_link(cm, tmp_path, two, kind):
    first, second = two
    # The folder of the logs of `first` is replaced by a link to the one of `second` - the index still holds a-own
    os.rename(first / 'log', first / 'log.aside')
    dir_link(second / 'log', first / 'log', kind)

    r = access(cm, category='log', command='create', arg1='first:made-through-the-link')
    assert r['return'] > 0 and 'leaves its repository' in r['error'], r
    assert not (second / 'log' / 'made-through-the-link').exists()

    # ... and a record of `first` that names a folder of that name in `second` changes and removes nothing there
    hand_made(second, 'a-own', UID_A2)
    r = access(cm, category='log', command='update', arg1=f'first:a-own,{UID_A}', meta={'x': 1})
    assert r['return'] > 0 and 'leaves its repository' in r['error'], r
    assert 'x:' not in (second / 'log' / 'a-own' / '_cmeta.yaml').read_text(encoding='utf-8')

    r = access(cm, category='log', command='move', arg1=f'first:a-own,{UID_A}', arg2='first:renamed')
    assert r['return'] > 0 and 'leaves its repository' in r['error'], r
    assert (second / 'log' / 'a-own').is_dir() and not (second / 'log' / 'renamed').exists()

    r = access(cm, category='log', command='delete', arg1=f'first:a-own,{UID_A}', force=True)
    assert r['return'] > 0 and 'leaves its repository' in r['error'], r
    assert (second / 'log' / 'a-own' / '_cmeta.yaml').is_file()


def test_an_update_is_not_written_through_a_meta_file_that_became_a_link(cm, tmp_path, two):
    first, second = two
    target = second / 'log' / 'b-secret' / '_cmeta.yaml'
    before = target.read_text(encoding='utf-8')
    os.remove(first / 'log' / 'a-own' / '_cmeta.yaml')
    symlink(target, first / 'log' / 'a-own' / '_cmeta.yaml')

    r = access(cm, category='log', command='update', arg1=f'first:a-own,{UID_A}', meta={'x': 1})

    assert r['return'] > 0 and 'leaves its repository' in r['error'], r
    assert target.read_text(encoding='utf-8') == before


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_copy_does_not_turn_a_link_that_leaves_into_files_of_the_copy(cm, tmp_path, two, capsys, kind):
    first, second = two
    dir_link(second / 'log' / 'b-secret', first / 'log' / 'a-own' / 'borrowed', kind)
    (first / 'log' / 'a-own' / 'own.txt').write_text('own\n', encoding='utf-8')
    capsys.readouterr()

    r = access(cm, category='log', command='copy', arg1=f'first:a-own,{UID_A}', arg2='first:a-copy', con=True)
    out = capsys.readouterr().out

    assert r['return'] == 0, r
    copy = first / 'log' / 'a-copy'
    assert (copy / 'own.txt').read_text(encoding='utf-8') == 'own\n'
    assert not (copy / 'borrowed').exists()
    assert [same(p) for p in r.get('links_left_out', [])] == [same(first / 'log' / 'a-own' / 'borrowed')]
    assert 'cMeta warning' in out and 'borrowed' in out, out


def test_a_descriptor_that_is_a_link_is_neither_read_nor_written_through(cm, tmp_path, two, capsys):
    first, second = two
    target = second / '_cmr.yaml'
    before = target.read_text(encoding='utf-8')

    # A folder to plug whose descriptor is a link to the one of `second`: refused, nothing written
    fifth = tmp_path / 'extra' / 'fifth'
    fifth.mkdir()
    symlink(target, fifth / '_cmr.yaml')
    r = access(cm, category='repo', command='plug', arg1=str(fifth))
    assert r['return'] > 0 and 'link' in r['error'], r
    assert target.read_text(encoding='utf-8') == before

    # The descriptor of a registered repository becomes such a link (a pull): the repository cannot be reached,
    # is said so, and takes neither the name nor the label of the other
    os.remove(first / '_cmr.yaml')
    symlink(target, first / '_cmr.yaml')
    capsys.readouterr()
    r = full_reindex(cm, con=True)
    out = capsys.readouterr().out

    assert 'is a link that leaves the repository' in out, out
    assert records(tmp_path) == {UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert any(d.get('unreachable') and same(d['repo_path']) == same(first) for d in r.get('links_left_out', [])), r.get('links_left_out')
    assert target.read_text(encoding='utf-8') == before


def test_a_config_is_neither_read_nor_written_through_a_link(cm, tmp_path, two):
    first, second = two
    state = tmp_path / 'state' / 'site.json'
    state.parent.mkdir()
    state.write_text('{"secret": "ZQSECRETWORD"}', encoding='utf-8')
    r = access(cm, category='config', command='set', arg1='first:probe', meta={'a': 1})
    assert r['return'] == 0, r
    folder = access(cm, category='config', command='find', arg1='first:probe')['artifacts'][0]['path']
    os.remove(os.path.join(folder, 'data.json'))
    symlink(state, os.path.join(folder, 'data.json'))

    r = access(cm, category='config', command='get', arg1='first:probe')
    assert r['return'] == 0 and r['config_cmeta'] == {}, r

    r = access(cm, category='config', command='set', arg1='first:probe', meta={'b': 2})
    assert r['return'] > 0 and 'leaves its repository' in r['error'], r
    assert state.read_text(encoding='utf-8') == '{"secret": "ZQSECRETWORD"}'


##########################################################################################
# The home's own repository is not walled

@pytest.mark.parametrize('kind', DIR_LINKS)
def test_an_artifact_of_the_home_s_own_repository_kept_elsewhere_through_a_link_stays_an_artifact(cm, tmp_path, capsys, kind):
    """What a machine does with a state or a cache of its own: the folder is moved to another disk and a link is
    left in its place. The home's own repository is written by this machine alone - nobody pulls it or pushes into
    it - and is not walled: the artifact is indexed, read and written as ever, and nothing is said."""
    access(cm, category='repo', command='list')          # the layout and the first index
    own = tmp_path / 'home' / 'repos' / 'local'
    kept = hand_made(own, 'kept-elsewhere', UID_N, desc='name: the state of this machine\n')
    (kept / 'data.txt').write_text('the state\n', encoding='utf-8')
    disk = tmp_path / 'another-disk'
    disk.mkdir()
    os.rename(kept, disk / 'state')
    dir_link(disk / 'state', kept, kind)
    capsys.readouterr()

    r = repo_reindex(cm, 'local', con=True)
    out = capsys.readouterr().out
    assert r['links_left_out'] == [] and 'cMeta warning' not in out, (r, out)

    for again in (False, True):
        if again:
            assert left_out(full_reindex(cm), 'local') == []

        assert records(tmp_path)[UID_N] == ('local', same(kept))
        r = access(cm, category='log', command='read', arg1='local:kept-elsewhere', load_files=['_desc', 'data.txt'])
        assert r['return'] == 0, r
        assert r['loaded_files']['_desc']['data'] == {'name': 'the state of this machine'}, r
        assert 'left_out' not in r['loaded_files']['data.txt'] and 'the state' in str(r['loaded_files']['data.txt']), r

    assert links(cm)['links_left_out'] == []

    # the reindex of the artifact itself and a change of it go through the link, as ever
    r = access(cm, category='log', command='reindex', arg1='local:kept-elsewhere')
    assert r['return'] == 0, r
    r = access(cm, category='log', command='update', arg1='local:kept-elsewhere', desc={'note': 'mine'})
    assert r['return'] == 0, r
    assert 'mine' in (disk / 'state' / '_desc.yaml').read_text(encoding='utf-8')


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_a_move_into_the_home_s_own_repository_does_not_carry_a_link_that_leaves(cm, tmp_path, two, kind):
    """A move carries a folder as it is, its links too, and in the home's own repository a link is followed. An
    artifact that holds a link leaving the repository it comes from is not moved there (a copy leaves the link
    out); between two walled repositories it moves as ever, and the link is followed in neither."""
    first, second = two
    own = first / 'log' / 'a-own'
    (own / 'sub').mkdir()
    (own / 'own.txt').write_text('own\n', encoding='utf-8')
    dir_link(second / 'log' / 'b-secret', own / 'sub' / 'borrowed', kind)
    in_local = tmp_path / 'home' / 'repos' / 'local' / 'log'

    r = access(cm, category='log', command='move', arg1=f'first:a-own,{UID_A}', arg2='local:a-own')

    assert r['return'] > 0 and 'leaves its repository' in r['error'] and 'borrowed' in r['error'], r
    assert [same(p) for p in r['links_left_out']] == [same(own / 'sub' / 'borrowed')]
    assert (own / 'own.txt').is_file() and not (in_local / 'a-own').exists()
    assert records(tmp_path)[UID_A] == ('first', same(own))

    # a copy leaves the link out, and says so
    r = access(cm, category='log', command='copy', arg1=f'first:a-own,{UID_A}', arg2='local:a-copy')
    assert r['return'] == 0, r
    assert (in_local / 'a-copy' / 'own.txt').is_file() and not (in_local / 'a-copy' / 'sub' / 'borrowed').exists()
    assert [same(p) for p in r['links_left_out']] == [same(own / 'sub' / 'borrowed')]

    # to another walled repository it moves as ever: the link goes with it, and is followed in neither
    third = make_repo(tmp_path, 'third', '3333333333333333')
    plug(cm, third)
    r = access(cm, category='log', command='move', arg1=f'first:a-own,{UID_A}', arg2='third:a-own')
    assert r['return'] == 0, r
    moved = third / 'log' / 'a-own'
    assert engine_files.is_link(str(moved / 'sub' / 'borrowed'))
    assert not engine_files.stays_in_repo(str(third), str(moved / 'sub' / 'borrowed' / '_desc.yaml'))

    # ... and without the link it moves into the home's own repository too
    drop_link(moved / 'sub' / 'borrowed', kind)
    r = access(cm, category='log', command='move', arg1=f'third:a-own,{UID_A}', arg2='local:a-own')
    assert r['return'] == 0, r
    assert (in_local / 'a-own' / 'own.txt').is_file() and not moved.exists()


##########################################################################################
# An index that an engine from before the wall wrote

def index_file(tmp_path, name):
    return tmp_path / 'home' / 'index' / (name + '.pkl')


def mark_of_the_wall(tmp_path):
    with open(index_file(tmp_path, 'repo'), 'rb') as f:
        return pickle.load(f).get('links_wall')


def indexed_as_before_the_wall(tmp_path, monkeypatch):
    """The index of the home as an engine from before the wall writes it: every link is followed, and the index
    of the repositories carries no mark of the wall."""
    with monkeypatch.context() as m:
        m.setattr(engine_files, 'kind_in_repo',
                  lambda repo_path, path, entry=None: 'dir' if os.path.isdir(path) else 'file' if os.path.isfile(path) else '')
        m.setattr(engine_files, 'listdir_in_repo', lambda repo_path, path: (os.listdir(path), []))
        m.setattr(engine_files, 'stays_in_repo', lambda *args, **kwargs: True)
        full_reindex(CMeta(home=str(tmp_path / 'home')))

    name = index_file(tmp_path, 'repo')
    with open(name, 'rb') as f:
        data = pickle.load(f)
    assert data.pop('links_wall') == 1
    with open(name, 'wb') as f:
        pickle.dump(data, f, protocol=4)


@pytest.mark.parametrize('kind', DIR_LINKS)
def test_an_index_from_before_the_wall_is_built_again_by_the_first_start_once(cm, tmp_path, two, capsys, monkeypatch, kind):
    first, second = two
    assert mark_of_the_wall(tmp_path) == 1                                 # every index of this engine carries it
    dir_link(second / 'log' / 'b-secret', first / 'log' / 'b-link', kind)
    indexed_as_before_the_wall(tmp_path, monkeypatch)

    # the engine from before made the confidential artifact a record of `first` (the first repository of two)
    assert records(tmp_path)[UID_B] == ('first', same(first / 'log' / 'b-link'))
    assert mark_of_the_wall(tmp_path) is None

    # the first start of this engine: said, built again, and the record is the one of `second` alone
    capsys.readouterr()
    r = access(CMeta(home=str(tmp_path / 'home')), category='log', command='find', arg1='b-secret', con=True)
    out = capsys.readouterr().out

    assert r['return'] == 0 and [same(a['path']) for a in r['artifacts']] == [same(second / 'log' / 'b-secret')], r
    assert 'cMeta info: this home was indexed by an engine that followed links' in out and 'indexing it again' in out, out
    assert WARNING in out and same(first / 'log' / 'b-link') in same(out), out          # what it left out is said too
    assert records(tmp_path) == {UID_A: ('first', same(first / 'log' / 'a-own')), UID_B: ('second', same(second / 'log' / 'b-secret'))}
    assert mark_of_the_wall(tmp_path) == 1

    # once: the next start reads nothing again and says nothing
    before = os.stat(index_file(tmp_path, 'log')).st_mtime_ns
    r = access(CMeta(home=str(tmp_path / 'home')), category='log', command='find', arg1='b-secret', con=True)
    assert r['return'] == 0 and 'indexing it again' not in capsys.readouterr().out
    assert os.stat(index_file(tmp_path, 'log')).st_mtime_ns == before


def test_a_run_for_one_repository_does_not_mark_an_index_from_before_the_wall(cm, tmp_path, two, monkeypatch):
    first, second = two
    indexed_as_before_the_wall(tmp_path, monkeypatch)

    # (the index itself, without a start: a start would build it again)
    r = CMeta(home=str(tmp_path / 'home')).repos.index(add_repo_paths=[str(first)])
    assert r['return'] == 0, r
    assert mark_of_the_wall(tmp_path) is None            # `second` was not read by this run

    r = CMeta(home=str(tmp_path / 'home')).repos.reindex()
    assert r['return'] == 0 and mark_of_the_wall(tmp_path) == 1


def test_many_starts_at_once_on_an_index_from_before_the_wall(cm, tmp_path, two, monkeypatch):
    """Several processes meet such an index at the same moment (a script, the workers of a server): each one
    answers, one of them builds the index, and afterwards the home is at rest."""
    first, second = two
    indexed_as_before_the_wall(tmp_path, monkeypatch)

    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    cmd = [sys.executable, '-m', 'cmeta', 'log', 'find', 'a-own', '-j']

    procs = [subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, env=env)
             for _ in range(4)]
    outs = [(p,) + tuple(x.decode('utf-8', 'replace') for x in p.communicate(timeout=600)) for p in procs]

    for p, out, err in outs:
        assert p.returncode == 0 and 'cMeta notice' not in err, out + err
        j = json.loads(out.split('-' * 60, 1)[1])                  # the JSON of -j follows its line of dashes, as always
        assert j['return'] == 0 and [same(a['path']) for a in j['artifacts']] == [same(first / 'log' / 'a-own')], j
    # (a process that started after the first one had built the index found it at rest and said nothing)
    assert any('indexing it again' in out for p, out, err in outs)
    assert mark_of_the_wall(tmp_path) == 1

    p = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, env=env, timeout=600)
    assert p.returncode == 0 and 'indexing it again' not in p.stdout.decode('utf-8', 'replace')
