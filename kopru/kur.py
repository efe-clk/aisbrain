"""İlk kurulum: kasa boşsa doğrulanmış resmi sürümü kurar, sağlık notunu ekler."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from . import beyin as b
from . import surum_paketi as sp

SAGLIK_NOTU = "knowledge/aisbrain/kopru-saglik.md"
SAGLIK_METNI = (
    "# aisbrain köprü sağlık notu\n\n"
    "Bu not aisbrain köprüsünün gece testleri içindir. Kontrol cümlesi: "
    "turkuaz deniz feneri köprüden okunabiliyor.\n"
)
GITIGNORE = ".beyin-note-write/\n.DS_Store\n"


def log(m: str) -> None:
    print(f"[kur] {m}", flush=True)


def kur() -> None:
    b.KASA.mkdir(parents=True, exist_ok=True)
    (b.DURUM / "home").mkdir(parents=True, exist_ok=True)
    if b.kurulu_mu():
        log(f"AvenoxBeyin zaten kurulu ({b.surum()})")
    else:
        surum = sp.son_surum()
        log(f"AvenoxBeyin {surum} indiriliyor")
        with tempfile.TemporaryDirectory(dir=str(b.DURUM)) as gecici:
            g = Path(gecici)
            paket = sp.indir_ve_dogrula(surum, g / "indirme")
            acik = sp.guvenli_ac(paket, g / "paket")
            kurucu = acik / "scripts" / "install_v3.py"
            sonuc = subprocess.run(
                ["python3", "-I", str(kurucu), "--vault", str(b.KASA)],
                cwd=str(g), env=b.ortam(), capture_output=True, text=True, timeout=900,
            )
            if sonuc.returncode != 0:
                log(sonuc.stdout[-2000:])
                log(sonuc.stderr[-2000:])
                raise SystemExit("AvenoxBeyin kurulumu başarısız")
            log("kuruldu: " + json.dumps(json.loads(sonuc.stdout or "{}").get("status")))
    gi = b.KASA / ".gitignore"
    if not gi.exists():
        gi.write_text(GITIGNORE, encoding="utf-8")
    saglik_notu()


def saglik_notu() -> None:
    oku = b.calistir(["note-read", SAGLIK_NOTU])
    if not oku.get("exists"):
        b.istek_dosyasiyla(["note-create"], {"source": SAGLIK_NOTU, "text": SAGLIK_METNI, "metadata": {}})
        b.calistir(["selftest", "--add-question", "turkuaz deniz feneri", "--source", SAGLIK_NOTU,
                    "--sentence", "turkuaz deniz feneri"], yazma=True)
        log("sağlık notu eklendi")


if __name__ == "__main__":
    try:
        kur()
    except Exception as e:  # noqa: BLE001
        log(f"HATA: {e}")
        sys.exit(1)
