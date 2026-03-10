import { create } from 'zustand'

const useStore = create((set, get) => ({
  // Navigation
  activePage: 'dashboard',
  setActivePage: (page) => set({ activePage: page }),

  // Chat
  sessionId: null,
  setSessionId: (id) => set({ sessionId: id }),
  messages: [],
  addMessage: (msg) => set((state) => ({ messages: [...state.messages, msg] })),
  clearMessages: () => set({ messages: [], sessionId: null }),
  isLoading: false,
  setIsLoading: (loading) => set({ isLoading: loading }),

  // Pipeline
  currentRunId: null,
  setCurrentRunId: (id) => set({ currentRunId: id }),
  pipelineStatus: null,
  setPipelineStatus: (status) => set({ pipelineStatus: status }),

  // Filters
  filters: {
    product: null,
    assignee: null,
    date_from: null,
    date_to: null,
    shift: null,
  },
  setFilter: (key, value) =>
    set((state) => ({
      filters: { ...state.filters, [key]: value || null },
    })),
  clearFilters: () =>
    set({
      filters: { product: null, assignee: null, date_from: null, date_to: null, shift: null },
    }),

  // Filter options (populated from API)
  filterOptions: { products: [], assignees: [], shifts: [] },
  setFilterOptions: (options) => set({ filterOptions: options }),

  // Dashboard tab
  dashboardTab: 'overview',
  setDashboardTab: (tab) => set({ dashboardTab: tab }),
}))

export default useStore
