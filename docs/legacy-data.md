# Legacy data (read-only, ADR-0008)

Source: neumann `~/aveiro/DMim` (owner's NaFSI/amine work behind paper 1, Fileti et al.,
J. Energy Storage 180, 124255 (2026)). It stays in place and is never edited. Small inputs
(CP2K inputs, job scripts, final geometries, GROMACS topologies and small analysis files,
946 files, 39 MB) were copied verbatim on 2026-12-10 to
`data/legacy-inputs/aveiro-DMim/`, with checksums in
`data/legacy-inputs/MANIFEST-aveiro-DMim.sha256`. Trajectories, restarts, wavefunctions and
cubes were not copied (the directory holds ~800 GB, 702 GB of it in `classicas/`).

Facts below come from the files and from `sacct` (2026-12-10). Anything not checked is
TODO(owner).

## Directories

| Path (under `~/aveiro/DMim`) | System | Atoms | Cell (Å) | Level | Length |
|---|---|---|---|---|---|
| `OLD-simulations/1:1` | NaFSI:DMIm 1:1 (20 Na, 20 FSI, 20 DMIm) | 500 | 19.46 | BLYP-D3 | 65,802 steps in `PRODUCTION-1.ener` |
| `OLD-simulations/1:4` | NaFSI:DMIm 1:4 (8, 8, 32) | 560 | 18.20 | BLYP-D3, NVT 300 K, 0.5 fs | 65,034 steps in `PRODUCTION-1.ener` |
| `OLD-simulations/1:8` | NaFSI:DMIm 1:8 (4, 4, 32) | 520 | 17.53 | BLYP-D3 | 64,881 steps |
| `OLD-simulations/1:1-no-grimme` | 1:1 without D3 | 500 | — | BLYP | D3 sensitivity test of paper 1 |
| `OLD-simulations/pure` | pure DMIm (34 molecules) | 510 | 17.15 | BLYP-D3 | 65,117 steps |
| `OLD-simulations/vacuo/{dmim,ion-pair}` | isolated DMIm; Na/FSI pair | 15; 10 | 18.0 | BLYP-D3 | 1 + 10 ps |
| `imidazol/` | NaFSI:Im 1:4 (9 Na, 36 Im) | 414 | 17.21 | BLYP-D3 | 65,000 steps (32.5 ps) |
| `pirrol/` | NaFSI:MPy 1:4 (7 Na, 28 MPy) | 630 | 18.20 | BLYP-D3 | 65,000 steps (32.5 ps) |
| `11/`, `14/`, `18/` | 2026 reruns of 1:1, 1:4, 1:8, forces and velocities every step | 500/560/520 | as above | BLYP-D3 | 20,000 / 11,386 / 5,011 steps done |
| `REFTRAJ/{11,14,18}` | relabel of the 30 ps trajectories, every 6th snapshot | as above | as above | PBE-D3, see below | 10,000 frames each |
| `REFTRAJ/11/benchmark-{128,2maq}` | CP2K MPI × threads scans | 500 | — | — | — |
| `OLD-simulations/classicas/{npt,nvt}/{1:1..1:8,dmim-puro}` | NaFSI:DMIm classical MD | — | — | GROMACS, OPLS-AA | density, viscosity, MSD, RDF files present |

The confout files are coordinate blocks for `@INCLUDE` (no xyz header).

## Levels of theory

- **AIMD (paper 1 and reruns):** CP2K 2024.1, BLYP + D3 (`dftd3.dat`, reference BLYP),
  DZVP-MOLOPT-SR-GTH, GTH-BLYP pseudopotentials, CUTOFF 350 / REL_CUTOFF 40 Ry,
  EPS_SCF 1e-6, OT/DIIS, NVT Nosé 300 K (TIMECON 100 fs), 0.5 fs. The 2026 reruns
  (`11/`, `14/`, `18/`) add `D3_EXCLUDE_KIND 7` (Na excluded from D3) and the analytical
  stress tensor; the `REFTRAJ/11/PRODUCTION.inp` copy also prints Mulliken, Löwdin and
  Hirshfeld charges every step and the density cube every 600 steps.
- **REFTRAJ relabel:** CP2K 2024.1, PBE + D3 (reference PBE), DZVP-MOLOPT-SR-GTH,
  CUTOFF 650 / REL_CUTOFF 65 Ry, EPS_SCF 1e-7, `EVAL ENERGY_FORCES`, snapshots 1–59,995
  with STRIDE 6 (one frame every 3 fs: strongly correlated). **The pseudopotentials are
  GTH-BLYP-qN while the functional is PBE** (all three inputs). This mismatch decides
  whether these labels can join a PBE-level dataset (BRAINSTORM D4).

## Measured cost (from the run files and `sacct`)

| Run | Job | Node | Layout (from `REFTRAJ.out`) | Elapsed | Mean s/frame (`REFTRAJ-1.ener`, last column) |
|---|---|---|---|---|---|
| REFTRAJ 1:1 | 2910 | n10, 128 CPUs | 64 MPI × 2 threads | 23-13:03:29 | 203.4 |
| REFTRAJ 1:4 | 2919 | n09, 128 CPUs | 64 × 2 | 22-16:49:32 | 196.1 |
| REFTRAJ 1:8 | 2920 | n11, 96 CPUs | 48 × 2 | 17-10:46:01 | 150.8 |

Job 2919 ran 22 days on n09 and completed (April 2026). The owner's note that n09 kills
CP2K jobs after ~11–13 h may describe a later state: TODO(owner): still true?

## Job-script layouts found (templates, not decisions)

- `REFTRAJ/14/script-amd` (used for 2919): `-N 1 -n 64 --cpus-per-task=2
  --nodelist=n09`, `OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK`, `module load
  cp2k/2024.1-gcc-12.2.0-iy4ur5k`, `mpirun --mca opal_set_max_sys_limits 1 --mca btl
  ^openib cp2k.psmp`.
- `*/script-epyc` (n12, `EPYC_9734`): `-n 224 --cpus-per-task=2`, but the script's echo
  says "MPI ranks: 56 ... Total cores: 112". TODO(owner): which n12 layout is the
  benchmarked one (the global reference is
  `~/prussian-blue/cubo/dataset/cubo222/submit_FM_test.sh`).
- `14/script` (2026 rerun on n10): `-n 128`, `mpirun -n 96 cp2k.popt`.
- Benchmarks `REFTRAJ/11/benchmark-128/bench_*`: the "CP2K" total-time line gives
  64×2 = 825 s, 128×1 = 1105 s, 32×4 = 1746 s, 8×16 = 6659 s, 16×8 = 3478 s,
  4×32 = 10118 s; 1×128 and 2×64 have no time line (input `EQUIL.inp` of the 1:1 box;
  steps run: TODO(owner)).

## Open points
1. Which trajectory each `REFTRAJ` relabel read: the local `REFTRAJ/<c>/PRODUCTION-pos-1.xyz`
   (1.9 GB for 1:1); TODO(owner): is it the paper-1 production of `OLD-simulations/<c>`?
2. Whether the classical topologies (`dmim.itp`, `fsi.itp`, `oplsaa.ff/`) were modified
   from stock OPLS-AA (needed before building DMImH+, MImH+ and ImH+ topologies).
