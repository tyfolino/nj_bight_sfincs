"""Gauge peak errors: 3.0 premier / rain-off twin / waves-off vs 2.1.0 premier + waves-off, from metrics.csv
(peak_err_* keys, plain reading: every gauge with a value in all rows). Then the Cape May 10-min series."""
import numpy as np, pandas as pd, xarray as xr
T="+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
m3=pd.read_csv("experiments/nj3r_bed2012b/metrics.csv",index_col=0); m2=pd.read_csv("experiments/nj2w_bed2012_final/metrics.csv",index_col=0)
m2=m2[~m2.index.duplicated(keep="last")]
rows={"on3":m3.loc["p4-premier+river-iv+struct-registry2012"],"ro3":m3.loc["p4-premier+rain-off+river-iv+struct-registry2012"],
      "off3":m3.loc["p4-nowaves+river-iv+struct-registry2012"],"on2":m2.loc["p4-premier"+T],"off2":m2.loc["p4-nowaves"+T]}
for k in ("gauge_peak_rmse_m","peak_err_rmse_m","p26_gauge_peak_rmse_m"):
    print(k,{a:r.get(k) for a,r in rows.items()})
print([c for c in m3.columns if "rmse" in c.lower() and ("peak" in c.lower() or "gauge" in c.lower())][:30])
cols=[c for c in m3.columns if c.startswith("peak_err_") and c.endswith("_m") and "rmse" not in c]
g=pd.DataFrame({a:pd.to_numeric(r.reindex(cols),errors="coerce") for a,r in rows.items()}).dropna()
g.index=[c[9:-2] for c in g.index]
print("n gauges",len(g)); print("RMSE",(g**2).mean().pow(.5).round(3).to_dict())
g["d_on"]=g.on3-g.on2; g["d_off"]=g.off3-g.off2; g["rain3"]=g.on3-g.ro3
pd.set_option("display.width",200); pd.set_option("display.max_rows",100)
print(g.reindex((g.on3.abs()-g.on2.abs()).sort_values(ascending=False).index).round(3).to_string())
for drop in (["noaa_cape_may"],):
    q=g.drop([d for d in drop if d in g.index]); print("without",drop,"RMSE",(q[["on3","ro3","off3","on2","off2"]]**2).mean().pow(.5).round(3).to_dict())
g.to_csv("logs/waves_diag_2026-12-22/gauges.csv")
