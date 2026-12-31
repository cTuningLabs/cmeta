"""
`cx --version` when the site that says the latest version of cMeta does not answer (2026-12-14): the version,
the home and the installation are printed as always, a warning of one line says that the latest version could not be asked
for (the reason with -v, in the answer and in the log), and the command succeeds. Before, it failed ("Accessing latest version info failed", exit 1) for the minute
cTuning.ai restarted. Nothing here asks the network: the call to the site is replaced.
"""

import pytest

from cmeta import CMeta
from cmeta.utils import net


@pytest.fixture()
def cm(tmp_path, monkeypatch):
    for var in ('CMETA_HOME', 'CMETA_HOME2', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CMETA_DEBUG', 'CMETA_VERBOSE', 'CMETA_LOG', 'CMETA_LOG_FILE'):
        monkeypatch.delenv(var, raising=False)
    return CMeta(home=str(tmp_path / 'home'))


@pytest.mark.parametrize('verbose', [False, True])
def test_the_version_is_said_and_the_command_succeeds_when_the_site_does_not_answer(cm, monkeypatch, capsys, verbose):
    asked = []

    def down(**words):
        asked.append(words)
        return {'return': 1, 'error': 'API request to https://cTuning.ai/api/v1 failed: 503 Server Error'}

    monkeypatch.setattr(net, 'access_api', down)
    capsys.readouterr()
    r = cm.access({'version': True, 'con': True, **({'verbose': True} if verbose else {})})
    out = capsys.readouterr()

    assert r['return'] == 0, r
    assert asked and asked[0]['params'] == {'command': 'get-last-cmeta-version'}
    assert r['version'] and 'last_cmeta_version' not in r and 'requires_update' not in r
    assert r['last_cmeta_version_error'] == 'API request to https://cTuning.ai/api/v1 failed: 503 Server Error'
    lines = out.out.splitlines()
    assert any(line.startswith('cMeta version ') for line in lines), out.out
    said = 'cMeta warning: the latest version of cMeta could not be asked for'
    if verbose:
        assert lines[-2:] == [said, '  API request to https://cTuning.ai/api/v1 failed: 503 Server Error'], out.out
    else:
        assert lines[-1] == said + ' - use -v to see more info' and '503' not in out.out, out.out
    assert 'up-to-date' not in out.out and 'outdated' not in out.out
    assert out.err == ''


def test_the_answer_of_the_site_is_said_as_before(cm, monkeypatch, capsys):
    monkeypatch.setattr(net, 'access_api', lambda **words: {'return': 0, 'response': {'return': 0, 'last_cmeta_version': '0.0.1'}})
    capsys.readouterr()
    r = cm.access({'version': True, 'con': True})
    out = capsys.readouterr()
    assert r['return'] == 0 and r['last_cmeta_version'] == '0.0.1' and 'last_cmeta_version_error' not in r, r
    assert 'Your cMeta version is up-to-date!' in out.out and 'cMeta warning' not in out.out and out.err == ''
