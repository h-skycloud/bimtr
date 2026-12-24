import json

import pytest
from ornek_model import ornek_model

from bimtr import cli


@pytest.fixture
def bimtr(tmp_path, capsys):
    def calistir(*args):
        kod = cli.main(["--proje", str(tmp_path), *args])
        cikti = capsys.readouterr()
        return kod, cikti.out + cikti.err

    calistir.dizin = tmp_path
    return calistir


def teyit(monkeypatch, yanit):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda _: yanit)


def test_betikten_kisi_eklenemez_ve_onay_verilemez(bimtr, monkeypatch):
    bimtr("kur", "Deneme", "--kisi", "A")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    for komut in (
        ("kisi-ekle", "A", "--rol", "mimar"),
        ("onayla", "eskiz", "--kisi", "A", "--rol", "mimar"),
        ("iade", "eskiz", "--kisi", "A", "--rol", "mimar", "--neden", "x"),
        ("saha-kapat", "1", "--kisi", "A"),
    ):
        kod, cikti = bimtr(*komut)
        assert kod == 1 and "betikten çalıştırılamaz" in cikti


def test_uctan_uca_komutlar(bimtr, monkeypatch):
    assert bimtr("kur", "Deneme", "--kisi", "Ayşe")[0] == 0
    for ad in ("Ayşe", "Işıl"):
        teyit(monkeypatch, ad)
        assert bimtr("kisi-ekle", ad, "--rol", "mimar")[0] == 0
    (bimtr.dizin / "e.txt").write_text("eskiz", encoding="utf-8")
    assert bimtr("teslim", "eskiz", "eskiz", "e.txt", "--kisi", "Ayşe")[0] == 0
    assert bimtr("kontrol", "eskiz", "uygun", "--not", "bakıldı", "--kisi", "Işıl")[0] == 0
    teyit(monkeypatch, "yanlış")
    assert bimtr("onayla", "eskiz", "--kisi", "Işıl", "--rol", "mimar")[0] == 1
    teyit(monkeypatch, "eskiz")
    assert bimtr("onayla", "eskiz", "--kisi", "Işıl", "--rol", "mimar")[0] == 0
    kod, cikti = bimtr("--json", "durum")
    assert json.loads(cikti)["asamalar"][0]["durum"] == "onayli"
    assert "Ön proje" in bimtr("durum")[1]
    assert bimtr("kayit-dogrula") == (0, "Kayıt zinciri sağlam.\n")


def test_tek_dosya_denetimi_cikis_kodu(bimtr):
    yol = bimtr.dizin / "m.ifc"
    model = ornek_model()
    model.write(str(yol))
    assert bimtr("ifc-denetle", str(yol))[0] == 0
    model.by_type("IfcWall")[0].Name = None
    model.write(str(yol))
    kod, cikti = bimtr("ifc-denetle", str(yol))
    assert kod == 2 and "IfcWall Name (1)" in cikti and "Tablo 6.66, s. 107" in cikti


def test_proje_olmayan_klasor(bimtr):
    kod, cikti = bimtr("durum")
    assert kod == 1 and "BIMTR projesi değil" in cikti
