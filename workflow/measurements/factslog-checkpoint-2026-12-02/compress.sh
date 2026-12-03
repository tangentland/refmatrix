#!/bin/bash
# Compress one file with each installed compressor; print size, wall, CPU and peak RSS per tool.
# perf-checkpoint (L455), 2026-12-02. Usage: compress.sh <input> <out dir> <label>
# Every output goes to <out dir> (a scratch dir); the input is never modified.
set -u
in="$1"; out="$2"; label="$3"
mkdir -p "$out"
orig=$(stat -f %z "$in")
run() {  # name, output file, command...
  local name="$1" dst="$2"; shift 2
  local t; t=$( { /usr/bin/time -l "$@" < "$in" > "$dst"; } 2>&1 )
  local real user sys rss
  real=$(echo "$t" | awk '/ real /{print $1}'); user=$(echo "$t" | awk '/ real /{print $3}')
  sys=$(echo "$t" | awk '/ real /{print $5}'); rss=$(echo "$t" | awk '/maximum resident set size/{print $1}')
  local sz; sz=$(stat -f %z "$dst")
  printf "%s\t%s\t%d\t%d\t%.2f\t%s\t%.1f\t%.1f\t%d\n" "$label" "$name" "$orig" "$sz" \
    "$(echo "$orig / $sz" | bc -l)" "$real" "$(echo "$user + $sys" | bc -l)" 0 "$((rss / 1048576))"
}
run zstd-3 "$out/$label.zst3" zstd -3 -T1 -q -c
run zstd-9 "$out/$label.zst9" zstd -9 -T1 -q -c
run zstd-19-T0 "$out/$label.zst19" zstd -19 -T0 -q -c
run zstd-19-long-T0 "$out/$label.zst19l" zstd -19 --long=27 -T0 -q -c
run gzip-6 "$out/$label.gz" gzip -6 -c
run xz-6-T0 "$out/$label.xz" xz -6 -T0 -c
run lz4-1 "$out/$label.lz4" lz4 -1 -q -c
