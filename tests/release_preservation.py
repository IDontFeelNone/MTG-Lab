"""Test-only accounting for the isolated additions over PR 282."""
from hashlib import sha256

PINS = {
    'src/release_intelligence/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'src/release_intelligence/__main__.py': 'e53bd7611a373429e26f21f0033562d25eea7633fe71e9bbe3949c88d5c28e57',
    'src/release_intelligence/batches.py': 'c4c81b5dc7f07fcc460d31a687ff766ce9cd42a8801e4fd59c0a8e5ac99aab6a',
    'src/release_intelligence/companion.py': '96c5c3e9693ac04fb1188fa294cf0548844c9cb71c2f555e494066795791f8ae',
    'src/release_intelligence/companion_scryfall.py': '37ffa8b3323e205534054d17f0a1a925adbf512d788aa304de6fc1f01d510049',
    'src/release_intelligence/dynamics.py': '24787ea563792d14d4044c0d4c0181d7e4a81c4f10d8c033d8af84b2b8b0d157',
    'src/release_intelligence/dynamics_schema.py': '095888c17935ec2f0980302debaa1e00979a8ff5aea5d750af3f2c03c1d34e05',
    'src/release_intelligence/evidence.py': '5a30fded39f4199378c2c6f3aeb31317407cf4ea1bec57ef9481c841192d1d41',
    'src/release_intelligence/inference.py': 'b364e9a4cafcc47ec88167efdece9ed95b62cbb179643a83ad1c076b5a0c6cf0',
    'src/release_intelligence/insights.py': 'd6a79e594be3b43111d2351f188782e79cbf7d82c0a329f9ef6aaa64d6a6c36c',
    'src/release_intelligence/population.py': 'b42c2b80b28d8dcaa2013b6172ab812e3053b5dc20aad9e26ff719b77bb69fe5',
    'src/release_intelligence/recognition.py': 'ff44c90a1a53bc532b18f632a3436e04fe8d1281f3f14dba11cb48abdb1db017',
    'src/release_intelligence/roster.py': 'c11501227a2c0c37d7b14207a2b98aa9c9250b2f9e8c8fd43af88a66778c397e',
    'src/release_intelligence/search.py': 'd5e093f20a97d81835dc1602594226a52a3295ae9356d00e9e1848c2156f6d46',
}


FIRST_CORRECTION = {
    'src/release_intelligence/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'src/release_intelligence/__main__.py': '884a9b52f303b2d34139f175a9b762e247b703479b2139d9217d78a40e099fd0',
    'src/release_intelligence/admission.py': '61461aebf8a6a012def0fba403e4664ce2502636b706aca783d59a10e6bd2936',
    'src/release_intelligence/admission_snapshot.py': '95bcd31cebaf92955150396ac6f93cb76420ac057d9484e204ba6fefeaaf0ace',
    'src/release_intelligence/batches.py': 'c4c81b5dc7f07fcc460d31a687ff766ce9cd42a8801e4fd59c0a8e5ac99aab6a',
    'src/release_intelligence/companion.py': '83d46d4ef2d24e6f856b8419ccb0231eead6893169aa40e3d40043f3bc752434',
    'src/release_intelligence/companion_scryfall.py': '37ffa8b3323e205534054d17f0a1a925adbf512d788aa304de6fc1f01d510049',
    'src/release_intelligence/dynamics.py': '24787ea563792d14d4044c0d4c0181d7e4a81c4f10d8c033d8af84b2b8b0d157',
    'src/release_intelligence/dynamics_schema.py': '095888c17935ec2f0980302debaa1e00979a8ff5aea5d750af3f2c03c1d34e05',
    'src/release_intelligence/evidence.py': '5a30fded39f4199378c2c6f3aeb31317407cf4ea1bec57ef9481c841192d1d41',
    'src/release_intelligence/extraction.py': 'bcf35936a977fd2e0c103e17cdd575296206f0cece82ff8d524a98a9a9844e3d',
    'src/release_intelligence/extraction_text.py': '020fb66970bf75c46cc48d46b6382ab1a6bba23f14568dde1f1c8dd3976d30f6',
    'src/release_intelligence/inference.py': '4403d14dcab32a67f20d68d7987e295ce41e97762361ea0bcd27086c3a307cfd',
    'src/release_intelligence/insights.py': 'd6a79e594be3b43111d2351f188782e79cbf7d82c0a329f9ef6aaa64d6a6c36c',
    'src/release_intelligence/population.py': 'f774fd4c781f51e0289894b1e90a57f9c4794b1dd6f1cb492e22120704b4b6ea',
    'src/release_intelligence/recognition.py': 'ff44c90a1a53bc532b18f632a3436e04fe8d1281f3f14dba11cb48abdb1db017',
    'src/release_intelligence/retained.py': '3d19e22a146b02b2f55197b27126a0a080999fb881de24d88e392eb6c9e322dc',
    'src/release_intelligence/roster.py': 'c11501227a2c0c37d7b14207a2b98aa9c9250b2f9e8c8fd43af88a66778c397e',
    'src/release_intelligence/search.py': 'a606879841fc2460934eed85630b23f6b591e0b1b8c4424dd9b140ba2f7072d0',
    'src/release_intelligence/setup.py': '8e7ebd4f82347e524d9aaae67e8682ae8cbce26c2f27a13fe00a8d6c4a5a5aa2',
}


FAILED_DIAGNOSTICS = {
    **FIRST_CORRECTION,
    'src/release_intelligence/inference.py': '57172396d2eba76f1a63b52e2a352818868ffbc8d11daf5d969df483e3b8f790',
    'src/release_intelligence/companion.py': '4a3558c70e292de1c6d64342d7aef407c5e1ecec51efa18714e0b4b439bed160',
}


MOVEMENT = {**FAILED_DIAGNOSTICS,
           'src/release_intelligence/inference.py': '937304698a55639494640137c243e0ca5add225ee8fb3b84ef0ae8b5cf5b0638'}


CURRENT = {**MOVEMENT,
           'src/release_intelligence/admission.py': '0d61e07e317c3be157f6cdac9345db9d752d564c3efaaa516a77363836e35c9d'}


def addition(path, root):
    name = path.relative_to(root).as_posix()
    if name not in CURRENT:
        return False
    if (not path.is_file() or any(x.is_symlink() for x in (path,*path.parents))
            or path.stat().st_mode & 0o111 or sha256(path.read_bytes()).hexdigest()!=CURRENT[name]):
        raise AssertionError('changed release-bound intelligence')
    return True
