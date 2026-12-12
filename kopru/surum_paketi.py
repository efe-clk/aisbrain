"""AvenoxBeyin resmi sürüm paketini indirir ve SHA-256 ile doğrular."""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
import zipfile
from pathlib import Path

DEPO = os.environ.get("AISBRAIN_AVENOX_DEPO", "avenoxai/avenoxbeyin")
ARAYUZ = f"https://api.github.com/repos/{DEPO}/releases/latest"
INDIR = "https://github.com/{depo}/releases/download/v{v}/beyin-v3-{v}.zip"
SURUM_DESENI = re.compile(r"^\d+\.\d+\.\d+$")


def _get(url: str, zaman: int = 60) -> bytes:
    istek = urllib.request.Request(url, headers={"User-Agent": "aisbrain-kopru", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(istek, timeout=zaman) as r:  # noqa: S310 - sabit https adresleri
        return r.read()


def son_surum() -> str:
    """Sabitlenmiş sürüm (AISBRAIN_AVENOX_SURUM) yoksa GitHub'daki son kararlı sürüm."""
    sabit = os.environ.get("AISBRAIN_AVENOX_SURUM", "").strip().lstrip("v")
    if sabit:
        if not SURUM_DESENI.match(sabit):
            raise ValueError(f"Geçersiz AISBRAIN_AVENOX_SURUM: {sabit}")
        return sabit
    veri = json.loads(_get(ARAYUZ))
    if veri.get("draft") or veri.get("prerelease"):
        raise ValueError("Son sürüm taslak veya ön sürüm")
    etiket = str(veri.get("tag_name", "")).lstrip("v")
    if not SURUM_DESENI.match(etiket):
        raise ValueError(f"Beklenmeyen sürüm etiketi: {etiket!r}")
    return etiket


def surum_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def indir_ve_dogrula(surum: str, hedef: Path) -> Path:
    """ZIP ve .sha256 dosyasını indirir; özet eşleşmezse hata verir."""
    if not SURUM_DESENI.match(surum):
        raise ValueError(f"Geçersiz sürüm: {surum}")
    hedef.mkdir(parents=True, exist_ok=True)
    url = INDIR.format(depo=DEPO, v=surum)
    zip_yolu = hedef / f"beyin-v3-{surum}.zip"
    veri = _get(url, 300)
    beklenen = _get(url + ".sha256").decode("utf-8", "replace").split()[0].strip().lower()
    gercek = hashlib.sha256(veri).hexdigest()
    if not re.fullmatch(r"[0-9a-f]{64}", beklenen) or gercek != beklenen:
        raise ValueError(f"SHA-256 eşleşmedi: beklenen {beklenen}, gelen {gercek}")
    zip_yolu.write_bytes(veri)
    return zip_yolu


def guvenli_ac(zip_yolu: Path, hedef: Path) -> Path:
    """Her üyenin hedef klasörde kaldığını kontrol ederek arşivi açar."""
    hedef.mkdir(parents=True, exist_ok=True)
    kok = hedef.resolve()
    with zipfile.ZipFile(zip_yolu) as z:
        for ad in z.namelist():
            yol = (kok / ad).resolve()
            if yol != kok and kok not in yol.parents:
                raise ValueError(f"Arşivde güvensiz yol: {ad}")
        z.extractall(kok)
    return kok
