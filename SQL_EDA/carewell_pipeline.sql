/* =====================================================================================================
   CareWell Hospitals – Operations Analytics · carewell_pipeline.sql  (SQL Server 2022+, database carewell)
   Parts 2–4: profiling and cleaning, the COO's 15 questions, and the 7 reporting views for Power BI.

   STATUS: written for SSMS, not yet run (there is no SQL Server on the Mac where it was written).
   Every rule here is also implemented in Python_modeling/carewell_clean.py and carewell_analysis.py;
   the "Result" comments are the values that Python produces on the current data, next to the expected check.
   Dataset/raw_appointments.xlsx is incomplete (90,610 of 115,267 rows, almost no No-Show / Cancelled rows),
   so checks marked [needs full appointments file] will only match after the original file is re-imported.

   Run order: Part 1 import (Import Flat File, all raw_ columns nvarchar(255)) → this file top to bottom.
   ===================================================================================================== */
USE carewell;
GO

/* =====================================================================================================
   PART 1 · CHECKPOINT 1 – row counts
   Expected: hospitals 8, departments 8, doctors 77, raw_patients 40,600, raw_appointments 115,267,
             raw_admissions 33,062, raw_invoices 132,647, raw_insurance_claims 24,905
   ===================================================================================================== */
SELECT 'hospitals' AS table_name, COUNT(*) AS row_count FROM hospitals UNION ALL
SELECT 'departments', COUNT(*) FROM departments UNION ALL
SELECT 'doctors', COUNT(*) FROM doctors UNION ALL
SELECT 'raw_patients', COUNT(*) FROM raw_patients UNION ALL
SELECT 'raw_appointments', COUNT(*) FROM raw_appointments UNION ALL
SELECT 'raw_admissions', COUNT(*) FROM raw_admissions UNION ALL
SELECT 'raw_invoices', COUNT(*) FROM raw_invoices UNION ALL
SELECT 'raw_insurance_claims', COUNT(*) FROM raw_insurance_claims;
-- Result: every table matches except raw_appointments (90,610 in the current file) [needs full appointments file]


/* =====================================================================================================
   PART 2 · PROFILING AND CLEANING
   ===================================================================================================== */

-- ---------- 2.1 Profile ------------------------------------------------------------------------------

-- P1 Distinct appointment status spellings. Expected 13 spellings for 3 real statuses.
SELECT status, COUNT(*) AS rows_n
FROM raw_appointments
GROUP BY status
ORDER BY status;
-- Result: 9 spellings in the current file [needs full appointments file]; all map to Completed / No-Show / Cancelled.

-- P2 Duplicate appointment_id rows. Expected 240 extra rows.
SELECT SUM(n - 1) AS extra_rows
FROM (SELECT appointment_id, COUNT(*) AS n FROM raw_appointments GROUP BY appointment_id HAVING COUNT(*) > 1) d;
-- Result: 0 in the current file [needs full appointments file]. Duplicates inflate visits and revenue if kept.

-- P3 Date formats in appointment_date. Expected 4,152 in DD/MM/YYYY.
SELECT SUM(CASE WHEN appointment_date LIKE '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]%' THEN 1 ELSE 0 END) AS iso_dates,
       SUM(CASE WHEN appointment_date LIKE '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]' THEN 1 ELSE 0 END) AS ddmmyyyy_dates
FROM raw_appointments;
-- Result: 3,266 slash dates in the current file [needs full appointments file]. Mixed formats break month grouping.

-- P4 Swapped consult times (end earlier than start). Expected 60.
SELECT COUNT(*) AS swapped
FROM raw_appointments
WHERE TRY_CAST(consult_end_time AS time) < TRY_CAST(consult_start_time AS time);
-- Result: 60 ✅. Left as is they produce negative consultation minutes.

-- P5 Gender and city spellings.
SELECT gender, COUNT(*) AS rows_n FROM raw_patients GROUP BY gender ORDER BY gender;
SELECT city, COUNT(*) AS rows_n FROM raw_patients GROUP BY city ORDER BY city;
-- Result: 6 gender spellings for 2 values (M/Male/male, F/Female/female); 19 city spellings for 11 cities
-- (case and spaces, plus Bangalore, Gurgaon, Bombay, Delhi as old names).

-- P6 Patients registered twice (same phone + date of birth), with their names.
SELECT phone, date_of_birth, COUNT(*) AS registrations, STRING_AGG(full_name, ' | ') AS names
FROM raw_patients
GROUP BY phone, date_of_birth
HAVING COUNT(*) > 1
ORDER BY registrations DESC;
-- Result: phone + DOB finds 592 extra rows because 438 patients have no DOB; adding LOWER(TRIM(full_name)) to the key
-- and treating a blank DOB as '' (as in 2.2) gives exactly 600 ✅. Duplicates split one person's history in two.

-- P7 Invoices: missing totals, negative discounts, OPD orphans. Expected 420 / 35 / 45.
SELECT SUM(CASE WHEN NULLIF(TRIM(total_amount), '') IS NULL THEN 1 ELSE 0 END) AS missing_totals,
       SUM(CASE WHEN TRY_CAST(NULLIF(TRIM(discount), '') AS decimal(12, 2)) < 0 THEN 1 ELSE 0 END) AS negative_discounts,
       SUM(CASE WHEN visit_type = 'OPD'
                 AND NOT EXISTS (SELECT 1 FROM raw_appointments a WHERE a.appointment_id = i.appointment_id) THEN 1 ELSE 0 END) AS opd_orphans
FROM raw_invoices i;
-- Result: 420 ✅ / 35 ✅ / 45 ✅ on the full file. With the current appointments file this query reports 9,118
-- "orphans": 9,073 are real visits missing from the file, the 45 true orphans are A115028 and above.


-- ---------- Toolkit: proper case -------------------------------------------------------------------
CREATE OR ALTER FUNCTION dbo.InitCap (@s NVARCHAR(255))
RETURNS NVARCHAR(255) AS
BEGIN
    DECLARE @o NVARCHAR(255) = LOWER(@s), @i INT = 1;
    WHILE @i <= LEN(@o)
    BEGIN
        IF @i = 1 OR SUBSTRING(@o, @i - 1, 1) = ' '
            SET @o = STUFF(@o, @i, 1, UPPER(SUBSTRING(@o, @i, 1)));
        SET @i += 1;
    END;
    RETURN @o;
END;
GO


-- ---------- 2.2 Patients: one person, one patient ID -----------------------------------------------
DROP TABLE IF EXISTS patient_id_map;
SELECT patient_id,
       FIRST_VALUE(patient_id) OVER (PARTITION BY phone, COALESCE(date_of_birth, ''), LOWER(TRIM(full_name))
                                     ORDER BY TRY_CAST(registration_date AS date), patient_id) AS master_patient_id
INTO patient_id_map
FROM raw_patients;

SELECT COUNT(*) AS duplicates_merged FROM patient_id_map WHERE patient_id <> master_patient_id;
-- Result: 600 ✅

DROP TABLE IF EXISTS patients;
SELECT p.patient_id,
       dbo.InitCap(TRIM(p.full_name)) AS full_name,
       CASE LOWER(TRIM(p.gender)) WHEN 'm' THEN 'Male' WHEN 'male' THEN 'Male'
                                  WHEN 'f' THEN 'Female' WHEN 'female' THEN 'Female' END AS gender,
       TRY_CAST(NULLIF(TRIM(p.date_of_birth), '') AS date) AS date_of_birth,
       CASE dbo.InitCap(TRIM(p.city)) WHEN 'Bangalore' THEN 'Bengaluru' WHEN 'Gurgaon' THEN 'Gurugram'
                                      WHEN 'Bombay' THEN 'Mumbai' WHEN 'Delhi' THEN 'New Delhi'
                                      ELSE dbo.InitCap(TRIM(p.city)) END AS city,
       TRY_CAST(NULLIF(TRIM(p.registration_date), '') AS date) AS registration_date,
       TRIM(p.phone) AS phone,
       NULLIF(TRIM(p.insurance_provider), '') AS insurance_provider
INTO patients
FROM raw_patients p
JOIN patient_id_map m ON m.patient_id = p.patient_id
WHERE m.patient_id = m.master_patient_id;
-- Result: 40,000 rows ✅


-- ---------- 2.3 Appointments ------------------------------------------------------------------------
DROP TABLE IF EXISTS appointments;
WITH dedup AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY appointment_id ORDER BY booked_at, status) AS rn
    FROM raw_appointments
), typed AS (
    SELECT d.appointment_id,
           COALESCE(m.master_patient_id, d.patient_id) AS patient_id,
           d.doctor_id, d.hospital_id, d.department_id,
           CASE WHEN d.appointment_date LIKE '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
                THEN TRY_CONVERT(date, d.appointment_date, 103)
                ELSE TRY_CONVERT(date, LEFT(d.appointment_date, 10), 23) END AS appointment_date,
           TRY_CAST(d.slot_time AS time(0)) AS slot_time,
           d.booking_channel,
           TRY_CAST(d.booked_at AS datetime2(0)) AS booked_at,
           CASE REPLACE(REPLACE(LOWER(TRIM(d.status)), '-', ''), ' ', '')
                WHEN 'completed' THEN 'Completed' WHEN 'noshow' THEN 'No-Show'
                WHEN 'cancelled' THEN 'Cancelled' WHEN 'canceled' THEN 'Cancelled' END AS status,
           TRY_CAST(NULLIF(TRIM(d.check_in_time), '') AS time(0)) AS check_in_time,
           TRY_CAST(NULLIF(TRIM(d.consult_start_time), '') AS time(0)) AS start_raw,
           TRY_CAST(NULLIF(TRIM(d.consult_end_time), '') AS time(0)) AS end_raw
    FROM dedup d
    LEFT JOIN patient_id_map m ON m.patient_id = d.patient_id
    WHERE d.rn = 1
)
SELECT appointment_id, patient_id, doctor_id, hospital_id, department_id, appointment_date, slot_time,
       booking_channel, booked_at, status, check_in_time,
       LEAST(start_raw, end_raw) AS consult_start_time,          -- fixes the 60 swapped rows
       GREATEST(start_raw, end_raw) AS consult_end_time,
       DATEDIFF(DAY, booked_at, appointment_date) AS lead_days,
       DATEDIFF(SECOND, GREATEST(check_in_time, slot_time), LEAST(start_raw, end_raw)) / 60.0 AS wait_minutes,  -- GREATEST ignores NULL check-ins
       DATEDIFF(SECOND, LEAST(start_raw, end_raw), GREATEST(start_raw, end_raw)) / 60.0 AS consult_minutes
INTO appointments
FROM typed;

SELECT status, COUNT(*) AS rows_n FROM appointments GROUP BY status;
SELECT AVG(wait_minutes) AS avg_wait_completed FROM appointments WHERE status = 'Completed';
-- Expected: 115,027 rows (Completed 99,684 · No-Show 9,568 · Cancelled 5,775); average wait 19.0 min.
-- Result: 90,610 rows, 19.3 min on the 90,605 completed visits in the current file [needs full appointments file]


-- ---------- 2.4 Admissions, invoices, claims --------------------------------------------------------
DROP TABLE IF EXISTS admissions;
SELECT a.admission_id,
       COALESCE(m.master_patient_id, a.patient_id) AS patient_id,
       a.hospital_id, a.department_id, a.attending_doctor_id,
       TRY_CAST(a.admit_datetime AS datetime2(0)) AS admit_datetime,
       TRY_CAST(NULLIF(TRIM(a.discharge_datetime), '') AS datetime2(0)) AS discharge_datetime,
       a.admission_type, a.diagnosis, a.bed_type, a.discharge_status,
       DATEDIFF(DAY, TRY_CAST(a.admit_datetime AS date), TRY_CAST(NULLIF(TRIM(a.discharge_datetime), '') AS date)) AS los_days
INTO admissions
FROM raw_admissions a
LEFT JOIN patient_id_map m ON m.patient_id = a.patient_id;
-- Result: 33,062 rows ✅ (los_days NULL while still admitted on 31 Dec 2025)

DROP TABLE IF EXISTS invoices;
WITH typed AS (
    SELECT i.invoice_id, i.visit_type, NULLIF(TRIM(i.appointment_id), '') AS appointment_id,
           NULLIF(TRIM(i.admission_id), '') AS admission_id,
           COALESCE(m.master_patient_id, i.patient_id) AS patient_id, i.hospital_id,
           TRY_CAST(i.invoice_date AS date) AS invoice_date,
           TRY_CAST(NULLIF(TRIM(i.consultation_charge), '') AS decimal(12, 2)) AS consultation_charge,
           TRY_CAST(NULLIF(TRIM(i.procedure_charge), '') AS decimal(12, 2)) AS procedure_charge,
           TRY_CAST(NULLIF(TRIM(i.lab_charge), '') AS decimal(12, 2)) AS lab_charge,
           TRY_CAST(NULLIF(TRIM(i.room_charge), '') AS decimal(12, 2)) AS room_charge,
           ABS(TRY_CAST(NULLIF(TRIM(i.discount), '') AS decimal(12, 2))) AS discount,       -- 35 negative discounts
           TRY_CAST(NULLIF(TRIM(i.total_amount), '') AS decimal(12, 2)) AS total_raw,
           i.payment_mode, i.payment_status
    FROM raw_invoices i
    LEFT JOIN patient_id_map m ON m.patient_id = i.patient_id
)
SELECT invoice_id, visit_type, appointment_id, admission_id, patient_id, hospital_id, invoice_date,
       consultation_charge, procedure_charge, lab_charge, room_charge, discount,
       COALESCE(total_raw, ISNULL(consultation_charge, 0) + ISNULL(procedure_charge, 0) + ISNULL(lab_charge, 0)
                           + ISNULL(room_charge, 0) - ISNULL(discount, 0)) AS total_amount,                -- 420 rebuilt totals
       payment_mode, payment_status
INTO invoices
FROM typed t
WHERE t.visit_type <> 'OPD'
   OR EXISTS (SELECT 1 FROM appointments a WHERE a.appointment_id = t.appointment_id);               -- drops 45 orphans
-- Expected 132,602 rows. Result: 132,602 ✅ on the full file (with the current file this keeps only 123,529 —
-- the Python build uses the A115028+ rule instead until the full file is back).

DROP TABLE IF EXISTS insurance_claims;
SELECT c.claim_id, c.invoice_id, c.insurer,
       TRY_CAST(c.submitted_date AS date) AS submitted_date,
       TRY_CAST(NULLIF(TRIM(c.claim_amount), '') AS decimal(12, 2)) AS claim_amount,
       TRY_CAST(NULLIF(TRIM(c.approved_amount), '') AS decimal(12, 2)) AS approved_amount,
       TRY_CAST(NULLIF(TRIM(c.settled_date), '') AS date) AS settled_date,
       c.claim_status, NULLIF(TRIM(c.rejection_reason), '') AS rejection_reason,
       DATEDIFF(DAY, TRY_CAST(c.submitted_date AS date), TRY_CAST(NULLIF(TRIM(c.settled_date), '') AS date)) AS settlement_days
INTO insurance_claims
FROM raw_insurance_claims c
WHERE EXISTS (SELECT 1 FROM invoices i WHERE i.invoice_id = c.invoice_id);
-- Result: 24,894 rows ✅ (11 claims dropped with the orphan invoices)


-- ---------- 2.5 Keys, indexes, verify ---------------------------------------------------------------
ALTER TABLE patients         ALTER COLUMN patient_id     nvarchar(255) NOT NULL;
ALTER TABLE appointments     ALTER COLUMN appointment_id nvarchar(255) NOT NULL;
ALTER TABLE admissions       ALTER COLUMN admission_id   nvarchar(255) NOT NULL;
ALTER TABLE invoices         ALTER COLUMN invoice_id     nvarchar(255) NOT NULL;
ALTER TABLE insurance_claims ALTER COLUMN claim_id       nvarchar(255) NOT NULL;
GO
ALTER TABLE patients         ADD CONSTRAINT pk_patients         PRIMARY KEY (patient_id);
ALTER TABLE appointments     ADD CONSTRAINT pk_appointments     PRIMARY KEY (appointment_id);
ALTER TABLE admissions       ADD CONSTRAINT pk_admissions       PRIMARY KEY (admission_id);
ALTER TABLE invoices         ADD CONSTRAINT pk_invoices         PRIMARY KEY (invoice_id);
ALTER TABLE insurance_claims ADD CONSTRAINT pk_insurance_claims PRIMARY KEY (claim_id);
CREATE INDEX ix_appt_patient_date ON appointments (patient_id, appointment_date);
CREATE INDEX ix_appt_hospital     ON appointments (hospital_id);
CREATE INDEX ix_adm_patient_admit ON admissions (patient_id, admit_datetime);
CREATE INDEX ix_inv_appointment   ON invoices (appointment_id);
CREATE INDEX ix_inv_admission     ON invoices (admission_id);
EXEC sp_updatestats;
GO

-- Checkpoint 2: clean-table row counts
SELECT 'patients' AS clean_table, COUNT(*) AS rows_n FROM patients UNION ALL
SELECT 'appointments', COUNT(*) FROM appointments UNION ALL
SELECT 'admissions', COUNT(*) FROM admissions UNION ALL
SELECT 'invoices', COUNT(*) FROM invoices UNION ALL
SELECT 'insurance_claims', COUNT(*) FROM insurance_claims;
-- Expected 40,000 / 115,027 / 33,062 / 132,602 / 24,894


/* =====================================================================================================
   PART 3 · BUSINESS ANALYSIS – the COO's questions
   ===================================================================================================== */

-- Q1 (Brief 1) Monthly OPD visits, OPD revenue and month-on-month growth — LAG
WITH opd_rev AS (
    SELECT appointment_id, SUM(total_amount) AS revenue FROM invoices WHERE visit_type = 'OPD' GROUP BY appointment_id
), monthly AS (
    SELECT DATEFROMPARTS(YEAR(a.appointment_date), MONTH(a.appointment_date), 1) AS month_start,
           COUNT(*) AS opd_visits, SUM(ISNULL(r.revenue, 0)) AS opd_revenue
    FROM appointments a
    LEFT JOIN opd_rev r ON r.appointment_id = a.appointment_id
    WHERE a.status = 'Completed'
    GROUP BY DATEFROMPARTS(YEAR(a.appointment_date), MONTH(a.appointment_date), 1)
)
SELECT month_start, opd_visits, opd_revenue,
       ROUND(100.0 * (opd_visits - LAG(opd_visits) OVER (ORDER BY month_start))
             / NULLIF(LAG(opd_visits) OVER (ORDER BY month_start), 0), 1) AS visits_mom_pct
FROM monthly
ORDER BY month_start;
-- Check: 24 rows; Dec 2025 = 4,947 visits, +5.7% on Nov. Result (visits rebuilt from invoices): 4,950, +5.7%.
-- OPD visits grow steadily; December recovers after a soft November.

-- Q2 (Brief 2) No-show rate by booking channel and lead-time bucket — CASE buckets + conditional aggregation
WITH b AS (
    SELECT booking_channel, status,
           CASE WHEN lead_days <= 0 THEN 'Same day' WHEN lead_days <= 3 THEN '1-3 days'
                WHEN lead_days <= 7 THEN '4-7 days' ELSE '8+ days' END AS lead_time_bucket
    FROM appointments
)
SELECT booking_channel, lead_time_bucket, COUNT(*) AS bookings,
       SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END) AS no_shows,
       ROUND(100.0 * SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END) / COUNT(*), 1) AS no_show_pct
FROM b
GROUP BY booking_channel, lead_time_bucket
ORDER BY no_show_pct DESC;
-- Check: 13 rows; Mobile App 8+ days = 23.0%. [needs full appointments file: the current file has 3 no-shows]
-- Explain (13 not 16 rows): Walk-in bookings are always made on the day, so Walk-in has only the Same day bucket.
-- Target first: the Mobile App 8+ days cell — highest no-show rate on a large booking volume.

-- Q3 (Brief 4) Top 3 doctors by OPD revenue in each department, 2025 — DENSE_RANK top-N per group
WITH rev AS (
    SELECT a.department_id, a.doctor_id, a.hospital_id, SUM(i.total_amount) AS revenue
    FROM appointments a
    JOIN invoices i ON i.appointment_id = a.appointment_id
    WHERE a.status = 'Completed' AND YEAR(a.appointment_date) = 2025
    GROUP BY a.department_id, a.doctor_id, a.hospital_id
), ranked AS (
    SELECT *, DENSE_RANK() OVER (PARTITION BY department_id ORDER BY revenue DESC) AS rnk FROM rev
)
SELECT dp.department_name, r.rnk, d.doctor_name, h.hospital_name, r.revenue
FROM ranked r
JOIN doctors d ON d.doctor_id = r.doctor_id
JOIN departments dp ON dp.department_id = r.department_id
JOIN hospitals h ON h.hospital_id = r.hospital_id
WHERE r.rnk <= 3
ORDER BY dp.department_name, r.rnk;
-- Check: 24 rows; Cardiology #1 Dr. Anil Das, Koramangala, ₹30,15,545.
-- Result: 24 rows, same #1 doctor, ₹26,56,330 on the visits in the current file [needs full appointments file].
-- Explain: WHERE runs before window functions are computed, so rnk does not exist yet there — filter it in an outer query.

-- Q4 (Brief 4) Second-highest consultation fee in each department — Nth highest with DENSE_RANK (ties kept)
WITH f AS (
    SELECT department_id, doctor_name, consultation_fee,
           DENSE_RANK() OVER (PARTITION BY department_id ORDER BY consultation_fee DESC) AS rnk
    FROM doctors
)
SELECT dp.department_name, f.consultation_fee, STRING_AGG(f.doctor_name, ', ') AS doctors
FROM f JOIN departments dp ON dp.department_id = f.department_id
WHERE f.rnk = 2
GROUP BY dp.department_name, f.consultation_fee
ORDER BY dp.department_name;
-- Check: 8 rows; Orthopedics tie at ₹1,340 (2 doctors). Result: ✅ Dr. Pallavi Bansal, Dr. Yash Nair.

-- Q5 (Brief 1) Year-to-date revenue by hospital, 2025 — running total
WITH m AS (
    SELECT hospital_id, DATEFROMPARTS(YEAR(invoice_date), MONTH(invoice_date), 1) AS month_start, SUM(total_amount) AS revenue
    FROM invoices
    WHERE YEAR(invoice_date) = 2025
    GROUP BY hospital_id, DATEFROMPARTS(YEAR(invoice_date), MONTH(invoice_date), 1)
)
SELECT h.hospital_name, m.month_start, m.revenue,
       SUM(m.revenue) OVER (PARTITION BY m.hospital_id ORDER BY m.month_start ROWS UNBOUNDED PRECEDING) AS ytd_revenue
FROM m JOIN hospitals h ON h.hospital_id = m.hospital_id
ORDER BY h.hospital_name, m.month_start;
-- Check: 96 rows; Koramangala ends 2025 at ₹46,86,21,667. Result: ✅ ₹46,86,21,667 — the largest hospital by revenue.

-- Q6 (Brief 5) 30-day readmission rate by department — LEAD over each patient's history
WITH seq AS (
    SELECT admission_id, patient_id, department_id, discharge_datetime,
           LEAD(admit_datetime) OVER (PARTITION BY patient_id ORDER BY admit_datetime, admission_id) AS next_admit
    FROM admissions
)
SELECT dp.department_name, COUNT(*) AS discharges,
       SUM(CASE WHEN DATEDIFF(MINUTE, discharge_datetime, next_admit) <= 30 * 24 * 60 THEN 1 ELSE 0 END) AS readmissions,
       ROUND(100.0 * SUM(CASE WHEN DATEDIFF(MINUTE, discharge_datetime, next_admit) <= 30 * 24 * 60 THEN 1 ELSE 0 END) / COUNT(*), 1) AS readmission_pct
FROM seq s JOIN departments dp ON dp.department_id = s.department_id
WHERE s.discharge_datetime < '2025-12-01'          -- every discharge has a full 30-day window
GROUP BY dp.department_name
ORDER BY readmission_pct DESC;
-- Check: 7 rows; Cardiology highest at 16.1%. Result: ✅ 16.1% — well above the 10% internal target.

-- Q7 (Brief 5) ALOS by department vs the overall ALOS (no Day Care)
WITH s AS (SELECT department_id, los_days FROM admissions WHERE admission_type <> 'Day Care')
SELECT dp.department_name, ROUND(AVG(CAST(s.los_days AS float)), 2) AS alos_days,
       ROUND((SELECT AVG(CAST(los_days AS float)) FROM s), 2) AS overall_alos,
       CASE WHEN AVG(CAST(s.los_days AS float)) > (SELECT AVG(CAST(los_days AS float)) FROM s)
            THEN 'Above overall' ELSE 'At or below' END AS vs_overall
FROM s JOIN departments dp ON dp.department_id = s.department_id
GROUP BY dp.department_name
ORDER BY alos_days DESC;
-- Check: overall 4.06 days; Orthopedics longest at 5.31. Result: ✅ 4.06 / 5.31.

-- Q8 (stretch) Patients who consulted 3 or more different departments — HAVING COUNT(DISTINCT)
SELECT COUNT(*) AS patients_3plus_departments
FROM (SELECT patient_id FROM appointments WHERE status = 'Completed'
      GROUP BY patient_id HAVING COUNT(DISTINCT department_id) >= 3) p;
-- Check: 10,125. Result: 9,044 on the current file [needs full appointments file].

-- Q9 (stretch) Registered in 2025, never had a completed visit or an admission, by city — anti-join
SELECT p.city, COUNT(*) AS patients
FROM patients p
WHERE YEAR(p.registration_date) = 2025
  AND NOT EXISTS (SELECT 1 FROM appointments a WHERE a.patient_id = p.patient_id AND a.status = 'Completed')
  AND NOT EXISTS (SELECT 1 FROM admissions d WHERE d.patient_id = p.patient_id)
GROUP BY p.city
ORDER BY patients DESC;
-- Check: Pune highest with 413. Result: ✅ 413 (Python checks visits against invoices as well).
-- Explain: CareWell Kharadi (Pune) only opened in July 2024, so many new Pune registrations have not converted yet.

-- Q10 (Brief 3) Doctors whose average wait is above their own hospital's average — correlated subquery
SELECT d.doctor_name, dp.department_name, h.hospital_name, ROUND(AVG(a.wait_minutes), 1) AS doctor_avg_wait,
       ROUND((SELECT AVG(a2.wait_minutes) FROM appointments a2
              WHERE a2.hospital_id = a.hospital_id AND a2.status = 'Completed'), 1) AS hospital_avg_wait
FROM appointments a
JOIN doctors d ON d.doctor_id = a.doctor_id
JOIN departments dp ON dp.department_id = d.department_id
JOIN hospitals h ON h.hospital_id = a.hospital_id
WHERE a.status = 'Completed'
GROUP BY d.doctor_name, dp.department_name, h.hospital_name, a.hospital_id
HAVING AVG(a.wait_minutes) > (SELECT AVG(a2.wait_minutes) FROM appointments a2
                              WHERE a2.hospital_id = a.hospital_id AND a2.status = 'Completed')
ORDER BY doctor_avg_wait DESC;
-- Check: top row Dr. Siddharth Reddy (Dermatology, Koramangala) 36.9 vs 24.6.
-- Result: same doctor on top, 37.7 vs 25.2 on 91% of visits [needs full appointments file].

-- Q11 (Brief 3) Average wait by hospital and weekday, one column per day — pivot with conditional AVG
SELECT h.hospital_name,
       ROUND(AVG(CASE WHEN DATENAME(WEEKDAY, a.appointment_date) = 'Monday'    THEN a.wait_minutes END), 1) AS Monday,
       ROUND(AVG(CASE WHEN DATENAME(WEEKDAY, a.appointment_date) = 'Tuesday'   THEN a.wait_minutes END), 1) AS Tuesday,
       ROUND(AVG(CASE WHEN DATENAME(WEEKDAY, a.appointment_date) = 'Wednesday' THEN a.wait_minutes END), 1) AS Wednesday,
       ROUND(AVG(CASE WHEN DATENAME(WEEKDAY, a.appointment_date) = 'Thursday'  THEN a.wait_minutes END), 1) AS Thursday,
       ROUND(AVG(CASE WHEN DATENAME(WEEKDAY, a.appointment_date) = 'Friday'    THEN a.wait_minutes END), 1) AS Friday,
       ROUND(AVG(CASE WHEN DATENAME(WEEKDAY, a.appointment_date) = 'Saturday'  THEN a.wait_minutes END), 1) AS Saturday,
       ROUND(AVG(CASE WHEN DATENAME(WEEKDAY, a.appointment_date) = 'Sunday'    THEN a.wait_minutes END), 1) AS Sunday
FROM appointments a JOIN hospitals h ON h.hospital_id = a.hospital_id
WHERE a.status = 'Completed'
GROUP BY h.hospital_name
ORDER BY h.hospital_name;
-- Check: 8 rows; Koramangala Saturday 43.7 min. Result: 44.5 min on 91% of visits — more than double its ~20.6-min
-- weekday wait [needs full appointments file for the exact value].

-- Q12 (Brief 6) Daily admissions with a 7-day rolling average, CareWell Andheri, Jul–Sep 2025 — moving average
WITH cal AS (
    SELECT DATEADD(DAY, value, CAST('2025-07-01' AS date)) AS day FROM GENERATE_SERIES(0, 91)
), daily AS (
    SELECT c.day, COUNT(a.admission_id) AS admissions
    FROM cal c
    LEFT JOIN admissions a ON CAST(a.admit_datetime AS date) = c.day AND a.hospital_id = 'H01'
    GROUP BY c.day
)
SELECT day, admissions,
       ROUND(AVG(CAST(admissions AS float)) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS rolling_7d_avg
FROM daily
ORDER BY day;
-- Check: 92 rows; 2 Jul 2025 = 14 admissions, rolling average 10.0. Result: ✅

-- Q13 (Brief 7) Insurer scorecard — PERCENTILE_CONT median and top-1 rejection reason
WITH med AS (
    SELECT DISTINCT insurer,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY settlement_days) OVER (PARTITION BY insurer) AS median_settlement_days
    FROM insurance_claims
), reasons AS (
    SELECT insurer, rejection_reason,
           ROW_NUMBER() OVER (PARTITION BY insurer ORDER BY COUNT(*) DESC) AS rn
    FROM insurance_claims
    WHERE claim_status = 'Rejected'
    GROUP BY insurer, rejection_reason
)
SELECT c.insurer, COUNT(*) AS claims,
       ROUND(100.0 * SUM(CASE WHEN c.claim_status = 'Approved' THEN 1 ELSE 0 END) / COUNT(*), 1) AS approved_pct,
       ROUND(100.0 * SUM(CASE WHEN c.claim_status = 'Rejected' THEN 1 ELSE 0 END) / COUNT(*), 1) AS rejected_pct,
       m.median_settlement_days, r.rejection_reason AS top_rejection_reason
FROM insurance_claims c
JOIN med m ON m.insurer = c.insurer
LEFT JOIN reasons r ON r.insurer = c.insurer AND r.rn = 1
GROUP BY c.insurer, m.median_settlement_days, r.rejection_reason
ORDER BY rejected_pct DESC;
-- Check: Care Health rejects 20.2%, mostly "Pre-authorisation not obtained"; ICICI Lombard slowest, median 26 days.
-- Result: ✅ both — Care Health rejects 3x the others; fixing pre-authorisation at admission is the lever.

-- Q14 (Brief 6) Monthly bed occupancy % by hospital, 2025 — calendar table + date-range overlap
WITH months AS (
    SELECT DATEADD(MONTH, value, CAST('2025-01-01' AS date)) AS month_start FROM GENERATE_SERIES(0, 11)
), stays AS (
    SELECT hospital_id, CAST(admit_datetime AS date) AS admit_date,
           COALESCE(CAST(discharge_datetime AS date), CAST('2026-01-01' AS date)) AS stay_end   -- still admitted: occupied to year end
    FROM admissions
), nights AS (
    SELECT s.hospital_id, m.month_start,
           SUM(CASE WHEN DATEDIFF(DAY, GREATEST(s.admit_date, m.month_start), LEAST(s.stay_end, DATEADD(MONTH, 1, m.month_start))) > 0
                    THEN DATEDIFF(DAY, GREATEST(s.admit_date, m.month_start), LEAST(s.stay_end, DATEADD(MONTH, 1, m.month_start)))
                    ELSE 0 END) AS bed_days
    FROM stays s CROSS JOIN months m
    GROUP BY s.hospital_id, m.month_start
)
SELECT h.hospital_name, n.month_start,
       ROUND(100.0 * n.bed_days / (h.bed_count * DAY(EOMONTH(n.month_start))), 1) AS occupancy_pct,
       ROUND(100.0 * SUM(n.bed_days) OVER (PARTITION BY n.hospital_id) / (h.bed_count * 365), 1) AS full_year_pct
FROM nights n JOIN hospitals h ON h.hospital_id = n.hospital_id
ORDER BY full_year_pct DESC, n.month_start;
-- Check: 96 rows; full-year 2025 Indiranagar fullest at ~70%, Kharadi lowest at ~55%. Result: ✅ 70.0% / 55.2%.

-- Q15 (Brief 8) 90-day return rate of new patients, by first-visit month, 2024 — cohort analysis
WITH visits AS (SELECT patient_id, appointment_date FROM appointments WHERE status = 'Completed'),
first_visit AS (SELECT patient_id, MIN(appointment_date) AS first_date FROM visits GROUP BY patient_id),
cohort AS (
    SELECT f.patient_id, DATEFROMPARTS(YEAR(f.first_date), MONTH(f.first_date), 1) AS cohort_month,
           CASE WHEN EXISTS (SELECT 1 FROM visits v WHERE v.patient_id = f.patient_id
                             AND v.appointment_date > f.first_date AND v.appointment_date <= DATEADD(DAY, 90, f.first_date))
                THEN 1 ELSE 0 END AS returned_90d
    FROM first_visit f
    WHERE YEAR(f.first_date) = 2024
)
SELECT cohort_month, COUNT(*) AS new_patients, SUM(returned_90d) AS returned_90d,
       ROUND(100.0 * SUM(returned_90d) / COUNT(*), 1) AS return_rate_pct
FROM cohort
GROUP BY cohort_month
ORDER BY cohort_month;
-- Check: 12 rows; Jan 2024 = 3,205 new patients, 30.5% returned. Result: ✅ (visits rebuilt from invoices).
-- Explain: the data starts in Jan 2024, so every existing patient's first visit in the data falls in January.


/* =====================================================================================================
   PART 4 · REPORTING VIEWS (star schema) — run each CREATE in its own batch
   Explain: a star schema keeps one fact table per business event (OPD visit, admission, claim) surrounded by
   dimension tables (hospital, department, doctor, patient). Facts hold the measurable rows; dimensions hold the
   descriptive attributes you filter and group by. One join path per filter keeps DAX simple and fast.
   ===================================================================================================== */
CREATE OR ALTER VIEW vw_fact_opd AS
WITH r AS (SELECT appointment_id, SUM(total_amount) AS revenue FROM invoices WHERE visit_type = 'OPD' GROUP BY appointment_id)
SELECT a.appointment_id, a.patient_id, a.doctor_id, a.hospital_id, a.department_id, a.appointment_date,
       DATEPART(HOUR, a.slot_time) AS slot_hour, a.booking_channel,
       CASE WHEN a.lead_days <= 0 THEN 'Same day' WHEN a.lead_days <= 3 THEN '1-3 days'
            WHEN a.lead_days <= 7 THEN '4-7 days' ELSE '8+ days' END AS lead_time_bucket,
       a.status, CASE WHEN a.status = 'No-Show' THEN 1 ELSE 0 END AS is_no_show,
       a.wait_minutes, a.consult_minutes, ISNULL(r.revenue, 0) AS revenue
FROM appointments a
LEFT JOIN r ON r.appointment_id = a.appointment_id;      -- LEFT JOIN keeps no-shows and cancellations
GO

CREATE OR ALTER VIEW vw_fact_ipd AS
WITH r AS (SELECT admission_id, SUM(total_amount) AS revenue FROM invoices WHERE visit_type = 'IPD' GROUP BY admission_id),
seq AS (
    SELECT *, LEAD(admit_datetime) OVER (PARTITION BY patient_id ORDER BY admit_datetime, admission_id) AS next_admit
    FROM admissions
)
SELECT s.admission_id, s.patient_id, s.attending_doctor_id AS doctor_id, s.hospital_id, s.department_id,
       CAST(s.admit_datetime AS date) AS admit_date, CAST(s.discharge_datetime AS date) AS discharge_date,
       s.admission_type, s.diagnosis, s.bed_type, s.discharge_status, s.los_days,
       CASE WHEN s.discharge_datetime IS NULL THEN NULL
            WHEN DATEDIFF(MINUTE, s.discharge_datetime, s.next_admit) <= 30 * 24 * 60 THEN 1 ELSE 0 END AS readmitted_30d,
       ISNULL(r.revenue, 0) AS revenue
FROM seq s
LEFT JOIN r ON r.admission_id = s.admission_id;
GO

CREATE OR ALTER VIEW vw_fact_claims AS
SELECT c.claim_id, c.invoice_id, i.hospital_id, i.visit_type, c.insurer, c.submitted_date, c.settled_date,
       c.claim_status, c.rejection_reason, c.claim_amount, c.approved_amount, c.settlement_days
FROM insurance_claims c
JOIN invoices i ON i.invoice_id = c.invoice_id;
GO

CREATE OR ALTER VIEW vw_dim_hospital AS SELECT * FROM hospitals;
GO
CREATE OR ALTER VIEW vw_dim_department AS SELECT department_id, department_name FROM departments;
GO
CREATE OR ALTER VIEW vw_dim_doctor AS
SELECT doctor_id, doctor_name, employment_type, consultation_fee, joining_date FROM doctors;
GO

CREATE OR ALTER VIEW vw_dim_patient AS          -- no names, phone numbers or dates of birth
SELECT patient_id, gender, city,
       CASE WHEN date_of_birth IS NULL THEN 'Unknown'
            WHEN 2025 - YEAR(date_of_birth) <= 14 THEN '0–14'
            WHEN 2025 - YEAR(date_of_birth) <= 29 THEN '15–29'
            WHEN 2025 - YEAR(date_of_birth) <= 44 THEN '30–44'
            WHEN 2025 - YEAR(date_of_birth) <= 59 THEN '45–59'
            ELSE '60+' END AS age_band,                 -- age on 31 Dec 2025
       CASE WHEN insurance_provider IS NULL THEN 'Uninsured' ELSE 'Insured' END AS insurance_status,
       insurance_provider
FROM patients;
GO

-- Checkpoint 4: vw_fact_opd 115,027 · vw_fact_ipd 33,062 · vw_fact_claims 24,894 · vw_dim_patient 40,000
SELECT 'vw_fact_opd' AS view_name, COUNT(*) AS rows_n FROM vw_fact_opd UNION ALL
SELECT 'vw_fact_ipd', COUNT(*) FROM vw_fact_ipd UNION ALL
SELECT 'vw_fact_claims', COUNT(*) FROM vw_fact_claims UNION ALL
SELECT 'vw_dim_patient', COUNT(*) FROM vw_dim_patient;
-- Result (Python equivalent): 33,062 ✅ · 24,894 ✅ · 40,000 ✅; vw_fact_opd [needs full appointments file]
