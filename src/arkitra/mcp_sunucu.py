"""Ajanların bağlandığı MCP sunucusu.

Ajanın adı sunucuyu başlatan kişinin ayarından gelir (`--ajan`); ajan bir araç
çağrısında kendini başka biri gibi gösteremez. Onay, iade, kişi ekleme ve saha
kaydı kapatma burada bilerek yoktur.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from pathlib import Path
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import __version__
from .hatalar import ArkitraHatasi
from .kayit import Aktor
from .kurallar import kural_deposu
from .proje import Proje

YONERGE = """Arkitra, bir yapı projesinin eskizden ruhsata ve şantiyeye kadar sürecini yönetir.
Önce siradaki_isler aracını çağır ve yalnız orada açık görünen işler üzerinde çalış.
Modeli değiştirdikten sonra teslim_kaydet, ardından model_denetle çağır.
Kendi hazırladığın aşamayı kontrol edemezsin. Onayı yalnız mimar veya mühendis verir;
onay gerektiğinde dur ve kişiye bildir. Mevzuat bilgisini hafızandan değil kural_ara ve
kural_sinif araçlarından al, kaynağını (tablo ve sayfa) belirt. Pakette bulunmayan bir
gereksinimi, mühendislik değerini ya da kişi onayını uydurma."""

OKUR = ToolAnnotations(read_only_hint=True, open_world_hint=False)
YAZAR = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)

Asama = Literal[
    "eskiz", "on_proje", "kesin_proje", "tasiyici", "mekanik", "elektrik", "koordinasyon", "ruhsat"
]


def _acik_hata(islev: Callable[..., Any]) -> Callable[..., Any]:
    """Ret nedenini ajana olduğu gibi iletir."""

    @wraps(islev)
    def sarili(*args: Any, **kwargs: Any) -> Any:
        try:
            return islev(*args, **kwargs)
        except ArkitraHatasi as hata:
            raise ToolError(str(hata)) from hata

    return sarili


def sunucu_kur(dizin: Path | str, ajan: str) -> MCPServer:
    proje = Proje(dizin)
    aktor = Aktor("ajan", ajan)
    sunucu = MCPServer("arkitra", version=__version__, instructions=YONERGE, log_level="WARNING")

    def arac(ipucu: ToolAnnotations) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        return lambda islev: sunucu.tool(annotations=ipucu)(_acik_hata(islev))

    @arac(OKUR)
    def proje_durumu() -> dict[str, Any]:
        """Bütün aşamaların durumu, engelleri, bekleyen onayları ve açık saha kayıtları."""
        return proje.durum().ozet()

    @arac(OKUR)
    def siradaki_isler() -> dict[str, Any]:
        """Şu anda yapılabilecek işler ve her birinin ajanda mı kişide mi olduğu."""
        return {"isler": proje.durum().siradaki_isler()}

    @arac(OKUR)
    def kural_ara(metin: str) -> dict[str, Any]:
        """Kural paketinde IFC sınıfı, Türkçe ad, kategori kodu veya özellik adıyla arar."""
        return {"sonuclar": kural_deposu().ara(metin), "paketler": kural_deposu().paketler}

    @arac(OKUR)
    def kural_sinif(ifc_sinifi: str) -> dict[str, Any]:
        """Bir IFC sınıfının (ör. IfcWall) zorunlu bilgilerini tablo ve sayfa kaynağıyla verir."""
        return kural_deposu().sinif(ifc_sinifi)

    @arac(YAZAR)
    def teslim_kaydet(asama: Asama, tur: Literal["eskiz", "model", "pafta", "rapor"], dosya: str) -> dict[str, Any]:
        """Proje klasöründeki bir dosyayı aşamanın güncel teslimi olarak kaydeder.

        Yol proje klasörüne göredir. Yeni teslim, aşamanın önceki onayını geçersiz kılar.
        """
        return proje.teslim_et(asama, tur, dosya, aktor)

    @arac(YAZAR)
    def model_denetle(asama: Asama) -> dict[str, Any]:
        """Aşamanın IFC modelini EK-5/EK-6 kural paketine göre denetler ve raporu kaydeder."""
        return proje.denetle(asama, aktor)

    @arac(YAZAR)
    def kontrol_kaydet(asama: Asama, sonuc: Literal["uygun", "sorunlu"], aciklama: str) -> dict[str, Any]:
        """Başkasının hazırladığı aşama için bağımsız kontrol sonucunu kaydeder.

        Açıklamada neye baktığını ve ne bulduğunu yaz. Bu bir onay değildir.
        """
        return proje.kontrol_et(asama, sonuc, aciklama, aktor)

    @arac(OKUR)
    def saha_kayitlari(yalniz_acik: bool = True) -> dict[str, Any]:
        """Şantiyeden gelen soru, uygunsuzluk ve günlük kayıtları."""
        saha = proje.durum().saha.values()
        return {"kayitlar": [s for s in saha if not yalniz_acik or s["durum"] != "kapandi"]}

    @arac(YAZAR)
    def saha_kaydi_ac(
        tur: Literal["soru", "uygunsuzluk", "gunluk"],
        baslik: str,
        aciklama: str,
        eleman_guid: str | None = None,
        foto: str | None = None,
    ) -> dict[str, Any]:
        """Saha kaydı açar; eleman_guid verilirse modeldeki IFC elemanına bağlar."""
        return proje.saha_ac(tur, baslik, aciklama, aktor, eleman_guid, foto)

    @arac(YAZAR)
    def saha_kaydini_yanitla(no: int, metin: str, revizyon_asamasi: Asama | None = None) -> dict[str, Any]:
        """Saha kaydına ofis yanıtı yazar. Proje değişecekse revize edilecek aşamayı belirt."""
        return proje.saha_yanitla(no, metin, aktor, revizyon_asamasi)

    return sunucu
