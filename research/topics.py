"""Which topics broke out in the past year, and for how small a channel? Free, no API key. Needs yt-dlp.
  python3 topics.py topics.txt out.csv     (each line: search words | words the title must contain, comma-separated)
  python3 topics.py formats.txt out.csv formats     (the same for title formats: searches the words as they are)
Search results are a sample (first 40), and YouTube's "this year" filter lets some older videos through:
open a video and check its date before you quote it."""
import concurrent.futures as cf, csv, pathlib, sys, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from audit import subscribers, ytdlp

LONG_THIS_YEAR = 'EgQIBRAB'  # YouTube's own search filter: uploaded this year, videos
def search(line, extra=' explained documentary'):
    query, must = (x.strip() for x in line.split('|', 1))
    try: found = ytdlp('https://www.youtube.com/results?search_query=' + urllib.parse.quote(query + extra) + '&sp=' + LONG_THIS_YEAR, '--playlist-end', '40').get('entries') or []
    except Exception as ex: print('FAILED', query, ex, file=sys.stderr); return query, None
    return query, on_topic(found, must)

def on_topic(videos, must):
    return [v for v in videos if v and v.get('title') and (v.get('duration') or 0) >= 480 and v.get('view_count') is not None and any(w.strip() in v['title'].lower() for w in must.split(','))]

def subs(handle):
    try: return subscribers(handle)
    except Exception: return None

if __name__ == '__main__':
    v = {'title': 'Enron Story', 'duration': 900, 'view_count': 5}
    assert on_topic([v, {**v, 'duration': 60}, {**v, 'title': 'Cats'}, {**v, 'view_count': None}], 'enron, skilling') == [v]
    if len(sys.argv) < 3: sys.exit('selftest ok')
    with open(sys.argv[1], encoding='utf-8') as f: queries = [l for l in f if '|' in l and not l.lstrip().startswith('#')]
    with cf.ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(lambda l: search(l, *[''] * (sys.argv[3:] == ['formats'])), queries))
        big = {v['uploader_id'] for vs in res.values() for v in vs or [] if v['view_count'] >= 80000 and v.get('uploader_id')}
        size = dict(zip(big, ex.map(subs, big)))
    with open(sys.argv[2], 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['topic', 'videos_found', 'channels', 'over_100k', 'under_1k', 'best_views', 'best_small_channel_views', 'its_subs', 'its_handle', 'its_title'])
        for q, vs in res.items():
            if vs is None: w.writerow([q, 'search failed']); continue
            n = [v['view_count'] for v in vs]
            s = max((v for v in vs if size.get(v.get('uploader_id')) is not None and size[v['uploader_id']] < 50000 and v['view_count'] >= 80000), key=lambda v: v['view_count'], default=None)
            w.writerow([q, len(n), len({v.get('uploader_id') for v in vs}), sum(x >= 1e5 for x in n), sum(x < 1000 for x in n), max(n, default=0)] + ([s['view_count'], size[s['uploader_id']], s['uploader_id'], s['title']] if s else [''] * 4))
