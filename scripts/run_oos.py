"""Launch all out-of-sample evaluations. Usage: python scripts/run_oos.py <workers> [region|all]"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import sys, os, glob, subprocess
from concurrent.futures import ThreadPoolExecutor
os.chdir(ROOT); os.makedirs('results/oos', exist_ok=True)
w = int(sys.argv[1]) if len(sys.argv) > 1 else 2
reg = sys.argv[2] if len(sys.argv) > 2 else 'all'
tasks = [[f] for f in sorted(glob.glob('results/m2/*_*_*_*.json')) if reg in ('all', os.path.basename(f).split('_')[0])]
for R in ('Andalusia', 'Ireland'):
    if reg in ('all', R):
        for T in ('ElecH', 'AllTech'):
            for L in ('v2', 'v2wide'): tasks.append(['nominal', R, T, L])
def run(a):
    tag = '_'.join(os.path.basename(x).replace('.json', '') for x in a)
    with open(f'results/oos/log_{tag}.txt', 'w') as f:
        subprocess.run([sys.executable, 'src/oos.py'] + a, stdout=f, stderr=subprocess.STDOUT)
with ThreadPoolExecutor(w) as ex: list(ex.map(run, tasks))
open('results/oos/DONE.txt', 'w').write('DONE\n')
