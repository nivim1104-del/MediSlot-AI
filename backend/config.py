"""Settings you can change. The risk bands are interim values: the machine
learning step replaces them with thresholds checked on validation data."""
RISK_LOW_MAX = 0.08    # below this: Low
RISK_HIGH_MIN = 0.129  # at or above this: High (the model's saved threshold)


def risk_category(score):
    """score = estimated no-show probability (0 to 1)."""
    if score is None:
        return None
    if score >= RISK_HIGH_MIN:
        return "high"
    if score < RISK_LOW_MAX:
        return "low"
    return "medium"
