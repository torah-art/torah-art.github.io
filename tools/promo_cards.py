#!/usr/bin/env python3
"""At the end of every article: a card leading to the book or film on the article's theme.

The theme comes from the article's groups on the rubric pages (articles/<rubric>/index.html).
Re-running replaces the existing card. Articles about the books and films themselves get none.

    python3 tools/promo_cards.py --repo <site root>
"""
import argparse, glob, html, os, re

P = {
    'bezalel': dict(href='../bezalel-book/index.html', img='../bezalel-book/assets/img/cover-square.jpg',
                    kind='The book', title="Bezalel. The Mystery of the Artist's Lineage",
                    line="Four names, Bezalel son of Uri, son of Hur, of the tribe of Yehuda, read as one message about the artist's calling (Exod 31:2).",
                    btn='About the book',
                    extra=('../films/bezalel-son-of-light.html', 'Watch the trailer of the film Bezalel – Son of Light')),
    'yuval': dict(href='../yuval-book/index.html', img='../yuval-book/assets/img/page-title-full.jpg',
                  kind='The book', title='Rediscovering the God-Called Artist',
                  line='Biblical foundations for creativity: Yuval, son of Lemekh, the father of all who play the harp and flute (Gen 4:21), and the calling of every artist.',
                  btn='About the book', extra=None),
    'esther': dict(href='../esther-book/', img='../esther-book/assets/img/cover-small.jpg',
                   kind='The book', title='Esther Takes the Stage. A Purim Play',
                   line='A picture book for children aged 5 to 8: the story of Queen Esther, staged by children.',
                   btn='About the book', extra=None),
    'shofar': dict(href='../films/the-voice-of-shofar.html', img='../films/img/the-voice-of-shofar.jpg',
                   kind='The film', title='The Voice of Shofar',
                   line='A documentary film on the shofar, the giving of the Torah at Sinai and the calling of Israel. Music by Daniel Kruglov.',
                   btn='Watch the trailer',
                   extra=('../films/shofar-experience.html', 'See also the film Shofar Experience')),
}

# group title on the rubric pages -> product, in order of priority
RULES = [
    ('My Books', None),
    ('Purim', 'esther'),
    ('Bezalel', 'bezalel'),
    ('The Shofar and Yom Teruah', 'shofar'), ('The Shofar', 'shofar'), ('Shavuot and Sinai', 'shofar'),
    ('Jubal and Music', 'yuval'), ('Music and Films', 'yuval'),
    ("The Artist's Calling", 'yuval'), ("Faith and the Artist's Calling", 'yuval'), ('The Artist and the Church', 'yuval'),
]
DEFAULT = 'bezalel'
SKIP = {'bezalel-son-of-light-the-film.html', 'the-voice-of-shofar-the-film.html',
        'hearing-the-voice-of-the-shofar-the-film-shofar-experience.html'}

CSS = ('.promo{display:flex;gap:18px;align-items:center;margin:40px 0 8px;padding:18px;border:1px solid rgba(0,0,0,.1);border-radius:10px;background:#faf6ef}'
       '.promo img{width:110px;height:110px;object-fit:cover;border-radius:6px;flex:none}'
       '.promo small{display:block;text-transform:uppercase;letter-spacing:.08em;font-size:12px;color:#b8501c;font-weight:700}'
       '.promo strong{display:block;font-family:"EB Garamond",Georgia,serif;font-size:22px;color:#13284a;line-height:1.25;margin:2px 0 6px}'
       '.promo p{margin:0 0 10px;font-size:15px;line-height:1.45}'
       '.promo .pbtn{display:inline-block;padding:9px 18px;border-radius:999px;background:#b8501c;color:#fff!important;font-weight:600;text-decoration:none!important;font-size:15px}'
       '.promo .pextra{display:block;margin-top:8px;font-size:14px}'
       '@media (max-width:560px){.promo{flex-direction:column;align-items:flex-start}.promo img{width:100%;height:auto;aspect-ratio:3/2}}')


def groups(root):
    g = {}
    for f in glob.glob(os.path.join(root, 'articles', '*', 'index.html')):
        s = open(f).read()
        for m in re.finditer(r'<span class="amg__t">([^<]*)</span>(.*?)(?=<span class="amg__t">|$)', s, re.S):
            t = html.unescape(m.group(1))
            for sl in re.findall(r'<a href="\.\./([^"/]+\.html)"', m.group(2)):
                g.setdefault(sl, set()).add(t)
    return g


def card(k):
    p = P[k]
    e = html.escape
    x = f'<a class="pextra" href="{p["extra"][0]}">{e(p["extra"][1])}</a>' if p['extra'] else ''
    return (f'<aside class="promo" data-promo="{k}"><a href="{p["href"]}"><img src="{p["img"]}" alt="" loading="lazy"></a>'
            f'<div><small>{p["kind"]} by Ephraim Kalish</small><strong>{e(p["title"])}</strong><p>{e(p["line"])}</p>'
            f'<a class="pbtn" href="{p["href"]}">{p["btn"]}</a>{x}</div></aside>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    root = ap.parse_args().repo
    css = os.path.join(root, 'articles', 'style.css')
    s = open(css).read()
    if '.promo{' not in s:
        open(css, 'w').write(s + '\n' + CSS + '\n')
    g = groups(root)
    stat = {}
    for f in sorted(glob.glob(os.path.join(root, 'articles', '*.html'))):
        sl = os.path.basename(f)
        s = open(f).read()
        if '</article>' not in s:
            continue
        s0 = s
        s = re.sub(r'<aside class="promo".*?</aside>', '', s, flags=re.S)
        k = DEFAULT
        if sl in SKIP:
            k = None
        else:
            gs = g.get(sl, set())
            for t, prod in RULES:
                if t in gs:
                    k = prod
                    break
        if k:
            i = s.find('</article>')
            s = s[:i] + card(k) + s[i:]
        stat[k] = stat.get(k, 0) + 1
        if s != s0:
            open(f, 'w').write(s)
    print(stat)


if __name__ == '__main__':
    main()
