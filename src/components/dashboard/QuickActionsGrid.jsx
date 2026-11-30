import {
  PlusCircle,
  Wallet,
  Users,
  ShieldAlert,
} from "lucide-react";

import { Link } from "react-router-dom";

const actions = [
  {
    icon: PlusCircle,
    title: "New Payment",
    to: "/payments/new",
  },
  {
    icon: Wallet,
    title: "Wallet",
    to: "/wallet",
  },
  {
    icon: Users,
    title: "Recipients",
    to: "/recipients",
  },
  {
    icon: ShieldAlert,
    title: "AI Review",
    to: "/risk-review",
  },
];

function QuickActionsGrid() {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {actions.map((action) => (
        <Link
          key={action.title}
          to={action.to}
          className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-1 hover:shadow-lg"
        >
          <action.icon
            size={30}
            className="text-blue-600"
          />

          <h3 className="mt-4 font-bold">
            {action.title}
          </h3>
        </Link>
      ))}
    </div>
  );
}

export default QuickActionsGrid;