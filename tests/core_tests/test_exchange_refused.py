"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

What an exchange between two copies of a repository (`cx repo exchange`) does not take: code - it is said, and moves on a
word alone -, and what is refused: a path that leaves the repository, a link, a name that a system reserves, names that
differ in capitals alone, two folders that are not two copies of one repository.

Each test has a cMeta home of its own under pytest's temporary folder; the home in use is never read or written.
Made-up names only.

    python -m pytest test_exchange_refused.py -q -p no:cacheprovider
"""

import os
import pathlib
import shutil

import pytest

import cmeta
from cmeta import CMeta
from cmeta import exchange as ex

PACKAGE = pathlib.Path(cmeta.__file__).parent
CMR = 'artifact: atlas,0a1b2c3e4f5e6071\ncategory: repo,f4f792ab40c7498f\n'
REPORT = 'report,bfc4321ed14f4ac5'
ONE, TWO = '1111111111111111', '2222222222222222'

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''


def write(root, place, text):
    p = pathlib.Path(root, *place.split('/'))
    p.parent.mkdir(parents = True, exist_ok = True)
    p.write_bytes(text if isinstance(text, bytes) else text.encode('utf-8'))
    return p


def link(target, path):
    """A folder that is a link: a junction on Windows (no right is needed for one)."""
    if os.name == 'nt':
        import _winapi
        _winapi.CreateJunction(str(target), str(path))
    else:
        os.symlink(str(target), str(path), target_is_directory = True)


@pytest.fixture()
def home(tmp_path, monkeypatch):
    for name in list(os.environ):
        if name.startswith('CMETA_') or name in ('VIRTUAL_ENV', 'CONDA_PREFIX'):
            monkeypatch.delenv(name)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    monkeypatch.setenv('CMETA_INTERNAL_REPO_PATH', str(PACKAGE / 'internal-repo'))
    return Home(tmp_path)


class Home:
    def __init__(self, box):
        self.box, self.here, self.there = box, box / 'here', box / 'there'
        write(self.here, '_cmr.yaml', CMR)
        self.artifact(self.here, 'one', ONE)
        shutil.copytree(self.here, self.there)
        self.cm = CMeta(home = str(box / 'home'))
        r = self.cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(self.here), 'con': False})
        assert r['return'] == 0, r.get('error')

    def artifact(self, root, alias, uid, more = ''):
        write(root, 'report/%s/_cmeta.yaml' % alias, 'artifact: %s,%s\ncategory: %s\n%s' % (alias, uid, REPORT, more))
        write(root, 'report/%s/_desc.yaml' % alias, 'name: made up\n')

    def asked(self, **words):
        return self.cm.access(dict({'category': 'repo', 'command': 'exchange', 'arg1': 'atlas', 'with': str(self.there), 'con': False}, **words))

    def exchange(self, **words):
        r = self.asked(**words)
        assert r['return'] == 0, r.get('error')
        return r

    def refused(self, **words):
        before = self.all_files()
        r = self.asked(**words)
        assert r['return'] == 1 and self.all_files() == before
        return r['error']

    def all_files(self):
        return {str(p): p.read_bytes() for x in (self.here, self.there) for p in x.rglob('*') if p.is_file()}


def left(r, kind):
    return {x['path']: x['why'] for x in r['left'] if x['kind'] == kind}


# --- names

@pytest.mark.parametrize('place', [
    '../out.txt', 'a/../../out.txt', '/etc/x', 'C:/x', 'c:x', 'a\\b.txt', 'a//b', 'a/./b', '',
    'a/aux.txt', 'a/NUL', 'com1.yaml', 'a/con/b.txt', 'a/LPT9', 'a/aux .txt', 'a/com\u00b9.txt', 'conin$',
    'a/file.txt:stream', 'a/what?', 'a/x*', 'a/end.', 'a/end ', 'a/\x07bell', 'a/line\nfeed', 'a/\udc80x',
    'a/.git/hooks/pre-commit', '.GIT/config', 'a/.git./x', 'GIT~1/config', 'a/.g\u200cit/config',
    ex.LIST_FILE, ex.STAGE + '/file', ex.LIST_FILE.upper()])
def test_a_name_that_is_refused(place):
    assert ex.name_fault(place)


@pytest.mark.parametrize('place', [
    'a/b.txt', 'report/one/_cmeta.yaml', 'a/auxiliary.txt', 'a/console.txt', 'a/.gitignore', '.gitattributes', 'a/com10.txt', 'a/git~x',
    'a/\u00e9t\u00e9 et hiver.md', 'a/name, with a comma,1111111111111111/x', 'a/20260301.maker/x.yaml', 'a/digit~1.txt', 'a/\u4e2d\u6587'])
def test_a_name_that_is_taken(place):
    assert ex.name_fault(place) == ''


def test_a_reserved_name_on_a_disk_is_said_and_left(home):
    folder = str(home.there / 'report' / 'one')
    odd = ('\\\\?\\' if os.name == 'nt' else '') + os.path.join(folder, 'aux.txt')
    with open(odd, 'wb') as f:
        f.write(b'x')
    try:
        r = home.exchange()
        assert list(left(r, 'refused')) == ['report/one/aux.txt'] and r['moved'] == []
    finally:
        os.remove(odd)


def test_a_link_is_never_followed_and_never_made(home):
    outside = home.box / 'outside'
    write(outside, 'secret.txt', 'not of this repository')
    link(outside, home.there / 'report' / 'one' / 'files')
    r = home.exchange()
    assert left(r, 'refused') == {'report/one/files': 'a link (there)'} and r['moved'] == []
    assert not (home.here / 'report' / 'one' / 'files').exists()

    # ... nor written through, on the side that gets
    write(home.here, 'report/one/files/mine.txt', 'mine')
    r = home.exchange()
    assert r['moved'] == [] and 'report/one/files/mine.txt' in left(r, 'refused')
    assert sorted(p.name for p in outside.iterdir()) == ['secret.txt']


def test_a_link_that_takes_the_place_of_a_folder_is_no_removal(home):
    write(home.here, 'report/one/files/a.txt', 'a')
    home.exchange()
    shutil.rmtree(home.there / 'report' / 'one' / 'files')
    link(home.box / 'home', home.there / 'report' / 'one' / 'files')
    r = home.exchange(take_removals = True)
    assert r['moved'] == [] and (home.here / 'report' / 'one' / 'files' / 'a.txt').is_file()


@pytest.mark.parametrize('name', [ex.LIST_FILE, ex.STAGE])
def test_the_exchange_does_not_write_through_a_link_of_its_own_names(home, name):
    outside = home.box / 'outside'
    write(outside, 'keep.txt', 'kept')
    write(home.here, 'report/one/a.txt', 'a')
    link(outside, home.there / name)
    assert 'somebody put it there' in home.refused()
    assert [p.name for p in outside.iterdir()] == ['keep.txt']


def test_names_that_differ_in_capitals_alone(home):
    write(home.here, 'report/one/Read.txt', 'here')
    write(home.there, 'report/one/read.txt', 'there')
    write(home.here, 'report/one/Data/a.txt', 'here')
    write(home.there, 'report/one/data/b.txt', 'there')
    r = home.exchange()
    assert r['moved'] == [] and set(left(r, 'refused').values()) == {'names that differ in capitals alone'} and len(left(r, 'refused')) == 4


def test_a_file_on_one_side_and_a_folder_on_the_other(home):
    write(home.here, 'report/one/thing', 'a file')
    write(home.there, 'report/one/thing/inside.txt', 'in a folder')
    r = home.exchange()
    assert r['moved'] == [] and len(left(r, 'refused')) == 2


def test_another_repository_inside_is_not_carried(home):
    write(home.there, 'inner/_cmr.yaml', CMR.replace('0a1b', 'ffff'))
    write(home.there, 'inner/report/x/_cmeta.yaml', 'artifact: x,%s\n' % TWO)
    write(home.there, '.git/config', '[core]')
    r = home.exchange()
    assert r['moved'] == [] and list(left(r, 'refused')) == ['inner'] and not (home.here / '.git').exists()


# --- not two copies of one repository, and words that make no sense

def test_what_is_no_other_copy(home):
    assert 'the folder of the other copy' in home.refused(**{'with': str(home.box / 'nowhere')})
    assert 'the folder of the other copy' in home.refused(**{'with': None})
    assert 'both are one folder' in home.refused(**{'with': str(home.here)})
    (home.box / 'empty').mkdir()
    assert 'no repository' in home.refused(**{'with': str(home.box / 'empty')})
    shutil.copytree(home.there, home.here / 'copies' / 'x')
    assert 'one copy lies inside the other' in home.refused(**{'with': str(home.here / 'copies' / 'x')})
    write(home.there, '_cmr.yaml', CMR.replace('0a1b', 'ffff'))
    assert 'not two copies of one repository' in home.refused()


def test_words_that_make_no_sense(home):
    assert 'unknown: dryrun' in home.refused(dryrun = True)
    assert '--one_way=to' in home.refused(one_way = 'back')
    assert 'one of them' in home.refused(take_removals = True, bring_back = True)
    assert 'name the repository' in home.refused(arg1 = None)
    assert 'without a scope' in home.refused(clearance = 'general')
    assert 'manages none' in home.refused(write_repos = 'atlas')


# --- code is not data

def test_code_that_arrives_is_said_and_moves_on_a_word_alone(home):
    write(home.there, 'category/made.up/_cmeta.yaml', "artifact: made.up,%s\ncategory: category,dd9ea50e7f76467f\nlast_api_version: 1\n"
                                                      "base_category_default_api_versions:\n  '1': 1\n" % TWO)
    write(home.there, 'category/made.up/api/v1.py', CATEGORY_CODE)
    write(home.there, 'made.up/first/_cmeta.yaml', 'artifact: first,3333333333333333\ncategory: made.up,%s\n' % TWO)
    write(home.there, 'report/one/files/tool.py', 'print(1)\n')
    write(home.there, 'report/one/files/tool', b'#!/bin/sh\necho 1\n')
    write(home.there, 'report/one/.config/settings.json', '{}')
    write(home.there, 'report/one/broken.yaml', 'a: [')
    write(home.there, 'report/one/ck/20260301/facts.yaml', 'list:\n- {name: size, value: 96, command: do this}\n')
    write(home.there, 'report/one/ck/20260302/facts.yaml', 'list:\n- {name: size, value: 97, run: 3}\n')
    write(home.there, 'report/one/readme.md', 'A text that says: run it.\n')
    write(home.there, 'config/default/_desc.yaml', 'name: not mine\n')
    r = home.exchange()
    assert sorted(x['path'] for x in r['moved']) == ['made.up/first/_cmeta.yaml', 'report/one/ck/20260302/facts.yaml', 'report/one/readme.md']
    code = left(r, 'code')
    assert set(code) == {'category/made.up/_cmeta.yaml', 'category/made.up/api/v1.py', 'report/one/files/tool.py', 'report/one/files/tool',
                         'report/one/.config/settings.json', 'report/one/broken.yaml', 'report/one/ck/20260301/facts.yaml',
                         'config/default/_desc.yaml'}
    assert code['report/one/ck/20260301/facts.yaml'] == 'lines that say what runs: command'
    assert not (home.here / 'category').exists()

    r = home.exchange(take_code = True)
    assert {x['path'] for x in r['moved']} == set(code) and left(r, 'code') == {}
    found = home.cm.access({'category': 'made.up', 'command': 'find', 'con': False})
    assert [a['cmeta_ref_parts']['artifact_alias'] for a in found['artifacts']] == ['first']


def test_a_description_is_taken_and_its_lines_that_say_what_runs_are_not(home):
    for root in (home.here, home.there):
        write(root, 'report/one/_desc.yaml', 'name: made up\nuses:\n- task: first\n')
    home.exchange()
    write(home.there, 'report/one/_desc.yaml', 'name: better\nuses:\n- task: first\n')
    r = home.exchange()
    assert [x['path'] for x in r['moved']] == ['report/one/_desc.yaml']
    write(home.there, 'report/one/_desc.yaml', 'name: best\nuses:\n- task: another\n')
    r = home.exchange()
    assert r['moved'] == [] and left(r, 'code') == {'report/one/_desc.yaml': 'lines that say what runs: task, uses'}


def test_an_artifact_whose_meta_stays_does_not_come_in_half(home):
    home.artifact(home.there, 'two', TWO, 'default_env:\n  A: b\n')
    write(home.there, 'report/two/ck/20260301/facts.yaml', 'list:\n- {name: size, value: 96}\n')
    r = home.exchange()
    assert r['moved'] == [] and len(left(r, 'code')) == 3 and not (home.here / 'report' / 'two').exists()


def test_a_label_of_who_may_read_is_not_changed_by_the_other_copy(home):
    for root in (home.here, home.there):
        write(root, '_cmr.yaml', CMR + 'sensitivity: confidential\n')
    home.exchange()
    write(home.there, '_cmr.yaml', CMR + 'sensitivity: public\n')
    r = home.exchange()
    assert r['moved'] == [] and left(r, 'code') == {'_cmr.yaml': 'lines that say what runs: sensitivity'}


def test_yaml_that_names_itself_is_looked_at_once():
    text = 'a: &a [x, x]\n' + ''.join('%s: &%s [*%s, *%s, *%s, *%s, *%s, *%s, *%s, *%s, *%s]\n' % ((b, b) + (a,) * 9) for a, b in zip('abcdefgh', 'bcdefghi'))
    assert ex.code_in('report/one/x.yaml', text.encode()) == ''
    assert ex.code_in('report/one/x.yaml', (text + 'cmd: *i\n').encode()[:-3] + b'*a\n') == 'lines that say what runs: cmd'
