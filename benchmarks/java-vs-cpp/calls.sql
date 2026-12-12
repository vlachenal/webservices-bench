-- psql -v tag=<test suites comment prefix> -f calls.sql > calls.csv
-- Per test suite and method: calls, errors, client / server durations (µs) and step throughput (calls/s)
COPY (
  SELECT s.comment, s.protocol, s.nb_threads, trim(s.mapper) AS mapper, s.server_jvm_vendor AS server, c.method,
         count(*) AS calls,
         count(*) FILTER (WHERE NOT c.ok) AS errors,
         round(avg(c.client_end - c.client_start) / 1000.0, 1) AS client_avg_us,
         round((percentile_cont(0.5) WITHIN GROUP (ORDER BY c.client_end - c.client_start) / 1000.0)::numeric, 1) AS client_p50_us,
         round((percentile_cont(0.95) WITHIN GROUP (ORDER BY c.client_end - c.client_start) / 1000.0)::numeric, 1) AS client_p95_us,
         round(avg(c.server_end - c.server_start) / 1000.0, 1) AS server_avg_us,
         round(count(*) / ((max(c.client_end) - min(c.client_start)) / 1e9), 0) AS throughput
  FROM testsuite s JOIN testcall c ON c.test_suite_id = s.id
  WHERE s.comment LIKE :'tag' || '-%' AND s.comment NOT LIKE '%warmup%'
  GROUP BY 1, 2, 3, 4, 5, 6
  ORDER BY 1, 6
) TO STDOUT WITH CSV HEADER;
