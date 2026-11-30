import {
  Building2,
  Clock3,
  Coins,
  Gauge,
  Route,
} from "lucide-react";
import { formatCurrency } from "../../utils/formatters";

const railIcons = {
  stablecoin: Coins,
  bank: Building2,
  instant: Gauge,
  review: Clock3,
};

function RouteRecommendationCard({ route, payment }) {
  const Icon = railIcons[route.railCode] || Route;

  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-100 px-5 py-5 sm:px-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-slate-950">
              Route recommendation
            </h2>

            <p className="mt-1 text-xs text-slate-500">
              Generated using local demonstration rules
            </p>
          </div>

          <span className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-[11px] font-bold text-blue-700">
            Simulated
          </span>
        </div>
      </div>

      <div className="p-5 sm:p-6">
        <div className="rounded-2xl border border-blue-200 bg-blue-50 p-5">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white">
              <Icon className="h-6 w-6" />
            </div>

            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-blue-600">
                Recommended settlement
              </p>

              <h3 className="mt-1 text-xl font-bold text-slate-950">
                {route.recommendedRail}
              </h3>

              <p className="mt-2 text-sm leading-6 text-slate-600">
                {route.reason}
              </p>
            </div>
          </div>
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-3">
          <RouteMetric
            label="Estimated fee"
            value={
              route.railCode === "review"
                ? "Not calculated"
                : formatCurrency(
                    route.estimatedFee,
                    payment.sourceCurrency,
                  )
            }
          />

          <RouteMetric
            label="Exchange rate"
            value={`1 ${payment.sourceCurrency} = ${route.exchangeRate} ${payment.destinationCurrency}`}
          />

          <RouteMetric
            label="Estimated delivery"
            value={route.estimatedDelivery}
          />
        </div>
      </div>
    </section>
  );
}

function RouteMetric({ label, value }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
      <p className="text-xs font-semibold text-slate-400">{label}</p>
      <p className="mt-2 text-sm font-bold leading-5 text-slate-900">
        {value}
      </p>
    </div>
  );
}

export default RouteRecommendationCard;