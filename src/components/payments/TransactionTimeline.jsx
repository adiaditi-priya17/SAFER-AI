import { Check, Clock3, X } from "lucide-react";

export const lifecycleStates = [
  "Draft",
  "Submitted",
  "Under Review",
  "Approved",
  "Rejected",
  "Routing",
  "Broadcast",
  "Confirmed",
  "Reconciled",
  "Settled",
  "Failed",
];

const successfulFlow = [
  "Draft",
  "Submitted",
  "Under Review",
  "Approved",
  "Routing",
  "Broadcast",
  "Confirmed",
  "Reconciled",
  "Settled",
];

function TransactionTimeline({ currentStatus }) {
  let visibleFlow = successfulFlow;

  if (currentStatus === "Rejected") {
    visibleFlow = [
      "Draft",
      "Submitted",
      "Under Review",
      "Rejected",
    ];
  }

  if (currentStatus === "Failed") {
    visibleFlow = [
      "Draft",
      "Submitted",
      "Under Review",
      "Approved",
      "Routing",
      "Broadcast",
      "Failed",
    ];
  }

  const currentIndex = visibleFlow.indexOf(currentStatus);

  return (
    <div className="space-y-0">
      {visibleFlow.map((status, index) => {
        const completed = index < currentIndex;
        const active = index === currentIndex;
        const failed = status === "Rejected" || status === "Failed";

        return (
          <div key={status} className="flex gap-4">
            <div className="flex flex-col items-center">
              <div
                className={`flex h-9 w-9 items-center justify-center rounded-full border ${
                  failed && active
                    ? "border-red-500 bg-red-500 text-white"
                    : completed
                      ? "border-blue-600 bg-blue-600 text-white"
                      : active
                        ? "border-blue-600 bg-blue-50 text-blue-700"
                        : "border-slate-200 bg-white text-slate-400"
                }`}
              >
                {failed && active ? (
                  <X className="h-4 w-4" />
                ) : completed ? (
                  <Check className="h-4 w-4" />
                ) : (
                  <Clock3 className="h-4 w-4" />
                )}
              </div>

              {index < visibleFlow.length - 1 && (
                <div
                  className={`h-10 w-px ${
                    completed ? "bg-blue-500" : "bg-slate-200"
                  }`}
                />
              )}
            </div>

            <div className="pt-1.5">
              <p
                className={`text-sm font-bold ${
                  active
                    ? failed
                      ? "text-red-700"
                      : "text-blue-700"
                    : completed
                      ? "text-slate-900"
                      : "text-slate-400"
                }`}
              >
                {status}
              </p>

              {active && (
                <p className="mt-1 text-xs text-slate-500">
                  Current transaction state
                </p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default TransactionTimeline;