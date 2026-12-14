#!/usr/bin/env python3
"""Re-compute every figure the two guides take from this study, from the CSV files in this folder.
Standard library only:  python3 run.py

1. Loads the CSV files into an in-memory SQLite database and runs every query in queries.sql.
2. Reads the per_answer view (one row per usable answer, with flags d, b, l) and computes, exactly as the study's
   analysis did: shares with 95% intervals that allow for clustering by kind of agent and by city, gaps between
   agent categories (Newcombe intervals, z-tests on effective sample sizes), same-prompt gaps between platforms
   (paired, exact McNemar test), run-to-run agreement (Cohen's kappa), the plan's decision rule for the three
   planned comparisons, and the Benjamini-Hochberg correction across all 16 comparisons the study ran.
3. Prints each figure beside the value published in the study's data files and says MATCH or DIFF.
Version (i) keeps the 72 answers whose intent could not be read (outcome "success, intent not read");
version (ii) leaves them out."""
import csv, math, pathlib, re, sqlite3, sys
from itertools import combinations
from statistics import NormalDist

here = pathlib.Path(__file__).parent
Z95 = NormalDist().inv_cdf(0.975)


def parent_domain(h):
    """Registrable domain: last two labels, or last three when the second-to-last is com, net, org or co."""
    p = (h or "").split(".")
    if len(p) >= 3 and p[-2] in ("com", "net", "org", "co"):
        return ".".join(p[-3:])
    return ".".join(p[-2:]) if len(p) >= 2 else (h or "")


db = sqlite3.connect(":memory:")
db.create_function("parent_domain", 1, parent_domain)


def load(table, file, cols):
    db.execute(f"CREATE TABLE {table} ({', '.join(cols)})")
    with open(here / file, newline="", encoding="utf-8") as f:
        rows = [[r.get(c, "") or "" for c in cols] for r in csv.DictReader(f)]
    db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(cols))})", rows)


load("prompts", "prompts.csv", ["category", "service", "phrasing", "city", "prompt"])
load("answers", "answers.csv", ["platform", "collected_via", "run", "date", "category", "prompt", "outcome", "usable"])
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

# ------------------------------------------------------------------------------------------------ data for the statistics
CATS = ["Buyer's agents", "Seller's agents", "Property specialists", "Commercial agents"]
PLATS = ["ChatGPT", "Perplexity", "Gemini"]
RUNS = ["A", "B", "C"]
meta = [dict(zip(("cat", "service", "phr", "city", "prompt"), r)) for r in
        db.execute("SELECT category, service, phrasing, city, prompt FROM prompts ORDER BY prompt")]
idx = {m["prompt"]: i for i, m in enumerate(meta)}
N = len(meta)


def load_cells(leave_out_unread):
    data = {r: {pl: [None] * N for pl in PLATS} for r in RUNS}
    for run, pl, prompt, outcome, d, b, l in db.execute("SELECT run, platform, prompt, outcome, d, b, l FROM per_answer"):
        if leave_out_unread and outcome == "success, intent not read":
            continue
        data[run][pl][idx[prompt]] = {"d": d, "b": b, "l": l}
    return data


# ------------------------------------------------------------------------------------------------ statistics
def wilson_ci(count, n):
    if n <= 0:
        return (float("nan"), float("nan"))
    p = count / n; den = 1 + Z95 * Z95 / n
    c = (p + Z95 * Z95 / (2 * n)) / den
    h = Z95 * math.sqrt(p * (1 - p) / n + Z95 * Z95 / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def deff(m, icc):
    return 1.0 if (not m or m <= 1 or not icc) else 1 + (m - 1) * icc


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


def binom_two_sided(k, n):
    if n == 0:
        return 1.0
    k = min(k, n - k)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def ztest(p1, n1, p2, n2):
    pb = (p1 * n1 + p2 * n2) / (n1 + n2)
    se = math.sqrt(pb * (1 - pb) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se if se > 0 else 0.0
    return math.erfc(abs(z) / math.sqrt(2))


def newcombe(p1, n1, p2, n2):
    l1, u1 = wilson_ci(p1 * n1, n1); l2, u2 = wilson_ci(p2 * n2, n2)
    g = p1 - p2
    return (g - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), g + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2))


def bh(ps):
    m = len(ps); order = sorted(range(m), key=lambda j: ps[j]); adj = [0.0] * m; prev = 1.0
    for rank in range(m, 0, -1):
        j = order[rank - 1]; prev = min(prev, ps[j] * m / rank); adj[j] = prev
    return adj


def kappa(x, y):
    n = len(x); po = sum(a == b for a, b in zip(x, y)) / n
    pa, pb = sum(x) / n, sum(y) / n; pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def sign(g):
    return (g > 0) - (g < 0)


class Study:
    def __init__(self, data):
        self.data = data
        self.services = sorted({m["service"] for m in meta})
        self.CI = {c: [i for i, m in enumerate(meta) if m["cat"] == c] for c in CATS}

    def cells(self, runs, plats, ix=None, o="d"):
        ix = range(N) if ix is None else ix
        return [(r, pl, i, self.data[r][pl][i][o]) for r in runs for pl in plats for i in ix
                if self.data[r][pl][i] is not None]

    def icc(self, runs, plats, by, o="d"):
        cs = self.cells(runs, plats, None, o); mean = {}
        for r, pl, i, y in cs:
            mean.setdefault((pl, meta[i]["cat"]), []).append(y)
        mean = {k: sum(v) / len(v) for k, v in mean.items()}
        g = {}
        for r, pl, i, y in cs:
            g.setdefault(meta[i][by], []).append(y - mean[(pl, meta[i]["cat"])])
        return max(0.0, icc_anova(list(g.values()))) if g else 0.0

    def design(self, cs, icc_s, icc_c):
        ns = len({meta[i]["service"] for _, _, i, _ in cs}); nc = len({meta[i]["city"] for _, _, i, _ in cs})
        return max(deff(len(cs) / ns, icc_s), deff(len(cs) / nc, icc_c))

    def pooled(self, runs, ix, o="d"):
        cs = self.cells(runs, PLATS, ix, o); per = {}
        for r, pl, i, y in cs:
            per.setdefault(pl, []).append(y)
        share = sum(sum(v) / len(v) for v in per.values()) / len(per)
        d = self.design(cs, self.icc(runs, PLATS, "service", o), self.icc(runs, PLATS, "city", o))
        neff = len(cs) / d
        return {"share": share, "n": len(cs), "neff": neff, "ci": wilson_ci(share * neff, neff)}

    def platform(self, runs, pl, ix=None, o="d"):
        cs = self.cells(runs, [pl], ix, o); h = sum(y for *_, y in cs); share = h / len(cs)
        d = self.design(cs, self.icc(runs, [pl], "service", o), self.icc(runs, [pl], "city", o))
        neff = len(cs) / d
        return {"share": share, "hits": h, "n": len(cs), "neff": neff, "ci": wilson_ci(share * neff, neff)}

    def side(self, runs, ia, ib):
        A, B = self.pooled(runs, ia), self.pooled(runs, ib)
        return {"gap": A["share"] - B["share"], "ci": newcombe(A["share"], A["neff"], B["share"], B["neff"]),
                "p": ztest(A["share"], A["neff"], B["share"], B["neff"])}

    def cat_platform(self, runs, pl, ia, ib):
        A, B = self.platform(runs, pl, ia), self.platform(runs, pl, ib)
        return {"gap": A["share"] - B["share"], "ci": newcombe(A["share"], A["neff"], B["share"], B["neff"]),
                "p": ztest(A["share"], A["neff"], B["share"], B["neff"])}

    def paired(self, runs, a, b):
        both = oa = ob = nei = 0
        for r in runs:
            for i in range(N):
                x, y = self.data[r][a][i], self.data[r][b][i]
                if x is not None and y is not None:
                    u, v = x["d"], y["d"]
                    both += u and v; nei += (not u) and (not v); oa += u and not v; ob += v and not u
        n = both + oa + ob + nei
        icc = (self.icc(runs, [a], "service") + self.icc(runs, [b], "service")) / 2
        d = deff(n / len(self.services), icc)
        diff = (oa - ob) / n
        se = math.sqrt(max(0.0, (oa + ob) - (oa - ob) ** 2 / n)) / n * math.sqrt(d)
        bd, cd = (round(oa / d), round(ob / d)) if d > 1 else (oa, ob)
        p = binom_two_sided(min(bd, cd), bd + cd) if bd + cd else 1.0
        return {"gap": diff, "ci": (diff - Z95 * se, diff + Z95 * se), "p": p, "counts": (oa, ob, both, nei)}

    def idx(self, cats):
        return [i for c in cats for i in self.CI[c]]


def comparisons(S):
    """The 16 comparisons in the order of the data file's family table: name, function(runs) -> result, planned."""
    C = S.CI; ph = lambda v: [i for i in range(N) if meta[i]["phr"] == v]
    out = [("Seller's agents vs buyer's agents (planned)", lambda rs: S.side(rs, C[CATS[1]], C[CATS[0]]), True),
           ("Commercial agents vs buyer's agents (planned)", lambda rs: S.side(rs, C[CATS[3]], C[CATS[0]]), True),
           ("Perplexity vs ChatGPT, same prompts (planned)", lambda rs: S.paired(rs, "Perplexity", "ChatGPT"), True)]
    for a, b in combinations(CATS, 2):
        if {a, b} in ({CATS[0], CATS[1]}, {CATS[0], CATS[3]}):
            continue
        out.append((f"{a} vs {b}", (lambda a, b: lambda rs: S.side(rs, C[a], C[b]))(a, b), False))
    for a, b, lab in ((CATS[1], CATS[0], "Seller's vs buyer's agents"), (CATS[3], CATS[0], "Commercial vs buyer's agents")):
        for pl in PLATS:
            out.append((f"{lab}, {pl} only", (lambda a, b, pl: lambda rs: S.cat_platform(rs, pl, C[a], C[b]))(a, b, pl), False))
    out.append(("ChatGPT vs Gemini, same prompts", lambda rs: S.paired(rs, "ChatGPT", "Gemini"), False))
    out.append(("Perplexity vs Gemini, same prompts", lambda rs: S.paired(rs, "Perplexity", "Gemini"), False))
    out.append(("'with good reviews' vs 'best' phrasing, all categories", lambda rs: S.side(rs, ph("with good reviews"), ph("best")), False))
    return out


def analyse(data):
    S = Study(data)
    res = {"S": S, "fam": []}
    comps = comparisons(S)
    # planned comparisons: per-run BH over the three, then the decision rule
    per_run = {r: [f([r]) for _, f, pl in comps if pl] for r in RUNS}
    for r in RUNS:
        for t, q in zip(per_run[r], bh([t["p"] for t in per_run[r]])):
            t["p_bh"] = q
    labels = []
    for k in range(3):
        tt = [per_run[r][k] for r in RUNS]
        sd = len({sign(x["gap"]) for x in tt}) == 1 and sign(tt[0]["gap"]) != 0
        ok = sd and all(x["p_bh"] < 0.05 for x in tt) and all(abs(x["gap"]) >= 0.15 for x in tt)
        labels.append("supported" if ok else ("exploratory" if sd else "not supported"))
    for k, (name, f, planned) in enumerate(comps):
        pooled = f(RUNS)
        runs = [f([r])["gap"] for r in RUNS]
        res["fam"].append({"name": name, "planned": planned, "gap": pooled["gap"], "ci": pooled["ci"], "p": pooled["p"],
                           "runs": runs, "label": labels[k] if planned else None, "counts": pooled.get("counts")})
    for f_, q in zip(res["fam"], bh([f_["p"] for f_ in res["fam"]])):
        f_["bh"] = q
        f_["same_dir"] = len({sign(x) for x in f_["runs"]}) == 1 and sign(f_["runs"][0]) != 0
        if not f_["planned"]:
            f_["label"] = "passes (b)" if (q < 0.05 and f_["same_dir"] and "only" not in f_["name"]) else "exploratory"
    # run-to-run agreement per platform and outcome
    res["kappa"] = {}
    for pl in PLATS:
        for o in "dbl":
            ks = []
            for x, y in combinations(RUNS, 2):
                u = [(data[x][pl][i][o], data[y][pl][i][o]) for i in range(N) if data[x][pl][i] is not None and data[y][pl][i] is not None]
                ks.append(kappa([a for a, _ in u], [b for _, b in u]))
            shares = [sum(c[o] for c in data[r][pl] if c is not None) / sum(c is not None for c in data[r][pl]) for r in RUNS]
            res["kappa"][(pl, o)] = "consistent" if all(s == 1 for s in shares) or all(s == 0 for s in shares) else sum(ks) / len(ks)
    return res


# ------------------------------------------------------------------------------------------------ formatting and checks
def pts(x):
    v = round(x * 100, 1)
    return f"{v:+.1f}".replace("+0.0", "0.0").replace("-0.0", "0.0")


def pct(x):
    return f"{x * 100:.1f}%"


def pval(p):
    return "< 0.0001" if p < 0.0001 else f"{p:.2f}"


def kap(k):
    return k if isinstance(k, str) else f"{k:.2f}"


checks = []


def check(label, got, expected):
    ok = got == expected
    checks.append(ok)
    print(f"{'MATCH' if ok else 'DIFF '}  {label}: {got}   (data file: {expected})")


def share_fig(res, label, pl, o, expected):
    S = res["S"]; f = S.platform(RUNS, pl, None, o)
    got = f"{pct(f['share'])} ({f['hits']} of {f['n']}; 95% interval {pct(f['ci'][0])} to {pct(f['ci'][1])})"
    check(label, got, expected)


def runs_share(res, label, pl, o, expected):
    S = res["S"]; vals = []
    for r in RUNS:
        cs = [c[o] for c in S.data[r][pl] if c is not None]
        vals.append(pct(sum(cs) / len(cs)))
    check(label, " / ".join(vals), expected)


def fam_fig(res, k, expected_gap, expected_ci, expected_runs, expected_bh, expected_label):
    f = res["fam"][k]
    check(f"#{k + 1} {f['name']}: gap (points)", pts(f["gap"]), expected_gap)
    if expected_ci:
        check(f"#{k + 1} {f['name']}: 95% interval", f"{pts(f['ci'][0])} to {pts(f['ci'][1])}", expected_ci)
    if expected_runs:
        check(f"#{k + 1} {f['name']}: runs A / B / C", " / ".join(pts(x) for x in f["runs"]), expected_runs)
    check(f"#{k + 1} {f['name']}: BH-adjusted p across all 16", pval(f["bh"]), expected_bh)
    if expected_label:
        check(f"#{k + 1} {f['name']}: label", f["label"], expected_label)


# Published values: For humans/content/guide-data/do-buyers-use-chatgpt-find-realtors.md and
# why-chatgpt-not-recommending-realtor.md in the OpenLens marketing repository (as of 14 Dec 2026).
FAMILY_I = [
    ("+0.3", "-7.8 to +8.5", "-2.1 / +2.1 / +1.0", "0.94", "not supported"),
    ("-0.7", "-9.0 to +7.5", "+3.5 / -2.9 / -2.8", "0.92", "not supported"),  # lower end -8.95: the data file printed -8.9 until 14 Dec
    ("+20.3", "+14.9 to +25.7", "+22.9 / +20.1 / +18.0", "< 0.0001", "supported"),
    ("-7.5", "-15.3 to +0.4", "-12.2 / -9.0 / -1.4", "0.20", "exploratory"),
    ("-7.2", "-14.9 to +0.7", "-14.3 / -6.9 / -0.3", "0.20", "exploratory"),
    ("+1.1", "-7.1 to +9.3", "-5.6 / +4.9 / +3.8", "0.92", "exploratory"),
    ("+8.3", "+0.3 to +16.1", "+8.7 / +11.9 / +4.2", "0.17", "exploratory"),
    ("+5.9", "-6.0 to +17.6", "-3.1 / +15.6 / +5.2", "0.67", "exploratory"),
    ("+1.7", "-9.9 to +13.2", "+4.1 / -5.2 / +6.2", "0.92", "exploratory"),
    ("-6.6", "-16.8 to +3.8", "-7.3 / -4.2 / -8.3", "0.49", "exploratory"),
    ("-5.6", "-17.6 to +6.7", "-4.2 / -4.2 / -8.3", "0.67", "exploratory"),
    ("+1.3", "-10.4 to +12.9", "-2.1 / -1.3 / +7.3", "0.92", "exploratory"),
    ("+2.1", "-8.0 to +12.1", "+16.7 / -3.1 / -7.3", "0.92", "exploratory"),
    ("+2.2", "-3.2 to +7.6", "+1.6 / -0.3 / +5.2", "0.69", "exploratory"),
    ("+22.6", "+17.4 to +27.8", "+23.9 / +20.6 / +23.2", "< 0.0001", "passes (b)"),
    ("+8.7", "+1.9 to +15.5", "+7.1 / +10.5 / +8.5", "0.07", "exploratory"),
]
FAMILY_II = [
    ("+0.2", None, "-2.7 / +1.7 / +1.8", "0.95", "not supported"),
    ("-1.3", None, "+3.3 / -3.7 / -3.6", "0.95", "not supported"),
    ("+19.4", "+14.1 to +24.8", "+22.9 / +20.1 / +15.3", "< 0.0001", "supported"),
    ("-7.6", None, "-11.9 / -9.2 / -1.7", "0.18", "exploratory"),
    ("-7.3", None, "-14.6 / -7.5 / +0.2", "0.18", "exploratory"),
    ("+1.6", None, "-5.9 / +5.4 / +5.4", "0.95", "exploratory"),
    ("+8.9", None, "+8.7 / +12.9 / +5.2", "0.11", "exploratory"),
    ("+6.0", None, "-3.1 / +15.6 / +5.5", "0.58", "exploratory"),
    ("+1.7", None, "+4.1 / -5.2 / +6.2", "0.95", "exploratory"),
    ("-7.0", None, "-8.9 / -5.3 / -6.3", "0.47", "exploratory"),
    ("-6.7", None, "-4.2 / -4.2 / -12.1", "0.58", "exploratory"),
    ("+1.3", None, "-2.1 / -1.3 / +7.3", "0.95", "exploratory"),
    ("+1.4", None, "+16.1 / -5.7 / -6.0", "0.95", "exploratory"),
    ("-0.5", None, "-1.6 / -5.1 / +5.3", "0.95", "exploratory"),
    ("+19.3", "+14.0 to +24.5", "+21.2 / +15.8 / +20.5", "< 0.0001", "passes (b)"),
    ("+9.5", None, "+7.6 / +11.6 / +9.4", "0.05", None),
]

for version, leave_out in (("(i) unread answers kept", False), ("(ii) unread answers left out", True)):
    res = analyse(load_cells(leave_out))
    S = res["S"]
    print(f"\n######## Version {version}")
    fam = FAMILY_I if not leave_out else FAMILY_II
    print("\n-- The 16 comparisons (directory outcome; gaps in percentage points, first named minus second)")
    for k, e in enumerate(fam):
        fam_fig(res, k, *e)
    if not leave_out:
        print("\n-- Same-prompt pairs behind the paired gaps")
        check("Perplexity vs ChatGPT pairs (Perplexity only / ChatGPT only / both / neither)", " / ".join(map(str, res["fam"][2]["counts"])), "301 / 72 / 675 / 81")
        check("Perplexity vs Gemini pairs (Perplexity only / Gemini only / both / neither)", " / ".join(map(str, res["fam"][14]["counts"])), "330 / 75 / 646 / 78")
        print("\n-- Single shares, three runs pooled (95% intervals clustered by kind of agent and city)")
        share_fig(res, "Q3 Perplexity: answers linking a directory", "Perplexity", "d", "86.4% (976 of 1129; 95% interval 82.0% to 89.9%)")
        runs_share(res, "Q3 Perplexity directory share, runs A / B / C", "Perplexity", "d", "85.9% / 86.2% / 87.2%")
        share_fig(res, "Q7 ChatGPT: answers linking a business or brand site", "ChatGPT", "b", "65.4% (753 of 1152; 95% interval 59.7% to 70.6%)")
        runs_share(res, "Q7 ChatGPT business share, runs A / B / C", "ChatGPT", "b", "66.7% / 63.8% / 65.6%")
        share_fig(res, "Q8 Perplexity: answers with at least one link", "Perplexity", "l", "100.0% (1129 of 1129; 95% interval 99.7% to 100.0%)")
        share_fig(res, "Q2 ChatGPT: answers linking a directory (fails test c)", "ChatGPT", "d", "66.2% (763 of 1152; 95% interval 58.9% to 72.9%)")
        runs_share(res, "Q2 ChatGPT directory share, runs A / B / C", "ChatGPT", "d", "63.8% / 65.6% / 69.3%")
        share_fig(res, "Gemini: answers linking a directory (data file only)", "Gemini", "d", "64.1% (738 of 1152; 95% interval 59.3% to 68.6%)")
        share_fig(res, "Perplexity: answers linking a business or brand site (data file only)", "Perplexity", "b", "92.7% (1047 of 1129; 95% interval 89.9% to 94.8%)")
        runs_share(res, "Perplexity business share, runs A / B / C", "Perplexity", "b", "92.3% / 92.4% / 93.5%")
        share_fig(res, "ChatGPT: answers with at least one link (data file only)", "ChatGPT", "l", "89.2% (1028 of 1152; 95% interval 85.9% to 91.8%)")
        for c, e in zip(CATS, ("70.5% (64.4% to 75.9%)", "70.8% (64.7% to 76.2%)", "78.0% (72.3% to 82.8%)", "69.7% (63.6% to 75.2%)")):
            f = S.pooled(RUNS, S.CI[c])
            check(f"{c}: answers linking a directory, equal weight of the three platforms (data file only)", f"{pct(f['share'])} ({pct(f['ci'][0])} to {pct(f['ci'][1])})", e)
        print("\n-- Run-to-run agreement (mean Cohen's kappa over the three run pairs); test (c) needs 0.40 on the share's own outcome")
        exp = {("ChatGPT", "d"): "0.32", ("Perplexity", "d"): "0.46", ("Gemini", "d"): "0.20",
               ("ChatGPT", "b"): "0.44", ("Perplexity", "b"): "0.30", ("Gemini", "b"): "0.09",
               ("ChatGPT", "l"): "0.26", ("Perplexity", "l"): "consistent", ("Gemini", "l"): "-0.01"}
        names = {"d": "directory link", "b": "business or brand site link", "l": "any link"}
        for (pl, o), e in exp.items():
            check(f"kappa, {pl}, {names[o]}", kap(res["kappa"][(pl, o)]), e)
    else:
        print("\n-- Single shares, version (ii)")
        share_fig(res, "Q3 Perplexity: answers linking a directory", "Perplexity", "d", "86.4% (976 of 1129; 95% interval 82.0% to 89.9%)")
        f = S.platform(RUNS, "ChatGPT", None, "b")
        check("Q7 ChatGPT: answers linking a business or brand site", f"{pct(f['share'])} (95% interval {pct(f['ci'][0])} to {pct(f['ci'][1])})", "66.1% (95% interval 60.5% to 71.2%)")
        check("kappa, ChatGPT, business or brand site link", kap(res["kappa"][("ChatGPT", "b")]), "0.44")
        share_fig(res, "Q8 Perplexity: answers with at least one link", "Perplexity", "l", "100.0% (1129 of 1129; 95% interval 99.7% to 100.0%)")
        f = S.platform(RUNS, "ChatGPT", None, "d")
        check("Q2 ChatGPT: answers linking a directory", pct(f["share"]), "66.9%")
        f = S.platform(RUNS, "Gemini", None, "d")
        check("Gemini: answers linking a directory", pct(f["share"]), "67.6%")

print(f"\n{sum(checks)} of {len(checks)} figures match the data files.")
sys.exit(0 if all(checks) else 1)
