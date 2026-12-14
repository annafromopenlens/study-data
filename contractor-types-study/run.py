#!/usr/bin/env python3
"""Load the CSV files in this folder into an in-memory SQLite database, run every query in queries.sql, then recompute
every figure the guides may print (intervals, design effects, paired gaps, run-to-run agreement) from the `f` table and
print each beside its expected value. Standard library only:  python3 run.py"""
import csv, math, re, sqlite3, pathlib
from statistics import NormalDist
from itertools import combinations

here = pathlib.Path(__file__).parent
db = sqlite3.connect(":memory:")
db.create_function("regexp", 2, lambda pattern, value: 1 if value is not None and re.search(pattern, value) else 0)


def parent(h):
    """Registrable domain: last two labels, or last three when the second-to-last is com, net, org or co."""
    labels = (h or "").split(".")
    if len(labels) < 2:
        return h
    return ".".join(labels[-3:] if labels[-2] in ("com", "net", "org", "co") and len(labels) >= 3 else labels[-2:])


db.create_function("parent", 1, parent)


def load(table, file, cols):
    db.execute(f"CREATE TABLE {table} ({', '.join(cols)})")
    with open(here / file, newline="", encoding="utf-8") as f:
        rows = [[r.get(c, "") or "" for c in cols] for r in csv.DictReader(f)]
    db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(cols))})", rows)


load("prompts", "prompts.csv", ["topic", "category", "phrasing", "city", "prompt"])
load("answers", "answers.csv", ["platform", "collected_via", "run", "date", "topic", "category", "prompt", "outcome", "usable"])
db.execute("UPDATE answers SET usable = CAST(usable AS INTEGER)")
load("links", "links.csv", ["platform", "run", "prompt", "url", "domain", "openlens_domain"])
load("domain_map", "domain-map.csv", ["domain", "url_contains", "category", "note"])
load("domain_types", "domain-types.csv", ["domain", "category", "note"])

blocks = re.split(r"^-- name: ", (here / "queries.sql").read_text(encoding="utf-8"), flags=re.M)[1:]
for b in blocks:
    title, _, sql = b.partition("\n")
    print(f"\n== {title}")
    if title == "setup":
        db.executescript(sql)
        continue
    cur = db.execute(sql.strip().rstrip(";"))
    print(" | ".join(d[0] for d in cur.description))
    for row in cur:
        print(" | ".join(str(v) for v in row))

# ------------------------------------------------------------------ statistics (the method of the study plan, section 7)
Z = NormalDist().inv_cdf(0.975)
RUNS = ["A", "B", "C"]
cells = db.execute("SELECT platform, run, prompt, topic, category, city, d, b, l FROM f").fetchall()
N_SERVICES = db.execute("SELECT count(DISTINCT topic) FROM prompts").fetchone()[0]
by = {}
for pl, run, prompt, topic, cat, city, d, b, l in cells:
    by[(pl, run, prompt)] = {"topic": topic, "cat": cat, "city": city, "d": d, "b": b, "l": l}


def wilson(k, n):
    p = k / n; den = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / den; h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def icc_anova(groups):
    groups = [g for g in groups if g]
    k = len(groups); n = sum(len(g) for g in groups)
    if k < 2 or n <= k:
        return 0.0
    grand = sum(sum(g) for g in groups) / n
    ssb = sum(len(g) * (sum(g) / len(g) - grand) ** 2 for g in groups)
    ssw = sum(sum((x - sum(g) / len(g)) ** 2 for x in g) for g in groups)
    msb, msw = ssb / (k - 1), ssw / (n - k)
    n0 = (n - sum(len(g) ** 2 for g in groups) / n) / (k - 1)
    den = msb + (n0 - 1) * msw
    return max(0.0, (msb - msw) / den) if den > 0 else 0.0


def icc(pl, o, by_key):
    """ICC of answers about the same topic (or city), each answer centred on its assistant x category mean."""
    cs = [v for (p, r, q), v in by.items() if p == pl]
    mean = {}
    for v in cs:
        mean.setdefault(v["cat"], []).append(v[o])
    mean = {k: sum(x) / len(x) for k, x in mean.items()}
    g = {}
    for v in cs:
        g.setdefault(v[by_key], []).append(v[o] - mean[v["cat"]])
    return icc_anova(list(g.values()))


def deff(m, i):
    return 1.0 if m <= 1 or not i else 1 + (m - 1) * i


def share(pl, o):
    cs = [v for (p, r, q), v in by.items() if p == pl]
    n = len(cs); k = sum(v[o] for v in cs)
    ms, mc = n / len({v["topic"] for v in cs}), n / len({v["city"] for v in cs})
    d = max(deff(ms, icc(pl, o, "topic")), deff(mc, icc(pl, o, "city")))
    lo, hi = wilson(k / n * (n / d), n / d)
    return k, n, k / n, lo, hi, d


def binom_two_sided(k, n):
    if n == 0:
        return 1.0
    k = min(k, n - k)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def paired(a, b, runs, o="d"):
    both = oa = ob = nei = 0
    for (p, r, q), v in by.items():
        if p != a or r not in runs or (b, r, q) not in by:
            continue
        u, w = v[o], by[(b, r, q)][o]
        both += u and w; oa += u and not w; ob += w and not u; nei += (not u) and (not w)
    n = both + oa + ob + nei
    m = n / N_SERVICES
    i = (icc(a, o, "topic") + icc(b, o, "topic")) / 2
    d = deff(m, i)
    g = (oa - ob) / n
    se = math.sqrt(max(0.0, (oa + ob) - (oa - ob) ** 2 / n)) / n * math.sqrt(d)
    bd, cd = (round(oa / d), round(ob / d)) if d > 1 else (oa, ob)
    p = binom_two_sided(min(bd, cd), bd + cd) if bd + cd else 1.0
    return g, g - Z * se, g + Z * se, d, p, both, oa, ob, nei


def kappa(pl, o):
    out = []
    for r1, r2 in combinations(RUNS, 2):
        xs = [(v[o], by[(pl, r2, q)][o]) for (p, r, q), v in by.items() if p == pl and r == r1 and (pl, r2, q) in by]
        n = len(xs); po = sum(x == y for x, y in xs) / n
        pa, pb = sum(x for x, _ in xs) / n, sum(y for _, y in xs) / n
        pe = pa * pb + (1 - pa) * (1 - pb)
        out.append((po - pe) / (1 - pe) if pe < 1 else None)  # None: 100% (or 0%) in both runs, kappa not computable
    return out


def kappa_text(ks):
    if all(k is None for k in ks):
        return "not computable: 100% in every run (fully consistent)"
    return f"{sum(ks) / 3:.2f} ({' / '.join(f'{x:.2f}' for x in ks)})"


results = []


def check(label, got, want):
    ok = got == want
    results.append(ok)
    print(f"{'MATCH' if ok else 'DIFF '}  {label}: {got}   (expected {want})")


pc = lambda x: f"{100 * x:.1f}"
print("\n== Figures that pass the guide test, recomputed (version i: unread run C answers kept, as in the data files).\n"
      "   The three that use ChatGPT wait for its run C verdict (see README, What the data can't show).")
g, lo, hi, d, p, both, oa, ob, nei = paired("Perplexity", "ChatGPT", RUNS)
check("Perplexity vs ChatGPT, same prompts, directory gap (points, 95% interval)", f"{100 * g:+.1f} ({100 * lo:+.1f} to {100 * hi:+.1f})", "+53.5 (+48.1 to +58.8)")
check("  design effect", f"{d:.2f}", "3.06")
check("  both / Perplexity only / ChatGPT only / neither", f"{both} / {oa} / {ob} / {nei}", "471 / 646 / 20 / 34")
rg = []
for r in RUNS:
    gr, *_, pr, _, _, _, _ = paired("Perplexity", "ChatGPT", [r])
    rg.append(f"{100 * gr:+.1f}")
    check(f"  run {r}: exact p below 0.0001 (so below 0.05 after Benjamini-Hochberg over the run's 3 planned tests)", pr < 0.0001 / 3, True)
check("  run gaps A / B / C (each at least 15 points, same direction: 'supported')", " / ".join(rg), "+51.1 / +53.8 / +55.4")
for a, b, want, wruns in (("Perplexity", "Gemini", "+26.7 (+22.2 to +31.2)", "+31.6 / +21.9 / +26.6"),
                          ("ChatGPT", "Gemini", "-26.8 (-32.5 to -21.1)", "-20.0 / -31.2 / -29.1")):
    g, lo, hi, d, p, *_ = paired(a, b, RUNS)
    check(f"{a} vs {b}, same prompts, directory gap (points, 95% interval)", f"{100 * g:+.1f} ({100 * lo:+.1f} to {100 * hi:+.1f})", want)
    check(f"  below 5% after Benjamini-Hochberg across the study's 21 comparisons (21 x p < 0.05)", 21 * p < 0.05, True)
    check(f"  run gaps A / B / C (same direction in every run)", " / ".join(f"{100 * paired(a, b, [r])[0]:+.1f}" for r in RUNS), wruns)
for pl, o, lab, want, wk in (("Perplexity", "l", "answers with at least one link", "1172 of 1172 = 100.0% (99.7% to 100.0%)", "not computable: 100% in every run (fully consistent)"),
                             ("ChatGPT", "b", "answers linking a business or brand site", "423 of 1199 = 35.3% (30.5% to 40.4%)", "0.42 (0.36 / 0.48 / 0.43)"),
                             ("Perplexity", "b", "answers linking a business or brand site", "1068 of 1172 = 91.1% (87.2% to 93.9%)", "0.41 (0.33 / 0.52 / 0.39)")):
    k, n, s, lo, hi, d = share(pl, o)
    check(f"{pl}: {lab}", f"{k} of {n} = {pc(s)}% ({pc(lo)}% to {pc(hi)}%)", want)
    ks = kappa(pl, o)
    check(f"  run-to-run agreement on this outcome, mean kappa (A-B / A-C / B-C)", kappa_text(ks), wk)
for pl, want in (("ChatGPT", "0.31"), ("Perplexity", "0.30"), ("Gemini", "0.10")):
    check(f"{pl}: mean kappa on the directory outcome (under 0.40, so its gaps carry the method note)", f"{sum(kappa(pl, 'd')) / 3:.2f}", want)
print(f"\n{sum(results)} of {len(results)} figures match.")
