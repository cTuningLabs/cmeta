"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

What of a file is plain data (cmeta.exchange_data), the question that `cx repo exchange` asks before a file goes into the
other copy: a list of what is let in. Everything else is said and left until a person takes it on a word.

    python -m pytest test_exchange_data_or_code.py -q -p no:cacheprovider
"""

import io
import json
import zipfile
import zlib

import pytest

from cmeta import exchange_data as xd
from exchange_copies import Copies, DESC, left, moved, write

A = 'report/one/'


@pytest.mark.parametrize('place', '''report/one/letter.txt report/one/README.md report/one/LICENSE report/one/table.csv report/one/data.json report/one/facts.yaml
    report/one/lines.jsonl report/one/picture.PNG report/one/photo.jpeg report/one/film.mp4 report/one/talk.pdf report/one/letter.docx report/one/weights.safetensors
    report/one/table.parquet report/one/_cmeta.yaml report/one/_desc.yaml report/one/ck/20260301/facts.yaml report/one/letter.txt.fpk README.md
    .gitignore .gitattributes report/one/files/action-items.yaml report/one/files/requirements.md'''.split())
def test_known_as_plain_data_by_its_name(place):
    assert xd.by_name(place) == ''


@pytest.mark.parametrize('place', '''report/one/run.py report/one/run.py.fpk report/one/analysis.ipynb report/one/page.html report/one/page.xhtml report/one/model.R
    report/one/model.pt report/one/model.pkl report/one/model.h5 report/one/x.pth report/one/requirements.txt report/one/requirements-dev.txt report/one/dev-requirements.txt
    report/one/constraints.txt report/one/pyproject.toml report/one/setup.cfg report/one/Makefile report/one/Dockerfile report/one/package.json
    report/one/tasks.json report/one/docker-compose.yml report/one/environment.yml report/one/action.yml report/one/CLAUDE.md report/one/AGENTS.md
    report/one/SKILL.md report/one/review.prompt.md report/one/sheet.xlsm report/one/letter.docm report/one/x.reg report/one/x.lnk report/one/x.url
    report/one/x.bat report/one/x.PS1 report/one/x.unknown report/one/noending report/one/.vscode/data.json report/one/.env .github/workflows/x.yml
    report/one/data.toml report/one/data.ini report/one/archive.zip report/one/x.tar.gz report/one/x.svgz
    category/demo/_desc.yaml category/demo/notes.md config/one/data.json cache/one/data.json protection.key/one/_cmeta.yaml protection/one/_desc.yaml
    Config/one/data.json CATEGORY/one/_cmeta.yaml task/one/_desc.yaml tool/one/_desc.yaml program/one/_desc.yaml script/one/_desc.yaml skill/one/notes.md prompt/one/prompt.txt'''.split())
def test_everything_else_waits_for_a_word(place):
    assert xd.by_name(place) != ''
    assert xd.code_in(place, b'') != '' and xd.code_in(place, None) != ''


def test_the_folder_of_the_content_is_set_aside():
    assert xd.by_name('content/category/demo/notes.md', 'content/') == 'the definition of a category'
    assert xd.by_name('content/report/one/notes.md', 'content/') == ''


@pytest.mark.parametrize('first', [b'#!/bin/sh\n', b'MZ\x90\0', b'\x7fELF', b'\x80\x04\x95'])
def test_the_first_bytes_count(first):
    assert xd.code_in(A + 'notes.txt', first + b'...') == 'a file of code by its first bytes'


# --- what a YAML or JSON file says

@pytest.mark.parametrize('line', ['cmd: x', 'uses: [{task: x}]', 'steps: [x]', 'post_install: x', 'url: https://example.org/x.zip', 'download_url: x', 'last_api_version: 2',
                                  'sensitivity: open', 'key_file: x', 'a: {b: [{run_script: x}]}', 'inherits: x', 'env: {A: b}', 'buildCommand: x', 'import: x', 'shell: yes'])
def test_a_line_of_a_descriptor_that_says_what_runs(line):
    for name in ('_desc.yaml', '_cmeta.yaml', '_cmr.yaml', '_cmeta.sealed.fpk'):
        place = name if name == '_cmr.yaml' else A + name
        assert 'lines that say what runs' in xd.code_in(place, ('about: x\n%s\n' % line).encode())
        both = ('about: other words\n%s\n' % line).encode()
        assert xd.code_in(place, ('about: x\n%s\n' % line).encode(), both) == ''           # (they are there already: only the words are new)
        assert xd.code_in(place, b'about: x\n', both) != ''                               # (a line that goes counts as well)


@pytest.mark.parametrize('text, runs', [('cmd: x', True), ('hooks: {a: b}', True), ('a: [{entrypoint: x}]', True), ('{apiVersion: v1, kind: Pod}', True), ('build_command: x', True),
                                        ('task: summarize\nurl: https://example.org\npackages: 8\nsteps: 5', False), ('runner_up: x', False), ('command: ""', False)])
def test_in_any_other_yaml_file_the_words_of_data_are_data(text, runs):
    assert bool(xd.code_in(A + 'facts.yaml', text.encode())) is runs
    assert xd.code_in(A + 'facts.yaml', b'generator: {script: x}') != '' and xd.code_in(A + '_cmeta.yaml', b'generator: {script: x}') == ''


def test_what_cannot_be_read_is_not_known_as_data():
    for place, data in ((A + 'x.yaml', b'a: [b'), (A + 'x.json', b'{'), (A + 'x.yaml', b'\xff\xfe'), (A + 'x.yaml', b'!!python/object/apply:os.system [x]'),
                        (A + 'x.jsonl', b'{"a": 1}\nx\n')):
        assert 'cannot be read' in xd.code_in(place, data)
    assert xd.code_in(A + 'x.jsonl', b'{"a": 1}\n\n{"b": 2}\n') == '' and xd.code_in(A + 'x.jsonl', b'{"a": 1}\n{"cmd": "x"}\n') != ''


def test_a_file_of_few_bytes_that_says_very_much_ends():
    text = 'a0: &a0 [x, x, x, x, x, x, x, x, x, x]\n' + ''.join('a%d: &a%d [%s]\n' % (n, n, ', '.join(['*a%d' % (n - 1)] * 10)) for n in range(1, 12))
    assert xd.code_in(A + 'x.yaml', text.encode()) == ''                      # (no line that says what runs: each part is looked at once)
    assert 'cannot be read' in xd.code_in(A + 'x.yaml', (text + 'cmd: *a11\n').encode())
    assert 'cannot be read' in xd.code_in(A + 'x.yaml', b'cmd: &a [*a]\n') and 'cannot be read' in xd.code_in(A + 'x.json', b'[' * 100000)


# --- texts, pictures, documents

SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0L1 1"/>%s</svg>'


@pytest.mark.parametrize('inside', [b'<script>x()</script>', b'<g onclick="x()"/>', b'<a href="javascript:x()">y</a>', b'<a href="java&#115;cript:x()">y</a>', b'<foreignObject/>',
                                    b'<image href="data:text/html,x"/>', b'<animate attributeName="href" to="x"/>', b'<s:script xmlns:s="http://www.w3.org/2000/svg"/>'])
def test_a_picture_that_runs(inside):
    assert xd.code_in(A + 'x.svg', SVG % b'') == '' and xd.code_in(A + 'x.svg', SVG % inside) != ''


@pytest.mark.parametrize('text, runs', [('# a title\nwords <b>and</b>\n<script>x()</script>\n', True), ('[x](javascript:y())', True), ('<iframe src="x">', True), ('<img src=x onerror=y()>', True),
                                        ('a text on JavaScript: what it is', False), ('<img src="x.png" width=5> a < b, onward = 3', False), ('```js\nx()\n```', False)])
def test_a_page_of_text(text, runs):
    assert bool(xd.code_in(A + 'x.md', text.encode())) is runs


def office(**parts):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<Types/>')
        for name, data in parts.items():
            z.writestr(name.replace('__', '/').replace('_x', '.x').replace('_b', '.b').replace('_r', '.r'), data)
    return out.getvalue()


def test_an_office_document():
    assert xd.code_in(A + 'x.docx', office(word__document_xml = '<w>words</w>')) == ''
    assert 'macros' in xd.code_in(A + 'x.docx', office(word__vbaProject_bin = 'x'))
    assert 'macros' in xd.code_in(A + 'x.xlsx', office(xl__embeddings__one_bin = 'x'))
    assert 'starts something' in xd.code_in(A + 'x.docx', office(word__document_xml = '<w:instrText>DDEAUTO x y</w:instrText>'))
    assert 'somewhere else' in xd.code_in(A + 'x.docx', office(word___rels__settings_xml_rels = '<R Type="x/attachedTemplate" Target="http://example.org/x.dotm" TargetMode="External"/>'))
    assert 'cannot be looked into' in xd.code_in(A + 'x.docx', b'no document')


def test_a_pdf():
    plain = b'%PDF-1.7\n1 0 obj <</Type /Catalog>> endobj\n5 0 obj <</Length 9>> stream\n/JS /Launch\nendstream endobj\n'
    assert xd.code_in(A + 'x.pdf', plain) == ''
    assert '/JavaScript' in xd.code_in(A + 'x.pdf', plain + b'2 0 obj <</OpenAction <</S /JavaScript>>>> endobj')
    assert '/JavaScript' in xd.code_in(A + 'x.pdf', plain + b'2 0 obj <</OpenAction <</S /Java#53cript>>>> endobj')
    packed = b'3 0 obj <</Type /ObjStm /Filter /FlateDecode>> stream\n%s\nendstream endobj\n'
    assert '/Launch' in xd.code_in(A + 'x.pdf', plain + packed % zlib.compress(b'<</S /Launch>>'))
    assert 'cannot be looked into' in xd.code_in(A + 'x.pdf', plain + packed % b'no zlib')
    assert 'locked' in xd.code_in(A + 'x.pdf', plain + b'trailer <</Encrypt 5 0 R>>') and xd.code_in(A + 'x.pdf', b'<script>') != ''


@pytest.mark.parametrize('kind, plain', [
    ("'<f8'", True), ("'|S20'", True), ("'<M8[ns]'", True), ("[('Obs', '<f8'), ('at', [('x', '<i4', (2,))])]", True),
    ("'|O'", False), ("'O'", False), ("'object'", False), ("'<i4,O'", False), ("[('a', '<f8'), ('b', [('c', '|O')])]", False),
    ("[('%s', '<f8'), ('b', '|O')]" % ('a' * 5000), False), ("__import__('os')", False)])
def test_an_array_of_objects_is_a_pickle(kind, plain):
    head = ("{'descr': %s, 'fortran_order': False, 'shape': (1,), }\n" % kind).encode()
    for start in (b'\x01\0' + len(head).to_bytes(2, 'little'), b'\x02\0' + len(head).to_bytes(4, 'little')):
        assert (xd.code_in(A + 'x.npy', b'\x93NUMPY' + start + head + b'\0' * 8) == '') is plain
    assert xd.code_in(A + 'x.npy', head) != ''


# --- in an exchange

def test_what_is_left_is_said_and_moves_on_a_word(tmp_path):
    c = Copies(tmp_path)
    c.x('a', 'b')
    new = {'report/p1/analysis.ipynb': '{"cells": []}', 'report/p1/page.html': '<script>x()</script>', 'report/p1/requirements.txt': 'x\n', 'report/p1/x.toml': 'a = 1\n',
           'report/p1/letter.txt': 'words\n'}
    for place, text in new.items():
        write(c.root['b'], place, text)
    c.w('b', DESC, 'about: first\nurl: https://example.org/x\n')
    c.w('b', 'report/p2/_desc.yaml', 'about: second\n')
    r = c.x('a', 'b')
    assert moved(r) == [('here', 'new', 'report/p1/letter.txt'), ('here', 'newer', 'report/p2/_desc.yaml')]
    assert left(r, 'code') == sorted([DESC] + [p for p in new if p != 'report/p1/letter.txt']) and all(x['why'] for x in r['left'])
    r = c.x('a', 'b', take_code = True, only = ['report/p1/page.html', DESC])
    assert moved(r) == [('here', 'new', 'report/p1/page.html'), ('here', 'newer', DESC)]
    assert json.loads(json.dumps(r)) == r
