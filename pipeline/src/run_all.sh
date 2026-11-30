#!/usr/bin/env bash
# Run the model for every state, three at a time, biggest first so the long ones start early.
# Logs go to outputs/logs/<code>.log; a state that fails leaves FAILED.txt in its output folder.
set -u
cd "$(dirname "$0")/.."
mkdir -p outputs/logs
ORDER=${*:-"UP MH BR WB MP TN RJ KA GJ AP OD TS KL JH AS PB CG HR DL JK UK HP TR ML MN NL GA AR PY MZ CH SK DN AN LA LD"}
printf '%s\n' $ORDER | xargs -P 3 -I{} sh -c 'python3 -u src/run_state.py {} > outputs/logs/{}.log 2>&1; echo "finished {}"'
