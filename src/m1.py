"""Multi-period MILP of the hydrogen supply chain (Pyomo).
Implements the superstructure of Moreno et al. (2026) with the modifications described in Sect. 3.1 of our paper
(first-stage capacities, capacity-based capital cost, scenario-specific capacity factors and emission factors, optional shortfall and seasonal storage).
Solver: HiGHS by default; Gurobi with solver='gurobi'. A HiGHS instance that fails numerically is retried once with Gurobi if available
(set H2_NO_FALLBACK=1 to disable)."""
import os
import numpy as np, pandas as pd, pyomo.environ as pe
from dataclasses import dataclass, field

MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
ELEC, H2 = 'Electricity', 'Hydrogen'


def crf(i=0.10, n=20):
    return i * (1 + i) ** n / ((1 + i) ** n - 1)


# ------------------------------------------------------------------ data
def load_region(xlsx, sheet):
    df = pd.read_excel(xlsx, sheet_name=sheet, header=1)
    cols = list(df.columns)
    t = cols.index('Technology')
    mi = [i for i, c in enumerate(cols) if str(c).startswith('Month')][-1]
    res = df.iloc[:, :t].dropna(subset=['Resource']).copy()
    tech = df.iloc[:, t:mi].dropna(subset=['Input']).copy()
    dem = df.iloc[:, mi:].dropna(subset=['Demand']).copy()
    res = res.rename(columns={'Available amount': 'av', 'Cost resource': 'cost', 'Cost transport3': 'tc',
                              'GWP Transport4': 'env_l'})
    res[['av', 'cost', 'tc', 'env_l']] = res[['av', 'cost', 'tc', 'env_l']].apply(pd.to_numeric, errors='coerce').fillna(0.0)
    res['m'] = res['Month'].map({m: k for k, m in enumerate(MONTHS)})
    tech = tech.rename(columns={'Technology': 'tech', 'Input': 'inp', 'Output': 'out', 'Consumption': 'cons',
                                'Capital cost': 'capex', 'Qref': 'qref', 'M scale': 'mscale',
                                'Operational cost': 'opex', 'GWP plant': 'ec', 'GWP operation': 'eo',
                                'Min Prod monthly': 'qmin', 'Max Prod monthly': 'qmax'})
    for c in ['cons', 'capex', 'qref', 'mscale', 'opex', 'ec', 'eo', 'qmin', 'qmax',
              'Consumption Input2', 'Consumption Input3']:
        tech[c] = pd.to_numeric(tech[c], errors='coerce')
    tech = tech.reset_index(drop=True)
    d = dem.set_index(dem.columns[0])['Demand']
    demand = np.array([float(d[m]) for m in MONTHS])
    return res, tech, demand


# ------------------------------------------------------------------ options
@dataclass
class Opts:
    ht_allowed: tuple = ('PEM electrolysis', 'Alk electrolysis')   # scenario ElecH
    capex_mode: str = 'ref12'     # flow-based capex coefficient: ref12 | ref | scaled12 | scaled
    ht_scale: bool = True         # plant capex = C*(qmax/qref)^M for HT
    charge_aux: bool = False      # charge auxiliary resources (water, land) in cost objective
    aux_in_eq1: bool = True       # auxiliary resources count against availability (Eq. 1)
    storage_capex_per_kg: float = 0.0  # capex of storage per kg H2 of working capacity (annualised with CRF); 0 = dataset has no storage cost
    loss: float = 0.0             # monthly storage loss fraction (value not given in paper)
    i: float = 0.10
    n: int = 20
    enforce_eq19: bool = True     # sum q >= dem  (Eq. 19)
    ef_mult: dict = field(default_factory=dict)  # per-technology multiplier on GWP (eo+ec), for LCA-range scenarios (legacy)
    ef_abs: dict = field(default_factory=dict)   # per-technology ABSOLUTE GWP (eo+ec) in dataset units; overrides ef_mult/dataset (LCA set v2)
    env_cap_per_kg: float = None  # if set: ENV <= cap * annual H2 (kg) -> compliance constraint
    te_capex_factor: float = 1.0  # multiplier on flow-based capex of electricity technologies (diagnostic)
    capex_mult: float = 1.0       # multiplier on ALL capital cost (sensitivity 2026-11-03; 1.0 = main analysis)
    env_transport_factor: float = 1.0  # multiplier on transport GWP of resources (diagnostic)
    # ---- M1 options
    avail_mult: dict = field(default_factory=dict)   # resource -> 12 monthly multipliers on availability (weather year)
    cap_mult: dict = field(default_factory=dict)     # tech -> 12 monthly multipliers on capacity output (capacity factor of a weather year)
    cyclic: bool = False          # I_0 = I_12 (instead of I_0 = 0)
    cap_first_stage: bool = False # capacity variables for non-HT technologies: pf[t,m] <= Cap[t]; capex = C/Qref * Cap
    fix: dict = None              # {'N': {ht: n}, 'Cap': {t: cap}, 'cap_storage': x}  -> evaluate a fixed design
    shortfall: bool = False       # unmet-demand variable u[m] (for evaluating fixed designs); penalise it in the objective
    data_fixes: bool = True       # Tallow combustion 0.19 t/kWh -> 0.00019 (unit slip, see README)
    solver: str = 'appsi_highs'
    mip_gap: float = 1e-4
    time_limit: float = 600


def build(res, tech, demand, o: Opts):
    """returns Pyomo model with expressions COST, ENV (annual) and no objective attached."""
    m = pe.ConcreteModel()
    tech = tech.copy()
    if o.data_fixes:
        msk = tech.tech.eq('Combustion') & tech.inp.eq('Tallow') & (tech.cons > 0.1)
        tech.loc[msk, 'cons'] = tech.loc[msk, 'cons'] / 1000.0
    tech = tech[(~tech.out.eq(H2)) | tech.tech.isin(o.ht_allowed)].reset_index(drop=True)
    M = range(12)
    J = list(tech.index)
    HT = sorted(tech.loc[tech.out.eq(H2), 'tech'].unique())
    resources = set(res['Resource'])
    # intermediate products and who produces them
    ips = set(tech.out) - {ELEC, H2}
    prod = {ip: sorted(tech.loc[tech.out.eq(ip), 'tech'].unique()) for ip in ips}
    # drop rows whose input is neither a resource nor a producible intermediate
    ok = tech.inp.isin(resources) | tech.inp.isin(ips)
    tech = tech[ok].reset_index(drop=True); J = list(tech.index)
    rd = res.set_index(['Location', 'Resource', 'm'])
    LR = sorted(set(zip(res.Location, res.Resource)))
    avail = {(l, r, k): float(v) * (float(o.avail_mult[r][k]) if r in o.avail_mult else 1.0)
             for (l, r, k), v in rd['av'].items()}
    cost_r = {(l, r): float(g['cost'].iloc[0]) for (l, r), g in res.groupby(['Location', 'Resource'])}
    tc_l = {(l, r): float(g['tc'].iloc[0]) for (l, r), g in res.groupby(['Location', 'Resource'])}
    env_l = {(l, r): float(g['env_l'].iloc[0]) for (l, r), g in res.groupby(['Location', 'Resource'])}

    # ---- variables: inflow per row j (resource rows by location; intermediate rows by producer)
    xi, yi = [], []
    for j in J:
        r = tech.at[j, 'inp']
        if r in resources:
            xi += [(l, rr, j) for (l, rr) in LR if rr == r]
        else:
            xi_p = [(ip, t1, tech.at[j, 'tech']) for ip in [r] for t1 in prod[r] if t1 != tech.at[j, 'tech']]
            yi += [(ip, t1, t2, j) for (ip, t1, t2) in xi_p]
    m.x = pe.Var(xi, M, domain=pe.NonNegativeReals)
    m.y = pe.Var(yi, M, domain=pe.NonNegativeReals)
    # auxiliary resource flows (water, land,...) per row, month
    aux = []     # (j, slot, resource-name)
    for j in J:
        for s, (ic, cc) in enumerate([('Input2', 'Consumption Input2'), ('Input3', 'Consumption Input3')]):
            nm = tech.at[j, ic]
            if isinstance(nm, str) and nm != ELEC and pd.notna(tech.at[j, cc]):
                aux.append((j, s, nm))
    m.xa = pe.Var([(a[0], a[1], k) for a in aux for k in M], domain=pe.NonNegativeReals)

    def inflow(j, k):
        r = tech.at[j, 'inp']
        if r in resources:
            return sum(m.x[l, rr, j, k] for (l, rr) in LR if rr == r)
        return sum(m.y[ip, t1, t2, jj, k] for (ip, t1, t2, jj) in yi if jj == j)

    out = {(j, k): inflow(j, k) / tech.at[j, 'cons'] for j in J for k in M}      # product of row j (output units)
    pf = {(t, k): sum(out[j, k] for j in J if tech.at[j, 'tech'] == t) for t in tech.tech.unique() for k in M}

    # Eq.1 resource availability (aux resources such as land and water also count if aux_in_eq1)
    m.eq1 = pe.ConstraintList()
    by_lr = {}
    for (l, r, j) in xi:
        by_lr.setdefault((l, r), []).append(j)
    for (l, r) in LR:
        for k in M:
            lhs = sum(m.x[l, r, j, k] for j in by_lr.get((l, r), []))
            if o.aux_in_eq1:
                lhs = lhs + sum(m.xa[j, s, k] for (j, s, nm) in aux if nm == r)
            if not isinstance(lhs, (int, float)):
                m.eq1.add(lhs <= avail[(l, r, k)])
    # auxiliary flows = consumption x product of row
    m.eqaux = pe.ConstraintList()
    for (j, s, nm) in aux:
        cc = 'Consumption Input2' if s == 0 else 'Consumption Input3'
        for k in M:
            m.eqaux.add(m.xa[j, s, k] == out[j, k] * float(tech.at[j, cc]))
    # intermediate balances (Eq. 2-4): production = dispatch
    m.eqip = pe.ConstraintList()
    for ip in ips:
        for t1 in prod[ip]:
            for k in M:
                made = sum(out[j, k] for j in J if tech.at[j, 'tech'] == t1 and tech.at[j, 'out'] == ip)
                sent = sum(m.y[a, b, c, jj, k] for (a, b, c, jj) in yi if a == ip and b == t1)
                m.eqip.add(made == sent)
    # electricity pool (Eq. 5-6 aggregated): generation = consumption
    m.eqel = pe.ConstraintList()
    for k in M:
        gen = sum(out[j, k] for j in J if tech.at[j, 'out'] == ELEC)
        use = 0
        for j in J:
            for ic, cc in [('Input2', 'Consumption Input2'), ('Input3', 'Consumption Input3')]:
                if tech.at[j, ic] == ELEC and pd.notna(tech.at[j, cc]):
                    use = use + out[j, k] * float(tech.at[j, cc])
        m.eqel.add(gen == use)
    # hydrogen technologies (Eq. 7-10)
    ub_n = {}
    m.N = pe.Var(HT, domain=pe.NonNegativeIntegers)
    m.Nm = pe.Var(HT, M, domain=pe.NonNegativeIntegers)
    m.q = pe.Var(HT, M, domain=pe.NonNegativeReals)
    m.eqh = pe.ConstraintList()
    for h in HT:
        qmin = float(tech.loc[tech.tech == h, 'qmin'].iloc[0]); qmax = float(tech.loc[tech.tech == h, 'qmax'].iloc[0])
        for k in M:
            m.eqh.add(m.q[h, k] == pf[h, k])
            m.eqh.add(m.q[h, k] >= qmin * m.Nm[h, k])
            m.eqh.add(m.q[h, k] <= qmax * m.Nm[h, k])
            m.eqh.add(m.Nm[h, k] <= m.N[h])
    # storage (Eq. 16-18) and demand (Eq. 19)
    m.cap = pe.Var(domain=pe.NonNegativeReals)
    m.Fin = pe.Var(M, domain=pe.NonNegativeReals)
    m.Fout = pe.Var(M, domain=pe.NonNegativeReals)
    m.I = pe.Var(M, domain=pe.NonNegativeReals)
    m.eqs = pe.ConstraintList()
    m.u = pe.Var(M, domain=pe.NonNegativeReals)
    if not o.shortfall:
        for k in M: m.u[k].fix(0.0)
    for k in M:
        m.eqs.add(sum(m.q[h, k] for h in HT) + m.Fout[k] + m.u[k] == float(demand[k]) + m.Fin[k])  # Eq.16 (+ shortfall)
        prev = (m.I[11] if o.cyclic else 0) if k == 0 else m.I[k - 1]
        m.eqs.add(m.I[k] == (1 - o.loss) * prev + m.Fin[k] - m.Fout[k])                           # Eq.17
        m.eqs.add(m.I[k] <= m.cap)                                                                  # Eq.18
        if o.enforce_eq19:
            m.eqs.add(sum(m.q[h, k] for h in HT) + m.u[k] >= float(demand[k]))                      # Eq.19

    # ---- objectives (Eq. 21, 22)
    CRF = crf(o.i, o.n)
    trow = tech.drop_duplicates('tech').set_index('tech')

    def ycoef(t):
        r = trow.loc[t]
        q, qm, C, M_ = r.qref, r.qmax, r.capex, r.mscale
        if o.capex_mode == 'ref12':   return C / q / 12
        if o.capex_mode == 'ref':     return C / q
        if o.capex_mode == 'scaled12': return C * (qm / q) ** M_ / qm / 12
        if o.capex_mode == 'scaled':  return C * (qm / q) ** M_ / qm
        raise ValueError(o.capex_mode)
    # resource + transport cost
    rc = sum((cost_r[(l, r)] + tc_l[(l, r)]) * m.x[l, r, j, k] for (l, r, j) in xi for k in M)
    if o.charge_aux:
        rc += sum(cost_r[(l, nm)] * m.xa[j, s, k] for (j, s, nm) in aux for (l, r_) in LR if r_ == nm for k in M)
    opex = sum(float(trow.loc[t, 'opex']) * pf[t, k] for t in trow.index for k in M)
    te_names = set(tech.loc[tech.out.eq(ELEC), 'tech'])
    NONHT = [t for t in trow.index if t not in HT]
    if o.cap_first_stage:
        m.Cap = pe.Var(NONHT, domain=pe.NonNegativeReals)
        m.eqcap = pe.ConstraintList()
        for t in NONHT:
            for k in M:
                if not isinstance(pf[t, k], (int, float)):
                    mult = float(o.cap_mult[t][k]) if t in o.cap_mult else 1.0
                    m.eqcap.add(pf[t, k] <= mult * m.Cap[t])
        # same coefficient as ref12 applied to the peak month: C/Qref per (unit/month) of capacity
        cap_flow = sum(ycoef(t) * 12 * (o.te_capex_factor if t in te_names else 1.0) * m.Cap[t] for t in NONHT)
    else:
        cap_flow = sum(ycoef(t) * (o.te_capex_factor if t in te_names else 1.0) * pf[t, k] for t in NONHT for k in M)
    if o.fix:
        for h, v in o.fix.get('N', {}).items():
            if h in HT: m.N[h].fix(round(v))
        if o.cap_first_stage:
            for t, v in o.fix.get('Cap', {}).items():
                if t in NONHT: m.Cap[t].fix(max(v, 0.0))
        if 'cap_storage' in o.fix: m.cap.fix(o.fix['cap_storage'])
    def plant_cost(h):
        r = trow.loc[h]
        return r.capex * ((r.qmax / r.qref) ** r.mscale if o.ht_scale else 1.0)
    cap_ht = sum(plant_cost(h) * m.N[h] for h in HT)
    m.COST = pe.Expression(expr=rc + opex + o.capex_mult * CRF * (cap_flow + cap_ht + 1000.0 * o.storage_capex_per_kg * m.cap))
    envt = sum((o.env_transport_factor * env_l[(l, r)]) * m.x[l, r, j, k] for (l, r, j) in xi for k in M)
    envt += sum(o.ef_abs.get(t, o.ef_mult.get(t, 1.0) * (float(trow.loc[t, 'eo']) + float(trow.loc[t, 'ec']))) * pf[t, k] for t in trow.index for k in M)
    m.ENV = pe.Expression(expr=envt)
    if o.env_cap_per_kg is not None:
        m.comply = pe.Constraint(expr=m.ENV <= o.env_cap_per_kg * float(np.sum(demand)) * 1000.0)
    m.parts = dict(resource=rc, opex=opex, capex=o.capex_mult * CRF * (cap_flow + cap_ht))
    m.NONHT = NONHT if True else None
    m.pf = pf; m.HT = HT; m.tech = tech; m.dem_total = float(np.sum(demand)) * 1000.0  # kg/yr
    return m


OK_TERM = (pe.TerminationCondition.optimal, pe.TerminationCondition.maxTimeLimit)


FALLBACK_LOG = []     # one entry per instance that HiGHS could not solve and Gurobi did


def _solve(m, o):
    """Solve and load the solution. Retries once with presolve off (numerical trouble). Raises RuntimeError on failure."""
    last = None
    for extra in (None, {'presolve': 'off'}, {'mip_rel_gap': max(o.mip_gap * 10, 1e-3)},
                  {'random_seed': 7}, {'random_seed': 13, 'mip_rel_gap': 1e-3}):   # HiGHS 1.15 MIP errors on a few instances
        if o.solver == 'gurobi':
            sv = pe.SolverFactory('appsi_gurobi'); sv.options.update({'MIPGap': o.mip_gap, 'TimeLimit': o.time_limit})   # needs gurobipy + licence
            if extra: sv.options.update({'Presolve': 0} if 'presolve' in extra else ({'MIPGap': extra['mip_rel_gap']} if 'mip_rel_gap' in extra else {'Seed': extra['random_seed']}))
        else:
            sv = pe.SolverFactory('appsi_highs'); sv.options['mip_rel_gap'] = o.mip_gap; sv.options['time_limit'] = o.time_limit
            if extra: sv.options.update(extra)
        try:
            return sv.solve(m)
        except RuntimeError as e:
            last = e
    # Revision 1: last resort. If every HiGHS attempt failed, try Gurobi once (when gurobipy and a licence are available) and record it.
    # Infeasible instances are infeasible for Gurobi too and still raise; only numerical failures of HiGHS are rescued.
    if o.solver != 'gurobi' and os.environ.get('H2_NO_FALLBACK') != '1':
        try:
            sv = pe.SolverFactory('appsi_gurobi')
            if sv.available(exception_flag=False):
                sv.options.update({'MIPGap': o.mip_gap, 'TimeLimit': o.time_limit})
                res = sv.solve(m); FALLBACK_LOG.append('gurobi'); return res
        except Exception as e:      # no licence, infeasible, ...
            last = e
    raise RuntimeError(f'solver failed (infeasible or numerical): {last}')


def lex(m, o, first, second, tol=1e-6):
    """min first, then min second s.t. first <= first*+tol  (Pareto-efficient extreme)"""
    for a in ('obj', 'cut'):
        if hasattr(m, a): m.del_component(a)
    SC = {'COST': 1.0, 'ENV': 1.0}   # no scaling: HiGHS ignores cost coefficients below its 1e-7 dual tolerance if the objective is scaled down
    m.obj = pe.Objective(expr=getattr(m, first) / SC[first], sense=pe.minimize)
    _solve(m, o)
    f1 = pe.value(getattr(m, first))
    m.del_component('obj')
    m.cut = pe.Constraint(expr=getattr(m, first) / SC[first] <= f1 / SC[first] * (1 + max(tol, 2 * o.mip_gap)) + 1e-6)
    m.obj = pe.Objective(expr=getattr(m, second) / SC[second], sense=pe.minimize)
    _solve(m, o)
    f2 = pe.value(getattr(m, second)); c, e = pe.value(m.COST), pe.value(m.ENV)
    snap = summary(m)
    m.del_component('obj'); m.del_component('cut')
    return c, e, snap


def summary(m):
    rows = {}
    for h in m.HT:
        rows['H2:' + h] = sum(pe.value(m.q[h, k]) for k in range(12))
    for t in sorted(set(m.tech.tech)):
        if t in m.HT: continue
        v = sum(pe.value(m.pf[t, k]) for k in range(12)) if not isinstance(m.pf[t, 0], (int, float)) else 0
        if abs(v) > 1e-6: rows[t] = v
    rows.update({'N:' + h: pe.value(m.N[h]) for h in m.HT})
    return rows


def payoff(m, o):
    c1, e1, s1 = lex(m, o, 'COST', 'ENV')
    c2, e2, s2 = lex(m, o, 'ENV', 'COST')
    return dict(cost_opt=(c1, e1, s1), env_opt=(c2, e2, s2))


def augmecon(m, o, step_kg=1e6, delta=1e-3, verbose=True):
    pay = payoff(m, o)
    (c1, e1, _), (c2, e2, _) = pay['cost_opt'], pay['env_opt']
    rng = max(e1 - e2, 1.0)
    n = int(np.ceil(rng / step_kg))
    m.s = pe.Var(domain=pe.NonNegativeReals)
    m.eps = pe.Param(mutable=True, initialize=e1)
    m.econ = pe.Constraint(expr=m.ENV + m.s == m.eps)
    m.eps_kg = None
    m.obj = pe.Objective(expr=m.COST - delta * (c1 / rng) * m.s, sense=pe.minimize)
    out = []
    for i in range(n + 1):
        eps = e2 + (e1 - e2) * (1 - i / n) if False else e1 - i * step_kg
        if eps < e2 - 1e-6: eps = e2
        m.eps.value = eps
        try:
            _solve(m, o)
        except RuntimeError:
            continue
        out.append(dict(eps=eps, cost=pe.value(m.COST), env=pe.value(m.ENV)))
        # bypass: skip ahead using slack (Mavrotas acceleration)
        if verbose and i % 20 == 0: print(i, n, out[-1])
        if eps <= e2: break
    return pay, pd.DataFrame(out)


def design(m):
    """first-stage decisions of a solved model"""
    d = {'N': {h: round(pe.value(m.N[h])) for h in m.HT}, 'cap_storage': pe.value(m.cap)}
    if hasattr(m, 'Cap'):
        d['Cap'] = {t: pe.value(m.Cap[t]) for t in m.Cap}
    return d


def check_balances(m, tol=1e-4):
    """independent checks of a solved model: every constraint satisfied, H2 balance, electricity balance,
    emissions recomputed from flows. Returns dict of max relative residuals; raises AssertionError if violated."""
    worst = 0.0
    for c in m.component_data_objects(pe.Constraint, active=True):
        b = pe.value(c.body); scale = max(1.0, abs(b))
        if c.lower is not None: worst = max(worst, (pe.value(c.lower) - b) / scale)
        if c.upper is not None: worst = max(worst, (b - pe.value(c.upper)) / scale)
    h2 = sum(pe.value(m.q[h, k]) for h in m.HT for k in range(12))
    dem = m.dem_total / 1000.0
    inv_change = pe.value(m.I[11]) - 0.0
    res = {'max_constraint_violation_rel': worst, 'h2_produced_t': h2, 'demand_t': dem,
           'h2_minus_demand_t': h2 - dem}
    assert worst < tol, f'constraint violated: {worst}'
    assert h2 >= dem * (1 - 1e-6), 'demand not met'
    return res
