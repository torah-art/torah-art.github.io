#!/usr/bin/env python3
"""My Etsy Studio pages.

Each holiday has studio/data/<slug>.json. This script renders studio/<slug>.html for every
holiday and writes studio/index.html as a copy of the current one: the first holiday (by its
"ends" date) whose last day has not yet passed in Israel. If every holiday has passed, the last
one stays. The menu item "My Etsy Studio" always points to studio/.

Close holidays: when the next holiday starts within NEXT_DAYS days, studio/index.html gets a
"Coming next" block with that holiday's prints and a link to its page. The autumn feasts
(Rosh Hashanah, Yom Kippur, Sukkot, Simchat Torah) share one page, e.g. fall-feasts-2027.json,
whose "ends" is Simchat Torah.

Run daily by the publish workflow:  python3 tools/studio_build.py --repo <site root>
"""
import argparse, datetime, glob, html, json, os, re
from zoneinfo import ZoneInfo

SHOP = 'https://amendesignshop.etsy.com/'
NEXT_DAYS = 42
BASE = 'https://torah-art.github.io/'
CSS = ('<style id="studio-css">'
       '.studio-hero{margin:0 auto 28px;max-width:1240px;padding:0 20px}'
       '.studio-hero img{display:block;width:100%;height:auto;border-radius:6px}'
       '.studio .when{font-weight:600;margin:0 0 18px}'
       '.studio h2{margin-top:36px}'
       '.studio .prods{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:18px;margin:18px 0 8px}'
       '.studio .prod{display:flex;flex-direction:column;gap:8px;text-decoration:none;color:inherit}'
       '.studio .prod img{width:100%;aspect-ratio:1/1;object-fit:cover;border-radius:4px;display:block}'
       '.studio .prod span{font-weight:600;line-height:1.35}'
       '.studio .prod small{color:var(--accent);font-weight:600}'
       '.studio .shopbtn{display:inline-block;margin:14px 0 6px;padding:12px 22px;border-radius:999px;background:var(--accent);color:#fff;font-weight:600;text-decoration:none}'
       '.studio .shopbtn:hover{opacity:.9}'
       '.studio .onsite{margin-top:30px}@media (max-width:480px){.books-btn .lg{display:none}}'
       '.studio .next{margin-top:40px;padding-top:26px;border-top:1px solid rgba(0,0,0,.12)}'
       '.studio .next .kicker{margin-bottom:4px}'
       '</style>')


def render(tpl, d, is_index, nxt=None):
    e = html.escape
    url = f'{BASE}studio/{d["slug"]}.html'
    head_title = f'{d["title"]} · My Etsy Studio · TORAART'
    s = tpl
    s = re.sub(r'<title>.*?</title>', f'<title>{e(head_title)}</title>', s, count=1)
    s = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + e(d['description']), s, count=1)
    s = re.sub(r'(rel="canonical" href=")[^"]*', lambda m: m.group(1) + url, s, count=1)
    s = re.sub(r'(property="og:title" content=")[^"]*', lambda m: m.group(1) + e(head_title), s, count=1)
    s = re.sub(r'(property="og:description" content=")[^"]*', lambda m: m.group(1) + e(d['description']), s, count=1)
    s = re.sub(r'(property="og:url" content=")[^"]*', lambda m: m.group(1) + url, s, count=1)
    s = re.sub(r'(property="og:image" content=")[^"]*', lambda m: m.group(1) + f'{BASE}studio/{d["og"]}', s, count=1)
    s = re.sub(r'(property="og:image:width" content=")[^"]*', r'\g<1>1200', s, count=1)
    s = re.sub(r'(property="og:image:height" content=")[^"]*', r'\g<1>630', s, count=1)
    s = re.sub(r'(name="twitter:image" content=")[^"]*', lambda m: m.group(1) + f'{BASE}studio/{d["og"]}', s, count=1)
    s = s.replace('</head>', CSS + '\n</head>', 1)
    # the orange header button leads to the shop here, as on the book sites
    s = s.replace('<a class="books-btn" href="../articles/../books/index.html">Books</a>', f'<a class="books-btn" href="{SHOP}"><span class=\"lg\">Shop on </span>Etsy</a>', 1)
    if d['products']:
        cards = ''.join(
            f'<a class="prod" href="{e(p["url"])}"><img src="{e(p["img"])}" alt="" loading="lazy">'
            f'<span>{e(p["title"])}</span><small>View on Etsy</small></a>' for p in d['products'])
        prods = f'<p>{e(d["products_intro"])}</p><div class="prods">{cards}</div>'
    else:
        prods = f'<p>{e(d["products_empty"])}</p>'
    rel = ''
    if d.get('related'):
        rel = '<p class="onsite">On the site: ' + ', '.join(f'<a href="{e(h)}">{e(t)}</a>' for h, t in d['related']) + '</p>'
    body = ''.join(f'<p>{p}</p>' for p in d['body'])
    main = (f'<main>\n<figure class="studio-hero"><picture><source media="(max-width:700px)" srcset="{d["og"]}"><img src="{d["hero"]}" alt="{e(d["alt"])}" width="{d["hero_w"]}" height="{d["hero_h"]}"></picture></figure>'
            f'<article class="narrow about-art studio" data-pagefind-body><p class="kicker">My Etsy Studio</p><h1>{e(d["title"])}</h1>'
            f'<div class="body"><p class="when">{e(d["when"])}</p>{body}'
            f'<h2>Prints for the feast</h2>{prods}'
            f'<p><a class="shopbtn" href="{SHOP}">Visit My Etsy Studio</a></p>{rel}{coming(nxt)}</div></article>\n</main>')
    s = re.sub(r'<main>.*?</main>', lambda m: main, s, count=1, flags=re.S)
    return s


def cards(d):
    e = html.escape
    return ''.join(
        f'<a class="prod" href="{e(p["url"])}"><img src="{e(p["img"])}" alt="" loading="lazy">'
        f'<span>{e(p["title"])}</span><small>View on Etsy</small></a>' for p in d['products'])


def coming(n):
    if not n:
        return ''
    e = html.escape
    out = (f'<section class="next"><p class="kicker">Coming next</p><h2><a href="{n["slug"]}.html">{e(n["title"])}</a></h2>'
           f'<p class="when">{e(n["when"])}</p>')
    if n['products']:
        out += f'<div class="prods">{cards(n)}</div>'
    return out + f'<p><a href="{n["slug"]}.html">About {e(n["holiday"])} and its prints</a></p></section>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    a = ap.parse_args()
    root = a.repo
    tpl = open(os.path.join(root, 'studio', 'data', 'template.tpl')).read()
    data = sorted((json.load(open(f)) for f in glob.glob(os.path.join(root, 'studio', 'data', '*.json'))), key=lambda d: d['ends'])
    if not data:
        return
    for d in data:
        out = render(tpl, d, False)
        p = os.path.join(root, 'studio', d['slug'] + '.html')
        if not os.path.exists(p) or open(p).read() != out:
            open(p, 'w').write(out)
    today = datetime.datetime.now(ZoneInfo('Asia/Jerusalem')).date().isoformat()
    cur = next((d for d in data if d['ends'] >= today), data[-1])
    i = data.index(cur)
    nxt = data[i + 1] if i + 1 < len(data) else None
    if nxt and (datetime.date.fromisoformat(nxt.get('starts', nxt['ends'])) - datetime.date.fromisoformat(today)).days > NEXT_DAYS:
        nxt = None
    page = render(tpl, cur, True, nxt)
    # index.html sits in the same folder, so all relative links stay valid
    p = os.path.join(root, 'studio', 'index.html')
    if not os.path.exists(p) or open(p).read() != page:
        open(p, 'w').write(page)
        print('studio/ now shows', cur['slug'])


if __name__ == '__main__':
    main()
