# kolaj.py — Claude'un "gözüyle" bakması için ucuz bir kontrol kolajı: her planın başından ve ilk saniyelerden kareler.
#   python analiz/araclar/kolaj.py <video.mp4> [--olcum olcum.json] [--cikti kolaj.jpg] [--sutun 6] [--genislik 180]
# Neden kolaj: 1080×1920 tek kare ≈ 1.500 token. 180 px genişliğinde 12 karelik tek kolaj (1080×640) ≈ 900 token.
# Kareler: 0, 0.5, 1, 2, 3, 5 sn (kanca) + her kesmenin hemen sonrası + kalan süreye eşit aralıklı kareler.
import argparse, json, pathlib, subprocess


def zamanlar(sn, kesmeler, toplam):
    ts = [t for t in (0, .5, 1, 2, 3, 5) if t < sn]
    ts += [k + .1 for k in kesmeler if k + .1 < sn]
    kalan = max(0, toplam - len(ts))
    ts += [5 + (sn - 5) * (i + 1) / (kalan + 1) for i in range(kalan)] if sn > 6 else []
    secilen = []
    for t in sorted(ts):                      # birbirine 0,4 sn'den yakın kareleri tek say
        if not secilen or t - secilen[-1] >= .4: secilen.append(round(t, 2))
    return secilen[:toplam]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('--olcum'); ap.add_argument('--cikti')
    ap.add_argument('--sutun', type=int, default=6); ap.add_argument('--genislik', type=int, default=180)
    ap.add_argument('--kare', type=int, default=12)
    a = ap.parse_args()
    sn = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', a.video],
                              capture_output=True, text=True).stdout)
    kes = json.load(open(a.olcum, encoding='utf-8'))['kesme']['kesme_sn'] if a.olcum else []
    ts = zamanlar(sn, kes, a.kare)
    w = a.genislik; h = w * 16 // 9; sut = min(a.sutun, len(ts)); sat = -(-len(ts) // sut)
    girdi = sum([['-ss', str(t), '-i', a.video] for t in ts], [])
    filt = ';'.join(f'[{i}:v]trim=end_frame=1,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},'
                    f"drawtext=text='{t:g}s':x=4:y=4:fontsize={w // 9}:fontcolor=white:box=1:boxcolor=black@0.6[v{i}]"
                    for i, t in enumerate(ts))
    lay = '|'.join(f'{(i % sut) * w}_{(i // sut) * h}' for i in range(len(ts)))
    filt += ';' + ''.join(f'[v{i}]' for i in range(len(ts))) + f'xstack=inputs={len(ts)}:layout={lay}:fill=black'
    out = a.cikti or str(pathlib.Path(a.video).with_suffix('.kolaj.jpg'))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *girdi, '-filter_complex', filt, '-frames:v', '1', '-q:v', '4', out], check=True)
    W, H = sut * w, sat * h
    k = min(1, 1568 / max(W, H)); tok = int((W * k) * (H * k) / 750)
    print(f'-> {out}  ({W}×{H}, {len(ts)} kare: {", ".join(f"{t:g}" for t in ts)} sn)  ≈ {tok} token')
