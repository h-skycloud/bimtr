"""Kaynağı belli kural paketlerini okur ve aranabilir hâle getirir."""

from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from .hatalar import ArkitraHatasi
from .kayit import ozet

_SADE = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def sadelestir(metin: str) -> str:
    """Türkçe harf ve büyük/küçük farkını aramada yok sayar (İ, I, ı, i aynı)."""
    return metin.replace("İ", "i").replace("I", "ı").lower().translate(_SADE)


def veri_oku(ad: str) -> dict[str, Any]:
    return json.loads(files("arkitra").joinpath("veri", ad).read_text(encoding="utf-8"))


class KuralDeposu:
    """EK-5 kategori kodları ile EK-6 sınıf tablolarını birleştirir."""

    def __init__(self) -> None:
        self.belgeler = veri_oku("kaynak_belgeler.json")["belgeler"]
        self.ek5 = veri_oku("ek5_kategori_kodlari.json")
        self.ek6 = veri_oku("ek6_sinif_tablolari.json")
        self._kod = {k["ifc"]: k for k in self.ek5["kayitlar"]}
        self._tablo = {s["ifc"]: s for s in self.ek6["siniflar"]}
        self.parmak_izi = ozet([self.belgeler, self.ek5, self.ek6])

    @property
    def siniflar(self) -> list[str]:
        return sorted(self._tablo)

    @property
    def paketler(self) -> list[dict[str, Any]]:
        return [
            {
                "kimlik": p["paket"]["kimlik"],
                "surum": p["paket"]["surum"],
                "kapsam": p["paket"]["kapsam"],
                "kisi_onayi": p["kisi_onayi"],
            }
            for p in (self.ek5, self.ek6)
        ]

    def tablo(self, ifc: str) -> dict[str, Any]:
        return self._tablo[ifc]

    def dipnot(self, kimlik: str) -> str:
        """Ortak dipnotun metni; tabloda doğrudan yazılmış dipnot aynen döner."""
        ortak = self.ek6["ortak_dipnotlar"].get(kimlik)
        return ortak["metin"] if ortak else kimlik

    def kaynak(self, ifc: str) -> dict[str, Any]:
        tablo = self._tablo[ifc]
        kimlik = self.ek6["paket"]["kaynak_belge"]
        return {
            "belge": kimlik,
            "yayin": self.belgeler[kimlik]["yayin"],
            "tablo": tablo["tablo"],
            "sayfalar": tablo["sayfalar"],
        }

    def sinif(self, ifc: str) -> dict[str, Any]:
        """Bir IFC sınıfının bütün gereksinimleri, kaynağıyla."""
        eslesme = {s.casefold(): s for s in self._tablo}.get(ifc.strip().casefold())
        if eslesme is None:
            raise ArkitraHatasi(
                f"{ifc} kural paketinde yok. Bu, gereksinim bulunmadığı anlamına gelmez; "
                f"paket şimdilik şu sınıfları kapsıyor: {', '.join(self.siniflar)}"
            )
        tablo = self._tablo[eslesme]
        kod = self._kod.get(eslesme, {})
        gereksinimler = []
        for satir in [*tablo["oznitelikler"], *tablo["ozellikler"]]:
            gereksinim = {"oge": oge_adi(satir), "veri_tipi": satir["veri_tipi_bilgi"]}
            for alan in ("kosul", "alternatif", "izinli_degerler"):
                if alan in satir:
                    gereksinim[alan] = satir[alan]
            if "dipnot" in satir:
                gereksinim["dipnot"] = self.dipnot(satir["dipnot"])
            gereksinimler.append(gereksinim)
        return {
            "ifc": eslesme,
            "tr_ad": kod.get("tr_ad"),
            "kategori_kodu": kod.get("kategori_kodu"),
            "on_tanimli_tipler": tablo["on_tanimli_tipler"],
            "gereksinimler": gereksinimler,
            "kaynak": self.kaynak(eslesme),
            "kisi_onayi": self.ek6["kisi_onayi"],
        }

    def ara(self, metin: str) -> list[dict[str, Any]]:
        """Sınıf adı, Türkçe ad, kategori kodu veya özellik adında arar."""
        aranan = sadelestir(metin.strip())
        if not aranan:
            raise ArkitraHatasi("Aranacak metin boş.")
        sonuclar = []
        for ifc in self.siniflar:
            bilgi = self.sinif(ifc)
            baslik = " ".join(str(bilgi[a] or "") for a in ("ifc", "tr_ad", "kategori_kodu"))
            ogeler = [g["oge"] for g in bilgi["gereksinimler"] if aranan in sadelestir(g["oge"])]
            if aranan in sadelestir(baslik) or ogeler:
                sonuclar.append(
                    {
                        "ifc": ifc,
                        "tr_ad": bilgi["tr_ad"],
                        "kategori_kodu": bilgi["kategori_kodu"],
                        "eslesen_ogeler": ogeler,
                        "kaynak": bilgi["kaynak"],
                    }
                )
        return sonuclar


def oge_adi(satir: dict[str, Any]) -> str:
    return f"{satir['set']}.{satir['ad']}" if "set" in satir else satir["ad"]


@lru_cache(maxsize=1)
def kural_deposu() -> KuralDeposu:
    return KuralDeposu()
