# Arkitra

Yapı projesini eskizden ruhsata ve şantiyeye kadar yöneten ve denetleyen açık kaynak sistem.
İşi yapay zekâ ajanları hazırlar, başka bir ajan ya da kişi kontrol eder, **onayı yalnız mimar ve mühendis verir.**

[English summary](README.en.md)

> **Durum: 0.1, erken geliştirme.** Süreç, denetim ve saha çekirdeği çalışıyor. Masaüstü paneli, ajanın eskizden
> model çizmesi ve tesisat üretmesi henüz yok; [yol haritasında](docs/YOL_HARITASI.md). Gerçek ruhsat
> başvurusunda kullanmayın. Arkitra resmî bir kurumun ürünü değildir.

## Nasıl çalışır

```mermaid
flowchart LR
  A[Tasarım ajanı<br>teslim eder] --> B[Kural denetimi<br>IFC, EK-5 ve EK-6]
  B --> C[Bağımsız kontrol<br>başka ajan veya kişi]
  C --> D{Mimar veya<br>mühendis}
  D -- onay --> E[Sonraki aşama]
  D -- iade --> A
  E --> F[Şantiye]
  F -- saha kaydı --> A
```

Aşamalar: eskiz, ön proje, kesin mimari proje, taşıyıcı sistem, mekanik tesisat, elektrik tesisatı,
koordinasyon ve ruhsat projesi.

| Güvence | Nasıl sağlanıyor |
| --- | --- |
| Ajan onay veremez | Ajanların bağlandığı sunucuda onay, iade ve kayıt kapatma aracı yoktur |
| Kimse kendi işini kontrol edemez | Aşamayı hazırlayanın kontrol kaydı reddedilir |
| Eski onay yeni dosyada geçmez | Onay, dosyaların ve önceki aşamaların SHA-256 özetine bağlıdır |
| Kural uydurulmaz | Her bulgu yönetmeliğin tablo ve sayfa numarasını taşır |
| Geçmiş sessizce değişmez | Olaylar özet zinciriyle bağlıdır, bozuk zincirden durum hesaplanmaz |
| Şantiye ofisten kopmaz | Saha kaydı modeldeki elemana bağlanır; revizyon onaylanmadan kapanmaz |

## Kurulum

Python 3.11 veya üstü gerekir.

```sh
git clone https://github.com/hgbulut/arkitra
cd arkitra
pip install -e .
python ornekler/uctan_uca.py
```

Son komut, kurgusal bir projeyi eskizden ruhsata ve bir saha revizyonuna kadar yürütür.

## Kullanım

```sh
arkitra kur "Örnek Konut" --kisi "Ad Soyad"
arkitra kisi-ekle "Ad Soyad" --rol mimar
arkitra teslim eskiz eskiz eskiz.pdf --kisi "Ad Soyad"
arkitra sirada
arkitra durum
```

`kisi-ekle`, `onayla`, `iade` ve `saha-kapat` kişiden uçbirimde yazılı teyit ister. Bütün komutlar: `arkitra --help`.

Yalnız IFC denetimi için proje kurmak gerekmez:

```sh
arkitra ifc-denetle model.ifc
arkitra kural IfcWall
```

### Ajan bağlama

Arkitra, [MCP](https://modelcontextprotocol.io) destekleyen her ajanla çalışır. Claude Code için:

```sh
claude mcp add arkitra -- arkitra --proje /proje/klasoru sunucu --ajan tasarim-ajani
```

Kontrol eden ajanı ayrı bir bağlantıda başka bir adla (`--ajan kontrol-ajani`) başlatın.
Ajan kendi adını değiştiremez; ad bu ayardan gelir.

## Denetimin kapsamı

Kural paketi, 5 Ağustos 2026 tarihli ve 33331 sayılı Resmî Gazete'de yayımlanan *Mimarlık ve Mühendislik
Projelerinin Dijital Olarak Hazırlanması Hakkında Yönetmelik* eklerinden 19 IFC sınıfını kapsar
(EK-5 Tablo 5.1'in 69 satırının 19'u ve bu sınıfların EK-6 tabloları).

- Satırlar yapay zekâ ile sayfa görüntülerinden okundu; **henüz bir mimar veya mühendis tarafından onaylanmadı.**
- Paket dışındaki sınıflar raporda "denetlenmeyen" olarak listelenir.
- Sıfır hata, modelin yönetmeliğe uygun olduğu anlamına gelmez.
- Aşamalar ve onay rolleri Arkitra'nın tasarım kararıdır, yönetmelik hükmü değildir.
- Onay kaydı elektronik imza değildir ve bilgisayarı tam yetkiyle kullanan birine karşı koruma sağlamaz.

## Katkı

En değerli katkı, kural satırlarının mimar ve mühendislerce kaynağıyla karşılaştırılmasıdır.
Nasıl yapılacağı [CONTRIBUTING.md](CONTRIBUTING.md) içinde. Tasarım kararları: [docs/MIMARI.md](docs/MIMARI.md).

Arkitra, [HGK Studio](https://hgkstudio.com.tr) bünyesinde geliştiriliyor. Lisans: [Apache-2.0](LICENSE).
