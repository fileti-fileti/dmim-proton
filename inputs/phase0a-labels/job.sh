#!/bin/bash
# Phase 0a (i) label-settings test (docs/phase0a-label-settings.md): one frame, one single
# point per setting, in sequence. Environment as the biased-run job.sh; partition, node and
# layout are given to src/prep_label_test.py by the owner, never guessed. Resubmitting skips
# the settings whose output has ended and reruns the others from the start (ATOMIC guess).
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

for s in @SETTINGS@; do
    if grep -qs 'PROGRAM ENDED AT' "$s.out"; then
        echo "$s already ended"
        continue
    fi
    echo "$s start $(date +%s)"
    run "$s.inp" "$s.out" || echo "$s FAILED (exit $?)"
    echo "$s end $(date +%s)"
done

echo "Finished $(date)"
