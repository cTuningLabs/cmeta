"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The records of several artifacts written at once (Repos.add_records_to_index, 2026-12-14): `cx <category> reindex` of
a whole category wrote one record at a time, each a locked read and a write of the whole index file of the category
(2,000 artifacts: 103 s). It now writes them in one locked write per index file, and the index it leaves is the one
that one write per record left: the same records, the same aliases dropped, in the same order.

Each test runs against a fresh <CMETA_HOME> in tmp_path.
"""

import copy
import os

import pytest

from cmeta import CMeta
from cmeta import utils

LOG_UID = '487a7639093a4685'


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    return CMeta(home=str(tmp_path / 'home'))


def parts(uid, alias):
    return {'artifact_uid': uid, 'artifact_alias': alias, 'category_alias': 'log', 'category_uid': LOG_UID}


def put_one_by_one(repos, data, records, clean_aliases):
    dropped = {}
    for x in records:
        d = repos._put_record(data, x['cmeta'], x['cmeta_ref_parts'], x['path'], None, x['cmeta_ref_parts']['artifact_uid'], 0, clean_aliases)
        if d:
            dropped.setdefault(x['cmeta_ref_parts']['artifact_uid'], []).extend(d)
    return dropped


def put_at_once(repos, data, records, clean_aliases):
    aliases_of_uid = {}
    for alias, uids in data.get(repos.KEY_INDEX_LOWERCASE_ALIASES, {}).items():
        for uid in uids:
            aliases_of_uid.setdefault(uid, []).append(alias)

    dropped = {}
    for x in records:
        d = repos._put_record(data, x['cmeta'], x['cmeta_ref_parts'], x['path'], None, x['cmeta_ref_parts']['artifact_uid'], 0, clean_aliases, aliases_of_uid)
        if d:
            dropped.setdefault(x['cmeta_ref_parts']['artifact_uid'], []).extend(d)
    return dropped


@pytest.mark.parametrize('clean_aliases', [True, False])
def test_records_put_at_once_leave_the_index_that_one_by_one_leaves(cm, clean_aliases):
    repos = cm.repos
    a, b, c = 'a' * 16, 'b' * 16, 'c' * 16

    data = {repos.KEY_INDEX_UIDS: {a: {'path': '/r/old-a'}, b: {'path': '/r/b'}, c: {'path': '/r/c'}},
            repos.KEY_INDEX_LOWERCASE_ALIASES: {'old-a': [a], 'shared': [a, b], 'b': [b], 'c': [c], 'other': [b, c]}}

    # a renamed folder, one as it was, one renamed, and one UID given twice (its second alias wins)
    records = [{'cmeta': {'artifact': f'new-a,{a}'}, 'cmeta_ref_parts': parts(a, 'new-a'), 'path': '/r/new-a'},
               {'cmeta': {'artifact': f'b,{b}'}, 'cmeta_ref_parts': parts(b, 'b'), 'path': '/r/b'},
               {'cmeta': {'artifact': f'c2,{c}'}, 'cmeta_ref_parts': parts(c, 'C2'), 'path': '/r/C2'},
               {'cmeta': {'artifact': f'newer-a,{a}'}, 'cmeta_ref_parts': parts(a, 'newer-a'), 'path': '/r/newer-a'}]

    one = copy.deepcopy(data)
    dropped_one = put_one_by_one(repos, one, records, clean_aliases)

    once = copy.deepcopy(data)
    dropped_once = put_at_once(repos, once, records, clean_aliases)

    assert once == one and dropped_once == dropped_one

    if clean_aliases:
        assert once[repos.KEY_INDEX_LOWERCASE_ALIASES] == {'b': [b], 'newer-a': [a], 'c2': [c]}
        assert dropped_once == {a: ['old-a', 'shared', 'new-a'], b: ['shared', 'other'], c: ['c', 'other']}


def test_a_damaged_alias_list_that_names_a_uid_twice_loses_one_as_before(cm):
    repos = cm.repos
    a, b = 'a' * 16, 'b' * 16

    data = {repos.KEY_INDEX_UIDS: {a: {'path': '/r/old-a'}, b: {'path': '/r/b'}},
            repos.KEY_INDEX_LOWERCASE_ALIASES: {'old-a': [a, a], 'shared': [b, a, a], 'b': [b]}}

    records = [{'cmeta': {'artifact': f'new-a,{a}'}, 'cmeta_ref_parts': parts(a, 'new-a'), 'path': '/r/new-a'},
               {'cmeta': {'artifact': f'b,{b}'}, 'cmeta_ref_parts': parts(b, 'b'), 'path': '/r/b'}]

    one = copy.deepcopy(data)
    dropped_one = put_one_by_one(repos, one, records, True)

    once = copy.deepcopy(data)
    dropped_once = put_at_once(repos, once, records, True)

    assert once == one and dropped_once == dropped_one
    assert once[repos.KEY_INDEX_LOWERCASE_ALIASES] == {'old-a': [a], 'shared': [a], 'b': [b], 'new-a': [a]}
    assert dropped_once == {a: ['old-a', 'shared'], b: ['shared']}


def test_the_reindex_of_a_category_writes_its_index_file_once(cm, tmp_path, monkeypatch, capsys):
    repo = tmp_path / 'extra' / 'batch-repo'
    repo.mkdir(parents=True)
    (repo / '_cmr.yaml').write_text('artifact: batch-repo,5e6f7a8b9c0d1e2f\n', encoding='utf-8')

    for i in range(20):
        artifact = repo / 'log' / f'entry-{i:02d}'
        artifact.mkdir(parents=True)
        (artifact / '_cmeta.yaml').write_text(f'artifact: entry-{i:02d},{i + 1:016x}\ncategory: log,{LOG_UID}\n', encoding='utf-8')

    r = cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(repo), 'con': False})
    assert r['return'] == 0, r

    # two folders renamed by hand: their old aliases leave the index
    os.rename(repo / 'log' / 'entry-03', repo / 'log' / 'renamed-03')
    os.rename(repo / 'log' / 'entry-07', repo / 'log' / 'renamed-07')

    writes = []
    real = utils.files.safe_write_file

    def counted(path, *args, **kwargs):
        writes.append(os.path.basename(str(path)))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(utils.files, 'safe_write_file', counted)

    capsys.readouterr()
    r = cm.access({'category': 'log', 'command': 'reindex', 'con': True})
    assert r['return'] == 0, r
    out = capsys.readouterr().out

    assert writes.count('log.pkl') == 1, writes
    assert len(r['artifacts']) == 20
    assert r['dropped_aliases'] == {f'{4:016x}': ['entry-03'], f'{8:016x}': ['entry-07']}
    assert '  dropped the alias "entry-03"' in out and '  dropped the alias "entry-07"' in out

    monkeypatch.setattr(utils.files, 'safe_write_file', real)

    for alias, found in (('renamed-03', 1), ('entry-03', 0), ('renamed-07', 1), ('entry-07', 0), ('entry-11', 1)):
        r = cm.access({'category': 'log', 'command': 'find', 'arg1': alias, 'con': False})
        assert len(r.get('artifacts', [])) == found, (alias, r)


def test_records_of_two_categories_are_written_once_each(cm, tmp_path, monkeypatch):
    note_uid = '869929895d424d5c'
    folder = tmp_path / 'f'

    # (the home is set up - its index made - by its first command)
    r = cm.access({'category': 'repo', 'command': 'find', 'arg1': 'local', 'con': False})
    assert r['return'] == 0, r

    records = [{'cmeta': {'artifact': f'l{i},{i + 1:016x}', 'category': f'log,{LOG_UID}'},
                'cmeta_ref_parts': parts(f'{i + 1:016x}', f'l{i}'), 'path': str(folder / f'l{i}')} for i in range(3)]
    records += [{'cmeta': {'artifact': f'n{i},{i + 101:016x}', 'category': f'note,{note_uid}'},
                 'cmeta_ref_parts': {'artifact_uid': f'{i + 101:016x}', 'artifact_alias': f'n{i}', 'category_alias': 'note',
                                     'category_uid': note_uid}, 'path': str(folder / f'n{i}')} for i in range(2)]

    writes = []
    real = utils.files.safe_write_file

    def counted(path, *args, **kwargs):
        writes.append(os.path.basename(str(path)))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(utils.files, 'safe_write_file', counted)

    r = cm.repos.add_records_to_index(records)
    assert r['return'] == 0 and r['dropped_aliases'] == {}, r
    assert sorted(writes) == ['log.pkl', 'note.pkl']

    monkeypatch.setattr(utils.files, 'safe_write_file', real)

    r = cm.repos.find_in_index('log', LOG_UID, 'l1', None)
    assert r['return'] == 0 and [a['path'] for a in r['artifacts']] == [str(folder / 'l1')], r
    r = cm.repos.find_in_index('note', note_uid, 'n0', None)
    assert r['return'] == 0 and [a['path'] for a in r['artifacts']] == [str(folder / 'n0')], r
