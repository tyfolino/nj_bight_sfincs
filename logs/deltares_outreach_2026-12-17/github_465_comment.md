A real-world data point for #463 / #498: a Hurricane Sandy hindcast (v2.3.3 + our patches, 5.2 M-face quadtree,
360° / 72 bins, wind + IG on).

We had 15–20 m hm0 spikes that moved water (a ~1 m false surge peak at the Battery). Two causes:
1. Nodes with no upwind pair in some direction hold `ee = waveps` at the boundary `cg`, so they stay fast and empty.
   Ours sat on holes in our own SnapWave mask, but this looks related to #498.
2. Next to such nodes, the upwind inflow `cgprev*eeprev` overshoots the true flux (gain ~2–3 per cell). Interpolating
   `cg*ee` directly removes it.

Mask closed + flux interpolation: hm0 > 10 m face-hours 8,430 → 186, with no change in skill against 163 HWMs and 47
gauges. Tightening `snapwave_crit` to 1e-9 made it much worse (all calls capped), so the freeze was stabilising the
solve. Happy to share diffs.
