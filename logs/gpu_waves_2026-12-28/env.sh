# sourced by both jobs, after their own md5 check
ENV=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs; export PATH=$ENV/bin:$PATH PYTHONPATH=$PWD NJ_ROOT=$PWD PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
B=$HOME/nj_sandy_sfincs/sfincs-native/up-2c4301b6-seeds-swomp-flux-1; NV=$B-nvhpc255-cpu/bin/sfincs; GF=$B-gf11/bin/sfincs; GPU=$B-nvhpc255-gpu/bin/sfincs
C=($(python -c "import os; print(' '.join(map(str, sorted(os.sched_getaffinity(0)))))")); L() { (IFS=,; echo "${C[*]:$1:$2}"); }
