cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD; L=logs/sandy_nj30c_2026-12-27; O=$(mktemp -d)
A=/scratch/tpj8/sandy_nj30_2026-12-26/p4-nowaves+river-iv+struct-registry2012; C=/scratch/tpj8/sandy_nj30c_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount; X=experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
python $L/harbor.py > $O/h 2>&1 & for r in A C X; do python $L/line_scan.py ${!r} > $O/$r 2>&1 & done; wait; cat $O/h $O/C $O/A $O/X
