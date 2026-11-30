import { AlertTriangle, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import { riskAlerts } from "../../data/dashboardChartData";

const levelStyles = {
  High: "border-red-200 bg-red-50 text-red-700",
  Medium: "border-amber-200 bg-amber-50 text-amber-700",
  Review: "border-blue-200 bg-blue-50 text-blue-700",
};

function RiskAlerts() {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-bold text-slate-950">
            Recent risk alerts
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            Simulated frontend risk indicators
          </p>
        </div>

        <Link
          to="/risk-review"
          className="inline-flex items-center gap-1 text-xs font-bold text-blue-600 hover:text-blue-700"
        >
          Review all
          <ArrowUpRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      <div className="mt-5 space-y-3">
        {riskAlerts.map((alert) => (
          <article
            key={alert.id}
            className="flex gap-3 rounded-xl border border-slate-200 p-4 transition hover:bg-slate-50"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
              <AlertTriangle className="h-4.5 w-4.5" />
            </div>

            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h3 className="text-sm font-bold text-slate-900">
                  {alert.title}
                </h3>

                <span
                  className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                    levelStyles[alert.level]
                  }`}
                >
                  {alert.level}
                </span>
              </div>

              <p className="mt-1 text-xs leading-5 text-slate-500">
                {alert.description}
              </p>

              <p className="mt-2 text-[11px] font-medium text-slate-400">
                {alert.time}
              </p>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

export default RiskAlerts;