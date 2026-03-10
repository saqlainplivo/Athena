import React, { useState, useRef, useEffect } from 'react'
import { Send, Trash2, Filter } from 'lucide-react'
import { useChat } from '../../hooks/useChat'
import useStore from '../../store/useStore'
import MessageBubble from './MessageBubble'
import SuggestedPrompts from './SuggestedPrompts'

export default function ChatPanel() {
  const [input, setInput] = useState('')
  const [showFilters, setShowFilters] = useState(false)
  const { messages, sendMessage, clearChat, isLoading } = useChat()
  const { filters, setFilter, filterOptions } = useStore()
  const messagesEndRef = useRef(null)
  const textareaRef = useRef(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSubmit = (e) => {
    e.preventDefault()
    if (input.trim()) {
      sendMessage(input.trim())
      setInput('')
      if (textareaRef.current) {
        textareaRef.current.style.height = 'auto'
      }
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit(e)
    }
  }

  const handleTextareaChange = (e) => {
    setInput(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
  }

  return (
    <div className="h-screen flex flex-col">
      {/* Header */}
      <div className="flex-shrink-0 bg-dark-800 border-b border-dark-500/20 px-6 py-3 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-medium text-gray-200">AI Support Analyst</h2>
          <p className="text-xs text-gray-500">Ask questions about your support data</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowFilters(!showFilters)}
            className={`p-2 rounded-lg transition-colors ${
              showFilters ? 'bg-emerald-500/20 text-emerald-400' : 'text-gray-500 hover:text-gray-300'
            }`}
          >
            <Filter className="w-4 h-4" />
          </button>
          <button
            onClick={clearChat}
            className="p-2 text-gray-500 hover:text-red-400 transition-colors"
            title="Clear conversation"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Filters */}
      {showFilters && (
        <div className="flex-shrink-0 bg-dark-800/50 border-b border-dark-500/20 px-6 py-3 flex flex-wrap gap-3">
          <FilterSelect
            label="Product"
            value={filters.product}
            options={filterOptions.products}
            onChange={(v) => setFilter('product', v)}
          />
          <FilterSelect
            label="Assignee"
            value={filters.assignee}
            options={filterOptions.assignees}
            onChange={(v) => setFilter('assignee', v)}
          />
          <FilterSelect
            label="Shift"
            value={filters.shift}
            options={filterOptions.shifts}
            onChange={(v) => setFilter('shift', v)}
          />
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-6">
        {messages.length === 0 ? (
          <SuggestedPrompts onSelect={(prompt) => {
            setInput(prompt)
            sendMessage(prompt)
          }} />
        ) : (
          <div className="space-y-2">
            {messages.map((msg, i) => (
              <MessageBubble key={i} message={msg} />
            ))}
            {isLoading && (
              <div className="flex justify-start mb-4">
                <div className="bg-dark-800 border border-dark-500/20 rounded-2xl rounded-bl-sm px-4 py-3">
                  <div className="flex items-center gap-2">
                    <div className="flex gap-1">
                      <div className="w-2 h-2 bg-emerald-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                      <div className="w-2 h-2 bg-emerald-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                      <div className="w-2 h-2 bg-emerald-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                    </div>
                    <span className="text-xs text-gray-500">Analyzing...</span>
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input */}
      <div className="flex-shrink-0 bg-dark-800 border-t border-dark-500/20 p-4">
        <form onSubmit={handleSubmit} className="flex items-end gap-3">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={handleTextareaChange}
            onKeyDown={handleKeyDown}
            placeholder="Ask about your support data..."
            rows={1}
            className="flex-1 bg-dark-900 border border-dark-500/30 rounded-xl px-4 py-3 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-500/50 resize-none"
            disabled={isLoading}
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className="p-3 bg-emerald-500 hover:bg-emerald-600 disabled:bg-gray-700 disabled:cursor-not-allowed text-white rounded-xl transition-colors"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  )
}

function FilterSelect({ label, value, options, onChange }) {
  return (
    <select
      value={value || ''}
      onChange={(e) => onChange(e.target.value || null)}
      className="bg-dark-900 border border-dark-500/30 rounded-lg px-3 py-1.5 text-xs text-gray-300 focus:outline-none focus:border-emerald-500/50"
    >
      <option value="">All {label}s</option>
      {(options || []).map((opt) => (
        <option key={opt} value={opt}>{opt}</option>
      ))}
    </select>
  )
}
