"""Fetch the 50 public replays on the teaching server (read-only public API).

Usage: python3 fetch_replays.py <jsonl> <outdir>
"""
import json, os, ssl, sys, time, urllib.request

BASE = 'https://<SERVER>:20150/api/matches/'
ctx = ssl.create_default_context()


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    recs = [json.loads(l) for l in open(src, encoding='utf-8') if l.strip()]
    ok = fail = 0
    for r in recs:
        mid = r['match_id']
        p = os.path.join(outdir, mid + '.json')
        if os.path.exists(p) and os.path.getsize(p) > 1000:
            ok += 1
            continue
        url = BASE + mid + '/replay'
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'v10ln3-analysis'})
                with urllib.request.urlopen(req, timeout=60, context=ctx) as resp:
                    data = resp.read()
                obj = json.loads(data.decode('utf-8'))
                with open(p, 'w', encoding='utf-8') as fh:
                    json.dump(obj, fh, ensure_ascii=False)
                ok += 1
                break
            except Exception as e:
                print('retry', mid, repr(e)[:120])
                time.sleep(3 + 3 * attempt)
        else:
            fail += 1
            print('FAIL', mid)
    print(f'fetched ok={ok} fail={fail}')


if __name__ == '__main__':
    main()
