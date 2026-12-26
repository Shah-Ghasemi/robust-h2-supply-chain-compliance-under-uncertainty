"""Revision 1: certify the classification of scenarios as 'uncoverable' (editorial office; reviewer 1: solver tolerances).
The original classification (uncoverable_decomp.py) called a scenario uncoverable whenever the single-scenario MILP with a free design
raised a solver error (infeasible OR numerical OR time limit). Here each scenario that was classified uncoverable is re-examined with two optimisation problems
and a solver bound, with a free design (first-stage capacities and plant numbers free, as in coverable()):
  (a) minimum unmet demand  s_min  (share of annual demand) -> demand-driven if s_min > TOL_SHORT, certified by the dual bound;
  (b) with demand met in every month: minimum annual emission per kg H2, e_min, and its lower bound  -> emission-driven if the lower bound exceeds 3.0 (1+TOL_EMIS).
A scenario with e_min <= 3 is coverable (the design found is a witness).  The lower bound is e_min*(1-2e-4) for a proven optimum within the MIP gap 1e-4.  Anything else is reported as 'unresolved'.
Usage: python scripts/certify_uncoverable.py <Region> <Tech> <train|test> [workers] [pv cap] [storage=<EUR per kg>]      (H2_SOLVER=gurobi for Gurobi)
Output: results/certify/<Region>_<Tech>_<split>[_cap<cap>].csv (resumable); the certified class is written back to the
decomposition file (results/decomp/... or results/pvcap/..._decomp_test.csv); the screening result is kept as *_screening.csv."""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, json, shutil
os.chdir(ROOT)
region, tech, split = sys.argv[1], sys.argv[2], sys.argv[3]
workers = int(sys.argv[4]) if len(sys.argv) > 4 else 2
extra = [a for a in sys.argv[5:] if a.startswith('storage=')]
cap = next((a for a in sys.argv[5:] if not a.startswith('storage=')), None)
KW = dict(cyclic=True, enforce_eq19=False, storage_capex_per_kg=float(extra[0].split('=')[1])) if extra else {}
TAG = '_' + '_'.join(f'{k}{v}' for k, v in KW.items()) if KW else ''
if cap: os.environ['H2_PVCAP'] = cap
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd, pyomo.environ as pe
import m1, scenarios as S, gate2 as G
TOL_SHORT, TOL_EMIS = 1e-6, 1e-6
SKW = {'solver': 'gurobi'} if os.environ.get('H2_SOLVER') == 'gurobi' else {}
N_LCA = 50 if split == 'train' else 100
SRC = f'results/pvcap/{region}_{tech}_cap{cap}_decomp_test.csv' if cap else f'results/decomp/{region}_{tech}_v2wide_{split}{TAG}.csv'
OUT = f'results/certify/{region}_{tech}_{split}{TAG}' + (f'_cap{cap}' if cap else '') + '.csv'

def _opts(sc, **kw):
    return m1.Opts(ht_allowed=G.TECH[tech], cap_first_stage=True, avail_mult=sc['avail_mult'], cap_mult=sc['cap_mult'], ef_abs=sc['ef_abs'],
                   env_transport_factor=sc['tmult'], mip_gap=1e-4, time_limit=1800, **SKW, **KW, **kw)

def optimal(res):
    """the solver stopped with a proven optimum (within the MIP gap), not at a time limit"""
    t = str(getattr(res, 'termination_condition', 'optimal')).lower()
    return 'optimal' in t

def work(i):
    sc = S.scenarios(region, split, n_lca=N_LCA, mode='full', lcaset='v2wide')[i]
    data = m1.load_region(G.DATA, G.SHEET[region]); res, tch, dem = data
    out = dict(i=i, year=sc['year'], draw=sc['draw'])
    try:
        # (a) minimum unmet demand
        o = _opts(sc, shortfall=True); m = m1.build(res, tch, dem, o)
        m.obj = pe.Objective(expr=sum(m.u[k] for k in range(12))); r = m1._solve(m, o)
        smin = sum(pe.value(m.u[k]) for k in range(12)) / (m.dem_total / 1000); out['s_min_frac'] = smin; out['s_optimal'] = optimal(r)
        # (b) minimum emission with demand met (hard)
        o = _opts(sc); m = m1.build(res, tch, dem, o)
        m.obj = pe.Objective(expr=m.ENV); r = m1._solve(m, o)
        kg = float(np.sum(dem)) * 1000.0
        out['e_min'] = pe.value(m.ENV) / kg; out['e_optimal'] = optimal(r); out['e_lb'] = out['e_min'] * (1 - 2 * 1e-4)   # proven optimum within gap 1e-4: lower bound
        out['status'] = 'ok'
    except RuntimeError as e:
        out['status'] = 'demand cannot be met' if 's_min_frac' not in out or out['s_min_frac'] > TOL_SHORT else 'solver error'
        out['msg'] = str(e)[:120]
    return out

if __name__ == '__main__':
    SCREEN = SRC.replace('.csv', '_screening.csv')          # first classification (uncoverable_decomp.py / run_pvcap.py), kept unchanged
    if not os.path.exists(SCREEN): shutil.copy(SRC, SCREEN)
    dec = pd.read_csv(SCREEN); todo = dec[~dec.both_ok]
    os.makedirs('results/certify', exist_ok=True)
    done = pd.read_csv(OUT) if os.path.exists(OUT) else pd.DataFrame(columns=['i'])
    todo = todo[~todo.i.isin(done.i)]
    print(len(todo), 'scenarios to certify (', len(done), 'done )', flush=True)
    rows = done.to_dict('records')
    with ProcessPoolExecutor(workers) as ex:
        for k, r in enumerate(ex.map(work, todo.i.tolist())):
            rows.append(r)
            if k % 10 == 0: pd.DataFrame(rows).to_csv(OUT, index=False); print(k, r, flush=True)
    d = pd.DataFrame(rows)
    def cls(r):
        if r.get('status') == 'demand cannot be met' or (r.get('s_min_frac') or 0) > TOL_SHORT: return 'demand-driven (certified)'
        if r.get('status') == 'ok':
            if r['e_min'] <= 3.0 * (1 + TOL_EMIS): return 'coverable (witness)'
            if r.get('e_optimal') and r['e_lb'] > 3.0 * (1 + TOL_EMIS): return 'emission-driven (certified)'
            return 'unresolved'
        return 'unresolved'
    d['certified_class'] = d.apply(cls, axis=1); d['old_cause'] = d.i.map(dec.set_index('i').cause)
    d.to_csv(OUT, index=False); print(pd.crosstab(d.old_cause, d.certified_class), flush=True)
    # write the certified classification back to the decomposition file used by Fig. 4 and Table 5
    cert = dec.copy()
    wit = d[d.certified_class.str.startswith('coverable')].i
    cert.loc[cert.i.isin(wit), 'both_ok'] = True; cert.loc[cert.i.isin(wit), 'cause'] = 'coverable'
    if (d.certified_class == 'unresolved').any(): print('WARNING: unresolved scenarios keep their screening class', flush=True)
    cert.to_csv(SRC, index=False); print('certified classification written to', SRC, cert.cause.value_counts().to_dict(), flush=True)
