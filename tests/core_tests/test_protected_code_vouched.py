"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The code of a sealed-only repository that its sealed list vouches for (`cx protection vouch <repository>`). The
category definitions of a protected repository are clear files that no line of the sealed list names, and whoever
writes the folder writes them: a sealed-only repository defines no category that counts. After a holder's `vouch`:

- a call that holds the key finds the categories that the list names, and runs their code as the list names it:
  the meta of a category, its API file, the helper modules beside it;
- a file of them that was changed, or put there, is not run - the call ends with an error that names it, or does
  not find the category - until a holder gives their word again; a file that the list names and that was taken away
  is not passed over for other code (a dated entry that is gone does not give way to an older one);
- a category that was put there is not found;
- a call that holds no key finds none of the repository's categories, also after the block `protected:` was taken
  out of the repository's clear file on a machine that opened the repository before;
- no compiled copy of that code is read or written;
- `--withdraw` takes the word back, and a `protect` afterwards keeps the word that was given.

Before `vouch`, and in every repository that is not sealed-only, code is read as it always was.

Throwaway keys and made-up names only. The whole story runs once, in a cMeta home of its own under pytest's
temporary folder; every command is a process of its own.

    python -m pytest test_protected_code_vouched.py -q -p no:cacheprovider
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest
import yaml

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'

CODE = '''from cmeta.category import InitCategory
from . import helper

LABEL = %(label)r


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)

    def which_(self, ctx):
        """Which code runs."""
        return {'return': 0, 'label': LABEL, 'helper': helper.NAME, 'entry': self.code_entry}
'''

SHOWN = ('return', 'error', 'label', 'helper', 'entry', 'vouched', 'withdrawn', 'versions', 'waits_for_vouch')


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path):
        self.path = str(path)
        os.makedirs(self.path)

    def env(self, auto = False):
        # (the compiled files that Python leaves beside a code are part of what is tested: no switch of the caller's turns them off)
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_')
             and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX', 'PYTHONDONTWRITEBYTECODE', 'PYTHONPYCACHEPREFIX')}
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        return e

    def cx(self, *args, **kw):
        p = subprocess.run([sys.executable, '-m', 'cmeta'] + list(args), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE,
                           stderr = subprocess.STDOUT, env = self.env(**kw), timeout = 600)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def answer(self, *args, **kw):
        rc, out = self.cx(*(list(args) + ['-j']), **kw)
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            r = json.loads(tail[tail.index('{'):])
        except ValueError:
            r = {'error': out[-700:]}
        return dict({k: r[k] for k in SHOWN if k in r}, rc = rc)

    def holder(self, *args):
        return self.answer(*args, auto = True)

    def status(self, repository):
        rc, out = self.cx('protection', 'status', repository, '--unattended', '-j')
        tail = out.rsplit('-' * 60 + '\n', 1)[-1]
        try:
            return json.loads(tail[tail.index('{'):]).get('status') or {}
        except ValueError:
            return {'error': out[-400:]}


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def code_of(folder, label):
    write(folder / 'v1.py', CODE % {'label': label})
    write(folder / 'helper.py', 'NAME = %r\n' % ('helper of ' + label))


def meta(name, uid, more = ''):
    return ("artifact: %s,%s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n  '2': 1\n%s"
            % (name, uid, CATEGORY_CATEGORY, more))


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each step answered and left on the disk."""
    box = tmp_path_factory.mktemp('code-vouched')
    home = Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])

    plain, team = box / 'r-plain', box / 'r-team'
    write(plain / '_cmr.yaml', 'artifact: r-plain,0a1b2c3d4e5f6071\ncategory: %s\n' % REPO_CATEGORY)
    write(team / '_cmr.yaml', 'artifact: r-team,1b2c3d4e5f607182\ncategory: %s\n' % REPO_CATEGORY)
    write(plain / 'category' / 'demo.plain' / '_cmeta.yaml', meta('demo.plain', '2c3d4e5f60718293'))
    code_of(plain / 'category' / 'demo.plain' / 'api', 'a plain repository')
    deal = team / 'category' / 'demo.deal'
    write(deal / '_cmeta.yaml', meta('demo.deal', '3d4e5f6071829304'))
    code_of(deal / 'api', 'first')
    for repo in (plain, team):
        assert home.cx('repo', 'plug', str(repo), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    rc, out = home.cx('demo.deal', 'add', 'r-team:deal-1', '--meta.name=A made-up deal', '-q')
    assert rc == 0, out[-300:]
    rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
    assert rc == 0, out[-300:]

    s = {}
    v1, helper, cmeta_file = deal / 'api' / 'v1.py', deal / 'api' / 'helper.py', deal / '_cmeta.yaml'
    s['clear repository'] = home.answer('demo.deal', 'which')
    for left in list(deal.rglob('__pycache__')):
        shutil.rmtree(left)                             # (what Python left beside the code that ran in clear)
    rc, out = home.cx('protection', 'protect', 'r-team', '--for=t-machine', '--sealed_only')
    assert rc == 0, out[-600:]

    # --- before the word: a sealed-only repository defines no category that counts, as always
    s['before, holder'] = home.holder('demo.deal', 'which')
    s['before, no key'] = home.answer('demo.deal', 'which')
    s['status before'] = home.status('r-team')

    # --- a repository that is not sealed-only has no list to vouch with
    s['vouch, a plain repository'] = home.answer('protection', 'vouch', 'r-plain', '--unattended')

    # --- the holder's word
    s['vouch'] = home.answer('protection', 'vouch', 'r-team', '--unattended')
    s['clear file'] = (team / '_cmr.yaml').read_text(encoding = 'utf-8')
    s['status'] = home.status('r-team')
    s['holder'] = home.holder('demo.deal', 'which')
    s['holder, the common commands'] = home.cx('demo.deal', 'find', 'deal-1', auto = True)
    s['holder, code'] = home.holder('category', 'code', 'demo.deal')
    s['no key'] = home.answer('demo.deal', 'which')
    s['no key, the common commands'] = home.answer('demo.deal', 'find', 'deal-1')
    s['plain, holder'] = home.holder('demo.plain', 'which')
    s['plain, no key'] = home.answer('demo.plain', 'which')

    # --- somebody who writes the folder: the API file, a helper module, the meta, a file and a category put there
    v1_bytes, helper_bytes, meta_bytes = v1.read_bytes(), helper.read_bytes(), cmeta_file.read_bytes()
    write(v1, CODE % {'label': 'PLANTED'})
    s['api changed'] = home.holder('demo.deal', 'which')
    s['status, api changed'] = home.status('r-team')
    v1.write_bytes(v1_bytes)
    s['api put back'] = home.holder('demo.deal', 'which')

    write(helper, "NAME = 'PLANTED helper'\n")
    s['helper changed'] = home.holder('demo.deal', 'which')
    helper.write_bytes(helper_bytes)

    write(deal / 'api' / 'v2.py', CODE % {'label': 'PLANTED v2'})
    s['a file put there, asked for'] = home.holder('demo.deal', 'which', '--api=2')
    s['a file put there, code'] = home.holder('category', 'code', 'demo.deal')
    write(cmeta_file, meta('demo.deal', '3d4e5f6071829304').replace('last_api_version: 1', 'last_api_version: 2'))
    s['meta changed'] = home.holder('demo.deal', 'which')
    s['status, a file put there'] = home.status('r-team')
    cmeta_file.write_bytes(meta_bytes)
    write(deal / '_cmeta.json', json.dumps({'artifact': 'demo.deal,3d4e5f6071829304', 'category': CATEGORY_CATEGORY, 'last_api_version': 2}))
    s['a second meta put there'] = home.holder('demo.deal', 'which')
    (deal / '_cmeta.json').unlink()
    (deal / 'api' / 'v2.py').unlink()

    planted = team / 'category' / 'demo.planted'
    write(planted / '_cmeta.yaml', meta('demo.planted', '4e5f607182930415'))
    code_of(planted / 'api', 'PLANTED category')
    assert home.cx('--reindex', '-q', auto = True)[0] == 0
    s['a category put there, holder'] = home.holder('demo.planted', 'which')
    s['a category put there, no key'] = home.answer('demo.planted', 'which')
    shutil.rmtree(planted)
    assert home.cx('--reindex', '-q', auto = True)[0] == 0

    helper.unlink()
    s['helper taken away'] = home.holder('demo.deal', 'which')
    helper.write_bytes(helper_bytes)
    v1.unlink()
    s['api taken away'] = home.holder('demo.deal', 'which')
    v1.write_bytes(v1_bytes)
    s['all put back'] = home.holder('demo.deal', 'which')
    s['no compiled copy'] = not any(p.name == '__pycache__' for p in deal.rglob('*'))

    # --- the block taken out of the clear file, and code planted: this machine opened the repository before
    cmr = team / '_cmr.yaml'
    cmr_bytes = cmr.read_bytes()
    lines = cmr_bytes.decode('utf-8').replace('\r\n', '\n').split('\n')
    i = j = [n for n, line in enumerate(lines) if line.startswith('protected:')][0]
    j += 1
    while j < len(lines) and lines[j].startswith((' ', '\t')):
        j += 1
    cmr.write_bytes('\n'.join(lines[:i] + lines[j:]).encode('utf-8'))
    s['block taken out'] = not any(line.startswith(b'protected:') for line in cmr.read_bytes().splitlines())
    write(v1, CODE % {'label': 'PLANTED'})
    s['block taken out, no key'] = home.answer('demo.deal', 'which')
    s['block taken out, holder'] = home.holder('demo.deal', 'which')
    v1.write_bytes(v1_bytes)
    cmr.write_bytes(cmr_bytes)
    s['block put back, holder'] = home.holder('demo.deal', 'which')

    # --- the holder changes the code and gives their word again; a protect afterwards keeps the word
    code_of(deal / 'api', 'second')
    s['holder changed the code'] = home.holder('demo.deal', 'which')
    s['vouch again'] = home.answer('protection', 'vouch', 'r-team', '--unattended')
    s['second'] = home.holder('demo.deal', 'which')
    rc, out = home.cx('protection', 'protect', 'r-team', '--unattended')
    s['protect again'] = rc
    s['second, after protect'] = home.holder('demo.deal', 'which')

    # --- dated entries: the list says which there are
    write(cmeta_file, meta('demo.deal', '3d4e5f6071829304', 'api_dated: yes\n'))
    code_of(deal / 'ck' / '20200301' / 'api', 'march')
    code_of(deal / 'ck' / '20200701' / 'api', 'july')
    s['meta changed by the holder, before the word'] = home.holder('demo.deal', 'which')
    s['vouch, dated'] = home.answer('protection', 'vouch', 'r-team', '--unattended')
    s['dated, march'] = home.holder('demo.deal', 'which', '--as_at=2020-03-15')
    s['dated, august'] = home.holder('demo.deal', 'which', '--as_at=2020-08-15')
    code_of(deal / 'ck' / '20200401' / 'api', 'PLANTED april')
    s['dated, an entry put there'] = home.holder('demo.deal', 'which', '--as_at=2020-04-15')
    s['dated, an entry put there, code'] = home.holder('category', 'code', 'demo.deal', '--as_at=2020-04-15')
    shutil.rmtree(deal / 'ck' / '20200401')
    aside = box / 'aside-20200701'
    shutil.move(str(deal / 'ck' / '20200701'), str(aside))
    s['dated, an entry taken away'] = home.holder('demo.deal', 'which', '--as_at=2020-08-15')
    shutil.move(str(aside), str(deal / 'ck' / '20200701'))
    s['dated, put back'] = home.holder('demo.deal', 'which', '--as_at=2020-08-15')

    # --- a new entry made by the command waits for the holder's word
    s['code_add'] = home.holder('category', 'code_add', 'demo.deal', '--day=2020-09-01')
    s['code_add, before the word'] = home.holder('demo.deal', 'which', '--as_at=2020-09-15')
    s['vouch, the new entry'] = home.answer('protection', 'vouch', 'r-team', '--unattended')
    s['code_add, after the word'] = home.holder('demo.deal', 'which', '--as_at=2020-09-15')

    # --- the word taken back
    s['withdraw'] = home.answer('protection', 'vouch', 'r-team', '--unattended', '--withdraw')
    s['after withdraw, holder'] = home.holder('demo.deal', 'which', '--as_at=2020-03-15')
    s['status after withdraw'] = home.status('r-team')
    return s


def not_found(r):
    return r['rc'] != 0 and 'label' not in r and 'not found' in r['error']


def test_a_clear_repository_runs_its_category(story):
    assert (story['clear repository']['rc'], story['clear repository']['label']) == (0, 'first'), story['clear repository']


def test_before_the_word_a_sealed_only_repository_defines_no_category(story):
    assert not_found(story['before, holder']), story['before, holder']
    assert not_found(story['before, no key']), story['before, no key']
    assert story['status before'].get('code_not_vouched') == 3 and 'code_vouched' not in story['status before'], story['status before']


def test_a_repository_that_is_not_sealed_only_is_not_vouched_for(story):
    r = story['vouch, a plain repository']
    assert r['rc'] != 0 and 'not protected' in r['error'], r


def test_vouch_names_the_code_in_the_list_and_leaves_the_clear_file_alone(story):
    r = story['vouch']
    assert (r['rc'], r['vouched'], r['withdrawn']) == (0, 3, False), r
    assert 'vouch' not in story['clear file'] and 'demo.deal' not in story['clear file'], story['clear file']
    assert story['status'].get('code_vouched') == 3, story['status']
    assert not any(k in story['status'] for k in ('code_changed', 'code_not_named', 'code_gone', 'code_not_vouched')), story['status']


def test_a_holder_runs_the_code_that_the_list_names_with_its_helper(story):
    r = story['holder']
    assert (r['rc'], r['label'], r['helper'], r['entry']) == (0, 'first', 'helper of first', None), r
    rc, out = story['holder, the common commands']
    assert rc == 0 and 'deal-1' in out, out[-300:]
    r = story['holder, code']
    assert r['rc'] == 0 and r['vouched'] is True and [v['version'] for v in r['versions']] == ['1'], r


def test_a_call_without_the_key_finds_nothing_of_the_category(story):
    for name in ('no key', 'no key, the common commands'):
        assert not_found(story[name]), (name, story[name])


def test_a_category_of_another_repository_runs_as_always(story):
    for name in ('plain, holder', 'plain, no key'):
        assert (story[name]['rc'], story[name]['label']) == (0, 'a plain repository'), (name, story[name])


def test_an_api_file_that_was_changed_is_not_run(story):
    r = story['api changed']
    assert r['rc'] != 0 and 'label' not in r, r
    assert 'is not code that the sealed list of its repository vouches for' in r['error'] and 'it was changed' in r['error'] and 'v1.py' in r['error'], r
    assert story['status, api changed'].get('code_changed') == ['category/demo.deal/api/v1.py'], story['status, api changed']
    assert (story['api put back']['rc'], story['api put back']['label']) == (0, 'first'), story['api put back']


def test_a_helper_module_that_was_changed_is_not_run(story):
    r = story['helper changed']
    assert r['rc'] != 0 and 'label' not in r and 'helper.py' in r['error'] and 'it was changed' in r['error'], r


def test_a_file_that_was_put_there_is_no_code(story):
    r = story['a file put there, asked for']
    assert r['rc'] != 0 and 'label' not in r and "couldn't find category API" in r['error'], r
    r = story['a file put there, code']
    assert r['rc'] == 0 and [v['version'] for v in r['versions']] == ['1'], r
    assert story['status, a file put there'].get('code_not_named') == ['category/demo.deal/api/v2.py'], story['status, a file put there']


def test_a_category_whose_meta_was_changed_is_not_found(story):
    assert not_found(story['meta changed']), story['meta changed']
    assert story['status, a file put there'].get('code_changed') == ['category/demo.deal/_cmeta.yaml'], story['status, a file put there']
    assert not_found(story['a second meta put there']), story['a second meta put there']


def test_a_category_that_was_put_there_is_not_found(story):
    for name in ('a category put there, holder', 'a category put there, no key'):
        assert not_found(story[name]), (name, story[name])


def test_a_file_that_the_list_names_and_that_is_gone_is_not_passed_over(story):
    for name, file in (('helper taken away', 'helper'), ('api taken away', 'v1.py')):
        r = story[name]
        assert r['rc'] != 0 and 'label' not in r and file in r['error'], (name, r)
    assert (story['all put back']['rc'], story['all put back']['label']) == (0, 'first'), story['all put back']


def test_no_compiled_copy_of_vouched_code_is_written(story):
    assert story['no compiled copy'] is True


def test_the_block_taken_out_of_the_clear_file_opens_nothing_on_a_machine_that_knew_the_repository(story):
    assert story['block taken out'] is True
    for name in ('block taken out, no key', 'block taken out, holder'):
        r = story[name]
        assert r['rc'] != 0 and 'label' not in r, (name, r)
    assert (story['block put back, holder']['rc'], story['block put back, holder']['label']) == (0, 'first'), story['block put back, holder']


def test_code_that_a_holder_changed_runs_after_their_word(story):
    assert story['holder changed the code']['rc'] != 0 and 'label' not in story['holder changed the code'], story['holder changed the code']
    assert (story['vouch again']['rc'], story['vouch again']['vouched']) == (0, 3), story['vouch again']
    assert (story['second']['rc'], story['second']['label'], story['second']['helper']) == (0, 'second', 'helper of second'), story['second']


def test_a_protect_afterwards_keeps_the_word(story):
    assert story['protect again'] == 0
    assert (story['second, after protect']['rc'], story['second, after protect']['label']) == (0, 'second'), story['second, after protect']


def test_dated_code_runs_as_the_list_names_its_entries(story):
    assert not_found(story['meta changed by the holder, before the word']), story['meta changed by the holder, before the word']
    assert story['vouch, dated']['rc'] == 0 and story['vouch, dated']['vouched'] == 7, story['vouch, dated']
    assert (story['dated, march']['label'], story['dated, march']['entry']) == ('march', '20200301'), story['dated, march']
    assert (story['dated, august']['label'], story['dated, august']['entry']) == ('july', '20200701'), story['dated, august']


def test_a_dated_entry_that_was_put_there_is_no_entry(story):
    r = story['dated, an entry put there']
    assert (r['rc'], r['label'], r['entry']) == (0, 'march', '20200301'), r
    r = story['dated, an entry put there, code']
    assert r['rc'] == 0 and [e['name'] for e in r['versions'][0]['entries']] == ['20200301', '20200701'], r


def test_a_dated_entry_that_was_taken_away_does_not_give_way_to_an_older_one(story):
    r = story['dated, an entry taken away']
    assert r['rc'] != 0 and 'label' not in r and '20200701' in r['error'], r
    assert (story['dated, put back']['rc'], story['dated, put back']['label']) == (0, 'july'), story['dated, put back']


def test_an_entry_made_by_the_command_waits_for_the_word(story):
    r = story['code_add']
    assert r['rc'] == 0 and r.get('waits_for_vouch') is True, r
    r = story['code_add, before the word']
    assert (r['rc'], r['label'], r['entry']) == (0, 'july', '20200701'), r
    assert story['vouch, the new entry']['vouched'] == 9, story['vouch, the new entry']
    r = story['code_add, after the word']
    assert (r['rc'], r['label'], r['entry']) == (0, 'july', '20200901'), r


def test_withdraw_takes_the_word_back(story):
    assert (story['withdraw']['rc'], story['withdraw']['withdrawn'], story['withdraw']['vouched']) == (0, True, 0), story['withdraw']
    assert not_found(story['after withdraw, holder']), story['after withdraw, holder']
    assert story['status after withdraw'].get('code_not_vouched') == 9 and 'code_vouched' not in story['status after withdraw'], story['status after withdraw']
