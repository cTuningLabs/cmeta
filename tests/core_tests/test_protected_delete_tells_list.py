"""
A sealed-only protected repository: A DELETE TELLS THE SEALED LIST, and an artifact that takes a folder takes what the
list still held under it.

- A holder's delete (the base category's delete_ around protected.delete_turn) takes the lines of the artifact out
  of the list - of its files, and of its meta -, the list first, as a write does it: what somebody kept of the
  artifact and puts back is named by nothing, also inside another artifact that took the name since. A delete that
  is killed half-way is settled by what lies in the folder; one that cannot go by the list deletes nothing.
- A folder that goes WITHOUT the engine (removed by hand here) tells the list nothing. An artifact that then takes
  the name - moved or copied there, written anew, sealed there on the holder's word - takes the folder in the list:
  the lines of files that do not lie there as the list names them, and the lines of other UIDs that name a meta of
  the folder under either name of a meta.
- A folder that an artifact left by a move keeps no line.
- What status and a reader must still count beside these: what somebody without the key put into the folder, and a
  line of before that vouches for nothing which no holder wrote.

Made-up people, made-up keys; a stand-in says that it fired; no key is part of an assertion.

    python -m pytest test_protected_delete_tells_list.py -q -p no:cacheprovider
"""

import importlib.util
import json
import os
import pathlib
import re
import shutil
import threading

import pytest

from cmeta import protected as pr


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


W = _load('protected_writers_look_helpers_d', 'test_protected_several_writers_look.py')

write, raised, from_file, SUFFIX = W.write, W.raised, W.from_file, W.SUFFIX
P1, P2, P3 = W.P1, 'a1b2c3d4e5f60001', 'a1b2c3d4e5f600b3'
LOW, HIGH = '0000000000000001', 'ffffffffffffffff'
PERSONS = 'demo.person'
WORDS = ('waiting', 'meta_waiting', 'not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed')
NOT_SETTLED = 'was cut and is not settled'


@pytest.fixture(scope = 'module', autouse = True)
def libsodium():
    if not pr.sodium_ok():
        pytest.skip('no libsodium on this Python')


@pytest.fixture(autouse = True)
def nothing_kept():
    pr.forget()
    pr.set_keys(None)
    pr._lists.clear()
    pr._unread.clear()
    yield
    pr.set_keys(None)
    pr._unread.clear()


def made(box, strict = True, base = 0):
    uid = os.urandom(8).hex()
    root = box / 'r-unit'
    write(root / '_cmr.yaml', 'artifact: r-unit,%s\ncategory: repo,f4f792ab40c7498f\nprotected:\n  key_file: _cmr.protected.fpk\n%s'
          % (uid, '  sealed_only: yes\n' if strict else ''))
    for n, alias in enumerate(('p1', 'p2')):
        write(root / PERSONS / alias / '_cmeta.yaml',
              'artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up %s\n' % (alias, uid_of(base, n), alias))
        write(root / PERSONS / alias / '_desc.yaml', 'about: the made-up person %s\n' % alias)
    key = pr.P().new_key()
    assert pr.seal_repository(str(root), key, anew = True) == 4
    return root, key, pr._row_at(str(root))


def uid_of(base, n):
    return '%016x' % (0xa1b2c3d4e5f60000 + base + n)


def meta_of(alias, uid, more = ''):
    return ('artifact: %s,%s\ncategory: demo.person,3d4e5f6071829304\nname: Made Up %s\n%s' % (alias, uid, alias, more)).encode('utf-8')


def one(tmp_path, monkeypatch):
    root, key, row = made(tmp_path)
    W.as_a_home(monkeypatch, row)
    pr.set_keys({row['uid']: key})
    return root, key, row


def two(tmp_path, monkeypatch, strict_a = True, base_a = 0):
    ra, ka, rowa = made(tmp_path / 'a', strict = strict_a, base = base_a)
    rb, kb, rowb = made(tmp_path / 'b', base = 16)
    W.as_a_home(monkeypatch, rowa, rowb)
    pr.set_keys({rowa['uid']: ka, rowb['uid']: kb})
    return (ra, ka, rowa), (rb, kb, rowb)


def lines_that_name(L, place):
    return sorted(u for u, a in L['artifacts'].items() if isinstance(a, dict) and a.get('meta') == place)


def under(L, folder):
    """What the list holds under an artifact folder: (the places of files, the UIDs whose line names a meta there,
    the places and UIDs that it keeps there as lines of before)."""
    pre = folder + '/'
    was = pr._was(L)
    return (sorted(p for p in L['files'] if p.startswith(pre)),
            sorted(u for u, a in L['artifacts'].items() if isinstance(a, dict) and str(a.get('meta') or '').startswith(pre)),
            sorted([p for p in was[0] if p.startswith(pre)] + [u for u, a in was[1].items() if isinstance(a, dict) and str(a.get('meta') or '').startswith(pre)]))


def status_of(root, key):
    pr.forget()
    pr._meta_seen.clear()
    return pr.status(str(root), key)


def counted(root, key):
    """What status says is not vouched for, waits or is gone: {word: the places}."""
    st = status_of(root, key)
    return {w: sorted(st[w]) for w in WORDS if st.get(w)}


def left_out(row, uid, folder):
    """What a reader is told (the index, a find): True - the artifact is left out."""
    pr.forget()
    pr._meta_seen.clear()
    return pr.unlisted({'repo_uid': row['uid'], 'artifact_uid': uid}, str(folder))


def reads(row, key, path):
    """The text of a sealed file as a holder's call reads it - or how the read was refused."""
    pr.forget()
    got = []
    said = raised(lambda: got.append(pr._opened(row, str(path), key)))
    return got[0].decode('utf-8') if got else said[:90]


def there(path):
    """Whether the name is there for a call that holds the key (as a reader asks)."""
    pr.forget()
    return pr.isfile(str(path))


def delete(folder):
    """As the command does it: the turn of the delete, and the folder inside it. -> why not (None: deleted)."""
    with pr.delete_turn(str(folder)) as why:
        if why is None:
            shutil.rmtree(str(folder))
    return why


def arrive(src, dst, copy = False):
    """As the command does it: the look, the turns, the folder, moved()."""
    looked = pr.move_refused(str(src), str(dst))
    said = 'not tried'
    with pr.move_turns(str(src), str(dst)) as why:
        if looked is None and why is None:
            if copy:
                shutil.copytree(str(src), str(dst))
            else:
                os.rename(str(src), str(dst))
            said = raised(lambda: pr.moved(str(src), str(dst), copy = copy))
    return [looked, why, said or 'nothing']


def with_a_file_of_its_own(row, key, folder):
    """The artifact gets a sealed file that no other artifact has; -> a copy of its folder, as somebody keeps it."""
    assert raised(lambda: pr.write_sealed(row, key, str(folder / 'extra.txt'), b'a file of the artifact that goes later\n')) == ''
    kept = folder.parent.parent.parent / ('kept-' + folder.name)
    shutil.copytree(str(folder), str(kept))
    return kept


###########################################################################################################
# a holder's delete

def test_a_holders_delete_takes_the_lines_of_the_artifact_out_of_the_list_and_nothing_else(tmp_path, monkeypatch):
    """The artifact p2 has three sealed files and its line. A holder deletes it: the list holds nothing under its
    folder - no line of a file, no line of its meta, nothing of before -, every other line is as it was, and status
    counts nothing (no place is `gone`). Somebody who writes the folder and kept the artifact puts it back, byte
    for byte: it is left out, none of its files is there for a reader, and status counts every one of them."""
    root, key, row = one(tmp_path, monkeypatch)
    p2 = root / PERSONS / 'p2'
    kept = with_a_file_of_its_own(row, key, p2)
    before = from_file(row, key)
    had = under(before, PERSONS + '/p2')
    why = delete(p2)
    after = from_file(row, key)
    others = lambda L: ({p: h for p, h in L['files'].items() if not p.startswith(PERSONS + '/p2/')}, {u: a for u, a in L['artifacts'].items() if u != P2})
    rec = {'the list held, before': had, 'the delete said': why, 'the folder is there': p2.exists(), 'the list holds, after': under(after, PERSONS + '/p2'),
           'every other line is as it was': others(after) == others(before), 'under way': bool(after.get('was')), 'counted': counted(root, key)}
    shutil.copytree(str(kept), str(p2))
    rec.update({'put back: left out': left_out(row, P2, p2), 'put back: there for a reader': {n: there(p2 / n) for n in ('_desc.yaml', 'extra.txt')},
                'put back: read': {n: reads(row, key, p2 / n)[:15] for n in ('_desc.yaml', 'extra.txt')}, 'put back: counted': counted(root, key)})
    assert len(had[0]) == 3 and had[1] == [P2] and had[2] == [], rec
    assert why is None and not rec['the folder is there'], rec
    assert rec['the list holds, after'] == ([], [], []) and rec['every other line is as it was'] and not rec['under way'], rec
    assert rec['counted'] == {}, rec
    assert rec['put back: left out'] is True and not any(rec['put back: there for a reader'].values()), rec
    assert all(v.startswith('PermissionError') for v in rec['put back: read'].values()), rec
    assert len(rec['put back: counted'].get('not_listed', [])) == 3 and rec['put back: counted'].get('meta_not_vouched') == [PERSONS + '/p2/_cmeta.yaml'], rec
    assert 'gone' not in rec['put back: counted'], rec


def test_a_holders_delete_takes_the_line_of_a_meta_under_either_name_of_a_meta(tmp_path, monkeypatch):
    """A meta is `_cmeta.yaml` or `_cmeta.json`: the line of an artifact whose meta is the second goes with a
    holder's delete as the line of one whose meta is the first."""
    root, key, row = one(tmp_path, monkeypatch)
    p4, other = root / PERSONS / 'p4', 'a1b2c3d4e5f600d4'
    whole = json.dumps({'artifact': 'p4,' + other, 'category': 'demo.person,3d4e5f6071829304', 'name': 'Made Up p4'}).encode('utf-8')
    assert raised(lambda: pr.write_meta(row, key, str(p4 / '_cmeta.json'), whole)) == ''
    had = under(from_file(row, key), PERSONS + '/p4')
    why = delete(p4)
    after = from_file(row, key)
    rec = {'the list held, before': had, 'the delete said': why, 'the list holds, after': under(after, PERSONS + '/p4'),
           'the UID has a line': other in after['artifacts'], 'under way': bool(after.get('was')), 'counted': counted(root, key)}
    assert had == ([PERSONS + '/p4/' + pr.META_SEALED], [other], []) and why is None, rec
    assert rec['the list holds, after'] == ([], [], []) and not rec['the UID has a line'] and not rec['under way'] and rec['counted'] == {}, rec


WENT = ['a holder deleted it', 'its folder was removed by hand']
TAKES = ['another artifact is moved to its name', 'a new artifact is written to its name',
         'a clear artifact that waits at its name is sealed on the word of the holder']


@pytest.mark.parametrize('how', TAKES)
@pytest.mark.parametrize('went', WENT)
def test_a_file_of_an_artifact_that_is_no_more_is_no_file_of_the_artifact_that_took_its_name(tmp_path, monkeypatch, went, how):
    """The artifact that goes had a file that the one which takes its name does not have. Somebody who writes the
    folder kept that sealed file and puts it back - into ANOTHER artifact now. Whether a holder deleted the first
    one or its folder went without the engine: once the name is taken the list names no place of the first one
    that is not there, the file is not read, and status counts it."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p2 = root / PERSONS / 'p1', root / PERSONS / 'p2'
    kept = with_a_file_of_its_own(row, key, p2)
    if went == WENT[0]:
        assert delete(p2) is None
    else:
        shutil.rmtree(str(p2))
    left = under(from_file(row, key), PERSONS + '/p2')
    if how == TAKES[0]:
        said, back, final = arrive(p1, p2), ['extra.txt'], P1
    elif how == TAKES[1]:
        said, back, final = raised(lambda: pr.write_meta(row, key, str(p2 / '_cmeta.yaml'), meta_of('p2', LOW))) or 'nothing', ['extra.txt', '_desc.yaml'], LOW
    else:
        write(p2 / '_cmeta.yaml', meta_of('p2', LOW).decode('utf-8'))
        write(p2 / 'note.txt', 'written in clear by a program\n')
        said, back, final = raised(lambda: pr.seal_repository(str(root), key, take_clear = True)) or 'nothing', ['extra.txt', '_desc.yaml'], LOW
    L = from_file(row, key)
    still = sorted(pl for pl in L['files'] if pl.startswith(PERSONS + '/p2/') and not os.path.isfile(os.path.join(str(root), *pl.split('/')) + SUFFIX))
    rec = {'went': went, 'how': how, 'the list held under the name when it was taken': left, 'it said': said,
           'the places of the first one that the list still names': still, 'the lines that name a meta of the folder': under(L, PERSONS + '/p2')[1],
           'counted before the files are back': counted(root, key), 'left out (the one that took the name)': left_out(row, final, p2)}
    for n in back:
        shutil.copyfile(str(kept / (n + SUFFIX)), str(p2 / (n + SUFFIX)))
    rec.update({'put back': back, 'there for a reader': {n: there(p2 / n) for n in back}, 'read then': {n: reads(row, key, p2 / n)[:15] for n in back},
                'counted when the files are back': counted(root, key)})
    assert (left == ([], [], [])) == (went == WENT[0]), rec             # (the state: a holder's delete left nothing; a removal by hand, every line)
    assert said in ([None, None, 'nothing'], 'nothing'), rec
    assert still == [] and rec['the lines that name a meta of the folder'] == [final], rec
    assert rec['counted before the files are back'] == {} and rec['left out (the one that took the name)'] is False, rec
    assert not any(rec['there for a reader'].values()) and all(v.startswith('PermissionError') for v in rec['read then'].values()), rec
    assert rec['counted when the files are back'] == {'not_listed': sorted('%s/p2/%s' % (PERSONS, n) for n in back)}, rec


@pytest.mark.parametrize('how', TAKES[:2])
def test_the_line_of_a_meta_under_the_other_name_of_a_meta_goes_when_the_name_is_taken(tmp_path, monkeypatch, how):
    """A meta is `_cmeta.yaml` or `_cmeta.json`. The artifact whose folder went without the engine had the one, the
    artifact that takes its name has the other: the line that was left names a meta of this FOLDER under another
    file name. It goes when the name is taken; the clear meta of the first one, put in the place of the one that
    took the name, is vouched for by nothing."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p4, other = root / PERSONS / 'p1', root / PERSONS / 'p4', 'a1b2c3d4e5f600d4'
    whole = json.dumps({'artifact': 'p4,' + other, 'category': 'demo.person,3d4e5f6071829304', 'name': 'Made Up p4'}).encode('utf-8')
    assert raised(lambda: pr.write_meta(row, key, str(p4 / '_cmeta.json'), whole)) == ''
    kept = (p4 / '_cmeta.json').read_bytes()
    vouched_before = left_out(row, other, p4) is False
    shutil.rmtree(str(p4))
    if how == TAKES[0]:
        said = arrive(p1, p4)
    else:
        said = raised(lambda: pr.write_meta(row, key, str(p4 / '_cmeta.yaml'), meta_of('p4', LOW))) or 'nothing'
    L = from_file(row, key)
    names = under(L, PERSONS + '/p4')[1]
    os.remove(str(p4 / '_cmeta.yaml'))
    (p4 / '_cmeta.json').write_bytes(kept)
    c = counted(root, key)
    rec = {'how': how, 'the first one was vouched for': vouched_before, 'it said': said, 'the UIDs whose line names a meta of the folder': names,
           'the clear meta of the first one in the place of the other: left out': left_out(row, other, p4), 'counted': c}
    assert vouched_before and said in ([None, None, 'nothing'], 'nothing'), rec
    assert names == [P1 if how == TAKES[0] else LOW], rec
    assert rec['the clear meta of the first one in the place of the other: left out'] is True and (c.get('meta_not_vouched') or c.get('meta_changed')), rec


KILLED = {'before anything of the folder is gone': [], 'when one file of the folder is gone': ['_desc.yaml' + SUFFIX], 'when the folder is gone': None}


@pytest.mark.parametrize('when', list(KILLED))
def test_a_delete_that_is_killed_is_settled_by_what_lies_in_the_folder(tmp_path, monkeypatch, when):
    """The list first: the delete writes the list without the lines of the artifact and keeps them as lines of
    before. The process is killed before it writes the list again. Meanwhile the list says that a write is under
    way, status counts nothing else, and a reader is told that the files of the artifact are not there. The next
    writer of the repository settles it by what lies in the folder: a file that is there has its line again, a
    file that is gone has none - and the artifact has its line again where its meta still lies there."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p2 = root / PERSONS / 'p1', root / PERSONS / 'p2'
    with_a_file_of_its_own(row, key, p2)
    before = from_file(row, key)
    gone = KILLED[when]

    def killed():
        with pr.delete_turn(str(p2)) as why:
            assert why is None
            if gone is None:
                shutil.rmtree(str(p2))
            else:
                for n in gone:
                    os.remove(str(p2 / n))
                raise W.Cut()

    with monkeypatch.context() as m:
        seen = W.cut_at_the_second_write_of_the_list(m)
        said = raised(killed)
    pr._lists.clear()
    meanwhile = from_file(row, key)
    st = status_of(root, key)
    rec = {'when': when, 'it said': said[:10], 'writes of the list by it': len(seen), 'the list holds under the folder, meanwhile': under(meanwhile, PERSONS + '/p2'),
           'status says under way': (st.get('list') or {}).get('under_way'), 'counted meanwhile': {w: sorted(st[w]) for w in WORDS if st.get(w)},
           'there for a reader meanwhile': there(p2 / 'extra.txt'), 'left out meanwhile': left_out(row, P2, p2) if p2.exists() else 'no folder'}
    settled = raised(lambda: pr.write_sealed(row, key, str(p1 / 'other.txt'), b'another file\n'))
    after = from_file(row, key)
    lost = set() if gone == [] else {'%s/p2/%s' % (PERSONS, n[:-len(SUFFIX)]) for n in gone} if gone else {p for p in before['files'] if p.startswith(PERSONS + '/p2/')}
    want_files = {p: h for p, h in before['files'].items() if p not in lost}
    rec.update({'the next writer said': settled or 'nothing', 'under way after it': bool(after.get('was')),
                'the lines of files are those of before, but for what is gone': {p: h for p, h in after['files'].items() if p != PERSONS + '/p1/other.txt'} == want_files,
                'the artifact has its line of before': after['artifacts'].get(P2) == before['artifacts'].get(P2), 'the artifact has a line': P2 in after['artifacts'],
                'counted after it': counted(root, key), 'read after it': reads(row, key, p2 / 'extra.txt')[:15] if p2.exists() else 'no folder'})
    assert said.startswith('Cut') and len(seen) == 2, rec
    assert rec['the list holds under the folder, meanwhile'][:2] == ([], []) and len(rec['the list holds under the folder, meanwhile'][2]) == 4, rec
    assert rec['status says under way'] == 4 and rec['counted meanwhile'] == {} and rec['there for a reader meanwhile'] is False, rec
    assert rec['left out meanwhile'] in (False, 'no folder'), rec
    assert settled == '' and not rec['under way after it'] and rec['the lines of files are those of before, but for what is gone'], rec
    assert rec['counted after it'] == {}, rec
    if gone is None:
        assert not rec['the artifact has a line'], rec
    else:
        assert rec['the artifact has its line of before'] and rec['read after it'].startswith('a file of the'), rec


def test_a_delete_waits_for_its_turn_and_deletes_nothing_where_it_does_not_get_it_in_time(tmp_path, monkeypatch):
    """A delete is one writer among the others: while another writer of the repository has the turn, the delete
    waits - and where it does not get the turn in time it says so, and nothing is deleted. A moment later the same
    delete goes on."""
    root, key, row = one(tmp_path, monkeypatch)
    p2 = root / PERSONS / 'p2'
    list_file = root / pr.LIST_FILE
    files_before, list_before = W.whole(p2), list_file.read_bytes()
    monkeypatch.setattr(W.files, 'lock_timeout', lambda: 0.4)
    has_it, let_go = threading.Event(), threading.Event()

    def another_writer():
        with pr.turn(str(root)):
            has_it.set()
            let_go.wait(30)

    t = threading.Thread(target = another_writer)
    t.start()
    try:
        assert has_it.wait(10)
        why = delete(p2)
    finally:
        let_go.set()
        t.join()
    rec = {'the delete said': str(why)[:200], 'the folder is there': p2.is_dir(), 'every file of the folder is the one of before': W.whole(p2) == files_before,
           'the file of the list is the one of before': list_file.read_bytes() == list_before}
    again = delete(p2)
    after = from_file(row, key)
    rec.update({'a moment later it said': again, 'the folder is there then': p2.exists(), 'the list holds under the folder then': under(after, PERSONS + '/p2')})
    assert why and 'nothing of this write was done' in why, rec
    assert rec['the folder is there'] and rec['every file of the folder is the one of before'] and rec['the file of the list is the one of before'], rec
    assert again is None and not rec['the folder is there then'] and rec['the list holds under the folder then'] == ([], [], []), rec


REFUSED = ['the list cannot be read at this moment', 'an earlier write of its meta was cut and is not settled',
           'the folder says by now that the repository is not sealed-only']


@pytest.mark.parametrize('what', REFUSED)
def test_a_delete_that_cannot_go_by_the_list_deletes_nothing(tmp_path, monkeypatch, what):
    """Before anything is deleted the delete has its turn and looks at the list. Where the list cannot be gone by
    at this moment, the delete says why, the folder is as it was, and the list's file is the one of before."""
    root, key, row = one(tmp_path, monkeypatch)
    p2 = root / PERSONS / 'p2'
    meta = p2 / '_cmeta.yaml'
    list_file = root / pr.LIST_FILE
    fired = [1]
    if what == REFUSED[1]:
        with monkeypatch.context() as m:
            W.cut_at_the_second_write_of_the_list(m)
            assert raised(lambda: pr.write_meta(row, key, str(meta), meta_of('p2', P2, 'tags:\n- new-tag\n'))).startswith('Cut')
        written = meta.read_bytes()
        os.remove(str(meta))
        meta.mkdir()                                        # (what lies in the place of the meta cannot be read: nothing settles its write)
    elif what == REFUSED[2]:
        text = (root / '_cmr.yaml').read_text(encoding = 'utf-8')
        (root / '_cmr.yaml').write_text(text.replace('  sealed_only: yes\n', ''), encoding = 'utf-8')
    pr._lists.clear()
    files_before, list_before = W.whole(p2), list_file.read_bytes()
    with monkeypatch.context() as m:
        if what == REFUSED[0]:
            fired = W.cannot_be_read(m, list_file)
        why = delete(p2)                                    # (the call goes by its look of before: the folder is looked at again inside the turn)
    rec = {'what': what, 'the delete said': str(why)[:300], 'the stand-in fired': len(fired), 'the folder is there': p2.is_dir(),
           'every file of the folder is the one of before': W.whole(p2) == files_before,
           'the file of the list is the one of before': list_file.read_bytes() == list_before}
    assert why and fired, rec
    assert {REFUSED[0]: W.UNREAD, REFUSED[1]: NOT_SETTLED, REFUSED[2]: 'is not the sealed-only repository that it was'}[what] in why, rec
    assert rec['the folder is there'] and rec['every file of the folder is the one of before'] and rec['the file of the list is the one of before'], rec
    if what == REFUSED[1]:
        # ... and once what lies there can be read again, the same delete goes on
        meta.rmdir()
        meta.write_bytes(written)
        again = delete(p2)
        after = from_file(row, key)
        assert again is None and not p2.exists() and under(after, PERSONS + '/p2') == ([], [], []) and not after.get('was'), (again, under(after, PERSONS + '/p2'))


@pytest.mark.parametrize('who', ['a repository that keeps no list', 'a call that does not hold the key', 'a folder outside every protected repository',
                                 'an artifact that the list names nothing of'])
def test_a_delete_asks_nothing_and_writes_no_list_where_there_is_nothing_to_tell(tmp_path, monkeypatch, who):
    """Only a holder's delete in a sealed-only repository tells a list. Everywhere else the delete goes on as it
    always did: nothing is asked, no turn is taken, and no list is written."""
    strict = who != 'a repository that keeps no list'
    root, key, row = made(tmp_path, strict = strict)
    W.as_a_home(monkeypatch, row)
    pr.set_keys(None if who == 'a call that does not hold the key' else {row['uid']: key})
    folder = root / PERSONS / 'p2'
    if who.startswith('a folder outside'):
        folder = tmp_path / 'elsewhere' / PERSONS / 'p9'
        write(folder / '_cmeta.yaml', meta_of('p9', LOW))
    elif who.startswith('an artifact that the list'):
        folder = root / PERSONS / 'p9'
        write(folder / '_cmeta.yaml', meta_of('p9', LOW))   # (a clear artifact that waits: the list has no line under its folder)
    turns, real = [], pr.turn
    monkeypatch.setattr(pr, '_write_list', lambda *a, **k: (_ for _ in ()).throw(AssertionError('a list was written')))
    if who in ('a repository that keeps no list', 'a call that does not hold the key', 'a folder outside every protected repository'):
        monkeypatch.setattr(pr, 'turn', lambda r: turns.append(r) or real(r))
    list_file = root / pr.LIST_FILE
    before = list_file.read_bytes() if list_file.is_file() else None
    why = delete(folder)
    assert why is None and not folder.exists() and turns == [], (who, why, turns)
    assert (list_file.read_bytes() if list_file.is_file() else None) == before


def test_a_write_that_takes_a_folder_and_is_cut_brings_no_line_of_the_first_one_back(tmp_path, monkeypatch):
    """The lines that an artifact takes with the folder are forgotten for good - they named bytes that do not lie
    there. The writer of the new artifact's meta is killed before its last write of the list; somebody who writes
    the folder puts a sealed file of the first one back before the next writer has its turn: that writer settles
    the cut write, and the file is named by nothing - not read, and counted by status."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p2 = root / PERSONS / 'p1', root / PERSONS / 'p2'
    kept = with_a_file_of_its_own(row, key, p2)
    shutil.rmtree(str(p2))
    with monkeypatch.context() as m:
        seen = W.cut_at_the_second_write_of_the_list(m)
        said = raised(lambda: pr.write_meta(row, key, str(p2 / '_cmeta.yaml'), meta_of('p2', LOW)))
    pr._lists.clear()
    meanwhile = from_file(row, key)
    shutil.copyfile(str(kept / ('extra.txt' + SUFFIX)), str(p2 / ('extra.txt' + SUFFIX)))
    rec = {'the write said': said[:10], 'writes of the list by it': len(seen), 'the list names the file meanwhile': PERSONS + '/p2/extra.txt' in meanwhile['files'],
           'the list keeps a line of before of it': PERSONS + '/p2/extra.txt' in pr._was(meanwhile)[0], 'there for a reader meanwhile': there(p2 / 'extra.txt')}
    settled = raised(lambda: pr.write_sealed(row, key, str(p1 / 'other.txt'), b'another file\n'))
    after = from_file(row, key)
    rec.update({'the next writer said': settled or 'nothing', 'under way after it': bool(after.get('was')), 'the list names the file after it': PERSONS + '/p2/extra.txt' in after['files'],
                'there for a reader after it': there(p2 / 'extra.txt'), 'the lines that name a meta of the folder': under(after, PERSONS + '/p2')[1], 'counted after it': counted(root, key)})
    assert said.startswith('Cut') and len(seen) == 2, rec
    assert not rec['the list names the file meanwhile'] and not rec['the list keeps a line of before of it'] and rec['there for a reader meanwhile'] is False, rec
    assert settled == '' and not rec['under way after it'] and not rec['the list names the file after it'] and rec['there for a reader after it'] is False, rec
    assert rec['the lines that name a meta of the folder'] == [LOW] and rec['counted after it'] == {'not_listed': [PERSONS + '/p2/extra.txt']}, rec


def test_a_folder_beside_it_whose_name_begins_with_its_name_keeps_every_line(tmp_path, monkeypatch):
    """p20 beside p2, p10 beside p1: each has the line of a file that somebody removed by hand (status: gone).
    Whatever takes or forgets the lines under p2 and p1 - a new artifact written to p2, a holder's delete of p2, a
    rename of p1 to p2 - leaves the lines of p20 and p10 as they are."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p2 = root / PERSONS / 'p1', root / PERSONS / 'p2'
    for name, uid in (('p10', 'a1b2c3d4e5f600c1'), ('p20', 'a1b2c3d4e5f600c2')):
        folder = root / PERSONS / name
        assert raised(lambda: pr.write_meta(row, key, str(folder / '_cmeta.yaml'), meta_of(name, uid))) == ''
        assert raised(lambda: pr.write_sealed(row, key, str(folder / 'extra.txt'), b'a file that is removed by hand\n')) == ''
        os.remove(str(folder / ('extra.txt' + SUFFIX)))
    beside = lambda: [under(from_file(row, key), PERSONS + '/' + n) for n in ('p10', 'p20')]
    had = beside()
    shutil.rmtree(str(p2))
    steps = [('a new artifact is written to p2', raised(lambda: pr.write_meta(row, key, str(p2 / '_cmeta.yaml'), meta_of('p2', LOW))) or 'nothing', beside() == had),
             ('a holder deletes p2', delete(p2), beside() == had),
             ('p1 is renamed to p2', arrive(p1, p2), beside() == had)]
    rec = {'the lists held under the two': had, 'the steps': steps, 'counted in the end': counted(root, key)}
    assert [len(h[0]) for h in had] == [2, 2] and [h[1] for h in had] == [['a1b2c3d4e5f600c1'], ['a1b2c3d4e5f600c2']], rec
    assert [s[1:] for s in steps] == [('nothing', True), (None, True), ([None, None, 'nothing'], True)], rec
    assert rec['counted in the end'] == {'gone': [PERSONS + '/p10/extra.txt', PERSONS + '/p20/extra.txt']}, rec


def test_an_ordinary_write_of_a_meta_takes_no_line_of_the_folder(tmp_path, monkeypatch):
    """An artifact that is in its folder already - the list has the line of its UID there, and of no other - takes
    nothing when its meta is written again: a sealed file of it that somebody removed by hand keeps its line
    (status: gone), as before. Only an artifact that TAKES a folder takes what the list held under it."""
    root, key, row = one(tmp_path, monkeypatch)
    p2 = root / PERSONS / 'p2'
    with_a_file_of_its_own(row, key, p2)
    os.remove(str(p2 / ('extra.txt' + SUFFIX)))
    reads_of_files = []
    real = pr._read
    monkeypatch.setattr(pr, '_read', lambda p, patient = True: (reads_of_files.append(os.path.basename(str(p))), real(p, patient))[1])
    said = raised(lambda: pr.write_meta(row, key, str(p2 / '_cmeta.yaml'), meta_of('p2', P2, 'tags:\n- checked\n')))
    L = from_file(row, key)
    rec = {'the write said': said or 'nothing', 'the line of the file that is gone is there': PERSONS + '/p2/extra.txt' in L['files'],
           'files of the folder that the write read': sorted(n for n in reads_of_files if n.startswith(('extra', '_desc'))), 'counted': counted(root, key)}
    assert said == '' and rec['the line of the file that is gone is there'] and rec['files of the folder that the write read'] == [], rec
    assert rec['counted'] == {'gone': [PERSONS + '/p2/extra.txt']}, rec


def test_a_file_that_cannot_be_read_when_the_name_is_taken_keeps_its_line(tmp_path, monkeypatch):
    """What cannot be read settles nothing: a file under the folder that another program has for itself at the
    moment when an artifact takes the name keeps its line - the one that lies there may be the one that the list
    names. A place where nothing lies loses its line."""
    root, key, row = one(tmp_path, monkeypatch)
    p2 = root / PERSONS / 'p2'
    kept = with_a_file_of_its_own(row, key, p2)
    shutil.rmtree(str(p2))
    os.makedirs(str(p2))
    shutil.copyfile(str(kept / ('extra.txt' + SUFFIX)), str(p2 / ('extra.txt' + SUFFIX)))
    with monkeypatch.context() as m:
        fired = W.cannot_be_read(m, p2 / ('extra.txt' + SUFFIX))
        said = raised(lambda: pr.write_meta(row, key, str(p2 / '_cmeta.yaml'), meta_of('p2', LOW)))
    L = from_file(row, key)
    rec = {'the write said': said or 'nothing', 'the stand-in fired': len(fired), 'the list holds under the folder': under(L, PERSONS + '/p2')}
    assert said == '' and fired, rec
    assert rec['the list holds under the folder'] == (sorted([PERSONS + '/p2/' + pr.META_SEALED, PERSONS + '/p2/extra.txt']), [LOW], []), rec


###########################################################################################################
# the folder that an artifact left

@pytest.mark.parametrize('where', ['a rename inside one repository', 'a move to another sealed-only repository'])
def test_the_folder_that_an_artifact_left_keeps_no_line(tmp_path, monkeypatch, where):
    """The artifact had a sealed file that somebody removed by hand: its line stayed (status: gone). The artifact
    is moved away: the list holds nothing under the folder that it left - and the clear meta of before, put back
    there by somebody who writes the folder, is vouched for by nothing."""
    if where.startswith('a rename'):
        ra, ka, rowa = one(tmp_path, monkeypatch)
        rb, kb, rowb = ra, ka, rowa
    else:
        (ra, ka, rowa), (rb, kb, rowb) = two(tmp_path, monkeypatch)
    p1, dst = ra / PERSONS / 'p1', rb / PERSONS / 'p5'
    assert raised(lambda: pr.write_sealed(rowa, ka, str(p1 / 'extra.txt'), b'a file that is removed by hand\n')) == ''
    os.remove(str(p1 / ('extra.txt' + SUFFIX)))
    meta_of_before = (p1 / '_cmeta.yaml').read_bytes()
    gone_before = counted(ra, ka)
    said = arrive(p1, dst)
    L = from_file(rowa, ka)
    write(p1 / '_cmeta.yaml', meta_of_before)
    rec = {'where': where, 'counted before the move': gone_before, 'the looks and moved said': said, 'the list holds under the folder that it left': under(L, PERSONS + '/p1'),
           'the line of its UID names': (from_file(rowb, kb)['artifacts'].get(P1) or {}).get('meta'),
           'the clear meta of before put back where it was: left out': left_out(rowa, P1, p1), 'counted with it': counted(ra, ka),
           'counted where it is now': counted(rb, kb) if rb is not ra else 'the same repository'}
    assert gone_before == {'gone': [PERSONS + '/p1/extra.txt']} and said == [None, None, 'nothing'], rec
    assert rec['the list holds under the folder that it left'] == ([], [], []) and rec['the line of its UID names'] == PERSONS + '/p5/_cmeta.yaml', rec
    assert rec['the clear meta of before put back where it was: left out'] is True and rec['counted with it'] == {'meta_not_vouched': [PERSONS + '/p1/_cmeta.yaml']}, rec
    assert rec['counted where it is now'] in ({}, 'the same repository'), rec


###########################################################################################################
# every kind of arrival at the name of an artifact whose folder went without the engine

KINDS = {'a rename inside one repository': (None, False),
         'a copy inside one repository': (None, True),
         'a move from another sealed-only repository': (True, False),
         'a copy from another sealed-only repository': (True, True),
         'a move from a repository that keeps no list': (False, False)}
ORDERS = ['the UID that arrives sorts before the one that was there', 'the UID that arrives sorts after it']


@pytest.mark.parametrize('order', ORDERS)
@pytest.mark.parametrize('kind', list(KINDS))
def test_an_artifact_that_arrives_at_the_name_of_one_that_is_no_more_has_the_one_line_of_its_meta(tmp_path, monkeypatch, kind, order):
    """After the arrival (a copy: after its own meta is written, as the command does it): ONE line names the meta -
    the line of the UID that the meta names -, the UID of the one that was there has no line, the list names no
    place under the folder that is not there, the line of an artifact that lies elsewhere is as it was, status
    counts nothing, the artifact is read with the text that came, what was copied is vouched for where it lies, the
    list that a move left has no line of it, and a writing back goes on."""
    other_repo, copy = KINDS[kind]
    first = order == ORDERS[0]
    if other_repo is None:
        rb, kb, rowb = one(tmp_path, monkeypatch)
        ra, ka, rowa = rb, kb, rowb
        mover, victim = ('p1', 'p2') if first else ('p2', 'p1')
        mover_uid, victim_uid = (P1, P2) if first else (P2, P1)
    else:
        (ra, ka, rowa), (rb, kb, rowb) = two(tmp_path, monkeypatch, strict_a = other_repo, base_a = 0 if first else 32)
        mover, victim = 'p1', 'p1'
        mover_uid, victim_uid = uid_of(0 if first else 32, 0), uid_of(16, 0)
    src, dst = ra / PERSONS / mover, rb / PERSONS / victim
    place = '%s/%s/_cmeta.yaml' % (PERSONS, victim)
    assert raised(lambda: pr.write_meta(rowb, kb, str(rb / PERSONS / 'p3' / '_cmeta.yaml'), meta_of('p3', P3))) == ''
    assert raised(lambda: pr.write_sealed(rowb, kb, str(dst / 'extra.txt'), b'a file of the artifact that goes later\n')) == ''
    text = reads(rowa, ka, src / '_desc.yaml')
    shutil.rmtree(str(dst))                                 # (the folder goes without the engine: that tells the list nothing)
    before = from_file(rowb, kb)
    left, elsewhere = lines_that_name(before, place), before['artifacts'].get(P3)
    source_line = from_file(rowa, ka)['artifacts'].get(mover_uid) if pr.strict(rowa) else None
    said = arrive(src, dst, copy)
    final, own = mover_uid, 'nothing'
    if copy:
        final = HIGH if first else LOW
        own = raised(lambda: pr.write_meta(rowb, kb, str(dst / '_cmeta.yaml'), meta_of(victim, final))) or 'nothing'
    L = from_file(rowb, kb)
    rec = {'kind': kind, 'order': order, 'the line that was left': left, 'the looks and moved said': said, 'the write of the copy\'s own meta said': own[:120],
           'the lines that name the meta': lines_that_name(L, place), 'the UID of the one that was there has a line': victim_uid in L['artifacts'],
           'places under the folder that the list names and that are not there': sorted(
               pl for pl in L['files'] if pl.startswith('%s/%s/' % (PERSONS, victim)) and not os.path.isfile(os.path.join(str(rb), *pl.split('/')) + SUFFIX)),
           'the line of an artifact that lies elsewhere is as it was': L['artifacts'].get(P3) == elsewhere and elsewhere is not None,
           'counted': counted(rb, kb), 'left out': left_out(rowb, final, dst), 'the text is the one that came': reads(rowb, kb, dst / '_desc.yaml') == text}
    if copy:
        rec.update({'the line of what was copied is as it was': from_file(rowa, ka)['artifacts'].get(mover_uid) == source_line and source_line is not None,
                    'what was copied is left out where it lies': left_out(rowa, mover_uid, src)})
    elif other_repo is not None:
        rec.update({'the folder is where it was': src.exists()})
        if pr.strict(rowa):
            rec.update({'the list that it left holds under its folder': under(from_file(rowa, ka), PERSONS + '/' + mover), 'counted where it left': counted(ra, ka)})
    rec['a writing back said'] = raised(lambda: pr.unseal_repository(str(rb), kb))[:200] or 'nothing'
    assert left == [victim_uid] and said == [None, None, 'nothing'] and own == 'nothing', rec
    assert rec['the lines that name the meta'] == [final] and not rec['the UID of the one that was there has a line'], rec
    assert rec['places under the folder that the list names and that are not there'] == [], rec
    assert rec['the line of an artifact that lies elsewhere is as it was'], rec
    assert rec['counted'] == {} and rec['left out'] is False and rec['the text is the one that came'], rec
    if copy:
        assert rec['the line of what was copied is as it was'] and rec['what was copied is left out where it lies'] is False, rec
    elif other_repo is not None:
        assert not rec['the folder is where it was'], rec
        if pr.strict(rowa):
            assert rec['the list that it left holds under its folder'] == ([], [], []) and rec['counted where it left'] == {}, rec
    assert rec['a writing back said'] == 'nothing', rec


def test_a_uid_that_waits_loses_its_line_of_now_at_the_arrival_and_keeps_its_line_of_before(tmp_path, monkeypatch):
    """The write of p1's meta is cut and cannot be settled; a folder p9 with a clear meta of p1's UID is sealed on
    the holder's word - the line of p1's UID names p9's meta, and the UID still waits. p9 goes without the engine,
    and p2 is renamed to p9: the move says nothing, p9's meta has the one line of the UID that it names and is
    read, and what the list keeps of the write under way is as it was - a move takes no line of before. The next
    writer settles the write once the clear part can be read again."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p2, p9 = root / PERSONS / 'p1', root / PERSONS / 'p2', root / PERSONS / 'p9'
    meta = p1 / '_cmeta.yaml'
    with monkeypatch.context() as m:
        seen = W.cut_at_the_second_write_of_the_list(m)
        cut = raised(lambda: pr.write_meta(row, key, str(meta), meta_of('p1', P1, 'tags:\n- new-tag\n')))
    written = meta.read_bytes()
    os.remove(str(meta))
    meta.mkdir()
    write(p9 / '_cmeta.yaml', meta_of('p9', P1))
    write(p9 / 'note.txt', 'written in clear by a program\n')
    sealing = raised(lambda: pr.seal_repository(str(root), key, take_clear = True))
    before = from_file(row, key)
    kept = pr._was(before)[1].get(P1)
    shutil.rmtree(str(p9))
    said = arrive(p2, p9)
    after = from_file(row, key)
    rec = {'the cut write said': cut[:20], 'writes of the list by it': len(seen), 'the sealing said': sealing[:100] or 'nothing',
           'the line of the UID that waits named, before the move': (before['artifacts'].get(P1) or {}).get('meta'),
           'the looks and moved said': said, 'the UID that waits has a line of now': P1 in after['artifacts'],
           'its line of before is kept as it was': pr._was(after)[1].get(P1) == kept and kept is not None,
           'the files under way are as they were': pr._was(after)[0] == pr._was(before)[0],
           'the lines that name the meta of p9': lines_that_name(after, PERSONS + '/p9/_cmeta.yaml'),
           'left out (the one that arrived)': left_out(row, P2, p9), 'counted meanwhile': counted(root, key)}
    meta.rmdir()
    meta.write_bytes(written)                               # (the other program lets go: what the cut write put in place lies there)
    settled = raised(lambda: pr.write_sealed(row, key, str(p9 / 'other.txt'), b'another file\n'))
    end = from_file(row, key)
    rec.update({'the next writer said': settled or 'nothing', 'under way in the end': bool(end.get('was'))})
    assert cut.startswith('Cut') and sealing == '' and rec['the line of the UID that waits named, before the move'] == PERSONS + '/p9/_cmeta.yaml', rec
    assert said == [None, None, 'nothing'] and rec['the lines that name the meta of p9'] == [P2] and rec['left out (the one that arrived)'] is False, rec
    assert not rec['the UID that waits has a line of now'], rec
    assert rec['its line of before is kept as it was'] and rec['the files under way are as they were'], rec
    assert settled == '' and not rec['under way in the end'], rec


###########################################################################################################
# what status and a reader must still count

PLANTS = ['a folder with the files of an artifact that lies elsewhere, byte for byte',
          'a folder whose clear meta names the UID of an artifact that lies elsewhere',
          'a folder whose meta names no UID',
          'the meta of an artifact with other bytes',
          'an artifact that was moved by hand, without the engine',
          'the clear meta of one artifact in the place of the clear meta of another one']


@pytest.mark.parametrize('name', ['p0', 'p7'], ids = ['at a name that sorts first', 'at a name that sorts last'])
@pytest.mark.parametrize('what', PLANTS)
def test_status_and_a_reader_count_what_somebody_without_the_key_put_into_the_folder(tmp_path, monkeypatch, what, name):
    """The line that counts for a meta is the line of the UID that the meta names - AND it must name the meta where
    it lies. Whatever somebody who writes the folder puts there without the key: status counts the meta, a reader
    is told that the artifact is left out, and the artifact beside it is as it was."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p2, px = root / PERSONS / 'p1', root / PERSONS / 'p2', root / PERSONS / name
    at, uid, word = px, P1, 'meta_not_vouched'
    if what == PLANTS[0]:
        shutil.copytree(str(p1), str(px))
    elif what == PLANTS[1]:
        write(px / '_cmeta.yaml', meta_of(name, P1).decode('utf-8'))
    elif what == PLANTS[2]:
        write(px / '_cmeta.yaml', 'category: demo.person,3d4e5f6071829304\nname: a meta that names no UID\n')
        uid = None
    elif what == PLANTS[3]:
        with open(str(p1 / '_cmeta.yaml'), 'ab') as h:
            h.write(b'tags:\n- written-by-hand\n')
        at, word = p1, 'meta_changed'
    elif what == PLANTS[4]:
        os.rename(str(p1), str(px))
    else:
        (p2 / '_cmeta.yaml').write_bytes((p1 / '_cmeta.yaml').read_bytes())
        at = p2
    c = counted(root, key)
    here = '%s/%s/_cmeta.yaml' % (PERSONS, at.name)
    rec = {'what': what, 'at': at.name, 'counted': c, 'left out there': left_out(row, uid, at) if uid else 'no UID to ask by',
           'the other artifact is left out': left_out(row, P2, p2) if what != PLANTS[5] else left_out(row, P1, p1)}
    assert here in c.get(word, []), rec
    assert rec['left out there'] in (True, 'no UID to ask by') and rec['the other artifact is left out'] is False, rec


COPIED = PERSONS + '/from-a/_cmeta.yaml'


@pytest.mark.parametrize('what', ['other bytes in the place of the meta', 'a folder that the UID never named'])
def test_the_line_of_before_vouches_for_nothing_that_no_holder_wrote(tmp_path, monkeypatch, what):
    """The meta of a copy came with the UID of what was copied; the writer of its own meta is killed before a file
    is put in place: the line of before is the line meanwhile. It vouches for the bytes that a holder wrote, where
    the holder wrote them - not for other bytes in the place of the meta, and not for a copy of the meta in another
    folder: status counts both, a reader is told that the artifact is left out, and a writing back weighs it."""
    (ra, ka, rowa), (rb, kb, rowb) = two(tmp_path, monkeypatch)
    src, dst = ra / PERSONS / 'p1', rb / PERSONS / 'from-a'
    assert arrive(src, dst, copy = True) == [None, None, 'nothing']
    came = (dst / '_cmeta.yaml').read_bytes()
    real, refused = pr._put, []

    def put(tmp, path):
        if os.path.basename(str(path)) == pr.LIST_FILE:
            return real(tmp, path)
        refused.append(os.path.basename(str(path)))
        raise PermissionError(13, 'made up: the writer is stopped here', str(path))

    with monkeypatch.context() as m:
        seen = W.cut_at_the_second_write_of_the_list(m)
        m.setattr(pr, '_put', put)
        said = raised(lambda: pr.write_meta(rowb, kb, str(dst / '_cmeta.yaml'), meta_of('from-a', LOW)))
    pr._lists.clear()
    L = from_file(rowb, kb)
    at = dst
    if what.startswith('other bytes'):
        (dst / '_cmeta.yaml').write_bytes(came + b'tags:\n- written-by-hand\n')
    else:
        at = rb / PERSONS / 'p7'
        write(at / '_cmeta.yaml', came.decode('utf-8'))
    c = counted(rb, kb)
    rec = {'what': what, 'the write said': said[:20], 'writes of the list': len(seen), 'not put in place': refused, 'under way': sorted(pr._was(L)[1]),
           'the lines that name the meta meanwhile': lines_that_name(L, COPIED), 'left out': left_out(rowb, P1, at), 'counted': c,
           'what a writing back weighs': sorted(pr.not_vouched(str(rb), kb))}
    here = '%s/%s/_cmeta.yaml' % (PERSONS, at.name)
    assert said.startswith('Cut') and len(seen) == 2 and refused and P1 in rec['under way'] and rec['the lines that name the meta meanwhile'] == [LOW], rec
    assert rec['left out'] is True and (here in c.get('meta_changed', []) or here in c.get('meta_not_vouched', [])), rec
    assert rec['what a writing back weighs'], rec


###########################################################################################################
# at the command line, in a cMeta home of its own: every step is a process of its own

# ONE command line in this process, with the engine's read of ONE sealed list made to fail while the delete has its
# turn and looks at the list (another program has the file for itself at that moment); says "FIRED <n>".
AT_THE_DELETE = '''
import os
import runpy
import sys
from cmeta import protected as pr
victim = os.path.normcase(os.path.abspath(sys.argv[1]))
fired, real = [], pr._read


def under(name):
    f = sys._getframe(2)
    while f is not None:
        if f.f_code.co_name == name:
            return True
        f = f.f_back
    return False


def read(p, patient = True):
    if os.path.normcase(os.path.abspath(str(p))) == victim and under('delete_turn'):
        fired.append(1)
        raise PermissionError(13, 'made up: another program has this file for itself', str(p))
    return real(p, patient)


pr._read = read
sys.argv = ['cmeta'] + sys.argv[2:]
code = 0
try:
    runpy.run_module('cmeta', run_name = '__main__')
except SystemExit as e:
    code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
sys.stdout.flush()
print('FIRED %d' % len(fired), flush = True)
sys.exit(code)
'''


@pytest.fixture(scope = 'module')
def told(tmp_path_factory):
    box = tmp_path_factory.mktemp('delete')
    home = W.Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-from': '1b2c3d4e5f607182'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, W.REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (W.GPU, W.CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / 'api' / 'v1.py', W.CATEGORY_CODE)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    for a in ('g-stays', 'g-goes', 'g-later'):
        rc, out = home.cx('demo.gpu', 'add', 'r-from:' + a, '--meta.price=the price of %s' % a, '--tags=demo', '-q')
        assert rc == 0, out
        write(box / 'r-from' / 'demo.gpu' / a / '_desc.yaml', 'note: the text of %s\n' % a)
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    rc, out = home.cx('protection', 'protect', 'r-from', '--for=t-machine', '--sealed_only', '-q')
    assert rc == 0, out[-300:]
    assert home.cx('--reindex', '-q')[0] == 0

    gpu = lambda alias: box / 'r-from' / 'demo.gpu' / alias
    found = lambda: home.found('r-from:*')
    s = {'found at the start': found(), 'status at the start': home.status('r-from')}

    # a holder deletes an artifact; a new one is added under its name; the sealed description of the first one is
    # put into the folder of the new one by somebody who writes the folder
    shutil.copytree(str(gpu('g-goes')), str(box / 'kept'))
    rc, out = home.cx('demo.gpu', 'delete', 'r-from:g-goes', '--force', '-q', auto = True)
    s['delete'] = {'rc': rc, 'out': out[-400:], 'the folder is there': gpu('g-goes').exists(), 'found': found(), 'status': home.status('r-from')}
    rc, out = home.cx('demo.gpu', 'add', 'r-from:g-goes', '--meta.price=the price of a new artifact', '--tags=demo', '-q', auto = True)
    s['add'] = {'rc': rc, 'out': out[-400:], 'reads': home.reads(gpu('g-goes')), 'status': home.status('r-from')}
    shutil.copyfile(str(box / 'kept' / ('_desc.yaml' + SUFFIX)), str(gpu('g-goes') / ('_desc.yaml' + SUFFIX)))
    s['put back'] = {'reads': home.reads(gpu('g-goes')), 'status': home.status('r-from')}
    os.remove(str(gpu('g-goes') / ('_desc.yaml' + SUFFIX)))

    # a delete while another program keeps the list for itself: nothing is deleted - and the same delete a moment later
    before = W.whole(box / 'r-from')
    rc, out = home.run(['-c', AT_THE_DELETE, str(box / 'r-from' / pr.LIST_FILE), 'demo.gpu', 'delete', 'r-from:g-later', '--force', '-q'], auto = True)
    fired = int((re.findall(r'^FIRED (\d+)$', out, re.M) or ['0'])[-1])
    s['unread'] = {'rc': rc, 'fired': fired, 'out': out[-900:], 'every file is the one of before': W.whole(box / 'r-from') == before, 'found': found(),
                   'reads': home.reads(gpu('g-later'))}
    rc, out = home.cx('demo.gpu', 'delete', 'r-from:g-later', '--force', '-q', auto = True)
    s['again'] = {'rc': rc, 'out': out[-400:], 'the folder is there': gpu('g-later').exists(), 'found': found(), 'status': home.status('r-from'),
                  'reads what stays': home.reads(gpu('g-stays'))}
    rc, out = home.cx('protection', 'unprotect', 'r-from', '--unattended', '-q')
    s['written back'] = {'rc': rc, 'out': out[-400:], 'clear again': (gpu('g-stays') / '_desc.yaml').is_file()}
    return s


def counts(status):
    return {w: status[w] for w in W.VOUCHED if status.get(w)}


def test_at_the_command_a_holders_delete_leaves_nothing_in_the_list(told):
    """`cx <category> delete` by a holder of the key: the artifact is gone, for the index too, and status counts
    nothing - no place of it is `gone`: the list holds no line of it."""
    s = told
    assert s['found at the start'] == ['g-goes', 'g-later', 'g-stays'] and counts(s['status at the start']) == {}, s
    d = s['delete']
    assert d['rc'] == 0 and not d['the folder is there'] and d['found'] == ['g-later', 'g-stays'], d
    assert d['status'].get('sealed_only') is True and counts(d['status']) == {}, d


def test_at_the_command_a_new_artifact_under_the_name_of_one_that_was_deleted_reads_no_file_of_that_one(told):
    """A new artifact is added under the name. The sealed description of the one that was deleted, put into the
    folder by somebody who writes it, is not read as a file of the new one, and status counts it."""
    a, b = told['add'], told['put back']
    assert a['rc'] == 0 and a['reads'].get('price') == 'the price of a new artifact' and str(a['reads'].get('desc')).startswith('NOT READ'), a
    assert counts(a['status']) == {}, a
    assert b['reads'].get('price') == 'the price of a new artifact' and str(b['reads'].get('desc')).startswith('NOT READ'), b
    assert counts(b['status']) == {'not_listed': 1}, b


def test_at_the_command_a_delete_whose_list_cannot_be_read_deletes_nothing_and_goes_on_a_moment_later(told):
    """The list is there and cannot be read at the moment of the delete: the command says so, nothing of the
    artifact is deleted, it is found and read as before. The same command a moment later deletes it; what stays
    is read, status counts nothing, and a writing back goes on."""
    u, g = told['unread'], told['again']
    assert u['rc'] != 0 and u['fired'] and 'Traceback' not in u['out'], u
    assert 'nothing of it was deleted' in u['out'] and W.UNREAD in u['out'], u['out']
    assert u['every file is the one of before'] and u['found'] == ['g-goes', 'g-later', 'g-stays'], u
    assert u['reads'] == {'desc': 'note: the text of g-later\n', 'price': 'the price of g-later'}, u
    assert g['rc'] == 0 and not g['the folder is there'] and g['found'] == ['g-goes', 'g-stays'] and counts(g['status']) == {}, g
    assert g['reads what stays'] == {'desc': 'note: the text of g-stays\n', 'price': 'the price of g-stays'}, g
    assert told['written back']['rc'] == 0 and told['written back']['clear again'], told['written back']


###########################################################################################################
# the delete of a whole repository; two clauses of the rules above, each with a story of its own

def test_the_delete_of_the_folder_that_the_repository_is_takes_no_turn_and_writes_no_list(tmp_path, monkeypatch):
    """`cx repo delete <name>` is the base category's delete_ for the artifact that the repository IS: the folder
    of the delete is the repository itself, and its list goes with it. No turn is taken - the lock of the turn is a
    file of the engine in that very folder, and a folder with an open file in it is deleted by nobody on Windows -,
    no list is written, and nothing of the engine lies in the folder while it goes."""
    root, key, row = one(tmp_path, monkeypatch)
    turns, real = [], pr.turn
    monkeypatch.setattr(pr, 'turn', lambda r: turns.append(r) or real(r))
    seen = []
    with monkeypatch.context() as m:
        # (the folder of the repository itself is in the repository, as the engine's own row_of has it)
        m.setattr(pr, 'row_of', lambda path: row if (pr._norm(str(path)) + os.sep).startswith(row['cmp']) else None)
        m.setattr(pr, '_write_list', lambda *a, **k: (_ for _ in ()).throw(AssertionError('a list was written')))
        spellings = [str(root) + os.sep, str(root)]
        if os.path.normcase('A') == 'a':
            # (where capitals do not count for the system, the folder in other capitals is the same folder)
            spellings.insert(0, str(root.parent / root.name.upper()))
        for spelling in spellings:
            with pr.delete_turn(spelling) as why:
                seen.append(sorted(n for n in os.listdir(str(root)) if n.endswith('.lock')))
                if why is None and spelling == str(root):
                    shutil.rmtree(str(root))
            assert why is None and turns == [] and seen[-1] == [], (spelling, why, turns, seen)
    assert len(seen) == len(spellings) and not root.exists(), seen

    # the folder of an artifact in a repository, for the comparison: the turn is taken
    root2, key2, row2 = made(tmp_path / 'second')
    W.as_a_home(monkeypatch, row2)
    pr.set_keys({row2['uid']: key2})
    p2 = root2 / PERSONS / 'p2'
    assert delete(p2) is None and turns and all(pr._norm(t) == pr._norm(str(root2)) for t in turns) and not p2.exists(), turns


def test_a_delete_of_a_folder_whose_meta_the_list_names_under_a_uid_that_waits_is_refused(tmp_path, monkeypatch):
    """The list keeps ONE line of before per place - and per artifact. The write of p1's meta is cut and cannot be
    settled (what lies in its place cannot be read); a folder p9 with a clear meta of p1's UID is sealed on the
    holder's word: the line of p1's UID names p9's meta now, and the UID still waits - nothing UNDER p9 is under
    way. A delete of p9 would keep that line as a line of before, over the one that the list keeps for the UID:
    it is refused, the folder and the file of the list are as they were, and the line of before is kept."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p9 = root / PERSONS / 'p1', root / PERSONS / 'p9'
    meta = p1 / '_cmeta.yaml'
    with monkeypatch.context() as m:
        W.cut_at_the_second_write_of_the_list(m)
        cut = raised(lambda: pr.write_meta(row, key, str(meta), meta_of('p1', P1, 'tags:\n- new-tag\n')))
    os.remove(str(meta))
    meta.mkdir()                                            # (what lies in the place of the meta cannot be read: nothing settles its write)
    write(p9 / '_cmeta.yaml', meta_of('p9', P1))
    write(p9 / 'note.txt', 'written in clear by a program\n')
    sealing = raised(lambda: pr.seal_repository(str(root), key, take_clear = True))
    pr._lists.clear()
    before = from_file(row, key)
    kept, listed, files = pr._was(before)[1].get(P1), (root / pr.LIST_FILE).read_bytes(), W.whole(p9)
    why = delete(p9)
    after = from_file(row, key)
    rec = {'the cut write said': cut[:10], 'the sealing said': sealing[:80] or 'nothing',
           'the line of the UID that waits names': (before['artifacts'].get(P1) or {}).get('meta'),
           'under way before, under p9': under(before, PERSONS + '/p9')[2], 'the delete said': str(why)[:260],
           'the folder is as it was': p9.is_dir() and W.whole(p9) == files,
           'the file of the list is the one of before': (root / pr.LIST_FILE).read_bytes() == listed,
           'the list still keeps the line of before of the UID': pr._was(after)[1].get(P1) == kept and kept is not None}
    assert cut.startswith('Cut') and sealing == '' and rec['the line of the UID that waits names'] == PERSONS + '/p9/_cmeta.yaml', rec    # (the state: reached)
    assert rec['under way before, under p9'] == [], rec
    assert why and NOT_SETTLED in str(why), rec
    assert rec['the folder is as it was'] and rec['the file of the list is the one of before'] and rec['the list still keeps the line of before of the UID'], rec


@pytest.mark.parametrize('how', TAKES[:2])
def test_other_bytes_at_a_place_of_the_one_that_went_keep_no_line_for_what_it_had_there(tmp_path, monkeypatch, how):
    """The lines that an arrival takes are those of files under the folder where the bytes that the list names do
    not lie - nothing lies there, OR OTHER BYTES. The folder of p2 went without the engine; somebody put other
    sealed bytes under the name of one of its files. An artifact takes the name: the line of that place goes. The
    sealed file that p2 had there, kept by somebody and put in that place then, is not read, and status counts it."""
    root, key, row = one(tmp_path, monkeypatch)
    p1, p2 = root / PERSONS / 'p1', root / PERSONS / 'p2'
    kept = with_a_file_of_its_own(row, key, p2)
    shutil.rmtree(str(p2))                                  # (by hand: it tells the list nothing)
    other = (p1 / ('_desc.yaml' + SUFFIX)).read_bytes()
    if how == TAKES[1]:
        write(p2 / ('extra.txt' + SUFFIX), other)
        said = raised(lambda: pr.write_meta(row, key, str(p2 / '_cmeta.yaml'), meta_of('p2', LOW))) or 'nothing'
    else:
        said = arrive(p1, p2)
        write(p2 / ('extra.txt' + SUFFIX), other)
    pr._lists.clear()
    names = PERSONS + '/p2/extra.txt' in from_file(row, key)['files']
    write(p2 / ('extra.txt' + SUFFIX), (kept / ('extra.txt' + SUFFIX)).read_bytes())
    rec = {'how': how, 'it said': said, 'the list still names the place': names,
           'read when the file of the first one is put there': reads(row, key, p2 / 'extra.txt')[:60], 'counted': counted(root, key)}
    assert said in ('nothing', [None, None, 'nothing']) and not names, rec
    assert rec['read when the file of the first one is put there'].startswith('PermissionError'), rec
    assert PERSONS + '/p2/extra.txt' in rec['counted'].get('not_listed', []), rec


@pytest.fixture(scope = 'module')
def whole_repositories(tmp_path_factory):
    """Three repositories with two artifacts each, in a cMeta home of its own - one that is not protected, two
    sealed-only ones -, and what `cx repo delete` leaves of each, by a call for which the machine's keys open."""
    box = tmp_path_factory.mktemp('whole')
    home = W.Home(box / 'home')
    rc, out = home.cx('protection', 'check')
    if rc != 0:
        pytest.skip('no libsodium on this Python: ' + out[-300:])
    repos = {'r-defs': '0a1b2c3d4e5f6071', 'r-whole': '1b2c3d4e5f607182', 'r-clear': '2c3d4e5f60718293', 'r-unplug': '3d4e5f6071829304'}
    for name, uid in repos.items():
        write(box / name / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (name, uid, W.REPO_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / '_cmeta.yaml',
          "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n" % (W.GPU, W.CATEGORY_CATEGORY))
    write(box / 'r-defs' / 'category' / 'demo.gpu' / 'api' / 'v1.py', W.CATEGORY_CODE)
    for name in repos:
        assert home.cx('repo', 'plug', str(box / name), '-q')[0] == 0
    assert home.cx('--reindex', '-q')[0] == 0
    for repo in ('r-whole', 'r-clear', 'r-unplug'):
        for a in ('g-one', 'g-two'):
            rc, out = home.cx('demo.gpu', 'add', '%s:%s' % (repo, a), '--meta.price=the price of %s' % a, '--tags=demo', '-q')
            assert rc == 0, out[-300:]
            write(box / repo / 'demo.gpu' / a / '_desc.yaml', 'note: the text of %s\n' % a)
    assert home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')[0] == 0
    for repo in ('r-whole', 'r-unplug'):
        rc, out = home.cx('protection', 'protect', repo, '--for=t-machine', '--sealed_only', '-q')
        assert rc == 0, out[-300:]
    assert home.cx('--reindex', '-q')[0] == 0

    def repository(name):
        rc, r = home.answer('repo', 'find', name, auto = True)
        return sorted(a['cmeta_ref_parts']['artifact_alias'] for a in r.get('artifacts') or [])

    s = {'at first': {name: [W.names(box / name) is not None, home.found(name + ':*')] for name in ('r-whole', 'r-clear', 'r-unplug')}}
    for name in ('r-clear', 'r-whole'):
        rc, out = home.cx('repo', 'delete', name, '-f', '-q', auto = True)
        s[name] = {'rc': rc, 'said': out.strip()[-700:], 'left in its folder': W.names(box / name), 'the repository is found': repository(name),
                   'its artifacts are found': home.found(name + ':*'), 'a traceback': 'Traceback' in out}
    before = (box / 'r-unplug' / pr.LIST_FILE).read_bytes()
    rc, out = home.cx('repo', 'delete', 'r-unplug', '--unplug', '-f', '-q', auto = True)
    s['r-unplug'] = {'rc': rc, 'said': out.strip()[-300:], 'left in its folder': W.names(box / 'r-unplug'),
                     'its list is the one of before': (box / 'r-unplug' / pr.LIST_FILE).read_bytes() == before, 'the repository is found': repository('r-unplug')}
    return s


@pytest.mark.parametrize('name', ['r-clear', 'r-whole'], ids = ['a repository that is not protected', 'a sealed-only repository, by a holder'])
def test_at_the_command_a_whole_repository_is_deleted_at_the_first_run(whole_repositories, name):
    """`cx repo delete <name> -f`: the folder is gone, the repository and its artifacts are found no more - for a
    sealed-only repository whose key the call holds as for one that is not protected, at the FIRST run."""
    assert whole_repositories['at first'][name] == [True, ['g-one', 'g-two']], whole_repositories['at first']
    s = whole_repositories[name]
    assert not s['a traceback'] and s['rc'] == 0, s
    assert s['left in its folder'] is None and s['the repository is found'] == [] and s['its artifacts are found'] == [], s


def test_at_the_command_a_sealed_only_repository_that_is_unplugged_is_as_it_was(whole_repositories):
    """`cx repo delete <name> --unplug` deletes nothing: the folder holds what it held, its list is byte for byte
    the one of before, no lock of the engine is left in it, and the home knows the repository no more."""
    s = whole_repositories['r-unplug']
    assert s['rc'] == 0 and s['its list is the one of before'] and s['the repository is found'] == [], s
    assert pr.LIST_FILE in s['left in its folder'] and pr.LIST_LOCK not in s['left in its folder'], s


@pytest.mark.skipif(os.path.normcase('A') != 'a', reason = 'this system tells capitals apart: a folder in other capitals is another folder')
@pytest.mark.parametrize('spelled', ['P2', 'DEMO.PERSON/P2'], ids = ['in its own name', 'in the name of its category too'])
def test_a_delete_whose_caller_spells_the_folder_in_other_capitals_tells_the_list_too(tmp_path, monkeypatch, spelled):
    """Where capitals do not count for the system, a folder that a caller spells in other capitals than the list
    does is the same folder: its delete takes the turn, the lines of the artifact leave the list - of its files and
    of its meta -, every other line is as it was, nothing is under way, and status counts nothing (no place is
    `gone`)."""
    root, key, row = one(tmp_path, monkeypatch)
    p2 = root / PERSONS / 'p2'
    before = from_file(row, key)
    had = under(before, PERSONS + '/p2')
    assert len(had[0]) == 2 and had[1] == [P2] and had[2] == [], had
    as_spelled = root.joinpath(*(([PERSONS] if '/' not in spelled else []) + spelled.split('/')))
    why = delete(as_spelled)
    after = from_file(row, key)
    others = lambda L: ({p: h for p, h in L['files'].items() if not p.startswith(PERSONS + '/p2/')}, {u: a for u, a in L['artifacts'].items() if u != P2})
    rec = {'the delete said': why, 'the folder is there': p2.exists(), 'the list holds, after': under(after, PERSONS + '/p2'),
           'every other line is as it was': others(after) == others(before), 'under way': bool(after.get('was')), 'counted': counted(root, key)}
    assert rec == {'the delete said': None, 'the folder is there': False, 'the list holds, after': ([], [], []),
                   'every other line is as it was': True, 'under way': False, 'counted': {}}, rec


@pytest.mark.parametrize('spelled', ['p2', 'P2'], ids = ['as the list spells it', 'in other capitals'])
def test_a_delete_of_a_folder_under_which_the_write_of_a_file_was_cut_and_is_not_settled_is_refused(tmp_path, monkeypatch, spelled):
    """The write of a plain FILE of an artifact is cut, and what lies in its place cannot be read: the list keeps ONE
    line of before, of a file, and nothing settles its write. The delete of the artifact's folder is refused - as
    the list spells the folder and, where capitals do not count for the system, in other capitals -, the folder and
    the file of the list are as they were. Once what lies there can be read again, the same delete goes on."""
    if spelled != 'p2' and os.path.normcase('A') != 'a':
        pytest.skip('this system tells capitals apart: a folder in other capitals is another folder')
    root, key, row = one(tmp_path, monkeypatch)
    p2 = root / PERSONS / 'p2'
    note = p2 / 'note.txt'
    with monkeypatch.context() as m:
        W.cut_at_the_second_write_of_the_list(m)
        cut = raised(lambda: pr.write_sealed(row, key, str(note), b'a file whose write is cut\n'))
    sealed = pathlib.Path(str(note) + SUFFIX)
    if sealed.exists():
        os.remove(str(sealed))
    sealed.mkdir()                                        # (what lies in the place of the file cannot be read: nothing settles its write)
    pr._lists.clear()
    before = from_file(row, key)
    listed = (root / pr.LIST_FILE).read_bytes()
    assert cut.startswith('Cut') and under(before, PERSONS + '/p2')[2] == [PERSONS + '/p2/note.txt'], (cut[:10], under(before, PERSONS + '/p2'))    # (the state: reached)
    why = delete(root / PERSONS / spelled)
    assert why and NOT_SETTLED in str(why), why
    assert p2.is_dir() and (p2 / '_cmeta.yaml').is_file() and (root / pr.LIST_FILE).read_bytes() == listed
    sealed.rmdir()
    again = delete(root / PERSONS / spelled)
    after = from_file(row, key)
    rec = {'the delete said': again, 'the folder is there': p2.exists(), 'the list holds, after': under(after, PERSONS + '/p2'),
           'under way': bool(after.get('was')), 'counted': counted(root, key)}
    assert rec == {'the delete said': None, 'the folder is there': False, 'the list holds, after': ([], [], []), 'under way': False, 'counted': {}}, rec
