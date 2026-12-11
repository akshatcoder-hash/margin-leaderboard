import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";

const payload = JSON.parse(readFileSync(new URL("../src/data/leaderboard.json", import.meta.url), "utf8"));
const rows = payload.companies;

assert.ok(Array.isArray(rows), "companies must be an array");
assert.equal(rows.length, 100, `expected exactly 100 scored companies, got ${rows.length}`);
assert.equal(new Set(rows.map((row) => row.repo)).size, rows.length, "repository rows must be unique");
assert.deepEqual(
  rows.map((row) => row.rank),
  Array.from({ length: rows.length }, (_, index) => index + 1),
  "ranks must be contiguous after sorting",
);

for (const row of rows) {
  assert.equal(row.status, "scored", `${row.repo} is not scored`);
  assert.match(row.repo, /^[^/]+\/[^/]+$/, `${row.repo} is not owner/repo`);
  assert.ok(row.score >= 0 && row.score <= 100, `${row.repo} score out of range`);
  assert.ok(["A", "B", "C", "D", "F"].includes(row.grade), `${row.repo} invalid grade`);
  assert.ok(row.tokenWastePct >= 0 && row.tokenWastePct <= 100, `${row.repo} waste out of range`);
  assert.ok(row.filesAudited >= 3, `${row.repo} audited too few files`);
  assert.equal(row.migrateUrl, `/migrate?repo=${row.repo}`, `${row.repo} migration URL mismatch`);
  assert.ok(row.docsUrl.startsWith("http"), `${row.repo} missing docs URL`);
  assert.ok(Array.isArray(row.topIssues), `${row.repo} topIssues must be an array`);
  assert.ok(row.agentSurface && typeof row.agentSurface === "object", `${row.repo} missing agentSurface`);
  assert.ok(row.staticSignals && typeof row.staticSignals === "object", `${row.repo} missing staticSignals`);
  assert.ok(row.scoreBreakdown && typeof row.scoreBreakdown === "object", `${row.repo} missing scoreBreakdown`);
  assert.ok(row.agentSurface.surfaceCount >= 0 && row.agentSurface.surfaceCount <= 4, `${row.repo} invalid surface count`);
  assert.ok(row.scoreBreakdown.surfaceScore >= 0 && row.scoreBreakdown.surfaceScore <= 100, `${row.repo} invalid surface score`);
  assert.ok(row.scoreBreakdown.staticScore >= 0 && row.scoreBreakdown.staticScore <= 100, `${row.repo} invalid static score`);
}

const gradeCounts = rows.reduce((counts, row) => {
  counts[row.grade] = (counts[row.grade] ?? 0) + 1;
  return counts;
}, {});
assert.ok(Object.keys(gradeCounts).length >= 4, `expected a meaningful grade spread, got ${JSON.stringify(gradeCounts)}`);
assert.ok((gradeCounts.A ?? 0) < rows.length / 2, `too many A grades for a strict rubric: ${gradeCounts.A}`);
assert.ok(payload.methodology.liveAgentSurface.includes("/llms-full.txt"), "methodology must document llms-full.txt probing");
assert.ok(payload.methodology.gradeBands.includes("capped at B"), "methodology must document the A-grade cap");

const csvPath = new URL("../leaderboard-outreach.csv", import.meta.url);
assert.ok(existsSync(csvPath), "leaderboard-outreach.csv is missing");
const csvLines = readFileSync(csvPath, "utf8").trim().split("\n");
assert.equal(csvLines.length, rows.length + 1, "outreach CSV must have one row per company plus a header");
assert.equal(
  csvLines[0],
  "rank,company,docs_url,github_repo,grade,score,token_waste_pct,top_issue,founder_or_eng_lead_name,x_handle",
  "outreach CSV header mismatch",
);

console.log(`validated ${rows.length} leaderboard rows and outreach CSV`);
