/* Browser QA against scripts/preview-public.py or a running Django instance. */
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE
    ? pathToFileURL(path.resolve(process.env.PLAYWRIGHT_MODULE)).href : 'playwright');
const origin = process.env.BASE_URL || 'http://127.0.0.1:8767';
const output = process.env.SCREENSHOT_DIR || '.review/ui';
await mkdir(output, { recursive: true });
const channel = process.env.BROWSER_CHANNEL || 'msedge';
const browser = await chromium.launch(channel === 'chromium' ? {} : { channel });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
const errors = [];
page.on('pageerror', error => errors.push(error.message));
const failedAssets = [];
page.on('response', response => {
    if (['stylesheet', 'script', 'image', 'font'].includes(response.request().resourceType()) && response.status() >= 400) {
        failedAssets.push(response.url());
    }
});
async function assertHeaderLayout(target, width) {
    const controls = target.locator('.oj-brand, .nav-identity .anon a, #navicon');
    assert.equal(await target.locator('.nav-identity .anon a:visible').count(), 2, 'Guest actions stay on the header');
    const boxes = [];
    for (const control of await controls.all()) {
        if (!await control.isVisible()) continue;
        const box = await control.boundingBox();
        assert.ok(box && box.x >= 0 && box.x + box.width <= width + 1,
            `Header control fits ${width}px viewport`);
        boxes.push(box);
    }
    for (let i = 0; i < boxes.length; i++) {
        for (let j = i + 1; j < boxes.length; j++) {
            const a = boxes[i], b = boxes[j];
            assert.ok(a.x + a.width <= b.x + 1 || b.x + b.width <= a.x + 1 ||
                a.y + a.height <= b.y + 1 || b.y + b.height <= a.y + 1,
            'Brand, theme and drawer controls do not overlap');
        }
    }
}
async function testThemeSwitch(target) {
    const drawerClosed = !await target.locator('#theme-toggle').isVisible();
    if (drawerClosed) await target.locator('#navicon').click();
    const flags = await target.locator('#lang-switch').innerHTML();
    const formAction = await target.locator('#set_theme').getAttribute('action');
    const endpoint = new URL(formAction, origin).href;
    const persistedThemes = [];
    // This is a UI test: observe the real persistence request without changing a profile/cookie.
    await target.route(endpoint, async route => {
        persistedThemes.push(new URLSearchParams(route.request().postData()).get('theme'));
        await route.fulfill({ status: 200, contentType: 'text/plain', body: '' });
    });
    try {
        for (let attempt = 0; attempt < 2; attempt++) {
            const next = await target.evaluate(() => window.siteTheme.get() === 'dark' ? 'light' : 'dark');
            const response = target.waitForResponse(endpoint);
            await target.locator('#theme-toggle').click();
            await response;
            await target.waitForFunction(theme => getComputedStyle(document.documentElement).colorScheme === theme, next);
            assert.equal(await target.locator('#theme-toggle').getAttribute('aria-checked'), String(next === 'dark'));
            assert.equal(await target.locator('body').getAttribute('data-theme'), next);
            assert.equal(await target.locator('#lang-switch').innerHTML(), flags, 'Theme toggle preserves language flags/forms');
            assert.equal(persistedThemes.at(-1), next, 'Switch sends the selected theme');
        }
    } finally {
        await target.unroute(endpoint);
        if (drawerClosed) await target.locator('#navicon').click();
    }
}
try {
    for (const pathname of ['/', '/about/', '/problem/preview']) {
        await page.goto(new URL(pathname, origin).href);
        await page.waitForLoadState('networkidle');
        assert.equal(await page.locator('.oj-brand img[alt="CSATOJ"]').count(), 1);
        assert.match(await page.locator('.brand-caption').innerText(), /Kho đề thi\s*& bài tập/);
        assert.equal(await page.locator('.nav-about-menu a.nav-about').count(), 1);
        assert.equal(await page.locator('#nav-list > li > a.nav-status').count(), 0);
        assert.equal(await page.locator('.nav-about-menu a.nav-status[href="/status/"]').count(), 1);
        assert.equal(await page.locator('#csat-nav-toggle, #csat-nav-links').count(), 0, 'No ecosystem dropdown in navigation');
        assert.equal(await page.locator('.csat-ecosystem').count(), pathname === '/about/' ? 1 : 0);
        if (pathname === '/about/') {
            assert.equal(await page.locator('.csat-oj-hero .csat-ecosystem__links a').count(), 5);
            assert.ok(await page.locator('.csat-ecosystem__links a').evaluateAll(links => links.every(link =>
                new URL(link.href).origin === 'https://portal.csatoj.vn' && link.querySelector('svg'))));
        }
        assert.ok(await page.locator('#nav-list > li > a').evaluateAll(links =>
            links.length > 0 && links.every(link => link.querySelector('svg'))));
        assert.deepEqual(await page.locator('#lang-switch input[name="language"]').evaluateAll(inputs =>
            inputs.map(input => input.value)), ['vi', 'en'], 'Existing language choices retained');
        if (pathname !== '/problem/preview') assert.equal(await page.locator('h1').count(), 1, 'One primary heading');
        if (pathname !== '/problem/preview') {
            assert.equal(await page.locator('.home-why').count(), 1, 'One shared Learning System');
            assert.equal(await page.locator('.why-branch').count(), 4, 'Keep all four original branches');
            assert.equal(await page.locator('.why-branch li').count(), 12, 'Keep the original detailed content');
            assert.equal(await page.locator('.why-circuit-pulse').count(), 4, 'One decorative pulse per existing circuit');
        }
        if (pathname === '/') {
            assert.equal(await page.locator('#blog-container').count(), 1);
            assert.ok(await page.locator('.csat-oj-hero #blog-container .post').count(), 'Existing feed renders inside hero');
        } else if (pathname === '/about/') {
            assert.equal(await page.locator('.team-profile').count(), 4, 'Four tutors together');
            assert.equal(await page.locator('.home-lesson').count(), 0, 'No lesson timeline');
            assert.ok(await page.locator('.why-parents a[href="https://portal.csatoj.vn/parents"]').count());
            await page.locator('.value-button').nth(2).focus();
            await page.keyboard.press('Escape');
            assert.equal(await page.locator('.value-panel:visible').count(), 0);
            await page.keyboard.press('Enter');
            assert.equal(await page.locator('#value-depth').isVisible(), true);
        }
        const label = pathname === '/' ? 'home' : pathname === '/about/' ? 'about' : 'problem';
        if (label !== 'home') {
            const bodyClass = label === 'about' ? 'csat-about-page' : 'csat-problem-statement';
            assert.ok(await page.locator('body').evaluate((body, name) => body.classList.contains(name), bodyClass));
            await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
            assert.ok(await page.locator('body').evaluate((body, name) => body.classList.contains(name), bodyClass),
                'Page class survives visibility changes');
        }
        for (const width of [375, 768, 1024, 1280, 1440]) {
            await page.setViewportSize({ width, height: 1000 });
            for (const theme of ['light', 'dark']) {
                await page.evaluate(async theme => {
                    const loads = [...document.querySelectorAll('link.theme-css')].filter(link =>
                        link.getAttribute('href') !== link.dataset[theme]).map(link => new Promise((resolve, reject) => {
                        link.addEventListener('load', resolve, { once: true });
                        link.addEventListener('error', reject, { once: true });
                    }));
                    window.siteTheme.apply(theme);
                    await Promise.all(loads);
                    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
                }, theme);
                await page.waitForFunction(theme => getComputedStyle(document.documentElement).colorScheme === theme, theme);
                await page.waitForLoadState('networkidle');
                await page.waitForFunction(theme => [...document.querySelectorAll('link.theme-css')].every(link =>
                    link.getAttribute('href') === link.dataset[theme] && link.sheet && link.sheet.href === link.href), theme);
                assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
                    `${label} has no horizontal overflow at ${width} (${theme})`);
                await assertHeaderLayout(page, width);
                if (label === 'about') {
                    assert.equal(await page.locator('.csat-course:not([data-clone])').count(), 5);
                    assert.ok(await page.locator('.csat-courses-heading h2').evaluate(element =>
                        parseFloat(getComputedStyle(element).fontSize) <= 36), 'Imported About CSS must not enlarge course heading');
                    assert.equal(await page.locator('.csat-parent-core a[href="https://portal.csatoj.vn/parents"]').count(), 1);
                }
                if (label === 'home') {
                    const composition = await page.evaluate(() => {
                        const rect = selector => document.querySelector(selector).getBoundingClientRect().toJSON();
                        return {hero: rect('.csat-oj-hero'), copy: rect('.csat-oj-hero__copy'),
                            feed: rect('#blog-container'), updates: rect('.csat-home-updates'),
                            art: rect('.csat-oj-hero__brand-art'),
                            cards: [...document.querySelectorAll('.csat-home-updates .blog-sidebox')].map(card => card.getBoundingClientRect().toJSON())};
                    });
                    assert.equal(await page.locator('.csat-oj-hero__account').count(), 0);
                    assert.ok(await page.locator('.csat-oj-hero__brand-art img').evaluate(image => image.complete && image.naturalWidth > 0));
                    assert.ok(composition.art.width <= composition.copy.width, 'Hero artwork fits the copy column');
                    if (width >= 1024) {
                        assert.ok(composition.feed.width > composition.copy.width, 'Feed is wider than hero copy');
                        assert.equal(composition.cards.length, 4, 'Preview includes all four community widgets');
                        assert.equal(composition.updates.x, composition.copy.x, 'Community widgets align with left hero copy');
                        assert.ok(composition.updates.y - composition.copy.bottom <= 25, 'Widgets immediately follow hero copy');
                        assert.ok(composition.updates.right < composition.feed.x, 'Widgets stay left of the feed');
                        assert.ok(composition.feed.height >= 1024, 'Feed extends down the desktop layout');
                        assert.ok(composition.cards.every((card, i, cards) => !i || card.y >= cards[i - 1].bottom),
                            'Community widgets stack without overlapping');
                    }
                    assert.equal(await page.locator('.csat-feed-art[aria-hidden="true"] svg').count(), 8);
                    const layout = await page.locator('.blog-feed-header').evaluate(header => {
                        const h = header.getBoundingClientRect();
                        const title = header.querySelector('h2').getBoundingClientRect();
                        const tabs = header.querySelector('.blog-feed-switch').getBoundingClientRect();
                        const post = document.querySelector('.blog-feed-posts .post').getBoundingClientRect();
                        return {h: h.toJSON(), title: title.toJSON(), tabs: tabs.toJSON(), post: post.toJSON()};
                    });
                    assert.ok(layout.title.x >= layout.h.x + 12 && layout.tabs.right <= layout.h.right - 12, 'Header has consistent inset');
                    assert.ok(layout.title.right <= layout.tabs.x + 1 || layout.title.bottom <= layout.tabs.y, 'Title and switch never overlap');
                    assert.ok(Math.abs(layout.title.x - layout.post.x) <= 1, 'Title and post share left gutter');
                    assert.ok(layout.tabs.bottom <= layout.post.y, 'Posts start below header controls');
                }
                if (label === 'problem') {
                    await page.waitForFunction(theme => getComputedStyle(document.querySelector('.csat-site-background')).backgroundColor ===
                        (theme === 'light' ? 'rgb(255, 255, 255)' : 'rgb(33, 30, 27)'), theme);
                    const background = await page.locator('.csat-site-background').evaluate(element => ({
                        image: getComputedStyle(element).backgroundImage,
                        color: getComputedStyle(element).backgroundColor,
                    }));
                    assert.ok(background.image.includes('radial-gradient'), 'Statement has subtle dots');
                    if (theme === 'light') assert.equal(background.color, 'rgb(255, 255, 255)');
                    assert.equal(await page.locator('.csat-blob').count(), 0);
                    assert.equal(await page.locator('.csat-watermark').evaluate(e => getComputedStyle(e).opacity),
                        theme === 'light' ? '0.03' : '0.05');
                    assert.equal(await page.locator('.csat-watermark').isVisible(), true);
                }
                await page.screenshot({ path: path.join(output, `${label}-${width}-${theme}.png`), fullPage: true });
            }
        }
        await testThemeSwitch(page);
        {
            assert.equal(await page.locator('#csat-contact-toggle span').innerText(), label === 'problem' ? 'Nhận gợi ý ngay!' : 'Liên hệ CSAT');
            await page.locator('#csat-contact-toggle').click();
            assert.equal(await page.locator('#csat-contact-panel').isVisible(), true);
            assert.equal(await page.locator('#csat-contact-panel a').count(), 5);
            await page.keyboard.press('Escape');
            assert.equal(await page.locator('#csat-contact-panel').isVisible(), false);
            assert.equal(await page.evaluate(() => document.activeElement.id), 'csat-contact-toggle');
        }

    }
    for (const route of ['/problems/', '/problem/preview/submissions/', '/organization/preview/problems/', '/about/']) {
        await page.goto(new URL(route, origin).href);
        assert.equal(await page.locator('.csat-site-background--problem').count(), Number(route !== '/about/'));
        assert.equal(await page.locator('.csat-blob').count(), route === '/about/' ? 2 : 0);
    }
    // Use the contest renderer and the shipped theme styles without a judge/database.
    await page.addScriptTag({url: new URL('/static/contest-ranking.js', origin).href});
    await page.evaluate(() => {
        const container = document.createElement('div');
        container.id = 'ranking-container';
        document.querySelector('main').prepend(container);
        window.renderRankingTable({
            contest: {format: 'default'}, participations: [],
            problems: ['1', '10', 'A'].map((label, id) => ({label, id, code: 'preview', points: 100, url: '/problem/preview'})),
        });
    });
    for (const theme of ['light', 'dark']) {
        await page.evaluate(value => window.siteTheme.apply(value), theme);
        await page.waitForFunction(value => getComputedStyle(document.documentElement).colorScheme === value, theme);
        const link = page.locator('#ranking-table th.points a').last();
        assert.equal(await link.getAttribute('href'), '/problem/preview');
        const expectedInk = theme === 'light' ? 'rgb(25, 25, 23)' : 'rgb(244, 241, 233)';
        for (const state of ['normal', 'focus', 'hover']) {
            if (state === 'focus') await link.focus();
            if (state === 'hover') await link.hover();
            assert.equal(await link.evaluate(el => getComputedStyle(el).color), expectedInk);
            assert.equal(await link.evaluate(el => getComputedStyle(el).fontSize), '14px');
            assert.equal(await link.locator('.point-denominator').evaluate(el => getComputedStyle(el).fontSize), '12px');
        }
        await link.blur();
        await page.mouse.move(0, 0);
    }
    const mobile = await browser.newPage({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true });
    mobile.on('pageerror', error => errors.push(error.message));
    await mobile.goto(new URL('/', origin).href);
    await mobile.waitForLoadState('networkidle');
    await mobile.evaluate(() => window.dispatchEvent(new Event('resize')));
    assert.equal(await mobile.locator('meta[name="viewport"]').getAttribute('content'), 'width=device-width, initial-scale=1');
    assert.equal(await mobile.locator('.oj-brand').isVisible(), true, 'OJ logo remains visible on mobile');
    assert.equal(await mobile.locator('#nav-list').isVisible(), false);
    await assertHeaderLayout(mobile, 375);
    await testThemeSwitch(mobile);
    await mobile.locator('#navicon').click();
    assert.equal(await mobile.locator('#navicon').getAttribute('aria-expanded'), 'true');
    assert.equal(await mobile.locator('#lang-switch').isVisible(), true, 'Language flags are available in the drawer');
    for (const menu of await mobile.locator('#nav-list > .nav-dropdown').all()) {
        const link = menu.locator('> a');
        assert.equal(await menu.locator('> ul').isVisible(), true);
        assert.equal(await link.getAttribute('aria-expanded'), 'true');
        await link.focus();
        await mobile.keyboard.press('ArrowDown');
        assert.equal(await menu.locator('> ul > li > a').first().evaluate(element => element === document.activeElement), true);
    }
    await mobile.keyboard.press('Escape');
    assert.equal(await mobile.locator('#nav-list').isVisible(), false);
    assert.equal(await mobile.evaluate(() => document.activeElement.id), 'navicon');
    await mobile.setViewportSize({ width: 320, height: 568 });
    await assertHeaderLayout(mobile, 320);
    await mobile.locator('#csat-contact-toggle').click();
    const contactBox = await mobile.locator('#csat-contact-panel').boundingBox();
    assert.ok(contactBox && contactBox.x >= 0 && contactBox.x + contactBox.width <= 320, 'Contact fits narrow screen');
    await mobile.keyboard.press('Escape');
    await mobile.setViewportSize({ width: 812, height: 375 });
    await mobile.locator('#navicon').click();
    const drawerBox = await mobile.locator('#nav-list').boundingBox();
    assert.ok(drawerBox && drawerBox.y + drawerBox.height <= 375, 'Landscape menu stays in viewport');
    await mobile.locator('#nav-list #user-links a').last().scrollIntoViewIfNeeded();
    const accountBox = await mobile.locator('#nav-list #user-links a').last().boundingBox();
    assert.ok(accountBox && accountBox.y + accountBox.height <= 375, 'Account controls are reachable in landscape');
    await mobile.locator('#nav-list #user-links a').last().focus();
    await mobile.keyboard.press('Escape');
    await mobile.close();
    await page.goto(new URL('/', origin).href);
    await page.locator('.blog-feed-switch a').nth(1).click();
    await page.waitForURL('**/?show_all_blogs=true');
    assert.equal(await page.locator('.blog-feed-switch [aria-current=page]').innerText(), 'Blogs');
    await page.locator('.blog-feed-switch a').first().click();
    await page.waitForURL('**/?show_all_blogs=false');
    assert.equal(await page.locator('.blog-feed-switch [aria-current=page]').innerText(), 'Newsfeed');
    await page.goto(new URL('/roadmap/', origin).href);
    assert.equal(await page.locator('.csat-contact').count(), 1, 'Contact widget on Road map');
    const noJs = await browser.newPage({ javaScriptEnabled: false, viewport: { width: 375, height: 812 } });
    await noJs.goto(new URL('/about/', origin).href);
    assert.equal(await noJs.locator('.value-panel:visible').count(), 4, 'All four reasons readable without JavaScript');
    assert.equal(await noJs.locator('.value-tabs').isVisible(), false);
    assert.equal(await noJs.locator('.csat-ecosystem__links a:visible').count(), 5, 'Ecosystem needs no script');
    for (const pathname of ['/about/', '/khoa-hoc/']) {
        await noJs.goto(new URL(pathname, origin).href);
        assert.equal(await noJs.locator('.csat-course').count(), 5, 'All five courses available without JavaScript');
        assert.ok(await noJs.locator('.csat-course-cta').evaluateAll(links => links.length === 5 && links.every(link => {
            const url = new URL(link.href);
            return url.origin === 'https://portal.csatoj.vn' && url.pathname === '/dang-ky-hoc' &&
                ['A', 'B', 'C', 'E', 'K'].includes(url.searchParams.get('course')) && url.hash === '#thong-tin';
        })), 'Registration stays on Portal with course selection');
    }
    await noJs.close();
    for (const width of [375, 768, 1024, 1280, 1440]) {
        await page.setViewportSize({width, height: 1000});
        await page.goto(new URL('/khoa-hoc/', origin).href);
        assert.equal(await page.locator('.csat-course').count(), 5, 'Course directory has five original cards');
        assert.equal(await page.locator('[data-clone]').count(), 0, 'Grid has no carousel copies');
        const columns = await page.locator('.csat-course-track > *').evaluateAll(items =>
            items.filter(item => item.offsetTop === items[0].offsetTop).length);
        assert.equal(columns, width > 1100 ? 3 : width > 700 ? 2 : 1, `${width}px course grid`);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Course grid fits screen');
        await page.locator('.csat-course-poster').first().click();
        assert.ok(await page.locator('.csat-course-lightbox').isVisible());
        await page.keyboard.press('Escape');
        assert.ok(await page.locator('.csat-course-poster').first().evaluate(node => node === document.activeElement));
    }
    await page.goto(new URL('/about/', origin).href);
    await page.setViewportSize({width: 1440, height: 1000});
    await page.emulateMedia({reducedMotion: 'no-preference'});
    await page.mouse.move(0, 0);
    const layout = () => page.locator('.why-root, .why-branch').evaluateAll(items => items.map(item => {
        return [item.offsetLeft, item.offsetTop, item.offsetWidth, item.offsetHeight];
    }));
    const originalLayout = await layout();
    await page.locator('.why-practice').hover();
    await page.waitForFunction(() => getComputedStyle(document.querySelector('.why-practice')).translate === '0px -5px');
    assert.deepEqual(await layout(), originalLayout, 'Hover does not reflow the circuit layout');
    assert.equal(await page.locator('.why-wire-practice:not(.why-circuit-pulse)').evaluate(item =>
        getComputedStyle(item).strokeWidth), '3px', 'Hover lights the corresponding existing circuit');
    assert.equal(await page.locator('.why-wire-community:not(.why-circuit-pulse)').evaluate(item =>
        getComputedStyle(item).strokeWidth), '2px', 'Other branches remain unchanged');
    await page.locator('.why-root').scrollIntoViewIfNeeded();
    await page.waitForFunction(() => document.querySelector('.why-root').hasAttribute('data-binary-running'));
    assert.deepEqual(await page.locator('.why-binary-track').evaluateAll(items => items.map(item =>
        getComputedStyle(item).animationDirection)), ['normal', 'reverse']);
    const binaryTransform = await page.locator('.why-binary-track').first().evaluate(item => getComputedStyle(item).transform);
    await page.waitForTimeout(100);
    assert.notEqual(await page.locator('.why-binary-track').first().evaluate(item => getComputedStyle(item).transform), binaryTransform);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForFunction(() => !document.querySelector('.why-root').hasAttribute('data-binary-running'));
    assert.equal(await page.locator('.why-binary-track').first().evaluate(item => getComputedStyle(item).animationPlayState), 'paused');
    await page.locator('.why-root').scrollIntoViewIfNeeded();
    await page.waitForFunction(() => document.querySelector('.why-root').hasAttribute('data-binary-running'));
    await page.evaluate(() => {
        Object.defineProperty(document, 'hidden', {configurable: true, value: true});
        document.dispatchEvent(new Event('visibilitychange'));
    });
    assert.equal(await page.locator('.why-binary-track').first().evaluate(item => getComputedStyle(item).animationPlayState), 'paused');
    await page.evaluate(() => {
        delete document.hidden;
        document.dispatchEvent(new Event('visibilitychange'));
    });
    await page.mouse.move(0, 0);
    await page.locator('.why-parent-link').focus();
    await page.waitForFunction(() => getComputedStyle(document.querySelector('.why-parents')).translate === '0px -5px');
    await page.emulateMedia({reducedMotion: 'reduce'});
    assert.equal(await page.locator('.why-binary-track').first().evaluate(item => getComputedStyle(item).animationName), 'none');
    assert.equal(await page.locator('.why-parents').evaluate(item => getComputedStyle(item).translate), 'none');
    assert.equal(await page.locator('.why-wire-parents.why-circuit-pulse').evaluate(item =>
        getComputedStyle(item).animationName), 'none', 'Reduced motion disables pulses');
    assert.deepEqual(errors, [], 'No browser runtime errors');
    assert.deepEqual(failedAssets, [], 'All static assets load');
    console.log('PASS: home/blog, about, statement dots, 5 widths × 2 themes, menus, theme switch, flags, mobile drawer, ecosystem, course links and heading, parents CTA, feed, contact, keyboard and static assets.');
} finally {
    await browser.close();
}
