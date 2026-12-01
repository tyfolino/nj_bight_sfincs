"""Read-only: one walk of /scratch/tpj8 -> inodes.tsv (ino, blocks_bytes, nlink, path) for set-wise 'freed' sums."""

import os
import sys

out = open(sys.argv[1], "w")
for dp, dns, fns in os.walk("/scratch/tpj8", followlinks=False):
    for n in fns:
        p = os.path.join(dp, n)
        try:
            s = os.lstat(p)
        except OSError:
            continue
        if not os.path.islink(p):
            out.write(f"{s.st_ino}\t{s.st_blocks * 512}\t{s.st_nlink}\t{p}\n")
