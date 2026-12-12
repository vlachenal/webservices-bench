# Java vs C++ on PostgreSQL

This campaign compares two complete stacks on the same PostgreSQL database:

| | Server | Client |
|---|---|---|
| **Java** | [webservices-bench](https://github.com/vlachenal/webservices-bench) (Spring Boot, manual or MapStruct mapping) | [webservices-bench-client](https://github.com/vlachenal/webservices-bench-client) |
| **C++** | [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) ([AnCH framework](https://github.com/vlachenal/anch-framework) nginx module, native mapping) | [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp) (AnCH REST client, curl) |

Each test suite creates 1001 customers, lists the customers 1001 times and reads each customer's details: 3003 calls. Protocols are REST (JSON), Thrift (compact protocol over HTTP) and Protocol Buffers (over REST), with 1, 4 and 8 simultaneous calls: 27 test suites, 81 081 calls, no error.

The C++ stack changes the server **and** the client at the same time: client side costs are those of the client written in the same language.

## Summary

- **Throughput:** with 4 or 8 simultaneous calls, the C++ stack handles 1.1 to 1.9 times more calls per second than the best Java mapping (×1.9 in REST at 8 calls: 7 435 calls/s against 3 855). With one call at a time, both stacks are close: REST and Protocol Buffers are slightly faster in C++, Thrift is slightly slower (1 201 calls/s against 1 288).
- **Memory:** the C++ server stays under 36 MB (17 MB idle) when the Java server uses 1.2 GB (419 MB idle, default JVM heap). The C++ client needs 23 to 28 MB, the Java client 263 to 440 MB.
- **CPU:** most of the difference comes from the client: 190 to 290 ms per 1000 calls in C++ against 630 to 1 820 ms in Java, without counting the JVM start (a whole Java client execution uses 6.7 to 10.2 s of CPU, against 0.6 to 0.9 s in C++). Server side, C++ is cheaper in REST but Thrift costs the same as Java at 8 calls (509 ms per 1000 calls against 500 to 519).

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts/throughput.svg)

Throughput is 3003 calls divided by the time between the first call's start and the last call's end, as stored by the client in the `testcall` table: client start is excluded.

## Call duration

Mean duration of a call, as seen by the client. The dark part is the time measured inside the server (`server_end - server_start`), the light part is everything else: client, network, HTTP layer and the part of (de)serialization outside the server's measure.

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts/latency-8.svg)

## CPU

CPU time (user + system) of each process group between the first and the last call, for 1000 calls. Server is the Java process or the nginx master and worker, client is the client process tree, PostgreSQL is every `postgres` process.

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts/cpu-8.svg)

PostgreSQL uses the same CPU for both stacks (220 to 380 ms per 1000 calls): both servers send it the same amount of work.

## Memory

![Peak resident memory](benchmarks/java-vs-cpp/charts/memory.svg)

## Where AnCH can improve

These results point to a few places to look at in AnCH framework and webservices-bench-cpp:

- **Customers list.** It is the only method where the C++ server is slower than Java with one call at a time: 433 µs against 384 µs in REST, 505 µs against 404 µs in Protocol Buffers, 560 µs against 369 µs in Thrift (time measured inside the server). The part outside the server's measure is also larger in Thrift and Protocol Buffers (634 to 759 µs against 427 to 577 µs). The list response is the largest one (1001 customers), so serialization and the response copy to nginx are the first suspects.
- **Thrift.** It is the most expensive protocol for the C++ server: 333 ms per 1000 calls at 1 call (276 in Protocol Buffers), 509 at 8 calls (440 in Protocol Buffers), as much as Java. It is also the only protocol where C++ is slower than Java with one call at a time.
- **Concurrency.** The C++ server's CPU per call grows with simultaneous calls: from 270 to 356 ms per 1000 calls in REST, from 333 to 509 in Thrift, from 276 to 440 in Protocol Buffers, between 1 and 8 calls. Possible causes: contention in the thread pool or the SQL connection pool, wake-up costs between the nginx worker and the thread pool. A profile at 8 simultaneous calls (`perf record` on the nginx worker) would tell.

## All results

| Protocol | Calls | Stack | Calls/s | Server CPU (ms/1000 calls) | Client CPU (ms/1000 calls) | PostgreSQL CPU (ms/1000 calls) | Server peak RSS (MB) | Client peak RSS (MB) | Client CPU incl. start (s) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| rest | 1 | C++ | 1 327 | 270 | 226 | 280 | 34 | 23 | 0.7 |
| rest | 1 | Java (manual) | 940 | 1 156 | 1 202 | 260 | 1164 | 267 | 8.2 |
| rest | 1 | Java (MapStruct) | 1 082 | 363 | 1 052 | 256 | 1188 | 280 | 8.0 |
| rest | 4 | C++ | 4 472 | 283 | 266 | 283 | 34 | 24 | 0.8 |
| rest | 4 | Java (manual) | 2 559 | 1 179 | 1 668 | 360 | 1168 | 269 | 9.8 |
| rest | 4 | Java (MapStruct) | 3 069 | 616 | 1 392 | 286 | 1190 | 265 | 9.1 |
| rest | 8 | C++ | 7 435 | 356 | 283 | 360 | 34 | 28 | 0.8 |
| rest | 8 | Java (manual) | 3 153 | 1 016 | 1 822 | 370 | 1184 | 267 | 10.2 |
| rest | 8 | Java (MapStruct) | 3 855 | 533 | 1 705 | 376 | 1190 | 364 | 10.0 |
| thrift | 1 | C++ | 1 201 | 333 | 193 | 293 | 35 | 23 | 0.6 |
| thrift | 1 | Java (manual) | 1 273 | 603 | 673 | 223 | 1186 | 263 | 6.7 |
| thrift | 1 | Java (MapStruct) | 1 288 | 356 | 633 | 236 | 1190 | 278 | 6.7 |
| thrift | 4 | C++ | 4 075 | 373 | 223 | 283 | 35 | 25 | 0.7 |
| thrift | 4 | Java (manual) | 3 599 | 586 | 826 | 306 | 1188 | 424 | 7.3 |
| thrift | 4 | Java (MapStruct) | 3 614 | 539 | 959 | 300 | 1158 | 428 | 7.7 |
| thrift | 8 | C++ | 6 092 | 509 | 290 | 366 | 35 | 28 | 0.9 |
| thrift | 8 | Java (manual) | 4 554 | 500 | 1 052 | 320 | 1189 | 427 | 7.8 |
| thrift | 8 | Java (MapStruct) | 4 664 | 519 | 1 089 | 343 | 1159 | 431 | 8.2 |
| protobuf | 1 | C++ | 1 276 | 276 | 196 | 273 | 35 | 23 | 0.6 |
| protobuf | 1 | Java (manual) | 1 137 | 519 | 1 086 | 280 | 1185 | 437 | 8.0 |
| protobuf | 1 | Java (MapStruct) | 1 182 | 360 | 1 102 | 250 | 1159 | 439 | 8.1 |
| protobuf | 4 | C++ | 4 282 | 330 | 223 | 300 | 35 | 24 | 0.7 |
| protobuf | 4 | Java (manual) | 3 066 | 536 | 1 375 | 306 | 1185 | 424 | 9.0 |
| protobuf | 4 | Java (MapStruct) | 3 030 | 623 | 1 372 | 350 | 1159 | 434 | 8.9 |
| protobuf | 8 | C++ | 6 790 | 440 | 246 | 360 | 36 | 26 | 0.7 |
| protobuf | 8 | Java (manual) | 3 929 | 483 | 1 525 | 383 | 1185 | 440 | 9.3 |
| protobuf | 8 | Java (MapStruct) | 4 216 | 480 | 1 425 | 336 | 1159 | 435 | 9.0 |

Per method durations (mean, median and 95th percentile) are in [latencies.csv](benchmarks/java-vs-cpp/data/latencies.csv).

## Method and limits

- **Machine:** AMD Ryzen 5 5600H (6 cores, 12 threads), 14 GB of RAM, Arch Linux (kernel 7.3), PostgreSQL 18.7, OpenJDK 27.0.1. Servers, clients and PostgreSQL run on the same machine.
- **Versions:** webservices-bench 09928b5, webservices-bench-client 9ab3c81, webservices-bench-cpp a1ebe37, webservices-bench-client-cpp cf3b54e. C++ built in Release (GCC 16.2), Java server with logs in INFO and no JVM option.
- **C++ server:** one nginx worker, AnCH thread pool of 16 threads. It only has a native mapping, tested as `manual`.
- **Warm-up:** each server runs one test suite per protocol with 4 simultaneous calls before the measures; these suites are not counted.
- **Monitoring:** `/proc` is sampled every 200 ms (CPU ticks and resident memory of each process group). CPU is counted between the first and the last call of each test suite, using `CLOCK_MONOTONIC` like the call timestamps (Java `System.nanoTime()`, C++ `steady_clock`). The last column of the table is the whole client execution, JVM start included.
- **PostgreSQL memory** is not measured: its processes belong to another user.
- **Manual vs MapStruct is not reliable:** Java `manual` suites ran first, while the JIT compilation was still going on (REST manual: 1.2 s of server CPU per 1000 calls, against 0.4 to 0.6 s for MapStruct). Do not conclude anything about the mappers from these figures.
- **One execution per configuration:** expect about 10 % variation from one execution to another, more at 1 call where suites last 2 to 3 s.

## Reproduce

Scripts and data are in [benchmarks/java-vs-cpp](benchmarks/java-vs-cpp):

1. Build the four projects (Gradle `bootJar` for Java, CMake Release for C++: `build/` for webservices-bench-cpp, `build-release/` for webservices-bench-client-cpp) and nginx with the AnCH REST module; create the PostgreSQL database (`sql/customer.sql`).
2. Run the campaign: `WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> WSBENCH_OUT=run python3 bench.py`. It writes `run/results.json`, `run/idle.json` and `run/samples/*.csv`.
3. Extract calls from PostgreSQL: `psql -h localhost -U apibenchmark apibenchmark -v tag=<tag> -f calls.sql > run/calls.csv` and the same with `windows.sql > run/windows.csv` (the tag is printed by `bench.py`, `cmp-YYYYMMDD` by default).
4. Build the data and the charts: `python3 report_data.py run <tag>` then `python3 make_charts.py`.

Raw data of this campaign are in [run-20261212](benchmarks/java-vs-cpp/run-20261212).
