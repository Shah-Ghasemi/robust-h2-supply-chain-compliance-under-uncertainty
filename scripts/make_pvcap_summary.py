import os as _os, sys as _sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # repository root
_sys.path.insert(0, _os.path.join(ROOT, 'src')); _os.chdir(ROOT)
import json,os,pandas as pd
P='results/pvcap/'; R='results/'
def ref(reg,tech):
    dm=json.load(open(f'{R}m2/{reg}_{tech}_demand_v2wide.json')); cm=json.load(open(f'{R}m2/{reg}_{tech}_comply_v2wide.json'))
    tcsv={d:pd.read_csv(f'{R}oos/{reg}_{tech}_{d}_v2wide.csv') for d in ('nominal','demand','comply')}
    f=f'{R}decomp/{reg}_{tech}_v2wide_test.csv'
    if os.path.exists(f):
        dec=pd.read_csv(f); causes=dec.cause.value_counts().to_dict(); exc=float((tcsv['comply'].merge(dec,on=['year','draw']).query("cause=='coverable'").e_per_kg>3+1e-6).sum())
    else: causes={}; exc=float((tcsv['comply'].e_per_kg>3+1e-6).sum())
    return dict(cap=0.18,nom=dm['log'][0]['cost_nominal_per_kg'],dem=dm['cost_nominal_per_kg'],com=cm['cost_nominal_per_kg'],unc_tr=cm.get('n_uncoverable',0),
      te={k:v.cost_per_kg.mean() for k,v in tcsv.items()},ex={k:(v.e_per_kg>3+1e-6).mean() for k,v in tcsv.items()},nan=int(tcsv['comply'].e_per_kg.isna().sum()),causes=causes,ex_cov_comply=exc,solver='main analysis')
def new(reg,tech,cap):
    j=json.load(open(f'{P}{reg}_{tech}_cap{cap}.json')); t={x['design']:x for x in j['test']}
    csv={d:pd.read_csv(f'{P}{reg}_{tech}_cap{cap}_{d}_test.csv') for d in ('nominal','demand-robust','comply')}
    dec=pd.read_csv(f'{P}{reg}_{tech}_cap{cap}_decomp_test.csv'); dm=json.load(open(f'{R}m2/{reg}_{tech}_demand_v2wide.json'))
    m=csv['comply'].merge(dec,on=['year','draw'])
    return dict(cap=float(cap),nom=dm['log'][0]['cost_nominal_per_kg'],dem=dm['cost_nominal_per_kg'],com=j['m2']['cost_nominal_per_kg'],unc_tr=j['m2']['n_uncoverable'],
      te={'nominal':t['nominal']['cost_expected'],'demand':t['demand-robust']['cost_expected'],'comply':t['comply(new)']['cost_expected']},
      ex={'nominal':t['nominal']['emis_rate'],'demand':t['demand-robust']['emis_rate'],'comply':t['comply(new)']['emis_rate']},
      nan=int(csv['comply'].e_per_kg.isna().sum()),causes=j['test_causes'],ex_cov_comply=float((m[m.cause=='coverable'].e_per_kg>3+1e-6).sum()),solver=j['solver'])
rows=[]
for reg,tech,caps in [('Andalusia','ElecH',['0.100','0.080','0.063']),('Andalusia','AllTech',['0.100','0.080','0.063']),('Ireland','ElecH',['0.116'])]:
    for r in sorted([ref(reg,tech)]+[new(reg,tech,c) for c in caps],key=lambda x:-x['cap']):
        rows.append(dict(case=f'{reg} {tech}',cap=r['cap'],solver=r['solver'],unc_tr=r['unc_tr'],
          causes='/'.join(str(r['causes'].get(k,'-')) for k in ('coverable','demand','emission')),
          PoR=round(100*(r['dem']/r['nom']-1),1),PoC=round(100*(r['com']/r['dem']-1),1),PoR_t=round(100*(r['te']['demand']/r['te']['nominal']-1),1),PoC_t=round(100*(r['te']['comply']/r['te']['demand']-1),1),
          nom=round(r['nom'],3),com=round(r['com'],3),ex_nom=round(100*r['ex']['nominal'],1),ex_dem=round(100*r['ex']['demand'],1),ex_com=round(100*r['ex']['comply'],1),ex_cov=int(r['ex_cov_comply']),nan=r['nan']))
df=pd.DataFrame(rows);pd.set_option('display.width',250,'display.max_columns',30);print(df.to_string(index=False));df.to_csv('results/pvcap/summary_pvcap.csv',index=False)
