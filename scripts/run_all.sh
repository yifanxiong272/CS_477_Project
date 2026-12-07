#!/bin/sh
# Rerun all experiments into results/ and print the summary tables and numbers.
set -e
cd "$(dirname "$0")/.."
python -m meq.pipeline bench/basic -o results/basic.json
python -m meq.pipeline bench/extended -o results/extended.json
python -m meq.seqbase results/basic.json results/extended.json -o results/sequential.json
python -m meq.stress results/basic.json results/extended.json -o results/stress.json
python -m meq.ablate results/basic.json results/extended.json -o results/ablation.json
python -m meq.tables results
