import { useState, useCallback } from 'react'
import axios from 'axios'
import useStore from '../store/useStore'

const API_BASE = '/api'

export function useChat() {
  const {
    sessionId, setSessionId, messages, addMessage,
    clearMessages, isLoading, setIsLoading, filters,
  } = useStore()

  const sendMessage = useCallback(async (query) => {
    if (!query.trim() || isLoading) return

    // Add user message
    addMessage({ role: 'user', content: query, timestamp: new Date().toISOString() })
    setIsLoading(true)

    try {
      const activeFilters = Object.fromEntries(
        Object.entries(filters).filter(([_, v]) => v !== null)
      )

      const response = await axios.post(`${API_BASE}/chat`, {
        query,
        session_id: sessionId,
        filters: Object.keys(activeFilters).length > 0 ? activeFilters : undefined,
      })

      const data = response.data

      if (!sessionId) {
        setSessionId(data.session_id)
      }

      addMessage({
        role: 'assistant',
        content: data.text_answer,
        chart_specs: data.chart_specs,
        table_data: data.table_data,
        citations: data.citations,
        intent: data.intent,
        response_type: data.response_type,
        metadata: data.metadata,
        timestamp: new Date().toISOString(),
      })
    } catch (error) {
      const detail = error.response?.data?.detail || error.message
      addMessage({
        role: 'assistant',
        content: `Error: ${detail}. Please try again.`,
        timestamp: new Date().toISOString(),
      })
    } finally {
      setIsLoading(false)
    }
  }, [sessionId, isLoading, filters, addMessage, setIsLoading, setSessionId])

  const clearChat = useCallback(async () => {
    if (sessionId) {
      try {
        await axios.delete(`${API_BASE}/chat/${sessionId}`)
      } catch (e) {
        // ignore
      }
    }
    clearMessages()
  }, [sessionId, clearMessages])

  return { messages, sendMessage, clearChat, isLoading }
}
