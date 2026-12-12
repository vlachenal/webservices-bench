# Java vs C++ on PostgreSQL: desktop

This campaign runs the [Java vs C++ comparison](results-java-vs-cpp.md) again, with the same protocol and the same code, on a desktop machine (AMD Ryzen 7 7800X3D, 8 cores) instead of a laptop (AMD Ryzen 5 5600H, 6 cores). Both results are kept: the laptop report remains the reference for the analysis of the C++ stack, this one shows how the comparison moves with a faster machine. The same desktop up to 64 simultaneous calls is in [results-java-vs-cpp-desktop-scale.md](results-java-vs-cpp-desktop-scale.md).

| | Server | Client |
|---|---|---|
| **Java** | [webservices-bench](https://github.com/vlachenal/webservices-bench) (Spring Boot, manual or MapStruct mapping) | [webservices-bench-client](https://github.com/vlachenal/webservices-bench-client) |
| **C++** | [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) ([AnCH framework](https://github.com/vlachenal/anch-framework) nginx module, native mapping) | [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp) (AnCH REST client, curl) |

Each test suite creates 1001 customers, lists the customers 1001 times and reads each customer's details: 3003 calls. Protocols are REST (JSON), Thrift (compact protocol over HTTP) and Protocol Buffers (over REST), with 1, 4 and 8 simultaneous calls. Each of the 27 configurations runs 3 times: 81 test suites, 243 243 calls, no error. Figures are the medians of the 3 runs.

## Summary

- **Throughput:** with 4 or 8 simultaneous calls, the C++ stack handles 1.10 to 1.66 times more calls per second than the best Java mapping (×1.66 in REST at 8 calls: 10 384 calls/s against 6 258). With one call at a time, both stacks are close: C++ is ahead in REST (1 566 against 1 399 calls/s), even in Protocol Buffers (1 513 against 1 509), slightly slower in Thrift (1 496 against 1 586).
- **Laptop vs desktop:** every configuration is faster on the desktop: 16 to 48 % for the C++ stack, 18 to 60 % for the Java one. In REST and Protocol Buffers, Java gains more and the C++ advantage shrinks, mostly with 4 simultaneous calls (×1.52 → ×1.32 in REST, ×1.33 → ×1.14 in Protocol Buffers) and in REST at 8 calls (×1.84 → ×1.66). Thrift ratios do not move (within 0.04).
- **Memory:** the C++ server stays under 39 MB (17 MB idle) when the Java server uses 899 to 905 MB (487 MB idle, default JVM heap, which grows with the machine's memory). The C++ client needs 23 to 29 MB, the Java client 372 to 436 MB.
- **CPU:** the C++ server uses 183 to 232 ms of CPU per 1000 calls, the Java server 204 to 286 ms. Most of the difference comes from the client: 137 to 200 ms per 1000 calls in C++ against 437 to 1 278 ms in Java, without counting the JVM start (a whole Java client execution uses 5.3 to 7.9 s of CPU, against 0.4 to 0.6 s in C++).
- **Concurrency:** the C++ server's CPU per call grows by 14 % from 1 to 8 simultaneous calls, against 45 to 65 % on the laptop. It supports the laptop analysis: the growth came from the server, the client and PostgreSQL sharing 6 cores, not from locking.
- **Java mappers:** manual and MapStruct mappings give the same results (within the variation between runs).

## Laptop vs desktop

Calls per second, C++ / best Java mapping (ratio):

| Protocol | Machine | 1 simultaneous call | 4 simultaneous calls | 8 simultaneous calls |
|---|---|---:|---:|---:|
| REST (JSON) | laptop | 1 302 / 1 102 (×1.18) | 4 843 / 3 192 (×1.52) | 7 206 / 3 919 (×1.84) |
| | desktop | 1 566 / 1 399 (×1.12) | 5 613 / 4 264 (×1.32) | 10 384 / 6 258 (×1.66) |
| Thrift | laptop | 1 246 / 1 320 (×0.94) | 4 304 / 3 920 (×1.10) | 6 722 / 4 811 (×1.40) |
| | desktop | 1 496 / 1 586 (×0.94) | 5 338 / 4 840 (×1.10) | 9 498 / 6 977 (×1.36) |
| Protocol Buffers | laptop | 1 279 / 1 208 (×1.06) | 4 397 / 3 317 (×1.33) | 6 609 / 4 173 (×1.58) |
| | desktop | 1 513 / 1 509 (×1.00) | 5 236 / 4 597 (×1.14) | 9 766 / 6 460 (×1.51) |

CPU per 1000 calls and peak memory (ranges over the 9 configurations of each stack):

| Machine | Stack | Server CPU (ms) | Client CPU (ms) | PostgreSQL CPU (ms) | Server peak RSS (MB) | Client peak RSS (MB) |
|---|---|---:|---:|---:|---:|---:|
| laptop | C++ | 253 – 451 | 190 – 295 | 244 – 322 | 35 – 36 | 23 – 29 |
| laptop | Java | 278 – 481 | 551 – 1 561 | 218 – 346 | 751 – 762 | 260 – 438 |
| desktop | C++ | 183 – 232 | 137 – 200 | 173 – 222 | 37 – 38 | 23 – 29 |
| desktop | Java | 204 – 286 | 437 – 1 278 | 150 – 217 | 899 – 905 | 372 – 436 |

Time measured inside the server with one call at a time (µs):

| Method | Machine | C++ (REST / Thrift / Protobuf) | Java manual (REST / Thrift / Protobuf) |
|---|---|---:|---:|
| create | laptop | 640 / 644 / 633 | 641 / 622 / 647 |
| | desktop | 661 / 658 / 660 | 682 / 654 / 677 |
| list | laptop | 420 / 491 / 503 | 375 / 369 / 390 |
| | desktop | 329 / 363 / 395 | 283 / 277 / 298 |
| get | laptop | 318 / 339 / 369 | 288 / 260 / 276 |
| | desktop | 240 / 284 / 302 | 205 / 199 / 212 |

Reading and listing customers are 15 to 30 % faster on the desktop for both stacks. Creating a customer is 2 to 7 % slower on both: it is dominated by the PostgreSQL insertion and commit, which depend on the storage rather than on the processor. The customers list remains the method where the C++ server is slower than Java with one call at a time (see [Where AnCH can improve](results-java-vs-cpp.md#where-anch-can-improve)).

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts-desktop/throughput.svg)

Throughput is 3003 calls divided by the time between the first call's start and the last call's end, as stored by the client in the `testcall` table: client start is excluded. Bars give the slowest and the fastest of the 3 runs: suites with 8 simultaneous calls last about 0.3 s in C++, and differences under 5 % between two configurations are not significant.

## Call duration

Mean duration of a call, as seen by the client. The dark part is the time measured inside the server (`server_end - server_start`), the light part is everything else: client, network, HTTP layer and the part of (de)serialization outside the server's measure.

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts-desktop/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop/latency-8.svg)

## CPU

CPU time (user + system) of each process group between the first and the last call, for 1000 calls. Server is the Java process or the nginx master and worker, client is the client process tree, PostgreSQL is every `postgres` process.

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts-desktop/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop/cpu-8.svg)

PostgreSQL uses about the same CPU for both stacks (150 to 222 ms per 1000 calls): both servers send it the same amount of work.

## Memory

![Peak resident memory](benchmarks/java-vs-cpp/charts-desktop/memory.svg)

The Java server's resident memory depends on the JVM heap sizing, which is computed from the machine's memory: 899 to 905 MB here with 61 GB of RAM, 751 to 762 MB on the laptop with 14 GB.

## All results

| Protocol | Calls | Stack | Calls/s (median) | Slowest – fastest run | Server CPU (ms/1000 calls) | Client CPU (ms/1000 calls) | PostgreSQL CPU (ms/1000 calls) | Server peak RSS (MB) | Client peak RSS (MB) | Client CPU incl. start (s) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rest | 1 | C++ | 1 566 | 1 481 – 1 619 | 183 | 157 | 173 | 38 | 23 | 0.5 |
| rest | 1 | Java (manual) | 1 399 | 1 358 – 1 408 | 230 | 746 | 167 | 899 | 396 | 6.3 |
| rest | 1 | Java (MapStruct) | 1 395 | 1 379 – 1 408 | 237 | 792 | 166 | 901 | 376 | 6.3 |
| rest | 4 | C++ | 5 613 | 5 515 – 5 941 | 190 | 137 | 184 | 38 | 26 | 0.4 |
| rest | 4 | Java (manual) | 4 125 | 4 013 – 4 142 | 269 | 1 159 | 188 | 899 | 416 | 7.6 |
| rest | 4 | Java (MapStruct) | 4 264 | 4 137 – 4 333 | 253 | 997 | 183 | 904 | 380 | 6.9 |
| rest | 8 | C++ | 10 384 | 9 837 – 10 572 | 208 | 165 | 197 | 37 | 29 | 0.5 |
| rest | 8 | Java (manual) | 5 868 | 5 866 – 5 973 | 283 | 1 278 | 212 | 899 | 380 | 7.9 |
| rest | 8 | Java (MapStruct) | 6 258 | 5 898 – 6 349 | 286 | 1 142 | 215 | 905 | 382 | 7.4 |
| thrift | 1 | C++ | 1 496 | 1 439 – 1 516 | 203 | 147 | 191 | 38 | 23 | 0.5 |
| thrift | 1 | Java (manual) | 1 586 | 1 578 – 1 586 | 240 | 437 | 150 | 899 | 378 | 5.3 |
| thrift | 1 | Java (MapStruct) | 1 563 | 1 547 – 1 578 | 236 | 440 | 153 | 905 | 372 | 5.4 |
| thrift | 4 | C++ | 5 338 | 5 056 – 5 373 | 206 | 173 | 209 | 38 | 26 | 0.5 |
| thrift | 4 | Java (manual) | 4 840 | 4 718 – 4 942 | 250 | 547 | 171 | 899 | 422 | 5.6 |
| thrift | 4 | Java (MapStruct) | 4 756 | 4 749 – 4 922 | 251 | 553 | 170 | 905 | 396 | 5.7 |
| thrift | 8 | C++ | 9 498 | 9 155 – 9 566 | 232 | 200 | 214 | 38 | 28 | 0.6 |
| thrift | 8 | Java (manual) | 6 977 | 6 463 – 7 091 | 282 | 658 | 191 | 899 | 395 | 6.2 |
| thrift | 8 | Java (MapStruct) | 6 846 | 6 833 – 6 964 | 278 | 663 | 192 | 901 | 409 | 6.2 |
| protobuf | 1 | C++ | 1 513 | 1 441 – 1 572 | 196 | 141 | 201 | 38 | 24 | 0.4 |
| protobuf | 1 | Java (manual) | 1 497 | 1 482 – 1 505 | 210 | 744 | 162 | 900 | 436 | 6.2 |
| protobuf | 1 | Java (MapStruct) | 1 509 | 1 475 – 1 519 | 204 | 723 | 163 | 901 | 398 | 6.1 |
| protobuf | 4 | C++ | 5 236 | 5 214 – 5 739 | 200 | 151 | 206 | 38 | 25 | 0.5 |
| protobuf | 4 | Java (manual) | 4 325 | 4 245 – 4 599 | 248 | 927 | 179 | 900 | 402 | 6.9 |
| protobuf | 4 | Java (MapStruct) | 4 597 | 4 509 – 4 608 | 227 | 905 | 164 | 901 | 419 | 6.6 |
| protobuf | 8 | C++ | 9 766 | 9 512 – 10 132 | 224 | 162 | 222 | 38 | 26 | 0.5 |
| protobuf | 8 | Java (manual) | 6 360 | 6 307 – 6 408 | 253 | 1 036 | 217 | 900 | 391 | 7.1 |
| protobuf | 8 | Java (MapStruct) | 6 460 | 6 437 – 6 465 | 251 | 1 043 | 202 | 901 | 396 | 7.2 |

Per method durations (mean, median and 95th percentile, medians of the runs) are in [latencies.csv](benchmarks/java-vs-cpp/data-desktop/latencies.csv).

## Method and limits

- **Machine:** AMD Ryzen 7 7800X3D (8 cores, 16 threads), 61 GB of RAM, Arch Linux (kernel 7.3), PostgreSQL 18.7, OpenJDK 27.0.1. Servers, clients and PostgreSQL run on the same machine.
- **Versions:** the code of the laptop campaign. webservices-bench 4764edc (5e1fa65 plus the PostgreSQL grants of `sql/customer.sql` and reports), webservices-bench-client 9ab3c81, webservices-bench-cpp 1160c4c, webservices-bench-client-cpp cf3b54e, anch-framework 8f2402fc (e2d944a8 plus a README change). C++ built in Release (GCC 16.2, `-O3`), nginx 1.30.9 (1.30.6 on the laptop), Java server with logs in INFO and no JVM option.
- **C++ server, warm-up, repetitions and monitoring:** as in the laptop campaign (see [Method and limits](results-java-vs-cpp.md#method-and-limits)): one nginx worker with a thread pool of 16 threads, one warm-up suite per protocol and mapper, 3 repetitions spread over the campaign, `/proc` sampled every 20 ms.
- **PostgreSQL memory** is not measured: its processes belong to another user.
- **Variation:** a C++ test suite with 8 simultaneous calls lasts about 0.3 s: its throughput varies by ±2 to 5 % from one run to another (±0.2 to 4.5 % in Java). Absolute figures depend on the machine state: compare the C++/Java ratios between the laptop and the desktop rather than the throughputs.

## Reproduce

As for the laptop campaign (see [Reproduce](results-java-vs-cpp.md#reproduce)), with a tag and a report name of their own:

```sh
WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> \
  WSBENCH_OUT=run-20261212-desktop WSBENCH_TAG=cmp-20261212-desktop python3 bench.py
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop -f calls.sql > run-20261212-desktop/calls.csv
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop -f windows.sql > run-20261212-desktop/windows.csv
WSBENCH_REPORT=desktop python3 report_data.py run-20261212-desktop cmp-20261212-desktop
WSBENCH_REPORT=desktop python3 make_charts.py
```

`WSBENCH_REPORT=desktop` writes `data-desktop/` and `charts-desktop/` instead of `data/` and `charts/` (laptop campaign). Raw data of this campaign are in [run-20261212-desktop](benchmarks/java-vs-cpp/run-20261212-desktop).
