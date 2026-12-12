#!/usr/bin/env python3
"""Rubric feeds for Pinterest: rss/<rubric>.xml.

An article goes into the feed of every rubric it is listed in (articles/<rubric>/ list pages),
on one and the same day:
  - old articles from tools/pinterest-queue.csv on their queue date (pubDate = that date);
    a row with a rubric in the last column adds one more board for an article already pinned;
    rows dated up to CUTOVER were published on one board only and keep their plain address;
  - new articles of the site (pages with article:published_time) on the day of publication.
Each rubric gets its own item: link with ?utm_source=pinterest&utm_campaign=<rubric>,
guid <article>#<rubric>, and title, description and picture from tools/pin_texts.json
(key "<article address>#<rubric>"); without an entry, the article's title and og:description.
Picture: the main rubric (p.kicker) takes og:image, the others the article's own pictures
in the order they appear, then og:image when they run out.
Left out: articles in tools/pinterest-pinned.csv (pinned by hand; only their extra rubric rows
from the queue go out) and articles whose og:image is the site's default share-toraart.jpg.

Today is the date in Israel; it can be set with --date YYYY-MM-DD or the TA_TODAY variable.
The rubric of a page comes from the link in its p.kicker, the picture from og:image.
Run from anywhere: python3 tools/build_pin_feeds.py [--date YYYY-MM-DD] [--repo PATH]
"""
import argparse, csv, datetime, email.utils, glob, html, json, os, re, sys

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


CUTOVER = '2026-12-11'  # queue rows up to this date were published on one board, with the plain article address


def article_rubrics(repo):
    """Every rubric whose list pages link to the article (articles/<rubric>/*.html)."""
    mem = {}
    for key in RUBRICS:
        for f in sorted(glob.glob(os.path.join(repo, 'articles', key, '*.html'))):
            for m in re.findall(r'href="\.\./([\w-]+\.html)"', open(f, encoding='utf-8').read()):
                if m != 'index.html':
                    mem.setdefault(BASE + 'articles/' + m, [])
                    if key not in mem[BASE + 'articles/' + m]:
                        mem[BASE + 'articles/' + m].append(key)
    return mem


def own_images(path, og):
    """Pictures of the article itself (articles/img), in the order they appear, without og:image."""
    s = open(path, encoding='utf-8').read()
    body = s[s.find('<div class="body"'):s.find('</article>')]
    out = []
    for m in re.findall(r'<img[^>]*src="(img/[^"]+)"', body):
        u = BASE + 'articles/' + m
        if u != og and u not in out:
            out.append(u)
    return out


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
    tp = os.path.join(tools, 'pin_texts.json')
    texts = json.load(open(tp, encoding='utf-8')) if os.path.exists(tp) else {}

    pages = {}
    for p in glob.glob(os.path.join(repo, 'articles', '*.html')):
        pages[BASE + 'articles/' + os.path.basename(p)] = p
    rubs_of = article_rubrics(repo)
    info_cache = {}

    def info(url):
        if url not in info_cache:
            info_cache[url] = page_info(pages[url]) if url in pages else {}
        return info_cache[url]

    def rubrics(url):
        """Main rubric (kicker) first, then the others."""
        main_r = info(url).get('rubric', '')
        rest = [r for r in rubs_of.get(url, []) if r != main_r]
        return ([main_r] if main_r in RUBRICS else []) + rest

    def image_for(url, key):
        """Main rubric: og:image; the others: the article's own pictures in order; og:image when they run out."""
        og = info(url).get('image', '')
        rs = rubrics(url)
        if key not in rs or rs.index(key) == 0:
            return og
        imgs = own_images(pages[url], og) if url in pages else []
        i = rs.index(key) - 1
        return imgs[i] if i < len(imgs) else og

    items = {k: {} for k in RUBRICS}  # rubric -> guid -> item

    def add(key, url, date, legacy=False, title=None, image=None):
        if key not in RUBRICS:
            return
        inf = info(url)
        if inf.get('noindex'):
            return
        og = inf.get('image', '') or (image or '')
        if not og or og.endswith('/share-toraart.jpg'):
            return  # articles without a picture of their own stay out
        t = {} if legacy else texts.get(f'{url}#{key}', {})  # items already published keep their text
        if legacy:
            link = guid = url
        else:
            link = f'{url}?utm_source=pinterest&utm_campaign={key}'
            guid = f'{url}#{key}'
        items[key][guid] = {
            'link': link, 'guid': guid, 'date': date,
            'title': t.get('title') or title or inf.get('title', ''),
            'desc': t.get('description') or inf.get('desc', ''),
            'image': og if legacy else (t.get('image') or image_for(url, key) or image or og),
        }

    queued = set()
    for r in csv.DictReader(open(os.path.join(tools, 'pinterest-queue.csv'), encoding='utf-8')):
        d = r['date'].strip()
        url = r['url'].strip()
        only = (r.get('rubric') or '').strip()
        queued.add(url)
        if d > today:
            continue
        if only:  # one more board for an article already pinned elsewhere
            add(only, url, d, title=r['title'].strip() or None, image=r['image'].strip() or None)
        elif d <= CUTOVER:  # published on one board before pins went to every rubric
            add(BOARD_TO_KEY.get(r['board'].strip()), url, d, legacy=True, title=r['title'].strip() or None,
                image=r['image'].strip() or None)
        else:  # an old article on its day: every rubric of the article
            for key in rubrics(url):
                add(key, url, d, title=r['title'].strip() or None, image=r['image'].strip() or None)

    # new articles of the site: every rubric, on the day of publication
    for url in pages:
        if url in pinned or url in queued:
            continue
        d = info(url).get('published', '')
        if not d or d > today:
            continue
        for key in rubrics(url):
            add(key, url, d)

    os.makedirs(os.path.join(repo, 'rss'), exist_ok=True)
    for key, name in RUBRICS.items():
        lst = sorted(items[key].values(), key=lambda x: (x['date'], x['guid']), reverse=True)
        body = ''.join(
            f'<item><title>{esc(x["title"])}</title><link>{esc(x["link"])}</link>'
            f'<guid isPermaLink="{"true" if x["guid"] == x["link"] else "false"}">{esc(x["guid"])}</guid><pubDate>{rfc822(x["date"])}</pubDate>'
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
