# Methods

## Materials

**Absorbers.** 27 A₃BX₃ compounds were surveyed (`data/absorber_parameter_survey.csv`). The 14 with a hybrid-functional band gap and effective masses from a single source were used:

- 9 Ba compounds: HSE06+SOC band gaps and effective masses from Adhikari et al., arXiv:2604.01942 (2026).
- 5 Sr and Ca iodides: HSE06 band gaps and effective masses from arXiv:2510.19029 (2025).

Ca₃AsI₃ was excluded because its HSE06 gap (1.40 eV) conflicts with the G₀W₀ gap (2.88 eV) in the same paper.

Effective densities of states are computed from the effective masses at 300 K: N = 2.509×10¹⁹ (m*/m₀)^1.5 cm⁻³.

Electron affinities are **estimates**: the geometric mean of Pearson absolute electronegativities, (χ_A³ χ_B χ_X³)^(1/7), minus Eg/2. Values used (eV): Ca 3.07, Sr 2.87, Ba 2.68, P 5.62, As 5.30, Sb 4.85, Cl 8.30, Br 7.59, I 6.76.

**Transport layers.** Parameters for 8 ETLs (TiO₂, SnO₂, ZnO, WS₂, SnS₂, IGZO, PCBM, ZnSe) and 8 HTLs (Spiro-OMeTAD, CuI, Cu₂O, CuSCN, NiO, MoO₃, CBTS, P3HT) were taken from published SCAPS-1D studies and cross-checked against at least one other paper where possible (`data/transport_layers.csv`).

## Device model

Structure, from back to front (light enters through the ETL):

```
Au | HTL | bottom absorber (800 nm) | top absorber (400 nm) | ETL | front contact
```

The top absorber always has the wider band gap. 14 absorbers give 90 ordered pairs, × 8 ETLs × 8 HTLs = 5,760 devices.

| Parameter | Value |
|---|---|
| Absorber acceptor density | 10¹⁶ cm⁻³ |
| Absorber bulk defect | neutral, mid-gap, 10¹⁴ cm⁻³, σ = 10⁻¹⁵ cm² |
| Absorber permittivity, mobilities | 7; 20 cm²/V·s (placeholders) |
| Radiative coefficient (absorbers) | 10⁻¹¹ cm³/s |
| Absorption | SCAPS A/B model, A = 10⁵ cm⁻¹ eV⁻¹ᐟ² |
| ETL / HTL thickness | 50 nm / 100 nm (Spiro-OMeTAD 200 nm) |
| Transport-layer bulk defect | 10¹⁵ cm⁻³ |
| Contacts | flatband; back Sn 10³, Sp 10⁵ m/s; front Sn 10⁵, Sp 10³ m/s |
| Interface defects | none |
| Thermal velocity | 10⁷ cm/s |

## Simulation

SCAPS-1D 3.3.12, AM1.5G 1 sun, 300 K. Devices were run unattended with SCAPS scripts (`scaps/make_batch_scripts.py`).

- IV sweep 0–1.4 V in 0.02 V steps with "stop after Voc" for all devices.
- Devices with a Sr or Ca top absorber reach Voc above 1.4 V. The 1,940 devices whose curve was cut off were rerun with 0–1.8 V. Seven devices still reached the 1.8 V limit and are marked `voc_at_limit`.

## Band-offset pre-screen

Four offsets are computed for each device (`data/combinations.csv`); a positive value is a barrier:

- `CBO_ETL_top_eV` = χ_top − χ_ETL
- `CBO_top_bottom_eV` = χ_bottom − χ_top (electrons moving from bottom to top)
- `VBO_top_bottom_eV` = (χ+Eg)_bottom − (χ+Eg)_top (holes moving from top to bottom)
- `VBO_bottom_HTL_eV` = (χ+Eg)_HTL − (χ+Eg)_bottom (holes moving into the HTL)

The pre-screen passes a device when all four lie between −0.3 and +0.4 eV. The results show this symmetric window is too strict: downhill steps (negative values) do not hurt in this defect-free model, and the best devices fail the pre-screen.

## Machine learning

`ml/train_ml.py` predicts PCE from physical descriptors only (band gaps, electron affinities, effective masses and densities of states, transport-layer properties, band offsets), never from material names. Three models are compared: a physics baseline (ridge regression on band gaps, band offsets and their squares), a random forest and gradient boosting.

Five tests:

| Test | Held out |
|---|---|
| Random | 20% of devices, 5-fold |
| Unseen absorber | every device containing one absorber, top or bottom |
| Unseen ETL / HTL | every device with one ETL / HTL |
| Unseen halide | every device containing a Cl, Br or I absorber |

Metrics: MAE, R², Spearman rank correlation and top-20 hit rate, averaged over held-out groups. Permutation importance is computed on the full dataset.

## Known issues

- **Convergence.** 531 devices (9%) did not converge. SnO₂ fails whenever the top absorber's conduction band lies above SnO₂'s; TiO₂ and ZnO fail only at the largest cliffs with shallow-valence-band HTLs. Higher iteration counts, smaller clamping and changes to SnO₂'s band gap or doping did not help.
- **Electron affinities** are the weakest input; the Sr/Ca conclusions depend on them.
- **One device** (Ba₃PI₃ / Ba₃SbI₃ / PCBM / Cu₂O) has an S-shaped IV curve; its Voc is not meaningful.
- The unseen-halide test is unbalanced: holding out iodides removes 84% of the data, including all Sr and Ca absorbers.
