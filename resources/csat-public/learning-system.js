/* Decorative pulses follow the existing circuit paths; source markup stays intact. */
(function () {
    'use strict';
    document.querySelectorAll('.csat-public .why-wires svg').forEach(function (svg) {
        if (svg.dataset.circuitReady) return;
        svg.dataset.circuitReady = 'true';
        ['practice', 'community', 'mentors', 'parents'].forEach(function (branch) {
            var wire = svg.querySelector('.why-wire-' + branch);
            if (!wire) return;
            var pulse = wire.cloneNode(false);
            pulse.classList.add('why-circuit-pulse');
            pulse.setAttribute('pathLength', '100');
            svg.append(pulse);
        });
    });

    // Only two transform animations per visible panel. No timers or per-frame JS.
    var roots = Array.from(document.querySelectorAll('.csat-public .why-root'));
    var visible = new Set();
    var reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    function syncMotion() {
        roots.forEach(function (root) {
            root.toggleAttribute('data-binary-running', visible.has(root) && !document.hidden && !reduced.matches);
        });
    }
    roots.forEach(function (root) {
        var body = root.querySelector('.why-root-body');
        if (!body || body.querySelector('.why-binary')) return;
        ['left', 'right'].forEach(function (side, index) {
            var layer = document.createElement('span');
            layer.className = 'why-binary why-binary--' + side;
            layer.setAttribute('aria-hidden', 'true');
            var track = document.createElement('span');
            track.className = 'why-binary-track';
            var block = document.createElement('span');
            block.textContent = Array.from({length: 24}, function (_, row) {
                return (row + index) % 3 === 0 ? '01' : (row + index) % 3 === 1 ? '10' : '11';
            }).join('\n') + '\n';
            track.append(block, block.cloneNode(true));
            layer.append(track);
            body.append(layer);
        });
    });
    if (roots.length && 'IntersectionObserver' in window) {
        var observer = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) visible.add(entry.target);
                else visible.delete(entry.target);
            });
            syncMotion();
        });
        roots.forEach(function (root) { observer.observe(root); });
        document.addEventListener('visibilitychange', syncMotion);
        reduced.addEventListener('change', syncMotion);
        window.addEventListener('pagehide', function () {
            roots.forEach(function (root) { root.removeAttribute('data-binary-running'); });
        });
        window.addEventListener('pageshow', syncMotion);
    }
}());
