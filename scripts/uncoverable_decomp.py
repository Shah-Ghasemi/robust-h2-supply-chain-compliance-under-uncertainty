"""Decompose 'uncoverable' scenarios by cause (for Figure 4 / discussion).
For every scenario: can ANY design (free first-stage design, hard demand) serve it
   (a) without the emission cap?          -> 'demand_ok'
   (b) with demand AND the 3.0 cap?       -> 'both_ok'
Cause: both_ok -> 'coverable'; not demand_ok -> 'demand' (supply too weak in some month; Eq. 19, no storage);
       demand_ok but not both_ok -> 'emission' (LCA draw makes <=3 impossible although demand could be met).
Usage: python scripts/uncoverable_decomp.py <Region> <Tech> <lcaset v2|v2wide> <train|test> <workers> [storage=<EUR per kg>]
Output: results/decomp/<Region>_<Tech>_<lcaset>_<split>[_tag].csv (one row per scenario, resumable) and a printed summary table.
Cost: one single-scenario MILP per (year) for (a) and one per scenario for (b); use 4 workers. Restarting the command resumes."""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, json, time
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1, scenarios as S, gate2 as G, m2

def work(a):
    region, tech, lcaset, split, i, kw, need_a = a
    data = m1.load_region(G.DATA, G.SHEET[region])
    n = 50 if split == 'train' else 100
    sc = S.scenarios(region, split, n_lca=n, mode='full', lcaset=lcaset)[i]
    out = dict(i=i, year=sc['year'], draw=sc['draw'])
    out['demand_ok'] = m2.coverable(data, tech, sc, False, **kw) if need_a else None
    out['both_ok'] = m2.coverable(data, tech, sc, True, **kw)
    return out

if __name__ == '__main__':
    region, tech, lcaset, split = sys.argv[1:5]
    workers = int(sys.argv[5]) if len(sys.argv) > 5 else 2
    a6 = sys.argv[6] if len(sys.argv) > 6 else ''
    if a6.startswith('storage='):      # shorthand (no quotes problems in PowerShell): storage=30  -> seasonal storage at 30 EUR/kg
        kw = dict(cyclic=True, enforce_eq19=False, storage_capex_per_kg=float(a6.split('=')[1]))
    else:
        kw = json.loads(a6) if a6 else {}
    tag = '' if not kw else '_' + '_'.join(f'{k}{v}' for k, v in kw.items())
    os.makedirs('results/decomp', exist_ok=True)
    path = f'results/decomp/{region}_{tech}_{lcaset}_{split}{tag}.csv'
    n = 50 if split == 'train' else 100
    scs = S.scenarios(region, split, n_lca=n, mode='full', lcaset=lcaset)
    done = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame(columns=['i', 'year', 'draw', 'demand_ok', 'both_ok'])
    todo = [i for i in range(len(scs)) if i not in set(done.i)]
    # demand coverability depends on the weather year only (no emission cap): solve once per year, reuse
    ydem = {}
    for _, r in done.iterrows():
        if pd.notna(r.demand_ok): ydem[r.year] = bool(r.demand_ok)
    print(len(scs), 'scenarios,', len(todo), 'to do', flush=True)
    t0 = time.time()
    first = {}
    for i in todo:
        y = scs[i]['year']
        if y not in ydem and y not in first: first[y] = i
    args = [(region, tech, lcaset, split, i, kw, i in first.values()) for i in todo]
    rows = done.to_dict('records')
    with ProcessPoolExecutor(workers) as ex:
        for k, r in enumerate(ex.map(work, args, chunksize=1)):
            if r['demand_ok'] is not None: ydem[r['year']] = bool(r['demand_ok'])
            rows.append(r)
            if k % 10 == 0:
                pd.DataFrame(rows).to_csv(path, index=False); print(k + 1, '/', len(args), round(time.time() - t0), 's', flush=True)
    df = pd.DataFrame(rows).sort_values('i'); df['demand_ok'] = df.year.map(ydem)
    df['cause'] = np.where(df.both_ok, 'coverable', np.where(~df.demand_ok.astype(bool), 'demand', 'emission'))
    df.to_csv(path, index=False)
    print(df.groupby('cause').size().reindex(['coverable', 'demand', 'emission']).fillna(0).astype(int).to_string())
    print(pd.crosstab(df.year, df.cause).to_string())
