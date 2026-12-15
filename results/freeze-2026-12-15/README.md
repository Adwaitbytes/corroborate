# Pre-submission freeze checks, 15 Dec 2026

Adwait Keshari re-ran these checks against production on 15 Dec 2026 at about 06:05 IST (00:35 UTC), before the 09:00 IST submission deadline. The published files, `results/parity.json` and `results/loadtest.json`, are unchanged.

- `parity.json`: `/api/parity?rerun=true&wait=280` on the production backend. All 284 retrievals and all 284 verdicts match `results/hydragraph/run1.jsonl`, with 0 errors. This is the same result as the published file.
- `loadtest.json`: `app/loadtest/loadtest.py` sent 25 requests at concurrency 5 to the production backend, with its normal limit of 30 checks per minute per client. All 25 returned 200: p50 536 ms, p95 676 ms, p99 726 ms. The published 300-request test at concurrency 20 used a deployment with `CORROBORATE_RATE_LIMIT=1000`, which was promoted back to the normal deployment afterwards. It was not repeated here, because doing so means swapping the production deployment just before the deadline. These numbers are a smaller check and are not a replacement for the published ones.
