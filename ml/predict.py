from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
bundle = joblib.load(ROOT / "models" / "no_show_model.joblib")
pipeline = bundle["pipeline"]
threshold = bundle["threshold"]
features = bundle["features"]
num_cols = bundle["num_cols"]


def predict_no_show(appointment: dict) -> dict:
    """Score one appointment. Missing values are filled by the pipeline."""
    row = pd.DataFrame([appointment]).reindex(columns=features)
    for col in features:
        if col in num_cols:
            row[col] = pd.to_numeric(row[col], errors="coerce")
        else:
            row[col] = row[col].astype(object).where(row[col].notna(), np.nan)
    score = float(pipeline.predict_proba(row)[0, 1])
    return {"risk_score": round(score, 3), "flagged": score >= threshold}


if __name__ == "__main__":
    print("Features the model expects:", features)
    data = pd.read_csv(ROOT / "Dataset" / "cleaned_dataset.csv")
    sample = data.iloc[0].to_dict()
    print("Prediction for first row:", predict_no_show(sample))