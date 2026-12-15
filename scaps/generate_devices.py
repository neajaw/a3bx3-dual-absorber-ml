"""Generate SCAPS-1D .def and .material files for every dual-absorber device.

Reads   data/absorbers.csv, data/transport_layers.csv
Writes  scaps/generated/def/{aligned,other}/*.def
        scaps/generated/material/*.material
        data/combinations.csv  (every device with band offsets and pre-screen result)

File format copied from SCAPS 3.3.02 definition files (SI units).
Structure, left (back) to right (front, illuminated):  Au | HTL | bottom | top | ETL | front contact

Usage:  python scaps/generate_devices.py
"""
import csv, itertools, os, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scaps" / "generated"

# ---- uniform assumptions (see docs/methods.md) ----
ABS_EPS, ABS_MU = 7.0, 20.0          # absorber permittivity, mobility (cm2/Vs)  -- placeholders
ABS_NA, ABS_NT = 1e16, 1e14          # absorber acceptor density, bulk defect density (cm-3)
T_TOP, T_BOT = 0.4, 0.8              # absorber thicknesses (um)
KRAD = 1e-11                         # radiative coefficient (cm3/s), absorbers only
VTH, TL_NT = 1e7, 1e15               # thermal velocity (cm/s); transport-layer defect density (cm-3)
WINDOW = (-0.3, 0.4)                 # band-offset pre-screen window (eV)


def read_csv(name):
    with open(ROOT / "data" / name, newline="") as f:
        return list(csv.DictReader(f))


def dos(m_eff):
    """Effective density of states at 300 K (cm-3) from an effective mass in units of m0."""
    return 2.509e19 * m_eff ** 1.5


ABS = {r["absorber"]: dict(Eg=float(r["Eg_eV"]), chi=float(r["chi_eV"]), eps=ABS_EPS,
                           Nc=dos(float(r["me"])), Nv=dos(float(r["mh"])), mun=ABS_MU, mup=ABS_MU, krad=KRAD)
       for r in read_csv("absorbers.csv")}
TL = {r["layer"]: dict(role=r["role"], Eg=float(r["Eg_eV"]), chi=float(r["chi_eV"]), eps=float(r["eps"]),
                       Nc=float(r["Nc_cm-3"]), Nv=float(r["Nv_cm-3"]), mun=float(r["mu_n_cm2Vs"]),
                       mup=float(r["mu_p_cm2Vs"]), dop=float(r["doping_cm-3"]), d=float(r["thickness_um"]),
                       krad=0, sources=r["sources"], note=r["agreement"])
      for r in read_csv("transport_layers.csv")}
ETL = {k: v for k, v in TL.items() if v["role"] == "ETL"}
HTL = {k: v for k, v in TL.items() if v["role"] == "HTL"}


# ---- SCAPS text blocks ----
def row(label, val, unit, fmt="e"):
    if fmt == "f":
        v, o = f"{val:12.6f}", f"{1.0:12.6f}"
    else:
        v, o = f" {val:.6e}", " 1.000000e+00"
    return f"{label} :\t{v}\t{v}\t{v}\t{o}\t{o}\t{v}\t{v}\t 0\t 2\t[{unit}]"


def vth(label, val):
    v, o = f" {val:.3e}", " 1.000e+00"
    return f"{label} :\t{v}\t{v}\t{v}\t{o}\t{o}\t{v}\t{v}\t 0\t 2\t[m/s]"


def mass(label):
    v = " 1.000000e+00"
    return f"{label} :\t{v}\t{v}\t{v}\t{v}\t{v}\t{v}\t{v}\t 0\t 0\t[-]"


def zero_row(label, val, unit):
    v, d = f" {val:.6e}", " 1.000000e+01"
    return f"{label} :\t{v}\t{v}\t{d}\t{d}\t{d}\t{v}\t{v}\t 0\t 0\t[{unit}]"


def props(m):  # m in cm units -> SI
    return [vth("v_th_n", VTH * 1e-2), vth("v_th_p", VTH * 1e-2),
            row("eps", m["eps"], "-", "f"), row("chi", m["chi"], "eV", "f"), row("Eg", m["Eg"], "eV", "f"),
            row("Nc", m["Nc"] * 1e6, "/m^3"), row("Nv", m["Nv"] * 1e6, "/m^3"),
            row("mu_n", m["mun"] * 1e-4, "m^2/Vs"), row("mu_p", m["mup"] * 1e-4, "m^2/Vs"),
            "Tunneling in layer: 0 (0: no tunneling, 1: with tunneling)",
            mass("Relative electron mass"), mass("Relative hole mass"),
            zero_row("K_rad", m["krad"] * 1e-6, "m^3/s"), zero_row("c_n_auger", 0, "m^6/s"), zero_row("c_p_auger", 0, "m^6/s")]


def optics(Eg):
    lam = 1239.84 / Eg
    return [f"absorption grading :\t{lam:8.2f}\t{lam:8.2f}\t  250.00\t  250.00\t    0.00\t    1.20\t    1.20\t 0\t 0\t[nm]",
            "absorptionmodel pure A material (y=0) : coefficients A and B",
            "A : 1.000e+07 [/(m*sqrt(eV))]", "B : 0.000e+00 [sqrt(eV)/m]",
            "absorption pure B material (y=1), model : coefficients A and B",
            "pure B material (y=1), A : 1.000e+07 [/(m*sqrt(eV))]", "pure B material (y=1), B : 0.000e+00 [sqrt(eV)/m]"]


def defect(Nt_cm):
    N = Nt_cm * 1e6
    return ["srhrecombination", "", "type : neutral ( 1 level(s) )", "energy distribution : single",
            "Reference for defect energy :  1 ; 0 = above EV (SCAPS<2.7); 1 = above Ei; 2 = below EC",
            "Ekar :  0.1000 [eV]",
            f"Nt(uniform) :\t {N:.6e}\t {N:.6e}\t {N:.6e}\t 1.000000e+00\t 1.000000e+00\t {N:.6e}\t {N:.6e}\t 0\t 2\t[/m^3]",
            "profile : homogenous", "Lkar : 1.000e+00 [m]", f"Nleft : {N:.3e} [/m^3]", f"Nright : {N:.3e} [/m^3]",
            "leveltype : neutral\t", "sigma_n : 1.000e-19\t[m^2]", "sigma_p : 1.000e-19\t[m^2]", "Et :   0.000\t[eV]"]


def layer(name, d_um, m, NA, ND, Nt):
    L = ["layer", "", f"name : {name}", f"d : {d_um * 1e-6:.3e} [m]",
         "composition grading :\t  0.00000\t  1.00000\t  0.00000\t  0.00000\t  0.00000\t  0.00000\t  0.00000\t 0\t 1\t[-]"]
    L += props(m) + [row("Na(uniform)", NA * 1e6, "/m^3"), row("Nd(uniform)", ND * 1e6, "/m^3")]
    return L + optics(m["Eg"]) + [""] + defect(Nt)


IFACE = ["", "interface properties", "", "interfacename : ", "Intraband tunneling : 0 (0: no tunneling, 1: with tunneling)",
         "Relative electron mass :  1.00e+00", "Relative hole mass :  1.00e+00", "", ""]
HDR = "> SCAPS 3.3.02 ELIS-UGent: Version scaps3302.exe, dated 28-08-2015, 11:48:47 Problem definition file"


def contact(name, sn, sp):
    return [name, "", "flatband : 1 (1: flatband contact imposed; 0: fixed Phi_m value)",
            "recalculate : 1 (1 = do or 0 = do not recalculate phi_m to set flatband in each batch step)",
            f"Sn : {sn} [m/s]", f"Sp : {sp} [m/s]", "Tunneling to contact: 0 (0: no tunneling, 1: with tunneling)",
            "Relative electron mass :  1.00e+00", "Relative hole mass :  1.00e+00", "", ""]


def write_def(path, top, bot, etl, htl):
    h, e = HTL[htl], ETL[etl]
    L = [HDR, "> A3BX3 dual-absorber screen (generated by scaps/generate_devices.py)",
         f"> structure (left=back to right=front, light from right): Au | {htl} | {bot} | {top} | {etl} | front contact",
         "> absorber eps, mobilities, absorption model and defects are uniform assumptions; see docs/methods.md", ">",
         "convergence", "", "recalculate mesh :  0 (0: fixed mesh, 1: adaptive mesh)", "", ""]
    L += contact("back contact", " 1.000e+03", " 1.000e+05")
    L += layer(htl, h["d"], h, h["dop"], 0, TL_NT) + IFACE
    L += layer(bot + "_bottom", T_BOT, ABS[bot], ABS_NA, 0, ABS_NT) + IFACE
    L += layer(top + "_top", T_TOP, ABS[top], ABS_NA, 0, ABS_NT) + IFACE
    L += layer(etl, e["d"], e, 0, e["dop"], TL_NT) + ["", ""]
    L += contact("front contact", "1.000e+05", "1.000e+03")
    L += ["working point", "", "illuminated from : right", "internal Rfront :   0.00000000", "internal Tfront :  1.0000e+00",
          "voltage V applied to : -1 (+1: right contact; -1: left contact)",
          "cell reference system :  1 (1: as a consumer (consumed power = +VJ; 0: as a generator (generated power = +VJ) )", ""]
    with open(path, "w", newline="\r\n") as f:
        f.write("\n".join(L))


def write_material(path, name, m, comments):
    L = ["> SCAPS 3.3.02 ELIS-UGent: Version scaps3302.exe, dated 28-08-2015, 11:48:47", "> SCAPS Material parameters file"]
    L += ["> " + c for c in comments] + [">", "", f"material name : {name}"] + props(m) + optics(m["Eg"]) + [""]
    with open(path, "w", newline="\r\n") as f:
        f.write("\n".join(L))


def inside(x):
    return WINDOW[0] <= x <= WINDOW[1]


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    for d in ["def/aligned", "def/other", "material"]:
        (OUT / d).mkdir(parents=True)
    for n, m in ABS.items():
        write_material(OUT / "material" / f"{n}.material", n, m,
                       ["Eg and effective masses from data/absorbers.csv; chi is an electronegativity estimate",
                        "eps, mobilities and absorption are uniform assumptions (docs/methods.md)"])
    for n, t in TL.items():
        write_material(OUT / "material" / f"{n}.material", n, t, ["Sources: " + t["sources"], t["note"]])

    rows, n_pass = [], 0
    for top, bot in itertools.permutations(ABS, 2):
        if ABS[top]["Eg"] <= ABS[bot]["Eg"]:
            continue  # wider gap always on top
        for etl, htl in itertools.product(ETL, HTL):
            t, b, e, h = ABS[top], ABS[bot], ETL[etl], HTL[htl]
            cbo_etl = t["chi"] - e["chi"]                       # >0: spike for electrons into ETL
            cbo_abs = b["chi"] - t["chi"]                       # >0: barrier for electrons bottom -> top
            vbo_abs = (b["chi"] + b["Eg"]) - (t["chi"] + t["Eg"])  # >0: barrier for holes top -> bottom
            vbo_htl = (h["chi"] + h["Eg"]) - (b["chi"] + b["Eg"])  # >0: barrier for holes into HTL
            ok = all(map(inside, [cbo_etl, cbo_abs, vbo_abs, vbo_htl]))
            n_pass += ok
            fn = f"{top}_{bot}_{etl}_{htl}.def"
            write_def(OUT / "def" / ("aligned" if ok else "other") / fn, top, bot, etl, htl)
            rows.append([fn, top, bot, etl, htl, t["Eg"], b["Eg"], round(cbo_etl, 2), round(cbo_abs, 2),
                         round(vbo_abs, 2), round(vbo_htl, 2), "pass" if ok else "fail"])
    with open(ROOT / "data" / "combinations.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "top_absorber", "bottom_absorber", "ETL", "HTL", "Eg_top_eV", "Eg_bottom_eV", "CBO_ETL_top_eV",
                    "CBO_top_bottom_eV", "VBO_top_bottom_eV", "VBO_bottom_HTL_eV", "alignment_prescreen"])
        w.writerows(rows)
    print(f"{len(rows)} devices ({n_pass} pass the pre-screen) -> {OUT}")


if __name__ == "__main__":
    main()
