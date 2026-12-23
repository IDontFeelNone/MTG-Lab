"""Local, transient UTF-8 rulebook analysis after the intake policy checks.

No reader, path, source selector, transport, persistent index or approval here.
Only aggregates leave the processor by default. Numeric dependency graphs and
comparisons are for separately scoped local analyses. Links are lexical.
"""
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import re

MAX_BYTES = 8 * 1024 * 1024
_MAX_LINES = 120_000
_MAX_NODES = 50_000
_MAX_LINKS = 250_000
_MONTHS = ('January', 'February', 'March', 'April', 'May', 'June',
           'July', 'August', 'September', 'October', 'November', 'December')
_DATE = re.compile(r'\beffective (?:as of )?([A-Za-z]+) ([0-9]{1,2}), ([0-9]{4})\b', re.I)
_TITLE = re.compile(r'(?:Magic: The Gathering|Beacon Circuit) Comprehensive Rules')
_CHAPTER = r'[1-9][0-9]?'
_SECTION = r'[1-9][0-9]{2,3}'
_UNIT = _SECTION + r'\.[1-9][0-9]{0,3}[a-z]{0,2}'
_NUMBER = fr'(?:{_UNIT}|{_SECTION}|{_CHAPTER})'
_HEADING = re.compile(fr'({_SECTION}|{_CHAPTER})\.\s+(.+)')
_RULE = re.compile(fr'({_UNIT})\.?\s+(.+)')
_APPENDIX = re.compile(r'Appendix ([A-Z])(?:[.:] .+)?')
_EXCEPTION = re.compile(r'\b(?:exception|exceptions|except|unless)\b', re.I)
# Bound every numeric token; consume only explicit labels or decimal references.
_LINK = re.compile(fr'\b(?:(?:rules?|sections?|chapters?)\s+(?=[0-9])|(?={_UNIT}\b))', re.I)
_LABEL = re.compile(fr'({_NUMBER})(?![\w]|\.[0-9])')
_JOIN = re.compile(r'\s*(?:(?:[,;]\s*)?(?:and/or|and|or)\s+|[,]\s*)', re.I)
_RANGE = re.compile(r'\s*(?:[–—-]|(?:through|to)\s+(?=[0-9]))\s*', re.I)
_SUFFIX = re.compile(r'[a-z]{1,2}\b')
_GLOSS = re.compile(r'\bsee(?: also)? [“"]([^"”]{1,256})[”"]', re.I)
_SUBJECT = re.compile('[a-z0-9][a-z0-9_-]{0,95}')


def _check(ok, code):
    if not ok:
        raise ValueError(code)


def _digest(text):
    return sha256(text.encode('utf-8')).digest()


def _key(label):
    head, _, minor = label.partition('.')
    suffix = minor.lstrip('0123456789')
    return (int(head[:-2] or head), int(head) if len(head) > 2 else 0,
            int(minor.rstrip('abcdefghijklmnopqrstuvwxyz') or '0'), len(suffix), suffix)


def _parent(label):
    if '.' in label:
        return label.rstrip('abcdefghijklmnopqrstuvwxyz') if label[-1].isalpha() else label.split('.')[0]
    return label[:-2] if len(label) > 2 else None


def ancestors(label):
    """Strict structural ancestry. In particular 605.3 is not 605.30."""
    while (label := _parent(label)) is not None:
        yield label


def _term(name):
    # Private in-memory equality keys only. Never emitted by graph() or report().
    return 'd' + _digest(' '.join(name.casefold().split())).hex()


def _lines(raw, release):
    _check(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, 'DOCUMENT_SIZE')
    _check(type(release) is str and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', release), 'RELEASE')
    try:
        text = raw.removeprefix(b'\xef\xbb\xbf').decode('utf-8').replace('\r\n', '\n')
    except UnicodeDecodeError:
        raise ValueError('ENCODING') from None
    _check(not re.search(r'[\x00-\x08\x0b-\x1f\x7f-\x9f\ufeff\u2028\u2029]', text), 'CONTROL')
    _check(text.count('\n') < _MAX_LINES, 'LINES')
    lines = text.split('\n')
    _check(all(len(row) <= 16_384 for row in lines), 'LINE_SIZE')
    lines = [row.strip() for row in lines]
    _check(_TITLE.fullmatch(lines[0]) and lines.count('Contents') == 1, 'FORMAT')
    header = lines.index('Contents')
    _check(not any(_RULE.fullmatch(line) for line in lines[:header]), 'MISPLACED_RULE')
    markers = _DATE.findall(' '.join(lines[:header]))
    _check(len(markers) == 1, 'EFFECTIVE_MARKER')
    month, day, year = markers[0]
    try:
        actual = date(int(year), _MONTHS.index(month.title()) + 1, int(day))
    except ValueError:
        raise ValueError('INVALID_DATE') from None
    _check(actual.isoformat() == release, 'RELEASE_MISMATCH')
    return lines[0], lines[header + 1:]


def _partition(lines):
    # The first chapter recurs at the start of the body. Never count TOC
    # entries as rules or silently ignore missing/extra body headings.
    first = next((line for line in lines if line), '')
    chapter = _HEADING.fullmatch(first)
    _check(chapter and chapter[1] == '1' and lines.count(first) == 2, 'CONTENTS')
    boundary = lines.index(first, lines.index(first) + 1)
    toc = [line for line in lines[:boundary] if line]
    _check(len(toc) == len(set(toc)) and 'Glossary' in toc and toc[-1] == 'Credits', 'CONTENTS')
    rows = lines[boundary:]
    _check(rows.count('Glossary') == rows.count('Credits') == 1, 'TERMINAL_HEADINGS')
    g = rows.index('Glossary')
    c = rows.index('Credits')
    _check(c > g and any(rows[c+1:]), 'CREDITS')
    headings = [line for line in rows[:g] if _HEADING.fullmatch(line)]
    headings.append('Glossary')
    headings.extend(line for line in rows[g+1:c] if _APPENDIX.fullmatch(line))
    headings.append('Credits')
    _check(headings == toc, 'CONTENTS_MISMATCH')
    _check(not any(_RULE.fullmatch(line) or _HEADING.fullmatch(line)
                   for line in rows[c+1:]), 'MALFORMED_TAIL')
    return rows[:g], rows[g+1:c]


def _records(main, tail):
    records = {}
    bodies = {}
    parents = {}

    def start(key, kind, line, parent=None):
        _check(key not in records, 'DUPLICATE')
        _check(len(records) < _MAX_NODES, 'NODE_LIMIT')
        records[key] = kind
        bodies[key] = [line]
        if parent is not None:
            _check(parent in records, 'ORPHAN')
            parents[key] = parent

    k = None
    for line in main:
        if not line:
            continue
        match = _HEADING.fullmatch(line) or _RULE.fullmatch(line)
        if match:
            prior, k = k, match[1]
            _check(prior is None or _key(k) > _key(prior), 'ORDER')
            kind = ('subrule' if k[-1].isalpha() else 'rule') if '.' in k else (
                'section' if len(k) > 2 else 'chapter')
            start(k, kind, match[2], _parent(k))
        else:
            _check(k is not None and '.' in k, 'ORPHAN_CONTINUATION')
            _check(not re.match(r'[0-9]+(?:\.|[a-z]+\.)', line), 'AMBIGUOUS_NUMBER')
            _check(not _APPENDIX.fullmatch(line), 'APPENDIX_POSITION')
            bodies[k].append(line)
    populated = set(parents.values())
    _check(all(k in populated for k in records if '.' not in k), 'EMPTY_HEADING')

    # Blank-delimited glossary entries have one title followed by one or more
    # physical lines. Numbered senses within an entry remain definition text.
    entry = []
    appendix = None
    for line in [*tail, '']:
        marker = _APPENDIX.fullmatch(line)
        if marker or not line:
            if entry:
                _check(len(entry) >= 2 and len(entry[0]) <= 256, 'DEFINITION')
                name = _term(entry[0])
                start(name, 'definition', entry[0])
                bodies[name].extend(entry[1:])
                entry = []
            if marker:
                appendix = 'a' + marker[1]
                start(appendix, 'appendix', line)
        elif appendix is not None:
            bodies[appendix].append(line)
        else:
            _check(not _RULE.fullmatch(line), 'MISPLACED_RULE')
            entry.append(line)
    _check('definition' in records.values(), 'GLOSSARY')
    _check(all(len(bodies[key]) > 1 for key, kind in records.items()
               if kind == 'appendix'), 'EMPTY_APPENDIX')
    return records, bodies, parents


def _references(text, order, terms, remaining):
    links = []
    gaps = 0

    def add(label):
        _check(len(links) < remaining, 'LINK_LIMIT')
        links.append(label)

    pos = 0
    while match := _LINK.search(text, pos):
        at = match.end()
        label = _LABEL.match(text, at)
        pos = at + 1
        if not label:
            gaps += 1
            continue
        a = label[1]
        pos = label.end()
        while True:
            add(a)
            if sep := _RANGE.match(text, pos):
                end = _LABEL.match(text, sep.end())
                if end:
                    b = end[1]
                    pos = end.end()
                elif a[-1].isalpha() and (part := _SUFFIX.match(text, sep.end())):
                    b = _parent(a) + part[0]
                    pos = part.end()
                else:
                    gaps += 1
                    break
                if a in order and b in order and order[b] > order[a]:
                    _check(order[b] - order[a] <= remaining - len(links), 'LINK_LIMIT')
                    links.extend(order.labels[order[a]+1:order[b]+1])
                else:
                    add(b)
                    gaps += 1
            join = _JOIN.match(text, pos)
            if not join:
                break
            if label := _LABEL.match(text, join.end()):
                a, pos = label[1], label.end()
            elif a[-1].isalpha() and (part := _SUFFIX.match(text, join.end())):
                # Only a visibly delimited suffix, never the article in
                # phrases such as "and a replacement".
                end = part.end()
                if end < len(text) and text[end] not in ',.;:)' and not _JOIN.match(text, end):
                    break
                a, pos = _parent(a) + part[0], end
            else:
                break
    for match in _GLOSS.finditer(text):
        name = _term(match[1])
        if name in terms:
            add(name)
        else:
            gaps += 1
    return links, gaps


class _Order(dict):
    def __init__(self, records):
        self.labels = [k for k in records if k[0].isdigit()]
        super().__init__((key, i) for i, key in enumerate(self.labels))


@dataclass(frozen=True, repr=False)
class _Index:
    release: str
    _family: str
    _types: dict
    _parents: dict
    _dependencies: dict
    _signatures: dict
    _exceptions: frozenset
    _gaps: frozenset
    _statistics: dict

    def _affected(self, initial):
        # A changed parent changes child context. A changed child invalidates
        # readers of aggregate selectors, without tainting unrelated siblings.
        readers, children = defaultdict(set), defaultdict(set)
        for k, deps in self._dependencies.items():
            for other in deps:
                readers[other].add(k)
        for k, parent in self._parents.items():
            children[parent].add(k)
        direct, aggregate = set(initial), set()
        todo = deque(initial)
        while todo:
            k = todo.popleft()
            more = set(children[k])
            while k is not None and k not in aggregate:
                aggregate.add(k)
                more.update(readers[k])
                k = self._parents.get(k)
            for neighbor in more - direct:
                direct.add(neighbor)
                todo.append(neighbor)
        return aggregate

    def report(self):
        """Bodies, terms, titles, per-unit hashes and snippets never exported."""
        return dict(self._statistics, structural_gaps=len(self._affected(self._gaps)),
                    semantic_acceptance=False, execution=False)

    def graph(self):
        """Detached restricted numeric graph for approved local use only."""
        return {k: dict(kind=self._types[k], parent=self._parents.get(k),
                        references=sorted(d for d in refs if d[0].isdigit()),
                        exception_marker=k in self._exceptions, gap=k in self._gaps)
                for k, refs in self._dependencies.items() if k[0].isdigit()}

    def possible_moves(self, other):
        """Private hints only. Repeated identical bodies are ambiguous."""
        _check(type(other) is _Index and self._family == other._family, 'SOURCE_MISMATCH')
        _check(self.release < other.release, 'RELEASE_ORDER')
        before, after = self._signatures, other._signatures
        old_freq, new_freq = Counter(before.values()), Counter(after.values())
        targets = {v: k for k, v in after.items() if k[0].isdigit() and new_freq[v] == 1}
        return {k: targets[v] for k, v in before.items() if k[0].isdigit()
                and old_freq[v] == 1 and v in targets and targets[v] != k}

    def impact(self, other, dependencies, *, renumbered=None):
        """Release drift and potential moves never establish semantic continuity."""
        _check(type(other) is _Index and type(dependencies) is dict and
               len(dependencies) <= 50_000, 'DEPENDENCIES')
        before, after = self._signatures, other._signatures
        added, deleted = after.keys()-before.keys(), before.keys()-after.keys()
        altered = {k for k in before.keys() & after.keys() if before[k] != after[k]
                   or self._dependencies[k] != other._dependencies[k]}
        changes = added | deleted | altered
        candidates = self.possible_moves(other)
        moved = {} if renumbered is None else renumbered
        _check(type(moved) is dict and len(moved) <= _MAX_NODES and
               all(type(k) is str and type(v) is str and candidates.get(k) == v
                   for k, v in moved.items()), 'RENUMBER')
        affected = self._affected(changes & before.keys()) | other._affected(changes & after.keys())
        available = set(after) - other._affected(other._gaps)
        subjects = {}
        total = 0
        for subject, refs in dependencies.items():
            _check(type(subject) is str and _SUBJECT.fullmatch(subject) and
                   type(refs) is list and 1 <= len(refs) <= 64 and
                   all(type(r) is str and _LABEL.fullmatch(r) for r in refs) and
                   len(set(refs)) == len(refs), 'DEPENDENCY_SYNTAX')
            total += len(refs)
            _check(total <= _MAX_LINKS, 'LINK_LIMIT')
            required = set(refs)
            subjects[subject] = dict(impacted=sorted(required & affected),
                                     unavailable=sorted(required - available),
                                     superseded=sorted(required & moved.keys()))
        return dict(inserted=len(added), deleted=len(deleted), changed=len(altered),
                    renumber_candidates=len(candidates), checked_renumbers=len(moved),
                    affected=len(affected), subjects=subjects, refresh_all_release_bindings=True,
                    semantic_acceptance=False, execution=False)


def _parse(raw, release):
    """Call only inside a scoped operation after the exact input was verified."""
    title, lines = _lines(raw, release)
    records, bodies, parents = _records(*_partition(lines))
    frequencies = Counter(records.values())
    order = _Order(records)
    references = gaps = unresolved = exceptions = continuations = 0
    deps, signatures, incomplete, marked = {}, {}, set(), set()
    for key, lines in bodies.items():
        body = ' '.join(lines)
        refs, ambiguous = _references(body, order, records, _MAX_LINKS - references - gaps)
        references += len(refs)
        gaps += ambiguous
        _check(references + gaps <= _MAX_LINKS, 'LINK_LIMIT')
        absent = sum(ref not in records for ref in refs)
        unresolved += absent
        if absent or ambiguous:
            incomplete.add(key)
        deps[key] = frozenset(refs)
        signatures[key] = (records[key], _digest('\n'.join(lines)))
        hits = len(_EXCEPTION.findall(body))
        if hits:
            marked.add(key)
            exceptions += hits
        continuations += len(lines) - (2 if records[key] == 'definition' else 1)
    stats = dict(chapters=frequencies['chapter'], sections=frequencies['section'],
                 rules=frequencies['rule'], subrules=frequencies['subrule'],
                 definitions=frequencies['definition'], appendices=frequencies['appendix'],
                 parsed_units=len(records), unparsed_units=0, continuations=continuations,
                 references=references+gaps, resolved_references=references-unresolved,
                 unresolved_references=unresolved+gaps, exceptions=exceptions,
                 dependency_edges=sum(map(len, deps.values())) + len(parents))
    return _Index(release, title, records, parents, deps, signatures,
                  frozenset(marked), frozenset(incomplete), stats)
