"""Capital-cost sensitivity (Table S7): all capital costs multiplied by CAPEX_MULT (default 0.6), regime B.
Tests whether the price of reliability and the price of compliance depend on the absolute cost level.
Usage: python scripts/run_sens_capex.py <Ireland|Andalusia> <ElecH|AllTech> [highs|gurobi] [capex_mult]
Output: results/sens_capex/<Region>_<Tech>_x<mult>.json (costs of the three designs, premiums) and the robust designs.
Example:  python scripts/run_sens_capex.py Ireland ElecH gurobi 0.6   (then the other three cases)"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, json
os.chdir(ROOT)
import pyomo.environ as pe
import m1, gate2 as G, m2
region, tech = sys.argv[1], sys.argv[2]
solver = sys.argv[3] if len(sys.argv) > 3 else 'highs'
mult = float(sys.argv[4]) if len(sys.argv) > 4 else 0.6
out = 'results/sens_capex'; os.makedirs(out, exist_ok=True)
sv = {'solver': 'gurobi', 'time_limit': 7200} if solver == 'gurobi' else {'time_limit': 1800}
common = dict(capex_mult=mult, mip_gap=0.002, **sv)
# nominal design (regime B nominal values, compliance <= 3.0)
d0, info, _ = G.nominal_design(region, tech, nominal='v2', lcaset='v2wide', **common)
print('nominal', info, flush=True)
res = {'region': region, 'tech': tech, 'capex_mult': mult, 'lcaset': 'v2wide', 'nominal_cost': info['cost'], 'nominal_env': info['env']}
for comply in (False, True):
    r, df = m2.run(region, tech, comply=comply, lcaset='v2wide', **common)
    tag = f"{region}_{tech}_{'comply' if comply else 'demand'}_x{mult}"
    json.dump(r, open(f'{out}/{tag}.json', 'w'), indent=1, default=float)
    if df is not None: df.to_csv(f'{out}/{tag}_eval_train.csv', index=False)
    res['comply_cost' if comply else 'demand_cost'] = r['cost_nominal_per_kg']
    res['comply_status' if comply else 'demand_status'] = r['status']
    res['n_uncoverable_comply' if comply else 'n_uncoverable_demand'] = r['n_uncoverable']
    print(tag, r['status'], r['cost_nominal_per_kg'], flush=True)
n, dm, c = res['nominal_cost'], res.get('demand_cost'), res.get('comply_cost')
if dm and c:
    res['price_reliability_pct'] = 100 * (dm - n) / n
    res['price_compliance_pct'] = 100 * (c - dm) / dm
json.dump(res, open(f'{out}/{region}_{tech}_x{mult}.json', 'w'), indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
