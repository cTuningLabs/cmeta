"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

The progress of a run of the index without --verbose (2026-12-14): at a console it says nothing more than its first
line for INDEX_PROGRESS_AFTER_SECONDS, and a run that takes longer shows from then on everything --verbose shows -
the lines of its first seconds first, then every line and (on a terminal) the bars. A shorter run, a run without a
console and a run with --verbose are as they were.

The helper (repos._IndexProgress) is tested with a clock of its own, a run of the index in a fresh <CMETA_HOME> in
tmp_path with the seconds of silence set to 0 or to an hour: nothing sleeps.
"""

import io
import os
import sys

import pytest

from cmeta import CMeta
from cmeta import repos as repos_module
from cmeta.repos import _IndexProgress


class Clock:
    """A clock that a test moves."""

    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def progress(con = True, verbose = False, bars = False):
    clock = Clock()
    return _IndexProgress(con = con, verbose = verbose, after = 3, now = clock, bars = bars), clock


def test_a_run_says_nothing_for_three_seconds_then_the_lines_kept_and_everything_after(capsys):
    p, clock = progress()

    p.say('first')
    clock.t += 2.9
    p.say('second')
    assert capsys.readouterr().out == ''

    clock.t += 0.2
    p.say('third')
    p.say('fourth')
    assert capsys.readouterr().out.splitlines() == ['first', 'second', 'third', 'fourth']


def test_the_closing_lines_of_a_run_that_was_short_are_never_shown(capsys):
    p, clock = progress()

    p.say('a line')
    clock.t += 10
    p.say('the number of artifacts', final = True)        # the run ends now: no reason to show its progress
    assert capsys.readouterr().out == '' and not p.shown


def test_the_closing_lines_of_a_long_run_are_shown(capsys):
    p, clock = progress()

    p.say('a line')
    clock.t += 3
    p.say('another line')
    p.say('the number of artifacts', final = True)
    assert capsys.readouterr().out.splitlines() == ['a line', 'another line', 'the number of artifacts']


def test_verbose_shows_everything_at_once_and_no_console_shows_nothing(capsys):
    p, _ = progress(verbose = True)
    p.say('at once')
    p.say('closing', final = True)
    assert capsys.readouterr().out.splitlines() == ['at once', 'closing']

    p, clock = progress(con = False)
    p.say('kept nowhere')
    clock.t += 60
    p.say('still nothing')
    assert list(p.steps([1, 2, 3], desc = 'steps')) == [1, 2, 3]
    assert capsys.readouterr().out == '' and p.kept == []


def test_a_loop_shows_the_lines_kept_then_a_bar_from_the_step_where_the_run_became_long(capsys):
    p, clock = progress(bars = True)
    p.say('    Processing category log ...')

    seen = []
    for item in p.steps(list(range(10)), desc = 'Indexing artifacts'):
        seen.append(item)
        clock.t += 0.5                                     # 3 s after the start at the 7th step

    out = capsys.readouterr().out
    assert seen == list(range(10))
    assert out.startswith('    Processing category log ...\n')
    assert 'Indexing artifacts' in out and '10/10' in out
    assert ' 0/10' not in out and ' 5/10' not in out    # the steps before it are counted, never drawn


def test_a_loop_without_a_terminal_shows_the_lines_and_no_bar(capsys):
    p, clock = progress(bars = False)
    p.say('    Processing category log ...')

    for _ in p.steps(list(range(10)), desc = 'Indexing artifacts'):
        clock.t += 0.5

    assert capsys.readouterr().out.splitlines() == ['    Processing category log ...']


def test_a_loop_that_ends_early_closes_its_bar(capsys):
    p, clock = progress(bars = True)
    clock.t += 5

    for item in p.steps(list(range(10)), desc = 'Indexing artifacts'):
        if item == 3:
            break

    out = capsys.readouterr().out
    assert 'Indexing artifacts' in out and out.endswith('\n')


class ClosedAfter:
    """An output that takes a few writes and then is gone, as a pipe whose reader ended (cx --reindex | head -1)."""

    def __init__(self, writes):
        self.left = writes
        self.text = ''
        self.encoding = 'utf-8'

    def write(self, text):
        if self.left <= 0:
            raise BrokenPipeError(32, 'Broken pipe')
        self.left -= 1
        self.text += text
        return len(text)

    def flush(self):
        if self.left <= 0:
            raise BrokenPipeError(32, 'Broken pipe')

    def isatty(self):
        return False


def test_an_output_that_is_gone_stops_the_progress_and_nothing_else(monkeypatch):
    out = ClosedAfter(2)                                   # one line: the text and its new line
    monkeypatch.setattr(sys, 'stdout', out)

    p, clock = progress()
    p.say('first')
    clock.t += 5
    p.say('second')                                        # the kept line goes out, then the output is gone
    p.say('third')
    assert list(p.steps([1, 2, 3], desc = 'steps')) == [1, 2, 3]

    assert p.broken and out.text == 'first\n'


def test_a_character_the_output_cannot_encode_is_written_as_an_escape(monkeypatch):
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding = 'ascii', errors = 'strict', newline = '\n')
    monkeypatch.setattr(sys, 'stdout', out)

    p, _ = progress(verbose = True)
    p.say('  Processing repo in C:\\\u0444\u0430\u0439\u043b\u044b ...')
    p.say('next')
    out.flush()

    assert raw.getvalue() == b'  Processing repo in C:\\\\u0444\\u0430\\u0439\\u043b\\u044b ...\nnext\n' and not p.broken


######################################################################################################################
# A run of the index

@pytest.fixture()
def cm(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE'):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv('CMETA_HOME', str(tmp_path / 'home'))
    cm = CMeta(home=str(tmp_path / 'home'))

    # a repository with a few artifacts of the log category
    repo = tmp_path / 'extra' / 'progress-repo'
    repo.mkdir(parents=True)
    (repo / '_cmr.yaml').write_text('artifact: progress-repo,7d1e2a3b4c5d6e7f\n', encoding='utf-8')
    for i in range(5):
        artifact = repo / 'log' / f'entry-{i}'
        artifact.mkdir(parents=True)
        (artifact / '_cmeta.yaml').write_text(f'artifact: entry-{i},{i:016x}\ncategory: log,487a7639093a4685\n', encoding='utf-8')

    r = cm.access({'category': 'repo', 'command': 'plug', 'arg1': str(repo), 'con': False})
    assert r['return'] == 0, r
    return cm


def reindex(cm, capsys, **flags):
    capsys.readouterr()
    r = cm.access(dict({'reindex': True, 'con': True}, **flags))
    assert r['return'] == 0, r
    return capsys.readouterr().out


def without_bars(out):
    """The lines of an output without the bars that --verbose draws at a console (and the empty lines they leave
    when the output is no terminal) and without the time the run took."""
    lines = []

    for line in out.splitlines():
        if 'Indexing artifacts:' in line or 'Recording index file:' in line or line.strip() == '':
            continue
        lines.append('Indexing time: (the time)' if line.startswith('Indexing time:') else line)

    return lines


def test_a_short_run_says_its_first_line_only(cm, capsys, monkeypatch):
    monkeypatch.setattr(repos_module, 'INDEX_PROGRESS_AFTER_SECONDS', 3600)

    out = reindex(cm, capsys)
    assert out.splitlines()[0] == 'Reindexing all repos - it can take some time ...'
    assert 'Index path:' not in out and 'Indexing artifacts ...' not in out and 'Number of index artifacts' not in out


def test_a_long_run_shows_what_verbose_shows(cm, capsys, monkeypatch):
    monkeypatch.setattr(repos_module, 'INDEX_PROGRESS_AFTER_SECONDS', 0)

    late = without_bars(reindex(cm, capsys))
    verbose = without_bars(reindex(cm, capsys, verbose=True))

    # (a run long from its start shows every line as --verbose does, in its order; one that becomes long later says
    # its first line at once and the line of = with the lines kept)
    assert late == verbose
    assert verbose[:2] == ['=' * 40, 'Reindexing all repos - it can take some time ...']

    assert any(line.startswith('Index path:') for line in late)
    assert '    Processing category log ...' in late
    assert any(line.startswith('Number of index artifacts:') for line in late)


def test_a_run_without_a_console_shows_nothing(cm, capsys, monkeypatch):
    monkeypatch.setattr(repos_module, 'INDEX_PROGRESS_AFTER_SECONDS', 0)

    capsys.readouterr()
    r = cm.access({'reindex': True, 'con': False})
    assert r['return'] == 0, r
    assert capsys.readouterr().out == ''


def number(out, label):
    """The number of a closing line of the index ("Number of index artifacts: 7")."""
    lines = [line for line in out.splitlines() if line.startswith(label + ':')]
    assert len(lines) == 1, out
    return int(lines[0].split(':')[1])


def test_an_incremental_run_counts_the_index_as_a_full_rebuild_does(cm, capsys, monkeypatch):
    """An incremental run said the artifacts it read plus every record of the index (32,002 in an index of 24,002):
    it says the records of the index, as a full rebuild does, and the artifacts it read apart."""
    monkeypatch.setattr(repos_module, 'INDEX_PROGRESS_AFTER_SECONDS', 0)

    full = number(reindex(cm, capsys), 'Number of index artifacts')

    capsys.readouterr()
    r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': 'progress-repo', 'con': True})
    assert r['return'] == 0, r
    out = capsys.readouterr().out

    assert number(out, 'Number of index artifacts') == full
    assert number(out, 'Artifacts indexed by this run') == 5


def test_a_long_reindex_of_a_category_shows_the_progress_of_its_scan(cm, capsys, monkeypatch, tmp_path):
    """cx <category> reindex of a whole category reads every folder of the category first: at a console a long
    scan shows its progress as the index does."""
    repo = os.path.normpath(str(tmp_path / 'extra' / 'progress-repo'))

    monkeypatch.setattr(repos_module, 'INDEX_PROGRESS_AFTER_SECONDS', 3600)
    capsys.readouterr()
    r = cm.access({'category': 'log', 'command': 'reindex', 'con': True})
    assert r['return'] == 0, r
    out = capsys.readouterr().out
    assert 'Processing' not in out and out.count('Reindexed log ') == 5

    monkeypatch.setattr(repos_module, 'INDEX_PROGRESS_AFTER_SECONDS', 0)
    r = cm.access({'category': 'log', 'command': 'reindex', 'con': True})
    assert r['return'] == 0, r
    lines = capsys.readouterr().out.splitlines()
    assert f'  Processing repo in {repo} ...' in lines and '    Processing category log ...' in lines
    assert len([line for line in lines if line.startswith('Reindexed log ')]) == 5

    # without a console: nothing but the answer
    r = cm.access({'category': 'log', 'command': 'reindex', 'con': False})
    assert r['return'] == 0 and len(r['artifacts']) == 5, r
    assert capsys.readouterr().out == ''


def test_a_run_whose_output_is_gone_still_builds_the_index(cm, capsys, monkeypatch):
    """cx --reindex | head -1: the reader takes the first line and ends. The progress stops; the index is built."""
    monkeypatch.setattr(repos_module, 'INDEX_PROGRESS_AFTER_SECONDS', 0)
    capsys.readouterr()

    out = ClosedAfter(4)                                   # two lines
    monkeypatch.setattr(sys, 'stdout', out)
    r = cm.access({'reindex': True, 'con': True})
    monkeypatch.undo()

    assert r['return'] == 0, r
    assert out.text.splitlines() == ['=' * 40, 'Reindexing all repos - it can take some time ...']

    r = cm.access({'category': 'log', 'command': 'find', 'arg1': 'entry-3', 'con': False})
    assert r['return'] == 0 and len(r['artifacts']) == 1, r


def test_a_long_reindex_of_one_repository_shows_its_progress(cm, capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(repos_module, 'INDEX_PROGRESS_AFTER_SECONDS', 0)

    capsys.readouterr()
    r = cm.access({'category': 'repo', 'command': 'reindex', 'arg1': 'progress-repo', 'con': True})
    assert r['return'] == 0, r

    out = capsys.readouterr().out
    assert 'Indexing artifacts ...' in out and '    Processing category log ...' in out
    assert os.path.normpath(str(tmp_path / 'extra' / 'progress-repo')) in out
