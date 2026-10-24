/* Browser preference is scoped to the current account; the existing endpoint persists it. */
(function () {
    'use strict';
    var script = document.getElementById('csat-theme-bootstrap');
    var key = 'csat:theme:v1:' + script.dataset.account;
    var media = window.matchMedia('(prefers-color-scheme: dark)');
    var preference = script.dataset.preference || 'auto';
    var saving = false, retry = null, currentRevision = 0;
    var accountChanged = false;
    var client;
    try {
        client = localStorage.getItem('csat:theme:client');
        if (!client) {
            client = crypto.randomUUID();
            localStorage.setItem('csat:theme:client', client);
        }
    } catch (error) { client = null; }
    function valid(value) { return ['light', 'dark', 'auto'].indexOf(value) !== -1; }
    function stored() {
        try {
            var value = localStorage.getItem(key);
            if (valid(value)) return value; // Upgrade the initial browser preference format.
            var record = JSON.parse(value);
            if (record && valid(record.value)) {
                currentRevision = record.revision || 0;
                return record.value;
            }
            return null;
        }
        catch (error) { return null; }
    }
    function remember(value) {
        stored();
        currentRevision = Math.max(Date.now() * 1000, currentRevision + 1);
        try { localStorage.setItem(key, JSON.stringify({value: value, revision: currentRevision})); }
        catch (error) { /* The existing cookie/profile endpoint remains available. */ }
    }
    function resolved() { return preference === 'auto' ? (media.matches ? 'dark' : 'light') : preference; }
    function apply(value) {
        if (valid(value)) preference = value;
        var theme = resolved();
        document.documentElement.dataset.theme = theme;
        document.documentElement.style.colorScheme = theme;
        if (document.body) document.body.dataset.theme = theme;
        document.querySelectorAll('link.theme-css').forEach(function (link) {
            var href = link.getAttribute('data-' + theme);
            if (href && link.getAttribute('href') !== href) link.setAttribute('href', href);
        });
        var toggle = document.getElementById('theme-toggle');
        if (toggle) toggle.setAttribute('aria-checked', String(theme === 'dark'));
        var select = document.querySelector('select[name="site_theme"]');
        if (select) select.value = preference;
    }
    async function persist() {
        var form = document.getElementById('set_theme');
        if (saving || !form || accountChanged) return;
        saving = true;
        async function saveLatest() {
            var sent;
            do {
                sent = stored() || preference;
                var data = new URLSearchParams(new FormData(form));
                data.set('theme', sent);
                data.set('theme_account', script.dataset.account);
                if (client && currentRevision) {
                    data.set('theme_client', client);
                    data.set('theme_revision', String(currentRevision));
                }
                var response = await fetch(form.action, {
                    method: 'POST', body: data, credentials: 'same-origin', keepalive: true,
                    headers: {'X-Requested-With': 'XMLHttpRequest'}, cache: 'no-store'
                });
                if (response.status === 403) { accountChanged = true; return; }
                if (!response.ok) throw new Error('Theme persistence failed');
            } while (sent !== (stored() || preference));
        }
        try {
            if (navigator.locks) await navigator.locks.request(key, saveLatest);
            else await saveLatest();
        } catch (error) {
            clearTimeout(retry);
            retry = setTimeout(persist, 5000);
        } finally { saving = false; }
    }
    apply(stored() || preference);
    window.siteTheme = {get: resolved, apply: apply};
    document.addEventListener('DOMContentLoaded', function () {
        apply(preference);
        var toggle = document.getElementById('theme-toggle');
        if (toggle) toggle.addEventListener('click', function () {
            var next = resolved() === 'dark' ? 'light' : 'dark';
            remember(next);
            apply(next);
            persist();
        });
        // Theme changes use the same endpoint, independent of unrelated profile validation.
        var select = document.querySelector('select[name="site_theme"]');
        if (select) select.addEventListener('change', function () {
            if (valid(select.value)) { remember(select.value); apply(select.value); persist(); }
        });
        if (stored()) persist();
    });
    window.addEventListener('storage', function (event) {
        if (event.key === key && stored()) { apply(stored()); persist(); }
    });
    window.addEventListener('pageshow', function () { apply(stored() || preference); });
    window.addEventListener('online', persist);
    if (media.addEventListener) media.addEventListener('change', function () { apply(preference); });
})();
