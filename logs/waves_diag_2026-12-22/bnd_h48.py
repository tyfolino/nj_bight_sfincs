"""SnapWave boundary forcing around hour 48 (is the hour-48 IG drop in the forcing? no: it is smooth)."""
import numpy as np
A="experiments/nj3r_bed2012b/p4-premier+river-iv+struct-registry2012/"; B="experiments/nj2w_bed2012_final/p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright/"
for n,p in (("3.0",A),("2.1.0",B)):
    print("##",n,"SnapWave boundary files, median [min, max] over support points")
    for f in ("bhs","btp","bwd","bds"):
        a=np.loadtxt(p+"snapwave."+f); t=a[:,0]/3600
        for h in (46,47,48,49,50):
            i=np.argmin(abs(t-h)); r=a[i,1:]; print("  %s h%2.0f (t=%.1f): %.2f [%.2f, %.2f]  n=%d"%(f,h,t[i],np.median(r),r.min(),r.max(),len(r)))
