# Band alignment, not band-gap pairing: an ML-assisted SCAPS-1D screen of A₃BX₃ dual-absorber solar cells

A systematic SCAPS-1D screen of **5,760 lead-free dual-absorber devices** built from A₃BX₃ compounds (A = Ba, Sr, Ca; B = P, As, Sb; X = Cl, Br, I) with 8 electron transport layers (ETLs) and 8 hole transport layers (HTLs). Every device uses the same consistent, sourced parameters. On top of the simulations, machine-learning models are tested on how well they predict **materials they never saw in training**.

## Main findings

| Finding | Evidence |
|---|---|
| Best simulated PCE is **27.4%**: Ba₃PCl₃ (top) / Ba₃PI₃ (bottom) with ZnO and NiO | `results/summary/top_devices.csv` |
| Putting a wide-gap Sr or Ca compound on top does **not** help: median PCE is 7–15%, against 25.4% for Ba/Ba pairs | `results/summary/pairings.csv` |
| The cause is a conduction-band barrier between the absorbers. Once electrons leaving the bottom layer face a positive step, median Jsc falls from about 27–33 to 8–14 mA/cm² | `results/summary/electron_barrier.csv` |
| A valence-band barrier above about 0.55 eV at the bottom absorber / HTL interface collapses PCE (Ba/Ba devices: median about 24–25% at 0.45–0.55 eV, 11% at 0.55–0.6 eV, 2% above 0.6 eV); downhill steps cost nothing in this defect-free model | `results/summary/hole_barrier.csv` |
| ML predicts unseen ETLs and HTLs well (R² 0.91–0.97) and an unseen absorber reasonably (R² 0.81), but fails on unseen chemistry (R² −3.0 when all iodides are held out) | `results/ml/metrics.csv`, `results/ml/r2_by_split.png` |
| SCAPS failed to converge for 9% of devices, mostly SnO₂ devices with a conduction-band cliff at the ETL (only 42% of SnO₂ devices converged) | `results/summary/convergence.csv` |

Several published single-device studies of this family report 30–36% PCE. A dual absorber is still one junction, so its efficiency cannot exceed the single-junction detailed-balance limit (about 33.7%). Using hybrid-functional band gaps throughout, this screen finds a ceiling of about 27%.

![ML accuracy by held-out material](results/ml/r2_by_split.png)

## Repository layout

```
data/
  absorber_parameter_survey.csv   literature survey of all 27 A3BX3 compounds, with sources and status
  absorbers.csv                   the 14 absorbers used (HSE06 band gaps, effective masses, chi estimate)
  transport_layers.csv            8 ETLs + 8 HTLs, with sources and how well sources agree
  combinations.csv                every device: layers, band gaps, four band offsets, pre-screen result
  results.csv                     SCAPS output for every device: Voc, Jsc, FF, PCE, status
scaps/
  generate_devices.py             writes all .def and .material files (+ combinations.csv)
  make_batch_scripts.py           writes SCAPS script files that run every device unattended
  parse_iv.py                     collects SCAPS .iv files into data/results.csv
  material/                       the 30 .material files (14 absorbers, 16 transport layers)
  example_def/                    three example .def files
ml/
  train_ml.py                     random-split and leave-one-material-out tests, permutation importance
analysis/
  make_summary.py                 summary tables behind the figures
results/
  ml/                             metrics, per-group metrics, importance, top 50 devices, figures
  summary/                        tables for each finding above
docs/
  methods.md                      device model, SCAPS settings, assumptions and known issues
  reproduce.md                    step-by-step reproduction in SCAPS-1D on Windows
```

## Quick start

```bash
pip install -r requirements.txt

python scaps/generate_devices.py        # 5,760 .def files -> scaps/generated/
python scaps/make_batch_scripts.py      # SCAPS scripts   -> scaps/generated/scripts/
# run the scripts in SCAPS-1D (see docs/reproduce.md), then:
python scaps/parse_iv.py C:/Scaps3312/results
python ml/train_ml.py
python analysis/make_summary.py
```

`data/results.csv` already holds the SCAPS results used here, so the ML and analysis steps run without SCAPS.

## Important assumptions

- **Absorber electron affinities are estimates** from Pearson absolute electronegativities (±0.3 eV or worse). The barriers that rule out Sr and Ca top layers depend on them. They are the main thing to improve.
- Absorber permittivity (7), mobilities (20 cm²/V·s) and absorption (SCAPS A/B model) are uniform placeholders.
- No interface defects, series or shunt resistance, so efficiencies are upper bounds.
- Transport-layer parameters come from published SCAPS studies. Where papers disagree, `data/transport_layers.csv` says so. MoO₃ values in SCAPS papers (χ ≈ 2.3–2.5 eV) conflict with measured MoO₃.

See `docs/methods.md` for details.

## Requirements

- Python 3.9+ with pandas, numpy, scipy, scikit-learn, matplotlib
- [SCAPS-1D](https://scaps.elis.ugent.be/) 3.3.x (free for academic use) on Windows, for the simulation step only

## Citation

If you use this work, please cite it as described in `CITATION.cff`.

## License

Code: MIT (see `LICENSE`). Data and results: CC BY 4.0.
