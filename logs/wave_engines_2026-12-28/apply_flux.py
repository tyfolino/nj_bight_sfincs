"""nj-fluxform-1: our interpolated-flux upwind inflow (nj-miche-2 `snapwave_nj_fluxform`) on upstream 2c4301b + seeds + swomp. Exact-match anchors; default 0 = upstream."""
import sys; from pathlib import Path
R = Path(sys.argv[1]) / "source/src"
def sub(f, pairs):
    p = R / f; s = p.read_text()
    for a, b in pairs:
        if s.count(a) != 1: sys.exit(f"{f}: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_text(s)
sub("snapwave/snapwave_data.f90", [("   real*4                                    :: gammax          ! max wave height/water depth ratio   \n",
  "   real*4                                    :: gammax          ! max wave height/water depth ratio   \n   integer                                   :: nj_fluxform = 0 ! nj-fluxform-1: 1 = upwind inflow is the interpolated flux w1*cg1*ee1 + w2*cg2*ee2, not cgprev*eeprev\n")])
sub("snapwave/snapwave_input.f90", [("   call get_keyword(500, 'snapwave_crit', ", "   call get_keyword(500, 'snapwave_nj_fluxform',            nj_fluxform,          0)                           ! nj-fluxform-1\n   call get_keyword(500, 'snapwave_crit', ")])
sub("sfincs_lib.f90", [("nj-swomp-1 nj-swomp-2\"", "nj-swomp-1 nj-swomp-2 nj-fluxform-1\"")])
F = "snapwave/snapwave_solver.f90"
sub(F, [
 ("   real*4, dimension(:), allocatable          :: eeprev, cgprev         ! energy density and group velocity at upwind intersection point\n",
  "   real*4, dimension(:), allocatable          :: eeprev, cgprev         ! energy density and group velocity at upwind intersection point\n   real*4, dimension(:), allocatable          :: flxe, flxa, flxig      ! nj-fluxform-1: upwind energy, action and IG energy flux\n"),
 ("   allocate(cgprev(ntheta)); cgprev=0.0\n", "   allocate(cgprev(ntheta)); cgprev=0.0\n   allocate(flxe(ntheta), flxa(ntheta), flxig(ntheta)); flxe=0.0; flxa=0.0; flxig=0.0   ! nj-fluxform-1\n"),
 ("      !$omp         Dfk_ig, Dwk_ig, eeprev, cgprev, eeprev_ig, cgprev_ig, aaprev, &\n", "      !$omp         Dfk_ig, Dwk_ig, eeprev, cgprev, eeprev_ig, cgprev_ig, aaprev, flxe, flxa, flxig, &\n"),
 ("         ! --- Step 3: Source and sink terms ------------------------------------------\n",
  """         ! nj-fluxform-1: the upwind inflow used below. 0 = upstream (product of the two interpolations)
         !
         do itheta = 1, ntheta
            if (nj_fluxform == 1) then
               k1 = prev(1, itheta, k)
               k2 = prev(2, itheta, k)
               flxe(itheta) = w(1, itheta, k) * cg(k1) * ee(itheta, k1) + w(2, itheta, k) * cg(k2) * ee(itheta, k2)
               if (wind) then
                  flxa(itheta) = w(1, itheta, k) * cg(k1) * aa(itheta, k1) + w(2, itheta, k) * cg(k2) * aa(itheta, k2)
                  flxa(itheta) = min(flxa(itheta), flxe(itheta) / sigmin)
                  flxa(itheta) = max(flxa(itheta), flxe(itheta) / sigmax)
               endif
               if (igwaves) flxig(itheta) = w(1, itheta, k) * cg_ig(k1) * ee_ig(itheta, k1) + w(2, itheta, k) * cg_ig(k2) * ee_ig(itheta, k2)
            else
               flxe(itheta) = cgprev(itheta) * eeprev(itheta)
               if (wind) flxa(itheta) = cgprev(itheta) * aaprev(itheta)
               if (igwaves) flxig(itheta) = cgprev_ig(itheta) * eeprev_ig(itheta)
            endif
         enddo
         !
         ! --- Step 3: Source and sink terms ------------------------------------------
"""),
 ("(oneoverdt * ee(itheta, k) + cgprev(itheta) * eeprev(itheta) / ds(itheta, k)) &", "(oneoverdt * ee(itheta, k) + flxe(itheta) / ds(itheta, k)) &"),
 ("            R(itheta) = oneoverdt * ee(itheta, k) + cgprev(itheta) * eeprev(itheta) / ds(itheta, k) &", "            R(itheta) = oneoverdt * ee(itheta, k) + flxe(itheta) / ds(itheta, k) &"),
 ("aa(itheta, k) + cgprev(itheta) * aaprev(itheta) / ds(itheta, k)", "aa(itheta, k) + flxa(itheta) / ds(itheta, k)"),
 ("aa(1, k) + cgprev(1) * aaprev(1) / ds(1, k)", "aa(1, k) + flxa(1) / ds(1, k)"),
 ("aa(ntheta, k) + cgprev(ntheta) * aaprev(ntheta) / ds(ntheta, k)", "aa(ntheta, k) + flxa(ntheta) / ds(ntheta, k)"),
 ("                            + cgprev_ig(itheta) * eeprev_ig(itheta) / ds(itheta, k) &", "                            + flxig(itheta) / ds(itheta, k) &"),
])
p = R / F; t = p.read_text(); i = t.index("   subroutine solve_energy_balance2Dstat("); j = t.index("implicit none", i); j = t.rindex("\n", 0, j) + 1
t = t[:j] + "   use snapwave_data, only: nj_fluxform   ! nj-fluxform-1\n" + t[j:]; p.write_text(t)
print("applied")
