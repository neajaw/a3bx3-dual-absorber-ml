"""Collect SCAPS .iv results into one CSV.

Usage:  python scaps/parse_iv.py <folder with .iv files> [output.csv]
Default output: data/results.csv. Status is ok / incomplete (no IV parameters) / missing (no file).
Devices whose Voc is within 0.02 V of the sweep limit (1.8 V) are marked voc_at_limit.
"""
import csv, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = {"Voc": "Voc_V", "Jsc": "Jsc_mAcm2", "FF": "FF_pct", "eta": "PCE_pct"}
V_LIMIT = 1.8


def read_iv(path):
    vals = {}
    with open(path, errors="ignore") as f:
        for line in f:
            m = re.match(r"\s*(Voc|Jsc|FF|eta)\s*=\s*([-+0-9.eE]+)", line)
            if m:
                vals[KEYS[m.group(1)]] = float(m.group(2))
    return vals


def main(iv_dir, out):
    rows = list(csv.DictReader(open(ROOT / "data" / "combinations.csv")))
    n_ok = 0
    for r in rows:
        p = os.path.join(iv_dir, r["file"][:-4] + ".iv")
        v = read_iv(p) if os.path.exists(p) else {}
        for k in KEYS.values():
            r[k] = v.get(k, "")
        if not os.path.exists(p):
            r["status"] = "missing"
        elif len(v) < 4:
            r["status"] = "incomplete"
        elif v["Voc_V"] >= V_LIMIT - 0.02:
            r["status"] = "voc_at_limit"
        else:
            r["status"] = "ok"
        n_ok += r["status"] == "ok"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"{n_ok} of {len(rows)} devices have complete results -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ROOT / "data" / "results.csv")
