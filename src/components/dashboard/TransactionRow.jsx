import StatusBadge from "../common/StatusBadge";

function TransactionRow({ transaction }) {
  return (
    <tr className="hover:bg-slate-50 transition-colors">
      <td className="px-4 py-3 font-medium">{transaction.id}</td>
      <td className="px-4 py-3">{transaction.sender}</td>
      <td className="px-4 py-3">{transaction.recipient}</td>
      <td className="px-4 py-3">{transaction.country}</td>
      <td className="px-4 py-3 font-semibold">{transaction.amount}</td>
      <td className="px-4 py-3">{transaction.currency}</td>
      <td className="px-4 py-3">
        <StatusBadge status={transaction.status} />
      </td>
      <td className="px-4 py-3">{typeof transaction.risk === "object" ? transaction.risk.level : transaction.risk}</td>
      <td className="px-4 py-3">{transaction.date}</td>
    </tr>
  );
}

export default TransactionRow;