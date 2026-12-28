# Phase A (blind) diagnosis, written 2026-12-27 ~16:20 before opening logs/henlopen_2026-12-27/README or any earlier conclusion

Coordinates: metres on the grid frame from lon -75.088, lat 38.800 (gx to grid-east, gy to grid-north).

What the nj30 Sandy run shows (extract.py, look1/2.py):
- The jet is not tidal. It appears during spin-up (6 h tide run: hole opens at t = 3000-3600 s), reaches 13.3-13.8 m/s by hour 2
  and stays there for all 72 h, flood and ebb alike, always northward. Hole in zs down to -4 m (boundary +1.57 at the peak).
  13.8 m/s is the engine limiter (uvlim = 10 m/s per link), so this is a runaway capped by a limiter, not a balanced flow.
- The forced line does not end cleanly at the shore. Coming in from the NE it reaches (201,-77), (151,-127), (101,-127), then turns
  back NW: (51,-77), (1,-27), then nine 25 m forced cells run down the beach face (-36,-65) ... (89,-315). So there is a hook: a
  wedge of inactive cells pointing NW, forced cells on both its sides, and a concave pocket of shallow (-3 to -6 m) active water
  between the hook and the land. One forced cell (151,-177) is an orphan (zs stays 0.00: no interior neighbour); harmless.
- The jet starts in that pocket: 2-3 m/s at the hook's forced cells, 9 m/s 75 m inside, 13.8 m/s at (-24,48)/(-62,80), then
  spreads north into the 25 m scour hole (still 5 m/s 500 m north, in 26 m of water: tens of thousands of m3/s).
- Model 2.x has the same line (forced cells at the same places to within a cell from 185 m outward), all 50 m, ending as a plain
  staircase with no hook. Its speeds at the tip are 0.5-3.2 m/s and follow the tide. zs just inside is 0.04-0.10 m below the line.
- The forced LEVEL is not the cause here: within 500 m of the tip every forced cell gets the same level to 1 cm.

Cause, as I read the engine (sfincs_boundaries.f90, update_boundary_fluxes):
  q = sqrt(g h) (zs_b - zs_in) + uvmean,  uvmean = 60 s running mean of q, relaxed over btrelax = 3600 s.
  In steady state uvmean -> 60 x the first term, so a level deficit that PERSISTS beside a forced cell is answered with ~61x the
  Riemann inflow: 0.14 m at h = 6 m gives ~11 m/s. That integrator is harmless where inflow fills the deficit. It runs away where
  more inflow makes the deficit deeper. With advection on, that is any place where the incoming stream must converge or turn:
  the velocity head (U^2/2g) is taken out of zs just inside, the forced cells see a bigger deficit, and they push harder. The
  boundary hands the water its kinetic energy for free (a level clamp with no Bernoulli term), so nothing stops it but friction
  and the limiter.
  The hook is such a place: two arms of forced cells feed a shallow pocket closed by land, the only way out is north, and the
  first interior cells are 25 m cells 3-6 m deep. A headland tip is a bad place for the line's end in any case (the real level
  has a dynamic low there that an interpolated level cannot have), which is why 2.x already shows 3 m/s, but 2.x stays bounded.
  So: generic weakness (level clamp + integrator + advection at a headland) x local trigger (the hook and the 25 m pocket).

Fixes I would test, smallest first:
 T1  un-force only the hook (the nine 25 m cells, (1,-27), (51,-77), maybe (101,-127)): they become closed. Line ends ~200 m off.
 T2  un-force further, to where the bed is deeper than ~10-15 m (roughly 300-500 m of line), to see how the answer changes.
 T3  land the line on a straight piece of Atlantic beach south of the cape instead (needs inactive cells switched on; check that
     the mesh has usable cells there, the inactive cells SE of the line are 100-200 m).
 Diagnostic only, not a fix: btfilter off / advection off in the cut model, to confirm the mechanism.
Predictions: T1 removes the runaway but may leave a 2.x-like 2-3 m/s tidal stream at the new end; if a jet re-forms at the new
 end at the storm peak, the generic weakness dominates and the end has to go further from the tip (T2/T3).
Side finding to check later: support point 55 lies INSIDE the bay (-75.107, 38.809) and is the second-nearest point for every
 forced cell out to 3.5 km; where the pair switches (3.5-4.3 km from the cape) the imposed level steps by up to 0.10 m between
 neighbouring cells. Not the cause of this jet, but a second place to look for boundary currents.
