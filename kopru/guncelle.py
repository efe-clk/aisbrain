"""Gece güncelleyicisi (Coolify zamanlanmış görevi olarak çalışır).

1. GitHub'daki son kararlı AvenoxBeyin sürümüne bakar; kasa güncelse çıkar.
2. Paketi indirir, .sha256 ile doğrular.
3. Notları git'e kaydeder ve AvenoxBeyin durum klasörünün yedeğini alır.
4. `update --plan` ile çakışma var mı bakar; varsa durur.
5. Köprü komutları beklerken güncellemeyi uygular (özel kilit).
6. Sözleşme testini çalıştırır; geçmezse `rollback` yapar ve hata koduyla çıkar,
   böylece Coolify bildirim gönderir.
"""
from __future__ import annotations

import fcntl
import json
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from . import beyin as b
from . import sozlesme
from . import surum_paketi as sp

YEDEK = b.DURUM / "yedek"


def log(m: str) -> None:
    print(f"[guncelle {time.strftime('%Y-%m-%d %H:%M:%S')}] {m}", flush=True)


def _beyin(args: list[str], timeout: int = 900) -> tuple[int, dict, str]:
    s = subprocess.run(["python3", "-I", str(b.KASA / "beyin.py"), *args], cwd=str(b.KASA), env=b.ortam(),
                       capture_output=True, text=True, timeout=timeout)
    try:
        veri = json.loads(s.stdout) if s.stdout.strip() else {}
    except json.JSONDecodeError:
        veri = {"metin": s.stdout[-2000:]}
    return s.returncode, veri, s.stderr[-2000:]


def git_kaydet(mesaj: str) -> None:
    if not (b.KASA / ".git").is_dir():
        log("kasa henüz git deposu değil; git kaydı atlandı (git-sync ilk turda oluşturur)")
        return
    g = ["git", "-C", str(b.KASA)]
    # git-sync ile aynı anda commit atılmasın diye yazma kilidi
    with b._kilit(b.YAZMA_KILIDI, fcntl.LOCK_EX):
        subprocess.run([*g, "add", "-A"], check=True, capture_output=True)
        s = subprocess.run([*g, "commit", "-q", "-m", mesaj], capture_output=True, text=True)
    log("git kaydı alındı" if s.returncode == 0 else "git: kaydedilecek değişiklik yok")


def durum_yedegi(etiket: str) -> Path:
    YEDEK.mkdir(parents=True, exist_ok=True)
    hedef = YEDEK / f"durum-{etiket}-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    with tarfile.open(hedef, "w:gz") as t:
        kaynak = b.DURUM / "beyin-v3"
        if kaynak.exists():
            t.add(kaynak, arcname="beyin-v3")
    eskiler = sorted(YEDEK.glob("durum-*.tar.gz"))
    for f in eskiler[:-3]:
        f.unlink(missing_ok=True)
    return hedef


def guncelle() -> int:
    if not b.kurulu_mu():
        log("AvenoxBeyin kurulu değil; önce köprü başlatılmalı")
        return 1
    mevcut = b.surum()
    son = sp.son_surum()
    log(f"kurulu {mevcut}, son kararlı {son}")
    if sp.surum_tuple(son) <= sp.surum_tuple(mevcut):
        log("güncel, yapılacak bir şey yok")
        return 0

    with tempfile.TemporaryDirectory(dir=str(b.DURUM)) as gecici:
        paket = sp.indir_ve_dogrula(son, Path(gecici))
        log("paket indirildi, SHA-256 doğrulandı")

        kod, plan, hata = _beyin(["update", "--plan", "--package", str(paket)])
        if kod != 0 or plan.get("conflicts") or plan.get("trust_review_required"):
            log(f"plan sorunlu, güncelleme yapılmadı: çıkış {kod}, {json.dumps(plan, ensure_ascii=False)[:1500]} {hata}")
            return 1

        b.GUNCELLEME_KILIDI.parent.mkdir(parents=True, exist_ok=True)
        with open(b.GUNCELLEME_KILIDI, "a+") as kilit:
            fcntl.flock(kilit, fcntl.LOCK_EX)  # köprü komutları bekler
            try:
                git_kaydet(f"AvenoxBeyin {mevcut} -> {son} öncesi kayıt")
                yedek = durum_yedegi(mevcut)
                log(f"durum yedeği: {yedek.name}")
                kod, sonuc, hata = _beyin(["update", "--package", str(paket)])
                if kod != 0 or sonuc.get("status") != "updated":
                    # AvenoxBeyin'in güncellemesi kendi günlüğüyle çalışır; yarıda kalırsa
                    # `beyin.py recover` ile sürdürülür. Burada önceki sürümü geri almıyoruz.
                    log(f"güncelleme başarısız: çıkış {kod} {json.dumps(sonuc, ensure_ascii=False)[:1500]} {hata}")
                    log(f"şu anki sürüm: {b.surum()}; gerekirse: python3 beyin.py recover")
                    return 1
            finally:
                fcntl.flock(kilit, fcntl.LOCK_UN)

    log(f"güncellendi: {mevcut} -> {b.surum()}; sözleşme testi çalışıyor")
    if sozlesme.calistir():
        log("sözleşme testi geçti, yeni sürüm canlıda")
        return 0
    log("sözleşme testi geçmedi; eski sürüme dönülüyor")
    with open(b.GUNCELLEME_KILIDI, "a+") as kilit:
        fcntl.flock(kilit, fcntl.LOCK_EX)
        try:
            _geri_al()
        finally:
            fcntl.flock(kilit, fcntl.LOCK_UN)
    log("köprünün bu sürüme uyarlanması gerekiyor; sabitlemek için AISBRAIN_AVENOX_SURUM=" + mevcut)
    return 1


def _geri_al() -> None:
    kod, sonuc, hata = _beyin(["rollback"])
    log(f"rollback: çıkış {kod} {json.dumps(sonuc, ensure_ascii=False)[:500]} {hata[-300:]}")
    log(f"şu anki sürüm: {b.surum()}")


if __name__ == "__main__":
    try:
        sys.exit(guncelle())
    except Exception as e:  # noqa: BLE001
        log(f"HATA: {e}")
        sys.exit(1)
