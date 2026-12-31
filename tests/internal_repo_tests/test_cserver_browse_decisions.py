"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The knowledge browser and the values that need a decision (two people wrote about one variable): who is shown them, who
may say which one is right, in whose name the word is written, and what a request cannot do.

    python -m pytest test_cserver_browse_decisions.py -q -p no:cacheprovider
"""

import json
import os
import pathlib

import pytest

from cmeta import CMeta
from cmeta import protected as pr

ANN, BEN = 'ann,00000000000000a1', 'ben,00000000000000b2'
LOCAL = {'client_local': True, 'same_origin': True}
URLS = {'url': '/browse?', 'url_files': '/browse/', 'url_api': '/browse?'}


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def do(cm, category, command, **words):
    r = cm.access(dict({'category': category, 'command': command, 'con': False}, **words))
    assert r['return'] == 0, r
    return r


@pytest.fixture
def cm(tmp_path, monkeypatch):
    for k in [k for k in os.environ if k.startswith('CMETA_') and k != 'CMETA_INTERNAL_REPO_PATH'] + ['VIRTUAL_ENV', 'CONDA_PREFIX']:
        monkeypatch.delenv(k, raising = False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    defs = tmp_path / 'defs'
    write(defs / '_cmr.yaml', 'artifact: defs,0a1b2c3d4e5f6071\ncategory: repo,f4f792ab40c7498f\n')
    write(defs / 'category' / 'demo.dc' / '_cmeta.yaml', "artifact: demo.dc,5a6b7c8d9e0f1a2b\ncategory: category,dd9ea50e7f76467f\n"
          "last_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n")
    write(defs / 'category' / 'demo.dc' / 'api' / 'v1.py', 'from cmeta.category import InitCategory\n\n\nclass Category(InitCategory):\n'
          '    def __init__(self, *args, **kwargs):\n        super().__init__(*args, module_file_path = __file__, **kwargs)\n')
    cm = CMeta(home = str(tmp_path / 'home'))
    do(cm, 'repo', 'plug', arg1 = str(defs), quiet = True)
    for n in ('north', 'south'):
        do(cm, 'demo.dc', 'add', arg1 = 'defs:' + n, quiet = True)
        art = defs / 'demo.dc' / n
        write(art / 'ck' / '20200101' / 'facts.yaml', 'list:\n- {name: price, value: 100, source: import}\n')
    cm.north, cm.south = defs / 'demo.dc' / 'north', defs / 'demo.dc' / 'south'
    first = pr.record_id('20200101', 'facts.yaml', {'name': 'price', 'value': 100})
    for entry, value, by in (('20200105-160000', 106, ANN), ('20200105-163000', 110, BEN)):
        write(cm.north / 'ck' / entry / 'facts.yaml', 'list:\n- %s\n' % json.dumps(
            {'name': 'price', 'value': value, 'by': by, 'at': '2020-01-05T16:00:00+00:00', 'saw': [first]}))
    return cm


def ask(cm, action, misc = LOCAL, **query):
    return do(cm, 'cserver.browse', 'web', urls = URLS, misc = dict(misc), query = dict({'native_action': action}, **query))['json']


def words(cm):
    """How many entries hold a person's word."""
    return sum(1 for e in os.listdir(str(cm.north / 'ck')) if (cm.north / 'ck' / e / 'marks.yaml').exists())


def test_the_list_and_the_word(cm):
    w = ask(cm, 'waiting')
    q, = w['waiting']
    assert (w['total'], w['mine'], q['alias'], q['record'], q['may']) == (1, 0, 'north', 'facts.yaml:price', True)
    assert q['used']['value'] == 110 and [x['value'] for x in q['others']] == [106]
    assert [x['record'] for x in ask(cm, 'artifact', uid = q['uid'])['waiting']] == ['facts.yaml:price']
    assert 'waiting' not in ask(cm, 'artifact', uid = q['uid'], as_at = '2020-01-06')       # a read of the past asks nothing

    r = ask(cm, 'word', uid = q['uid'], id = q['others'][0]['id'], say = 'right', reason = 'the  contract\nsays so')
    assert (r['said'], r['waiting']) == ('right', []) and ask(cm, 'waiting')['total'] == 0
    assert pr.records(str(cm.north))[0]['value'] == 106
    assert 'reason: the contract says so' in (cm.north / 'ck' / r['entry'] / 'marks.yaml').read_text(encoding = 'utf-8')

    assert len(ask(cm, 'word', uid = q['uid'], id = q['others'][0]['id'], say = 'undecided')['waiting']) == 1
    assert ask(cm, 'word', uid = q['uid'], id = q['used']['id'], say = 'wrong')['waiting'] == []
    assert pr.records(str(cm.north))[0]['value'] == 106


def test_somebody_was_faster(cm):
    """A word about a value that was replaced since the page was drawn: nothing is written, the page is told what stands there."""
    q, = ask(cm, 'waiting')['waiting']
    do(cm, 'demo.dc', 'ck_add', arg1 = 'north', file = 'facts', name = 'price', value = 108, by = ANN)
    r = ask(cm, 'word', uid = q['uid'], id = q['others'][0]['id'], say = 'right')
    assert (r['said'], r['waiting']) == ('', []) and '108 (ann) was written later' in r['why'] and words(cm) == 0


def test_who_holds_the_key_decides_in_a_protected_repository(cm):
    if not pr.sodium_ok():
        pytest.skip('no libsodium on this Python')
    do(cm, 'protection.key', 'person', arg1 = 't-machine', no_passphrase = True, who = 'a made-up machine', quiet = True)
    do(cm, 'protection', 'protect', arg1 = 'defs', **{'for': 't-machine', 'quiet': True})
    uid = do(cm, 'demo.dc', 'find', arg1 = 'north', protection_keys = pr.machine_keys(cm))['artifacts'][0]['cmeta_ref_parts']['artifact_uid']
    with_key = lambda action, **query: do(cm, 'cserver.browse', 'web', urls = URLS, misc = dict(LOCAL), protection_keys = pr.machine_keys(cm),
                                          query = dict({'native_action': action}, **query))['json']
    assert ask(cm, 'waiting')['total'] == 0                                     # locked: nothing is said of it
    q, = with_key('waiting')['waiting']
    assert (q['alias'], q['may'], q['used']['value']) == ('north', True, 110)
    assert 'locked' in ask(cm, 'word', uid = uid, id = q['used']['id'], say = 'wrong')['error'] or 'not in the index' in \
        ask(cm, 'word', uid = uid, id = q['used']['id'], say = 'wrong')['error']
    r = with_key('word', uid = uid, id = q['used']['id'], say = 'wrong')
    assert (r['said'], r['waiting']) == ('wrong', [])
    assert sorted(os.listdir(str(cm.north / 'ck' / r['entry']))) == ['marks.yaml.fpk']      # written sealed, nothing in clear
    assert 'plain files' in with_key('save', uid = uid, rel = 'notes.md', text = 'a note')['error']


def test_the_artifact_page_carries_the_box(cm):
    q, = ask(cm, 'waiting')['waiting']
    r = do(cm, 'cserver.cref', 'web', urls = URLS, misc = dict(LOCAL), query = {'cref': 'demo.dc::north,' + q['uid']})
    html = r['html_meta']['html']
    assert 'id="cxr-waiting"' in html and 'window.cmetaWords' in html and '"facts.yaml:price"' in html
    uid = do(cm, 'demo.dc', 'find', arg1 = 'south')['artifacts'][0]['cmeta_ref_parts']['artifact_uid']
    assert 'id="cxr-waiting"' not in do(cm, 'cserver.cref', 'web', urls = URLS, misc = dict(LOCAL), query = {'cref': 'demo.dc::south,' + uid})['html_meta']['html']


def test_in_whose_name(cm):
    host = {'hosted': True, 'same_origin': True, 'browse_edit': True}
    do(cm, 'config', 'set', arg1 = 'default', meta = {'person': BEN}, quiet = True)
    assert ask(cm, 'waiting')['mine'] == 1                                 # a browser on this machine: the person of the home
    assert ask(cm, 'waiting', dict(host, person = 'eve,00000000000000e3'))['mine'] == 0
    q, = ask(cm, 'waiting', dict(host, person = ANN))['waiting']
    assert q['mine']

    mark = lambda r: (cm.north / 'ck' / r['entry'] / 'marks.yaml').read_text(encoding = 'utf-8')
    # a host names who is signed in; a name in the request is nothing
    r = ask(cm, 'word', dict(host, person = ANN), uid = q['uid'], id = q['others'][0]['id'], say = 'right', by = BEN, person = BEN)
    assert 'by: ' + ANN in mark(r) and BEN not in mark(r)
    # a host that says nobody: no name - never the one of the server's own home
    r = ask(cm, 'word', host, uid = q['uid'], id = q['others'][0]['id'], say = 'undecided')
    assert 'by:' not in mark(r)


@pytest.mark.parametrize('misc,why', [({'client_local': True}, 'did not come from a page'), ({'same_origin': True}, 'editing is off'),
                                      ({'same_origin': True, 'hosted': True, 'browse_edit': ['another']}, 'may not write')])
def test_who_may_not_write_says_no_word(cm, misc, why):
    q, = ask(cm, 'waiting')['waiting']
    before = words(cm)
    r = ask(cm, 'word', misc, uid = q['uid'], id = q['used']['id'], say = 'wrong')
    assert why in r['error'] and words(cm) == before


def test_who_sees_no_files_here_sees_no_values(cm):
    q, = ask(cm, 'waiting')['waiting']
    reader = {'hosted': True, 'same_origin': True}
    assert ask(cm, 'waiting', reader)['total'] == 0 and 'waiting' not in ask(cm, 'artifact', reader, uid = q['uid'])
    # a reader who sees the files but may not write is shown the values, without the buttons
    do(cm, 'config', 'set', arg1 = 'cserver', meta = {'browse_files': 'yes', 'browse_edit': 'no'}, quiet = True)
    assert [x['may'] for x in ask(cm, 'waiting', reader)['waiting']] == [False]


def test_a_hidden_repository_shows_and_takes_nothing(cm):
    q, = ask(cm, 'waiting')['waiting']
    r = do(cm, 'cserver.browse', 'web', urls = URLS, misc = dict(LOCAL), query = {'native_action': 'waiting'}, hide_repos = 'defs')
    assert r['json']['total'] == 0
    r = do(cm, 'cserver.browse', 'web', urls = URLS, misc = dict(LOCAL), hide_repos = 'defs',
           query = {'native_action': 'word', 'uid': q['uid'], 'id': q['used']['id'], 'say': 'wrong'})
    assert r['json'].get('error') and words(cm) == 0


@pytest.mark.parametrize('query', [{'say': 'perhaps'}, {'id': 'x'}, {'id': '0' * 16}, {'uid': '0' * 16}])
def test_a_request_that_names_nothing(cm, query):
    q, = ask(cm, 'waiting')['waiting']
    r = ask(cm, 'word', **dict({'uid': q['uid'], 'id': q['used']['id'], 'say': 'right'}, **query))
    assert (r.get('error') or r.get('why')) and not r.get('said') and words(cm) == 0


def test_a_home_without_such_values(cm):
    for e in ('20200105-160000', '20200105-163000'):
        (cm.north / 'ck' / e / 'facts.yaml').unlink()
        (cm.north / 'ck' / e).rmdir()
    assert ask(cm, 'waiting') == {'ready': True, 'waiting': [], 'total': 0, 'mine': 0}
    assert not pr.may_wait(str(cm.north)) and not pr.may_wait(str(cm.north / 'nothing'))


def test_the_first_look_runs_once_and_is_kept(cm, tmp_path, monkeypatch):
    kept = str(tmp_path / 'kept.json')
    paths = [str(cm.north), str(cm.south)]
    monkeypatch.setattr(pr, '_no_question', {})
    pr.look_over(paths, kept)
    text = open(kept, encoding = 'utf-8').read()
    assert len(json.loads(text)) == 1 and '106' not in text and 'price' not in text        # south holds no question; no value is kept
    # the next process takes it from the file and does not read the records again
    monkeypatch.setattr(pr, '_no_question', {})
    monkeypatch.setattr(pr, '_entry_data', lambda *a, **k: pytest.fail('read again'))
    pr.look_over(paths[1:], kept)
    monkeypatch.undo()
    # a kept file that is broken, or cannot be written, stops nothing
    for bad in ('{', '[1]', '{"a": 1}'):
        write(kept, bad)
        pr.look_over(paths, kept)
    pr.look_over(paths, str(tmp_path / 'no folder' / 'kept.json'))
    assert pr.may_wait(paths[0]) and not pr.may_wait(paths[1])


def test_a_question_that_comes_later_is_seen(cm):
    assert ask(cm, 'waiting')['total'] == 1
    first = pr.record_id('20200101', 'facts.yaml', {'name': 'price', 'value': 100})
    for entry, value, by in (('20200106-100000', 91, ANN), ('20200106-110000', 92, BEN)):
        write(cm.south / 'ck' / entry / 'facts.yaml', 'list:\n- %s\n' % json.dumps(
            {'name': 'price', 'value': value, 'by': by, 'at': '2020-01-06T10:00:00+00:00', 'saw': [first]}))
    assert sorted(x['alias'] for x in ask(cm, 'waiting')['waiting']) == ['north', 'south']


def test_a_file_that_does_not_parse_stops_no_other_artifact(cm):
    write(cm.south / 'ck' / '20200107' / 'facts.yaml', 'list:\n- {name: price, saw: [\n')
    assert [x['alias'] for x in ask(cm, 'waiting')['waiting']] == ['north']


def test_what_was_read_and_is_settled_is_not_read_again(cm, monkeypatch):
    q, = ask(cm, 'waiting')['waiting']
    ask(cm, 'word', uid = q['uid'], id = q['used']['id'], say = 'right')
    assert ask(cm, 'waiting')['total'] == 0 and not pr.may_wait(str(cm.north))
    r = ask(cm, 'word', uid = q['uid'], id = q['used']['id'], say = 'undecided')               # a new entry: looked at again
    assert len(r['waiting']) == 1 and ask(cm, 'waiting')['total'] == 1


def test_the_boxes_take_the_theme_of_the_page_around_them():
    """... by a rule of the page, so that a box which is there follows when the page turns dark or light."""
    folder = os.path.join(os.path.dirname(os.path.abspath(pr.__file__)), 'internal-repo', 'category')
    read = lambda *p: open(os.path.join(folder, *p), encoding = 'utf-8').read()
    words, page, cref = read('cserver.browse', 'files', 'js', 'words.js'), read('cserver.browse', 'files', 'js', 'browse.js'), read('cserver.cref', 'api', 'v1.py')
    assert "'#cbr.dark .cwd,.cxr-dark .cwd{" in words and 'o.dark' not in words
    assert "root.classList.toggle('dark'" in page and "getElementById('cbr')" in page and "classList.toggle('cxr-dark'" in cref
