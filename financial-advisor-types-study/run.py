#!/usr/bin/env python3
"""Re-run the financial advisor types study from the CSV files in this folder. Standard library only:  python3 run.py

1. Loads the CSV files into an in-memory SQLite database and runs every query in queries.sql (counts and shares).
2. Re-computes every figure the guides may print, and every comparison the guide test corrects over, from the `cells`
   table that queries.sql builds: gaps, 95% intervals (allowing for clustering by service and city), p-values,
   Benjamini-Hochberg corrections and run-to-run agreement (Cohen's kappa). Each figure is printed beside the value
   OpenLens published, and the script ends with the number that match.
The statistics are described in README.md ("How the intervals and tests work")."""
import csv, json, math, re, sqlite3, pathlib, sys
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
load("links", "links.csv", ["platform", "run", "prompt", "url", "domain"])
load("domain_map", "domain-map.csv", ["domain", "url_contains", "category", "note"])
load("domain_types", "domain-types.csv", ["domain", "category", "note"])

blocks = re.split(r"^-- name: ", (here / "queries.sql").read_text(encoding="utf-8"), flags=re.M)[1:]
for b in blocks:
    title, _, sql = b.partition("\n")
    if title == "setup":
        db.executescript(sql)
        continue
    print(f"\n== {title}")
    cur = db.execute(sql.strip().rstrip(";"))
    print(" | ".join(d[0] for d in cur.description))
    for row in cur:
        print(" | ".join(str(v) for v in row))

# ------------------------------------------------------------------------------------------------ statistics
Z95 = NormalDist().inv_cdf(0.975)
PLATFORMS = ["ChatGPT", "Perplexity", "Google AI", "Gemini"]
RUNS = ["A", "B", "C"]
CATS = ["Financial planning", "Wealth management", "Tax and accounting", "Advisor for a client group"]
PRIMARY = [("Tax and accounting", "Financial planning"), ("Wealth management", "Financial planning")]
PAIRED = ("ChatGPT", "Perplexity")


def deff1(m, icc):
    return 1.0 if (not m or m <= 1 or not icc) else 1 + (m - 1) * icc


def wilson(count, n):
    p = count / n; den = 1 + Z95 * Z95 / n
    c = (p + Z95 * Z95 / (2 * n)) / den; h = Z95 * math.sqrt(p * (1 - p) / n + Z95 * Z95 / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def newcombe(p1, n1, p2, n2):
    l1, u1 = wilson(p1 * n1, n1); l2, u2 = wilson(p2 * n2, n2); g = p1 - p2
    return g - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), g + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def ztest_p(p1, n1, p2, n2):
    pbar = (p1 * n1 + p2 * n2) / (n1 + n2); se = math.sqrt(pbar * (1 - pbar) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se if se > 0 else 0.0
    return math.erfc(abs(z) / math.sqrt(2))


def binom_two_sided(k, n):
    if n == 0:
        return 1.0
    k = min(k, n - k)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def bh(ps):
    m = len(ps); order = sorted(range(m), key=lambda j: ps[j]); adj = [0.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        j = order[rank - 1]; prev = min(prev, ps[j] * m / rank); adj[j] = prev
    return adj


def icc_anova(groups):
    groups = [g for g in groups if g]; k = len(groups); N = sum(len(g) for g in groups)
    if k < 2 or N <= k:
        return 0.0
    grand = sum(sum(g) for g in groups) / N
    ssb = sum(len(g) * (sum(g) / len(g) - grand) ** 2 for g in groups)
    ssw = sum(sum((x - sum(g) / len(g)) ** 2 for x in g) for g in groups)
    msb, msw = ssb / (k - 1), ssw / (N - k); n0 = (N - sum(len(g) ** 2 for g in groups) / N) / (k - 1)
    den = msb + (n0 - 1) * msw
    return max(0.0, (msb - msw) / den) if den > 0 else 0.0


def kappa(pairs):
    n = len(pairs); po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n; pb = sum(b for _, b in pairs) / n; pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def sign(g):
    return (g > 0) - (g < 0)


PROMPTS = [r[0] for r in db.execute("SELECT prompt FROM prompts ORDER BY rowid")]
META = {r[0]: {"cat": r[1], "service": r[2], "city": r[3], "phr": r[4]}
        for r in db.execute("SELECT prompt, category, service, city, phrasing FROM prompts")}
SERVICES = sorted({m["service"] for m in META.values()})


class Study:
    """cells[run][platform][prompt] = {'d','b','l'} for a usable answer, else None"""

    def __init__(self, version, kept):
        self.cells = {r: {pl: {} for pl in PLATFORMS} for r in RUNS}
        for run, pl, pr, oc, us, d, b, l in db.execute("SELECT run, platform, prompt, outcome, usable, d, b, l FROM cells"):
            ok = us == 1 and not (version == "ii" and oc == "answer_not_read_for_intent")
            self.cells[run][pl][pr] = {"d": d, "b": b, "l": l} if ok else None
        self.kept = kept; self._icc = {}

    def rows(self, runs, plats, idx=None, o="d"):
        idx = PROMPTS if idx is None else idx
        return [(r, pl, p, self.cells[r][pl][p][o]) for r in runs for pl in plats for p in idx if self.cells[r][pl][p]]

    def icc(self, runs, plats, by, o):
        key = (tuple(runs), tuple(plats), by, o)
        if key not in self._icc:
            cs = self.rows(runs, plats, None, o); mean = {}
            for r, pl, p, y in cs:
                mean.setdefault((pl, META[p]["cat"]), []).append(y)
            mean = {k: sum(v) / len(v) for k, v in mean.items()}; g = {}
            for r, pl, p, y in cs:
                g.setdefault(META[p][by], []).append(y - mean[(pl, META[p]["cat"])])
            self._icc[key] = max(0.0, icc_anova(list(g.values()))) if g else 0.0
        return self._icc[key]

    def deff(self, cs, icc_s, icc_c):
        ns = len({META[p]["service"] for _, _, p, _ in cs}); nc = len({META[p]["city"] for _, _, p, _ in cs})
        return max(deff1(len(cs) / ns, icc_s), deff1(len(cs) / nc, icc_c))

    def pooled(self, runs, idx, o="d"):
        cs = self.rows(runs, self.kept, idx, o); per = {}
        for r, pl, p, y in cs:
            per.setdefault(pl, []).append(y)
        share = sum(sum(v) / len(v) for v in per.values()) / len(per)
        d = self.deff(cs, self.icc(runs, self.kept, "service", o), self.icc(runs, self.kept, "city", o))
        return share, len(cs) / d

    def platform(self, runs, pl, idx=None, o="d"):
        cs = self.rows(runs, [pl], idx, o); h = sum(y for *_, y in cs); share = h / len(cs)
        d = self.deff(cs, self.icc(runs, [pl], "service", o), self.icc(runs, [pl], "city", o))
        return {"share": share, "hits": h, "n": len(cs), "deff": d, "neff": len(cs) / d, "ci": wilson(share * len(cs) / d, len(cs) / d)}

    def side(self, runs, ia, ib):
        (pa, na), (pb, nb) = self.pooled(runs, ia), self.pooled(runs, ib)
        return {"gap": pa - pb, "ci": newcombe(pa, na, pb, nb), "p": ztest_p(pa, na, pb, nb)}

    def paired(self, runs, a, b, o="d"):
        both = oa = ob = nei = 0
        for r in runs:
            for p in PROMPTS:
                x, y = self.cells[r][a][p], self.cells[r][b][p]
                if x and y:
                    u, v = x[o], y[o]; both += u and v; nei += (not u) and (not v); oa += u and not v; ob += v and not u
        n = both + oa + ob + nei; m = n / len(SERVICES)
        icc = (self.icc(runs, [a], "service", o) + self.icc(runs, [b], "service", o)) / 2; d = deff1(m, icc)
        diff = (oa - ob) / n; se = math.sqrt(max(0.0, (oa + ob) - (oa - ob) ** 2 / n)) / n * math.sqrt(d)
        bd, cd = (round(oa / d), round(ob / d)) if d > 1 else (oa, ob)
        return {"gap": diff, "ci": (diff - Z95 * se, diff + Z95 * se), "p": binom_two_sided(min(bd, cd), bd + cd) if bd + cd else 1.0,
                "both": both, "only_a": oa, "only_b": ob, "neither": nei, "n": n, "deff": d}

    def cat_platform(self, runs, ca, cb, pl):
        A, B = self.platform(runs, pl, self.idx(ca)), self.platform(runs, pl, self.idx(cb))
        return {"gap": A["share"] - B["share"], "ci": newcombe(A["share"], A["neff"], B["share"], B["neff"]),
                "p": ztest_p(A["share"], A["neff"], B["share"], B["neff"])}

    @staticmethod
    def idx(cat):
        return [p for p in PROMPTS if META[p]["cat"] == cat]

    def family(self):
        """Every comparison the study ran (planned first), each pooled over the three runs and per run."""
        defs = [("planned", f"{a} vs {b} (planned)", a, b, None) for a, b in PRIMARY]
        if set(PAIRED) <= set(self.kept):  # the plan drops the paired comparison when one of its assistants is left out
            defs.append(("planned_pair", f"{PAIRED[0]} vs {PAIRED[1]}, same prompts (planned)", PAIRED[0], PAIRED[1], None))
        for a, b in combinations(CATS, 2):
            if (a, b) not in PRIMARY and (b, a) not in PRIMARY:
                defs.append(("cat", f"{a} vs {b}", a, b, None))
        for a, b in PRIMARY:
            for pl in self.kept:
                defs.append(("cat_platform", f"{a} vs {b}, {pl} only", a, b, pl))
        for x, y in combinations(self.kept, 2):
            if {x, y} != set(PAIRED):
                defs.append(("pair", f"{x} vs {y}, same prompts (paired)", x, y, None))
        defs.append(("phrasing", "'with good reviews' vs 'best' phrasing (all categories)", "with good reviews", "best", None))

        def one(runs, kind, a, b, pl):
            if kind in ("planned", "cat"):
                return self.side(runs, self.idx(a), self.idx(b))
            if kind in ("planned_pair", "pair"):
                return self.paired(runs, a, b)
            if kind == "cat_platform":
                return self.cat_platform(runs, a, b, pl)
            return self.side(runs, [p for p in PROMPTS if META[p]["phr"] == a], [p for p in PROMPTS if META[p]["phr"] == b])

        fam = []
        for kind, name, a, b, pl in defs:
            f = one(RUNS, kind, a, b, pl); f.update(name=name, kind=kind, run=[one([r], kind, a, b, pl) for r in RUNS]); fam.append(f)
        for f, q in zip(fam, bh([f["p"] for f in fam])):
            f["p_bh_all"] = q; g = [x["gap"] for x in f["run"]]
            f["same_dir"] = len({sign(x) for x in g}) == 1 and sign(g[0]) != 0
        # planned comparisons: the plan's decision rule, Benjamini-Hochberg within each run's planned family
        planned = [f for f in fam if f["kind"] in ("planned", "planned_pair")]
        for i in range(len(RUNS)):
            for f, q in zip(planned, bh([f["run"][i]["p"] for f in planned])):
                f["run"][i]["p_bh_run"] = q
        for f in fam:
            if f in planned:
                sd, sig = f["same_dir"], all(x["p_bh_run"] < 0.05 for x in f["run"]); big = all(abs(x["gap"]) >= 0.15 for x in f["run"])
                f["label"] = "supported" if sd and sig and big else ("exploratory" if sd else "not supported")
                f["eligible"] = "yes (a)" if f["label"] == "supported" else "no"
            else:
                f["label"] = "exploratory"
                f["eligible"] = "yes (b)" if (f["p_bh_all"] < 0.05 and f["same_dir"] and f["kind"] != "cat_platform") else "no"
        return fam

    def kappas(self, o):
        out = {}
        for pl in self.kept:
            ks = []
            for x, y in combinations(RUNS, 2):
                pairs = [(self.cells[x][pl][p][o], self.cells[y][pl][p][o]) for p in PROMPTS if self.cells[x][pl][p] and self.cells[y][pl][p]]
                ks.append(kappa(pairs))
            out[pl] = (sum(ks) / len(ks), ks)
        return out

    def constant(self, pl, o):
        sh = []
        for r in RUNS:
            us = [c[o] for c in self.cells[r][pl].values() if c]
            sh.append(sum(us) / len(us))
        return all(x == 1 for x in sh) or all(x == 0 for x in sh)


# ------------------------------------------------------------------------------------------------ compare
checks = []


def check(label, got, want, fmt):
    ok = fmt(got) == fmt(want)
    checks.append(ok)
    print(f"  {'OK  ' if ok else 'DIFF'} {label}: {fmt(got)}   (published {fmt(want)})")


pts = lambda x: f"{100 * x:+.1f}"
pct = lambda x: f"{100 * x:.1f}%"
rng = lambda t: f"{100 * t[0]:+.1f} to {100 * t[1]:+.1f}"
rngp = lambda t: f"{100 * t[0]:.1f}% to {100 * t[1]:.1f}%"
p4 = lambda x: f"{x:.4f}"
k2 = lambda x: f"{x:.2f}"
k3 = lambda x: f"{x:.3f}"
same = lambda x: str(x)


def report(version, kept, exp, title):
    print(f"\n######## {title}: {', '.join(kept)}")
    S = Study(version, kept)
    fam = S.family()
    assert len(fam) == len(exp["family"]), (len(fam), len(exp["family"]))
    print(f"\n== Guide figure test: all {len(fam)} comparisons, gaps in percentage points (answers linking a directory)")
    for f, e in zip(fam, exp["family"]):
        assert f["name"] == e["name"], (f["name"], e["name"])
        print(f"\n{f['name']}")
        check("gap, three runs", f["gap"], e["gap"], pts)
        check("95% interval", f["ci"], e["ci"], rng)
        check("p, Benjamini-Hochberg across all comparisons", f["p_bh_all"], e["p_bh_all"], p4)
        check("gap per run (A / B / C)", [x["gap"] for x in f["run"]], e["run_gaps"], lambda v: " / ".join(pts(x) for x in v))
        if "p_bh_run" in f["run"][0]:
            check("p per run, Benjamini-Hochberg within the run's planned family", [x["p_bh_run"] for x in f["run"]], e["p_bh_run"], lambda v: " / ".join(p4(x) for x in v))
            check("label (plan's decision rule)", f["label"], e["label"], same)
        if "both" in f:
            check("pairs: both / first only / second only / neither", (f["both"], f["only_a"], f["only_b"], f["neither"]), e["pairs"], same)
        check("guide-eligible", f["eligible"], e["eligible"], same)
    print("\n== Single shares (test (c)), three runs")
    for pl, o, what in exp["shares_spec"]:
        f = S.platform(RUNS, pl, None, o); e = exp["shares"][f"{pl}/{o}"]
        print(f"\n{pl}: answers {what}")
        check("answers", f"{f['hits']} of {f['n']}", e["count"], same)
        check("share", f["share"], e["share"], pct)
        check("95% interval", f["ci"], e["ci"], rngp)
        check("design effect", f["deff"], e["deff"], k2)
        if "run_shares" in e:
            check("share per run (A / B / C)", [S.platform([r], pl, None, o)["share"] for r in RUNS], e["run_shares"], lambda v: " / ".join(pct(x) for x in v))
        check("100% or 0% in every run", S.constant(pl, o), e["constant"], same)
    print("\n== Run-to-run agreement (Cohen's kappa, mean of the three run pairs; run pairs A-B / A-C / B-C)")
    for o, what in (("d", "directory"), ("b", "business or brand site"), ("l", "any link")):
        ks = S.kappas(o)
        for pl in kept:
            check(f"{pl}, {what}", ks[pl][0], exp["kappa"][pl][o]["mean"], k3)
            check(f"{pl}, {what}, run pairs", ks[pl][1], exp["kappa"][pl][o]["pairs"], lambda v: " / ".join(k3(x) for x in v))



    print("\n== Answers linking a decision rule label per planned comparison")
    for k, lab in exp["decision"].items():
        name = {"tax_vs_planning": "Tax and accounting vs Financial planning", "wealth_vs_planning": "Wealth management vs Financial planning",
                "paired": f"{PAIRED[0]} vs {PAIRED[1]}, same prompts"}[k]
        got = next((f["label"] for f in fam if f["name"].startswith(name) and f["kind"] in ("planned", "planned_pair")),
                   "not supported (dropped: a platform of the pair was left out)")
        check(f"{name}: label", got, lab, same)
    return S


def regdomain(h):
    """The registrable domain as the study's lookups use it: the last two labels of the host."""
    return ".".join(h.split(".")[-2:])


def extras(exp):
    print("\n######## Coverage and most-linked directories (version (i))")
    print("\n== Usable answers per assistant and run (of 400 asked)")
    cov = {(pl, r): n for pl, r, n in db.execute("SELECT platform, run, sum(usable) FROM answers GROUP BY platform, run")}
    for pl, per in exp["coverage"].items():
        check(f"{pl}, runs A / B / C", [cov[(pl, r)] for r in RUNS], [per[r] for r in RUNS], lambda v: " / ".join(str(x) for x in v))
    n = db.execute("SELECT count(*) FROM answers WHERE platform = 'Google AI' AND outcome = 'no_ai_overview'").fetchone()[0]
    check("Google AI: prompts with no AI Overview, three runs (of 1,200)", n, exp["no_overview"], same)
    print("\n== Answers linking each directory (three runs; a link's directory is its domain when that domain is a domain-map row, else its registrable domain)")
    exact = {r[0] for r in db.execute("SELECT domain FROM domain_map WHERE url_contains = ''")}
    per = {}
    for pl, run, pr, dom in db.execute("SELECT platform, run, prompt, domain FROM counted WHERE category = 'directory_or_listing'"):
        key = dom if dom in exact else regdomain(dom)
        per.setdefault((pl, key), set()).add((run, pr))
    for pl, lst in exp["top"].items():
        base = db.execute("SELECT count(*) FROM answers WHERE usable = 1 AND platform = ?", (pl,)).fetchone()[0]
        for dom, a in lst:
            got = len(per.get((pl, dom), ()))
            check(f"{pl}: answers linking {dom}", f"{got} of {base} ({100 * got / base:.1f}%)", f"{a} of {base} ({100 * a / base:.1f}%)", same)


PUBLISHED = json.loads(r"""
{"i":{"kept":["ChatGPT","Perplexity","Google AI","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.1174798182836242,"ci":[-0.19521799778538174,-0.037672381064457985],"p_bh_all":0.010276331677703832,"run_gaps":[-0.14801020408163268,-0.09881313131313141,-0.10566665497814243],"eligible":"no","p_bh_run":[0.0010165777173558827,0.06267126594833644,0.046343538562080316],"label":"exploratory"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.09007752846878236,"ci":[-0.1677063539636756,-0.01091102884655891],"p_bh_all":0.049129551124472585,"run_gaps":[-0.11430390787211475,-0.06652146464646469,-0.08998330428539325],"eligible":"no","p_bh_run":[0.0080834722868436,0.16619872215893364,0.0655847157554075],"label":"exploratory"},{"name":"ChatGPT vs Perplexity, same prompts (planned)","gap":-0.1960950764006791,"ci":[-0.2580097036270486,-0.1341804491743096],"p_bh_all":1.8197053974508088e-08,"run_gaps":[-0.16709511568123395,-0.21717171717171718,-0.2035623409669211],"eligible":"yes (a)","p_bh_run":[2.8126905923151052e-05,4.940164710693754e-08,4.337394537519168e-06],"label":"supported","pairs":"(597, 122, 353, 106)"},{"name":"Financial planning vs Advisor for a client group","gap":0.03736301687910648,"ci":[-0.04002359312543255,0.11414498847131865],"p_bh_all":0.46896925588935007,"run_gaps":[0.060508264163663505,0.020000000000000018,0.031596360193561934],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":0.02740228981484183,"ci":[-0.054093678615248955,0.10837568360461454],"p_bh_all":0.6317065322417685,"run_gaps":[0.03370629620951793,0.03229166666666672,0.015683350692749176],"eligible":"no"},{"name":"Wealth management vs Advisor for a client group","gap":-0.05271451158967588,"ci":[-0.13184132905924065,0.027341325868771832],"p_bh_all":0.2962032751646144,"run_gaps":[-0.053795643708451246,-0.04652146464646467,-0.058386944091831317],"eligible":"no"},{"name":"Tax and accounting vs Advisor for a client group","gap":-0.08011680140451771,"ci":[-0.15935090547210162,0.0005729097377899506],"p_bh_all":0.09052256864282793,"run_gaps":[-0.08750193991796917,-0.07881313131313139,-0.07407029478458049],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, ChatGPT only","gap":-0.32999999999999996,"ci":[-0.45372232888098596,-0.1878570062538073],"p_bh_all":3.3674585643662034e-05,"run_gaps":[-0.37,-0.27999999999999997,-0.34],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.02076062639821019,"ci":[-0.11406488022621629,0.07188777277160155],"p_bh_all":0.7555667075718566,"run_gaps":[-0.040000000000000036,-0.020000000000000018,-0.002448979591836764],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Google AI only","gap":0.007508019930380194,"ci":[-0.10612140257271523,0.12088573025566654],"p_bh_all":0.943069369579805,"run_gaps":[-0.06204081632653058,0.054747474747474656,0.0297823596792669],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.1266666666666666,"ci":[-0.22413121534801148,-0.02564439536623994],"p_bh_all":0.03263884709462947,"run_gaps":[-0.12,-0.15000000000000002,-0.10999999999999999],"eligible":"no"},{"name":"Wealth management vs Financial planning, ChatGPT only","gap":0.0625,"ci":[-0.07019953848401062,0.1916257160672113],"p_bh_all":0.46896925588935007,"run_gaps":[-0.03125,0.11916666666666664,0.09958333333333336],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.23431171786120586,"ci":[-0.3460263006433745,-0.11666986205159431],"p_bh_all":0.00048355053151188964,"run_gaps":[-0.21927835051546396,-0.2400000000000001,-0.24458333333333337],"eligible":"no"},{"name":"Wealth management vs Financial planning, Google AI only","gap":-0.010204081632652962,"ci":[-0.12391520167726246,0.10388134055072562],"p_bh_all":0.943069369579805,"run_gaps":[-0.06668728097299526,0.04474747474747465,-0.009983722192078104],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.17829431438127086,"ci":[-0.27539604881532304,-0.07605148939490687],"p_bh_all":0.0022309646478481967,"run_gaps":[-0.14,-0.18999999999999995,-0.20494949494949488],"eligible":"no"},{"name":"ChatGPT vs Google AI, same prompts (paired)","gap":0.06569965870307168,"ci":[0.0007321391070113509,0.130667178299132],"p_bh_all":0.09968153312198329,"run_gaps":[0.07435897435897436,0.0583756345177665,0.06443298969072164],"eligible":"no","pairs":"(383, 331, 254, 204)"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.0,"ci":[-0.05988972313417706,0.05988972313417706],"p_bh_all":1.0,"run_gaps":[0.07828282828282829,-0.020202020202020204,-0.05808080808080808],"eligible":"no","pairs":"(454, 270, 270, 194)"},{"name":"Perplexity vs Google AI, same prompts (paired)","gap":0.2639245929734362,"ci":[0.20624822445953353,0.32160096148733885],"p_bh_all":7.103980236299079e-16,"run_gaps":[0.2421875,0.27386934673366836,0.2753246753246753],"eligible":"yes (b)","pairs":"(523, 417, 109, 118)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.20101351351351351,"ci":[0.14718397862609667,0.25484304840093036],"p_bh_all":2.8952127998895166e-11,"run_gaps":[0.25384615384615383,0.1975,0.15228426395939088],"eligible":"yes (b)","pairs":"(601, 355, 117, 111)"},{"name":"Google AI vs Gemini, same prompts (paired)","gap":-0.06435224386113463,"ci":[-0.1179053089044757,-0.010799178817793555],"p_bh_all":0.043163019738641145,"run_gaps":[0.007614213197969543,-0.08040201005025126,-0.12082262210796915],"eligible":"no","pairs":"(400, 242, 318, 221)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.06850200885184732,"ci":[0.024405150580051313,0.11222713422790753],"p_bh_all":0.006991408383460525,"run_gaps":[0.06460341246055534,0.0649175803258717,0.07621882281243286],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","d","linking a directory"],["ChatGPT","b","linking a business or brand site"],["ChatGPT","l","with at least one link"],["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Google AI","d","linking a directory"],["Google AI","b","linking a business or brand site"],["Google AI","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"ChatGPT/d":{"count":"724 of 1188","share":0.6094276094276094,"ci":[0.5588475592662195,0.6577598999193531],"deff":3.2091995685643537,"constant":false,"run_shares":[0.6388888888888888,0.6060606060606061,0.5833333333333334]},"ChatGPT/b":{"count":"610 of 1188","share":0.5134680134680135,"ci":[0.4577916220739139,0.5688121651364065],"deff":3.8621430241300296,"constant":false},"ChatGPT/l":{"count":"977 of 1188","share":0.8223905723905723,"ci":[0.7860066220892218,0.8537395070138895],"deff":2.433959900845744,"constant":false},"Perplexity/d":{"count":"956 of 1184","share":0.8074324324324325,"ci":[0.7635106191766257,0.8448544742736983],"deff":3.2929816951338933,"constant":false,"run_shares":[0.8076923076923077,0.825,0.7893401015228426]},"Perplexity/b":{"count":"965 of 1184","share":0.8150337837837838,"ci":[0.7700739715936745,0.852881697681903],"deff":3.5187135623840744,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.9983108108108109,"ci":[0.9938619233541609,0.99953664110706],"deff":1.0,"constant":false},"Google AI/d":{"count":"642 of 1181","share":0.5436071126164268,"ci":[0.48858455991752825,0.5975856068251659],"deff":3.7249599838162935,"constant":false,"run_shares":[0.5634517766497462,0.550251256281407,0.5167095115681234]},"Google AI/b":{"count":"587 of 1181","share":0.4970364098221846,"ci":[0.4579755214490891,0.5361335066522471],"deff":1.889630030113274,"constant":false},"Google AI/l":{"count":"919 of 1181","share":0.7781541066892464,"ci":[0.7305144507416248,0.8194534556478903],"deff":3.5442688279930414,"constant":false},"Gemini/d":{"count":"730 of 1199","share":0.6088407005838199,"ci":[0.5723002463402396,0.6442001717077861],"deff":1.702581663637565,"constant":false,"run_shares":[0.56,0.6275,0.6390977443609023]},"Gemini/b":{"count":"867 of 1199","share":0.7231025854879066,"ci":[0.6630723887174653,0.7760496199827268],"deff":5.034600194872835,"constant":false},"Gemini/l":{"count":"1100 of 1199","share":0.9174311926605505,"ci":[0.8949359942239304,0.9354573168643355],"deff":1.679796713871799,"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.328589544820266,"pairs":[0.31842576028622543,0.29037952338923223,0.37696335078534027]},"b":{"mean":0.42080675046465227,"pairs":[0.4299327354260089,0.4430379746835442,0.3894495412844036]},"l":{"mean":0.33831567258334366,"pairs":[0.32209871053801725,0.36721281958948526,0.3256354876225285]}},"Perplexity":{"d":{"mean":0.4358166447169957,"pairs":[0.4608294930875575,0.4485942611072005,0.398026179956229]},"b":{"mean":0.4302863036591602,"pairs":[0.34608847443612456,0.42162866449511427,0.5231417720462418]},"l":{"mean":-0.0008568980291280606,"pairs":[-0.0025706940873841816,0.0,0.0]}},"Google AI":{"d":{"mean":0.16449029054369657,"pairs":[0.1517838294279079,0.18692561598619425,0.15476142621698757]},"b":{"mean":0.1363369683071178,"pairs":[0.13301415487094093,0.10681213774292538,0.16918461230748716]},"l":{"mean":0.28758209550743286,"pairs":[0.2642061171263733,0.2535841775205019,0.3449559918754233]}},"Gemini":{"d":{"mean":0.16804793663830764,"pairs":[0.1799050959356304,0.17082294264339162,0.15341577133590092]},"b":{"mean":0.1962180460371977,"pairs":[0.16974169741697406,0.1964701964701966,0.22244224422442238]},"l":{"mean":0.04087007865015768,"pairs":[0.024081115335867796,0.03496042216358882,0.06356869845101643]}}},"decision":{"tax_vs_planning":"exploratory","wealth_vs_planning":"exploratory","paired":"supported"},"coverage":{"ChatGPT":{"A":396,"B":396,"C":396},"Perplexity":{"A":390,"B":400,"C":394},"Google AI":{"A":394,"B":398,"C":389},"Gemini":{"A":400,"B":400,"C":399}},"no_overview":6,"top":{"Perplexity":[["wealthtender.com",341],["thumbtack.com",110],["feeonlynetwork.com",91],["napfa.org",82],["advisor.guide",81],["yelp.com",73]],"ChatGPT":[["adviserinfo.sec.gov",303],["wellspent.co",199],["google.com",112],["napfa.org",106],["feeonlynetwork.com",58],["yelp.com",43]]}},"ii":{"kept":["ChatGPT","Perplexity","Google AI","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.12315919240036388,"ci":[-0.20034556701174064,-0.0438661783403496],"p_bh_all":0.006140885974888092,"run_gaps":[-0.14801020408163268,-0.09881313131313141,-0.12208381421688985],"eligible":"no","p_bh_run":[0.0010165777173558827,0.06267126594833644,0.011253143576104307],"label":"exploratory"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.1041312412316513,"ci":[-0.18117065136345792,-0.025368829930713765],"p_bh_all":0.020056484765931717,"run_gaps":[-0.11430390787211475,-0.06652146464646469,-0.1455639962871499],"eligible":"no","p_bh_run":[0.0080834722868436,0.16619872215893364,0.005393090497983038],"label":"exploratory"},{"name":"ChatGPT vs Perplexity, same prompts (planned)","gap":-0.16176470588235295,"ci":[-0.22324375159139898,-0.10028566017330692],"p_bh_all":5.975603046779742e-06,"run_gaps":[-0.16709511568123395,-0.21717171717171718,-0.08250825082508251],"eligible":"no","p_bh_run":[2.8126905923151052e-05,4.940164710693754e-08,0.06394991646706695],"label":"exploratory","pairs":"(577, 120, 296, 95)"},{"name":"Financial planning vs Advisor for a client group","gap":0.05091196320308278,"ci":[-0.025670244233364184,0.12668163875870075],"p_bh_all":0.31351200842176663,"run_gaps":[0.060508264163663505,0.020000000000000018,0.08837917134279105],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":0.019027951168712587,"ci":[-0.06291200923371906,0.10059361905759567],"p_bh_all":0.7587468023760495,"run_gaps":[0.03370629620951793,0.03229166666666672,-0.023480182070260036],"eligible":"no"},{"name":"Wealth management vs Advisor for a client group","gap":-0.05321927802856852,"ci":[-0.13253894474414063,0.027007061077210195],"p_bh_all":0.31351200842176663,"run_gaps":[-0.053795643708451246,-0.04652146464646467,-0.057184824944358836],"eligible":"no"},{"name":"Tax and accounting vs Advisor for a client group","gap":-0.0722472291972811,"ci":[-0.1517096432057953,0.00850009355151947],"p_bh_all":0.15200370617183429,"run_gaps":[-0.08750193991796917,-0.07881313131313139,-0.0337046428740988],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, ChatGPT only","gap":-0.3394979647218453,"ci":[-0.4622793909563036,-0.19790646070341414],"p_bh_all":1.720867484865046e-05,"run_gaps":[-0.37,-0.27999999999999997,-0.37215686274509807],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.02076062639821019,"ci":[-0.11406488022621629,0.07188777277160155],"p_bh_all":0.7587468023760495,"run_gaps":[-0.040000000000000036,-0.020000000000000018,-0.002448979591836764],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Google AI only","gap":0.006992369197093673,"ci":[-0.10675433771377456,0.12056075448777097],"p_bh_all":0.9503976077540071,"run_gaps":[-0.06204081632653058,0.054747474747474656,0.03746654772524527],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.13937054767849366,"ci":[-0.23911405206773564,-0.03544592773184055],"p_bh_all":0.02001523327478582,"run_gaps":[-0.12,-0.15000000000000002,-0.15119596225587006],"eligible":"no"},{"name":"Wealth management vs Financial planning, ChatGPT only","gap":0.023946441155743514,"ci":[-0.10473918761781936,0.15072704150475116],"p_bh_all":0.7917003760797205,"run_gaps":[-0.03125,0.11916666666666664,-0.025454545454545507],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.23431171786120586,"ci":[-0.3460263006433745,-0.11666986205159431],"p_bh_all":0.00048355053151188964,"run_gaps":[-0.21927835051546396,-0.2400000000000001,-0.24458333333333337],"eligible":"no"},{"name":"Wealth management vs Financial planning, Google AI only","gap":-0.030925046582917615,"ci":[-0.1449050242003155,0.08429939154862878],"p_bh_all":0.7587468023760495,"run_gaps":[-0.06668728097299526,0.04474747474747465,-0.11695906432748537],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.17523464163822522,"ci":[-0.275263419586872,-0.06990872932814823],"p_bh_all":0.0033503934802467197,"run_gaps":[-0.14,-0.18999999999999995,-0.19525904203323552],"eligible":"no"},{"name":"ChatGPT vs Google AI, same prompts (paired)","gap":0.023883696780893044,"ci":[-0.041592455125893255,0.08935984868767934],"p_bh_all":0.7402008181630857,"run_gaps":[0.07435897435897436,0.0583756345177665,-0.16201117318435754],"eligible":"no","pairs":"(369, 240, 217, 137)"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.020351526364477335,"ci":[-0.039543914633114075,0.08024696736206874],"p_bh_all":0.7402008181630857,"run_gaps":[0.07828282828282829,-0.020202020202020204,-0.0034602076124567475],"eligible":"no","pairs":"(443, 247, 225, 166)"},{"name":"Perplexity vs Google AI, same prompts (paired)","gap":0.19291338582677164,"ci":[0.13466522379110624,0.25116154786243705],"p_bh_all":4.712135537281491e-09,"run_gaps":[0.2421875,0.27386934673366836,-0.02564102564102564],"eligible":"no","pairs":"(523, 305, 109, 79)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.18879310344827585,"ci":[0.1344737585116526,0.2431124483848991],"p_bh_all":1.471696635383286e-09,"run_gaps":[0.25384615384615383,0.1975,0.11081081081081082],"eligible":"yes (b)","pairs":"(601, 336, 117, 106)"},{"name":"Google AI vs Gemini, same prompts (paired)","gap":-0.0009861932938856016,"ci":[-0.05626454047181171,0.05429215388404051],"p_bh_all":1.0,"run_gaps":[0.007614213197969543,-0.08040201005025126,0.12612612612612611],"eligible":"no","pairs":"(400, 228, 229, 157)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.07421483157982844,"ci":[0.030153413385692843,0.11786951530693004],"p_bh_all":0.0033503934802467197,"run_gaps":[0.06460341246055534,0.0649175803258717,0.10193754881935713],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","d","linking a directory"],["ChatGPT","b","linking a business or brand site"],["ChatGPT","l","with at least one link"],["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Google AI","d","linking a directory"],["Google AI","b","linking a business or brand site"],["Google AI","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"ChatGPT/d":{"count":"702 of 1097","share":0.6399270738377393,"ci":[0.5898502598801019,0.6871328268287769],"deff":2.960053833959279,"constant":false,"run_shares":[0.6388888888888888,0.6060606060606061,0.6852459016393443]},"ChatGPT/b":{"count":"610 of 1097","share":0.5560619872379216,"ci":[0.5011588467044134,0.609629301433357],"deff":3.4432388082465706,"constant":false},"ChatGPT/l":{"count":"952 of 1097","share":0.8678213309024613,"ci":[0.8358338580095781,0.894363817934132],"deff":2.1294466087654307,"constant":false},"Perplexity/d":{"count":"956 of 1184","share":0.8074324324324325,"ci":[0.7635106191766257,0.8448544742736983],"deff":3.2929816951338933,"constant":false,"run_shares":[0.8076923076923077,0.825,0.7893401015228426]},"Perplexity/b":{"count":"965 of 1184","share":0.8150337837837838,"ci":[0.7700739715936745,0.852881697681903],"deff":3.5187135623840744,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.9983108108108109,"ci":[0.9938619233541609,0.99953664110706],"deff":1.0,"constant":false},"Google AI/d":{"count":"642 of 1030","share":0.6233009708737864,"ci":[0.5675040924817428,0.6760090392898864],"deff":3.4010251841002592,"constant":false,"run_shares":[0.5634517766497462,0.550251256281407,0.8445378151260504]},"Google AI/b":{"count":"587 of 1030","share":0.5699029126213592,"ci":[0.5280052503320243,0.6108227049566615],"deff":1.8886227536145215,"constant":false},"Google AI/l":{"count":"864 of 1030","share":0.8388349514563107,"ci":[0.79814929196504,0.8726285828472261],"deff":2.7549222900422374,"constant":false},"Gemini/d":{"count":"730 of 1175","share":0.6212765957446809,"ci":[0.5823740975823835,0.6586791380796742],"deff":1.9032997419869515,"constant":false,"run_shares":[0.56,0.6275,0.68]},"Gemini/b":{"count":"867 of 1175","share":0.737872340425532,"ci":[0.6765174618948158,0.7911820482525698],"deff":5.26150555172617,"constant":false},"Gemini/l":{"count":"1088 of 1175","share":0.9259574468085107,"ci":[0.9018609053188544,0.9445015440546529],"deff":2.006640179404224,"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.2988336686967845,"pairs":[0.31842576028622543,0.2729707812154424,0.30510446458868573]},"b":{"mean":0.396760292303525,"pairs":[0.4299327354260089,0.4067796610169492,0.353568480467617]},"l":{"mean":0.2228666403972569,"pairs":[0.32209871053801725,0.261501210653753,0.0850000000000005]}},"Perplexity":{"d":{"mean":0.4358166447169957,"pairs":[0.4608294930875575,0.4485942611072005,0.398026179956229]},"b":{"mean":0.4302863036591602,"pairs":[0.34608847443612456,0.42162866449511427,0.5231417720462418]},"l":{"mean":-0.0008568980291280606,"pairs":[-0.0025706940873841816,0.0,0.0]}},"Google AI":{"d":{"mean":0.1550599623162068,"pairs":[0.1517838294279079,0.15872331248652158,0.1546727450341909]},"b":{"mean":0.14370571223333703,"pairs":[0.13301415487094093,0.1297891842346473,0.1683137975944229]},"l":{"mean":0.12096658844496354,"pairs":[0.2642061171263733,0.047675804529201296,0.051017843679316006]}},"Gemini":{"d":{"mean":0.17572458976375338,"pairs":[0.1799050959356304,0.18060200668896306,0.16666666666666663]},"b":{"mean":0.2051756874203076,"pairs":[0.16974169741697406,0.20755040265006566,0.23823496219388307]},"l":{"mean":0.008027038445289266,"pairs":[0.024081115335867796,0.0,0.0]}}},"decision":{"tax_vs_planning":"exploratory","wealth_vs_planning":"exploratory","paired":"exploratory"}},"i-noG":{"kept":["ChatGPT","Perplexity","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.15914243102162562,"ci":[-0.24639615463189718,-0.06832960572584727],"p_bh_all":0.0016997825888367213,"run_gaps":[-0.17666666666666664,-0.15000000000000002,-0.15081632653061217],"eligible":"yes (a)","p_bh_run":[0.0011187790704427387,0.009462540725528686,0.005885413518086288],"label":"supported"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.1167020107474922,"ci":[-0.20361981568976567,-0.027323249417698675],"p_bh_all":0.021099350362691907,"run_gaps":[-0.13017611683848795,-0.10361111111111121,-0.11664983164983156],"eligible":"no","p_bh_run":[0.011441953063066853,0.05431359436588775,0.024093610346455883],"label":"exploratory"},{"name":"ChatGPT vs Perplexity, same prompts (planned)","gap":-0.1960950764006791,"ci":[-0.2580097036270486,-0.1341804491743096],"p_bh_all":2.079663311372353e-08,"run_gaps":[-0.16709511568123395,-0.21717171717171718,-0.2035623409669211],"eligible":"yes (a)","p_bh_run":[2.8126905923151052e-05,4.940164710693754e-08,4.337394537519168e-06],"label":"supported","pairs":"(597, 122, 353, 106)"},{"name":"Financial planning vs Advisor for a client group","gap":0.040747061054228206,"ci":[-0.04497022174521177,0.1257078841565514],"p_bh_all":0.43277223150264693,"run_gaps":[0.07243727598566307,0.026666666666666727,0.023333333333333206],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":0.04244042027413342,"ci":[-0.05171043450911188,0.13552363392158406],"p_bh_all":0.43277223150264693,"run_gaps":[0.046490549828178684,0.04638888888888881,0.03416649488078061],"eligible":"no"},{"name":"Wealth management vs Advisor for a client group","gap":-0.075954949693264,"ci":[-0.1652010520660475,0.014982467475377514],"p_bh_all":0.14807376639554357,"run_gaps":[-0.05773884085282488,-0.07694444444444448,-0.09331649831649835],"eligible":"no"},{"name":"Tax and accounting vs Advisor for a client group","gap":-0.11839536996739741,"ci":[-0.20796865982887291,-0.02604809007969905],"p_bh_all":0.021279041316631428,"run_gaps":[-0.10422939068100356,-0.1233333333333333,-0.12748299319727896],"eligible":"yes (b)"},{"name":"Tax and accounting vs Financial planning, ChatGPT only","gap":-0.32999999999999996,"ci":[-0.45372232888098596,-0.1878570062538073],"p_bh_all":3.4209102876101115e-05,"run_gaps":[-0.37,-0.27999999999999997,-0.34],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.02076062639821019,"ci":[-0.11406488022621629,0.07188777277160155],"p_bh_all":0.6908038469228404,"run_gaps":[-0.040000000000000036,-0.020000000000000018,-0.002448979591836764],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.1266666666666666,"ci":[-0.22413121534801148,-0.02564439536623994],"p_bh_all":0.022380923722031633,"run_gaps":[-0.12,-0.15000000000000002,-0.10999999999999999],"eligible":"no"},{"name":"Wealth management vs Financial planning, ChatGPT only","gap":0.0625,"ci":[-0.07019953848401062,0.1916257160672113],"p_bh_all":0.43277223150264693,"run_gaps":[-0.03125,0.11916666666666664,0.09958333333333336],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.23431171786120586,"ci":[-0.3460263006433745,-0.11666986205159431],"p_bh_all":0.0004605243157256092,"run_gaps":[-0.21927835051546396,-0.2400000000000001,-0.24458333333333337],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.17829431438127086,"ci":[-0.27539604881532304,-0.07605148939490687],"p_bh_all":0.0016997825888367213,"run_gaps":[-0.14,-0.18999999999999995,-0.20494949494949488],"eligible":"no"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.0,"ci":[-0.05988972313417706,0.05988972313417706],"p_bh_all":1.0,"run_gaps":[0.07828282828282829,-0.020202020202020204,-0.05808080808080808],"eligible":"no","pairs":"(454, 270, 270, 194)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.20101351351351351,"ci":[0.14718397862609667,0.25484304840093036],"p_bh_all":4.4117528379268825e-11,"run_gaps":[0.25384615384615383,0.1975,0.15228426395939088],"eligible":"yes (b)","pairs":"(601, 355, 117, 111)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.06516074910343139,"ci":[0.015217564903841727,0.11465569399708558],"p_bh_all":0.021099350362691907,"run_gaps":[0.06097125097125111,0.06813131313131315,0.06652068259738586],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","d","linking a directory"],["ChatGPT","b","linking a business or brand site"],["ChatGPT","l","with at least one link"],["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"ChatGPT/d":{"count":"724 of 1188","share":0.6094276094276094,"ci":[0.5588475592662195,0.6577598999193531],"deff":3.2091995685643537,"constant":false,"run_shares":[0.6388888888888888,0.6060606060606061,0.5833333333333334]},"ChatGPT/b":{"count":"610 of 1188","share":0.5134680134680135,"ci":[0.4577916220739139,0.5688121651364065],"deff":3.8621430241300296,"constant":false},"ChatGPT/l":{"count":"977 of 1188","share":0.8223905723905723,"ci":[0.7860066220892218,0.8537395070138895],"deff":2.433959900845744,"constant":false},"Perplexity/d":{"count":"956 of 1184","share":0.8074324324324325,"ci":[0.7635106191766257,0.8448544742736983],"deff":3.2929816951338933,"constant":false,"run_shares":[0.8076923076923077,0.825,0.7893401015228426]},"Perplexity/b":{"count":"965 of 1184","share":0.8150337837837838,"ci":[0.7700739715936745,0.852881697681903],"deff":3.5187135623840744,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.9983108108108109,"ci":[0.9938619233541609,0.99953664110706],"deff":1.0,"constant":false},"Gemini/d":{"count":"730 of 1199","share":0.6088407005838199,"ci":[0.5723002463402396,0.6442001717077861],"deff":1.702581663637565,"constant":false,"run_shares":[0.56,0.6275,0.6390977443609023]},"Gemini/b":{"count":"867 of 1199","share":0.7231025854879066,"ci":[0.6630723887174653,0.7760496199827268],"deff":5.034600194872835,"constant":false},"Gemini/l":{"count":"1100 of 1199","share":0.9174311926605505,"ci":[0.8949359942239304,0.9354573168643355],"deff":1.679796713871799,"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.328589544820266,"pairs":[0.31842576028622543,0.29037952338923223,0.37696335078534027]},"b":{"mean":0.42080675046465227,"pairs":[0.4299327354260089,0.4430379746835442,0.3894495412844036]},"l":{"mean":0.33831567258334366,"pairs":[0.32209871053801725,0.36721281958948526,0.3256354876225285]}},"Perplexity":{"d":{"mean":0.4358166447169957,"pairs":[0.4608294930875575,0.4485942611072005,0.398026179956229]},"b":{"mean":0.4302863036591602,"pairs":[0.34608847443612456,0.42162866449511427,0.5231417720462418]},"l":{"mean":-0.0008568980291280606,"pairs":[-0.0025706940873841816,0.0,0.0]}},"Gemini":{"d":{"mean":0.16804793663830764,"pairs":[0.1799050959356304,0.17082294264339162,0.15341577133590092]},"b":{"mean":0.1962180460371977,"pairs":[0.16974169741697406,0.1964701964701966,0.22244224422442238]},"l":{"mean":0.04087007865015768,"pairs":[0.024081115335867796,0.03496042216358882,0.06356869845101643]}}},"decision":{"tax_vs_planning":"supported","wealth_vs_planning":"exploratory","paired":"supported"}},"ii-noG":{"kept":["ChatGPT","Perplexity","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.166543046266183,"ci":[-0.2535052482455902,-0.07592643299338536],"p_bh_all":0.0010362095535183626,"run_gaps":[-0.17666666666666664,-0.15000000000000002,-0.17526726819760174],"eligible":"yes (a)","p_bh_run":[0.0011187790704427387,0.009462540725528686,0.002608362074955732],"label":"supported"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.12853330611456248,"ci":[-0.2151494022588864,-0.039284229266493706],"p_bh_all":0.010738503911356216,"run_gaps":[-0.13017611683848795,-0.10361111111111121,-0.15509897360703817],"eligible":"no","p_bh_run":[0.011441953063066853,0.05431359436588775,0.004516651824733817],"label":"exploratory"},{"name":"ChatGPT vs Perplexity, same prompts (planned)","gap":-0.16176470588235295,"ci":[-0.22324375159139898,-0.10028566017330692],"p_bh_all":6.829260624891135e-06,"run_gaps":[-0.16709511568123395,-0.21717171717171718,-0.08250825082508251],"eligible":"no","p_bh_run":[2.8126905923151052e-05,4.940164710693754e-08,0.06394991646706695],"label":"exploratory","pairs":"(577, 120, 296, 95)"},{"name":"Financial planning vs Advisor for a client group","gap":0.05659138194974356,"ci":[-0.028819297003801578,0.14093607174451933],"p_bh_all":0.25836385635079956,"run_gaps":[0.07243727598566307,0.026666666666666727,0.07948028673835128],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":0.03800974015162051,"ci":[-0.05689890566672773,0.13193393634247352],"p_bh_all":0.5344954023126481,"run_gaps":[0.046490549828178684,0.04638888888888881,0.020168294590563574],"eligible":"no"},{"name":"Wealth management vs Advisor for a client group","gap":-0.07194192416481893,"ci":[-0.16189338068080017,0.019564123469026487],"p_bh_all":0.1797754802187425,"run_gaps":[-0.05773884085282488,-0.07694444444444448,-0.07561868686868689],"eligible":"no"},{"name":"Tax and accounting vs Advisor for a client group","gap":-0.10995166431643943,"ci":[-0.20023644150047482,-0.017111319442204606],"p_bh_all":0.032411794725495095,"run_gaps":[-0.10422939068100356,-0.1233333333333333,-0.09578698145925046],"eligible":"yes (b)"},{"name":"Tax and accounting vs Financial planning, ChatGPT only","gap":-0.3394979647218453,"ci":[-0.4622793909563036,-0.19790646070341414],"p_bh_all":1.748182841767666e-05,"run_gaps":[-0.37,-0.27999999999999997,-0.37215686274509807],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.02076062639821019,"ci":[-0.11406488022621629,0.07188777277160155],"p_bh_all":0.6908038469228404,"run_gaps":[-0.040000000000000036,-0.020000000000000018,-0.002448979591836764],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.13937054767849366,"ci":[-0.23911405206773564,-0.03544592773184055],"p_bh_all":0.015249701542693958,"run_gaps":[-0.12,-0.15000000000000002,-0.15119596225587006],"eligible":"no"},{"name":"Wealth management vs Financial planning, ChatGPT only","gap":0.023946441155743514,"ci":[-0.10473918761781936,0.15072704150475116],"p_bh_all":0.7163003402626044,"run_gaps":[-0.03125,0.11916666666666664,-0.025454545454545507],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.23431171786120586,"ci":[-0.3460263006433745,-0.11666986205159431],"p_bh_all":0.0004605243157256092,"run_gaps":[-0.21927835051546396,-0.2400000000000001,-0.24458333333333337],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.17523464163822522,"ci":[-0.275263419586872,-0.06990872932814823],"p_bh_all":0.0029781275379970836,"run_gaps":[-0.14,-0.18999999999999995,-0.19525904203323552],"eligible":"no"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.020351526364477335,"ci":[-0.039543914633114075,0.08024696736206874],"p_bh_all":0.6042455658474168,"run_gaps":[0.07828282828282829,-0.020202020202020204,-0.0034602076124567475],"eligible":"no","pairs":"(443, 247, 225, 166)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.18879310344827585,"ci":[0.1344737585116526,0.2431124483848991],"p_bh_all":1.1212926745777417e-09,"run_gaps":[0.25384615384615383,0.1975,0.11081081081081082],"eligible":"yes (b)","pairs":"(601, 336, 117, 106)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.07111091638898492,"ci":[0.021051701157483838,0.12066432393024148],"p_bh_all":0.010738503911356216,"run_gaps":[0.06097125097125111,0.06813131313131315,0.09125873288972497],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","d","linking a directory"],["ChatGPT","b","linking a business or brand site"],["ChatGPT","l","with at least one link"],["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"ChatGPT/d":{"count":"702 of 1097","share":0.6399270738377393,"ci":[0.5898502598801019,0.6871328268287769],"deff":2.960053833959279,"constant":false,"run_shares":[0.6388888888888888,0.6060606060606061,0.6852459016393443]},"ChatGPT/b":{"count":"610 of 1097","share":0.5560619872379216,"ci":[0.5011588467044134,0.609629301433357],"deff":3.4432388082465706,"constant":false},"ChatGPT/l":{"count":"952 of 1097","share":0.8678213309024613,"ci":[0.8358338580095781,0.894363817934132],"deff":2.1294466087654307,"constant":false},"Perplexity/d":{"count":"956 of 1184","share":0.8074324324324325,"ci":[0.7635106191766257,0.8448544742736983],"deff":3.2929816951338933,"constant":false,"run_shares":[0.8076923076923077,0.825,0.7893401015228426]},"Perplexity/b":{"count":"965 of 1184","share":0.8150337837837838,"ci":[0.7700739715936745,0.852881697681903],"deff":3.5187135623840744,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.9983108108108109,"ci":[0.9938619233541609,0.99953664110706],"deff":1.0,"constant":false},"Gemini/d":{"count":"730 of 1175","share":0.6212765957446809,"ci":[0.5823740975823835,0.6586791380796742],"deff":1.9032997419869515,"constant":false,"run_shares":[0.56,0.6275,0.68]},"Gemini/b":{"count":"867 of 1175","share":0.737872340425532,"ci":[0.6765174618948158,0.7911820482525698],"deff":5.26150555172617,"constant":false},"Gemini/l":{"count":"1088 of 1175","share":0.9259574468085107,"ci":[0.9018609053188544,0.9445015440546529],"deff":2.006640179404224,"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.2988336686967845,"pairs":[0.31842576028622543,0.2729707812154424,0.30510446458868573]},"b":{"mean":0.396760292303525,"pairs":[0.4299327354260089,0.4067796610169492,0.353568480467617]},"l":{"mean":0.2228666403972569,"pairs":[0.32209871053801725,0.261501210653753,0.0850000000000005]}},"Perplexity":{"d":{"mean":0.4358166447169957,"pairs":[0.4608294930875575,0.4485942611072005,0.398026179956229]},"b":{"mean":0.4302863036591602,"pairs":[0.34608847443612456,0.42162866449511427,0.5231417720462418]},"l":{"mean":-0.0008568980291280606,"pairs":[-0.0025706940873841816,0.0,0.0]}},"Gemini":{"d":{"mean":0.17572458976375338,"pairs":[0.1799050959356304,0.18060200668896306,0.16666666666666663]},"b":{"mean":0.2051756874203076,"pairs":[0.16974169741697406,0.20755040265006566,0.23823496219388307]},"l":{"mean":0.008027038445289266,"pairs":[0.024081115335867796,0.0,0.0]}}},"decision":{"tax_vs_planning":"supported","wealth_vs_planning":"exploratory","paired":"exploratory"}},"ii-PG":{"kept":["Perplexity","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.08006558703835187,"ci":[-0.16378874238057506,0.005029337855862001],"p_bh_all":0.0777060035992481,"run_gaps":[-0.08000000000000007,-0.08500000000000008,-0.07682247092385341],"eligible":"no","p_bh_run":[0.12622918100015773,0.12882304529003477,0.11266987176906043],"label":"exploratory"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.20477317974971554,"ci":[-0.2916012008646453,-0.11347638819074761],"p_bh_all":4.9336159323141834e-05,"run_gaps":[-0.179639175257732,-0.21500000000000008,-0.2199211876832845],"eligible":"yes (a)","p_bh_run":[0.0022185208644228027,0.0008974194170614995,8.498736912904664e-05],"label":"supported"},{"name":"Financial planning vs Advisor for a client group","gap":0.08650255204009472,"ci":[0.0009529025057659207,0.1705768113962249],"p_bh_all":0.06293424727022257,"run_gaps":[0.0886559139784946,0.11499999999999999,0.0563037634408603],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":-0.12470759271136367,"ci":[-0.2166865523724178,-0.029709969497606903],"p_bh_all":0.01726277121946664,"run_gaps":[-0.09963917525773192,-0.13,-0.1430987167594311],"eligible":"yes (b)"},{"name":"Wealth management vs Advisor for a client group","gap":-0.11827062770962082,"ci":[-0.21067044000934576,-0.022963425662311132],"p_bh_all":0.02248712522070021,"run_gaps":[-0.09098326127923739,-0.10000000000000009,-0.1636174242424242],"eligible":"yes (b)"},{"name":"Tax and accounting vs Advisor for a client group","gap":0.006436965001742845,"ci":[-0.08305150801432634,0.09582099520779797],"p_bh_all":0.8883865550355603,"run_gaps":[0.008655913978494523,0.029999999999999916,-0.020518707482993115],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.02076062639821019,"ci":[-0.11406488022621629,0.07188777277160155],"p_bh_all":0.7065039343529049,"run_gaps":[-0.040000000000000036,-0.020000000000000018,-0.002448979591836764],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.13937054767849366,"ci":[-0.23911405206773564,-0.03544592773184055],"p_bh_all":0.017155914235530704,"run_gaps":[-0.12,-0.15000000000000002,-0.15119596225587006],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.23431171786120586,"ci":[-0.3460263006433745,-0.11666986205159431],"p_bh_all":0.0003453932367942069,"run_gaps":[-0.21927835051546396,-0.2400000000000001,-0.24458333333333337],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.17523464163822522,"ci":[-0.275263419586872,-0.06990872932814823],"p_bh_all":0.0026803147841973755,"run_gaps":[-0.14,-0.18999999999999995,-0.19525904203323552],"eligible":"no"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.18879310344827585,"ci":[0.1344737585116526,0.2431124483848991],"p_bh_all":8.409695059333062e-10,"run_gaps":[0.25384615384615383,0.1975,0.11081081081081082],"eligible":"yes (b)","pairs":"(601, 336, 117, 106)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.14296410585045283,"ci":[0.0915717477167183,0.1933496940622983],"p_bh_all":3.4242767193353444e-07,"run_gaps":[0.14448717948717948,0.13250000000000006,0.1532657486602138],"eligible":"yes (b)"}],"shares_spec":[["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"Perplexity/d":{"count":"956 of 1184","share":0.8074324324324325,"ci":[0.7635106191766257,0.8448544742736983],"deff":3.2929816951338933,"constant":false,"run_shares":[0.8076923076923077,0.825,0.7893401015228426]},"Perplexity/b":{"count":"965 of 1184","share":0.8150337837837838,"ci":[0.7700739715936745,0.852881697681903],"deff":3.5187135623840744,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.9983108108108109,"ci":[0.9938619233541609,0.99953664110706],"deff":1.0,"constant":false},"Gemini/d":{"count":"730 of 1175","share":0.6212765957446809,"ci":[0.5823740975823835,0.6586791380796742],"deff":1.9032997419869515,"constant":false,"run_shares":[0.56,0.6275,0.68]},"Gemini/b":{"count":"867 of 1175","share":0.737872340425532,"ci":[0.6765174618948158,0.7911820482525698],"deff":5.26150555172617,"constant":false},"Gemini/l":{"count":"1088 of 1175","share":0.9259574468085107,"ci":[0.9018609053188544,0.9445015440546529],"deff":2.006640179404224,"constant":false}},"kappa":{"Perplexity":{"d":{"mean":0.4358166447169957,"pairs":[0.4608294930875575,0.4485942611072005,0.398026179956229]},"b":{"mean":0.4302863036591602,"pairs":[0.34608847443612456,0.42162866449511427,0.5231417720462418]},"l":{"mean":-0.0008568980291280606,"pairs":[-0.0025706940873841816,0.0,0.0]}},"Gemini":{"d":{"mean":0.17572458976375338,"pairs":[0.1799050959356304,0.18060200668896306,0.16666666666666663]},"b":{"mean":0.2051756874203076,"pairs":[0.16974169741697406,0.20755040265006566,0.23823496219388307]},"l":{"mean":0.008027038445289266,"pairs":[0.024081115335867796,0.0,0.0]}}},"decision":{"tax_vs_planning":"exploratory","wealth_vs_planning":"supported","paired":"not supported (dropped: a platform of the pair was left out)"}}}
""")

if __name__ == "__main__":
    print("\n\nVersion (i) is the main analysis. Version (ii) leaves out the 266 run C answers never read for intent")
    print("(outcome answer_not_read_for_intent). Each version is also run without Google AI, whose run C coverage is unsettled;")
    print("version (ii) is run once more with the assistants re-chosen by the 90% rule on its own data (Perplexity and Gemini).")
    for key, ver, title in (("i", "i", "Version (i), four assistants"), ("ii", "ii", "Version (ii), four assistants"),
                            ("i-noG", "i", "Version (i), Google AI left out"), ("ii-noG", "ii", "Version (ii), Google AI left out"),
                            ("ii-PG", "ii", "Version (ii), assistants re-chosen by the 90% rule")):
        report(ver, PUBLISHED[key]["kept"], PUBLISHED[key], title)
    extras(PUBLISHED["i"])
    n_ok = sum(checks)
    print(f"\n{n_ok} of {len(checks)} figures match the published values.")
    sys.exit(0 if n_ok == len(checks) else 1)
