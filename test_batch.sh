#!/usr/bin/env bash
# Checks run_batch.sh: good run exits 0, one bad file exits 1 but the rest still run, empty folder exits 2.
set -euo pipefail
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
./run_batch.sh portfolios "$tmp/out"
mkdir "$tmp/in" "$tmp/empty"; cp portfolios/netted.csv "$tmp/in/good.csv"; echo "junk" > "$tmp/in/bad.csv"
code=0; ./run_batch.sh "$tmp/in" "$tmp/out2" || code=$?
[[ $code == 1 && -s $tmp/out2/good.json && ! -e $tmp/out2/bad.json ]]
code=0; ./run_batch.sh "$tmp/empty" "$tmp/out3" 2>/dev/null || code=$?
[[ $code == 2 ]]
echo "batch tests passed"
