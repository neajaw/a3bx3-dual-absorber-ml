"""Summary tables behind the figures (results/summary/*.csv).

Usage:  python analysis/make_summary.py   (run after ml/train_ml.py)
"""
import pandas as pd, numpy as np, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'data' / 'results.csv'; ML = ROOT / 'results' / 'ml'; OUTD = ROOT / 'results' / 'summary'
OUTD.mkdir(parents=True, exist_ok=True)
d=pd.read_csv(SRC); ok=d[d.status=='ok'].copy()
fam=lambda s: s.str[:2]
ok['pairing']=fam(ok.top_absorber)+' top / '+fam(ok.bottom_absorber)+' bottom'
def out(name,rows,inputs):
    pd.DataFrame(rows).to_csv(OUTD / f'{name}.csv', index=False)
r2=lambda x: None if pd.isna(x) else round(float(x),2)
# 1 pairing summary
g=ok.groupby('pairing').agg(devices=('PCE_pct','size'),median_PCE=('PCE_pct','median'),best_PCE=('PCE_pct','max'),median_Jsc=('Jsc_mAcm2','median'),median_Voc=('Voc_V','median'),median_FF=('FF_pct','median')).reset_index().sort_values('median_PCE',ascending=False)
out('pairings',[{k:(r2(v) if isinstance(v,(float,np.floating)) else (int(v) if isinstance(v,(np.integer,)) else v)) for k,v in r.items()} for r in g.to_dict('records')],'results.csv (5,222 converged devices)')
# 2 electron barrier bins
labels={'(-1.0, -0.2]':'below -0.2','(-0.2, 0.0]':'-0.2 to 0','(0.0, 0.1]':'0 to 0.1','(0.1, 0.2]':'0.1 to 0.2','(0.2, 0.3]':'0.2 to 0.3','(0.3, 0.4]':'0.3 to 0.4','(0.4, 1.0]':'above 0.4'}
ok['cbo']=pd.cut(ok.CBO_top_bottom_eV,[-1,-0.2,0,0.1,0.2,0.3,0.4,1]).astype(str).map(labels)
g=ok.groupby('cbo',sort=False).agg(devices=('Jsc_mAcm2','size'),median_Jsc=('Jsc_mAcm2','median'),median_PCE=('PCE_pct','median'))
g=g.reindex(list(labels.values())).reset_index().rename(columns={'cbo':'electron_barrier_eV'})
out('electron_barrier',[{'electron_barrier_eV':r['electron_barrier_eV'],'devices':int(r['devices']),'median_Jsc':r2(r['median_Jsc']),'median_PCE':r2(r['median_PCE'])} for r in g.to_dict('records')],'results.csv; CBO_top_bottom_eV = chi(bottom) - chi(top), positive = barrier for electrons leaving the bottom absorber')
# 3 hole barrier at HTL (Ba/Ba only to isolate effect)
bb=ok[ok.pairing=='Ba top / Ba bottom'].copy()
lab2={'(-2.0, -0.3]':'below -0.3','(-0.3, 0.0]':'-0.3 to 0','(0.0, 0.2]':'0 to 0.2','(0.2, 0.4]':'0.2 to 0.4','(0.4, 0.6]':'0.4 to 0.6','(0.6, 2.0]':'above 0.6'}
bb['vbo']=pd.cut(bb.VBO_bottom_HTL_eV,[-2,-0.3,0,0.2,0.4,0.6,2]).astype(str).map(lab2)
g=bb.groupby('vbo').agg(devices=('PCE_pct','size'),median_PCE=('PCE_pct','median')).reindex(list(lab2.values())).reset_index().rename(columns={'vbo':'hole_barrier_eV'})
out('hole_barrier',[{'hole_barrier_eV':r['hole_barrier_eV'],'devices':int(r['devices']),'median_PCE':r2(r['median_PCE'])} for r in g.to_dict('records')],'results.csv, Ba/Ba devices only; VBO_bottom_HTL_eV positive = barrier for holes')
# 4 ML metrics
m=pd.read_csv(f'{ML}/metrics.csv')
nm={'gradient_boosting':'Gradient boosting','random_forest':'Random forest','linear_offsets':'Physics baseline'}
sp={'random':'Random 20%','absorber':'Unseen absorber','ETL':'Unseen ETL','HTL':'Unseen HTL','halide':'Unseen halide'}
out('ml_accuracy',[{'test':sp[r['split']],'model':nm[r['model']],'R2':r2(r['R2']),'MAE_pct':r2(r['MAE']),'rank_corr':r2(r['spearman'])} for r in m.to_dict('records')],'ml_out/metrics.csv from train_ml.py (mean over held-out groups)')
pf=pd.read_csv(f'{ML}/metrics_per_fold.csv'); h=pf[(pf.model=='gradient_boosting')&(pf.split=='halide')]
out('ml_halide',[{'held_out':r['held_out'],'test_devices':int(r['n_test']),'R2':r2(r['R2']),'MAE_pct':r2(r['MAE'])} for r in h.to_dict('records')],'ml_out/metrics_per_fold.csv, gradient boosting')
# 5 convergence by ETL
c=pd.crosstab(d.ETL,d.status); c['total']=c.sum(axis=1)
rows=[{'ETL':e,'devices':int(c.loc[e,'total']),'converged':int(c.loc[e,'ok']),'failed':int(c.loc[e,'total']-c.loc[e,'ok']),'converged_pct':r2(100*c.loc[e,'ok']/c.loc[e,'total'])} for e in c.index]
rows.sort(key=lambda r:r['converged_pct'])
out('convergence',rows,'results.csv (all 5,760 devices; failed = did not converge or Voc at the 1.8 V sweep limit)')
# 6 top devices (one per distinct absorber pair+ETL, best HTL)
t=ok.sort_values('PCE_pct',ascending=False).drop_duplicates(['top_absorber','bottom_absorber']).head(10)
out('top_devices',[{'rank':i+1,'top':r['top_absorber'],'bottom':r['bottom_absorber'],'ETL':r['ETL'],'HTL':r['HTL'],'Voc_V':round(r['Voc_V'],3),'Jsc':r2(r['Jsc_mAcm2']),'FF':r2(r['FF_pct']),'PCE':r2(r['PCE_pct'])} for i,r in enumerate(t.to_dict('records'))],'results.csv; best device for each of the 10 best absorber pairs')
# 7 totals
out('totals',[{'simulated':int(len(d)),'converged':int((d.status=='ok').sum()),'failed':int((d.status!='ok').sum())}],'results.csv')
print(sorted(os.listdir(OUTD)))
