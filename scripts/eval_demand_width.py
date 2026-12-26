"""Evaluate the demand-robust designs (results/m2/*_demand_*.json) on the test set drawn with a given LCA width.
(The demand-robust design does not depend on the width: emissions do not enter its optimisation.)
Usage: python scripts/eval_demand_width.py   -> results/width_demand/*.csv and summary.json  (6 cases of the width sensitivity)"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import json, os, pandas as pd, m1, m2, oos, scenarios as S, gate2 as G
os.makedirs('results/width_demand', exist_ok=True)
cases = [('Ireland', 'ElecH', 'v2wide', 0.5), ('Ireland', 'ElecH', 'v2wide', 1.5), ('Ireland', 'ElecH', 'v2', 1.5),
         ('Andalusia', 'AllTech', 'v2wide', 0.5), ('Andalusia', 'AllTech', 'v2wide', 1.5), ('Andalusia', 'AllTech', 'v2', 1.5)]
rows = []
for R, T, L, w in cases:
    f = f'results/width_demand/{R}_{T}_{L}_w{w:g}_demand_test.csv'
    if os.path.exists(f): df = pd.read_csv(f)          # finished cases are reused
    else:
        d = json.load(open(f'results/m2/{R}_{T}_demand_{L}.json'))['design']
        data = m1.load_region(G.DATA, G.SHEET[R]); test = S.scenarios(R, 'test', n_lca=100, width=w, mode='full', lcaset=L)
        df = m2.evaluate_all(d, data, T, test); df.to_csv(f, index=False)
    s = oos.summarize(df, dict(region=R, tech=T, lcaset=L, width=w, design='demand-robust', cost_expected=float(df.cost_per_kg.mean())))
    rows.append(s); print(R, T, L, w, {k: round(v, 4) for k, v in s.items() if isinstance(v, float)}, flush=True)
json.dump(rows, open('results/width_demand/summary.json', 'w'), indent=1)
