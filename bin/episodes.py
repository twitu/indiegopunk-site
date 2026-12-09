#!/usr/bin/env python3
"""Keep episodes.json in step with the YouTube channel.

  bin/episodes.py sync    Add any new long-form video to the top of episodes.json.
  bin/episodes.py test    Run the self-check.

Reads the channel's long-form uploads playlist (UULF...), so Shorts and live streams never show up.
Existing entries are never changed: edit a title or blurb in episodes.json by hand and it stays.
"""
import json, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL = "UCzmXom-EYsLtb3XFvvTFYJg"
FEED = f"https://www.youtube.com/feeds/videos.xml?playlist_id=UULF{CHANNEL[2:]}"
DATA = Path(__file__).resolve().parent.parent / "episodes.json"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}


def blurb(desc):
    # First paragraph; if long, cut at the last sentence end that fits.
    p = desc.strip().split("\n\n")[0].replace("\n", " ").strip()
    if len(p) <= 240:
        return p
    cut = p[:240].rfind(". ")
    return p[: cut + 1] if cut > 0 else p[:240].rstrip() + "..."


def parse(xml):
    """Feed entries, newest first, as {id, title, text}."""
    out = []
    for e in ET.fromstring(xml).findall("a:entry", NS):
        out.append({"id": e.findtext("yt:videoId", namespaces=NS), "title": e.findtext("a:title", namespaces=NS).strip(),
                    "text": blurb(e.findtext("m:group/m:description", "", NS))})
    return out


def merge(eps, feed):
    known = {e.get("id") for e in eps}
    new = [v for v in reversed(feed) if v["id"] not in known]  # oldest first, so numbers go up
    if not new:
        return eps
    eps = list(eps)
    for v in new:
        eps.insert(0, {"no": f"Episode {len(eps) + 1}", **v})
    return eps


def sync():
    with urllib.request.urlopen(FEED, timeout=30) as r:
        feed = parse(r.read())
    eps = json.loads(DATA.read_text())
    out = merge(eps, feed)
    if out != eps:
        DATA.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
        known = {e.get("id") for e in eps}
        print("added:", ", ".join(e["id"] for e in out if e["id"] not in known))


def test():
    old = [{"no": "Episode 1", "title": "Mine", "text": "hand", "id": "a"}]
    feed = [{"id": "c", "title": "C", "text": ""}, {"id": "b", "title": "B", "text": ""}, {"id": "a", "title": "A", "text": ""}]
    out = merge(old, feed)
    assert [e["id"] for e in out] == ["c", "b", "a"], out
    assert [e["no"] for e in out] == ["Episode 3", "Episode 2", "Episode 1"], out
    assert out[2]["title"] == "Mine", "hand edits survive"
    assert merge(out, feed) is out, "no change when nothing new"
    assert blurb("One. Two.\n\nChapters") == "One. Two."
    assert blurb(("x" * 200) + ". " + ("y" * 100)) == "x" * 200 + "."
    xml = ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
           'xmlns:media="http://search.yahoo.com/mrss/"><entry><yt:videoId>v</yt:videoId><title> T </title>'
           '<media:group><media:description>D &amp; more\n\nrest</media:description></media:group></entry></feed>')
    assert parse(xml) == [{"id": "v", "title": "T", "text": "D & more"}]
    print("ok")


if __name__ == "__main__":
    {"sync": sync, "test": test}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
