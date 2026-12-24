#!/usr/bin/env python3
"""Builds the pictures of the profile README into assets/profile/.

    python3 assets/src/build.py        (needs: pip install fonttools brotli pillow)

Every picture is one self-contained SVG: the font (Open Runde, subset to the
letters used) and the screenshots are embedded, because GitHub shows a README
picture without letting it load anything else. Motion is plain CSS inside the
SVG and stops for people who ask for reduced motion.

Colours, radii and type are those of https://ghassen.io (its "Bento Studio" look).
"""
import base64
import io
import math
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image

SRC = Path(__file__).resolve().parent
OUT = SRC.parent / "profile"

INK = "#17152b"
BRAND, BRAND_HI, BRAND_DEEP = "#2447e6", "#5079ff", "#1a35c2"
SUN, TANG, LIVE = "#ffd24a", "#ff7a45", "#2fd27a"
SKY_A, SKY_B = "#8fd0ff", "#c9ecff"
DUSK_A, DUSK_B = "#ffb56e", "#ff8d7a"
PAPER, NIGHT = "#ffffff", "#0d1117"

FONTS = {700: SRC / "fonts/open-runde-latin-bold.woff2", 600: SRC / "fonts/open-runde-latin-semibold.woff2"}
_metrics = {}


def metrics(weight):
    if weight not in _metrics:
        f = TTFont(str(FONTS[weight]))
        _metrics[weight] = (f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm)
    return _metrics[weight]


def text_width(s, size, weight=700, ls=0.0):
    cmap, hmtx, upm = metrics(weight)
    total = 0
    for ch in s:
        glyph = cmap.get(ord(ch))
        if glyph is None:
            raise SystemExit(f"Open Runde has no glyph for {ch!r} (in {s!r})")
        total += hmtx[glyph][0]
    return total * size / upm + ls * len(s)


def wrap(s, size, weight, max_width):
    lines, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and text_width(trial, size, weight) > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def font_data_uri(weight, chars):
    opts = subset.Options()
    opts.layout_features = ["kern"]
    font = subset.load_font(str(FONTS[weight]), opts)
    s = subset.Subsetter(opts)
    s.populate(text="".join(sorted(chars)))
    s.subset(font)
    font.flavor = "woff2"
    buf = io.BytesIO()
    font.save(buf)
    return "data:font/woff2;base64," + base64.b64encode(buf.getvalue()).decode()


def hex_rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """t of a over b."""
    ra, rb = hex_rgb(a), hex_rgb(b)
    return "#" + "".join(f"{round(x * t + y * (1 - t)):02x}" for x, y in zip(ra, rb))


def luminance(c):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in hex_rgb(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.defs, self.body, self.css = [], [], []
        self.chars = {600: set(), 700: set()}
        self._id = 0

    def uid(self, prefix="i"):
        self._id += 1
        return f"{prefix}{self._id}"

    def add(self, *parts):
        self.body.extend(parts)

    def text(self, x, y, s, size, weight=700, fill="#fff", ls=0.0, anchor="start", opacity=None, cls=None):
        self.chars[weight].update(s)
        attrs = f'x="{n(x)}" y="{n(y)}" font-size="{n(size)}" font-weight="{weight}" fill="{fill}"'
        if ls:
            attrs += f' letter-spacing="{n(ls)}"'
        if anchor != "start":
            attrs += f' text-anchor="{anchor}"'
        if opacity is not None:
            attrs += f' fill-opacity="{n(opacity)}"'
        if cls:
            attrs += f' class="{cls}"'
        return f"<text {attrs}>{escape(s)}</text>"

    def image(self, path, x, y, w, h, rx=0.0, density=1.6, pos=(0.5, 0.5), quality=82, extra=""):
        """Embeds a picture cropped to w:h ("cover"), sized for sharp screens."""
        im = Image.open(path)
        im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
        target = w / h
        if im.width / im.height > target:
            cw = round(im.height * target)
            left = round((im.width - cw) * pos[0])
            im = im.crop((left, 0, left + cw, im.height))
        else:
            ch = round(im.width / target)
            top = round((im.height - ch) * pos[1])
            im = im.crop((0, top, im.width, top + ch))
        pw = min(im.width, round(w * density))
        im = im.resize((pw, max(1, round(pw / target))), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=quality, method=6)
        uri = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()
        clip = ""
        if rx:
            cid = self.uid("c")
            self.defs.append(f'<clipPath id="{cid}"><rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(rx)}"/></clipPath>')
            clip = f' clip-path="url(#{cid})"'
        return f'<image href="{uri}" x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" preserveAspectRatio="none"{clip}{extra}/>'

    def shadow(self, colour, opacity=0.45, dy=10, blur=9):
        fid = self.uid("f")
        self.defs.append(
            f'<filter id="{fid}" x="-20%" y="-20%" width="140%" height="160%">'
            f'<feDropShadow dx="0" dy="{dy}" stdDeviation="{blur}" flood-color="{colour}" flood-opacity="{opacity}"/></filter>')
        return fid

    def render(self):
        faces = "".join(
            f'@font-face{{font-family:R;font-weight:{w};src:url({font_data_uri(w, chars)}) format("woff2")}}'
            for w, chars in self.chars.items() if chars)
        css = (faces
               + 'text{font-family:R,ui-rounded,"Arial Rounded MT Bold",system-ui,sans-serif}'
               + ".m{transform-box:fill-box;transform-origin:center}"
               + "".join(self.css)
               + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(self.w)} {n(self.h)}" width="{n(self.w)}" height="{n(self.h)}" role="img">'
                f"<title>{escape(self.title)}</title><style>{css}</style><defs>{''.join(self.defs)}</defs>{''.join(self.body)}</svg>\n")

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        data = self.render()
        (OUT / name).write_text(data, encoding="utf-8")
        print(f"{name:28s} {len(data) / 1024:7.1f} KB")


# --------------------------------------------------------------------- hero

def hero(dark):
    W, H = 1280, 580
    s = Svg(W, H + 28, "Ghassen Bargougui, Application Engineer in Fukuoka, Japan. Java backend and cloud platform engineering. ghassen.io")
    gap = 24
    idw = 828                       # identity tile
    cx, cw = idw + gap, W - idw - gap   # right column
    sh = 328                        # scene height
    by, bh = sh + gap, H - sh - gap     # bottom row
    gw = 116                        # arrow tile
    yw = cw - gw - gap              # address tile

    s.css.append(
        "@keyframes in{from{transform:translateY(26px) scale(.965)}to{transform:none}}"
        ".t{animation:in .9s cubic-bezier(.2,.8,.2,1) backwards}"
        ".t2{animation-delay:.09s}.t3{animation-delay:.18s}.t4{animation-delay:.27s}"
        "@keyframes rip{0%{transform:scale(.3);opacity:0}12%{opacity:.5}100%{transform:scale(1.18);opacity:0}}"
        ".rip{opacity:0;animation:rip 7s ease-out infinite}.rip2{animation-delay:3.5s}"
        "@keyframes halo{0%{transform:scale(1);opacity:.55}100%{transform:scale(2.6);opacity:0}}"
        ".halo{animation:halo 2.4s ease-out infinite}"
        "@keyframes nud{0%,55%,100%{transform:none}28%{transform:translate(8px,-8px)}}"
        ".nud{animation:nud 2.6s ease-in-out infinite}"
        "@keyframes drift{from{transform:translateX(-170px);opacity:.92}to{transform:translateX(480px);opacity:.92}}"
        ".drift{opacity:0;animation:drift 46s linear infinite}.drift2{animation-duration:64s;animation-delay:-30s}"
        "@keyframes zoom{from{transform:scale(1)}to{transform:scale(1.07)}}"
        ".zoom{animation:zoom 20s ease-in-out infinite alternate}"
    )

    # --- identity tile
    g_id, g_pool, c_id = s.uid("g"), s.uid("g"), s.uid("c")
    s.defs.append(f'<linearGradient id="{g_id}" x1="0.2" y1="0" x2="0.8" y2="1"><stop offset="0" stop-color="{BRAND}"/><stop offset="1" stop-color="{BRAND_DEEP}"/></linearGradient>')
    s.defs.append(f'<radialGradient id="{g_pool}" cx="0.08" cy="0" r="0.75"><stop offset="0" stop-color="{BRAND_HI}"/><stop offset="1" stop-color="{BRAND_HI}" stop-opacity="0"/></radialGradient>')
    s.defs.append(f'<clipPath id="{c_id}"><rect width="{idw}" height="{H}" rx="52"/></clipPath>')
    f_id = s.shadow(BRAND, 0.5)
    rx_, ry_ = 742, 64              # centre of the rings
    rings = "".join(f'<circle cx="{rx_}" cy="{ry_}" r="{r}"/>' for r in (104, 186, 268))
    px, top = 60, 62
    chip_txt = "Application Engineer"
    chip_w = 26 + 18 + 16 + text_width(chip_txt, 30, 600) + 28
    name_size, name_ls = 132, -132 * 0.045
    for word in ("Ghassen", "Bargougui"):
        assert px + text_width(word, name_size, 700, name_ls) < idw - 40, word
    s.add(
        f'<g class="m t">',
        f'<rect width="{idw}" height="{H}" rx="52" fill="url(#{g_id})" filter="url(#{f_id})"/>',
        f'<g clip-path="url(#{c_id})">',
        f'<rect width="{idw}" height="{H}" fill="url(#{g_pool})"/>',
        f'<g fill="none" stroke="#fff" stroke-opacity=".2" stroke-width="3">{rings}</g>',
        f'<circle class="m rip" cx="{rx_}" cy="{ry_}" r="268" fill="none" stroke="#fff" stroke-width="3"/>',
        f'<circle class="m rip rip2" cx="{rx_}" cy="{ry_}" r="268" fill="none" stroke="#fff" stroke-width="3"/>',
        "</g>",
        f'<rect x="1.5" y="1.5" width="{idw - 3}" height="{H - 3}" rx="50.5" fill="none" stroke="#fff" stroke-opacity=".12" stroke-width="2"/>',
        # status chip
        f'<rect x="{px}" y="{top}" width="{n(chip_w)}" height="60" rx="30" fill="#0a1678" fill-opacity=".36" stroke="#fff" stroke-opacity=".16" stroke-width="2"/>',
        f'<circle class="m halo" cx="{px + 35}" cy="{top + 30}" r="9" fill="{LIVE}"/>',
        f'<circle cx="{px + 35}" cy="{top + 30}" r="9" fill="{LIVE}"/>',
        s.text(px + 60, top + 40.5, chip_txt, 30, 600),
        # name and headline
        s.text(px - 5, 276, "Ghassen", name_size, 700, ls=name_ls),
        s.text(px - 5, 394, "Bargougui", name_size, 700, ls=name_ls),
        s.text(px, 468, "Java Backend & Cloud", 46, 700, SUN, ls=-0.9),
        s.text(px, 520, "Platform Engineering", 46, 700, SUN, ls=-0.9),
        "</g>",
    )

    # --- window on Fukuoka
    sky = (DUSK_A, DUSK_B) if dark else (SKY_A, SKY_B)
    g_sky, c_sky = s.uid("g"), s.uid("c")
    s.defs.append(f'<linearGradient id="{g_sky}" x1="0" y1="0" x2="0.15" y2="1"><stop offset="0" stop-color="{sky[0]}"/><stop offset="1" stop-color="{sky[1]}"/></linearGradient>')
    s.defs.append(f'<clipPath id="{c_sky}"><rect x="{cx}" y="0" width="{cw}" height="{sh}" rx="46"/></clipPath>')
    f_sky = s.shadow("#e0703a" if dark else "#4696e6", 0.5)
    art = SRC / ("art/fukuoka-dusk.webp" if dark else "art/fukuoka-day.webp")
    cloud_fill = "#ffe3cf" if dark else "#ffffff"

    def cloud(x, y, k, cls):
        parts = [(0, 0, 26), (30, -14, 32), (62, -2, 24), (30, 8, 30)]
        circles = "".join(f'<circle cx="{n(x + dx * k)}" cy="{n(y + dy * k)}" r="{n(r * k)}"/>' for dx, dy, r in parts)
        return f'<g class="{cls}" fill="{cloud_fill}">{circles}<rect x="{n(x - 10 * k)}" y="{n(y + 6 * k)}" width="{n(86 * k)}" height="{n(22 * k)}" rx="{n(11 * k)}"/></g>'

    place = "Fukuoka, Japan"
    place_w = 44 + text_width(place, 27, 700, -0.3) + 22
    s.add(
        f'<g class="m t t2">',
        f'<rect x="{cx}" y="0" width="{cw}" height="{sh}" rx="46" fill="url(#{g_sky})" filter="url(#{f_sky})"/>',
        f'<g clip-path="url(#{c_sky})">',
        s.image(art, cx, 0, cw, sh, density=1.7, pos=(0.5, 0.82), quality=84, extra=' class="m zoom"'),
        cloud(cx, 108, 0.9, "drift"),
        cloud(cx, 62, 0.6, "drift drift2"),
        "</g>",
        f'<rect x="{cx + 1.5}" y="1.5" width="{cw - 3}" height="{sh - 3}" rx="44.5" fill="none" stroke="#fff" stroke-opacity=".3" stroke-width="2"/>',
        f'<rect x="{cx + 20}" y="20" width="{n(place_w)}" height="52" rx="26" fill="#fff" fill-opacity=".94"/>',
        f'<path transform="translate({cx + 36},{32}) scale(1.17)" fill="{BRAND}" d="M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 9.6A2.6 2.6 0 1 1 12 6.4a2.6 2.6 0 0 1 0 5.2z"/>',
        s.text(cx + 66, 55.5, place, 27, 700, INK, ls=-0.3),
        "</g>",
    )

    # --- address tile
    f_sun = s.shadow("#d6a000", 0.5)
    s.add(
        f'<g class="m t t3">',
        f'<rect x="{cx}" y="{by}" width="{yw}" height="{bh}" rx="42" fill="{SUN}" filter="url(#{f_sun})"/>',
        f'<rect x="{cx + 1.5}" y="{by + 1.5}" width="{yw - 3}" height="{bh - 3}" rx="40.5" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="2"/>',
        s.text(cx + 28, by + 94, "Full résumé", 27, 600, INK, opacity=0.66),
        s.text(cx + 26, by + 150, "ghassen.io", 45, 700, INK, ls=-1.4),
        "</g>",
    )

    # --- arrow tile
    gx = cx + yw + gap
    go_bg, go_glow = ("#f4f4fa", "#9aa3c7") if dark else (TANG, TANG)
    f_go = s.shadow(go_glow, 0.55)
    ax, ay = gx + gw / 2, by + bh / 2
    s.add(
        f'<g class="m t t4">',
        f'<rect x="{gx}" y="{by}" width="{gw}" height="{bh}" rx="42" fill="{go_bg}" filter="url(#{f_go})"/>',
        f'<rect x="{gx + 1.5}" y="{by + 1.5}" width="{gw - 3}" height="{bh - 3}" rx="40.5" fill="none" stroke="#fff" stroke-opacity=".3" stroke-width="2"/>',
        f'<g class="m nud" fill="none" stroke="{INK}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round">'
        f'<path d="M{n(ax - 20)} {n(ay + 20)}L{n(ax + 20)} {n(ay - 20)}M{n(ax - 12)} {n(ay - 20)}h32v32"/></g>',
        "</g>",
    )
    s.save("hero-dark.svg" if dark else "hero-light.svg")


# ------------------------------------------------------------ product tiles

PRODUCTS = [
    dict(slug="pockito", name="Pockito", accent="#6a4df4",
         line="Finance app for one person or a household.",
         chips=("In production", "iPhone · Web"),
         media=("phones", "phone-today", "phone-shared")),
    dict(slug="playtime", name="Playtime", accent="#f08a5d",
         line="36 casual games and puzzles to play solo or with a friend.",
         chips=("On the App Store", "iPhone"),
         media=("phones", "phone-home", "phone-mahjong")),
    dict(slug="sidefolk", name="Sidefolk", accent="#2aa7a1", icon_scale=1.16,
         line="A small companion on your Mac desktop that remembers, reminds and keeps watch.",
         chips=("Open source", "macOS"),
         media=("window", "today", "today-dark", "family")),
    dict(slug="slide-agent", name="Slide Agent", accent="#2f6bff",
         line="Editable PowerPoint decks from code and AI tools.",
         chips=("Open source", "npm · CLI · MCP"),
         media=("slides", "slide-keynote", "slide-dashboard")),
    dict(slug="submate", name="SubMate", accent="#2d7ff9",
         line="Translated subtitles for Netflix, TVer and Prime Video.",
         chips=("Open source", "Chrome"),
         media=("popup", "popup")),
    dict(slug="downshelf", name="Downshelf", accent="#5b5bd6", icon_scale=1.2,
         line="Files every download into the right folder, by rules you can test first.",
         chips=("Open source", "Chrome"),
         media=("window", "rules", "rules-dark", None)),
]


def product(p, dark):
    W, H = 640, 440
    s = Svg(W, H, f'{p["name"]}: {p["line"]}')
    accent = p["accent"]
    bg = mix(accent, NIGHT, 0.2) if dark else mix(accent, PAPER, 0.11)
    edge_op = 0.5 if dark else 0.26
    fg = "#f3f4fa" if dark else INK
    work = SRC / "work" / p["slug"]
    c_tile = s.uid("c")
    s.defs.append(f'<clipPath id="{c_tile}"><rect width="{W}" height="{H}" rx="40"/></clipPath>')
    f_soft = s.shadow("#05060f" if dark else mix(accent, INK, 0.45), 0.5 if dark else 0.3, dy=12, blur=13)
    s.css.append(
        "@keyframes up{from{transform:translateY(5px)}to{transform:translateY(-7px)}}"
        "@keyframes dn{from{transform:translateY(-4px)}to{transform:translateY(6px)}}"
        "@keyframes bob{from{transform:translateY(0) rotate(-1.5deg)}to{transform:translateY(-9px) rotate(1.5deg)}}"
        ".up{animation:up 5.5s ease-in-out infinite alternate}"
        ".dn{animation:dn 6.5s ease-in-out infinite alternate}"
        ".bob{animation:bob 2.8s ease-in-out infinite alternate}"
    )

    s.add(f'<rect width="{W}" height="{H}" rx="40" fill="{bg}"/>', f'<g clip-path="url(#{c_tile})">')
    # a soft pool of the accent colour behind the screenshots
    g_pool = s.uid("g")
    s.defs.append(f'<radialGradient id="{g_pool}" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{accent}" stop-opacity="{0.42 if dark else 0.3}"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>')
    s.add(f'<circle cx="520" cy="300" r="290" fill="url(#{g_pool})"/>')

    kind = p["media"][0]

    def phone(x, y, w, shot, cls, turn=0.0):
        sw = w - 14
        shot_im = Image.open(work / f"{shot}.webp")
        sh_ = sw * shot_im.height / shot_im.width
        h = sh_ + 14
        rot = f' transform="rotate({turn} {n(x + w / 2)} {n(y + h / 2)})"' if turn else ""
        return (f'<g class="m {cls}"><g{rot}>'
                f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="31" fill="#14132a" filter="url(#{f_soft})"/>'
                + s.image(work / f"{shot}.webp", x + 7, y + 7, sw, sh_, rx=25, density=1.5)
                + f'<rect x="{n(x + w / 2 - 26)}" y="{n(y + 15)}" width="52" height="15" rx="7.5" fill="#14132a"/>'
                "</g></g>")

    def window(x, y, w, shot, cls, turn=0.0, rx=14):
        im = Image.open(work / f"{shot}.webp")
        h = w * im.height / im.width
        rot = f' transform="rotate({turn} {n(x + w / 2)} {n(y + h / 2)})"' if turn else ""
        return (f'<g class="m {cls}"><g{rot}>'
                f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{rx}" fill="#fff" filter="url(#{f_soft})"/>'
                + s.image(work / f"{shot}.webp", x, y, w, h, rx=rx, density=1.5)
                + f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{rx}" fill="none" stroke="{INK if not dark else "#fff"}" stroke-opacity=".14" stroke-width="1.5"/>'
                "</g></g>")

    if kind == "phones":
        s.add(phone(498, 150, 152, p["media"][2], "dn", turn=7), phone(366, 66, 188, p["media"][1], "up"))
    elif kind == "window":
        shot = p["media"][2] if dark else p["media"][1]
        s.add(window(358, 104, 548, shot, "up"))
        if p["media"][3]:
            s.add(f'<g class="m bob">{s.image(work / (p["media"][3] + ".webp"), 448, 256, 192, 177.6, density=1.6, quality=86)}</g>')
    elif kind == "slides":
        s.add(window(404, 96, 300, p["media"][2], "dn", turn=6, rx=10), window(352, 224, 310, p["media"][1], "up", turn=-4, rx=10))
    elif kind == "popup":
        s.add(window(402, 62, 232, p["media"][1], "up", rx=18))
    s.add("</g>")
    s.add(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="39" fill="none" stroke="{accent}" stroke-opacity="{edge_op}" stroke-width="2"/>')

    # text column
    x = 38
    k = p.get("icon_scale", 1)
    isz = 78 * k
    s.add(s.image(work / "icon.webp", x - (isz - 78) / 2, 38 - (isz - 78) / 2, isz, isz, rx=19.5 * k, density=2, quality=90))
    s.add(s.text(x - 1, 176, p["name"], 47, 700, fg, ls=-1.7))
    lines = wrap(p["line"], 24.5, 600, 298)
    assert len(lines) <= 4, (p["name"], lines)
    for i, line in enumerate(lines):
        s.add(s.text(x, 216 + i * 32, line, 24.5, 600, fg, opacity=0.74, ls=-0.2))
    # chips
    cy, ch = H - 38 - 42, 42
    first, second = p["chips"]
    w1 = text_width(first, 19, 600) + 38
    on_accent = "#fff" if contrast("#ffffff", accent) >= 3.6 else INK
    w2 = text_width(second, 19, 600) + 38
    y1 = cy
    if x + w1 + 10 + w2 > 352:      # no room side by side: stack them
        x2, y2, y1 = x, cy, cy - ch - 10
    else:
        x2, y2 = x + w1 + 10, cy
    s.add(f'<rect x="{x}" y="{y1}" width="{n(w1)}" height="{ch}" rx="21" fill="{accent}"/>',
          s.text(x + 19, y1 + 27.5, first, 19, 600, on_accent))
    chip_bg = "#ffffff" if not dark else mix("#ffffff", bg, 0.1)
    s.add(f'<rect x="{n(x2)}" y="{y2}" width="{n(w2)}" height="{ch}" rx="21" fill="{chip_bg}" stroke="{fg}" stroke-opacity=".16" stroke-width="1.5"/>',
          s.text(x2 + 19, y2 + 27.5, second, 19, 600, fg, opacity=0.86))
    s.save(f'{p["slug"]}-{"dark" if dark else "light"}.svg')


# ----------------------------------------------------------- small pictures

def stat(name, value, lines, bg, fg, glow, delay):
    W, H = 300, 216
    s = Svg(W, H + 16, f"{value} {' '.join(lines)}")
    f = s.shadow(glow, 0.45, dy=8, blur=7)
    s.css.append("@keyframes in{from{transform:translateY(16px) scale(.95)}to{transform:none}}"
                 f".t{{animation:in .8s cubic-bezier(.2,.8,.2,1) {delay}s backwards}}")
    size = 92 if len(value) < 3 else 78
    s.add('<g class="m t">',
          f'<rect width="{W}" height="{H}" rx="36" fill="{bg}" filter="url(#{f})"/>',
          f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" rx="34.5" fill="none" stroke="#fff" stroke-opacity=".28" stroke-width="2"/>',
          s.text(26, 106, value, size, 700, fg, ls=-size * 0.04))
    for i, line in enumerate(lines):
        assert text_width(line, 24, 600) < W - 44, line
        s.add(s.text(28, 148 + i * 30, line, 24, 600, fg, opacity=0.86))
    s.add("</g>")
    s.save(f"stat-{name}.svg")


def button(name, label, bg, fg, glow):
    H, size = 64, 26
    tw = text_width(label, size, 700, -0.2)
    W = round(30 + tw + 16 + 20 + 26)
    s = Svg(W, H + 10, label)
    f = s.shadow(glow, 0.45, dy=5, blur=4)
    ax = 30 + tw + 16
    s.add(f'<rect width="{W}" height="{H}" rx="32" fill="{bg}" filter="url(#{f})"/>',
          f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" rx="30.5" fill="none" stroke="#fff" stroke-opacity=".3" stroke-width="2"/>',
          s.text(30, 41.5, label, size, 700, fg, ls=-0.2),
          f'<path d="M{n(ax + 3)} 41L{n(ax + 17)} 27M{n(ax + 7)} 27h10v10" fill="none" stroke="{fg}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>')
    s.save(f"button-{name}.svg")


def icon(name, bg, glyph):
    s = Svg(64, 64, name)
    if bg:
        s.add(f'<rect width="64" height="64" rx="19" fill="{bg}"/>')
    s.add(glyph)
    s.save(f"icon-{name}.svg")


def stroke(d, colour, w=5):
    return f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'


def main():
    for dark in (False, True):
        hero(dark)
        for p in PRODUCTS:
            product(p, dark)

    stat("years", "7", ["years of Java", "engineering"], BRAND, "#ffffff", BRAND, 0)
    stat("countries", "3", ["countries: Tunisia,", "Luxembourg, Japan"], SUN, INK, "#d6a000", 0.08)
    stat("products", "6", ["products built", "end to end"], TANG, INK, TANG, 0.16)
    stat("ocp", "OCP", ["Oracle Certified,", "Java SE 11"], SKY_A, INK, "#4696e6", 0.24)

    button("resume", "Résumé", BRAND, "#ffffff", BRAND)
    button("linkedin", "LinkedIn", SUN, INK, "#d6a000")
    button("email", "Email", TANG, INK, TANG)
    button("pdf", "PDF", SKY_A, INK, "#4696e6")

    # heading marks
    icon("products", None,
         f'<rect x="2" y="2" width="28" height="28" rx="9" fill="{BRAND}"/><rect x="34" y="2" width="28" height="28" rx="9" fill="{SUN}"/>'
         f'<rect x="2" y="34" width="28" height="28" rx="9" fill="{TANG}"/><rect x="34" y="34" width="28" height="28" rx="9" fill="{SKY_A}"/>')
    icon("code", TANG, stroke("M25 22L15 32l10 10M39 22l10 10-10 10", INK))
    icon("work", BRAND, stroke("M16 25h32v21H16zM25 25v-5h14v5M16 34h32", "#ffffff", 4.6))
    icon("tools", SUN, stroke("M32 16l16 8-16 8-16-8zM16 33l16 8 16-8M16 41l16 8 16-8", INK, 4.4))
    icon("hello", SKY_A, stroke("M17 19h30v21H31l-9 8v-8h-5z", INK, 4.6))


if __name__ == "__main__":
    main()
