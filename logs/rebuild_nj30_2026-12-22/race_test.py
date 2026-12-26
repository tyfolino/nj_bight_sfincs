"""Eight processes make the shared links of the bed root at the same moment (65800120 died on this). usage: race_test.py <empty root>"""
import multiprocessing as mp
import os
import sys

os.environ["NJ30_BED_ROOT"] = sys.argv[1]
sys.argv = ["build_beds.py"]
sys.path.insert(0, "logs/rebuild_nj30_2026-12-22")
import build_beds as BB  # noqa: E402


def go(bar):
    bar.wait()
    BB.root()


if __name__ == "__main__":
    import shutil

    c, bad = mp.get_context("fork"), 0
    for _ in range(50):
        shutil.rmtree(BB.ROOT, ignore_errors=True)
        BB.ROOT.mkdir(parents=True)
        bar = c.Barrier(8)
        ps = [c.Process(target=go, args=(bar,)) for _ in range(8)]
        [p.start() for p in ps]
        [p.join() for p in ps]
        bad += sum(p.exitcode != 0 for p in ps)
    print("50 rounds x 8 processes, crashes:", bad, "links:", len(list(BB.ROOT.iterdir())), "of", len(BB.INPUTS))
    shutil.rmtree(BB.ROOT)
