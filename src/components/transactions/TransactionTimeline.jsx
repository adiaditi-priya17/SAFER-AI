const steps = [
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

function TransactionTimeline() {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="mb-6 text-lg font-bold">
        Transaction Lifecycle
      </h2>

      <div className="space-y-5">
        {steps.map((step, index) => (
          <div key={step} className="flex items-start gap-4">
            <div className="flex flex-col items-center">
              <div
                className={`h-4 w-4 rounded-full ${
                  index <= 6
                    ? "bg-blue-600"
                    : "bg-slate-300"
                }`}
              />

              {index !== steps.length - 1 && (
                <div className="h-10 w-0.5 bg-slate-300" />
              )}
            </div>

            <div>
              <p className="font-semibold">{step}</p>

              <p className="text-sm text-slate-500">
                {index <= 6
                  ? "Completed"
                  : "Pending"}
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default TransactionTimeline;