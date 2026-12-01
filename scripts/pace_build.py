"""Build docs/pace.html: yearly milestones (2027 to 2032) for the 15 locally controllable levers.

Usage: python3 scripts/pace_build.py [repo root]
Reads:  docs/index.html (the story page's embedded data), src/pace.html (template),
        src/pace_status.json (which levers have a champion), vendor/main-gradient.jpg
Writes: docs/pace.html  (run scripts/offline.py afterwards to embed fonts and update the service worker)

Milestones close the full gap between Jacksonville's 2026 value and the target (Top 50 typical, or the best
tenth of the Top 50 where Jacksonville is already above typical) in six equal steps of the raw measure.
Score points come from the same fitted curves the story page uses, so all three views describe the same path.
"""
import base64, json, math, os, re, sys

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
page = open(os.path.join(root, "docs", "index.html"), encoding="utf-8").read()
D = json.loads(re.search(r'<script type="application/json" id="D">(.*?)</script>', page, re.S).group(1).replace("<\\/", "</"))
status = json.load(open(os.path.join(root, "src", "pace_status.json")))

# ---------- outside figures (each one is shown on the page with its source) ----------
POP = 1_782_423        # Oxford's 2026 metro population (2023 OMB Jacksonville MSA)
JOBS = 816_200         # BLS total nonfarm jobs, Jacksonville MSA, December 2025 (FRED JACK212NA)
GDP_B = 148.373        # Oxford 2026 metro GDP, US$ billions
INC = 63_013           # Oxford 2026 income per person, PPP$
SITES = None           # Recreation and cultural sites in the 5 metro counties (OpenStreetMap). Fill in once counted.
YEARS = list(range(2027, 2033))

C, JI, S0 = D["cities"], D["ji"], D["score"]
LV = [l for l in D["levers"] if l["ctrl"] == "L"]

# ---------- story-page model: fitted curve per lever, exact pillar weights, rank among cities under 4M ----------
def bc(x, l): return math.log(x) if abs(l) < 1e-9 else (x ** l - 1) / l
def hat(L, x):
    m = L["m"]; v = min(m["hi"], max(m["lo"], L["dir"] * bc(max(x - m["sh"], 1e-12), m["lam"])))
    return (v - m["a"]) / (m["b"] - m["a"]) * 100
def raw_at(L, f): return L["jax"] + f * (L["med"] - L["jax"])
def score_delta(L, f):
    if not f: return 0.0
    s0 = S0[L["k"]][JI]
    return min(100, max(0, s0 + hat(L, raw_at(L, f)) - hat(L, L["jax"]))) - s0
N, P, W, IND = len(C), D["pillars"], D["w"], D["ind"]
IW = {i["k"]: i for i in IND}
ACC = {p: [0.0] * N for p in P}
for i in IND:
    for k in range(N): ACC[i["p"]][k] += S0[i["k"]][k] * i["w"]
def mm(a):
    lo, hi = min(a), max(a); sp = hi - lo or 1
    return [(v - lo) / sp * 100 for v in a]
def rank(delta):
    raw = [0.0] * N
    for p in P:
        a = list(ACC[p])
        for k, d in delta.items():
            if IW[k]["p"] == p: a[JI] += d * IW[k]["w"]
        a = mm(a)
        for k in range(N): raw[k] += a[k] * W[p]
    t = mm(raw)
    return 1 + sum(1 for k in range(N) if k != JI and C[k]["u4"] and t[k] > t[JI] + 1e-9)
BASE = rank({})
assert BASE == 97, BASE
RANKS = [rank({L["k"]: score_delta(L, (i + 1) / 6) for L in LV}) for i in range(6)]

# ---------- formatting ----------
def n0(v): return f"{v:,.0f}"
def money(v): return "$" + f"{v:,.0f}"
def rnd(v, step): return round(v / step) * step
def pct_of(v): return f"{v * 100:,.0f}%"
def quint_ratio(g):  # top fifth's income per $1 of the bottom fifth's, for a lognormal income curve with Gini g
    from statistics import NormalDist
    nd = NormalDist(); s = math.sqrt(2) * nd.inv_cdf((g + 1) / 2)
    share = lambda a, b: nd.cdf(b - s) - nd.cdf(a - s)
    return share(nd.inv_cdf(0.8), 9) / share(-9, nd.inv_cdf(0.2))

PILLAR = {"econ": "Economy", "hc": "Talent", "qol": "Quality of life", "env": "Environment"}

# Real-world view for each lever: unit text, a function of the raw Oxford value, how it's estimated, and its basis.
#   basis: "oxford" = from Oxford's own figures; "outside" = Oxford plus a published outside figure;
#          "estimate" = rests on a modeling assumption that can't be checked against Oxford's formula.
REAL = {
 "crime":   dict(unit="homicides a year in the metro", f=lambda x: n0(rnd(x * POP / 1e5, 1)),
                 how="Oxford's homicide rate times the metro population (1.78 million).", basis="oxford",
                 latest="Latest local count: 76 murders in Duval County in 2025 (JSO), and just over 100 homicides of all kinds. Both are already below the 2027 milestone, so Oxford's figure looks a few years behind."),
 "rec":     dict(unit="parks, museums and venues per resident, as a share of today's level", f=lambda x: pct_of(x / LV_BY["rec"]["jax"]),
                 how="Assumes Oxford's index rises in step with sites per resident. Oxford counts sites, so new places matter more than one-off events. A baseline count of sites per 10,000 residents is still to come.", basis="estimate"),
 "foreign": dict(unit="foreign-born residents", f=lambda x: n0(rnd(x / 100 * POP, 1000)),
                 how="Oxford's foreign-born share times the metro population. The Census counts about 173,000 (10.3%) for 2024, a little below Oxford's figure.", basis="oxford"),
 "ineq":    dict(unit="earned by the top fifth for every $1 the bottom fifth earns", f=lambda x: "$" + f"{quint_ratio(x):.1f}",
                 how="Converts Oxford's Gini index assuming a typical income curve. To be checked against Census income-by-fifth data.", basis="estimate"),
 "univ":    dict(unit="university research strength, as a share of today's level", f=lambda x: pct_of(x / LV_BY["univ"]["jax"]),
                 how="Assumes Oxford's ranking-weighted university index rises in step with research strength. A baseline of research spending at metro universities (NSF HERD survey) is still to come.", basis="estimate"),
 "pop_growth": dict(unit="new residents a year", f=lambda x: n0(rnd(x / 100 * POP, 100)),
                 how="Oxford's population growth rate times the metro population.", basis="oxford"),
 "housing": dict(unit="spent on housing per person a year", f=lambda x: money(rnd(x / 100 * INC, 10)),
                 how="Oxford's housing share of income times its income per person ($63,000), holding income at today's level.", basis="oxford"),
 "emp_growth": dict(unit="net new jobs a year", f=lambda x: n0(rnd(x / 100 * JOBS, 100)),
                 how="Oxford's job growth forecast times 816,200 metro jobs (BLS, December 2025).", basis="outside"),
 "emis":    dict(unit="million tons of CO2 a year", f=lambda x: f"{x * GDP_B / 1000:.1f}",
                 how="Oxford's emissions intensity times metro GDP, held at today's level. This reads Oxford's unit as tons of CO2 per $1 million of GDP, which matches the U.S. average (about 165). Oxford doesn't state the unit.", basis="estimate"),
 "inc_pc":  dict(unit="income per person (PPP dollars)", f=lambda x: money(rnd(x * 1000, 10)),
                 how="Oxford's income per person, adjusted for price differences between countries.", basis="oxford"),
 "hq":      dict(unit="headquarters of the world's top 10,000 firms", f=lambda x: n0(round(x)),
                 how="Oxford's count, rounded to whole firms.", basis="oxford"),
 "econ_div": dict(unit="equal-size industries the economy behaves like", f=lambda x: f"{1 / x:.2f}",
                 how="1 divided by Oxford's concentration index (HHI), a standard way to read it. Higher means more diverse.", basis="oxford"),
 "gdp_pc":  dict(unit="output per person", f=lambda x: money(rnd(x * 1000, 10)),
                 how="Oxford's GDP per person. Rising prices alone will likely cover much of this.", basis="oxford"),
 "gdp_growth": dict(unit="yearly growth in output (US$ billions)", f=lambda x: "$" + f"{x / 100 * GDP_B:.2f}B",
                 how="Oxford's five-year growth forecast times today's metro GDP ($148 billion).", basis="oxford"),
 "gdp_size": dict(unit="metro GDP (US$ billions)", f=lambda x: "$" + f"{x:.1f}B",
                 how="Oxford's metro GDP. Rising prices alone will likely cover this.", basis="oxford"),
}
LV_BY = {l["k"]: l for l in LV}

CHECK = {
 "crime": "Monthly: JSO homicide data. Yearly: FDLE crime reports for all five counties.",
 "rec": "Yearly: a count of parks, museums and venues (OpenStreetMap and local inventories).",
 "foreign": "Yearly: Census American Community Survey, released each September.",
 "ineq": "Yearly: Census income by fifth of households (American Community Survey).",
 "univ": "Yearly: NSF research spending survey (HERD) and global university rankings.",
 "pop_growth": "Yearly: Census population estimates, released each spring.",
 "housing": "Yearly: Census housing cost data (American Community Survey).",
 "emp_growth": "Monthly: BLS jobs report for the Jacksonville metro.",
 "emis": "Yearly: EPA and utility emissions reports.",
 "inc_pc": "Yearly: BEA personal income per person, released each November.",
 "hq": "Ongoing: JAXUSA and JAX Chamber relocation pipeline.",
 "econ_div": "Quarterly: BLS jobs by industry (QCEW).",
 "gdp_pc": "Yearly: BEA metro GDP, released each December.",
 "gdp_growth": "Ongoing: announced capital investment (JAXUSA). Yearly: Oxford's forecast.",
 "gdp_size": "Yearly: BEA metro GDP, released each December.",
}

def fmt_ind(L, x):
    dp = L["dp"]; v = f"{x:,.{dp}f}"
    return v

cards = []
for L in LV:
    k = L["k"]; R = REAL[k]
    fr = [i / 6 for i in range(7)]  # today, then 2027..2032
    raws = [raw_at(L, f) for f in fr]
    pts = [S0[k][JI] + score_delta(L, f) for f in fr]
    cards.append(dict(
        k=k, label=L["label"], pillar=PILLAR[L["p"]], metric=L["metric"], target=L["tgtLab"],
        rough=bool(L["rough"]), idea=L["idea"], check=CHECK[k], champion=bool(status.get(k)),
        pace=round((pts[-1] - pts[0]) / 6, 1),
        views=dict(
            pts=dict(unit="Oxford score (0 to 100)", vals=[f"{p:.1f}" for p in pts]),
            ind=dict(unit=L["unit"], vals=[fmt_ind(L, x) for x in raws], metric=L["metric"]),
            real=dict(unit=R["unit"], vals=[R["f"](x) for x in raws], how=R["how"], basis=R["basis"], latest=R.get("latest")),
        )))
cards.sort(key=lambda c: -c["pace"])

data = dict(years=YEARS, base=BASE, ranks=RANKS, cards=cards,
            nChamp=sum(c["champion"] for c in cards), n=len(cards))

tpl = open(os.path.join(root, "src", "pace.html"), encoding="utf-8").read()
tex = "data:image/jpeg;base64," + base64.b64encode(open(os.path.join(root, "vendor", "main-gradient.jpg"), "rb").read()).decode()
out = tpl.replace("__TEXTURE__", tex).replace("__PACE__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
open(os.path.join(root, "docs", "pace.html"), "w", encoding="utf-8").write(out)
print("docs/pace.html", len(out), "bytes; ranks if every milestone is met:", dict(zip(YEARS, RANKS)))
