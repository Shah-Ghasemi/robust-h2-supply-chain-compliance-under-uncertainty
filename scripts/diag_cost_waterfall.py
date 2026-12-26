"""Capital-cost diagnostic (Table S2): how each modification of Sect. 3.1 changes the nominal-scenario cost of the nominal design.
Sequential steps from the base-model formulation to the formulation used here; nominal compliant design (<=3.0 kgCO2e/kg), min cost.
Step 0: base formulation (flow capex on monthly flows, no first-stage capacities, workbook coefficients, no data fix, Eq.19)
Step 1: + data fix (tallow combustion unit slip)
Step 2: + first-stage capacities for non-H2 technologies (capex on peak-month capacity)
Step 3: + life-cycle values of the locked table (mode values), as in the main runs
Output: results/diag_waterfall_<Region>_<Tech>.json
Usage: python scripts/diag_cost_waterfall.py <Region> <Tech> [solver]"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, json, pyomo.environ as pe
sys.path.insert(0, '.')
import m1, scenarios as S
from gate2 import DATA, SHEET, TECH
region, tech = sys.argv[1], sys.argv[2]
solver = sys.argv[3] if len(sys.argv) > 3 else 'appsi_highs'
res, tch, dem = m1.load_region(DATA, SHEET[region])
ef, tm = S.lca_nominal(region, False)
steps = [('0 base formulation', dict(data_fixes=False)),
         ('1 + data fix', dict(data_fixes=True)),
         ('2 + first-stage capacities', dict(data_fixes=True, cap_first_stage=True)),
         ('3 + locked LCA mode values', dict(data_fixes=True, cap_first_stage=True, ef_abs=ef, env_transport_factor=tm))]
out = []
for name, kw in steps:
    for cap in (3.0, None):
        o = m1.Opts(ht_allowed=TECH[tech], env_cap_per_kg=cap, solver=solver, time_limit=900, **kw)
        try:
            m = m1.build(res, tch, dem, o); m.obj = pe.Objective(expr=m.COST); m1._solve(m, o)
            D = m.dem_total
            r = dict(step=name, cap=cap, cost=pe.value(m.COST) / D, env=pe.value(m.ENV) / D)
        except Exception as e:
            r = dict(step=name, cap=cap, error=str(e)[:100])
        print(json.dumps(r), flush=True); out.append(r)
json.dump(out, open(f'results/diag_waterfall_{region}_{tech}.json', 'w'), indent=1)
