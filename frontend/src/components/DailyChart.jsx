import { useState } from "react";
import { formatDay } from "../utils";

// Stacking order, bottom to top.
const SERIES = [
  ["confirmed", "Confirmed"],
  ["dismissed", "Dismissed"],
  ["pending", "Pending"],
];

const describe = (day) =>
  `${formatDay(day.date)}: ${day.total} ${day.total === 1 ? "event" : "events"} (` +
  SERIES.map(([key, label]) => `${day[key]} ${label.toLowerCase()}`).join(", ") +
  ")";

// Events per day as stacked bars. The numbers are also available as a table below the chart.
export default function DailyChart({ days }) {
  const [active, setActive] = useState(null);
  const max = Math.max(...days.map((d) => d.total), 1);

  return (
    <section className="card stack">
      <div className="chart-head">
        <h2>Events per day</h2>
        <ul className="legend">
          {SERIES.map(([key, label]) => (
            <li key={key}>
              <span className={`legend-swatch series-${key}`} aria-hidden="true" />
              {label}
            </li>
          ))}
        </ul>
      </div>

      <p className="muted chart-readout">{active ? describe(active) : "Point at a bar to see that day."}</p>

      <div className="chart">
        <div className="chart-scale" aria-hidden="true">
          <span>{max}</span>
          <span>0</span>
        </div>
        <div className="chart-scroll">
          <div className="chart-plot" aria-hidden="true" onMouseLeave={() => setActive(null)}>
            {days.map((day) => (
              <div key={day.date} className="chart-day" title={describe(day)} onMouseEnter={() => setActive(day)}>
                {day.total > 0 && (
                  <div className="chart-bar" style={{ height: `${(day.total / max) * 100}%` }}>
                    {SERIES.filter(([key]) => day[key] > 0).map(([key]) => (
                      <span key={key} className={`series-${key}`} style={{ flexGrow: day[key] }} />
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
          <div className="chart-dates" aria-hidden="true">
            <span>{formatDay(days[0].date)}</span>
            {days.length > 1 && <span>{formatDay(days.at(-1).date)}</span>}
          </div>
        </div>
      </div>

      <details>
        <summary>Show as table</summary>
        <div className="chart-table">
          <table>
            <thead>
              <tr>
                <th>Day</th>
                {SERIES.map(([key, label]) => (
                  <th key={key}>{label}</th>
                ))}
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              {days.map((day) => (
                <tr key={day.date}>
                  <td>{formatDay(day.date)}</td>
                  {SERIES.map(([key]) => (
                    <td key={key}>{day[key]}</td>
                  ))}
                  <td>{day.total}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
