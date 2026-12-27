# Reassessment correction for PM-283-006

Draft engineering checkpoint only. No promotion, admission, or release.
Restore the old tree at 89c334779cb1b5bc8ba06add0c2766923d341a98.
The computational freeze at d0bd5d3974511eee950221760d7c47ccfef02ac7 has identity
sha256:8712d22624adc77a2862caea41cf6f5f8e4dc532f96d202cd1a740d7385f2de2. The previous two inventories remain reproducible
in tests/release_preservation.py and tests/test_release_binding.py.

The two test artifacts produce green and draw respectively. With neither,
draw, fixed production, or fixed production plus 121.1 withdrawn, the
ready sets are {1,2}, {1}, {2}, {}. Comparing the sixteen ordered pairs
with the original equations gives 12 OUTPUT_SCOPE refusals and three
double counts. Only full to full is correct. This is an independent
equation reconstruction, not a fresh local run of the original checkout.

Reproduce the actual old behavior by copying tests/test_release_movement.py
into a disposable checkout of the old head and running the all-availability
method against its original _movement (inspect the original ten fields).
On the corrected tree run
`PYTHONPATH=src:tests python -m unittest -v test_release_movement`.
The scale test uses authored groups only. It checks identity against a clean
reconstruction for 5,000 and 20,000 parents.

Independent post-freeze seal d2d20737ad626877602c8f23ce2ea8d5f85e915a includes a five-transition
panel. Its first expected row counted parent 2 as a gain and a loss. Before
execution, the ready-set intersection {1,2,7} ∩ {2,3,6} = {2} establishes
that this is one revision and two gains and losses. The other four expected
rows are unchanged. No production changes followed the seal.

Review requires fresh local and hosted V3 validation. Older publication
receipts apply only to their original trees.

## Diagnostic compatibility correction

The first hosted run 52172499363, job 161330671245, failed
test_type_line_end_to_end_abstention. Two reason values gained a conflict
prefix. The expanded stage did not run. Keep that failed inventory as
FAILED_DIAGNOSTICS. The replacement stores the classification bit separately
and validates the unmodified gap map against independent rejection metadata.
The pre-existing provider assertion has not changed.

Revised freeze 145773816eae30faa28ff7a85aee927fba0820f6 with
sha256:5ba705ac9c55cd32fb4849b75fcf664c18260acc759941e4842bebc7fe9d3d33.
The independent post-freeze panel mixes contradictory mana, unsupported
text and blocked draw. Only the last parent can return, with no recompilation.
Appended test SHA-256 including leading newline 1516058015b6f481a60d6a73b7bcaae981084fb32c11bef153269553ef3bba93.
