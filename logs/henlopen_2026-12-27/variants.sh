#!/bin/bash
# usage: variants.sh THREADS "name|args" ... : all variants at once on this node, then the flow table of each
cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD HDF5_USE_FILE_LOCKING=FALSE
L=logs/henlopen_2026-12-27; T=$1; shift
for v in "$@"; do n=${v%%|*}; x=${v#*|}; ( python -W ignore $L/local.py $n --bay --threads $T --hours ${HOURS:-2} $x > /scratch/tpj8/henlopen_2026-12-27/$n.txt 2>&1; python -W ignore $L/flow.py $n=/scratch/tpj8/henlopen_2026-12-27/$n >> /scratch/tpj8/henlopen_2026-12-27/$n.txt 2>&1 ) & done; wait
for v in "$@"; do n=${v%%|*}; echo "=== $v"; grep -hE 'unforced|rc |Average|active cells|Error|  t   (0.7|1.0|1.3|1.5|2.0|2.5|3.0|3.5|4.0|4.5|5.0|5.5|6.0)' /scratch/tpj8/henlopen_2026-12-27/$n.txt | cut -c1-170; done
