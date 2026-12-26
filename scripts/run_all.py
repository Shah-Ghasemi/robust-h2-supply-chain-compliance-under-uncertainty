"""Cross-platform launcher (Windows/Linux/Mac).
Usage:  python scripts/run_all.py <highs|gurobi> <workers> [region|all] [m2only|all]
Examples: python scripts/run_all.py highs 8 Andalusia m2only     (only the 8 Andalusia M2 variants, 8 parallel tasks)
          python scripts/run_all.py gurobi 4                      (everything)
Every Gate 2 run and every M2 variant is an independent task; the slowest (Andalusia) are started first.
Logs: results/cluster/*.txt   Finished marker: results/cluster/DONE.txt"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, subprocess, json
from concurrent.futures import ThreadPoolExecutor
os.chdir(ROOT); os.makedirs('results/cluster', exist_ok=True)
solver = sys.argv[1] if len(sys.argv) > 1 else 'highs'
workers = int(sys.argv[2]) if len(sys.argv) > 2 else 2
reg = sys.argv[3] if len(sys.argv) > 3 else 'all'
only = sys.argv[4] if len(sys.argv) > 4 else 'all'
sv = {'solver': 'gurobi'} if solver == 'gurobi' else {}

def run(task):
    cmd, log = task
    with open(log, 'w') as f:
        subprocess.run([sys.executable] + cmd, stdout=f, stderr=subprocess.STDOUT)

tasks = []
for R in ('Andalusia', 'Ireland'):
    if reg not in ('all', R): continue
    for T in ('ElecH', 'AllTech'):
        for L in ('v2', 'v2wide'):
            for C in (False, True):
                tasks.append((['src/m2.py', R, T, json.dumps({**sv, 'comply': C, 'lcaset': L})], f'results/cluster/m2_{R}_{T}_{C}_{L}.txt'))
        if only != 'm2only':
            tasks.append((['src/gate2.py', R, T, '50', json.dumps(sv)], f'results/cluster/gate2_{R}_{T}.txt'))
            tasks.append((['src/gate2.py', R, T, '50', json.dumps({**sv, 'lcaset': 'v2wide'})], f'results/cluster/gate2_{R}_{T}_wide.txt'))
with ThreadPoolExecutor(workers) as ex:
    list(ex.map(run, tasks))
open('results/cluster/DONE.txt', 'w').write('ALL DONE\n')
