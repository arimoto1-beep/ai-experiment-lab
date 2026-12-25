#!/bin/sh
# run one phase in n shards, started one second apart:  sh par.sh <phase> <n>
i=1
while [ $i -le $2 ]; do python -E -s -B -X utf8 run.py run $1 $i/$2 > /dev/null & i=$((i+1)); sleep 1; done
wait
