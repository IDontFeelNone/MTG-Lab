// Developer test. Only project-authored examples and a disposable loopback origin.
const {webkit, chromium} = require('playwright');
const fs = require('node:fs'), http = require('node:http'), path = require('node:path');
const assert = require('node:assert/strict');
const root = process.argv[2];
const server = http.createServer((req,res) => {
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
    page.on('pageerror',e=>console.log('Test error',e.message));
    page.on('console',x=>console.log(x.type(),x.text().slice(0,300)));
    await page.goto('http://127.0.0.1:'+server.address().port);
    await page.evaluate(async () => {
      await navigator.serviceWorker.register('./sw.js');
      await navigator.serviceWorker.ready;
    });
    await page.waitForFunction(()=>!!navigator.serviceWorker.controller);
    await ctx.setOffline(true);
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
  } finally { await browser.close(); }
}
server.listen(0,'127.0.0.1',async()=>{
  try { for (const engine of [chromium,webkit]) await test(engine); }
  catch(error) {console.error(error); process.exitCode=1;}
  finally {server.close();}
});
