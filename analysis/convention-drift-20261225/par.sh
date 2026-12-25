#!/bin/sh
# run one phase in n shards:  sh par.sh <phase> <n>
# the first shard starts alone; the others follow, one second apart, once it has an answer (no answer: nothing else is sent)
python -E -s -B -X utf8 run.py run $1 1/$2 > /dev/null & first=$!
until ls ../../results/b368/$1/*-meta.json > /dev/null 2>&1; do
  kill -0 $first 2> /dev/null || { echo "the first shard ended without an answer"; exit 1; }
  sleep 1
done
i=2
while [ $i -le $2 ]; do python -E -s -B -X utf8 run.py run $1 $i/$2 > /dev/null & i=$((i+1)); sleep 1; done
wait
