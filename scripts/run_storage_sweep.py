"""Storage sweep on the lab PC. Usage: python scripts/run_storage_sweep.py <workers>     (4 recommended)
18 runs: {Andalusia ElecH, Ireland ElecH, Ireland AllTech} x storage capex {0,10,30,100,300,1000} EUR/kg, demand-robust, LCA regime A (v2).
(Andalusia AllTech gave the same design as ElecH in every run so far, so it is not repeated.)
Logs: results/storage/log_*.txt ; finished marker results/storage/DONE_STORAGE.txt. Already finished runs are skipped on restart."""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, subprocess
from concurrent.futures import ThreadPoolExecutor
os.chdir(ROOT); os.makedirs('results/storage', exist_ok=True)
w = int(sys.argv[1]) if len(sys.argv) > 1 else 4
tasks = []
for c in (0, 10, 30, 100, 300, 1000):
    for R, T in (('Andalusia', 'ElecH'), ('Ireland', 'ElecH'), ('Ireland', 'AllTech')):
        tag = f'{R}_{T}_demand_v2_s{c:g}'
        if not os.path.exists(f'results/storage/{tag}.json'):
            tasks.append(([ 'scripts/run_storage.py', R, T, 'v2', str(c), '0'], f'results/storage/log_{tag}.txt'))
def run(t):
    cmd, log = t
    with open(log, 'w') as f: subprocess.run([sys.executable] + cmd, stdout=f, stderr=subprocess.STDOUT)
print(len(tasks), 'runs', flush=True)
with ThreadPoolExecutor(w) as ex: list(ex.map(run, tasks))
open('results/storage/DONE_STORAGE.txt', 'w').write('DONE\n')
