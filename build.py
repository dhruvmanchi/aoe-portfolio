#!/usr/bin/env python3
"""Build the home page and the eleven project pages from content/*.json.

    python3 build.py

content/ holds the text, layout and embeds exactly as they are on the Google
Site. images/<page>/<number>.<ext> holds the pictures; a frame stays empty until
its picture is there. Every page shares assets/motion.css and assets/motion.js, so a design or
motion change is made once and applies everywhere.
"""
import json
import re
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent

# key, file name, tab label (same names and order as the site's navigation)
PAGES = [
    ("paper", "paper-airplane", "Paper Airplane Project"),
    ("puzzle", "puzzle-cube", "Puzzle Cube Project"),
    ("putt", "putt-putt", "Putt-Putt Project"),
    ("bridge", "bridge", "Bridge Project"),
    ("rocket", "rocket", "Rocket Project"),
    ("stories", "children-stories", "Children Stories Project"),
    ("automata", "automata", "Automata Project"),
    ("lego", "lego", "Lego Project"),
    ("hcd", "human-centered-design",
     'Human Centered Design "Mini-Project" Grand Engineering Challenge'),
    ("laser", "laser-cutting", "Laser Cutting Project"),
    ("far", "automata-far", "Automata FAR Project"),
]

# The site's big text is the page title in the banner and a step title below
# it, so each level moves down one here to give every page a single <h1>.
HEADINGS = {"h1": "h2", "h2": "h3", "h3": "h4", "h4": "h4"}
SITE_COLUMN = 11.1 / 12          # width of one layout column on the Google Site
UNIT = 103.8                     # px per layout unit, used for media shapes

FONTS = ("https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;600;700"
         "&amp;family=Playfair+Display:wght@400;700&amp;display=swap")


def plain(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


# Text ----------------------------------------------------------------------

def list_items(items):
    out = []
    for item in items:
        if isinstance(item, list):
            out.append(f"<li>{item[0]}{blocks(item[1])}</li>")
        else:
            out.append(f"<li>{item}</li>")
    return "".join(out)


def blocks(content):
    out = []
    for tag, body in content:
        name, *flags = tag.split(".")
        cls = ' class="is-center"' if "c" in flags else ""
        if name in ("ul", "ol"):
            out.append(f"<{name}>{list_items(body)}</{name}>")
        elif plain(body):
            name = HEADINGS.get(name, name)
            out.append(f"<{name}{cls}>{body.strip()}</{name}>")
    return "\n".join(out)


def band_title(content):
    """Step 1 is a numbered list on most pages; show it like steps 2 to 6."""
    tag, body = content[0]
    if tag == "ol" and len(content) == 1 and len(body) == 1:
        return f"<h2>1. {re.sub(r'^(<br>)+', '', body[0])}</h2>"
    return blocks(content)


# Media ---------------------------------------------------------------------

def embed_url(url):
    drive = re.match(r"https://drive\.google\.com/file/d/([^/]+)/", url)
    if drive:
        return f"https://drive.google.com/file/d/{drive[1]}/preview"
    if "youtube.com/embed/" in url:
        return url.split("?")[0]
    return re.sub(r"[?&](ac=true)?&?$", "", url)


def frame_ratio(tile):
    """Width / height of a frame. Google's frames can be taller than the picture
    inside; stopping at the picture's own bottom edge avoids a blank strip."""
    tall = tile["r"] / UNIT if tile.get("r") else 1 / 1.5
    if tile.get("n") and tile.get("e") in (None, "code"):
        width, height = tile["n"]
        zoom, top, _ = tile.get("p") or (100, 0, 0)
        bottom = zoom / 100 * height / width + top / 100
        tall = bottom if tile.get("e") == "code" else min(tall, bottom)
    return round(1 / tall, 4)


class Page:
    def __init__(self, key, content):
        self.key, self.missing, self.codes = key, 0, 0
        tiles = [t for s in content[1:] for c in s["c"] for t in c["t"]]
        self.only_embed = len(tiles) == 1 and "e" in tiles[0]

    def image_source(self, name):
        found = sorted((HERE / "images" / self.key).glob(f"{name}.*"))
        return found[0].relative_to(HERE).as_posix() if found else None

    def picture(self, tile, alt):
        if tile.get("e") == "code":
            name, size, crop = f"code-{self.codes}", tile.get("n"), None
            self.codes += 1
        else:
            name, size, crop = tile["i"], tile["n"], tile.get("p")
        src = self.image_source(name)
        if not src:
            self.missing += 1
            return f'<div class="frame__clip" data-missing="{self.key}/{name}"></div>'
        attrs = f' width="{size[0]}" height="{size[1]}"' if size else ""
        if crop:
            width, top, left = crop
            attrs += f' style="width:{width}%;margin:{top}% 0 0 {left}%"'
        return (f'<div class="frame__clip"><img src="{escape(src)}" alt="{escape(alt)}"'
                f'{attrs} loading="lazy" decoding="async"></div>')

    def media(self, tile, index, alt):
        ratio = frame_ratio(tile)
        tilt = "-0.5deg" if index % 2 else "0.5deg"
        style = f"--i:{index};--ratio:{ratio};--tilt:{tilt}"
        if "e" in tile and tile["e"] != "code":
            title = tile.get("ti", "").split(", ", 1)[-1] or alt or "Embedded file"
            # A file that is the page's only content should not wait to be scrolled to.
            wait = "" if self.only_embed else ' loading="lazy"'
            inner = (f'<div class="frame__clip"><iframe src="{escape(embed_url(tile["s"]))}" '
                     f'title="{escape(title)}"{wait} allow="autoplay; fullscreen" '
                     f'allowfullscreen></iframe></div>')
            kind = "frame frame--embed"
        else:
            inner, kind = self.picture(tile, alt), "frame"
        return (f'<figure class="tile tile--media" data-reveal="media" style="{style}">'
                f'<div class="drift"><div class="{kind}">{inner}</div></div></figure>')


# Layout --------------------------------------------------------------------

def is_caption(tile):
    return "b" in tile and all(t in ("p.c",) for t, _ in tile["b"])


def join_headings(tiles):
    """A heading in its own box belongs with the text box right under it."""
    out = []
    for tile in tiles:
        last = out[-1] if out else None
        if (last and "b" in last and "b" in tile and not is_caption(tile)
                and all(t[0] == "h" for t, _ in last["b"])):
            out[-1] = {"b": last["b"] + tile["b"]}
        else:
            out.append(tile)
    return out


def nearest_label(tiles, position, heading):
    after = tiles[position + 1] if position + 1 < len(tiles) else None
    before = tiles[position - 1] if position else None
    if after and is_caption(after):
        return ""                                   # the caption already says it
    for near in (after, before):
        if near and "b" in near and near["b"][0][0][0] in "hp":
            text = plain(near["b"][0][1])
            if len(text) < 90:
                return text
    return heading


def section(page, data, heading):
    kind = data["g"]
    columns = data["c"]
    tiles = [t for c in columns for t in c["t"]]
    all_text = all("b" in t for t in tiles)

    if kind in "bd" and all_text:
        body = "\n".join(band_title(t["b"]) if kind == "b" else blocks(t["b"]) for t in tiles)
        return (f'<section class="section section--{kind}"><div class="wrap">'
                f'<div class="tile text" data-reveal="band">{body}</div></div></section>')

    cards = kind == "w" and all_text and len(columns) > 1
    out = []
    for index, column in enumerate(columns):
        start = round((column["x"] - 0.5) / SITE_COLUMN) + 1
        span = max(1, min(13 - start, round(column["w"] / SITE_COLUMN)))
        size = " col--xs" if span <= 2 else " col--s" if span <= 4 else ""
        stack = column["t"] if cards else join_headings(column["t"])
        if len(stack) > 1:
            size += " col--stack"
        inner = []
        for position, tile in enumerate(stack):
            order = index + position
            if "u" in tile:
                inner.append('<hr class="tile rule" data-reveal="rule">')
            elif "b" in tile:
                cls = "tile tile--caption" if is_caption(tile) else "tile"
                card = " card" if cards else ""
                inner.append(f'<div class="{cls}" data-reveal style="--i:{order}">'
                             f'<div class="text{card}">{blocks(tile["b"])}</div></div>')
            else:
                inner.append(page.media(tile, order, nearest_label(stack, position, heading)))
        out.append(f'<div class="col{size}" style="--at:{start};--span:{span}">'
                   + "\n".join(inner) + "</div>")
    grid = "grid grid--cards" if cards else "grid"
    return (f'<section class="section section--{kind}"><div class="wrap {grid}">'
            + "\n".join(out) + "</div></section>")


def tabs(current):
    out = ['<li><a href="home.html" data-project data-magnetic="4"><span>Home</span></a></li>']
    for key, name, label in PAGES:
        here = ' aria-current="page"' if key == current else ""
        text = escape(label)
        out.append(f'<li><a href="{name}.html" title="{text}" data-project data-magnetic="4"{here}>'
                   f"<span>{text}</span></a></li>")
    return "\n        ".join(out)


def pager(position):
    out = []
    if position:
        _, name, label = PAGES[position - 1]
        out.append(f'<a class="button" href="{name}.html" rel="prev" data-project data-magnetic="8">'
                   f'<span aria-hidden="true">&larr;</span><span>{escape(label)}</span></a>')
    if position + 1 < len(PAGES):
        _, name, label = PAGES[position + 1]
        out.append(f'<a class="button button--next" href="{name}.html" rel="next" data-project '
                   f'data-magnetic="8"><span>{escape(label)}</span>'
                   f'<span aria-hidden="true">&rarr;</span></a>')
    return "\n      ".join(out)


# Home page ------------------------------------------------------------------

ARROW = ('<svg class="project__arrow" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">'
         '<path d="M4 12h15M13 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2"/></svg>')


def card(project, index, small, eager):
    """One project on the home page. The whole card is the link."""
    name = next(name for key, name, _ in PAGES if key == project["key"])
    focus = f' style="object-position:{project["focus"]}"' if "focus" in project else ""
    wait = "" if eager else ' loading="lazy"'
    size = " cards__item--s" if small else ""
    return (f'<li class="cards__item{size}" data-reveal style="--i:{index}">'
            f'<a class="project" href="{name}.html" data-project>'
            f'<div class="project__art project__art--{project["art"]}">'
            f'<img src="images/home/{project["key"]}.jpg" alt=""{focus}{wait} decoding="async"></div>'
            f'<div class="project__bar"><h4>{escape(project["label"])}</h4>{ARROW}'
            f'<p>{escape(project["line"], quote=False)}</p></div></a></li>')


def course(data, eager):
    """Rows of two. An odd count ends in a row of three, so no row has a gap."""
    projects = data["projects"]
    wide = len(projects) - 3 if len(projects) % 2 else len(projects)
    items = [card(p, i % 2 if i < wide else i - wide, i >= wide, eager and i < 2)
             for i, p in enumerate(projects)]
    return (f'<div class="course"><h3 data-reveal="band">{escape(data["name"])}</h3>'
            '<ul class="cards">\n' + "\n".join(items) + "\n</ul></div>")


def home():
    data = json.loads((HERE / "content" / "home.json").read_text(encoding="utf-8"))
    links, years = [], []
    for position, year in enumerate(data["years"]):
        count = sum(len(c["projects"]) for c in year["courses"])
        links.append(f'<a href="#{year["id"]}" data-magnetic="6">{escape(year["name"])}</a>')
        courses = "\n".join(course(c, position == 0 and i == 0) for i, c in enumerate(year["courses"]))
        years.append(
            f'<section class="year" id="{year["id"]}" aria-labelledby="{year["id"]}-title">'
            f'<div class="section section--b"><div class="wrap year__head" data-reveal="band">'
            f'<h2 id="{year["id"]}-title">{escape(year["name"])}</h2>'
            f'<p>{count} projects</p></div></div>'
            f'<div class="wrap year__body">{courses}</div></section>')
    return HEAD.format(title=escape(data["title"], quote=False), fonts=FONTS) + HOME.format(
        title=escape(data["title"], quote=False), links="\n        ".join(links),
        years="\n".join(years))


HEAD = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <script>
    /* Runs before first paint: content is only hidden for reveals when motion is welcome. */
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) document.documentElement.classList.add("motion");
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="{fonts}">
  <link rel="stylesheet" href="assets/motion.css">
  <script src="assets/motion.js" defer></script>
</head>
"""

HOME = """<body class="home">
  <a class="skip" href="#projects">Skip to projects</a>
  <main>
    <header class="hero">
      <div class="hero__bg" aria-hidden="true"></div>
      <div class="hero__box"><h1>{title}</h1></div>
      <nav class="years" aria-label="School years">
        {links}
      </nav>
    </header>
    <div id="projects">
{years}
    </div>
  </main>
</body>
</html>
"""

TEMPLATE = HEAD + """<body>
  <a class="skip" href="#project">Skip to project</a>
  <nav class="topbar" aria-label="Projects">
    <ul class="tabs">
        {tabs}
    </ul>
    <div class="progress" aria-hidden="true"></div>
  </nav>
  <main id="project">
    <header class="hero">
      <div class="hero__bg" aria-hidden="true"></div>
      <div class="hero__box"><h1>{title}</h1></div>
    </header>
{sections}
    <nav class="wrap pager" aria-label="More projects">
      {pager}
    </nav>
  </main>
</body>
</html>
"""


def main():
    for position, (key, name, _) in enumerate(PAGES):
        data = json.loads((HERE / "content" / f"{key}.json").read_text(encoding="utf-8"))
        page = Page(key, data)
        title = data[0]["c"][0]["t"][0]["b"][0][1]
        heading, sections = plain(title), []
        for item in data[1:]:
            first = item["c"][0]["t"][0]
            if item["g"] in "bd" and "b" in first:
                body = first["b"][0][1]
                heading = plain(body if isinstance(body, str) else body[0])
            sections.append(section(page, item, heading))
        html = TEMPLATE.format(title=title, fonts=FONTS, tabs=tabs(key),
                               sections="\n".join(sections), pager=pager(position))
        # Outside links open in a new tab: most sites refuse to load inside an embed.
        html = html.replace('<a href="http', '<a target="_blank" rel="noopener" href="http')
        (HERE / f"{name}.html").write_text(html, encoding="utf-8")
        print(f"{name}.html  {len(sections)} sections, {page.missing} images still to add")
    (HERE / "home.html").write_text(home(), encoding="utf-8")
    print("home.html")


if __name__ == "__main__":
    main()
