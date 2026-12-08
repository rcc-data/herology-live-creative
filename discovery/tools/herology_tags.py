#!/usr/bin/env python3
"""Herology tab: tag every Herology card and rank the themes that have performed (Ryan, 7 Dec 2026).

Ryan: "In the herology section tag and categorise the ads. The hooks. Then identify themes that have been
high performers so that we can learn and build out more versions". Ranked on revenue and purchases, all time;
ROAS second.

Reads  discovery/data/ads.json (after build_data.py) and discovery/data/raw/herology_meta_alltime.json
       (Meta ad-level spend, purchases, revenue for all time, keyed by ad name).
Writes ads.json again with field "ht" on every card (tags + results for Herology cards, null otherwise)
       and top-level "hgInsights" (totals, tag tables, winning themes, do-less list).
build_data.py runs this at the end, so rebuilds keep it.
"""
import collections, json, os, re

D = os.path.join(os.path.dirname(__file__), "..", "data")
A = json.load(open(os.path.join(D, "ads.json"), encoding="utf-8"))
META = json.load(open(os.path.join(D, "raw", "herology_meta_alltime.json")))
F = {k: i for i, k in enumerate(A["fields"])}


def key(name):
    p = (name or "").split("_")
    c = p[-1] if len(p) > 5 else (name or "")
    c = re.sub(r"\s*[–-]\s*partnership$", "", c.strip(), flags=re.I)
    return re.sub(r"[^a-z0-9]", "", c.lower())


mk = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
for n, v in META["byName"].items():
    a = mk[key(n)]
    a[0] += v[0]; a[1] += v[1]; a[2] += v[2]

FOUNDERS = {"Michelle", "Sarah", "DrSarahKelly", "SarahMichelle"}
EXPERTS = {"RebeccaONeill", "Midwife", "MJNutrition", "AlannaKelly", "MaryJoMaguire", "EmmaDowling", "TessCoughlan"}
ANGLES = [
    ("Offer / subscription / quiz", r"\bquiz|personalised|free ?mixer|subscri|starter stack"),
    ("Sold out / restock", r"restock|back ?in ?stock|sold ?out|selling ?out|sell ?out|1000 ?boxes|is back|it'?s back|the wait is over"),
    ("Customer love / reviews", r"email ?review|ttcomment|reply to|review|reviews speak|changed my life|5 ?stars|testimonial|raving"),
    ("Founder / brand story", r"brand ?story|talk ?in ?car|podcast|pod\b|prymal|allofthe|bts|goss ?awards|founder|co ?founder|irish ?manufactur|made in ireland|mission"),
    ("Expert advice / education", r"q&a|tips|protocol|dosage|check ?choline|underrated nutrient|no ?fillers|green ?screen|midwife|pharmacist|nutritionist|form ?of ?mag|what should you actually look for|best way to take|spermatogenesis|sperm ?health|74 day"),
    ("Research / stats", r"trial|study|research|stats?\b|survey|\d+% of|ssri"),
    ("Symptom relief", r"pms|period|bloat|acne|hot flush|night sweat|fatigue|mood swings|anxiety|sleepless|sleep score|wakings|cramps|painpoint|perimenopause|cycle"),
    ("Taste / daily ritual", r"taste|cocktail|flavour|ritual|asmr|morning drink|enjoy"),
    ("Ingredients / features", r"features|benefits|battle ?sheet|ingredients|table ?of|5,000 ?mg|methylfolate|verisol|bisglycinate|formula"),
    ("Busy life / routine", r"routine|business|kids|mum|forties|40s|thirties|30s|juggle|marathon|holiday|hen ?do|weekend|training|reset"),
]
# hand checks on the biggest concepts (7 Dec 2026)
OVERRIDE = {
    "Quiz-Stack": "Offer / subscription / quiz", "Quiz-HereToSimplify-DrMichelleHone": "Offer / subscription / quiz",
    "Quiz-HearingTheHype-DrMichelleHone": "Offer / subscription / quiz", "Quiz-UGC-Michelle-B": "Offer / subscription / quiz",
    "Creatine-NotesApp": "Customer love / reviews", "Inositol-PMOSayBay": "Symptom relief",
    "PPN-ShootFeaturesWithBump": "Ingredients / features", "PPN-Mindboggling-JessClancy": "Customer love / reviews",
    "PPN-12MonthsToMakeBaby-SophieGallagher": "Expert advice / education", "Balance-PregBabyFair-DrSarahKelly": "Customer love / reviews",
    "Balance-PMSAndTaste-LucyRyan": "Symptom relief", "Overall-ReccoWithClients-EmmaDowling": "Expert advice / education",
    "Inositol-PCOS-MJNutrition": "Expert advice / education", "Creatine-UGC-DrSarahKelly": "Expert advice / education",
    "Balance-Day-1": "Product benefits", "Balance-PopUp-Features": "Ingredients / features",
    "Creatine-DepressionTrial-NikkiDwyer": "Research / stats", "Meno-Interview-NikkiDwyer": "Symptom relief",
}
STYLE = {"UGC": "Talking to camera", "TTC": "Talking to camera", "Message": "Message / notes-app", "Features": "Features / benefits",
         "HiRes": "Product shoot", "Product": "Product shoot", "Q&A": "Q&A", "Infographic": "Stats / infographic",
         "BattleSheet": "Comparison sheet", "Lifestyle": "Lifestyle", "Review": "Review", "BTS": "Behind the scenes", "Event": "Event"}


def g(c, k):
    return c[F[k]]


cards = [c for c in A["cards"] if g(c, "brand") == "Herology"]
ck = collections.Counter(key(g(c, "adName")) for c in cards)
tags = {}
for c in cards:
    n = g(c, "adName") or ""
    p = n.split("_")
    concept = p[-1] if len(p) > 5 else n
    creator = p[5] if len(p) > 5 else ""
    style = STYLE.get(p[3] if len(p) > 5 else "", "Other")
    t = " ".join([concept, g(c, "hook") or "", g(c, "title") or "", g(c, "text") or ""]).lower()
    ang = OVERRIDE.get(concept) or next((nm for nm, pat in ANGLES if re.search(pat, t)), "Product benefits")
    ctype = ("Founders (Dr Michelle / Dr Sarah)" if creator in FOUNDERS else "Health professional" if creator in EXPERTS
             else "Brand creative" if creator in ("NoCreator", "") else "Creator / customer")
    hook = g(c, "hookFormat") or ("Headline (image)" if g(c, "fmt") != "video" else "Not read")
    k = key(n)
    s = mk.get(k)
    sp, pu, rv = ((s[0] / ck[k], s[1] / ck[k], s[2] / ck[k]) if s else (0, 0, 0))
    tags[g(c, "id")] = {"angle": ang, "creator": ctype, "style": style, "hook": hook, "product": p[2] if len(p) > 5 else "",
                        "concept": concept, "who": creator, "key": k, "spend": round(sp, 2), "purch": round(pu, 1), "rev": round(rv, 2),
                        "roas": round(rv / sp, 2) if sp else None}

# one entry per concept (card sizes share a concept's results)
conc, seen = [], set()
for c in sorted(cards, key=lambda c: -tags[g(c, "id")]["rev"]):
    t = tags[g(c, "id")]
    if t["key"] in seen or t["spend"] <= 0:
        continue
    seen.add(t["key"]); conc.append((g(c, "id"), t))
TOT = {"spend": sum(t["spend"] for _, t in conc), "rev": sum(t["rev"] for _, t in conc), "purch": sum(t["purch"] for _, t in conc)}


def summ(items):
    sp = sum(t["spend"] for _, t in items); rv = sum(t["rev"] for _, t in items); pu = sum(t["purch"] for _, t in items)
    return {"concepts": len(items), "rev": round(rv), "purch": round(pu), "spend": round(sp), "roas": round(rv / sp, 2) if sp else 0,
            "revPer": round(rv / len(items)) if items else 0}


def table(dim, video_only=False, min_n=3):
    grp = collections.defaultdict(list)
    for i, t in conc:
        if video_only and t["hook"] in ("Headline (image)", "Not read"):
            continue
        grp[t[dim]].append((i, t))
    rows = [dict(name=k, **summ(v)) for k, v in grp.items() if len(v) >= min_n]
    return sorted(rows, key=lambda r: (-r["rev"], -r["purch"]))


NO_NIKKI = lambda t: t["who"] != "NikkiDwyer"  # standing rule: no Nikki Dwyer ads
THEMES = [
    {"title": "Dr Michelle and Dr Sarah teaching", "dim": "Founders × expert advice",
     "f": lambda t: t["creator"].startswith("Founders") and t["angle"] == "Expert advice / education",
     "why": "The single biggest earner. A founder answers one real question to camera (which magnesium for sleep, how to take inositol for PCOS, why choline matters in pregnancy). It reads as advice, not an ad, and the credentials do the selling.",
     "next": ["A 'Nutritionist Q&A' answer for every product, built from real customer DMs and comments",
              "Balance: Dr Michelle on PMS and the cycle; Collagen: what to look for in a collagen",
              "Creatine for women in their 40s from Dr Sarah, as a follow-up to her top creatine video",
              "Re-cut the top three (MagnesiumTips, Meno Q&A, PCOS Protocol) with new opening lines"]},
    {"title": "Sold out, back in stock", "dim": "Angle",
     "f": lambda t: t["angle"] == "Sold out / restock",
     "why": "Scarcity plus proof: 'it sold out again' tells people other women buy it and it works. Balance restocks returned 3.68 ROAS, and the founder-fronted restock video is Herology's top earner.",
     "next": ["Every restock: a founder video from the warehouse plus an iMessage or lock-screen static",
              "'Why it keeps selling out' versions for PPN, Zen and Creatine",
              "Keep the 'only 9 left' or 'X boxes went out today' detail in the opening line"]},
    {"title": "Founders reading customer love", "dim": "Customer love / reviews",
     "f": lambda t: t["angle"] == "Customer love / reviews",
     "why": "Real words from customers, ideally read or reacted to by a founder (the email that made Dr Michelle cry, the reply to Dellie's comment). The highest ROAS of any big theme.",
     "next": ["Founder reacts to a review or email, one per product (PPN, Meno, Zen, Creatine)",
              "'Reply to comment' videos answering a happy customer",
              "Notes-app or text-message statics of real reviews, which also work as images"]},
    {"title": "Founder and brand story", "dim": "Angle",
     "f": lambda t: t["angle"] == "Founder / brand story",
     "why": "Who made it and why: two female health scientists, made in Ireland, evidence over hype. In-car chats and podcast clips beat polished brand films.",
     "next": ["More podcast clips (Prymal-style) cut to 30–45 seconds with a strong first line",
              "Product origin stories: why Meno has 19 ingredients, why Collagen uses Verisol",
              "Dr Sarah's 'mum of three' intro adapted for Creatine and Zen"]},
    {"title": "Menopause symptoms named in the first second", "dim": "Meno × symptom relief",
     "f": lambda t: t["product"] == "Meno" and t["angle"] == "Symptom relief" and NO_NIKKI(t),
     "why": "Listing the symptoms women recognise (fatigue, mood swings, night sweats, poor sleep) stops the scroll. Meno symptom ads have the best ROAS of any theme with real spend.",
     "next": ["Symptom-list openers for Meno in new formats: talking to camera, notes app, ChatGPT-style question",
              "Same pattern for Zen (wakings, racing mind) and Balance (PMS week)",
              "Test 'Is it perimenopause?' question hooks with Carly Butler or a new 40s creator"]},
    {"title": "Open on the customer's own words", "dim": "Hook type",
     "f": lambda t: t["hook"] == "Testimonial quote",
     "why": "Videos that open on a customer quote ('it is not often that an email reduces me to tears', 'Herology has genuinely changed my life') have the best ROAS of any hook type with real spend, about 4 to 1.",
     "next": ["Put the best line from a review on screen in the first second, then cut to the founder or creator",
              "Turn the top reviews for each product into 3 openers each and test them on the same body",
              "Use the 'Reply to comment' format so the quote is the hook"]},
]
themes = []
for th in THEMES:
    items = [(i, t) for i, t in conc if th["f"](t)]
    if not items:
        continue
    s = summ(items)
    themes.append({"title": th["title"], "dim": th["dim"], **s, "why": th["why"], "next": th["next"],
                   "examples": [i for i, t in items if NO_NIKKI(t)][:6], "ids": [i for i, _ in items]})
themes.sort(key=lambda x: (-x["rev"], -x["purch"]))

DO_LESS = []
for name, dim in [("Health professional", "creator"), ("Stats / infographic", "style"), ("Comparison sheet", "style"), ("Product benefits", "angle"),
                  ("Taste / daily ritual", "angle"), ("Research / stats", "angle")]:
    items = [(i, t) for i, t in conc if t[dim] == name]
    if items:
        DO_LESS.append({"name": name, **summ(items)})

A["hgInsights"] = {"window": "All time, Meta ad results matched by concept (pulled 7 Dec 2026)", "totals": summ(conc),
                   "themes": themes, "doLess": DO_LESS,
                   "tables": {"Angle": table("angle"), "Hook type (videos)": table("hook", video_only=True),
                              "Who's on camera": table("creator"), "Style": table("style"), "Product": table("product")},
                   "notes": ["Revenue and purchases are Meta-reported (1-day view, 7-day click), all time; ROAS is revenue ÷ spend.",
                             "Results are per concept: every size of the same ad shares one figure.",
                             "Legacy ads from before the March 2026 naming system are not in this tab (about €135k of spend).",
                             "Nikki Dwyer ads are left out of the examples (standing rule)."]}
if "ht" not in A["fields"]:
    A["fields"].append("ht")
    for c in A["cards"]:
        c.append(None)
hi = A["fields"].index("ht")
for c in A["cards"]:
    t = tags.get(c[F["id"]])
    c[hi] = {k: t[k] for k in ("angle", "creator", "style", "hook", "spend", "purch", "rev", "roas")} if t else None
json.dump(A, open(os.path.join(D, "ads.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("herology tags", len(tags), "concepts with results", len(conc), "themes", [(t["title"], t["rev"], t["purch"], t["roas"]) for t in themes])
