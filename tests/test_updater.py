import hashlib
import io
import json

import pytest

from cineteca.updater import ALLOWED_PREFIX, Manifest, UpdateError, Updater

PAYLOAD = b"installer finto" * 1000
SHA = hashlib.sha256(PAYLOAD).hexdigest()


def manifest_dict(build=10, sha=SHA, url=None):
    return {
        "version": "0.1.0",
        "build": build,
        "url": url or ALLOWED_PREFIX + "latest/Cineteca-Setup.exe",
        "sha256": sha,
        "size": len(PAYLOAD),
        "notes": "prova",
    }


class FakeResponse(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def make(tmp_path, build_in_use=5, data=None, payload=PAYLOAD, **kw):
    launched = []
    quit_called = []
    data = data if data is not None else manifest_dict()
    updater = Updater(
        current_build=build_in_use,
        fetch=lambda url: json.dumps(data).encode(),
        download_dir=tmp_path / "agg",
        launcher=lambda path: launched.append(path),
        on_quit=lambda: quit_called.append(True),
        opener=lambda url, timeout=0: FakeResponse(payload),
        **kw,
    )
    return updater, launched, quit_called


def test_manifest_rifiuta_url_estraneo():
    with pytest.raises(UpdateError):
        Manifest.parse(manifest_dict(url="https://example.com/virus.exe"))


def test_manifest_rifiuta_sha_non_valido():
    with pytest.raises(UpdateError):
        Manifest.parse(manifest_dict(sha="abc"))


def test_gia_aggiornata(tmp_path):
    updater, launched, _ = make(tmp_path, build_in_use=10)
    assert updater.check() is None
    assert updater.status.stato == "aggiornato"
    updater.check_and_install()
    assert launched == []


def test_build_di_sviluppo_non_si_aggiorna(tmp_path):
    updater, launched, _ = make(tmp_path, build_in_use=0)
    updater.check_and_install()
    assert updater.status.stato == "sviluppo"
    assert launched == []


def test_aggiornamento_completo(tmp_path):
    updater, launched, quit_called = make(tmp_path)
    updater.check_and_install()
    assert len(launched) == 1
    assert launched[0].read_bytes() == PAYLOAD
    assert quit_called == [True]
    assert updater.status.stato == "installazione"
    assert updater.status.avanzamento == 100


def test_impronta_sbagliata_non_installa(tmp_path):
    updater, launched, quit_called = make(tmp_path, payload=b"rovinato")
    updater.check_and_install()
    assert launched == [] and quit_called == []
    assert updater.status.stato == "errore"
    assert not list((tmp_path / "agg").glob("*.exe"))


def test_occupata_rimanda(tmp_path):
    updater, launched, _ = make(tmp_path, is_busy=lambda: True)
    updater.check_and_install()
    assert launched == []
    assert updater.status.stato == "disponibile"


def test_automatici_spenti_ma_manuale_si(tmp_path):
    updater, launched, _ = make(tmp_path, auto_enabled=lambda: False)
    updater.check_and_install()
    assert launched == []
    updater.check_and_install(manual=True)
    assert len(launched) == 1


def test_rete_assente(tmp_path):
    def boom(url):
        raise OSError("niente rete")

    updater = Updater(current_build=5, fetch=boom, download_dir=tmp_path)
    assert updater.check() is None
    assert updater.status.stato == "errore"
    assert updater.status.messaggio.startswith("Non riesco a controllare gli aggiornamenti")


def test_motivi_degli_errori():
    import ssl
    import urllib.error

    from cineteca.updater import describe_error, ssl_context

    cert = urllib.error.URLError(ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"))
    assert describe_error(cert) == "certificato di sicurezza non verificato"
    assert "tempo scaduto" in describe_error(urllib.error.URLError(TimeoutError("timed out")))
    assert isinstance(ssl_context(), ssl.SSLContext)
