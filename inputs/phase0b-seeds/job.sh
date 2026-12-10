#!/bin/bash
# Phase 0b seed: GEO_OPT -> EQUIL -> PROD (docs/phase0b-seeds.md). Layout and environment
# copied from the owner's benchmarked legacy script REFTRAJ/14/script-amd (64 MPI x 2 on
# 128-CPU nodes; REFTRAJ/18 used 48 x 2 on n11). Resubmitting this script continues from
# the last finished stage (or from the stage's own restart file).
#SBATCH --job-name=@JOBNAME@
#SBATCH -N 1
#SBATCH -n @NTASKS@
#SBATCH --cpus-per-task=@CPT@
#SBATCH --nodelist=@NODE@
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
#SBATCH --time=infinite
#SBATCH --mem=0

set -euo pipefail

module purge
module load @MODULE@

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export MKL_NUM_THREADS=$SLURM_CPUS_PER_TASK
export STACKSIZE=1G
export LIBXSMM_DEFAULT_QUANTIZATION=1

NAT=@NAT@
echo "Job $SLURM_JOB_ID on $(hostname): $SLURM_NTASKS MPI x $OMP_NUM_THREADS threads; $(date)"

run() { mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i "$1" -o "$2"; }
ended() { grep -qs 'PROGRAM ENDED AT' "$1".out "$1"-cont-*.out; }

if ! ended GEO; then
    cp seed.inc coords.inc
    run GEO.inp GEO.out
fi

if ! ended EQUIL; then
    if [ -f EQUIL-1.restart ]; then
        run EQUIL-cont.inp "EQUIL-cont-$SLURM_JOB_ID.out"
    else
        tail -n "$NAT" GEO-pos-1.xyz > coords.inc
        run EQUIL.inp EQUIL.out
    fi
fi

if ! ended PROD; then
    if [ -f PROD-1.restart ]; then
        run PROD-cont.inp "PROD-cont-$SLURM_JOB_ID.out"
    else
        run PROD.inp PROD.out
    fi
fi

echo "Finished $(date)"
