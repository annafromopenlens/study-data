#!/usr/bin/env python3
"""Re-compute every figure the two medical guides take from this study, from the CSV files in this folder.
Standard library only:  python3 run.py

1. Loads prompts.csv and answers.csv into an in-memory SQLite database and prints every query in queries.sql.
2. Computes, as the study's analysis did: shares with 95% intervals that allow for answers about the same service
   being alike (design effect from the intraclass correlation by service), gaps between kinds of care (Newcombe
   intervals, z-tests on effective sample sizes), same-prompt gaps between assistants (paired, exact McNemar test on
   design-effect-shrunk disagreements), run-to-run agreement (Cohen's kappa), the plan's decision rule for the two
   planned comparisons, and the Benjamini-Hochberg correction across all 16 comparisons the study ran.
3. Prints each figure beside the value in the study's data file (expected.json) and says MATCH or DIFF."""
import csv, json, math, pathlib, sqlite3, sys
from statistics import NormalDist

here = pathlib.Path(__file__).parent
Z95 = NormalDist().inv_cdf(0.975)

# ------------------------------------------------------------------------------------------------ load and query
db = sqlite3.connect(":memory:")
for table in ("prompts", "answers"):
    rows = list(csv.DictReader(open(here / f"{table}.csv", newline="", encoding="utf-8")))
    cols = list(rows[0])
    db.execute(f"CREATE TABLE {table} ({', '.join(cols)})")
    db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(cols))})", [tuple(r[c] for c in cols) for r in rows])
db.execute("UPDATE answers SET usable = CAST(usable AS INTEGER), links_directory = CAST(links_directory AS INTEGER)")
for block in (here / "queries.sql").read_text().split("-- name: ")[1:]:
    name, sql = block.split("\n", 1)
    cur = db.execute(sql)
    print(f"== {name.strip()}\n   " + " | ".join(d[0] for d in cur.description))
    for row in cur.fetchall():
        print("   " + " | ".join(str(x) for x in row))
print()

CATS = ["Primary care", "Office-based specialists", "Surgeons", "Hospitals or facilities"]
P = ["ChatGPT", "Perplexity", "Gemini"]
RUNS = ["A", "B", "C"]
meta = [dict(zip(("cat", "service", "phr", "city", "prompt"), r)) for r in
        db.execute("SELECT category, service, phrasing, city, prompt FROM prompts ORDER BY prompt")]
N = len(meta); IDX = {m["prompt"]: i for i, m in enumerate(meta)}
BITS = {r: {pl: [None] * N for pl in P} for r in RUNS}
for pl, run, prompt, d in db.execute("SELECT platform, run, prompt, links_directory FROM answers WHERE usable = 1"):
    BITS[run][pl][IDX[prompt]] = d
assert all(v is not None for r in RUNS for pl in P for v in BITS[r][pl]), "every answer is usable in this study"
CI_ = {c: [i for i, m in enumerate(meta) if m["cat"] == c] for c in CATS}


# ------------------------------------------------------------------------------------------------ statistics
def wilson(count, n):
    p = count / n; den = 1 + Z95 * Z95 / n
    c = (p + Z95 * Z95 / (2 * n)) / den
    h = Z95 * math.sqrt(p * (1 - p) / n + Z95 * Z95 / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def deff(size, icc):
    return 1.0 if (not size or size <= 1 or not icc) else 1 + (size - 1) * icc


def icc_anova(groups):
    groups = [g for g in groups if g]; k = len(groups); n = sum(len(g) for g in groups)
    if k < 2 or n <= k:
        return 0.0
    grand = sum(sum(g) for g in groups) / n
    ssb = sum(len(g) * (sum(g) / len(g) - grand) ** 2 for g in groups)
    ssw = sum(sum((x - sum(g) / len(g)) ** 2 for x in g) for g in groups)
    msb, msw = ssb / (k - 1), ssw / (n - k)
    n0 = (n - sum(len(g) ** 2 for g in groups) / n) / (k - 1)
    den = msb + (n0 - 1) * msw
    return max(0.0, (msb - msw) / den) if den > 0 else 0.0


def binom_two_sided(k, n):
    if n == 0:
        return 1.0
    k = min(k, n - k)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def z2(h1, n1, h2, n2):
    p1, p2 = h1 / n1, h2 / n2; p = (h1 + h2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2)); z = (p1 - p2) / se if se else 0.0
    return math.erfc(abs(z) / math.sqrt(2))


def newcombe(h1, n1, h2, n2, d=1.0):
    p1, p2 = h1 / n1, h2 / n2
    l1, u1 = wilson(h1 / d, n1 / d); l2, u2 = wilson(h2 / d, n2 / d); g = p1 - p2
    return g, (g - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), g + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2))


def bh(ps):
    m = len(ps); order = sorted(range(m), key=lambda j: ps[j]); adj = [0.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        j = order[rank - 1]; prev = min(prev, ps[j] * m / rank); adj[j] = prev
    return adj


def cells(runs=RUNS, plats=P, idx=range(N)):
    return [(r, pl, i, BITS[r][pl][i]) for r in runs for pl in plats for i in idx]


def hits(cs):
    return sum(y for *_, y in cs)


def icc_by(cs, key):
    """ICC by service (or city) on residuals centred per run and assistant."""
    mean = {}
    for r, pl, i, y in cs: mean.setdefault((r, pl), []).append(y)
    mean = {k: sum(v) / len(v) for k, v in mean.items()}
    g = {}
    for r, pl, i, y in cs: g.setdefault(meta[i][key], []).append(y - mean[(r, pl)])
    groups = list(g.values())
    return max(0.0, icc_anova(groups)), sum(map(len, groups)) / len(groups)


def design(cs):
    return deff(*reversed(icc_by(cs, "service")))


def cat_gap(a, b, runs=RUNS, plats=P, d=None):
    d = d or design(cells(runs, plats))
    A, B = cells(runs, plats, CI_[a]), cells(runs, plats, CI_[b])
    g, ci = newcombe(hits(A), len(A), hits(B), len(B), d)
    return {"gap": g, "ci": ci, "p": z2(hits(A) / d, len(A) / d, hits(B) / d, len(B) / d)}


def paired(a, b):
    both = oa = ob = nei = 0
    for r in RUNS:
        for i in range(N):
            x, y = BITS[r][a][i], BITS[r][b][i]
            both += x == y == 1; nei += x == y == 0; oa += (x, y) == (1, 0); ob += (x, y) == (0, 1)
    n = both + oa + ob + nei; diff = (oa - ob) / n
    dd = deff(12, icc_by(cells(), "service")[0])  # 4 prompts per service x 3 runs
    se = math.sqrt(max(0.0, (oa + ob) - (oa - ob) ** 2 / n)) / n * math.sqrt(dd)
    bd, cd = round(oa / dd), round(ob / dd)
    return {"gap": diff, "ci": (diff - Z95 * se, diff + Z95 * se), "p": binom_two_sided(min(bd, cd), bd + cd) if bd + cd else 1.0,
            "counts": (oa, ob, both, nei)}


def share(r, plats, keep):
    v = [BITS[r][pl][i] for pl in plats for i in range(N) if keep(meta[i])]
    return sum(v) / len(v)


# ------------------------------------------------------------------------------------------------ the 16 comparisons
H, O, PC, SU = "Hospitals or facilities", "Office-based specialists", "Primary care", "Surgeons"
cat = lambda c: (lambda m: m["cat"] == c)
reviews = lambda m: m["phr"] == "with good reviews"; best = lambda m: m["phr"] == "best"
comps = [("Hospital or facility vs Office specialist (planned comparison 1)", True, lambda: cat_gap(H, O), lambda r: share(r, P, cat(H)) - share(r, P, cat(O))),
         ("Primary care vs Office specialist (planned comparison 2)", True, lambda: cat_gap(PC, O), lambda r: share(r, P, cat(PC)) - share(r, P, cat(O)))]
for a, b, an, bn in ((SU, O, "Surgeon", "Office specialist"), (SU, PC, "Surgeon", "Primary care"), (H, PC, "Hospital or facility", "Primary care"), (H, SU, "Hospital or facility", "Surgeon")):
    comps.append((f"{an} vs {bn} (three platforms, three runs)", False, (lambda a, b: lambda: cat_gap(a, b))(a, b),
                  (lambda a, b: lambda r: share(r, P, cat(a)) - share(r, P, cat(b)))(a, b)))
for pl in P:
    for a, b, an in ((H, O, "Hospital or facility"), (PC, O, "Primary care")):
        comps.append((f"{an} vs Office specialist, {pl} only", False, (lambda a, b, pl: lambda: cat_gap(a, b, plats=[pl], d=design(cells(plats=[pl]))))(a, b, pl),
                      (lambda a, b, pl: lambda r: share(r, [pl], cat(a)) - share(r, [pl], cat(b)))(a, b, pl)))
dph = deff(icc_by(cells(), "service")[1] / 2, icc_by(cells(), "service")[0])


def phrasing():
    A, B = cells(idx=[i for i in range(N) if reviews(meta[i])]), cells(idx=[i for i in range(N) if best(meta[i])])
    g, ci = newcombe(hits(A), len(A), hits(B), len(B), dph)
    return {"gap": g, "ci": ci, "p": z2(hits(A) / dph, len(A) / dph, hits(B) / dph, len(B) / dph)}


comps.append(("'with good reviews' vs 'best' phrasing (all categories)", False, phrasing, lambda r: share(r, P, reviews) - share(r, P, best)))
for a, b in (("Perplexity", "ChatGPT"), ("Perplexity", "Gemini"), ("ChatGPT", "Gemini")):
    comps.append((f"{a} vs {b}, same prompts (paired)", False, (lambda a, b: lambda: paired(a, b))(a, b),
                  (lambda a, b: lambda r: share(r, [a], lambda m: True) - share(r, [b], lambda m: True))(a, b)))
assert len(comps) == 16

# plan's decision rule for the planned comparisons: per run, BH over the two, same direction, >= 15 points, all three runs
labels = []
per_run = {}
for r in RUNS:
    d = design(cells([r])); t = [cat_gap(H, O, [r], d=d), cat_gap(PC, O, [r], d=d)]
    for x, q in zip(t, bh([x["p"] for x in t])): x["p_bh"] = q
    per_run[r] = t
for k in range(2):
    t = [per_run[r][k] for r in RUNS]
    same = all(x["gap"] > 0 for x in t) or all(x["gap"] < 0 for x in t)
    ok = same and all(x["p_bh"] < 0.05 for x in t) and all(abs(x["gap"]) >= 0.15 for x in t)
    labels.append("supported" if ok else ("exploratory" if same else "not supported"))

res = [f() for _, _, f, _ in comps]
adj = bh([x["p"] for x in res])
fam = []
for k, ((name, planned, _, rf), x, q) in enumerate(zip(comps, res, adj)):
    gaps = [rf(r) for r in RUNS]; same = all(g > 0 for g in gaps) or all(g < 0 for g in gaps)
    elig = (labels[k] == "supported") if planned else (q < 0.05 and same)
    fam.append({"name": name, **x, "p_bh_all16": q, "run_gaps": gaps, "guide_eligible": elig})

# run-to-run agreement
kap = {}
for pl in P:
    ks = []
    for a, b in (("A", "B"), ("B", "C"), ("A", "C")):
        x, y = BITS[a][pl], BITS[b][pl]; n = len(x); po = sum(u == v for u, v in zip(x, y)) / n
        pa, pb = sum(x) / n, sum(y) / n; pe = pa * pb + (1 - pa) * (1 - pb)
        ks.append((po - pe) / (1 - pe) if pe < 1 else 1.0)
    kap[pl] = sum(ks) / 3

# single shares
dp = design(cells())
shares = []
for pl in P:
    cs = cells(plats=[pl]); h = hits(cs); d = design(cs)
    shares.append({"name": f"{pl}: answers linking a directory or listing site", "share": h / len(cs), "hits": h, "n": len(cs),
                   "ci": wilson(h / d, len(cs) / d), "guide_eligible": kap[pl] >= 0.40})
for c, cn in ((PC, "Primary care"), (O, "Office specialist"), (SU, "Surgeon"), (H, "Hospital or facility")):
    cs = cells(idx=CI_[c]); h = hits(cs)
    shares.append({"name": f"{cn}: answers linking a directory or listing site (three platforms pooled)", "share": h / len(cs), "hits": h,
                   "n": len(cs), "ci": wilson(h / dp, len(cs) / dp), "guide_eligible": c in (O, H) and labels[0] == "supported"})
cs = cells(); h = hits(cs)
shares.append({"name": "All categories: answers linking a directory or listing site (three platforms pooled)", "share": h / len(cs),
               "hits": h, "n": len(cs), "ci": wilson(h / dp, len(cs) / dp), "guide_eligible": False})

# ------------------------------------------------------------------------------------------------ compare with the data file
E = json.load(open(here / "expected.json"))
pts = lambda x: f"{100 * x:+.1f}"; pc = lambda x: f"{100 * x:.1f}%"
ok = []


def check(label, got, exp):
    ok.append(got == exp); print(f"{'MATCH' if got == exp else 'DIFF '}  {label}: {got}   (data file: {exp})")


for f, e in zip(fam, E["comparisons"]):
    assert f["name"].replace("ChatGPT", "chatgpt").lower()[:20] == e["name"].replace("ChatGPT", "chatgpt").lower()[:20], (f["name"], e["name"])
    check(f"{f['name']}: gap", pts(f["gap"]), pts(e["gap"]))
    check(f"{f['name']}: 95% interval", f"{pts(f['ci'][0])} to {pts(f['ci'][1])}", f"{pts(e['ci'][0])} to {pts(e['ci'][1])}")
    check(f"{f['name']}: runs A / B / C", " / ".join(pts(g) for g in f["run_gaps"]), " / ".join(pts(g) for g in e["run_gaps"]))
    check(f"{f['name']}: BH across 16", f"{f['p_bh_all16']:.4f}", f"{e['p_bh_all16']:.4f}")
    check(f"{f['name']}: in the guides", f["guide_eligible"], e["guide_eligible"])
for s, e in zip(shares, E["shares"]):
    check(f"{s['name']}: share", f"{pc(s['share'])} ({s['hits']} of {s['n']})", f"{pc(e['share'])} ({e['hits']} of {e['n']})")
    check(f"{s['name']}: 95% interval", f"{pc(s['ci'][0])} to {pc(s['ci'][1])}", f"{pc(e['ci'][0])} to {pc(e['ci'][1])}")
    check(f"{s['name']}: in the guides", s["guide_eligible"], e["guide_eligible"])
for pl, key in zip(P, ("chatgpt_app", "perplexity_app", "gemini_app")):
    check(f"{pl}: run-to-run agreement (mean kappa)", f"{kap[pl]:.2f}", f"{E['kappa'][key]:.2f}")
oa, ob, both, nei = fam[13]["counts"]
check("Perplexity vs ChatGPT, same prompts: only Perplexity / only ChatGPT / both / neither", f"{oa} / {ob} / {both} / {nei}", "126 / 23 / 187 / 48")
check("Planned comparison labels", " / ".join(labels), "supported / exploratory")
print(f"\n{sum(ok)} of {len(ok)} match")
sys.exit(0 if all(ok) else 1)
