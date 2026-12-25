import pytest

from arkitra.hatalar import ArkitraHatasi
from arkitra.kurallar import kural_deposu, sadelestir


def test_sinif_kaynagiyla_gelir():
    duvar = kural_deposu().sinif("ifcwall")
    assert (duvar["ifc"], duvar["kaynak"]["tablo"], duvar["kaynak"]["sayfalar"]) == ("IfcWall", "6.66", [107])
    assert "Pset_WallCommon.FireRating" in [g["oge"] for g in duvar["gereksinimler"]]


def test_kisi_onayi_olmayan_paket_onayli_gorunmez():
    assert all(p["kisi_onayi"] is None for p in kural_deposu().paketler)


@pytest.mark.parametrize("metin", ["KAPI", "kapı", "kapi", "KAP"])
def test_turkce_arama(metin):
    assert "IfcDoor" in [s["ifc"] for s in kural_deposu().ara(metin)]


def test_turkce_harfler():
    assert sadelestir("IŞIK İÇİN") == sadelestir("ışık için") == "isik icin"


def test_paket_disi_sinif_gereksinimsiz_sayilmaz():
    with pytest.raises(ArkitraHatasi, match="anlamına gelmez"):
        kural_deposu().sinif("IfcBoiler")


def test_iki_paket_ayni_siniflari_kapsar():
    depo = kural_deposu()
    assert {k["ifc"] for k in depo.ek5["kayitlar"]} == set(depo.siniflar)
