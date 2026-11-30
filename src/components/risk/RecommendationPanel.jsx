function RecommendationPanel() {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">

      <h2 className="text-lg font-bold">
        AI Recommendation
      </h2>

      <p className="mt-4 text-slate-600">
        Simulated recommendation generated
        from configured frontend demo rules.
        No production AI model has been
        executed.
      </p>

      <div className="mt-6 flex flex-wrap gap-3">

        <button className="rounded-xl bg-green-600 px-5 py-2 text-white">
          Approve
        </button>

        <button className="rounded-xl bg-amber-500 px-5 py-2 text-white">
          Manual Review
        </button>

        <button className="rounded-xl bg-red-600 px-5 py-2 text-white">
          Reject
        </button>

      </div>

    </div>
  );
}

export default RecommendationPanel;