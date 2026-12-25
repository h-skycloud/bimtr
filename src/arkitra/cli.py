"""`arkitra` komutu. Kişi onayı gerektiren işlemler yalnız buradan yapılır."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .denetim import ifc_denetle
from .hatalar import ArkitraHatasi
from .kayit import Aktor
from .kurallar import kural_deposu, veri_oku
from .proje import SAHA_TURLERI, Proje

DURUM_ADI = {
    "baslamadi": "başlamadı",
    "hazirlaniyor": "hazırlanıyor",
    "onay_bekliyor": "onay bekliyor",
    "onayli": "onaylı",
    "onay_eskidi": "onay geçersizleşti",
}


def kisiye_sor(aciklama: str, beklenen: str) -> None:
    """Etkileşimli uçbirimde yazılı teyit ister.

    Betikten veya ajandan kazara onay verilmesini önler. Kimlik doğrulama ya da
    e-imza değildir; uçbirimi tam yetkiyle kullanan birini durduramaz.
    """
    if not sys.stdin.isatty():
        raise ArkitraHatasi("Bu işlem bir kişinin uçbirimde teyit etmesini gerektirir; betikten çalıştırılamaz.")
    if input(f"{aciklama}\nTeyit için '{beklenen}' yazın: ").strip() != beklenen:
        raise ArkitraHatasi("Teyit eşleşmedi, işlem yapılmadı.")


def ayristirici() -> argparse.ArgumentParser:
    surec = veri_oku("surec.json")
    asamalar = [a["kimlik"] for a in surec["asamalar"]]
    ana = argparse.ArgumentParser(prog="arkitra", description="Mimar ve mühendis denetiminde BIM süreç yöneticisi.")
    ana.add_argument("--version", action="version", version=f"arkitra {__version__}")
    ana.add_argument("--proje", default=".", help="proje klasörü (varsayılan: bulunulan klasör)")
    ana.add_argument("--json", action="store_true", help="sonucu JSON olarak yaz")
    alt = ana.add_subparsers(dest="komut", required=True, metavar="KOMUT")

    def ekle(ad: str, yardim: str, asama: bool = False, kisi: bool = False) -> argparse.ArgumentParser:
        komut = alt.add_parser(ad, help=yardim, description=yardim)
        if asama:
            komut.add_argument("asama", choices=asamalar)
        if kisi:
            komut.add_argument("--kisi", required=True, help="işlemi yapan kişinin projedeki adı")
        return komut

    k = ekle("kur", "Klasörde yeni bir proje başlatır.", kisi=True)
    k.add_argument("ad")
    k = ekle("kisi-ekle", "Projeye kişi ve rollerini ekler (teyit ister).")
    k.add_argument("ad")
    k.add_argument("--rol", action="append", required=True, choices=list(surec["roller"]))
    ekle("durum", "Aşamaların durumunu gösterir.")
    ekle("sirada", "Şu anda yapılabilecek işleri gösterir.")
    k = ekle("teslim", "Bir dosyayı aşamanın güncel teslimi yapar.", asama=True, kisi=True)
    k.add_argument("tur", choices=list(surec["teslim_turleri"]))
    k.add_argument("dosya")
    ekle("denetle", "Aşamanın modelini denetler ve kayda bağlar.", asama=True, kisi=True)
    k = ekle("ifc-denetle", "Tek bir IFC dosyasını projeden bağımsız denetler; hata varsa 2 döner.")
    k.add_argument("dosya", type=Path)
    k = ekle("kontrol", "Başkasının hazırladığı aşama için bağımsız kontrol yazar.", asama=True, kisi=True)
    k.add_argument("sonuc", choices=["uygun", "sorunlu"])
    k.add_argument("--not", dest="aciklama", required=True)
    k = ekle("onayla", "Aşamayı onaylar (teyit ister).", asama=True, kisi=True)
    k.add_argument("--rol", required=True, choices=list(surec["roller"]))
    k.add_argument("--gerekce", default="", help="denetimde hata varken onaylama gerekçesi")
    k = ekle("iade", "Aşamayı nedeniyle iade eder (teyit ister).", asama=True, kisi=True)
    k.add_argument("--rol", required=True, choices=list(surec["roller"]))
    k.add_argument("--neden", required=True)
    ekle("saha", "Saha kayıtlarını listeler.")
    k = ekle("saha-ac", "Saha kaydı açar.", kisi=True)
    k.add_argument("tur", choices=SAHA_TURLERI)
    k.add_argument("baslik")
    k.add_argument("--aciklama", default="")
    k.add_argument("--guid", help="bağlanacak IFC elemanının GlobalId değeri")
    k.add_argument("--foto")
    k = ekle("saha-yanitla", "Saha kaydına ofis yanıtı yazar.", kisi=True)
    k.add_argument("no", type=int)
    k.add_argument("metin")
    k.add_argument("--revizyon", choices=asamalar, help="yanıt proje değişikliği gerektiriyorsa aşama")
    k = ekle("saha-kapat", "Sahada doğrulanan kaydı kapatır (teyit ister).", kisi=True)
    k.add_argument("no", type=int)
    k.add_argument("--not", dest="aciklama", default="")
    k = ekle("kural", "Kural paketinde arar; tam IFC sınıfı verilirse tablosunu gösterir.")
    k.add_argument("metin")
    ekle("kayit-dogrula", "Olay kaydının zincirini doğrular.")
    k = ekle("sunucu", "Ajanlar için MCP sunucusunu stdio üzerinden başlatır.")
    k.add_argument("--ajan", required=True, help="bu bağlantıyı kullanan ajanın kayıttaki adı")
    return ana


def calistir(a: argparse.Namespace) -> int:
    def kisi() -> Aktor:
        return Aktor("insan", a.kisi)

    if a.komut == "kur":
        Path(a.proje).mkdir(parents=True, exist_ok=True)
        proje = Proje.kur(a.proje, a.ad, kisi())
        return _yaz(a, {"dizin": str(proje.dizin)}, f"Proje kuruldu: {proje.dizin}")
    if a.komut == "kural":
        depo = kural_deposu()
        tam = a.metin.casefold() in (s.casefold() for s in depo.siniflar)
        return _yaz(a, depo.sinif(a.metin) if tam else depo.ara(a.metin))
    if a.komut == "ifc-denetle":
        rapor = ifc_denetle(a.dosya)
        _yaz(a, rapor, _rapor_metni(rapor))
        return 2 if rapor["ozet"]["hata"] else 0

    proje = Proje(a.proje)
    if a.komut == "sunucu":
        from .mcp_sunucu import sunucu_kur

        sunucu_kur(proje.dizin, a.ajan).run("stdio")
        return 0
    if a.komut == "kayit-dogrula":
        sorunlar = proje.kayit.dogrula()
        _yaz(a, {"sorunlar": sorunlar}, "\n".join(sorunlar) or "Kayıt zinciri sağlam.")
        return 1 if sorunlar else 0
    if a.komut == "durum":
        ozet = proje.durum().ozet()
        return _yaz(a, ozet, _durum_metni(ozet))
    if a.komut == "sirada":
        isler = proje.durum().siradaki_isler()
        satirlar = [
            f"[{i['kim']}] {i.get('asama') or 'saha #' + str(i['saha_kaydi'])}: {y}"
            for i in isler for y in i["yapilacaklar"]
        ]
        return _yaz(a, isler, "\n".join(satirlar) or "Bekleyen iş yok.")
    if a.komut == "teslim":
        veri = proje.teslim_et(a.asama, a.tur, a.dosya, kisi())
        return _yaz(a, veri, f"Teslim kaydedildi: {veri['dosya']} ({veri['sha256'][:12]})")
    if a.komut == "denetle":
        rapor = proje.denetle(a.asama, kisi())
        return _yaz(a, rapor, _rapor_metni(rapor))
    if a.komut == "kontrol":
        return _yaz(a, proje.kontrol_et(a.asama, a.sonuc, a.aciklama, kisi()), "Kontrol kaydedildi.")
    if a.komut == "saha":
        kayitlar = list(proje.durum().saha.values())
        return _yaz(a, kayitlar, "\n".join(_saha_satiri(s) for s in kayitlar) or "Saha kaydı yok.")
    if a.komut == "saha-ac":
        veri = proje.saha_ac(a.tur, a.baslik, a.aciklama, kisi(), a.guid, a.foto)
        return _yaz(a, veri, f"Saha kaydı açıldı: #{veri['no']}")
    if a.komut == "saha-yanitla":
        return _yaz(a, proje.saha_yanitla(a.no, a.metin, kisi(), a.revizyon), "Yanıt kaydedildi.")

    # Buradan sonrası kişi teyidi ister.
    if a.komut == "kisi-ekle":
        kisiye_sor(f"{a.ad} projeye eklenecek. Roller: {', '.join(a.rol)}", a.ad)
        proje.kisi_ekle(a.ad, a.rol, Aktor("insan", a.ad))
        return _yaz(a, {"ad": a.ad, "roller": a.rol}, "Kişi eklendi.")
    if a.komut == "onayla":
        kisiye_sor(f"{a.kisi}, '{a.asama}' aşamasını {a.rol} olarak onaylıyor.", a.asama)
        return _yaz(a, proje.onayla(a.asama, a.rol, kisi(), a.gerekce), "Onay kaydedildi.")
    if a.komut == "iade":
        kisiye_sor(f"{a.kisi}, '{a.asama}' aşamasını iade ediyor.", a.asama)
        return _yaz(a, proje.iade_et(a.asama, a.rol, a.neden, kisi()), "İade kaydedildi.")
    if a.komut == "saha-kapat":
        kisiye_sor(f"{a.kisi}, {a.no} numaralı saha kaydını kapatıyor.", str(a.no))
        return _yaz(a, proje.saha_kapat(a.no, a.aciklama, kisi()), "Saha kaydı kapatıldı.")
    raise AssertionError(a.komut)


def _yaz(a: argparse.Namespace, veri: Any, metin: str | None = None) -> int:
    print(metin if metin is not None and not a.json else json.dumps(veri, ensure_ascii=False, indent=2))
    return 0


def _durum_metni(ozet: dict[str, Any]) -> str:
    satirlar = [ozet["proje"], ""]
    for asama in ozet["asamalar"]:
        satirlar.append(f"{asama['ad']:<32}{DURUM_ADI[asama['durum']]}")
        if asama["durum"] not in ("onayli", "baslamadi"):
            satirlar += [f"    - {e}" for e in asama["engeller"]]
        if asama["durum"] == "onay_bekliyor":
            satirlar.append(f"    - Beklenen onay: {', '.join(asama['bekleyen_onaylar'])}")
    if ozet["acik_saha_kayitlari"]:
        satirlar += ["", "Açık saha kayıtları: " + ", ".join(f"#{n}" for n in ozet["acik_saha_kayitlari"])]
    return "\n".join(satirlar)


def _rapor_metni(rapor: dict[str, Any]) -> str:
    ozet = rapor["ozet"]
    satirlar = [
        f"{rapor['dosya']} ({rapor['ifc_semasi']})",
        f"{ozet['hata']} hata, {ozet['uyari']} uyarı, {ozet['insan_kontrolu']} insan kontrolü",
        "",
    ]
    for b in rapor["bulgular"]:
        kaynak = b["kaynak"] or {}
        yer = f"Tablo {kaynak['tablo']}" if "tablo" in kaynak else f"madde {kaynak['madde']}" if kaynak else ""
        sayfa = f", s. {', '.join(map(str, kaynak['sayfalar']))}" if kaynak else ""
        hedef = f"{b['sinif']} {b['oge']}" if b["sinif"] else b["oge"]
        satirlar.append(f"[{b['seviye']}] {hedef} ({b['adet']}): {b['mesaj']}" + (f" [{yer}{sayfa}]" if yer else ""))
    disi = rapor["kapsam"]["paket_disi"]
    if disi:
        satirlar += ["", "Denetlenmeyen sınıflar: " + ", ".join(f"{s} ({n})" for s, n in disi.items())]
    return "\n".join([*satirlar, "", rapor["sinir_notu"]])


def _saha_satiri(s: dict[str, Any]) -> str:
    eleman = f" [{s['eleman']['sinif']} {s['eleman']['guid']}]" if "eleman" in s else ""
    return f"#{s['no']} {s['durum']:<10} {s['tur']:<12} {s['baslik']}{eleman}"


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")
    try:
        return calistir(ayristirici().parse_args(argv))
    except ArkitraHatasi as hata:
        print(f"Hata: {hata}", file=sys.stderr)
        return 1
