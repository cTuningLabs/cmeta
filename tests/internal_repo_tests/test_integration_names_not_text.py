"""
Integration tests for a name that is not text.

A UID or a name that stands in a YAML or JSON file without quotes is read by those readers as what it looks like:
`artifact: 1234567890123456` is a number, `artifact: 0123456701234567` an octal number (5744368105847 - what was
written is gone), `0b10101010101010` a binary one. cMeta writes such a UID in quotes itself; the case arises in a
file written by hand or by another program. Such a value is never turned back into a name:

  - the index leaves that one artifact (category, repository) out, says the file and the cure where it meets it and
    once more at the end of the run, lists it in `not_indexed` of the answer, and indexes everything else. Until this
    change one such file stopped `cx repo plug` and `cx --reindex` of a whole home with a Python error
    ('int' object has no attribute 'strip') that named no file;
  - a function that is handed such a value as a name answers with a plain cMeta error.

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
from cmeta.utils.names import (name_not_text, parse_cmeta_name, parse_cmeta_obj, parse_cmeta_ref,
                               parse_cmeta_ref_with_path, split_cmeta_name)

LOG = 'log,487a7639093a4685'

# a UID written without quotes -> what the YAML reader hands over instead of the text
READ_AS_A_NUMBER = {'1234567890123456': 1234567890123456, '9876543210987654': 9876543210987654,
                    '0123456701234567': 5744368105847, '0b10101010101010': 10922}

# ... and the ones that stay the text that was written, quoted or not
STAY_TEXT = ('a1b2c3d4e5f60718', '0123456789012345', '1234567890e12345', "'1234567890123456'", '"0123456701234567"')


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


def make_repo(tmp_path, name, repo_uid, artifact=None):
    repo = tmp_path / 'extra' / name
    repo.mkdir(parents=True)
    (repo / '_cmr.yaml').write_text(f'artifact: {artifact or name + "," + repo_uid}\ncategory: repo,f4f792ab40c7498f\n', encoding='utf-8')
    return repo


def plug(cm, repo, **params):
    return access(cm, category='repo', command='plug', arg1=str(repo), **params)


def hand_made(repo, alias, artifact, category=LOG, name='_cmeta.yaml', text=None):
    """An artifact folder made behind cMeta's back, its meta file written as given."""
    folder = repo / 'log' / alias
    folder.mkdir(parents=True)
    (folder / name).write_text(text if text is not None else f'artifact: {artifact}\ncategory: {category}\n', encoding='utf-8')
    return folder


def indexed(tmp_path, category='log'):
    path = tmp_path / 'index' / (category + '.pkl')
    if not path.is_file():
        return {}
    with open(path, 'rb') as f:
        return {uid: record['path'] for uid, record in pickle.load(f)['uids'].items()}


def found(cm, name='*'):
    r = access(cm, category='log', command='find', arg1=name)
    assert r['return'] in (0, 16), r
    return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts', []))


# ---------------------------------------------------------------------------
# The reason, and the parsers
# ---------------------------------------------------------------------------

def test_text_and_no_name_are_no_reason():
    for value in ('a1b2c3d4e5f60718', '1234567890123456', 'some-alias,1234567890123456', '', None):
        assert name_not_text(value) is None
        assert name_not_text(value, 'artifact', 'some/_cmeta.yaml') is None


def test_the_reason_names_the_file_what_was_read_and_the_cure():
    meta = os.path.join('repo', 'log', 'by-hand', '_cmeta.yaml')

    # 16 digits read as a whole number are the 16 characters that were written: the cure shows them
    why = name_not_text(1234567890123456, 'artifact', meta)
    assert why == (f'the "artifact" key of {meta} is written without quotes and was read as a number - '
                   "write it in quotes: artifact: '1234567890123456'")

    # an octal or a binary reading: what was written is gone - it is said, and nothing is made up
    for value in (5744368105847, 10922, 12, 1.5e+300):
        why = name_not_text(value, 'category', meta)
        assert why == (f'the "category" key of {meta} is written without quotes and was read as the number {value}, '
                       'which is not what was written - write it in quotes there'), value

    # yes / no / on / off without quotes
    assert 'was read as the truth value True' in name_not_text(True, 'artifact', meta)
    # something that is no name at all
    assert name_not_text(['a'], 'artifact', meta) == f'the "artifact" key of {meta} must be text (alias, UID or alias,UID): it is a list'
    assert name_not_text({'a': 1}, 'artifact', meta).endswith('it is a mapping')

    # handed to a function, without a file
    why = name_not_text(1234567890123456)
    assert 'the number 1234567890123456 is not taken as one' in why and 'write it in quotes' in why


def test_the_parsers_answer_with_a_plain_error_and_never_convert():
    for value in (1234567890123456, 5744368105847, 1.5, True, ['a1b2c3d4e5f60718']):
        r = parse_cmeta_name(value)
        assert r['return'] == 1 and 'is not taken as one' in r['error'], (value, r)
        r = parse_cmeta_name(value, 'artifact')
        assert r['return'] == 1, (value, r)

        for parse in (parse_cmeta_obj, parse_cmeta_ref, parse_cmeta_ref_with_path):
            r = parse(value)
            assert r['return'] == 1 and 'is not taken as one' in r['error'], (parse.__name__, value, r)

        # (no error to give here: a value that is not text holds neither an alias nor a UID)
        assert split_cmeta_name(value) == ('', '')

    with pytest.raises(RuntimeError):
        parse_cmeta_obj(1234567890123456, fail_on_error=True)

    # text, a dict of parts and no name at all: as ever
    assert parse_cmeta_name('1234567890123456') == {'return': 0, 'name': {'uid': '1234567890123456'}}
    assert parse_cmeta_name('some-alias,1234567890123456') == {'return': 0, 'name': {'alias': 'some-alias', 'uid': '1234567890123456'}}
    assert parse_cmeta_name(None) == {'return': 0, 'name': {}}
    assert parse_cmeta_name({'alias': 'a'}) == {'return': 0, 'name': {'alias': 'a'}}
    assert parse_cmeta_obj(None) == {'return': 0, 'obj_parts': {}}
    assert parse_cmeta_ref(None) == {'return': 0, 'ref_parts': {}}
    assert parse_cmeta_ref_with_path({'artifact_alias': 'a'}) == {'return': 0, 'ref_parts': {'artifact_alias': 'a'}}
    assert parse_cmeta_ref_with_path(None)['return'] == 1
    assert split_cmeta_name('some-alias,1234567890123456') == ('some-alias', '1234567890123456')
    assert split_cmeta_name(None) == ('', '') and split_cmeta_name('') == ('', '')


# ---------------------------------------------------------------------------
# The index
# ---------------------------------------------------------------------------

def test_the_yaml_reader_hands_these_over_as_numbers():
    # (the ground of the tests below: what the reader cMeta uses makes of each)
    import yaml

    for written, read in READ_AS_A_NUMBER.items():
        assert yaml.safe_load('artifact: ' + written)['artifact'] == read and not isinstance(read, str)
    for written in STAY_TEXT:
        assert isinstance(yaml.safe_load('artifact: ' + written)['artifact'], str), written


def test_a_plug_leaves_the_one_artifact_out_says_why_and_indexes_everything_else(cm, tmp_path, capsys):
    access(cm, category='repo', command='list')          # the layout and the first index
    repo = make_repo(tmp_path, 'by-hand', '1111111111111111')

    hand_made(repo, 'good-one', 'aaaaaaaaaaaaaaaa')
    hand_made(repo, 'good-two', 'good-two,bbbbbbbbbbbbbbbb')
    hand_made(repo, 'quoted', "'1234567890123456'")
    broken = {}
    for n, written in enumerate(sorted(READ_AS_A_NUMBER)):
        broken[written] = hand_made(repo, 'number-%d' % n, written)

    capsys.readouterr()
    r = plug(cm, repo, con=True)
    out = capsys.readouterr().out
    assert r['return'] == 0, r

    # everything else is there, by alias and by UID
    assert found(cm) == ['good-one', 'good-two', 'quoted']
    assert set(indexed(tmp_path)) == {'aaaaaaaaaaaaaaaa', 'bbbbbbbbbbbbbbbb', '1234567890123456'}
    assert found(cm, '1234567890123456') == ['quoted']

    # each one left out is said with its file and the cure, where it is met and once more at the end
    lines = [line for line in out.splitlines() if line.startswith('cMeta warning: ')]
    for written, folder in broken.items():
        meta = str(folder / '_cmeta.yaml')
        said = [line for line in lines if meta in line]
        assert len(said) == 2 and len(set(said)) == 1, (written, out)
        assert 'the "artifact" key of ' + meta in said[0] and 'written without quotes' in said[0] and said[0].endswith(' - the artifact is left out'), said
        if len(written) == len(str(READ_AS_A_NUMBER[written])):
            assert f"write it in quotes: artifact: '{written}'" in said[0], said
        else:
            assert f'was read as the number {READ_AS_A_NUMBER[written]}, which is not what was written' in said[0], said
            assert written not in said[0], said
    assert any(f'{len(broken)} artifact(s) left out of the index' in line and 'cx repo reindex' in line for line in lines), out
    assert 'Traceback' not in out and "has no attribute 'strip'" not in out


def test_every_kind_of_run_goes_on_and_lists_what_it_left_out(cm, tmp_path, capsys):
    access(cm, category='repo', command='list')
    repo = make_repo(tmp_path, 'by-hand', '1111111111111111')
    hand_made(repo, 'good-one', 'aaaaaaaaaaaaaaaa')
    folder = hand_made(repo, 'a-number', '1234567890123456')
    assert plug(cm, repo)['return'] == 0

    def left_out(r):
        assert r['return'] == 0, r
        return [(d['category'], d['path'], d['file']) for d in r['not_indexed']]

    expected = [('log', str(folder), str(folder / '_cmeta.yaml'))]

    # the reindex of the repository, and the full one
    assert left_out(access(cm, category='repo', command='reindex', arg1='by-hand')) == expected
    assert left_out(access(cm, reindex=True)) == expected
    assert found(cm) == ['good-one']

    # quiet: nothing on the console, the list in the answer all the same
    capsys.readouterr()
    r = access(cm, reindex=True)
    assert capsys.readouterr().out.count('cMeta warning') == 0 and len(r['not_indexed']) == 1

    # the cure: quotes - and the reindex of that repository
    (folder / '_cmeta.yaml').write_text(f"artifact: '1234567890123456'\ncategory: {LOG}\n", encoding='utf-8')
    r = access(cm, category='repo', command='reindex', arg1='by-hand')
    assert left_out(r) == []
    assert found(cm) == ['a-number', 'good-one'] and indexed(tmp_path)['1234567890123456'] == str(folder)


def test_json_and_the_category_key(cm, tmp_path, capsys):
    access(cm, category='repo', command='list')
    repo = make_repo(tmp_path, 'by-hand', '1111111111111111')
    hand_made(repo, 'good-one', 'aaaaaaaaaaaaaaaa')
    in_json = hand_made(repo, 'in-json', None, name='_cmeta.json', text=json.dumps({'artifact': 1234567890123456, 'category': LOG}))
    no_category_text = hand_made(repo, 'category-number', 'cccccccccccccccc', category='4870763909304685')
    a_list = hand_made(repo, 'a-list', None, text=f'artifact:\n  - dddddddddddddddd\ncategory: {LOG}\n')
    not_keys = hand_made(repo, 'not-keys', None, text='- artifact\n- eeeeeeeeeeeeeeee\n')

    capsys.readouterr()
    r = plug(cm, repo, con=True)
    out = capsys.readouterr().out
    assert r['return'] == 0, r
    assert found(cm) == ['good-one']

    assert f'the "artifact" key of {in_json / "_cmeta.json"} is written without quotes and was read as a number' in out
    assert f'the "category" key of {no_category_text / "_cmeta.yaml"} is written without quotes and was read as a number' in out
    assert f'the "artifact" key of {a_list / "_cmeta.yaml"} must be text (alias, UID or alias,UID): it is a list' in out
    assert f'{not_keys / "_cmeta.yaml"} holds no keys (it is not a mapping)' in out


def test_a_category_whose_uid_was_read_as_a_number_is_left_out_and_the_run_goes_on(cm, tmp_path, capsys):
    access(cm, category='repo', command='list')
    repo = make_repo(tmp_path, 'by-hand', '1111111111111111')
    hand_made(repo, 'good-one', 'aaaaaaaaaaaaaaaa')

    # a category made by hand, its UID digits alone and without quotes - and an artifact of it
    category = repo / 'category' / 'my.kind'
    category.mkdir(parents=True)
    (category / '_cmeta.yaml').write_text('artifact: 1234567890123456\ncategory: category,dd9ea50e7f76467f\n', encoding='utf-8')
    thing = repo / 'my.kind' / 'a-thing'
    thing.mkdir(parents=True)
    (thing / '_cmeta.yaml').write_text("artifact: ffffffffffffffff\ncategory: 'my.kind,1234567890123456'\n", encoding='utf-8')

    capsys.readouterr()
    r = plug(cm, repo, con=True)
    out = capsys.readouterr().out
    assert r['return'] == 0, r
    assert found(cm) == ['good-one']

    meta = str(category / '_cmeta.yaml')
    assert f"the \"artifact\" key of {meta} is written without quotes and was read as a number - write it in quotes: artifact: '1234567890123456'" in out
    assert 'the category is left out of the index, and its artifacts with it' in out
    r = access(cm, category='category', command='find', arg1='my.kind')
    assert r['return'] == 16 or r.get('artifacts') == [], r

    # the cure
    (category / '_cmeta.yaml').write_text("artifact: '1234567890123456'\ncategory: category,dd9ea50e7f76467f\n", encoding='utf-8')
    r = access(cm, category='repo', command='reindex', arg1='by-hand')
    assert r['return'] == 0 and r['not_indexed'] == [], r
    r = access(cm, category='my.kind', command='find', arg1='a-thing')
    assert r['return'] == 0 and len(r['artifacts']) == 1, r


def test_a_repository_whose_own_uid_was_read_as_a_number_is_left_out_and_stays_registered(cm, tmp_path, capsys):
    access(cm, category='repo', command='list')
    good = make_repo(tmp_path, 'good', '1111111111111111')
    hand_made(good, 'good-one', 'aaaaaaaaaaaaaaaa')
    assert plug(cm, good)['return'] == 0

    # a repository that was plugged, and whose _cmr.yaml is then edited by hand: its UID alone, digits, no quotes
    later = make_repo(tmp_path, 'later', '2222222222222222')
    hand_made(later, 'later-one', 'bbbbbbbbbbbbbbbb')
    assert plug(cm, later)['return'] == 0
    assert found(cm) == ['good-one', 'later-one']
    (later / '_cmr.yaml').write_text('artifact: 2222222222222222\ncategory: repo,f4f792ab40c7498f\n', encoding='utf-8')

    capsys.readouterr()
    r = access(cm, reindex=True, con=True)
    out = capsys.readouterr().out
    assert r['return'] == 0, r
    assert found(cm) == ['good-one']

    meta = str(later / '_cmr.yaml')
    assert f'the "artifact" key of {meta} is written without quotes and was read as a number' in out
    assert 'a repository is named there by its alias and its UID: artifact: <alias>,<UID>' in out
    assert 'it stays registered and is left out of the index' in out

    # the UID alone in quotes is text, and still no name of a repository: left out with the reason, no Python error
    (later / '_cmr.yaml').write_text("artifact: '2222222222222222'\ncategory: repo,f4f792ab40c7498f\n", encoding='utf-8')
    capsys.readouterr()
    r = access(cm, category='repo', command='reindex', arg1=str(later), con=True)
    out = capsys.readouterr().out
    assert f'the "artifact" key of {meta} does not name the repository (a repository is named there by its alias and its UID' in out, (r, out)
    assert found(cm) == ['good-one']

    # the cure - its alias and its UID - and the reindex of that repository bring it back
    (later / '_cmr.yaml').write_text("artifact: later,2222222222222222\ncategory: repo,f4f792ab40c7498f\n", encoding='utf-8')
    r = access(cm, category='repo', command='reindex', arg1=str(later))
    assert r['return'] == 0, r
    assert found(cm) == ['good-one', 'later-one']


def test_one_artifact_asked_for_by_name_says_why_it_is_not_taken(cm, tmp_path):
    access(cm, category='repo', command='list')
    repo = make_repo(tmp_path, 'by-hand', '1111111111111111')
    assert plug(cm, repo)['return'] == 0
    folder = hand_made(repo, 'a-number', '1234567890123456')

    # the reindex of that one artifact: not found - and why
    r = access(cm, category='log', command='reindex', arg1='by-hand:a-number')
    assert r['return'] == 16, r
    assert 'not found in the index or on disk' in r['error'] and 'written without quotes and was read as a number' in r['error'], r
    assert str(folder / '_cmeta.yaml') in r['error'], r

    # the index of a hand-made folder: refused with the file and the cure, never under a number turned into a UID
    r = access(cm, category='log', command='index', arg1='by-hand:a-number')
    assert r['return'] == 1 and "write it in quotes: artifact: '1234567890123456'" in r['error'], r
    assert found(cm) == []

    (folder / '_cmeta.yaml').write_text(f"artifact: '1234567890123456'\ncategory: {LOG}\n", encoding='utf-8')
    r = access(cm, category='log', command='index', arg1='by-hand:a-number')
    assert r['return'] == 0, r
    assert found(cm) == ['a-number'] and indexed(tmp_path)['1234567890123456'] == str(folder)


def test_a_name_that_is_not_text_handed_to_a_command_is_a_plain_error(cm):
    access(cm, category='repo', command='list')
    for request in ({'category': 'log', 'command': 'find', 'arg1': 1234567890123456},
                    {'category': 'log', 'command': 'create', 'arg1': 1234567890123456},
                    {'category': 'log', 'command': 'read', 'arg1': 5744368105847},
                    {'category': 1234567890123456, 'command': 'find', 'arg1': '*'}):
        r = cm.access(dict(request, con=False))
        assert r['return'] > 0 and 'Traceback' not in str(r.get('error')), (request, r)
        assert "has no attribute" not in str(r.get('error')), (request, r)


def test_the_command_line_goes_on_with_a_notice_and_exits_0(cm, tmp_path):
    access(cm, category='repo', command='list')
    repo = make_repo(tmp_path, 'by-hand', '1111111111111111')
    hand_made(repo, 'good-one', 'aaaaaaaaaaaaaaaa')
    folder = hand_made(repo, 'a-number', '0123456701234567')

    env = dict(os.environ, CMETA_HOME=str(tmp_path))
    for var in ('CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX'):
        env.pop(var, None)

    def cx(*args):
        p = subprocess.run([sys.executable, '-m', 'cmeta', *args], env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
        return p.returncode, p.stdout.decode('utf-8', 'replace')

    for args in (('repo', 'plug', str(repo)), ('--reindex',), ('repo', 'reindex', 'by-hand')):
        code, out = cx(*args)
        assert code == 0, (args, out)
        assert 'Traceback' not in out and "has no attribute 'strip'" not in out, (args, out)
        assert str(folder / '_cmeta.yaml') in out and 'was read as the number 5744368105847, which is not what was written' in out, (args, out)
        assert '1 artifact(s) left out of the index' in out, (args, out)

    code, out = cx('log', 'find', 'good-one')
    assert code == 0 and 'good-one' in out, out
    code, out = cx('log', 'find', 'a-number')
    assert code != 0, out
