#!/usr/bin/env python3
"""Re-run the veterinary service types study from the CSV files in this folder. Standard library only:  python3 run.py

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
CATS = ["Everyday care", "Emergency and urgent care", "Species-specific care", "Specialist referral"]
PRIMARY = [("Everyday care", "Specialist referral"), ("Everyday care", "Emergency and urgent care")]
PAIRED = ("Perplexity", "ChatGPT")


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
        defs.append(("planned_pair", f"{PAIRED[0]} vs {PAIRED[1]}, same prompts (planned)", PAIRED[0], PAIRED[1], None))
        for a, b in combinations(CATS, 2):
            if (a, b) not in PRIMARY:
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
same = lambda x: str(x)


def report(version, kept, exp):
    print(f"\n######## Version ({version}): {', '.join(kept)}" + (" (Google AI left out by the 90% rule)" if "Google AI" not in kept else ""))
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
        check("share per run (A / B / C)", [S.platform([r], pl, None, o)["share"] for r in RUNS], e["run_shares"], lambda v: " / ".join(pct(x) for x in v))
        check("100% or 0% in every run", S.constant(pl, o), e["constant"], same)
    print("\n== Run-to-run agreement (Cohen's kappa, mean of the three run pairs; run pairs A-B / A-C / B-C)")
    for o, what in (("d", "directory"), ("b", "business or brand site"), ("l", "any link")):
        ks = S.kappas(o)
        for pl in kept:
            check(f"{pl}, {what}", ks[pl][0], exp["kappa"][pl][o]["mean"], k2)
            check(f"{pl}, {what}, run pairs", ks[pl][1], exp["kappa"][pl][o]["pairs"], lambda v: " / ".join(k2(x) for x in v))


# ------------------------------------------------------------------------------------------------ published values
# The values OpenLens published (the study pipeline's results, 14 Dec 2026 domain map), six decimals.
PUBLISHED = json.loads(r"""
{"i":{"kept":["ChatGPT","Perplexity","Google AI","Gemini"],"family":[{"name":"Everyday care vs Specialist referral (planned)","gap":-0.013465,"ci":[-0.088062,0.061355],"p_bh_all":0.801752,"run_gaps":[-0.037931,-0.03813,0.035985],"eligible":"no","p_bh_run":[0.495434,0.428296,0.518451],"label":"not supported"},{"name":"Everyday care vs Emergency and urgent care (planned)","gap":0.057856,"ci":[-0.016369,0.131199],"p_bh_all":0.190422,"run_gaps":[0.057282,0.042026,0.075239],"eligible":"no","p_bh_run":[0.442409,0.428296,0.263299],"label":"exploratory"},{"name":"Perplexity vs ChatGPT, same prompts (planned)","gap":0.545582,"ci":[0.474481,0.616683],"p_bh_all":0.0,"run_gaps":[0.535865,0.555085,0.545833],"eligible":"yes (a)","p_bh_run":[0.0,0.0,0.0],"label":"supported","pairs":"(209, 426, 37, 41)"},{"name":"Everyday care vs Species-specific care","gap":-0.134777,"ci":[-0.208336,-0.059055],"p_bh_all":0.00205,"run_gaps":[-0.164428,-0.149641,-0.089863],"eligible":"yes (b)"},{"name":"Emergency and urgent care vs Species-specific care","gap":-0.192633,"ci":[-0.264807,-0.117386],"p_bh_all":3e-06,"run_gaps":[-0.221711,-0.191667,-0.165102],"eligible":"yes (b)"},{"name":"Emergency and urgent care vs Specialist referral","gap":-0.07132,"ci":[-0.144554,0.003019],"p_bh_all":0.114884,"run_gaps":[-0.095213,-0.080155,-0.039254],"eligible":"no"},{"name":"Species-specific care vs Specialist referral","gap":0.121312,"ci":[0.045697,0.194987],"p_bh_all":0.005635,"run_gaps":[0.126497,0.111511,0.125847],"eligible":"yes (b)"},{"name":"Everyday care vs Specialist referral, ChatGPT only","gap":-0.094444,"ci":[-0.248561,0.066187],"p_bh_all":0.352783,"run_gaps":[-0.05,-0.133333,-0.1],"eligible":"no"},{"name":"Everyday care vs Specialist referral, Perplexity only","gap":0.10303,"ci":[-0.023368,0.227368],"p_bh_all":0.184357,"run_gaps":[0.133333,0.058333,0.116667],"eligible":"no"},{"name":"Everyday care vs Specialist referral, Google AI only","gap":0.048667,"ci":[-0.061667,0.157922],"p_bh_all":0.47902,"run_gaps":[-0.051724,0.055815,0.143939],"eligible":"no"},{"name":"Everyday care vs Specialist referral, Gemini only","gap":-0.111111,"ci":[-0.243839,0.027343],"p_bh_all":0.188093,"run_gaps":[-0.183333,-0.133333,-0.016667],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, ChatGPT only","gap":0.044444,"ci":[-0.105942,0.192279],"p_bh_all":0.658843,"run_gaps":[0.116667,0.066667,-0.05],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, Perplexity only","gap":-0.013636,"ci":[-0.123225,0.095239],"p_bh_all":0.83638,"run_gaps":[0.033333,-0.041667,-0.033333],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, Google AI only","gap":0.050615,"ci":[-0.059964,0.159879],"p_bh_all":0.47902,"run_gaps":[-0.020871,0.043103,0.13429],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, Gemini only","gap":0.15,"ci":[0.030723,0.265071],"p_bh_all":0.028363,"run_gaps":[0.1,0.1,0.25],"eligible":"no"},{"name":"ChatGPT vs Google AI, same prompts (paired)","gap":0.100287,"ci":[0.032235,0.168339],"p_bh_all":0.011893,"run_gaps":[0.104348,0.067511,0.12987],"eligible":"yes (b)","pairs":"(59, 179, 109, 351)"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.0,"ci":[-0.070726,0.070726],"p_bh_all":1.0,"run_gaps":[-0.033333,0.008333,0.025],"eligible":"no","pairs":"(105, 142, 142, 331)"},{"name":"Perplexity vs Google AI, same prompts (paired)","gap":0.652677,"ci":[0.596655,0.7087],"p_bh_all":0.0,"run_gaps":[0.647577,0.635193,0.675325],"eligible":"yes (b)","pairs":"(146, 469, 18, 58)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.54979,"ci":[0.486401,0.613178],"p_bh_all":0.0,"run_gaps":[0.510549,0.567797,0.570833],"eligible":"yes (b)","pairs":"(216, 419, 27, 51)"},{"name":"Google AI vs Gemini, same prompts (paired)","gap":-0.101719,"ci":[-0.163856,-0.039582],"p_bh_all":0.005635,"run_gaps":[-0.13913,-0.059072,-0.108225],"eligible":"yes (b)","pairs":"(59, 109, 180, 350)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.075437,"ci":[0.022648,0.127637],"p_bh_all":0.011893,"run_gaps":[0.070188,0.091381,0.065071],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Perplexity","b","linking a business or brand site"]],"shares":{"ChatGPT/b":{"count":"553 of 720","share":0.768056,"ci":[0.702041,0.823129],"deff":3.904729,"run_shares":[0.775,0.745833,0.783333],"constant":false},"Perplexity/l":{"count":"713 of 713","share":1.0,"ci":[0.994641,1.0],"deff":1.0,"run_shares":[1.0,1.0,1.0],"constant":true},"Perplexity/b":{"count":"690 of 713","share":0.967742,"ci":[0.932104,0.984975],"deff":3.724829,"run_shares":[0.970464,0.970339,0.9625],"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.211054,"pairs":[0.149533,0.263804,0.219826]},"b":{"mean":0.517445,"pairs":[0.486008,0.539952,0.526377]},"l":{"mean":0.232553,"pairs":[0.207094,0.309973,0.180593]}},"Perplexity":{"d":{"mean":0.311164,"pairs":[0.280039,0.291418,0.362034]},"b":{"mean":0.374735,"pairs":[0.287946,0.353519,0.48274]},"l":{"mean":1.0,"pairs":[1.0,1.0,1.0]}},"Google AI":{"d":{"mean":0.073339,"pairs":[0.017721,0.075858,0.126437]},"b":{"mean":0.019212,"pairs":[0.085415,-0.015516,-0.012262]},"l":{"mean":0.150454,"pairs":[0.096456,0.179467,0.175439]}},"Gemini":{"d":{"mean":0.230032,"pairs":[0.22066,0.25,0.219436]},"b":{"mean":-0.090305,"pairs":[-0.121495,-0.064356,-0.085064]},"l":{"mean":-0.04266,"pairs":[-0.14011,-0.001027,0.013158]}}}},"ii":{"kept":["ChatGPT","Perplexity","Google AI","Gemini"],"family":[{"name":"Everyday care vs Specialist referral (planned)","gap":-0.034385,"ci":[-0.110826,0.042598],"p_bh_all":0.474149,"run_gaps":[-0.037931,-0.03813,-0.147568],"eligible":"no","p_bh_run":[0.495434,0.428296,0.018665],"label":"exploratory"},{"name":"Everyday care vs Emergency and urgent care (planned)","gap":0.058299,"ci":[-0.017214,0.132891],"p_bh_all":0.202112,"run_gaps":[0.057282,0.042026,0.078059],"eligible":"no","p_bh_run":[0.442409,0.428296,0.167041],"label":"exploratory"},{"name":"Perplexity vs ChatGPT, same prompts (planned)","gap":0.54507,"ci":[0.474048,0.616092],"p_bh_all":0.0,"run_gaps":[0.535865,0.555085,0.544304],"eligible":"yes (a)","p_bh_run":[0.0,0.0,0.0],"label":"supported","pairs":"(209, 424, 37, 40)"},{"name":"Everyday care vs Species-specific care","gap":-0.144943,"ci":[-0.219779,-0.067684],"p_bh_all":0.001,"run_gaps":[-0.164428,-0.149641,-0.124834],"eligible":"yes (b)"},{"name":"Emergency and urgent care vs Species-specific care","gap":-0.203242,"ci":[-0.276675,-0.126435],"p_bh_all":1e-06,"run_gaps":[-0.221711,-0.191667,-0.202893],"eligible":"yes (b)"},{"name":"Emergency and urgent care vs Specialist referral","gap":-0.092684,"ci":[-0.167753,-0.016155],"p_bh_all":0.041098,"run_gaps":[-0.095213,-0.080155,-0.225627],"eligible":"yes (b)"},{"name":"Species-specific care vs Specialist referral","gap":0.110558,"ci":[0.032838,0.186419],"p_bh_all":0.015904,"run_gaps":[0.126497,0.111511,-0.022733],"eligible":"no"},{"name":"Everyday care vs Specialist referral, ChatGPT only","gap":-0.100942,"ci":[-0.254584,0.059562],"p_bh_all":0.308306,"run_gaps":[-0.05,-0.133333,-0.119298],"eligible":"no"},{"name":"Everyday care vs Specialist referral, Perplexity only","gap":0.10303,"ci":[-0.023368,0.227368],"p_bh_all":0.184357,"run_gaps":[0.133333,0.058333,0.116667],"eligible":"no"},{"name":"Everyday care vs Specialist referral, Google AI only","gap":-0.03332,"ci":[-0.15873,0.090571],"p_bh_all":0.666994,"run_gaps":[-0.051724,0.055815,-0.589394],"eligible":"no"},{"name":"Everyday care vs Specialist referral, Gemini only","gap":-0.106309,"ci":[-0.239675,0.032686],"p_bh_all":0.202112,"run_gaps":[-0.183333,-0.133333,0.001754],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, ChatGPT only","gap":0.044444,"ci":[-0.105222,0.191583],"p_bh_all":0.656618,"run_gaps":[0.116667,0.066667,-0.05],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, Perplexity only","gap":-0.013636,"ci":[-0.123225,0.095239],"p_bh_all":0.83638,"run_gaps":[0.033333,-0.041667,-0.033333],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, Google AI only","gap":0.050615,"ci":[-0.063256,0.163078],"p_bh_all":0.474149,"run_gaps":[-0.020871,0.043103,0.13429],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, Gemini only","gap":0.151772,"ci":[0.031076,0.267931],"p_bh_all":0.035505,"run_gaps":[0.1,0.1,0.261278],"eligible":"no"},{"name":"ChatGPT vs Google AI, same prompts (paired)","gap":0.064,"ci":[-0.006787,0.134787],"p_bh_all":0.181847,"run_gaps":[0.104348,0.067511,0.0],"eligible":"no","pairs":"(59, 149, 109, 308)"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.0,"ci":[-0.070788,0.070788],"p_bh_all":1.0,"run_gaps":[-0.033333,0.008333,0.026201],"eligible":"no","pairs":"(105, 140, 140, 324)"},{"name":"Perplexity vs Google AI, same prompts (paired)","gap":0.626214,"ci":[0.566742,0.685685],"p_bh_all":0.0,"run_gaps":[0.647577,0.635193,0.582278],"eligible":"yes (b)","pairs":"(146, 405, 18, 49)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.544681,"ci":[0.48101,0.608352],"p_bh_all":0.0,"run_gaps":[0.510549,0.567797,0.556034],"eligible":"yes (b)","pairs":"(216, 411, 27, 51)"},{"name":"Google AI vs Gemini, same prompts (paired)","gap":-0.069579,"ci":[-0.134956,-0.004203],"p_bh_all":0.10594,"run_gaps":[-0.13913,-0.059072,0.019868],"eligible":"no","pairs":"(59, 106, 149, 304)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.079331,"ci":[0.025063,0.132944],"p_bh_all":0.014587,"run_gaps":[0.070188,0.091381,0.076543],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Perplexity","b","linking a business or brand site"]],"shares":{"ChatGPT/b":{"count":"553 of 717","share":0.771269,"ci":[0.705982,0.82564],"deff":3.832744,"run_shares":[0.775,0.745833,0.793249],"constant":false},"Perplexity/l":{"count":"713 of 713","share":1.0,"ci":[0.994641,1.0],"deff":1.0,"run_shares":[1.0,1.0,1.0],"constant":true},"Perplexity/b":{"count":"690 of 713","share":0.967742,"ci":[0.932104,0.984975],"deff":3.724829,"run_shares":[0.970464,0.970339,0.9625],"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.210061,"pairs":[0.149533,0.258854,0.221797]},"b":{"mean":0.508904,"pairs":[0.486008,0.534579,0.506125]},"l":{"mean":0.238844,"pairs":[0.207094,0.305121,0.204317]}},"Perplexity":{"d":{"mean":0.311164,"pairs":[0.280039,0.291418,0.362034]},"b":{"mean":0.374735,"pairs":[0.287946,0.353519,0.48274]},"l":{"mean":1.0,"pairs":[1.0,1.0,1.0]}},"Google AI":{"d":{"mean":0.100997,"pairs":[0.017721,0.135242,0.150029]},"b":{"mean":0.010895,"pairs":[0.085415,-0.00451,-0.048221]},"l":{"mean":0.168839,"pairs":[0.096456,0.217754,0.192308]}},"Gemini":{"d":{"mean":0.230379,"pairs":[0.22066,0.257374,0.213104]},"b":{"mean":-0.090986,"pairs":[-0.121495,-0.058877,-0.092585]},"l":{"mean":-0.046703,"pairs":[-0.14011,0.0,0.0]}}}},"ii-90":{"kept":["ChatGPT","Perplexity","Gemini"],"family":[{"name":"Everyday care vs Specialist referral (planned)","gap":-0.03474,"ci":[-0.126709,0.058068],"p_bh_all":0.572615,"run_gaps":[-0.033333,-0.069444,-0.000292],"eligible":"no","p_bh_run":[0.58432,0.384307,0.996464],"label":"exploratory"},{"name":"Everyday care vs Emergency and urgent care (planned)","gap":0.06086,"ci":[-0.03184,0.152102],"p_bh_all":0.289841,"run_gaps":[0.083333,0.041667,0.059315],"eligible":"no","p_bh_run":[0.253553,0.492882,0.553396],"label":"exploratory"},{"name":"Perplexity vs ChatGPT, same prompts (planned)","gap":0.54507,"ci":[0.474048,0.616092],"p_bh_all":0.0,"run_gaps":[0.535865,0.555085,0.544304],"eligible":"yes (a)","p_bh_run":[0.0,0.0,0.0],"label":"supported","pairs":"(209, 424, 37, 40)"},{"name":"Everyday care vs Species-specific care","gap":-0.183588,"ci":[-0.271198,-0.091665],"p_bh_all":0.000372,"run_gaps":[-0.188889,-0.202778,-0.15789],"eligible":"yes (b)"},{"name":"Emergency and urgent care vs Species-specific care","gap":-0.244448,"ci":[-0.330741,-0.152312],"p_bh_all":1e-06,"run_gaps":[-0.272222,-0.244444,-0.217205],"eligible":"yes (b)"},{"name":"Emergency and urgent care vs Specialist referral","gap":-0.0956,"ci":[-0.186316,-0.002581],"p_bh_all":0.088213,"run_gaps":[-0.116667,-0.111111,-0.059607],"eligible":"no"},{"name":"Species-specific care vs Specialist referral","gap":0.148848,"ci":[0.057448,0.236795],"p_bh_all":0.004539,"run_gaps":[0.155556,0.133333,0.157597],"eligible":"yes (b)"},{"name":"Everyday care vs Specialist referral, ChatGPT only","gap":-0.100942,"ci":[-0.254584,0.059562],"p_bh_all":0.293625,"run_gaps":[-0.05,-0.133333,-0.119298],"eligible":"no"},{"name":"Everyday care vs Specialist referral, Perplexity only","gap":0.10303,"ci":[-0.023368,0.227368],"p_bh_all":0.187283,"run_gaps":[0.133333,0.058333,0.116667],"eligible":"no"},{"name":"Everyday care vs Specialist referral, Gemini only","gap":-0.106309,"ci":[-0.239675,0.032686],"p_bh_all":0.215587,"run_gaps":[-0.183333,-0.133333,0.001754],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, ChatGPT only","gap":0.044444,"ci":[-0.105222,0.191583],"p_bh_all":0.643218,"run_gaps":[0.116667,0.066667,-0.05],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, Perplexity only","gap":-0.013636,"ci":[-0.123225,0.095239],"p_bh_all":0.849656,"run_gaps":[0.033333,-0.041667,-0.033333],"eligible":"no"},{"name":"Everyday care vs Emergency and urgent care, Gemini only","gap":0.151772,"ci":[0.031076,0.267931],"p_bh_all":0.030916,"run_gaps":[0.1,0.1,0.261278],"eligible":"no"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.0,"ci":[-0.070788,0.070788],"p_bh_all":1.0,"run_gaps":[-0.033333,0.008333,0.026201],"eligible":"no","pairs":"(105, 140, 140, 324)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.544681,"ci":[0.48101,0.608352],"p_bh_all":0.0,"run_gaps":[0.510549,0.567797,0.556034],"eligible":"yes (b)","pairs":"(216, 411, 27, 51)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.090798,"ci":[0.029388,0.151247],"p_bh_all":0.010018,"run_gaps":[0.059018,0.122411,0.09092],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Perplexity","b","linking a business or brand site"]],"shares":{"ChatGPT/b":{"count":"553 of 717","share":0.771269,"ci":[0.705982,0.82564],"deff":3.832744,"run_shares":[0.775,0.745833,0.793249],"constant":false},"Perplexity/l":{"count":"713 of 713","share":1.0,"ci":[0.994641,1.0],"deff":1.0,"run_shares":[1.0,1.0,1.0],"constant":true},"Perplexity/b":{"count":"690 of 713","share":0.967742,"ci":[0.932104,0.984975],"deff":3.724829,"run_shares":[0.970464,0.970339,0.9625],"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.210061,"pairs":[0.149533,0.258854,0.221797]},"b":{"mean":0.508904,"pairs":[0.486008,0.534579,0.506125]},"l":{"mean":0.238844,"pairs":[0.207094,0.305121,0.204317]}},"Perplexity":{"d":{"mean":0.311164,"pairs":[0.280039,0.291418,0.362034]},"b":{"mean":0.374735,"pairs":[0.287946,0.353519,0.48274]},"l":{"mean":1.0,"pairs":[1.0,1.0,1.0]}},"Gemini":{"d":{"mean":0.230379,"pairs":[0.22066,0.257374,0.213104]},"b":{"mean":-0.090986,"pairs":[-0.121495,-0.058877,-0.092585]},"l":{"mean":-0.046703,"pairs":[-0.14011,0.0,0.0]}}}}}
""")

if __name__ == "__main__":
    print("\n\nVersion (i) is the main analysis. Version (ii) leaves out the run C answers never read for intent")
    print("(outcome answer_not_read_for_intent), first with all four assistants, then with Google AI left out by the 90% rule.")
    for ver, name in (("i", "i"), ("ii", "ii"), ("ii-90", "ii")):
        report(name, PUBLISHED[ver]["kept"], PUBLISHED[ver])
    n_ok = sum(checks)
    print(f"\n{n_ok} of {len(checks)} figures match the published values.")
    sys.exit(0 if n_ok == len(checks) else 1)
