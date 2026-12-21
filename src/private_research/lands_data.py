"""Minimized historical joins and authored parameters. No source text or runtime permissions.

Card rows identify one observation each. Subject rows identify a complete
host ability within its Card, its field, and its conditional operation.
The historical decision covers the readings. The new mapping needs review.
"""
from typing import NamedTuple


class Observation(NamedTuple):
    card: str
    printing: str
    observation: str
    dossier: str


class Reading(NamedTuple):
    subject: str
    card: str
    candidate: str
    field: str
    pattern: str
    price: int
    exposure: int


OBSERVATIONS = (
    Observation(
        '0895c9b7-ae7d-4bb3-af17-3b75deb50a25',
        'e1a2139f-241f-59a3-86d6-4f3c070b52a8',
        '99eed556-06b8-4063-8d72-24f010dd372e',
        'sha256:b9c2ad7c634422e4938c016a0911eeb6c7f9663805edfb6f01224990e2531432'),
    Observation(
        '46a07b53-ff58-4bd6-80dd-ded2eb0e29a3',
        '7d33713f-d665-53c5-b64c-6f231f87da02',
        '3bce79b7-f964-4442-b3db-3ecffbba8d92',
        'sha256:025c47309f73d623564ef6aa3b1ba6a646ea9e5acc84df9089387269345b6d91'),
    Observation(
        '66ae2562-68e9-4c77-ba0a-57f8ff37f656',
        '6c3d86fb-e909-5234-be5d-52ba8b0983b4',
        'ab2f8d97-a77e-4a99-ac54-f4fd5b5d6571',
        'sha256:1868941a00d266732bee18943a07a2f566f537fd99b8d2357b8a63accf6a917b'),
    Observation(
        '7358e164-5704-4e78-9b21-6a9bf2a968ce',
        'ba922209-7f94-5910-a92f-1053503c90dd',
        '0b1cbebd-9552-4628-bbb7-e235a812063e',
        'sha256:2c12e2c4f063e6d0f3f120ce9a4f2ba04a79565a8f6dedd4de277ccb07e3e4a2'),
    Observation(
        'f25351e3-539b-4bbc-b92d-6480acf4d722',
        'c5303dc2-a1e9-595c-a64c-dff67a63c2a5',
        '10eb8117-c009-4d50-b3fb-4879081f38be',
        'sha256:838daa12cfb53634aa9699e1109863d19ed8a3937406bd9f080021ba7ff356f2'),
    Observation(
        'f3e8dc56-2810-474e-a6a7-9c3555f94ae9',
        '6c27e26c-a874-5c4d-99eb-ee4631b5bb0c',
        '125de79a-2b28-45ac-a066-92a9b73c3cb8',
        'sha256:f9005aafb851dca207caae815fd24e1a50acdf0c28f7e9150ee3f6c55b553060'),
)

READINGS = (
    Reading(
        'snow-wastes-mana',
        '46a07b53-ff58-4bd6-80dd-ded2eb0e29a3',
        'sha256:7ce81b50485c09cb3ed789db287142253b55541c067d275f6750f1c9a2bc02e5',
        'sha256:0c53f7694000b2c4298fadbf11a0607ad5f8972bc66c38fbb798e7051f33ee3f',
        'fixed_colorless', 0, 0),
    Reading(
        'port-mana',
        'f3e8dc56-2810-474e-a6a7-9c3555f94ae9',
        'sha256:142af8b66263bb182396c134e4c9efb7b6f686be5097d875743d9e67c076748a',
        'sha256:a99be0cf07d18d5a45f2894a23c8c0ea5b0f9d74ea929480578253cf6c480b63',
        'fixed_colorless', 0, 0),
    Reading(
        'port-utility',
        'f3e8dc56-2810-474e-a6a7-9c3555f94ae9',
        'sha256:8dc9ba9f08113d9ee170efeadf7e4f21022e60f3e2a5694cfd088ad3657a66da',
        'sha256:a99be0cf07d18d5a45f2894a23c8c0ea5b0f9d74ea929480578253cf6c480b63',
        'targeted_land_tapping_utility', 1, 0),
    Reading(
        'city-mana',
        'f25351e3-539b-4bbc-b92d-6480acf4d722',
        'sha256:75a3a8dd76a16138dfbd8528d2680109e3f9ca542538df6b0fe6298a63e84148',
        'sha256:fc1205f58d5b528c7eb9ffe6291a2265cd46fdffac9a69642f71eee11c2b914f',
        'unrestricted_color_choice', 0, 0),
    Reading(
        'city-damage-trigger',
        'f25351e3-539b-4bbc-b92d-6480acf4d722',
        'sha256:0a66c251fedc138c584b64ba80b36dcf1c59ba5ae34010a45c7909dfdce658e4',
        'sha256:fc1205f58d5b528c7eb9ffe6291a2265cd46fdffac9a69642f71eee11c2b914f',
        'damage_trigger_without_mana_output', 0, 1),
    Reading(
        'citadel-colorless',
        '66ae2562-68e9-4c77-ba0a-57f8ff37f656',
        'sha256:9df44dd22515ca823e3b65d3e56160b2bb6b1e756e5c691daa234cba744db013',
        'sha256:39f5e11473941c31fc4c8ef5276a356e6ce75a10dd325d188c3ff73408304ed4',
        'fixed_colorless', 0, 0),
    Reading(
        'citadel-color-choice',
        '66ae2562-68e9-4c77-ba0a-57f8ff37f656',
        'sha256:83aa0a956dd278b5362466b29664874ece949dbf6f32cf74b9777bcf47d954c1',
        'sha256:39f5e11473941c31fc4c8ef5276a356e6ce75a10dd325d188c3ff73408304ed4',
        'unrestricted_color_choice', 0, 3),
    Reading(
        'coffers-mana',
        '7358e164-5704-4e78-9b21-6a9bf2a968ce',
        'sha256:408822dc3b1df68991360cc87046c00d6c17851a491db95194208cac1eb6af48',
        'sha256:23efd58b7cd64f2a51c94c1e72afb04897ab9a826509f2cf00532c53ec92f8d7',
        'swamp_count_dependent', 2, 0),
    Reading(
        'tower-mana',
        '0895c9b7-ae7d-4bb3-af17-3b75deb50a25',
        'sha256:2073df2b692f1deccc77f14a9fd85665fa805b8cff62ca92b40424f0aa78adbc',
        'sha256:0083dc0fcf214ffeb96b30c72e680c32b5c34fd3afb8a76a982d5241c5b4ebea',
        'commander_color_context_dependent', 0, 0),
)

# Initial comparison parameters. Each reference selects the entire recorded ability.
BASE = ('snow-wastes-mana', 'port-mana', 'port-utility')
