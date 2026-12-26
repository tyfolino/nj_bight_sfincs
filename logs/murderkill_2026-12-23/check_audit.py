"""My own check of the audit's viscosity numbers (not its script): run3 / nvf1 / visc0 raw 1-min his, and where Greenwich's observations stop."""
import netCDF4 as nc, numpy as np, warnings
from nj_sfincs import domain
from nj_sfincs.validate.metrics import _obs_series
warnings.filterwarnings("ignore")
R="/cache/home/tpj8/nj_bight_sfincs/"; J="/scratch/tpj8/fable_review_2026-12-23/job/"
D=dict(run3=R+"experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012",nvf1=J+"nvf1",visc0=J+"visc0")
t0=np.datetime64("2012-10-28"); S={}
for k,d in D.items():
    f=nc.Dataset(d+"/sfincs_his.nc"); n=[b"".join(np.ma.filled(r,b" ")).decode().strip() for r in f["station_name"][:]]
    t=np.asarray(nc.num2date(f["time"][:],f["time"].units,only_use_cftime_datetimes=False),"datetime64[s]"); h=(t-t0)/np.timedelta64(1,"h")
    z=np.ma.filled(f["point_zs"][:].astype(float),np.nan); z[abs(z)>50]=np.nan; S[k]=(h,z,n); print(k,"last hour",round(float(h[np.isfinite(z).any(1)].max()),2),"stations",len(n))
names=[x for x in S["run3"][2] if x in S["nvf1"][2]]; q=np.arange(3,6.001,1/6); w=np.arange(2,13.001,1/6); J10={k:{} for k in S}
G=lambda k,x,g: np.interp(g,S[k][0],S[k][1][:,S[k][2].index(x)])
obs={g.name:g for g in domain.active().obs_gauges}
print(f"{'gauge':34s} obs_max/n | max run3 nvf1 visc0 | range run3 nvf1 visc0 | J10 run3 nvf1 visc0")
for x in names:
    v={k:G(k,x,w) for k in S}
    if not np.isfinite(v["run3"]).all(): continue
    for k in S: J10[k][x]=np.std(np.diff(G(k,x,q),2))
    try:
        o=_obs_series(obs[x]); oh=(np.asarray(o[0],"datetime64[s]")-t0)/np.timedelta64(1,"h"); ov=np.asarray(o[1],float); m=np.isfinite(ov)&(oh>=2)&(oh<=13); om=f"{ov[m].max():.2f}/{m.sum()}" if m.sum() else "-"
        if "greenwich" in x: print("GREENWICH obs hours 24-34:",np.round(oh[np.isfinite(ov)&(oh>24)&(oh<34)],2)[-3:],"last obs overall",oh[np.isfinite(ov)].max().round(1))
    except Exception as e: om="none"
    if max(abs(np.ptp(v[k])-np.ptp(v["run3"])) for k in S)>.05 or max(J10[k][x] for k in S)>.05 or "frederica" in x:
        print(f"{x:34s} {om:>9s} | "+" ".join(f"{v[k].max():5.2f}" for k in S)+" | "+" ".join(f"{np.ptp(v[k]):5.2f}" for k in S)+" | "+" ".join(f"{J10[k][x]:.3f}" for k in S))
for k in S: a=np.array(list(J10[k].values())); print(k,"sum J10",a.sum().round(3),"n",len(a),"gauges>0.05",(a>.05).sum())
