import {
  Edit,
  Globe,
  Mail,
  ShieldCheck,
  Trash2,
  Wallet,
} from "lucide-react";

function RecipientCard({
  recipient,
  onDelete,
}) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:shadow-md">

      <div className="flex items-start justify-between">

        <div>

          <div className="flex h-14 w-14 items-center justify-center rounded-full bg-blue-100 text-xl font-bold text-blue-700">
            {recipient.name.charAt(0)}
          </div>

          <h3 className="mt-4 text-lg font-bold text-slate-900">
            {recipient.name}
          </h3>

          <p className="text-sm text-slate-500">
            {recipient.country}
          </p>

        </div>

        <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700">
          {recipient.trustLevel}
        </span>

      </div>

      <div className="mt-6 space-y-3">

        <Info
          icon={Wallet}
          value={recipient.wallet}
        />

        <Info
          icon={Mail}
          value={recipient.email}
        />

        <Info
          icon={Globe}
          value={recipient.preferredCurrency}
        />

        <Info
          icon={ShieldCheck}
          value={recipient.bankName}
        />

      </div>

      <div className="mt-6 grid grid-cols-2 gap-4">

        <div>

          <p className="text-xs text-slate-500">
            Payments
          </p>

          <p className="font-bold">
            {recipient.totalPayments}
          </p>

        </div>

        <div>

          <p className="text-xs text-slate-500">
            Last Payment
          </p>

          <p className="font-bold">
            {recipient.lastPayment}
          </p>

        </div>

      </div>

      <div className="mt-6 flex gap-3">

        <button className="flex-1 rounded-xl border border-slate-200 py-2 text-sm font-semibold hover:bg-slate-50">

          <Edit size={16} className="mx-auto" />

        </button>

        <button
          onClick={() =>
            onDelete(recipient.id)
          }
          className="flex-1 rounded-xl bg-red-50 py-2 text-red-600 hover:bg-red-100"
        >
          <Trash2
            size={16}
            className="mx-auto"
          />
        </button>

      </div>

    </div>
  );
}

function Info({
  icon: Icon,
  value,
}) {
  return (
    <div className="flex items-center gap-3">

      <Icon
        size={16}
        className="text-blue-600"
      />

      <span className="truncate text-sm text-slate-700">
        {value}
      </span>

    </div>
  );
}

export default RecipientCard;