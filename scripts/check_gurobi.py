"""Quick check that Pyomo can use Gurobi on this machine. Usage: python scripts/check_gurobi.py"""
import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import pyomo.environ as pe
m = pe.ConcreteModel(); m.x = pe.Var(domain=pe.NonNegativeIntegers); m.c = pe.Constraint(expr=m.x >= 2.5)
m.o = pe.Objective(expr=m.x)
s = pe.SolverFactory('appsi_gurobi'); print('available:', s.available())
s.solve(m); print('x =', pe.value(m.x), '(expected 3) -> Gurobi OK')
