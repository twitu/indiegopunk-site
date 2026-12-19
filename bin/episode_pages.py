#!/usr/bin/env python3
"""Build a page for each episode, plus an episode list, from episodes.json.

  bin/episode_pages.py build    Write episodes/index.html and episodes/<slug>/index.html, add missing slugs to episodes.json, update sitemap.xml.
  bin/episode_pages.py test     Run the self-check.

An episode needs "no", "id", "title", "text". Optional fields (written by hand, never overwritten):
  slug      page address. Made from the title when missing.
  date      YYYY-MM-DD, the day the video went public.
  summary   list of paragraphs.
  chapters  list of [time, title], for example ["05:03", "How did this chat happen?"].
  links     list of [label, url], for example ["Pixel Doors", "https://www.pixeldoors.com/"].
First names only. No personal links.
"""
import html, json, re, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import blog  # page(), SITE, CSS

DATA, OUT, SITE = ROOT / "episodes.json", ROOT / "episodes", blog.SITE
EXTRA_CSS = """
.ep-list { display: grid; gap: 20px; }
.chapters { margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; }
.chapters a { color: var(--yellow); text-decoration: none; }
.chapters a:hover { text-decoration: underline; }
.chapters span { color: var(--pink); margin-right: 10px; }
.linkrow { display: flex; flex-wrap: wrap; gap: 10px 18px; margin: 0; padding: 0; list-style: none; }
"""


def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", re.sub(r"\([^)]*\)", lambda m: m.group(0), title.lower())).strip("-")
    return s[:70].rstrip("-")


def with_slugs(eps):
    used, out = set(), []
    for e in eps:
        e = dict(e)
        s = e.get("slug") or slugify(e["title"])
        while s in used:
            s += "-" + e["no"].split()[-1]
        e["slug"] = s
        used.add(s)
        out.append(e)
    return out


def secs(t):
    p = [int(x) for x in t.split(":")]
    return p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]


def episode_page(e):
    x, url = html.escape, f"{SITE}/episodes/{e['slug']}/"
    num = e["no"].split()[-1]
    title = f"{e['title']} (Episode {num}) | Indie Go Punk"
    desc = e["text"]
    vid = {"@type": "VideoObject", "name": e["title"], "description": e["text"], "thumbnailUrl": f"https://i.ytimg.com/vi/{e['id']}/hqdefault.jpg",
           "embedUrl": f"https://www.youtube-nocookie.com/embed/{e['id']}", "contentUrl": f"https://www.youtube.com/watch?v={e['id']}"}
    if e.get("date"):
        vid["uploadDate"] = e["date"]
    ld = {"@context": "https://schema.org", "@type": "PodcastEpisode", "name": e["title"], "description": e["text"], "url": url,
          "episodeNumber": int(num), "partOfSeries": {"@type": "PodcastSeries", "name": "Indie Go Punk", "url": f"{SITE}/"}}
    if e.get("date"):   # Google needs uploadDate for a VideoObject, so no date means no video markup
        ld["datePublished"] = e["date"]
        ld["associatedMedia"] = vid
    body = f'  <article class="prose">\n    <span class="by">Episode {x(num)}</span>\n    <h1>{x(e["title"])}</h1>\n    <p class="lede">{x(e["text"])}</p>\n'
    body += (f'    <div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{e["id"]}" title="{x(e["title"])}" loading="lazy" '
             'allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen></iframe></div>\n')
    for p in e.get("summary", []):
        body += f"    <p>{x(p)}</p>\n"
    if e.get("chapters"):
        body += '    <h2>Chapters</h2>\n    <ul class="chapters">\n' + "".join(
            f'      <li><span>{x(t)}</span><a href="https://www.youtube.com/watch?v={e["id"]}&amp;t={secs(t)}s" rel="noopener">{x(n)}</a></li>\n'
            for t, n in e["chapters"]) + "    </ul>\n"
    if e.get("links"):
        body += '    <h2>Links</h2>\n    <ul class="linkrow">\n' + "".join(
            f'      <li><a href="{x(u)}" rel="noopener">{x(l)}</a></li>\n' for l, u in e["links"]) + "    </ul>\n"
    body += (f'    <p><a href="https://www.youtube.com/watch?v={e["id"]}" rel="noopener">Watch on YouTube</a> &middot; '
             '<a href="https://www.youtube.com/@indiegopunk?sub_confirmation=1" rel="noopener">Subscribe</a></p>\n  </article>\n'
             '  <a class="back" href="/episodes/">&larr; All episodes</a>')
    return blog.page(title, desc, url, "video.episode", ld, body).replace("</style>", EXTRA_CSS + "</style>", 1)


def list_page(eps):
    x = html.escape
    items = "".join(f'\n    <article class="post"><span class="by">{x(e["no"])}</span><h2><a href="/episodes/{e["slug"]}/">{x(e["title"])}</a></h2><p>{x(e["text"])}</p></article>' for e in eps)
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Indie Go Punk episodes", "url": f"{SITE}/episodes/",
          "hasPart": [{"@type": "PodcastEpisode", "name": e["title"], "url": f"{SITE}/episodes/{e['slug']}/", "episodeNumber": int(e["no"].split()[-1])} for e in eps]}
    body = ('  <header>\n    <h1>All <em>episodes</em></h1>\n    <p class="lede">Indie game makers talk about making games and getting players.</p>\n  </header>\n'
            f'  <section class="posts" aria-label="Episodes">{items}\n  </section>')
    return blog.page("Episodes | Indie Go Punk", "Every Indie Go Punk episode: founders, developers, artists and publishers talk about making indie games.",
                     f"{SITE}/episodes/", "website", ld, body).replace("</style>", EXTRA_CSS + "</style>", 1)


def build():
    raw = json.loads(DATA.read_text())
    eps = with_slugs(raw)
    if eps != raw:
        DATA.write_text(json.dumps(eps, indent=2, ensure_ascii=False) + "\n")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / "index.html").write_text(list_page(eps))
    for e in eps:
        (OUT / e["slug"]).mkdir()
        (OUT / e["slug"] / "index.html").write_text(episode_page(e))
    from jams import sitemap
    sitemap()
    print(f"ok: {len(eps)} episode pages")


def test():
    assert slugify("Your Game Will Probably Fail (and What to Do About It)").startswith("your-game-will-probably-fail-and-what")
    eps = with_slugs([{"no": "Episode 1", "title": "A"}, {"no": "Episode 2", "title": "A"}, {"no": "Episode 3", "title": "B", "slug": "keep"}])
    assert [e["slug"] for e in eps] == ["a", "a-2", "keep"], eps
    assert secs("05:03") == 303 and secs("1:02:03") == 3723
    e = {"no": "Episode 9", "id": "abcdefghijk", "title": "T <x>", "text": "D", "slug": "t", "chapters": [["00:16", "Q?"]], "links": [["L", "https://e.com/"]], "date": "2026-12-19"}
    h = episode_page(e)
    assert "T &lt;x&gt;" in h and "&amp;t=16s" in h and "uploadDate" in h and 'rel="canonical" href="https://indiegopunk.com/episodes/t/"' in h
    print("ok")


if __name__ == "__main__":
    {"build": build, "test": test}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
