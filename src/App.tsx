import { useMemo, useState } from "react";
import payloadJson from "./data/leaderboard.json";
import type { LeaderboardCompany, LeaderboardPayload } from "./types";

const payload: LeaderboardPayload = payloadJson;
const grades = ["all", "A", "B", "C", "D", "F"] as const;

type GradeFilter = (typeof grades)[number];

function formatNumber(value: number): string {
  return new Intl.NumberFormat("en", { notation: value >= 100000 ? "compact" : "standard" }).format(value);
}

function issueText(company: LeaderboardCompany): string {
  return company.topIssues.length > 0 ? company.topIssues.join(" ") : "No major findings";
}

function surfaceMissing(company: LeaderboardCompany): string[] {
  const missing: string[] = [];
  if (!company.agentSurface.llmsTxt) missing.push("llms.txt");
  if (!company.agentSurface.llmsFullTxt) missing.push("llms-full");
  if (!company.agentSurface.agentInstructions) missing.push("AGENTS/skill");
  if (!company.agentSurface.markdownSurface) missing.push("markdown");
  return missing;
}

function matches(company: LeaderboardCompany, query: string): boolean {
  const haystack = [
    company.company,
    company.owner,
    company.repo,
    company.docsUrl,
    company.description,
    issueText(company),
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(query);
}

function docsSourcePath(configPath: string): string {
  const directory = configPath.split("/").slice(0, -1).join("/");
  return directory ? `../source-repo/${directory}` : "../source-repo";
}

function MigrationGuide() {
  const repo = new URLSearchParams(window.location.search).get("repo") ?? "";
  const company = payload.companies.find((row) => row.repo === repo);

  if (!company) {
    return (
      <main className="shell guideShell">
        <header className="topbar">
          <a className="brand" href="/" aria-label="Margin leaderboard home">
            <span className="brandMark">M/</span>
            <span>Margin</span>
          </a>
        </header>
        <section className="guidePanel">
          <p className="eyebrow">Migration guide</p>
          <h1>Repository not found</h1>
          <p className="lede">This standalone guide only includes repositories listed in the leaderboard.</p>
          <a className="migrateLink guideBack" href="/">Back to leaderboard</a>
        </section>
      </main>
    );
  }

  const workspace = company.repo.replace(/[^A-Za-z0-9_.-]+/g, "-");
  const commands = [
    `mkdir -p ~/margin-migrations/${workspace}`,
    `cd ~/margin-migrations/${workspace}`,
    `git clone https://github.com/${company.repo}.git source-repo`,
    "git clone --branch upstream-main https://github.com/akshatcoder-hash/margin.git margin-toolkit",
    "cd margin-toolkit",
    "git checkout 8c627989a7baed932da142a0ed56ec928870d7ae",
    "bun install",
    "bun run migrate:mintlify -- \\",
    `  --source ${docsSourcePath(company.configPath)} \\`,
    "  --out ../margin-output \\",
    "  --json ../migration-report.json",
    "cd ..",
    "cat migration-report.json",
  ].join("\n");

  return (
    <main className="shell guideShell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Margin leaderboard home">
          <span className="brandMark">M/</span>
          <span>Margin</span>
        </a>
        <nav className="navLinks" aria-label="Guide navigation">
          <a href="/">Leaderboard</a>
          <a href={company.githubRepo} target="_blank" rel="noreferrer">Repository</a>
          <a href={company.docsUrl} target="_blank" rel="noreferrer">Docs site</a>
        </nav>
      </header>

      <section className="guideHero" aria-labelledby="guide-title">
        <p className="eyebrow">Manual migration guide</p>
        <h1 id="guide-title">{company.repo}</h1>
        <p className="lede">
          Repo-specific local instructions for converting this Mintlify documentation source with Margin’s migration CLI.
        </p>
      </section>

      <section className="guideNotice" aria-label="Migration scope">
        <strong>Guide only — not a hosted one-click migration.</strong>
        <span>
          No public hosted migration URL is verified for this repository. This page does not connect GitHub, request OAuth,
          dispatch workflows, or modify the repository. The commands below run locally and write converted output beside the clone.
        </span>
      </section>

      <section className="guidePanel" aria-labelledby="commands-title">
        <h2 id="commands-title">Run the local migration</h2>
        <p>
          Requires Git and Bun. The source repository is cloned read-only as <code>source-repo</code>; converted files go to
          <code>margin-output</code>, and the machine-readable report goes to <code>migration-report.json</code>.
        </p>
        <pre><code>{commands}</code></pre>
      </section>

      <section className="guidePanel" aria-labelledby="details-title">
        <h2 id="details-title">What this uses</h2>
        <ul className="guideList">
          <li>Detected Mintlify config: <code>{company.configPath}</code></li>
          <li>Converter source passed to the CLI: <code>{docsSourcePath(company.configPath)}</code></li>
          <li>Margin toolkit revision: <code>8c627989a7baed932da142a0ed56ec928870d7ae</code> from the migration-enabled fork branch</li>
          <li>Review <code>migration-report.json</code> and the generated output before copying anything into a pull request.</li>
        </ul>
        <a className="migrateLink guideBack" href="/">Back to leaderboard</a>
      </section>
    </main>
  );
}

function Leaderboard() {
  const [queryInput, setQueryInput] = useState("");
  const [gradeFilter, setGradeFilter] = useState<GradeFilter>("all");
  const query = queryInput.trim().toLowerCase();

  const companies = payload.companies.filter((company) => company.status === "scored");
  const filtered = useMemo(
    () =>
      companies.filter(
        (company) =>
          (gradeFilter === "all" || company.grade === gradeFilter) &&
          (query.length === 0 || matches(company, query)),
      ),
    [companies, gradeFilter, query],
  );

  const averageScore = companies.length
    ? companies.reduce((total, company) => total + company.score, 0) / companies.length
    : 0;
  const averageWaste = companies.length
    ? companies.reduce((total, company) => total + company.tokenWastePct, 0) / companies.length
    : 0;
  const totalTokens = companies.reduce((total, company) => total + company.estimatedTokens, 0);
  const gradeCounts = companies.reduce<Record<string, number>>((counts, company) => {
    counts[company.grade] = (counts[company.grade] ?? 0) + 1;
    return counts;
  }, {});

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Margin leaderboard home">
          <span className="brandMark">M/</span>
          <span>Margin</span>
        </a>
        <nav className="navLinks" aria-label="Leaderboard sections">
          <a href="#methodology">Methodology</a>
          <a href="/leaderboard-outreach.csv">Outreach CSV</a>
          <a href="https://github.com/maniculehq/margin">Margin</a>
        </nav>
      </header>

      <section className="intro" aria-labelledby="page-title">
        <div>
          <p className="eyebrow">Public benchmark · Mintlify documentation</p>
          <h1 id="page-title">Agent Readability Index</h1>
          <p className="lede">
            The top {companies.length} startup documentation repositories running on Mintlify, scored by Margin’s
            deterministic audit plus live checks for clean llms.txt, full context exports, agent instructions, and raw markdown delivery.
          </p>
        </div>
        <div className="indexStamp" aria-label={`Average score ${averageScore.toFixed(1)}`}>
          <span>index average</span>
          <strong>{averageScore.toFixed(1)}</strong>
        </div>
      </section>

      <section className="metrics" aria-label="Leaderboard summary">
        <div>
          <span>Companies audited</span>
          <strong>{companies.length}</strong>
        </div>
        <div>
          <span>Mean token waste</span>
          <strong>{averageWaste.toFixed(1)}%</strong>
        </div>
        <div>
          <span>Tokens measured</span>
          <strong>{formatNumber(totalTokens)}</strong>
        </div>
        <div>
          <span>Grade distribution</span>
          <strong>
            {grades.slice(1).map((grade) => `${grade}:${gradeCounts[grade] ?? 0}`).join("  ")}
          </strong>
        </div>
      </section>

      <section className="controls" aria-label="Search and filters">
        <label className="searchBox">
          <span>Search companies, repos, or issues</span>
          <input
            type="search"
            value={queryInput}
            onChange={(event) => setQueryInput(event.target.value)}
            placeholder="Try “duplicate”, “CopilotKit”, or “llms-full”"
          />
        </label>
        <div className="gradeFilter" aria-label="Filter by grade">
          {grades.map((grade) => (
            <button
              key={grade}
              type="button"
              className={gradeFilter === grade ? "active" : ""}
              aria-pressed={gradeFilter === grade}
              onClick={() => setGradeFilter(grade)}
            >
              {grade === "all" ? "All" : grade}
            </button>
          ))}
        </div>
      </section>

      <section className="tableWrap" aria-live="polite">
        <div className="resultLine">
          <strong>{filtered.length}</strong> of {companies.length} companies shown
        </div>
        <table>
          <thead>
            <tr>
              <th>Rank</th>
              <th>Company</th>
              <th>Grade</th>
              <th>Score</th>
              <th>Token waste</th>
              <th>Agent surface</th>
              <th>Top issues</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((company) => (
              <tr key={company.repo}>
                <td className="rank">#{company.rank}</td>
                <td className="companyCell">
                  <a className="companyName" href={company.docsUrl} target="_blank" rel="noreferrer">
                    {company.company}
                  </a>
                  <a className="repoLink" href={company.githubRepo} target="_blank" rel="noreferrer">
                    {company.repo}
                  </a>
                  <span className="docMeta">
                    {company.filesAudited} files · {formatNumber(company.estimatedTokens)} est. tokens · {company.stars}★
                  </span>
                </td>
                <td>
                  <span className={`grade grade${company.grade}`}>{company.grade}</span>
                  {company.scoreBreakdown.gradeCapApplied && <span className="capNote">capped</span>}
                </td>
                <td className="score">{company.score.toFixed(1)}</td>
                <td className="wasteCell">
                  <div className="wasteHeader">
                    <span>{company.tokenWastePct.toFixed(1)}%</span>
                  </div>
                  <div className="wasteBar" aria-hidden="true">
                    <span style={{ width: `${Math.max(2, Math.min(100, company.tokenWastePct))}%` }} />
                  </div>
                </td>
                <td className="surfaceCell">
                  <strong>{company.agentSurface.surfaceCount}/4</strong>
                  <span>{surfaceMissing(company).length > 0 ? `missing ${surfaceMissing(company).join(", ")}` : "complete"}</span>
                </td>
                <td className="issues">
                  {company.topIssues.length > 0 ? (
                    <ol>
                      {company.topIssues.map((issue) => (
                        <li key={issue}>{issue}</li>
                      ))}
                    </ol>
                  ) : (
                    <span className="clean">No major findings</span>
                  )}
                </td>
                <td>
                  <a className="migrateLink" href={company.migrateUrl}>
                    Migration guide
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length === 0 && <p className="empty">No companies match this filter.</p>}
      </section>

      <section className="methodology" id="methodology">
        <h2>Methodology</h2>
        <dl>
          <div>
            <dt>Source</dt>
            <dd>{payload.methodology.source}</dd>
          </div>
          <div>
            <dt>Scoring</dt>
            <dd>{payload.methodology.scoring}</dd>
          </div>
          <div>
            <dt>Overall score</dt>
            <dd>{payload.methodology.overallScore}</dd>
          </div>
          <div>
            <dt>Live agent surface</dt>
            <dd>{payload.methodology.liveAgentSurface}</dd>
          </div>
          <div>
            <dt>Grade bands</dt>
            <dd>{payload.methodology.gradeBands}</dd>
          </div>
          <div>
            <dt>Token waste</dt>
            <dd>{payload.methodology.tokenWastePct}</dd>
          </div>
        </dl>
        <p>
          Generated {payload.generatedAt}. “Migration guide” links open local, repo-specific instructions at
          <code>/migrate?repo=owner/repo</code>; they do not claim or start a hosted one-click migration.
        </p>
      </section>
    </main>
  );
}

function App() {
  if (window.location.pathname === "/migrate") {
    return <MigrationGuide />;
  }
  return <Leaderboard />;
}

export default App;
