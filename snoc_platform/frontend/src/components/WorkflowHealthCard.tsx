// AI Workflow Health card: a donut (ring) pie chart of the workflow stage
// success rates, with a color legend below. Colors come from the data.
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';
import type { WorkflowHealthItem } from '../types';

interface WorkflowHealthCardProps {
  data: WorkflowHealthItem[];
}

export function WorkflowHealthCard({ data }: WorkflowHealthCardProps) {
  return (
    <div className="rounded-2xl shadow-[0_6px_20px_-8px_rgba(58,77,233,0.15)] border p-5 flex-1 min-w-[300px]" style={{ backgroundColor: "var(--card)", borderColor: "var(--border)" }}>
      <p className="font-semibold text-[15px] mb-4" style={{ color: "var(--title)" }}>AI Workflow Health</p>
      <div className="flex flex-col items-center gap-4">
        {/* Donut chart: value per stage, each slice colored by the data. */}
        <div className="w-[150px] h-[150px]">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius={45}
                outerRadius={70}
                startAngle={90}
                endAngle={-270}
                paddingAngle={3}
                stroke="none"
              >
                {data.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{ borderRadius: 10, border: "1px solid var(--border)", fontSize: 12 }}
                formatter={(value, name) => [`${value}%`, name]}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
        {/* Legend: one colored dot + name per workflow stage. */}
        <div className="grid grid-cols-3 gap-x-4 gap-y-2">
          {data.map((item) => (
            <div key={item.name} className="flex items-center gap-1.5 text-[11px]" style={{ color: "var(--text)" }}>
              <span className="w-[7px] h-[7px] rounded-full shrink-0" style={{ backgroundColor: item.color }} />
              {item.name}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
