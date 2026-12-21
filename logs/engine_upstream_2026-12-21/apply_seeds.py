"""Port nj-igseed-1 + nj-wmseed-1 (hpc/patches/snapwave_igseed_wmseed_v2.3.3.patch) onto upstream 2c4301b.

    python apply_seeds.py <source checkout at 2c4301b>

Text edits with exact-match asserts (each anchor must occur exactly once), so a moved upstream line fails loudly
instead of patching the wrong place. Same seeds and the same closed-form phase as on v2.3.3:
  nj-igseed-1  snapwave/snapwave_infragravity.f90 compute_herbers: random_seed(put=20121029 + 7919*i) before the
               component draws, re-set on every call (upstream still draws RANDOM_NUMBER unseeded).
  nj-wmseed-1  sfincs_wavemaker.f90: (1) initialize_wavemakers seeds 20121030 + 7919*i once before the IG phase
               draws (the incident draws continue the stream); (2) update_wavemaker_fluxes evaluates each component
               in closed form in absolute model time, cos(2 pi f t + phi0 + dphi t) in real*8, instead of the
               accumulated real*4 phi = modulo(phi + dphi dt, 2 pi) that restarts at a resumed run's tstart.
  sfincs_lib.f90 build_revision gets " nj-igseed-1 nj-wmseed-1".
NOT ported (upstream already has them, checked 12-21): nj-winddir-fix-1 (build_boundary_support_points_spectra is
called), nj-igk-fix-1 (sigm_ig for the IG k; all 16 wavemaker_angfac lines identical to ours).
"""

import sys
from pathlib import Path

src = Path(sys.argv[1]) / "source" / "src"


def edit(rel: str, old: str, new: str) -> None:
    p = src / rel
    t = p.read_text()
    n = t.count(old)
    assert n == 1, f"{rel}: anchor found {n} times:\n{old}"
    p.write_text(t.replace(old, new))
    print(f"patched {rel}")


# ── nj-igseed-1 ──
edit(
    "snapwave/snapwave_infragravity.f90",
    "    integer                                 :: valdensmax\n",
    "    integer                                 :: valdensmax\n"
    "    integer                                 :: nseed, iseed\n"
    "    integer, dimension(:), allocatable      :: seed   ! nj-igseed-1: fixed RNG seed for the random components\n",
)
edit(
    "snapwave/snapwave_infragravity.f90",
    "    ! Define random number between 0 and 1 for each wave component\n    do i=1,K\n",
    "    ! Define random number between 0 and 1 for each wave component\n"
    "    !\n"
    "    ! nj-igseed-1: RANDOM_NUMBER was never seeded, and libgfortran seeds itself from the OS,\n"
    "    ! so every run drew different components and SnapWave (via shinc2ig) did not repeat itself.\n"
    "    ! Re-seed with a FIXED value on every call: the same sample of components at every boundary\n"
    "    ! point and every call, independent of run history (restarts, dtwave, number of points).\n"
    "    call random_seed(size=nseed)\n"
    "    allocate(seed(nseed))\n"
    "    seed = (/(20121029 + 7919*iseed, iseed=1,nseed)/)\n"
    "    call random_seed(put=seed)\n"
    "    deallocate(seed)\n"
    "    !\n"
    "    do i=1,K\n",
)
# ── nj-wmseed-1 (1): seed the wavemaker phase draws ──
edit(
    "sfincs_wavemaker.f90",
    "   real*4    :: r\n",
    "   real*4    :: r\n"
    "   integer   :: nseed, iseed\n"
    "   integer, dimension(:), allocatable :: seed   ! nj-wmseed-1: fixed RNG seed for the wavemaker phases\n",
)
edit(
    "sfincs_wavemaker.f90",
    "   wavemaker_dfreq_ig = (wavemaker_freqmax_ig - wavemaker_freqmin_ig) / wavemaker_nfreqs_ig\n"
    "   do ifreq = 1, wavemaker_nfreqs_ig\n",
    "   wavemaker_dfreq_ig = (wavemaker_freqmax_ig - wavemaker_freqmin_ig) / wavemaker_nfreqs_ig\n"
    "   !\n"
    "   ! nj-wmseed-1: the random phases of the IG (and incident) wavemaker components below were\n"
    "   ! drawn with RANDOM_NUMBER, never seeded; libgfortran seeds itself from the OS, so every\n"
    "   ! wavemaker run drew different phases and did not repeat itself. Seed with a FIXED value here,\n"
    "   ! once, before the IG draws; the incident draws continue the same stream. A seed distinct from\n"
    "   ! igseed's. A restart re-runs this routine and gets the same phases.\n"
    "   call random_seed(size=nseed)\n"
    "   allocate(seed(nseed))\n"
    "   seed = (/(20121030 + 7919*iseed, iseed=1,nseed)/)\n"
    "   call random_seed(put=seed)\n"
    "   deallocate(seed)\n"
    "   !\n"
    "   do ifreq = 1, wavemaker_nfreqs_ig\n",
)
# ── nj-wmseed-1 (2): closed-form phase in absolute model time ──
edit(
    "sfincs_wavemaker.f90",
    "         wavemaker_phi_ig(ifreq)  = modulo(wavemaker_phi_ig(ifreq) + wavemaker_dphi_ig(ifreq) * dt, 2 * pi)\n"
    "         wavemaker_cost_ig(ifreq) = cos(2 * pi * t * wavemaker_freq_ig(ifreq) + wavemaker_phi_ig(ifreq))",
    "         ! nj-wmseed-1: was phi = modulo(phi + dphi*dt, 2 pi), a real*4 sum of dphi*dt from tstart that\n"
    "         ! restarts at a resumed run's new tstart (each component jumped by dphi*(t_resume - tstart)).\n"
    "         ! Closed form in ABSOLUTE model time t (s since tref, which a resume keeps), real*8;\n"
    "         ! wavemaker_phi_ig stays the initial phase phi0. Same frequencies f + dphi/2pi.\n"
    "         wavemaker_cost_ig(ifreq) = cos(2.0d0 * pi * t * wavemaker_freq_ig(ifreq) + wavemaker_phi_ig(ifreq)"
    " + wavemaker_dphi_ig(ifreq) * t)",
)
edit(
    "sfincs_wavemaker.f90",
    "            wavemaker_phi_inc(ifreq)  = modulo(wavemaker_phi_inc(ifreq) + wavemaker_dphi_inc(ifreq) * dt, 2 * pi)\n"
    "            wavemaker_cost_inc(ifreq) = cos(2 * pi * t * wavemaker_freq_inc(ifreq) + wavemaker_phi_inc(ifreq))",
    "            ! nj-wmseed-1: closed-form phase in absolute time, as for the IG components above\n"
    "            wavemaker_cost_inc(ifreq) = cos(2.0d0 * pi * t * wavemaker_freq_inc(ifreq) + wavemaker_phi_inc(ifreq)"
    " + wavemaker_dphi_inc(ifreq) * t)",
)
edit(
    "sfincs_lib.f90",
    'build_revision = "$Rev: v2.5.1beta Hautacam+branch:stable_snapwave_version"',
    'build_revision = "$Rev: v2.5.1beta Hautacam+branch:stable_snapwave_version nj-igseed-1 nj-wmseed-1"',
)
