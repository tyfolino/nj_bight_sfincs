"""BUILT beds: run 2's (old), the test build (new) and 2.x, on the 25 m frame (compose25.npz / beds25.npz).
(1) river boxes, pixels where 2.x is below -1 m; (2) conveyance: below-0 cross-section area per latitude row up the Hackensack; (3) source of the remaining shallow gap."""
import numpy as np, rasterio
from pyproj import Transformer
import sys; sys.path.insert(0,".")
from nj_sfincs.bedrules import BY_ID
sys.path.insert(0,"logs/chart_rule_2026-12-21"); import onframe
T,old,new,so,sn,a3,b2=onframe.load()
print("self-check: composed old vs run 2's bed, median |diff| %.3f, share within 5 cm %.3f"%(np.nanmedian(np.abs(old-a3)[::7,::7]),np.nanmean((np.abs(old-a3)[::7,::7]<.05)[np.isfinite(a3[::7,::7])])))
ll=Transformer.from_crs(4326,32618,always_xy=True)
A={"Hackensack km4-7":(-74.105,-74.065,40.755,40.780),"Hackensack mid":(-74.075,-74.02,40.785,40.835),"Hackensack .835-.86":(-74.06,-74.02,40.835,40.86),"Hackensack upper":(-74.06,-74.02,40.86,40.92),"Passaic":(-74.17,-74.11,40.73,40.86),"Raritan R":(-74.38,-74.29,40.48,40.52),"Maurice":(-75.05,-74.99,39.32,39.38),"Cohansey":(-75.33,-75.28,39.36,39.40),"Schuylkill":(-75.21,-75.17,39.93,39.97),"Mullica":(-74.58,-74.52,39.57,39.61),"Christina":(-75.60,-75.52,39.70,39.74)}
print(f"\n{'reach':22s}{'n':>6} {'old':>7} {'new':>7} {'2.x':>7} | area below 0 m vs 2.x: old, new | sources of new where > 1 m shallower than 2.x")
for nm,(l0,l1,p0,p1) in A.items():
    x,y=ll.transform([l0,l1,l0,l1],[p0,p0,p1,p1]); C,R=~T*(np.array(x),np.array(y)); k=np.s_[int(min(R)):int(max(R)),int(min(C)):int(max(C))]; o,n,b,s=old[k],new[k],b2[k],sn[k]; m=(b<-1)&np.isfinite(n)
    v=lambda z:np.nansum(np.maximum(-z,0)[np.isfinite(b)]); bad=m&(n>b+1); u,ct=np.unique(s[bad],return_counts=True); w=np.argsort(-ct)[:3]
    print(f"{nm:22s}{m.sum():6d} {np.median(o[m]):7.2f} {np.median(n[m]):7.2f} {np.median(b[m]):7.2f} | {v(o)/v(b):5.0%} {v(n)/v(b):5.0%} | {bad.sum()/m.sum():4.0%} "+", ".join(f"{BY_ID[int(u[i])].name if int(u[i]) in BY_ID else u[i]} {ct[i]/max(bad.sum(),1):.0%}" for i in w))
print("\nflow area below 0 m per 200 m of river, north-south reaches: total as a share of 2.x, and the tightest tenth of sections (m2)")
for nm,(l0,l1,p0,p1) in {"Hackensack .785-.92":(-74.08,-74.015,40.785,40.92),"Passaic .77-.86":(-74.17,-74.11,40.77,40.86)}.items():
    x,y=ll.transform([l0,l1,l0,l1],[p0,p0,p1,p1]); C,R=~T*(np.array(x),np.array(y)); r0,r1,c0,c1=int(min(R)),int(max(R)),int(min(C)),int(max(C)); i,j=np.mgrid[r0:r1,c0:c1]; X,Y=T*(j+.5,i+.5); k=np.s_[r0:r1,c0:c1]; wet=(b2[k]<-1)&np.isfinite(new[k])&(Y>min(y))&(Y<max(y)); b=((Y-min(y))//200).astype(int)[wet]; o=[]
    for z in (old,new,b2): s=np.bincount(b,np.maximum(-z[k][wet],0)*625/200); o.append(s[np.bincount(b)>4])
    print(f"{nm}: old {o[0].sum()/o[2].sum():.0%}, new {o[1].sum()/o[2].sum():.0%} | tightest tenth old {np.percentile(o[0],10):.0f}, new {np.percentile(o[1],10):.0f}, 2.x {np.percentile(o[2],10):.0f}")
