function BalanceCard({ wallet }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm hover:shadow-md transition">

      <p className="text-sm text-slate-500">
        {wallet.currency}
      </p>

      <h2 className="mt-3 text-3xl font-bold text-slate-900">
        {wallet.balance}
      </h2>

      <span className="mt-3 inline-block rounded-full bg-emerald-50 px-3 py-1 text-sm font-semibold text-emerald-700">
        {wallet.change}
      </span>

    </div>
  );
}

export default BalanceCard;