"""Scenario construction (locked config). Weather: PVGIS monthly ratios + renewables.ninja.
LCA set v2 (locked 2026-10-27): absolute min/mode/max per parameter from data/lca_ranges_final_2026-10-27.xlsx, split log-triangular (mode = median), Latin hypercube.
LCA set legacy: IPCC AR5 ratios relative to the dataset value (first Gate 2 runs)."""
import numpy as np, pandas as pd, openpyxl, os
from scipy.stats import qmc

CONFIG = dict(
    seed_train=20261021, seed_test=20261022,
    train_years=list(range(2005, 2018)), test_years=list(range(2018, 2024)),
    n_lca_train=50, n_lca_test=100,
    pv_file={'Ireland': 'data/weather/pvgis_cork_51.90_-8.47_iopt.csv',
             'Andalusia': 'data/weather/pvgis_seville_37.39_-5.98_iopt.csv'},
    # IPCC AR5 WG3 Annex III Table A.III.2 (gCO2eq/kWh): (min, median, max) -> factors relative to median
    wind_file='data/weather/ninja_wind_monthly_CF_2005_2023.csv',   # renewables.ninja current fleet, MERRA-2, monthly mean CF
    wind_cols={'Ireland': {'Wind potential': 'IE_onshore:NATIONAL', 'Wind potential offshore': 'IE_offshore:NATIONAL'},
               'Andalusia': {'Wind potential': 'ES_onshore:ES61'}},
    lca_ipcc={'PV plant': (18, 48, 180), 'Wind turbine': (7, 11, 56),
              'Wind turbine offshore': (8, 12, 35), 'Combustion': (130, 230, 420)},
)


def pv_ratios(region):
    d = pd.read_csv(CONFIG['pv_file'][region], comment='#', index_col=0)
    return d / d.mean(axis=0)            # year x month, mean over all 19 years = 1


def wind_ratios(region):
    d = pd.read_csv(CONFIG['wind_file'])
    out = {}
    for res_name, col in CONFIG['wind_cols'][region].items():
        p = d.pivot(index='year', columns='month', values=col)
        out[res_name] = p / p.mean(axis=0)
    return out


def lca_factors(n, seed, width=1.0):
    """split log-triangular: median exactly 1 (IPCC median), bounds at IPCC min/max, density peaks at the median.
    Lower half: ln f on [a,0], upper half on [0,b], a=ln(min/med), b=ln(max/med); width scales a,b (0.5 = half range)."""
    techs = list(CONFIG['lca_ipcc'])
    u = qmc.LatinHypercube(d=len(techs), seed=seed).random(n)
    out = []
    for row in u:
        f = {}
        for t, p in zip(techs, row):
            lo, med, hi = CONFIG['lca_ipcc'][t]
            a, b = width * np.log(lo / med), width * np.log(hi / med)
            x = a - a * np.sqrt(p / 0.5) if p < 0.5 else b - b * np.sqrt(1 - (p - 0.5) / 0.5)
            f[t] = float(np.exp(x))
        out.append(f)
    return out


def scenarios(region, split='train', n_lca=None, width=1.0, mode='full', wind=True, lcaset='v2'):
    """mode: 'full' (weather x LCA), 'weather' (LCA at median), 'lca' (weather at multi-year mean)"""
    years = CONFIG['train_years'] if split == 'train' else CONFIG['test_years']
    n = n_lca or (CONFIG['n_lca_train'] if split == 'train' else CONFIG['n_lca_test'])
    seed = CONFIG['seed_train'] if split == 'train' else CONFIG['seed_test']
    pv = pv_ratios(region); wd = wind_ratios(region) if wind else {}
    if lcaset in ('v2', 'v2wide'):
        wd_ = lcaset == 'v2wide'
        lca = lca_draws(region, n, seed, width, wd_) if mode != 'weather' else [lca_nominal(region, wd_)]
    else:
        lca = lca_factors(n, seed, width) if mode != 'weather' else [{}]
    if mode == 'lca':
        years = [None]
    out = []
    for y in years:
        am = {} if y is None else {'Solar potential': pv.loc[y].values, **{r: w.loc[y].values for r, w in wd.items()}}
        # the same weather ratio scales what an installed plant can produce in that month (capacity factor)
        tech_of = {'Solar potential': 'PV plant', 'Wind potential': 'Wind turbine', 'Wind potential offshore': 'Wind turbine offshore'}
        cm = {tech_of[r]: v for r, v in am.items()}
        if lcaset in ('v2', 'v2wide'):
            out += [dict(year=y, draw=i, avail_mult=am, cap_mult=cm, ef_mult={}, ef_abs=f[0], tmult=f[1]) for i, f in enumerate(lca)]
        else:
            out += [dict(year=y, draw=i, avail_mult=am, cap_mult=cm, ef_mult=f) for i, f in enumerate(lca)]
    return out


# ---------------------------------------------------------------- LCA set v2 (locked ranges)
LCA_XLSX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'lca_ranges_final_2026-10-27.xlsx')
# template row id -> model key ('_transport' = kg CO2eq/(t.km), applied as multiplier on the dataset transport GWP)
ROW2KEY = {1: 'Gasification', 2: '_transport', 3: 'Combustion', '4-AND': 'PV plant', '4-IE': 'PV plant', 5: 'Wind turbine',
           6: 'Wind turbine offshore', 7: 'Anaerobic digestion', 8: 'Membrane', 9: 'Steam reforming', 10: 'Dry reforming',
           11: 'Pelletisation', '12-1': 'Alk electrolysis', '12-2': 'PEM electrolysis'}
PV_ROW = {'Andalusia': '4-AND', 'Ireland': '4-IE'}
TRANSPORT_REF = 0.106       # dataset central value, kg CO2eq/(t.km) (template column current_value_dataset)


AR5_WIDE = {'PV plant': (0.018, 0.048, 0.180), 'Wind turbine': (0.007, 0.011, 0.056), 'Wind turbine offshore': (0.008, 0.012, 0.035)}
# Revision 1: one-sided stress test. H2_PVCAP=<kg CO2e/kWh> replaces the upper bound (0.180) of the regime-B photovoltaic range; minimum and median unchanged.
if os.environ.get('H2_PVCAP'):
    AR5_WIDE['PV plant'] = (0.018, 0.048, float(os.environ['H2_PVCAP']))


def lca_table(region, wide=False):
    """{model key: (min, mode, max)} for a region, read from the locked workbook."""
    ws = openpyxl.load_workbook(LCA_XLSX, data_only=True).active
    t = {}
    for r in range(2, ws.max_row + 1):
        rid = ws.cell(r, 1).value
        if rid not in ROW2KEY: continue
        if rid in ('4-AND', '4-IE') and rid != PV_ROW[region]: continue
        t[ROW2KEY[rid]] = (float(ws.cell(r, 7).value), float(ws.cell(r, 8).value), float(ws.cell(r, 9).value))
    if wide:                       # sensitivity: IPCC AR5 ranges for PV and wind (older, wider)
        t.update({k: v for k, v in AR5_WIDE.items() if k in t})
    return t


def _split(p, lo, mode, hi, width):
    a, b = width * np.log(lo / mode), width * np.log(hi / mode)
    x = a - a * np.sqrt(p / 0.5) if p < 0.5 else b - b * np.sqrt(1 - (p - 0.5) / 0.5)
    return float(mode * np.exp(x))


def to_model(vals):
    """{key: value} -> (ef_abs dict for Opts, transport multiplier)"""
    ef = {k: v for k, v in vals.items() if k != '_transport'}
    return ef, vals.get('_transport', TRANSPORT_REF) / TRANSPORT_REF


def lca_nominal(region, wide=False):
    return to_model({k: v[1] for k, v in lca_table(region, wide).items()})


CORR_RENEW = False   # sensitivity: comonotonic sampling of PV / onshore / offshore wind GWP (same quantile in a draw)
RENEW_KEYS = ('PV plant', 'Wind turbine', 'Wind turbine offshore')


def lca_draws(region, n, seed, width=1.0, wide=False):
    tab = lca_table(region, wide); keys = list(tab)
    u = qmc.LatinHypercube(d=len(keys), seed=seed).random(n)
    if CORR_RENEW:
        idx = [i for i, k in enumerate(keys) if k in RENEW_KEYS]
        if idx: u[:, idx] = u[:, [idx[0]]]
    return [to_model({k: _split(p, *tab[k], width) for k, p in zip(keys, row)}) for row in u]
