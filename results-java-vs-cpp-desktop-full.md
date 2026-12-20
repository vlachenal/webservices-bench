# Java vs C++ on PostgreSQL: desktop, with AnCH performance work

The full Java vs C++ comparison on the desktop (AMD Ryzen 7 7800X3D, 8 cores, 16 threads), from 1 to 64 simultaneous calls, rerun on 2026-12-20 after the AnCH performance work ([anch-framework#84](https://github.com/vlachenal/anch-framework/pull/84) and [#86](https://github.com/vlachenal/anch-framework/pull/86)) and the C++ server changes since 2026-12-12 ([webservices-bench-cpp#5](https://github.com/vlachenal/webservices-bench-cpp/pull/5) to [#7](https://github.com/vlachenal/webservices-bench-cpp/pull/7), with the [vacuum configuration fix](results-java-vs-cpp.md#c-server-configuration-fix)). The same campaign of 2026-12-12, with AnCH after [PR #80](https://github.com/vlachenal/anch-framework/pull/80), serves as the reference ([Comparison with 2026-12-12](#comparison-with-2026-12-12)).

| | Server | Client |
|---|---|---|
| **Java** | [webservices-bench](https://github.com/vlachenal/webservices-bench) (Spring Boot, manual or MapStruct mapping) | [webservices-bench-client](https://github.com/vlachenal/webservices-bench-client) |
| **C++** | [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) ([AnCH framework](https://github.com/vlachenal/anch-framework) nginx module, native mapping) | [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp) (AnCH REST client, curl) |

Each test suite creates 1001 customers, lists the customers 1001 times and reads each customer's details: 3003 calls. Protocols are REST (JSON), Thrift (compact protocol over HTTP) and Protocol Buffers (over REST). Each of the 81 configurations runs 3 times: 243 test suites, 729 729 calls, no error. Figures are the medians of the 3 runs.

## Summary

- **The C++ stack is now ahead at every level:** with one call at a time it is ×1.47 faster in REST, ×1.14 in Thrift and ×1.23 in Protocol Buffers (Java was ahead in Thrift and Protocol Buffers on 2026-12-12). Both stacks reach their plateau at 16 to 24 simultaneous calls.
- **At the plateau (16 to 64 calls):** the C++ stack handles 17 800 to 18 500 calls/s in REST, 16 100 to 17 100 in Thrift and 15 600 to 16 200 in Protocol Buffers; the Java stack 6 900 to 7 100 in REST, 8 600 to 9 600 in Thrift and 7 400 to 7 800 in Protocol Buffers. C++ advantage: ×2.5 to ×2.6 in REST, ×1.8 to ×1.9 in Thrift, ×2.1 to ×2.2 in Protocol Buffers.
- **C++ gains since 2026-12-12:** throughput +20 to +33 % in REST, +21 to +30 % in Thrift, +16 to +34 % in Protocol Buffers; C++ server CPU per call −13 to −17 % in REST, −15 to −20 % in Thrift, −8 to −11 % in Protocol Buffers; PostgreSQL CPU per C++ call −24 to −43 %. The Java stack moves by −3 to +8 %, without change of its code.
- **Server CPU:** the C++ server uses 140 to 171 ms per 1000 calls in REST, 160 to 203 in Thrift, 169 to 217 in Protocol Buffers; the Java server 206 to 287 ms with its best mapping.
- **Memory:** the C++ server stays at 40 to 42 MB, the Java server at 995 to 1 003 MB.

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full-20261220/throughput.svg)

Calls per second, C++ / best Java mapping (ratio):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 2 069 / 1 404 (×1.47) | 6 811 / 4 238 (×1.61) | 12 054 / 6 309 (×1.91) | 15 710 / 6 847 (×2.29) | 18 232 / 6 965 (×2.62) | 18 451 / 7 005 (×2.63) | 18 415 / 7 072 (×2.60) | 17 981 / 6 897 (×2.61) | 17 760 / 7 012 (×2.53) |
| Thrift | 1 809 / 1 590 (×1.14) | 6 150 / 4 851 (×1.27) | 11 178 / 7 177 (×1.56) | 14 408 / 8 213 (×1.75) | 16 083 / 8 564 (×1.88) | 16 845 / 9 258 (×1.82) | 17 069 / 9 581 (×1.78) | 16 661 / 9 393 (×1.77) | 16 923 / 9 025 (×1.88) |
| Protocol Buffers | 1 859 / 1 516 (×1.23) | 6 218 / 4 588 (×1.36) | 10 959 / 6 506 (×1.68) | 14 538 / 7 323 (×1.99) | 16 081 / 7 375 (×2.18) | 16 203 / 7 753 (×2.09) | 16 204 / 7 666 (×2.11) | 15 829 / 7 707 (×2.05) | 15 636 / 7 522 (×2.08) |

From 12 simultaneous calls, a C++ test suite lasts 0.16 to 0.21 s (0.31 to 0.44 s in Java). Between the 3 runs, throughput varies by ±0.4 to 5.3 % around its median in C++, ±0.3 to 5.2 % in Java.

## Call duration

Mean duration of a call, as seen by the client: the dark part is measured inside the server, the light part is everything else (client, network, HTTP layer, and waiting before the handler runs).

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts-desktop-full-20261220/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full-20261220/latency-8.svg)

![Mean call duration, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full-20261220/latency-64.svg)

With 64 simultaneous calls (Java manual mapping, µs):

| Protocol | Method | C++ mean | C++ p95 | C++ in server | Java mean | Java p95 | Java in server |
|---|---|---:|---:|---:|---:|---:|---:|
| REST | create | 3 780 | 4 410 | 936 | 9 207 | 30 192 | 1 425 |
| REST | list | 4 649 | 6 182 | 605 | 12 543 | 20 665 | 1 035 |
| REST | get | 1 616 | 2 030 | 401 | 4 640 | 6 414 | 609 |
| Thrift | create | 3 600 | 4 150 | 889 | 6 313 | 14 605 | 2 921 |
| Thrift | list | 5 506 | 6 772 | 708 | 10 357 | 22 745 | 1 554 |
| Thrift | get | 1 649 | 1 978 | 410 | 3 163 | 9 251 | 820 |
| Protocol Buffers | create | 3 801 | 6 935 | 954 | 10 464 | 60 685 | 1 386 |
| Protocol Buffers | list | 6 179 | 8 578 | 801 | 9 794 | 15 121 | 900 |
| Protocol Buffers | get | 1 616 | 2 037 | 401 | 4 360 | 6 032 | 594 |

The 95th percentile of a C++ call stays under 8.6 ms, when Java reaches 15 to 61 ms (14.6 ms for Thrift creation) for customer creation and list. Reading a customer takes 1.6 ms in C++ (2.5 to 3.5 ms on 2026-12-12), 400 µs of them inside the server (640 to 880 µs). Most of a call's duration is still spent waiting outside the server's measure (nginx thread pool in C++, Tomcat and connection pool in Java).

## CPU

CPU time (user + system) of each process group between the first and the last call, for 1000 calls.

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts-desktop-full-20261220/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full-20261220/cpu-8.svg)

![CPU time per 1000 calls, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-full-20261220/cpu-64.svg)

CPU used during the calls from 16 simultaneous calls (100 % = one hardware thread, 1 600 % for the machine):

| Stack | Server | Client | PostgreSQL |
|---|---:|---:|---:|
| C++ | 298 – 350 % | 247 – 391 % | 325 – 402 % |
| Java (both mappings) | 187 – 266 % | 616 – 1 009 % | 156 – 219 % |

The C++ server uses 3 to 3.5 hardware threads at the plateau, with 16 handler threads: its limit is not its CPU. PostgreSQL now uses as much CPU per call with the C++ server (203 to 231 ms per 1000 calls from 16 simultaneous calls) as with the Java server (213 to 245 ms); it used 300 to 380 ms with the C++ server on 2026-12-12.

## Memory

![Peak resident memory](benchmarks/java-vs-cpp/charts-desktop-full-20261220/memory.svg)

The C++ client needs up to 48 MB, the Java client 344 to 564 MB. Memory is sampled every 0.2 s: some C++ suites now last less than that, and their client peak (1 to 2 MB) is not significant.

## Comparison with 2026-12-12

![C++ throughput, 2026-12-12 and 2026-12-20](benchmarks/java-vs-cpp/charts-desktop-full-anch-perf/throughput.svg)

![C++ server CPU, 2026-12-12 and 2026-12-20](benchmarks/java-vs-cpp/charts-desktop-full-anch-perf/server-cpu.svg)

C++ throughput, 2026-12-12 → 2026-12-20:

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 1 550 → 2 069 (+33 %) | 5 281 → 6 811 (+29 %) | 9 242 → 12 054 (+30 %) | 12 485 → 15 710 (+26 %) | 14 116 → 18 232 (+29 %) | 13 829 → 18 451 (+33 %) | 14 312 → 18 415 (+29 %) | 14 128 → 17 981 (+27 %) | 14 782 → 17 760 (+20 %) |
| Thrift | 1 418 → 1 809 (+28 %) | 5 022 → 6 150 (+22 %) | 9 058 → 11 178 (+23 %) | 11 943 → 14 408 (+21 %) | 12 763 → 16 083 (+26 %) | 13 392 → 16 845 (+26 %) | 13 557 → 17 069 (+26 %) | 13 268 → 16 661 (+26 %) | 13 038 → 16 923 (+30 %) |
| Protocol Buffers | 1 392 → 1 859 (+34 %) | 5 114 → 6 218 (+22 %) | 9 301 → 10 959 (+18 %) | 12 292 → 14 538 (+18 %) | 12 741 → 16 081 (+26 %) | 13 585 → 16 203 (+19 %) | 13 724 → 16 204 (+18 %) | 13 686 → 15 829 (+16 %) | 13 210 → 15 636 (+18 %) |

C++ server CPU per 1000 calls (ms):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 168 → 140 | 170 → 145 | 187 → 163 | 201 → 168 | 201 → 170 | 198 → 166 | 198 → 171 | 195 → 170 | 198 → 168 |
| Thrift | 193 → 160 | 200 → 164 | 221 → 187 | 248 → 200 | 249 → 203 | 246 → 196 | 243 → 197 | 244 → 195 | 246 → 198 |
| Protocol Buffers | 186 → 169 | 192 → 173 | 217 → 200 | 237 → 216 | 241 → 216 | 236 → 214 | 236 → 214 | 236 → 217 | 237 → 211 |

PostgreSQL CPU per 1000 C++ calls (ms):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 252 → 146 | 258 → 164 | 279 → 176 | 333 → 212 | 356 → 209 | 358 → 209 | 379 → 219 | 380 → 217 | 301 → 211 |
| Thrift | 232 → 159 | 232 → 167 | 245 → 185 | 275 → 205 | 300 → 212 | 310 → 206 | 320 → 209 | 315 → 207 | 309 → 207 |
| Protocol Buffers | 240 → 148 | 257 → 163 | 271 → 180 | 301 → 196 | 334 → 221 | 356 → 203 | 358 → 206 | 353 → 231 | 350 → 208 |

- **Three changes are mixed:** the AnCH performance work (anch-framework#84 and #86), the C++ server changes (webservices-bench-cpp#5 to #7) and the C++ vacuum configuration fix. The [laptop campaign](results-java-vs-cpp.md#anch-performance-work) separates anch-framework#84 from the rest; the share of each change is not measured on the desktop.
- **PostgreSQL:** the [laptop campaign](results-java-vs-cpp.md#anch-performance-work) explains a part of the PostgreSQL CPU decrease: 4 round trips per customer creation instead of 6, and a LIFO connections pool. The C++ vacuum fix also changes the tables PostgreSQL works on (see [C++ server configuration fix](results-java-vs-cpp.md#c-server-configuration-fix)); the share of each is not measured here.
- **Java:** −3 to +8 % from 2026-12-12, without change of its code: the variation between campaigns.

## Method and limits

- **Machine and versions:** the ones of the [desktop campaign](results-java-vs-cpp-desktop.md#method-and-limits) (AMD Ryzen 7 7800X3D, 61 GB of RAM, PostgreSQL 18.7, OpenJDK 27.0.1, nginx 1.30.9). AnCH framework at 8e95bc3d (after [PR #86](https://github.com/vlachenal/anch-framework/pull/86)), webservices-bench-cpp at db3057d, webservices-bench-client-cpp at 5e683fe; Java server and client unchanged.
- **Servers configuration unchanged:** C++ server with one nginx worker and a thread pool of 16 threads, 25 PostgreSQL connections at most; Java server with Tomcat defaults (200 threads) and a Hikari pool of 25 connections at most.
- **Warm-up, repetitions and monitoring:** as in the [laptop campaign](results-java-vs-cpp.md#method-and-limits): one warm-up suite per protocol and mapper with 4 simultaneous calls, 3 repetitions spread over the campaign, `/proc` sampled every 20 ms (memory every 0.2 s).
- **Database:** each test suite deletes its customers; only the measures of the campaigns stay in the `testcall` table.

## Reproduce

As the [campaign up to 64 simultaneous calls](results-java-vs-cpp-desktop-scale.md#reproduce) (`benchmarks/java-vs-cpp/run-desktop-20261220.sh` runs this campaign and the [pool of 80 connections](results-java-vs-cpp-desktop-pool80.md) one):

```sh
WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> \
  WSBENCH_OUT=run-20261220-desktop-full WSBENCH_TAG=cmp-20261220-desktop-full \
  WSBENCH_NB_CALLS=1,4,8,12,16,24,32,48,64 python3 bench.py
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261220-desktop-full -f calls.sql > run-20261220-desktop-full/calls.csv
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261220-desktop-full -f windows.sql > run-20261220-desktop-full/windows.csv
WSBENCH_REPORT=desktop-full-20261220 python3 report_data.py run-20261220-desktop-full cmp-20261220-desktop-full
WSBENCH_REPORT=desktop-full-20261220 WSBENCH_CHART_NB=1,8,64 python3 make_charts.py
python3 compare_charts.py desktop-full desktop-full-20261220 desktop-full-anch-perf "Before (12/12)" "After (20/12)"
```

Raw data of this campaign are in [run-20261220-desktop-full](benchmarks/java-vs-cpp/run-20261220-desktop-full), the ones of 2026-12-12 in [run-20261212-desktop-full](benchmarks/java-vs-cpp/run-20261212-desktop-full).
