# Thread scaling of the nj3r flow solver, 2026-12-21

**Why:** a hint that 64 threads are no faster than 16 (`logs/gauge_jitter_2026-12-21/README.md` §4: the same first
6 h took 1,554 s on 16 threads vs 2,474 s on 64, different nodes). If it holds, running arms side by side at 16
threads would multiply campaign throughput. User 12-21: "queue the thread-count test".

**Job 65693725 (`threads.slurm`, one whole icelake node, `--exclusive`):** a 2 h cut of run 1 (waves off,
production engine) (A) alone at 8 / 16 / 32 / 64 threads, (B) four 16-thread copies at once, each pinned to its own
16 cores (`taskset`) — the throughput case. Then `engine_gate compare` 16 vs 64 and 16 vs a parallel copy (expect
STRICT). Cuts were in `/scratch/tpj8/engine_gate/threads_2026-12-21/` (deleted 12-22).

**Result (DONE 12-21 16:21, hal0292, icelake):** 2 h cut, alone: 8 threads 936 s, 16 516 s, 32 316 s, **64 229 s**. The
hint was wrong: 64 threads are 2.25× faster than 16. Four 16-thread copies at once: 631–636 s each, so four runs take
636 s side by side vs 916 s one after another at 64 (1.44× the throughput). 16 vs 64 threads and 16 vs a parallel
copy: bit-identical.
