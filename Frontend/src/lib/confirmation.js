// Which order summary the user can currently see. Approvals are sent with it,
// so the server can ignore one aimed at an older summary or approval step.

export function actionableMessage(messages) {
  const latest = [...messages].reverse().find((m) => m.role === 'assistant' && !m.isError)
  return latest?.requiresConfirmation && latest.confirmationId ? latest : null
}

export function approvalContext(messages) {
  const card = actionableMessage(messages)
  return card
    ? { confirmationId: card.confirmationId, confirmationStep: card.confirmationStep ?? 1 }
    : { confirmationId: null, confirmationStep: 0 }
}

export function isForgottenConversation(error, conversationId) {
  return !!conversationId && error?.status === 404 && error.message === 'Conversation not found'
}
