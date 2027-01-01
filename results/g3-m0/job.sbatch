#!/bin/bash
#SBATCH -J g3-m0-eval
#SBATCH -p sequana_gpu_dev
#SBATCH -N 1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH -c 12
#SBATCH -t 00:20:00
#SBATCH --exclude=sdumont8042
#SBATCH -o slurm-%j.out
# Model 0 energies on the 22 G3 points (docs/mlip-validation.md, ID-2 G3). Commit f83f26c72dd2dbe88b67ddd30af2b5af57227388.
RUN=/scratch/acmes/eudes.fileti3/projects/dmim-proton-store/runs/g3-m0-eval
cd "$RUN" || exit 1
echo "job=$SLURM_JOB_ID host=$(hostname) start=$(date -Iseconds)"
source /scratch/acmes/eudes.fileti3/miniconda3/etc/profile.d/conda.sh || exit 1
conda activate /scratch/acmes/eudes.fileti3/projects/shared/envs/mace_env || exit 1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
mace_eval_configs --configs /scratch/acmes/eudes.fileti3/projects/dmim-proton-store/data/g3-delta-scan/g3_points.extxyz --model /scratch/acmes/eudes.fileti3/projects/dmim-proton-store/runs/dmim_m0-r2/MACE_models/dmim_m0.model --output g3_points.dmim_m0.extxyz \
  --device cuda --default_dtype float64 --batch_size 2 --compute_stress
rc=$?
echo "mace_eval_configs rc=$rc end=$(date -Iseconds)"
if [ $rc -eq 0 ] && [ -s g3_points.dmim_m0.extxyz ]; then touch DONE; exit 0; fi
touch FAIL; exit 1
