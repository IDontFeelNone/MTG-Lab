"""Exact test-only delta from canonical PR 281. Never used to admit evidence."""
import hashlib

BASE = '7cc4e961b0cf61a277d557e99ea99faf4f3cd6c3'
TREE = '0dc2f7f54af177d489d93dd79999a187ed520df1'
PINS = {
    'src/research_knowledge/__init__.py': 'c69fc0d5526708a4747def5b1cdf45fd092f9ec5906905297533f4e1c1985ef3',
    'src/research_knowledge/__main__.py': 'db0d6c4d0026fa3adfe680f372b8b1b8050214a9cc3bb3830a80507890deb98f',
    'src/research_knowledge/applicability.py': '700e9d7077844f519ad913c105b03d3a75fc8f33d41fe5135d81196cc3b75c81',
    'src/research_knowledge/cards.py': '7e06760a75249068703bedbaeae503b1518af7039500b31fa7977a1242d7b964',
    'src/research_knowledge/discovery.py': '3942f7b87336f1e5980bf0601297af61eadaddd4cec4c5d2f22805ef359e1d1f',
    'src/research_knowledge/document.py': '0f5d9aaf6d1fb76474ab3b0b64c119c9b45a911c7d6056429d3a3baef2deef2e',
    'src/research_knowledge/effects.py': '3841e918f9cce11a10ef13bc9f011ab955fe88f6f2b3762ee588fb6692733b97',
    'src/research_knowledge/engine.py': 'fb2a65a7cda5b91a93b7d5bbfcf7834d8835181e22f756f2c6b22b0e3491ee28',
    'src/research_knowledge/examples.py': 'a9fffc82028d3c981c2fbe8855263e33052bcc98674d00ebd1faa62546b9fa2a',
    'src/research_knowledge/local.py': '2127a9208399de1cd1f2990147a88a18bfbc3804e7f2f42606721a55ebcb1e06',
    'src/research_knowledge/policy.py': 'ef8d226ea385c7a1e2c931f0724d7e38d53a54bdebdc9eaca00be73ae56e3620',
    'src/research_knowledge/population.py': 'bbd09efa807e1793995f36da2dc5996d63d8a6f9022ee39df6b12aec199168e4',
    'src/research_knowledge/state.py': '72e4212c17aab336344b8ab4ac21565dc6d4b74d3caadda2b673030e4f3798b6',
}

# Reviewed PR 282 corrections only. The earlier source inventory stays above.
CORRECTIONS = {
    'src/research_knowledge/cards.py': '3cfa065c0828e69098e82fb9f1c182c442c7cc3fd28d3afe9fc38b5ef6a2b32a',
    'src/research_knowledge/discovery.py': 'ee808fb4e6418d438273fa8b8f235033b7361bbf67845b4c31a1fa5b4a432391',
    'src/research_knowledge/document.py': 'cd806fa25868d9a0fe8b0e18478d85ee87e9a55a045809b17b510458b0666d35',
    'src/research_knowledge/effects.py': '58ccc7fb5e34c2eccbbb98e8e3a8a358d1d1a9e43616bd01c3f29eb47be634a8',
    'src/research_knowledge/local.py': '4ec4cdfdc77c920c771075560ffe0283bb6a3f8766c3acaf2209187c58d9e1d2',
}


def addition(path, root):
    import release_preservation
    if release_preservation.addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in PINS:
        return False
    if (not path.is_file() or any(x.is_symlink() for x in (path, *path.parents))
            or path.stat().st_mode & 0o111 or hashlib.sha256(path.read_bytes()).hexdigest() != CORRECTIONS.get(name, PINS[name])):
        raise AssertionError('knowledge extension changed')
    return True
