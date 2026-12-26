# Input data

Two third-party inputs are **not redistributed** in this repository. Obtain them from their sources and place them at the paths below before running the code.

| Path | What it is | Where to get it |
|---|---|---|
| `data/Optimisation_model-Data.xlsx` | Supply-chain superstructure and regional dataset (Ireland, western Andalusia) | Moreno, S., Aragón García, A., Villanueva Perales, Á. L., Alonso-Fariñas, B., & García Haro, P. (2026). Dataset of Multi-Objective Decision-Support Framework for Low-Carbon Hydrogen Supply Chains under Economic, Environmental, and Regulatory Constraints [Data set]. idUS, Universidad de Sevilla. https://doi.org/10.12795/11441/186891 – accompanies Moreno et al. (2026), SSRN preprint, https://doi.org/10.2139/ssrn.6163626. Save the downloaded workbook under this file name. |
| `data/weather/ninja_wind_monthly_CF_2005_2023.csv` | Monthly mean wind capacity factors, current fleet, MERRA-2 | renewables.ninja (https://www.renewables.ninja), country and NUTS-2 wind data for Spain and Ireland; cite Staffell & Pfenninger (2016), Energy 114, 1224–1239. Licence CC BY-NC 4.0. |

**Format of the wind file.** One row per month, 2005-01 to 2023-12 (228 rows), columns `year,month,` followed by monthly mean capacity factors named `<COUNTRY>_<onshore|offshore>:<NATIONAL|NUTS-2 code>`. The code uses `IE_onshore:NATIONAL`, `IE_offshore:NATIONAL` (Ireland) and `ES_onshore:ES61` (Andalusia). Monthly values are the means of the hourly current-fleet series.

**Checksums of the files used for the paper** (SHA-256), to verify that your copies match:

```
33ad62a47c6ac21b97bbe78f10b22c55c0d07ca7dc5d7907a592e45620c93f2b  data/Optimisation_model-Data.xlsx
cccc6aebeb3330752e0e4bfba9824fccef9e498a8cfeae180941d5bb375b202f  data/weather/ninja_wind_monthly_CF_2005_2023.csv
```

## Included inputs

- `data/weather/pvgis_cork_51.90_-8.47_iopt.csv`, `data/weather/pvgis_seville_37.39_-5.98_iopt.csv` – PVGIS 5.3 (SARAH3) monthly irradiation on an optimally inclined plane, 2005–2023; the API call and retrieval date are in each file header. Source: European Commission Joint Research Centre, PVGIS.
- `data/lca_ranges_final_2026-10-27.xlsx` – life-cycle emission-factor ranges (regime A: minimum, most likely, maximum; regime B: IPCC AR5 ranges) with sources, page or table, and boundary adjustments for every factor (our compilation; derivation summarised in Table S10 of the paper).

The result files in `results/` and the figures can be inspected and regenerated (`python scripts/make_figures.py results figures`) without the two third-party files; re-running the optimisation needs them.

To verify your copies: `sha256sum data/Optimisation_model-Data.xlsx data/weather/ninja_wind_monthly_CF_2005_2023.csv` (Linux/macOS) or `Get-FileHash <file> -Algorithm SHA256` (PowerShell).
