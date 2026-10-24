/* The preview verifies presentation; Django tests cover account/session limits. */
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE
    ? pathToFileURL(path.resolve(process.env.PLAYWRIGHT_MODULE)).href : 'playwright');
const origin = process.env.BASE_URL || 'http://127.0.0.1:8767';
const channel = process.env.BROWSER_CHANNEL || 'msedge';
const browser = await chromium.launch(channel === 'chromium' ? {} : {channel});
await mkdir('.review/ui', {recursive: true});
try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    for (const route of ['/', '/about/', '/khoa-hoc/', '/roadmap/', '/problems/', '/problem/preview',
                         '/organization/preview/problems/']) {
        await page.goto(origin + route);
        await page.waitForLoadState('networkidle');
        assert.equal(await page.locator('a[href="/ho-tro/"]').count(), 0);
        const button = page.locator('#csat-contact-toggle');
        assert.equal((await button.innerText()).trim(), route.includes('/problem') ? 'Nhận gợi ý ngay!' : 'Liên hệ CSAT');
        await button.click();
        const links = page.locator('#csat-contact-panel a');
        assert.equal(await links.count(), 5);
        assert.equal(await page.locator('#csat-contact-panel > strong').count(), 0);
        assert.equal(await page.locator('#csat-contact-panel strong').count(), 4);
        assert.equal(await page.locator('#csat-contact-panel a[href="mailto:csattutor@gmail.com"]').count(), 1);
        const colors = await links.evaluateAll(nodes => nodes.map(node => getComputedStyle(node).color));
        assert.equal(new Set(colors).size, 4);
        assert.ok(await links.evaluateAll(nodes => nodes.every(node => getComputedStyle(node).backgroundColor === 'rgba(0, 0, 0, 0)' && getComputedStyle(node).borderTopWidth === '0px')));
        assert.equal(await page.locator('#csat-contact-panel a[href*="tiktok"], #csat-contact-panel a[href$="/login"]').count(), 0);
        await page.keyboard.press('Escape');
        assert.equal(await page.locator('#csat-contact-panel').isVisible(), false);
        assert.equal(await page.evaluate(() => document.activeElement.id), 'csat-contact-toggle');
    }
    assert.equal((await page.request.get(origin + '/ho-tro/')).status(), 404);
    for (const viewport of [{width: 375, height: 812}, {width: 812, height: 375}]) {
        await page.setViewportSize(viewport);
        await page.goto(origin + '/roadmap/');
        await page.waitForLoadState('networkidle');
        const contact = await page.locator('#csat-contact-toggle').boundingBox();
        const toolbar = await page.locator('.study-toolbar').boundingBox();
        assert.ok(contact.y + contact.height <= toolbar.y - 8, 'Contact clears toolbar on mobile/landscape');
        await page.locator('#csat-contact-toggle').click();
        const panel = await page.locator('#csat-contact-panel').boundingBox();
        assert.ok(panel.x >= 0 && panel.y >= 0 && panel.x + panel.width <= viewport.width);
        await page.keyboard.press('Escape');
    }
    for (const width of [375, 768, 1440]) {
        await page.setViewportSize({width, height: 900});
        for (const theme of ['light', 'dark']) {
            await page.goto(origin + '/?role=user&welcome_preview=1');
            await page.waitForFunction(() => Boolean(window.siteTheme));
            await page.evaluate(value => window.siteTheme.apply(value, false), theme);
            const popup = page.locator('dialog.csat-welcome');
            await popup.waitFor({state: 'visible'});
            assert.equal(await popup.evaluate(node => node.open), true);
            assert.equal(await page.evaluate(() => document.activeElement.className), 'csat-welcome-done');
            assert.equal(await popup.locator('.csat-welcome-done').evaluate(node => getComputedStyle(node).boxShadow), 'none');
            const ink = await popup.locator('.csat-welcome-done').evaluate(node => getComputedStyle(node).color);
            const surface = await popup.evaluate(node => getComputedStyle(node).backgroundColor);
            assert.notEqual(ink, surface, 'Dismiss button stays readable in both themes');
            assert.match(await popup.innerText(), /hoàn toàn miễn phí <3/);
            assert.equal(await popup.locator('a[href^="https://"]').count(), 2);
            const box = await popup.boundingBox();
            assert.ok(box.x >= 0 && box.x + box.width <= width && box.y >= 0 && box.y + box.height <= 900);
            assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
            await page.screenshot({path: `.review/ui/welcome-${width}-${theme}.png`});
            if (width === 1440 && theme === 'light') await popup.screenshot({path: '.review/ui/welcome-popup.png'});
            await page.keyboard.press('Escape');
            assert.equal(await popup.isVisible(), false);
            await page.reload();
            await popup.waitFor({state: 'visible'});
            await popup.locator('.csat-welcome-done').click();
            assert.equal(await popup.isVisible(), false);
        }
    }
    // Exercise the production branch with a mocked authenticated CSRF form/response.
    let requests = 0;
    await page.route('**/csat/welcome/claim/', route => {
        requests++;
        assert.equal(route.request().method(), 'POST');
        assert.equal(route.request().headers()['x-csrftoken'], 'fixture-token');
        return route.fulfill({json: {show: requests === 1}});
    });
    await page.route(origin + '/?role=user', async route => {
        const response = await route.fetch();
        const html = (await response.text()).replace(/(<form id="set_theme"[^>]*>)/,
            '$1<input name="csrfmiddlewaretoken" value="fixture-token" type="hidden">');
        await route.fulfill({response, body: html});
    });
    await page.goto(origin + '/?role=user');
    await page.locator('dialog.csat-welcome').waitFor({state: 'visible'});
    await page.keyboard.press('Escape');
    await page.reload();
    await page.waitForLoadState('networkidle');
    assert.equal(requests, 2);
    assert.equal(await page.locator('dialog.csat-welcome').isVisible(), false);
    assert.deepEqual(errors, []);
    console.log('PASS: global contact, contextual label, four colors, support removed, popup responsive/themes/focus/close and CSRF claim.');
} finally {
    await browser.close();
}
