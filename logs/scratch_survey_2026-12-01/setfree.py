"""Read-only: freed bytes for cumulative candidate SETS, from inodes.tsv (inodes.py).
An inode is freed when every one of its links lies inside the union of the sets chosen so far.
    python setfree.py inodes.tsv sets.txt     # sets.txt: '## <tier name>' lines, then one path prefix per line
"""

import sys
from collections import defaultdict

inodes = defaultdict(lambda: [0, 0, []])  # ino -> [bytes, nlink, paths]
for line in open(sys.argv[1]):
    ino, b, n, p = line.rstrip("\n").split("\t", 3)
    e = inodes[ino]
    e[0], e[1] = int(b), int(n)
    e[2].append(p)
tiers, cur = [], None
for raw in open(sys.argv[2]):
    line = raw.strip()
    if not line:
        continue
    if line.startswith("## "):
        cur = (line[3:], [])
        tiers.append(cur)
    elif not line.startswith("#"):
        cur[1].append(line.rstrip("/"))


def inside(p, prefixes):
    return any(p == x or p.startswith(x + "/") for x in prefixes)


G = 1024**3
whole = [
    e for e in inodes.values() if len(e[2]) >= e[1]
]  # every link of the inode is on scratch
allpaths = [p for e in inodes.values() for p in e[2]]
chosen, prev = [], 0
for name, prefs in tiers:
    for x in prefs:
        if not any(inside(p, [x]) for p in allpaths):
            print(f"   !! matches nothing: {x}")
    chosen += prefs
    tot = sum(e[0] for e in whole if all(inside(p, chosen) for p in e[2]))
    alone = sum(e[0] for e in whole if all(inside(p, prefs) for p in e[2]))
    print(
        f"{name:62s} alone {alone / G:6.1f} G  cumulative {tot / G:6.1f} G  (+{(tot - prev) / G:.1f})"
    )
    prev = tot
print(
    f"scratch on disk (all inodes walked): {sum(e[0] for e in inodes.values()) / G:.1f} G"
)
