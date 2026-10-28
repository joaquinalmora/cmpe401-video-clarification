/** Real browser acceptance for the offline policy-comparison page. No server, model, external request or existing profile. */
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const args = Object.fromEntries(process.argv.slice(2).reduce((pairs, item, i, all) => {
  if (i % 2 === 0) pairs.push([item, all[i + 1]]);
  return pairs;
}, []));
const html = path.resolve(args['--html']);
const fixture = JSON.parse(await fs.readFile(args['--fixture'], 'utf8'));
const output = path.resolve(args['--output']);
await fs.mkdir(output, {recursive: false});
const receipt = {status: 'running', html, checks: [], browserErrors: [], externalRequests: [], storageAccesses: [], screenshots: [], realModelCalls: 0};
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
  await page.waitForFunction(() => document.body.dataset.state === 'ready', {timeout: 30000});

  await check('evidence mode and question are labelled', async () => {
    const labels = await page.evaluate(() => ({mode: document.getElementById('mode-label').textContent,
      query: document.getElementById('query').textContent, unmeasured: document.body.textContent.includes('Quality unmeasured')}));
    assert.equal(labels.query, fixture.query);
    assert.ok(labels.unmeasured);
    assert.ok(labels.mode.length > 0 && (fixture.evidenceMode === 'synthetic_fixture') === labels.mode.startsWith('Synthetic'));
  });
  await check('each policy row shows its locked windows and candidate count', async () => {
    const rows = await page.evaluate(() => [...document.querySelectorAll('#policy-rows tr')].map(row => ({
      id: row.dataset.policy, windows: row.children[1].firstChild.textContent, candidates: Number(row.children[3].textContent)})));
    assert.deepEqual(rows.map(r => r.id), Object.keys(fixture.policies));
    for (const row of rows) {
      const expected = fixture.policies[row.id];
      assert.equal(row.windows, expected.windows ? expected.windows.map(w => `W${w}`).join(', ') : 'none');
      assert.equal(row.candidates, expected.candidates);
    }
  });
  await check('timeline draws one searched span per window and one tick per candidate', async () => {
    const tracks = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll('#policy-tracks .timeline-row')].map(row =>
      [row.dataset.policy, {searched: row.querySelectorAll('.searched').length, candidates: row.querySelectorAll('.candidate').length}])));
    for (const [id, expected] of Object.entries(fixture.policies)) {
      assert.equal(tracks[id].searched, (expected.windows || []).length, id);
      assert.equal(tracks[id].candidates, expected.candidates, id);
    }
  });
  await check('embedded prefix decodes as a 300-second video', async () => {
    await page.waitForFunction(() => document.getElementById('video').readyState >= 1, {timeout: 30000});
    const duration = await page.evaluate(() => document.getElementById('video').duration);
    assert.ok(Math.abs(duration - 300) < 0.1, `duration ${duration}`);
  });
  await check('a candidate button seeks, plays and stops at its end', async () => {
    await page.evaluate(() => { document.querySelector('#policy-candidates details').open = true; });
    const target = await page.evaluate(() => {
      const button = document.querySelector('#policy-candidates .candidate-list .button');
      button.click();
      return button.textContent;
    });
    await page.waitForFunction(() => !document.getElementById('video').paused || document.getElementById('playback-status').textContent.includes('did not start'), {timeout: 10000});
    const status = await page.evaluate(() => document.getElementById('playback-status').textContent);
    assert.ok(!status.includes('did not start'), status);
    await page.waitForFunction(() => document.getElementById('video').paused, {timeout: 30000});
    const state = await page.evaluate(() => ({time: document.getElementById('video').currentTime, status: document.getElementById('playback-status').textContent}));
    const end = Number(state.status.match(/–([\d.]+) s/)[1]);
    assert.ok(state.time >= end - 0.5 && state.time <= end + 0.75, `stopped at ${state.time} for ${target}`);
  });
  await check('desktop and phone layouts fit without horizontal overflow', async () => {
    for (const [name, width, height] of [['desktop', 1440, 1000], ['phone', 390, 844]]) {
      await page.setViewport({width, height, deviceScaleFactor: 1});
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      assert.ok(overflow <= 0, `${name} overflows by ${overflow}px`);
      const screenshot = path.join(output, `${name}.png`);
      await page.screenshot({path: screenshot, fullPage: true});
      receipt.screenshots.push(screenshot);
    }
  });
  await check('keyboard focus reaches a candidate button visibly', async () => {
    await page.setViewport({width: 1440, height: 1000, deviceScaleFactor: 1});
    await page.focus('#policy-candidates details summary');  // then a real keyboard move, so :focus-visible applies
    await page.keyboard.press('Tab');
    const focused = await page.evaluate(() => document.activeElement.matches('.candidate-list .button'));
    assert.ok(focused, 'Tab from the disclosure reaches its first candidate button');
    const outline = await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle);
    assert.notEqual(outline, 'none');
  });
  await check('no external requests, browser errors or storage access', async () => {
    assert.deepEqual(receipt.externalRequests, []);
    assert.deepEqual(receipt.browserErrors, []);
    assert.deepEqual(receipt.storageAccesses, []);
  });
  receipt.status = 'passed';
} catch (error) {
  receipt.status = 'failed'; receipt.reason = error.stack;
} finally {
  if (browser) await browser.close();
  receipt.browserCloseCompleted = Boolean(browser);
  await fs.writeFile(path.join(output, 'receipt.json'), JSON.stringify(receipt, null, 2) + '\n');
  console.log(JSON.stringify({status: receipt.status, checks: receipt.checks.length, reason: receipt.reason?.split('\n')[0]}));
  process.exitCode = receipt.status === 'passed' ? 0 : 1;
}
