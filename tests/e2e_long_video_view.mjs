/** Real browser acceptance. No server, model, external request or existing profile. */
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';

const args = Object.fromEntries(process.argv.slice(2).reduce((pairs, item, i, all) => {
  if (i % 2 === 0) pairs.push([item, all[i + 1]]);
  return pairs;
}, []));
const html = path.resolve(args['--html']);
const fixture = JSON.parse(await fs.readFile(args['--fixture'], 'utf8'));
const output = path.resolve(args['--output']);
await fs.mkdir(output, {recursive: false});
const receipt = {status: 'running', checks: [], browserErrors: [], externalRequests: [], storageAccesses: [], screenshots: [], realModelCalls: 0};
let browser;
const check = async (name, action) => { await action(); receipt.checks.push(name); };
try {
  const {default: puppeteer} = await import(pathToFileURL(path.resolve(args['--puppeteer'])));
  browser = await puppeteer.launch({
    executablePath: args['--browser'], headless: true, pipe: true,
    userDataDir: path.join(output, 'fresh-profile'),
    args: ['--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-component-update', '--disable-breakpad', '--disable-crash-reporter'],
  });
  const page = await browser.newPage();
  await page.setRequestInterception(true);
  page.on('request', request => {
    if (/^(file|data|blob):/.test(request.url())) request.continue();
    else { receipt.externalRequests.push(request.url()); request.abort(); }
  });
  page.on('pageerror', error => receipt.browserErrors.push(error.message));
  await page.exposeFunction('__recordStorageAccess', name => receipt.storageAccesses.push(name));
  await page.evaluateOnNewDocument(() => {
    for (const name of ['localStorage', 'sessionStorage', 'indexedDB']) {
      Object.defineProperty(window, name, {get() { window.__recordStorageAccess(name); throw new Error(`Forbidden storage: ${name}`); }});
    }
  });
  await page.setViewport({width: 1440, height: 1000, deviceScaleFactor: 1});
  await page.goto(pathToFileURL(html).href, {waitUntil: 'load'});
  await page.waitForFunction(() => document.body.dataset.state === 'ready');
  await check('actual evidence and recorded labels', async () => {
    assert.equal(await page.$eval('#query', e => e.textContent), fixture.query);
    const text = await page.$eval('body', e => e.textContent);
    for (const label of ['Recorded generated video', fixture.evidenceMode === 'synthetic_fixture' ? 'Fixture predictions' : 'Real pretrained inference', 'Scripted reply', 'Quality unmeasured']) assert.ok(text.includes(label), label);
    assert.equal(await page.$$eval('#window-rows tr', rows => rows.length), fixture.windows.length);
    assert.equal(await page.$$eval('#candidate-rows tr', rows => rows.length), fixture.candidates.length);
  });
  await check('timeline geometry represents actual completed regions', async () => {
    const bars = await page.$$eval('#coverage-track .interval', items => items.map(e => [Number(e.dataset.start), Number(e.dataset.end)]));
    assert.deepEqual(bars, fixture.coverage.searched_union);
    assert.ok((await page.$eval('#coverage-caption', e => e.textContent)).includes(String(fixture.coverage.completed_seconds)));
  });
  await check('real embedded video duration matches its record', async () => {
    await page.waitForFunction(() => document.querySelector('video').readyState >= 1, {timeout: 15000});
    assert.ok(Math.abs(await page.$eval('video', e => e.duration) - fixture.duration) < 0.1);
  });
  await check('shown and revised intervals seek and play', async () => {
    for (const [id, candidate] of [['#play-shown', fixture.shown], ['#play-selected', fixture.selected]]) {
      await page.click(id);
      await page.waitForFunction(start => {
        const v = document.querySelector('video');
        return !v.paused && v.currentTime >= start && v.currentTime < start + 2;
      }, {}, candidate.start);
      await page.$eval('video', e => e.pause());
    }
  });
  await check('interval playback stops at the recorded end', async () => {
    await page.click('#play-selected');
    await page.$eval('video', (v, end) => {v.currentTime = end - 0.15;}, fixture.selected.end);
    await page.waitForFunction(() => document.querySelector('video').paused, {timeout: 3000});
    assert.ok(Math.abs(await page.$eval('video', e => e.currentTime) - fixture.selected.end) < 0.5);
  });
  await check('download preserves exact replay bytes', async () => {
    const downloadDir = path.join(output, 'downloads');
    await fs.mkdir(downloadDir);
    const session = await page.createCDPSession();
    await session.send('Browser.setDownloadBehavior', {behavior: 'allow', downloadPath: downloadDir});
    await page.click('#download-trace');
    let bytes;
    for (let attempt = 0; attempt < 40; attempt++) {
      try { bytes = await fs.readFile(path.join(downloadDir, 'long-video-replay.json')); break; }
      catch (error) { if (error.code !== 'ENOENT') throw error; await new Promise(resolve => setTimeout(resolve, 100)); }
    }
    assert.deepEqual(bytes, Buffer.from(fixture.traceBase64, 'base64'));
    receipt.traceSha256 = createHash('sha256').update(bytes).digest('hex');
    await session.detach();
  });
  await check('desktop and phone layouts fit without hidden horizontal content', async () => {
    for (const [name, width, height] of [['desktop', 1440, 1000], ['phone', 375, 812], ['small-phone', 320, 740]]) {
      await page.setViewport({width, height, deviceScaleFactor: 1});
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, name);
      assert.equal(await page.$$eval('button,a,summary', elements => elements.filter(e => e.getClientRects().length).every(e => e.getBoundingClientRect().right <= innerWidth)), true, name);
      const screenshot = path.join(output, `${name}.png`);
      await page.screenshot({path: screenshot, fullPage: true});
      receipt.screenshots.push(screenshot);
    }
  });
  await check('keyboard focus is visible and disclosures are accessible', async () => {
    await page.focus('#play-shown');
    await page.keyboard.press('Tab');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'play-selected');
    assert.ok(await page.evaluate(() => parseFloat(getComputedStyle(document.activeElement).outlineWidth) >= 2));
    await page.focus('#candidates-summary');
    await page.keyboard.press('Enter');
    assert.equal(await page.$eval('#candidates', e => e.open), true);
  });
  await check('no external requests, browser errors or storage access', async () => {
    assert.deepEqual(receipt.externalRequests, []);
    assert.deepEqual(receipt.browserErrors, []);
    assert.deepEqual(receipt.storageAccesses, []);
  });
  receipt.status = 'passed';
} catch (error) {
  receipt.status = 'failed'; receipt.reason = error.stack;
  process.exitCode = 1;
} finally {
  if (browser) await browser.close();
  receipt.browserCloseCompleted = Boolean(browser);
  await fs.writeFile(path.join(output, 'receipt.json'), `${JSON.stringify(receipt, null, 2)}\n`);
  console.log(JSON.stringify(receipt, null, 2));
}
