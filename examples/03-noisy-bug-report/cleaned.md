Hi Claude! Please help me figure out why our nightly import job is failing. We must not re-run the job against the production database until we know the cause.

Here is the log from last night:

```
2026-12-14 02:00:01,004 INFO  importer: starting batch 1/3 (source=s3://acme-exports/2026-12-14/)
2026-12-14 02:00:01,120 WARN  importer: row 1001 skipped: missing field "customer_id"
[... 10 similar lines omitted by TokenGoblin ...]
2026-12-14 02:00:01,136 WARN  importer: row 1012 skipped: missing field "customer_id"
2026-12-14 02:00:02,410 ERROR importer: batch 1/3 aborted: skipped rows (12) exceed threshold (10)
2026-12-14 02:00:02,411 ERROR importer: exit code 3
```

The schema changed last week: the export now calls the column "customerId" instead of "customer_id". To fix it, we could add a mapping in importer/mappings.yaml, but please do not change the threshold of 10 skipped rows.
