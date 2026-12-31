"""Channel audit from YouTube's public pages: free, no API key. Needs `pip install yt-dlp`.
  python3 audit.py channels.txt out.json     (one @handle per line, optional "  # note")
Upload dates are YouTube's rounded ages ("2 months ago"), so anything built on age is approximate."""
import concurrent.futures as cf, json, statistics as st, subprocess, sys, time, urllib.parse

def ytdlp(url, *args):
    r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--flat-playlist', '-J', *args, url], capture_output=True, text=True, timeout=60)
    if r.returncode: raise RuntimeError((r.stderr or r.stdout).strip() or 'yt-dlp failed')
    return json.loads(r.stdout)

def subscribers(handle):
    """The channel page only shows them inside changing markup (and lists sidebar channels too), so search for the handle and match it exactly."""
    d = ytdlp('https://www.youtube.com/results?search_query=' + urllib.parse.quote(handle) + '&sp=EgIQAg%3D%3D', '--playlist-end', '10')
    return next((e.get('channel_follower_count') for e in (d.get('entries') or []) if (e.get('uploader_id') or '').lower() == handle.lower()), None)

def summary(vids, now=None):
    """Median and hit rate over long videos (4 min+) old enough (30 days) to have found their audience."""
    now = now or time.time()
    old = [v for v in vids if v['age'] is not None and v['age'] >= 30][:30]
    if not old: return {'n': 0}
    med = st.median(v['views'] for v in old)
    return {'n': len(old), 'median': int(med), 'max': max(v['views'] for v in old), 'hit3x': round(sum(v['views'] >= 3 * med for v in old) / len(old), 2) if med > 0 else 0.0,
            'minutes': round(st.median(v['min'] for v in old), 1), 'last90d': sum(v['age'] is not None and v['age'] <= 90 for v in vids), 'oldest_days': max(v['age'] for v in vids if v['age'] is not None)}

def channel(handle):
    try:
        d = ytdlp(f'https://www.youtube.com/{handle}/videos', '--playlist-end', '100', '--extractor-args', 'youtubetab:approximate_date'); now = time.time()
        entries = d.get('entries') or []
        vids = [{'id': e['id'], 'title': e['title'], 'views': e['view_count'], 'min': round(e['duration'] / 60, 1),
                 'age': round((now - e['timestamp']) / 86400) if e.get('timestamp') else None}
                for e in entries if e and e.get('view_count') is not None and (e.get('duration') or 0) >= 240]
        return {'handle': handle, 'name': d['channel'], 'subs': subscribers(handle), 'listed': len(entries), **summary(vids), 'videos': vids}
    except Exception as ex:
        return {'handle': handle, 'error': f'{type(ex).__name__}: {ex}'[:200]}

def selftest():
    s = summary([{'views': v, 'min': 10, 'age': a} for v, a in ((100, 40), (100, 50), (900, 60), (5, 2))])
    assert (s['n'], s['median'], s['hit3x'], s['last90d']) == (3, 100, .33, 4), s

if __name__ == '__main__':
    selftest()
    if len(sys.argv) < 3: sys.exit('selftest ok')
    with open(sys.argv[1], encoding='utf-8') as f: handles = [h for h in (line.split('#')[0].strip() for line in f) if h]
    with cf.ThreadPoolExecutor(6) as ex: out = list(ex.map(channel, handles))
    with open(sys.argv[2], 'w', encoding='utf-8') as f: json.dump(out, f, ensure_ascii=False, indent=0)
    for c in sorted(out, key=lambda c: -(c.get('median') or 0)):
        print(c['handle'], '|', c.get('error') or ' '.join(f'{k}={c.get(k)}' for k in ('subs', 'median', 'max', 'hit3x', 'minutes', 'last90d', 'oldest_days', 'n')))
