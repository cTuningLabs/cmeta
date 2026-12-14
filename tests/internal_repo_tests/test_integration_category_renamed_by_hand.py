"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

An artifact of a category renamed by hand, moved to another repository (2026-12-14). A category renamed by hand
keeps its UID; the _cmeta of each of its artifacts still says the old alias. Move to of /browse renames the
artifact's folder into the other repository and reindexes it by its UID: the reindex compared the old alias with the
category's new one, did not find the artifact in its new place and answered that it is indexed at the old one (and
the page put the folder back). The category's UID decides.
"""

import os

import pytest

from cmeta import CMeta
from cmeta import repos as cmeta_repos


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX',
                'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_FAIL_ON_ERROR'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    monkeypatch.setattr(cmeta_repos, '_migrated_notices', set())
    return CMeta(home=str(tmp_path / 'home'))


def ok(r):
    assert r.get('return', 1) == 0, r.get('error')
    return r


def access(cm, **params):
    params.setdefault('con', False)
    return cm.access(params)


def first(cm, category, name):
    return ok(access(cm, category=category, command='find', arg1=name))['artifacts'][0]


def move(cm, category, uid, home, to_repo):
    """As the Move to of /browse: the folder renamed into <the other repository>/<the category's folder>/, then the
    artifact reindexed by its UID."""
    src = first(cm, category, uid)['path']
    dst = os.path.join(home, 'repos', to_repo, os.path.basename(os.path.dirname(src)), os.path.basename(src))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    os.rename(src, dst)
    return access(cm, category=category, command='reindex', arg1=uid), dst


def test_an_artifact_of_a_category_renamed_by_hand_is_found_where_it_was_moved(cm, tmp_path):
    home = str(tmp_path / 'home')
    for repo in ('mine', 'other'):
        ok(access(cm, category='repo', command='create', arg1=repo))
    ok(access(cm, category='category', command='add', arg1='mine:demo.things'))
    for name in ('a1', 'a2'):
        ok(access(cm, category='demo.things', command='create', arg1='mine:' + name))
    cat_uid = first(cm, 'category', 'demo.things')['cmeta_ref_parts']['artifact_uid']
    a1 = first(cm, 'demo.things', 'a1')['cmeta_ref_parts']['artifact_uid']
    a2 = first(cm, 'demo.things', 'a2')['cmeta_ref_parts']['artifact_uid']

    # before any rename: moved and found
    r, dst = move(cm, 'demo.things,' + cat_uid, a1, home, 'other')
    assert r['return'] == 0, r.get('error')
    assert os.path.normcase(first(cm, 'demo.things', a1)['path']) == os.path.normcase(dst)

    # the category renamed by hand: its folder and the folders of its artifacts, in both repositories; the UID kept
    for repo in ('mine', 'other'):
        base = os.path.join(home, 'repos', repo)
        if os.path.isdir(os.path.join(base, 'category', 'demo.things')):
            os.rename(os.path.join(base, 'category', 'demo.things'), os.path.join(base, 'category', 'demo.renamed'))
        if os.path.isdir(os.path.join(base, 'demo.things')):
            os.rename(os.path.join(base, 'demo.things'), os.path.join(base, 'demo.renamed'))
    for repo in ('mine', 'other'):
        ok(access(cm, category='repo', command='reindex', arg1=repo))
    cm = CMeta(home=home)
    renamed = 'demo.renamed,' + cat_uid
    assert first(cm, renamed, a2)['path'].replace('\\', '/').endswith('/mine/demo.renamed/a2')

    # its artifact (whose _cmeta still says demo.things) moved to the other repository: found there by its UID
    r, dst = move(cm, renamed, a2, home, 'other')
    assert r['return'] == 0, r.get('error')
    assert os.path.normcase(first(cm, renamed, a2)['path']) == os.path.normcase(dst)
    assert os.path.normcase(first(cm, renamed, 'a2')['path']) == os.path.normcase(dst)
    # and the whole category reindexed finds both artifacts where they are, once each
    ok(access(cm, category=renamed, command='reindex'))
    found = ok(access(cm, category=renamed, command='find'))['artifacts']
    assert sorted(a['cmeta_ref_parts']['artifact_uid'] for a in found) == sorted([a1, a2])
    assert all(os.sep + 'other' + os.sep in a['path'] for a in found)
