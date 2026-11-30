import Card from "../ui/Card";

const activities = [
  "Payment settled successfully",
  "Recipient added",
  "Wallet balance updated",
  "AI review completed",
  "Payment routed via Solana",
];

function ActivityFeed() {
  return (
    <Card>
      <h2 className="mb-6 text-lg font-bold">
        Recent Activity
      </h2>

      <div className="space-y-4">
        {activities.map((activity, index) => (
          <div
            key={index}
            className="border-b border-slate-100 pb-3 last:border-none"
          >
            <p className="font-medium">
              {activity}
            </p>

            <p className="text-sm text-slate-500">
              Just now
            </p>
          </div>
        ))}
      </div>
    </Card>
  );
}

export default ActivityFeed;