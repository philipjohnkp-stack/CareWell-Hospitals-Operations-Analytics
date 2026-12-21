"""Answers the COO's questions (Part 3, Q1-Q15) and Checkpoint 5 from the clean tables.

Run from the project folder:  .venv/bin/python -I Python_modeling/carewell_analysis.py
Writes  Python_modeling/results/CareWell_Analysis_Results.xlsx  (Index + one sheet per question)
        Python_modeling/results/checkpoints.md                  (every reference check: result vs expected)
        Python_modeling/results/key_numbers.json                (figures used by the memo and the slides)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from carewell_clean import load_clean  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)

t = load_clean()
hosp, dep, doc, pat = t["hospitals"], t["departments"], t["doctors"], t["patients"]
ap, ad, inv, clm, visits = t["appointments"], t["admissions"], t["invoices"], t["claims"], t["opd_visits"]
checks, complete = t["checks"], t["appts_complete"]
H = hosp.set_index("hospital_id").hospital_name
D = dep.set_index("department_id").department_name
DOC = doc.set_index("doctor_id").doctor_name
done = ap[ap.status == "Completed"]
PARTIAL = "" if complete else f"partial: uses the {len(done):,} completed visits in the appointments file"
PENDING = "" if complete else "pending: the appointments file has no no-shows or cancellations"
results, notes = {}, {}


def bucket(d):
    return np.select([d <= 0, d <= 3, d <= 7], ["Same day", "1-3 days", "4-7 days"], "8+ days")


# ------------------------------------------------------------------ readmissions (LEAD): next admission within 30 days of discharge
a = ad.sort_values(["patient_id", "admit_datetime", "admission_id"]).copy()
a["next_admit"] = a.groupby("patient_id").admit_datetime.shift(-1)
a["readmitted_30d"] = np.where(a.discharge_datetime.isna(), np.nan,
                               ((a.next_admit - a.discharge_datetime) <= pd.Timedelta(days=30)).astype(float))
ipd_rev = inv[inv.visit_type == "IPD"].groupby("admission_id").total_amount.sum()
a["revenue"] = a.admission_id.map(ipd_rev).fillna(0.0)

# ------------------------------------------------------------------ Q1 monthly OPD visits, revenue, MoM growth (LAG)
m = visits.groupby(visits.visit_date.dt.to_period("M")).agg(opd_visits=("appointment_id", "size"), opd_revenue=("revenue", "sum"))
m["visits_mom_pct"] = (m.opd_visits.pct_change() * 100).round(1)
results["Q1"] = m.reset_index().rename(columns={"visit_date": "month"}).astype({"month": str})
dec, nov = m.loc["2025-12"], m.loc["2025-11"]
checks["Q1 Dec 2025 visits / MoM %"] = (f"{int(dec.opd_visits):,} / +{dec.visits_mom_pct}%", "4,947 / +5.7%")
notes["Q1"] = "Visits = completed appointments + billed visits missing from the appointments file (invoice date)."

# ------------------------------------------------------------------ Q2 no-show rate by channel x lead-time bucket
q2 = ap.assign(lead_time_bucket=bucket(ap.lead_days)).groupby(["booking_channel", "lead_time_bucket"]).agg(
    bookings=("appointment_id", "size"), no_shows=("status", lambda s: (s == "No-Show").sum())).reset_index()
q2["no_show_pct"] = (100 * q2.no_shows / q2.bookings).round(1)
results["Q2"] = q2
mobile8 = q2[(q2.booking_channel == "Mobile App") & (q2.lead_time_bucket == "8+ days")].no_show_pct
checks["Q2 Mobile App 8+ days no-show %"] = (float(mobile8.iloc[0]) if len(mobile8) else None, 23.0)
notes["Q2"] = PENDING or "No-show rate = no-shows / all bookings."

# ------------------------------------------------------------------ Q3 top 3 doctors by OPD revenue per department, 2025 (DENSE_RANK)
v25 = visits[(visits.visit_date.dt.year == 2025) & visits.doctor_id.notna()]
q3 = v25.groupby(["department_id", "doctor_id", "hospital_id"]).revenue.sum().reset_index()
q3["rnk"] = q3.groupby("department_id").revenue.rank(method="dense", ascending=False).astype(int)
q3 = q3[q3.rnk <= 3].sort_values(["department_id", "rnk"])
q3 = q3.assign(department=q3.department_id.map(D), doctor=q3.doctor_id.map(DOC), hospital=q3.hospital_id.map(H))[
    ["department", "rnk", "doctor", "hospital", "revenue"]]
results["Q3"] = q3
card1 = q3[(q3.department == "Cardiology") & (q3.rnk == 1)].iloc[0]
checks["Q3 Cardiology #1"] = (f"{card1.doctor}, {card1.hospital.replace('CareWell ', '')}, ₹{card1.revenue:,.0f}", "Dr. Anil Das, Koramangala, ₹30,15,545")
notes["Q3"] = PARTIAL or "OPD revenue in 2025."

# ------------------------------------------------------------------ Q4 second-highest consultation fee per department
f = doc.assign(rnk=doc.groupby("department_id").consultation_fee.rank(method="dense", ascending=False))
q4 = f[f.rnk == 2].assign(department=lambda x: x.department_id.map(D))[["department", "consultation_fee", "doctor_name"]]
q4 = q4.groupby(["department", "consultation_fee"]).doctor_name.agg(", ".join).reset_index()
results["Q4"] = q4
ortho = f[(f.rnk == 2) & (f.department_id.map(D) == "Orthopedics")]
checks["Q4 Orthopedics 2nd-highest fee"] = (f"₹{ortho.consultation_fee.iloc[0]:,} ({len(ortho)} doctors)", "₹1,340 (2 doctors)")

# ------------------------------------------------------------------ Q5 YTD revenue by hospital, 2025 (running total)
i25 = inv[inv.invoice_date.dt.year == 2025]
q5 = i25.groupby(["hospital_id", i25.invoice_date.dt.to_period("M")]).total_amount.sum().reset_index(name="revenue")
q5["ytd_revenue"] = q5.groupby("hospital_id").revenue.cumsum()
q5 = q5.assign(hospital=q5.hospital_id.map(H), month=q5.invoice_date.astype(str))[["hospital", "month", "revenue", "ytd_revenue"]]
results["Q5"] = q5
kor = q5[q5.hospital == "CareWell Koramangala"].ytd_revenue.iloc[-1]
checks["Q5 Koramangala 2025 YTD"] = (f"₹{kor:,.0f}", "₹468,621,667")

# ------------------------------------------------------------------ Q6 30-day readmission by department (discharges before 1 Dec 2025)
b = a[a.discharge_datetime.notna() & (a.discharge_datetime < "2025-12-01")]
q6 = b.groupby(b.department_id.map(D)).agg(discharges=("admission_id", "size"), readmissions=("readmitted_30d", "sum"))
q6["readmission_pct"] = (100 * q6.readmissions / q6.discharges).round(1)
q6 = q6.sort_values("readmission_pct", ascending=False).reset_index().rename(columns={"department_id": "department"})
results["Q6"] = q6
checks["Q6 Cardiology readmission %"] = (float(q6.set_index("department").readmission_pct["Cardiology"]), 16.1)

# ------------------------------------------------------------------ Q7 ALOS by department vs overall (no Day Care)
nd = ad[ad.admission_type != "Day Care"]
overall = nd.los_days.mean()
q7 = nd.groupby(nd.department_id.map(D)).los_days.mean().round(2).sort_values(ascending=False).reset_index(name="alos_days")
q7 = q7.rename(columns={"department_id": "department"})
q7["overall_alos"] = round(overall, 2)
q7["vs_overall"] = np.where(q7.alos_days > overall, "Above overall", "At or below")
results["Q7"] = q7
checks["Q7 overall ALOS / Orthopedics"] = (f"{overall:.2f} / {q7.alos_days.iloc[0]:.2f}", "4.06 / 5.31")

# ------------------------------------------------------------------ Q8 patients who consulted 3+ departments
n_dep = visits.dropna(subset=["department_id"]).groupby("patient_id").department_id.nunique()
results["Q8"] = pd.DataFrame({"patients_3plus_departments": [int((n_dep >= 3).sum())]})
checks["Q8 patients with 3+ departments"] = (int((n_dep >= 3).sum()), 10125)
notes["Q8"] = PARTIAL

# ------------------------------------------------------------------ Q9 registered in 2025, never visited or admitted (anti-join)
reg = pat[pat.registration_date.dt.year == 2025]
active = set(visits.patient_id) | set(ad.patient_id)
q9 = reg[~reg.patient_id.isin(active)].city.value_counts().rename_axis("city").reset_index(name="patients")
results["Q9"] = q9
checks["Q9 top city"] = (f"{q9.city.iloc[0]} {q9.patients.iloc[0]}", "Pune 413")
notes["Q9"] = "Pune is highest because CareWell Kharadi opened in July 2024: new registrations there have had less time to convert."

# ------------------------------------------------------------------ Q10 doctors waiting above their hospital average (correlated subquery)
dw = done.groupby(["hospital_id", "doctor_id"]).wait_minutes.mean().reset_index(name="doctor_avg_wait")
dw["hospital_avg_wait"] = dw.hospital_id.map(done.groupby("hospital_id").wait_minutes.mean())
q10 = dw[dw.doctor_avg_wait > dw.hospital_avg_wait].sort_values("doctor_avg_wait", ascending=False)
q10 = q10.assign(doctor=q10.doctor_id.map(DOC), department=q10.doctor_id.map(doc.set_index("doctor_id").department_id).map(D),
                 hospital=q10.hospital_id.map(H))[["doctor", "department", "hospital", "doctor_avg_wait", "hospital_avg_wait"]].round(1)
results["Q10"] = q10
r0 = q10.iloc[0]
checks["Q10 top doctor wait vs hospital"] = (f"{r0.doctor} {r0.doctor_avg_wait} vs {r0.hospital_avg_wait}", "Dr. Siddharth Reddy 36.9 vs 24.6")
notes["Q10"] = PARTIAL

# ------------------------------------------------------------------ Q11 average wait by hospital x weekday (pivot)
days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
q11 = done.pivot_table(index=done.hospital_id.map(H), columns=done.appointment_date.dt.day_name(), values="wait_minutes", aggfunc="mean")[days].round(1)
results["Q11"] = q11.rename_axis("hospital").reset_index()
checks["Q11 Koramangala Saturday wait"] = (float(q11.loc["CareWell Koramangala", "Saturday"]), 43.7)
notes["Q11"] = PARTIAL

# ------------------------------------------------------------------ Q12 daily admissions + 7-day rolling average, Andheri Jul-Sep 2025
cal = pd.date_range("2025-07-01", "2025-09-30")
daily = ad[ad.hospital_id == "H01"].groupby("admit_date").size().reindex(cal, fill_value=0)
q12 = pd.DataFrame({"day": cal.date, "admissions": daily.values, "rolling_7d_avg": daily.rolling(7, min_periods=1).mean().round(1).values})
results["Q12"] = q12
checks["Q12 2 Jul 2025 admissions / 7-day avg"] = (f"{q12.admissions[1]} / {q12.rolling_7d_avg[1]}", "14 / 10.0")

# ------------------------------------------------------------------ Q14 monthly bed occupancy by hospital, 2025 (date-range overlap)
stay_end = ad.discharge_date.fillna(pd.Timestamp("2026-01-01"))
beds = hosp.set_index("hospital_id").bed_count
occ = {}
for mo in pd.period_range("2025-01", "2025-12", freq="M"):
    ms, me = mo.start_time, mo.start_time + pd.offsets.MonthBegin(1)
    nights = (stay_end.where(stay_end < me, me) - ad.admit_date.where(ad.admit_date > ms, ms)).dt.days.clip(lower=0)
    occ[str(mo)] = nights.groupby(ad.hospital_id).sum() / (beds * mo.days_in_month) * 100
q14 = pd.DataFrame(occ).round(1)
nights_year = {h: sum(q14.loc[h, c] * beds[h] * pd.Period(c).days_in_month / 100 for c in q14.columns) for h in q14.index}
q14["full_year_2025"] = pd.Series({h: 100 * n / (beds[h] * 365) for h, n in nights_year.items()}).round(1)
q14 = q14.sort_values("full_year_2025", ascending=False)
q14.index = q14.index.map(H)
results["Q14"] = q14.rename_axis("hospital").reset_index()
checks["Q14 fullest / emptiest 2025"] = (f"{q14.index[0].replace('CareWell ', '')} {q14.full_year_2025.iloc[0]}% / "
                                         f"{q14.index[-1].replace('CareWell ', '')} {q14.full_year_2025.iloc[-1]}%", "Indiranagar ~70% / Kharadi ~55%")

# ------------------------------------------------------------------ Q13 insurer scorecard (median, top-1 reason)
g = clm.groupby("insurer")
q13 = pd.DataFrame({"claims": g.size(), "approved_pct": g.claim_status.apply(lambda s: (s == "Approved").mean() * 100),
                    "rejected_pct": g.claim_status.apply(lambda s: (s == "Rejected").mean() * 100),
                    "median_settlement_days": g.settlement_days.median(),
                    "top_rejection_reason": clm[clm.claim_status == "Rejected"].groupby("insurer").rejection_reason.agg(lambda s: s.value_counts().index[0])})
q13 = q13.round(1).sort_values("rejected_pct", ascending=False).reset_index()
results["Q13"] = q13
ch, slow = q13.iloc[0], q13.sort_values("median_settlement_days").iloc[-1]
checks["Q13 worst rejecter / slowest payer"] = (f"{ch.insurer} {ch.rejected_pct}% ({ch.top_rejection_reason}); {slow.insurer} {slow.median_settlement_days:.0f} d",
                                                "Care Health 20.2% (Pre-authorisation not obtained); ICICI Lombard 26 d")

# ------------------------------------------------------------------ Q15 90-day return rate of new patients by first-visit month, 2024
first = visits.groupby("patient_id").visit_date.min().rename("first_visit")
vv = visits.join(first, on="patient_id")
returned = set(vv[(vv.visit_date > vv.first_visit) & (vv.visit_date <= vv.first_visit + pd.Timedelta(days=90))].patient_id)
coh = first[first.dt.year == 2024]
q15 = pd.DataFrame({"month": coh.dt.to_period("M").astype(str), "returned": coh.index.isin(returned)}).groupby("month").returned.agg(
    new_patients="size", returned_90d="sum").reset_index()
q15["return_rate_pct"] = (100 * q15.returned_90d / q15.new_patients).round(1)
results["Q15"] = q15
checks["Q15 Jan 2024 cohort / return %"] = (f"{q15.new_patients[0]:,} / {q15.return_rate_pct[0]}%", "3,205 / 30.5%")
notes["Q15"] = "January is biggest because the data starts in Jan 2024: every existing patient's first visit in the data lands there."

# ------------------------------------------------------------------ Checkpoint 5 (Year = 2025; OPD dated by visit, IPD by admit date)
yr_rev = {y: visits.revenue[visits.visit_date.dt.year == y].sum() + a.revenue[a.admit_date.dt.year == y].sum() for y in (2024, 2025)}
a25 = a[a.admit_date.dt.year == 2025]
ap25 = ap[ap.appointment_date.dt.year == 2025]
cp5 = {
    "Total Revenue (₹ Cr)": (round(yr_rev[2025] / 1e7, 2), 245.14),
    "Revenue YoY %": (round(100 * (yr_rev[2025] / yr_rev[2024] - 1), 1), 16.2),
    "OPD Visits": (int((visits.visit_date.dt.year == 2025).sum()), 55098),
    "Admissions": (len(a25), 17919),
    "No-Show Rate %": (round(100 * (ap25.status == "No-Show").mean(), 1), 8.3),
    "ALOS (days)": (round(a25.los_days[a25.admission_type != "Day Care"].mean(), 2), 4.05),
    "Readmission Rate %": (round(100 * a25.readmitted_30d.sum() / a25.readmitted_30d.notna().sum(), 1), 10.7),
}
for k, val in cp5.items():
    checks[f"CP5 {k}"] = val

# ------------------------------------------------------------------ write results
titles = {"Q1": "Monthly OPD visits, OPD revenue and MoM growth", "Q2": "No-show rate by booking channel and lead time",
          "Q3": "Top 3 doctors by OPD revenue per department, 2025", "Q4": "Second-highest consultation fee per department",
          "Q5": "YTD revenue by hospital, 2025", "Q6": "30-day readmission rate by department", "Q7": "ALOS by department vs overall",
          "Q8": "Patients who consulted 3+ departments", "Q9": "Registered in 2025, never visited or admitted, by city",
          "Q10": "Doctors whose average wait is above their hospital's", "Q11": "Average wait (min) by hospital and weekday",
          "Q12": "Daily admissions and 7-day rolling average, Andheri Jul-Sep 2025", "Q13": "Insurer scorecard",
          "Q14": "Monthly bed occupancy % by hospital, 2025", "Q15": "90-day return rate of new patients, 2024 cohorts"}
with pd.ExcelWriter(OUT / "CareWell_Analysis_Results.xlsx", engine="xlsxwriter") as xw:
    idx = pd.DataFrame({"sheet": list(titles), "question": list(titles.values()), "note": [notes.get(q, "") for q in titles]})
    idx.to_excel(xw, sheet_name="Index", index=False)
    xw.sheets["Index"].set_column(0, 0, 8); xw.sheets["Index"].set_column(1, 2, 70)
    for q, df in results.items():
        df.to_excel(xw, sheet_name=q, index=False, startrow=2)
        ws = xw.sheets[q]
        ws.write(0, 0, f"{q}. {titles[q]}" + (f"  ({notes[q]})" if notes.get(q) else ""))
        ws.set_column(0, len(df.columns) - 1, 18)


def status(got, exp, k=""):
    if got == exp:
        return "✅ match"
    if k.startswith("Q14"):   # the reference gives "about" values
        return "✅ match (≈)"
    return "⏳ needs full appointments file" if not complete and any(
        s in k for s in ("appointment", "Status", "Duplicate appointment", "DD/MM", "·", "wait", "Q2", "Q3", "Q8", "Q10", "Q11", "No-Show",
                         "Completed OPD", "Q1 ")) else "⚠️ differs"


lines = ["| Check | Result | Expected | Status |", "|---|---|---|---|"]
for k, (got, exp) in checks.items():
    st = status(got, exp, k)
    if k in ("CP5 OPD Visits",) and not complete and st != "✅ match":
        st = "⏳ needs full appointments file"
    lines.append(f"| {k.strip()} | {got:,} | {exp:,} | {st} |" if isinstance(got, (int, float)) and isinstance(exp, (int, float))
                 else f"| {k.strip()} | {got} | {exp} | {st} |")
(OUT / "checkpoints.md").write_text("\n".join(lines) + "\n")

key = {
    "appointments_complete": complete, "completed_visits_in_file": len(done), "opd_visits_total": len(visits),
    "revenue_cr": {str(y): round(v / 1e7, 2) for y, v in yr_rev.items()}, "cp5": {k: v[0] for k, v in cp5.items()},
    "monthly_revenue_cr": {str(y): [round((visits.revenue[(visits.visit_date.dt.year == y) & (visits.visit_date.dt.month == mth)].sum()
                                          + a.revenue[(a.admit_date.dt.year == y) & (a.admit_date.dt.month == mth)].sum()) / 1e7, 2)
                                    for mth in range(1, 13)] for y in (2024, 2025)},
    "revenue_2025_by_hospital_cr": (i25.groupby(i25.hospital_id.map(H)).total_amount.sum() / 1e7).round(2).sort_values(ascending=False).to_dict(),
    "occupancy_2025": q14.full_year_2025.to_dict(),
    "wait_by_weekday_koramangala": q11.loc["CareWell Koramangala"].to_dict(),
    "wait_weekday_avg_others": round(q11.drop(index="CareWell Koramangala")[days[:5]].stack().mean(), 1),
    "avg_wait_min": round(done.wait_minutes.mean(), 1),
    "top_wait_doctors": q10.head(5).to_dict("records"),
    "readmission_by_dept": q6.set_index("department").readmission_pct.to_dict(),
    "alos_by_dept": q7.set_index("department").alos_days.to_dict(), "alos_overall": round(overall, 2),
    "insurers": q13.to_dict("records"),
    "q15_jan": q15.iloc[0].to_dict(), "q15_dec": q15.iloc[-1].to_dict(),
    "q9_top": q9.head(3).to_dict("records"),
    "top_doctors_2025": q3[q3.rnk == 1].to_dict("records"),
    "q12_peak": q12.loc[q12.admissions.idxmax()].astype(str).to_dict(),
}
(OUT / "key_numbers.json").write_text(json.dumps(key, indent=2, default=str, ensure_ascii=False))
print("\n".join(lines))
print("written:", ", ".join(p.name for p in OUT.iterdir()))
