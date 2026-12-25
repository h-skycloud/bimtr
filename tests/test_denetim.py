import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.util.element as eleman_araci
import pytest
from ornek_model import ornek_model

from arkitra.denetim import GUID_SINIRI, ifc_denetle
from arkitra.hatalar import ArkitraHatasi


@pytest.fixture
def denetle(tmp_path):
    def calistir(model):
        yol = tmp_path / "m.ifc"
        model.write(str(yol))
        return ifc_denetle(yol)

    return calistir


def bul(rapor, oge, sinif=None):
    return [b for b in rapor["bulgular"] if b["oge"] == oge and sinif in (None, b["sinif"])]


def test_eksiksiz_model_hatasiz(denetle):
    rapor = denetle(ornek_model())
    assert rapor["ozet"]["hata"] == 0, [b for b in rapor["bulgular"] if b["seviye"] == "hata"]
    assert rapor["ozet"]["uyari"] == 0
    assert rapor["kapsam"]["denetlenen"]["IfcWall"] == 1


def test_kosullu_bilgi_hata_degil_insan_kontrolu(denetle):
    bulgu, = bul(denetle(ornek_model()), "Pset_BuildingCommon.NumberOfStoreys")
    assert bulgu["seviye"] == "insan_kontrolu" and "IfcBuildingStorey" in bulgu["mesaj"]


def test_eksik_ozellik_kaynagiyla_bulunur(denetle):
    model = ornek_model()
    duvar = model.by_type("IfcWall")[0]
    pset = model.by_id(eleman_araci.get_psets(duvar)["Pset_WallCommon"]["id"])
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={"FireRating": None})
    bulgu, = bul(denetle(model), "Pset_WallCommon.FireRating")
    assert bulgu["seviye"] == "hata" and bulgu["guidler"] == [duvar.GlobalId]
    assert bulgu["kaynak"]["tablo"] == "6.66" and bulgu["kaynak"]["sayfalar"] == [107]


def test_false_ve_sifir_girilmis_sayilir(denetle):
    rapor = denetle(ornek_model())
    assert not bul(rapor, "Pset_BuildingCommon.IsPermanentID")
    assert not bul(rapor, "Pset_BuildingStoreyCommon.ElevationOfSSLRelative")


def test_bosluktan_ibaret_ad_eksik_sayilir(denetle):
    model = ornek_model()
    model.by_type("IfcDoor")[0].Name = "   "
    assert bul(denetle(model), "Name", "IfcDoor")[0]["sorun"] == "eksik"


def test_on_tanimli_tip_tip_nesnesinden_okunur(denetle):
    model = ornek_model()
    duvar = model.by_type("IfcWall")[0]
    duvar.PredefinedType = None
    assert bul(denetle(model), "PredefinedType", "IfcWall")
    tip = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWallType", name="T", predefined_type="SOLIDWALL")
    ifcopenshell.api.type.assign_type(model, related_objects=[duvar], relating_type=tip)
    assert not bul(denetle(model), "PredefinedType", "IfcWall")


def test_tabloda_olmayan_tip_hata(denetle):
    model = ornek_model()
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcRailing", name="Çit", predefined_type="FENCE")
    assert bul(denetle(model), "PredefinedType", "IfcRailing")[0]["sorun"] == "gecersiz_deger"


def test_bosluklu_basilan_tip_adi_eslesir(denetle):
    model = ornek_model()
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcRailing", name="Küpeşte", predefined_type="HANDRAIL")
    assert not bul(denetle(model), "PredefinedType", "IfcRailing")


def test_izinli_deger(denetle):
    model = ornek_model()
    bolge = ifcopenshell.api.root.create_entity(model, ifc_class="IfcSpatialZone", name="Emsal")
    pset = ifcopenshell.api.pset.add_pset(model, product=bolge, name="TREpys_EmsalOzellikSeti")
    ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={"EmsalDurumu": "BELKI"})
    assert bul(denetle(model), "TREpys_EmsalOzellikSeti.EmsalDurumu")[0]["sorun"] == "gecersiz_deger"


def test_malzeme_bicimi_kisiye_birakilir(denetle):
    model = ornek_model()
    model.by_type("IfcMaterial")[0].Name = "Beton"
    assert bul(denetle(model), "Material", "IfcWall")[0]["seviye"] == "insan_kontrolu"


def test_cok_elemanda_adet_tam_guid_listesi_sinirli(denetle):
    model = ornek_model()
    for i in range(GUID_SINIRI + 5):
        ifcopenshell.api.root.create_entity(model, ifc_class="IfcWindow", name=f"P{i}")
    bulgu, = bul(denetle(model), "Tag", "IfcWindow")
    assert bulgu["adet"] == GUID_SINIRI + 5 and len(bulgu["guidler"]) == GUID_SINIRI


def test_paket_disi_sinif_raporda_gorunur(denetle):
    model = ornek_model()
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcBoiler", name="Kazan")
    assert denetle(model)["kapsam"]["paket_disi"] == {"IfcBoiler": 1}


def test_bos_model_temiz_gecmez(denetle):
    assert denetle(ifcopenshell.file(schema="IFC4X3"))["ozet"]["hata"] == 1


def test_eski_sema_uyarilir(denetle):
    model = ifcopenshell.file(schema="IFC2X3")
    model.create_entity("IfcWall", GlobalId=ifcopenshell.guid.new(), Name="D")
    rapor = denetle(model)
    assert rapor["ozet"]["uyari"] == 1 and rapor["kapsam"]["denetlenen"] == {"IfcWall": 1}


def test_bozuk_dosya_aciklamayla_reddedilir(tmp_path):
    yol = tmp_path / "bozuk.ifc"
    yol.write_text("bu bir ifc değil", encoding="utf-8")
    with pytest.raises(ArkitraHatasi, match="açılamadı"):
        ifc_denetle(yol)
