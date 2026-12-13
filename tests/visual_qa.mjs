import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdir} from 'node:fs/promises';
import {get} from 'node:http';
function readHttp(url){return new Promise((resolve,reject)=>{const r=get(url,{agent:false},res=>{const chunks=[];res.on('data',c=>chunks.push(c));res.on('error',reject);res.on('end',()=>resolve({status:res.statusCode,body:Buffer.concat(chunks).toString('utf8')}));});r.setTimeout(2000,()=>r.destroy(new Error('HTTP timeout')));r.on('error',reject);});}
import {chromium} from 'playwright';

const python=process.env.PYTHON || 'python';
const processes=[];
const start=(args)=>{
  const p=spawn(python,args,{stdio:['ignore','inherit','inherit']});
  processes.push(p);
  return p;
};
async function ready(url){
  for(let i=0;i<80;i++){
    try { if((await readHttp(url)).status===200)return; } catch {}
    await new Promise(r=>setTimeout(r,250));
  }
  throw Error('Server unavailable: '+url);
}
let browser;
try {
  start(['fortress.py','serve','--port','8763']);
  start(['-m','http.server','8764','--bind','127.0.0.1','--directory','public-preview']);
  await Promise.all([ready('http://127.0.0.1:8763/report.json'),ready('http://127.0.0.1:8764/report.json')]);
  browser=await chromium.launch({headless:true});
  await mkdir('visual-results',{recursive:true});
  for(const [mode,base] of [['local','http://127.0.0.1:8763/'],['recorded','http://127.0.0.1:8764/']]){
    const page=await browser.newPage({viewport:{width:1440,height:1000}});
    const errors=[];
    page.on('pageerror',e=>errors.push(String(e)));
    await page.goto(base);
    await page.waitForFunction(()=>document.querySelectorAll('#kpis .kpi').length===4);
    const response=await readHttp(base+'report.json');
    assert.equal(response.status,200);
    const report=JSON.parse(response.body);
    assert.equal(await page.locator('#active').textContent(),report.active);
    assert.match(await page.locator('#modeNotice').textContent(),mode==='local'?/Local laboratory/:/Recorded GitHub Pages preview/);
    await page.locator('#matrixScenario').selectOption('corruption');
    assert.match(await page.locator('#matrix').textContent(),/1800/);
    await page.locator('#scenario').selectOption('approved');
    await page.locator('#verify').click();
    await page.waitForFunction(()=>document.querySelector('#checks h3')?.textContent==='RELEASE VERIFIED');
    await page.locator('#scenario').selectOption('tamper');
    await page.locator('#verify').click();
    await page.waitForFunction(()=>document.querySelector('#checks h3')?.textContent==='RELEASE BLOCKED');
    await page.locator('#infer').click();
    await page.waitForFunction(()=>document.querySelector('#runtime').textContent.includes('"score"'));
    const result=JSON.parse(await page.locator('#runtime').textContent());
    assert.ok(result.score>=0 && result.score<=1);
    assert.equal(Boolean(result.recorded),mode==='recorded');
    await page.locator('#rollback').click();
    await page.waitForFunction(()=>document.querySelector('#active').textContent==='1.0');
    assert.equal(await page.locator('#kpis .kpi').first().textContent(),'1.0');
    assert.equal(await page.locator('#error').textContent(),'');
    assert.deepEqual(errors,[]);
    await page.screenshot({path:'visual-results/'+mode+'-desktop.png',fullPage:true});
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:'visual-results/'+mode+'-mobile.png',fullPage:true});
    await page.close();
    console.log(mode+' browser verification passed');
  }
} finally {
  if(browser)await browser.close();
  for(const p of processes)p.kill();
}
