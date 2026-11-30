import { CheckCircle2 } from "lucide-react";

function DecisionPanel({ checks }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">

      <h2 className="text-lg font-bold">
        AI Decision Checks
      </h2>

      <div className="mt-5 space-y-4">

        {checks.map((check) => (
          <div
            key={check}
            className="flex items-center gap-3"
          >
            <CheckCircle2
              className="text-green-600"
              size={20}
            />

            <span>{check}</span>

          </div>
        ))}

      </div>

    </div>
  );
}

export default DecisionPanel;