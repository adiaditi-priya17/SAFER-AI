import Card from "../ui/Card";
import Badge from "../ui/Badge";

const alerts = [
  {
    id: 1,
    title: "High Risk Transfer",
    level: "red",
  },
  {
    id: 2,
    title: "Recipient Verification Pending",
    level: "amber",
  },
  {
    id: 3,
    title: "Settlement Completed",
    level: "green",
  },
];

function AlertPanel() {
  return (
    <Card>
      <h2 className="mb-6 text-lg font-bold">
        AI Alerts
      </h2>

      <div className="space-y-4">
        {alerts.map((alert) => (
          <div
            key={alert.id}
            className="flex items-center justify-between"
          >
            <span>{alert.title}</span>

            <Badge color={alert.level}>
              Active
            </Badge>
          </div>
        ))}
      </div>
    </Card>
  );
}

export default AlertPanel;