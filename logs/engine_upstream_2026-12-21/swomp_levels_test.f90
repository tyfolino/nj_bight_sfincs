program levtest
   implicit none
   integer, parameter :: ntheta = 4
   integer :: n, seed, it, m, c, k, j, sw, L, ic, nbad_full, nbad_drop, nbad_fwd, trial, nn
   integer, allocatable :: prev(:,:,:), indx(:), nconn(:), order(:), start(:), seedarr(:)
   logical, allocatable :: inner(:)
   real*8, allocatable :: w(:,:,:), v0(:), vs(:), vl(:)
   integer :: nlev, nshare
   real*8 :: r
   nbad_full = 0; nbad_drop = 0; nbad_fwd = 0
   do trial = 1, 400
      n = 50 + mod(trial*37, 400)
      call random_seed(size=nn); allocate(seedarr(nn)); seedarr = 12345 + 7919*trial; call random_seed(put=seedarr); deallocate(seedarr)
      allocate(prev(2,ntheta,n), indx(n), nconn(n), order(n), start(n+1), inner(n), w(2,ntheta,n), v0(n), vs(n), vl(n))
      do k = 1, n
         call random_number(r); inner(k) = r < 0.75
         call random_number(r); v0(k) = r
         indx(k) = k
      enddo
      do k = n, 2, -1   ! random permutation
         call random_number(r); j = 1 + int(r*k); c = indx(k); indx(k) = indx(j); indx(j) = c
      enddo
      nconn = 0
      do k = 1, n
         if (inner(k)) cycle
         call random_number(r)
         if (r < 0.6) then
            do
               call random_number(r); j = 1 + int(r*n)
               if (inner(j)) exit
            enddo
            nconn(k) = j
         endif
      enddo
      do k = 1, n
         do it = 1, ntheta
            do m = 1, 2
               call random_number(r); prev(m,it,k) = 1 + int(r*n)
               call random_number(r); w(m,it,k) = r
               call random_number(r); if (r < 0.05) prev(m,it,k) = 0
            enddo
         enddo
      enddo
      ! serial
      vs = v0
      do sw = 1, 3
         do c = 1, n
            call body(indx(c), vs)
         enddo
      enddo
      ! levels (full), adversarial order within a level
      call swomp_levels(n, ntheta, prev, inner, nconn, indx, order, start, nlev, nshare)
      vl = v0
      do sw = 1, 3
         do L = 1, nlev
            do ic = start(L+1) - 1, start(L), -1
               call body(indx(order(ic)), vl)
            enddo
         enddo
      enddo
      if (any(transfer(vl, 1_8, n) /= transfer(vs, 1_8, n))) nbad_full = nbad_full + 1
      call swomp_levels_drop(n, ntheta, prev, inner, nconn, indx, order, start, nlev, nshare)
      vl = v0
      do sw = 1, 3
         do L = 1, nlev
            do ic = start(L+1) - 1, start(L), -1
               call body(indx(order(ic)), vl)
            enddo
         enddo
      enddo
      if (any(transfer(vl, 1_8, n) /= transfer(vs, 1_8, n))) nbad_drop = nbad_drop + 1
      call swomp_levels_fwd(n, ntheta, prev, inner, nconn, indx, order, start, nlev, nshare)
      vl = v0
      do sw = 1, 3
         do L = 1, nlev
            do ic = start(L+1) - 1, start(L), -1
               call body(indx(order(ic)), vl)
            enddo
         enddo
      enddo
      if (any(transfer(vl, 1_8, n) /= transfer(vs, 1_8, n))) nbad_fwd = nbad_fwd + 1
      deallocate(prev, indx, nconn, order, start, inner, w, v0, vs, vl)
   enddo
   print '(a,i4,a)', 'full schedule:      ', nbad_full, ' of 400 random graphs differ from the serial sweep'
   print '(a,i4,a)', 'Neumann edges cut:  ', nbad_drop, ' of 400 random graphs differ from the serial sweep'
   print '(a,i4,a)', 'forward edges only: ', nbad_fwd, ' of 400 random graphs differ from the serial sweep'
contains
   subroutine body(k, v)
      integer, intent(in) :: k
      real*8, intent(inout) :: v(:)
      real*8 :: s
      integer :: it2, m2, j2, kn
      if (.not. inner(k)) return
      s = 0.5d0*v(k)
      do it2 = 1, ntheta
         do m2 = 1, 2
            j2 = prev(m2,it2,k)
            if (j2 > 0) s = s + w(m2,it2,k)*v(j2)
         enddo
      enddo
      v(k) = sin(3.0d0*s) + 0.1d0*s
      do kn = 1, size(v)          ! the #462 copy: every Neumann node of k
         if (nconn(kn) == k) v(kn) = v(k)
      enddo
   end subroutine body
   subroutine swomp_levels(n, ntheta, prev, inner, nconn, indx, order, start, nlev, nshare)
   ! nj-swomp-2 (on upstream 2c4301b): level schedule of one sweep direction.
   ! Writer of node j in the sweep: j itself when inner; its inner node nconn(j) when j is a
   ! Neumann node whose inner node is inner (the #462 copy at the end of that node's body);
   ! otherwise nobody (j is never written in the sweep and imposes nothing).
   ! Visiting inner nodes in sweep order (c = position), each node k gets
   ! level = max(lb(k), 1 + level of the writer of every upwind node j written EARLIER in the
   ! order), then pushes lb = its level + 1 onto the writer of every upwind node written LATER
   ! in the order. So for every pair (reader k, writer w of j in prev(:,:,k), w /= k) the one
   ! later in the order has the strictly higher level: w earlier -> k reads w's value of this
   ! sweep, w later -> k reads the previous sweep's, as in the serial sweep. A node never
   ! orders against itself (it reads its own Neumann copy, if at all, before writing it).
   ! nshare = nodes with two writers (inner AND a Neumann node of another node): the caller
   ! then keeps the serial sweep.
   ! Output: order(start(L):start(L+1)-1) = the positions of level L, ascending. One pass,
   ! O(2*ntheta*n), integer only.
   implicit none
   integer, intent(in)  :: n, ntheta
   integer, intent(in)  :: prev(2, ntheta, n), indx(n), nconn(n)
   logical, intent(in)  :: inner(n)
   integer, intent(out) :: order(n), start(n + 1), nlev, nshare
   integer, allocatable :: pos(:), lev(:), lb(:), nxt(:), wr(:)
   integer              :: c, k, j, m, it, L, wj
   !
   allocate(pos(n), lev(n), lb(n), wr(n))
   do c = 1, n
      pos(indx(c)) = c
   enddo
   nshare = 0
   do j = 1, n
      wr(j) = 0
      if (inner(j)) wr(j) = j
      if (nconn(j) > 0 .and. nconn(j) /= j) then
         if (inner(nconn(j))) then
            if (inner(j)) nshare = nshare + 1
            wr(j) = nconn(j)
         endif
      endif
   enddo
   lev  = 0
   lb   = 1
   nlev = 0
   do c = 1, n
      k = indx(c)
      if (.not. inner(k)) cycle
      L = lb(k)
      do it = 1, ntheta
         do m = 1, 2
            j = prev(m, it, k)
            if (j < 1) cycle
            wj = wr(j)
            if (wj == 0 .or. wj == k) cycle
            if (pos(wj) < c) L = max(L, lev(wj) + 1)
         enddo
      enddo
      lev(k) = L
      nlev   = max(nlev, L)
      do it = 1, ntheta
         do m = 1, 2
            j = prev(m, it, k)
            if (j < 1) cycle
            wj = wr(j)
            if (wj == 0 .or. wj == k) cycle
            if (pos(wj) > c) lb(wj) = max(lb(wj), L + 1)
         enddo
      enddo
   enddo
   allocate(nxt(nlev + 1))
   nxt = 0
   do c = 1, n
      k = indx(c)
      if (inner(k)) nxt(lev(k)) = nxt(lev(k)) + 1
   enddo
   start(1) = 1
   do L = 1, nlev
      start(L + 1) = start(L) + nxt(L)
   enddo
   nxt(1:nlev) = start(1:nlev)
   do c = 1, n
      k = indx(c)
      if (.not. inner(k)) cycle
      order(nxt(lev(k))) = c
      nxt(lev(k)) = nxt(lev(k)) + 1
   enddo
   deallocate(pos, lev, lb, nxt, wr)
   end subroutine swomp_levels

   subroutine swomp_levels_drop(n, ntheta, prev, inner, nconn, indx, order, start, nlev, nshare)
   ! nj-swomp-2 (on upstream 2c4301b): level schedule of one sweep direction.
   ! Writer of node j in the sweep: j itself when inner; its inner node nconn(j) when j is a
   ! Neumann node whose inner node is inner (the #462 copy at the end of that node's body);
   ! otherwise nobody (j is never written in the sweep and imposes nothing).
   ! Visiting inner nodes in sweep order (c = position), each node k gets
   ! level = max(lb(k), 1 + level of the writer of every upwind node j written EARLIER in the
   ! order), then pushes lb = its level + 1 onto the writer of every upwind node written LATER
   ! in the order. So for every pair (reader k, writer w of j in prev(:,:,k), w /= k) the one
   ! later in the order has the strictly higher level: w earlier -> k reads w's value of this
   ! sweep, w later -> k reads the previous sweep's, as in the serial sweep. A node never
   ! orders against itself (it reads its own Neumann copy, if at all, before writing it).
   ! nshare = nodes with two writers (inner AND a Neumann node of another node): the caller
   ! then keeps the serial sweep.
   ! Output: order(start(L):start(L+1)-1) = the positions of level L, ascending. One pass,
   ! O(2*ntheta*n), integer only.
   implicit none
   integer, intent(in)  :: n, ntheta
   integer, intent(in)  :: prev(2, ntheta, n), indx(n), nconn(n)
   logical, intent(in)  :: inner(n)
   integer, intent(out) :: order(n), start(n + 1), nlev, nshare
   integer, allocatable :: pos(:), lev(:), lb(:), nxt(:), wr(:)
   integer              :: c, k, j, m, it, L, wj
   !
   allocate(pos(n), lev(n), lb(n), wr(n))
   do c = 1, n
      pos(indx(c)) = c
   enddo
   nshare = 0
   do j = 1, n
      wr(j) = 0
      if (inner(j)) wr(j) = j
      if (nconn(j) > 0 .and. nconn(j) /= j) then
         if (inner(nconn(j))) then
            if (inner(j)) nshare = nshare + 1
            ! dropped
         endif
      endif
   enddo
   lev  = 0
   lb   = 1
   nlev = 0
   do c = 1, n
      k = indx(c)
      if (.not. inner(k)) cycle
      L = lb(k)
      do it = 1, ntheta
         do m = 1, 2
            j = prev(m, it, k)
            if (j < 1) cycle
            wj = wr(j)
            if (wj == 0 .or. wj == k) cycle
            if (pos(wj) < c) L = max(L, lev(wj) + 1)
         enddo
      enddo
      lev(k) = L
      nlev   = max(nlev, L)
      do it = 1, ntheta
         do m = 1, 2
            j = prev(m, it, k)
            if (j < 1) cycle
            wj = wr(j)
            if (wj == 0 .or. wj == k) cycle
            if (pos(wj) > c) lb(wj) = max(lb(wj), L + 1)
         enddo
      enddo
   enddo
   allocate(nxt(nlev + 1))
   nxt = 0
   do c = 1, n
      k = indx(c)
      if (inner(k)) nxt(lev(k)) = nxt(lev(k)) + 1
   enddo
   start(1) = 1
   do L = 1, nlev
      start(L + 1) = start(L) + nxt(L)
   enddo
   nxt(1:nlev) = start(1:nlev)
   do c = 1, n
      k = indx(c)
      if (.not. inner(k)) cycle
      order(nxt(lev(k))) = c
      nxt(lev(k)) = nxt(lev(k)) + 1
   enddo
   deallocate(pos, lev, lb, nxt, wr)
   end subroutine swomp_levels_drop
   subroutine swomp_levels_fwd(n, ntheta, prev, inner, nconn, indx, order, start, nlev, nshare)
   ! nj-swomp-2 (on upstream 2c4301b): level schedule of one sweep direction.
   ! Writer of node j in the sweep: j itself when inner; its inner node nconn(j) when j is a
   ! Neumann node whose inner node is inner (the #462 copy at the end of that node's body);
   ! otherwise nobody (j is never written in the sweep and imposes nothing).
   ! Visiting inner nodes in sweep order (c = position), each node k gets
   ! level = max(lb(k), 1 + level of the writer of every upwind node j written EARLIER in the
   ! order), then pushes lb = its level + 1 onto the writer of every upwind node written LATER
   ! in the order. So for every pair (reader k, writer w of j in prev(:,:,k), w /= k) the one
   ! later in the order has the strictly higher level: w earlier -> k reads w's value of this
   ! sweep, w later -> k reads the previous sweep's, as in the serial sweep. A node never
   ! orders against itself (it reads its own Neumann copy, if at all, before writing it).
   ! nshare = nodes with two writers (inner AND a Neumann node of another node): the caller
   ! then keeps the serial sweep.
   ! Output: order(start(L):start(L+1)-1) = the positions of level L, ascending. One pass,
   ! O(2*ntheta*n), integer only.
   implicit none
   integer, intent(in)  :: n, ntheta
   integer, intent(in)  :: prev(2, ntheta, n), indx(n), nconn(n)
   logical, intent(in)  :: inner(n)
   integer, intent(out) :: order(n), start(n + 1), nlev, nshare
   integer, allocatable :: pos(:), lev(:), lb(:), nxt(:), wr(:)
   integer              :: c, k, j, m, it, L, wj
   !
   allocate(pos(n), lev(n), lb(n), wr(n))
   do c = 1, n
      pos(indx(c)) = c
   enddo
   nshare = 0
   do j = 1, n
      wr(j) = 0
      if (inner(j)) wr(j) = j
      if (nconn(j) > 0 .and. nconn(j) /= j) then
         if (inner(nconn(j))) then
            if (inner(j)) nshare = nshare + 1
            wr(j) = nconn(j)
         endif
      endif
   enddo
   lev  = 0
   lb   = 1
   nlev = 0
   do c = 1, n
      k = indx(c)
      if (.not. inner(k)) cycle
      L = lb(k)
      do it = 1, ntheta
         do m = 1, 2
            j = prev(m, it, k)
            if (j < 1) cycle
            wj = wr(j)
            if (wj == 0 .or. wj == k) cycle
            if (pos(wj) < c) L = max(L, lev(wj) + 1)
         enddo
      enddo
      lev(k) = L
      nlev   = max(nlev, L)
      do it = 1, ntheta
         do m = 1, 2
            j = prev(m, it, k)
            if (j < 1) cycle
            wj = wr(j)
            if (wj == 0 .or. wj == k) cycle
            if (pos(wj) > c .and. wj == j) lb(wj) = max(lb(wj), L + 1)   ! §5 plan: no anti-dependency on Neumann copies
         enddo
      enddo
   enddo
   allocate(nxt(nlev + 1))
   nxt = 0
   do c = 1, n
      k = indx(c)
      if (inner(k)) nxt(lev(k)) = nxt(lev(k)) + 1
   enddo
   start(1) = 1
   do L = 1, nlev
      start(L + 1) = start(L) + nxt(L)
   enddo
   nxt(1:nlev) = start(1:nlev)
   do c = 1, n
      k = indx(c)
      if (.not. inner(k)) cycle
      order(nxt(lev(k))) = c
      nxt(lev(k)) = nxt(lev(k)) + 1
   enddo
   deallocate(pos, lev, lb, nxt, wr)
   end subroutine swomp_levels_fwd
end program levtest
