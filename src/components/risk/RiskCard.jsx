function RiskCard({ item }) {
  const colors = {
    blue: "bg-blue-50 text-blue-700",
    red: "bg-red-50 text-red-700",
    amber: "bg-amber-50 text-amber-700",
    green: "bg-emerald-50 text-emerald-700",
  };

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-slate-500">
            {item.title}
          </p>

          <h2 className="mt-2 text-3xl font-bold text-slate-900">
            {item.value}
          </h2>
        </div>

        <div
          className={`rounded-xl px-4 py-2 font-semibold ${colors[item.color]}`}
        >
          AI
        </div>
      </div>
    </div>
  );
}

export default RiskCard;