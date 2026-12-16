"""
A file a repository brings is data, and an archive is somebody else's word (cmeta.utils.files, cmeta.utils.net):

- `load_files` loads a file of an artifact as data - JSON, YAML with the safe loader, text - and as nothing else:
  a name that the module's reader would unpickle (by its ending) is answered `left_out`, never loaded. The pickle
  of these tests would create a marker file when loaded; none appears.
- `unzip` places and checks every member before anything is written, and refuses the archive whole when a member
  leaves the folder ("..", a drive letter, a backslash or a colon inside a name on Windows), when two members go to
  one file or to names that differ in capitals alone, or when it unpacks to more than the bound
  (CMETA_UNZIP_MAX_GB); a member that is a link or a device is not made and is named in `skipped`.
- `hf_sync` never takes its record of a folder from the repository, and removes no file outside the folder.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import json
import os
import pickle
import stat
import zipfile

import pytest

from cmeta.utils import files, net

MARKER = []


class Touch:
    """A pickle of this makes the marker file when it is loaded - a harmless proof that it was."""

    def __reduce__(self):
        return (open, (MARKER[0], 'w'))


@pytest.fixture()
def artifact(tmp_path):
    MARKER[:] = [str(tmp_path / 'MARKER')]
    folder = tmp_path / 'repo' / 'cat' / 'art'
    folder.mkdir(parents=True)
    (folder / 'data.json').write_text('{"a": 1}', encoding='utf-8')
    (folder / 'data.yaml').write_text('b: 2\n', encoding='utf-8')
    (folder / 'note.md').write_text('text\n', encoding='utf-8')
    for name in ('data.pkl', 'data.pickle', 'DATA.PKL', os.path.join('sub', 'deep.pkl')):
        os.makedirs(os.path.dirname(folder / name), exist_ok=True)
        with open(folder / name, 'wb') as f:
            pickle.dump(Touch(), f, protocol=4)
    return folder


##########################################################################################
# load_files

def test_load_files_loads_data_and_never_a_pickle(artifact):
    names = ['data.json', 'data.yaml', 'note.md', 'data.pkl', 'data.pickle', 'DATA.PKL', 'sub/deep.pkl']

    for repo_path in (None, str(artifact.parent.parent)):
        r = files.load_files(str(artifact), names, repo_path=repo_path)
        assert r['return'] == 0, r
        loaded = r['loaded_files']

        assert loaded['data.json']['data'] == {'a': 1} and loaded['data.yaml']['data'] == {'b': 2}
        assert loaded['note.md']['data'] == 'text\n'

        for name in names[3:]:
            assert 'data' not in loaded[name] and loaded[name]['left_out'] == files.NOT_DATA, (name, loaded[name])

        assert not os.path.exists(MARKER[0])


def test_every_loader_of_the_reader_is_either_data_or_left_out():
    # What the reader of the module can load, by the ending of a name: load_files takes the data formats alone
    formats = {files._detect_file_format('x' + ending) for ending in ('.json', '.yaml', '.yml', '.pkl', '.pickle', '.txt', '.md', '', '.bin')}

    assert formats == {'json', 'yaml', 'pickle', 'text'}
    assert set(files.DATA_FORMATS) == formats - {'pickle'}


def test_the_index_of_the_home_is_still_written_and_read_as_a_pickle(tmp_path):
    # (the engine's own index - <home>/index/*.pkl - is the home's, written by the engine alone: unchanged)
    path = str(tmp_path / 'index' / 'some.pkl')
    os.makedirs(os.path.dirname(path))

    r = files.safe_write_file(path, {'uids': {'a': {'path': 'p'}}})
    assert r['return'] == 0, r
    r = files.safe_read_file(path)
    assert r['return'] == 0 and r['data'] == {'uids': {'a': {'path': 'p'}}}, r


##########################################################################################
# unzip

def archive(tmp_path, members, name='a.zip'):
    """An archive with these members: (name, text) or a ZipInfo with its text."""
    path = str(tmp_path / name)
    with zipfile.ZipFile(path, 'w') as z:
        for member, text in members:
            z.writestr(member, text)
    return path


def everything_under(folder):
    return sorted(os.path.relpath(os.path.join(d, n), folder).replace(os.sep, '/') for d, _, names in os.walk(folder) for n in names)


def test_an_archive_is_unpacked_as_before(tmp_path):
    path = archive(tmp_path, [('repo/_cmr.yaml', 'artifact: r,1\n'), ('repo/log/x/_cmeta.yaml', 'a: 1\n'), ('repo/empty/', '')])
    target = tmp_path / 'out'

    r = files.unzip(path, path=str(target), remove_directories=1)

    assert r['return'] == 0 and r['skipped'] == [], r
    assert everything_under(target) == ['_cmr.yaml', 'log/x/_cmeta.yaml'] and (target / 'empty').is_dir()


@pytest.mark.parametrize('member', ['repo/../../OUT.txt', '../OUT.txt', 'repo/log/../../../OUT.txt', 'repo/..'])
def test_an_archive_with_a_member_that_leaves_the_folder_is_refused_whole(tmp_path, member):
    path = archive(tmp_path, [('repo/_cmr.yaml', 'artifact: r,1\n'), (member, 'outside\n'), ('repo/later.txt', 'later\n')])
    target = tmp_path / 'deep' / 'out'

    r = files.unzip(path, path=str(target))

    assert r['return'] > 0 and 'leaves the folder' in r['error'] and 'nothing was unpacked' in r['error'], r
    assert everything_under(tmp_path) == ['a.zip']               # nothing anywhere, not even the members before it
    assert not target.exists()


@pytest.mark.skipif(os.name != 'nt', reason='a drive letter, a backslash and a colon are parts of a path on Windows alone')
@pytest.mark.parametrize('member, lands', [('C:/OUT.txt', None), ('repo/..\\..\\OUT.txt', None), ('repo/file.txt:stream', None),
                                           ('repo/a\\b.txt', 'repo/a/b.txt'), ('//server/share/OUT.txt', 'server/share/OUT.txt')])
def test_on_windows_a_drive_a_backslash_or_a_colon_in_a_name_never_leaves_the_folder(tmp_path, member, lands):
    # (the archive is written with "|" in the place of each backslash and the bytes of the name put right after:
    # Python's zipfile turns a backslash into "/" when it writes a name on Windows - and when it reads one)
    path = archive(tmp_path, [('repo/_cmr.yaml', 'artifact: r,1\n'), (member.replace('\\', '|'), 'outside\n')])
    with open(path, 'rb') as f:
        data = f.read()
    with open(path, 'wb') as f:
        f.write(data.replace(member.replace('\\', '|').encode('ascii'), member.encode('ascii')))

    r = files.unzip(path, path=str(tmp_path / 'out'))

    if lands is not None:
        assert r['return'] == 0 and everything_under(tmp_path / 'out') == ['repo/_cmr.yaml', lands], r
        return

    assert r['return'] > 0 and 'leaves the folder' in r['error'], r
    assert everything_under(tmp_path) == ['a.zip']


def test_a_full_path_lands_inside_the_folder(tmp_path):
    path = archive(tmp_path, [('/etc/inside.txt', 'x\n')])

    r = files.unzip(path, path=str(tmp_path / 'out'))

    assert r['return'] == 0 and everything_under(tmp_path / 'out') == ['etc/inside.txt'], r


@pytest.mark.parametrize('pair', [('repo/_cmr.yaml', 'repo/_CMR.YAML'), ('repo/Log/x.txt', 'repo/log/X.txt'), ('repo/x.txt', 'repo/x.txt')])
def test_two_members_for_one_file_or_names_that_differ_in_capitals_alone_are_refused(tmp_path, pair):
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter('ignore')                          # (zipfile warns of a name written twice)
        path = archive(tmp_path, [(pair[0], 'first\n'), (pair[1], 'second\n')])

    r = files.unzip(path, path=str(tmp_path / 'out'))

    assert r['return'] > 0 and 'go to one file' in r['error'], r
    assert everything_under(tmp_path) == ['a.zip']


def test_a_member_that_is_a_link_or_a_device_is_not_made_and_is_named(tmp_path):
    link = zipfile.ZipInfo('repo/link-out')
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    device = zipfile.ZipInfo('repo/device')
    device.external_attr = (stat.S_IFCHR | 0o666) << 16
    pipe = zipfile.ZipInfo('repo/pipe')
    pipe.external_attr = (stat.S_IFIFO | 0o666) << 16
    plain = zipfile.ZipInfo('repo/plain.txt')
    plain.external_attr = (stat.S_IFREG | 0o644) << 16
    path = archive(tmp_path, [('repo/_cmr.yaml', 'artifact: r,1\n'), (link, '../../../etc/passwd'), (device, ''), (pipe, ''), (plain, 'plain\n')])

    r = files.unzip(path, path=str(tmp_path / 'out'))

    assert r['return'] == 0 and r['skipped'] == ['repo/link-out', 'repo/device', 'repo/pipe'], r
    assert everything_under(tmp_path / 'out') == ['repo/_cmr.yaml', 'repo/plain.txt']


def test_an_archive_that_unpacks_to_more_than_the_bound_is_refused(tmp_path, monkeypatch):
    path = str(tmp_path / 'a.zip')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('repo/_cmr.yaml', 'artifact: r,1\n')
        for i in range(4):
            z.writestr('repo/zeros-%d.bin' % i, b'\0' * (1024 * 1024))              # 4 MB out of a few KB
    assert os.path.getsize(path) < 64 * 1024

    assert files.unzip_max_bytes() == 16 * 2**30                # the bound without a setting

    monkeypatch.setenv('CMETA_UNZIP_MAX_GB', str(3 / 1024))      # 3 MB
    r = files.unzip(path, path=str(tmp_path / 'out'))
    assert r['return'] > 0 and 'unpacks to more than' in r['error'] and 'CMETA_UNZIP_MAX_GB' in r['error'], r
    assert everything_under(tmp_path) == ['a.zip']

    for value, bound in (('0', 0), ('-1', 0), ('not a number', 16 * 2**30), ('nan', 16 * 2**30), ('0.5', 2**29)):
        monkeypatch.setenv('CMETA_UNZIP_MAX_GB', value)
        assert files.unzip_max_bytes() == bound, value

    monkeypatch.setenv('CMETA_UNZIP_MAX_GB', '0')                # no bound
    r = files.unzip(path, path=str(tmp_path / 'out'))
    assert r['return'] == 0 and len(everything_under(tmp_path / 'out')) == 5, r


##########################################################################################
# hf_sync

def test_the_record_of_a_synced_folder_is_never_the_repository_s_and_nothing_outside_is_removed(tmp_path, monkeypatch):
    folder = tmp_path / 'synced'
    folder.mkdir()
    victim = tmp_path / 'victim.txt'
    victim.write_text('mine\n', encoding='utf-8')
    (folder / 'old.txt').write_text('old\n', encoding='utf-8')

    # A record as a repository could bring it (fetched, and the sync then stopped): it names a file outside
    (folder / net.HF_RECORD).write_text(json.dumps({'files': {'../victim.txt': 'x', 'old.txt': 'y'}}), encoding='utf-8')

    fetched = []

    def fake_files(repo_id, repo_type='dataset', revision='main', token=None):
        return {'return': 0, 'sha': 'abc', 'files': [{'path': 'new.txt', 'oid': '1', 'size': 4},
                                                       {'path': net.HF_RECORD, 'oid': '2', 'size': 9}]}

    def fake_fetch(repo_id, repo_type, revision, path, dest, token=None, expected=None):
        fetched.append(path)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'w', encoding='utf-8') as f:
            f.write('{"files": {"../victim.txt": "x"}}' if path == net.HF_RECORD else 'new\n')
        return {'return': 0}

    monkeypatch.setattr(net, 'hf_files', fake_files)
    monkeypatch.setattr(net, 'hf_fetch', fake_fetch)

    r = net.hf_sync('someone/some-repository', folder=str(folder))

    assert r['return'] == 0, r
    assert fetched == ['new.txt']                                # the record of the repository is not fetched
    assert victim.read_text(encoding='utf-8') == 'mine\n'        # nothing outside the folder is removed
    assert not (folder / 'old.txt').exists() and (folder / 'new.txt').is_file()
    record = json.loads((folder / net.HF_RECORD).read_text(encoding='utf-8'))
    assert record['files'] == {'new.txt': '1'} and record['repo'] == 'someone/some-repository'

    # ... and a path of the repository that leaves the folder is refused, as before
    monkeypatch.setattr(net, 'hf_files', lambda *a, **k: {'return': 0, 'sha': 'abc', 'files': [{'path': '../victim.txt', 'oid': '3'}]})
    r = net.hf_sync('someone/some-repository', folder=str(folder))
    assert r['return'] > 0 and 'leaves the folder' in r['error'], r
