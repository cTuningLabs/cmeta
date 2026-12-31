"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

`cx repo exchange` between two copies of a protected repository: its sealed list, a holder's word for the code that the list
keeps (`cx protection vouch`), a new repository key (`cx protection rekey`), and a copy that follows without the key. What was
read before a run is read after it, and what cannot be moved is said.

A made-up key, copies as folders under pytest's temporary folder (exchange_copies.py). The same through the command and
with homes: test_exchange_protected.py.

    python -m pytest test_exchange_sealed_lists.py -q -p no:cacheprovider
"""

import os
import random
import shutil
import threading

import pytest

from cmeta import exchange as ex
from cmeta import protected as pr
from exchange_copies import REPORT, SealedCopies, DAY, DESC, facts, files, fresh, left, moved, write

if not pr.sodium_ok():
    pytest.skip('no libsodium on this Python', allow_module_level = True)

C = 'category/demo.deal/'
CODE = {C + '_cmeta.yaml': 'artifact: demo.deal,5f6071829304a1b2\ncategory: category,dd9ea50e7f76467f\napi_dated: yes\nlast_api_version: 1\n',
        C + 'api/v1.py': 'LABEL = 1\n', C + 'api/helper.py': 'H = 1\n', C + 'ck/20260301/api/v1.py': 'LABEL = "march"\n'}
OK = {'vouched': len(CODE)}
KINDS = pytest.mark.parametrize('strict', [True, False], ids = ['only-sealed', 'protected'])
KEYS = pytest.mark.parametrize('key', [True, None], ids = ['key', 'no-key'])


def vouch(c, n, **words):
    fresh()
    pr.vouch_code(str(c.root[n]), c.key_at(c.root[n]), **words)
    fresh()


def code(c, n):
    """What the list of a copy says of its code against what lies there (None: it vouches for none)."""
    fresh()
    r = pr.vouched_code_report(str(c.root[n]), c.row(n), c.key_at(c.root[n]))
    fresh()
    return None if r is None else {k: v for k, v in r.items() if v}


@pytest.fixture()
def vouched(tmp_path):
    """Two copies whose code a holder looked at."""
    c = SealedCopies(tmp_path, more = CODE)
    vouch(c, 'a')
    shutil.rmtree(c.root['b'])
    shutil.copytree(c.root['a'], c.root['b'])
    c.x('a', 'b')
    assert code(c, 'a') == code(c, 'b') == OK
    return c


# --- a holder's word for the code

@pytest.mark.parametrize('one_way', [None, 'here', 'there'])
def test_the_word_for_the_code_outlives_every_run(vouched, one_way):
    c = vouched
    c.w('a', DESC, 'about: a\n')
    c.w('b', 'report/p2/_desc.yaml', 'about: b\n')
    c.w('a', DAY, facts(size = 1))
    c.w('b', DAY, facts(size = 2))
    r = c.x('a', 'b', one_way = one_way)
    assert r['left'] == [] or one_way
    assert code(c, 'a') == code(c, 'b') == OK and c.odd('a') == c.odd('b') == {} and r['notes'] == []
    c.x('a', 'b')
    assert code(c, 'a') == code(c, 'b') == OK


def test_what_a_later_engine_keeps_in_the_list_stays_there(vouched):
    c = vouched
    fresh()
    row, key = c.row('b'), c.key_at(c.root['b'])
    with pr.turn(row['root']):
        L = pr._list_to_write(row, key)
        L['more'] = {'made': 'up'}
        pr._write_list(row, key, L)
    c.w('a', DESC, 'about: a\n')
    c.x('a', 'b')
    assert ex.open_list(str(c.root['b']), key, c.uid)[0]['more'] == {'made': 'up'}


def test_new_code_waits_and_each_side_goes_on_with_its_own(vouched):
    c = vouched
    write(c.root['a'], C + 'api/v1.py', 'LABEL = 2\n')
    vouch(c, 'a')
    c.w('b', DESC, 'about: b\n')
    r = c.x('a', 'b')
    assert left(r, 'code') == [C + 'api/v1.py'] and moved(r) == [('here', 'newer', DESC + '.fpk')]
    assert code(c, 'a') == code(c, 'b') == OK
    r = c.x('a', 'b', take_code = True)
    assert moved(r) == [('there', 'newer', C + 'api/v1.py')] and code(c, 'a') == code(c, 'b') == OK
    assert (c.root['b'] / 'category/demo.deal/api/v1.py').read_text() == 'LABEL = 2\n'


def test_code_that_nobody_vouched_for_does_not_take_the_place_of_code_that_somebody_did(vouched):
    c = vouched
    write(c.root['a'], C + 'api/v1.py', 'LABEL = 2\n')
    c.w('a', DESC, 'about: a\n')
    r = c.x('a', 'b', take_code = True)
    assert left(r, 'code') == [C + 'api/v1.py'] and 'vouch' in r['left'][0]['why'] and code(c, 'b') == OK
    assert c.r('b', DESC) == 'about: a\n'


def test_a_word_in_one_copy_alone_is_said_and_not_carried(tmp_path):
    c = SealedCopies(tmp_path, more = CODE)
    c.x('a', 'b')
    vouch(c, 'a')
    for n in range(2):
        c.w('b', DESC, 'about: %d\n' % n)
        r = c.x('a', 'b')
        assert code(c, 'a') == OK and code(c, 'b') is None and 'one of the two copies alone (here)' in r['notes'][0]
    # ... one that was taken back is not given again
    vouch(c, 'b')
    c.x('a', 'b')
    vouch(c, 'a', withdraw = True)
    c.x('a', 'b')
    assert code(c, 'a') is None and code(c, 'b') == OK


def test_without_the_key_the_list_does_not_come_without_its_code(vouched):
    c = vouched
    write(c.root['a'], C + 'api/v1.py', 'LABEL = 2\n')
    vouch(c, 'a')
    c.w('a', DESC, 'about: a\n')
    before = files(c.root['b'])
    with pytest.raises(ex.Refused, match = 'would stop counting.*take_code'):
        c.x('a', 'b', key = None)
    assert files(c.root['b']) == before and code(c, 'b') == OK
    c.x('a', 'b', key = None, take_code = True)
    assert code(c, 'a') == code(c, 'b') == OK and c.r('b', DESC) == 'about: a\n'


def test_without_the_key_new_dated_code_does_not_stop_the_category_that_lies_there(vouched):
    """The list says which code of a category is in force: with a line for a day whose code did not come, nothing would run."""
    c = vouched
    write(c.root['a'], C + 'ck/20260401/api/v1.py', 'LABEL = "april"\n')
    write(c.root['a'], 'category/another/_cmeta.yaml', 'artifact: another,5f6071829304a1b3\ncategory: category,dd9ea50e7f76467f\n')
    vouch(c, 'a')
    with pytest.raises(ex.Refused, match = '20260401.*would stop counting.*take_code'):
        c.x('a', 'b', key = None)
    c.x('a', 'b', key = None, take_code = True, only = [C + '*', pr.LIST_FILE])
    assert code(c, 'b') == {'vouched': 6, 'gone': ['category/another/_cmeta.yaml']}          # (a category that never was there: said, and no harm)
    assert c.x('a', 'b', key = None, take_code = True)['left'] == [] and code(c, 'b') == {'vouched': 6}


def test_the_code_of_a_category_moves_as_a_whole_or_not_at_all(tmp_path):
    """An API file that asks for a helper module, and the module that is a conflict: neither moves."""
    c = SealedCopies(tmp_path, strict = False, more = CODE)
    c.x('a', 'b')
    write(c.root['a'], C + 'api/v1.py', 'from . import helper\n')
    write(c.root['a'], C + 'api/helper.py', 'H = 2\n')
    write(c.root['b'], C + 'api/helper.py', 'H = 3\n')
    write(c.root['a'], C + 'ck/20260401/api/v1.py', 'LABEL = "april"\n')
    r = c.x('a', 'b', take_code = True)
    assert left(r, 'conflict') == [C + 'api/helper.py', C + 'api/v1.py'] and moved(r) == [('there', 'new', C + 'ck/20260401/api/v1.py')]


@KINDS
@KEYS
def test_dated_code_that_differs_is_said_and_the_others_move(tmp_path, strict, key):
    c = SealedCopies(tmp_path, strict = strict, more = CODE)
    c.x('a', 'b')
    write(c.root['b'], C + 'ck/20260301/api/v1.py', 'LABEL = "april"\n')
    c.w('a', DESC, 'about: a\n')
    r = c.x('a', 'b', key = key)
    assert left(r, 'code') == [C + 'ck/20260301/api/v1.py'] and c.r('b', DESC) == 'about: a\n'
    write(c.root['a'], C + 'ck/20260301/api/v1.py', 'LABEL = "may"\n')
    r = c.x('a', 'b', key = key, take_code = True)
    assert r['moved'] == [] and left(r, 'conflict') == [C + 'ck/20260301/api/v1.py']


# --- a new repository key

def rekey(c, n, to = 'end', key = None):
    """A new key for one copy, up to a step: 'begin', 'staged', 'flip' (it is in force, files wait), 'end'."""
    fresh()
    root, row, old, new = str(c.root[n]), c.row(n), c.key_at(c.root[n]), pr.P().new_key()
    with pr.turn(root):
        pr.rekey_begin(root, c.readers, new, c.uid, {'key_number': 2, 'key_since': '2026-12-28T00:00:00Z'})
        if to != 'begin':
            pr.rekey_stage(root, row, old, new)
        if to in ('flip', 'end'):
            pr.rekey_flip(root, row, new)
        if to == 'end':
            assert pr.rekey_finish(root, row, new, old)['ended']
    fresh()
    return old


def everything(c):
    return {p.relative_to(c.box): p.read_bytes() for r in c.root.values() for p in r.rglob('*') if p.is_file()}


@KINDS
@KEYS
@pytest.mark.parametrize('to', ['begin', 'staged', 'flip', 'end'])
def test_nothing_is_exchanged_with_a_copy_that_takes_a_new_key_or_took_one(tmp_path, strict, key, to):
    for which in 'ab':
        c = SealedCopies(tmp_path / which, strict = strict)
        c.x('a', 'b')
        c.w('a', DESC, 'about: a\n')
        rekey(c, which, to)
        before = everything(c)
        for words in ({}, {'take_code': True}, {'dry_run': True}):
            with pytest.raises(ex.Refused) as e:
                c.x('a', 'b', key = key, **words)
            # (what to do next is in the sentence)
            assert 'cx protection rekey' in str(e.value) and (to != 'end' or 'copy the folder anew from the copy that counts' in str(e.value))
        assert everything(c) == before


@KINDS
def test_a_call_that_holds_the_key_of_before_is_refused(tmp_path, strict):
    c = SealedCopies(tmp_path, strict = strict)
    c.x('a', 'b')
    c.w('b', DESC, 'about: b\n')
    old = rekey(c, 'a')
    before = everything(c)
    with pytest.raises(ex.Refused, match = 'copy the folder anew'):
        c.x('a', 'b', key = old)
    assert everything(c) == before


def test_no_new_key_begins_while_a_run_goes(tmp_path, monkeypatch):
    c = SealedCopies(tmp_path, strict = False)
    c.x('a', 'b')
    c.w('b', DESC, 'about: b\n')
    c.w('b', DAY, facts(size = 1))
    real, said = ex._do, []

    def do(*x):
        def other():                                    # (another thread waits for the turn as another process does)
            try:
                with pr.turn(str(c.root['a'])):
                    said.append('taken')
            except Exception as e:
                said.append(type(e).__name__)

        if not said:
            t = threading.Thread(target = other)
            t.start()
            t.join()
        return real(*x)

    monkeypatch.setenv('CMETA_LOCK_TIMEOUT', '1')
    monkeypatch.setattr(ex, '_do', do)
    c.x('a', 'b')
    assert said and 'taken' not in said and c.odd('a') == {} and c.r('a', DESC) == 'about: b\n'


def test_a_new_key_that_was_taken_while_the_run_waited_for_its_turn(tmp_path, monkeypatch):
    """Looked at before the turn is taken, and once more in it."""
    c = SealedCopies(tmp_path, strict = False)
    c.x('a', 'b')
    c.w('b', DESC, 'about: b\n')
    real, state = ex._Turns.__enter__, {}

    def enter(self):
        rekey(c, 'a')
        state.update(everything(c))
        return real(self)

    monkeypatch.setattr(ex._Turns, '__enter__', enter)
    with pytest.raises(ex.Refused):
        c.x('a', 'b')
    assert {k: v for k, v in everything(c).items() if not k.name.endswith('.lock')} == state


# --- without the key

@KINDS
def test_a_day_that_somebody_wrote_without_the_key_is_left_and_the_rest_moves(tmp_path, strict):
    c = SealedCopies(tmp_path, strict = strict)
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\n')
    c.w('a', 'report/p2/ck/20260401/facts.yaml', facts(size = 100))
    if strict:
        write(c.root['b'], DAY + '.fpk', b'no holder wrote this')
    else:
        c.w('a', DAY, facts(size = 1))
        c.w('b', DAY, facts(size = 2))
    r = c.x('a', 'b', key = None)
    assert left(r, 'left' if strict else 'conflict') == [DAY + '.fpk'] and r['both'] == [] and c.r('b', DESC) == 'about: a\n' and c.r('b', 'report/p2/ck/20260401/facts.yaml') == facts(size = 100)


def test_a_file_that_somebody_put_there_without_the_key_stops_nothing(tmp_path):
    c = SealedCopies(tmp_path)
    c.x('a', 'b')
    write(c.root['b'], 'report/p2/ck/20260401/facts.yaml.fpk', b'no holder wrote this')
    c.w('a', DESC, 'about: a\n')
    r = c.x('a', 'b', key = None)
    assert left(r) == [('report/p2/ck/20260401/facts.yaml.fpk', 'left')] and c.r('b', DESC) == 'about: a\n'
    assert not (c.root['a'] / 'report/p2/ck/20260401').exists()


def test_a_file_that_stays_behind_the_list_that_names_it_is_said(tmp_path):
    c = SealedCopies(tmp_path)
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\n')
    c.w('a', 'report/p2/ck/20260401/facts.yaml', facts(size = 100))
    r = c.x('a', 'b', key = None, only = ['report/p1'])
    late = 'report/p2/ck/20260401/facts.yaml'
    assert left(r, 'left') == [late + '.fpk'] and late in r['notes'][0] and c.odd('b') == {'gone': [late]} and c.r('b', DESC) == 'about: a\n'
    r = c.x('a', 'b', key = None)
    assert r['notes'] == [] and c.odd('b') == {} and files(c.root['a']) == files(c.root['b'])


def test_a_sealed_file_that_nobody_looked_into_is_named(tmp_path):
    c = SealedCopies(tmp_path)
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\ncmd: made up\n')
    c.w('a', 'report/p1/letter.txt', 'words\n')
    r = c.x('a', 'b', key = None)
    assert r['not_looked_into'] == [DESC + '.fpk'] and c.r('b', DESC).endswith('cmd: made up\n')
    c.w('a', 'report/p2/_desc.yaml', 'about: a\nuses: [{task: x}]\n')
    r = c.x('a', 'b')
    assert r['not_looked_into'] == [] and left(r, 'code') == ['report/p2/_desc.yaml.fpk'] and c.odd('a') == c.odd('b') == {}


# --- a conflict over a sealed file, settled by a person

@KINDS
def test_a_conflict_over_a_sealed_file_is_settled_with_its_text(tmp_path, strict):
    F = DESC + '.fpk'
    c = SealedCopies(tmp_path, 'abc', strict = strict)
    c.x('a', 'b')
    c.x('b', 'c')
    c.w('a', DESC, 'about: a\n')
    c.w('b', DESC, 'about: b\n')
    assert left(c.x('a', 'b')) == [(F, 'conflict')]
    # until then the two hold a state of their own each: a copy without the key follows one of them
    assert (F, 'newer') in [x[1:][::-1] for x in moved(c.x('c', 'a', key = None))]
    if strict:
        with pytest.raises(ex.Refused, match = 'moves as a whole'):
            c.x('c', 'b', key = None)
    else:
        assert left(c.x('c', 'b', key = None)) == [(F, 'conflict')]

    for n in 'ab':
        c.w(n, DESC, 'about: both\n')
    r = c.x('a', 'b')
    assert [x[1:] for x in moved(r)] == [('twice', F)] and r['left'] == [] and r['notes'] == []
    for n in 'ab':
        assert left(c.x('c', n, key = None)) == []
    assert [c.r(n, DESC) for n in 'abc'] == ['about: both\n'] * 3 and c.odd('a') == c.odd('b') == c.odd('c') == {}


# --- a dated file that both sides sealed

@KINDS
def test_a_day_that_both_sealed_is_kept_in_both_versions_and_each_list_names_them(tmp_path, strict):
    F, one, two = DAY + '.fpk', facts(size = 1), facts(size = 2)
    c = SealedCopies(tmp_path, 'abc', strict = strict)
    c.x('a', 'b')
    c.x('b', 'c')
    c.w('a', DAY, one, 1780000000)                      # (2026-05-28 20:26:40 UTC)
    c.w('b', DAY, two, 1780000100)
    V = 'report/p1/ck/20260301/facts~20260528-202640-%s.yaml' % pr.digits_of(one.encode(), c.key)
    assert pr.digits_of(one.encode(), c.key) not in (pr.digits_of(one.encode()), pr.digits_of(files(c.root['a'])[F]))
    r = c.x('a', 'b')
    assert r['both'] == [{'path': F, 'beside': V + '.fpk', 'stays': 'there'}] and r['left'] == [] and r['notes'] == []
    for n in 'ab':
        assert c.r(n, DAY) == two and c.beside(n) == {V.rpartition('/')[2]: one} and c.odd(n) == {}
    assert c.x('c', 'a', key = None)['left'] == [] and c.x('b', 'c')['moved'] == [] and c.beside('c') == c.beside('a') and c.r('c', DAY) == two and c.odd('c') == {}
    # an edit at the path, and one of the version beside it, go over as any other
    c.w('c', DAY, facts(size = 3))
    c.w('b', V, facts(size = 1, more = 1))
    r = c.x('b', 'c')
    assert moved(r) == [('here', 'newer', F), ('there', 'newer', V + '.fpk')] and r['left'] == [] and c.odd('b') == c.odd('c') == {}


@KINDS
def test_the_same_values_sealed_on_both_sides_are_no_two_versions(tmp_path, strict):
    c = SealedCopies(tmp_path, strict = strict)
    c.x('a', 'b')
    for n in 'ab':
        c.w(n, DAY, facts(size = 3))
    r = c.x('a', 'b')
    assert [x[1:] for x in moved(r)] == [('twice', DAY + '.fpk')] and r['both'] == [] and c.beside('a') == c.beside('b') == {}


def test_a_sealed_file_that_was_copied_over_by_hand_is_said(tmp_path):
    F = DESC + '.fpk'
    c = SealedCopies(tmp_path)
    c.x('a', 'b')
    c.w('a', DESC, 'about: a\n')
    c.w('b', DESC, 'about: b\n')
    c.x('a', 'b')
    shutil.copy2(c.root['a'] / F, c.root['b'] / F)
    for _ in range(2):
        r = c.x('a', 'b')
        assert r['moved'] == [] and r['left'] == [] and len(r['notes']) == 1 and DESC in r['notes'][0] and '(there)' in r['notes'][0]
        assert c.odd('b') == {'other_bytes': [DESC]} and c.odd('a') == {}
    c.w('b', DESC, 'about: a\n')
    r = c.x('a', 'b')
    assert [x[1:] for x in moved(r)] == [('twice', F)] and r['notes'] == [] and c.odd('a') == c.odd('b') == {} and c.r('b', DESC) == 'about: a\n'
    assert c.x('a', 'b')['notes'] == []


# --- a storm

@pytest.mark.parametrize('seed', range(int(os.environ.get('SEEDS', 6))))
def test_every_copy_opens_whole_after_every_run(tmp_path, monkeypatch, seed):
    """Three copies, holders that write, make and delete artifacts and vouch for code, runs of every kind with and without the key,
    files that cannot be put. After each run a holder reads everything in each copy, and the words for the code are as they were."""
    rnd, real, made = random.Random(900 + seed), ex._do, 2
    c = SealedCopies(tmp_path, 'abc', more = CODE)
    vouch(c, 'a')
    for n in 'bc':
        shutil.rmtree(c.root[n])
        shutil.copytree(c.root['a'], c.root[n])
    for x in ('ab', 'bc', 'ac'):
        c.x(*x)
    for step in range(14):
        n = rnd.choice('abc')
        here = sorted(p.parent.name for p in c.root[n].glob('report/*/_cmeta.yaml'))
        what = rnd.random()
        if what < 0.12:
            made += 1
            c.w(n, 'report/n%d/_cmeta.yaml' % made, 'artifact: n%d,%016x\ncategory: %s\nname: made up\n' % (made, made * 7919, REPORT))
        elif what < 0.2 and len(here) > 1:
            c.delete(n, rnd.choice(here))
        elif what < 0.3:
            write(c.root[n], C + 'api/v1.py', 'LABEL = "%s%d"\n' % (n, step))
            vouch(c, n)
        elif here:
            c.w(n, 'report/%s/%s' % (rnd.choice(here), rnd.choice(['_desc.yaml', 'ck/20260301/facts.yaml', 'ck/20260302/facts.yaml'])), facts(size = step, **{'by_' + n: step}))
        key = rnd.choice([True, True, None])
        held = key and rnd.random() < 0.3               # (without the key: test_what_was_replaced_is_put_back_where_the_next_file_cannot_be)

        def do(*x):
            if held and rnd.random() < 0.3:
                raise PermissionError(13, 'made up: held open')
            return real(*x)

        monkeypatch.setattr(ex, '_do', do)
        words = rnd.choice([{}, {}, {'take_removals': True}, {'bring_back': True}, {'one_way': 'here'}, {'one_way': 'there'}, {'take_code': True}] +
                           ([{'only': ['report/p1']}] if key else []))      # (some paths alone, without the key: the test before this one)
        a, b = rnd.sample('abc', 2)
        try:
            c.x(a, b, key = key, **words)
        except ex.Refused:
            pass
        monkeypatch.setattr(ex, '_do', real)
        for x in 'abc':
            assert c.odd(x) == {} and code(c, x) == OK, (step, x, a + b, words, c.odd(x), code(c, x))
