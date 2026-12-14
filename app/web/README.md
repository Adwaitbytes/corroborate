# Corroborate web

Next.js App Router, Tailwind v4, shadcn/ui (Base UI), Lucide.

```bash
cp .env.example .env.local   # NEXT_PUBLIC_API_URL, defaults to http://localhost:8000
pnpm install
pnpm dev                     # http://localhost:3000
pnpm lint && pnpm build
```

- `/` landing page (static; numbers copied from the committed results files).
- `/check` claim checker. Calls `POST {API}/api/check`.
- `/for-teams` who it is for and how a review team would use it.
- `/benchmark` and `/parity` render copies of `results/summary.json`, `results/parity.json` and `results/loadtest.json` kept in `lib/results-data/` (schemas in `lib/results.ts`; `lib/results.test.ts` fails if a copy drifts).
- `/method` how it works.
- `/parity` polls `GET {API}/api/parity`.
