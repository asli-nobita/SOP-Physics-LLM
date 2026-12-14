#!/usr/bin/env bash
#SBATCH --job-name=sop-study
#SBATCH --partition=gpu-1day
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=24G
#SBATCH --time=16:00:00
#SBATCH --output=eval/results/logs/slurm_%j.out
#
# Full Experiment 1 run (130 problems x algebraic, simulation, two_stage) on the CSIS
# cluster, one Ollama model after another, inside one SLURM GPU job. Submit from the
# project root (the log path above is relative to it):
#
#   mkdir -p eval/results/logs && sbatch eval/cluster/run_study.sh gemma4
#   RESUME=1 sbatch eval/cluster/run_study.sh gemma4      # continue a killed run
#   CALCULATOR=1 sbatch eval/cluster/run_study.sh gemma4  # A+calc, S+calc (METHODS_LOG step 46)
#   CALCULATOR=1 RESUME=1 sbatch eval/cluster/run_study.sh gemma4
#
# Models are NOT downloaded here: most compute nodes have no internet. Ollama and the
# weights live in $SCRATCH_DIR (NFS-shared with every node; the home quota of the shared
# account is nearly full). Install and pull them on the login node first, e.g.
#   OLLAMA_MODELS=$SCRATCH_DIR/ollama_models $SCRATCH_DIR/ollama/bin/ollama pull gemma4
# with a server running (`ollama serve`) under the same OLLAMA_MODELS.
set -euo pipefail

[ $# -ge 1 ] || { echo "usage: sbatch $0 <ollama model tag> [more tags...]"; exit 1; }
MODELS=("$@")

PROJECT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$PROJECT"
LOGS="$PROJECT/eval/results/logs"
mkdir -p "$LOGS"

SCRATCH_DIR="${SCRATCH_DIR:-/scratch/users/$USER/F20230673}"
OLLAMA="$SCRATCH_DIR/ollama/bin/ollama"
export OLLAMA_MODELS="$SCRATCH_DIR/ollama_models"
# per-job port: other jobs, including other users of this shared account, may run Ollama too
PORT=$((20000 + ${SLURM_JOB_ID:-$$} % 10000))
export OLLAMA_HOST="127.0.0.1:$PORT"
URL="http://$OLLAMA_HOST"

echo "host $(hostname)  job ${SLURM_JOB_ID:-none}  gpu ${CUDA_VISIBLE_DEVICES:-?}"
nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader || true
echo "ollama: $("$OLLAMA" --version 2>&1 | tail -1)"

"$OLLAMA" serve > "$LOGS/ollama_serve_${SLURM_JOB_ID:-$$}.log" 2>&1 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT
for _ in $(seq 120); do
    curl -fs "$URL/api/tags" >/dev/null 2>&1 && break
    sleep 1
done
curl -fs "$URL/api/tags" >/dev/null || { echo "ollama serve did not start; see $LOGS"; exit 1; }
echo "ollama serving at $URL (pid $SERVER_PID)"

for MODEL in "${MODELS[@]}"; do
    SLUG="${MODEL//\//_}"; SLUG="${SLUG//:/_}"
    # CALCULATOR=1: the calculator conditions, in their own study-calc_* results file and log
    PREFIX=study; CALC_ARGS=()
    if [ "${CALCULATOR:-0}" = 1 ]; then PREFIX=study-calc; CALC_ARGS=(--calculator); fi
    RESUME_ARGS=()
    if [ "${RESUME:-0}" = 1 ]; then
        LAST="$(ls -t eval/results/"${PREFIX}"_ollama_"${SLUG}"_*.json 2>/dev/null | head -1 || true)"
        [ -n "$LAST" ] && RESUME_ARGS=(--resume "$LAST") && echo "resuming $LAST"
    fi

    echo "=== $MODEL: run (log: $LOGS/${PREFIX}_$SLUG.log) ==="
    # --full-log: keep violations/tokens on disk; the console log of a batch job is easy
    # to lose. --sleep 0: a local server has no rate limit. --num-thread: the CPUs SLURM gave
    # this job; left to itself Ollama starts one thread per core of the whole node (64) on a
    # cgroup of a few CPUs, which made job 12981 run at about 15 tokens/s (METHODS_LOG step 24).
    THREAD_ARGS=()
    [ -n "${SLURM_CPUS_PER_TASK:-}" ] && THREAD_ARGS=(--num-thread "$SLURM_CPUS_PER_TASK")
    # optional subset: PROBLEMS="id1,id2,..." (ids may contain spaces) and EXPERIMENT=1|2
    SUBSET_ARGS=()
    [ -n "${PROBLEMS:-}" ] && SUBSET_ARGS+=(--problems "$PROBLEMS")
    [ -n "${EXPERIMENT:-}" ] && SUBSET_ARGS+=(--experiment "$EXPERIMENT")
    [ -n "${CONDITIONS:-}" ] && SUBSET_ARGS+=(--conditions "$CONDITIONS")
    python3 -u eval/run_pilot.py --set study --backend ollama --model "$MODEL" \
        --ollama-url "$URL" --full-log --sleep 0 --max-tokens 8000 \
        ${THREAD_ARGS[@]+"${THREAD_ARGS[@]}"} ${RESUME_ARGS[@]+"${RESUME_ARGS[@]}"} \
        ${SUBSET_ARGS[@]+"${SUBSET_ARGS[@]}"} ${CALC_ARGS[@]+"${CALC_ARGS[@]}"} \
        2>&1 | tee -a "$LOGS/${PREFIX}_$SLUG.log" || echo "!!! $MODEL run failed, continuing"

    # free the GPU before the next model
    curl -fs "$URL/api/generate" -d "{\"model\":\"$MODEL\",\"keep_alive\":0}" >/dev/null || true
done
echo "all models done"
