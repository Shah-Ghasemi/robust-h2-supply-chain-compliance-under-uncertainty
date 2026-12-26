"""Revision 1: one-sided stress test of the regime-B photovoltaic range (reviewer 1; editorial office).
The upper bound of the regime-B photovoltaic range (IPCC AR5, 0.180 kg CO2e/kWh) is replaced by a lower cap; minimum (0.018) and median (0.048) are unchanged,
all other factors and the weather scenarios are the same as in the main analysis (same Latin-hypercube uniforms, so cases are paired).
For each case: (1) compliance-robust design re-optimised on the training set, (2) nominal, demand-robust and new compliance-robust designs evaluated on the test set,
(3) every test scenario classified as coverable / demand-driven / emission-driven uncoverable.
Usage: python scripts/run_pvcap.py <Region> <Tech> <cap> [workers]      e.g.  python scripts/run_pvcap.py Andalusia ElecH 0.080 3
Solver: HiGHS by default; set H2_SOLVER=gurobi (Windows PowerShell: $env:H2_SOLVER='gurobi') for Gurobi.
Output: results/pvcap/<Region>_<Tech>_cap<cap>.json and *_<design>_test.csv, *_decomp_test.csv. Restart resumes (a finished case is skipped).
Caps used: 0.180 (regime B, already in results/m2), 0.100, 0.080, 0.063 (Andalusia; IEA PVPS 2016 system, 107 g/kWh at 882 kWh/kWp, scaled to 1503 kWh/kWp)
and 0.116 (Ireland; same system scaled to 811 kWh/kWp)."""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, json
os.chdir(ROOT)
region, tech, cap = sys.argv[1], sys.argv[2], sys.argv[3]
workers = int(sys.argv[4]) if len(sys.argv) > 4 else 2
os.environ['H2_PVCAP'] = cap                      # must be set before scenarios is imported (also inherited by the worker processes)
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
import m1, m2, oos, scenarios as S, gate2 as G
SKW = {'solver': 'gurobi'} if os.environ.get('H2_SOLVER') == 'gurobi' else {}
TAG = f'{region}_{tech}_cap{cap}'

def work(i):
    sc = S.scenarios(region, 'test', n_lca=100, mode='full', lcaset='v2wide')[i]
    data = m1.load_region(G.DATA, G.SHEET[region])
    return dict(i=i, year=sc['year'], draw=sc['draw'], both_ok=bool(m2.coverable(data, tech, sc, True, **SKW)))

if __name__ == '__main__':
    os.makedirs('results/pvcap', exist_ok=True)
    out = f'results/pvcap/{TAG}.json'
    if os.path.exists(out) and json.load(open(out))['m2']['status'].startswith('converged'): print('done already', TAG); sys.exit()
    assert abs(S.AR5_WIDE['PV plant'][2] - float(cap)) < 1e-12, 'cap not applied'
    res, _ = m2.run(region, tech, comply=True, lcaset='v2wide', time_limit=(7200 if SKW else 1800), mip_gap=0.002, **SKW)
    print(TAG, res['status'], res['cost_nominal_per_kg'], 'uncoverable (train)', res['n_uncoverable'], flush=True)
    data = m1.load_region(G.DATA, G.SHEET[region]); test = S.scenarios(region, 'test', n_lca=100, mode='full', lcaset='v2wide')
    designs = {'nominal': G.nominal_design(region, tech, nominal='v2', lcaset='v2wide')[0]}
    dj = f'results/m2/{region}_{tech}_demand_v2wide.json'
    if os.path.exists(dj): designs['demand-robust'] = json.load(open(dj))['design']
    if res['status'].startswith('converged'): designs['comply(new)'] = res['design']
    summ = []
    for name, d in designs.items():
        dt = m2.evaluate_all(d, data, tech, test)
        dt.to_csv(f'results/pvcap/{TAG}_{name.split("(")[0]}_test.csv', index=False)
        summ.append(oos.summarize(dt, dict(design=name, cost_expected=float(dt.cost_per_kg.mean()))))
        print('  ', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in summ[-1].items()}, flush=True)
    # classification of the test scenarios (demand-only coverability depends on the year only)
    dem_ok = {y: bool(m2.coverable(data, tech, next(s for s in test if s['year'] == y), False, **SKW)) for y in sorted({s['year'] for s in test})}
    with ProcessPoolExecutor(workers) as ex: rows = list(ex.map(work, range(len(test))))
    dec = pd.DataFrame(rows); dec['demand_ok'] = dec.year.map(dem_ok)
    dec['cause'] = ['coverable' if b else ('demand' if not d else 'emission') for b, d in zip(dec.both_ok, dec.demand_ok)]
    dec.to_csv(f'results/pvcap/{TAG}_decomp_test.csv', index=False)
    print(dec.cause.value_counts().to_dict(), flush=True)
    json.dump(dict(region=region, tech=tech, pv_cap=float(cap), solver=('gurobi' if SKW else 'highs'), m2=res, test=summ,
                   test_causes=dec.cause.value_counts().to_dict()), open(out, 'w'), indent=1, default=float)
