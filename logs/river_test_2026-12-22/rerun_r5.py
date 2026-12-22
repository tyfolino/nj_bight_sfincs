"""R5 + R7 again on a finished small-area build (after a change to the river rule). usage: rerun_r5.py <box> <river_slope|river_width> <workers>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build as X  # noqa: E402

if __name__ == "__main__":  # the pool's workers import this file again (forkserver)
    box, d, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    p = Path("/scratch/tpj8/river_test_2026-12-22/smoke") / box / d
    X.B.build_r5("2012", p, n, X.BOX[box], mode={"river_slope": "slope", "river_width": "slope_width"}[d])
    X.B.build_r7("2012", p, n, X.BOX[box], final=True)
