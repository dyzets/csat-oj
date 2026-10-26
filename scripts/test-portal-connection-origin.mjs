/* Browser transport regression. Django tests separately enforce CSRF and render the issued code. */
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE
    ? pathToFileURL(path.resolve(process.env.PLAYWRIGHT_MODULE)).href : 'playwright');
const source = await readFile('csat_portal_access/views.py', 'utf8');
const policy = source.match(/response\['Referrer-Policy'\] = '([^']+)'/)?.[1];
assert.equal(policy, 'same-origin');
const requests = [];
const destination = http.createServer((request, response) => {
    requests.push({ target: 'external', referer: request.headers.referer });
    response.end('External destination');
});
const server = http.createServer((request, response) => {
    if (request.method === 'POST') {
        requests.push({ target: request.url, origin: request.headers.origin });
        request.resume();
        response.end('Form received');
        return;
    }
    response.writeHead(200, {
        'Content-Type': 'text/html; charset=utf-8',
        'Cache-Control': 'private, no-store',
        'Referrer-Policy': request.url === '/legacy' ? 'no-referrer' : policy,
        'Content-Security-Policy': "default-src 'none'; form-action 'self'; frame-ancestors 'none'",
    });
    response.end(`<form method="post"><button type="submit">Submit fixture</button></form>
        <a href="http://127.0.0.1:${destination.address().port}/">External destination</a>`);
});
let browser;
try {
    await new Promise(resolve => destination.listen(0, '127.0.0.1', resolve));
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    const base = `http://127.0.0.1:${server.address().port}`;
    const channel = process.env.BROWSER_CHANNEL || 'msedge';
    browser = await chromium.launch(channel === 'chromium' ? {} : { channel });
    const page = await browser.newPage();
    for (const route of ['/legacy', '/fixed']) {
        await page.goto(base + route);
        await Promise.all([
            page.waitForResponse(response => response.request().method() === 'POST'),
            page.getByRole('button', { name: 'Submit fixture' }).click(),
        ]);
    }
    assert.equal(requests.find(request => request.target === '/legacy').origin, 'null');
    assert.equal(requests.find(request => request.target === '/fixed').origin, base);
    await page.goto(base + '/fixed');
    await Promise.all([
        page.waitForURL(`http://127.0.0.1:${destination.address().port}/`),
        page.getByRole('link', { name: 'External destination' }).click(),
    ]);
    assert.equal(requests.find(request => request.target === 'external').referer, undefined);
    console.log('Connection forms: legacy null Origin reproduced; fixed Origin valid; external referrer withheld.');
} finally {
    await browser?.close();
    await Promise.all([server, destination].map(listener => new Promise(resolve => listener.close(resolve))));
}
