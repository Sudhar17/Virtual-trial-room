
import os
from typing import Optional

try:
    import pandas as pd
except Exception:
    pd = None

# Backwards-compatible function name and signature
def suggest_fit(b, m, g, s, measurements_file: Optional[str] = None, sizechart_path: Optional[str] = "sizechart.xlsx"):
    # Load latest measurements (chest, waist, hip) from file if available
    chest = waist = hip = None
    if measurements_file and os.path.exists(measurements_file):
        try:
            with open(measurements_file, "r") as f:
                parts = f.read().strip().split()
                if len(parts) >= 3:
                    chest, waist, hip = map(float, parts[:3])
        except Exception:
            pass

    # Fallback: if no measurements available, return a generic message
    if any(v is None for v in (chest, waist, hip)):
        return "We couldn't find your measurements. Please run the measurement step first."

    # If we have a size chart and pandas, try a precise match; else, return a heuristic
    if pd is not None and sizechart_path and os.path.exists(sizechart_path):
        try:
            excel_data = pd.read_excel(sizechart_path)
            cols = ['brandid','modelid','genderid','sizeid','chestmin','chestmax','waistmin','waistmax','hipmin','hipmax']
            df = excel_data[cols].values.tolist()
            reqdata = None
            for row in df:
                if row[0:4] == [b, m, g, s]:
                    reqdata = row[4:]
                    break
            if reqdata is None:
                return "No exact size chart entry found for the selected brand/type/gender/size."

            # Compare 3 regions (chest, waist, hip) with small tolerance
            status = []
            ranges = [(reqdata[0], reqdata[1]), (reqdata[2], reqdata[3]), (reqdata[4], reqdata[5])]
            for value, (mn, mx) in zip([chest, waist, hip], ranges):
                if mn <= value <= (mx + 2):
                    status.append("ok")
                elif value < mn:
                    status.append("loose")
                else:
                    status.append("tight")

            if "tight" in status:
                return "Fit check: a bit snug in places — consider one size up."
            if "loose" in status and "tight" not in status:
                return "Fit check: slightly loose overall — consider one size down."
            return "Fit check: looks good — this size should work."
        except Exception:
            # fall through to heuristic
            pass

    # Heuristic without size chart: chest/waist/hip proportionality bands
    # These bands are illustrative. Tune per brand/model later.
    band = {
        1.0: (0.96, 1.04),  # XS
        2.0: (0.98, 1.05),  # S
        3.0: (0.99, 1.06),  # M
        4.0: (1.00, 1.07),  # L
        5.0: (1.00, 1.08),  # XL
        6.0: (1.02, 1.10),  # XXL
    }
    lo, hi = band.get(s, (0.98, 1.06))
    # crude rule: we consider the garment size's nominal chest around 100 cm; adjust by size step
    nominal = 96 + (s - 1.0) * 4.0
    flags = []
    for val in (chest, waist, hip):
        ratio = val / nominal
        if ratio < lo:
            flags.append("loose")
        elif ratio > hi:
            flags.append("tight")
        else:
            flags.append("ok")
    if "tight" in flags:
        return "Fit check (approx): likely tight — try one size up."
    if "loose" in flags and "tight" not in flags:
        return "Fit check (approx): likely loose — try one size down."
    return "Fit check (approx): looks good for this size."
