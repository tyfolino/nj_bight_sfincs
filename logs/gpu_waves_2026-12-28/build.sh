#!/bin/bash
# bash logs/gpu_waves_2026-12-28/build.sh gpu|cpu     (compute node; NVHPC 25.5 from logs/gpu_setup_2026-12-21)
# Source = up-src-2c4301b-seeds-swomp-flux, the tree of the CPU engine in the wave comparison (no edits here).
#   gpu: flow on the GPU (-acc), SnapWave on the CPU cores (-mp on its files only, nvfortran_sel.sh)
#   cpu: the twin: same compiler, same optimisation, all files -mp, no -acc. Needed because the fixed seeds give other random phases in nvfortran than in gfortran.
# -tp=haswell: the default is the BUILD host's CPU, and the GPU nodes are older / other CPUs.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); KIND=${1:?gpu|cpu}
SRC=/scratch/tpj8/sfincs-build/up-src-2c4301b-seeds-swomp-flux/source; ENV=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs-build; NCC=/scratch/tpj8/sfincs-build/gpu-netcdfc
source "$HERE/../gpu_setup_2026-12-21/nvhpc_env.sh"
V=up-2c4301b6-seeds-swomp-flux-1-nvhpc255-$KIND; PREFIX=$HOME/nj_sandy_sfincs/sfincs-native/$V; BUILD=/scratch/tpj8/sfincs-build/$V
case $KIND in
  gpu) FLAGS="-acc -Minfo=accel -fast -O3 -tp=haswell -gpu=ccall -DSIZEOF_PTRDIFF_T=8"; cp "$HERE/nvfortran_sel.sh" /scratch/tpj8/sfincs-build/nvfortran_sel.sh; chmod +x /scratch/tpj8/sfincs-build/nvfortran_sel.sh; MYFC=/scratch/tpj8/sfincs-build/nvfortran_sel.sh ;;
  cpu) FLAGS="-mp -Mrecursive -fast -O3 -tp=haswell -DSIZEOF_PTRDIFF_T=8"; MYFC=nvfortran ;;
  *) exit 2 ;;
esac
rm -rf "/scratch/tpj8/sfincs-build/$V"; mkdir -p "$BUILD" "$PREFIX"; cp -a "$SRC/." "$BUILD/"; cd "$BUILD"
find . \( -name '*.m4' -o -name '*.ac' -o -name '*.am' -o -name '*.f90' -o -name '*.F90' \) -print0 | xargs -0 sed -i 's/\r$//'
export PATH="$NVCOMP/compilers/bin:$ENV/bin:$PATH" PKG_CONFIG_PATH="$NCC/lib/pkgconfig" CPPFLAGS="-I$NCC/include" LDFLAGS="-L$ENV/lib -Wl,-rpath,$ENV/lib" SEL_LOG=$BUILD/sel.log
export FC=$MYFC F77=nvfortran CC=nvc FCFLAGS="$FLAGS" FFLAGS="$FLAGS"
echo "== $V [$FLAGS] $(date +%T) $(hostname)"
autoreconf -ivf > autoreconf.log 2>&1 || { tail -40 autoreconf.log; exit 1; }
./configure --disable-shared --disable-openmp $([ $KIND = cpu ] && echo --disable-openacc) --prefix="$PREFIX" > configure.log 2>&1 || { tail -60 configure.log; exit 1; }
make -j8 -C third_party_open/netcdf/netcdf-fortran-4.6.1 > make_netcdff.log 2>&1 || { tail -60 make_netcdff.log; exit 1; }
make -j1 > make.log 2>&1 || { grep -iE "error|severe|fatal" make.log | grep -v " 0 fatal" | head -40; tail -30 make.log; exit 1; }
make install > install.log 2>&1 || { tail -40 install.log; exit 1; }
BIN=$PREFIX/bin/sfincs
{ echo "variant   $V"; echo "built     $(date -Is) on $(hostname)"; echo "source    $SRC"; echo "source_sha $(cd $SRC/src && cat *.f90 *.F90 snapwave/*.f90 snapwave/*.F90 | tr -d '\r' | sha256sum | cut -c1-16)"
  echo "compiler  $(nvfortran --version | sed -n 2p)"; echo "flags     $FLAGS"; [ $KIND = gpu ] && echo "threads   -mp -Mrecursive on: $(grep -oE '[^ /]+\.[fF]90' $BUILD/sel.log | sort -u | tr '\n' ' ')"
  echo "sha256    $(sha256sum "$BIN" | cut -d' ' -f1)"; echo "accel     $(grep -c 'Generating NVIDIA GPU code' make.log || true) GPU kernels"; } | tee "$PREFIX/BUILD_INFO"
ldd "$BIN" | grep -iE 'nvomp|acchost|accdevice|netcdf|not found' || true; echo "== built $(date +%T)"
