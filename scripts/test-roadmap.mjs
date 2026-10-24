import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, mkdir } from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const assetRoot = path.join(root, 'resources', 'csat-roadmap');
const source = JSON.parse(await readFile(path.join(assetRoot, 'source.json'), 'utf8'));
for (const [name, hash] of Object.entries(source.assets)) {
  assert.equal(createHash('sha256').update(await readFile(path.join(assetRoot, name))).digest('hex'), hash, name);
}
const data = JSON.parse(await readFile(path.join(assetRoot, 'roadmap.d09f0efd29b0.json'), 'utf8'));
assert.equal(data.nodes.length, 43);
assert.equal(new Set(data.nodes.map(topic => topic.csatoj_tag_id)).size, 43);
assert.equal(data.nodes.reduce((sum, topic) => sum + topic.prerequisites.length, 0), 57);

const playwrightModule = process.env.PLAYWRIGHT_MODULE;
const { chromium } = await import(playwrightModule ? pathToFileURL(path.resolve(playwrightModule)).href : 'playwright');
let server;
let origin = process.env.BASE_URL;
if (!origin) {
  const template = await readFile(path.join(root, 'templates', 'roadmap.html'), 'utf8');
  const body = /{% block body %}([\s\S]*?){% endblock %}/.exec(template)[1]
    .replace(/{{ static\('([^']+)'\) }}/g, '/static/$1');
  const html = `<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/static/csat-roadmap/roadmap.css"><style>@font-face{font-family:Archivo;src:url(/static/fonts/archivo-400.woff2)}body{margin:0}#navigation{position:fixed;inset:10px 12px auto;height:58px;background:#f8f7f2;z-index:500;border:1px solid #191917;border-radius:30px;display:flex;align-items:center;padding:0 20px;box-sizing:border-box;font:700 15px Archivo}#navigation a{color:#191917}#navigation button{margin-left:auto}</style></head><body data-theme="light"><nav id="navigation"><a href="/roadmap/">CSATOJ · Roadmap</a><button id="fixture-theme" onclick="document.body.dataset.theme=document.body.dataset.theme==='dark'?'light':'dark'">Sáng / tối</button></nav><div id="page-container"><main id="content"><div id="content-body">${body}</div></main></div><script type="module" src="/static/csat-roadmap/boot.js"></script></body></html>`;
  server = http.createServer(async (request, response) => {
    try {
      const pathname = decodeURIComponent(new URL(request.url, 'http://localhost').pathname);
      if (pathname === '/roadmap/' || pathname === '/') {
        response.setHeader('Content-Type', 'text/html; charset=utf-8');
        response.end(html);
        return;
      }
      if (!pathname.startsWith('/static/')) throw new Error('not found');
      const resourceRoot = path.join(root, 'resources');
      const target = path.resolve(resourceRoot, pathname.slice('/static/'.length));
      if (!target.startsWith(resourceRoot + path.sep)) throw new Error('outside resources');
      const types = { '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
      response.setHeader('Content-Type', types[path.extname(target)] || 'application/octet-stream');
      response.end(await readFile(target));
    } catch {
      response.writeHead(404).end();
    }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  origin = `http://127.0.0.1:${server.address().port}`;
}
const url = new URL('/roadmap/', origin).href;
const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'msedge' });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
const failures = [];
page.on('pageerror', error => failures.push(error.message));
const requests = [];
page.on('request', request => { if (/csat-roadmap\/diagram-/.test(request.url())) requests.push(request.url()); });
const ready = count => page.waitForFunction(expected => document.querySelectorAll('#stage [data-node]').length === expected && document.querySelector('#canvas').getAttribute('aria-busy') === 'false', count);
// Check after the dialog's queued close event has had a rendering opportunity.
// An immediate assertion can miss focus being stolen by an old close handler.
const focusedTopic = () => page.evaluate(() => new Promise(resolve => {
  requestAnimationFrame(() => requestAnimationFrame(() => resolve(document.activeElement.dataset.node)));
}));
const theme = async name => {
  await page.evaluate(value => {
    if (window.siteTheme) window.siteTheme.apply(value);
    document.body.dataset.theme = value;
  }, name);
  await page.waitForFunction(() => [...document.querySelectorAll('link[rel=stylesheet]')].every(link => link.disabled || link.sheet));
};
const controlColors = async name => {
  const ink = name === 'dark' ? 'rgb(248, 247, 242)' : 'rgb(25, 25, 23)';
  assert.equal(await page.locator('#plus').evaluate(element => getComputedStyle(element).color), ink, 'Toolbar icon contrasts with its theme surface');
  assert.equal(await page.locator('#download').evaluate(element => getComputedStyle(element).color), ink, 'Download icon contrasts with its theme surface');
  assert.equal(await page.locator('.search-field>.study-icon').evaluate(element => getComputedStyle(element).color), ink, 'Search icon contrasts with its theme surface');
  assert.equal(await page.locator('.study-class-nav button[aria-pressed=false]').first().evaluate(element => getComputedStyle(element).color), 'rgb(25, 25, 23)', 'Inactive class labels stay dark on cream');
  assert.equal(await page.locator('.study-class-nav button[aria-pressed=true]').evaluate(element => getComputedStyle(element).color), 'rgb(255, 254, 249)', 'Active class label stays light on ink');
};
const view = async (name, count) => {
  if (!await page.locator('.study-rail').evaluate(rail => rail.open)) await page.locator('.study-rail>summary').click();
  await page.locator(`[data-view="${name}"]`).click();
  await ready(count);
};
try {
  await page.goto(url);
  await ready(43);
  await theme('light');
  await controlColors('light');
  if (process.env.BASE_URL) {
    assert.equal(await page.locator('.csat-contact').isVisible(), true, 'Contact available on Road map');
    const contact = await page.locator('#csat-contact-toggle').boundingBox();
    const toolbar = await page.locator('.study-toolbar').boundingBox();
    assert.ok(contact.y + contact.height <= toolbar.y - 8, 'Contact stays above roadmap controls');
    assert.equal(await page.locator('.csat-site-background').isVisible(), false, 'Roadmap has its own notebook background');
    assert.equal(await page.locator('footer').evaluate(element => getComputedStyle(element).position), 'relative', 'Footer remains in document flow');
  }
  assert.equal(requests.length, 1, 'Load only the initial SVG');
  for (const [name, count] of [['A', 9], ['B', 15], ['C', 19], ['DP', 7], ['full', 43]]) await view(name, count);
  assert.equal(requests.length, 5, 'Revisiting a view uses its cached SVG');
  const download = await page.locator('#download').getAttribute('href');
  assert.equal((await page.request.get(download)).status(), 200);
  const downloadEvent = page.waitForEvent('download');
  await page.locator('#download').click();
  assert.equal((await downloadEvent).suggestedFilename(), 'CSAT-roadmap-full.svg');

  await page.locator('[data-mode="list"]').click();
  await page.waitForFunction(() => document.querySelectorAll('#list .topic').length === 43);
  for (const topic of data.nodes) {
    await page.locator(`#list [data-node="${topic.id}"]`).click();
    assert.equal(await page.locator('#topic-title').textContent(), topic.title);
    assert.equal(await page.locator('#csatoj-link').getAttribute('href'), topic.csatoj_url);
    assert.equal(await page.locator('#prerequisites [data-related]').count(), topic.prerequisites.length);
    await page.locator('#topic-details summary').click();
    assert.equal(await page.locator('#detail-list li').count(), topic.details.length);
    await page.keyboard.press('Escape');
  }
  await page.locator('#search').fill('quy hoach dong');
  await page.waitForFunction(() => document.querySelector('#result').textContent.includes('kết quả'));
  assert.ok(await page.locator('#list .topic').count() > 0, 'Search ignores Vietnamese accents');
  await page.locator('#clear-search').click();
  await page.locator('[data-mode="diagram"]').click();
  await ready(43);
  const before = await page.locator('#scale-label').textContent();
  await page.locator('#plus').click();
  assert.notEqual(await page.locator('#scale-label').textContent(), before);
  const width = await page.locator('#stage>svg').evaluate(svg => svg.style.width);
  await page.locator('#search').fill('A01');
  await page.waitForFunction(() => document.querySelector('#stage [data-node="A01"]').classList.contains('matched'));
  assert.equal(await page.locator('#stage>svg').evaluate(svg => svg.style.width), width, 'Search keeps zoom');
  await page.locator('#search').press('Enter');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.node), 'A01');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.querySelector('#topic-dialog').open);
  await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.node), 'A01', 'Closing restores focus');
  await page.locator('#clear-search').click();
  await view('A', 9);
  await view('B', 15);
  await page.goBack();
  await ready(9);
  await page.goForward();
  await ready(15);
  await page.goto(url + '#view=DP&tag=D02');
  await ready(7);
  await page.waitForFunction(() => document.querySelector('#topic-dialog').open);
  assert.equal(await page.locator('#topic-code').textContent(), 'D02');
  await page.locator('#locate').click();
  await ready(43);
  assert.equal(await focusedTopic(), 'D02', 'Cached Locate retains topic focus after dialog closes');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.querySelector('#topic-dialog').open);
  await page.keyboard.press('Escape');
  assert.equal(await focusedTopic(), 'D02', 'Ordinary close still restores the diagram opener');

  // A new document starts without the full diagram in its cache.
  await page.goto(url + '?focus=cold#view=DP&tag=D02');
  await ready(7);
  await page.waitForFunction(() => document.querySelector('#topic-dialog').open);
  await page.locator('#locate').click();
  await ready(43);
  assert.equal(await focusedTopic(), 'D02', 'Cold deep-link Locate focuses the newly loaded topic');

  if (process.env.SCREENSHOT_DIR) {
    await mkdir(process.env.SCREENSHOT_DIR, { recursive: true });
    await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, 'roadmap-desktop.png') });
  }
  await theme('dark');
  await controlColors('dark');
  assert.equal(await page.locator('.self-study-roadmap').evaluate(element => getComputedStyle(element).getPropertyValue('--study-ink').trim()), '#f8f7f2');
  if (process.env.SCREENSHOT_DIR) await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, 'roadmap-dark.png') });
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto(url);
  await ready(43);
  await theme('light');
  for (const selector of ['.study-toolbar', '.study-rail']) {
    const bounds = await page.locator(selector).boundingBox();
    assert.ok(bounds.x >= 0 && bounds.x + bounds.width <= 375, `${selector} stays within mobile viewport`);
  }
  await view('DP', 7);
  await page.locator('[data-mode="list"]').click();
  await page.waitForFunction(() => document.querySelectorAll('#list .topic').length === 7);
  await page.locator('#list [data-node="D07"]').click();
  assert.equal(await page.locator('#topic-code').textContent(), 'D07');
  await page.keyboard.press('Escape');
  if (process.env.SCREENSHOT_DIR) await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, 'roadmap-mobile.png') });
  await theme('dark');
  await controlColors('dark');
  assert.equal(await page.locator('#list .topic').first().evaluate(element => getComputedStyle(element).color), 'rgb(248, 247, 242)', 'List topics contrast in dark mode');
  if (process.env.SCREENSHOT_DIR) await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, 'roadmap-mobile-dark.png') });
  await page.locator('#list [data-node="D07"]').click();
  if (process.env.SCREENSHOT_DIR) await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, 'roadmap-mobile-dialog-dark.png') });
  await page.keyboard.press('Escape');
  await page.emulateMedia({ media: 'print' });
  assert.equal(await page.locator('.study-toolbar').isVisible(), false);
  assert.equal(await page.locator('.study-rail').isVisible(), false);
  await page.emulateMedia({ media: 'screen' });

  let failed = false;
  await page.route('**/csat-roadmap/diagram-B*.svg', route => {
    if (!failed) { failed = true; return route.abort(); }
    return route.continue();
  });
  await page.goto(url + '#view=B');
  await page.waitForFunction(() => !document.querySelector('#retry').hidden);
  await page.locator('#retry').click();
  await ready(15);
  const noJs = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 375, height: 812 } });
  const fallback = await noJs.newPage();
  await fallback.goto(url);
  assert.equal(await fallback.locator('.study-static-link a').isVisible(), true);
  await fallback.waitForFunction(() => document.querySelector('.study-static-map').complete);
  assert.ok(await fallback.locator('.study-static-map').evaluate(image => image.naturalWidth > 0));
  assert.equal(await fallback.locator('.study-toolbar').isVisible(), false);
  await noJs.close();
  const touch = await browser.newContext({ isMobile: true, hasTouch: true, viewport: { width: 375, height: 812 } });
  const touchPage = await touch.newPage();
  await touchPage.goto(url);
  await touchPage.waitForFunction(() => document.querySelectorAll('#stage [data-node]').length === 43);
  assert.equal(await touchPage.evaluate(() => document.documentElement.clientWidth), 375, 'Touch browser keeps the device-width layout viewport');
  assert.equal(await touchPage.evaluate(() => innerWidth), 375, 'Wide SVG does not inflate the touch layout viewport');
  assert.equal(await touchPage.locator('.study-rail').evaluate(element => element.open), false, 'Touch mobile starts with a collapsed class panel');
  for (const selector of ['#navigation', '.study-toolbar']) {
    const bounds = await touchPage.locator(selector).boundingBox();
    assert.ok(bounds.x >= 0 && bounds.x + bounds.width <= 375, `${selector} stays within the actual touch viewport`);
    assert.ok(bounds.y >= 0 && bounds.y + bounds.height <= 812, `${selector} stays within touch viewport height`);
  }
  const firstTopic = await touchPage.locator('#stage [data-node]').first().boundingBox();
  assert.ok(firstTopic.x >= 0 && firstTopic.x + firstTopic.width <= 375, 'Initial topic is centered in the touch viewport');
  if (process.env.SCREENSHOT_DIR) await touchPage.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, 'roadmap-touch-initial.png') });
  await touchPage.locator('#stage [data-node]').first().tap();
  const dialogBounds = await touchPage.locator('#topic-dialog').boundingBox();
  assert.ok(dialogBounds.x >= 0 && dialogBounds.x + dialogBounds.width <= 375, 'Touch dialog remains inside the viewport');
  if (process.env.SCREENSHOT_DIR) await touchPage.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, 'roadmap-touch-dialog.png') });
  await touchPage.locator('#close-dialog').tap();
  await touchPage.locator('#search').fill('D07');
  await touchPage.locator('#search').press('Enter');
  const destination = await touchPage.locator('#stage [data-node="D07"]').boundingBox();
  const toolbarTop = (await touchPage.locator('.study-toolbar').boundingBox()).y;
  assert.ok(destination.x >= 0 && destination.x + destination.width <= 375, 'Touch search pans to a distant topic horizontally');
  assert.ok(destination.y >= 130 && destination.y + destination.height <= toolbarTop, 'Touch search scrolls to a distant topic between the controls');
  await touch.close();
  assert.deepEqual(failures, [], 'No browser runtime exceptions');
  console.log('PASS: snapshot integrity; 5 views/lazy cache; 43 dialogs, tags and details; search/zoom; keyboard/focus; history/deep links; download; dark/mobile/print/no-JS; failed SVG retry.');
  console.log(process.env.BASE_URL ? 'Verified in local OJ shell: ' + url : 'Verified in isolated template fixture; full Django shell still requires preview QA.');
} finally {
  await browser.close();
  if (server) await new Promise(resolve => server.close(resolve));
}
