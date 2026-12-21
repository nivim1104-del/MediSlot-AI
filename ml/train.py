from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, classification_report,
                             confusion_matrix, precision_recall_curve,
                             roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# ---------- 1. Settings ----------
ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "Dataset" / "cleaned_dataset.csv"
MODEL_PATH = ROOT / "models" / "no_show_model.joblib"
TARGET = "no_show"
USE_WEATHER = False  # actual weather is unknown at booking time

# ---------- 2. Load data ----------
df = pd.read_csv(DATA_PATH)
print("Shape:", df.shape)
print("Columns:", list(df.columns))

# ---------- 3. Target: 0 = attended, 1 = no-show ----------
labels = {"0": 0, "1": 1, "0.0": 0, "1.0": 1, "no": 0, "yes": 1,
          "false": 0, "true": 1}
y = df[TARGET].astype(str).str.strip().str.lower().map(labels)
if y.isna().any():
    raise ValueError(f"Unexpected values in {TARGET}: {df[TARGET].unique()}")
y = y.astype(int)
print("No-show rate:", round(y.mean(), 4))

# ---------- 4. Features (remove leakage) ----------
drop = [TARGET, "no_show_reason", "appointment_date",
        "heat_intensity", "appointment_year"]
if not USE_WEATHER:
    drop += [c for c in df.columns
             if any(w in c.lower() for w in ("temp", "rain", "storm"))]
X = df.drop(columns=drop, errors="ignore")

# Text columns with very many values (IDs, dates, names) are removed
too_many = [c for c in X.select_dtypes(exclude="number").columns
            if X[c].nunique() > 100]
X = X.drop(columns=too_many)
print("Removed (too many unique values):", too_many)

num_cols = list(X.select_dtypes(include="number").columns)
cat_cols = [c for c in X.columns if c not in num_cols]
for c in cat_cols:
    X[c] = X[c].astype(object).where(X[c].notna(), np.nan)
print("Features used:", list(X.columns))

# ---------- 5. Split: 60% train, 20% validation, 20% test ----------
X_train, X_temp, y_train, y_temp = train_test_split(
    X, y, test_size=0.4, stratify=y, random_state=42)
X_val, X_test, y_val, y_test = train_test_split(
    X_temp, y_temp, test_size=0.5, stratify=y_temp, random_state=42)

# ---------- 6. Preprocessing ----------
preprocess = ColumnTransformer([
    ("num", Pipeline([("impute", SimpleImputer(strategy="median")),
                      ("scale", StandardScaler())]), num_cols),
    ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                      ("encode", OneHotEncoder(handle_unknown="ignore"))]),
     cat_cols),
])

# ---------- 7. Train and compare on validation data ----------
models = {
    "Logistic Regression": LogisticRegression(
        max_iter=2000, class_weight="balanced"),
    "Random Forest": RandomForestClassifier(
        n_estimators=300, min_samples_leaf=10,
        class_weight="balanced", random_state=42, n_jobs=-1),
}
trained = {}
for name, model in models.items():
    pipe = Pipeline([("prep", clone(preprocess)), ("model", model)])
    pipe.fit(X_train, y_train)
    prob = pipe.predict_proba(X_val)[:, 1]
    print(f"\n{name}: ROC-AUC={roc_auc_score(y_val, prob):.3f}  "
          f"PR-AUC={average_precision_score(y_val, prob):.3f}")
    trained[name] = pipe

# ---------- 8. Choose threshold on validation data ----------
best = CalibratedClassifierCV(
    trained["Random Forest"], method="sigmoid", cv=5).fit(X_train, y_train)
val_prob = best.predict_proba(X_val)[:, 1]
precision, recall, thresholds = precision_recall_curve(y_val, val_prob)
f1 = 2 * precision[:-1] * recall[:-1] / (precision[:-1] + recall[:-1] + 1e-9)
threshold = float(thresholds[f1.argmax()])
print("\nChosen threshold:", round(threshold, 3))

# ---------- 9. Final test ----------
test_prob = best.predict_proba(X_test)[:, 1]
test_pred = (test_prob >= threshold).astype(int)
print("\nTEST RESULTS (Random Forest)")
print(classification_report(y_test, test_pred, digits=3, zero_division=0))
print("Confusion matrix:\n", confusion_matrix(y_test, test_pred))
print("ROC-AUC:", round(roc_auc_score(y_test, test_prob), 3))
print("PR-AUC:", round(average_precision_score(y_test, test_prob), 3))

# ---------- 10. Save ----------
MODEL_PATH.parent.mkdir(exist_ok=True)
joblib.dump({"pipeline": best, "threshold": threshold,
             "features": list(X.columns),
             "num_cols": num_cols}, MODEL_PATH)
print("\nModel saved to", MODEL_PATH)