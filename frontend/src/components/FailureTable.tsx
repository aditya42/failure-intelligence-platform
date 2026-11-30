import type { Failure } from "../types";

type Props = {
  failures: Failure[];
  selectedId?: string;
  onSelect: (failure: Failure) => void;
};

const categoryLabel = (value?: string) => (value ?? "PENDING").replaceAll("_", " ");

export function FailureTable({ failures, selectedId, onSelect }: Props) {
  return (
    <div className="panel table-panel">
      <div className="panel-header">
        <div>
          <h2>Recent failures</h2>
          <p>Latest analyzed failures across repositories and environments.</p>
        </div>
        <span className="count-pill">{failures.length}</span>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Test</th>
              <th>Category</th>
              <th>Root cause</th>
              <th>Similarity</th>
              <th>Owner</th>
              <th>Env</th>
            </tr>
          </thead>
          <tbody>
            {failures.map((failure) => (
              <tr
                key={failure.id}
                className={failure.id === selectedId ? "selected" : ""}
                onClick={() => onSelect(failure)}
              >
                <td>
                  <strong>{failure.test_name}</strong>
                  <small>{failure.suite}</small>
                </td>
                <td>
                  <span className={`badge category ${failure.analysis?.category ?? "pending"}`}>
                    {categoryLabel(failure.analysis?.category ?? failure.job?.status.toUpperCase())}
                  </span>
                </td>
                <td>{failure.analysis?.probable_root_cause ?? "—"}</td>
                <td>
                  <strong>
                    {failure.analysis ? `${Math.round(failure.analysis.historical_similarity * 100)}%` : "—"}
                  </strong>
                </td>
                <td>{failure.analysis?.recommended_owner ?? "—"}</td>
                <td><span className="badge">{failure.environment}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
