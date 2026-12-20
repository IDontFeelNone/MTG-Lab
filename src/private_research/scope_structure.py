"""Internal parser for the Relay fixture dialect of hierarchical rule text.

Only scope.index and scope.compare select material. There is no source resolver
or real document reader here. Cross-references are dependency edges, never
procedural calls. Exclusions cannot satisfy a dependency.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from evidence.contracts import sha256_identity
from .scope import Refused

_UNIT = r"[1-9][0-9]{2}\.[1-9][0-9]{0,2}[a-z]?"
_NUMBER = re.compile(fr"(?P<label>{_UNIT}|[1-9][0-9]{{2}}|[1-9])\. (?P<text>[^ ].*)")
_REFERENCE = re.compile(fr"\brule ({_UNIT})(?=[,;: ]|\.(?: |$)|$)")
_MAX_BYTES = 65536
_MAX_NODES = 256


def _order(label):
    major, _, minor = label.partition(".")
    suffix = minor[-1:] if minor[-1:].isalpha() else ""
    return (int(major[0]), int(major) if len(major) > 1 else 0,
            int(minor.removesuffix(suffix) or 0), suffix)


def _parent(label):
    if len(label) == 1:
        return None
    if "." not in label:
        return label[0]
    if label[-1].isalpha():
        return label[:-1]
    return label.partition(".")[0]


def _links(text):
    refs = _REFERENCE.findall(text)
    remainder = _REFERENCE.sub("", text)
    if (re.search(r"\brules?\b|[0-9]+\.[0-9]", remainder, re.I)
            or len(refs) > 8 or len(refs) != len(set(refs))):
        raise Refused("REFERENCE_SYNTAX")
    return refs


@dataclass(repr=False)
class _Structure:
    release: str
    fingerprints: dict
    continuations: dict
    links: dict
    excluded: set

    def affected(self, initial):
        # Monotone closure, including cyclic links. No path expansion.
        affected = set(initial)
        for _ in range(len(self.links)):
            prior = len(affected)
            for key, refs in self.links.items():
                if _parent(key) in affected or affected.intersection(refs):
                    affected.add(key)
            if len(affected) == prior:
                break
        return affected

    def report(self):
        units = {key for key in self.links if "." in key}
        included = units - self.excluded
        refs = {ref for key in included for ref in self.links[key]}
        missing = refs - units
        blocked = self.affected(missing | self.excluded)
        return dict(
            chapters=sum(len(k) == 1 for k in self.links),
            sections=sum(len(k) == 3 for k in self.links),
            units=len(units), included=len(included),
            closed_links=len(included - blocked),
            missing=sorted(missing), excluded=sorted(self.excluded),
            unavailable=sorted(included & blocked),
            nodes=[dict(number=k, parent=_parent(k), links=refs,
                        continuations=self.continuations[k])
                   for k, refs in self.links.items() if k not in self.excluded],
            semantic_acceptance=False, execution=False,
        )

    def impact(self, other, dependencies):
        if type(dependencies) is not dict or not 1 <= len(dependencies) <= 32:
            raise Refused("DEPENDENCY_COUNT")
        prior, current = self.fingerprints, other.fingerprints
        changed = {key for key in prior.keys() | current.keys()
                   if prior.get(key) != current.get(key)} | (self.excluded ^ other.excluded)
        affected = self.affected(changed) | other.affected(changed)
        available = {k for k in current if "." in k} - other.excluded
        available.difference_update(other.report()["unavailable"])
        subjects = {}
        for key, refs in dependencies.items():
            if (type(key) is not str or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", key)
                    or type(refs) is not list or not 1 <= len(refs) <= 16
                    or not all(type(ref) is str and re.fullmatch(_UNIT, ref) for ref in refs)
                    or len(refs) != len(set(refs))):
                raise Refused("DEPENDENCY_SYNTAX")
            subjects[key] = dict(required=sorted(refs), impacted=sorted(affected.intersection(refs)),
                                 unavailable=sorted(set(refs) - available))
        return dict(changed=sorted(changed), affected=sorted(affected),
                    subjects=subjects, refresh_all_release_bindings=self.release != other.release,
                    semantic_acceptance=False, execution=False)


def _parse(raw, release, *, excluded=()):
    """Internal fixture kernel. Only synthetic malformed controls enter directly."""
    if type(raw) is not bytes or not 0 < len(raw) <= _MAX_BYTES:
        raise Refused("STRUCTURE_SIZE")
    if not raw.isascii() or not raw.endswith(b"\n") or re.search(rb"[^ -~\n]", raw):
        raise Refused("STRUCTURE_ENCODING")
    header, *lines = raw[:-1].decode("ascii").split("\n")
    if header != "Relay " + release or not lines:
        raise Refused("RELEASE_HEADER")
    bodies = {}
    key = None
    for line in lines:
        if not line or len(line) > 256 or line.endswith(" "):
            raise Refused("LINE_SHAPE")
        if line.startswith("  "):
            if key is None or "." not in key or line[2] in " 0123456789":
                raise Refused("INVALID_CONTINUATION")
            bodies[key].append(line[2:])
            continue
        match = _NUMBER.fullmatch(line)
        if not match:
            raise Refused("RULE_SYNTAX")
        previous, key = key, match["label"]
        if len(bodies) >= _MAX_NODES or key in bodies:
            raise Refused("DUPLICATE_OR_NODE_LIMIT")
        if previous and _order(previous) >= _order(key):
            raise Refused("RULE_ORDER")
        if _parent(key) is not None and _parent(key) not in bodies:
            raise Refused("PARENT_MISSING")
        bodies[key] = [match["text"]]
    parents = {_parent(k) for k in bodies}
    if not any("." in k for k in bodies) or any("." not in k and k not in parents for k in bodies):
        raise Refused("EMPTY_SECTION")
    if any(k not in bodies or "." not in k for k in excluded) or len(set(excluded)) != len(excluded):
        raise Refused("EXCLUSION_MISMATCH")
    excluded = set(excluded)
    links = {}
    for k, body in bodies.items():
        refs = _links(" ".join(body))
        if refs and "." not in k:
            raise Refused("HEADING_REFERENCE")
        links[k] = refs if k not in excluded else []
    return _Structure(release,
                      {k: sha256_identity("\n".join(body)) for k, body in bodies.items()},
                      {k: len(body) - 1 for k, body in bodies.items()}, links, excluded)
