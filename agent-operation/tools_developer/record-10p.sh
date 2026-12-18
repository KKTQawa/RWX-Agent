#!/bin/sh
# 满席 10p 团战回放：record-10p.sh <model> <tag> <out> [cpus] [picks]
set -eu
R=/data/aqf/codes/rwx-rl/runs/hardupv4-2p-cma-20261208
cd "$R"
model=$1; tag=$2; out=$3; cpus=${4:-0-3}; picks=${5:-rec-picks-10p.json}
mkdir -p "$out"
exec env RWX_REPO="$R" RWX_LIB="$R/lib" RWX_JAVA="$R/jdk/bin/java" \
  PYTHONPATH=/data/aqf/codes/rwx-rl/runs/hardupv4-gen100-mix-123-20261126/code \
  JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  taskset -c "$cpus" /home/aqf/miniconda3/bin/python -B -u \
  /data/aqf/codes/rwx-rl/runs/eval-gen200-maps2-20261208/record_panel.py \
  --model "$model" --pool rec-pool-10p.json --picks "$picks" \
  --costs inputs/unit-costs.json --tag "$tag" --out "$out" --workers 1
