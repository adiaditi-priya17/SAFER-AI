const statusStyles = {
  Draft: "border-slate-200 bg-slate-50 text-slate-700",
  Submitted: "border-blue-200 bg-blue-50 text-blue-700",
  "Under Review": "border-amber-200 bg-amber-50 text-amber-700",
  Approved: "border-emerald-200 bg-emerald-50 text-emerald-700",
  Rejected: "border-red-200 bg-red-50 text-red-700",
  Routing: "border-indigo-200 bg-indigo-50 text-indigo-700",
  Broadcast: "border-violet-200 bg-violet-50 text-violet-700",
  Confirmed: "border-cyan-200 bg-cyan-50 text-cyan-700",
  Reconciled: "border-teal-200 bg-teal-50 text-teal-700",
  Settled: "border-emerald-200 bg-emerald-50 text-emerald-700",
  Failed: "border-red-200 bg-red-50 text-red-700",
};

function StatusBadge({ status }) {
  const style =
    statusStyles[status] || "border-slate-200 bg-slate-50 text-slate-700";

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-semibold ${style}`}
    >
      {status}
    </span>
  );
}

export default StatusBadge;