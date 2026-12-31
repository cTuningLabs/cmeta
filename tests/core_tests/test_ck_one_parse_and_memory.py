"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Dated records (ck) read once: inside one call of the command `ck` each entry of an artifact is listed and each of its
files parsed once (cmeta/protected.py, one_pass), and inside one process a parsed file of an entry that lies in the
clear is kept and used again by a later read while the file stays the same - its path, its size and its
modification time, asked at every use. A file changed less than two seconds ago is not kept; a file of a protected
repository, sealed or not, is never kept. What a read hands out is the reader's own: changing it changes no later
read. The memory is bounded, belongs to one process and is switched off with CMETA_CK_MEMORY=no.

Nothing else changes: every kind of read of artifacts of many shapes gives the same answer, to the byte, with the
memory off, on and cold, on and warm.

Made-up names, numbers and keys only; every date of the story is in 2020 or in 2999. The story runs once, in a
cMeta home of its own under pytest's temporary folder; every step is a process of its own.

    python -m pytest test_ck_one_parse_and_memory.py -q -p no:cacheprovider
"""

import datetime
import hashlib
import json
import os
import pathlib
import subprocess
import sys

import pytest

import cmeta

PACKAGE = pathlib.Path(cmeta.__file__).parent
REPO_CATEGORY = 'repo,f4f792ab40c7498f'
CATEGORY_CATEGORY = 'category,dd9ea50e7f76467f'
GPU = 'demo.gpu,5a6b7c8d9e0f1a2b'
LONG_AGO = 1577880000                                   # a moment of 2020-01-01, as a file's time

CATEGORY_CODE = '''from cmeta.category import InitCategory


class Category(InitCategory):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, module_file_path = __file__, **kwargs)
'''


############################################################ the artifacts of the story: many shapes
def recs(*records):
    """The text of a file of records."""
    return 'list:\n' + ''.join('- %s\n' % json.dumps(r) for r in records)


def shapes():
    """{repository: {artifact: {a path inside it: its text, its bytes, or None for an empty folder}}}."""
    s = {}

    # several files per entry, a tag and a source in the names, a planned record, a future entry, another folder
    s['s-basic'] = {
        'ck/20200301/specs.yaml': recs({'uuid': '0f3a9c2e5b7d4e10', 'name': 'memory_gb', 'value': 96, 'unit': 'GB'},
                                       {'name': 'tdp_w', 'value': 700, 'unit': 'W'}),
        'ck/20200301/datasheet.yaml': 'model: X1\nrevision: A\ncooling: air\nlimits: {max: 1, steps: [1, 2, 3]}\n',
        'ck/20200601.vendor/specs.yaml': recs({'name': 'tdp_w', 'value': 750, 'unit': 'W'},
                                              {'name': 'memory_gb', 'value': 141, 'unit': 'GB', 'start_date': '20200615'}),
        'ck/20200601.vendor/datasheet.yaml': 'model: X1\nrevision: B\ncooling: air\n',
        'ck/20200601.vendor/prices.json': json.dumps({'list': [{'name': 'price_usd', 'value': 31000, 'unit': 'USD'}]}),
        'ck/20200601-lab/specs.yaml': recs({'name': 'tdp_w', 'value': 760, 'unit': 'W', 'by': 'lab'}),
        'ck/20201001/specs.yaml': recs({'name': 'tdp_w', 'value': 800, 'unit': 'W', 'start_date': '29990101'}),
        'ck/20201001/datasheet.yaml': 'model: X1\nrevision: C\ncooling: liquid\n',
        'ck/20201001/status.json': json.dumps({'status': 'final', 'n': 2}),
        'ck/29990101/specs.yaml': recs({'name': 'memory_gb', 'value': 512, 'unit': 'GB'}),
        'scenarios/cheap/20200801/specs.yaml': recs({'name': 'tdp_w', 'value': 500, 'unit': 'W'}),
    }

    # times in the names, two writers on one day, a mark; names that are no entry or carry no time
    s['s-times'] = {
        'ck/20201210-130000-b/facts.yaml': recs({'name': 'power_mw', 'value': 96, 'by': 'b'}),
        'ck/20201210-160000-a/facts.yaml': recs({'name': 'power_mw', 'value': 100, 'by': 'a'}),
        'ck/20201210-1700/facts.yaml': recs({'name': 'other', 'value': 5}),
        'ck/20201210T180000/facts.yaml': recs({'name': 'never', 'value': 1}),
        'ck/20201211-250000-x/facts.yaml': recs({'name': 'tagged', 'value': 2}),
        'ck/20201212-093000Z/facts.yaml': recs({'name': 'zulu', 'value': 3}),
        'ck/20201212-0945xx-late/facts.yaml': recs({'name': 'zulu', 'value': 4}),
        'ck/20201215-090000/marks.yaml': recs({'mark': 'skip', 'entry': '20201210-160000-a', 'reason': 'a wrong sheet'}),
    }

    # corrections, a fix of a fix, a correction of an entry that is not there, marks on an entry and on one record
    s['s-fix'] = {
        'ck/20201110/facts.yaml': recs({'name': 'cost', 'value': 80}),
        'ck/20201110/limits.yaml': 'max: 1\n',
        'ck/20201201/facts.yaml': recs({'name': 'cost', 'value': 85}, {'uuid': 'aaaabbbbccccdddd', 'name': 'depth', 'value': 7}),
        'ck/20201210/facts.yaml': recs({'name': 'cost', 'value': 90}),
        'ck/20201210/limits.yaml': 'max: 2\n',
        'ck/20201218/facts.yaml': recs({'name': 'rate', 'value': 5, 'start_date': '2020-12-02'},
                                       {'name': 'later', 'value': 1, 'start_date': '2999-01-01'}),
        'ck/20201220-101500-w07/facts.yaml': recs({'name': 'cost', 'value': 82}),
        'ck/20201220-101500-w07/marks.yaml': recs({'mark': 'corrects', 'entry': '20201201', 'reason': 'a typing slip'}),
        'ck/20201221-090000/facts.yaml': recs({'name': 'cost', 'value': 83}),
        'ck/20201221-090000/marks.yaml': recs({'mark': 'corrects', 'entry': '20201220-101500-w07'}),
        'ck/20201222-080000/facts.yaml': recs({'name': 'lost', 'value': 1}),
        'ck/20201222-080000/marks.yaml': recs({'mark': 'corrects', 'entry': '20200101'}),
        'ck/20201223-100000/marks.yaml': recs({'mark': 'skip', 'entry': '20201210', 'name': 'cost', 'reason': 'one record'}),
        'ck/20201224-100000/marks.yaml': recs({'mark': 'skip', 'entry': '20201201', 'uuid': 'aaaabbbbccccdddd'}),
        'ck/20201225-100000/marks.yaml': recs({'mark': 'unskip', 'entry': '20201210', 'name': 'cost'}),
        'ck/20201226-100000/marks.yaml': recs({'mark': 'skip', 'entry': '20201110', 'reason': 'the whole entry'}),
    }

    # two entries of one second that differ, two that agree, a name twice in one file
    s['s-conflict'] = {
        'ck/20201110/facts.yaml': recs({'name': 'cost', 'value': 80}),
        'ck/20201222-120000-a/facts.yaml': recs({'name': 'speed', 'value': 10}),
        'ck/20201222-120000-b/facts.yaml': recs({'name': 'speed', 'value': 11}),
        'ck/20201222-130000-a/facts.yaml': recs({'name': 'same', 'value': 5}),
        'ck/20201222-130000-b/facts.yaml': recs({'name': 'same', 'value': 5}),
        'ck/20201223/facts.yaml': recs({'name': 'temp', 'value': 1}, {'name': 'temp', 'value': 2}),
    }

    # odd shapes: an empty entry, files that are no records, lists that are none, other line ends, other types
    s['s-odd'] = {
        'ck/20200101': None,
        'ck/20200102/notes.txt': 'not a file of records\n',
        'ck/20200102/sub/deep.yaml': recs({'name': 'deep', 'value': 1}),
        'ck/20200103/empty.yaml': '',
        'ck/20200104/toplist.yaml': '- {name: top, value: 1}\n- {name: top2, value: 2}\n',
        'ck/20200105/dictlist.yaml': 'list:\n  a: {name: inside}\n',
        'ck/20200106/strlist.yaml': 'list: abc\n',
        'ck/20200107/scalar.yaml': 'just a line of text\n',
        'ck/20200108/mixed.yaml': 'list:\n- just text\n- {uuid: 1111222233334444, value: 3}\n- {value: 4}\n- {name: named, value: 5}\n- 7\n',
        'ck/20200109': 'a file that has the name of an entry\n',
        'ck/notes/readme.yaml': recs({'name': 'not-an-entry', 'value': 1}),
        'ck/readme.txt': 'a file beside the entries\n',
        'ck/20200110/crlf.yaml': b'list:\r\n- {name: crlf, value: 1}\r\n- {name: crlf2, value: "two"}\r\n',
        'ck/20200111/unicode.yaml': recs({'name': 'caf\u00e9', 'value': '\u4e2d\u6587', 'unit': '\u00b5m'}),
        'ck/20200112/types.yaml': 'base: &b {unit: W, tags: [a, b]}\nlist:\n- {name: p1, value: 1.5, more: *b, when: 2020-06-01}\n'
                                  '- {name: p2, value: 2, more: *b}\n- <<: *b\n  name: p3\n  value: 3\n',
        'ck/20200113/set.yaml': 'tags: !!set {a: null, b: null, c: null}\nn: 1\n',
        'ck/20200114/binary.yaml': 'blob: !!binary aGVsbG8=\nwhen: 2020-06-01\nat: 2020-06-01 10:00:00+02:00\n',
        'ck/20200115/nums.json': '{"list": [{"name": "big", "value": 123456789012345678901234567890}, {"name": "tiny", "value": 1e-7}, '
                                 '{"name": "nan", "value": NaN}]}',
        'ck/20200116/yml.yml': recs({'name': 'yml', 'value': 1}),
        'ck/20200117/long.yaml': recs(*[{'name': 'n%02d' % i, 'value': i, 'note': 'a made-up note that makes this file a long one'} for i in range(12)]),
    }

    # a snapshot that holds itself
    s['s-loop'] = {
        'ck/20200201/facts.yaml': recs({'name': 'ok', 'value': 1}),
        'ck/20200201/loop.yaml': 'self: &s\n  name: loop\n  me: *s\n',
    }

    # files that do not parse, each in an artifact of its own
    s['s-bad-yaml'] = {'ck/20200201/facts.yaml': recs({'name': 'ok', 'value': 1}), 'ck/20200202/facts.yaml': 'list: [unclosed\n'}
    s['s-bad-marks'] = {'ck/20200201/facts.yaml': recs({'name': 'ok', 'value': 1}), 'ck/20200202/marks.yaml': 'list: [unclosed\n'}
    s['s-bad-json'] = {'ck/20200201/facts.yaml': recs({'name': 'ok', 'value': 1}), 'ck/20200202/data.json': '{"list": [}'}
    s['s-bad-utf8'] = {'ck/20200201/facts.yaml': b'list:\n- {name: caf\xe9, value: 1}\n'}
    s['s-bad-list'] = {'ck/20200201/facts.yaml': recs({'name': 'ok', 'value': 1}), 'ck/20200202/n.yaml': 'list: 5\n'}

    # a longer series: two files per entry, every tenth entry corrected, every fifteenth one skipped
    big, day = {}, datetime.date(2020, 1, 1)
    for i in range(60):
        name = (day + datetime.timedelta(days = 3 * i)).strftime('%Y%m%d')
        big['ck/%s/series.yaml' % name] = recs(*[{'name': 'm%02d' % ((i * 5 + k) % 50), 'value': i, 'unit': 'W'} for k in range(5)])
        big['ck/%s/state.yaml' % name] = 'n: %d\nphase: %s\n' % (i, 'even' if i % 2 == 0 else 'odd')
        if i % 10 == 9:
            big['ck/%s-120000-fix/series.yaml' % name] = recs({'name': 'm%02d' % ((i * 5) % 50), 'value': 1000 + i, 'unit': 'W'})
            big['ck/%s-120000-fix/marks.yaml' % name] = recs({'mark': 'corrects', 'entry': name, 'reason': 'made up'})
        if i % 15 == 14:
            big['ck/%s-130000/marks.yaml' % name] = recs({'mark': 'skip', 'entry': name})
    s['s-big'] = big

    s['s-none'] = {}
    s['s-emptyck'] = {'ck': None}

    # what is sealed later: records, a snapshot, a correction
    deal = {
        'ck/20200910/terms.yaml': recs({'name': 'usd_per_gpu_hour', 'value': 2.10}, {'name': 'gpus', 'value': 512}),
        'ck/20201120/terms.yaml': recs({'name': 'usd_per_gpu_hour', 'value': 1.95}),
        'ck/20201120/sheet.yaml': 'status: signed\nparties: 2\n',
        'ck/20201125-100000/terms.yaml': recs({'name': 'gpus', 'value': 500}),
        'ck/20201125-100000/marks.yaml': recs({'mark': 'corrects', 'entry': '20200910'}),
    }
    late = {'ck/20200910/terms.yaml': recs({'name': 'rent', 'value': 7}, {'name': 'racks', 'value': 3}),
            'ck/20201120/terms.yaml': recs({'name': 'rent', 'value': 8}), 'ck/20201120/sheet.yaml': 'status: open\n'}

    return {'r-shapes': s, 'r-priv': {'p-deal': deal}, 'r-late': {'l-plain': late}}


# what is asked of each artifact: the moments, the files, the pins, the folders
KNOWN = [None, 'as_at', '20201220', '20201210-1500', 'now']
ASKS = {
    's-basic': {'dates': [None, '2020-02', '2020-05', '20200610', '20200620', '2020', '2999-06'],
                'files': ['specs', 'specs.yaml', 'datasheet', 'prices', 'prices.json', 'status.json', 'nothing'],
                'folders': ['scenarios/cheap', 'no-such-folder']},
    's-times': {'dates': [None, '20201210', '20201210-1400', '20201210-163000', '20201212', '20201215'], 'files': ['facts']},
    's-fix': {'dates': [None, '20201115', '20201205', '20201211', '20201219', '20201221', '20201224', '2999'], 'files': ['facts', 'limits']},
    's-conflict': {'dates': [None, '20201222', '20201222-1230'], 'files': ['facts'],
                   'pins': [{'speed': '20201222-120000-a'}, {'facts.yaml:speed': '20201222-120000-b'}, {'*': '20201222-120000-a'},
                            {'speed': '20201110'}, {'*': '20201223'}]},
    's-odd': {'dates': [None, '20200104', '20200108', '2020'], 'files': ['types', 'set', 'crlf', 'nums.json', 'yml', 'yml.yml']},
    's-loop': {'dates': [None, '2020']},
    's-bad-yaml': {'dates': [None, '20200201', '2020']},
    's-bad-marks': {'dates': [None, '20200201']},
    's-bad-json': {'dates': [None, '20200201']},
    's-bad-utf8': {'dates': [None, '2020']},
    's-bad-list': {'dates': [None, '20200201']},
    's-big': {'dates': [None, '20200215', '20200630'], 'files': ['series'], 'known': [None, 'as_at']},
    's-none': {'dates': [None, '2020']},
    's-emptyck': {'dates': [None, '2020']},
    'p-deal': {'dates': [None, '2020-10', '20201121'], 'files': ['terms', 'sheet'], 'known': [None, 'as_at', '20201122']},
    'l-plain': {'dates': [None, '2020-10'], 'files': ['terms'], 'known': [None, 'as_at']},
}


def uid_of(alias):
    return hashlib.sha256(alias.encode('utf-8')).hexdigest()[:16]


def write(path, data, when = LONG_AGO):
    """A file with the bytes given and a time long ago (old enough to be kept); when = None: written now."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents = True, exist_ok = True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    if when is not None:
        os.utime(str(path), (when, when))


def build(box):
    """The repositories of the story written under `box`, by hand: {repository: its folder}. The artifacts have
    UIDs made from their names, so two homes that plug these folders give the same answers."""
    box, where = pathlib.Path(box), {}
    for n, (repo, artifacts) in enumerate(sorted(shapes().items())):
        root = where[repo] = box / repo
        write(root / '_cmr.yaml', 'artifact: %s,%s\ncategory: %s\n' % (repo, uid_of(repo), REPO_CATEGORY))
        for alias, files in sorted(artifacts.items()):
            folder = root / 'demo.gpu' / alias
            write(folder / '_cmeta.yaml', 'artifact: %s,%s\ncategory: %s\ntags:\n- demo\n' % (alias, uid_of(alias), GPU))
            for place, data in sorted(files.items()):
                if data is None:
                    (folder / place).mkdir(parents = True, exist_ok = True)
                else:
                    write(folder / place, data)
    defs = where['r-shapes'] / 'category' / 'demo.gpu'
    write(defs / '_cmeta.yaml', "artifact: %s\ncategory: %s\nlast_api_version: 1\nbase_category_default_api_versions:\n  '1': 1\n"
          % (GPU, CATEGORY_CATEGORY))
    write(defs / 'api' / 'v1.py', CATEGORY_CODE)
    return where


############################################################ the scripts of the story: each runs in a process of its own
PRELUDE = r'''
import contextlib
import json
import os
import sys
import threading
import time

import yaml

from cmeta import CMeta
from cmeta import protected as pr

ASKS = @ASKS@
KNOWN = @KNOWN@

cm = CMeta()
if os.environ.get('CMETA_PROTECTION_AUTO'):
    # the keys of this machine, for the reads that call the reader's functions themselves
    pr.home_of(cm)
    pr.set_keys(pr.machine_keys(cm))


def canon(x):
    """An answer as text that says everything of it: the order of its keys (JSON as it comes) and which of its
    parts are one object (YAML writes an anchor for those)."""
    try:
        j = json.dumps(x, ensure_ascii = False, default = repr)
    except Exception as e:
        j = 'no JSON: %s' % type(e).__name__
    return j + '\n' + yaml.dump(x, sort_keys = False, allow_unicode = True, width = 1000)


def answer(read):
    try:
        return canon(read())
    except Exception as e:
        return 'raised %s: %s' % (type(e).__name__, e)


def ck(alias, **kw):
    return cm.access(dict({'category': 'demo.gpu', 'command': 'ck', 'arg1': alias, 'con': False}, **kw))


def paths(aliases = None):
    """{alias: the folder of the artifact} for the artifacts that this call finds."""
    out = {}
    for alias in sorted(aliases or ASKS):
        r = cm.access({'category': 'demo.gpu', 'command': 'find', 'arg1': alias, 'con': False})
        if r['return'] == 0 and len(r['artifacts']) == 1:
            out[alias] = r['artifacts'][0]['path']
    return out


def together(p, d, k):
    """The reader's functions called together in one pass (an engine without passes: one after another)."""
    with getattr(pr, 'one_pass', contextlib.nullcontext)():
        return [pr.state(p, d, k, planned = True), pr.snapshots(p, d, known_at = k), pr.entries(p, d, 'ck', k), pr.timeline(p, k),
                pr.state(p, d, k), pr.snapshots(p, d, known_at = k)]


def reads(where):
    """[(what is asked, the read)]: every kind of read of every artifact - by the reader's functions, and by the
    command ck."""
    out = []

    def add(what, read):
        out.append((' '.join(str(w) for w in what), read))

    for alias in sorted(where):
        p, ask = where[alias], ASKS[alias]
        known = ask.get('known', KNOWN)
        for d in ask['dates']:
            for k in known:
                add(('state', alias, d, k), lambda p = p, d = d, k = k: pr.state(p, d, k))
                add(('state planned', alias, d, k), lambda p = p, d = d, k = k: pr.state(p, d, k, planned = True))
                add(('records strict', alias, d, k), lambda p = p, d = d, k = k: pr.records(p, d, known_at = k, strict = True))
                add(('snapshots', alias, d, k), lambda p = p, d = d, k = k: pr.snapshots(p, d, known_at = k))
                add(('entries', alias, d, k), lambda p = p, d = d, k = k: pr.entries(p, d, 'ck', k))
                add(('together', alias, d, k), lambda p = p, d = d, k = k: together(p, d, k))
            for f in ask.get('files', []):
                add(('state file', alias, d, f), lambda p = p, d = d, f = f: pr.state(p, d, None, f))
                add(('snapshots file', alias, d, f), lambda p = p, d = d, f = f: pr.snapshots(p, d, f))
                add(('ck file', alias, d, f), lambda alias = alias, d = d, f = f: ck(alias, file = f, **({'as_at': d} if d else {})))
            for n, pins in enumerate(ask.get('pins', [])):
                add(('state pins', alias, d, n), lambda p = p, d = d, pins = pins: pr.state(p, d, pins = pins))
                add(('ck pins', alias, d, n), lambda alias = alias, d = d, pins = pins:
                    ck(alias, pin = ['%s@%s' % (a, b) for a, b in pins.items()], explain = True, **({'as_at': d} if d else {})))
            for folder in ask.get('folders', []):
                add(('state folder', alias, d, folder), lambda p = p, d = d, folder = folder: pr.state(p, d, folder = folder))
                add(('ck folder', alias, d, folder), lambda alias = alias, d = d, folder = folder:
                    ck(alias, folder = folder, **({'as_at': d} if d else {})))
            for k in known[:3]:
                more = dict({'as_at': d} if d else {}, **({'known_at': k} if k else {}))
                add(('ck', alias, d, k), lambda alias = alias, more = more: ck(alias, **more))
                add(('ck explain planned', alias, d, k), lambda alias = alias, more = more: ck(alias, explain = True, planned = True, **more))
                add(('ck entries', alias, d, k), lambda alias = alias, more = more: ck(alias, entries = True, **more))
                add(('ck strict', alias, d, k), lambda alias = alias, more = more: ck(alias, strict = True, **more))
        for k in known:
            add(('timeline', alias, k), lambda p = p, k = k: pr.timeline(p, k))
            add(('ck timeline', alias, k), lambda alias = alias, k = k: ck(alias, timeline = True, **({'known_at': k} if k else {})))
    return out


def memory():
    """What the process keeps (an engine without the memory: nothing)."""
    return pr.ck_memory() if hasattr(pr, 'ck_memory') else {}


class Counting:
    """The engine's own load() and walk() counted by the name they have in cmeta/protected.py: which files of dated
    entries were parsed, and which entries were listed, how often."""

    def __init__(self):
        self.parsed, self.listed, self.fired = [], [], 0
        load, walk = pr.load, pr.walk

        def counted_load(path):
            self.fired += 1
            self.parsed.append(str(path).replace(os.sep, '/'))
            return load(path)

        def counted_walk(top, *args, **kw):
            self.fired += 1
            self.listed.append(str(top).replace(os.sep, '/'))
            return walk(top, *args, **kw)

        pr.load, pr.walk = counted_load, counted_walk

    def take(self):
        """({file of an entry: how often parsed}, {entry: how often listed}) since the last take."""
        parsed, listed = {}, {}
        for p in self.parsed:
            if '/ck/' in p:
                parsed[p.split('/demo.gpu/')[-1]] = parsed.get(p.split('/demo.gpu/')[-1], 0) + 1
        for p in self.listed:
            if '/ck/' in p:
                listed[p.split('/demo.gpu/')[-1]] = listed.get(p.split('/demo.gpu/')[-1], 0) + 1
        del self.parsed[:], self.listed[:]
        return parsed, listed


def kept_under(root):
    """How many kept files lie under a folder."""
    m = pr._ck_kept
    root = pr._norm(root) + os.sep
    return 0 if m is None else len([p for p in m.table if p.startswith(root)])


def say(**what):
    sys.stdout.write('\n' + json.dumps(what))
'''

# every kind of read of every artifact, `passes` times in one process: <out>.<n>.json = {what is asked: the answer}
DUMP = r'''
out, passes = sys.argv[1], int(sys.argv[2])
where = paths()
stats = []
for n in range(passes):
    got = {what: answer(read) for what, read in reads(where)}
    with open('%s.%d.json' % (out, n), 'w', encoding = 'utf-8') as f:
        json.dump(got, f)
    stats.append(memory())
say(artifacts = sorted(where), reads = len(got), memory = stats, day = time.strftime('%Y%m%d'))
'''

# how often one call parses a file and lists an entry (run with the memory switched off: every call has to parse)
COUNT = r'''
c = Counting()
where = paths()
got = {}

for what, read in (('ck', lambda: ck('s-fix')),
                   ('ck explained', lambda: ck('s-basic', as_at = '2020', explain = True, planned = True)),
                   ('ck timeline', lambda: ck('s-fix', timeline = True)),
                   ('ck entries', lambda: ck('s-fix', entries = True)),
                   ('ck strict, refused', lambda: ck('s-conflict', strict = True)),
                   ('ck deal', lambda: ck('p-deal')),
                   ('together', lambda: together(where['s-fix'], None, None)),
                   ('one after another', lambda: [pr.state(where['s-fix']), pr.snapshots(where['s-fix'])])):
    c.take()
    try:
        r = read()
        ok = r.get('return') if isinstance(r, dict) else 0
    except Exception as e:
        ok = type(e).__name__
    parsed, listed = c.take()
    got[what] = {'return': ok, 'files': len(parsed), 'most': max(parsed.values()) if parsed else 0,
                 'entries': len(listed), 'most listed': max(listed.values()) if listed else 0,
                 'pass left': getattr(pr._tls, 'ck_pass', None) is not None}

# a pass inside a pass is a look of its own; the keys of the thread set anew end the pass at once
with pr.one_pass():
    outer = pr._pass()
    with pr.one_pass():
        inner = pr._pass()
    back = pr._pass()
    pr.set_keys(pr.keys())
    after_keys = pr._pass()
say(got = got, fired = c.fired, nested = [outer is not None, inner is not None and inner is not outer, back is outer, after_keys is None],
    left = getattr(pr._tls, 'ck_pass', None) is not None, memory = memory())
'''

# a second read in one process parses nothing; what a read hands out is the reader's own
AGAIN = r'''
c = Counting()
where = paths()
asked = [lambda: ck('s-fix', explain = True, planned = True), lambda: ck('s-basic', as_at = '2020'), lambda: pr.timeline(where['s-fix'])]


def turn(reads):
    """(the answers, per read: [files parsed, the most often one was parsed, the most often an entry was listed])."""
    answers, counts = [], []
    for read in reads:
        c.take()
        answers.append(answer(read))
        parsed, listed = c.take()
        counts.append([len(parsed), max(parsed.values()) if parsed else 0, max(listed.values()) if listed else 0])
    return answers, counts


first, cold = turn(asked)
second, warm = turn(asked)
other, other_kinds = turn([lambda: ck('s-fix', as_at = '20201205', known_at = 'as_at'), lambda: ck('s-fix', entries = True),
                           lambda: pr.snapshots(where['s-basic'], '20200620')])
after_reads = memory()

# everything that a read handed out is changed by its caller ...
def spoil(x, depth = 0):
    if isinstance(x, dict):
        for v in list(x.values()):
            spoil(v, depth + 1)
        x.clear()
        x['spoiled'] = True
    elif isinstance(x, list):
        for v in x:
            spoil(v, depth + 1)
        x.append('spoiled')

spoiled = 0
for read in (lambda: ck('s-fix', explain = True, planned = True), lambda: ck('s-basic', as_at = '2020'), lambda: ck('s-odd', file = 'types'),
             lambda: pr.timeline(where['s-fix']), lambda: pr.entries(where['s-fix']), lambda: pr.state(where['s-fix'], planned = True),
             lambda: pr.snapshots(where['s-basic'])):
    r = read()
    spoil(r)
    spoiled += 1
# ... in a pass too
with pr.one_pass():
    a = pr.state(where['s-fix'], planned = True)
    before = canon(pr.state(where['s-fix'], planned = True))
    spoil(a)
    spoil(pr.snapshots(where['s-fix']))
    in_pass = [before == canon(pr.state(where['s-fix'], planned = True)), canon(pr.snapshots(where['s-fix']))]
third, last = turn(asked)
say(same = first == second, unspoiled = first == third, spoiled = spoiled, fired = c.fired, cold = cold, warm = warm, other_kinds = other_kinds,
    last = last, in_pass = [in_pass[0], in_pass[1] == canon(pr.snapshots(where['s-fix']))], memory = after_reads,
    mentions = 'spoiled' in ''.join(third), raised = len([x for x in first + second + other + third if x.startswith('raised')]))
'''

# a file changed by a hand is read again; a file written a moment ago is not kept
CHANGED = r'''
c = Counting()
where = paths()
target = os.path.join(where['s-basic'], 'ck', '20200301', 'specs.yaml')
young = os.path.join(where['s-basic'], 'ck', '20200401', 'specs.yaml')
ahead = os.path.join(where['s-basic'], 'ck', '20200402', 'specs.yaml')
LONG_AGO = @LONG_AGO@


def value(name, date = '2020-05'):
    r = ck('s-basic', as_at = date, file = 'specs')
    return [x['value'] for x in r['records'] if x['name'] == name]


def put(path, text, when):
    os.makedirs(os.path.dirname(path), exist_ok = True)
    with open(path, 'wb') as f:
        f.write(text.encode('utf-8'))
    if when is not None:
        os.utime(path, (when, when))


def parses(path):
    """How often the file was parsed since the last question."""
    return sum(n for p, n in c.take()[0].items() if path.replace(os.sep, '/').endswith(p))


with open(target, 'rb') as f:
    original = f.read().decode('utf-8')
steps = {}
steps['as written'] = [value('memory_gb'), value('memory_gb'), parses(target)]

# another value of another length, with a time of its own
put(target, original.replace('"value": 96', '"value": 1024'), LONG_AGO + 100)
steps['longer'] = [value('memory_gb'), parses(target), value('memory_gb'), parses(target)]

# the length it had at first, with another value
put(target, original.replace('"value": 96', '"value": 97'), LONG_AGO + 200)
steps['shorter'] = [value('memory_gb'), parses(target), value('memory_gb'), parses(target)]

# another value of the SAME length: the size stays, the time moves
put(target, original.replace('"value": 96', '"value": 98'), LONG_AGO + 250)
steps['same size, later'] = [value('memory_gb'), parses(target), value('memory_gb'), parses(target)]

# the time alone moves: read again (and the same)
os.utime(target, (LONG_AGO + 300, LONG_AGO + 300))
steps['touched'] = [value('memory_gb'), parses(target), value('memory_gb'), parses(target)]

# as it was
put(target, original, LONG_AGO)
steps['as it was'] = [value('memory_gb'), parses(target), value('memory_gb'), parses(target)]

# a file written now is not kept, however often it is read; once it is old enough it is
put(young, 'list:\n- {name: young, value: 1}\n', None)
first = [value('young'), parses(young), value('young'), parses(young), kept_under(os.path.dirname(young))]
os.utime(young, (time.time() - 10, time.time() - 10))
steps['young'] = first + [value('young'), parses(young), value('young'), parses(young), kept_under(os.path.dirname(young))]

# a file with a time ahead of the clock is not kept either
put(ahead, 'list:\n- {name: ahead, value: 2}\n', time.time() + 3600)
steps['ahead'] = [value('ahead'), parses(ahead), value('ahead'), parses(ahead), kept_under(os.path.dirname(ahead))]

for path in (young, ahead):
    os.remove(path)
    os.rmdir(os.path.dirname(path))
steps['gone'] = [value('young'), value('ahead'), value('memory_gb')]
say(steps = steps, fired = c.fired, memory = memory())
'''

# nothing of a protected repository is kept: sealed files, and a clear file that waits there to be sealed
SEALED = r'''
c = Counting()
where = paths()
roots = json.loads(sys.argv[1])
calls = []
for n in range(3):
    r = ck('p-deal')
    parsed, listed = c.take()
    calls.append({'return': r['return'], 'values': {x['name']: x['value'] for x in r.get('records') or []},
                  'entries': sorted(set(x['_entry'] for x in r.get('records') or [])), 'snapshots': sorted(r.get('snapshots') or {}),
                  'files': len(parsed), 'most': max(parsed.values()) if parsed else 0})
direct = [answer(lambda: pr.state(where['p-deal'])) for n in range(2)]

# a clear file put BESIDE a sealed one of the same name: the sealed one wins for a holder of the key; a call that
# holds no key reads the clear one - and never what the holder read a moment before
beside = os.path.join(where['p-deal'], 'ck', '20201120', 'terms.yaml')
with open(beside, 'wb') as f:
    f.write(b'list:\n- {name: usd_per_gpu_hour, value: 7.77}\n')
os.utime(beside, (@LONG_AGO@, @LONG_AGO@))


def price():
    return [x['value'] for x in pr.state(where['p-deal'])['records'] if x['name'] == 'usd_per_gpu_hour']


holder = [price(), price()]
mine = pr.set_keys({})
nobody = [price(), price()]
pr.set_keys(mine)
holder_again = [price()]
kept_beside = kept_under(roots['r-priv'])
os.remove(beside)

public = [ck('s-fix')['return']]
c.take()
public.append(ck('s-fix')['return'])
say(calls = calls, direct_same = direct[0] == direct[1] and not direct[0].startswith('raised'), fired = c.fired,
    beside = [holder, nobody, holder_again, kept_beside],
    kept_private = kept_under(roots['r-priv']), kept_public = kept_under(roots['r-shapes']), public = public, public_parsed_again = len(c.take()[0]),
    memory = memory())
'''

# a repository that is protected while a process runs: what the process kept of it is dropped
LATER = r'''
import subprocess

c = Counting()
roots = json.loads(sys.argv[1])


def look():
    r = ck('l-plain')
    return [r['return'], {x['name']: x['value'] for x in r.get('records') or []}, sorted(r.get('snapshots') or {})]


plain = [look(), look()]
c.take()
kept_plain = [kept_under(roots['r-late']), ck('s-fix')['return'], kept_under(roots['r-shapes'])]

p = subprocess.run([sys.executable, '-m', 'cmeta', 'protection', 'protect', 'r-late', '--for=t-machine', '-q'], stdin = subprocess.DEVNULL,
                   stdout = subprocess.PIPE, stderr = subprocess.STDOUT)
time.sleep(pr.REFRESH + 0.3)                  # the protected repositories are looked at again every few seconds

pr.set_keys({})                               # a call that holds no key
locked = look()
after_locked = [kept_under(roots['r-late']), kept_under(roots['r-shapes'])]
pr.set_keys(pr.machine_keys(cm))
c.take()
opened = [look(), look()]
parsed = c.take()[0]
say(plain = plain, kept_plain = kept_plain, protect = p.returncode, locked = locked, after_locked = after_locked, opened = opened,
    parsed_sealed = sorted(parsed.values()), kept_sealed = kept_under(roots['r-late']), fired = c.fired,
    sealed_on_disk = sorted(f for f in os.listdir(os.path.join(roots['r-late'], 'demo.gpu', 'l-plain', 'ck', '20201120'))))
'''

# the memory is bounded: a number of files, a number of bytes; the file kept first goes first
BOUNDS = r'''
c = Counting()
where = paths()
got = {}

pr.CK_MEMORY_FILES = 7
r = pr.state(where['s-big'])
order = [p for p in c.parsed if '/ck/' in p]
m = pr._ck_kept
got['files'] = [len(order), memory()['files'], [p.replace(os.sep, '/').lower() for p in m.table] == [pr._norm(p).replace(os.sep, '/').lower() for p in order[-7:]]]
got['bytes add up'] = memory()['bytes'] == sum(stamp[0] for stamp, blob in m.table.values())

pr.CK_MEMORY_FILES = 50000
pr.CK_MEMORY_BYTES = 2400
pr.ck_forget()
emptied = memory()['files']
c.take()
pr.state(where['s-big'])
sizes = sorted(stamp[0] for stamp, blob in m.table.values())
got['bytes'] = [emptied, memory()['bytes'] <= 2400, memory()['files'] > 3, memory()['bytes'] == sum(sizes)]

# a file larger than an eighth of the bound is not kept at all
pr.ck_forget()
c.take()
pr.state(where['s-basic'])
pr.state(where['s-odd'])
got['large'] = [max(stamp[0] for stamp, blob in m.table.values()) <= 2400 // 8, memory()['files'] > 0,
                [p.split('/ck/')[-1] for p in sorted(set(c.parsed)) if '/ck/' in p and os.path.getsize(p) > 2400 // 8]]
say(got = got, fired = c.fired)
'''

# threads read at once, with a memory so small that it turns over all the time
THREADS = r'''
where = paths(['s-fix', 's-basic', 's-times', 's-conflict'])
asks = [(a, d, k) for a in sorted(where) for d in ASKS[a]['dates'] for k in (None, 'as_at')]
want = {ask: canon(pr.state(where[ask[0]], ask[1], ask[2], planned = True)) + canon(pr.snapshots(where[ask[0]], ask[1], known_at = ask[2]))
        for ask in asks}
pr.ck_forget()
pr.CK_MEMORY_FILES = int(sys.argv[1])
wrong, errors, done = [], [], []


def work(n):
    try:
        for turn in range(6):
            for ask in asks[n % 3:] + asks[:n % 3]:
                with pr.one_pass():
                    got = canon(pr.state(where[ask[0]], ask[1], ask[2], planned = True)) + canon(pr.snapshots(where[ask[0]], ask[1], known_at = ask[2]))
                if got != want[ask]:
                    wrong.append(ask)
                done.append(1)
    except Exception as e:
        errors.append('%s: %s' % (type(e).__name__, e))


threads = [threading.Thread(target = work, args = (n,)) for n in range(8)]
for t in threads:
    t.start()
for t in threads:
    t.join()
m = pr._ck_kept
say(reads = len(done), wrong = len(wrong), errors = errors[:3], files = memory()['files'], hits = memory()['hits'],
    adds_up = memory()['bytes'] == sum(stamp[0] for stamp, blob in m.table.values()), main_pass = getattr(pr._tls, 'ck_pass', None) is None)
'''

# the memory belongs to one process
PROCESS = r'''
import subprocess

where = paths(['s-fix'])
pr.state(where['s-fix'])
pr.state(where['s-fix'])
mine = memory()

# a process started anew
child = subprocess.run([sys.executable, '-c', 'import json; from cmeta import protected as pr; print(json.dumps([pr._ck_kept is None, pr.ck_memory()]))'],
                       stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT)
spawned = json.loads(child.stdout.decode('utf-8').strip().splitlines()[-1])

# a forked process (where the system forks)
forked = None
if hasattr(os, 'fork'):
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.write(w, json.dumps([pr.ck_memory()['files'], pr.ck_memory()['hits']]).encode('utf-8'))
        os._exit(0)
    os.close(w)
    os.waitpid(pid, 0)
    forked = json.loads(os.read(r, 1000).decode('utf-8'))
still_mine = memory()

# the same seen from inside: a process with another number than the one that made the memory
real, asked = os.getpid, []


def other_pid():
    asked.append(1)
    return real() + 1


pr.os.getpid = other_pid
other = memory()
pr.os.getpid = real
say(mine = mine, spawned = spawned, forked = forked, still_mine = still_mine, other = other, fired = len(asked))
'''

# a process that reads no dated records builds nothing for them
START = r'''
import json, sys
from cmeta import protected as pr
at_import = pr._ck_kept is None and not hasattr(pr._tls, 'ck_pass')
from cmeta import CMeta
cm = CMeta()
r = cm.access({'category': 'demo.gpu', 'command': 'find', 'arg1': 's-fix', 'con': False})
sys.stdout.write('\n' + json.dumps({'at_import': at_import, 'found': len(r.get('artifacts') or []), 'after_a_call': pr._ck_kept is None}))
'''


class Home:
    """A cMeta home of its own: every command is a process of its own, with this home and this package alone."""

    def __init__(self, path, code):
        self.path, self.code = str(path), pathlib.Path(code)
        os.makedirs(self.path)

    def env(self, auto = False, more = None):
        e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_') and k not in ('VIRTUAL_ENV', 'CONDA_PREFIX')}
        # (the order of a set is the same in every process of the story: one artifact keeps a set)
        e.update({'CMETA_HOME': self.path, 'PYTHONPATH': str(PACKAGE.parent), 'CMETA_INTERNAL_REPO_PATH': str(PACKAGE / 'internal-repo'),
                  'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONHASHSEED': '0'})
        if auto:
            e['CMETA_PROTECTION_AUTO'] = 'yes'
        e.update(more or {})
        return e

    def run(self, words, **kw):
        p = subprocess.run([sys.executable] + words, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
                           env = self.env(**kw), timeout = 900)
        return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')

    def cx(self, *args, **kw):
        return self.run(['-m', 'cmeta'] + list(args), **kw)

    def script(self, name, text, *args, **kw):
        """What a script of the story says at its end (its last line, JSON) - {'failed': its output} when it fails."""
        path = self.code / (name + '.py')
        if not path.exists():
            whole = text if text is START else PRELUDE.replace('@ASKS@', repr(ASKS)).replace('@KNOWN@', repr(KNOWN)) + text
            write(path, whole.replace('@LONG_AGO@', str(LONG_AGO)), when = None)
        rc, out = self.run([str(path)] + [str(a) for a in args], **kw)
        try:
            if rc != 0:
                raise ValueError('exit %d' % rc)
            return json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {'failed': out[-3000:]}


def load_dump(path):
    with open(str(path), encoding = 'utf-8') as f:
        return json.load(f)


@pytest.fixture(scope = 'module')
def story(tmp_path_factory):
    """The story, run once: what each script answered."""
    box = tmp_path_factory.mktemp('ck-memory')
    home = Home(box / 'home', box / 'code')
    where = build(box)
    for name in sorted(where):
        rc, out = home.cx('repo', 'plug', str(where[name]), '-q')
        assert rc == 0, out[-400:]
    rc, out = home.cx('--reindex', '-q')
    assert rc == 0, out[-400:]

    s = {'home': home, 'box': box, 'where': where}
    roots = json.dumps({name: str(path) for name, path in where.items()})
    s['start'] = home.script('start', START)

    # the private repository sealed for a made-up machine key (where this Python reaches a libsodium)
    rc, out = home.cx('protection', 'check')
    s['sodium'] = rc == 0
    if s['sodium']:
        rc, out = home.cx('protection.key', 'person', 't-machine', '--no_passphrase', '--who=a made-up machine', '-q')
        assert rc == 0, out[-400:]
        rc, out = home.cx('protection', 'protect', 'r-priv', '--for=t-machine')
        assert rc == 0, out[-400:]
        # a clear file put there afterwards: it waits to be sealed, and is read as it is
        write(where['r-priv'] / 'demo.gpu' / 'p-deal' / 'ck' / '20201201' / 'terms.yaml', recs({'name': 'waiting', 'value': 1}))

    # every kind of read: the memory off; on - cold, then warm - in one process
    for attempt in range(2):
        s['off'] = home.script('dump', DUMP, box / 'off', 1, auto = True, more = {'CMETA_CK_MEMORY': 'no'})
        s['on'] = home.script('dump', DUMP, box / 'on', 2, auto = True)
        if 'failed' in s['off'] or 'failed' in s['on'] or s['off']['day'] == s['on']['day']:
            break                                   # (a day that ended between the two: once more)
    if 'failed' not in s['off'] and 'failed' not in s['on']:
        s['dumps'] = {'off': load_dump(str(box / 'off') + '.0.json'), 'cold': load_dump(str(box / 'on') + '.0.json'),
                      'warm': load_dump(str(box / 'on') + '.1.json')}

    s['count'] = home.script('count', COUNT, auto = True, more = {'CMETA_CK_MEMORY': 'no'})
    s['again'] = home.script('again', AGAIN)
    s['changed'] = home.script('changed', CHANGED)
    s['bounds'] = home.script('bounds', BOUNDS)
    s['threads'] = home.script('threads', THREADS, 5)
    s['threads_roomy'] = home.script('threads', THREADS, 50000)
    s['process'] = home.script('process', PROCESS)
    if s['sodium']:
        s['sealed'] = home.script('sealed', SEALED, roots, auto = True)
        s['later'] = home.script('later', LATER, roots, auto = True)
    return s


def fine(answer):
    """A script of the story that ran to its end."""
    assert 'failed' not in answer, answer['failed']
    return answer


def differing(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


############################################################ nothing else changes
def test_every_kind_of_read_was_asked(story):
    off, on = fine(story['off']), fine(story['on'])
    dumps = story['dumps']
    assert off['reads'] == on['reads'] == len(dumps['off']) == len(dumps['cold']) == len(dumps['warm']) and off['reads'] > 1500
    assert set(off['artifacts']) >= set(a for a in ASKS if a.startswith('s-'))
    whole = '\n'.join(dumps['off'].values())
    # the shapes were met: a correction, a skip, a conflict, a pin, a planned record, a problem, a refusal, files that
    # do not parse - an error that names the entry and the file where the read goes by it, a problem where it does not
    for word in ('_corrects', 'skipped by 20201215-090000', 'says something else, and nobody has decided', 'pinned away', '_planned',
                 'which is not there', 'raised Refused: 20200202/facts.yaml does not parse (line 2)', 'data.json does not parse (line 1)',
                 'raised Refused: 20200201/facts.yaml does not parse:', '20200202/n.yaml holds no list of records',
                 'does not parse (line 2): the read went on without it', 'marks.yaml does not parse (line 2): the entry counts as holding no mark',
                 '&id001', 'no JSON'):
        assert word in whole, word


def test_the_memory_off_cold_and_warm_give_the_same_answers(story):
    dumps = story['dumps']
    assert differing(dumps['off'], dumps['cold'])[:5] == []
    assert differing(dumps['off'], dumps['warm'])[:5] == []
    assert differing(dumps['cold'], dumps['warm'])[:5] == []


def test_the_warm_reads_came_from_the_memory_and_none_with_it_switched_off(story):
    off, on = fine(story['off']), fine(story['on'])
    assert off['memory'][0] == {'on': False, 'files': 0, 'bytes': 0, 'hits': 0, 'kept': 0}

    cold, warm = on['memory']
    assert cold['on'] is True and cold['files'] > 150 and cold['kept'] == cold['files'] == warm['files'] == warm['kept']
    assert warm['hits'] > cold['hits'] > 0 and warm['bytes'] == cold['bytes'] > 0


def test_sealed_records_were_among_the_reads(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    assert 'p-deal' in fine(story['off'])['artifacts'] and 'p-deal' in fine(story['on'])['artifacts']
    assert '"usd_per_gpu_hour"' in story['dumps']['warm']['ck p-deal None None']
    assert '"waiting"' in story['dumps']['warm']['ck p-deal None None']


############################################################ one look per call
def test_one_call_of_ck_parses_each_file_and_lists_each_entry_once(story):
    c = fine(story['count'])
    assert c['fired'] > 50                           # the engine's load() and walk() were the counted ones
    got = c['got']
    for what in ('ck', 'ck explained', 'ck timeline', 'ck entries', 'together'):
        assert got[what]['return'] == 0 and got[what]['most'] == 1 and got[what]['most listed'] == 1, (what, got[what])
        assert got[what]['entries'] >= 4, (what, got[what])

    # the records and the snapshots of every entry were read by one call; --timeline and --entries read the marks alone
    assert got['ck']['files'] == 16 and got['ck']['entries'] == 11
    assert got['ck timeline']['files'] == got['ck entries']['files'] == 7

    # outside a pass the reader's functions read one after another, as before: the count is not a constant of the test
    assert got['one after another']['most'] == 2 and got['one after another']['most listed'] == 2


def test_a_call_that_is_refused_leaves_no_pass_behind(story):
    c = fine(story['count'])
    assert c['got']['ck strict, refused']['return'] == 1 and c['got']['ck strict, refused']['most'] == 1
    assert not any(g['pass left'] for g in c['got'].values()) and c['left'] is False
    # a pass inside a pass is a look of its own, the outer one is back after it, and new keys end a pass at once
    assert c['nested'] == [True, True, True, True]
    assert c['memory']['on'] is False and c['memory']['kept'] == 0


def test_one_call_parses_a_sealed_file_once_too(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    deal = fine(story['count'])['got']['ck deal']
    assert deal['return'] == 0 and deal['files'] == 6 and deal['most'] == 1 and deal['most listed'] == 1


############################################################ the memory of a process
def test_a_later_read_in_the_same_process_parses_nothing(story):
    a = fine(story['again'])
    assert a['fired'] > 20 and a['same'] is True and a['raised'] == 0
    # cold, per read: [files parsed, the most often one was, the most often an entry was listed] - the third read
    # (the timeline) asks for the marks alone, which the first one parsed
    assert a['cold'] == [[16, 1, 1], [10, 1, 1], [0, 0, 1]]
    # warm: no file is parsed; the entries are listed again, once per call
    assert a['warm'] == [[0, 0, 1]] * 3
    # other kinds of read of the same artifacts parse nothing either
    assert a['other_kinds'] == [[0, 0, 1]] * 3
    # (the read as known on 5 December opens the three files of the two entries written by then - and no marks of a
    # later entry)
    assert a['memory']['files'] == a['memory']['kept'] == 26 and a['memory']['hits'] == 7 + 33 + 3 + 7 + 6


def test_what_a_read_hands_out_is_its_own(story):
    a = fine(story['again'])
    assert a['spoiled'] == 7 and a['unspoiled'] is True and a['mentions'] is False
    assert a['in_pass'] == [True, True]
    # ... and the reads after it parsed nothing: what they got came from the memory
    assert a['last'] == [[0, 0, 1]] * 3


def test_a_file_changed_by_a_hand_is_read_again(story):
    c = fine(story['changed'])
    steps = c['steps']
    assert c['fired'] > 10
    assert steps['as written'] == [[96], [96], 1]
    # a new length; the same length with a later time; the time alone - each is parsed once more, then kept again
    assert steps['longer'] == [[1024], 1, [1024], 0]
    assert steps['shorter'] == [[97], 1, [97], 0]
    assert steps['same size, later'] == [[98], 1, [98], 0]
    assert steps['touched'] == [[98], 1, [98], 0]
    assert steps['as it was'] == [[96], 1, [96], 0]
    assert steps['gone'] == [[], [], [96]]


def test_a_file_written_a_moment_ago_is_not_kept(story):
    steps = fine(story['changed'])['steps']
    # young: parsed at every read and not in the memory; ten seconds old: parsed once, then kept
    assert steps['young'] == [[1], 1, [1], 1, 0, [1], 1, [1], 0, 1]
    # a time ahead of the clock: never kept
    assert steps['ahead'] == [[2], 1, [2], 1, 0]


def test_nothing_of_a_protected_repository_is_kept(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    s = fine(story['sealed'])
    assert s['fired'] > 20
    for call in s['calls']:
        # the sealed files and the clear one that waits beside them: read at every call, once per call
        assert call['return'] == 0 and call['values'] == {'usd_per_gpu_hour': 1.95, 'gpus': 500, 'waiting': 1}
        assert call['entries'] == ['20201120', '20201125-100000', '20201201'] and call['snapshots'] == ['sheet.yaml']
        assert call['files'] == 6 and call['most'] == 1
    assert s['direct_same'] is True
    assert s['kept_private'] == 0
    # the memory worked meanwhile: the files of the public artifact were kept, and not parsed at the second read
    assert s['public'] == [0, 0] and s['kept_public'] == 16 and s['public_parsed_again'] == 0
    assert s['memory']['files'] == 16


def test_a_call_without_the_key_never_gets_what_a_holder_of_it_read(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    # a clear file beside a sealed one of the same name: the holder of the key reads the sealed one (twice), then a
    # call without the key reads the clear one (twice), then the holder again - and nothing of either is kept
    holder, nobody, holder_again, kept = fine(story['sealed'])['beside']
    assert holder == [[1.95], [1.95]] and holder_again == [[1.95]]
    assert nobody == [[7.77], [7.77]]
    assert kept == 0


def test_a_repository_protected_while_a_process_runs_is_dropped_from_its_memory(story):
    if not story['sodium']:
        pytest.skip('no libsodium on this Python')
    s = fine(story['later'])
    values = {'rent': 8, 'racks': 3}
    assert s['plain'] == [[0, values, ['sheet.yaml']]] * 2
    assert s['kept_plain'][0] == 3 and s['kept_plain'][1] == 0 and s['kept_plain'][2] == 16
    assert s['protect'] == 0 and s['sealed_on_disk'] == ['sheet.yaml.fpk', 'terms.yaml.fpk']

    # locked: not found, and the memory holds nothing any more - of that repository or of any other
    assert s['locked'][0] == 16 and s['after_locked'] == [0, 0]
    # open: the same answers, each sealed file parsed at each of the two reads, none kept
    assert s['opened'] == [[0, values, ['sheet.yaml']]] * 2
    assert s['fired'] > 10 and s['parsed_sealed'] == [2, 2, 2] and s['kept_sealed'] == 0


def test_the_memory_is_bounded_and_the_file_kept_first_goes_first(story):
    b = fine(story['bounds'])
    assert b['fired'] > 100
    parsed, kept, the_last_ones = b['got']['files']
    assert parsed > 100 and kept == 7 and the_last_ones is True
    assert b['got']['bytes add up'] is True
    assert b['got']['bytes'] == [0, True, True, True]
    # a file larger than an eighth of the bound was read, and is not kept
    assert b['got']['large'] == [True, True, ['20200117/long.yaml']]


def test_threads_read_at_once(story):
    for name in ('threads', 'threads_roomy'):
        t = fine(story[name])
        asks = 2 * sum(len(ASKS[a]['dates']) for a in ('s-fix', 's-basic', 's-times', 's-conflict'))
        assert t['errors'] == [] and t['wrong'] == 0 and t['reads'] == 8 * 6 * asks, (name, t)
        assert t['adds_up'] is True and t['main_pass'] is True
    assert fine(story['threads'])['files'] <= 5
    assert fine(story['threads_roomy'])['hits'] > 5000


def test_the_memory_belongs_to_one_process(story):
    p = fine(story['process'])
    assert p['mine']['files'] == 16 and p['mine']['hits'] == 16 and p['still_mine'] == p['mine']
    # a process started anew has built nothing; a forked one starts empty
    assert p['spawned'] == [True, {'on': True, 'files': 0, 'bytes': 0, 'hits': 0, 'kept': 0}]
    if p['forked'] is not None:
        assert p['forked'] == [0, 0]
    # ... as a process with another number than the one that made the memory does
    assert p['fired'] > 0 and p['other']['files'] == 0 and p['other']['hits'] == 0


def test_a_process_that_reads_no_dated_records_builds_nothing_for_them(story):
    s = fine(story['start'])
    assert s == {'at_import': True, 'found': 1, 'after_a_call': True}
