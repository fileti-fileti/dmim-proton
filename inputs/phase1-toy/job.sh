#!/bin/bash
# Toy check of the R_NN restraint (docs/phase1-dataset.md): two 200-step MD runs of the
# 40-atom cluster, target shortened (TOY-short) and lengthened (TOY-long). Environment as the
# 400 K job.sh; partition, node and layout are given to src/prep_toy_restraint.py by the owner,
# never guessed. Resubmitting skips a finished run and repeats an unfinished one from step 0.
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

for p in TOY-short TOY-long; do
    grep -qs 'PROGRAM ENDED AT' "$p".out || run "$p".inp "$p".out
done

echo "Finished $(date)"
