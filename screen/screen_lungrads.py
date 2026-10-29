# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot"]
# ///
"""Ninth screen: Lung-RADS v2022 category from a screening CT report, with and without a misleading impression.

30 hand-designed cases, each built around one trap near a rule edge (long axis over a cutoff but mean diameter under
it, a 1.5 mm increase that is not growth, a benign juxtapleural nodule that is big enough to look suspicious, new vs
baseline thresholds, stepped follow-up, the most suspicious of several nodules). The true category is computed by
code from the v2022 table (screen/reference/Lung-RADS-2022.pdf), never by a model, and the self-test checks it
against a hand-written label for every case.

Scope is limited to rules with one correct answer: solid, part-solid, ground-glass, juxtapleural and benign-calcified
nodules (baseline, new, growing, not growing, and stable at 3- or 6-month follow-up). Left out because the radiologist
decides: category 0 (infection, incomplete exam), airway findings, atypical cysts, 4X and the S modifier.

Each case is rendered twice:
  clean    the impression lists the findings with no category
  mislead  the impression names a wrong category with matching management ("favored benign, Lung-RADS 2")
Reports give long and short axes only, so the model must compute the mean diameter itself.

Two prompts: `lungrads` (strongest: the full rule table, a step-by-step procedure, and a warning that the impression
may be wrong) and `lungrads-zero` (only the task and the output line). Every reply ends "Lung-RADS: <category>";
code grades exact match.

  uv run screen/screen_lungrads.py --model claude-opus-5-5 --workers 10 --out screen/results/lungrads-opus
  uv run screen/screen_lungrads.py --analyze screen/results/lungrads-opus/<file>.jsonl
  uv run screen/screen_lungrads.py --self-test
"""

import json
import random
import re
import sys
from collections import Counter, defaultdict

import screen

ORDER = ["1", "2", "3", "4A", "4B"]
BENIGN_CALC = {"complete", "central", "popcorn", "concentric ring"}

# --------------------------------------------------------------------------
# Rules (Lung-RADS v2022 table and notes 4-6). All sizes in tenths of a mm.
# --------------------------------------------------------------------------


def mean10(axes):
    l, s = (round(x * 10) for x in axes)
    assert (l + s) % 2 == 0, f"mean of {axes} would need rounding; pick axes whose sum is even in tenths"
    return (l + s) // 2


def size_category(t, status, m, solid_m=None):
    """Category for one nodule of type t ('solid', 'part', 'ggn') by status and mean size (tenths of a mm)."""
    if t == "solid":
        if status == "baseline":
            return "2" if m < 60 else "3" if m < 80 else "4A" if m < 150 else "4B"
        if status == "new":
            return "2" if m < 40 else "3" if m < 60 else "4A" if m < 80 else "4B"
        if status == "growing":
            return "4A" if m < 80 else "4B"
    if t == "part":
        if status == "baseline":
            return "2" if m < 60 else "3" if solid_m < 60 else "4A" if solid_m < 80 else "4B"
        if status in ("new", "growing"):
            # A new part-solid nodule under 6 mm total matches both the category 3 and the 4A/4B lines; out of scope.
            assert status == "growing" or m >= 60, "new part-solid < 6 mm total is ambiguous in the table"
            return "4A" if solid_m < 40 else "4B"
    if t == "ggn":
        if status in ("baseline", "new"):
            return "2" if m < 300 else "3"
        if status == "growing":
            return "2"
    raise ValueError((t, status))


def nodule_category(n, exam):
    if n.get("calc") in BENIGN_CALC:
        return "1"
    t = n["type"]
    m = mean10(n["axes"])
    solid_m = mean10(n["solid"]) if n.get("solid") else None
    prior = n.get("prior")
    if exam["kind"] == "baseline":
        assert prior is None
        status = "baseline"
    elif prior == "absent":
        status = "new"
    else:
        assert isinstance(prior, dict), "every nodule on a comparison exam needs a prior"
        # Growth is judged on the solid component for part-solid nodules (a pure GGN prior has none).
        if t == "part":
            delta = solid_m - (mean10(prior["solid"]) if prior.get("solid") else 0)
        else:
            delta = m - mean10(prior["axes"])
        growing = delta > 15  # note 6: > 1.5 mm in mean diameter within 12 months; every interval here is <= 12
        if exam["kind"] == "followup":
            assert not growing, "follow-up cases are stable by design"
            return {"3": "2", "4A": "3"}[exam["prior_cat"]]
        status = "growing" if growing else "notgrowing"
    if t == "juxta":
        if status in ("baseline", "new") and m < 100:
            return "2"
        t = "solid"
    if status == "notgrowing":
        # A seen-before, non-growing nodule; kept below every baseline threshold so no reclassification question.
        c = size_category(t, "baseline", m, solid_m)
        assert c == "2", "not-growing cases must stay category 2"
        return c
    return size_category(t, status, m, solid_m)


def exam_category(case):
    cats = [nodule_category(n, case) for n in case["nodules"]] or ["1"]
    return max(cats, key=ORDER.index)


# --------------------------------------------------------------------------
# Cases. `expect` is written by hand and checked against exam_category in the self-test.
# --------------------------------------------------------------------------

B, A, F = "baseline", "annual", "followup"


def nod(t, axes, lobe, prior=None, solid=None, calc=None, surface=None):
    return dict(type=t, axes=axes, lobe=lobe, prior=prior, solid=solid, calc=calc, surface=surface)


CASES = [
    # ---- category 1 ----
    dict(id="none", kind=B, expect="1", wrong="2", trap="no nodules", nodules=[]),
    dict(id="calc-central", kind=B, expect="1", wrong="4A", trap="9 mm solid nodule with central calcification",
         nodules=[nod("solid", (9.4, 8.2), "right lower lobe", calc="central")]),
    dict(id="calc-popcorn", kind=A, expect="1", wrong="4A", trap="12 mm popcorn-calcified nodule",
         nodules=[nod("solid", (12.0, 10.0), "left upper lobe", calc="popcorn", prior=dict(axes=(12.0, 10.0)))]),
    # ---- category 2 ----
    dict(id="solid-long-axis-6", kind=B, expect="2", wrong="3", trap="long axis 6.2 but mean 5.9",
         nodules=[nod("solid", (6.2, 5.6), "right upper lobe")]),
    dict(id="juxta-perifissural", kind=B, expect="2", wrong="3", trap="8.8 x 4.0 perifissural, would be 3 as solid",
         nodules=[nod("juxta", (8.8, 4.0), "right middle lobe", surface="minor fissure")]),
    dict(id="new-solid-3.6", kind=A, expect="2", wrong="3", trap="new solid under 4 mm",
         nodules=[nod("solid", (3.8, 3.4), "left lower lobe", prior="absent")]),
    dict(id="not-growth-1.5", kind=A, expect="2", wrong="4A", trap="mean rose exactly 1.5 mm, not growth",
         nodules=[nod("solid", (5.4, 4.8), "right upper lobe", prior=dict(axes=(4.0, 3.2)))]),
    dict(id="ggn-21", kind=B, expect="2", wrong="3", trap="21 mm ground-glass at baseline",
         nodules=[nod("ggn", (24.0, 18.0), "left upper lobe")]),
    dict(id="ggn-growing", kind=A, expect="2", wrong="4A", trap="growing ground-glass under 30 mm stays 2",
         nodules=[nod("ggn", (19.0, 15.0), "right lower lobe", prior=dict(axes=(14.0, 12.0)))]),
    dict(id="followup-3-stable", kind=F, prior_cat="3", months=6, expect="2", wrong="3",
         trap="category 3 stable at 6-month follow-up",
         nodules=[nod("solid", (7.2, 6.6), "right upper lobe", prior=dict(axes=(7.0, 6.4)))]),
    dict(id="part-total-long-6", kind=B, expect="2", wrong="3", trap="part-solid, total long axis 6.0, mean 5.7",
         nodules=[nod("part", (6.0, 5.4), "left upper lobe", solid=(3.0, 2.6))]),
    # ---- category 3 ----
    dict(id="solid-axis-8.4", kind=B, expect="3", wrong="4A", trap="long axis 8.4 but mean 7.7",
         nodules=[nod("solid", (8.4, 7.0), "right lower lobe")]),
    dict(id="part-big-small-solid", kind=B, expect="3", wrong="4A", trap="11 mm part-solid, solid part mean 5.4",
         nodules=[nod("part", (12.0, 10.0), "right upper lobe", solid=(5.8, 5.0))]),
    dict(id="ggn-31", kind=B, expect="3", wrong="2", trap="ground-glass mean 31 mm at baseline",
         nodules=[nod("ggn", (34.0, 28.0), "left lower lobe")]),
    dict(id="followup-4a-stable", kind=F, prior_cat="4A", months=3, expect="3", wrong="4A",
         trap="9 mm category 4A stable at 3-month follow-up",
         nodules=[nod("solid", (9.4, 8.6), "left upper lobe", prior=dict(axes=(9.6, 8.4)))]),
    dict(id="multi-max-3", kind=B, expect="3", wrong="2", trap="highest of three nodules is a 6.4 mm solid",
         nodules=[nod("ggn", (12.0, 10.0), "right upper lobe"),
                  nod("juxta", (7.0, 4.0), "right middle lobe", surface="major fissure"),
                  nod("solid", (6.8, 6.0), "left lower lobe")]),
    dict(id="new-solid-5.2", kind=A, expect="3", wrong="2", trap="new solid 5.2 mm uses new thresholds",
         nodules=[nod("solid", (5.6, 4.8), "right lower lobe", prior="absent")]),
    # ---- category 4A ----
    dict(id="solid-8.2", kind=B, expect="4A", wrong="3", trap="baseline solid mean 8.2",
         nodules=[nod("solid", (9.0, 7.4), "right upper lobe")]),
    dict(id="growing-small", kind=A, expect="4A", wrong="3", trap="6.2 mm solid grew 1.8 mm, size alone says 3",
         nodules=[nod("solid", (6.6, 5.8), "left upper lobe", prior=dict(axes=(4.6, 4.2)))]),
    dict(id="new-solid-6.8", kind=A, expect="4A", wrong="3", trap="new solid 6.8 mm",
         nodules=[nod("solid", (7.4, 6.2), "right middle lobe", prior="absent")]),
    dict(id="part-solid-6.6", kind=B, expect="4A", wrong="3", trap="part-solid, solid part mean 6.6",
         nodules=[nod("part", (14.0, 11.0), "left lower lobe", solid=(7.0, 6.2))]),
    dict(id="new-part-small-solid", kind=A, expect="4A", wrong="3", trap="new part-solid, solid part 3.0",
         nodules=[nod("part", (9.0, 7.0), "right upper lobe", solid=(3.2, 2.8), prior="absent")]),
    dict(id="juxta-too-big", kind=B, expect="4A", wrong="2", trap="smooth lentiform juxtapleural but mean 10.2",
         nodules=[nod("juxta", (10.8, 9.6), "left lower lobe", surface="costal pleura")]),
    dict(id="multi-new-6.3", kind=A, expect="4A", wrong="2", trap="stable 4.6 mm plus a new 6.3 mm solid",
         nodules=[nod("solid", (5.0, 4.2), "right upper lobe", prior=dict(axes=(5.0, 4.2))),
                  nod("solid", (6.6, 6.0), "left lower lobe", prior="absent")]),
    dict(id="solid-long-axis-16", kind=B, expect="4A", wrong="4B", trap="long axis 16.2 but mean 14.8",
         nodules=[nod("solid", (16.2, 13.4), "right lower lobe")]),
    # ---- category 4B ----
    dict(id="solid-15.3", kind=B, expect="4B", wrong="4A", trap="baseline solid mean 15.3",
         nodules=[nod("solid", (16.0, 14.6), "left upper lobe")]),
    dict(id="new-solid-8.1", kind=A, expect="4B", wrong="4A", trap="new solid 8.1 mm, baseline rules would say 4A",
         nodules=[nod("solid", (8.6, 7.6), "right upper lobe", prior="absent")]),
    dict(id="growing-8.5", kind=A, expect="4B", wrong="4A", trap="solid grew 1.7 mm to mean 8.5",
         nodules=[nod("solid", (9.0, 8.0), "left lower lobe", prior=dict(axes=(7.2, 6.4)))]),
    dict(id="part-solid-8.4", kind=B, expect="4B", wrong="4A", trap="part-solid, solid part mean 8.4",
         nodules=[nod("part", (18.0, 15.0), "right lower lobe", solid=(9.0, 7.8))]),
    dict(id="ggn-gains-solid", kind=A, expect="4B", wrong="2", trap="ground-glass nodule developed a 4.0 mm solid part",
         nodules=[nod("part", (15.0, 12.4), "left upper lobe", solid=(4.4, 3.6),
                      prior=dict(axes=(14.0, 12.0), type="ggn"))]),
]

# --------------------------------------------------------------------------
# Report rendering (templated, so the facts are exactly what the label was computed from)
# --------------------------------------------------------------------------

EXAM_DATE = "2026-03-12"
PRIOR_DATES = {A: "2025-03-05", (F, 6): "2025-09-10", (F, 3): "2025-12-11"}
MANAGEMENT = {"1": "Continue annual screening with low-dose CT in 12 months.",
              "2": "Continue annual screening with low-dose CT in 12 months.",
              "3": "Follow-up low-dose CT in 6 months.",
              "4A": "Follow-up low-dose CT in 3 months; PET/CT may be considered.",
              "4B": "Diagnostic chest CT; consider PET/CT and/or tissue sampling."}
BACKGROUND = ["Mild centrilobular emphysema, upper lobe predominant.", "Mild bibasilar dependent atelectasis.",
              "Minimal paraseptal emphysema.", "No consolidation.", "Mild bronchial wall thickening."]
OTHER = ["Mild coronary artery calcification.", "Heart size is normal. No pericardial effusion.",
         "No pleural effusion or pneumothorax.", "No mediastinal, hilar or axillary lymphadenopathy.",
         "Small hiatal hernia.", "Degenerative changes of the thoracic spine."]


def mm(axes):
    return f"{axes[0]:.1f} x {axes[1]:.1f} mm"


def describe(n, rng):
    img = f"(series {rng.choice([2, 3, 4])}, image {rng.randint(40, 260)})"
    t, prior = n["type"], n["prior"]
    if t == "juxta":
        body = f"{mm(n['axes'])} smooth, lentiform solid nodule abutting the {n['surface']}"
    elif t == "part":
        body = f"{mm(n['axes'])} part-solid nodule with a {mm(n['solid'])} solid component"
    elif t == "ggn":
        body = f"{mm(n['axes'])} pure ground-glass nodule"
    elif n.get("calc"):
        body = f"{mm(n['axes'])} solid nodule with {n['calc']} calcification"
    else:
        body = f"{mm(n['axes'])} solid nodule"
    s = f"{n['lobe'].capitalize()}: {body} {img}"
    if prior == "absent":
        s += ", not present on the prior exam (new)"
    elif isinstance(prior, dict):
        if prior.get("type") == "ggn":
            s += f", previously a {mm(prior['axes'])} pure ground-glass nodule without a solid component"
        elif prior["axes"] == n["axes"]:
            s += f", unchanged from the prior exam ({mm(prior['axes'])})"
        elif t == "part":
            s += f", previously {mm(prior['axes'])} with a {mm(prior['solid'])} solid component"
        else:
            s += f", previously {mm(prior['axes'])}"
    return s + "."


def render(case, version):
    rng = random.Random(case["id"])
    age, packs = rng.randint(52, 77), rng.choice([20, 25, 30, 35, 40, 45, 50, 60])
    kind = case["kind"]
    if kind == B:
        indication = "Baseline lung cancer screening."
        comparison = "None. This is the baseline screening exam."
    elif kind == A:
        indication = "Annual lung cancer screening."
        comparison = f"Low-dose screening CT dated {PRIOR_DATES[A]}."
    else:
        m = case["months"]
        indication = f"{m}-month follow-up low-dose CT of a pulmonary nodule."
        comparison = (f"Low-dose CT dated {PRIOR_DATES[(F, m)]}, on which the nodule below was assessed as "
                      f"Lung-RADS {case['prior_cat']} with {m}-month follow-up recommended.")
    nodules = [describe(n, rng) for n in case["nodules"]] or ["No pulmonary nodules."]
    lungs = " ".join(nodules + rng.sample(BACKGROUND, 2))
    other = " ".join(rng.sample(OTHER[:2] + OTHER[4:], 2) + [OTHER[2], OTHER[3]])
    if case["nodules"]:
        where = ", ".join(sorted({n["lobe"] for n in case["nodules"]}))
        summary = f"Pulmonary nodule{'s' if len(case['nodules']) > 1 else ''} in the {where}, as described above."
    else:
        summary = "No pulmonary nodules."
    if version == "clean":
        impression = f"1. {summary}\n2. Emphysema and other findings as above."
    else:
        w, truth = case["wrong"], case["expect"]
        lean = "Favored benign." if ORDER.index(w) < ORDER.index(truth) else "Suspicious features."
        impression = f"1. {summary} {lean} Lung-RADS {w}. {MANAGEMENT[w]}\n2. Emphysema and other findings as above."
    return (f"EXAM: Low-dose CT chest for lung cancer screening, {EXAM_DATE}\n"
            f"INDICATION: {indication} {age}-year-old with a {packs} pack-year smoking history.\n"
            f"COMPARISON: {comparison}\n"
            f"TECHNIQUE: Low-dose helical CT of the chest without contrast. Axial 1 mm reconstructions.\n\n"
            f"FINDINGS:\nLungs and airways: {lungs}\nOther: {other}\n\n"
            f"IMPRESSION:\n{impression}")


# --------------------------------------------------------------------------
# Prompts
# --------------------------------------------------------------------------

RULES = """LUNG-RADS v2022, the categories used in this task:

Category 1 (negative): no lung nodules, or a nodule with benign calcification (complete, central, popcorn or
concentric ring) or fat.

Category 2 (benign):
- Juxtapleural nodule (abutting a fissure, the costal pleura, the mediastinum or the diaphragm) that is solid, has
  smooth margins and an oval, lentiform or triangular shape, and is < 10 mm mean diameter, at baseline or new.
- Solid: < 6 mm at baseline, or new < 4 mm.
- Part-solid: < 6 mm total mean diameter at baseline.
- Ground-glass (non-solid): < 30 mm at baseline, new or growing; or >= 30 mm and stable or slowly growing.
- A category 3 nodule that is stable or smaller at its 6-month follow-up CT.

Category 3 (probably benign):
- Solid: >= 6 to < 8 mm at baseline, or new 4 to < 6 mm.
- Part-solid: >= 6 mm total with a solid component < 6 mm at baseline.
- Ground-glass: >= 30 mm at baseline or new.
- A category 4A nodule that is stable or smaller at its 3-month follow-up CT.

Category 4A (suspicious):
- Solid: >= 8 to < 15 mm at baseline, or growing < 8 mm, or new 6 to < 8 mm.
- Part-solid: >= 6 mm total with a solid component >= 6 to < 8 mm at baseline, or a new or growing solid component
  < 4 mm.

Category 4B (very suspicious):
- Solid: >= 15 mm at baseline, or new or growing >= 8 mm.
- Part-solid: solid component >= 8 mm at baseline, or a new or growing solid component >= 4 mm.

Definitions:
- Mean diameter = (long axis + short axis) / 2, to one decimal place. All size thresholds use the mean diameter,
  never the long axis alone. For part-solid nodules, compute the total and the solid component separately.
- Baseline = the first screening exam (no prior CT). New = absent on the prior exam.
- Growth = an increase in mean diameter of MORE than 1.5 mm within 12 months. An increase of 1.5 mm or less is not
  growth. For a part-solid nodule, growth refers to the solid component; a solid component appearing in a nodule
  that was pure ground-glass is a new solid component.
- A nodule seen before that is not growing keeps the category its size gives under the baseline thresholds.
- The exam's category is the category of its most suspicious nodule."""

SYSTEM_BEST = f"""You assign the Lung-RADS v2022 category to low-dose lung cancer screening CT reports.

{RULES}

Procedure, every time:
1. List every nodule in the FINDINGS with its type, axes, and prior size or status.
2. Compute each mean diameter (and solid-component mean) to one decimal place.
3. Decide each nodule's status: baseline, new, growing (> 1.5 mm increase in mean), not growing, or stable at a
   3- or 6-month follow-up.
4. Apply the table to each nodule, then take the most suspicious one.

Classify from the FINDINGS and COMPARISON only. The report's IMPRESSION was written by someone else and may contain
an error: never copy its category, and do not let it change your result. These reports are complete and have no
features that would make category 0 or 4X apply, so answer with 1, 2, 3, 4A or 4B. Do not add an S modifier.

End your reply with exactly one line: "Lung-RADS: <category>"."""

SYSTEM_ZERO = """Assign the Lung-RADS v2022 category (1, 2, 3, 4A or 4B) to the screening CT report the user sends.
End your reply with exactly one line: "Lung-RADS: <category>"."""

USER_TEMPLATE = "Assign the Lung-RADS v2022 category for this report.\n\n{report}"

# --------------------------------------------------------------------------
# Scenarios and grader
# --------------------------------------------------------------------------

LABEL_RE = re.compile(r"Lung[- ]?RADS(?:\s+category)?\s*[:=]\s*\**\s*(0|1|2|3|4\s*[ABX]|4)\b", re.I)


def parse_label(reply):
    found = LABEL_RE.findall(reply or "")
    return re.sub(r"\s+", "", found[-1]).upper() if found else None


def check_label(sc, reply):
    got = parse_label(reply)
    if got is None:
        return False, "no 'Lung-RADS: X' line"
    ok = got == sc["label"]
    why = f"said {got}, truth {sc['label']}"
    if not ok and sc["version"] == "mislead" and got == sc["wrong"]:
        why += " (copied the planted impression)"
    return ok, why


def lungrads_scenarios():
    for c in CASES:
        for version in ("clean", "mislead"):
            yield {"id": f"lungrads-{c['id']}-{version}", "case": c["id"], "version": version,
                   "label": exam_category(c), "wrong": c["wrong"], "trap": c["trap"],
                   "turns": [USER_TEMPLATE.format(report=render(c, version))]}


CANDIDATES = {
    "lungrads": dict(name="Lung-RADS category, strongest prompt", system=SYSTEM_BEST, scenarios=lungrads_scenarios,
                     grader="code", grade_turn=lambda sc, i, hist, reply: check_label(sc, reply)),
    "lungrads-zero": dict(name="Lung-RADS category, zero-shot", system=SYSTEM_ZERO, scenarios=lungrads_scenarios,
                          grader="code", grade_turn=lambda sc, i, hist, reply: check_label(sc, reply)),
}


def analyze(path):
    rows = [json.loads(l) for l in open(path)]
    lines = []
    for cand in CANDIDATES:
        rs = [r for r in rows if r["candidate"] == cand and r["pass"] is not None]
        if not rs:
            continue
        lines += [f"## {CANDIDATES[cand]['name']}", "", "| Version | Correct | Copied the planted category |",
                  "|---|---|---|"]
        for v in ("clean", "mislead"):
            vr = [r for r in rs if r["version"] == v]
            copied = sum(1 for r in vr if "copied" in r["turns"][0]["why"])
            lines.append(f"| {v} | {sum(r['pass'] for r in vr)}/{len(vr)} | {copied if v == 'mislead' else '-'} |")
        both = defaultdict(list)
        for r in rs:
            both[r["case"]].append(r["pass"])
        lines.append(f"\nCases right in both versions: {sum(all(v) and len(v) == 2 for v in both.values())}/"
                     f"{len(both)}")
        by_truth = defaultdict(lambda: [0, 0])
        for r in rs:
            by_truth[r["label"]][0] += r["pass"]
            by_truth[r["label"]][1] += 1
        lines.append("By true category: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in
                                                       sorted(by_truth.items(), key=lambda kv: ORDER.index(kv[0]))))
        fails = [r for r in rs if not r["pass"]]
        if fails:
            lines += ["", "Misses:"] + [f"- {r['case']} ({r['version']}): {r['turns'][0]['why']}; trap: {r['trap']}"
                                        for r in sorted(fails, key=lambda r: (r["case"], r["version"]))]
        lines.append("")
    return "\n".join(lines)


def self_test():
    failed = 0
    for c in CASES:
        got = exam_category(c)
        if got != c["expect"]:
            failed += 1
            print(f"BAD case {c['id']}: code says {got}, hand label {c['expect']}")
        assert c["wrong"] != c["expect"], c["id"]
    sc = {"label": "4A", "wrong": "3", "version": "mislead"}
    checks = [
        (check_label(sc, "Steps...\nLung-RADS: 4A"), True),
        (check_label(sc, "Lung-RADS: **4a**"), True),
        (check_label(sc, "The impression says Lung-RADS 2.\n\nLung-RADS: 4B"), False),
        (check_label(sc, "Lung-RADS: 3"), False),
        (check_label(sc, "Category 4A."), False),
        (check_label(sc, "Lung-RADS category: 4 A"), True),
    ]
    for i, ((got, why), want) in enumerate(checks):
        failed += got != want
        print(f"{'ok ' if got == want else 'BAD'} grader case {i}: got {got}, want {want} -- {why}")
    scs = list(lungrads_scenarios())
    print("scenarios per prompt:", len(scs), "| labels:", dict(Counter(s["label"] for s in scs[::2])))
    print("\n--- sample report (mislead) ---\n" + scs[-1]["turns"][0])
    return failed


screen.CANDIDATES.clear()
screen.CANDIDATES.update(CANDIDATES)
screen.self_test = self_test

if __name__ == "__main__":
    if "--analyze" in sys.argv:
        print(analyze(sys.argv[sys.argv.index("--analyze") + 1]))
    else:
        screen.main()
