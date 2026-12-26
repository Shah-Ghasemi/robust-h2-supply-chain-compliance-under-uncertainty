"""LCA-width sensitivity (reviewer question: how robust are the conclusions to the width of the uncertainty ranges?).
The LCA ranges are scaled in log space around the mode (width 1 = locked ranges, 0.5 = half, 1.5 = one and a half times).
For each case: (1) re-optimise the compliance-robust design on the training set with that width,
(2) evaluate nominal, demand-robust (independent of width: emissions do not enter its optimisation) and the new compliance-robust
design on the test set drawn with the same width. Output: results/width/<tag>.json (+ summary table printed).
Usage: python scripts/run_width.py <workers>      (6 cases; each ~0.5-2 h with HiGHS; restart resumes: finished cases are skipped)
Cases: {Ireland ElecH, Andalusia AllTech} x {regime B width 0.5, 1.5; regime A width 1.5}.
Regime A width 0.5 is not run (compliance is already slack at width 1)."""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, json, subprocess
from concurrent.futures import ThreadPoolExecutor
os.chdir(ROOT); os.makedirs('results/width', exist_ok=True)
CASES = [(R, T, L, w) for (R, T) in (('Ireland', 'ElecH'), ('Andalusia', 'AllTech')) for (L, w) in (('v2wide', 0.5), ('v2wide', 1.5), ('v2', 1.5))]

def one(R, T, L, w):
    import m1, m2, oos, scenarios as S, gate2 as G
    tag = f'{R}_{T}_{L}_w{w:g}'
    out = f'results/width/{tag}.json'
    if os.path.exists(out) and json.load(open(out))['m2']['status'].startswith('converged'): return   # failed cases are re-run
    skw = {'solver': 'gurobi'} if os.environ.get('H2_SOLVER') == 'gurobi' else {}                      # set H2_SOLVER=gurobi to use Gurobi
    res, df = m2.run(R, T, comply=True, lcaset=L, width=w, time_limit=(7200 if skw else 1800), mip_gap=0.002, **skw)
    rows = [dict(design='comply(new)', status=res['status'], cost=res['cost_nominal_per_kg'], n_uncoverable=res['n_uncoverable'])]
    data = m1.load_region(G.DATA, G.SHEET[R]); test = S.scenarios(R, 'test', n_lca=100, width=w, mode='full', lcaset=L)
    designs = {}
    if res['status'].startswith('converged'): designs['comply(new)'] = res['design']
    dj = f'results/m2/{R}_{T}_demand_{L}.json'
    if os.path.exists(dj): designs['demand-robust'] = json.load(open(dj))['design']
    designs['nominal'] = G.nominal_design(R, T, nominal='v2', lcaset=L)[0]
    summ = []
    for name, d in designs.items():
        dt = m2.evaluate_all(d, data, T, test)
        dt.to_csv(f'results/width/{tag}_{name.split("(")[0]}_test.csv', index=False)
        summ.append(oos.summarize(dt, dict(design=name, cost_expected=float(dt.cost_per_kg.mean()))))
    json.dump(dict(region=R, tech=T, lcaset=L, width=w, solver=('gurobi' if skw else 'highs'), m2=res, test=summ), open(out, 'w'), indent=1, default=float)
    print(tag, res['status'], res['cost_nominal_per_kg'], flush=True)
    for s in summ: print('  ', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}, flush=True)

if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'case':
        one(sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5])); sys.exit()
    w = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    def run(c):
        R, T, L, wd = c
        with open(f'results/width/log_{R}_{T}_{L}_w{wd:g}.txt', 'w') as f:
            subprocess.run([sys.executable, 'scripts/run_width.py', 'case', R, T, L, str(wd)], stdout=f, stderr=subprocess.STDOUT)
    with ThreadPoolExecutor(w) as ex: list(ex.map(run, CASES))
    open('results/width/DONE_WIDTH.txt', 'w').write('DONE\n')
