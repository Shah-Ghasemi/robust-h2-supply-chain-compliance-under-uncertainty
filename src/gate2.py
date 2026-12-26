"""Nominal (deterministic) compliant design and its violation rate on the training scenarios; also the single-scenario evaluation
used by all other steps (evaluate). Usage: python src/gate2.py <Region> <Tech> 50 '{"lcaset": "v2"}'   -> results/gate2_*.csv"""
import sys, time, json, numpy as np, pandas as pd, pyomo.environ as pe
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import m1, scenarios as S

DATA = 'data/Optimisation_model-Data.xlsx'
SHEET = {'Ireland': 'Republic of Ireland', 'Andalusia': 'Western Andalusia (Spain)'}
TECH = {'ElecH': ('PEM electrolysis', 'Alk electrolysis'),
        'AllTech': ('PEM electrolysis', 'Alk electrolysis', 'Steam reforming', 'Gasification', 'Dry reforming')}
PEN = 1e6   # kg CO2-eq per t of unmet H2 in the recourse objective: meeting demand comes first


def nominal_design(region, tech, nominal='v2', lcaset='v2', **kw):
    """nominal='v2': LCA mode values of the locked table; 'dataset': coefficients of the original dataset (sensitivity, Table S4)"""
    res, tch, dem = m1.load_region(DATA, SHEET[region])
    if nominal == 'v2':
        ef, tm = S.lca_nominal(region, lcaset == 'v2wide'); kw = dict(kw, ef_abs=ef, env_transport_factor=tm)
    o = m1.Opts(ht_allowed=TECH[tech], cap_first_stage=True, env_cap_per_kg=3.0, **kw)
    m = m1.build(res, tch, dem, o); m.obj = pe.Objective(expr=m.COST); m1._solve(m, o)
    chk = m1.check_balances(m)
    D = m.dem_total
    return m1.design(m), dict(cost=pe.value(m.COST) / D, env=pe.value(m.ENV) / D, **chk), (res, tch, dem)


def evaluate(design, data, tech, scen, **kw):
    res, tch, dem = data
    o = m1.Opts(ht_allowed=TECH[tech], cap_first_stage=True, fix=design, shortfall=True,
                avail_mult=scen['avail_mult'], cap_mult=scen.get('cap_mult', {}), ef_mult=scen['ef_mult'],
                ef_abs=scen.get('ef_abs', {}), env_transport_factor=scen.get('tmult', 1.0), **kw)
    m = m1.build(res, tch, dem, o)
    m.obj = pe.Objective(expr=m.ENV + PEN * sum(m.u[k] for k in range(12)))
    m1._solve(m, o)
    q = sum(pe.value(m.q[h, k]) for h in m.HT for k in range(12))
    short = sum(pe.value(m.u[k]) for k in range(12))
    return dict(year=scen['year'], draw=scen['draw'], e_per_kg=pe.value(m.ENV) / (q * 1000), shortfall_t=short,
                short_frac=short / (m.dem_total / 1000), cost_per_kg=pe.value(m.COST) / (q * 1000))


if __name__ == '__main__':
    region, tech, n_lca = sys.argv[1], sys.argv[2], int(sys.argv[3])
    extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
    smode = extra.pop('mode', 'full'); wind = extra.pop('wind', True); width = extra.pop('width', 1.0)
    lcaset = extra.pop('lcaset', 'v2'); nominal = extra.pop('nominal', 'v2')
    t0 = time.time()
    d, nom, data = nominal_design(region, tech, nominal=nominal, lcaset=lcaset, **extra)
    print('nominal', region, tech, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in nom.items()}, 'N', d['N'], flush=True)
    rows = []
    for sc in S.scenarios(region, 'train', n_lca=n_lca, mode=smode, wind=wind, width=width, lcaset=lcaset):
        try:
            rows.append(evaluate(d, data, tech, sc, **extra))
        except RuntimeError:                      # HiGHS failure on an instance: record and continue
            rows.append(dict(year=sc['year'], draw=sc['draw'], e_per_kg=np.nan, shortfall_t=np.nan, short_frac=np.nan, cost_per_kg=np.nan))
    df = pd.DataFrame(rows)
    tag = f"{region}_{tech}_{n_lca}_{smode}_{lcaset}" + ('' if nominal == 'v2' else f'_nom{nominal}') + ('_nowind' if not wind else '') + (f'_w{width}' if width != 1.0 else '') + ('_' + '_'.join(f'{k}{v}' for k, v in extra.items()) if extra else '')
    df.to_csv(f'results/gate2_{tag}.csv', index=False)
    viol = (df.e_per_kg > 3.0 + 1e-6)
    print(f"{tag}: solver failures = {df.e_per_kg.isna().sum()}", flush=True)
    print(f"{tag}: violation >3.03 (material, 1%) = {(df.e_per_kg > 3.03).mean():.3f}", flush=True)
    print(f"{tag}: n={len(df)} violation rate={viol.mean():.3f}  e/kg median={df.e_per_kg.median():.2f} p95={df.e_per_kg.quantile(.95):.2f} "
          f"max={df.e_per_kg.max():.2f} | shortfall>0 in {(df.shortfall_t>1e-6).mean():.3f} (mean {df.short_frac.mean():.3%}) | {time.time()-t0:.0f}s", flush=True)
