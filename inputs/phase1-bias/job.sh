#!/bin/bash
# Phase 1 biased run (docs/phase1-dataset.md, dimer bias): pull + hold with R_NN restraints.
# Environment as the 400 K job.sh; partition, node and layout are given to
# src/prep_bias_runs.py by the owner, never guessed. Resubmitting continues from
# BIAS-1.restart (positions, velocities, thermostat, counters and the grown targets).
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

if ! ended BIAS; then
    if [ -f BIAS-1.restart ]; then
        run BIAS-cont.inp "BIAS-cont-$SLURM_JOB_ID.out"
    else
        run BIAS.inp BIAS.out
    fi
fi

echo "Finished $(date)"
