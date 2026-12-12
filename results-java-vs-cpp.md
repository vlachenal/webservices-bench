# Java vs C++ on PostgreSQL

This campaign compares two complete stacks on the same PostgreSQL database, on a laptop (the same campaign on a desktop is in [results-java-vs-cpp-desktop.md](results-java-vs-cpp-desktop.md)):

| | Server | Client |
|---|---|---|
| **Java** | [webservices-bench](https://github.com/vlachenal/webservices-bench) (Spring Boot, manual or MapStruct mapping) | [webservices-bench-client](https://github.com/vlachenal/webservices-bench-client) |
| **C++** | [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) ([AnCH framework](https://github.com/vlachenal/anch-framework) nginx module, native mapping) | [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp) (AnCH REST client, curl) |

Each test suite creates 1001 customers, lists the customers 1001 times and reads each customer's details: 3003 calls. Protocols are REST (JSON), Thrift (compact protocol over HTTP) and Protocol Buffers (over REST), with 1, 4 and 8 simultaneous calls. Each of the 27 configurations runs 3 times: 81 test suites, 243 243 calls, no error. Figures are the medians of the 3 runs.

The C++ stack changes the server **and** the client at the same time: client side costs are those of the client written in the same language.

## Summary

- **Throughput:** with 4 or 8 simultaneous calls, the C++ stack handles 1.10 to 1.84 times more calls per second than the best Java mapping (×1.84 in REST at 8 calls: 7 206 calls/s against 3 919). With one call at a time, both stacks are close: C++ is ahead in REST (1 302 against 1 102 calls/s) and slightly ahead in Protocol Buffers, Thrift is slightly slower (1 246 against 1 320).
- **Memory:** the C++ server stays under 37 MB (17 MB idle) when the Java server uses 751 to 762 MB (428 MB idle, default JVM heap). The C++ client needs 23 to 29 MB, the Java client 260 to 439 MB.
- **CPU:** the C++ server uses 253 to 451 ms of CPU per 1000 calls, the Java server 278 to 481 ms. Most of the difference comes from the client: 190 to 295 ms per 1000 calls in C++ against 551 to 1 561 ms in Java, without counting the JVM start (a whole Java client execution uses 6.7 to 9.8 s of CPU, against 0.6 to 0.9 s in C++).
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

PostgreSQL uses about the same CPU for both stacks (218 to 346 ms per 1000 calls): both servers send it the same amount of work.

## Memory

![Peak resident memory](benchmarks/java-vs-cpp/charts/memory.svg)

The Java server's resident memory depends on the JVM heap sizing, which adapts to the execution history: it was 1.16 to 1.19 GB in a previous single-run campaign on the same machine.

## Where AnCH can improve

A `perf` profile of the C++ server (user space, AnCH and the server built with frame pointers) gives these leads:

- **Customers list.** It is the only method where the C++ server is slower than Java with one call at a time: 420 µs against 375 to 381 µs in REST, 503 µs against 390 to 392 µs in Protocol Buffers, 491 µs against 369 µs in Thrift (time measured inside the server). It takes 53 to 62 % of the server CPU while it is a third of the calls. In REST, about a third of the server CPU goes to reading the rows: parsing by libpq (13 %), and conversion of each value through `anch::sql::Value` (variant, string copy, `uuid` column decoded in binary then formatted again as text: about 15 %). JSON writing takes 17 % (field names escaped again for each value, one `std::function` call per field), destroying the customers vectors about 9 %.
- **Thrift (fixed).** Thrift protocols were created over the generic `TTransport`: each value was written through a virtual call (80 % of the time spent writing the list response). AnCH now creates them over `TMemoryBuffer` ([anch-framework#78](https://github.com/vlachenal/anch-framework/pull/78): list serialization 236 µs → 128 µs), and webservices-bench-cpp reserves the result list ([webservices-bench-cpp#4](https://github.com/vlachenal/webservices-bench-cpp/pull/4)): the C++ server's Thrift CPU went down by 16 to 19 %. Thrift remains slightly slower than Java with one call at a time.
- **Protocol Buffers.** Destroying the list response (1001 messages allocated one by one) and allocations take 15 to 20 % of the server CPU: protobuf arenas would remove most of it.
- **Concurrency.** The C++ server's CPU per call grows with simultaneous calls (from 253 to 366 ms per 1000 calls in REST, from 273 to 451 in Protocol Buffers). The profile shows the same number of instructions per call with 1 and 8 simultaneous calls, and no lock contention (locks are 3 to 6 % of samples at both levels): the processor executes fewer instructions per cycle (−33 %) when the server, the client and PostgreSQL share the 6 cores. Fewer allocations and copies are the lever, not locking.

## All results

| Protocol | Calls | Stack | Calls/s (median) | Slowest – fastest run | Server CPU (ms/1000 calls) | Client CPU (ms/1000 calls) | PostgreSQL CPU (ms/1000 calls) | Server peak RSS (MB) | Client peak RSS (MB) | Client CPU incl. start (s) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rest | 1 | C++ | 1 302 | 1 282 – 1 329 | 253 | 219 | 252 | 36 | 23 | 0.7 |
| rest | 1 | Java (manual) | 1 102 | 999 – 1 112 | 320 | 1 041 | 236 | 755 | 275 | 8.1 |
| rest | 1 | Java (MapStruct) | 1 087 | 1 072 – 1 119 | 323 | 1 153 | 237 | 762 | 264 | 8.4 |
| rest | 4 | C++ | 4 843 | 4 363 – 4 875 | 273 | 190 | 252 | 35 | 25 | 0.6 |
| rest | 4 | Java (manual) | 3 192 | 2 947 – 3 213 | 404 | 1 376 | 271 | 755 | 265 | 9.0 |
| rest | 4 | Java (MapStruct) | 3 166 | 3 138 – 3 184 | 407 | 1 375 | 268 | 760 | 265 | 9.3 |
| rest | 8 | C++ | 7 206 | 7 071 – 7 469 | 366 | 245 | 313 | 35 | 29 | 0.8 |
| rest | 8 | Java (manual) | 3 798 | 3 646 – 3 968 | 451 | 1 553 | 346 | 755 | 316 | 9.8 |
| rest | 8 | Java (MapStruct) | 3 919 | 3 850 – 3 922 | 481 | 1 561 | 331 | 760 | 368 | 9.7 |
| thrift | 1 | C++ | 1 246 | 1 199 – 1 253 | 280 | 198 | 244 | 36 | 23 | 0.6 |
| thrift | 1 | Java (manual) | 1 320 | 1 299 – 1 334 | 330 | 551 | 218 | 755 | 260 | 6.7 |
| thrift | 1 | Java (MapStruct) | 1 319 | 1 316 – 1 322 | 336 | 562 | 218 | 760 | 261 | 6.8 |
| thrift | 4 | C++ | 4 304 | 4 131 – 4 318 | 315 | 236 | 260 | 36 | 25 | 0.7 |
| thrift | 4 | Java (manual) | 3 861 | 3 811 – 3 964 | 406 | 771 | 240 | 753 | 424 | 7.3 |
| thrift | 4 | Java (MapStruct) | 3 920 | 3 911 – 3 943 | 398 | 752 | 235 | 758 | 427 | 7.3 |
| thrift | 8 | C++ | 6 722 | 6 353 – 6 984 | 422 | 295 | 322 | 36 | 28 | 0.9 |
| thrift | 8 | Java (manual) | 4 811 | 4 724 – 4 852 | 458 | 926 | 281 | 753 | 419 | 7.8 |
| thrift | 8 | Java (MapStruct) | 4 725 | 4 723 – 4 843 | 459 | 963 | 286 | 759 | 435 | 8.2 |
| protobuf | 1 | C++ | 1 279 | 1 214 – 1 320 | 273 | 190 | 253 | 35 | 23 | 0.6 |
| protobuf | 1 | Java (manual) | 1 206 | 1 187 – 1 207 | 281 | 981 | 235 | 751 | 438 | 8.0 |
| protobuf | 1 | Java (MapStruct) | 1 208 | 1 187 – 1 210 | 278 | 955 | 223 | 759 | 424 | 7.7 |
| protobuf | 4 | C++ | 4 397 | 3 989 – 4 550 | 319 | 202 | 264 | 36 | 24 | 0.6 |
| protobuf | 4 | Java (manual) | 3 292 | 3 275 – 3 312 | 389 | 1 300 | 273 | 751 | 427 | 8.9 |
| protobuf | 4 | Java (MapStruct) | 3 317 | 3 247 – 3 327 | 381 | 1 301 | 284 | 757 | 438 | 9.1 |
| protobuf | 8 | C++ | 6 609 | 6 421 – 6 947 | 451 | 263 | 319 | 36 | 25 | 0.8 |
| protobuf | 8 | Java (manual) | 4 141 | 4 084 – 4 147 | 425 | 1 345 | 332 | 751 | 436 | 9.0 |
| protobuf | 8 | Java (MapStruct) | 4 173 | 4 123 – 4 206 | 410 | 1 343 | 320 | 757 | 429 | 9.2 |

Per method durations (mean, median and 95th percentile, medians of the runs) are in [latencies.csv](benchmarks/java-vs-cpp/data/latencies.csv).

## Method and limits

- **Machine:** AMD Ryzen 5 5600H (6 cores, 12 threads), 14 GB of RAM, Arch Linux (kernel 7.3), PostgreSQL 18.7, OpenJDK 27.0.1. Servers, clients and PostgreSQL run on the same machine.
- **Versions:** webservices-bench 5e1fa65, webservices-bench-client 9ab3c81, webservices-bench-cpp 1160c4c, webservices-bench-client-cpp cf3b54e, anch-framework e2d944a8. C++ built in Release (GCC 16.2, `-O3`), nginx 1.30.6, Java server with logs in INFO and no JVM option.
- **C++ server:** one nginx worker, AnCH thread pool of 16 threads. It only has a native mapping, tested as `manual`.
- **Warm-up:** each server runs one test suite per protocol and per mapper with 4 simultaneous calls before the measures; these suites are not counted.
- **Repetitions:** each configuration runs 3 times; runs are spread over the campaign (the order of the Java mappers alternates). Tables and charts give the medians.
- **Monitoring:** `/proc` is read every 20 ms for CPU ticks, every 200 ms for the processes list and resident memory. CPU of a test suite is interpolated at its first and last call, using `CLOCK_MONOTONIC` like the call timestamps (Java `System.nanoTime()`, C++ `steady_clock`): work done just before or after the calls (customers deletion, statistics upload) is not counted. The last column of the table is the whole client execution, JVM start included.
- **PostgreSQL memory** is not measured: its processes belong to another user.
- **Variation:** a C++ test suite with 8 simultaneous calls lasts about 0.4 s: its throughput varies by ±3 to 5 % from one run to another (±1 to 4 % in Java). Between two campaigns with the same versions, every throughput moved by 2 to 11 % in the same direction for both stacks (machine state), while the C++/Java ratios stayed within 5 %: compare ratios, not absolute figures, from one campaign to another.

## Reproduce

Scripts and data are in [benchmarks/java-vs-cpp](benchmarks/java-vs-cpp):

1. Build the four projects (Gradle `bootJar` for Java, CMake Release for C++: `build/` for webservices-bench-cpp, `build-release/` for webservices-bench-client-cpp) and nginx with the AnCH REST module; create the PostgreSQL database (`sql/customer.sql`).
2. Run the campaign: `WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> WSBENCH_OUT=run python3 bench.py` (`WSBENCH_REPEAT` runs per configuration, 3 by default). It writes `run/results.json`, `run/idle.json` and `run/samples/*.csv`.
3. Extract calls from PostgreSQL: `psql -h localhost -U apibenchmark apibenchmark -v tag=<tag> -f calls.sql > run/calls.csv` and the same with `windows.sql > run/windows.csv` (the tag is printed by `bench.py`, `cmp-YYYYMMDD` by default: set `WSBENCH_TAG` for a second campaign on the same day, the extraction would mix both otherwise).
4. Build the data and the charts: `python3 report_data.py run <tag>` then `python3 make_charts.py`.

Raw data of this campaign are in [run-20261212d](benchmarks/java-vs-cpp/run-20261212d).
