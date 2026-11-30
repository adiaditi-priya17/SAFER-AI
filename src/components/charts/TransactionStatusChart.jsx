import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";

import { transactionStatus } from "../../data/dashboardData";
import Card from "../ui/Card";

function TransactionStatusChart() {
  return (
    <Card>
      <h2 className="mb-6 text-lg font-bold">
        Transaction Status
      </h2>

      <div className="h-72">
        <ResponsiveContainer>
          <BarChart data={transactionStatus}>
            <XAxis dataKey="name" />
            <YAxis />
            <Tooltip />
            <Bar
              dataKey="value"
              fill="#2563eb"
              radius={[6, 6, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export default TransactionStatusChart;