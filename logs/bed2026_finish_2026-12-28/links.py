"""How many cell edges the engine will block for the December 2026 structure sets (its own float32 rule), and Pond Creek's share."""
import runpy, sys
sys.argv = ["x", "experiments/nj30/_subgrid_nj30_2026"]; g = runpy.run_path("logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py")
f = f"data/nj30_design/structures/sfincs_registry_2026-12-31_{sys.stdin.read().strip()}_nj30.weir"; kept, h, info = g["engine"](f); pc = [u for u in kept if any(q[0].startswith("pond_creek") for q in info[u])]
print(f.split("/")[-1], "edges", len(kept), "| Pond Creek", len(pc), "crest there", sorted({round(float(h[u]), 3) for u in pc}))
