# referans_indir.py — bir nişin referans Shorts'larını indirir (yt-dlp), isterse hepsini ölçer (olc.py).
#   python analiz/araclar/referans_indir.py <nis> <url ...|liste.txt> [--olc] [--metin]
#   örnek: python analiz/araclar/referans_indir.py bilim linkler.txt --olc
# Çıktı:
#   referans_video/<nis>/<id>.mp4      video + ORİJİNAL ses (git'e girmez: .gitignore)
#   referans_video/<nis>/<id>.<dil>.srt otomatik altyazı (varsa)
#   analiz/olcum/<nis>/<id>.json        --olc ile: olc.py ölçümü (git'e girer: sayılar, video değil)
#
# TUZAK: YouTube videolara yapay zekâyla dublajlanmış ses kanalları ekliyor ("dubbed-auto"). En iyi sesi
# körlemesine seçmek bazen Almanca dublajı getirir; ses / konuşma hızı ölçümleri çöp olur. Bu araç format
# listesinde "original" diye işaretli kanalı seçer; yoksa dublaj olmayan en iyi sesi alır.
#
# Referans videoları yalnızca ölçüm için indirin; yeniden yayınlamayın ve repoya koymayın.
import argparse, json, pathlib, subprocess, sys

KOK = pathlib.Path(__file__).resolve().parents[2]


def ses_sec(formats):
    """Orijinal ses kanalının format_id'si. Dublajlılar elenir; kalanlar arasında en yüksek bit hızı."""
    ses = [f for f in formats if f.get('vcodec') == 'none' and f.get('acodec') not in (None, 'none')]
    def not_(f): return (f.get('format_note') or '') + ' ' + (f.get('format') or '')
    orij = [f for f in ses if 'original' in not_(f).lower()]
    dublajsiz = [f for f in ses if 'dubbed' not in not_(f).lower()]
    aday = orij or dublajsiz or ses
    if not aday: return None, None
    en = max(aday, key=lambda f: (f.get('abr') or 0, f.get('ext') == 'm4a'))
    return en['format_id'], en.get('language')


def video_sec(formats, en_fazla=1920):
    vid = [f for f in formats if f.get('vcodec') not in (None, 'none') and f.get('acodec') in (None, 'none')
           and max(f.get('height') or 0, f.get('width') or 0) <= en_fazla]
    if not vid: return None
    return max(vid, key=lambda f: ((f.get('height') or 0) * (f.get('width') or 0), f.get('tbr') or 0))['format_id']


def indir(url, hedef):
    import yt_dlp
    with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as y:
        info = y.extract_info(url, download=False)
    fmts = info.get('formats') or []
    a, dil = ses_sec(fmts); v = video_sec(fmts)
    fmt = f'{v}+{a}' if v and a else (v or a or 'bv*+ba/b')
    vid = info['id']
    opts = {'format': fmt, 'merge_output_format': 'mp4', 'outtmpl': str(hedef / f'{vid}.%(ext)s'),
            'writeautomaticsub': True, 'writesubtitles': True,
            'subtitleslangs': [dil] if dil else ['tr', 'en'], 'subtitlesformat': 'srt/vtt/best',
            'postprocessors': [{'key': 'FFmpegSubtitlesConvertor', 'format': 'srt'}],
            'quiet': True, 'no_warnings': True}
    with yt_dlp.YoutubeDL(opts) as y: y.download([url])
    bilgi = {'id': vid, 'url': url, 'baslik': info.get('title'), 'kanal': info.get('channel'),
             'izlenme': info.get('view_count'), 'begeni': info.get('like_count'), 'yorum': info.get('comment_count'),
             'sure': info.get('duration'), 'tarih': info.get('upload_date'), 'ses_dili': dil, 'format': fmt}
    json.dump(bilgi, open(hedef / f'{vid}.bilgi.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return hedef / f'{vid}.mp4', bilgi


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('nis'); ap.add_argument('kaynak', nargs='+')
    ap.add_argument('--olc', action='store_true'); ap.add_argument('--metin', action='store_true')
    a = ap.parse_args()
    urls = []
    for k in a.kaynak:
        p = pathlib.Path(k)
        urls += [l.strip() for l in p.read_text(encoding='utf-8').splitlines() if l.strip() and not l.startswith('#')] if p.is_file() else [k]
    hedef = KOK / 'referans_video' / a.nis; hedef.mkdir(parents=True, exist_ok=True)
    olcum = KOK / 'analiz' / 'olcum' / a.nis; olcum.mkdir(parents=True, exist_ok=True)
    for u in urls:
        try:
            mp4, b = indir(u, hedef)
            print(f"✓ {b['id']}  {b['izlenme'] or '?'} izlenme  ses: {b['ses_dili'] or '?'}  {b['baslik']}")
        except Exception as e:
            print('✗', u, e, file=sys.stderr); continue
        if a.olc:
            cmd = [sys.executable, str(KOK / 'analiz/araclar/olc.py'), str(mp4), '--ad', b['id'],
                   '--cikti', str(olcum / f"{b['id']}.json")] + (['--metin'] if a.metin else [])
            subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL)
            j = json.load(open(olcum / f"{b['id']}.json", encoding='utf-8')); j['kaynak'] = b
            json.dump(j, open(olcum / f"{b['id']}.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\nKarşılaştırmak için: python analiz/araclar/karsilastir.py <videonun_olcumu.json> --ref analiz/olcum/{a.nis}/')
