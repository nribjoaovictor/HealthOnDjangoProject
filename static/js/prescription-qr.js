(() => {
    const modal = document.getElementById('prescription-qr-modal');
    if (!modal) return;
    let origin, generation = 0;
    const image = document.getElementById('prescription-qr-image');
    const info = document.getElementById('qr-info');
    document.getElementById('qr-close').onclick = () => modal.close();
    modal.addEventListener('close', () => { generation++; image.removeAttribute('src'); if (origin) origin.focus(); });
    document.querySelectorAll('[data-qr-url]').forEach(button => button.addEventListener('click', async () => {
        origin = button; const attempt = ++generation;
        document.getElementById('qr-error').textContent = 'Carregando…';
        document.getElementById('qr-code').textContent = ''; info.replaceChildren();
        modal.showModal();
        try {
            const response = await fetch(button.dataset.qrUrl, {credentials:'same-origin',cache:'no-store'});
            if (!response.ok || response.redirected) throw Error();
            const data = await response.json();
            if (attempt !== generation) return;
            for (const [label,value] of [['Identificador',data.identifier],['Médico responsável',data.doctor],['Emissão',data.issued],['Validade',data.expires],['Status',data.status]]) {
                const dt = document.createElement('dt'), dd = document.createElement('dd');
                dt.textContent = label; dd.textContent = value; info.append(dt,dd);
            }
            document.getElementById('qr-code').textContent = data.code;
            image.src = button.dataset.qrImage;
            document.getElementById('qr-error').textContent = '';
        } catch (_) { if (attempt === generation) document.getElementById('qr-error').textContent = 'Não foi possível exibir o QR Code. Entre novamente e tente outra vez.'; }
    }));
})();
