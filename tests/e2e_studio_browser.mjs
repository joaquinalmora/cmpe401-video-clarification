/* Actual local-server browser acceptance; generated media/scripted replies only.
 * Requires an installed Chromium browser and optional puppeteer-core tooling.
 * No prior browser profile or participant storage is used. */
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {mkdir,writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {parseArgs} from 'node:util';

const {values}=parseArgs({options:{output:{type:'string'},url:{type:'string'},browser:{type:'string'},'puppeteer-module':{type:'string',default:'puppeteer-core'}}});
assert(values.output&&values.url&&values.browser,'--output, --url and --browser are required');
const output=resolve(values.output);await mkdir(output,{recursive:false});
const origin=new URL(values.url).origin;
assert(new URL(origin).hostname==='127.0.0.1','Only the configured local studio is allowed');
const puppeteer=createRequire(import.meta.url)(values['puppeteer-module']);
const checks=[];let browser;
try {
 browser=await puppeteer.launch({executablePath:values.browser,headless:true,pipe:true,userDataDir:resolve(output,'ephemeral-profile'),args:['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--no-default-browser-check']});
 const page=await browser.newPage();
 await page.setRequestInterception(true);
 page.on('request',request=>new URL(request.url()).origin===origin?request.continue():request.abort());
 const errors=[];page.on('pageerror',error=>errors.push(error.message));
 await page.evaluateOnNewDocument(()=>{
  for(const name of ['localStorage','sessionStorage'])Object.defineProperty(window,name,{get(){throw new Error('Browser storage access is forbidden in this studio');}});
 });
 await page.setViewport({width:1440,height:1000});
 await page.goto(origin,{waitUntil:'networkidle0',timeout:15000});
 await page.waitForFunction(()=>!document.querySelector('#search-button').disabled,{timeout:10000});
 assert.match(await page.$eval('#mode-note',element=>element.textContent),/generated|synthetic/i);
 await page.waitForFunction(()=>document.querySelector('video').readyState>=1,{timeout:10000});
 const duration=await page.$eval('video',element=>element.duration);assert(Math.abs(duration-12)<.15);
 checks.push('actual server assets and generated MP4 metadata load in a fresh browser');
 await page.click('#search-button');
 await page.waitForFunction(()=>document.querySelector('#status-label').textContent==='Ready for clarification',{timeout:15000});
 assert.match(await page.$eval('#selected-range',element=>element.textContent),/0:04.*0:06/);
 await page.screenshot({path:resolve(output,'desktop-initial.png'),fullPage:true});
 await page.click('#play-moment');
 await page.waitForFunction(()=>{const v=document.querySelector('video');return v.currentTime>=4&&v.currentTime<=6.5&&!v.paused;},{timeout:5000});
 await page.waitForFunction(()=>{const v=document.querySelector('video');return v.paused&&v.currentTime>=5.8&&v.currentTime<=6.6;},{timeout:6000});
 checks.push('Play moment seeks to the shown interval and pauses at its endpoint');
 await page.click('[data-reply="later"]');
 await page.waitForFunction(()=>document.querySelector('#status-label').textContent==='Result ready',{timeout:15000});
 assert.match(await page.$eval('#selected-range',element=>element.textContent),/0:08.*0:10/);
 const traceUrl=await page.$eval('#trace-link',element=>element.href);
 // Preserve the v1 artifact: JSON.parse/stringify changes literals such as
 // 12.0 to12, invalidating the Python typed-number event hashes.
 const traceText=await page.evaluate(async url=>{const response=await fetch(url);if(!response.ok)throw new Error('Trace download failed');return response.text();},traceUrl);
 await writeFile(resolve(output,'downloaded-trace.json'),traceText);
 const trace=JSON.parse(traceText);
 assert.equal(trace.state.selected.start,8);assert.equal(trace.state.retrieval_calls,2);
 await page.click('#play-moment');
 await page.waitForFunction(()=>{const v=document.querySelector('video');return v.currentTime>=8&&!v.paused;},{timeout:5000});
 await page.waitForFunction(()=>{const v=document.querySelector('video');return v.paused&&v.currentTime>=9.8&&v.currentTime<=10.6;},{timeout:6000});
 checks.push('one real API reply recovers, downloads its trace and plays the new interval');
 await page.screenshot({path:resolve(output,'desktop-recovered.png'),fullPage:true});
 for(const width of [390,320]){
  await page.setViewport({width,height:844});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  await page.screenshot({path:resolve(output,`phone-${width}.png`),fullPage:true});
 }
 checks.push('390px and320px workbench layouts fit without horizontal overflow');
 await page.setViewport({width:1440,height:1000});
 await page.select('#strategy','filter');
 const literal='<img src=x onerror="window.__studioXss=true">';
 await page.$eval('#query',(element,value)=>{element.value=value;},literal);
 await page.click('#search-button');
 await page.waitForFunction(()=>document.querySelector('#status-label').textContent==='Ready for clarification',{timeout:15000});
 assert.equal(await page.$eval('#current-query',element=>element.textContent),literal);
 assert.equal(await page.evaluate(()=>window.__studioXss===true),false);
 await page.click('[data-reply="earlier"]');
 await page.waitForFunction(()=>document.querySelector('#status-label').textContent==='No compatible result',{timeout:5000});
 assert.equal(await page.$eval('#play-moment',element=>element.disabled),true);
 checks.push('query markup stays literal and unresolved filtering has no invented selected interval');
 assert.deepEqual(errors,[]);
 await writeFile(resolve(output,'receipt.json'),JSON.stringify({status:'passed',checks,synthetic_only:true,real_model_calls:0,transport:'TCP and fresh Chromium browser',media_playback_verified:true,participant_storage_access:false},null,2));
 console.log(JSON.stringify({status:'passed',checks:checks.length,output}));
}catch(error){
 await writeFile(resolve(output,'failure.json'),JSON.stringify({status:'failed',checks,message:error.message},null,2));throw error;
}finally{if(browser)await browser.close();}
