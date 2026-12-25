"""Yalnız eklenen, özet zinciriyle bağlı olay kaydı.

Projede olan her şey (teslim, denetim, kontrol, onay, saha kaydı) bu dosyaya bir
satır olarak eklenir; durum her zaman bu satırlardan hesaplanır. Her satır bir
öncekinin özetini taşır, bu yüzden geçmişte yapılan bir değişiklik `dogrula()`
ile görülür. Bu bir elektronik imza değildir: dosyanın tamamını baştan yazan
birini engellemez, yalnız sessiz düzeltmeyi görünür kılar.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .hatalar import ArkitraHatasi

AKTOR_TURLERI = ("insan", "ajan", "sistem")
KILIT_BEKLEME_SN = 10.0


@dataclass(frozen=True)
class Aktor:
    """İşlemi yapan taraf. Ajan adı sunucu ayarından gelir, ajanın kendisinden değil."""

    tur: str
    ad: str

    def __post_init__(self) -> None:
        if self.tur not in AKTOR_TURLERI:
            raise ArkitraHatasi(f"Bilinmeyen aktör türü: {self.tur}")
        if not self.ad.strip():
            raise ArkitraHatasi("Aktör adı boş olamaz.")

    @property
    def anahtar(self) -> str:
        return " ".join(self.ad.split()).casefold()


def ozet(veri: Any) -> str:
    """Sözlük sırasından ve boşluktan bağımsız SHA-256."""
    metin = json.dumps(veri, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


class Kayit:
    def __init__(self, yol: Path) -> None:
        self.yol = yol
        self._kilit_yolu = yol.with_suffix(".kilit")

    def oku(self) -> list[dict[str, Any]]:
        if not self.yol.exists():
            return []
        with self._kilit():
            return self._oku()

    def ekle(self, tur: str, aktor: Aktor, veri: dict[str, Any]) -> dict[str, Any]:
        """Olayı ekler. Bozuk bir zincirin üstüne yazmaz."""
        with self._kilit():
            olaylar = self._oku()
            sorunlar = self.sorunlar(olaylar)
            if sorunlar:
                raise ArkitraHatasi("Olay kaydı bozuk, yazılmadı: " + sorunlar[0])
            olay: dict[str, Any] = {
                "sira": len(olaylar) + 1,
                "zaman": datetime.now(UTC).isoformat(timespec="seconds"),
                "tur": tur,
                "aktor": {"tur": aktor.tur, "ad": aktor.ad},
                "veri": veri,
                "onceki": olaylar[-1]["ozet"] if olaylar else None,
            }
            olay["ozet"] = ozet(olay)
            with self.yol.open("a", encoding="utf-8", newline="\n") as dosya:
                dosya.write(json.dumps(olay, ensure_ascii=False) + "\n")
                dosya.flush()
                os.fsync(dosya.fileno())
            return olay

    def dogrula(self) -> list[str]:
        """Zincirdeki sorunları döndürür; boş liste sağlam demektir."""
        return self.sorunlar(self.oku())

    def _oku(self) -> list[dict[str, Any]]:
        if not self.yol.exists():
            return []
        olaylar = []
        for no, satir in enumerate(self.yol.read_text(encoding="utf-8").splitlines(), 1):
            if not satir.strip():
                continue
            try:
                olaylar.append(json.loads(satir))
            except json.JSONDecodeError as hata:
                raise ArkitraHatasi(f"Olay kaydının {no}. satırı okunamıyor: {hata}") from hata
        return olaylar

    @staticmethod
    def sorunlar(olaylar: list[dict[str, Any]]) -> list[str]:
        sorunlar = []
        onceki = None
        for sira, olay in enumerate(olaylar, 1):
            govde = {k: v for k, v in olay.items() if k != "ozet"}
            if olay.get("sira") != sira:
                sorunlar.append(f"{sira}. olayın sıra numarası {olay.get('sira')}")
            if olay.get("onceki") != onceki:
                sorunlar.append(f"{sira}. olay bir öncekine bağlanmıyor")
            if olay.get("ozet") != ozet(govde):
                sorunlar.append(f"{sira}. olayın içeriği özetiyle uyuşmuyor")
            onceki = olay.get("ozet")
        return sorunlar

    @contextmanager
    def _kilit(self) -> Iterator[None]:
        """Süreçler arası kilit; süreç ölürse işletim sistemi bırakır."""
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        with self._kilit_yolu.open("a+b") as dosya:
            son = time.monotonic() + KILIT_BEKLEME_SN
            while not _kilitle(dosya):
                if time.monotonic() > son:
                    raise ArkitraHatasi("Olay kaydı başka bir süreç tarafından kullanılıyor.")
                time.sleep(0.02)
            try:
                yield
            finally:
                _birak(dosya)


if os.name == "nt":
    import msvcrt

    def _kilitle(dosya: Any) -> bool:
        dosya.seek(0)
        try:
            msvcrt.locking(dosya.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False

    def _birak(dosya: Any) -> None:
        dosya.seek(0)
        msvcrt.locking(dosya.fileno(), msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _kilitle(dosya: Any) -> bool:
        try:
            fcntl.flock(dosya.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def _birak(dosya: Any) -> None:
        fcntl.flock(dosya.fileno(), fcntl.LOCK_UN)
