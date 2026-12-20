# Java vs C++ on PostgreSQL

This campaign compares two complete stacks on the same PostgreSQL database, on a laptop (the same campaign on a desktop is in [results-java-vs-cpp-desktop.md](results-java-vs-cpp-desktop.md)):

| | Server | Client |
|---|---|---|
| **Java** | [webservices-bench](https://github.com/vlachenal/webservices-bench) (Spring Boot, manual or MapStruct mapping) | [webservices-bench-client](https://github.com/vlachenal/webservices-bench-client) |
| **C++** | [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) ([AnCH framework](https://github.com/vlachenal/anch-framework) nginx module, native mapping) | [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp) (AnCH REST client, curl) |

Each test suite creates 1001 customers, lists the customers 1001 times and reads each customer's details: 3003 calls. Protocols are REST (JSON), Thrift (compact protocol over HTTP) and Protocol Buffers (over REST), with 1, 4 and 8 simultaneous calls. Each of the 27 configurations runs 3 times: 81 test suites, 243 243 calls, no error. Figures are the medians of the 3 runs.

The C++ stack changes the server **and** the client at the same time: client side costs are those of the client written in the same language.

The campaign of 2026-12-20 measures AnCH after its performance work ([AnCH performance work](#anch-performance-work): the C++ stack also ran with the previous AnCH version) and a C++ server whose configuration now vacuums every table after each test suite, as the Java server does ([C++ server configuration fix](#c-server-configuration-fix): the previous campaigns overestimated the C++ `get` durations).

## Summary

- **Throughput:** the C++ stack handles 1.10 to 2.04 times more calls per second than the best Java mapping. With one call at a time: ×1.42 in REST (1 540 against 1 084 calls/s), ×1.36 in Protocol Buffers, ×1.10 in Thrift. With 8 simultaneous calls: ×2.04 in REST (7 799 against 3 814 calls/s), ×1.91 in Protocol Buffers, ×1.50 in Thrift.
- **Call duration:** inside the server, C++ is faster than Java for every method, except the customers list with one call at a time in Thrift and Protocol Buffers (410 and 441 µs against 380 and 405 µs) and with 8 calls in Thrift (as fast as Java).
- **Memory:** the C++ server stays under 36 MB (17 MB idle) when the Java server uses 766 to 791 MB (427 MB idle, default JVM heap). The C++ client needs 24 to 29 MB, the Java client 259 to 436 MB.
- **CPU:** the C++ server uses 208 to 386 ms of CPU per 1000 calls, the Java server 285 to 466 ms. The client makes the largest difference: 133 to 286 ms per 1000 calls in C++ against 572 to 1 648 ms in Java, without counting the JVM start (a whole Java client execution uses 6.9 to 10.2 s of CPU, against 0.4 to 0.9 s in C++). PostgreSQL uses 9 to 31 % less CPU per call with the C++ stack.
- **AnCH performance work ([anch-framework#84](https://github.com/vlachenal/anch-framework/pull/84)):** C++ throughput +8 to +16 % with one call at a time, +3 to +7 % with 4 calls, +2 % (Thrift) and +6 % (Protocol Buffers) with 8 calls, −2 % in REST with 8 calls (+5 % in a check with 6 runs); server CPU per call 10 % lower in REST, 4 to 6 % in Thrift, 0 to 4 % in Protocol Buffers. A customer creation takes 4 round trips to PostgreSQL instead of 6, like Java.
- **Java mappers:** manual and MapStruct mappings give the same results (within the variation between runs).

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts/throughput.svg)

Throughput is 3003 calls divided by the time between the first call's start and the last call's end, as stored by the client in the `testcall` table: client start is excluded. Bars give the slowest and the fastest of the 3 runs: suites with 8 simultaneous calls last about 0.4 s in C++, and differences under 5 % between two configurations are not significant.

## Call duration

Mean duration of a call, as seen by the client. The dark part is the time measured inside the server (`server_end - server_start`), the light part is everything else: client, network, HTTP layer and the part of (de)serialization outside the server's measure.

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts/latency-8.svg)

Inside the server, with one call at a time, C++ creates a customer in 557 to 564 µs (Java: 623 to 656 µs) and reads its details in 225 to 230 µs (Java: 265 to 303 µs). The customers list (1001 customers) takes 353 µs in REST (Java: 384 to 392 µs), but 410 µs in Thrift (Java: 380 to 381 µs) and 441 µs in Protocol Buffers (Java: 405 µs). With 8 simultaneous calls, every C++ method is faster than Java, except the list in Thrift (775 µs, as Java).

## CPU

CPU time (user + system) of each process group between the first and the last call, for 1000 calls. Server is the Java process or the nginx master and worker, client is the client process tree, PostgreSQL is every `postgres` process.

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts/cpu-8.svg)

PostgreSQL uses 9 to 31 % less CPU per call with the C++ stack (193 to 271 ms per 1000 calls against 235 to 337 ms with Java). Both servers send the same queries with the same number of round trips (see [AnCH performance work](#anch-performance-work)): the difference has not been analyzed further. Previous campaigns found the same PostgreSQL CPU for both stacks because of the C++ configuration defect described [below](#c-server-configuration-fix).

## Memory

![Peak resident memory](benchmarks/java-vs-cpp/charts/memory.svg)

The Java server's resident memory depends on the JVM heap sizing, which adapts to the execution history: it was 1.16 to 1.19 GB in a previous single-run campaign on the same machine.

## AnCH performance work

[anch-framework#84](https://github.com/vlachenal/anch-framework/pull/84) optimized AnCH from its utilities to the REST endpoints, guided by micro-benchmarks and by the previous campaign: a transaction begins with its first statement and the values of a batch go to PostgreSQL in one round trip (libpq pipeline mode), the connections pool lends the last released connection first (LIFO), JSON field names are escaped once, routes, headers and media types are handled without intermediate copies nor exceptions, dates are formatted without `std::format`, and the hardening options use `-fstack-protector-strong` without `-ftrapv` (details in its [changelog](https://github.com/vlachenal/anch-framework/blob/master/CHANGELOG.md)). The C++ stack ran with AnCH just before (f504d3a9) and after (0f3d2b71) this work: servers and clients built from the same sources against each version, both versions alternated in each repetition, each with its own server start and warm-up.

![C++ throughput before and after anch-framework#84](benchmarks/java-vs-cpp/charts-laptop-anch-perf/throughput.svg)

![C++ server CPU before and after anch-framework#84](benchmarks/java-vs-cpp/charts-laptop-anch-perf/server-cpu.svg)

| Protocol | Calls | Calls/s before (slowest – fastest) | Calls/s after (slowest – fastest) | Throughput | Server CPU (ms/1000 calls) | Client CPU (ms/1000 calls) | PostgreSQL CPU (ms/1000 calls) |
|---|---:|---:|---:|---:|---:|---:|---:|
| rest | 1 | 1 388 (1 378 – 1 400) | 1 540 (1 535 – 1 550) | +11 % | 230 → 208 (−10 %) | 216 → 193 (−11 %) | 220 → 194 (−12 %) |
| rest | 4 | 4 926 (4 617 – 5 114) | 5 261 (4 992 – 5 289) | +7 % | 252 → 227 (−10 %) | 209 → 186 (−11 %) | 231 → 219 (−5 %) |
| rest | 8 | 7 925 (7 706 – 8 103) | 7 799 (7 677 – 7 920) | −2 % | 327 → 293 (−10 %) | 241 → 280 (+16 %) | 269 → 271 (+1 %) |
| thrift | 1 | 1 314 (1 306 – 1 317) | 1 425 (1 422 – 1 436) | +8 % | 263 → 246 (−6 %) | 200 → 189 (−6 %) | 226 → 194 (−14 %) |
| thrift | 4 | 4 455 (4 359 – 4 480) | 4 584 (4 570 – 4 620) | +3 % | 298 → 286 (−4 %) | 241 → 226 (−6 %) | 228 → 225 (−1 %) |
| thrift | 8 | 7 035 (7 003 – 7 183) | 7 186 (7 161 – 7 255) | +2 % | 386 → 361 (−6 %) | 300 → 286 (−5 %) | 286 → 267 (−7 %) |
| protobuf | 1 | 1 375 (1 342 – 1 379) | 1 591 (1 571 – 1 598) | +16 % | 250 → 240 (−4 %) | 190 → 133 (−30 %) | 220 → 193 (−12 %) |
| protobuf | 4 | 4 593 (4 560 – 4 689) | 4 930 (4 816 – 5 043) | +7 % | 305 → 305 (0 %) | 199 → 158 (−21 %) | 233 → 219 (−6 %) |
| protobuf | 8 | 7 396 (7 342 – 7 574) | 7 835 (7 818 – 7 918) | +6 % | 398 → 386 (−3 %) | 247 → 200 (−19 %) | 276 → 263 (−5 %) |

- **One call at a time:** throughput +8 to +16 %, every method 5 to 11 % faster inside the server (table below). A customer creation takes 4 round trips to PostgreSQL instead of 6, like Java: `START TRANSACTION` goes with the customer insert, the phones batch in one round trip. PostgreSQL CPU per call is 12 to 14 % lower: fewer round trips, and the LIFO pool reuses one connection where the FIFO pool rotated over the 10 open connections.
- **Client:** the C++ client uses AnCH too (REST client, JSON, codecs): its CPU per call is 5 to 11 % lower in REST and Thrift (except REST with 8 calls, below), 19 to 30 % lower in Protocol Buffers.
- **4 and 8 simultaneous calls:** gains are smaller. The C++ stack's processes are almost always running (client, server or PostgreSQL): 0.8 to 0.9 processors are busy per simultaneous call, and the throughput is these processors divided by the CPU time of a call in the client, the server and PostgreSQL. This total went down by 9 to 14 % with one call, by 4 to 9 % with 4 calls, and by up to 8 % with 8 calls (+1 % in REST): the server saves about the same share of CPU at every level, the client and PostgreSQL less with more calls. Their CPU is also less precise in these suites of 0.4 to 0.7 s: the client CPU of a run deviates by up to 25 % from the median, the PostgreSQL CPU by up to 15 % (4 % at most with one call).
- **REST with 8 calls:** the client used more CPU with the new version in this campaign (280 against 241 ms per 1000 calls, runs from 230 to 296). A check of this configuration alone, with 6 alternated runs per version, gives 7 984 calls/s against 7 578 (+5 %), with less CPU per call for the server (289 against 322 ms), the client (254 against 276) and PostgreSQL (257 against 272): the −2 % of the campaign is within the variation of the runs.

Time inside the server (µs, mean), one call at a time:

| Protocol | Method | C++ before | C++ after | Change | Java (manual) | Java (MapStruct) |
|---|---|---:|---:|---:|---:|---:|
| REST | create | 619 | 562 | −9 % | 656 | 649 |
| REST | list | 390 | 353 | −9 % | 392 | 384 |
| REST | get | 242 | 225 | −7 % | 303 | 301 |
| Thrift | create | 629 | 564 | −10 % | 643 | 623 |
| Thrift | list | 450 | 410 | −9 % | 380 | 381 |
| Thrift | get | 253 | 229 | −10 % | 265 | 272 |
| Protocol Buffers | create | 624 | 557 | −11 % | 652 | 649 |
| Protocol Buffers | list | 464 | 441 | −5 % | 405 | 405 |
| Protocol Buffers | get | 256 | 230 | −10 % | 302 | 303 |

With 8 simultaneous calls, durations inside the C++ server change by −6 to +4 %.

Round trips to PostgreSQL per call (TCP segments sent by the server to PostgreSQL, `ss` `data_segs_out`, during a REST test suite with one call at a time):

| | create | list | get |
|---|---:|---:|---:|
| Java | 4.00 | 1.02 | 2.97 |
| C++, AnCH before | 5.96 | 1.07 | 3.03 |
| C++, AnCH after | 3.97 | 1.03 | 2.96 |

## C++ server configuration fix

At the end of each test suite, the client deletes the customers and the server runs the statements of its `vacuum` option, as the Java server does: `VACUUM FULL ANALYZE` of the `customer`, `address` and `phone` tables. In the INI configuration of the C++ server, an unescaped `;` starts a comment in a value: the C++ server only ran the first statement, `address` and `phone` were never vacuumed by it. Their dead rows accumulated during the C++ test suites, and `get` reads these tables by sequential scans (there is no index on `customer_id`): its duration grew during a campaign. The separators are now escaped (`\;`) in `conf/wsbench-postgresql.ini` and `conf/wsbench-mysql.ini` of webservices-bench-cpp.

A first campaign of the same day, with the same versions, still had the defect: C++ `get` took 248, 399 then 441 µs inside the server in its 3 REST runs with one call, when Java stayed at 274 to 286 µs. With the fix, the C++ `get` duration inside the server is 41 to 54 % lower, the PostgreSQL CPU per call of the C++ stack 19 to 33 % lower and the C++ throughput 4 to 13 % higher (both AnCH versions), while the Java throughput changed by −1 to −5 % between both campaigns.

Every previous C++ result on PostgreSQL (this page before 2026-12-20, desktop campaigns) was measured with this defect: they overestimate the C++ `get` duration and the PostgreSQL CPU of the C++ stack, and underestimate its throughput, more after many C++ test suites in a row.

## Where AnCH can improve

A `perf` profile of the C++ server with 8 simultaneous calls (user space, without call graph: samples are assigned to the method being called with the calls timestamps) gives these leads:

- **Customers list.** It takes 65 % of the server's user space CPU in REST and 70 % in Thrift and Protocol Buffers, while it is a third of the calls (creation 22 to 26 %, details 7 to 9 %: these methods mostly wait for PostgreSQL). With one call at a time, it is the only method where the C++ server is slower than Java, in Thrift and Protocol Buffers. In REST, reading the rows takes about 40 % of the list samples: libpq (14 %), the server's row mapping function with inlined AnCH code (13 %), the PostgreSQL driver of anch-sql (9 %, `PostgreSQLResultSet::readString`: 4.5 %), anch-sql (6 %). About half of the mapping function's samples move the customers already read each time the result vector grows (304-byte `Customer`): if the result set gave its number of rows (known by the PostgreSQL driver), the vector could be reserved. JSON writing takes 13 % of the list samples (`PrimitiveMapper<std::string>::serializeValue`: 8 %), libc (copies, allocations) 22 %.
- **Thrift.** Thrift encoding takes 19 % of the list samples. The codec calls the generated `write(TProtocol*)`: one virtual call per value (`TVirtualProtocol`) to the compact protocol over `TMemoryBuffer`. With code generated by the Thrift `templates` option, the codec could write through the concrete protocol, without virtual calls (gain to measure).
- **Protocol Buffers.** In the list, libc takes 33 % of the samples (copies, allocations and frees of the 1001 messages), UTF-8 checks of the `string` fields 6 % (libutf8_validity) and string copies into the messages 2.5 % (`ArenaStringPtr::Set`). The server's mapping copies each string of its `Customer` into the message: moving them, and protobuf arenas, would remove most of these copies and allocations.
- **Customer details.** `get` reads a customer, its address and its phones with 3 queries, one round trip each, as Java. Sending them together (libpq pipeline mode, as batches since anch-framework#84) would save 2 round trips per call: a gain beyond Java, no longer a gap to close (the gap measured before came from the configuration defect).
- **Concurrency.** The C++ server's CPU per call grows with simultaneous calls (from 208 to 293 ms per 1000 calls in REST, from 240 to 386 in Protocol Buffers). The profile of the previous campaign (with call graphs) showed the same number of instructions per call with 1 and 8 simultaneous calls, and no lock contention (locks were 3 to 6 % of samples at both levels): the processor executes fewer instructions per cycle (−33 %) when the server, the client and PostgreSQL share the 6 cores. Fewer allocations and copies are the lever, not locking, in the client as in the server: every processor cycle saved in either one raises the throughput.

## All results

| Protocol | Calls | Stack | Calls/s (median) | Slowest – fastest run | Server CPU (ms/1000 calls) | Client CPU (ms/1000 calls) | PostgreSQL CPU (ms/1000 calls) | Server peak RSS (MB) | Client peak RSS (MB) | Client CPU incl. start (s) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rest | 1 | C++ | 1 540 | 1 535 – 1 550 | 208 | 193 | 194 | 34 | 24 | 0.6 |
| rest | 1 | Java (manual) | 1 065 | 982 – 1 081 | 357 | 1 132 | 243 | 771 | 277 | 8.2 |
| rest | 1 | Java (MapStruct) | 1 084 | 999 – 1 088 | 323 | 1 073 | 241 | 791 | 271 | 8.2 |
| rest | 4 | C++ | 5 261 | 4 992 – 5 289 | 227 | 186 | 219 | 34 | 25 | 0.6 |
| rest | 4 | Java (manual) | 3 052 | 2 568 – 3 155 | 405 | 1 395 | 299 | 771 | 268 | 9.4 |
| rest | 4 | Java (MapStruct) | 3 032 | 2 964 – 3 078 | 418 | 1 387 | 316 | 791 | 271 | 9.3 |
| rest | 8 | C++ | 7 799 | 7 677 – 7 920 | 293 | 280 | 271 | 34 | 27 | 0.9 |
| rest | 8 | Java (manual) | 3 750 | 3 452 – 3 866 | 466 | 1 648 | 334 | 771 | 384 | 9.9 |
| rest | 8 | Java (MapStruct) | 3 814 | 3 812 – 3 839 | 458 | 1 592 | 337 | 787 | 344 | 10.2 |
| thrift | 1 | C++ | 1 425 | 1 422 – 1 436 | 246 | 189 | 194 | 35 | 24 | 0.6 |
| thrift | 1 | Java (manual) | 1 294 | 1 277 – 1 301 | 334 | 572 | 235 | 771 | 270 | 6.9 |
| thrift | 1 | Java (MapStruct) | 1 300 | 1 152 – 1 308 | 336 | 572 | 236 | 788 | 259 | 6.8 |
| thrift | 4 | C++ | 4 584 | 4 570 – 4 620 | 286 | 226 | 225 | 35 | 25 | 0.7 |
| thrift | 4 | Java (manual) | 3 720 | 3 655 – 3 867 | 396 | 783 | 250 | 767 | 429 | 7.5 |
| thrift | 4 | Java (MapStruct) | 3 830 | 3 516 – 3 915 | 397 | 764 | 251 | 788 | 421 | 7.4 |
| thrift | 8 | C++ | 7 186 | 7 161 – 7 255 | 361 | 286 | 267 | 35 | 29 | 0.9 |
| thrift | 8 | Java (manual) | 4 790 | 4 697 – 4 802 | 438 | 904 | 308 | 768 | 424 | 7.9 |
| thrift | 8 | Java (MapStruct) | 4 728 | 4 659 – 4 817 | 433 | 925 | 292 | 788 | 431 | 7.9 |
| protobuf | 1 | C++ | 1 591 | 1 571 – 1 598 | 240 | 133 | 193 | 35 | 24 | 0.4 |
| protobuf | 1 | Java (manual) | 1 167 | 1 131 – 1 172 | 286 | 1 022 | 240 | 768 | 431 | 7.9 |
| protobuf | 1 | Java (MapStruct) | 1 169 | 1 155 – 1 174 | 285 | 1 011 | 240 | 784 | 434 | 7.9 |
| protobuf | 4 | C++ | 4 930 | 4 816 – 5 043 | 305 | 158 | 219 | 35 | 25 | 0.5 |
| protobuf | 4 | Java (manual) | 3 138 | 3 116 – 3 175 | 391 | 1 322 | 295 | 766 | 429 | 9.2 |
| protobuf | 4 | Java (MapStruct) | 3 167 | 3 128 – 3 198 | 377 | 1 343 | 283 | 784 | 436 | 9.4 |
| protobuf | 8 | C++ | 7 835 | 7 818 – 7 918 | 386 | 200 | 263 | 36 | 28 | 0.6 |
| protobuf | 8 | Java (manual) | 3 949 | 3 912 – 4 110 | 419 | 1 379 | 336 | 766 | 432 | 9.3 |
| protobuf | 8 | Java (MapStruct) | 4 095 | 4 064 – 4 135 | 407 | 1 348 | 326 | 784 | 428 | 9.2 |

Per method durations (mean, median and 95th percentile, medians of the runs) are in [latencies.csv](benchmarks/java-vs-cpp/data/latencies.csv), the C++ results with AnCH before its performance work in [data-laptop-f504d3a9](benchmarks/java-vs-cpp/data-laptop-f504d3a9).

## Method and limits

- **Machine:** AMD Ryzen 5 5600H (6 cores, 12 threads), 14 GB of RAM, Arch Linux (kernel 7.3.9, `powersave` governor, `balanced` power profile, on AC), PostgreSQL 18.7, OpenJDK 27.0.1.1. Servers, clients and PostgreSQL run on the same machine.
- **Versions:** webservices-bench c142079 (Java server unchanged since 5e1fa65), webservices-bench-client 9ab3c81, webservices-bench-cpp 1160c4c with the escaped `vacuum` separators, webservices-bench-client-cpp cf3b54e, anch-framework 0f3d2b71 (after [#84](https://github.com/vlachenal/anch-framework/pull/84)) and f504d3a9 (before). C++ built in Release (GCC 16.2.1, `-O3`), nginx 1.30.6, Java server with logs in INFO and no JVM option.
- **C++ server:** one nginx worker, AnCH thread pool of 16 threads. It only has a native mapping, tested as `manual`.
- **Order:** the Java server runs first: warm-up, then 3 repetitions (the order of the mappers alternates). The C++ stack then runs 3 repetitions; in each one, both AnCH versions run one after the other (their order alternates), each with its own nginx start and warm-up.
- **Warm-up:** each server runs one test suite per protocol (and per mapper in Java) with 4 simultaneous calls before the measures; these suites are not counted.
- **Monitoring:** `/proc` is read every 20 ms for CPU ticks, every 200 ms for the processes list and resident memory. CPU of a test suite is interpolated at its first and last call, using `CLOCK_MONOTONIC` like the call timestamps (Java `System.nanoTime()`, C++ `steady_clock`): work done just before or after the calls (customers deletion, statistics upload) is not counted. The last column of the table is the whole client execution, JVM start included.
- **Profile:** `perf record -e cycles:u -F 1999 -k mono` on the nginx worker during 4 test suites per protocol with 8 simultaneous calls (`kernel.perf_event_paranoid` = 2: user space only, without call graph); samples are assigned to the methods with the calls timestamps.
- **PostgreSQL memory** is not measured: its processes belong to another user.
- **Variation:** C++ runs stay within 3 % of the median throughput, except one REST run with 4 calls for each AnCH version (−5 and −6 %); Java runs within 4 %, with a few slower runs (−8 to −16 %: REST, and Thrift with 1 and 4 calls). Suites with 4 and 8 simultaneous calls last 0.4 to 1 s: the C++ client CPU of a run deviates by up to 25 % from the median, the PostgreSQL CPU by up to 15 % (4 % at most with one call). Between two campaigns of the same day with the same versions, the Java throughput moved by 1 to 5 %: compare ratios measured in the same campaign, not absolute figures from one campaign to another.
- **Previous campaign:** the previous version of this page (2026-12-12, AnCH e2d944a8, raw data in [run-20261212d](benchmarks/java-vs-cpp/run-20261212d)) was measured with the C++ configuration defect.

## Reproduce

Scripts and data are in [benchmarks/java-vs-cpp](benchmarks/java-vs-cpp):

1. Build the four projects (Gradle `bootJar` for Java, CMake Release for C++: `build/` for webservices-bench-cpp, `build-release/` for webservices-bench-client-cpp) and nginx with the AnCH REST module; create the PostgreSQL database (`sql/customer.sql`).
2. Run the campaign: `WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> WSBENCH_OUT=run python3 bench.py` (`WSBENCH_REPEAT` runs per configuration, 3 by default). It writes `run/results.json`, `run/idle.json` and `run/samples/*.csv`.
3. Extract calls from PostgreSQL: `psql -h localhost -U apibenchmark apibenchmark -v tag=<tag> -f calls.sql > run/calls.csv` and the same with `windows.sql > run/windows.csv` (the tag is printed by `bench.py`, `cmp-YYYYMMDD` by default: set `WSBENCH_TAG` for a second campaign on the same day, the extraction would mix both otherwise).
4. Build the data and the charts: `python3 report_data.py run <tag>` then `python3 make_charts.py`.

To compare AnCH versions, build webservices-bench-cpp and webservices-bench-client-cpp against each version, in one folder of projects per version (the nginx module does not use AnCH libraries: one nginx for all), then run `WSBENCH_VERSIONS='<name>:<projects folder>:<AnCH prefix>,...' WSBENCH_PROJECTS=<folder of the Java projects> NGINX_PREFIX=<nginx prefix> WSBENCH_OUT=run python3 bench_versions.py`: Java runs as with `bench.py`, then each repetition runs every AnCH version (order alternated). The first version writes `run` with the `WSBENCH_TAG` tag, every other one `run-<name>` with the tag `<name>-YYYYMMDD` (or the one given after its prefix). Extract each folder with its tag, build its data with `WSBENCH_REPORT=<report> python3 report_data.py run-<name> <tag>` (`data-<report>/`), and draw the comparison with `python3 compare_charts.py <before report> <after report> <charts name> <before label> <after label>` (an empty report name reads `data/`).

Raw data of this campaign are in [run-20261220b](benchmarks/java-vs-cpp/run-20261220b) (Java and AnCH 0f3d2b71) and [run-20261220b-f504d3a9](benchmarks/java-vs-cpp/run-20261220b-f504d3a9), those of the first campaign of the day, with the configuration defect, in [run-20261220](benchmarks/java-vs-cpp/run-20261220) and [run-20261220-f504d3a9](benchmarks/java-vs-cpp/run-20261220-f504d3a9), those of the REST check with 8 calls in [run-20261220c](benchmarks/java-vs-cpp/run-20261220c) and [run-20261220c-f504d3a9](benchmarks/java-vs-cpp/run-20261220c-f504d3a9).
