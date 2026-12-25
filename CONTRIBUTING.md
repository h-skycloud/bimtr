# Katkı rehberi

## Kural satırı incelemek

Kural paketleri `src/arkitra/veri/` altındadır. Mimar veya mühendisseniz bir sınıfı şöyle inceleyebilirsiniz:

1. `arkitra kural IfcWall` ile satırları ve sayfa numaralarını görün.
2. Resmî Gazete'deki ekte aynı tabloyu açıp satırları karşılaştırın.
3. Bulduğunuzu bir issue olarak yazın: sınıf, tablo, sayfa, kaynakta yazan ve pakette yazan.

`kisi_onayi` alanını yalnız incelemeyi yapan kişi kendi adına doldurur. Yapay zekâ ile hazırlanan bir
değişiklikte bu alan boş bırakılır.

## Kod katkısı

```sh
pip install -e ".[gelistirme]"
ruff check .
pytest
```

- Şu üç kuralı gevşeten değişiklik kabul edilmez: ajan onay veremez, hazırlayan kendi işini kontrol edemez,
  içerik değişince onay düşer.
- Kaynağı (belge, tablo, sayfa) olmayan kural eklenmez. Mühendislik değeri tahmin edilmez.
- IFC adları (`IfcWall`, `Pset_*`, `Qto_*`) çevrilmez. Dosya ve değişken adları ASCII yazılır.
- Gerçek proje, kişi veya parsel bilgisi içeren örnek eklenmez.
