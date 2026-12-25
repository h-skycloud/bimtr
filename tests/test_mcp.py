import asyncio
import sys

import pytest
from conftest import IKINCI, MIMAR
from mcp import Client, StdioServerParameters
from ornek_model import ornek_model

from arkitra.kurallar import veri_oku
from arkitra.mcp_sunucu import Asama, sunucu_kur
from arkitra.proje import Proje


def cagir(hedef, *cagrilar):
    async def calistir():
        async with Client(hedef) as istemci:
            return [await istemci.call_tool(ad, veri) for ad, veri in cagrilar]

    return asyncio.run(calistir())


def test_onay_yetkisi_veren_arac_yok(proje):
    async def listele():
        async with Client(sunucu_kur(proje.dizin, "ajan")) as istemci:
            return {a.name for a in (await istemci.list_tools()).tools}

    assert asyncio.run(listele()) == {
        "proje_durumu", "siradaki_isler", "kural_ara", "kural_sinif", "teslim_kaydet",
        "model_denetle", "kontrol_kaydet", "saha_kayitlari", "saha_kaydi_ac", "saha_kaydini_yanitla",
    }


def test_asama_listesi_surec_tanimiyla_ayni():
    assert list(Asama.__args__) == [a["kimlik"] for a in veri_oku("surec.json")["asamalar"]]


def test_ajan_kendi_isini_kontrol_edemez_ve_nedenini_gorur(proje):
    (proje.dizin / "e.txt").write_text("eskiz", encoding="utf-8")
    teslim, kontrol = cagir(
        sunucu_kur(proje.dizin, "tasarim-ajani"),
        ("teslim_kaydet", {"asama": "eskiz", "tur": "eskiz", "dosya": "e.txt"}),
        ("kontrol_kaydet", {"asama": "eskiz", "sonuc": "uygun", "aciklama": "iyi"}),
    )
    assert not teslim.is_error
    assert kontrol.is_error and "başka biri" in kontrol.content[0].text


@pytest.mark.parametrize("mutlak", [False, True])
def test_ajan_proje_disina_uzanamaz(proje, mutlak):
    gizli = proje.dizin.parent / f"{proje.dizin.name}-gizli.txt"
    gizli.write_text("gizli", encoding="utf-8")
    dosya = str(gizli) if mutlak else f"../{gizli.name}"
    sonuc, = cagir(
        sunucu_kur(proje.dizin, "ajan"),
        ("teslim_kaydet", {"asama": "eskiz", "tur": "eskiz", "dosya": dosya}),
    )
    assert sonuc.is_error and "proje klasörünün içinde" in sonuc.content[0].text


def test_stdio_uzerinden_gercek_surecle_calisir(on_projede: Proje):
    ornek_model().write(str(on_projede.dizin / "yeni.ifc"))
    hedef = StdioServerParameters(
        command=sys.executable,
        args=["-m", "arkitra", "--proje", str(on_projede.dizin), "sunucu", "--ajan", "uzak-ajan"],
    )
    isler, kural, teslim, denetim = cagir(
        hedef,
        ("siradaki_isler", {}),
        ("kural_sinif", {"ifc_sinifi": "IfcWall"}),
        ("teslim_kaydet", {"asama": "on_proje", "tur": "model", "dosya": "yeni.ifc"}),
        ("model_denetle", {"asama": "on_proje"}),
    )
    assert isler.structured_content["isler"][0]["asama"] == "on_proje"
    assert kural.structured_content["kaynak"]["tablo"] == "6.66"
    assert teslim.structured_content["dosya"] == "yeni.ifc"
    assert denetim.structured_content["ozet"]["hata"] == 0
    assert on_projede.kayit.oku()[-1]["aktor"] == {"tur": "ajan", "ad": "uzak-ajan"}
    on_projede.kontrol_et("on_proje", "uygun", "bakıldı", IKINCI)
    on_projede.onayla("on_proje", "mimar", MIMAR)
    assert on_projede.durum().onayli("on_proje")
