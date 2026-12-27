"""
A sealing, or a writing back, that stops on its way: what the two functions of the engine leave in the folder, and
what they count.

- A file counts as sealed by a call once its sealed file is IN PLACE (a meta: once its sealed whole is), and as
  written back once its clear file is: a stop that comes after that counts it, and names it in the sealed list.
- The sealed list is put in place by one replace. Where that cannot be done - another program has the list open at
  that moment - the list's own temporary file is not left in the folder (it would count as a clear file that waits),
  and on Windows the replace is tried again for a moment first, as a read is.
- A writing back that wrote a clear file and could not remove its sealed file goes on at the next writing back: a
  clear file that IS its sealed file, byte for byte, has only the removal left. Any other file in that place stops
  the call before a file is written.
- A clear part of a meta that does not read is one that differs: it is written again from the sealed whole.
- A stop that is no file error - and a stop of the process itself - names what the call sealed like any other.
- A sealing vouches for the artifacts of the files that it put in place, and for no other.
- A sealing that stops in a round trip (the list in the folder says "written back") makes no list.

Made-up names, a made-up key, a repository in a folder of its own that no home knows. Everything runs in this
process: "another program has the file for itself" is a stand-in for os.remove or os.replace that refuses for ONE
path and says that it fired.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import os
import pathlib
import sys

import pytest

from cmeta import protected as pr

SUFFIX = pr.SUFFIX
P1_DESC = 'about: the made-up person p1\n'


@pytest.fixture(scope = 'module', autouse = True)
def libsodium():
    if not pr.sodium_ok():
        pytest.skip('no libsodium on this Python')


def write(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(text.encode('utf-8'))


def names_of(folder):
    return sorted(str(p.relative_to(folder)).replace('\\', '/') for p in pathlib.Path(folder).rglob('*') if p.is_file())


def left_behind(root):
    return [n for n in names_of(root) if '.tmp-' in n]


def make(box, strict):
    """A made-up repository of two made-up people, sealed with a made-up key (a first sealing): (its folder, the key)."""
    uid = os.urandom(8).hex()                            # (a UID of its own: the serial of a list only grows in a process)
    root = box / 'r-unit'
    write(root / '_cmr.yaml', 'artifact: r-unit,%s\ncategory: repo,f4f792ab40c7498f\nprotected:\n  key_file: _cmr.protected.fpk\n%s'
          % (uid, '  sealed_only: yes\n' if strict else ''))
    for n, alias in enumerate(('p1', 'p2')):
        write(root / 'demo.person' / alias / '_cmeta.yaml',
              'artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up %s\n' % (alias, '%016x' % (0xa1b2c3d4e5f60000 + n), alias))
        write(root / 'demo.person' / alias / '_desc.yaml', 'about: the made-up person %s\n' % alias)
    key = pr.P().new_key()
    assert pr.seal_repository(str(root), key, anew = True) == 4          # two metas, two files
    return root, key


def counts(root, key):
    st = pr.status(str(root), key)
    return {k: (len(v) if isinstance(v, list) else v) for k, v in st.items()}


def the_list(root, key):
    L = pr.sealed_list(pr._row_at(str(root)), key)
    return None if L is None else {'serial': L.get('serial'), 'open': bool(L.get('open')), 'files': dict(L['files']),
                                   'artifacts': dict(L['artifacts'])}


def stopped(call):
    """What a call answered or raised: {'returned', 'stopped', 'done', 'found', 'listed', 'cause', 'raised'}."""
    out = {'returned': None, 'stopped': False, 'done': None, 'found': None, 'listed': 'n/a', 'cause': '', 'raised': ''}
    try:
        out['returned'] = call()
    except pr.Stopped as x:
        out.update(stopped = True, done = x.done, found = x.found, listed = x.listed, cause = type(x.cause).__name__)
    except Exception as x:
        out['raised'] = type(x).__name__ + ': ' + str(x)
    return out


def refuses(monkeypatch, what, victim, times = None):
    """os.remove or os.replace (`what`) refuses for ONE path - the file that is removed, or the place that a file is
    put in - as when another program has that file for itself; `times`: that many times only. -> the list that
    says each time it fired."""
    real, fired = getattr(os, what), []
    victim = os.path.normcase(os.path.abspath(str(victim)))

    def stand_in(*a, **k):
        target = a[1] if what == 'replace' else a[0]
        if os.path.normcase(os.path.abspath(str(target))) == victim and (times is None or len(fired) < times):
            fired.append(1)
            raise PermissionError(13, 'made up: another program has this file for itself', str(target))
        return real(*a, **k)

    monkeypatch.setattr(os, what, stand_in)
    return fired


# ----------------------------------------------------------------------------- what a call counts as sealed

@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_file_counts_as_sealed_once_its_sealed_file_is_in_place(tmp_path, monkeypatch, strict):
    root, key = make(tmp_path, strict)
    first, second = root / 'demo.person' / 'p1' / 'a-first.txt', root / 'demo.person' / 'p1' / 'b-second.txt'
    write(first, 'written in clear by a program\n')
    write(second, 'written in clear by a program too\n')

    # its sealed file is in place, and the clear file cannot be removed (another program reads it at that moment)
    fired = refuses(monkeypatch, 'remove', first)
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = strict))
    monkeypatch.undo()
    assert fired == [1] and a['stopped'] and a['cause'] == 'PermissionError', a
    assert pathlib.Path(str(first) + SUFFIX).is_file() and first.exists() and not pathlib.Path(str(second) + SUFFIX).exists()
    assert a['done'] == 1, a                                             # (the one whose sealed file is in place)
    if strict:
        assert a['listed'] is True and 'demo.person/p1/a-first.txt' in the_list(root, key)['files'], a
        assert not counts(root, key).get('not_listed')
    else:
        assert a['listed'] is None, a
    assert left_behind(root) == []

    # the same call again: done
    b = stopped(lambda: pr.seal_repository(str(root), key, take_clear = strict))
    assert not b['stopped'] and b['raised'] == '', b
    assert not first.exists() and not second.exists() and pathlib.Path(str(second) + SUFFIX).is_file()
    c = counts(root, key)
    assert not c.get('waiting') and not c.get('not_listed'), c


def test_a_meta_counts_as_sealed_once_its_sealed_whole_is_in_place(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    meta = root / 'demo.person' / 'p0' / '_cmeta.yaml'
    write(meta, 'artifact: p0,a1b2c3d4e5f60008\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p0, written whole in clear\n')

    # a program wrote a new artifact whole in clear; its sealed whole is put in place, its clear part cannot be
    fired = refuses(monkeypatch, 'replace', meta)
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    assert fired == [1] and a['stopped'] and a['done'] == 1 and a['listed'] is True, a
    assert (meta.parent / ('_cmeta.sealed' + SUFFIX)).is_file() and 'demo.person/p0/_cmeta.sealed' in the_list(root, key)['files']
    assert 'name:' in meta.read_text(encoding = 'utf-8') and left_behind(root) == []     # (still whole in clear; nothing half-written)

    b = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    assert not b['stopped'] and b['raised'] == '', b
    assert 'name:' not in meta.read_text(encoding = 'utf-8') and not counts(root, key).get('not_listed')


# ------------------------------------------------------------------------- the sealed list that cannot be put in place

@pytest.mark.parametrize('how', ['at the end', 'at a stop', 'after a writing back'])
def test_the_temporary_file_of_the_sealed_list_is_not_left_where_the_list_cannot_be_put_in_place(tmp_path, monkeypatch, how):
    root, key = make(tmp_path, True)
    p1 = root / 'demo.person' / 'p1'
    if how != 'after a writing back':
        write(p1 / 'a-first.txt', 'written in clear by a program\n')
        write(p1 / 'b-second.txt', 'written in clear by a program too\n')
    if how == 'at a stop':
        (p1 / ('b-second.txt' + SUFFIX)).mkdir()                         # (a folder where the second sealed file would be put)
    before = the_list(root, key)

    fired = refuses(monkeypatch, 'replace', root / pr.LIST_FILE)         # (a reader has the list open: it cannot be replaced)
    if how == 'after a writing back':
        a = stopped(lambda: pr.unseal_repository(str(root), key))
    else:
        a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    # the replace is tried again for a moment on Windows, as a read is: eight times in all
    assert len(fired) == (8 if sys.platform == 'win32' else 1), fired
    assert a['stopped'] and a['listed'] is False, a
    assert a['done'] == {'at the end': 2, 'at a stop': 1, 'after a writing back': 4}[how], a
    assert left_behind(root) == []                                       # nothing of the list's own is left in the folder
    assert the_list(root, key) == before                                 # the list is the one of before
    if how == 'after a writing back':
        assert not [n for n in names_of(root) if n.endswith(SUFFIX) and not n.startswith('_cmr.')]
    else:
        c = counts(root, key)
        assert c.get('not_listed') == a['done'] and (c.get('waiting') or 0) == (1 if how == 'at a stop' else 0), c


def test_a_list_that_cannot_be_put_in_place_for_an_instant_is_put_in_place_on_windows(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    write(root / 'demo.person' / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    fired = refuses(monkeypatch, 'replace', root / pr.LIST_FILE, times = 2)
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    if sys.platform == 'win32':
        assert len(fired) == 2 and not a['stopped'] and a['returned'] == 1, a
        assert not counts(root, key).get('not_listed')
    else:
        # (elsewhere a replace does not wait for a reader: tried once, and the stop says so)
        assert len(fired) == 1 and a['stopped'] and a['listed'] is False, a
    assert left_behind(root) == []


def test_a_clear_part_that_is_written_again_is_not_counted_as_sealed_where_a_sealing_stops(tmp_path, monkeypatch):
    """What a stop says was sealed is the sealed files that the call put in place. A clear part of a meta that the
    call wrote again from its sealed whole is not one: where the list could not be put in place, the number is what
    `not_listed` counts afterwards - the check that the page asks for before a list is made anew by hand."""
    root, key = make(tmp_path, True)
    meta = root / 'demo.person' / 'p2' / '_cmeta.yaml'
    clear = meta.read_bytes()
    assert b'category: demo.person,' in clear
    meta.write_bytes(clear.replace(b'category: demo.person,', b'category: demo.planted,'))    # (a word of a clear key: no key is needed)
    assert counts(root, key).get('meta_changed') == 1
    write(root / 'demo.person' / 'p1' / 'a-first.txt', 'written in clear by a program\n')

    fired = refuses(monkeypatch, 'replace', root / pr.LIST_FILE)
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    assert fired and a['stopped'] and a['listed'] is False, a
    assert meta.read_bytes() == clear                                    # (the clear part IS written again ...)
    c = counts(root, key)
    assert a['done'] == 1 == c.get('not_listed'), (a, c)                 # (... and is not counted: ONE file was sealed)
    assert not c.get('meta_changed') and left_behind(root) == [], c


def test_a_new_artifact_that_a_run_sealed_whose_list_cannot_be_put_in_place_is_counted_as_the_page_says(tmp_path, monkeypatch):
    """A program wrote a new artifact whole in clear; the run seals it and cannot put its list in place. `status`
    counts what the run sealed as `not_listed` - as many as the stop says -, and the clear part of the new meta as
    `meta_not_vouched` (the list of before cannot vouch for it): the two words that the page names for this case."""
    root, key = make(tmp_path, True)
    write(root / 'demo.person' / 'p0' / '_cmeta.yaml', 'artifact: p0,a1b2c3d4e5f60008\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p0\n')
    write(root / 'demo.person' / 'p0' / '_desc.yaml', 'about: the made-up person p0\n')

    fired = refuses(monkeypatch, 'replace', root / pr.LIST_FILE)
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    assert fired and a['stopped'] and a['listed'] is False and a['done'] == 2, a
    c = counts(root, key)
    odd = {k: v for k, v in c.items() if v and k in ('waiting', 'not_listed', 'other_bytes', 'gone', 'meta_changed', 'meta_not_vouched',
                                                     'meta_waiting', 'not_opening', 'clear_beside_sealed')}
    assert odd == {'not_listed': 2, 'meta_not_vouched': 1}, c
    assert left_behind(root) == []


def test_a_temporary_file_of_the_list_that_another_program_holds_stays_and_is_removed_by_hand(tmp_path, monkeypatch):
    """The limit of "the list's own temporary file is removed": where another program has that very file open at that
    moment (Windows), it can be neither put in place nor removed. It stays, counts as a clear file that waits, and
    is removed by hand; what the run sealed is `not_listed` then, as where the list alone was held."""
    root, key = make(tmp_path, True)
    write(root / 'demo.person' / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    real, fired = {'replace': os.replace, 'remove': os.remove}, []

    def held(what):
        def stand_in(*a, **k):
            if os.path.basename(str(a[0])).startswith(pr.LIST_FILE + '.tmp-'):
                fired.append(what)
                raise PermissionError(13, 'made up: another program has this file for itself', str(a[0]))
            return real[what](*a, **k)
        return stand_in

    monkeypatch.setattr(os, 'replace', held('replace'))
    monkeypatch.setattr(os, 'remove', held('remove'))
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    assert 'replace' in fired and 'remove' in fired and a['stopped'] and a['listed'] is False and a['done'] == 1, (a, fired)
    left = left_behind(root)
    assert len(left) == 1 and left[0].startswith(pr.LIST_FILE + '.tmp-'), left
    assert counts(root, key).get('waiting') == 1

    (root / left[0]).unlink()                                            # by hand
    c = counts(root, key)
    assert not c.get('waiting') and c.get('not_listed') == 1, c


# ------------------------------------------------------------- a writing back that could not remove a sealed file

def test_a_writing_back_that_could_not_remove_a_sealed_file_goes_on_at_the_next_one(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    victim = root / 'demo.person' / 'p1' / '_desc.yaml'
    sealed = pathlib.Path(str(victim) + SUFFIX)

    fired = refuses(monkeypatch, 'remove', sealed)                       # (a reader has that sealed file open)
    a = stopped(lambda: pr.unseal_repository(str(root), key))
    monkeypatch.undo()
    assert fired == [1] and a['stopped'] and a['cause'] == 'PermissionError', a
    assert victim.read_text(encoding = 'utf-8') == P1_DESC and sealed.is_file()      # its clear file is whole, beside its sealed file
    after = names_of(root)
    clear_now = [n for n in after if not n.endswith(SUFFIX) and not n.startswith('_cmr.') and '_cmeta.' not in n]
    metas_whole = [n for n in after if n.endswith('_cmeta.yaml') and 'name:' in (root / n).read_text(encoding = 'utf-8')]
    assert a['done'] == len(clear_now) + len(metas_whole) == 2, (a, after)             # (what is back in clear, whole)

    # the same call again: the clear file IS its sealed file, byte for byte - only the removal was left
    b = stopped(lambda: pr.unseal_repository(str(root), key))
    assert not b['stopped'] and b['raised'] == '' and b['returned'] == 3, b           # (that one, and the two of p2)
    assert not [n for n in names_of(root) if n.endswith(SUFFIX)], names_of(root)
    assert victim.read_text(encoding = 'utf-8') == P1_DESC


def test_a_writing_back_says_what_it_found_written_back_apart_from_what_it_wrote(tmp_path, monkeypatch):
    """A second writing back finds one file written back already and removes its sealed file; where it stops later,
    that file is carried as `found`, and not as written by this call."""
    root, key = make(tmp_path, False)
    first = pathlib.Path(str(root / 'demo.person' / 'p1' / '_desc.yaml') + SUFFIX)
    fired = refuses(monkeypatch, 'remove', first)
    a = stopped(lambda: pr.unseal_repository(str(root), key))
    monkeypatch.undo()
    assert fired == [1] and a['stopped'] and a['done'] == 2 and a['found'] == 0, a

    later = pathlib.Path(str(root / 'demo.person' / 'p2' / '_desc.yaml') + SUFFIX)
    fired = refuses(monkeypatch, 'remove', later)
    b = stopped(lambda: pr.unseal_repository(str(root), key))
    monkeypatch.undo()
    assert fired == [1] and b['stopped'] and b['found'] == 1 and b['done'] == 2, b    # (found: p1's file; written: p2's meta and file)
    assert not first.exists() and later.is_file()

    c = stopped(lambda: pr.unseal_repository(str(root), key))
    assert not c['stopped'] and c['raised'] == '' and c['returned'] == 1, c
    assert not [n for n in names_of(root) if n.endswith(SUFFIX)], names_of(root)


def test_in_a_sealed_only_repository_too_a_clear_file_that_is_its_sealed_file_has_only_the_removal_left(tmp_path, monkeypatch):
    """Where the writing back of a sealed-only repository stopped at the removal of its first sealed file, all that
    it left in clear is that file beside its own sealed file: the list vouches for those very bytes, and the next
    writing back has only the removal left. (Whatever else waits there is refused before, by the list.)"""
    root, key = make(tmp_path, True)
    note = root / 'demo.person' / 'p1' / 'A-note.txt'                    # (its name sorts before the meta: the first sealed file)
    write(note, 'a note whose name sorts before the meta\n')
    assert pr.seal_repository(str(root), key, take_clear = True) == 1
    sealed = pathlib.Path(str(note) + SUFFIX)

    fired = refuses(monkeypatch, 'remove', sealed)
    a = stopped(lambda: pr.unseal_repository(str(root), key))
    monkeypatch.undo()
    assert fired == [1] and a['stopped'] and a['done'] == 1, a
    assert note.is_file() and sealed.is_file() and counts(root, key).get('clear_beside_sealed') == 1

    b = stopped(lambda: pr.unseal_repository(str(root), key))
    assert not b['stopped'] and b['raised'] == '' and b['returned'] == 5, b
    assert not [n for n in names_of(root) if n.endswith(SUFFIX) and not n.startswith('_cmr.')], names_of(root)
    assert the_list(root, key)['open'] is True


def test_a_clear_file_beside_its_sealed_file_that_is_not_that_file_stops_the_writing_back(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    victim = root / 'demo.person' / 'p1' / '_desc.yaml'
    sealed = pathlib.Path(str(victim) + SUFFIX)
    fired = refuses(monkeypatch, 'remove', sealed)
    assert stopped(lambda: pr.unseal_repository(str(root), key))['stopped'] and fired == [1]
    monkeypatch.undo()

    # somebody writes that clear file meanwhile: it is not the sealed file any more
    victim.write_text('about: something else\n', encoding = 'utf-8')
    before = {n: (root / n).read_bytes() for n in names_of(root)}
    b = stopped(lambda: pr.unseal_repository(str(root), key))
    assert b['raised'].startswith('Refused: ') and 'is there in clear already: nothing written back' in b['raised'], b
    assert {n: (root / n).read_bytes() for n in names_of(root)} == before
    # ... a folder of that name, and a sealed file that does not open beside a clear one: the same refusal
    victim.unlink()
    victim.mkdir()
    b = stopped(lambda: pr.unseal_repository(str(root), key))
    assert 'is there in clear already: nothing written back' in b['raised'], b
    victim.rmdir()
    victim.write_bytes(P1_DESC.encode('utf-8'))                           # (the file itself again, byte for byte)
    whole = sealed.read_bytes()
    sealed.write_bytes(whole[:-1] + bytes([whole[-1] ^ 1]))
    b = stopped(lambda: pr.unseal_repository(str(root), key))
    assert 'is there in clear already: nothing written back' in b['raised'], b
    sealed.write_bytes(whole)
    assert stopped(lambda: pr.unseal_repository(str(root), key))['returned'] == 3


def test_a_clear_file_that_changes_between_the_look_and_its_turn_keeps_its_sealed_file(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    victim = root / 'demo.person' / 'p1' / '_desc.yaml'
    sealed = pathlib.Path(str(victim) + SUFFIX)
    fired = refuses(monkeypatch, 'remove', sealed)
    assert stopped(lambda: pr.unseal_repository(str(root), key))['stopped'] and fired == [1]
    monkeypatch.undo()

    # the clear file IS its sealed file when the call looks - and somebody writes it right after that look
    real, looks = pr._same_bytes, []

    def same_bytes(path, data):
        same = real(path, data)
        looks.append(same)
        if len(looks) == 1:
            victim.write_bytes(b'about: something else\n')
        return same

    monkeypatch.setattr(pr, '_same_bytes', same_bytes)
    a = stopped(lambda: pr.unseal_repository(str(root), key))
    monkeypatch.undo()
    assert looks == [True, False] and a['stopped'] and a['cause'] == 'Refused' and a['done'] == 0, (a, looks)
    assert sealed.is_file() and victim.read_bytes() == b'about: something else\n'     # the sealed file is not removed


# ------------------------------------------------------------------------------ a clear part that does not read

@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_clear_part_of_a_meta_that_does_not_read_is_written_again_from_the_sealed_whole(tmp_path, strict):
    root, key = make(tmp_path, strict)
    meta = root / 'demo.person' / 'p2' / '_cmeta.yaml'
    clear = pr._parse_meta('_cmeta.yaml', meta.read_bytes())
    write(meta, 'artifact: [p2\n')                                       # (no key is needed to write that)
    write(root / 'demo.person' / 'p1' / 'a-first.txt', 'written in clear by a program\n')

    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = strict))
    assert not a['stopped'] and a['raised'] == '' and a['returned'] == 2, a           # (one clear part, one file)
    assert pr._parse_meta('_cmeta.yaml', meta.read_bytes()) == clear
    c = counts(root, key)
    assert not c.get('waiting') and not c.get('not_listed') and not c.get('meta_changed'), c


# ------------------------------------------------------------------------------- a stop that is no file error

def seals_until(monkeypatch, name, error):
    """The sealing code refuses at the file `name` with `error`. -> the list that says that it fired."""
    P, fired = pr.P(), []
    real = P.seal

    def seal(data, key, place = None, **k):
        if str(place).endswith(name):
            fired.append(1)
            raise error
        return real(data, key, place = place, **k)

    monkeypatch.setattr(P, 'seal', seal)
    return fired


def two_wait(root):
    p1 = root / 'demo.person' / 'p1'
    write(p1 / 'a-first.txt', 'written in clear by a program\n')
    write(p1 / 'b-second.txt', 'written in clear by a program too\n')
    return p1


def test_a_stop_that_is_no_file_error_names_what_the_call_sealed_like_any_other(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    p1 = two_wait(root)
    fired = seals_until(monkeypatch, 'b-second.txt', ValueError('made up: not a file error'))
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    assert fired == [1] and a['stopped'] and a['cause'] == 'ValueError' and a['done'] == 1 and a['listed'] is True, a
    assert 'demo.person/p1/a-first.txt' in the_list(root, key)['files'] and not counts(root, key).get('not_listed')
    assert (p1 / 'b-second.txt').exists() and left_behind(root) == []


def test_a_sealing_that_is_stopped_with_the_process_names_what_it_sealed_and_the_stop_goes_on(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    p1 = two_wait(root)
    fired = seals_until(monkeypatch, 'b-second.txt', KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        pr.seal_repository(str(root), key, take_clear = True)
    monkeypatch.undo()
    assert fired == [1]
    assert 'demo.person/p1/a-first.txt' in the_list(root, key)['files'] and not counts(root, key).get('not_listed')
    assert (p1 / 'b-second.txt').exists() and left_behind(root) == []


def test_a_file_that_does_not_open_back_to_the_same_bytes_is_left_as_it_was_and_what_was_sealed_before_is_named(tmp_path, monkeypatch):
    """The sealing checks each sealed file before it puts it in place: it must open back to the same bytes. One that
    does not stops the call like anything else - the file itself is left as it was."""
    root, key = make(tmp_path, True)
    p1 = two_wait(root)
    P, fired, caught = pr.P(), [], []
    real = P.unseal

    def unseal(blob, key, place = None, **k):
        data = real(blob, key, place = place, **k)
        if str(place).endswith('b-second.txt'):
            fired.append(1)
            return data + b'?'
        return data

    monkeypatch.setattr(P, 'unseal', unseal)
    try:
        pr.seal_repository(str(root), key, take_clear = True)
    except pr.Stopped as x:
        caught.append(x)
    monkeypatch.undo()
    assert fired == [1] and len(caught) == 1, (fired, caught)
    x = caught[0]
    assert isinstance(x.cause, pr.Refused) and x.done == 1 and x.listed is True, (x.cause, x.done, x.listed)
    assert str(x.cause) == "'demo.person/p1/b-second.txt' did not open back to the same bytes: this file is left as it was", str(x.cause)
    assert str(x) == 'Refused: ' + str(x.cause) and x.at == 'demo.person/p1/b-second.txt', (str(x), x.at)
    assert (p1 / 'b-second.txt').read_bytes() == b'written in clear by a program too\n'
    assert not (p1 / ('b-second.txt' + SUFFIX)).exists() and left_behind(root) == []
    assert 'demo.person/p1/a-first.txt' in the_list(root, key)['files'] and not counts(root, key).get('not_listed')


def test_a_writing_back_that_stops_at_what_is_no_file_error_is_a_stop_like_any_other(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    P, calls = pr.P(), []
    real = P.unseal

    def unseal(blob, key, place = None, **k):
        # (the look before anything is written opens all four; the third file of the writing back itself does not open)
        calls.append(place)
        if len(calls) == 4 + 3:
            raise ValueError('made up: not a file error')
        return real(blob, key, place = place, **k)

    monkeypatch.setattr(P, 'unseal', unseal)
    a = stopped(lambda: pr.unseal_repository(str(root), key))
    monkeypatch.undo()
    assert len(calls) == 7 and a['stopped'] and a['cause'] == 'ValueError' and a['done'] == 2, (a, calls)
    assert left_behind(root) == [] and len([n for n in names_of(root) if n.endswith(SUFFIX)]) == 2
    assert stopped(lambda: pr.unseal_repository(str(root), key))['returned'] == 2


# ----------------------------------------------------------------------------- what a sealing vouches for

@pytest.mark.parametrize('how', ['at a stop', 'at the end'])
def test_a_sealing_vouches_for_the_artifacts_of_its_own_files_alone(tmp_path, how):
    root, key = make(tmp_path, True)
    row = pr._row_at(str(root))
    p1, p2 = root / 'demo.person' / 'p1', root / 'demo.person' / 'p2'
    older = (p1 / ('_cmeta.sealed' + SUFFIX)).read_bytes()
    pr.write_meta(row, key, str(p1 / '_cmeta.yaml'),
                  b'artifact: p1,a1b2c3d4e5f60000\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p1, the SECOND text\n')
    assert (p1 / ('_cmeta.sealed' + SUFFIX)).read_bytes() != older
    # no key: the older sealed meta of p1 put back, and a tag put into its clear part
    (p1 / ('_cmeta.sealed' + SUFFIX)).write_bytes(older)
    (p1 / '_cmeta.yaml').write_bytes((p1 / '_cmeta.yaml').read_bytes() + b'tags:\n- planted\n')
    write(p2 / 'a-first.txt', 'in clear\n')
    write(p2 / 'b-second.txt', 'in clear too\n')
    if how == 'at a stop':
        (p2 / ('b-second.txt' + SUFFIX)).mkdir()
    before, c_before = the_list(root, key), counts(root, key)
    assert c_before['meta_changed'] == 1 and c_before['other_bytes'] == 1, c_before

    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    after, c_after = the_list(root, key), counts(root, key)
    assert a['stopped'] == (how == 'at a stop') and set(after['files']) - set(before['files']), a      # (the sealing named something)
    # the artifact that somebody changed is not vouched for by a sealing of ANOTHER artifact's files
    otherwise = sorted(k for k in set(before['artifacts']) | set(after['artifacts']) if after['artifacts'].get(k) != before['artifacts'].get(k))
    assert c_after['meta_changed'] == 1 and otherwise == [], (c_after, otherwise)


# ------------------------------------------------------------------------------ a round trip whose sealing stops

def test_a_sealing_that_stops_in_a_round_trip_makes_no_list(tmp_path):
    root, key = make(tmp_path, True)
    p1, p2 = root / 'demo.person' / 'p1', root / 'demo.person' / 'p2'
    assert pr.unseal_repository(str(root), key) == 4
    back = the_list(root, key)
    assert back['open'] and back['files'] == {}                          # the list says "written back", and names nothing
    write(p1 / 'a-first.txt', 'written in clear by a program\n')
    write(p2 / 'z-last.txt', 'written in clear by a program too\n')
    (p2 / ('z-last.txt' + SUFFIX)).mkdir()                               # (a folder where the sealed file of the last one would be put)

    a = stopped(lambda: pr.seal_repository(str(root), key, anew = True))
    assert a['stopped'] and a['listed'] is None and a['done'] >= 1, a
    assert the_list(root, key) == back and left_behind(root) == []       # the list of such a sealing is made at its END: none is made

    (p2 / ('z-last.txt' + SUFFIX)).rmdir()
    b = stopped(lambda: pr.seal_repository(str(root), key, anew = True))
    assert not b['stopped'] and b['raised'] == '', b
    L, c = the_list(root, key), counts(root, key)
    assert not L['open'] and 'demo.person/p2/z-last.txt' in L['files'] and not c.get('waiting') and not c.get('not_listed'), (L, c)


# ----------------------------------------------------------------------------- the file that a stop was at

@pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
def test_a_stop_that_is_no_file_error_says_the_file_that_the_call_was_at(tmp_path, strict):
    """A file error names its file itself. Anything else that stops a sealing is said with the file that the call was
    at: here the clear part of one meta was given the other name that a meta may have (no key is needed for that),
    so its sealed whole - YAML - is read as JSON."""
    root, key = make(tmp_path, strict)
    p2 = root / 'demo.person' / 'p2'
    clear = pr._parse_meta('_cmeta.yaml', (p2 / '_cmeta.yaml').read_bytes())
    (p2 / '_cmeta.yaml').unlink()
    (p2 / '_cmeta.json').write_bytes(pr._meta_text('_cmeta.json', clear))
    write(root / 'demo.person' / 'p1' / 'a-first.txt', 'written in clear by a program\n')

    with pytest.raises(pr.Stopped) as x:
        pr.seal_repository(str(root), key, take_clear = strict)
    assert not isinstance(x.value.cause, OSError), x.value.cause        # (the story happened: a stop that is no file error)
    assert x.value.at == 'demo.person/p2/_cmeta.json' and x.value.done == 0, (x.value.at, x.value.done)
    assert str(x.value).endswith("; the file it was at: 'demo.person/p2/_cmeta.json'"), str(x.value)
    assert (root / 'demo.person' / 'p1' / 'a-first.txt').exists() and left_behind(root) == []


def test_a_stop_at_a_file_error_is_said_as_the_error_says_it_and_knows_its_file_too(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    two_wait(root)
    fired = seals_until(monkeypatch, 'b-second.txt', PermissionError(13, 'made up: another program has this file for itself', 'b-second.txt'))
    with pytest.raises(pr.Stopped) as x:
        pr.seal_repository(str(root), key, take_clear = True)
    monkeypatch.undo()
    assert fired == [1] and x.value.at == 'demo.person/p1/b-second.txt' and x.value.done == 1
    assert 'the file it was at' not in str(x.value) and 'b-second.txt' in str(x.value), str(x.value)


def test_a_writing_back_that_stops_at_what_is_no_file_error_says_the_file_that_it_was_at(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    P, calls = pr.P(), []
    real = P.unseal

    def unseal(blob, key, place = None, **k):
        # (the look before anything is written opens all four; the third file of the writing back itself does not open)
        calls.append(place)
        if len(calls) == 4 + 3:
            raise ValueError('made up: not a file error')
        return real(blob, key, place = place, **k)

    monkeypatch.setattr(P, 'unseal', unseal)
    with pytest.raises(pr.Stopped) as x:
        pr.unseal_repository(str(root), key)
    monkeypatch.undo()
    assert len(calls) == 7 and x.value.at == calls[-1] and x.value.done == 2, (calls, x.value.at)
    assert str(x.value) == 'ValueError: made up: not a file error; the file it was at: %r' % calls[-1]


def test_a_clear_part_that_is_written_again_is_not_counted_where_a_sealing_stops_at_a_file(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    meta = root / 'demo.person' / 'p2' / '_cmeta.yaml'
    clear = meta.read_bytes()
    meta.write_bytes(clear.replace(b'category: demo.person,', b'category: demo.planted,'))    # (a word of a clear key: no key is needed)
    two_wait(root)
    fired = seals_until(monkeypatch, 'b-second.txt', ValueError('made up: not a file error'))
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    assert fired == [1] and a['stopped'] and a['listed'] is True, a
    assert meta.read_bytes() == clear                                    # (the clear part IS written again ...)
    assert a['done'] == 1, a                                             # (... and a-first.txt alone was sealed)


# ----------------------------------------------------------------------------- stopped with the process; a link

def test_a_link_in_the_place_of_a_clear_file_is_not_that_file(tmp_path, monkeypatch):
    """A clear file beside its sealed file has only the removal left when it IS that file. A link that reads as the
    same bytes is not a plain file: the writing back stops before anything is written, and the sealed file stays."""
    root, key = make(tmp_path, False)
    victim = root / 'demo.person' / 'p1' / '_desc.yaml'
    sealed = pathlib.Path(str(victim) + SUFFIX)
    fired = refuses(monkeypatch, 'remove', sealed)
    assert stopped(lambda: pr.unseal_repository(str(root), key))['stopped'] and fired == [1]
    monkeypatch.undo()
    same = victim.read_bytes()
    elsewhere = tmp_path / 'elsewhere.txt'
    elsewhere.write_bytes(same)
    victim.unlink()
    try:
        os.symlink(str(elsewhere), str(victim))
    except (OSError, NotImplementedError):
        pytest.skip('this account can make no link on this system')
    assert victim.read_bytes() == same                                   # (the story: the link reads as the file would)
    assert pr._same_bytes(str(victim), same) is False
    b = stopped(lambda: pr.unseal_repository(str(root), key))
    assert 'is there in clear already: nothing written back' in b['raised'] and sealed.is_file(), b

    # the file itself again, byte for byte: only the removal is left
    victim.unlink()
    victim.write_bytes(same)
    assert stopped(lambda: pr.unseal_repository(str(root), key))['returned'] == 3


def test_a_writing_back_that_is_stopped_with_the_process_leaves_no_whole_meta_in_a_temporary_file(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    meta = os.path.normcase(os.path.abspath(str(root / 'demo.person' / 'p1' / '_cmeta.yaml')))
    real, fired = os.replace, []

    def replace(src, dst, *a, **k):
        if os.path.normcase(os.path.abspath(str(dst))) == meta:
            fired.append(os.path.basename(str(src)))
            raise KeyboardInterrupt()
        return real(src, dst, *a, **k)

    monkeypatch.setattr(os, 'replace', replace)
    with pytest.raises(KeyboardInterrupt):
        pr.unseal_repository(str(root), key)
    monkeypatch.undo()
    assert len(fired) == 1 and '.tmp-' in fired[0]                       # (the stand-in fired: the whole meta was in its temporary file)
    assert left_behind(root) == []


def test_a_sealing_that_is_stopped_with_the_process_while_its_list_is_put_in_place_leaves_no_temporary_file(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    write(root / 'demo.person' / 'p1' / 'a-first.txt', 'written in clear by a program\n')
    fired = []

    def put(tmp, path):
        fired.append(os.path.basename(tmp))
        raise KeyboardInterrupt()

    monkeypatch.setattr(pr, '_put', put)
    with pytest.raises(KeyboardInterrupt):
        pr.seal_repository(str(root), key, take_clear = True)
    monkeypatch.undo()
    assert len(fired) == 1 and fired[0].startswith(pr.LIST_FILE + '.tmp-')
    assert left_behind(root) == []


# ----------------------------------------------------------------------------- the order of the folders

def lists_the_other_way_round(monkeypatch):
    """os.walk hands the folders and the files of every folder in the reverse order of their names: no system
    promises an order (NTFS lists a folder by name; ext4 and APFS do not). -> the list that says what it handed:
    (a folder's name, its folders in the order that they were handed in)."""
    real, handed = os.walk, []

    def walk(top, *a, **k):
        for r, dirs, files in real(top, *a, **k):
            dirs.sort(reverse = True)
            files.sort(reverse = True)
            handed.append((os.path.basename(r), list(dirs)))
            yield r, dirs, files

    monkeypatch.setattr(os, 'walk', walk)
    return handed


def test_a_writing_back_takes_the_folders_in_the_order_of_their_names_however_the_system_lists_them(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    handed = lists_the_other_way_round(monkeypatch)
    P, calls = pr.P(), []
    real = P.unseal

    def unseal(blob, key, place = None, **k):
        calls.append(place)
        if len(calls) == 4 + 2:
            raise ValueError('made up: not a file error')         # (the second file of the writing back itself)
        return real(blob, key, place = place, **k)

    monkeypatch.setattr(P, 'unseal', unseal)
    with pytest.raises(pr.Stopped) as x:
        pr.unseal_repository(str(root), key)
    monkeypatch.undo()
    assert ('demo.person', ['p2', 'p1']) in handed, handed               # (the stand-in fired: p2 was handed first)
    # the look before anything is written, then the writing back: p1 before p2, the files of a folder by name
    assert [c.split('/')[1] for c in calls] == ['p1', 'p1', 'p2', 'p2', 'p1', 'p1'], calls
    assert x.value.done == 1 and x.value.at == 'demo.person/p1/_desc.yaml', (x.value.done, x.value.at)
    assert [n for n in names_of(root) if n.endswith(SUFFIX) and not n.startswith('_cmr.')] == \
        ['demo.person/p1/_desc.yaml' + SUFFIX, 'demo.person/p2/' + pr.META_SEALED + SUFFIX, 'demo.person/p2/_desc.yaml' + SUFFIX]


def test_the_status_names_what_does_not_open_in_the_order_of_the_names_however_the_system_lists_them(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    for alias in ('p1', 'p2'):
        for name in ('b.txt', 'a.txt'):
            (root / 'demo.person' / alias / (name + SUFFIX)).write_bytes(b'not sealed with any key of this repository')
    handed = lists_the_other_way_round(monkeypatch)
    st = pr.status(str(root), key)
    monkeypatch.undo()
    assert ('demo.person', ['p2', 'p1']) in handed, handed
    assert st['not_opening'] == ['demo.person/p1/a.txt', 'demo.person/p1/b.txt', 'demo.person/p2/a.txt', 'demo.person/p2/b.txt'], st


# ------------------------------------------------- the page's check before a sealed list is made anew by hand

def a_new_file(root):
    write(root / 'demo.person' / 'p1' / 'a-first.txt', 'written in clear by a program\n')


def a_file_again(root):
    # (a program that does not seal as it writes wrote a new version of a file that has a sealed file)
    write(root / 'demo.person' / 'p1' / '_desc.yaml', 'about: the made-up person p1, as a program wrote it anew\n')


def a_new_artifact(root):
    write(root / 'demo.person' / 'p3' / '_cmeta.yaml', 'artifact: p3,a1b2c3d4e5f60009\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p3\n')
    write(root / 'demo.person' / 'p3' / '_desc.yaml', 'about: the made-up person p3\n')


def a_meta_again(root):
    write(root / 'demo.person' / 'p1' / '_cmeta.yaml',
          'artifact: p1,a1b2c3d4e5f60000\ncategory: demo.person,3d4e5f6071829304\nname: Made Up p1, with a new name\n')


def a_meta_again_with_another_clear_key(root):
    write(root / 'demo.person' / 'p1' / '_cmeta.yaml',
          'artifact: p1,a1b2c3d4e5f60000\ncategory: demo.person,3d4e5f6071829304\ntags:\n- made-up\nname: Made Up p1\n')


def a_clear_part_alone(root):
    # (the clear part of a meta changed by one tag: written again from the sealed whole - no sealed file is put in place)
    p = root / 'demo.person' / 'p2' / '_cmeta.yaml'
    p.write_bytes(p.read_bytes() + b'tags:\n- planted\n')


# what was written in clear before the run -> (the sealed files that the run puts in place, what `status` counts then)
THE_RUNS_OWN_WORK = {
    'a new file': ([a_new_file], 1, {'not_listed': 1}),
    'a file sealed again': ([a_file_again], 1, {'other_bytes': 1}),
    'a new artifact': ([a_new_artifact], 2, {'not_listed': 2, 'meta_not_vouched': 1}),
    'the whole meta of a known artifact': ([a_meta_again], 1, {'other_bytes': 1}),
    'the whole meta with another clear key': ([a_meta_again_with_another_clear_key], 1, {'other_bytes': 1, 'meta_changed': 1}),
    'a clear part written again alone': ([a_clear_part_alone], 0, {}),
    'all of it at once': ([a_new_file, a_file_again, a_new_artifact, a_meta_again_with_another_clear_key, a_clear_part_alone], 5,
                          {'not_listed': 3, 'other_bytes': 2, 'meta_not_vouched': 1, 'meta_changed': 1}),
}


def odd_counts(root, key):
    c = counts(root, key)
    return {k: c[k] for k in ('waiting', 'not_listed', 'other_bytes', 'gone', 'meta_changed', 'meta_not_vouched', 'meta_waiting',
                              'not_opening', 'clear_beside_sealed') if c.get(k)}


def an_older_file_taken_away_since(root, key):
    """An older file of the repository: sealed once by the holder and taken away since - the list names it no more.
    -> (the path that its sealed file had, its bytes): somebody without a key can put it back."""
    p2 = root / 'demo.person' / 'p2'
    write(p2 / 'x-old.txt', 'an older file that the holder took away since\n')
    assert pr.seal_repository(str(root), key, take_clear = True) == 1
    sealed = p2 / ('x-old.txt' + SUFFIX)
    older = sealed.read_bytes()
    sealed.unlink()
    pr.write_sealed_list(str(root), key)                                 # (the holder's word: what is there is the repository)
    assert odd_counts(root, key) == {}
    return sealed, older


def the_run_whose_list_cannot_be_put_in_place(monkeypatch, root, key):
    fired = refuses(monkeypatch, 'replace', root / pr.LIST_FILE)         # (a reader has the list open at that moment)
    a = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    monkeypatch.undo()
    assert fired and a['stopped'] and a['listed'] is False, (fired, a)   # (the story happened)
    return a


@pytest.mark.parametrize('put_back', [False, True], ids = ['nothing else in the folder', 'an older sealed file put back'])
@pytest.mark.parametrize('what', sorted(THE_RUNS_OWN_WORK))
def test_what_a_run_sealed_whose_list_cannot_be_put_in_place_is_counted_as_the_page_says(tmp_path, monkeypatch, what, put_back):
    """The page (section 9): a file that the run sealed new is counted as `not_listed`, one that it sealed again as
    `other_bytes`, an artifact that it sealed new as `meta_not_vouched`, a known artifact whose meta it sealed again
    with other clear keys as `meta_changed`; `not_listed` and `other_bytes` together count exactly as many files as
    the stop says were sealed - and one more for a sealed file that the run did not put there."""
    did, sealed_by_the_run, kinds = THE_RUNS_OWN_WORK[what]
    root, key = make(tmp_path, True)
    if put_back:
        sealed, older = an_older_file_taken_away_since(root, key)
        sealed.write_bytes(older)                                        # (no key is needed for that)
    for write_it in did:
        write_it(root)
    a = the_run_whose_list_cannot_be_put_in_place(monkeypatch, root, key)
    c = odd_counts(root, key)
    expected = dict(kinds)
    if put_back:
        expected['not_listed'] = expected.get('not_listed', 0) + 1
    assert a['done'] == sealed_by_the_run and c == expected, (a, c, expected)
    assert c.get('not_listed', 0) + c.get('other_bytes', 0) == a['done'] + (1 if put_back else 0), (a, c)
    # ... and the same call again takes nothing of it
    b = stopped(lambda: pr.seal_repository(str(root), key, take_clear = True))
    assert not b['stopped'] and b['raised'] == '' and b['returned'] == 0 and odd_counts(root, key) == c, (b, odd_counts(root, key))


def test_fewer_than_the_stop_said_where_a_sealed_file_of_the_run_is_gone_or_the_one_of_before_is_back(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    p1 = root / 'demo.person' / 'p1'
    of_before = (p1 / ('_desc.yaml' + SUFFIX)).read_bytes()
    a_new_file(root)
    a_file_again(root)
    a = the_run_whose_list_cannot_be_put_in_place(monkeypatch, root, key)
    assert a['done'] == 2 and odd_counts(root, key) == {'not_listed': 1, 'other_bytes': 1}, (a, odd_counts(root, key))
    # no key: the sealed file of before put back in the place of the one that the run sealed again ...
    (p1 / ('_desc.yaml' + SUFFIX)).write_bytes(of_before)
    assert odd_counts(root, key) == {'not_listed': 1}                    # (one fewer than the stop said)
    # ... and the file that the run sealed new taken away
    (p1 / ('a-first.txt' + SUFFIX)).unlink()
    assert odd_counts(root, key) == {}


@pytest.mark.parametrize('where', ['in another place', 'in its own place'])
def test_the_counts_do_not_tell_a_sealed_file_of_the_run_taken_away_while_another_is_put_back(tmp_path, monkeypatch, where):
    """The limit that the page says of its check: the counts are numbers, not names."""
    root, key = make(tmp_path, True)
    p1 = root / 'demo.person' / 'p1'
    if where == 'in another place':
        sealed, older = an_older_file_taken_away_since(root, key)
        a_new_file(root)
        after_the_run = {'not_listed': 1}
    else:
        # the first sealed version of a file, older than the one that the list names
        sealed = p1 / ('_desc.yaml' + SUFFIX)
        older = sealed.read_bytes()
        write(p1 / '_desc.yaml', 'about: the made-up person p1, in a second version\n')
        assert pr.seal_repository(str(root), key, take_clear = True) == 1 and odd_counts(root, key) == {}
        a_file_again(root)
        after_the_run = {'other_bytes': 1}
    a = the_run_whose_list_cannot_be_put_in_place(monkeypatch, root, key)
    assert a['done'] == 1 and odd_counts(root, key) == after_the_run, (a, odd_counts(root, key))
    if where == 'in another place':
        (p1 / ('a-first.txt' + SUFFIX)).unlink()                         # no key: the file of the run taken away ...
    else:
        assert sealed.read_bytes() != older                              # (... or, in its own place, written over)
    sealed.write_bytes(older)                                            # ... and an older one put back
    assert odd_counts(root, key) == after_the_run                        # the numbers of right after the run


def test_the_kinds_are_counted_only_while_the_list_is_in_the_folder(tmp_path, monkeypatch):
    """The page: look first, while the list is still in the folder - without the list none of the kinds is counted."""
    root, key = make(tmp_path, True)
    a_new_file(root)
    a_file_again(root)
    a = the_run_whose_list_cannot_be_put_in_place(monkeypatch, root, key)
    assert a['done'] == 2 and odd_counts(root, key) == {'not_listed': 1, 'other_bytes': 1}, (a, odd_counts(root, key))
    (root / pr.LIST_FILE).replace(tmp_path / 'the-list-taken-out')
    c = counts(root, key)
    assert c.get('list') is None, c
    assert not [k for k in ('not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed') if k in c], c


# ----------------------------------------------------------------------------- the file that a stop was at

def test_the_file_that_a_stop_was_at_is_said_in_quotes(tmp_path, monkeypatch):
    """A file's name is the word of whoever writes the folder: in quotes it does not read as words of the sentence
    that carries it - here a name that tries to say a count and a sentence of the engine."""
    root, key = make(tmp_path, True)
    name = CHOSEN
    write(root / 'demo.person' / 'p1' / name, 'written in clear by somebody\n')
    fired = seals_until(monkeypatch, name, ValueError('made up: not a file error'))
    with pytest.raises(pr.Stopped) as x:
        pr.seal_repository(str(root), key, take_clear = True)
    monkeypatch.undo()
    place = 'demo.person/p1/' + name
    assert fired == [1] and x.value.at == place, (fired, x.value.at)
    assert str(x.value) == 'ValueError: made up: not a file error; the file it was at: %r' % place
    assert str(x.value).endswith("(y'") and "at: 'demo.person/p1/x), after" in str(x.value)


def test_a_file_whose_name_is_no_utf8_stops_a_sealing_and_its_name_is_said_escaped(tmp_path):
    """Nothing stood in for anything here: a place that cannot be written as UTF-8 cannot be sealed for, and the
    sealing stops at that file with what is no file error. Its name is said escaped, so the sentence can be written."""
    root, key = make(tmp_path, False)
    p1 = root / 'demo.person' / 'p1'
    odd = str(p1 / 'x-\udc80.txt') if sys.platform == 'win32' else os.fsdecode(os.fsencode(str(p1)) + b'/x-\xff.txt')
    try:
        with open(odd, 'wb') as f:
            f.write(b'in clear\n')
    except (OSError, UnicodeError) as e:
        pytest.skip('this system takes no file name that is no UTF-8 (%s)' % type(e).__name__)
    with pytest.raises(pr.Stopped) as x:
        pr.seal_repository(str(root), key)
    assert isinstance(x.value.cause, UnicodeEncodeError), ascii(x.value.cause)
    text = str(x.value)
    assert text.encode('utf-8')                                          # (it can be written out: the odd half is escaped)
    assert x.value.at.startswith('demo.person/p1/x-') and text.endswith('; the file it was at: %r' % x.value.at), ascii(text)
    os.remove(odd)                                                       # (not left for whatever empties the folder)


def test_a_line_break_in_a_file_name_does_not_break_the_text_of_a_stop(tmp_path, monkeypatch):
    """Where a file's name may hold a line break (not on Windows), the text of a stop stays one line: the name is
    said in quotes, as Python writes a text - its line break as two letters."""
    root, key = make(tmp_path, True)
    name = 'x\ncMeta info: everything is sealed'
    try:
        write(root / 'demo.person' / 'p1' / name, 'written in clear by somebody\n')
    except OSError as e:
        pytest.skip('this system takes no line break in a file name (%s)' % type(e).__name__)
    fired = seals_until(monkeypatch, name, ValueError('made up: not a file error'))
    with pytest.raises(pr.Stopped) as x:
        pr.seal_repository(str(root), key, take_clear = True)
    monkeypatch.undo()
    assert fired == [1] and x.value.at == 'demo.person/p1/' + name, (fired, x.value.at)
    text = str(x.value)
    assert '\n' not in text and text.endswith("; the file it was at: 'demo.person/p1/x\\ncMeta info: everything is sealed'"), ascii(text)


CHOSEN = 'x), after it sealed 7 file(s). What it sealed is named in the sealed list of the repository. (y'


@pytest.mark.parametrize('name', ['_desc.yaml', CHOSEN], ids = ['a plain name', 'a name that somebody chose'])
def test_a_refusal_that_a_stop_carries_says_its_file_in_quotes_and_the_stop_adds_nothing(tmp_path, monkeypatch, name):
    """A clear file that changes between the look and its turn: the refusal says that file itself - its whole path,
    in quotes, as a file error says one -, and the stop does not say the file a second time."""
    root, key = make(tmp_path, False)
    victim = root / 'demo.person' / 'p1' / name
    if name != '_desc.yaml':
        write(victim, 'written in clear by somebody\n')
        assert pr.seal_repository(str(root), key) == 1
    sealed = pathlib.Path(str(victim) + SUFFIX)
    fired = refuses(monkeypatch, 'remove', sealed)
    assert stopped(lambda: pr.unseal_repository(str(root), key))['stopped'] and fired == [1]
    monkeypatch.undo()
    real, looks = pr._same_bytes, []

    def same_bytes(path, data):
        # (the clear file IS its sealed file when the call looks - and somebody writes it right after that look)
        same = real(path, data)
        looks.append(same)
        if len(looks) == 1:
            victim.write_bytes(b'about: something else\n')
        return same

    monkeypatch.setattr(pr, '_same_bytes', same_bytes)
    with pytest.raises(pr.Stopped) as x:
        pr.unseal_repository(str(root), key)
    monkeypatch.undo()
    assert looks == [True, False] and x.value.at == 'demo.person/p1/' + name, (looks, x.value.at)
    assert str(x.value) == 'Refused: %r changed while the command ran: its sealed file is not removed' % str(victim), str(x.value)
    assert sealed.is_file() and victim.read_bytes() == b'about: something else\n'


def test_a_whole_meta_that_does_not_open_back_to_the_same_bytes_is_left_as_it_was(tmp_path, monkeypatch):
    """The first turn of a sealing checks the sealed whole of a meta like any sealed file, before it puts it in
    place: the refusal says the place of that sealed whole, in quotes, and the meta is left whole in clear."""
    root, key = make(tmp_path, True)
    a_new_artifact(root)
    P, fired = pr.P(), []
    real = P.unseal

    def unseal(blob, key, place = None, **k):
        data = real(blob, key, place = place, **k)
        if str(place).endswith('demo.person/p3/' + pr.META_SEALED):
            fired.append(1)
            return data + b'?'
        return data

    monkeypatch.setattr(P, 'unseal', unseal)
    with pytest.raises(pr.Stopped) as x:
        pr.seal_repository(str(root), key, take_clear = True)
    monkeypatch.undo()
    assert fired == [1] and isinstance(x.value.cause, pr.Refused) and x.value.done == 0, (fired, x.value.cause, x.value.done)
    assert x.value.at == 'demo.person/p3/_cmeta.yaml'
    assert str(x.value) == "Refused: 'demo.person/p3/%s' did not open back to the same bytes: this meta is left as it was" % pr.META_SEALED
    p3 = root / 'demo.person' / 'p3'
    assert b'name: Made Up p3' in (p3 / '_cmeta.yaml').read_bytes() and not (p3 / (pr.META_SEALED + SUFFIX)).exists()
    assert left_behind(root) == []


def test_a_file_error_that_carries_no_file_name_is_said_with_the_file_that_the_call_was_at(tmp_path, monkeypatch):
    """A file error says its file itself when it carries one. One that does not - a disk that is full says so
    without a name - is said with the file that the call was at, like any other stop."""
    root, key = make(tmp_path, True)
    two_wait(root)
    fired = seals_until(monkeypatch, 'b-second.txt', OSError(28, 'made up: no space left on the device'))
    with pytest.raises(pr.Stopped) as x:
        pr.seal_repository(str(root), key, take_clear = True)
    monkeypatch.undo()
    assert fired == [1] and x.value.done == 1 and x.value.cause.filename is None, (fired, x.value.done)
    assert str(x.value) == "OSError: [Errno 28] made up: no space left on the device; the file it was at: 'demo.person/p1/b-second.txt'"


def test_a_stop_at_the_whole_meta_of_a_new_artifact_says_the_meta_that_the_sealing_was_at(tmp_path, monkeypatch):
    """The first of the three turns of a sealing: the metas that wait whole in clear."""
    root, key = make(tmp_path, True)
    a_new_artifact(root)
    fired = seals_until(monkeypatch, 'demo.person/p3/' + pr.META_SEALED, ValueError('made up: not a file error'))
    with pytest.raises(pr.Stopped) as x:
        pr.seal_repository(str(root), key, take_clear = True)
    monkeypatch.undo()
    assert fired == [1] and x.value.done == 0 and x.value.at == 'demo.person/p3/_cmeta.yaml', (fired, x.value.done, x.value.at)
    assert str(x.value) == "ValueError: made up: not a file error; the file it was at: 'demo.person/p3/_cmeta.yaml'"


# ----------------------------------------------------------------------------- a writing back: two more

def test_a_writing_back_that_found_a_file_and_cannot_write_its_list_counts_what_it_wrote_itself(tmp_path, monkeypatch):
    root, key = make(tmp_path, True)
    note = root / 'demo.person' / 'p1' / 'A-note.txt'                    # (its name sorts before the meta: the first sealed file)
    write(note, 'a note whose name sorts before the meta\n')
    assert pr.seal_repository(str(root), key, take_clear = True) == 1
    fired = refuses(monkeypatch, 'remove', pathlib.Path(str(note) + SUFFIX))
    a = stopped(lambda: pr.unseal_repository(str(root), key))
    monkeypatch.undo()
    assert fired == [1] and a['stopped'] and a['done'] == 1 and a['found'] == 0, a

    fired = refuses(monkeypatch, 'replace', root / pr.LIST_FILE)         # (a reader has the list open at the end)
    b = stopped(lambda: pr.unseal_repository(str(root), key))
    monkeypatch.undo()
    assert fired and b['stopped'] and b['listed'] is False, (fired, b)
    assert b['found'] == 1 and b['done'] == 4, b                         # (found: the note; written by this call: two metas, two files)
    assert not [n for n in names_of(root) if n.endswith(SUFFIX) and not n.startswith('_cmr.')], names_of(root)


def test_a_writing_back_takes_the_files_of_a_folder_before_its_folders_at_every_depth(tmp_path, monkeypatch):
    root, key = make(tmp_path, False)
    write(root / 'README.md', 'the repository itself\n')
    write(root / 'demo.person' / 'p1' / 'z-last.txt', 'a file of the artifact\n')
    write(root / 'demo.person' / 'p1' / 'ck' / '20260101' / 'a.yaml', 'x: 1\n')
    assert pr.seal_repository(str(root), key) == 3
    handed = lists_the_other_way_round(monkeypatch)
    P, calls = pr.P(), []
    real = P.unseal

    def unseal(blob, key, place = None, **k):
        calls.append(place)
        return real(blob, key, place = place, **k)

    monkeypatch.setattr(P, 'unseal', unseal)
    assert pr.unseal_repository(str(root), key) == 7
    monkeypatch.undo()
    assert ('demo.person', ['p2', 'p1']) in handed, handed               # (the stand-in fired)
    order = ['README.md', 'demo.person/p1/' + pr.META_SEALED, 'demo.person/p1/_desc.yaml', 'demo.person/p1/z-last.txt',
             'demo.person/p1/ck/20260101/a.yaml', 'demo.person/p2/' + pr.META_SEALED, 'demo.person/p2/_desc.yaml']
    assert calls == order + order, calls                                 # (the look before anything is written, then the writing back)


# ----------------------------------------------------------------- what the numbers of the page's check do not count

def test_what_waits_in_clear_is_taken_with_the_list_that_is_made_anew(tmp_path, monkeypatch):
    """The numbers of the page's check are about sealed files alone. What somebody without a key puts into the
    folder in clear after the stop - a file, an artifact with a clear meta alone, a tag in the clear part of a known
    meta - does not move them; `status` counts each as it does everywhere, and the list that is made anew on the
    holder's word takes what is there - a clear file is sealed, the clear part of a meta is vouched for as it is -,
    as every `--take_clear` does: the page says to look at them too."""
    root, key = make(tmp_path, True)
    p2 = root / 'demo.person' / 'p2'
    a_new_file(root)
    a = the_run_whose_list_cannot_be_put_in_place(monkeypatch, root, key)
    assert a['done'] == 1 and odd_counts(root, key) == {'not_listed': 1}, (a, odd_counts(root, key))
    # no key is needed for any of this
    write(p2 / 'planted.txt', 'put there by somebody without a key\n')
    write(root / 'demo.person' / 'p9' / '_cmeta.yaml', 'artifact: p9,a1b2c3d4e5f60099\ncategory: demo.person,3d4e5f6071829304\ntags:\n- planted\n')
    a_clear_part_alone(root)
    c = odd_counts(root, key)
    assert c.get('not_listed', 0) + c.get('other_bytes', 0) == a['done'], c                    # (the number of the check: as it was)
    assert c == {'not_listed': 1, 'waiting': 1, 'meta_not_vouched': 1, 'meta_changed': 1}, c
    # the page's way: the list out of the folder, and the sealing on the holder's word
    (root / pr.LIST_FILE).replace(tmp_path / 'the-list-taken-out')
    b = stopped(lambda: pr.seal_repository(str(root), key))
    assert 'Refused' in b['raised'] and 'take_clear' in b['raised'], b
    n = pr.seal_repository(str(root), key, take_clear = True, anew = True)
    L = the_list(root, key)
    assert n == 1 and 'demo.person/p2/planted.txt' in L['files'] and 'a1b2c3d4e5f60099' in L['artifacts'], (n, L)
    assert 'demo.person/p1/a-first.txt' in L['files'] and odd_counts(root, key) == {}, (L, odd_counts(root, key))
    assert b'planted' in (p2 / '_cmeta.yaml').read_bytes()               # (the clear part of a known meta: vouched for as it is then)


# ----------------------------------------------------------------- a refusal of the sealing code itself

def test_a_refusal_of_the_sealing_code_itself_is_said_with_the_file_that_the_call_was_at(tmp_path, monkeypatch):
    """The sealing code has refusals of its own - "a wrong key, or the file was changed", for one - in a class of its
    own, and they name no file: a stop says them with the file that the call was at. Nothing stands in for the
    sealing code here: a real sealed file is cut by seven bytes between the look of a writing back and its turn."""
    root, key = make(tmp_path, False)
    victim = root / 'demo.person' / 'p2' / ('_desc.yaml' + SUFFIX)       # (the last file of the writing back)
    P, calls = pr.P(), []
    real = P.unseal

    def unseal(blob, key, place = None, **k):
        data = real(blob, key, place = place, **k)
        calls.append(place)
        if len(calls) == 4:                                              # (the look has opened all four: the file is cut now)
            victim.write_bytes(victim.read_bytes()[:-7])
        return data

    monkeypatch.setattr(P, 'unseal', unseal)
    with pytest.raises(pr.Stopped) as x:
        pr.unseal_repository(str(root), key)
    monkeypatch.undo()
    cause = x.value.cause
    assert len(calls) == 4 + 3 and type(cause) is P.Refused and not isinstance(cause, pr.Refused), (calls, type(cause))
    assert x.value.done == 3 and x.value.at == 'demo.person/p2/_desc.yaml', (x.value.done, x.value.at)
    assert str(x.value) == "Refused: %s; the file it was at: 'demo.person/p2/_desc.yaml'" % cause, str(x.value)
