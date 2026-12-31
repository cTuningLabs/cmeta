"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Makes ck_first_level_answers.json, the data of test_ck_first_level_answers.py: made-up artifacts whose dated entries
use the FIRST level of dated records alone (a folder per day, records with a start_date, snapshots - no marks, no
corrections, no times), and what the reader of an engine that has that level alone answers for them.

    python make_ck_first_level_answers.py <a folder to work in> <the file to write>

It is run once, with PYTHONPATH naming an engine tree of the first level; the file is then kept as it is. The
artifacts come from the seed below and from the hand-made ones: the same seed gives the same file. Each artifact has
a class, which says what a later reader must give for it (the test names every class).

The file: {'seed', 'dates', 'kinds': [[kind, with the file of the artifact, planned]], 'artifacts': {alias: {'class',
'files': {path: text | null for an empty folder}, 'folders', 'file': the file name that its asks name, 'asked': [the
number of the answer - for each folder, each date, each kind, in this order]}}, 'answers': [each different answer
once]}. An answer is what the reader returned, as JSON writes it (keys as text, dates as text; `path` of an entry
left out) - or {'raised': the kind of the error}.
"""

import json
import os
import pathlib
import random
import sys

from cmeta import protected as pr

SEED = 20201
DATES = [None, '2019', '2020-03', '20200610', '202009', '20201205', '20210101', '2999']
KINDS = [['entries', False, False], ['records', False, False], ['records', False, True], ['snapshots', False, False], ['records', True, False]]
DAYS = ['20200105', '20200301', '20200315', '20200601', '20200615', '20200901', '20201110', '20201201', '20201218', '20210101']
TAGS = ['', '-a', '.b', '-vendor', '.vendor', '-round-1', '.v2']
TIMES = ['-1200', '-0930', '-2027', '-235959', '-0001', '-1200-x', '-120000']
FILES = ['specs.yaml', 'res.yml', 'data.json']
NAMES = ['mem', 'tdp', 'price', 'rate']
STARTS = ['20200110', '2020-03-10', '20200610', '2020-06-20', '20200905', '2020-11-15', '20201215', '20210105', '29990101', '2020-07', '2021']


class Raw(str):
    """A YAML scalar written as it is, not quoted."""


def scalar(v):
    return str(v) if isinstance(v, Raw) else json.dumps(v, ensure_ascii = False)


def recs(*records):
    lines = ['list:']
    for rec in records:
        lines.append('- ' + ('\n  '.join('%s: %s' % (k, scalar(v)) for k, v in rec.items()) if isinstance(rec, dict) else scalar(rec)))
    return '\n'.join(lines) + '\n'


def R(name, value, **more):
    return dict({'name': name, 'value': value}, **more)


def by_hand():
    """{alias: (class, {path under the artifact: text | None for an empty folder})}"""
    a = {}
    a['plain'] = ('plain', {'ck/20200301/specs.yaml': recs(R('mem', 96, unit = 'GB'), R('tdp', 700)),
                            'ck/20200601/specs.yaml': recs(R('tdp', 750)),
                            'ck/20201001/specs.yaml': recs(R('mem', 141), R('price', 31000))})
    a['files'] = ('plain', {'ck/20200301/specs.yaml': recs(R('mem', 96), R('tdp', 700)),
                            'ck/20200301/claims.yaml': recs(R('tdp', 690), R('speed', 10)),
                            'ck/20200601/specs.yaml': recs(R('tdp', 750)),
                            'ck/20200601/claims.yml': recs(R('tdp', 740)),
                            'ck/20200601/extra.json': json.dumps({'list': [R('tdp', 1), R('j', 2)]}),
                            'ck/20200701/top.yaml': '- {name: a, value: 1}\n- {name: b, value: 2}\n',
                            'ck/20200801/top.yaml': '- {name: a, value: 3}\n'})
    a['tags'] = ('plain', {'ck/20200301-vendor/specs.yaml': recs(R('mem', 1)),
                           'ck/20200401.lab/specs.yaml': recs(R('mem', 2), R('tdp', 5)),
                           'ck/20200501-round-1/specs.yaml': recs(R('mem', 3)),
                           'ck/20200601.v1.2/specs.yaml': recs(R('tdp', 6)),
                           'ck/20200701-a b/specs.yaml': recs(R('tdp', 7))})
    a['future'] = ('plain', {'ck/20200301/specs.yaml': recs(R('mem', 96)),
                             'ck/20301231/specs.yaml': recs(R('mem', 500)),
                             'ck/29990101/specs.yaml': recs(R('mem', 999), R('far', 1)),
                             'ck/29990101/sheet.yaml': 'rev: Z\n'})
    a['empty'] = ('plain', {'ck/20200301/specs.yaml': recs(R('mem', 96)),
                            'ck/20200401': None,
                            'ck/20200501/note.txt': 'only a note\n',
                            'ck/20200601/sub/x.yaml': recs(R('mem', 1)),
                            'ck/20200701/specs.yaml': '',
                            'ck/20200801/specs.yaml': 'just a word\n',
                            'ck/20200901/specs.yaml': 'list: []\n',
                            'ck/20201001/specs.yaml': 'list:\n'})
    a['no-entries'] = ('plain', {'ck/20200301/specs.yaml': recs(R('mem', 96)),
                                 'ck/2020060/specs.yaml': recs(R('mem', 1)),
                                 'ck/20200601_foo/specs.yaml': recs(R('mem', 3)),
                                 'ck/notadate/specs.yaml': recs(R('mem', 4)),
                                 'ck/202006011/specs.yaml': recs(R('mem', 5)),
                                 'ck/20200601-/specs.yaml': recs(R('mem', 6)),
                                 'ck/20200701': 'a file, not a folder\n',
                                 'ck/20200601 copy/specs.yaml': recs(R('mem', 10))})
    a['digits-no-time'] = ('plain', {'ck/20201001-9999/specs.yaml': recs(R('u', 1)),
                                     'ck/20201001-2460/specs.yaml': recs(R('u', 2)),
                                     'ck/20201001-12/specs.yaml': recs(R('u', 3)),
                                     'ck/20201001-12345/specs.yaml': recs(R('u', 4)),
                                     'ck/20201001-20201101/specs.yaml': recs(R('u', 6)),
                                     'ck/20201001.1200/specs.yaml': recs(R('v', 6)),
                                     'ck/20201001.a/specs.yaml': recs(R('v', 7))})
    a['no-names'] = ('plain', {'ck/20200301/specs.yaml': recs({'uuid': '0f3a9c2e5b7d4e10', 'value': 1}, {'value': 2}, 'a word', 5, {'name': 7, 'value': 3},
                                                              {'name': 'gr\u00f6\u00dfe', 'value': 4}, {'name': 'a:b', 'value': 5},
                                                              {'name': '', 'uuid': 'u2', 'value': 6}, {'name': None, 'value': 7}),
                               'ck/20200601/specs.yaml': recs({'uuid': '0f3a9c2e5b7d4e10', 'value': 11}, {'name': 7, 'value': 13})})
    a['snapshots'] = ('plain', {'ck/20200301/sheet.yaml': 'model: X1\nrev: A\n',
                                'ck/20200601/sheet.yaml': 'model: X1\nrev: B\n',
                                'ck/20200601/mixed.yaml': 'list:\n- {name: m, value: 1}\nnote: with other keys\n',
                                'ck/20200601/both.yaml': recs(R('k', 1)),
                                'ck/20200701/both.yaml': 'k: 2\n',
                                'ck/20200801/both.yaml': recs(R('k', 3)),
                                'ck/20200801/sheet.json': json.dumps({'model': 'X1', 'rev': 'J'}),
                                'ck/20201001/sheet.yaml': 'model: X1\nrev: C\nlist: not a list\n'})
    a['folder'] = ('plain', {'ck/20200301/costs.yaml': recs(R('kwh', 0.10)),
                             'scenarios/cheap/20200801/costs.yaml': recs(R('kwh', 0.06)),
                             'scenarios/cheap/20200901-b/costs.yaml': recs(R('kwh', 0.05))})
    a['one-day'] = ('one day', {'ck/20200601/specs.yaml': recs(R('tdp', 1), R('mem', 10), R('same', 5)),
                                'ck/20200601-a/specs.yaml': recs(R('tdp', 2), R('same', 5)),
                                'ck/20200601.b/specs.yaml': recs(R('tdp', 3), R('mem', 30)),
                                'ck/20200601-vendor/specs.yaml': recs(R('tdp', 4)),
                                'ck/20200601-vendor/sheet.yaml': 'rev: A\n',
                                'ck/20200601.b/sheet.yaml': 'rev: B\n',
                                'ck/20200701/specs.yaml': recs(R('mem', 40))})
    a['starts-later'] = ('starts later', {
        'ck/20200301/specs.yaml': recs(R('mem', 96), R('tdp', 700), R('a', 1), R('b', 1), R('c', 1), R('d', 1)),
        'ck/20200601/specs.yaml': recs(R('mem', 141, start_date = '20200615'), R('tdp', 750, start_date = '2020-06-20'),
                                       R('a', 2, start_date = Raw('2020-06-25')), R('b', 2, start_date = 20200630),
                                       R('c', 2, start_date = '2020-07'), R('d', 2, start_date = '2021')),
        'ck/20201001/specs.yaml': recs(R('tdp', 800, start_date = '29990101'), R('mem', 200, start_date = '20201001'))})
    a['late-fact'] = ('starts anywhere', {
        'ck/20201110/facts.yaml': recs(R('rate', 4), R('cost', 80)),
        'ck/20201218/facts.yaml': recs(R('rate', 5, start_date = '2020-12-02'), R('cost', 90, start_date = '20201101'),
                                       R('late', 1, start_date = '2020-01-01'))})
    a['twice'] = ('twice', {'ck/20200301/specs.yaml': recs(R('temp', 1), R('temp', 2), R('other', 5), R(7, 1), R('7', 2)),
                            'ck/20200601/specs.yaml': recs(R('plan', 1), R('plan', 2), R('other', 6), R('other', 7))})
    a['twice-dated'] = ('twice, with dates', {
        'ck/20200301/specs.yaml': recs(R('mem', 96)),
        'ck/20200601/specs.yaml': recs(R('pair', 10, start_date = '20200101'), R('pair', 20, start_date = '20200501'), R('mem', 141),
                                       R('plan', 1), R('plan', 2, start_date = '20210101'))})
    a['time-tags'] = ('time tags', {'ck/20200601-1200/specs.yaml': recs(R('tdp', 1)),
                                    'ck/20200601.vendor/specs.yaml': recs(R('tdp', 2)),
                                    'ck/20200615-2027/specs.yaml': recs(R('plan', 1)),
                                    'ck/20200615.z/specs.yaml': recs(R('plan', 2)),
                                    'ck/20200801-0001/specs.yaml': recs(R('s', 1)),
                                    'ck/20200801-0002/specs.yaml': recs(R('s', 2)),
                                    'ck/20200801.x/specs.yaml': recs(R('s', 3))})
    a['start-time'] = ('odd starts', {
        'ck/20200301/specs.yaml': recs(R('mem', 96), R('tdp', 1), R('raw', 1), R('zone', 1), R('micro', 1)),
        'ck/20200601/specs.yaml': recs(R('mem', 141, start_date = '2020-06-15 10:00:00'), R('tdp', 2, start_date = '2020-06-15T10:00'),
                                       R('raw', 2, start_date = Raw('2020-06-15 10:00:00')), R('zone', 2, start_date = '2020-06-15T10:00:00+02:00'),
                                       R('micro', 2, start_date = '2020-06-15 10:00:00.123456'))})
    a['start-word'] = ('odd starts', {
        'ck/20200301/specs.yaml': recs(R('mem', 96), R('tdp', 1), R('q', 1), R('w', 1)),
        'ck/20200601/specs.yaml': recs(R('mem', 141, start_date = 'tbd'), R('tdp', 5), R('q', 5, start_date = 'Q3 2020'),
                                       R('w', 5, start_date = '2020-13-45'))})
    a['marks-file'] = ('marks file', {'ck/20200301/marks.yaml': recs(R('math', 5), R('art', 4)),
                                      'ck/20200301/specs.yaml': recs(R('mem', 96)),
                                      'ck/20200601/marks.yaml': 'best: 6\n',
                                      'ck/20200601/specs.yaml': recs(R('mem', 141))})
    a['list-no-list'] = ('unreadable', {'ck/20200301/specs.yaml': recs(R('mem', 96)), 'ck/20200601/specs.yaml': 'list: 5\n'})
    a['bad-yaml'] = ('unreadable', {'ck/20200301/specs.yaml': recs(R('mem', 96)), 'ck/20200601/specs.yaml': 'list: [1, 2\n  - : :\n'})
    a['bad-json'] = ('unreadable', {'ck/20200301/specs.yaml': recs(R('mem', 96)), 'ck/20200601/specs.json': '{"list": ['})
    a['keys'] = ('keys', {'ck/20200301/facts.yaml': 'list:\n- name: capacity\n  value: 1\n  2026: 100\n  2027: 150\n- name: fan\n  value: 1\n  on: 5\n'
                                                    '- name: answers\n  value: {yes: 3, no: 4, maybe: 1}\n- name: years\n  value: {2026: 100, later: 150}\n',
                          'ck/20200601/facts.yaml': 'list:\n- name: capacity\n  value: 2\n  2026: 110\n'})
    return a


def by_chance(rng, cls):
    """One artifact of a class: plain, one day (several entries of a day), starts later (a start_date not before the
    day of its entry), starts anywhere, twice (a name twice in a file), time tags (a tag that reads as a time)."""
    files, used = {}, set()
    for day in rng.sample(DAYS, rng.randint(2, 5)):
        tags = rng.sample(TAGS, 1 if cls == 'plain' else rng.choice([1, 1, 2, 3]))
        if cls == 'time tags' and rng.random() < 0.7:
            tags[rng.randrange(len(tags))] = rng.choice(TIMES)
        for tag in tags:
            entry = day + tag
            if entry.lower() in used:
                continue
            used.add(entry.lower())
            for f in rng.sample(FILES, rng.randint(1, 2)):
                if rng.random() < 0.15:
                    snap = {'rev': rng.choice('ABCDE'), 'n': rng.randint(1, 9)}
                    files['ck/%s/%s' % (entry, f)] = json.dumps(snap) if f.endswith('.json') else 'rev: %s\nn: %d\n' % (snap['rev'], snap['n'])
                    continue
                names = rng.sample(NAMES, rng.randint(1, 4))
                if cls == 'twice':
                    names = names + [rng.choice(names) for _ in range(rng.randint(1, 2))]
                    rng.shuffle(names)
                rs = []
                for name in names:
                    rec = R(name, rng.randint(1, 999))
                    if cls == 'starts later' and rng.random() < 0.5:
                        later = [s for s in STARTS if len(s.replace('-', '')) == 8 and s.replace('-', '') >= day]
                        if later:
                            rec['start_date'] = rng.choice(later)
                    if cls == 'starts anywhere' and rng.random() < 0.5:
                        rec['start_date'] = rng.choice(STARTS)
                    rs.append(rec)
                files['ck/%s/%s' % (entry, f)] = json.dumps({'list': rs}) if f.endswith('.json') else recs(*rs)
    return files


def asked(path, kind, folder, date, f, planned):
    try:
        if kind == 'entries':
            out = [{k: v for k, v in e.items() if k != 'path'} for e in pr.entries(path, date, folder)]
        elif kind == 'records':
            out = pr.records(path, date, file = f, folder = folder, planned = planned)
        else:
            out = pr.snapshots(path, date, file = f, folder = folder)
    except Exception as e:
        out = {'raised': type(e).__name__}
    return json.loads(json.dumps(out, default = str, ensure_ascii = False))


def main(box, target):
    assert not hasattr(pr, 'entry_of'), 'this engine has more than the first level of dated records'
    rng = random.Random(SEED)
    arts = dict(by_hand())
    for cls in ('plain', 'one day', 'starts later', 'starts anywhere', 'twice', 'time tags'):
        for i in range(3):
            arts['%s-%d' % (cls.replace(' ', '-'), i)] = (cls, by_chance(rng, cls))

    answers, numbers, out = [], {}, {}
    for alias in sorted(arts):
        cls, files = arts[alias]
        folder = pathlib.Path(box) / alias
        for rel, text in files.items():
            if text is None:
                (folder / rel).mkdir(parents = True, exist_ok = True)
            else:
                (folder / rel).parent.mkdir(parents = True, exist_ok = True)
                (folder / rel).write_bytes(text.encode('utf-8'))
        stems = sorted({os.path.splitext(rel.split('/')[2])[0] for rel in files if rel.startswith('ck/') and rel.count('/') == 2})
        folders = ['ck'] + (['scenarios/cheap'] if alias == 'folder' else [])
        named = stems[0] if stems else 'none'
        got = []
        for where in folders:
            for date in DATES:
                for kind, with_file, planned in KINDS:
                    text = json.dumps(asked(str(folder), kind, where, date, named if with_file else None, planned), ensure_ascii = False)
                    if text not in numbers:
                        numbers[text] = len(answers)
                        answers.append(json.loads(text))
                    got.append(numbers[text])
        out[alias] = {'class': cls, 'files': files, 'folders': folders, 'file': named, 'asked': got}

    data = {'seed': SEED, 'dates': DATES, 'kinds': KINDS, 'artifacts': out, 'answers': answers}
    with open(target, 'w', encoding = 'utf-8', newline = '\n') as h:
        json.dump(data, h, ensure_ascii = False, separators = (',', ':'))
        h.write('\n')
    print('artifacts: %d, asks: %d, different answers: %d, bytes: %d' % (len(out), sum(len(a['asked']) for a in out.values()), len(answers),
                                                                        os.path.getsize(target)))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
