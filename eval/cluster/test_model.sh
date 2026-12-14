#!/usr/bin/env bash
#SBATCH --job-name=sop-modeltest
#SBATCH --partition=gpu-1day
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=4:00:00
#SBATCH --output=eval/results/logs/slurm_test_%j.out
#
# Smoke test of a new Ollama model before a full run (METHODS_LOG.md step 47). Submit from the
# project root, after pulling the model on the login node (pull_model.sh <tag>):
#
#   sbatch eval/cluster/test_model.sh muse-glimmer:30b-q4_K_M
#
# 1. /api/show: capabilities, required Ollama version.
# 2. Thinking: one condition-A call with think=false and one with think=true. The study's parity
#    rule needs native thinking off (prompts/README.md); this shows whether the model obeys it.
# 3. The pilot's 6 originals in A, S and two_stage, with their lesions (format, truncation).
# 4. The same 6 with --calculator (does the model call the tool? METHODS_LOG.md step 46).
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: sbatch $0 <ollama model tag>"; exit 1; }
MODEL="$1"

PROJECT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$PROJECT"
LOGS="$PROJECT/eval/results/logs"
mkdir -p "$LOGS"
SCRATCH_DIR="${SCRATCH_DIR:-/scratch/users/$USER/F20230673}"
OLLAMA="$SCRATCH_DIR/ollama/bin/ollama"
export OLLAMA_MODELS="$SCRATCH_DIR/ollama_models"
PORT=$((20000 + ${SLURM_JOB_ID:-$$} % 10000))
export OLLAMA_HOST="127.0.0.1:$PORT"
URL="http://$OLLAMA_HOST"

echo "host $(hostname)  job ${SLURM_JOB_ID:-none}  model $MODEL"
nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader || true
echo "ollama: $("$OLLAMA" --version 2>&1 | tail -1)"
"$OLLAMA" serve > "$LOGS/ollama_serve_test_${SLURM_JOB_ID:-$$}.log" 2>&1 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true; wait $SERVER_PID 2>/dev/null || true' EXIT
for _ in $(seq 120); do curl -fs "$URL/api/tags" >/dev/null 2>&1 && break; sleep 1; done
curl -fs "$URL/api/tags" >/dev/null || { echo "ollama serve did not start"; exit 1; }

echo "=== 1-2. capabilities and thinking ==="
python3 - "$URL" "$MODEL" <<'EOF' || echo "!!! probe failed"
import json, sys, time, requests
url, model = sys.argv[1], sys.argv[2]
show = requests.post(f"{url}/api/show", json={"name": model}, timeout=120).json()
print("capabilities:", show.get("capabilities"))
print("requires:", show.get("requires"), "| details:", show.get("details"))
print("model_info keys with 'context':", {k: v for k, v in (show.get("model_info") or {}).items() if "context" in k})
system = open("prompts/system_algebraic.txt", encoding="utf-8").read()
user = ("A ball is dropped from rest from a height of 23.7 m. Find its speed just before it lands. "
        "The unit of the answer is m/s.")
for think in (False, True):
    p = {"model": model, "stream": False, "think": think,
         "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
         "options": {"temperature": 0, "num_ctx": 16384, "num_predict": 8000}}
    t = time.time()
    r = requests.post(f"{url}/api/chat", json=p, timeout=1800)
    if r.status_code != 200:
        print(f"think={think}: HTTP {r.status_code} {r.text[:300]}")
        continue
    b = r.json(); m = b.get("message") or {}
    c = m.get("content") or ""
    print(f"think={think}: {time.time() - t:.0f}s, done_reason {b.get('done_reason')}, "
          f"output tokens {b.get('eval_count')}, thinking chars {len(m.get('thinking') or '')}, "
          f"content chars {len(c)}, starts with ### {c.lstrip().startswith('###')}, "
          f"reasoning tags in content {any(x in c for x in ('<think', '<|channel', 'Reasoning:'))}")
    print("   content head:", c[:400].replace("\n", " | "))
EOF
curl -fs "$URL/api/generate" -d "{\"model\":\"$MODEL\",\"keep_alive\":0}" >/dev/null || true

THREAD_ARGS=()
[ -n "${SLURM_CPUS_PER_TASK:-}" ] && THREAD_ARGS=(--num-thread "$SLURM_CPUS_PER_TASK")
COMMON=(--set pilot --experiment 1 --backend ollama --model "$MODEL" --ollama-url "$URL"
        --full-log --sleep 0 --max-tokens 8000 ${THREAD_ARGS[@]+"${THREAD_ARGS[@]}"})
echo "=== 3. pilot originals: A, S, two_stage, lesions ==="
python3 -u eval/run_pilot.py "${COMMON[@]}" || echo "!!! plain pilot failed"
echo "=== 4. pilot originals with the calculator ==="
python3 -u eval/run_pilot.py "${COMMON[@]}" --calculator || echo "!!! calculator pilot failed"
curl -fs "$URL/api/generate" -d "{\"model\":\"$MODEL\",\"keep_alive\":0}" >/dev/null || true
echo "test done"
