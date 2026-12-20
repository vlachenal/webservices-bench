#!/usr/bin/env python3
"""Comparative benchmark with several AnCH builds for the C++ stack, run alternately (servers, clients, /proc
monitoring and output format of bench.py).

Java runs as in bench.py (start, idle, warm-up, repetitions). Then, for each repetition, every AnCH build runs one
after the other (order reversed at every repetition), each with its own nginx start and warm-up: machine and database
drifts between repetitions affect every build alike. Each build writes its own run folder with its own tag, read by
report_data.py as a separate report.

Usage: WSBENCH_VERSIONS='<name>:<projects folder>:<AnCH prefix>[:<tag>][,...]' NGINX_PREFIX=<nginx prefix>
       WSBENCH_OUT=<run folder> python3 bench_versions.py
- every projects folder holds webservices-bench-cpp (build/) and webservices-bench-client-cpp (build-release/) built
  against its AnCH prefix (the nginx module does not depend on AnCH libraries: one nginx for every build); Java
  projects are taken from WSBENCH_PROJECTS;
- the first build writes WSBENCH_OUT with Java, with tag WSBENCH_TAG (cmp-YYYYMMDD by default), every other build
  writes WSBENCH_OUT-<name> with its tag (<name>-YYYYMMDD by default): a tag must not start with another tag followed
  by '-', calls.sql and windows.sql would mix both;
- WSBENCH_SERVERS=cpp skips Java; other options are those of bench.py (WSBENCH_NB_CALLS, WSBENCH_REPEAT, ...)."""
import json, os, time

import bench

# Configuration (environment variables) +
VERSIONS = []  # (name, projects folder, AnCH libraries, run folder, tag)
for i, spec in enumerate(os.environ['WSBENCH_VERSIONS'].split(',')):
    name, projects, prefix, *tag = spec.split(':')
    out = bench.OUT if i == 0 else f'{bench.OUT}-{name}'
    tag = bench.TAG if i == 0 else (tag[0] if tag else f'{name}-' + time.strftime('%Y%m%d'))
    VERSIONS.append((name, os.path.abspath(projects), os.path.join(os.path.abspath(prefix), 'lib'), out, tag))
JAVA_PROJECTS = bench.HOME
# Configuration -

results = {}  # run folder -> results of its test suites
idles = {}  # run folder -> idle servers


def use(out, projects=JAVA_PROJECTS, lib=bench.ANCH_LIB):
    """Points bench.py at a run folder, projects folder and AnCH libraries"""
    bench.OUT, bench.HOME, bench.ANCH_LIB = out, projects, lib
    os.makedirs(f'{out}/logs', exist_ok=True)
    os.makedirs(f'{out}/samples', exist_ok=True)
    results.setdefault(out, [])
    idles.setdefault(out, {})


def idle(server):
    """Server CPU and memory during 3 s after its start, before any call"""
    mon = bench.Monitor({'server': (server.pids, bench.rss)}, f'{bench.OUT}/samples/{server.name}-idle.csv')
    mon.start()
    time.sleep(3)
    res = mon.stop()['server']
    bench.log(server.name, 'idle:', res)
    idles[bench.OUT][server.name] = res
    with open(f'{bench.OUT}/idle.json', 'w') as f:
        json.dump(idles[bench.OUT], f, indent=1)


def java():
    tag = VERSIONS[0][4]
    use(VERSIONS[0][3])
    mappers = ['manual', 'mapstruct']
    server = bench.JavaServer()
    bench.log('Start java server')
    server.start()
    try:
        idle(server)
        for mapper in mappers:  # warm-up (JIT of every mapper, connections pool), not recorded
            for proto in bench.PROTOCOLS:
                bench.run(server, bench.java_client, proto, 4, mapper, f'{tag}-warmup-java-{mapper}-{proto}', None)
        for rep in range(1, bench.REPEAT + 1):  # repetitions spread in time, mappers order alternated
            for mapper in (mappers if rep % 2 else mappers[::-1]):
                for proto in bench.PROTOCOLS:
                    for nb in bench.NB_CALLS:
                        bench.run(server, bench.java_client, proto, nb, mapper,
                                  f'{tag}-java-{mapper}-{proto}-{nb}-r{rep}', results[bench.OUT])
    finally:
        server.stop()
        time.sleep(2)


def cpp():
    for rep in range(1, bench.REPEAT + 1):
        for name, projects, lib, out, tag in (VERSIONS if rep % 2 else VERSIONS[::-1]):
            use(out, projects, lib)
            server = bench.CppServer()
            bench.log('Start cpp server, AnCH', name, '- repetition', rep)
            server.start()
            try:
                if 'cpp' not in idles[out]:
                    idle(server)
                for proto in bench.PROTOCOLS:  # warm-up (connections pool, prepared statements), not recorded
                    bench.run(server, bench.cpp_client, proto, 4, 'manual', f'{tag}-warmup{rep}-cpp-manual-{proto}', None)
                for proto in bench.PROTOCOLS:
                    for nb in bench.NB_CALLS:
                        bench.run(server, bench.cpp_client, proto, nb, 'manual', f'{tag}-cpp-manual-{proto}-{nb}-r{rep}',
                                  results[out])
            finally:
                server.stop()
                time.sleep(2)


def main():
    for name, projects, lib, out, tag in VERSIONS:
        bench.log('AnCH', name, ':', lib, '->', out, '- test suites comment prefix', tag)
    if 'java' in bench.SERVERS:
        java()
    if 'cpp' in bench.SERVERS:
        cpp()
    bench.log('Done')


if __name__ == '__main__':
    main()
