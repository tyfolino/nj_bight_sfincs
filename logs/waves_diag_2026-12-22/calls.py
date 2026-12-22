"""Per SnapWave call: iterations, converged?, last %ok, last error -- from sfincs.log (3.0 premier, twin, 2.1.0)."""
import re, sys
A="experiments/nj3r_bed2012b/"; B="experiments/nj2w_bed2012_final/"; T="+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
R={"on3":A+"p4-premier+river-iv+struct-registry2012","ro3":A+"p4-premier+rain-off+river-iv+struct-registry2012","on2":B+"p4-premier"+T}
I=re.compile(r"^\s*iteration\s+(\d+)\s+error =\s+(\S+)\s+%ok =\s+([\d.]+)"); K=re.compile(r"Computing SnapWave at t =\s+([\d.]+) s took\s+(\S+)"); V=re.compile(r"converged at iteration\s+(\d+)")
res={}
for k,p in R.items():
    calls=[]; cur=None; conv=False
    for l in open(p+"/sfincs.log",errors="replace"):
        m=I.match(l)
        if m: cur=(int(m[1]),m[2],float(m[3])); continue
        if V.search(l): conv=True
        m=K.search(l)
        if m: calls.append((float(m[1])/3600,cur,conv)); cur=None; conv=False
    res[k]=calls; print(k,"calls",len(calls),"not converged",sum(1 for c in calls if not c[2]))
print("hour | " + " | ".join(f"{k}: iters conv %ok err" for k in R))
for i in range(max(len(v) for v in res.values())):
    row=[]
    for k in R:
        c=res[k][i] if i<len(res[k]) else None
        row.append("%3d %s %6.2f %8s"%(c[1][0],"Y" if c[2] else "N",c[1][2],c[1][1]) if c and c[1] else "-")
    h=res["on3"][i][0]
    if 36<=h<=56 or h in (11,15,65,71): print("%5.1f | "%h+" | ".join(row))
