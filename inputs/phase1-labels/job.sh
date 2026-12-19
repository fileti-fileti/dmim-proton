#!/bin/bash
# Phase 1 labels (docs/phase1-dataset.md): the frames of one chunk file, one CP2K single point
# each (label input R, ATOMIC guess), in sequence. Written by src/prep_labels.py for one node;
# partition, node and layout are given to it by the owner, never guessed.
# Usage, in runs/phase1-labels/:  sbatch -J <name> job-@NODE@.sh chunks/<chunk>.txt
# A frame whose label.out has ended is skipped, so a resubmitted chunk reruns only the frames
# that have not ended, from the start.
#SBATCH --job-name=labels-@NODE@
#SBATCH -p @PARTITION@
#SBATCH -N 1
#SBATCH -n @NTASKS@
#SBATCH --cpus-per-task=@CPT@
#SBATCH --nodelist=@NODE@
#SBATCH --output=slurm-%x-%j.out
#SBATCH --error=slurm-%x-%j.err
#SBATCH --time=infinite
#SBATCH --mem=0

set -euo pipefail

chunk=${1:?usage: sbatch -J <name> job-@NODE@.sh chunks/<chunk>.txt}
[ -f "$chunk" ] || { echo "no chunk file $chunk"; exit 1; }
top=$PWD

module purge
module load @MODULE@

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export MKL_NUM_THREADS=$SLURM_CPUS_PER_TASK
export STACKSIZE=1G
export LIBXSMM_DEFAULT_QUANTIZATION=1

echo "Job $SLURM_JOB_ID on $(hostname): $SLURM_NTASKS MPI x $OMP_NUM_THREADS threads; $chunk; $(date)"

run() { mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i label.inp -o label.out; }

# The chunk is read on fd 3: mpirun forwards stdin to rank 0 and swallowed the rest of the
# list when the loop read it on stdin (jobs 4704, 4705: one frame each).
while read -r f <&3; do
    [ -n "$f" ] || continue
    cd "$top/$f"
    if grep -qs 'PROGRAM ENDED AT' label.out; then
        echo "$f already ended"
        continue
    fi
    echo "$f start $(date +%s)"
    run || echo "$f FAILED (exit $?)"
    echo "$f end $(date +%s)"
done 3< "$chunk"
cd "$top"

echo "Finished $(date)"
