import hashlib
import os
from getpass import getpass
from pathlib import Path

import pandas as pd

from db import get_connection

ROOT = Path(__file__).resolve().parent.parent


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + key.hex()


conn = get_connection()
cur = conn.cursor()

# 1. Specialties from the dataset, each with one demo doctor
data = pd.read_csv(ROOT / "Dataset" / "cleaned_dataset.csv")
skip = {"unknown", "sem especialidade"}
names = [n for n in data["specialty"].dropna().unique()
         if n.strip().lower() not in skip]

for number, name in enumerate(sorted(names), start=1):
    cur.execute("INSERT IGNORE INTO specialties (name) VALUES (%s)", (name,))
    if cur.rowcount == 0:
        continue  # already added on an earlier run
    specialty_id = cur.lastrowid
    cur.execute("INSERT INTO doctors (full_name, specialty_id) VALUES (%s, %s)",
                (f"Demo Doctor {number}", specialty_id))
    doctor_id = cur.lastrowid
    for weekday in range(5):  # Monday to Friday
        cur.execute(
            "INSERT INTO doctor_schedules "
            "(doctor_id, weekday, start_time, end_time) "
            "VALUES (%s, %s, '09:00', '17:00')", (doctor_id, weekday))

# 2. Admin account
email = input("Admin email: ").strip().lower()
password = getpass("Admin password (hidden while typing): ")
cur.execute(
    "INSERT IGNORE INTO users (email, password_hash, role) "
    "VALUES (%s, %s, 'admin')", (email, hash_password(password)))
print("Admin created" if cur.rowcount else "That email already exists")

conn.commit()
cur.execute("SELECT COUNT(*) FROM doctors")
print("Doctors in database:", cur.fetchone()[0])
cur.close()
conn.close()