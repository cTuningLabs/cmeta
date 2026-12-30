"""
A new repository key (cx protection rekey) for a sealed-only repository whose CODE a holder gave their word for
(cx protection vouch, clear or --sealed). What must hold:

- the word goes on: under the new key the code runs as before, with no second word - also between two steps of a
  command that was cut, when a sealed file of the code waits for its place;
- the word covers no more than it did: code that was changed after it is not run after the new key either;
- while a new key is being taken nobody gives a word, and the key of before opens nothing of the code at the end.

Made-up names, throwaway keys of made-up machines; every command is a process of its own.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import importlib.util
import pathlib
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_protected_code_sealed as S
import test_protected_code_vouched as T


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CUT = _load('protected_rekey_cut_for_code', 'test_protected_rekey_cut.py').CUT


class Story:
    """A sealed-only repository with a category (code in `api` and in a dated entry) and an artifact, made once."""

    def __init__(self, box):
        self.box, self.home = box, T.Home(box / 'home')
        self.team, self.kept = box / 'r-team', {}
        rc, out = self.home.cx('protection', 'check')
        if rc != 0:
            pytest.skip('no libsodium on this Python: ' + out[-300:])
        T.write(self.team / '_cmr.yaml', 'artifact: r-team,1b2c3d4e5f607182\ncategory: %s\n' % T.REPO_CATEGORY)
        deal = self.team / 'category' / 'demo.deal'
        T.write(deal / '_cmeta.yaml', T.meta('demo.deal', S.DEAL_UID, 'api_dated: yes\n').replace('ck/', ''))
        S.code_of(deal / 'api', 'first')
        S.code_of(deal / 'ck' / '20200301' / 'api', 'march')
        self.done('repo', 'plug', str(self.team), '-q')
        self.done('--reindex', '-q')
        self.done('demo.deal', 'add', 'r-team:deal-1', '-q')
        self.done('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
        self.done('protection', 'protect', 'r-team', '--for=t-machine', '--sealed_only', '-q')
        self.done('protection', 'vouch', 'r-team', '--unattended')
        self.keep('clear')
        self.done('protection', 'vouch', 'r-team', '--unattended', '--sealed')
        self.keep('sealed')

    def done(self, *words):
        rc, out = self.home.cx(*words)
        assert rc == 0, (words, out[-900:])
        return out

    def keep(self, name):
        for what, folder in (('team', self.team), ('home', pathlib.Path(self.home.path))):
            shutil.copytree(folder, self.box / 'kept' / name / what)

    def back(self, name):
        """The repository and the home as they were kept."""
        for what, folder in (('team', self.team), ('home', pathlib.Path(self.home.path))):
            shutil.rmtree(folder)
            shutil.copytree(self.box / 'kept' / name / what, folder)

    def which(self, *words):
        """The label of the code that a holder's call runs - or what it is refused with."""
        r = self.home.holder('demo.deal', 'which', *words)
        return r['label'] if 'label' in r else r

    def runs(self):
        return self.which('--as_at=20200115'), self.which('--as_at=20200315')

    def code(self):
        """What `status` says of the code."""
        st = self.home.status('r-team')
        return {k: v for k, v in st.items() if v and (k.startswith('code_') or k in ('not_opening', 'other_bytes', 'gone', 'rekey'))}

    def rekey(self, *words):
        return self.home.cx('protection', 'rekey', 'r-team', '--unattended', '-q', *words)

    def cut(self, what, nth, when):
        p = subprocess.run([sys.executable, '-c', CUT, str(self.team), what, str(nth), when], stdin = subprocess.DEVNULL,
                           stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = self.home.env(), timeout = 600)
        out = p.stdout.decode('utf-8', 'replace')
        assert p.returncode == 9 and 'CUT %s %s %d' % (when, what, nth) in out, (what, nth, when, out[-900:])


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    return Story(tmp_path_factory.mktemp('rekey-code'))


@pytest.mark.parametrize('how', ['clear', 'sealed'])
def test_the_word_goes_on_under_the_new_key(story, how):
    story.back(how)
    before = story.code()
    assert story.runs() == ('first', 'march') and before['code_vouched'] > 0, before
    was = {p: p.read_bytes() for p in (story.team / 'category').rglob('*.fpk')}
    assert bool(was) == (how == 'sealed')

    rc, out = story.rekey()
    assert rc == 0, out[-900:]
    assert all(p.read_bytes() != data for p, data in was.items())           # (sealed again, each)
    assert story.runs() == ('first', 'march')
    assert story.code() == before


def test_code_that_was_changed_after_the_word_is_not_run_after_the_new_key_either(story):
    story.back('clear')
    helper = story.team / 'category' / 'demo.deal' / 'api' / 'helper.py'
    helper.write_text("NAME = 'PLANTED'\n", encoding = 'utf-8')
    planted = story.team / 'category' / 'demo.deal' / 'api' / 'lib' / 'more.py'
    planted.write_text("NAME = 'PLANTED'\n", encoding = 'utf-8')

    rc, out = story.rekey()
    assert rc == 0, out[-900:]
    r = story.which('--as_at=20200115')
    assert isinstance(r, dict) and 'it was changed' in r['error'], r
    said = story.code()
    assert said['code_changed'] == ['category/demo.deal/api/helper.py'], said
    assert said['code_not_named'] == ['category/demo.deal/api/lib/more.py'], said


@pytest.mark.parametrize('what, nth, when', [('list', 1, 'after'), ('flip', 1, 'after'), ('place_list', 1, 'after'),
                                             ('place', 1, 'after'), ('place', 4, 'after'), ('place', 8, 'before')])
def test_the_code_runs_while_its_files_wait_for_their_place(story, what, nth, when):
    story.back('sealed')
    before = story.code()
    story.cut(what, nth, when)
    said = story.code()
    assert said.pop('rekey') == ('staging' if what == 'list' else 'in force') and said == before, said
    assert story.runs() == ('first', 'march')

    rc, out = story.home.cx('protection', 'vouch', 'r-team', '--unattended')
    assert rc != 0 and 'a new repository key is being taken' in ' '.join(out.split()), out[-900:]

    rc, out = story.rekey()
    assert rc == 0, out[-900:]
    assert story.runs() == ('first', 'march') and story.code() == before


def test_a_file_of_the_code_that_was_damaged_while_it_waited_is_sealed_again_and_the_word_holds(story):
    story.back('sealed')
    before = story.code()
    story.cut('flip', 1, 'after')
    waits = [p for p in story.team.rglob('helper.py.fpk') if 'category' in p.parts and p.parent.name == 'api'
             and not p.is_relative_to(story.team / 'category') and '20200301' not in p.parts]
    assert len(waits) == 1, waits
    waits[0].write_bytes(b'damaged')

    rc, out = story.rekey()
    assert rc == 0, out[-900:]
    assert story.runs() == ('first', 'march') and story.code() == before


def test_a_work_that_is_taken_back_leaves_the_word_as_it_was(story):
    story.back('sealed')
    before = story.code()
    story.cut('plan', 1, 'after')
    rc, out = story.rekey('--undo')
    assert rc == 0, out[-900:]
    assert story.runs() == ('first', 'march') and story.code() == before
