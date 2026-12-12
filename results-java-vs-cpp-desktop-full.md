# Java vs C++ on PostgreSQL: desktop, with AnCH SQL and JSON optimizations

The full Java vs C++ comparison on the desktop (AMD Ryzen 7 7800X3D, 8 cores, 16 threads), rerun from 1 to 64 simultaneous calls after the [AnCH SQL and JSON optimizations](results-cpp-anch-optimizations-desktop.md) ([anch-framework PR #80](https://github.com/vlachenal/anch-framework/pull/80)). It covers the levels of the [desktop campaign](results-java-vs-cpp-desktop.md) (1, 4 and 8 simultaneous calls) and of the [campaign up to 64 simultaneous calls](results-java-vs-cpp-desktop-scale.md), which both ran with AnCH 0.4.0 the same evening.

| | Server | Client |
|---|---|---|
| **Java** | [webservices-bench](https://github.com/vlachenal/webservices-bench) (Spring Boot, manual or MapStruct mapping) | [webservices-bench-client](https://github.com/vlachenal/webservices-bench-client) |
| **C++** | [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) ([AnCH framework](https://github.com/vlachenal/anch-framework) nginx module, native mapping) | [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp) (AnCH REST client, curl) |

Each test suite creates 1001 customers, lists the customers 1001 times and reads each customer's details: 3003 calls. Protocols are REST (JSON), Thrift (compact protocol over HTTP) and Protocol Buffers (over REST). Each of the 81 configurations runs 3 times: 243 test suites, 729 729 calls, no error. Figures are the medians of the 3 runs.

## Summary

- **The C++ stack keeps its lead and its plateau:** both stacks reach a plateau at 16 to 24 simultaneous calls. At the plateau the C++ stack handles 13 800 to 14 800 calls/s in REST, 12 700 to 13 700 in Protocol Buffers and 12 800 to 13 600 in Thrift; the Java stack 6 800 to 7 100 in REST, 7 400 to 7 700 in Protocol Buffers and 8 400 to 9 500 in Thrift.
- **C++ advantage at the plateau:** ×1.9 to ×2.1 in REST, ×1.7 to ×1.8 in Protocol Buffers, ×1.4 to ×1.5 in Thrift. With one call at a time, Java stays slightly ahead in Thrift and Protocol Buffers (×0.92 and ×0.94).
- **The C++ server uses less CPU than before:** 168 to 201 ms per 1000 calls in REST (−9 to −12 % from the campaign up to 64 calls), 193 to 249 in Thrift (−4 to −8 %), 186 to 241 in Protocol Buffers (−4 to −7 %). The Java server uses 205 to 298 ms with its best mapping.
- **Throughput:** unchanged for C++ in REST and Protocol Buffers, and for Java. The C++ stack gains 5 to 10 % in Thrift from 8 simultaneous calls: at the limit of the variation between campaigns (see [Comparison with AnCH 0.4.0](#comparison-with-anch-040)).
- **Memory:** the C++ server stays at 38 to 41 MB, the Java server at 965 to 1 070 MB.

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full/throughput.svg)

Calls per second, C++ / best Java mapping (ratio):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 1 550 / 1 388 (×1.12) | 5 281 / 4 217 (×1.25) | 9 242 / 5 841 (×1.58) | 12 485 / 6 576 (×1.90) | 14 116 / 6 763 (×2.09) | 13 829 / 7 112 (×1.94) | 14 312 / 7 075 (×2.02) | 14 128 / 7 031 (×2.01) | 14 782 / 7 003 (×2.11) |
| Thrift | 1 418 / 1 544 (×0.92) | 5 022 / 4 801 (×1.05) | 9 058 / 7 026 (×1.29) | 11 943 / 7 963 (×1.50) | 12 763 / 8 378 (×1.52) | 13 392 / 9 144 (×1.46) | 13 557 / 9 178 (×1.48) | 13 268 / 9 523 (×1.39) | 13 038 / 8 982 (×1.45) |
| Protocol Buffers | 1 392 / 1 480 (×0.94) | 5 114 / 4 457 (×1.15) | 9 301 / 6 405 (×1.45) | 12 292 / 7 289 (×1.69) | 12 741 / 7 570 (×1.68) | 13 585 / 7 549 (×1.80) | 13 724 / 7 694 (×1.78) | 13 686 / 7 530 (×1.82) | 13 210 / 7 392 (×1.79) |

From 12 simultaneous calls, a C++ test suite lasts 0.20 to 0.25 s (0.32 to 0.46 s in Java). Between the 3 runs, C++ throughput varies by ±1.5 to 8 % around its median, Java throughput by ±0.4 to 5 %: differences under 10 % between two C++ points are not significant.

## Call duration

Mean duration of a call, as seen by the client: the dark part is measured inside the server, the light part is everything else (client, network, HTTP layer, and waiting before the handler runs).

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts-desktop-full/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full/latency-8.svg)

![Mean call duration, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full/latency-64.svg)

With 64 simultaneous calls (Java manual mapping, µs):

| Protocol | Method | C++ mean | C++ p95 | C++ in server | Java mean | Java p95 | Java in server |
|---|---|---:|---:|---:|---:|---:|---:|
| REST | create | 4 062 | 9 018 | 960 | 9 245 | 29 421 | 1 496 |
| REST | list | 5 339 | 7 183 | 670 | 13 106 | 23 875 | 1 101 |
| REST | get | 2 499 | 3 253 | 640 | 5 530 | 7 906 | 797 |
| Thrift | create | 3 756 | 4 170 | 929 | 6 015 | 12 990 | 3 038 |
| Thrift | list | 7 061 | 8 926 | 716 | 10 753 | 26 727 | 2 037 |
| Thrift | get | 2 945 | 3 877 | 743 | 3 513 | 10 694 | 749 |
| Protocol Buffers | create | 3 868 | 5 237 | 961 | 10 554 | 59 831 | 1 463 |
| Protocol Buffers | list | 6 463 | 8 526 | 764 | 10 630 | 15 561 | 1 022 |
| Protocol Buffers | get | 3 515 | 4 663 | 883 | 4 483 | 6 306 | 642 |

The 95th percentile of a C++ call stays under 9.1 ms, when Java reaches 13 to 60 ms for customer creation and list. As in the previous campaigns, most of a call's duration is spent waiting outside the server's measure (nginx thread pool in C++, Tomcat and connection pool in Java).

## CPU

CPU time (user + system) of each process group between the first and the last call, for 1000 calls.

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts-desktop-full/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full/cpu-8.svg)

![CPU time per 1000 calls, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full/cpu-64.svg)

CPU used during the calls from 16 simultaneous calls (100 % = one hardware thread, 1 600 % for the machine):

| Stack | Server | Client | PostgreSQL |
|---|---:|---:|---:|
| C++ | 271 – 332 % | 249 – 355 % | 387 – 542 % |
| Java (both mappings) | 191 – 278 % | 605 – 997 % | 157 – 222 % |

The C++ server uses 2.7 to 3.3 hardware threads at the plateau, with 16 handler threads: its limit is not its CPU. PostgreSQL uses more CPU per call with the C++ server (300 to 380 ms per 1000 calls from 16 simultaneous calls) than with the Java server (220 to 255 ms): a C++ customer creation makes 6 round trips to PostgreSQL, about 4 with pgjdbc.

## Memory

![Peak resident memory](benchmarks/java-vs-cpp/charts-desktop-full/memory.svg)

The C++ client needs 24 to 46 MB, the Java client 372 to 572 MB.

## Comparison with AnCH 0.4.0

Same configurations as the [campaign up to 64 simultaneous calls](results-java-vs-cpp-desktop-scale.md), run 1 hour 15 minutes earlier with AnCH 0.4.0:

| Protocol | C++ server CPU per 1000 calls | C++ throughput at the plateau (16 – 64 calls) | Ratio C++ / best Java at the plateau |
|---|---|---|---|
| REST (JSON) | 186 – 226 → 168 – 201 ms (−9 to −12 %) | 13 437 – 14 625 → 13 829 – 14 782 | ×1.92 – 2.12 → ×1.94 – 2.11 |
| Thrift | 207 – 264 → 193 – 249 ms (−4 to −8 %) | 11 921 – 12 695 → 12 763 – 13 557 | ×1.28 – 1.40 → ×1.39 – 1.52 |
| Protocol Buffers | 200 – 250 → 186 – 241 ms (−4 to −7 %) | 12 651 – 13 712 → 12 741 – 13 724 | ×1.71 – 1.80 → ×1.68 – 1.82 |

- **REST:** the server CPU decrease is the one measured by the [C++ campaign with the optimizations](results-cpp-anch-optimizations-desktop.md), and the throughput does not change.
- **Thrift:** the C++ stack is 5 to 10 % faster from 8 simultaneous calls, with a lower server CPU. The C++ campaign with the optimizations, run in between, did not show this gain (−2 to +2 %): it may come from the variation between campaigns rather than from the code.
- **Java:** −5 to +4 % from the previous campaign, without change of its code.

## Method and limits

- **Machine and versions:** the ones of the [desktop campaign](results-java-vs-cpp-desktop.md#method-and-limits) (AMD Ryzen 7 7800X3D, 61 GB of RAM, PostgreSQL 18.7, OpenJDK 27.0.1, nginx 1.30.9). AnCH framework at its master after [PR #80](https://github.com/vlachenal/anch-framework/pull/80), C++ server and client rebuilt with it, without change of their code; Java server and client unchanged.
- **Servers configuration unchanged:** C++ server with one nginx worker and a thread pool of 16 threads, 25 PostgreSQL connections at most; Java server with Tomcat defaults (200 threads) and a Hikari pool of 25 connections at most.
- **Warm-up, repetitions and monitoring:** as in the [laptop campaign](results-java-vs-cpp.md#method-and-limits): one warm-up suite per protocol and mapper with 4 simultaneous calls, 3 repetitions spread over the campaign, `/proc` sampled every 20 ms.
- **Database:** the profiling test suites run between the campaigns were deleted before this one. Each test suite deletes its customers; only the measures of the campaigns stay in the `testcall` table.

## Reproduce

As the [campaign up to 64 simultaneous calls](results-java-vs-cpp-desktop-scale.md#reproduce):

```sh
WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> \
  WSBENCH_OUT=run-20261212-desktop-full WSBENCH_TAG=cmp-20261212-desktop-full \
  WSBENCH_NB_CALLS=1,4,8,12,16,24,32,48,64 python3 bench.py
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop-full -f calls.sql > run-20261212-desktop-full/calls.csv
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop-full -f windows.sql > run-20261212-desktop-full/windows.csv
WSBENCH_REPORT=desktop-full python3 report_data.py run-20261212-desktop-full cmp-20261212-desktop-full
WSBENCH_REPORT=desktop-full WSBENCH_CHART_NB=1,8,64 python3 make_charts.py
```

Raw data of this campaign are in [run-20261212-desktop-full](benchmarks/java-vs-cpp/run-20261212-desktop-full).
