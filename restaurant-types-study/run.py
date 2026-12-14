#!/usr/bin/env python3
"""Load the CSV files in this folder into an in-memory SQLite database, run every query in queries.sql, then
re-compute every figure the study's guides may use (shares with 95% intervals and design effects, run-to-run kappas,
the planned comparisons and all 21 comparisons with Benjamini-Hochberg adjustment) from the `cells` table, and print
each beside the value OpenLens published. Standard library only:  python3 run.py

Version (i) keeps the 215 run C answers whose text has not been read yet (outcome answer_not_read_for_intent);
version (ii) leaves them out. The statistics follow README.md ("Statistics")."""
import csv, math, re, sqlite3, pathlib
from itertools import combinations
from statistics import NormalDist

here = pathlib.Path(__file__).parent
db = sqlite3.connect(":memory:")


def load(table, file, cols):
    db.execute(f"CREATE TABLE {table} ({', '.join(cols)})")
    with open(here / file, newline="", encoding="utf-8") as f:
        rows = [[r.get(c, "") or "" for c in cols] for r in csv.DictReader(f)]
    db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(cols))})", rows)


load("prompts", "prompts.csv", ["category", "service", "city", "phrasing", "prompt"])
load("answers", "answers.csv", ["platform", "collected_via", "run", "date", "category", "prompt", "outcome", "usable"])
db.execute("UPDATE answers SET usable = CAST(usable AS INTEGER)")
load("links", "links.csv", ["platform", "run", "prompt", "url", "domain", "openlens_domain"])
load("domain_map", "domain-map.csv", ["domain", "url_contains", "category", "note"])
load("domain_types", "domain-types.csv", ["domain", "category", "kind", "note"])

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

# ------------------------------------------------------------------ statistics
Z = NormalDist().inv_cdf(0.975)
RUNS = ["A", "B", "C"]
PLATFORMS = ["ChatGPT", "Perplexity", "Google AI", "Gemini"]
CATS = ["Cuisine", "Dietary need", "Occasion", "Everyday and walk-in"]
COMPS = [("dietary_vs_cuisine", "Dietary need vs Cuisine", ["Dietary need"], ["Cuisine"]),
         ("occasion_vs_everyday", "Occasion vs Everyday and walk-in", ["Occasion"], ["Everyday and walk-in"])]
PAIR = ("Perplexity", "ChatGPT")
meta = [dict(zip(("category", "service", "city", "phrasing", "prompt"), r))
        for r in db.execute("SELECT category, service, city, phrasing, prompt FROM prompts ORDER BY rowid")]
N = len(meta)
POS = {m["prompt"]: i for i, m in enumerate(meta)}
SERVICES = sorted({m["service"] for m in meta})
CI_ = {c: [i for i, m in enumerate(meta) if m["category"] == c] for c in CATS}


def load_cells(version):
    data = {r: {p: [None] * N for p in PLATFORMS} for r in RUNS}
    for run, pl, prompt, usable, read, d, b, l in db.execute("SELECT run, platform, prompt, usable, read_for_intent, d, b, l FROM cells"):
        if usable == 1 and (version == "i" or read == 1):
            data[run][pl][POS[prompt]] = {"d": d, "b": b, "l": l}
    return data


def wilson(count, n):
    p = count / n; den = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / den; h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def deff1(m, icc):
    return 1.0 if (not m or m <= 1 or not icc) else 1 + (m - 1) * icc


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


def bh(ps):
    m = len(ps); order = sorted(range(m), key=lambda j: ps[j]); adj = [0.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        j = order[rank - 1]; prev = min(prev, ps[j] * m / rank); adj[j] = prev
    return adj


def ztest(p1, n1, p2, n2):
    pbar = (p1 * n1 + p2 * n2) / (n1 + n2); se = math.sqrt(pbar * (1 - pbar) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se if se > 0 else 0.0
    return math.erfc(abs(z) / math.sqrt(2))


def newcombe(p1, n1, p2, n2):
    l1, u1 = wilson(p1 * n1, n1); l2, u2 = wilson(p2 * n2, n2); g = p1 - p2
    return g - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), g + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def binom_two_sided(k, n):
    if n == 0:
        return 1.0
    k = min(k, n - k)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def kappa(x, y):
    n = len(x); po = sum(a == b for a, b in zip(x, y)) / n; pa, pb = sum(x) / n, sum(y) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


sign = lambda g: (g > 0) - (g < 0)


class Study:
    def __init__(self, data):
        self.data = data; self._icc = {}

    def cells(self, runs, plats, idx=None, o="d"):
        idx = range(N) if idx is None else idx
        return [(r, p, i, self.data[r][p][i][o]) for r in runs for p in plats for i in idx if self.data[r][p][i] is not None]

    def icc(self, runs, plats, by, idx=None, o="d"):
        key = (tuple(runs), tuple(plats), by, None if idx is None else tuple(idx), o)
        if key not in self._icc:
            cs = self.cells(runs, plats, idx, o); mean = {}
            for r, p, i, y in cs:
                mean.setdefault((p, meta[i]["category"]), []).append(y)
            mean = {k: sum(v) / len(v) for k, v in mean.items()}; g = {}
            for r, p, i, y in cs:
                g.setdefault(meta[i][by], []).append(y - mean[(p, meta[i]["category"])])
            self._icc[key] = max(0.0, icc_anova(list(g.values()))) if g else 0.0
        return self._icc[key]

    def deff(self, cs, icc_s, icc_c):
        ns = len({meta[i]["service"] for *_, i, _ in cs}); nc = len({meta[i]["city"] for *_, i, _ in cs})
        return max(deff1(len(cs) / ns, icc_s), deff1(len(cs) / nc, icc_c))

    def pooled(self, runs, idx, o="d"):
        cs = self.cells(runs, PLATFORMS, idx, o); per = {}
        for r, p, i, y in cs:
            per.setdefault(p, []).append(y)
        share = sum(sum(v) / len(v) for v in per.values()) / len(per)
        d = self.deff(cs, self.icc(runs, PLATFORMS, "service", o=o), self.icc(runs, PLATFORMS, "city", o=o))
        return {"share": share, "n": len(cs), "deff": d}

    def platform(self, runs, pl, idx=None, o="d"):
        cs = self.cells(runs, [pl], idx, o); h = sum(y for *_, y in cs); share = h / len(cs)
        d = self.deff(cs, self.icc(runs, [pl], "service", o=o), self.icc(runs, [pl], "city", o=o)); neff = len(cs) / d
        return {"hits": h, "n": len(cs), "share": share, "deff": d, "neff": neff, "ci": wilson(share * neff, neff)}

    def side(self, runs, ia, ib, mode="max_both"):
        A, B = self.pooled(runs, ia), self.pooled(runs, ib)
        if mode == "max_both":
            d = max(A["deff"], B["deff"]); na, nb = A["n"] / d, B["n"] / d
        else:
            na, nb = A["n"] / A["deff"], B["n"] / B["deff"]
        return {"gap": A["share"] - B["share"], "ci": newcombe(A["share"], na, B["share"], nb), "p": ztest(A["share"], na, B["share"], nb)}

    def paired(self, runs, a, b, o="d"):
        both = oa = ob = nei = 0
        for r in runs:
            for i in range(N):
                x, y = self.data[r][a][i], self.data[r][b][i]
                if x is not None and y is not None:
                    u, v = x[o], y[o]
                    both += u and v; nei += (not u) and (not v); oa += u and not v; ob += v and not u
        n = both + oa + ob + nei; m = n / len(SERVICES)
        idx = sorted({i for r in runs for i in range(N) if self.data[r][a][i] is not None and self.data[r][b][i] is not None})
        d = deff1(m, self.icc(runs, [a, b], "service", idx, o))
        diff = (oa - ob) / n
        se = math.sqrt(max(0.0, (oa + ob) - (oa - ob) ** 2 / n)) / n * math.sqrt(d)
        bd, cd = (round(oa / d), round(ob / d)) if d > 1 else (oa, ob)
        p = binom_two_sided(min(bd, cd), bd + cd) if bd + cd else 1.0
        return {"gap": diff, "ci": (diff - Z * se, diff + Z * se), "p": p, "both": both, "oa": oa, "ob": ob, "nei": nei, "deff": d}

    def idx(self, cats):
        return [i for c in cats for i in CI_[c]]


f1 = lambda x: f"{100 * x:.1f}"
pv = lambda p: "<0.001" if p < 0.001 else f"{p:.3f}"


def figures(version):
    S = Study(load_cells(version)); e = {}
    for pl, o, lab in (("Perplexity", "d", "directory"), ("Perplexity", "l", "with_link"), ("ChatGPT", "b", "business_or_brand")):
        x = S.platform(RUNS, pl, o=o)
        e[f"{pl}: answers {lab} (three runs)"] = f"{x['hits']} of {x['n']} = {f1(x['share'])}% (95% {f1(x['ci'][0])} to {f1(x['ci'][1])}; design effect {x['deff']:.2f})"
    ag = {}
    for x, y in combinations(RUNS, 2):
        for pl in PLATFORMS:
            for o in "dbl":
                u = [(S.data[x][pl][i][o], S.data[y][pl][i][o]) for i in range(N) if S.data[x][pl][i] is not None and S.data[y][pl][i] is not None]
                ag[(x, y, pl, o)] = kappa([a for a, _ in u], [b for _, b in u])
    km = {(pl, o): sum(ag[(x, y, pl, o)] for x, y in combinations(RUNS, 2)) / 3 for pl in PLATFORMS for o in "dbl"}
    for pl in PLATFORMS:
        e[f"mean run-to-run kappa, {pl}"] = f"directory {km[(pl, 'd')]:.3f}, business {km[(pl, 'b')]:.3f}, link {km[(pl, 'l')]:.3f}"
    for pl, o in (("Perplexity", "d"), ("ChatGPT", "b")):
        e[f"kappa per run pair, {pl}, {o}"] = ", ".join(f"{ag[(x, y, pl, o)]:.3f}" for x, y in combinations(RUNS, 2))
    shares = [sum(c["l"] for c in S.data[r]["Perplexity"] if c) / sum(1 for c in S.data[r]["Perplexity"] if c) for r in RUNS]
    e["Perplexity: with-link share 100% in every run"] = str(all(s == 1 for s in shares) or all(s == 0 for s in shares))
    p = S.paired(RUNS, *PAIR)
    e["Perplexity vs ChatGPT, paired (planned)"] = (f"both {p['both']}, Perplexity only {p['oa']}, ChatGPT only {p['ob']}, neither {p['nei']}; "
                                                    f"gap {f1(p['gap'])} (95% {f1(p['ci'][0])} to {f1(p['ci'][1])}; design effect {p['deff']:.2f})")
    # planned family, per run (BH over the three planned comparisons) and the decision rule
    per_run = {}
    for r in RUNS:
        t = {k: S.side([r], S.idx(a), S.idx(b)) for k, _, a, b in COMPS}
        t["paired"] = S.paired([r], *PAIR)
        for k, q in zip(list(t), bh([t[k]["p"] for k in t])):
            t[k]["p_bh"] = q
        per_run[r] = t
    decision = {}
    for k in [c[0] for c in COMPS] + ["paired"]:
        tt = [per_run[r][k] for r in RUNS]
        sd = len({sign(x["gap"]) for x in tt}) == 1 and sign(tt[0]["gap"]) != 0
        lab = "supported" if sd and all(x["p_bh"] < 0.05 for x in tt) and all(abs(x["gap"]) >= 0.15 for x in tt) else ("exploratory" if sd else "not supported")
        decision[k] = lab
        name = "Perplexity vs ChatGPT, per run" if k == "paired" else f"planned {k}, per run"
        e[name] = "gaps " + " / ".join(f1(x["gap"]) for x in tt) + "; BH p " + " / ".join(pv(x["p_bh"]) for x in tt) + f"; label {lab}"
    # all 21 comparisons: planned, unplanned category gaps, per-platform category gaps, platform pairs, phrasing
    fam = []
    for k, lab, a, b in COMPS:
        t = S.side(RUNS, S.idx(a), S.idx(b))
        fam.append((lab + " (planned)", t, [per_run[r][k]["gap"] for r in RUNS], "planned", k))
    fam.append(("Perplexity vs ChatGPT, same prompts (planned)", p, [per_run[r]["paired"]["gap"] for r in RUNS], "planned", "paired"))
    prim = {frozenset([a[0], b[0]]) for _, _, a, b in COMPS}
    for a, b in combinations(CATS, 2):
        if frozenset([a, b]) not in prim:
            fam.append((f"{a} vs {b}", S.side(RUNS, S.idx([a]), S.idx([b])), [S.side([r], S.idx([a]), S.idx([b]))["gap"] for r in RUNS], "cat", None))

    def catpl(rs, a, b, pl):
        A, B = S.platform(rs, pl, S.idx(a)), S.platform(rs, pl, S.idx(b))
        return {"gap": A["share"] - B["share"], "ci": newcombe(A["share"], A["neff"], B["share"], B["neff"]), "p": ztest(A["share"], A["neff"], B["share"], B["neff"])}
    for _, lab, a, b in COMPS:
        for pl in PLATFORMS:
            fam.append((f"{lab}, {pl} only", catpl(RUNS, a, b, pl), [catpl([r], a, b, pl)["gap"] for r in RUNS], "cat_platform", None))
    for x, y in combinations(PLATFORMS, 2):
        if {x, y} != set(PAIR):
            fam.append((f"{x} vs {y}, same prompts (paired)", S.paired(RUNS, x, y), [S.paired([r], x, y)["gap"] for r in RUNS], "pair", None))
    ia = [i for i in range(N) if meta[i]["phrasing"] == "with good reviews"]; ib = [i for i in range(N) if meta[i]["phrasing"] == "best"]
    fam.append(("'with good reviews' vs 'best' phrasing (all categories)", S.side(RUNS, ia, ib, "per_side"), [S.side([r], ia, ib, "per_side")["gap"] for r in RUNS], "phrasing", None))
    for (name, t, gaps, kind, key), q in zip(fam, bh([f[1]["p"] for f in fam])):
        sd = len({sign(g) for g in gaps}) == 1 and sign(gaps[0]) != 0
        elig = decision[key] == "supported" if kind == "planned" else (q < 0.05 and sd and kind != "cat_platform")
        e["family: " + name] = (f"gap {f1(t['gap'])} (95% {f1(t['ci'][0])} to {f1(t['ci'][1])}); BH across {len(fam)} {pv(q)}; "
                                f"same direction every run {sd}; guide-eligible {elig}")
    return e


# EXPECTED: the values OpenLens computed for this study (version (i) and version (ii)), at the precision printed here.
EXPECTED = {
 "i": {
  "Perplexity: answers directory (three runs)": "534 of 576 = 92.7% (95% 88.2 to 95.6; design effect 2.94)",
  "Perplexity: answers with_link (three runs)": "576 of 576 = 100.0% (95% 99.3 to 100.0; design effect 1.00)",
  "ChatGPT: answers business_or_brand (three runs)": "65 of 576 = 11.3% (95% 7.0 to 17.7; design effect 4.26)",
  "mean run-to-run kappa, ChatGPT": "directory 0.231, business 0.497, link 0.345",
  "mean run-to-run kappa, Perplexity": "directory 0.488, business 0.396, link 1.000",
  "mean run-to-run kappa, Google AI": "directory 0.069, business 0.217, link 0.325",
  "mean run-to-run kappa, Gemini": "directory 0.269, business 0.110, link -0.007",
  "kappa per run pair, Perplexity, d": "0.422, 0.538, 0.505",
  "kappa per run pair, ChatGPT, b": "0.450, 0.502, 0.538",
  "Perplexity: with-link share 100% in every run": "True",
  "Perplexity vs ChatGPT, paired (planned)": "both 185, Perplexity only 349, ChatGPT only 5, neither 37; gap 59.7 (95% 54.4 to 65.1; design effect 1.67)",
  "Perplexity vs ChatGPT, per run": "gaps 60.4 / 55.7 / 63.0; BH p <0.001 / <0.001 / <0.001; label supported",
  "planned dietary_vs_cuisine, per run": "gaps -1.2 / -1.4 / 8.2; BH p 0.867 / 0.832 / 0.166; label not supported",
  "planned occasion_vs_everyday, per run": "gaps 14.4 / 12.8 / 17.3; BH p 0.063 / 0.075 / 0.004; label exploratory",
  "family: Dietary need vs Cuisine (planned)": "gap 1.9 (95% -8.1 to 11.8); BH across 21 0.752; same direction every run False; guide-eligible False",
  "family: Occasion vs Everyday and walk-in (planned)": "gap 15.0 (95% 4.9 to 24.6); BH across 21 0.012; same direction every run True; guide-eligible False",
  "family: Perplexity vs ChatGPT, same prompts (planned)": "gap 59.7 (95% 54.4 to 65.1); BH across 21 <0.001; same direction every run True; guide-eligible True",
  "family: Cuisine vs Occasion": "gap -6.8 (95% -16.7 to 3.3); BH across 21 0.285; same direction every run True; guide-eligible False",
  "family: Cuisine vs Everyday and walk-in": "gap 8.2 (95% -1.7 to 17.8); BH across 21 0.171; same direction every run True; guide-eligible False",
  "family: Dietary need vs Occasion": "gap -4.9 (95% -14.8 to 5.2); BH across 21 0.423; same direction every run False; guide-eligible False",
  "family: Dietary need vs Everyday and walk-in": "gap 10.0 (95% 0.1 to 19.7); BH across 21 0.092; same direction every run True; guide-eligible False",
  "family: Dietary need vs Cuisine, ChatGPT only": "gap 5.6 (95% -8.5 to 19.3); BH across 21 0.490; same direction every run False; guide-eligible False",
  "family: Dietary need vs Cuisine, Perplexity only": "gap 0.0 (95% -8.4 to 8.4); BH across 21 1.000; same direction every run False; guide-eligible False",
  "family: Dietary need vs Cuisine, Google AI only": "gap -16.8 (95% -28.7 to -4.5); BH across 21 0.018; same direction every run True; guide-eligible False",
  "family: Dietary need vs Cuisine, Gemini only": "gap 18.8 (95% 5.0 to 32.0); BH across 21 0.018; same direction every run True; guide-eligible False",
  "family: Occasion vs Everyday and walk-in, ChatGPT only": "gap 36.1 (95% 22.6 to 47.9); BH across 21 <0.001; same direction every run True; guide-eligible False",
  "family: Occasion vs Everyday and walk-in, Perplexity only": "gap 20.8 (95% 7.6 to 34.5); BH across 21 0.010; same direction every run True; guide-eligible False",
  "family: Occasion vs Everyday and walk-in, Google AI only": "gap 12.4 (95% -0.6 to 24.8); BH across 21 0.106; same direction every run False; guide-eligible False",
  "family: Occasion vs Everyday and walk-in, Gemini only": "gap -9.6 (95% -24.0 to 5.4); BH across 21 0.293; same direction every run True; guide-eligible False",
  "family: ChatGPT vs Google AI, same prompts (paired)": "gap 7.4 (95% 1.4 to 13.3); BH across 21 0.040; same direction every run True; guide-eligible True",
  "family: ChatGPT vs Gemini, same prompts (paired)": "gap 10.0 (95% 3.2 to 16.8); BH across 21 0.015; same direction every run True; guide-eligible True",
  "family: Perplexity vs Google AI, same prompts (paired)": "gap 67.5 (95% 62.3 to 72.6); BH across 21 <0.001; same direction every run True; guide-eligible True",
  "family: Perplexity vs Gemini, same prompts (paired)": "gap 71.0 (95% 65.4 to 76.6); BH across 21 <0.001; same direction every run True; guide-eligible True",
  "family: Google AI vs Gemini, same prompts (paired)": "gap 2.7 (95% -3.5 to 8.9); BH across 21 0.490; same direction every run False; guide-eligible False",
  "family: 'with good reviews' vs 'best' phrasing (all categories)": "gap 3.5 (95% -2.8 to 9.7); BH across 21 0.368; same direction every run True; guide-eligible False"
 },
 "ii": {
  "Perplexity: answers directory (three runs)": "534 of 576 = 92.7% (95% 88.2 to 95.6; design effect 2.94)",
  "Perplexity: answers with_link (three runs)": "576 of 576 = 100.0% (95% 99.3 to 100.0; design effect 1.00)",
  "ChatGPT: answers business_or_brand (three runs)": "65 of 489 = 13.3% (95% 8.2 to 20.7; design effect 4.29)",
  "mean run-to-run kappa, ChatGPT": "directory 0.202, business 0.524, link 0.086",
  "mean run-to-run kappa, Perplexity": "directory 0.488, business 0.396, link 1.000",
  "mean run-to-run kappa, Google AI": "directory 0.089, business 0.265, link 0.122",
  "mean run-to-run kappa, Gemini": "directory 0.266, business 0.096, link 0.004",
  "kappa per run pair, Perplexity, d": "0.422, 0.538, 0.505",
  "kappa per run pair, ChatGPT, b": "0.450, 0.577, 0.546",
  "Perplexity: with-link share 100% in every run": "True",
  "Perplexity vs ChatGPT, paired (planned)": "both 185, Perplexity only 269, ChatGPT only 5, neither 30; gap 54.0 (95% 48.1 to 59.9; design effect 1.66)",
  "Perplexity vs ChatGPT, per run": "gaps 60.4 / 55.7 / 39.0; BH p <0.001 / <0.001 / <0.001; label supported",
  "planned dietary_vs_cuisine, per run": "gaps -1.2 / -1.4 / 13.3; BH p 0.867 / 0.832 / 0.110; label not supported",
  "planned occasion_vs_everyday, per run": "gaps 14.4 / 12.8 / 12.9; BH p 0.063 / 0.075 / 0.110; label exploratory",
  "family: Dietary need vs Cuisine (planned)": "gap 1.8 (95% -9.0 to 12.6); BH across 21 0.780; same direction every run False; guide-eligible False",
  "family: Occasion vs Everyday and walk-in (planned)": "gap 15.1 (95% 4.0 to 25.7); BH across 21 0.018; same direction every run True; guide-eligible False",
  "family: Perplexity vs ChatGPT, same prompts (planned)": "gap 54.0 (95% 48.1 to 59.9); BH across 21 <0.001; same direction every run True; guide-eligible True",
  "family: Cuisine vs Occasion": "gap -7.8 (95% -18.4 to 3.2); BH across 21 0.236; same direction every run True; guide-eligible False",
  "family: Cuisine vs Everyday and walk-in": "gap 7.4 (95% -3.7 to 18.1); BH across 21 0.236; same direction every run True; guide-eligible False",
  "family: Dietary need vs Occasion": "gap -5.9 (95% -16.7 to 5.0); BH across 21 0.338; same direction every run False; guide-eligible False",
  "family: Dietary need vs Everyday and walk-in": "gap 9.2 (95% -1.9 to 19.9); BH across 21 0.189; same direction every run True; guide-eligible False",
  "family: Dietary need vs Cuisine, ChatGPT only": "gap 6.6 (95% -8.6 to 21.5); BH across 21 0.440; same direction every run False; guide-eligible False",
  "family: Dietary need vs Cuisine, Perplexity only": "gap 0.0 (95% -8.4 to 8.4); BH across 21 1.000; same direction every run False; guide-eligible False",
  "family: Dietary need vs Cuisine, Google AI only": "gap -18.6 (95% -31.6 to -4.6); BH across 21 0.019; same direction every run True; guide-eligible False",
  "family: Dietary need vs Cuisine, Gemini only": "gap 19.3 (95% 5.1 to 32.7); BH across 21 0.018; same direction every run True; guide-eligible False",
  "family: Occasion vs Everyday and walk-in, ChatGPT only": "gap 37.9 (95% 22.7 to 50.6); BH across 21 <0.001; same direction every run True; guide-eligible False",
  "family: Occasion vs Everyday and walk-in, Perplexity only": "gap 20.8 (95% 7.6 to 34.5); BH across 21 0.007; same direction every run True; guide-eligible False",
  "family: Occasion vs Everyday and walk-in, Google AI only": "gap 12.4 (95% -2.7 to 26.6); BH across 21 0.189; same direction every run False; guide-eligible False",
  "family: Occasion vs Everyday and walk-in, Gemini only": "gap -10.6 (95% -25.3 to 4.7); BH across 21 0.236; same direction every run True; guide-eligible False",
  "family: ChatGPT vs Google AI, same prompts (paired)": "gap 5.0 (95% -2.0 to 11.9); BH across 21 0.236; same direction every run False; guide-eligible False",
  "family: ChatGPT vs Gemini, same prompts (paired)": "gap 15.3 (95% 7.9 to 22.6); BH across 21 <0.001; same direction every run True; guide-eligible True",
  "family: Perplexity vs Google AI, same prompts (paired)": "gap 61.2 (95% 55.2 to 67.1); BH across 21 <0.001; same direction every run True; guide-eligible True",
  "family: Perplexity vs Gemini, same prompts (paired)": "gap 70.4 (95% 64.7 to 76.1); BH across 21 <0.001; same direction every run True; guide-eligible True",
  "family: Google AI vs Gemini, same prompts (paired)": "gap 11.1 (95% 4.2 to 18.0); BH across 21 0.007; same direction every run False; guide-eligible False",
  "family: 'with good reviews' vs 'best' phrasing (all categories)": "gap 5.0 (95% -1.6 to 11.6); BH across 21 0.225; same direction every run True; guide-eligible False"
 }
}

ok = total = 0
for v in ("i", "ii"):
    got = figures(v)
    print(f"\n== statistics, version ({v}): {'unread run C answers kept' if v == 'i' else 'unread run C answers left out'}")
    for k, want in EXPECTED[v].items():
        have = got.get(k); total += 1; ok += have == want
        print(f"{'MATCH' if have == want else 'DIFF '} {k}\n      computed  {have}\n      published {want}")
print(f"\n{ok} of {total} figures match the published values.")
