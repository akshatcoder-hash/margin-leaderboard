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

function App() {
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
                    Fix & migrate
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
          Generated {payload.generatedAt}. “Fix & migrate” links use the Margin migration route contract
          <code>/migrate?repo=owner/repo</code>.
        </p>
      </section>
    </main>
  );
}

export default App;
