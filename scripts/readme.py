"""Writes README.md (every image as a <picture> with light, dark and phone versions)
and preview.html (GitHub's light and dark columns, and a phone) to check it locally."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def pic(name, alt, width="100%", phone=True, height=None):
    src = []
    if phone:
        src += [f'<source media="(prefers-color-scheme: dark) and (max-width: 600px)" srcset="assets/{name}-phone-dark.svg">',
                f'<source media="(max-width: 600px)" srcset="assets/{name}-phone-light.svg">']
    src.append(f'<source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">')
    size = f'height="{height}"' if height else f'width="{width}"'
    return f'<picture>{"".join(src)}<img src="assets/{name}-light.svg" {size} alt="{alt}"></picture>'

def badge(key, href, alt):
    return f'<a href="{href}">{pic("badge-" + key, alt, phone=False, height=45)}</a>'

CARDS = [
    ("shporta", "https://shporta.app/", "shporta.app: every night it reads the prices of Albania's online shops and shows where the same product costs least. Live."),
    ("fiskal", "https://aristeaaa-assistent.hf.space/", "Asistenti Fiskal: Albanian tax-law answers where every claim cites the article behind it. MSc thesis."),
    ("kupon", "https://kupon.novaris.al/", "Kupon: scan a receipt to see if it was declared to the tax office, then see what you spend. Live."),
    ("neurodrive", "https://github.com/Aristxa/neurodrive", "NeuroDrive: neural-network cars learn to drive cities you draw, by neuro-evolution. Open source."),
]

HERO_ALT = ("Hi, I'm Aristea. Full-stack and data engineer in Tirana: data pipelines, search that cites its sources, "
            "and websites businesses run on. Open to software, data and applied-AI roles.")
CITY_ALT = ("The last year of my GitHub contributions drawn as a city: each block is a day, "
            "and small cars with sensor rays drive the streets between them.")
WHO_ALT = ("whoami: Aristea, full-stack and data engineer in Tirana. Now at shporta.app and Novaris Labs, "
           "open to software, data and applied-AI roles.")

def plain_graphs():
    """The same activity as a plain graph, folded away, for anyone who wants every day without the cars."""
    import json
    meta = json.loads((ROOT / "assets" / "graphs.json").read_text(encoding="utf-8"))
    total = meta["total"]
    alt = f"Last 12 months: {total:,} contributions on GitHub, one square per day"
    out = [f'<details><summary><b>Full activity, without the cars</b> · last 12 months: {total:,} contributions</summary>\n\n'
           f'{pic("graph-12m", alt)}\n\n</details>']
    for y, n in [(y, n) for y, n in meta["years"] if n]:  # an empty year is just an empty grid
        word = "contribution" if n == 1 else "contributions"
        alt = f"{y}: {n:,} {word} on GitHub, one square per day"
        out.append(f'<details><summary>{y}: {n:,} {word}</summary>\n\n{pic(f"graph-{y}", alt)}\n\n</details>')
    return "\n".join(out)

def readme():
    cards = "\n".join(f'<a href="{u}">{pic("card-" + k, alt, width="49%")}</a>' for k, u, alt in CARDS)
    return f"""<a href="https://aristea.dev">{pic("hero", HERO_ALT)}</a>

<p align="center">
{badge("site", "https://aristea.dev", "aristea.dev, portfolio")}
{badge("linkedin", "https://www.linkedin.com/in/aristea-gjokthomi/", "LinkedIn")}
{badge("novaris", "https://www.novaris.al/en/", "Novaris Labs, my studio")}
{badge("cv", "https://aristea.dev/Aristea-Gjokthomi-Resume.pdf", "Resume, PDF")}
</p>

{pic("github", "My numbers on GitHub")}

{pic("activity", "Everything I ship: all my contributions in the last 12 months, public and private repos, month by month")}

{pic("city", CITY_ALT)}

{plain_graphs()}

{pic("whoami", WHO_ALT)}

{pic("label-build", "What I build")}

<p align="center">
{cards}
</p>

<p align="center"><sub>More: <a href="https://github.com/Aristxa/Cool-City">CoolCity Tirana</a> · <a href="https://aristxa.github.io/bank-efficiency-ndea/">Efficiency of Albanian Banks</a> · <a href="https://github.com/Aristxa/FINSCOPE">FinScope</a> · <a href="https://github.com/Aristxa/twinned">twinned</a> · <a href="https://www.novaris.al/en/work/">Novaris library</a><br>Drawn in the aristea.dev style · numbers and the city are redrawn every night by a GitHub Action · <a href="https://aristea.dev">aristea.dev</a></sub></p>
"""

def render(md, theme, phone):
    def pick(m):
        block = m.group(0)
        name, rest = re.search(r'<img src="assets/([\w-]+)-light\.svg"([^>]*)>', block).groups()
        f = f"{name}{'-phone' if phone and 'phone-dark' in block else ''}-{theme}.svg"
        return f'<img src="assets/{f}"{rest}>'
    return re.sub(r"<picture>.*?</picture>", pick, md, flags=re.S)

def preview(md):
    css = ('body{margin:0;padding:24px;background:#d0d0d0;display:flex;gap:24px;align-items:flex-start;font:14px/1.5 -apple-system,"Segoe UI",sans-serif}'
           '.col{border:1px solid #d0d7de;border-radius:6px;padding:24px;box-sizing:border-box}.light{background:#fff;color:#1f2328}'
           '.dark{background:#0d1117;color:#e6edf3;border-color:#30363d}.wide{width:896px}.phone{width:400px}'
           'p[align=center]{text-align:center}img{max-width:100%;vertical-align:top}a{color:#0969da}.dark a{color:#4493f8}'
           '.stack{display:flex;flex-direction:column;gap:24px}.md>*{margin:0 0 16px}')
    out = [f'<!doctype html><meta charset="utf-8"><title>Profile preview</title><style>{css}</style><div class="stack">']
    for size in ("wide", "phone"):
        if size == "phone":
            out.append('</div><div class="stack">')
        for theme in ("light", "dark"):
            body = render(md, theme, size == "phone")
            body = "".join(f"<div>{chunk}</div>" for chunk in body.split("\n\n"))
            out.append(f'<div class="col md {theme} {size}">{body}</div>')
    return "\n".join(out) + "</div>"

if __name__ == "__main__":
    md = readme()
    (ROOT / "README.md").write_text(md, encoding="utf-8")
    (ROOT / "preview.html").write_text(preview(md), encoding="utf-8")
    print("README.md and preview.html written")
