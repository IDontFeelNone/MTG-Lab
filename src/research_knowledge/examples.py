"""Small, authored conditional questions. No route is supplied to search."""


def subject(label, name, **attributes):
    return dict(id=label,card=name,**attributes)


def stock(kind, n, **attrs):
    return dict(id='seed',kind=kind,amount=n,**attrs)


def step(op, **filters):
    return dict(op=op, **filters)


def test(field, value, **context):
    return dict(field=field,value=value,**context)


def sample(name):
    if name in ('coffers','port'):
        objects = [subject('port','Rishadan Port'),subject('foe','Forest',controller='B')]
        if name=='coffers':
            objects += [subject('well','Cabal Coffers')] + [
                subject('s'+str(i),'Swamp',tapped=True) for i in range(4)]
            opening, pool, sink = 'well', [stock('C',2,uses=['mana'])], 3
        else:
            objects += [subject('plain','Snow-Covered Wastes')]
            opening,pool,sink = 'plain',[],1
        return dict(state=dict(objects=objects,pool=pool,sink=sink),depth=8,budget=2000,
                    checkpoint=dict(steps=[step('activate', object=opening)]),
                    goals=dict(
                        tap=dict(steps=[step('resolve',effect='tap',target='foe',outcome='resolved')]),
                        spend=dict(steps=[step('spend')]),
                        reply=dict(tests=[test('pool',1,player='B',kind='G')])))
    if name == 'return':
        return dict(state=dict(objects=[subject('fuel','Reassembling Skeleton'),
                                        subject('outlet',"Ashnod's Altar"),
                                        subject('treasury','Pitiless Plunderer')]),
                    depth=10,budget=3000,goals=dict(
                         returned=dict(tests=[test('generation',2,object='fuel'),
                                             test('zone','battlefield',object='fuel')]),
                         saved=dict(tests=[test('pool',1,kind='C',player='A')])))
    if name == 'tokens':
        return dict(state=dict(objects=[subject('v','Doomed Traveler'),
                                        subject('outlet',"Ashnod's Altar"),
                                        subject('copies','Parallel Lives'),
                                        subject('drain','Zulaport Cutthroat')]),
                    checkpoint=dict(steps=[step('activate',sacrifice='v')]),
                    depth=7,budget=2000,goals=dict(
                        army=dict(tests=[test('tokens',2,player='A')]),
                        drain=dict(tests=[test('life',19,player='B')])))
    raise ValueError('UNKNOWN_EXAMPLE')


EXAMPLES = ('coffers','port','return','tokens')
