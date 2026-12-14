#!/usr/bin/env python3
"""Re-run the dental service types study from the CSV files in this folder. Standard library only:  python3 run.py

1. Loads the CSV files into an in-memory SQLite database and runs every query in queries.sql (counts and shares).
2. Re-computes every figure the guides may print, and every comparison the guide test corrects over, from the `cells`
   table that queries.sql builds: gaps, 95% intervals (allowing for clustering by service and city), p-values,
   Benjamini-Hochberg corrections, run-to-run agreement (Cohen's kappa) and the plan's category floor. Each figure is
   printed beside the value OpenLens published, and the script ends with the number that match.
It checks version (i) (all four assistants, unread answers counted) and version (ii) with assistants re-chosen by the 90%
rule. Version (ii) with all four assistants needs 44 Google AI re-run answers that are not in this folder (README.md).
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
load("links", "links.csv", ["platform", "run", "prompt", "url", "domain", "openlens_domain"])
load("domain_map", "domain-map.csv", ["domain", "url_contains", "category", "note"])
load("domain_types", "domain-types.csv", ["domain", "category", "kind", "note"])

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
CATS = ["Everyday and patient-fit", "Treatment named", "Urgent or low-cost", "Insurer named"]
PRIMARY = [("Urgent or low-cost", "Everyday and patient-fit"), ("Treatment named", "Everyday and patient-fit")]
PAIRED = ("Perplexity", "ChatGPT")
FLOOR = 76  # plan section 5: a planned category comparison needs 76 of 84 usable answers per kept assistant, category and run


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
        """share = average of the kept assistants' shares; design effect from the ICC pooled over the kept assistants"""
        cs = self.rows(runs, self.kept, idx, o); per = {}
        for r, pl, p, y in cs:
            per.setdefault(pl, []).append(y)
        share = sum(sum(v) / len(v) for v in per.values()) / len(per)
        d = self.deff(cs, self.icc(runs, self.kept, "service", o), self.icc(runs, self.kept, "city", o))
        return {"share": share, "n": len(cs), "deff": d, "neff": len(cs) / d, "ci": wilson(share * len(cs) / d, len(cs) / d)}

    def platform(self, runs, pl, idx=None, o="d"):
        cs = self.rows(runs, [pl], idx, o); h = sum(y for *_, y in cs); share = h / len(cs)
        d = self.deff(cs, self.icc(runs, [pl], "service", o), self.icc(runs, [pl], "city", o))
        return {"share": share, "hits": h, "n": len(cs), "deff": d, "neff": len(cs) / d, "ci": wilson(share * len(cs) / d, len(cs) / d)}

    def side(self, runs, ia, ib, mode):
        """two groups of prompts; mode 'max_both' (plan section 7 point 4: the larger design effect for both sides) or 'per_side'"""
        A, B = self.pooled(runs, ia), self.pooled(runs, ib)
        if mode == "max_both":
            d = max(A["deff"], B["deff"]); na, nb = A["n"] / d, B["n"] / d
        else:
            na, nb = A["neff"], B["neff"]
        return {"gap": A["share"] - B["share"], "ci": newcombe(A["share"], na, B["share"], nb), "p": ztest_p(A["share"], na, B["share"], nb)}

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
        if set(PAIRED) <= set(self.kept):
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
                return self.side(runs, self.idx(a), self.idx(b), "max_both")
            if kind in ("planned_pair", "pair"):
                return self.paired(runs, a, b)
            if kind == "cat_platform":
                return self.cat_platform(runs, a, b, pl)
            return self.side(runs, [p for p in PROMPTS if META[p]["phr"] == a], [p for p in PROMPTS if META[p]["phr"] == b], "per_side")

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

    def usable(self, run, pl, cat=None):
        return sum(1 for p in PROMPTS if self.cells[run][pl][p] and (cat is None or META[p]["cat"] == cat))


# ------------------------------------------------------------------------------------------------ compare
checks = []


def close(a, b):
    """True when two values agree to the six decimals the published values carry (so a value that sits on a rounding
    edge, such as 0.4934496 published as 0.493450, still matches)."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= 1e-6
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b):
        return all(close(x, y) for x, y in zip(a, b))
    return False


def check(label, got, want, fmt):
    ok = fmt(got) == fmt(want) or close(got, want)
    checks.append(ok)
    print(f"  {'OK  ' if ok else 'DIFF'} {label}: {fmt(got)}   (published {fmt(want)})")


pts = lambda x: f"{100 * x:+.2f}"
pct = lambda x: f"{100 * x:.2f}%"
rng = lambda t: f"{100 * t[0]:+.2f} to {100 * t[1]:+.2f}"
rngp = lambda t: f"{100 * t[0]:.2f}% to {100 * t[1]:.2f}%"
p4 = lambda x: f"{x:.4f}"
k3 = lambda x: f"{x:.3f}"
same = lambda x: str(x)
runs3 = lambda f: (lambda v: " / ".join(f(x) for x in v))


def report(version, kept, exp):
    print(f"\n######## Version ({version}): {', '.join(kept)}" + ("" if len(kept) == 4 else " (assistants under 90% usable in a run left out)"))
    S = Study(version, kept)
    fam = S.family()
    assert len(fam) == len(exp["family"]), (len(fam), len(exp["family"]))
    print(f"\n== Guide figure test: all {len(fam)} comparisons, gaps in percentage points (answers linking a directory)")
    for f, e in zip(fam, exp["family"]):
        assert f["name"] == e["name"], (f["name"], e["name"])
        print(f"\n{f['name']}")
        check("gap, three runs", f["gap"], e["gap"], pts)
        check("95% interval", f["ci"], e["ci"], rng)
        check(f"p, Benjamini-Hochberg across all {len(fam)} comparisons", f["p_bh_all"], e["p_bh_all"], p4)
        check("gap per run (A / B / C)", [x["gap"] for x in f["run"]], e["run_gaps"], runs3(pts))
        if "p_bh_run" in f["run"][0]:
            check("p per run, Benjamini-Hochberg within the run's planned family", [x["p_bh_run"] for x in f["run"]], e["p_bh_run"], runs3(p4))
            check("label (plan's decision rule)", f["label"], e["label"], same)
        if "both" in f:
            check("pairs: both / first only / second only / neither", (f["both"], f["only_a"], f["only_b"], f["neither"]), e["pairs"], same)
        check("passes the guide test in this version", f["eligible"], e["eligible"], same)
    print("\n== Shares for one assistant (test (c)), three runs")
    for pl in kept:
        for o, what in (("d", "linking a directory"), ("b", "linking a business or brand site"), ("l", "with at least one link")):
            f = S.platform(RUNS, pl, None, o); e = exp["shares"][f"{pl}/{o}"]
            print(f"\n{pl}: answers {what}")
            check("answers", f"{f['hits']} of {f['n']}", e["count"], same)
            check("share", f["share"], e["share"], pct)
            check("95% interval", f["ci"], e["ci"], rngp)
            check("design effect", f["deff"], e["deff"], k3)
            if e["run_shares"] is not None:
                check("share per run (A / B / C)", [S.platform([r], pl, None, o)["share"] for r in RUNS], e["run_shares"], runs3(pct))
            check("100% or 0% in every run", S.constant(pl, o), e["constant"], same)
    print("\n== Shares for a prompt category (average of the assistants' shares), three runs")
    for c in CATS:
        for o, what in (("d", "linking a directory"), ("b", "linking a business or brand site")):
            f = S.pooled(RUNS, S.idx(c), o); e = exp["cats"][f"{c}/{o}"]
            print(f"\n{c}: answers {what}")
            check("share", f["share"], e["share"], pct)
            check("95% interval", f["ci"], e["ci"], rngp)
            check("design effect", f["deff"], e["deff"], k3)
            if e["run_shares"] is not None:
                check("share per run (A / B / C)", [S.pooled([r], S.idx(c), o)["share"] for r in RUNS], e["run_shares"], runs3(pct))
    print("\n== Run-to-run agreement (Cohen's kappa, mean of the three run pairs; run pairs A-B / A-C / B-C)")
    for o, what in (("d", "directory"), ("b", "business or brand site"), ("l", "any link")):
        ks = S.kappas(o)
        for pl in kept:
            check(f"{pl}, {what}", ks[pl][0], exp["kappa"][pl][o]["mean"], k3)
            check(f"{pl}, {what}, run pairs", ks[pl][1], exp["kappa"][pl][o]["pairs"], runs3(k3))
    print(f"\n== Usable answers per assistant and run, and per category (plan section 5 floor: {FLOOR} of 84)")
    if version == "ii":
        # the 90% rule: an assistant under 90% usable answers in any run is left out of every run. Re-run answers only add
        # answers, and run C (the run that decides it) had no re-runs, so the rule can be applied from this folder.
        rule = [pl for pl in PLATFORMS if all(S.usable(r, pl) / len(PROMPTS) >= 0.90 for r in RUNS)]
        check("assistants kept by the 90% rule", rule, kept, same)
        for pl in PLATFORMS:
            if pl not in kept:
                print(f"  {pl}: usable per run (A / B / C) " + " / ".join(f"{S.usable(r, pl)}" for r in RUNS) + " of 336 (left out)")
    for pl in (PLATFORMS if version == "i" else kept):
        for r in RUNS:
            e = exp["coverage"][f"{pl}/{r}"]
            check(f"{pl}, run {r}: usable of 336", S.usable(r, pl), e["usable"], same)
            check(f"{pl}, run {r}: per category ({' / '.join(CATS)})", [S.usable(r, pl, c) for c in CATS], [e["by_category"][c] for c in CATS], same)
    under = [f"{pl} run {r} {c} {S.usable(r, pl, c)}" for pl in kept for r in RUNS for c in CATS if S.usable(r, pl, c) < FLOOR]
    print("  kept assistants under the floor: " + ("; ".join(under) if under else "none"))
    return S, fam


# ------------------------------------------------------------------------------------------------ published values
# The values OpenLens published: the study pipeline's results on the final domain map (14 Dec 2026), six decimals.
PUBLISHED = json.loads(r"""
{"i":{"kept":["ChatGPT","Perplexity","Google AI","Gemini"],"family":[{"name":"Urgent or low-cost vs Everyday and patient-fit (planned)","gap":-0.09869,"ci":[-0.18956,-0.005432],"p_bh_all":0.053443,"run_gaps":[-0.091821,-0.130809,-0.073186],"eligible":"no","p_bh_run":[0.048406,0.054347,0.182304],"label":"exploratory"},{"name":"Treatment named vs Everyday and patient-fit (planned)","gap":-0.112442,"ci":[-0.202971,-0.019193],"p_bh_all":0.029289,"run_gaps":[-0.130186,-0.110119,-0.096483],"eligible":"no","p_bh_run":[0.007675,0.077417,0.117594],"label":"exploratory"},{"name":"Perplexity vs ChatGPT, same prompts (planned)","gap":0.334677,"ci":[0.278635,0.39072],"p_bh_all":0.0,"run_gaps":[0.336364,0.336364,0.331325],"eligible":"yes (a)","p_bh_run":[0.0,0.0,0.0],"label":"supported","pairs":"(501, 369, 37, 85)"},{"name":"Everyday and patient-fit vs Insurer named","gap":-0.24622,"ci":[-0.328219,-0.159013],"p_bh_all":0.0,"run_gaps":[-0.256017,-0.244048,-0.238081],"eligible":"yes (b)"},{"name":"Treatment named vs Urgent or low-cost","gap":-0.013752,"ci":[-0.105407,0.078241],"p_bh_all":0.809563,"run_gaps":[-0.038365,0.02069,-0.023297],"eligible":"no"},{"name":"Treatment named vs Insurer named","gap":-0.358662,"ci":[-0.438809,-0.270327],"p_bh_all":0.0,"run_gaps":[-0.386204,-0.354167,-0.334564],"eligible":"yes (b)"},{"name":"Urgent or low-cost vs Insurer named","gap":-0.34491,"ci":[-0.425443,-0.256537],"p_bh_all":0.0,"run_gaps":[-0.347838,-0.374857,-0.311267],"eligible":"yes (b)"},{"name":"Urgent or low-cost vs Everyday and patient-fit, ChatGPT only","gap":-0.27381,"ci":[-0.407172,-0.123685],"p_bh_all":0.000839,"run_gaps":[-0.309524,-0.297619,-0.214286],"eligible":"no"},{"name":"Urgent or low-cost vs Everyday and patient-fit, Perplexity only","gap":-0.12779,"ci":[-0.22512,-0.030978],"p_bh_all":0.016589,"run_gaps":[-0.119048,-0.217441,-0.047619],"eligible":"no"},{"name":"Urgent or low-cost vs Everyday and patient-fit, Google AI only","gap":0.074299,"ci":[-0.031975,0.178475],"p_bh_all":0.197971,"run_gaps":[0.049383,0.087063,0.088207],"eligible":"no"},{"name":"Urgent or low-cost vs Everyday and patient-fit, Gemini only","gap":-0.06746,"ci":[-0.199495,0.067979],"p_bh_all":0.367189,"run_gaps":[0.011905,-0.095238,-0.119048],"eligible":"no"},{"name":"Treatment named vs Everyday and patient-fit, ChatGPT only","gap":-0.234127,"ci":[-0.370131,-0.0838],"p_bh_all":0.004776,"run_gaps":[-0.25,-0.214286,-0.238095],"eligible":"no"},{"name":"Treatment named vs Everyday and patient-fit, Perplexity only","gap":-0.130248,"ci":[-0.227985,-0.033059],"p_bh_all":0.016167,"run_gaps":[-0.142857,-0.142857,-0.105952],"eligible":"no"},{"name":"Treatment named vs Everyday and patient-fit, Google AI only","gap":0.009846,"ci":[-0.091003,0.110388],"p_bh_all":0.847931,"run_gaps":[0.014969,-0.02381,0.041447],"eligible":"no"},{"name":"Treatment named vs Everyday and patient-fit, Gemini only","gap":-0.095238,"ci":[-0.2254,0.03965],"p_bh_all":0.197971,"run_gaps":[-0.142857,-0.059524,-0.083333],"eligible":"no"},{"name":"ChatGPT vs Google AI, same prompts (paired)","gap":0.23922,"ci":[0.177278,0.301162],"p_bh_all":0.0,"run_gaps":[0.24,0.21791,0.261146],"eligible":"yes (b)","pairs":"(195, 339, 106, 334)"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.073413,"ci":[0.009403,0.137423],"p_bh_all":0.043997,"run_gaps":[0.130952,0.029762,0.059524],"eligible":"yes (b)","pairs":"(316, 235, 161, 296)"},{"name":"Perplexity vs Google AI, same prompts (paired)","gap":0.577244,"ci":[0.526919,0.627569],"p_bh_all":0.0,"run_gaps":[0.579937,0.559271,0.593548],"eligible":"yes (b)","pairs":"(271, 573, 20, 94)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.408266,"ci":[0.35378,0.462752],"p_bh_all":0.0,"run_gaps":[0.466667,0.366667,0.391566],"eligible":"yes (b)","pairs":"(435, 435, 30, 92)"},{"name":"Google AI vs Gemini, same prompts (paired)","gap":-0.164271,"ci":[-0.221804,-0.106738],"p_bh_all":0.0,"run_gaps":[-0.110769,-0.18806,-0.194268],"eligible":"yes (b)","pairs":"(186, 115, 275, 398)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.04086,"ci":[-0.010047,0.091468],"p_bh_all":0.152057,"run_gaps":[0.02556,0.052143,0.045288],"eligible":"no"}],"shares":{"ChatGPT/d":{"count":"551 of 1008","share":0.546627,"ci":[0.49345,0.598761],"deff":2.968561,"run_shares":[0.559524,0.541667,0.53869],"constant":false},"ChatGPT/b":{"count":"429 of 1008","share":0.425595,"ci":[0.355474,0.498843],"deff":5.631382,"run_shares":[0.4375,0.428571,0.410714],"constant":false},"ChatGPT/l":{"count":"771 of 1008","share":0.764881,"ci":[0.716446,0.807268],"deff":3.030133,"run_shares":null,"constant":false},"Perplexity/d":{"count":"870 of 992","share":0.877016,"ci":[0.840864,0.905875],"deff":2.522244,"run_shares":[0.887879,0.872727,0.870482],"constant":false},"Perplexity/b":{"count":"915 of 992","share":0.922379,"ci":[0.878032,0.951493],"deff":4.742368,"run_shares":[0.906061,0.933333,0.927711],"constant":false},"Perplexity/l":{"count":"991 of 992","share":0.998992,"ci":[0.994312,0.999822],"deff":1.0,"run_shares":null,"constant":false},"Google AI/d":{"count":"301 of 974","share":0.309035,"ci":[0.269885,0.351133],"deff":1.972215,"run_shares":[0.32,0.325373,0.280255],"constant":false},"Google AI/b":{"count":"345 of 974","share":0.354209,"ci":[0.314575,0.395953],"deff":1.847245,"run_shares":[0.366154,0.352239,0.343949],"constant":false},"Google AI/l":{"count":"535 of 974","share":0.549281,"ci":[0.495728,0.601716],"deff":2.908855,"run_shares":null,"constant":false},"Gemini/d":{"count":"477 of 1008","share":0.473214,"ci":[0.4242,0.522751],"deff":2.580929,"run_shares":[0.428571,0.511905,0.479167],"constant":false},"Gemini/b":{"count":"812 of 1008","share":0.805556,"ci":[0.77034,0.836517],"deff":1.83934,"run_shares":[0.770833,0.833333,0.8125],"constant":false},"Gemini/l":{"count":"917 of 1008","share":0.909722,"ci":[0.88871,0.927093],"deff":1.171385,"run_shares":null,"constant":false}},"cats":{"Everyday and patient-fit/d":{"share":0.542848,"ci":[0.476962,0.607269],"deff":4.516175,"run_shares":[0.540454,0.5625,0.524906]},"Everyday and patient-fit/b":{"share":0.606476,"ci":[0.536912,0.671975],"deff":5.051295,"run_shares":null},"Treatment named/d":{"share":0.430406,"ci":[0.366826,0.496368],"deff":4.512572,"run_shares":[0.410268,0.452381,0.428423]},"Treatment named/b":{"share":0.651526,"ci":[0.582727,0.714539],"deff":5.047145,"run_shares":null},"Urgent or low-cost/d":{"share":0.444158,"ci":[0.380144,0.51008],"deff":4.526983,"run_shares":[0.448633,0.431691,0.45172]},"Urgent or low-cost/b":{"share":0.632245,"ci":[0.563066,0.696377],"deff":5.063748,"run_shares":null},"Insurer named/d":{"share":0.789068,"ci":[0.730489,0.837743],"deff":4.487354,"run_shares":[0.796472,0.806548,0.762987]},"Insurer named/b":{"share":0.616679,"ci":[0.547185,0.681711],"deff":5.018088,"run_shares":null}},"kappa":{"ChatGPT":{"d":{"mean":0.379568,"pairs":[0.362725,0.333143,0.442836]},"b":{"mean":0.456345,"pairs":[0.472727,0.421613,0.474695]},"l":{"mean":0.337965,"pairs":[0.277008,0.360156,0.376731]}},"Perplexity":{"d":{"mean":0.30464,"pairs":[0.351654,0.266219,0.296045]},"b":{"mean":0.510439,"pairs":[0.487601,0.464664,0.579053]},"l":{"mean":0.333333,"pairs":[1.0,0.0,0.0]}},"Google AI":{"d":{"mean":0.208008,"pairs":[0.249476,0.132889,0.241658]},"b":{"mean":0.122578,"pairs":[0.041935,0.12274,0.20306]},"l":{"mean":0.245573,"pairs":[0.257911,0.196357,0.282451]}},"Gemini":{"d":{"mean":0.32913,"pairs":[0.240678,0.347305,0.399405]},"b":{"mean":0.120539,"pairs":[0.208075,0.082115,0.071429]},"l":{"mean":0.096729,"pairs":[0.095179,0.055249,0.139759]}}},"coverage":{"ChatGPT/A":{"usable":336,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":84}},"Perplexity/A":{"usable":330,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":78}},"Google AI/A":{"usable":325,"by_category":{"Everyday and patient-fit":81,"Treatment named":80,"Urgent or low-cost":81,"Insurer named":83}},"Gemini/A":{"usable":336,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":84}},"ChatGPT/B":{"usable":336,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":84}},"Perplexity/B":{"usable":330,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":83,"Insurer named":79}},"Google AI/B":{"usable":335,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":83,"Insurer named":84}},"Gemini/B":{"usable":336,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":84}},"ChatGPT/C":{"usable":336,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":84}},"Perplexity/C":{"usable":332,"by_category":{"Everyday and patient-fit":84,"Treatment named":80,"Urgent or low-cost":84,"Insurer named":84}},"Google AI/C":{"usable":314,"by_category":{"Everyday and patient-fit":76,"Treatment named":80,"Urgent or low-cost":81,"Insurer named":77}},"Gemini/C":{"usable":336,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":84}}}},"ii-90":{"kept":["Perplexity","Gemini"],"family":[{"name":"Urgent or low-cost vs Everyday and patient-fit (planned)","gap":-0.09454,"ci":[-0.205873,0.020042],"p_bh_all":0.141881,"run_gaps":[-0.052945,-0.141188,-0.086625],"eligible":"no","p_bh_run":[0.37215,0.101117,0.240339],"label":"exploratory"},{"name":"Treatment named vs Everyday and patient-fit (planned)","gap":-0.117505,"ci":[-0.228487,-0.002315],"p_bh_all":0.068532,"run_gaps":[-0.145509,-0.114478,-0.096805],"eligible":"no","p_bh_run":[0.034083,0.105674,0.240339],"label":"exploratory"},{"name":"Everyday and patient-fit vs Insurer named","gap":-0.230585,"ci":[-0.320124,-0.137872],"p_bh_all":6e-06,"run_gaps":[-0.24906,-0.226423,-0.218679],"eligible":"yes (b)"},{"name":"Treatment named vs Urgent or low-cost","gap":-0.022965,"ci":[-0.138816,0.093814],"p_bh_all":0.702658,"run_gaps":[-0.092564,0.02671,-0.010179],"eligible":"no"},{"name":"Treatment named vs Insurer named","gap":-0.34809,"ci":[-0.439489,-0.248726],"p_bh_all":0.0,"run_gaps":[-0.394569,-0.340901,-0.315484],"eligible":"yes (b)"},{"name":"Urgent or low-cost vs Insurer named","gap":-0.325125,"ci":[-0.416946,-0.226462],"p_bh_all":0.0,"run_gaps":[-0.302005,-0.367611,-0.305304],"eligible":"yes (b)"},{"name":"Urgent or low-cost vs Everyday and patient-fit, Perplexity only","gap":-0.131474,"ci":[-0.228527,-0.035108],"p_bh_all":0.014812,"run_gaps":[-0.119048,-0.217441,-0.058233],"eligible":"no"},{"name":"Urgent or low-cost vs Everyday and patient-fit, Gemini only","gap":-0.057607,"ci":[-0.203948,0.092397],"p_bh_all":0.498268,"run_gaps":[0.013158,-0.064935,-0.115018],"eligible":"no"},{"name":"Treatment named vs Everyday and patient-fit, Perplexity only","gap":-0.133932,"ci":[-0.231395,-0.037186],"p_bh_all":0.014812,"run_gaps":[-0.142857,-0.142857,-0.116566],"eligible":"no"},{"name":"Treatment named vs Everyday and patient-fit, Gemini only","gap":-0.101078,"ci":[-0.24422,0.048217],"p_bh_all":0.224222,"run_gaps":[-0.148161,-0.086099,-0.077043],"eligible":"no"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.375408,"ci":[0.318154,0.432662],"p_bh_all":0.0,"run_gaps":[0.422819,0.327815,0.376176],"eligible":"yes (b)","pairs":"(435, 375, 30, 79)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.072953,"ci":[0.011591,0.133576],"p_bh_all":0.033907,"run_gaps":[0.054825,0.101519,0.063091],"eligible":"yes (b)"}],"shares":{"Perplexity/d":{"count":"870 of 991","share":0.877901,"ci":[0.841763,0.906701],"deff":2.52942,"run_shares":[0.887879,0.872727,0.873112],"constant":false},"Perplexity/b":{"count":"915 of 991","share":0.92331,"ci":[0.878702,0.952402],"deff":4.816193,"run_shares":[0.906061,0.933333,0.930514],"constant":false},"Perplexity/l":{"count":"991 of 991","share":1.0,"ci":[0.996139,1.0],"deff":1.0,"run_shares":null,"constant":true},"Gemini/d":{"count":"477 of 933","share":0.511254,"ci":[0.457245,0.565002],"deff":2.854753,"run_shares":[0.475248,0.560261,0.498452],"constant":false},"Gemini/b":{"count":"810 of 933","share":0.868167,"ci":[0.835345,0.895267],"deff":1.902331,"run_shares":[0.851485,0.908795,0.845201],"constant":false},"Gemini/l":{"count":"911 of 933","share":0.97642,"ci":[0.964556,0.984377],"deff":1.0,"run_shares":null,"constant":false}},"cats":{"Everyday and patient-fit/d":{"share":0.688502,"ci":[0.606201,0.760402],"deff":3.582387,"run_shares":[0.667607,0.722944,0.674178]},"Everyday and patient-fit/b":{"share":0.884539,"ci":[0.809756,0.93238],"deff":4.583403,"run_shares":null},"Treatment named/d":{"share":0.570997,"ci":[0.486717,0.651352],"deff":3.560125,"run_shares":[0.522097,0.608466,0.577373]},"Treatment named/b":{"share":0.959617,"ci":[0.903249,0.983736],"deff":4.552512,"run_shares":null},"Urgent or low-cost/d":{"share":0.593962,"ci":[0.509558,0.673157],"deff":3.532298,"run_shares":[0.614662,0.581756,0.587553]},"Urgent or low-cost/b":{"share":0.913413,"ci":[0.844192,0.953572],"deff":4.513897,"run_shares":null},"Insurer named/d":{"share":0.919087,"ci":[0.860719,0.954294],"deff":3.565691,"run_shares":[0.916667,0.949367,0.892857]},"Insurer named/b":{"share":0.825726,"ci":[0.742351,0.886255],"deff":4.560234,"run_shares":null}},"kappa":{"Perplexity":{"d":{"mean":0.308693,"pairs":[0.351654,0.272149,0.302276]},"b":{"mean":0.519225,"pairs":[0.487601,0.475936,0.594138]},"l":{"mean":1.0,"pairs":[1.0,1.0,1.0]}},"Gemini":{"d":{"mean":0.386047,"pairs":[0.322694,0.387415,0.44803]},"b":{"mean":0.16049,"pairs":[0.282601,0.144384,0.054486]},"l":{"mean":-0.00759,"pairs":[0.0,-0.02277,0.0]}}},"coverage":{"ChatGPT/A":{"usable":305,"by_category":{"Everyday and patient-fit":79,"Treatment named":69,"Urgent or low-cost":75,"Insurer named":82}},"Perplexity/A":{"usable":330,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":78}},"Google AI/A":{"usable":304,"by_category":{"Everyday and patient-fit":74,"Treatment named":75,"Urgent or low-cost":75,"Insurer named":80}},"Gemini/A":{"usable":303,"by_category":{"Everyday and patient-fit":76,"Treatment named":73,"Urgent or low-cost":76,"Insurer named":78}},"ChatGPT/B":{"usable":336,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":84,"Insurer named":84}},"Perplexity/B":{"usable":330,"by_category":{"Everyday and patient-fit":84,"Treatment named":84,"Urgent or low-cost":83,"Insurer named":79}},"Google AI/B":{"usable":312,"by_category":{"Everyday and patient-fit":79,"Treatment named":77,"Urgent or low-cost":78,"Insurer named":78}},"Gemini/B":{"usable":307,"by_category":{"Everyday and patient-fit":77,"Treatment named":81,"Urgent or low-cost":70,"Insurer named":79}},"ChatGPT/C":{"usable":280,"by_category":{"Everyday and patient-fit":73,"Treatment named":52,"Urgent or low-cost":71,"Insurer named":84}},"Perplexity/C":{"usable":331,"by_category":{"Everyday and patient-fit":83,"Treatment named":80,"Urgent or low-cost":84,"Insurer named":84}},"Google AI/C":{"usable":198,"by_category":{"Everyday and patient-fit":38,"Treatment named":40,"Urgent or low-cost":43,"Insurer named":77}},"Gemini/C":{"usable":323,"by_category":{"Everyday and patient-fit":81,"Treatment named":79,"Urgent or low-cost":79,"Insurer named":84}}}}}
""")

# The guide figures that passed the guide test in all three versions (publish-ready), in the direction the guides print them.
GUIDE = [("D4", "Insurer named minus everyday and patient-fit", "Everyday and patient-fit vs Insurer named", -1, 0.246, (0.159, 0.328)),
         ("D5", "Insurer named minus treatment named", "Treatment named vs Insurer named", -1, 0.359, (0.270, 0.439)),
         ("D6", "Insurer named minus urgent or low-cost", "Urgent or low-cost vs Insurer named", -1, 0.345, (0.257, 0.425)),
         ("P6", "Perplexity minus Gemini, same prompts", "Perplexity vs Gemini, same prompts (paired)", 1, 0.408, (0.354, 0.463))]

if __name__ == "__main__":
    print("\n\nVersion (i) is the main analysis. Version (ii) leaves out the answers never read for intent")
    print("(outcome answer_not_read_for_intent); this folder re-computes it with assistants re-chosen by the 90% rule.")
    S1, fam1 = report("i", PUBLISHED["i"]["kept"], PUBLISHED["i"])
    report("ii", PUBLISHED["ii-90"]["kept"], PUBLISHED["ii-90"])
    print("\n######## Guide figures as the guides print them (version (i); one decimal)")
    byname = {f["name"]: f for f in fam1}
    for fid, label, name, sg, val, ci in GUIDE:
        f = byname[name]; lo, hi = sorted(sg * x for x in f["ci"])
        print(f"\n{fid} {label}")
        check("gap and 95% interval, points", f"{100 * sg * f['gap']:+.1f} ({100 * lo:+.1f} to {100 * hi:+.1f})",
              f"{100 * val:+.1f} ({100 * ci[0]:+.1f} to {100 * ci[1]:+.1f})", same)
    p9 = S1.platform(RUNS, "Perplexity", None, "b")
    print("\nP9 Perplexity (Agent API): answers linking a business or brand site")
    check("share and 95% interval", f"{100 * p9['share']:.1f}% ({100 * p9['ci'][0]:.1f}% to {100 * p9['ci'][1]:.1f}%), {p9['hits']} of {p9['n']}",
          "92.2% (87.8% to 95.1%), 915 of 992", same)
    check("run-to-run kappa on the same outcome", f"{S1.kappas('b')['Perplexity'][0]:.2f}", "0.51", same)
    n_ok = sum(checks)
    print(f"\n{n_ok} of {len(checks)} figures match the published values.")
    sys.exit(0 if n_ok == len(checks) else 1)
