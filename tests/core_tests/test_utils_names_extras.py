"""
Tests for cmeta.utils.names helpers that aren't covered by the existing
parse_cmeta_name / _obj / _ref suites.

cMeta author and developer: (C) 2025-2026 Grigori Fursin

See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import pytest

from cmeta.utils.names import (
    generate_cmeta_uid,
    is_valid_cmeta_uid,
    is_valid_cmeta_alias,
    is_valid_category_alias,
    parse_cmeta_name,
    parse_cmeta_obj,
    parse_cmeta_ref,
    parse_cmeta_ref_with_path,
    restore_cmeta_ref,
    get_sort_key_cmeta_obj_alias_or_uid,
    uid_reads_as_number,
)


# ---------------------------------------------------------------------------
# UID generation / validation
# ---------------------------------------------------------------------------

def test_generate_cmeta_uid_is_16_hex_chars():
    uid = generate_cmeta_uid()
    assert len(uid) == 16
    assert all(c in '0123456789abcdef' for c in uid)


def test_generate_cmeta_uid_uniqueness_across_batch():
    seen = {generate_cmeta_uid() for _ in range(100)}
    assert len(seen) == 100


@pytest.mark.parametrize("uid,number", [
    ("f4f792ab40c7498f", False),          # letters among the digits: the usual case
    ("1234567890123456", True),           # digits alone: a number for YAML and JSON
    ("9876543210987654", True),
    ("0123456701234567", True),           # ... an octal number for YAML 1.1: what was written is gone
    ("0123456789012345", True),           # (text for YAML 1.1, a number for others)
    ("1234567890e12345", True),           # digits, one e, digits: an exponent for JSON and other YAML libraries
    ("1e23456789012345", True),
    ("1234567890E12345", True),
    ("0b10101010101010", True),           # a binary number for YAML 1.1
    ("0B10101010101010", True),
    ("123456789012345e", False),          # an e at the end is no exponent
    ("e123456789012345", False),
    ("12345e6789e12345", False),          # two e
    ("0b10101010101012", False),          # 0b and a 2
    ("1b10101010101010", False),
    ("123456789012345a", False),
    ("abcdefabcdefabcd", False),
    ("", False),
])
def test_uid_reads_as_number(uid, number):
    assert uid_reads_as_number(uid) is number


def test_uid_reads_as_number_takes_text_only():
    for value in (None, 1234567890123456, 1.5, ['1234567890123456']):
        assert uid_reads_as_number(value) is False


def test_the_shapes_are_the_ones_the_yaml_reader_changes():
    # what the YAML reader cMeta uses makes of `artifact: <UID>` written without quotes: every UID it hands over as
    # something else than the text that was written has one of the shapes (the shapes name more: what JSON and the
    # YAML libraries of other languages read as a number)
    import yaml

    for uid in ("1234567890123456", "9876543210987654", "0123456701234567", "0b10101010101010"):
        read = yaml.safe_load('artifact: ' + uid)['artifact']
        assert not isinstance(read, str) and uid_reads_as_number(uid), uid
    for uid in ("f4f792ab40c7498f", "123456789012345e", "0b10101010101012", "abcdefabcdefabcd"):
        assert yaml.safe_load('artifact: ' + uid)['artifact'] == uid and not uid_reads_as_number(uid), uid


def test_a_new_uid_is_never_one_that_reads_as_a_number(monkeypatch):
    import uuid

    import cmeta.utils.names as names

    # the draws: three that a reader takes for a number, then one that stays text
    draws = iter(['1234567890123456', '1234567890e12345', '0b10101010101010', 'f4f792ab40c7498f', 'aaaaaaaaaaaaaaaa'])

    class Drawn:
        def __init__(self, text):
            self.hex = text + '0' * 16

    monkeypatch.setattr(names.uuid, 'uuid4', lambda: Drawn(next(draws)))
    assert generate_cmeta_uid() == 'f4f792ab40c7498f'
    assert generate_cmeta_uid() == 'aaaaaaaaaaaaaaaa'
    monkeypatch.undo()

    # ... and with the real draws: valid, and none with such a shape
    for _ in range(20000):
        uid = generate_cmeta_uid()
        assert is_valid_cmeta_uid(uid) and not uid_reads_as_number(uid), uid


def test_a_uid_with_such_a_shape_that_exists_stays_valid():
    # nothing existing changes: the UIDs of today are valid, cMeta writes such a one in quotes
    import yaml

    for uid in ("1234567890123456", "0123456701234567", "0b10101010101010"):
        assert is_valid_cmeta_uid(uid)
        assert parse_cmeta_name('some-alias,' + uid) == {'return': 0, 'name': {'alias': 'some-alias', 'uid': uid.lower()}}
        assert yaml.safe_load(yaml.safe_dump({'artifact': uid}))['artifact'] == uid


@pytest.mark.parametrize("uid,ok", [
    ("f4f792ab40c7498f", True),
    ("F4F792AB40C7498F", True),          # case-insensitive
    ("f4f792ab40c7498",  False),          # 15 chars
    ("f4f792ab40c7498ff", False),         # 17 chars
    ("g4f792ab40c7498f", False),          # non-hex
    ("",                 False),
])
def test_is_valid_cmeta_uid(uid, ok):
    assert is_valid_cmeta_uid(uid) == ok


# ---------------------------------------------------------------------------
# Alias validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("alias", ['ok', 'ok-alias', 'ok_alias', 'ok.alias', 'A-Z-0-9'])
def test_is_valid_cmeta_alias_accepts(alias):
    r = is_valid_cmeta_alias(alias)
    assert r == {'return': 0}


@pytest.mark.parametrize("alias,fragment", [
    ('bad/alias', 'Invalid characters'),
    ('bad\\alias', 'Invalid characters'),
    ('bad*alias', 'Invalid characters'),
    (' padded ', 'leading/trailing spaces'),
])
def test_is_valid_cmeta_alias_rejects(alias, fragment):
    r = is_valid_cmeta_alias(alias)
    assert r['return'] == 1
    assert fragment in r['error']


@pytest.mark.parametrize("alias,ok", [
    ('lowercase', True),
    ('with-dashes', True),
    ('MixedCase', False),
    ('has space', False),
    ('.hidden',   False),
    ('trailing.', False),
    ('con',       False),      # Windows reserved
    ('lpt1',      False),
    ('nul',       False),
    ('con.txt',   False),      # reserved base name
])
def test_is_valid_category_alias(alias, ok):
    r = is_valid_category_alias(alias)
    if ok:
        assert r == {'return': 0}
    else:
        assert r['return'] == 1


# ---------------------------------------------------------------------------
# UID takes precedence when both alias and UID are present
# ---------------------------------------------------------------------------

def test_parse_name_extracts_both_alias_and_uid():
    r = parse_cmeta_name('myalias,f4f792ab40c7498f')
    assert r['return'] == 0
    assert r['name'] == {'alias': 'myalias', 'uid': 'f4f792ab40c7498f'}


def test_parse_name_lowercases_uid():
    r = parse_cmeta_name('myalias,F4F792AB40C7498F')
    assert r['name']['uid'] == 'f4f792ab40c7498f'


def test_alias_that_looks_like_uid_is_rejected():
    r = parse_cmeta_name('f4f792ab40c7498f,f4f792ab40c7498f')
    assert r['return'] == 1
    assert "alias can't be a UID" in r['error']


# ---------------------------------------------------------------------------
# parse_cmeta_obj — edge cases
# ---------------------------------------------------------------------------

def test_parse_cmeta_obj_double_colon_is_error():
    r = parse_cmeta_obj('cat::art')
    assert r['return'] == 1
    assert 'must not have ::' in r['error']


def test_parse_cmeta_obj_pass_through_dict():
    d = {'alias': 'a', 'uid': None}
    r = parse_cmeta_obj(d)
    assert r == {'return': 0, 'obj_parts': d}


# ---------------------------------------------------------------------------
# parse_cmeta_ref
# ---------------------------------------------------------------------------

def test_parse_cmeta_ref_missing_separator_errors_by_default():
    r = parse_cmeta_ref('artname')
    assert r['return'] == 1
    assert 'must have ::' in r['error']


def test_parse_cmeta_ref_do_not_fail_if_no_sep():
    r = parse_cmeta_ref('artname', do_not_fail_if_no_sep=True)
    assert r['return'] == 0

    # No category info, just artifact
    assert r['ref_parts'] == {'artifact_alias': 'artname'}


def test_parse_cmeta_ref_none_yields_empty():
    r = parse_cmeta_ref(None)
    assert r == {'return': 0, 'ref_parts': {}}


def test_restore_cmeta_ref_errors_when_artifact_present_but_no_category():
    r = restore_cmeta_ref({'artifact_alias': 'a'})
    assert r['return'] == 1


def test_restore_cmeta_ref_category_only_produces_trailing_sep():
    r = restore_cmeta_ref({'category_alias': 'cat', 'category_uid': 'f4f792ab40c7498f'})
    assert r['return'] == 0
    assert r['ref'] == 'cat,f4f792ab40c7498f::'


# ---------------------------------------------------------------------------
# parse_cmeta_ref_with_path
# ---------------------------------------------------------------------------

def test_parse_cmeta_ref_with_path_extracts_trailing_path():
    r = parse_cmeta_ref_with_path('category,dd9ea50e7f76467f::repo,f4f792ab40c7498f/sub/file.txt')
    assert r['return'] == 0
    assert r['ref_parts']['category_alias'] == 'category'
    assert r['ref_parts']['artifact_alias'] == 'repo'
    assert r['path'] == 'sub/file.txt'


def test_parse_cmeta_ref_with_path_without_extra_path():
    r = parse_cmeta_ref_with_path('cat::art')
    assert r['return'] == 0
    assert 'path' not in r


def test_parse_cmeta_ref_with_path_missing_sep_errors():
    r = parse_cmeta_ref_with_path('artonly')
    assert r['return'] == 1


# ---------------------------------------------------------------------------
# get_sort_key_cmeta_obj_alias_or_uid
# ---------------------------------------------------------------------------

def test_sort_key_prefers_lowercase_alias():
    item = {'cmeta_ref_parts': {'artifact_alias_lowercase': 'foo',
                                'artifact_alias': 'FOO',
                                'artifact_uid': 'abcd1234abcd1234'}}
    assert get_sort_key_cmeta_obj_alias_or_uid(item) == 'foo'


def test_sort_key_falls_back_to_alias_then_uid():
    a = {'cmeta_ref_parts': {'artifact_alias': 'Foo'}}
    b = {'cmeta_ref_parts': {'artifact_uid': 'abcd1234abcd1234'}}
    assert get_sort_key_cmeta_obj_alias_or_uid(a) == 'Foo'
    assert get_sort_key_cmeta_obj_alias_or_uid(b) == 'abcd1234abcd1234'
