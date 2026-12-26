"""Accounting-basis check: RED / RFNBO-style accounting (Delegated Reg. 2023/1185): renewable electricity counted with zero
emissions and no emissions from manufacturing of machinery/equipment. Implemented as: GWP of PV, onshore and offshore wind
and of the electrolysers (capital-goods dominated) set to 0; all other life-cycle factors as sampled. Evaluates the main designs
on the regime-B test set (600 scenarios) and reports the share above 3 kgCO2e/kg.  Usage: python scripts/red_basis.py"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import json, os, m1, m2, oos, scenarios as S, gate2 as G
ZERO = ('PV plant', 'Wind turbine', 'Wind turbine offshore', 'Alk electrolysis', 'PEM electrolysis')
os.makedirs('results/red', exist_ok=True); rows = []
DONE = {('Ireland','ElecH','nominal'),('Ireland','ElecH','demand-robust'),('Ireland','AllTech','nominal'),('Ireland','AllTech','demand-robust'),('Andalusia','ElecH','nominal')}   # finished in the first run
for R in ('Ireland', 'Andalusia'):
    for T in ('ElecH', 'AllTech'):
        data = m1.load_region(G.DATA, G.SHEET[R])
        test = S.scenarios(R, 'test', n_lca=100, mode='full', lcaset='v2wide')
        for sc in test: sc['ef_abs'] = {k: (0.0 if k in ZERO else v) for k, v in sc['ef_abs'].items()}
        designs = {'nominal': G.nominal_design(R, T, nominal='v2', lcaset='v2wide')[0]}
        p = f'results/m2/{R}_{T}_demand_v2wide.json'
        if os.path.exists(p): designs['demand-robust'] = json.load(open(p))['design']
        for name, d in designs.items():
            if (R, T, name) in DONE: continue
            dt = m2.evaluate_all(d, data, T, test)
            s = oos.summarize(dt, dict(region=R, tech=T, design=name)); rows.append(s)
            print(R, T, name, 'above 3:', round(s['emis_rate'], 4), 'median', round(s['e_median'], 3), 'max', round(s['e_max'], 3), flush=True)
json.dump(rows, open('results/red/summary.json', 'w'), indent=1)
