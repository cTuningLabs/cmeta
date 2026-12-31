"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The code of a category in dated entries (`api_dated: yes`, test_code_in_time.py) in ONE process that lives on - a
server, a long script - and asks for one date after another while the files change:

- the helper modules of an entry are its own, also those that a command imports when it runs, whatever entry was
  loaded before; what lies outside the folder of the code is one for all dates;
- a helper module with an error in it fails every call until it is mended, and is then loaded: never the code of
  before in its place;
- a call made with an `as_at` of its own runs the code of the date of the RUN;
- an entry taken away, a category moved to another repository, or renamed by hand, are followed;
- a version whose code begins later is not run before it; a failure names the file of the entry;
- the word `api_dated` in every shape that a yes has in the engine's metas;
- of the entries of one day the name that sorts last runs, and `code_add` refuses one that would never run;
- the page that lists the web categories finds one whose page is in a dated entry that has begun.

Made-up names only; the dates are in 2020 or in 2999. The story runs once, in a cMeta home of its own under pytest's
temporary folder, in a process of its own.

    python -m pytest test_code_in_time_lives_on.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_code_in_time as T

MORE = '''
    def lazy_(self, ctx):
        """A helper module that is imported when the command runs."""
        from . import late
        return {'return': 0, 'label': LABEL, 'late': late.NAME}

    def shared_(self, ctx):
        """A module of the category's folder, outside the folder of the code."""
        from .. import shared
        return {'return': 0, 'label': LABEL, 'shared': shared.NAME}

    def fails_(self, ctx):
        """A failure in a helper module."""
        from . import late
        return late.fail()

    def takes_(self, ctx, as_at = None):
        """A command that takes the word itself."""
        return {'return': 0, 'label': LABEL, 'as_at': as_at}

    def nested_(self, ctx):
        """Calls a command with a date of its own."""
        r = self.cm.access({'category': 'demo.timed', 'command': 'takes', 'as_at': '20200801', 'con': False})
        return {'return': r['return'], 'label': r.get('label'), 'as_at': r.get('as_at'), 'error': r.get('error')}
'''

LATE = '''NAME = %r


def fail():
    raise RuntimeError('a made-up failure: ' + NAME)
'''

SCRIPT = r'''
import json, os, pathlib, shutil, sys, traceback
sys.path.insert(0, sys.argv[2])
import test_code_in_time as T
import test_code_in_time_lives_on as L
from cmeta import CMeta
from cmeta.utils import sys as cm_sys

cm_sys.HELPER_CHECK_SECONDS = 0                         # (a changed helper module is seen by the next call)
box = pathlib.Path(sys.argv[1])
one, two = box / 'r-one', box / 'r-two'
timed = one / 'category' / 'demo.timed'
cm = CMeta()
out = {}


def ask(**words):
    r = cm.access(dict({'category': 'demo.timed', 'command': 'which', 'con': False}, **words))
    return {k: r[k] for k in ('return', 'error', 'label', 'helper', 'entry', 'late', 'shared', 'as_at', 'copied_from') if k in r}


def put(path, text, later):
    """A file written, with a time of its own (a write in the same tick would keep the time)."""
    path.write_bytes(text.encode('utf-8'))
    os.utime(path, (1600000000 + later, 1600000000 + later))


for repo in (one, two):
    cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(repo), 'quiet': True, 'con': False})
cm.access({'reindex': True, 'con': False})

# --- the helper modules of each entry, one date after another
for name, words in (('march', {'as_at': '20200315'}), ('july', {'as_at': '20200715'}), ('march again', {'as_at': '20200315'}), ('january', {'as_at': '20200115'})):
    out[name] = ask(**words)
    out[name + ', lazy'] = ask(command = 'lazy', **words)
    out[name + ', shared'] = ask(command = 'shared', **words)

try:
    ask(command = 'fails', as_at = '20200315')
except RuntimeError as e:
    out['a failure'] = {'says': str(e), 'files': [f.filename.replace('\\', '/') for f in traceback.extract_tb(e.__traceback__)]}

out['nested'] = ask(command = 'nested', as_at = '20200315')
out['v2 before its first code'] = ask(as_at = '20200715', api = 2)
out['v2 from its first code on'] = ask(as_at = '20201015', api = 2)
out['v1 where the newest entry holds v2 alone'] = ask(as_at = '20201015')

# --- a helper module with an error in it, then mended
helper = timed / 'ck' / '20200701' / 'api' / 'helper.py'
put(helper, 'NAME = (\n', 10)
out['broken'] = ask(as_at = '20200715')
out['broken, again'] = ask(as_at = '20200715')
out['broken, another date'] = ask(as_at = '20200315')
put(helper, "NAME = 'mended'\n", 20)
out['mended'] = ask(as_at = '20200715')

# --- an entry taken away and put back
shutil.move(str(timed / 'ck' / '20200701'), str(box / 'aside'))
out['taken away'] = ask(as_at = '20200715')
shutil.move(str(box / 'aside'), str(timed / 'ck' / '20200701'))
out['put back'] = ask(as_at = '20200715')

# --- the entries of one day
for tag in ('fix-9', 'fix-10'):
    T.code_of(timed / 'ck' / ('20200701-' + tag) / 'api', tag, L.MORE)
out['fix-9 and fix-10'] = ask(as_at = '20200715')
out['code_add that would never run'] = ask(category = 'category', command = 'code_add', arg1 = 'demo.timed', day = '20200701', tag = 'a')
out['nothing was made'] = not (timed / 'ck' / '20200701-a').exists()
out['code_add of that day'] = ask(category = 'category', command = 'code_add', arg1 = 'demo.timed', day = '20200701', tag = 'g')
out['its entry runs'] = ask(as_at = '20200715')

# --- the word in its shapes
out['word'] = {}
for word in ('yes', 'on', 'True', '1', '"yes"', '"1"', 'no', '0', 'ture', '[yes]', '""'):
    T.write(one / 'category' / 'demo.word' / '_cmeta.yaml', T.meta('demo.word', '3d4e5f6071829304', 'api_dated: %s\n' % word))
    cm.access({'reindex': True, 'con': False})
    out['word'][word] = ask(category = 'demo.word').get('label')

# --- the pages of a server: one that has its page in a dated entry
r = cm.access({'category': 'category', 'command': 'find', 'arg1': 'cserver.projects', 'con': False})
page = cm_sys.load_module(os.path.join(r['artifacts'][0]['path'], 'api', 'v1.py'), {}, init_class = 'Category', cmeta = cm, self_meta = r['artifacts'][0]['cmeta'])
scan = page['cache']['initialized_class']._scan()
out['pages'] = sorted(p['alias'] for p in scan['pages'] if 'demo' in p['alias'])
out['no pages'] = sorted(p['alias'] for p in scan['others'] if 'demo' in p['alias'])

# --- moved to another repository, then renamed by hand
out['move'] = ask(category = 'category', command = 'move', arg1 = 'demo.timed', arg2 = 'r-two:')
out['moved, march'] = ask(as_at = '20200315')
new = two / 'category' / 'demo.renamed'
(two / 'category' / 'demo.timed').rename(new)
T.write(new / '_cmeta.yaml', (new / '_cmeta.yaml').read_text(encoding = 'utf-8').replace('demo.timed', 'demo.renamed'))
cm.access({'reindex': True, 'con': False})
out['renamed, march'] = ask(category = 'demo.renamed', as_at = '20200315')
out['renamed, march, lazy'] = ask(category = 'demo.renamed', command = 'lazy', as_at = '20200315')
out['renamed, by its UID'] = ask(category = T.TIMED_UID, as_at = '20200315')
out['its old name'] = ask(as_at = '20200315')
sys.stdout.write('ANSWER ' + json.dumps(out, default = str))
'''


def code_of(folder, label):
    T.code_of(folder, label, MORE)
    T.write(folder / 'late.py', LATE % ('late of ' + label))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """What one living process was answered."""
    box = tmp_path_factory.mktemp('code-lives-on')
    (box / 'home').mkdir()
    for name, uid in (('r-one', '0a1b2c3d4e5f6071'), ('r-two', '1b2c3d4e5f607182')):
        T.write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, T.REPO_CATEGORY))

    timed = box / 'r-one' / 'category' / 'demo.timed'
    T.write(timed / '_cmeta.yaml', T.meta('demo.timed', T.TIMED_UID, 'api_dated: yes\n'))
    T.write(timed / 'shared.py', "NAME = 'one for all dates'\n")
    code_of(timed / 'api', 'the folder api')
    code_of(timed / 'ck' / '20200301' / 'api', 'march')
    code_of(timed / 'ck' / '20200701' / 'api', 'july')
    T.write(timed / 'ck' / '20200901' / 'api' / 'v2.py', T.CODE % {'label': 'v2 of september', 'more': ''})
    T.write(timed / 'ck' / '20200901' / 'api' / 'helper.py', "NAME = 'helper of september'\n")

    word = box / 'r-one' / 'category' / 'demo.word'
    T.write(word / '_cmeta.yaml', T.meta('demo.word', '3d4e5f6071829304'))
    code_of(word / 'api', 'the folder api')
    code_of(word / 'ck' / '20200301' / 'api', 'dated')

    PAGE = '\n    def web_(self, ctx):\n        return {"return": 0}\n'
    for name, uid, more, day in (('cserver.demo-dated', '4e5f607182930415', 'api_dated: yes\n', '20200301'),
                                 ('cserver.demo-later', '5f60718293041526', 'api_dated: yes\n', '29990101'),
                                 ('cserver.demo-silent', '6071829304152637', '', '20200301')):
        folder = box / 'r-one' / 'category' / name
        T.write(folder / '_cmeta.yaml', T.meta(name, uid, more))
        T.code_of(folder / 'api', 'no page')
        T.code_of(folder / 'ck' / day / 'api', 'a page', PAGE)

    env = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
    env.update({'CMETA_HOME': str(box / 'home'), 'PYTHONPATH': str(T.PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(T.PACKAGE / 'internal-repo'),
                'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
    script = box / 'lives.py'
    T.write(script, SCRIPT)
    p = subprocess.run([sys.executable, str(script), str(box), str(pathlib.Path(__file__).resolve().parent)], stdin = subprocess.DEVNULL,
                       stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = env, timeout = 600)
    said = p.stdout.decode('utf-8', 'replace')
    assert p.returncode == 0 and 'ANSWER ' in said, said[-1500:]
    return json.loads(said[said.index('ANSWER ') + 7:])


def test_each_date_runs_its_own_helper_modules_also_those_imported_later(story):
    for name, label, entry in (('march', 'march', '20200301'), ('july', 'july', '20200701'), ('march again', 'march', '20200301'), ('january', 'the folder api', None)):
        r = story[name]
        assert (r['return'], r['label'], r['helper'], r['entry']) == (0, label, 'helper of ' + label, entry), (name, r)
        r = story[name + ', lazy']
        assert (r['return'], r['label'], r['late']) == (0, label, 'late of ' + label), (name, r)


def test_a_module_outside_the_folder_of_the_code_is_one_for_all_dates(story):
    for name in ('march', 'july', 'january'):
        assert story[name + ', shared']['shared'] == 'one for all dates', (name, story[name + ', shared'])


def test_a_failure_names_the_helper_file_of_the_entry(story):
    r = story['a failure']
    assert r['says'] == 'a made-up failure: late of march', r
    assert r['files'][-1].endswith('demo.timed/ck/20200301/api/late.py') and r['files'][-2].endswith('demo.timed/ck/20200301/api/v1.py'), r


def test_a_call_with_a_date_of_its_own_runs_the_code_of_the_date_of_the_run(story):
    r = story['nested']
    assert (r['return'], r['label'], r['as_at']) == (0, 'march', '20200801'), r


def test_a_version_whose_code_begins_later_is_not_run_before_it(story):
    r = story['v2 before its first code']
    assert r['return'] > 0 and 'label' not in r and '(API v2) was in force on 20200715' in r['error'] and 'is of 20200901' in r['error'], r
    assert story['v2 from its first code on']['label'] == 'v2 of september', story['v2 from its first code on']
    assert (story['v1 where the newest entry holds v2 alone']['label'], story['v1 where the newest entry holds v2 alone']['entry']) == ('july', '20200701')


def test_a_helper_with_an_error_fails_every_call_until_it_is_mended(story):
    for name in ('broken', 'broken, again'):
        r = story[name]
        assert r['return'] > 0 and 'label' not in r and 'helper.py' in r['error'], (name, r)
    assert story['broken, another date']['label'] == 'march', story['broken, another date']
    assert (story['mended']['label'], story['mended']['helper']) == ('july', 'mended'), story['mended']


def test_an_entry_taken_away_gives_way_to_the_one_before_it(story):
    assert (story['taken away']['label'], story['taken away']['entry']) == ('march', '20200301'), story['taken away']
    assert (story['put back']['label'], story['put back']['entry']) == ('july', '20200701'), story['put back']


def test_of_the_entries_of_one_day_the_name_that_sorts_last_runs(story):
    assert story['fix-9 and fix-10']['entry'] == '20200701-fix-9', story['fix-9 and fix-10']


def test_code_add_refuses_an_entry_that_would_never_run(story):
    r = story['code_add that would never run']
    assert r['return'] > 0 and 'would never run' in r['error'] and '20200701-fix-9' in r['error'], r
    assert story['nothing was made'] is True
    assert (story['code_add of that day']['entry'], story['code_add of that day']['copied_from']) == ('20200701-g', '20200701-fix-9'), story['code_add of that day']
    assert story['its entry runs']['entry'] == '20200701-g', story['its entry runs']


def test_the_word_in_every_shape_of_a_yes(story):
    says = {w: label == 'dated' for w, label in story['word'].items()}
    assert says == {'yes': True, 'on': True, 'True': True, '1': True, '"yes"': True, '"1"': True, 'no': False, '0': False, 'ture': False, '[yes]': False, '""': False}, story['word']


def test_the_list_of_pages_knows_a_page_in_an_entry_that_has_begun(story):
    assert story['pages'] == ['cserver.demo-dated'], story['pages']
    assert story['no pages'] == ['cserver.demo-later', 'cserver.demo-silent'], story['no pages']


def test_a_category_moved_to_another_repository_takes_its_code_along(story):
    assert story['move']['return'] == 0, story['move']
    assert (story['moved, march']['label'], story['moved, march']['entry']) == ('march', '20200301'), story['moved, march']


def test_a_category_renamed_by_hand_runs_under_its_new_name_alone(story):
    for name in ('renamed, march', 'renamed, by its UID'):
        assert (story[name]['label'], story[name]['helper'], story[name]['entry']) == ('march', 'helper of march', '20200301'), (name, story[name])
    assert story['renamed, march, lazy']['late'] == 'late of march', story['renamed, march, lazy']
    assert story['its old name']['return'] > 0 and 'not found' in story['its old name']['error'], story['its old name']
