from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple


POSTURE_BUCKETS = [
    "Standing",
    "Bending",
    "Squatting",
    "Overhead Work",
    "Lying/Fallen",
    "Unknown",
]


def _norm_str(value: Any) -> str:
    return str(value).strip()


def normalize_posture(posture: Any) -> str:
    p = _norm_str(posture) or "Unknown"
    p_low = p.lower()

    if p_low in {"standing", "upright"}:
        return "Standing"
    if p_low in {"bending", "bend"}:
        return "Bending"
    if p_low in {"squatting", "squat", "kneeling"}:
        return "Squatting"
    if p_low in {"overhead work", "overhead"}:
        return "Overhead Work"
    if p_low in {"lying/fallen", "fallen", "lying"}:
        return "Lying/Fallen"

    return "Unknown"


def _normalize_missing_ppe_item(item: Any) -> str:
    s = _norm_str(item).lower()
    # Normalize common names used in UI/logic.
    aliases = {
        "helmet": "hardhat",
        "hard hat": "hardhat",
        "hard-hat": "hardhat",
        "vest": "safety vest",
        "high vis": "safety vest",
        "high-vis": "safety vest",
        "mask": "mask",
    }
    return aliases.get(s, s)


def build_safety_result(
    *, overall_status: str, workers: List[Dict[str, Any]], raw_counts: Dict[str, Any] | None
) -> Dict[str, Any]:
    """Build the canonical safety_result schema from existing computed outputs.

    This function does not run any ML/inference. It only repackages existing data.
    """

    normalized_workers = []
    for w in workers or []:
        wid = w.get("id") if "id" in w else w.get("worker_id")
        if wid is None:
            continue
        missing = w.get("missing") if "missing" in w else w.get("missing_ppe")
        missing_list = [
            _normalize_missing_ppe_item(x)
            for x in (missing or [])
            if _norm_str(x)
        ]
        normalized_workers.append(
            {
                "worker_id": int(wid),
                "posture": normalize_posture(w.get("posture")),
                "missing_ppe": missing_list,
                "severity": _norm_str(w.get("status") or w.get("severity") or "Safe") or "Safe",
            }
        )

    return {
        "overall_status": _norm_str(overall_status or "Safe") or "Safe",
        "workers": normalized_workers,
        "raw_counts": dict(raw_counts or {}),
    }


def compute_risk_distribution(safety_result: Dict[str, Any]) -> Dict[str, int]:
    workers = safety_result.get("workers") or []
    counts = Counter((w.get("severity") or "Safe") for w in workers)
    return {
        "Safe": int(counts.get("Safe", 0)),
        "Warning": int(counts.get("Warning", 0)),
        "Critical": int(counts.get("Critical", 0)),
    }


def compute_ppe_breakdown(safety_result: Dict[str, Any]) -> Dict[str, int]:
    workers = safety_result.get("workers") or []
    missing = []
    for w in workers:
        missing.extend(w.get("missing_ppe") or [])
    counts = Counter(missing)

    # Stable ordering for charts.
    ordered_keys = ["hardhat", "mask", "safety vest", "gloves", "boots", "goggles"]
    result: Dict[str, int] = {}
    for k in ordered_keys:
        if counts.get(k):
            result[k] = int(counts[k])
    for k in sorted(counts.keys()):
        if k not in result:
            result[k] = int(counts[k])
    return result


def compute_posture_breakdown(safety_result: Dict[str, Any]) -> Dict[str, int]:
    workers = safety_result.get("workers") or []
    counts = Counter(normalize_posture(w.get("posture")) for w in workers)
    return {k: int(counts.get(k, 0)) for k in POSTURE_BUCKETS if counts.get(k, 0) > 0} or {
        "Unknown": 0
    }


@dataclass(frozen=True)
class InjuryRisk:
    score: int  # 0..100
    level: str
    reasons: Tuple[str, ...]


def compute_injury_risk(safety_result: Dict[str, Any]) -> InjuryRisk:
    """Heuristic injury risk estimation.

    Deterministic and derived only from safety_result.
    """

    workers = safety_result.get("workers") or []
    if not workers:
        return InjuryRisk(score=0, level="Low", reasons=("No workers detected.",))

    best_score = 0
    best_reasons: List[str] = []

    for w in workers:
        posture = normalize_posture(w.get("posture"))
        missing_set = {str(x).lower() for x in (w.get("missing_ppe") or [])}

        score = 10
        reasons: List[str] = []

        if posture == "Lying/Fallen":
            score += 80
            reasons.append("Worker posture indicates a possible fall/medical emergency")

        if "hardhat" in missing_set:
            score += 20
            reasons.append("Missing hardhat increases head injury risk")

        if posture in {"Bending", "Squatting"}:
            score += 10
            reasons.append("Bending/squatting can raise strain and incident likelihood")

        if posture == "Overhead Work":
            score += 10
            reasons.append("Overhead work can increase exposure to falling objects")

        if "hardhat" in missing_set and posture in {"Bending", "Overhead Work"}:
            score += 15
            reasons.append("Combined posture + missing hardhat elevates risk")

        if "mask" in missing_set:
            score += 5
            reasons.append("Missing mask may increase inhalation exposure")

        if "safety vest" in missing_set:
            score += 5
            reasons.append("Missing safety vest reduces visibility")

        score = max(0, min(100, score))
        if score > best_score:
            best_score = score
            best_reasons = reasons

    if best_score >= 85:
        level = "Very High"
    elif best_score >= 65:
        level = "High"
    elif best_score >= 40:
        level = "Medium"
    else:
        level = "Low"

    if not best_reasons:
        best_reasons = ["Risk is derived from detected posture/PPE conditions."]

    return InjuryRisk(score=int(best_score), level=level, reasons=tuple(best_reasons[:3]))


def compute_work_activity(safety_result: Dict[str, Any]) -> Dict[str, int]:
    """Derived work activity insight based on posture buckets."""

    workers = safety_result.get("workers") or []
    if not workers:
        return {"active_pct": 0, "low_pct": 0}

    active_postures = {"Standing", "Bending", "Squatting", "Overhead Work"}
    low_postures = {"Unknown", "Lying/Fallen"}

    active = 0
    low = 0
    for w in workers:
        p = normalize_posture(w.get("posture"))
        if p in active_postures:
            active += 1
        elif p in low_postures:
            low += 1
        else:
            low += 1

    total = max(1, len(workers))
    active_pct = int(round((active / total) * 100))
    low_pct = int(round((low / total) * 100))
    # Ensure totals don't exceed 100 due to rounding.
    if active_pct + low_pct > 100:
        low_pct = 100 - active_pct

    return {"active_pct": active_pct, "low_pct": low_pct}


def recommended_actions(safety_result: Dict[str, Any]) -> List[str]:
    workers = safety_result.get("workers") or []
    if not workers:
        return ["No workers detected; verify camera angle/coverage."]

    actions: List[str] = []

    any_fallen = any(normalize_posture(w.get("posture")) == "Lying/Fallen" for w in workers)
    if any_fallen:
        actions.append("Stop nearby activity and immediately verify the worker’s condition; follow site emergency procedures if needed.")

    missing_all = []
    for w in workers:
        missing_all.extend(w.get("missing_ppe") or [])
    missing_set = {str(x).lower() for x in missing_all}

    if "hardhat" in missing_set:
        actions.append("Re-issue and enforce hardhat use in the active zone; check for proper fit and secure chin straps if applicable.")
    if "safety vest" in missing_set:
        actions.append("Ensure high-visibility safety vests are worn around moving vehicles and equipment.")
    if "mask" in missing_set:
        actions.append("Provide appropriate respiratory protection and confirm workers understand when masks are required.")

    any_overhead = any(normalize_posture(w.get("posture")) == "Overhead Work" for w in workers)
    if any_overhead:
        actions.append("For overhead tasks, secure tools/materials and keep exclusion zones clear to reduce struck-by risk.")

    if not actions:
        actions.append("Continue monitoring; no actionable PPE/posture risks detected for the current frame/snapshot.")

    return actions[:6]


def compute_analytics(safety_result: Dict[str, Any]) -> Dict[str, Any]:
    rd = compute_risk_distribution(safety_result)
    ppe = compute_ppe_breakdown(safety_result)
    posture = compute_posture_breakdown(safety_result)
    injury = compute_injury_risk(safety_result)
    activity = compute_work_activity(safety_result)

    return {
        "risk_distribution": rd,
        "ppe_breakdown": ppe,
        "posture_breakdown": posture,
        "injury_risk": {"score": injury.score, "level": injury.level, "reasons": list(injury.reasons)},
        "work_activity": activity,
        "recommended_actions": recommended_actions(safety_result),
    }
