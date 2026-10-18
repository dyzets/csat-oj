/* Framework-free enhancements for the checked-in Portal presentation. */
(() => {
    const root = document.querySelector('.csat-public');
    if (!root) return;
    const buttons = [...root.querySelectorAll('.value-button')];
    let suppressed = false;
    function chooseValue(button) {
        buttons.forEach(item => {
            const active = item === button;
            item.classList.toggle('is-active', active);
            item.setAttribute('aria-expanded', String(active));
            document.getElementById(item.getAttribute('aria-controls')).hidden = !active;
        });
    }
    buttons.forEach(button => {
        button.addEventListener('click', () => {
            chooseValue(button.getAttribute('aria-expanded') === 'true' ? null : button);
            suppressed = true;
        });
        button.addEventListener('pointerenter', event => {
            if (event.pointerType === 'mouse' && !suppressed) chooseValue(button);
        });
        button.addEventListener('pointerleave', () => { suppressed = false; });
        button.addEventListener('focus', () => { if (button.matches(':focus-visible')) chooseValue(button); });
    });
    root.addEventListener('keydown', event => {
        if (event.key === 'Escape' && event.target.closest('.values-interaction')) {
            chooseValue(null);
            suppressed = true;
        }
    });
    root.querySelectorAll('.public-reveal').forEach(item => item.classList.add('is-revealed'));
})();

