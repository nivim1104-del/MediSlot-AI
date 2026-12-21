"""Extra numbers for the admin dashboard. Every value comes from the database."""
from datetime import date

import pandas as pd

from db import get_connection


def _rows(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        cur.close()
        conn.close()


def _count(sql, params=()):
    return int(_rows(sql, params)[0][0] or 0)


def hospital_counts():
    return {
        "patients": _count("SELECT COUNT(*) FROM patients"),
        "doctors": _count("SELECT COUNT(*) FROM doctors"),
        "departments": _count("SELECT COUNT(*) FROM specialties WHERE is_active = 1"),
        "waiting": _count("SELECT COUNT(*) FROM waiting_list WHERE status = 'waiting'"),
        "reschedule": _count("SELECT COUNT(*) FROM reschedule_requests WHERE status = 'open'"),
    }


def registrations():
    """Patients registered per month. Empty if the table has no date column."""
    for table, column in (("patients", "created_at"), ("patients", "registered_at"),
                          ("patients", "registration_date")):
        try:
            rows = _rows(f"SELECT {column} FROM {table}")
        except Exception:
            continue
        dates = pd.to_datetime([r[0] for r in rows if r[0] is not None])
        if len(dates):
            month = dates.strftime("%Y-%m")
            out = pd.Series(month).value_counts().sort_index().reset_index()
            out.columns = ["month", "patients"]
            return out
    return pd.DataFrame(columns=["month", "patients"])


def waiting_by_department():
    rows = _rows("SELECT s.name, COUNT(*) FROM waiting_list w "
                 "JOIN specialties s ON s.specialty_id = w.specialty_id "
                 "WHERE w.status = 'waiting' GROUP BY s.name ORDER BY 2 DESC")
    return pd.DataFrame(rows, columns=["department", "patients"])


def cancellation_reasons():
    """Reasons patients gave when they cancelled, most common first."""
    counts = {}

    def add(label, n):
        label = " ".join(str(label or "").split())
        if not label:
            return
        key = label.lower()
        text = label[0].upper() + label[1:]
        if len(text) > 34:
            text = text[:31] + "..."
        shown, total = counts.get(key, (text, 0))
        counts[key] = (shown, total + int(n))

    try:  # reasons written in the reminder reply or the Cancel form
        for label, n in _rows("SELECT LOWER(TRIM(reason)), COUNT(*) FROM appointment_responses "
                              "WHERE response = 'cancelled' AND reason IS NOT NULL "
                              "AND TRIM(reason) <> '' GROUP BY LOWER(TRIM(reason))"):
            add(label, n)
    except Exception:
        pass
    try:  # older picked reasons, if any
        for label, n in _rows("SELECT r.label, COUNT(*) FROM cancellations c "
                              "JOIN cancellation_reasons r ON r.reason_id = c.reason_id "
                              "GROUP BY r.label"):
            add(label, n)
    except Exception:
        pass
    rows = sorted(counts.values(), key=lambda x: -x[1])[:8]
    return pd.DataFrame(rows, columns=["reason", "cancellations"])


def doctor_panel(limit=6):
    rows = _rows(
        "SELECT d.full_name, s.name, d.avatar, "
        "(SELECT COUNT(*) FROM appointments a WHERE a.doctor_id = d.doctor_id "
        " AND a.appointment_date = %s AND a.status IN ('pending','confirmed','attended')) "
        "FROM doctors d JOIN specialties s ON s.specialty_id = d.specialty_id "
        "ORDER BY 4 DESC, d.full_name LIMIT %s", (date.today(), limit))
    return [{"name": r[0], "department": r[1], "avatar": r[2] or "a1", "today": int(r[3])}
            for r in rows]