"""
Integration tests for one CATEGORY UID in two repositories. A category is an artifact too: the copy of the
repository that comes first in repos.json is the one in the index (as before), and since 2026-12-08 the other copy
is kept beside it (under a key of its own in the index of the categories, which no lookup reads), so that
`cx repo duplicates` lists it and every index command (the full `cx --reindex`,
`cx repo reindex`, a plug) says it at its end and names it in `duplicates` of its answer. Until then only two
lines in the middle of an index run's output said it, a plug said nothing and `cx repo duplicates` did not list it.

A duplicated category is never refused: the commands of the copy in the index run with either word of the setting
duplicate_uids ("warn" or "error"), an index command does not fail for it, and --remove_identical leaves it where
it is (a repository may carry a copy of a category on purpose - a site's own repository, for example).

Each test runs against a fresh <CMETA_HOME> in tmp_path so it does not touch the user's real cMeta state.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import os
import pickle
import shutil

import pytest

from cmeta import CMeta

UID_THING = 'aaaaaaaaaaaaaaaa'
UID_OTHER = 'bbbbbbbbbbbbbbbb'
UID_LOG_X = 'cccccccccccccccc'

LOG = 'log,487a7639093a4685'

API = '''from cmeta.category import InitCategory

class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def who_(self, ctx):
        return {'return': 0, 'says': '%s'}
'''


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE',
                'CMETA_FAIL_ON_ERROR', 'CMETA_DUPLICATE_UIDS'):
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


def category(repo, alias, uid, says):
    """A category made by hand in a repository, with one command that says which copy answers."""
    folder = repo / 'category' / alias
    (folder / 'api').mkdir(parents=True)
    (folder / '_cmeta.yaml').write_text(f"artifact: {alias},{uid}\ncategory: category,dd9ea50e7f76467f\nlast_api_version: 1\n"
                                        f"base_category_default_api_versions:\n  '1': 1\n", encoding='utf-8')
    (folder / 'api' / 'v1.py').write_text(API % says, encoding='utf-8')
    return folder


def plug(cm, repo, **params):
    return access(cm, category='repo', command='plug', arg1=str(repo), **params)


def two_repos(cm, tmp_path, says_second='second'):
    """Two plugged repositories that carry one category, `first` registered before `second`; indexed."""
    access(cm, category='repo', command='list')          # the layout and the first index
    first, second = make_repo(tmp_path, 'first', '1111111111111111'), make_repo(tmp_path, 'second', '2222222222222222')
    c1, c2 = category(first, 'thing', UID_THING, 'first'), category(second, 'thing', UID_THING, says_second)

    assert plug(cm, first)['return'] == 0
    assert plug(cm, second)['return'] == 0

    return first, second, c1, c2


def same(path):
    return os.path.normcase(os.path.normpath(str(path)))


def pairs(r):
    """The duplicates of an answer as a set of (category, UID, folder in the index, folder left out)."""
    return {(d['category'], d['uid'], same(d['kept']), same(d['left_out'])) for d in r.get('duplicates', [])}


def category_index(tmp_path):
    with open(tmp_path / 'index' / 'category.pkl', 'rb') as f:
        return pickle.load(f)


def left_out_in_index(tmp_path):
    """UID -> the copies of a category that the index passed over, as the index of the categories keeps them."""
    data = category_index(tmp_path)

    # never under the key that a lookup reads (see test_an_engine_from_before_reads_the_index_as_it_always_did)
    assert 'left_out' not in data

    return {uid: [same(record['path']) for record in records] for uid, records in data.get('left_out_categories', {}).items()}


def who(cm):
    r = access(cm, category='thing', command='who')
    return r.get('says') if r['return'] == 0 else r


##########################################################################################
def test_every_index_run_says_a_category_that_two_repositories_carry(cm, tmp_path, capsys):
    first, second, c1, c2 = two_repos(cm, tmp_path)
    the_pair = {('category', UID_THING, same(c1), same(c2))}
    capsys.readouterr()

    # the full reindex
    r = access(cm, reindex=True, con=True)
    captured = capsys.readouterr()

    assert r['return'] == 0, r.get('error')
    assert pairs(r) == the_pair
    assert left_out_in_index(tmp_path) == {UID_THING: [same(c2)]}
    assert 'cMeta warning:' in captured.out and str(c2) in captured.out and '1 category is carried by two repositories' in captured.out
    assert 'folder(s) left out of the index' not in captured.out          # (the words for an artifact in two folders)
    assert captured.err == ''

    # the repository of either copy, indexed again
    for name in ('first', 'second'):
        r = access(cm, category='repo', command='reindex', arg1=name)
        assert r['return'] == 0, r.get('error')
        assert pairs(r) == the_pair, name

    # the copy of the repository that comes first is the one whose commands run
    assert who(cm) == 'first'


def test_a_plug_says_the_category_that_it_brings_a_copy_of(cm, tmp_path, capsys):
    access(cm, category='repo', command='list')
    first, second = make_repo(tmp_path, 'first', '1111111111111111'), make_repo(tmp_path, 'second', '2222222222222222')
    c1, c2 = category(first, 'thing', UID_THING, 'first'), category(second, 'thing', UID_THING, 'second')
    category(second, 'other', UID_OTHER, 'other')

    r = plug(cm, first)
    assert r['return'] == 0 and r.get('duplicates', []) == []
    capsys.readouterr()

    r = plug(cm, second, con=True)
    captured = capsys.readouterr()

    assert r['return'] == 0, r.get('error')
    assert pairs(r) == {('category', UID_THING, same(c1), same(c2))}
    assert 'cMeta warning:' in captured.out and str(c2) in captured.out

    # the category that only the second repository carries is a category like any other
    assert access(cm, category='other', command='who').get('says') == 'other'


def test_the_list_names_the_category_and_compares_the_copies(cm, tmp_path, capsys):
    first, second, c1, c2 = two_repos(cm, tmp_path)
    capsys.readouterr()

    r = access(cm, category='repo', command='duplicates', con=True)
    captured = capsys.readouterr()

    assert r['return'] == 0, r.get('error')
    assert len(r['duplicates']) == 1

    d = r['duplicates'][0]
    assert (d['category'], d['uid'], d['alias']) == ('category', UID_THING, 'thing')
    assert (same(d['kept']), same(d['left_out'])) == (same(c1), same(c2))
    assert (d['kept_repo'], d['left_out_repo']) == ('first', 'second')
    assert d['identical'] is False and [os.path.normpath(x) for x in d['changed']] == [os.path.join('api', 'v1.py')]

    assert 'category artifact ' + UID_THING in captured.out
    assert 'a category: the commands of the copy in the index are the ones that run' in captured.out
    assert '--remove_identical' not in captured.out          # nothing but categories: that way is not offered


def test_error_does_not_refuse_a_category_nor_fail_an_index_command(cm, tmp_path, monkeypatch):
    first, second, c1, c2 = two_repos(cm, tmp_path)

    # an artifact in two folders beside it: the setting keeps its meaning for that one
    for repo in (first, second):
        folder = repo / 'log' / 'x'
        folder.mkdir(parents=True)
        (folder / '_cmeta.yaml').write_text(f'artifact: x,{UID_LOG_X}\ncategory: {LOG}\n', encoding='utf-8')

    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'error')
    strict = CMeta(home=str(tmp_path))

    r = access(strict, reindex=True)
    assert r['return'] > 0 and '1 folder(s)' in r['error']                  # the artifact, not the category
    assert {d['category'] for d in r['duplicates']} == {'log'}

    assert who(strict) == 'first'                                             # the category works
    assert access(strict, category='log', command='find', arg1=f'x,{UID_LOG_X}')['return'] > 0

    # with the artifact settled by hand, an index command passes while the category is still in two repositories
    shutil.rmtree(second / 'log' / 'x')

    r = access(strict, reindex=True)
    assert r['return'] == 0, r.get('error')
    assert {d['category'] for d in r['duplicates']} == {'category'}
    assert who(strict) == 'first'


def test_an_engine_from_before_reads_the_index_as_it_always_did(cm, tmp_path, monkeypatch):
    """The copies that are passed over are kept under a key of their own. Under the key of every other index
    ("left_out") a process that had loaded an engine from before this change - a server left running - refused the
    category with the setting "error", and every page of it with it (2026-12-08, on the author's own machine)."""
    first, second, c1, c2 = two_repos(cm, tmp_path)
    data = category_index(tmp_path)

    assert 'left_out' not in data
    assert set(data['left_out_categories']) == {UID_THING}

    # an engine from before the change: it knows nothing of the new key, and reads "left_out" of EVERY index at a lookup
    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'error')
    before = CMeta(home=str(tmp_path))
    del before.repos.KEY_INDEX_LEFT_OUT_CATEGORIES

    r = before.repos.find_in_index('category', 'dd9ea50e7f76467f', 'thing', UID_THING)
    assert r['return'] == 0, r.get('error')
    assert who(before) == 'first'


def test_remove_identical_leaves_a_copy_of_a_category_where_it_is(cm, tmp_path):
    first, second, c1, c2 = two_repos(cm, tmp_path, says_second='first')         # the two copies are identical

    r = access(cm, category='repo', command='duplicates')
    assert [d['identical'] for d in r['duplicates']] == [True]

    r = access(cm, category='repo', command='duplicates', remove_identical=True)
    assert r['return'] == 0, r.get('error')
    assert r['settled'] == []
    assert c2.is_dir() and len(r['duplicates']) == 1


def test_a_copy_that_goes_is_not_said_again_and_the_other_takes_the_place(cm, tmp_path):
    first, second, c1, c2 = two_repos(cm, tmp_path)

    # the copy in the index goes with its repository: the other one answers
    r = access(cm, category='repo', command='unplug', arg1='first')
    assert r['return'] == 0, r.get('error')
    assert who(cm) == 'second'
    assert access(cm, category='repo', command='duplicates')['duplicates'] == []

    # back, then the copy left out is removed by hand: nothing is said any more
    assert plug(cm, first)['return'] == 0

    r = access(cm, reindex=True)
    kept = {same(d['kept']) for d in r['duplicates']}
    assert len(r['duplicates']) == 1 and kept <= {same(c1), same(c2)}

    left = c2 if kept == {same(c1)} else c1
    shutil.rmtree(left)

    r = access(cm, reindex=True)
    assert r['return'] == 0 and r.get('duplicates', []) == []          # (the key is there only when some were met)
    assert access(cm, category='repo', command='duplicates')['duplicates'] == []
    assert left_out_in_index(tmp_path) == {}
