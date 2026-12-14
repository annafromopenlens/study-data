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
{"i":{"kept":["ChatGPT","Perplexity","Google AI","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.118313,"ci":[-0.195506,-0.039065],"p_bh_all":0.009018,"run_gaps":[-0.15051,-0.098813,-0.105667],"eligible":"no","p_bh_run":[0.000663,0.061334,0.046344],"label":"exploratory"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.089175,"ci":[-0.166241,-0.01061],"p_bh_all":0.049821,"run_gaps":[-0.1142,-0.063917,-0.089983],"eligible":"no","p_bh_run":[0.007075,0.181073,0.065585],"label":"exploratory"},{"name":"ChatGPT vs Perplexity, same prompts (planned)","gap":-0.192699,"ci":[-0.254806,-0.130593],"p_bh_all":0.0,"run_gaps":[-0.161954,-0.212121,-0.203562],"eligible":"yes (a)","p_bh_run":[6.4e-05,0.0,4e-06],"label":"supported","pairs":"(597, 126, 353, 102)"},{"name":"Financial planning vs Advisor for a client group","gap":0.037363,"ci":[-0.039453,0.113584],"p_bh_all":0.447794,"run_gaps":[0.063008,0.0175,0.031596],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":0.029138,"ci":[-0.0518,0.109529],"p_bh_all":0.59528,"run_gaps":[0.03631,0.034896,0.015683],"eligible":"no"},{"name":"Wealth management vs Advisor for a client group","gap":-0.051812,"ci":[-0.13037,0.027646],"p_bh_all":0.302792,"run_gaps":[-0.051191,-0.046417,-0.058387],"eligible":"no"},{"name":"Tax and accounting vs Advisor for a client group","gap":-0.08095,"ci":[-0.159633,-0.000817],"p_bh_all":0.077176,"run_gaps":[-0.087502,-0.081313,-0.07407],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, ChatGPT only","gap":-0.333333,"ci":[-0.456049,-0.192255],"p_bh_all":2.3e-05,"run_gaps":[-0.38,-0.28,-0.34],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.020761,"ci":[-0.114065,0.071888],"p_bh_all":0.755567,"run_gaps":[-0.04,-0.02,-0.002449],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Google AI only","gap":0.007508,"ci":[-0.106121,0.120886],"p_bh_all":0.943069,"run_gaps":[-0.062041,0.054747,0.029782],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.126667,"ci":[-0.224131,-0.025644],"p_bh_all":0.032639,"run_gaps":[-0.12,-0.15,-0.11],"eligible":"no"},{"name":"Wealth management vs Financial planning, ChatGPT only","gap":0.066111,"ci":[-0.065143,0.193698],"p_bh_all":0.447794,"run_gaps":[-0.030833,0.129583,0.099583],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.234312,"ci":[-0.346026,-0.11667],"p_bh_all":0.000484,"run_gaps":[-0.219278,-0.24,-0.244583],"eligible":"no"},{"name":"Wealth management vs Financial planning, Google AI only","gap":-0.010204,"ci":[-0.123915,0.103881],"p_bh_all":0.943069,"run_gaps":[-0.066687,0.044747,-0.009984],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.178294,"ci":[-0.275396,-0.076051],"p_bh_all":0.002231,"run_gaps":[-0.14,-0.19,-0.204949],"eligible":"no"},{"name":"ChatGPT vs Google AI, same prompts (paired)","gap":0.069113,"ci":[0.00433,0.133895],"p_bh_all":0.077176,"run_gaps":[0.079487,0.063452,0.064433],"eligible":"no","pairs":"(384, 334, 253, 201)"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.003367,"ci":[-0.056146,0.06288],"p_bh_all":0.94651,"run_gaps":[0.083333,-0.015152,-0.058081],"eligible":"no","pairs":"(457, 271, 267, 193)"},{"name":"Perplexity vs Google AI, same prompts (paired)","gap":0.263925,"ci":[0.206248,0.321601],"p_bh_all":0.0,"run_gaps":[0.242188,0.273869,0.275325],"eligible":"yes (b)","pairs":"(523, 417, 109, 118)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.201014,"ci":[0.147184,0.254843],"p_bh_all":0.0,"run_gaps":[0.253846,0.1975,0.152284],"eligible":"yes (b)","pairs":"(601, 355, 117, 111)"},{"name":"Google AI vs Gemini, same prompts (paired)","gap":-0.064352,"ci":[-0.117905,-0.010799],"p_bh_all":0.043163,"run_gaps":[0.007614,-0.080402,-0.120823],"eligible":"no","pairs":"(400, 242, 318, 221)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.068502,"ci":[0.024666,0.11197],"p_bh_all":0.006582,"run_gaps":[0.067129,0.062392,0.076219],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","d","linking a directory"],["ChatGPT","b","linking a business or brand site"],["ChatGPT","l","with at least one link"],["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Google AI","d","linking a directory"],["Google AI","b","linking a business or brand site"],["Google AI","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"ChatGPT/d":{"count":"728 of 1188","share":0.612795,"ci":[0.562607,0.660697],"deff":3.165492,"constant":false,"run_shares":[0.643939,0.611111,0.583333]},"ChatGPT/b":{"count":"610 of 1188","share":0.513468,"ci":[0.457792,0.568812],"deff":3.862143,"constant":false},"ChatGPT/l":{"count":"977 of 1188","share":0.822391,"ci":[0.786007,0.85374],"deff":2.43396,"constant":false},"Perplexity/d":{"count":"956 of 1184","share":0.807432,"ci":[0.763511,0.844854],"deff":3.292982,"constant":false,"run_shares":[0.807692,0.825,0.78934]},"Perplexity/b":{"count":"965 of 1184","share":0.815034,"ci":[0.770074,0.852882],"deff":3.518714,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.998311,"ci":[0.993862,0.999537],"deff":1.0,"constant":false},"Google AI/d":{"count":"642 of 1181","share":0.543607,"ci":[0.488585,0.597586],"deff":3.72496,"constant":false,"run_shares":[0.563452,0.550251,0.51671]},"Google AI/b":{"count":"589 of 1181","share":0.49873,"ci":[0.460032,0.537443],"deff":1.853386,"constant":false},"Google AI/l":{"count":"919 of 1181","share":0.778154,"ci":[0.730514,0.819453],"deff":3.544269,"constant":false},"Gemini/d":{"count":"730 of 1199","share":0.608841,"ci":[0.5723,0.6442],"deff":1.702582,"constant":false,"run_shares":[0.56,0.6275,0.639098]},"Gemini/b":{"count":"867 of 1199","share":0.723103,"ci":[0.663072,0.77605],"deff":5.0346,"constant":false},"Gemini/l":{"count":"1100 of 1199","share":0.917431,"ci":[0.894936,0.935457],"deff":1.679797,"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.326482,"pairs":[0.303957,0.289125,0.386364]},"b":{"mean":0.420807,"pairs":[0.429933,0.443038,0.38945]},"l":{"mean":0.338316,"pairs":[0.322099,0.367213,0.325635]}},"Perplexity":{"d":{"mean":0.435817,"pairs":[0.460829,0.448594,0.398026]},"b":{"mean":0.430286,"pairs":[0.346088,0.421629,0.523142]},"l":{"mean":-0.000857,"pairs":[-0.002571,0.0,0.0]}},"Google AI":{"d":{"mean":0.16449,"pairs":[0.151784,0.186926,0.154761]},"b":{"mean":0.129539,"pairs":[0.122655,0.101748,0.164214]},"l":{"mean":0.287582,"pairs":[0.264206,0.253584,0.344956]}},"Gemini":{"d":{"mean":0.168048,"pairs":[0.179905,0.170823,0.153416]},"b":{"mean":0.196218,"pairs":[0.169742,0.19647,0.222442]},"l":{"mean":0.04087,"pairs":[0.024081,0.03496,0.063569]}}},"decision":{"tax_vs_planning":"exploratory","wealth_vs_planning":"exploratory","paired":"supported"},"coverage":{"ChatGPT":{"A":396,"B":396,"C":396},"Perplexity":{"A":390,"B":400,"C":394},"Google AI":{"A":394,"B":398,"C":389},"Gemini":{"A":400,"B":400,"C":399}},"no_overview":6,"top":{"ChatGPT":[["adviserinfo.sec.gov",339],["wellspent.co",199],["google.com",112],["napfa.org",106],["feeonlynetwork.com",58],["brokercheck.finra.org",45]],"Perplexity":[["wealthtender.com",341],["thumbtack.com",110],["feeonlynetwork.com",91],["napfa.org",82],["advisor.guide",81],["yelp.com",73]]}},"ii":{"kept":["ChatGPT","Perplexity","Google AI","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.124068,"ci":[-0.200675,-0.045371],"p_bh_all":0.005274,"run_gaps":[-0.15051,-0.098813,-0.122084],"eligible":"no","p_bh_run":[0.000663,0.061334,0.011253],"label":"exploratory"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.103102,"ci":[-0.179534,-0.024996],"p_bh_all":0.020294,"run_gaps":[-0.1142,-0.063917,-0.145564],"eligible":"no","p_bh_run":[0.007075,0.181073,0.005393],"label":"exploratory"},{"name":"ChatGPT vs Perplexity, same prompts (planned)","gap":-0.158088,"ci":[-0.21975,-0.096426],"p_bh_all":1.1e-05,"run_gaps":[-0.161954,-0.212121,-0.082508],"eligible":"no","p_bh_run":[6.4e-05,0.0,0.06395],"label":"exploratory","pairs":"(577, 124, 296, 91)"},{"name":"Financial planning vs Advisor for a client group","gap":0.050976,"ci":[-0.024994,0.126147],"p_bh_all":0.322641,"run_gaps":[0.063008,0.0175,0.088379],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":0.020966,"ci":[-0.060373,0.1019],"p_bh_all":0.735766,"run_gaps":[0.03631,0.034896,-0.02348],"eligible":"no"},{"name":"Wealth management vs Advisor for a client group","gap":-0.052126,"ci":[-0.13083,0.02745],"p_bh_all":0.322641,"run_gaps":[-0.051191,-0.046417,-0.057185],"eligible":"no"},{"name":"Tax and accounting vs Advisor for a client group","gap":-0.073092,"ci":[-0.151966,0.007063],"p_bh_all":0.141283,"run_gaps":[-0.087502,-0.081313,-0.033705],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, ChatGPT only","gap":-0.343134,"ci":[-0.464746,-0.202812],"p_bh_all":1.1e-05,"run_gaps":[-0.38,-0.28,-0.372157],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.020761,"ci":[-0.114065,0.071888],"p_bh_all":0.735766,"run_gaps":[-0.04,-0.02,-0.002449],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Google AI only","gap":0.006992,"ci":[-0.106754,0.120561],"p_bh_all":0.950398,"run_gaps":[-0.062041,0.054747,0.037467],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.139371,"ci":[-0.239114,-0.035446],"p_bh_all":0.020015,"run_gaps":[-0.12,-0.15,-0.151196],"eligible":"no"},{"name":"Wealth management vs Financial planning, ChatGPT only","gap":0.028062,"ci":[-0.098932,0.153008],"p_bh_all":0.735766,"run_gaps":[-0.030833,0.129583,-0.025455],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.234312,"ci":[-0.346026,-0.11667],"p_bh_all":0.000484,"run_gaps":[-0.219278,-0.24,-0.244583],"eligible":"no"},{"name":"Wealth management vs Financial planning, Google AI only","gap":-0.030925,"ci":[-0.144905,0.084299],"p_bh_all":0.735766,"run_gaps":[-0.066687,0.044747,-0.116959],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.175235,"ci":[-0.275263,-0.069909],"p_bh_all":0.00335,"run_gaps":[-0.14,-0.19,-0.195259],"eligible":"no"},{"name":"ChatGPT vs Google AI, same prompts (paired)","gap":0.028037,"ci":[-0.03728,0.093354],"p_bh_all":0.661929,"run_gaps":[0.079487,0.063452,-0.162011],"eligible":"no","pairs":"(370, 243, 216, 134)"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.024052,"ci":[-0.035413,0.083517],"p_bh_all":0.679,"run_gaps":[0.083333,-0.015152,-0.00346],"eligible":"no","pairs":"(446, 248, 222, 165)"},{"name":"Perplexity vs Google AI, same prompts (paired)","gap":0.192913,"ci":[0.134665,0.251162],"p_bh_all":0.0,"run_gaps":[0.242188,0.273869,-0.025641],"eligible":"no","pairs":"(523, 305, 109, 79)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.188793,"ci":[0.134474,0.243112],"p_bh_all":0.0,"run_gaps":[0.253846,0.1975,0.110811],"eligible":"yes (b)","pairs":"(601, 336, 117, 106)"},{"name":"Google AI vs Gemini, same prompts (paired)","gap":-0.000986,"ci":[-0.056265,0.054292],"p_bh_all":1.0,"run_gaps":[0.007614,-0.080402,0.126126],"eligible":"no","pairs":"(400, 228, 229, 157)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.074283,"ci":[0.030504,0.117661],"p_bh_all":0.003098,"run_gaps":[0.067129,0.062392,0.101938],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","d","linking a directory"],["ChatGPT","b","linking a business or brand site"],["ChatGPT","l","with at least one link"],["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Google AI","d","linking a directory"],["Google AI","b","linking a business or brand site"],["Google AI","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"ChatGPT/d":{"count":"706 of 1097","share":0.643573,"ci":[0.593968,0.690279],"deff":2.913729,"constant":false,"run_shares":[0.643939,0.611111,0.685246]},"ChatGPT/b":{"count":"610 of 1097","share":0.556062,"ci":[0.501159,0.609629],"deff":3.443239,"constant":false},"ChatGPT/l":{"count":"952 of 1097","share":0.867821,"ci":[0.835834,0.894364],"deff":2.129447,"constant":false},"Perplexity/d":{"count":"956 of 1184","share":0.807432,"ci":[0.763511,0.844854],"deff":3.292982,"constant":false,"run_shares":[0.807692,0.825,0.78934]},"Perplexity/b":{"count":"965 of 1184","share":0.815034,"ci":[0.770074,0.852882],"deff":3.518714,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.998311,"ci":[0.993862,0.999537],"deff":1.0,"constant":false},"Google AI/d":{"count":"642 of 1030","share":0.623301,"ci":[0.567504,0.676009],"deff":3.401025,"constant":false,"run_shares":[0.563452,0.550251,0.844538]},"Google AI/b":{"count":"589 of 1030","share":0.571845,"ci":[0.530291,0.612409],"deff":1.858691,"constant":false},"Google AI/l":{"count":"864 of 1030","share":0.838835,"ci":[0.798149,0.872629],"deff":2.754922,"constant":false},"Gemini/d":{"count":"730 of 1175","share":0.621277,"ci":[0.582374,0.658679],"deff":1.9033,"constant":false,"run_shares":[0.56,0.6275,0.68]},"Gemini/b":{"count":"867 of 1175","share":0.737872,"ci":[0.676517,0.791182],"deff":5.261506,"constant":false},"Gemini/l":{"count":"1088 of 1175","share":0.925957,"ci":[0.901861,0.944502],"deff":2.00664,"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.29769,"pairs":[0.303957,0.272971,0.316143]},"b":{"mean":0.39676,"pairs":[0.429933,0.40678,0.353568]},"l":{"mean":0.222867,"pairs":[0.322099,0.261501,0.085]}},"Perplexity":{"d":{"mean":0.435817,"pairs":[0.460829,0.448594,0.398026]},"b":{"mean":0.430286,"pairs":[0.346088,0.421629,0.523142]},"l":{"mean":-0.000857,"pairs":[-0.002571,0.0,0.0]}},"Google AI":{"d":{"mean":0.15506,"pairs":[0.151784,0.158723,0.154673]},"b":{"mean":0.140253,"pairs":[0.122655,0.129789,0.168314]},"l":{"mean":0.120967,"pairs":[0.264206,0.047676,0.051018]}},"Gemini":{"d":{"mean":0.175725,"pairs":[0.179905,0.180602,0.166667]},"b":{"mean":0.205176,"pairs":[0.169742,0.20755,0.238235]},"l":{"mean":0.008027,"pairs":[0.024081,0.0,0.0]}}},"decision":{"tax_vs_planning":"exploratory","wealth_vs_planning":"exploratory","paired":"exploratory"}},"i-noG":{"kept":["ChatGPT","Perplexity","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.160254,"ci":[-0.246917,-0.070054],"p_bh_all":0.001618,"run_gaps":[-0.18,-0.15,-0.150816],"eligible":"yes (a)","p_bh_run":[0.000754,0.009048,0.005885],"label":"supported"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.115498,"ci":[-0.201789,-0.026814],"p_bh_all":0.018974,"run_gaps":[-0.130037,-0.100139,-0.11665],"eligible":"no","p_bh_run":[0.010379,0.061062,0.024094],"label":"exploratory"},{"name":"ChatGPT vs Perplexity, same prompts (planned)","gap":-0.192699,"ci":[-0.254806,-0.130593],"p_bh_all":0.0,"run_gaps":[-0.161954,-0.212121,-0.203562],"eligible":"yes (a)","p_bh_run":[6.4e-05,0.0,4e-06],"label":"supported","pairs":"(597, 126, 353, 102)"},{"name":"Financial planning vs Advisor for a client group","gap":0.040747,"ci":[-0.044331,0.125082],"p_bh_all":0.399955,"run_gaps":[0.075771,0.023333,0.023333],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":0.044755,"ci":[-0.048786,0.137186],"p_bh_all":0.399955,"run_gaps":[0.049963,0.049861,0.034166],"eligible":"no"},{"name":"Wealth management vs Advisor for a client group","gap":-0.074751,"ci":[-0.163365,0.0155],"p_bh_all":0.152282,"run_gaps":[-0.054267,-0.076806,-0.093316],"eligible":"no"},{"name":"Tax and accounting vs Advisor for a client group","gap":-0.119506,"ci":[-0.208483,-0.027767],"p_bh_all":0.018974,"run_gaps":[-0.104229,-0.126667,-0.127483],"eligible":"yes (b)"},{"name":"Tax and accounting vs Financial planning, ChatGPT only","gap":-0.333333,"ci":[-0.456049,-0.192255],"p_bh_all":2.4e-05,"run_gaps":[-0.38,-0.28,-0.34],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.020761,"ci":[-0.114065,0.071888],"p_bh_all":0.690804,"run_gaps":[-0.04,-0.02,-0.002449],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.126667,"ci":[-0.224131,-0.025644],"p_bh_all":0.022381,"run_gaps":[-0.12,-0.15,-0.11],"eligible":"no"},{"name":"Wealth management vs Financial planning, ChatGPT only","gap":0.066111,"ci":[-0.065143,0.193698],"p_bh_all":0.399955,"run_gaps":[-0.030833,0.129583,0.099583],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.234312,"ci":[-0.346026,-0.11667],"p_bh_all":0.000461,"run_gaps":[-0.219278,-0.24,-0.244583],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.178294,"ci":[-0.275396,-0.076051],"p_bh_all":0.0017,"run_gaps":[-0.14,-0.19,-0.204949],"eligible":"no"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.003367,"ci":[-0.056146,0.06288],"p_bh_all":0.94651,"run_gaps":[0.083333,-0.015152,-0.058081],"eligible":"no","pairs":"(457, 271, 267, 193)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.201014,"ci":[0.147184,0.254843],"p_bh_all":0.0,"run_gaps":[0.253846,0.1975,0.152284],"eligible":"yes (b)","pairs":"(601, 355, 117, 111)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.065161,"ci":[0.015511,0.114368],"p_bh_all":0.018974,"run_gaps":[0.064338,0.064764,0.066521],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","d","linking a directory"],["ChatGPT","b","linking a business or brand site"],["ChatGPT","l","with at least one link"],["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"ChatGPT/d":{"count":"728 of 1188","share":0.612795,"ci":[0.562607,0.660697],"deff":3.165492,"constant":false,"run_shares":[0.643939,0.611111,0.583333]},"ChatGPT/b":{"count":"610 of 1188","share":0.513468,"ci":[0.457792,0.568812],"deff":3.862143,"constant":false},"ChatGPT/l":{"count":"977 of 1188","share":0.822391,"ci":[0.786007,0.85374],"deff":2.43396,"constant":false},"Perplexity/d":{"count":"956 of 1184","share":0.807432,"ci":[0.763511,0.844854],"deff":3.292982,"constant":false,"run_shares":[0.807692,0.825,0.78934]},"Perplexity/b":{"count":"965 of 1184","share":0.815034,"ci":[0.770074,0.852882],"deff":3.518714,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.998311,"ci":[0.993862,0.999537],"deff":1.0,"constant":false},"Gemini/d":{"count":"730 of 1199","share":0.608841,"ci":[0.5723,0.6442],"deff":1.702582,"constant":false,"run_shares":[0.56,0.6275,0.639098]},"Gemini/b":{"count":"867 of 1199","share":0.723103,"ci":[0.663072,0.77605],"deff":5.0346,"constant":false},"Gemini/l":{"count":"1100 of 1199","share":0.917431,"ci":[0.894936,0.935457],"deff":1.679797,"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.326482,"pairs":[0.303957,0.289125,0.386364]},"b":{"mean":0.420807,"pairs":[0.429933,0.443038,0.38945]},"l":{"mean":0.338316,"pairs":[0.322099,0.367213,0.325635]}},"Perplexity":{"d":{"mean":0.435817,"pairs":[0.460829,0.448594,0.398026]},"b":{"mean":0.430286,"pairs":[0.346088,0.421629,0.523142]},"l":{"mean":-0.000857,"pairs":[-0.002571,0.0,0.0]}},"Gemini":{"d":{"mean":0.168048,"pairs":[0.179905,0.170823,0.153416]},"b":{"mean":0.196218,"pairs":[0.169742,0.19647,0.222442]},"l":{"mean":0.04087,"pairs":[0.024081,0.03496,0.063569]}}},"decision":{"tax_vs_planning":"supported","wealth_vs_planning":"exploratory","paired":"supported"}},"ii-noG":{"kept":["ChatGPT","Perplexity","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.167755,"ci":[-0.254108,-0.077774],"p_bh_all":0.00085,"run_gaps":[-0.18,-0.15,-0.175267],"eligible":"yes (a)","p_bh_run":[0.000754,0.009048,0.002608],"label":"supported"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.127161,"ci":[-0.213121,-0.038648],"p_bh_all":0.010071,"run_gaps":[-0.130037,-0.100139,-0.155099],"eligible":"no","p_bh_run":[0.010379,0.061062,0.004517],"label":"exploratory"},{"name":"ChatGPT vs Perplexity, same prompts (planned)","gap":-0.158088,"ci":[-0.21975,-0.096426],"p_bh_all":1.1e-05,"run_gaps":[-0.161954,-0.212121,-0.082508],"eligible":"no","p_bh_run":[6.4e-05,0.0,0.06395],"label":"exploratory","pairs":"(577, 124, 296, 91)"},{"name":"Financial planning vs Advisor for a client group","gap":0.056677,"ci":[-0.028067,0.140373],"p_bh_all":0.252794,"run_gaps":[0.075771,0.023333,0.07948],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":0.040594,"ci":[-0.053682,0.133834],"p_bh_all":0.492788,"run_gaps":[0.049963,0.049861,0.020168],"eligible":"no"},{"name":"Wealth management vs Advisor for a client group","gap":-0.070484,"ci":[-0.159775,0.020301],"p_bh_all":0.186697,"run_gaps":[-0.054267,-0.076806,-0.075619],"eligible":"no"},{"name":"Tax and accounting vs Advisor for a client group","gap":-0.111078,"ci":[-0.200748,-0.018861],"p_bh_all":0.029143,"run_gaps":[-0.104229,-0.126667,-0.095787],"eligible":"yes (b)"},{"name":"Tax and accounting vs Financial planning, ChatGPT only","gap":-0.343134,"ci":[-0.464746,-0.202812],"p_bh_all":1.1e-05,"run_gaps":[-0.38,-0.28,-0.372157],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.020761,"ci":[-0.114065,0.071888],"p_bh_all":0.665693,"run_gaps":[-0.04,-0.02,-0.002449],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.139371,"ci":[-0.239114,-0.035446],"p_bh_all":0.01525,"run_gaps":[-0.12,-0.15,-0.151196],"eligible":"no"},{"name":"Wealth management vs Financial planning, ChatGPT only","gap":0.028062,"ci":[-0.098932,0.153008],"p_bh_all":0.665693,"run_gaps":[-0.030833,0.129583,-0.025455],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.234312,"ci":[-0.346026,-0.11667],"p_bh_all":0.000461,"run_gaps":[-0.219278,-0.24,-0.244583],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.175235,"ci":[-0.275263,-0.069909],"p_bh_all":0.002978,"run_gaps":[-0.14,-0.19,-0.195259],"eligible":"no"},{"name":"ChatGPT vs Gemini, same prompts (paired)","gap":0.024052,"ci":[-0.035413,0.083517],"p_bh_all":0.554286,"run_gaps":[0.083333,-0.015152,-0.00346],"eligible":"no","pairs":"(446, 248, 222, 165)"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.188793,"ci":[0.134474,0.243112],"p_bh_all":0.0,"run_gaps":[0.253846,0.1975,0.110811],"eligible":"yes (b)","pairs":"(601, 336, 117, 106)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.071202,"ci":[0.02145,0.120453],"p_bh_all":0.010071,"run_gaps":[0.064338,0.064764,0.091259],"eligible":"yes (b)"}],"shares_spec":[["ChatGPT","d","linking a directory"],["ChatGPT","b","linking a business or brand site"],["ChatGPT","l","with at least one link"],["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"ChatGPT/d":{"count":"706 of 1097","share":0.643573,"ci":[0.593968,0.690279],"deff":2.913729,"constant":false,"run_shares":[0.643939,0.611111,0.685246]},"ChatGPT/b":{"count":"610 of 1097","share":0.556062,"ci":[0.501159,0.609629],"deff":3.443239,"constant":false},"ChatGPT/l":{"count":"952 of 1097","share":0.867821,"ci":[0.835834,0.894364],"deff":2.129447,"constant":false},"Perplexity/d":{"count":"956 of 1184","share":0.807432,"ci":[0.763511,0.844854],"deff":3.292982,"constant":false,"run_shares":[0.807692,0.825,0.78934]},"Perplexity/b":{"count":"965 of 1184","share":0.815034,"ci":[0.770074,0.852882],"deff":3.518714,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.998311,"ci":[0.993862,0.999537],"deff":1.0,"constant":false},"Gemini/d":{"count":"730 of 1175","share":0.621277,"ci":[0.582374,0.658679],"deff":1.9033,"constant":false,"run_shares":[0.56,0.6275,0.68]},"Gemini/b":{"count":"867 of 1175","share":0.737872,"ci":[0.676517,0.791182],"deff":5.261506,"constant":false},"Gemini/l":{"count":"1088 of 1175","share":0.925957,"ci":[0.901861,0.944502],"deff":2.00664,"constant":false}},"kappa":{"ChatGPT":{"d":{"mean":0.29769,"pairs":[0.303957,0.272971,0.316143]},"b":{"mean":0.39676,"pairs":[0.429933,0.40678,0.353568]},"l":{"mean":0.222867,"pairs":[0.322099,0.261501,0.085]}},"Perplexity":{"d":{"mean":0.435817,"pairs":[0.460829,0.448594,0.398026]},"b":{"mean":0.430286,"pairs":[0.346088,0.421629,0.523142]},"l":{"mean":-0.000857,"pairs":[-0.002571,0.0,0.0]}},"Gemini":{"d":{"mean":0.175725,"pairs":[0.179905,0.180602,0.166667]},"b":{"mean":0.205176,"pairs":[0.169742,0.20755,0.238235]},"l":{"mean":0.008027,"pairs":[0.024081,0.0,0.0]}}},"decision":{"tax_vs_planning":"supported","wealth_vs_planning":"exploratory","paired":"exploratory"}},"ii-PG":{"kept":["Perplexity","Gemini"],"family":[{"name":"Tax and accounting vs Financial planning (planned)","gap":-0.080066,"ci":[-0.163789,0.005029],"p_bh_all":0.077706,"run_gaps":[-0.08,-0.085,-0.076822],"eligible":"no","p_bh_run":[0.126229,0.128823,0.11267],"label":"exploratory"},{"name":"Wealth management vs Financial planning (planned)","gap":-0.204773,"ci":[-0.291601,-0.113476],"p_bh_all":4.9e-05,"run_gaps":[-0.179639,-0.215,-0.219921],"eligible":"yes (a)","p_bh_run":[0.002219,0.000897,8.5e-05],"label":"supported"},{"name":"Financial planning vs Advisor for a client group","gap":0.086503,"ci":[0.000953,0.170577],"p_bh_all":0.062934,"run_gaps":[0.088656,0.115,0.056304],"eligible":"no"},{"name":"Wealth management vs Tax and accounting","gap":-0.124708,"ci":[-0.216687,-0.02971],"p_bh_all":0.017263,"run_gaps":[-0.099639,-0.13,-0.143099],"eligible":"yes (b)"},{"name":"Wealth management vs Advisor for a client group","gap":-0.118271,"ci":[-0.21067,-0.022963],"p_bh_all":0.022487,"run_gaps":[-0.090983,-0.1,-0.163617],"eligible":"yes (b)"},{"name":"Tax and accounting vs Advisor for a client group","gap":0.006437,"ci":[-0.083052,0.095821],"p_bh_all":0.888387,"run_gaps":[0.008656,0.03,-0.020519],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Perplexity only","gap":-0.020761,"ci":[-0.114065,0.071888],"p_bh_all":0.706504,"run_gaps":[-0.04,-0.02,-0.002449],"eligible":"no"},{"name":"Tax and accounting vs Financial planning, Gemini only","gap":-0.139371,"ci":[-0.239114,-0.035446],"p_bh_all":0.017156,"run_gaps":[-0.12,-0.15,-0.151196],"eligible":"no"},{"name":"Wealth management vs Financial planning, Perplexity only","gap":-0.234312,"ci":[-0.346026,-0.11667],"p_bh_all":0.000345,"run_gaps":[-0.219278,-0.24,-0.244583],"eligible":"no"},{"name":"Wealth management vs Financial planning, Gemini only","gap":-0.175235,"ci":[-0.275263,-0.069909],"p_bh_all":0.00268,"run_gaps":[-0.14,-0.19,-0.195259],"eligible":"no"},{"name":"Perplexity vs Gemini, same prompts (paired)","gap":0.188793,"ci":[0.134474,0.243112],"p_bh_all":0.0,"run_gaps":[0.253846,0.1975,0.110811],"eligible":"yes (b)","pairs":"(601, 336, 117, 106)"},{"name":"'with good reviews' vs 'best' phrasing (all categories)","gap":0.142964,"ci":[0.091572,0.19335],"p_bh_all":0.0,"run_gaps":[0.144487,0.1325,0.153266],"eligible":"yes (b)"}],"shares_spec":[["Perplexity","d","linking a directory"],["Perplexity","b","linking a business or brand site"],["Perplexity","l","with at least one link"],["Gemini","d","linking a directory"],["Gemini","b","linking a business or brand site"],["Gemini","l","with at least one link"]],"shares":{"Perplexity/d":{"count":"956 of 1184","share":0.807432,"ci":[0.763511,0.844854],"deff":3.292982,"constant":false,"run_shares":[0.807692,0.825,0.78934]},"Perplexity/b":{"count":"965 of 1184","share":0.815034,"ci":[0.770074,0.852882],"deff":3.518714,"constant":false},"Perplexity/l":{"count":"1182 of 1184","share":0.998311,"ci":[0.993862,0.999537],"deff":1.0,"constant":false},"Gemini/d":{"count":"730 of 1175","share":0.621277,"ci":[0.582374,0.658679],"deff":1.9033,"constant":false,"run_shares":[0.56,0.6275,0.68]},"Gemini/b":{"count":"867 of 1175","share":0.737872,"ci":[0.676517,0.791182],"deff":5.261506,"constant":false},"Gemini/l":{"count":"1088 of 1175","share":0.925957,"ci":[0.901861,0.944502],"deff":2.00664,"constant":false}},"kappa":{"Perplexity":{"d":{"mean":0.435817,"pairs":[0.460829,0.448594,0.398026]},"b":{"mean":0.430286,"pairs":[0.346088,0.421629,0.523142]},"l":{"mean":-0.000857,"pairs":[-0.002571,0.0,0.0]}},"Gemini":{"d":{"mean":0.175725,"pairs":[0.179905,0.180602,0.166667]},"b":{"mean":0.205176,"pairs":[0.169742,0.20755,0.238235]},"l":{"mean":0.008027,"pairs":[0.024081,0.0,0.0]}}},"decision":{"tax_vs_planning":"exploratory","wealth_vs_planning":"supported","paired":"not supported (dropped: a platform of the pair was left out)"}}}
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
