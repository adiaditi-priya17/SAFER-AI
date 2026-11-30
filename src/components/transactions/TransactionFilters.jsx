import { Search } from "lucide-react";

function TransactionFilters({
  search,
  setSearch,
  status,
  setStatus,
}) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="grid gap-4 md:grid-cols-2">
        <div className="relative">
          <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />

          <input
            type="text"
            placeholder="Search transaction..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-xl border border-slate-300 py-2 pl-10 pr-4 focus:border-blue-500 focus:outline-none"
          />
        </div>

        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-xl border border-slate-300 px-4 py-2 focus:border-blue-500 focus:outline-none"
        >
          <option value="All">All Status</option>
          <option>Draft</option>
          <option>Submitted</option>
          <option>Under Review</option>
          <option>Approved</option>
          <option>Rejected</option>
          <option>Routing</option>
          <option>Broadcast</option>
          <option>Confirmed</option>
          <option>Reconciled</option>
          <option>Settled</option>
          <option>Failed</option>
        </select>
      </div>
    </div>
  );
}

export default TransactionFilters;