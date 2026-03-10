import React from 'react'
import useStore from '../store/useStore'
import OverviewTab from '../components/dashboard/OverviewTab'
import ProductsTab from '../components/dashboard/ProductsTab'
import AgentsTab from '../components/dashboard/AgentsTab'
import TicketsTable from '../components/dashboard/TicketsTable'

const TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'products', label: 'Products' },
  { id: 'agents', label: 'Agents' },
  { id: 'tickets', label: 'Tickets' },
]

export default function Dashboard() {
  const { dashboardTab, setDashboardTab, filters, setFilter, clearFilters, filterOptions } = useStore()

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-gray-100">Support Intelligence Dashboard</h1>
          <p className="text-sm text-gray-500 mt-1">Real-time analytics from your ticket data</p>
        </div>

        {/* Global filters */}
        <div className="flex items-center gap-3">
          <select
            value={filters.product || ''}
            onChange={(e) => setFilter('product', e.target.value || null)}
            className="bg-dark-800 border border-dark-500/20 rounded-lg px-3 py-2 text-sm text-gray-300 focus:outline-none focus:border-emerald-500/50"
          >
            <option value="">All Products</option>
            {(filterOptions.products || []).map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>

          {(filters.product || filters.assignee || filters.date_from) && (
            <button
              onClick={clearFilters}
              className="text-xs text-gray-500 hover:text-red-400 transition-colors"
            >
              Clear filters
            </button>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-dark-800 p-1 rounded-lg w-fit">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setDashboardTab(tab.id)}
            className={`px-4 py-2 rounded-md text-sm transition-colors ${
              dashboardTab === tab.id
                ? 'bg-emerald-500/20 text-emerald-400'
                : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {dashboardTab === 'overview' && <OverviewTab />}
      {dashboardTab === 'products' && <ProductsTab />}
      {dashboardTab === 'agents' && <AgentsTab />}
      {dashboardTab === 'tickets' && <TicketsTable />}
    </div>
  )
}
