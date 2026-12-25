# Yol haritası

**Hedef:** Bir yapı projesini eskizden ruhsata ve şantiyeye kadar yürüten açık kaynak sistem. Mimar ve mühendis
tek panelde çalışır, yapay zekâ ajanları aynı kayda bağlanıp işi hazırlar, kararı her zaman kişi verir.

Aşamalar tarihle değil, kabul ölçütüyle biter. Bir aşamanın ölçütü sağlanmadan sonraki aşamanın sürümü çıkmaz.

## Bugün çalışan (0.1)

- Eskizden ruhsata sekiz aşama, bağımsız kontrol ve kişi onayı
- 19 IFC sınıfı için EK-5 ve EK-6 denetimi
- Modele bağlı saha kaydı ve revizyon takibi
- Ajanlar için MCP sunucusu, kişiler için komut satırı

Aşağıdakilerin hiçbiri henüz yoktur.

## Bütünün parçaları

```mermaid
flowchart TB
  K[Mimar, mühendis] --> P[Panel<br>masaüstü uygulaması]
  S[Şantiye] --> T[Telefon ekranı]
  P --> C[Çekirdek<br>aşama, denetim, onay, kayıt]
  T --> C
  A1[Tasarım ajanı] --> M[MCP sunucusu]
  A2[Kontrol ajanı] --> M
  M --> C
  A1 -.-> D[Çizim araçları<br>Revit, Archicad, SketchUp, AutoCAD, IngeTrazo]
  D -.->|IFC, PDF| C
```

| Parça | Durum | Karar |
| --- | --- | --- |
| Çekirdek | Çalışıyor | Python kalır; tek doğru kayıt burasıdır |
| MCP sunucusu | Çalışıyor | Ajanların tek kapısıdır, onay aracı içermez |
| Panel | Yok | Tauri 2 ile yazılır; HGK Studio'nun ATÖLYE masaüstü uygulaması başlangıç alınır |
| Telefon ekranı | Yok | Önce tarayıcıda açılan ekran, internetsiz kayıtla |

ATÖLYE'den alınacaklar: pafta, çizim ve 3B görüntüleyici; belge üstüne işaretli kritik ve sohbet; ajan başlatma.
Alınmayacaklar: öğrenci projeleri, kurum logoları, kişisel referans arşivi ve lisansı uyuşmayan eklentiler.

## 0.2 — Panel

1. Çekirdeğin panele açılan yerel arayüzü ve sürümlü veri sözleşmesi
2. Aşama panosu: ne bekliyor, kimi bekliyor, onayı ne düşürdü
3. IFC modeli ve PDF pafta görüntüleme; denetim bulgusuna tıklayınca elemanın gösterilmesi
4. Belge üstüne işaretli kritik; kritik aşamanın kaydına bağlanır
5. Panelden onay ve iade

**Kabul:** Bir mimar uçbirim açmadan örnek projeyi eskizden ön proje onayına getirir. Aynı bilgisayardaki bir ajan,
MCP üzerinden ya da panelin yerel arayüzünden onay veremez; bu, testle gösterilir.

## 0.3 — Ajan yönetimi

1. Rol tanımları: hazırlayan, kontrol eden, araştıran. Her rolün yetkisi ve göreceği belgeler ayrıdır
2. Panelden ajan bağlama ve başlatma. Claude Code ve Codex ile başlanır; MCP konuşan her ajan bağlanabilir
3. Görev kuyruğu: çekirdeğin "sırada" listesi ajana görev olur, sonuç aynı kayda döner
4. Ajanın ne yaptığını, hangi dosyaya dokunduğunu ve ne harcadığını gösteren çalışma kaydı

**Kabul:** Bir ajan aşamayı hazırlar, başka bir ajan kusuru bulup geri çevirir, düzeltme mimarın önüne gelir.
Kişi yalnız karar anında araya girer.

## 0.4 — Eskizden modele

1. Eskiz, ihtiyaç programı ve arsa verisinin yapılandırılmış brife çevrilmesi; belirsizlikler soru olarak kalır
2. Brieften yan yana plan seçenekleri; mimar birini seçer
3. Seçilen plandan sınıflandırılmış IFC ön modeli: kat, mahal, duvar, açıklık, kapı, pencere, döşeme
4. Modelin kural denetiminden geçirilip bulguların ajan tarafından düzeltilmesi

**Kabul:** İki katlı bir konut eskizinden üretilen IFC, bağımsız bir programda açılır; alanlar brifle uyuşur, kalan
bulgular açıklanmıştır. Model bir mimar tarafından incelenmiştir.

## 0.5 — Taşıyıcı, mekanik ve elektrik

1. EK-5 ve EK-6'nın kalan sınıfları, önce tesisat ve elektrik
2. Disiplin modellerini üst üste koyma ve çakışma denetimi
3. Onaylı mimari modelden tesisat güzergâhı önerisi

Hesap ve boyutlandırma mühendis sorumluluğunda kalır; sistem hesap sonucu uydurmaz, hesap motorunun çıktısını bağlar.

**Kabul:** Bilerek yerleştirilmiş çakışmalar bulunur, ilgili mühendise gider ve revizyon onaylanınca kapanır.

## 0.6 — Ruhsat paketi

1. EK-2 dosya adları, EK-3 mahal kodları, EK-9 kalite formları
2. Paftaların PDF/A çıktısı ve IFC ile tutarlılık denetimi
3. İmar, yangın, erişilebilirlik ve deprem için ayrı kaynaklı kural paketleri; biri eksikse paket bunu söyler

**Kabul:** Gerçek bir projede paket, projeyi yürüten mimar ve mühendislerce elle hazırlananla karşılaştırılır.

## 0.7 — Şantiye

1. Telefondan fotoğraf, konum ve sesli notla saha kaydı; internet yokken biriktirme
2. Kaydın modeldeki elemana ve ilgili paftaya bağlanması
3. Günlük rapor taslağı ve ofise düşen işlerin panelde görünmesi

**Kabul:** İnternetsiz açılan bir kayıt sonradan eşitlenir, ofiste yanıtlanır ve onaylı revizyonla kapanır.

## 1.0 — Gerçek kullanım

En az bir mimarlık ofisi bir projeyi baştan sona yürütür; kurulum paketi, İngilizce arayüz ve kullanım kılavuzu hazırdır.

## Bütün aşamalarda süren işler

- **Kuralların kişi incelemesi.** Eldeki 19 sınıf bir mimar veya mühendisçe kaynağıyla karşılaştırılmadan 0.4
  çıkmaz. Yeni kural paketi de incelenmeden "onaylı" sayılmaz.
- **Süreç şablonları.** Bugün sekiz aşama koda gömülü. 0.2'de şablona çevrilir; böylece ruhsat projesinin yanında
  mimarlık öğrencisinin jüri takvimi veya iç mimari proje de aynı sistemle yürür.
- **Gizlilik.** Proje dosyaları bilgisayarda kalır. Bir ajana ne gönderildiği panelde görünür.
- **Lisans.** Eklenen her parçanın lisansı kaydedilir; Apache-2.0 ile uyuşmayan araç koda alınmaz, dışarıdan çağrılır.

## Sıradaki iş

0.2'nin ilk adımı: çekirdek ile panel arasındaki veri sözleşmesi ve panelden onayın güvenlik tasarımı. Bugün onay
uçbirimde yazılı teyit ister. Panel bu korumayı zayıflatmadan aynı işi yapmalı; tasarım yazılmadan ekran çizilmez.
