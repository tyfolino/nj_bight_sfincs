#!/bin/bash
# Install the NVIDIA HPC SDK (once) and build SFINCS for GPU (OpenACC) from the upstream pin.
#
#   bash logs/gpu_setup_2026-12-21/build_gpu.sh sdk
#   bash logs/gpu_setup_2026-12-21/build_gpu.sh sfincs <variant> "<extra -gpu suboptions>"
#     e.g. sfincs gpu-2c4301b6-nvhpc255 ""            -> -gpu=ccall
#          sfincs gpu-2c4301b6-nvhpc255-managed ",mem:managed"
#
# Recipe = Deltares' deleted Dockerfile.gpu.25.5.ccall (git show d7db3ff~1:source/...):
#   FC=nvfortran FCFLAGS="-acc -Minfo=accel -fast -O3 -gpu=ccall -DSIZEOF_PTRDIFF_T=8"
#   ./configure --disable-shared --disable-openmp
# netCDF C = the sfincs-build conda env (as hpc/build_sfincs_native.sh); netcdf-fortran 4.6.1 is the
# bundled copy, built by nvfortran in the tree. Source = git archive of the pin (no patches).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
PIN=2c4301b6fa3d7c64e5651fa974723bf3c6b1953e
UPSTREAM=/scratch/tpj8/sfincs-build/upstream.git
NVROOT=/scratch/tpj8/nvhpc
TARVER=2025_255
URL=https://developer.download.nvidia.com/hpc-sdk/25.5/nvhpc_${TARVER}_Linux_x86_64_cuda_12.9.tar.gz
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs-build

scratch_used_g() {
  /usr/lpp/mmfs/bin/mmlsquota -u "$USER" --block-size G scratch | awk 'NR==3{gsub("G","",$4); print int($4)}'
}

case "${1:?sdk|sfincs}" in
sdk)
  if [ -x "$NVROOT/Linux_x86_64/25.5/compilers/bin/nvfortran" ]; then
    echo "SDK present"; "$NVROOT/Linux_x86_64/25.5/compilers/bin/nvfortran" --version | head -3; exit 0
  fi
  STAGE=$NVROOT/_stage; mkdir -p "$STAGE"
  COMP="$STAGE/nvhpc_${TARVER}_Linux_x86_64_cuda_12.9/install_components/Linux_x86_64/25.5"
  u=$(scratch_used_g); echo "scratch used ${u} G before the SDK"
  if [ -x "$COMP/compilers/bin/nvfortran" ] || [ -f "$STAGE/.trimmed" ]; then
    echo "== stage already extracted (reused)"
  else
    [ "$u" -le 925 ] || { echo "🔴 scratch at ${u} G — the extract (~18 G) would pass ~945 G; stop"; exit 9; }
    echo "== download + extract $(date +%T) $URL"
    curl -fsSL --retry 3 "$URL" | tar -xz -C "$STAGE"
    echo "== extracted $(date +%T): $(du -sh "$STAGE" | cut -f1)"
  fi
  # SFINCS needs the compilers + CUDA only: no MPI / NCCL (comm_libs 5.5 G), no cuBLAS / cuFFT (math_libs 6.2 G),
  # no Nsight (profilers 2.3 G). Trimmed in the stage BEFORE the installer's tar copy (12-21: scratch at 964 G).
  rm -rf "$COMP/comm_libs" "$COMP/math_libs" "$COMP/profilers"; touch "$STAGE/.trimmed"
  echo "== trimmed stage: $(du -sh "$STAGE" | cut -f1)"
  u=$(scratch_used_g); echo "scratch used ${u} G after trim"
  [ "$u" -le 960 ] || { echo "🔴 scratch at ${u} G; stop before install (needs ~4 G more)"; exit 9; }
  cd "$STAGE"/nvhpc_${TARVER}_Linux_x86_64_cuda_12.9
  NVHPC_SILENT=true NVHPC_INSTALL_DIR=$NVROOT NVHPC_INSTALL_TYPE=single ./install
  cd /; rm -rf "$STAGE"
  echo "== installed $(date +%T): $(du -sh "$NVROOT" | cut -f1)"
  "$NVROOT/Linux_x86_64/25.5/compilers/bin/nvfortran" --version | head -3
  ;;
sfincs)
  VARIANT=${2:?variant}; GPUOPT=${3:-}
  # shellcheck disable=SC1091
  source "$HERE/nvhpc_env.sh"
  PREFIX=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/sfincs-native/$VARIANT
  BUILD=/scratch/tpj8/sfincs-build/$VARIANT
  FLAGS="-acc -Minfo=accel -fast -O3 -gpu=ccall${GPUOPT} -DSIZEOF_PTRDIFF_T=8"
  if [ -x "$PREFIX/bin/sfincs" ] && grep -qF "flags     $FLAGS" "$PREFIX/BUILD_INFO" 2>/dev/null; then
    echo "up to date: $PREFIX/bin/sfincs"; exit 0
  fi
  rm -rf "$BUILD"; mkdir -p "$BUILD" "$PREFIX"
  git -C "$UPSTREAM" archive "$PIN" source | tar -x -C "$BUILD" --strip-components=1
  cd "$BUILD"
  find . -name '*.m4' -o -name '*.ac' -o -name '*.am' -o -name '*.f90' -o -name '*.F90' | xargs -r sed -i 's/\r$//'
  # The conda env's include/ also holds gfortran-built netcdf-fortran .mod files, which nvfortran refuses
  # ("Corrupt or Old Module file", 12-21). A private dir with ONLY the netCDF C headers + a netcdf.pc pointing at it.
  NCC=/scratch/tpj8/sfincs-build/gpu-netcdfc
  mkdir -p "$NCC/include" "$NCC/lib/pkgconfig"
  for h in "$ENV"/include/netcdf*.h; do ln -sf "$h" "$NCC/include/"; done
  sed -e "s#^includedir=.*#includedir=$NCC/include#" "$ENV/lib/pkgconfig/netcdf.pc" > "$NCC/lib/pkgconfig/netcdf.pc"
  export PATH="$NVCOMP/compilers/bin:$ENV/bin:$PATH"
  export PKG_CONFIG_PATH="$NCC/lib/pkgconfig" CPPFLAGS="-I$NCC/include"
  export LDFLAGS="-L$ENV/lib -Wl,-rpath,$ENV/lib"
  export FC=nvfortran F77=nvfortran CC=nvc FCFLAGS="$FLAGS" FFLAGS="$FLAGS"
  echo "== $VARIANT: $(nvfortran --version | sed -n 2p)  flags [$FLAGS]  $(date +%T)"
  autoreconf -ivf > autoreconf.log 2>&1 || { tail -40 autoreconf.log; exit 1; }
  ./configure --disable-shared --disable-openmp --prefix="$PREFIX" > configure.log 2>&1 || { tail -60 configure.log; exit 1; }
  grep -E "^OPENACC|OPENMP_FCFLAGS|^FCFLAGS" config.log | head -5 || true
  make -j8 -C third_party_open/netcdf/netcdf-fortran-4.6.1 > make_netcdff.log 2>&1 || { tail -80 make_netcdff.log; exit 1; }
  make -j1 > make.log 2>&1 || { grep -iE "error|severe" make.log | head -40; tail -40 make.log; exit 1; }
  make install > install.log 2>&1 || { tail -40 install.log; exit 1; }
  BIN=$PREFIX/bin/sfincs
  {
    echo "variant   $VARIANT"
    echo "built     $(date -Is) on $(hostname)"
    echo "source    $UPSTREAM @ $PIN (Enh/stable_snapwave_version, git archive, no patches)"
    echo "compiler  $(command -v nvfortran)  $(nvfortran --version | sed -n 2p)"
    echo "netcdf-c  $("$ENV/bin/pkg-config" --modversion netcdf)  ($ENV); netcdf-fortran 4.6.1 bundled"
    echo "flags     $FLAGS"
    echo "configure --disable-shared --disable-openmp --prefix=$PREFIX"
    echo "sha256    $(sha256sum "$BIN" | cut -d' ' -f1)"
    echo "accel     $(grep -c 'Generating NVIDIA GPU code' make.log) kernels reported by -Minfo=accel"
  } > "$PREFIX/BUILD_INFO"
  cat "$PREFIX/BUILD_INFO"
  readelf -d "$BIN" | grep -E 'RUNPATH|RPATH' || true
  ldd "$BIN" | grep -E 'netcdf|nvhpc|acc|cuda|not found' || true
  ;;
esac
