"""Cross-card questions with hand-authored outcomes, separate from unit controls.

Each question asks for one bounded joint condition. No path, prior search
or preconstructed intermediate state supplies the answer.
"""
from unittest import TestCase

from release_intelligence import roster, search
from release_intelligence.population import Population


def case(label, names, depth, *tests, pay='', foe='', grave='', tapped='', token='',
         fresh='', opposing_pay='', steps=(), possible=True, settled=False, **fields):
    items = []
    names = names.split('|')
    for key, name in zip('xyzwv'[:len(names)], names, strict=True):
        row = dict(id=key, card=name)
        if key in foe:
            row['controller'] = 'B'
        if key in grave:
            row['zone'] = 'graveyard'
        if key in tapped:
            row['tapped'] = True
        if key in token:
            row['token'] = True
        if key in fresh:
            row['ready'] = False
        items.append(row)
    lots = [dict(id='seed' + k, kind=k, amount=pay.count(k)) for k in sorted(set(pay))]
    lots.extend(dict(id='reply' + k, kind=k, amount=opposing_pay.count(k), player='B')
                for k in sorted(set(opposing_pay)))
    state = dict(objects=items, pool=lots, **fields)
    goal = dict(steps=list(steps), tests=list(tests), settled=settled)
    return label, dict(state=state, goals=dict(desired=goal), depth=depth, budget=3500), possible


def score(field, n, player='A'):
    return dict(field=field, value=n, player=player)


def life(n, player='A'):
    return score('life', n, player)


def mana(kind, n, player='A'):
    return dict(score('pool', n, player), kind=kind)


def field(key, name, value):
    return dict(object=key, field=name, value=value)


def zone(key, value='graveyard'):
    return field(key, 'zone', value)


def trigger(effect, **attributes):
    return [dict(op='resolve', effect=effect, **attributes)]


def panel():
    # Life events, affected player, response windows, independent replacements.
    yield case('one large gain advances one counter', "Brindle Boar|Ajani's Pridemate", 7,
               life(24), field('y', 'counters', 1))
    yield case('separate gains advance twice', "Soulmender|Brindle Boar|Hallowed Priest", 14,
               life(25), field('z', 'counters', 2))
    yield case('counter amount differs from event size', 'Soulmender|Karlov of the Ghost Council', 7,
               life(21), field('y', 'counters', 2))
    yield case('extra life does not multiply gain triggers', 'Soulmender|Cleric Class|Epicure of Blood', 10,
               life(22), life(18, 'B'), possible=False)
    yield case('both life multipliers apply', 'Soulmender|Rhox Faithmender|Boon Reflection', 4, life(24))
    yield case('affected player chooses additive first', 'Soulmender|Boon Reflection|Cleric Class', 4, life(24))
    yield case('affected player chooses multiplicative first', 'Soulmender|Boon Reflection|Cleric Class', 4, life(23))
    yield case('opposing multiplier cannot assist', 'Soulmender|Boon Reflection', 4, life(22), foe='y', possible=False)
    yield case('sacrifice gain causes fixed opposing loss', 'Brindle Boar|Cliffhaven Vampire', 7,
               zone('x'), life(24), life(19, 'B'))
    yield case('activated damage feeds loss listener', 'Ember Hauler|Exquisite Blood', 7,
               life(22), life(18, 'B'), pay='C')
    yield case('conqueror copies immediate mana loss', 'Tarnished Citadel|Bloodthirsty Conqueror', 4,
               life(17), life(23, 'B'), mana('G', 1), foe='y')
    yield case('controller cannot observe own loss as opposing', 'Mana Confluence|Exquisite Blood', 4,
               life(20), mana('R', 1), possible=False)
    yield case('gain and loss loop has finite prefix', 'Soulmender|Exquisite Blood|Marauding Blight-Priest', 13,
               life(22), life(18, 'B'))
    yield case('zero life ends the loop before the next gain', 'Soulmender|Exquisite Blood|Epicure of Blood', 10,
               life(22), life(0, 'B'), life={'B': 1}, possible=False)
    yield case('replacing gain leaves original drain unchanged',
               "Ashnod's Altar|Zulaport Cutthroat|Boon Reflection", 4, life(22), life(19, 'B'))
    yield case('gain then counter each see different amplifiers',
               'Soulmender|Hallowed Priest|Cleric Class|Hardened Scales', 7, life(22), field('y', 'counters', 2))
    yield case('gain payoff cannot precede gain', 'Soulmender|Bloodthirsty Aerialist', 6,
               field('y', 'counters', 1), possible=False)
    yield case('a pending counter cannot rescue a departed listener',
               'Soulmender|Hallowed Priest|Prodigal Sorcerer', 11, zone('y'), life(21),
               steps=trigger('counter', object='y'))
    yield case('opposing gain produces no local listener', 'Soulmender|Epicure of Blood', 7,
               life(20), life(21, 'B'), priority='B', foe='x', settled=True)
    yield case('sacrifice retains toughness without departing modifier',
               'Disciple of Griselbrand|Rhox Faithmender', 4, life(25), zone('y'), pay='C')

    # Drawing and depletion, including delayed and independently controlled payoffs.
    yield case('loss as payment creates a later draw', 'Mana Confluence|Vilis, Broker of Blood', 4,
               score('drawn', 1), life(19), mana('U', 1))
    yield case('single loss captures three draws', 'Tarnished Citadel|Vilis, Broker of Blood', 4,
               score('drawn', 3), life(17))
    yield case('damage to permanent does not count as player loss',
               'Prodigal Sorcerer|Vilis, Broker of Blood', 7, score('drawn', 1),
               steps=trigger('damage', target='y'), possible=False)
    yield case('loss-triggered draw can exhaust library', 'Ancient Tomb|Vilis, Broker of Blood', 4,
               score('drawn', 1), score('library', 0), library={'A': 1})
    yield case('loss to zero suppresses draw', 'Ancient Tomb|Vilis, Broker of Blood', 4,
               life(0), score('drawn', 1), life={'A': 2}, possible=False)
    yield case('each card produces a counter', 'Hedron Archive|Chasm Skulker', 10,
               score('drawn', 2), field('y', 'counters', 2), pay='CC')
    yield case('two draw events get two extra counters', 'Hedron Archive|Chasm Skulker|Hardened Scales', 10,
               field('y', 'counters', 4), pay='CC')
    yield case('draw recompenses paid land', 'Silent Clearing|Sheoldred, the Apocalypse', 7,
               zone('x'), life(22), score('drawn', 1), pay='B')
    yield case('enemy draw punishes drawing player', 'Mind Stone|Sheoldred, the Apocalypse', 7,
               life(18), life(20, 'B'), score('drawn', 1), foe='y', pay='C')
    yield case('both draw watchers resolve independently',
               'Mind Stone|Sheoldred, the Apocalypse|Sheoldred, the Apocalypse', 10, life(20),
               score('drawn', 1), foe='z', pay='C', steps=trigger('lose') + trigger('gain'))
    yield case('loss gain order reversed by active player',
               'Mind Stone|Sheoldred, the Apocalypse|Sheoldred, the Apocalypse', 10, life(20),
               score('drawn', 1), foe='z', pay='C', active='B', steps=trigger('gain') + trigger('lose'))
    yield case('low life cannot await a lower gain',
               'Mind Stone|Sheoldred, the Apocalypse|Sheoldred, the Apocalypse', 10, life(2),
               score('drawn', 1), foe='z', pay='C', life={'A': 2}, steps=trigger('gain'), possible=False)
    yield case('drawing artifact can fund then sacrifice', "Commander's Sphere|Chasm Skulker", 8,
               field('y', 'counters', 1), mana('U', 1), palette={'A': ['U']})
    yield case('sacrificing the creature that watches excludes itself',
               "Ashnod's Altar|Grim Haruspex", 4, score('drawn', 1), possible=False)
    yield case('non-token death draws twice from distinct sources',
               "Ashnod's Altar|Grim Haruspex|Filigree Familiar", 7,
               zone('z'), score('drawn', 2), mana('C', 2))
    yield case('loss during a death draw makes another draw',
               "Ashnod's Altar|Midnight Reaper|Vilis, Broker of Blood", 7,
               zone('y'), score('drawn', 2), life(19))

    # Token type, quantity and post-entry options.
    yield case('food token contributes to artifact count', 'Gilded Goose|Tolarian Academy', 5,
               score('tokens', 1), mana('U', 1), pay='CG')
    yield case('food token cannot feed creature outlet', "Gilded Goose|Ashnod's Altar", 5,
               score('tokens', 0), mana('C', 2), zone('x', 'battlefield'), pay='CG',
               steps=trigger('food'), possible=False)
    yield case('food token can feed artifact outlet', 'Gilded Goose|Krark-Clan Ironworks', 5,
               score('tokens', 0), mana('C', 2), pay='CG', steps=trigger('food'))
    yield case('paid food becomes amplified life', 'Gilded Goose|Boon Reflection', 8,
               life(26), score('tokens', 0), pay='CCCG')
    yield case('spent creation mana cannot also eat food', 'Gilded Goose|Soulmender', 8,
               life(23), pay='CCG', possible=False)
    yield case('food creation and sacrifice each drain', 'Gilded Goose|Mirkwood Bats', 14,
               life(23), life(18, 'B'), pay='CCCG')
    yield case('two food artifacts produced simultaneously', 'Gilded Goose|Parallel Lives|Tolarian Academy', 5,
               mana('U', 2), score('tokens', 2), pay='CG')
    yield case('food is not a creature entry', 'Gilded Goose|Soul Warden', 7,
               life(21), score('tokens', 1), pay='CG', possible=False)
    yield case('clue from a creature death spends immediate mana',
               "Ashnod's Altar|Ulvenwald Mysteries|Llanowar Elves", 11,
               score('drawn', 1), score('tokens', 1), score('creatures', 1), mana('C', 0))
    yield case('token creature death fails nontoken clue condition',
               "Ashnod's Altar|Ulvenwald Mysteries|Llanowar Elves", 4, score('tokens', 1), zone('z', 'ceased'),
               token='z', possible=False)
    yield case('doubled clue makes two creatures before drawing',
               "Ashnod's Altar|Ulvenwald Mysteries|Parallel Lives|Llanowar Elves", 11,
               score('tokens', 3), score('creatures', 2), score('drawn', 1))
    yield case('clue sacrifice helps a permanent watcher',
               "Ashnod's Altar|Ulvenwald Mysteries|Bloodbriar|Llanowar Elves", 11,
               field('z', 'counters', 2), score('drawn', 0))
    yield case('treasure death trigger supplies white', 'Impulsive Pilferer|Viscera Seer', 5,
               mana('W', 1), zone('x'), score('scry', 0))
    yield case('treasure cannot be spent before its trigger resolves',
               'Impulsive Pilferer|Viscera Seer', 4, mana('G', 1), possible=False)
    yield case('treasure can trigger bats twice', "Ashnod's Altar|Impulsive Pilferer|Mirkwood Bats", 11,
               life(18, 'B'), mana('R', 1), mana('C', 2))
    yield case('double afterlife multiplies creature production', "Ashnod's Altar|Ministrant of Obligation|Parallel Lives",
               4, score('tokens', 4), score('creatures', 4))
    yield case('three generated creatures produce three independent losses',
               "Ashnod's Altar|Sprouting Thrinax|Corpse Knight", 13, life(17, 'B'), score('tokens', 3))
    yield case('sacrifice token and retain two replacements', "Ashnod's Altar|Sprouting Thrinax", 5,
               score('tokens', 2), mana('C', 4))
    yield case('an artifact food creature still dies',
               'Tough Cookie|Zulaport Cutthroat', 7, life(24), life(19, 'B'), zone('x'), pay='CC')
    yield case('artifact outlet can consume newly controlled food',
               'Tough Cookie|Krark-Clan Ironworks', 1, zone('x'), mana('C', 2), fresh='x')

    # Sacrifice causality, targeted responses and competing conversions.
    yield case('sacrifice self deals both direct and triggered damage',
               'Mogg Fanatic|Mayhem Devil', 7, life(18, 'B'), zone('x'))
    yield case('enemy sacrifice also grants a target', 'Lotus Petal|Mayhem Devil', 4,
               life(19), mana('G', 1), foe='y')
    yield case('sacrifice listener outlives own sacrifice', "Ashnod's Altar|Mayhem Devil", 4,
               zone('y'), life(19, 'B'))
    yield case('trigger chooses target after cost removes victim', 'Mogg Fanatic|Mayhem Devil', 7,
               steps=trigger('damage', object='y', target='x'), possible=False)
    yield case('activated target chosen before self sacrifice', 'Mogg Fanatic|Bloodbriar', 7,
               field('y', 'counters', 1), steps=trigger('damage', outcome='failed_target', target='x'))
    yield case('sacrifice count independent of life change', 'Brindle Boar|Bloodbriar', 7,
               field('y', 'counters', 1), life(24))
    yield case('enemy sacrifice does not grow local watcher', 'Lotus Petal|Bloodbriar', 4,
               field('y', 'counters', 1), foe='y', possible=False)
    yield case('another-creature cost can consume only one peer', 'Woe Strider|Blood Pet', 4,
               score('scry', 1), zone('y'))
    yield case('opposing body cannot pay another-creature cost', 'Woe Strider|Blood Pet', 4,
               score('scry', 1), foe='y', possible=False)
    yield case('opposing death grows a creature', 'Mogg Fanatic|Yahenni, Undying Partisan', 4,
               field('y', 'counters', 1), foe='y')
    yield case('friendly death does not grow opposing-death watcher', 'Mogg Fanatic|Yahenni, Undying Partisan',
               7, field('y', 'counters', 1), possible=False)
    yield case('lethal marked damage produces opposing-death trigger',
               'Rod of Ruin|Yahenni, Undying Partisan|Llanowar Elves', 7,
               zone('z'), field('y', 'counters', 1), foe='z', pay='CCC')
    yield case('zero mana cannot pay for damaging sacrifice', 'Ember Hauler|Bloodbriar', 7,
               field('y', 'counters', 1), possible=False)
    yield case('mana sacrifice pays second sacrifice and both grow watcher',
               'Blood Pet|Ember Hauler|Bloodbriar', 11, field('z', 'counters', 2), life(18, 'B'))
    yield case('same body cannot fund two independent sacrifice conversions',
               "Blood Pet|Ashnod's Altar", 2, mana('C', 2), mana('B', 1), possible=False)
    yield case('sacrifice draws without repeating the entry gain',
               "Ashnod's Altar|Pelakka Wurm", 7, score('drawn', 1), life(20), zone('y'), settled=True)

    # Graveyard races, blink, permanent removal and counter eligibility.
    yield case('regrow to hand avoids entering draw', 'Phyrexian Reclamation|Elvish Visionary', 7,
               zone('y', 'hand'), score('drawn', 0), life(18), settled=True, grave='y', pay='CB')
    yield case('reclamation cannot select opposing graveyard',
               'Phyrexian Reclamation|Birds of Paradise', 4, zone('y', 'hand'),
               grave='y', foe='y', pay='CB', possible=False)
    yield case('a paid regrow loses target to self return',
               'Phyrexian Reclamation|Reassembling Skeleton', 8, zone('y', 'battlefield'),
               field('y', 'tapped', True), life(18), steps=trigger('regrow', outcome='failed_target'),
               grave='y', pay='BBBB')
    yield case('regrow beats pending return and leaves stale source',
               'Phyrexian Reclamation|Reassembling Skeleton', 8, zone('y', 'hand'),
               steps=trigger('return', outcome='stale_source'), grave='y', pay='BBBB')
    yield case('regrowth payment feeds loss draw before return',
               'Phyrexian Reclamation|Vilis, Broker of Blood|Soulmender', 7, zone('z', 'hand'),
               score('drawn', 2), steps=trigger('draw') + trigger('regrow'), grave='z', pay='CB')
    yield case('regrow cannot resolve after lethal payment',
               'Phyrexian Reclamation|Soulmender', 4, zone('y', 'hand'), life={'A': 2}, grave='y',
               pay='CB', possible=False)
    yield case('destroyed undying creature gets amplified return counter',
               'Avatar of Woe|Vorapede|Corpsejack Menace', 7, field('y', 'generation', 2),
               field('y', 'counters', 2))
    yield case('negative persist counter escapes positive doubler',
               'Avatar of Woe|Glen Elendra Archmage|Branching Evolution', 7,
               field('y', 'counters', -1), zone('y', 'battlefield'))
    yield case('two counter multipliers apply to one return',
               "Ashnod's Altar|Stormbound Geist|Corpsejack Menace|Branching Evolution", 4,
               field('y', 'counters', 4))
    yield case('counter replacement order gives lower branch',
               "Ashnod's Altar|Young Wolf|Hardened Scales|Branching Evolution", 4,
               field('y', 'counters', 3))
    yield case('counter replacement order gives upper branch',
               "Ashnod's Altar|Young Wolf|Hardened Scales|Branching Evolution", 4,
               field('y', 'counters', 4))
    yield case('token with undying ceases before return',
               "Ashnod's Altar|Vorapede", 4, zone('y', 'ceased'), steps=trigger('undying', outcome='stale_source'),
               token='y')
    yield case('blinked destroy target dodges old reference',
               'Avatar of Woe|Eldrazi Displacer|Ice-Fang Coatl', 11, field('z', 'generation', 2),
               score('drawn', 1), steps=trigger('destroy', target='z', outcome='failed_target'), pay='CCC')
    yield case('destroying land still allows mana response', 'Strip Mine|Forest', 6, zone('y'),
               zone('x'), mana('G', 1, 'B'), foe='y')
    yield case('land sacrifice fires separate permanent watcher', 'Strip Mine|Island|Bloodbriar', 7,
               field('z', 'counters', 1), zone('x'), zone('y'))
    yield case('destroyed land cannot supply a late response', 'Strip Mine|Forest', 5,
               steps=trigger('destroy', target='y') + [dict(op='activate', object='y')], possible=False)
    yield case('lethal damage starts a separate land destruction trigger',
               'Prodigal Sorcerer|Goblin Gardener|Swamp', 7, zone('y'), zone('z'))
    yield case('reanimated Vandal destroys the artifact',
               'Doomed Necromancer|Manic Vandal|Sol Ring', 7, zone('y', 'battlefield'), zone('z'),
               grave='y', pay='B')
    yield case('bounce resolves to owner hand without death drain',
               "Eldrazi Displacer|Man-o'-War|Zulaport Cutthroat", 10, zone('z', 'hand'),
               life(20), life(20, 'B'), pay='CCC', settled=True)
    yield case('bounce token ceases without own death reward',
               'Eldrazi Displacer|Aether Adept|Doomed Traveler', 10, zone('z', 'ceased'),
               score('tokens', 0), steps=trigger('bounce',object='y',target='z',outcome='resolved'), settled=True, token='z', pay='CCC')
    yield case('reanimation then group untap releases ally',
               'Doomed Necromancer|Village Bell-Ringer|Palladium Myr', 8, mana('C', 2),
               tapped='z', grave='y', pay='B')
    yield case('mass untap cannot bypass control duration',
               'Doomed Necromancer|Village Bell-Ringer|Palladium Myr', 8, mana('C', 2),
               tapped='z', grave='y', fresh='z', pay='B', possible=False)
    yield case('blinked inspector produces clue convertible into draw',
               'Eldrazi Displacer|Thraben Inspector', 11, score('drawn', 1),
               score('tokens', 0), field('y', 'generation', 2), pay='CCCCC')
    yield case('returned treasure creature can replace colored cost',
               'Doomed Necromancer|Wily Goblin', 8, zone('x'), zone('y', 'battlefield'),
               mana('B', 1), grave='y', pay='B')
    yield case('multiple draw on return grows a watcher twice',
               'Doomed Necromancer|Mulldrifter|Chasm Skulker', 13, score('drawn', 2),
               field('z', 'counters', 2), grave='y', pay='B')

    # Mana conversion, targeted utility, paid draw and source competition.
    yield case('land untap reuses two-unit land and repeats loss',
               'Voyaging Satyr|Ancient Tomb', 6, mana('C', 4), life(16))
    yield case('artifact untap buys more than its own price',
               'Voltaic Key|Mana Vault', 6, mana('C', 5))
    yield case('paying to untap consumes next activation surplus',
               'Grim Monolith|Sol Ring', 7, mana('C', 4), field('x', 'tapped', True),
               steps=trigger('untap'))
    yield case('insufficient monolith cannot untap with tapped ally',
               'Grim Monolith|Sol Ring', 5, steps=trigger('untap'), tapped='y', possible=False)
    yield case('new elf acts under conditional haste',
               'Temur Ascendancy|Llanowar Tribe', 1, mana('G', 3), fresh='y')
    yield case('no tap symbol allows fresh creature conversion',
               'Blood Vassal|Reassembling Skeleton', 5, zone('x'), zone('y', 'battlefield'),
               fresh='x', grave='y')
    yield case('tap symbol denies fresh creature conversion',
               'Basal Thrull|Reassembling Skeleton', 5, zone('y', 'battlefield'),
               fresh='x', grave='y', possible=False)
    yield case('typed dual counts for black population while tapped',
               'Cabal Coffers|Underground Sea|Blood Crypt|Bayou', 1, mana('B', 3),
               tapped='yzw', pay='CC')
    yield case('untyped dual does not count as a swamp',
               'Cabal Coffers|Dismal Backwater', 1, mana('B', 1), tapped='y', pay='CC', possible=False)
    yield case('hybrid draw payment can mix both colors',
               'Azorius Locket|Chasm Skulker', 10, score('drawn', 2),
               field('y', 'counters', 2), pay='WWUU')
    yield case('two blue cannot cover distinct white and blue requirements',
               'Azorius Cluestone|Chasm Skulker', 7, field('y', 'counters', 1),
               pay='UU', possible=False)
    yield case('draw through color filtering leaves no spendable surplus',
               'Azorius Cluestone|School of the Unseen', 8, score('drawn', 1),
               score('pool', 0), pay='CCU')
    yield case('tap then second mana from sacrifice can fund exact double charge',
               'Skull of Ramos|Reassembling Skeleton', 6, zone('x'),
               field('y', 'generation', 1), pay='', grave='y')
    yield case('utility draw consumes its mana source',
               'Sunbaked Canyon|Sol Ring', 5, zone('x'), score('drawn', 1), mana('C', 1))
    yield case('activation and self tap are competing choices',
               'Horizon Canopy|Chasm Skulker', 8, mana('G', 1), field('y', 'counters', 1),
               pay='C', possible=False)
    yield case('land answers removal by cashing in a paid draw',
               'Strip Mine|Blighted Cataract', 9, zone('y'), score('drawn', 2, 'B'),
               steps=trigger('draw') + trigger('destroy', outcome='failed_target'), foe='y',
               opposing_pay='CCCCCU')


    # Depletion and additional compositional controls.
    yield case('mill exhausts library without a drawing trigger', 'Perpetual Timepiece|Chasm Skulker', 7,
               score('milled', 1), score('library', 0), field('y', 'counters', 0), settled=True, library={'A': 1})
    yield case('self-mill death trigger and death draw share a finite stock',
               "Ashnod's Altar|Stitcher's Supplier|Grim Haruspex", 7, score('milled', 2),
               score('drawn', 1), library={'A': 3})
    yield case('artifact entry payoff before converting food',
               'Gilded Goose|Reckless Fireweaver', 7, life(19, 'B'), score('tokens', 1), pay='CG')
    yield case('food sacrifice supplies a new creature', 'Tough Cookie|Experimental Confectioner', 7,
               zone('x'), life(23), score('tokens', 1), score('creatures', 2), pay='CC')
    yield case('last point of life prevents treasure arriving',
               'Warren Soultrader|Llanowar Elves', 4, zone('y'), score('tokens', 1),
               life={'A': 1}, possible=False)
    yield case('reanimated guide can retrieve paid necromancer',
               'Doomed Necromancer|Karmic Guide', 7, zone('x', 'battlefield'),
               field('x', 'generation', 2), zone('y', 'battlefield'), grave='y', pay='B')
    yield case('life gain draws once independently of amount and then drains',
               'Brindle Boar|Drogskol Reaver|Queza, Augur of Agonies', 10,
               score('drawn', 1), life(25), life(19, 'B'))


class CrossCard(TestCase):
    def test_named_questions(self):
        questions = list(panel())
        self.assertEqual(len(questions), 120)
        self.assertEqual(len(set(label for label, _, _ in questions)), len(questions))
        names = {o['card'] for _, q, _ in questions for o in q['state']['objects']}
        population = Population([row for row in roster.rows() if row['name'] in names])
        for label, q, expected in questions:
            with self.subTest(question=label):
                report = search.compare(q, population=population)
                self.assertTrue(report['complete'], (report['gaps'], report['stop']))
                self.assertIs(report['jointly'], expected)
                self.assertEqual(report['witness'] is not None, expected)
                if expected:
                    self.assertIn(':joint', report['final'])
