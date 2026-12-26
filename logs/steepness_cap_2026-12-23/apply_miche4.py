"""nj-miche-4 on top of the miche-3 source: three switches, all default 0 = the miche-3 code path.
  snapwave_nj_freezeref 1: a node is "finished" (frozen for the rest of the call) when its change is < crit x the largest BOUNDARY energy, not x the
                           domain's current largest energy (which one runaway node can inflate); the exit test uses the same scale. 2: also needs the IG energy to have settled.
  snapwave_nj_steepcap  1: the solver's last height ceiling becomes Hrms <= 0.88/k tanh(gammax k h / 0.88): gammax*h in shallow water, 0.88/k in deep water.
  snapwave_nj_trace     1: per iteration, print the node with the largest energy and the one with the largest change.
    python apply_miche4.py <tree>/source/src     every edit asserts its match count"""
import sys
from pathlib import Path
src = Path(sys.argv[1])
def edit(rel, old, new, count=1):
    p = src / rel; t = p.read_text(); n = t.count(old); assert n == count, f"{rel}: expected {count} x {old!r}, found {n}"; p.write_text(t.replace(old, new)); print(f"{rel}: {n} x")
S, D, I = "snapwave/snapwave_solver.f90", "snapwave/snapwave_data.f90", "sfincs_snapwave.f90"
a = "   integer                                   :: baldock_opt     ! option of Baldock"
edit(D, a, "   integer                                   :: nj_freezeref = 0, nj_steepcap = 0, nj_trace = 0   ! nj-miche-4\n" + a)
a = "   if (nj_relax <= 0.0 .or. nj_relax > 1.0) then "
edit(I, a, """   call read_int_input (500, 'snapwave_nj_freezeref', nj_freezeref, 0)            ! nj-miche-4
   call read_int_input (500, 'snapwave_nj_steepcap', nj_steepcap, 0)              ! nj-miche-4
   call read_int_input (500, 'snapwave_nj_trace', nj_trace, 0)                    ! nj-miche-4
   write(logstr,'(a,i2,a,i2,a,i2)')'SnapWave nj-miche-4: freezeref=', nj_freezeref, ' steepcap=', nj_steepcap, ' trace=', nj_trace
   call write_log(logstr, 0)
""" + a)
edit(S, "nj_fluxform, baldock_opt   ! nj-miche", "nj_fluxform, baldock_opt, nj_freezeref, nj_steepcap, nj_trace   ! nj-miche")
a = "   integer, dimension(:), allocatable         :: ok                     ! mask for fully iterated points\n"
edit(S, a, a + "   real*4, dimension(:,:), allocatable        :: eeold_ig               ! nj-miche-4\n   real*4                                     :: eeref, eeref_ig, hcap4, demax   ! nj-miche-4\n   integer                                    :: ke4, kd4               ! nj-miche-4\n")
a = "   allocate(ok(no_nodes)); ok=0\n"
edit(S, a, a + "   if (nj_freezeref == 2 .and. igwaves) allocate(eeold_ig(ntheta, no_nodes))   ! nj-miche-4\n")
a = "   ! 0-b) Determine IG source/sink term\n"
edit(S, a, """   ! nj-miche-4: the fixed scale of this call = the largest boundary energy per directional bin
   eeref = waveps
   eeref_ig = waveps
   if (nj_freezeref >= 1) then
      do k = 1, no_nodes
         if (.not.inner(k)) then
            eeref = max(eeref, maxval(ee(:, k)))
            if (igwaves) eeref_ig = max(eeref_ig, maxval(ee_ig(:, k)))
         endif
      enddo
   endif
   !
""" + a)
a = "            Eold(k) = sum(eeold(:, k))\n"
edit(S, a, a + "            if (nj_freezeref == 2 .and. igwaves) eeold_ig(:, k) = ee_ig(:, k)   ! nj-miche-4\n")
a = "                     Hk = sqrt(Ek/rhog8/depthlimfac)\n                     Ek = Ek/depthlimfac\n"
edit(S, a, """                     if (nj_steepcap == 1) then   ! nj-miche-4: ceiling that knows the wavelength
                        sig(k) = min(max(Ek/Ak, sigmin), sigmax)
                        call compute_celerities(depth(k), sig(k), sinth, costh, ntheta, gamma, dhdx(k), dhdy(k), sinhkh(k), Hmx(k), kwav(k), cg(k), ctheta(:,k))
                        hcap4 = 0.88/kwav(k)*tanh(gammax*kwav(k)*depth(k)/0.88)
                        depthlimfac = max(1.0, (sqrt(Ek/rhog8)/hcap4)**2.0)
                     endif
""" + a)
edit(S, "!$omp         A_ig, B_ig, C_ig, R_ig, ek_nosink, dovere_target, flx, flxa)", "!$omp         A_ig, B_ig, C_ig, R_ig, ek_nosink, dovere_target, flx, flxa, hcap4)")
a = """            if (diff(k)/eemax<crit .and. nofreeze(k) == 0) then   ! nj-miche-2 (#463)
               ok(k) = 1
            endif   
"""
edit(S, a, """            if (nj_freezeref == 0) then
               if (diff(k)/eemax<crit .and. nofreeze(k) == 0) then   ! nj-miche-2 (#463)
                  ok(k) = 1
               endif
            else                                                     ! nj-miche-4
               if (diff(k)/eeref<crit .and. nofreeze(k) == 0) then
                  if (nj_freezeref == 2 .and. igwaves) then
                     if (maxval(abs(ee_ig(:, k) - eeold_ig(:, k)))/eeref_ig < crit) ok(k) = 1
                  else
                     ok(k) = 1
                  endif
               endif
            endif
""")
a = "         error = swomp_maxval(diff, no_nodes)/eemax\n"
edit(S, a, a + """         if (nj_freezeref >= 1) error = swomp_maxval(diff, no_nodes)/eeref   ! nj-miche-4
         if (nj_trace == 1) then                                             ! nj-miche-4
            ke4 = 1
            kd4 = 1
            demax = -1.0
            do k = 1, no_nodes
               if (maxval(ee(:, k)) > maxval(ee(:, ke4))) ke4 = k
               if (diff(k) > demax) then
                  demax = diff(k)
                  kd4 = k
               endif
            enddo
            do itheta = 1, 2
               k = merge(ke4, kd4, itheta == 1)
               write(logstr,'(a,i4,a,i9,2f11.1,a,f7.2,a,2f8.2,a,f6.2,a,es9.2,a,es9.2,a,es9.2,a,es9.2,a,i4,a,i2)') merge('   trace E ', '   trace D ', itheta == 1), iter/4, ' node ', k, x(k), y(k), &
                  ' h', depth(k), ' hm0 old/new', sqrt(2.0)*sqrt(sum(eeold(:, k))*dtheta/rhog8), sqrt(2.0)*sqrt(sum(ee(:, k))*dtheta/rhog8), ' T', 2.0*pi/sig(k), &
                  ' D/E', DoverE(k), ' Swind', sum(WsorE(:, k))*dtheta, ' cg/ds', cg(k)/minval(ds(:, k)), ' turn', maxval(abs(ctheta(:, k)))*oneover2dtheta, &
                  ' bin', maxloc(ee(:, k), 1), ' bnd', merge(0, 1, inner(k))
               call write_log(logstr, 0)
            enddo
            write(logstr,'(a,es10.3,a,es10.3)')'   trace   eemax ', eemax, ' eeref ', eeref
            call write_log(logstr, 0)
         endif
""")
