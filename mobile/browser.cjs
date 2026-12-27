// Developer test. Only project-authored examples and a disposable loopback origin.
const {webkit, chromium} = require('playwright');
const fs = require('node:fs'), http = require('node:http'), path = require('node:path');
const assert = require('node:assert/strict');
const root = process.argv[2];
let disconnected = false;
const server = http.createServer((req,res) => {
  if(disconnected) {
    console.log('Blocked offline origin request',req.url);
    req.socket.destroy();return;
  }
  const name = req.url === '/' ? 'index.html' : req.url.slice(1);
  if (!name || name !== path.basename(name) || !fs.existsSync(path.join(root,name))) {
    res.writeHead(404); return res.end();
  }
  const mime = {'.js':'text/javascript','.wasm':'application/wasm','.svg':'image/svg+xml',
    '.json':'application/json','.webmanifest':'application/manifest+json','.png':'image/png',
    '.css':'text/css','.html':'text/html'};
  res.setHeader('Content-Type',mime[path.extname(name)] || 'application/octet-stream');
  fs.createReadStream(path.join(root,name)).pipe(res);
});
async function test(engine) {
  const browser = await engine.launch();
  try {
    const ctx = await browser.newContext({viewport:{width:375,height:720},isMobile:true,hasTouch:true});
    const page = await ctx.newPage();
    page.on('requestfailed',r=>console.log('Request failed',r.url(),r.failure()?.errorText));
    page.on('pageerror',e=>console.log('Test error',e.message));
    page.on('console',x=>console.log(x.type(),x.text().slice(-600)));
    await page.goto('http://127.0.0.1:'+server.address().port);
    page.setDefaultTimeout(60000);
    await page.waitForSelector('#repeat');
    disconnected=true;
    // Playwright WebKit offline mode cancels navigations before the worker
    // can respond. Destroy every origin socket in both browsers instead.
    if(engine===chromium)await ctx.setOffline(true);
    await page.reload();
    const started = Date.now();
    const stats = await page.evaluate(() => new Promise((resolve,reject)=>{
      const engine = new Worker('./worker.js');
      const timer = setTimeout(()=>reject(Error('boot timeout')),90000);
      engine.onmessage = ({data})=>{
        clearTimeout(timer);
        engine.terminate();
        resolve(data.inventory || data.error);
      };
      engine.postMessage({op:'inventory', library:{}});
    }));
    console.log(engine.name(), 'offline boot ms',Date.now()-started, JSON.stringify(stats).slice(0,160));
    assert.equal(stats.available,678);
    const tap=code=>page.locator('[data-do="'+code+'"]').first().tap();
    const phrase='disposable demonstration phrase';
    const enter=async(first)=>{
      await page.fill('#phrase',phrase);
      if(first) await page.fill('#repeat',phrase);
      await page.locator('#entry button').tap();
      await page.waitForSelector('[data-do="preset:0"]');
    };
    await enter(true);
    const parity=[];
    for(const i of [0,1,2,3,4,5]){
      await tap('home'); await tap('preset:'+i);
      const before=Date.now();
      await tap('find'); await page.waitForSelector('[data-do="save"]');
      const state=await page.evaluate(()=>[last.report.jointly,last.report.separately,last.report.complete,
        last.report.metrics.work,document.documentElement.scrollWidth]);
      console.log(engine.name(),'case',i,Date.now()-before,state);
      parity.push(await page.evaluate(()=>({query:last.query,report:last.report})));
      assert.equal(state[0],![2,3].includes(i));
      assert.ok(state[4] <= 375);
    }
    if(process.env.REPORT_DIR)fs.writeFileSync(path.join(process.env.REPORT_DIR,engine.name()+'.json'),JSON.stringify(parity),{flag:'wx'});
    else console.log(require('node:child_process').execFileSync('python',['mobile/parity.py'],{
      env:{...process.env,PYTHONPATH:'src'},input:JSON.stringify(parity),encoding:'utf8'}));
    await tap('save');
    await page.waitForSelector('[data-do="replay:0"]');
    await page.reload();await enter(false);await tap('saved');await tap('replay:0');
    await page.waitForSelector('[data-do="save"]');
    await tap('home');await tap('scan:0');await page.waitForSelector('[data-do="lead:0"]');
    console.log(engine.name(),'role scan',await page.evaluate(()=>[results.total,results.trials.map(t=>t.route)]));
    await tap('lead:0');await page.waitForSelector('[data-do="save"]');
    await tap('home');await tap('historical');await page.getByText('Can the land respond?',{exact:true}).last().waitFor();
    await page.waitForSelector('article h2');
    await tap('home');await tap('update');
    await page.fill('#name','Fresh object');await page.fill('#lines','{T}: Investigate.');
    await tap('addNote');await page.waitForSelector('[data-do="gaps"]');
    assert.deepEqual(await page.evaluate(()=>stateOf().lastChange.gained),['Fresh object']);
    await tap('gaps');await tap('toggle');await page.getByText('Library updated').waitFor();
    assert.deepEqual(await page.evaluate(()=>stateOf().lastChange.lost),['Fresh object']);
    await tap('more');await tap('rules');await page.fill('#changed','111.7');await tap('review');
    await page.getByText('Library updated').waitFor();
    assert.ok(await page.evaluate(()=>stateOf().lastChange.lost.includes('Sprouting Thrinax')));
    await tap('more');await tap('sources');await tap('demoRules');
    await page.waitForSelector('#receipt h2');assert.ok((await page.innerText('#receipt')).includes('Units'));
    await tap('demoCards');await page.getByText('Enabled draw').waitFor();
    await tap('home');await tap('prices');await page.waitForSelector('#first');
    await tap('fund');await page.waitForSelector('#payment h2');
    console.log(engine.name(),'priced',await page.locator('#first option').count());
    // Attempt a failed write while retaining the previous encrypted snapshot.
    assert.ok(await page.evaluate(async()=>{
      const old=await Vault.read();
      let refused=false;
      try{await Vault.save(session,{...stateOf(),oversize:'x'.repeat(16000001)});}
      catch(err){refused=err.message==='STORAGE';}
      return refused && JSON.stringify(old)===JSON.stringify(await Vault.read());
    }));
    await tap('more');await tap('sources');
    await page.setInputFiles('#sample',path.join(root,'observations.json'));
    await tap('analyze');await page.getByText('Enabled draw').waitFor();
    await tap('saved');await page.getByText('Needs recheck').waitFor();
    // Disposable authenticated encryption only. Plaintext and metadata must
    // not be visible in a browser storage dump. Keep the old CAS for a race.
    const backup=await page.evaluate(async()=>{
      const stored=await Vault.read();
      if(JSON.stringify(stored).includes('Fresh object')) throw Error('plaintext');
      return JSON.stringify(stored);
    });
    const check=await page.evaluate(async phrase=>{
      const first=await Vault.read(), stale=await Vault.unlock(phrase,first);
      const tamper={...first,body:(first.body[0]==='A'?'B':'A')+first.body.slice(1)};
      let altered=false, conflict=false;
      try{await Vault.unlock(phrase,tamper);}catch{altered=true;}
      await Vault.save(session,stateOf());
      try{await Vault.save(stale,stale.state);}catch{conflict=true;}
      return [altered,conflict];
    },phrase);
    assert.deepEqual(check,[true,true]);
    await tap('home');await tap('preset:0');await tap('find');await tap('stop');
    await page.reload();await enter(false);
    await page.waitForSelector('[data-do="resume"]');await tap('resume');
    await page.waitForSelector('[data-do="save"]');
    await tap('more');
    page.on('dialog',dialog=>dialog.accept());
    await tap('erase');await page.waitForSelector('#restore');
    await page.setInputFiles('#restore',{name:'test.mtglab',mimeType:'application/json',buffer:Buffer.from(backup)});
    await page.getByText('Enter your original backup passphrase twice to restore.').waitFor();
    await enter(true);
    assert.deepEqual(await page.evaluate(()=>[config().notes.length,stateOf().saved.length]),[1,1]);
    await tap('more');await tap('lock');await page.waitForSelector('#phrase');
    assert.equal(await page.locator('[data-do="preset:0"]').count(),0);
    console.log(engine.name(),'backup bytes',backup.length,'tamper, stale writer, cancel, restart and restore passed');
    console.log(engine.name(),'offline interactions, reload, replay, recognition and invalidation checked');
  } catch(error) {
    console.log('Test screen',await browser.contexts()[0].pages()[0].evaluate(()=>document.body.innerText.slice(-400)).catch(()=>null));
    throw error;
  } finally { await browser.close();disconnected=false; }
}
server.listen(0,'127.0.0.1',async()=>{
  try { for (const engine of [webkit,chromium]) {try {await test(engine);} catch(e){console.error(engine.name(),e);process.exitCode=1;}} }
  catch(error) {console.error(error); process.exitCode=1;}
  finally {server.close();}
});
