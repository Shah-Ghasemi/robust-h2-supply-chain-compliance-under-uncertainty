"""Seasonal-storage sensitivity (Table 5, Sect. 4.4): cyclic seasonal storage (I_0 = I_12) and Eq. 19 relaxed,
so H2 produced in one month can serve demand in a later month. Storage capex (EUR per kg H2 of working capacity,
annualised with the same CRF) is SWEPT, not taken from one source. Runs M2 (training set) and then the out-of-sample test.
Usage: python scripts/run_storage.py <Region> <Tech> <lcaset> <capex_eur_per_kg> [comply 1|0] [gurobi]"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1, m2, oos, scenarios as S, gate2 as G
region, tech, lcaset, c = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
comply = (sys.argv[5] != '0') if len(sys.argv) > 5 else False
kw = dict(cyclic=True, enforce_eq19=False, storage_capex_per_kg=c)
if len(sys.argv) > 6 and sys.argv[6] == 'gurobi': kw['solver'] = 'gurobi'   # 7th argument: gurobi (default HiGHS)
os.makedirs('results/storage', exist_ok=True)
tag = f"{region}_{tech}_{'comply' if comply else 'demand'}_{lcaset}_s{c:g}" + ('_gurobi' if kw.get('solver') == 'gurobi' else '')
res, df = m2.run(region, tech, comply=comply, lcaset=lcaset, time_limit=3600, mip_gap=0.002, **kw)
res['storage_capex_eur_per_kg'] = c
json.dump(res, open(f'results/storage/{tag}.json', 'w'), indent=1, default=float)
if df is not None: df.to_csv(f'results/storage/{tag}_eval_train.csv', index=False)
print(tag, res['status'], res['cost_nominal_per_kg'], res['design'], 'uncoverable', res['n_uncoverable'], flush=True)
if res['status'].startswith('converged'):
    data = m1.load_region(G.DATA, G.SHEET[region])
    test = S.scenarios(region, 'test', n_lca=100, mode='full', lcaset=lcaset)
    dt = m2.evaluate_all(res['design'], data, tech, test, **kw)
    dt.to_csv(f'results/storage/{tag}_oos.csv', index=False)
    s = oos.summarize(dt, dict(region=region, tech=tech, design=tag, lcaset=lcaset, storage_capex=c,
                               cost_nominal=res['cost_nominal_per_kg'], cap_storage_t=res['design']['cap_storage'],
                               cost_expected=float(dt.cost_per_kg.mean())))
    json.dump(s, open(f'results/storage/{tag}_oos.json', 'w'), indent=1)
    print('OOS', s, flush=True)
