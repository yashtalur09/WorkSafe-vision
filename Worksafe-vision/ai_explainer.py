from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional


PROMPT_TEMPLATE = """You are a Safety Incident Explainer for a construction/worksite safety monitoring system.

Task:
- Convert the provided structured safety JSON into a scenario-style incident explanation.
- You MUST keep observations grounded in the JSON.
- You MAY add likely contributing factors and impacts ONLY in cautious language (e.g., "may", "can", "often") and without claiming certainty.
- Do NOT invent specific people, events, locations, timelines, or additional PPE beyond what is in the JSON.
- Do NOT mention probabilities, confidence scores, or model details.

Style:
- Professional, safety-oriented, actionable, non-technical.
- 4–6 sentences.
- Include: (1) what was observed, (2) why it matters/impact, (3) likely contributing factors (non-assertive), (4) concrete remedies.

Input JSON:
{input_json}

Output:
Return ONLY the explanation text. No headings, no bullets, no extra formatting.
"""


def _deterministic_fallback(overall_status: str, workers: List[Dict[str, Any]]) -> str:
    """Generate a short, grounded explanation without any external Gen-AI.

    This is used only when the Gen-AI API is unavailable/unconfigured.
    It remains strictly grounded in the provided JSON and is deterministic.
    """

    overall = str(overall_status or "Safe")
    if overall == "Safe":
        return ""

    # Keep only workers that actually have something to say.
    normalized = []
    for w in workers or []:
        wid = w.get("worker_id")
        if wid is None:
            continue
        posture = str(w.get("posture") or "Unknown")
        missing = [str(x) for x in (w.get("missing_ppe") or []) if str(x).strip()]
        sev = str(w.get("severity") or overall)
        normalized.append({"worker_id": int(wid), "posture": posture, "missing": missing, "severity": sev})

    if not normalized:
        if overall == "Critical":
            return "A critical safety condition is detected. Immediate verification and response is strongly advised."
        return "A safety warning is detected. Corrective action is recommended to reduce risk."

    # Sentence 1: headline
    if overall == "Critical":
        s1 = "A critical safety condition is detected and requires immediate attention."
    else:
        s1 = "A safety warning is detected and should be addressed promptly."

    # Sentence 2: summarize worker issues (keep compact)
    parts: List[str] = []
    for w in normalized[:3]:  # avoid overly long output
        detail_bits: List[str] = []
        if w["posture"] and w["posture"].lower() not in {"unknown", "unavailable"}:
            detail_bits.append(f"posture is {w['posture']}")
        if w["missing"]:
            detail_bits.append(f"missing PPE: {', '.join(w['missing'])}")
        if detail_bits:
            parts.append(f"Worker {w['worker_id']} ({'; '.join(detail_bits)})")
        else:
            parts.append(f"Worker {w['worker_id']}")

    if len(normalized) > 3:
        parts.append("additional workers")

    s2 = " ".join(["Affected:", "; ".join(parts) + "."])

    # Sentence 3: why it matters (impact)
    # Keep this general and tied to the issues actually present.
    has_hardhat_missing = any("hardhat" in {m.lower() for m in (w.get("missing") or [])} for w in normalized)
    has_vest_missing = any("safety vest" in {m.lower() for m in (w.get("missing") or [])} for w in normalized)
    has_mask_missing = any("mask" in {m.lower() for m in (w.get("missing") or [])} for w in normalized)
    any_overhead = any((w.get("posture") or "").lower() in {"overhead work", "overhead"} for w in normalized)
    any_fallen = any((w.get("posture") or "").lower() in {"lying/fallen", "fallen", "lying"} for w in normalized)

    impacts: List[str] = []
    if has_hardhat_missing or any_overhead:
        impacts.append("increases the risk of head injury from falling or swinging objects")
    if has_mask_missing:
        impacts.append("may increase exposure to dust, fumes, or airborne particles")
    if has_vest_missing:
        impacts.append("reduces visibility around moving equipment")
    if any_fallen:
        impacts.append("may indicate a potential medical emergency or slip/fall event")
    if impacts:
        s3 = "This situation " + ", and ".join(impacts) + "."
    else:
        s3 = "This situation can increase the likelihood of incidents and near-misses if not corrected."

    # Sentence 4: likely contributing factors (non-assertive)
    s4 = (
        "This pattern can occur when PPE is unavailable or uncomfortable, when tasks change quickly, "
        "or when supervision and reminders are limited."
    )

    # Sentence 5: remedies (concrete)
    if overall == "Critical" or any_fallen:
        s5 = "Immediately verify the worker’s condition, stop nearby activity, and follow site emergency procedures if needed."
    else:
        s5 = (
            "Pause work to re-issue and correctly wear the required PPE, confirm proper fit, "
            "and briefly re-brief the crew on the task-specific hazards before resuming."
        )

    # Keep it readable and not overly long.
    return " ".join([s1, s2, s3, s4, s5])


def _env_truthy(name: str, default: str = "") -> bool:
    val = os.environ.get(name, default).strip().lower()
    return val not in {"", "0", "false", "no", "off"}


def _build_input(overall_status: str, workers: List[Dict[str, Any]]) -> Dict[str, Any]:
    # Normalize to the strict schema the explainer is allowed to see.
    return {
        "overall_status": str(overall_status),
        "workers": [
            {
                "worker_id": int(w.get("worker_id")),
                "posture": str(w.get("posture") or "Unknown"),
                "missing_ppe": list(w.get("missing_ppe") or []),
                "severity": str(w.get("severity") or "Safe"),
            }
            for w in workers
            if w.get("worker_id") is not None
        ],
    }


def _openai_chat_completion(prompt: str) -> Optional[str]:
    """Call an OpenAI-compatible Chat Completions endpoint.

    This is optional and can be disabled. It uses only stdlib (urllib).

    Env vars:
      - VISIONARMOR_AI_EXPLAINER_ENABLED: enable/disable (default: auto)
      - Groq (recommended):
          - VISIONARMOR_GROQ_API_KEY: required to call Groq
          - VISIONARMOR_GROQ_BASE_URL: default https://api.groq.com/openai/v1
          - VISIONARMOR_GROQ_MODEL: default llama3-8b-8192 (any Groq chat model)
          - VISIONARMOR_GROQ_TIMEOUT_S: default 8
      - OpenAI-compatible fallback:
          - VISIONARMOR_OPENAI_API_KEY: required to call the API
          - VISIONARMOR_OPENAI_BASE_URL: default https://api.openai.com/v1
          - VISIONARMOR_OPENAI_MODEL: default gpt-4o-mini (any chat-capable model)
          - VISIONARMOR_OPENAI_TIMEOUT_S: default 8
    """

    # Prefer Groq if configured.
    groq_key = os.environ.get("VISIONARMOR_GROQ_API_KEY", "").strip()
    if groq_key:
        api_key = groq_key
        base_url = os.environ.get("VISIONARMOR_GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
        model = os.environ.get("VISIONARMOR_GROQ_MODEL", "llama3-8b-8192")
        timeout_s = float(os.environ.get("VISIONARMOR_GROQ_TIMEOUT_S", "8"))
    else:
        api_key = os.environ.get("VISIONARMOR_OPENAI_API_KEY", "").strip()
        if not api_key:
            return None

        base_url = os.environ.get("VISIONARMOR_OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = os.environ.get("VISIONARMOR_OPENAI_MODEL", "gpt-4o-mini")
        timeout_s = float(os.environ.get("VISIONARMOR_OPENAI_TIMEOUT_S", "8"))

    url = f"{base_url}/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You write short safety incident explanations grounded strictly in provided JSON.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 120,
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        parsed = json.loads(raw)
        content = (
            parsed.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        return content or None
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, KeyError):
        return None


def generate_incident_explanation(
    *, overall_status: str, workers: List[Dict[str, Any]]
) -> Dict[str, str]:
    """Generate a plain-language safety explanation.

    Input is strictly limited to overall_status + per-worker posture/missing PPE/severity.

    Returns:
      {"incident_explanation": "..."}  (empty string if Safe or disabled/unavailable)
    """

    overall = str(overall_status or "Safe")
    if overall == "Safe":
        return {"incident_explanation": ""}

    # Feature flag.
    enabled = _env_truthy("VISIONARMOR_AI_EXPLAINER_ENABLED", default="")
    if not enabled:
        # Allow deterministic fallback unless explicitly disabled.
        if _env_truthy("VISIONARMOR_AI_EXPLAINER_FALLBACK", default="1"):
            return {"incident_explanation": _deterministic_fallback(overall, workers)}
        return {"incident_explanation": ""}

    safe_json = _build_input(overall, workers)
    prompt = PROMPT_TEMPLATE.format(input_json=json.dumps(safe_json, indent=2))

    explanation = _openai_chat_completion(prompt)
    if not explanation:
        # Graceful failure: never block the app if the Gen-AI service is down.
        if _env_truthy("VISIONARMOR_AI_EXPLAINER_FALLBACK", default="1"):
            return {"incident_explanation": _deterministic_fallback(overall, workers)}
        return {"incident_explanation": ""}

    # Hard guardrails: keep it concise and single-paragraph.
    explanation = " ".join(explanation.split())
    return {"incident_explanation": explanation}
