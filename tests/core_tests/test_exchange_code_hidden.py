"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

What of a file is plain data (cmeta.exchange_data), where the part that runs is hard to see: behind a sign in quotes, in a name
beside the usual one, in a line that changes what the engine does - and a file that would hold the look for minutes.

    python -m pytest test_exchange_code_hidden.py -q -p no:cacheprovider
"""

import subprocess
import sys

import pytest

from cmeta import protected as pr
from cmeta.exchange_data import code_in, looked_into
from exchange_copies import Copies, SealedCopies, DESC, left, moved


@pytest.mark.parametrize('ending', ['md', 'rst', 'adoc'])
@pytest.mark.parametrize('text', ['<img title=">" src=x onerror=y()>', "<img alt='a > b' src=x onerror=y()>", '<svg data-x="<" onload=y()>', '<img src=x onerror=y()>',
                                  '.. raw:: html\n\n   <script>x</script>\n'])
def test_a_script_in_a_page_of_text(ending, text):
    assert code_in('report/p1/notes.' + ending, text.encode())


@pytest.mark.parametrize('text', ['a < b and "c > d", one = 1, only = 2\n', '<b title="x > y">words</b>\n', '`<name>` = the "name" of the entry\n'])
def test_words_that_only_look_like_it(text):
    assert code_in('report/p1/notes.md', text.encode()) == ''


@pytest.mark.parametrize('ending', ['txt', 'csv', 'log'])
def test_a_plain_text_is_not_looked_into(ending):
    """(As the documentation says: no program shows such a file as a page.)"""
    assert not looked_into('report/p1/notes.' + ending) and code_in('report/p1/notes.' + ending, b'<script>x</script>') == ''


@pytest.mark.parametrize('name, runs', [('CLAUDE.local.md', True), ('AGENTS.override.md', True), ('claude-notes.md', False), ('agents-we-met.md', False)])
def test_a_file_that_an_ai_tool_goes_by(name, runs):
    assert bool(code_in('report/p1/' + name, b'words\n')) == runs


@pytest.mark.parametrize('place, line, said', [
    ('report/p1/_cmeta.yaml', 'migrated_to: p2,2222222222222222', True), ('report/p1/_cmeta.json', '{"migrated_to": "p2,2222222222222222"}', True),
    ('report/p1/_cmeta.sealed.fpk', 'migrated_to: p2,2222222222222222', True), ('report/p1/_desc.yaml', 'migrated_to: another house', False),
    ('_cmr.yaml', 'lock: soft', True), ('report/p1/_desc.yaml', 'lock: soft', False), ('report/p1/data.yaml', 'lock: soft', False)])
def test_a_line_that_changes_what_the_engine_does(place, line, said):
    assert ('migrated_to' in code_in(place, line.encode()) or 'lock' in code_in(place, line.encode())) == said
    assert code_in(place, line.encode(), line.encode()) == ''                  # (the other side says it already)


def test_a_line_that_was_changed_or_taken_out_is_said_too(tmp_path):
    META = 'report/p1/_cmeta.yaml'
    c = Copies(tmp_path)
    c.w('a', META, c.r('a', META) + 'migrated_to: p2,2222222222222222\n')
    c.w('b', META, c.r('a', META))
    c.x('a', 'b')
    c.w('a', '_cmr.yaml', c.r('a', '_cmr.yaml') + 'lock: soft\n')
    c.w('b', META, c.r('b', META).replace('p2,2222222222222222', 'p3,3333333333333333'))
    r = c.x('a', 'b')
    assert r['moved'] == [] and left(r) == [('_cmr.yaml', 'code'), (META, 'code')] and all(x['why'].endswith((': lock', ': migrated_to')) for x in r['left'])
    c.w('b', META, c.r('b', META).replace('migrated_to: p3,3333333333333333\n', ''))
    assert (META, 'code') in left(c.x('a', 'b'))
    assert moved(c.x('a', 'b', take_code = True)) == [('here', 'newer', META), ('there', 'newer', '_cmr.yaml')]


@pytest.mark.parametrize('name, first, part', [('x.svg', b'', b'<!doctype '), ('x.pdf', b'%PDF', b'stream\n')], ids = ['picture', 'pdf'])
def test_a_small_file_does_not_hold_the_run(name, first, part):
    """(Looked for from each place to the end of the file, this took minutes for one megabyte. In a process of its own: it can be ended.)"""
    subprocess.run([sys.executable, '-c', 'from cmeta.exchange_data import code_in\ncode_in("report/p1/%s", %r + %r * 100000)' % (name, first, part)], check = True, timeout = 60)


@pytest.mark.parametrize('inside', [b'<!DOCTYPE svg [ <!ATTLIST svg onload CDATA "x()"> ]>', b'<!DOCTYPE svg PUBLIC "a" "b" [\n<!ENTITY x "y"> ]>'])
def test_a_picture_with_a_definition_of_its_own(inside):
    assert code_in('report/p1/x.svg', inside + b'<svg xmlns="http://www.w3.org/2000/svg"/>')


def test_a_pdf_whose_words_stand_between_and_after_its_packed_parts():
    part = b'1 0 obj <</Length 3>>\nstream\nabc\nendstream\nendobj\n'
    assert code_in('report/p1/x.pdf', b'%PDF-1.7\n' + part * 3) == ''
    for data in (part + b'<</JavaScript 2 0 R>>' + part, part + part + b'<</OpenAction 1 0 R /JS (x)>>', b'stream\nno end <</Launch 1>>'):
        assert 'runs' in code_in('report/p1/x.pdf', b'%PDF-1.7\n' + data)


@pytest.mark.skipif(not pr.sodium_ok(), reason = 'no libsodium on this Python')
@pytest.mark.parametrize('strict', [False, True], ids = ['protected', 'only-sealed'])
def test_a_look_before_anything_moves_says_what_a_run_without_the_key_does_not_see(tmp_path, strict):
    c = SealedCopies(tmp_path, strict = strict)
    c.x('a', 'b')
    c.w('a', DESC, 'about: first\nuses: [made-up]\n')
    r = c.x('a', 'b', dry_run = True)
    assert left(r) == [(DESC + '.fpk', 'code')] and 'uses' in r['left'][0]['why'] and r['not_looked_into'] == []
    r = c.x('a', 'b', key = None, dry_run = True)
    assert r['not_looked_into'] == [DESC + '.fpk'] and c.r('b', DESC) == 'about: first\n'
    r = c.x('a', 'b', key = None)
    assert r['not_looked_into'] == [DESC + '.fpk'] and 'uses' in c.r('b', DESC)
    r = c.x('a', 'b')
    assert r['not_looked_into'] == [] and r['left'] == [] and r['notes'] == []      # (nothing differs any more: nobody says that it will be looked at later)
