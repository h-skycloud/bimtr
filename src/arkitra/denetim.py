"""IFC modelini kaynaklı kural paketlerine göre denetler.

Üç sonuç seviyesi vardır:

- ``hata``: tabloda koşulsuz istenen bilgi yok veya izin verilen değerlerin dışında.
- ``uyari``: denetimin güvenilirliğini etkileyen durum (ör. farklı IFC şeması).
- ``insan_kontrolu``: kural koşullu ya da alternatifli; kararı müellif verir.

Denetim yalnız kural paketindeki sınıflara bakar. Paket dışında kalan sınıflar
raporda ayrıca sayılır; sıfır hata "yönetmeliğe uygun" demek değildir.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as eleman_araci

from .hatalar import ArkitraHatasi
from .kurallar import KuralDeposu, kural_deposu, oge_adi

GUID_SINIRI = 20
SINIR_NOTU = (
    "Bu rapor yalnız kural paketindeki sınıf ve satırları denetler. Sıfır hata, modelin "
    "yönetmeliğe uygun olduğu anlamına gelmez; mesleki inceleme ve idare onayının yerine geçmez."
)


def dosya_ozeti(yol: Path) -> str:
    with yol.open("rb") as dosya:
        return hashlib.file_digest(dosya, "sha256").hexdigest()


def ifc_ac(yol: Path) -> ifcopenshell.file:
    if yol.suffix.casefold() != ".ifc":
        raise ArkitraHatasi(f"IFC dosyası bekleniyordu: {yol.name}")
    try:
        return ifcopenshell.open(str(yol))
    except Exception as hata:  # ifcopenshell sürüme göre farklı hata türleri veriyor
        raise ArkitraHatasi(f"{yol.name} IFC olarak açılamadı: {hata}") from hata


def ifc_denetle(yol: Path, kurallar: KuralDeposu | None = None) -> dict[str, Any]:
    kurallar = kurallar or kural_deposu()
    model = ifc_ac(yol)
    bulgular: list[dict[str, Any]] = []

    if model.schema != "IFC4X3":
        bulgular.append(
            {
                "seviye": "uyari",
                "sinif": None,
                "oge": "IFC şeması",
                "sorun": "farkli_sema",
                "adet": 1,
                "mesaj": f"Model {model.schema}; EK-5 madde 5.4 sınıfları IFC 4.3'e göre düzenler.",
                "guidler": [],
                "kaynak": {"belge": kurallar.ek5["paket"]["kaynak_belge"], "madde": "5.4", "sayfalar": [29]},
            }
        )

    denetlenen: dict[str, int] = {}
    for ifc in kurallar.siniflar:
        elemanlar = _siniftakiler(model, ifc)
        if elemanlar:
            denetlenen[ifc] = len(elemanlar)
            bulgular.extend(_sinifi_denetle(ifc, elemanlar, kurallar))

    if not denetlenen:
        bulgular.append(
            {
                "seviye": "hata",
                "sinif": None,
                "oge": "Model içeriği",
                "sorun": "kapsamda_eleman_yok",
                "adet": 1,
                "mesaj": "Modelde kural paketinin kapsadığı hiçbir sınıf yok; denetlenecek bir şey bulunamadı.",
                "guidler": [],
                "kaynak": None,
            }
        )

    paket_disi = Counter(
        e.is_a() for e in model.by_type("IfcProduct") if not any(e.is_a(s) for s in denetlenen)
    )
    sayim = Counter(b["seviye"] for b in bulgular)
    return {
        "sema": "arkitra-denetim/1",
        "dosya": yol.name,
        "sha256": dosya_ozeti(yol),
        "ifc_semasi": model.schema,
        "kurallar": kurallar.paketler,
        "kural_parmak_izi": kurallar.parmak_izi,
        "kapsam": {"denetlenen": denetlenen, "paket_disi": dict(sorted(paket_disi.items()))},
        "ozet": {s: sayim.get(s, 0) for s in ("hata", "uyari", "insan_kontrolu")},
        "bulgular": bulgular,
        "sinir_notu": SINIR_NOTU,
    }


def _siniftakiler(model: ifcopenshell.file, ifc: str) -> list[Any]:
    try:
        return list(model.by_type(ifc))
    except RuntimeError:  # sınıf bu IFC şemasında tanımlı değil
        return []


def _sinifi_denetle(ifc: str, elemanlar: list[Any], kurallar: KuralDeposu) -> list[dict[str, Any]]:
    tablo = kurallar.tablo(ifc)
    satirlar = [*tablo["oznitelikler"], *tablo["ozellikler"]]
    toplanan: dict[tuple[str, str], dict[str, Any]] = {}

    for eleman in elemanlar:
        setler = eleman_araci.get_psets(eleman)
        for satir in satirlar:
            sonuc = _satiri_denetle(eleman, setler, satir, tablo)
            if sonuc is None:
                continue
            sorun, seviye, mesaj = sonuc
            bulgu = toplanan.setdefault(
                (oge_adi(satir), sorun),
                {
                    "seviye": seviye,
                    "sinif": ifc,
                    "oge": oge_adi(satir),
                    "sorun": sorun,
                    "adet": 0,
                    "mesaj": mesaj,
                    "guidler": [],
                    "kaynak": kurallar.kaynak(ifc),
                },
            )
            bulgu["adet"] += 1
            if len(bulgu["guidler"]) < GUID_SINIRI:
                bulgu["guidler"].append(eleman.GlobalId)
            if "dipnot" in satir:
                bulgu["dipnot"] = kurallar.dipnot(satir["dipnot"])
    return list(toplanan.values())


def _satiri_denetle(
    eleman: Any, setler: dict[str, Any], satir: dict[str, Any], tablo: dict[str, Any]
) -> tuple[str, str, str] | None:
    """Satır karşılanıyorsa None, değilse (sorun, seviye, mesaj)."""
    if "set" in satir:
        deger = setler.get(satir["set"], {}).get(satir["ad"])
    else:
        deger = _oznitelik(eleman, satir["ad"])

    if _bos(deger):
        if "kosul" in satir:
            return "eksik", "insan_kontrolu", f"Koşullu bilgi girilmemiş. Koşul: {satir['kosul']}"
        if satir.get("dipnot") == "kaplama_alternatifi":
            return "eksik", "insan_kontrolu", "Bilgi burada yok; alternatif yöntemle verilmiş olabilir."
        return "eksik", "hata", "Zorunlu bilgi girilmemiş."

    izinli = satir.get("izinli_degerler")
    if izinli and str(deger) not in izinli:
        return "gecersiz_deger", "hata", f"İzin verilen değerler: {', '.join(izinli)}"

    if satir["ad"] == "PredefinedType" and tablo["on_tanimli_tipler"]:
        if _tip_adi(deger) not in {_tip_adi(t) for t in tablo["on_tanimli_tipler"]}:
            return "gecersiz_deger", "hata", "Değer, tablodaki ön tanımlı tipler arasında değil."

    if satir.get("dipnot") == "malzeme_bicimi" and not all("_" in ad for ad in deger):
        return "bicim", "insan_kontrolu", "Malzeme adı 'Malzeme İsmi_Dayanım' biçiminde görünmüyor."
    return None


def _oznitelik(eleman: Any, ad: str) -> Any:
    if ad == "PredefinedType":
        return _on_tanimli_tip(eleman)
    if ad == "Material":
        return [m.Name for m in eleman_araci.get_materials(eleman) if not _bos(getattr(m, "Name", None))]
    if ad.startswith("MaterialLayer."):
        return _katman_degerleri(eleman, ad.partition(".")[2])
    return getattr(eleman, ad, None)


def _on_tanimli_tip(eleman: Any) -> str | None:
    """IFC'de tip nesnesi değeri taşıyorsa örnekteki alan boş kalabilir."""
    deger = getattr(eleman, "PredefinedType", None)
    if deger in (None, "NOTDEFINED"):
        tip = eleman_araci.get_type(eleman)
        tip_degeri = getattr(tip, "PredefinedType", None) if tip else None
        if tip_degeri and (deger is None or tip_degeri != "NOTDEFINED"):
            return tip_degeri
    return deger


def _katman_degerleri(eleman: Any, alan: str) -> list[Any]:
    malzeme = eleman_araci.get_material(eleman, should_skip_usage=True)
    if malzeme is None or not malzeme.is_a("IfcMaterialLayerSet"):
        return []
    if alan == "Material":
        return [k.Material.Name for k in malzeme.MaterialLayers if k.Material and not _bos(k.Material.Name)]
    return [k.LayerThickness for k in malzeme.MaterialLayers if k.LayerThickness is not None]


def _tip_adi(deger: str) -> str:
    """Kaynakta 'HAND RAIL' gibi basılan adları IFC değeriyle karşılaştırılabilir yapar."""
    return "".join(h for h in str(deger).upper() if h.isalnum())


def _bos(deger: Any) -> bool:
    if isinstance(deger, str):
        return not deger.strip()
    return deger is None or (isinstance(deger, (list, tuple, dict)) and not deger)
