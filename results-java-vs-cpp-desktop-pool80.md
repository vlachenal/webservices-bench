# Java vs C++ on PostgreSQL: desktop, more SQL connections than simultaneous calls

In the [full desktop campaign](results-java-vs-cpp-desktop-full.md), both servers have at most 25 PostgreSQL connections, and the C++ server 16 handler threads: from 17 (C++) or 26 (both) simultaneous calls, requests wait for a thread or a connection. This campaign gives both servers a pool of **80 connections at most**, and the C++ server **80 handler threads**, more than the 64 simultaneous calls at most: no call waits for a connection, and no C++ call for a thread. It shows what the number of simultaneous calls does to each stack when SQL connections are not the limit.

Everything else is the full desktop campaign, run just before with pools of 25 connections: same machine (AMD Ryzen 7 7800X3D, 8 cores, 16 threads), same builds (AnCH framework after [PR #86](https://github.com/vlachenal/anch-framework/pull/86)), 1 to 64 simultaneous calls, 3 runs of each of the 81 configurations: 243 test suites, 729 729 calls, no error. Figures are the medians of the 3 runs. Both campaigns ran on 2026-12-20; the same pair ran on 2026-12-12 before the AnCH performance work ([Comparison with 2026-12-12](#comparison-with-2026-12-12)).

## Summary

- **Java does not change:** throughput moves by −5 to +2 %, without trend, server CPU and latencies stay the same. The connections pool is not the Java stack's limit: its plateau (6 800 to 7 000 calls/s in REST) comes from its client and server (see [Where the plateau comes from](results-java-vs-cpp-desktop-scale.md#where-the-plateau-comes-from)).
- **The C++ stack is limited by its threads and connections from 24 simultaneous calls:** without waiting, it reaches 19 300 to 20 300 calls/s in REST from 24 calls (+5 to +14 %), 17 100 to 18 100 in Thrift (+1 to +9 %) and 16 600 to 16 800 in Protocol Buffers from 48 calls (+5 to +7 %). Customer creation with 64 calls goes from 3.6 – 3.8 to 2.1 – 2.3 ms on average.
- **But each C++ call costs more:** server CPU per 1000 calls +5 to +18 % in REST, +4 to +28 % in Thrift, +5 to +63 % in Protocol Buffers, and PostgreSQL CPU per call −8 to +18 %. Reading a customer and listing the customers take 1.8 to 2.6 times longer inside the C++ server with 64 calls.
- **Below 16 simultaneous calls, nothing waits in either configuration, yet the C++ stack is slower with 80 threads:** 0 to −6 % in REST, +1 to −7 % in Thrift, −3 to −17 % in Protocol Buffers. 80 threads and the larger pool are not free when they are not needed: the same as on 2026-12-12.
- **C++ advantage at 48 and 64 calls:** ×2.9 in REST (×2.5 to ×2.6 with 25 connections), ×2.2 to ×2.3 in Protocol Buffers (×2.1), ×2.0 in Thrift (×1.8 to ×1.9).

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80-20261220/throughput.svg)

Calls per second, C++ / best Java mapping (ratio):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 2 075 / 1 372 (×1.51) | 6 768 / 4 241 (×1.60) | 11 616 / 6 071 (×1.91) | 15 160 / 6 537 (×2.32) | 17 183 / 6 960 (×2.47) | 19 472 / 6 984 (×2.79) | 19 310 / 7 021 (×2.75) | 19 735 / 6 783 (×2.91) | 20 277 / 6 907 (×2.94) |
| Thrift | 1 823 / 1 551 (×1.18) | 6 076 / 4 804 (×1.26) | 10 520 / 7 236 (×1.45) | 13 396 / 8 007 (×1.67) | 15 153 / 8 700 (×1.74) | 17 088 / 9 236 (×1.85) | 17 619 / 9 271 (×1.90) | 18 113 / 9 105 (×1.99) | 18 099 / 9 122 (×1.98) |
| Protocol Buffers | 1 797 / 1 452 (×1.24) | 5 835 / 4 448 (×1.31) | 9 748 / 6 416 (×1.52) | 12 115 / 7 094 (×1.71) | 13 761 / 7 454 (×1.85) | 15 716 / 7 607 (×2.07) | 16 206 / 7 555 (×2.15) | 16 556 / 7 517 (×2.20) | 16 768 / 7 425 (×2.26) |

Between the 3 runs, throughput varies by ±0.5 to 4.4 % around its median in C++, up to ±5 % in Java.

## C++: 25 connections and 16 threads, or 80 of both

![C++ throughput, 25 or 80 connections](benchmarks/java-vs-cpp/charts-desktop-pool80-cpp-20261220/throughput.svg)

![C++ server CPU, 25 or 80 connections](benchmarks/java-vs-cpp/charts-desktop-pool80-cpp-20261220/server-cpu.svg)

C++ throughput, pool of 25 connections and 16 threads → pool of 80 connections and 80 threads:

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 2 069 → 2 075 (0 %) | 6 811 → 6 768 (−1 %) | 12 054 → 11 616 (−4 %) | 15 710 → 15 160 (−4 %) | 18 232 → 17 183 (−6 %) | 18 451 → 19 472 (+6 %) | 18 415 → 19 310 (+5 %) | 17 981 → 19 735 (+10 %) | 17 760 → 20 277 (+14 %) |
| Thrift | 1 809 → 1 823 (+1 %) | 6 150 → 6 076 (−1 %) | 11 178 → 10 520 (−6 %) | 14 408 → 13 396 (−7 %) | 16 083 → 15 153 (−6 %) | 16 845 → 17 088 (+1 %) | 17 069 → 17 619 (+3 %) | 16 661 → 18 113 (+9 %) | 16 923 → 18 099 (+7 %) |
| Protocol Buffers | 1 859 → 1 797 (−3 %) | 6 218 → 5 835 (−6 %) | 10 959 → 9 748 (−11 %) | 14 538 → 12 115 (−17 %) | 16 081 → 13 761 (−14 %) | 16 203 → 15 716 (−3 %) | 16 204 → 16 206 (0 %) | 15 829 → 16 556 (+5 %) | 15 636 → 16 768 (+7 %) |

C++ server CPU per 1000 calls (ms):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 140 → 147 | 145 → 153 | 163 → 178 | 168 → 194 | 170 → 190 | 166 → 191 | 171 → 199 | 170 → 193 | 168 → 199 |
| Thrift | 160 → 167 | 164 → 183 | 187 → 230 | 200 → 257 | 203 → 256 | 196 → 251 | 197 → 245 | 195 → 245 | 198 → 244 |
| Protocol Buffers | 169 → 177 | 173 → 216 | 200 → 284 | 216 → 350 | 216 → 352 | 214 → 313 | 214 → 294 | 217 → 294 | 211 → 284 |

The calls spend their time differently (µs, 64 simultaneous calls, pool of 25 → 80):

| Protocol | Method | Mean | p95 | In server |
|---|---|---:|---:|---:|
| REST | create | 3 780 → 2 070 | 4 410 → 2 632 | 936 → 1 244 |
| REST | list | 4 649 → 4 777 | 6 182 → 7 374 | 605 → 1 094 |
| REST | get | 1 616 → 1 736 | 2 030 → 2 544 | 401 → 936 |
| Thrift | create | 3 600 → 2 273 | 4 150 → 2 967 | 889 → 1 263 |
| Thrift | list | 5 506 → 5 977 | 6 772 → 8 954 | 708 → 1 507 |
| Thrift | get | 1 649 → 1 748 | 1 978 → 2 702 | 410 → 1 073 |
| Protocol Buffers | create | 3 801 → 2 170 | 6 935 → 3 474 | 954 → 1 347 |
| Protocol Buffers | list | 6 179 → 6 685 | 8 578 → 10 854 | 801 → 1 634 |
| Protocol Buffers | get | 1 616 → 1 725 | 2 037 → 2 533 | 401 → 950 |

Customer creation no longer waits for a thread: it is 37 to 45 % faster as seen by the client. Reading and listing customers, which are cheap inside the server, now run concurrently with up to 63 other requests: they take 1.8 to 2.6 times longer inside the server, and their 95th percentile goes up by 19 to 37 %.

The CPU cost of a call goes up with the number of threads even when they wait for nothing (1 to 16 calls). Possible causes, not measured here: contention in the AnCH connections pool, cache misses as the nginx thread pool spreads requests over 80 threads, and PostgreSQL serving more connections at once. A `perf` profile of the nginx worker with 8 and 64 simultaneous calls would tell.

## Java: 25 or 80 connections

The Java stack's throughput changes by −5 to 0 % in REST, −3 to +2 % in Thrift and −4 to +1 % in Protocol Buffers, at any number of simultaneous calls: within the variation between runs. Its server CPU per call (−5 to +3 %) and its call durations stay the same (with 64 calls, REST customer creation: 9.2 → 9.1 ms on average, 95th percentile 30.2 → 29.6 ms).

Hikari opens the 80 connections when the server starts (its minimum of idle connections is the maximum pool size by default), so the Java server's memory goes from 995 – 1 003 MB to 1 017 – 1 024 MB.

## CPU

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts-desktop-pool80-20261220/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80-20261220/cpu-8.svg)

![CPU time per 1000 calls, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80-20261220/cpu-64.svg)

CPU used during the calls from 16 simultaneous calls (100 % = one hardware thread, 1 600 % for the machine):

| Stack | Server | Client | PostgreSQL |
|---|---:|---:|---:|
| C++ | 332 – 491 % (298 – 350 % with 25 connections) | 234 – 389 % | 288 – 520 % |
| Java (both mappings) | 184 – 254 % | 613 – 994 % | 155 – 218 % |

## Call duration and memory

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts-desktop-pool80-20261220/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80-20261220/latency-8.svg)

![Mean call duration, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-pool80-20261220/latency-64.svg)

![Peak resident memory](benchmarks/java-vs-cpp/charts-desktop-pool80-20261220/memory.svg)

The C++ server needs 60 to 66 MB (40 to 42 MB with 16 threads and 25 connections).

## Comparison with 2026-12-12

The same campaign ran on 2026-12-12, before the AnCH performance work ([anch-framework#84](https://github.com/vlachenal/anch-framework/pull/84) and [#86](https://github.com/vlachenal/anch-framework/pull/86)), the C++ server changes and the vacuum configuration fix (see [Comparison with 2026-12-12](results-java-vs-cpp-desktop-full.md#comparison-with-2026-12-12) of the full campaign). With 80 connections and 80 threads, C++ throughput, 2026-12-12 → 2026-12-20:

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 1 512 → 2 075 (+37 %) | 5 282 → 6 768 (+28 %) | 9 281 → 11 616 (+25 %) | 12 027 → 15 160 (+26 %) | 13 637 → 17 183 (+26 %) | 15 265 → 19 472 (+28 %) | 15 114 → 19 310 (+28 %) | 16 364 → 19 735 (+21 %) | 16 309 → 20 277 (+24 %) |
| Thrift | 1 310 → 1 823 (+39 %) | 4 636 → 6 076 (+31 %) | 8 108 → 10 520 (+30 %) | 10 855 → 13 396 (+23 %) | 11 625 → 15 153 (+30 %) | 12 824 → 17 088 (+33 %) | 13 084 → 17 619 (+35 %) | 13 646 → 18 113 (+33 %) | 13 676 → 18 099 (+32 %) |
| Protocol Buffers | 1 322 → 1 797 (+36 %) | 4 636 → 5 835 (+26 %) | 7 948 → 9 748 (+23 %) | 10 393 → 12 115 (+17 %) | 11 102 → 13 761 (+24 %) | 12 895 → 15 716 (+22 %) | 12 728 → 16 206 (+27 %) | 14 727 → 16 556 (+12 %) | 14 421 → 16 768 (+16 %) |

C++ server CPU per call is 3 to 19 % lower, PostgreSQL CPU per C++ call 30 to 47 % lower. The extra cost of 80 threads stays: with 12 and 16 calls, the C++ server CPU per call in Protocol Buffers is still 62 to 63 % higher than with 16 threads.

## Method and limits

- **Configuration:** `WSBENCH_DB_POOL=80` sets `ds.customer.maximumPoolSize` of the Java server (Hikari) and `max-size` of the C++ server's `anch::sql.wsbench.pool`; `WSBENCH_CPP_THREADS=80` sets the nginx thread pool which executes the C++ handlers. Tomcat keeps its defaults (200 threads). PostgreSQL accepts 100 connections; servers run one after the other.
- **Two settings for C++:** with 16 threads, the C++ server uses 16 connections at most, so a larger pool alone changes nothing. Both are raised together, as a pool larger than the number of simultaneous calls needs as many threads to be used.
- **Active connections** (`pg_stat_activity`) were sampled on 2026-12-12 only (Java: 20 active at most, C++: 38 active out of 64 opened, with 64 calls), not in this campaign.
- **Short suites:** from 12 simultaneous calls, C++ suites last 0.15 to 0.25 s; memory is sampled every 0.2 s, so some C++ client memory peaks (1 to 2 MB) are not significant.
- **Comparison with 25 connections:** the [full desktop campaign](results-java-vs-cpp-desktop-full.md), run just before, same builds and database. Other settings, warm-up, repetitions and monitoring: as in the [laptop campaign](results-java-vs-cpp.md#method-and-limits).

## Reproduce

As the [full desktop campaign](results-java-vs-cpp-desktop-full.md#reproduce), with `WSBENCH_DB_POOL` and `WSBENCH_CPP_THREADS` (`benchmarks/java-vs-cpp/run-desktop-20261220.sh` runs both campaigns):

```sh
WSBENCH_DB_POOL=80 WSBENCH_CPP_THREADS=80 \
  WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> \
  WSBENCH_OUT=run-20261220-desktop-pool80 WSBENCH_TAG=cmp-20261220-desktop-pool80 \
  WSBENCH_NB_CALLS=1,4,8,12,16,24,32,48,64 python3 bench.py
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261220-desktop-pool80 -f calls.sql > run-20261220-desktop-pool80/calls.csv
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261220-desktop-pool80 -f windows.sql > run-20261220-desktop-pool80/windows.csv
WSBENCH_REPORT=desktop-pool80-20261220 python3 report_data.py run-20261220-desktop-pool80 cmp-20261220-desktop-pool80
WSBENCH_REPORT=desktop-pool80-20261220 WSBENCH_CHART_NB=1,8,64 python3 make_charts.py
python3 compare_charts.py desktop-full-20261220 desktop-pool80-20261220 desktop-pool80-cpp-20261220 "Pool 25, 16 threads" "Pool 80, 80 threads"
```

Raw data of this campaign are in [run-20261220-desktop-pool80](benchmarks/java-vs-cpp/run-20261220-desktop-pool80), the ones of 2026-12-12 in [run-20261212-desktop-pool80](benchmarks/java-vs-cpp/run-20261212-desktop-pool80).
