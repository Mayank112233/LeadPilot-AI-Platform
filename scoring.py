from ai_agent import Qualification


def score(q: Qualification, contact: bool, evidence_count: int) -> dict:
    budget, days = q.budget_inr or 0, q.timeline_days
    signals = {
        "Service": {"clear": 25, "partial": 15, "vague": 5, "unsupported": 0}[
            q.clarity if q.service or q.clarity in {"vague", "unsupported"} else "vague"],
        "Budget": 25 if budget >= 50_000 else 15 if budget >= 20_000 else 5 if budget else 0,
        "Timeline": 0 if days is None else 20 if days <= 30 else 10 if days <= 90 else 5,
        "Authority": {"decision_maker": 15, "representative": 8}.get(q.authority, 0),
        "Intent": {"explicit": 10, "interest": 5}.get(q.intent, 0),
        "Contact": 5 if contact else 0,
    }
    if not q.eligible:
        signals = dict.fromkeys(signals, 0)
    total = sum(signals.values())
    classification = "Hot" if total >= 75 else "Warm" if total >= 40 else "Cold"
    present = sum(value is not None for value in (q.service, q.budget_inr, q.timeline_days))
    confidence = (0.30 + 0.12 * present + 0.08 * min(3, evidence_count)
                  + 0.10 * q.confidence - 0.18 * q.ambiguous - 0.25 * q.contradictory)
    if not q.eligible:
        confidence = 0.55 + 0.12 * min(3, evidence_count) - 0.20 * q.contradictory
    return {
        "score": total, "classification": classification, "breakdown": signals,
        "confidence": round(max(0, min(1, confidence)), 2),
        "reason": "Outside commercial scope." if not q.eligible else
                  ", ".join(f"{signal} {points}" for signal, points in signals.items()),
        "recommended_action": {"Hot": "invite_booking", "Warm": "follow_up", "Cold": "park"}[classification],
    }
