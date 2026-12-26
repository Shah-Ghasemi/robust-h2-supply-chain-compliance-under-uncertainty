"""Out-of-sample evaluation on the TEST set (weather years 2018-2023 x 100 LCA draws = 600 scenarios; never used for design).
Usage: python oos.py <results/m2/xxx.json>            evaluate one robust design
       python oos.py nominal <Region> <Tech> <v2|v2wide>   evaluate the nominal M1 design
Writes results/oos/<tag>.csv and <tag>.json (violation rates)."""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1, scenarios as S, gate2 as G, m2 as M2

def summarize(df, meta):
    out = dict(meta, n=len(df), short_rate=float((df.short_frac.fillna(1) > 1e-6).mean()),
               emis_rate=float((df.e_per_kg.fillna(99) > 3.0 + 1e-6).mean()),
               emis_rate_338=float((df.e_per_kg.fillna(99) > 3.38 + 1e-6).mean()),
               mean_short_frac=float(df.short_frac.mean()), p95_short_frac=float(df.short_frac.quantile(.95)),
               e_median=float(df.e_per_kg.median()), e_p95=float(df.e_per_kg.quantile(.95)), e_max=float(df.e_per_kg.max()))
    return out

if __name__ == '__main__':
    os.makedirs('results/oos', exist_ok=True)
    if sys.argv[1] == 'nominal':
        region, tech, lcaset = sys.argv[2:5]
        d, _, data = G.nominal_design(region, tech, nominal='v2', lcaset=lcaset)
        tag = f'{region}_{tech}_nominal_{lcaset}'; meta = dict(region=region, tech=tech, design='nominal', lcaset=lcaset)
    else:
        r = json.load(open(sys.argv[1]))
        region, tech, lcaset = r['region'], r['tech'], r['lcaset']
        if not r['status'].startswith('converged'):
            print('skip (not converged):', sys.argv[1]); sys.exit(0)
        d = r['design']; data = m1.load_region(G.DATA, G.SHEET[region])
        tag = f"{region}_{tech}_{'comply' if r['comply'] else 'demand'}_{lcaset}"
        meta = dict(region=region, tech=tech, design='comply' if r['comply'] else 'demand', lcaset=lcaset, cost_nominal=r['cost_nominal_per_kg'])
    test = S.scenarios(region, 'test', n_lca=100, mode='full', lcaset=lcaset)
    df = M2.evaluate_all(d, data, tech, test)
    df.to_csv(f'results/oos/{tag}.csv', index=False)
    s = summarize(df, meta); json.dump(s, open(f'results/oos/{tag}.json', 'w'), indent=1)
    print(tag, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}, flush=True)
