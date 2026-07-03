"""Berechnungslogik für den Umweltrentabilitäts- und Gesamtscore."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from app import db


@dataclass
class ScenarioScore:
    scenario_id: int
    name: str
    capex: float
    opex_betrieb: float
    ghg_factor: float
    ghg_reduction: float        # 1 - ghg_factor
    ghg_rank: int               # 1 = beste Reduktion
    quant_score: float          # 1..10
    qual_score: float           # 1..10 (kann nan sein bei 0 Antworten)
    final_score: float          # 1..10 (kann nan sein bei 0 Antworten)
    hf_scores: dict[int, float] = field(default_factory=dict)   # hf_id -> Score 1..10


def _normalize_lower_is_better(values: list[float]) -> list[float]:
    """Min-Max-Normalisierung, 1 = bester (niedrigster) Wert."""
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi == lo:
        return [0.5] * len(values)
    return [1 - (v - lo) / (hi - lo) for v in values]


def _normalize_higher_is_better(values: list[float]) -> list[float]:
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi == lo:
        return [0.5] * len(values)
    return [(v - lo) / (hi - lo) for v in values]


def _to_1_10(x: float) -> float:
    return 1.0 + x * 9.0


def _avg(values: Iterable[float]) -> float | None:
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def compute_scenario_scores(user_group_id: int | None = None) -> list[ScenarioScore]:
    """Berechne alle Szenario-Scores; optional gefiltert auf eine Nutzer:innengruppe."""
    scenarios = [dict(r) for r in db.list_scenarios()]
    handlungsfelder = [dict(r) for r in db.list_handlungsfelder()]
    questions = [dict(r) for r in db.list_questions()]
    ratings = db.fetch_all_ratings(user_group_id=user_group_id)

    if not scenarios:
        return []

    # ---- Quantitativ -----------------------------------------------------
    capex_vals = [s["capex"] for s in scenarios]
    opex_vals = [s["opex_betrieb"] for s in scenarios]
    ghg_red_vals = [1 - s["ghg_factor"] for s in scenarios]

    capex_norm = _normalize_lower_is_better(capex_vals)
    opex_norm = _normalize_lower_is_better(opex_vals)
    ghg_norm = _normalize_higher_is_better(ghg_red_vals)

    quant_scores = [
        _to_1_10((c + o + g) / 3)
        for c, o, g in zip(capex_norm, opex_norm, ghg_norm)
    ]

    # ---- THG-Reihung -----------------------------------------------------
    ghg_sorted = sorted(
        range(len(scenarios)), key=lambda i: ghg_red_vals[i], reverse=True
    )
    ghg_rank: dict[int, int] = {}
    last_val: float | None = None
    rank = 0
    for k, idx in enumerate(ghg_sorted, start=1):
        if last_val is None or ghg_red_vals[idx] != last_val:
            rank = k
            last_val = ghg_red_vals[idx]
        ghg_rank[idx] = rank

    # ---- Qualitativ ------------------------------------------------------
    # ratings: liste von Row(question_id, scenario_id, rating, user_group_id, handlungsfeld_id)
    hf_question_ids: dict[int, list[int]] = {}
    for q in questions:
        hf_question_ids.setdefault(q["handlungsfeld_id"], []).append(q["id"])

    # Avg rating pro (handlungsfeld_id, scenario_id)
    bucket: dict[tuple[int, int], list[int]] = {}
    for r in ratings:
        key = (int(r["handlungsfeld_id"]), int(r["scenario_id"]))
        bucket.setdefault(key, []).append(int(r["rating"]))

    hf_avg: dict[tuple[int, int], float | None] = {}
    for hf in handlungsfelder:
        for s in scenarios:
            vals = bucket.get((hf["id"], s["id"]), [])
            hf_avg[(hf["id"], s["id"])] = _avg(vals)

    # Gewichtetes Mittel über Handlungsfelder pro Szenario (1..5).
    weights_sum = sum(hf["weight"] for hf in handlungsfelder) or 1.0
    qual_1_5: dict[int, float | None] = {}
    for s in scenarios:
        weighted = 0.0
        total_weight = 0.0
        for hf in handlungsfelder:
            v = hf_avg[(hf["id"], s["id"])]
            if v is None:
                continue
            weighted += v * hf["weight"]
            total_weight += hf["weight"]
        if total_weight == 0:
            qual_1_5[s["id"]] = None
        else:
            qual_1_5[s["id"]] = weighted / total_weight if total_weight else None

    qual_scores: dict[int, float] = {}
    for s_id, val in qual_1_5.items():
        if val is None:
            qual_scores[s_id] = float("nan")
        else:
            qual_scores[s_id] = 1.0 + (val - 1.0) / 4.0 * 9.0

    # ---- Final -----------------------------------------------------------
    alpha = float(db.get_setting("quant_qual_ratio") or "0.4")
    alpha = max(0.0, min(1.0, alpha))

    results: list[ScenarioScore] = []
    for idx, s in enumerate(scenarios):
        qual = qual_scores[s["id"]]
        if qual != qual:  # NaN -> nur quant
            final = quant_scores[idx]
        else:
            final = alpha * quant_scores[idx] + (1 - alpha) * qual

        hf_scores_for_scenario: dict[int, float] = {}
        for hf in handlungsfelder:
            v = hf_avg[(hf["id"], s["id"])]
            if v is not None:
                hf_scores_for_scenario[hf["id"]] = 1.0 + (v - 1.0) / 4.0 * 9.0

        results.append(
            ScenarioScore(
                scenario_id=s["id"],
                name=s["name"],
                capex=s["capex"],
                opex_betrieb=s["opex_betrieb"],
                ghg_factor=s["ghg_factor"],
                ghg_reduction=ghg_red_vals[idx],
                ghg_rank=ghg_rank[idx],
                quant_score=quant_scores[idx],
                qual_score=qual,
                final_score=final,
                hf_scores=hf_scores_for_scenario,
            )
        )
    return results


def compute_qual_scores_from_ratings(
    ratings: dict[tuple[int, int], int]
) -> dict[int, float]:
    """Qualitative Szenario-Scores (1..10) aus einem In-Memory-Ratings-Dict.

    ``ratings``: ``{(question_id, scenario_id): 1..5}`` – typischerweise die
    Einzelbewertung einer einzelnen Person (z.B. ``st.session_state.my_ratings``).
    Verwendet dieselbe Handlungsfeld-Gewichtung wie :func:`compute_scenario_scores`.
    Liefert ``{scenario_id: score}`` (``nan`` wenn keine Daten vorliegen).
    """
    scenarios = [dict(r) for r in db.list_scenarios()]
    handlungsfelder = [dict(r) for r in db.list_handlungsfelder()]
    questions = [dict(r) for r in db.list_questions()]

    # question_id -> handlungsfeld_id
    q_hf: dict[int, int] = {int(q["id"]): int(q["handlungsfeld_id"]) for q in questions}

    # Bewertungen nach (handlungsfeld_id, scenario_id) bündeln.
    bucket: dict[tuple[int, int], list[int]] = {}
    for (q_id, s_id), rating in ratings.items():
        hf_id = q_hf.get(int(q_id))
        if hf_id is None:
            continue
        bucket.setdefault((hf_id, int(s_id)), []).append(int(rating))

    out: dict[int, float] = {}
    for s in scenarios:
        weighted = 0.0
        total_weight = 0.0
        for hf in handlungsfelder:
            vals = bucket.get((int(hf["id"]), int(s["id"])), [])
            avg = _avg(vals)
            if avg is None:
                continue
            weighted += avg * hf["weight"]
            total_weight += hf["weight"]
        if total_weight == 0:
            out[int(s["id"])] = float("nan")
        else:
            mean_1_5 = weighted / total_weight
            out[int(s["id"])] = 1.0 + (mean_1_5 - 1.0) / 4.0 * 9.0
    return out


def compute_personal_scores(
    ratings: dict[tuple[int, int], int]
) -> dict[int, dict[str, float]]:
    """Quant-, Qual- und Final-Score je Szenario für EINE Bewertung (In-Memory).

    ``ratings``: ``{(question_id, scenario_id): 1..5}``. Liefert
    ``{scenario_id: {"quant": .., "qual": .., "final": ..}}``.
    Der quantitative Score ist nutzerunabhängig (CAPEX/OPEX/THG); der
    qualitative Score stammt aus den eigenen Antworten. Das Verhältnis
    (``quant_qual_ratio``) entspricht der globalen Einstellung.
    """
    base = {s.scenario_id: s for s in compute_scenario_scores(user_group_id=None)}
    my_qual = compute_qual_scores_from_ratings(ratings)
    alpha = float(db.get_setting("quant_qual_ratio") or "0.4")
    alpha = max(0.0, min(1.0, alpha))

    out: dict[int, dict[str, float]] = {}
    for sid, s in base.items():
        q = s.quant_score
        ql = my_qual.get(sid, float("nan"))
        if ql != ql:  # NaN -> nur quantitativ
            final = q
        else:
            final = alpha * q + (1 - alpha) * ql
        out[sid] = {"quant": q, "qual": ql, "final": final}
    return out


def compute_group_breakdown() -> dict[int, list[ScenarioScore]]:
    """Berechne Scores pro Nutzergruppe (Gruppen ohne Antworten weggelassen)."""
    counts = db.count_responses_by_group()
    out: dict[int, list[ScenarioScore]] = {}
    for ug in db.list_user_groups():
        ug_id = int(ug["id"])
        if counts.get(ug_id, 0) == 0:
            continue
        out[ug_id] = compute_scenario_scores(user_group_id=ug_id)
    return out
