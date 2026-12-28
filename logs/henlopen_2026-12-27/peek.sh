#!/bin/bash
# hourly top speed so far for every storm test present (read-only)
cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH HDF5_USE_FILE_LOCKING=FALSE
for d in /scratch/tpj8/henlopen_2026-12-27/*/; do n=$(basename $d); [ -s $d/sfincs_map.nc ] && { python -W ignore logs/henlopen_2026-12-27/storm_read.py $n 2>&1 | tail -2 | sed "s/^/$n: /" > /tmp/peek_$n.txt & }; done; wait; cat /tmp/peek_*.txt; rm -f /tmp/peek_*.txt
