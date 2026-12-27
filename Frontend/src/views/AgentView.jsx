import { useEffect } from 'react'
import AgentShell from '../components/agent/AgentShell'
import { useAgentChatContext } from '../context/AgentChatContext'

// The Agent page. Chat state lives in AgentChatContext so the conversation
// (and backend conversation_id) survives navigation. `agentIntent` lets
// other views hand the assistant a message ({type:'send', text}) or a
// reset ({type:'reset'}) — consumed once via onIntentHandled.
export default function AgentView({ agentIntent, onIntentHandled, onMenu, onNavigate }) {
  const chat = useAgentChatContext()

  useEffect(() => {
    if (!agentIntent) return
    if (agentIntent.type === 'reset') chat.reset()
    else if (agentIntent.type === 'send' && agentIntent.text) chat.send(agentIntent.text)
    onIntentHandled?.()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agentIntent])

  return <AgentShell onMenu={onMenu} onNavigate={onNavigate} />
}
