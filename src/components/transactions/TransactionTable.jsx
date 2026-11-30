import { Link } from "react-router-dom";
import StatusBadge from "../common/StatusBadge";

function TransactionTable({ transactions }) {
  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full text-sm">
        <thead className="bg-slate-50">
          <tr>
            <th className="px-4 py-3 text-left">ID</th>
            <th className="px-4 py-3 text-left">Recipient</th>
            <th className="px-4 py-3 text-left">Amount</th>
            <th className="px-4 py-3 text-left">Country</th>
            <th className="px-4 py-3 text-left">Risk</th>
            <th className="px-4 py-3 text-left">Status</th>
            <th className="px-4 py-3 text-left">Action</th>
          </tr>
        </thead>

        <tbody>
          {transactions.map((tx) => (
            <tr
              key={tx.id}
              className="border-t hover:bg-slate-50"
            >
              <td className="px-4 py-3 font-semibold">{tx.id}</td>

              <td className="px-4 py-3">{tx.recipient}</td>

              <td className="px-4 py-3">{tx.amount}</td>

              <td className="px-4 py-3">{tx.country}</td>

              <td className="px-4 py-3">{typeof tx.risk === "object" ? tx.risk.level : tx.risk}</td>

              <td className="px-4 py-3">
                <StatusBadge status={tx.status} />
              </td>

              <td className="px-4 py-3">
                <Link
                  to={`/transactions/${tx.id}`}
                  className="font-semibold text-blue-600 hover:underline"
                >
                  View
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default TransactionTable;