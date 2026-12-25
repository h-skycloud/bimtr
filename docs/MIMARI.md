# Mimari

## Parçalar

| Modül | Sorumluluk |
| --- | --- |
| `kayit.py` | Yalnız eklenen, özet zincirli olay kaydı ve süreçler arası kilit |
| `proje.py` | Aşama kapıları, teslim, kontrol, onay, iade ve saha kayıtları |
| `kurallar.py` | Kaynaklı kural paketlerini okuma ve arama |
| `denetim.py` | IFC modelini kural paketine göre denetleme |
| `mcp_sunucu.py` | Ajanların kullandığı araçlar |
| `cli.py` | Kişilerin kullandığı `arkitra` komutu |

Proje verisi, proje klasöründeki `.arkitra/` altında durur: `olaylar.jsonl` ve denetim raporları.
Sunucu veya veritabanı gerekmez.

## Kararlar

**Durum saklanmaz, hesaplanır.** Aşamanın onaylı olup olmadığı her sorguda olaylardan ve diskteki dosyalardan
yeniden bulunur. Böylece bir dosya değiştiğinde onayı ayrıca iptal etmek gerekmez.

**Onay parmak izine bağlıdır.** Parmak izi, aşamanın teslimleri ile bağlı olduğu bütün aşamaları kapsar.
Eskiz değişirse ön projenin, ön proje değişirse ruhsatın onayı düşer.

**Hatalı model gerekçeyle onaylanabilir.** Kural paketi henüz kişi onayından geçmediği için son sözü
denetim aracı değil müellif söyler. Gerekçe kayda geçer.

**Ajanın adı ayardan gelir.** Ajan bir araç çağrısında ad bildirmez. Bu, hazırlayan ve kontrol eden
ayrımının ajanın beyanına dayanmasını önler.

**Çizim uygulaması değildir.** Model; Revit, Archicad, IngeTrazo ya da bir ajan tarafından üretilebilir.
Arkitra ortak dil olarak IFC kullanır.

## Güvenlik sınırı

Arkitra, işbirliği yapan tarafların hatasını ve kural atlamasını önler. Bilgisayarda tam yetkisi olan bir kişi
ya da kısıtsız uçbirim erişimi olan bir ajan kaydı baştan üretebilir. Ajanlara yalnız MCP bağlantısı verin;
hukuken bağlayıcı onay için nitelikli elektronik imza ve idarenin istediği süreç gerekir.
