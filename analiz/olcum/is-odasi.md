# Ölçüm raporu: is-odasi

Referans: **yumurta-stili r01–r10** (10 video). Süre: 38.848 sn.

## Kanca ve tempo kuralları

| | Kural | Değer | Neden |
|---|---|---|---|
| ✅ | İlk 5 sn'de en az 3 ayrı görüntü | 3 | Kaydırma kararı ilk 1–3 sn'de verilir; tek bir uzun plan kanca değildir. |
| ✅ | İlk saniyede kamera hareketli | True | Kare 0'da hareket yoksa beyin "durağan" diye işaretler. |
| ✅ | Kamera neredeyse hiç durmuyor (sabit < %7) | 1.76 | Sürekli yavaş hareket, kesme olmadan da dikkati canlı tutar. |
| ✅ | En uzun plan < 25 sn | 23.0 | Uzun planda görüntü içinde yine de yeni bir şey olmalı (kamera, ışık, nesne). |
| ✅ | Saniyede ≥ 0,3 belirgin görüntü değişimi | 0.44 | Yaklaşık 2–3 sn'de bir yeni görüntü: örüntü kırıcı. |
| ✅ | Ses yüksekliği −16…−12 LUFS | -13.9 | Telefonda kısık ses = kaydırma. |

## Referansla karşılaştırma

| Ölçü | Referans en küçük – en büyük (ortanca) | Bu video | |
|---|---|---|---|
| renk yoğunluğu (C* p90) `kamera.C_p90` | 29.9 – 77.1 (48.95) | **46.9** | ✅ |
| geri çekme kareleri % `kamera.cekme_pct` | 23.4 – 49.3 (33) | **15.4** | ⚠️ düşük |
| itme hızı (%/kare) `kamera.itme_hizi_pct_kare` | 0.254 – 0.369 (0.28) | **0.316** | ✅ |
| içeri itme kareleri % `kamera.itme_pct` | 45.3 – 75.8 (61.8) | **79.5** | ⚠️ yüksek |
| çok karanlık piksel % `kamera.karanlik_px_pct` | 0.2 – 15.26 (0.565) | **0.83** | ✅ |
| yana kayma p90 (px/kare) `kamera.kaydirma_p90_px` | 6 – 16.9 (12.3) | **52.8** | ⚠️ yüksek |
| yana kayma kareleri % `kamera.kaydirma_pct` | 76.8 – 93.6 (86.3) | **80.6** | ✅ |
| koyu tonlar (p5) `kamera.parlaklik_p5` | 0.044 – 0.206 (0.131) | **0.101** | ✅ |
| orta parlaklık `kamera.parlaklik_p50` | 0.157 – 0.573 (0.41) | **0.279** | ✅ |
| kameranın durduğu kareler % `kamera.sabit_pct` | 0.7 – 7 (3.1) | **1.76** | ✅ |
| dönme açısı (°) `donme.aci_p50` | 0 – 5.8 (2.4) | **3.6** | ✅ |
| dönen kareler % `donme.donen_pct` | 0.7 – 17.9 (5.4) | **23.6** | ⚠️ yüksek |
| 10 sn'de dönme hareketi `donme.hareket_10sn` | 0 – 1.91 (0.585) | **3.05** | ⚠️ yüksek |
| hiz_p90 `donme.hiz_p90` | 0.03 – 0.167 (0.071) | **0.128** | ✅ |
| sure_p50 `donme.sure_p50` | 0 – 30 (17.25) | **14** | ✅ |
| sıcak+soğuk aynı karede % `isik.ikili_pct` | 1.5 – 56.7 (25.35) | **66.4** | ⚠️ yüksek |
| ışık kaynağı görünen kareler % `isik.isikli_pct` | 32.1 – 87.7 (74.5) | **67.8** | ✅ |
| kontrast `isik.kontrast` | 0.575 – 0.805 (0.6165) | **0.661** | ✅ |
| koyu piksel % `isik.koyu_pct` | 0.09 – 19.29 (0.675) | **0.01** | ✅ |
| parlak piksel % `isik.parlak_pct` | 0.1 – 5.16 (1.155) | **8.63** | ⚠️ yüksek |
| sıcak renk payı % `isik.sicak_pct` | 0.4 – 35.9 (15.8) | **10.3** | ✅ |
| soğuk renk payı % `isik.soguk_pct` | 5.1 – 44.9 (23.45) | **56.3** | ⚠️ yüksek |
| vinyet (köşe/merkez) `renk.kose` | 0.334 – 0.817 (0.6745) | **0.72** | ✅ |
| mürekkep çizgisi % `renk.murekkep_pct` | 1.119 – 5.11 (2.6105) | **2.34** | ✅ |
| y_p1 `renk.y_p1` | 0.019 – 0.117 (0.082) | **0.082** | ✅ |
| y_p25 `renk.y_p25` | 0.099 – 0.362 (0.271) | **0.16** | ✅ |
| y_p5 `renk.y_p5` | 0.044 – 0.2 (0.124) | **0.101** | ✅ |
| y_p50 `renk.y_p50` | 0.158 – 0.581 (0.402) | **0.279** | ✅ |
| y_p75 `renk.y_p75` | 0.315 – 0.672 (0.5435) | **0.463** | ✅ |
| y_p95 `renk.y_p95` | 0.699 – 0.927 (0.786) | **0.982** | ⚠️ yüksek |
| y_p99 `renk.y_p99` | 0.852 – 1 (0.928) | **0.994** | ✅ |
| karede ≥%10 renk ailesi `ton.aile` | 2 – 2 (2) | **3** | ⚠️ yüksek |
| camgobegi `ton.camgobegi` | 1.1 – 32.8 (5.8) | **1.3** | ✅ |
| baskın renk ailesinin payı % `ton.en_buyuk` | 63.4 – 74.4 (67) | **47.9** | ⚠️ düşük |
| kirmizi `ton.kirmizi` | 12.8 – 57.7 (33) | **18.4** | ✅ |
| mavi `ton.mavi` | 5.4 – 59.8 (36.45) | **39.2** | ✅ |
| mor-pembe `ton.mor-pembe` | 0.4 – 14 (3.75) | **26.5** | ⚠️ yüksek |
| sari-turuncu `ton.sari-turuncu` | 4.8 – 22.8 (14.6) | **14.3** | ✅ |
| yesil `ton.yesil` | 0 – 14.1 (0.85) | **0.3** | ✅ |
| en kötü saniye (titreme) `titreme.en_kotu` | 4.903 – 10.135 (6.1535) | **7.64** | ✅ |
| titreyen piksel % `titreme.titrek_pct` | 1.582 – 4.571 (2.5335) | **1.365** | ✅ |

Aralık dışında (±%10 pay ile): **12** ölçü.