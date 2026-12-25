import json
import subprocess
import sys

import pytest

from arkitra.hatalar import ArkitraHatasi
from arkitra.kayit import Aktor, Kayit

SISTEM = Aktor("sistem", "test")


def test_zincir_saglam(tmp_path):
    kayit = Kayit(tmp_path / "o.jsonl")
    for i in range(3):
        kayit.ekle("deneme", SISTEM, {"i": i, "metin": "İğne ışığı"})
    assert kayit.dogrula() == []
    assert [o["sira"] for o in kayit.oku()] == [1, 2, 3]


@pytest.mark.parametrize("bozma", ["degistir", "sil"])
def test_gecmis_degisirse_gorulur_ve_ustune_yazilmaz(tmp_path, bozma):
    kayit = Kayit(tmp_path / "o.jsonl")
    for i in range(3):
        kayit.ekle("deneme", SISTEM, {"i": i})
    satirlar = kayit.yol.read_text(encoding="utf-8").splitlines()
    if bozma == "sil":
        del satirlar[1]
    else:
        olay = json.loads(satirlar[1])
        olay["veri"]["i"] = 99
        satirlar[1] = json.dumps(olay)
    kayit.yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    assert kayit.dogrula()
    with pytest.raises(ArkitraHatasi, match="bozuk"):
        kayit.ekle("deneme", SISTEM, {})


def test_ayni_anda_yazan_surecler_zinciri_bozmaz(tmp_path):
    kod = (
        "import sys; from pathlib import Path; from arkitra.kayit import Aktor, Kayit\n"
        "k = Kayit(Path(sys.argv[1]))\n"
        "for i in range(15): k.ekle('deneme', Aktor('ajan', sys.argv[2]), {'i': i})\n"
    )
    yol = tmp_path / "o.jsonl"
    surecler = [subprocess.Popen([sys.executable, "-c", kod, str(yol), f"ajan-{n}"]) for n in range(4)]
    assert [s.wait(timeout=60) for s in surecler] == [0] * 4
    kayit = Kayit(yol)
    assert len(kayit.oku()) == 60
    assert kayit.dogrula() == []
