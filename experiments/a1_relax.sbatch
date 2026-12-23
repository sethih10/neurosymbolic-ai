#!/bin/bash
#SBATCH --account=project_2001912
#SBATCH --partition=gputest
#SBATCH --gres=gpu:gh200:4
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=200G
#SBATCH --time=00:15:00
#SBATCH --job-name=a1_relax
#SBATCH --output=results/a1/logs/a1_relax_%j.out
# A1 relaxations: PER_GPU processes on each allocated GPU, each stops starting new tasks after BUDGET seconds.
# Usage: sbatch experiments/a1_relax.sbatch <tasks.jsonl> <out_dir> [per_gpu] [budget_s] [job_index] [n_jobs]
cd /scratch/project_2001912/sethih1/extra-projects/nii-graph/neurosymboli-ai
source env.sh
export OMP_NUM_THREADS=2
TASKS=${1:-results/a1/tasks.jsonl}; OUT=${2:-results/a1/relax}; PER_GPU=${3:-4}; BUDGET=${4:-720}
JOB_INDEX=${5:-0}; N_JOBS=${6:-1}   # concurrent jobs take disjoint task shards
# use the GPUs Slurm allocated (its CUDA_VISIBLE_DEVICES), never hard-coded physical ids
if [ -n "$CUDA_VISIBLE_DEVICES" ]; then IFS=',' read -ra DEVS <<< "$CUDA_VISIBLE_DEVICES"; else IFS=',' read -ra DEVS <<< "$(seq -s, 0 $(( $(nvidia-smi -L | wc -l) - 1 )))"; fi
NG=${#DEVS[@]}
WORLD=$((N_JOBS * NG * PER_GPU))
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
echo "GPUs: $NG (${DEVS[*]}), processes: $WORLD"
for g in $(seq 0 $((NG - 1))); do
  for k in $(seq 0 $((PER_GPU - 1))); do
    r=$((JOB_INDEX * NG * PER_GPU + g * PER_GPU + k))
    CUDA_VISIBLE_DEVICES=${DEVS[$g]} python -I experiments/a1_relax.py --tasks "$TASKS" --out "$OUT" --rank $r --world $WORLD --budget $BUDGET &
  done
done
wait
python -I - "$TASKS" "$OUT" <<'EOF'
import json, glob, sys
tasks = sum(1 for _ in open(sys.argv[1]))
done = {json.loads(l)["uid"] for f in glob.glob(sys.argv[2] + "/*.jsonl") for l in open(f)}
print(f"PROGRESS {len(done)}/{tasks} relaxed")
EOF
