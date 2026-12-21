# CareWell – Power BI Report Build Guide (`CareWell_Board_Review.pbix`)

Source: `Power_BI/CareWell_PowerBI_Data.xlsx`, built by `Power_BI/build_powerbi_data.py` from the same cleaning rules as
`SQL_EDA/carewell_pipeline.sql` (Parts 2 and 4). Rebuild it first:

```bash
.venv/bin/python -I Power_BI/build_powerbi_data.py
```

> **Appointments file incomplete.** `Dataset/raw_appointments.xlsx` has 90,610 of 115,267 rows and almost no No-Show
> or Cancelled rows. Until it is replaced, `Fact_OPD` also carries **9,073 billed visits rebuilt from their invoices**
> (`source = "invoice only"`: status Completed, dated by invoice, no doctor / department / channel / wait). Revenue and
> OPD visits are then complete; **No-Show Rate is not meaningful** and waits use 91% of completed visits. Replace the
> file and rerun the script: the invoice-only rows disappear and every check should print `OK`.

Build it in **Power BI Desktop** (Windows). On a Mac, use a Windows PC/VM, or upload the workbook to
**app.powerbi.com → My workspace → New → Upload a file**, then **Open data model** to add relationships and measures.

---

## 1. Load the data

**Get data → Excel workbook →** tick the 7 **tables** (not the sheets): `Fact_OPD`, `Fact_IPD`, `Fact_Claims`,
`Hospital`, `Department`, `Doctor`, `Patient` → **Transform Data**. Check these types, then **Close & Apply**:

| Table | Column | Type |
|---|---|---|
| Fact_OPD | appointment_date | Date |
| Fact_OPD | wait_minutes, consult_minutes, revenue | Decimal number |
| Fact_IPD | admit_date, discharge_date | Date |
| Fact_IPD | los_days, readmitted_30d | Whole number (blanks stay blank) |
| Fact_Claims | submitted_date, settled_date | Date |
| Fact_Claims | claim_amount, approved_amount | Decimal number |

## 2. Date table and model

**Modeling → New table:**

```DAX
Date =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2024, 1, 1 ), DATE ( 2025, 12, 31 ) ),
    "Year", YEAR ( [Date] ),
    "Month No", MONTH ( [Date] ),
    "Month", FORMAT ( [Date], "MMM" ),
    "Year Month", FORMAT ( [Date], "YYYY-MM" ),
    "Weekday", FORMAT ( [Date], "ddd" ),
    "Weekday No", WEEKDAY ( [Date], 2 )
)
```

**Table tools → Mark as date table** (`Date[Date]`); sort `Month` by `Month No` and `Weekday` by `Weekday No`.
Time intelligence (SAMEPERIODLASTYEAR, TOTALYTD) needs a marked, gap-free date table to shift whole periods.

Relationships — all one-to-many, single direction, dimension → fact. Delete any auto-detected extras.

| From (one side) | To (many side) |
|---|---|
| Date[Date] | Fact_OPD[appointment_date], Fact_IPD[admit_date], Fact_Claims[submitted_date] |
| Hospital[hospital_id] | Fact_OPD, Fact_IPD, Fact_Claims [hospital_id] |
| Department[department_id] | Fact_OPD, Fact_IPD [department_id] |
| Doctor[doctor_id] | Fact_OPD, Fact_IPD [doctor_id] |
| Patient[patient_id] | Fact_OPD, Fact_IPD [patient_id] |

Hide every ID column on the fact tables (right-click → **Hide in report view**).

## 3. The 20 measures

**Home → Enter data → name `_Measures` → Load**, then add (DIVIDE everywhere, never `/`):

```DAX
// ---------- OPD
OPD Visits = CALCULATE ( COUNTROWS ( Fact_OPD ), Fact_OPD[status] = "Completed" )
Booked Appointments = CALCULATE ( COUNTROWS ( Fact_OPD ), Fact_OPD[source] = "appointment file" )
No-Show Rate = DIVIDE ( SUM ( Fact_OPD[is_no_show] ), [Booked Appointments] )
Avg Wait (min) = CALCULATE ( AVERAGE ( Fact_OPD[wait_minutes] ), Fact_OPD[status] = "Completed" )

// ---------- Revenue
OPD Revenue = SUM ( Fact_OPD[revenue] )
IPD Revenue = SUM ( Fact_IPD[revenue] )
Total Revenue = [OPD Revenue] + [IPD Revenue]
Total Revenue LY = CALCULATE ( [Total Revenue], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
Revenue YoY % = DIVIDE ( [Total Revenue] - [Total Revenue LY], [Total Revenue LY] )
Revenue YTD = TOTALYTD ( [Total Revenue], 'Date'[Date] )
Revenue Share % = DIVIDE ( [Total Revenue], CALCULATE ( [Total Revenue], ALL ( Hospital ) ) )

// ---------- IPD
Admissions = COUNTROWS ( Fact_IPD )
ALOS (days) = CALCULATE ( AVERAGE ( Fact_IPD[los_days] ), Fact_IPD[admission_type] <> "Day Care" )
Readmission Rate = DIVIDE ( SUM ( Fact_IPD[readmitted_30d] ), COUNT ( Fact_IPD[readmitted_30d] ) )
Revenue per Admission = DIVIDE ( [IPD Revenue], [Admissions] )

// ---------- Insurance
Decided Claims = CALCULATE ( COUNTROWS ( Fact_Claims ), Fact_Claims[claim_status] <> "Pending" )
Claim Approval Rate = DIVIDE ( CALCULATE ( COUNTROWS ( Fact_Claims ), Fact_Claims[claim_status] = "Approved" ), [Decided Claims] )
Claim Rejection Rate = DIVIDE ( CALCULATE ( COUNTROWS ( Fact_Claims ), Fact_Claims[claim_status] = "Rejected" ), [Decided Claims] )
Median Settlement Days = MEDIAN ( Fact_Claims[settlement_days] )

// ---------- Doctors
Doctor Revenue Rank =
    IF ( HASONEVALUE ( Doctor[doctor_name] ), RANKX ( ALL ( Doctor[doctor_name] ), [OPD Revenue], , DESC, DENSE ) )
```

Formats: rates and `%` as Percentage (1 dp); revenue as ₹ with thousands separators (cards in Crore: display units
Custom `#,0.00,,,," Cr"` or a `/1e7` variant); minutes and days with 1–2 dp.
`COUNT ( Fact_IPD[readmitted_30d] )` skips blanks, so patients still admitted are left out of the denominator.
A **measure** is evaluated at query time in the current filter context; a **calculated column** is computed once per
row at refresh and stored in the model.

## 4. Report pages (titles state the finding)

**Year** (single select, default 2025) and **Hospital** slicers along the top of every page — **View → Sync slicers**.

### Page 1 – "Revenue up 16% in 2025, led by Koramangala and Saket"
- 7 cards: Total Revenue, Revenue YoY %, OPD Visits, Admissions, No-Show Rate, ALOS (days), Readmission Rate
- Line chart: X = `Date[Year Month]`, Y = OPD Revenue and IPD Revenue. **Format → Edit interactions**: stop the Year slicer
  filtering it, so all 24 months show
- Clustered bar: Total Revenue by `Hospital[hospital_name]`, sorted descending, Revenue Share % in the tooltip

### Page 2 – "Koramangala's Saturday wait is double its weekdays"
- Matrix: rows `booking_channel`, columns `lead_time_bucket`, values No-Show Rate; background colour white → red
  *(shows ~0% until the full appointments file is loaded)*
- Heatmap matrix: rows `Hospital[hospital_name]`, columns `Date[Weekday]`, values Avg Wait (min), same formatting
- Column chart: OPD Visits by `slot_hour`
- Table: `Doctor[doctor_name]`, `Department[department_name]`, OPD Revenue, Avg Wait (min), Doctor Revenue Rank —
  Top N 10 by OPD Revenue
- Slicer: `Department[department_name]`

### Page 3 – "Cardiology readmits 16% and Care Health rejects 1 in 5 claims"
- Bar: ALOS (days) by department
- Bar: Readmission Rate by department, **Analytics → Constant line** at 10% (internal target)
- Stacked bar: Admissions by `bed_type` and `admission_type`
- Table: `insurer`, Decided Claims, Claim Approval Rate, Claim Rejection Rate, Median Settlement Days
- Bar: count of claims by `rejection_reason`, visual filter `claim_status = Rejected`

**Bonus:** Doctor Detail drill-through page (drill-through field `Doctor[doctor_name]`); RLS role *Koramangala Manager*
with `[hospital_name] = "CareWell Koramangala"` on Hospital (**Modeling → Manage roles**, test with **View as**).

## 5. Checkpoint 5 (Year = 2025, no hospital selected)

| Card | Expected | This data | |
|---|---|---|---|
| Total Revenue | ₹245.14 Cr (₹2,45,13,60,418) | ₹245.14 Cr | ✅ |
| Revenue YoY % | 16.2% | 16.2% | ✅ |
| OPD Visits | 55,098 | 55,092 | ⏳ 6 completed visits are neither in the current file nor billed |
| Admissions | 17,919 | 17,919 | ✅ |
| No-Show Rate | 8.3% | — | ⏳ needs full appointments file |
| ALOS (days) | 4.05 | 4.05 | ✅ |
| Readmission Rate | 10.7% | 10.7% | ✅ |

**Which date drives revenue:** the model dates IPD revenue by **admit date**, while an IPD invoice is dated at
discharge, so the model's 2025 total differs slightly from summing 2025 invoices (Q5). The board should use the
**invoice (discharge) date** for financial reporting, because that is when revenue is billed and recognised, and the
admit date for operational views of activity.

## 6. Put the live report in the board deck

**File → Publish → My workspace**, open the report in app.powerbi.com → **Share → Link** (or File → Embed report →
PowerPoint) → in PowerPoint **Insert → Add-ins → Power BI** → paste the link. In Slide Show the report stays
interactive (slicers, cross-filter, tooltips). Viewers need a Power BI licence with access to the report.
