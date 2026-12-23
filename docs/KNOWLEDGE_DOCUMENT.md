# Complete release analysis

The private [local entry point](../src/research_knowledge/local.py) checks the
standing operation and the exact input identity before invoking the
[in-memory parser](../src/research_knowledge/document.py). A single release
selection covers the entire included hierarchy. Reuse of an eligible scope
across editions never carries forward semantic verification. Never supply a
protected release to an engineering workspace or hosted tests.

The validation fixtures are **original, fictional documents**. The format
profile has not been verified on a complete official edition. Actual official
structure counts, completeness, mechanical coverage and release applicability
remain unknown. The September 2026 observation and prior projection history
retain their original evidentiary scope.

## Inputs and results

* English UTF-8 plain text accepts a leading BOM and LF or CRLF. A recognized
  title and one effective month, day and year in the preamble must agree with
  the selected release. The date and title are consistency checks. Authenticity
  requires separate provenance.
* The numbered chapter and section headings in Contents must repeat in order
  in the body. The reader consumes numeric chapter labels, sections with two
  additional digits, decimal rules, one- and two-letter subrules with optional
  terminal periods, and continuation lines. The first chapter starts at 1.
  Orphaned, misordered and duplicated identifiers fail. A gap in numbering
  alone does not prove an omission. Integrity depends on the complete file pin.
* Glossary entries have a term and one or more following lines, separated
  from the next term by a blank line. Numbered senses remain within the same
  definition. Optional lettered appendix headings follow the glossary. A
  Credits heading and nonempty footer close the document. The preamble,
  contents and footer are checked as framing and excluded from unit totals.
* Lexical links include decimal IDs, explicit chapter and section references,
  lists, inclusive ranges in document order, abbreviated suffixes and explicit
  quoted glossary lookups. A range with a missing endpoint creates a gap.
  Exception indicators are lexical signals. They cannot establish which
  exception governs. Overmatches, missed implicit dependencies and unknown
  natural-language forms remain possible.
* A parsed unit is one chapter, section, decimal rule, subrule, definition
  or appendix. A malformed frame or recognizable ambiguous record rejects
  the operation instead of producing a success with omitted rows.
  `unparsed_units=0` applies only to this accepted grammar. A continuation
  may contain unsupported prose. The count of references includes expanded
  lexical targets and unresolved indications. Dependency edges count
  deduplicated links per origin plus parent relationships. Structural gaps
  count affected records, including indirect and aggregate readers.
* The public-facing code path exposes private aggregate results only. It
  never emits excerpts, glossary terms, per-record body digests or a raw
  index. Release and file pins belong to the trusted host. Reproduce the
  operation with those independent pins and the same processor. A previous
  result cannot authorize the next access.

## Dependency comparison

Two strictly increasing editions of the same family can be compared.
An edit to a record's normalized lines, type or resolved link set, an
insertion or a deletion triggers recomputation in both graphs. A queue
visits readers and children. A change to a subrule also invalidates
consumers of its aggregate selectors without invalidating every sibling.
Cycles terminate. `possible_moves` requires a single identical body and
record type in each version at distinct numeric IDs. Duplicate bodies and
rewritten rules receive no automatic renumbering match. A supplied move
must match that calculation and never remaps a semantic binding silently.

For local code with appropriate authority, `graph()` returns a detached
numeric projection. Non-numeric dependencies participate internally.
`old.impact(new, {"piece": ["100.1a"]})` reports impacted, unavailable
and explicitly superseded selectors. The standard counts-only host path
supplies no subjects and discloses no selector or candidate move.
Measurements refer to changes in recorded dependencies. A reviewer must
still establish each interpretation and detect missing dependencies.

For a supplied list of edited numeric labels, `cards.invalidated` checks
each direct edit against identical, enclosing and enclosed selectors.
Changing 605.3 reaches 605.3b. Changing 605.3b does not promote 605.3 to
a direct edit that could invalidate 605.3a. This input cannot reconstruct
cross-links. Use both local indexes for transitive reference analysis.

Each comparison reports these separate populations. Count each named Card
once in a column even when several of its abilities require review. A Card
can have both a changed selector and a missing one.

| Scope | Changed and missing families | Corresponding Card totals |
|---|---|---|
| Five retained references (`tracked_families`) | `affected_families`, `unresolved_families` | `retained_affected_projections`, `retained_unresolved_projections` |
| All candidate selectors (`candidate_reviews`) | `candidate_changed`, `candidate_missing` | `affected_projections`, `unresolved_projections` |
| Candidate families including generated abilities for discovery | Same family set | `reachable_affected_projections`, `reachable_unresolved_projections` |

Before the PR 282 correction the unqualified projection totals counted only
retained references. Use the retained fields for that comparison. Reachability
can add a producer whose generated Treasure has an affected ability. These
are conservative recheck counts. No count grants semantic approval.

The parser bounds a single release at 8 MiB, 120,000 lines, 16,384 characters
per line, 50,000 records and 250,000 expanded reference indications. The
byte limit allows more than eight times the historically recorded TXT size.
The record limit permits more than twice the measured structural fixture.
A comparison accepts at most 50,000 supplied subject keys, 64 numeric
selectors each and 250,000 total. These engineering bounds and the local
process controls bound work independently of the size of any external corpus.

## Reproduce the checks

Run in the checkout with the project environment.

```sh
PYTHONPATH=src:tests python -m unittest -v test_knowledge_document
PYTHONPATH=src:tests python -m unittest -v test_knowledge_policy.Standing.test_equivalent_release_and_actual_child
```

The generated [scale fixture](../tests/test_knowledge_document.py) is
1,154,241 bytes, SHA-256
`55f051baeb6ffafbf6c1c50d4aea622c4d3410f0e5c27d656fd9888145a2c4bd`.
It contains nine chapters, 450 sections, 9,000 decimal rules, 9,000
subrules, 1,200 definitions and no appendix. The accepted index had 19,659
units, 10,200 resolved references, zero unresolved references and 28,650
dependency edges. A one-record revision affected 1,204 records and
25,000 of 50,000 original synthetic selectors. One local Python 3.12
measurement took 0.297 seconds for the first parse and aggregate computation,
0.972 seconds cumulatively through the second parse, selection and comparison,
and 72,272 KiB peak process RSS. This isolates the kernel from host approval
and file verification. The smaller fixture separately checks the isolated
approved processing path, multi-line entries, appendices and ambiguity.

Independent forward walks evaluated 64 three-record graphs, each with three
distinct mutations and three queries, against reverse dependency propagation.
The initial expansion-limit test used a nonexistent final section 950.
That endpoint correctly left an unresolved reference. The fixture retains
this control and separately exercises the work limit with section 949,
the actual final section.
