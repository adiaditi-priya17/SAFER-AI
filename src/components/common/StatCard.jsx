import { ArrowUpRight } from "lucide-react";

const toneClasses = {
  blue: {
    icon: "bg-blue-50 text-blue-600 ring-blue-100",
    change: "text-blue-700",
  },
  green: {
    icon: "bg-emerald-50 text-emerald-600 ring-emerald-100",
    change: "text-emerald-700",
  },
  amber: {
    icon: "bg-amber-50 text-amber-600 ring-amber-100",
    change: "text-amber-700",
  },
  red: {
    icon: "bg-red-50 text-red-600 ring-red-100",
    change: "text-red-700",
  },
};

function StatCard({
  title,
  value,
  change,
  changeLabel,
  icon: Icon,
  tone = "blue",
}) {
  const selectedTone = toneClasses[tone] || toneClasses.blue;

  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition duration-200 hover:-translate-y-0.5 hover:shadow-md">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-slate-500">{title}</p>

          <p className="mt-3 text-3xl font-bold tracking-tight text-slate-950">
            {value}
          </p>
        </div>

        <div
          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ring-1 ${selectedTone.icon}`}
        >
         {Icon ? (
  <Icon className="h-5 w-5" />
) : (
  <div className="h-5 w-5" />
)}
        </div>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-1.5 text-xs">
        <span
          className={`inline-flex items-center gap-1 font-semibold ${selectedTone.change}`}
        >
          {change.startsWith("+") && <ArrowUpRight className="h-3.5 w-3.5" />}
          {change}
        </span>

        {changeLabel && <span className="text-slate-400">{changeLabel}</span>}
      </div>
    </article>
  );
}

export default StatCard;