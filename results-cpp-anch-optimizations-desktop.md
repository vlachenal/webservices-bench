# C++ stack: AnCH SQL and JSON optimizations (desktop)

`perf` profiles of the C++ server during the [desktop campaign up to 64 simultaneous calls](results-java-vs-cpp-desktop-scale.md) showed that the customers list dominates its CPU: 76 % in REST, 67 % in Protocol Buffers, 61 % in Thrift. In REST, reading strings from PostgreSQL took 17 % of the server CPU (through the `anch::sql::Value` variant, with UUID decoded then formatted again). Writing JSON came next (13 % in `writeField` alone), with one stream buffer call per token.

[AnCH framework PR #80](https://github.com/vlachenal/anch-framework/pull/80) optimizes both:

- **anch-sql:** the PostgreSQL driver reads texts (`text`, `varchar`, `bpchar`, `name`, `json`) and UUID directly as `std::string`, without intermediate `Value`. UUID are formatted from their 16 bytes.
- **anch-json:** the writer context writes in an 8 KiB buffer instead of calling the stream buffer for each token, and looks for characters to escape 8 bytes at a time.

This campaign reruns the C++ part of the desktop campaign up to 64 simultaneous calls with these optimizations: same machine, same evening, same nginx configuration.

## Summary

- **The C++ server uses 8 to 13 % less CPU in REST** at every number of simultaneous calls (10 to 13 % from 16 calls), 1 to 5 % less in Thrift, and 4 % less in Protocol Buffers with 1 and 4 calls, unchanged beyond. JSON is used only by REST, string reading by all protocols.
- **Throughput does not change:** every difference is within the variation between runs. The C++ server is not limited by its CPU (3 to 3.5 hardware threads used, with 16 handler threads): PostgreSQL and the SQL round trips are the limit.
- **In isolation, the optimized code is about 20 % faster:** reading 1001 customers from PostgreSQL takes 127 to 132 µs of CPU instead of 160 to 168 µs, writing them as JSON 82 to 83 µs instead of 107 to 108 µs.

## Server CPU

![C++ server CPU time per 1000 calls](benchmarks/java-vs-cpp/charts-desktop-scale-anch-opt/server-cpu.svg)

CPU time (user + system) of the nginx processes between the first and the last call, ms per 1000 calls, AnCH 0.4.0 → optimized (difference):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 186 → 170 (−9 %) | 186 → 171 (−8 %) | 211 → 193 (−9 %) | 224 → 203 (−9 %) | 226 → 201 (−11 %) | 226 → 197 (−13 %) | 224 → 200 (−11 %) | 222 → 196 (−12 %) | 223 → 201 (−10 %) |
| Thrift | 207 → 197 (−5 %) | 208 → 205 (−1 %) | 237 → 229 (−3 %) | 260 → 255 (−2 %) | 262 → 254 (−3 %) | 257 → 253 (−2 %) | 264 → 251 (−5 %) | 260 → 248 (−5 %) | 259 → 252 (−3 %) |
| Protocol Buffers | 200 → 193 (−4 %) | 203 → 194 (−4 %) | 230 → 231 (0 %) | 249 → 251 (+1 %) | 250 → 248 (−1 %) | 249 → 244 (−2 %) | 248 → 242 (−2 %) | 245 → 248 (+1 %) | 249 → 244 (−2 %) |

The duration of the customers list measured inside the server goes down in the same proportions in REST: 321 → 298 µs with 1 call (−7 %), 676 → 591 µs with 24 calls (−13 %). From 12 simultaneous calls, this duration includes waiting for a PostgreSQL connection, which is not affected.

In Protocol Buffers, the remaining cost of the list is in the Protocol Buffers messages themselves (building and destroying the response took 27 % of the server CPU in the profile): reading strings faster is not visible beyond 4 calls.

## Throughput

![C++ throughput](benchmarks/java-vs-cpp/charts-desktop-scale-anch-opt/throughput.svg)

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 1 605 → 1 529 | 5 317 → 5 369 | 9 948 → 8 978 | 12 922 → 11 768 | 13 437 → 13 236 | 14 287 → 13 733 | 14 625 → 14 381 | 14 354 → 14 293 | 14 557 → 14 096 |
| Thrift | 1 364 → 1 329 | 4 860 → 4 789 | 8 632 → 8 617 | 11 202 → 10 964 | 11 921 → 11 863 | 12 221 → 12 356 | 12 695 → 12 497 | 12 356 → 12 140 | 12 033 → 12 317 |
| Protocol Buffers | 1 326 → 1 391 | 4 837 → 5 133 | 9 069 → 9 051 | 11 891 → 11 765 | 13 220 → 12 923 | 13 338 → 13 546 | 13 712 → 13 173 | 13 427 → 13 338 | 12 651 → 12 735 |

Calls per second, medians of 3 runs. The ranges of the runs overlap at every point (bars of the chart).

REST seems slower with 8 and 12 simultaneous calls (−10 % and −9 %). Both versions were then run alternately, 2 × 7 suites each, to check this point:

| Simultaneous calls | AnCH 0.4.0 | Optimized |
|---|---|---|
| 8 | 9 103 and 9 392 calls/s, 218 and 217 ms of server CPU per 1000 calls | 9 518 and 9 461 calls/s, 196 and 197 ms |
| 12 | 11 947 and 11 075 calls/s, 232 and 233 ms | 11 760 and 10 864 calls/s, 211 and 210 ms |

Run side by side, both versions have the same throughput. AnCH 0.4.0 is itself 5 to 15 % below its result of the first campaign: the machine and the database drifted between both campaigns, the code did not slow down. The server CPU decrease (−10 %) is the same as in the campaign.

## Client and PostgreSQL

The C++ client was rebuilt with the same AnCH version as the server. Its CPU per 1000 calls is within ±7 % of the first campaign from 16 calls, and varies by −16 to +32 % below 16 calls, without trend: suites last only 0.2 to 0.35 s from 8 calls, i.e. 10 to 17 `/proc` samples.

PostgreSQL uses more CPU per 1000 calls than in the first campaign at most points (−18 to +18 %, for example 212 → 250 ms in REST with 1 call). The server code does not change the SQL queries. Each test suite deletes its customers, but the measures of every test suite stay in the `testcall` table (3003 calls per suite), which was not reset between both campaigns: the profiling runs made between them added about 650 000 calls.

## Micro-benchmark

Same query and mapping as the server's customers list (`queryMapRow` of 1001 customers: UUID and 2 texts, prepared statement, binary results), then `anch::json::serialize` of the 1001 customers (107 897 bytes). CPU time per iteration, median of 7 rounds of 300 (SQL) or 1000 (JSON) iterations, 3 executions:

| | AnCH 0.4.0 | Optimized | Difference |
|---|---:|---:|---:|
| SQL read | 160 – 168 µs | 127 – 132 µs | −20 % |
| JSON write | 107 – 108 µs | 82 – 83 µs | −23 % |

The JSON buffer alone (without the 8-byte scan of characters to escape) brought 107 → 86 µs.

## Method and limits

- **Machine, versions, configuration:** the ones of the [desktop campaign up to 64 simultaneous calls](results-java-vs-cpp-desktop-scale.md#method-and-limits) (AMD Ryzen 7 7800X3D, PostgreSQL 18.7, nginx 1.30.9, one nginx worker, thread pool of 16 threads, 25 PostgreSQL connections at most), run about one hour later. Only the C++ server and client run (`WSBENCH_SERVERS=cpp`).
- **Builds:** AnCH framework at [PR #80](https://github.com/vlachenal/anch-framework/pull/80) (`perf/sql-json-list`, Release), installed in its own prefix; webservices-bench-cpp and webservices-bench-client-cpp built against it, without source change.
- **Short suites:** from 12 simultaneous calls, a C++ suite lasts 0.2 to 0.27 s. Throughput varies by ±5 to 14 % between runs: differences under 10 % between two points are not significant, CPU per 1000 calls is more stable.
- **Compare with care:** the first campaign and this one ran one hour apart. The alternated runs show that a part of the differences comes from the machine and the database, not from the code.

## Reproduce

As the [campaign up to 64 simultaneous calls](results-java-vs-cpp-desktop-scale.md#reproduce), with only the C++ stack, built against the AnCH version to test:

```sh
WSBENCH_SERVERS=cpp WSBENCH_PROJECTS=<folder of the C++ projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> \
  WSBENCH_OUT=run-20261212-desktop-scale-anch-opt WSBENCH_TAG=cmp-20261212-desktop-scale-anch-opt \
  WSBENCH_NB_CALLS=1,4,8,12,16,24,32,48,64 python3 bench.py
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop-scale-anch-opt -f calls.sql > run-20261212-desktop-scale-anch-opt/calls.csv
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop-scale-anch-opt -f windows.sql > run-20261212-desktop-scale-anch-opt/windows.csv
WSBENCH_REPORT=desktop-scale-anch-opt python3 report_data.py run-20261212-desktop-scale-anch-opt cmp-20261212-desktop-scale-anch-opt
python3 compare_charts.py desktop-scale desktop-scale-anch-opt desktop-scale-anch-opt "AnCH 0.4.0" "AnCH with SQL and JSON optimizations"
```

Raw data of this campaign are in [run-20261212-desktop-scale-anch-opt](benchmarks/java-vs-cpp/run-20261212-desktop-scale-anch-opt).
