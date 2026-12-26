# The cost and limits of carbon compliance

**Robust hydrogen supply-chain design under life-cycle emission and weather uncertainty**

[![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)](requirements.txt)
[![Pyomo](https://img.shields.io/badge/model-Pyomo%20MILP-4B8BBE)](src/m1.py)
[![Solver](https://img.shields.io/badge/solver-HiGHS%20%7C%20Gurobi-orange)](#requirements)
[![Code: MIT](https://img.shields.io/badge/code-MIT-green)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data%20%26%20results-CC%20BY%204.0-lightgrey)](LICENSE-DATA.md)
[![DOI](https://img.shields.io/badge/DOI-10.5281/zenodo.25661731-blue)](#citation)

Code, inputs and results for the paper *The cost and limits of carbon compliance: robust hydrogen supply-chain design under life-cycle emission and weather uncertainty* (under review, Academia Green Energy).

The study asks what it costs to guarantee that a regional hydrogen supply chain meets the EU Taxonomy limit of **3 kg CO₂e per kg H₂**, when the life-cycle emission factors and the weather are uncertain, and when no design can meet it at all. Designs are optimized with a scenario-based robust MILP over 650 training scenarios (13 weather years × 50 emission-factor draws) and tested on 600 scenarios from six later weather years. The cost of robustness is split into a **price of reliability** (meeting demand in every weather year) and a **price of compliance** (meeting the emission limit in every coverable scenario). Scenarios that no design can serve are classified as weather-driven or emission-driven, and the classification is certified with exact optimization.

## Main results

| | Ireland | Western Andalusia |
|---|---|---|
| Price of reliability, electrolysis only | 11.7 % | 11.2 % |
| Price of compliance, current life-cycle data (regime A) | 0 | 0 |
| Price of compliance, wide IPCC ranges (regime B, stress test), electrolysis only | 3.3 % | 46.4 % |
| Price of compliance, regime B, all technologies | 0 | 17.3 % |
| Training scenarios no design can serve, regime B, electrolysis only | 0 | 207 of 650 (50 weather-, 157 emission-driven) |

<p align="center">
  <img src="figures/fig2_cost_decomposition.png" width="48%" alt="Cost decomposition">
  <img src="figures/fig4_uncoverable.png" width="48%" alt="Uncoverable scenarios">
</p>

Most of the Andalusian premium stems from the upper tail of the photovoltaic emission factor: with its maximum lowered from 0.180 to 0.080 kg CO₂e/kWh, it falls to 14.2 % ([Table S9](results/pvcap/summary_pvcap.csv)).

## Contents

```
.
├── src/                  model library
│   ├── m1.py             MILP of the supply chain (Pyomo); solver interface with HiGHS → Gurobi fallback
│   ├── scenarios.py      weather and emission-factor scenarios (Latin hypercube, fixed seeds)
│   ├── gate2.py          nominal design; evaluation of a fixed design in one scenario
│   ├── m2.py             robust design by cutting planes (demand-robust, compliance-robust)
│   └── oos.py            out-of-sample evaluation on the 600 test scenarios
├── scripts/              one script per step of the analysis (table below)
├── data/                 emission-factor ranges, PVGIS solar data; two third-party inputs to download
├── results/              all result files used in the paper (map: results/README.md)
└── figures/              Figures 1–4
```

## Requirements

- Python 3.13 (tested on Windows 11 and Linux); packages in [`requirements.txt`](requirements.txt)
- [HiGHS](https://highs.dev) 1.15.1 (installed with `highspy`), open source
- Optional: [Gurobi](https://www.gurobi.com) 13.0.3 (free academic licence). The Andalusian electrolysis-only compliance-robust design and the certification of the electrolysis-only scenarios were solved with Gurobi; HiGHS solves all other problems. Select Gurobi with the environment variable `H2_SOLVER=gurobi` (`$env:H2_SOLVER='gurobi'` in PowerShell); check the installation with `python scripts/check_gurobi.py`.

```bash
git clone https://github.com/Shah-Ghasemi/robust-h2-supply-chain-compliance-under-uncertainty.git
cd robust-h2-supply-chain-compliance-under-uncertainty
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Quick start: figures from the shipped results

No solver and no third-party data needed (a few seconds):

```bash
python scripts/make_figures.py results figures     # Figures 2–4
python scripts/make_fig1.py figures                 # Figure 1 (schematic)
```

## Full reproduction

Re-running the optimization needs two third-party inputs that are not redistributed here: the supply-chain dataset of Moreno et al. and the renewables.ninja wind capacity factors. [`data/README.md`](data/README.md) explains where to obtain them, where to put them and how to verify them (SHA-256).

All commands are run from the repository root. Every script states its arguments in its first lines and writes to `results/`. `<Region>` is `Ireland` or `Andalusia`, `<Tech>` is `ElecH` (electrolysis only) or `AllTech` (all technologies), and `v2` / `v2wide` denote emission-factor regimes A / B.

| Step | Command | Output | Paper |
|---|---|---|---|
| 1. Nominal and robust designs, all cases | `python scripts/run_all.py gurobi 4` | [`results/m2/`](results/m2), `results/gate2_*.csv` | Table 3, Fig. 2 |
| 2. Out-of-sample test, 600 scenarios | `python scripts/run_oos.py 4` | [`results/oos/`](results/oos) | Table 4, Fig. 3 |
| 3. Classify scenarios no design can serve (screening) | `python scripts/uncoverable_decomp.py <Region> <Tech> v2wide <train\|test> 4` | [`results/decomp/`](results/decomp) | Table 5 |
| 4. Certify the classification | `python scripts/certify_uncoverable.py <Region> <Tech> <train\|test> [workers]` | [`results/certify/`](results/certify); corrected `results/decomp/` | Table 5, Fig. 4, Table S5 |
| 5. Width of the emission-factor ranges | `python scripts/run_width.py 4`, `python scripts/eval_demand_width.py`, `python scripts/certify_width.py <Region> <Tech> <lcaset> <width>` | [`results/width/`](results/width), [`results/width_demand/`](results/width_demand), [`results/certify/`](results/certify) | Table 6 |
| 6. Sample size and correlated renewable factors | `python scripts/run_sens.py nlca`, `python scripts/run_sens.py corr` | [`results/sens/`](results/sens) | Sect. 4.5, Table S4 |
| 7. Seasonal storage | `python scripts/run_storage_sweep.py 4`; storage cases of steps 3–4 with `storage=30` | [`results/storage/`](results/storage) | Table 5, Table S6 |
| 8. RED/RFNBO accounting basis | `python scripts/red_basis.py` | [`results/red/`](results/red) | Sect. 4.5, 5.3 |
| 9. Capital cost: diagnostic and × 0.6 | `python scripts/diag_cost_waterfall.py <Region> <Tech>`, `python scripts/run_sens_capex.py <Region> <Tech> gurobi 0.6` | `results/diag_waterfall_*.json`, [`results/sens_capex/`](results/sens_capex) | Tables S2, S7 |
| 10. One-sided photovoltaic test | `python scripts/run_pvcap.py <Region> <Tech> <cap>`, then `python scripts/make_pvcap_summary.py` | [`results/pvcap/`](results/pvcap) | Table S9 |
| 11. Figures | `python scripts/make_figures.py results figures` | [`figures/`](figures) | Figs 2–4 |

Run times on a laptop (8 threads): a robust design takes between minutes (Ireland) and several hours (Andalusia, electrolysis only, regime B, with Gurobi); an out-of-sample evaluation takes 15–30 minutes; a certification takes minutes per set with Gurobi. `run_width.py` and the certification scripts skip work that is already finished, so they can be restarted after an interruption. Solver gaps and time limits can change low-order digits; the results in `results/` are the ones reported in the paper.

## Scenario generation

Training: weather years 2005–2017 × 50 emission-factor draws (seed 20261021). Test: 2018–2023 × 100 draws (seed 20261022). Emission factors follow split log-triangular distributions (minimum, most likely, maximum) sampled by Latin hypercube; the ranges and their sources are in [`data/lca_ranges_final_2026-10-27.xlsx`](data/lca_ranges_final_2026-10-27.xlsx) (derivation: Table S10 of the paper). Weather enters as monthly photovoltaic yield (PVGIS) and monthly wind capacity factors (renewables.ninja).

## Citation

If you use this code or the results, please cite the paper (reference to be completed on publication) and this repository:

> Ghasemi Dehcheshmeh, S., Ghadirinejad, N. and Ghadiri Nejad, M. (2026). *The cost and limits of carbon compliance: robust hydrogen supply-chain design under life-cycle emission and weather uncertainty* (code and data). Zenodo. https://doi.org/10.5281/zenodo.25661731

A machine-readable citation is in [`CITATION.cff`](CITATION.cff). Please also cite the dataset and model of Moreno et al. (see [`data/README.md`](data/README.md)) whenever you use the supply-chain data or its superstructure.

## Authors

- **Shahrokh Ghasemi Dehcheshmeh** – code, analysis (maintainer), Independent Researcher, [ORCID 0009-0009-1433-9172](https://orcid.org/0009-0009-1433-9172)
- **Nickyar Ghadirinejad** – Independent Researcher
- **Mazyar Ghadiri Nejad** – Cyprus International University, [ORCID 0000-0002-8207-2387](https://orcid.org/0000-0002-8207-2387)

## Licence

Code: [MIT](LICENSE). Emission-factor ranges, result files and figures: [CC BY 4.0](LICENSE-DATA.md). Third-party inputs keep their own licences (see `data/README.md`).

## Acknowledgements

The supply-chain superstructure and dataset are those of Moreno et al. (2026), published by the Universidad de Sevilla (idUS). Solar data: PV
