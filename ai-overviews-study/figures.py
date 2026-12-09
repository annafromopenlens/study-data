#!/usr/bin/env python3
"""Draw the article figures from the same queries run.py uses. Needs matplotlib.
python3 figures.py [font_dir] [out_dir]   writes PNGs (2,400 px wide) to out_dir, default ./figures-out.
The repo checker rejects images, so keep the PNGs outside the repo."""
import csv, re, sqlite3, pathlib, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

here = pathlib.Path(__file__).parent
out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else here.parent.parent / "figures-out"
out.mkdir(parents=True, exist_ok=True)

# --- run the study queries (same loader as run.py) ---
db = sqlite3.connect(":memory:")
db.create_function("regexp", 2, lambda p, v: 1 if v is not None and re.search(p, v) else 0)
def load(t, f, cols):
    db.execute(f"CREATE TABLE {t} ({', '.join(cols)})")
    with open(here / f, newline="", encoding="utf-8") as fh:
        rows = [[r.get(c, "") or "" for c in cols] for r in csv.DictReader(fh)]
    db.executemany(f"INSERT INTO {t} VALUES ({','.join('?'*len(cols))})", rows)
load("answers", "answers.csv", ["service", "prompt", "usable"])
db.execute("UPDATE answers SET usable = CAST(usable AS INTEGER)")
load("links", "links.csv", ["service", "prompt", "url", "domain"])
load("domain_map", "domain-map.csv", ["domain", "url_contains", "category", "note"])
load("domain_types", "domain-types.csv", ["domain", "category", "note"])
res = {}
for b in re.split(r"^-- name: ", (here / "queries.sql").read_text(), flags=re.M)[1:]:
    title, _, sql = b.partition("\n")
    if title == "setup": db.executescript(sql); continue
    res[title.split()[0]] = db.execute(sql.strip().rstrip(";")).fetchall()

# --- style: OpenLens light tokens ---
INK, MUTED, BLUE, GOLD, GRID, BG = "#17212B", "#5B6773", "#1769AA", "#9A6500", "#D9DEE3", "#FFFFFF"
fdir = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
fam = "DejaVu Sans"
if fdir and (fdir / "Archivo-Regular.ttf").exists():
    for f in fdir.glob("Archivo-*.ttf"): font_manager.fontManager.addfont(str(f))
    fam = "Archivo"
plt.rcParams.update({"font.family": fam, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "figure.facecolor": BG, "axes.facecolor": BG})

def hbar(name, title, sub, labels, vals, texts, colors, foot, h=4.6):
    fig, ax = plt.subplots(figsize=(8, h), dpi=300)
    fig.subplots_adjust(left=0.30, right=0.94, top=0.80, bottom=0.14)
    y = range(len(labels))[::-1]
    ax.barh(list(y), vals, color=colors, height=0.62)
    ax.set_yticks(list(y)); ax.set_yticklabels(labels, fontsize=10)
    for yy, v, t in zip(y, vals, texts):
        ax.text(v + max(vals) * 0.015, yy, t, va="center", fontsize=10, color=INK)
    ax.set_xlim(0, max(vals) * 1.18); ax.xaxis.set_visible(False)
    for s in ("top", "right", "bottom"): ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(GRID); ax.tick_params(length=0)
    fig.text(0.03, 0.93, title, fontsize=13.5, fontweight="bold", ha="left", va="top")
    fig.text(0.03, 0.865, sub, fontsize=10, color=MUTED, ha="left", va="top")
    fig.text(0.03, 0.03, foot, fontsize=8.5, color=MUTED, ha="left", va="bottom")
    fig.savefig(out / f"{name}.png", facecolor=BG); plt.close(fig)

# fig 1: coverage
c = res["1"][0]; exp, stored, usable = c[0], c[1], c[2]
w = res["5"][0][0]
hbar("fig-02-coverage", "192 of 200 searches gave a usable answer",
     "Searches OpenLens ran on Google, December 2026",
     ["Searches run", "Answers stored", "Usable answers", "Usable answers with stored links"],
     [exp, stored, usable, w], [f"{exp}", f"{stored}", f"{usable}", f"{w}  (42% of 192)"],
     [GRID, GRID, BLUE, GOLD], "Source: OpenLens study, 200 Google searches, 10 US cities, 10 services.")

# fig 2: source types (answers)
names = {"directory_or_listing": "Directory or listing", "brand_or_business": "Business or brand site",
         "community": "Community (forums, social)", "review_site": "Review site", "news_media": "News or media",
         "ranked_list": "Ranked list", "reference": "Reference", "other": "Other"}
rows = res["2"]
hbar("fig-03-source-types", "Directories were linked in 32% of answers",
     "Share of the 192 usable answers with a stored link to each source type",
     [names[r[0]] for r in rows], [r[1]/r[2]*100 for r in rows], [f"{r[1]}  ({r[1]/r[2]*100:.0f}%)" if r[1]/r[2]*100 >= 10 else f"{r[1]}  ({r[1]/r[2]*100:.1f}%)" for r in rows],
     [BLUE if r[0] == "directory_or_listing" else GRID for r in rows],
     "One answer can link several types. Source: OpenLens study, December 2026.", h=5.2)

# fig 3: by service
rows = sorted(res["6"], key=lambda r: -r[2] / r[1])
hbar("fig-04-by-service", "Stored links ranged from 16 of 20 answers to 2 of 18",
     "Usable answers with at least one stored link, by service",
     [r[0] for r in rows], [r[2] / r[1] * 100 for r in rows], [f"{r[2]} of {r[1]}  ({r[2]/r[1]*100:.0f}%)" for r in rows],
     [BLUE] * len(rows), "Each service has 18 to 20 usable answers, so one answer moves a percentage by about 5 points.", h=5.6)

# fig 4: top sites (merge the two Super Lawyers hosts, as query 7 does)
sites = {r[0]: (r[2], r[3]) for r in res["4"]}
q7 = {(r[0], r[1]): r[2] for r in res["7"]}
sl = q7[("Personal injury lawyer", "superlawyers.com")]
items = [("Yelp", sites["yelp.com"][1]), ("Reddit", sites["reddit.com"][1]), ("Facebook", sites["facebook.com"][1]),
         ("Justia", sites["justia.com"][1]), ("Super Lawyers", sl), ("Angi", sites["angi.com"][1]), ("Zillow", sites["zillow.com"][1])]
items.sort(key=lambda t: -t[1])
hbar("fig-05-top-sites", "Yelp was linked in 34 of 192 answers",
     "Answers with a stored link to each of the most frequent sites",
     [i[0] for i in items], [i[1] for i in items], [f"{i[1]}  ({i[1]/192*100:.0f}%)" if i[1]/192*100 >= 10 else f"{i[1]}  ({i[1]/192*100:.1f}%)" for i in items],
     [BLUE if i[0] == "Yelp" else GRID for i in items],
     "Justia and Super Lawyers appeared only in injury lawyer answers. Source: OpenLens study, December 2026.", h=4.8)
print("wrote", sorted(p.name for p in out.glob("*.png")))
