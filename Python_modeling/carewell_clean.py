"""Part 2 cleaning rules (patients, appointments, admissions, invoices, claims) applied in pandas.

Shared by Power_BI/build_powerbi_data.py and Python_modeling/carewell_analysis.py:
    from carewell_clean import load_clean
    t = load_clean()          # dict of clean tables + t["checks"] + t["appts_complete"]

Incomplete appointments file: the guide's raw_appointments has 115,267 rows. When Dataset/raw_appointments.xlsx
has fewer, (1) an OPD invoice only counts as an orphan when its appointment_id is above the highest id in the
file (the 45 real orphans are A115028+), and (2) billed visits missing from the file are rebuilt from their
invoice in `opd_visits` (source = "invoice only": date = invoice date, doctor and department unknown).
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "Dataset"
RAW_APPOINTMENT_ROWS = 115267


def initcap(s):
    """dbo.InitCap: lower-case, then upper-case the first letter of every space-separated word."""
    return s.str.lower().str.split(" ").map(lambda ws: " ".join(w[:1].upper() + w[1:] for w in ws), na_action="ignore")


def as_time(s):
    return pd.to_timedelta(s, errors="coerce")


def minutes(a, b):
    return (b - a).dt.total_seconds() / 60


def id_number(s):
    return s.str.extract(r"(\d+)", expand=False).astype(float)


def load_clean():
    checks = {}

    # -------------------------------------------------------------- load raw data as text
    hospitals = pd.read_csv(DATA / "hospitals.csv", encoding="utf-8-sig", parse_dates=["opened_date"])
    departments = pd.read_csv(DATA / "departments.csv", encoding="utf-8-sig")
    doctors = pd.read_excel(DATA / "doctors.xlsx")
    raw_pat = pd.read_excel(DATA / "raw_patients.xlsx", dtype=str)
    raw_app = pd.read_excel(DATA / "raw_appointments.xlsx", dtype=str)
    raw_adm = pd.read_excel(DATA / "raw_admissions.xlsx", dtype=str)
    raw_inv = pd.read_csv(DATA / "raw_invoices.csv", dtype=str)
    raw_clm = pd.read_excel(DATA / "raw_insurance_claims.xlsx", dtype=str)
    appts_complete = len(raw_app) >= RAW_APPOINTMENT_ROWS
    checks["Rows in raw_appointments"] = (len(raw_app), RAW_APPOINTMENT_ROWS)

    # -------------------------------------------------------------- 2.2 patients: one person, one patient id
    p = raw_pat.copy()
    p["registration_date"] = pd.to_datetime(p.registration_date)
    p["_key_name"] = p.full_name.str.strip().str.lower()
    p["_key_dob"] = p.date_of_birth.fillna("")
    p = p.sort_values(["phone", "_key_dob", "_key_name", "registration_date", "patient_id"])
    p["master_patient_id"] = p.groupby(["phone", "_key_dob", "_key_name"]).patient_id.transform("first")
    patient_id_map = p.set_index("patient_id").master_patient_id
    checks["Duplicate patient registrations merged"] = (int((p.patient_id != p.master_patient_id).sum()), 600)

    patients = p[p.patient_id == p.master_patient_id].copy()
    patients["full_name"] = initcap(patients.full_name.str.strip())
    patients["gender"] = patients.gender.str.strip().str.lower().map({"m": "Male", "male": "Male", "f": "Female", "female": "Female"})
    patients["city"] = initcap(patients.city.str.strip()).replace({"Bangalore": "Bengaluru", "Gurgaon": "Gurugram", "Bombay": "Mumbai", "Delhi": "New Delhi"})
    patients["date_of_birth"] = pd.to_datetime(patients.date_of_birth, errors="coerce")
    patients = patients.drop(columns=["_key_name", "_key_dob", "master_patient_id"]).sort_values("patient_id")
    checks["Rows in clean patients"] = (len(patients), 40000)

    # -------------------------------------------------------------- 2.3 appointments
    a = raw_app.copy()
    checks["Status spellings in raw data"] = (a.status.nunique(), 13)
    checks["Duplicate appointment rows removed"] = (int(a.appointment_id.duplicated().sum()), 240)
    a = a.drop_duplicates("appointment_id", keep="first")
    a["patient_id"] = a.patient_id.map(patient_id_map).fillna(a.patient_id)
    slash = a.appointment_date.str.fullmatch(r"\d{2}/\d{2}/\d{4}")
    checks["Dates in DD/MM/YYYY format"] = (int(slash.sum()), 4152)
    a["appointment_date"] = pd.to_datetime(a.appointment_date.where(~slash), errors="coerce").fillna(
        pd.to_datetime(a.appointment_date.where(slash), format="%d/%m/%Y", errors="coerce"))
    norm = a.status.str.strip().str.lower().str.replace("-", "", regex=False).str.replace(" ", "", regex=False)
    a["status"] = norm.map({"completed": "Completed", "noshow": "No-Show", "cancelled": "Cancelled", "canceled": "Cancelled"})
    assert a.status.notna().all(), "unmapped appointment status"
    slot, check_in = as_time(a.slot_time), as_time(a.check_in_time)
    start, end = as_time(a.consult_start_time), as_time(a.consult_end_time)
    swapped = end < start
    checks["Swapped consult times"] = (int(swapped.sum()), 60)
    start, end = start.where(~swapped, end), end.where(~swapped, start)   # LEAST / GREATEST
    a["booked_at"] = pd.to_datetime(a.booked_at)
    a["lead_days"] = (a.appointment_date - a.booked_at.dt.normalize()).dt.days
    a["wait_minutes"] = minutes(pd.concat([check_in, slot], axis=1).max(axis=1), start)   # GREATEST ignores NULLs
    a["consult_minutes"] = minutes(start, end)
    a["slot_hour"] = (slot.dt.total_seconds() // 3600).astype("Int64")
    appointments = a
    checks["Rows in clean appointments"] = (len(a), 115027)
    for st, exp in (("Completed", 99684), ("No-Show", 9568), ("Cancelled", 5775)):
        checks[f"  · {st}"] = (int((a.status == st).sum()), exp)
    checks["Average wait, completed visits (min)"] = (round(a.loc[a.status == "Completed", "wait_minutes"].mean(), 1), 19.0)

    # -------------------------------------------------------------- 2.4 admissions, invoices, claims
    ad = raw_adm.copy()
    ad["patient_id"] = ad.patient_id.map(patient_id_map).fillna(ad.patient_id)
    ad["admit_datetime"] = pd.to_datetime(ad.admit_datetime)
    ad["discharge_datetime"] = pd.to_datetime(ad.discharge_datetime)
    ad["admit_date"] = ad.admit_datetime.dt.normalize()
    ad["discharge_date"] = ad.discharge_datetime.dt.normalize()
    ad["los_days"] = (ad.discharge_date - ad.admit_date).dt.days
    admissions = ad
    checks["Rows in clean admissions"] = (len(ad), 33062)

    inv = raw_inv.copy()
    inv["patient_id"] = inv.patient_id.map(patient_id_map).fillna(inv.patient_id)
    for c in ("consultation_charge", "procedure_charge", "lab_charge", "room_charge", "discount", "total_amount"):
        inv[c] = pd.to_numeric(inv[c].str.strip().replace("", np.nan), errors="coerce")
    checks["Invoices: missing totals"] = (int(inv.total_amount.isna().sum()), 420)
    checks["Invoices: negative discounts"] = (int((inv.discount < 0).sum()), 35)
    inv["discount"] = inv.discount.abs()
    rebuilt = inv[["consultation_charge", "procedure_charge", "lab_charge", "room_charge"]].sum(axis=1) - inv.discount
    inv["total_amount"] = inv.total_amount.fillna(rebuilt)
    orphan = (inv.visit_type == "OPD") & ~inv.appointment_id.isin(appointments.appointment_id)
    if not appts_complete:   # missing rows are not orphans: only ids beyond the file's last appointment are
        orphan &= id_number(inv.appointment_id) > id_number(appointments.appointment_id).max()
    checks["Invoices: OPD orphans dropped"] = (int(orphan.sum()), 45)
    invoices = inv[~orphan].copy()
    invoices["invoice_date"] = pd.to_datetime(invoices.invoice_date)
    checks["Rows in clean invoices"] = (len(invoices), 132602)

    clm = raw_clm[raw_clm.invoice_id.isin(invoices.invoice_id)].copy()
    clm["submitted_date"] = pd.to_datetime(clm.submitted_date)
    clm["settled_date"] = pd.to_datetime(clm.settled_date)
    for c in ("claim_amount", "approved_amount"):
        clm[c] = pd.to_numeric(clm[c], errors="coerce")
    clm["settlement_days"] = (clm.settled_date - clm.submitted_date).dt.days
    claims = clm
    checks["Rows in clean insurance_claims"] = (len(clm), 24894)

    # -------------------------------------------------------------- completed OPD visits (appointments + invoice-only)
    opd_inv = invoices[invoices.visit_type == "OPD"]
    rev = opd_inv.groupby("appointment_id").total_amount.sum()
    done = appointments[appointments.status == "Completed"]
    from_file = pd.DataFrame({"appointment_id": done.appointment_id, "patient_id": done.patient_id, "doctor_id": done.doctor_id,
                              "hospital_id": done.hospital_id, "department_id": done.department_id, "visit_date": done.appointment_date,
                              "revenue": done.appointment_id.map(rev).fillna(0.0), "source": "appointment file"})
    extra = opd_inv[~opd_inv.appointment_id.isin(appointments.appointment_id)].drop_duplicates("appointment_id")
    from_inv = pd.DataFrame({"appointment_id": extra.appointment_id, "patient_id": extra.patient_id, "doctor_id": np.nan,
                             "hospital_id": extra.hospital_id, "department_id": np.nan, "visit_date": extra.invoice_date,
                             "revenue": extra.appointment_id.map(rev), "source": "invoice only"})
    opd_visits = pd.concat([from_file, from_inv], ignore_index=True)
    checks["Completed OPD visits (incl. invoice-only)"] = (len(opd_visits), 99684)

    return {"hospitals": hospitals, "departments": departments, "doctors": doctors, "patients": patients,
            "appointments": appointments, "admissions": admissions, "invoices": invoices, "claims": claims,
            "opd_visits": opd_visits, "patient_id_map": patient_id_map, "checks": checks, "appts_complete": appts_complete}
