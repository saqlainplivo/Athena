import { useQuery } from '@tanstack/react-query'
import axios from 'axios'
import useStore from '../store/useStore'

const API_BASE = '/api/analytics'

function buildParams(filters) {
  const params = {}
  if (filters.product) params.product = filters.product
  if (filters.assignee) params.assignee = filters.assignee
  if (filters.date_from) params.date_from = filters.date_from
  if (filters.date_to) params.date_to = filters.date_to
  return params
}

export function useOverview() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['overview', filters],
    queryFn: () => axios.get(`${API_BASE}/overview`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useProductBreakdown() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['product-breakdown', filters],
    queryFn: () => axios.get(`${API_BASE}/product-breakdown`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useIssueTypes() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['issue-types', filters],
    queryFn: () => axios.get(`${API_BASE}/issue-types`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useAgentPerformance() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['agent-performance', filters],
    queryFn: () => axios.get(`${API_BASE}/agent-performance`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useTimeSeries() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['time-series', filters],
    queryFn: () => axios.get(`${API_BASE}/time-series`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useShiftDistribution() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['shift-distribution', filters],
    queryFn: () => axios.get(`${API_BASE}/shift-distribution`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useTierBreakdown() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['tier-breakdown', filters],
    queryFn: () => axios.get(`${API_BASE}/tier-breakdown`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useResolutionBuckets() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['resolution-buckets', filters],
    queryFn: () => axios.get(`${API_BASE}/resolution-buckets`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useSatisfaction() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['satisfaction', filters],
    queryFn: () => axios.get(`${API_BASE}/satisfaction`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useRecentTickets() {
  const filters = useStore((s) => s.filters)
  return useQuery({
    queryKey: ['recent-tickets', filters],
    queryFn: () => axios.get(`${API_BASE}/recent-tickets`, { params: buildParams(filters) }).then(r => r.data),
  })
}

export function useFilterOptions() {
  return useQuery({
    queryKey: ['filter-options'],
    queryFn: () => axios.get('/api/filters').then(r => r.data),
    staleTime: 300000,
  })
}
