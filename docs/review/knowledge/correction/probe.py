"""Independent probes. Run at the original and corrected heads from the repository root."""
import json
from research_knowledge import cards, discovery, document, local, engine
from research_knowledge.state import get

def position(damage):
    return dict(objects=[
        dict(id='doctor',card='Yawgmoth, Thran Physician'),
        dict(id='cost',card='Silver Myr',tapped=True),
        dict(id='wolf',card='Young Wolf',counters=1,damage=damage)])
def book(day, change=None):
    lines=['1. Modules','121. Windows','4. Disks','405. Gates','6. Lights','605. Markers']
    body=[*lines[:2],'121.1. Slide a bead.', *lines[2:4],'405.6. Push.', '405.6c Turn.',
          *lines[4:],'605.1. Signal.','605.1a Hold.','605.3. Rotate.','605.3a Open.',
          '605.3b Shut.','605.3c Rest.']
    if change:
        lines=[l+' Again.' if l.split(' ')[0].rstrip('.')==change else l for l in lines]
        body=[l+' Again.' if l.split(' ')[0].rstrip('.')==change else l for l in body]
    text='\n'.join(['Beacon Circuit Comprehensive Rules',f'Effective December {day}, 2026',
        'Contents',*lines,'Glossary','Credits',*body,'Glossary','Widget','A red bead.','Credits','Invented.'])
    return document._parse(text.encode(),f'2026-12-0{day}')

if __name__=='__main__':
    desc=cards.descriptors()
    for damage in (1,0):
        st=engine.initial(position(damage),desc)
        for op in ['activate','pass','pass','resolve']:
            edges,gaps=engine.edges(st,desc)
            (action,st),=[(a,s) for a,s in edges if a['op']==op and (op!='activate' or
                          (a.get('target')=='wolf' and a.get('sacrifice')=='cost'))]
        print('damage',damage,'at first check',get(st,'wolf')['zone'],
              'triggers',[e['effect'] for e in st['stack']],'events',json.dumps(action['events']))
        q=dict(state=position(damage),depth=7,budget=12000,goals=dict(back=dict(
              steps=[dict(op='activate',object='doctor',target='wolf',sacrifice='cost')],
              tests=[dict(field='generation',object='wolf',value=2)],settled=True)))
        r=discovery.compare(q)
        print('can return',r['jointly'],'complete',r['complete'])
    old=book(1)
    for key in ['605','605.1','605.3','405.6','605.3b','121.1']:
        new=book(2,key)
        delta=local._impact(old,new)
        print(key, 'fixed blocked', 'fixed-production' in cards.invalidated([key]),
              'candidate families',delta['candidate_changed'],'affected cards',delta['affected_projections'])
