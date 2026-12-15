"""Write SCAPS-1D script files that run every generated device.

Usage:  python scaps/make_batch_scripts.py           all devices, 0-1.4 V action list (A3BX3_iv.act)
        python scaps/make_batch_scripts.py --wide    rerun only devices whose curve was cut off
                                                     (Voc >= 1.38 V in data/results.csv), 0-1.8 V
                                                     action list (A3BX3_iv_wide.act)
Writes scaps/generated/scripts/*.script. Copy them to <SCAPS>/script and the .def files to <SCAPS>/def.
"""
import csv, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scaps" / "generated" / "scripts"
ACT = "A3BX3_iv_wide.act" if "--wide" in sys.argv else "A3BX3_iv.act"


def write(name, files):
    L = ["set errorhandling.appendtofile A3BX3_errors.log", f"load actionlistfile {ACT}"]
    for f in files:
        L += [f"load definitionfile {f}", "calculate", f"save results.iv {f[:-4]}.iv", "clear simulations"]
    with open(OUT / name, "w", newline="\r\n") as f:
        f.write("\n".join(L) + "\n")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if "--wide" in sys.argv:
        res = list(csv.DictReader(open(ROOT / "data" / "results.csv")))
        cut = [r["file"] for r in res if r["Voc_V"] and float(r["Voc_V"]) >= 1.38 and not r["top_absorber"].startswith("Ba")]
        write("run_rerun_wide.script", cut)
        print(f"{len(cut)} cut-off devices -> {OUT / 'run_rerun_wide.script'}")
        return
    rows = list(csv.DictReader(open(ROOT / "data" / "combinations.csv")))
    aligned = [r["file"] for r in rows if r["alignment_prescreen"] == "pass"]
    other = [r["file"] for r in rows if r["alignment_prescreen"] == "fail"]
    write("run_aligned.script", aligned)
    for i in range(0, len(other), 1000):
        write(f"run_other_{i // 1000 + 1}.script", other[i:i + 1000])
    write("run_test.script", aligned[:3])
    print(f"{len(aligned)} aligned + {len(other)} other devices -> {OUT}")


if __name__ == "__main__":
    main()
