# Java vs C++ on PostgreSQL

This campaign compares two complete stacks on the same PostgreSQL database:

| | Server | Client |
|---|---|---|
| **Java** | [webservices-bench](https://github.com/vlachenal/webservices-bench) (Spring Boot, manual or MapStruct mapping) | [webservices-bench-client](https://github.com/vlachenal/webservices-bench-client) |
| **C++** | [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) ([AnCH framework](https://github.com/vlachenal/anch-framework) nginx module, native mapping) | [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp) (AnCH REST client, curl) |

Each test suite creates 1001 customers, lists the customers 1001 times and reads each customer's details: 3003 calls. Protocols are REST (JSON), Thrift (compact protocol over HTTP) and Protocol Buffers (over REST), with 1, 4 and 8 simultaneous calls. Each of the 27 configurations runs 3 times: 81 test suites, 243 243 calls, no error. Figures are the medians of the 3 runs.

The C++ stack changes the server **and** the client at the same time: client side costs are those of the client written in the same language.

## Summary

- **Throughput:** with 4 or 8 simultaneous calls, the C++ stack handles 1.06 to 1.86 times more calls per second than the best Java mapping (×1.86 in REST at 8 calls: 6 985 calls/s against 3 762). With one call at a time, both stacks are close: C++ is ahead in REST (1 242 against 1 058 calls/s) and slightly ahead in Protocol Buffers, Thrift is slightly slower (1 190 against 1 274).
- **Memory:** the C++ server stays under 36 MB (17 MB idle) when the Java server uses 735 to 764 MB (438 MB idle, default JVM heap). The C++ client needs 23 to 29 MB, the Java client 264 to 444 MB.
- **CPU:** the C++ server uses 266 to 447 ms of CPU per 1000 calls, the Java server 295 to 480 ms. Most of the difference comes from the client: 190 to 307 ms per 1000 calls in C++ against 575 to 1 582 ms in Java, without counting the JVM start (a whole Java client execution uses 6.9 to 10 s of CPU, against 0.6 to 0.9 s in C++).
- **Java mappers:** manual and MapStruct mappings give the same results (within the variation between runs).

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts/throughput.svg)

Throughput is 3003 calls divided by the time between the first call's start and the last call's end, as stored by the client in the `testcall` table: client start is excluded. Bars give the slowest and the fastest of the 3 runs: suites with 8 simultaneous calls last about 0.4 s in C++, and differences under 5 % between two configurations are not significant.

## Call duration

Mean duration of a call, as seen by the client. The dark part is the time measured inside the server (`server_end - server_start`), the light part is everything else: client, network, HTTP layer and the part of (de)serialization outside the server's measure.

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts/latency-8.svg)

## CPU

CPU time (user + system) of each process group between the first and the last call, for 1000 calls. Server is the Java process or the nginx master and worker, client is the client process tree, PostgreSQL is every `postgres` process.

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts/cpu-8.svg)

PostgreSQL uses about the same CPU for both stacks (226 to 367 ms per 1000 calls): both servers send it the same amount of work.

## Memory

![Peak resident memory](benchmarks/java-vs-cpp/charts/memory.svg)

The Java server's resident memory depends on the JVM heap sizing, which adapts to the execution history: it was 1.16 to 1.19 GB in a previous single-run campaign on the same machine.

## Where AnCH can improve

A `perf` profile of the C++ server (user space, AnCH and the server built with frame pointers) gives these leads:

- **Customers list.** It is the only method where the C++ server is slower than Java with one call at a time: 460 µs against 400 to 414 µs in REST, 545 µs against 420 to 431 µs in Protocol Buffers, 524 µs against 391 to 396 µs in Thrift (time measured inside the server). It takes 53 to 62 % of the server CPU while it is a third of the calls. In REST, about a third of the server CPU goes to reading the rows: parsing by libpq (13 %), and conversion of each value through `anch::sql::Value` (variant, string copy, `uuid` column decoded in binary then formatted again as text: about 15 %). JSON writing takes 17 % (field names escaped again for each value, one `std::function` call per field), destroying the customers vectors about 9 %.
- **Thrift (fixed).** Thrift protocols were created over the generic `TTransport`: each value was written through a virtual call (80 % of the time spent writing the list response). AnCH now creates them over `TMemoryBuffer` ([anch-framework#78](https://github.com/vlachenal/anch-framework/pull/78): list serialization 236 µs → 128 µs), and webservices-bench-cpp reserves the result list ([webservices-bench-cpp#4](https://github.com/vlachenal/webservices-bench-cpp/pull/4)): the C++ server's Thrift CPU went down by 16 to 19 %. Thrift remains slightly slower than Java with one call at a time.
- **Protocol Buffers.** Destroying the list response (1001 messages allocated one by one) and allocations take 15 to 20 % of the server CPU: protobuf arenas would remove most of it.
- **Concurrency.** The C++ server's CPU per call grows with simultaneous calls (from 266 to 367 ms per 1000 calls in REST, from 282 to 447 in Protocol Buffers). The profile shows the same number of instructions per call with 1 and 8 simultaneous calls, and no lock contention (locks are 3 to 6 % of samples at both levels): the processor executes fewer instructions per cycle (−33 %) when the server, the client and PostgreSQL share the 6 cores. Fewer allocations and copies are the lever, not locking.

## All results

| Protocol | Calls | Stack | Calls/s (median) | Slowest – fastest run | Server CPU (ms/1000 calls) | Client CPU (ms/1000 calls) | PostgreSQL CPU (ms/1000 calls) | Server peak RSS (MB) | Client peak RSS (MB) | Client CPU incl. start (s) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rest | 1 | C++ | 1 242 | 1 179 – 1 294 | 266 | 220 | 266 | 36 | 23 | 0.7 |
| rest | 1 | Java (manual) | 1 054 | 987 – 1 056 | 332 | 1 180 | 240 | 741 | 279 | 8.6 |
| rest | 1 | Java (MapStruct) | 1 058 | 1 013 – 1 059 | 336 | 1 073 | 242 | 764 | 269 | 8.2 |
| rest | 4 | C++ | 4 439 | 4 344 – 4 575 | 288 | 223 | 282 | 35 | 25 | 0.7 |
| rest | 4 | Java (manual) | 2 945 | 2 693 – 2 955 | 446 | 1 504 | 294 | 741 | 278 | 9.6 |
| rest | 4 | Java (MapStruct) | 3 062 | 3 051 – 3 080 | 424 | 1 374 | 282 | 763 | 272 | 9.2 |
| rest | 8 | C++ | 6 985 | 6 697 – 7 098 | 367 | 258 | 350 | 35 | 29 | 0.8 |
| rest | 8 | Java (manual) | 3 640 | 3 534 – 3 816 | 473 | 1 545 | 357 | 741 | 397 | 9.9 |
| rest | 8 | Java (MapStruct) | 3 762 | 3 710 – 3 788 | 472 | 1 582 | 354 | 760 | 358 | 10.0 |
| thrift | 1 | C++ | 1 190 | 1 132 – 1 221 | 287 | 203 | 280 | 35 | 23 | 0.6 |
| thrift | 1 | Java (manual) | 1 264 | 1 246 – 1 284 | 343 | 576 | 230 | 739 | 266 | 6.9 |
| thrift | 1 | Java (MapStruct) | 1 274 | 1 270 – 1 293 | 340 | 575 | 226 | 760 | 264 | 6.9 |
| thrift | 4 | C++ | 3 893 | 3 812 – 4 145 | 333 | 243 | 305 | 36 | 25 | 0.7 |
| thrift | 4 | Java (manual) | 3 628 | 3 609 – 3 711 | 426 | 775 | 265 | 739 | 431 | 7.7 |
| thrift | 4 | Java (MapStruct) | 3 656 | 3 639 – 3 672 | 423 | 804 | 268 | 759 | 426 | 7.6 |
| thrift | 8 | C++ | 6 233 | 5 998 – 6 236 | 424 | 307 | 367 | 35 | 28 | 0.9 |
| thrift | 8 | Java (manual) | 4 581 | 4 478 – 4 638 | 477 | 904 | 318 | 739 | 421 | 8.0 |
| thrift | 8 | Java (MapStruct) | 4 622 | 4 612 – 4 683 | 480 | 913 | 315 | 752 | 436 | 8.3 |
| protobuf | 1 | C++ | 1 220 | 1 177 – 1 251 | 282 | 190 | 289 | 35 | 23 | 0.6 |
| protobuf | 1 | Java (manual) | 1 144 | 1 111 – 1 150 | 334 | 1 020 | 239 | 735 | 422 | 8.0 |
| protobuf | 1 | Java (MapStruct) | 1 147 | 1 143 – 1 165 | 295 | 1 000 | 237 | 752 | 434 | 8.2 |
| protobuf | 4 | C++ | 4 049 | 3 991 – 4 150 | 349 | 223 | 304 | 36 | 24 | 0.7 |
| protobuf | 4 | Java (manual) | 3 160 | 3 123 – 3 162 | 431 | 1 326 | 292 | 735 | 444 | 9.2 |
| protobuf | 4 | Java (MapStruct) | 3 157 | 3 148 – 3 205 | 410 | 1 310 | 293 | 752 | 428 | 9.1 |
| protobuf | 8 | C++ | 6 417 | 6 218 – 6 496 | 447 | 254 | 355 | 36 | 26 | 0.8 |
| protobuf | 8 | Java (manual) | 3 913 | 3 878 – 3 922 | 457 | 1 388 | 337 | 735 | 422 | 9.3 |
| protobuf | 8 | Java (MapStruct) | 3 934 | 3 849 – 3 963 | 451 | 1 404 | 327 | 748 | 431 | 9.3 |

Per method durations (mean, median and 95th percentile, medians of the runs) are in [latencies.csv](benchmarks/java-vs-cpp/data/latencies.csv).

## Method and limits

- **Machine:** AMD Ryzen 5 5600H (6 cores, 12 threads), 14 GB of RAM, Arch Linux (kernel 7.3), PostgreSQL 18.7, OpenJDK 27.0.1. Servers, clients and PostgreSQL run on the same machine.
- **Versions:** webservices-bench 5e1fa65, webservices-bench-client 9ab3c81, webservices-bench-cpp 1160c4c, webservices-bench-client-cpp cf3b54e, anch-framework e2d944a8. C++ built in Release (GCC 16.2, `-O3`), Java server with logs in INFO and no JVM option.
- **C++ server:** one nginx worker, AnCH thread pool of 16 threads. It only has a native mapping, tested as `manual`.
- **Warm-up:** each server runs one test suite per protocol and per mapper with 4 simultaneous calls before the measures; these suites are not counted.
- **Repetitions:** each configuration runs 3 times; runs are spread over the campaign (the order of the Java mappers alternates). Tables and charts give the medians.
- **Monitoring:** `/proc` is read every 20 ms for CPU ticks, every 200 ms for the processes list and resident memory. CPU of a test suite is interpolated at its first and last call, using `CLOCK_MONOTONIC` like the call timestamps (Java `System.nanoTime()`, C++ `steady_clock`): work done just before or after the calls (customers deletion, statistics upload) is not counted. The last column of the table is the whole client execution, JVM start included.
- **PostgreSQL memory** is not measured: its processes belong to another user.
- **Variation:** a C++ test suite with 8 simultaneous calls lasts about 0.4 s: its throughput varies by ±2 to 5 % from one run to another (±0.5 to 4 % in Java).

## Reproduce

Scripts and data are in [benchmarks/java-vs-cpp](benchmarks/java-vs-cpp):

1. Build the four projects (Gradle `bootJar` for Java, CMake Release for C++: `build/` for webservices-bench-cpp, `build-release/` for webservices-bench-client-cpp) and nginx with the AnCH REST module; create the PostgreSQL database (`sql/customer.sql`).
2. Run the campaign: `WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> WSBENCH_OUT=run python3 bench.py` (`WSBENCH_REPEAT` runs per configuration, 3 by default). It writes `run/results.json`, `run/idle.json` and `run/samples/*.csv`.
3. Extract calls from PostgreSQL: `psql -h localhost -U apibenchmark apibenchmark -v tag=<tag> -f calls.sql > run/calls.csv` and the same with `windows.sql > run/windows.csv` (the tag is printed by `bench.py`, `cmp-YYYYMMDD` by default).
4. Build the data and the charts: `python3 report_data.py run <tag>` then `python3 make_charts.py`.

Raw data of this campaign are in [run-20261212c](benchmarks/java-vs-cpp/run-20261212c).
