# 🏥 CareWell Hospitals – Operation Analytics

### End-to-End Healthcare Operations Analysis with SQL, Python, Excel & Power BI

> 🚧 **Work in progress.** Sections marked _TBD_ will be filled in as the analysis is completed.

---

## 📌 Overview

This project analyses the day-to-day operations of **CareWell Hospitals** to find where
patient flow, staffing, and resource use can be improved. It covers the full data pipeline:
raw data ingestion and cleaning in **SQL**, exploratory and predictive analysis in **Python**,
quick-look reporting in **Excel**, and interactive dashboards in **Power BI** / **Tableau**.

## 🎯 Business Questions

1. How long do patients wait, and where are the bottlenecks?
2. How are beds, wards, and doctors being used across departments?
3. Which departments drive the most admissions, readmissions, and revenue?
4. Can we forecast patient volume to plan staffing ahead of demand?

## 🗂️ Dataset

| Item | Details |
|---|---|
| Source | _TBD_ |
| Records | _TBD_ |
| Key tables | Patients, Doctors, Departments, Admissions, Appointments, Billing |
| Time period | _TBD_ |

## 🛠️ Tools & Skills

| Tool | Used for |
|---|---|
| **SQL** (MySQL) | Data cleaning, joins, aggregations, window functions, EDA |
| **Python** (pandas, matplotlib, scikit-learn) | Deeper analysis and forecasting |
| **Excel** | Pivot tables, quick KPIs |
| **Power BI / Tableau** | Interactive operations dashboard |

## 📁 Project Structure

```
CareWell_Hospitals_Operation_Analytics/
├── Data/
│   ├── raw/            # Original data (unchanged)
│   └── cleaned/        # Cleaned data ready for analysis
├── SQL_EDA/            # SQL scripts: cleaning + exploratory analysis
├── Python_Modeling/    # Jupyter notebooks: analysis & forecasting
├── Excel/              # Pivot tables and KPI workbook
├── Power_BI/           # Power BI dashboard (.pbix)
├── Tableau/            # Tableau workbook (.twbx)
├── Presentation/       # Final slide deck
├── Images/             # Dashboard screenshots and charts used in this README
└── README.md
```

## 🔄 Workflow

1. **Data ingestion** – load raw files into MySQL.
2. **Cleaning** – fix data types, duplicates, missing values, and inconsistent labels (`SQL_EDA/`).
3. **Exploratory analysis** – KPIs by department, doctor, and time period (`SQL_EDA/`, `Python_Modeling/`).
4. **Modeling** – forecast patient volume and flag readmission risk (`Python_Modeling/`).
5. **Dashboard** – build an operations dashboard for hospital management (`Power_BI/`, `Tableau/`).
6. **Recommendations** – summarise findings and actions (`Presentation/`).

## 📊 Key KPIs

- Average patient wait time
- Average length of stay (ALOS)
- Bed occupancy rate
- Readmission rate (30-day)
- Patients per doctor
- Revenue by department

## 💡 Key Insights

_TBD – add 3–5 headline findings with numbers once the analysis is done._

## 📈 Dashboard Preview

_TBD – add a screenshot to `Images/` and link it here:_
`![Dashboard](Images/dashboard.png)`

## ✅ Recommendations

_TBD_

## 🚀 How to Use

1. Clone the repo:
   ```bash
   git clone https://github.com/philipjohnkp-stack/CareWell_Hospitals_Operation_Analytics.git
   ```
2. Run the SQL scripts in `SQL_EDA/` in order.
3. Open the notebooks in `Python_Modeling/`.
4. Open the dashboard file in `Power_BI/` or `Tableau/`.

## 👤 Author

**Philip John**
_Data Analyst_ · [GitHub](https://github.com/philipjohnkp-stack)
