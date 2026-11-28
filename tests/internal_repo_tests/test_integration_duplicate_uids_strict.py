"""
Integration tests for one artifact UID in two folders, after the index (test_integration_index_one_uid.py) leaves one
of them out: the setting duplicate_uids ("warn", the default, or "error" - from the environment variable
CMETA_DUPLICATE_UIDS, else the key of the config default), the lookups and the index commands it refuses, the
command "cx repo duplicates" (the list, --fix with one answer per UID, --remove_identical) and the offer an index
command makes at a terminal.

Each test runs against a fresh <CMETA_HOME> in tmp_path so it does not touch the user's real cMeta state.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import builtins
import io
import os
import sys

import pytest

from cmeta import CMeta

LOG = 'log,487a7639093a4685'

UID_SAME = 'aaaaaaaaaaaaaaaa'
UID_DIFF = 'bbbbbbbbbbbbbbbb'
UID_KEEP = 'cccccccccccccccc'
UID_SKIP = 'dddddddddddddddd'
UID_ALONE = 'eeeeeeeeeeeeeeee'


@pytest.fixture()
def home(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE',
                'CMETA_FAIL_ON_ERROR', 'CMETA_DUPLICATE_UIDS'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path))
    return tmp_path


def access(cm, **params):
    params.setdefault('con', False)
    return cm.access(params)


def make_repo(home, name, repo_uid):
    repo = home / 'extra' / name
    repo.mkdir(parents=True)
    (repo / '_cmr.yaml').write_text(f'artifact: {name},{repo_uid}\ncategory: repo,f4f792ab40c7498f\n', encoding='utf-8')
    return repo


def artifact(repo, alias, uid, notes='the same notes\n'):
    folder = repo / 'log' / alias
    folder.mkdir(parents=True)
    (folder / '_cmeta.yaml').write_text(f'artifact: {alias},{uid}\ncategory: {LOG}\ntags:\n- t\n', encoding='utf-8')
    (folder / 'notes.txt').write_text(notes, encoding='utf-8')
    return folder


def setup(home, with_duplicates=True):
    """Two plugged repositories, `first` registered before `second`, with copies of one UID in both; indexed."""
    cm = CMeta(home=str(home))
    access(cm, category='repo', command='list')
    first, second = make_repo(home, 'first', '1111111111111111'), make_repo(home, 'second', '2222222222222222')
    for repo in (first, second):
        assert access(cm, category='repo', command='plug', arg1=str(repo))['return'] == 0

    f = {'alone': artifact(first, 'alone', UID_ALONE)}
    if with_duplicates:
        f['same'], f['same2'] = artifact(first, 'same', UID_SAME), artifact(second, 'same', UID_SAME)
        f['diff'], f['diff2'] = artifact(first, 'diff', UID_DIFF), artifact(second, 'diff-copy', UID_DIFF, 'other notes\n')
        f['keep'], f['keep2'] = artifact(first, 'keep', UID_KEEP), artifact(second, 'keep-copy', UID_KEEP, 'the better notes\n')
        f['skip'], f['skip2'] = artifact(first, 'skip', UID_SKIP), artifact(second, 'skip', UID_SKIP, 'changed\n')

    r = access(cm, reindex=True)
    assert r['return'] == 0, r.get('error')
    return cm, first, second, f


def same(path):
    return os.path.normcase(os.path.normpath(str(path)))


def found(cm, ref):
    r = access(cm, category='log', command='find', arg1=ref)
    return r, {same(a['path']) for a in r.get('artifacts', [])}


def config_default(cm, value):
    r = access(cm, category='config', command='set', arg1='default', meta={'duplicate_uids': value})
    assert r['return'] == 0, r.get('error')


class TTY:
    """A terminal stand-in for the standard input and output (its own isatty answers; no real console)."""

    def __init__(self, out=None):
        self.out = out

    def isatty(self):
        return True

    def fileno(self):
        raise OSError('a stand-in')

    def write(self, s):
        return self.out.write(s) if self.out is not None else len(s)

    def flush(self):
        pass


def person(monkeypatch, answers):
    """A person at a terminal who gives these answers in turn; returns the questions asked and what was printed."""
    asked, printed = [], io.StringIO()
    queue = list(answers)

    def fake_input(prompt=''):
        asked.append(prompt)
        assert queue, f'one question too many: {prompt}'
        return queue.pop(0)

    monkeypatch.setattr(sys, 'stdin', TTY())
    monkeypatch.setattr(sys, 'stdout', TTY(printed))
    monkeypatch.setattr(builtins, 'input', fake_input)
    return asked, printed


def no_question(monkeypatch):
    def fake_input(prompt=''):
        raise AssertionError(f'a question was asked: {prompt}')
    monkeypatch.setattr(builtins, 'input', fake_input)


def trash_notes(home):
    out = []
    for root, dirs, files in os.walk(home / 'repos' / 'local'):
        out += [os.path.join(root, n) for n in files if n.endswith('.moved-from.txt')]
    return out


##########################################################################################

def test_the_setting_is_read_only_when_a_duplicate_is_met(home, monkeypatch):
    cm, first, second, f = setup(home)

    cm = CMeta(home=str(home))
    assert found(cm, 'alone')[1] == {same(f['alone'])}
    assert cm.repos.duplicate_uids is None                     # nothing met: nothing read

    r, paths = found(cm, 'same')
    assert r['return'] == 0 and paths == {same(f['same'])}     # warn, the default: the copy in the index
    assert cm.repos.duplicate_uids == 'warn'


def test_the_setting_from_the_config_default_and_the_variable_first(home, monkeypatch):
    cm, first, second, f = setup(home)
    config_default(cm, 'error')

    cm = CMeta(home=str(home))
    assert found(cm, 'same')[0]['return'] == 1 and cm.repos.duplicate_uids_mode() == 'error'

    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'warn')
    cm = CMeta(home=str(home))
    assert found(cm, 'same')[0]['return'] == 0 and cm.repos.duplicate_uids_mode() == 'warn'

    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'error')
    config_default(CMeta(home=str(home)), 'warn')
    cm = CMeta(home=str(home))
    assert cm.repos.duplicate_uids_mode() == 'error'


def test_error_refuses_the_duplicated_artifact_and_nothing_else(home, monkeypatch):
    cm, first, second, f = setup(home)
    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'error')
    cm = CMeta(home=str(home))

    for ref in ('same', UID_SAME, 'first:same', 'diff'):
        r, _ = found(cm, ref)
        assert r['return'] == 1, ref
        assert 'is in two folders' in r['error'] and 'cx repo duplicates --fix' in r['error'], ref

    r, _ = found(cm, 'same')
    assert str(f['same']) in r['error'] and str(f['same2']) in r['error']

    assert found(cm, 'alone')[1] == {same(f['alone'])}
    assert found(cm, UID_ALONE)[0]['return'] == 0

    # a left-out folder that no longer carries the UID is no case
    (f['skip2'] / '_cmeta.yaml').write_text(f'artifact: skip,ffffffffffffffff\ncategory: {LOG}\n', encoding='utf-8')
    assert found(cm, 'skip')[1] == {same(f['skip'])}


def test_error_makes_the_index_commands_fail_with_the_index_complete(home, monkeypatch, capsys):
    cm, first, second, f = setup(home)
    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'error')
    cm = CMeta(home=str(home))
    no_question(monkeypatch)

    r = access(cm, reindex=True, con=True, quiet=True)
    assert r['return'] == 1 and 'the setting duplicate_uids is "error"' in r['error'] and 'cx repo duplicates --fix' in r['error']
    assert len(r['duplicates']) == 4

    r = access(cm, category='repo', command='reindex', arg1='second', quiet=True)
    assert r['return'] == 1 and len(r['duplicates']) == 4

    # a repository plugged now: registered and indexed, the command fails for the UID it brings twice
    third = make_repo(home, 'third', '3333333333333333')
    artifact(third, 'alone-again', UID_ALONE)
    r = access(cm, category='repo', command='plug', arg1=str(third), quiet=True)
    assert r['return'] == 1 and 'duplicate_uids' in r['error']
    assert access(cm, category='repo', command='find', arg1='third')['return'] == 0

    # the index is complete: every other artifact is there
    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'warn')
    cm = CMeta(home=str(home))
    r = access(cm, category='log', command='find', arg1='*')
    assert {a['cmeta_ref_parts']['artifact_uid'] for a in r['artifacts']} == {UID_SAME, UID_DIFF, UID_KEEP, UID_SKIP, UID_ALONE}
    assert access(cm, reindex=True, quiet=True)['return'] == 0


def test_the_list_compares_the_copies(home):
    cm, first, second, f = setup(home)

    r = access(cm, category='repo', command='duplicates')
    assert r['return'] == 0

    by_uid = {d['uid']: d for d in r['duplicates']}
    assert set(by_uid) == {UID_SAME, UID_DIFF, UID_KEEP, UID_SKIP}

    d = by_uid[UID_SAME]
    assert d['identical'] and (same(d['kept']), same(d['left_out'])) == (same(f['same']), same(f['same2']))
    assert (d['kept_repo'], d['left_out_repo'], d['category']) == ('first', 'second', 'log')

    d = by_uid[UID_DIFF]
    assert not d['identical'] and set(d['changed']) == {'_cmeta.yaml', 'notes.txt'}
    assert d['only_in_kept'] == [] and d['only_in_left_out'] == []

    (f['skip2'] / 'extra.txt').write_text('x', encoding='utf-8')
    d = {d['uid']: d for d in access(cm, category='repo', command='duplicates')['duplicates']}[UID_SKIP]
    assert d['only_in_left_out'] == ['extra.txt'] and not d['identical']


def test_fix_does_what_each_answer_says(home, monkeypatch):
    cm, first, second, f = setup(home)

    # the UIDs in their order: same (Enter: the default "r" of identical copies), diff (n), keep (k), skip (s)
    asked, printed = person(monkeypatch, ['', 'n', 'k', 's'])
    r = access(cm, category='repo', command='duplicates', fix=True, con=True)
    assert r['return'] == 0, r.get('error')
    assert len(asked) == 4 and '[r]' in asked[0] and '[n]' in asked[1]

    actions = {x['uid']: x['action'] for x in r['settled']}
    assert actions == {UID_SAME: 'removed the left-out copy', UID_DIFF: 'a new UID for the left-out copy',
                       UID_KEEP: 'removed the copy in the index'}
    assert r['skipped'] == [UID_SKIP] and {d['uid'] for d in r['duplicates']} == {UID_SKIP}

    # r: the copy left out is in the trash, with a note of where it was
    assert not f['same2'].exists() and found(cm, 'same')[1] == {same(f['same'])}
    notes = trash_notes(home)
    assert len(notes) == 2 and any(str(f['same2']) in open(n, encoding='utf-8').read() for n in notes)

    # n: both stay, the copy left out under a new UID - its meta otherwise as it was
    new_uid = next(x['to'] for x in r['settled'] if x['uid'] == UID_DIFF)
    text = (f['diff2'] / '_cmeta.yaml').read_text(encoding='utf-8')
    assert text == f'artifact: diff-copy,{new_uid}\ncategory: {LOG}\ntags:\n- t\n'
    assert found(cm, 'diff')[1] == {same(f['diff'])} and found(cm, new_uid)[1] == {same(f['diff2'])}

    # k: the copy in the index went to the trash, the other one took its record
    assert not f['keep'].exists() and found(cm, UID_KEEP)[1] == {same(f['keep2'])}

    # s: as it was
    assert f['skip'].exists() and f['skip2'].exists()
    assert 'Settled: 3, skipped: 1' in printed.getvalue()


def test_fix_keeps_every_other_byte_of_the_meta(home, monkeypatch):
    cm, first, second, f = setup(home, with_duplicates=False)

    # a JSON meta with Windows line ends, and a YAML one with a byte order mark and a comment after the value
    crlf, bom = b'\r\n', b'\xef\xbb\xbf'
    metas = {'alone-json': ('_cmeta.json', b'{' + crlf + b'  "artifact": "alone-json,' + UID_ALONE.encode() + b'",' + crlf +
                                           b'  "category": "' + LOG.encode() + b'"' + crlf + b'}' + crlf),
             'alone-yaml': ('_cmeta.yaml', bom + b'artifact: alone-yaml,' + UID_ALONE.encode() + b'   # the copy' + crlf +
                                           b'category: ' + LOG.encode() + crlf)}
    for alias, (name, raw) in metas.items():
        folder = second / 'log' / alias
        folder.mkdir(parents=True)
        (folder / name).write_bytes(raw)
    assert access(cm, category='repo', command='reindex', arg1='second')['return'] == 0

    listed = access(cm, category='repo', command='duplicates')['duplicates']
    readable = {os.path.basename(d['left_out']) for d in listed}

    person(monkeypatch, ['n'] * len(listed))
    r = access(cm, category='repo', command='duplicates', fix=True, con=True)
    assert r['return'] == 0 and r['duplicates'] == [] and len(r['settled']) == len(listed)

    for x in r['settled']:
        alias = os.path.basename(x['folder'])
        name, raw = metas[alias]
        assert (second / 'log' / alias / name).read_bytes() == raw.replace(UID_ALONE.encode(), x['to'].encode()), alias

    assert 'alone-json' in readable


def test_fix_needs_a_person(home, monkeypatch):
    cm, first, second, f = setup(home)
    no_question(monkeypatch)

    r = access(cm, category='repo', command='duplicates', fix=True, con=True, quiet=True)
    assert r['return'] == 1 and 'terminal' in r['error'] and '--remove_identical' in r['error']

    monkeypatch.setattr(sys, 'stdin', io.StringIO(''))             # no terminal
    r = access(cm, category='repo', command='duplicates', fix=True, con=True)
    assert r['return'] == 1 and 'terminal' in r['error']
    assert f['same2'].exists()


def test_remove_identical_moves_only_identical_copies(home, monkeypatch):
    cm, first, second, f = setup(home)
    no_question(monkeypatch)

    r = access(cm, category='repo', command='duplicates', remove_identical=True, quiet=True)
    assert r['return'] == 0
    assert [x['uid'] for x in r['settled']] == [UID_SAME]
    assert {d['uid'] for d in r['duplicates']} == {UID_DIFF, UID_KEEP, UID_SKIP}
    assert not f['same2'].exists() and f['diff2'].exists() and f['keep2'].exists()
    assert found(cm, 'same')[1] == {same(f['same'])}


def test_the_offer_after_an_index_command(home, monkeypatch):
    cm, first, second, f = setup(home)

    # -q, or no terminal: nothing is asked (warn: the command succeeds)
    no_question(monkeypatch)
    monkeypatch.setattr(sys, 'stdin', TTY())
    assert access(cm, category='repo', command='reindex', arg1='second', con=True, quiet=True)['return'] == 0
    monkeypatch.setattr(sys, 'stdin', io.StringIO(''))
    assert access(cm, category='repo', command='reindex', arg1='second', con=True)['return'] == 0
    assert access(cm, reindex=True, con=True)['return'] == 0

    # a terminal: asked once; "no" changes nothing
    asked, printed = person(monkeypatch, [''])
    assert access(cm, category='repo', command='reindex', arg1='second', con=True)['return'] == 0
    assert len(asked) == 1 and 'Resolve them now (cx repo duplicates --fix)? [y/N]' in asked[0]
    assert f['same2'].exists()

    # "y": the questions of --fix, then the command goes on - with "error" it succeeds when nothing remains
    monkeypatch.setenv('CMETA_DUPLICATE_UIDS', 'error')
    cm = CMeta(home=str(home))
    asked, printed = person(monkeypatch, ['y', 'r', 'r', 'r', 'r'])
    r = access(cm, reindex=True, con=True)
    assert r['return'] == 0, r.get('error')
    assert len(asked) == 5
    assert access(cm, category='repo', command='duplicates')['duplicates'] == []
