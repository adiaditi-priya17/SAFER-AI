import {
  AlertTriangle,
  CheckCircle2,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

const levelStyles = {
  Low: {
    container: "border-emerald-200 bg-emerald-50",
    icon: "bg-emerald-100 text-emerald-700",
    badge: "bg-emerald-600 text-white",
    bar: "bg-emerald-500",
    Icon: ShieldCheck,
  },
  Medium: {
    container: "border-amber-200 bg-amber-50",
    icon: "bg-amber-100 text-amber-700",
    badge: "bg-amber-500 text-white",
    bar: "bg-amber-500",
    Icon: AlertTriangle,
  },
  High: {
    container: "border-red-200 bg-red-50",
    icon: "bg-red-100 text-red-700",
    badge: "bg-red-600 text-white",
    bar: "bg-red-500",
    Icon: ShieldAlert,
  },
};

function RiskAssessmentCard({ risk }) {
  const style = levelStyles[risk.level];
  const Icon = style.Icon;

  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-100 px-5 py-5 sm:px-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-slate-950">
              AI risk assessment
            </h2>

            <p className="mt-1 text-xs text-slate-500">
              Simulated frontend assessment — not a real AI decision
            </p>
          </div>

          <span className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-[11px] font-bold text-blue-700">
            Simulated
          </span>
        </div>
      </div>

      <div className="p-5 sm:p-6">
        <div className={`rounded-2xl border p-5 ${style.container}`}>
          <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
            <div
              className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl ${style.icon}`}
            >
              <Icon className="h-7 w-7" />
            </div>

            <div className="flex-1">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-slate-600">
                    Simulated risk score
                  </p>

                  <p className="mt-1 text-3xl font-bold text-slate-950">
                    {risk.score}
                    <span className="text-base text-slate-400">/100</span>
                  </p>
                </div>

                <span
                  className={`rounded-full px-3 py-1.5 text-xs font-bold ${style.badge}`}
                >
                  {risk.level} risk
                </span>
              </div>

              <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/70">
                <div
                  className={`h-full rounded-full ${style.bar}`}
                  style={{ width: `${risk.score}%` }}
                />
              </div>

              <p className="mt-3 text-sm font-semibold text-slate-800">
                {risk.decision}
              </p>
            </div>
          </div>
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Positive signals
            </h3>

            <div className="mt-3 space-y-3">
              {risk.positiveSignals.map((signal) => (
                <div key={signal} className="flex gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />

                  <p className="text-sm leading-5 text-slate-600">
                    {signal}
                  </p>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Warnings
            </h3>

            {risk.warnings.length ? (
              <div className="mt-3 space-y-3">
                {risk.warnings.map((warning) => (
                  <div key={warning} className="flex gap-2.5">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />

                    <p className="text-sm leading-5 text-slate-600">
                      {warning}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="mt-3 text-sm text-slate-500">
                No simulated warnings were detected.
              </p>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

export default RiskAssessmentCard;