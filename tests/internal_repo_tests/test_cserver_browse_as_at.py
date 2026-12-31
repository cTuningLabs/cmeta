"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The knowledge browser (cserver.browse) read as at a day, and the groups of its Graph.

As at a day: an artifact is in view from the first day of its dated records (its ck/<YYYYMMDD>[-<tag>]/ folders), or
from the day it was created when that is earlier or it keeps none; what says neither stays. The three views, the
detail, the page of an artifact (cserver.cref) and the terminal read the same day; a home without dated records sees
nothing new.

Groups: every result in one node per category, repository or tag, the artifacts of the opened ones drawn, a line
between two groups with the number of pairs that connect across it.

A throwaway cMeta home with made-up artifacts in two repositories.

    python -m pytest test_cserver_browse_as_at.py -q -p no:cacheprovider
"""

import json
import os
import shutil
import subprocess

import pytest

import cmeta as cmeta_module
from cmeta import CMeta

URLS = {'url': 'http://127.0.0.1:8004/browse?', 'url_files': 'http://127.0.0.1:8004/browse/',
        'url_server': 'http://127.0.0.1:8004/'}
LOCAL = {'client_local': True}
JS = os.path.join(os.path.dirname(os.path.abspath(cmeta_module.__file__)), 'internal-repo', 'category', 'cserver.browse',
                  'files', 'js')


def make(cm, ref, category='log', created='2026-01-10T09:00:00+00:00', days=(), connections=(), **meta):
    """A made-up artifact: its UID and folder. days: {entry folder: {file: text}} or the names of the entries."""
    if created:
        meta['creation_timestamp'] = created
    r = cm.access({'category': category, 'command': 'create', 'arg1': ref, 'meta': meta, 'con': False})
    assert r['return'] == 0, r
    path = r['path']
    if not created:                                    # an artifact that does not say when it was made
        f = [x for x in os.listdir(path) if x.startswith('_cmeta.')][0]
        with open(os.path.join(path, f), encoding='utf-8') as fd:
            m = json.load(fd)
        m.pop('creation_timestamp', None)
        with open(os.path.join(path, f), 'w', encoding='utf-8') as fd:
            json.dump(m, fd)
    for entry in days:
        files = days[entry] if isinstance(days, dict) else {'values.yaml': 'n: 1\n'}
        os.makedirs(os.path.join(path, 'ck', entry))
        for name, text in files.items():
            with open(os.path.join(path, 'ck', entry, name), 'w', encoding='utf-8') as fd:
                fd.write(text)
    if connections:
        with open(os.path.join(path, '_desc.json'), 'w', encoding='utf-8') as fd:
            json.dump({'connections': list(connections)}, fd)
    return r['meta']['artifact'], path


def web(cm, misc=None, scope=None, **query):
    r = cm.access(dict(scope or {}, category='cserver.browse', command='web', con=False, urls=dict(URLS), query=query,
                       misc=dict(misc or {})))
    assert r['return'] == 0, r
    return r


def ask(cm, action, misc=None, scope=None, **query):
    out = web(cm, misc=misc, scope=scope, native_action=action, **query)['json']
    assert 'error' not in out, out
    return out


def page_config(r):
    return json.loads(r['html_meta']['html'].split('var CONFIG = ', 1)[1].split(';</script>', 1)[0])


def names(out):
    return sorted(r['alias'] for r in out['rows'])


def drawn(g):
    return sorted(n['label'] for n in g['nodes'] if n['kind'] == 'artifact')


def lines(g, kind='link'):
    label = {n['id']: n['label'] for n in g['nodes']}
    return sorted(tuple(sorted((label[x['s']], label[x['t']]))) + ((x['w'],) if 'w' in x else ()) for x in g['links'] if x['k'] == kind)


@pytest.fixture()
def home(tmp_path, monkeypatch):
    """(cm, uids): two repositories, two categories; what is known grows through 2026."""
    for var in [k for k in os.environ if k.startswith('CMETA')] + ['VIRTUAL_ENV', 'CONDA_PREFIX']:
        if var != 'CMETA_INTERNAL_REPO_PATH':
            monkeypatch.delenv(var, raising=False)
    root = tmp_path / 'home'
    root.mkdir()
    monkeypatch.setenv('CMETA_HOME', str(root))
    cm = CMeta(home=str(root))

    folder = tmp_path / 'second'
    folder.mkdir()
    (folder / '_cmr.yaml').write_text('artifact: second,2222222222222222\ncategory: repo,f4f792ab40c7498f\n', encoding='utf-8')
    r = cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(folder), 'con': False})
    assert r['return'] == 0, r
    r = cm.access({'category': 'category', 'command': 'add', 'arg1': 'local:made.part', 'con': False})
    assert r['return'] == 0, r

    uid = {}
    uid['part-a'] = make(cm, 'local:part-a', category='made.part', created='2026-03-20T09:00:00+00:00', tags=['small', 'blue'],
                         days={'20260301': {'values.yaml': 'n: 1\n', 'note.md': 'first\n'}, '20260615-vendor': {'values.yaml': 'n: 2\n'},
                               '20260901.lab': {'values.yaml': 'n: 3\n'}})
    uid['part-b'] = make(cm, 'second:part-b', category='made.part', created='2026-02-01T09:00:00+00:00', tags=['small'],
                         days=['20260801', '20261110'])
    uid['part-c'] = make(cm, 'second:part-c', category='made.part', created='2026-10-05T09:00:00+00:00', tags=['large'])
    ref = lambda name: 'made.part::%s,%s' % (name, uid[name][0])
    uid['note-1'] = make(cm, 'local:note-1', created='2026-06-01T09:00:00+00:00', tags=['blue'], connections=[ref('part-a'), ref('part-b')])
    uid['note-2'] = make(cm, 'local:note-2', created='2026-06-20T09:00:00+00:00', connections=[ref('part-c')])
    uid['note-0'] = make(cm, 'local:note-0', created='', connections=[ref('part-a')])
    r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': 'local', 'con': False})     # (a meta written by hand)
    assert r['return'] == 0, r
    web(cm, native_action='reload')
    return cm, uid


VIEW = {'cats': 'made.part,log', 'q': ''}


def test_the_days_are_those_of_the_entries_of_the_folder_of_dated_records(home, tmp_path):
    cm, uid = home
    path = uid['part-c'][1]
    for name in ('20260230', '2026', 'notes', '202610051', '20261005x'):         # none of them is a day
        os.makedirs(os.path.join(path, 'ck', name))
    with open(os.path.join(path, 'ck', '20261224'), 'w', encoding='utf-8') as f:  # a file, not an entry
        f.write('x')
    web(cm, native_action='reload')
    a = ask(cm, 'search', dated='1', cats='made.part')['as_at']
    assert a['days'] == ['2026-03-01', '2026-06-15', '2026-08-01', '2026-09-01', '2026-11-10']
    assert (a['ready'], a['date'], a['n'], a['dated'], a['min'], a['max']) == (True, '', 5, 2, '2026-03-01', '2026-11-10')


def test_a_search_as_at_a_day_shows_what_was_known_then(home):
    cm, _ = home
    everything = ['note-0', 'note-1', 'note-2', 'part-a', 'part-b', 'part-c']
    assert names(ask(cm, 'search', **VIEW)) == everything
    # before anything: only what says no day at all; part-a from its first dated record (before it was created),
    # part-b from the day it was created (before its first dated record)
    for day, known in (('2026-01-01', ['note-0']), ('2026-02-01', ['note-0', 'part-b']),
                       ('2026-03-01', ['note-0', 'part-a', 'part-b']), ('2026-06-19', ['note-0', 'note-1', 'part-a', 'part-b']),
                       ('2026-12-31', everything)):
        out = ask(cm, 'search', as_at=day, **VIEW)
        assert names(out) == known, day
        assert out['total'] == len(known) and out['as_at']['date'] == day
        assert out['as_at']['hidden'] == len(everything) - len(known)
        # the stops of the slider are those of the whole view, whatever the day
        assert out['as_at']['days'][0] == '2026-03-01' and out['as_at']['n'] == 5
    # what a row says of its dated records: those up to the day, of all of them
    rows = {r['alias']: r for r in ask(cm, 'search', as_at='2026-08-15', **VIEW)['rows']}
    assert rows['part-a']['dated'] == {'n': 2, 'first': '2026-03-01', 'last': '2026-06-15', 'of': 3}
    assert rows['part-b']['dated'] == {'n': 1, 'first': '2026-08-01', 'last': '2026-08-01', 'of': 2}
    assert 'dated' not in rows['note-1']
    # words, pickers and the day hold together
    assert names(ask(cm, 'search', q='tag:blue', as_at='2026-05-01', cats='made.part,log')) == ['part-a']


def test_the_forms_of_a_day_and_what_is_none(home):
    cm, _ = home
    assert ask(cm, 'search', as_at='20260301', **VIEW)['as_at']['date'] == '2026-03-01'
    assert ask(cm, 'search', as_at='2026-06', **VIEW)['as_at']['date'] == '2026-06-30'       # the end of the month
    assert ask(cm, 'search', as_at='2025', **VIEW)['as_at']['date'] == '2025-12-31'          # the end of the year
    for today in ('today', 'now', '', ' '):
        assert ask(cm, 'search', as_at=today, dated='1', **VIEW)['as_at']['date'] == ''
    for bad in ('nonsense', '2026-13-01', '2026-02-30'):
        for action in ('search', 'graph', 'artifact'):
            out = web(cm, native_action=action, as_at=bad)['json']
            assert out['error'].startswith('as at:'), (bad, action, out)
    # in the address of the page: the day as the page writes it; one that is no date is said and left out
    c = page_config(web(cm, as_at='20260301', view='graph'))
    assert c['state']['as_at'] == '2026-03-01' and c['notice'] == ''
    c = page_config(web(cm, as_at='nonsense', view='graph'))
    assert c['state']['as_at'] == '' and c['notice'].startswith('as at:')


def test_an_answer_is_as_before_for_a_caller_that_asks_no_days(home):
    cm, _ = home
    out = ask(cm, 'search', **VIEW)
    assert 'as_at' not in out and not [k for k in out if k.startswith('_')]
    # a view without dated records: no stop, so the control does not show
    a = ask(cm, 'search', dated='1', cats='log')['as_at']
    assert a['days'] == [] and a['n'] == 0 and a['dated'] == 0
    g = ask(cm, 'graph', cats='log')
    assert g['as_at']['days'] == [] and not [n for n in g['nodes'] if 'd' in n]


def test_the_graph_as_at_a_day_joins_what_was_known(home):
    cm, uid = home
    g = ask(cm, 'graph', categories='0', isolated='1', **VIEW)
    assert lines(g) == [('note-0', 'part-a'), ('note-1', 'part-a'), ('note-1', 'part-b'), ('note-2', 'part-c')]
    since = {n['label']: n.get('d') for n in g['nodes']}
    assert since == {'note-0': None, 'note-1': '20260601', 'note-2': '20260620', 'part-a': '20260301', 'part-b': '20260201', 'part-c': '20261005'}

    g = ask(cm, 'graph', categories='0', isolated='1', as_at='2026-06-30', **VIEW)
    assert drawn(g) == ['note-0', 'note-1', 'note-2', 'part-a', 'part-b']
    assert lines(g) == [('note-0', 'part-a'), ('note-1', 'part-a'), ('note-1', 'part-b')]
    assert g['as_at']['hidden'] == 1 and g['as_at']['n'] == 5
    assert {n['label']: n.get('dn') for n in g['nodes'] if 'dn' in n} == {'part-a': 2, 'part-b': 0}

    # a focus follows the connections through what was known alone, and says when it was not yet known itself
    g = ask(cm, 'graph', focus='part-b', depth='3')
    assert drawn(g) == ['note-0', 'note-1', 'part-a', 'part-b']
    g = ask(cm, 'graph', focus='part-b', depth='3', as_at='2026-04-01')
    assert drawn(g) == ['part-b']
    g = ask(cm, 'graph', focus='part-c', as_at='2026-04-01')
    assert drawn(g) == [] and 'was not yet known that day' in g['notices'][0]
    g = ask(cm, 'graph', focus='nothing-like-it', as_at='2026-04-01')
    assert 'is not an artifact this page shows' in g['notices'][0]


def test_the_days_of_a_hidden_repository_do_not_come_to_the_slider(home):
    cm, _ = home
    scope = {'hide_repos': ['second']}
    a = ask(cm, 'search', scope=scope, dated='1', **VIEW)['as_at']
    assert a['days'] == ['2026-03-01', '2026-06-15', '2026-09-01'] and a['dated'] == 1
    g = ask(cm, 'graph', scope=scope, **VIEW)
    assert g['as_at']['days'] == a['days'] and drawn(g) == ['note-0', 'note-1', 'note-2', 'part-a']
    g = ask(cm, 'graph', scope=scope, group='repo', **VIEW)
    assert [x[:2] for x in g['groups']] == [['local', 4]]


def test_the_detail_lists_the_dated_records_up_to_the_day(home):
    cm, uid = home
    a = uid['part-a'][0]
    d = ask(cm, 'artifact', uid=a, misc=LOCAL)['dated']
    assert [e['name'] for e in d['entries']] == ['20260301', '20260615-vendor', '20260901.lab']
    assert (d['total'], d['shown'], d['later'], d['first'], d['last']) == (3, 3, 0, '2026-03-01', '2026-09-01')
    assert dict(d['in_force']) == {'note.md': '20260301', 'values.yaml': '20260901.lab'}

    out = ask(cm, 'artifact', uid=a, as_at='2026-07-01', misc=LOCAL)
    d = out['dated']
    assert [e['name'] for e in d['entries']] == ['20260301', '20260615-vendor'] and d['later'] == 1 and d['as_at'] == '2026-07-01'
    assert dict(d['in_force'])['values.yaml'] == '20260615-vendor'
    assert out['as_at'] == '2026-07-01' and out['known_from'] == '2026-03-01'

    # to a browser that is shown no file: the entries, no file's name
    d = ask(cm, 'artifact', uid=a)['dated']
    assert [e['name'] for e in d['entries']] == ['20260301', '20260615-vendor', '20260901.lab']
    assert 'in_force' not in d and not [e for e in d['entries'] if 'files' in e]

    # an artifact without dated records says nothing; its lists mark what was not yet known
    out = ask(cm, 'artifact', uid=uid['note-2'][0], as_at='2026-07-01')
    assert 'dated' not in out and out['later'] == 1
    assert [(c['alias'], c.get('later')) for c in out['connections']] == [('part-c', True)]
    out = ask(cm, 'artifact', uid=uid['note-2'][0])
    assert 'as_at' not in out and 'later' not in out and not [c for c in out['connections'] if 'later' in c]


def test_the_page_of_an_artifact_reads_the_same_day(home):
    cm, uid = home

    def cref(alias, category='made.part', misc=LOCAL, **query):
        r = cm.access({'category': 'cserver.cref', 'command': 'web', 'con': False, 'urls': dict(URLS), 'misc': dict(misc),
                       'query': dict(query, cref='%s::%s,%s' % (category, alias, uid[alias][0]))})
        assert r['return'] == 0, r
        return r['html_meta']['html']
    html = cref('part-a')
    assert 'id="cxr-dated"' in html and '3 entries, 2026-03-01 to 2026-09-01' in html and 'id="cxr-asat"' not in html
    html = cref('part-a', as_at='2026-07-01')
    assert '2 of 3 entries were there that day - 1 came later' in html and 'As at <b>2026-07-01</b>' in html
    assert 'as_at=2026-07-01' in html.split('"focus_url": "', 1)[1].split('"', 1)[0]
    html = cref('part-c', as_at='2026-07-01')
    assert 'this artifact was not yet known that day (it is known from 2026-10-05)' in html and 'id="cxr-dated"' not in html
    html = cref('note-2', category='log', as_at='2026-07-01')
    assert 'not yet known then' in html
    html = cref('part-a', as_at='nonsense')                       # said, and the page reads as today
    assert 'as at: ' in html and '3 entries' in html and 'id="cxr-asat"' not in html


def test_the_terminal_query_as_at_a_day(home, capsys):
    cm, _ = home
    r = cm.access({'category': 'cserver.browse', 'command': 'query', 'arg1': '', 'cats': 'made.part', 'as_at': '2026-02-15', 'con': True})
    assert r['return'] == 0 and [x['alias'] for x in r['rows']] == ['part-b']
    assert 'as at 2026-02-15: 2 more not yet known that day' in capsys.readouterr().out
    r = cm.access({'category': 'cserver.browse', 'command': 'query', 'arg1': '', 'as_at': 'nonsense', 'con': False})
    assert r['return'] == 1 and 'not a date' in r['error']


def test_groups_by_category_repository_and_tag(home):
    cm, _ = home
    g = ask(cm, 'graph', group='category', **VIEW)
    assert drawn(g) == [] and {n['label']: n['n'] for n in g['nodes']} == {'log': 3, 'made.part': 3}
    assert lines(g, 'glink') == [('log', 'made.part', 4)] and g['stats']['glinks'] == 1
    assert (g['stats']['matched'], g['stats']['groups'], g['stats']['opened'], g['stats']['drawn']) == (6, 2, 0, 0)

    g = ask(cm, 'graph', group='repo', **VIEW)
    assert {n['label']: (n['n'], n.get('inner')) for n in g['nodes']} == {'local': (4, 2), 'second': (2, None)}
    assert lines(g, 'glink') == [('local', 'second', 2)]

    # by tag: the tag of its own that most of the results carry (small and blue: two each, the first by name)
    g = ask(cm, 'graph', group='tag', **VIEW)
    assert {n['label']: n['n'] for n in g['nodes']} == {'blue': 2, 'small': 1, 'large': 1, '(no tag)': 2}

    # as at a day: the groups of what was known then
    g = ask(cm, 'graph', group='category', as_at='2026-06-30', **VIEW)
    assert {n['label']: n['n'] for n in g['nodes']} == {'log': 3, 'made.part': 2} and lines(g, 'glink') == [('log', 'made.part', 3)]


def test_an_opened_group_draws_its_artifacts(home):
    cm, _ = home
    key = {n['label']: n['key'] for n in ask(cm, 'graph', group='category', **VIEW)['nodes']}
    g = ask(cm, 'graph', group='category', open=key['made.part'], **VIEW)
    assert drawn(g) == ['part-a', 'part-b', 'part-c'] and g['options']['open'] == [key['made.part']]
    assert lines(g, 'member') == [('made.part', 'part-a'), ('made.part', 'part-b'), ('made.part', 'part-c')]
    assert sorted(lines(g, 'glink')) == [('log', 'made.part', 4), ('log', 'part-a', 2), ('log', 'part-b', 1), ('log', 'part-c', 1)]
    # both opened: the connections of the artifacts themselves, no line of an artifact to a group left
    g = ask(cm, 'graph', group='category', open=','.join(key.values()) + ',not-a-group', **VIEW)
    assert len(drawn(g)) == 6 and lines(g, 'glink') == [('log', 'made.part', 4)]
    assert lines(g) == [('note-0', 'part-a'), ('note-1', 'part-a'), ('note-1', 'part-b'), ('note-2', 'part-c')]
    # a word that is no group: the graph as it was; the page's state leaves it out
    g = ask(cm, 'graph', group='nonsense', **VIEW)
    assert 'group' not in g['options'] and len(drawn(g)) == 6
    assert page_config(web(cm, view='graph', group='nonsense'))['state']['group'] == ''
    c = page_config(web(cm, view='graph', group='tag', open='t:blue'))
    assert (c['state']['group'], c['state']['open']) == ('tag', 't:blue')


def test_the_smallest_groups_fold_into_one(home):
    cm, _ = home
    for i in range(63):
        make(cm, 'local:tagged-%02d' % i, tags=['tag-%02d' % i])
    g = ask(cm, 'graph', group='tag', q='tagged-')
    groups = [n for n in g['nodes'] if n['kind'] == 'group']
    assert len(groups) == 60 and sum(n['n'] for n in groups) == 63
    assert groups[-1]['label'] == '4 smaller groups' and groups[-1]['rest'] == 1 and groups[-1]['n'] == 4
    # it is not opened: its key is no group of artifacts of one kind
    assert drawn(ask(cm, 'graph', group='tag', q='tagged-', open=groups[-1]['key'])) == []


def run_js(tmp_path, body, functions, script='browse.js'):
    if shutil.which('node') is None:
        pytest.skip('node is not installed')
    with open(os.path.join(JS, script), encoding='utf-8') as f:
        source = f.read()

    def function(name):
        i = source.index('function %s(' % name)
        depth, j = 0, source.index('{', i)
        for k in range(j, len(source)):
            depth += {'{': 1, '}': -1}.get(source[k], 0)
            if depth == 0:
                return source[i:k + 1]
        raise AssertionError('no end of ' + name)
    p = tmp_path / 'part.js'
    p.write_text('\n'.join(function(n) for n in functions) + '\n' + body, encoding='utf-8')
    r = subprocess.run(['node', str(p)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    assert r.returncode == 0, r.stderr.decode('utf-8', 'replace')
    return json.loads(r.stdout.decode('utf-8'))


def test_the_slider_stops_at_the_days_and_ends_at_today(tmp_path):
    got = run_js(tmp_path, '''
var days = ['2026-03-01', '2026-06-15', '2026-09-01'];
console.log(JSON.stringify({
  today: stopOf(days, ''), on: stopOf(days, '2026-06-15'), between: stopOf(days, '2026-07-01'),
  before: stopOf(days, '2026-01-01'), after: stopOf(days, '2027-01-01'),
  days: [0, 1, 2, 3, 9].map(function (p) { return dayOfStop(days, p); }), none: [stopOf([], ''), dayOfStop([], 0)],
  open: toggledOpen('', 'a'), more: toggledOpen('a', 'b'), less: toggledOpen('a,b', 'a'), last: toggledOpen('a', 'a')
}));''', ('stopOf', 'dayOfStop', 'toggledOpen'))
    assert (got['today'], got['on'], got['between'], got['before'], got['after']) == (3, 1, 1, 0, 2)
    assert got['days'] == ['2026-03-01', '2026-06-15', '2026-09-01', '', ''] and got['none'] == [0, '']
    assert (got['open'], got['more'], got['less'], got['last']) == ('a', 'a,b', 'b', '')
