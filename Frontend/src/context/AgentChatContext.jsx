import { createContext, useContext } from 'react'
import { useAgentChat } from '../hooks/useAgentChat'
import { useCart } from './CartContext'

const AgentChatContext = createContext(null)

// Holds the agent conversation for the whole signed-in session so chat
// history and conversation_id survive view navigation. The backend keeps
// its own server-side history per conversation_id; there is no
// conversation-list endpoint, so "history" here is the current session.
export function AgentChatProvider({ children }) {
  const { refresh } = useCart()
  const chat = useAgentChat({
    onResponse: () => { refresh() },
  })
  return (
    <AgentChatContext.Provider value={chat}>
      {children}
    </AgentChatContext.Provider>
  )
}

export function useAgentChatContext() {
  const ctx = useContext(AgentChatContext)
  if (!ctx) throw new Error('useAgentChatContext must be used inside AgentChatProvider')
  return ctx
}
