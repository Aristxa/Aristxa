"""Draws every image on the profile, in the aristea.dev look: paper and ink, cobalt,
Archivo condensed, hard ruled boxes.

  hero      the [AG] mark, "Hi, I'm Aristea", what I do, and swinging threads behind
  badge-*   links: aristea.dev, LinkedIn, Novaris Labs, CV
  github    numbers from GitHub
  city      the last year of commits as a city, with neurodrive-style cars in the streets
  whoami    a terminal that types who I am
  label-*   section labels
  card-*    projects, with real screenshots (scripts/shots.py takes them)

Each comes in light, dark, phone-light and phone-dark. Text is turned into outlines, so it
looks the same everywhere (GitHub shows README SVGs as images, with no web fonts).
Usage:  python scripts/build.py      (reads GitHub with `gh`, or with GH_TOKEN in Actions)
"""
import base64, io, json, math, os, random, subprocess, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.varLib import instancer
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
USER = os.environ.get("PROFILE_USER", "Aristxa")

THEMES = {
    "light": dict(bg="#f4eee8", fg="#16040b", mute="#6f6560", thread="rgba(22,4,11,.16)",
                  rule="#16040b", accent="#2340c8", on="#f4eee8", shadow="#16040b",
                  empty="rgba(22,4,11,.075)", car="#2340c8", soft="rgba(22,4,11,.06)"),
    "dark": dict(bg="#110b0e", fg="#f4eee8", mute="#a29d97", thread="rgba(244,238,232,.13)",
                 rule="#f4eee8", accent="#4a6bff", on="#f4eee8", shadow="#2340c8",
                 empty="rgba(244,238,232,.075)", car="#8aa0ff", soft="rgba(244,238,232,.06)"),
}

# ---------------------------------------------------------------- type
class Face:
    def __init__(self, path, wght=None):
        f = TTFont(path)
        if wght is not None and "fvar" in f:
            f = instancer.instantiateVariableFont(f, {"wght": wght})
        self.gs, self.cmap = f.getGlyphSet(), f.getBestCmap()
        self.upm, self.hmtx = f["head"].unitsPerEm, f["hmtx"]
        self.cap = (getattr(f["OS/2"], "sCapHeight", 0) or self.upm * 0.7) / self.upm

    def g(self, ch):
        return self.cmap.get(ord(ch)) or self.cmap[ord(" ")]

    def width(self, text, size, track=0):
        if not text:
            return 0
        return sum(self.hmtx[self.g(c)][0] for c in text) * size / self.upm + track * (len(text) - 1)

    def path(self, text, x, y, size, track=0):
        s, out = size / self.upm, []
        for ch in text:
            g = self.g(ch)
            if ch != " ":
                pen = SVGPathPen(self.gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
                self.gs[g].draw(TransformPen(pen, (s, 0, 0, -s, x, y)))
                out.append(pen.getCommands())
            x += self.hmtx[g][0] * s + track
        return "".join(out)

BLACK = Face(ROOT / "fonts/Archivo-Cond-Black.ttf")
TEXT = Face(ROOT / "fonts/Archivo-VF.ttf", wght=500)
SEMI = Face(ROOT / "fonts/Archivo-SemiBold.ttf")
MONO = Face(ROOT / "fonts/IBMPlexMono-Medium.ttf")

def T(text, x, y, size, fill, face=TEXT, anchor="start", track=0, extra=""):
    if anchor == "end":
        x -= face.width(text, size, track)
    elif anchor == "middle":
        x -= face.width(text, size, track) / 2
    return f'<path d="{face.path(text, x, y, size, track)}" fill="{fill}"{extra}/>'

def wrap(text, face, size, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if face.width(t, size) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])

def esc(s):
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")

def svg(w, h, title, body, style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">'
            f'<title>{esc(title)}</title><style>{style}'
            f'@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}</style>{body}</svg>')

def box(c, x, y, w, h, fill=None, off=6, stroke=None, sh=None):
    """A hard-edged panel with an offset shadow, like a printed card."""
    fill = fill or c["bg"]
    s = f'<rect x="{x + off}" y="{y + off}" width="{w}" height="{h}" fill="{sh or c["shadow"]}"/>' if off else ""
    return s + f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke or c["rule"]}" stroke-width="1.5"/>'

def chip(c, x, y, text, kind="outline", size=11.5, h=26, track=0.6):
    tw = MONO.width(text, size, track)
    w = tw + 22
    fill, ink, stroke = {"outline": (c["bg"], c["fg"], c["rule"]), "accent": (c["accent"], c["on"], c["accent"]),
                         "ink": (c["fg"], c["bg"], c["fg"])}[kind]
    return (f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
            + T(text, x + 11, y + h / 2 + size * 0.36, size, ink, MONO, track=track)), w

# ---------------------------------------------------------------- threads (the site's hero lines)
def threads(c, W, H, gap=13, swing=7.0, opacity=1.0):
    P = 170
    def wx(y):
        u = 2 * math.pi * y / P
        return math.sin(u) + 0.28 * math.sin(2 * u + 1.3) + 0.12 * math.sin(3 * u + 0.4)
    wave = "M" + " L".join(f"{wx(-P + k * 6):.3f} {-P + k * 6}" for k in range(int((H + 2 * P) / 6) + 2))
    out = []
    for i in range(int(W / gap) + 3):
        x0 = i * gap - gap
        amp = 6 + 10 * (0.5 + 0.5 * math.sin(x0 * 0.0075 + 0.8)) + 3 * math.sin(x0 * 0.021)
        ph = P * ((x0 * 0.0016) % 1)
        d = -(swing * ((x0 * 0.0013 + 0.3) % 1))
        out.append(f'<g transform="translate({x0} {ph:.1f}) scale({amp:.1f} 1)"><g class="sw" style="animation-delay:{d:.2f}s">'
                   f'<use xlink:href="#wv" href="#wv"/></g></g>')
    defs = f'<path id="wv" d="{wave}" fill="none" stroke="{c["thread"]}" stroke-width="1" vector-effect="non-scaling-stroke"/>'
    css = (f".sw{{animation:sw {swing}s ease-in-out infinite}}"
           f"@keyframes sw{{0%,100%{{transform:scaleX(1)}}50%{{transform:scaleX(-.7)}}}}")
    return defs, f'<g opacity="{opacity}">{"".join(out)}</g>', css

# ---------------------------------------------------------------- hero
def hero(theme, phone=False):
    c = THEMES[theme]
    W = 480 if phone else 880
    b = []

    # the [AG] mark, as on the site
    tx, ty, ts = (24, 26, 86) if phone else (34, 38, 116)
    b.append(f'<rect x="{tx + 6}" y="{ty + 6}" width="{ts}" height="{ts}" rx="12" fill="{c["accent"]}"/>'
             f'<rect x="{tx}" y="{ty}" width="{ts}" height="{ts}" rx="12" fill="{c["fg"]}"/>')
    ms = ts * 0.5
    b.append(T("[AG]", tx + ts / 2, ty + ts / 2 + ms * BLACK.cap / 2, ms, c["bg"], BLACK, "middle"))

    # the sticker
    st, sz = "aristea.dev", (19 if phone else 23)
    sw_, shh = BLACK.width(st, sz) + 28, sz + 20
    sx, sy = W - 8 - 26 - sw_, 30
    cx, cy = sx + sw_ / 2, sy + shh / 2
    b.append(f'<g class="stk" style="transform-origin:{cx:.0f}px {cy:.0f}px"><g transform="rotate(5 {cx:.0f} {cy:.0f})">'
             f'<rect x="{sx + 4}" y="{sy + 4}" width="{sw_:.0f}" height="{shh}" fill="{c["shadow"] if theme == "light" else c["fg"]}"/>'
             f'<rect x="{sx}" y="{sy}" width="{sw_:.0f}" height="{shh}" fill="{c["accent"]}"/>'
             + T(st, cx, cy + sz * BLACK.cap / 2, sz, c["on"], BLACK, "middle") + "</g></g>")
    css = ".stk{animation:stk 5s ease-in-out infinite}@keyframes stk{0%,100%{transform:rotate(0)}50%{transform:rotate(-3deg)}}"

    # Hi, I'm ARISTEA
    hs = 62 if phone else 78
    capH = hs * BLACK.cap
    if phone:
        hx, by1 = 24, ty + ts + 30 + capH
        b.append(T("HI, I’M", hx, by1, hs, c["fg"], BLACK))
        nx, by2 = hx + 10, by1 + capH + 26
    else:
        hx, by1 = 182, 112
        b.append(T("HI, I’M", hx, by1, hs, c["fg"], BLACK))
        nx, by2 = hx + BLACK.width("HI, I’M", hs) + 26, by1
    nw = BLACK.width("ARISTEA", hs)
    b.append(f'<rect class="hl" x="{nx - 10:.1f}" y="{by2 - capH - 10:.1f}" width="{nw + 20:.1f}" height="{capH + 20:.1f}" fill="{c["accent"]}" '
             f'style="transform-origin:{nx - 10:.0f}px 0"/>')
    b.append(T("ARISTEA", nx, by2, hs, c["on"], BLACK))
    css += ".hl{animation:hl 1.1s cubic-bezier(.2,.8,.2,1) both .3s}@keyframes hl{from{transform:scaleX(0)}to{transform:scaleX(1)}}"

    # what I do
    fs = 15 if phone else 17
    left = hx
    maxw = (W - 8 - 2 * left) if phone else 600
    y = (by2 + 40) if phone else 150
    for ln in wrap("Full-stack & data engineer in Tirana. I build data pipelines, search that cites its sources, and websites businesses run on.", TEXT, fs, maxw):
        b.append(T(ln, left, y, fs, c["fg"]))
        y += fs * 1.4
    # chips
    x, y = left, y + 6
    for text, kind in [("DATA PIPELINES", "outline"), ("SEARCH & RAG", "outline"), ("WEBSITES & 3D", "outline"), ("NOVARIS LABS", "ink")]:
        w = MONO.width(text, 11.5, 0.6) + 22
        if x + w > W - 8 - 20:
            x, y = left, y + 36
        s, w = chip(c, x, y, text, kind)
        b.append(s)
        x += w + 10
    # size the panel to what's in it, then put the threads behind
    fy = round(y + 26 + 24) if phone else 258
    H = fy + 34 + 8
    bw, bh = W - 8, H - 8
    defs, th, tcss = threads(c, W, H, gap=12 if phone else 13)
    css = tcss + css
    b = [box(c, 0.75, 0.75, bw, bh), f'<defs>{defs}<clipPath id="in"><rect x="1.5" y="1.5" width="{bw - 1.5}" height="{bh - 1.5}"/></clipPath></defs>',
         f'<g clip-path="url(#in)">{th}</g>'] + b
    # footer row: open to work, with a live dot
    b.append(f'<rect x="1.5" y="{fy}" width="{bw - 1.5}" height="{bh - fy + 0.75}" fill="{c["bg"]}"/>'
             f'<rect x="0.75" y="{fy}" width="{bw}" height="1.2" fill="{c["rule"]}"/>')
    b.append(f'<circle cx="{24 + 5}" cy="{fy + 17}" r="4" fill="{c["accent"]}"/>'
             f'<circle class="pulse" cx="{24 + 5}" cy="{fy + 17}" r="4" fill="none" stroke="{c["accent"]}" stroke-width="1.5" style="transform-origin:29px {fy + 17}px"/>')
    css += ".pulse{animation:pulse 2s ease-out infinite}@keyframes pulse{from{transform:scale(1);opacity:.9}to{transform:scale(3.2);opacity:0}}"
    b.append(T("OPEN TO SOFTWARE, DATA & APPLIED-AI ROLES", 42, fy + 21, 11 if phone else 11.5, c["fg"], MONO, track=0.6))
    if not phone:
        b.append(T("TIRANA, ALBANIA · 41.33°N 19.82°E", bw - 22, fy + 21, 11.5, c["mute"], MONO, "end", track=0.6))
    title = "Hi, I'm Aristea. Full-stack and data engineer in Tirana: data pipelines, search that cites its sources, and websites businesses run on. Co-founder of Novaris Labs. Open to software, data and applied-AI roles. aristea.dev"
    return svg(W, H, title, "".join(b), css)

# ---------------------------------------------------------------- badges
BADGES = [("site", "AG", "aristea.dev", "PORTFOLIO"), ("linkedin", "in", "LinkedIn", "PROFILE"),
          ("novaris", "N", "Novaris Labs", "STUDIO"), ("cv", "CV", "Resume", "PDF")]

def badge(theme, icon, name, handle):
    c = THEMES[theme]
    w = 44 + 12 + SEMI.width(name, 15) + 10 + MONO.width(handle, 10.5, 0.5) + 16
    h = 40
    b = [box(c, 0.75, 0.75, w, h, off=3)]
    b.append(f'<rect x="0.75" y="0.75" width="40" height="{h}" fill="{c["accent"]}" stroke="{c["rule"]}" stroke-width="1.5"/>')
    b.append(T(icon, 20.75, 21 + 16 * BLACK.cap / 2, 16, c["on"], BLACK, "middle"))
    b.append(T(name, 52, 26, 15, c["fg"], SEMI))
    b.append(T(handle, 52 + SEMI.width(name, 15) + 10, 25.5, 10.5, c["mute"], MONO, track=0.5))
    return svg(math.ceil(w + 5), h + 5, f"{name} · {handle.lower()}", "".join(b))

# ---------------------------------------------------------------- GitHub numbers
def gh_graphql(q):
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if tok:
        req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": q}).encode(),
                                     {"Authorization": f"bearer {tok}", "Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(req))
    return json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", f"query={q}"]))

def github_data():
    q = ('{user(login:"%s"){createdAt repositories(ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,first:100){totalCount nodes{stargazerCount}}'
         'contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}' % USER)
    u = gh_graphql(q)["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    weeks = [w["contributionDays"] for w in cal["weeks"]]
    days = [d["contributionCount"] for w in weeks for d in w]
    run = best = 0
    for n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    # every calendar year since the account was made, for the plain graphs
    now = datetime.now(timezone.utc)
    since = int(u["createdAt"][:4])
    parts = []
    for y in range(now.year, since - 1, -1):
        end = now.strftime("%Y-%m-%dT%H:%M:%SZ") if y == now.year else f"{y}-12-31T23:59:59Z"
        parts.append(f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{end}")'
                     '{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}}')
    yu = gh_graphql('{user(login:"%s"){%s}}' % (USER, " ".join(parts)))["data"]["user"]
    years = [(y, yu[f"y{y}"]["contributionCalendar"]["totalContributions"],
              [w["contributionDays"] for w in yu[f"y{y}"]["contributionCalendar"]["weeks"]]) for y in range(now.year, since - 1, -1)]
    months, mq = [], []
    for k in range(11, -1, -1):
        y, m = now.year, now.month - k
        while m < 1:
            y, m = y - 1, m + 12
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        end = now.strftime("%Y-%m-%dT%H:%M:%SZ") if k == 0 else (datetime(ny, nm, 1, tzinfo=timezone.utc).timestamp() - 1)
        if k:
            end = datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        months.append((y, m))
        mq.append(f'm{len(mq)}:contributionsCollection(from:"{y}-{m:02d}-01T00:00:00Z",to:"{end}")'
                  '{restrictedContributionsCount contributionCalendar{totalContributions}}')
    mu = gh_graphql('{user(login:"%s"){%s}}' % (USER, " ".join(mq)))["data"]["user"]
    monthly = []
    for i, (y, m) in enumerate(months):
        cc = mu[f"m{i}"]
        tot, priv = cc["contributionCalendar"]["totalContributions"], cc["restrictedContributionsCount"]
        monthly.append((y, m, tot - priv, priv))
    return dict(total=cal["totalContributions"], weeks=weeks, active=sum(1 for n in days if n), streak=best, monthly=monthly,
                repos=u["repositories"]["totalCount"], stars=sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
                since=u["createdAt"][:4], years=years)

def github(theme, d, phone=False):
    c = THEMES[theme]
    W = 480 if phone else 880
    tiles = [(f"{d['total']}", "contributions", "in the last year", "ink"),
             (f"{d['active']}", "days I pushed", "in the last year", "accent"),
             (f"{d['streak']}", "days in a row,", "longest streak", "outline"),
             (f"{d['repos']}", "public repos,", f"on GitHub since {d['since']}", "outline")]
    cols = 2 if phone else 4
    pad, gap, th = 22, 14, 104
    rows = math.ceil(len(tiles) / cols)
    H = 78 + rows * (th + gap) + 14
    bw, bh = W - 8, H - 8
    b = [box(c, 0.75, 0.75, bw, bh)]
    b.append(T("ON GITHUB", pad, 50, 30, c["fg"], BLACK))
    today = datetime.now(timezone.utc).strftime("%-d %b %Y") if os.name != "nt" else datetime.now(timezone.utc).strftime("%#d %b %Y")
    b.append(T(("REDRAWN EVERY NIGHT · " if not phone else "") + today.upper(), bw - pad, 47, 11, c["mute"], MONO, "end", track=0.6))
    tw = (bw - 2 * pad - (cols - 1) * gap - 4) / cols
    for k, (num, l1, l2, kind) in enumerate(tiles):
        x = pad + (k % cols) * (tw + gap)
        y = 72 + (k // cols) * (th + gap)
        fill, ink, sub = {"ink": (c["fg"], c["bg"], c["bg"]), "accent": (c["accent"], c["on"], c["on"]),
                          "outline": (c["bg"], c["fg"], c["mute"])}[kind]
        b.append(box(c, x, y, tw, th, fill=fill, off=4))
        b.append(T(num, x + 14, y + 52, 46, ink if kind != "outline" or k != 3 else c["accent"], BLACK))
        b.append(T(f"[{k + 1}]", x + tw - 12, y + 20, 10.5, sub, MONO, "end"))
        b.append(T(l1, x + 14, y + 76, 11.5, ink, MONO))
        b.append(T(l2, x + 14, y + 92, 11.5, sub, MONO))
    title = (f"On GitHub: {d['total']} contributions in the last year, {d['active']} days with commits, "
             f"a {d['streak']}-day longest streak, {d['repos']} public repositories, on GitHub since {d['since']}.")
    return svg(W, H, title, "".join(b))

# ---------------------------------------------------------------- everything, public and private
def activity(theme, d, phone=False):
    """The whole year, private repos included: a total that rolls up like an odometer and
    monthly bars that grow in, split into public and private. Private repos stay anonymous."""
    c = THEMES[theme]
    W = 480 if phone else 880
    pad = 22
    mon = d["monthly"]
    pub, priv = sum(x[2] for x in mon), sum(x[3] for x in mon)
    total = pub + priv
    bw = W - 8
    css = [f".bar{{transform-box:fill-box;transform-origin:50% 100%;animation:grow 1s cubic-bezier(.2,.8,.2,1) both}}"
           f"@keyframes grow{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}"
           f".num{{opacity:0;animation:fade .5s ease-out both}}@keyframes fade{{to{{opacity:1}}}}"
           f".scan{{animation:scan 7s cubic-bezier(.45,0,.55,1) 3.2s infinite both}}"]
    b = []
    b.append(T("EVERYTHING I SHIP", pad, 48, 26 if phone else 28, c["fg"], BLACK))
    if not phone:
        b.append(T("PUBLIC + PRIVATE REPOS · LAST 12 MONTHS", bw - pad, 45, 11, c["mute"], MONO, "end", track=0.6))
    # the odometer
    ns = 88 if phone else 104
    digits = f"{total:,}"
    dw = max(BLACK.width(str(k), ns) for k in range(10))
    cap = ns * BLACK.cap
    ox, base = pad, (82 if phone else 92) + cap
    x = ox
    defs = [f'<clipPath id="od"><rect x="{ox - 4}" y="{base - cap - 6:.1f}" width="{W}" height="{cap + 12:.1f}"/></clipPath>']
    roll = []
    step = cap * 1.5
    for i, ch in enumerate(digits):
        if not ch.isdigit():
            roll.append(T(ch, x, base, ns, c["fg"], BLACK))
            x += BLACK.width(ch, ns)
            continue
        n = int(ch)
        # column holds 0..(10+n); it starts showing 0 and rolls until it shows n
        col = "".join(T(str(k % 10), x + (dw - BLACK.width(str(k % 10), ns)) / 2, base + k * step, ns,
                        c["accent"] if i == len(digits) - 1 else c["fg"], BLACK) for k in range(0, 10 + n + 1))
        dist = (10 + n) * step
        name = f"r{i}"
        css.append(f".{name}{{animation:{name} {1.6 + 0.25 * i:.2f}s cubic-bezier(.15,.7,.2,1) .4s both}}"
                   f"@keyframes {name}{{from{{transform:translateY(0)}}to{{transform:translateY(-{dist:.1f}px)}}}}")
        roll.append(f'<g class="{name}">{col}</g>')
        x += dw
    b.append(f'<g clip-path="url(#od)">{"".join(roll)}</g>')
    ty = base + 30
    b.append(T("contributions in the last 12 months", ox, ty, 12, c["fg"], MONO))
    sw = 10
    b.append(f'<rect x="{ox}" y="{ty + 16}" width="{sw}" height="{sw}" fill="{c["fg"]}"/>')
    b.append(T(f"{priv:,} in private repos", ox + sw + 8, ty + 25, 12, c["fg"], MONO))
    b.append(f'<rect x="{ox}" y="{ty + 36}" width="{sw}" height="{sw}" fill="{c["accent"]}"/>')
    b.append(T(f"{pub:,} in public repos", ox + sw + 8, ty + 45, 12, c["fg"], MONO))
    if priv > pub:
        b.append(T("Most of my work is client work,", ox, ty + 78, 13.5, c["mute"]))
        b.append(T("so it lives in private repos.", ox, ty + 96, 13.5, c["mute"]))
    left_end = ty + 106
    # the bars
    if phone:
        cx0, cy0, cw, ch = pad, left_end + 30, bw - 2 * pad, 180
    else:
        cx0, cy0, cw, ch = 340, 78, bw - pad - 340, 190
    peak = max((x[2] + x[3]) for x in mon) or 1
    slot = cw / len(mon)
    barw = slot * 0.62
    b.append(f'<rect x="{cx0}" y="{cy0 + ch:.1f}" width="{cw:.1f}" height="1.2" fill="{c["rule"]}"/>')
    for g in (0.5, 1.0):
        gy = cy0 + ch - ch * g
        b.append(f'<path d="M{cx0} {gy:.1f}H{cx0 + cw:.1f}" stroke="{c["empty"]}" stroke-width="1" stroke-dasharray="2 4"/>')
        b.append(T(f"{round(peak * g):,}", cx0 + cw, gy - 5, 9.5, c["mute"], MONO, "end"))
    for i, (y, m, pu, pr) in enumerate(mon):
        bx = cx0 + i * slot + (slot - barw) / 2
        hp = ch * pr / peak
        hu = ch * pu / peak
        delay = 0.5 + i * 0.09
        if pr:
            b.append(f'<rect class="bar" x="{bx:.1f}" y="{cy0 + ch - hp:.1f}" width="{barw:.1f}" height="{hp:.1f}" fill="{c["fg"]}" style="animation-delay:{delay:.2f}s"/>')
        if pu:
            b.append(f'<rect class="bar" x="{bx:.1f}" y="{cy0 + ch - hp - hu:.1f}" width="{barw:.1f}" height="{hu:.1f}" fill="{c["accent"]}" style="animation-delay:{delay + 0.35:.2f}s"/>')
        if pu + pr:
            b.append(T(f"{pu + pr}", bx + barw / 2, cy0 + ch - hp - hu - 6, 10, c["fg"], MONO, "middle",
                       extra=f' class="num" style="animation-delay:{delay + 0.8:.2f}s"'))
        lab = date(y, m, 1).strftime("%b").upper()
        b.append(T(lab, bx + barw / 2, cy0 + ch + 17, 9.5 if phone else 10, c["mute"], MONO, "middle"))
    # a light that keeps sweeping across the months
    css.append(f"@keyframes scan{{from{{transform:translateX(0)}}to{{transform:translateX({cw - 24:.0f}px)}}}}")
    defs.append(f'<linearGradient id="lg" x1="0" x2="1"><stop offset="0" stop-color="{c["accent"]}" stop-opacity="0"/>'
                f'<stop offset=".5" stop-color="{c["accent"]}" stop-opacity=".22"/><stop offset="1" stop-color="{c["accent"]}" stop-opacity="0"/></linearGradient>')
    b.append(f'<rect class="scan" x="{cx0}" y="{cy0 - 6}" width="24" height="{ch + 6}" fill="url(#lg)"/>')
    H = round(max(left_end, cy0 + ch + 26) + 22 + 8)
    b.insert(0, box(c, 0.75, 0.75, bw, H - 8))
    b.insert(1, f'<defs>{"".join(defs)}</defs>')
    title = (f"Everything I ship: {total:,} contributions in the last 12 months, {priv:,} of them in private repos "
             f"and {pub:,} in public ones, shown month by month.")
    return svg(W, H, title, "".join(b), "".join(css))

# ---------------------------------------------------------------- the city
def level(n):
    return 0 if n == 0 else 1 if n <= 2 else 2 if n <= 5 else 3 if n <= 9 else 4

def city(theme, weeks, total, phone=False):
    c = THEMES[theme]
    weeks = weeks[-24:] if phone else weeks
    rnd = random.Random(42)
    cols = len(weeks)
    cell, street = (12, 6) if phone else (11, 5)
    pitch = cell + street
    pad = 22
    top = 74
    ox = pad + street
    W = 480 if phone else 880
    ox = (W - 8 - cols * pitch + street) / 2
    oy = top + street
    H = round(oy + 7 * pitch + 44)
    bw, bh = W - 8, H - 8
    roadX = lambda i: ox - street / 2 + i * pitch
    roadY = lambda j: oy - street / 2 + j * pitch
    b = [box(c, 0.75, 0.75, bw, bh)]
    b.append(T("MY YEAR AS A CITY" if not phone else "SIX MONTHS AS A CITY", pad, 48, 26 if not phone else 24, c["fg"], BLACK))
    b.append(T("ONE BLOCK A DAY" if phone else "ONE BLOCK A DAY · CARS FROM NEURODRIVE", bw - pad, 45, 11, c["mute"], MONO, "end", track=0.6))
    st = [f"M{roadX(i):.1f} {roadY(0):.1f}V{roadY(7):.1f}" for i in range(cols + 1)]
    st += [f"M{roadX(0):.1f} {roadY(j):.1f}H{roadX(cols):.1f}" for j in range(8)]
    b.append(f'<path d="{"".join(st)}" stroke="{c["empty"]}" stroke-width="1" stroke-dasharray="2 3" fill="none"/>')
    blocks, cellpos = [], {}
    for i, wk in enumerate(weeks):
        for d in wk:
            j = d["weekday"]
            x, y = ox + i * pitch, oy + j * pitch
            cellpos[(i, j)] = (x, y)
            lv = level(d["contributionCount"])
            op = "" if lv == 0 else f' fill-opacity="{[0, .35, .58, .8, 1][lv]}"'
            blocks.append(f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{c["empty"] if lv == 0 else c["accent"]}"{op}/>')
    b.append("".join(blocks))
    style = [f".car{{fill:{c['car']}}}.ray{{stroke:{c['car']};stroke-width:.8;opacity:.6}}.hit{{fill:{c['accent']};opacity:0}}"]
    speed, flashes, cars = 46.0, [], []
    for k in range(3 if phone else 5):
        j = rnd.randint(1, 6)
        node, pts, segs, dist, last = [0, j], [(roadX(0) - 30, roadY(j)), (roadX(0), roadY(j))], [], 30.0, (1, 0)
        while node[0] < cols:
            opts = [(1, 0)] * 6 + [(0, 1), (0, -1)] * 2 if last == (1, 0) else [(1, 0)] * 3 + [last] * 2
            dx, dy = rnd.choice(opts)
            if not (0 <= node[1] + dy <= 7) or (dx, dy) == (-last[0], -last[1]):
                dx, dy = 1, 0
            ni, nj = node[0] + dx, node[1] + dy
            near = [(node[0], node[1] - 1), (node[0], node[1])] if dx else [(node[0] - 1, min(node[1], nj)), (node[0], min(node[1], nj))]
            segs.append((near, dist + pitch / 2))
            dist += pitch
            node = [ni, nj]
            pts.append((roadX(ni), roadY(nj)))
            last = (dx, dy)
        pts.append((roadX(cols) + 30, pts[-1][1]))
        dist += 30
        d, r = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}", 4
        for p0, p1, p2 in zip(pts, pts[1:], pts[2:]):
            v1 = (p1[0] - p0[0], p1[1] - p0[1]); v2 = (p2[0] - p1[0], p2[1] - p1[1])
            if v1[0] * v2[1] - v1[1] * v2[0] == 0:
                d += f"L{p1[0]:.1f} {p1[1]:.1f}"
                continue
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            a = (p1[0] - v1[0] / l1 * r, p1[1] - v1[1] / l1 * r); q = (p1[0] + v2[0] / l2 * r, p1[1] + v2[1] / l2 * r)
            d += f"L{a[0]:.1f} {a[1]:.1f}Q{p1[0]:.1f} {p1[1]:.1f} {q[0]:.1f} {q[1]:.1f}"
        d += f"L{pts[-1][0]:.1f} {pts[-1][1]:.1f}"
        T_ = dist / speed
        period = T_ + 1.5 + rnd.random() * 3
        start = rnd.random() * period
        cars.append(f'<g><animateMotion dur="{period:.2f}s" begin="-{start:.2f}s" repeatCount="indefinite" rotate="auto" '
                    f'keyPoints="0;1;1" keyTimes="0;{T_ / period:.4f};1" calcMode="linear" path="{d}"/>'
                    f'<path class="ray" d="M4 0L17 0M4 0L14 -7M4 0L14 7"/><rect class="car" x="-5" y="-2.6" width="10" height="5.2" rx="1.6"/></g>')
        name = f"h{k}"
        style.append(f"@keyframes {name}{{0%{{opacity:0}}{0.25 / period * 100:.3f}%{{opacity:.85}}{1.6 / period * 100:.3f}%,100%{{opacity:0}}}}")
        for near, m in segs:
            for cij in near:
                if cij in cellpos:
                    x, y = cellpos[cij]
                    flashes.append(f'<rect class="hit" x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="2" '
                                   f'style="animation:{name} {period:.2f}s linear {m / speed - start - period:.2f}s infinite"/>')
    b += ["".join(flashes), f'<defs><clipPath id="cc"><rect x="1.5" y="1.5" width="{bw - 1.5}" height="{bh - 1.5}"/></clipPath></defs>',
          f'<g clip-path="url(#cc)">{"".join(cars)}</g>']
    seen = None
    for i, wk in enumerate(weeks):
        m = date.fromisoformat(wk[0]["date"]).strftime("%b").upper()
        if m != seen and i < cols - 2:
            if seen is not None:
                b.append(T(m, ox + i * pitch, H - 8 - 16, 10, c["mute"], MONO, track=0.5))
            seen = m
    span = "six months" if phone else "year"
    title = f"The last {span} of GitHub contributions drawn as a city: each block is a day, and small cars with sensor rays drive the streets. {total} contributions in the last year."
    return svg(W, H, title, "".join(b), "".join(style))

# ---------------------------------------------------------------- the plain graph (for anyone who wants every day, no cars)
def graph(theme, weeks, heading, total, phone=False):
    c = THEMES[theme]
    W = 480 if phone else 880
    cell, gap = 11, 3
    pitch = cell + gap
    pad, labw = 22, 34
    chunks = [weeks[:27], weeks[27:]] if phone and len(weeks) > 27 else [weeks]
    block = 16 + 7 * pitch + 18
    H = round(70 + len(chunks) * block + 40)
    bw, bh = W - 8, H - 8
    b = [box(c, 0.75, 0.75, bw, bh)]
    b.append(T(heading, pad, 46, 24, c["fg"], BLACK))
    word = "contribution" if total == 1 else "contributions"
    b.append(T(f"{total:,} {word}".upper(), bw - pad, 44, 11, c["mute"], MONO, "end", track=0.6))
    fills = [c["empty"], c["accent"], c["accent"], c["accent"], c["accent"]]
    ops = [None, .35, .58, .8, 1]
    def cellrect(x, y, lv, size=cell):
        op = f' fill-opacity="{ops[lv]}"' if lv else ""
        return f'<rect x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" rx="2" fill="{fills[lv]}"{op}/>'
    y0 = 70
    for chunk in chunks:
        ox = pad + labw
        seen = None
        for i, wk in enumerate(chunk):
            m = date.fromisoformat(wk[0]["date"])
            if m.strftime("%b") != seen:
                if i < len(chunk) - 1 and (seen is not None or m.day <= 7 or i == 0):
                    b.append(T(m.strftime("%b").upper(), ox + i * pitch, y0 + 8, 10, c["mute"], MONO, track=0.4))
                seen = m.strftime("%b")
        gy = y0 + 16
        for j, name in ((1, "MON"), (3, "WED"), (5, "FRI")):
            b.append(T(name, pad, gy + j * pitch + cell - 2, 9.5, c["mute"], MONO, track=0.4))
        cells = []
        for i, wk in enumerate(chunk):
            for d in wk:
                cells.append(cellrect(ox + i * pitch, gy + d["weekday"] * pitch, level(d["contributionCount"])))
        b.append("".join(cells))
        y0 += block
    # the key
    ky = H - 8 - 26
    x = bw - pad - (5 * pitch - gap) - MONO.width("MORE", 10, 0.4) - 8
    b.append(T("LESS", x - 8, ky + cell - 1.5, 10, c["mute"], MONO, "end", track=0.4))
    for lv in range(5):
        b.append(cellrect(x + lv * pitch, ky, lv))
    b.append(T("MORE", x + 5 * pitch + 6, ky + cell - 1.5, 10, c["mute"], MONO, track=0.4))
    b.append(T("ONE SQUARE A DAY", pad, ky + cell - 1.5, 10, c["mute"], MONO, track=0.4))
    title = f"{heading.title()}: {total} {word} on GitHub, one square per day."
    return svg(W, H, title, "".join(b))

# ---------------------------------------------------------------- whoami
WHO = [("cmd", "whoami"),
       ("out", "aristea  ·  full-stack & data engineer  ·  tirana, albania"),
       ("dim", "I build data pipelines, search that cites its sources, and websites businesses run on."),
       ("gap", ""),
       ("cmd", "cat now.txt"),
       ("item", "intern in IT & Microdata at INSTAT, the Institute of Statistics"),
       ("item", "co-founder & full-stack developer at Novaris Labs"),
       ("item", "open to software, data and applied-AI roles"),
       ("gap", ""),
       ("cmd", "ls stack/"),
       ("out", "python  sql  typescript  react  next.js  three.js  django  rag  faiss"),
       ("gap", ""),
       ("end", "")]

def whoami(theme, phone=False):
    c = THEMES[theme]
    W = 480 if phone else 880
    fs = 12 if phone else 14
    lh = fs * 1.75
    x0 = 20 if phone else 26
    cw = MONO.width("m", fs)
    maxch = int((W - 8 - 2 * x0 - 2 * cw) / cw)
    lines = []
    for kind, text in WHO:
        if kind in ("out", "dim", "item") and len(text) > maxch:
            wl = wrap(text, MONO, fs, (maxch - (2 if kind == "item" else 0)) * cw)
            lines.append((kind, wl[0]))
            lines += [("cont" if kind == "item" else kind, t) for t in wl[1:]]
        else:
            lines.append((kind, text))
    top = 36
    H = round(top + 26 + sum(lh * (0.55 if k == "gap" else 1) for k, _ in lines) + 18)
    bw, bh = W - 8, H - 8
    b = [box(c, 0.75, 0.75, bw, bh)]
    b.append(f'<rect x="0.75" y="{top}" width="{bw}" height="1.2" fill="{c["rule"]}"/>')
    for k, col in enumerate([c["accent"], c["fg"], c["mute"]]):
        b.append(f'<circle cx="{20 + k * 16}" cy="{top / 2 + 0.5}" r="5" fill="{col}"/>')
    b.append(T("aristea@tirana: ~", bw / 2, top / 2 + 4.5, 11.5, c["mute"], MONO, "middle"))
    defs, css = [], [".cur{animation:blink 1.05s steps(1) infinite}@keyframes blink{50%{opacity:0}}"]
    t, y = 0.7, top + 26 + fs
    for i, (kind, text) in enumerate(lines):
        if kind == "gap":
            y += lh * 0.55
            t += 0.15
            continue
        if kind == "end":
            b.append(T("$", x0, y, fs, c["accent"], MONO))
            b.append(f'<g opacity="0"><set attributeName="opacity" to="1" begin="{t:.2f}s" fill="freeze"/>'
                     f'<rect class="cur" x="{x0 + 2 * cw:.1f}" y="{y - fs * 0.85:.1f}" width="{cw:.1f}" height="{fs * 1.1:.1f}" fill="{c["accent"]}"/></g>')
            break
        g = []
        if kind == "cmd":
            g.append(T("$", x0, y, fs, c["accent"], MONO))
            g.append(T(text, x0 + 2 * cw, y, fs, c["fg"], MONO))
            dur = 0.07 * len(text) + 0.1
            reveal = (t + 0.25, dur)
            t += 0.25 + dur + 0.35
        else:
            if kind == "item":
                g.append(T("›", x0, y, fs, c["accent"], MONO))
            ink = c["mute"] if kind == "dim" else c["fg"]
            g.append(T(text, x0 + (2 * cw if kind in ("item", "cont") else 0), y, fs, ink, MONO))
            reveal = (t, 0.01)
            t += 0.12
        defs.append(f'<clipPath id="l{i}"><rect x="0" y="{y - lh * 0.8:.1f}" width="0" height="{lh:.1f}">'
                    f'<animate attributeName="width" from="0" to="{W}" begin="{reveal[0]:.2f}s" dur="{reveal[1]:.2f}s" fill="freeze" '
                    f'calcMode="{"discrete" if False else "linear"}"/></rect></clipPath>')
        start_x = x0 + 2 * cw if kind == "cmd" else 0
        if kind == "cmd":   # the prompt shows at once, the command types out
            b.append(g[0])
            b.append(f'<g clip-path="url(#l{i})">{g[1]}</g>')
            defs[-1] = defs[-1].replace('x="0"', f'x="0"').replace('from="0" to', f'from="{start_x:.1f}" to')
        else:
            b.append(f'<g clip-path="url(#l{i})">{"".join(g)}</g>')
        y += lh
    b.insert(1, f'<defs>{"".join(defs)}</defs>')
    title = ("whoami: Aristea, full-stack and data engineer in Tirana, Albania. I build data pipelines, search that cites its sources, "
             "and websites businesses run on. Now: intern in IT and Microdata at INSTAT; co-founder and full-stack developer at Novaris Labs; "
             "open to software, data and applied-AI roles. Stack: Python, SQL, TypeScript, React, Next.js, Three.js, Django, RAG, FAISS.")
    return svg(W, H, title, "".join(b), "".join(css))

# ---------------------------------------------------------------- section labels
def section(theme, title, note, phone=False):
    c = THEMES[theme]
    W = 480 if phone else 880
    fs = 26 if phone else 30
    tw = BLACK.width(title, fs) + 28
    h = fs + 22
    b = [box(c, 0.75, 6.75, tw, h, fill=c["accent"], off=5)]
    b.append(T(title, 14.75, 6.75 + h / 2 + fs * BLACK.cap / 2, fs, c["on"], BLACK))
    s, _ = chip(c, tw + 20, 6.75 + (h - 26) / 2, note, "outline")
    b.append(s)
    return svg(W, h + 14, f"{title.title()}. {note.lower()}", "".join(b))

# ---------------------------------------------------------------- project cards
CARDS = [
    dict(id="shporta", name="SHPORTA.APP", url="shporta.app", status=("LIVE", "accent"),
         line="Every night it reads the prices of Albania’s online shops and shows where the same product costs least.",
         tags=["web app", "browser extension", "iPhone app"]),
    dict(id="fiskal", name="ASISTENTI FISKAL", url="aristeaaa-assistent.hf.space", status=("MSC THESIS", "ink"),
         line="Albanian tax-law answers where every claim cites the article behind it, or it refuses to answer.",
         tags=["python", "faiss", "bm25", "bge-m3"]),
    dict(id="kupon", name="KUPON", url="kupon.novaris.al", status=("LIVE", "accent"),
         line="Scan the code on a receipt to see if it was declared to the tax office, then see what you spend.",
         tags=["web app", "qr scan", "free, no account"]),
    dict(id="neurodrive", name="NEURODRIVE", url="aristxa.github.io/neurodrive", status=("OPEN SOURCE", "outline"),
         line="Neural-network cars learn to drive cities you draw, by neuro-evolution. Plain JavaScript.",
         tags=["javascript", "genetic algorithm", "zero deps"]),
]
_shot_cache = {}

def shot(name, width_px):
    key = (name, width_px)
    if key not in _shot_cache:
        im = Image.open(ROOT / "shots" / f"{name}.png").convert("RGB")
        h = round(im.height * width_px / im.width)
        im = im.resize((width_px, h), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=72, optimize=True, progressive=True)
        _shot_cache[key] = (base64.b64encode(buf.getvalue()).decode(), h / width_px)
    return _shot_cache[key]

def card(theme, p, phone=False):
    c = THEMES[theme]
    W, H = 430, 386
    bw, bh = W - 7, H - 17
    b = [box(c, 0.75, 0.75, bw, bh)]
    bar = 30
    for k in range(3):
        b.append(f'<circle cx="{16 + k * 12}" cy="{bar / 2 + 0.5}" r="3.6" fill="none" stroke="{c["fg"]}" stroke-width="1.1"/>')
    b.append(T(p["url"], 62, bar / 2 + 4.3, 11, c["mute"], MONO))
    b.append(f'<rect x="0.75" y="{bar}" width="{bw}" height="1.2" fill="{c["rule"]}"/>')
    # the screenshot; tall pages pan slowly from top to bottom and back
    ix, iy, iw = 1.5, bar + 1.2, bw - 1.5
    ih = (250 if phone else 200) - iy
    data, ratio = shot(p["id"], 2 * round(iw))
    imh = iw * ratio
    b.append(f'<defs><clipPath id="sc"><rect x="{ix}" y="{iy}" width="{iw}" height="{ih:.1f}"/></clipPath></defs>')
    pan = imh - ih
    css = ""
    if pan > 40:
        css = (f".pan{{animation:pan {max(10, pan / 22):.1f}s cubic-bezier(.45,0,.55,1) infinite}}"
               f"@keyframes pan{{0%,14%{{transform:translateY(0)}}50%,64%{{transform:translateY(-{pan:.0f}px)}}100%{{transform:translateY(0)}}}}")
    b.append(f'<g clip-path="url(#sc)"><image class="pan" x="{ix}" y="{iy:.1f}" width="{iw}" height="{imh:.1f}" '
             f'preserveAspectRatio="xMidYMin slice" href="data:image/jpeg;base64,{data}" xlink:href="data:image/jpeg;base64,{data}"/></g>')
    b.append(f'<rect x="0.75" y="{iy + ih:.1f}" width="{bw}" height="1.2" fill="{c["rule"]}"/>')
    y0 = iy + ih
    if phone:
        ns = 44
        name = p["name"]
        while BLACK.width(name, ns) > bw - 36 and ns > 24:
            ns -= 1
        b.append(T(name, 18, y0 + 24 + ns * BLACK.cap, ns, c["fg"], BLACK))
        s, _ = chip(c, 18, y0 + 34 + ns * BLACK.cap, p["status"][0], p["status"][1], size=17, h=36)
        b.append(s)
    else:
        b.append(T(p["name"], 18, y0 + 46, 34, c["fg"], BLACK))
        st, kind = p["status"]
        sw = MONO.width(st, 10.5, 0.6) + 22
        s, _ = chip(c, bw - 16 - sw, y0 + 20, st, kind, size=10.5, h=24)
        b.append(s)
        y = y0 + 74
        for ln in wrap(p["line"], TEXT, 14, bw - 36)[:2]:
            b.append(T(ln, 18, y, 14, c["fg"]))
            y += 20
        x = 18
        for tag in p["tags"]:
            s, w = chip(c, x, bh - 38, tag.upper(), "outline", size=10, h=22, track=0.5)
            b.append(s)
            x += w + 8
    title = f"{p['name'].title()}: {p['line']} {p['url']}"
    return svg(W, H, title, "".join(b), css)

# ---------------------------------------------------------------- main
def main():
    OUT.mkdir(exist_ok=True)
    for f in OUT.glob("*.svg"):
        f.unlink()
    d = github_data()
    for theme in THEMES:
        for phone in (False, True):
            tag = f"{'-phone' if phone else ''}-{theme}"
            put = lambda name, s: (OUT / f"{name}{tag}.svg").write_text(s, encoding="utf-8")
            put("hero", hero(theme, phone))
            put("github", github(theme, d, phone))
            put("activity", activity(theme, d, phone))
            put("city", city(theme, d["weeks"], d["total"], phone))
            put("graph-12m", graph(theme, d["weeks"], "LAST 12 MONTHS", d["total"], phone))
            for y, n, wks in d["years"]:
                if n:
                    put(f"graph-{y}", graph(theme, wks, str(y), n, phone))
            put("whoami", whoami(theme, phone))
            put("label-build", section(theme, "WHAT I BUILD", "4 PROJECTS · MORE ON ARISTEA.DEV", phone))
            for p in CARDS:
                put(f"card-{p['id']}", card(theme, p, phone))
        for key, icon, name, handle in BADGES:
            (OUT / f"badge-{key}-{theme}.svg").write_text(badge(theme, icon, name, handle), encoding="utf-8")
    (OUT / "graphs.json").write_text(json.dumps({"total": d["total"], "years": [[y, n] for y, n, _ in d["years"]]}), encoding="utf-8")
    total = 0
    for f in sorted(OUT.glob("*.svg")):
        total += f.stat().st_size
    print(f"{len(list(OUT.glob('*.svg')))} files, {total / 1024:.0f} KB")

if __name__ == "__main__":
    main()
