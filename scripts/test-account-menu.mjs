/* Role fixtures verify menu rendering; they do not grant or test Django permissions. */
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE
    ? pathToFileURL(path.resolve(process.env.PLAYWRIGHT_MODULE)).href : 'playwright');
const origin = process.env.BASE_URL || 'http://127.0.0.1:8767';
const channel = process.env.BROWSER_CHANNEL || 'msedge';
const browser = await chromium.launch(channel === 'chromium' ? {} : { channel });
await mkdir('.review/ui', { recursive: true });
try {
    for (const role of ['guest', 'user', 'staff', 'admin']) {
        for (const organization of [false, true]) {
            const page = await browser.newPage({ reducedMotion: 'reduce' });
            const errors = [];
            page.on('pageerror', error => errors.push(error.message));
            await page.route('**/notifications/ajax/**', route => route.fulfill({
                json: { unread_count: 1, notifications: [{ id: 1, title: 'Kết quả luyện tập', body: 'Bài nộp đã được chấm.' }] },
            }));
            const route = organization ? '/organization/preview/problems/' : '/';
            await page.goto(`${origin}${route}?role=${role}`);
            await page.waitForLoadState('networkidle');
            assert.equal(await page.locator('.nav-account-menu').count(), role === 'guest' ? 0 : 1);
            assert.equal(await page.locator('.nav-account-menu a[href="/admin/"]').count(), ['staff', 'admin'].includes(role) ? 1 : 0);
            assert.equal(await page.locator('a[href="/config/"]').count(), role === 'admin' ? 1 : 0);
            const portalLink = page.locator('#nav-list a[href="/csat/portal-connections/"]');
            assert.equal(await portalLink.count(), role === 'admin' && !organization ? 1 : 0);
            if (organization) {
                assert.equal(await page.locator('a.nav-problem-list[aria-current="page"]').count(), 1);
                assert.equal(await page.locator('#nav-list > li > a:not([href^="/organization/preview/"])').count(), 0);
            }
            for (const width of [375, 812, 1440]) {
                await page.setViewportSize({ width, height: width === 812 ? 375 : 900 });
                for (const theme of ['light', 'dark']) {
                    await page.evaluate(value => window.siteTheme.apply(value, false), theme);
                    await page.waitForFunction(value => getComputedStyle(document.documentElement).colorScheme === value, theme);
                    const account = page.locator(role === 'guest' ? '.nav-identity .anon a' : '.nav-identity summary');
                    assert.equal(await account.evaluateAll(els => els.filter(el => el.getClientRects().length).length), role === 'guest' ? 2 : 1);
                    if (width <= 1400 && !await page.locator('#nav-list').isVisible()) await page.locator('#navicon').click();
                    if (role === 'admin' && !organization) {
                        const members = page.locator('#nav-list > li > a[href="/users/"]');
                        await members.focus();
                        await page.keyboard.press('ArrowDown');
                        assert.ok(await portalLink.isVisible(), 'Portal entry opens with the members dropdown');
                        await page.keyboard.press('Escape');
                        if (width <= 1400 && !await page.locator('#nav-list').isVisible()) {
                            await page.locator('#navicon').click();
                        }
                    }
                    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `${role}/${width}: no overflow`);
                    if (role !== 'guest') {
                        const summary = page.locator('.nav-account-menu summary');
                        await summary.focus();
                        await page.keyboard.press('Enter');
                        assert.ok(await page.locator('.nav-account-menu').getAttribute('open') !== null);
                        const logout = page.locator('.nav-account-menu button[type="submit"]');
                        await logout.scrollIntoViewIfNeeded();
                        const box = await logout.boundingBox();
                        assert.ok(box && box.width >= 44 && box.height >= 44);
                        assert.equal(await page.locator('.nav-account-menu form').getAttribute('method'), 'POST');
                        await logout.focus();
                        await page.keyboard.press('Escape');
                        assert.equal(await page.locator('.nav-account-menu').getAttribute('open'), null);
                        assert.ok(await summary.evaluate(element => element === document.activeElement));
                        if (!await page.locator('.notification-bell').isVisible()) await page.locator('#navicon').click();
                        await page.locator('.notification-bell').click();
                        await page.locator('.notification-item-title').waitFor();
                        assert.equal(await page.locator('.notification-bell').getAttribute('aria-expanded'), 'true');
                        const panel = await page.locator('.notification-panel').boundingBox();
                        assert.ok(panel && panel.x >= 0 && panel.x + panel.width <= width + 1, 'Notification panel fits');
                        if (role === 'admin' && organization) {
                            await page.screenshot({ path: `.review/ui/menu-${width}-${theme}.png`, fullPage: true });
                        }
                        await page.keyboard.press('Escape');
                        assert.equal(await page.locator('.notification-bell').getAttribute('aria-expanded'), 'false');
                        assert.equal(await page.locator('.notification-panel').isVisible(), false);
                    }
                    if (width <= 1400) await page.locator('#navicon').click();
                }
            }
            assert.deepEqual(errors, []);
            await page.close();
        }
    }
    console.log('PASS: guest/user/staff/admin, public/organization, 3 widths x 2 themes, account keyboard/logout form, notification panel and scoped links.');
} finally {
    await browser.close();
}
