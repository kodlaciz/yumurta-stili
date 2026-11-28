# olc.py — bir videoyu kare kare ölçer, sayıları JSON olarak yazar. Claude'a resim değil sayı gider: token maliyeti ~0.
#   python analiz/araclar/olc.py <video.mp4> [--cikti analiz/olcum/<ad>.json] [--ad r01] [--bant 0.60,0.80] [--metin]
# Ölçülenler (alan adları analiz/veri/README.md ile aynı, yeniler eklendi):
#   kamera   sabit / itme / çekme / kaydırma payı, itme hızı (kare başına %), dönme
#   kesme    sert kesmeler, plan süreleri, ilk kesmenin zamanı
#   kanca    ilk 3 ve 5 saniyede kaç ayrı görüntü var, ilk karede hareket var mı
#   isik     kontrast, parlak / koyu pikseller, sıcak-soğuk payı, ışık kaynağı görünen kareler
#   renk     parlaklık dilimleri, renk yoğunluğu (Lab C*), mürekkep çizgisi payı, vinyet
#   ton      altı renk ailesinin payı
#   titreme  kareden kareye titreyen piksellerin payı
#   ses      ortalama ses yüksekliği (LUFS), sessiz kısımların payı
#   metin    (--metin, faster-whisper kuruluysa) konuşma hızı, ilk cümle, kelime saatleri
# Altyazı bandı (varsayılan yüksekliğin %60–80'i) hiçbir görüntü ölçümüne girmez: beyaz yazı "ışık", konturu "çizgi" sayılmasın.
import argparse, json, math, re, subprocess, sys, pathlib
import numpy as np
import cv2

W, H = 360, 640          # ölçüm çözünürlüğü (1080×1920'nin 1/3'ü); px ölçüleri 1080 genişliğe çevrilerek yazılır
K1080 = 1080 / W


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height,r_frame_rate:format=duration', '-of', 'json', str(path)],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out); s = j['streams'][0]
    num, den = map(int, s['r_frame_rate'].split('/'))
    return {'w': s['width'], 'h': s['height'], 'fps': num / den, 'sn': float(j['format']['duration'])}


def frames(path):
    """Kareleri W×H BGR olarak sırayla verir (dikey olmayan videolar ortadan kırpılır)."""
    vf = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n: break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.wait()


def pct(x, q): return float(np.percentile(x, q)) if len(x) else None
def r(x, n=3): return None if x is None else round(float(x), n)


# ------------------------------------------------------------------ kare başı renk / ışık ölçüleri
HUE_AILE = [('kirmizi', [(345, 360), (0, 20)]), ('sari-turuncu', [(20, 70)]), ('yesil', [(70, 160)]),
            ('camgobegi', [(160, 200)]), ('mavi', [(200, 260)]), ('mor-pembe', [(260, 345)])]


def renk_karesi(bgr, maske):
    f = bgr.astype(np.float32) / 255
    y = (0.2126 * f[..., 2] + 0.7152 * f[..., 1] + 0.0722 * f[..., 0])                 # parlaklık 0–1
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV_FULL).astype(np.float32)
    hue = hsv[..., 0] * 360 / 256; sat = hsv[..., 1] / 255; val = hsv[..., 2] / 255
    lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB); C = np.hypot(lab[..., 1], lab[..., 2])
    m = maske
    ym, Cm, hm, sm, vm = y[m], C[m], hue[m], sat[m], val[m]
    o = {'y': ym}
    # ışık: kontrast, parlak / koyu
    o['kontrast'] = pct(ym, 95) - pct(ym, 5)
    o['parlak_pct'] = 100 * float((ym > .92).mean()); o['koyu_pct'] = 100 * float((ym < .04).mean())
    o['karanlik_px_pct'] = 100 * float((ym < .08).mean())
    o['C_p90'] = pct(Cm, 90)
    # sıcak / soğuk: doygun piksellerde
    doy = (sm > .35) & (vm > .2)
    nd = max(1, int(doy.sum()))
    sicak = doy & (hm >= 15) & (hm < 70); soguk = doy & (hm >= 190) & (hm < 290)
    o['sicak_pct'] = 100 * sicak.sum() / nd; o['soguk_pct'] = 100 * soguk.sum() / nd
    o['ikili'] = (sicak.sum() / ym.size > .03) and (soguk.sum() / ym.size > .03)
    # ton aileleri (doygunluk × parlaklıkla ağırlıklı)
    wgt = np.where(doy, sm * vm, 0)
    tot = max(wgt.sum(), 1e-6); ton = {}
    for ad, araliklar in HUE_AILE:
        sel = np.zeros_like(hm, bool)
        for a, b in araliklar: sel |= (hm >= a) & (hm < b)
        ton[ad] = 100 * float(wgt[sel].sum() / tot)
    o['ton'] = ton
    # ışık kaynağı: çok parlak bir leke + çevresinde hale (beyaz kafanın çevresi koyu kontur, lambanınki parlak)
    yy = np.where(m, y, 0)
    cek = (yy > .92).astype(np.uint8)
    n, lab_, st, _ = cv2.connectedComponentsWithStats(cek, 8)
    isik = False
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < 6: continue
        leke = (lab_ == i).astype(np.uint8)
        halka = cv2.dilate(leke, np.ones((9, 9), np.uint8)) - cv2.dilate(leke, np.ones((3, 3), np.uint8))
        hv = y[(halka > 0) & m]
        if len(hv) and np.median(hv) > max(.55, np.median(ym) + .15): isik = True; break
    o['isikli'] = isik
    # mürekkep: ince koyu çizgiler (blackhat) — çevresinden belirgin koyu, kendisi koyu
    g = (y * 255).astype(np.uint8)
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    o['murekkep_pct'] = 100 * float(((bh > 40) & (g < 90))[m].mean())
    # vinyet: köşe / merkez parlaklığı
    hh, ww = y.shape; kh, kw = hh // 8, ww // 8
    kose = np.concatenate([y[:kh, :kw].ravel(), y[:kh, -kw:].ravel(), y[-kh:, :kw].ravel(), y[-kh:, -kw:].ravel()])
    o['kose'] = float(kose.mean() / max(y[hh * 3 // 8:hh * 5 // 8, ww * 3 // 8:ww * 5 // 8].mean(), 1e-3))
    return o


# ------------------------------------------------------------------ kare-kare hareket
def hareket(onceki_g, g, maske_u8):
    p0 = cv2.goodFeaturesToTrack(onceki_g, 300, .01, 8, mask=maske_u8)
    if p0 is None or len(p0) < 12: return None
    p1, ok, _ = cv2.calcOpticalFlowPyrLK(onceki_g, g, p0, None, winSize=(21, 21), maxLevel=3)
    ok = ok.ravel() == 1
    if ok.sum() < 12: return None
    M, inl = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5)
    if M is None or inl is None or inl.sum() < 10: return None
    s = math.hypot(M[0, 0], M[1, 0]); rot = math.degrees(math.atan2(M[1, 0], M[0, 0]))
    # merkezin kayması (ölçeklemeden bağımsız yana kayma)
    cx, cy = W / 2, H / 2
    tx = M[0, 0] * cx + M[0, 1] * cy + M[0, 2] - cx; ty = M[1, 0] * cx + M[1, 1] * cy + M[1, 2] - cy
    return {'s': s, 'rot': rot, 't': math.hypot(tx, ty) * K1080, 'inl': float(inl.mean()), 'M': M}


def titreme_karesi(a, b, c, m_ab, m_bc, maske):
    """Ortadaki kare (b), kamera hareketine göre hizalanmış önceki (a) ve sonraki (c) kareden zıt yönde ≥10/255
    ayrılıyorsa titriyor. Hizalama yapılmazsa kayan her çizgi "titreme" sayılır."""
    if m_ab is None or m_bc is None or m_ab['t'] > 40 or m_bc['t'] > 40: return None   # kesme ya da hızlı geçiş
    a2 = cv2.warpAffine(a, m_ab['M'], (W, H), flags=cv2.INTER_LINEAR, borderValue=-1)
    c2 = cv2.warpAffine(c, cv2.invertAffineTransform(m_bc['M']), (W, H), flags=cv2.INTER_LINEAR, borderValue=-1)
    gec = cv2.erode((cv2.warpAffine(np.full((H, W), 255, np.uint8), m_ab['M'], (W, H)) > 0).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    gec &= cv2.erode((cv2.warpAffine(np.full((H, W), 255, np.uint8), cv2.invertAffineTransform(m_bc['M']), (W, H)) > 0).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    d1 = b.astype(np.int16) - a2; d2 = c2.astype(np.int16) - b
    # alt-piksel hizalama hatası kenarlarda sahte titreme verir: keskin kenarları (gradyanı yüksek) dışarıda bırak
    gx = cv2.Sobel(b, cv2.CV_16S, 1, 0); gy = cv2.Sobel(b, cv2.CV_16S, 0, 1)
    duz = (np.abs(gx) + np.abs(gy)) < 120
    sec = maske & gec & duz
    if sec.mean() < .2: return None
    tt = ((d1 >= 10) & (d2 <= -10)) | ((d1 <= -10) & (d2 >= 10))
    return 100 * float(tt[sec].mean())


def hist(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1, 2], None, [16, 8, 8], [0, 180, 0, 256, 0, 256])
    return cv2.normalize(h, h).flatten()


# ------------------------------------------------------------------ ses
def ses(path):
    try:
        e = subprocess.run(['ffmpeg', '-v', 'info', '-nostats', '-i', str(path), '-vn', '-af',
                            'ebur128=framelog=quiet,silencedetect=n=-40dB:d=0.25', '-f', 'null', '-'],
                           capture_output=True, text=True).stderr
    except FileNotFoundError: return None
    if 'Audio' not in e: return None
    lufs = re.findall(r'I:\s+(-?[\d.]+) LUFS', e)
    sess = sum(float(x) for x in re.findall(r'silence_duration: ([\d.]+)', e))
    return {'lufs': float(lufs[-1]) if lufs else None, 'sessiz_sn': round(sess, 2)}


def metin(path, dil=None):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return {'hata': 'faster-whisper kurulu değil: pip install faster-whisper'}
    m = WhisperModel('small', device='auto', compute_type='int8')
    segs, info = m.transcribe(str(path), language=dil, word_timestamps=True, vad_filter=True)
    kel = [{'w': w.word.strip(), 's': round(w.start, 2), 'e': round(w.end, 2)} for sg in segs for w in (sg.words or [])]
    if not kel: return {'dil': info.language, 'kelime': 0}
    konusma = kel[-1]['e'] - kel[0]['s']
    tam = ' '.join(k['w'] for k in kel)
    ilk = re.split(r'(?<=[.!?])\s', tam, maxsplit=1)[0]
    return {'dil': info.language, 'kelime': len(kel), 'ilk_kelime_sn': kel[0]['s'],
            'kelime_sn': round(len(kel) / max(konusma, .1), 2), 'ilk_cumle': ilk,
            'ilk_cumle_sn': next((k['e'] for k in kel if k['w'].endswith(('.', '!', '?'))), None),
            'metin': tam, 'kelimeler': kel}


# ------------------------------------------------------------------ ana döngü
def olc(path, bant=(.60, .80), renk_adim_sn=.25, metin_ac=False, dil=None):
    info = probe(path); fps = info['fps']
    maske = np.ones((H, W), bool); maske[int(H * bant[0]):int(H * bant[1])] = False
    maske_u8 = maske.astype(np.uint8) * 255
    adim = max(1, round(fps * renk_adim_sn))
    renkler, har, hist_fark, titrek = [], [], [], []
    g_onceki = g_onceki2 = None; h_onceki = None
    hist_0 = None; gorsel_degisim = []          # kancada "yeni görüntü" sayımı için
    for i, bgr in enumerate(frames(path)):
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        hs = hist(bgr)
        if h_onceki is not None:
            hist_fark.append(1 - cv2.compareHist(h_onceki, hs, cv2.HISTCMP_CORREL))
            har.append(hareket(g_onceki, g, maske_u8))
        else:
            har.append(None)
        if g_onceki2 is not None and len(har) >= 2:
            tv = titreme_karesi(g_onceki2, g_onceki, g, har[-2], har[-1], maske)
            if tv is not None: titrek.append(tv)
        if i % adim == 0:
            o = renk_karesi(bgr, maske); o['i'] = i; renkler.append(o)
        if i % max(1, round(fps / 2)) == 0:   # yarım saniyede bir: bir önceki "görüntü"den ne kadar farklı
            if hist_0 is not None: gorsel_degisim.append((i / fps, 1 - cv2.compareHist(hist_0, hs, cv2.HISTCMP_CORREL)))
            hist_0 = hs
        g_onceki2, g_onceki, h_onceki = g_onceki, g, hs
    N = len(har)
    if N == 0: raise SystemExit('kare okunamadı: ' + str(path))

    # --- kesmeler: renk dağılımında ani sıçrama ve hareket izlenemiyor
    hf = np.array([0] + hist_fark)
    esik = max(.35, float(np.median(hf) + 6 * np.median(np.abs(hf - np.median(hf)))))
    kes = [i for i in range(1, N) if hf[i] > esik and (har[i] is None or har[i]['inl'] < .5)]
    kes = [k for j, k in enumerate(kes) if j == 0 or k - kes[j - 1] > fps * .3]
    sinir = [0] + kes + [N]
    plan = np.diff(sinir) / fps

    # --- kamera (kesme karelerini dışarıda bırak)
    kes_set = set(kes)
    mv = [m for i, m in enumerate(har) if m and i not in kes_set]
    S = np.array([m['s'] for m in mv]) if mv else np.ones(1)
    T = np.array([m['t'] for m in mv]) if mv else np.zeros(1)
    R = np.array([m['rot'] for m in mv]) if mv else np.zeros(1)
    hiz = (S - 1) * 100      # kare başına % ölçek değişimi
    sabit = (np.abs(hiz) < .05) & (T < .6) & (np.abs(R) < .02)
    itme = hiz >= .05; cekme = hiz <= -.05; kay = T >= .6
    kamera = {'sn': r(N / fps, 1), 'olculen_pct': r(100 * len(mv) / N, 1),
              'sabit_pct': r(100 * sabit.mean(), 2), 'itme_pct': r(100 * itme.mean(), 1),
              'cekme_pct': r(100 * cekme.mean(), 1), 'kaydirma_pct': r(100 * kay.mean(), 1),
              'itme_hizi_pct_kare': r(np.median(hiz[itme]) if itme.any() else 0, 3),
              'kaydirma_p90_px': r(pct(T, 90), 1)}
    # dönme: hızlı geçişler hariç, 5 karelik ortancayla yumuşatılmış; aynı yönde en az 1,5° biriken hareketler
    Rs = np.array([m['rot'] for m in mv if m['t'] <= 40]) if mv else np.zeros(1)
    if len(Rs) >= 5: Rs = np.array([np.median(Rs[max(0, i - 2):i + 3]) for i in range(len(Rs))])
    don, top, sure = [], 0.0, 0
    for x in list(Rs) + [0]:
        if abs(x) >= .05 and (top == 0 or np.sign(x) == np.sign(top)): top += x; sure += 1
        else:
            if abs(top) >= 1.5: don.append((abs(top), sure))
            top, sure = (x, 1) if abs(x) >= .05 else (0.0, 0)
    olc_sn = len(Rs) / fps
    donme = {'donen_pct': r(100 * (np.abs(Rs) >= .05).mean(), 1), 'hiz_p90': r(pct(np.abs(Rs), 90), 3),
             'hareket_10sn': r(len(don) / max(olc_sn, 1) * 10, 2),   # 10 sn'de kaç dönme hareketi
             'aci_p50': r(pct([a for a, _ in don], 50), 1), 'sure_p50': r(pct([s for _, s in don], 50), 1)}

    # --- ışık / renk / ton
    Y = np.concatenate([o['y'] for o in renkler])
    isik = {'kare': len(renkler), 'kontrast': r(np.median([o['kontrast'] for o in renkler])),
            'parlak_pct': r(np.mean([o['parlak_pct'] for o in renkler]), 2), 'koyu_pct': r(np.mean([o['koyu_pct'] for o in renkler]), 2),
            'sicak_pct': r(np.mean([o['sicak_pct'] for o in renkler]), 1), 'soguk_pct': r(np.mean([o['soguk_pct'] for o in renkler]), 1),
            'ikili_pct': r(100 * np.mean([o['ikili'] for o in renkler]), 1), 'isikli_pct': r(100 * np.mean([o['isikli'] for o in renkler]), 1)}
    kamera.update({'parlaklik_p50': r(pct(Y, 50)), 'parlaklik_p5': r(pct(Y, 5)),
                   'C_p90': r(np.median([o['C_p90'] for o in renkler]), 1),
                   'karanlik_px_pct': r(np.mean([o['karanlik_px_pct'] for o in renkler]), 2)})
    renk = {f'y_p{q}': r(pct(Y, q)) for q in (1, 5, 25, 50, 75, 95, 99)}
    renk.update({'murekkep_pct': r(np.mean([o['murekkep_pct'] for o in renkler]), 2), 'kose': r(np.median([o['kose'] for o in renkler]))})
    ton = {ad: r(np.mean([o['ton'][ad] for o in renkler]), 1) for ad, _ in HUE_AILE}
    ton['en_buyuk'] = r(np.mean([max(o['ton'].values()) for o in renkler]), 1)
    ton['aile'] = r(np.median([sum(v >= 10 for v in o['ton'].values()) for o in renkler]), 1)

    # --- titreme
    tt = np.array(titrek) if titrek else np.zeros(1)
    nsn = max(1, int(fps))
    titreme = {'titrek_pct': r(tt.mean()), 'en_kotu': r(max(tt[i:i + nsn].mean() for i in range(0, len(tt), nsn)))}

    # --- kanca: ilk saniyelerde kaç ayrı görüntü (kesme + yarım saniyede belirgin değişen görüntü)
    def goruntu(sn):
        k = sum(1 for c in kes if c / fps < sn)
        d = sum(1 for t, f in gorsel_degisim if t <= sn and f > .35)
        return 1 + max(k, d)
    ilk_sn = [m for m in har[1:int(fps)] if m]
    kanca = {'goruntu_3sn': goruntu(3), 'goruntu_5sn': goruntu(5),
             'ilk_kesme_sn': r(kes[0] / fps, 2) if kes else None,
             'ilk_saniye_kamera_hareketli': bool(ilk_sn) and float(np.mean([abs(m['s'] - 1) * 100 >= .05 or m['t'] >= .6 for m in ilk_sn])) > .5,
             'degisim_1sn_basina': r(sum(1 for _, f in gorsel_degisim if f > .35) / (N / fps), 2)}
    kesme = {'kesme': len(kes), 'kesme_10sn': r(len(kes) / (N / fps) * 10, 2),
             'plan_p50_sn': r(pct(plan, 50), 2), 'plan_en_uzun_sn': r(plan.max(), 2),
             'kesme_sn': [r(k / fps, 2) for k in kes]}

    sonuc = {'video': pathlib.Path(path).name, 'bilgi': {k: r(v, 3) for k, v in info.items()},
             'kanca': kanca, 'kesme': kesme, 'kamera': kamera, 'donme': donme, 'isik': isik,
             'renk': renk, 'ton': ton, 'titreme': titreme, 'ses': ses(path)}
    if metin_ac: sonuc['metin'] = metin(path, dil)
    return sonuc


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Bir videoyu kare kare ölçer.')
    ap.add_argument('video'); ap.add_argument('--cikti'); ap.add_argument('--ad')
    ap.add_argument('--bant', default='0.60,0.80', help='altyazı bandı (yükseklik oranı); "yok" = bant yok')
    ap.add_argument('--metin', action='store_true', help='faster-whisper ile konuşmayı yazıya dök')
    ap.add_argument('--dil', help='konuşma dili (tr, en …); boşsa otomatik')
    a = ap.parse_args()
    bant = (1, 1) if a.bant == 'yok' else tuple(map(float, a.bant.split(',')))
    s = olc(a.video, bant, metin_ac=a.metin, dil=a.dil)
    if a.ad: s['ad'] = a.ad
    out = pathlib.Path(a.cikti or f'analiz/olcum/{a.ad or pathlib.Path(a.video).stem}.json')
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(s, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    ozet = {k: s[k] for k in ('kanca', 'kesme', 'kamera', 'isik')}
    ozet['kesme'] = {k: v for k, v in ozet['kesme'].items() if k != 'kesme_sn'}
    print(json.dumps(ozet, ensure_ascii=False, indent=1)); print('->', out)
