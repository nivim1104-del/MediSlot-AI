"""Builds the model's input for a booking, in the same format as the
training data. The formats are learned from your cleaned dataset."""
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "Dataset" / "cleaned_dataset.csv"
DAY_NAMES = ["monday", "tuesday", "wednesday", "thursday", "friday",
             "saturday", "sunday"]
YES = {"yes", "true", "1", "1.0", "sim", "y"}
NO = {"no", "false", "0", "0.0", "nao", "não", "n"}


@lru_cache(maxsize=1)
def _data():
    cols = ["appointment_shift", "appointment_hour", "age", "age_group",
            "appointment_weekday", "patient_needs_companion"]
    return pd.read_csv(DATA, usecols=cols)


def _label_for(group_col, value_col, value):
    """Find which group (e.g. which shift) a number belongs to, using the
    ranges seen in the dataset."""
    stats = _data().groupby(group_col)[value_col].agg(["min", "max", "median"])
    inside = stats[(stats["min"] <= value) & (stats["max"] >= value)]
    pool = inside if len(inside) else stats
    return (pool["median"] - value).abs().idxmin()


def _weekday(day):
    col = _data()["appointment_weekday"]
    if pd.api.types.is_numeric_dtype(col):
        return day.isoweekday() if col.min() >= 1 else day.weekday()
    for value in col.dropna().unique():
        if str(value).strip().lower() == DAY_NAMES[day.weekday()]:
            return value
    return DAY_NAMES[day.weekday()].capitalize()


def _companion(flag):
    col = _data()["patient_needs_companion"]
    if pd.api.types.is_numeric_dtype(col):
        return int(flag)
    for value in col.dropna().unique():
        if str(value).strip().lower() in (YES if flag else NO):
            return value
    return "yes" if flag else "no"


def age_on(birth, day):
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def build_features(patient, specialty, day, slot, today):
    age = age_on(patient["date_of_birth"], day)
    return {
        "specialty": specialty,
        "gender": patient["gender"],
        "disability": patient["disability"],
        "city": patient["city"],
        "appointment_shift": _label_for("appointment_shift",
                                        "appointment_hour", slot.hour),
        "age": age,
        "patient_needs_companion": _companion(patient["needs_companion"]),
        "appointment_day": day.day,
        "appointment_weekday": _weekday(day),
        "appointment_month_num": day.month,
        "appointment_hour": slot.hour,
        "waiting_days": (day - today).days,
        "age_group": _label_for("age_group", "age", age),
    }