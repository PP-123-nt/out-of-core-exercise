#!/usr/bin/env bash
# Prints the limits in force and proves the memory cap: a child process that allocates
# 1.5 times the limit must be killed.
set -uo pipefail

if [ -r /sys/fs/cgroup/memory.max ]; then  # cgroup v2
  mem=$(cat /sys/fs/cgroup/memory.max)
  swap=$(cat /sys/fs/cgroup/memory.swap.max 2>/dev/null || echo unknown)
  read -r quota period < /sys/fs/cgroup/cpu.max
else  # cgroup v1
  mem=$(cat /sys/fs/cgroup/memory/memory.limit_in_bytes)
  memsw=$(cat /sys/fs/cgroup/memory/memory.memsw.limit_in_bytes 2>/dev/null || echo unknown)
  swap=$([ "$memsw" = unknown ] && echo unknown || echo $(( memsw - mem )))
  quota=$(cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us)
  period=$(cat /sys/fs/cgroup/cpu/cpu.cfs_period_us)
  [ "$quota" = -1 ] && quota=max
fi

if [ "$quota" = max ]; then cpus=unlimited; else cpus=$(awk -v q="$quota" -v p="$period" 'BEGIN { printf "%.2f", q / p }'); fi
echo "CPU limit: $cpus (processors visible: $(nproc))"

# No limit reads as "max" (v2) or a huge number (v1).
if [ "$mem" = max ] || [ "$mem" -ge 1152921504606846976 ]; then
  echo "memory limit: none"
  echo "FAIL: no memory limit in force; run this through docker compose"
  exit 1
fi
echo "memory limit: $(( mem / 1048576 )) MiB"
echo "swap allowed: $([ "$swap" = unknown ] || [ "$swap" = max ] && echo "$swap" || echo "$(( swap / 1048576 )) MiB")"

alloc=$(( mem * 3 / 2 ))
echo "allocating $(( alloc / 1048576 )) MiB in a child process..."
python3 -c 'import sys; data = b"x" * int(sys.argv[1])' "$alloc"
status=$?
if [ "$status" -eq 137 ]; then
  echo "PASS: the over-limit allocation was killed (exit 137, out of memory)"
else
  echo "FAIL: the over-limit allocation was not killed (exit $status)"
  exit 1
fi
