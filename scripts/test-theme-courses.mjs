/* Isolated browser regression tests using the real theme/carousel scripts and SCSS. */
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import * as sass from 'sass';

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE
    ? pathToFileURL(path.resolve(process.env.PLAYWRIGHT_MODULE)).href : 'playwright');
const theme = await readFile('resources/csat-theme.js', 'utf8');
const courses = await readFile('resources/csat-courses.js', 'utf8');
const scss = (await readFile('resources/csat-courses.scss', 'utf8')).replace('@use "vars"', '@use "vars-default"');
const css = sass.compileString(scss, {loadPaths: ['resources']}).css;
const writes = [];
const server = http.createServer(async (req, res) => {
    const url = new URL(req.url, 'http://localhost');
    if (url.pathname === '/theme.js' || url.pathname === '/courses.js') {
        res.setHeader('Content-Type', 'text/javascript'); res.end(url.pathname === '/theme.js' ? theme : courses); return;
    }
    if (url.pathname.endsWith('.css')) { res.setHeader('Content-Type', 'text/css'); res.end(css); return; }
    if (url.pathname === '/set-theme') {
        let body = ''; for await (const part of req) body += part;
        writes.push(new URLSearchParams(body));
        await new Promise(resolve => setTimeout(resolve, 250));
        res.end('{}'); return;
    }
    res.setHeader('Content-Type', 'text/html; charset=utf-8');
    res.end(`<!doctype html><html><head><meta name="viewport" content="width=device-width">
      <link class="theme-css" rel="stylesheet" href="/light.css" data-light="/light.css" data-dark="/dark.css">
      <script id="csat-theme-bootstrap" src="/theme.js" data-account="${url.searchParams.get('account') || 'guest'}" data-preference="light"></script>
      <style>body{margin:0} .csat-course{min-height:200px}</style></head><body>
      <form id="set_theme" action="/set-theme"><input name="csrfmiddlewaretoken" value="fixture"></form>
      <button id="theme-toggle" role="switch" aria-checked="false">Theme</button>
      <select name="site_theme"><option>light</option><option>dark</option><option>auto</option></select>
      <a id="next" href="/?page=2">Next page</a>
      <section data-course-carousel class="csat-courses"><div class="csat-course-controls" hidden>
      <button data-course-prev>Previous</button><button data-course-next>Next</button></div>
      <div class="csat-course-track">${['A','B','C','E','K'].map(code => `<article class="csat-course" data-course="${code}"><h3>Lớp ${code}</h3><details><summary>Details</summary><p>Expanded course content</p></details><a href="/course/${code}">Register ${code}</a></article>`).join('')}</div>
      <p class="csat-course-position" aria-live="polite"></p></section><script src="/courses.js" defer></script></body></html>`);
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch(process.env.BROWSER_CHANNEL === 'chromium' ? {} : {channel: process.env.BROWSER_CHANNEL || 'msedge'});
const context = await browser.newContext({reducedMotion: 'reduce'});
const page = await context.newPage();
const errors = []; page.on('pageerror', error => errors.push(error.stack || error.message));
try {
    await page.goto(origin);
    await page.locator('#theme-toggle').click();
    await page.locator('#next').click(); // Leave while the POST response is delayed.
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
    await page.goBack();
    assert.equal(await page.locator('body').getAttribute('data-theme'), 'dark');
    await page.locator('#theme-toggle').click();
    await page.locator('#theme-toggle').click();
    await page.waitForTimeout(900);
    assert.equal(writes.at(-1).get('theme'), 'dark');
    assert.ok(writes.at(-1).get('theme_revision'));
    const other = await context.newPage(); await other.goto(origin);
    await page.locator('select').selectOption('auto');
    await other.waitForFunction(() => document.querySelector('select').value === 'auto');
    await page.emulateMedia({colorScheme: 'dark'});
    await page.waitForFunction(() => document.documentElement.dataset.theme === 'dark');
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
    await page.goto(origin + '/?account=42');
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'light', 'New account does not inherit guest theme');
    // During a theme stylesheet swap, cards can briefly lose their horizontal layout.
    await page.locator('link.theme-css').evaluate(link => { link.disabled = true; });
    await page.locator('.csat-course-track').dispatchEvent('scroll');
    await page.waitForTimeout(220);
    await page.locator('link.theme-css').evaluate(link => { link.disabled = false; });
    await page.waitForTimeout(220);
    for (const width of [375, 768, 1024, 1280, 1440]) {
        await page.setViewportSize({width, height: 900}); await page.waitForTimeout(220);
        const boxes = await page.evaluate(() => {
            const track = document.querySelector('.csat-course-track').getBoundingClientRect();
            return [...document.querySelectorAll('.csat-course')].map(card => {
                const box = card.getBoundingClientRect();
                return {full: box.left >= track.left - 1 && box.right <= track.right + 1,
                    visible: box.right > track.left + 1 && box.left < track.right - 1};
            });
        });
        assert.equal(boxes.filter(box => box.full).length, width >= 1280 ? 3 : width >= 768 ? 2 : 1, `${width}px full cards`);
        assert.equal(boxes.filter(box => box.visible && !box.full).length, 2, `${width}px edge previews`);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'No document overflow');
        for (let step = 0; step < 6; step++) {
            await page.locator('[data-course-next]').click(); await page.waitForTimeout(600);
            const enabled = await page.locator('.csat-course:not([inert])').evaluateAll(items => items.map(item => item.dataset.course));
            assert.equal(new Set(enabled).size, 5, 'Exactly one focusable representative per course');
            assert.equal(enabled.length, 5);
            const visibleDisabled = await page.evaluate(() => [...document.querySelectorAll('.csat-course[inert]')].filter(item => {
                const box = item.getBoundingClientRect(); return box.left >= 0 && box.right <= innerWidth;
            }).length);
            assert.equal(visibleDisabled, 0, 'Every fully visible card is interactive at the loop seam');
        }
    }
    const beforeDetails = await page.locator('.csat-course-position').innerText();
    const visibleIndex = await page.locator('.csat-course').evaluateAll(items => items.findIndex(item => {
        const box = item.getBoundingClientRect(); return !item.inert && box.left >= 0 && box.right <= innerWidth;
    }));
    await page.locator('.csat-course').nth(visibleIndex).locator('summary').click();
    await page.waitForTimeout(240);
    assert.equal(await page.locator('.csat-course-position').innerText(), beforeDetails,
        'Expanding content does not reset the carousel');
    await page.keyboard.press('ArrowRight');
    await page.waitForFunction(previous => document.querySelector('.csat-course-position').textContent !== previous,
        beforeDetails);
    assert.notEqual(await page.locator('.csat-course-position').innerText(), beforeDetails, 'Keyboard arrows navigate cards');
    for (const key of ['ArrowRight', 'ArrowLeft']) {
        for (let step = 0; step < 7; step++) {
            const previous = await page.locator('.csat-course-position').innerText();
            await page.keyboard.press(key);
            await page.waitForFunction(value => document.querySelector('.csat-course-position').textContent !== value,
                previous);
            assert.equal(await page.evaluate(() => document.activeElement.tagName), 'SUMMARY',
                'Keyboard focus follows the matching control across loop boundaries');
            const enabled = await page.locator('.csat-course:not([inert])').evaluateAll(items => items.map(item => item.dataset.course));
            assert.equal(enabled.length, 5);
            assert.equal(new Set(enabled).size, 5, 'Loop normalization never duplicates keyboard destinations');
        }
    }
    const beforeWheel = await page.locator('.csat-course-track').evaluate(track => track.scrollLeft);
    await page.locator('.csat-course-track').hover();
    // Cross a full card width so mandatory snapping is not allowed to settle back
    // at the original card after a small touchpad movement.
    await page.mouse.wheel(700, 0);
    await page.waitForFunction(previous => document.querySelector('.csat-course-track').scrollLeft !== previous,
        beforeWheel);
    assert.notEqual(await page.locator('.csat-course-track').evaluate(track => track.scrollLeft), beforeWheel,
        'Native horizontal wheel scrolling remains available');
    const plainContext = await browser.newContext({javaScriptEnabled: false});
    const plain = await plainContext.newPage(); await plain.goto(origin);
    assert.equal(await plain.locator('.csat-course').count(), 5, 'All five courses exist without JavaScript');
    assert.equal(await plain.locator('.csat-course a').count(), 5);
    await plainContext.close();
    assert.deepEqual(errors, []);
    console.log('PASS: theme delayed navigation, rapid changes, auto, multi-tab/account separation; carousel 5 widths, six wrap steps each, keyboard, wheel, expansion and no-JS.');
} finally { await browser.close(); server.close(); }
