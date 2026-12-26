"""Observed vs model at OBSERVED times only: (1) hours 2-13 high water and range, viscosity cuts; (2) hours 13-38 M2 fit, bed cuts (Greenwich gap)."""
import netCDF4 as nc, numpy as np, warnings, glob, re
from nj_sfincs import domain
from nj_sfincs.validate.metrics import _obs_series
warnings.filterwarnings("ignore")
R="/cache/home/tpj8/nj_bight_sfincs/"; J="/scratch/tpj8/fable_review_2026-12-23/job/"
D=dict(run3=R+"experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012",nvf1=J+"nvf1",visc0=J+"visc0")
src=open(R+"logs/murderkill_2026-12-23/window_check.py").read(); m=re.findall(r'["\'](/scratch/[^"\']*)["\']',src); print("paths in window_check:",m)
for p in m:
    for q in glob.glob(p+"*/sfincs_his.nc")+glob.glob(p+"/*slope*/sfincs_his.nc"):
        if "slope" in q and "width" not in q: D["slope"]=q[:-14]
print(D.get("slope"))
t0=np.datetime64("2012-10-28"); S={}
for k,d in D.items():
    f=nc.Dataset(d+"/sfincs_his.nc"); n=[b"".join(np.ma.filled(r,b" ")).decode().strip() for r in f["station_name"][:]]
    t=np.asarray(nc.num2date(f["time"][:],f["time"].units,only_use_cftime_datetimes=False),"datetime64[s]")
    z=np.ma.filled(f["point_zs"][:].astype(float),np.nan); z[abs(z)>50]=np.nan; S[k]=((t-t0)/np.timedelta64(1,"h"),z,n)
def m2(h,v):
    w=2*np.pi/12.4206; x=h-h.mean(); A=np.c_[np.ones_like(x),x,np.cos(w*h),np.sin(w*h)]; c=np.linalg.lstsq(A,v,rcond=None)[0]; return 2*np.hypot(c[2],c[3])
for g in domain.active().obs_gauges:
    if not any(s in g.name for s in ("frederica","newport","greenwich","sluice","waretown")): continue
    o=_obs_series(g); oh=(np.asarray(o[0],"datetime64[s]")-t0)/np.timedelta64(1,"h"); ov=np.asarray(o[1],float); ok=np.isfinite(ov); oh,ov=oh[ok],ov[ok]
    a=(oh>=2)&(oh<=13); print(g.name,"| h2-13 obs max/range %.2f/%.2f"%(ov[a].max(),np.ptp(ov[a])),end=" ")
    for k in ("run3","nvf1","visc0"):
        h,z,n=S[k]; v=np.interp(oh[a],h,z[:,n.index(g.name)]); print(k,"%.2f/%.2f"%(v.max(),np.ptp(v)),end=" ")
    b=(oh>=13)&(oh<=38); print("| h13-38 n=%d last=%.1f M2 obs %.2f"%(b.sum(),oh[b].max(),m2(oh[b],ov[b])),end=" ")
    for k in ("run3","slope"):
        if k in S: h,z,n=S[k]; print(k,"ratio %.2f"%(m2(oh[b],np.interp(oh[b],h,z[:,n.index(g.name)]))/m2(oh[b],ov[b])),end=" ")
    print()
