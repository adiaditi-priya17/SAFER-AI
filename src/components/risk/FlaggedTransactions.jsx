function FlaggedTransactions({ transactions }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-bold">
        Flagged Transactions
      </h2>

      <div className="mt-5 space-y-4">
        {transactions.map((transaction) => (
          <div
            key={transaction.id}
            className="rounded-xl border border-slate-200 p-4"
          >
            <div className="flex items-center justify-between">

              <div>

                <h3 className="font-bold">
                  {transaction.id}
                </h3>

                <p className="text-sm text-slate-500">
                  {transaction.sender} → {transaction.recipient}
                </p>

                <p className="mt-1 text-sm text-slate-500">
                  {transaction.corridor}
                </p>

              </div>

              <span className="rounded-full bg-red-50 px-3 py-1 text-xs font-bold text-red-700">
                {transaction.riskLevel}
              </span>

            </div>

            <div className="mt-4 grid gap-3 md:grid-cols-3">

              <div>

                <p className="text-xs text-slate-500">
                  Amount
                </p>

                <p className="font-semibold">
                  {transaction.amount}
                </p>

              </div>

              <div>

                <p className="text-xs text-slate-500">
                  Risk Score
                </p>

                <p className="font-semibold">
                  {transaction.riskScore}/100
                </p>

              </div>

              <div>

                <p className="text-xs text-slate-500">
                  Reason
                </p>

                <p className="font-semibold">
                  {transaction.reason}
                </p>

              </div>

            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default FlaggedTransactions;