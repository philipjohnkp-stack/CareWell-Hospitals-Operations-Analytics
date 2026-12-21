"""KPI dashboard and charts for the README, drawn from Python_modeling/results/key_numbers.json.

    .venv/bin/python -I Presentable/build_dashboard_images.py        -> docs/images/*.png

This is the Python-rendered view of the numbers the Power BI report shows (see Power_BI/REPORT_GUIDE.md); every value
comes from key_numbers.json, which carewell_analysis.py writes from the cleaned tables.
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"
OUT.mkdir(parents=True, exist_ok=True)
K = json.loads((ROOT / "Python_modeling" / "results" / "key_numbers.json").read_text())

NAVY, TEAL, CORAL, GREY, LIGHT = "#12355B", "#1B9AAA", "#E4572E", "#8A97A6", "#F4F7FA"
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#C9D3DE", "axes.titleweight": "bold", "axes.titlesize": 12,
                     "axes.titlelocation": "left"})
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
short = lambda s: s.replace("CareWell ", "")


def revenue(ax):
    for yr, color, lw in (("2024", GREY, 1.8), ("2025", TEAL, 2.8)):
        ax.plot(MONTHS, K["monthly_revenue_cr"][yr], color=color, lw=lw, marker="o", ms=4, label=yr)
    ax.set_title("Monthly revenue (₹ Cr): 2025 above 2024 in every month")
    ax.legend(frameon=False, loc="lower right"); ax.set_ylim(12, 25)


def hospitals(ax):
    d = dict(sorted(K["revenue_2025_by_hospital_cr"].items(), key=lambda kv: kv[1]))
    ax.barh([short(h) for h in d], list(d.values()), color=[TEAL if h == "CareWell Koramangala" else "#9BC4CB" for h in d])
    ax.bar_label(ax.containers[0], fmt="%.1f", padding=3, fontsize=8); ax.set_title("2025 revenue by hospital (₹ Cr)")
    ax.set_xlim(0, 54)


def saturday(ax):
    d = K["wait_by_weekday_koramangala"]
    ax.bar([k[:3] for k in d], list(d.values()), color=[CORAL if k == "Saturday" else "#9BC4CB" for k in d])
    ax.bar_label(ax.containers[0], fmt="%.1f", padding=2, fontsize=8)
    ax.set_title("Koramangala average wait by weekday (min)")


def readmit(ax):
    d = dict(sorted(K["readmission_by_dept"].items(), key=lambda kv: kv[1]))
    ax.barh(list(d), list(d.values()), color=[CORAL if v > 10 else "#9BC4CB" for v in d.values()])
    ax.axvline(10, color=NAVY, ls="--", lw=1); ax.text(10.2, 0, "10% target", fontsize=8, color=NAVY)
    ax.bar_label(ax.containers[0], fmt="%.1f%%", padding=3, fontsize=8); ax.set_title("30-day readmission by department")
    ax.set_xlim(0, 19)


def claims(ax):
    ins = sorted(K["insurers"], key=lambda r: r["rejected_pct"])
    ax.barh([r["insurer"] for r in ins], [r["rejected_pct"] for r in ins],
            color=[CORAL if r["rejected_pct"] > 15 else "#9BC4CB" for r in ins])
    ax.bar_label(ax.containers[0], fmt="%.1f%%", padding=3, fontsize=8); ax.set_title("Claim rejection rate by insurer")
    ax.set_xlim(0, 25)


def occupancy(ax):
    d = dict(sorted(K["occupancy_2025"].items(), key=lambda kv: kv[1]))
    ax.barh([short(h) for h in d], list(d.values()), color="#9BC4CB")
    ax.bar_label(ax.containers[0], fmt="%.1f%%", padding=3, fontsize=8); ax.set_title("2025 bed occupancy")
    ax.set_xlim(0, 82)


# ---- single charts (README gallery)
for name, fn, size in (("monthly_revenue", revenue, (8, 4)), ("revenue_by_hospital", hospitals, (6.5, 4)),
                       ("koramangala_wait", saturday, (6.5, 4)), ("readmission_by_department", readmit, (6.5, 4)),
                       ("claim_rejection_by_insurer", claims, (6.5, 3.4))):
    fig, ax = plt.subplots(figsize=size, dpi=150); fn(ax); fig.tight_layout(); fig.savefig(OUT / f"{name}.png"); plt.close(fig)

# ---- KPI dashboard
c = K["cp5"]
cards = [("Total revenue", f"₹{c['Total Revenue (₹ Cr)']:.2f} Cr", f"{c['Revenue YoY %']:+.1f}% vs 2024"),
         ("OPD visits", f"{c['OPD Visits']:,}", "completed, dated by visit"),
         ("Admissions", f"{c['Admissions']:,}", "inpatient, 2025"),
         ("Avg length of stay", f"{c['ALOS (days)']:.2f} days", "excl. day care"),
         ("30-day readmission", f"{c['Readmission Rate %']:.1f}%", "target 10%"),
         ("Avg OPD wait", f"{K['avg_wait_min']:.1f} min", "completed visits")]
fig = plt.figure(figsize=(14, 9.2), dpi=150, facecolor="white")
fig.text(0.03, 0.965, "CareWell Hospitals: 2025 operations dashboard", fontsize=18, fontweight="bold", color=NAVY, va="top")
fig.text(0.03, 0.925, "8 hospitals · Jan 2024 - Dec 2025 · synthetic data · No-show rate not shown: the appointments extract is incomplete",
         fontsize=9.5, color=GREY, va="top")
for i, (label, val, sub) in enumerate(cards):
    x = 0.03 + i * 0.1625
    fig.patches.append(plt.Rectangle((x, 0.79), 0.15, 0.095, transform=fig.transFigure, facecolor=LIGHT, edgecolor="#D5DEE8"))
    fig.text(x + 0.008, 0.872, label.upper(), fontsize=7.5, color=GREY, va="top", fontweight="bold")
    fig.text(x + 0.008, 0.848, val, fontsize=16, color=NAVY, va="top", fontweight="bold")
    fig.text(x + 0.008, 0.805, sub, fontsize=7.5, color=TEAL, va="top")
gs = fig.add_gridspec(2, 3, left=0.06, right=0.97, top=0.73, bottom=0.07, hspace=0.42, wspace=0.55)
for pos, fn in ((gs[0, 0:2], revenue), (gs[0, 2], hospitals), (gs[1, 0], saturday), (gs[1, 1], readmit), (gs[1, 2], claims)):
    fn(fig.add_subplot(pos))
fig.savefig(OUT / "dashboard.png"); plt.close(fig)
print("wrote", sorted(p.name for p in OUT.glob("*.png")))
