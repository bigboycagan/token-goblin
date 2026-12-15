Hi Claude! I would like you to please help me figure out why our nightly import job is failing. Please note that we must not re-run the job against the production database until we know the cause.

Here is the log from last night:

```
2026-12-14 02:00:01,004 INFO  importer: starting batch 1/3 (source=s3://acme-exports/2026-12-14/)
2026-12-14 02:00:01,120 WARN  importer: row 1001 skipped: missing field "customer_id"
2026-12-14 02:00:01,121 WARN  importer: row 1002 skipped: missing field "customer_id"
2026-12-14 02:00:01,122 WARN  importer: row 1003 skipped: missing field "customer_id"
2026-12-14 02:00:01,124 WARN  importer: row 1004 skipped: missing field "customer_id"
2026-12-14 02:00:01,125 WARN  importer: row 1005 skipped: missing field "customer_id"
2026-12-14 02:00:01,127 WARN  importer: row 1006 skipped: missing field "customer_id"
2026-12-14 02:00:01,128 WARN  importer: row 1007 skipped: missing field "customer_id"
2026-12-14 02:00:01,130 WARN  importer: row 1008 skipped: missing field "customer_id"
2026-12-14 02:00:01,131 WARN  importer: row 1009 skipped: missing field "customer_id"
2026-12-14 02:00:01,133 WARN  importer: row 1010 skipped: missing field "customer_id"
2026-12-14 02:00:01,134 WARN  importer: row 1011 skipped: missing field "customer_id"
2026-12-14 02:00:01,136 WARN  importer: row 1012 skipped: missing field "customer_id"
2026-12-14 02:00:02,410 ERROR importer: batch 1/3 aborted: skipped rows (12) exceed threshold (10)
2026-12-14 02:00:02,411 ERROR importer: exit code 3
```

The schema changed last week: the export now calls the column "customerId" instead of "customer_id". In order to fix it, we could add a mapping in importer/mappings.yaml, but please do not change the threshold of 10 skipped rows.

Thank you so much in advance! I hope this makes sense.
