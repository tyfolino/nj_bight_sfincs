cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD
A=/scratch/tpj8/sandy_nj30_2026-12-26/p4-nowaves+river-iv+struct-registry2012; B=/scratch/tpj8/sandy_nj30b_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount; C=experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
O=$(mktemp -d); for r in A B C; do python logs/henlopen_2026-12-27/step_speed.py ${!r} > $O/$r 2>&1 & done; wait; cat $O/A $O/B $O/C
