"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

What the artifact page (cserver.cref) makes of a text that somebody else wrote: README.md, _info.md, a note. The
reader draws Markdown with tags of its own and nothing else - whatever the text holds stays text. Until 0.48.1 a
step of a line read the tags an earlier step had made: an address in the alternative text of an image became a link
inside that attribute, the link's quotes ended it, and what followed in the address became attributes of the image
(an event handler among them, run in the browser of whoever opened the page or the panel of the knowledge browser);
bold and italic marks inside an address changed the address; a reference in an address or an alternative text put
a tag into the attribute; a typed character of the reader's own tokens made the page fail.

The reader is called in-process (no server, no browser); its output is read with html.parser against the list of
tags and attributes it makes, and against their exact written form. The last test goes through a fresh <CMETA_HOME>
in tmp_path: the page of an artifact and the texts the panel of the knowledge browser is handed.
"""

import html.parser
import importlib.util
import os
import random
import re
import types

import pytest

import cmeta
from cmeta import CMeta

READER = os.path.join(os.path.dirname(os.path.abspath(cmeta.__file__)), 'internal-repo', 'category', 'cserver.cref', 'api', 'v1.py')
UID = '0123456789abcdef'
RUN = 'window.made_up=1'                     # what a handler of the writer would run
WIKILINKS = {'known': '{{{log::known,%s}}}' % UID}

# The tags the reader makes, and their written form: what is left of a page after them holds no <, > or "
PLAIN = ('p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'pre', 'code', 'blockquote', 'table', 'thead', 'tbody', 'tr',
         'th', 'td', 'strong', 'em')
ATTRIBUTES = {'a': ('href', 'class'), 'img': ('src', 'alt'), 'span': ('class',)}
WRITTEN = re.compile(r'<(?:/(?:%s|a|span)|(?:%s|hr)|a href="[^"<>]*"|a class="cxr-cref" href="[^"<>]*"'
                     r'|img src="[^"<>]*" alt="[^"<>]*"|span class="cxr-wiki")>' % ('|'.join(PLAIN), '|'.join(PLAIN)))
ADDRESS = re.compile(r'(?:https?://|mailto:|/|\./|\.\./|#)')

# The image whose alternative text holds an address: the text that ran a handler until 0.48.1
IMAGE = '![x https://e.invalid/onerror=%s// y](https://e.invalid/a.png)' % RUN

ORDINARY = [
    ('A [link](https://e.invalid/a), ![an image](https://e.invalid/a.png) and https://e.invalid/bare here.',
     '<p>A <a href="https://e.invalid/a">link</a>, <img src="https://e.invalid/a.png" alt="an image"> and '
     '<a href="https://e.invalid/bare">https://e.invalid/bare</a> here.</p>'),
    ('[![a badge](https://e.invalid/b.svg)](https://e.invalid/target)',
     '<p><a href="https://e.invalid/target"><img src="https://e.invalid/b.svg" alt="a badge"></a></p>'),
    ('**bold** *it* _it_ `code *kept*` **[a bold link](/p/x)** [mail](mailto:a@e.invalid) [here](#here) [up](../x) [beside](./y)',
     '<p><strong>bold</strong> <em>it</em> <em>it</em> <code>code *kept*</code> <strong><a href="/p/x">a bold link</a></strong> '
     '<a href="mailto:a@e.invalid">mail</a> <a href="#here">here</a> <a href="../x">up</a> <a href="./y">beside</a></p>'),
    ('See {{{log::a,%s}}}/README.md, [[known|the known one]] and [[nope]].' % UID,
     '<p>See <a class="cxr-cref" href="/cref/log::a,%s/README.md">{{{log::a,%s}}}/README.md</a>, '
     '<a class="cxr-cref" href="/cref/log::known,%s">the known one</a> and <span class="cxr-wiki">nope</span>.</p>' % (UID, UID, UID)),
    ('# A title\n\n| a | b |\n|---|---|\n| [x](./y) | `z` |\n\n1. one\n2. two\n   wrapped\n\n- a\n- b',
     '<h1>A title</h1>\n<table><thead><tr><th>a</th><th>b</th></tr></thead><tbody><tr><td><a href="./y">x</a></td>'
     '<td><code>z</code></td></tr></tbody></table>\n<ol><li>one</li><li>two wrapped</li></ol>\n<ul><li>a</li><li>b</li></ul>'),
    ('> quoted *text*\n\n---\n\n```\ncode <b> {{{log::a,%s}}}\n```' % UID,
     '<blockquote>quoted <em>text</em></blockquote>\n<hr>\n<pre><code>code &lt;b&gt; '
     '<a class="cxr-cref" href="/cref/log::a,%s">{{{log::a,%s}}}</a></code></pre>' % (UID, UID)),
    ('snake_case_name, 2*3*4 and a_b_c stay; <b>a typed tag</b> & "quotes" are text',
     '<p>snake_case_name, 2*3*4 and a_b_c stay; &lt;b&gt;a typed tag&lt;/b&gt; &amp; &quot;quotes&quot; are text</p>'),
    # an address as the words of a link is a link of its own, as it was (the browser ends the outer one)
    ('[https://e.invalid/shown](https://e.invalid/target)',
     '<p><a href="https://e.invalid/target"><a href="https://e.invalid/shown">https://e.invalid/shown</a></a></p>'),
]

BLOCKS = [lambda s: s, lambda s: '# ' + s, lambda s: '###### ' + s, lambda s: '- ' + s, lambda s: '1. ' + s, lambda s: '> ' + s,
          lambda s: '| h | k |\n|---|---|\n| ' + s + ' | b |', lambda s: '| ' + s + ' | k |\n|---|---|\n| a | b |',
          lambda s: 'a\n\n- x\n  ' + s, lambda s: '```\n' + s + '\n```', lambda s: 'text ' + s + ' more\nnext ' + s]
ADDRESSES = ['https://e.invalid/p', 'https://e.invalid/onerror=%s//' % RUN, 'https://e.invalid/"onerror=%s//' % RUN,
             "https://e.invalid/'onerror=%s//" % RUN, 'https://e.invalid/*a*/b', 'https://e.invalid/_a_/b', 'https://e.invalid/**a**',
             'https://e.invalid/`a`', 'https://e.invalid/<b>', 'https://e.invalid/&quot;x', 'https://e.invalid/a]b', 'https://e.invalid/a)b',
             'https://e.invalid/a\x000\x00', 'https://e.invalid/{{{log::a,%s}}}' % UID, 'https://e.invalid/[[known]]', 'https://e.invalid/x\x010\x01']
OTHER = ['mailto:a@e.invalid', '/p/x', './x', '../x', '#x', 'javascript:%s' % RUN, 'JaVaScRiPt:%s' % RUN, 'data:text/html,%s' % RUN,
         '/x"onmouseover=%s' % RUN, "/x'onmouseover=%s" % RUN, '/x onmouseover=%s' % RUN, '/x\x010\x01', '/x\x000\x00',
         '/x{{{log::a b onerror=%s c,%s}}}' % (RUN, UID), '/[[known|l onerror=%s]]' % RUN]
WORDS = ['a', 'x y', 'onerror=%s' % RUN, '"', "'", '`', '<', '>', '&', '&quot;', '&#x22;', '=', '\\', ']', '[', ')', '(', '!', '*', '**', '_',
         '|', '#', '\x00', '\x01', '\x000\x00', '\x007\x00', '\x010\x01', '\x017\x01', '<img src=x onerror=%s>' % RUN,
         '<script>%s</script>' % RUN, '"><svg onload=%s>' % RUN, '{{{log::a,%s}}}' % UID, '{{{log::a b onerror=%s c,%s}}}/x' % (RUN, UID),
         '{{{a"b::c\'d,%s}}}' % UID, '[[known]]', '[[known|lab onerror=%s]]' % RUN, '[[nope|"x]]', '[[known|{{{log::a,%s}}}]]' % UID]


def made_up_texts(count, seed):
    """Texts of the pieces above, one inside another: the same ones for a seed."""
    rnd = random.Random(seed)

    def some(depth):
        return rnd.choice(('', ' ')).join(one(depth) for _ in range(rnd.randint(1, 3)))

    def one(depth):
        k = rnd.randint(0, 9) if depth > 0 else rnd.randint(0, 2)
        if k < 2:
            return rnd.choice(WORDS)
        if k == 2:
            return rnd.choice(ADDRESSES)
        if k in (3, 4):
            return '![%s](%s)' % (some(depth - 1), rnd.choice(ADDRESSES))
        if k in (5, 6):
            return '[%s](%s)' % (some(depth - 1), rnd.choice(ADDRESSES + OTHER))
        if k == 7:
            return rnd.choice(('*%s*', '**%s**', '_%s_')) % some(depth - 1)
        if k == 8:
            return '`%s`' % some(depth - 1)
        return '[[%s|%s]]' % (rnd.choice(('known', 'nope')), some(depth - 1))

    return [rnd.choice(BLOCKS)(some(rnd.randint(1, 3))) for _ in range(count)]


class Tags(html.parser.HTMLParser):
    """What a browser would make of a page: every tag with its attributes; `beyond` says what the reader does not make."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.beyond = [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag not in PLAIN + ('hr', 'a', 'img', 'span'):
            self.beyond.append('<%s>' % tag)
        for name, value in attrs:
            value = re.sub(r'[\x00-\x20]', '', value or '')
            if name not in ATTRIBUTES.get(tag, ()):
                self.beyond.append('%s of <%s>' % (name, tag))
            elif name == 'href' and not ADDRESS.match(value) or name == 'src' and not re.match(r'https?://', value):
                self.beyond.append('%s="%s"' % (name, value[:40]))
            elif name == 'class' and value not in ('cxr-cref', 'cxr-wiki'):
                self.beyond.append('class="%s"' % value[:40])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def beyond(page):
    """What a page holds beyond the reader's own tags: [] for a page that is the reader's alone."""
    tags = Tags()
    tags.feed(page)
    tags.close()
    out = list(tags.beyond)
    if re.search(r'[<>"]', WRITTEN.sub('', page)):
        out.append('a tag in another written form')
    if '\x00' in page or '\x01' in page:
        out.append('a token character')
    return out


def tags_of(page, name):
    tags = Tags()
    tags.feed(page)
    tags.close()
    return [attrs for tag, attrs in tags.tags if tag == name]


@pytest.fixture(scope='module')
def draw():
    spec = importlib.util.spec_from_file_location('cserver_cref_reader_under_test', READER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    page = types.SimpleNamespace(_cref_url='/cref/')
    return lambda text: module.Category._render_md(page, text, {'ck': {'wikilinks': dict(WIKILINKS)}})


@pytest.mark.parametrize('text, page', ORDINARY, ids=['links', 'badge', 'marks', 'references', 'blocks', 'quote-rule-fence', 'text', 'address-as-words'])
def test_an_ordinary_text_is_drawn_as_before(draw, text, page):
    assert draw(text) == page
    assert beyond(page) == []


@pytest.mark.parametrize('block', range(9), ids=['paragraph', 'h1', 'h6', 'bullet', 'number', 'quote', 'cell', 'head-cell', 'wrapped-item'])
def test_an_address_in_the_alternative_text_of_an_image_stays_its_text(draw, block):
    page = draw(BLOCKS[block](IMAGE))
    assert tags_of(page, 'img') == [{'src': 'https://e.invalid/a.png', 'alt': 'x https://e.invalid/onerror=%s// y' % RUN}], page
    assert tags_of(page, 'a') == [] and beyond(page) == [], page


def test_a_tag_of_the_reader_is_not_read_again():
    """The line's reader alone, as it is called for every paragraph, heading, list item, quote and cell."""
    spec = importlib.util.spec_from_file_location('cserver_cref_line_under_test', READER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module._inline(IMAGE) == '<img src="https://e.invalid/a.png" alt="x https://e.invalid/onerror=%s// y">' % RUN
    # bold and italic marks inside an address are the address
    assert module._inline('[a](https://e.invalid/**x**) [b](https://e.invalid/_y_/z) https://e.invalid/*w*/v') == (
        '<a href="https://e.invalid/**x**">a</a> <a href="https://e.invalid/_y_/z">b</a> '
        '<a href="https://e.invalid/*w*/v">https://e.invalid/*w*/v</a>')
    assert module._inline('![a **b** _c_](https://e.invalid/a.png)') == '<img src="https://e.invalid/a.png" alt="a **b** _c_">'
    # ... and no longer keep the marks around a link from being read
    assert module._inline('_see [x](https://e.invalid/a_b) here_') == '<em>see <a href="https://e.invalid/a_b">x</a> here</em>'
    # the words of a link are read as before: marks, an image, a code span beside it
    assert module._inline('[**b** ![i](https://e.invalid/i.png)](/x) `[c](/d)`') == (
        '<a href="/x"><strong>b</strong> <img src="https://e.invalid/i.png" alt="i"></a> <code>[c](/d)</code>')
    # a typed character of the reader's own tokens is taken out: it names nothing
    assert module._inline('a \x010\x01 ![b](https://e.invalid/a.png) \x015\x01') == 'a 0 <img src="https://e.invalid/a.png" alt="b"> 5'
    # what was no link before is none now: an address that an image would stand in, quotes, another kind of address
    for text in ('[a](/x![b](https://e.invalid/p.png))', '[a](javascript:%s)' % RUN, '![a](data:text/html,x)'):
        assert tags_of(module._inline(text), 'a') == [] and beyond(module._inline(text)) == [], text
    assert module._inline('![a](https://e.invalid/a.png"onerror="%s)' % RUN) == \
        '<img src="https://e.invalid/a.png&quot;onerror=&quot;%s" alt="a">' % RUN


def test_a_reference_inside_a_tag_is_its_words(draw):
    """A {{{cRef}}} or a [[wikilink]] is a link among the words of a text, and its words alone where the reader made a
    tag of it: a tag in an attribute would end the attribute."""
    page = draw('![x {{{log::a b onerror=%s c,%s}}}](https://e.invalid/a.png)' % (RUN, UID))
    assert tags_of(page, 'img') == [{'src': 'https://e.invalid/a.png', 'alt': 'x {{{log::a b onerror=%s c,%s}}}' % (RUN, UID)}], page
    page = draw('![x [[known|l onerror=%s]]](https://e.invalid/a.png) [[nope|[[known]]]]' % RUN)
    assert tags_of(page, 'img') == [{'src': 'https://e.invalid/a.png', 'alt': 'x l onerror=%s' % RUN}] and beyond(page) == [], page
    page = draw('[x](/a/{{{log::a,%s}}}) and [[known|{{{log::a,%s}}}]]' % (UID, UID))
    assert tags_of(page, 'a') == [{'href': '/a/{{{log::a,%s}}}' % UID},
                                  {'class': 'cxr-cref', 'href': '/cref/log::known,%s' % UID}], page
    assert '>{{{log::a,%s}}}</a></p>' % UID in page and beyond(page) == []


def test_a_typed_token_character_names_no_reference(draw):
    """The reader keeps a reference behind a token while it reads; a text that holds such a token (a file is bytes)
    named a reference it does not have - the page failed - or one of another place of the text."""
    assert draw('a \x000\x00 b \x005\x00') == '<p>a 0 b 5</p>'
    assert draw('{{{log::a,%s}}} \x000\x00' % UID) == \
        '<p><a class="cxr-cref" href="/cref/log::a,%s">{{{log::a,%s}}}</a> 0</p>' % (UID, UID)
    assert draw('[[x|\x000\x00]] \x010\x01 https://e.invalid/x') == \
        '<p><span class="cxr-wiki">0</span> 0 <a href="https://e.invalid/x">https://e.invalid/x</a></p>'


def test_no_text_makes_a_tag_or_an_attribute_of_its_own(draw):
    """Three thousand texts of hostile pieces, one inside another, in every block: each page is the reader's own tags
    with the text in them (until 0.48.1 about four in ten were not, and one in ten failed)."""
    texts = made_up_texts(3000, 20261215)
    assert len(set(texts)) > 2500
    for text in texts:
        page = draw(text)
        assert beyond(page) == [], (text, page)


def test_the_page_and_the_panel_of_an_artifact_hold_no_attribute_of_the_writer(tmp_path, monkeypatch):
    """Through the engine: an artifact whose README.md and _info.md hold the image - its page (cserver.cref) and the
    texts the panel of the knowledge browser is handed (native_action=texts) carry the image with its two attributes."""
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path))
    cm = CMeta(home=str(tmp_path))
    r = cm.access({'category': 'log', 'command': 'create', 'arg1': 'local:made-up-note', 'meta': {'tags': ['made-up']}, 'con': False})
    assert r['return'] == 0, r
    uid, path = r['meta']['artifact'], r['path']
    with open(os.path.join(path, 'README.md'), 'w', encoding='utf-8') as f:
        f.write('# made-up-note\n\n%s\n\n| a | %s |\n|---|---|\n| 1 | 2 |\n' % (IMAGE, IMAGE))
    with open(os.path.join(path, '_info.md'), 'w', encoding='utf-8') as f:
        f.write('- %s\n\na \x007\x00 b\n' % IMAGE)
    urls = {'url': 'http://127.0.0.1:8004/cref?', 'url_files': 'http://127.0.0.1:8004/cref/', 'url_server': 'http://127.0.0.1:8004/'}
    image = {'src': 'https://e.invalid/a.png', 'alt': 'x https://e.invalid/onerror=%s// y' % RUN}

    r = cm.access({'category': 'cserver.cref', 'command': 'web', 'con': False, 'urls': dict(urls), 'misc': {},
                   'query': {'cref': 'log::made-up-note,' + uid}})
    assert r['return'] == 0, r
    page = r['html_meta']['html']
    assert tags_of(page, 'img') == [image, image, image], [t for t in tags_of(page, 'img')]
    assert '<p>a 7 b</p>' in page

    r = cm.access({'category': 'cserver.cref', 'command': 'web', 'con': False, 'urls': dict(urls), 'misc': {},
                   'query': {'native_action': 'texts', 'uid': uid}})
    assert r['return'] == 0 and 'error' not in r['json'], r
    texts = r['json']['texts']
    assert [t['rel'] for t in texts] == ['README.md', '_info.md'], texts
    for t in texts:
        assert beyond(t['html']) == [], t
    assert sum(len(tags_of(t['html'], 'img')) for t in texts) == 3
