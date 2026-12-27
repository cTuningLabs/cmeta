"""
A home pays little for repositories that are not protected.

To know which repositories of a home are protected, the engine looks at every plugged folder once per process (and
again when the home's list or a folder's `_cmr.yaml` changes). A repository is protected there when its folder holds
a key file (`_cmr.protected.fpk`) AND its `_cmr.yaml` holds the block `protected:`. Reading and parsing a
`_cmr.yaml` costs many times what asking for a file costs, and a home has many repositories and few protected ones -
or none. So a folder is asked for its key file first, and its `_cmr.yaml` is parsed only when one is there.

Here: no cMeta home and no key that opens anything - folders with made-up names and UIDs and a list of the test's
own, looked at as the engine looks at a home's list. The parses are counted.

Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.
"""

import json
import os

import yaml

from cmeta import protected as pr

PLAIN = 30


def folder(box, name, uid, block = False, key_file = False):
    p = box / name
    p.mkdir(parents = True)
    text = 'artifact: %s,%s\ncategory: repo,f4f792ab40c7498f\n' % (name, uid)
    if block:
        text += 'protected:\n  for:\n  - a-made-up-reader\n'
    (p / '_cmr.yaml').write_text(text, encoding = 'utf-8')
    if key_file:
        (p / pr.KEY_FILE).write_bytes(b'what a key file holds is not asked here\n')
    return p


def made(box):
    """Thirty plain repositories and three more: one with the block and a key file (protected), one with the block
    and no key file, one with a key file and no block. The list names each with the name it was registered with."""
    folders = [folder(box, 'r-%02d' % i, '%016x' % (0x7c00000000000000 + i)) for i in range(PLAIN)]
    both = folder(box, 'r-both', '1a2b3c4d5e6f7081', block = True, key_file = True)
    block_alone = folder(box, 'r-block-alone', '2b3c4d5e6f708192', block = True)
    key_alone = folder(box, 'r-key-alone', '3c4d5e6f70819203', key_file = True)
    folders += [both, block_alone, key_alone]
    listed = {}
    for p in folders:
        name = yaml.safe_load((p / '_cmr.yaml').read_text(encoding = 'utf-8'))['artifact']
        listed[str(p)] = {'meta': {'registered': name}}
    lst = box / 'repos.json'
    lst.write_text(json.dumps(listed, indent = 2), encoding = 'utf-8')
    return lst, both, block_alone, key_alone


def counted(monkeypatch):
    """Every parse of a folder's _cmr.yaml by the look, counted: the folders that were parsed."""
    parsed = []
    real = pr._read_cmr

    def read_cmr(path):
        parsed.append(os.path.basename(str(path)))
        return real(path)

    monkeypatch.setattr(pr, '_read_cmr', read_cmr)
    return parsed


def as_a_slow_look_says(lst):
    """The protected repositories of a list, asked the long way: every folder's file parsed, then the key file."""
    out = set()
    for p in json.loads(lst.read_text(encoding = 'utf-8')):
        meta = yaml.safe_load(open(os.path.join(p, '_cmr.yaml'), encoding = 'utf-8').read())
        if isinstance(meta.get('protected'), dict) and os.path.isfile(os.path.join(p, pr.KEY_FILE)):
            out.add(os.path.abspath(p))
    return out


def test_only_a_folder_with_a_key_file_has_its_cmr_yaml_parsed(tmp_path, monkeypatch):
    lst, both, block_alone, key_alone = made(tmp_path)
    parsed = counted(monkeypatch)

    rows = pr._Home(str(lst)).look()

    # the count says that it counted: the two folders that hold a key file were parsed - and no other of the 33
    assert sorted(parsed) == ['r-both', 'r-key-alone'], parsed
    # ... and the answer is the one of the long way: one protected repository
    assert set(r['root'] for r in rows) == as_a_slow_look_says(lst) == {os.path.abspath(str(both))}
    row = rows[0]
    assert (row['alias'], row['uid'], row['registered'], row['strange']) == ('r-both', '1a2b3c4d5e6f7081', '1a2b3c4d5e6f7081', False)


def test_a_home_with_no_key_file_parses_nothing(tmp_path, monkeypatch):
    folders = [folder(tmp_path, 'r-%02d' % i, '%016x' % (0x7d00000000000000 + i), block = (i == 3)) for i in range(12)]
    lst = tmp_path / 'repos.json'
    lst.write_text(json.dumps({str(p): {} for p in folders}), encoding = 'utf-8')
    parsed = counted(monkeypatch)

    home = pr._Home(str(lst))
    assert home.look() == [] and parsed == []
    # (the hook is in place: asked by hand, it counts)
    assert pr._read_cmr(str(folders[3]))[2] is not None and parsed == ['r-03']


def test_a_folder_that_becomes_protected_is_a_row_at_the_next_look(tmp_path, monkeypatch):
    lst, both, block_alone, key_alone = made(tmp_path)
    home = pr._Home(str(lst))
    assert [r['alias'] for r in home.look()] == ['r-both']

    # the key file comes, and the folder's file is written again (as `protect` writes its block): another time of
    # the file, so the look is taken again
    (block_alone / pr.KEY_FILE).write_bytes(b'what a key file holds is not asked here\n')
    cmr = block_alone / '_cmr.yaml'
    cmr.write_text(cmr.read_text(encoding = 'utf-8') + '# written again\n', encoding = 'utf-8')
    later = os.stat(str(cmr)).st_mtime + 5
    os.utime(str(cmr), (later, later))

    parsed = counted(monkeypatch)
    home.at = -1e9                                          # (not waited for: the look is kept for two seconds)
    assert sorted(r['alias'] for r in home.look()) == ['r-block-alone', 'r-both']
    assert sorted(parsed) == ['r-block-alone', 'r-both', 'r-key-alone'], parsed
