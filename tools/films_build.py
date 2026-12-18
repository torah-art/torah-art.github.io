#!/usr/bin/env python3
"""Film pages: films/<slug>.html from films/data/films.json and the shared page template.

Run after editing films.json:  python3 tools/films_build.py --repo <site root>
"""
import argparse, html, json, os, re

BASE = 'https://torah-art.github.io/'
CSS = ('<style id="film-css">'
       '.film-hero{margin:0 auto 28px;max-width:1040px;padding:0 20px}'
       '.film-hero img{display:block;width:100%;height:auto;border-radius:6px}'
       '.film .facts{font-weight:600;margin:0 0 18px}'
       '.film h2{margin-top:36px}'
       '.film .orderbtn{display:inline-block;margin:6px 0 10px;padding:12px 22px;border-radius:999px;background:var(--accent);color:#fff;font-weight:600;text-decoration:none}'
       '.film .orderbtn:hover{opacity:.9}'
       '.film .others{margin-top:30px}'
       '</style>')


def vid(v):
    e = html.escape
    return (f'<div class="video"><div class="frame"><iframe src="https://www.youtube-nocookie.com/embed/{e(v["id"])}" '
            f'loading="lazy" allowfullscreen title="{e(v["title"])}"></iframe></div><p class="lab">{e(v["title"])}</p></div>')


def render(tpl, f, films):
    e = html.escape
    url = f'{BASE}films/{f["slug"]}.html'
    t = f'{f["title"]}: {f["kind"]} by Ephraim Kalish · TORAART'
    img = f'{BASE}films/{f["img"]}'
    s = tpl
    s = re.sub(r'<title>.*?</title>', f'<title>{e(t)}</title>', s, count=1)
    for pat, val in [(r'(<meta name="description" content=")[^"]*', e(f['description'])),
                     (r'(rel="canonical" href=")[^"]*', url),
                     (r'(property="og:title" content=")[^"]*', e(t)),
                     (r'(property="og:description" content=")[^"]*', e(f['description'])),
                     (r'(property="og:url" content=")[^"]*', url),
                     (r'(property="og:image" content=")[^"]*', img),
                     (r'(property="og:image:width" content=")[^"]*', str(f['w'])),
                     (r'(property="og:image:height" content=")[^"]*', str(f['h'])),
                     (r'(name="twitter:image" content=")[^"]*', img)]:
        s = re.sub(pat, lambda m, v=val: m.group(1) + v, s, count=1)
    s = s.replace('</head>', CSS + '\n</head>', 1)
    body = ''.join(f'<p>{p}</p>' for p in f['body'])
    tr = f'<h2>Trailer</h2>{vid(f["trailer"])}' if f.get('trailer') else ''
    fr = ''
    if f.get('fragments'):
        fr = '<h2>Fragments from the film</h2>' + ''.join(vid(v) for v in f['fragments'])
    order = (f'<h2>Order the film</h2><p>{e(f["order_note"])}</p>'
             f'<p><a class="orderbtn" href="{e(f["etsy"])}">Order the film on Etsy</a></p>'
             '<p>For questions about the film, or for a licence for public or commercial screening, '
             '<a href="../index.html#contact-author">write to the author</a>.</p>')
    rel = ''
    if f.get('articles'):
        rel = '<p class="others">On the site: ' + ', '.join(f'<a href="{e(h)}">{e(x)}</a>' for h, x in f['articles']) + '</p>'
    oth = [o for o in films if o['slug'] != f['slug']]
    rel += '<p>Other films: ' + ', '.join(f'<a href="{o["slug"]}.html">{e(o["title"])}</a>' for o in oth) + '</p>'
    rel += '<p><a href="../books/index.html#films">All books and films by Ephraim Kalish</a></p>'
    main = (f'<main>\n<figure class="film-hero"><img src="{f["img"]}" alt="{e(f["alt"])}" width="{f["w"]}" height="{f["h"]}"></figure>'
            f'<article class="narrow about-art film" data-pagefind-body><p class="kicker">{e(f["kind"])}</p><h1>{e(f["title"])}</h1>'
            f'<div class="body"><p class="facts">{e(f["facts"])}</p>{body}{tr}{fr}{order}{rel}</div></article>\n</main>')
    return re.sub(r'<main>.*?</main>', lambda m: main, s, count=1, flags=re.S)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    root = ap.parse_args().repo
    tpl = open(os.path.join(root, 'studio', 'data', 'template.tpl')).read()
    films = json.load(open(os.path.join(root, 'films', 'data', 'films.json')))
    for f in films:
        open(os.path.join(root, 'films', f['slug'] + '.html'), 'w').write(render(tpl, f, films))
        print('films/' + f['slug'] + '.html')


if __name__ == '__main__':
    main()
