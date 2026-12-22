"""Hand-derived witnesses or exclusions, independent of graph traversal.

Objects are labelled x/y/z/w. No action list or intermediate production
is supplied. The stated depth includes both passes and resolution.
"""
def panels():
    def case(question, names, depth, *tests, pool='', steps=(), expected=True, overrides=None, **fields):
        objects = [dict(id=key,card=name,**(overrides or {}).get(key,{}))
                   for key,name in zip('xyzw',names.split('|'))]
        lots = [dict(id=k,kind=k,amount=pool.count(k)) for k in sorted(set(pool))]
        goal = dict(steps=list(steps),tests=list(tests))
        return question,dict(state=dict(objects=objects,pool=lots,**fields),depth=depth,
                             budget=1500,goals=dict(desired=goal)),expected

    def obj(key, field, value):
        return dict(object=key,field=field,value=value)
    def score(field,value,p='A'):
        return dict(player=p,field=field,value=value)
    def mana(kind,n):
        return dict(field='pool',player='A',kind=kind,value=n)
    def effect(op,**kw):
        return [dict(op='resolve',effect=op,**kw)]

    young=dict(ready=False)
    grave=dict(zone='graveyard')
    # Timing, paid conversion, restrictions and lost options
    yield case('haste releases new elf','Fervor|Elvish Mystic',1,mana('G',1),overrides={'y':young})
    yield case('recent creature vs rock','Silver Myr|Sol Ring',1,mana('C',2),mana('U',1),
               overrides={'x':young,'y':young},expected=False)
    yield case('tap for mana competes with utility','Snow-Covered Wastes|Rishadan Port|Island',
               5,mana('C',1),steps=effect('tap',target='z'),expected=False)
    yield case('two from one source retains a unit','Sol Ring|Rishadan Port|Forest',
               5,mana('C',1),steps=effect('tap',target='z'))
    yield case('sacrifice accelerates black','Phyrexian Tower|Fyndhorn Elves',
               1,mana('B',2),obj('y','zone','graveyard'))
    yield case('land pays creature self-return','Phyrexian Tower|Reassembling Skeleton',
               5,obj('y','generation',2),obj('y','tapped',True))
    yield case('paid filter buys black','Sol Ring|Shimmering Grotto|Reassembling Skeleton',
               6,obj('z','generation',1),overrides={'z':grave})
    yield case('tap applies independent trigger','Icy Manipulator|City of Brass',7,
               score('life',19),steps=effect('tap',target='y'),pool='C')
    yield case('external tap avoids same-action exposure','Icy Manipulator|Tarnished Citadel',4,
               score('life',20),steps=effect('tap',target='y'),pool='C')
    yield case('target leaves after payment','Icy Manipulator|Forest|Elvish Mystic|Viscera Seer',
               10,obj('z','zone','graveyard'),steps=effect('tap',outcome='failed_target'),
               overrides={'z':dict(controller='B'),'w':dict(controller='B')})
    yield case('untapper reuses artifact','Sol Ring|Aphetto Alchemist',6,mana('C',4))
    yield case('paid draw consumes draw rock','Sol Ring|Mind Stone',5,score('drawn',1),
               obj('y','zone','graveyard'),mana('C',1))
    yield case('ordinary mana ability precedes damage','City of Brass|Arcane Signet',2,
               score('life',20),score('pool',2),palette={'A':['G']})
    # Populations, sacrifices, static modifiers and observed events
    yield case('elf count includes opposing creature','Priest of Titania|Llanowar Elves',
               1,mana('G',2),overrides={'y':dict(controller='B')})
    yield case('artifact population counts land','Tolarian Academy|Darksteel Citadel',1,mana('U',1))
    yield case('sacrifice lowers creature count','Circle of Dreams Druid|Birds of Paradise|Ashnod\'s Altar',
               2,mana('G',1),mana('C',2),steps=[dict(op='activate',sacrifice='y'),
                                               dict(op='activate',object='x')])
    yield case('counter via sacrificed resource','Carrion Feeder|Birds of Paradise',
               4,obj('x','counters',1),obj('y','zone','graveyard'))
    yield case('targeted drain on death',"Ashnod's Altar|Blood Artist|Birds of Paradise",
               4,score('life',21),score('life',19,'B'),mana('C',2))
    yield case('death observer excludes itself',"Ashnod's Altar|Pitiless Plunderer",
               4,score('tokens',1),expected=False)
    yield case('treasure becomes colored resource',"Ashnod's Altar|Pitiless Plunderer|Llanowar Elves",
               5,mana('R',1),mana('C',2))
    yield case('token can be sacrificed',"Ashnod's Altar|Doomed Traveler",
               5,mana('C',4),score('tokens',0))
    yield case('token replacement',"Ashnod's Altar|Parallel Lives|Hunted Witness",4,score('tokens',2))
    yield case('commuting doublers',"Ashnod's Altar|Parallel Lives|Anointed Procession|Doomed Traveler",
               4,score('tokens',4))
    yield case('life observes generated creature',"Ashnod's Altar|Soul Warden|Doomed Traveler",
               7,score('life',21),score('tokens',1))
    yield case('draw and life from nontoken',"Ashnod's Altar|Midnight Reaper|Elvish Mystic",
               4,score('drawn',1),score('life',19))
    yield case('two independent death rewards',"Ashnod's Altar|Bastion of Remembrance|Zulaport Cutthroat",
               7,score('life',22),score('life',18,'B'))
    yield case('graveyard return enters drawn card','Doomed Necromancer|Elvish Visionary',
               7,score('drawn',1),obj('y','zone','battlefield'),pool='B',overrides={'y':grave})
    yield case('blink entry reuses draw','Eldrazi Displacer|Wall of Omens',
               7,score('drawn',1),obj('y','generation',2),obj('y','tapped',True),pool='CCC')
    yield case('explicit C cannot use three colored','Eldrazi Displacer|Baleful Strix',
               7,score('drawn',1),pool='BBB',expected=False)
    yield case('life on persist entry',"Ashnod's Altar|Kitchen Finks",7,
               score('life',22),obj('y','counters',-1))
    yield case('undying permits a second sacrifice',"Ashnod's Altar|Young Wolf",5,
               mana('C',4),obj('y','generation',3))
    yield case('positive counter prevents further undying',"Ashnod's Altar|Young Wolf",8,
               obj('y','generation',4),expected=False)
    yield case('life payment buys body and card','Yawgmoth, Thran Physician|Young Wolf',7,
               score('life',19),score('drawn',1),obj('y','counters',1))
    yield case('lethal damage creates drain','Prodigal Sorcerer|Llanowar Elves|Cruel Celebrant',
               7,obj('y','zone','graveyard'),score('life',21),score('life',19,'B'))
    yield case('presacrifice toughness survives removal','Miren, the Moaning Well|Pitiless Plunderer',
               4,score('life',24),pool='CCC')
    yield case('life gain plus delayed selection','Viscera Seer|Zulaport Cutthroat',
               7,score('life',21),score('scry',1))
    yield case('sacrificed artifact reduces Academy',"Krark-Clan Ironworks|Tolarian Academy|Seat of the Synod",
               2,mana('C',2),mana('U',1),steps=[dict(op='activate',sacrifice='z'),
                                                dict(op='activate',object='y')])
