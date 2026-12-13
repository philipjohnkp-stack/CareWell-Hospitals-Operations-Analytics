# 🏥 CareWell Hospitals – Operation Analytics
### Multi-Hospital Healthcare Dataset — End-to-End SQL, Python & Power BI Project

> 🚧 **In progress.** The dataset and project structure are in place; analysis results will be
> added to each section as they are completed.

## 📌 Overview

This project is a business intelligence case study on the operations of **CareWell Hospitals**,
a chain of 8 hospitals across 6 Indian cities. It covers the full data pipeline — from loading
raw hospital exports into a SQL database and cleaning them, through exploratory analysis and
modeling in Python, to an executive-facing Power BI dashboard with operational recommendations.

The raw exports contain **12 planted data-quality problems** (inconsistent spellings, duplicate
records, mixed date formats, swapped times, missing and negative amounts, orphan records) that
must be found and fixed before any analysis — just like real hospital data.

---

## 🗂️ Project Structure

```
├── Dataset/
│   ├── hospitals.csv                # 8 hospitals: city, state, beds, OPD rooms
│   ├── departments.csv              # 8 clinical departments
│   ├── doctors.xlsx                 # 77 doctors: department, hospital, fee, employment type
│   ├── raw_patients.xlsx            # Patient registrations (raw, uncleaned)
│   ├── raw_admissions.xlsx          # In-patient admissions (raw)
│   ├── raw_invoices.csv             # OPD and IPD invoices (raw)
│   └── raw_insurance_claims.xlsx    # Insurance claims and settlements (raw)
│
├── SQL_EDA/                         # Profiling, cleaning, and exploratory SQL
├── Python_modeling/                 # Jupyter notebooks: analysis and modeling
├── Excel/                           # Excel cleaning and pivot-table work
├── Power_BI/                        # Power BI dashboard (.pbix)
└── Presentable/                     # Dashboard screenshots and final PDF report
```

---

## 📊 Dataset

| Field | Detail |
|---|---|
| Source | CareWell Hospitals training dataset (Data Analyst program) |
| Hospitals | 8 (Mumbai, Bengaluru ×2, New Delhi, Gurugram, Hyderabad, Pune, Jaipur) |
| Departments | 8 |
| Doctors | 77 |
| Period | January 2024 – December 2025 (admissions) |
| Tables | 3 master tables + 5 raw operational exports |

### Tables

| Table | Rows | Key columns |
|---|---|---|
| `hospitals` | 8 | `hospital_id`, `hospital_name`, `city`, `state`, `bed_count`, `opd_rooms` |
| `departments` | 8 | `department_id`, `department_name` |
| `doctors` | 77 | `doctor_id`, `department_id`, `hospital_id`, `consultation_fee`, `employment_type` |
| `raw_patients` | 40,600 | `patient_id`, `gender`, `date_of_birth`, `city`, `phone`, `insurance_provider` |
| `raw_appointments` | 115,267 | `appointment_id`, `status`, `booking_channel`, `check_in_time`, `consult_start_time`, `consult_end_time` — _to be added_ |
| `raw_admissions` | 33,062 | `admission_id`, `admit_datetime`, `discharge_datetime`, `admission_type`, `diagnosis`, `bed_type` |
| `raw_invoices` | 132,647 | `invoice_id`, `visit_type`, charges, `discount`, `total_amount`, `payment_mode`, `payment_status` |
| `raw_insurance_claims` | 24,905 | `claim_id`, `insurer`, `claim_amount`, `approved_amount`, `claim_status`, `rejection_reason` |

**Departments:** General Medicine, Pediatrics, Orthopedics, Cardiology, Dermatology,
Obstetrics & Gynecology, ENT, Dental.

---

## 🧹 Data Quality Checks

| # | Check | Table |
|---|---|---|
| P1 | Distinct appointment status spellings and counts | appointments |
| P2 | Duplicate `appointment_id` rows | appointments |
| P3 | Dates in `YYYY-MM-DD` vs `DD/MM/YYYY` format | appointments |
| P4 | `consult_end_time` earlier than `consult_start_time` (swapped times) | appointments |
| P5 | Inconsistent `gender` and `city` values (e.g. `F` / `female`, `BENGALURU` / `Bengaluru`) | patients |
| P6 | Patients registered twice (same phone + full name) | patients |
| P7 | Invoices with missing totals, negative discounts, or orphan appointment links | invoices |

### Results (checked against the program's Checkpoint 2)

| Check | Expected | Found in raw data | Status |
|---|---|---|---|
| P1 Status spellings | 13 | — | ⏳ needs `raw_appointments` |
| P2 Duplicate appointment rows | 240 | — | ⏳ needs `raw_appointments` |
| P3 Dates in `DD/MM/YYYY` | 4,152 | — | ⏳ needs `raw_appointments` |
| P4 Swapped consult times | 60 | — | ⏳ needs `raw_appointments` |
| P5 Gender / city spellings | — | 6 gender spellings for 2 values; 19 city spellings for 11 cities | ✅ found |
| P6 Duplicate patient registrations | 600 | 600 | ✅ match |
| P7 Missing totals / negative discounts / orphans | 420 / 35 / 45 | 420 / 35 / — | ✅ 2 of 3 match; orphans need `raw_appointments` |
| Average wait, completed visits | 19.0 min | — | ⏳ needs `raw_appointments` |

> **P6 key:** matching on phone + date of birth finds only 592, because 438 patients have no
> date of birth; phone alone finds 602, because 2 phone numbers are shared by different people.
> Phone + full name (or full name + date of birth) gives exactly 600.

**Expected clean tables**

| Clean table | Expected rows | Raw rows | Status |
|---|---|---|---|
| `patients` | 40,000 | 40,600 | ✅ 40,600 − 600 duplicates |
| `appointments` | 115,027 (Completed 99,684 · No-Show 9,568 · Cancelled 5,775) | 115,267 | ⏳ file to be added; 115,267 − 240 duplicates = 115,027 |
| `admissions` | 33,062 | 33,062 | ✅ no rows removed |
| `invoices` | 132,602 | 132,647 | ✅ consistent: 132,647 − 45 orphans; 99,684 OPD invoices = Completed visits |
| `insurance_claims` | 24,894 | 24,905 | ⏳ 11 claims expected to drop with the orphan invoices (to confirm) |

---

## 🔍 Key Findings

_TBD — headline numbers on wait times, no-show rates, bed occupancy, length of stay, revenue by
hospital/department, and insurance claim rejection rates._

---

## 🛠️ SQL Pipeline

_TBD — the `SQL_EDA/` scripts will cover:_
- Loading the 8 tables into a `carewell` database (raw tables as text)
- Profiling checks P1–P7 above
- Building clean tables: `patients`, `appointments`, `admissions`, `invoices`, `insurance_claims`
- Exploratory KPIs with joins, CTEs, and window functions

---

## 🤖 Python Analysis

_TBD_

---

## 📈 Recommendations

_TBD_

---

## ⚙️ Setup & Usage

### Prerequisites
```
SQL Server 2022 + SSMS (or MySQL 8.0+)
Python 3.10+ with Jupyter Notebook
Power BI Desktop
```

### Python dependencies
```bash
pip install pandas numpy openpyxl matplotlib seaborn scikit-learn
```

### Load the data
Import each file in `Dataset/` as a table in a database called `carewell`. Import the `raw_`
tables with every column as text so the planted problems are preserved for cleaning.

---

## 📁 Data Sources

- **CareWell Hospitals dataset** — synthetic training data provided as part of a Data Analyst
  program. All patients, doctors, and records are fictional.

---

## 👤 Author

**Philip John**
Data Analyst — Portfolio Project

---

*All data is synthetic. No real patient information is included.*
