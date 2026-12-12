# Java vs C++ on PostgreSQL: desktop, up to 64 simultaneous calls

The [desktop campaign](results-java-vs-cpp-desktop.md) stopped at 8 simultaneous calls, where neither stack was saturated. This campaign runs the same comparison on the same desktop (AMD Ryzen 7 7800X3D, 8 cores, 16 threads) with 1, 4, 8, 12, 16, 24, 32, 48 and 64 simultaneous calls, to find where each stack stops scaling.

| | Server | Client |
|---|---|---|
| **Java** | [webservices-bench](https://github.com/vlachenal/webservices-bench) (Spring Boot, manual or MapStruct mapping) | [webservices-bench-client](https://github.com/vlachenal/webservices-bench-client) |
| **C++** | [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) ([AnCH framework](https://github.com/vlachenal/anch-framework) nginx module, native mapping) | [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp) (AnCH REST client, curl) |

Each test suite creates 1001 customers, lists the customers 1001 times and reads each customer's details: 3003 calls. Protocols are REST (JSON), Thrift (compact protocol over HTTP) and Protocol Buffers (over REST). Each of the 81 configurations runs 3 times: 243 test suites, 729 729 calls, no error. Figures are the medians of the 3 runs.

## Summary

- **Both stacks reach a plateau at 16 to 24 simultaneous calls.** Beyond, more calls only add waiting time: throughput stays flat up to 64 calls, and goes down slightly for C++ in Thrift and Protocol Buffers at 64 calls.
- **Plateau throughput:** the C++ stack handles 14 600 calls/s in REST, 13 700 in Protocol Buffers and 12 700 in Thrift. The Java stack handles 7 000 calls/s in REST, 7 650 in Protocol Buffers and 9 400 in Thrift.
- **C++ advantage at the plateau:** ×2.0 to ×2.1 in REST, ×1.7 to ×1.8 in Protocol Buffers, ×1.3 to ×1.4 in Thrift. Thrift is the protocol where Java scales best: it keeps gaining slowly up to 64 calls.
- **No error up to 64 calls**, but the tail latency differs: with 64 calls, the 95th percentile of a call stays under 9.4 ms in C++, while Java reaches 14 to 59 ms for customer creation and list.
- **CPU at the plateau:** the Java client is the largest consumer: 6.3 to 10 cores, against 2.6 to 3.3 for the C++ client. The C++ server uses only 3 to 3.5 cores while it has 16 handler threads: it is not limited by CPU (see [Where the plateau comes from](#where-the-plateau-comes-from)).
- **Memory does not grow with load:** the C++ server stays at 39 to 41 MB, the Java server at 1 025 to 1 043 MB.

## Throughput

![Throughput by number of simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-scale/throughput.svg)

Calls per second, C++ / best Java mapping (ratio):

| Protocol | 1 | 4 | 8 | 12 | 16 | 24 | 32 | 48 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REST (JSON) | 1 605 / 1 382 (×1.16) | 5 317 / 4 184 (×1.27) | 9 948 / 6 046 (×1.65) | 12 922 / 6 857 (×1.88) | 13 437 / 6 996 (×1.92) | 14 287 / 7 002 (×2.04) | 14 625 / 6 943 (×2.11) | 14 354 / 6 810 (×2.11) | 14 557 / 6 874 (×2.12) |
| Thrift | 1 364 / 1 557 (×0.88) | 4 860 / 4 832 (×1.01) | 8 632 / 7 080 (×1.22) | 11 202 / 7 992 (×1.40) | 11 921 / 8 523 (×1.40) | 12 221 / 9 249 (×1.32) | 12 695 / 9 105 (×1.39) | 12 356 / 9 183 (×1.35) | 12 033 / 9 384 (×1.28) |
| Protocol Buffers | 1 326 / 1 472 (×0.90) | 4 837 / 4 410 (×1.10) | 9 069 / 6 377 (×1.42) | 11 891 / 7 122 (×1.67) | 13 220 / 7 344 (×1.80) | 13 338 / 7 558 (×1.76) | 13 712 / 7 653 (×1.79) | 13 427 / 7 625 (×1.76) | 12 651 / 7 417 (×1.71) |

Throughput is 3003 calls divided by the time between the first call's start and the last call's end. From 12 simultaneous calls, a C++ test suite lasts only 0.2 to 0.25 s (0.33 to 0.46 s in Java): the C++ throughput varies by ±5 to 14 % between runs (±0.1 to 7 % in Java), so differences under 10 % between two C++ points are not significant. The slight C++ decrease at 64 calls in Thrift and Protocol Buffers is within this variation.

## Call duration

Mean duration of a call, as seen by the client: the dark part is measured inside the server, the light part is everything else (client, network, HTTP layer, and waiting before the handler runs).

![Mean call duration, 1 simultaneous call](benchmarks/java-vs-cpp/charts-desktop-scale/latency-1.svg)

![Mean call duration, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-scale/latency-8.svg)

![Mean call duration, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-scale/latency-64.svg)

With 64 simultaneous calls (Java manual mapping, µs):

| Protocol | Method | C++ mean | C++ p95 | C++ in server | Java mean | Java p95 | Java in server |
|---|---|---:|---:|---:|---:|---:|---:|
| REST | create | 3 719 | 4 177 | 918 | 9 248 | 28 629 | 1 560 |
| REST | list | 5 711 | 7 525 | 659 | 12 773 | 21 821 | 1 082 |
| REST | get | 3 005 | 3 703 | 755 | 4 980 | 6 755 | 684 |
| Thrift | create | 3 995 | 6 127 | 1 000 | 5 606 | 14 022 | 2 816 |
| Thrift | list | 7 140 | 9 339 | 843 | 10 873 | 34 041 | 1 728 |
| Thrift | get | 3 665 | 4 601 | 930 | 3 403 | 12 087 | 878 |
| Protocol Buffers | create | 3 775 | 4 203 | 935 | 10 508 | 58 803 | 1 444 |
| Protocol Buffers | list | 6 441 | 8 579 | 851 | 10 404 | 15 734 | 974 |
| Protocol Buffers | get | 3 403 | 4 159 | 863 | 4 398 | 5 971 | 639 |

Most of a call's duration is spent outside the server's measure (three quarters or more in C++, half or more in Java): calls wait in a queue (nginx thread pool in C++, Tomcat and connection pool in Java). The C++ stack keeps a regular service: its 95th percentile stays within 1.6 times its mean, when the Java one reaches 2.5 to 5.6 times its mean for customer creation.

## CPU

CPU time (user + system) of each process group between the first and the last call, for 1000 calls.

![CPU time per 1000 calls, 1 call at a time](benchmarks/java-vs-cpp/charts-desktop-scale/cpu-1.svg)

![CPU time per 1000 calls, 8 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-scale/cpu-8.svg)

![CPU time per 1000 calls, 64 simultaneous calls](benchmarks/java-vs-cpp/charts-desktop-scale/cpu-64.svg)

CPU used during the calls from 16 simultaneous calls (100 % = one hardware thread, 1 600 % for the machine):

| Stack | Server | Client | PostgreSQL |
|---|---:|---:|---:|
| C++ | 304 – 347 % | 259 – 326 % | 399 – 503 % |
| Java (both mappings) | 193 – 275 % | 630 – 1 006 % | 153 – 222 % |

The CPU per call of each process stays about constant from 16 calls: the extra calls only wait.

## Where the plateau comes from

The figures point to different limits for both stacks. They are leads, not measures: no profile was recorded during this campaign.

- **Java:** the Java client uses 6.3 to 10 hardware threads at the plateau, the Java server 1.9 to 2.75. Server, client and PostgreSQL share the machine: the Java stack's plateau is partly its client's. Its server also waits for the 25 connections of the Hikari pool from 25 simultaneous calls.
- **C++:** the whole stack uses 10 to 11 hardware threads out of 16, and its server only 3 to 3.5 while 16 handler threads are available. Its limit is not the CPU: the single nginx worker, whose event loop reads and writes every request, and PostgreSQL, which uses 4 to 5 hardware threads and more CPU per call than with the Java server (300 to 370 ms per 1000 calls against 200 to 255), are the first candidates. A `perf` profile of the nginx worker and the PostgreSQL statistics would tell.

## Memory

![Peak resident memory](benchmarks/java-vs-cpp/charts-desktop-scale/memory.svg)

The C++ client needs 23 to 47 MB (one connection per simultaneous call), the Java client 381 to 589 MB.

## All results

| Protocol | Calls | Stack | Calls/s (median) | Slowest – fastest run | Server CPU (ms/1000 calls) | Client CPU (ms/1000 calls) | PostgreSQL CPU (ms/1000 calls) | Server peak RSS (MB) | Client peak RSS (MB) | Client CPU incl. start (s) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rest | 1 | C++ | 1 605 | 1 417 – 1 608 | 186 | 107 | 212 | 40 | 23 | 0.3 |
| rest | 1 | Java (manual) | 1 371 | 1 363 – 1 375 | 226 | 757 | 160 | 1 028 | 399 | 6.2 |
| rest | 1 | Java (MapStruct) | 1 382 | 1 377 – 1 389 | 230 | 782 | 180 | 1 043 | 381 | 6.3 |
| rest | 4 | C++ | 5 317 | 4 931 – 5 579 | 186 | 167 | 227 | 40 | 25 | 0.5 |
| rest | 4 | Java (manual) | 4 081 | 4 064 – 4 275 | 267 | 1 137 | 193 | 1 028 | 394 | 7.4 |
| rest | 4 | Java (MapStruct) | 4 184 | 4 152 – 4 231 | 262 | 1 160 | 176 | 1 043 | 393 | 7.4 |
| rest | 8 | C++ | 9 948 | 8 324 – 10 846 | 211 | 151 | 243 | 40 | 30 | 0.5 |
| rest | 8 | Java (manual) | 5 918 | 5 863 – 5 961 | 301 | 1 266 | 219 | 1 028 | 408 | 7.9 |
| rest | 8 | Java (MapStruct) | 6 046 | 5 790 – 6 236 | 291 | 1 276 | 230 | 1 043 | 384 | 7.9 |
| rest | 12 | C++ | 12 922 | 11 249 – 13 828 | 224 | 174 | 293 | 40 | 28 | 0.5 |
| rest | 12 | Java (manual) | 6 485 | 6 482 – 6 529 | 299 | 1 339 | 241 | 1 028 | 417 | 8.1 |
| rest | 12 | Java (MapStruct) | 6 857 | 6 767 – 6 991 | 290 | 1 267 | 233 | 1 043 | 398 | 8.1 |
| rest | 16 | C++ | 13 437 | 12 501 – 15 188 | 226 | 176 | 307 | 39 | 30 | 0.6 |
| rest | 16 | Java (manual) | 6 799 | 6 636 – 6 851 | 340 | 1 347 | 223 | 1 028 | 425 | 8.1 |
| rest | 16 | Java (MapStruct) | 6 996 | 6 948 – 7 494 | 293 | 1 331 | 226 | 1 043 | 387 | 8.1 |
| rest | 24 | C++ | 14 287 | 12 334 – 15 567 | 226 | 209 | 299 | 39 | 34 | 0.6 |
| rest | 24 | Java (manual) | 6 862 | 6 764 – 6 933 | 300 | 1 435 | 255 | 1 028 | 419 | 8.4 |
| rest | 24 | Java (MapStruct) | 7 002 | 6 985 – 7 150 | 294 | 1 396 | 245 | 1 037 | 406 | 8.2 |
| rest | 32 | C++ | 14 625 | 12 900 – 16 046 | 224 | 199 | 316 | 39 | 35 | 0.6 |
| rest | 32 | Java (manual) | 6 684 | 6 649 – 6 773 | 301 | 1 486 | 235 | 1 028 | 428 | 8.5 |
| rest | 32 | Java (MapStruct) | 6 943 | 6 690 – 6 979 | 293 | 1 447 | 237 | 1 037 | 400 | 8.4 |
| rest | 48 | C++ | 14 354 | 12 799 – 14 747 | 222 | 200 | 341 | 39 | 38 | 0.6 |
| rest | 48 | Java (manual) | 6 724 | 6 633 – 6 865 | 299 | 1 432 | 243 | 1 028 | 400 | 8.4 |
| rest | 48 | Java (MapStruct) | 6 810 | 6 632 – 7 082 | 298 | 1 433 | 255 | 1 037 | 394 | 8.5 |
| rest | 64 | C++ | 14 557 | 12 802 – 15 736 | 223 | 203 | 326 | 39 | 47 | 0.6 |
| rest | 64 | Java (manual) | 6 769 | 6 732 – 6 862 | 294 | 1 408 | 250 | 1 028 | 407 | 8.3 |
| rest | 64 | Java (MapStruct) | 6 874 | 6 857 – 7 362 | 293 | 1 417 | 227 | 1 037 | 391 | 8.3 |
| thrift | 1 | C++ | 1 364 | 1 215 – 1 457 | 207 | 150 | 234 | 40 | 23 | 0.5 |
| thrift | 1 | Java (manual) | 1 552 | 1 545 – 1 567 | 234 | 436 | 153 | 1 028 | 412 | 5.3 |
| thrift | 1 | Java (MapStruct) | 1 557 | 1 544 – 1 568 | 235 | 437 | 169 | 1 037 | 401 | 5.4 |
| thrift | 4 | C++ | 4 860 | 4 438 – 5 285 | 208 | 171 | 248 | 40 | 25 | 0.5 |
| thrift | 4 | Java (manual) | 4 776 | 4 603 – 4 883 | 249 | 550 | 170 | 1 028 | 402 | 5.7 |
| thrift | 4 | Java (MapStruct) | 4 832 | 4 478 – 4 877 | 244 | 539 | 176 | 1 037 | 392 | 5.7 |
| thrift | 8 | C++ | 8 632 | 7 929 – 9 547 | 237 | 200 | 278 | 40 | 28 | 0.6 |
| thrift | 8 | Java (manual) | 7 080 | 6 859 – 7 331 | 276 | 649 | 188 | 1 028 | 398 | 6.1 |
| thrift | 8 | Java (MapStruct) | 6 827 | 6 763 – 7 056 | 278 | 656 | 210 | 1 037 | 384 | 6.0 |
| thrift | 12 | C++ | 11 202 | 10 150 – 12 480 | 260 | 225 | 327 | 40 | 31 | 0.7 |
| thrift | 12 | Java (manual) | 7 992 | 7 906 – 8 067 | 285 | 681 | 223 | 1 028 | 467 | 6.1 |
| thrift | 12 | Java (MapStruct) | 7 700 | 7 697 – 7 732 | 283 | 681 | 205 | 1 037 | 393 | 6.2 |
| thrift | 16 | C++ | 11 921 | 10 984 – 13 652 | 262 | 238 | 339 | 40 | 31 | 0.7 |
| thrift | 16 | Java (manual) | 8 469 | 8 247 – 8 488 | 282 | 744 | 208 | 1 028 | 545 | 6.3 |
| thrift | 16 | Java (MapStruct) | 8 523 | 8 302 – 8 656 | 281 | 754 | 227 | 1 037 | 497 | 6.3 |
| thrift | 24 | C++ | 12 221 | 10 642 – 14 027 | 257 | 253 | 343 | 41 | 37 | 0.8 |
| thrift | 24 | Java (manual) | 9 249 | 8 727 – 9 313 | 278 | 795 | 204 | 1 028 | 564 | 6.7 |
| thrift | 24 | Java (MapStruct) | 8 719 | 8 686 – 9 515 | 279 | 757 | 227 | 1 037 | 536 | 6.4 |
| thrift | 32 | C++ | 12 695 | 11 471 – 14 262 | 264 | 258 | 359 | 41 | 37 | 0.8 |
| thrift | 32 | Java (manual) | 9 105 | 8 770 – 9 129 | 285 | 816 | 221 | 1 028 | 529 | 6.6 |
| thrift | 32 | Java (MapStruct) | 9 042 | 8 879 – 9 631 | 279 | 798 | 242 | 1 037 | 541 | 6.6 |
| thrift | 48 | C++ | 12 356 | 11 239 – 14 182 | 260 | 264 | 364 | 41 | 40 | 0.8 |
| thrift | 48 | Java (manual) | 8 960 | 8 697 – 9 371 | 287 | 813 | 248 | 1 028 | 571 | 6.6 |
| thrift | 48 | Java (MapStruct) | 9 183 | 8 747 – 9 697 | 285 | 806 | 227 | 1 029 | 589 | 6.7 |
| thrift | 64 | C++ | 12 033 | 11 253 – 13 301 | 259 | 271 | 372 | 41 | 47 | 0.8 |
| thrift | 64 | Java (manual) | 8 875 | 8 728 – 9 267 | 297 | 891 | 224 | 1 032 | 571 | 6.8 |
| thrift | 64 | Java (MapStruct) | 9 384 | 8 562 – 9 617 | 285 | 875 | 228 | 1 029 | 528 | 6.9 |
| protobuf | 1 | C++ | 1 326 | 1 197 – 1 485 | 200 | 140 | 265 | 41 | 24 | 0.4 |
| protobuf | 1 | Java (manual) | 1 455 | 1 449 – 1 466 | 210 | 728 | 173 | 1 032 | 396 | 6.2 |
| protobuf | 1 | Java (MapStruct) | 1 472 | 1 468 – 1 480 | 206 | 731 | 175 | 1 029 | 402 | 6.1 |
| protobuf | 4 | C++ | 4 837 | 4 469 – 5 567 | 203 | 134 | 304 | 41 | 25 | 0.4 |
| protobuf | 4 | Java (manual) | 4 404 | 4 323 – 4 531 | 235 | 924 | 180 | 1 032 | 402 | 6.7 |
| protobuf | 4 | Java (MapStruct) | 4 410 | 4 401 – 4 413 | 230 | 903 | 189 | 1 029 | 388 | 6.7 |
| protobuf | 8 | C++ | 9 069 | 8 663 – 9 952 | 230 | 154 | 273 | 41 | 27 | 0.5 |
| protobuf | 8 | Java (manual) | 6 377 | 6 353 – 6 390 | 256 | 1 019 | 220 | 1 032 | 403 | 7.1 |
| protobuf | 8 | Java (MapStruct) | 6 342 | 6 161 – 6 370 | 260 | 1 040 | 211 | 1 025 | 397 | 7.2 |
| protobuf | 12 | C++ | 11 891 | 11 453 – 13 165 | 249 | 177 | 315 | 41 | 27 | 0.6 |
| protobuf | 12 | Java (manual) | 7 122 | 7 049 – 7 354 | 258 | 1 036 | 220 | 1 032 | 448 | 7.3 |
| protobuf | 12 | Java (MapStruct) | 7 112 | 6 873 – 7 227 | 262 | 1 075 | 220 | 1 027 | 459 | 7.3 |
| protobuf | 16 | C++ | 13 220 | 11 956 – 14 171 | 250 | 200 | 302 | 41 | 30 | 0.6 |
| protobuf | 16 | Java (manual) | 7 344 | 6 632 – 7 689 | 268 | 1 175 | 243 | 1 032 | 455 | 7.7 |
| protobuf | 16 | Java (MapStruct) | 7 304 | 7 271 – 7 529 | 264 | 1 132 | 231 | 1 027 | 503 | 7.6 |
| protobuf | 24 | C++ | 13 338 | 12 878 – 14 348 | 249 | 207 | 325 | 41 | 34 | 0.6 |
| protobuf | 24 | Java (manual) | 7 525 | 7 488 – 7 546 | 260 | 1 175 | 214 | 1 032 | 518 | 7.6 |
| protobuf | 24 | Java (MapStruct) | 7 558 | 7 543 – 7 737 | 264 | 1 168 | 236 | 1 027 | 506 | 7.5 |
| protobuf | 32 | C++ | 13 712 | 12 802 – 14 248 | 248 | 211 | 358 | 41 | 38 | 0.7 |
| protobuf | 32 | Java (manual) | 7 653 | 7 460 – 7 697 | 264 | 1 156 | 243 | 1 032 | 457 | 7.7 |
| protobuf | 32 | Java (MapStruct) | 7 463 | 7 270 – 7 554 | 264 | 1 209 | 241 | 1 027 | 513 | 7.7 |
| protobuf | 48 | C++ | 13 427 | 12 965 – 14 426 | 245 | 228 | 340 | 41 | 42 | 0.7 |
| protobuf | 48 | Java (manual) | 7 625 | 7 370 – 7 677 | 264 | 1 153 | 238 | 1 032 | 427 | 7.6 |
| protobuf | 48 | Java (MapStruct) | 7 571 | 7 425 – 7 647 | 262 | 1 172 | 235 | 1 027 | 485 | 7.7 |
| protobuf | 64 | C++ | 12 651 | 12 518 – 14 260 | 249 | 228 | 352 | 41 | 44 | 0.7 |
| protobuf | 64 | Java (manual) | 7 297 | 7 207 – 7 668 | 265 | 1 225 | 232 | 1 032 | 470 | 8.0 |
| protobuf | 64 | Java (MapStruct) | 7 417 | 7 227 – 7 464 | 262 | 1 204 | 234 | 1 027 | 437 | 7.7 |

Per method durations (mean, median and 95th percentile, medians of the runs) are in [latencies.csv](benchmarks/java-vs-cpp/data-desktop-scale/latencies.csv).

## Method and limits

- **Machine, versions and builds:** the ones of the [desktop campaign](results-java-vs-cpp-desktop.md#method-and-limits) (AMD Ryzen 7 7800X3D, 61 GB of RAM, PostgreSQL 18.7, OpenJDK 27.0.1, nginx 1.30.9), run half an hour later.
- **Servers configuration unchanged:** C++ server with one nginx worker and a thread pool of 16 threads, 25 PostgreSQL connections at most; Java server with Tomcat defaults (200 threads) and a Hikari pool of 25 connections at most. Beyond 16 (C++) or 25 (both) simultaneous calls, requests wait in these pools: the campaign measures each stack as configured, not its best possible tuning.
- **Warm-up, repetitions and monitoring:** as in the [laptop campaign](results-java-vs-cpp.md#method-and-limits): one warm-up suite per protocol and mapper with 4 simultaneous calls, 3 repetitions spread over the campaign, `/proc` sampled every 20 ms. From 12 simultaneous calls, a C++ suite spans only 10 to 12 samples.
- **Variation between campaigns:** at 1, 4 and 8 simultaneous calls, throughputs moved by −12 to +3 % from the desktop campaign half an hour before. With one call at a time, C++ is now slightly behind Java in Thrift and Protocol Buffers (×0.88 and ×0.90, against ×0.94 and ×1.00): the one-call comparison is within the variation between campaigns. Compare points of the same campaign.

## Reproduce

As for the laptop campaign (see [Reproduce](results-java-vs-cpp.md#reproduce)), with `WSBENCH_NB_CALLS` for the numbers of simultaneous calls and `WSBENCH_CHART_NB` for the call duration and CPU charts:

```sh
WSBENCH_PROJECTS=<folder of the 4 projects> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> \
  WSBENCH_OUT=run-20261212-desktop-scale WSBENCH_TAG=cmp-20261212-desktop-scale \
  WSBENCH_NB_CALLS=1,4,8,12,16,24,32,48,64 python3 bench.py
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop-scale -f calls.sql > run-20261212-desktop-scale/calls.csv
psql -h localhost -U apibenchmark apibenchmark -v tag=cmp-20261212-desktop-scale -f windows.sql > run-20261212-desktop-scale/windows.csv
WSBENCH_REPORT=desktop-scale python3 report_data.py run-20261212-desktop-scale cmp-20261212-desktop-scale
WSBENCH_REPORT=desktop-scale WSBENCH_CHART_NB=1,8,64 python3 make_charts.py
```

Raw data of this campaign are in [run-20261212-desktop-scale](benchmarks/java-vs-cpp/run-20261212-desktop-scale).
