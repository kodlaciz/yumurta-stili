# Ölçüm araçları

Repodaki raporlar (`analiz/*.md`) 10 referans Short'un ölçümüyle yazıldı ama ölçüm scriptleri repoda yoktu. Bu klasör o boşluğu dolduruyor: **herhangi bir nişte** referans videoları indirip aynı yöntemle ölçebilir, kendi videonu onlarla karşılaştırabilirsin.

Claude'a resim değil **sayı** gider. 40 sn'lik bir videonun bütün ölçümü birkaç yüz token tutar. Gözle bakmak gerektiğinde `kolaj.py` tek resimde ~900 token harcar.

| Araç | Ne yapar |
|---|---|
| `referans_indir.py` | yt-dlp ile Shorts indirir: **orijinal** ses kanalını seçer (otomatik dublajları atlar), altyazıyı ve izlenme / beğeni bilgisini kaydeder, `--olc` ile hepsini ölçer |
| `olc.py` | Bir videoyu kare kare ölçer: kanca, kesmeler, kamera, dönme, ışık, renk, renk aileleri, titreme, ses yüksekliği; `--metin` ile konuşma hızı ve ilk cümle |
| `karsilastir.py` | Bir ölçümü referans setiyle karşılaştırır: aralık dışındaki ölçüler + kanca / tempo kuralları, Markdown rapor |
| `kolaj.py` | Kancanın ilk saniyeleri ve her planın başından küçük bir kontrol kolajı, token tahminiyle |

## Kurulum

```bash
pip install -r requirements.txt
```
`ffmpeg` gerekli. `--metin` için ayrıca `pip install faster-whisper`.

## Yeni bir niş: baştan sona

```bash
# 1. linkler.txt: nişindeki en çok izlenen 10–20 Short, her satıra bir link
python analiz/araclar/referans_indir.py bilim linkler.txt --olc --metin

# 2. kendi videonu ölç
python analiz/araclar/olc.py stories/<ad>/out/<ad>.mp4 --ad <ad> --metin

# 3. karşılaştır
python analiz/araclar/karsilastir.py analiz/olcum/<ad>.json --ref analiz/olcum/bilim/ --cikti analiz/olcum/<ad>.md

# 4. gözle bak (ucuz)
python analiz/araclar/kolaj.py stories/<ad>/out/<ad>.mp4 --olcum analiz/olcum/<ad>.json
```

İndirilen videolar `referans_video/` klasörüne gider ve git'e girmez. Ölçümler (`analiz/olcum/`) yalnızca sayıdır, repoda tutulabilir. Referansları yalnızca ölçüm için kullan, yeniden yayınlama.

## Doğrulama: İs Odası

Araç, örnek video `ornek/is-odasi.mp4` üzerinde çalıştırıldı (14 sn) ve repodaki elle ölçülmüş değerlerle (`analiz/veri/*_is-odasi.json`) karşılaştırıldı:

| Ölçü | Repodaki değer | `olc.py` | |
|---|---|---|---|
| Kameranın durduğu kareler % | 1,84 | 1,76 | ✅ |
| Yana kayma kareleri % | 84,8 | 80,6 | ✅ |
| İtme hızı (%/kare) | 0,282 | 0,316 | ✅ |
| Orta parlaklık | 0,309 | 0,279 | ✅ |
| Koyu tonlar (p5) | 0,11 | 0,101 | ✅ |
| Renk yoğunluğu C* p90 | 47,4 | 46,9 | ✅ |
| Kontrast | 0,72 | 0,66 | ✅ |
| Işık kaynağı görünen kareler % | 76,9 | 67,8 | ≈ |
| Titreyen piksel % | 1,23 | 1,37 | ✅ |
| Dönme hızı p90 (°/kare) | 0,104 | 0,128 | ✅ |
| Dönme açısı p50 (°) | 4,0 | 3,6 | ✅ |
| 10 sn'de dönme hareketi | 1,76 | 3,05 | ≈ |
| Parlak piksel % | 3,36 | 8,63 | ✗ |
| Sıcak + soğuk aynı karede % | 19,2 | 66,4 | ✗ |

**Önemli:** ✗ olanlar ve renk aileleri (ton), orijinal yazarın yayınlanmamış yöntemindeki eşiklere bağlı. Bu yüzden `karsilastir.py`'yi repodaki r01–r10 verisiyle (varsayılan) kullanırken bu ölçülerdeki ⚠️ uyarıları yöntem farkı olabilir. Güvenilir karşılaştırma için referansları da **aynı araçla** ölç (`referans_indir.py --olc`, sonra `--ref analiz/olcum/<nis>/`).

## Kanca ve tempo kuralları

`karsilastir.py` her videoda şunları kontrol eder (eşikler `kanca_kurallari()` içinde, nişine göre değiştir):

- İlk 5 sn'de en az 3 ayrı görüntü
- İlk saniyede kamera hareketli
- Kamera neredeyse hiç durmuyor (sabit < %7)
- En uzun plan < 25 sn
- Saniyede ≥ 0,3 belirgin görüntü değişimi
- `--metin` ile: konuşma 2,4–3,2 kelime/sn, ilk kelime 0,5 sn içinde, ilk cümle ≤ 4 sn
- Ses yüksekliği −16…−12 LUFS

## Bilinen sınırlar

- Kesme algılama renk dağılımına bakar. Aynı renkteki iki plan arasındaki kesmeyi kaçırabilir; hızlı geçişleri (whip) kesme saymaz.
- Işık kaynağı algılama "çok parlak leke + çevresinde parlak hale" arar. Beyaz kâğıt gibi büyük parlak yüzeyler bazen ışık sayılabilir.
- Yatay videolar ortadan 9:16 kırpılarak ölçülür.
