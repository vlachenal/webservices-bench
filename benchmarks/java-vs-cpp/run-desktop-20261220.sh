#!/usr/bin/bash
cd "$(dirname "$0")"
export WSBENCH_PROJECTS=/home/winz/projects ANCH_PREFIX=/home/winz/anch NGINX_PREFIX=/home/winz/nginx WSBENCH_NB_CALLS=1,4,8,12,16,24,32,48,64
run() { # name, env...
  n=$1; shift
  env "$@" WSBENCH_OUT=run-20261220-$n WSBENCH_TAG=cmp-20261220-$n python3 bench.py > bench-$n.log 2>&1 || { echo "$n failed"; exit 1; }
  psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261220-$n -f calls.sql > run-20261220-$n/calls.csv
  psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261220-$n -f windows.sql > run-20261220-$n/windows.csv
}
run desktop-full
run desktop-pool80 WSBENCH_DB_POOL=80 WSBENCH_CPP_THREADS=80
echo done
