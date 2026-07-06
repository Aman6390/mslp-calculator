import csv
import math
import streamlit as st
from pathlib import Path


def load_bar_table(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        pressure_columns = [col for col in reader.fieldnames if col != "Temp_Range_C"]
        for row in reader:
            range_text = row["Temp_Range_C"].strip()
            lower_text, upper_text = range_text.split(" - ", 1)
            rows.append({
                "lower": float(lower_text),
                "upper": float(upper_text),
                "values": {col: float(row[col]) for col in pressure_columns},
            })
    return rows


def load_correction_table(path):
    corrections = {}
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        for row in reader:
            key = round(float(row["For_SLP"]), 1)
            corrections[key] = {
                col: float(val)
                for col, val in row.items()
                if col != "For_SLP"
            }
    return corrections


def get_temp_row(bar_rows, temp):
    for row in bar_rows:
        if row["lower"] <= temp <= row["upper"]:
            return row
    return None


def calculate_mslp(bar_rows, corrections, temp, actual_slp):
    row = get_temp_row(bar_rows, temp)
    if row is None:
        raise ValueError(f"Dry bulb temperature {temp}°C is outside the table range.")

    nearest_even_slp = math.floor(actual_slp / 2) * 2
    col = str(int(nearest_even_slp))
    if col not in row["values"]:
        raise ValueError(f"Pressure column {col} not found in base table.")

    base_mslp = row["values"][col]

    next_col = str(int(nearest_even_slp + 2))
    if next_col not in row["values"]:
        raise ValueError(f"Next pressure column {next_col} not found in base table.")

    next_mslp = row["values"][next_col]
    mslp_diff = int(next_mslp - base_mslp)
    pressure_diff = round(actual_slp - nearest_even_slp, 1)

    if pressure_diff == 0.0:
        return base_mslp, base_mslp, 0.0

    if pressure_diff not in corrections:
        raise ValueError(f"Pressure remainder {pressure_diff} not found in correction table.")

    diff_col = str(mslp_diff)
    if diff_col not in corrections[pressure_diff]:
        raise ValueError(f"Slope column {diff_col} not found in correction table.")

    correction = corrections[pressure_diff][diff_col]
    final_mslp = base_mslp + correction
    return final_mslp, base_mslp, correction


# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="MSLP Calculator – Srinagar",
    page_icon="🌤️",
    layout="centered",
)

# ── Load data ─────────────────────────────────────────────────────────────────
@st.cache_data
def load_data():
    base = Path(__file__).resolve().parent
    bar_rows = load_bar_table(base / "bar_reduction_table.csv")
    corrections = load_correction_table(base / "correction table.csv")
    return bar_rows, corrections

try:
    bar_rows, corrections = load_data()
    data_ok = True
except Exception as e:
    st.error(f"Could not load CSV files: {e}")
    data_ok = False

# ── UI ────────────────────────────────────────────────────────────────────────
st.title("🌤️ MSLP Calculator")
st.caption("Srinagar Observatory — Bar Reduction Table II")
st.divider()

col1, col2 = st.columns(2)
with col1:
    temp = st.number_input(
        "Dry Bulb Temperature (°C)",
        min_value=-22.0, max_value=38.0,
        value=20.0, step=0.1, format="%.1f"
    )
with col2:
    slp = st.number_input(
        "Station Pressure (hPa)",
        min_value=816.0, max_value=866.0,
        value=840.0, step=0.1, format="%.1f"
    )

st.divider()

if st.button("Calculate MSLP", type="primary", use_container_width=True, disabled=not data_ok):
    try:
        final_mslp, base_mslp, correction = calculate_mslp(bar_rows, corrections, temp, slp)

        st.success(f"### MSLP = {final_mslp:.1f} g.p.m.")

        with st.expander("Show calculation steps"):
            nearest_even = math.floor(slp / 2) * 2
            remainder = round(slp - nearest_even, 1)
            st.markdown(f"""
| Step | Value |
|------|-------|
| Temperature row | {temp}°C |
| Nearest lower even pressure column | {int(nearest_even)} hPa |
| Base MSLP (from base table) | {base_mslp:.0f} g.p.m. |
| Pressure remainder (row in correction table) | {remainder} |
| Correction added | {correction:.0f} g.p.m. |
| **Final MSLP** | **{final_mslp:.1f} g.p.m.** |
""")
    except ValueError as e:
        st.error(str(e))

st.divider()
st.caption("India Meteorological Department · Srinagar · Lat 34°05′N, Long 74°50′E, Elev 1586.5 m")
