-- psql -v tag=<test suites comment prefix> -f windows.sql > windows.csv
-- Calls window of each test suite: first client start and last client end (CLOCK_MONOTONIC nanoseconds)
COPY (
  SELECT s.comment, min(c.client_start), max(c.client_end)
  FROM testsuite s JOIN testcall c ON c.test_suite_id = s.id
  WHERE s.comment LIKE :'tag' || '-%' AND s.comment NOT LIKE '%warmup%'
  GROUP BY 1
) TO STDOUT WITH CSV;
