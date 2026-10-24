(function () {
    'use strict';
    document.querySelectorAll('[data-course-carousel], [data-course-gallery]').forEach(function (root) {
        if (root.dataset.ready) return;
        root.dataset.ready = 'true';
        var track = root.querySelector('.csat-course-track');
        var cards = Array.from(track.children), count = cards.length, copies = [];
        var position = root.querySelector('.csat-course-position');
        var timer, moving = false, width = 0;
        function clone(card) {
            var copy = card.cloneNode(true);
            copy.setAttribute('aria-hidden', 'true');
            copy.setAttribute('inert', '');
            copy.dataset.clone = 'true';
            copy.querySelectorAll('[id]').forEach(function (node) { node.removeAttribute('id'); });
            copies.push(copy);
            return copy;
        }
        var lightbox = root.querySelector('.csat-course-lightbox');
        if (lightbox && lightbox.showModal) {
            var posterCourse;
            root.addEventListener('click', function (event) {
                var trigger = event.target.closest('.csat-course-poster');
                if (!trigger || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
                event.preventDefault();
                var poster = lightbox.querySelector('img');
                posterCourse = trigger.closest('.csat-course').dataset.course;
                poster.src = trigger.href;
                poster.alt = trigger.querySelector('img').alt;
                lightbox.showModal();
            });
            lightbox.addEventListener('click', function (event) {
                if (event.target === lightbox) lightbox.close();
            });
            lightbox.addEventListener('close', function () {
                // Loop normalization can swap the accessible copy while the dialog
                // is open. Return focus to the current representative of that course.
                var card = Array.from(track.children).find(function (item) {
                    return item.dataset.course === posterCourse && !item.inert;
                });
                if (card) card.querySelector('.csat-course-poster').focus({preventScroll: true});
            });
        }
        // The course directory uses the same cards/lightbox without loop copies,
        // scrolling handlers, timers or resize observers.
        if (!root.hasAttribute('data-course-carousel')) return;
        var before = document.createDocumentFragment(), after = document.createDocumentFragment();
        cards.forEach(function (card) { before.append(clone(card)); after.append(clone(card)); });
        track.prepend(before); track.append(after);
        root.querySelector('.csat-course-controls').hidden = false;
        function step() { return cards[1].offsetLeft - cards[0].offsetLeft; }
        function padding() { return parseFloat(getComputedStyle(track).paddingLeft); }
        function logicalIndex() {
            var distance = step();
            // Theme stylesheet swaps can temporarily stack the cards (distance = 0).
            return distance > 0 ? Math.round((track.scrollLeft - cards[0].offsetLeft + padding()) / distance) : null;
        }
        function moveFocus(from, to, preserveDetails) {
            if (!from || !to || !from.contains(document.activeElement)) return;
            var selector = 'a, button, summary, input, select, textarea';
            var index = Array.from(from.querySelectorAll(selector)).indexOf(document.activeElement);
            if (preserveDetails) {
                var details = to.querySelectorAll('details');
                from.querySelectorAll('details').forEach(function (item, i) {
                    if (details[i]) details[i].open = item.open;
                });
            }
            var target = to.querySelectorAll(selector)[Math.max(0, index)];
            if (target) {
                to.inert = false; to.removeAttribute('aria-hidden');
                target.focus({preventScroll: true});
            }
        }
        // Only one representative of each course can be focused. A visible loop copy
        // must remain usable; making every copy inert leaves blank actions at the seam.
        function accessibleCopies() {
            var center = track.scrollLeft + track.clientWidth / 2;
            cards.forEach(function (card) {
                var group = [card].concat(copies.filter(function (copy) { return copy.dataset.course === card.dataset.course; }));
                var active = group.find(function (item) { return item.contains(document.activeElement); });
                if (!active) active = group.reduce(function (best, item) {
                    return Math.abs(item.offsetLeft + item.offsetWidth / 2 - center) <
                        Math.abs(best.offsetLeft + best.offsetWidth / 2 - center) ? item : best;
                });
                group.forEach(function (item) {
                    item.inert = item !== active;
                    if (item === active) item.removeAttribute('aria-hidden');
                    else item.setAttribute('aria-hidden', 'true');
                });
            });
        }
        function normalize() {
            var index = logicalIndex();
            if (index === null) { width = 0; moving = false; return; }
            var normalized = ((index % count) + count) % count;
            if (index !== normalized) {
                var focusedCard = document.activeElement.closest('.csat-course');
                if (focusedCard && track.contains(focusedCard)) {
                    var equivalent = Array.from(track.children).find(function (item) {
                        return item.dataset.course === focusedCard.dataset.course &&
                            Math.abs(item.offsetLeft - focusedCard.offsetLeft - (normalized - index) * step()) < 2;
                    });
                    moveFocus(focusedCard, equivalent, true);
                }
                track.scrollTo({left: track.scrollLeft + (normalized - index) * step(), behavior: 'instant'});
            }
            accessibleCopies();
            position.textContent = 'Lớp ' + cards[normalized].dataset.course + ' · ' + (normalized + 1) + ' / ' + count;
            moving = false;
        }
        function shift(direction) {
            if (moving) return;
            var index = logicalIndex();
            if (index === null) return;
            moving = true;
            track.scrollTo({left: cards[0].offsetLeft - padding() + (index + direction) * step(),
                behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});
            clearTimeout(timer); timer = setTimeout(normalize, 500);
        }
        root.querySelector('[data-course-prev]').addEventListener('click', function () { shift(-1); });
        root.querySelector('[data-course-next]').addEventListener('click', function () { shift(1); });
        track.addEventListener('scroll', function () { accessibleCopies(); clearTimeout(timer); timer = setTimeout(normalize, 160); }, {passive: true});
        track.addEventListener('focusout', function () { clearTimeout(timer); timer = setTimeout(normalize, 160); });
        track.addEventListener('keydown', function (event) {
            if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
                event.preventDefault();
                if (moving) return;
                var direction = event.key === 'ArrowRight' ? 1 : -1;
                var focusedCard = event.target.closest('.csat-course');
                // Move keyboard focus with the viewport. Keeping focus on the old
                // summary lets native scroll snapping pull the carousel back.
                if (focusedCard) moveFocus(focusedCard,
                    direction > 0 ? focusedCard.nextElementSibling : focusedCard.previousElementSibling, false);
                shift(direction);
            }
        });
        function align() {
            if (!track.clientWidth || step() <= 0) { width = 0; return; }
            if (width === track.clientWidth) return;
            width = track.clientWidth;
            track.scrollTo({left: cards[0].offsetLeft - padding(), behavior: 'instant'}); normalize();
        }
        if (window.ResizeObserver) new ResizeObserver(align).observe(track);
        else window.addEventListener('resize', align);
        align();
    });
})();
