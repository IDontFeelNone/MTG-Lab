'use strict';
const $ = id=>document.getElementById(id);
const esc = x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pretty = x=>esc(JSON.stringify(x,null,2));
const details = (title,x)=>'<details><summary>'+esc(title)+'</summary><pre>'+pretty(x)+'</pre></details>';
const btn=(title,action,style='')=>'<button type="button" class="'+style+'" data-do="'+esc(action)+'">'+esc(title)+'</button>';
const heading=(name,kicker)=>'<small>'+esc(kicker)+'</small><h1>'+esc(name)+'</h1>';
const pill=s=>'<span class="pill">'+esc(s)+'</span>';
const facts=data=>'<div class="facts">'+Object.entries(data).map(([k,v])=>'<div><b>'+esc(v)+'</b>'+esc(k)+'</div>').join('')+'</div>';
const input=(label,id,value,min,max)=>'<label>'+esc(label)+'<input type="number" inputmode="numeric" id="'+id+'" min="'+min+'" max="'+max+'" value="'+esc(value)+'"></label>';
const options=(list,current)=>list.map(s=>'<option '+(s===current?'selected':'')+'>'+esc(s)+'</option>').join('');
const link=(label,action,sub)=>'<button class="link" data-do="'+esc(action)+'"><span>'+esc(label)+'<em>'+esc(sub)+'</em></span>›</button>';
const peek=(name,items)=>'<details><summary>'+esc(name)+'</summary>'+items+'</details>';
const alt="Ashnod's Altar";
const presets=[
  ['Two sacrifices, one creature',[alt,'Young Wolf'],[['Colorless',4]],5,'Can a return pay for a second activation?'],
  ['Turn tokens into mana',[alt,'Sprouting Thrinax'],[['Colorless',4],['Tokens',2]],5,'Keep two bodies while converting a third.'],
  ['The cost of drawing',['Yawgmoth, Thran Physician','Young Wolf'],[['Draw',1],['Life',2]],7,'Draw with two life and a one-card library.'],
  ['Two uses, one body',['Blood Pet',alt],[['Black',1],['Colorless',2]],2,'Can one creature fund both payments?'],
  ['Aristocrats',['Viscera Seer','Young Wolf','Zulaport Cutthroat'],[['Life',21],['Opponent life',19]],7,'What else happens when the creature dies?'],
  ['A death makes a Treasure',[alt,'Pitiless Plunderer','Young Wolf'],[['Black',1],['Colorless',2]],8,'Can the new token pay a second cost?']
];
const measures={'Colorless':'C','Black':'B','Green':'G','White':'W','Red':'R','Blue':'U',
  'Any mana':'pool','Draw':'drawn','Life':'life','Opponent life':'life','Tokens':'tokens','Creatures':'creatures','Scry':'scry'};
const keys=Object.keys(measures);
const stateOf=()=>session.state;
const config=()=>stateOf().library;
let results, session, engine, library, stage='home', draft, last, rejectJob, working=false, epoch=0, lastTouch=Date.now();
let install, activeBackup, ms=0;
const messages={
  STORAGE:'Storage unavailable or full. Free space and reopen. The last committed copy is unchanged.',
  STALE:'The library or engine changed. Reopen and run a fresh search.',
  SHORT:'Choose at least twelve characters.',
  LOCKED:'The passphrase or recovery file did not match.',
  DUPLICATE:'That identity is already in the library. Choose a unique observation label.',
  CANCEL:'Stopped. You can retry the saved setup.',
  RESTART:'The local engine could not start. Reopen online to repair the installation.',
  NO_BINDING:'A selected card needs review. Remove it or restore its dependency.',
  TOKEN_REVIEW:'Token knowledge needs review for this question.',
  DEPTH:'Choose a supported search depth.',
  INPUT:'Check your entries and select at least one permanent.',
  SIZE:'The selected file is too large for this study.',
  SOURCE:'No eligible release matches this operation. No document was opened.'
};
function info(msg='') { $('message').textContent=msg; }
function render(html) {
  $('app').innerHTML=html;
  const menu=[['home','Home','⌂'],['cards','Cards','▱'],['lab','Lab','◇'],['saved','Saved','☆'],['more','Library','☷']];
  document.querySelector('nav').innerHTML=session&&library ? menu.map(([k,title,glyph])=>
    '<button data-do="'+k+'" class="'+(stage===k?'chosen':'')+'"><span aria-hidden="true">'+glyph+'</span>'+title+'</button>').join(''):'';
  window.scrollTo(0,0);
}
async function start() {
  try {
    if(!('serviceWorker' in navigator) || !isSecureContext) throw Error();
    if(!navigator.serviceWorker.controller)
      install=await navigator.serviceWorker.register('./sw.js');
    else install=await navigator.serviceWorker.getRegistration();
    if(!navigator.serviceWorker.controller) {
      await new Promise((yes,no)=>{
        const timer=setTimeout(()=>no(Error()),120000);
        function done(){clearTimeout(timer);yes();}
        if(navigator.serviceWorker.controller) done();
        else navigator.serviceWorker.addEventListener('controllerchange',done,{once:true});
      });
      // Load the same shell bytes as the newly activated engine.
      location.reload();return;
    }
    const present = await new Promise(resolve=>{
      const ports = new MessageChannel();
      const timer=setTimeout(()=>resolve(false),10000);
      ports.port1.onmessage=event=>{clearTimeout(timer);resolve(event.data===true);};
      navigator.serviceWorker.controller.postMessage('check',[ports.port2]);
    });
    if(!present)throw Error('STORAGE');
    $('offline').textContent='Offline ready';
    await locked();
  } catch {render('<h1>Installation interrupted</h1><p>Check your connection and available space, then reopen in Safari on a trusted secure origin.</p>'+btn('Repair install','repair','primary'));}
}
async function locked() {
  const exists=!!(await Vault.read());
  render('<section class="intro"><div class="sigil" aria-hidden="true">✧</div>'+
    heading(exists?'Welcome back':'Your private lab','ON THIS DEVICE')+
    '<p>'+(exists?'Unlock your library to resume research.':'Explore card interactions offline. Your passphrase protects saved work. Keep it safe. We cannot reset it.')+'</p></section>'+
    '<form id="entry"><label>Library passphrase<input id="phrase" type="password" autocomplete="'+(exists?'current':'new')+'-password" minlength="12" required></label>'+
    (!exists?'<label>Repeat passphrase<input type="password" id="repeat" autocomplete="new-password" required></label>':'')+
    '<button class="primary">'+(exists?'Unlock':'Create my library')+'</button></form>'+
    (!exists?'<label class="file">Restore encrypted backup<input type="file" id="restore" accept=".mtglab,application/json"></label><p id="backup"></p>':'')+
    '<p>Use Safari’s Share menu to add MTG Lab to your Home Screen before creating a library. Browser and Home Screen storage may differ.</p>');
}
function stop(){
  engine?.terminate();engine=null;
  rejectJob?.(Error('CANCEL'));rejectJob=null;
}
function lock(){
  epoch++;stop();results=null;library=session=draft=last=activeBackup=null;
  $('app').replaceChildren();document.querySelector('nav').replaceChildren();info('');locked().catch(()=>info(messages.STORAGE));
}
function run(payload){
  return new Promise((resolve,reject)=>{
    const t=performance.now();
    engine ||= new Worker('./worker.js');
    rejectJob=reject;
    $('message').innerHTML='Computing on this device… '+btn('Stop','stop');
    engine.onerror=()=>{const fail=rejectJob;rejectJob=null;stop();fail(Error('RESTART'));};
    engine.onmessage=({data})=>{
      ms=Math.round(performance.now()-t);
      rejectJob=null;info();
      if(data.error){if(data.error==='RESTART')stop(); reject(Error(data.error));}else resolve(data);
    };
    engine.postMessage(payload);
  });
}
async function unlock(){
  const stamp=epoch;
  const password=$('phrase').value;
  if($('repeat') && password!==$('repeat').value) throw Error('LOCKED');
  if($('restore')?.files?.length&&!activeBackup) throw Error('LOCKED');
  const existing=await Vault.read();
  if(existing && activeBackup) throw Error('STALE');
  const candidate=await Vault.unlock(password,existing || activeBackup);
  const data=candidate.state || {schema:1,saved:[],library:{notes:[],changes:[],unavailable:[],investigate:true}};
  if(stamp!==epoch) return;
  const inventory=await run({op:'inventory',library:data.library});
  if(!existing) {
    candidate.id=null;
    await Vault.save(candidate,data);
    navigator.storage?.persist?.().catch(()=>{});
  }
  if(stamp!==epoch) return;
  session=candidate;library=inventory;activeBackup=null;
  home();
}
function home(){
  stage='home';
  const pending=stateOf().pending;
  const i=library.inventory;
  render(heading('Research desk','PRIVATE LIBRARY')+
    (pending?link('Resume interrupted search','resume','Restart from the last committed setup'):'')+
    '<section class="hero"><small>INTERACTION LAB</small><h2>Can one creature pay twice?</h2><p>Trace a sacrifice, a return and the next payment.</p>'+
    btn('Try the experiment  →','preset:0','primary')+'</section>'+
    facts({'Available':i.available,'Shared families':i.reusable,'Saved':stateOf().saved.length})+
    '<p>Conditional projections only. No current-source acceptance or real gameplay.</p>'+
    link('Find sacrifice engines','scan:0','Search the library for repeatable costs and token payoffs')+
    link('Update knowledge','update','Add observations or review dependencies')+
    link('Research priorities','gaps','See what blocks a computation')+
    '<h2>Explore questions</h2>'+presets.slice(1).map(([name,,, ,sub],i)=>link(name,'preset:'+(i+1),sub)).join('')+
    link('Compare two payments','prices','Recorded costs and the value of another mana source')+
    link('Can the land respond?','historical','Compare two expenses using retained evidence'));
}
function cardRows(){
  const filter=$('filter').value.toLowerCase();
  const category=$('family').value;
  const hits=library.cards.map((c,i)=>[c,i]).filter(([c])=>c.name.toLowerCase().includes(filter)&&
    (category==='All families'||c.families.includes(category)));
  $('matches').innerHTML='<p>'+hits.length+' matches · showing up to 60</p>'+hits.slice(0,60).map(([c,i])=>
    link(c.name,'card:'+i,c.blocks.length?'Needs review':c.families.join(' · '))).join('');
}
function cards(){
  stage='cards';
  render(heading('Card explorer','CONDITIONAL MODELS')+'<label>Search cards<input id="filter" type="search" placeholder="Try Young Wolf"></label>'+
    '<select aria-label="Family" id="family">'+options(['All families',...Object.keys(library.inventory.families)])+'</select><div id="matches"></div>');
  cardRows();
}
function card(index){
  const c=library.cards[index];
  render(heading(c.name,c.blocks.length?'WITHHELD':'CONDITIONAL')+
    '<p>'+esc(c.descriptor?.types.join(' · '))+'</p>'+c.families.map(pill).join('')+
    '<p>'+esc(c.blocks.join(', ') || 'No whole-card or current-source claim.')+'</p>'+
    (c.blocks.length?'':btn('Add to experiment','add:'+index,'primary'))+
    '<h2>Dependencies</h2>'+c.depends.map(pill).join('')+
    details('Modeled effects and exclusions',{projection:c.descriptor,exclusions:c.exclusions})+btn('Back to cards','cards'));
}
function preset(i){
  const [title,names,goals,depth]=presets[i];
  draft={title,objects:names.map((card,k)=>({card,id:'p'+k})),goals,depth,life:i===2?2:20,library:i===2?1:40};
  lab();
}
function sync(){
  if(!$('depth')) return;
  draft.mana=$('mana').value.toUpperCase();
  draft.limit=$('limit').value;
  draft.priority=$('priority').value;
  for(const k of ['depth','life','library']) draft[k]=+$(k).value;
  draft.goals=[0,1].filter(i=>$('goal'+i).value!=='None').map(i=>[$('goal'+i).value,+$('value'+i).value]);
}
function lab(){
  stage='lab';
  draft ||= {title:'Custom experiment',objects:[],goals:[['Draw',1]],depth:6,life:20,library:40};
  render(heading(draft.title,'INTERACTION LAB')+'<p>Adjust each object below. B starts at 20 life. Two players, no other effects or hidden responses.</p>'+
    draft.objects.map((o,i)=>'<article><b>'+esc(o.card)+'</b><div class="row">'+btn(o.controller==='B'?'B controls':'A controls','owner:'+i)+btn(o.token?'Token':'Original','token:'+i)+btn('Remove','remove:'+i)+'</div><div class="row">'+btn(o.ready===false?'New':'Ready','ready:'+i)+btn(o.tapped?'Tapped':'Untapped','tapped:'+i)+btn(o.zone==='graveyard'?'In grave':'In play','zone:'+i)+'</div></article>').join('')+
    btn('+ Choose a card','cards')+
    '<div class="row">'+['clue','treasure','food','creature'].map(t=>btn('+ '+t,'template:'+t)).join('')+'</div>'+
    peek('Starting mana and priority',
      '<label>Your mana · one letter per unit<input id="mana" placeholder="WUBRGC" maxlength="16" value="'+esc(draft.mana)+'"></label>'+
      '<label>Spend these lots on<select id="limit">'+options(['Any supported cost','draw','return','mana','token'],draft.limit)+'</select></label>'+
      '<label>Starting priority<select id="priority">'+options(['A','B'],draft.priority)+'</select></label>')+
    '<h2>Can I achieve…</h2>'+
    [0,1].map(i=>'<div class="row"><label>'+(i?'And also':'Goal')+'<select id="goal'+i+'">'+options(i?['None',...keys]:keys,draft.goals[i]?.[0]||'None')+'</select></label>'+
    input('Quantity','value'+i,draft.goals[i]?.[1]??1,0,999)+'</div>').join('')+
    '<p>At least this much with a clear stack. Opponent life means at most.</p><div class="row">'+
    input('Your life','life',draft.life,1,999)+input('Library','library',draft.library,0,999)+input('Steps','depth',draft.depth,1,16)+'</div>'+
    btn('Discover routes','find','primary')+btn('Clear','clear')+
    '<p>Up to 2,000 transitions. Each pass and resolution uses a step. This is a possibility search, not an opponent guarantee.</p>');
}
function query(d){
  const goals={};
  d.goals.forEach(([label,value],i)=>{
    const field=measures[label], other=label==='Opponent life';
    const test={field,player:other?'B':'A',value,compare:other?'le':'ge'};
    if(field.length===1) Object.assign(test,{field:'pool',kind:field});
    goals['goal'+i]={tests:[test],settled:true};
  });
  const units=d.mana||'';
  if(!/^[WUBRGC]{0,16}$/.test(units))throw Error('INPUT');
  const pool=Array.from(units,(kind,i)=>({id:'lot'+i,amount:1,kind,
    uses:!d.limit||d.limit==='Any supported cost'?[]:[d.limit]}));
  return {state:{objects:d.objects,life:{A:d.life},library:{A:d.library},pool,priority:d.priority||'A'},goals,depth:d.depth,budget:2000};
}

async function find(saved){
  if(!saved) sync();
  const q=saved?.query || query(draft);
  if(!q.state.objects.length || !Object.keys(q.goals).length) throw Error('INPUT');
  const pending=structuredClone({draft:saved?.draft||draft,query:q});
  await Vault.save(session,{...stateOf(),pending});
  if(!session)return;
  const answer=await run({op:saved?'replay':'compare',library:config(),query:q,report:saved?.report});
  await Vault.save(session,{...stateOf(),pending:null});
  last={...answer,...pending};
  show();
}
function summary(report){
  return (report.jointly?'Route found':report.jointly===null?'Still open':
    report.separately?'Possible separately':'No joint route in range');
}
function actionText(a,start){
  const name=id=>start.objects.find(o=>o.id===id)?.card||id;
  if(a.op==='pass') return 'Player '+a.player+' passes';
  const parts=[a.op==='activate'?'Activate':'Resolve',name(a.object),a.effect];
  if(a.sacrifice) parts.push('· sacrifice '+name(a.sacrifice));
  if(a.target) parts.push('→ '+name(a.target));
  if(a.outcome) parts.push('· '+a.outcome);
  return parts.filter(Boolean).join(' ');
}
function snapshot(s){
  return 'A · '+s.life.A+' life · '+s.drawn.A+' drawn · '+(s.pool.filter(x=>x.player==='A').map(x=>x.amount+x.kind).join(' + ')||'no mana')+
    ' · B · '+s.life.B+' life'+(s.terminal?' · '+s.terminal:'');
}
function show(){
  stage='lab';
  const {report:r,frames,opening,start,dependencies}=last;
  const title=k=>k===':joint'?'Together':(last.draft.goals[Object.keys(last.query.goals).indexOf(k)]||[k]).join(' · ');
  const histories=Object.entries(frames).sort(([a],[b])=>a.localeCompare(b)).map(([label,route])=>
    '<section><h2>'+esc(title(label))+'</h2>'+(!route.length?'<p>Already true in this position.</p>':'')+
    route.map(({action:a,state:s},i)=>'<article><b>'+(i+1)+' · '+esc(actionText(a,start))+'</b><p>'+esc(snapshot(s))+'</p>'+
      details('Costs, events and resulting state',{action:a,after:s})+'</article>').join('')+'</section>').join('');
  render(heading(summary(r),r.complete?'COMPLETE IN BOUNDS':'INCOMPLETE SEARCH')+
    '<p>'+esc(last.draft.objects.map(o=>o.card).join(' · '))+'</p>'+
    '<p>'+esc(snapshot(start))+'</p>'+
    (r.jointly===false && r.separately?'<p>Each goal has a witness. No single continuation achieved both in this search.</p>':'')+
    (Object.values(r.final||{}).some(x=>x.terminal)?'<p class="danger">A route ends the game in this model. Check its terminal state.</p>':'')+
    (r.complete?'':'<p>Keep the positive routes. Missing routes remain unknown.</p>')+
    facts({'Steps allowed':last.query.depth,'Edges':r.metrics.work,'States':r.metrics.states})+
    btn('Save investigation','save','primary')+btn('Change assumptions','edit')+
    '<p>Conditional choices by both players. A finite route does not prove an unlimited combination. Check terminal outcomes before relying on resource totals.</p>'+
    peek('Opening actions · '+opening.length,opening.map(a=>'<p>'+esc(actionText(a,start))+'</p>').join(''))+
    histories+details('Assumptions, limits and unresolved conditions',{query:last.query,gaps:r.gaps,stop:r.stop,excluded:r.exclusions})+
    details('Dependency review leads',dependencies));
}
function saved(){
  stage='saved';
  render(heading('Saved investigations','PRIVATE LIBRARY')+'<p>Every replay rechecks the current library. If it changed, run a fresh comparison.</p>'+
    (stateOf().saved.map((s,i)=>'<article>'+pill(s.report.revision===library.revision?'Replay available':'Needs recheck')+
      link(s.draft.title,'replay:'+i,s.draft.objects.map(o=>o.card).join(', '))+
      btn('Edit and rerun','edit:'+i)+btn('Delete','delete:'+i)+'</article>').join('')||'<p>Save a result in the interaction lab to find it here.</p>'+btn('Open lab','lab')));
}
function update(){
  stage='more';
  render(heading('Update knowledge','LOCAL OBSERVATIONS')+
    '<p>Add your own original functional description. Do not paste private provider records or restricted text. Include every relevant ability on its own line.</p>'+
    '<label>Unique label<input id="name" maxlength="96" placeholder="Workshop"></label>'+
    '<label>Type line<input id="type" value="Artifact"></label><label>Creature toughness if applicable<input id="toughness" inputmode="numeric"></label>'+
    '<label>Ability observations<textarea id="lines" rows="4" placeholder="{T}: Draw a card."></textarea></label>'+
    btn('Reassess library','addNote','primary')+
    '<h2>My observations</h2>'+config().notes.map((note,i)=>'<article><b>'+esc(note.name)+'</b><p>'+esc(library.rejected[note.name]||'Stored · see Cards for current eligibility')+'</p>'+btn('Remove','forget:'+i)+'</article>').join('')+
    link('Review dependencies','rules','Withhold a changed rule or family')+
    link('Private source files','sources','Check approved release availability'));
}
async function revise(next){
  const result=await run({op:'revise',library:next,previous:config()});
  const {gained,lost,revised,gained_abilities,recompiled,old_leads,new_leads}=result.delta;
  await Vault.save(session,{...stateOf(),library:next,pending:null,lastChange:{gained,lost,revised,gained_abilities,recompiled,old_leads,new_leads}});
  library=result;last=null;
  render(heading('Library updated','CLEAN REBUILD MATCHED')+
    facts({'Gained':gained.length,'Withdrawn':lost.length,'Revised':revised.length})+
    '<p>'+gained_abilities+' newly available abilities. '+recompiled+' observations compiled. Sacrifice research candidates changed from '+old_leads+' to '+new_leads+'. Saved reports require exact replay against this revision.</p>'+
    details('Changed eligibility',stateOf().lastChange)+details('Unclassified observations',result.rejected)+
    btn('Explore cards','cards','primary')+btn('Research priorities','gaps'));
}
function gaps(){
  const notes=config().notes, likely=notes.filter(n=>/(?:investigate|Investigate)\./.test(n.lines)).length;
  render(heading('Knowledge gaps','RESEARCH PRIORITIES')+
    '<p>Ranked by distinct subjects held back. A single blocker is a candidate gain, not proof that an interaction works.</p>'+
    '<article><h2>Clue conversion</h2><p>'+likely+' observations mention investigating. Test the effect on the whole library. The experiment only models creating a Clue. It excludes listeners specific to investigating.</p>'+
    btn(config().investigate?'Withhold Clue inference':'Enable Clue inference','toggle')+'</article>'+
    details('Last measured change',stateOf().lastChange||'No revisions yet')+
    link('Rerun the entry-tap audit','feedback','Bundled models · compare the predicted and observed losses')+
    '<h2>Frequent exclusions</h2><p>Omissions across available models. Counts are exposure, not promises of benefit.</p>'+
    library.omissions.map(r=>'<article><b>'+esc(r.gap)+'</b><p>'+r.subjects+' cards · '+r.affected_slices+' ability slices</p></article>').join('')+
    '<h2>Blocked observations</h2>'+
    [...Object.entries(library.gaps).map(([gap,subjects])=>({gap,subjects})),...library.inventory.ranked]
    .sort((a,b)=>b.subjects-a.subjects).map(r=>'<article><b>'+esc(r.gap)+'</b><p>'+r.subjects+' subjects · '+(r.independently_unblocked??'unknown')+' with one blocker</p></article>').join('')+
    '<p>Review meaning, sibling abilities and downstream effects before adding support. This tool cannot approve its own suggestions.</p>');
}
function rules(){
  const impact=library.cards.filter(c=>c.blocks.includes('rule-review'));
  render(heading('Rules intelligence','REVIEW MODEL')+
    '<p>Rule numbers are dependency leads. No verified current rules release is installed. Changes withhold affected models until you clear the exercise.</p>'+
    '<label>Changed rules (comma separated)<input id="changed" placeholder="111.7, 121.1" value="'+esc(config().changes.join(', '))+'"></label>'+
    '<label>Unavailable families<input id="off" placeholder="draw, fixed-production" value="'+esc(config().unavailable.join(', '))+'"></label>'+
    btn('Reassess dependencies','review','primary')+
    '<h2>'+impact.length+' rule holds</h2>'+impact.slice(0,60).map(c=>pill(c.name)).join('')+
    link('Private source files','sources','Release and operation eligibility'));
}
function more(){
  stage='more';
  render(heading('Research library','THIS DEVICE')+
    link('Update knowledge','update',config().notes.length+' local observations')+
    link('Rules intelligence','rules',config().changes.length+' changes under review')+
    link('Research priorities','gaps','Measure recognition gaps')+
    link('Private source files','sources','Test project examples')+
    '<h2>Privacy & recovery</h2><p>Only original observations. Reopen after a lock to replay saved work. Browser storage can be cleared. Keep your encrypted backup in a private On My iPhone folder. Losing the phrase prevents recovery.</p>'+
    btn('Export encrypted backup','backup','primary')+btn('Lock library','lock')+
    btn('Check installation','diagnostics')+btn('Erase local library','erase','danger'));
}
function download(name,value){
  const url=URL.createObjectURL(new Blob([JSON.stringify(value)],{type:'application/octet-stream'}));
  const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function diagnostics(){
  const safe={profile:1,standalone:!!navigator.standalone||matchMedia('(display-mode: standalone)').matches,
    controlled:!!navigator.serviceWorker.controller,online:navigator.onLine,
    lastCallMs:ms,engine:library.inventory.authority,storage:'encrypted library open'};
  render(heading('Installation','DEVICE CHECK')+details('Safe diagnostic fields',safe)+
    btn('Export device check','export','primary')+btn('Back','more'));
  $('app').querySelector('[data-do="export"]').onclick=()=>download('device-check.json',safe);
}

function sources(){
  render(heading('Local files','PROJECT SAMPLES')+
    '<p>These examples exercise whole-document analysis and provider reconciliation. No official or private release is approved for this processor. Do not select other files.</p>'+
    btn('Compare sample rules','demoRules','primary')+btn('Study sample records','demoCards')+
    '<p>Save an example to Files, then select the same file to verify its identity locally.</p>'+
    '<a download href="./earlier.txt">Earlier rules</a> · <a download href="./later.txt">Later rules</a> · <a download href="./observations.json">Card examples</a>'+
    '<label class="file">Select a project example<input type="file" id="sample" accept=".txt,.json"></label>'+
    btn('Verify and analyze','analyze')+'<div id="receipt"></div>');
}
async function files(mode) {
  const stamp=epoch;
  const sample=async name=>(await fetch('./'+name)).arrayBuffer();
  let first, second;
  if(mode==='demoRules') {
    first=await sample('earlier.txt');second=await sample('later.txt');
  } else if(mode==='demoCards') first=await sample('observations.json');
  else {
    const selected=$('sample').files[0];
    if(!selected || selected.size>8192)throw Error('SOURCE');
    first=await selected.arrayBuffer();
  }
  if(epoch!==stamp)return;
  try {
    const result=await run({op:'files',first,second});
    $('receipt').innerHTML='<h2>Project evidence only</h2>'+
      (result.structure?facts({'Units':result.structure.parsed_units,'References':result.structure.references,
          'Review leads':result.subjects_reviewed??'—'}):facts({'Groups':result.census.supported_groups,
            'Classified':result.research.classified,'Enabled draw':result.research.enabled_draw}))+
      details('Local receipt',result);
  } finally {stop();}
}
async function act(code) {
  const [op,arg]=code.split(':'),i=Number(arg);
  if(op==='repair'){
    if(install)await install.unregister();
    location.reload();return;
  }
  if(op==='unlock') return unlock();
  if(!session) return;
  sync();
  switch(op) {
    case 'home':return home();
    case 'lab':return lab();
    case 'cards':return cards();
    case 'card':return card(i);
    case 'preset':return preset(i);
    case 'add':
      if(!draft) draft={title:'Custom experiment',objects:[],goals:[['Draw',1]],depth:6,life:20,library:40};
      if(draft.objects.length>=8) throw Error('INPUT');
      draft.objects.push({card:library.cards[i].name,id:'p'+draft.objects.length});
      draft.title='Custom experiment';return lab();
    case 'template':if(draft.objects.length>=8)throw Error('INPUT');
      draft.objects.push({id:'p'+draft.objects.length,card:'#'+arg,token:true});draft.title='Custom experiment';return lab();
    case 'ready':draft.objects[i].ready=draft.objects[i].ready===false;return lab();
    case 'tapped':if(draft.objects[i].zone==='graveyard')throw Error('INPUT');
      draft.objects[i].tapped=!draft.objects[i].tapped;return lab();
    case 'zone':{
      const o=draft.objects[i];if(o.token)throw Error('INPUT');
      o.zone=o.zone==='graveyard'?'battlefield':'graveyard';o.tapped=false;return lab();
    }
    case 'owner':draft.objects[i].controller=draft.objects[i].controller==='B'?'A':'B';return lab();
    case 'token':if(draft.objects[i].card.startsWith('#')||draft.objects[i].zone==='graveyard')throw Error('INPUT');draft.objects[i].token=!draft.objects[i].token;return lab();
    case 'remove':draft.objects.splice(i,1);draft.objects.forEach((o,k)=>o.id='p'+k);return lab();
    case 'clear':draft=null;return lab();
    case 'find':return find();
    case 'resume':draft=structuredClone(stateOf().pending.draft);return find();
    case 'edit':draft=structuredClone((arg==null?last:stateOf().saved[i]).draft);return lab();
    case 'replay':return find(stateOf().saved[i]);
    case 'save':{
      if(stateOf().saved.length>=40) throw Error('STORAGE');
      const {query,report,draft}=last;
      await Vault.save(session,{...stateOf(),saved:[structuredClone({draft,query,report}),...stateOf().saved]});
      return saved();
    }
    case 'saved':return saved();
    case 'delete':
      if(confirm('Delete this investigation?')) {
        await Vault.save(session,{...stateOf(),saved:stateOf().saved.filter((_,k)=>i!==k)});saved();
      }return;
    case 'more':return more();
    case 'update':return update();
    case 'addNote':{
      const note={name:$('name').value.trim(),type:$('type').value,lines:$('lines').value};
      if(!note.name || !note.lines) throw Error('INPUT');
      if($('toughness').value) note.toughness=$('toughness').value;
      return revise({...config(),notes:[...config().notes,note]});
    }
    case 'forget':if(confirm('Remove this observation and recheck the library?'))
        await revise({...config(),notes:config().notes.filter((_,k)=>i!==k)});return;
    case 'rules':return rules();
    case 'review':{
      const list=k=>$(k).value.split(',').map(x=>x.trim()).filter(Boolean);
      return revise({...config(),changes:list('changed'),unavailable:list('off')});
    }
    case 'gaps':return gaps();
    case 'toggle':return revise({...config(),investigate:!config().investigate});
    case 'backup':{
      const snapshot=await Vault.read();
      if(snapshot.id!==session.id) throw Error('STALE');
      return download('research.mtglab',snapshot);
    }
    case 'diagnostics':return diagnostics();
    case 'analyze':case 'demoRules':case 'demoCards':return files(op);
    case 'feedback':{
      const f=await run({op:'feedback',library:config()});
      render(heading('Entry-tap audit','BUNDLED MODELS ONLY')+
        facts({'Reclassified':f.reclassified,'Predicted lost taps':f.predicted_tap_losses,'Observed lost taps':f.measured_tap_losses})+
        '<p>Inspect tap producers before adding the entry restriction, then generate actual opening actions again. Entering tapped does not itself produce a tap event.</p>'+
        details('Rebuild and other measured improvements',f)+btn('Back to priorities','gaps'));
      return;
    }
    case 'scan':{
      results=await run({library:config(),op:'scan',offset:i});
      const end=i+results.trials.length;
      render(heading('Sacrifice engines','AUTOMATIC DISCOVERY')+
        '<p>Pair free mana outlets with bodies that return or produce tokens. Every result below runs a five-step search with no starting mana. Four leads per page. No loop claim.</p>'+
        '<h2>'+results.total+' candidate pairs</h2>'+
        results.trials.map((t,j)=>link(t.query.state.objects.map(x=>x.card).join(' + '),'lead:'+j,
          t.reason+' · '+(t.route?'witness found':t.complete?'no joint route':'incomplete')+' · '+t.work+' transitions')).join('')+
        (i?btn('Previous','scan:'+(i-4)):'')+(end<results.total?btn('Next','scan:'+end):'')+
        '<p>Review any result in the lab. Editing creates a new resource question without a specific sacrifice requirement.</p>');
      return;
    }
    case 'lead':{
      const {query:q,reason}=results.trials[i];
      draft={title:'Discovered '+reason,objects:q.state.objects,life:20,library:40,depth:q.depth,
        goals:Object.values(q.goals).map(g=>[g.tests[0].field==='tokens'?'Tokens':'Any mana',g.tests[0].value])};
      const answer=await run({op:'compare',query:q,library:config()});
      last={...answer,query:q,draft};return show();
    }
    case 'prices':{
      const data=await run({op:'prices',library:config()});
      const rows=Object.entries(data.costs).sort((a,b)=>a[1][0].localeCompare(b[1][0]));
      const select=(label,id,n)=>'<label>'+label+'<select id="'+id+'">'+rows.map(([uid,[name,cost]],k)=>
        '<option value="'+esc(uid)+'" '+(n===k?'selected':'')+'>'+esc(name+' · '+cost)+'</option>').join('')+'</select></label>';
      render(heading('Two payments','RECORDED COSTS')+
        facts({'Cards':data.cards,'Printings':data.printings,'Priced':rows.length})+
        '<p>Only modeled costs in this public snapshot. A price match does not establish casting legality. Variable costs use X = 0.</p>'+
        select('First card','first',0)+select('Second card','second',1)+
        '<label>Mana available · one letter per unit<input id="stock" value="WUBRG" maxlength="16" autocapitalize="characters"></label>'+
        btn('Compare payments','fund','primary')+'<div id="payment"></div>');return;
    }
    case 'fund':{
      $('payment').replaceChildren();
      const x=await run({op:'fund',library:config(),kinds:$('stock').value.toUpperCase(),pair:[$('first').value,$('second').value]});
      $('payment').innerHTML='<h2>'+(!x.with_tap?(x.individual.every(Boolean)?'Competing claims':'Insufficient mana'):x.without?'Keep the tap available':'The tap enables both')+
        '</h2><p>Assume '+esc(x.source)+' can tap for '+x.extra.amount+' colorless. No sibling or timing inference.</p>'+
        details('Assignments and remaining lots',x);return;
    }
    case 'sources':return sources();
    case 'erase':
      if(confirm('Erase this library? Only an existing backup can restore it.')&&
        confirm('Permanently erase all local investigations?')){
        await Vault.erase(session.id);lock();
      }return;
    case 'historical':{
      const study=await run({op:'historical',library:config()});
      render(heading('Can the land respond?','HISTORICAL EVIDENCE')+
        '<p>Assume a two-mana artifact, Port and an opposing land. The opposing land may produce mana before the tap resolves. Compare spending one or two extra mana.</p>'+
        study.comparisons.map(({request,report})=>'<article><small>OTHER EXPENSE · '+request.state.sink+'</small><h2>'+summary(report)+'</h2>'+
          details('Payment, response and resolution',{request,witness:report.witness,final:report.final,limitations:report.exclusions})+'</article>').join('')+
        '<p>Conditional historical readings only. No guarantee of denial. Artifact type and missing siblings are assumptions.</p>'+btn('Back','home'));
    }
  }
}
async function dispatch(code){
  if(code==='stop'){stop();return;}
  if(code==='lock'){lock();return;}
  if(working) return;
  const stamp=epoch;
  working=true;info('');
  try{await act(code);}
  catch(e){if(stamp===epoch)info(messages[e.message]||'Could not complete this study. Check the description, version and search limits.');}
  finally{working=false;if(stamp!==epoch){stop();session=library=last=draft=null;await locked();}}
}
document.addEventListener('click',event=>{
  const control=event.target.closest('[data-do]');
  if(control) dispatch(control.dataset.do);
});
document.addEventListener('input',e=>{lastTouch=Date.now();if(['filter','family'].includes(e.target.id))cardRows();});
document.addEventListener('pointerdown',()=>{lastTouch=Date.now();});
document.addEventListener('submit',event=>{event.preventDefault();dispatch('unlock');});
document.addEventListener('change',async e=>{
  if(e.target.id!=='restore')return;
  const file=e.target.files[0];
  if(!file)return;
  activeBackup=null;
  try {
    if(file.size>25000000) throw Error();
    const record=JSON.parse(await file.text());
    if(!record.id || record.version!==1)throw Error();
    activeBackup=record;$('backup').textContent='Enter your original backup passphrase twice to restore.';
  } catch {info('Choose an intact encrypted MTG Lab backup.');}
});
document.addEventListener('visibilitychange',()=>{if(document.hidden && (session||working||$('phrase')?.value||$('repeat')?.value)) lock();});
window.addEventListener('pagehide',()=>{if(session||working)lock();});
setInterval(()=>{if(session&&Date.now()-lastTouch>300000)lock();},15000);
start();
