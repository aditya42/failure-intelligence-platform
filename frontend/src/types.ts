export type Analysis = {
  id: string;
  category: string;
  confidence: number;
  probable_root_cause: string;
  evidence_summary: string;
  failed_dependency: string | null;
  endpoint_signature: string | null;
  historical_similarity: number;
  previous_incidents: number;
  recommended_owner: string;
  reasoning: string;
  created_at: string;
};

export type AnalysisJob = {
  id: string;
  incident_id: string;
  status: "queued" | "completed" | "failed";
  attempts: number;
  last_error: string | null;
  created_at: string;
};

export type Failure = {
  id: string;
  test_name: string;
  suite: string;
  run_id: string;
  repo: string;
  branch: string;
  commit_sha: string;
  environment: string;
  evidence: Record<string, unknown>;
  tags: string[];
  created_at: string;
  analysis: Analysis | null;
  job: AnalysisJob | null;
};

export type Stats = {
  total_incidents: number;
  incidents_24h: number;
  category_distribution: Record<string, number>;
  top_root_causes: Array<{ name: string; count: number }>;
  average_confidence: number;
};
