"""Split the 3.0 - 2.1.0 waves-on per-mark difference into the part already in the waves-off pair
(mesh + bed + structures) and the part waves add (difference of wave effects). Reads per_mark4.csv."""
import numpy as np, pandas as pd
t=pd.read_csv("logs/waves_diag_2026-12-22/per_mark4.csv")
t["d_on"]=t.wse_on3-t.wse_on2; t["d_off"]=t.wse_off3-t.wse_off2; t["d_wave"]=t.d_on-t.d_off
t["w3"]=t.wse_on3-t.wse_off3; t["w2"]=t.wse_on2-t.wse_off2; t["rain3"]=t.wse_on3-t.wse_ro3
rm=lambda e:np.sqrt((e**2).mean())
n=len(t); print("n",n)
print("RMSE on3 %.4f on2 %.4f off3 %.4f off2 %.4f ro3 %.4f"%tuple(rm(t["e_"+k]) for k in ("on3","on2","off3","off2","ro3")))
# counterfactual: 2.1.0 waves-on + the waves-off shift (what 3.0 would score if waves added the same as in 2.x)
cf=t.e_on2+t.d_off; print("counterfactual 2.1.0-on + waves-off shift: RMSE %.4f  -> off-pair part %+.4f, wave part %+.4f"%(rm(cf),rm(cf)-rm(t.e_on2),rm(t.e_on3)-rm(cf)))
cf2=t.e_on2+t.d_wave; print("other order: 2.1.0-on + wave part first: RMSE %.4f -> wave part %+.4f, off part %+.4f"%(rm(cf2),rm(cf2)-rm(t.e_on2),rm(t.e_on3)-rm(cf2)))
# squared-error contribution per mark
t["dse"]=(t.e_on3**2-t.e_on2**2); tot=t.dse.sum()
print("sum of squared-error change %.3f m2 (MSE %.5f -> %.5f)"%(tot,(t.e_on2**2).mean(),(t.e_on3**2).mean()))
pd.set_option("display.width",250); pd.set_option("display.max_rows",200)
s=t.reindex(t.dse.abs().sort_values(ascending=False).index)
s["share"]=s.dse/tot
c=["hwm_id","lon","lat","basin","elev_m","e_on2","e_on3","d_on","d_off","d_wave","w2","w3","rain3","wet_on3","wet_on2","wet_off3","wet_off2","share","note_kind","flags"]
print(s[c].head(25).round(3).to_string())
for k in (1,2,3,4,6,8,10):
    q=t.drop(s.index[:k]); print("drop top %d |dSE| marks: RMSE 3.0 %.4f 2.1.0 %.4f  d %+.4f"%(k,rm(q.e_on3),rm(q.e_on2),rm(q.e_on3)-rm(q.e_on2)))
print("\nby basin: n, mean d_on, mean d_off, mean d_wave, mean w2, mean w3, SE share")
g=t.groupby("basin").agg(n=("d_on","size"),d_on=("d_on","mean"),d_off=("d_off","mean"),d_wave=("d_wave","mean"),w2=("w2","mean"),w3=("w3","mean"),dse=("dse","sum"))
g["share"]=g.dse/tot; print(g.round(3).to_string())
print("\n|d_wave| quantiles",t.d_wave.abs().quantile([.5,.75,.9,.95]).round(3).to_dict(), " n(|d_wave|>0.1)",(t.d_wave.abs()>.1).sum(), " n(|d_off|>0.1)",(t.d_off.abs()>.1).sum())
print("median d_wave %.3f mean %.3f ; median d_off %.3f mean %.3f"%(t.d_wave.median(),t.d_wave.mean(),t.d_off.median(),t.d_off.mean()))
t.to_csv("logs/waves_diag_2026-12-22/decompose.csv",index=False)
