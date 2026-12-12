# Java vs C++ on PostgreSQL: desktop, more SQL connections than simultaneous calls

In the previous campaigns, both servers had at most 25 PostgreSQL connections, and the C++ server 16 handler threads: from 17 (C++) or 26 (both) simultaneous calls, requests waited for a thread or a connection. This campaign gives both servers a pool of **80 connections at most**, and the C++ server **80 handler threads**, more than the 64 simultaneous calls at most: no call waits for a connection, and no C++ call for a thread. It shows what the number of simultaneous calls does to each stack when SQL connections are not the limit.

Everything else is the [full desktop campaign](results-java-vs-cpp-desktop-full.md), run 20 minutes earlier with pools of 25 connections: same machine (AMD Ryzen 7 7800X3D, 8 cores, 16 threads), same builds (AnCH framework after [PR #80](https://github.com/vlachenal/anch-framework/pull/80)), 1 to 64 simultaneous calls, 3 runs of each of the 81 configurations: 243 test suites, 729 729 calls, no error. Figures are the medians of the 3 runs.

## Summary

- **Java does not change:** throughput moves by −7 to +8 %, without trend, server CPU and latencies stay the same. The Java server opens its 80 connections at start, but never more than 20 were seen active at once. The connections pool was not the Java stack's limit: its plateau (6 700 to 7 000 calls/s in REST) comes from its client and server (see [Where the plateau comes from](results-java-vs-cpp-desktop-scale.md#where-the-plateau-comes-from)).
- **The C++ stack was limited by its threads and connections from 24 simultaneous calls:** without waiting, it reaches 15 100 to 16 400 calls/s in REST from 24 calls (+6 to +16 %), and 14 400 to 14 700 in Protocol Buffers from 48 calls (+8 to +9 %). Customer creation with 64 calls goes from 4.1 to 2.3 ms on average.
- **But each C++ call costs more:** server CPU per 1000 calls +3 to +21 % in REST, +5 to +23 % in Thrift, +5 to +59 % in Protocol Buffers, and PostgreSQL CPU per call −11 to +22 %. Reading a customer and listing the customers take 2 to 3.9 times longer inside the C++ server with 64 calls.
- **Below 16 simultaneous calls, nothing waited in either configuration, yet the C++ stack is slower:** −4 to 0 % in REST, −8 to −10 % in Thrift, −5 to −15 % in Protocol Buffers. 80 threads and the larger pool are not free when they are not needed.
- **C++ advantage at 48 and 64 calls:** ×2.4 to ×2.5 in REST (×2.0 to ×2.1 with 25 connections), ×2.0 in Protocol Buffers (×1.8), ×1.5 in Thrift (×1.4 to ×1.5).

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80/throughput.svg)

Calls per second, C++ / best Java mapping (ratio):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 1 512 / 1 345 (×1.12) | 5 282 / 4 167 (×1.27) | 9 281 / 5 837 (×1.59) | 12 027 / 6 722 (×1.79) | 13 637 / 6 868 (×1.99) | 15 265 / 6 982 (×2.19) | 15 114 / 6 756 (×2.24) | 16 364 / 6 780 (×2.41) | 16 309 / 6 663 (×2.45) |
| Thrift | 1 310 / 1 502 (×0.87) | 4 636 / 4 648 (×1.00) | 8 108 / 6 829 (×1.19) | 10 855 / 7 750 (×1.40) | 11 625 / 8 286 (×1.40) | 12 824 / 9 385 (×1.37) | 13 084 / 9 100 (×1.44) | 13 646 / 9 222 (×1.48) | 13 676 / 9 258 (×1.48) |
| Protocol Buffers | 1 322 / 1 431 (×0.92) | 4 636 / 4 333 (×1.07) | 7 948 / 6 269 (×1.27) | 10 393 / 7 200 (×1.44) | 11 102 / 7 376 (×1.51) | 12 895 / 7 539 (×1.71) | 12 728 / 7 345 (×1.73) | 14 727 / 7 485 (×1.97) | 14 421 / 7 319 (×1.97) |

Between the 3 runs, throughput varies by ±2.3 to 8.4 % around its median in C++, ±0.3 to 9.6 % in Java, from 12 simultaneous calls.

## C++: 25 connections and 16 threads, or 80 of both

![C++ throughput, 25 or 80 connections](benchmarks/java-vs-cpp/charts-desktop-pool80-cpp/throughput.svg)

![C++ server CPU, 25 or 80 connections](benchmarks/java-vs-cpp/charts-desktop-pool80-cpp/server-cpu.svg)

C++ throughput, pool of 25 connections and 16 threads → pool of 80 connections and 80 threads:

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 1 550 → 1 512 (−2 %) | 5 281 → 5 282 (0 %) | 9 242 → 9 281 (0 %) | 12 485 → 12 027 (−4 %) | 14 116 → 13 637 (−3 %) | 13 829 → 15 265 (+10 %) | 14 312 → 15 114 (+6 %) | 14 128 → 16 364 (+16 %) | 14 782 → 16 309 (+10 %) |
| Thrift | 1 418 → 1 310 (−8 %) | 5 022 → 4 636 (−8 %) | 9 058 → 8 108 (−10 %) | 11 943 → 10 855 (−9 %) | 12 763 → 11 625 (−9 %) | 13 392 → 12 824 (−4 %) | 13 557 → 13 084 (−3 %) | 13 268 → 13 646 (+3 %) | 13 038 → 13 676 (+5 %) |
| Protocol Buffers | 1 392 → 1 322 (−5 %) | 5 114 → 4 636 (−9 %) | 9 301 → 7 948 (−15 %) | 12 292 → 10 393 (−15 %) | 12 741 → 11 102 (−13 %) | 13 585 → 12 895 (−5 %) | 13 724 → 12 728 (−7 %) | 13 686 → 14 727 (+8 %) | 13 210 → 14 421 (+9 %) |

C++ server CPU per 1000 calls (ms):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 168 → 173 | 170 → 176 | 187 → 203 | 201 → 221 | 201 → 221 | 198 → 225 | 198 → 229 | 195 → 235 | 198 → 236 |
| Thrift | 193 → 203 | 200 → 213 | 221 → 250 | 248 → 299 | 249 → 303 | 246 → 300 | 243 → 298 | 244 → 299 | 246 → 300 |
| Protocol Buffers | 186 → 196 | 192 → 229 | 217 → 304 | 237 → 376 | 241 → 364 | 236 → 331 | 236 → 325 | 236 → 318 | 237 → 306 |

With 64 simultaneous calls, the C++ server opened up to 64 connections, 38 of them seen active at once (`pg_stat_activity` sampled every 0.5 s). The calls spend their time differently (µs, 64 simultaneous calls, pool of 25 → 80):

| Protocol | Method | Mean | p95 | In server |
|---|---|---:|---:|---:|
| REST | create | 4 062 → 2 265 | 9 018 → 2 762 | 960 → 1 389 |
| REST | list | 5 339 → 5 573 | 7 183 → 9 011 | 670 → 1 361 |
| REST | get | 2 499 → 3 248 | 3 253 → 5 635 | 640 → 2 500 |
| Thrift | create | 3 756 → 2 263 | 4 170 → 2 936 | 929 → 1 364 |
| Thrift | list | 7 061 → 7 310 | 8 926 → 11 315 | 716 → 1 898 |
| Thrift | get | 2 945 → 3 490 | 3 877 → 6 083 | 743 → 2 581 |
| Protocol Buffers | create | 3 868 → 2 270 | 5 237 → 2 982 | 961 → 1 354 |
| Protocol Buffers | list | 6 463 → 6 864 | 8 526 → 11 285 | 764 → 1 939 |
| Protocol Buffers | get | 3 515 → 3 194 | 4 663 → 5 366 | 883 → 2 443 |

Customer creation no longer waits for a thread: it is 40 to 44 % faster as seen by the client. Reading and listing customers, which were cheap inside the server, now run concurrently with up to 63 other requests: they take 2 to 3.9 times longer inside the server, and their 95th percentile goes up by 15 to 73 %.

The CPU cost of a call goes up with the number of threads even when they wait for nothing (1 to 16 calls). Possible causes, not measured here: contention in the AnCH connections pool, cache misses as the nginx thread pool spreads requests over 80 threads, and PostgreSQL serving more connections at once. A `perf` profile of the nginx worker with 8 and 64 simultaneous calls would tell.

## Java: 25 or 80 connections

The Java stack's throughput changes by −6 to +3 % in REST, −7 to +8 % in Thrift and −5 to +2 % in Protocol Buffers, at any number of simultaneous calls: within the variation between runs. Its server CPU per call and its call durations stay the same (with 64 calls, REST customer creation: 9.2 → 9.4 ms on average, 95th percentile 29.4 → 27.4 ms).

Hikari opens the 80 connections when the server starts (its minimum of idle connections is the maximum pool size by default), so the Java server's memory goes from 965 – 1 070 MB to 1 028 – 1 096 MB. At most 20 of them were seen active at once: with 25 connections, the Java server was already not waiting for its pool.

## CPU

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts-desktop-pool80/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80/cpu-8.svg)

![CPU time per 1000 calls, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80/cpu-64.svg)

CPU used during the calls from 16 simultaneous calls (100 % = one hardware thread, 1 600 % for the machine):

| Stack | Server | Client | PostgreSQL |
|---|---:|---:|---:|
| C++ | 302 – 467 % (271 – 332 % with 25 connections) | 224 – 372 % | 393 – 599 % |
| Java (both mappings) | 189 – 272 % | 598 – 982 % | 158 – 232 % |

## Call duration and memory

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts-desktop-pool80/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80/latency-8.svg)

![Mean call duration, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80/latency-64.svg)

![Peak resident memory](benchmarks/java-vs-cpp/charts-desktop-pool80/memory.svg)

The C++ server needs 53 to 65 MB (38 to 41 MB with 16 threads and 25 connections).

## Method and limits

- **Configuration:** `WSBENCH_DB_POOL=80` sets `ds.customer.maximumPoolSize` of the Java server (Hikari) and `max-size` of the C++ server's `anch::sql.wsbench.pool`; `WSBENCH_CPP_THREADS=80` sets the nginx thread pool which executes the C++ handlers. Tomcat keeps its defaults (200 threads). PostgreSQL accepts 100 connections; servers run one after the other.
- **Two settings for C++:** with 16 threads, the C++ server uses 16 connections at most, so a larger pool alone changes nothing. Both are raised together, as a pool larger than the number of simultaneous calls needs as many threads to be used.
- **Active connections** are samples of `pg_stat_activity` every 0.5 s: maxima seen, not exact maxima. Suites from 12 simultaneous calls last 0.2 to 0.46 s.
- **Comparison with 25 connections:** the [full desktop campaign](results-java-vs-cpp-desktop-full.md), 20 minutes earlier, same builds and database. Other settings, warm-up, repetitions and monitoring: as in the [laptop campaign](results-java-vs-cpp.md#method-and-limits).

## Reproduce

As the [full desktop campaign](results-java-vs-cpp-desktop-full.md#reproduce), with `WSBENCH_DB_POOL` and `WSBENCH_CPP_THREADS`:

```sh
WSBENCH_DB_POOL=80 WSBENCH_CPP_THREADS=80 \
  WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> \
  WSBENCH_OUT=run-20261212-desktop-pool80 WSBENCH_TAG=cmp-20261212-desktop-pool80 \
  WSBENCH_NB_CALLS=1,4,8,12,16,24,32,48,64 python3 bench.py
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop-pool80 -f calls.sql > run-20261212-desktop-pool80/calls.csv
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop-pool80 -f windows.sql > run-20261212-desktop-pool80/windows.csv
WSBENCH_REPORT=desktop-pool80 python3 report_data.py run-20261212-desktop-pool80 cmp-20261212-desktop-pool80
WSBENCH_REPORT=desktop-pool80 WSBENCH_CHART_NB=1,8,64 python3 make_charts.py
python3 compare_charts.py desktop-full desktop-pool80 desktop-pool80-cpp "Pool 25, 16 threads" "Pool 80, 80 threads"
```

Raw data of this campaign are in [run-20261212-desktop-pool80](benchmarks/java-vs-cpp/run-20261212-desktop-pool80).
