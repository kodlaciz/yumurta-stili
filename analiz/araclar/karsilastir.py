# karsilastir.py — bir videonun ölçümünü (olc.py çıktısı) bir referans setiyle karşılaştırır, Markdown rapor yazar.
#   python analiz/araclar/karsilastir.py <olcum.json> [--ref analiz/olcum/<nis>/] [--cikti rapor.md]
# --ref bir klasörse içindeki bütün olc.py JSON'ları referans sayılır (kendi nişinin videoları).
# --ref verilmezse repodaki yumurta-stili referansı (analiz/veri/*_referans.json, r01–r10) kullanılır.
# Her ölçü için referansın en küçük / ortanca / en büyük değeri, videonun değeri ve aralıkta olup olmadığı yazılır;
# ardından "kanca" kuralları kontrol edilir. Rapor kısa: Claude bunu okuyarak videoyu izlemeden yorum yapabilir.
import argparse, json, pathlib, statistics as st

KOK = pathlib.Path(__file__).resolve().parents[2]
BOLUM = ['kanca', 'kesme', 'kamera', 'donme', 'isik', 'renk', 'ton', 'titreme', 'ses', 'metin']
ATLA = {'kesme_sn', 'kare', 'sn', 'olculen_pct', 'olculen_sn', 'metin', 'kelimeler', 'ilk_cumle', 'dil', 'hata'}
ACIKLAMA = {
    'goruntu_5sn': 'ilk 5 sn\'deki ayrı görüntü', 'goruntu_3sn': 'ilk 3 sn\'deki ayrı görüntü', 'ilk_kesme_sn': 'ilk sert kesme (sn)',
    'degisim_1sn_basina': 'saniyede belirgin görüntü değişimi', 'kesme_10sn': '10 sn\'de sert kesme', 'plan_p50_sn': 'plan süresi (ortanca, sn)',
    'plan_en_uzun_sn': 'en uzun plan (sn)', 'sabit_pct': 'kameranın durduğu kareler %', 'itme_pct': 'içeri itme kareleri %',
    'cekme_pct': 'geri çekme kareleri %', 'kaydirma_pct': 'yana kayma kareleri %', 'itme_hizi_pct_kare': 'itme hızı (%/kare)',
    'kaydirma_p90_px': 'yana kayma p90 (px/kare)', 'parlaklik_p50': 'orta parlaklık', 'parlaklik_p5': 'koyu tonlar (p5)',
    'C_p90': 'renk yoğunluğu (C* p90)', 'karanlik_px_pct': 'çok karanlık piksel %', 'donen_pct': 'dönen kareler %',
    'hareket_10sn': '10 sn\'de dönme hareketi', 'aci_p50': 'dönme açısı (°)', 'kontrast': 'kontrast', 'parlak_pct': 'parlak piksel %',
    'koyu_pct': 'koyu piksel %', 'sicak_pct': 'sıcak renk payı %', 'soguk_pct': 'soğuk renk payı %', 'ikili_pct': 'sıcak+soğuk aynı karede %',
    'isikli_pct': 'ışık kaynağı görünen kareler %', 'murekkep_pct': 'mürekkep çizgisi %', 'kose': 'vinyet (köşe/merkez)',
    'titrek_pct': 'titreyen piksel %', 'en_kotu': 'en kötü saniye (titreme)', 'lufs': 'ses yüksekliği (LUFS)', 'kelime_sn': 'saniyede kelime',
    'ilk_kelime_sn': 'ilk kelimenin geldiği an (sn)', 'en_buyuk': 'baskın renk ailesinin payı %', 'aile': 'karede ≥%10 renk ailesi',
}


def duz(j):
    """olc.py çıktısını {bolum.alan: sayı} hâline getirir."""
    o = {}
    for b in BOLUM:
        for k, v in (j.get(b) or {}).items():
            if k in ATLA or isinstance(v, (dict, list, str)) or v is None: continue
            o[f'{b}.{k}'] = float(v)
    return o


def repo_referansi():
    o = {}
    for konu in ['kamera', 'isik', 'renk', 'ton', 'donme', 'titreme']:
        f = KOK / 'analiz' / 'veri' / f'{konu}_referans.json'
        if not f.exists(): continue
        for rid, d in json.load(open(f, encoding='utf-8')).items():
            if not (rid[:1] == 'r' and rid[1:].isdigit()): continue   # 'tek_kare_r05' gibi ek kayıtlar video değil
            for k, v in d.items():
                if isinstance(v, (int, float)) and k not in ATLA: o.setdefault(rid, {})[f'{konu}.{k}'] = float(v)
    return o


def klasor_referansi(d):
    return {f.stem: duz(json.load(open(f, encoding='utf-8'))) for f in sorted(pathlib.Path(d).glob('*.json'))}


def kanca_kurallari(j):
    """Shorts psikolojisi: ilk saniyeler, tempo, döngü. Ölçülebilen kurallar."""
    k, km, kes, m = j.get('kanca', {}), j.get('kamera', {}), j.get('kesme', {}), j.get('metin') or {}
    out = []
    def kural(ad, ok, deger, neden):
        out.append((('✅' if ok else '⚠️') if ok is not None else '–', ad, deger, neden))
    kural('İlk 5 sn\'de en az 3 ayrı görüntü', k.get('goruntu_5sn', 0) >= 3, k.get('goruntu_5sn'),
          'Kaydırma kararı ilk 1–3 sn\'de verilir; tek bir uzun plan kanca değildir.')
    kural('İlk saniyede kamera hareketli', k.get('ilk_saniye_kamera_hareketli'), k.get('ilk_saniye_kamera_hareketli'),
          'Kare 0\'da hareket yoksa beyin "durağan" diye işaretler.')
    kural('Kamera neredeyse hiç durmuyor (sabit < %7)', km.get('sabit_pct', 100) < 7, km.get('sabit_pct'),
          'Sürekli yavaş hareket, kesme olmadan da dikkati canlı tutar.')
    kural('En uzun plan < 25 sn', kes.get('plan_en_uzun_sn', 99) < 25, kes.get('plan_en_uzun_sn'),
          'Uzun planda görüntü içinde yine de yeni bir şey olmalı (kamera, ışık, nesne).')
    kural('Saniyede ≥ 0,3 belirgin görüntü değişimi', k.get('degisim_1sn_basina', 0) >= .3, k.get('degisim_1sn_basina'),
          'Yaklaşık 2–3 sn\'de bir yeni görüntü: örüntü kırıcı.')
    if m.get('kelime_sn'):
        kural('Konuşma hızı 2,4–3,2 kelime/sn', 2.4 <= m['kelime_sn'] <= 3.2, m['kelime_sn'], 'Yavaş anlatım = kaydırma.')
        kural('İlk kelime 0,5 sn içinde', m.get('ilk_kelime_sn', 9) <= .5, m.get('ilk_kelime_sn'), 'Sessiz açılış kaybettirir.')
        kural('İlk cümle ≤ 4 sn', (m.get('ilk_cumle_sn') or 99) <= 4, m.get('ilk_cumle_sn'), 'Kanca cümlesi kısa ve merak boşluğu açan olmalı.')
    s = j.get('ses') or {}
    if s.get('lufs') is not None:
        kural('Ses yüksekliği −16…−12 LUFS', -16 <= s['lufs'] <= -12, s['lufs'], 'Telefonda kısık ses = kaydırma.')
    return out


def rapor(j, ref, ref_ad):
    v = duz(j)
    satir = [f'# Ölçüm raporu: {j.get("ad") or j.get("video")}', '',
             f'Referans: **{ref_ad}** ({len(ref)} video). Süre: {j["bilgi"]["sn"]} sn.', '',
             '## Kanca ve tempo kuralları', '', '| | Kural | Değer | Neden |', '|---|---|---|---|']
    for isaret, ad, deger, neden in kanca_kurallari(j):
        satir.append(f'| {isaret} | {ad} | {deger} | {neden} |')
    m = j.get('metin') or {}
    if m.get('ilk_cumle'): satir += ['', f'**İlk cümle:** "{m["ilk_cumle"]}"']
    satir += ['', '## Referansla karşılaştırma', '', '| Ölçü | Referans en küçük – en büyük (ortanca) | Bu video | |', '|---|---|---|---|']
    disarida = 0
    for anahtar in sorted({k for d in ref.values() for k in d}, key=lambda k: (BOLUM.index(k.split('.')[0]), k)):
        if anahtar not in v: continue
        xs = [d[anahtar] for d in ref.values() if anahtar in d]
        if len(xs) < 2: continue
        lo, hi, md = min(xs), max(xs), st.median(xs)
        x = v[anahtar]; pay = (hi - lo) * .1
        ok = lo - pay <= x <= hi + pay
        disarida += not ok
        ad = ACIKLAMA.get(anahtar.split('.')[1], anahtar.split('.')[1])
        satir.append(f'| {ad} `{anahtar}` | {lo:g} – {hi:g} ({md:g}) | **{x:g}** | {"✅" if ok else "⚠️ " + ("düşük" if x < lo else "yüksek")} |')
    satir += ['', f'Aralık dışında (±%10 pay ile): **{disarida}** ölçü.']
    return '\n'.join(satir)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('olcum'); ap.add_argument('--ref'); ap.add_argument('--cikti')
    a = ap.parse_args()
    j = json.load(open(a.olcum, encoding='utf-8'))
    ref, ad = (klasor_referansi(a.ref), a.ref) if a.ref else (repo_referansi(), 'yumurta-stili r01–r10')
    md = rapor(j, ref, ad)
    if a.cikti: pathlib.Path(a.cikti).write_text(md, encoding='utf-8'); print('->', a.cikti)
    else: print(md)
