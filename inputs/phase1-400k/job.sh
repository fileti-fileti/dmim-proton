#!/bin/bash
# Phase 1, 400 K branch: EQUIL -> PROD at 400 K from the seed's GEO_OPT geometry
# (docs/phase1-dataset.md). Environment as the seed job.sh (legacy REFTRAJ/14/script-amd);
# partition, node and layout are given to src/prep_400k_runs.py by the owner, never guessed.
# Resubmitting this script continues from the last finished stage (or its restart file).
#SBATCH --job-name=@JOBNAME@
#SBATCH -p @PARTITION@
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

echo "Job $SLURM_JOB_ID on $(hostname): $SLURM_NTASKS MPI x $OMP_NUM_THREADS threads; $(date)"

run() { mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i "$1" -o "$2"; }
ended() { grep -qs 'PROGRAM ENDED AT' "$1".out "$1"-cont-*.out; }

if ! ended EQUIL; then
    if [ -f EQUIL-1.restart ]; then
        run EQUIL-cont.inp "EQUIL-cont-$SLURM_JOB_ID.out"
    else
        cp start.inc coords.inc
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
