# Mintlify Agent Readability Leaderboard

A static leaderboard of 100 public organization-owned Mintlify documentation repositories, scored with Margin's own audit CLI. It exists to compare token efficiency, agent-ingestion readability, and metadata completeness across developer documentation.

## Run

```bash
bun install
bun run dev
```

## Validate

```bash
bun run typecheck
bun run test
bun run build
```

## Rebuild data

```bash
python3 scripts/build_leaderboard.py --limit 100 --workers 8 --max-attempts 190
```

The pipeline currently expects a local Margin audit checkout at `~/repos/margin-audit-cli` pinned to `40d2c947db0e875043e110412747f1793ee99a59` (pre-merge audit branch). It discovers public GitHub repositories with `mint.json` or Mintlify `docs.json`, clones docs sparsely, runs `margin audit`, and writes:

- `src/data/leaderboard.json` — application data
- `leaderboard-outreach.csv` — outreach export
- `public/leaderboard-outreach.csv` — downloadable copy

Scoring uses Margin audit only. No Vercel `is-agentic` score is used. Token waste is a directional inverse estimate derived from Margin's token-efficiency dimension.

## Caveats

Discovery and inclusion are best-effort. Rows must come from organization-owned repositories, but GitHub stars and repository metadata are imperfect proxies for funding, growth, or whether the company currently pays Mintlify. Contact enrichment is intentionally conservative: blanks mean public data was not found; they are not guesses.
