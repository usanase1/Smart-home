"""
================================================================
  SMART HOME — NORMALIZATION, CORRELATION & CLASSIFICATION
  Assignment 1 — Step 9
================================================================
  This script:
  1. Loads data from smart_home.db
  2. Normalizes all sensor values to 0.0 - 1.0 range
  3. Calculates correlation between all sensors
  4. Classifies every data point into a room state label
  5. Saves enriched data to smart_home_classified.csv
  6. Produces 3 graphs:
       - Normalized multi-line time series
       - Correlation heatmap
       - Class distribution bar chart

  REQUIREMENTS:
      pip install pandas matplotlib seaborn scikit-learn

  RUN:
      python classify.py
================================================================
"""

import sqlite3
import os
import sys

try:
    import pandas as pd
    import numpy as np
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    import seaborn as sns
    from matplotlib.gridspec import GridSpec
except ImportError:
    print("❌ Missing libraries. Run:")
    print("   pip install pandas matplotlib seaborn scikit-learn")
    sys.exit(1)

DB_FILE  = "smart_home.db"
OUT_CSV  = "smart_home_classified.csv"

# ================================================================
#  STEP 1 — LOAD DATA
# ================================================================
def load_data():
    if not os.path.isfile(DB_FILE):
        print(f"❌ '{DB_FILE}' not found.")
        print("   Run: python logger.py --generate")
        sys.exit(1)

    conn = sqlite3.connect(DB_FILE)
    df   = pd.read_sql_query("SELECT * FROM sensor_data ORDER BY pc_timestamp", conn)
    conn.close()

    df["pc_timestamp"] = pd.to_datetime(df["pc_timestamp"])
    print(f"✅ Loaded {len(df):,} records")
    return df


# ================================================================
#  STEP 2 — NORMALIZATION (Min-Max → 0.0 to 1.0)
#
#  Formula: normalized = (value - min) / (max - min)
#
#  Why: Each sensor has different units and ranges.
#       Temperature: 15–40°C
#       Humidity:    20–95%RH
#       Lux:         0–1000 lux
#       Motion:      0 or 1 (already normalized)
#       LDR:         0 or 1 (already normalized)
#  Normalization puts them all on the same 0–1 scale so they
#  can be compared, plotted together, and used in classification.
# ================================================================

# Known min/max ranges for each sensor (from datasheet + environment)
NORM_RANGES = {
    "SENSOR_03_temperature_C" : (15.0,  40.0),
    "SENSOR_03_humidity_pct"  : (20.0,  95.0),
    "SENSOR_04_lux"           : (0.0,  1000.0),
    "SENSOR_01_motion"        : (0.0,    1.0),   # already binary
    "SENSOR_02_ldr_dark"      : (0.0,    1.0),   # already binary
}

def normalize(df):
    print("\n── NORMALIZATION ──────────────────────────────────")
    for col, (mn, mx) in NORM_RANGES.items():
        if col not in df.columns:
            continue
        norm_col = col + "_norm"
        df[norm_col] = (df[col] - mn) / (mx - mn)
        # Clamp to 0–1 in case of outliers
        df[norm_col] = df[norm_col].clip(0.0, 1.0)
        print(f"  {col:35s} → {norm_col}")
        print(f"    Formula : (value - {mn}) / ({mx} - {mn})")
        print(f"    Raw range in data  : {df[col].min():.2f} – {df[col].max():.2f}")
        print(f"    Norm range in data : {df[norm_col].min():.3f} – {df[norm_col].max():.3f}")
        print()
    return df


# ================================================================
#  STEP 3 — CORRELATION ANALYSIS
#
#  Pearson correlation coefficient r:
#    r =  1.0  → perfect positive correlation
#    r =  0.0  → no correlation
#    r = -1.0  → perfect negative correlation
#
#  We calculate this between all sensor pairs to understand
#  which sensors influence each other before classifying.
# ================================================================
def correlate(df):
    print("── CORRELATION ANALYSIS ───────────────────────────")

    sensor_cols = [
        "SENSOR_01_motion",
        "SENSOR_02_ldr_dark",
        "SENSOR_03_temperature_C",
        "SENSOR_03_humidity_pct",
        "SENSOR_04_lux",
        "LED_state",
        "HVAC_state"
    ]

    corr = df[sensor_cols].corr(method="pearson")

    print("\n  Correlation Matrix (Pearson r):")
    print(corr.round(3).to_string())

    print("\n  Key findings:")
    pairs = [
        ("SENSOR_03_temperature_C", "SENSOR_03_humidity_pct",  "Temp vs Humidity"),
        ("SENSOR_04_lux",           "SENSOR_02_ldr_dark",      "Lux vs LDR"),
        ("SENSOR_01_motion",        "LED_state",               "Motion vs LED"),
        ("SENSOR_03_temperature_C", "HVAC_state",              "Temp vs HVAC"),
        ("SENSOR_04_lux",           "SENSOR_01_motion",        "Lux vs Motion"),
    ]
    for a, b, label in pairs:
        if a in corr.columns and b in corr.columns:
            r = corr.loc[a, b]
            direction = "positive" if r > 0.1 else "negative" if r < -0.1 else "no"
            strength  = "strong" if abs(r) > 0.6 else "moderate" if abs(r) > 0.3 else "weak"
            print(f"    {label:30s} r={r:+.3f}  → {strength} {direction} correlation")

    return corr, sensor_cols


# ================================================================
#  STEP 4 — CLASSIFICATION
#
#  Every data point is assigned one of 5 room state labels
#  based on the combined reading of all 4 sensors.
#
#  Classes:
#    EMPTY_BRIGHT     → no motion, room is bright
#    EMPTY_DARK       → no motion, room is dark
#    OCCUPIED_COMFORT → motion, comfortable temp, enough light
#    OCCUPIED_HOT     → motion, temperature too high
#    OCCUPIED_DARK    → motion, room is dark
#
#  Classification logic (point-level rules):
#    motion == 0 AND lux > 100           → EMPTY_BRIGHT
#    motion == 0 AND lux <= 100          → EMPTY_DARK
#    motion == 1 AND temp > 28           → OCCUPIED_HOT
#    motion == 1 AND lux <= 100          → OCCUPIED_DARK
#    motion == 1 AND temp <= 28 AND lux > 100 → OCCUPIED_COMFORT
# ================================================================
def classify_row(row):
    motion = row["SENSOR_01_motion"]
    temp   = row["SENSOR_03_temperature_C"]
    lux    = row["SENSOR_04_lux"]

    if motion == 0:
        return "EMPTY_BRIGHT" if lux > 100 else "EMPTY_DARK"
    else:  # motion == 1
        if temp > 28:
            return "OCCUPIED_HOT"
        elif lux <= 100:
            return "OCCUPIED_DARK"
        else:
            return "OCCUPIED_COMFORT"


def classify(df):
    print("\n── CLASSIFICATION ─────────────────────────────────")
    df["room_class"] = df.apply(classify_row, axis=1)

    counts = df["room_class"].value_counts()
    total  = len(df)

    print(f"\n  {'Class':<22} {'Count':>8}  {'%':>6}")
    print(f"  {'-'*40}")
    for cls, cnt in counts.items():
        pct = cnt / total * 100
        print(f"  {cls:<22} {cnt:>8,}  {pct:>5.1f}%")
    print(f"  {'-'*40}")
    print(f"  {'TOTAL':<22} {total:>8,}  100.0%")
    return df


# ================================================================
#  STEP 5 — SAVE ENRICHED CSV
# ================================================================
def save_csv(df):
    cols = [
        "pc_timestamp",
        "SENSOR_01_motion",        "SENSOR_01_motion_norm",
        "SENSOR_02_ldr_dark",      "SENSOR_02_ldr_dark_norm",
        "SENSOR_03_temperature_C", "SENSOR_03_temperature_C_norm",
        "SENSOR_03_humidity_pct",  "SENSOR_03_humidity_pct_norm",
        "SENSOR_04_lux",           "SENSOR_04_lux_norm",
        "LED_state", "HVAC_state",
        "room_class"
    ]
    # Only keep columns that exist
    cols = [c for c in cols if c in df.columns]
    df[cols].to_csv(OUT_CSV, index=False)
    print(f"\n✅ Saved enriched data to '{OUT_CSV}'")
    print(f"   Columns: {', '.join(cols)}")


# ================================================================
#  STEP 6 — VISUALIZATION
#  Graph 1: Normalized time series (all sensors 0–1 scale)
#  Graph 2: Correlation heatmap
#  Graph 3: Class distribution bar chart
# ================================================================
def visualize(df, corr_matrix, sensor_cols):
    print("\n── GENERATING GRAPHS ──────────────────────────────")

    # Use a sample of max 5000 points for time series plots (performance)
    sample = df.iloc[::max(1, len(df)//5000)].copy()
    t = sample["pc_timestamp"]

    fig = plt.figure(figsize=(18, 14))
    fig.patch.set_facecolor("#0f1117")
    gs  = GridSpec(3, 2, figure=fig, hspace=0.55, wspace=0.35)

    def style_ax(ax, title, ylabel=""):
        ax.set_facecolor("#1a1d27")
        ax.set_title(title, color="white", fontsize=9, fontweight="bold", pad=7)
        ax.set_ylabel(ylabel, color="white", fontsize=8)
        ax.tick_params(colors="white", labelsize=7)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha="right", color="white")
        for spine in ax.spines.values():
            spine.set_edgecolor("#2e3250")
        ax.grid(color="#2e3250", linestyle="--", linewidth=0.4, alpha=0.6)

    # ── Graph 1: Normalized time series ──────────────────────
    ax1 = fig.add_subplot(gs[0, :])  # full width top row
    norm_cols = {
        "SENSOR_01_motion_norm"        : ("#A29BFE", "Motion (SENSOR_01)"),
        "SENSOR_02_ldr_dark_norm"      : ("#FD79A8", "LDR Dark (SENSOR_02)"),
        "SENSOR_03_temperature_C_norm" : ("#FF6B6B", "Temperature (SENSOR_03)"),
        "SENSOR_03_humidity_pct_norm"  : ("#4ECDC4", "Humidity (SENSOR_03)"),
        "SENSOR_04_lux_norm"           : ("#FFE66D", "Lux (SENSOR_04)"),
    }
    for col, (color, label) in norm_cols.items():
        if col in sample.columns:
            ax1.plot(t, sample[col], color=color, linewidth=0.7,
                     label=label, alpha=0.9)
    style_ax(ax1, "All 4 Sensors — Normalized to 0.0–1.0 Scale (Min-Max)", "Normalized Value (0–1)")
    ax1.set_ylim(-0.05, 1.1)
    ax1.legend(loc="upper right", fontsize=7, facecolor="#1a1d27",
               labelcolor="white", framealpha=0.8, ncol=3)

    # ── Graph 2: Correlation heatmap ──────────────────────────
    ax2 = fig.add_subplot(gs[1, 0])
    ax2.set_facecolor("#1a1d27")
    short_labels = ["Motion", "LDR", "Temp", "Humidity", "Lux", "LED", "HVAC"]
    corr_data = corr_matrix.values

    im = ax2.imshow(corr_data, cmap="RdYlGn", vmin=-1, vmax=1, aspect="auto")
    ax2.set_xticks(range(len(short_labels)))
    ax2.set_yticks(range(len(short_labels)))
    ax2.set_xticklabels(short_labels, color="white", fontsize=7, rotation=45, ha="right")
    ax2.set_yticklabels(short_labels, color="white", fontsize=7)
    ax2.set_title("Sensor Correlation Matrix\n(Pearson r: green=positive, red=negative)",
                  color="white", fontsize=9, fontweight="bold", pad=7)

    # Add r values as text in each cell
    for i in range(len(short_labels)):
        for j in range(len(short_labels)):
            val = corr_data[i, j]
            ax2.text(j, i, f"{val:.2f}", ha="center", va="center",
                     color="black" if abs(val) > 0.5 else "white", fontsize=6)

    plt.colorbar(im, ax=ax2, fraction=0.046, pad=0.04).ax.tick_params(colors="white")

    # ── Graph 3: Class distribution ───────────────────────────
    ax3 = fig.add_subplot(gs[1, 1])
    ax3.set_facecolor("#1a1d27")

    class_colors = {
        "EMPTY_BRIGHT"    : "#FFE66D",
        "EMPTY_DARK"      : "#636e72",
        "OCCUPIED_COMFORT": "#00B894",
        "OCCUPIED_HOT"    : "#FF6B6B",
        "OCCUPIED_DARK"   : "#6C5CE7",
    }
    counts = df["room_class"].value_counts()
    bars   = ax3.bar(counts.index,
                     counts.values,
                     color=[class_colors.get(c, "#white") for c in counts.index],
                     edgecolor="#0f1117", linewidth=0.5)

    ax3.set_title("Room State Classification\nDistribution of all data points",
                  color="white", fontsize=9, fontweight="bold", pad=7)
    ax3.set_ylabel("Number of Records", color="white", fontsize=8)
    ax3.tick_params(colors="white", labelsize=7)
    ax3.set_xticklabels(counts.index, rotation=25, ha="right", color="white", fontsize=7)
    for spine in ax3.spines.values():
        spine.set_edgecolor("#2e3250")
    ax3.set_facecolor("#1a1d27")
    ax3.yaxis.grid(color="#2e3250", linestyle="--", linewidth=0.4)

    # Add count labels on bars
    for bar, val in zip(bars, counts.values):
        ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 100,
                 f"{val:,}", ha="center", va="bottom", color="white", fontsize=7)

    # ── Graph 4: Class over time ──────────────────────────────
    ax4 = fig.add_subplot(gs[2, :])
    ax4.set_facecolor("#1a1d27")

    class_to_num = {
        "EMPTY_DARK"      : 0,
        "EMPTY_BRIGHT"    : 1,
        "OCCUPIED_DARK"   : 2,
        "OCCUPIED_COMFORT": 3,
        "OCCUPIED_HOT"    : 4,
    }
    sample["class_num"] = sample["room_class"].map(class_to_num)
    color_list = [class_colors.get(c, "#white") for c in sample["room_class"]]

    ax4.scatter(t, sample["class_num"], c=color_list, s=0.5, alpha=0.6)
    ax4.set_facecolor("#1a1d27")
    ax4.set_yticks(list(class_to_num.values()))
    ax4.set_yticklabels(list(class_to_num.keys()), color="white", fontsize=7)
    ax4.set_title("Room State Over Time — Point-level Classification",
                  color="white", fontsize=9, fontweight="bold", pad=7)
    ax4.tick_params(colors="white", labelsize=7)
    ax4.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    plt.setp(ax4.xaxis.get_majorticklabels(), rotation=30, ha="right", color="white")
    for spine in ax4.spines.values():
        spine.set_edgecolor("#2e3250")
    ax4.grid(color="#2e3250", linestyle="--", linewidth=0.4, alpha=0.6)

    # Legend for class colors
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor=v, label=k) for k, v in class_colors.items()]
    ax4.legend(handles=legend_elements, loc="upper right", fontsize=7,
               facecolor="#1a1d27", labelcolor="white", framealpha=0.8, ncol=5)

    fig.suptitle(
        "Smart Home IoT — Normalization, Correlation & Classification\nAssignment 1",
        color="white", fontsize=13, fontweight="bold", y=0.99
    )

    plt.savefig("smart_home_classification.png", dpi=150,
                bbox_inches="tight", facecolor="#0f1117")
    print("  ✅ Graph saved: smart_home_classification.png")
    plt.show()


# ================================================================
#  MAIN
# ================================================================
if __name__ == "__main__":
    print("=" * 56)
    print("  SMART HOME — CLASSIFICATION PIPELINE")
    print("  Assignment 1 — Step 9")
    print("=" * 56)

    df               = load_data()
    df               = normalize(df)
    corr_matrix, sensor_cols = correlate(df)
    df               = classify(df)
    save_csv(df)
    visualize(df, corr_matrix, sensor_cols)

    print("\n" + "=" * 56)
    print("  ALL DONE")
    print(f"  Enriched CSV : {OUT_CSV}")
    print(f"  Graph        : smart_home_classification.png")
    print("=" * 56)