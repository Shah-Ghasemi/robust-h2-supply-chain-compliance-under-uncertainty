"""Revision 1: certify the uncoverable training scenarios of a width case (Table 6).
Step 1: evaluate the final compliance-robust design of the width case on all 650 training scenarios; every scenario it meets is coverable
        (the design is a witness). Step 2: each scenario it violates is solved with unrestricted design, as in certify_uncoverable.py:
        (a) minimum unmet demand, (b) minimum emission intensity with demand met, both to proven optimality (gap 1e-4).
Usage:  python scripts/certify_width.py <Region> <Tech> <lcaset v2|v2wide> <width> [workers]      (H2_SOLVER=gurobi for Gurobi)
Input:  results/width/<Region>_<Tech>_<lcaset>_w<width>.json
Output: results/certify/width_<Region>_<Tech>_<lcaset>_w<width>_train.csv (resumable), counts printed."""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, json
os.chdir(ROOT); sys.path.insert(0, '.')
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd, pyomo.environ as pe
import m1, scenarios as S, gate2 as G

R, T, L, WID = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
workers = int(sys.argv[5]) if len(sys.argv) > 5 else 2
SKW = {'solver': 'gurobi'} if os.environ.get('H2_SOLVER') == 'gurobi' else {}
TAG = f'{R}_{T}_{L}_w{WID:g}'
OUT = f'results/certify/width_{TAG}_train.csv'
EVAL = f'results/certify/width_{TAG}_train_design_eval.csv'
TOL_SHORT, TOL_EMIS = 1e-6, 1e-6


def scen():
    return S.scenarios(R, 'train', n_lca=50, width=WID, mode='full', lcaset=L)


def ev(i):
    d = json.load(open(f'results/width/{TAG}.json'))['m2']['design']
    data = m1.load_region(G.DATA, G.SHEET[R]); sc = scen()[i]
    try:
        r = G.evaluate(d, data, T, sc, **SKW)
    except RuntimeError as e:
        r = dict(year=sc['year'], draw=sc['draw'], e_per_kg=np.nan, short_frac=np.nan, msg=str(e)[:100])
    r['i'] = i
    return r


def _opts(sc, **kw):
    return m1.Opts(ht_allowed=G.TECH[T], cap_first_stage=True, avail_mult=sc['avail_mult'], cap_mult=sc['cap_mult'], ef_abs=sc['ef_abs'],
                   env_transport_factor=sc['tmult'], mip_gap=1e-4, time_limit=1800, **SKW, **kw)


def optimal(res):
    return 'optimal' in str(getattr(res, 'termination_condition', 'optimal')).lower()


def work(i):
    sc = scen()[i]; res, tch, dem = m1.load_region(G.DATA, G.SHEET[R])
    out = dict(i=i, year=sc['year'], draw=sc['draw'])
    try:
        o = _opts(sc, shortfall=True); m = m1.build(res, tch, dem, o)
        m.obj = pe.Objective(expr=sum(m.u[k] for k in range(12))); r = m1._solve(m, o)
        out['s_min_frac'] = sum(pe.value(m.u[k]) for k in range(12)) / (m.dem_total / 1000); out['s_optimal'] = optimal(r)
        o = _opts(sc); m = m1.build(res, tch, dem, o)
        m.obj = pe.Objective(expr=m.ENV); r = m1._solve(m, o)
        out['e_min'] = pe.value(m.ENV) / (float(np.sum(dem)) * 1000.0); out['e_optimal'] = optimal(r)
        out['e_lb'] = out['e_min'] * (1 - 2e-4); out['status'] = 'ok'
    except RuntimeError as e:
        out['status'] = 'demand cannot be met' if 's_min_frac' not in out or out['s_min_frac'] > TOL_SHORT else 'solver error'
        out['msg'] = str(e)[:120]
    return out


def cls(r):
    if r.get('status') == 'demand cannot be met' or (r.get('s_min_frac') or 0) > TOL_SHORT: return 'demand-driven (certified)'
    if r.get('status') == 'ok':
        if r['e_min'] <= 3.0 * (1 + TOL_EMIS): return 'coverable (witness)'
        if r.get('e_optimal') and r['e_lb'] > 3.0 * (1 + TOL_EMIS): return 'emission-driven (certified)'
    return 'unresolved'


if __name__ == '__main__':
    os.makedirs('results/certify', exist_ok=True)
    n = len(scen())
    # step 1: evaluate the final design on all training scenarios
    if not os.path.exists(EVAL):
        with ProcessPoolExecutor(workers) as ex:
            rows = list(ex.map(ev, range(n), chunksize=4))
        pd.DataFrame(rows).to_csv(EVAL, index=False)
    e = pd.read_csv(EVAL)
    viol = e[(e.short_frac.fillna(1) > TOL_SHORT) | ((e.e_per_kg.fillna(99) - 3) / 3 > TOL_EMIS)]
    print(f'{TAG}: design meets {n - len(viol)} of {n} training scenarios; {len(viol)} to certify '
          f'(design run reported {json.load(open(f"results/width/{TAG}.json"))["m2"]["n_uncoverable"]} uncoverable)', flush=True)
    # step 2: certify the violated scenarios (resumable)
    done = pd.read_csv(OUT) if os.path.exists(OUT) else pd.DataFrame(columns=['i'])
    todo = [i for i in viol.i if i not in set(done.i)]
    rows = done.to_dict('records')
    with ProcessPoolExecutor(workers) as ex:
        for k, r in enumerate(ex.map(work, todo)):
            rows.append(r)
            if k % 10 == 0: pd.DataFrame(rows).to_csv(OUT, index=False); print(k, r, flush=True)
    d = pd.DataFrame(rows); d['certified_class'] = d.apply(cls, axis=1); d.to_csv(OUT, index=False)
    c = d.certified_class.value_counts()
    print(c.to_string())
    nc = n - int(c.get('demand-driven (certified)', 0)) - int(c.get('emission-driven (certified)', 0)) - int(c.get('unresolved', 0))
    print(f'RESULT {TAG}: coverable {nc}, weather-driven {int(c.get("demand-driven (certified)", 0))}, '
          f'emission-driven {int(c.get("emission-driven (certified)", 0))}, unresolved {int(c.get("unresolved", 0))}; '
          f'min proven lower bound of emission-driven: {d[d.certified_class.str.startswith("emission")]["e_lb"].min() if "e_lb" in d else None}', flush=True)
