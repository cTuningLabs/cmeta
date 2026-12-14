"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Names change, UIDs stay (2026-12-14): what the engine's pages keep of a category or a repository is alias,UID, found
again by the UID, so that a rename loses nothing and the page shows the name of today:

- /browse: the favourite categories (browse_favourite_categories of the cserver config), and the UIDs of the
  repositories it answers with (the last one used for a new artifact and for Move to is kept in the browser as
  alias,UID);
- /projects: the buttons of the customized view keep page_category (the page's category as alias,UID) beside page.

A value kept before (a bare alias) is converted on the first read - for a viewer who may change it, from a page of
this server -; one that names nothing here is kept as it is. A category is renamed as cMeta lets one do it (cx
category move refuses a new alias): its folder moved with its _cmeta (the UID stays), the folder of its artifacts
too, the repository reindexed. Each test runs in a fresh CMETA_HOME.
"""

import json
import os

import pytest
import yaml

from cmeta import CMeta

BROWSE_URLS = {'url': 'http://127.0.0.1:8004/browse?', 'url_files': 'http://127.0.0.1:8004/browse/',
               'url_server': 'http://127.0.0.1:8004/'}
PROJECTS_URLS = {'url': 'http://127.0.0.1:8004/projects?', 'url_files': 'http://127.0.0.1:8004/projects/',
                 'url_server': 'http://127.0.0.1:8004/'}
BOTH = {'client_local': True, 'same_origin': True}      # a page of this server, in a browser on its own machine
LINK = {'client_local': True}                           # the same browser, a followed link (no page's own call)
ELSEWHERE = {'same_origin': True}                       # a page of this server, in a browser elsewhere

PAGE_API = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path=__file__, **kwargs)

    def web_(self, ctx, urls, query={}, misc={}):
        return {'return': 0, 'html_meta': {'html': '<p>hello</p>'}}
'''


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    """A fresh home with a repository "mine": a category demo.things with two artifacts, and a page cserver.hello."""
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path))
    cm = CMeta(home=str(tmp_path))
    ok(cm.access({'category': 'repo', 'command': 'create', 'arg1': 'mine', 'con': False}))
    ok(cm.access({'category': 'category', 'command': 'add', 'arg1': 'mine:demo.things', 'con': False}))
    for a in ('first', 'second'):
        ok(cm.access({'category': 'demo.things', 'command': 'create', 'arg1': 'mine:' + a, 'con': False}))
    r = ok(cm.access({'category': 'category', 'command': 'add', 'arg1': 'mine:cserver.hello', 'con': False,
                      'meta': {'name': 'Hello - a page of my own'}}))
    with open(os.path.join(r['path'], 'api', 'v1.py'), 'w', encoding='utf-8') as f:
        f.write(PAGE_API)
    return cm


def ok(r):
    assert r.get('return', 1) == 0, r
    return r


def uid_of(cm, cat, name):
    r = ok(cm.access({'category': cat, 'command': 'find', 'arg1': name, 'con': False}))
    assert len(r['artifacts']) == 1, r['artifacts']
    return r['artifacts'][0]['cmeta_ref_parts']['artifact_uid'].lower()


def rename_category(cm, old, new):
    """A category renamed by hand, keeping its UID: its folder with its _cmeta, the folder of its artifacts, then the
    repository reindexed (cx category move refuses a new alias: "Please create a new category instead")."""
    r = ok(cm.access({'category': 'category', 'command': 'find', 'arg1': old, 'con': False}))
    folder = r['artifacts'][0]['path']
    repo = os.path.dirname(os.path.dirname(folder))
    os.rename(folder, os.path.join(os.path.dirname(folder), new))
    if os.path.isdir(os.path.join(repo, old)):
        os.rename(os.path.join(repo, old), os.path.join(repo, new))
    ok(cm.access({'category': 'repo', 'command': 'reindex', 'arg1': 'mine', 'con': False}))


def browse(cm, misc=None, **query):
    r = ok(cm.access({'category': 'cserver.browse', 'command': 'web', 'con': False, 'urls': dict(BROWSE_URLS),
                      'query': query, 'misc': dict(misc or {})}))
    return r


def browse_json(cm, misc, na, **query):
    out = browse(cm, misc, native_action=na, **query)['json']
    assert 'error' not in out, out
    return out


def favs_kept(cm):
    r = ok(cm.access({'category': 'config', 'command': 'read', 'arg1': 'cserver', 'con': False}))
    return (r.get('config_cmeta') or {}).get('browse_favourite_categories')


def set_favs(cm, value):
    ok(cm.access({'category': 'config', 'command': 'set', 'arg1': 'cserver', 'con': False,
                  'meta': {'browse_favourite_categories': value}}))


def shown(favs):
    return [(f['name'], f['uid'], f['here']) for f in favs]


# ------------------------------------------------------------------------------------------------ /browse favourites
def test_a_starred_category_keeps_its_star_after_a_rename(cm):
    uid = uid_of(cm, 'category', 'demo.things')
    r = browse_json(cm, BOTH, 'favourite', cat='demo.things', on='yes')
    assert r['changed'] is True and shown(r['favourite_refs']) == [('demo.things', uid, True)]
    assert r['favourites'] == ['demo.things']                         # the names, as the answer always had them
    assert favs_kept(cm) == ['demo.things,' + uid]                     # kept as alias,UID

    rename_category(cm, 'demo.things', 'demo.renamed')
    # the page, as it opens: what the config holds, then the answer of options found by the UID - the name of today
    html = browse(cm, BOTH)['html_meta']['html']
    assert json.loads(html.split('var CONFIG = ', 1)[1].split(';</script>', 1)[0])['favourite_refs'] == ['demo.things,' + uid]
    o = browse_json(cm, BOTH, 'options')
    assert shown(o['favourite_refs']) == [('demo.renamed', uid, True)]
    assert dict(o['cats']).get('demo.renamed') == 2 and 'demo.things' not in dict(o['cats'])
    assert favs_kept(cm) == ['demo.renamed,' + uid]                    # kept under its name of today from this read on
    # starred again by its name of today: the same favourite; unstarred by it: gone
    assert browse_json(cm, BOTH, 'favourite', cat='demo.renamed,' + uid, on='yes')['changed'] is False
    r = browse_json(cm, BOTH, 'favourite', cat='demo.renamed', on='no')
    assert r['favourite_refs'] == [] and r['favourites'] == []
    assert favs_kept(cm) == []


def test_favourites_of_before_are_kept_as_alias_uid_on_the_first_read_losing_nothing(cm):
    uid, log = uid_of(cm, 'category', 'demo.things'), uid_of(cm, 'category', 'log')
    before = ['demo.things', 'gone.cat', 'log']
    set_favs(cm, before)
    want = [('demo.things', uid, True), ('gone.cat', '', False), ('log', log, True)]
    # read by a viewer who may not write, or through a followed link: found by the UID, nothing written
    assert shown(browse_json(cm, ELSEWHERE, 'options')['favourite_refs']) == want
    assert shown(browse_json(cm, LINK, 'options')['favourite_refs']) == want
    assert favs_kept(cm) == before
    # the first read by a page of this server for one who may write everything: kept as alias,UID - one it cannot
    # find stays as it is
    assert shown(browse_json(cm, BOTH, 'options')['favourite_refs']) == want
    assert favs_kept(cm) == ['demo.things,' + uid, 'gone.cat', 'log,' + log]
    # read again: nothing more to write
    assert shown(browse_json(cm, BOTH, 'reload')['favourite_refs']) == want
    assert favs_kept(cm) == ['demo.things,' + uid, 'gone.cat', 'log,' + log]
    # a category no longer here (renamed before it was kept with its UID): its bare alias stays as it was
    rename_category(cm, 'demo.things', 'demo.renamed')
    set_favs(cm, ['demo.things'])
    assert shown(browse_json(cm, BOTH, 'options')['favourite_refs']) == [('demo.things', '', False)]
    assert favs_kept(cm) == ['demo.things']


def test_favourites_read_back_from_a_list_split_at_its_commas(cm):
    """/settings shows a list as text and saves it split at its commas: the UID after an alias is that alias's own."""
    uid, log = uid_of(cm, 'category', 'demo.things'), uid_of(cm, 'category', 'log')
    r = ok(cm.access({'category': 'cserver.settings', 'command': 'web', 'con': False, 'urls': dict(BROWSE_URLS),
                      'misc': dict(BOTH), 'query': {'native_action': 'set', 'config': 'cserver',
                                                     'key': 'browse_favourite_categories',
                                                     'value': 'log,%s, demo.things,%s' % (log, uid)}}))
    assert 'error' not in r['json'], r['json']
    assert favs_kept(cm) == ['log', log, 'demo.things', uid]           # what /settings keeps
    assert shown(browse_json(cm, ELSEWHERE, 'options')['favourite_refs']) == [('log', log, True), ('demo.things', uid, True)]
    browse_json(cm, BOTH, 'options')
    assert favs_kept(cm) == ['log,' + log, 'demo.things,' + uid]
    # a text with commas (cx config set --meta.browse_favourite_categories=...), and the same category twice: once
    set_favs(cm, 'demo.things,%s,log,demo.things' % uid)
    assert shown(browse_json(cm, ELSEWHERE, 'options')['favourite_refs']) == [('demo.things', uid, True), ('log', log, True)]


def test_a_favourite_is_named_by_alias_uid_or_its_uid(cm):
    uid = uid_of(cm, 'category', 'demo.things')
    assert 'no category' in browse(cm, BOTH, native_action='favourite', cat='0123456789abcdef', on='yes')['json']['error']
    assert browse_json(cm, BOTH, 'favourite', cat=uid, on='yes')['favourite_refs'][0]['name'] == 'demo.things'
    # an alias that does not match the UID: the UID decides (the engine's rule)
    assert browse_json(cm, BOTH, 'favourite', cat='other.name,' + uid, on='yes')['changed'] is False
    assert favs_kept(cm) == ['demo.things,' + uid]


# ------------------------------------------------------------------------------------------------ /browse repositories
def test_browse_answers_repositories_with_their_uids(cm):
    mine = uid_of(cm, 'repo', 'mine')
    o = browse_json(cm, BOTH, 'options')
    assert o['repo_uids']['mine'] == mine and all(len(u) == 16 for u in o['repo_uids'].values())
    c = browse_json(cm, BOTH, 'create', cat='demo.things', repo='mine', alias='third', tags='')
    assert c['repo'] == 'mine' and c['repo_uid'] == mine
    ok(cm.access({'category': 'repo', 'command': 'create', 'arg1': 'other', 'con': False}))
    other = uid_of(cm, 'repo', 'other')
    browse_json(cm, BOTH, 'reload')
    t = browse_json(cm, BOTH, 'move_targets', uid=c['uid'])
    assert ['other', 0, other] in t['repos']
    m = browse_json(cm, BOTH, 'move', uid=c['uid'], repo=other)          # a repository named by its UID
    assert (m['from'], m['from_uid'], m['to'], m['to_uid']) == ('mine', mine, 'other', other)
    back = browse_json(cm, BOTH, 'move', uid=c['uid'], repo=m['from_uid'])   # Undo: by the UID it came from
    assert back['to'] == 'mine'


# ------------------------------------------------------------------------------------------------ /projects buttons
def projects(cm, na, misc=None, **query):
    r = ok(cm.access({'category': 'cserver.projects', 'command': 'web', 'con': False, 'urls': dict(PROJECTS_URLS),
                      'misc': dict(BOTH if misc is None else misc), 'query': dict(query, native_action=na)}))
    assert 'error' not in r['json'], r['json']
    return r['json']


def button(v, title):
    return {b['title']: b for b in v['buttons']}[title]


def desc_of(cm, uid):
    a = ok(cm.access({'category': 'cserver.projects', 'command': 'find', 'arg1': uid, 'con': False}))['artifacts'][0]
    p = os.path.join(a['path'], '_desc.yaml')
    with open(p, encoding='utf-8') as f:
        text = f.read()
    return p, text, yaml.safe_load(text)


def test_a_button_opens_its_page_after_the_page_is_renamed(cm):
    uid = uid_of(cm, 'category', 'cserver.hello')
    projects(cm, 'view_make', repo='mine')
    q = projects(cm, 'view_save', page='hello?x=1', title='Hello with x', section='mine')['button']
    assert q['page_category'] == 'cserver.hello,' + uid
    rename_category(cm, 'cserver.hello', 'cserver.hi')
    v = projects(cm, 'view', misc={})
    for title, page in (('Hello', 'hi'), ('Hello with x', 'hi?x=1')):
        b = button(v, title)
        assert (b['page'], b['href'], b['missing'], b['page_category']) == \
            (page, PROJECTS_URLS['url_server'] + page, False, 'cserver.hi,' + uid), b
    assert [p['page'] for p in v['loose']] == []                       # the renamed page is in the view
    # a change of the button writes its page as today, its UID kept; Undo gives that back
    h = button(v, 'Hello')
    ch = projects(cm, 'view_save', uid=h['uid'], title='Hi')
    assert ch['changed'] and ch['old']['page'] == 'hi'
    d = desc_of(cm, h['uid'])[2]
    assert (d['page'], d['page_category']) == ('hi', 'cserver.hi,' + uid)
    projects(cm, 'view_save', uid=h['uid'], title=ch['old']['title'], page=ch['old']['page'])
    assert desc_of(cm, h['uid'])[2]['page_category'] == 'cserver.hi,' + uid


def test_buttons_of_before_get_their_page_category_on_the_first_read(cm):
    uid = uid_of(cm, 'category', 'cserver.hello')
    projects(cm, 'view_make', repo='mine')
    hello = button(projects(cm, 'view', misc={}), 'Hello')
    # the button as an engine of before wrote it: no page_category (its other keys and text as they are)
    path, text, d = desc_of(cm, hello['uid'])
    lines = [x for x in text.splitlines() if not x.startswith('page_category:')]
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n# a comment of its own\n')
    old = open(path, encoding='utf-8').read()
    # read by one who may not change the view, or through a followed link: found by its name, nothing written
    for misc in ({}, LINK, {'ctuning_server': True, 'client_local': True, 'same_origin': True}):
        b = button(projects(cm, 'view', misc=misc), 'Hello')
        assert (b['page'], b['missing'], b['page_category']) == ('hello', False, 'cserver.hello,' + uid)
        assert open(path, encoding='utf-8').read() == old
    # the first read by a page of this server for one who may change it: that one key written, the rest kept
    projects(cm, 'view')
    new = open(path, encoding='utf-8').read()
    assert [x for x in new.splitlines() if not x.startswith('page_category:')] == old.splitlines()   # one line more
    assert yaml.safe_load(new)['page_category'] == 'cserver.hello,' + uid
    assert {k: v for k, v in yaml.safe_load(new).items() if k != 'page_category'} == \
        {k: v for k, v in d.items() if k != 'page_category'}
    # from then on a rename does not lose it
    rename_category(cm, 'cserver.hello', 'cserver.hi')
    assert button(projects(cm, 'view', misc={}), 'Hello')['page'] == 'hi'


def test_a_page_changed_without_its_page_category_is_found_by_its_name(cm):
    """An older cMeta that keeps the view in the same repository (or a hand edit) changes page: and leaves
    page_category as it was: the alias page_category was written with is no longer that page's - page: decides."""
    hello, settings = uid_of(cm, 'category', 'cserver.hello'), uid_of(cm, 'category', 'cserver.settings')
    projects(cm, 'view_make', repo='mine')
    b = button(projects(cm, 'view', misc={}), 'Hello')
    path, text, d = desc_of(cm, b['uid'])
    assert d['page_category'] == 'cserver.hello,' + hello and text.count('page: hello\n') == 1
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text.replace('page: hello\n', 'page: settings\n'))
    old = open(path, encoding='utf-8').read()
    # found by its page's name, shown with that page's alias,UID; nothing written for a reader who may not change it
    x = {y['uid']: y for y in projects(cm, 'view', misc={})['buttons']}[b['uid']]
    assert (x['page'], x['href'], x['missing'], x['page_category']) == \
        ('settings', PROJECTS_URLS['url_server'] + 'settings', False, 'cserver.settings,' + settings)
    assert open(path, encoding='utf-8').read() == old
    # one who may change the view: its page_category follows its page from this first read on
    projects(cm, 'view')
    d = desc_of(cm, b['uid'])[2]
    assert (d['page'], d['page_category']) == ('settings', 'cserver.settings,' + settings)


def test_a_page_this_machine_does_not_have_keeps_what_its_button_keeps(cm):
    projects(cm, 'view_make', repo='mine')
    nb = projects(cm, 'view_save', page='monitor?watch=x', title='Monitor', section='Elsewhere')['button']
    assert nb['page_category'] == ''                                   # no page of that name here: nothing to keep
    # a button whose page is on another machine (its UID is not here): kept through a change and a delete + restore
    path, text, d = desc_of(cm, nb['uid'])
    d['page_category'] = 'cserver.monitor,0123456789abcdef'
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(yaml.safe_dump(d, sort_keys=False))
    b = button(projects(cm, 'view'), 'Monitor')
    assert (b['missing'], b['page'], b['page_category']) == (True, 'monitor?watch=x', 'cserver.monitor,0123456789abcdef')
    projects(cm, 'view_save', uid=nb['uid'], title='Monitor x', page=b['page'])
    assert desc_of(cm, nb['uid'])[2]['page_category'] == 'cserver.monitor,0123456789abcdef'
    gone = projects(cm, 'view_discard', uid=nb['uid'])
    assert projects(cm, 'view_restore', removed=gone['removed'])['button']['page_category'] == 'cserver.monitor,0123456789abcdef'
    # another page given: its own (none here), never the old one
    projects(cm, 'view_save', uid=nb['uid'], page='monitor2')
    assert 'page_category' not in desc_of(cm, nb['uid'])[2]
    # an address instead of a page: no page_category
    projects(cm, 'view_save', uid=nb['uid'], page='hello')
    assert desc_of(cm, nb['uid'])[2]['page_category'].startswith('cserver.hello,')
    projects(cm, 'view_save', uid=nb['uid'], url='https://example.org/x')
    assert 'page_category' not in desc_of(cm, nb['uid'])[2]
