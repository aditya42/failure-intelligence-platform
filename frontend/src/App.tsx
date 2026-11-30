import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  Gauge,
  RefreshCw,
  Search,
  ShieldCheck,
} from "lucide-react";
import { api } from "./api";
import { EnterpriseOverview } from "./components/EnterpriseOverview";
import { FailureDetail } from "./components/FailureDetail";
import { FailureTable } from "./components/FailureTable";
import { MetricCard } from "./components/MetricCard";
import type { Failure, Stats } from "./types";

const emptyStats: Stats = {
  total_incidents: 0,
  incidents_24h: 0,
  category_distribution: {},
  top_root_causes: [],
  average_confidence: 0,
};

export default function App() {
  const [stats, setStats] = useState<Stats>(emptyStats);
  const [failures, setFailures] = useState<Failure[]>([]);
  const [selected, setSelected] = useState<Failure | null>(null);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [nextStats, nextFailures] = await Promise.all([api.stats(), api.failures()]);
      setStats(nextStats);
      setFailures(nextFailures);
      setSelected((current) =>
        current ? nextFailures.find((item) => item.id === current.id) ?? null : current
      );
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => void load(), 10000);
    return () => window.clearInterval(timer);
  }, [load]);

  const categories = useMemo(
    () => ["ALL", ...Object.keys(stats.category_distribution)],
    [stats.category_distribution]
  );

  const filtered = useMemo(() => {
    const normalized = query.toLowerCase().trim();
    return failures.filter((failure) => {
      const matchesCategory =
        category === "ALL" || failure.analysis?.category === category;
      const matchesQuery =
        !normalized ||
        [
          failure.test_name,
          failure.suite,
          failure.repo,
          failure.analysis?.probable_root_cause ?? "",
          failure.analysis?.recommended_owner ?? "",
        ]
          .join(" ")
          .toLowerCase()
          .includes(normalized);
      return matchesCategory && matchesQuery;
    });
  }, [failures, query, category]);

  const dependencyCount = stats.category_distribution.DEPENDENCY_FAILURE ?? 0;

  async function reanalyze(id: string) {
    try {
      await api.reanalyze(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reanalysis failed");
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark"><BrainCircuit size={22} /></div>
          <div>
            <strong>Failure Intelligence</strong>
            <span>Automated RCA & triage</span>
          </div>
        </div>
        <button className="secondary-button" onClick={() => { const key = window.prompt("API key (stored only for this browser session; blank clears)"); if (key !== null) { if (key) sessionStorage.setItem("fi-api-key", key); else sessionStorage.removeItem("fi-api-key"); void load(); } }}>API access</button>
        <div className="status">
          <span className="status-dot" />
          {error ? "Dashboard unavailable" : loading ? "Refreshing" : "Dashboard connected"}
        </div>
      </header>

      <main className="main">
        <section className="intro">
          <div>
            <span className="eyebrow">Quality engineering platform</span>
            <h1>Turn failed tests into actionable engineering signals.</h1>
            <p>
              Classify failures, correlate historical incidents, explain probable root cause,
              and route the issue to the right owner.
            </p>
          </div>
          <button className="secondary-button" onClick={() => void load()}>
            <RefreshCw size={16} className={loading ? "spin" : ""} />
            Refresh
          </button>
        </section>

        {error && <div className="error-banner">{error}</div>}

        <section className="metrics">
          <MetricCard
            label="Total incidents"
            value={stats.total_incidents}
            note={`${stats.incidents_24h} in the last 24h`}
            icon={<AlertTriangle size={20} />}
          />
          <MetricCard
            label="Dependency failures"
            value={dependencyCount}
            note="Downstream/network classified"
            icon={<Activity size={20} />}
          />
          <MetricCard
            label="Avg confidence"
            value={`${Math.round(stats.average_confidence * 100)}%`}
            note="Latest analysis per incident"
            icon={<Gauge size={20} />}
          />
          <MetricCard
            label="Auto-routed"
            value={failures.filter((f) => f.analysis && f.analysis.recommended_owner !== "Unassigned").length}
            note="Recommended owner in recent 100"
            icon={<ShieldCheck size={20} />}
          />
        </section>

        <EnterpriseOverview />
        <section className="workspace">
          <div className="content">
            <div className="filters">
              <div className="search-box">
                <Search size={17} />
                <input
                  placeholder="Search test, repo, root cause or owner..."
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                />
              </div>
              <select value={category} onChange={(event) => setCategory(event.target.value)}>
                {categories.map((item) => (
                  <option key={item} value={item}>{item.replaceAll("_", " ")}</option>
                ))}
              </select>
            </div>

            <FailureTable
              failures={filtered}
              selectedId={selected?.id}
              onSelect={setSelected}
            />

            <div className="below-grid">
              <div className="panel compact-panel">
                <div className="panel-header">
                  <div>
                    <h2>Failure categories</h2>
                    <p>Latest classification distribution.</p>
                  </div>
                </div>
                <div className="bars">
                  {Object.entries(stats.category_distribution).map(([name, count]) => {
                    const width = stats.total_incidents
                      ? Math.max(5, (count / stats.total_incidents) * 100)
                      : 0;
                    return (
                      <div key={name} className="bar-row">
                        <span>{name.replaceAll("_", " ")}</span>
                        <div className="bar-track"><div className="bar" style={{ width: `${width}%` }} /></div>
                        <strong>{count}</strong>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="panel compact-panel">
                <div className="panel-header">
                  <div>
                    <h2>Top root causes</h2>
                    <p>Most frequently inferred components.</p>
                  </div>
                </div>
                <div className="cause-list">
                  {stats.top_root_causes.map((cause, index) => (
                    <div className="cause" key={cause.name}>
                      <span className="rank">{index + 1}</span>
                      <strong>{cause.name}</strong>
                      <span>{cause.count}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <FailureDetail
            failure={selected}
            onClose={() => setSelected(null)}
            onReanalyze={reanalyze}
          />
        </section>
      </main>
    </div>
  );
}
