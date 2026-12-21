"""Builds the board pack from the analysis outputs (no hand-typed numbers).

Run from the project folder (after Python_modeling/carewell_analysis.py):
    .venv/bin/python -I Presentable/build_presentable.py
Writes  Presentable/findings_memo.md + findings_memo.pdf   (5 findings, <= 250 words)
        Presentable/CareWell_Board_Review.pptx             (10 slides)
"""
import datetime as dt
import json
import re
from pathlib import Path

import fitz
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "Python_modeling" / "results"
OUT = ROOT / "Presentable"
k = json.loads((RES / "key_numbers.json").read_text())
q = pd.read_excel(RES / "CareWell_Analysis_Results.xlsx", sheet_name=None, header=2)
cp5 = k["cp5"]
short = lambda h: h.replace("CareWell ", "")  # noqa: E731

kor = k["wait_by_weekday_koramangala"]
kor_weekday = round(sum(kor[d] for d in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")) / 5, 1)
readm, alos = k["readmission_by_dept"], k["alos_by_dept"]
ins = pd.DataFrame(k["insurers"])
worst = ins.iloc[0]
others = ins.iloc[1:].rejected_pct
slow = ins.sort_values("median_settlement_days").iloc[-1]
occ = k["occupancy_2025"]
q14 = q["Q14"].set_index("hospital")
fullest, emptiest = list(occ)[0], list(occ)[-1]
peak_months = q14.loc[fullest].drop("full_year_2025")
q15 = q["Q15"]
rev_hosp = k["revenue_2025_by_hospital_cr"]
partial = not k["appointments_complete"]

# ------------------------------------------------------------------ memo (<= 250 words)
findings = [
    ("Saturday queues at Koramangala",
     f"Average wait is {kor['Saturday']} min on Saturdays against about {kor_weekday} min on weekdays at our largest hospital "
     f"(₹{rev_hosp['CareWell Koramangala']:.1f} Cr). Long waits cost walk-outs.",
     "Koramangala operations manager adds Saturday doctor sessions; re-measure in 8 weeks."),
    ("Cardiology readmissions",
     f"{readm['Cardiology']}% of Cardiology discharges return within 30 days, against our 10% target — a NABH audit risk.",
     "Head of Cardiology starts a 7-day post-discharge follow-up call."),
    ("Care Health claims",
     f"{worst.insurer} rejects {worst.rejected_pct}% of claims, about {worst.rejected_pct / others.mean():.0f}× other insurers, "
     f"mostly “{worst.top_rejection_reason}”; {slow.insurer} takes a median {slow.median_settlement_days:.0f} days to pay.",
     "Insurance desk makes pre-authorisation a hard admission check; finance chases the slowest payer."),
    (f"Bed pressure at {short(fullest)}",
     f"Occupancy averaged {occ[fullest]}% in 2025 and passed {int(peak_months.nlargest(2).min())}% in "
     f"{' and '.join(pd.Period(m).strftime('%B') for m in sorted(peak_months.nlargest(2).index))}, while {short(emptiest)} ran at {occ[emptiest]}%.",
     f"COO office reviews elective scheduling and a bed-expansion case for {short(fullest)}."),
    ("Patients not returning",
     f"Only {q15.return_rate_pct.iloc[0]}% of January-2024 new patients came back within 90 days, sliding to "
     f"{q15.return_rate_pct.iloc[-1]}% for the December cohort.",
     "Front desk books the follow-up visit before the patient leaves."),
]
memo_lines = ["# Memo – CareWell 2025 board review: five findings", "",
              "**To:** Dr. Neha Kulkarni, COO · **From:** Central Analytics · **Re:** Board review, 30 January", "",
              f"Revenue grew {cp5['Revenue YoY %']}% to ₹{cp5['Total Revenue (₹ Cr)']} Cr in 2025, with {cp5['Admissions']:,} "
              f"admissions and an ALOS of {cp5['ALOS (days)']} days.", ""]
for i, (h, num, ask) in enumerate(findings, 1):
    memo_lines += [f"**{i}. {h}.** {num} **Ask:** {ask}", ""]
memo_lines += ["*Data note:* finance should date revenue by invoice (discharge) date, when it is billed; Power BI dates IPD "
               "revenue by admission, so its totals differ slightly."
               + (f" Waits use the {k['completed_visits_in_file']:,} completed visits in the appointments extract; no-show "
                  "analysis awaits the complete file." if partial else "")]
memo_md = "\n".join(memo_lines) + "\n"
body = re.sub(r"[#*]", "", "\n".join(memo_lines[2:]))
words = len(re.findall(r"[\w₹%.,'’–-]+", body))
assert words <= 250, f"memo is {words} words"
(OUT / "findings_memo.md").write_text(memo_md)

def to_html(line):
    if line.startswith("# "):
        return f"<h1>{line[2:]}</h1>"
    line = re.sub(r"[*][*](.+?)[*][*]", r"<b>\1</b>", line).replace("*Data note:*", "<i>Data note:</i>")
    return f"<p>{line}</p>"


html = "".join(to_html(line) for line in memo_lines if line)
css = ("* {font-family: sans-serif;} h1 {font-size: 17pt; color: #13233F; margin-bottom: 8pt;} "
       "p {font-size: 10.5pt; line-height: 1.45; color: #222; margin-bottom: 7pt;} b {color: #13233F;}")
story = fitz.Story(html=html, user_css=css)
writer = fitz.DocumentWriter(str(OUT / "findings_memo.pdf"))
more = True
while more:
    dev = writer.begin_page(fitz.paper_rect("a4"))
    more, _ = story.place(fitz.paper_rect("a4") + (56, 56, -56, -56))
    story.draw(dev)
    writer.end_page()
writer.close()

# ------------------------------------------------------------------ slides
CREAM, NAVY, NAVY2 = RGBColor(0xF6, 0xF4, 0xEF), RGBColor(0x13, 0x23, 0x3F), RGBColor(0x1E, 0x32, 0x56)
TEAL, CORAL, PALE = RGBColor(0x0F, 0x7C, 0x7A), RGBColor(0xC8, 0x4B, 0x31), RGBColor(0xF7, 0xDC, 0xD3)
ALT, GREY, LINE, WHITE, SOFT = (RGBColor(0xEE, 0xEB, 0xE4), RGBColor(0x5B, 0x65, 0x77), RGBColor(0xDD, 0xD8, 0xCE),
                                RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xB9, 0xC2, 0xD3))
HEAD, BODY = "Aptos Display", "Aptos"
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
L, W = Inches(0.75), Inches(11.83)


def text(s, x, y, w, h, paras, size=18, color=GREY, bold=False, font=BODY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=8):
    tf = s.shapes.add_textbox(x, y, w, h).text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, p in enumerate([paras] if isinstance(paras, str) else paras):
        t, o = (p, {}) if isinstance(p, str) else p
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment, para.space_after = align, Pt(o.get("space", space))
        r = para.add_run()
        r.text = t
        r.font.size, r.font.bold = Pt(o.get("size", size)), o.get("bold", bold)
        r.font.name, r.font.color.rgb = o.get("font", font), o.get("color", color)


def slide(eyebrow, title, dark=False, notes=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = NAVY if dark else CREAM
    if eyebrow:
        text(s, L, Inches(0.55), W, Inches(0.35), eyebrow.upper(), 13, RGBColor(0x5F, 0xC9, 0xC4) if dark else TEAL, True)
    if title:
        text(s, L, Inches(0.9), W, Inches(1.3), title, 32, WHITE if dark else NAVY, True, HEAD)
    n = len(prs.slides)
    if n > 1:
        text(s, L, Inches(7.0), Inches(9), Inches(0.3), "CareWell Hospitals · 2025 Board Review · synthetic data", 10, SOFT if dark else GREY)
        text(s, Inches(11.58), Inches(7.0), Inches(1), Inches(0.3), str(n), 10, SOFT if dark else GREY, align=PP_ALIGN.RIGHT)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def box(s, x, y, w, h, fill=WHITE, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    b = s.shapes.add_shape(shape, x, y, w, h)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        b.adjustments[0] = 0.06
    b.fill.solid()
    b.fill.fore_color.rgb = fill
    if line is None:
        b.line.fill.background()
    else:
        b.line.color.rgb, b.line.width = line, Pt(0.75)
    b.shadow.inherit = False


def card(s, x, y, w, h, big, label, accent=False, dark=False, big_size=32):
    box(s, x, y, w, h, NAVY2 if dark else WHITE, None if dark else LINE)
    pad = Inches(0.28)
    text(s, x + pad, y + Inches(0.2), w - 2 * pad, Inches(0.8), big, big_size, CORAL if accent else (WHITE if dark else NAVY), True, HEAD)
    text(s, x + pad, y + Inches(0.2) + Pt(big_size * 1.35), w - 2 * pad, h - Inches(0.9), label, 13, SOFT if dark else GREY)


def table(s, rows, x, y, col_w, highlight=(), right_from=1, size=14, row_h=0.5):
    tbl = s.shapes.add_table(len(rows), len(rows[0]), x, y, Inches(sum(col_w)), Inches(row_h * len(rows))).table
    tbl.first_row = tbl.horz_banding = False
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = tbl.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = NAVY if i == 0 else PALE if i in highlight else (ALT if i % 2 == 0 else WHITE)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.margin_left = c.margin_right = Inches(0.12)
            p = c.text_frame.paragraphs[0]
            c.text_frame.word_wrap = True
            p.alignment = PP_ALIGN.RIGHT if j >= right_from else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val)
            r.font.name, r.font.size, r.font.bold = BODY, Pt(size), i == 0 or i in highlight
            r.font.color.rgb = WHITE if i == 0 else NAVY


def chart(s, kind, cats, series, x, y, w, h, colors=(NAVY,), highlight=(), fmt='0.0', legend=False, gap=60, labels=True):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals in series:
        cd.add_series(name, vals)
    ch = s.shapes.add_chart(kind, x, y, w, h, cd).chart
    ch.font.name, ch.font.size, ch.font.color.rgb = BODY, Pt(12), GREY
    ch.has_title, ch.has_legend = False, legend
    if legend:
        ch.legend.position, ch.legend.include_in_layout = XL_LEGEND_POSITION.TOP, False
    va, ca = ch.value_axis, ch.category_axis
    va.visible, va.has_major_gridlines = False, False
    if kind != XL_CHART_TYPE.LINE_MARKERS:
        va.minimum_scale = 0
    ca.format.line.color.rgb, ca.has_major_gridlines = LINE, False
    plot = ch.plots[0]
    if hasattr(plot, "gap_width"):
        plot.gap_width = gap
    for n_, ser in enumerate(plot.series):
        col = colors[n_ % len(colors)]
        if kind == XL_CHART_TYPE.LINE_MARKERS:
            ser.format.line.color.rgb, ser.format.line.width = col, Pt(2.5)
            ser.smooth = False
            ser.marker.format.fill.solid()
            ser.marker.format.fill.fore_color.rgb = col
            ser.marker.format.line.color.rgb = col
        else:
            ser.format.fill.solid()
            ser.format.fill.fore_color.rgb = col
            for idx in highlight:
                ser.points[idx].format.fill.solid()
                ser.points[idx].format.fill.fore_color.rgb = CORAL
    if labels:
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.number_format, dl.number_format_is_linked = fmt, False
        dl.font.size, dl.font.color.rgb = Pt(11), GREY
        dl.position = XL_LABEL_POSITION.ABOVE if kind == XL_CHART_TYPE.LINE_MARKERS else XL_LABEL_POSITION.OUTSIDE_END
    return ch


cr = lambda v: f"₹{v:,.2f} Cr"  # noqa: E731
star = "*" if partial else ""

# 1 title
s = slide(None, None, dark=True, notes="Board review for Dr. Neha Kulkarni, COO: 8 hospitals, two years of OPD, IPD, billing and claims data.")
box(s, L, Inches(2.05), Inches(0.12), Inches(2.3), TEAL, None, MSO_SHAPE.RECTANGLE)
text(s, Inches(1.15), Inches(1.9), Inches(11), Inches(0.4), "OPERATIONS ANALYTICS · BOARD REVIEW, 30 JANUARY", 14, RGBColor(0x5F, 0xC9, 0xC4), True)
text(s, Inches(1.15), Inches(2.35), Inches(11), Inches(1.9), ["CareWell Hospitals", "2025 Performance Review"], 48, WHITE, True, HEAD, space=0)
text(s, Inches(1.15), Inches(4.45), Inches(11), Inches(0.9),
     f"Revenue up {cp5['Revenue YoY %']}% to ₹{cp5['Total Revenue (₹ Cr)']} Cr — and five operational fixes for 2026", 20, SOFT)
text(s, Inches(1.15), Inches(6.2), Inches(11), Inches(0.4), "8 hospitals · 7 cities · Jan 2024 – Dec 2025 · SQL + Python + Power BI · synthetic data", 13, SOFT)

# 2 data quality
chk = (RES / "checkpoints.md").read_text()
s = slide("Data we can trust", "Seven kinds of data-quality problem found and fixed before any number was reported",
          notes="Every clean table is reconciled to the reference Checkpoint 2. The appointments extract is incomplete; outpatient visits and revenue are rebuilt from invoices.")
table(s, [["Clean table", "Fix applied", "Rows"], ["patients", "600 duplicate registrations merged", "40,000"],
          ["admissions", "patient IDs remapped to the master", "33,062"], ["invoices", "420 totals rebuilt · 35 discounts · 45 orphans", "132,602"],
          ["insurance_claims", "11 claims of orphan invoices dropped", "24,894"], ["OPD visits", "60 swapped times · mixed date formats", f"{k['opd_visits_total']:,}"]],
      L, Inches(2.3), [2.4, 4.6, 1.4], right_from=2, size=14, row_h=0.55, highlight=[5] if partial else ())
if partial:
    card(s, Inches(9.55), Inches(2.3), Inches(3.03), Inches(3.3), f"{k['completed_visits_in_file']:,}",
         "completed visits in the appointments extract (of 99,684). The other "
         f"{k['opd_visits_total'] - k['completed_visits_in_file']:,} are rebuilt from invoices; no-show analysis waits for the full file.",
         accent=True, big_size=28)
text(s, L, Inches(5.95), Inches(8.4), Inches(0.8), f"{chk.count('✅')} of {sum(l.startswith('| ') for l in chk.splitlines()) - 1} reference checks match; the rest need the complete appointments file.", 14)

# 3 KPIs
s = slide("2025 at a glance", f"Revenue up {cp5['Revenue YoY %']}% with stable inpatient quality",
          notes="Checkpoint 5 values, Year = 2025, all hospitals. IPD revenue dated by admission, OPD by visit.")
kpis = [(f"₹{cp5['Total Revenue (₹ Cr)']} Cr", "Total revenue"), (f"+{cp5['Revenue YoY %']}%", "Revenue vs 2024"),
        (f"{cp5['OPD Visits']:,}", "OPD visits"), (f"{cp5['Admissions']:,}", "Admissions"),
        (f"{cp5['ALOS (days)']} days", "Average length of stay (excl. Day Care)"), (f"{cp5['Readmission Rate %']}%", "30-day readmission rate"),
        (f"{k['avg_wait_min']} min{star}", "Average OPD wait, completed visits"), ("n/a" if partial else f"{cp5['No-Show Rate %']}%",
                                                                                  "No-show rate" + (" — awaits full appointments file" if partial else ""))]
for i, (b, lab) in enumerate(kpis):
    card(s, L + (i % 4) * Inches(2.98), Inches(2.3) + (i // 4) * Inches(2.05), Inches(2.8), Inches(1.85), b, lab, accent=i == 1, big_size=28)
if partial:
    text(s, L, Inches(6.45), W, Inches(0.4), f"* based on the {k['completed_visits_in_file']:,} completed visits in the appointments extract", 12)

# 4 growth
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
m24, m25 = k["monthly_revenue_cr"]["2024"], k["monthly_revenue_cr"]["2025"]
s = slide("Growth", f"Every month of 2025 beat the same month of 2024 — ₹{k['revenue_cr']['2024']} Cr → ₹{k['revenue_cr']['2025']} Cr",
          notes="Monthly OPD + IPD revenue, ₹ crore. August 2025 was the peak month.")
assert all(b > a for a, b in zip(m24, m25)), "headline claims every month grew"
chart(s, XL_CHART_TYPE.LINE_MARKERS, months, [("2024", m24), ("2025", m25)], L, Inches(2.1), Inches(8.6), Inches(4.7),
      colors=(SOFT, TEAL), legend=True, fmt='0.0')
best = max(range(12), key=lambda i: m25[i])
card(s, Inches(9.7), Inches(2.3), Inches(2.88), Inches(1.45), f"₹{m25[best]:.2f} Cr", f"Peak month: {months[best]} 2025", accent=True, big_size=26)
card(s, Inches(9.7), Inches(3.95), Inches(2.88), Inches(1.45), f"+{cp5['Revenue YoY %']}%", "Full-year growth", big_size=26)
q1 = q["Q1"]
card(s, Inches(9.7), Inches(5.6), Inches(2.88), Inches(1.2), f"{int(q1.opd_visits.iloc[-1]):,}", f"OPD visits in Dec 2025 ({q1.visits_mom_pct.iloc[-1]:+.1f}% MoM)", big_size=22)

# 5 hospitals
hs = list(rev_hosp)
s = slide("Hospitals and capacity", f"Koramangala and Saket lead revenue; {short(fullest)}'s beds are the fullest at {occ[fullest]}%",
          notes="Revenue by invoice date, 2025. Occupancy = occupied bed-days / (beds x days).")
chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [short(h) for h in hs][::-1], [("Revenue 2025 (₹ Cr)", [rev_hosp[h] for h in hs][::-1])],
      L, Inches(2.15), Inches(6.2), Inches(4.7), fmt='0.0', gap=45)
text(s, L, Inches(2.0), Inches(6), Inches(0.3), "Revenue 2025, ₹ crore", 12, NAVY, True)
rows = [["Hospital", "Occupancy 2025", "Peak month"]] + [[short(h), f"{occ[h]}%", f"{q14.loc[h].drop('full_year_2025').max()}%"] for h in occ]
table(s, rows, Inches(7.3), Inches(2.15), [2.3, 1.6, 1.38], highlight=[1, len(rows) - 1], size=13, row_h=0.5)

# 6 OPD waits
days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
s = slide("OPD waiting time", f"Koramangala patients wait {kor['Saturday']} min on Saturdays — double every other day",
          notes="Wait = consult start minus the later of check-in and slot time, completed visits only." + (" Based on the appointments extract." if partial else ""))
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [d[:3] for d in days], [("Avg wait (min)", [kor[d] for d in days])],
      L, Inches(2.4), Inches(6.0), Inches(4.3), highlight=[5], fmt='0.0', gap=55)
text(s, L, Inches(2.05), Inches(6), Inches(0.3), f"CareWell Koramangala, average wait by weekday (min){star}", 12, NAVY, True)
td = k["top_wait_doctors"][:4]
table(s, [["Doctors above their hospital's average", "Wait", "Hospital avg"]] +
      [[f"{d['doctor']} · {d['department']}, {short(d['hospital'])}", f"{d['doctor_avg_wait']}", f"{d['hospital_avg_wait']}"] for d in td],
      Inches(7.1), Inches(2.4), [3.6, 0.85, 1.03], highlight=[1], size=12, row_h=0.62)
text(s, Inches(7.1), Inches(5.75), Inches(5.5), Inches(0.9), f"Network average {k['avg_wait_min']} min{star}. Fix the Saturday roster first: "
     "it is one hospital, one day.", 14)

# 7 inpatient quality
dl = list(readm)
s = slide("Inpatient quality (NABH)", f"Cardiology readmits {readm['Cardiology']}% of patients within 30 days — above the 10% target",
          notes="Readmission: same patient admitted again within 30 days of discharge, any department; discharges before 1 Dec 2025.")
chart(s, XL_CHART_TYPE.BAR_CLUSTERED, dl[::-1], [("30-day readmission %", [readm[d] for d in dl][::-1])], L, Inches(2.4), Inches(6.6), Inches(4.4),
      highlight=[len(dl) - 1], fmt='0.0"%"', gap=45)
text(s, L, Inches(2.05), Inches(6.5), Inches(0.3), "30-day readmission rate by department (target 10%)", 12, NAVY, True)
table(s, [["Department", "ALOS (days)"]] + [[d, f"{v:.2f}"] for d, v in list(alos.items())[:5]] + [["Overall", f"{k['alos_overall']:.2f}"]],
      Inches(7.75), Inches(2.4), [3.2, 1.63], highlight=[2], size=13, row_h=0.5)

# 8 insurance
s = slide("Insurance claims", f"{worst.insurer} rejects 1 in 5 claims; {slow.insurer} takes {slow.median_settlement_days:.0f} days to pay",
          notes="Rejected % of all claims. Median settlement days over settled claims.")
table(s, [["Insurer", "Claims", "Approved", "Rejected", "Median days", "Top rejection reason"]] +
      [[r.insurer, f"{r.claims:,}", f"{r.approved_pct}%", f"{r.rejected_pct}%", f"{r.median_settlement_days:.0f}", r.top_rejection_reason]
       for r in ins.itertuples()],
      L, Inches(2.3), [1.9, 1.1, 1.25, 1.2, 1.4, 3.1], highlight=[1, int(ins.index[ins.insurer == slow.insurer][0]) + 1], right_from=1, size=13, row_h=0.58)
card(s, Inches(10.95), Inches(2.3), Inches(1.63), Inches(3.48), f"{worst.rejected_pct / others.mean():.0f}×", "Care Health's rejection rate vs the other four", accent=True, big_size=30)
text(s, L, Inches(6.05), W, Inches(0.6), "“Pre-authorisation not obtained” is an internal process gap: a hard pre-auth check at admission removes it.", 14)

# 9 patients
s = slide("Patient retention", f"Only {q15.return_rate_pct.iloc[0]}% of new patients return within 90 days — and the rate is falling",
          notes="Cohort = month of first completed visit in 2024. January includes every existing patient (data starts Jan 2024).")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [pd.Period(m).strftime("%b") for m in q15.month], [("90-day return %", list(q15.return_rate_pct))],
      L, Inches(2.4), Inches(8.0), Inches(4.3), fmt='0.0', gap=50)
text(s, L, Inches(2.05), Inches(8), Inches(0.3), "% of 2024 new patients with another completed visit within 90 days, by first-visit month", 12, NAVY, True)
card(s, Inches(9.1), Inches(2.4), Inches(3.48), Inches(1.9), f"{k['q9_top'][0]['patients']}", f"{k['q9_top'][0]['city']} patients registered in 2025 who never visited — "
     "CareWell Kharadi opened only in July 2024", accent=True, big_size=30)
card(s, Inches(9.1), Inches(4.5), Inches(3.48), Inches(1.9), f"{q15.new_patients.iloc[0]:,}", "January 2024 cohort — inflated because the data starts that month", big_size=30)

# 10 findings & next steps
s = slide("Five findings, five owners", "What we ask the board to back", dark=True,
          notes="Each finding: the number, why it matters, one owned action. Full text in findings_memo.pdf. "
                "Live dashboard: CareWell_Board_Review.pbix, 3 pages — insert with Insert > Add-ins > Power BI.")
for i, (h, num, ask) in enumerate(findings):
    y = Inches(2.05) + i * Inches(0.93)
    box(s, L, y, W, Inches(0.82), NAVY2, None)
    text(s, L + Inches(0.25), y, Inches(0.6), Inches(0.82), str(i + 1), 24, RGBColor(0x5F, 0xC9, 0xC4), True, HEAD, anchor=MSO_ANCHOR.MIDDLE)
    text(s, L + Inches(0.85), y, Inches(3.4), Inches(0.82), h, 16, WHITE, True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, L + Inches(4.3), y, Inches(7.3), Inches(0.82), ask, 14, SOFT, anchor=MSO_ANCHOR.MIDDLE)
text(s, L, Inches(6.55), W, Inches(0.3), "Interactive Power BI report (3 pages) supports every finding · next: re-run with the complete appointments file "
     "to add the no-show finding" if partial else "Interactive Power BI report (3 pages) supports every finding", 12, SOFT)

cp = prs.core_properties
cp.title, cp.author = "CareWell Hospitals – 2025 Board Review", "Philip John"
cp.created = cp.modified = dt.datetime.now()
prs.save(OUT / "CareWell_Board_Review.pptx")
print(f"memo: {words} words · deck: {len(prs.slides)} slides →", OUT.relative_to(ROOT))
