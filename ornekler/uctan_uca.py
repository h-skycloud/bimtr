"""Eskizden ruhsata ve saha revizyonuna kadar kurgusal bir proje.

Kişiler, dosyalar ve değerler kurgusaldır. Onaylar burada yalnız akışı göstermek
için kütüphane üzerinden verilir; gerçek projede `arkitra onayla` kişiden teyit ister.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from ornek_model import ornek_model

from arkitra.cli import _durum_metni
from arkitra.hatalar import ArkitraHatasi
from arkitra.kayit import Aktor
from arkitra.proje import Proje

TASARIM = Aktor("ajan", "tasarim-ajani")
KONTROL = Aktor("ajan", "kontrol-ajani")
MUELLIFLER = {
    "mimar": Aktor("insan", "Kurgusal Mimar"),
    "insaat_muhendisi": Aktor("insan", "Kurgusal İnşaat Mühendisi"),
    "makina_muhendisi": Aktor("insan", "Kurgusal Makina Mühendisi"),
    "elektrik_muhendisi": Aktor("insan", "Kurgusal Elektrik Mühendisi"),
}


def asamayi_hazirla(proje: Proje, asama: str, surum: int = 1) -> None:
    """Tasarım ajanı teslim eder, sistem denetler, başka bir ajan kontrol eder."""
    tanim = next(a for a in proje.surec["asamalar"] if a["kimlik"] == asama)
    for tur in tanim["teslimler"]:
        yol = proje.dizin / asama / f"{tur}-{surum}.{'ifc' if tur == 'model' else 'txt'}"
        yol.parent.mkdir(exist_ok=True)
        if tur == "model":
            ornek_model().write(str(yol))
        else:
            yol.write_text(f"{asama} {tur} sürüm {surum} (kurgusal)\n", encoding="utf-8")
        proje.teslim_et(asama, tur, yol.relative_to(proje.dizin).as_posix(), TASARIM)
    if "model" in tanim["teslimler"]:
        proje.denetle(asama, TASARIM)
    proje.kontrol_et(asama, "uygun", "Teslimler ve denetim raporu incelendi (kurgusal).", KONTROL)


def asamayi_onayla(proje: Proje, asama: str) -> None:
    for rol in proje.durum().bekleyen_roller(asama):
        proje.onayla(asama, rol, MUELLIFLER[rol])


def calistir(dizin: Path) -> Proje:
    mimar = MUELLIFLER["mimar"]
    proje = Proje.kur(dizin, "Kurgusal konut", mimar)
    for rol, kisi in MUELLIFLER.items():
        proje.kisi_ekle(kisi.ad, [rol], kisi)

    for asama in proje.surec["asamalar"]:
        asamayi_hazirla(proje, asama["kimlik"])
        asamayi_onayla(proje, asama["kimlik"])
    print(_durum_metni(proje.durum().ozet()))

    kapi = ornek_kapi(proje)
    saha = proje.saha_ac("uygunsuzluk", "Kapı boşluğu projeden dar", "Sahada ölçüldü (kurgusal).", mimar, kapi)
    proje.saha_yanitla(saha["no"], "Boşluk revize edilecek.", TASARIM, revizyon_asamasi="ruhsat")
    print(f"\nSaha kaydı #{saha['no']} -> {saha['eleman']['sinif']} '{saha['eleman']['ad']}'")
    try:
        proje.saha_kapat(saha["no"], "Tamam", mimar)
    except ArkitraHatasi as hata:
        print(f"Kapatma reddedildi: {hata}")

    asamayi_hazirla(proje, "ruhsat", surum=2)
    print(f"Revizyon teslim edildi, ruhsat durumu: {proje.durum().asama_durumu('ruhsat')}")
    asamayi_onayla(proje, "ruhsat")
    proje.saha_kapat(saha["no"], "Revize boşluk sahada ölçüldü (kurgusal).", mimar)
    print(f"Yeniden onaylandı, saha kaydı #{saha['no']} kapandı.")
    print("Kayıt zinciri:", proje.kayit.dogrula() or "sağlam", f"({len(proje.kayit.oku())} olay)")
    return proje


def ornek_kapi(proje: Proje) -> str:
    from arkitra.denetim import ifc_ac

    model = proje.durum().teslimler["ruhsat"]["model"]["dosya"]
    return ifc_ac(proje.dizin / model).by_type("IfcDoor")[0].GlobalId


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as gecici:
        calistir(Path(gecici))
