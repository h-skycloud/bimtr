"""Proje süreci: teslim, denetim, bağımsız kontrol, kişi onayı ve saha köprüsü.

Değişmez kurallar:

1. Onay, iade ve saha kaydı kapatma yalnız kayıtlı bir kişi tarafından yapılır.
2. Bir aşamayı hazırlayan taraf o aşamanın bağımsız kontrolünü yapamaz.
3. Onay, aşamanın o anki parmak izine bağlıdır. Dosya ya da bağlı olduğu bir
   önceki aşama değişirse onay kendiliğinden geçersiz olur.
"""

from __future__ import annotations

import json
from functools import cached_property
from pathlib import Path
from typing import Any

from .denetim import dosya_ozeti, ifc_ac, ifc_denetle
from .hatalar import ArkitraHatasi
from .kayit import Aktor, Kayit, ozet
from .kurallar import kural_deposu, veri_oku

KLASOR = ".arkitra"
SAHA_TURLERI = ("soru", "uygunsuzluk", "gunluk")
MODEL_ONCELIGI = ("ruhsat", "kesin_proje", "on_proje")
OLAY_TURLERI = (
    "proje_kuruldu", "kisi_eklendi", "teslim", "denetim", "kontrol", "onay", "iade",
    "saha_acildi", "saha_yanit", "saha_kapandi",
)


class Durum:
    """Olay listesinden hesaplanan, salt okunur anlık görüntü."""

    def __init__(self, dizin: Path, olaylar: list[dict[str, Any]], surec: dict[str, Any]) -> None:
        self.dizin = dizin
        self.surec = surec
        self.asamalar = {a["kimlik"]: a for a in surec["asamalar"]}
        self.ad = ""
        self.kisiler: dict[str, dict[str, Any]] = {}
        self.teslimler: dict[str, dict[str, dict[str, Any]]] = {a: {} for a in self.asamalar}
        self.denetimler: dict[tuple[str, str], dict[str, Any]] = {}
        self.kontroller: list[dict[str, Any]] = []
        self.onaylar: list[dict[str, Any]] = []
        self.iadeler: list[dict[str, Any]] = []
        self.saha: dict[int, dict[str, Any]] = {}
        self._izler: dict[str, str] = {}
        self._dosya_sorunlari: dict[str, list[str]] = {}
        for olay in olaylar:
            if olay["tur"] not in OLAY_TURLERI:
                raise ArkitraHatasi(f"Kayıtta bilinmeyen olay türü var: {olay['tur']}. Arkitra sürümü eski olabilir.")
            getattr(self, f"_{olay['tur']}")(olay, olay["veri"])

    # Olay işleyicileri

    def _proje_kuruldu(self, olay: dict, veri: dict) -> None:
        self.ad = veri["ad"]

    def _kisi_eklendi(self, olay: dict, veri: dict) -> None:
        self.kisiler[Aktor("insan", veri["ad"]).anahtar] = veri

    def _teslim(self, olay: dict, veri: dict) -> None:
        self.teslimler[veri["asama"]][veri["tur"]] = {**veri, "aktor": olay["aktor"], "zaman": olay["zaman"]}

    def _denetim(self, olay: dict, veri: dict) -> None:
        self.denetimler[veri["asama"], veri["sha256"]] = veri

    def _kontrol(self, olay: dict, veri: dict) -> None:
        self.kontroller.append({**veri, "aktor": olay["aktor"], "zaman": olay["zaman"]})

    def _onay(self, olay: dict, veri: dict) -> None:
        self.onaylar.append({**veri, "aktor": olay["aktor"], "zaman": olay["zaman"]})

    def _iade(self, olay: dict, veri: dict) -> None:
        self.iadeler.append({**veri, "aktor": olay["aktor"], "zaman": olay["zaman"]})

    def _saha_acildi(self, olay: dict, veri: dict) -> None:
        no = len(self.saha) + 1  # sıradan türetilir; eşzamanlı kayıtlarda da tekildir
        self.saha[no] = {
            **veri, "no": no, "olay": olay["sira"], "durum": "acik",
            "acan": olay["aktor"], "zaman": olay["zaman"], "yanitlar": [],
        }

    def _saha_yanit(self, olay: dict, veri: dict) -> None:
        kayit = self.saha[veri["no"]]
        kayit["yanitlar"].append({**veri, "aktor": olay["aktor"], "zaman": olay["zaman"]})
        kayit["durum"] = "yanitlandi"

    def _saha_kapandi(self, olay: dict, veri: dict) -> None:
        self.saha[veri["no"]].update(durum="kapandi", kapatan=olay["aktor"], kapanis_notu=veri["not"])

    # Hesaplananlar

    def parmak_izi(self, asama: str) -> str:
        """Aşamanın teslimleri ile bağlı olduğu bütün aşamaların ortak özeti."""
        if asama not in self._izler:
            self._izler[asama] = ozet(
                {
                    "teslimler": {t: v["sha256"] for t, v in self.teslimler[asama].items()},
                    "bagimli": {b: self.parmak_izi(b) for b in self.asamalar[asama]["bagimli"]},
                }
            )
        return self._izler[asama]

    def dosya_sorunlari(self, asama: str) -> list[str]:
        if asama not in self._dosya_sorunlari:
            sorunlar = []
            for teslim in self.teslimler[asama].values():
                yol = self.dizin / teslim["dosya"]
                if not yol.is_file():
                    sorunlar.append(f"{teslim['dosya']} yerinde yok.")
                elif dosya_ozeti(yol) != teslim["sha256"]:
                    sorunlar.append(f"{teslim['dosya']} teslimden sonra değişmiş; yeniden teslim edilmeli.")
            self._dosya_sorunlari[asama] = sorunlar
        return self._dosya_sorunlari[asama]

    def denetim(self, asama: str) -> dict[str, Any] | None:
        """Yürürlükteki model ve kural paketi için yapılmış denetim."""
        model = self.teslimler[asama].get("model")
        sonuc = self.denetimler.get((asama, model["sha256"])) if model else None
        return sonuc if sonuc and sonuc["kural_parmak_izi"] == kural_deposu().parmak_izi else None

    def engeller(self, asama: str) -> list[str]:
        """Kişi onayına geçmeden önce giderilmesi gerekenler."""
        tanim = self.asamalar[asama]
        liste = [
            f"Önce '{self.asamalar[b]['ad']}' aşaması onaylanmalı."
            for b in tanim["bagimli"]
            if not self.onayli(b)
        ]
        eksik = [t for t in tanim["teslimler"] if t not in self.teslimler[asama]]
        liste += [f"Teslim eksik: {self.surec['teslim_turleri'][t]}." for t in eksik]
        liste += self.dosya_sorunlari(asama)
        if "model" in self.teslimler[asama] and self.denetim(asama) is None:
            liste.append("Model, yürürlükteki kural paketiyle denetlenmemiş.")
        if eksik:
            return liste

        iz = self.parmak_izi(asama)
        iade = next((i for i in reversed(self.iadeler) if i["asama"] == asama and i["parmak_izi"] == iz), None)
        if iade:
            liste.append(f"{iade['aktor']['ad']} iade etti: {iade['neden']}")
        kontrol = self.son_kontrol(asama)
        if kontrol is None:
            liste.append("Bağımsız kontrol yapılmamış.")
        elif kontrol["sonuc"] == "sorunlu":
            liste.append(f"Bağımsız kontrol sorun bildirdi ({kontrol['aktor']['ad']}): {kontrol['not']}")
        return liste

    def son_kontrol(self, asama: str) -> dict[str, Any] | None:
        iz = self.parmak_izi(asama)
        return next(
            (k for k in reversed(self.kontroller) if k["asama"] == asama and k["parmak_izi"] == iz), None
        )

    def onaylayan_roller(self, asama: str) -> set[str]:
        iz = self.parmak_izi(asama)
        return {o["rol"] for o in self.onaylar if o["asama"] == asama and o["parmak_izi"] == iz}

    def bekleyen_roller(self, asama: str) -> list[str]:
        verilen = self.onaylayan_roller(asama)
        return [r for r in self.asamalar[asama]["onay_rolleri"] if r not in verilen]

    def onayli(self, asama: str) -> bool:
        return not self.bekleyen_roller(asama) and not self.engeller(asama)

    def asama_durumu(self, asama: str) -> str:
        if self.onayli(asama):
            return "onayli"
        if any(o["asama"] == asama for o in self.onaylar) and not self.onaylayan_roller(asama):
            return "onay_eskidi"
        if not self.teslimler[asama]:
            return "baslamadi"
        return "hazirlaniyor" if self.engeller(asama) else "onay_bekliyor"

    def ozet(self) -> dict[str, Any]:
        roller = self.surec["roller"]
        asamalar = []
        for kimlik, tanim in self.asamalar.items():
            denetim = self.denetim(kimlik)
            asamalar.append(
                {
                    "asama": kimlik,
                    "ad": tanim["ad"],
                    "durum": self.asama_durumu(kimlik),
                    "engeller": self.engeller(kimlik),
                    "bekleyen_onaylar": [roller[r] for r in self.bekleyen_roller(kimlik)],
                    "denetim": denetim["ozet"] if denetim else None,
                }
            )
        return {
            "proje": self.ad,
            "asamalar": asamalar,
            "acik_saha_kayitlari": [s["no"] for s in self.saha.values() if s["durum"] != "kapandi"],
        }

    def siradaki_isler(self) -> list[dict[str, Any]]:
        """Şu anda üzerinde çalışılabilecek işler ve kimin yapacağı."""
        isler = []
        for kimlik, tanim in self.asamalar.items():
            if self.onayli(kimlik) or not all(self.onayli(b) for b in tanim["bagimli"]):
                continue
            engeller = self.engeller(kimlik)
            if engeller:
                isler.append({"asama": kimlik, "kim": "ajan veya ekip", "yapilacaklar": engeller})
            else:
                roller = [self.surec["roller"][r] for r in self.bekleyen_roller(kimlik)]
                isler.append(
                    {"asama": kimlik, "kim": "kişi", "yapilacaklar": [f"Onay bekleniyor: {', '.join(roller)}."]}
                )
        for kayit in self.saha.values():
            if kayit["durum"] == "acik" and kayit["tur"] != "gunluk":
                isler.append(
                    {"saha_kaydi": kayit["no"], "kim": "ajan veya ekip",
                     "yapilacaklar": [f"Ofis yanıtı bekliyor: {kayit['baslik']}"]}
                )
            elif kayit["durum"] == "yanitlandi":
                isler.append(
                    {"saha_kaydi": kayit["no"], "kim": "kişi",
                     "yapilacaklar": [f"Sahada doğrulanıp kapatılacak: {kayit['baslik']}"]}
                )
        return isler


class Proje:
    """Bir proje klasörü üzerindeki işlemler. Her işlem durumu kayıttan yeniden okur."""

    def __init__(self, dizin: Path | str) -> None:
        self.dizin = Path(dizin).resolve()
        self.kayit = Kayit(self.dizin / KLASOR / "olaylar.jsonl")
        if not self.kayit.yol.exists():
            raise ArkitraHatasi(f"{self.dizin} bir Arkitra projesi değil. Önce `arkitra kur` çalıştırın.")

    @classmethod
    def kur(cls, dizin: Path | str, ad: str, aktor: Aktor) -> Proje:
        yol = Path(dizin).resolve()
        if not ad.strip():
            raise ArkitraHatasi("Proje adı boş olamaz.")
        kayit = Kayit(yol / KLASOR / "olaylar.jsonl")
        if kayit.yol.exists():
            raise ArkitraHatasi(f"{yol} içinde zaten bir Arkitra projesi var.")
        kayit.ekle("proje_kuruldu", aktor, {"ad": ad.strip(), "surec_surumu": veri_oku("surec.json")["surum"]})
        return cls(yol)

    @cached_property
    def surec(self) -> dict[str, Any]:
        return veri_oku("surec.json")

    def durum(self) -> Durum:
        olaylar = self.kayit.oku()
        sorunlar = self.kayit.sorunlar(olaylar)
        if sorunlar:
            raise ArkitraHatasi("Olay kaydı değiştirilmiş; durum hesaplanmadı:\n- " + "\n- ".join(sorunlar))
        return Durum(self.dizin, olaylar, self.surec)

    # Ajanların da yapabildiği işlemler

    def teslim_et(self, asama: str, tur: str, dosya: str, aktor: Aktor) -> dict[str, Any]:
        tanim = self._asama(asama)
        if tur not in tanim["teslimler"]:
            raise ArkitraHatasi(f"'{tanim['ad']}' için geçerli teslim türleri: {', '.join(tanim['teslimler'])}")
        self._aktor_denetle(aktor)
        yol = self._icerideki_dosya(dosya)
        if tur == "model":
            ifc_ac(yol)
        veri = {
            "asama": asama,
            "tur": tur,
            "dosya": yol.relative_to(self.dizin).as_posix(),
            "sha256": dosya_ozeti(yol),
            "boyut": yol.stat().st_size,
        }
        self.kayit.ekle("teslim", aktor, veri)
        return veri

    def denetle(self, asama: str, aktor: Aktor) -> dict[str, Any]:
        """Aşamanın modelini denetler, raporu yazar ve sonucu kayda bağlar."""
        self._asama(asama)
        self._aktor_denetle(aktor)
        durum = self.durum()
        model = durum.teslimler[asama].get("model")
        if model is None:
            raise ArkitraHatasi("Bu aşamada teslim edilmiş bir model yok.")
        if durum.dosya_sorunlari(asama):
            raise ArkitraHatasi(" ".join(durum.dosya_sorunlari(asama)))
        rapor = ifc_denetle(self.dizin / model["dosya"])
        yol = self.dizin / KLASOR / "raporlar" / f"{asama}-{rapor['sha256'][:12]}.json"
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(json.dumps(rapor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        self.kayit.ekle(
            "denetim",
            aktor,
            {
                "asama": asama,
                "sha256": rapor["sha256"],
                "kural_parmak_izi": rapor["kural_parmak_izi"],
                "ozet": rapor["ozet"],
                "rapor": yol.relative_to(self.dizin).as_posix(),
                "rapor_ozeti": ozet(rapor),
            },
        )
        return rapor

    def kontrol_et(self, asama: str, sonuc: str, aciklama: str, aktor: Aktor) -> dict[str, Any]:
        """İkinci göz: teslimi hazırlayandan farklı bir kişi veya ajan yapar."""
        self._asama(asama)
        self._aktor_denetle(aktor)
        if sonuc not in ("uygun", "sorunlu"):
            raise ArkitraHatasi("Kontrol sonucu 'uygun' veya 'sorunlu' olmalı.")
        if not aciklama.strip():
            raise ArkitraHatasi("Neyin kontrol edildiğini yazın.")
        durum = self.durum()
        if not durum.teslimler[asama]:
            raise ArkitraHatasi("Bu aşamada kontrol edilecek bir teslim yok.")
        hazirlayanlar = {Aktor(**t["aktor"]).anahtar for t in durum.teslimler[asama].values()}
        if aktor.anahtar in hazirlayanlar:
            raise ArkitraHatasi(f"{aktor.ad} bu aşamayı hazırladı; kontrolü başka biri yapmalı.")
        veri = {"asama": asama, "parmak_izi": durum.parmak_izi(asama), "sonuc": sonuc, "not": aciklama.strip()}
        self.kayit.ekle("kontrol", aktor, veri)
        return veri

    def saha_ac(
        self, tur: str, baslik: str, aciklama: str, aktor: Aktor, guid: str | None = None, foto: str | None = None
    ) -> dict[str, Any]:
        """Saha sorusu, uygunsuzluk veya günlük; istenirse modeldeki elemana bağlanır."""
        if tur not in SAHA_TURLERI:
            raise ArkitraHatasi(f"Saha kaydı türü şunlardan biri olmalı: {', '.join(SAHA_TURLERI)}")
        if not baslik.strip():
            raise ArkitraHatasi("Saha kaydının başlığı boş olamaz.")
        self._aktor_denetle(aktor)
        durum = self.durum()
        veri: dict[str, Any] = {
            "tur": tur,
            "baslik": baslik.strip(),
            "aciklama": aciklama.strip(),
            "ruhsat_onayli": durum.onayli("ruhsat"),
        }
        if guid:
            veri["eleman"] = self._elemani_bul(durum, guid)
        if foto:
            yol = self._icerideki_dosya(foto)
            veri["foto"] = {"dosya": yol.relative_to(self.dizin).as_posix(), "sha256": dosya_ozeti(yol)}
        olay = self.kayit.ekle("saha_acildi", aktor, veri)
        return next(s for s in self.durum().saha.values() if s["olay"] == olay["sira"])

    def saha_yanitla(
        self, no: int, metin: str, aktor: Aktor, revizyon_asamasi: str | None = None
    ) -> dict[str, Any]:
        """Ofis yanıtı. Proje değişecekse hangi aşamanın revize edileceği de yazılır."""
        self._aktor_denetle(aktor)
        durum = self.durum()
        self._acik_saha(durum, no)
        if not metin.strip():
            raise ArkitraHatasi("Yanıt boş olamaz.")
        veri: dict[str, Any] = {"no": no, "metin": metin.strip()}
        if revizyon_asamasi:
            self._asama(revizyon_asamasi)
            veri["revizyon"] = {"asama": revizyon_asamasi, "parmak_izi": durum.parmak_izi(revizyon_asamasi)}
        self.kayit.ekle("saha_yanit", aktor, veri)
        return veri

    # Yalnız kişilerin yapabildiği işlemler

    def kisi_ekle(self, ad: str, roller: list[str], aktor: Aktor) -> None:
        self._insan_olmali(aktor)
        gecersiz = [r for r in roller if r not in self.surec["roller"]]
        if gecersiz or not roller:
            raise ArkitraHatasi(f"Geçerli roller: {', '.join(self.surec['roller'])}")
        self.kayit.ekle("kisi_eklendi", aktor, {"ad": Aktor("insan", ad).ad.strip(), "roller": roller})

    def onayla(self, asama: str, rol: str, aktor: Aktor, gerekce: str = "") -> dict[str, Any]:
        tanim = self._asama(asama)
        durum = self.durum()
        self._rolu_olmali(durum, aktor, rol)
        if rol not in tanim["onay_rolleri"]:
            raise ArkitraHatasi(f"'{tanim['ad']}' onayı şu rollerden beklenir: {', '.join(tanim['onay_rolleri'])}")
        engeller = durum.engeller(asama)
        if engeller:
            raise ArkitraHatasi("Onaya hazır değil:\n- " + "\n- ".join(engeller))
        if rol not in durum.bekleyen_roller(asama):
            raise ArkitraHatasi("Bu rol, aşamanın bu hâlini zaten onaylamış.")
        denetim = durum.denetim(asama)
        if denetim and denetim["ozet"]["hata"] and not gerekce.strip():
            raise ArkitraHatasi(
                f"Denetimde {denetim['ozet']['hata']} hata var ({denetim['rapor']}). "
                "Yine de onaylamak için gerekçe yazın."
            )
        veri = {
            "asama": asama,
            "rol": rol,
            "parmak_izi": durum.parmak_izi(asama),
            "denetim": denetim["ozet"] if denetim else None,
            "gerekce": gerekce.strip(),
        }
        self.kayit.ekle("onay", aktor, veri)
        return veri

    def iade_et(self, asama: str, rol: str, neden: str, aktor: Aktor) -> dict[str, Any]:
        tanim = self._asama(asama)
        durum = self.durum()
        self._rolu_olmali(durum, aktor, rol)
        if rol not in tanim["onay_rolleri"]:
            roller = ", ".join(tanim["onay_rolleri"])
            raise ArkitraHatasi(f"'{tanim['ad']}' aşamasını şu roller iade edebilir: {roller}")
        if not durum.teslimler[asama]:
            raise ArkitraHatasi("Bu aşamada iade edilecek bir teslim yok.")
        if not neden.strip():
            raise ArkitraHatasi("İade nedeni boş olamaz.")
        veri = {"asama": asama, "rol": rol, "parmak_izi": durum.parmak_izi(asama), "neden": neden.strip()}
        self.kayit.ekle("iade", aktor, veri)
        return veri

    def saha_kapat(self, no: int, aciklama: str, aktor: Aktor) -> dict[str, Any]:
        """Revizyon istenmişse, ancak yeni proje onaylandıktan sonra kapanır."""
        durum = self.durum()
        self._kayitli_kisi(durum, aktor)
        kayit = self._acik_saha(durum, no)
        if kayit["tur"] != "gunluk" and not kayit["yanitlar"]:
            raise ArkitraHatasi("Ofis yanıtı olmayan kayıt kapatılamaz.")
        for yanit in kayit["yanitlar"]:
            revizyon = yanit.get("revizyon")
            if not revizyon:
                continue
            asama = revizyon["asama"]
            if durum.parmak_izi(asama) == revizyon["parmak_izi"] or not durum.onayli(asama):
                raise ArkitraHatasi(
                    f"'{durum.asamalar[asama]['ad']}' revizyonu teslim edilip onaylanmadan kapatılamaz."
                )
        veri = {"no": no, "not": aciklama.strip()}
        self.kayit.ekle("saha_kapandi", aktor, veri)
        return veri

    # Yardımcılar

    def _asama(self, kimlik: str) -> dict[str, Any]:
        for asama in self.surec["asamalar"]:
            if asama["kimlik"] == kimlik:
                return asama
        raise ArkitraHatasi(f"Aşama yok: {kimlik}. Aşamalar: {', '.join(a['kimlik'] for a in self.surec['asamalar'])}")

    def _icerideki_dosya(self, dosya: str) -> Path:
        """Ajanın proje klasörü dışındaki dosyalara uzanmasını engeller."""
        yol = (self.dizin / dosya).resolve()
        if not yol.is_relative_to(self.dizin) or yol.is_relative_to(self.dizin / KLASOR):
            raise ArkitraHatasi("Dosya proje klasörünün içinde olmalı.")
        if not yol.is_file():
            raise ArkitraHatasi(f"Dosya bulunamadı: {dosya}")
        return yol

    @staticmethod
    def _insan_olmali(aktor: Aktor) -> None:
        if aktor.tur != "insan":
            raise ArkitraHatasi("Bu işlemi yalnız bir kişi yapabilir; ajanlar onay veremez.")

    def _aktor_denetle(self, aktor: Aktor) -> None:
        if aktor.tur == "insan":
            self._kayitli_kisi(self.durum(), aktor)

    def _kayitli_kisi(self, durum: Durum, aktor: Aktor) -> dict[str, Any]:
        self._insan_olmali(aktor)
        kisi = durum.kisiler.get(aktor.anahtar)
        if kisi is None:
            raise ArkitraHatasi(f"{aktor.ad} projede kayıtlı değil. Önce `arkitra kisi-ekle` ile ekleyin.")
        return kisi

    def _rolu_olmali(self, durum: Durum, aktor: Aktor, rol: str) -> None:
        if rol not in self._kayitli_kisi(durum, aktor)["roller"]:
            raise ArkitraHatasi(f"{aktor.ad} projede '{rol}' rolüyle kayıtlı değil.")

    @staticmethod
    def _acik_saha(durum: Durum, no: int) -> dict[str, Any]:
        kayit = durum.saha.get(no)
        if kayit is None:
            raise ArkitraHatasi(f"{no} numaralı saha kaydı yok.")
        if kayit["durum"] == "kapandi":
            raise ArkitraHatasi(f"{no} numaralı saha kaydı kapalı.")
        return kayit

    def _elemani_bul(self, durum: Durum, guid: str) -> dict[str, Any]:
        for asama in MODEL_ONCELIGI:
            model = durum.teslimler[asama].get("model")
            if not model:
                continue
            if durum.dosya_sorunlari(asama):
                raise ArkitraHatasi(" ".join(durum.dosya_sorunlari(asama)))
            try:
                eleman = ifc_ac(self.dizin / model["dosya"]).by_guid(guid)
            except RuntimeError:
                raise ArkitraHatasi(f"{guid} kimlikli eleman '{durum.asamalar[asama]['ad']}' modelinde yok.") from None
            return {
                "guid": guid,
                "sinif": eleman.is_a(),
                "ad": getattr(eleman, "Name", None),
                "asama": asama,
                "model_sha256": model["sha256"],
            }
        raise ArkitraHatasi("Eleman bağlanacak bir mimari model henüz teslim edilmemiş.")
