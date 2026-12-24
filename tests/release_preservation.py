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


def addition(path, root):
    name = path.relative_to(root).as_posix()
    if name not in PINS:
        return False
    if (not path.is_file() or any(x.is_symlink() for x in (path,*path.parents))
            or path.stat().st_mode & 0o111 or sha256(path.read_bytes()).hexdigest()!=PINS[name]):
        raise AssertionError('changed release-bound intelligence')
    return True
