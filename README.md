# CareWell Hospitals – 2024-25 Operations Analytics

> Portfolio case study · SQL Server (T-SQL) · Python · Power BI · CareWell Hospitals is a **fictional** 8-hospital Indian chain – all data is **synthetic**.

## Project overview
The COO needs a trustworthy review of **2024-25 operations** across 8 hospitals: where revenue came from, where patients wait, which departments readmit, which insurers reject claims and whether new patients come back.
Five raw exports (about 346,000 rows) were profiled, cleaned, modelled as a star schema, analysed against 15 business questions and published as a Power BI source model, a findings memo and a 10-slide board deck.

## Dataset description
| Table | Rows | Key columns |
|---|---:|---|
| `hospitals` · `departments` · `doctors` | 8 · 8 · 77 | hospital, department, doctor, consultation fee, employment type |
| `raw_patients` | 40,600 | `patient_id`, gender, date of birth, city, phone, insurance provider |
| `raw_appointments` | 115,267 (extract in hand: 90,610) | status, booking channel, check-in and consult times |
| `raw_admissions` | 33,062 | admit / discharge datetimes, admission type, diagnosis, bed type |
| `raw_invoices` | 132,647 | visit type, charges, discount, total, payment mode and status |
| `raw_insurance_claims` | 24,905 | insurer, claim and approved amount, status, rejection reason |

Period: January 2024 – December 2025 · 8 hospitals in 7 cities (Mumbai, Bengaluru ×2, New Delhi, Gurugram, Hyderabad, Pune, Jaipur).

## Cleaning methodology
1. **Profile** every table for spellings, duplicates, date formats, swapped times, missing and negative amounts, orphans: seven profiling checks (P1-P7) in `SQL_EDA/carewell_pipeline.sql` Part 2, each with its expected count.
2. **Load** the raw exports untouched as text (`nvarchar(255)`) so no problem is hidden by type inference.
3. **Clean** with documented rules: status and gender/city spellings mapped to one value; duplicate registrations merged on phone + date of birth + name (`patient_id_map`); duplicate appointment rows removed with `ROW_NUMBER`; DD/MM and ISO dates parsed explicitly; swapped consult times corrected with `LEAST/GREATEST`; negative discounts made absolute; missing invoice totals rebuilt from their components; orphan invoices and appointments filtered with `EXISTS`.
4. **Never guess silently:** where an extract is incomplete the project says so (see Limitations) rather than inventing values.
5. **The same rules run in pandas** (`Python_modeling/carewell_clean.py`), so every result is reproduced outside SQL Server.

## Validation checks
Every clean table is reconciled to its expected control value (`Python_modeling/results/checkpoints.md`):

| Check | Expected | Result | Status |
|---|---|---|---|
| Swapped consult times (P4) | 60 | 60 | ✅ |
| Duplicate patient registrations (P6; key: phone + DOB + name) | 600 | 600 | ✅ |
| Missing totals / negative discounts / orphan invoices (P7) | 420 / 35 / 45 | 420 / 35 / 45 | ✅ |
| Gender / city spellings (P5) | – | 6 spellings → 2 values; 19 → 11 cities | ✅ |
| Clean patients / admissions / invoices / claims | 40,000 / 33,062 / 132,602 / 24,894 | same | ✅ |
| Status spellings, duplicate rows, DD/MM dates (P1-P3) | 13 / 240 / 4,152 | 9 / 0 / 3,266 | ⏳ needs full appointments extract |
| Clean appointments (Completed · No-Show · Cancelled) | 115,027 (99,684 · 9,568 · 5,775) | 90,610 (90,605 · 3 · 2) | ⏳ needs full appointments extract |
| Average wait, completed visits | 19.0 min | 19.3 min (91% of visits) | ⏳ needs full appointments extract |

**Working around the incomplete extract.** Every billed OPD visit has an invoice, so the 9,073 completed visits missing from the appointments file are rebuilt from their invoices (`opd_visits`, source `invoice only`). A visit counts as an orphan only when its appointment ID is beyond the last real ID (A115028+), which gives exactly the expected 45. Result: 99,678 of 99,684 completed visits, and revenue that matches the control values to the rupee.

## Data model (star schema, `SQL_EDA/carewell_pipeline.sql` Part 4)
```mermaid
erDiagram
    DimDate ||--o{ FactOPD : "appointment_date"
    DimDate ||--o{ FactIPD : "admit_date"
    DimDate ||--o{ FactClaims : "submitted_date"
    DimHospital ||--o{ FactOPD : hospital_id
    DimHospital ||--o{ FactIPD : hospital_id
    DimHospital ||--o{ FactClaims : hospital_id
    DimDepartment ||--o{ FactOPD : department_id
    DimDepartment ||--o{ FactIPD : department_id
    DimDoctor ||--o{ FactOPD : doctor_id
    DimDoctor ||--o{ FactIPD : doctor_id
    DimPatient ||--o{ FactOPD : patient_id
    DimPatient ||--o{ FactIPD : patient_id
```
`FactOPD` (one row per outpatient appointment or invoice-only visit), `FactIPD` (one row per admission, 33,062) and `FactClaims` (one row per insurance claim, 24,894) share conformed dimensions for hospital (8), department (8), doctor (77), patient (40,000) and a marked, gap-free date table. All relationships are one-to-many, single direction, dimension → fact.
Revenue = OPD invoice totals (dated by visit) + IPD invoice totals (dated by admission); readmission = a repeat admission within 30 days of discharge; ALOS excludes day-care admissions. The 20 DAX measures are in `Power_BI/REPORT_GUIDE.md` (DIVIDE everywhere, time intelligence on the date table).

## Dashboard
![CareWell 2025 operations dashboard](docs/images/dashboard.png)

*Python-rendered dashboard from the validated results (`Presentable/build_dashboard_images.py`). The Power BI report page designs, measures and model are specified in `Power_BI/REPORT_GUIDE.md`; the `.pbix` file itself is not built (see Limitations).*

![Monthly revenue](docs/images/monthly_revenue.png)
![Koramangala wait by weekday](docs/images/koramangala_wait.png)
![Readmission by department](docs/images/readmission_by_department.png)

## Key insights
Answers to all 15 COO questions with the SQL: `SQL_EDA/carewell_pipeline.sql` Part 3 · results: `Python_modeling/results/CareWell_Analysis_Results.xlsx`.

**Headline (2025):** revenue **₹245.14 Cr (+16.2% vs 2024)** · **17,919** admissions · ALOS **4.05 days** · readmission rate **10.7%** · OPD visits 55,092.

1. **Revenue is led by Koramangala (₹46.9 Cr) and Saket (₹42.0 Cr);** Kharadi (opened Jul 2024) is smallest at ₹15.3 Cr. 2025 was above 2024 in every month.
2. **Koramangala's Saturday wait is 44.5 min against about 20.6 on weekdays** – double – and Dr. Siddharth Reddy (Dermatology) waits 37.7 min against the hospital's 25.2.
3. **Cardiology readmits 16.1% within 30 days**, the highest department (target 10%); Orthopedics has the longest stay (5.31 days).
4. **Care Health rejects 20.2% of claims** (about 3× other insurers, mostly "Pre-authorisation not obtained"); ICICI Lombard has the slowest median settlement at 26 days.
5. **Indiranagar is the fullest hospital (70.0% bed occupancy), Kharadi the emptiest (55.2%).**
6. **Patient retention is slipping:** 30.5% of January-2024 new patients returned within 90 days, falling to 25.8% for December.

| Question | Answer |
|---|---|
| Q1 Monthly OPD growth | Dec 2025: 4,950 visits, +5.7% MoM |
| Q3 Top doctor by OPD revenue | Cardiology: Dr. Anil Das (Koramangala) |
| Q4 2nd-highest fee per department | Orthopedics tie at ₹1,340 (2 doctors) |
| Q9 Registered in 2025, never visited | Pune highest, 413 |
| Q12 Andheri admissions, 7-day average | 2 Jul 2025: 14 admissions, average 10.0 |
| Q2, Q8 | No-show analysis and 3+-department patients need the full appointments extract |

## Recommendations
1. **Koramangala Saturdays:** add doctor sessions; re-measure the wait in 8 weeks.
2. **Cardiology readmissions:** 7-day post-discharge follow-up call; target 10%.
3. **Care Health claims:** make pre-authorisation a hard check at admission.
4. **Indiranagar beds (70% average, 87% in August):** review elective scheduling and a bed-expansion case.
5. **Patient retention:** book the follow-up visit before the patient leaves.

Full memo: [`Presentable/findings_memo.pdf`](Presentable/findings_memo.pdf) · board deck: [`Presentable/CareWell_Board_Review.pptx`](Presentable/CareWell_Board_Review.pptx).

## How to reproduce
Requirements: Python 3.9+ with `pandas numpy openpyxl xlsxwriter python-pptx pymupdf matplotlib`; SQL Server 2022 + SSMS (optional); Power BI Desktop (optional). Run from the project folder:
```bash
python -I Python_modeling/carewell_analysis.py     # Q1-Q15, headline numbers, checkpoints.md
python -I Power_BI/build_powerbi_data.py           # Power BI source workbook (7 tables)
python -I Presentable/build_presentable.py         # memo + 10-slide deck
python -I Presentable/build_dashboard_images.py    # README dashboard and charts
```
SQL Server: import each `Dataset/` file as a table in a database called `carewell` (every column of the `raw_` tables as `nvarchar(255)`), then run `SQL_EDA/carewell_pipeline.sql` top to bottom.

## Repository layout
```text
├── README.md
├── Dataset/        3 masters + raw exports (raw_appointments.xlsx incomplete, not committed)
├── SQL_EDA/        carewell_pipeline.sql: profiling, cleaning, 15 COO questions, 7 star-schema views (T-SQL)
├── Python_modeling/  carewell_clean.py · carewell_analysis.py · results/ (Excel results, checkpoints.md, key_numbers.json)
├── Power_BI/       build_powerbi_data.py · CareWell_PowerBI_Data.xlsx · REPORT_GUIDE.md (model, 20 DAX measures, 3 pages)
├── Presentable/    findings_memo (.md/.pdf) · CareWell_Board_Review.pptx · build scripts
└── docs/images/    dashboard and charts used in this README
```

## Tools & team
- **Tools:** SQL Server 2022 / T-SQL (cleaning, star schema, 15 analysis queries), Python 3 with pandas / matplotlib / python-pptx (cleaning, analysis, reporting), Power BI (model and report specification), Git + GitHub.
- **Team:** Philip John.

## Limitations & assumptions
- **Incomplete appointments extract:** it holds 90,610 of 115,267 rows and almost no No-Show or Cancelled rows, so the no-show analysis (Q2) and the No-Show Rate are not reported. Q1, Q3, Q8, Q10 and Q11 use the 90,605 completed visits (plus invoice-rebuilt visits for counts and revenue), so values sit within 1-9% of the expected ones; rankings match.
- **T-SQL not executed here:** `SQL_EDA/carewell_pipeline.sql` is written for SQL Server 2022 and was not run on this machine (macOS); the same rules are executed and verified in Python.
- **Power BI file not built:** the `.pbix` is specified in `Power_BI/REPORT_GUIDE.md` but not built (Power BI Desktop is Windows-only). To complete it: put the full `raw_appointments` file in `Dataset/`, rerun the scripts, run the SQL in SSMS and build the report from the guide.
- Finance should date revenue by invoice (discharge) date; Power BI dates IPD revenue by admission, so its totals differ slightly.

*All patients, doctors and records are synthetic. No real patient information is included.*
