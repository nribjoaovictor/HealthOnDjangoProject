(() => {
    const modal = document.getElementById('scanner-modal');
    if (!modal) return;
    let reader = null, starting = null, closing = null, busy = false;
    const message = document.getElementById('scanner-message');
    const stop = async () => {
        if (closing) return closing;
        closing = (async () => {
            if (starting) { try { await starting; } catch (_) {} }
            if (reader) {
                try { if (reader.isScanning) await reader.stop(); reader.clear(); } catch (_) {}
                reader = null;
            }
        })();
        await closing; closing = null;
    };
    modal.addEventListener('close', () => { stop(); document.getElementById('scan-open').focus(); });
    document.getElementById('scan-close').onclick = () => modal.close();
    window.addEventListener('pagehide', () => { stop(); });
    document.getElementById('scan-open').onclick = async () => {
        if (reader || starting || closing) return;
        busy = false; modal.showModal();
        message.textContent = 'Autorize o uso da câmera para iniciar a leitura.';
        try {
            reader = new Html5Qrcode('qr-camera', {formatsToSupport:[Html5QrcodeSupportedFormats.QR_CODE]});
            starting = reader.start({facingMode:'environment'}, {fps:10,qrbox:{width:220,height:220}}, async decoded => {
                if (busy || !modal.open) return;
                busy = true;
                document.getElementById('lookup-code').value = decoded.trim();
                await stop(); modal.close(); document.getElementById('qr-lookup-form').requestSubmit();
            }, () => {});
            await starting; starting = null;
            if (!modal.open) await stop(); else message.textContent = 'Aponte a câmera para o QR Code da prescrição.';
        } catch (_) {
            starting = null; await stop();
            message.textContent = 'Câmera indisponível ou permissão negada. Utilize o código manual.';
        }
    };
})();
