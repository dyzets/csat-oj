(() => {
    const dock = document.querySelector('.csat-contact');
    const button = document.getElementById('csat-contact-toggle');
    const panel = document.getElementById('csat-contact-panel');
    if (!dock || !button || !panel) return;
    button.hidden = false;
    const setOpen = (open, restoreFocus = false) => {
        panel.hidden = !open;
        button.setAttribute('aria-expanded', String(open));
        if (open) panel.querySelector('a').focus();
        else if (restoreFocus) button.focus();
    };
    button.addEventListener('click', () => setOpen(panel.hidden));
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && !panel.hidden) {
            event.preventDefault();
            setOpen(false, true);
        }
    });
    document.addEventListener('click', event => {
        if (!panel.hidden && !dock.contains(event.target)) setOpen(false);
    });
    dock.addEventListener('focusout', () => {
        requestAnimationFrame(() => {
            if (!dock.contains(document.activeElement)) setOpen(false);
        });
    });
})();
