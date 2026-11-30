import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";

import { paymentVolume } from "../../data/dashboardData";
import Card from "../ui/Card";

function PaymentVolumeChart() {
  return (
    <Card>
      <h2 className="mb-6 text-lg font-bold text-slate-900">
        Payment Volume
      </h2>

      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={paymentVolume}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="month" />
            <YAxis />
            <Tooltip />
            <Line
              type="monotone"
              dataKey="volume"
              stroke="#2563eb"
              strokeWidth={3}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export default PaymentVolumeChart;