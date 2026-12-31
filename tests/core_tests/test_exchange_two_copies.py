"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Two copies of one repository exchange what each lacks (`cx repo exchange <repository> --with=<folder>`), and the list of
what a copy held (`cx repo entries <repository>`) - repositories in clear; the protected ones are in
test_exchange_protected.py, what is refused in test_exchange_refused.py.

Each test has a cMeta home of its own under pytest's temporary folder, with one copy plugged into it (HERE), and the
other copy (THERE) as a folder: the home in use is never read or written. Made-up names only.

    python -m pytest test_exchange_two_copies.py -q -p no:cacheprovider
"""

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

import cmeta
from cmeta import CMeta
from cmeta import exchange as ex
from cmeta import protected as pr

PACKAGE = pathlib.Path(cmeta.__file__).parent
CMR = 'artifact: atlas,0a1b2c3d4e5f6071\ncategory: repo,f4f792ab40c7498f\n'
REPORT = 'report,bfc4321ed14f4ac5'
ONE, TWO, THREE = '1111111111111111', '2222222222222222', '3333333333333333'


def write(root, place, text):
    p = pathlib.Path(root, *place.split('/'))
    p.parent.mkdir(parents = True, exist_ok = True)
    p.write_bytes(text if isinstance(text, bytes) else text.encode('utf-8'))
    return p


def read(root, place):
    return pathlib.Path(root, *place.split('/')).read_bytes().decode('utf-8')


def artifact(root, alias, uid, desc = 'name: made up\n'):
    write(root, 'report/%s/_cmeta.yaml' % alias, 'artifact: %s,%s\ncategory: %s\n' % (alias, uid, REPORT))
    write(root, 'report/%s/_desc.yaml' % alias, desc)


def facts(**values):
    return 'list:\n' + ''.join('- {name: %s, value: %s}\n' % x for x in sorted(values.items()))


def files(root):
    """{path: bytes} of a copy, without the exchange's own list (and its lock, where a run was killed)."""
    root = pathlib.Path(root)
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file() and not p.name.startswith(ex.LIST_FILE)}


def now(root, alias = 'one', **kw):
    """The records of an artifact as the engine reads them: {name: value}."""
    return {r['name']: r['value'] for r in pr.records(os.path.join(str(root), 'report', alias), **kw)}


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
        artifact(self.here, 'one', ONE)
        write(self.here, 'report/one/ck/20260301/facts.yaml', facts(size = 96))
        shutil.copytree(self.here, self.there)
        self.cm = CMeta(home = str(box / 'home'))
        self.ok(category = 'repo', command = 'plug', arg1 = str(self.here))

    def access(self, **words):
        return self.cm.access(dict({'con': False}, **words))

    def ok(self, **words):
        r = self.access(**words)
        assert r['return'] == 0, r.get('error')
        return r

    def exchange(self, **words):
        return self.ok(category = 'repo', command = 'exchange', arg1 = 'atlas', **dict({'with': str(self.there)}, **words))

    def entries(self, **words):
        return self.ok(category = 'repo', command = 'entries', arg1 = 'atlas', **words)

    def found(self):
        return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in self.ok(category = 'report', command = 'find')['artifacts'])


def moved(r):
    return sorted((x['to'], x['kind'], x['path']) for x in r['moved'])


def left(r, kind):
    return sorted(x['path'] for x in r['left'] if x['kind'] == kind)


def same(home):
    return files(home.here) == files(home.there)


# --- both ways

def test_each_gets_what_it_lacks_and_a_second_run_moves_nothing(home):
    artifact(home.here, 'two', TWO)
    write(home.here, 'report/one/ck/20260401/facts.yaml', facts(size = 100))
    artifact(home.there, 'three', THREE)
    write(home.there, 'report/one/ck/20260501.maker/facts.yaml', facts(size = 120))
    write(home.there, 'report/one/files/picture.png', b'\x89PNG\r\n\x1a\n')

    before = files(home.here), files(home.there)
    dry = home.exchange(dry_run = True)
    assert (files(home.here), files(home.there)) == before and not (home.here / ex.LIST_FILE).exists()

    r = home.exchange()
    assert moved(r) == moved(dry) and r['left'] == [] and r['failed'] == []
    assert [x[2] for x in moved(r) if x[0] == 'there'] == ['report/one/ck/20260401/facts.yaml', 'report/two/_cmeta.yaml', 'report/two/_desc.yaml']
    assert same(home) and dict(before[0], **before[1]) == files(home.here)
    assert home.found() == ['one', 'three', 'two']           # the index of this home knows what came
    assert now(home.here) == now(home.there) == {'size': 120}

    lists = [read(x, ex.LIST_FILE) for x in (home.here, home.there)]
    again = home.exchange()
    assert again['moved'] == [] and again['left'] == [] and not again['indexed']
    assert [read(x, ex.LIST_FILE) for x in (home.here, home.there)] == lists


def test_one_direction_on_a_word(home):
    artifact(home.here, 'two', TWO)
    artifact(home.there, 'three', THREE)
    r = home.exchange(one_way = 'from')
    assert {x[0] for x in moved(r)} == {'here'} and left(r, 'left') == ['report/two/_cmeta.yaml', 'report/two/_desc.yaml']
    assert home.found() == ['one', 'three', 'two'] and not (home.there / 'report' / 'two').exists()
    r = home.exchange(one_way = 'to')
    assert {x[0] for x in moved(r)} == {'there'} and same(home)


def test_only_the_paths_that_are_asked_for(home):
    write(home.there, 'report/one/ck/20260401/facts.yaml', facts(size = 100))
    write(home.there, 'report/one/ck/20260402/facts.yaml', facts(size = 101))
    r = home.exchange(only = 'report/one/ck/20260401')
    assert moved(r) == [('here', 'new', 'report/one/ck/20260401/facts.yaml')] and left(r, 'left') == ['report/one/ck/20260402/facts.yaml']


# --- a dated entry

def test_the_same_day_written_on_both_sides_is_kept_in_both_versions(home):
    DAY, here, there = 'report/one/ck/20260601/facts.yaml', facts(size = 1, only_here = 7), facts(size = 2, only_there = 8)
    home.exchange()
    write(home.here, DAY, here)
    write(home.there, DAY, there)
    os.utime(home.there / DAY, (1780000000, 1780000000))                       # (written first: 2026-05-28 20:26:40 UTC)
    write(home.there, 'report/one/ck/20260601.maker/facts.yaml', facts(colour = 5))
    write(home.here, 'report/one/ck/20260601/facts2.yaml', facts(shape = 4))
    V = 'report/one/ck/20260601/facts~20260528-202640-%s.yaml' % hashlib.sha256(there.encode()).hexdigest()[:12]

    before = [files(x) for x in (home.here, home.there)]
    said = home.exchange(dry_run = True)
    assert said['both'] == [{'path': DAY, 'beside': V, 'stays': 'here'}] and [files(x) for x in (home.here, home.there)] == before
    r = home.exchange()
    assert r['both'] == said['both'] and moved(r) == moved(said) and r['left'] == [] and r['failed'] == []
    assert moved(r) == [('here', 'both', V), ('here', 'new', 'report/one/ck/20260601.maker/facts.yaml'), ('there', 'both', DAY), ('there', 'both', V),
                        ('there', 'new', 'report/one/ck/20260601/facts2.yaml')]
    assert same(home) and read(home.here, DAY) == here and read(home.here, V) == there
    assert [p.read_bytes() for p in pathlib.Path(r['kept_in']).glob('*.yaml')] == [there.encode()]     # (what was replaced lies in the keep too)
    r = home.exchange()
    assert r['moved'] == [] and r['left'] == [] and r['both'] == []


def test_a_dated_file_corrected_on_one_side_follows_as_any_other_file(home):
    """A correction counts at once where it was written, and after the next run on the other side; a record that was taken out
    stays out."""
    F = 'report/one/ck/20260301/facts.yaml'
    home.exchange()
    for value in range(3, 16):
        write(home.there, F, facts(size = value, wrong = 1) if value == 14 else facts(size = value))
        assert now(home.there)['size'] == value                # it counts at once, where it was written
        r = home.exchange()
        assert moved(r) == [('here', 'newer', F)] and same(home) and now(home.here) == now(home.there)
        assert (pathlib.Path(r['kept_in']) / '00001-facts.yaml').read_bytes() != read(home.here, F).encode()
    assert now(home.here) == {'size': 15}                       # (the record that 14 brought by mistake stays out)
    assert [p.name for p in (home.here / 'report' / 'one' / 'ck').iterdir()] == ['20260301']


def test_a_day_that_both_sides_change_again_and_again_and_a_person_who_says_what_counts(home):
    F, folder = 'report/one/ck/20260301/facts.yaml', 'report/one/ck/20260301'
    home.exchange()
    for n in range(12):
        for side, root in ((1, home.here), (2, home.there)):
            write(root, F, facts(size = 100 * n + side))
        r = home.exchange()
        assert r['left'] == [] and [x['path'] for x in r['both']] == [F] and same(home)
        lie = sorted(p.name for p in (home.here / folder).iterdir() if p.name != '_versions.yaml')
        assert len(lie) == 2 and {read(home.here, folder + '/' + x) for x in lie} == {facts(size = 100 * n + 1), facts(size = 100 * n + 2)}
        # one text with what both say, and the version beside it is taken out
        write(home.there, F, facts(size = 100 * n + 3, round = n))
        (home.there / folder / lie[1]).unlink()
        r = home.exchange()
        assert [x for x in moved(r) if x[1] != 'told'] == [('here', 'newer', F)] and left(r, 'removed') == [folder + '/' + lie[1]]
        assert moved(home.exchange(take_removals = True)) == [('here', 'remove', folder + '/' + lie[1])] and same(home)
    assert now(home.here) == now(home.there) == {'size': 1103, 'round': 11}


def test_an_entry_of_any_name_is_an_ordinary_one(home):
    """A name with a number and a hash in it says nothing to the exchange."""
    F = 'report/one/ck/20260301--0001-0123456789ab/facts.yaml'
    home.exchange()
    write(home.here, F, facts(size = 1))
    assert moved(home.exchange()) == [('there', 'new', F)]
    write(home.there, F, facts(size = 2))
    assert moved(home.exchange()) == [('here', 'newer', F)]
    write(home.here, 'report/one/ck/20260301/facts.yaml', facts(size = 3))
    assert moved(home.exchange()) == [('there', 'newer', 'report/one/ck/20260301/facts.yaml')] and same(home)
    write(home.here, F, facts(size = 4))
    write(home.there, F, facts(size = 5))
    r = home.exchange()                                     # both versions lie in that entry: no entry more
    assert [x['path'] for x in r['both']] == [F] and same(home) and len(list((home.here / 'report' / 'one' / 'ck').iterdir())) == 2
    (home.here / F).unlink()
    assert left(home.exchange(), 'removed') == [F]


def test_another_entry_of_the_day_moves_beside_two_versions(home):
    F, G = 'report/one/ck/20260301.maker/facts.yaml', 'report/one/ck/20260301.maker+more/facts.yaml'
    write(home.here, G, facts(size = 5))
    write(home.here, F, facts(size = 1))
    write(home.there, F, facts(size = 2))
    r = home.exchange()
    assert [x['path'] for x in r['both']] == [F] and ('there', 'new', G) in moved(r) and r['left'] == [] and r['first'] and same(home)


# --- any other file

def test_a_description_edited_on_one_side_follows_and_on_both_is_a_conflict(home):
    first = home.exchange()
    assert first['moved'] == []
    write(home.there, 'report/one/_desc.yaml', 'name: better\n')
    r = home.exchange()
    assert moved(r) == [('here', 'newer', 'report/one/_desc.yaml')] and read(home.here, 'report/one/_desc.yaml') == 'name: better\n'
    kept = [json.loads(x) for x in (pathlib.Path(r['kept_in']) / 'kept.jsonl').read_text(encoding = 'utf-8').splitlines()]
    assert [k['path'] for k in kept] == ['report/one/_desc.yaml']
    assert (pathlib.Path(r['kept_in']) / kept[0]['file']).read_bytes() == b'name: made up\n'

    write(home.here, 'report/one/_desc.yaml', 'name: mine\n')
    write(home.there, 'report/one/_desc.yaml', 'name: theirs\n')
    for _ in range(2):                                      # it stays one, on both sides as it was
        r = home.exchange()
        assert r['moved'] == [] and left(r, 'conflict') == ['report/one/_desc.yaml']
        assert read(home.here, 'report/one/_desc.yaml') == 'name: mine\n' and read(home.there, 'report/one/_desc.yaml') == 'name: theirs\n'

    # settled by a person: the file is made one on both sides
    write(home.there, 'report/one/_desc.yaml', 'name: mine\n')
    r = home.exchange()
    assert r['moved'] == [] and r['left'] == [] and same(home)

    # ... and a text of before that lies there again is one too: nobody can say whether a person took it back or an old file was
    # put back (it moved before: an old copy of a file went over the newest one)
    write(home.there, 'report/one/_desc.yaml', 'name: better\n')
    for _ in range(2):
        r = home.exchange()
        assert r['moved'] == [] and left(r, 'conflict') == ['report/one/_desc.yaml'] and read(home.here, 'report/one/_desc.yaml') == 'name: mine\n'
    write(home.there, 'report/one/_desc.yaml', 'name: better, said again\n')
    assert moved(home.exchange()) == [('here', 'newer', 'report/one/_desc.yaml')]


def test_without_a_list_what_differs_is_a_conflict(home):
    write(home.there, 'report/one/_desc.yaml', 'name: better\n')
    assert left(home.exchange(), 'conflict') == ['report/one/_desc.yaml']


def test_a_copy_made_after_the_list_knows_what_came_before(home):
    """What is found in a copy at its first run is not known to follow the list that came with it (it did count as a change
    before: so did the files of a copy that a full drive had stopped, or a list that a sync program brought alone)."""
    home.entries()
    shutil.rmtree(home.there)
    shutil.copytree(home.here, home.there)                 # by hand: the list goes with the folder
    r = home.exchange()                                    # right after the copy
    assert r['moved'] == [] and r['left'] == [] and r['notes'] == []
    write(home.there, 'report/one/_desc.yaml', 'name: better\n')
    (home.there / 'report' / 'one' / 'ck' / '20260301' / 'facts.yaml').unlink()
    r = home.exchange()
    assert moved(r) == [('here', 'newer', 'report/one/_desc.yaml')] and left(r, 'removed') == ['report/one/ck/20260301/facts.yaml']


def test_what_changed_in_a_copy_before_its_first_run_is_not_known_to_follow(home):
    home.entries()
    shutil.rmtree(home.there)
    shutil.copytree(home.here, home.there)
    write(home.there, 'report/one/_desc.yaml', 'name: better\n')
    for n in range(3):
        write(home.here, 'report/one/files/%d.txt' % n, 'x%d' % n)
    home.entries()
    (home.there / 'report' / 'one' / 'ck' / '20260301' / 'facts.yaml').unlink()
    r = home.exchange(take_removals = True)
    # (a file that is missing was never there: it comes, and nothing goes on the other side)
    assert [x for x in moved(r) if x[:2] != ('there', 'new')] == [] and len(r['moved']) == 4
    assert left(r, 'conflict') == ['report/one/_desc.yaml'] and 'came there with a copy of the folder' in r['notes'][0]
    assert left(home.exchange(), 'conflict') == ['report/one/_desc.yaml']      # and it stays one
    write(home.here, 'report/one/_desc.yaml', 'name: better\n')
    r = home.exchange()
    assert r['left'] == [] and r['notes'] == [] and same(home)


# --- a removal

def test_a_removal_is_said_and_taken_only_on_a_word(home):
    artifact(home.here, 'two', TWO)
    home.exchange()
    gone = ['report/two/_cmeta.yaml', 'report/two/_desc.yaml']
    shutil.rmtree(home.there / 'report' / 'two')
    for _ in range(2):
        r = home.exchange()
        assert r['moved'] == [] and left(r, 'removed') == gone
        assert (home.here / 'report' / 'two').is_dir() and not (home.there / 'report' / 'two').exists()

    r = home.exchange(take_removals = True)
    assert moved(r) == [('here', 'remove', p) for p in gone] and not (home.here / 'report' / 'two').exists()
    assert home.found() == ['one']
    assert len(list(pathlib.Path(r['kept_in']).iterdir())) == 3      # the two files, and what says where they were
    assert home.exchange()['left'] == []

    # the same artifact made again is new, not a removal
    artifact(home.here, 'two', TWO)
    assert [x[:2] for x in moved(home.exchange())] == [('there', 'new')] * 2


def test_a_removed_file_is_brought_back_on_a_word(home):
    home.exchange()
    (home.there / 'report' / 'one' / 'ck' / '20260301' / 'facts.yaml').unlink()
    r = home.exchange(bring_back = True)
    assert moved(r) == [('there', 'back', 'report/one/ck/20260301/facts.yaml')] and same(home)


def test_what_was_taken_and_put_aside_again_is_not_taken_for_new(home):
    home.exchange()
    third = home.box / 'third'
    shutil.copytree(home.there, third)
    write(third, 'report/one/more.txt', 'more')
    keep = lambda: str(home.box / 'kept')
    ex.exchange(str(home.there), str(third), keep = keep)
    home.exchange(**{'with': str(third)})
    (home.there / 'report' / 'one' / 'more.txt').unlink()                     # held and removed since the last exchange of the two
    r = home.exchange()
    assert r['moved'] == [] and left(r, 'removed') == ['report/one/more.txt']


def test_an_artifact_removed_on_one_side_and_continued_on_the_other_stays(home):
    artifact(home.here, 'two', TWO)
    home.exchange()
    shutil.rmtree(home.there / 'report' / 'two')
    write(home.here, 'report/two/ck/20260701/facts.yaml', facts(size = 5))
    before = files(home.here)
    r = home.exchange(take_removals = True)
    assert r['moved'] == [] and len(left(r, 'conflict')) == 3 and files(home.here) == before
    assert not (home.there / 'report' / 'two').exists()       # no entry without its artifact


def test_a_renamed_artifact_comes_with_its_removal(home):
    home.exchange()
    shutil.move(str(home.there / 'report' / 'one'), str(home.there / 'report' / 'uno'))
    write(home.there, 'report/uno/_cmeta.yaml', 'artifact: uno,%s\ncategory: %s\n' % (ONE, REPORT))
    r = home.exchange()
    assert r['moved'] == [] and len(left(r, 'removed')) == 6 and home.found() == ['one']      # never one UID in two folders
    home.exchange(take_removals = True)
    assert home.found() == ['uno'] and same(home)


def test_two_artifacts_under_one_name_are_not_mixed(home):
    artifact(home.here, 'two', TWO)
    artifact(home.there, 'two', THREE)
    write(home.there, 'report/two/ck/20260701/facts.yaml', facts(size = 5))
    r = home.exchange()
    assert r['moved'] == [] and not (home.here / 'report' / 'two' / 'ck').exists() and 'report/two/ck/20260701/facts.yaml' in left(r, 'conflict')


# --- the list

def test_the_list_says_what_changed_behind_its_back(home):
    r = home.entries(check = True)
    assert not r['there'] and not (home.here / ex.LIST_FILE).exists()
    r = home.entries()
    assert len(r['new']) == 4 and r['there']
    text = read(home.here, ex.LIST_FILE)
    r = home.entries()
    assert (r['new'], r['changed'], r['gone']) == ([], [], []) and read(home.here, ex.LIST_FILE) == text

    write(home.here, 'report/one/_desc.yaml', 'name: changed\n')
    write(home.here, 'report/one/more.txt', 'more')
    (home.here / 'report' / 'one' / 'ck' / '20260301' / 'facts.yaml').unlink()
    r = home.entries(check = True)
    assert (r['new'], r['changed'], r['gone']) == (['report/one/more.txt'], ['report/one/_desc.yaml'], ['report/one/ck/20260301/facts.yaml'])
    assert read(home.here, ex.LIST_FILE) == text            # nothing written
    home.entries()
    assert read(home.here, ex.LIST_FILE).startswith(text)   # only ever added to
    lines = [json.loads(x) for x in read(home.here, ex.LIST_FILE).splitlines()]
    assert [x['sha256'] == pr.hashlib.sha256(b'name: changed\n').hexdigest() for x in lines if x.get('path') == 'report/one/_desc.yaml'] == [False, True]
    assert [x for x in lines if 'gone' in x][0]['path'] == 'report/one/ck/20260301/facts.yaml'
    assert all(x['machine'] and x['seen'] and x['size'] >= 0 for x in lines if 'sha256' in x)


def test_a_change_behind_the_list_is_seen_by_the_exchange(home):
    home.exchange()
    p = home.there / 'report' / 'one' / '_desc.yaml'
    st = p.stat()
    p.write_bytes(b'name: made uq\n')                       # as long as before, and with the time of before
    os.utime(p, ns = (st.st_atime_ns, st.st_mtime_ns))
    assert moved(home.exchange()) == [('here', 'newer', 'report/one/_desc.yaml')]


def test_a_lost_list_costs_knowledge_and_no_file(home):
    write(home.here, 'report/one/extra.txt', 'x')
    home.exchange()
    (home.there / 'report' / 'one' / 'extra.txt').unlink()
    write(home.there, 'report/one/_desc.yaml', 'name: better\n')
    for root in (home.here, home.there):
        (root / ex.LIST_FILE).unlink()
    r = home.exchange()
    assert moved(r) == [('there', 'new', 'report/one/extra.txt')] and left(r, 'conflict') == ['report/one/_desc.yaml']


def test_a_damaged_list_is_said_and_never_taken_for_a_removal_or_an_order(home):
    home.exchange()
    p = home.here / ex.LIST_FILE
    p.write_bytes(p.read_bytes() + b'{"path": "report/one/_desc.yaml", "sha')      # torn by a kill
    assert home.entries(check = True)['odd_lines'] == 1
    write(home.here, 'report/one/more.txt', 'more')
    assert moved(home.exchange()) == [('there', 'new', 'report/one/more.txt')]
    assert home.exchange()['moved'] == [] and home.entries(check = True)['new'] == []


def test_where_a_version_was_first_seen_travels_with_it(home):
    write(home.there, 'report/one/more.txt', 'more')
    ex.entries(str(home.there), machine = 'far-machine')
    home.exchange()
    line = [json.loads(x) for x in read(home.here, ex.LIST_FILE).splitlines() if '"report/one/more.txt"' in x][0]
    assert line['machine'] == 'far-machine' and line['on'] != 'far-machine' and line['came']


# --- a third copy

def test_a_third_copy_comes_to_the_same(home):
    third = home.box / 'third'
    shutil.copytree(home.here, third)
    write(home.here, 'report/one/ck/20260601/facts.yaml', facts(size = 1))
    write(home.there, 'report/one/ck/20260601/facts.yaml', facts(size = 2))
    write(third, 'report/one/ck/20260601/facts.yaml', facts(size = 3))
    write(third, 'report/one/third.txt', '3')

    def around():
        home.exchange()
        a = ex.exchange(str(home.there), str(third), keep = lambda: str(home.box / 'kept'))
        b = home.exchange(**{'with': str(third)})
        return len(a['moved']) + len(b['moved'])

    around()
    around()
    assert around() == 0
    assert files(home.here) == files(home.there) == files(third)
    day = [text for p, text in files(third).items() if p.startswith('report/one/ck/20260601/')]
    assert sorted(day) == [facts(size = n).encode() for n in (1, 2, 3)]                # three versions of one day, each of them once

    # an edit goes from the first to the third through the second, and comes back to nobody as a conflict
    write(third, 'report/one/_desc.yaml', 'name: from the third\n')
    ex.exchange(str(home.there), str(third), keep = lambda: str(home.box / 'kept'))
    r = home.exchange()
    assert moved(r) == [('here', 'newer', 'report/one/_desc.yaml')]
    write(home.here, 'report/one/_desc.yaml', 'name: and on\n')
    assert moved(home.exchange(**{'with': str(third)})) == [('there', 'newer', 'report/one/_desc.yaml')]


# --- a run that was cut

KILLED = '''
import os, sys
from cmeta import exchange as ex
do, n = ex._do, [int(sys.argv[3])]
def cut(plan, s, keep):
    if n[0] == 0:
        os._exit(9)
    n[0] -= 1
    do(plan, s, keep)
def half(plan, s, keep):
    # (killed while a file is on its way)
    if n[0] == 0:
        with open(os.path.join(plan.sides[s.to].root, ex.STAGE, 'file'), 'wb') as f:
            f.write(b'ha')
        os._exit(9)
    n[0] -= 1
    do(plan, s, keep)
ex._do = half if sys.argv[4] == 'half' else cut
ex.exchange(sys.argv[1], sys.argv[2], keep = lambda: sys.argv[5])
'''


@pytest.mark.parametrize('after, how', [(0, 'cut'), (1, 'half'), (3, 'cut'), (4, 'half')])
def test_a_run_that_was_killed_leaves_both_usable_and_the_next_one_ends_it(home, after, how):
    home.exchange()
    artifact(home.there, 'two', TWO)
    write(home.there, 'report/two/ck/20260701/facts.yaml', facts(size = 5))
    write(home.there, 'report/one/_desc.yaml', 'name: better\n')
    artifact(home.here, 'three', THREE)
    before = dict(files(home.here), **files(home.there))
    env = dict(os.environ, PYTHONPATH = str(PACKAGE.parent), PYTHONDONTWRITEBYTECODE = '1')
    p = subprocess.run([sys.executable, '-c', KILLED, str(home.here), str(home.there), str(after), how, str(home.box / 'kept')], env = env,
                       stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, timeout = 120)
    assert p.returncode == 9, p.stdout

    # no half file under any name of the repository, and no artifact that is there without its files
    for root in (home.here, home.there):
        for place, data in files(root).items():
            assert place.startswith(ex.STAGE) or before[place] == data or place == 'report/one/_desc.yaml'
        for alias, count in (('two', 3), ('three', 2)):
            if (root / 'report' / alias / '_cmeta.yaml').exists():
                assert len([p for p in files(root) if p.startswith('report/%s/' % alias)]) == count
    home.ok(category = 'repo', command = 'reindex', arg1 = 'atlas')
    assert 'one' in home.found()
    assert home.entries(check = True)['unfinished']

    r = home.exchange()
    assert r['unfinished_before'] and r['left'] == [] and same(home) and r['indexed']
    assert files(home.here) == before and home.found() == ['one', 'three', 'two']
    assert not home.entries(check = True)['unfinished'] and home.exchange()['moved'] == []


def test_what_cannot_be_moved_is_said_and_comes_with_the_next_run(home, monkeypatch):
    home.exchange()
    write(home.there, 'report/one/a.txt', 'a')
    write(home.there, 'report/one/b.txt', 'b')
    put = ex._put_new

    def full(tmp, path):
        if path.endswith('a.txt'):
            raise OSError(28, 'No space left on device')
        put(tmp, path)

    monkeypatch.setattr(ex, '_put_new', full)
    r = home.access(category = 'repo', command = 'exchange', arg1 = 'atlas', **{'with': str(home.there)})
    assert r['return'] == 1 and [x['path'] for x in r['failed']] == ['report/one/a.txt'] and (home.here / 'report' / 'one' / 'b.txt').is_file()
    monkeypatch.undo()
    assert ex.exchange(str(home.here), str(home.there))['moved'] == [{'path': 'report/one/a.txt', 'kind': 'new', 'to': 'here'}]


# --- a home without any of this

# --- the keep, and what a person reads

def test_the_keep_outlives_every_cleaning(home):
    home.exchange()
    write(home.there, 'report/one/_desc.yaml', 'name: better\n')
    kept = pathlib.Path(home.exchange()['kept_in'])
    assert kept.parent == home.box / 'home' / 'repos' / 'local' / 'result' / ex.KEEP_ALIAS
    home.access(category = 'cache', command = 'clean', all = True, force = True)
    home.access(category = 'result', command = 'delete', arg1 = ex.KEEP_ALIAS, f = True)
    home.access(category = 'result', command = 'delete', arg1 = '*', f = True)
    assert (kept / '00001-_desc.yaml').read_bytes() == b'name: made up\n'
    # emptied by a person: the next run makes its folder again
    shutil.rmtree(kept.parent)
    write(home.there, 'report/one/_desc.yaml', 'name: best\n')
    assert pathlib.Path(home.exchange()['kept_in']).is_dir()


def test_a_person_reads_what_moved_what_did_not_and_what_to_do(home, monkeypatch, capsys):
    write(home.here, 'report/one/x.txt', '1\n')
    write(home.here, 'report/one/gone.txt', '1\n')
    for n in range(3):
        write(home.here, 'report/one/files/%d.txt' % n, '1\n')
    home.exchange()
    write(home.here, 'report/one/_desc.yaml', 'name: a\n')
    write(home.there, 'report/one/_desc.yaml', 'name: b\n')
    write(home.there, 'report/one/x.txt', '2\n')
    write(home.there, 'report/one/run.py', 'x\n')
    (home.there / 'report' / 'one' / 'gone.txt').unlink()
    for n in range(3):
        write(home.there, 'report/one/files/%d.txt' % n, '2\n')
    with open(home.here / ex.LIST_FILE, 'ab') as f:
        f.write(b'\x00 damaged\n')
    real = ex._do

    def do(plan, s, keep):
        if s.place.endswith(('0.txt', '2.txt')):
            raise PermissionError(13, 'held open, made up')
        return real(plan, s, keep)

    monkeypatch.setattr(ex, '_do', do)
    capsys.readouterr()
    r = home.access(con = True, category = 'repo', command = 'exchange', arg1 = 'atlas', **{'with': str(home.there)})
    out = capsys.readouterr().out
    assert r['return'] == 1 and all('files/%d.txt' % n in r['error'] and 'files/%d.txt (here) - PermissionError: held open' % n in out for n in (0, 2))
    assert 'files/1.txt' not in r['error'] and '<- report/one/files/1.txt' in out and 'the same command goes on' in r['error']
    parts = [out.index(x) for x in ('CONFLICT', 'report/one/_desc.yaml', 'To settle one: make the file the same on both sides', 'REMOVED ON ONE SIDE', 'report/one/gone.txt',
                                    'CODE, OR NOT KNOWN AS PLAIN DATA', 'report/one/run.py', 'FAILED')]
    assert parts == sorted(parts) and 'cannot be read' in out and 'is kept in' in out


def said(home, capsys, **words):
    """(the result, what a person reads)."""
    capsys.readouterr()
    r = home.access(con = True, category = 'repo', command = 'exchange', arg1 = 'atlas', **dict({'with': str(home.there)}, **words))
    return r, capsys.readouterr().out


def test_two_versions_of_a_day_are_said_in_words_of_their_own_and_a_conflict_is_no_error(home, capsys):
    DAY = 'report/one/ck/20260601/facts.yaml'
    r, out = said(home, capsys)
    assert r['first'] and 'The first exchange that the lists of these two copies know of' in out
    write(home.here, 'report/one/_desc.yaml', 'name: a\n')
    write(home.there, 'report/one/_desc.yaml', 'name: b\n')
    r, out = said(home, capsys)
    assert not r['first'] and 'first exchange' not in out and 'To settle one' in out and 'BOTH VERSIONS' not in out
    write(home.here, DAY, facts(size = 1))
    write(home.there, DAY, facts(size = 2))
    r, out = said(home, capsys, dry_run = True)
    assert 'BOTH VERSIONS WOULD BE KEPT' in out and same(home) is False
    r, out = said(home, capsys)
    assert r['return'] == 0 and [x['path'] for x in r['left'] if x['kind'] == 'conflict'] == ['report/one/_desc.yaml']
    lines = out.splitlines()
    at = [n for n, x in enumerate(lines) if x.startswith('BOTH VERSIONS ARE KEPT')]
    assert len(at) == 1 and lines[at[0]].endswith('that both sides changed: 1 (cx <category> ck <artifact> says what differs)')
    assert DAY in lines[at[0] + 1] and r['both'][0]['beside'].rpartition('/')[2] in lines[at[0] + 1] and out.index('BOTH VERSIONS') < out.index('CONFLICT')


def test_a_folder_that_is_not_there_is_named(home, capsys):
    for other, words in ((home.box / 'nowhere', 'there is nothing at'), (home.here / '_cmr.yaml', 'no folder')):
        r = home.access(category = 'repo', command = 'exchange', arg1 = 'atlas', **{'with': str(other)})
        assert r['return'] == 1 and words in r['error'] and str(other) in r['error']
    r = home.access(category = 'repo', command = 'exchange', arg1 = 'atlas')
    assert r['return'] == 1 and r['error'].startswith('--with=<folder>')


def test_nothing_is_said_of_the_keep_where_nothing_was_replaced(home, monkeypatch, capsys):
    F, real = 'report/one/_desc.yaml', ex.pr._put
    home.exchange()
    write(home.there, F, 'name: better\n')

    def put(tmp, path):
        if str(path).endswith('_desc.yaml'):
            raise PermissionError(13, 'Access is denied')
        return real(tmp, path)

    monkeypatch.setattr(ex.pr, '_put', put)
    r, out = said(home, capsys)
    assert r['return'] == 1 and r['kept_in'] is None and 'is kept in' not in out and read(home.here, F) == 'name: made up\n'
    assert ('close the program, then the same command' in out) == (os.name == 'nt')

    def put_and_no(tmp, path):                              # (a drive that says no, and has done it)
        real(tmp, path)
        if str(path).endswith('_desc.yaml'):
            raise PermissionError(13, 'Access is denied')

    monkeypatch.setattr(ex.pr, '_put', put_and_no)
    r, out = said(home, capsys)
    assert r['return'] == 1 and r['kept_in'] in out and b'name: made up\n' in [p.read_bytes() for p in pathlib.Path(r['kept_in']).iterdir()]
    monkeypatch.setattr(ex.pr, '_put', real)
    r, out = said(home, capsys)
    assert r['return'] == 0 and r['left'] == [] and same(home)


def test_a_full_drive_says_what_came_and_the_home_finds_it(home, monkeypatch, capsys):
    home.exchange()
    artifact(home.there, 'two', TWO)
    real, n = ex.Entries.write, [0]

    def put(self):
        n[0] += bool(self.lines)
        if n[0] == 3:                                   # (the lists at the end: the files came already)
            raise OSError(28, 'No space left on device')
        return real(self)

    with monkeypatch.context() as m:
        m.setattr(ex.Entries, 'write', put)
        r = home.access(con = True, category = 'repo', command = 'exchange', arg1 = 'atlas', **{'with': str(home.there)})
    out = capsys.readouterr().out
    assert r['return'] == 1 and 'No space left on device' in r['error'] and 'after 2 file(s) were moved' in r['error'] and '<- report/two/_cmeta.yaml' in out
    assert home.found() == ['one', 'two']
    assert home.exchange()['failed'] == [] and home.found() == ['one', 'two']


def test_a_home_that_never_asks_is_as_before(home):
    before = files(home.here)
    home.ok(category = 'report', command = 'update', arg1 = 'atlas:one', meta = {'said': 'x'})
    home.ok(category = 'repo', command = 'reindex', arg1 = 'atlas')
    home.ok(category = 'report', command = 'create', arg1 = 'atlas:fresh')
    assert not [p for p in home.box.rglob('*') if ex.STAGE in p.name or p.name.startswith(ex.LIST_FILE) or 'exchange' in p.name]
    assert set(files(home.here)) > set(before)


def test_the_list_and_what_an_exchange_leaves_are_no_content_for_the_index(home):
    home.exchange()
    write(home.here, ex.STAGE + '/file', 'left behind')
    home.ok(category = 'repo', command = 'reindex', arg1 = 'atlas')
    assert home.found() == ['one']
    home.exchange()
    assert (home.here / ex.STAGE).exists() is False or home.exchange()['moved'] == []
