import hashlib
import hmac

from db import get_connection
from security import hash_password


def verify_password(password: str, stored: str) -> bool:
    salt_hex, key_hex = stored.split(":")
    key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex),
                         n=2**14, r=8, p=1)
    return hmac.compare_digest(key.hex(), key_hex)


def register_patient(email, password, profile: dict):
    """Create a login and a patient profile. Returns (success, message)."""
    email = email.strip().lower()
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT user_id FROM users WHERE email = %s", (email,))
        if cur.fetchone():
            return False, "That email is already registered."
        cur.execute(
            "INSERT INTO users (email, password_hash, role) "
            "VALUES (%s, %s, 'patient')", (email, hash_password(password)))
        cur.execute(
            "INSERT INTO patients (user_id, full_name, phone, date_of_birth, "
            "gender, city, disability, needs_companion) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (cur.lastrowid, profile["full_name"], profile["phone"],
             profile["date_of_birth"], profile["gender"], profile["city"],
             profile["disability"], profile["needs_companion"]))
        conn.commit()  # both rows are saved together
        return True, "Account created. You can now log in."
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def login(email, password):
    """Return the user's id, email and role, or None if login fails."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT user_id, password_hash, role FROM users "
                "WHERE email = %s", (email.strip().lower(),))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row and verify_password(password, row[1]):
        return {"user_id": row[0], "email": email.strip().lower(),
                "role": row[2]}
    return None