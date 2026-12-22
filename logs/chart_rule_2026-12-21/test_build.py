"""TEST build of the 2012 rule bed with the new chart rule, in its OWN product folder (products/2012_chart; the unchanged products are symlinks).
usage: test_build.py build <workers> | compare <workers> | smoke <workers>"""
import importlib.util, os, sys, time, numpy as np
from pathlib import Path
sys.path.insert(0,os.getcwd())
sp=importlib.util.spec_from_file_location("build_bed_rules","scripts/build_bed_rules.py"); B=importlib.util.module_from_spec(sp); sys.modules["build_bed_rules"]=B; sp.loader.exec_module(B)
OLD=B.OUT/"products/2012"; NEW=B.OUT/"products/2012_chart"; OUTPUTS=("r3_enc","pass1","r4_continuity","r5_sections","r7_crossings"); H=Path("logs/chart_rule_2026-12-21")
def cmp_block(j):
    from nj_sfincs import bedrules as br
    import rasterio
    r0,c0,h,w,T=j; Tb=rasterio.Affine(T.a,0,T.c+c0*T.a,0,T.e,T.f+r0*T.e); a,sa=B.compose_tile(Tb,(h,w),OLD,br.PRODUCTS); b,sb=B.compose_tile(Tb,(h,w),NEW,br.PRODUCTS); return r0,c0,a.astype("f4"),sa,b.astype("f4"),sb
if __name__=="__main__":
    what,n=sys.argv[1],int(sys.argv[2]); t0=time.time()
    if what=="smoke":
        d=Path("/scratch/tpj8/chart_rule_2026-12-21/smoke"); B.build_r3_enc(d,n,B.SMOKE_BOX); import rasterio
        a=rasterio.open(d/"r3_enc.tif"); b=rasterio.open(B.OUT/"products/2012_smoke/r3_enc.tif"); print(a.shape,b.shape); A,O=a.read(1),b.read(1); print("same footprint:",(np.isfinite(A)!=np.isfinite(O)).sum(),"px differ; new-old median %.2f m, p10/p90 %s; new SHALLOWER at %d px"%(np.nanmedian(A-O),np.nanpercentile(A-O,[10,90]).round(2),(A-O>.02).sum()))
    if what=="build":
        NEW.mkdir(exist_ok=True)
        for p in OLD.iterdir():
            if not p.name.startswith(OUTPUTS) and not (NEW/p.name).exists(): (NEW/p.name).symlink_to(p)
        assert not any((NEW/f"{o}.tif").is_symlink() for o in OUTPUTS)
        if "keep_enc" not in sys.argv: B.build_r3_enc(NEW,n)  # the tolerance lives in the composer: the chart rasters do not change
        B.build_pass1("2012",NEW,n); B.build_r4("2012",NEW,n); B.build_r5("2012",NEW,n); B.build_r7("2012",NEW,n)
    if what=="compare":
        from concurrent.futures import ProcessPoolExecutor
        T,HH,W=B.frame_grid(25.0); jobs=[(r,c,min(800,HH-r),min(800,W-c),T) for r in range(0,HH,800) for c in range(0,W,800)]; o={k:np.full((HH,W),np.nan,"f4") for k in ("old","new")}; s={k:np.zeros((HH,W),"u1") for k in ("so","sn")}
        with ProcessPoolExecutor(n) as ex:
            for r,c,a,sa,b,sb in ex.map(cmp_block,jobs): k=np.s_[r:r+a.shape[0],c:c+a.shape[1]]; o["old"][k]=a; o["new"][k]=b; s["so"][k]=sa; s["sn"][k]=sb
        np.savez("/scratch/tpj8/chart_rule_2026-12-21/compose25.npz",T=np.array(T)[:6],**o,**s)
        from nj_sfincs.bedrules import BY_ID
        d=o["new"]-o["old"]; ch=np.abs(d)>.05; a=.000625; print(f"changed {ch.sum()*a:.0f} km2: deeper {(d<-.05).sum()*a:.0f}, shallower {(d>.05).sum()*a:.1f}; median change {np.nanmedian(d[ch]):+.2f} m, p10/p90 {np.nanpercentile(d[ch],[10,90]).round(2)}; land (old >= 0) changed {(ch&(o['old']>=0)).sum()*a:.1f} km2")
        for i in np.unique(s["sn"][ch]): m=ch&(s["sn"]==i); print(f"  now {BY_ID[int(i)].name if int(i) in BY_ID else i}: {m.sum()*a:.1f} km2, median {np.median(d[m]):+.2f}")
    print(what,round(time.time()-t0),"s")
