"""Along-channel profile: the connected 2.x channel (z < -1 m, touching a seed), split by along-river distance (geodesic from the mouth), 3.0 vs 2.x deepest and section-mean depth, + peak levels."""
import sys, numpy as np, rasterio, heapq, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pyproj import Transformer
from scipy import ndimage as ni
q=np.load("/scratch/tpj8/nybays_3v2_2026-12-21/beds25.npz"); a3,b2=q["a3"],q["b2"]; T=rasterio.Affine(*q["T3"]); f=Transformer.from_crs(4326,32618,always_xy=True); b=Transformer.from_crs(32618,4326,always_xy=True)
sg="experiments/nj3r_bed2012b/p4-nowaves+river-iv+struct-registry2012/subgrid/"; P="/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products/2012/"
from nj_sfincs.bedrules import BY_ID
W=[(-74.115,40.722),(-74.005,40.93)]; c,r=~T*np.array(f.transform([W[0][0],W[1][0],W[0][0],W[1][0]],[W[0][1],W[0][1],W[1][1],W[1][1]])) if False else (None,None)
X,Y=f.transform([-74.115,-74.005,-74.115,-74.005],[40.722,40.722,40.93,40.93]); cr=[~T*(u,v) for u,v in zip(X,Y)]; c0,c1=int(min(p[0] for p in cr)),int(max(p[0] for p in cr)); r0,r1=int(min(p[1] for p in cr)),int(max(p[1] for p in cr))
z2,z3=b2[r0:r1,c0:c1],a3[r0:r1,c0:c1]; m=np.minimum(z2,z3)<-1; L,n=ni.label(m,np.ones((3,3))); sx,sy=f.transform(-74.107,40.728); sc,sr=~T*(sx,sy); sc,sr=int(sc)-c0,int(sr)-r0
d=np.where(m,(np.arange(m.shape[0])[:,None]-sr)**2+(np.arange(m.shape[1])[None]-sc)**2,1<<40); s=np.unravel_index(d.argmin(),d.shape); m=L==L[s]
D=np.full(m.shape,np.inf); D[s]=0; h=[(0.,)+tuple(map(int,s))]
while h:
    u,i,j=heapq.heappop(h)
    if u>D[i,j]: continue
    for di in(-1,0,1):
        for dj in(-1,0,1):
            p,o=i+di,j+dj
            if (di or dj) and 0<=p<m.shape[0] and 0<=o<m.shape[1] and m[p,o]:
                v=u+25*(1.414 if di and dj else 1)
                if v<D[p,o]: D[p,o]=v; heapq.heappush(h,(v,p,o))
src=np.zeros(m.shape,"i2"); ii,jj=np.nonzero(np.isfinite(D)); x,y=T*(jj+c0+.5,ii+r0+.5)
for l in range(5):
    with rasterio.open(f"{sg}src_subgrid_lev{l}.tif") as G: v=np.array([k[0] for k in G.sample(zip(x,y))],float)
    v[~np.isfinite(v)]=0; w=src[ii,jj]; src[ii,jj]=np.where(w==0,v,w)
print(" km   lat    deepest 2.x  3.0 | mean depth(<0) 2.x 3.0 | 3.0 sources (share)"); R=[]
km=D/1000
for k in np.arange(0,np.nanmax(km[np.isfinite(km)]),1.):
    g=(km>=k)&(km<k+1); 
    if g.sum()<5: continue
    i=np.nonzero(g)[0].mean()+r0; la=b.transform(*(T*((c0+c1)/2,i)))[1]; a,ct=np.unique(src[g],return_counts=True); o=np.argsort(-ct)[:3]
    R.append((k,np.nanpercentile(z2[g],2),np.nanpercentile(z3[g],2),np.nanmean(np.clip(-z2[g],0,None)),np.nanmean(np.clip(-z3[g],0,None)))); print(f"{k:4.0f} {la:7.3f} {R[-1][1]:8.1f} {R[-1][2]:6.1f} | {R[-1][3]:8.1f} {R[-1][4]:5.1f} | "+", ".join(f"{BY_ID[int(a[q])].name if int(a[q]) in BY_ID else a[q]} {ct[q]/ct.sum():.0%}" for q in o))
R=np.array(R); np.savetxt("logs/nybays_3v2_2026-12-21/hack_profile.csv",R,delimiter=",",header="km,deep2,deep3,mean2,mean3",fmt="%.2f")
