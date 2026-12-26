"""M2: robust design by scenario cutting plane (hard constraints in every training scenario).

Master problem: first-stage design (N_ht, capacities, storage) minimising the nominal-scenario cost subject to
  - demand met in every active scenario (shortfall variable fixed to 0, Eq. 19 kept), and
  - if comply=True: emissions <= 3.0 kgCO2e/kgH2 in every active scenario (operations are recourse per scenario).
Loop: solve master -> evaluate the design with the exact evaluator (gate2.evaluate) on ALL training scenarios ->
add the worst violated scenarios to the active set -> repeat until none is violated.
Variants: comply=False gives the demand-only robust design, comply=True demand + compliance.
Price of the compliance guarantee = cost(comply=True) - cost(comply=False); price of reliability = cost(comply=False) - cost(nominal M1).
Usage: python m2.py <Ireland|Andalusia> <ElecH|AllTech> '{"comply":true,"lcaset":"v2","add":6,"max_iter":12,"solver":"highs|gurobi"}'
"""
import sys, os, time, json, numpy as np, pandas as pd, pyomo.environ as pe
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1, scenarios as S, gate2 as G

TOL_SHORT = 1e-6
TOL_EMIS = 1e-6


def build_master(data, tech, scens, comply, **kw):
    res, tch, dem = data
    M = pe.ConcreteModel()
    blocks = []
    for k, sc in enumerate(scens):
        o = m1.Opts(ht_allowed=G.TECH[tech], cap_first_stage=True, env_cap_per_kg=(3.0 if comply else None),
                    avail_mult=sc['avail_mult'], cap_mult=sc['cap_mult'], ef_abs=sc['ef_abs'],
                    env_transport_factor=sc['tmult'], **kw)
        b = m1.build(res, tch, dem, o)
        setattr(M, f's{k}', b); blocks.append(b)
    M.link = pe.ConstraintList()
    b0 = blocks[0]
    for b in blocks[1:]:
        for h in b0.HT: M.link.add(b.N[h] == b0.N[h])
        for t in b0.Cap: M.link.add(b.Cap[t] == b0.Cap[t])
        M.link.add(b.cap == b0.cap)
    M.obj = pe.Objective(expr=b0.COST)
    return M, blocks, o


def coverable(data, tech, sc, comply, **kw):
    """Can ANY design meet demand (and the emission cap if comply) in this scenario? Free design, single-scenario MILP."""
    res, tch, dem = data
    o = m1.Opts(ht_allowed=G.TECH[tech], cap_first_stage=True, env_cap_per_kg=(3.0 if comply else None),
                avail_mult=sc['avail_mult'], cap_mult=sc['cap_mult'], ef_abs=sc['ef_abs'],
                env_transport_factor=sc['tmult'], **kw)
    m = m1.build(res, tch, dem, o); m.obj = pe.Objective(expr=m.COST)
    try:
        m1._solve(m, o); return True
    except RuntimeError:
        return False


def evaluate_all(design, data, tech, scens, **kw):
    rows = []
    for sc in scens:
        try:
            rows.append(G.evaluate(design, data, tech, sc, **kw))
        except RuntimeError:
            rows.append(dict(year=sc['year'], draw=sc['draw'], e_per_kg=np.nan, shortfall_t=np.nan, short_frac=np.nan, cost_per_kg=np.nan))
    return pd.DataFrame(rows)


def run(region, tech, comply=True, lcaset='v2', n_lca=50, max_iter=12, add=6, split='train', width=1.0, **kw):
    t0 = time.time()
    data = m1.load_region(G.DATA, G.SHEET[region])
    train = S.scenarios(region, 'train', n_lca=n_lca, width=width, mode='full', lcaset=lcaset)
    ef, tm = S.lca_nominal(region, lcaset == 'v2wide')
    nominal = dict(year=None, draw=-1, avail_mult={}, cap_mult={}, ef_mult={}, ef_abs=ef, tmult=tm)
    active, used, log = [nominal], set(), []
    unc = set()          # indices of training scenarios that no design can cover (hard demand / cap infeasible even with free design)
    checked = {}
    status, d, df = 'max_iter', None, None
    for it in range(max_iter):
        M, blocks, o = build_master(data, tech, active, comply, **kw)
        try:
            m1._solve(M, o)
        except RuntimeError as e:
            status = f'master infeasible/failed with {len(active)} active scenarios: {str(e)[:300]}'; break
        d = m1.design(blocks[0])
        dem_total = blocks[0].dem_total
        cost = pe.value(blocks[0].COST) / dem_total
        df = evaluate_all(d, data, tech, train, **kw)
        v_dem = df.short_frac.fillna(1.0) - TOL_SHORT
        v_env = ((df.e_per_kg.fillna(99.0) - 3.0) / 3.0 - TOL_EMIS) if comply else pd.Series(-1.0, index=df.index)
        score = np.maximum(v_dem, v_env)
        score = score.copy()
        for i in unc: score.iloc[i] = -1.0
        nviol = int((score > 0).sum())
        log.append(dict(iter=it, active=len(active), cost_nominal_per_kg=cost, n_violated=nviol, n_uncoverable=len(unc),
                        viol_demand=int((v_dem > 0).sum()), viol_emission=int((v_env > 0).sum()), N=d['N'],
                        t=round(time.time() - t0)))
        print(log[-1], flush=True)
        if nviol == 0:
            status = 'converged: no violated coverable training scenario' + (f' ({len(unc)} of {len(train)} scenarios uncoverable by any design)' if unc else ''); break
        cand = [i for i in np.argsort(-score.values) if score.values[i] > 0 and i not in used]
        added = 0
        for i in cand:
            if added >= add: break
            key = (train[i]['year'],) if not comply else (train[i]['year'], train[i]['draw'])
            if key not in checked:
                checked[key] = coverable(data, tech, train[i], comply, **kw)
            if not checked[key]:
                unc.update(j for j, sc_ in enumerate(train) if ((sc_['year'],) if not comply else (sc_['year'], sc_['draw'])) == key)
                continue
            used.add(i); active.append(train[i]); added += 1
        if added == 0:
            for i in unc: score.iloc[i] = -1.0
            left = int((score > 0).sum())
            status = ('converged: no violated coverable training scenario' + f' ({len(unc)} of {len(train)} scenarios uncoverable by any design)') if left == 0 \
                else f'stopped: {left} violated scenarios could not be added'
            log[-1]['n_violated'] = left; log[-1]['n_uncoverable'] = len(unc)
            break
    return dict(region=region, tech=tech, comply=comply, lcaset=lcaset, width=width, status=status, design=d, log=log,
                cost_nominal_per_kg=(log[-1]['cost_nominal_per_kg'] if log else None), n_active=len(active),
                n_uncoverable=len(unc), uncoverable_years=sorted({train[i]['year'] for i in unc}), frac_uncoverable=len(unc) / len(train)), df


if __name__ == '__main__':
    region, tech = sys.argv[1], sys.argv[2]
    extra = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    comply = extra.pop('comply', True); lcaset = extra.pop('lcaset', 'v2'); outdir = extra.pop('outdir', 'results/m2')
    if extra.get('solver') == 'highs': extra.pop('solver')
    res, df = run(region, tech, comply=comply, lcaset=lcaset, **extra)
    os.makedirs(outdir, exist_ok=True)
    tag = f"{region}_{tech}_{'comply' if comply else 'demand'}_{lcaset}"
    json.dump(res, open(f'{outdir}/{tag}.json', 'w'), indent=1, default=float)
    if df is not None: df.to_csv(f'{outdir}/{tag}_eval_train.csv', index=False)
    print(tag, res['status'], 'cost/kg', res['cost_nominal_per_kg'], 'active', res['n_active'], res['design'], flush=True)
