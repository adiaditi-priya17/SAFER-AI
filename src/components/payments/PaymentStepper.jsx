import { Check } from "lucide-react";

const defaultSteps = [
  "New Payment",
  "Validate",
  "Review",
  "Risk Assessment",
  "Route",
  "Submit",
  "Status",
];

function PaymentStepper({ currentStep = 1, steps = defaultSteps }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex min-w-[780px] items-center">
        {steps.map((step, index) => {
          const stepNumber = index + 1;
          const completed = stepNumber < currentStep;
          const active = stepNumber === currentStep;

          return (
            <div
              key={step}
              className={`flex items-center ${
                index < steps.length - 1 ? "flex-1" : ""
              }`}
            >
              <div className="flex items-center gap-2">
                <div
                  className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full border text-xs font-bold ${
                    completed
                      ? "border-blue-600 bg-blue-600 text-white"
                      : active
                        ? "border-blue-600 bg-blue-50 text-blue-700"
                        : "border-slate-200 bg-white text-slate-400"
                  }`}
                >
                  {completed ? <Check className="h-4 w-4" /> : stepNumber}
                </div>

                <span
                  className={`whitespace-nowrap text-xs font-semibold ${
                    active || completed ? "text-slate-900" : "text-slate-400"
                  }`}
                >
                  {step}
                </span>
              </div>

              {index < steps.length - 1 && (
                <div
                  className={`mx-3 h-px flex-1 ${
                    completed ? "bg-blue-500" : "bg-slate-200"
                  }`}
                />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default PaymentStepper;