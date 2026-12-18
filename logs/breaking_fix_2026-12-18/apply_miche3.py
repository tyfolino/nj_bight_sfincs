"""nj-miche-3: let the upstream keyword `snapwave_baldock_opt` (read by stock v2.3.3, default 1, but never
passed on) reach the five INCIDENT-wave Baldock calls of the solver. Default 1 = the miche-2 code path;
2 = the cubic form already in `baldock()` (Dw ~ (Hmax^3 + H^3)/(gamma h)). IG-wave calls stay at opt 1.

    python apply_miche3.py <tree>/source/src      (a copy of src-miche = the miche-2 source)
Every edit asserts its exact match count, so a drifted tree fails instead of half-patching."""

import sys
from pathlib import Path

src = Path(sys.argv[1])


def edit(rel, old, new, count):
    p = src / rel
    t = p.read_text()
    n = t.count(old)
    assert n == count, f"{rel}: expected {count} x {old!r}, found {n}"
    p.write_text(t.replace(old, new))
    print(f"{rel}: {n} x replaced")


S = "snapwave/snapwave_solver.f90"
edit(
    S,
    "use snapwave_data, only: nj_hk_uncapped, nj_relax, nj_warmstart, nj_force_applied, nj_fluxform   ! nj-miche",
    "use snapwave_data, only: nj_hk_uncapped, nj_relax, nj_warmstart, nj_force_applied, nj_fluxform, baldock_opt   ! nj-miche (baldock_opt: nj-miche-3)",
    1,
)
# incident-wave calls: initial condition (wind off / on), the sweep, the output loop (wind / no wind)
edit(
    S,
    "call baldock(rho, g, alfa, gamma, depth(k), Hk, Tp(k), 1, Dwk, Hmx(k))",
    "call baldock(rho, g, alfa, gamma, depth(k), Hk, Tp(k), baldock_opt, Dwk, Hmx(k))   ! nj-miche-3",
    1,
)
edit(
    S,
    "call baldock(rho, g, alfa, gamma, depth(k), Hk, 2.0*pi/sig(k), 1, Dwk, Hmx(k))",
    "call baldock(rho, g, alfa, gamma, depth(k), Hk, 2.0*pi/sig(k), baldock_opt, Dwk, Hmx(k))   ! nj-miche-3",
    1,
)
edit(
    S,
    "call baldock(rho, g, alfa, gamma, depth(k), Hk, 2*pi/sig(k) , 1, Dwk, Hmx(k))",
    "call baldock(rho, g, alfa, gamma, depth(k), Hk, 2*pi/sig(k) , baldock_opt, Dwk, Hmx(k))   ! nj-miche-3",
    1,
)
edit(
    S,
    "call baldock(rho, g, alfa, gamma, depth(k), H(k), 2.0*pi/sig(k), 1, Dw(k), Hmx(k))",
    "call baldock(rho, g, alfa, gamma, depth(k), H(k), 2.0*pi/sig(k), baldock_opt, Dw(k), Hmx(k))   ! nj-miche-3",
    1,
)
edit(
    S,
    "call baldock(rho, g, alfa, gamma, depth(k), H(k), Tp(k), 1, Dw(k), Hmx(k))",
    "call baldock(rho, g, alfa, gamma, depth(k), H(k), Tp(k), baldock_opt, Dw(k), Hmx(k))   ! nj-miche-3",
    1,
)
# guard + log line (sfincs_snapwave.f90 reads the keyword already, line ~673)
edit(
    "sfincs_snapwave.f90",
    "   write(logstr,'(a,i2,a,i2,a,f6.3,a,i2,a,i2,a,i2)')'SnapWave nj-miche-2: miche=', nj_miche, ' hk_uncapped=', nj_hk_uncapped, &",
    "   if (baldock_opt /= 1 .and. baldock_opt /= 2) then                              ! nj-miche-3\n"
    "      write(logstr,'(a,i3,a)')'SnapWave nj-miche-3: snapwave_baldock_opt = ', baldock_opt, ' is not 1 or 2; set to 1'\n"
    "      call write_log(logstr, 1)\n"
    "      baldock_opt = 1\n"
    "   endif\n"
    "   write(logstr,'(a,i2)')'SnapWave nj-miche-3: baldock_opt (incident waves) = ', baldock_opt\n"
    "   call write_log(logstr, 0)\n"
    "   write(logstr,'(a,i2,a,i2,a,f6.3,a,i2,a,i2,a,i2)')'SnapWave nj-miche-2: miche=', nj_miche, ' hk_uncapped=', nj_hk_uncapped, &",
    1,
)
edit("sfincs_lib.f90", 'nj-swomp-1 nj-swomp-2"', 'nj-swomp-1 nj-swomp-2 nj-miche-3"', 1)
