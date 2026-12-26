"""Two reviewer sensitivities on the regime-B compliance-robust designs (Ireland ElecH, Andalusia AllTech).
  nlca : sample-size check - 100 LCA draws per training year (1300 scenarios) instead of 50; test set unchanged.
  corr : comonotonic PV / wind GWP (one quantile per draw for all renewable electricity) instead of independent sampling,
         in training AND test; also re-evaluates the existing (independent-sampling) designs on the correlated test set.
Usage:  python scripts/run_sens.py nlca      or      python scripts/run_sens.py corr
        set H2_SOLVER=gurobi (cmd) / $env:H2_SOLVER="gurobi" (PowerShell) to use Gurobi (recommended for Andalusia).
Needs results/m2/*.json of the main runs for 'corr' (included in the package). Runs the two cases one after the other;
finished cases are skipped on restart. Output: results/sens/<tag>.json ; marker results/sens/DONE_<mode>.txt"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); os.makedirs('results/sens', exist_ok=True)
import m1, m2, oos, scenarios as S, gate2 as G
mode = sys.argv[1]
if mode == 'corr': S.CORR_RENEW = True
skw = {'solver': 'gurobi'} if os.environ.get('H2_SOLVER', '').strip() == 'gurobi' else {}
for R, T in (('Ireland', 'ElecH'), ('Andalusia', 'AllTech')):
    tag = f'{R}_{T}_v2wide_{mode}'; out = f'results/sens/{tag}.json'
    if os.path.exists(out) and json.load(open(out))['m2']['status'].startswith('converged'): continue
    n = 100 if mode == 'nlca' else 50
    res, df = m2.run(R, T, comply=True, lcaset='v2wide', n_lca=n, time_limit=(7200 if skw else 1800), mip_gap=0.002, **skw)
    print(tag, res['status'], res['cost_nominal_per_kg'], res['design']['N'] if res['design'] else None, flush=True)
    data = m1.load_region(G.DATA, G.SHEET[R]); test = S.scenarios(R, 'test', n_lca=100, mode='full', lcaset='v2wide')
    designs = {'comply(new)': res['design']} if res['status'].startswith('converged') else {}
    if mode == 'corr':
        for d in ('comply', 'demand'):
            p = f'results/m2/{R}_{T}_{d}_v2wide.json'
            if os.path.exists(p): designs[f'{d}(independent-trained)'] = json.load(open(p))['design']
    summ = []
    for name, d in designs.items():
        dt = m2.evaluate_all(d, data, T, test); dt.to_csv(f'results/sens/{tag}_{name.split("(")[0]}_{"indep" if "independent" in name else "new"}_test.csv', index=False)
        summ.append(oos.summarize(dt, dict(design=name, cost_expected=float(dt.cost_per_kg.mean()))))
        print('  ', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in summ[-1].items()}, flush=True)
    json.dump(dict(region=R, tech=T, mode=mode, n_lca=n, solver=skw.get('solver', 'highs'), m2=res, test=summ), open(out, 'w'), indent=1, default=float)
open(f'results/sens/DONE_{mode}.txt', 'w').write('DONE\n')
