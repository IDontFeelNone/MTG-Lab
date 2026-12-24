"""Versioned analytical projections. These original hypotheses select a single
face in a restricted scenario. Neither complete card records nor Oracle data.
No engine operation dispatches on a Card name.
"""
from private_research import routes

VERSION = 'functional-projections-1'
COLORS = 'WUBRG'
HISTORICAL = {
    'Snow-Covered Wastes': ['snow-wastes-mana'],
    'Rishadan Port': ['port-mana', 'port-utility'],
    'City of Brass': ['city-mana', 'city-damage-trigger'],
    'Tarnished Citadel': ['citadel-colorless', 'citadel-color-choice'],
    'Cabal Coffers': ['coffers-mana'],
    'Command Tower': ['tower-mana'],
}


def _mana(kinds, amount=1, **args):
    return dict(op='mana', kinds=kinds, amount=amount, **args)


def _tap(kinds, amount=1, **args):
    return _mana(kinds, amount, tap=True, **args)


def _draw(price=(), **args):
    return dict(op='draw', **({'cost': list(price)} if price else {}), **args)


def _build():
    cards = {}

    def add(name, types, *abilities, toughness=None, **attributes):
        if name in cards:
            raise ValueError('DUPLICATE_BINDING')
        cards[name] = dict(types=types.split(), abilities=list(abilities), **attributes)
        if toughness is not None:
            cards[name]['toughness'] = toughness

    def creature(name, toughness, *abilities, types='creature', **kw):
        add(name, types, *abilities, toughness=toughness, **kw)

    add('Snow-Covered Wastes', 'land', _tap('C'))
    add('Rishadan Port', 'land', _tap('C'), dict(op='tap', target='land', cost=['1'], tap=True))
    add('City of Brass', 'land', _tap(COLORS), dict(op='lose', on='tap', self=True))
    add('Tarnished Citadel', 'land', _tap('C'), _tap(COLORS, loss=3))
    add('Cabal Coffers', 'land', _tap('B', 'swamps', cost=['2']))
    add('Command Tower', 'land', _tap('palette'))
    for name, color in zip(('Plains', 'Island', 'Swamp', 'Mountain', 'Forest'), COLORS):
        for prefix in ('', 'Snow-Covered '):
            add(prefix + name, 'land ' + name.lower(), _tap(color))
    add('Wastes', 'land', _tap('C'))
    add('Ancient Tomb', 'land', _tap('C', 2, loss=2))
    add('Mana Confluence', 'land', _tap(COLORS, life=1))
    add('Unknown Shores', 'land', _tap('C'), _tap(COLORS, cost=['1']))
    add('Shimmering Grotto', 'land', _tap('C'), _tap(COLORS, cost=['1']))
    add('Gaea\'s Cradle', 'land', _tap('G', 'creatures'))
    add('Tolarian Academy', 'land', _tap('U', 'artifacts'))
    add('High Market', 'land', _tap('C'), dict(op='gain', tap=True, sacrifice='creature'))
    add('Phyrexian Tower', 'land', _tap('C'), _tap('B', 2, sacrifice='creature'))
    add('Miren, the Moaning Well', 'land', _tap('C'), dict(op='gain', amount='toughness', tap=True, sacrifice='creature', cost=['3']))
    add('Reliquary Tower', 'land', _tap('C'))
    add('Darksteel Citadel', 'land artifact', _tap('C'))
    add('Seat of the Synod', 'land artifact', _tap('U'))
    add('Vault of Whispers', 'land artifact', _tap('B'))
    add('Great Furnace', 'land artifact', _tap('R'))
    add('Ancient Den', 'land artifact', _tap('W'))
    add('Tree of Tales', 'land artifact', _tap('G'))
    for name in ('Llanowar Elves', 'Elvish Mystic', 'Fyndhorn Elves'):
        creature(name, 1, _tap('G'), types='creature elf')
    creature('Birds of Paradise', 1, _tap(COLORS))
    creature('Paradise Druid', 1, _tap(COLORS), types='creature elf')
    creature('Sylvan Caryatid', 3, _tap(COLORS))
    creature('Ornithopter of Paradise', 2, _tap(COLORS), types='creature artifact')
    creature('Circle of Dreams Druid', 1, _tap('G', 'creatures'), types='creature elf')
    creature('Noble Hierarch', 1, _tap('WUG'))
    creature('Ignoble Hierarch', 1, _tap('BRG'))
    creature('Palladium Myr', 2, _tap('C', 2), types='creature artifact')
    creature('Scuttlemutt', 2, _tap(COLORS), types='creature artifact')
    for metal, gem, k in zip(('Gold', 'Silver', 'Leaden', 'Iron', 'Copper'),
                             ('Pearl', 'Sapphire', 'Jet', 'Ruby', 'Emerald'), COLORS):
        creature(metal + ' Myr', 1, _tap(k), types='creature artifact')
        add('Mox ' + gem, 'artifact', _tap(k))
    add('Sol Ring', 'artifact', _tap('C', 2))
    add('Arcane Signet', 'artifact', _tap('palette'))
    add('Manalith', 'artifact', _tap(COLORS))
    add('Darksteel Ingot', 'artifact', _tap(COLORS))
    add('Mind Stone', 'artifact', _tap('C'), _draw(['1'], tap=True, sacrifice='self'))
    add('Hedron Archive', 'artifact', _tap('C', 2),
        _draw(['2'], amount=2, tap=True, sacrifice='self'))
    add('Dreamstone Hedron', 'artifact', _tap('C', 3),
        _draw(['3'], amount=3, tap=True, sacrifice='self'))
    add('Black Lotus', 'artifact', _tap(COLORS, 3, sacrifice='self'))
    add('Lotus Petal', 'artifact', _tap(COLORS, sacrifice='self'))
    add('Worn Powerstone', 'artifact', _tap('C', 2))
    add('Basalt Monolith', 'artifact', _tap('C', 3), dict(op='untap', cost=['3']))
    add('Thran Dynamo', 'artifact', _tap('C', 3))
    add("Ashnod's Altar", 'artifact', _mana('C', 2, sacrifice='creature'))
    add('Phyrexian Altar', 'artifact', _mana(COLORS, sacrifice='creature'))
    add('Krark-Clan Ironworks', 'artifact', _mana('C', 2, sacrifice='artifact'))
    creature('Viscera Seer', 1, dict(op='scry', sacrifice='creature'))
    creature('Carrion Feeder', 1, dict(op='counter', sacrifice='creature'))
    creature('Bloodflow Connoisseur', 1, dict(op='counter', sacrifice='creature'))
    creature('Blood Artist', 1, dict(op='drain', on='death', target='player'))
    creature('Zulaport Cutthroat', 1, dict(op='drain', on='own_death'))
    add('Bastion of Remembrance', 'enchantment', dict(op='drain', on='own_death'))
    creature('Cruel Celebrant', 2, dict(op='drain', on='own_death'))
    creature('Falkenrath Noble', 2, dict(op='drain', on='death', target='player'))
    creature('Vindictive Vampire', 3, dict(op='drain', on='another_death'))
    creature('Pitiless Plunderer', 4, dict(op='treasure', on='another_death'))
    creature('Doomed Traveler', 1, dict(op='token', on='self_death'))
    creature('Hunted Witness', 1, dict(op='token', on='self_death'))
    creature('Reassembling Skeleton', 1, dict(op='return', cost=['1', 'B'], tapped=True))
    creature('Young Wolf', 1, dict(op='undying', on='self_death'))
    creature('Butcher Ghoul', 1, dict(op='undying', on='self_death'))
    creature('Strangleroot Geist', 1, dict(op='undying', on='self_death'), haste=True)
    creature('Kitchen Finks', 2, dict(op='persist', on='self_death'),
             dict(op='gain', amount=2, on='self_enter'))
    creature('Safehold Elite', 2, dict(op='persist', on='self_death'), types='creature elf')
    creature('Soul Warden', 1, dict(op='gain', on='another_enter'))
    creature('Essence Warden', 1, dict(op='gain', on='another_enter'), types='creature elf')
    creature('Elvish Visionary', 1, _draw(on='self_enter'), types='creature elf')
    creature('Wall of Omens', 4, _draw(on='self_enter'))
    creature('Baleful Strix', 1, _draw(on='self_enter'), types='creature artifact')
    creature('Midnight Reaper', 2, _draw(on='own_nontoken_death', loss=1))
    creature('Yawgmoth, Thran Physician', 4, dict(op='shrink_draw', sacrifice='another', life=1))
    creature('Prodigal Sorcerer', 1, dict(op='damage', tap=True, target='any'))
    creature('Prodigal Pyromancer', 1, dict(op='damage', tap=True, target='any'))
    creature('Cunning Sparkmage', 1, dict(op='damage', tap=True, target='any'), haste=True)
    add('Fervor', 'enchantment', dict(op='haste'))
    add('Fires of Yavimaya', 'enchantment', dict(op='haste'))
    add('Parallel Lives', 'enchantment', dict(op='double_tokens'))
    add('Anointed Procession', 'enchantment', dict(op='double_tokens'))
    add('Jayemdae Tome', 'artifact', _draw(['4'], tap=True))
    add('Staff of Nin', 'artifact', dict(op='damage', tap=True, target='any'))
    add('Icy Manipulator', 'artifact', dict(op='tap', tap=True, cost=['1'], target='creature_artifact_land'))
    creature('Aphetto Alchemist', 2, dict(op='untap', tap=True, target='creature_or_artifact'))
    creature("Priest of Titania", 1, _tap("G", "elves"), types="creature elf")
    creature("Wirewood Channeler", 2, _tap(COLORS, "elves"), types="creature elf")
    creature("Eldrazi Displacer", 3, dict(op="blink", tapped=True, target="other_creature", cost=["2", "C"]))
    creature("Doomed Necromancer", 2, dict(op="return_target", target="creature", cost=["B"], tap=True, sacrifice="self"))
    return cards


def descriptors():
    """Fresh data on every call. The catalog is code-reviewed, not caller supplied."""
    return _build()


def _family(a):
    op = a['op']
    if op == 'mana':
        if a.get('sacrifice'):
            return 'convert-' + a['sacrifice']
        if a.get('cost'):
            return 'paid-production'
        if isinstance(a.get('amount'), str):
            return 'population-production'
        if 'palette' == a['kinds']:
            return 'context-production'
        if 'loss' in a or a.get('life'):
            return 'life-production'
        return 'choice-production' if len(a['kinds']) > 1 else 'fixed-production'
    if 'on' in a:
        return a['on'] + '-' + op
    return op


def families():
    return {key: sorted({_family(a) for a in card['abilities']})
            for key, card in descriptors().items()}


def inventory():
    """Join the six historical anchors using complete candidate sets. Never use
    an English-name hit as a provider ID, face match or current-source assertion.
    """
    from card_rules_pilot.contract import identity
    groups = routes.catalog()
    result = {}
    for name, card in descriptors().items():
        anchor = None
        if name in HISTORICAL:
            anchor, = (g for g in groups.values() if set(g['subjects']) == set(HISTORICAL[name]))
        record = dict(version=VERSION, card=name, shape=card, historical=anchor,
                      provenance='historical-reading' if anchor else 'authored-hypothesis',
                      current_source=False, complete_card=False, execution=False,
                      families=sorted({_family(a) for a in card['abilities']}))
        record['binding'] = identity(VERSION, record, 'binding')
        result[name] = record
    return result


def rule_dependencies():
    """Conservative candidate review fan-out, never confirmation of applicability.

    Recheck any changed classification criterion even for the targeted
    counterexample. Mana projections also need the opportunity, handling,
    repeat and priority dependencies retained in the historical context.
    """
    out = {}
    for card in descriptors().values():
        for a in card['abilities']:
            if a['op'] == 'mana':
                out[_family(a)] = ['605.1a', '605.3a', '605.3b', '605.3c', '405.6c']
            elif a.get('target') and 'on' not in a:
                out[_family(a)] = ['605.1a']
    return out


def invalidated(changed):
    """Review only. A caller can narrow a study but cannot grant semantics."""
    from card_intelligence.state_mana import model as m
    changed = m.own(changed)
    m.require(type(changed) is list and len(changed)<=256 and
              all(type(key) is str and len(key)<=32 for key in changed), 'DEPENDENCY_INPUT')
    from .document import ancestors, _LABEL
    m.require(all(_LABEL.fullmatch(k) for k in changed), 'DEPENDENCY_INPUT')
    direct = set(changed)
    # Ancestors read their children, but do not treat such readers as
    # direct edits. Otherwise one leaf would invalidate all its siblings.
    aggregates = {parent for key in direct for parent in ancestors(key)}
    return sorted(k for k, refs in review_map().items()
                  if any(ref in direct or ref in aggregates
                         or not direct.isdisjoint(ancestors(ref)) for ref in refs))


def projection_families():
    """Family closure per named projection, including generated token abilities."""
    from .state import TOKENS
    result = families()
    for name, card in descriptors().items():
        for ability in card['abilities']:
            if ability['op'] in ('treasure', 'token'):
                key = '#treasure' if ability['op'] == 'treasure' else '#creature'
                result[name] = sorted(set(result[name]).union(
                    _family(a) for a in TOKENS[ability.get('token_card', key)]['abilities']))
    return result


def review_map():
    """Candidate sections to consult for each projected procedure.

    These are conservative review leads. Unlike the five historical anchors,
    no current release-specific support is asserted for these labels.
    """
    groups = rule_dependencies()
    for card in descriptors().values():
        for a in card['abilities']:
            key = _family(a)
            refs = {'109', '110', '113', '400'}
            if 'on' in a:
                refs.update(['603', '405', '117', '608'])
            elif a['op'] in ('haste', 'pump', 'double_tokens'):
                refs.add('611')
            else:
                refs.update(['602', '117', '118'])
                if a['op'] != 'mana':
                    refs.update(['405', '608'])
            if a.get('tap'):
                refs.update(['107', '302', '702'])
            if 'cost' in a or a['op'] == 'mana':
                refs.update(['106', '107'])
            if 'sacrifice' in a or a['op'] in ('blink', 'return', 'return_target', 'scry'):
                refs.add('701')
            if 'target' in a or a['op'] == 'shrink_draw':
                refs.add('115')
            if a['op'] in ('treasure', 'token', 'double_tokens'):
                refs.update(['111', '614', '616'])
            if a['op'] in ('damage', 'shrink_draw', 'counter', 'undying', 'persist'):
                refs.update(['120', '122', '704'])
            if a['op'] in ('undying', 'persist', 'haste'):
                refs.add('702')
            if a['op'] in ('shrink_draw', 'draw'):
                refs.add('121')
            if a['op'] in ('drain', 'gain', 'lose') or a.get('loss') or a.get('life'):
                refs.add('119')
            groups[key] = sorted(refs.union(groups.get(key, [])))
    return groups
