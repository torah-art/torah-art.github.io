#!/usr/bin/env python3
"""Rubric feeds for Pinterest: rss/<rubric>.xml.

A feed holds
  - old articles from tools/pinterest-queue.csv whose date has come (pubDate = the queue date);
  - new articles of the site (pages with article:published_time) published on or before today.
Left out: articles listed in tools/pinterest-pinned.csv (already pinned by hand) and
articles whose og:image is the site's default share-toraart.jpg.

Today is the date in Israel; it can be set with --date YYYY-MM-DD or the TA_TODAY variable.
The rubric of a page comes from the link in its p.kicker, the picture from og:image.
Run from anywhere: python3 tools/build_pin_feeds.py [--date YYYY-MM-DD] [--repo PATH]
"""
import argparse, csv, datetime, email.utils, glob, html, os, re, sys

BASE = 'https://torah-art.github.io/'
RUBRICS = {  # rubric key: (feed title, Pinterest board name)
    'art-midrash': 'Art Midrash',
    'bible-and-artist': 'The Bible and the Artist',
    'language': 'The Language of the Bible',
    'artifacts': 'Artifacts',
    'feasts': 'The Feasts of the LORD',
    'israel-church': 'Israel and the Church',
    'galleries': 'Galleries',
    'travels': 'Travels',
}
BOARD_TO_KEY = {v: k for k, v in RUBRICS.items()}


def meta(s, prop):
    m = re.search(r'<meta (?:property|name)="%s" content="([^"]*)"' % re.escape(prop), s)
    return html.unescape(m.group(1)) if m else ''


def page_info(path):
    s = open(path, encoding='utf-8').read()
    k = re.search(r'<p class="kicker"[^>]*><a href="([\w-]+)/index\.html"', s)
    t = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    return {
        'rubric': k.group(1) if k else '',
        'title': html.unescape(re.sub(r'<[^>]+>', '', t.group(1))).strip() if t else meta(s, 'og:title'),
        'image': meta(s, 'og:image'),
        'desc': meta(s, 'og:description') or meta(s, 'description'),
        'published': meta(s, 'article:published_time')[:10],
        'noindex': 'name="robots" content="noindex"' in s,
    }


def rfc822(d):
    dt = datetime.datetime.strptime(d, '%Y-%m-%d').replace(hour=12, tzinfo=datetime.timezone.utc)
    return email.utils.format_datetime(dt)


def esc(x):
    return html.escape(x, quote=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date')
    ap.add_argument('--repo', default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    a = ap.parse_args()
    repo = a.repo
    today = a.date or os.environ.get('TA_TODAY') or \
        datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).date().isoformat()
    tools = os.path.join(repo, 'tools')
    pinned = {r['url'].strip() for r in csv.DictReader(open(os.path.join(tools, 'pinterest-pinned.csv'), encoding='utf-8'))}

    pages = {}
    for p in glob.glob(os.path.join(repo, 'articles', '*.html')):
        pages[BASE + 'articles/' + os.path.basename(p)] = p

    items = {k: {} for k in RUBRICS}  # rubric -> url -> item

    def add(key, url, date, info, title=None, image=None):
        if key not in RUBRICS or url in pinned:
            return
        img = image or info.get('image', '')
        if not img or img.endswith('/share-toraart.jpg'):
            return
        items[key][url] = {'url': url, 'date': date, 'title': title or info.get('title', ''), 'image': img,
                           'desc': info.get('desc', '')}

    # old articles from the queue
    for r in csv.DictReader(open(os.path.join(tools, 'pinterest-queue.csv'), encoding='utf-8')):
        d = r['date'].strip()
        if d > today:
            continue
        url = r['url'].strip()
        key = BOARD_TO_KEY.get(r['board'].strip())
        info = page_info(pages[url]) if url in pages else {}
        if info.get('noindex'):
            continue
        add(key, url, d, info, title=r['title'].strip() or None, image=info.get('image') or r['image'].strip())

    # new articles of the site
    for url, p in pages.items():
        info = page_info(p)
        d = info['published']
        if not d or d > today or info['noindex']:
            continue
        add(info['rubric'], url, d, info)

    os.makedirs(os.path.join(repo, 'rss'), exist_ok=True)
    for key, name in RUBRICS.items():
        lst = sorted(items[key].values(), key=lambda x: (x['date'], x['url']), reverse=True)
        body = ''.join(
            f'<item><title>{esc(x["title"])}</title><link>{esc(x["url"])}</link>'
            f'<guid isPermaLink="true">{esc(x["url"])}</guid><pubDate>{rfc822(x["date"])}</pubDate>'
            f'<description>{esc(x["desc"])}</description>'
            f'<media:content url="{esc(x["image"])}" medium="image"/></item>' for x in lst)
        last = f'<lastBuildDate>{rfc822(lst[0]["date"])}</lastBuildDate>' if lst else ''  # changes only when the items change
        feed = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
                f'<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
                f'<title>TORAART · {esc(name)}</title><link>{BASE}articles/{key}/index.html</link>'
                f'<atom:link href="{BASE}rss/{key}.xml" rel="self" type="application/rss+xml"/>'
                f'<description>{esc(name)}: articles of TORAART by Ephraim Kalish</description>'
                f'<language>en</language>{last}{body}</channel></rss>\n')
        out = os.path.join(repo, 'rss', key + '.xml')
        old = open(out, encoding='utf-8').read() if os.path.exists(out) else ''
        if old != feed:
            open(out, 'w', encoding='utf-8').write(feed)
        print(f'{key}: {len(lst)} item(s)')


if __name__ == '__main__':
    main()
