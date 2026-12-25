import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import AJAN, IKINCI, MIMAR
from ornek_model import ornek_model
from uctan_uca import calistir

from arkitra.hatalar import ArkitraHatasi
from arkitra.kayit import Aktor


def test_ajan_onay_iade_ve_kisi_ekleme_yapamaz(on_projede):
    on_projede.kontrol_et("on_proje", "uygun", "bakıldı", IKINCI)
    for islem in (
        lambda: on_projede.onayla("on_proje", "mimar", AJAN),
        lambda: on_projede.iade_et("on_proje", "mimar", "x", AJAN),
        lambda: on_projede.kisi_ekle("Sahte Mimar", ["mimar"], AJAN),
    ):
        with pytest.raises(ArkitraHatasi, match="ajanlar onay veremez"):
            islem()


def test_kayitli_kisinin_adini_kullanan_ajan_da_onaylayamaz(on_projede):
    on_projede.kontrol_et("on_proje", "uygun", "bakıldı", IKINCI)
    with pytest.raises(ArkitraHatasi, match="yalnız bir kişi"):
        on_projede.onayla("on_proje", "mimar", Aktor("ajan", MIMAR.ad))


def test_hazirlayan_kendi_isini_kontrol_edemez(on_projede):
    with pytest.raises(ArkitraHatasi, match="başka biri"):
        on_projede.kontrol_et("on_proje", "uygun", "ben baktım", Aktor("ajan", "  TASARIM-ajani "))


def test_kontrolsuz_ve_sorunlu_asama_onaylanmaz(on_projede):
    with pytest.raises(ArkitraHatasi, match="Bağımsız kontrol yapılmamış"):
        on_projede.onayla("on_proje", "mimar", MIMAR)
    on_projede.kontrol_et("on_proje", "sorunlu", "kapı yok", IKINCI)
    with pytest.raises(ArkitraHatasi, match="kapı yok"):
        on_projede.onayla("on_proje", "mimar", MIMAR)


def test_kayitsiz_kisi_ve_yanlis_rol_reddedilir(on_projede):
    on_projede.kontrol_et("on_proje", "uygun", "bakıldı", IKINCI)
    with pytest.raises(ArkitraHatasi, match="kayıtlı değil"):
        on_projede.onayla("on_proje", "mimar", Aktor("insan", "Yabancı"))
    with pytest.raises(ArkitraHatasi, match="rolüyle kayıtlı değil"):
        on_projede.onayla("on_proje", "insaat_muhendisi", MIMAR)


def test_dosya_degisince_onay_duser(on_projede):
    on_projede.kontrol_et("on_proje", "uygun", "bakıldı", IKINCI)
    on_projede.onayla("on_proje", "mimar", MIMAR)
    assert on_projede.durum().onayli("on_proje")
    with (on_projede.dizin / "model.ifc").open("a", encoding="utf-8") as dosya:
        dosya.write("\n")
    durum = on_projede.durum()
    assert not durum.onayli("on_proje")
    assert "sonra değişmiş" in " ".join(durum.engeller("on_proje"))


def test_onceki_asama_yenilenince_sonraki_onay_eskir(on_projede):
    on_projede.kontrol_et("on_proje", "uygun", "bakıldı", IKINCI)
    on_projede.onayla("on_proje", "mimar", MIMAR)
    (on_projede.dizin / "eskiz.txt").write_text("yeni eskiz", encoding="utf-8")
    on_projede.teslim_et("eskiz", "eskiz", "eskiz.txt", AJAN)
    on_projede.kontrol_et("eskiz", "uygun", "bakıldı", IKINCI)
    on_projede.onayla("eskiz", "mimar", MIMAR)
    assert on_projede.durum().asama_durumu("on_proje") == "onay_eskidi"


def test_hatali_model_gerekcesiz_onaylanmaz(on_projede):
    model = ornek_model()
    model.by_type("IfcWall")[0].Tag = None
    model.write(str(on_projede.dizin / "model.ifc"))
    on_projede.teslim_et("on_proje", "model", "model.ifc", AJAN)
    assert "denetlenmemiş" in " ".join(on_projede.durum().engeller("on_proje"))
    assert on_projede.denetle("on_proje", AJAN)["ozet"]["hata"] == 1
    on_projede.kontrol_et("on_proje", "uygun", "bakıldı", IKINCI)
    with pytest.raises(ArkitraHatasi, match="gerekçe"):
        on_projede.onayla("on_proje", "mimar", MIMAR)
    on_projede.onayla("on_proje", "mimar", MIMAR, "Etiket ön projede aranmıyor.")
    assert on_projede.durum().onayli("on_proje")


def test_iade_yeni_teslime_kadar_engeller(proje):
    yol = proje.dizin / "e.txt"
    yol.write_text("1", encoding="utf-8")
    proje.teslim_et("eskiz", "eskiz", "e.txt", AJAN)
    proje.kontrol_et("eskiz", "uygun", "bakıldı", IKINCI)
    proje.iade_et("eskiz", "mimar", "giriş yönü yanlış", MIMAR)
    with pytest.raises(ArkitraHatasi, match="giriş yönü yanlış"):
        proje.onayla("eskiz", "mimar", MIMAR)
    yol.write_text("2", encoding="utf-8")
    proje.teslim_et("eskiz", "eskiz", "e.txt", AJAN)
    assert not any("iade" in e for e in proje.durum().engeller("eskiz"))


@pytest.mark.parametrize("dosya", ["../disarida.txt", ".arkitra/olaylar.jsonl", "yok.txt"])
def test_proje_disindaki_dosya_teslim_edilemez(proje, dosya):
    (proje.dizin.parent / "disarida.txt").write_text("gizli", encoding="utf-8")
    with pytest.raises(ArkitraHatasi):
        proje.teslim_et("eskiz", "eskiz", dosya, AJAN)


def test_saha_kaydi_modeldeki_elemana_baglanir(on_projede):
    from arkitra.denetim import ifc_ac

    guid = ifc_ac(on_projede.dizin / "model.ifc").by_type("IfcDoor")[0].GlobalId
    kayit = on_projede.saha_ac("soru", "Kapı yönü?", "", AJAN, guid)
    assert kayit["eleman"]["sinif"] == "IfcDoor" and kayit["ruhsat_onayli"] is False
    with pytest.raises(ArkitraHatasi, match="modelinde yok"):
        on_projede.saha_ac("soru", "?", "", AJAN, "0" * 22)
    with pytest.raises(ArkitraHatasi, match="Ofis yanıtı olmayan"):
        on_projede.saha_kapat(1, "", MIMAR)


def test_ayni_anda_acilan_saha_kayitlari_ayri_numara_alir(proje):
    with ThreadPoolExecutor(8) as havuz:
        nolar = list(havuz.map(lambda i: proje.saha_ac("gunluk", f"gün {i}", "", AJAN)["no"], range(16)))
    assert sorted(nolar) == list(range(1, 17))
    assert proje.kayit.dogrula() == []


def test_oynanmis_kayittan_durum_hesaplanmaz(proje):
    satirlar = proje.kayit.yol.read_text(encoding="utf-8").splitlines()
    olay = json.loads(satirlar[1])
    olay["veri"]["roller"] = ["mimar", "insaat_muhendisi"]
    proje.kayit.yol.write_text("\n".join([satirlar[0], json.dumps(olay)]) + "\n", encoding="utf-8")
    with pytest.raises(ArkitraHatasi, match="değiştirilmiş"):
        proje.durum()


def test_uctan_uca_ornek(tmp_path, capsys):
    proje = calistir(tmp_path)
    durum = proje.durum()
    assert all(durum.onayli(a) for a in durum.asamalar)
    assert durum.saha[1]["durum"] == "kapandi"
    cikti = capsys.readouterr().out
    assert "Kapatma reddedildi" in cikti and "ruhsat durumu: onay_eskidi" in cikti
