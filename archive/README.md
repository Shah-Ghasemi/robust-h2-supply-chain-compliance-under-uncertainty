# Results

All files were produced by the scripts in `scripts/` (see the main README) and are the values reported in the paper.
Naming: `<Region>_<Tech>_<design>_<lcaset>`, with `Tech` = `ElecH` (electrolysis only) or `AllTech` (all technologies),
`design` = `nominal`, `demand` (demand-robust) or `comply` (compliance-robust), `lcaset` = `v2` (regime A) or `v2wide` (regime B).

## Where each table and figure comes from

| Paper | Files |
|---|---|
| Table 3, Fig. 2 (design costs, prices of reliability and compliance) | `m2/*.json`: `cost_nominal_per_kg`, the design (`design`) and the cutting-plane log (`log`; its first entry is the nominal design) |
| Table 4, Fig. 3 (out-of-sample test, 600 scenarios) | `oos/*.csv` |
| Table 5, Fig. 4 (scenarios no design can serve) | `decomp/*.csv` (certified), `certify/*.csv` |
| Table 6 (width of the emission-factor ranges) | `width/*.json`, `width/*_test.csv`, `width_demand/`, `certify/width_*` |
| Sect. 4.1 (nominal designs on the training set) | `gate2_*.csv` |
| Sect. 4.5, 5.3 (RED/RFNBO accounting basis) | `red/summary.json` |
| Table S2 (capital-cost diagnostic) | `diag_waterfall_*.json` |
| Table S4 (sample size, correlated renewable factors, dataset emission coefficients) | `sens/`, `gate2_*_nomdataset.csv` |
| Table S6 (seasonal storage) | `storage/` |
| Table S7 (capital cost × 0.6) | `sens_capex/` |
| Table S9 (one-sided photovoltaic test) | `pvcap/summary_pvcap.csv` and the files per case |
| Cross-check of the all-technology regime-B design with Gurobi | `m2_gurobi/` |

## Columns

**Evaluation files** (`oos/*.csv`, `width/*_test.csv`, `pvcap/*_test.csv`, `m2/*_eval_train.csv`), one row per scenario:
`year` (weather year), `draw` (emission-factor draw), `e_per_kg` (life-cycle intensity, kg CO₂e/kg H₂),
`shortfall_t` and `short_frac` (unmet demand, t H₂ and share of annual demand), `cost_per_kg` (EUR/kg H₂).

**Classification files** (`decomp/*.csv`, `pvcap/*_decomp_test.csv`): `demand_ok` (some design meets demand), `both_ok` (some design meets demand
and the 3.0 limit), `cause` = `coverable`, `demand` (weather-driven) or `emission` (emission-driven). Files ending in `_screening.csv` hold the
first classification, before certification.

**Certification files** (`certify/*.csv`), one row per scenario the screening classified as uncoverable: `s_min_frac` (minimum unmet demand over all
designs), `e_min` (minimum intensity with demand met), `e_lb` (its proven lower bound), `s_optimal`, `e_optimal` (proven optimum),
`certified_class`. Electrolysis-only files were solved with Gurobi 13.0.3, all-technology files with HiGHS 1.15.1; `certify/crosscheck_highs/`
holds the electrolysis-only training set solved with HiGHS (same classification for all 209 scenarios).

## archive/

`archive/first_run/`: evaluations as first computed, in which 14 test evaluations (and 2 of the photovoltaic test) failed numerically (`NaN`).
`archive/resolved_evaluations/`: those evaluations solved again with unchanged settings, with HiGHS on a second platform and with Gurobi (agreement
within 2 × 10⁻⁴ kg CO₂e/kg H₂). The files in `oos/`, `width/` and `pvcap/` contain the resolved values. The code now retries a failed HiGHS
instance with Gurobi automatically (`src/m1.py`).
