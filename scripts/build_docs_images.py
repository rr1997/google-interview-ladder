#!/usr/bin/env python3
"""Rebuild every image in docs/images (run it after the plan, the ladders or the diagrams change):

    python3 scripts/build_docs_images.py

- docs/diagrams/*.d2 (architecture and pipelines, written by hand) -> docs/images/<name>.svg and <name>.png
- two topic maps generated from the data: dsa-topics (the 25 patterns of the 30-day sheet, week by week) and
  design-topics (the 30 design days, coloured by track)
- page previews of every PDF in sheets/ -> docs/images/sheets/<name>.png
Screenshots of the room come from the browser test: python3 tests/run_all.py --only browser --shots docs/images/screens
Needs d2 (brew install d2), Google Chrome and pdftoppm (brew install poppler).
"""
import collections
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DIAGRAMS = REPO / "docs" / "diagrams"
IMAGES = REPO / "docs" / "images"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
D2 = shutil.which("d2") or "/opt/homebrew/bin/d2"
WEEK_COLOURS = ["#e8f0fe", "#e6f4ea", "#fef7e0", "#fce8e6"]
TRACKS = {"HLD": ("High-level design", "#e8f0fe", "#0b57d0"), "LLD": ("Low-level design + patterns", "#e6f4ea", "#137333"),
          "GenAI": ("GenAI / LLM systems", "#f3e8fd", "#8e24aa"), "MLSD": ("ML system design", "#fef7e0", "#b06000")}
# Which pages of each sheet to preview (1-based).
PREVIEWS = {"30_Day_Interview_Plan.pdf": [1], "Google_30_Day_Interview_Sheet.pdf": [1, 2],
            "Google_L4_L5_LeetCode_Ladder.pdf": [1, 3], "System_Design_AI_Ladder.pdf": [1, 2],
            "Google_30_Day_Sheet.pdf": [1]}


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def dsa_topics():
    sys.path.insert(0, str(REPO / "dsa_ladder"))
    from model import PNAME
    from month_plan import WEEKS_INTERVIEW, interview_days, load_all
    A, disc, rep = load_all()
    _, weeks = interview_days(A, disc, rep, "prefer_recent")
    out = ["# layout: dagre", "...@_style", "direction: down", ""]
    for w, ((title, keys), (_, seq)) in enumerate(zip(WEEKS_INTERVIEW, weeks), 1):
        count = collections.Counter(it["pattern"] for it in seq)
        google = sum(1 for it in seq if it["kind"] == "orig")
        days = f"days {7 * w - 6}-{7 * w}"
        out.append(f"w{w}: {q(f'Week {w} · {title} ({days}) · {len(seq)} problems, {google} original Google questions')} {{")
        out.append(f"  grid-rows: {-(-len(keys) // 4)}")
        out.append("  grid-columns: 4")
        out.append(f'  style: {{fill: "{WEEK_COLOURS[w - 1]}"; stroke: "#5f6368"}}')
        for k in keys:
            out.append(f"  {k.lower()}: {q(f'{PNAME[k]}  ·  {count[k]}')} {{class: step}}")
        out.append("}")
    out += ['final: "Days 29-30\\nfinal mock loops\\n(mixed patterns)" {class: done}',
            'w1 -> w2: "harder"', 'w2 -> w3: "harder"', 'w3 -> w4: "harder"', "w4 -> final"]
    return "\n".join(out) + "\n"


def design_topics():
    sys.path.insert(0, str(REPO))
    import daily
    plan = json.loads((REPO / "daily.json").read_text())
    out = ["# layout: dagre", "direction: down", "classes: {"]
    for t, (_, fill, stroke) in TRACKS.items():
        out.append(f'  {t.lower()}: {{style: {{fill: "{fill}"; stroke: "{stroke}"; border-radius: 6}}}}')
    out += ["}", "", 'legend: "Tracks" {', "  grid-columns: 4"]
    for t, (name, _, _) in TRACKS.items():
        out.append(f"  {t.lower()}: {q(f'{t} · {name}')} {{class: {t.lower()}}}")
    out.append("}")
    groups = [(1, 7), (8, 14), (15, 21), (22, 28), (29, 30)]
    for g, (lo, hi) in enumerate(groups, 1):
        style = next(s for s in daily.STYLES if s[0] <= lo <= s[1])
        head = f"Week {g} · {style[2]} (days {lo}-{hi})" if g < 5 else f"Final · {style[2]} (days {lo}-{hi})"
        out += [f"g{g}: {q(head)} {{", f"  grid-rows: {-(-(hi - lo + 1) // 4)}", "  grid-columns: 4"]
        for d in plan["days"][lo - 1:hi]:
            x = d["design"]
            name = re.sub(r"^Design (an? |the )?", "", x["topic"])
            name = name[0].upper() + name[1:]
            label = f"{d['day']} · {name}\\nasked {x['count']}x"
            out.append(f'  d{d["day"]}: "{label}" {{class: {x["track"].lower()}}}')
        out.append("}")
    out += ["legend -> g1: {style.opacity: 0}", "g1 -> g2", "g2 -> g3", "g3 -> g4", "g4 -> g5"]
    return "\n".join(out) + "\n"


def svg_size(svg):
    m = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg)
    return (float(m.group(1)), float(m.group(2))) if m else (1200.0, 800.0)


def png_from_svg(svg_path, png_path):
    """Screenshot the SVG in headless Chrome, as an <img> like GitHub shows it; about 2000 px wide at most."""
    w, h = svg_size(svg_path.read_text())
    scale = max(1.0, min(2.0, 2000 / w))
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "img.html"
        page.write_text(f'<html><body style="margin:0;background:#fff"><img src="{svg_path.as_uri()}" '
                        f'style="display:block;width:{w:.0f}px;height:{h:.0f}px"></body></html>')
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/u",
                        f"--force-device-scale-factor={scale:.2f}", f"--window-size={w:.0f},{h:.0f}",
                        f"--screenshot={png_path}", page.as_uri()], check=True, capture_output=True, timeout=120)


def render_diagrams():
    (DIAGRAMS / "dsa-topics.d2").write_text(dsa_topics())
    (DIAGRAMS / "design-topics.d2").write_text(design_topics())
    for src in sorted(DIAGRAMS.glob("*.d2")):
        if src.name.startswith("_"):
            continue
        svg = IMAGES / f"{src.stem}.svg"
        text = src.read_text()
        layout = [] if "sequence_diagram" in text or "# layout: dagre" in text else ["--layout=elk"]
        subprocess.run([D2, *layout, "--pad=24", str(src), str(svg)], check=True, capture_output=True, cwd=DIAGRAMS)
        png_from_svg(svg, IMAGES / f"{src.stem}.png")
        print(f"  {svg.relative_to(REPO)} + .png")


def render_sheets():
    out = IMAGES / "sheets"
    out.mkdir(exist_ok=True)
    for name, pages in PREVIEWS.items():
        for page in pages:
            dst = out / f"{Path(name).stem}_p{page}"
            subprocess.run(["pdftoppm", "-png", "-singlefile", "-f", str(page), "-l", str(page), "-scale-to", "1100",
                            str(REPO / "sheets" / name), str(dst)], check=True, capture_output=True)
            print(f"  {dst.relative_to(REPO)}.png")


if __name__ == "__main__":
    IMAGES.mkdir(parents=True, exist_ok=True)
    render_diagrams()
    render_sheets()
