"""Sözleşme testi: köprünün kullandığı AvenoxBeyin komutları hâlâ aynı mı?

Gece güncellemesinden sonra çalışır. Bir kontrol bile başarısız olursa
güncelleyici sürümü geri alır. Kasaya kalıcı değişiklik yazmaz.
"""
from __future__ import annotations

import subprocess
import sys

from . import beyin as b
from .kur import SAGLIK_NOTU

GEREKEN_SECENEKLER = {
    "context": ["--list", "--limit", "--budget-chars", "--compact-json", "--also"],
    "note-read": ["--must-exist"],
    "note-create": ["--file"],
    "note-edit": ["--file"],
    "task-create": ["--file"],
    "recap": ["--days"],
}


def _yardim(komut: str) -> str:
    s = subprocess.run(["python3", "-I", str(b.KASA / "beyin.py"), komut, "--help"],
                       cwd=str(b.KASA), env=b.ortam(), capture_output=True, text=True, timeout=120)
    return s.stdout + s.stderr


def kontroller() -> list[tuple[str, bool, str]]:
    sonuc: list[tuple[str, bool, str]] = []

    def ekle(ad: str, kosul: bool, ayrinti: str = "") -> None:
        sonuc.append((ad, bool(kosul), ayrinti))

    for komut, secenekler in GEREKEN_SECENEKLER.items():
        yardim = _yardim(komut)
        eksik = [s for s in secenekler if s not in yardim]
        ekle(f"{komut} seçenekleri", not eksik, f"eksik: {eksik}" if eksik else "")

    d = b.calistir(["doctor"])
    ekle("doctor", d.get("sync_status") in (None, "succeeded"), str(d.get("sync_status")))

    o = b.calistir(["note-read", SAGLIK_NOTU, "--must-exist"])
    ekle("note-read", o.get("exists") is True and len(o.get("sha256", "")) == 64 and "content" in o)

    a = b.calistir(["context", "turkuaz deniz feneri", "--list", "--limit", "5", "--compact-json"])
    kayitlar = a.get("records") or []
    ekle("context --list", any(r.get("source") == SAGLIK_NOTU for r in kayitlar), f"{len(kayitlar)} kayıt")

    c = b.calistir(["context", "turkuaz deniz feneri", "--budget-chars", "2000", "--compact-json"])
    ekle("context bağlam", isinstance(c.get("records"), list) and "citations" in c)

    # Yazma yolunu değişiklik yapmadan dener: aynı metni aynı metinle değiştirmek.
    if o.get("exists"):
        e = b.istek_dosyasiyla(
            ["note-edit"],
            {"source": SAGLIK_NOTU, "expected_sha256": o["sha256"],
             "edits": [{"old": "turkuaz deniz feneri", "new": "turkuaz deniz feneri"}]},
            izin_verilen_cikis=(0,),
        )
        ekle("note-edit", e.get("status") in ("unchanged", "written"), str(e.get("status")))

    r = b.calistir(["recap", "--days", "1"])
    ekle("recap", r.get("status") == "ok", str(r.get("status")))

    s = b.calistir(["selftest"])
    ekle("selftest", s.get("status") not in ("failed", "error"), str(s.get("status")))
    return sonuc


def calistir() -> bool:
    try:
        liste = kontroller()
    except Exception as e:  # noqa: BLE001
        print(f"[sozlesme] HATA: {e}", flush=True)
        return False
    tamam = True
    for ad, ok, ayrinti in liste:
        print(f"[sozlesme] {'OK ' if ok else 'BOZUK'} {ad} {ayrinti}".rstrip(), flush=True)
        tamam &= ok
    return tamam


if __name__ == "__main__":
    sys.exit(0 if calistir() else 1)
