"""Attribution of the HWM RMSE gap by swapping groups of marks back to their 2.1.0 errors (or to the twin's level
for the hour-48 Delaware event). Groups are fixed by mechanism evidence in README.md, not by size of effect."""
import numpy as np, pandas as pd
t=pd.read_csv("logs/waves_diag_2026-12-22/marks_reach.csv"); t["hwm_id"]=t.hwm_id.astype(str)
rm=lambda e:float(np.sqrt((e**2).mean())); base3=rm(t.e_on3); base2=rm(t.e_on2); print("RMSE 3.0 %.4f  2.1.0 %.4f  gap %+.4f (n %d)"%(base3,base2,base3-base2,len(t)))
G={"A hour-48 Delaware event (marks lon<-74.8, lat<39.3 where premier-twin > 0.05 m)":t[(t.lon<-74.8)&(t.lat<39.3)&(t.rain3.abs()>.05)].hwm_id.tolist(),
   "B lost wave overtopping, Monmouth lakes/runup (south_coast)":t[t.basin=="south_coast"].hwm_id.tolist(),
   "C Keansburg 6154 + 6155 (not waves, nybays README)":["6154","6155"],
   "D Newark Bay + rivers (old chart rule, waves-off pair)":t[t.basin.isin(["newark_bay","arthur_kill_nj","raritan_river","delaware_river"])].hwm_id.tolist()}
tot=((t.e_on3**2)-(t.e_on2**2)).sum(); e=t.e_on3.copy(); cum=e.copy()
for n,ids in G.items():
    m=t.hwm_id.isin(ids); x=e.copy(); x[m]=t.e_on2[m]; cum[m]=t.e_on2[m]
    sh=((t.e_on3[m]**2)-(t.e_on2[m]**2)).sum()/tot
    print("%-75s n=%2d ids %s\n      share of squared-error change %+.2f ; RMSE if swapped alone %.4f (gap %+.4f) ; cumulative %.4f (gap %+.4f)"%(n,m.sum(),",".join(ids[:8]),sh,rm(x),rm(x)-base2,rm(cum),rm(cum)-base2))
m=t.hwm_id.isin(G[list(G)[0]]); x=e.copy(); x[m]=(t.wse_ro3-t.elev_m)[m]; print("A with the TWIN's level instead of 2.1.0's: RMSE %.4f (change %+.4f)"%(rm(x),rm(x)-base3))
rest=~t.hwm_id.isin(sum(G.values(),[])); print("remaining %d marks: RMSE 3.0 %.4f 2.1.0 %.4f gap %+.4f ; median d_on %+.3f ; n better %d worse %d"%(rest.sum(),rm(t.e_on3[rest]),rm(t.e_on2[rest]),rm(t.e_on3[rest])-rm(t.e_on2[rest]),t.d_on[rest].median(),(t.e_on3[rest].abs()<t.e_on2[rest].abs()).sum(),(t.e_on3[rest].abs()>t.e_on2[rest].abs()).sum()))
# paired bootstrap of the gap without B's runup mark 6121, and without A+B+C
rng=np.random.default_rng(20261222)
def boot(mask):
    a=t.e_on3[mask].values; b=t.e_on2[mask].values; n=len(a); i=rng.integers(0,n,(20000,n)); d=np.sqrt((a[i]**2).mean(1))-np.sqrt((b[i]**2).mean(1)); return rm(a)-rm(b),np.percentile(d,[2.5,97.5])
for lab,mask in (("all",t.hwm_id.notna()),("without 6121",t.hwm_id!="6121"),("without A+B+C",~t.hwm_id.isin(G[list(G)[0]]+G[list(G)[1]]+G[list(G)[2]])),("without A+B+C+D",rest)):
    d,ci=boot(mask); print("paired gap %-18s n=%3d  %+.4f [%+.4f, %+.4f]"%(lab,mask.sum(),d,ci[0],ci[1]))
