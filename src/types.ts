export interface LeaderboardCompany {
  rank: number;
  company: string;
  owner: string;
  repo: string;
  githubRepo: string;
  docsUrl: string;
  configPath: string;
  score: number;
  grade: string;
  tokenWastePct: number;
  dimensions: {
    tokenEfficiency: number;
    agentReadability: number;
    metadata: number;
  };
  marginAuditScore: number;
  staticSignals: {
    largePages: number;
    largePagePct: number;
    largePageTokenSharePct: number;
    missingDescriptionPages: number;
    missingDescriptionPct: number;
    weakDescriptionPages: number;
    weakDescriptionPct: number;
    duplicateParagraphPages: number;
    duplicateParagraphPct: number;
    repeatedContentPages: number;
    repeatedContentPct: number;
    fillerPhrasesPerThousandWords: number;
    jsxComponentCount: number;
    jsxComponentsPerThousandWords: number;
    jsxTokenSharePct: number;
    missingSiteDescription: boolean;
    weakSiteDescription: boolean;
    missingAgentInstructions: boolean;
    missingTimestamps: boolean;
    missingContextualActions: boolean;
  };
  agentSurface: {
    llmsTxt: boolean;
    llmsFullTxt: boolean;
    agentsMd: boolean;
    skillMd: boolean;
    agentInstructions: boolean;
    acceptMarkdown: boolean;
    rawMarkdown: boolean;
    markdownSurface: boolean;
    rawMarkdownPath: string;
    surfaceCount: number;
  };
  scoreBreakdown: {
    marginAuditScore: number;
    staticScore: number;
    surfaceScore: number;
    staticPenaltyTotal: number;
    overallFormula: string;
    aEligible: boolean;
    gradeCapApplied: boolean;
    penalties: { key: string; points: number }[];
  };
  estimatedTokens: number;
  words: number;
  filesAudited: number;
  findings: number;
  topIssues: string[];
  migrateUrl: string;
  stars: number;
  description: string;
  homepageUrl: string;
  founderName: string;
  contactName: string;
  xHandle: string;
  status: string;
}

export interface LeaderboardPayload {
  generatedAt: string;
  methodology: {
    source: string;
    scoring: string;
    overallScore: string;
    liveAgentSurface: string;
    gradeBands: string;
    tokenWastePct: string;
  };
  companies: LeaderboardCompany[];
}
