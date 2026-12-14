"""Effort estimation: prompt template + deterministic PERT maths.

The Copilot agent supplies the *judgement* (work items, roles, optimistic/likely/
pessimistic person-days, grounded in the HLDs). The platform does the *arithmetic*,
so totals are always consistent and reproducible.
"""
import json
import math
import re
from typing import List, Optional, Tuple

from backend.app.core.config import settings
from backend.app.models.schemas import EstimateItem, EstimateSummary

MARKER = "ESTIMATE_JSON"
MAX_ITEMS = 30

_INTENT = re.compile(
    r"\b(effort|estimate[sd]?|estimation|how long|how much (?:time|work)|"
    r"person[- ]?days?|man[- ]?days?|story points?|sizing|level of effort|loe)\b",
    re.IGNORECASE,
)


def is_estimation_question(text: str) -> bool:
    return bool(_INTENT.search(text or ""))


def build_estimation_prompt(task: str, hits: List[dict], team_size: Optional[int] = None) -> str:
    ctx = ""
    if hits:
        parts = []
        for i, h in enumerate(hits[:5], 1):
            parts.append(
                f"[{i}] {h.get('filename') or 'unknown'} {h.get('version') or ''} "
                f"{h.get('section_title') or ''}\n{(h.get('content_preview') or '')[:300]}"
            )
        ctx = "Local knowledge base context (use if relevant):\n" + "\n\n".join(parts) + "\n\n"
    team = f"Team size available: {team_size} people.\n" if team_size else ""
    return (
        "You are estimating engineering effort. Base it on the HLD documents you can access "
        "and the excerpts below. Never invent systems or components that the HLDs do not mention; "
        "if the HLDs are silent, say so under Assumptions.\n\n"
        f"{ctx}{team}TASK: {task}\n\n"
        "Answer in exactly this structure:\n"
        "1. **Summary**: 2-3 sentences on what the change involves.\n"
        "2. **Impacted components**: bullet list, each citing the HLD file and section.\n"
        "3. **Work breakdown**: one line per work item (name and what it involves). "
        "Do NOT put numbers here.\n"
        "4. **Assumptions and risks**: bullet list.\n"
        "5. **Confidence**: low, medium or high, with a one-line reason.\n\n"
        "Finish with ONE machine-readable line, effort in person-days, numbers only, "
        "optimistic <= likely <= pessimistic, using roles such as Architect, Developer, QA, DevOps, BA. "
        "Do not write totals; the platform calculates them:\n"
        f'{MARKER}: {{"items":[{{"task":"...","role":"Developer","optimistic":1,"likely":2,"pessimistic":4}}],'
        '"confidence":"medium"}'
    )


def _num(v) -> float:
    x = float(v)
    if not math.isfinite(x) or x < 0:
        raise ValueError("bad number")
    return x


def compute_estimate(data: dict, team_size: Optional[int] = None) -> Optional[EstimateSummary]:
    items: List[EstimateItem] = []
    for raw in (data.get("items") if isinstance(data, dict) else None) or []:
        try:
            o, m, p = sorted(_num(raw[k]) for k in ("optimistic", "likely", "pessimistic"))
        except (KeyError, TypeError, ValueError):
            continue
        items.append(EstimateItem(
            task=str(raw.get("task") or "Work item")[:120],
            role=str(raw.get("role") or "Team")[:40],
            optimistic=round(o, 2), likely=round(m, 2), pessimistic=round(p, 2),
            expected=round((o + 4 * m + p) / 6, 2),
            std_dev=round((p - o) / 6, 2),
        ))
        if len(items) >= MAX_ITEMS:
            break
    if not items:
        return None

    total = sum(i.expected for i in items)
    sd = math.sqrt(sum(i.std_dev ** 2 for i in items))
    by_role: dict = {}
    for i in items:
        by_role[i.role] = round(by_role.get(i.role, 0) + i.expected, 2)
    conf = str((data or {}).get("confidence") or "").lower()
    weeks = None
    if team_size:
        weeks = round(total / (team_size * 5 * max(settings.estimate_focus_factor, 0.1)), 1)
    return EstimateSummary(
        items=items,
        total_expected=round(total, 2),
        total_optimistic=round(sum(i.optimistic for i in items), 2),
        total_pessimistic=round(sum(i.pessimistic for i in items), 2),
        range_low=round(max(0.0, total - sd), 2),
        range_high=round(total + sd, 2),
        by_role=by_role,
        confidence=conf if conf in ("low", "medium", "high") else None,
        team_size=team_size,
        elapsed_weeks=weeks,
    )


def parse_estimate(answer: str, team_size: Optional[int] = None) -> Tuple[str, Optional[EstimateSummary]]:
    """Split the agent reply into (readable text, computed estimate or None)."""
    i = answer.rfind(MARKER)
    if i == -1:
        return answer.strip(), None
    head = re.sub(r"```(?:json)?\s*$", "", answer[:i].rstrip()).rstrip()
    tail = answer[i + len(MARKER):]
    j = tail.find("{")
    data, rest = None, ""
    if j != -1:
        try:
            data, k = json.JSONDecoder().raw_decode(tail[j:])
            rest = tail[j + k:].strip(" `\n")
        except ValueError:
            data = None
    text = (head + ("\n\n" + rest if rest else "")).strip()
    return text, (compute_estimate(data, team_size) if data is not None else None)
