"""
Licensed under the Apache License, Version 2.0.
See the COPYRIGHT and LICENSE files in the project root for details.

Helpers of the tests of `cx repo exchange` (test_exchange_which_follows.py, test_exchange_stopped.py,
test_exchange_sealed_lists.py): copies of one repository as folders, the exchange called as the command calls it
(cmeta.exchange.exchange), a run that is stopped at the n-th call that changes the disk, and - for a protected repository -
the engine's own readers and writers with a made-up key. No home, no process of a command, made-up names only.
"""

import os
import pathlib
import shutil
import subprocess
import sys

import cmeta
from cmeta import exchange as ex
from cmeta import protected as pr

REPO = 'repo,f4f792ab40c7498f'
REPORT = 'report,bfc4321ed14f4ac5'
DESC = 'report/p1/_desc.yaml'
DAY = 'report/p1/ck/20260301/facts.yaml'


def write(root, place, data):
    p = pathlib.Path(root, *place.split('/'))
    p.parent.mkdir(parents = True, exist_ok = True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    return p


def files(root):
    """{path: bytes} of a copy, without the exchange's own list and the locks that a killed run leaves."""
    root = pathlib.Path(root)
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*')
            if p.is_file() and not p.name.startswith(ex.LIST_FILE) and not p.name.endswith('.lock')}


def facts(**values):
    return 'list:\n' + ''.join('- {name: %s, value: %s}\n' % x for x in sorted(values.items()))


def moved(r, told = False):
    """What moved; _versions.yaml, which a run writes itself (`told`), only where it is asked for."""
    return sorted((x['to'], x['kind'], x['path']) for x in r['moved'] if told or x['kind'] != 'told')


def left(r, kind = None):
    return sorted((x['path'], x['kind']) if kind is None else x['path'] for x in r['left'] if kind in (None, x['kind']))


class Copies:
    """Copies of one repository in clear, by default two: a and b."""

    def __init__(self, box, names = 'ab', more = None):
        self.box = pathlib.Path(box)
        self.box.mkdir(parents = True, exist_ok = True)
        self.root = {n: self.box / n for n in names}
        first = self.root[names[0]]
        self.uid = '0a1b2c3d4e5f6071'
        write(first, '_cmr.yaml', self.descriptor())
        for n in (1, 2):
            write(first, 'report/p%d/_cmeta.yaml' % n, 'artifact: p%d,%s\ncategory: %s\nname: made up %d\n' % (n, str(n) * 16, REPORT, n))
            write(first, 'report/p%d/_desc.yaml' % n, 'about: first\n')
            write(first, 'report/p%d/ck/20260301/facts.yaml' % n, facts(size = 96))
        for place, data in (more or {}).items():
            write(first, place, data)
        self.made(first)
        for n in names[1:]:
            shutil.copytree(first, self.root[n])

    def descriptor(self):
        return 'artifact: atlas,%s\ncategory: %s\n' % (self.uid, REPO)

    def made(self, root):
        pass

    def keep(self):
        return str(self.box / 'keep')

    def x(self, a, b, **words):
        return ex.exchange(str(self.root[a]), str(self.root[b]), keep = self.keep, **words)

    def w(self, n, place, text, at = None):
        write(self.root[n], place, text)
        self.written(n, place, at)

    def written(self, n, place, at):
        """The moment that a file gives as the one at which it was written (seconds since 1970)."""
        if at is not None:
            os.utime(self.root[n].joinpath(*place.split('/')), (at, at))

    def beside(self, n, place = DAY):
        """The versions that lie beside a file of a dated entry in a copy: {name: text}."""
        folder, _, name = place.rpartition('/')
        names = [x.name[:-len(pr.SUFFIX)] if x.name.endswith(pr.SUFFIX) else x.name for x in sorted(self.root[n].joinpath(*folder.split('/')).iterdir())]
        return {x: self.r(n, folder + '/' + x) for x in names if (pr.version_of(x) or ('',))[0] == name}

    def r(self, n, place):
        p = self.root[n].joinpath(*place.split('/'))
        return p.read_bytes().decode('utf-8') if p.is_file() else None

    def rm(self, n, place):
        self.root[n].joinpath(*place.split('/')).unlink()

    def list_of(self, n):
        return self.root[n] / ex.LIST_FILE

    def now(self, n, alias = 'p1'):
        """The records of an artifact as the engine reads them: {name: value}."""
        return {r['name']: r['value'] for r in pr.records(str(self.root[n] / 'report' / alias))}

    def kept(self):
        """What lies in the keep: the bytes of each version."""
        k = pathlib.Path(self.keep())
        return [p.read_bytes() for p in sorted(k.rglob('*')) if p.is_file() and p.name != 'kept.jsonl'] if k.is_dir() else []

    def texts(self, n, alias = 'p1'):
        """Every version of the dated file of an artifact that is read in a copy: {entry: text}."""
        base = self.root[n] / 'report' / alias / 'ck'
        got = {e: self.r(n, 'report/%s/ck/%s/facts.yaml' % (alias, e)) for e in sorted(os.listdir(base))}
        return {e: text for e, text in got.items() if text is not None}

    def odd(self, n):
        """What is not as it should be in a copy, for a holder of the key."""
        return {}

    def word(self):
        """What a process of its own needs for the key: nothing."""
        return ''


def fresh():
    """What a new process knows: nothing."""
    pr.forget()
    for kept in (pr._lists, pr._serials, pr._unread):
        kept.clear()
    pr.refresh()


class SealedCopies(Copies):
    """Copies of one protected repository (strict: sealed-only), with a made-up key and a made-up team that reads it."""

    def __init__(self, box, names = 'ab', strict = True, more = None):
        self.strict = strict
        P, S = pr.P(), pr.sodium()
        self.team, self.key = P.new_key(), P.new_key()
        self.readers = [{'key': 't-team,00000000000000aa', 'kind': 'team', 'who': 'a made-up team', 'public': P.team_pair(S, self.team)[0]}]
        fresh()
        super().__init__(box, names, more)
        fresh()

    def descriptor(self):
        return super().descriptor() + 'protected:\n  key_file: _cmr.protected.fpk\n' + ('  sealed_only: yes\n' if self.strict else '')

    def made(self, root):
        pr.write_key_file(str(root), self.readers, self.key, self.uid)
        pr.seal_repository(str(root), self.key, anew = True)

    def key_at(self, folder):
        return pr.open_key_file_with_team(str(folder), self.team, self.uid)

    def x(self, a, b, key = True, **words):
        """An exchange with the key of the first copy (key: True), without one (None), or with another one."""
        fresh()
        key = self.key_at(self.root[a]) if key is True else key

        def same_key(folder):
            try:
                return self.key_at(folder) == key
            except Exception:
                return None

        try:
            return super().x(a, b, key = key, same_key = same_key, **words)
        finally:
            fresh()

    def row(self, n):
        return pr._row_at(str(self.root[n]))

    def w(self, n, place, text, at = None):
        """Written by the engine's own writer, as a holder writes."""
        fresh()
        path = str(self.root[n].joinpath(*place.split('/')))
        os.makedirs(os.path.dirname(path), exist_ok = True)
        put = pr.write_meta if place.rpartition('/')[2] in pr.META_NAMES else pr.write_sealed
        put(self.row(n), self.key_at(self.root[n]), path, text if isinstance(text, bytes) else text.encode('utf-8'))
        self.written(n, place + pr.SUFFIX, at)
        fresh()

    def r(self, n, place):
        """Read by the engine's own reader: the text, None (it is not there), or the name of the refusal."""
        fresh()
        row, key, path = self.row(n), self.key_at(self.root[n]), str(self.root[n].joinpath(*place.split('/')))
        try:
            return pr._opened(row, path, key).decode('utf-8') if pr._view(row, key, path) == 'sealed' else None
        except Exception as e:
            return type(e).__name__
        finally:
            fresh()

    def rm(self, n, place):
        """A sealed file removed by a holder: its line in the sealed list goes with it."""
        fresh()
        row, key = self.row(n), self.key_at(self.root[n])
        with pr.turn(row['root']):
            L = pr._list_to_write(row, key) if self.strict else None
            super().rm(n, place + pr.SUFFIX)
            if L is not None:
                del L['files'][place]
                pr._write_list(row, key, L)
        fresh()

    def delete(self, n, alias):
        """An artifact removed by a holder."""
        fresh()
        row, key, place = self.row(n), self.key_at(self.root[n]), 'report/' + alias
        with pr.turn(row['root']):
            L = pr._list_to_write(row, key) if self.strict else None
            shutil.rmtree(self.root[n] / 'report' / alias)
            if L is not None:
                pr._forget_folder(L, place)
                pr._write_list(row, key, L)
        fresh()

    def odd(self, n):
        fresh()
        st = pr.status(str(self.root[n]), self.key_at(self.root[n]))
        fresh()
        names = ('waiting', 'meta_waiting', 'not_opening', 'not_listed', 'other_bytes', 'gone', 'meta_not_vouched', 'meta_changed', 'list_under_way', 'no_list')
        return {k: v for k, v in st.items() if k in names and v}

    def word(self):
        key = self.key_at(self.root['a'])
        return (key if isinstance(key, bytes) else key.encode()).hex()


# A run in a process of its own that ends without another word at the n-th call that changes the disk: before it, after it, or - a
# copy of a file, a write - in the middle of it. Locks are left out: they are the engine's own, and tested there.
STOPPED = '''
import os, shutil, sys
from cmeta import exchange as ex
a, b, keep, n, how, words = sys.argv[1:7]
n = [int(n)]
key = bytes.fromhex(os.environ['MADE_UP']).decode() if os.environ.get('MADE_UP') else None

def gate(name, real):
    def call(*x, **k):
        first = str(x[0]) if x else ''
        if '.lock' in first:
            return real(*x, **k)
        if n[0] == 0:
            if how == 'after':
                real(*x, **k)
            if how == 'half' and name == 'copyfile':
                with open(x[0], 'rb') as f, open(x[1], 'wb') as g:
                    data = f.read()
                    g.write(data[:len(data) // 2])
            print('STOPPED', name, os.path.basename(first))
            sys.stdout.flush()
            os._exit(9)
        n[0] -= 1
        return real(*x, **k)
    return call

for module, name in ((os, 'rename'), (os, 'replace'), (os, 'remove'), (os, 'mkdir'), (os, 'rmdir'), (os, 'fsync'), (shutil, 'copyfile'), (os, 'link')):
    setattr(module, name, gate(name, getattr(module, name)))
r = ex.exchange(a, b, key = key, same_key = lambda folder: True, keep = lambda: keep, **eval(words))
print('ENDED', len(r['moved']), len(r['failed']))
'''


def stopped(copies, n, how = 'before', key = True, a = 'a', b = 'b', **words):
    """(whether the run was stopped, its last line)."""
    package = pathlib.Path(cmeta.__file__).parent
    e = {k: v for k, v in os.environ.items() if not k.startswith('CMETA_')}
    e.update({'PYTHONPATH': os.pathsep.join([str(package.parent)] + ([os.environ['PYTHONPATH']] if os.environ.get('PYTHONPATH') else [])),
              'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1',
              'CMETA_HOME': str(copies.box / 'no-home'), 'CMETA_INTERNAL_REPO_PATH': str(package / 'internal-repo'), 'MADE_UP': copies.word() if key else ''})
    q = subprocess.run([sys.executable, '-c', STOPPED, str(copies.root[a]), str(copies.root[b]), copies.keep(), str(n), how, repr(words)],
                       env = e, stdin = subprocess.DEVNULL, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, timeout = 600)
    out = q.stdout.decode('utf-8', 'replace').strip()
    assert q.returncode in (0, 9), out[-2000:]
    return q.returncode == 9, out.splitlines()[-1]
