import React, { useEffect } from 'react'
import {
  LayoutDashboard, Upload, MessageSquare, Activity,
} from 'lucide-react'
import useStore from './store/useStore'
import Dashboard from './pages/Dashboard'
import UploadPage from './pages/Upload'
import { useFilterOptions } from './hooks/useAnalytics'

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'upload', label: 'Upload', icon: Upload },
  { id: 'chat', label: 'AI Chat', icon: MessageSquare },
]

function Sidebar() {
  const { activePage, setActivePage } = useStore()

  return (
    <div className="w-16 lg:w-56 bg-dark-800 border-r border-dark-500/20 flex flex-col h-screen fixed">
      <div className="p-4 border-b border-dark-500/20">
        <div className="flex items-center gap-2">
          <Activity className="w-6 h-6 text-emerald-500" />
          <span className="hidden lg:block text-sm font-semibold text-emerald-400">
            Plivo Intelligence
          </span>
        </div>
      </div>
      <nav className="flex-1 py-4">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          const active = activePage === item.id
          return (
            <button
              key={item.id}
              onClick={() => setActivePage(item.id)}
              className={`w-full flex items-center gap-3 px-4 py-3 text-sm transition-colors ${
                active
                  ? 'bg-emerald-500/10 text-emerald-400 border-r-2 border-emerald-500'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-dark-500/10'
              }`}
            >
              <Icon className="w-5 h-5 flex-shrink-0" />
              <span className="hidden lg:block">{item.label}</span>
            </button>
          )
        })}
      </nav>
      <div className="p-4 border-t border-dark-500/20">
        <p className="hidden lg:block text-xs text-gray-600">v1.0.0</p>
      </div>
    </div>
  )
}

export default function App() {
  const { activePage, setFilterOptions } = useStore()
  const { data: filterOptions } = useFilterOptions()

  useEffect(() => {
    if (filterOptions) {
      setFilterOptions(filterOptions)
    }
  }, [filterOptions, setFilterOptions])

  return (
    <div className="flex min-h-screen bg-dark-900">
      <Sidebar />
      <main className="flex-1 ml-16 lg:ml-56">
        {activePage === 'dashboard' && <Dashboard />}
        {activePage === 'upload' && <UploadPage />}
        {activePage === 'chat' && <ChatPage />}
      </main>
    </div>
  )
}

// Lazy import for chat page to keep App clean
function ChatPage() {
  const ChatPanel = React.lazy(() => import('./components/chat/ChatPanel'))
  return (
    <React.Suspense fallback={<div className="p-8 text-gray-500">Loading chat...</div>}>
      <ChatPanel />
    </React.Suspense>
  )
}
