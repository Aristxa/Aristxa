"""Real screenshots of the projects, for the cards. Run by hand when a project changes:
    python scripts/shots.py [name ...]
Pages that scroll are captured tall, and the card pans down them slowly."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "shots"
SITES = {  # name: (url, height of the capture)
    "shporta": ("https://shporta.app/", 2000),
    "fiskal": ("https://aristeaaa-assistent.hf.space/", 800),
    "kupon": ("https://kupon.novaris.al/", 1700),
    "neurodrive": ("https://aristxa.github.io/neurodrive/", 800),
}
only = sys.argv[1:]
OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, (url, tall) in SITES.items():
        if only and name not in only:
            continue
        pg = b.new_page(viewport={"width": 1280, "height": 800})
        try:
            pg.goto(url, wait_until="networkidle", timeout=60000)
        except Exception as e:
            print(name, "slow:", e.__class__.__name__)
        pg.wait_for_timeout(6000)
        if tall > 800:  # scroll once so lazy content and scroll animations are drawn
            pg.mouse.wheel(0, tall)
            pg.wait_for_timeout(2500)
            pg.evaluate("window.scrollTo(0, 0)")
            pg.wait_for_timeout(1500)
            pg.screenshot(path=str(OUT / f"{name}.png"), full_page=True,
                          clip={"x": 0, "y": 0, "width": 1280, "height": tall})
        else:
            pg.screenshot(path=str(OUT / f"{name}.png"))
        print(name, "ok")
        pg.close()
    b.close()
