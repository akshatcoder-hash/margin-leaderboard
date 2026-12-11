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
    tokenWastePct: string;
  };
  companies: LeaderboardCompany[];
}
