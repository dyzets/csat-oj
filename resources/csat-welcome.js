(() => {
    const popup = document.querySelector('dialog.csat-welcome');
    if (!popup || !popup.showModal) return;
    const show = () => {
        popup.showModal();
        popup.querySelector('.csat-welcome-done').focus();
    };
    popup.addEventListener('click', event => {
        if (event.target !== popup) return;
        const rect = popup.getBoundingClientRect();
        if (event.clientX < rect.left || event.clientX > rect.right ||
            event.clientY < rect.top || event.clientY > rect.bottom) popup.close();
    });
    // Only the local fixture supplies this attribute; production always claims server-side.
    if (popup.hasAttribute('data-welcome-preview')) { show(); return; }
    const csrf = document.querySelector('#set_theme [name=csrfmiddlewaretoken]');
    if (!csrf) return;
    fetch(popup.dataset.welcomeEndpoint, {
        method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: {'X-CSRFToken': csrf.value, 'Accept': 'application/json'}
    }).then(response => response.ok ? response.json() : null)
        .then(data => { if (data && data.show) show(); })
        .catch(() => { /* No polling or repeated interruption when unavailable. */ });
})();
