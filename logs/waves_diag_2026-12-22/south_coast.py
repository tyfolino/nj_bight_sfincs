"""Why waves stopped lifting the south_coast marks (6121, 6124, 6123, 6122) in 3.0: a cross-shore strip through
each mark, 3.0 premier vs 2.1.0 premier: face size, bed, peak level, hm0 + wave force at hours 47-49, wavemaker distance."""
import sys, numpy as np, netCDF4 as nc, pandas as pd
from scipy.spatial import cKDTree
A="experiments/nj3r_bed2012b/"; B="experiments/nj2w_bed2012_final/"; T="+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
R={"on3":A+"p4-premier+river-iv+struct-registry2012","on2":B+"p4-premier"+T,"off3":A+"p4-nowaves+river-iv+struct-registry2012","off2":B+"p4-nowaves"+T}
C="logs/waves_diag_2026-12-22/cache"; m=pd.read_csv("logs/waves_diag_2026-12-22/decompose.csv"); m=m.set_index(m.hwm_id.astype(str))
def wvm(p):
    pts=[]
    for l in open(p):
        s=l.split()
        if len(s)==2:
            try: pts.append((float(s[0]),float(s[1])))
            except ValueError: pass
    return np.array([q for q in pts if q[0]>1e5])
ids=sys.argv[1:] or ["6121","6124","6123","6122"]
pd.set_option("display.width",220); pd.set_option("display.max_rows",200)
for k,ko in (("on3","off3"),("on2","off2")):
    g=np.load(f"{C}/geom_{k}.npz"); x,y,zb,sw=g["x"],g["y"],g["zb"],g["sw"]; dx=np.round(g["dx"]/12.5)*12.5
    d=nc.Dataset(R[k]+"/sfincs_map.nc"); d.set_auto_mask(False); do=nc.Dataset(R[ko]+"/sfincs_map.nc"); do.set_auto_mask(False)
    W=wvm(R[k]+"/sfincs.wvm"); tw=cKDTree(W)
    for i in ids:
        X,Y=m.loc[i,"x"],m.loc[i,"y"]
        # strip: 60 m wide, from 400 m inland (west) to 700 m seaward (east) -- this coast faces ~east
        s=np.where((abs(y-Y)<30)&(x>X-400)&(x<X+700))[0]; s=s[np.argsort(x[s])]
        f=lambda v,dd=d:np.where(v<-9000,np.nan,v)
        zmx=np.nanmax(f(np.stack([d["zsmax"][b,s.min():s.max()+1] for b in range(12)])),0) if False else None
        cols={"dx_from_mark":(x[s]-X).round(0),"size":dx[s],"zb":f(zb[s]).round(2),"sw":sw[s]}
        lo,hi=int(s.min()),int(s.max())+1
        def rd(dd,v,t): return f(dd[v][t,lo:hi])[s-lo]
        cols["pk_on"]=np.nanmax(np.stack([rd(d,"zsmax",b) for b in range(12)]),0).round(2)
        cols["pk_off"]=np.nanmax(np.stack([rd(do,"zsmax",b) for b in range(12)]),0).round(2)
        for h in (47,48,49):
            cols[f"hm0_{h}"]=rd(d,"hm0",h).round(2)
        cols["ig_48"]=rd(d,"hm0ig",48).round(2); cols["dep_48"]=rd(d,"snapwavedepth",48).round(2); cols["zs_48"]=rd(d,"zs",48).round(2); cols["fwx_48"]=rd(d,"fwx",48).round(3)
        t=pd.DataFrame(cols); t["wvm_m"]=tw.query(np.c_[x[s],y[s]])[0].round(0)
        print(f"\n## mark {i} ({m.loc[i,'basin']}, obs {m.loc[i,'elev_m']:.2f} m, note {m.loc[i,'note_kind']}) run {k}: scored level on {m.loc[i,'wse_'+k]:.2f} off {m.loc[i,'wse_'+ko]:.2f}; mark to wavemaker line {tw.query([X,Y])[0]:.0f} m; lowest ground pixel in the 50 m box {m.loc[i,'gmin_'+k]:.2f}")
        print(t.to_string(index=False))
