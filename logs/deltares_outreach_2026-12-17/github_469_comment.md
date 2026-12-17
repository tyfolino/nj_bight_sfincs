A counterpoint on level scheduling: we built a wavefront (level-scheduled) OpenMP sweep on v2.3.3. On our Hurricane Sandy
model (~2.9 M SnapWave nodes, quadtree, 72 bins over 360°), SnapWave runs 5.7× faster than the serial sweep at the same
16 threads (whole run 2.4×), bit-identical over the full 72 h run. Our levels are probably much wider than in the
testbed models. Happy to share the diff.
