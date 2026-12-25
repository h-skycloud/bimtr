from pathlib import Path

import pytest
from ornek_model import ornek_model

from arkitra.kayit import Aktor
from arkitra.proje import Proje

MIMAR = Aktor("insan", "Deneme Mimar")
AJAN = Aktor("ajan", "tasarim-ajani")
IKINCI = Aktor("ajan", "kontrol-ajani")


@pytest.fixture
def proje(tmp_path: Path) -> Proje:
    p = Proje.kur(tmp_path, "Deneme", MIMAR)
    p.kisi_ekle(MIMAR.ad, ["mimar"], MIMAR)
    return p


@pytest.fixture
def on_projede(proje: Proje) -> Proje:
    """Eskizi onaylı, ön proje modeli teslim edilip denetlenmiş proje."""
    (proje.dizin / "eskiz.txt").write_text("eskiz", encoding="utf-8")
    proje.teslim_et("eskiz", "eskiz", "eskiz.txt", AJAN)
    proje.kontrol_et("eskiz", "uygun", "bakıldı", IKINCI)
    proje.onayla("eskiz", "mimar", MIMAR)
    ornek_model().write(str(proje.dizin / "model.ifc"))
    proje.teslim_et("on_proje", "model", "model.ifc", AJAN)
    proje.denetle("on_proje", AJAN)
    return proje
