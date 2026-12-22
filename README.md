[![CI](https://github.com/vlachenal/webservices-bench/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/vlachenal/webservices-bench/actions/workflows/ci.yml) [![Maintainability](https://api.codeclimate.com/v1/badges/d7b5e8f8a73d8eba8aa5/maintainability)](https://codeclimate.com/github/vlachenal/webservices-bench/maintainability)

# webservices-bench
Project to test and compare different webservices

I make a reactive adaptation for RESTful webservice part which can be found at this URL [webservices-reactive-bench project](https://github.com/vlachenal/webservices-reactive-bench)

## Synopsis
I have been asked my wishes for the technical base components by the company in which I am working.

Apart from my wishes, the structural proposals were :
 - switch from Thrift services to REST services
 - switch from Tomcat/Guice to Tomcat/spring-boot
 - switch from Ant/Ivy to Maven

For the department of the enterprise in which I work, the structural proposals for which I voted for are:
 - switch from Subversion to GIT because we have a lot of feature requests on the same time: requests may not have be released on the same time and SVN branches merges are painfully.

This project aims to test these solutions on server side.

I have done these projects on my free time ; that's why they are published under Do What the Fuck You Want to Public License: you can reuse them as you want. I don't care about it.

Feel free to fork (and make pull request) to complete and/or fix my tests.

### Differences between implementations

Although I tried to have the same implementation between the different protocols, there are several notable differences:
 - headers:
     - RESTful service uses HTTP headers
     - Thrift service uses header structure in request
     - SOAP service uses SOAP headers
 - dates:
     - RESTful service uses Date which are serialize as java.util.String
     - Thrift service uses i64 which is translated into long
     - SOAP service uses xsd:date which is translated into XMLGregorianCalendar and serialize as java.util.String

## Maven
When I began my integration tests, I began to write the pom.xml. I found it too complex and too verbose.

So I decided to test Gradle which is almost perfect from my point of view.

## Spring-boot
When spring-boot has been proposed as Guice remplacement, I thought : "Burp .. Ugly XML descriptor files again ..."

I though about former Spring Framework.

When I began my tests, I was immediately convinced that sping-boot will be good for our usage.

### Advantages
Spring-boot is very easy framework to use.

### Disadvantages
Spring-boot does magic so it may be difficult to parameterize it for specific usage. It happened during my tests for Thrift servlet declarations ("bean" names are deduced from class ... so they override each other if you don't set them) but ~~Google~~ [Qwant](https://www.qwant.com/) is your friend.

## RESTful
I will not introduced RESTful web services. You can find informations all over web.

I just will expose what I thought before I began my tests.

### Advantages
RESTful web services use every HTTP verbs. Which is very elegant from my point of view.

RESTful web services which use JSON structures are directly compatible with web client side application.

### Disadvantages
JSON structure (it is even more relevant if you decide to use XML) is not a compact structure like Thrift TCompactProtocol. It will induce overhead on network, serialization and deserialization.

If you use JSON format for RESTful web services, you will not have structure control like in SOAP, Thrift, Protocol Buffers, ...


## Thrift
Thrift is a protocol originally developped by Facebook which has been given to Apache Foundation.

### Advantages
Thrift is independent from programming language. The compiler will generate source code for almost every language ... which is not relevant for the company in which I work because we always use Java.

Unlike CORBA, Thrift provides a ready to use library.

Thrift provides several (de)serialization formats.

Thrift provides several network protocols.

### Disadvantages
Thrift has not been really adopted. Large majority of companies uses RESTful or SOAP services.

Thrift is not designed for client side communication.


## Protocol Buffers
Protocol Buffers is a protocol developped and maintained by Google.

### Advantages
Like Thrift Protocol Buffers is independent from programming language. The compiler will generate source code for almost every language ... which is not relevant for the company in which I work because we always use Java.

Unlike CORBA, Protocol Buffers provides a ready to use library.

Protocol Buffers provides several JSON and its own (de)serialization formats.

### Disadvantages
Protocol Buffers has not been really adopted. Large majority of companies uses RESTful or SOAP services.

Protocol Buffers is not designed for client side communication.

Due to its message object structures, Protocol Buffers is not suitable for mapping libraries (I gave up for MapStruct and not test for Dozer). Manual mapping has an development overhead because setting null value will throw NPE and getting value will provide default value if not defined (empty for java.util.String for example).

Protocol Buffers implementation is, for now, a RESTful API. Messages are serialized in HTTP bodies.


## Reactive webservice with spring-webflux
Reactive programming aims to change programming concept using non-blocking API.

### Advantages
By design, reactive programming should have better performances than classic sequential programming.

When data are declared as flux, they can be treated in the same time they are consumed. So the memory consumption should be better than if data are retrieved as list.

### Disadvantages
Reactive programming have to be taken into account while architecturing the webservice. Changing from blocking implementation to reactive could be painfull.


## Mapping
As project will test several protocols, it is relevant to test several mapping technologies ...

### Manual mapping
Manual mapping can induce an overload of work but it permits to have a clear way of what is done.

### Dozer
As long as mapping is trivial, Dozer is the easier to use. It will map the structures silently without any configuration.

For complex mapping, it is not friendly. Its API is not easy to use.

Dozer will resolve mapping on runtime by introspection: it will certainly induce overhead.

### MapStruct
MapStruct is easy to use: you just have to declare mapping interface for basic mapping.

For complex mapping, you just have to declare implementation in another class and reference it in mapper interface.

MapStruct will generate implementation on compile time and it is closed to what you could done if you map structures manually ... so I don't think there will be any overhead.

## Results
You can consult results for my laptop configuration (Laptop Core i7-4510U, RAM 8GB, SSD, Tomcat 8 with bootRun task in Eclipse) [here](https://github.com/vlachenal/webservices-bench/blob/master/results.md).

You can consult results for my desktop configuration (Desktop Core i7 920, RAM 24GB, SSD, Tomcat 8.5 with APR) [here](https://github.com/vlachenal/webservices-bench/blob/master/results-desktop.md). Protocol Buffers results are only relevant for manual mapping: MapStruct and Dozer mappers have not been implemented (and throws exceptions).

You can consult the comparison between this server and its C++ implementation ([webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp), on PostgreSQL, with CPU and memory monitoring) [here](results-java-vs-cpp.md) (laptop, AMD Ryzen 5 5600H) and [here](results-java-vs-cpp-desktop.md) (desktop, AMD Ryzen 7 7800X3D), up to 64 simultaneous calls [here](results-java-vs-cpp-desktop-scale.md). The gain of the AnCH SQL and JSON optimizations on the C++ server is measured [here](results-cpp-anch-optimizations-desktop.md). The full comparison after the AnCH performance work is [here](results-java-vs-cpp-desktop-full.md). With more SQL connections than simultaneous calls (pools of 80 connections) [here](results-java-vs-cpp-desktop-pool80.md).

Latest desktop results (2026-12-20, AnCH after its performance work), calls/s C++ / best Java mapping:

| Protocol | 1 simultaneous call | 8 simultaneous calls | 16 simultaneous calls | 64 simultaneous calls |
|---|---:|---:|---:|---:|
| REST (JSON) | 2 069 / 1 404 (×1.47) | 12 054 / 6 309 (×1.91) | 18 232 / 6 965 (×2.62) | 17 760 / 7 012 (×2.53) |
| Thrift | 1 809 / 1 590 (×1.14) | 11 178 / 7 177 (×1.56) | 16 083 / 8 564 (×1.88) | 16 923 / 9 025 (×1.88) |
| Protocol Buffers | 1 859 / 1 516 (×1.23) | 10 959 / 6 506 (×1.68) | 16 081 / 7 375 (×2.18) | 15 636 / 7 522 (×2.08) |

The Java server needs 995 to 1 003 MB of memory (40 to 42 MB for the C++ server) and 201 to 289 ms of CPU per 1000 calls (140 to 217 ms); the Java client 436 to 1 476 ms per 1000 calls (86 to 250 ms). With pools of 80 SQL connections, the Java stack does not change, the C++ stack reaches 20 277 calls/s in REST with 64 simultaneous calls (×2.94).

## Conclusions

### Server
On server side, spring-boot is really easy to use. It fulfills perfectly web services development needs.

I personally will not use Maven but Gradle: its syntax is more compact and human readable.

### Client
On client side, spring-boot offers a good way to make a batch application through the 'bootJar' task.

However, I will prefer Apache CXF for REST and SOAP clients. I find it more intuitive.

### Performances
Don't use SOAP and don't use Dozer.

SOAP has an really heavy overhead for serialization and deserialization.
When I have implemented Protocol Buffers webservice, tests did not run anymore while running server side from Eclipse/bootRun on my laptop due to insufficient memory ... and when I monitored processus on my deskstop, I saw that SOAP test runs have an heavy memory overload (+1.5GB on server ...). So I don't know if Spring/SOAP protocol implementation has flaws compared to others but I suggest to not use Spring/SOAP + service/client (either for performance and memory usage).

~~Protocol Buffers with RESTful API has poor performance comparing to RESTful/JSON API. Surprisingly, the number of simultaneous calls does not improve response time from 3 calls and above.~~
JSON serialization is done with pretty print format which has no interest ...
I didn't see that Spring Boot already had RESTful/Protocol Buffers integration. It works better than mine and have the same performance than JSON RESTful service.
Due to Protocol Buffers generated classes, automatic mapping is pretty impossible (and I wouldn't spend time on that).
So I recommend not to use it since performances are not better than a classic RESTful API.

Overhead with Dozer is significant enough not to use it.

According to operation, REST service has little overhead comparing to Thrift ... so you can choose one or the other according what you want to do (Thrift will offer structure control but is not used by many ; REST is ready to use on client side ...).
Tests are not finished since I have to launch tests on Tomcat with native network library and compression. So conclusion may changed.

For mapping, I will use MapStruct because it has no overhead compared to manual mapping and the library is easy to use.

## TODO
By priority order:
 - ~~Publish client side benchmark test~~ => [webservices-bench-client project](https://github.com/vlachenal/webservices-bench-client)
 - ~~Publish results~~
 - ~~SOAP web service~~
 - ~~Implements Dozer mapping~~
 - ~~Implements MapStruct mapping~~
 - ~~Protocol Buffers RESTful API~~
 - ~~Find a way to use Dozer and MapStruct with Protocol Buffers' messages~~
 - Protocol Buffers with gRPC ... or not
 - Nginx + PHP + Slim + Thrift
 - ~~unrelevant AnCH Framework SQL + Thrift tests ...~~ => [webservices-bench-cpp](https://github.com/vlachenal/webservices-bench-cpp) && [webservices-bench-client-cpp](https://github.com/vlachenal/webservices-bench-client-cpp)
 - ~~Reactive RESTful webservice~~ => [webservices-reactive-bench project](https://github.com/vlachenal/webservices-reactive-bench)
