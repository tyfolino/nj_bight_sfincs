#!/bin/bash
# Bay cut through the storm (10-28 18:00, when the sea stands at ~0 m, to 10-30 06:00), one closure width per run. usage: storm_variants.sh THREADS "name|args" ...
cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD HDF5_USE_FILE_LOCKING=FALSE
L=logs/henlopen_2026-12-27; W=/scratch/tpj8/henlopen_2026-12-27; T=$1; shift
for v in "$@"; do n=${v%%|*}; x=${v#*|}; ( python -W ignore $L/local.py $n --bay --threads $T $x "tstart=20121028 180000" "tstop=${END:-20121030 060000}" dtmapout=3600 > $W.$n.txt 2>&1; python -W ignore $L/storm_read.py $n >> $W.$n.txt 2>&1 ) & done; wait
for v in "$@"; do n=${v%%|*}; echo "=== $v"; cat $W.$n.txt; rm -f $W.$n.txt; done
