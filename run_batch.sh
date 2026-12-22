#!/usr/bin/env bash
# Run every portfolio in a folder. Retries each once, logs failures, exits 1 if any still fail.
# Usage: ./run_batch.sh [portfolio_dir] [output_dir]
set -uo pipefail

in_dir=${1:-portfolios}
out_dir=${2:-results}
python=${PYTHON:-python}

shopt -s nullglob
files=("$in_dir"/*.csv)
if (( ${#files[@]} == 0 )); then
    echo "no .csv files in $in_dir" >&2
    exit 2
fi
mkdir -p "$out_dir" || exit 2
log="$out_dir/batch.log"
: > "$log"

failed=0
for f in "${files[@]}"; do
    name=$(basename "$f" .csv)
    for attempt in 1 2; do
        if "$python" exposure.py "$f" > "$out_dir/$name.json.tmp" 2>> "$log"; then
            mv "$out_dir/$name.json.tmp" "$out_dir/$name.json"
            echo "OK   $name (attempt $attempt)" | tee -a "$log"
            continue 2
        fi
    done
    rm -f "$out_dir/$name.json.tmp" "$out_dir/$name.json"   # never leave a stale number behind
    echo "FAIL $name" | tee -a "$log"
    failed=$((failed + 1))
done
echo "$(( ${#files[@]} - failed )) ok, $failed failed"
(( failed == 0 ))
