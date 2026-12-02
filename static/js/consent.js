(() => {
    const modal = document.getElementById('consent-modal');
    if (!modal) return;
    const agree = document.getElementById('consent-agree');
    const submit = document.getElementById('consent-submit');
    if (agree && submit) {
        const update = () => { submit.disabled = !agree.checked; };
        agree.addEventListener('change', update);
        update();
    }
    const title = document.getElementById('terms-title');
    title.focus();
    const focusable = () => Array.from(modal.querySelectorAll('a[href], button:not([disabled]), input:not([type="hidden"]), [tabindex="0"]'));
    modal.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') { event.preventDefault(); return; }
        if (event.key !== 'Tab') return;
        const items = focusable();
        const first = items[0];
        const last = items[items.length - 1];
        if (!items.includes(document.activeElement)) {
            event.preventDefault();
            (event.shiftKey ? last : first).focus();
        } else if (event.shiftKey && document.activeElement === first) {
            event.preventDefault(); last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault(); first.focus();
        }
    });
    document.addEventListener('focusin', (event) => {
        if (!modal.contains(event.target)) title.focus();
    });
})();
