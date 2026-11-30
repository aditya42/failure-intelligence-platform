import { Activity, GitBranch, Server, Users, X } from "lucide-react";
import type { Failure } from "../types";
import { EnterpriseDetail } from "./EnterpriseDetail";

type Props = {
  failure: Failure | null;
  onClose: () => void;
  onReanalyze: (id: string) => Promise<void>;
};

export function FailureDetail({ failure, onClose, onReanalyze }: Props) {
  if (!failure) return null;
  const a = failure.analysis;

  return (
    <aside className="detail-panel">
      <div className="detail-top">
        <div>
          <span className="eyebrow">Failure analysis</span>
          <h2>{failure.test_name}</h2>
          <p>{failure.suite} · {failure.run_id}</p>
        </div>
        <button className="icon-button" onClick={onClose} aria-label="Close detail">
          <X size={18} />
        </button>
      </div>

      {failure.job && (
        <section className="detail-section" role="status">
          <span className="detail-label">Analysis job</span>
          <p>{failure.job.status} · {failure.job.attempts} attempt(s)</p>
          {failure.job.last_error && <p>{failure.job.last_error}</p>}
        </section>
      )}
      {a && (
        <>
          <section className="hero-analysis">
            <div>
              <span className="detail-label">Failure category</span>
              <div className={`large-category ${a.category}`}>{a.category.replaceAll("_", " ")}</div>
            </div>
            <div className="confidence">
              <span>{Math.round(a.confidence * 100)}%</span>
              <small>confidence</small>
            </div>
          </section>

          <section className="detail-grid">
            <article>
              <Server size={17} />
              <span className="detail-label">Probable root cause</span>
              <strong>{a.probable_root_cause}</strong>
            </article>
            <article>
              <Activity size={17} />
              <span className="detail-label">Historical similarity</span>
              <strong>{Math.round(a.historical_similarity * 100)}%</strong>
              <small>{a.previous_incidents} previous incident(s)</small>
            </article>
            <article>
              <Users size={17} />
              <span className="detail-label">Recommended owner</span>
              <strong>{a.recommended_owner}</strong>
            </article>
            <article>
              <GitBranch size={17} />
              <span className="detail-label">Source</span>
              <strong>{failure.repo}</strong>
              <small>{failure.branch} · {failure.commit_sha.slice(0, 8)}</small>
            </article>
          </section>

          <section className="detail-section">
            <span className="detail-label">Evidence</span>
            <pre>{a.evidence_summary}</pre>
          </section>

          <section className="detail-section">
            <span className="detail-label">Analysis explanation</span>
            <p>{a.reasoning}</p>
          </section>

          {a.endpoint_signature && (
            <section className="detail-section">
              <span className="detail-label">Endpoint signature</span>
              <code>{a.endpoint_signature}</code>
            </section>
          )}

          <EnterpriseDetail key={a.id} failure={failure} />
          <button className="primary-button" onClick={() => onReanalyze(failure.id)}>
            Re-run analysis
          </button>
        </>
      )}
    </aside>
  );
}
