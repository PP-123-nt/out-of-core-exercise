#!/usr/bin/env bash
# The timed entrypoint. ./run.sh runs on the full data, ./run.sh sample on the sample.
# Each step's time, the total wall time, the container's peak memory and the exit status are printed.
set -uo pipefail
cd "$(dirname "$0")"

case "${1:-full}" in
  full) export DUCKDB_PATH=data/trips.duckdb RAW_DUCKDB_PATH=data/raw.duckdb ;;
  sample) export DUCKDB_PATH=data/sample.duckdb RAW_DUCKDB_PATH=data/sample_raw.duckdb ;;
  *) echo "usage: ./run.sh [sample]" >&2; exit 2 ;;
esac

mkdir -p output
rm -f output/daily_revenue.csv output/quarantine.csv output/run_results.json

run_start=$EPOCHREALTIME

finish() {
  local status=$1 peak=unknown
  if [ -r /sys/fs/cgroup/memory.peak ]; then
    peak=$(( $(cat /sys/fs/cgroup/memory.peak) / 1048576 ))MiB
  elif [ -r /sys/fs/cgroup/memory/memory.max_usage_in_bytes ]; then
    peak=$(( $(cat /sys/fs/cgroup/memory/memory.max_usage_in_bytes) / 1048576 ))MiB
  fi
  echo "==> total wall time: $(awk -v a="$run_start" -v b="$EPOCHREALTIME" 'BEGIN { printf "%.1f", b - a }') s"
  echo "==> peak memory: $peak"
  echo "==> exit status: $status"
  exit "$status"
}

step() {
  local name=$1 t0=$EPOCHREALTIME status
  shift
  echo "==> $name"
  "$@"
  status=$?
  echo "==> $name: $(awk -v a="$t0" -v b="$EPOCHREALTIME" 'BEGIN { printf "%.1f", b - a }') s, exit $status"
  [ "$status" -eq 0 ] || finish "$status"
}

step "dbt build" dbt build --project-dir dbt --profiles-dir dbt
step "analysis" python analysis/run.py
step "export quarantine" python -c "
import duckdb, os
con = duckdb.connect(os.environ['DUCKDB_PATH'], read_only=True)
con.execute(\"attach '\" + os.environ['RAW_DUCKDB_PATH'] + \"' as loaded (read_only)\")
con.execute(\"copy quarantine to 'output/quarantine.csv' (header)\")"
step "copy run_results" cp dbt/target/run_results.json output/run_results.json
finish 0
