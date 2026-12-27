"""Independent authored observations for conditional analysis.

Groups share a hypothesis, never an identity. Each slot is an explicit Card
name. Blank slots make no assertion. Scope starts on a settled battlefield
unless an observation says otherwise. See docs/RELEASE_RECOGNITION.md.
"""

# Slots are ordered by the analyst's color convention, not by title.
_SINGLE = ('W', 'U', 'B', 'R', 'G')
_PAIRS = ('W/U', 'U/B', 'B/R', 'R/G', 'G/W', 'W/B', 'U/R', 'B/G', 'R/W', 'G/U')
_TRIADS = ('W/U/B', 'U/B/R', 'B/R/G', 'R/G/W', 'G/W/U',
           'W/B/G', 'U/R/W', 'B/G/U', 'R/W/B', 'G/U/R')
_BASIC = dict(zip(_SINGLE, ('plains', 'island', 'swamp', 'mountain', 'forest')))
_COLORLESS = 'tap: produce 1 of C'
_RAINBOW = 'tap: produce 1 of any color'


def rows(*, expanded=True):
    """Fresh, inspectable premise rows. No lookup or compilation in this layer."""
    result = []

    def group(names, types, toughness, *observations, omit=()):
        for name in names.split('|'):
            if name:
                result.append(dict(name=name, types=types.split(), toughness=toughness,
                                   abilities=list(observations), exclusions=list(omit)))

    def sources(slots, names, *omit, types='land', basic=False, extra=()):
        for palette, name in zip(slots, names.split('|'), strict=True):
            tags = types
            if basic:
                tags += ' ' + ' '.join(_BASIC[c] for c in palette.split('/'))
            group(name, tags, None, 'tap: produce 1 of ' + palette, *extra, omit=omit)

    # Basic land types matter for population-dependent production.
    sources(_PAIRS, '|Underground Sea|Badlands|Taiga|Savannah|Scrubland|Volcanic Island|Bayou|Plateau|Tropical Island',
            basic=True)
    sources(_PAIRS, 'Hallowed Fountain|Watery Grave|Blood Crypt|Stomping Ground|Temple Garden|Godless Shrine||Overgrown Tomb|Sacred Foundry|Breeding Pool',
            'entry-payment', basic=True)
    sources(_PAIRS, 'Prairie Stream|Sunken Hollow|Smoldering Marsh|Cinder Glade|Canopy Vista|||||',
            'entry-condition', basic=True)
    sources(_PAIRS, 'Irrigated Farmland|Fetid Pools|Canyon Slough|Sheltered Thicket|Scattered Groves|||||',
            'entry-tap', 'cycling', basic=True)
    sources(_PAIRS, 'Glacial Floodplain|Ice Tunnel|Sulfurous Mire|Highland Forest|Arctic Treeline|Snowfield Sinkhole|Volatile Fjord|Woodland Chasm|Alpine Meadow|Rimewood Falls',
            'entry-tap', 'snow', basic=True)
    sources(_PAIRS, 'Idyllic Beachfront|Contaminated Aquifer|Geothermal Bog|Wooded Ridgeline|Radiant Grove|Sunlit Marsh|Molten Tributary|Haunted Mire|Sacred Peaks|Tangled Islet',
            'entry-tap', basic=True)
    sources(_PAIRS, 'Meticulous Archive|Undercity Sewers|Raucous Theater|Commercial District|Lush Portico|Shadowy Backstreet|Thundering Falls|Underground Mortuary|Elegant Parlor|Hedge Maze',
            'entry-tap', 'entry-selection', basic=True)
    sources(_TRIADS, "Raffine's Tower|Xander's Lounge|Ziatora's Proving Ground|Jetmir's Garden|Spara's Headquarters|Indatha Triome|Raugrin Triome|Zagoth Triome|Savai Triome|Ketria Triome",
            'entry-tap', 'cycling', basic=True)

    sources(_TRIADS, 'Arcane Sanctum|Crumbling Necropolis|Savage Lands|Jungle Shrine|Seaside Citadel|Sandsteppe Citadel|Mystic Monastery|Opulent Palace|Nomad Outpost|Frontier Bivouac',
            'entry-tap')
    sources(_PAIRS, 'Tranquil Cove|Dismal Backwater|Bloodfell Caves|Rugged Highlands|Blossoming Sands|Scoured Barrens|Swiftwater Cliffs|Jungle Hollow|Wind-Scarred Crag|Thornwood Falls',
            'entry-tap', extra=('when this enters: gain 1 life',))
    sources(_PAIRS, 'Sejiri Refuge|Jwar Isle Refuge|Akoum Refuge|Kazandu Refuge|Graypelt Refuge|||||',
            'entry-tap', extra=('when this enters: gain 1 life',))
    sources(_PAIRS, 'Lonely Arroyo|Soured Springs|Jagged Barrens|Bristling Backwoods|Creosote Heath|Forlorn Flats|Eroded Canyon|Festering Gulch|Abraded Bluffs|Lush Oasis',
            'entry-tap', 'subtypes', extra=('when this enters: deal 1 to target opponent',))
    sources(_PAIRS, 'Azorius Guildgate|Dimir Guildgate|Rakdos Guildgate|Gruul Guildgate|Selesnya Guildgate|Orzhov Guildgate|Izzet Guildgate|Golgari Guildgate|Boros Guildgate|Simic Guildgate',
            'entry-tap', 'subtypes')
    sources(_PAIRS, 'Razortide Bridge|Mistvault Bridge|Drossforge Bridge|Slagwoods Bridge|Thornglint Bridge|Goldmire Bridge|Silverbluff Bridge|Darkmoss Bridge|Rustvale Bridge|Tanglepool Bridge',
            'entry-tap', 'indestructible', types='land artifact')
    sources(_PAIRS, 'Temple of Enlightenment|Temple of Deceit|Temple of Malice|Temple of Abandon|Temple of Plenty|Temple of Silence|Temple of Epiphany|Temple of Malady|Temple of Triumph|Temple of Mystery',
            'entry-tap', extra=('when this enters: scry 1',))
    sources(_PAIRS, 'Meandering River|Submerged Boneyard|Cinder Barrens|Timber Gorge|Tranquil Expanse|Forsaken Sanctuary|Highland Lake|Foul Orchard|Stone Quarry|Woodland Stream',
            'entry-tap')
    sources(_PAIRS, 'Coastal Tower|Salt Marsh|Urborg Volcano|Shivan Oasis|Elfhame Palace|||||',
            'entry-tap')
    sources(_PAIRS, 'Celestial Colonnade|Creeping Tar Pit|Lavaclaw Reaches|Raging Ravine|Stirring Wildwood|Shambling Vent|Wandering Fumarole|Hissing Quagmire|Needle Spires|Lumbering Falls',
            'entry-tap', 'animation')
    sources(_PAIRS, 'Restless Anchorage|Restless Reef|Restless Vents|Restless Ridgeline|Restless Prairie|Restless Fortress|Restless Spire|Restless Cottage|Restless Bivouac|Restless Vinestalk',
            'entry-tap', 'animation')
    for names in (
            'Glacial Fortress|Drowned Catacomb|Dragonskull Summit|Rootbound Crag|Sunpetal Grove|Isolated Chapel|Sulfur Falls|Woodland Cemetery|Clifftop Retreat|Hinterland Harbor',
            'Seachrome Coast|Darkslick Shores|Blackcleave Cliffs|Copperline Gorge|Razorverge Thicket|Concealed Courtyard|Spirebluff Canal|Blooming Marsh|Inspiring Vantage|Botanical Sanctum',
            'Deserted Beach|Shipwreck Marsh|Haunted Ridge|Rockfall Vale|Overgrown Farmland|Shattered Sanctum|Stormcarved Coast|Deathcap Glade|Sundown Pass|Dreamroot Cascade',
            'Port Town|Choked Estuary|Foreboding Ruins|Game Trail|Fortified Village|Shineshadow Snarl|Frostboil Snarl|Necroblossom Snarl|Furycalm Snarl|Vineglimmer Snarl',
            'Sea of Clouds|Morphic Pool|Luxury Suite|Spire Garden|Bountiful Promenade|Vault of Champions|Training Center|Undergrowth Stadium|Spectator Seating|Rejuvenating Springs'):
        sources(_PAIRS, names, 'entry-condition')

    def pain(types, names):
        for pair, name in zip(_PAIRS, names.split('|'), strict=True):
            group(name, types, None, _COLORLESS, 'tap: produce 1 of ' + pair + ' and lose 1 life',
                  omit=('unmodified-damage-only',))

    pain('land', '|Underground River|Sulfurous Springs||Brushland|Caves of Koilos|Shivan Reef|Llanowar Wastes||Yavimaya Coast')
    pain('artifact', 'Talisman of Progress||Talisman of Indulgence|Talisman of Impulse|Talisman of Unity|Talisman of Hierarchy|Talisman of Creativity|Talisman of Resilience|Talisman of Conviction|Talisman of Curiosity')
    for pair, name in zip(_PAIRS[4:], ('Horizon Canopy', 'Silent Clearing', 'Fiery Islet',
                                      'Nurturing Peatland', 'Sunbaked Canyon', 'Waterlogged Grove'), strict=True):
        group(name, 'land', None, 'pay 1 life, tap: produce 1 of ' + pair,
              'pay 1, tap, sacrifice self: draw 1')

    sources(_SINGLE, 'Secluded Steppe|Lonely Sandbar|Barren Moor|Forgotten Cave|Tranquil Thicket',
            'entry-tap', 'cycling')
    sources(_SINGLE, 'Drifting Meadow|Remote Isle|Polluted Mire|Smoldering Crater|Slippery Karst',
            'entry-tap', 'cycling')
    sources(_SINGLE, 'Desert of the True|Desert of the Mindful|Desert of the Glorified|Desert of the Fervent|Desert of the Indomitable',
            'entry-tap', 'cycling', 'subtypes')
    sources(_SINGLE, 'Vivid Meadow|Vivid Creek|Vivid Marsh|Vivid Crag|Vivid Grove',
            'entry-tap', 'charge-counters')
    sources(_SINGLE, 'Cave of the Frost Dragon|Hall of Storm Giants|Hive of the Eye Tyrant|Den of the Bugbear|Lair of the Hydra',
            'entry-condition', 'animation')
    sources(_SINGLE, 'Forbidding Watchtower|Faerie Conclave|Spawning Pool|Ghitu Encampment|Treetop Village',
            'entry-tap', 'animation')
    sources(_SINGLE, 'Eiganjo, Seat of the Empire|Otawara, Soaring City|Takenuma, Abandoned Mire|Sokenzan, Crucible of Defiance|Boseiju, Who Endures',
            'channel', 'legend-rule')
    sources(_SINGLE, 'Windbrisk Heights|Shelldock Isle|Howltooth Hollow|Spinerock Knoll|Mosswort Bridge',
            'entry-tap', 'hideaway')
    group('Mishra\'s Factory|Mutavault|Blinkmoth Nexus|Inkmoth Nexus|Mobilized District|Crawling Barrens|Mishra\'s Foundry',
          'land', None, _COLORLESS, omit=('animation', 'other-abilities'))
    group('Strip Mine', 'land', None, _COLORLESS, 'tap, sacrifice self: destroy target land')
    group('War Room', 'land', None, _COLORLESS, omit=('variable-price-draw',))
    group('Bonder\'s Enclave|Arch of Orazca', 'land', None, _COLORLESS, omit=('conditional-draw',))
    group('Geier Reach Sanitarium|Mikokoro, Center of the Sea', 'land', None, _COLORLESS,
          omit=('shared-draw', 'legend-rule'))
    group('Wasteland|Field of Ruin|Demolition Field|Ghost Quarter|Dust Bowl|Tectonic Edge',
          'land', None, _COLORLESS, omit=('land-disruption',))
    group('Buried Ruin', 'land', None, _COLORLESS, 'pay 2, tap, sacrifice self: regrow target artifact')
    group('Emergence Zone|Inventors\' Fair|Scavenger Grounds|Alchemist\'s Refuge|Desolate Lighthouse',
          'land', None, _COLORLESS, omit=('other-abilities',))
    group('Endless Sands|Rogue\'s Passage|Homeward Path|Arcane Lighthouse|Detection Tower',
          'land', None, _COLORLESS, omit=('other-abilities',))
    group('Cascading Cataracts', 'land', None, _COLORLESS, omit=('indestructible', 'mixed-production'))
    group('Study Hall|Guildmages\' Forum', 'land', None, _COLORLESS,
          'pay 1, tap: produce 1 of any color', omit=('casting-bonus',))
    group('School of the Unseen', 'land', None, _COLORLESS, 'pay 2, tap: produce 1 of any color')
    group('Crystal Grotto', 'land', None, _COLORLESS, 'pay 1, tap: produce 1 of any color',
          'when this enters: scry 1')
    group("Survivors' Encampment|Holdout Settlement", 'land', None, _COLORLESS,
          omit=('creature-assisted-production',))
    group('Tomb of the Spirit Dragon', 'land', None, _COLORLESS, omit=('population-life',))
    group('Blighted Cataract', 'land', None, _COLORLESS, 'pay 5 U, tap, sacrifice self: draw 2')
    group('Kher Keep', 'land', None, _COLORLESS, 'pay 1 R, tap: create 1 creature',
          omit=('token-traits', 'legend-rule'))
    group('Vitu-Ghazi, the City-Tree', 'land', None, _COLORLESS, 'pay 2 G W, tap: create 1 creature',
          omit=('token-traits',))

    def artifact(names, *effects, omit=()):
        group(names, 'artifact', None, *effects, omit=omit)

    for pair, guild in zip(_PAIRS, ('Azorius', 'Dimir', 'Rakdos', 'Gruul', 'Selesnya',
                                   'Orzhov', 'Izzet', 'Golgari', 'Boros', 'Simic'), strict=True):
        produce = 'tap: produce 1 of ' + pair
        artifact(guild + ' Keyrune', produce, omit=('animation',))
        artifact(guild + ' Cluestone', produce,
                 'pay ' + pair.replace('/', ' ') + ', tap, sacrifice self: draw 1')
        artifact(guild + ' Locket', produce,
                 'pay ' + ' '.join([pair] * 4) + ', tap, sacrifice self: draw 2')
    sources(_TRIADS[:5], 'Obelisk of Esper|Obelisk of Grixis|Obelisk of Jund|Obelisk of Naya|Obelisk of Bant',
            types='artifact')
    for triad, clan in zip(_TRIADS[5:], ('Abzan', 'Jeskai', 'Sultai', 'Mardu', 'Temur'), strict=True):
        artifact(clan + ' Banner', 'tap: produce 1 of ' + triad,
                 'pay ' + triad.replace('/', ' ') + ', tap, sacrifice self: draw 1')
    sources(_SINGLE, 'Marble Diamond||Charcoal Diamond|Fire Diamond|', 'entry-tap', types='artifact')
    artifact('Mana Geode', _RAINBOW, 'when this enters: scry 1')
    artifact("Commander's Sphere", 'tap: produce 1 of palette', 'sacrifice self: draw 1')
    artifact('Letter of Acceptance', _RAINBOW, 'pay 2, tap, sacrifice self: draw 1')
    artifact('Fountain of Ichor', _RAINBOW, omit=('animation',))
    artifact("Cultivator's Caravan", _RAINBOW, omit=('crew',))
    artifact('Chromatic Lantern', _RAINBOW, omit=('land-ability-grant',))
    artifact('Relic of Legends', _RAINBOW, omit=('creature-assisted-production',))
    artifact('Coalition Relic', _RAINBOW, omit=('charge-counters',))
    artifact('Skyclave Relic', _RAINBOW, omit=('kicker', 'indestructible'))
    artifact('Chromatic Orrery', 'tap: produce 5 of C', omit=('color-flexibility', 'variable-draw', 'legend-rule'))
    artifact('Grim Monolith', 'tap: produce 3 of C', 'pay 4: untap self', omit=('untap-step',))
    artifact('Mana Vault', 'tap: produce 3 of C', omit=('untap-step', 'upkeep', 'draw-step'))
    artifact('Mana Crypt', 'tap: produce 2 of C', omit=('upkeep',))
    artifact('Sisay\'s Ring|Ur-Golem\'s Eye', 'tap: produce 2 of C')
    artifact('Thought Vessel', _COLORLESS, omit=('hand-size',))
    artifact('Decanter of Endless Water', _RAINBOW, omit=('hand-size',))
    artifact('Skull of Ramos', 'tap: produce 1 of B', 'sacrifice self: produce 1 of B')
    artifact('Tooth of Ramos', 'tap: produce 1 of W', 'sacrifice self: produce 1 of W')
    artifact('Eye of Ramos', 'tap: produce 1 of U', 'sacrifice self: produce 1 of U')
    artifact('Heart of Ramos', 'tap: produce 1 of R', 'sacrifice self: produce 1 of R')
    artifact('Horn of Ramos', 'tap: produce 1 of G', 'sacrifice self: produce 1 of G')
    artifact("Elsewhere Flask|Ichor Wellspring|Guild Globe|Sleeper Dart|Wedding Invitation",
             'when this enters: draw 1', omit=('other-abilities',))
    artifact('Spare Supplies', 'when this enters: draw 1', omit=('entry-tap','sacrifice-draw'))
    group('Candy Trail', 'artifact food clue', None, 'when this enters: scry 2', omit=('food-activation',))
    artifact("Fountain of Youth", 'pay 2, tap: gain 1 life')
    artifact('Rod of Ruin', 'pay 3, tap: deal 1 to target any')
    artifact('Staff of Domination', 'pay 1: untap self', 'pay 2, tap: gain 1 life',
             'pay 3, tap: untap target creature', 'pay 4, tap: tap target creature',
             'pay 5, tap: draw 1')
    artifact('Trading Post', 'pay 1, tap, sacrifice artifact: draw 1',
             omit=('other-abilities',))
    artifact('Thousand-Year Elixir', 'pay 1, tap: untap target creature', omit=('haste-permission',))
    artifact('Puppet Strings', 'pay 2, tap: tap target creature', 'pay 2, tap: untap target creature',
             omit=('modes-as-alternatives',))
    artifact('Voltaic Key', 'pay 1, tap: untap target artifact')

    def creature(names, toughness, *effects, types='creature', omit=()):
        group(names, types, toughness, *effects, omit=omit)

    def enchantment(names, *effects, omit=()):
        group(names, 'enchantment', None, *effects, omit=omit)

    # Cost position matters. A sacrifice to produce mana is a different
    # observation from a sacrifice that places a draw ability on the stack.
    creature('Wild Cantor', 1, 'sacrifice self: produce 1 of any color')
    creature('Blood Pet', 1, 'sacrifice self: produce 1 of B')
    creature('Blood Vassal', 2, 'sacrifice self: produce 2 of B')
    creature('Basal Thrull', 2, 'tap, sacrifice self: produce 2 of B')
    creature('Tinder Wall', 3, 'sacrifice self: produce 2 of R', omit=('combat',))
    creature('Druid of the Cowl', 3, 'tap: produce 1 of G', types='creature elf')
    creature('Boreal Druid', 1, _COLORLESS, types='creature elf', omit=('snow',))
    creature('Fyndhorn Elder|Greenweaver Druid', 1, 'tap: produce 2 of G', types='creature elf')
    creature('Elvish Aberration', 5, 'tap: produce 3 of G', types='creature elf', omit=('cycling',))
    creature('Llanowar Tribe', 3, 'tap: produce 3 of G', types='creature elf')
    creature('Tangled Florahedron', 1, 'tap: produce 1 of G', omit=('other-face',))
    creature('Orochi Sustainer', 2, 'tap: produce 1 of G')
    creature('Werebear', 1, 'tap: produce 1 of G', omit=('threshold',))
    creature('Krosan Restorer', 2, 'tap: untap target land', omit=('threshold',))
    creature('Voyaging Satyr', 2, 'tap: untap target land')
    creature('Stone-Seeder Hierophant', 1, 'tap: untap target land',
             'when your land enters: untap self')
    creature('Leaf Gilder', 1, 'tap: produce 1 of G', types='creature elf')
    creature('Llanowar Loamspeaker', 3, _RAINBOW, types='creature elf', omit=('animation',))
    creature('Druid of the Anima', 1, 'tap: produce 1 of R/G/W', types='creature elf')
    creature('Urborg Elf', 1, 'tap: produce 1 of G/U/B', types='creature elf')
    creature('Quirion Elves', 1, 'tap: produce 1 of G', types='creature elf', omit=('chosen-color',))
    creature('Manaweft Sliver', 1, _RAINBOW, omit=('other-slivers',))
    creature('Gemhide Sliver', 1, _RAINBOW, omit=('other-slivers',))
    creature('Weaver of Currents', 2, 'tap: produce 2 of C')
    creature('Opaline Unicorn', 2, _RAINBOW, types='artifact creature')
    creature('Manakin', 1, _COLORLESS, types='artifact creature')
    creature('Plague Myr', 1, _COLORLESS, types='artifact creature', omit=('infect',))
    creature('Hedron Crawler', 1, _COLORLESS, types='artifact creature')

    # Life changes use the event's actor. A quantity derived from another
    # change binds to that single occurrence rather than the current total.
    creature("Ajani's Pridemate", 2, 'when you gain life: put 1 positive counters on self')
    creature('Hallowed Priest', 1, 'when you gain life: put 1 positive counters on self')
    creature('Bloodthirsty Aerialist', 3, 'when you gain life: put 1 positive counters on self',
             omit=('combat',))
    creature('Karlov of the Ghost Council', 2, 'when you gain life: put 2 positive counters on self',
             omit=('exile-activation', 'legend-rule'))
    creature('Marauding Blight-Priest', 2, 'when you gain life: opponent loses 1 life')
    creature('Epicure of Blood', 4, 'when you gain life: opponent loses 1 life')
    creature('Cliffhaven Vampire', 4, 'when you gain life: opponent loses 1 life', omit=('combat',))
    creature('Bloodthirsty Conqueror', 5, 'when an opponent loses life: gain that much life',
             omit=('combat',))
    enchantment('Exquisite Blood', 'when an opponent loses life: gain that much life')
    creature('Sheoldred, the Apocalypse', 5, 'when you draw: gain 2 life',
             'when an opponent draws: opponent loses 2 life', omit=('combat', 'legend-rule'))
    creature('Chasm Skulker', 1, 'when you draw: put 1 positive counters on self',
             omit=('death-tokens',))
    enchantment('Boon Reflection', 'double your life gain')
    creature('Rhox Faithmender', 5, 'double your life gain', omit=('combat',))
    enchantment('Cleric Class', 'one extra life per gain', omit=('higher-levels',))
    enchantment('Hardened Scales', 'one extra positive counter on your creatures')
    creature('Conclave Mentor', 2, 'one extra positive counter on your creatures',
             omit=('death-life',))
    creature('Prosperous Innkeeper', 1, 'when this enters: create 1 treasure',
             'when another creature you control enters: gain 1 life')
    creature('Impassioned Orator', 2, 'when another creature you control enters: gain 1 life')
    creature('Lunarch Veteran', 1, 'when another creature you control enters: gain 1 life',
             omit=('other-face', 'disturb'))
    creature('Elas il-Kor, Sadistic Pilgrim', 2, 'when another creature you control enters: gain 1 life',
             'when another creature you control dies: opponent loses 1 life', omit=('combat', 'legend-rule'))
    creature('Corpse Knight', 2, 'when another creature you control enters: opponent loses 1 life')
    creature('Soulmender', 1, 'tap: gain 1 life')
    creature('Venerable Monk', 2, 'when this enters: gain 2 life')
    creature('Centaur Healer', 3, 'when this enters: gain 3 life')
    creature('Loxodon Hierarch', 4, 'when this enters: gain 4 life', omit=('regeneration',))
    creature('Thragtusk', 3, 'when this enters: gain 5 life', omit=('leave-tokens',))
    creature('Lone Missionary', 1, 'when this enters: gain 4 life')
    creature('Filigree Familiar', 2, 'when this enters: gain 2 life', 'when this dies: draw 1',
             types='artifact creature')
    creature('Circuit Mender', 3, 'when this enters: gain 2 life',
             types='artifact creature', omit=('leave-draw',))
    creature('Cauldron Familiar', 1, 'when this enters: drain 1 from opponent',
             omit=('food-return',))

    creature('Gilded Goose', 2, 'when this enters: create 1 food', 'pay 1 G, tap: create 1 food',
             omit=('food-production-cost', 'combat'))
    creature('Fierce Witchstalker', 4, 'when this enters: create 1 food', omit=('combat',))
    creature('Tough Cookie', 2, 'when this enters: create 1 food', 'pay 2, tap, sacrifice self: gain 3 life',
             types='artifact creature food', omit=('animation',))
    creature('Tempting Witch', 3, 'when this enters: create 1 food', omit=('targeted-life-loss',))
    creature('Sweettooth Witch', 2, 'when this enters: create 1 food', omit=('targeted-life-loss',))
    creature('Thraben Inspector|Novice Inspector', 2, 'when this enters: create 1 clue')
    creature('Tireless Tracker', 2, 'when your land enters: create 1 clue', omit=('clue-counter',))
    enchantment('Ulvenwald Mysteries', 'when your nontoken creature dies: create 1 clue',
                omit=('clue-tokens',))
    creature('Ruin Crab', 3, 'when your land enters: opponent mills 3')
    creature('Mayhem Devil', 3, 'when a player sacrifices a permanent: deal 1 to target any')
    creature('Bloodbriar', 3, 'when you sacrifice a permanent: put 1 positive counters on self')
    creature('Mirkwood Bats', 3, 'when your token enters: opponent loses 1 life',
             'when you sacrifice a token: opponent loses 1 life', omit=('combat', 'created-tokens-only'))
    creature('Grim Haruspex', 2, 'when another nontoken creature you control dies: draw 1',
             omit=('morph',))
    creature('Vilis, Broker of Blood', 8, 'when you lose life: draw that many',
             omit=('shrink-activation', 'legend-rule', 'combat'))

    # Independent outlets, recurring bodies and enter/death observers.
    creature('Brindle Boar', 2, 'sacrifice self: gain 4 life')
    creature('Mogg Fanatic', 1, 'sacrifice self: deal 1 to target any')
    creature('Ember Hauler', 2, 'pay 1, sacrifice self: deal 2 to target any')
    creature('Sling-Gang Lieutenant', 1, 'when this enters: create 2 creature',
             omit=('token-traits', 'goblin-sacrifice'))
    creature('Goblin Instigator', 1, 'when this enters: create 1 creature', omit=('token-traits',))
    creature('Beetleback Chief', 2, 'when this enters: create 2 creature', omit=('token-traits',))
    creature('Siege-Gang Commander', 2, 'when this enters: create 3 creature',
             omit=('token-traits', 'goblin-sacrifice'))
    creature('Attended Knight', 2, 'when this enters: create 1 creature', omit=('token-traits', 'combat'))
    creature('Cloudgoat Ranger', 3, 'when this enters: create 3 creature', omit=('token-traits', 'combat'))
    creature('Sprouting Thrinax', 3, 'when this dies: create 3 creature', omit=('token-traits',))
    creature('Tukatongue Thallid', 1, 'when this dies: create 1 creature', omit=('token-traits',))
    creature('Ministrant of Obligation', 1, 'when this dies: create 2 creature', omit=('token-traits',))
    creature('Orzhov Enforcer', 2, 'when this dies: create 1 creature', omit=('combat', 'token-traits'))
    creature('Imperious Oligarch', 1, 'when this dies: create 1 creature', omit=('combat', 'token-traits'))
    creature('Orzhov Racketeers', 2, 'when this dies: create 2 creature', omit=('combat', 'token-traits'))
    creature('Seraph of the Scales', 3, 'when this dies: create 2 creature', omit=('combat', 'token-traits'))
    creature('Tithe Taker', 1, 'when this dies: create 1 creature', omit=('turn-tax', 'token-traits'))
    creature('Yahenni, Undying Partisan', 2,
             'when an opposing creature dies: put 1 positive counters on self',
             omit=('haste', 'indestructible-activation', 'legend-rule'))
    creature('Woe Strider', 2, 'sacrifice another creature: scry 1', 'when this enters: create 1 creature',
             omit=('token-traits', 'escape'))
    creature('Disciple of Griselbrand', 1, 'pay 1, sacrifice creature: gain sacrificed toughness life')
    creature('Skullport Merchant', 4, 'when this enters: create 1 treasure',
             omit=('alternative-sacrifices',))
    creature('Impulsive Pilferer', 1, 'when this dies: create 1 treasure', omit=('encore',))
    creature('Wily Goblin', 1, 'when this enters: create 1 treasure')
    creature('Spirited Companion', 1, 'when this enters: draw 1', types='enchantment creature')
    creature('Ice-Fang Coatl', 1, 'when this enters: draw 1', omit=('combat', 'flash', 'snow'))
    creature('Mulldrifter', 2, 'when this enters: draw 2', omit=('combat', 'evoke'))
    creature('Merchant of Secrets', 1, 'when this enters: draw 1')
    creature('Striped Bears', 2, 'when this enters: draw 1')
    creature('Skyscanner', 1, 'when this enters: draw 1', types='artifact creature', omit=('combat',))
    creature('Pelakka Wurm', 7, 'when this enters: gain 7 life', 'when this dies: draw 1', omit=('combat',))

    creature('Village Bell-Ringer', 4, 'when this enters: untap your creatures', omit=('flash',))
    creature("Man-o'-War|Aether Adept|Mist Raven", 2, 'when this enters: bounce target creature',
             omit=('combat',))
    creature('Uktabi Orangutan|Manic Vandal', 2, 'when this enters: destroy target artifact')
    creature('Viridian Shaman', 2, 'when this enters: destroy target artifact', types='creature elf')
    creature('Angel of Despair', 5, 'when this enters: destroy target permanent', omit=('combat',))
    creature('Avatar of Woe', 5, 'tap: destroy target creature', omit=('casting-price', 'regeneration', 'combat'))
    creature('Visara the Dreadful', 5, 'tap: destroy target creature',
             omit=('legend-rule', 'regeneration', 'combat'))
    creature('Goblin Gardener', 1, 'when this dies: destroy target land')
    creature('Avalanche Riders', 2, 'when this enters: destroy target land', omit=('haste', 'echo'))
    enchantment('Phyrexian Reclamation', 'pay 1 B, pay 2 life: regrow target creature')
    enchantment('Branching Evolution', 'double your positive counters', omit=('creature-counters-only',))
    creature('Corpsejack Menace', 4, 'double your positive counters', omit=('creature-counters-only',))
    group('Hammer of Purphoros', 'artifact enchantment', None, 'your creatures have haste',
                omit=('land-sacrifice', 'legend-rule'))
    enchantment('Temur Ascendancy', 'your creatures have haste', omit=('conditional-draw',))
    enchantment('Rising of the Day', 'your creatures have haste', omit=('legendary-power',))
    creature('Urabrask the Hidden', 4, 'your creatures have haste', omit=('opposing-entry-tap', 'legend-rule'))
    creature('Puppeteer Clique', 2, 'when this dies: persist', omit=('entry-reanimation', 'combat'))
    creature('Murderous Redcap', 2, 'when this dies: persist', omit=('entry-damage',))
    creature('Woodfall Primus', 6, 'when this dies: persist', omit=('entry-removal', 'combat'))
    creature('Scuzzback Marauders', 2, 'when this dies: persist', omit=('combat',))
    creature('Rendclaw Trow', 2, 'when this dies: persist', omit=('combat',))
    creature('Glen Elendra Archmage', 2, 'when this dies: persist', omit=('combat', 'counterspell'))
    creature('River Kelpie', 3, 'when this dies: persist', omit=('graveyard-draw',))
    creature('Twilight Shepherd', 5, 'when this dies: persist', omit=('entry-regrowth', 'combat'))
    creature('Vorapede', 4, 'when this dies: undying', omit=('combat',))
    creature('Pyreheart Wolf', 1, 'when this dies: undying', omit=('combat',))
    creature('Geralf\'s Mindcrusher', 5, 'when this dies: undying', omit=('entry-mill',))
    creature('Stormbound Geist', 2, 'when this dies: undying', omit=('combat',))
    creature('Hound of Griselbrand', 2, 'when this dies: undying', omit=('combat',))
    creature('Flayer of the Hatebound', 2, 'when this dies: undying', omit=('graveyard-damage',))

    creature('Vampire Spawn', 3, 'when this enters: drain 2 from opponent')
    creature('Skymarch Bloodletter', 2, 'when this enters: drain 1 from target opponent', omit=('combat',))
    creature('Toothy, Imaginary Friend', 1, 'when you draw: put 1 positive counters on self',
             omit=('leave-draw', 'partner', 'legend-rule'))
    enchantment('Leyline of Hope', 'one extra life per gain', omit=('opening-hand', 'conditional-bonus'))
    creature('Persistent Specimen', 1, 'pay 2 B: return self from your graveyard tapped')
    creature("Stitcher's Supplier", 1, 'when this enters: mill 3', 'when this dies: mill 3')
    creature('Crow of Dark Tidings', 1, 'when this enters: mill 2', 'when this dies: mill 2',
             omit=('combat',))
    creature('Scrib Nibblers', 1, 'when your land enters: untap self', omit=('library-exile','untap-assumed',))
    creature('Apprentice Necromancer', 1, 'pay B, tap, sacrifice self: return target creature from your graveyard',
             omit=('granted-haste', 'delayed-sacrifice'))
    creature('Karmic Guide', 2, 'when this enters: return target creature from your graveyard',
             omit=('echo', 'combat', 'protection'))
    creature('Kokusho, the Evening Star', 5, 'when this dies: drain 5 from opponent',
             omit=('combat', 'legend-rule'))
    creature('Serrated Scorpion', 2, 'when this dies: drain 2 from opponent', omit=('unmodified-damage-only',))
    enchantment('Underworld Dreams', 'when an opponent draws: opponent loses 1 life',
                omit=('unmodified-damage-only',))
    creature('Fate Unraveler', 4, 'when an opponent draws: opponent loses 1 life',
             types='enchantment creature', omit=('unmodified-damage-only',))
    enchantment('Impact Tremors', 'when your creature enters: opponent loses 1 life',
                omit=('unmodified-damage-only',))
    creature('Witty Roastmaster', 2, 'when another creature you control enters: opponent loses 1 life',
             omit=('unmodified-damage-only',))
    creature('Reckless Fireweaver', 3, 'when your artifact enters: opponent loses 1 life',
             omit=('unmodified-damage-only',))
    creature('Experimental Confectioner', 3, 'when you sacrifice a food: create 1 creature',
             omit=('token-traits',))
    creature('Warren Soultrader', 3, 'pay 1 life, sacrifice another creature: create 1 treasure')
    creature('Drogskol Reaver', 5, 'when you gain life: draw 1', omit=('combat',))
    creature('Queza, Augur of Agonies', 4, 'when you draw: drain 1 from target opponent',
             omit=('legend-rule',))
    creature('Night Market Lookout', 1, 'when this taps: drain 1 from opponent')
    creature('Seeker of Skybreak', 1, 'tap: untap target creature', types='creature elf')
    creature('Midnight Guard', 3, 'when another creature enters: untap self')
    creature('Sage of Lat-Nam', 2, 'tap, sacrifice artifact: draw 1')
    artifact('Carnage Altar', 'pay 3, sacrifice creature: draw 1')
    artifact('Phyrexian Vault', 'pay 2, tap, sacrifice creature: draw 1')
    artifact('Perpetual Timepiece', 'tap: mill 2', omit=('graveyard-recycling',))
    enchantment('Doubling Season', 'double your tokens', omit=('counter-replacement',))
    enchantment('Trail of Crumbs', 'when this enters: create 1 food', omit=('optional-selection',))
    enchantment('Fortifying Provisions', 'when this enters: create 1 food', omit=('toughness-bonus',))
    if expanded:
        # Independent follow-up observations for explicitly marked omissions.
        # These tags identify reviewed gaps in this dataset only. The compiler
        # never interprets an exclusion or a name as a positive assertion.
        updates = {
            'entry-tap': 'enters tapped',
            'food-return': 'sacrifice food: return self from your graveyard',
            'clue-counter': 'when you sacrifice a clue: put 1 positive counters on self',
            'clue-tokens': 'when you sacrifice a clue: create 1 creature',
        }
        for row in result:
            for gap, statement in updates.items():
                if gap in row['exclusions']:
                    row['exclusions'].remove(gap)
                    row['abilities'].append(statement)
                    if gap == 'clue-tokens':
                        row['exclusions'].append('token-traits')
    return result
