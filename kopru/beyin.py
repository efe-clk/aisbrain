"""AvenoxBeyin CLI sarmalayıcısı.

Köprü AvenoxBeyin'in koduna dokunmaz; yalnız kasadaki `beyin.py` komutlarını
çalıştırır ve JSON çıktısını okur. Böylece AvenoxBeyin güncellense de köprü
aynı kalır. Komutlar değişirse gece güncellemesinden sonraki sözleşme testi
bunu yakalar ve güncelleme geri alınır.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import subprocess
import threading
import uuid
from pathlib import Path

KASA = Path(os.environ.get("AISBRAIN_KASA", "/kasa"))
DURUM = Path(os.environ.get("AISBRAIN_DURUM", "/durum"))
ZAMAN_ASIMI = int(os.environ.get("AISBRAIN_KOMUT_ZAMAN_ASIMI", "180"))

# Güncelleyici bu dosyayı özel (exclusive) kilitler; köprü her komutta paylaşımlı
# kilit alır. Böylece güncelleme sırasında hiçbir komut yarım kasaya dokunmaz.
GUNCELLEME_KILIDI = DURUM / "aisbrain-guncelleme.lock"
# Yazma komutları ve git-sync aynı anda çalışmasın diye özel kilit.
YAZMA_KILIDI = DURUM / "aisbrain-yazma.lock"

_yazma_sirasi = threading.Lock()


class BeyinHatasi(RuntimeError):
    def __init__(self, mesaj: str, cikis: int | None = None, ayrinti: str = ""):
        super().__init__(mesaj)
        self.cikis = cikis
        self.ayrinti = ayrinti


def ortam() -> dict[str, str]:
    env = dict(os.environ)
    env["XDG_STATE_HOME"] = str(DURUM)
    env["HOME"] = str(DURUM / "home")
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("TZ", "Europe/Istanbul")
    return env


@contextlib.contextmanager
def _kilit(yol: Path, tur: int):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "a+") as f:
        fcntl.flock(f, tur)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def kurulu_mu() -> bool:
    return (KASA / "beyin.py").is_file()


def surum() -> str:
    try:
        return (KASA / ".beyin-version").read_text(encoding="utf-8").strip()
    except OSError:
        return "kurulu değil"


def calistir(args: list[str], *, yazma: bool = False, izin_verilen_cikis=(0,)) -> dict:
    """`python3 -I /kasa/beyin.py ARGS` çalıştırır ve JSON çıktısını döndürür."""
    if not kurulu_mu():
        raise BeyinHatasi("AvenoxBeyin henüz kurulmadı")
    komut = ["python3", "-I", str(KASA / "beyin.py"), *args]

    def _kos() -> subprocess.CompletedProcess:
        return subprocess.run(
            komut,
            cwd=str(KASA),
            env=ortam(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=ZAMAN_ASIMI,
        )

    with _kilit(GUNCELLEME_KILIDI, fcntl.LOCK_SH):
        if yazma:
            with _yazma_sirasi, _kilit(YAZMA_KILIDI, fcntl.LOCK_EX):
                sonuc = _kos()
        else:
            sonuc = _kos()

    cikti = (sonuc.stdout or "").strip()
    try:
        veri = json.loads(cikti) if cikti else {}
    except json.JSONDecodeError:
        veri = {"metin": cikti}
    if sonuc.returncode not in izin_verilen_cikis:
        hata = (sonuc.stderr or "").strip()[-1500:]
        if isinstance(veri, dict) and veri:
            veri.setdefault("cikis_kodu", sonuc.returncode)
            if hata:
                veri.setdefault("stderr", hata)
            return veri
        raise BeyinHatasi(f"beyin.py {args[0]} başarısız (çıkış {sonuc.returncode})", sonuc.returncode, hata)
    if not isinstance(veri, dict):
        veri = {"sonuc": veri}
    return veri


def istek_dosyasiyla(args: list[str], istek: dict, *, yazma: bool = True, izin_verilen_cikis=(0,)) -> dict:
    """JSON isteği AvenoxBeyin'in önerdiği `.beyin-note-write/` klasörüne yazar,
    komutu `--file` ile çalıştırır ve geçici dosyayı siler."""
    klasor = KASA / ".beyin-note-write"
    klasor.mkdir(exist_ok=True)
    yol = klasor / f"aisbrain-{uuid.uuid4().hex}.json"
    yol.write_text(json.dumps(istek, ensure_ascii=False), encoding="utf-8")
    try:
        return calistir([*args, "--file", str(yol)], yazma=yazma, izin_verilen_cikis=izin_verilen_cikis)
    finally:
        with contextlib.suppress(OSError):
            yol.unlink()


def guvenli_kaynak(kaynak: str, *, kokler: tuple[str, ...] | None = None) -> str:
    """Kasa içinde göreli, `..` içermeyen bir .md yolu olduğunu doğrular."""
    k = (kaynak or "").strip().replace("\\", "/")
    while k.startswith("./"):
        k = k[2:]
    if not k or k.startswith("/") or ".." in Path(k).parts or "\x00" in k:
        raise BeyinHatasi("Kaynak, kasa içinde göreli bir yol olmalı (ör. notes/fikir.md)")
    if not k.endswith(".md"):
        raise BeyinHatasi("Kaynak bir Markdown dosyası olmalı (.md)")
    if k.split("/")[0].startswith("."):
        raise BeyinHatasi("Gizli klasörlere (.claude, .agents ...) köprüden yazılmaz")
    if kokler and k.split("/")[0] not in kokler:
        raise BeyinHatasi(f"Yeni not şu klasörlerden birinde olmalı: {', '.join(kokler)}")
    return k
