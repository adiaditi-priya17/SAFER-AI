import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

import { riskDistribution } from "../../data/dashboardData";
import Card from "../ui/Card";

const COLORS = [
  "#16a34a",
  "#f59e0b",
  "#dc2626",
];

function RiskPieChart() {
  return (
    <Card>
      <h2 className="mb-6 text-lg font-bold">
        Risk Distribution
      </h2>

      <div className="h-72">
        <ResponsiveContainer>
          <PieChart>
            <Pie
              data={riskDistribution}
              dataKey="value"
              nameKey="name"
              outerRadius={90}
              label
            >
              {riskDistribution.map((_, index) => (
                <Cell
                  key={index}
                  fill={COLORS[index]}
                />
              ))}
            </Pie>

            <Tooltip />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export default RiskPieChart;