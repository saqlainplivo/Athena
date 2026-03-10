import React from 'react'
import {
  BarChart, Bar, LineChart, Line, AreaChart, Area,
  PieChart, Pie, Cell, ScatterChart, Scatter,
  ComposedChart,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer,
} from 'recharts'

const DEFAULT_COLORS = [
  '#10B981', '#34D399', '#6EE7B7', '#F59E0B', '#EF4444',
  '#8B5CF6', '#06B6D4', '#EC4899', '#FCD34D', '#A78BFA',
]

const tooltipStyle = {
  contentStyle: {
    background: '#0A1A12',
    border: '1px solid #1A3A28',
    borderRadius: 8,
    fontSize: 12,
  },
  itemStyle: { color: '#E5E7EB' },
  labelStyle: { color: '#9CA3AF' },
}

const axisStyle = {
  tick: { fill: '#9CA3AF', fontSize: 11 },
  axisLine: { stroke: '#1A3A28' },
}

export default function ChartPanel({ spec, width, height = 300 }) {
  if (!spec || !spec.data || spec.data.length === 0) {
    return (
      <div className="bg-dark-800 border border-dark-500/20 rounded-xl p-6 flex items-center justify-center h-64">
        <p className="text-gray-600 text-sm">No data available</p>
      </div>
    )
  }

  const colors = spec.colors || DEFAULT_COLORS

  return (
    <div className="bg-dark-800 border border-dark-500/20 rounded-xl p-5">
      {spec.title && (
        <h3 className="text-sm font-medium text-gray-200 mb-1">{spec.title}</h3>
      )}
      {spec.description && (
        <p className="text-xs text-gray-500 mb-4">{spec.description}</p>
      )}
      <ResponsiveContainer width="100%" height={height}>
        {renderChart(spec, colors)}
      </ResponsiveContainer>
    </div>
  )
}

function renderChart(spec, colors) {
  const margin = { top: 10, right: 20, left: 0, bottom: 5 }

  switch (spec.chart_type) {
    case 'bar':
      return (
        <BarChart data={spec.data} margin={margin}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1A3A28" />
          <XAxis dataKey={spec.x_key} {...axisStyle} />
          <YAxis {...axisStyle} />
          <Tooltip {...tooltipStyle} />
          {spec.show_legend && <Legend />}
          <Bar dataKey={spec.y_key} radius={[4, 4, 0, 0]}>
            {spec.data.map((_, i) => (
              <Cell key={i} fill={colors[i % colors.length]} />
            ))}
          </Bar>
        </BarChart>
      )

    case 'line':
      return (
        <LineChart data={spec.data} margin={margin}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1A3A28" />
          <XAxis dataKey={spec.x_key} {...axisStyle} />
          <YAxis {...axisStyle} />
          <Tooltip {...tooltipStyle} />
          {spec.show_legend && <Legend />}
          <Line
            type="monotone"
            dataKey={spec.y_key}
            stroke={colors[0]}
            strokeWidth={2}
            dot={{ r: 3, fill: colors[0] }}
            activeDot={{ r: 5 }}
          />
        </LineChart>
      )

    case 'area':
      return (
        <AreaChart data={spec.data} margin={margin}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1A3A28" />
          <XAxis dataKey={spec.x_key} {...axisStyle} />
          <YAxis {...axisStyle} />
          <Tooltip {...tooltipStyle} />
          {spec.show_legend && <Legend />}
          <Area
            type="monotone"
            dataKey={spec.y_key}
            stroke={colors[0]}
            fill={colors[0]}
            fillOpacity={0.2}
          />
        </AreaChart>
      )

    case 'pie':
      return (
        <PieChart>
          <Pie
            data={spec.data}
            dataKey={spec.y_key}
            nameKey={spec.x_key}
            cx="50%"
            cy="50%"
            outerRadius={100}
            label={({ name, percent }) =>
              `${name} ${(percent * 100).toFixed(0)}%`
            }
            labelLine={{ stroke: '#4B5563' }}
          >
            {spec.data.map((_, i) => (
              <Cell key={i} fill={colors[i % colors.length]} />
            ))}
          </Pie>
          <Tooltip {...tooltipStyle} />
          {spec.show_legend && <Legend />}
        </PieChart>
      )

    case 'scatter':
      return (
        <ScatterChart margin={margin}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1A3A28" />
          <XAxis dataKey={spec.x_key} name={spec.x_key} {...axisStyle} />
          <YAxis dataKey={spec.y_key} name={spec.y_key} {...axisStyle} />
          <Tooltip {...tooltipStyle} cursor={{ strokeDasharray: '3 3' }} />
          <Scatter data={spec.data} fill={colors[0]}>
            {spec.data.map((_, i) => (
              <Cell key={i} fill={colors[i % colors.length]} />
            ))}
          </Scatter>
        </ScatterChart>
      )

    case 'composed':
      return (
        <ComposedChart data={spec.data} margin={margin}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1A3A28" />
          <XAxis dataKey={spec.x_key} {...axisStyle} />
          <YAxis {...axisStyle} />
          <Tooltip {...tooltipStyle} />
          {spec.show_legend && <Legend />}
          <Bar dataKey={spec.y_key} fill={colors[0]} radius={[4, 4, 0, 0]} />
          {spec.color_key && (
            <Line
              type="monotone"
              dataKey={spec.color_key}
              stroke={colors[1]}
              strokeWidth={2}
            />
          )}
        </ComposedChart>
      )

    default:
      return (
        <BarChart data={spec.data} margin={margin}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1A3A28" />
          <XAxis dataKey={spec.x_key} {...axisStyle} />
          <YAxis {...axisStyle} />
          <Tooltip {...tooltipStyle} />
          <Bar dataKey={spec.y_key} fill={colors[0]} radius={[4, 4, 0, 0]} />
        </BarChart>
      )
  }
}
