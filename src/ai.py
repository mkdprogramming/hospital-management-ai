"""Local rule-based triage heuristic (demo only).

This is NOT medical advice and NOT a diagnosis. It is a simple,
transparent points-based heuristic for demo / portfolio purposes.
Anyone with symptoms should seek real medical care.
An optional OPENAI_API_KEY hook is mentioned in .env.example / README
only — it is never required and no external AI call is made here.
"""

DISCLAIMER = (
    "Demo heuristic only — not medical advice, not a diagnosis. "
    "Seek real medical care for any concerning symptoms."
)


def triage_score(age=0, symptoms=None, temperature_c=None,
                 has_chest_pain=False, has_breathlessness=False):
    """Score 0-100 and assign a priority from simple red-flag rules."""
    symptoms = symptoms or []
    score = 0
    if has_chest_pain:
        score += 40
    if has_breathlessness:
        score += 30
    if temperature_c is not None and temperature_c >= 39:
        score += 20
    if age is not None and age >= 65:
        score += 15
    if age is not None and age <= 5:
        score += 15
    lowered = [str(s).lower() for s in symptoms]
    for symptom in lowered:
        if "fever" in symptom or "cough" in symptom:
            score += 5
    score = max(0, min(100, score))
    if score >= 70:
        priority = "critical"
        action = "Seek emergency care immediately (call emergency services)."
    elif score >= 45:
        priority = "high"
        action = "See a doctor urgently today."
    elif score >= 20:
        priority = "medium"
        action = "Book a doctor appointment soon and monitor symptoms."
    else:
        priority = "low"
        action = "Rest, monitor symptoms, and see a doctor if they worsen."
    return {
        "score": score,
        "priority": priority,
        "recommended_action": action,
        "disclaimer": DISCLAIMER,
    }
