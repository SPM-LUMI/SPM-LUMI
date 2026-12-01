import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import DailyChart from "../components/DailyChart.jsx";
import { daysBefore, percent, saveFile, today } from "../utils";

const PRESETS = [7, 30, 90];

const rate = (value) => (value === null ? "—" : percent(value));

function Stat({ label, value, hint }) {
  return (
    <div className="card stat">
      <span className="muted">{label}</span>
      <strong>{value}</strong>
      {hint && <span className="hint">{hint}</span>}
    </div>
  );
}

export default function Insights() {
  // The range lives in the URL, so it survives a reload and can be shared. Empty = last 30 days.
  const [params, setParams] = useSearchParams();
  const from = params.get("from") ?? "";
  const to = params.get("to") ?? "";

  const [result, setResult] = useState({ key: null, stats: null, error: "" });
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState("");

  const key = `${from}|${to}`;
  const loading = result.key !== key; // never show one range's numbers under another range
  const stats = loading ? null : result.stats;
  const error = loading ? "" : result.error;

  useEffect(() => {
    let stale = false;
    api
      .stats({ date_from: from, date_to: to })
      .then((data) => {
        if (!stale) setResult({ key, stats: data, error: "" });
      })
      .catch((err) => {
        if (!stale) setResult({ key, stats: null, error: err.message });
      });
    return () => {
      stale = true;
    };
  }, [key, from, to]);

  function setRange(nextFrom, nextTo) {
    const next = {};
    if (nextFrom) next.from = nextFrom;
    if (nextTo) next.to = nextTo;
    setExportError("");
    setParams(next);
  }

  async function exportCsv() {
    setExporting(true);
    setExportError("");
    try {
      const range = { date_from: stats.date_from, date_to: stats.date_to };
      saveFile(await api.exportEvents(range), `lumi-events_${range.date_from}_${range.date_to}.csv`);
    } catch (err) {
      setExportError(err.message);
    }
    setExporting(false);
  }

  const shownFrom = from || stats?.date_from || "";
  const shownTo = to || stats?.date_to || "";
  const isPreset = (days) => to === today() && from === daysBefore(today(), days - 1);

  return (
    <>
      <header className="page-head">
        <div>
          <h1>Insights</h1>
          <p className="muted">How alerts were reviewed, by camera and by day.</p>
        </div>
        <button className="btn" disabled={!stats || stats.totals.total === 0 || exporting} onClick={exportCsv}>
          {exporting ? "Exporting…" : "Export CSV"}
        </button>
      </header>

      <div className="filters filters-wrap">
        <div className="row" role="group" aria-label="Quick ranges">
          {PRESETS.map((days) => {
            const selected = isPreset(days) || (days === 30 && !from && !to);
            return (
              <button
                key={days}
                className={`btn ${selected ? "btn-primary" : ""}`}
                aria-pressed={selected}
                onClick={() => setRange(daysBefore(today(), days - 1), today())}
              >
                Last {days} days
              </button>
            );
          })}
        </div>
        <label className="field-inline">
          From
          <input type="date" value={shownFrom} max={shownTo} onChange={(e) => setRange(e.target.value, shownTo)} />
        </label>
        <label className="field-inline">
          To
          <input type="date" value={shownTo} min={shownFrom} onChange={(e) => setRange(shownFrom, e.target.value)} />
        </label>
      </div>

      {(error || exportError) && (
        <p className="notice notice-error" role="alert">
          {error || exportError}
        </p>
      )}
      {loading && <p className="muted">Loading…</p>}

      {stats && stats.totals.total === 0 && (
        <div className="card empty">
          <h2>No events in this period</h2>
          <p className="muted">Try a longer date range.</p>
        </div>
      )}

      {stats && stats.totals.total > 0 && (
        <div className="stack">
          <div className="stat-grid">
            <Stat label="Events" value={stats.totals.total} />
            <Stat label="Pending review" value={stats.totals.pending} />
            <Stat label="Confirmed" value={stats.totals.confirmed} />
            <Stat label="Dismissed" value={stats.totals.dismissed} />
            <Stat
              label="False-alarm rate"
              value={rate(stats.totals.false_alarm_rate)}
              hint="Dismissed ÷ reviewed"
            />
          </div>

          <DailyChart days={stats.daily} />

          <section className="card table-card">
            <div className="table-title">
              <h2>By camera</h2>
              <p className="muted">
                A high false-alarm rate suggests raising that camera's alert threshold in its settings.
              </p>
            </div>
            <table className="table-static">
              <thead>
                <tr>
                  <th>Camera</th>
                  <th>Events</th>
                  <th>Pending</th>
                  <th>Confirmed</th>
                  <th>Dismissed</th>
                  <th>False-alarm rate</th>
                </tr>
              </thead>
              <tbody>
                {stats.cameras.map((camera) => (
                  <tr key={camera.camera_id}>
                    <td>{camera.camera_name}</td>
                    <td>{camera.total}</td>
                    <td>{camera.pending}</td>
                    <td>{camera.confirmed}</td>
                    <td>{camera.dismissed}</td>
                    <td>{rate(camera.false_alarm_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>
      )}
    </>
  );
}
