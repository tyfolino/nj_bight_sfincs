"""Per wave call: how fast the solver marks cells finished (%ok at printed iterations 1-6, 10, 20) and its error there."""
import re, sys
IT = re.compile(r"^\s*iteration\s+(\d+)\s+error =\s+(\S+)\s+%ok =\s+([\d.]+)"); CALL = re.compile(r"Computing SnapWave at t =\s+([\d.]+) s"); cur = []
for ln in open(sys.argv[1], errors="replace"):
    if m := IT.match(ln): cur.append((int(m[1]), m[2], float(m[3])))
    elif m := CALL.search(ln):
        h = float(m[1]) / 3600; d = {c[0]: c for c in cur}
        if 43.5 < h < 52.5: print(f"h{h:5.1f} n {len(cur):2d} | %ok " + " ".join(f"{d[k][2]:6.2f}" if k in d else "   -  " for k in (1, 2, 3, 4, 5, 6, 10, 20)) + " | error " + " ".join(f"{d[k][1]:>8s}" if k in d else "-" for k in (1, 2, 3, 4, 5, 6, 10, 20)))
        cur = []
