"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

`cx protection protect` tells git that a sealed file is bytes: the line `*.fpk binary` in the file .gitattributes at
the root of the repository (docs/protected-repositories.md, section 1). Git guesses whether a file is text; a sealed
file that it took for text would have its line ends changed by a checkout where git is set to change them, and would
not open.

  - the first protect makes the file; a protect after it changes nothing;
  - a file that is there keeps every byte and gets the line at its end, once; a line that says it already is left
    as it is;
  - a name that is no plain file (a folder, a link) is left as it is, and said - the sealing does not hang on it;
  - the file is git's own: never sealed, not a file that waits in a sealed-only repository; an unprotect leaves it;
  - where git is installed: git itself says of a sealed file of the repository that it is binary.

Throwaway keys and made-up names only. Every command is a process of its own, in a cMeta home of its own.

    python -m pytest test_protected_git_attributes.py -q -p no:cacheprovider
"""

import errno
import importlib.util
import os
import pathlib
import shutil
import subprocess

import pytest


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, str(pathlib.Path(__file__).with_name(file)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


U = _load('protected_one_uid_helpers_g', 'test_protected_one_uid_two_folders.py')

KINDS = pytest.mark.parametrize('strict', [True, False], ids = ['sealed-only', 'protected'])
LINE = b'*.fpk binary\n'
SAID = 'tells git now that a sealed file is bytes'
LEFT = 'is no plain file, or could not be read or written'


def again(holder):
    """A protect by the holder after the first one: (exit code, the answer, what was said)."""
    return holder.answer('protection', 'protect', 'r-team', '--unattended')


@KINDS
def test_the_first_protect_makes_the_file_and_a_protect_after_it_changes_nothing(tmp_path, strict):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    team = folders['r-team']
    file = team / '.gitattributes'
    assert file.is_file() and file.read_bytes() == LINE, sorted(p.name for p in team.iterdir())
    # it is git's own file: not sealed, and no file that waits - in a sealed-only repository either
    assert not (team / '.gitattributes.fpk').exists()
    rc, a, said = holder.answer('protection', 'status', 'r-team', '--open', '--unattended')
    counts = a.get('status') or {}
    assert rc == 0 and not counts.get('waiting') and not counts.get('clear_beside_sealed') and not counts.get('not_listed'), counts

    stamp = file.stat().st_mtime_ns
    rc, a, said = again(holder)
    assert rc == 0 and a.get('git_attributes') == 'there' and a.get('sealed_now') == 0 and SAID not in said, (rc, a.get('git_attributes'), said[-400:])
    assert file.read_bytes() == LINE and file.stat().st_mtime_ns == stamp

    # a hand takes the file away: the next protect makes it again, and says so
    file.unlink()
    rc, a, said = again(holder)
    assert rc == 0 and a.get('git_attributes') == 'made' and SAID in said and file.read_bytes() == LINE, (rc, a.get('git_attributes'), said[-400:])

    # an unprotect leaves it, and the protect after it too
    rc, a, said = holder.answer('protection', 'unprotect', 'r-team', '--unattended')
    assert rc == 0 and file.read_bytes() == LINE, said[-400:]
    rc, a, said = again(holder)
    assert rc == 0 and a.get('git_attributes') == 'there' and file.read_bytes() == LINE, (rc, a.get('git_attributes'), said[-400:])
    # and what was sealed opens as before
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and h['names'] == [U.REAL], h['error']


@pytest.mark.parametrize('was', [b'*.png binary\n*.txt text', b'# the lines of a hand\r\n*.png binary\r\n', b'*.fpkx binary\n', b'x.fpk binary\n',
                                 b'*.fpk text\n', b'# *.fpk binary\n'],
                         ids = ['no line end at the end', 'line ends of Windows', 'another ending', 'one file', 'another word', 'a remark'])
def test_a_file_that_is_there_keeps_every_byte_and_gets_the_line_at_its_end_once(tmp_path, was):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = False)
    file = folders['r-team'] / '.gitattributes'
    file.write_bytes(was)
    rc, a, said = again(holder)
    want = was + (b'' if was.endswith(b'\n') else b'\n') + LINE
    assert rc == 0 and a.get('git_attributes') == 'added' and SAID in said and file.read_bytes() == want, (rc, a.get('git_attributes'), file.read_bytes())
    rc, a, said = again(holder)
    assert rc == 0 and a.get('git_attributes') == 'there' and file.read_bytes() == want, (rc, a.get('git_attributes'), file.read_bytes())
    # (nothing is left beside it)
    assert sorted(p.name for p in folders['r-team'].iterdir() if p.name.startswith('.gitattributes')) == ['.gitattributes']


@pytest.mark.parametrize('was', [b'*.fpk binary\n', b'*.fpk   binary -diff\n', b'# mine\r\n*.fpk\tbinary\r\n*.png binary', b'*.fpk -text binary'],
                         ids = ['the line', 'with more words', 'line ends of Windows and a tab', 'no line end at the end'])
def test_a_line_that_says_it_already_is_left_as_it_is(tmp_path, was):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = False)
    file = folders['r-team'] / '.gitattributes'
    file.write_bytes(was)
    stamp = file.stat().st_mtime_ns
    rc, a, said = again(holder)
    assert rc == 0 and a.get('git_attributes') == 'there' and SAID not in said and file.read_bytes() == was and file.stat().st_mtime_ns == stamp, \
        (rc, a.get('git_attributes'), file.read_bytes())


@KINDS
@pytest.mark.parametrize('what', ['a folder', 'a link to a file outside', 'a link to nothing'])
def test_a_name_that_is_no_plain_file_is_left_as_it_is_and_said(tmp_path, what, strict):
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = strict)
    team = folders['r-team']
    file = team / '.gitattributes'
    file.unlink()
    outside = tmp_path / 'outside.txt'
    outside.write_bytes(b'a file of somebody else, outside the repository\n')
    if what == 'a folder':
        file.mkdir()
    else:
        try:
            os.symlink(str(outside if what.endswith('outside') else tmp_path / 'nothing-there'), str(file))
        except (OSError, NotImplementedError):
            pytest.skip('no link can be made here')
    rc, a, said = again(holder)
    assert rc == 0 and 'git_attributes' in a and a['git_attributes'] is None and LEFT in said, (rc, a.get('git_attributes'), said[-500:])
    assert outside.read_bytes() == b'a file of somebody else, outside the repository\n' and not (tmp_path / 'nothing-there').exists()
    assert file.is_dir() if what == 'a folder' else os.path.islink(str(file))
    assert sorted(p.name for p in team.iterdir() if p.name.startswith('.gitattributes')) == ['.gitattributes']
    h = U.asked(holder, 'demo.person', 'load', uid)
    assert h['rc'] == 0 and h['names'] == [U.REAL], h['error']


def test_git_itself_says_of_a_sealed_file_that_it_is_binary(tmp_path):
    git = shutil.which('git')
    if not git:
        pytest.skip('no git on this machine')
    nobody, holder, folders, uid = U.made(tmp_path, 'warn', strict = False)
    team = folders['r-team']
    sealed = team / 'demo.person' / 'p1' / '_desc.yaml.fpk'
    assert sealed.is_file(), sorted(p.name for p in sealed.parent.iterdir())
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    (tmp_path / 'no-settings').write_bytes(b'')
    env.update({'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': str(tmp_path / 'no-settings'), 'HOME': str(tmp_path), 'USERPROFILE': str(tmp_path)})

    def run(*words):
        q = subprocess.run([git, '-C', str(team)] + list(words), stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, env = env)
        return q.returncode, q.stdout.decode('utf-8', 'replace')

    rc, said = run('init', '-q')
    assert rc == 0, said
    rc, said = run('check-attr', 'binary', 'text', 'diff', '--', 'demo.person/p1/_desc.yaml.fpk', 'demo.person/p1/_cmeta.json')
    lines = said.replace('\r\n', '\n').splitlines()
    assert rc == 0 and 'demo.person/p1/_desc.yaml.fpk: binary: set' in lines and 'demo.person/p1/_desc.yaml.fpk: text: unset' in lines \
        and 'demo.person/p1/_desc.yaml.fpk: diff: unset' in lines and 'demo.person/p1/_cmeta.json: binary: unspecified' in lines, said


############################################################ below the command: what the function does to an odd file
def beside(root):
    return sorted(p.name for p in root.iterdir())


@pytest.mark.parametrize('was', [b'\xff\xfe\x00 a line of another program\n*.png binary\n', b'*.png binary\n\x80\x81 no text at all',
                                 b'caf\xe9.txt text\r\n'],
                         ids = ['bytes that are no UTF-8', 'no text at its end', 'a name in another encoding'])
def test_a_file_that_is_no_utf_8_keeps_every_byte_and_gets_the_line_at_its_end_once(tmp_path, was):
    """A `.gitattributes` that another program wrote in another encoding, or that holds bytes that are no text: it
    is read as far as it reads, keeps every byte, and gets the line at its end - once."""
    from cmeta import protected as pr
    file = tmp_path / '.gitattributes'
    file.write_bytes(was)
    want = was + (b'' if was.endswith(b'\n') else b'\n') + LINE
    assert pr.git_attributes(str(tmp_path)) == 'added' and file.read_bytes() == want, file.read_bytes()
    assert pr.git_attributes(str(tmp_path)) == 'there' and file.read_bytes() == want, file.read_bytes()
    assert beside(tmp_path) == ['.gitattributes'], beside(tmp_path)


def test_a_file_that_may_not_be_written_is_left_as_it_is_and_nothing_is_tried(tmp_path, monkeypatch):
    """A read-only `.gitattributes`. Without the line: it is left as it is on every system - also where a replace
    asks the folder and not the file -, nothing is put in its place or beside it, and the answer says that nothing
    was done (None). With the line: 'there', as for any file."""
    import stat
    from cmeta import protected as pr
    file = tmp_path / '.gitattributes'
    file.write_bytes(b'*.png binary\n')
    os.chmod(str(file), stat.S_IREAD)
    tried, put = [], pr._put

    def watched(tmp, path):
        tried.append(os.path.basename(tmp))
        return put(tmp, path)

    monkeypatch.setattr(pr, '_put', watched)
    try:
        if os.access(str(file), os.W_OK):
            pytest.skip('this account writes a file that is read-only')
        got = pr.git_attributes(str(tmp_path))
        assert got is None and tried == [] and file.read_bytes() == b'*.png binary\n' and beside(tmp_path) == ['.gitattributes'], \
            (got, tried, beside(tmp_path))
        assert not os.access(str(file), os.W_OK)
        os.chmod(str(file), stat.S_IWRITE | stat.S_IREAD)
        file.write_bytes(b'*.png binary\n' + LINE)
        os.chmod(str(file), stat.S_IREAD)
        assert pr.git_attributes(str(tmp_path)) == 'there' and tried == [] and file.read_bytes() == b'*.png binary\n' + LINE
    finally:
        os.chmod(str(file), stat.S_IWRITE | stat.S_IREAD)


@pytest.mark.parametrize('what', ['the read', 'the replace', 'the replace, on a full disk', 'the temporary file, on a full disk'])
def test_a_file_that_the_system_refuses_to_read_or_to_replace_is_left_as_it_is_and_no_temporary_file_stays(tmp_path, monkeypatch, what):
    """The system refuses the read of the file, or the replace that would put the new file in its place - a right
    that is missing, or another error of the system: a full disk, at the replace or while the temporary file is
    written, which is then there (made-up refusals, which say that they fired): the answer is None - nothing hangs
    on it -, the file is as it was, and no temporary file is left beside it."""
    from cmeta import protected as pr
    file = tmp_path / '.gitattributes'
    file.write_bytes(b'*.png binary\n')
    fired = []

    def error(name):
        if what.endswith('on a full disk'):
            return OSError(errno.ENOSPC, 'a made-up full disk', str(name))
        return PermissionError(13, 'a made-up refusal', str(name))

    with monkeypatch.context() as m:
        if what.startswith('the replace'):
            def refuse(tmp, path):
                fired.append(os.path.basename(tmp))
                raise error(path)

            m.setattr(pr, '_put', refuse)
        else:
            real = pr.builtins.open
            mode = 'xb' if what.startswith('the temporary file') else 'rb'

            def refuse(name, *args, **kwargs):
                base = os.path.basename(str(name))
                if (list(args[:1]) or [kwargs.get('mode', 'r')])[0] == mode and \
                        (base == '.gitattributes' if mode == 'rb' else base.startswith('.gitattributes.tmp-')):
                    fired.append(base)
                    if mode == 'xb':
                        real(name, *args, **kwargs).close()       # (the temporary file is made, then the disk is full)
                    raise error(name)
                return real(name, *args, **kwargs)

            m.setattr(pr.builtins, 'open', refuse)
        got = pr.git_attributes(str(tmp_path))
    assert got is None and len(fired) == 1 and fired[0].startswith('.gitattributes'), (got, fired)
    assert file.read_bytes() == b'*.png binary\n' and beside(tmp_path) == ['.gitattributes'], beside(tmp_path)
