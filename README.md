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

Scoring combines Margin audit source signals with deterministic live checks. No Vercel `is-agentic` score or model judgment is used. The overall score is `0.60 × static source quality + 0.40 × live agent surface`:

- Static quality starts at the Margin audit score, then deducts only observed signals: token waste, oversized-page token share, missing/weak descriptions, duplicate or repeated content, JSX/MDX tag density (uppercase component tags outside fenced code), filler language, and missing Mintlify metadata (`description`, `markdown.instructions`, timestamps, contextual actions).
- Live surface score is `/llms.txt` 15, `/llms-full.txt` 25, `AGENTS.md` or `skill.md` 20, and clean markdown delivery through raw `.md` or `Accept: text/markdown` 40.
- Numeric grades are A 90+, B 80+, C 70+, D 55+, F below 55. A is capped to B unless the repo has <10% token waste, at most 2% pages missing descriptions, at most 25% oversized-page token share, at most 15% duplicate-paragraph pages, clean `/llms-full.txt`, and clean markdown delivery.

Token waste is a directional inverse estimate derived from Margin's token-efficiency dimension.

## Caveats

Discovery and inclusion are best-effort. Rows must come from organization-owned repositories and have a verified non-GitHub docs URL, but GitHub stars and repository metadata are imperfect proxies for funding, growth, or whether the company currently pays Mintlify. Contact enrichment is intentionally conservative: blanks mean public data was not found; they are not guesses.
