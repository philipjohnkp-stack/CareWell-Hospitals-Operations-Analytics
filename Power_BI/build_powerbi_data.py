"""Build the 7 star-schema views of Part 4 as Excel tables for Power BI (Part 5).

The SQL pipeline builds these in SQL Server; this script applies the same Part 2 cleaning rules
(Python_modeling/carewell_clean.py) and Part 4 view definitions in pandas, so Power BI in the browser can import one workbook.

Run from the project folder:  .venv/bin/python -I Power_BI/build_powerbi_data.py
Output:                       Power_BI/CareWell_PowerBI_Data.xlsx

While Dataset/raw_appointments.xlsx is incomplete, Fact_OPD also carries the billed visits that are missing from it
(source = "invoice only": status Completed, dated by invoice, no doctor/department/channel/wait), so revenue and visit
counts stay complete. Replace the file and rerun: those rows disappear on their own.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Python_modeling"))
from carewell_clean import load_clean  # noqa: E402

OUT = ROOT / "Power_BI" / "CareWell_PowerBI_Data.xlsx"

t = load_clean()
appointments, admissions, invoices, claims = t["appointments"], t["admissions"], t["invoices"], t["claims"]
hospitals, departments, doctors, patients, visits = t["hospitals"], t["departments"], t["doctors"], t["patients"], t["opd_visits"]
checks = {k: v for k, v in t["checks"].items() if not k.startswith("Rows in clean")}


# ------------------------------------------------------------------ Part 4 views
def bucket(d):
    return np.select([d <= 0, d <= 3, d <= 7], ["Same day", "1–3 days", "4–7 days"], "8+ days")


opd_rev = invoices.dropna(subset=["appointment_id"]).groupby("appointment_id").total_amount.sum()
vw_fact_opd = pd.DataFrame({
    "appointment_id": appointments.appointment_id, "patient_id": appointments.patient_id, "doctor_id": appointments.doctor_id,
    "hospital_id": appointments.hospital_id, "department_id": appointments.department_id, "appointment_date": appointments.appointment_date,
    "slot_hour": appointments.slot_hour, "booking_channel": appointments.booking_channel, "lead_time_bucket": bucket(appointments.lead_days),
    "status": appointments.status, "is_no_show": (appointments.status == "No-Show").astype(int),
    "wait_minutes": appointments.wait_minutes.round(2), "consult_minutes": appointments.consult_minutes.round(2),
    "revenue": appointments.appointment_id.map(opd_rev).fillna(0.0),   # LEFT JOIN: unbilled rows keep revenue 0
    "source": "appointment file"})
inv_only = visits[visits.source == "invoice only"]
if len(inv_only):
    vw_fact_opd = pd.concat([vw_fact_opd, pd.DataFrame({
        "appointment_id": inv_only.appointment_id, "patient_id": inv_only.patient_id, "hospital_id": inv_only.hospital_id,
        "appointment_date": inv_only.visit_date, "status": "Completed", "is_no_show": 0, "revenue": inv_only.revenue,
        "source": "invoice only"})], ignore_index=True)

# readmitted_30d: next admission of the same patient (LEAD) within 30 days (30 x 24 h) of this discharge;
# measured on the timestamps, which reproduces the expected checks (Q6 Cardiology 16.1%, Checkpoint 5 10.7%)
ad = admissions.sort_values(["patient_id", "admit_datetime", "admission_id"]).copy()
ad["next_admit_datetime"] = ad.groupby("patient_id").admit_datetime.shift(-1)
within_30 = (ad.next_admit_datetime - ad.discharge_datetime) <= pd.Timedelta(days=30)
ad["readmitted_30d"] = np.where(ad.discharge_datetime.isna(), np.nan, within_30.astype(float))
ipd_rev = invoices.dropna(subset=["admission_id"]).groupby("admission_id").total_amount.sum()
vw_fact_ipd = pd.DataFrame({
    "admission_id": ad.admission_id, "patient_id": ad.patient_id, "doctor_id": ad.attending_doctor_id, "hospital_id": ad.hospital_id,
    "department_id": ad.department_id, "admit_date": ad.admit_date, "discharge_date": ad.discharge_date, "admission_type": ad.admission_type,
    "diagnosis": ad.diagnosis, "bed_type": ad.bed_type, "discharge_status": ad.discharge_status, "los_days": ad.los_days.astype("Int64"),
    "readmitted_30d": pd.array(ad.readmitted_30d, dtype="Int64"), "revenue": ad.admission_id.map(ipd_rev).fillna(0.0)}).sort_values("admission_id")

inv_info = invoices.set_index("invoice_id")[["hospital_id", "visit_type"]]
vw_fact_claims = claims.join(inv_info, on="invoice_id")[[
    "claim_id", "invoice_id", "hospital_id", "visit_type", "insurer", "submitted_date", "settled_date", "claim_status",
    "rejection_reason", "claim_amount", "approved_amount", "settlement_days"]].copy()
vw_fact_claims["settlement_days"] = vw_fact_claims.settlement_days.astype("Int64")

vw_dim_hospital = hospitals.copy()
vw_dim_department = departments[["department_id", "department_name"]].copy()
vw_dim_doctor = doctors[["doctor_id", "doctor_name", "employment_type", "consultation_fee", "joining_date"]].copy()
vw_dim_doctor["joining_date"] = pd.to_datetime(vw_dim_doctor.joining_date)
age = 2025 - patients.date_of_birth.dt.year   # age on 31 Dec 2025
age_band = pd.cut(age, [-1, 14, 29, 44, 59, 200], labels=["0–14", "15–29", "30–44", "45–59", "60+"]).astype(object).where(age.notna(), "Unknown")
vw_dim_patient = pd.DataFrame({   # no names, phones or dates of birth: patient data stays private
    "patient_id": patients.patient_id, "gender": patients.gender, "city": patients.city, "age_band": age_band,
    "insurance_status": np.where(patients.insurance_provider.notna(), "Insured", "Uninsured"),
    "insurance_provider": patients.insurance_provider}).sort_values("patient_id")

views = {"Fact_OPD": vw_fact_opd, "Fact_IPD": vw_fact_ipd, "Fact_Claims": vw_fact_claims, "Hospital": vw_dim_hospital,
         "Department": vw_dim_department, "Doctor": vw_dim_doctor, "Patient": vw_dim_patient}
checks["Rows in Fact_OPD (appointment file)"] = (int((vw_fact_opd.source == "appointment file").sum()), 115027)
for name, exp in (("Fact_IPD", 33062), ("Fact_Claims", 24894), ("Patient", 40000)):
    checks[f"Rows in {name}"] = (len(views[name]), exp)

# ------------------------------------------------------------------ Checkpoint 5 (Year = 2025, all hospitals), computed here
opd_y = vw_fact_opd.appointment_date.dt.year
ipd_y = vw_fact_ipd.admit_date.dt.year
rev = {y: vw_fact_opd.revenue[opd_y == y].sum() + vw_fact_ipd.revenue[ipd_y == y].sum() for y in (2024, 2025)}
ipd25 = vw_fact_ipd[ipd_y == 2025]
booked25 = vw_fact_opd[(opd_y == 2025) & (vw_fact_opd.source == "appointment file")]
checks["CP5 Total Revenue (₹ Cr)"] = (round(rev[2025] / 1e7, 2), 245.14)
checks["CP5 Revenue YoY %"] = (round(100 * (rev[2025] / rev[2024] - 1), 1), 16.2)
checks["CP5 OPD Visits"] = (int(((opd_y == 2025) & (vw_fact_opd.status == "Completed")).sum()), 55098)
checks["CP5 Admissions"] = (len(ipd25), 17919)
checks["CP5 No-Show Rate %"] = (round(100 * booked25.is_no_show.mean(), 1), 8.3)
checks["CP5 ALOS (days)"] = (round(ipd25.los_days[ipd25.admission_type != "Day Care"].mean(), 2), 4.05)
checks["CP5 Readmission Rate %"] = (round(100 * ipd25.readmitted_30d.sum() / ipd25.readmitted_30d.notna().sum(), 1), 10.7)

# ------------------------------------------------------------------ write one Excel table per view
with pd.ExcelWriter(OUT, engine="xlsxwriter", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xw:
    for name, df in views.items():
        df = df.reset_index(drop=True)
        df.to_excel(xw, sheet_name=name, index=False, startrow=1, header=False)
        ws = xw.sheets[name]
        ws.add_table(0, 0, len(df), len(df.columns) - 1, {"name": name, "style": "Table Style Light 9",
                                                           "columns": [{"header": c} for c in df.columns]})
        ws.set_column(0, len(df.columns) - 1, 16)

print(f"{'Check':45} {'Result':>12} {'Expected':>10}")
for k, (got, exp) in checks.items():
    print(f"{k:45} {got:>12} {exp:>10}  {'OK' if got == exp else 'differs'}")
print("written:", OUT.relative_to(ROOT), {k: len(v) for k, v in views.items()})
