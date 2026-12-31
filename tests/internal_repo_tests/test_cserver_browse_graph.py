"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The Graph of the knowledge browser (cserver.browse) for thousands of artifacts: max_nodes=all draws every one of them,
and files/js/graph_large.js draws more than a thousand on a canvas - its layout is checked here in node (the discs of
the categories never overlap; the repulsion summed over a quadtree is that of every pair, nearly).

The home and the helpers are those of test_cserver_browse_as_at.py.

    python -m pytest test_cserver_browse_graph.py -q -p no:cacheprovider
"""

import importlib.util
import json
import os
import pathlib
import shutil
import subprocess

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).parent / file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


T = _load('cserver_browse_as_at_helpers', 'test_cserver_browse_as_at.py')
home = T.home
ask, web, make, drawn, lines, page_config, VIEW = T.ask, T.web, T.make, T.drawn, T.lines, T.page_config, T.VIEW


def in_node(tmp_path, body):
    """What a script prints as JSON after graph.js and graph_large.js were read in node, as a page reads them."""
    if shutil.which('node') is None:
        pytest.skip('node is not installed')
    text = 'var window = {};\n'
    for name in ('graph.js', 'graph_large.js'):
        with open(os.path.join(T.JS, name), encoding='utf-8') as f:
            text += f.read() + '\n'
    p = tmp_path / 'graph_in_node.js'
    p.write_text(text + body, encoding='utf-8')
    r = subprocess.run(['node', str(p)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    assert r.returncode == 0, r.stderr.decode('utf-8', 'replace')
    return json.loads(r.stdout.decode('utf-8'))


def test_all_draws_every_artifact_and_nobody_asking_gets_the_sample(home):
    cm, _ = home
    for i in range(12):
        make(cm, 'local:more-%02d' % i)
    g = ask(cm, 'graph', max_nodes='10', **VIEW)
    assert len(drawn(g)) == 10 and g['stats']['capped'] == 8
    assert 'raise "nodes", tick "all", or narrow the query' in g['notices'][0]
    for asked in ('all', 'ALL', ' all '):
        g = ask(cm, 'graph', max_nodes=asked, **VIEW)
        assert len(drawn(g)) == 18 and g['stats']['capped'] == 0 and g['notices'] == []
    # nobody asks, or for no number: 300 as before; a number beyond the most there is: the most there is
    assert ask(cm, 'graph', **VIEW)['options']['max_nodes'] == 300
    assert ask(cm, 'graph', max_nodes='many', **VIEW)['options']['max_nodes'] == 300
    most = ask(cm, 'graph', max_nodes='all', **VIEW)['options']['max_nodes']
    assert most >= 10000 and ask(cm, 'graph', max_nodes='99999999', **VIEW)['options']['max_nodes'] == most
    r = web(cm, view='graph', max_nodes='all')
    c = page_config(r)
    assert c['state']['max_nodes'] == 'all' and c['graph']['max_nodes'] == 300 and c['graph']['max'] == most
    assert 'js/graph_large.js?v=' in r['html_meta']['page_extra_style'] and 'id="cbr-g-all"' in r['html_meta']['html']


def test_a_small_graph_stays_with_the_svg_and_a_large_one_goes_to_the_canvas(tmp_path):
    got = in_node(tmp_path, '''
var asked = [];
window.CBRGraphLarge.create = function (svg, data) { asked.push(data.nodes.length); return 'canvas'; };
function data(n, hubs) {
  var nodes = [];
  for (var i = 0; i < n; i++) nodes.push({id: 'a' + i, kind: 'artifact', label: 'a'});
  for (i = 0; i < hubs; i++) nodes.push({id: 'c' + i, kind: 'category', label: 'c'});
  return {nodes: nodes, links: []};
}
function by(n, hubs) { try { return window.CBRGraph.create({_cbrStop: null}, data(n, hubs), {}); } catch (e) { return 'svg'; } }
console.log(JSON.stringify({limit: window.CBRGraph.large, at: by(1000, 40), over: by(1001, 0), asked: asked}));''')
    assert got == {'limit': 1000, 'at': 'svg', 'over': 'canvas', 'asked': [1001]}


def test_the_discs_of_the_categories_never_overlap(tmp_path):
    got = in_node(tmp_path, '''
var out = [];
[1, 2, 3, 14, 60].forEach(function (n) {
  var d = [];
  for (var i = 0; i < n; i++) d.push({r: 400 / (i + 1) + 20});
  window.CBRGraphLarge.packDiscs(d, function (a, b) { return (a + b) % 5 === 0 ? 3 : 0; }, 600);
  var closest = 1e9, wide = 0, high = 0;
  for (i = 0; i < n; i++) {
    wide = Math.max(wide, Math.abs(d[i].x) + d[i].r); high = Math.max(high, Math.abs(d[i].y) + d[i].r);
    for (var j = 0; j < i; j++) closest = Math.min(closest, Math.hypot(d[i].x - d[j].x, d[i].y - d[j].y) - d[i].r - d[j].r);
  }
  out.push([n, closest, wide / high, wide]);
});
console.log(JSON.stringify(out));''')
    for n, closest, shape, wide in got:
        assert closest > 30, (n, closest)                  # their names stand between them
        assert wide < 2600, (n, wide)                      # side by side, not along a line
    assert got[-1][2] >= 0.8


def test_the_quadtree_pushes_as_every_pair_does(tmp_path):
    got = in_node(tmp_path, '''
var n = 400, X = new Float64Array(n), Y = new Float64Array(n), VX = new Float64Array(n), VY = new Float64Array(n), s = 7;
function rnd() { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff; }
for (var i = 0; i < n; i++) { X[i] = rnd() * 3000 - 1500; Y[i] = rnd() * 2000 - 1000; }
X[11] = X[10]; Y[11] = Y[10]; X[12] = X[10]; Y[12] = Y[10];        // three on one point
var t = new window.CBRGraphLarge.Tree(n);
t.build(X, Y); t.push(X, Y, VX, VY, 1);
var off = 0, sum = 0;
for (i = 20; i < n; i++) {
  var fx = 0, fy = 0;
  for (var j = 0; j < n; j++) {
    if (j === i) continue;
    var dx = X[i] - X[j], dy = Y[i] - Y[j], d2 = Math.max(dx * dx + dy * dy, 1);
    if (d2 < 60) d2 = Math.sqrt(60 * d2);
    fx += dx / d2; fy += dy / d2;
  }
  off += Math.hypot(fx - VX[i], fy - VY[i]); sum += Math.hypot(fx, fy);
}
var finite = true;
for (i = 0; i < n; i++) finite = finite && isFinite(VX[i]) && isFinite(VY[i]);
console.log(JSON.stringify({error: off / sum, finite: finite, apart: VX[10] !== VX[11] || VY[10] !== VY[11]}));''')
    assert got['finite'] and got['error'] < 0.12 and got['apart']


def test_how_many_are_known_on_a_day(tmp_path):
    got = in_node(tmp_path, '''
var l = [['20260101', 2], ['20260301', 5], ['20260901', 9]], f = window.CBRGraph.countAt;
console.log(JSON.stringify([f(l, '20251231'), f(l, '20260101'), f(l, '20260401'), f(l, '20270101'), f([], '20260101')]));''')
    assert got == [0, 2, 5, 9, 0]


def marked(g):
    return sorted(n['label'] for n in g['nodes'] if n['kind'] == 'artifact' and n.get('m'))


def test_the_results_light_up_in_the_whole_cloud(home):
    cm, _ = home
    here = {'repos': 'local,second'}
    everything = ['log', 'made.part', 'note-0', 'note-1', 'note-2', 'part-a', 'part-b', 'part-c']
    # the matches alone, as before; around=all: everything in the repositories of the page, the matches marked
    g = ask(cm, 'graph', q='tag:blue', **here)
    assert drawn(g) == ['note-1', 'part-a'] and marked(g) == [] and g['lit'] is False and 'around' not in g['options']
    g = ask(cm, 'graph', q='tag:blue', around='all', **here)
    cloud = drawn(ask(cm, 'graph', max_nodes='all', repos='*'))
    assert drawn(g) == drawn(ask(cm, 'graph', max_nodes='all')) == cloud and set(everything[2:]) <= set(cloud)
    assert marked(g) == ['note-1', 'part-a'] and g['lit'] is True and g['options']['around'] == 'all'
    assert g['stats']['hits'] == 2 and g['stats']['matched'] == g['stats']['drawn'] == len(cloud)
    of = {n['label']: n['m'] for n in g['nodes'] if n['kind'] == 'category'}
    assert of['log'] == 1 and of['made.part'] == 1 and sum(of.values()) == 2
    # the categories and the dates say what "these" are, not what the cloud is
    g = ask(cm, 'graph', cats='made.part', around='all', **here)
    assert drawn(g) == cloud and marked(g) == ['part-a', 'part-b', 'part-c']
    g = ask(cm, 'graph', cats='made.part,log', after='2026-06-01', before='2026-07-01', around='all', **here)
    assert drawn(g) == cloud and marked(g) == ['note-1', 'note-2']
    # what was not known on the day is in neither
    g = ask(cm, 'graph', q='tag:blue', around='all', as_at='2026-04-01', **here)
    assert marked(g) == ['part-a'] and 'part-c' not in drawn(g) and {'note-0', 'part-a', 'part-b'} <= set(drawn(g))
    # words that find nothing are said, and everything stays there; everything matches: nothing to light up
    g = ask(cm, 'graph', q='nothing-like-it', around='all', **here)
    assert drawn(g) == cloud and marked(g) == [] and g['notices'][0] == 'Nothing matches the query.'
    g = ask(cm, 'graph', around='all')
    assert g['lit'] is False and drawn(g) == cloud and g['stats']['capped'] == 0
    c = page_config(web(cm, view='graph', q='tag:blue', around='all', full='1'))
    assert (c['state']['around'], c['state']['full']) == ('all', '1')


def test_what_connects_to_the_results(home):
    cm, _ = home
    assert drawn(ask(cm, 'graph', cats='made.part', q='part-a')) == ['part-a']
    # of any category, whatever the pickers: they say what "these" are (the older neighbors=1 keeps to the pickers)
    g = ask(cm, 'graph', cats='made.part', q='part-a', around='linked')
    assert drawn(g) == ['note-0', 'note-1', 'part-a'] and g['stats']['grown'] == 2 and lines(g) == [('note-0', 'part-a'), ('note-1', 'part-a')]
    assert drawn(ask(cm, 'graph', cats='made.part', q='part-a', neighbors='1')) == ['part-a']
    g = ask(cm, 'graph', cats='made.part', q='part-a', around='linked', as_at='2026-04-01')
    assert drawn(g) == ['note-0', 'part-a']
    for word in ('only', '', 'nonsense'):
        assert drawn(ask(cm, 'graph', cats='made.part', q='part-a', around=word)) == ['part-a']


def test_one_artifact_alone_with_what_connects_to_it_and_in_the_whole_cloud(home):
    cm, _ = home
    g = ask(cm, 'graph', focus='part-a', depth='1')
    assert drawn(g) == drawn(ask(cm, 'graph', focus='part-a', depth='1', around='linked')) == ['note-0', 'note-1', 'part-a']
    g = ask(cm, 'graph', focus='part-a', around='only')
    assert drawn(g) == ['part-a'] and g['notices'][0] == 'part-a alone: 2 artifacts connect to it.'
    g = ask(cm, 'graph', focus='part-a', around='all')
    assert drawn(g) == drawn(ask(cm, 'graph', max_nodes='all')) and marked(g) == ['part-a'] and g['focus']['alias'] == 'part-a'
    assert g['notices'][0] == 'part-a in the whole cloud: 2 artifacts connect to it.'
    assert [n['label'] for n in g['nodes'] if n.get('hop') == 0] == ['part-a'] and not [n for n in g['nodes'] if n.get('hop')]


def test_the_cloud_keeps_to_the_repositories_of_the_page(home):
    cm, _ = home
    parts = lambda g: [x for x in drawn(g) if x.startswith(('part', 'note'))]
    # a host's list: never beyond it; the repositories unticked by default stay out unless the address names them
    host = {'allowed': {'repos': ['local']}}
    assert parts(ask(cm, 'graph', misc=host, repos='local', q='note-1', around='all')) == ['note-0', 'note-1', 'note-2', 'part-a']
    assert parts(ask(cm, 'graph', misc=host, repos='local', q='note-1', around='linked')) == ['note-1', 'part-a']
    assert parts(ask(cm, 'graph', scope={'hide_repos': ['second']}, q='note-1', around='linked')) == ['note-1', 'part-a']
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'meta': {'browse_untick_repos': 'second'}, 'con': False})
    assert r['return'] == 0, r
    assert parts(ask(cm, 'graph', repos='local', q='note-1', around='linked')) == ['note-1', 'part-a']
    assert parts(ask(cm, 'graph', repos='-second', q='note-1', around='linked')) == ['note-1', 'part-a']
    assert parts(ask(cm, 'graph', repos='*', q='note-1', around='linked')) == ['note-1', 'part-a', 'part-b']
    assert parts(ask(cm, 'graph', repos='second', q='part-b', around='linked')) == ['note-1', 'part-b']


def test_the_results_come_before_the_rest_where_not_all_is_drawn(home):
    cm, _ = home
    for i in range(20):
        make(cm, 'local:other-%02d' % i)
    make(cm, 'local:rare-word')
    # all of the cloud unless a number is asked for
    g = ask(cm, 'graph', q='rare', around='all')
    assert g['stats']['capped'] == 0 and len(drawn(g)) > 27 and marked(g) == ['rare-word']
    g = ask(cm, 'graph', q='rare', around='all', max_nodes='10')
    assert len(drawn(g)) == 10 and marked(g) == ['rare-word'] and '(what matches before the rest)' in g['notices'][0]


def test_the_same_map_whatever_is_lit_on_it_and_in_groups(home):
    cm, _ = home
    order = lambda **more: [n['id'] for n in ask(cm, 'graph', **more)['nodes']]
    assert order(max_nodes='all') == order(q='tag:blue', around='all') == order(cats='made.part', q='part-c', around='all')    # (the page lays nodes out in this order)
    g = ask(cm, 'graph', group='repo', q='tag:blue', around='all')
    assert {n['label']: n['m'] for n in g['nodes'] if n['m']} == {'local': 2} and {n['label']: n['n'] for n in g['nodes']}['second'] == 2


def upto(per_day, day):
    return max([n for d, n in per_day if d <= day] or [0])


def test_the_steps_of_play_are_those_the_server_answers_day_by_day(home):
    """The page draws every step of Play from the one answer of today: what it draws for a day is what the server
    answers as at that day - the artifacts, the groups with their counts, the lines between them."""
    cm, _ = home
    g = ask(cm, 'graph', **VIEW)
    grouped = ask(cm, 'graph', group='category', timeline='1', **VIEW)
    opened = ask(cm, 'graph', group='repo', open=','.join(x[2] for x in ask(cm, 'graph', group='repo', **VIEW)['groups'][:1]), timeline='1', **VIEW)
    for day in ('2026-01-01', '2026-02-01', '2026-03-15', '2026-06-01', '2026-06-20', '2026-10-05', '2026-12-31'):
        d = day.replace('-', '')
        then = ask(cm, 'graph', as_at=day, **VIEW)
        assert sorted(n['label'] for n in g['nodes'] if n['kind'] == 'artifact' and n.get('d', '') <= d) == drawn(then), day
        for all_, by in ((grouped, {'group': 'category'}), (opened, {'group': 'repo', 'open': opened['options']['open'][0]})):
            then = ask(cm, 'graph', as_at=day, **dict(VIEW, **by))
            label = {n['id']: n['label'] for n in all_['nodes']}
            assert {n['label']: upto(n['ds'], d) for n in all_['nodes'] if n['kind'] == 'group' and upto(n['ds'], d)} == \
                {n['label']: n['n'] for n in then['nodes'] if n['kind'] == 'group'}, day
            assert sorted(tuple(sorted((label[x['s']], label[x['t']]))) + (upto(x['ws'], d),) for x in all_['links']
                          if x['k'] == 'glink' and upto(x['ws'], d)) == lines(then, 'glink'), day
    # nobody asking for the days of the groups is sent them
    assert not [n for n in ask(cm, 'graph', group='category', **VIEW)['nodes'] if 'ds' in n]


def test_the_days_of_a_run(tmp_path):
    got = T.run_js(tmp_path, '''
var run = playDays('2026-01-01', '2026-12-31', 24), n = 0, asked = [];
for (var i = 0; i < run.length; i = nextDay(i, run.length, 1900, 450)) asked.push(i);       // 1.9 s for an answer
console.log(JSON.stringify({
  n: run.length, first: run[0], last: run[run.length - 1], up: run.every(function (d, i) { return !i || d > run[i - 1]; }),
  short: playDays('2026-03-01', '2026-03-04', 24), one: playDays('2026-03-01', '2026-03-01', 24),
  quick: [nextDay(0, 24, 30, 450), nextDay(23, 24, 30, 450)], slow: asked,
  span: graphSpan([{d: '20260301'}, {}, {ds: [['00000000', 2], ['20260115', 3], ['20260901', 4]]}, {d: '20260801'}]), none: graphSpan([{}])
}));''', ('dayNumber', 'dayOfNumber', 'playDays', 'nextDay', 'graphSpan'))
    assert (got['first'], got['last'], got['up']) == ('2026-01-01', '2026-12-31', True) and 20 <= got['n'] <= 25
    assert got['short'] == ['2026-03-01', '2026-03-02', '2026-03-03', '2026-03-04'] and got['one'] == ['2026-03-01']
    # quick answers: every day of the run; slow ones: every fifth, and the last day all the same
    assert got['quick'] == [1, 24] and got['slow'][:3] == [0, 5, 10] and got['slow'][-1] == got['n'] - 1 and len(got['slow']) <= 6
    assert got['span'] == ['2026-01-15', '2026-09-01'] and got['none'] == ['', '']


def group_keys(cm, keys):
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'meta': {'browse_group_keys': keys}, 'con': False})
    assert r['return'] == 0, r


def groups(g):
    return {n['label']: n['n'] for n in g['nodes'] if n['kind'] == 'group'}


@pytest.fixture()
def labelled(home, tmp_path):
    """The home with labels and a key of its own: `second` is confidential, note-1 raises its own label."""
    cm, uid = home
    p = tmp_path / 'second' / '_cmr.yaml'
    p.write_text(p.read_text(encoding='utf-8') + 'sensitivity: confidential\n', encoding='utf-8')
    for name, category, more in (('note-1', 'log', {'sensitivity': 'highly-confidential', 'source': 'Survey', 'made': {'by': ['hand', 'lab']}}),
                                 ('part-a', 'made.part', {'sensitivity': 'public', 'source': 'survey', 'made': {'by': 'lab'}}),
                                 ('part-b', 'made.part', {'source': 'a, b', 'draft': True}),
                                 ('part-c', 'made.part', {'source': {'not': 'a value'}, 'made': {'by': ['hand', '', None]}})):
        r = cm.access({'category': category, 'command': 'update', 'arg1': '%s,%s' % (name, uid[name][0]), 'meta': more, 'con': False})
        assert r['return'] == 0, r
    return cm


def by_label(cm, value='yes'):
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'meta': {'browse_group_sensitivity': value}, 'con': False})
    assert r['return'] == 0, r


def test_groups_by_label_only_where_they_are_switched_on(labelled):
    cm = labelled
    words = lambda **more: [x[0] for x in page_config(web(cm, **more))['group_by']]
    assert 'sensitivity' not in words()
    # an address does not switch it on: the graph without groups
    g = ask(cm, 'graph', group='sensitivity', cats='made.part,log')
    assert groups(g) == {} and 'group' not in g['options']
    assert page_config(web(cm, view='graph', group='sensitivity'))['state']['group'] == ''
    by_label(cm)
    assert words()[-1] == 'sensitivity' and page_config(web(cm, view='graph', group='sensitivity'))['state']['group'] == 'sensitivity'
    # the word of a host for its own page goes before the configuration, either way
    host = lambda word: [x[0] for x in page_config(web(cm, misc={'group_sensitivity': word}))['group_by']]
    assert 'sensitivity' not in host(False) and 'sensitivity' not in host('no')
    by_label(cm, 'no')
    assert 'sensitivity' not in words() and 'sensitivity' in host(True)


def test_a_label_that_nobody_chose_says_so(home, tmp_path):
    cm, uid = home
    by_label(cm)
    view = {'group': 'sensitivity', 'repos': 'second'}
    n = sum(groups(ask(cm, 'graph', **view)).values())
    assert n > 1 and groups(ask(cm, 'graph', **view)) == {'public (no label)': n}
    # a host's default for what declares none: that label, and still nobody's choice
    assert groups(ask(cm, 'graph', scope={'default_sensitivity': 'general'}, **view)) == {'general (no label)': n}
    # an artifact's own label is a choice, a lower one than the default counts not
    r = cm.access({'category': 'made.part', 'command': 'update', 'arg1': 'part-b,%s' % uid['part-b'][0], 'meta': {'sensitivity': 'public'}, 'con': False})
    assert r['return'] == 0, r
    g = ask(cm, 'graph', **view)
    assert groups(g) == {'public': 1, 'public (no label)': n - 1} and [x[0] for x in g['groups']] == ['public', 'public (no label)']
    assert groups(ask(cm, 'graph', scope={'default_sensitivity': 'general'}, **view)) == {'general (no label)': n}
    key = {x[0]: x[2] for x in g['groups']}
    assert drawn(ask(cm, 'graph', open=key['public'], **view)) == ['part-b']
    # the repository says it: its label alone
    p = tmp_path / 'second' / '_cmr.yaml'
    p.write_text(p.read_text(encoding='utf-8') + 'sensitivity: public\n', encoding='utf-8')
    assert groups(ask(cm, 'graph', **view)) == {'public': n}


def test_the_rarer_switches_stand_behind_more(home):
    html = web(home[0])['html_meta']['html']
    inside = html.split('id="cbr-g-rare"')[1].split('</span>')[0]
    assert all('id="cbr-g-%s"' % x in inside for x in ('core', 'isolated', 'labels')) and html.count('id="cbr-g-core"') == 1
    assert not any('id="cbr-g-%s"' % x in inside for x in ('categories', 'around', 'max', 'all', 'group', 'ways', 'flow'))


def test_groups_by_the_sensitivity_label_the_engine_weighs(labelled):
    cm = labelled
    by_label(cm)
    g = ask(cm, 'graph', group='sensitivity', cats='made.part,log')
    # the machine's own repository declares no label: personal, whatever a lower label of an artifact in it says
    assert groups(g) == {'personal': 4, 'confidential': 2} and [x[0] for x in g['groups']] == ['confidential', 'personal']
    assert g['options']['group_name'] == 'sensitivity'
    key = {x[0]: x[2] for x in g['groups']}
    assert drawn(ask(cm, 'graph', group='sensitivity', open=key['confidential'], cats='made.part,log')) == ['part-b', 'part-c']
    # a call with a clearance: the labels of what it reads alone
    g = ask(cm, 'graph', scope={'clearance': 'confidential'}, group='sensitivity', cats='made.part')
    assert groups(g) == {'confidential': 2}


def test_groups_by_a_key_that_the_configuration_names(labelled):
    cm = labelled
    words = lambda **more: [x[0] for x in page_config(web(cm, **more))['group_by']]
    own = ['category', 'repo', 'tag']
    # no configuration: the engine's own groups, and a key a request names is none
    assert words() == own
    g = ask(cm, 'graph', group='key:source', cats='made.part,log')
    assert groups(g) == {} and 'group' not in g['options'] and len(drawn(g)) == 6
    assert page_config(web(cm, view='graph', group='key:source'))['state']['group'] == ''

    group_keys(cm, [{'key': 'source', 'name': 'source'}, {'key': 'made.by', 'name': 'made by'}, {'key': 'draft'}])
    assert page_config(web(cm))['group_by'][3:] == [['key:source', 'source'], ['key:made.by', 'made by'], ['key:draft', 'draft']]
    assert page_config(web(cm, view='graph', group='key:source'))['state']['group'] == 'key:source'
    g = ask(cm, 'graph', group='key:source', cats='made.part,log')
    assert {k.lower(): n for k, n in groups(g).items()} == {'survey': 2, 'a, b': 1, '(no source)': 3}
    assert g['options']['group_name'] == 'source'
    # a value with a comma in it opens as one group
    key = {x[0]: x[2] for x in g['groups']}
    assert drawn(ask(cm, 'graph', group='key:source', open=key['a, b'], cats='made.part,log')) == ['part-b']
    # a dotted key, a list of values: the one most of the results carry; a yes or no
    assert groups(ask(cm, 'graph', group='key:made.by', cats='made.part,log')) == {'lab': 1, 'hand': 2, '(no made by)': 3}
    assert groups(ask(cm, 'graph', group='key:draft', cats='made.part')) == {'true': 1, '(no draft)': 2}


def test_a_host_names_the_keys_of_its_own_page(labelled):
    cm = labelled
    group_keys(cm, 'draft: a draft')
    page = lambda **more: page_config(cm.access(dict({'category': 'cserver.browse', 'command': 'web', 'con': False, 'urls': dict(T.URLS), 'query': {}, 'misc': {}}, **more)))['group_by'][3:]
    assert page() == [['key:draft', 'a draft']]                                          # the server's configuration, as a text
    assert page(misc={'group_keys': [{'key': 'source'}]}) == [['key:source', 'source']]   # what the host's misc says goes first
    assert page(group_keys=[{'key': 'made.by', 'name': 'by'}], misc={'group_keys': 'source'}) == [['key:made.by', 'by']]
    assert page(query={'group_keys': 'source'}) == [['key:draft', 'a draft']]             # never a word of the address
    r = cm.access({'category': 'cserver.browse', 'command': 'web', 'con': False, 'urls': dict(T.URLS), 'misc': {}, 'group_keys': 'source',
                   'query': {'native_action': 'graph', 'group': 'key:source', 'cats': 'made.part'}})
    assert groups(r['json'])['a, b'] == 1
    # what is no key is left out, a key named twice comes once
    for bad in ('', [], 7, {'key': 'x'}, [{'name': 'no key'}, 5, None, '', ':x', '9x', 'a b']):
        assert page(misc={'group_keys': bad}) in ([['key:draft', 'a draft']], [['key:x', 'x']], []), bad
    assert page(misc={'group_keys': 'a, a:b; c.d'}) == [['key:a', 'a'], ['key:c.d', 'c.d']]


def test_no_two_groups_wear_one_colour_while_there_are_enough(tmp_path):
    got = in_node(tmp_path, '''
var t = window.CBRGraph.tints, names = ['a', 'b', 'c', 'datasheet', 'our own run', 'price quote', 'x', 'y'], many = [];
for (var i = 0; i < 30; i++) many.push('n' + i);
var one = t(names), used = {};
names.forEach(function (n) { used[one[n]] = 1; });
console.log(JSON.stringify({apart: Object.keys(used).length, same: JSON.stringify(t(names.slice().reverse())) === JSON.stringify(one),
                            many: Object.keys(t(many)).length, own: window.CBRGraph.nodeColour({cat: 'x'}, false) === window.CBRGraph.colour('x', false)}));''')
    assert got == {'apart': 8, 'same': True, 'many': 30, 'own': True}


def ways(g):
    return {n['label']: n for n in g['nodes'] if n['kind'] == 'way'}


def reads(g):
    """The lines of the ways in: {(way, what it is joined to)}, and those of a way that reads every category."""
    label = {n['id']: n['label'] for n in g['nodes']}
    some = {(label[x['s']], label[x['t']]) for x in g['links'] if x['k'] == 'reads' and not x.get('all')}
    return some, {(label[x['s']], label[x['t']]) for x in g['links'] if x['k'] == 'reads' and x.get('all')}


def test_the_ways_in_of_the_engines_own_server(home):
    cm, _ = home
    assert ways(ask(cm, 'graph', cats='made.part,log')) == {}                      # a switch: not there unless asked for
    g = ask(cm, 'graph', ways='1', repos='*')
    w = ways(g)
    assert set(w) == {'browse', 'cmeta.configs', 'settings', 'Command line', 'Python', 'HTTP (JSON)', 'AI agent'} and g['stats']['ways'] == 7
    assert w['settings']['url'] == 'http://127.0.0.1:8004/settings' and w['Command line']['url'] == ''
    # a page is joined to what its category declares (uses_categories), nothing more; the others reach every category
    assert ['config', 'cc6bfe174be847ed'] in w['settings']['reads'] and w['browse']['reads'] == w['Python']['reads'] == '*'
    some, every = reads(g)
    assert {x for x in some if x[0] == 'cmeta.configs'} <= {('cmeta.configs', c) for c in ('category', 'config', 'cache', 'repo')}
    assert ('cmeta.configs', 'config') in some and ('AI agent', 'Command line') in some and ('AI agent', 'Python') in some
    assert ('Command line', 'made.part') in every and ('Command line', 'log') in every and not [x for x in every if x[0] == 'settings']
    # the artifacts, their numbers and their connections are those of the graph without the switch
    plain = ask(cm, 'graph', repos='*')
    assert drawn(g) == drawn(plain) and lines(g) == lines(plain) and {k: v for k, v in g['stats'].items() if k != 'ways'} == plain['stats']
    # grouped by category: joined to the groups; other groups, or no categories: no line but to another way
    g = ask(cm, 'graph', ways='1', group='category', repos='*')
    assert ('cmeta.configs', 'config') in reads(g)[0] and ('Python', 'made.part') in reads(g)[1]
    for more in ({'group': 'repo'}, {'categories': '0'}):
        some, every = reads(ask(cm, 'graph', ways='1', repos='*', **more))
        assert every == set() and {x[0] for x in some} == {'AI agent'}


def test_a_page_the_reader_may_not_open_is_no_way_in(home):
    cm, _ = home
    folder = cm.access({'category': 'category', 'command': 'add', 'arg1': 'second:cserver.made-up', 'con': False})
    assert folder['return'] == 0, folder
    api = os.path.join(folder['path'], 'api', 'v1.py')
    with open(api, 'a', encoding='utf-8') as f:
        f.write('\n    def web_(self, ctx, urls, query={}, misc={}):\n        return {"return": 0}\n')
    w = ways(ask(cm, 'graph', ways='1'))
    assert w['made-up']['reads'] is None and w['made-up']['url'].endswith('/made-up')       # nothing says what it reads: no line
    assert not [x for x in reads(ask(cm, 'graph', ways='1', repos='*'))[0] if x[0] == 'made-up']
    assert 'made-up' not in ways(ask(cm, 'graph', ways='1', scope={'hide_repos': ['second']}))
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'meta': {'hide_repos': 'second'}, 'con': False})
    assert r['return'] == 0, r
    assert 'made-up' not in ways(ask(cm, 'graph', ways='1'))


def test_the_ways_in_a_host_or_the_configuration_names(home):
    cm, _ = home
    hosted = {'hosted': True}
    # a site: this page alone, unless it names more
    assert list(ways(ask(cm, 'graph', ways='1', misc=hosted))) == ['cMeta browse']
    given = [{'name': 'Door', 'kind': 'api', 'url': 'https://example.org/door', 'reads': ['made.part', 'log,487a7639093a4685', 'no.such-one'], 'text': ' One\n door '},
             {'name': 'Helper', 'kind': 'ai', 'through': ['Door', 'nobody']}, {'name': 'Old', 'url': 'javascript:alert(1)'},
             {'name': 'cMeta BROWSE', 'kind': 'nonsense', 'url': '/here', 'reads': '*'}, {'kind': 'page'}, 'text', None]
    g = ask(cm, 'graph', ways='1', misc=dict(hosted, ways_in=given), cats='made.part,log')
    w = ways(g)
    assert list(w) == ['cMeta BROWSE', 'Door', 'Helper', 'Old'] and w['Door']['text'] == 'One door'      # (one of a known name takes its place)
    assert [x[0] for x in w['Door']['reads']] == ['made.part', 'log'] and w['Old']['reads'] is None
    assert (w['Door']['url'], w['Old']['url'], w['cMeta BROWSE']['url'], w['cMeta BROWSE']['way']) == ('https://example.org/door', '', '/here', 'page')
    assert reads(g)[0] == {('Door', 'made.part'), ('Door', 'log'), ('Helper', 'Door')}
    # a category the reader may not see is not named
    secret = ask(cm, 'graph', ways='1', misc=dict(hosted, ways_in=[{'name': 'Door', 'reads': ['made.part']}]), scope={'hide_repos': ['local']})
    assert ways(secret)['Door']['reads'] == []
    # the call of the host, then its misc, then the configuration - never a word of the address
    r = cm.access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'meta': {'browse_ways_in': [{'name': 'Script', 'kind': 'python', 'reads': ['log']}]}, 'con': False})
    assert r['return'] == 0, r
    assert 'Script' in ways(ask(cm, 'graph', ways='1')) and 'Python' in ways(ask(cm, 'graph', ways='1'))
    assert list(ways(ask(cm, 'graph', ways='1', misc=hosted, ways_in='[{"name": "X"}]'))) == ['cMeta browse', 'Script']
    r = cm.access({'category': 'cserver.browse', 'command': 'web', 'con': False, 'urls': dict(T.URLS), 'misc': dict(hosted, ways_in=given),
                   'ways_in': [{'name': 'Mine'}], 'query': {'native_action': 'graph', 'ways': '1'}})
    assert list(ways(r['json'])) == ['cMeta browse', 'Mine']


def test_the_ring_of_the_ways_in(tmp_path):
    got = in_node(tmp_path, '''
var b = {x0: -400, y0: -200, x1: 400, y1: 200}, wants = [0, null, Math.PI, null, -Math.PI / 2, null, null];
var r = window.CBRGraph.ringOf(b, wants), out = true, apart = 1e9;
for (var i = 0; i < r.length; i++) {
  out = out && Math.pow(r[i].x / 400, 2) + Math.pow(r[i].y / 200, 2) > 1.1;
  for (var j = 0; j < i; j++) apart = Math.min(apart, Math.hypot(r[i].x - r[j].x, r[i].y - r[j].y));
}
console.log(JSON.stringify({outside: out, apart: apart, right: r[0].x > 0, left: r[2].x < 0, none: window.CBRGraph.ringOf(b, []).length,
                            alone: window.CBRGraph.ringOf(b, [null])[0].y < -200}));''')
    assert got['outside'] and got['apart'] > 150 and got['right'] and got['left'] and got['none'] == 0 and got['alone']


def test_the_dots_of_the_flow_go_on_along_the_lines(tmp_path):
    with open(os.path.join(T.JS, 'flow.js'), encoding='utf-8') as f:
        flow = f.read()
    got = in_node(tmp_path, flow + '''
var F = window.CBRFlow, lines = [[0, 0, 100, 0, 'c', 'hub', 'artifact'], [100, 0, 100, 200, 'c', 'way', 'hub'], [9, 9, 9, 9, 'c', 'x', 'y']];
var next = F.byStart(lines), first = function () { return 0; }, last = function (n) { return n - 1; };
console.log(JSON.stringify({
  next: next, along: F.advance(lines, next, 0, 0.25, 25, 1, first), zoomed: F.advance(lines, next, 0, 0.25, 25, 2, first),
  on: F.advance(lines, next, 0, 0.9, 25, 1, first), anew: F.advance(lines, next, 1, 0.99, 25, 1, last), dot: F.advance(lines, next, 2, 0, 0.5, 1, first),
  calm: [F.calm(), (window.matchMedia = function (q) { return {matches: /reduce/.test(q)}; }, F.calm())]
}));''')
    assert got['next'] == {'artifact': [0], 'hub': [1], 'y': [2]}
    assert got['along'] == [0, 0.5] and got['zoomed'] == [0, 0.375]          # as fast on the screen at any zoom
    assert got['on'] == [1, 0] and got['anew'] == [2, 0] and got['dot'] == [2, 0.5]
    assert got['calm'] == [False, True]


def test_flow_is_off_unless_the_address_asks(home):
    cm, _ = home
    r = web(cm, view='graph')
    assert page_config(r)['state']['flow'] == '' and 'js/flow.js?v=' in r['html_meta']['page_extra_style']
    assert page_config(web(cm, view='graph', flow='1'))['state']['flow'] == '1'


SLIDES = [{'title': 'One', 'text': 'A few\nwords', 'view': 'view=graph&group=category&open=a,b&q=%22two+words%22'},
          {'title': 'Two', 'view': 'http://127.0.0.1:8004/browse?view=browse&cats=log&full=1&slides=x&slide=9&uid=1&nonsense=2'},
          {'view': '?q=what?&view=nonsense'}, {'title': 'Words alone'}, {'other': 1}, 'text', None]


def test_the_slides_an_artifact_holds(home):
    cm, uid = home
    with open(os.path.join(uid['note-1'][1], '_desc.json'), 'w', encoding='utf-8') as f:
        json.dump({'slides': SLIDES}, f)
    out = ask(cm, 'slides', cref='log::note-1')
    assert [s['title'] for s in out['slides']] == ['One', 'Two', '', 'Words alone'] and out['title'] == 'note-1'
    # the words of the address alone, whatever address was pasted; the window, the slides and an open artifact are not a view's
    assert out['slides'][0]['view'] == {'view': 'graph', 'group': 'category', 'open': 'a,b', 'q': '"two words"'}
    assert out['slides'][1]['view'] == {'view': 'browse', 'cats': 'log'}
    assert out['slides'][2]['view'] == {'view': 'graph', 'q': 'what?'} and out['slides'][3]['view'] == {'view': 'graph'}
    assert out['slides'][0]['text'] == 'A few\nwords' and out['cref'].endswith('::' + uid['note-1'][0])
    # its detail and its page offer them; one without slides does not
    assert ask(cm, 'artifact', uid=uid['note-1'][0])['slides'] == 4 and 'slides' not in ask(cm, 'artifact', uid=uid['note-2'][0])

    def page(name):
        r = cm.access({'category': 'cserver.cref', 'command': 'web', 'con': False, 'urls': dict(T.URLS), 'misc': dict(T.LOCAL),
                       'query': {'cref': 'log::%s,%s' % (name, uid[name][0])}})
        return r['html_meta']['html']
    assert 'Present its 4 slides</a>' in page('note-1') and 'slides=' + out['cref'] in page('note-1') and 'cxr-slides' not in page('note-2')
    c = page_config(web(cm, slides='log::note-1', slide='2'))
    assert (c['state']['slides'], c['state']['slide']) == ('log::note-1', '2')


def test_slides_that_are_not_there_are_said(home):
    cm, uid = home
    say = lambda ref, scope=None: web(cm, scope=scope, native_action='slides', cref=ref)['json'].get('error') or ''
    assert 'holds no slides' in say('log::note-2')
    assert 'no such artifact' in say('log::nothing-like-it') and say('') != ''
    with open(os.path.join(uid['part-b'][1], '_desc.json'), 'w', encoding='utf-8') as f:
        json.dump({'slides': [{'title': 'kept apart'}]}, f)
    assert say('made.part::part-b') == ''
    hidden = say('made.part::part-b', scope={'hide_repos': ['second']})
    assert 'no such artifact' in hidden and 'kept apart' not in hidden


def test_a_view_is_copied_as_a_slide(tmp_path):
    import yaml
    got = T.run_js(tmp_path, '''
console.log(JSON.stringify({
  yaml: slideYaml('"a200" \\u00b7 demo: #1', 'view=graph&q=a200&cats=demo.chip,demo.system&around=all'),
  at: [clampSlide('', 5), clampSlide('3', 5), clampSlide(0, 5), clampSlide(6, 5), clampSlide('x', 1)]
}));''', ('slideYaml', 'clampSlide'))
    assert yaml.safe_load(got['yaml']) == [{'title': '"a200" \u00b7 demo: #1', 'text': '', 'view': 'view=graph&q=a200&cats=demo.chip,demo.system&around=all'}]
    assert got['at'] == [1, 3, 1, 5, 1]
