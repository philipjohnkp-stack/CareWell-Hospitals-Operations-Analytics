# 🏥 CareWell Hospitals – Operation Analytics
### Multi-Hospital Healthcare Dataset — End-to-End SQL, Python & Power BI Project

> ✅ **Project complete (final version).** One input was incomplete: the appointments extract held 90,610 of the
> 115,267 rows and almost no No-Show or Cancelled rows, so it is not committed. Revenue, visits, inpatient, claims
> and retention results are reconciled to the program's checkpoints; see **Known limitations** below.

## 📌 Overview

This project is a business intelligence case study on the operations of **CareWell Hospitals**,
a chain of 8 hospitals across 7 Indian cities. It covers the full data pipeline — from loading
raw hospital exports into a SQL database and cleaning them, through analysis in Python, to an
executive-facing Power BI dashboard, a 10-slide board deck and a findings memo for the COO.

The raw exports contain **12 planted data-quality problems** (inconsistent spellings, duplicate
records, mixed date formats, swapped times, missing and negative amounts, orphan records) that
must be found and fixed before any analysis — just like real hospital data.

---

## 🗂️ Project Structure

```
├── Dataset/                          # 3 masters + 5 raw exports (raw_appointments.xlsx incomplete, not committed)
├── SQL_EDA/
│   └── student_workbook.sql          # Parts 1–4: profiling, cleaning, 15 COO questions, 7 star-schema views (T-SQL)
├── Python_modeling/
│   ├── carewell_clean.py             # the Part 2 cleaning rules in pandas (shared by every script)
│   ├── carewell_analysis.py          # Q1–Q15 + Checkpoint 5
│   └── results/                      # CareWell_Analysis_Results.xlsx · checkpoints.md · key_numbers.json
├── Power_BI/
│   ├── build_powerbi_data.py         # builds the 7 views as Excel tables
│   ├── CareWell_PowerBI_Data.xlsx    # Power BI source (generated)
│   └── REPORT_GUIDE.md               # model, 20 DAX measures, 3 report pages, Checkpoint 5
└── Presentable/
    ├── build_presentable.py          # builds the memo and the deck from results/
    ├── findings_memo.md / .pdf       # 5 findings, ≤ 250 words
    └── CareWell_Board_Review.pptx    # 10-slide board deck
```

---

## 📊 Dataset

| Field | Detail |
|---|---|
| Source | CareWell Hospitals training dataset (Data Analyst program) |
| Hospitals | 8 (Mumbai, Bengaluru ×2, New Delhi, Gurugram, Hyderabad, Pune, Jaipur) |
| Departments | 8 |
| Doctors | 77 |
| Period | January 2024 – December 2025 |

| Table | Rows | Key columns |
|---|---|---|
| `hospitals` | 8 | `hospital_id`, `hospital_name`, `city`, `state`, `opened_date`, `bed_count`, `opd_rooms` |
| `departments` | 8 | `department_id`, `department_name` |
| `doctors` | 77 | `doctor_id`, `department_id`, `hospital_id`, `consultation_fee`, `employment_type` |
| `raw_patients` | 40,600 | `patient_id`, `gender`, `date_of_birth`, `city`, `phone`, `insurance_provider` |
| `raw_appointments` | 115,267 (file in hand: 90,610) | `appointment_id`, `status`, `booking_channel`, `check_in_time`, `consult_start_time`, `consult_end_time` |
| `raw_admissions` | 33,062 | `admission_id`, `admit_datetime`, `discharge_datetime`, `admission_type`, `diagnosis`, `bed_type` |
| `raw_invoices` | 132,647 | `invoice_id`, `visit_type`, charges, `discount`, `total_amount`, `payment_mode`, `payment_status` |
| `raw_insurance_claims` | 24,905 | `claim_id`, `insurer`, `claim_amount`, `approved_amount`, `claim_status`, `rejection_reason` |

---

## 🧹 Data Quality & Checkpoints

Full list with every value: [`Python_modeling/results/checkpoints.md`](Python_modeling/results/checkpoints.md).

| Check | Guide | Result | Status |
|---|---|---|---|
| P4 Swapped consult times | 60 | 60 | ✅ |
| P5 Gender / city spellings | — | 6 gender spellings for 2 values; 19 city spellings for 11 cities | ✅ |
| P6 Duplicate patient registrations | 600 | 600 (key: phone + DOB + name) | ✅ |
| P7 Missing totals / negative discounts / orphans | 420 / 35 / 45 | 420 / 35 / 45 | ✅ |
| Clean patients / admissions / invoices / claims | 40,000 / 33,062 / 132,602 / 24,894 | same | ✅ |
| P1–P3 status spellings, duplicate rows, DD/MM dates | 13 / 240 / 4,152 | 9 / 0 / 3,266 | ⏳ appointments file |
| Clean appointments (Completed · No-Show · Cancelled) | 115,027 (99,684 · 9,568 · 5,775) | 90,610 (90,605 · 3 · 2) | ⏳ appointments file |
| Average wait, completed visits | 19.0 min | 19.3 min (91% of visits) | ⏳ appointments file |

> **Working around the incomplete file.** Every billed OPD visit has an invoice, so the 9,073 completed visits missing
> from the appointments file are rebuilt from their invoices (`opd_visits`, source `invoice only`). A visit counts as an
> orphan only when its appointment ID is beyond the last real ID (A115028+), which gives exactly the expected 45.
> Result: 99,678 of 99,684 completed visits, and revenue that matches the checkpoints to the rupee.

---

## 🔍 Key Findings (2025)

**Checkpoint 5:** Total revenue **₹245.14 Cr** (+16.2% vs 2024) ✅ · **17,919** admissions ✅ · ALOS **4.05 days** ✅ ·
readmission rate **10.7%** ✅ · OPD visits 55,092 (guide 55,098) · no-show rate ⏳.

| # | Question | Answer | Check |
|---|---|---|---|
| Q1 | Monthly OPD growth | Dec 2025: 4,950 visits, +5.7% MoM | ≈ (guide 4,947) |
| Q2 | No-shows by channel × lead time | needs the full appointments file | ⏳ |
| Q3 | Top doctors by OPD revenue | Cardiology #1 Dr. Anil Das (Koramangala) | doctor ✅, ₹ partial |
| Q4 | 2nd-highest fee per department | Orthopedics tie at ₹1,340 (2 doctors) | ✅ |
| Q5 | 2025 YTD revenue by hospital | Koramangala ₹46,86,21,667 — largest | ✅ |
| Q6 | 30-day readmission by department | Cardiology highest, 16.1% | ✅ |
| Q7 | ALOS by department | Overall 4.06 days; Orthopedics 5.31 | ✅ |
| Q8 | Patients seeing 3+ departments | 9,044 (guide 10,125) | ⏳ |
| Q9 | Registered 2025, never visited | Pune highest, 413 (Kharadi opened Jul 2024) | ✅ |
| Q10 | Doctors waiting above hospital avg | Dr. Siddharth Reddy, Koramangala, 37.7 vs 25.2 min | doctor ✅, minutes ≈ |
| Q11 | Wait by hospital × weekday | Koramangala Saturday 44.5 min vs ~20.6 on weekdays | ≈ (guide 43.7) |
| Q12 | Andheri admissions, 7-day avg | 2 Jul 2025: 14 admissions, avg 10.0 | ✅ |
| Q13 | Insurer scorecard | Care Health rejects 20.2% (pre-auth); ICICI Lombard median 26 days | ✅ |
| Q14 | Bed occupancy 2025 | Indiranagar 70.0% (fullest), Kharadi 55.2% (lowest) | ✅ |
| Q15 | 90-day return, 2024 cohorts | Jan: 3,205 new patients, 30.5% returned; Dec: 25.8% | ✅ |

---

## 🛠️ SQL Pipeline

[`SQL_EDA/student_workbook.sql`](SQL_EDA/student_workbook.sql) (SQL Server 2022, database `carewell`):
Checkpoint 1 counts → P1–P7 profiling → `patient_id_map` (FIRST_VALUE) and clean `patients` → `appointments` in one
CTE statement (ROW_NUMBER de-dup, style 103/23 dates, status mapping, LEAST/GREATEST time fix, lead/wait/consult
minutes) → `admissions`, `invoices` (ABS discounts, rebuilt totals, EXISTS orphan filter), `insurance_claims` →
keys and indexes → Q1–Q15 (LAG, DENSE_RANK, running totals, LEAD, correlated subqueries, conditional pivots,
GENERATE_SERIES calendars, PERCENTILE_CONT) → 7 `vw_` views. Every query carries a one-line business comment and the
Explain prompts are answered inline. *Written for SSMS; the same rules are executed and verified in Python.*

## 🤖 Python Analysis

```bash
.venv/bin/python -I Python_modeling/carewell_analysis.py   # Q1–Q15, Checkpoint 5, checkpoints.md
.venv/bin/python -I Power_BI/build_powerbi_data.py         # Power BI source workbook
.venv/bin/python -I Presentable/build_presentable.py       # memo + 10-slide deck
```

## 📈 Power BI

[`Power_BI/REPORT_GUIDE.md`](Power_BI/REPORT_GUIDE.md): marked date table, single-direction star schema, the 20 DAX
measures, and 3 pages with finding titles — *Revenue up 16% in 2025, led by Koramangala and Saket* ·
*Koramangala's Saturday wait is double its weekdays* · *Cardiology readmits 16% and Care Health rejects 1 in 5 claims*.

## 💡 Recommendations

1. **Koramangala Saturdays** — add doctor sessions; Saturday wait is 44.5 min vs ~20.6 on weekdays.
2. **Cardiology readmissions (16.1%)** — 7-day post-discharge follow-up call; target 10%.
3. **Care Health claims (20.2% rejected)** — make pre-authorisation a hard check at admission.
4. **Indiranagar beds (70% average, 87% in August)** — review elective scheduling and a bed-expansion case.
5. **Patient retention (30.5% → 25.8%)** — book the follow-up visit before the patient leaves.

Full memo: [`Presentable/findings_memo.pdf`](Presentable/findings_memo.pdf) · deck:
[`Presentable/CareWell_Board_Review.pptx`](Presentable/CareWell_Board_Review.pptx).

---

## ⚠️ Known limitations

- **No-show analysis (Q2, No-Show Rate)** is not reported: the appointments extract has 3 no-shows instead of 9,568.
- **Q1, Q3, Q8, Q10, Q11** use the 90,605 completed visits in the extract (plus invoice-rebuilt visits for counts
  and revenue), so their values are within 1–9% of the guide; the rankings match.
- **`SQL_EDA/student_workbook.sql`** was written for SQL Server 2022 and not run here (no SQL Server on macOS); the
  same rules are executed and verified in Python.
- **The `.pbix` report** is specified in `Power_BI/REPORT_GUIDE.md` but not built (Power BI Desktop is Windows-only).

To complete them: put the full `raw_appointments` file in `Dataset/`, rerun the three scripts below, run the SQL in
SSMS, and build the report from the guide.

---

## ⚙️ Setup & Usage

```
SQL Server 2022 + SSMS · Power BI Desktop · Python 3.9+
pip install pandas numpy openpyxl xlsxwriter python-pptx pymupdf
```

Import each file in `Dataset/` as a table in a database called `carewell`, with every column of the `raw_` tables as
`nvarchar(255)` so the planted problems are preserved for cleaning, then run `SQL_EDA/student_workbook.sql`.

---

## 📁 Data Sources

- **CareWell Hospitals dataset** — synthetic training data provided as part of a Data Analyst
  program. All patients, doctors, and records are fictional.

## 👤 Author

**Philip John**
Data Analyst — Portfolio Project

---

*All data is synthetic. No real patient information is included.*
