"""
Licensed under the Apache License, Version 2.0.
See the cMeta COPYRIGHT and LICENSE files in the project root for details.

What of a file is DATA: the question that `cx repo exchange` (cmeta.exchange) asks of every file before it goes from one
copy of a repository into the other one.

THE LIST SAYS WHAT IS LET IN, not what is kept out. A list of what runs is never complete - a notebook, a page, a build
file, a model that is a pickle, the settings of a tool that nobody thought of -, and what it forgets comes in without a
word. So a file is data where its name says one of the known kinds of plain data (PLAIN_ENDINGS, PLAIN_NAMES) AND nothing
in it, as far as that kind can be looked into, says otherwise. Everything else is said and left until a person takes it on
a word (`--take_code`). What is held without need costs one look; what comes in without a look costs more.

WHAT IS LOOKED INTO: a YAML or JSON file (the lines that say what runs, against the version that the other side has), a
picture in SVG, a page of text, a PDF, an office document, an array of numbers. It is a look at a file that a person did
not check, and no proof: a program that opens a file can have a fault of its own.

A SEALED file is asked by its plain name and - where the key of the repository opens it - by its content. Without the key
its content cannot be looked into: `looked_into` says for which files that matters, and the report names them.

Standard library only (PyYAML, as everywhere in the engine).
"""

import ast
import html
import io
import json
import os
import re
import zipfile
import zlib

from . import protected as pr

MOST = 64 << 20                                         # bytes: a file above this is not looked into (and then it is not known as data)
FIRST = 4096                                            # bytes: what is read of a file whose content is not looked into
NODES = 200000                                          # values: what one line that says what runs may hold (names of YAML can make few bytes endless)

# --- by the name

CODE_ENDINGS = frozenset('''.py .pyw .pyc .pyo .pyd .pyz .pyx .pth .ipynb .whl .egg .pkl .pickle .joblib .pt .so .dll .dylib .exe .com .scr .msi .jar .bat .cmd
    .ps1 .psm1 .psd1 .vbs .vbe .js .mjs .cjs .jse .jsx .ts .tsx .wsf .wsh .hta .lnk .url .reg .sh .bash .zsh .fish .ksh .csh .command .service
    .desktop .pl .rb .php .lua .r .jl .tcl .sql .c .cc .cpp .cxx .h .hpp .cu .cl .go .rs .java .kt .scala .groovy .gradle .cs .swift .f90 .mk .cmake
    .html .htm .xhtml .docm .dotm .xlsm .xltm .xlam .pptm .potm .ppam'''.split())
CODE_NAMES = frozenset('''makefile gnumakefile dockerfile containerfile jenkinsfile vagrantfile procfile rakefile gemfile justfile snakefile cmakelists.txt
    claude.md agents.md agent.md gemini.md skill.md instructions.md copilot-instructions.md prompt.md system_prompt.md memory.md'''.split())
CODE_STARTS = (b'#!', b'MZ', b'\x7fELF', b'\x80\x02', b'\x80\x03', b'\x80\x04', b'\x80\x05')      # (the last four: a pickle)

# Files that a tool goes by, though their ending is one of plain data
TOOL_NAMES = re.compile(r'''\A(?:
    (?:[\w.-]*[._-])?(?:requirements|constraints)(?:[._-][\w.-]*)?\.(?:txt|in)
  | .+\.(?:prompt|instructions|agent|chatmode)\.md
  | (?:claude|agents?|gemini|copilot|skill)\..+\.md
  | (?:docker-)?compose(?:[._-][\w.-]*)?\.ya?ml
  | (?:conda|environment|env)(?:[._-][\w.-]*)?\.ya?ml
  | (?:package|package-lock|composer|bower|lerna|nx|turbo|deno|project|tsconfig[\w.-]*|jsconfig|babel\.config|launch|tasks|settings|devcontainer|mcp|\.?mcp[\w.-]*|claude[\w.-]*)\.json
  | (?:azure-pipelines|bitbucket-pipelines|appveyor|cloudbuild|buildspec|action|workflow|pipeline|taskfile|playbook|site|skaffold|kustomization|chart|helmfile|cog|dvc|mkdocs|_config|codecov|serverless|template|meta|recipe)\.ya?ml
)\Z''', re.X)

PLAIN_ENDINGS = frozenset('''.txt .md .markdown .rst .adoc .log .csv .tsv .bib .cff .srt .vtt .yaml .yml .json .jsonl .ndjson .geojson
    .png .jpg .jpeg .gif .bmp .tif .tiff .webp .avif .heic .ico .svg .mp3 .wav .flac .ogg .opus .m4a .aac .mp4 .m4v .mov .webm .mkv .avi
    .pdf .docx .xlsx .pptx .odt .ods .odp .parquet .arrow .feather .orc .avro .npy .safetensors .nc'''.split())
PLAIN_NAMES = frozenset('''readme license licence copying copyright notice authors contributors maintainers changelog changes history news todo version citation
    .gitignore .gitattributes'''.split())

SETTINGS = frozenset(['config', 'protection', 'protection.key', 'cache'])    # categories whose artifacts the engine obeys: its settings, the keys it seals for, what its tasks found
RUNS = frozenset('''app script prompt skill agent tests utils task tool program workflow pipeline template host machine'''.split())    # categories whose artifacts are there to be run, or to be followed by a program

# --- by what a YAML or JSON file says

STRUCTURED = ('.yaml', '.yml', '.json', '.geojson', '.jsonl', '.ndjson')
DESCRIPTORS = frozenset(['_cmeta', '_desc', '_cmr'])
OF_ONE = {'_cmeta': ('migrated_to',), '_cmr': ('lock',)}   # words that change what the engine does in one kind of descriptor: which artifact it goes to, what stands in the way of a write

# The words of a line that says what runs: in any YAML or JSON file, and - by any part of the word - in a descriptor alone
# (elsewhere they are words of data: the task of a benchmark, the packages of a system)
RUN_WORDS = frozenset('''cmd cmds command commands command_line exec execute run runner run_script script
    scripts shell bash powershell entrypoint entry_point hook hooks internal_func internal_func_safe
    postinstall preinstall postcreatecommand oncreatecommand'''.split())
RUN_ENDS = re.compile(r'_(cmd|cmds|command|commands|script|hook|hooks|install)\Z')
RUN_WORDS_DESCRIPTOR = RUN_WORDS | frozenset('''last_api_version base_category_default_api_versions entry_point entry_points sensitivity key_file'''.split())
RUN_PARTS = frozenset('''cmd cmds command commands cmdline exec execute executable run runs runner script scripts shell sh bash powershell hook hooks entrypoint
    install installer uninstall build compile compiler linker make cmake download downloads url urls uri uris path paths git repo repos repository image container docker
    steps step code plugin plugins import imports module modules package packages uses api automation task tasks tool tools program programs
    prepend append inherits inherit env environ sudo setup launch args argv flags'''.split())
PROVENANCE = frozenset(['generator', 'last_generator'])  # (at the top of a `_cmeta`: how the artifact was made - nothing goes by it)

ACTIVE_TEXT = re.compile(r'''<\s*(?:script|iframe|object|embed)\b | <[a-z][^<>]*[\s"'/]on[a-z]+\s*=''', re.I | re.X)
QUOTED = re.compile(r'''(?<==)\s*(?:"[^"]*"|'[^']*')''')    # (what stands in quotes in a tag: a sign < or > in it would hide the end of the tag)
ACTIVE_PICTURE = re.compile(r'''<\s*(?:[\w.-]+:)?(?:script|foreignobject|iframe|embed|object|audio|video|handler|listener|set|animate\w*)\b
    | [\s"'/][\w.-]*:?on[a-z]+\s*= | <!\s*(?:doctype[^<>\[]*\[|entity|attlist) | data\s*:\s*(?:text/html|image/svg|application) | <\?xml-stylesheet''', re.I | re.X)
ACTIVE_ADDRESS = re.compile(r'''[(=<>"'](?:javascript|vbscript|livescript):''', re.I)      # (looked for where the spaces are taken out and the characters written by number are read)
ACTIVE_PDF = re.compile(rb'/(?:JavaScript|JS|Launch|EmbeddedFiles?|RichMedia|XFA|SubmitForm|ImportData|GoToR|GoToE)(?![A-Za-z])')
ACTIVE_OFFICE = ('vbaproject', 'vbadata', 'activex', 'macrosheets/', 'dialogsheets/', 'customui', 'embeddings/', 'oleobject', 'basic/', 'scripts/')


def plain_name(place):
    """A path without the ending of a sealed file."""
    return place[:-len(pr.SUFFIX)] if place.endswith(pr.SUFFIX) else place


def _kind(place):
    """(the name in small letters, its ending, which descriptor it is - of an artifact, or of the repository - or '')."""
    name = plain_name(place).rpartition('/')[2].casefold()
    if name == pr.META_SEALED:                          # (the whole meta of an artifact of a protected repository, sealed beside its clear part)
        return name, '.yaml', '_cmeta'
    stem, ending = os.path.splitext(name)
    return name, ending, stem if stem in DESCRIPTORS else ''


def looked_into(place):
    """Whether the content of a file with this name counts, and not its name and its first bytes alone."""
    ending = _kind(place)[1]
    return ending in STRUCTURED or ending in ('.svg', '.md', '.markdown', '.rst', '.adoc', '.pdf', '.docx', '.xlsx', '.pptx', '.odt', '.ods', '.odp')


def by_name(place, base = ''):
    """Why a file is not known as plain data by its path alone, or ''. `base`: the folder of the content (`subdir:` of the
    repository's descriptor), with its slash."""
    plain = plain_name(place)
    parts = (plain[len(base):] if plain.startswith(base) else plain).split('/')
    name, ending, _ = _kind(place)
    if len(parts) > 1:
        category = parts[0].casefold()                  # (on many systems the engine finds a folder whatever its capitals are)
        if category in pr.CODE_FOLDERS:
            return 'the definition of a category'
        if category in SETTINGS:
            return 'settings or keys that the engine goes by'
        if category in RUNS:
            return 'an artifact of a category whose artifacts run (%s)' % parts[0]
    if any(p.startswith('.') for p in parts) and plain not in ('.gitignore', '.gitattributes'):
        return 'a name with a dot in front (settings of a tool)'
    if ending in CODE_ENDINGS or name in CODE_NAMES:
        return 'a file of code by its name'
    if TOOL_NAMES.match(name):
        return 'a file that a tool goes by'
    if ending not in PLAIN_ENDINGS and name not in PLAIN_NAMES:
        return 'not known as plain data by its name'
    return ''


def code_in(place, data, other = None, base = ''):
    """Why a file is code, or not known as plain data - or '': it is data. `data`: its bytes, in clear (None: sealed, or
    not read - its name alone counts); `other`: the bytes that the receiving side has in its place."""
    why = by_name(place, base)
    if why or data is None:
        return why
    if data.startswith(CODE_STARTS):
        return 'a file of code by its first bytes'
    name, ending, descriptor = _kind(place)
    if not looked_into(place):
        return _in_array(data[:FIRST]) if ending == '.npy' else ''
    if len(data) > MOST:
        return 'too large to be looked into (%d MB)' % (len(data) >> 20)
    if ending in STRUCTURED:
        return _says(ending, data, other, descriptor)
    if ending == '.pdf':
        return _in_pdf(data)
    if ending in ('.svg', '.md', '.markdown', '.rst', '.adoc'):
        return _in_text(data, ACTIVE_PICTURE if ending == '.svg' else ACTIVE_TEXT)
    return _in_office(data)


# --- a YAML or JSON file

def parsed(ending, data):
    text = data.decode('utf-8-sig')
    if ending in ('.jsonl', '.ndjson'):
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if ending.endswith('json'):
        return json.loads(text)
    import yaml
    return yaml.load(text, Loader = getattr(yaml, 'CSafeLoader', yaml.SafeLoader))


def digits_of_values(place, data, key = None):
    """What a YAML or JSON file says, variable by variable: {the name of a record of its list, or a key of its dictionary: 12
    digits of that name and its value} - the same digits for the same value, made with the key in a protected repository. {} where
    the file is neither; a name that comes twice is left out. Raises where the file cannot be read."""
    what, said, twice = parsed(os.path.splitext(plain_name(place))[1].lower(), data), {}, set()
    rows = what['list'] if isinstance(what, dict) and isinstance(what.get('list'), list) else what
    if isinstance(rows, list):
        rows = [(r.get('name') or r.get('uuid'), r) for r in rows if isinstance(r, dict)]
    for name, value in rows.items() if isinstance(rows, dict) else rows if isinstance(rows, list) else ():
        if name not in (None, ''):
            twice.update([str(name)] if str(name) in said else ())
            said[str(name)] = pr.digits_of(('%s\0%s' % (name, _flat(value))).encode('utf-8', 'replace'), key)
    return {name: x for name, x in said.items() if name not in twice}


def _says(ending, data, other, descriptor):
    try:
        says = words_in(parsed(ending, data), descriptor)
    except Exception:
        return 'a YAML or JSON file that cannot be read: what it says is not known'
    try:
        said = words_in(parsed(ending, other), descriptor) if other is not None else set()
    except Exception:
        said = set()
    return 'lines that say what runs: ' + ', '.join(sorted(set(w for w, _ in says ^ said))) if says != said else ''


def _runs(word, value, descriptor):
    """Whether a line with this word and this value says what runs."""
    if not value or isinstance(value, float):
        return False
    low = word.lower()
    if low in OF_ONE.get(descriptor, ()):
        return True
    if isinstance(value, bool):
        named = descriptor and low in RUN_WORDS         # (`shell: yes`)
    elif isinstance(value, int):
        named = 'version' in low
    else:
        named = True
    if not named:
        return False
    if low in (RUN_WORDS_DESCRIPTOR if descriptor else RUN_WORDS) or RUN_ENDS.search(low):
        return True
    return descriptor and any(part.lower() in RUN_PARTS for part in re.findall(r'[A-Z]?[a-z]+|[A-Z]+', word))


def words_in(data, descriptor = ''):
    """The lines of a YAML or JSON value that say what runs: a set of (word, value as text). `descriptor`: which one the file
    is, or ''. A manifest of Kubernetes, which starts containers, is one such line as a whole."""
    out, seen, todo = set(), set(), [data]
    while todo:
        x = todo.pop()
        if isinstance(x, (dict, list)):
            if id(x) in seen:
                continue                                # (an alias of YAML: looked at once)
            seen.add(id(x))
        if isinstance(x, list):
            todo.extend(x)
        elif isinstance(x, dict):
            keys = set(str(k).lower() for k in x)
            if 'apiversion' in keys and 'kind' in keys:
                out.add(('apiVersion', _flat(x)))
            for k, v in x.items():
                if descriptor and x is data and k in PROVENANCE:
                    continue
                if _runs(str(k), v, descriptor):
                    out.add((str(k), _flat(v)))
                todo.append(v)
    return out


def _flat(value):
    """A value as text, the same for the same value. Raises where it has no end."""
    out, todo = [], [(value, 0)]
    while todo:
        x, deep = todo.pop()
        if deep > 100 or len(out) > NODES:
            raise ValueError('a value without an end')
        if isinstance(x, dict):
            out.append('{%d' % len(x))
            for k in sorted(x, key = str):
                todo.append((x[k], deep + 1))
                todo.append((str(k), deep + 1))
        elif isinstance(x, (list, tuple, set)):
            out.append('[%d' % len(x))
            todo.extend((y, deep + 1) for y in x)
        else:
            out.append(json.dumps(x, default = str))
    return ' '.join(out)


# --- an array, a page, a picture, a document

def _in_array(data):
    """The words in front of an array (NumPy) say of what kind its values are: numbers and texts of one length are let in.
    Objects of Python lie there as a pickle."""
    start = 10 if data[6:7] == b'\x01' else 12
    size = int.from_bytes(data[8:start], 'little')
    try:
        if not data.startswith(b'\x93NUMPY') or start + size > FIRST:
            raise ValueError
        todo = [ast.literal_eval(data[start:start + size].decode('utf-8').strip())['descr']]
        while todo:
            kind = todo.pop()
            if isinstance(kind, str) and not re.match(r'\A[|<>=]?[?biufcSUVmM][0-9]*(\[[0-9A-Za-z]+\])?\Z', kind):
                return 'an array that holds objects of Python (a pickle), or values of a kind that is not known'
            todo.extend(() if isinstance(kind, str) else (field[1] for field in kind))
    except Exception:
        return 'an array whose first words cannot be looked into'
    return ''


def _in_text(data, active):
    if b'\0' in data:
        return 'a text that is written in a way that cannot be looked into'
    text = data.decode('utf-8', 'replace')
    found = active.search(text) or active.search(QUOTED.sub(' ', text)) or ACTIVE_ADDRESS.search(re.sub(r'[\x00-\x20]+', '', html.unescape(text)))
    return 'it holds what a browser runs (%s)' % re.sub(r'\s+', ' ', found.group(0)).strip()[:40] if found else ''


def _in_pdf(data):
    if b'%PDF' not in data[:1024]:
        return 'no PDF, though its name says so'
    # (its words: what stands outside of the packed parts, and the packed parts that hold words)
    parts, room, at = [], MOST, 0
    for m in re.finditer(rb'(?<!end)stream\r?\n', data):
        if m.start() >= at:
            end = data.find(b'endstream', m.end())
            if end < 0:
                break
            parts.append(data[at:m.start()])
            at = end + 9
    parts = [b' '.join(parts + [data[at:]])]
    if b'/Encrypt' in parts[0]:
        return 'a PDF that is locked: what it says is not known'
    for m in re.finditer(rb'/ObjStm.{0,600}?stream\r?\n', data, re.S):
        try:
            part = zlib.decompressobj().decompress(data[m.end():], room)
        except zlib.error:
            return 'a PDF with a part that cannot be looked into'
        room -= len(part)
        if room <= 0:
            return 'a PDF with a part that cannot be looked into'
        parts.append(part)
    for part in parts:
        found = ACTIVE_PDF.search(re.sub(rb'#([0-9A-Fa-f]{2})', lambda x: bytes([int(x.group(1), 16)]), part))
        if found:
            return 'a PDF that says what runs, or carries files (%s)' % found.group(0).decode('ascii')
    return ''


def _in_office(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            room = MOST
            for x in z.infolist():
                name = x.filename.casefold().replace('\\', '/')
                if any(word in name for word in ACTIVE_OFFICE):
                    return 'a document with macros, or with other files inside (%s)' % x.filename[:60]
                if not name.endswith(('.xml', '.rels')):
                    continue
                room -= x.file_size
                if room < 0:
                    return 'a document that is too large to be looked into'
                part = z.read(x)
                if name.endswith('.rels') and re.search(rb'(?i)external', part) and re.search(rb'(?i)attachedtemplate|oleobject|/frame|externallink', part):
                    return 'a document that takes a part of itself from somewhere else'
                if re.search(rb'\bDDE(?:AUTO)?\b|ddeLink|<script:|script:event-listener', part):
                    return 'a document that starts something when it is opened'
    except Exception:
        return 'a document that cannot be looked into'
    return ''
