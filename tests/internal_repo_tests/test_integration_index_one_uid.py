"""
Integration tests for "one UID names one artifact" in the index: of two folders with one UID - in two
repositories, or a folder copied inside one - the same one is indexed by every kind of run (the full
`cx --reindex`, `cx repo reindex`, a plug), the other is left out of the index, said in a `cMeta warning`
line and listed in `duplicates` of the answer. The repository that comes first in repos.json keeps the UID
(in one repository: the folder whose name sorts first). Until 0.45.6 the full reindex stopped at the first
such folder with an error, while an incremental run let the repository indexed last take the UID without a
word. A record whose folder is gone (an artifact moved by hand) is replaced as before, without a warning.
The folders left out are kept in the index of their category, and one of them takes the record when the
copy that was indexed goes (deleted, its repository unplugged or indexed again without it).

Each test runs against a fresh <CMETA_HOME> in tmp_path so it does not touch the user's real cMeta state.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import os
import pickle
import shutil

import pytest

from cmeta import CMeta

UID_X = 'aaaaaaaaaaaaaaaa'
UID_Y = 'bbbbbbbbbbbbbbbb'
UID_ONLY_FIRST = 'cccccccccccccccc'
UID_ONLY_SECOND = 'dddddddddddddddd'

LOG = 'log,487a7639093a4685'


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX',
                'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_FAIL_ON_ERROR'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path))
    return CMeta(home=str(tmp_path))


def access(cm, **params):
    params.setdefault('con', False)
    return cm.access(params)


def make_repo(tmp_path, name, repo_uid):
    repo = tmp_path / 'extra' / name
    repo.mkdir(parents=True)
    (repo / '_cmr.yaml').write_text(f'artifact: {name},{repo_uid}\ncategory: repo,f4f792ab40c7498f\n', encoding='utf-8')
    return repo


def plug(cm, repo):
    r = access(cm, category='repo', command='plug', arg1=str(repo))
    assert r['return'] == 0, r.get('error')
    return r


def hand_made(repo, alias, uid):
    """An artifact folder made behind cMeta's back: the index does not know it until a run finds it."""
    folder = repo / 'log' / alias
    folder.mkdir(parents=True)
    (folder / '_cmeta.yaml').write_text(f'artifact: {alias},{uid}\ncategory: {LOG}\n', encoding='utf-8')
    return folder


def two_repos(cm, tmp_path):
    """Two plugged repositories, `first` registered before `second`."""
    access(cm, category='repo', command='list')          # the layout and the first index
    first = make_repo(tmp_path, 'first', '1111111111111111')
    second = make_repo(tmp_path, 'second', '2222222222222222')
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


def index_data(tmp_path):
    with open(tmp_path / 'index' / 'log.pkl', 'rb') as f:
        return pickle.load(f)


def state(tmp_path):
    """What the index of the category holds, by name: UID -> folder, alias -> the set of its UIDs, and
    UID -> the folders left out for it, in their order."""
    data = index_data(tmp_path)

    return ({uid: same(record['path']) for uid, record in data['uids'].items()},
            {alias: set(uids) for alias, uids in data['lowercase_aliases'].items()},
            {uid: [same(record['path']) for record in records] for uid, records in data.get('left_out', {}).items()})


def pairs(r):
    """The duplicates of an answer as a set of (UID, folder in the index, folder left out)."""
    return {(d['uid'], same(d['kept']), same(d['left_out'])) for d in r.get('duplicates', [])}


def find(cm, ref):
    return access(cm, category='log', command='find', arg1=ref)


def found_paths(cm, ref):
    r = find(cm, ref)
    return {same(a['path']) for a in r.get('artifacts', [])} if r['return'] == 0 else set()


##########################################################################################
# Two repositories

def test_the_full_reindex_goes_on_keeps_the_first_repository_and_lists_every_duplicate(cm, tmp_path, capsys):
    first, second = two_repos(cm, tmp_path)
    x1 = hand_made(first, 'x', UID_X)
    x2 = hand_made(second, 'x-copy', UID_X)                # the same UID under another name
    y1 = hand_made(first, 'y', UID_Y)
    y2 = hand_made(second, 'y', UID_Y)                     # the same UID under the same name
    only1 = hand_made(first, 'only-first', UID_ONLY_FIRST)
    only2 = hand_made(second, 'only-second', UID_ONLY_SECOND)
    capsys.readouterr()

    r = full_reindex(cm, con=True)
    captured = capsys.readouterr()

    # Every duplicate, not the first one only; the copy of the repository registered first is indexed
    assert pairs(r) == {(UID_X, same(x1), same(x2)), (UID_Y, same(y1), same(y2))}
    by_uid = {d['uid']: d for d in r['duplicates']}
    assert by_uid[UID_X]['category'] == 'log'
    assert (by_uid[UID_X]['kept_repo'], by_uid[UID_X]['left_out_repo']) == ('first', 'second')

    uids, aliases, left_out = state(tmp_path)
    assert uids[UID_X] == same(x1) and uids[UID_Y] == same(y1)
    assert uids[UID_ONLY_FIRST] == same(only1) and uids[UID_ONLY_SECOND] == same(only2)
    assert left_out == {UID_X: [same(x2)], UID_Y: [same(y2)]}

    # The alias of the folder left out is not an alias of the record that stayed
    assert 'x-copy' not in aliases
    assert aliases['x'] == {UID_X} and aliases['y'] == {UID_Y}
    assert find(cm, 'x-copy')['return'] == 16
    assert found_paths(cm, 'x') == {same(x1)}
    assert found_paths(cm, UID_X) == {same(x1)}
    assert found_paths(cm, 'second:y') == set()            # one record per UID: the copy is not in the index

    # Said on the standard output as warnings, each folder named; nothing on the standard error
    lines = [line for line in captured.out.splitlines() if line.startswith('cMeta warning:')]
    assert any(UID_X in line and str(x1) in line and str(x2) in line for line in lines), captured.out
    assert any(UID_Y in line and str(y1) in line and str(y2) in line for line in lines), captured.out
    assert any('2 folder(s) left out of the index' in line and 'cx repo reindex' in line for line in lines), captured.out
    assert 'ambiguity' not in captured.out
    assert captured.err == ''


def test_every_kind_of_run_ends_with_the_index_of_the_full_reindex(cm, tmp_path, capsys):
    first, second = two_repos(cm, tmp_path)
    x1 = hand_made(first, 'x', UID_X)
    x2 = hand_made(second, 'x-copy', UID_X)
    y1 = hand_made(first, 'y', UID_Y)
    y2 = hand_made(second, 'y', UID_Y)
    hand_made(first, 'only-first', UID_ONLY_FIRST)
    hand_made(second, 'only-second', UID_ONLY_SECOND)
    both = {(UID_X, same(x1), same(x2)), (UID_Y, same(y1), same(y2))}

    full_reindex(cm)
    expected = state(tmp_path)

    # The second repository indexed again: it does not take the UIDs, and says so
    capsys.readouterr()
    r = repo_reindex(cm, 'second', con=True)
    out = capsys.readouterr().out
    assert pairs(r) == both
    assert state(tmp_path) == expected
    assert 'cMeta warning:' in out and str(x2) in out and str(y2) in out

    # The first one indexed again: its records come back as they were, and the folders left out for them are said
    r = repo_reindex(cm, 'first')
    assert pairs(r) == both
    assert state(tmp_path) == expected

    # Both at once, in either order of the request
    for names in ('first', 'second'), ('second', 'first'):
        paths = [str(first if name == 'first' else second) for name in names]
        r = cm.repos.index(add_repo_paths=paths)
        assert r['return'] == 0, r.get('error')
        assert pairs(r) == both, names
        assert state(tmp_path) == expected, names

    # From an empty index of the category, one repository after the other, in either order
    for names in ('first', 'second'), ('second', 'first'):
        os.remove(tmp_path / 'index' / 'log.pkl')
        for name in names:
            repo_reindex(cm, name)
        assert state(tmp_path) == expected, names


def test_a_copy_that_appears_in_an_earlier_repository_takes_the_uid_with_a_warning(cm, tmp_path, capsys):
    first, second = two_repos(cm, tmp_path)
    x2 = hand_made(second, 'x-copy', UID_X)
    y2 = hand_made(second, 'y', UID_Y)

    # The index as it is while only the second repository holds the artifacts
    r = repo_reindex(cm, 'second')
    assert pairs(r) == set()
    assert state(tmp_path) == ({UID_X: same(x2), UID_Y: same(y2)}, {'x-copy': {UID_X}, 'y': {UID_Y}}, {})
    assert 'left_out' not in index_data(tmp_path)          # no such folder: the file is as it always was

    # The copies appear in the repository registered first (a sync, a pull): it takes the UIDs, and the
    # records of the other folders leave with their aliases
    x1 = hand_made(first, 'x', UID_X)
    y1 = hand_made(first, 'y', UID_Y)
    capsys.readouterr()

    r = repo_reindex(cm, 'first', con=True)
    out = capsys.readouterr().out

    assert pairs(r) == {(UID_X, same(x1), same(x2)), (UID_Y, same(y1), same(y2))}
    assert 'cMeta warning:' in out and str(x1) in out and str(x2) in out

    uids, aliases, left_out = state(tmp_path)
    assert uids == {UID_X: same(x1), UID_Y: same(y1)}
    assert aliases == {'x': {UID_X}, 'y': {UID_Y}}
    assert left_out == {UID_X: [same(x2)], UID_Y: [same(y2)]}
    assert find(cm, 'x-copy')['return'] == 16

    # ... which is the index of a full reindex
    incremental = state(tmp_path)
    r = full_reindex(cm)
    assert pairs(r) == {(UID_X, same(x1), same(x2)), (UID_Y, same(y1), same(y2))}
    assert state(tmp_path) == incremental


def test_plugging_a_repository_that_holds_a_uid_of_another_one_leaves_its_copy_out(cm, tmp_path, capsys):
    access(cm, category='repo', command='list')
    first = make_repo(tmp_path, 'first', '1111111111111111')
    second = make_repo(tmp_path, 'second', '2222222222222222')
    x1 = hand_made(first, 'x', UID_X)
    x2 = hand_made(second, 'x', UID_X)
    only2 = hand_made(second, 'only-second', UID_ONLY_SECOND)

    assert plug(cm, first).get('duplicates', []) == []
    capsys.readouterr()

    r = access(cm, category='repo', command='plug', arg1=str(second), con=True)
    captured = capsys.readouterr()

    assert r['return'] == 0, r.get('error')
    assert pairs(r) == {(UID_X, same(x1), same(x2))}
    assert state(tmp_path)[0] == {UID_X: same(x1), UID_ONLY_SECOND: same(only2)}
    assert 'cMeta warning:' in captured.out and str(x2) in captured.out
    assert captured.err == ''


##########################################################################################
# One repository

def test_a_folder_copied_inside_a_repository_is_left_out_whatever_the_order_of_the_listing(cm, tmp_path, monkeypatch):
    first, second = two_repos(cm, tmp_path)
    original = hand_made(first, 'original', UID_X)
    copy = first / 'log' / 'original - copy'
    shutil.copytree(original, copy)
    other = hand_made(first, 'other', UID_Y)

    r = full_reindex(cm)
    assert pairs(r) == {(UID_X, same(original), same(copy))}
    expected = state(tmp_path)
    assert expected == ({UID_X: same(original), UID_Y: same(other)}, {'original': {UID_X}, 'other': {UID_Y}}, {UID_X: [same(copy)]})

    r = repo_reindex(cm, 'first')
    assert pairs(r) == {(UID_X, same(original), same(copy))}
    assert state(tmp_path) == expected

    # The order in which a file system lists a folder does not decide: the folder whose name sorts first stays
    listdir = os.listdir
    monkeypatch.setattr(os, 'listdir', lambda *args: sorted(listdir(*args), reverse=True))

    r = full_reindex(cm)
    assert pairs(r) == {(UID_X, same(original), same(copy))}
    assert state(tmp_path) == expected

    r = repo_reindex(cm, 'first')
    assert pairs(r) == {(UID_X, same(original), same(copy))}
    assert state(tmp_path) == expected


##########################################################################################
# The copy that was indexed goes: the one left out takes its place

def test_when_the_indexed_copy_goes_the_folder_left_out_is_found_at_once(cm, tmp_path, capsys):
    first, second = two_repos(cm, tmp_path)
    x1 = hand_made(first, 'x', UID_X)
    x2 = hand_made(second, 'x-moved', UID_X)
    y1 = hand_made(first, 'y', UID_Y)
    y2 = hand_made(second, 'y', UID_Y)

    # An artifact moved to the second repository on another machine arrives there before it leaves the first
    # one (a sync or a pull, one repository at a time): left out for now ...
    repo_reindex(cm, 'first')
    r = repo_reindex(cm, 'second')
    assert pairs(r) == {(UID_X, same(x1), same(x2)), (UID_Y, same(y1), same(y2))}
    assert state(tmp_path)[2] == {UID_X: [same(x2)], UID_Y: [same(y2)]}

    # ... then it leaves the first repository, and only that one is indexed again: the copy that stays is in the
    # index at once, under its own name, and nothing is left to say
    shutil.rmtree(x1)
    capsys.readouterr()

    r = repo_reindex(cm, 'first', con=True)
    assert pairs(r) == {(UID_Y, same(y1), same(y2))}
    assert str(x2) not in capsys.readouterr().out

    uids, aliases, left_out = state(tmp_path)
    assert uids == {UID_X: same(x2), UID_Y: same(y1)}
    assert aliases == {'x-moved': {UID_X}, 'y': {UID_Y}}
    assert left_out == {UID_Y: [same(y2)]}
    assert found_paths(cm, 'x-moved') == {same(x2)} and find(cm, 'x')['return'] == 16

    # The indexed copy deleted with cMeta: the same
    r = access(cm, category='log', command='delete', arg1='first:y', force=True)
    assert r['return'] == 0, r.get('error')
    assert not y1.exists()

    uids, aliases, left_out = state(tmp_path)
    assert uids == {UID_X: same(x2), UID_Y: same(y2)}
    assert aliases == {'x-moved': {UID_X}, 'y': {UID_Y}}
    assert left_out == {}
    assert 'left_out' not in index_data(tmp_path)          # settled: the file is as it always was
    assert found_paths(cm, 'second:y') == {same(y2)}

    # ... and it is the index of a full reindex, which has nothing to say any more
    incremental = state(tmp_path)
    r = full_reindex(cm)
    assert pairs(r) == set()
    assert state(tmp_path) == incremental


def test_unplugging_the_repository_of_the_indexed_copy_brings_the_other_one_in(cm, tmp_path):
    first, second = two_repos(cm, tmp_path)
    x1 = hand_made(first, 'x', UID_X)
    x2 = hand_made(second, 'x', UID_X)
    full_reindex(cm)
    assert state(tmp_path)[0] == {UID_X: same(x1)}

    r = access(cm, category='repo', command='unplug', arg1='first')
    assert r['return'] == 0, r.get('error')
    assert state(tmp_path) == ({UID_X: same(x2)}, {'x': {UID_X}}, {})

    # Plugged again, it comes after the other one now: its copy is the one left out
    r = plug(cm, first)
    assert pairs(r) == {(UID_X, same(x2), same(x1))}
    assert state(tmp_path) == ({UID_X: same(x2)}, {'x': {UID_X}}, {UID_X: [same(x1)]})

    incremental = state(tmp_path)
    full_reindex(cm)
    assert state(tmp_path) == incremental


def test_a_folder_left_out_that_does_not_carry_the_uid_any_more_takes_nothing(cm, tmp_path):
    first, second = two_repos(cm, tmp_path)
    x1 = hand_made(first, 'x', UID_X)
    x2 = hand_made(second, 'x', UID_X)
    full_reindex(cm)
    assert state(tmp_path)[2] == {UID_X: [same(x2)]}

    # The copy is given a UID of its own by hand and its repository is not indexed again; then the indexed
    # copy goes: the record of the folder left out is not believed, the folder is read
    (x2 / '_cmeta.yaml').write_text(f'artifact: x,{UID_Y}\ncategory: {LOG}\n', encoding='utf-8')
    shutil.rmtree(x1)
    repo_reindex(cm, 'first')
    assert state(tmp_path) == ({}, {}, {})

    repo_reindex(cm, 'second')
    assert state(tmp_path) == ({UID_Y: same(x2)}, {'x': {UID_Y}}, {})


def test_a_duplicate_that_was_settled_by_hand_is_not_said_again(cm, tmp_path, capsys):
    first, second = two_repos(cm, tmp_path)
    x1 = hand_made(first, 'x', UID_X)
    x2 = hand_made(second, 'x', UID_X)
    y1 = hand_made(first, 'y', UID_Y)
    y2 = hand_made(second, 'y', UID_Y)
    r = full_reindex(cm)
    assert pairs(r) == {(UID_X, same(x1), same(x2)), (UID_Y, same(y1), same(y2))}

    # One folder left out is removed, the other is given a UID of its own - and the repository of the indexed
    # copies is the one indexed again: the folders are read, nothing is said, the list is empty
    shutil.rmtree(x2)
    (y2 / '_cmeta.yaml').write_text(f'artifact: y,{UID_ONLY_SECOND}\ncategory: {LOG}\n', encoding='utf-8')
    capsys.readouterr()

    r = repo_reindex(cm, 'first', con=True)
    assert pairs(r) == set()
    assert 'cMeta warning:' not in capsys.readouterr().out
    assert state(tmp_path) == ({UID_X: same(x1), UID_Y: same(y1)}, {'x': {UID_X}, 'y': {UID_Y}}, {})
    assert 'left_out' not in index_data(tmp_path)

    # The repository that was changed indexed again: the artifact with its new UID is there
    r = repo_reindex(cm, 'second', con=True)
    assert pairs(r) == set()
    assert 'cMeta warning:' not in capsys.readouterr().out
    assert state(tmp_path) == ({UID_X: same(x1), UID_Y: same(y1), UID_ONLY_SECOND: same(y2)},
                               {'x': {UID_X}, 'y': {UID_Y, UID_ONLY_SECOND}}, {})

    incremental = state(tmp_path)
    assert pairs(full_reindex(cm)) == set()
    assert state(tmp_path) == incremental


##########################################################################################
# Not duplicates: a record whose folder is gone or holds another artifact now

def test_an_artifact_moved_by_hand_to_another_repository_is_found_there_without_a_warning(cm, tmp_path, capsys):
    first, second = two_repos(cm, tmp_path)
    in_first = hand_made(first, 'travels-down', UID_X)
    in_second = hand_made(second, 'travels-up', UID_Y)
    repo_reindex(cm, 'first')
    repo_reindex(cm, 'second')
    assert state(tmp_path)[0] == {UID_X: same(in_first), UID_Y: same(in_second)}

    # Moved by hand, each to the other repository and under another name
    moved_down = second / 'log' / 'arrived-down'
    moved_up = first / 'log' / 'arrived-up'
    shutil.move(str(in_first), str(moved_down))
    shutil.move(str(in_second), str(moved_up))
    capsys.readouterr()

    # Only the repository an artifact arrived in is indexed again: the record of the folder that is gone is
    # replaced, to a later repository ...
    r = repo_reindex(cm, 'second', con=True)
    assert pairs(r) == set()
    uids, aliases, left_out = state(tmp_path)
    assert uids[UID_X] == same(moved_down)
    assert 'travels-down' not in aliases and aliases['arrived-down'] == {UID_X}

    # ... and to an earlier one
    r = repo_reindex(cm, 'first', con=True)
    assert pairs(r) == set()
    assert state(tmp_path) == ({UID_X: same(moved_down), UID_Y: same(moved_up)},
                               {'arrived-down': {UID_X}, 'arrived-up': {UID_Y}}, {})

    assert 'cMeta warning:' not in capsys.readouterr().out
    assert find(cm, 'travels-down')['return'] == 16 and find(cm, 'travels-up')['return'] == 16


def test_a_record_whose_folder_holds_another_artifact_now_is_replaced_without_a_warning(cm, tmp_path, capsys):
    first, second = two_repos(cm, tmp_path)
    in_first = hand_made(first, 'x', UID_X)
    repo_reindex(cm, 'first')

    # The folder in the first repository is given to another artifact, and the first one goes to the second repository
    (in_first / '_cmeta.yaml').write_text(f'artifact: x,{UID_Y}\ncategory: {LOG}\n', encoding='utf-8')
    in_second = hand_made(second, 'x', UID_X)
    capsys.readouterr()

    r = repo_reindex(cm, 'second', con=True)
    assert pairs(r) == set()
    assert state(tmp_path)[0][UID_X] == same(in_second)
    assert 'cMeta warning:' not in capsys.readouterr().out

    full_reindex(cm)
    assert state(tmp_path) == ({UID_X: same(in_second), UID_Y: same(in_first)}, {'x': {UID_X, UID_Y}}, {})


##########################################################################################
# The scan itself

def test_a_scan_that_was_not_told_to_leave_duplicates_out_answers_the_error_it_always_did(cm, tmp_path):
    first, second = two_repos(cm, tmp_path)
    hand_made(first, 'a', UID_X)
    hand_made(first, 'b', UID_X)
    args = ({}, 'first', '1111111111111111', {}, 'log', '487a7639093a4685', str(first / 'log'), False, False)

    r = cm.repos._find_artifacts(*args, {}, 0)
    assert r['return'] == 1 and 'ambiguity' in r['error'] and UID_X in r['error']

    index = {}
    r = cm.repos._find_artifacts(*args, index, 0, leave_out_duplicates=True)
    assert r['return'] == 0 and r['artifact_num'] == 1
    assert same(index['log']['uids'][UID_X]['path']) == same(first / 'log' / 'a')
    assert [same(record['path']) for record in index['log']['left_out'][UID_X]] == [same(first / 'log' / 'b')]
    assert set(index['log']['lowercase_aliases']) == {'a'}
