# Data

| File | Contents |
|---|---|
| `absorber_parameter_survey.csv` | All 27 A₃BX₃ compounds surveyed: best beyond-GGA band gap and its method, PBE gap, effective masses, Nc/Nv, electron-affinity estimate, status and sources |
| `absorbers.csv` | The 14 absorbers used in the screen |
| `transport_layers.csv` | 8 ETLs and 8 HTLs: SCAPS parameters, sources and how well sources agree |
| `combinations.csv` | All 5,760 devices with band gaps, four band offsets (eV, positive = barrier) and pre-screen result |
| `results.csv` | `combinations.csv` plus SCAPS Voc (V), Jsc (mA/cm²), FF (%), PCE (%) and status |

`status` values: `ok` (complete IV), `incomplete` (SCAPS did not converge), `voc_at_limit` (Voc reached the 1.8 V sweep limit; excluded from analysis).

Units: band gaps, electron affinities and offsets in eV; densities in cm⁻³; mobilities in cm²/V·s; thicknesses in µm.

Electron affinities of absorbers are electronegativity-based estimates, not literature values. See `../docs/methods.md`.
