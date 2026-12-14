#!/usr/bin/env python3
"""Load the CSV files in this folder into an in-memory SQLite database, run every query in queries.sql, then
re-compute every figure the study's guides may use (shares with 95% intervals and design effects, run-to-run kappas,
the planned comparisons and all 23 comparisons with Benjamini-Hochberg adjustment) from the `cells` table, and print
each beside the value OpenLens published. Standard library only:  python3 run.py

Every run C answer has a verdict (none is left unread for intent), so there is one version of every figure.
The statistics follow README.md ("Statistics")."""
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
CATS = ["HVAC repair", "HVAC installation", "Plumbing repair", "Plumbing installation"]
COMPS = [("install_vs_repair", "Installation and replacement vs repair", ["HVAC installation", "Plumbing installation"], ["HVAC repair", "Plumbing repair"]),
         ("plumbing_vs_hvac", "Plumbing vs HVAC", ["Plumbing repair", "Plumbing installation"], ["HVAC repair", "HVAC installation"])]
PAIR = ("Perplexity", "ChatGPT")
meta = [dict(zip(("category", "service", "city", "phrasing", "prompt"), r))
        for r in db.execute("SELECT category, service, city, phrasing, prompt FROM prompts ORDER BY rowid")]
N = len(meta)
POS = {m["prompt"]: i for i, m in enumerate(meta)}
SERVICES = sorted({m["service"] for m in meta})
CI_ = {c: [i for i, m in enumerate(meta) if m["category"] == c] for c in CATS}


def load_cells():
    data = {r: {p: [None] * N for p in PLATFORMS} for r in RUNS}
    for run, pl, prompt, usable, d, b, l in db.execute("SELECT run, platform, prompt, usable, d, b, l FROM cells"):
        if usable == 1:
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
    return (po - pe) / (1 - pe) if pe < 1 else None  # None: 100% (or 0%) in both runs, kappa not computable


def kappa_text(ks):
    if all(k is None for k in ks):
        return "not computable: 100% in every run (fully consistent)"
    assert all(k is not None for k in ks), "kappa computable for some run pairs only"
    return f"{sum(ks) / len(ks):.3f}"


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
        neff = len(cs) / d
        return {"share": share, "n": len(cs), "deff": d, "neff": neff, "ci": wilson(share * neff, neff)}

    def platform(self, runs, pl, idx=None, o="d"):
        cs = self.cells(runs, [pl], idx, o); h = sum(y for *_, y in cs); share = h / len(cs)
        d = self.deff(cs, self.icc(runs, [pl], "service", o=o), self.icc(runs, [pl], "city", o=o)); neff = len(cs) / d
        return {"hits": h, "n": len(cs), "share": share, "deff": d, "neff": neff, "ci": wilson(share * neff, neff)}

    def side(self, runs, ia, ib, mode="per_side"):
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


f1 = lambda x: f"{round(100 * x, 4):.1f}"  # 4 decimals first, as results.json stores 6
pv = lambda p: "<0.001" if p < 0.001 else f"{p:.3f}"


def figures():
    S = Study(load_cells()); e = {}
    for pl in PLATFORMS:
        for o, lab in (("d", "directory"), ("b", "business_or_brand"), ("l", "with_link")):
            x = S.platform(RUNS, pl, o=o)
            e[f"{pl}: answers {lab} (three runs)"] = f"{x['hits']} of {x['n']} = {f1(x['share'])}% (95% {f1(x['ci'][0])} to {f1(x['ci'][1])}; design effect {x['deff']:.2f})"
    for c in CATS:
        for o, lab in (("d", "directory"), ("b", "business_or_brand")):
            x = S.pooled(RUNS, S.idx([c]), o)
            e[f"{c}: answers {lab} (three runs, equal weight)"] = f"{x['n']} answers = {f1(x['share'])}% (95% {f1(x['ci'][0])} to {f1(x['ci'][1])}; design effect {x['deff']:.2f})"
    for k, lab, a, b in COMPS:
        for side, cats in (("first", a), ("second", b)):
            x = S.pooled(RUNS, S.idx(cats))
            e[f"{lab}, {side} side ({' + '.join(cats)}): answers directory"] = f"{x['n']} answers = {f1(x['share'])}% (95% {f1(x['ci'][0])} to {f1(x['ci'][1])}; design effect {x['deff']:.2f})"
    ag = {}
    for x, y in combinations(RUNS, 2):
        for pl in PLATFORMS:
            for o in "dbl":
                u = [(S.data[x][pl][i][o], S.data[y][pl][i][o]) for i in range(N) if S.data[x][pl][i] is not None and S.data[y][pl][i] is not None]
                ag[(x, y, pl, o)] = kappa([a for a, _ in u], [b for _, b in u])
    km = {(pl, o): kappa_text([ag[(x, y, pl, o)] for x, y in combinations(RUNS, 2)]) for pl in PLATFORMS for o in "dbl"}
    for pl in PLATFORMS:
        e[f"mean run-to-run kappa, {pl}"] = f"directory {km[(pl, 'd')]}, business {km[(pl, 'b')]}, link {km[(pl, 'l')]}"
        e[f"kappa per run pair (A-B, A-C, B-C), {pl}, directory"] = ", ".join(f"{ag[(x, y, pl, 'd')]:.3f}" for x, y in combinations(RUNS, 2))
    shares = [sum(c["l"] for c in S.data[r]["Perplexity"] if c) / sum(1 for c in S.data[r]["Perplexity"] if c) for r in RUNS]
    e["Perplexity: with-link share 100% in every run"] = str(all(s == 1 for s in shares) or all(s == 0 for s in shares))
    p = S.paired(RUNS, *PAIR)
    e["Perplexity vs ChatGPT, paired (planned)"] = (f"both {p['both']}, Perplexity only {p['oa']}, ChatGPT only {p['ob']}, neither {p['nei']}; "
                                                    f"gap {f1(p['gap'])} (95% {f1(p['ci'][0])} to {f1(p['ci'][1])}; design effect {p['deff']:.2f})")
    for x, y in combinations(PLATFORMS, 2):
        if {x, y} != set(PAIR):
            q = S.paired(RUNS, x, y)
            e[f"{x} vs {y}, paired"] = (f"both {q['both']}, {x} only {q['oa']}, {y} only {q['ob']}, neither {q['nei']}; "
                                        f"gap {f1(q['gap'])} (95% {f1(q['ci'][0])} to {f1(q['ci'][1])}; design effect {q['deff']:.2f})")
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
    # all 23 comparisons: planned, category pairs, per-platform category gaps, platform pairs, phrasing
    fam = []
    for k, lab, a, b in COMPS:
        t = S.side(RUNS, S.idx(a), S.idx(b))
        fam.append((lab + " (planned)", t, [per_run[r][k]["gap"] for r in RUNS], "planned", k))
    fam.append(("Perplexity vs ChatGPT, same prompts (planned)", p, [per_run[r]["paired"]["gap"] for r in RUNS], "planned", "paired"))
    prim = {frozenset([a[0], b[0]]) for _, _, a, b in COMPS if len(a) == 1 and len(b) == 1}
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
        e["family: " + name] = (f"gap {f1(t['gap'])} (95% {f1(t['ci'][0])} to {f1(t['ci'][1])}); runs " + " / ".join(f1(g) for g in gaps)
                                + f"; BH across {len(fam)} {pv(q)}; same direction every run {sd}; guide-eligible {elig}")
    return e


# EXPECTED: the values OpenLens computed for this study (its own pipeline, final domain map), at the precision printed here.
EXPECTED = {
 "ChatGPT: answers directory (three runs)": "204 of 576 = 35.4% (95% 29.1 to 42.3; design effect 2.90)",
 "ChatGPT: answers business_or_brand (three runs)": "209 of 576 = 36.3% (95% 28.5 to 44.9; design effect 4.47)",
 "ChatGPT: answers with_link (three runs)": "326 of 576 = 56.6% (95% 49.5 to 63.5; design effect 3.04)",
 "Perplexity: answers directory (three runs)": "493 of 576 = 85.6% (95% 79.2 to 90.3; design effect 3.72)",
 "Perplexity: answers business_or_brand (three runs)": "571 of 576 = 99.1% (95% 97.5 to 99.7; design effect 1.70)",
 "Perplexity: answers with_link (three runs)": "576 of 576 = 100.0% (95% 99.3 to 100.0; design effect 1.00)",
 "Google AI: answers directory (three runs)": "212 of 550 = 38.5% (95% 32.8 to 44.6; design effect 2.11)",
 "Google AI: answers business_or_brand (three runs)": "206 of 550 = 37.5% (95% 31.9 to 43.4; design effect 2.04)",
 "Google AI: answers with_link (three runs)": "302 of 550 = 54.9% (95% 48.6 to 61.1; design effect 2.30)",
 "Gemini: answers directory (three runs)": "264 of 569 = 46.4% (95% 41.2 to 51.7; design effect 1.67)",
 "Gemini: answers business_or_brand (three runs)": "404 of 569 = 71.0% (95% 64.2 to 77.0; design effect 2.99)",
 "Gemini: answers with_link (three runs)": "477 of 569 = 83.8% (95% 80.0 to 87.1; design effect 1.38)",
 "HVAC repair: answers directory (three runs, equal weight)": "570 answers = 43.1% (95% 36.1 to 50.3; design effect 3.14)",
 "HVAC repair: answers business_or_brand (three runs, equal weight)": "570 answers = 57.7% (95% 50.7 to 64.3; design effect 2.86)",
 "HVAC installation: answers directory (three runs, equal weight)": "567 answers = 48.3% (95% 41.2 to 55.5; design effect 3.13)",
 "HVAC installation: answers business_or_brand (three runs, equal weight)": "567 answers = 61.8% (95% 54.9 to 68.3; design effect 2.85)",
 "Plumbing repair: answers directory (three runs, equal weight)": "564 answers = 53.3% (95% 46.0 to 60.4; design effect 3.11)",
 "Plumbing repair: answers business_or_brand (three runs, equal weight)": "564 answers = 62.9% (95% 56.0 to 69.3; design effect 2.84)",
 "Plumbing installation: answers directory (three runs, equal weight)": "570 answers = 61.3% (95% 54.0 to 68.0; design effect 3.14)",
 "Plumbing installation: answers business_or_brand (three runs, equal weight)": "570 answers = 61.5% (95% 54.6 to 68.0; design effect 2.86)",
 "Installation and replacement vs repair, first side (HVAC installation + Plumbing installation): answers directory": "1137 answers = 54.8% (95% 49.7 to 59.9; design effect 3.13)",
 "Installation and replacement vs repair, second side (HVAC repair + Plumbing repair): answers directory": "1134 answers = 48.2% (95% 43.1 to 53.3; design effect 3.13)",
 "Plumbing vs HVAC, first side (Plumbing repair + Plumbing installation): answers directory": "1134 answers = 57.3% (95% 52.2 to 62.3; design effect 3.13)",
 "Plumbing vs HVAC, second side (HVAC repair + HVAC installation): answers directory": "1137 answers = 45.7% (95% 40.6 to 50.8; design effect 3.13)",
 "mean run-to-run kappa, ChatGPT": "directory 0.227, business 0.370, link 0.338",
 "kappa per run pair (A-B, A-C, B-C), ChatGPT, directory": "0.212, 0.262, 0.208",
 "mean run-to-run kappa, Perplexity": "directory 0.394, business -0.008, link not computable: 100% in every run (fully consistent)",
 "kappa per run pair (A-B, A-C, B-C), Perplexity, directory": "0.405, 0.421, 0.356",
 "mean run-to-run kappa, Google AI": "directory 0.074, business 0.105, link 0.216",
 "kappa per run pair (A-B, A-C, B-C), Google AI, directory": "0.090, 0.048, 0.085",
 "mean run-to-run kappa, Gemini": "directory 0.120, business 0.194, link 0.047",
 "kappa per run pair (A-B, A-C, B-C), Gemini, directory": "0.068, 0.248, 0.043",
 "Perplexity: with-link share 100% in every run": "True",
 "Perplexity vs ChatGPT, paired (planned)": "both 185, Perplexity only 308, ChatGPT only 19, neither 64; gap 50.2 (95% 43.6 to 56.7; design effect 2.04)",
 "ChatGPT vs Google AI, paired": "both 74, ChatGPT only 120, Google AI only 138, neither 218; gap -3.3 (95% -10.4 to 3.8; design effect 1.53)",
 "ChatGPT vs Gemini, paired": "both 104, ChatGPT only 97, Gemini only 160, neither 208; gap -11.1 (95% -17.9 to -4.2; design effect 1.58)",
 "Perplexity vs Google AI, paired": "both 183, Perplexity only 289, Google AI only 29, neither 49; gap 47.3 (95% 41.3 to 53.3; design effect 1.45)",
 "Perplexity vs Gemini, paired": "both 231, Perplexity only 256, Gemini only 33, neither 49; gap 39.2 (95% 32.5 to 45.9; design effect 1.90)",
 "Google AI vs Gemini, paired": "both 97, Google AI only 111, Gemini only 154, neither 181; gap -7.9 (95% -14.6 to -1.2; design effect 1.31)",
 "planned install_vs_repair, per run": "gaps 9.1 / 3.5 / 7.3; BH p 0.039 / 0.429 / 0.094; label exploratory",
 "planned plumbing_vs_hvac, per run": "gaps 12.5 / 13.4 / 8.8; BH p 0.007 / 0.003 / 0.064; label exploratory",
 "Perplexity vs ChatGPT, per run": "gaps 50.0 / 54.2 / 46.4; BH p <0.001 / <0.001 / <0.001; label supported",
 "family: Installation and replacement vs repair (planned)": "gap 6.7 (95% -0.6 to 13.8); runs 9.1 / 3.5 / 7.3; BH across 23 0.119; same direction every run True; guide-eligible False",
 "family: Plumbing vs HVAC (planned)": "gap 11.6 (95% 4.4 to 18.7); runs 12.5 / 13.4 / 8.8; BH across 23 0.007; same direction every run True; guide-eligible False",
 "family: Perplexity vs ChatGPT, same prompts (planned)": "gap 50.2 (95% 43.6 to 56.7); runs 50.0 / 54.2 / 46.4; BH across 23 <0.001; same direction every run True; guide-eligible True",
 "family: HVAC repair vs HVAC installation": "gap -5.3 (95% -15.3 to 4.9); runs -8.8 / -1.9 / -5.1; BH across 23 0.419; same direction every run True; guide-eligible False",
 "family: HVAC repair vs Plumbing repair": "gap -10.2 (95% -20.2 to 0.0); runs -12.2 / -11.7 / -6.6; BH across 23 0.094; same direction every run True; guide-eligible False",
 "family: HVAC repair vs Plumbing installation": "gap -18.2 (95% -27.9 to -7.9); runs -21.5 / -16.9 / -16.1; BH across 23 0.002; same direction every run True; guide-eligible True",
 "family: HVAC installation vs Plumbing repair": "gap -5.0 (95% -15.1 to 5.3); runs -3.4 / -9.9 / -1.5; BH across 23 0.419; same direction every run True; guide-eligible False",
 "family: HVAC installation vs Plumbing installation": "gap -12.9 (95% -22.8 to -2.7); runs -12.6 / -15.1 / -11.0; BH across 23 0.034; same direction every run True; guide-eligible True",
 "family: Plumbing repair vs Plumbing installation": "gap -8.0 (95% -17.9 to 2.2); runs -9.2 / -5.2 / -9.5; BH across 23 0.192; same direction every run True; guide-eligible False",
 "family: Installation and replacement vs repair, ChatGPT only": "gap 16.7 (95% 5.4 to 27.4); runs 17.7 / 18.8 / 13.5; BH across 23 0.011; same direction every run True; guide-eligible False",
 "family: Installation and replacement vs repair, Perplexity only": "gap 3.1 (95% -7.4 to 13.6); runs 3.1 / 2.1 / 4.2; BH across 23 0.577; same direction every run True; guide-eligible False",
 "family: Installation and replacement vs repair, Google AI only": "gap 4.3 (95% -5.8 to 14.2); runs 4.5 / 3.8 / 4.3; BH across 23 0.449; same direction every run True; guide-eligible False",
 "family: Installation and replacement vs repair, Gemini only": "gap 2.6 (95% -7.9 to 13.0); runs 11.1 / -10.6 / 7.3; BH across 23 0.630; same direction every run False; guide-eligible False",
 "family: Plumbing vs HVAC, ChatGPT only": "gap 11.1 (95% -0.1 to 22.0); runs 11.5 / 6.2 / 15.6; BH across 23 0.094; same direction every run True; guide-eligible False",
 "family: Plumbing vs HVAC, Perplexity only": "gap 19.1 (95% 9.0 to 29.3); runs 17.7 / 16.7 / 22.9; BH across 23 0.002; same direction every run True; guide-eligible False",
 "family: Plumbing vs HVAC, Google AI only": "gap 11.2 (95% 1.1 to 21.0); runs 13.8 / 17.2 / 2.1; BH across 23 0.063; same direction every run True; guide-eligible False",
 "family: Plumbing vs HVAC, Gemini only": "gap 5.1 (95% -5.4 to 15.5); runs 6.9 / 13.7 / -5.2; BH across 23 0.419; same direction every run False; guide-eligible False",
 "family: ChatGPT vs Google AI, same prompts (paired)": "gap -3.3 (95% -10.4 to 3.8); runs -3.8 / -5.2 / -0.6; BH across 23 0.449; same direction every run True; guide-eligible False",
 "family: ChatGPT vs Gemini, same prompts (paired)": "gap -11.1 (95% -17.9 to -4.2); runs -16.4 / -11.7 / -5.2; BH across 23 0.007; same direction every run True; guide-eligible True",
 "family: Perplexity vs Google AI, same prompts (paired)": "gap 47.3 (95% 41.3 to 53.3); runs 46.4 / 48.7 / 46.6; BH across 23 <0.001; same direction every run True; guide-eligible True",
 "family: Perplexity vs Gemini, same prompts (paired)": "gap 39.2 (95% 32.5 to 45.9); runs 33.3 / 43.1 / 41.1; BH across 23 <0.001; same direction every run True; guide-eligible True",
 "family: Google AI vs Gemini, same prompts (paired)": "gap -7.9 (95% -14.6 to -1.2); runs -14.4 / -5.3 / -4.0; BH across 23 0.056; same direction every run True; guide-eligible False",
 "family: 'with good reviews' vs 'best' phrasing (all categories)": "gap 3.4 (95% -2.5 to 9.2); runs 2.7 / 3.3 / 4.1; BH across 23 0.376; same direction every run True; guide-eligible False"
}


ok = total = 0
got = figures()
print("\n== statistics")
for k, want in EXPECTED.items():
    have = got.get(k); total += 1; ok += have == want
    print(f"{'MATCH' if have == want else 'DIFF '} {k}\n      computed  {have}\n      published {want}")
print(f"\n{ok} of {total} figures match the published values.")
